#!/usr/bin/env python3
"""Fetch article metadata from URLs in a Google Sheet and write back title + meta description."""

import os
import sys
import time

import requests
from bs4 import BeautifulSoup
from google.oauth2 import service_account
from googleapiclient.discovery import build

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
SERVICE_ACCOUNT_FILE = os.path.join(os.path.dirname(__file__), "..", "service-account.json")
SPREADSHEET_ID = "1dy2OsVn9FzHNoHSiRHZd0SdbxH2Vbenz9vPydo3winA"
SHEET_TAB = "ALL POSTS"
BATCH_SIZE = 10
REQUEST_TIMEOUT = 15  # seconds per HTTP request
RATE_LIMIT_DELAY = 1  # seconds between fetches to be polite


def get_sheets_service():
    """Authenticate and return a Google Sheets API service instance."""
    creds = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE, scopes=SCOPES
    )
    return build("sheets", "v4", credentials=creds)


def read_column_a(service, start_row=2, end_row=1000):
    """Read article URLs from Column A (rows start_row..end_row)."""
    range_name = f"'{SHEET_TAB}'!A{start_row}:A{end_row}"
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=SPREADSHEET_ID, range=range_name)
        .execute()
    )
    return result.get("values", [])


def read_column_b(service, start_row=2, end_row=1000):
    """Read Column B to check which rows already have titles."""
    range_name = f"'{SHEET_TAB}'!B{start_row}:B{end_row}"
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=SPREADSHEET_ID, range=range_name)
        .execute()
    )
    return result.get("values", [])


def fetch_article_metadata(url):
    """Fetch an article URL and extract key metadata.

    Returns a dict with: title, h1, h2s, meta_description, first_paragraphs.
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; RestaurantAutomationBot/1.0; "
            "+https://github.com/aihustleguy)"
        )
    }
    resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    # Title
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""

    # H1
    h1_tag = soup.find("h1")
    h1 = h1_tag.get_text(strip=True) if h1_tag else ""

    # H2s
    h2_tags = soup.find_all("h2")
    h2s = [tag.get_text(strip=True) for tag in h2_tags]

    # Meta description
    meta_tag = soup.find("meta", attrs={"name": "description"})
    meta_description = meta_tag["content"].strip() if meta_tag and meta_tag.get("content") else ""

    # First 3 paragraphs
    p_tags = soup.find_all("p")
    first_paragraphs = []
    for p in p_tags:
        text = p.get_text(strip=True)
        if text:
            first_paragraphs.append(text)
            if len(first_paragraphs) >= 3:
                break

    return {
        "title": title,
        "h1": h1,
        "h2s": h2s,
        "meta_description": meta_description,
        "first_paragraphs": first_paragraphs,
    }


def write_title_and_meta(service, row_number, title, meta_description):
    """Write title to Column B and meta description to Column C for a given row."""
    range_name = f"'{SHEET_TAB}'!B{row_number}:C{row_number}"
    body = {"values": [[title, meta_description]]}
    service.spreadsheets().values().update(
        spreadsheetId=SPREADSHEET_ID,
        range=range_name,
        valueInputOption="RAW",
        body=body,
    ).execute()


def process_urls(service, limit=None):
    """Read URLs from the sheet and process those missing a title (Column B empty).

    Args:
        service: Authenticated Sheets API service.
        limit: Optional max number of URLs to process.
    """
    urls = read_column_a(service)
    titles = read_column_b(service)

    # Build work list: rows where Column A has a URL but Column B is empty
    to_process = []
    for idx, row in enumerate(urls):
        url = row[0].strip() if row else ""
        if not url:
            continue
        # titles may be shorter than urls list
        existing_title = ""
        if idx < len(titles) and titles[idx]:
            existing_title = titles[idx][0].strip()
        if not existing_title:
            sheet_row = idx + 2  # +2 because data starts at row 2, idx is 0-based
            to_process.append((sheet_row, url))

    if limit:
        to_process = to_process[:limit]

    total = len(to_process)
    print(f"Found {total} URL(s) to process.")

    for batch_start in range(0, total, BATCH_SIZE):
        batch = to_process[batch_start : batch_start + BATCH_SIZE]
        print(f"\n--- Batch {batch_start // BATCH_SIZE + 1} ({len(batch)} URLs) ---")

        for sheet_row, url in batch:
            print(f"  Row {sheet_row}: {url}")
            try:
                metadata = fetch_article_metadata(url)
                title = metadata["title"]
                meta_desc = metadata["meta_description"]
                print(f"    Title: {title[:80]}{'...' if len(title) > 80 else ''}")
                print(f"    Meta:  {meta_desc[:80]}{'...' if len(meta_desc) > 80 else ''}")
                print(f"    H1:    {metadata['h1'][:80]}")
                print(f"    H2s:   {len(metadata['h2s'])} found")
                print(f"    Paras: {len(metadata['first_paragraphs'])} found")

                write_title_and_meta(service, sheet_row, title, meta_desc)
                print(f"    -> Written to sheet.")
            except requests.RequestException as e:
                print(f"    ERROR fetching URL: {e}")
            except Exception as e:
                print(f"    ERROR processing: {e}")

            time.sleep(RATE_LIMIT_DELAY)

    print(f"\nDone. Processed {total} URL(s).")


def read_first_n_urls(service, n=5):
    """Read and display the first N URLs from Column A (for testing)."""
    urls = read_column_a(service, start_row=2, end_row=2 + n - 1)
    print(f"First {n} URLs from '{SHEET_TAB}' Column A:")
    for i, row in enumerate(urls, start=2):
        url = row[0].strip() if row else "(empty)"
        print(f"  Row {i}: {url}")
    return urls


if __name__ == "__main__":
    service = get_sheets_service()

    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        read_first_n_urls(service, n=5)
    else:
        process_urls(service)
