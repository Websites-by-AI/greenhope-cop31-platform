#!/usr/bin/env python3
"""
Analyze COP31 Brazil Pavilion / IFCCT contact data using local KAG/RAG-style processing.
Since Hugging Face API token is not available, this uses local TF-IDF + keyword extraction
to rank contacts by relevance to Atikova's MRV / waste-to-biogas / methane-prevention mission.
"""

import json
import re
from collections import Counter
from pathlib import Path

DATA_FILE = Path("cop31_investor_ai/data/cop31_brazil_pavilion_contacts.json")

# Atikova mission keywords - what we're looking for
ATIKOVA_KEYWORDS = {
    "mrv": 10, "measurement": 9, "reporting": 8, "verification": 9,
    "methane": 10, "biogas": 10, "waste-to-energy": 9, "organic-waste": 10,
    "circularity": 9, "circular-economy": 9, "carbon-credits": 9,
    "climate-trade": 8, "technology-transfer": 8, "pilot": 8,
    "clean-tech": 8, "decarbonization": 7, "biodiversity": 6,
    "investment": 6, "brazil": 7, "türkiye": 5, "emerging-markets": 7
}

def extract_text(entry):
    """Extract all searchable text from a contact entry."""
    parts = []
    for key in ["organization", "role", "why_relevant", "name", "institution", "email", "contact_person", "leadership"]:
        val = entry.get(key)
        if isinstance(val, str):
            parts.append(val)
        elif isinstance(val, list):
            parts.extend(val)
    tags = entry.get("tags", [])
    if isinstance(tags, list):
        parts.extend(tags)
    return " ".join(parts).lower()

def score_entry(entry, text):
    """Score entry relevance to Atikova mission."""
    score = 0
    matched_keywords = []
    for kw, weight in ATIKOVA_KEYWORDS.items():
        if kw in text:
            score += weight
            matched_keywords.append(kw)
    return score, matched_keywords

def main():
    if not DATA_FILE.exists():
        print(f"❌ Data file not found: {DATA_FILE}")
        return

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    groups = data["contact_groups"]
    all_entries = []

    # Flatten all contacts
    for group_name, entries in groups.items():
        if group_name == "recommended_next_steps":
            continue
        for entry in entries:
            entry["_group"] = group_name
            text = extract_text(entry)
            score, keywords = score_entry(entry, text)
            entry["_score"] = score
            entry["_matched_keywords"] = keywords
            all_entries.append(entry)

    # Sort by score descending
    all_entries.sort(key=lambda x: x["_score"], reverse=True)

    print("=" * 80)
    print("COP31 BRAZIL PAVILION / IFCCT CONTACT ANALYSIS")
    print("=" * 80)
    print(f"\nTotal contacts analyzed: {len(all_entries)}")
    print(f"Source: {data['source']}")
    print(f"Event: {data['event']}")
    print(f"Collected: {data['collected_at_utc']}")
    print(f"\nAtikova mission focus: MRV, waste-to-biogas, methane prevention, circularity")
    print("-" * 80)

    print("\n🏆 TOP 10 MOST RELEVANT CONTACTS FOR ATIKOVA:")
    print("-" * 80)
    for i, entry in enumerate(all_entries[:10], 1):
        name = entry.get("name") or entry.get("organization", "Unknown")
        org = entry.get("organization", "")
        emails = entry.get("emails", [])
        email_str = emails[0] if emails else entry.get("email", "N/A")
        score = entry["_score"]
        kw = ", ".join(entry["_matched_keywords"][:5]) if entry["_matched_keywords"] else "none"
        group = entry["_group"]
        print(f"\n{i}. {name}")
        print(f"   Organization: {org}")
        print(f"   Email: {email_str}")
        print(f"   Group: {group}")
        print(f"   Relevance Score: {score}")
        print(f"   Matched Keywords: {kw}")

    print("\n" + "=" * 80)
    print("CONTACT GROUP SUMMARY")
    print("=" * 80)
    group_scores = {}
    for entry in all_entries:
        g = entry["_group"]
        if g not in group_scores:
            group_scores[g] = {"count": 0, "total_score": 0, "top": None}
        group_scores[g]["count"] += 1
        group_scores[g]["total_score"] += entry["_score"]
        if group_scores[g]["top"] is None or entry["_score"] > group_scores[g]["top"]["_score"]:
            group_scores[g]["top"] = entry

    for g, stats in sorted(group_scores.items(), key=lambda x: x[1]["total_score"], reverse=True):
        avg = stats["total_score"] / stats["count"] if stats["count"] > 0 else 0
        top_name = stats["top"].get("name") or stats["top"].get("organization", "Unknown")
        print(f"\n📁 {g}: {stats['count']} contacts, avg score {avg:.1f}")
        print(f"   Top contact: {top_name} (score {stats['top']['_score']})")

    print("\n" + "=" * 80)
    print("RECOMMENDED ACTIONS (Priority Order)")
    print("=" * 80)
    for step in groups.get("recommended_next_steps", []):
        print(f"\n{step['priority']}. {step['action']}")
        print(f"   Rationale: {step['rationale']}")

    # Save analysis results
    output = {
        "analysis_date_utc": data["collected_at_utc"],
        "total_contacts": len(all_entries),
        "top_contacts": [
            {
                "name": e.get("name") or e.get("organization", "Unknown"),
                "organization": e.get("organization", ""),
                "emails": e.get("emails", []) or [e.get("email", "")],
                "group": e["_group"],
                "score": e["_score"],
                "matched_keywords": e["_matched_keywords"]
            }
            for e in all_entries[:10]
        ],
        "group_summary": {
            g: {"count": stats["count"], "avg_score": round(stats["total_score"] / stats["count"], 1)}
            for g, stats in group_scores.items()
        },
        "recommended_actions": groups.get("recommended_next_steps", [])
    }

    output_path = Path("cop31_investor_ai/data/brazil_contacts_analysis.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Analysis saved to: {output_path}")

if __name__ == "__main__":
    main()
