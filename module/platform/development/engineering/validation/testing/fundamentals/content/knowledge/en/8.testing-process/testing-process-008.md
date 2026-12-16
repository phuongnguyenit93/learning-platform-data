# Analyzing Discrepancies, Reporting Issues, and Communicating Conclusions

## 1. What to Do When Test Results Differ from Expectations

In a meeting-room booking system, a tester sends a request to book Room A from 09:00 to 10:00. The API returns success, and the UI displays "Booked," yet opening the schedule list shows the room still empty. This discrepancy warrants investigation. However, from the symptom alone, you cannot yet conclude whether the cause is a database bug, an API bug, or a UI bug.

Valuable testing does not stop at marking **Fail**. The tester must determine what happened, compare against the test basis, gather evidence, assess impact, report enough information for the team to act, and communicate conclusions within proper boundaries.

Within the **Testing Process** chapter of **VALIDATION_TESTING_FUNDAMENTALS**, this lesson focuses on three interconnected capabilities:

- **Analyzing discrepancies:** clarifying expected vs. actual, verifying run conditions, reproducing, and isolating causes.
- **Reporting issues:** documenting symptoms with data, evidence, and impact so others can investigate.
- **Communicating conclusions:** sharing results, limitations, and residual risks with the right audience at the right time to support quality decisions.

After this lesson, you will be able to:

1. Distinguish observation, deviation, failure, defect, issue, and incident.
2. Verify the validity of oracles, preconditions, data, builds, and environments before drawing conclusions.
3. Reproduce discrepancies, narrow conditions, and capture verifiable evidence.
4. Distinguish **severity** from **priority**.
5. Write clear, neutral bug reports with reproduction steps and concrete expected/actual results.
6. Track the issue lifecycle from discovery through fix verification and closure.
7. Write test summaries stating scope, results, gaps, and residual risks.
8. Resolve disagreements over results using basis and data without blaming individuals.

**Running scenario (hypothetical for learning):** a meeting-room booking service with web UI, API, and database. All rules, states, and examples in this lesson are hypothetical for practice and do not represent any specific company's system.

## 2. Distinguishing Concepts When Spotting Discrepancies

### 2.1. Observation, Deviation, Failure, and Defect

| Term | Meaning | Room Booking Example |
| --- | --- | --- |
| **Observation** | What the tester directly sees or records | API returns 201; UI displays "Booked"; list lacks new booking |
| **Deviation** | Actual differs from expected under a defined basis | Expected one Confirmed booking; actual has zero bookings |
| **Failure** | System exhibits behavior failing required behavior during execution | User sees success confirmation yet booking is not persisted |
| **Defect / bug** | Flaw in requirements, design, code, data, or config that may cause a failure | Handler returns response before booking write commits |
| **Issue** | Item needing investigation or action; can be a defect, blocker, question, or environment problem | Staging cannot reach DB; tests cannot run |
| **Incident** | Operational event affecting live services or real users | Post-release, multiple employees cannot book rooms |

An **observation** is not automatically a defect. For example, seeing API status 409 can be correct if another user just reserved that slot. Establishing a deviation requires a valid expected result and proper execution conditions.

A **failure** is an observed faulty behavior; a **defect** is the underlying flaw that may cause it. In many initial reports, we know the failure before knowing where the defect lives. State observed facts first, then put component-level hypotheses separately.

### 2.2. Discrepancies Are Not Always Product Defects

| Situation | Open a Defect Immediately? | Action to Take |
| --- | --- | --- |
| Actual differs from approved acceptance criteria; test ran validly | Grounded to open defect | Save evidence, impact, and reproduction steps |
| Expected came from unconfirmed draft docs | Not enough basis to declare defect | Clarify requirement; mark pending clarification |
| Test used wrong account or invalid preconditions | Not yet | Fix test data and re-run |
| Staging dropped connection mid-functional test | Do not log functional Fail | Log environment issue; mark test Blocked |
| UI displays wrong data while API and DB are right | Likely UI defect | Specify observation layer and evidence per layer |
| Test script read the wrong response field | Not a product defect | Investigate and fix test harness |

The rule is **never turn a tester's assumption into a requirement**. When the basis is contradictory or missing, document the gap and request confirmation from the authorized owner.

## 3. Systematic Discrepancy Analysis Process

### 3.1. Six Steps from Discovery to Initial Conclusion

1. **Preserve state:** do not delete data or immediately rerun if it erases traces. Capture timestamps, build, request IDs, and relevant state.
2. **Verify the basis:** confirm which requirement, acceptance criteria, API contract, or model defines expected; check version and approval status.
3. **Check run conditions:** were preconditions, data, permissions, initial state, config, and environment right?
4. **Reproduce under control:** replay exact steps; record frequency and influencing variables.
5. **Narrow the discrepancy:** vary one factor intentionally; compare UI/API/service/database/log layers.
6. **State bounded conclusions:** what is confirmed, what is only a hypothesis, what remains unknown, and next steps.

~~~mermaid
flowchart TD
    A["Spot abnormal observation"] --> B["Preserve evidence"]
    B --> C["Verify basis and expected"]
    C --> D{"Preconditions and environment valid?"}
    D -- "No" --> E["Fix conditions or log Blocked/Environment issue"]
    D -- "Yes" --> F["Reproduce and isolate variables"]
    F --> G["Compare UI / API / data / logs"]
    G --> H{"Differs from basis?"}
    H -- "Unclear" --> I["Gather data or request clarification"]
    H -- "Yes" --> J["Log issue/defect with evidence"]
    J --> K["Triage, resolve, retest, and regression"]
    K --> L["Update conclusion and residual risks"]
~~~

You do not follow every step mechanically in every case. When an active severe incident harms live users, notifying and mitigating impact may come first, while still preserving evidence and updating records afterward.

### 3.2. Verify Expected Before Debating Actual

Answer these questions:

- Which **requirement ID or contract** defines expected?
- Which version is it, and has it been approved?
- Which roles, states, times, and environments does expected apply to?
- Are there exceptions or exclusions?
- If two sources conflict, who holds authority to decide?

For example, a tester expects users can cancel rooms up to 60 minutes before the meeting, whereas acceptance criteria require canceling at least 120 minutes prior. You cannot file a defect just because actual rejects a request at 90 minutes. Use the authoritative baseline or resolve the conflict.

### 3.3. Verify Preconditions and Data

Before concluding, verify:

- Account has the right role and verification status.
- Room was vacant when the test began.
- Booking did not already exist or wasn't canceled from an earlier run.
- Time range, offsets, and timezones were set properly.
- Seed data, caches, and queues held no unexpected stale state.
- Feature flags, configs, migrations, and service versions matched scope.
- Test procedure didn't accidentally double-send requests or query stale data.

**Never wipe traces before saving them.** If resetting is needed to reproduce, record entity IDs and initial states first, then use an isolated dataset or controlled cleanup.

## 4. Reproducing Discrepancies and Isolating Root Causes

### 4.1. Reproducing Is More Than "Clicking Again to See If It Breaks"

Useful reproduction steps specify:

- **Starting point:** initial system and data states.
- **Account / role:** which permissions were used.
- **Inputs:** concrete values, not just "enter valid info."
- **Action sequence:** order, repetition counts, wait times, and concurrent actions.
- **Environment:** build, browser, API version, DB/schema, configs.
- **Expected and actual:** required result and observed result.
- **Frequency:** how many occurrences out of how many attempts.

Instead of "booking fails sometimes," write: "On build B, with accounts A and C, sending concurrent requests for `ROOM-7`, 09:00–10:00 on test date; 2/10 runs return two 201 responses and leave two `Confirmed` bookings." That is far more actionable to investigate.

### 4.2. Using Controlled Experiments to Vary One Factor at a Time

Suppose a new booking fails to appear in the list after the API returns 201. Try controlled checks:

| Trial | Variable Changed | What to Observe |
| --- | --- | --- |
| A | Keep request same; refresh list after waiting for async processing | Is it sync delay or caching? |
| B | Query booking API using `bookingId` from response | Does record exist while list fails to render it? |
| C | Use an account with permission to view all schedules | Is it a data-filtering permission issue? |
| D | Create a booking via an alternate flow in same environment | Is only this endpoint affected? |
| E | Compare builds before and after the change | Which version introduced the discrepancy? |

Each trial should test one hypothesis. Changing build, account, data, and environment all at once obscures which variable made the difference.

### 4.3. Comparing Layer by Layer

| Layer | What to Compare | Evidence Examples |
| --- | --- | --- |
| **UI / client** | What did the user enter, see as messages, and observe in screen state? | Screenshots/videos, browser console, network trace |
| **API / gateway** | Did request match schema and auth? Did response match contract? | Secret-redacted request/response, correlation ID |
| **Application / service** | How far did the business flow execute? | Structured logs, trace spans, event IDs |
| **Database** | Did the record commit? Is final state right? | Authorized query, transaction logs, audit records |
| **Queue / worker** | Was the background job received and processed? | Message ID, retry count, consumer lag |
| **External dependency** | What did the partner return, or what timeout/error occurred? | Sanitized response, status, timestamp |

Testers don't always have access to every layer. Request logs or help from component owners, collect only authorized data, and keep sensitive info out of public tickets.

### 4.4. Distinguishing Symptom, Proximate Cause, and Root Cause

- **Symptom:** what the user/tester sees, e.g., UI shows "Booked" yet list is empty.
- **Proximate cause:** what directly produced the symptom, e.g., UI flags success immediately upon HTTP 201.
- **Root cause:** the process or design gap allowing the flaw, e.g., response contract fails to separate "request accepted" from "transaction committed," and integration tests lacked terminal-state verification.

Root cause analysis requires cross-layer evidence and component-owner insight. Never treat "5 Whys" as mathematical proof: it guides sequential questioning, but answers still require verification.

### 4.5. Illustrative 5 Whys Example

1. **Why is the booking missing from the list?** Because the booking data wasn't committed when the list queried.
2. **Why did the response succeed before commit?** Because the handler sent the response right after enqueuing the job.
3. **Why did the UI show "Booked"?** Because the UI maps HTTP 201 to `Confirmed` status.
4. **Why was the status mapped that way?** Because contract and UI mapping didn't distinguish `Accepted`/`Pending` from `Confirmed`.
5. **Why was that distinction missed?** Because terminal-state criteria weren't agreed and integration tests never checked state transitions.

This is an **illustrative analytical hypothesis**, not a confirmed cause. Check contracts, logs, queues, commits, and tests before finalizing root causes.

## 5. Collecting and Protecting Evidence

### 5.1. Minimum Evidence Package

| Category | Details to Retain |
| --- | --- |
| **Identifiers** | Issue ID, test ID, requirement ID, run ID |
| **Versions** | Build/commit, API version, config, feature flags |
| **Timing** | Timestamps with timezone or UTC, step timestamps |
| **Conditions** | Test account/role, data, initial state |
| **Execution** | Steps, run counts, wait times, concurrency |
| **Results** | Expected, actual, status, reproduction frequency |
| **Technical traces** | Request ID, correlation ID, response, logs, traces, authorized DB state |
| **Attachments** | Screenshots, videos, reports, sanitized payloads if needed |
| **Limitations** | Unreproduced conditions, unobserved layers, missing access rights |

Not every issue needs every log type. Pick evidence **directly tied to the phenomenon** and sufficient for others to verify.

### 5.2. Evidence Must Maintain Integrity and Security

- Use test accounts and synthetic or anonymized data.
- Mask tokens, session cookies, passwords, API keys, and credentials.
- Omit personal data or sensitive content unless strictly required.
- Never attach database dumps or logs broader than authorized scope.
- Record collection time and source; preserve links to run/build.
- Avoid editing images/logs in ways that alter meaning; if cropped/redacted, state so explicitly.
- Store evidence under organizational access controls and retention policies.

A screenshot illustrates a symptom, but cannot replace responses or persisted data when the claim concerns transaction recording.

### 5.3. Separating Direct Evidence from Inference

Example:

- **Direct evidence:** response status 201 with `bookingId` `B-123`; status query at time `T` finds no `B-123`.
- **Inference:** commit may be delayed or failing.
- **Unverified:** whether the queue received the message, whether the transaction rolled back, or whether the list filters by permissions.

Reports should explicitly label **Observed**, **Suspected**, and **Unknown**. Separating these prevents turning hypotheses into "facts" during discussions.

## 6. Assessing Severity and Priority

### 6.1. Severity and Priority Are Not the Same

- **Severity:** how severe the failure's impact is on users, data, business, security, or operations.
- **Priority:** how urgently it must be resolved relative to other tasks and risks.

High-severity defects generally demand attention, yet priority also depends on release timing, exposure, workarounds, user reach, and business commitments. A low-severity flaw on the primary login page right before launch may outrank a severe flaw in an unlaunched, disabled feature.

### 6.2. Illustrative Severity Scale

Organizations define their own scales. Example:

| Level | Meaning | Example |
| --- | --- | --- |
| **S1 — Critical** | Severe risk, major data loss, critical security breach, or core system down | Unauthorized user views private schedules across the entire organization |
| **S2 — High** | Major feature broken, many users impacted, no reasonable workaround | Cannot book rooms during work hours; double bookings create collisions |
| **S3 — Medium** | Partial functionality wrong, limited scope/impact, workaround exists | Room capacity filter returns wrong results, though rooms remain searchable otherwise |
| **S4 — Low** | Minor impact, mostly cosmetic or minor inconvenience not blocking core tasks | Secondary label slightly misaligned without confusion or accessibility failure |

Never assign levels by gut feeling. Describe consequences, scope, reproducibility, and reference the team's severity policy.

### 6.3. Illustrative Priority Scale

| Level | Meaning | Example |
| --- | --- | --- |
| **P0 — Immediate** | Urgent action required; may halt release or trigger immediate mitigation | Active data leak |
| **P1 — Next / urgent** | Must fix before release milestone or in current sprint | Primary room booking flow fails on release build |
| **P2 — Planned** | Scheduled soon; workaround exists or impact is contained | Secondary filter misbehaves |
| **P3 — Backlog** | Can schedule later per capacity and impact | Minor visual misalignment on rarely visited screen |

Priority is also an illustrative convention. An issue may be reprioritized upon learning affected user counts, workarounds, release shifts, or emerging risks.

### 6.4. Examples Where Severity and Priority Diverge

| Issue | Possible Severity | Possible Priority | Rationale |
| --- | --- | --- | --- |
| Private schedule data exposed to unrelated accounts | S1 | P0/P1 | Severe consequence requiring immediate mitigation |
| Secondary button shifted 2 px on rarely used page | S4 | P3 | Low impact, does not impair tasks |
| Core booking flow broken right before launch day | S2 | P1 | Critical feature, imminent deadline |
| Legacy report wrong on rarely used internal screen | S3 | P2/P3 | Depends on user reliance and business decision |

Record severity and priority separately. Testers supply evidence and recommendations; owners or triage governance finalize fix priority.

## 7. Writing Actionable Bug Reports

### 7.1. Structure of a Good Issue Report

An issue report should contain:

1. **Title:** concrete object and faulty behavior.
2. **Context:** build, environment, version, role, and data.
3. **Basis links:** requirement, acceptance criteria, API contract, test ID.
4. **Preconditions:** required initial state.
5. **Steps to reproduce:** ordered steps with concrete inputs.
6. **Expected result:** outcome per authoritative basis.
7. **Actual result:** observed facts without mixed-in hypotheses.
8. **Reproducibility:** frequency, attempt counts, triggering conditions.
9. **Evidence:** request IDs, responses, logs, sanitized screenshots/videos.
10. **Impact:** who or which workflow is affected; workarounds if any.
11. **Severity / priority:** per team definitions, with rationale.
12. **Related items:** duplicates, test runs, changes, or incidents.

### 7.2. Weak vs. Actionable Titles

| Weak Title | Concrete Title |
| --- | --- |
| Booking broken | API returns 201 yet booking does not appear in list after async processing finishes |
| Doesn't work | `Viewer` account can cancel bookings created by other accounts |
| Time bug | `09:00 +07:00` schedule renders as `02:00 UTC` without converting to local time |
| App slow | Room search API p95 rises to 4.8 seconds at 50 virtual users on build X |
| Wrong | Retrying with identical `Idempotency-Key` creates two `Confirmed` bookings for one request |

Titles need not be long, but should tell **what is wrong and where**.

### 7.3. Complete Bug Report Example

**BUG-BOOKING-001 — API reports booking creation success yet booking does not exist after processing completes**

| Field | Illustrative Content |
| --- | --- |
| **Requirement / Test** | `BR-01`: valid booking creation must save one `Confirmed` schedule; `TC-BOOK-CREATE-01` |
| **Build / environment** | `booking-demo-X`, `staging-test`, API v1; config attached to run |
| **Account / role** | Account A, role `Employee`, synthetic data |
| **Precondition** | `ROOM-A` available 09:00–10:00; no overlapping booking |
| **Steps** | 1. Send POST to create booking. 2. Record response and `bookingId`. 3. Wait test-defined background processing window. 4. Query booking by ID and open list. |
| **Expected** | Per example contract: once complete, booking exists in `Confirmed` state; UI shows matching final state. |
| **Actual (simulated)** | Response 201 with `bookingId` `B-123`; after wait window, query finds no `B-123`; list stays empty. |
| **Frequency** | 3/10 attempts on recorded build and conditions; needs further checks |
| **Evidence** | Request/correlation IDs, masked response, timestamps, worker logs, authorized query results, screenshot |
| **Impact** | Users may believe a room is booked when no schedule was actually saved |
| **Proposed Severity / Priority** | S2/P1 if occurring on main booking flow pre-release; needs triage confirmation |
| **Suspected cause** | Response may be sent before transaction completes or worker fails to commit; unconfirmed |

The table above is a **simulated case for learning how to write reports**, not real test execution results. Keep "Suspected cause" separate from "Actual"; issue recipients should not treat hypotheses as proven conclusions.

### 7.4. Good Reports Avoid Personal Blame

Write:

- "Response 201 returned before `Confirmed` state became queryable."
- "With `Viewer` role, `DELETE` API returned 200; booking status moved to `Cancelled`."
- "Failure occurred in 3/10 runs under documented conditions."

Avoid:

- "Developer did it wrong."
- "Terrible code."
- "Previous tester missed this bug."
- "Definitely a DB bug" without evidence.

The goal of an issue report is helping the team understand and resolve **system behavior**, not judging people.

## 8. Issue Lifecycle and Tracking

### 8.1. Reference Workflow

~~~mermaid
flowchart TD
    A["New: log issue and evidence"] --> B["Triage: confirm, classify, prioritize"]
    B --> C{"Decision"}
    C -- "Valid defect" --> D["Assigned / In Progress"]
    C -- "Missing info" --> E["Need Info / Blocked"]
    C -- "Not a defect" --> F["Rejected / Not a bug"]
    C -- "Already exists" --> G["Duplicate"]
    D --> H["Fixed / Ready for retest"]
    H --> I["Retest on new build"]
    I --> J{"Result"}
    J -- "Passes" --> K["Verified / Closed"]
    J -- "Still fails" --> L["Reopened"]
    L --> D
    E --> B
~~~

Status names vary across Jira, GitHub Issues, or internal tools. What matters is everyone understands **meanings, transition conditions, and owners**.

### 8.2. Transition Conditions Must Be Clear

| Status | Meaning | Condition / Action Needed |
| --- | --- | --- |
| **New / Open** | Issue just logged | Has minimum description and assignee |
| **Triage** | Validating validity, scope, and severity | Verify expected, check duplicates, set severity/priority |
| **Need Info / Blocked** | Missing info or dependency | Document exact missing details and owner |
| **Assigned / In Progress** | Assigned for investigation/fix | Update analysis, link code changes |
| **Fixed / Ready for retest** | Fix available for verification | Record build, environment, fix scope |
| **Verified** | Tester confirms behavior passes under test conditions | Retest passed, evidence saved |
| **Closed** | Issue concluded per workflow | No remaining action or decision documented |
| **Reopened** | Discrepancy persists or regressed | Attach new evidence and run conditions |
| **Duplicate** | Matches an existing issue | Link canonical issue, retain trace |
| **Rejected / Not a bug** | Not a defect under current basis | State rationale and expected source |

Never transition **Fixed** straight to **Closed** if workflow requires tester retesting. Implementing a code change does not yet prove the system behaves properly.

### 8.3. Issue Closure Criteria

A defect can close when:

- Basis and target behavior are clear.
- Fix is included in an identified build.
- Retest under original conditions passes.
- Related regression tests pass within agreed scope.
- No unassessed side effects or linked issues remain.
- Evidence, build, and verifier are recorded.

If unable to retest because the environment is unready, keep an appropriate status like `Blocked`/`Ready for retest` with reasons—never mark `Verified`.

## 9. Retesting and Regression Testing After a Fix

### 9.1. What Question Does Retesting Answer?

**Retest (confirmation testing)** verifies whether the specific reported failure is fixed. Replay the triggering conditions documented in the bug report:

- Same data class or boundary values.
- Same initial state.
- Same action sequence.
- Fixed build and recorded configuration.
- Same confirmed oracle.

If a bug report merely says "happens sometimes" without reproduction conditions, retesting can be inconclusive. Add triggering steps or environment traces.

### 9.2. What Question Does Regression Testing Answer?

**Regression testing** searches for unintended side effects introduced by the change. After fixing the booking commit flow, check:

- Normal booking creation.
- Retrying with identical key.
- Two concurrent competing requests.
- Canceling bookings and post-cancel states.
- Lists, filters, and notifications.
- Integrations sharing the booking persistence flow.

Retesting targets the **reported failure**; regression targets **areas potentially impacted by the change**. Both complement each other.

### 9.3. Fix Verification Record Example

| Field | Value |
| --- | --- |
| Defect | `BUG-BOOKING-001` |
| Fix build | `booking-demo-Y` |
| Retest | `TC-BOOK-CREATE-01`, identical data and preconditions |
| New actual | Booking `B-123` exists and is `Confirmed` after processing finishes |
| Regression | Retries, lists, cancellations, concurrency handling |
| Result | Retest Pass; executed regression suite Passed |
| Limitations | Failover and high load not tested as out of scope |

Avoid writing "completely fixed" after running one case. Record **which scenarios passed verification** and **what limitations remain**.

## 10. Communicating Conclusions to Different Audiences

### 10.1. Different Recipients Need Different Information

| Recipient | What They Need to Know | Appropriate Presentation |
| --- | --- | --- |
| **Developer / engineer** | Reproduction steps, inputs, actuals, logs/request IDs, build, conditions | Concise technical description, concrete data, linked evidence |
| **Product owner / business** | Behavior affecting rules and users, decisions needing sign-off | Business language, quote requirements and examples |
| **Test lead / QA lead** | Test scope, defects, blocked tests, uncovered risks | Test summary, severity, coverage, and recommendations |
| **Project manager / delivery lead** | Schedule impact, dependencies, options, decisions | Milestone impact, owners, deadlines, options |
| **Operations / support** | Operational symptoms, blast radius, detection, workarounds | Trigger conditions, monitoring signals, approved workarounds |
| **Release decision-maker** | Pass/fail evidence, residual risks, choices | Brief conclusion, basis, confidence level, required decisions |

Do not blast every log to everyone. Keep full records in the issue tracker and tailor summaries to each role.

### 10.2. Structure for Communicating a Conclusion

A concise message should answer:

1. **Main conclusion:** currently passing, failing, or insufficient evidence?
2. **Scope:** which build, environment, features, and tests?
3. **Evidence:** which metrics or key issues support the conclusion?
4. **Impact:** how are users, data, business, or schedule affected?
5. **Gaps:** what remains unrun, unclear, or irreproduced?
6. **Actions / decisions:** who needs to act, by when, and who holds risk-acceptance authority?

Example:

> On build `booking-demo-X` in `staging-test`, 42/45 booking tests have outcomes: 39 Pass and 3 Fail. One failure causes the API to report creation success while the booking does not exist after processing completes; issue `BUG-BOOKING-001` is awaiting investigation. The other two relate to retries and concurrency. 3 tests are Blocked by the integration environment. Evidence is insufficient to confirm the booking flow is safe for release; we need to resolve the persistence bug, rerun retry/concurrency checks, and assess residual risks before deciding.

This statement conveys **what is known and unknown** without claiming every feature is broken or safe.

### 10.3. Resolving Disagreements Over Expected Results or Impact

- Cite the basis source and version—never argue from memory.
- Provide reproducible inputs, steps, and actuals.
- Separate business questions from technical questions.
- If expected is unclear, open a question for the owner; do not force a `Fail`.
- When severity/priority assessments differ, cite consequences, affected user counts, workarounds, and release timing.
- Document the final decision, decision-maker, and rationale to avoid repeating debates.

For example, a developer says "API returning 201 is right," while a tester says "booking wasn't saved so it's wrong." Both must inspect the contract: does 201 mean **resource created** or merely **request accepted for processing**? If the response body returns `bookingId` and status `Confirmed` yet no record exists, that discrepancy warrants investigation. If the contract only guarantees `Accepted`, the UI may be misinterpreting state; the source of truth must be reviewed.

### 10.4. Neutral and Precise Language

| Prefer Writing | Avoid Writing |
| --- | --- |
| "I observed that…" | "You broke…" |
| "Actual differs from expected at…" | "The code is obviously wrong…" |
| "Current hypothesis is…, needs checking…" | "Definitely a database issue…" |
| "Did not reproduce in 5 attempts on build…" | "The bug is gone…" |
| "Available evidence is insufficient to conclude…" | "Tests are useless…" |
| "Need rule confirmation from owner…" | "I think the system should…" |

Neutral phrasing does not downplay seriousness. It keeps the team focused on evidence and necessary action.

## 11. Test Summary: Reporting Both Results and Limitations

### 11.1. Required Content

A test summary should cover:

- **Scope:** features, requirements, risks, and out-of-scope items.
- **Build / environment:** versions, configurations, and reference data.
- **Execution:** Pass, Fail, Blocked, Not Run counts and calculation methods.
- **Defects:** issue counts by severity/priority, status, risks.
- **Coverage:** which requirements/risks have evidence; levels and environments run.
- **Limitations:** missing data, unrepresentative environments, flaky tests, unclear requirements.
- **Conclusion:** status against criteria and evaluated scope.
- **Recommendations:** next actions, owners, deadlines, or needed decisions.

### 11.2. Example of Metrics That Must Not Be Misread

Suppose 60 test cases are in scope:

| Status | Count |
| --- | ---: |
| Pass | 42 |
| Fail | 3 |
| Blocked | 8 |
| Not Run | 7 |
| Total | 60 |

You can report:

- Pass rate among cases with Pass/Fail outcomes: \(42/(42+3)=93.3\%\).
- Pass rate across total scope: \(42/60=70\%\).
- 15 cases lack Pass/Fail outcomes (8 Blocked, 7 Not Run).

These two rates use different denominators. **93.3% does not mean the system is 93.3% safe**, nor does 70% mean 70% of features work. Reports must explain denominators and unrun cases.

### 11.3. Short Test Summary Template

~~~text
Product / feature:
Build / environment:
Scope and test basis:
Total test cases:
Pass / Fail / Blocked / Not Run:
Pass rate and denominator:
Notable defects (ID, severity, priority, status):
Critical risks with evidence:
Untested risks / requirements:
Data, environment, or oracle limitations:
In-scope conclusion:
Recommendations / owner / deadline:
Decisions needed from authority:
~~~

A test summary can be concise, yet must clarify **what was verified** and **what remains uncertain**.

## 12. Tracking Issues and Quality Metrics Without Gaming Numbers

### 12.1. Useful Metrics

| Metric | Meaning | Watch Out For |
| --- | --- | --- |
| **Open defects by severity** | Unresolved defects per severity level | Don't just count totals; inspect scope and impact |
| **Defect age** | How long issues remain open | Aging issues may be neglected or blocked by dependencies |
| **Reopen rate** | Percentage of closed issues later reopened | Can signal inadequate fix/verification criteria |
| **Defect leakage** | Defects caught after a phase or post-release | Must define denominator and reporting source |
| **Mean time to triage** | Time from creation to triage classification | Fast but inaccurate triage is not improvement |
| **Retest turnaround** | Time from fix availability to retest | Depends on environment and prioritization |
| **Flaky test rate** | Percentage of tests fluctuating under equal conditions | Separate unstable tests from product race conditions |
| **Blocked test count / age** | Quantity and duration of blocked tests | Surfaces environment or decision bottlenecks |

### 12.2. Do Not Create Perverse Incentives with Metrics

Counterproductive uses of metrics:

- Setting quotas like "every tester must find 10 bugs" inflates trivial or duplicate tickets.
- Evaluating developers by assigned bug count discourages open reporting.
- Judging solely by closed issue counts pushes teams toward easy fixes over critical ones.
- Judging solely by pass rate tempts skipping hard tests or mislabeling Blocked.

Metrics should uncover trends and bottlenecks, not replace professional judgment. Combine **impact, risk, evidence quality, and context**.

## 13. Special Situations Requiring Clear Handling

### 13.1. Cannot Reproduce

If a production failure fails to reproduce on staging:

1. Gather timestamps, request/correlation IDs, build, and config from the incident.
2. Identify before/after data and state; use authorized anonymized copies.
3. Compare versions, timezones, load, queues, dependencies, and feature flags.
4. Inspect logs/traces around the incident window.
5. Recreate timing or data safely.
6. Record "unable to reproduce" with attempt counts and tested conditions; never conclude "does not exist."

An intermittent defect can still be severe. If user or data harm is indicated, partner with operational owners per incident workflows.

### 13.2. Duplicate Issues

When encountering a similar issue:

- Compare **trigger, actual behavior, build, scope, and confirmed cause**.
- If truly identical, link the duplicate to the canonical issue.
- Preserve unique context if the new ticket adds environments, frequencies, or impacts.
- Never close duplicates solely on matching titles.

Two tickets sharing "cannot book room" may stem from completely different causes and fixes.

### 13.3. "Works as Designed" or Flawed Expectations

If the team claims actual matches design:

- Ask them to point to the effective design/contract basis.
- Compare against business requirements and user goals.
- If docs conflict, raise a clarification question.
- Log "Not a bug / Requirement change" with approver sign-off.
- If requirements change, assess impact on test cases and historical outcomes.

Never use "Works as designed" to dismiss harmful behavior when the design itself warrants review.

### 13.4. Discovering a Production Incident

If testing or users uncover an issue actively harming production:

- Escalate immediately via **the organization's incident/escalation channel**.
- Prioritize user safety and impact mitigation per authorized owners.
- Record timestamps, scope, symptoms, signals, and actions taken.
- Preserve needed evidence without overstepping permissions or leaking data.
- Distinguish the **active incident** from the **defect/root-cause investigation**; they link together but aren't always the same record.
- Once stabilized, add root-cause analysis, corrective actions, and regression tests.

Testers do not alter production or send external communications without authorization. The tester's role is supplying accurate facts and collaborating per workflow.

## 14. Practice Exercise: Discrepancy Analysis and Issue Reporting

### 14.1. Scenario

A room-booking app has assumed rules:

- A room allows at most one `Confirmed` booking per time slot.
- Valid creation API returns 201 and `bookingId`.
- When two independent requests book the same room/time nearly simultaneously, only one becomes `Confirmed`; the other must receive a conflict error.
- UI displays "Booked" only when final state is `Confirmed`.

Tester observes:

- Two requests sent from two distinct accounts.
- Both responses return 201 with two different `bookingId`s.
- The schedule list then shows two `Confirmed` bookings for the same room and slot.
- Reproduces 2/5 times on staging build X.

**Tasks:**

1. Explicitly write **observation, expected, actual, and deviation**.
2. State what is known, what is a causal hypothesis, and what remains unknown.
3. List at least four details needed before or during triage.
4. Write an actionable bug report title.
5. Propose severity and priority with contextual reasoning.
6. Describe two controlled experiments to isolate the cause.
7. Write a retest case and three related regression cases.
8. Draft a short test summary for the release decision-maker.
9. If a developer claims this is merely stale staging data, what evidence confirms or refutes that claim?

### 14.2. Suggested Analysis

| Element | Suggested Content |
| --- | --- |
| **Observation** | Two independent requests received 201 with two `bookingId`s; final data shows two overlapping `Confirmed` bookings |
| **Expected** | At most one `Confirmed` booking per room and slot; competing request rejected per contract |
| **Actual** | Two `Confirmed` bookings for same room/time |
| **Deviation** | Violates no-double-booking rule |
| **Known** | Reproduces 2/5 times on build X, staging; two test accounts |
| **Suspected** | Race condition, missing constraint/transaction, or non-atomic availability check |
| **Unknown** | DB schema/constraints, transaction isolation, queue, service versions, and commit order |
| **Evidence** | Request IDs, timestamps, responses, booking records, logs/traces, and configs |

Severity might be **High** due to scheduling collisions impacting multiple users. Priority might be **Urgent** if core booking flow precedes an imminent release. Follow organizational scales and authorities; these are proposals for the hypothetical scenario.

### 14.3. Useful Controlled Experiments

- Run both requests **sequentially** with identical data to contrast against concurrency.
- Re-run with **different rooms** or non-overlapping slots to scope impact.
- Capture build, DB schema, transactions, and logs per run.
- Use a coordination tool to fire nearly simultaneous requests and log exact timing skew.
- Inspect final data after all background jobs finish.

Avoid merely increasing attempt counts without holding conditions steady, as results become hard to interpret.

### 14.4. Retest and Regression Case Examples

**Retest — `TC-BOOK-CONCURRENT-01`**

- Precondition: Room P vacant, one slot, two valid accounts.
- Steps: fire two independent nearly simultaneous requests for the same room/slot; wait for completion.
- Expected: at most one `Confirmed` booking; responses and final data conform to contract.
- Evidence: fix build, request IDs, responses, timestamps, final state.
- Result: Not Run until executed on a fixed build.

**Suggested Regression:**

1. **`TC-BOOK-SINGLE-01`:** single valid request creates a normal booking.
2. **`TC-BOOK-IDEMPOTENCY-01`:** retry with identical key/payload creates no extra booking.
3. **`TC-BOOK-OVERLAP-01`:** overlapping intervals rejected; boundary-touching intervals accepted per rules.

### 14.5. Test Summary Example

> On staging build X, the team ran 5 concurrent booking checks using two test accounts. 2/5 attempts created two `Confirmed` bookings for the same room and slot, violating confirmed capacity rules. Issue `BUG-BOOKING-CONCURRENCY` is in triage; current hypothesis is a concurrency race condition, though root cause is unconfirmed. Transaction handling, data, and DB configuration need inspection, followed by retesting on a fixed build and regression checks for single booking, retries, and overlaps. Evidence is insufficient to declare the booking flow safe for release.

### 14.6. Self-Evaluation Criteria

A strong solution:

- Separates observations from hypotheses.
- Anchors expected results to clear sources.
- Provides concrete reproduction steps with data and initial state.
- Captures investigable evidence without leaking sensitive data.
- Justifies severity and priority rather than merely applying labels.
- States scope, frequency, and gaps in conclusions.
- Defines next actions and owners.

## 15. Practical Workplace Templates

### 15.1. Issue Report Template

~~~text
Issue ID / Title:
Requirement / Acceptance Criteria / Test ID:
Build / Environment / Config:
Account / Role:
Preconditions:
Test data:
Steps to reproduce:
Expected result:
Actual result:
Frequency / Reproducibility:
Evidence (request ID, logs, screenshots, sanitized payload):
Impact / Affected users:
Severity:
Priority:
Workaround:
Suspected cause (if any; clearly labeled as hypothesis):
Unknowns / Questions:
Owner / Next action:
~~~

### 15.2. Discrepancy Analysis Log Template

~~~text
Observation:
Expected:
Source / version of expected:
Actual:
Deviation:
Preconditions verified:
Environment / build:
Reproduction attempts:
Variables changed / control cases:
Evidence collected:
Known facts:
Suspected causes:
Unknowns:
Conclusion within current evidence:
Next step / owner:
~~~

### 15.3. Conclusion Communication Template

~~~text
Key conclusion:
Build / environment / feature scope:
Critical evidence:
Defects and impact:
Test Pass / Fail / Blocked / Not Run:
Untested risks:
Limitations of conclusion:
Actions required:
Owner / deadline:
Decisions needed from authority:
~~~

## 16. Common Pitfalls in Analysis and Reporting

| Pitfall | Consequence | Better Practice |
| --- | --- | --- |
| Writing only "doesn't work" | Recipients cannot reproduce | Include preconditions, inputs, steps, expected, and actual |
| Presenting hypotheses as confirmed causes | Misleads investigation | Separate Observed, Suspected, Unknown |
| Skipping oracle checks | Opens defects based on assumptions | Verify source and version of expected results |
| Attaching only screenshots | Lacks API/data proof | Add request IDs, responses, state, and relevant logs |
| Writing "always occurs" after one attempt | Exaggerates frequency | Report occurrences over total attempts |
| Closing issues when developers say fixed | Lacks retest evidence | Mark Verified only after formal retesting |
| Confusing severity with priority | Inconsistent fix prioritization | Assess impact and urgency independently |
| Reporting only Pass count | Hides Blocked, Not Run, and risks | Disclose denominators, gaps, and builds |
| Arguing by gut feel or blaming people | Hurts collaboration, slows fixes | Use basis, evidence, and neutral language |
| Treating "cannot reproduce" as "no bug" | Misses rare or timing-sensitive defects | Log tested conditions and keep collecting data |

## 17. Summary: Sound Conclusions Trace Back to Evidence

Discrepancy analysis starts by confirming a **grounded expected result** and an **observed actual result**, then checking run conditions, reproducing, and narrowing causes. A good bug report documents symptoms with verifiable data, separates facts from hypotheses, assesses impact, and points to next actions. Good conclusion communication clarifies **what was tested, on which build, what occurred, what remains unknown, and which risks stay open**.

Keep three principles in mind:

1. **Describe before explaining:** record observations before concluding causes.
2. **Basis before judgment:** expected results must tie to authoritative, versioned sources.
3. **Evidence before decisions:** Pass, Fail, Blocked, and release readiness must reflect verified scope accurately.

The ultimate goal is not generating high ticket counts or winning arguments. The goal is helping the team understand true product behavior, manage key risks, and make responsible quality decisions.
