# Combining Verification and Validation in the Same Feedback Loop

> **Chapter:** Verification and Validation  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — building software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels and types; designing test cases, test data/environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage.

## 1. Opening Scenario: True to Spec Yet Still Hard for Users

A ticketing platform lets customers **hold a seat for 10 minutes** before paying. The dev team completes the requirement:

> “When a customer picks an open seat and clicks Hold Seat, the system creates a 10-minute hold. Once expired, the seat returns to bookable status.”

API tests confirm holds are created with the right duration; integration tests confirm two customers cannot buy the same seat; automated tests confirm expiry releases the seat. From a **verification** standpoint, the team has evidence the implementation meets written requirements.

When a group of customers trials buying tickets, many **do not realize they are only holding the seat, not yet finished buying**. Some close the page thinking they already booked; others pay too late because they miss the remaining time. From a **validation** standpoint, the flow poorly serves real needs: customers must understand their status and complete ticket purchase safely.

Simply adding more unit tests could still miss the UX flaw. Simply asking users “do you like the UI?” without checking hold states and data consistency might deliver a clear interface that still double-sells seats.

**Both perspectives must combine in a continuous feedback loop:** understand needs → clarify specs → check design and code → observe system operation → trial with users → adjust requirements and tests.

### Learning Objectives

After this lesson, learners can:

1. Distinguish verification and validation by **question, target object, evidence, and conclusion criteria**.
2. Explain why both activities complement each other and can **interleave**, from requirement formation through post-release.
3. Design feedback loops connecting user needs, acceptance criteria, reviews, test cases, defects, UX research, and product decisions.
4. Select test levels, test types, manual/automated techniques, data, and environments suited to each open question.
5. Process feedback by separating **spec discrepancies**, **specs unfit for needs**, and **evidence gaps**.
6. Use traceability matrices, concise reports, and risk-based criteria to decide the next improvement cycle.

## 2. Understanding Verification and Validation Accurately

### 2.1. Two Core Questions

- **Verification:** *Does the product or work artifact meet the requirements/criteria defined for it?* Example: “Does the API reject holding a seat already held by another order per spec?”
- **Validation:** *Does the built product meet intended needs and usage purpose in its context of use?* Example: “Do customers understand they are holding a seat, how much time remains, and what to do to finish buying?”

Common mnemonics: **“Build the product right”** recalls verification, while **“Build the right product”** recalls validation. These are only shorthand; sound decisions depend on explicit criteria, context, and evidence.

| Aspect | Verification | Validation |
|---|---|---|
| Question | Does it match **spec/criteria**? | Does it fit **real usage needs**? |
| Typical target | Requirements, models, designs, code, configs, APIs, systems. | Product or experience in scenarios representing users and intended use. |
| Basis | Approved requirements, API contracts, invariants, acceptance criteria, design rules. | Business goals, user tasks, operational context, usage standards, stakeholder feedback. |
| Common methods | Requirement/design reviews, static analysis, unit/integration/system tests against specs. | User task trials, prototypes, acceptance trials, pilots, live observation, business-outcome evaluation. |
| Evidence | Review minutes, expected/actual test results, logs, reconciliation data. | Task completion rates, observed interaction errors, interviews, business feedback, usage proof. |
| Risk if missing | Product may violate rules, corrupt data, or break on integration. | Product may “meet requirements” while requirements miss the need. |

**Never equate verification with static testing and validation with dynamic testing.** A requirement can be reviewed statically for consistency; a prototype can be tested dynamically to evaluate fit for needs. Many activities, especially acceptance testing, can yield evidence for **both** simultaneously.

### 2.2. Verification and Validation Are Two Perspectives, Not Two Departments

Task ownership varies by organization: developers, QA, product owners, domain experts, UX researchers, SREs, and user reps can all participate. What matters is:

- **The question being answered** is stated clearly.
- **Criteria sources** and **evaluation targets** are agreed upon.
- **Evidence** is traceable.
- **Decision makers** understand the impact and limits of conclusions.

For instance, a PO and QA can co-review an acceptance criterion to spot contradictions (**verification of the requirement artifact**), then watch customers perform tasks on a prototype (**validation of the solution hypothesis**). Both happen **before writing full production code**.

### 2.3. A Result Can Be “Right” in One View Yet “Insufficient” in the Other

| Observation | Verification Evidence | Open Validation Question |
|---|---|---|
| Hold seat for exact 10 minutes | Expiry is calculated and enforced accurately on the tested build. | Is 10 minutes enough for users to complete common payment steps? |
| “Hold Seat” button succeeds | API responds properly; seat status saves consistently. | Do customers realize they **haven't bought the ticket yet**? |
| Expiry auto-releases seat | Job and data satisfy expiry rules. | Are timeout warnings clear and timely enough to avoid surprises? |
| Declined payment issues no ticket | Failed-payment state test passes. | Do users know how to retry safely without paying twice? |

A verification conclusion **never replaces** validation; conversely, users finishing tasks in trials **does not prove** APIs, security, or concurrency handling are right.

## 3. Why Put Them in the Same Feedback Loop?

When the two streams work in isolation, issues surface late:

1. Engineering accurately implements a spec built on wrong user assumptions.
2. Product researches needs yet fails to translate insights into testable acceptance criteria.
3. Passing tests get misread as “users are happy”, or “easy to use” feedback is treated as proof of zero defects.
4. After UX tweaks, teams forget regression testing changed business flows.

A unified feedback loop handles **both directions of change**:

- **Verification results → feedback on how to build:** fix defects, add tests, clarify vague specs, improve designs or environments.
- **Validation results → feedback on what to build:** revise goals, journeys, priorities, UI copy, or acceptance criteria themselves; verification must then update to match the new criteria.

### 3.1. Loop Diagram

```mermaid
flowchart TD
    A["User needs and context"] --> B["Value hypotheses / success criteria"]
    B --> C["Specs, acceptance criteria, and risks"]
    C --> D["Review requirements/design (early verification)"]
    D --> E["Implement and test across levels (verification)"]
    E --> F{"Meets technical criteria?"}
    F -->|No| G["Log failure/defect, fix and retest"]
    G --> E
    F -->|Yes, within test scope| H["Demo, task trials, UAT, or pilot (validation)"]
    H --> I{"Meets usage needs?"}
    I -->|No or unclear| J["Analyze feedback, update hypotheses/specs"]
    J --> B
    I -->|Sufficient basis in scope| K["Risk-based deployment decision"]
    K --> L["Observe live usage and real incidents"]
    L --> J
```

This diagram is a mental model. In agile/iterative practice, steps run concurrently: reviewing specs during development, testing prototypes before backend completion, running automated tests every commit, and observing users on each iteration.

### 3.2. Two Complementary Feedback Cadences

| Cadence | Signal Sources | Feedback To Whom? | Example Adjustment |
|---|---|---|---|
| **Fast, technical** | Static checks, reviews, unit/integration tests, CI, test-env defects and logs. | Developers, QA, tech lead. | Fix race condition, add data bounds, fix test oracle. |
| **User / business journey** | Prototypes, task sessions, UAT, pilots, interviews, usage events, customer support. | Product owner, UX, business, QA, engineering. | Add countdown timer, revise status copy, change cart recovery flow. |

Changes from the second cadence usually create work for the first: altering UI or hold rules requires updating test cases, code, and regressions. Conversely, technical constraints uncovered by verification may force product teams to adjust experience hypotheses.

## 4. Inputs and Outputs of a High-Quality Feedback Loop

### 4.1. Pre-Implementation: Start from Needs, Not Just Features

Need statement:

> “Ticket buyers need to pick the right seat, know how long it is held, and finish payment without worrying about losing the seat or paying twice.”

Split into two hypothesis types:

- **System behavior hypothesis:** a seat hold is created consistently without duplicates; expiry works accurately; post-expiry payment has clear rules.
- **User behavior hypothesis:** a countdown timer and clear status messaging help customers see remaining time and avoid confusing “seat held” with “ticket purchased”.

Product owners define desired **outcomes** and evaluation scope, e.g., target users completing ticket purchase. QA turns system behaviors into observable conditions. UX/business designs how usage effectiveness is observed.

### 4.2. Tracing from Needs to Evidence

| Need / Risk | Requirement or Criterion | Planned Verification | Planned Validation | Feedback If Unmet |
|---|---|---|---|---|
| No double-held seats | Each seat has at most one active hold at any moment. | Concurrent integration tests, DB invariant checks. | Observe seat-picking flow; check handling when another user grabs seat. | Fix hold mechanism or change how unavailable seats are announced. |
| Know hold status | After holding succeeds, UI shows status and expiry time. | UI tests verify text, countdown, and server sync. | Users explain current status and next step accurately. | Revise wording, layout, feedback, or acceptance criteria. |
| Safe payment | Duplicate callbacks do not issue duplicate tickets or charges. | Unit/integration tests for retries, network drops, transactions. | Customers do not guess during flaky connectivity and know order status. | Add idempotency handling and guided recovery flow. |
| Complete within time limit | Expiry rules and alerts execute properly. | Boundary and state-transition tests with controlled clock. | Trial tasks on target devices/users to check if time limit fits. | Adjust hold duration/workflow per data and business goals. |

This is a **lightweight traceability matrix**, manageable inside existing requirement/issue/test tools. No heavy tooling is needed: what matters is that every signal leads to **decisions, updated criteria, and fresh evidence**, rather than letting feedback vanish after meetings.

### 4.3. What Should a Work Card Capture?

| Field | Example |
|---|---|
| **Outcome** | Customers understand seat hold duration and complete payment in their context. |
| **User story** | As a buyer, I want to see how long my seat is held so I can pay in time. |
| **Acceptance criteria** | “Holding Seat” status, expiry time, and pay button render in sync with server. |
| **Risks** | Double-selling seats, false purchase assumptions, paying after expiry. |
| **Verification evidence** | Reviews, unit/integration/UI test IDs, outcomes, build, environment. |
| **Validation evidence** | Task trials, participant count, user groups, success/confusion notes, sample limits. |
| **Decision** | Keep as-is, fix defect, update specs, or run further trials pre-release. |
| **Owner and review date** | Person accountable for acting on feedback and next checkpoint criteria. |

## 5. Designing Test Cases from the Same Scenario

### 5.1. Verification: Hold Rules Must Have Clear Oracles

Suppose the system has states `AVAILABLE`, `HELD`, `SOLD`, and `EXPIRED`; this is an illustrative model, not mandatory for every system. The team must align on:

- An `AVAILABLE` seat transitions to `HELD` upon successful hold.
- An actively `HELD`, unexpired seat cannot acquire another active hold.
- Successful holds have a server-defined expiry timestamp; client displays it so users understand.
- After expiry, payments and seat release follow approved business rules.
- Repeated actions/retries do not create unwanted duplicate holds or tickets.

Example tests in Gherkin syntax:

```gherkin
Feature: Seat holding during ticket purchase

  Scenario: Hold seat successfully for ten minutes
    Given seat A12 has status "AVAILABLE"
    And the system test clock is at 10:00:00
    When customer H1 requests to hold seat A12
    Then the system returns a valid hold for customer H1
    And the server-recorded expiry time is 10:10:00
    And seat A12 cannot be held concurrently by another customer

  Scenario: Another customer cannot hold an unexpired seat
    Given seat A12 is held by customer H1 until 10:10:00
    And the system clock is at 10:05:00
    When customer H2 requests to hold seat A12
    Then the hold request is not confirmed
    And customer H1's hold is not replaced
```

Times here are illustrative. In real systems, lock down exact boundary behavior at 10:10:00, timezones, clock skew, network latency, and in-flight operations right as time expires.

### 5.2. Diversifying Test Data and Conditions

| Case Group | Test Data / Conditions | Purpose |
|---|---|---|
| Normal flow | Open seat; single hold; timely payment. | Verify primary behavior meets spec. |
| Boundary values | Before, at, and after expiry per defined rules. | Catch `<` vs. `<=` comparisons and state-transition bugs. |
| Concurrent contention | Two buyers hold the same seat nearly simultaneously. | Verify no two valid holds arise. |
| Retries | Same request sent twice when network drops response. | Check idempotency and prevent duplicate tickets/charges. |
| Dependency faults | Slow DB, delayed callbacks, payment gateway timeouts. | Check error handling and consistent recovery. |
| Security | User tampers with hold ID or accesses another user's hold. | Verify authentication and authorization. |
| Compatibility | Supported browsers, screen sizes, slow networks. | Check behavior/layout under representative conditions. |

Choose cases by **risk and impact**, combining equivalence partitioning, boundary values, decision tables, state transitions, and exploratory testing where fitting. You cannot infer “comprehensive verification” solely from passing happy paths.

### 5.3. Validation: Testing Tasks and User Comprehension

A task trial might set this goal:

> “Pick a seat for the show, hold it, and finish buying the ticket. Along the way, tell us how you understand the current status and when you think the seat is no longer held.”

Facilitators must observe natural behavior without hinting “do you see the countdown clock?”. Record:

- Did the participant recognize **“held, not yet paid”**?
- Did they find the pay button and notice the deadline before expiry?
- When holding failed/expired, did they know what to do next?
- Did error alerts mislead them into thinking money was charged or tickets issued?
- Were there differences across devices, accessibility needs, buying experience, or network speeds?

Example observation table:

| Hypothetical Participant | Completed Task? | Observation | Next Verification Needed |
|---|---|---|---|
| U1 | Yes | Clearly understood 08:30 left to pay. | Does countdown behave right on small screens? |
| U2 | No | Thought “Seat held successfully” meant ticket purchased. | Change heading and add explicit payment step cue. |
| U3 | Yes, assisted | Missed deadline because alert was hard for screen reader to announce. | Accessibility test and design semantic live announcements. |
| U4 | No | Flaky network; unsure whether seat was held. | Improve status notice and state re-query capability. |

**This is illustrative data**, not empirical proof. With four people, never publish “50% of all users cannot buy tickets” as a population estimate. Qualitative analysis finds flaws and forms hypotheses; large-scale rate claims require proper measurement/sampling design.

### 5.4. From Validation Findings to New Acceptance Criteria

After observing, the team adds criteria:

1. Upon hold success, UI clearly displays **“Seat held, ticket not yet paid”**.
2. Display server expiry time, update timer, and announce expiration accessibly.
3. On disconnection, users can re-query status instead of guessing whether to click again.
4. Upon expiry, system explains seat was released and offers safe next actions.

These criteria become **verification inputs for the next cycle**. Meanwhile, the team continues validation to see whether new wording is truly understood and journeys finish more smoothly.

## 6. Same Loop, Evidence Appearing Across Multiple Levels

Do not wait until project end to ask users, nor skip test levels because usability sessions went well.

| Timing / Artifact | Verification Needed | Validation Possible | Expected Feedback |
|---|---|---|---|
| **Needs discovery** | Review assumptions, success criteria, and early requirement consistency. | Interviews, contextual inquiry, paper/prototype trials. | Refine problem statement and scope. |
| **UX / architecture design** | Review states, API contracts, threat models, data constraints. | Test prototype flows, watch how users read content. | Adjust copy, interactions, architecture, acceptance criteria. |
| **Component dev** | Unit tests, static analysis, code review, invariant checks. | Early demos with business or user reps where useful. | Fix logic, tests, and product calls promptly. |
| **Integration** | DB/payment integration tests, retries, concurrent requests, permissions. | Test scenarios with realistic data and workflows. | Refine contracts and error UX, surface dependencies. |
| **System / acceptance** | System/E2E tests, criteria, performance, security, regression checks. | UAT with business reps, end-to-end task testing. | Identify met criteria vs. unmet usage needs. |
| **Pilot / limited rollout** | Smoke tests, error monitoring, data/deploy checks, conditional rollback. | Observe live or near-live usage, gather support feedback. | Decide to keep, fix, narrow, or expand rollout. |

Distinguish **test levels** (unit, integration, system, acceptance) from **test types** (functional, performance, security, usability, accessibility, reliability, compatibility...) and **epistemic goals** (verification/validation). One activity can span multiple dimensions: e.g., system-level usability testing validates ticket-buying tasks, while also verifying specified label and alert criteria.

### 6.1. Static Checks Yield Early Feedback

Before runnable software exists, teams can review:

- Does the “10 minutes” rule start when clicking a seat or when the server confirms the hold?
- If payment lands right at expiry, which side decides the outcome?
- Are conflict rules defined when two flows hold the same seat?
- Is wording explicitly specified to separate **holding** from **paid confirmation**?
- Is behavior consistent on slow networks, timeouts, or page refreshes?

This review is part of **verification** of requirement/design artifact quality and consistency against set standards. It can also spark hypotheses needing **validation** with users, though it cannot replace task trials on its own.

### 6.2. Data and Environments Shape Conclusions

Hold tests need controlled data: open seats, held seats, sold seats, distinct user sessions, duplicate requests, paid/failed payment states, and near-expiry records. For time tests, use controllable clocks or similar techniques to cut test flakiness while still running integration checks against real time and processing mechanics.

Validation needs **representative context**: typical devices, network speeds, familiarity, accessibility needs, payment methods, and realistic tasks. Prototypes verify early comprehension yet cannot verify DB consistency. Staging checks integrated behavior yet may not match production load/configs. Every conclusion should state applicable conditions.

## 7. A Practice Cycle Across Three Change Rounds

### Round 1 — Right Rules, Unclear Experience

**Initial hypothesis:** 10-minute seat holding gives customers enough time to pay smoothly.

**Verification:** Reviews and tests confirm API, states, expiry, and no double-selling per spec. Executed checks pass on recorded build and staging.

**Validation:** Users try buying tickets, yet some think holding means finished; others miss remaining time.

**Lesson:** Technically, many criteria passed; for intended use, feedback shows design falls short. Team logs a product issue on status comprehension, adding UI criteria and usability scenarios.

### Round 2 — Fixing Experience, Uncovering Side Effects

**Changes:** Add countdown timer, explicit “not yet paid” banner, and continue-to-payment button.

**Verification:** UI tests verify timer reads server expiry; integration tests confirm expiry stays accurate after refresh. A regression test catches UI still showing seat held even after server expiry following a network drop.

**Technical feedback:** This is a **failure against new criteria**, logged as a defect and fixed by syncing/re-checking server state. Retest fault case and run regressions on normal payment flows.

**Validation:** Users re-run the task and understand they must pay to get tickets. Still, some find network error messages confusing.

**Lesson:** Validation spawned new requirements, then verification caught a defect inside that very change; keep iterating on error UX.

### Round 3 — From Tests to Release Decisions

**Changes:** Add post-outage recovery behavior and a hold-status lookup page.

**Verification:** Timeout, retry, and state-transition cases pass across unit/integration/system levels; previously failed cases retested and related regressions pass under tested conditions.

**Validation:** Fresh task trials show participants understand status and next steps when disconnected. Team logs sample-size and trial-condition limits; makes no universal success claims.

**Decision:** Product owner and authorized decision makers weigh evidence, unrun tests, residual risks, monitoring capability, and rollout scope. If release gates pass, proceed to limited rollout and keep observing.

| Round | Decision Question | Primary Evidence | Action |
|---|---|---|---|
| 1 | Is spec right and fit for needs? | Tech tests pass, users confused. | Revise criteria and UI design. |
| 2 | Is fix right and breaking nothing else? | UI/integration tests catch stale state; new UX feedback. | Fix defect, retest, regress, improve error UX. |
| 3 | Is solution trustworthy enough for controlled rollout? | Regressions, task trials, risk/limit assessment. | Decide rollout and monitoring. |

Results above are **illustrative only**; the aim is seeing the two-way link between feedback types and next actions.

## 8. Classifying Feedback Right to Avoid Fixing the Wrong Thing

When hearing “customers didn't finish buying tickets”, do not immediately slap on a bug label or blame the UI. Find the **expected baseline** and evidence.

| Finding Type | Example | Differentiating Question | Typically Appropriate Action |
|---|---|---|---|
| **Failure / defect against spec** | System holds seat 12 minutes when spec requires 10. | What is expected per spec? What were actual and environment? | Log defect, find root cause, fix, confirmation and regression test. |
| **Spec unfit for needs** | Users mistake “Hold succeeded” for ticket purchased, though copy breaks no current rule. | Which need/hypothesis went unmet? | Log validation finding, update design/acceptance criteria, re-evaluate. |
| **Ambiguous / conflicting requirement** | Unclear when hold clock starts counting. | Are two reasonable readings possible? | Review with business, lock rule, update docs and tests. |
| **Evidence gap** | Concurrency test blocked by env; unknown whether seats double-sell. | Was a failure observed or just untested? | Fix environment, add test, or flag unverified risk. |
| **New operational issue** | Production payment partner latency exceeds staging. | What real conditions differ from trials? | Collect logs/metrics, assess risk, add controls and extra tests. |

Sometimes one finding spans **multiple categories**. For instance, a wrong post-expiry message both breaks new criteria (defect) and confuses users (validation problem). Link them so you do not fix one side and leave the other broken.

### 8.1. How Do a Defect Report and a Validation Report Differ?

**Defect reports** need test ID, build, preconditions, reproduction steps, expected/actual, logs, impact, priority, owner, and post-fix status.

**Validation findings** need user group, task, context, session count/method, observed behavior, evidence (notes/metrics with privacy safeguarded), plausible interpretations, follow-up hypotheses, and design/product decisions.

Never fabricate a defect's expected result out of an unapproved personal preference. Conversely, never dismiss user feedback just because “there is no bug ticket”: it may signal a deeper spec problem.

## 9. Choosing Techniques by Question and Feedback Cost

### 9.1. Automate Checks with Stable Oracles

Tests with crisp rules, frequent runs, and easy data setup fit automation well:

- Unit tests checking expiry math, state-transition guards, retry handlers.
- Integration tests checking hold persistence, transactions, queues, and double-hold prevention.
- API/UI tests verifying statuses and specific alerts stay synced with server.
- Regression tests replaying previously found defect scenarios.

Example API-level check structure, **pseudocode** to clarify the oracle:

```python
def test_expired_hold_cannot_be_paid(hold_api, payment_api, clock):
    clock.freeze("2030-05-01T10:00:00Z")
    hold = hold_api.reserve(seat_id="A12", customer_id="H1")

    clock.advance(minutes=10, seconds=1)
    result = payment_api.pay_for_hold(hold.id)

    assert result.status == "REJECTED_EXPIRED"
    assert hold_api.get(hold.id).status == "EXPIRED"
    assert payment_api.count_successful_charges(hold.id) == 0
```

This illustrative code assumes controllable clocks and test APIs. In real implementations, lock down boundary timestamp rules and verify side effects. One passing test does not replace concurrency, access permission, or network fault checks.

### 9.2. Observe Users for Questions Simple Assertions Cannot Answer

Validation frequently calls for:

- **Interviews / task observation** to understand how users form expectations.
- **Prototypes or usability trials** to spot mismatches before coding.
- **UAT with business proxies** to verify workflow fit, edge cases, and usage rules.
- **Limited rollouts and controlled observation** to watch journeys in live contexts when risk allows.

Not everything is judged purely by gut feel. Good validation defines **observable goals**, e.g., “participants independently explain payment status accurately and finish the task without hints”, alongside participant selection rules and conclusion limits.

### 9.3. Do Not Misconvert Metrics

| Metric / Evidence | Can Support Concluding | Does Not Prove Alone |
|---|---|---|
| 100% of suite test cases executed | Execution progress of the defined suite. | All risks were covered. |
| 95% test pass | Most executed tests in the stated denominator met expectations. | “95% quality” or guaranteed user satisfaction. |
| 90% branch coverage | High proportion of branches executed in measurement scope. | Strong assertions or purpose-fit behavior. |
| Most trial users finished tasks | Positive usability signal in tested sample and conditions. | Population-wide success rate if sample is unrepresentative. |
| Conversion rose after change | Positive shift measured in production. | That the change caused it without proper evaluation design. |
| Zero production bugs in a week | No bugs detected in observed window and exposure. | Complete absence of defects or risks. |

Every metric must state **denominator, timeframe, scope, data source, and limitations**. To compare two designs, run suitable controlled experiments while guarding against confounds from user cohorts, seasonality, devices, or parallel system changes.

## 10. Embedding the Feedback Loop into Daily Team Work

A lightweight process needs no extra meetings; it needs clarity on **questions, owners, and decision trails**.

### 10.1. During Refinement / Planning

Product owner, QA, and developers collaborate to:

1. State the user or business outcome to achieve.
2. Check assumptions that might fail and their risk impact.
3. Turn system behavior into acceptance criteria with clear oracles.
4. Pick open validation questions and early checks, like prototypes or task trials.
5. Link requirements, risks, test cases, and accountable owners.

### 10.2. During Development / Review

- Developers design and implement controls preserving invariants.
- QA/devs run tests at proper levels and review error, boundary, concurrency, and security cases.
- UX/business can preview early flows to confirm mental models and wording fit intent.
- Any requirement change updates acceptance criteria, tests, and validation hypotheses instead of untraceable UI patches.

### 10.3. During Testing / UAT

- Verification summarizes pass/fail/blocked/not run, defects, and risk coverage.
- Validation summarizes task observations, friction, unmet needs, and sample limits.
- Team separates decisions: **fix defect**, **change requirement**, **add evidence**, or **conditionally accept risk**.
- Fixes receive matching confirmation and regression testing; UX improvements get re-validated when possible.

### 10.4. During Rollout / Operations

- Verify exact build versions, configs, and smoke tests.
- Monitor errors, latency, data states, retries, and user journey signals.
- Slice signals by user group and exposure; avoid causal claims from single spikes.
- Feed insights and incidents back into backlog with **goals, decisions, and evidence**, closing the loop for the next release.

## 11. Designing a “Release Gate” Using Both Evidence Types

Release decisions should never rest solely on “green CI” or “customers liked the demo.” Structure them around four questions:

| Question | Evidence to Inspect | Illustrative Threshold / Condition |
|---|---|---|
| **Technically compliant?** | Reviews, level-appropriate tests, defects and fix status. | No unresolved failures on double-selling flow within planned release scope. |
| **Fit for intended use?** | Task trials, business acceptance, status comprehension notes. | Severe hold/payment misunderstandings resolved or covered by clear acceptance plan. |
| **What gaps / risks remain?** | Unrun/blocked tests, environment limits, unclear rules, untested assumptions. | High risks have owners, mitigations, and re-evaluation triggers. |
| **Safe to deploy and monitor?** | Smoke tests, monitoring, feature flags/rollback, recovery plan, owners. | Rollout limits and incident response verified where applicable. |

These are **examples**; organizations tailor release gates to product type, impact, obligations, and risk appetite. Testing teams supply evidence-based assessments; release risk-acceptance decisions sit with authorized owners.

### 11.1. When Verification Passes Yet Validation Fails

For example, seat-hold states are technically sound yet many users think they already bought tickets. Assess consequences and prioritize fixing messaging or workflows. If potential harm is high, delay or narrow rollout rather than pretending “no code bugs” is enough.

### 11.2. When Validation Signals Look Good Yet Verification Fails

Demo customers love the experience yet concurrency tests still fail, risking double-sold seats. Fix the failure, retest, and regress; user enthusiasm never erases data-corruption hazards.

### 11.3. When Both Lack Sufficient Evidence

For example, integration tests are blocked and prototypes were only tried on an unrepresentative group. The honest message is **“cannot yet conclude for condition X”**; propose extra tests, user observation, and narrowed rollout scope. Well-grounded “we don't know yet” is vital data for decision makers.

## 12. Shared Feedback Log Template for Product and Engineering

A compact table at the end of each cycle:

| ID | Question to Verify / Validate | Source and Evidence | Scoped Conclusion | Limitations | Action / Owner |
|---|---|---|---|---|---|
| `VER-01` | Cannot two users hold the same seat concurrently? | Test `HOLD-RACE-03` on build `rc-2`, logs/DB. | Pass under tested conditions. | Peak projected load untested. | Add performance/concurrency test; QA/dev. |
| `VAL-01` | Do buyers understand “held, unpaid”? | Task observation with target users. | Participant U2 misread it. | Small sample; fix needs re-checking. | Revise copy and layout; UX/product. |
| `VER-02` | Do timer and server stay synced across refresh/disconnect? | Integration/UI test `HOLD-TIME-07`. | Fail, UI shows stale state. | Production impact unknown. | Log defect, fix and retest; dev/QA. |
| `VAL-02` | Do buyers know what to do after hold expires? | Task trials and support observation. | Insufficient evidence. | New flow not yet tested. | Run trial / measure signals; product/UX. |

IDs and results here are **illustrative**. In practice, attach doc links, versions, dates, protected screenshots/logs, resolution statuses, and review dates.

### 12.1. One-Page Decision Template

```text
FEATURE / USER GROUP: [ ... ]
USER / BUSINESS GOAL: [ ... ]
VERSION AND SCOPE: [build, environment, timestamp]

1. VERIFICATION
   - Requirements / criteria: [...]
   - Reviews and executed tests: [IDs, pass/fail/blocked/not run]
   - Defects, impact, and residual risks: [...]

2. VALIDATION
   - Value hypotheses and tasks: [...]
   - Methods, participants / user groups: [...]
   - Observations / results and limits: [...]

3. COMBINED FEEDBACK
   - Fix defects, revise specs, or add checks?
   - New acceptance criteria and tests to update: [...]
   - Owner and re-evaluation date: [...]

4. RELEASE RECOMMENDATION
   - Release / limit / defer: [...]
   - Conditions and accepted risks: [...]
   - Authorized decision maker: [...]
   - Monitoring and response plan: [...]
```

This template aims to **turn findings into next steps**, not create bureaucracy. Fields can live inside existing tickets, PRs, or release notes.

## 13. Common Mistakes

| Claim or Practice | Why Insufficient | Better Approach |
|---|---|---|
| “Unit tests pass, so users will use it fine.” | Unit tests check narrow technical scope, not real needs or journeys. | Add task validation in representative contexts. |
| “Users loved the demo, skip integration tests.” | Good UX does not prove state and data consistency. | Check technical risks and non-functional behaviors properly. |
| “Verification always comes first, validation only at the end.” | Late discovery of wrong needs causes costly rework; both can interleave. | Test hypotheses/prototypes early, iterate across cycles. |
| “QA owns verification, PO owns validation.” | Rigid silos create gaps; teams must align on criteria and evidence. | Clarify ownership while sharing findings and decisions. |
| “Customers disliked it, so it's definitely a bug.” | Dissatisfaction can stem from product hypotheses, copy, context, or defects. | Classify by criteria and evidence before deciding fixes. |
| “Requirements changed, old tests are still enough.” | Old suites reflect obsolete specs. | Update traceability, test oracles, data, and regressions. |
| “Just check conversion to prove it works well.” | Metrics shift with pricing, seasonality, traffic, and many factors. | Combine user research, event analytics, and sound evaluation design. |
| “Blocked isn't a fail, so count it as pass.” | Unexecuted checks leave unknown territory. | Clearly track blocked/not run and prioritize by risk. |
| “100% pass means zero risk left.” | Applies only to executed tests and conditions. | State limits, risk coverage, and missing evidence. |

## 14. Case Exercise and Self-Assessment Guide

**Scenario:** A clinic booking app lets patients reschedule within 24 hours before appointments. The backend passed every timing-rule test. In patient trials, several assumed the “Submit Reschedule Request” button meant the change was final, even though the clinic still must approve it. Meanwhile, an integration test for clinic confirmation alerts is blocked because the messaging sandbox is broken.

**Prompt:** Propose a feedback loop covering:

1. Two statements belonging to verification and validation.
2. What can and cannot yet be concluded from current evidence.
3. Two acceptance criteria or design changes to consider.
4. Three follow-up checks/observations and evaluation criteria.
5. Conditions required before presenting a release decision.

### Suggested Solution

- **Verification:** Executed tests support concluding the backend follows the 24-hour reschedule window on the tested environment and build. The notification test is blocked, leaving no evidence patients receive accurate confirmation statuses.
- **Validation:** Patient observation shows current button labels and statuses mislead users on when a reschedule takes effect. This may be a requirement/UX gap despite accurate backend timing logic.
- **Criteria updates:** Upon submission, UI must display “Awaiting clinic confirmation”; only display “Rescheduled” once valid confirmation arrives. Patients can re-check status and guidance if declined or expired.
- **Next checks:** (1) Integration tests for pending/approved/rejected states and alerts; (2) UI/system tests checking labels and server-synced states, plus regressions on standard booking; (3) validation with representative patients performing the task and explaining status unassisted.
- **Decision:** Review technical results, unblock blocked tests, weigh confusion impact and study limits pre-release; authorized owners decide rollout scope and residual risks.

The example shows backend rules can pass verification well while **UI semantics and confirmation journeys** still demand validation; that feedback must in turn become verifiable criteria in the next round.

## 15. Checklist to Close the Feedback Loop

### Needs and Criteria

- [ ] Identified target users, tasks, contexts, and desired outcomes?
- [ ] Identified usage hypotheses requiring validation?
- [ ] Requirements/acceptance criteria observable, consistent, and paired with test oracles?
- [ ] Key risks across data, states, security, load, network faults, and UX identified?

### Verification and Validation

- [ ] Reviewed requirements/designs before relying solely on implemented code?
- [ ] Selected appropriate test levels and types, beyond happy paths?
- [ ] Prepared traceable data, environments, versions, and evidence?
- [ ] Tested with users/business in contexts representative of intended use?
- [ ] Separated pass, fail, blocked, and not run; documented sample and environment limits?

### Feedback and Decisions

- [ ] Classified every finding: defect, unfit requirement, ambiguity, or missing evidence?
- [ ] Turned validation feedback into owned hypotheses or acceptance criteria?
- [ ] Retested and regressed affected areas after feedback-driven changes?
- [ ] Assessed residual risks, observability, and rollout scope?
- [ ] Recorded decision, accountable owner, exit conditions, and re-evaluation checkpoint?

## 16. Key Takeaways

**Verification asks whether products/artifacts satisfy defined criteria; validation asks whether products fit intended purpose and real usage needs.** Both need evidence, both can start early, and both repeat throughout development.

Inside a **closed feedback loop**, verification outcomes fix how we build, while validation outcomes can reshape what we build. Every new change must be re-checked, weighed against risk, and continuously observed across real users and operations.

When a team says “testing is done”, follow up with: **“Which criteria did we verify against, which needs did we validate, what remains unknown, and how did this feedback change our next decision?”**
