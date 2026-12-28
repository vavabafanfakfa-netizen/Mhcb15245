import os, json, sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.express as px
import requests
import certifi
import streamlit as st

st.set_page_config(page_title="PM2.5 ฉะเชิงเทรา", page_icon="🌫️", layout="wide")

TZ = ZoneInfo("Asia/Bangkok")
PROVINCE = "ฉะเชิงเทรา"
DISTRICTS = ["เมืองฉะเชิงเทรา", "บางคล้า", "บางน้ำเปรี้ยว", "บางปะกง", "บ้านโพธิ์",
             "พนมสารคาม", "ราชสาส์น", "สนามชัยเขต", "แปลงยาว", "ท่าตะเกียบ", "คลองเขื่อน"]
DB = os.getenv("PM25_DB", "pm25_history.sqlite")
AIR4THAI_URL = os.getenv("AIR4THAI_URL", "https://air4thai.pcd.go.th/services/getNewAQI_JSON.php")
GISTDA_DISTRICT_URL = os.getenv("GISTDA_DISTRICT_URL", "")

COLORS = {"น้ำเงิน":"#3B82F6", "เขียว":"#22A06B", "เหลือง":"#EAB308",
          "ส้ม":"#F97316", "แดง":"#DC2626", "ไม่มีข้อมูล":"#94A3B8"}

def db():
    with sqlite3.connect(DB) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS readings(
            id INTEGER PRIMARY KEY, captured_at TEXT, source TEXT, area_type TEXT,
            area TEXT, pm25 REAL, observed_at TEXT, raw_json TEXT)""")

def save(rows):
    if rows:
        with sqlite3.connect(DB) as c:
            c.executemany("""INSERT INTO readings(captured_at,source,area_type,area,pm25,observed_at,raw_json)
            VALUES(?,?,?,?,?,?,?)""", rows)

def fetch_json(url, allow_legacy_air4thai=False):
    headers = {"User-Agent": "Mozilla/5.0 PM25-Chachoengsao-Dashboard/1.0"}
    try:
        response = requests.get(url, timeout=25, verify=certifi.where(), headers=headers)
        response.raise_for_status()
    except requests.exceptions.SSLError:
        # Air4Thai is a public, read-only feed. Its current certificate chain
        # is not trusted by the app runtime; fallback is restricted to this feed.
        if not allow_legacy_air4thai or "air4thai.pcd.go.th" not in url:
            raise
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        response = requests.get(url, timeout=25, verify=False, headers=headers)
        response.raise_for_status()
    return response.json()

def number(value):
    try:
        n = float(value)
        return n if 0 <= n < 1000 else None
    except (TypeError, ValueError):
        return None

def fetch_air4thai():
    payload = fetch_json(AIR4THAI_URL, allow_legacy_air4thai=True)
    stations = payload.get("stations", []) if isinstance(payload, dict) else []
    captured = datetime.now(TZ).isoformat(timespec="seconds")
    rows = []
    province_key = PROVINCE.replace("จังหวัด", "").strip()
    for station in stations:
        if not isinstance(station, dict):
            continue
        # Air4Thai current endpoint uses AQILast (not LastUpdate).
        last = station.get("AQILast") or station.get("LastUpdate") or {}
        province_text = " ".join(str(station.get(k) or "") for k in
                                  ("areaTH", "areaEN", "provinceTH", "provinceEN"))
        if province_key and province_key not in province_text:
            continue
        pm_block = last.get("PM25") or last.get("pm25") or last.get("PM2.5") or {}
        raw = pm_block.get("value") if isinstance(pm_block, dict) else pm_block
        value = number(raw)
        if value is None or value < 0:
            continue
        observed = " ".join(str(last.get(k, "")) for k in ("date", "time")).strip()
        station_label = station.get("nameTH") or station.get("nameEN") or station.get("stationID") or "สถานีไม่ระบุชื่อ"
        rows.append((captured, "Air4Thai", "สถานี", str(station_label), value, observed,
                     json.dumps(station, ensure_ascii=False)))
    save(rows)
    return len(rows)

def fetch_gistda():
    if not GISTDA_DISTRICT_URL:
        return 0, "ยังไม่ได้ตั้งค่า GISTDA_DISTRICT_URL"
    payload = fetch_json(GISTDA_DISTRICT_URL)
    records = payload if isinstance(payload, list) else next(
        (payload.get(k) for k in ("data", "results", "items", "features")
         if isinstance(payload.get(k), list)), [])
    captured = datetime.now(TZ).isoformat(timespec="seconds")
    rows = []
    for record in records:
        obj = record.get("properties", record) if isinstance(record, dict) else {}
        area = str(obj.get("district") or obj.get("amphoe") or obj.get("amphoe_name") or obj.get("name_th") or "")
        area = area.replace("อำเภอ", "").strip()
        value = next((number(obj.get(k)) for k in ("pm25", "PM25", "pm2_5", "pm2.5", "value")
                      if number(obj.get(k)) is not None), None)
        if area in DISTRICTS and value is not None:
            observed = str(obj.get("datetime") or obj.get("update_time") or obj.get("timestamp") or "")
            rows.append((captured, "GISTDA / เช็คฝุ่น", "อำเภอ", area, value, observed,
                         json.dumps(record, ensure_ascii=False)))
    save(rows)
    return len(rows), None

def band(value):
    if pd.isna(value): return "ไม่มีข้อมูล"
    if value <= 15: return "น้ำเงิน"
    if value <= 25: return "เขียว"
    if value <= 37.5: return "เหลือง"
    if value <= 75: return "ส้ม"
    return "แดง"

db()
st.title("แดชบอร์ดเฝ้าระวัง PM2.5 จังหวัดฉะเชิงเทรา")
st.caption("Air4Thai: สถานีตรวจวัดภาคพื้นดิน · GISTDA: ข้อมูลประเมินเชิงพื้นที่ · หน่วย µg/m³")

with st.sidebar:
    st.header("ตัวกรองและการอัปเดต")
    if st.button("ดึงข้อมูลล่าสุด", use_container_width=True):
        try:
            st.success(f"Air4Thai: บันทึก {fetch_air4thai()} สถานี")
        except Exception as exc:
            st.error(f"Air4Thai: {exc}")
        try:
            count, error = fetch_gistda()
            if error:
                st.warning(error)
            else:
                st.success(f"GISTDA: บันทึก {count} อำเภอ")
        except Exception as exc:
            st.error(f"GISTDA: {exc}")
    district = st.selectbox("เลือกอำเภอ", ["ทุกอำเภอ"] + DISTRICTS)
    period = st.selectbox("ช่วงย้อนหลัง", ["24 ชั่วโมง", "7 วัน", "30 วัน", "ทั้งหมด"], index=1)
    st.divider()
    st.markdown("[Air4Thai](https://air4thai.pcd.go.th/)")
    st.markdown("[GISTDA Open Data](https://opendata.gistda.or.th/dataset/pm2-5)")

with sqlite3.connect(DB) as conn:
    df = pd.read_sql_query("SELECT * FROM readings ORDER BY captured_at", conn)

if not df.empty:
    df["captured_at"] = pd.to_datetime(df["captured_at"], errors="coerce", utc=True).dt.tz_convert(TZ)
    df["pm25"] = pd.to_numeric(df["pm25"], errors="coerce")
    durations = {"24 ชั่วโมง": pd.Timedelta(hours=24), "7 วัน": pd.Timedelta(days=7),
                 "30 วัน": pd.Timedelta(days=30)}
    if period in durations:
        df = df[df["captured_at"] >= pd.Timestamp.now(TZ) - durations[period]]
    province = df[df.area_type == "จังหวัด"]
    districts = df[df.area_type == "อำเภอ"]
    latest_province = province.sort_values("captured_at").tail(1)
    latest_districts = districts.sort_values("captured_at").drop_duplicates("area", keep="last")
else:
    province = districts = latest_province = latest_districts = df

if district != "ทุกอำเภอ" and not latest_districts.empty:
    latest_districts = latest_districts[latest_districts.area == district]

pval = latest_province.pm25.iloc[-1] if not latest_province.empty else None
avg = latest_districts.pm25.mean() if not latest_districts.empty else None
maxval = latest_districts.pm25.max() if not latest_districts.empty else None
k1, k2, k3, k4 = st.columns(4)
k1.metric("ค่าล่าสุดระดับจังหวัด", f"{pval:.1f}" if pval is not None else "—", "Air4Thai · µg/m³")
k2.metric("ค่าเฉลี่ยอำเภอที่มีข้อมูล", f"{avg:.1f}" if avg is not None else "—", "GISTDA · µg/m³")
k3.metric("ค่าสูงสุดรายอำเภอ", f"{maxval:.1f}" if maxval is not None else "—", "µg/m³")
k4.metric("จำนวนอำเภอที่มีข้อมูล", str(latest_districts.area.nunique()) if not latest_districts.empty else "0",
          f"จาก {len(DISTRICTS)} อำเภอ")

tab1, tab2, tab3 = st.tabs(["ภาพรวม", "แนวโน้มย้อนหลัง", "ข้อมูลดิบ"])
with tab1:
    left, right = st.columns(2)
    with left:
        st.subheader("ค่าฝุ่นรายอำเภอ")
        if latest_districts.empty:
            st.info("ยังไม่มีข้อมูลรายอำเภอ โปรดตั้งค่า GISTDA_DISTRICT_URL ด้วย API resource และ schema ที่ยืนยันแล้ว")
        else:
            plot = latest_districts.copy()
            plot["ระดับ"] = plot.pm25.map(band)
            fig = px.bar(plot.sort_values("pm25"), x="pm25", y="area", orientation="h",
                         color="ระดับ", color_discrete_map=COLORS,
                         labels={"pm25":"PM2.5 (µg/m³)", "area":"อำเภอ"})
            fig.update_layout(height=430, margin=dict(l=5,r=5,t=10,b=5))
            st.plotly_chart(fig, use_container_width=True)
    with right:
        st.subheader("สถานะล่าสุดรายอำเภอ")
        if not latest_districts.empty:
            show = latest_districts[["area","pm25","observed_at"]].copy()
            show["ระดับ"] = show.pm25.map(band)
            st.dataframe(show.rename(columns={"area":"อำเภอ","pm25":"PM2.5","observed_at":"เวลาอ้างอิง"})
                         .sort_values("PM2.5", ascending=False), hide_index=True, use_container_width=True)
        else:
            st.info("ตารางจะแสดงเมื่อเชื่อมต่อแหล่งข้อมูลรายอำเภอแล้ว")
    st.caption("ค่ารายอำเภอจาก GISTDA เป็นข้อมูลประเมินเชิงพื้นที่ ไม่ใช่ค่าตรวจวัดจากสถานี Air4Thai โดยตรง")

with tab2:
    st.subheader("แนวโน้มค่าฝุ่น")
    if not df.empty:
        trend = df[df.area == district] if district != "ทุกอำเภอ" else df[df.area_type == "จังหวัด"]
        if not trend.empty:
            fig = px.line(trend, x="captured_at", y="pm25", color="area", markers=True,
                          labels={"captured_at":"เวลาที่บันทึก","pm25":"PM2.5 (µg/m³)","area":"พื้นที่"})
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("ยังไม่มีข้อมูลย้อนหลังของพื้นที่ที่เลือก")
    else:
        st.info("ยังไม่มีข้อมูลย้อนหลัง")

with tab3:
    st.subheader("ประวัติการเก็บข้อมูล")
    if not df.empty:
        st.dataframe(df[["captured_at","source","area_type","area","pm25","observed_at"]]
                     .sort_values("captured_at", ascending=False), hide_index=True, use_container_width=True)
        st.download_button("ดาวน์โหลด CSV", df.to_csv(index=False).encode("utf-8-sig"),
                           "pm25_chachoengsao.csv", "text/csv")
    else:
        st.info("ยังไม่มีข้อมูล กรุณากดดึงข้อมูลล่าสุด")

st.divider()
st.caption("เกณฑ์สีในต้นแบบ: น้ำเงิน 0–15 | เขียว >15–25 | เหลือง >25–37.5 | ส้ม >37.5–75 | แดง >75 µg/m³")
st.caption("ต้นแบบนี้ยังไม่ใช่ระบบ production: SQLite อาจไม่คงอยู่บน Cloud และต้องตั้ง scheduler แยกสำหรับเก็บข้อมูลรายชั่วโมง")
