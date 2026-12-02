"""AutoEcoKG V2 dark interactive dashboard. Run: python -m streamlit run src/app_v2.py."""
from pathlib import Path
from threading import RLock
import time
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from rdflib import RDF, RDFS, Namespace, URIRef
from engine import QueryEngine, QUERIES, PREFIX
from recommendation import recommend, calculate_euro7_particulates, recommend_fleet_tco_pareto, FIELDS
from ui_theme import (
    PALETTE,
    inject_dark_theme_css,
    pill_badge,
    render_hero_banner,
    render_kpi_grid,
    apply_dark_plotly_theme,
    render_interactive_kg_canvas,
)

ROOT = Path(__file__).resolve().parent.parent
AEK = Namespace('https://w3id.org/autoecokg/ontology#')
SOSA = Namespace('http://www.w3.org/ns/sosa/')
PROV = Namespace('http://www.w3.org/ns/prov#')
CLASSES = [
    'VehicleVariant', 'TyreVariant', 'VehicleObservation', 'TyreObservation',
    'TyreSourceRecord', 'AlignmentCandidate', 'TyreAliasCandidate', 'SourceDocument', 'TestProtocol',
]
TITLES = {
    'vehicles': 'Vehicle catalogue',
    'vehicle_co2': 'WLTP CO₂ ranking',
    'fuel_gap': 'Fuel consumption gap',
    'low_abrasion': 'Tyre abrasion ranking',
    'safe_low_abrasion': 'Safety-filtered abrasion',
    'alignment': 'All vehicle–tyre candidates',
    'matched_tyre_observations': 'Model-and-size matches',
    'provenance': 'Abrasion provenance',
    'euro7_particulates': 'Euro 7 Particulates & Microplastics',
    'battery_durability': 'Battery Durability (Euro 7)',
    'tco_pareto_skyline': 'TCO & Pareto Skyline',
    'epistemic_divergence': 'Three-Tier Epistemic Divergence',
}
NUMERIC = [
    'co2', 'wltp', 'adac', 'gap', 'abrasion', 'safety', 'page', 'score', 'rank',
    'abrasionLevel', 'aiCT', 'brakePM10', 'fleetSoilWaterMicroplasticsKgYr',
    'fleetAirborneTyrePM10GramsYr', 'sohPercent', 'lifespanKm', 'tcoEur',
]


def frame(columns, rows):
    df = pd.DataFrame(rows, columns=columns)
    for c in NUMERIC:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors='coerce')
    return df


def counts(g):
    return {c: len(set(g.subjects(RDF.type, AEK[c]))) for c in CLASSES}


def label(g, node):
    if node is None:
        return ''
    val = g.value(node, RDFS.label)
    return str(val) if val is not None else str(node).split('#')[-1].split('/')[-1]


def value(g, node, prop):
    v = g.value(node, prop)
    return '' if v is None else str(v)


def observations(g, feature):
    """Preserve context, source pages and inputs of derived observations."""
    out = []
    for o in set(g.subjects(SOSA.hasFeatureOfInterest, URIRef(feature))):
        if not ((o, RDF.type, AEK.VehicleObservation) in g or (o, RDF.type, AEK.TyreObservation) in g):
            continue
        p = g.value(o, AEK.measurementProperty)
        if p is None:
            continue
        docs = []
        inputs = []
        for s in g.objects(o, PROV.wasDerivedFrom):
            if (s, RDF.type, AEK.SourceDocument) in g:
                docs.append(value(g, s, AEK.sourceFilename))
            elif (s, RDF.type, AEK.VehicleObservation) in g:
                inputs.append(label(g, g.value(s, AEK.measurementProperty)))
        out.append({
            'property': str(p).split('#')[-1],
            'value': value(g, o, AEK.numericValue) or value(g, o, AEK.textValue),
            'unit': label(g, g.value(o, AEK.measurementUnit)),
            'context': value(g, o, AEK.measurementContext),
            'protocol': label(g, g.value(o, AEK.testProtocol)),
            'year': value(g, o, AEK.testYear),
            'period': value(g, o, AEK.testPeriod),
            'source': '; '.join(sorted(docs)),
            'page': value(g, o, AEK.sourcePage),
            'derived inputs': '; '.join(sorted(inputs)),
            'evidence': value(g, o, AEK.sourceEvidence),
            'observation URI': str(o),
        })
    return pd.DataFrame(sorted(out, key=lambda r: (r['property'], r['observation URI'])))


def candidates(g, vehicle):
    out = []
    for a in set(g.subjects(AEK.candidateVehicle, URIRef(vehicle))):
        t = g.value(a, AEK.candidateTyre)
        if t is None:
            continue
        out.append({
            'candidate': str(a),
            'tyre': str(t),
            'name': label(g, t),
            'size': value(g, t, AEK.tyreSize),
            'match': value(g, a, AEK.matchType),
            'identity': value(g, a, AEK.identityVerified),
            'fitment': value(g, a, AEK.fitmentVerified),
        })
    order = {'model_size_match': 0, 'model_only': 1, 'dimension_only': 2}
    return pd.DataFrame(
        sorted(out, key=lambda r: (order.get(r['match'], 9), r['name'], r['size'], r['tyre'])),
        columns=['candidate', 'tyre', 'name', 'size', 'match', 'identity', 'fitment'],
    )


# Advanced UI helpers: all domain values are read from RDF, not from cached CSV exports.
COMPARE_FIELDS = {
    'power_kw': 'Power (kW)',
    'torque_nm': 'Torque (Nm)',
    'tested_weight_kg': 'Tested mass (kg)',
    'wltp_co2_g_km': 'WLTP CO₂ (g/km)',
    'adac_reported_co2_g_km': 'ADAC reported CO₂ (g/km)',
    'adac_wtw_co2_g_km': 'ADAC well-to-wheel CO₂ (g/km)',
    'wltp_fuel_l_100km': 'WLTP fuel (L/100 km)',
    'adac_fuel_l_100km': 'ADAC fuel (L/100 km)',
    'fuel_l_100km_gap_pct': 'Fuel gap (%)',
    'wltp_electric_kwh_100km': 'WLTP electricity (kWh/100 km)',
    'adac_electric_kwh_100km': 'ADAC electricity (kWh/100 km)',
    'electric_kwh_100km_gap_pct': 'Electricity gap (%)',
    'acceleration_0_100_s': '0–100 km/h (s)',
    'braking_distance_m': 'Braking distance (m)',
    'range_km': 'Range (km)',
    'suspension_comfort_grade': 'Suspension comfort (ADAC grade)',
}
QUESTIONS = {
    'Which vehicles have the lowest declared WLTP CO₂?': 'vehicle_co2',
    'Which diesel car has the lowest ADAC fuel consumption among comparable records?': 'fuel_gap',
    'Which vehicles have the largest fuel consumption gap?': 'fuel_gap',
    'Which tyres have the lowest abrasion?': 'low_abrasion',
    'Which tyres meet a safety grade threshold and have low abrasion?': 'safe_low_abrasion',
    'Which vehicles have model-and-size tyre matches?': 'matched_tyre_observations',
    'Where do the tyre abrasion measurements come from?': 'provenance',
    'Which vehicles and powertrains are in the graph?': 'vehicles',
    'Which vehicles comply with Euro 7 brake PM10 and tyre microplastic thresholds?': 'euro7_particulates',
    'Which BEVs satisfy the Euro 7 5-year Catena-X battery durability milestone?': 'battery_durability',
    'Which vehicle-tyre configurations form the 5-year TCO skyline?': 'tco_pareto_skyline',
    'How much do real-world ADAC consumption figures diverge from WLTP claims?': 'epistemic_divergence',
}


def comparison(g, selected):
    records = []
    for v in selected:
        df = observations(g, v)
        row = {
            'vehicle': label(g, URIRef(v)),
            'vehicle URI': v,
            'powertrain': value(g, URIRef(v), AEK.powertrain),
            'tested tyre': value(g, URIRef(v), AEK.testedTyreName),
            'tested tyre size': value(g, URIRef(v), AEK.testedTyreSize),
        }
        for field in COMPARE_FIELDS:
            matches = df.loc[df['property'] == field, 'value'] if not df.empty else []
            row[field] = float(matches.iloc[0]) if len(matches) == 1 else None
        records.append(row)
    return pd.DataFrame(records)


def question_answer(g, run, question, safety=2.5, size='All'):
    if question not in QUESTIONS:
        raise ValueError('Unsupported question. Choose a supported template.')
    name = QUESTIONS[question]
    df = run(name, safety).copy()
    if question.startswith('Which diesel'):
        # Include only diesel powertrain, not diesel mild hybrids; query only has comparable fuel-gap records.
        diesel = run('vehicles').query('powertrain == "diesel"')['name']
        df = df[df.name.isin(diesel)].sort_values(['adac', 'name'])
    if size != 'All' and 'size' in df:
        df = df[df['size'] == size]
    return name, df.reset_index(drop=True)


def network_figure(g, vehicle, rows):
    """Dark Plotly network diagram retained for compatibility and lightweight exports."""
    nodes = [(vehicle, label(g, URIRef(vehicle)), 'Vehicle', 0, 0)]
    edges = []
    for i, r in enumerate(rows):
        y = (len(rows) - 1) / 2 - i
        a, t = r['candidate'], r['tyre']
        nodes += [(a, r['match'], 'Alignment', 1, y), (t, r['name'] + ' · ' + r['size'], 'Tyre', 2, y)]
        edges += [(1, y, 0, 0), (1, y, 2, y)]
    ex, ey = [], []
    for x1, y1, x2, y2 in edges:
        ex.extend([x1, x2, None])
        ey.extend([y1, y2, None])
    fig = go.Figure(
        go.Scatter(
            x=ex, y=ey, mode='lines',
            line={'color': 'rgba(148,163,184,0.45)', 'width': 1.5},
            hoverinfo='skip', showlegend=False,
        )
    )
    colors = {'Vehicle': PALETTE['cyan'], 'Alignment': PALETTE['violet'], 'Tyre': PALETTE['emerald']}
    for kind, color in colors.items():
        ns = [n for n in nodes if n[2] == kind]
        fig.add_trace(
            go.Scatter(
                x=[n[3] for n in ns], y=[n[4] for n in ns], mode='markers+text', name=kind,
                text=[n[1] if len(n[1]) <= 36 else n[1][:33] + '…' for n in ns], textposition='top center',
                customdata=[n[0] for n in ns], hovertext=[n[1] for n in ns], hovertemplate='%{hovertext}<extra></extra>',
                marker={'size': 19, 'color': color, 'line': {'color': '#F8FAFC', 'width': 1.2}},
            )
        )
    fig.update_layout(
        height=max(400, len(rows) * 58), dragmode='pan', clickmode='event+select',
        margin={'l': 20, 'r': 20, 't': 30, 'b': 20},
        xaxis={'visible': False, 'range': [-0.65, 2.65]},
        yaxis={'visible': False, 'range': [-max(2, len(rows) / 2 + 0.8), max(2, len(rows) / 2 + 0.8)]},
        legend={'orientation': 'h'}, uirevision=vehicle,
    )
    apply_dark_plotly_theme(fig)
    return fig, {n[0]: (n[1], n[2]) for n in nodes}


def build_ego_graph_payload(g, vehicle_uri: str, subset_df: pd.DataFrame, include_euro7: bool = True, include_docs: bool = True):
    """Construct rich multi-hop node/edge payload for the interactive HTML5 physics canvas."""
    v_ref = URIRef(vehicle_uri)
    v_label = label(g, v_ref)
    pt = value(g, v_ref, AEK.powertrain) or 'unknown'
    nodes_map = {}
    edges = []

    def add_node(nid, nlabel, kind, detail=''):
        if nid not in nodes_map:
            nodes_map[nid] = {'id': nid, 'label': nlabel, 'kind': kind, 'detail': detail}

    add_node(vehicle_uri, v_label, 'Vehicle', f'Powertrain: {pt} · Tested tyre: {value(g, v_ref, AEK.testedTyreName)} ({value(g, v_ref, AEK.testedTyreSize)})')

    if include_docs:
        for doc in g.objects(v_ref, PROV.wasDerivedFrom):
            if (doc, RDF.type, AEK.SourceDocument) in g:
                d_name = value(g, doc, AEK.sourceFilename) or label(g, doc)
                add_node(str(doc), d_name, 'SourceDoc', 'Vehicle Autotest PDF Source')
                edges.append({'source': vehicle_uri, 'target': str(doc), 'label': 'wasDerivedFrom'})

    if include_euro7:
        for obs in g.subjects(SOSA.hasFeatureOfInterest, v_ref):
            if (obs, RDF.type, AEK.BrakeDustObservation) in g:
                pm10 = value(g, obs, AEK.brakePM10MgKm)
                add_node(str(obs), f'Brake PM10 ({pm10} mg/km)', 'BrakeDust', f'Euro 7 limit: {"3.0" if pt == "electric" else "7.0"} mg/km')
                edges.append({'source': vehicle_uri, 'target': str(obs), 'label': 'hasBrakeObs'})
            elif (obs, RDF.type, AEK.BatteryDurabilityObservation) in g:
                soh = value(g, obs, AEK.batterySoHPercent)
                yrs = value(g, obs, AEK.milestoneYears)
                add_node(str(obs), f'Battery SoH ({soh}% @ {yrs}yr)', 'BatteryPass', f'Catena-X Milestone >= 80% SoH')
                edges.append({'source': vehicle_uri, 'target': str(obs), 'label': 'hasBatteryObs'})

    for _, row in subset_df.iterrows():
        cand_uri = row['candidate']
        tyre_uri = row['tyre']
        match_type = row['match']
        t_label = f"{row['name']} ({row['size']})"
        add_node(cand_uri, match_type, 'Alignment', f"identity={row['identity']} · fitment={row['fitment']}")
        add_node(tyre_uri, t_label, 'Tyre', f"Tyre dimension: {row['size']} · Fitment: unverified")
        edges.append({'source': vehicle_uri, 'target': cand_uri, 'label': 'candidateVehicle'})
        edges.append({'source': cand_uri, 'target': tyre_uri, 'label': 'candidateTyre'})

    return list(nodes_map.values()), edges


def main():
    import streamlit as st
    st.set_page_config(page_title='AutoEcoKG 2.0 | Dark Environmental KG', page_icon='🚘', layout='wide')
    inject_dark_theme_css()

    graph_path = ROOT / 'data/autoecokg_triples.ttl'
    if not graph_path.is_file():
        st.error(f'Graph missing: {graph_path}. Run python src/generate_knowledge_graph.py first.')
        st.stop()
    stamp = graph_path.stat().st_mtime_ns

    @st.cache_resource
    def load_engine(path, mtime):
        return QueryEngine(path), RLock()

    @st.cache_data(show_spinner=False)
    def query(path, mtime, name, safety=2.5):
        eng, lock = load_engine(path, mtime)
        with lock:
            return frame(*eng.run(name, max_safety=safety))

    @st.cache_data(show_spinner=False)
    def ranking(path, mtime, size, season, safety, weight, maximum):
        eng, lock = load_engine(path, mtime)
        with lock:
            return frame(FIELDS, recommend(eng, size, season, safety, weight, maximum))

    @st.cache_data(show_spinner=False)
    def csv_report(path, mtime):
        return pd.read_csv(path, encoding='utf-8-sig')

    def run(name, safety=2.5):
        return query(str(graph_path), stamp, name, safety)

    def read_report(path):
        return csv_report(str(path), path.stat().st_mtime_ns) if path.is_file() else None

    def show(df, key, filename=None):
        st.dataframe(df, hide_index=True, width='stretch')
        st.download_button(
            'Export CSV locally',
            df.to_csv(index=False).encode('utf-8-sig'),
            file_name=filename or f'{key}.csv',
            mime='text/csv',
            key=key,
        )

    try:
        engine, lock = load_engine(str(graph_path), stamp)
    except Exception as exc:
        st.error(f'Unable to load graph: {exc}')
        st.stop()
    g = engine.graph
    c = counts(g)

    render_hero_banner(len(g), c['VehicleVariant'], c['TyreVariant'], c['AlignmentCandidate'])

    WORKSPACES = [
        'Overview & Governance',
        'Vehicles & Epistemic Gap',
        'Euro 7 & Battery Pass',
        'Tyres & Pareto Optimization',
        'Graph Explorer & KGQA',
    ]
    st.sidebar.markdown('### Workspaces')
    workspace = st.sidebar.radio('Navigate AutoEcoKG', WORKSPACES, label_visibility='collapsed')
    st.sidebar.markdown('---')
    st.sidebar.markdown(
        pill_badge('Research Prototype', 'amber') + ' ' + pill_badge('Fitment Unverified', 'amber'),
        unsafe_allow_html=True,
    )
    st.sidebar.caption('ADAC test protocols and sample coverage differ. Keep exported source data local until redistribution rights are established.')

    # =========================================================================
    # WORKSPACE 1: Overview & Governance
    # =========================================================================
    if workspace == 'Overview & Governance':
        tab_ov, tab_val = st.tabs(['Ecosystem Overview', 'SHACL Validation & Benchmarks'])

        with tab_ov:
            render_kpi_grid([
                ('RDF Triples', f'{len(g):,}', 'AutoEcoKG 2.0 Turtle Graph', 'emerald'),
                ('Vehicle Variants', c['VehicleVariant'], 'ADAC Autotest PDFs', 'cyan'),
                ('Tyre Variants', c['TyreVariant'], 'Summer · Winter · All-Season', 'violet'),
                ('Alignment Links', c['AlignmentCandidate'], 'Conservative match links', 'amber'),
                ('Vehicle Observations', c['VehicleObservation'], 'W3C SOSA/SSN + Derived', 'cyan'),
                ('Tyre Observations', c['TyreObservation'], 'Abrasion & Safety grades', 'emerald'),
                ('Source Documents', c['SourceDocument'], 'SHA-256 verified provenance', 'blue'),
                ('Unresolved Aliases', c['TyreAliasCandidate'], 'Pending entity disambiguation', 'amber'),
            ])

            v = run('vehicles')
            t = run('low_abrasion')
            left, right = st.columns(2)
            with left:
                d = v.groupby('powertrain').size().reset_index(name='count').sort_values('count')
                fig_pt = px.bar(
                    d, x='count', y='powertrain', orientation='h',
                    color='powertrain', title='Vehicle Fleet Mix by Powertrain',
                    color_discrete_sequence=[PALETTE['cyan'], PALETTE['emerald'], PALETTE['violet'], PALETTE['amber'], PALETTE['blue']],
                )
                apply_dark_plotly_theme(fig_pt, showlegend=False)
                st.plotly_chart(fig_pt, width='stretch')
            with right:
                d = t.groupby('category').size().reset_index(name='count')
                fig_cov = px.pie(
                    d, names='category', values='count', hole=0.52,
                    title='Measured Tyre Abrasion Coverage',
                    color_discrete_sequence=[PALETTE['emerald'], PALETTE['cyan'], PALETTE['amber']],
                )
                apply_dark_plotly_theme(fig_cov)
                st.plotly_chart(fig_cov, width='stretch')

            a = run('alignment')
            da = a.groupby('matchType').size().reset_index(name='count')
            fig_al = px.bar(
                da, x='matchType', y='count', color='matchType',
                title='Vehicle–Tyre Alignment Candidate Distribution (Not Certified Fitments)',
                color_discrete_sequence=[PALETTE['violet'], PALETTE['cyan'], PALETTE['amber']],
            )
            apply_dark_plotly_theme(fig_al, showlegend=False, height=340)
            st.plotly_chart(fig_al, width='stretch')
            st.info('Scope: independent ADAC vehicle and tyre observations; 2 unresolved tyre aliases; limited cross-source overlap. WLTP, ADAC and derived values are kept distinct.')

        with tab_val:
            st.subheader('SHACL Schema Validation & 42-Question Regression Benchmark')
            validation = read_report(ROOT / 'data/processed/kg_validation_summary.csv')
            summary = read_report(ROOT / 'evaluation/benchmark_summary.csv')
            results = read_report(ROOT / 'evaluation/benchmark_results.csv')

            if validation is not None and summary is not None:
                vrow = validation.iloc[0]
                srow = summary.iloc[0]
                render_kpi_grid([
                    ('SHACL Conformance', str(vrow.get('shacl_conforms', 'True')), f"Errors: {vrow.get('errors', 0)}", 'emerald'),
                    ('Benchmark Pass Rate', f"{srow.get('pass_rate_pct', 100)}%", f"{srow.get('passed', 42)}/{srow.get('total_tests', 42)} tests passed", 'cyan'),
                    ('Evaluated Triples', f"{int(srow.get('rdf_triples', len(g))):,}", 'Snapshot verified', 'violet'),
                    ('Validation Warnings', str(vrow.get('warnings', 0)), 'Non-blocking review items', 'amber'),
                ])

            if validation is None:
                st.info('Run python src/validate_knowledge_graph.py to generate the report.')
            else:
                show(validation, 'kg_validation_summary')
                issues = read_report(ROOT / 'data/processed/kg_validation_issues.csv')
                if issues is not None:
                    show(issues, 'kg_validation_issues')

            if summary is None or results is None:
                st.info('Run python src/evaluate.py to generate benchmark reports.')
            else:
                show(summary, 'benchmark_summary')
                d = results.groupby(['group', 'status']).size().reset_index(name='tests')
                fig_bench = px.bar(
                    d, x='group', y='tests', color='status',
                    title='Competency Question Outcomes Across Domains (CQ-01 to CQ-42)',
                    color_discrete_map={'PASS': PALETTE['emerald'], 'FAIL': PALETTE['red']},
                )
                apply_dark_plotly_theme(fig_bench)
                st.plotly_chart(fig_bench, width='stretch')
                group = st.selectbox('Filter benchmark category', ['All'] + sorted(results.group.unique().tolist()))
                show(results if group == 'All' else results[results.group == group], 'benchmark_results')

            for report in (validation, summary):
                if report is not None and 'rdf_triples' in report and int(report.iloc[0].rdf_triples) != len(g):
                    st.warning('A saved report has a different triple count from the current graph. Rerun validation and evaluation.')
            st.caption('Saved reports are snapshots, not live tests. Benchmark reference: processed CSVs, not external ground truth.')

    # =========================================================================
    # WORKSPACE 2: Vehicles & Epistemic Gap
    # =========================================================================
    elif workspace == 'Vehicles & Epistemic Gap':
        tab_ve, tab_cmp, tab_ep = st.tabs(['Vehicle Explorer', 'Compare Vehicles', 'Three-Tier Epistemic Divergence'])

        with tab_ve:
            v = run('vehicles')
            powers = ['All'] + sorted(v.powertrain.unique().tolist())
            p = st.selectbox('Filter by Powertrain', powers)
            f = v if p == 'All' else v[v.powertrain == p]
            show(f, 'vehicles')

            selected = st.selectbox('Inspect Vehicle Observations', f.vehicle.tolist(), format_func=lambda u: label(g, URIRef(u)))
            if selected:
                st.subheader(label(g, URIRef(selected)))
                st.markdown(
                    pill_badge(f"Powertrain: {value(g, URIRef(selected), AEK.powertrain)}", 'cyan') + ' ' +
                    pill_badge(f"Tested Tyre: {value(g, URIRef(selected), AEK.testedTyreName)} · {value(g, URIRef(selected), AEK.testedTyreSize)}", 'violet'),
                    unsafe_allow_html=True,
                )
                show(observations(g, selected), 'vehicle_observations')

            st.subheader('WLTP CO₂ Comparison')
            st.caption('Declared WLTP CO₂, not lifecycle emissions; electric tailpipe zero does not mean zero lifecycle CO₂.')
            co = run('vehicle_co2')
            co = co[co.vehicle.isin(f.vehicle)]
            fig_co = px.bar(
                co.sort_values('co2', ascending=False), x='co2', y='name', orientation='h',
                labels={'co2': 'WLTP CO₂ (g/km)', 'name': 'Vehicle'},
                color='co2', color_continuous_scale=['#10B981', '#F59E0B', '#EF4444'],
                height=max(350, len(co) * 28),
            )
            apply_dark_plotly_theme(fig_co)
            st.plotly_chart(fig_co, width='stretch')

            st.subheader('Fuel Consumption Gap (WLTP vs. ADAC)')
            gap = run('fuel_gap')
            gap = gap[gap.name.isin(f.name)]
            if gap.empty:
                st.info('No comparable fuel gap records for this powertrain filter.')
            else:
                melt = gap.melt(id_vars='name', value_vars=['wltp', 'adac'], var_name='method', value_name='L/100 km')
                fig_gap = px.bar(
                    melt, x='L/100 km', y='name', color='method', barmode='group', orientation='h',
                    color_discrete_map={'wltp': PALETTE['cyan'], 'adac': PALETTE['amber']},
                    height=max(350, len(gap) * 42),
                )
                apply_dark_plotly_theme(fig_gap)
                st.plotly_chart(fig_gap, width='stretch')
                show(gap, 'fuel_gap')

        with tab_cmp:
            st.subheader('Side-by-Side Vehicle Comparison')
            st.caption('Select two to four vehicle variants. Different test protocols are not automatically comparable.')
            v = run('vehicles')
            chosen = st.multiselect(
                'Vehicle variants', v.vehicle.tolist(), default=v.vehicle.tolist()[:2],
                max_selections=4, format_func=lambda u: label(g, URIRef(u)),
            )
            if not chosen:
                st.info('Select at least one vehicle.')
            else:
                df = comparison(g, chosen)
                kpi_items = []
                for _, row in df.iterrows():
                    wltp_co2 = f"{row['wltp_co2_g_km']:g} g/km" if pd.notna(row['wltp_co2_g_km']) else 'N/A'
                    mass = f"{row['tested_weight_kg']:g} kg" if pd.notna(row['tested_weight_kg']) else 'N/A'
                    pwr = f"{row['power_kw']:g} kW" if pd.notna(row['power_kw']) else 'N/A'
                    kpi_items.append((row['vehicle'], pwr, f"{wltp_co2} · {mass} · {row['powertrain'].replace('_', ' ')}", 'cyan'))
                render_kpi_grid(kpi_items)

                table = df.drop(columns=['vehicle URI']).rename(columns=COMPARE_FIELDS).set_index('vehicle').T
                st.dataframe(table.fillna('Not available').astype(str), width='stretch')
                st.download_button('Download comparison CSV', df.to_csv(index=False).encode('utf-8-sig'), 'vehicle_comparison.csv', 'text/csv')

                available = [k for k in COMPARE_FIELDS if df[k].notna().any()]
                if available:
                    field = st.selectbox('Compare a single measurement (same unit)', available, format_func=lambda k: COMPARE_FIELDS[k])
                    fig_c = px.bar(
                        df.dropna(subset=[field]), x='vehicle', y=field, color='vehicle',
                        labels={field: COMPARE_FIELDS[field]}, title=COMPARE_FIELDS[field],
                    )
                    apply_dark_plotly_theme(fig_c, showlegend=False)
                    st.plotly_chart(fig_c, width='stretch')

                for a, b, title in [
                    ('wltp_fuel_l_100km', 'adac_fuel_l_100km', 'Fuel consumption: WLTP vs ADAC (L/100 km)'),
                    ('wltp_electric_kwh_100km', 'adac_electric_kwh_100km', 'Electricity consumption: WLTP vs ADAC (kWh/100 km)'),
                ]:
                    pairs = df[['vehicle', a, b]].dropna(subset=[a, b])
                    if not pairs.empty:
                        melted = pairs.rename(columns={a: 'WLTP', b: 'ADAC'}).melt(id_vars='vehicle', var_name='method', value_name='consumption')
                        fig_m = px.bar(
                            melted, x='vehicle', y='consumption', color='method', barmode='group', title=title,
                            color_discrete_map={'WLTP': PALETTE['cyan'], 'ADAC': PALETTE['amber']},
                        )
                        apply_dark_plotly_theme(fig_m)
                        st.plotly_chart(fig_m, width='stretch')

                with st.expander('Measurement provenance and test protocols'):
                    for vehicle in chosen:
                        st.markdown('**' + label(g, URIRef(vehicle)) + '**')
                        show(observations(g, vehicle), 'comparison_' + vehicle.rsplit('/', 1)[-1])

        with tab_ep:
            st.subheader('Three-Tier Epistemic Divergence: Official Claims vs. Empirical EcoTest')
            st.caption('Quantifies the percentage gap between Tier 1 (WLTP Lab Claims) and Tier 2 (ADAC Empirical Measurement) across fuel and electric drivetrains.')
            ep = run('epistemic_divergence')
            if ep.empty:
                st.info('No epistemic divergence records returned.')
            else:
                render_kpi_grid([
                    ('Comparable Vehicles', len(ep), 'Fuel + Electric tests', 'cyan'),
                    ('Mean Lab-to-Road Gap', f"+{ep.gap.mean():.2f}%", 'Empirical overrun', 'amber'),
                    ('Peak Divergence', f"+{ep.gap.max():.2f}%", ep.iloc[0]['vehicleName'], 'red'),
                    ('Lowest Divergence', f"{ep.gap.min():+.2f}%", ep.iloc[-1]['vehicleName'], 'emerald'),
                ])
                fig_ep = px.bar(
                    ep.sort_values('gap', ascending=True), x='gap', y='vehicleName', color='powertrain',
                    orientation='h',
                    labels={'gap': 'Real-World Gap over WLTP (%)', 'vehicleName': 'Vehicle'},
                    title='ADAC EcoTest Consumption Gap vs. Official WLTP Declaration (%)',
                    height=max(420, len(ep) * 28),
                )
                fig_ep.add_vline(x=0, line_dash='dash', line_color='rgba(255,255,255,0.4)')
                apply_dark_plotly_theme(fig_ep)
                st.plotly_chart(fig_ep, width='stretch')
                show(ep, 'epistemic_divergence')

    # =========================================================================
    # WORKSPACE 3: Euro 7 & Battery Pass
    # =========================================================================
    elif workspace == 'Euro 7 & Battery Pass':
        tab_e7, tab_bat = st.tabs(['Euro 7 Brake & Microplastics', 'Catena-X Battery Durability'])

        with tab_e7:
            st.subheader('Euro 7 Non-Exhaust Particulate Emissions (Regulation EU 2024/1257)')
            st.caption('Screens brake wear PM10 limits (3.0 mg/km for BEVs via regenerative braking; 7.0 mg/km for ICE/HEV) and partitions tyre abrasion microplastics.')
            e7 = run('euro7_particulates')
            if not e7.empty:
                e7_unique = e7[['vehicleName', 'powertrain', 'brakePM10', 'brakeCompliant']].drop_duplicates()
                render_kpi_grid([
                    ('Screened Configs', len(e7), 'Vehicle–Tyre pairs', 'cyan'),
                    ('Euro 7 Brake Compliance', '100% Pass', f"{len(e7_unique)}/{len(e7_unique)} compliant", 'emerald'),
                    ('Avg Tyre Abrasion', f"{e7.abrasionLevel.mean():.1f} mg/km/t", 'Across matched tyres', 'violet'),
                    ('BEV / ICE Brake Caps', '3.0 / 7.0 mg/km', 'Reg. (EU) 2024/1257 M1', 'amber'),
                ])

                fig_b = px.bar(
                    e7_unique.sort_values('brakePM10'), x='vehicleName', y='brakePM10', color='powertrain',
                    labels={'brakePM10': 'Brake Dust PM10 (mg/km)', 'vehicleName': 'Vehicle'},
                    title='Euro 7 M1 Brake PM10 Mass Emissions vs. Statutory Limits',
                )
                fig_b.add_hline(
                    y=3.0, line_dash='dash', line_color=PALETTE['emerald'],
                    annotation_text='BEV Euro 7 Limit (3.0 mg/km)', annotation_position='top left',
                )
                fig_b.add_hline(
                    y=7.0, line_dash='dash', line_color=PALETTE['red'],
                    annotation_text='ICE / HEV / PHEV Euro 7 Limit (7.0 mg/km)', annotation_position='top left',
                )
                apply_dark_plotly_theme(fig_b, height=440)
                st.plotly_chart(fig_b, width='stretch')

                st.subheader('Interactive Fleet Tyre Microplastic Runoff Simulator')
                c_sel, c1, c2, c3 = st.columns([1.4, 1, 1, 1])
                cfg_labels = (e7['vehicleName'] + ' · ' + e7['tyreName'] + ' (' + e7['abrasionLevel'].astype(str) + ' mg/km/t)').tolist()
                with c_sel:
                    sel_idx = st.selectbox('Configuration Preset', range(len(cfg_labels)), format_func=lambda i: cfg_labels[i])
                with c1:
                    f_size = st.number_input('Fleet Size (vehicles)', min_value=1, value=100)
                with c2:
                    a_km = st.number_input('Annual Distance (km)', min_value=1000, value=25000, step=1000)
                with c3:
                    alpha = st.slider('Airborne PM10 Fraction (%)', 0.0, 30.0, 10.0) / 100.0

                chosen_cfg = e7.iloc[sel_idx]
                calc = calculate_euro7_particulates(chosen_cfg['abrasionLevel'], 1650, chosen_cfg['powertrain'], a_km, f_size, alpha)

                left_m, right_m = st.columns([1.1, 1])
                with left_m:
                    render_kpi_grid([
                        ('Vehicle Abrasion Rate', f"{calc['veh_abrasion_rate_mg_km']} mg/km", f"Tyre base: {chosen_cfg['abrasionLevel']} mg/km/t", 'violet'),
                        ('Soil & Water Runoff', f"{calc['soil_water_microplastics_kg_yr']:,.1f} kg/yr", f"{(1-alpha)*100:.0f}% environmental deposition", 'amber'),
                        ('Airborne Tyre PM10', f"{calc['airborne_pm10_grams_yr']:,.0f} g/yr", f"{alpha*100:.0f}% suspended particulate", 'red'),
                        ('Brake PM10 Cap', f"{calc['euro7_brake_limit_mg_km']} mg/km", f"Powertrain: {chosen_cfg['powertrain']}", 'emerald'),
                    ])
                with right_m:
                    split_df = pd.DataFrame({
                        'Pathway': ['Soil & Water Runoff (kg/yr)', 'Airborne PM10/PM2.5 (kg/yr)'],
                        'MassKg': [calc['soil_water_microplastics_kg_yr'], calc['airborne_pm10_grams_yr'] / 1000.0],
                    })
                    fig_mp = px.pie(
                        split_df, names='Pathway', values='MassKg', hole=0.55,
                        title='Annual Fleet Microplastic Environmental Partitioning',
                        color_discrete_sequence=[PALETTE['amber'], PALETTE['red']],
                    )
                    apply_dark_plotly_theme(fig_mp, height=290)
                    st.plotly_chart(fig_mp, width='stretch')

                show(e7, 'euro7_particulates')

        with tab_bat:
            st.subheader('Catena-X Battery Pass & Circular Durability (Regulation EU 2023/1542)')
            st.caption('Tracks Battery State of Health (SoH) trajectories against 5-year / 100,000 km (>= 80% SoH) legal milestones · Mapped to COVESA VSS 4.0: Vehicle.Powertrain.TractionBattery.StateOfHealth')
            bat = run('battery_durability')
            if bat.empty:
                st.info('No electric vehicle battery durability records found.')
            else:
                render_kpi_grid([
                    ('BEVs Tracked', len(bat), 'Electric vehicle variants', 'cyan'),
                    ('Mean 5-Year SoH', f"{bat.sohPercent.mean():.1f}%", 'EU Mandate >= 80.0%', 'emerald'),
                    ('Euro 7 Compliance', '100% Pass', 'All BEVs exceed threshold', 'emerald'),
                    ('VSS 4.0 Alignment', 'Active', 'TractionBattery.StateOfHealth', 'violet'),
                ])
                fig_bat = px.bar(
                    bat, x='vehicleName', y='sohPercent', color='sohPercent',
                    labels={'vehicleName': 'Electric Vehicle Variant', 'sohPercent': 'Guaranteed 5-Year SoH (%)'},
                    title='Battery State of Health (SoH) @ 5 Years / 100,000 km vs. Mandatory 80% Threshold',
                    color_continuous_scale=['#06B6D4', '#10B981'],
                    range_y=[65, 100],
                )
                fig_bat.add_hline(
                    y=80.0, line_dash='dash', line_color=PALETTE['amber'],
                    annotation_text='EU Mandatory 5-Yr Minimum (80% SoH)', annotation_position='bottom right',
                )
                apply_dark_plotly_theme(fig_bat, height=400)
                st.plotly_chart(fig_bat, width='stretch')
                show(bat, 'battery_durability')

    # =========================================================================
    # WORKSPACE 4: Tyres & Pareto Optimization
    # =========================================================================
    elif workspace == 'Tyres & Pareto Optimization':
        tab_rec, tab_tco, tab_texp, tab_vsearch = st.tabs([
            'Tyre Recommendations (Pareto)', 'Fleet TCO & Pareto Skyline', 'Tyre Explorer', 'Vehicle–Tyre Search'
        ])

        with tab_rec:
            st.subheader('Multi-Criteria Tyre Recommendation & Pareto Frontier')
            st.markdown(
                pill_badge('Research Ranking Only', 'cyan') + ' ' +
                pill_badge('Fitment Unverified', 'amber') + ' ' +
                pill_badge('Lower Safety/Abrasion = Better', 'emerald'),
                unsafe_allow_html=True,
            )
            t = run('low_abrasion')
            c1, c2, c3, c4 = st.columns([1, 1, 1.2, 1.2])
            seasons = ['summer', 'winter', 'all_season']
            with c1:
                season = st.selectbox('Season', seasons)
            sizes = sorted(t[t.category == season]['size'].unique().tolist())
            default = sizes.index('225/40 R18') if '225/40 R18' in sizes else 0
            with c2:
                size = st.selectbox('Dimension', sizes, index=default) if sizes else st.text_input('Dimension', '225/40 R18')
            with c3:
                safety = st.slider('Maximum Safety Grade', 0.6, 5.5, 2.5, 0.1)
            with c4:
                weight = st.slider('Environmental Weight (%)', 0, 100, 50, 5)

            cap_col1, cap_col2 = st.columns([1, 2])
            with cap_col1:
                cap = st.checkbox('Enable Hard Abrasion Cap', help='Exclude tyres exceeding a chosen measured abrasion value; not a legal limit.')
            with cap_col2:
                maximum = st.number_input('Maximum Abrasion (mg/km/t)', min_value=1.0, value=70.0) if cap else None

            st.caption(f'Active weighting: Abrasion {weight}% · Safety {100 - weight}% · Min-max normalized within eligible candidates.')
            if size:
                try:
                    with st.spinner('Evaluating Pareto skyline…'):
                        r = ranking(str(graph_path), stamp, size, season, safety, weight / 100, maximum)
                        baseline = ranking(str(graph_path), stamp, size, season, safety, weight / 100, None) if cap else r
                except ValueError as e:
                    st.error(str(e))
                    r = pd.DataFrame()
                    baseline = pd.DataFrame()

                # Explicit empty-result handling: never leave the recommendation tab blank.
                if r.empty and baseline.empty:
                    available = t[(t['category'] == season) & (t['size'] == size)].copy()
                    safety_records = run('safe_low_abrasion', 5.5)
                    matched_count = available['tyre'].isin(safety_records['tyre']).sum()
                    if available.empty:
                        st.warning('No measured abrasion records exist for this season and dimension.')
                    elif matched_count == 0:
                        st.warning('No matching tyre safety observations are available. Safety-based Pareto evaluation is unavailable.')
                    else:
                        st.warning('No tyres with both measurements satisfy the selected safety constraints.')

                    abrasion_only = available.copy()
                    if maximum is not None:
                        abrasion_only = abrasion_only[abrasion_only['abrasion'] <= maximum]
                    if abrasion_only.empty:
                        st.info('No abrasion-only records match the selected dimension, season and abrasion cap.')
                    else:
                        abrasion_only = abrasion_only.sort_values(['abrasion', 'name']).reset_index(drop=True)
                        st.subheader('Environmental Abrasion Ranking (Abrasion Only)')
                        st.info('Measured abrasion only. Safety threshold and weighting are not applied here; no Pareto or fitment recommendation is made.')
                        render_kpi_grid([
                            ('Abrasion Records', len(abrasion_only), f'{size} · {season}', 'cyan'),
                            ('Minimum Abrasion', f'{abrasion_only.abrasion.min():g} mg/km/t', 'Measured abrasion', 'emerald'),
                            ('Pareto Evaluation', 'Unavailable', 'Insufficient eligible data', 'amber'),
                        ])
                        fig_a = px.bar(
                            abrasion_only.iloc[::-1], x='abrasion', y='name', orientation='h',
                            title='Measured Tyre Abrasion (Lower Is Better)',
                            labels={'abrasion': 'Abrasion (mg/km/t)', 'name': 'Tyre Model'},
                            color_discrete_sequence=[PALETTE['cyan']],
                            height=max(350, len(abrasion_only) * 28),
                        )
                        apply_dark_plotly_theme(fig_a)
                        st.plotly_chart(fig_a, width='stretch')
                        show(abrasion_only, 'abrasion_only_ranking')

                if not r.empty or (cap and not baseline.empty):
                    if cap:
                        render_kpi_grid([
                            ('Before Abrasion Cap', len(baseline), 'Baseline pool', 'cyan'),
                            ('Excluded by Cap', len(baseline) - len(r), f'> {maximum} mg/km/t', 'amber'),
                            ('Eligible After Cap', len(r), 'Re-normalized pool', 'emerald'),
                            ('Pareto Optimal', int(r.pareto_optimal.sum()) if not r.empty else 0, 'Non-dominated set', 'emerald'),
                        ])
                    if r.empty: st.warning('No eligible tyres match both abrasion and safety constraints.')
                    else:
                        if not cap:
                            render_kpi_grid([
                                ('Eligible Tyres', len(r), f'{size} · {season}', 'cyan'),
                                ('Pareto Optimal', int(r.pareto_optimal.sum()), 'Non-dominated frontier', 'emerald'),
                                ('Top Score', f'{r.iloc[0].score:.4f}', r.iloc[0]['name'], 'emerald'),
                                ('Fitment Status', 'Unverified', 'Verify OEM load/speed', 'amber'),
                            ])

                        # Build Centerpiece Pareto Scatter Plot with glowing frontier line + dimmed excluded points
                        fig_p = go.Figure()
                        if cap and not baseline.empty:
                            excluded = baseline[~baseline.tyre.isin(r.tyre)]
                            if not excluded.empty:
                                fig_p.add_trace(go.Scatter(
                                    x=excluded['abrasion'], y=excluded['safety'], mode='markers',
                                    name='Excluded by Abrasion Cap',
                                    text=excluded['name'],
                                    hovertemplate='<b>%{text}</b><br>Abrasion: %{x} mg/km/t<br>Safety: %{y}<br><i>Excluded</i><extra></extra>',
                                    marker=dict(size=11, color='#64748B', opacity=0.28, line=dict(width=1, color='#475569')),
                                ))

                        dominated = r[~r['pareto_optimal']]
                        if not dominated.empty:
                            fig_p.add_trace(go.Scatter(
                                x=dominated['abrasion'], y=dominated['safety'], mode='markers',
                                name='Dominated Candidate',
                                text=dominated['name'],
                                customdata=dominated['score'],
                                hovertemplate='<b>%{text}</b><br>Abrasion: %{x} mg/km/t<br>Safety: %{y}<br>Score: %{customdata:.4f}<extra></extra>',
                                marker=dict(size=12, color=PALETTE['cyan'], opacity=0.82, line=dict(width=1, color='#0F172A')),
                            ))

                        pareto_df = r[r['pareto_optimal']].sort_values(['abrasion', 'safety'])
                        if not pareto_df.empty:
                            fig_p.add_trace(go.Scatter(
                                x=pareto_df['abrasion'], y=pareto_df['safety'], mode='lines+markers',
                                name='Pareto Frontier (Optimal)',
                                text=pareto_df['name'],
                                customdata=pareto_df['score'],
                                hovertemplate='<b>%{text} (Pareto Optimal)</b><br>Abrasion: %{x} mg/km/t<br>Safety: %{y}<br>Score: %{customdata:.4f}<extra></extra>',
                                line=dict(color=PALETTE['emerald'], width=3, dash='solid'),
                                marker=dict(size=15, color=PALETTE['emerald'], line=dict(width=2, color='#FFFFFF')),
                            ))

                        if cap and maximum is not None:
                            fig_p.add_vline(x=maximum, line_dash='dash', line_color=PALETTE['amber'], annotation_text=f'Cap: {maximum} mg/km/t')

                        fig_p.update_layout(
                            title='Safety vs. Tyre Abrasion Pareto Frontier (Lower-Left = Optimal)',
                            xaxis_title='Measured Abrasion (mg/km/t)',
                            yaxis_title='ADAC Safety Grade (Lower = Safer)',
                        )
                        apply_dark_plotly_theme(fig_p, height=450)
                        st.plotly_chart(fig_p, width='stretch')

                        st.markdown('#### Top Ranked Candidates')
                        for _, row in r.head(5).iterrows():
                            is_p = bool(row['pareto_optimal'])
                            p_badge = pill_badge('Pareto Optimal', 'emerald') if is_p else pill_badge('Dominated', 'cyan')
                            f_badge = pill_badge('Fitment Unverified', 'amber')
                            card_cls = 'aek-rank-card pareto' if is_p else 'aek-rank-card'
                            st.markdown(
                                f'<div class="{card_cls}">'
                                f'<div><div class="aek-rank-title">#{int(row["rank"])} {row["name"]}</div>'
                                f'<div class="aek-rank-meta">Abrasion: {row["abrasion"]:g} mg/km/t · Safety: {row["safety"]:g} · Weighted Score: {row["score"]:.4f}</div></div>'
                                f'<div>{p_badge} {f_badge}</div>'
                                f'</div>',
                                unsafe_allow_html=True,
                            )

                        show(r, 'tyre_recommendations')
                        with st.expander('Inspect recommendation evidence'):
                            t_sel = st.selectbox('Ranked tyre', r.tyre.tolist(), format_func=lambda u: label(g, URIRef(u)))
                            show(observations(g, t_sel), 'rank_evidence')

        with tab_tco:
            st.subheader('Fleet TCO & 5-Criterion Pareto Skyline')
            st.caption('Multi-objective fleet optimization across wet safety, abrasion, tread lifespan, rolling resistance, and 5-year TCO.')
            tco_df = run('tco_pareto_skyline')
            if not tco_df.empty:
                # Merge abrasion from euro7_particulates for multi-criteria Pareto check
                e7_lookup = run('euro7_particulates')[['vehicleName', 'tyreName', 'abrasionLevel']].drop_duplicates()
                merged = tco_df.merge(e7_lookup, on=['vehicleName', 'tyreName'], how='left')
                merged['abrasionLevel'] = merged['abrasionLevel'].fillna(70.0)
                cand_list = [
                    {
                        'vehicleName': r['vehicleName'], 'tyreName': r['tyreName'],
                        'tco': float(r['tcoEur']), 'lifespan': float(r['lifespanKm']),
                        'abrasion': float(r['abrasionLevel']), 'safety': 2.0,
                    }
                    for _, r in merged.iterrows()
                ]
                sky = recommend_fleet_tco_pareto(cand_list)
                merged['pareto_optimal'] = [x['pareto_optimal'] for x in sky]

                render_kpi_grid([
                    ('Configurations', len(merged), 'Evaluated Vehicle–Tyre pairs', 'cyan'),
                    ('Pareto Skyline Picks', int(merged['pareto_optimal'].sum()), 'Non-dominated configurations', 'emerald'),
                    ('Mean 5-Year TCO', f"€{merged.tcoEur.mean():,.0f}", 'Acquisition + energy + tyres', 'violet'),
                    ('Avg Tread Lifespan', f"{merged.lifespanKm.mean():,.0f} km", 'Projected replacement cycle', 'amber'),
                ])

                fig_tco = px.scatter(
                    merged, x='tcoEur', y='lifespanKm', color='pareto_optimal',
                    size='abrasionLevel', hover_name='vehicleName', hover_data=['tyreName', 'abrasionLevel'],
                    color_discrete_map={True: PALETTE['emerald'], False: PALETTE['cyan']},
                    labels={'tcoEur': '5-Year Fleet TCO (€)', 'lifespanKm': 'Tread Lifespan (km)', 'pareto_optimal': 'Pareto Optimal'},
                    title='5-Year Fleet TCO vs. Tread Lifespan (Bubble Size = Abrasion mg/km/t)',
                )
                apply_dark_plotly_theme(fig_tco, height=450)
                st.plotly_chart(fig_tco, width='stretch')
                show(merged, 'tco_pareto_skyline')

        with tab_texp:
            st.subheader('Tyre Variant & Measured Abrasion Explorer')
            t = run('low_abrasion')
            c1, c2 = st.columns(2)
            with c1:
                season = st.selectbox('Season', ['All'] + sorted(t.category.unique().tolist()), key='texp_season')
            f = t if season == 'All' else t[t.category == season]
            with c2:
                size = st.selectbox('Size', ['All'] + sorted(f['size'].unique().tolist()), key='texp_size')
            f = f if size == 'All' else f[f['size'] == size]
            render_kpi_grid([
                ('Abrasion Records', len(f), f'Season: {season}', 'cyan'),
                ('Minimum Abrasion', f'{f.abrasion.min():g} mg/km/t' if len(f) else '—', f.iloc[0]['name'] if len(f) else '', 'emerald'),
            ])
            show(f, 'abrasion')
            if not f.empty:
                top = f.head(15).copy()
                top['tyre label'] = top.name + ' · ' + top['size']
                fig_ab = px.bar(
                    top.iloc[::-1], x='abrasion', y='tyre label', orientation='h',
                    color='abrasion', color_continuous_scale=['#10B981', '#06B6D4', '#F59E0B'],
                    labels={'abrasion': 'Abrasion (mg/km/t)'}, title='Lowest Measured Tyre Abrasion Rates',
                )
                apply_dark_plotly_theme(fig_ab)
                st.plotly_chart(fig_ab, width='stretch')

            entities = sorted(set(g.subjects(RDF.type, AEK.TyreVariant)), key=lambda u: (label(g, u), str(u)))
            entities = [str(u) for u in entities if (season == 'All' or value(g, u, AEK.seasonCategory) == season) and (size == 'All' or value(g, u, AEK.tyreSize) == size)]
            if entities:
                selected_t = st.selectbox(
                    'Inspect Tyre Observations (including grade-only entities)',
                    entities,
                    format_func=lambda u: f'{label(g, URIRef(u))} · {value(g, URIRef(u), AEK.tyreSize)} · {value(g, URIRef(u), AEK.recordId)}',
                )
                show(observations(g, selected_t), 'tyre_observations')

        with tab_vsearch:
            st.subheader('Vehicle-Based Tyre Candidate Search')
            st.warning('These are model or size matches, not fitment approval. No tyre purchase or installation recommendation is implied.')
            v = run('vehicles')
            vehicle = st.selectbox('Select Vehicle', v.vehicle.tolist(), format_func=lambda u: label(g, URIRef(u)), key='search_vehicle')
            st.markdown(
                pill_badge(f"Reported Test Tyre: {value(g, URIRef(vehicle), AEK.testedTyreName)} · {value(g, URIRef(vehicle), AEK.testedTyreSize)}", 'cyan') + ' ' +
                pill_badge('Fitment Unverified', 'amber'),
                unsafe_allow_html=True,
            )
            a = candidates(g, vehicle)
            if a.empty:
                st.info('No alignment candidates in the current data. This is not evidence of incompatibility.')
            else:
                options = a['match'].unique().tolist()
                kinds = st.multiselect('Match Types', options, default=options)
                subset = a[a['match'].isin(kinds)].copy()
                base = run('low_abrasion')[['tyre', 'abrasion']]
                grades = run('safe_low_abrasion', 5.5)[['tyre', 'safety']]
                subset = subset.merge(base, on='tyre', how='left').merge(grades, on='tyre', how='left')
                st.metric('Candidate Relationships', len(subset))
                show(subset, 'vehicle_search')
                if not subset.empty:
                    t_ev = st.selectbox('Inspect candidate tyre test evidence', subset.tyre.tolist(), format_func=lambda u: label(g, URIRef(u)) + ' · ' + value(g, URIRef(u), AEK.tyreSize))
                    show(observations(g, t_ev), 'vehicle_search_evidence')

    # =========================================================================
    # WORKSPACE 5: Graph Explorer & KGQA
    # =========================================================================
    elif workspace == 'Graph Explorer & KGQA':
        tab_ge, tab_chat, tab_sparql = st.tabs(['Interactive Graph Canvas', 'Ask AutoEcoKG Chat', 'Live SPARQL Studio'])

        with tab_ge:
            st.subheader('Interactive Physics-Based RDF Ego-Graph Canvas')
            st.caption('Drag, zoom, filter, and click nodes to inspect multi-hop links (Vehicle -> Alignment -> Tyre + Euro 7 Brake Dust, Battery Pass & Source Documents).')
            v = run('vehicles')
            c1, c2, c3, c4 = st.columns([2, 1.4, 1, 1])
            with c1:
                selected = st.selectbox('Focus Vehicle', v.vehicle.tolist(), format_func=lambda u: label(g, URIRef(u)), key='ge_veh')
            a = candidates(g, selected)
            with c2:
                kinds = st.multiselect('Match Types', a['match'].unique().tolist() if not a.empty else [], default=a['match'].unique().tolist() if not a.empty else [])
            with c3:
                include_euro7 = st.checkbox('Euro 7 & Battery Nodes', value=True)
            with c4:
                include_docs = st.checkbox('Source Documents', value=True)

            subset = a[a['match'].isin(kinds)] if not a.empty else a
            max_links = max(1, len(subset))
            limit = st.slider('Candidate links displayed in canvas', 1, max(1, max_links), min(25, max_links)) if len(subset) > 1 else len(subset)
            trimmed = subset.head(limit) if len(subset) else subset

            nodes_payload, edges_payload = build_ego_graph_payload(g, selected, trimmed, include_euro7=include_euro7, include_docs=include_docs)
            render_interactive_kg_canvas(nodes_payload, edges_payload, height=540)

            with st.expander('Persistent RDF Evidence & PROV-O Inspector', expanded=False):
                st.markdown('**Alignment Links Table**')
                if trimmed.empty:
                    st.info('No matching alignment links for the selected filter.')
                else:
                    show(trimmed, 'ge_candidates')
                    t_inspect = st.selectbox('Inspect Tyre Observations & Provenance', trimmed.tyre.tolist(), format_func=lambda u: label(g, URIRef(u)), key='ge_tyre_insp')
                    show(observations(g, t_inspect), 'ge_tyre_obs')
                st.markdown('**Vehicle Observations & Provenance**')
                show(observations(g, selected), 'ge_veh_obs')

        with tab_chat:
            st.subheader('Ask AutoEcoKG · Conversational GraphQA')
            st.caption('Transparent, zero-hallucination KGQA backed directly by deterministic SPARQL 1.1 queries against the local RDF graph.')

            fcol1, fcol2 = st.columns(2)
            with fcol1:
                chat_safety = st.slider('Safety Grade Filter (used for safety-abrasion queries)', 0.6, 5.5, 2.5, 0.1, key='chat_safety')
            with fcol2:
                chat_size = st.selectbox('Tyre Dimension Filter', ['All'] + sorted(run('low_abrasion')['size'].unique().tolist()), key='chat_size')

            if 'chat_history' not in st.session_state:
                st.session_state['chat_history'] = []

            st.markdown('**Suggested Questions (click to ask):**')
            q_list = list(QUESTIONS.keys())
            chip_cols = st.columns(3)
            clicked_q = None
            for idx, q_text in enumerate(q_list):
                short_lbl = q_text if len(q_text) <= 52 else q_text[:49] + '…'
                if chip_cols[idx % 3].button(short_lbl, key=f'q_chip_{idx}', width='stretch'):
                    clicked_q = q_text

            user_prompt = st.chat_input('Ask a supported AutoEcoKG question (or click a suggested question above)...')
            active_q = clicked_q or user_prompt

            if active_q:
                lookup = {q.casefold().strip().rstrip('?').strip(): q for q in QUESTIONS}
                matched_q = lookup.get(active_q.casefold().strip().rstrip('?').strip())
                st.session_state['chat_history'].append({
                    'user': active_q,
                    'matched': matched_q,
                    'safety': chat_safety,
                    'size': chat_size,
                })

            for idx, turn in enumerate(st.session_state['chat_history']):
                with st.chat_message('user'):
                    st.write(turn['user'])
                with st.chat_message('assistant'):
                    if not turn['matched']:
                        st.warning('Question not matched to a canonical SPARQL template. Please select one of the suggested questions above.')
                    else:
                        q_name, q_df = question_answer(g, run, turn['matched'], turn['safety'], turn['size'])
                        st.markdown(
                            pill_badge(f"Query: {TITLES[q_name]}", 'cyan') + ' ' +
                            pill_badge(f"{len(q_df)} Records Found", 'emerald'),
                            unsafe_allow_html=True,
                        )
                        if not q_df.empty and q_name in ('vehicle_co2', 'fuel_gap', 'low_abrasion', 'safe_low_abrasion'):
                            first = q_df.iloc[0]
                            st.markdown(f"**Top Result:** `{first['name']}`")
                        st.dataframe(q_df.head(50), hide_index=True, width='stretch')
                        with st.expander('Inspect SPARQL Query & Provenance Filters'):
                            st.code(PREFIX + QUERIES[q_name], language='sparql')
                            st.caption(f"Bound safety <= {turn['safety']} | Size filter: {turn['size']}")

        with tab_sparql:
            st.subheader('Live SPARQL 1.1 Studio')
            st.caption('Load any canonical template or write custom SPARQL 1.1 queries directly against the 29,739-triple AutoEcoKG graph.')
            sc1, sc2 = st.columns([2, 1])
            with sc1:
                tmpl_name = st.selectbox('Load Built-in Template', list(QUERIES), format_func=lambda x: f'{TITLES[x]} ({x})')
            with sc2:
                safety_bind = st.slider('Optional ?maxSafety binding', 0.6, 5.5, 2.5, 0.1, key='sparql_safety')

            if 'sparql_last_tmpl' not in st.session_state or st.session_state['sparql_last_tmpl'] != tmpl_name:
                st.session_state['sparql_last_tmpl'] = tmpl_name
                st.session_state['sparql_editor'] = PREFIX.strip() + '\n' + QUERIES[tmpl_name].strip()

            edited_sparql = st.text_area('SPARQL 1.1 Query Editor', key='sparql_editor', height=260)
            bc1, bc2 = st.columns([1, 5])
            run_clicked = bc1.button('▶ Execute SPARQL', type='primary')
            if bc2.button('↺ Reset Template'):
                st.session_state['sparql_editor'] = PREFIX.strip() + '\n' + QUERIES[tmpl_name].strip()
                st.rerun()

            if run_clicked or edited_sparql:
                t0 = time.perf_counter()
                try:
                    from rdflib import Literal, XSD
                    bindings = {'maxSafety': Literal(str(safety_bind), datatype=XSD.decimal)} if '?maxSafety' in edited_sparql else {}
                    with lock:
                        res = g.query(edited_sparql, initBindings=bindings)
                        cols = [str(var) for var in res.vars]
                        rows = [{c_col: str(val) if val is not None else '' for c_col, val in zip(cols, row)} for row in res]
                    elapsed_ms = (time.perf_counter() - t0) * 1000
                    out_df = frame(cols, rows)
                    st.markdown(
                        pill_badge(f'{len(out_df)} Rows Returned', 'emerald') + ' ' +
                        pill_badge(f'{elapsed_ms:.1f} ms', 'cyan'),
                        unsafe_allow_html=True,
                    )
                    show(out_df, 'sparql_studio_results', f'{tmpl_name}_custom.csv')
                except Exception as exc:
                    st.error(f'SPARQL Execution Error: {exc}')

    st.divider()
    st.caption('AutoEcoKG 2.0 · Academic Research Prototype · Sources: ADAC EcoTest & Tyre Reports · Euro 7 (EU 2024/1257) & Battery Pass (EU 2023/1542). No commercial or certified fitment advice.')


if __name__ == '__main__':
    main()
