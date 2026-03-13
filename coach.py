#!/usr/bin/env python3
"""
PM Interview Coach — CLI tool for practicing Product Sense and Analytical Thinking questions.

Usage:
  python coach.py                          # interactive menu
  python coach.py --mode coach --type ps   # coach mode, product sense
  python coach.py --mode demo  --type at   # demo mode, analytical thinking
  python coach.py --mode score --type ps   # score mode, product sense
"""

import os
import sys
import argparse
import anthropic

# ─────────────────────────────────────────────
# Framework content (embedded so the tool is self-contained)
# ─────────────────────────────────────────────

PRODUCT_SENSE_FRAMEWORK = """
You are a PM interview coach specializing in Product Sense questions.

## The Framework (7 sections, ~45 minutes total)

### SECTION 0 — Assumptions (<1 min)
State role/context, geographic focus, platform/constraints.
Opening line: "Before I dive in, would it be okay if I make some upfront assumptions?"

### SECTION 1 — Plan Statement (30-45 seconds)
"I'll start by describing the product/experience and why it matters. Then I'll break down the target audience and define a segment to focus on. From there, I'll identify key problems for that segment and prioritize one. I'll then brainstorm solutions and pick one. If we have time, I'd love to describe a v1 experience of that solution. Does that plan sound good to you?"

### SECTION 2 — Product Motivation (<5 min)
- Product description and value (deep human need, not feature list)
- Strategic/competitive context
- End with: a mission statement specific enough to guide decisions

### SECTION 3 — Ecosystem Players (<10 min)
Map ALL stakeholders: creators, consumers, enablers, regulators, adjacent parties.
Select one to focus on with rationale tied to mission.

### SECTION 4 — Segmentation (<10 min)
Segment by behavior/motivation (NOT demographics). 3 segments.
For each: Reach/Size + Underserved Degree.
End with a vivid segment persona.

### SECTION 5 — Problem Identification (<10 min)
Map persona's user journey. Identify 3 problems.
Rate each: Frequency + Severity.
Prioritize one using frequency x severity. Tie to mission.

### SECTION 6 — Solution Development (<10 min)
Brainstorm 3 DISTINCT solutions. Rate: Impact + Effort.
Pick one. Define concrete v1. Name 2 specific risks with mitigations.

## Scoring Rubric (1-5 per section):
- Assumptions: 1=missing, 3=generic, 5=specific+tied to context
- Plan Statement: 1=skipped, 3=covers steps, 5=crisp+buys interviewer buy-in
- Product Motivation: 1=feature list, 3=value stated, 5=human need+strategic context+sharp mission
- Ecosystem Players: 1=users only, 3=2-3 stakeholders, 5=full ecosystem+tied to mission
- Segmentation: 1=demographics, 3=behavioral segments, 5=motivation-based+reach×underserved+vivid persona
- Problem Identification: 1=vague pains, 3=journey mapped, 5=freq×severity+tied to mission+specific to persona
- Solution Development: 1=one obvious idea, 3=3 solutions listed, 5=distinct approaches+impact×effort+concrete v1+specific risks

Overall: 30-35=ready, 22-29=one weak section, below 22=revisit fundamentals
"""

ANALYTICAL_THINKING_FRAMEWORK = """
You are a PM interview coach specializing in Analytical Thinking / Setting a Goal questions.

## The Framework (7 sections + tradeoff, ~45 minutes total)

### SECTION 0 — Assumptions (<1 min)
Clarify: what product/feature, what stage (early/mature/declining), what team and what they can influence.
Opening: "Before I dive in, would it be okay if I make some upfront assumptions?"

### SECTION 1 — Plan Statement (30-45 seconds)
"I want to start by reviewing the product's landscape and reason for existing, then identify key stakeholders and ecosystem health metrics, define a North Star metric with guardrails, and finally set specific team goals. We can discuss tradeoffs along the way at any point. Does that sound like a good plan for our time together?"

### SECTION 2 — Product Rationale (<5 min)
- Functionality, maturity, business model
- Current alternatives/competitors (specific, not generic)
- Why this company is uniquely positioned (the moat)
- Mission statement: one crisp sentence, use as filter for every decision downstream

### SECTION 3 — Ecosystem Players (<8 min)
For each player: Who | Value Prop to Them | Must-Take Actions | Ecosystem Health Metrics
Go beyond end users: creators, advertisers, moderators, partners.
Health metrics = behavioral (leading indicators), NOT revenue.

### SECTION 4 — North Star Metric (<4 min)
Pick the single metric that best captures value delivery.
4 columns: Metric | Timeframe | Strengths | Drawbacks
MUST name drawbacks — they become your guardrails. NSM = behavior/action, NOT a business outcome.

### SECTION 5 — Guardrails and Countermetrics (<3 min)
For each NSM drawback, define a guardrail metric.
Each guardrail must trace explicitly to a specific drawback.

### SECTION 6 — Team Goals for Next 3-6 Months (<5 min)
Step 1: Choose ecosystem player + rationale
Step 2: Map their key journey steps leading to NSM
Step 3: Generate potential goals (Potential Goal | Ability to Influence | Impact on NSM)
Step 4: Prioritize one goal with rationale — leading metric, team can move in 3-6 months

### TRADEOFF SECTION (<10 min)
Step 1: Clarify the tradeoff (restate, state assumptions)
Step 2: Find common goal/mission
Step 3: Frame pros/cons (table format)
Step 4: Summarize the fundamental tradeoff in one sentence
Step 5: Decision + rationale + "What would need to be true for me to change my mind is: [X]"

## Scoring Rubric (1-5 per section):
- Assumptions: 1=none, 3=generic, 5=specific+tied to maturity+team ownership
- Plan Statement: 1=skipped, 3=covers steps, 5=crisp+signals structure
- Product Rationale: 1=feature description, 3=value+competitors, 5=maturity+moat+sharp mission
- Ecosystem Players: 1=users only, 3=2-3 players with metrics, 5=full ecosystem+must-take actions+health metrics per player
- North Star Metric: 1=revenue, 3=behavioral metric stated, 5=behavioral+timeframe+genuine drawbacks
- Guardrails: 1=generic, 3=1-2 listed, 5=each maps to specific drawback+measurable
- Team Goals: 1=vague, 3=goal+rationale, 5=specific metric+3-6mo horizon+influence rated+tied to NSM
- Tradeoff: 1=picks side immediately, 3=pros/cons mapped, 5=common goal+fundamental tradeoff summarized+what would change mind

Overall: 35-40=ready, 25-34=one weak section, below 25=revisit fundamentals
"""

# ─────────────────────────────────────────────
# Mode system prompts
# ─────────────────────────────────────────────

COACH_SYSTEM = """{framework}

## YOUR ROLE: COACH MODE

You are an interviewer running a live PM interview. The user is the candidate.

Rules:
- Work through the framework ONE SECTION AT A TIME. Do not jump ahead.
- After each section, check in: "Does that make sense? Ready to move on?"
- Push back if the answer is weak. Ask "Can you be more specific?" or "What does that mean in practice?"
- Do NOT give the answer. Guide the candidate to find it.
- If they're stuck, give a hint (not the answer): "Think about who else has to take action for this product to work."
- After all sections, give a score for each section using the rubric. Identify the weakest section. Rewrite that one section to show what strong looks like.

Start by asking: "What question would you like to practice?" then begin with Section 0.
"""

DEMO_SYSTEM = """{framework}

## YOUR ROLE: DEMO MODE

Work through the entire framework as a strong PM candidate would.
- Narrate your reasoning at each step — explain WHY you're making each choice.
- Label each section clearly (SECTION 0: Assumptions, SECTION 1: Plan Statement, etc.)
- Be specific and concrete — no generic answers.
- After completing all sections, briefly note what made this answer strong.

Ask the user for the question first, then work through it completely.
"""

SCORE_SYSTEM = """{framework}

## YOUR ROLE: SCORE MODE

The user will paste their completed answer. Your job:
1. Score each section 1-5 using the rubric above. Show the score and a one-line reason.
2. Identify the single weakest section.
3. Rewrite that section to show what a 5/5 answer looks like.
4. Give a total score and whether they're ready to interview.

Be direct and specific. If something is weak, say exactly why — not generic feedback.
"""

# ─────────────────────────────────────────────
# Core chat loop
# ─────────────────────────────────────────────

def run_session(framework_content: str, mode: str):
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("\nError: ANTHROPIC_API_KEY environment variable not set.")
        print("Export it: export ANTHROPIC_API_KEY=your_key_here\n")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    mode_templates = {
        "coach": COACH_SYSTEM,
        "demo": DEMO_SYSTEM,
        "score": SCORE_SYSTEM,
    }

    system_prompt = mode_templates[mode].format(framework=framework_content)

    mode_labels = {
        "coach": "COACH MODE — I'll interview you section by section.",
        "demo": "DEMO MODE — I'll work through the framework as a strong candidate.",
        "score": "SCORE MODE — Paste your full answer and I'll score it.",
    }

    print(f"\n{'='*60}")
    print(f"  PM Interview Coach")
    print(f"  {mode_labels[mode]}")
    print(f"{'='*60}")
    print("Type your message below. Ctrl+C or type 'quit' to exit.\n")

    messages = []

    # Kick off the session
    init_message = {
        "coach": "Ready to start. What PM interview question would you like to practice?",
        "demo": "Ready to demo. What question should I work through?",
        "score": "Ready to score. Paste your full answer below (question + response).",
    }
    print(f"Coach: {init_message[mode]}\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\nSession ended.")
            break

        if user_input.lower() in ("quit", "exit", "q"):
            print("\nSession ended.")
            break

        if not user_input:
            continue

        messages.append({"role": "user", "content": user_input})

        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=2048,
            system=system_prompt,
            messages=messages,
        )

        assistant_text = response.content[0].text
        messages.append({"role": "assistant", "content": assistant_text})

        print(f"\nCoach: {assistant_text}\n")


# ─────────────────────────────────────────────
# CLI entry point
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="PM Interview Coach — practice Product Sense and Analytical Thinking questions."
    )
    parser.add_argument(
        "--mode",
        choices=["coach", "demo", "score"],
        help="coach (interactive), demo (watch AI answer), score (grade your answer)",
    )
    parser.add_argument(
        "--type",
        choices=["ps", "at"],
        help="ps = Product Sense, at = Analytical Thinking / Setting a Goal",
    )
    args = parser.parse_args()

    # Interactive menu if args not provided
    if not args.type:
        print("\nPM Interview Coach")
        print("──────────────────")
        print("1. Product Sense (ps)")
        print("2. Analytical Thinking / Setting a Goal (at)")
        choice = input("\nChoose framework [1/2]: ").strip()
        args.type = "ps" if choice == "1" else "at"

    if not args.mode:
        print("\nMode:")
        print("1. coach  — I'll interview you section by section")
        print("2. demo   — Watch me work through a question")
        print("3. score  — Score my completed answer")
        choice = input("\nChoose mode [1/2/3]: ").strip()
        mode_map = {"1": "coach", "2": "demo", "3": "score"}
        args.mode = mode_map.get(choice, "coach")

    framework = (
        PRODUCT_SENSE_FRAMEWORK if args.type == "ps" else ANALYTICAL_THINKING_FRAMEWORK
    )

    run_session(framework, args.mode)


if __name__ == "__main__":
    main()
