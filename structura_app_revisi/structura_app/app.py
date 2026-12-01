"""Structura - antarmuka Streamlit. Jalankan: streamlit run app.py"""
import json
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from structura import engine, examples, moving_load, plots, report, storage, validation, insights

st.set_page_config(page_title="Structura", layout="wide")

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;500;600&display=swap');
html, body, .stApp, .stMarkdown, .stMarkdown p, .stMarkdown li, h1, h2, h3, h4, h5, h6,
label, button, input, textarea, [data-testid="stMetricValue"], [data-testid="stCaptionContainer"] {
    font-family: 'Public Sans', 'Segoe UI', Helvetica, Arial, sans-serif;
}
.block-container { padding-top: 2rem; max-width: 1200px; }
footer, #MainMenu { visibility: hidden; }

.page-head { border-bottom: 1px solid #c9d0d4; padding-bottom: .7rem; margin-bottom: 1.1rem; }
.page-head h1 { font-size: 1.55rem; font-weight: 600; margin: 0; padding: 0; letter-spacing: 0; }
.page-head p { margin: .25rem 0 0; color: #5f6b73; font-size: .95rem; }

div[data-testid="stMetric"] { background: #fff; border: 1px solid #d5dadd; border-radius: 3px; padding: .6rem .85rem; }
div[data-testid="stMetric"] label p { font-size: .8rem; color: #5f6b73; }
div[data-testid="stMetricValue"] { font-size: 1.25rem; font-weight: 600; font-variant-numeric: tabular-nums; }

.note { background: #fff; border: 1px solid #d5dadd; border-left: 3px solid #8a949b; border-radius: 3px;
        padding: .55rem .9rem; margin-bottom: .55rem; }
.note.ok { border-left-color: #0f5c63; }
.note.warn { border-left-color: #b7791f; }
.note.bad { border-left-color: #b3261e; }
.note .t { font-weight: 600; font-size: .9rem; }
.note .s { font-size: .9rem; margin-top: .1rem; }
.note .d { font-size: .85rem; color: #5f6b73; margin-top: .2rem; line-height: 1.45; }
</style>""", unsafe_allow_html=True)

KEYS = list(examples.COLS)
ss = st.session_state
if "tables" not in ss:
    ss.tables = examples.load(next(iter(examples.MODELS)))
    ss.base = {k: v.copy() for k, v in ss.tables.items()}
    ss.name, ss.ver, ss.res, ss.sig, ss.pdf, ss.last = "Proyek Portal Edukasi", 0, None, None, None, None


def set_tables(tables, name):
    ss.tables, ss.name, ss.res, ss.pdf = tables, name, None, None
    ss.base = {k: v.copy() for k, v in tables.items()}
    ss.ver += 1


def current_model():
    model, errs = validation.to_model(ss.tables)
    if not errs:
        e, w = validation.validate(model)
        errs += e
    else:
        w = []
    return model, errs, w


def show_msgs(errs, warns=()):
    for e in errs: st.error(e)
    for w in warns: st.warning(w)


def page_head(title, desc):
    st.markdown(f'<div class="page-head"><h1>{title}</h1><p>{desc}</p></div>', unsafe_allow_html=True)


PAGES = ["Analisis portal 2D", "Beban bergerak"]

if "redirect_page" in ss:
    ss.nav_page = ss.pop("redirect_page")
if "nav_page" not in ss:
    ss.nav_page = PAGES[0]

st.sidebar.markdown("**Structura**")
page = st.sidebar.radio("Menu", PAGES, key="nav_page", label_visibility="collapsed")
st.sidebar.caption(f"Proyek aktif: {ss.name}")
st.sidebar.caption("Alat bantu belajar analisis struktur. Bukan pengganti perhitungan oleh ahli berlisensi.")

# ---------------------------------------------------------------------------
# Analisis portal 2D
# ---------------------------------------------------------------------------
if page == PAGES[0]:
    page_head("Analisis portal 2D",
              "Hitung perpindahan, reaksi, dan gaya dalam portal atau balok dengan metode kekakuan langsung.")

    tab_dash, tab_input, tab_analisis, tab_laporan, tab_proyek = st.tabs(
        ["Ringkasan", "Input model", "Hasil analisis", "Laporan PDF", "Proyek"])

    # ---------------- Ringkasan ----------------
    with tab_dash:
        model, errs, warns = current_model()
        c = st.columns(5)
        c[0].metric("Node", len(model["nodes"]))
        c[1].metric("Elemen", len(model["members"]))
        c[2].metric("Tumpuan", len(model["supports"]))
        c[3].metric("Beban", len(model["nodal_loads"]) + len(model["member_loads"]))
        c[4].metric("Analisis", "Selesai" if ss.res else "Belum")
        st.write("")

        a, b = st.columns([1.1, 1])
        with a:
            st.markdown("#### Contoh soal")
            kat = st.selectbox("Kategori", ["Semua"] + list(examples.CATEGORIES))
            names = list(examples.MODELS) if kat == "Semua" else examples.CATEGORIES[kat]
            ex = st.selectbox("Model", names)
            x, y = st.columns(2)
            if x.button("Muat contoh", type="primary", use_container_width=True):
                set_tables(examples.load(ex), ex)
                st.rerun()
            if y.button("Proyek kosong", use_container_width=True):
                set_tables(examples.from_model({}), "Proyek baru")
                st.rerun()

            st.markdown(r"""
**Alur kerja**
1. Isi koordinat node, dimensi penampang ($b \times h$), tumpuan, dan beban di tab *Input model*.
2. Jalankan analisis di tab *Hasil analisis*. Program merakit $\mathbf{K}$ global dan menyelesaikan $\mathbf{u}$.
3. Periksa diagram, tabel, dan langkah perhitungannya.
4. Bandingkan dengan rumus tertutup, lalu buat laporan PDF.
""")
        with b:
            if not errs and model["members"]:
                st.plotly_chart(plots.model_fig(model, "Model aktif"), width="stretch", key="chart_dash_preview")
            else:
                show_msgs(errs, warns)

        with st.expander("Dasar teori"):
            st.markdown(r"""
**Persamaan kesetimbangan global**
$$\mathbf{K}\,\mathbf{u} = \mathbf{F}$$
$\mathbf{K}$ adalah matriks kekakuan struktur ($3N \times 3N$), $\mathbf{u}$ vektor perpindahan titik buhul, dan $\mathbf{F}$ vektor gaya luar ekivalen.

**Transformasi lokal ke global**
$$\mathbf{k}_{\text{global}} = \mathbf{T}^T\,\mathbf{k}_{\text{lokal}}\,\mathbf{T}$$

**Matriks kekakuan elemen balok-kolom (Euler-Bernoulli)**
$$\mathbf{k}_{\text{lokal}} = \begin{bmatrix}
EA/L & 0 & 0 & -EA/L & 0 & 0 \\
0 & 12EI/L^3 & 6EI/L^2 & 0 & -12EI/L^3 & 6EI/L^2 \\
0 & 6EI/L^2 & 4EI/L & 0 & -6EI/L^2 & 2EI/L \\
-EA/L & 0 & 0 & EA/L & 0 & 0 \\
0 & -12EI/L^3 & -6EI/L^2 & 0 & 12EI/L^3 & -6EI/L^2 \\
0 & 6EI/L^2 & 2EI/L & 0 & -6EI/L^2 & 4EI/L
\end{bmatrix}$$
""")

    # ---------------- Input model ----------------
    with tab_input:
        L_col, R_col = st.columns([1.1, 1])
        cfg = st.column_config
        with L_col:
            ss.name = st.text_input("Nama proyek", ss.name, key="proj_name_input")
            t_sub = st.tabs(["Node", "Elemen", "Tumpuan", "Beban"])
            ed = lambda k, **kw: st.data_editor(ss.base[k], key=f"ed_{k}_{ss.ver}", num_rows="dynamic", width="stretch", hide_index=True, **kw)

            with t_sub[0]:
                st.caption("Koordinat dalam meter. Dua node tidak boleh berada di titik yang sama.")
                ss.tables["nodes"] = ed("nodes", column_config={
                    "id": cfg.NumberColumn("ID", step=1, required=True),
                    "x": cfg.NumberColumn("x (m)", format="%.3f", required=True),
                    "y": cfg.NumberColumn("y (m)", format="%.3f", required=True)})
            with t_sub[1]:
                st.caption("Penampang persegi b × h dalam mm. Beton sekitar 25.000 MPa, baja sekitar 200.000 MPa.")
                ss.tables["members"] = ed("members", column_config={
                    "id": cfg.NumberColumn("ID", step=1, required=True),
                    "ni": cfg.NumberColumn("Node i", step=1, required=True),
                    "nj": cfg.NumberColumn("Node j", step=1, required=True),
                    "E": cfg.NumberColumn("E (MPa)", min_value=1.0, required=True),
                    "b": cfg.NumberColumn("b (mm)", min_value=1.0, required=True),
                    "h": cfg.NumberColumn("h (mm)", min_value=1.0, required=True)})
            with t_sub[2]:
                st.caption("Centang derajat kebebasan yang ditahan. Jepit: Ux, Uy, Rz. Sendi: Ux, Uy. Rol: Uy.")
                ss.tables["supports"] = ed("supports", column_config={
                    "node": cfg.NumberColumn("Node", step=1, required=True),
                    "ux": cfg.CheckboxColumn("Ux"),
                    "uy": cfg.CheckboxColumn("Uy"),
                    "rz": cfg.CheckboxColumn("Rz")})
            with t_sub[3]:
                st.markdown("**Beban titik buhul**")
                ss.tables["nodal_loads"] = ed("nodal_loads", column_config={
                    "node": cfg.NumberColumn("Node", step=1, required=True),
                    "Fx": cfg.NumberColumn("Fx (kN), + ke kanan", format="%.2f"),
                    "Fy": cfg.NumberColumn("Fy (kN), + ke atas", format="%.2f"),
                    "M": cfg.NumberColumn("M (kN·m), + berlawanan jarum jam", format="%.2f")})
                st.markdown("**Beban pada elemen**")
                ss.tables["member_loads"] = ed("member_loads", column_config={
                    "member": cfg.NumberColumn("Elemen", step=1, required=True),
                    "type": cfg.SelectboxColumn("Jenis", options=["UDL", "Titik"], default="UDL"),
                    "dir": cfg.SelectboxColumn("Arah", options=["Gravitasi", "Lokal-y", "Lokal-x"], default="Gravitasi"),
                    "value": cfg.NumberColumn("Besar (kN/m atau kN)", format="%.2f"),
                    "a": cfg.NumberColumn("a dari node i (m), hanya beban titik", format="%.3f")})
        with R_col:
            model, errs, warns = current_model()
            st.markdown("#### Pemeriksaan input")
            if errs:
                st.error(f"{len(errs)} kesalahan perlu diperbaiki sebelum analisis dapat dijalankan.")
                for e in errs: st.markdown(f"- {e}")
            elif warns:
                st.warning(f"Model dapat dianalisis, dengan {len(warns)} catatan.")
                for w in warns: st.markdown(f"- {w}")
            else:
                st.success("Input valid dan tumpuan cukup. Model siap dianalisis.")

            if model["members"] and not errs:
                st.plotly_chart(plots.model_fig(model), width="stretch", key="chart_input_preview")
            elif not errs:
                st.info("Tambahkan node dan elemen untuk melihat pratinjau struktur.")

    # ---------------- Hasil analisis ----------------
    with tab_analisis:
        model, errs, warns = current_model()
        show_msgs(errs, warns)

        if st.button("Jalankan analisis", type="primary", disabled=bool(errs), key="btn_run_analysis"):
            try:
                ss.res = engine.analyze(model)
                ss.sig = json.dumps(model, sort_keys=True, default=float)
                ss.pdf = None
                st.toast("Analisis selesai")
            except engine.ModelError as e:
                ss.res = None
                st.error(str(e))

        res = ss.res
        if res is not None and ss.sig != json.dumps(model, sort_keys=True, default=float):
            st.warning("Model berubah sejak analisis terakhir. Jalankan analisis lagi agar hasil sesuai.")
        elif res is None and not errs:
            st.info("Belum ada hasil. Klik Jalankan analisis.")

        if res is not None:
            tb = engine.tables(res)
            u = res["u"]
            ext = tb["ext"]

            c = st.columns(4)
            c[0].metric("Lendutan maks. |Uy|", f"{abs(u[1::3]).max()*1e3:.3f} mm")
            c[1].metric("Pergeseran maks. |Ux|", f"{abs(u[0::3]).max()*1e3:.3f} mm")
            c[2].metric("Geser maks. |V|", f"{ext['|V| maks (kN)'].max():.2f} kN")
            c[3].metric("Momen maks. |M|", f"{max(ext['M maks + (kN·m)'].max(), -ext['M maks − (kN·m)'].min()):.2f} kN·m")
            st.write("")

            sub_tabs = st.tabs(["Diagram gaya dalam", "Deformasi", "Interpretasi", "Langkah perhitungan", "Tabel", "Verifikasi"])

            with sub_tabs[0]:
                diag_type = st.radio("Diagram", ["Momen lentur (M)", "Gaya geser (V)", "Gaya aksial (N)"], horizontal=True)
                kind_code = "M" if "Momen" in diag_type else ("V" if "geser" in diag_type else "N")
                st.plotly_chart(plots.diagram_fig(res, kind_code), width="stretch", key=f"chart_diag_{kind_code}")
                st.caption("Angka pada diagram adalah nilai di ujung batang dan di titik puncak.")

            with sub_tabs[1]:
                f = st.slider("Skala deformasi", 0.1, 5.0, 1.0, 0.1, key="slider_def_f")
                st.plotly_chart(plots.deformed_fig(res, f), width="stretch", key="chart_deformed")

            with sub_tabs[2]:
                import re
                cls = {"normal": "ok", "success": "ok", "info": "", "warning": "warn", "error": "bad"}
                for ins in insights.generate_engineering_insights(res):
                    detail = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", ins["detail"])
                    st.markdown(
                        f'<div class="note {cls.get(ins["status"], "")}"><div class="t">{ins["kategori"]}</div>'
                        f'<div class="s">{ins["ringkasan"]}</div><div class="d">{detail}</div></div>',
                        unsafe_allow_html=True)

            with sub_tabs[3]:
                calc_info = insights.generate_calculation_steps(res)
                st.markdown(
                    f"Sistem yang diselesaikan: $\\mathbf{{K}}_{{ff}}\\,\\mathbf{{u}}_f = \\mathbf{{F}}_f$\n\n"
                    f"- Total DOF: {calc_info['total_dof']}\n"
                    f"- DOF bebas: {calc_info['free_dof']}\n"
                    f"- DOF tertahan (reaksi tumpuan): {calc_info['restrained_dof']}")
                st.markdown("**Koefisien kekakuan elemen**")
                st.dataframe(calc_info["df_elem"], hide_index=True, width="stretch")
                st.markdown("**Status DOF per node**")
                st.dataframe(calc_info["df_dof"], hide_index=True, width="stretch")
                if not calc_info["df_fe"].empty and "f1 (N_i)" in calc_info["df_fe"].columns:
                    st.markdown("**Gaya ujung jepit elemen**")
                    st.dataframe(calc_info["df_fe"], hide_index=True, width="stretch")

            with sub_tabs[4]:
                fmt = lambda df: {col: st.column_config.NumberColumn(col, format="%.6f" if "rad" in col else "%.4f") for col in df.columns if col not in ("Node", "Elemen")}
                for title, k in (("Perpindahan titik buhul", "disp"), ("Reaksi tumpuan", "reac"),
                                 ("Gaya ujung elemen", "forces"), ("Nilai ekstrem per elemen", "ext")):
                    st.markdown(f"**{title}**")
                    st.dataframe(tb[k], hide_index=True, width="stretch", column_config=fmt(tb[k]))
                st.caption("Konvensi: N tarik (+). V (+) bila gaya di kiri potongan mengarah ke atas. M sagging (+), digambar di sisi serat tarik.")

            with sub_tabs[5]:
                eq = res["equilibrium"]
                ok = max(abs(eq["SFx"]), abs(eq["SFy"]), abs(eq["SM"])) < 1e-5
                col_eq1, col_eq2 = st.columns(2)
                with col_eq1:
                    st.markdown("**Kesetimbangan global (beban + reaksi)**")
                    st.markdown(f"- $\\sum F_x$ = `{eq['SFx']:.3e}` kN")
                    st.markdown(f"- $\\sum F_y$ = `{eq['SFy']:.3e}` kN")
                    st.markdown(f"- $\\sum M$ terhadap titik asal = `{eq['SM']:.3e}` kN·m")
                    st.markdown(f"- Residu $|\\mathbf{{K}}\\mathbf{{u}} - \\mathbf{{F}}|$ = `{res['residual']:.3e}`")
                    if ok:
                        st.success("Kesetimbangan terpenuhi.")
                    else:
                        st.error("Kesetimbangan tidak terpenuhi. Periksa model.")
                with col_eq2:
                    st.markdown("**Pembandingan dengan solusi tertutup**")
                    st.dataframe(insights.compare_with_benchmarks(res), hide_index=True, width="stretch")

    # ---------------- Laporan PDF ----------------
    with tab_laporan:
        st.write("Laporan memuat asumsi, data input, langkah perhitungan, tabel hasil, verifikasi, dan diagram.")
        if ss.res is None:
            st.info("Jalankan analisis di tab Hasil analisis terlebih dahulu.")
        else:
            if st.button("Buat laporan PDF", type="primary", key="btn_build_pdf"):
                with st.spinner("Menyusun laporan..."):
                    ss.pdf = report.build_pdf(ss.name, ss.res["model"], ss.res)
            if ss.pdf:
                st.download_button("Unduh PDF", ss.pdf,
                                   file_name=f"Laporan_Structura_{ss.name.replace(' ', '_')}.pdf",
                                   mime="application/pdf", key="btn_download_pdf")

    # ---------------- Proyek ----------------
    with tab_proyek:
        a_col, b_col = st.columns(2)
        with a_col:
            st.markdown("#### Simpan proyek")
            p_name = st.text_input("Nama proyek", ss.name, key="savename_tab")
            if st.button("Simpan", type="primary", disabled=not p_name.strip(), key="btn_save_proj"):
                model, errs = validation.to_model(ss.tables)
                storage.save_project(p_name.strip(), model)
                ss.name = p_name.strip()
                st.success(f"Proyek “{p_name}” disimpan.")
        with b_col:
            st.markdown("#### Proyek tersimpan")
            rows = storage.list_projects()
            if not rows:
                st.info("Belum ada proyek tersimpan.")
            else:
                sel = st.selectbox("Proyek", [r[0] for r in rows], format_func=lambda n: f"{n}  ({dict(rows)[n]})", key="select_load_proj")
                x_b, y_b = st.columns(2)
                if x_b.button("Buka", width="stretch", key="btn_open_proj"):
                    set_tables(examples.from_model(storage.load_project(sel)), sel)
                    st.rerun()
                if y_b.button("Hapus", width="stretch", key="btn_del_proj"):
                    storage.delete_project(sel)
                    st.rerun()

# ---------------------------------------------------------------------------
# Beban bergerak
# ---------------------------------------------------------------------------
else:
    page_head("Beban bergerak",
              "Geser beban titik di sepanjang balok sederhana dan lihat reaksi tumpuan serta momen berubah.")

    ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([1.5, 1, 1, 1])
    preset = ctrl1.selectbox("Skenario", [
        "Truk standar (L = 20 m, P = 100 kN)",
        "Truk Bina Marga BM-100 (L = 25 m, P = 100 kN)",
        "Truk AASHTO HS-20 (L = 30 m, P = 145 kN)",
        "Mobil ringan (L = 15 m, P = 25 kN)",
        "Kustom"])

    def_L, def_P, def_x = 20.0, 100.0, 4.6
    if "Bina Marga" in preset: def_L, def_P, def_x = 25.0, 100.0, 6.0
    elif "AASHTO" in preset: def_L, def_P, def_x = 30.0, 145.0, 8.0
    elif "Mobil" in preset: def_L, def_P, def_x = 15.0, 25.0, 3.5

    L_val = ctrl2.number_input("Bentang L (m)", min_value=5.0, max_value=100.0, value=def_L, step=1.0)
    P_val = ctrl3.number_input("Beban P (kN)", min_value=5.0, max_value=1000.0, value=def_P, step=5.0)
    x_val = ctrl4.slider("Posisi x (m)", min_value=0.0, max_value=float(L_val), value=min(float(def_x), float(L_val)), step=0.1)

    components.html(moving_load.render_moving_load_html(L=L_val, P=P_val, initial_x=x_val), height=660, scrolling=False)

    r1, r2 = moving_load.reactions(L_val, P_val, x_val)
    m_curr = moving_load.moment_under_load(L_val, P_val, x_val)
    m_max_abs = (P_val * L_val) / 4.0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Reaksi kiri R₁", f"{r1:.2f} kN")
    c1.caption(f"{r1/P_val*100:.1f}% dari P")
    c2.metric("Reaksi kanan R₂", f"{r2:.2f} kN")
    c2.caption(f"{r2/P_val*100:.1f}% dari P")
    c3.metric("Momen di bawah beban", f"{m_curr:.2f} kN·m")
    c4.metric("Momen maksimum", f"{m_max_abs:.2f} kN·m", help="Terjadi saat beban tepat di tengah bentang (x = L/2).")

    mv_tabs = st.tabs(["Momen dan geser", "Garis pengaruh", "Kirim ke solver", "Teori"])

    with mv_tabs[0]:
        col_bmd, col_sfd = st.columns(2)
        with col_bmd:
            st.plotly_chart(moving_load.plotly_diagrams_figure(L_val, P_val, x_val), width="stretch", key="chart_mv_bmd")
        with col_sfd:
            st.plotly_chart(moving_load.plotly_sfd_figure(L_val, P_val, x_val), width="stretch", key="chart_mv_sfd")

    with mv_tabs[1]:
        st.caption("Garis pengaruh menunjukkan nilai reaksi atau momen di satu potongan ketika beban satuan berada di posisi x.")
        sec_c = st.slider("Potongan tinjauan c (m)", 0.0, float(L_val), float(L_val) / 2.0, 0.5)
        xs_il, il_r1, il_r2, il_vc, il_mc = moving_load.influence_lines(L_val, sec_c)
        il_fig = go.Figure()
        il_fig.add_trace(go.Scatter(x=xs_il, y=il_r1, mode="lines", name="R₁", line=dict(color=plots.COL["M"], width=2)))
        il_fig.add_trace(go.Scatter(x=xs_il, y=il_r2, mode="lines", name="R₂", line=dict(color=plots.COL["V"], width=2)))
        il_fig.add_trace(go.Scatter(x=xs_il, y=il_mc, mode="lines", name=f"M di c = {sec_c:.1f} m", line=dict(color=plots.COL["N"], width=2.5, dash="dash")))
        plots.style_figure(il_fig, "Garis pengaruh", f"Potongan c = {sec_c:.1f} m", height=380)
        il_fig.update_layout(hovermode="x unified", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
        il_fig.update_xaxes(title="Posisi beban satuan x (m)")
        il_fig.update_yaxes(title="Nilai pengaruh")
        st.plotly_chart(il_fig, width="stretch", key="chart_mv_il")

    with mv_tabs[2]:
        st.write("Ubah model ini menjadi balok diskrit dan analisis dengan metode kekakuan langsung di menu Analisis portal 2D.")
        n_elem = st.slider("Jumlah elemen", min_value=4, max_value=40, value=10, step=2)
        if st.button("Kirim ke solver", type="primary"):
            new_model = moving_load.to_structura_model(L=L_val, P=P_val, x=x_val, num_elements=n_elem)
            set_tables(examples.from_model(new_model), f"Jembatan L={L_val:.0f}m (P={P_val:.0f}kN, x={x_val:.1f}m)")
            ss.redirect_page = PAGES[0]
            st.rerun()

    with mv_tabs[3]:
        st.markdown(r"""
Balok sederhana dengan tumpuan sendi di $x=0$ dan rol di $x=L$, dilewati beban titik $P$ pada posisi $x$.

**Reaksi tumpuan**
$$R_1 = \frac{P\,(L - x)}{L}, \quad R_2 = \frac{P\,x}{L}, \quad R_1 + R_2 = P$$

**Momen di bawah beban**
$$M(x) = R_1\,x = \frac{P\,x\,(L - x)}{L}$$

**Momen maksimum absolut** terjadi saat beban di tengah bentang:
$$M_{\max} = \frac{P\,L}{4}$$
""")
