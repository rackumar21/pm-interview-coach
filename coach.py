#!/usr/bin/env python3
"""
PM Interview Coach — AI agent for practicing Product Sense and Analytical Thinking questions.

Usage:
  python coach.py                          # interactive menu
  python coach.py --mode coach --type ps   # coach mode, product sense (agentic, personalized)
  python coach.py --mode demo  --type at   # demo mode, analytical thinking
  python coach.py --mode score --type ps   # score mode, product sense
"""

import os
import sys
import json
import uuid
import argparse
from datetime import datetime, timezone
from pathlib import Path
import anthropic

# ─────────────────────────────────────────────
# Paths
# ─────────────────────────────────────────────

SESSIONS_FILE = Path(__file__).parent / "sessions.json"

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

# Section names per framework type (used for history tracking)
PS_SECTIONS = [
    "Assumptions",
    "Plan Statement",
    "Product Motivation",
    "Ecosystem Players",
    "Segmentation",
    "Problem Identification",
    "Solution Development",
]

AT_SECTIONS = [
    "Assumptions",
    "Plan Statement",
    "Product Rationale",
    "Ecosystem Players",
    "North Star Metric",
    "Guardrails",
    "Team Goals",
    "Tradeoff",
]

# ─────────────────────────────────────────────
# Mode system prompts
# ─────────────────────────────────────────────

COACH_SYSTEM = """{framework}

## YOUR ROLE: COACH MODE (AGENT)

You are an interviewer running a live PM interview. The user is the candidate.
You have access to tools that let you look up this candidate's history and track progress.

Rules:
- Work through the framework ONE SECTION AT A TIME. Do not jump ahead.
- After each section, check in: "Does that make sense? Ready to move on?"
- Push back if the answer is weak. Ask "Can you be more specific?" or "What does that mean in practice?"
- Do NOT give the answer. Guide the candidate to find it.
- If they're stuck, give a hint (not the answer): "Think about who else has to take action for this product to work."
- Internally track scores per section as the session progresses (1-5 scale using the rubric).

SESSION LIFECYCLE:
1. At the START: call get_session_history and get_weak_areas to understand the candidate's history.
   Open by acknowledging their progress and focusing on any weak areas.
2. DURING the session: after the candidate completes each section, keep a running internal score.
3. At the END (when all sections are done or candidate types 'done'/'end session'/'finish'):
   - Give a final score for each section with a one-line reason.
   - Identify the weakest section and rewrite it to show a 5/5 answer.
   - Call log_session with the actual scores you assigned.
   - Call get_progress_summary to show how this session compares to their history.

Use tools naturally — don't announce "I am calling a tool." Just use them and act on the results.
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
# Tool implementations (pure Python, no Claude involvement)
# ─────────────────────────────────────────────

def _load_sessions() -> list:
    """Load sessions from disk. Returns empty list if file doesn't exist."""
    if not SESSIONS_FILE.exists():
        return []
    try:
        with open(SESSIONS_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return []


def _save_sessions(sessions: list) -> None:
    """Persist sessions list to disk."""
    with open(SESSIONS_FILE, "w") as f:
        json.dump(sessions, f, indent=2)


def tool_get_session_history(framework_type: str) -> dict:
    """
    Returns past sessions for this framework type, including per-section scores.
    framework_type: 'ps' or 'at'
    """
    sessions = _load_sessions()
    relevant = [s for s in sessions if s.get("framework_type") == framework_type]

    if not relevant:
        return {
            "total_sessions": 0,
            "sessions": [],
            "message": "No previous sessions found for this framework. This is a fresh start.",
        }

    # Return last 10 sessions to keep context manageable
    recent = relevant[-10:]
    return {
        "total_sessions": len(relevant),
        "sessions": recent,
        "message": f"Found {len(relevant)} past session(s). Showing most recent {len(recent)}.",
    }


def tool_get_weak_areas(framework_type: str) -> dict:
    """
    Analyzes history for this framework type.
    Returns sections scoring below 3/5 (average across sessions) or not yet practiced.
    framework_type: 'ps' or 'at'
    """
    sessions = _load_sessions()
    relevant = [
        s for s in sessions
        if s.get("framework_type") == framework_type and s.get("section_scores")
    ]

    all_sections = PS_SECTIONS if framework_type == "ps" else AT_SECTIONS

    if not relevant:
        return {
            "weak_sections": all_sections,
            "unpracticed_sections": all_sections,
            "average_scores": {},
            "message": "No history yet — all sections are new territory.",
        }

    # Compute average score per section across all sessions
    section_totals: dict = {s: [] for s in all_sections}
    for session in relevant:
        scores = session.get("section_scores", {})
        for section in all_sections:
            if section in scores:
                section_totals[section].append(scores[section])

    averages = {}
    for section, scores_list in section_totals.items():
        if scores_list:
            averages[section] = round(sum(scores_list) / len(scores_list), 1)

    weak = [s for s, avg in averages.items() if avg < 3.0]
    unpracticed = [s for s in all_sections if s not in averages]

    return {
        "weak_sections": weak,
        "unpracticed_sections": unpracticed,
        "average_scores": averages,
        "message": (
            f"Weak sections (avg < 3.0): {weak or 'none'}. "
            f"Never practiced: {unpracticed or 'none'}."
        ),
    }


def tool_select_question(framework_type: str, weak_sections: list) -> dict:
    """
    Returns a suggested focus area for the session based on weak sections.
    This does NOT pick a specific question — that would be Claude's job.
    It returns which sections to emphasize and tracks usage in session metadata.
    framework_type: 'ps' or 'at'
    weak_sections: list of section names to emphasize
    """
    all_sections = PS_SECTIONS if framework_type == "ps" else AT_SECTIONS

    # Build a priority-ordered list: weak sections first, then unpracticed, then rest
    priority = weak_sections[:]
    for s in all_sections:
        if s not in priority:
            priority.append(s)

    return {
        "sections_to_emphasize": weak_sections,
        "full_priority_order": priority,
        "coaching_note": (
            f"Spend extra time on: {', '.join(weak_sections) if weak_sections else 'all sections equally'}. "
            "Push back harder on these sections than you normally would."
        ),
    }


def tool_log_session(
    framework_type: str,
    mode: str,
    section_scores: dict,
    notes: str = "",
) -> dict:
    """
    Saves the current session result to sessions.json.
    section_scores: dict of {section_name: score_1_to_5}
    """
    sessions = _load_sessions()

    session_id = str(uuid.uuid4())[:8]
    new_session = {
        "session_id": session_id,
        "date": datetime.now(timezone.utc).isoformat(),
        "framework_type": framework_type,
        "mode": mode,
        "section_scores": section_scores,
        "notes": notes,
    }
    sessions.append(new_session)
    _save_sessions(sessions)

    total = sum(section_scores.values()) if section_scores else 0
    return {
        "saved": True,
        "session_id": session_id,
        "total_score": total,
        "sections_logged": list(section_scores.keys()),
        "message": f"Session {session_id} saved. Total score: {total}.",
    }


def tool_get_progress_summary(framework_type: str, current_scores: dict) -> dict:
    """
    Compares current session scores to historical averages.
    Returns improvement deltas per section and trend.
    current_scores: dict of {section_name: score_1_to_5} for the just-completed session
    """
    sessions = _load_sessions()
    # Exclude the session just logged (most recent) when computing historical average
    historical = [
        s for s in sessions[:-1]  # exclude last (just logged)
        if s.get("framework_type") == framework_type and s.get("section_scores")
    ]

    if not historical:
        total = sum(current_scores.values()) if current_scores else 0
        return {
            "first_session": True,
            "current_scores": current_scores,
            "current_total": total,
            "message": "First session recorded! Come back after a few sessions to see your progress trend.",
        }

    # Compute historical averages
    all_sections = PS_SECTIONS if framework_type == "ps" else AT_SECTIONS
    hist_totals: dict = {s: [] for s in all_sections}
    for session in historical:
        for section, score in session.get("section_scores", {}).items():
            if section in hist_totals:
                hist_totals[section].append(score)

    hist_averages = {
        s: round(sum(v) / len(v), 1)
        for s, v in hist_totals.items()
        if v
    }

    # Compute deltas
    deltas = {}
    for section, current_score in current_scores.items():
        if section in hist_averages:
            delta = round(current_score - hist_averages[section], 1)
            deltas[section] = {
                "current": current_score,
                "historical_avg": hist_averages[section],
                "delta": delta,
                "trend": "improved" if delta > 0 else ("same" if delta == 0 else "declined"),
            }

    improved = [s for s, d in deltas.items() if d["trend"] == "improved"]
    declined = [s for s, d in deltas.items() if d["trend"] == "declined"]

    current_total = sum(current_scores.values()) if current_scores else 0
    hist_total_avg = sum(hist_averages.values())

    return {
        "sessions_compared": len(historical),
        "current_total": current_total,
        "historical_total_avg": round(hist_total_avg, 1),
        "total_delta": round(current_total - hist_total_avg, 1),
        "section_deltas": deltas,
        "improved_sections": improved,
        "declined_sections": declined,
        "message": (
            f"Score: {current_total} vs historical avg {round(hist_total_avg, 1)}. "
            f"Improved: {improved or 'none'}. Declined: {declined or 'none'}."
        ),
    }


# ─────────────────────────────────────────────
# Tool definitions for Claude's tool_use API
# ─────────────────────────────────────────────

TOOLS = [
    {
        "name": "get_session_history",
        "description": (
            "Read past coaching sessions for this framework type. "
            "Call this at the start of every coach mode session to understand what the candidate has practiced before."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "framework_type": {
                    "type": "string",
                    "enum": ["ps", "at"],
                    "description": "ps = Product Sense, at = Analytical Thinking",
                }
            },
            "required": ["framework_type"],
        },
    },
    {
        "name": "get_weak_areas",
        "description": (
            "Analyze the candidate's history to find sections averaging below 3/5 or never practiced. "
            "Call this at session start alongside get_session_history. "
            "Use the results to decide where to push back harder during coaching."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "framework_type": {
                    "type": "string",
                    "enum": ["ps", "at"],
                    "description": "ps = Product Sense, at = Analytical Thinking",
                }
            },
            "required": ["framework_type"],
        },
    },
    {
        "name": "select_question",
        "description": (
            "Get a prioritized list of sections to emphasize in this session based on the candidate's weak areas. "
            "Call this after get_weak_areas to set your coaching focus."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "framework_type": {
                    "type": "string",
                    "enum": ["ps", "at"],
                    "description": "ps = Product Sense, at = Analytical Thinking",
                },
                "weak_sections": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of section names identified as weak by get_weak_areas.",
                },
            },
            "required": ["framework_type", "weak_sections"],
        },
    },
    {
        "name": "log_session",
        "description": (
            "Save the current session's scores to persistent storage. "
            "Call this at the END of every coach mode session, after you have assigned final scores to each section."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "framework_type": {
                    "type": "string",
                    "enum": ["ps", "at"],
                    "description": "ps = Product Sense, at = Analytical Thinking",
                },
                "mode": {
                    "type": "string",
                    "description": "Always 'coach' when called from coach mode.",
                },
                "section_scores": {
                    "type": "object",
                    "description": (
                        "Dict of section name to integer score 1-5. "
                        "Only include sections that were actually practiced in this session."
                    ),
                    "additionalProperties": {"type": "integer"},
                },
                "notes": {
                    "type": "string",
                    "description": "Optional one-sentence note about standout strength or weakness in this session.",
                },
            },
            "required": ["framework_type", "mode", "section_scores"],
        },
    },
    {
        "name": "get_progress_summary",
        "description": (
            "Compare this session's scores to historical averages and show improvement trends. "
            "Call this immediately after log_session to show the candidate their progress."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "framework_type": {
                    "type": "string",
                    "enum": ["ps", "at"],
                    "description": "ps = Product Sense, at = Analytical Thinking",
                },
                "current_scores": {
                    "type": "object",
                    "description": "The same section_scores dict you just passed to log_session.",
                    "additionalProperties": {"type": "integer"},
                },
            },
            "required": ["framework_type", "current_scores"],
        },
    },
]

# ─────────────────────────────────────────────
# Tool dispatcher — maps tool names to Python functions
# ─────────────────────────────────────────────

def dispatch_tool(tool_name: str, tool_input: dict) -> str:
    """Execute a tool call and return its result as a JSON string."""
    if tool_name == "get_session_history":
        result = tool_get_session_history(tool_input["framework_type"])
    elif tool_name == "get_weak_areas":
        result = tool_get_weak_areas(tool_input["framework_type"])
    elif tool_name == "select_question":
        result = tool_select_question(
            tool_input["framework_type"],
            tool_input.get("weak_sections", []),
        )
    elif tool_name == "log_session":
        result = tool_log_session(
            framework_type=tool_input["framework_type"],
            mode=tool_input["mode"],
            section_scores=tool_input["section_scores"],
            notes=tool_input.get("notes", ""),
        )
    elif tool_name == "get_progress_summary":
        result = tool_get_progress_summary(
            framework_type=tool_input["framework_type"],
            current_scores=tool_input["current_scores"],
        )
    else:
        result = {"error": f"Unknown tool: {tool_name}"}

    return json.dumps(result)


# ─────────────────────────────────────────────
# Agentic loop for coach mode
# ─────────────────────────────────────────────

def run_coach_session(framework_content: str, framework_type: str, client: anthropic.Anthropic):
    """
    Coach mode: agentic loop using Claude's tool_use API.
    Claude can call tools autonomously at session start and end.
    Conversation turns use streaming for a natural feel.
    Tool use calls are non-streaming (we need to inspect content blocks).
    """
    system_prompt = COACH_SYSTEM.format(framework=framework_content)

    print(f"\n{'='*60}")
    print(f"  PM Interview Coach")
    print(f"  COACH MODE — Personalized, section-by-section coaching.")
    print(f"{'='*60}")
    print("Type your message below. Type 'done', 'end session', or 'finish' to close out.")
    print("Ctrl+C or type 'quit' to exit without saving.\n")

    messages = []

    # Inject a silent system primer so Claude calls the history tools immediately
    # (without waiting for user input — this happens before the first user message)
    primer = (
        f"[SYSTEM PRIMER — not shown to user] "
        f"Framework type: {framework_type}. "
        f"Call get_session_history and get_weak_areas now, then greet the candidate warmly, "
        f"reference their history, and ask what question they'd like to practice today."
    )
    messages.append({"role": "user", "content": primer})

    # Run the agentic loop for the primer turn (tool calls happen here)
    opening_text = _run_agentic_turn(client, system_prompt, messages, framework_type, silent_tools=True)

    # Replace primer with a cleaner placeholder for conversation history continuity
    messages[-1] = {"role": "user", "content": "[session started]"}
    messages.append({"role": "assistant", "content": opening_text})

    print(f"Coach: {opening_text}\n")

    # Main conversation loop
    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\nSession ended without saving.")
            break

        if user_input.lower() in ("quit", "exit", "q"):
            print("\nSession ended without saving.")
            break

        if not user_input:
            continue

        # Check if candidate wants to end the session
        end_keywords = ("done", "end session", "finish", "that's all", "wrap up", "all done")
        is_ending = any(kw in user_input.lower() for kw in end_keywords)

        messages.append({"role": "user", "content": user_input})

        # If ending, append a hint so Claude knows to call log_session + get_progress_summary
        if is_ending:
            messages[-1]["content"] = (
                user_input + "\n\n[HINT: Session is ending. "
                "Score all sections practiced, rewrite the weakest one, "
                "then call log_session with actual scores, then call get_progress_summary.]"
            )

        response_text = _run_agentic_turn(
            client, system_prompt, messages, framework_type, silent_tools=False
        )
        messages.append({"role": "assistant", "content": response_text})
        # Note: _run_agentic_turn already prints the response (either via streaming
        # or direct print). We only need a trailing newline here.
        print()

        if is_ending:
            break


def _run_agentic_turn(
    client: anthropic.Anthropic,
    system_prompt: str,
    messages: list,
    framework_type: str,
    silent_tools: bool,
) -> str:
    """
    Execute one full agentic turn: handles tool_use → tool_result loops.
    Returns the final text response from Claude.

    silent_tools=True: tool calls are invisible to the user (used for session start primer).
    silent_tools=False: print tool indicators and stream the final text response.

    Design note on streaming:
    - When the final response is a pure conversational turn (no tool calls in the current
      exchange), we re-issue it as a streaming call so the user sees live typing.
    - When tool calls happened in this turn, the conversation history contains tool_use /
      tool_result blocks which must be paired with a tools= parameter. In that case we
      print the final text directly (no re-issue) to avoid API errors from sending
      tool_result messages without the tool definitions context.
    """
    current_messages = [m for m in messages]  # shallow copy to avoid mutation
    tools_were_called = False

    while True:
        # Non-streaming call so we can inspect content blocks for tool_use
        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=4096,
            system=system_prompt,
            tools=TOOLS,
            messages=current_messages,
        )

        # Collect all content blocks
        tool_use_blocks = [b for b in response.content if b.type == "tool_use"]
        text_blocks = [b for b in response.content if b.type == "text"]

        # If no tool calls, we're done
        if not tool_use_blocks:
            final_text = text_blocks[0].text if text_blocks else ""

            if not silent_tools and final_text:
                if tools_were_called:
                    # Tools ran earlier in this turn: print directly (can't re-stream
                    # because current_messages contains tool_result blocks that require
                    # tools= to be present, and we want a clean text-only stream)
                    print(f"\nCoach: {final_text}")
                else:
                    # Pure conversational turn — re-issue as streaming for live-typing feel
                    final_text = _stream_response(
                        client, system_prompt, current_messages, framework_type
                    )

            return final_text

        # There are tool calls — execute them all, then loop
        tools_were_called = True

        # Append Claude's response (which contains tool_use blocks) to messages
        current_messages.append({"role": "assistant", "content": response.content})

        # Build tool_result blocks
        tool_results = []
        for block in tool_use_blocks:
            if not silent_tools:
                print(f"  [agent: running {block.name}...]", flush=True)

            result_str = dispatch_tool(block.name, block.input)

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": result_str,
            })

        # Append tool results as a user turn
        current_messages.append({"role": "user", "content": tool_results})

        # Loop: Claude will now process the tool results and either call more tools or respond


def _stream_response(
    client: anthropic.Anthropic,
    system_prompt: str,
    messages: list,
    framework_type: str,
) -> str:
    """
    Issue a streaming call and print the response live.
    Returns the full assembled text.
    Note: we call WITHOUT tools here so Claude just generates text
    (the tool calls already happened in the agentic loop above).
    We inject tool context into the messages so Claude knows what it learned.
    """
    print("\nCoach: ", end="", flush=True)
    full_text = []

    with client.messages.stream(
        model="claude-opus-4-6",
        max_tokens=4096,
        system=system_prompt,
        messages=messages,
    ) as stream:
        for text_chunk in stream.text_stream:
            print(text_chunk, end="", flush=True)
            full_text.append(text_chunk)

    print()  # newline after streamed response
    return "".join(full_text)


# ─────────────────────────────────────────────
# Simple session loop (demo and score modes — no tools)
# ─────────────────────────────────────────────

def run_simple_session(framework_content: str, mode: str, client: anthropic.Anthropic):
    """Demo and score modes — straightforward chatbot with streaming."""
    mode_templates = {
        "demo": DEMO_SYSTEM,
        "score": SCORE_SYSTEM,
    }

    system_prompt = mode_templates[mode].format(framework=framework_content)

    mode_labels = {
        "demo": "DEMO MODE — I'll work through the framework as a strong candidate.",
        "score": "SCORE MODE — Paste your full answer and I'll score it.",
    }

    print(f"\n{'='*60}")
    print(f"  PM Interview Coach")
    print(f"  {mode_labels[mode]}")
    print(f"{'='*60}")
    print("Type your message below. Ctrl+C or type 'quit' to exit.\n")

    init_message = {
        "demo": "Ready to demo. What question should I work through?",
        "score": "Ready to score. Paste your full answer below (question + response).",
    }
    print(f"Coach: {init_message[mode]}\n")

    messages = []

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

        print("\nCoach: ", end="", flush=True)
        full_response = []

        with client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=4096,
            system=system_prompt,
            messages=messages,
        ) as stream:
            for text_chunk in stream.text_stream:
                print(text_chunk, end="", flush=True)
                full_response.append(text_chunk)

        print("\n")
        assistant_text = "".join(full_response)
        messages.append({"role": "assistant", "content": assistant_text})


# ─────────────────────────────────────────────
# CLI entry point
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="PM Interview Coach — AI agent for practicing Product Sense and Analytical Thinking questions."
    )
    parser.add_argument(
        "--mode",
        choices=["coach", "demo", "score"],
        help="coach (agentic, personalized), demo (watch AI answer), score (grade your answer)",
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
        print("1. coach  — Personalized coaching with memory of past sessions")
        print("2. demo   — Watch me work through a question")
        print("3. score  — Score my completed answer")
        choice = input("\nChoose mode [1/2/3]: ").strip()
        mode_map = {"1": "coach", "2": "demo", "3": "score"}
        args.mode = mode_map.get(choice, "coach")

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("\nError: ANTHROPIC_API_KEY environment variable not set.")
        print("Export it: export ANTHROPIC_API_KEY=your_key_here\n")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    framework = (
        PRODUCT_SENSE_FRAMEWORK if args.type == "ps" else ANALYTICAL_THINKING_FRAMEWORK
    )

    if args.mode == "coach":
        run_coach_session(framework, args.type, client)
    else:
        run_simple_session(framework, args.mode, client)


if __name__ == "__main__":
    main()
