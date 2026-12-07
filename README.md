# Prompt Triage — Reliable AI Helpdesk Classifier

A small hackathon project that uses a language model for a real user task: **triaging messy helpdesk messages** into structured, actionable JSON.

Built for the HackIndia Prompt Engineering skill task.

## What it does
- Takes a real user message (hostel/college helpdesk style).
- Uses a **tested prompt** with clear context, limits, and a JSON schema.
- Returns structured output: `category`, `urgency`, `summary`, `next_action`, `needs_human`.
- Handles edge cases (missing info, unsafe/unclear requests) with safe fallbacks.
- Includes a **demo flow** and **8 real-style prompt test cases**.

## Demo flow
1. User enters a helpdesk message.
2. App builds a prompt from `prompts/triage_prompt.txt` (stable rules + task + user input).
3. Model returns JSON.
4. App validates required fields/allowed values before showing result.
5. If output is invalid or input is unclear, app returns a safe fallback asking for more info.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Offline demo (no API key needed)
```bash
python triage.py --demo
```

### Real LLM mode (OpenAI-compatible)
```bash
export OPENAI_API_KEY="your_key"
export OPENAI_MODEL="gpt-4o-mini"   # optional
python triage.py "Water leakage near room 204, please send help"
```

### Run prompt test cases
```bash
python triage.py --test
```

## Project structure
```text
.
├── README.md
├── triage.py                # CLI app + validation + demo/test runner
├── prompts/
│   └── triage_prompt.txt    # prompt with rules, schema, examples
├── tests/
│   └── prompt_cases.json    # 8 real-style test cases (normal/edge/unsafe)
├── requirements.txt
└── sample_output.txt        # saved demo/test output proof
```

## Prompt design (what was tested)
- **Clear task:** classify one helpdesk message.
- **Context/rules:** only use info in message; no guessing; ask for missing info.
- **Structured output:** strict JSON schema with allowed values.
- **Edge cases:** messy input, missing room number, non-English mix, out-of-scope/unsafe request.
- **Validation:** code checks JSON keys and allowed enum values before accepting output.

## Test cases
See `tests/prompt_cases.json` (8 cases: normal, edge, unsafe).  
Saved run proof is in `sample_output.txt`.

## Known limits
- Offline mode uses rule-based mock outputs for demo; real quality depends on the chosen LLM.
- Not connected to a real ticketing system.
- Should not be used for emergency response decisions without human review.
