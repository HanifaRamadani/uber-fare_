"""Web estimasi tarif Uber NYC (Streamlit). Jalankan: streamlit run streamlit_app.py"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import predictor

st.set_page_config(page_title="Estimasi Tarif Perjalanan Uber - New York City", layout="centered")

# Gaya tampilan: sederhana dan formal (biru tua, huruf serif untuk judul, tanpa ornamen)
st.markdown("""
<style>
.block-container { max-width: 860px; padding-top: 2.5rem; padding-bottom: 3rem; }
h1, h2, h3 { font-family: Georgia, 'Times New Roman', serif; font-weight: 600; letter-spacing: 0; }
h1 { font-size: 1.85rem; line-height: 1.3; }
h3 { font-size: 1.15rem; margin-top: 1.4rem; }
button[kind="primary"], button[data-testid="stBaseButton-primary"] {
    background-color: #1F3A5F; border: 1px solid #1F3A5F; color: #FFFFFF; border-radius: 3px; padding: 0.5rem 1.8rem; }
button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover {
    background-color: #16304F; border-color: #16304F; color: #FFFFFF; }
[data-testid="stMetricLabel"] { text-transform: uppercase; letter-spacing: 0.04em; font-size: 0.75rem; }
footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


# Model dimuat sekali saja lalu disimpan di cache, supaya tidak dimuat ulang tiap klik
@st.cache_resource
def get_model():
    return predictor.load_model()


try:
    model, meta = get_model()
except FileNotFoundError as err:     # file model belum ter-upload ke GitHub
    st.error(str(err))
    st.stop()
metrics = meta["metrics"]

# Lokasi cepat (longitude, latitude)
PLACES = {
    "Times Square": (-73.9855, 40.7580), "Wall Street": (-74.0090, 40.7060),
    "Central Park": (-73.9654, 40.7829), "Brooklyn Bridge": (-73.9969, 40.7061),
    "Bandara JFK": (-73.7781, 40.6413), "Bandara LaGuardia": (-73.8740, 40.7769),
    "Bandara Newark": (-74.1745, 40.6895), "Grand Central": (-73.9772, 40.7527),
    "Williamsburg": (-73.9573, 40.7081), "Columbia University": (-73.9626, 40.8075),
}
MANUAL = "Koordinat manual"


def location_input(title, key, default_place):
    """Pilih lokasi dari daftar, atau isi koordinat sendiri. Mengembalikan (longitude, latitude, nama)."""
    st.markdown(f"**{title}**")
    options = list(PLACES) + [MANUAL]
    choice = st.selectbox("Lokasi", options, index=options.index(default_place), key=key + "_place")
    if choice == MANUAL:
        lat = st.number_input("Lintang (latitude)", min_value=predictor.LAT[0], max_value=predictor.LAT[1],
                              value=40.7580, step=0.001, format="%.4f", key=key + "_lat")
        lon = st.number_input("Bujur (longitude)", min_value=predictor.LON[0], max_value=predictor.LON[1],
                              value=-73.9855, step=0.001, format="%.4f", key=key + "_lon")
        return lon, lat, f"Koordinat manual ({lat:.4f}, {lon:.4f})"
    lon, lat = PLACES[choice]
    st.caption(f"Koordinat: {lat:.4f}, {lon:.4f}")
    return lon, lat, choice


# ---------------------------------------------------------------- Judul
st.title("Estimasi Tarif Perjalanan Uber di New York City")
st.caption(f"Model regresi {meta['model_name']} · R² {metrics['R2']:.3f} · "
           f"rata-rata selisih (MAE) ${metrics['MAE']:.2f} pada data uji")
st.write("Masukkan rute, waktu, dan jumlah penumpang untuk memperoleh estimasi tarif dalam dolar AS (USD).")
st.divider()

# ---------------------------------------------------------------- Input
st.subheader("1. Rute perjalanan")
with st.container(border=True):
    kiri, kanan = st.columns(2)
    with kiri:
        plon, plat, pnama = location_input("Titik jemput", "pickup", "Times Square")
    with kanan:
        dlon, dlat, dnama = location_input("Titik tujuan", "dropoff", "Bandara JFK")

st.subheader("2. Waktu dan penumpang")
sekarang = datetime.now(ZoneInfo("America/New_York"))
with st.container(border=True):
    c1, c2, c3 = st.columns(3)
    tanggal = c1.date_input("Tanggal jemput", value=sekarang.date(),
                            min_value=date(2009, 1, 1), max_value=date(2035, 12, 31))
    jam = c2.time_input("Jam jemput (waktu New York)", value=sekarang.time().replace(second=0, microsecond=0))
    penumpang = c3.number_input("Jumlah penumpang", min_value=1, max_value=6, value=1, step=1)

# ---------------------------------------------------------------- Hasil
st.subheader("3. Hasil estimasi")
hitung = st.button("Hitung estimasi", type="primary")

if hitung:
    waktu = f"{tanggal:%Y-%m-%d}T{jam:%H:%M}"
    try:
        hasil = predictor.predict_trip(model, metrics["MAE"], waktu, plon, plat, dlon, dlat, int(penumpang))
    except ValueError as err:
        st.error(str(err))
    else:
        a, b, c = st.columns(3)
        a.metric("Estimasi tarif", f"${hasil['fare']:.2f}")
        b.metric("Rentang perkiraan", f"${hasil['range_low']:.2f} – ${hasil['range_high']:.2f}")
        c.metric("Jarak garis lurus", f"{hasil['distance_km']:.1f} km")

        ringkasan = pd.DataFrame({"Keterangan": [
            pnama, dnama, f"{tanggal:%d-%m-%Y}, {jam:%H:%M} (waktu New York)", str(int(penumpang)),
            "Perjalanan dari/ke bandara" if hasil["airport_trip"] else "Perjalanan non-bandara",
        ]}, index=["Titik jemput", "Titik tujuan", "Waktu jemput", "Jumlah penumpang", "Jenis perjalanan"])
        st.table(ringkasan)
        st.caption("Rentang perkiraan = estimasi ± 2 × MAE, sebagai gambaran kasar dan bukan jaminan. "
                   "Estimasi bersifat indikatif dan tidak menggantikan tarif resmi.")
else:
    st.caption("Hasil estimasi akan ditampilkan di sini setelah tombol ditekan.")

st.divider()

# ---------------------------------------------------------------- Catatan model
with st.expander("Catatan metodologi dan keterbatasan"):
    def angka(x):
        return f"{int(x):,}" if x is not None else "-"

    rincian = pd.DataFrame({"Nilai": [
        "Regresi (menebak nilai tarif dalam USD)",
        meta["model_name"],
        f"{angka(meta.get('n_train'))} perjalanan latih, {angka(meta.get('n_test'))} perjalanan uji",
        f"{metrics['R2']:.3f}",
        f"${metrics['MAE']:.2f}",
        f"${metrics['RMSE']:.2f}",
    ]}, index=["Jenis masalah", "Model", "Data", "R² (data uji)", "MAE (data uji)", "RMSE (data uji)"])
    st.table(rincian)
    st.markdown(
        "**Keterbatasan**\n\n"
        "- Model dilatih dari data perjalanan tahun 2009–2015, sehingga tarif saat ini dapat berbeda.\n"
        "- Estimasi tidak memperhitungkan kemacetan, tol, rute aktual, maupun lonjakan harga.\n"
        "- Hanya berlaku untuk wilayah New York City.\n"
        "- Waktu yang diisi dianggap waktu setempat New York. Aplikasi ini tidak memiliki sistem login."
    )
