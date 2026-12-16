# Sufficient Detail for Others to Understand and Reproduce

> **Chapter:** Test Cases and Suites  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — building software testing foundations from distinguishing error, defect, and failure to verification, validation, testing levels, and testing types; designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage.

## 1. A Good Test Case Must Enable Others to Reproduce It

Imagine a tester recording in a test management tool:

> "Test seat hold. Do as usual. Result right."

The author may remember what they did, yet another tester does not know:
- Which account and role are needed?
- Which showtime, which seat, and what initial state?
- What actions constitute "as usual"?
- Should they check the UI message, API response, or database state?
- What does "right" mean?
- If the seat is already held by someone else, does the expected result change?

A multi-page description can also be poor if it contains every mouse click, irrelevant details, or mixes multiple objectives so executors cannot tell what needs to be concluded.

**Appropriate detail** is the level sufficient for a person of equivalent skill to understand the objective, prepare conditions, execute consistently, and evaluate results using the exact same basis — without asking the author or guessing critical rules.

A test case does not need to record every mechanical action if those actions are obvious and stable. Yet it must explicitly state conditions, data, steps, and expected results that can alter the verdict. The level of detail depends on risk, executor, test method, and system complexity.

### Learning Objectives

After this lesson, learners can:

- Explain what constitutes sufficient detail for others to understand and reproduce a test.
- Choose appropriate granularity: one primary objective, clear boundaries, and evaluable outcomes.
- Write clear preconditions, data, execution steps, and expected results.
- Distinguish steps that must be documented from mechanical details that add no value.
- Clarify oracles, environments, dependencies, timing, and initial states.
- Reduce reliance on memory, personal experience, and implicit assumptions.
- Design reproducible tests for both manual and automated execution.
- Balance reproducibility with maintainability and risk level.

## 2. What Does "Sufficient" Mean?

A test case is sufficiently detailed when the executor can answer six questions:

1. **What is being tested?** What are the objective and related requirements/risks?
2. **Where to start?** What system state, accounts, permissions, and dependencies are needed?
3. **Which data to use?** Which input values and data states matter?
4. **What to do?** Which steps must be executed to trigger the behavior?
5. **What to observe?** Where are the expected result and oracle?
6. **How to record?** Which build, environment, actual result, and evidence need saving?

If missing information causes two people to execute in two different ways and reach different conclusions, the description is usually not clear enough.

Conversely, if a test case repeats irrelevant UI details, records every generic navigation step, or contains instructions that do not affect outcomes, it can become bloated and hard to maintain.

### 2.1. Four Attributes of Appropriate Detail

| Attribute | Meaning | Self-Check Question |
|---|---|---|
| **Clear** | Wording and conditions are unambiguous. | Will others interpret it the exact same way? |
| **Executable** | Contains required setup, data, steps, and permissions. | Can someone start without asking the author? |
| **Evaluable** | Expected result and oracle can be observed/compared. | On what basis can pass/fail be determined? |
| **Reproducible** | Critical conditions are controlled or recorded. | Can others recreate the state and repeat it? |

Reproducibility does not mean every run must yield identical outcomes if the test evaluates randomized behavior or realistic load. In that case, the test must document conditions, sampling methods, and appropriate statistical criteria.

## 3. Too Vague, Too Detailed, and Just Right

Consider the objective: verify the system rejects a second customer when a seat is already validly held by a first customer.

### 3.1. Too Vague

> "Log in two accounts, hold same seat, check error."

Problems:
- Does not specify showtime and initial seat state.
- Does not state whether the first hold is still valid.
- Does not specify ordering or concurrency of the two requests.
- Does not state expected results for each customer.
- Does not check final data state.
- "Check error" is not an oracle.

### 3.2. Too Detailed Without Improving Reproducibility

> "Open browser, look at top-left corner, move mouse to account icon, click once, wait two seconds, observe screen, move mouse down..."

If button position and mechanics are unrelated to the behavior under test, these details lengthen the test and go stale quickly when the UI changes. They also fail to answer the key question: is seat state protected when two requests arrive?

### 3.3. Just Right for a Manual Test

**Objective:** verify a second customer cannot hold a seat already validly held by a first customer.

**Preconditions:**
- Build and environment recorded in execution.
- Showtime S-101 is open for sale.
- Seat A12 is AVAILABLE.
- Accounts H1 and H2 have ticket-purchasing permissions.
- No prior holds exist for A12.

**Steps:**
1. Log in as H1 and hold seat A12.
2. Confirm H1's hold was created by the server and has not expired.
3. Log in as H2 in an independent session.
4. Request to hold seat A12.
5. Check H2's response and final state of A12.

**Expected result:**
- H1 has one valid hold.
- H2 does not receive a successful hold; response matches API/UI contract.
- A12 remains linked to H1's hold and no two active holds exist.
- No unauthorized orders or side effects occur for H2.

This description is clear enough for another tester to prepare the exact same conditions and evaluate outcomes. If testing a race condition with two truly concurrent requests, design a separate test that synchronizes requests rather than using the sequential flow above to infer concurrency.

## 4. Choosing Granularity: One Case Should Test One Primary Objective

**Granularity** is the level of splitting tests into smaller or larger cases. A test case should have one primary objective and one understandable conclusion. This does not mean only one assertion is allowed; one objective may require checking multiple related consequences.

### 4.1. When a Test Is Too Large

Example of a "Complete Ticket Purchase" test containing:
- Log in.
- Search movie.
- Pick theater.
- Pick showtime.
- Pick seat.
- Apply promo code.
- Pay.
- Receive email.
- Cancel ticket.
- Refund.
- Reconcile reports.

If it fails at the refund step, it is unclear whether earlier steps passed; if data is not reset, subsequent runs may not reproduce. The test is also hard to run standalone and hard to scope for regression.

It can be split into cases:
- Search showtimes by theater/date.
- Hold available seat.
- Reject holding already sold seat.
- Apply valid promo code.
- Successful payment and ticket issuance.
- Cancel ticket per policy.
- Refund and reconciliation.

An end-to-end scenario can still be kept to test the overall journey, but do not use it to replace smaller tests at appropriate boundaries.

### 4.2. When a Test Is Too Fragmented

If every single click has its own test case, the test suite can contain hundreds of tiny cases yielding no independent conclusions. Minor UI shifts will break many tests even when business behavior is unchanged.

There is no need to split:
- Open login page.
- Enter username.
- Enter password.
- Click login button.

into four separate test cases if the sole objective is verifying valid login. These actions can be described within one test case.

### 4.3. Boundary Selection Rules

Split tests when:
- Objectives or requirements differ.
- Expected results/oracles differ.
- Required preconditions or permissions differ significantly.
- One branch can fail independently and needs separate reporting.
- Risk or execution frequency differs.
- A case needs to run standalone in a suite or pipeline.

Combine steps when:
- They are merely means to set up conditions for the same objective.
- Their individual outcomes do not need separate reporting.
- Splitting increases maintenance without improving diagnosability.
- Steps are tightly coupled and share a single oracle.

## 5. Preconditions Must Describe Required State

Preconditions define the state that must exist before the test starts. They eliminate reliance on leftover state from prior runs.

### 5.1. Preconditions Should Be Specific

Avoid:
- "User is ready."
- "Valid data."
- "System works."
- "Seats available to book."

Write instead:
- Account H1 exists, has verified email, and has role CUSTOMER.
- Showtime S-101 is open for sale, current time is within sales window.
- Seat A12 has status AVAILABLE.
- No active hold exists for A12.
- Payment sandbox can accept test transactions.
- Build 2.8.1 is deployed on staging.

### 5.2. Distinguishing Preconditions from Execution Steps

- **Preconditions:** state already present before the test begins.
- **Execution steps:** actions the tester performs during the test.
- **Expected result:** state/behavior required after the action.

For example:
- Preconditions: H1 is logged in and A12 is AVAILABLE.
- Step: H1 sends a request to hold A12.
- Expected: server creates one hold for H1, returns expiration timestamp, and updates seat status.

Do not put "log in H1" in both preconditions and steps if doing so causes contradiction. If the test verifies login, put the action in steps; otherwise, describe the login session as already prepared.

### 5.3. Preconditions Can Be Created by Shared Setup

A suite can have shared fixtures or setup scripts to create accounts, showtimes, and data. The test case must still state the conditions ensured by setup, e.g., "fixture `HOLD-AVAILABLE` created S-101/A12 in AVAILABLE state."

It is not mandatory to repeat every SQL statement or account-creation step inside each test if setup is version-controlled and repeatable. However, never simply write "use default data" when nobody knows what that default is.

## 6. Test Data Must Suffice to Recreate State

Data often determines whether a test is reproducible. "Use a valid account" is insufficient if permissions, states, history, or data relationships affect outcomes.

### 6.1. Describe Data by Key Attributes

| Attribute | Examples to Record |
|---|---|
| Identifier | customer H1, show S-101, seat A12 |
| State | AVAILABLE, HELD, SOLD, EXPIRED |
| Permissions | CUSTOMER, BOX_OFFICE, ADMIN |
| Timing | T0, expiresAt, timezone, and reference clock |
| Relationships | H1 owns hold H-100; order O-200 links payment P-300 |
| Boundary values | max ticket count, 0 amount, exact deadline timestamp |
| Uniqueness | transaction code or idempotency key |
| Dependent data | promotion, venue, showtime, inventory |

Never place real passwords, tokens, card numbers, or personal data into test cases or shared logs. Use secret stores and synthetic/policy-protected data.

### 6.2. Specific Values or Data Generation Rules?

Record specific values when:
- The test needs to reproduce a specific bug.
- Boundary values must be exact.
- Data is a fixed, managed fixture.
- Expected results depend directly on those values.

Record data generation rules when:
- Exact values do not matter.
- The system has stable factories/fixtures.
- Data is auto-generated yet must guarantee attributes.

Example: "create a CUSTOMER account with no orders" may suffice if a factory guarantees that state. Yet "send duplicate callback" must specify the exact same event ID/idempotency key and attempt count to reproduce.

### 6.3. Initial State and Cleanup

Every test needs to know:
- Is data freshly created or shared?
- Can it be reset after the test?
- Does the test have side effects like holding seats, creating orders, or sending emails?
- Can it run in parallel without data contention?
- How will cleanup failure affect subsequent tests?

Independent tests are usually better when preparing their own data or using isolated fixtures. If a test depends on a prior test, document the dependency and ensure the suite enforces order; avoid implicit dependencies.

## 7. Writing Clear Steps Without Turning Into a Mechanical Click Script

Test steps need to convey key actions or events triggering the condition. Detail level depends on method and executor.

### 7.1. Good Steps Usually Have a Verb and an Object

For example:
- "Send seat hold request for A12 using account H1."
- "Resend callback with the same event ID."
- "Query status of order O-200 via support API."
- "Use Tab key to move to confirm button and press Enter."

Avoid:
- "Do as usual."
- "Check system."
- "Perform necessary actions."
- "Run test."

### 7.2. When Must Step-by-Step Details Be Written?

Write detailed steps when:
- Sequence affects outcomes.
- Sensitive states or timings are involved.
- Executors are less familiar with the system.
- The test needs to reproduce a defect or high-risk operation.
- Multiple similar options exist that are easily confused.
- Evidence must be collected at a specific step.

Describe at a higher level when:
- Executors are experts sharing standard procedures.
- Steps are routine navigation that do not affect the oracle.
- Standard procedures are referenced by ID/version.
- The test is exploratory and the goal is observing how users navigate freely.

### 7.3. One Step Should Have One Primary Action

Avoid steps like:
> "Log in, search showtime, pick seat, pay, open email, and verify ticket."

Split into steps at milestones with observable outcomes. There is no need to split every small click, yet split at points where state transitions or critical evidence occurs.

### 7.4. Explicitly State Timing and Synchronization When They Matter

For timeout/concurrency tests:
- Use the server clock or an agreed test clock.
- State milestone `T0` and wait duration.
- Record request/event IDs.
- State how requests are sent concurrently or sequentially.
- Record criteria when timestamp equals the exact threshold.
- Do not rely on "wait a bit" if timing affects outcomes.

For example, "wait 8 minutes" may fail if the test depends on exact start time and scheduler jitter. Use a test clock/fixture if supported, or specify start mark, observation time, and tolerance.

## 8. Expected Results and Test Oracles Must Be Verifiable

Expected result is the anticipated outcome. **Test oracle** is the basis or mechanism deciding whether the actual result is correct.

### 8.1. Vague Expected Results

Avoid:
- "Displays success."
- "No error occurs."
- "Data is right."
- "System responds normally."

Write instead:
- "API returns status 409 per contract when seat is held."
- "No second hold created; database has only one active hold for seat A12."
- "Order O-200 stays PENDING until a valid payment result is received."
- "User sees message 'Processing payment' and has a status lookup link."

### 8.2. Step-by-Step Expected Results or End-of-Test?

Record per-step expectations when:
- The step is a critical checkpoint.
- Pinpointing which step failed aids isolation.
- Intermediate states need verification.
- Later steps could mask an earlier defect.

Record end-of-test expectations when:
- Prior steps are purely setup.
- Only one aggregate oracle is meaningful.
- Individual actions need no separate verdict.

In practice, both can be combined: a checkpoint for seat-hold state, then final expected outcomes for data and journey.

### 8.3. Choosing the Right Oracle

| Behavior Type | Possible Oracles |
|---|---|
| API | Contract, HTTP status, response schema, and headers. |
| Data | Constraints, record states, relationships, and invariants. |
| UI | Content, control states, focus, and messages. |
| Payment | Payment reference, amount, provider status, and reconciliation. |
| Time | Source clock, timestamp, timezone, and defined tolerance. |
| Performance | Latency/throughput thresholds, percentiles, load, and duration. |
| Business | Acceptance criteria, policies, and owner-approved rules. |

Do not use a single response code as the sole oracle if failures can leave erroneous side effects in the database or external systems.

## 9. Environments and Dependencies Must Be Recorded at the Right Level

Not every test needs every server detail. Yet conditions capable of changing outcomes must be recorded.

### 9.1. Frequently Important Environment Information

- Build/version/commit.
- Environment and config/feature flags.
- Browser/OS/device for UI tests.
- API version or contract.
- Database/schema and migration status.
- Dependencies/sandboxes/mocks.
- Locale, timezone, and clock.
- Account permissions.
- Network, concurrency, or load levels if relevant.

### 9.2. Use References Instead of Long Copying

If environments are centrally managed, tests can state:
- Environment profile: STAGING-VN-02, version 4.
- Data fixture: HOLD-AVAILABLE-v3.
- Setup procedure: SETUP-BOOKING-01.
- Contract: PAYMENT-CALLBACK-v2.

Provided the references exist, are versioned, and executors have access. A broken link or unversioned evolving document destroys reproducibility.

### 9.3. Distinguish Required Conditions from Reference-Only Info

Do not put every environmental detail into preconditions if it does not affect outcomes. For instance, theme colors are irrelevant for an API concurrency test, whereas browser/zoom matter greatly for an accessibility test.

Record enough to explain results and reproduce, without turning the test case into an inventory of the entire infrastructure.

## 10. Determinism, Independence, and Repeatability

Even a very detailed test can remain irreproducible if it relies on uncontrolled factors.

### 10.1. Sources of Nondeterminism

- Real wall-clock time and timezones.
- Random data or data ordering.
- Concurrent requests and race conditions.
- Networks, queues, and external services.
- Automatic retries.
- Shared data across tests.
- Caches or leftover state.
- Schedulers/background jobs.
- Environment resources and fluctuating load.

### 10.2. Controls

- Use fixed seeds for randomness when reproduction is needed.
- Use test clocks or clock injection for time logic.
- Create isolated fixtures with reset and cleanup.
- Use correlation IDs and event IDs for tracking.
- Synchronize concurrency with barriers/latches or appropriate mechanisms.
- Mock/stub dependencies when the goal is not testing real integration.
- When testing real dependencies, record service versions and conditions.
- Avoid fixed sleeps when observable conditions can be awaited.
- Record retry counts and the original run, not just the final attempt.

### 10.3. Independence Between Tests

An independent test:
- Can run alone or within a suite without needing another test to implicitly stage data.
- Does not depend on undeclared ordering.
- Does not corrupt data causing the next test to fail.
- Can re-run without creating uncontrolled side effects.

If dependencies are needed, describe explicitly:
- Which test/setup must run first?
- Which data or artifacts are created?
- How is setup success verified?
- How to clean up and recover if a middle step fails?

## 11. Different Detail Levels Between Manual and Automated Tests

The goal is consistent understanding of the same behavior and oracle; expression can vary by method.

### 11.1. Manual Tests

Should record:
- Role and account.
- Starting screen/conditions.
- Key actions.
- How to identify state.
- Expected result.
- How to capture evidence and reset data.

Standard procedures can be referenced for common login/navigation steps if those procedures are stable.

### 11.2. Automated Tests

Beyond objective and expected result, define:
- Fixture/setup and teardown.
- Selectors/APIs/clients or abstractions used.
- Test data/parameters.
- Wait conditions and timeouts.
- Assertions/checkpoints.
- Dependencies/mocks.
- How logs, screenshots, traces, or reports are saved on fail.
- Retry policies and how to distinguish flakiness from true failures.

For example, do not describe automation merely as "run `booking_test.py`." State what the script checks, which data fixtures, which oracle, and where results are stored.

### 11.3. Manual and Automation Can Share a Test Case

If objective, preconditions, and oracle match, both methods can reference the same test case ID with separate procedures/implementations. If automation tests only the API while manual tests the UI journey, scope and evidence differ; document or split the cases clearly.

## 12. Complete Example: Duplicate Payment Callback

### 12.1. Objective

Verify callbacks sharing the same event ID are handled idempotently, without creating duplicate transactions or tickets.

### 12.2. Test Case at Sufficient Detail

**ID:** TC-PAY-021  
**Name:** Do not create duplicate transactions or tickets when payment callback is resent  
**Objective:** Verify duplicate callback handling per payment integration contract.  
**Links:** REQ-PAY-03; RISK-PAY-02.  
**Level/type:** Integration; functional, idempotency.

**Preconditions:**
- Build with payment callback handler version recorded in execution.
- Payment sandbox/test provider ready.
- Order O-200 is in PENDING status.
- No successful payment record exists for O-200 yet.
- Event ID EVT-9001 and payment reference PAY-7001 are dedicated to this test.
- Callback is signed/authenticated per test contract.
- Data is isolated, not shared with other tests.

**Data:**
- orderId: O-200.
- eventId: EVT-9001.
- paymentReference: PAY-7001.
- amount: 250000 VND.
- currency: VND.
- eventType: PAYMENT_SUCCEEDED.

**Steps:**
1. Send valid callback with EVT-9001 for O-200.
2. Wait for processing completion per the system's observable synchronization mechanism.
3. Record response and order/payment/ticket state.
4. Resend the exact callback with the same EVT-9001 and payload.
5. Wait for completion and re-query state.
6. Compare counts of related payment, order, and ticket records.

**Expected result:**
- First callback is processed per contract; order transitions to paid state.
- Duplicate callback is handled idempotently; no second payment record or ticket is created.
- Order still has one valid payment outcome.
- Total amount and currency do not change outside approved rules.
- Response for duplicate callback conforms to contract.
- Logs/traces allow identifying the same event ID without exposing sensitive data.

**Oracle/evidence:**
- Payment callback contract.
- Order/payment/ticket state and data constraints.
- Event ID, payment reference, correlation ID.
- Secret-protected response/logs.

**Cleanup conditions:**
- Cancel or mark test data per sandbox procedure.
- Do not delete logs needed for audits.
- Reset fixtures before the next run.

### 12.3. Why Is This Detail Level Just Right?

The test stated:
- Objective and risk.
- Initial state.
- Identifying data.
- Ordered actions.
- Wait points to avoid race conditions from premature observation.
- Expected results across API and data.
- Oracle and evidence.
- Cleanup.

There is no need to describe clicking every menu in the callback-sending tool if that tool has a referenced standard procedure. If testing a race condition, a separate test sending concurrent or synchronized repeated callbacks is required.

## 13. Another Example: Testing Expired Seat Hold

**Objective:** seat is released after hold expires per server rules.

**Preconditions:**
- Test clock or time-control mechanism configured.
- Showtime S-101 is open for sale.
- A12 is currently held by H1.
- `expiresAt` is determined by server clock.
- Scheduler/expiry worker is active in the test environment.

**Steps:**
1. Confirm hold H-100 has `expiresAt` at `T0 + 8 minutes`.
2. Set test clock to a defined interval before expiration.
3. Check A12 remains held.
4. Advance clock past expiration mark via test mechanism.
5. Wait for expiry worker completion condition, not an arbitrary sleep duration.
6. Query hold and seat status.
7. Request H2 to hold A12.

**Expected result:**
- Before expiration mark, H1 still holds a valid hold.
- After expiry processing, hold H-100 transitions to the appropriate state.
- A12 returns to holdable state per rules.
- H2 can hold the seat if no other condition prevents it.
- No two active holds exist.

The test must specify which policy applies to the exact "equal to deadline" boundary. If requirements do not specify it, clarify before locking the expected result.

## 14. Adjusting Detail Level by Risk and Executor

There is no single standard length for every test case.

| Context | Recommended Detail Level | Rationale |
|---|---|---|
| Simple smoke test | Objective, build/environment, short steps, and expected result. | Few branches, fast feedback needed. |
| Stateful business test | Specific preconditions, data, steps/checkpoints, and oracle. | Easy to misread states or conditions. |
| Concurrency/payment/security test | Request/event IDs, timing, roles, dependencies, data states, and evidence. | Failures hard to reproduce, high impact. |
| Exploratory test | Charter, objective, boundaries, data, observation notes, and session evidence. | Cannot pre-list every step. |
| Automated test | Fixtures, setup/teardown, parameters, waits, assertions, dependencies, and artifacts. | Needs stability and failure diagnosability. |
| UAT/usability test | Role, neutral task, conditions, observation criteria, and logging method. | Must avoid leading participants. |

### 14.1. Higher Risk Demands Tighter Descriptions

For payment flows, access permissions, personal data, concurrency, and migrations:
- State initial state explicitly.
- Record exact data and identifiers.
- Define oracles across multiple layers if needed.
- Record timing conditions and dependencies.
- State side effects and cleanup.
- Store evidence supporting investigation.

For low-risk display tests, shorter steps can be used, though expected results still need clarity.

### 14.2. Executor Experience Does Not Replace Test Content

An expert can infer many things, yet test cases should not depend on only one person understanding them. If specialized skills are needed, record:
- Required skills or permissions.
- Referenced procedures/standards.
- Specialized tools or environments.
- How to confirm setup and expected results.

This enables someone else of equal capability to execute without asking the author.

## 15. Using References and Abstraction Without Losing Reproducibility

Reusable artifacts:
- Setup procedures.
- Fixtures/data factories.
- Test helpers.
- API contracts.
- Environment profiles.
- Standard common operations.
- Identity authentication or authorization steps.

However, references must be exact enough to locate and identify versions.

### 15.1. Good Reference

> "Create initial state using fixture HOLD-AVAILABLE-v3 per setup procedure SETUP-BOOKING-01 version 2. After setup, verify S-101/A12 has status AVAILABLE."

This reference has IDs, versions, and a setup verification step.

### 15.2. Weak References

> "Use standard data."  
> "Follow general procedure."  
> "Use environment as usual."

Without names/versions/paths or owners, these phrases rely on memory and team habits.

### 15.3. Abstraction Helps When

- An action repeats across many tests.
- Centrally maintained helpers/fixtures exist.
- Implementation details shift often while usage contracts remain stable.
- Readers still know which conditions and outcomes need verification.

Abstraction harms when it hides critical actions or prevents understanding the test independently. Write the test's distinct aspects inline and reference shared setup.

## 16. Reproducing Defects and Recording Actual Results

Well-written test cases help reproduce failures; defect reports must add actual run information.

### 16.1. Separating Test Definition and Execution Evidence

**Test definition** describes stable conditions and expected results.

**Execution evidence** records:
- Test case ID and version.
- Execution/run ID.
- Build/commit and environment.
- Actual data/fixtures.
- Executor person or automation.
- Timestamp, timezone, and correlation ID.
- Actual result, status, and artifacts.
- Related defects.

Do not edit the test definition to turn a run's actual result into the expected result. If requirements change, update the test with review and keep history.

### 16.2. When a Test Cannot Be Reproduced

If subsequent runs do not reproduce:
- Compare builds and configurations.
- Compare data and initial states.
- Compare timestamps/timezones and dependencies.
- Check retries, queues, and concurrency.
- Inspect logs/traces from the original failure.
- Determine whether the test accidentally relied on stale state.

Do not rush to close a defect merely because "cannot reproduce" on another environment. Record differences and conclusion confidence level.

### 16.3. Minimum Evidence Template

~~~text
TEST CASE ID / VERSION:
EXECUTION ID:
BUILD / COMMIT:
ENVIRONMENT / CONFIG:
DATA / FIXTURE:
PRECONDITION VERIFIED:
STEPS EXECUTED:
EXPECTED:
ACTUAL:
RESULT: PASS / FAIL / BLOCKED / NOT RUN
LOG / TRACE / SCREENSHOT / REQUEST ID:
DEFECT LINK:
LIMITATIONS / NOTES:
~~~

Evidence must obey data policies. Mask or strip tokens, secrets, card info, and unnecessary personal data.

## 17. Reviewing a Test Case Before Adoption

A reviewer does more than fix typos. They evaluate executability, conclusiveness, and maintainability.

### 17.1. Review Questions

- Does the objective have one sufficiently clear focus?
- Are the test basis and related requirements/risks stated?
- Do preconditions describe state rather than mixing in actions?
- Is data recreatable and isolated?
- Do steps have ordering and concrete verbs?
- Is the expected result observable/comparable?
- Does the oracle have an approved basis?
- Are any steps redundant or missing?
- Are dependencies and timing controlled?
- Can someone else execute without asking the author?
- On failure, can the failing step be pinpointed precisely?
- Does the test duplicate another case or bundle multiple objectives?
- Are cleanup and side effects clear?
- Is the detail level proportional to risk?

### 17.2. The "Independent Reader" Trial

A helpful review technique:
1. Pick someone of equivalent skill who did not write the test.
2. Give them the test case and stated reference documents.
3. Provide no extra verbal explanation.
4. Observe where they must guess or ask questions.
5. Compare their execution and verdict against the author's intent.
6. Revise descriptions at points causing multiple interpretations.

If the reader cannot execute due to missing permissions or environment, log it as a dependency/setup issue; do not conclude the test case was clear enough.

## 18. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Stating only general objectives | Others lack conditions and evaluation methods. | Record preconditions, data, steps, and expected results. |
| Recording every mouse click | Long, brittle tests obscuring the objective. | Record actions that alter state or affect the oracle. |
| Bundling too many behaviors | Hard to isolate failures, hard to interpret results. | Split by independent objectives and oracles. |
| Splitting every tiny action into separate tests | Fragmented suite, higher maintenance without more coverage. | Group steps serving the same objective. |
| Using "valid data" | Cannot recreate state. | Specify fixtures, attributes, roles, and key states. |
| Using "right result" | No basis for pass/fail. | State specific expected results and oracles. |
| Relying on leftover data | Results depend on execution order. | Setup/cleanup and data isolation. |
| Using arbitrary sleeps for time tests | Flaky and slow. | Use clocks/test hooks or wait for observable conditions. |
| Omitting build/environment | Cannot explain differing outcomes. | Store execution context separately. |
| Referencing unversioned documents | Changing procedures strip tests of meaning. | Use IDs/versions and verify references. |
| Only the author understands the test | Test cannot be handed over. | Conduct independent reader reviews. |

## 19. Practice Exercise

### Scenario

A current test case is written as:

> "Log in, pick seat, pay, check ticket. Result right."

The team finds customers are occasionally charged without receiving a ticket. Nobody can reproduce it because accounts, showtimes, and callbacks are shared across runs.

**Tasks:**

1. Point out the missing information.
2. Split test objectives if needed.
3. Rewrite a test case at sufficient detail for a successful payment callback.
4. State expected results and oracles across API, data, and ticket.
5. Define data/fixtures and cleanup so the test is repeatable.
6. State execution info to preserve when the test fails.

### Suggested Solution

One test case can focus on "issuing exactly one ticket after a successful payment callback."

**Preconditions:**
- Order O-501 is in PENDING state.
- No successful payment or ticket exists for O-501 yet.
- Test provider callback is authenticated.
- Payment reference PAY-501 is dedicated to this run.
- Build, environment, and fixtures recorded.

**Steps:**
1. Send `PAYMENT_SUCCEEDED` callback for O-501 with reference PAY-501 and amount matching order.
2. Wait for handler completion via observable condition.
3. Query order/payment/ticket.
4. Resend callback with same event ID if objective includes idempotency.
5. Compare states and record counts.

**Expected:**
- Order has paid status per state model.
- Exactly one valid payment record exists.
- Exactly one ticket is issued.
- Amount/currency match order and contract.
- Duplicate callback creates no duplicate records/tickets if verified.
- Event ID/correlation ID are traceable.

**Cleanup:** mark or delete sandbox data per procedure, preserve needed evidence, reset fixtures so the next run is independent.

If the objective is solely testing a successful callback, split the idempotency test into a separate case. If the objective is the entire ticket purchase journey, keep one E2E test while maintaining smaller integration tests to isolate bugs.

## 20. Detail Level and Reproducibility Checklist

### Objective and Scope
- [ ] Is the primary objective stated clearly?
- [ ] Are test basis/requirements/risks linked?
- [ ] Is granularity appropriate, neither too large nor too fragmented?
- [ ] Do executors know which verdict needs to be concluded?

### Conditions and Data
- [ ] Do preconditions describe initial state?
- [ ] Are accounts, roles, data, and dependencies specific enough?
- [ ] Do fixtures/setup have IDs/versions and verification steps?
- [ ] Are timezone, clock, concurrency, and randomness controlled when needed?
- [ ] Are cleanup and side effects clear?

### Execution and Evaluation
- [ ] Do steps have verbs, order, and necessary checkpoints?
- [ ] Are mechanical details adding no value omitted?
- [ ] Are expected results observable?
- [ ] Do oracles have clear sources and comparison methods?
- [ ] Are API, UI, data, or side effects checked proportionally to risk?
- [ ] Are build, environment, and execution ID stored?

### Maintenance and Handover
- [ ] Can a person of equivalent skill run it without asking the author?
- [ ] Are procedure/fixture references versioned and accessible?
- [ ] Is the test independent or are dependencies declared?
- [ ] Is evidence sufficient to investigate failures?
- [ ] Has the test been reviewed and assigned a maintenance owner?

## 21. Key Takeaways

**Good detail is not measured by line count.** It is measured by whether someone else can understand the objective, stage the right state, execute consistently, observe expected results, and explain the verdict. Record everything that can change outcomes: preconditions, data, permissions, order, timing, dependencies, oracles, and environment. Use managed setup/fixtures/procedures to avoid repeating unnecessary details.

An overly vague test forces executors to guess; an overly fragmented test drives up maintenance costs; a test with just enough detail enables handover, reproduction, and diagnosis. Tune the level of detail to risk, complexity, and test users, then validate with an independent reader.

Before admitting a test into a suite, ask: **"Can someone else start from the exact same conditions, execute the key steps accurately, check against the same oracle, and arrive at an explainable conclusion?"**
