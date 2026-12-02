"""Dark glassmorphic UI theme, Plotly templates, and interactive Knowledge Graph canvas for AutoEcoKG V2."""
import json
import html
import streamlit as st
import streamlit.components.v1 as components


PALETTE = {
    "bg": "#0B0F19",
    "surface": "#131A2A",
    "surface_alt": "#1A2338",
    "border": "rgba(255, 255, 255, 0.08)",
    "text": "#F1F5F9",
    "muted": "#94A3B8",
    "emerald": "#10B981",
    "cyan": "#06B6D4",
    "amber": "#F59E0B",
    "red": "#EF4444",
    "violet": "#8B5CF6",
    "blue": "#3B82F6",
}

PLOTLY_COLORWAY = [
    "#10B981",  # Emerald
    "#06B6D4",  # Cyan
    "#8B5CF6",  # Violet
    "#F59E0B",  # Amber
    "#3B82F6",  # Blue
    "#EC4899",  # Pink
    "#14B8A6",  # Teal
]


def inject_dark_theme_css() -> None:
    """Inject obsidian dark theme CSS, typography (Inter + JetBrains Mono), and glassmorphic cards."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

        :root {
            --bg-canvas: #0B0F19;
            --bg-surface: #131A2A;
            --bg-surface-hover: #1A2338;
            --border-subtle: rgba(255, 255, 255, 0.08);
            --border-glow: rgba(16, 185, 129, 0.35);
            --text-primary: #F1F5F9;
            --text-muted: #94A3B8;
            --accent-emerald: #10B981;
            --accent-cyan: #06B6D4;
            --accent-amber: #F59E0B;
            --accent-violet: #8B5CF6;
            --accent-red: #EF4444;
        }

        html, body, [class*="css"], .stApp {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background-color: var(--bg-canvas);
            color: var(--text-primary);
        }

        code, pre, textarea.sparql-editor, .stCode, .stCodeBlock code {
            font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace !important;
        }

        /* Main block spacing */
        .block-container {
            padding-top: 1.5rem !important;
            padding-bottom: 2.5rem !important;
            max-width: 1440px;
        }

        /* Sidebar styling */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0D1322 0%, #090D16 100%);
            border-right: 1px solid var(--border-subtle);
        }
        section[data-testid="stSidebar"] .stRadio > div[role="radiogroup"] {
            gap: 0.4rem;
        }
        section[data-testid="stSidebar"] .stRadio label {
            background: rgba(255, 255, 255, 0.025);
            border: 1px solid rgba(255, 255, 255, 0.06);
            border-radius: 10px;
            padding: 0.55rem 0.85rem;
            transition: all 0.18s ease;
            cursor: pointer;
        }
        section[data-testid="stSidebar"] .stRadio label:hover {
            background: rgba(6, 182, 212, 0.10);
            border-color: rgba(6, 182, 212, 0.35);
        }

        /* Horizontal sub-tabs */
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.5rem;
            background: rgba(19, 26, 42, 0.7);
            padding: 0.4rem;
            border-radius: 12px;
            border: 1px solid var(--border-subtle);
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 8px;
            padding: 0.45rem 1rem;
            color: var(--text-muted);
            font-weight: 500;
            border: none !important;
            background: transparent;
            transition: all 0.15s ease;
        }
        .stTabs [aria-selected="true"] {
            background: linear-gradient(135deg, rgba(16, 185, 129, 0.20), rgba(6, 182, 212, 0.16)) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(16, 185, 129, 0.35) !important;
        }

        /* Hero Banner */
        .aek-hero {
            background: radial-gradient(circle at top right, rgba(6, 182, 212, 0.14), transparent 50%),
                        radial-gradient(circle at bottom left, rgba(16, 185, 129, 0.12), transparent 50%),
                        #131A2A;
            border: 1px solid rgba(255, 255, 255, 0.09);
            border-radius: 16px;
            padding: 1.35rem 1.65rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 1rem;
        }
        .aek-hero-title {
            font-size: 1.65rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            background: linear-gradient(90deg, #F8FAFC 0%, #38BDF8 55%, #10B981 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin: 0;
        }
        .aek-hero-sub {
            color: #94A3B8;
            font-size: 0.88rem;
            margin-top: 0.3rem;
        }
        .aek-badge-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            align-items: center;
        }

        /* Pill Badges */
        .aek-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.25rem 0.7rem;
            border-radius: 9999px;
            font-size: 0.76rem;
            font-weight: 600;
            font-family: 'JetBrains Mono', monospace;
            letter-spacing: 0.01em;
            border: 1px solid transparent;
        }
        .aek-pill-emerald {
            background: rgba(16, 185, 129, 0.14);
            color: #34D399;
            border-color: rgba(16, 185, 129, 0.35);
        }
        .aek-pill-cyan {
            background: rgba(6, 182, 212, 0.14);
            color: #22D3EE;
            border-color: rgba(6, 182, 212, 0.35);
        }
        .aek-pill-amber {
            background: rgba(245, 158, 11, 0.14);
            color: #FBBF24;
            border-color: rgba(245, 158, 11, 0.35);
        }
        .aek-pill-violet {
            background: rgba(139, 92, 246, 0.14);
            color: #A78BFA;
            border-color: rgba(139, 92, 246, 0.35);
        }
        .aek-pill-red {
            background: rgba(239, 68, 68, 0.14);
            color: #F87171;
            border-color: rgba(239, 68, 68, 0.35);
        }

        /* Glassmorphic KPI Cards */
        .aek-kpi-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
            gap: 0.9rem;
            margin: 0.75rem 0 1.25rem 0;
        }
        .aek-kpi-card {
            background: rgba(19, 26, 42, 0.85);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 14px;
            padding: 1rem 1.15rem;
            position: relative;
            overflow: hidden;
            transition: transform 0.16s ease, border-color 0.16s ease;
        }
        .aek-kpi-card:hover {
            transform: translateY(-2px);
            border-color: rgba(6, 182, 212, 0.35);
        }
        .aek-kpi-accent {
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            height: 3px;
        }
        .aek-kpi-label {
            font-size: 0.76rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #94A3B8;
            font-weight: 600;
        }
        .aek-kpi-value {
            font-size: 1.55rem;
            font-weight: 700;
            color: #F8FAFC;
            font-family: 'JetBrains Mono', monospace;
            margin-top: 0.35rem;
            line-height: 1.15;
        }
        .aek-kpi-delta {
            font-size: 0.74rem;
            color: #64748B;
            margin-top: 0.3rem;
        }

        /* Candidate Rank Cards */
        .aek-rank-card {
            background: #131A2A;
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 14px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.7rem;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.75rem;
        }
        .aek-rank-card.pareto {
            border-color: rgba(16, 185, 129, 0.42);
            box-shadow: 0 0 18px rgba(16, 185, 129, 0.08);
        }
        .aek-rank-title {
            font-size: 1rem;
            font-weight: 700;
            color: #F8FAFC;
        }
        .aek-rank-meta {
            font-size: 0.82rem;
            color: #94A3B8;
            font-family: 'JetBrains Mono', monospace;
            margin-top: 0.25rem;
        }

        /* Native streamlit metric & dataframe polish */
        [data-testid="stMetric"] {
            background: #131A2A;
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 12px;
            padding: 0.8rem 1rem;
        }
        [data-testid="stDataFrame"], [data-testid="stExpander"] {
            border: 1px solid rgba(255, 255, 255, 0.08) !important;
            border-radius: 12px !important;
            background: #131A2A !important;
        }
        textarea {
            font-family: 'JetBrains Mono', monospace !important;
            background-color: #0E1422 !important;
            color: #E2E8F0 !important;
            border-color: rgba(255, 255, 255, 0.12) !important;
        }
        .stButton > button {
            border-radius: 10px;
            border: 1px solid rgba(255, 255, 255, 0.12);
            background: #131A2A;
            color: #F1F5F9;
            font-weight: 600;
            transition: all 0.15s ease;
        }
        .stButton > button:hover {
            border-color: #10B981;
            color: #34D399;
            background: rgba(16, 185, 129, 0.10);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def pill_badge(text: str, variant: str = "cyan") -> str:
    """Return HTML span for a styled pill badge."""
    safe_text = html.escape(str(text))
    return f'<span class="aek-pill aek-pill-{variant}">{safe_text}</span>'


def render_hero_banner(triples_count: int, vehicles_count: int, tyres_count: int, links_count: int) -> None:
    """Render the dark glassmorphic AutoEcoKG 2.0 header banner."""
    badges = " ".join([
        pill_badge(f"{triples_count:,} RDF Triples", "emerald"),
        pill_badge(f"{vehicles_count} Vehicles", "cyan"),
        pill_badge(f"{tyres_count} Tyres", "violet"),
        pill_badge(f"{links_count} Alignment Links", "amber"),
        pill_badge("Euro 7 + Catena-X", "emerald"),
    ])
    st.markdown(
        f"""
        <div class="aek-hero">
            <div>
                <h1 class="aek-hero-title">AutoEcoKG 2.0 · Environmental Intelligence</h1>
                <div class="aek-hero-sub">
                    Provenance-Aware Automotive Knowledge Graph · ADAC EcoTest &amp; Abrasion Data · Euro 7 Compliance &amp; Pareto TCO
                </div>
            </div>
            <div class="aek-badge-row">{badges}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_grid(items: list) -> None:
    """Render glassmorphic KPI cards. Each item can be (label, value) or (label, value, sub, color)."""
    accent_map = {
        "emerald": "#10B981",
        "cyan": "#06B6D4",
        "amber": "#F59E0B",
        "violet": "#8B5CF6",
        "red": "#EF4444",
        "blue": "#3B82F6",
    }
    cards_html = []
    for idx, item in enumerate(items):
        if len(item) == 2:
            k, v = item
            sub, color_name = "", list(accent_map)[idx % len(accent_map)]
        elif len(item) == 3:
            k, v, sub = item
            color_name = list(accent_map)[idx % len(accent_map)]
        else:
            k, v, sub, color_name = item[:4]
        accent = accent_map.get(color_name, "#06B6D4")
        sub_html = f'<div class="aek-kpi-delta">{html.escape(str(sub))}</div>' if sub else ""
        cards_html.append(
            f'<div class="aek-kpi-card">'
            f'<div class="aek-kpi-accent" style="background: {accent};"></div>'
            f'<div class="aek-kpi-label">{html.escape(str(k))}</div>'
            f'<div class="aek-kpi-value">{html.escape(str(v))}</div>'
            f'{sub_html}'
            f'</div>'
        )
    st.markdown(f'<div class="aek-kpi-grid">{"".join(cards_html)}</div>', unsafe_allow_html=True)


def apply_dark_plotly_theme(fig, height: int | None = None, showlegend: bool | None = None):
    """Apply consistent obsidian dark theme styling to any Plotly figure."""
    layout_kwargs = dict(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(19, 26, 42, 0.35)",
        font=dict(family="Inter, sans-serif", color="#E2E8F0", size=12),
        title_font=dict(family="Inter, sans-serif", color="#F8FAFC", size=15),
        colorway=PLOTLY_COLORWAY,
        margin=dict(l=24, r=24, t=52, b=36),
        hoverlabel=dict(
            bgcolor="#0F172A",
            bordercolor="#06B6D4",
            font=dict(family="Inter, sans-serif", color="#F8FAFC", size=12),
        ),
        legend=dict(
            bgcolor="rgba(19, 26, 42, 0.75)",
            bordercolor="rgba(255, 255, 255, 0.08)",
            borderwidth=1,
            font=dict(color="#CBD5E1"),
        ),
    )
    if height is not None:
        layout_kwargs["height"] = height
    if showlegend is not None:
        layout_kwargs["showlegend"] = showlegend

    fig.update_layout(**layout_kwargs)
    fig.update_xaxes(
        gridcolor="rgba(255, 255, 255, 0.07)",
        zerolinecolor="rgba(255, 255, 255, 0.14)",
        tickfont=dict(color="#94A3B8"),
        title_font=dict(color="#CBD5E1"),
    )
    fig.update_yaxes(
        gridcolor="rgba(255, 255, 255, 0.07)",
        zerolinecolor="rgba(255, 255, 255, 0.14)",
        tickfont=dict(color="#94A3B8"),
        title_font=dict(color="#CBD5E1"),
    )
    return fig


def render_interactive_kg_canvas(nodes_data: list[dict], edges_data: list[dict], height: int = 580) -> None:
    """Render an interactive, zero-dependency HTML5 Canvas physics Knowledge Graph explorer.

    Features:
    - Force-directed spring/repulsion layout with drag, zoom, pan, and node pinning.
    - Hover tooltip showing node class, URI, and metadata.
    - Click a node to highlight its immediate neighborhood and view its HUD inspector.
    - Live text search filter + Reset View button.
    """
    nodes_json = json.dumps(nodes_data)
    edges_json = json.dumps(edges_data)

    canvas_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8" />
    <style>
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{
        background: #0B0F19;
        color: #F1F5F9;
        font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
        overflow: hidden;
      }}
      #kg-wrapper {{
        position: relative;
        width: 100%;
        height: {height}px;
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 14px;
        background: radial-gradient(circle at 50% 45%, #131A2A 0%, #090D16 100%);
        overflow: hidden;
      }}
      canvas {{
        width: 100%;
        height: 100%;
        display: block;
        cursor: grab;
      }}
      canvas:active {{ cursor: grabbing; }}
      #toolbar {{
        position: absolute;
        top: 12px;
        left: 12px;
        right: 12px;
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: center;
        gap: 8px;
        pointer-events: none;
      }}
      .ctrl-group {{
        display: flex;
        gap: 6px;
        align-items: center;
        pointer-events: auto;
        background: rgba(11, 15, 25, 0.85);
        backdrop-filter: blur(8px);
        border: 1px solid rgba(255,255,255,0.12);
        border-radius: 10px;
        padding: 6px 10px;
      }}
      input#searchBox {{
        background: rgba(255,255,255,0.06);
        border: 1px solid rgba(255,255,255,0.14);
        color: #F8FAFC;
        border-radius: 6px;
        padding: 4px 8px;
        font-size: 12px;
        width: 180px;
        outline: none;
      }}
      input#searchBox:focus {{ border-color: #06B6D4; }}
      button.kg-btn {{
        background: rgba(255,255,255,0.07);
        border: 1px solid rgba(255,255,255,0.14);
        color: #E2E8F0;
        border-radius: 6px;
        padding: 4px 9px;
        font-size: 12px;
        font-weight: 600;
        cursor: pointer;
      }}
      button.kg-btn:hover {{
        background: rgba(6, 182, 212, 0.22);
        border-color: #06B6D4;
      }}
      #legend {{
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        font-size: 11px;
        color: #CBD5E1;
      }}
      .leg-item {{ display: flex; align-items: center; gap: 5px; }}
      .leg-dot {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; }}
      #inspector-hud {{
        position: absolute;
        bottom: 12px;
        left: 12px;
        max-width: 440px;
        background: rgba(11, 15, 25, 0.90);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(6, 182, 212, 0.35);
        border-radius: 10px;
        padding: 10px 14px;
        font-size: 12px;
        pointer-events: auto;
        display: none;
      }}
      #inspector-title {{ font-weight: 700; font-size: 13px; color: #38BDF8; margin-bottom: 4px; }}
      #inspector-meta {{ color: #CBD5E1; font-family: ui-monospace, monospace; font-size: 11px; line-height: 1.4; word-break: break-all; }}
      #hint {{
        position: absolute;
        bottom: 12px;
        right: 12px;
        background: rgba(11, 15, 25, 0.72);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 8px;
        padding: 5px 10px;
        font-size: 11px;
        color: #94A3B8;
        pointer-events: none;
      }}
    </style>
    </head>
    <body>
    <div id="kg-wrapper">
      <canvas id="kgCanvas"></canvas>
      <div id="toolbar">
        <div class="ctrl-group">
          <input id="searchBox" type="text" placeholder="Filter nodes (name/match)..." />
          <button class="kg-btn" id="btnZoomIn">+</button>
          <button class="kg-btn" id="btnZoomOut">-</button>
          <button class="kg-btn" id="btnReset">Reset</button>
        </div>
        <div class="ctrl-group" id="legend">
          <span class="leg-item"><span class="leg-dot" style="background:#06B6D4"></span>Vehicle</span>
          <span class="leg-item"><span class="leg-dot" style="background:#8B5CF6"></span>Alignment</span>
          <span class="leg-item"><span class="leg-dot" style="background:#10B981"></span>Tyre</span>
          <span class="leg-item"><span class="leg-dot" style="background:#F59E0B"></span>Brake Dust</span>
          <span class="leg-item"><span class="leg-dot" style="background:#38BDF8"></span>Battery Pass</span>
          <span class="leg-item"><span class="leg-dot" style="background:#F43F5E"></span>Source Doc</span>
        </div>
      </div>
      <div id="inspector-hud">
        <div id="inspector-title"></div>
        <div id="inspector-meta"></div>
      </div>
      <div id="hint">Scroll to zoom · Drag background to pan · Drag or click node to inspect</div>
    </div>

    <script>
      const RAW_NODES = {nodes_json};
      const RAW_EDGES = {edges_json};

      const COLORS = {{
        Vehicle: "#06B6D4",
        Alignment: "#8B5CF6",
        Tyre: "#10B981",
        BrakeDust: "#F59E0B",
        BatteryPass: "#38BDF8",
        SourceDoc: "#F43F5E"
      }};
      const RADII = {{
        Vehicle: 22,
        Alignment: 11,
        Tyre: 15,
        BrakeDust: 14,
        BatteryPass: 14,
        SourceDoc: 13
      }};

      const canvas = document.getElementById("kgCanvas");
      const ctx = canvas.getContext("2d");
      let width = canvas.clientWidth || 900;
      let height = canvas.clientHeight || {height};
      const dpr = window.devicePixelRatio || 1;

      function resize() {{
        width = canvas.clientWidth || 900;
        height = canvas.clientHeight || {height};
        canvas.width = width * dpr;
        canvas.height = height * dpr;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      }}
      resize();
      window.addEventListener("resize", resize);

      // Initialize positions in layered radial rings
      const nodeMap = new Map();
      const nodes = RAW_NODES.map((n, idx) => {{
        let angle = (idx / Math.max(1, RAW_NODES.length)) * Math.PI * 2;
        let ring = n.kind === "Vehicle" ? 0 : (n.kind === "Alignment" || n.kind === "BrakeDust" || n.kind === "BatteryPass" ? 130 : 265);
        const obj = {{
          ...n,
          x: Math.cos(angle) * ring,
          y: Math.sin(angle) * ring,
          vx: 0,
          vy: 0,
          r: RADII[n.kind] || 13,
          color: COLORS[n.kind] || "#94A3B8"
        }};
        nodeMap.set(obj.id, obj);
        return obj;
      }});

      const edges = RAW_EDGES
        .map(e => ({{ source: nodeMap.get(e.source), target: nodeMap.get(e.target), label: e.label || "" }}))
        .filter(e => e.source && e.target);

      let camX = 0, camY = 0, zoom = nodes.length > 25 ? 0.68 : (nodes.length > 14 ? 0.80 : 0.95);
      let draggingNode = null;
      let panning = false;
      let lastX = 0, lastY = 0;
      let hoveredNode = null;
      let selectedNode = nodes.find(n => n.kind === "Vehicle") || null;
      let searchTerm = "";

      function worldToScreen(wx, wy) {{
        return {{
          x: (wx - camX) * zoom + width / 2,
          y: (wy - camY) * zoom + height / 2
        }};
      }}

      function screenToWorld(sx, sy) {{
        return {{
          x: (sx - width / 2) / zoom + camX,
          y: (sy - height / 2) / zoom + camY
        }};
      }}

      function updateHUD(node) {{
        const hud = document.getElementById("inspector-hud");
        if (!node) {{
          hud.style.display = "none";
          return;
        }}
        hud.style.display = "block";
        document.getElementById("inspector-title").textContent = `[${{node.kind}}] ${{node.label}}`;
        document.getElementById("inspector-meta").innerHTML =
          `<b>URI:</b> ${{node.id}}<br/>` + (node.detail ? `<b>Details:</b> ${{node.detail}}` : "");
      }}
      if (selectedNode) updateHUD(selectedNode);

      // Physics step
      let simTicks = 0;
      function stepPhysics() {{
        if (simTicks > 350 && !draggingNode) return;
        simTicks++;
        const kRepel = 3800;
        const kSpring = 0.036;
        const springLen = 165;

        for (let i = 0; i < nodes.length; i++) {{
          const a = nodes[i];
          // Center pull
          a.vx -= a.x * 0.0025;
          a.vy -= a.y * 0.0025;
          for (let j = i + 1; j < nodes.length; j++) {{
            const b = nodes[j];
            let dx = b.x - a.x;
            let dy = b.y - a.y;
            let d2 = dx * dx + dy * dy + 25;
            let f = kRepel / d2;
            let dist = Math.sqrt(d2);
            let fx = (dx / dist) * f;
            let fy = (dy / dist) * f;
            a.vx -= fx; a.vy -= fy;
            b.vx += fx; b.vy += fy;
          }}
        }}

        for (const e of edges) {{
          let dx = e.target.x - e.source.x;
          let dy = e.target.y - e.source.y;
          let dist = Math.sqrt(dx * dx + dy * dy) || 1;
          let targetLen = (e.source.kind === "Vehicle" && (e.target.kind === "BrakeDust" || e.target.kind === "BatteryPass")) ? 115 : springLen;
          let force = (dist - targetLen) * kSpring;
          let fx = (dx / dist) * force;
          let fy = (dy / dist) * force;
          e.source.vx += fx; e.source.vy += fy;
          e.target.vx -= fx; e.target.vy -= fy;
        }}

        for (const n of nodes) {{
          if (n === draggingNode) continue;
          n.vx *= 0.82;
          n.vy *= 0.82;
          n.x += n.vx;
          n.y += n.vy;
        }}
      }}

      function isConnected(a, b) {{
        if (!a || !b) return false;
        if (a.id === b.id) return true;
        return edges.some(e => (e.source.id === a.id && e.target.id === b.id) || (e.target.id === a.id && e.source.id === b.id));
      }}

      function draw() {{
        stepPhysics();
        ctx.clearRect(0, 0, width, height);

        const active = hoveredNode || selectedNode;
        const term = searchTerm.trim().toLowerCase();

        // Draw edges
        for (const e of edges) {{
          const s = worldToScreen(e.source.x, e.source.y);
          const t = worldToScreen(e.target.x, e.target.y);
          const highlighted = active && (e.source.id === active.id || e.target.id === active.id);
          ctx.beginPath();
          ctx.moveTo(s.x, s.y);
          ctx.lineTo(t.x, t.y);
          ctx.strokeStyle = highlighted ? "rgba(56, 189, 248, 0.72)" : "rgba(148, 163, 184, 0.22)";
          ctx.lineWidth = highlighted ? 2.0 : 1.0;
          ctx.stroke();

          if (highlighted && e.label && zoom >= 0.75) {{
            const mx = (s.x + t.x) / 2;
            const my = (s.y + t.y) / 2;
            ctx.fillStyle = "rgba(148, 163, 184, 0.9)";
            ctx.font = "10px ui-monospace, monospace";
            ctx.textAlign = "center";
            ctx.fillText(e.label, mx, my - 4);
          }}
        }}

        // Draw nodes
        for (const n of nodes) {{
          const pos = worldToScreen(n.x, n.y);
          const radius = n.r * Math.max(0.7, Math.min(1.3, zoom));
          const matchesSearch = !term || n.label.toLowerCase().includes(term) || n.kind.toLowerCase().includes(term);
          const neighborMatch = !active || isConnected(active, n);
          const alpha = (!matchesSearch) ? 0.15 : (active && !neighborMatch ? 0.35 : 1.0);

          ctx.save();
          ctx.globalAlpha = alpha;

          // Glow ring for active/vehicle nodes
          if (n === selectedNode || n === hoveredNode || n.kind === "Vehicle") {{
            ctx.beginPath();
            ctx.arc(pos.x, pos.y, radius + 5, 0, Math.PI * 2);
            ctx.fillStyle = n.color + "33";
            ctx.fill();
          }}

          ctx.beginPath();
          ctx.arc(pos.x, pos.y, radius, 0, Math.PI * 2);
          ctx.fillStyle = n.color;
          ctx.fill();
          ctx.lineWidth = (n === selectedNode || n === hoveredNode) ? 2.5 : 1.2;
          ctx.strokeStyle = "#F8FAFC";
          ctx.stroke();

          // Label (hide noisy Alignment node text unless hovered/selected/zoomed in)
          const showLabel = n.kind !== "Alignment" ? (zoom >= 0.50 || n === selectedNode || n === hoveredNode) : (n === selectedNode || n === hoveredNode || zoom >= 1.25);
          if (showLabel) {{
            const shortLabel = n.label.length > 28 ? n.label.slice(0, 26) + "…" : n.label;
            ctx.font = n.kind === "Vehicle" ? "600 12px Inter, sans-serif" : "500 11px Inter, sans-serif";
            ctx.textAlign = "center";
            ctx.fillStyle = "#F1F5F9";
            ctx.fillText(shortLabel, pos.x, pos.y + radius + 14);
          }}
          ctx.restore();
        }}

        requestAnimationFrame(draw);
      }}
      requestAnimationFrame(draw);

      function hitTest(sx, sy) {{
        const w = screenToWorld(sx, sy);
        for (let i = nodes.length - 1; i >= 0; i--) {{
          const n = nodes[i];
          const dx = w.x - n.x;
          const dy = w.y - n.y;
          if (dx * dx + dy * dy <= (n.r + 6) * (n.r + 6)) return n;
        }}
        return null;
      }}

      canvas.addEventListener("mousedown", e => {{
        const rect = canvas.getBoundingClientRect();
        const sx = e.clientX - rect.left;
        const sy = e.clientY - rect.top;
        lastX = sx; lastY = sy;
        const hit = hitTest(sx, sy);
        if (hit) {{
          draggingNode = hit;
          selectedNode = hit;
          updateHUD(hit);
          simTicks = 0;
        }} else {{
          panning = true;
        }}
      }});

      window.addEventListener("mousemove", e => {{
        const rect = canvas.getBoundingClientRect();
        const sx = e.clientX - rect.left;
        const sy = e.clientY - rect.top;
        if (draggingNode) {{
          const w = screenToWorld(sx, sy);
          draggingNode.x = w.x;
          draggingNode.y = w.y;
          draggingNode.vx = 0;
          draggingNode.vy = 0;
        }} else if (panning) {{
          camX -= (sx - lastX) / zoom;
          camY -= (sy - lastY) / zoom;
        }} else {{
          hoveredNode = hitTest(sx, sy);
        }}
        lastX = sx; lastY = sy;
      }});

      window.addEventListener("mouseup", () => {{
        draggingNode = null;
        panning = false;
      }});

      canvas.addEventListener("wheel", e => {{
        e.preventDefault();
        const factor = e.deltaY < 0 ? 1.1 : 0.9;
        zoom = Math.max(0.35, Math.min(3.2, zoom * factor));
      }}, {{ passive: false }});

      document.getElementById("btnZoomIn").onclick = () => {{ zoom = Math.min(3.2, zoom * 1.2); }};
      document.getElementById("btnZoomOut").onclick = () => {{ zoom = Math.max(0.35, zoom * 0.8); }};
      document.getElementById("btnReset").onclick = () => {{ camX = 0; camY = 0; zoom = 1; simTicks = 0; }};
      document.getElementById("searchBox").addEventListener("input", e => {{ searchTerm = e.target.value; }});
    </script>
    </body>
    </html>
    """
    if hasattr(st, "iframe"):
        st.iframe(canvas_html, width="stretch", height=height + 6)
    else:
        components.html(canvas_html, height=height + 6, scrolling=False)
