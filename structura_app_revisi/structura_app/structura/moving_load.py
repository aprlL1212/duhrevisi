"""Modul Analisis Beban Bergerak (Moving Load) & Visualisasi Interaktif.

Menyediakan:
1. Perhitungan analitis reaksi tumpuan, momen lentur, bidang geser & momen (SFD/BMD), serta garis pengaruh.
2. Komponen interaktif HTML5/SVG/JS (animasi 60 FPS, mobil dapat digerakkan/diseret langsung dengan mouse/touch).
3. Ekspor ke model portal 2D Structura untuk analisis metode kekakuan langsung.
"""
import json
import numpy as np
import plotly.graph_objects as go
from .plots import style_figure, COL, LOAD


def reactions(L, P, x):
    """Reaksi tumpuan sendi R1 (kiri) dan rol R2 (kanan) untuk beban titik P pada jarak x dari tumpuan kiri."""
    x_clamped = np.clip(x, 0.0, L)
    R1 = P * (L - x_clamped) / L
    R2 = P * x_clamped / L
    return float(R1), float(R2)


def moment_under_load(L, P, x):
    """Momen lentur tepat di bawah beban bergerak P: M(x) = P * x * (L - x) / L."""
    x_clamped = np.clip(x, 0.0, L)
    return float(P * x_clamped * (L - x_clamped) / L)


def beam_diagrams(L, P, x, n_pts=201):
    """Menghitung distribusi gaya geser V(z) dan momen lentur M(z) di sepanjang bentang balok z in [0, L]

    untuk posisi beban saat ini x. Menyertakan titik diskontinuitas di x- dan x+.
    """
    R1, R2 = reactions(L, P, x)
    x_c = float(np.clip(x, 0.0, L))
    eps = 1e-6
    z_base = np.linspace(0, L, n_pts)
    z_extra = [max(0.0, x_c - eps), x_c, min(L, x_c + eps)]
    z = np.unique(np.sort(np.concatenate([z_base, z_extra])))
    V = np.where(z < x_c, R1, np.where(z > x_c, -R2, 0.0))
    M = np.where(z <= x_c, R1 * z, R2 * (L - z))
    return z, V, M


def max_moment_envelope(L, P, n_pts=201):
    """Menghitung selubung momen lentur maksimum absolut di sepanjang bentang balok.

    Untuk beban titik tunggal pada balok sederhana, selubung momen maksimum pada titik z adalah:
    M_maks(z) = P * z * (L - z) / L.
    """
    z = np.linspace(0, L, n_pts)
    M_env = P * z * (L - z) / L
    return z, M_env


def influence_lines(L, section_c, n_pts=201):
    """Garis pengaruh reaksi R1, R2, geser V_c, dan momen M_c pada potongan z = section_c."""
    x = np.linspace(0, L, n_pts)
    il_R1 = (L - x) / L
    il_R2 = x / L
    il_Vc = np.where(x < section_c, -x / L, (L - x) / L)
    il_Mc = np.where(x <= section_c, x * (L - section_c) / L, section_c * (L - x) / L)
    return x, il_R1, il_R2, il_Vc, il_Mc


def to_structura_model(L, P, x, num_elements=10, E=200000.0, b=300.0, h=600.0):
    """Mengonversi balok sederhana dengan beban titik di posisi x menjadi model portal 2D

    yang kompatibel dengan mesin analisis matriks Structura (`structura.engine`).
    """
    L = float(L)
    P = float(P)
    x = float(np.clip(x, 0.01 * L, 0.99 * L))

    xs = sorted(list(set(list(np.linspace(0, L, num_elements + 1)) + [x])))
    nodes = [{"id": i + 1, "x": float(round(xi, 4)), "y": 0.0} for i, xi in enumerate(xs)]

    target_node = min(nodes, key=lambda n: abs(n["x"] - x))["id"]

    members = []
    for i in range(len(nodes) - 1):
        members.append({
            "id": i + 1,
            "ni": nodes[i]["id"],
            "nj": nodes[i + 1]["id"],
            "E": float(E),
            "b": float(b),
            "h": float(h)
        })

    supports = [
        {"node": 1, "ux": True, "uy": True, "rz": False},
        {"node": len(nodes), "ux": False, "uy": True, "rz": False}
    ]

    nodal_loads = [
        {"node": target_node, "Fx": 0.0, "Fy": -P, "M": 0.0}
    ]

    return {
        "nodes": nodes,
        "members": members,
        "supports": supports,
        "nodal_loads": nodal_loads,
        "member_loads": []
    }


def plotly_diagrams_figure(L, P, x):
    """Diagram momen lentur (BMD) untuk posisi beban saat ini."""
    z, V, M = beam_diagrams(L, P, x)
    R1, R2 = reactions(L, P, x)
    M_curr = moment_under_load(L, P, x)
    z_env, M_env = max_moment_envelope(L, P)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=z, y=M, mode="lines", name="M(z) saat ini",
                             line=dict(color=COL["M"], width=2.5), fill="tozeroy", fillcolor="rgba(31,95,139,0.12)"))
    fig.add_trace(go.Scatter(x=z_env, y=M_env, mode="lines", name="Selubung M maks",
                             line=dict(color="#8a949b", width=1.5, dash="dash")))
    fig.add_trace(go.Scatter(x=[x], y=[M_curr], mode="markers+text", name="Di bawah beban",
                             marker=dict(size=9, color=LOAD), text=[f"{M_curr:.1f} kN·m"], textposition="top center"))
    style_figure(fig, "Momen lentur (BMD)", f"Beban di x = {x:.2f} m; R₁ = {R1:.1f} kN, R₂ = {R2:.1f} kN", height=380)
    fig.update_layout(hovermode="x unified", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    fig.update_xaxes(title="Posisi z (m)")
    fig.update_yaxes(title="M (kN·m)")
    return fig


def plotly_sfd_figure(L, P, x):
    """Diagram gaya geser (SFD) untuk posisi beban saat ini."""
    z, V, _ = beam_diagrams(L, P, x)
    R1, R2 = reactions(L, P, x)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=z, y=V, mode="lines", name="V(z)",
                             line=dict(color=COL["V"], width=2.5), fill="tozeroy", fillcolor="rgba(168,97,31,0.12)"))
    style_figure(fig, "Gaya geser (SFD)", f"V = +{R1:.1f} kN di kiri beban, −{R2:.1f} kN di kanan beban", height=380)
    fig.update_layout(hovermode="x unified", showlegend=False)
    fig.update_xaxes(title="Posisi z (m)")
    fig.update_yaxes(title="V (kN)")
    return fig


def render_moving_load_html(L=20.0, P=100.0, initial_x=4.6, vehicle_type="truck"):
    """HTML/SVG/JS mandiri: beban dapat diseret langsung (mouse/sentuh) di atas balok,
    reaksi tumpuan dan kurva momen diperbarui seketika."""
    config = {"L": float(L), "P": float(P), "initial_x": float(initial_x), "vehicle_type": str(vehicle_type)}
    return (_SIM_TEMPLATE
            .replace("__CFG__", json.dumps(config))
            .replace("__P__", f"{float(P):g}"))


_SIM_TEMPLATE = r"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Simulasi beban bergerak</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;500;600&display=swap');
  :root {
    --ink: #222a30;
    --muted: #5f6b73;
    --line: #c9d0d4;
    --grid: #e3e6e8;
    --panel: #ffffff;
    --accent: #0f5c63;
    --load: #b3261e;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Public Sans', 'Segoe UI', Helvetica, Arial, sans-serif;
    font-variant-numeric: tabular-nums;
    color: var(--ink);
    background: transparent;
  }
  .sim {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 4px;
    overflow: hidden;
  }
  .sim-header { padding: 14px 18px 10px; border-bottom: 1px solid var(--grid); }
  .sim-header h2 { font-size: 16px; font-weight: 600; }
  .sim-header p { font-size: 13px; color: var(--muted); margin-top: 3px; }

  .stage-wrap { position: relative; }
  .canvas-stage { width: 100%; aspect-ratio: 960 / 480; user-select: none; -webkit-user-select: none; touch-action: none; }
  svg#simSvg { width: 100%; height: 100%; display: block; }
  svg text { font-family: 'Public Sans', 'Segoe UI', Helvetica, Arial, sans-serif; font-variant-numeric: tabular-nums; }

  .math-card {
    position: absolute; right: 18px; bottom: 18px;
    width: 300px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 4px;
    padding: 12px 16px;
    pointer-events: none;
  }
  .math-card .card-title { font-size: 12px; color: var(--muted); margin-bottom: 4px; }
  .math-card .eq-balance { font-size: 15px; font-weight: 600; padding-bottom: 8px; border-bottom: 1px solid var(--grid); }
  .formula-box { display: flex; align-items: center; margin: 10px 0; font-size: 15px; font-family: Georgia, 'Times New Roman', serif; }
  .fraction { display: inline-flex; flex-direction: column; align-items: center; margin: 0 6px; }
  .numerator { border-bottom: 1px solid var(--ink); padding: 0 4px 1px; }
  .denominator { padding: 1px 4px 0; }
  .calc-row { display: flex; justify-content: space-between; font-size: 13px; color: var(--muted); margin-top: 3px; }
  .calc-row strong { color: var(--ink); font-weight: 600; }
  .calc-row.result { margin-top: 8px; padding-top: 6px; border-top: 1px solid var(--grid); color: var(--accent); }
  .calc-row.result strong { color: var(--accent); font-size: 15px; }

  .sim-toolbar {
    border-top: 1px solid var(--grid);
    padding: 10px 18px;
    display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap;
  }
  .toolbar-left { display: flex; gap: 8px; flex-wrap: wrap; }
  .btn {
    font: inherit; font-size: 13px; font-weight: 500;
    background: var(--panel); color: var(--ink);
    border: 1px solid var(--line); border-radius: 3px;
    padding: 6px 12px; cursor: pointer;
  }
  .btn:hover { border-color: var(--ink); }
  .btn.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
  .btn.primary:hover { background: #0b4a50; }
  .btn:focus-visible, .pos-slider:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

  .slider-box { flex: 1; min-width: 240px; display: flex; align-items: center; gap: 10px; }
  .slider-label { font-size: 13px; color: var(--muted); white-space: nowrap; }
  .pos-slider { -webkit-appearance: none; appearance: none; width: 100%; height: 4px; border-radius: 2px; background: var(--line); cursor: pointer; }
  .pos-slider::-webkit-slider-thumb { -webkit-appearance: none; appearance: none; width: 16px; height: 16px; border-radius: 50%; background: var(--accent); border: 2px solid #fff; box-shadow: 0 0 0 1px var(--accent); }
  .pos-slider::-moz-range-thumb { width: 14px; height: 14px; border-radius: 50%; background: var(--accent); border: 2px solid #fff; }
  .pos-display { font-size: 13px; font-weight: 600; min-width: 92px; text-align: right; }

  #truckGroup { cursor: grab; }
  #truckGroup:active { cursor: grabbing; }

  @media (max-width: 720px) {
    .math-card { position: static; width: auto; margin: 0 12px 12px; }
  }
</style>
</head>
<body>
<div class="sim">
  <div class="sim-header">
    <h2>Beban titik bergerak di atas balok sederhana</h2>
    <p>Seret truk di atas balok, atau gunakan penggeser di bawah. Reaksi dan momen berubah mengikuti posisi beban.</p>
  </div>

  <div class="stage-wrap">
    <div class="canvas-stage" id="stage">
      <svg id="simSvg" viewBox="0 0 960 480">
        <!-- Balok / jembatan -->
        <g id="bridgeGroup">
          <rect x="80" y="110" width="760" height="28" fill="#eef1f1" stroke="#222a30" stroke-width="1.5"/>
          <path id="trussWeb" d="" fill="none" stroke="#59636a" stroke-width="1.2" stroke-linejoin="round"/>
        </g>

        <!-- Tumpuan sendi -->
        <g id="leftSupport" transform="translate(120, 138)">
          <polygon points="0,0 -16,22 16,22" fill="#fff" stroke="#222a30" stroke-width="1.5"/>
          <line x1="-24" y1="22" x2="24" y2="22" stroke="#222a30" stroke-width="2"/>
          <g stroke="#8a949b" stroke-width="1.2">
            <line x1="-20" y1="22" x2="-25" y2="28"/><line x1="-12" y1="22" x2="-17" y2="28"/>
            <line x1="-4" y1="22" x2="-9" y2="28"/><line x1="4" y1="22" x2="-1" y2="28"/>
            <line x1="12" y1="22" x2="7" y2="28"/><line x1="20" y1="22" x2="15" y2="28"/>
          </g>
          <g id="arrowR1Group">
            <line id="arrowR1Line" x1="0" y1="68" x2="0" y2="38" stroke="#0f5c63" stroke-width="2.5"/>
            <polygon points="0,30 -5,40 5,40" fill="#0f5c63"/>
            <text id="labelR1" x="0" y="88" text-anchor="middle" font-size="14" font-weight="600" fill="#0f5c63">R₁ = 77.0 kN</text>
          </g>
        </g>

        <!-- Tumpuan rol -->
        <g id="rightSupport" transform="translate(800, 138)">
          <polygon points="0,0 -16,18 16,18" fill="#fff" stroke="#222a30" stroke-width="1.5"/>
          <circle cx="-8" cy="22" r="3.5" fill="#fff" stroke="#222a30" stroke-width="1.3"/>
          <circle cx="8" cy="22" r="3.5" fill="#fff" stroke="#222a30" stroke-width="1.3"/>
          <line x1="-24" y1="27" x2="24" y2="27" stroke="#222a30" stroke-width="2"/>
          <g id="arrowR2Group">
            <line id="arrowR2Line" x1="0" y1="68" x2="0" y2="38" stroke="#0f5c63" stroke-width="2.5"/>
            <polygon points="0,30 -5,40 5,40" fill="#0f5c63"/>
            <text id="labelR2" x="0" y="88" text-anchor="middle" font-size="14" font-weight="600" fill="#0f5c63">R₂ = 23.0 kN</text>
          </g>
        </g>

        <!-- Garis dimensi x -->
        <g id="dimGroup">
          <line id="dimLine" x1="120" y1="178" x2="276" y2="178" stroke="#59636a" stroke-width="1"/>
          <line x1="120" y1="172" x2="120" y2="184" stroke="#59636a" stroke-width="1"/>
          <line id="dimTickRight" x1="276" y1="172" x2="276" y2="184" stroke="#59636a" stroke-width="1"/>
          <text id="dimText" x="460" y="200" text-anchor="middle" font-size="13" fill="#59636a">x = 4.6 m, L = 20.0 m</text>
        </g>

        <!-- Truk (dapat diseret) -->
        <g id="truckGroup" transform="translate(276, 110)">
          <g id="loadArrowP" transform="translate(0, -68)">
            <text id="loadPText" x="0" y="-12" text-anchor="middle" font-size="14" font-weight="600" fill="#b3261e">P = __P__ kN</text>
            <line x1="0" y1="-8" x2="0" y2="12" stroke="#b3261e" stroke-width="2.5"/>
            <polygon points="0,16 -5,6 5,6" fill="#b3261e"/>
          </g>
          <rect x="-56" y="-56" width="68" height="42" rx="2" fill="#dfe4e6" stroke="#222a30" stroke-width="1.5"/>
          <path d="M12 -14 L12 -44 L32 -44 Q36 -44 40 -38 L48 -24 Q52 -20 52 -14 Z" fill="#59636a" stroke="#222a30" stroke-width="1.5"/>
          <path d="M28 -40 L36 -40 L44 -26 L28 -26 Z" fill="#eef1f1" stroke="#222a30" stroke-width="1"/>
          <g transform="translate(-36, -12)"><circle r="9" fill="#222a30"/><circle r="3.5" fill="#c9d0d4"/></g>
          <g transform="translate(32, -12)"><circle r="9" fill="#222a30"/><circle r="3.5" fill="#c9d0d4"/></g>
        </g>

        <!-- Grafik momen -->
        <g id="graphGroup">
          <text x="95" y="258" font-size="13" font-weight="600" fill="#222a30">Momen lentur di bawah beban</text>
          <g stroke="#e3e6e8" stroke-width="1">
            <line x1="95" y1="355" x2="475" y2="355"/>
            <line x1="95" y1="280" x2="475" y2="280"/>
          </g>
          <text x="85" y="270" text-anchor="end" font-size="11" fill="#5f6b73">kN·m</text>
          <text id="tickTop" x="85" y="284" text-anchor="end" font-size="11" fill="#5f6b73">500</text>
          <text id="tickMid" x="85" y="359" text-anchor="end" font-size="11" fill="#5f6b73">250</text>
          <text x="85" y="434" text-anchor="end" font-size="11" fill="#5f6b73">0</text>
          <text x="95" y="448" text-anchor="middle" font-size="11" fill="#5f6b73">0</text>
          <text x="475" y="448" text-anchor="middle" font-size="11" fill="#5f6b73" id="tickL">L</text>
          <line x1="95" y1="275" x2="95" y2="430" stroke="#222a30" stroke-width="1.2"/>
          <line x1="95" y1="430" x2="480" y2="430" stroke="#222a30" stroke-width="1.2"/>
          <path id="envelopeGhost" d="" fill="none" stroke="#9aa4ab" stroke-width="1" stroke-dasharray="4 3"/>
          <path id="graphArea" d="M95,430 L95,430 Z" fill="#0f5c63" fill-opacity="0.14"/>
          <path id="graphLine" d="M95,430" fill="none" stroke="#0f5c63" stroke-width="2.5" stroke-linejoin="round"/>
          <line id="dropLine" x1="95" y1="430" x2="95" y2="430" stroke="#0f5c63" stroke-width="1" stroke-dasharray="3 2"/>
          <circle id="graphDot" cx="95" cy="430" r="4.5" fill="#0f5c63" stroke="#fff" stroke-width="1.5"/>
        </g>
      </svg>
    </div>

    <div class="math-card" id="mathCard">
      <div class="card-title">Keseimbangan gaya vertikal</div>
      <div class="eq-balance" id="eqBalanceText">R₁ + R₂ = P = __P__ kN</div>
      <div class="formula-box">
        <span>M = </span>
        <div class="fraction"><span class="numerator">P · x · (L − x)</span><span class="denominator">L</span></div>
      </div>
      <div class="calc-row"><span>R₁ = P(L − x)/L</span><strong id="valR1Text">77.0 kN</strong></div>
      <div class="calc-row"><span>R₂ = P·x/L</span><strong id="valR2Text">23.0 kN</strong></div>
      <div class="calc-row result"><span>M di bawah beban</span><strong id="valMText">354.2 kN·m</strong></div>
    </div>
  </div>

  <div class="sim-toolbar">
    <div class="toolbar-left">
      <button class="btn primary" id="autoPlayBtn"><span id="playLabel">Jalankan otomatis</span></button>
      <button class="btn" id="midspanBtn" title="Posisi momen maksimum">Ke tengah bentang</button>
      <button class="btn" id="resetBtn">Kembali ke x = 0</button>
    </div>
    <div class="slider-box">
      <label class="slider-label" for="posSlider">Posisi beban x</label>
      <input type="range" class="pos-slider" id="posSlider" min="0" max="1000" value="230">
      <span class="pos-display" id="posDisplay">4.6 / 20.0 m</span>
    </div>
  </div>
</div>

<script>
(function() {
  const config = __CFG__;
  const L = config.L || 20.0;
  const P = config.P || 100.0;
  let currentX = config.initial_x !== undefined ? config.initial_x : 4.6;
  let isAutoRunning = false, animFrameId = null, lastTimestamp = null, isDragging = false;

  const X_START = 120, X_END = 800, SPAN_PX = X_END - X_START;
  const G_X0 = 95, G_W = 380, G_Y0 = 430, G_H = 150;
  const M_MAX = (P * L) / 4.0;

  const $ = id => document.getElementById(id);
  const simSvg = $("simSvg"), truckGroup = $("truckGroup"), bridgeGroup = $("bridgeGroup");
  const dimLine = $("dimLine"), dimTickRight = $("dimTickRight"), dimText = $("dimText");
  const arrowR1Line = $("arrowR1Line"), arrowR2Line = $("arrowR2Line");
  const labelR1 = $("labelR1"), labelR2 = $("labelR2");
  const valR1Text = $("valR1Text"), valR2Text = $("valR2Text"), valMText = $("valMText");
  const graphLine = $("graphLine"), graphArea = $("graphArea"), graphDot = $("graphDot");
  const dropLine = $("dropLine"), envelopeGhost = $("envelopeGhost");
  const playLabel = $("playLabel"), posSlider = $("posSlider"), posDisplay = $("posDisplay");

  $("tickTop").textContent = Math.round(M_MAX);
  $("tickMid").textContent = Math.round(M_MAX / 2);
  $("tickL").textContent = L.toFixed(0) + " m";
  $("loadPText").textContent = `P = ${P.toFixed(0)} kN`;
  $("eqBalanceText").textContent = `R₁ + R₂ = P = ${P.toFixed(0)} kN`;

  function initStatic() {
    // rangka batang pola Warren
    const n = 38, dx = 760 / n;
    let d = "", x = 80, up = true;
    for (let i = 0; i < n; i++) {
      const xn = x + dx;
      d += `M${x.toFixed(1)},${up ? 138 : 110} L${xn.toFixed(1)},${up ? 110 : 138} `;
      up = !up; x = xn;
    }
    $("trussWeb").setAttribute("d", d);
    // selubung momen (garis tipis putus-putus)
    let g = `M${G_X0},${G_Y0}`;
    for (let i = 0; i <= 60; i++) {
      const xi = (i / 60) * L, mi = (P * xi * (L - xi)) / L;
      g += ` L${(G_X0 + (xi / L) * G_W).toFixed(1)},${(G_Y0 - (mi / (M_MAX || 1)) * G_H).toFixed(1)}`;
    }
    envelopeGhost.setAttribute("d", g);
  }
  initStatic();

  function update(xVal) {
    currentX = Math.max(0, Math.min(L, xVal));
    const R1 = P * (L - currentX) / L, R2 = P * currentX / L, M = P * currentX * (L - currentX) / L;

    const truckPx = X_START + (currentX / L) * SPAN_PX;
    truckGroup.setAttribute("transform", `translate(${truckPx}, 110)`);
    dimLine.setAttribute("x2", truckPx);
    dimTickRight.setAttribute("x1", truckPx); dimTickRight.setAttribute("x2", truckPx);
    dimText.setAttribute("x", (X_START + truckPx) / 2);
    dimText.textContent = `x = ${currentX.toFixed(1)} m, L = ${L.toFixed(1)} m`;

    labelR1.textContent = `R₁ = ${R1.toFixed(1)} kN`;
    labelR2.textContent = `R₂ = ${R2.toFixed(1)} kN`;
    arrowR1Line.setAttribute("y1", 38 + 6 + (R1 / (P || 1)) * 34);
    arrowR2Line.setAttribute("y1", 38 + 6 + (R2 / (P || 1)) * 34);
    valR1Text.textContent = `${R1.toFixed(1)} kN`;
    valR2Text.textContent = `${R2.toFixed(1)} kN`;
    valMText.textContent = `${M.toFixed(1)} kN·m`;

    const gx = G_X0 + (currentX / L) * G_W, gy = G_Y0 - (M / (M_MAX || 1)) * G_H;
    const steps = Math.max(2, Math.round((currentX / L) * 60));
    let pathD = `M${G_X0},${G_Y0}`;
    for (let i = 1; i <= steps; i++) {
      const xi = (i / steps) * currentX, mi = (P * xi * (L - xi)) / L;
      pathD += ` L${(G_X0 + (xi / L) * G_W).toFixed(1)},${(G_Y0 - (mi / (M_MAX || 1)) * G_H).toFixed(1)}`;
    }
    graphLine.setAttribute("d", pathD);
    graphArea.setAttribute("d", pathD + ` L${gx.toFixed(1)},${G_Y0} Z`);
    graphDot.setAttribute("cx", gx); graphDot.setAttribute("cy", gy);
    dropLine.setAttribute("x1", gx); dropLine.setAttribute("x2", gx);
    dropLine.setAttribute("y1", gy); dropLine.setAttribute("y2", G_Y0);

    if (document.activeElement !== posSlider) posSlider.value = Math.round((currentX / L) * 1000);
    posDisplay.textContent = `${currentX.toFixed(1)} / ${L.toFixed(1)} m`;
  }

  function svgX(e) {
    const t = (e.touches && e.touches.length) ? e.touches[0] : e;
    const pt = simSvg.createSVGPoint(); pt.x = t.clientX; pt.y = t.clientY;
    return pt.matrixTransform(simSvg.getScreenCTM().inverse()).x;
  }
  function moveTo(e) { update(Math.max(0, Math.min(1, (svgX(e) - X_START) / SPAN_PX)) * L); }

  truckGroup.addEventListener("mousedown", e => { e.preventDefault(); isDragging = true; if (isAutoRunning) stopAuto(); });
  truckGroup.addEventListener("touchstart", () => { isDragging = true; if (isAutoRunning) stopAuto(); }, {passive: true});
  bridgeGroup.style.cursor = "pointer";
  bridgeGroup.addEventListener("click", e => { if (isAutoRunning) stopAuto(); moveTo(e); });
  window.addEventListener("mousemove", e => { if (isDragging) moveTo(e); });
  window.addEventListener("touchmove", e => { if (isDragging) moveTo(e); }, {passive: true});
  window.addEventListener("mouseup", () => { isDragging = false; });
  window.addEventListener("touchend", () => { isDragging = false; });

  posSlider.addEventListener("input", function() { if (isAutoRunning) stopAuto(); update(parseFloat(this.value) / 1000 * L); });
  $("midspanBtn").addEventListener("click", () => { if (isAutoRunning) stopAuto(); update(L / 2); });
  $("resetBtn").addEventListener("click", () => { if (isAutoRunning) stopAuto(); update(0); });

  function autoTick(ts) {
    if (!lastTimestamp) lastTimestamp = ts;
    const dt = (ts - lastTimestamp) / 1000; lastTimestamp = ts;
    if (!isAutoRunning) return;
    let nx = currentX + (L / 8.0) * dt;
    if (nx >= L) { nx = L; stopAuto(); }
    update(nx);
    if (isAutoRunning) animFrameId = requestAnimationFrame(autoTick);
  }
  function stopAuto() { isAutoRunning = false; playLabel.textContent = "Jalankan otomatis"; if (animFrameId) cancelAnimationFrame(animFrameId); }
  function startAuto() {
    if (currentX >= L) currentX = 0;
    isAutoRunning = true; lastTimestamp = null; playLabel.textContent = "Jeda";
    animFrameId = requestAnimationFrame(autoTick);
  }
  $("autoPlayBtn").addEventListener("click", () => { isAutoRunning ? stopAuto() : startAuto(); });

  update(currentX);
})();
</script>
</body>
</html>
"""


# Alias untuk kompatibilitas
render_thetawise_html = render_moving_load_html
