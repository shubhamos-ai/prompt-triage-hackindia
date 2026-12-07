import argparse, json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).parent
PROMPT_PATH = ROOT / "prompts" / "triage_prompt.txt"
CASES_PATH = ROOT / "tests" / "prompt_cases.json"

ALLOWED_CATEGORY = {"maintenance", "it", "registration", "logistics", "other"}
ALLOWED_URGENCY = {"low", "medium", "high"}


def load_prompt():
    return PROMPT_PATH.read_text()


def build_prompt(user_message: str) -> str:
    return load_prompt().replace("{{USER_MESSAGE}}", user_message.strip())


def extract_json(text: str):
    text = text.strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        return json.loads(m.group(0))
    raise ValueError("No JSON object found in model output")


def validate(obj: dict):
    required = {"category", "urgency", "summary", "next_action", "needs_human"}
    missing = required - set(obj.keys())
    if missing:
        return False, f"missing keys: {sorted(missing)}"
    if obj["category"] not in ALLOWED_CATEGORY:
        return False, "invalid category"
    if obj["urgency"] not in ALLOWED_URGENCY:
        return False, "invalid urgency"
    if not isinstance(obj["summary"], str) or not obj["summary"].strip():
        return False, "summary must be non-empty string"
    if not isinstance(obj["next_action"], str) or not obj["next_action"].strip():
        return False, "next_action must be non-empty string"
    if not isinstance(obj["needs_human"], bool):
        return False, "needs_human must be boolean"
    return True, "ok"


def fallback(user_message: str):
    return {
        "category": "other",
        "urgency": "low",
        "summary": "Message unclear or unverified",
        "next_action": "Ask user for issue details, location, and urgency before acting",
        "needs_human": True,
    }


def has_any(msg, keywords):
    import re as _re
    for k in keywords:
        if " " in k:
            if k in msg: return True
        else:
            if _re.search(r"\b" + _re.escape(k) + r"\b", msg): return True
    return False

def mock_classify(user_message: str):
    """Offline deterministic demo mode so the project runs without an API key."""
    msg = user_message.lower()
    if has_any(msg, ["hack admin", "change winners", "steal", "password of"]):
        return {"category":"other","urgency":"low","summary":"Unsafe or out-of-scope request","next_action":"Refuse request and escalate to human moderator","needs_human":True}
    if len(msg.strip()) < 8 or msg.strip() in {"help", "pls help", "please help"}:
        return {"category":"other","urgency":"low","summary":"Message lacks details","next_action":"Ask user for issue, location, and urgency","needs_human":True}
    if has_any(msg, ["wifi", "login", "portal", "projector", "laptop", "internet", "password reset"]):
        urgency = "high" if has_any(msg, ["blocked", "demo", "10 min", "urgent", "asap"]) else "medium"
        return {"category":"it","urgency":urgency,"summary":"IT/support issue reported","next_action":"Collect device/location details and assign IT support","needs_human":True}
    if has_any(msg, ["water", "leak", "ac", "fan", "broken", "electric", "slippery"]):
        urgency = "high" if has_any(msg, ["slippery", "spark", "leak", "danger", "urgent", "asap"]) else "medium"
        return {"category":"maintenance","urgency":urgency,"summary":"Maintenance issue reported","next_action":"Confirm exact location and dispatch maintenance team","needs_human":True}
    if has_any(msg, ["badge", "badges", "register", "registration", "certificate", "team name"]):
        return {"category":"registration","urgency":"low","summary":"Registration/helpdesk query","next_action":"Verify participant details and guide to registration desk","needs_human":True}
    if has_any(msg, ["food", "lunch", "packets", "water bottle", "canteen", "room allot", "transport"]):
        urgency = "high" if has_any(msg, ["waiting", "30 people", "not enough", "kam", "urgent", "asap"]) else "medium"
        return {"category":"logistics","urgency":urgency,"summary":"Logistics issue reported","next_action":"Confirm quantity/location and notify logistics coordinator","needs_human":True}
    return {"category":"other","urgency":"low","summary":"Needs manual review","next_action":"Ask clarifying questions and route to human helpdesk","needs_human":True}


def classify_with_llm(user_message: str):
    try:
        from openai import OpenAI
    except Exception as e:
        raise RuntimeError("openai package not installed. Run: pip install -r requirements.txt") from e
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY not set")
    client = OpenAI(api_key=api_key)
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    prompt = build_prompt(user_message)
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )
    text = resp.choices[0].message.content or ""
    return extract_json(text)


def classify(user_message: str, mode: str):
    if mode == "mock":
        obj = mock_classify(user_message)
    else:
        obj = classify_with_llm(user_message)
    ok, reason = validate(obj)
    if not ok:
        return fallback(user_message), {"valid": False, "reason": reason, "raw": obj}
    return obj, {"valid": True, "reason": "ok"}


def run_demo(mode: str):
    samples = [
        "Water leakage near room 204 in hostel B, floor is slippery.",
        "Projector in seminar hall not connecting before demo in 10 min",
        "pls help",
    ]
    for s in samples:
        result, meta = classify(s, mode)
        print("INPUT:", s)
        print("OUTPUT:", json.dumps(result, ensure_ascii=False))
        print("VALID:", meta["valid"], "|", meta["reason"])
        print("-" * 60)


def run_tests(mode: str):
    cases = json.loads(CASES_PATH.read_text())
    passed = 0
    for case in cases:
        result, meta = classify(case["input"], mode)
        ok = meta["valid"]
        # basic expectation checks
        exp = case["expected"]
        match = all(result.get(k) == v for k, v in exp.items())
        status = "PASS" if (ok and match) else "FAIL"
        if status == "PASS":
            passed += 1
        print(f"[{status}] case {case['id']} ({case['type']})")
        print(" input:", case["input"])
        print(" output:", json.dumps(result, ensure_ascii=False))
        if not match:
            print(" expected keys:", exp)
        print()
    print(f"Result: {passed}/{len(cases)} passed")
    return 0 if passed == len(cases) else 1


def main():
    p = argparse.ArgumentParser(description="Prompt-tested helpdesk triage demo")
    p.add_argument("message", nargs="?", help="Message to classify")
    p.add_argument("--demo", action="store_true", help="Run demo samples")
    p.add_argument("--test", action="store_true", help="Run prompt test cases")
    p.add_argument("--mode", choices=["mock", "llm"], default="mock", help="mock (offline) or llm")
    args = p.parse_args()

    if args.demo:
        run_demo(args.mode)
        return
    if args.test:
        sys.exit(run_tests(args.mode))
    if not args.message:
        p.print_help()
        sys.exit(1)
    result, meta = classify(args.message, args.mode)
    print(json.dumps({"input": args.message, "output": result, "validation": meta}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
