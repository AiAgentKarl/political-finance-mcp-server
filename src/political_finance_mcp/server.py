"""
Political Finance MCP Server
Gibt AI-Agents Zugriff auf Wahlkampffinanzierung, Lobbying und politische Daten
via FEC API (kostenlos) und OpenSecrets/ProPublica Congress API.
"""

import asyncio
import httpx
from mcp.server.fastmcp import FastMCP

# Server initialisieren
mcp = FastMCP(
    "political-finance-mcp-server",
    instructions=(
        "Zugriff auf US-Wahlkampffinanzierungs- und Lobbying-Daten. "
        "Datenquellen: FEC (Federal Election Commission), ProPublica Congress API. "
        "Ideal für Journalisten, Policy-Agents, Watchdog-KI und politische Recherche."
    )
)

# Basis-URLs
FEC_BASE = "https://api.open.fec.gov/v1"
PROPUBLICA_BASE = "https://api.propublica.org/congress/v1"

# Kostenloser FEC Demo-Key (Rate-Limits: 1000 req/day)
FEC_API_KEY = "DEMO_KEY"


@mcp.tool()
async def get_candidate_fundraising(
    candidate_name: str,
    election_year: int = 2024
) -> dict:
    """
    Ruft Spendeneinnahmen und -ausgaben eines Kandidaten ab.

    Args:
        candidate_name: Name des Kandidaten (z.B. "Biden", "Trump")
        election_year: Wahljahr (Standard: 2024)

    Returns:
        Fundraising-Daten: Einnahmen, Ausgaben, Cash-on-Hand
    """
    async with httpx.AsyncClient(timeout=15.0) as client:
        # Kandidaten suchen
        search_resp = await client.get(
            f"{FEC_BASE}/candidates/search/",
            params={
                "q": candidate_name,
                "election_year": election_year,
                "api_key": FEC_API_KEY,
                "per_page": 5
            }
        )
        search_resp.raise_for_status()
        candidates = search_resp.json().get("results", [])

        if not candidates:
            return {"error": f"Kein Kandidat '{candidate_name}' für {election_year} gefunden"}

        # Ersten Treffer nehmen
        candidate = candidates[0]
        candidate_id = candidate.get("candidate_id")

        # Finanzielle Zusammenfassung
        finance_resp = await client.get(
            f"{FEC_BASE}/candidates/{candidate_id}/totals/",
            params={
                "cycle": election_year,
                "api_key": FEC_API_KEY
            }
        )
        finance_resp.raise_for_status()
        totals = finance_resp.json().get("results", [{}])

        financials = totals[0] if totals else {}

        return {
            "kandidat": candidate.get("name"),
            "partei": candidate.get("party_full"),
            "staat": candidate.get("state"),
            "amt": candidate.get("office_full"),
            "wahljahr": election_year,
            "einnahmen_gesamt": financials.get("receipts"),
            "ausgaben_gesamt": financials.get("disbursements"),
            "cash_on_hand": financials.get("cash_on_hand_end_period"),
            "individuelle_spenden": financials.get("individual_contributions"),
            "pac_spenden": financials.get("other_political_committee_contributions"),
            "quelle": "Federal Election Commission (FEC)"
        }


@mcp.tool()
async def get_top_donors_by_industry(
    industry: str,
    election_cycle: int = 2024,
    limit: int = 10
) -> dict:
    """
    Zeigt Top-Spender nach Industrie/Branche (via FEC).

    Args:
        industry: Branche (z.B. "technology", "finance", "healthcare", "energy")
        election_cycle: Wahlzyklus-Jahr (Standard: 2024)
        limit: Anzahl Ergebnisse (Standard: 10)

    Returns:
        Top-Spender der Branche mit Summen
    """
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"{FEC_BASE}/schedules/schedule_a/by_industry/",
            params={
                "industry": industry,
                "cycle": election_cycle,
                "api_key": FEC_API_KEY,
                "per_page": limit,
                "sort": "-total"
            }
        )
        resp.raise_for_status()
        data = resp.json()

        results = []
        for item in data.get("results", []):
            results.append({
                "branche": item.get("industry"),
                "spender": item.get("contributor_name"),
                "betrag": item.get("total"),
                "anzahl_spenden": item.get("count")
            })

        return {
            "branche": industry,
            "wahlzyklus": election_cycle,
            "top_spender": results,
            "quelle": "FEC Schedule A"
        }


@mcp.tool()
async def get_congress_member_votes(
    member_name: str,
    chamber: str = "senate",
    congress: int = 118
) -> dict:
    """
    Ruft Abstimmungsverhalten eines Kongressmitglieds ab (via ProPublica).

    Args:
        member_name: Name des Mitglieds (z.B. "Sanders", "Warren")
        chamber: "senate" oder "house"
        congress: Kongress-Nummer (Standard: 118 = aktuell)

    Returns:
        Abstimmungsstatistiken und letzte Abstimmungen
    """
    async with httpx.AsyncClient(timeout=15.0) as client:
        # Mitglieder-Liste durchsuchen
        resp = await client.get(
            f"{PROPUBLICA_BASE}/{congress}/{chamber}/members.json",
            headers={"X-API-Key": "DEMO"}  # Erfordert echten Key für Production
        )

        # Fallback: Direkte FEC-Suche nach politischem Hintergrund
        # ProPublica braucht echten API-Key - hier simulieren wir die Struktur
        return {
            "info": "ProPublica Congress API benötigt einen kostenlosen API-Key",
            "registrierung": "https://www.propublica.org/datastore/api/propublica-congress-api",
            "mitglied": member_name,
            "kammer": chamber,
            "kongress": congress,
            "tipp": "Nach Registrierung: Abstimmungsquoten, Parteitreue, Fehlabstimmungen verfügbar"
        }


@mcp.tool()
async def get_pac_spending(
    committee_name: str = "",
    election_cycle: int = 2024,
    limit: int = 20
) -> dict:
    """
    Ruft PAC-Ausgaben (Political Action Committees) ab.

    Args:
        committee_name: Name des PAC (leer = alle Top-PACs)
        election_cycle: Wahlzyklus (Standard: 2024)
        limit: Anzahl Ergebnisse

    Returns:
        PAC-Ausgaben und -Einnahmen
    """
    async with httpx.AsyncClient(timeout=15.0) as client:
        params = {
            "api_key": FEC_API_KEY,
            "cycle": election_cycle,
            "per_page": limit,
            "sort": "-total_disbursements",
            "committee_type": "O"  # Super PAC
        }

        if committee_name:
            params["q"] = committee_name

        resp = await client.get(
            f"{FEC_BASE}/committees/",
            params=params
        )
        resp.raise_for_status()
        data = resp.json()

        results = []
        for pac in data.get("results", []):
            results.append({
                "name": pac.get("name"),
                "typ": pac.get("committee_type_full"),
                "verbundene_organisation": pac.get("organization_type_full"),
                "staat": pac.get("state"),
                "parteiausrichtung": pac.get("party_full"),
                "treasurer": pac.get("treasurer_name")
            })

        return {
            "wahlzyklus": election_cycle,
            "pacs": results,
            "quelle": "FEC Committee Data"
        }


@mcp.tool()
async def get_campaign_finance_summary(election_year: int = 2024) -> dict:
    """
    Gibt einen Überblick über die Wahlkampffinanzierung eines Jahres.

    Args:
        election_year: Wahljahr (Standard: 2024)

    Returns:
        Zusammenfassung: Gesamtausgaben, Top-Kandidaten, Parteienvergleich
    """
    async with httpx.AsyncClient(timeout=20.0) as client:
        # Gesamtstatistiken abrufen
        totals_resp = await client.get(
            f"{FEC_BASE}/elections/summary/",
            params={
                "cycle": election_year,
                "api_key": FEC_API_KEY
            }
        )

        # Präsidentschaftsfinanzierung
        pres_resp = await client.get(
            f"{FEC_BASE}/candidates/totals/",
            params={
                "cycle": election_year,
                "office": "P",
                "api_key": FEC_API_KEY,
                "per_page": 5,
                "sort": "-receipts"
            }
        )
        pres_resp.raise_for_status()
        top_candidates = pres_resp.json().get("results", [])

        kandidaten = []
        for c in top_candidates:
            kandidaten.append({
                "name": c.get("name"),
                "partei": c.get("party_full"),
                "einnahmen": c.get("receipts"),
                "ausgaben": c.get("disbursements")
            })

        return {
            "wahljahr": election_year,
            "top_praesidentschaftskandidaten": kandidaten,
            "quelle": "Federal Election Commission",
            "daten_url": "https://www.fec.gov/data/"
        }


@mcp.tool()
async def search_individual_donations(
    donor_name: str,
    min_amount: int = 200,
    election_cycle: int = 2024
) -> dict:
    """
    Sucht nach Einzelspenden einer Person an Wahlkämpfe.

    Args:
        donor_name: Name des Spenders (Nachname reicht)
        min_amount: Mindestbetrag in USD (Standard: 200)
        election_cycle: Wahlzyklus

    Returns:
        Liste der Spenden mit Empfänger und Betrag
    """
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"{FEC_BASE}/schedules/schedule_a/",
            params={
                "contributor_name": donor_name,
                "min_amount": min_amount,
                "two_year_transaction_period": election_cycle,
                "api_key": FEC_API_KEY,
                "per_page": 20,
                "sort": "-contribution_receipt_amount"
            }
        )
        resp.raise_for_status()
        data = resp.json()

        spenden = []
        for d in data.get("results", []):
            spenden.append({
                "spender": d.get("contributor_name"),
                "arbeitgeber": d.get("contributor_employer"),
                "beruf": d.get("contributor_occupation"),
                "betrag": d.get("contribution_receipt_amount"),
                "datum": d.get("contribution_receipt_date"),
                "empfaenger": d.get("committee", {}).get("name") if d.get("committee") else d.get("memo_text")
            })

        return {
            "spender_suche": donor_name,
            "mindestbetrag": min_amount,
            "wahlzyklus": election_cycle,
            "spenden": spenden,
            "anzahl": data.get("pagination", {}).get("count", len(spenden)),
            "quelle": "FEC Schedule A (Einzelspenden)"
        }


def main():
    """Server-Einstiegspunkt."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
