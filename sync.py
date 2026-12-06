import json
import re
from datetime import datetime
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://ulsavam.kite.kerala.gov.in/2026/subdistrict-kalolsavam-2026/index.php/home/subdistrictHome/134/R0hkV0NVM1BIRGd2OGM5U1Z3YloyZz09"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

def clean_category_name(raw_text: str) -> str:
    text = raw_text.replace("View school points", "").replace("→", "")
    text = " ".join(text.split()).strip()
    text = re.sub(r"\b([A-Za-z]+)\s+\1\b", r"\1", text)
    return text

def fetch_soup(url: str) -> BeautifulSoup:
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    return BeautifulSoup(resp.text, "html.parser")

def parse_table(table) -> list[dict]:
    headers = [th.get_text(" ", strip=True) or f"Col {i+1}" for i, th in enumerate(table.find_all("th"))]
    rows = []
    for tr in table.find_all("tr"):
        cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if not cells:
            continue
        if headers and len(headers) == len(cells):
            rows.append(dict(zip(headers, cells)))
        else:
            rows.append({f"Col {i+1}": val for i, val in enumerate(cells)})
    return rows

def sync():
    home_soup = fetch_soup(BASE_URL)
    home_tables = home_soup.find_all("table")

    leading_schools = parse_table(home_tables[0]) if len(home_tables) > 0 else []
    latest_results = parse_table(home_tables[1]) if len(home_tables) > 1 else []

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
                cat_tables = cat_soup.find_all("table")
                schools = parse_table(cat_tables[0]) if cat_tables else []
                categories[cat_name] = {
                    "url": cat_url,
                    "schools": schools
                }
            except Exception as e:
                categories[cat_name] = {
                    "url": cat_url,
                    "schools": [],
                    "error": str(e)
                }

    output = {
        "subdistrict": "Irikur",
        "source_url": BASE_URL,
        "last_updated": datetime.now().strftime("%d-%m-%Y %I:%M:%S %p"),
        "leading_schools": leading_schools,
        "latest_results": latest_results,
        "categories": categories
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"[{output['last_updated']}] Synced {len(leading_schools)} leading schools, {len(latest_results)} latest results, {len(categories)} categories.")

if __name__ == "__main__":
    sync()
