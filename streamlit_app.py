"""Web estimasi tarif Uber NYC (Streamlit). Jalankan: streamlit run streamlit_app.py"""
from datetime import date, datetime
from html import escape
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import predictor

st.set_page_config(page_title="Estimasi Tarif Perjalanan Uber - New York City", layout="centered")

# Gaya tampilan: biru tua + aksen emas tipis, judul berhuruf serif, kartu putih berbingkai
GAYA = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Source+Serif+4:wght@500;600;700&display=swap');
.stApp { font-family: 'Inter', 'Segoe UI', Arial, sans-serif; }
.block-container { max-width: 880px; padding-top: 1.8rem; padding-bottom: 3rem; }
footer { visibility: hidden; }

.hero { background: #14284B; color: #FFFFFF; padding: 2.1rem 2.2rem 1.9rem; border-radius: 6px;
        border-bottom: 4px solid #B8923A; margin-bottom: 0.6rem; }
.hero .eyebrow { letter-spacing: 0.14em; font-size: 0.72rem; font-weight: 600; text-transform: uppercase;
                 color: #C9D3E6; margin-bottom: 0.7rem; }
.hero h1 { font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif; font-size: 2rem; font-weight: 600;
           color: #FFFFFF; margin: 0 0 0.65rem 0; padding: 0; line-height: 1.25; }
.hero p { color: #D6DEEC; margin: 0; font-size: 0.98rem; line-height: 1.6; }

.step { display: flex; align-items: center; gap: 0.7rem; margin: 1.7rem 0 0.6rem 0; }
.step .num { width: 1.7rem; height: 1.7rem; border-radius: 50%; background: #14284B; color: #FFFFFF;
             font-size: 0.85rem; font-weight: 600; display: flex; align-items: center; justify-content: center; }
.step .ttl { font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif; font-size: 1.25rem; font-weight: 600; }
.step .rule { flex: 1; height: 1px; background: rgba(128, 128, 128, 0.3); }

button[kind="primary"], button[data-testid="stBaseButton-primary"] {
    width: 100%; background-color: #14284B; border: 1px solid #14284B; color: #FFFFFF; border-radius: 4px;
    padding: 0.6rem 1.8rem; font-weight: 600; letter-spacing: 0.02em; }
button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover {
    background-color: #0D1C36; border-color: #0D1C36; color: #FFFFFF; }

.placeholder { border: 1px dashed #B8C1CF; border-radius: 6px; padding: 1.5rem; text-align: center;
               color: #6B7280; background: #FAFBFC; font-size: 0.95rem; }
.result { border: 1px solid #E3E7ED; border-left: 5px solid #14284B; border-radius: 6px; background: #FFFFFF;
          padding: 1.4rem 1.6rem; box-shadow: 0 1px 4px rgba(20, 40, 75, 0.10); color: #1F2933; }
.result .label { font-size: 0.72rem; letter-spacing: 0.12em; text-transform: uppercase; color: #6B7280; font-weight: 600; }
.result .value { font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif; font-size: 3.1rem; font-weight: 700;
                 color: #14284B; line-height: 1.1; margin: 0.3rem 0 0.2rem 0; }
.result .range { color: #4B5563; font-size: 0.95rem; }
.kpis { display: flex; flex-wrap: wrap; gap: 1rem; margin-top: 1.1rem; padding-top: 1rem; border-top: 1px solid #E3E7ED; }
.kpis div { flex: 1; min-width: 130px; }
.kpis span { display: block; font-size: 0.72rem; letter-spacing: 0.08em; text-transform: uppercase; color: #6B7280; margin-bottom: 0.15rem; }
.kpis b { font-size: 1.05rem; color: #1F2933; font-weight: 600; }
table.detail { width: 100%; border-collapse: collapse; margin-top: 1rem; font-size: 0.93rem; background: #FFFFFF; color: #1F2933; }
table.detail td { padding: 0.65rem 0.85rem; border: 1px solid #E3E7ED; }
table.detail td:first-child { width: 34%; color: #6B7280; background: #F7F8FA; }
.catatan { color: #6B7280; font-size: 0.82rem; margin-top: 0.8rem; line-height: 1.5; }
@media (max-width: 640px) { .hero h1 { font-size: 1.55rem; } .result .value { font-size: 2.5rem; } }
</style>
"""
st.markdown(GAYA, unsafe_allow_html=True)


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


def langkah(nomor, judul):
    """Judul bagian bernomor."""
    st.markdown(f'<div class="step"><div class="num">{nomor}</div><div class="ttl">{escape(judul)}</div>'
                f'<div class="rule"></div></div>', unsafe_allow_html=True)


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
st.markdown("""
<div class="hero">
  <div class="eyebrow">Estimasi tarif &middot; New York City</div>
  <h1>Estimasi Tarif Perjalanan Uber</h1>
  <p>Masukkan rute, waktu, dan jumlah penumpang untuk memperoleh estimasi tarif dalam dolar AS (USD).</p>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- Input
langkah(1, "Rute perjalanan")
with st.container(border=True):
    kiri, kanan = st.columns(2)
    with kiri:
        plon, plat, pnama = location_input("Titik jemput", "pickup", "Times Square")
    with kanan:
        dlon, dlat, dnama = location_input("Titik tujuan", "dropoff", "Bandara JFK")
    peta = pd.DataFrame({"lat": [plat, dlat], "lon": [plon, dlon]})
    try:
        st.map(peta, height=260)      # height tersedia di Streamlit versi baru
    except TypeError:
        st.map(peta)

langkah(2, "Waktu dan penumpang")
sekarang = datetime.now(ZoneInfo("America/New_York"))
with st.container(border=True):
    c1, c2, c3 = st.columns(3)
    tanggal = c1.date_input("Tanggal jemput", value=sekarang.date(),
                            min_value=date(2009, 1, 1), max_value=date(2035, 12, 31))
    jam = c2.time_input("Jam jemput (waktu New York)", value=sekarang.time().replace(second=0, microsecond=0))
    penumpang = c3.number_input("Jumlah penumpang", min_value=1, max_value=6, value=1, step=1)

# ---------------------------------------------------------------- Hasil
langkah(3, "Hasil estimasi")
hitung = st.button("Hitung estimasi", type="primary")

if hitung:
    waktu = f"{tanggal:%Y-%m-%d}T{jam:%H:%M}"
    try:
        hasil = predictor.predict_trip(model, metrics["MAE"], waktu, plon, plat, dlon, dlat, int(penumpang))
    except ValueError as err:
        st.error(str(err))
    else:
        jenis = "Bandara" if hasil["airport_trip"] else "Non-bandara"
        baris = [("Titik jemput", pnama), ("Titik tujuan", dnama),
                 ("Waktu jemput", f"{tanggal:%d-%m-%Y}, {jam:%H:%M} (waktu New York)")]
        tabel = "".join(f"<tr><td>{escape(k)}</td><td>{escape(v)}</td></tr>" for k, v in baris)
        st.markdown(f"""
<div class="result">
  <div class="label">Estimasi tarif</div>
  <div class="value">${hasil['fare']:.2f}</div>
  <div class="range">Rentang perkiraan ${hasil['range_low']:.2f} &ndash; ${hasil['range_high']:.2f}</div>
  <div class="kpis">
    <div><span>Jarak garis lurus</span><b>{hasil['distance_km']:.1f} km</b></div>
    <div><span>Jenis perjalanan</span><b>{jenis}</b></div>
    <div><span>Penumpang</span><b>{int(penumpang)} orang</b></div>
  </div>
</div>
<table class="detail">{tabel}</table>
<div class="catatan">Rentang perkiraan = estimasi &plusmn; 2 &times; MAE, sebagai gambaran kasar dan bukan jaminan.
Estimasi bersifat indikatif dan tidak menggantikan tarif resmi.</div>
""", unsafe_allow_html=True)
else:
    st.markdown('<div class="placeholder">Hasil estimasi akan ditampilkan di sini setelah tombol ditekan.</div>',
                unsafe_allow_html=True)
