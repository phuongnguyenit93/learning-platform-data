# The Role of Confirmation Testing and Recurrence Prevention

> **Chapter:** Defects and Failures  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — software testing fundamentals, from error, defect, failure to verification, validation, test case design, data and environment preparation, choosing manual or automated testing, defect management, and risk-based coverage evaluation.

## 1. What Evidence Does a “Done” Fix Require?

Imagine a ticketing platform processing callbacks from a payment gateway. When the gateway resends the **same success callback**, the system occasionally issues **two receipts** for one order. The development team patches the code and closes the ticket noting “added check condition”.

Can the testing team conclude the bug is gone?

Not yet. At minimum, verify:

- **Does the old failure still appear?** On the fixed version, resend the same callback under the exact conditions that caused the bug and inspect receipts, transaction records, and processing traces.
- **Does the fix work for important variants?** Two callbacks arriving concurrently; callbacks with different event IDs for the same order; failure mid-processing followed by retry; data that already had a prior receipt.
- **Did the change break other features?** Issuing receipts for new orders, handling failed payments, refunds, customer notifications, reconciliation, and integrations.
- **What allowed the bug to slip through earlier?** Missing uniqueness checks, missing concurrency tests, wrong partner assumptions, overly simplistic test environments, or reviews overlooking retries?
- **What evidence and controls are needed to catch similar bugs early if they recur?**

That is the dual role of post-fix testing: **confirming the specific defect is resolved** and **reducing the likelihood that the same bug or same failure mechanism returns**. The two goals are related yet distinct.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **error, defect/fault, failure**, and explain why observing a failure is insufficient to conclude root cause.
2. Distinguish **confirmation testing (retesting)** from **regression testing**, and determine when each must run.
3. Design tests that reproduce the bug pre-fix and confirm results post-fix with a clear test oracle.
4. Perform change impact analysis to select regression tests across unit, integration, system, and acceptance levels by risk.
5. Describe recurrence-prevention measures: fixing causes, adding controls, automated tests, reviews, CI, and operational observability.
6. Record evidence, defect close/reopen criteria, and the limits of a “fixed” verdict.

## 2. From Error to Failure: What Needs Fixing?

Before verifying a fix, know **what you are verifying**.

| Concept | Practical definition | Payment system example |
|---|---|---|
| **Error** — human mistake | Wrong judgment, decision, or action in analysis, design, implementation, or operations. | Engineer assumes payment callbacks arrive strictly once. |
| **Defect / fault** | Flaw in requirements, design, code, or configuration that can make the system behave wrongly. | Callback handler does not enforce one receipt per order. |
| **Failure** — wrong runtime behavior | Actual behavior fails to meet expected behavior under specific conditions. | Resending callback results in two receipts for the same order. |
| **Root cause** — identified via investigation | Underlying cause enabling the defect to form or persist; multiple causes may exist. | Missing idempotency design, missing data constraint, and missing retry tests. |
| **Corrective action** | Change addressing the cause or impact of a detected issue. | Implement idempotent handling and transaction uniqueness enforcement. |
| **Preventive action** | Improvement reducing the chance that defects of the same mechanism occur or reach users. | Add retry/concurrency test cases, async-event review checklists, CI checks. |

**Note:** An error can create a defect; a defect causes a failure only under suitable trigger conditions. Observing a failure does not instantly reveal root cause. For example, two receipts could come from duplicate callback handling, two competing consumers, an upstream service replaying notifications, or replayed legacy data. A patch aimed solely at the immediate symptom might fail to fix the actual fault mechanism.

### 2.1. Two kinds of “fixes” to distinguish

- **Symptom remediation:** manually deleting duplicate receipts, hiding rows, or retrying an operation. Such measures may be necessary to help users, yet usually do not remove the cause.
- **Fixing the cause and strengthening fault tolerance:** making duplicate callback handling produce valid state, preserve data consistency, and prevent unwanted side effects.

A robust resolution may require both historical data recovery and long-term software changes. Testing must verify **each committed outcome**, not accept “code edited” as sufficient evidence.

## 3. How Do Confirmation Testing and Regression Testing Differ?

The two terms are often confused:

**Confirmation testing** (also called *retesting*) runs checks to answer: **“Was the known defect fixed successfully?”**

**Regression testing** runs checks to answer: **“Did this change unintentionally cause failures in previously working behavior?”**

| Criterion | Confirmation testing / retest | Regression testing |
|---|---|---|
| Direct goal | Confirm the specific failure is eliminated under relevant conditions. | Detect unintended side effects of the change. |
| Starting point | Defect ID, reproduction steps, expected/actual, and fix. | Change analysis, dependency scope, related features, and regression risk. |
| Typical test | Resend duplicate callback to an order that previously generated two receipts. | Normal payments, failed payments, ticket issuance, refunds, reconciliation, retries. |
| Evaluation conditions | Must know pre-fix failure, have reproducible steps, and reliable expected result. | Must know behaviors to preserve and cover areas likely affected. |
| Expected outcome | Previously failing test now passes on fix build without oracle violations. | Related features continue meeting requirements after the change. |
| If it fails | Old defect unresolved or fix incomplete; typically reopen or add defect per team policy. | May expose a new defect caused by the fix; log, investigate, and link to the change. |

Example: After fixing `BUG-104` “duplicate callback creates two receipts”, rerunning `PAY-RETRY-01` is **confirmation**. Running `PAY-SUCCESS-02` to confirm new paid orders still issue receipts and `PAY-FAIL-03` to confirm failed payments do not issue receipts is **regression**.

A single test can serve **multiple roles by context**. After using `PAY-RETRY-01` to confirm today’s bug fix, the team places it into the automated regression suite to block the same failure from returning in future changes. The goal of the run determines the label; two completely separate suites are not mandatory.

### 3.1. “Retesting” does not mean “rerun everything”

- Retesting focuses on the fixed defect and key variants needed to prove the fix is robust.
- Regression focuses on potential impact, selected by change area and risk level; occasionally running the full suite if cost and risk justify it.
- A **smoke test** quickly checks core functions to verify a build is testable; a passing smoke test never replaces detailed retesting or targeted regression.
- **Verification** checks the fix against requirements/design; **validation** confirms post-fix behavior still fits real user needs. Retest and regression can provide evidence for both lenses.

## 4. Lifecycle of a Defect After Detection

```mermaid
flowchart TD
    A["Observe failure, log defect"] --> B["Triage: impact, priority, owner"]
    B --> C["Reproduce and investigate cause"]
    C --> D["Propose/fix code, data, or config"]
    D --> E["New build, prepare data/environment"]
    E --> F["Confirmation: rerun bug-triggering conditions"]
    F --> G{"Old failure gone?"}
    G -->|No| H["Reopen defect; add evidence"]
    H --> C
    G -->|Yes| I["Regression across affected areas"]
    I --> J{"Any side effects?"}
    J -->|Yes| K["Log new defect/link change; resolve"]
    K --> C
    J -->|No| L["Assess coverage, limits, residual risk"]
    L --> M["Close defect per criteria; update tests/CI and monitor"]
```

This diagram illustrates a common flow; teams need not use identical status names. A defect may pass through `New → Triaged → In Progress → Fixed/Ready for QA → Verified → Closed`, or become `Reopened` if verification fails. **A “Fixed” status set by the author is not synonymous with “Verified”**; and “Closed” means only that team closure criteria were met, not a guarantee the system holds no similar defects.

### 4.1. When is there enough information to start fixing?

A helpful defect report typically includes:

| Element | Example content |
|---|---|
| ID, title | `BUG-104`: Duplicate success callback leads to issuing two receipts for one order. |
| Version/environment | Build `v2.1.0-rc1`, staging; sandbox payment gateway, test database. |
| Preconditions | Order `ORD-TEST-104` has no receipt yet, event confirmed successful. |
| Reproduction steps | Send same callback twice sequentially or nearly simultaneously. |
| Expected result | At most one valid receipt per order per business rules. |
| Actual result | Two receipt records created with two different receipt IDs. |
| Evidence | Request IDs, timestamps, traces, reconciliation query; sensitive data redacted. |
| Impact | May send duplicate user notifications and break reconciliation. |
| Severity/priority | Assess impact level and urgency separately with justification. |

This is a **hypothetical example**. Two receipts do not automatically prove the customer was charged twice; confirming financial impact requires reconciling actual charge command history. Separating *what was observed* from *what was inferred* prevents fixing the wrong cause.

## 5. Designing Reliable Confirmation Tests

### Step 1: Capture pre-fix behavior

A **baseline** is needed to prove the test genuinely catches the bug:

1. Record the buggy version, configuration, data, and reproduction steps.
2. Define expected results from business rules, never treating current behavior as “right”.
3. Save actual results, logs, and related transaction IDs; redact secrets and personal data.
4. Check reproduction stability; if the bug triggers only under concurrency contention, control timing and record attempt counts.

For unstable defects, investigation can still proceed via logs and monitoring, yet **you cannot claim “definitely fixed” merely because one run showed no failure**.

### Step 2: Define the test oracle

A **test oracle** is the basis for deciding right vs. wrong: requirements, business rules, data invariants, reference models, or independent reconciliation.

In the callback example:

- A successfully paid order has **at most one primary receipt** per the example rule.
- Duplicate callbacks do not increase receipt counts, ticket counts, or charge requests.
- Event-processing records and business state updates remain consistent even if mid-flight errors occur.
- Invalid or non-succeeded payment callbacks create no receipt.

Checking only HTTP status `200` is weak: the API can return 200 while the database creates duplicate records. Checking only receipt count is also insufficient if the system fired two external charge requests. **Pick oracles covering required side effects**, aligned with the scope of the tested flow.

### Step 3: Create controllable data and environment

- Create dedicated test orders and clean up afterward to avoid cross-test pollution.
- Use traceable event IDs, order IDs, payment statuses, and receipt counts.
- Note sandbox vs. real partner, database type, queue mechanism, retries, and consumer count.
- For concurrency tests, use synchronization/barriers or load drivers to make requests collide at critical points.
- Verify the build containing the fix is actually running; record commit/build and feature flags.
- Never place real card data, live tokens, or sensitive logs in shared reports.

### Step 4: Rerun the exact failure, then expand to key variants

| Test ID | Data/scenario | Expected result |
|---|---|---|
| `PAY-RETRY-01` | Send **same success event ID** twice, sequentially. | One receipt; no duplicate side effects. |
| `PAY-RETRY-02` | Two callbacks with **different event IDs** confirming the same order. | Do not create second receipt if rule allows only one. |
| `PAY-RACE-03` | Two duplicate callbacks arrive **concurrently** at two consumers. | Invariant holds; two receipts are not created. |
| `PAY-RECOVERY-04` | Persistence fails before commit, then callback is resent. | Valid processing not lost, no half-written state saved. |
| `PAY-STATE-05` | Failed or unconfirmed payment callback. | No success receipt issued. |
| `PAY-SEC-06` | Callback fails authentication/signature per integration protocol. | Reject business processing; no receipt. |
| `PAY-NEW-07` | Another order receives a valid callback. | Receipt created properly for that order, not wrongly blocked. |

Teams need not build all tests immediately, yet must understand the **risk of untested cases** and the rationale for choices. A test resending duplicate callbacks sequentially can pass even when a **race condition** remains if two callbacks run concurrently.

### Step 5: Compare before and after using the same criteria

| Detail | Before fix `rc1` | After fix `rc2` |
|---|---|---|
| Test | `PAY-RETRY-01` | `PAY-RETRY-01` |
| Data/conditions | Same success event sent twice | Equivalent recreated data, same conditions |
| Expected | 1 receipt | 1 receipt |
| Actual | 2 receipts | 1 receipt |
| Result | **Fail**, failure observed | **Pass** on fixed build |
| Evidence | Logs, reconciliation record, and request IDs pre-fix | Logs, reconciliation record, and request IDs post-fix |

This table is **illustrative**. Passing on `rc2` confirms failure `PAY-RETRY-01` no longer occurs under those conditions. To conclude the fix resolves the underlying cause, check retry variants, concurrency, and related regressions too.

### Step 6: Record verdict and defect decision

A confirmation case should be marked:

- **Pass:** actual matches expected on the right build and conditions; attach evidence.
- **Fail:** failure still reproduces or wrong behavior appears; record steps, logs, link defect, and transition status per process.
- **Blocked:** cannot test due to environment/dependency; never implicitly assume fixed.
- **Not run:** not executed; state risk level and plan.

When failing post-fix, **reopen the old defect** if it is the exact unresolved issue. If a distinct new failure surfaces (e.g., fix blocks valid payments too), file a new defect linked to the change or original bug. Specific rules depend on the tracking workflow, yet history and traceability must remain intact.

## 6. Technical Example: Fixing Non-Idempotent Callback Handling

### 6.1. Risky implementation

The Python snippet below only illustrates the mechanism, not a complete payment system:

```python
def on_payment_success(event, receipt_repository):
    # Called whenever a success callback arrives.
    receipt_repository.create(
        order_id=event.order_id,
        payment_id=event.payment_id,
    )
```

If the payment gateway resends the same event, the function creates an extra receipt. Asking “the partner not to send duplicates” does not solve it because asynchronous delivery protocols use retries; duplicate handling must be designed in when the integration contract permits retries.

An initial fix might check before creating:

```python
def on_payment_success(event, receipt_repository):
    if not receipt_repository.exists(order_id=event.order_id):
        receipt_repository.create(
            order_id=event.order_id,
            payment_id=event.payment_id,
        )
```

This handles **sequential** cases, yet two consumers can both see `exists == False` and both call `create`. This is a **check-then-act race**. Sequential confirmation testing can stay green while concurrency duplication risk remains.

### 6.2. Stricter control design

A common pattern places a **unique constraint in the datastore** and updates inside an **atomic transaction**. For the illustrative rule “at most one primary receipt per order”:

```sql
-- PostgreSQL example; table/column names are illustrative only.
CREATE UNIQUE INDEX uq_receipt_order_id
ON receipts (order_id);

-- Inside a transaction, insert receipt only if absent.
BEGIN;

INSERT INTO receipts (order_id, payment_id)
VALUES (:order_id, :payment_id)
ON CONFLICT (order_id) DO NOTHING;

COMMIT;
```

In a real implementation, verify event validity, signatures, payment status, order–transaction relationships, error handling, event ordering, and related side effects. Recording processed events and transitioning order states also need consistency mechanisms. **A unique constraint on the receipts table does not by itself guarantee external charge calls or notifications happen only once.** Those side effects require idempotency/transactional outbox designs or equivalent mechanisms with dedicated tests.

### 6.3. Integration tests checking persistent state

Illustrative Python test skeleton using a test repository:

```python
def test_same_callback_twice_creates_one_receipt(
    payment_handler, receipt_repository, event_factory
):
    event = event_factory(
        event_id="evt-repeat-104",
        order_id="ORD-104",
        payment_id="PAY-104",
        status="succeeded",
    )

    payment_handler.handle(event)
    payment_handler.handle(event)

    receipts = receipt_repository.find_by_order_id("ORD-104")
    assert len(receipts) == 1
    assert receipts[0].payment_id == "PAY-104"
```

This is an **example skeleton**, assuming fixtures and repositories exist in the project. To test external side effects beyond the DB, use appropriate fakes/spies or an integration environment capable of reconciling and asserting meaningful execution counts.

Concurrency tests must control execution schedules enough to hit the contention window, e.g.:

```text
Setup:
  - One valid order exists with no receipt yet.
  - Two independent workers/consumers can receive the same event.

Execution:
  - Start both consumers and hold both right before receipt creation.
  - Release both simultaneously.
  - Wait for both to finish and query persistent state.

Oracle:
  - At most one valid receipt exists for the order.
  - No duplicate records/transactions/business outputs appear.
  - System reports processing or retry status per rules.

Save evidence:
  - Build/commit, worker IDs, timestamps, request IDs,
    run outputs, logs, and reconciliation data.
```

Running many times raises chances of observing concurrency bugs, yet **never proves absolute correctness**. Combine inspecting consistency mechanisms, verifying database constraints, testing under representative load, and production monitoring.

## 7. Selecting Regression Tests via Change Impact Analysis

After fixing `BUG-104`, the next question is: **“Which behaviors might have been affected?”**

A small edit to a shared function can ripple across multiple flows. Do not pick regression tests solely by how many files changed or run only unit tests for that function.

### 7.1. Mapping impact

Analyze at least four layers:

1. **Direct changes:** callback handler, database queries, unique constraints, retry configuration.
2. **Callers and data paths:** event ingestion service, queues, ticket issuance, notifications, order state.
3. **Dependencies and integrations:** sandbox payment gateway, reconciliation service, email system, data warehouse, transaction history.
4. **Business invariants and non-functional requirements:** single receipt, no lost valid events, acceptable performance under heavy callbacks, callback authorization and authentication.

```mermaid
flowchart LR
    A["Callback handler fix"] --> B["Receipts / order state"]
    A --> C["Event logging / retries"]
    A --> D["Database / transactions"]
    B --> E["Ticket issuance / notifications"]
    B --> F["Reconciliation / refunds"]
    C --> G["Duplicate / concurrent delivery"]
    D --> H["Load, locking, and recovery faults"]
```

These branches suggest **potential impact zones**, not a claim that every implementation has those exact services.

### 7.2. Regression test selection matrix

| Impact area | Failure the fix could introduce | Suitable test level/type | Illustrative priority |
|---|---|---|---|
| Success event handling | Valid events wrongly blocked, no receipt issued. | Unit, integration: valid event on new order. | Very high |
| Retries and duplicates | Events lost on mid-flight error or duplicates created. | Integration: retry after crash, duplicate event ID, concurrency. | Very high |
| Order status sync | Receipt created yet order stays pending. | Integration/system: state and record consistency. | High |
| Ticket issuance & notifications | Receipt right yet two tickets or two unwanted emails sent. | System/end-to-end: check final outcomes and side effects. | High |
| Failed/cancelled payments | Fix treats unsuccessful callbacks like success. | Unit/integration: state and receipt-creation eligibility. | High |
| Refunds, reconciliation | Downstream flows fail to locate receipt or reconcile wrongly. | Integration/acceptance: critical business scenarios. | High |
| Performance under load | New locks or transactions cause contention, timeouts, deadlocks. | Performance/concurrency: measure latency, throughput, errors. | Per expected load |
| Event authentication | Invalid callbacks still enter write path. | Security/integration: signatures, permissions, invalid replays. | High |

Prioritization should weigh **the likelihood the change touches that flow, consequences if it breaks, and strength of existing evidence**. “Very high” in the table is an exercise ranking, not a replacement for real-system risk evaluation.

### 7.3. Regression need not be automated-only

- **Automated unit tests** run fast to verify conditions, state transitions, and small invariants.
- **Integration tests** verify transactions, services, queues, and component contracts, where many retry and concurrency defects surface.
- **System/end-to-end tests** check user journeys and effects across services.
- **Acceptance tests** confirm key business outcomes still meet real needs.
- **Manual/exploratory testing** helps when changes can affect notifications, error handling, or experiences beyond scripted scenarios.
- **Performance/security/resilience testing** is needed when changes touch load, access, network errors, recovery, or sensitive data.

A regression suite should balance **feedback speed** against **untested risk**. A small suite per commit and a broader suite pre-release or on schedule is a common model; exact cadence depends on cost and product criticality.

## 8. Multi-Layered Recurrence Prevention

**Confirmation testing** verifies the fix for a specific defect. **Regression testing** detects side effects and catches old bugs on future changes. Yet to **durably reduce recurrence probability**, adding a single test is rarely enough.

### 8.1. Five layers of prevention

| Layer | Question | Example actions |
|---|---|---|
| **Design and requirements** | Do requirements specify behavior for duplicate, out-of-order, or timed-out events? | Add idempotency rules, invariants, and acceptance criteria. |
| **Implementation and data** | Are controls fault-tolerant even when two workers run concurrently? | Unique constraints, atomic transactions, state machines, outbox pattern where needed. |
| **Testing and test data** | Do tests catch recurrence conditions on the fix and future builds? | Add retry cases, concurrency tests, fault injection, reconciliation datasets. |
| **Quality process** | Do reviews, CI, and merge rules catch skipped controls or missing tests? | Code review checklist for async handling, require relevant tests on PRs. |
| **Observability and response** | If a failure escapes to production, can we detect early and limit harm? | Duplicate-receipt alerts, automated reconciliation, response runbooks, on-call rotation. |

No single layer offers an absolute guarantee. Combining layers raises prevention, detection, and recovery strength.

### 8.2. Root cause analysis without finger-pointing

Post-incident, teams can use **5 Whys**, fishbone diagrams, or timeline analysis to uncover technical and process causes. Example:

| Question | Hypothesis needing verification |
|---|---|
| Why were there two receipts? | Two callback runs both created records. |
| Why could both runs create records? | No suitable uniqueness/atomic control existed. |
| Why was the control missing? | Design assumed each callback was delivered once. |
| Why wasn’t that assumption caught? | Requirements or integration contract lacked clarity on retries/at-least-once delivery. |
| Why didn’t tests block it? | Suite tested only happy paths, lacking duplicate/concurrent callback tests. |

These rows are **illustrative hypotheses**, not pre-baked conclusions. Cross-check code, logs, docs, and speak with stakeholders. Real incidents often have branching causes; stopping at “developer was careless” rarely produces strong preventive controls.

### 8.3. Turning causes into measurable actions

| Investigation finding | Corrective/preventive action | Required evidence |
|---|---|---|
| Missing atomicity on receipt creation | Enforce data constraint and suitable transaction. | Unit/integration tests, concurrency tests, DB reconciliation. |
| Tests lacked retry scenarios | Add automated tests and reproduction data. | Test fails on buggy version, passes on fix; CI runs on relevant changes. |
| Integration didn’t document duplicate delivery | Update contract, requirements, and design checklists. | Recorded review; verifiable acceptance criteria. |
| No duplicate-receipt alerting | Build reconciliation query/metric, alerts, and runbook. | Alert tested with synthetic data and response drill. |
| Missing regression impact assessment | Establish checklist selecting tests by dependency and risk. | PR shows impact analysis and corresponding test results. |

Every action needs **an owner, completion criteria, and effectiveness verification**. Simply filing a “prevent recurrence” ticket without acceptance criteria makes improvement hard to verify.

## 9. Turning Reproducers into a CI “Safety Net”

A valuable preventive step is keeping the test that exposed a defect and turning it into a regularly executed regression test.

### 9.1. From defect report to automated test

Practical workflow:

1. **Extract the invariant rule:** e.g., “no more than one primary receipt per order”.
2. **Write a test that fails on the buggy version** or document baseline logs if hard to reproduce.
3. **Fix the cause**, ensuring the test passes on the fixed build.
4. **Add boundary cases and variants** directly tied to the fault mechanism.
5. **Place tests at suitable levels:** fast unit tests for logic; integration for persistent state and transactions; select end-to-end tests for critical journeys.
6. **Run in CI on relevant changes**, store results by commit/build, and investigate flaky tests.
7. **Monitor production signals** for scenarios impossible to simulate fully pre-release.

Putting a test in CI is **not enough** if it is frequently skipped, has wrong assertions, depends on other tests’ data, or has flakiness ignored. Tests should be independent, repeatable, easy to diagnose on failure, and tied to a clear risk.

### 9.2. Designing tests to avoid “false greens”

| Testing flaw | Why is it dangerous? | How to mitigate |
|---|---|---|
| Asserting only HTTP `200` | Ignores final data/state. | Verify DB or business output against a reliable oracle. |
| Test fails to trigger fault condition | Concurrency test may accidentally run sequentially. | Coordinate execution schedules, verify consistency controls. |
| Reusing data from other tests | Test passes because receipt already exists or state leaked. | Create isolated data, reset/clean env, enforce isolation. |
| Mocks mask key behavior | Mocks don’t replicate real retries/transactions. | Keep representative integration tests alongside unit tests. |
| Test skipped or optional-only | Later edits can break logic silently in pipelines. | Track skipped tests, define mandatory suites by risk. |
| Flaky test “rerun until green” | Hides real failures, erodes report trust. | Investigate non-determinism, retain history, fix unstable tests. |
| Keeping happy-path tests only | Leaves past bug-triggering conditions unprotected. | Add retries, invalid states, boundaries, dependency failures. |

### 9.3. Manual tests also contribute to prevention

Not every bug can or should be automated immediately. For UI or cross-team workflow defects, manual testing catches confusing responses or unspecified behavior. Still, document:

- Initial conditions, data, and steps.
- Expected/actual and evidence.
- Assessment of variants/risks beyond the script.
- Conditions needed to automate stable parts later.

Reliability stems from **observation quality and traceability**, not solely from whether a tool executes automatically.

## 10. Evidence Required Before Closing a Defect

A thoroughly verified defect ticket typically includes:

| Field | Example record |
|---|---|
| Defect | `BUG-104` — duplicate callback issues two receipts. |
| Cause/resolution | Race condition analysis; fix adds consistency control and unique constraint. |
| Verified build | `v2.1.0-rc2`, reference commit, relevant config. |
| Environment | Staging with production-equivalent DB constraints; mocked parts documented. |
| Confirmation | `PAY-RETRY-01` passes; actual one receipt after two callbacks. |
| Variants | `PAY-RETRY-02`, `PAY-RACE-03`, `PAY-RECOVERY-04` and corresponding statuses. |
| Regression | List of related tests run, results, and unrun/blocked tests. |
| Evidence | Links to logs/traces, reconciliation table, test reports, timestamps. |
| Residual risk | Peak projected load not yet tested; test or mitigation plan. |
| Decision | QA verifies per criteria; product owner/release authority assesses release if needed. |

### 10.1. Suggested defect-closing criteria

1. Evidence exists for the **original failure condition**, or clear justification if non-reproducible.
2. Verified on a build containing the fix, with an identifiable oracle and suitable conditions.
3. High-risk variants of the same mechanism are handled or remaining gaps are explicitly noted.
4. Relevant regression finished within chosen scope; new findings handled properly.
5. Plan exists for data/state affected prior to the fix if needed.
6. Preventive tests/controls and owners are documented.
7. All **testing limitations** and unverified risks are transparent to decision makers.

Closing a defect per workflow is a work-tracking decision. **It does not prove the system has zero bugs left**, nor does it automatically qualify the entire product for release.

### 10.2. When to reopen?

- Old failure still occurs on the fixed build under supported conditions.
- Fix addresses one path yet misses a variant with the same cause (e.g., sequential passes while concurrent fails).
- Same mechanism recurs after configuration or deployment changes.

If investigation reveals the new failure stems from an independent cause, file a new ticket and **link** it to the original bug or offending commit. Never delete or edit history just to turn a failed test green.

## 11. Evaluating Recurrence Prevention Effectiveness

Measuring only “how many bugs were closed” misses whether test quality and controls actually improved. Use a **complementary signal set**.

| Metric/signal | What to observe | Limitation |
|---|---|---|
| **Defect reopen rate** | Defects marked fixed/verified yet reopened in a period, divided by the relevant defect pool. | Depends on status rules and classification; never blame individuals. |
| **Defect escape/production defects** | Defects found post-release, grouped by impact and origin. | Influenced by usage volume, observability, and reporting speed. |
| **Repeat occurrence** | Same failure/mechanism appearing in another version or component. | Must define “same mechanism”; similar symptoms don’t guarantee same cause. |
| **Risk-based coverage** | Do high-priority scenarios have suitable tests and execution results? | Test counts alone do not reflect oracle quality or test conditions. |
| **Test stability** | Are key tests flaky, skipped, or environment-dependent? | “Mostly green” can still miss undefined scenarios. |
| **Control effectiveness** | Evidence of testing limits, rollbacks, alerts, reconciliation, and recovery? | Testing outside production has extrapolation limits. |
| **Time to detect and resolve** | Duration from failure to detection, analysis, fix, and verification? | Speed metrics cannot replace impact evaluation. |

For instance, reopen rate in a period may be computed as **reopened defects / defects marked fixed in the period with sufficient follow-up window**, explicitly stating denominator, time frame, and rules for older tickets. Do not treat small or inconsistent samples as hard conclusions.

Teams should track trends over multiple periods alongside reviewing bug report quality, test environments, and real-world impact. **The goal is learning and systemic improvement**, not using raw counts to rate individual performance.

## 12. Limits: Testing Cannot Guarantee “Never Recurs”

Even when confirmation and regression pass, sources of uncertainty remain:

- You cannot test every input, event order, load level, fault point, and data state.
- Concurrency/distributed bugs can depend on very rare schedules; a few green runs do not prove no race conditions remain.
- Mocks and sandboxes can differ from live payment gateways or real dependencies.
- Config, database migrations, library versions, time, and data can change after the run.
- A fix right for current requirements may fail future business rule changes.
- An automated test may carry a weak oracle, get skipped, or lose value as the implementation evolves.

Therefore, say: **“The defect is confirmed fixed under specified test conditions, related regression passed, and limitations and residual risks are documented.”** Do not say: “The bug is permanently eliminated in all scenarios.”

To reduce impact if an incident recurs, maintain **production monitoring** such as counting duplicate receipts per order, anomaly data checks, queue error alerts, feature kill switches, and reconciliation/recovery procedures. Detection controls must be tested and have response owners; building dashboards without actionable responses is not a safeguard.

## 13. Scenario Exercise: Is the Authorization Fix Enough?

A reporting system lets users download reports by workgroup. Testing reveals an account in Group A can occasionally access a download URL belonging to Group B. Developers patch the API by checking `groupId` in the token and mark it `Fixed`.

During verification:

- Test `AUTH-01`: Group A member cannot download Group B report via main endpoint — **pass**.
- Test `AUTH-02`: Group A member can download Group A report — **pass**.
- Test `AUTH-03`: accessing a cached direct download link — **not run**.
- Test `AUTH-04`: stale token after user switches groups — **blocked** because the environment cannot simulate group membership changes.
- No information exists regarding report export paths via batch jobs.

**Practice questions:**

1. Which test is confirmation and which is regression? Why?
2. Can we close the defect and release immediately simply because the first two tests passed?
3. What tests, evidence, and preventive measures should be added?

**Reference analysis:**

1. `AUTH-01` is confirmation for the known unauthorized-access case. `AUTH-02` is regression verifying legitimate members retain functionality. `AUTH-03` and `AUTH-04` are variants directly tied to security and change impact.
2. Not enough to conclude the whole authorization surface is safe. Cached access has not run, stale tokens are blocked, and batch job export paths have no evidence. An authorization failure risks data exposure, so evaluate risk by impact rather than counting passes.
3. Add API/integration and end-to-end tests across cache, direct download links, expired/revoked tokens, and batch job authorization; enforce authorization controls at data read points or appropriate protective layers, log access, and set alerts. Design automated regression tests for the role–resource matrix and document release conditions for decision makers.

The key takeaway is that **confirming one path is fixed does not mean every path sharing the same risk is protected**.

## 14. Practical Checklist for Every Defect Fix

### Before fixing

- [ ] Defect has an ID, impact description, and clear expected/actual.
- [ ] Recorded build, environment, data, steps, logs, and reproduction status.
- [ ] Known basis for judging right/wrong (test oracle) and side effects to check.
- [ ] Investigated cause hypotheses, separating symptoms from fault mechanisms.

### When a fix is ready

- [ ] Verified exact build/commit containing the change and related config.
- [ ] Retested original case under equivalent conditions; recorded before/after evidence.
- [ ] Tested high-risk variants such as concurrency, retries, error states, and boundaries when relevant.
- [ ] Analyzed change impact and selected regression at suitable test levels/types.
- [ ] All failed, blocked, and not-run tests recorded transparently and handled by risk.

### To prevent recurrence

- [ ] Automated test or reusable check exists for the known bug where appropriate.
- [ ] Verified the test truly catches the failure, not merely “green” from a weak oracle.
- [ ] Verified code/data/design controls address the intended cause.
- [ ] Reviewed requirements, reviews, CI, test data, and environment to prevent similar bug classes.
- [ ] Defined monitoring/reconciliation/response for risks hard to eliminate pre-production.
- [ ] Defect closed only per criteria with documented residual risks/limitations.

## 15. Remember

**Confirmation testing** answers whether a known failure is resolved on the new build under appropriate conditions. **Regression testing** detects unintended behaviors affected by the change. **Recurrence prevention** combines fixing causes, building controls, placing failure scenarios into trustworthy test suites, improving development processes, and monitoring live systems post-release.

A `Fixed` ticket cannot substitute for `Verified` evidence; a `Pass` test does not mean every variant is safe. Always ask: **“Under what conditions is the initial failure gone, how far has the change zone been tested, and what mechanisms will detect or prevent similar issues going forward?”**
