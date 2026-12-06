import json
import re
from datetime import datetime
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://ulsavam.kite.kerala.gov.in/2026/subdistrict-kalolsavam-2026/index.php/home/subdistrictHome/134/R0hKV0NVM1BiRGd2OGM5U1Z3YloyZz09"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

def clean_category_name(raw_text: str) -> str:
    text = raw_text.replace("View school points", "").replace("→", "")
    text = " ".join(text.split()).strip()
    # Fix duplicated leading tokens like "LP LP General" -> "LP General" or "HS HS Arabic" -> "HS Arabic"
    text = re.sub(r"\b([A-Za-z]+)\s+\1\b", r"\1", text)
    return text

def fetch_soup(url: str) -> BeautifulSoup:
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    return BeautifulSoup(resp.text, "html.parser")

def parse_all_tables(soup: BeautifulSoup):
    tables_out = []
    for idx, table in enumerate(soup.find_all("table")):
        headers = [th.get_text(" ", strip=True) for th in table.find_all("th")]
        rows = []
        for tr in table.find_all("tr"):
            cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if not cells:
                continue
            if headers and len(headers) == len(cells):
                rows.append(dict(zip(headers, cells)))
            else:
                rows.append({"cols": cells})
        tables_out.append({
            "table_index": idx,
            "headers": headers,
            "rows": rows
        })
    return tables_out

def extract_page_highlights(soup: BeautifulSoup):
    # Remove nav/footer noise if present and grab non-empty lines/cards
    main = soup.find("main") or soup.body or soup
    chunks = []
    for el in main.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
        txt = " ".join(el.get_text(" ", strip=True).split())
        if txt and len(txt) > 1 and txt not in chunks:
            chunks.append(txt)
    return chunks[:80]

def sync():
    home_soup = fetch_soup(BASE_URL)

    categories = {}
    seen_urls = set()

    for a in home_soup.find_all("a", href=True):
        label = a.get_text(" ", strip=True)
        if "View school points" in label:
            cat_name = clean_category_name(label)
            cat_url = urljoin(BASE_URL, a["href"])
            if cat_url in seen_urls:
                continue
            seen_urls.add(cat_url)

            try:
                cat_soup = fetch_soup(cat_url)
                tables = parse_all_tables(cat_soup)
                # Flatten rows from all tables for easy display/search
                flat_rows = []
                for t in tables:
                    flat_rows.extend(t["rows"])

                categories[cat_name] = {
                    "url": cat_url,
                    "schools": flat_rows,
                    "tables": tables,
                    "highlights": extract_page_highlights(cat_soup)
                }
            except Exception as e:
                categories[cat_name] = {
                    "url": cat_url,
                    "schools": [],
                    "tables": [],
                    "highlights": [],
                    "error": str(e)
                }

    home_tables = parse_all_tables(home_soup)
    latest_results = []
    for t in home_tables:
        latest_results.extend(t["rows"])

    output = {
        "subdistrict": "Irikur",
        "source_url": BASE_URL,
        "last_updated": datetime.now().strftime("%d-%m-%Y %I:%M:%S %p"),
        "categories": categories,
        "latest_results": latest_results,
        "home_tables": home_tables,
        "home_highlights": extract_page_highlights(home_soup)
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"[{output['last_updated']}] Synced {len(categories)} categories, {len(home_tables)} home tables.")

if __name__ == "__main__":
    sync()
