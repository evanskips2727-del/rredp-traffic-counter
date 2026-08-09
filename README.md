# RREDP Traffic Counter — Digital Enumerator App

A Streamlit replacement for the paper "Manual Classified Traffic
Counts" tally sheet used on the Roads for Rural Economic Development
Project (RREDP). Enumerators tap counter buttons in the field for
each vehicle type as it passes; counts are written straight to a
shared Google Sheet, so several enumerators on different phones — at
different stations along the same road — all log to, and see, the
same live dataset.

## Why not OCR the paper sheets?

Automatically reading hand-drawn tally marks (four verticals + one
diagonal = a bundle of 5) off a photo is a genuinely hard computer
vision problem — a wrong read is silent and hard to catch. This app
sidesteps it two ways:

- **Going forward**, count live in the app instead of on paper —
  the count is a clean number the moment it happens.
- **For a backlog of sheets you've already filled by hand**, use the
  Backlog Entry tab: you read your own tally bundles (which you can
  do reliably) and type the totals into a spreadsheet-style grid —
  faster and more accurate than any OCR pipeline for this specific
  problem.

## Features

- Session setup mirrors the paper form header: county, road segment
  / station, location, direction, weather, enumerator, date
- One-tap counters for all 13 vehicle categories on the RREDP sheet
- **Shared, real-time data**: every enumerator's device reads and
  writes the same Google Sheet — no phone-to-phone syncing needed
- Backlog Entry tab for transcribing already-completed paper sheets
  in bulk
- Dashboard: total by vehicle type, traffic volume over the day
  (peak-hour identification), breakdown by road segment, filterable
  by segment and location
- CSV export

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## One-time Google Sheets setup (shared live data)

1. [console.cloud.google.com](https://console.cloud.google.com) →
   create/select a project → enable the **Google Sheets API** and
   **Google Drive API**.
2. IAM & Admin → Service Accounts → create one → create a JSON key
   for it → download the JSON file.
3. Create a Google Sheet (any name), and share it with the service
   account's email (the `client_email` field in the JSON) as an
   **Editor**.
4. Copy the sheet's ID from its URL:
   `https://docs.google.com/spreadsheets/d/<THIS_PART>/edit`
5. Add both to your app's secrets — locally in
   `.streamlit/secrets.toml`, or on Streamlit Community Cloud under
   **Settings → Secrets**:

   ```toml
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
   ```

   All of these come straight out of the downloaded JSON key — paste
   them in as-is (keep the `\n` literal inside `private_key`).

The app creates a `counts` worksheet with headers automatically on
first run. Every enumerator using the deployed app URL from then on
writes to, and reads from, that same sheet in real time.

## Road segments

The Road Segment dropdown is pre-filled with the stations from the
RREDP form header (Chebole, Siongiroi, Labotiet, Gorgor, Ambosi,
Dikkirr, Kilgoris, Enoosaen, Anganga, Mariwa) — edit `ROAD_SEGMENTS`
in `app.py` if your project covers different roads. County is a free
text field since a single road corridor can cross county lines.

## Deploy for free

1. Push this folder to a GitHub repo.
2. Go to [share.streamlit.io](https://share.streamlit.io), connect
   the repo, set `app.py` as the entry point, and add the secrets
   above under the app's settings.
