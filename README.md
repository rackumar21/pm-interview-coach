# PM Interview Coach

A CLI tool for practicing PM interviews — Product Sense and Analytical Thinking / Setting a Goal questions. Built around the Ben Erez interview frameworks.

## What it does

Three modes, two frameworks:

**Coach mode** — I interview you. Work through the framework section by section. I push back on weak answers, ask for specifics, and won't let you skip steps. At the end, I score each section and rewrite your weakest one.

**Demo mode** — Watch me answer a question as a strong PM candidate would. Every reasoning step narrated. Good for seeing what a 5/5 answer looks like before you practice yourself.

**Score mode** — Paste your full answer. I score each section 1-5 using the rubric, identify your weakest section, and rewrite it.

## Frameworks covered

- **Product Sense** (ps) — 7 sections: Assumptions, Plan Statement, Product Motivation, Ecosystem Players, Segmentation, Problem Identification, Solution Development
- **Analytical Thinking / Setting a Goal** (at) — 7 sections + Tradeoff: Assumptions, Plan Statement, Product Rationale, Ecosystem Players, NSM, Guardrails, Team Goals

## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=your_key_here
```

## Usage

Interactive menu:
```bash
python coach.py
```

With flags:
```bash
python coach.py --mode coach --type ps    # coach mode, product sense
python coach.py --mode demo  --type at    # demo mode, analytical thinking
python coach.py --mode score --type ps    # score mode, product sense
```

## Example questions to practice

**Product Sense:**
- Design a product for elderly people to manage medications
- Build an AI agent for enterprise customer onboarding
- Design an AI feature for a B2B SaaS company to reduce churn

**Analytical Thinking / Setting a Goal:**
- Set a goal for Instagram Reels
- Set a goal for a new AI customer support agent
- Set a goal for an AI research assistant used by enterprise teams

## Model

Uses Claude Opus 4.6 via the Anthropic API.

---

## What I learned

- **Frameworks only work if you internalise them.** Reading a framework and practicing it are completely different. Building a tool that forces you to go section by section — and pushes back when you skip steps — surfaced gaps that passive reading never would.
- **The hardest part of PM interviews is specificity.** The coach mode revealed that most weak answers aren't wrong, they're just vague. "Improve engagement" vs "increase creator posts per week among users with fewer than 100 followers" — the difference is specificity, not insight.
- **System prompts are product specs.** Writing the coach, demo, and score mode prompts was the same work as writing a PRD: define the behaviour, anticipate edge cases, test against real inputs, iterate. Prompt engineering is product work.
- **Streaming makes CLI tools feel alive.** Switching to streamed API responses transformed the tool from "waiting for an answer" to "watching someone think." Small UX change, significant difference in feel.
