"""
Google Sheets persistence layer for the RREDP traffic counter.

Lets multiple enumerators, each on their own phone, log to the same
live spreadsheet in real time — no server to run, Google Sheets is
the shared database.

SETUP (do this once):

1. Go to console.cloud.google.com -> create a project (or use an
   existing one) -> enable the "Google Sheets API" and
   "Google Drive API".
2. Create a Service Account (IAM & Admin -> Service Accounts),
   then create a JSON key for it and download it.
3. Create a Google Sheet (any name) and share it with the service
   account's email address (found in the JSON key, field
   "client_email") as an Editor.
4. Copy the Sheet's ID from its URL:
   https://docs.google.com/spreadsheets/d/<THIS_PART>/edit
5. In your Streamlit app, add both to Settings -> Secrets
   (or a local .streamlit/secrets.toml when running locally):

   spreadsheet_id = "paste-the-sheet-id-here"

   [gcp_service_account]
   type = "service_account"
   project_id = "..."
   private_key_id = "..."
   private_key = "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
   client_email = "...@....iam.gserviceaccount.com"
   client_id = "..."
   auth_uri = "https://accounts.google.com/o/oauth2/auth"
   token_uri = "https://oauth2.googleapis.com/token"
   auth_provider_x509_cert_url = "https://www.googleapis.com/oauth2/v1/certs"
   client_x509_cert_url = "..."

   (All of these fields come straight out of the downloaded JSON key —
   copy them in as-is. Keep the \n literal in private_key.)

That's it — every enumerator using the deployed app URL writes to and
reads from the same sheet, so counts show up for everyone in real time.
"""

import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

VEHICLE_CATEGORIES = [
    "Motorcycle",
    "TukTuk",
    "Saloon Car",
    "Large Car / Jeep / SUV",
    "Pick-up / Van",
    "Mini-Bus / Matatu",
    "Small Bus (24-40 seats)",
    "Large Bus",
    "Light Truck",
    "Medium Truck",
    "Heavy Truck",
    "Articulated Truck",
    "Other Agric. Machinery / Tractor",
]

HEADER = [
    "county", "road_segment", "location", "direction_from", "direction_to",
    "weather", "enumerator", "count_date", "interval_start", "interval_end",
    "logged_at",
] + VEHICLE_CATEGORIES

WORKSHEET_NAME = "counts"


@st.cache_resource
def _get_client():
    creds = Credentials.from_service_account_info(
        st.secrets["gcp_service_account"], scopes=SCOPES
    )
    return gspread.authorize(creds)


def _get_sheet():
    client = _get_client()
    sh = client.open_by_key(st.secrets["spreadsheet_id"])
    try:
        ws = sh.worksheet(WORKSHEET_NAME)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=WORKSHEET_NAME, rows=2000, cols=len(HEADER) + 2)
        ws.append_row(HEADER)
    if not ws.get_all_values():
        ws.append_row(HEADER)
    return ws


def init_db():
    _get_sheet()


def _row_from(location, direction_from, direction_to, weather, enumerator,
              count_date, interval_start, interval_end, tallies,
              county="", road_segment="", logged_at=""):
    base = {
        "county": county,
        "road_segment": road_segment,
        "location": location,
        "direction_from": direction_from,
        "direction_to": direction_to,
        "weather": weather,
        "enumerator": enumerator,
        "count_date": str(count_date),
        "interval_start": interval_start,
        "interval_end": interval_end,
        "logged_at": logged_at,
    }
    for v in VEHICLE_CATEGORIES:
        base[v] = tallies.get(v, 0)
    return [base.get(col, "") for col in HEADER]


def save_interval(location, direction_from, direction_to, weather, enumerator,
                   count_date, interval_start, interval_end, tallies: dict,
                   county="", road_segment=""):
    from datetime import datetime
    ws = _get_sheet()
    row = _row_from(
        location, direction_from, direction_to, weather, enumerator,
        count_date, interval_start, interval_end, tallies,
        county=county, road_segment=road_segment,
        logged_at=datetime.now().isoformat(timespec="seconds"),
    )
    ws.append_row(row, value_input_option="USER_ENTERED")
    load_data.clear()


def save_bulk(rows: list):
    """rows: list of dicts, each with interval_start, interval_end, and vehicle counts,
    plus session-level fields (location/county/road_segment/etc.) already filled in."""
    from datetime import datetime
    ws = _get_sheet()
    values = []
    for r in rows:
        r = {**r, "logged_at": datetime.now().isoformat(timespec="seconds")}
        values.append([r.get(col, "") for col in HEADER])
    ws.append_rows(values, value_input_option="USER_ENTERED")
    load_data.clear()


@st.cache_data(ttl=15)
def load_data() -> pd.DataFrame:
    ws = _get_sheet()
    records = ws.get_all_records()
    df = pd.DataFrame(records)
    for v in VEHICLE_CATEGORIES:
        if v in df.columns:
            df[v] = pd.to_numeric(df[v], errors="coerce").fillna(0).astype(int)
    return df


def get_locations(df: pd.DataFrame):
    if df.empty or "location" not in df.columns:
        return []
    return sorted(df["location"].dropna().unique().tolist())


def get_road_segments(df: pd.DataFrame):
    if df.empty or "road_segment" not in df.columns:
        return []
    return sorted([s for s in df["road_segment"].dropna().unique().tolist() if s])
