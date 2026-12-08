# Pairing and Mentoring to Transfer Reasoning

An experienced engineer can fix a bug in a few minutes, yet if they merely send a patch to a teammate, the recipient still may not know how to spot a similar bug next time. When a new problem appears, they have to ask that same person again. By contrast, reading requirements together, forming hypotheses, gathering evidence, running experiments, and explaining choices helps learners grasp **the reasoning behind technical decisions**, not just memorize a snippet.

**Pair programming** and **mentoring** create opportunities to pass on tacit knowledge through real work. Their value does not lie in two people staring at one screen or the experienced engineer typing faster. Their value lies in making problem framing, selection criteria, verification methods, and engineering trade-offs explicit.

This lesson belongs to the **Collaboration and Responsibilities** chapter of **CODE_QUALITY_FUNDAMENTALS**. Aligned with the module’s goal—understanding the attributes that determine whether source code is **reliable, understandable, and changeable**—it covers how pairing and mentoring transfer reasoning, build independent problem-solving capability, share accountability, and reduce reliance on a few individuals.

## 1. Transferring Reasoning vs. Handing Out Answers

Suppose a newcomer hits a failing shipping-fee test. A mentor could immediately change `>` to `>=`, run the test, and wrap up the session. The bug is fixed, yet the learner may still miss:

- What does “from the threshold and above” mean in the spec?
- Why must the exact threshold value be tested specifically?
- How do we verify existing tests actually catch the bug?
- Should we also restructure fee calculation in this same change?
- What evidence proves the fix did not break other cases?

A productive mentoring session helps the learner **walk through those questions themselves**. The mentor offers hints when needed, yet the goal is helping the learner build their own approach.

| Handing Out Answers | Transferring Reasoning |
| --- | --- |
| “Change this operator to `>=`.” | “The spec says ‘from the threshold upward’; which input distinguishes the two operators?” |
| “Use a `HashSet`.” | “How large is the list, how many lookups happen, and is indexing overhead worth it?” |
| “Extract this method.” | “What distinct reasons to change exist in this method? Which part can be tested independently?” |
| “Your tests are incomplete.” | “Which faulty behavior would leave all current assertions green?” |
| “Don’t catch `Exception`.” | “If persistence fails, what state does the caller observe and what does the contract require?” |

You do not always have to ask questions instead of answering. During a severe production incident, direct instructions may be necessary to restore service. Afterward, take time to explain **why that approach was chosen and what evidence backed the decision**.

## 2. Tacit Knowledge Lives Inside the Work Process

Documentation can describe APIs, module structure, and coding conventions. Yet some forms of knowledge are hard to convey in prose alone:

- How to read a stack trace to find the root cause rather than patching the last frame.
- How to tell which test is a trustworthy oracle when legacy tests might be locking in a bug.
- How to recognize when an abstraction protects a real boundary vs. adding pointless indirection.
- How to weigh a targeted fix against a broader refactor.
- How to assess a change’s impact on consumers, databases, and operations.
- How to know when to consult a business owner or security specialist.
- How to say “we don’t have enough evidence yet” instead of guessing.

Pairing lets learners observe **intermediate steps**: what an experienced engineer reads first, which hypotheses they discard, where they check docs, when they run tests, and why they hold off on a solution.

### 2.1. Say Aloud What Normally Stays Silent

An experienced engineer may read code and immediately sense a risk, while a newcomer sees only the conclusion. Narrate the reasoning in sequence:

1. “The requirement says orders from 500,000 VND upward get free shipping.”
2. “Current code uses `>`, so an exact 500,000 order misses the free branch.”
3. “Let’s check whether current tests include the exact threshold.”
4. “Tests only cover 400,000 and 600,000, so both pass even with the wrong operator.”
5. “I’ll add the 500,000 case first and confirm it fails against current code.”
6. “Then I’ll fix the condition and rerun all three cases.”

This is **thinking aloud**. It shows the learner the path from requirements to evidence and decisions.

### 2.2. Share What You Do Not Know Yet

Mentors never need to pretend they know everything. Say openly:

> “I’m not sure yet whether this endpoint has tenant-checking middleware upstream. Before concluding this is an authorization bug, let’s trace the call path and check related integration tests.”

This models an essential habit: **never turn assumptions into facts**. It also shows newcomers that experienced engineers still investigate and verify.

## 3. What Is Pair Programming?

In pair programming, two people work together on one task on the same piece of code over a focused block of time. They can use one machine, screen sharing, or remote collaboration tools.

A common structure uses two roles:

- **Driver:** controls the keyboard, writes or edits code, and runs commands as discussed.
- **Navigator:** tracks the goal, watches the broader flow, asks questions, tests assumptions, and considers next steps.

Roles must **rotate**. The navigator is not waiting passively to catch typos; the driver is not merely typing dictated keystrokes.

~~~mermaid
flowchart TD
    A[Read requirement and align on goal] --> B[Driver takes a small step]
    B --> C[Navigator observes, questions, checks assumptions]
    C --> D[Inspect diff and test results together]
    D --> E{Session goal reached?}
    E -- No --> F[Rotate roles or choose next step]
    F --> B
    E -- Yes --> G[Record decisions and remaining work]
~~~

### 3.1. What Should the Driver Do?

The driver should:

- State what they intend to change before typing.
- Keep diffs small and readable.
- Run checks after meaningful steps.
- Ask whenever a suggestion or assumption is unclear.
- Avoid becoming a passive typist.
- Actively explain their own choices and test their own ideas.

### 3.2. What Should the Navigator Do?

The navigator should:

- Keep requirement context and session goals in sight.
- Watch for effects beyond the line currently being edited.
- Ask about boundary conditions, failures, and contracts.
- Prompt checking tests, logs, or docs where appropriate.
- Offer guidance proportionally without micromanaging every detail.
- Give the driver space to think and try things out.

A navigator should never dictate character-by-character commands. That turns pairing into one person coding and one person remote-controlling.

### 3.3. Rotating Roles

Switch roles after a short interval, after one test cycle, or at a natural checkpoint. No rigid timer fits every session. What matters is that both participants **execute and explain**, rather than leaving the less experienced person permanently stuck navigating.

If someone is new to the tools, start by having them drive straightforward steps like running tests, finding symbols, and reviewing diffs, then gradually expand into designing and implementing changes.

## 4. Choosing Pairing Tasks That Pay Off

Not every task needs two people working together. Pairing fits best when there is a clear learning or coordination objective.

| Task | Why Pairing Helps |
| --- | --- |
| Investigating hard-to-reproduce bugs | Two people form hypotheses and cross-check evidence together |
| Changing an unfamiliar module | Transfers tacit knowledge and lowers bus factor |
| Modifying security or money flows | Requires checking multiple assumptions and edge cases |
| Refactoring module boundaries | Jointly evaluates contracts and consumer impact |
| Adding tests to legacy code | Experienced engineer shares how to pick oracles and fixtures |
| Onboarding into a codebase | Newcomer sees how to navigate flows, docs, and owners |
| Prototyping a new technique | Two people test, weigh trade-offs, and document findings |

Pairing may be less suitable when:
- The work is mechanical, clearly specified, and offers little to discuss.
- One person needs uninterrupted solo focus to finish well-understood work.
- Both participants lack a shared goal or continuous time block.
- The task involves restricted data that collaboration tools cannot isolate properly.

When pairing is unnecessary, use code reviews, demos, concise notes, or focused Q&A sessions to share knowledge.

## 5. Preparing a Pairing Session

A good session starts before opening the IDE. Agree on:

- **Goal:** what must be understood, decided, or finished by session end?
- **Scope:** which files, modules, tests, or questions are in scope?
- **Roles:** who starts as driver, who navigates, and when to swap?
- **Duration:** e.g., 45–90 minutes, with breaks if needed.
- **Environment:** are branches, fixtures, permissions, and tools ready?
- **Stop condition:** which tests must run, which decisions must be logged, what can wait?

Example concrete goal:

> “In 60 minutes, let’s find why the fee test fails at the threshold, add a regression test, and align on fix scope. If we discover an API or schema change is needed, log it separately instead of expanding this session.”

This beats “let’s look at checkout” because both people know **what counts as a finished outcome**.

### 5.1. Just-Enough Preparation

Do not write a lengthy brief before every session. Share ahead of time:
- Link to the issue or requirement.
- Known failing tests or logs.
- Relevant code locations.
- What has already been tried and its results.
- Questions the learner wants answered.

If the learner already tried an approach, ask **how they reasoned through it** rather than making them redo it from scratch.

## 6. Structure for a 60-Minute Pairing Session

The timings below are suggestions adaptable to difficulty:

| Time | Activity | Expected Outcome |
| --- | --- | --- |
| 0–5 min | Align on goal and roles | Shared understanding of the problem |
| 5–15 min | Read requirements, code, and tests | Contracts and hypotheses identified |
| 15–35 min | Take one or a few small steps | Concrete change or evidence gathered |
| 35–45 min | Swap roles, inspect diff and checks | Both actively participate in reasoning |
| 45–55 min | Run tests, review remaining risks | Clear view of what is verified |
| 55–60 min | Summarize and record next steps | Learner can explain the approach |

Do not treat this schedule as a mandate to end every session with merged code. A great debugging session can end with **a disproven hypothesis, logs to collect, or a question for an owner**.

### 6.1. Knowing When to Stop

If a session starts expanding into unrelated problems, capture them and pick one path:
- Stay focused on the agreed goal.
- Explicitly renegotiate the goal and timebox.

Never let a mentoring session spiral into rewriting an entire module while the learner loses track of what is happening.

## 7. Mentoring Is a Gradual Shift Toward Autonomy

Mentoring can happen in one pairing session or span several weeks. The mentor helps the learner build skill, understand the system, and make independent decisions.

A helpful progression:

1. **Model:** mentor demonstrates the approach and thinks aloud through decisions.
2. **Co-execute:** learner and mentor analyze together and swap turns.
3. **Learner leads:** learner proposes the plan; mentor asks questions and gives feedback.
4. **Learner executes:** mentor reviews results and supports only where needed.
5. **Learner teaches:** learner explains to teammates or updates documentation.

~~~mermaid
flowchart LR
    A[Observe mentor] --> B[Execute together]
    B --> C[Learner leads]
    C --> D[Independent with review]
    D --> E[Teach others]
~~~

This is not a rigid ladder. Someone may be autonomous in Java unit tests while still needing support on database migrations or security. Support should match **task skill and risk**, not generic junior/senior labels.

### 7.1. Stepping Down Guidance Gradually

A mentor might start with direct prompts:
- “Open this test and run it by itself.”
- “Put a breakpoint before the comparison branch.”
- “Check the value equal to the exact threshold.”

Then shift to guiding questions:
- “Which test distinguishes the two operators?”
- “Without a debugger, which log would confirm the hypothesis?”
- “What evidence is enough to conclude?”

Finally let the learner propose the plan:
- “Where would you start?”
- “Which cases need tests?”
- “What outside this method could be affected?”

The goal is **reducing dependency over time**, not keeping the learner permanently reliant on mentor sign-off for every step.

## 8. Ask Guiding Questions Instead of Giving Immediate Answers

Good mentoring questions help learners spot missing information themselves.

| Purpose | Guiding Question |
| --- | --- |
| Clarify requirement | “Does ‘and above’ include the exact threshold?” |
| Spot assumptions | “Where does this block assume the data comes from?” |
| Trace flow | “Who calls this method and where is the result used next?” |
| Check edge cases | “What happens with the smallest, largest, or missing inputs?” |
| Pick tests | “Which test would fail if our assumption is wrong?” |
| Weigh design | “If this rule changes, what must be edited and why?” |
| Spot risks | “If this call times out after writing, what does the caller know?” |
| Verify | “What evidence shows this fix preserves the contract?” |
| Reflect | “Next time you hit a similar issue, where will you start?” |

### 8.1. Ask One Question at a Time and Give Space to Think

Firing ten questions in a row feels like an interrogation. Ask one question, listen to the answer, and let that guide the next step.

If the learner stays quiet, do not rush to judge capability. They may be thinking, lacking the exact term, or uncomfortable speaking while watched. Offer a small hint or invite them to jot down thoughts first.

### 8.2. Do Not Use Questions to Hide Hard Requirements

If a requirement is non-negotiable, state it plainly:
> “This API must enforce authorization server-side before returning data. Let’s find the right place in the current flow.”

Never play twenty questions to make a learner guess a standard the mentor already knows is mandatory.

## 9. Hands-On Example: Investigating an Exact-Threshold Fee Bug Together

Suppose the spec says: “Orders from 500,000 VND and above get free shipping; orders below the threshold pay 30,000 VND.”

Current code:

~~~java
final class ShippingPolicy {
    static long feeVnd(long subtotalVnd) {
        if (subtotalVnd > 500_000L) {
            return 0L;
        }
        return 30_000L;
    }
}
~~~

The learner says: “Maybe tests are missing.” The mentor does not fix it immediately. Both walk through these steps.

### 9.1. Clarify the Contract

Mentor asks:
- “Does ‘from 500,000 and above’ include 500,000?”
- “If subtotal is 499,999, what is the fee?”
- “What if subtotal is 500,001?”

The learner builds a table:

| Subtotal | Expected per Spec |
| ---: | ---: |
| 499,999 VND | 30,000 VND |
| 500,000 VND | 0 VND |
| 500,001 VND | 0 VND |

This turns prose into testable examples.

### 9.2. Find the Distinguishing Test

Mentor asks:
> “If we only test 400,000 and 600,000, both `>` and `>=` give the exact same output on both inputs. Which value makes the two expressions differ?”

The learner realizes **500,000** is needed, and writes:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    @Test
    void waivesFeeAtExactThreshold() {
        assertEquals(0L, ShippingPolicy.feeVnd(500_000L));
    }
}
~~~

The test fails on current code because the method returns 30,000.

### 9.3. Learner Proposes the Fix

~~~java
if (subtotalVnd >= 500_000L) {
    return 0L;
}
~~~

Together they add tests on both sides:

~~~java
@Test
void chargesBelowThreshold() {
    assertEquals(30_000L, ShippingPolicy.feeVnd(499_999L));
}

@Test
void waivesAboveThreshold() {
    assertEquals(0L, ShippingPolicy.feeVnd(500_001L));
}
~~~

### 9.4. End with Explanation, Not Just Green Tests

Mentor asks:
- “Why is testing the exact boundary more valuable than testing an arbitrary number?”
- “If the spec changed to ‘strictly above 500,000,’ which test would change?”
- “Can negative inputs occur, and how should the contract handle them?”
- “How will you explain this bug in the PR description?”

The learner should be able to articulate: **exact-boundary tests distinguish the two operator interpretations; expected values come from the spec; the fix updates only the operator while adjacent cases keep their behavior**.

That shows reasoning was transferred, not just syntax.

## 10. Teaching How to Read an Existing Codebase

When a newcomer enters a repository, do not start by reading files top to bottom. Model a systematic exploration path:

1. Start from a requirement or concrete user flow.
2. Locate the entry point: controller, consumer, scheduled job, or CLI.
3. Trace inputs and outputs.
4. Locate where business rules live.
5. Find I/O boundaries: database, HTTP, filesystem, queue.
6. Find the nearest tests and check which behavior they protect.
7. Read change history or architecture decisions when needed.
8. Sketch a brief flow and confirm it with a module owner.

Explain **why that path was chosen**. For example: “We start at the controller because the issue mentions an HTTP request; if the bug happened in a background job, we’d look for the scheduler entry point rather than assuming the controller is the only path.”

### 10.1. Teach How to Find Information, Not Just Send Links

You can send someone the exact path to a class, yet they still will not know how to find similar classes in another module.

Show them how to:
- Search symbols and callers.
- Search tests by business terms.
- Use Git history to uncover why code changed.
- Read DI config and build profiles.
- Locate contracts or schemas.
- Recognize generated code and framework magic.

Once learners know how to navigate, they can transfer the skill to any new region of the codebase.

## 11. Pairing During Debugging: Forming and Testing Hypotheses Together

Debugging easily turns into random trial and error without structured reasoning. A pairing session can track a simple table:

| Observation | Hypothesis | Evidence to Gather | Result |
| --- | --- | --- | --- |
| Test fails in full suite | Shared mutable state | Run solo and in parallel; look for static fields | Unconfirmed |
| API returns wrong tenant | ID from request is unvalidated | Trace caller, middleware, and integration tests | Confirmed / Refuted |
| Timeout under heavy CI load | Connection pool exhausted | Pool metrics, wait times, logs | Confirmed / Refuted |
| Wrong fee at exact threshold | Wrong comparison operator | Tests below, at, and above threshold | Confirmed / Refuted |

Mentors can model **disproving hypotheses**. A refuted hypothesis is still progress when you know why it failed and avoid repeating the same test.

### 11.1. Never Change Multiple Variables at Once

If you tweak timeouts, add retries, and resize a thread pool all at once and the test passes, nobody knows what worked. Isolate one experiment at a time, record the outcome, and keep reproduction deterministic.

### 11.2. Distinguish Product Bugs from Environment Issues

A test timing out on a slow CI runner might be infrastructure, or it might expose a real race condition. Ask:
- Does the timeout fall within SLA?
- Is the runner starved for resources?
- Does the test use fixed sleeps?
- Could production experience similar concurrency?
- Do logs show where the request is waiting?

Never teach newcomers the habit of “CI is red, just rerun until green.”

## 12. Pairing for Safe Refactoring

Refactoring often benefits from one person watching local structure while the other guards contracts, tests, and wider impact.

A session can split work like this:
- Driver extracts a method without changing the formula.
- Navigator checks operation order, exceptions, and boundary inputs.
- Both inspect the diff to verify zero unintended behavior change.
- Swap roles on the next step.
- Run tests and checkpoint commits before expanding scope.

Useful mentor prompts:
- “Does this step change structure or behavior?”
- “Which test would fail if we accidentally altered behavior?”
- “Does any caller invoke this via reflection or a public API?”
- “If we stopped at this commit, would the code remain in a valid state?”
- “Can this step be reverted cleanly on its own?”

### 12.1. Avoid Doing the Hard Parts for the Learner

If the mentor always handles the hard architectural moves while handing the learner variable renames, the learner never practices high-leverage judgment. Let the learner propose a design first, then challenge it using questions about contracts, dependencies, and risks.

For risky changes, the mentor can keep approval authority or request specialist review. **Empowering learning does not mean removing risk controls.**

## 13. Specific and Respectful Feedback

Mentoring feedback must be clear enough for learners to know what worked, what needs changing, and why.

A simple structure:

1. **Observation:** what happened or was written?
2. **Impact:** how does it affect quality or collaboration?
3. **Suggestion:** what is the next step or practice exercise?

Example:

> “You added tests for 499,999 and 500,001, so both sides of the threshold are covered. The exact 500,000 case is still missing, and it’s the only input that distinguishes `>` from `>=`. Please add that case and align expected output with the wording in the spec.”

This highlights **what was done well** and **the specific gap**, without labeling anyone “careless.”

### 13.1. Phrases That Undermine Learning and Better Alternatives

| Avoid | Use Instead |
| --- | --- |
| “This is too basic.” | “Let’s check the contract together and trace a small example.” |
| “You should already know this.” | “This is a common pattern; let me show how to recognize it in our codebase.” |
| “This is completely wrong.” | “Two existing tests miss the exact threshold; the rest matches the spec accurately.” |
| “Just do it my way.” | “Here’s why I’d choose this approach; do you see any other trade-offs?” |
| “Let me fix it faster.” | “Try proposing a fix first, and we’ll review risks together.” |

### 13.2. Private vs. Public Feedback

Technical comments on code belong in reviews where the whole team can learn. Feedback about personal progress, recurring struggles, or growth goals belongs in private one-on-one conversations.

Never use mentoring to embarrass someone publicly or turn a minor mistake into a sweeping judgment of capability.

## 14. Creating Space for Learners to Ask Questions

Newcomers often stay silent because they:
- Fear looking incompetent.
- Lack the vocabulary to frame what confuses them.
- Get interrupted or rushed by rapid answers.
- Feel watched by too many observers in a session.
- Fear slowing down delivery when session goals are vague.
- Received dismissive responses to past questions.

Mentors foster openness by:
- Stating explicitly that asking questions is part of the session.
- Leaving pauses for thinking.
- Asking “which part is unclear?” instead of “got it?”
- Normalizing checking docs and verifying facts.
- Breaking tasks down whenever context is lost.
- Logging open questions to investigate afterward.

### 14.1. Never Equate Silence with Agreement

After explaining a decision, invite the learner to **restate it in their own words**:
> “If we need to change the discount threshold next week, where would you look and which tests would need updates?”

This checks whether the learner can apply the mental model. Asking “makes sense?” usually gets a polite “yes” even when gaps remain.

## 15. Remote Pairing

Remote pair programming requires extra intentionality because non-verbal cues are harder to read.

### 15.1. Preparing Tools and Access

- Use IDE-sharing or screen-sharing tools approved by organizational policy.
- Verify read/write access to repositories and test environments.
- Never expose tokens, passwords, customer data, or secrets over screen share or chat.
- Use authorized test fixtures for sample data.
- Agree on who controls input, how to request a swap, and how to end screen sharing.
- Keep session notes in approved places without unnecessary sensitive data.

### 15.2. Narrate Actions and Context Explicitly

When driving remotely, narrate:
- Which file is opening and the goal of the step.
- Which command is about to run and why.
- What output just appeared.
- What will be checked next.

Navigators should speak up immediately when context drops:
> “I lost track when you jumped from the test to the implementation. Could we check the failing assertion again first?”

### 15.3. Share Control Deliberately

If one person always holds the keyboard, the other turns into a spectator. Rotate deliberately—even if it takes a few extra minutes for the newcomer to navigate shortcuts.

If tooling prevents shared editing, use **driver shares screen → navigator guides → swap control at checkpoints**, or review diffs and tests side by side.

## 16. Different Collaboration Formats

Not every session requires two people writing code simultaneously.

| Format | How It Works | Best When |
| --- | --- | --- |
| **Pair programming** | Two people share one task, rotating driver/navigator | Debugging, design, tricky code, onboarding |
| **Ping-pong pairing** | One writes a failing test, the other makes it pass minimally, then swap | Focused TDD with tight feedback |
| **Mob programming** | Small group solves one problem together with one driver at a time | Cross-functional decisions or siloed knowledge |
| **Mentoring session** | One person supports learning goals across sessions | Skill growth and building autonomy |
| **Design walkthrough** | Author walks through flows and trade-offs while team questions | Architecture or contract changes |
| **Shadowing** | Learner observes real work and notes questions | Early onboarding or operational tasks |
| **Reverse shadowing** | Learner executes while experienced engineer observes and supports | Assessing readiness before ownership transfer |

Pick the format to fit the goal. For an architectural choice, a design walkthrough beats hours of pairing. For practicing debugging, passive shadowing is not enough; the learner needs to drive.

## 17. Transferring Responsibility and Ownership

The goal of collaboration is not making every task depend on a mentor. Learners gradually assume responsibility matching skill and risk.

A progression path:

| Stage | Learner Responsibility | Support |
| --- | --- | --- |
| **Observe** | Follow flows, take notes, explain back | Mentor models and gives context |
| **Guided execution** | Write tests or make small edits | Mentor co-checks assumptions |
| **Lead small changes** | Propose approach, implement, open PR | Mentor reviews risk points |
| **Own component** | Monitor errors, docs, metrics, changes | Mentor advises on out-of-scope issues |
| **Teach others** | Mentor teammates and update docs | Mentor gives feedback, does not take over |

Never treat hours logged or number of pairing sessions as sole proof of readiness. Watch whether **the learner can explain decisions, gather evidence, spot risks, and recognize when to escalate**.

### 17.1. Autonomy Comes with Clear Boundaries

A learner may edit unit tests independently while production permissions or database migrations still require owner review. That is not distrust; it is risk-proportional control.

Explain clearly:
- Who owns which decisions?
- Which changes require approval?
- When must a system owner be paged?
- Which channel handles incident escalation?
- What can the learner decide autonomously within assigned scope?

Clear boundaries keep newcomers from guessing their authority, avoiding both reckless high-risk edits and total paralysis.

## 18. Capturing Knowledge After Pairing Sessions

A productive session should not vanish into two people’s memories. Record **reusable takeaways**, not a full transcript.

Useful items to note:

- Problem or flow explored.
- Key hypotheses and confirming/refuting evidence.
- Technical decisions and trade-offs.
- Useful tests or diagnostic commands.
- Locations of docs, owners, and dependencies.
- Open questions.
- Next steps and assigned owners.

Example:

~~~markdown
### Pairing note — Investigating shipping fee calculation

Goal:
- Verify behavior at the free-shipping threshold.

Observations:
- Spec: orders from 500,000 VND upward get free shipping.
- Code used `>` operator.
- Old tests checked only 499,999 and 500,001.

Conclusion:
- Missing exact-threshold test; new test failed on old code.
- Fix uses `>=`; boundary cases now pass.

Reasoning to retain:
- Translate spec wording into an input/expected table.
- Pick a value that distinguishes competing expressions.
- Run failing test first, then apply minimal fix.

Next steps:
- Check callers of the fee policy and update docs if needed.
~~~

Notes are illustrative examples. Never put tokens, personal data, or sensitive logs in shared documents.

### 18.1. When Is an ADR or Longer Document Needed?

If a session uncovers an architectural decision affecting multiple modules, log an ADR or official doc under project process. A pairing note should act as a **short entry point**, not a substitute for canonical decision records.

## 19. Avoiding Pairing and Mentoring Anti-Patterns

| Anti-Pattern | Impact | Adjustment |
| --- | --- | --- |
| **Mentor hogs keyboard** | Learner gets zero hands-on practice | Swap roles and let learner implement |
| **Driver types blindly on command** | Misses intent and trade-offs | Ask driver to explain next step |
| **Navigator micromanages lines** | Kills autonomy and flow of thought | Focus on goals, contracts, and risks |
| **Session has no goal** | Drifts aimlessly, hard to tell when done | Lock a verifiable outcome |
| **Fixing every spotted issue immediately** | Scope explodes | File out-of-scope issues separately |
| **Explaining with undefined jargon** | Learner hesitates to ask, loses context | Use concrete examples and define terms |
| **Delegating only trivial tasks** | Learner misses critical reasoning | Increase difficulty gradually with support |
| **Mentor always gives the answer** | Creates dependency on one person | Use questions and fade support |
| **Never swapping roles** | One works, one watches | Swap at checkpoints |
| **Never writing decisions down** | Knowledge vanishes when session ends | Capture brief summary and link docs |
| **Using pairing for performance grading** | Creates anxiety, suppresses experimentation | Separate learning from evaluation |
| **Quarantining all hard work** | Learner never grows | Slice tasks safely with risk controls |
| **Pairing on everything** | High coordination overhead, cuts solo focus | Pick tasks with clear collaboration payoff |

### 19.1. Do Not Turn Mentoring Into an Interrogation

Repeatedly snapping “why?” in an accusatory tone pushes learners to guess whatever answer pleases the mentor rather than thinking critically. Clarify intent: questions examine reasoning, not the person.

### 19.2. Never Equate Typing Speed with Skill

A newcomer may type slowly while learning IDE shortcuts yet possess sharp reasoning. Someone typing fast may churn out code that violates contracts. Judge by **decision quality, evidence, and autonomy**, not lines per minute.

## 20. Handling Disagreements During Pairing

Two engineers may disagree on abstractions, tests, naming, or bugfixes. Treat it as a chance to clarify criteria.

A constructive approach:

1. Each person frames the issue in terms of contracts or evidence.
2. State assumptions and unknowns.
3. Compare options by correctness, testability, change cost, and risk.
4. Run a small experiment to distinguish options if feasible.
5. If an external owner holds decision authority, write down the question and ask them.
6. Record the decision and rationale so the debate does not repeat later.

Example:
- Person A wants an interface to decouple the database.
- Person B wants to keep the concrete class since only one implementation exists.

Instead of arguing “SOLID vs. YAGNI,” ask:
- Does business logic currently depend on JDBC?
- Do tests require a live database to check calculations?
- Would an interface create a narrow, stable I/O boundary?
- Can the goal be achieved with a smaller change?

Base the conclusion on **the problem to solve**, not seniority or job titles.

## 21. Evaluating Mentoring Effectiveness Without Vanity KPIs

Never measure mentoring success solely by pairing hours, PR counts, or number of questions asked.

More meaningful signals:

| Signal | How to Observe |
| --- | --- |
| **Explains decisions independently** | Learner articulates contracts, assumptions, and trade-offs |
| **Finds evidence independently** | Knows how to locate callers, tests, logs, configs, and docs |
| **Chooses appropriate tests** | Derives expected values from specs and checks boundaries |
| **Spots risks** | Asks about data, permissions, side effects, and rollback |
| **Handles scoped tasks solo** | Completes and reviews changes safely within scope |
| **Knows when to ask** | Escalates promptly instead of guessing or stalling too long |
| **Shares knowledge onward** | Updates notes or helps teammates |
| **Lower single-person dependency** | Multiple people can maintain the module and handle routine cases |

### 21.1. Never Use Metrics to Penalize Learners

Many questions often signal active engagement, not weakness. Frequency of mentor help also depends on task difficulty and documentation quality.

Use mentoring feedback to **improve support and knowledge organization**, never to rank individuals.

### 21.2. Invite Two-Way Feedback

Learners can share:
- Which parts were clear?
- Where did the mentor move too fast?
- Which steps do they want to try solo next?
- Which topics need docs before the next session?

Mentors should also share:
- What the learner already handled well independently?
- Which assumptions still need verification?
- What level of autonomy fits the next task?

## 22. Illustrative Four-Week Mentoring Plan

The plan below is an example for a newcomer joining an existing Java module. Adapt to actual experience, workload, and schedule.

| Week | Focus | Activities | Signs of Progress |
| --- | --- | --- | --- |
| **1. Understand flow** | Entry points, structure, tests | Shadow a small bug, trace data flow | Explains callers, domain logic, and I/O |
| **2. Verify** | Tests, debugging, contracts | Pair to add regression tests | Selects inputs/expected and reproduces bugs |
| **3. Change** | Small-step refactors | Learner drives, mentor navigates | Edits safely within scope and explains risks |
| **4. Autonomy** | PRs and handoffs | Learner leads small change, mentor reviews | Drives independently, logs decisions, knows escalation |

Do not force everyone through the same pace. If week 1 reveals testing gaps, extend that phase. If the learner grasps flows quickly, raise autonomy sooner.

## 23. Pairing Session Plan Template

~~~markdown
### Pairing session — <topic>

Participants:
- Initial driver:
- Initial navigator:
- Module owner if needed:

Goal:
- What should be understood or verified by session end?

Context:
- Issue / PR / module:
- Requirement or contract:
- Tried so far and outcomes:

Approach:
- Roles and swap timing:
- Tests/logs/docs to inspect:
- Risks to watch:

Outcomes:
- Confirmed:
- Hypotheses refuted:
- Decisions and rationale:
- Tests or changes made:

Open questions:
- Questions for owner:
- Evidence still needed:

Next steps:
- Owner:
- Target date:
- Stop condition:
~~~

This template keeps sessions focused and captures knowledge. For a brief session on a simple question, three lines—problem, conclusion, next step—are plenty.

## 24. Applied Scenarios

### Scenario A — Newcomer Waits for Line-by-Line Instructions

A new teammate opens a PR yet waits to edit anything until the mentor names the exact file, method, and line to change.

**Question:** What should the mentor do in the next session?

**Hint:** Read requirements together, ask the learner how to locate entry points and related tests, and let them propose the first step. Offer graduated hints while letting the learner drive and explain choices.

### Scenario B — Mentor Fixes Too Fast

A test fails on a threshold bug. The mentor immediately fixes the operator and merges. The learner still does not understand why old tests missed it.

**Question:** What learning piece was skipped?

**Hint:** Build an input/expected table together, find the input distinguishing `>` from `>=`, run the failing test before fixing, and explain the oracle. Success is not just green code—it is the learner knowing how to design boundary tests.

### Scenario C — Disagreement Over an Interface

One engineer wants a `PaymentGateway` interface; the other argues there is only one provider so no interface is needed.

**Question:** Which questions move toward a decision?

**Hint:** Examine I/O boundaries, use-case contracts, testability, confirmed provider changes, and indirection cost. Having one implementation neither automatically proves an interface is redundant nor automatically proves it is required.

### Scenario D — Remote Pairing Where One Person Always Controls

Across three sessions, the mentor shares their screen and writes all the code. The learner mostly listens and says “yes.”

**Question:** How should the structure change?

**Hint:** Hand driving over to the learner on an appropriate step, align on the goal, and ask them to narrate before typing. Swap at checkpoints; spend a few minutes getting comfortable with tools if needed.

### Scenario E — Debugging Without Hypotheses

Two engineers repeatedly tweak timeouts, sleeps, retries, and thread pool sizes until a test passes once.

**Question:** Which step should the mentor bring them back to?

**Hint:** Stop random edits, record observations, form hypotheses, and design a discriminating test. Preserve logs and outcomes per trial; never treat one lucky pass as a fix.

### Scenario F — Learner Afraid to Ask Questions

A teammate misunderstands DI scoping yet avoids asking because someone previously called it “basic.” They misconfigure a singleton scope and introduce a race condition.

**Question:** What needs to change in mentoring and accountability?

**Hint:** Create a judgment-free space for questions, explain lifecycles and ownership boundaries, and require appropriate review before changing shared state. Do not simply blame the learner for not knowing.

### Scenario G — Aimless Extended Pairing Session

Two engineers start fixing a bug, then rename packages, upgrade frameworks, and redesign a module. After two hours, no test or checkpoint passes.

**Question:** How to course-correct?

**Hint:** Return to the original goal, file out-of-scope ideas as separate issues, pick one verifiable step, and set a stop condition. Pairing is not a license for unbounded PR scope creep.

### Scenario H — Learner Finishes Fast Yet Cannot Explain Why

A teammate follows instructions and passes CI, yet when asked why they used `HashSet`, they only reply “my mentor told me to.”

**Question:** How should understanding be assessed?

**Hint:** Ask about data size, lookup counts, set construction cost, memory, and benchmark evidence. Ask when the older approach would actually be better. Never judge mastery solely by task completion.

## 25. Checklist: Before, During, and After Mentoring

### Before the Session

- **Goal:** is there one clear learning or technical outcome?
- **Context:** are requirements, code, tests, and prior attempts ready?
- **Roles:** who starts as driver/navigator and when do roles swap?
- **Time:** long enough to focus with a clear stop point?
- **Safety:** are data, credentials, and access handled properly?

### During the Session

- **Think aloud:** are participants articulating hypotheses and evidence?
- **Participation:** do both get to drive and ask questions?
- **Questions:** does the mentor guide without turning it into an interrogation?
- **Verification:** does every key change have matching tests or evidence?
- **Scope:** does work still serve the session goal?
- **Respect:** do disagreements focus on contracts and code rather than people?

### After the Session

- **Outcomes:** what was confirmed and what remains open?
- **Autonomy:** can the learner explain the reasoning and next steps?
- **Documentation:** should any decision or insight be recorded?
- **Accountability:** who owns next steps and which decision authority applies?
- **Follow-up:** should guidance step down or increase next session?
- **Feedback:** did learner and mentor reflect on how to improve collaboration?

## 26. Conclusion

**Pairing and mentoring pay off when they make learners better at reasoning and acting independently after every collaboration.** Mentors model how to interpret requirements, read code, form hypotheses, select tests, weigh trade-offs, and gather evidence; learners progressively take the lead, explain decisions, and pass knowledge onward.

A successful session is not measured merely by lines written or PRs merged. Look at whether the learner can **trace flows independently, spot risks, test hypotheses, explain choices, and recognize when to ask for help**.

In **CODE_QUALITY_FUNDAMENTALS**, pairing and mentoring to transfer reasoning make teams **more reliable because multiple minds examine decisions, more understandable because tacit knowledge gets articulated and recorded, and more changeable because accountability and maintainability are no longer trapped inside one individual**.
