"""
RREDP Manual Classified Traffic Count — Digital Enumerator App
================================================================
Replaces the paper tally sheet with a live-counting Streamlit app.
Enumerators tap a button per vehicle that passes; counts are logged
per 15-minute interval straight to a shared Google Sheet, so every
enumerator's phone writes to — and every dashboard reads from — the
same live dataset.

Run locally:
    pip install -r requirements.txt
    streamlit run app.py

Deploy free on Streamlit Community Cloud by pushing this folder to
a GitHub repo and connecting it at share.streamlit.io. See db.py
for the one-time Google Sheets service-account setup steps.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta

from db import (
    init_db, save_interval, save_bulk, load_data,
    get_locations, get_road_segments, VEHICLE_CATEGORIES,
)

# ---------------------------------------------------------------
# Road corridor stations, from the RREDP form header. Extend this
# list if your project covers additional roads.
# ---------------------------------------------------------------
ROAD_SEGMENTS = [
    "Chebole", "Siongiroi", "Labotiet", "Gorgor", "Ambosi",
    "Dikkirr", "Kilgoris", "Enoosaen", "Anganga", "Mariwa",
]

INTERVAL_MINUTES = 15

st.set_page_config(page_title="RREDP Traffic Counter", page_icon="🚦", layout="wide")

try:
    init_db()
except Exception as e:
    st.error(
        "Could not connect to the Google Sheet. Check that `spreadsheet_id` and "
        "`gcp_service_account` are set in Secrets and that the sheet is shared "
        f"with the service account's email as an Editor.\n\nDetails: {e}"
    )
    st.stop()

# ---------------------------------------------------------------
# Session setup (mirrors the sheet header: county/road, location,
# direction, weather)
# ---------------------------------------------------------------
st.sidebar.header("Count Session")

if "session_started" not in st.session_state:
    st.session_state.session_started = False

with st.sidebar.form("session_form"):
    county = st.text_input("County", value=st.session_state.get("county", ""))
    road_segment = st.selectbox(
        "Road Segment / Station",
        ROAD_SEGMENTS,
        index=ROAD_SEGMENTS.index(st.session_state["road_segment"])
        if st.session_state.get("road_segment") in ROAD_SEGMENTS else 1,
    )
    location_name = st.text_input("Location Name", value=st.session_state.get("location_name", "Siongiroi"))
    direction_from = st.text_input("Direction From", value=st.session_state.get("direction_from", "Ndanai"))
    direction_to = st.text_input("Direction To", value=st.session_state.get("direction_to", "Siongiroi"))
    weather = st.selectbox("Weather", ["Sunny", "Cloudy", "Rainy", "Overcast"], index=0)
    enumerator = st.text_input("Enumerator Name", value=st.session_state.get("enumerator", ""))
    count_date = st.date_input("Date", value=datetime.now().date())
    start_now = st.form_submit_button("Start / Update Session")

if start_now:
    st.session_state.county = county
    st.session_state.road_segment = road_segment
    st.session_state.location_name = location_name
    st.session_state.direction_from = direction_from
    st.session_state.direction_to = direction_to
    st.session_state.weather = weather
    st.session_state.enumerator = enumerator
    st.session_state.count_date = str(count_date)
    st.session_state.session_started = True
    if "interval_start" not in st.session_state:
        st.session_state.interval_start = datetime.now().replace(second=0, microsecond=0)
    if "tallies" not in st.session_state:
        st.session_state.tallies = {v: 0 for v in VEHICLE_CATEGORIES}

if not st.session_state.session_started:
    st.info("Fill in the session details in the sidebar and click **Start / Update Session** to begin counting.")
    st.stop()

if "tallies" not in st.session_state:
    st.session_state.tallies = {v: 0 for v in VEHICLE_CATEGORIES}
if "interval_start" not in st.session_state:
    st.session_state.interval_start = datetime.now().replace(second=0, microsecond=0)

tab_count, tab_backlog, tab_dashboard, tab_export = st.tabs(
    ["🔢 Live Count", "📋 Backlog Entry", "📊 Dashboard", "⬇️ Export"]
)

# ---------------------------------------------------------------
# TAB 1 — Live counting (real-time, in the field)
# ---------------------------------------------------------------
with tab_count:
    interval_end = st.session_state.interval_start + timedelta(minutes=INTERVAL_MINUTES)
    st.subheader(
        f"{st.session_state.road_segment} — {st.session_state.location_name}: "
        f"{st.session_state.direction_from} → {st.session_state.direction_to}"
    )
    st.caption(
        f"County: {st.session_state.county or '—'}  |  "
        f"Interval: {st.session_state.interval_start.strftime('%H:%M')} "
        f"– {interval_end.strftime('%H:%M')}  |  Weather: {st.session_state.weather}"
    )

    cols = st.columns(4)
    for i, vehicle in enumerate(VEHICLE_CATEGORIES):
        col = cols[i % 4]
        with col:
            count = st.session_state.tallies[vehicle]
            st.metric(vehicle, count)
            b1, b2 = st.columns(2)
            if b1.button("➕", key=f"add_{vehicle}", use_container_width=True):
                st.session_state.tallies[vehicle] += 1
                st.rerun()
            if b2.button("➖", key=f"sub_{vehicle}", use_container_width=True, disabled=count == 0):
                st.session_state.tallies[vehicle] = max(0, count - 1)
                st.rerun()

    st.divider()
    total_this_interval = sum(st.session_state.tallies.values())
    st.write(f"**Total this interval: {total_this_interval}**")

    save_col, reset_col = st.columns(2)
    if save_col.button("✅ Save Interval & Start Next", type="primary", use_container_width=True):
        save_interval(
            location=st.session_state.location_name,
            direction_from=st.session_state.direction_from,
            direction_to=st.session_state.direction_to,
            weather=st.session_state.weather,
            enumerator=st.session_state.enumerator,
            count_date=st.session_state.count_date,
            interval_start=st.session_state.interval_start.strftime("%H:%M"),
            interval_end=interval_end.strftime("%H:%M"),
            tallies=st.session_state.tallies,
            county=st.session_state.county,
            road_segment=st.session_state.road_segment,
        )
        st.session_state.interval_start = interval_end
        st.session_state.tallies = {v: 0 for v in VEHICLE_CATEGORIES}
        st.success("Interval saved to the shared sheet.")
        st.rerun()

    if reset_col.button("🔄 Reset Current Interval (discard)", use_container_width=True):
        st.session_state.tallies = {v: 0 for v in VEHICLE_CATEGORIES}
        st.rerun()

# ---------------------------------------------------------------
# TAB 2 — Backlog entry: transcribe already-completed paper sheets.
# You've already counted the tally groups by hand (four verticals +
# one diagonal = 5) — just type the totals per interval below. This
# is deliberately manual, not OCR: a misread bundle of 5 is an error
# a computer vision model can make silently, but you won't.
# ---------------------------------------------------------------
with tab_backlog:
    st.write(
        "Transcribe a paper sheet you've already counted by hand. Add one row "
        "per time interval, type the vehicle totals you counted, then submit."
    )
    default_rows = pd.DataFrame(
        [{"Interval Start": "", "Interval End": "", **{v: 0 for v in VEHICLE_CATEGORIES}}]
    )
    edited = st.data_editor(
        default_rows,
        num_rows="dynamic",
        use_container_width=True,
        key="backlog_editor",
    )

    if st.button("📤 Submit backlog rows to shared sheet", type="primary"):
        valid_rows = edited[edited["Interval Start"].astype(str).str.strip() != ""]
        if valid_rows.empty:
            st.warning("Add at least one row with an Interval Start filled in.")
        else:
            rows_to_save = []
            for _, r in valid_rows.iterrows():
                row = {
                    "county": st.session_state.county,
                    "road_segment": st.session_state.road_segment,
                    "location": st.session_state.location_name,
                    "direction_from": st.session_state.direction_from,
                    "direction_to": st.session_state.direction_to,
                    "weather": st.session_state.weather,
                    "enumerator": st.session_state.enumerator,
                    "count_date": st.session_state.count_date,
                    "interval_start": r["Interval Start"],
                    "interval_end": r["Interval End"],
                }
                for v in VEHICLE_CATEGORIES:
                    row[v] = int(r[v]) if pd.notna(r[v]) else 0
                rows_to_save.append(row)
            save_bulk(rows_to_save)
            st.success(f"Submitted {len(rows_to_save)} interval(s) to the shared sheet.")
            st.rerun()

# ---------------------------------------------------------------
# TAB 3 — Dashboard for decision-making
# ---------------------------------------------------------------
with tab_dashboard:
    if st.button("🔁 Refresh data"):
        load_data.clear()
    df = load_data()
    if df.empty:
        st.info("No saved intervals yet — log or submit at least one interval to see the dashboard.")
    else:
        f1, f2 = st.columns(2)
        segments = get_road_segments(df)
        chosen_segments = f1.multiselect("Filter by road segment", segments, default=segments)
        locations = get_locations(df)
        chosen_locations = f2.multiselect("Filter by location", locations, default=locations)

        df_f = df.copy()
        if chosen_segments:
            df_f = df_f[df_f["road_segment"].isin(chosen_segments)]
        if chosen_locations:
            df_f = df_f[df_f["location"].isin(chosen_locations)]

        total_vehicles = df_f[VEHICLE_CATEGORIES].sum().sum()
        st.metric("Total vehicles counted", int(total_vehicles))

        vehicle_totals = df_f[VEHICLE_CATEGORIES].sum().sort_values(ascending=False)
        fig1 = px.bar(
            vehicle_totals,
            title="Total counts by vehicle type",
            labels={"value": "Count", "index": "Vehicle type"},
        )
        st.plotly_chart(fig1, use_container_width=True)

        by_interval = df_f.groupby("interval_start")[VEHICLE_CATEGORIES].sum().sum(axis=1).reset_index()
        by_interval.columns = ["Interval Start", "Total Vehicles"]
        fig2 = px.line(
            by_interval, x="Interval Start", y="Total Vehicles", markers=True,
            title="Traffic volume over the day (peak-hour identification)",
        )
        st.plotly_chart(fig2, use_container_width=True)

        if "road_segment" in df_f.columns and df_f["road_segment"].nunique() > 1:
            by_segment = df_f.groupby("road_segment")[VEHICLE_CATEGORIES].sum().sum(axis=1).sort_values(ascending=False)
            fig3 = px.bar(
                by_segment, title="Total volume by road segment",
                labels={"value": "Count", "index": "Road segment"},
            )
            st.plotly_chart(fig3, use_container_width=True)

        st.subheader("Raw logged intervals")
        st.dataframe(df_f, use_container_width=True)

# ---------------------------------------------------------------
# TAB 4 — Export
# ---------------------------------------------------------------
with tab_export:
    df = load_data()
    if df.empty:
        st.info("Nothing to export yet.")
    else:
        st.download_button(
            "Download all data as CSV",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="rredp_traffic_counts.csv",
            mime="text/csv",
        )
        st.dataframe(df, use_container_width=True)
