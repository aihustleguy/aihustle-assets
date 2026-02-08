# Restaurant Automation

Automated content extraction pipeline for restaurant industry articles.

## Project Structure

```
restaurant-automation/
├── CLAUDE.md                # This file
├── .gitignore               # Excludes service-account.json and Python artifacts
├── requirements.txt         # Python dependencies
├── service-account.json     # Google Cloud credentials (GITIGNORED - never commit)
└── scripts/
    └── update_sheets.py     # Main script: reads URLs, extracts metadata, updates sheet
```

## Setup

```bash
pip install -r requirements.txt
```

The `service-account.json` file must exist at the project root. It is gitignored and must be provisioned manually or via a secrets manager.

## Google Sheet

- **Spreadsheet ID**: `1dy2OsVn9FzHNoHSiRHZd0SdbxH2Vbenz9vPydo3winA`
- **Sheet tab**: `ALL POSTS`
- **Column A**: Article URLs (starting row 2)
- **Column B**: Article title (written by script)
- **Column C**: Meta description (written by script)

The service account email (`claude-sheets-bot@spartan-apricot-486816-h8.iam.gserviceaccount.com`) must have Editor access to the spreadsheet.

## Usage

### Test mode — read first 5 URLs
```bash
python scripts/update_sheets.py --test
```

### Full run — process all URLs with empty Column B
```bash
python scripts/update_sheets.py
```

The script processes URLs in batches of 10 with a 1-second delay between requests.

## Security Notes

- `service-account.json` is in `.gitignore` — **never commit credentials**.
- If the key is compromised, rotate it in the GCP Console under IAM > Service Accounts.
