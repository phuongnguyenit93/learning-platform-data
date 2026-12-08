# Regression: Adding Regressions for Real Defects at the Appropriate Detection Layer

## 1. Why Should Every Real Defect Create a Layer of Protection?

When a defect is found during development, testing, UAT, or production, fixing the source code only resolves the current occurrence. Without adding an appropriate regression test, the same root cause can return during the next refactor, configuration change, dependency upgrade, or feature expansion.

A regression test is a retained test designed to catch previously broken behavior if the bug recurs. A valuable regression test must reproduce the triggering condition, verify the right outcome per requirements, and run reliably at the appropriate layer.

Within **VALIDATION_TESTING_STRATEGY**, the goal is not to create an E2E test for every defect. You must determine where the bug lies, what conditions triggered it, and which layer can catch it with suitable cost, reliability, and scope:

- A bug in a calculation rule is usually protected by a unit test.
- A bug in a component and how it manages state may need a component test.
- A bug in communication between two services needs an integration or contract test.
- A bug in API behavior may need an API/system test.
- A bug appearing only across a multi-boundary user journey may need an E2E test.

The appropriate detection layer is the layer capable of reliably reproducing the root cause or triggering condition while verifying the violated contract. Where users observe the symptom is not necessarily where all regression tests should live.

## 2. Distinguishing Detection Point, Root Cause, and Test Layer

### 2.1. Symptoms Do Not Always Point Directly to the Cause

A bug may be reported in the UI while its root cause sits in the API, database, event consumer, or business rules. For example, a user not seeing a paid appointment could result from:

- The UI failing to refresh data.
- The API filtering the wrong status.
- A worker failing to process the confirmation event.
- The transaction being saved while the event was never emitted.
- A broken state transition rule from `PAYMENT_PENDING` to `CONFIRMED`.

Adding only an E2E test checking the appointment display page might catch the symptom without pinpointing the broken boundary. Once the cause is clear, add testing at the layer capable of isolating the triggering condition.

### 2.2. Four Concepts to Record Separately

| Concept | Meaning | Example |
| --- | --- | --- |
| Detection point | Activity or environment where the bug was seen | UAT discovered paid appointments were not displayed |
| Symptom | Incorrect observable behavior | Users saw `PAYMENT_PENDING` status for too long |
| Root cause | Design or implementation flaw/condition creating the symptom | Consumer dropped events due to wrong enum mapping |
| Regression layer | Suitable test layer to protect the root cause or violated contract | Integration test for event mapping and final state |

Do not pick the regression layer solely from where the defect was reported. Trace from the symptom back to the conditions, boundaries, and violated rules.

### 2.3. Goals of a Good Regression Test

A regression test should:

- Fail when the old bug still exists.
- Pass when the bug has been fixed properly.
- Verify a meaningful contract or invariant.
- Use reproducible data and conditions.
- Not depend on execution order or other tests' data.
- Emit clear messages for diagnosing recurrence.
- Run in a suite suited to required feedback speed.

A test checking only HTTP status 200 when the bug lies in final persisted data may lack sensitivity. Conversely, asserting excessive unrelated internal details can make tests brittle under refactoring.

## 3. Workflow to Turn a Real Defect into a Regression Test

### 3.1. Step 1 — Gather Evidence and Describe the Defect

Before fixing, record:

- Affected application version, commit, or release.
- Environment and configuration.
- User role or service identity.
- Input data and initial state.
- Steps or event sequence leading to the failure.
- Expected result and actual result.
- Relevant logs, traces, request IDs, transaction IDs, or screenshots.
- Known frequency and impact scope.

The description must be specific enough for someone else to understand the triggering conditions. Avoid simply writing "sometimes cannot book appointment" when you can include time slots, payment states, callback timings, and reference IDs.

### 3.2. Step 2 — Reproduce the Defect Under Control

Reproduction confirms the symptom and rules out environmental or data artifacts. You should:

1. Use the defective version or a branch able to recreate that state.
2. Prepare data and permissions matching the failure condition.
3. Execute steps in the exact order.
4. Observe the same oracle used to recognize the bug.
5. Repeat when bugs depend on timing, concurrency, or async events.
6. Save evidence and reproduction seeds/data.

Not every defect reproduces immediately. Rare or production-only bugs may require a test harness, event simulation, restoring approved snapshots, or adding telemetry. If not yet reproducible, record confidence level and missing conditions.

### 3.3. Step 3 — Identify the Root Cause and Violated Contract

Analyze:

- Which business rule was not implemented properly?
- Which component produced the wrong result?
- Does the bug lie in logic, data, state, config, or interaction?
- Was a boundary between components violated?
- Which conditions are necessary for the bug to appear?
- Do similar cases exist on other paths?

Root causes should be stated via concrete technical conditions or rules. For example: "consumer converting `payment_status` does not recognize enum `SETTLED`" is clearer than "payment sync bug".

### 3.4. Step 4 — Select the Test Layer

Choose the lowest layer able to reliably reproduce and verify the cause. If the bug stems from component interaction, test that boundary; do not force it into a unit test by mocking away the very behavior that failed.

### 3.5. Step 5 — Write the Test Before or Alongside the Fix

When possible, write the regression test against the buggy version and confirm it fails for the right reason. Then apply the fix and confirm the test passes.

This cycle proves the test can catch the defect. If written only after fixing without running against the buggy state, double-check its data, oracle, and sensitivity.

### 3.6. Step 6 — Run Related Checks and Integrate into the Suite

After the new regression test passes:

- Run the new test independently.
- Run related tests in the same module or boundary.
- Run an appropriate suite to catch side effects.
- Verify the test runs stably on repetition.
- Link the test to the defect, requirement, or risk record if traceability exists.
- Place the test in the pipeline at the right layer for sufficiently fast feedback.

~~~mermaid
flowchart TD
    A["Real defect recorded"] --> B["Gather conditions and evidence"]
    B --> C["Reproduce symptom"]
    C --> D["Analyze root cause and violated contract"]
    D --> E["Select appropriate regression layer"]
    E --> F["Write test on buggy state"]
    F --> G{"Test catches the exact bug?"}
    G -->|"No"| H["Review data, oracle, and test layer"]
    H --> F
    G -->|"Yes"| I["Apply fix"]
    I --> J["Run test and related suite"]
    J --> K["Attach traceability and add to CI"]
~~~

## 4. Choosing the Regression Layer by Defect Nature

### 4.1. Unit Test — Bugs in Isolated Logic

Use unit tests when the cause sits inside a function, class, or rule testable independently.

Suitable for:

- Incorrect comparison conditions.
- Wrong fee or tax calculation formulas.
- Incorrect null, boundary value, or timezone handling in a function.
- Missed exception-handling branches.
- Incorrect data or enum conversion inside a module.

Example: cancellation fee is 0 when remaining time is exactly 24 hours because greater-than was used instead of greater-than-or-equal. The regression test must check just below, right at, and just above the threshold at supported time precision.

Unit tests should check the rule with specific inputs and outputs. No need to spin up UI or databases if those components are not involved in the cause.

### 4.2. Component Test — Bugs in a Component's Behavior

Use component tests when the bug lies in how a component manages state, persistence, or coordinates internal classes.

Suitable for:

- A service persisting the wrong state to the database.
- A worker mishandling messages within component boundaries.
- A repository missing a filter condition.
- A component failing to roll back when an operation fails.

Example: a booking service confirms two appointments for the same slot because availability checks and booking writes are not in a proper transaction. A component test can run the service against a real database in a container and send two concurrent requests.

### 4.3. Integration or Contract Test — Bugs at Component Boundaries

Use integration tests when the cause involves inter-component communication or how two parties interpret a contract.

Suitable for:

- Incorrect JSON field or enum mapping.
- Event schema changes not yet adopted by consumers.
- Wrong headers, auth scopes, or serialization.
- Inconsistent transactions and emitted events.
- Improper retries or idempotency between producer and consumer.

Example: producer emits `PaymentSettled`, while consumer only handles `PaymentSucceeded`. The regression test should verify the real event through the appropriate broker or contract and verify final state updates.

### 4.4. API or System Test — Bugs in Service Contracts

Use API/system tests when defects surface through service contracts or require multiple components inside a system to reproduce.

Suitable for:

- Endpoints returning wrong status codes or response schemas.
- Incorrect API authorization.
- Wrong final state or side effects across multiple modules.
- Faulty filtering, pagination, or transaction behavior in a deployed system.

Example: an API lets a tenant A user read tenant B appointments. The regression test calls the endpoint with two separate identities, verifying access is rejected per contract and record contents are not leaked.

### 4.5. E2E Test — Bugs Only Appearing in Multi-Boundary Journeys

Use E2E when the cause depends on coordination across multiple components or a user flow that lower layers cannot adequately represent.

Suitable for:

- Misaligned UI navigation, APIs, and workers.
- Lost sessions or cookies mid-journey.
- A configuration change preventing user journey completion.
- Multi-step sequences yielding wrong final state that cannot be isolated at lower layers.

Example: a user completes payment yet the UI still shows payment incomplete because redirect and callback coordinate poorly. One representative E2E test may be needed, alongside lower-layer tests for callback logic once the root cause is identified.

### 4.6. Quick Layer Selection Table

| Defect type | Typically suited layer | Oracle to check |
| --- | --- | --- |
| Wrong condition or formula | Unit | Output and boundary values |
| Wrong state inside a service | Component | Persisted state and invariants |
| Wrong schema or mapping across services | Contract/integration | Payload, schema, and consumer state |
| Persistence race condition | Component/integration | Only one valid outcome, transaction, and final data |
| Wrong authorization via API | API/system | Response, non-disclosure of data, and audit |
| Multi-step journey failure | E2E/system | User outcome and final side effects |
| Browser/device-specific rendering bug | UI/component or E2E by scope | Content, state, and behavior on platform |
| Recurring performance bug | Performance regression in suitable measurement environment | Latency, throughput, error rate, and resources |

## 5. Detection Layer Does Not Equal the Only Layer to Test

A defect may need multiple pieces of evidence if distinct risks exist:

- A unit test protecting core logic.
- An integration test protecting the contract between producer and consumer.
- A representative E2E test protecting a critical user journey.

However, do not duplicate the exact same scenario at every layer if it adds no value. Redundant similar tests increase runtime, maintenance cost, and flakiness risk.

Separate objectives:

| Layer | Question to answer |
| --- | --- |
| Unit | Does the rule compute correctly under defined conditions? |
| Component | Does the component maintain state and invariants properly? |
| Integration | Do components understand and fulfill the contract properly? |
| E2E | Can users complete the critical journey and receive the right outcome? |

If a production bug stemmed from two services being incompatible, a parser unit test protects part of the logic, yet only an integration/contract test verifies the contract between both services. Select tests by protected risk, not by layer count.

## 6. Designing Regression Tests That Catch Bugs

### 6.1. Reproducing Minimal Yet Sufficient Conditions

Create the smallest dataset able to trigger the bug while preserving necessary conditions:

- Initial state.
- Roles and permissions.
- Input data or relationships.
- Action/event sequence.
- Timing, time zone, or concurrency if applicable.
- Relevant configuration and dependency versions.

Trimming irrelevant factors keeps tests fast and easy to diagnose. Yet removing critical conditions causes the test to no longer reproduce the actual cause.

### 6.2. Defining Oracles Around the Violated Contract

The oracle must verify what the defect broke. Depending on the bug, this may be:

- Return value or error code.
- Final database state.
- Invariants across multiple records.
- Properly emitted or consumed events.
- Count of side effects executed.
- Data not leaked or modified without permission.
- User journey completed accurately.

Do not verify merely that the test no longer crashes. A defect can be "fixed" in a way that hides errors while still producing corrupt data or duplicate side effects.

### 6.3. Testing Both the Triggering Condition and Nearby Cases

A regression test focused on one exact input can miss boundary bugs. Where appropriate, add nearby cases:

- Just below, right at, and just above thresholds.
- States before and after transitions.
- Permitted and denied roles.
- Valid, duplicate, delayed, and out-of-order events.
- Normal values and extreme values.

Do not expand tests infinitely. Pick nearby cases aligned with the same rule and risk.

### 6.4. Using Specific Assertions

Insensitive example:

~~~ts
expect(response.ok).toBe(true);
~~~

If the defect involves duplicate payment recording, that assertion may still pass. A more specific oracle:

~~~ts
expect(response.status).toBe(202);
await waitForPaymentState(paymentId, "SETTLED");
expect(await countLedgerEntries(paymentId)).toBe(1);
~~~

Illustrative code snippet. Adjust status codes, final states, and record counts to your system's actual contracts.

### 6.5. Avoiding Dependence on Implementation Details

Regression tests should fail when the old bug returns, not necessarily when code is refactored while keeping contracts intact.

Prefer:

- Checking API contracts instead of unexposed private methods.
- Checking state and side effects instead of internal function call order.
- Checking access permissions and results instead of variable names or class structure.
- Using stable UI selectors by role/label instead of DOM position.

## 7. Practical Examples by Layer

### 7.1. Defect: Wrong Cancellation Fee Threshold

**Symptom:** an appointment canceled right at the 24-hour mark was charged the wrong fee.

**Root cause:** code used greater-than instead of greater-than-or-equal.

**Appropriate regression:** unit test for the fee calculation rule.

~~~ts
describe("cancellation fee boundary", () => {
  test("waives the fee at exactly 24 hours before appointment", () => {
    const now = instant("2026-05-10T10:00:00Z");
    const appointmentAt = instant("2026-05-11T10:00:00Z");

    expect(cancellationFee(now, appointmentAt)).toBe(0);
  });
});
~~~

Add cases just below and just above the threshold per system precision. No E2E is needed if the bug resides solely in the decision function without UI or integration dependencies.

### 7.2. Defect: Payment Event Not Received by Consumer

**Symptom:** transaction was paid yet the order remained pending.

**Root cause:** producer and consumer used incompatible event names or enums.

**Appropriate regression:** contract/integration test.

~~~ts
test("consumer confirms an order for a settled payment event", async () => {
  const order = await createOrderInPaymentPendingState();

  await publishPaymentEvent({
    type: "PaymentSettled",
    orderId: order.id,
    paymentId: "pay-test-42"
  });

  await waitForOrderState(order.id, "CONFIRMED");
  expect(await countPaymentRecords(order.id)).toBe(1);
});
~~~

The test must use schemas and brokers matching the protected boundary. Calling the consumer function directly with a hand-built object may fail to catch serialization or routing errors.

### 7.3. Defect: User Reads Another Tenant's Appointment

**Symptom:** a tenant A account could access appointments belonging to tenant B.

**Root cause:** API queried by appointment ID without a tenant/ownership condition.

**Appropriate regression:** API/system test with two identities and data belonging to two tenants.

~~~ts
test("user cannot read an appointment owned by another tenant", async () => {
  const tenantA = await createTenantAndUser();
  const tenantB = await createTenantAndUser();
  const appointment = await createAppointment({ tenantId: tenantB.id });

  const response = await apiAs(tenantA.user).get(
    "/appointments/" + appointment.id
  );

  expect(response.status).toBe(404);
  expect(response.body).not.toHaveProperty("customerDetails");
});
~~~

Specific status codes depend on resource-hiding policy and API contracts. The test must verify both access denial and non-disclosure of data.

### 7.4. Defect: UI Fails to Complete Journey After Redirect

**Symptom:** user completed payment successfully yet the page stayed on the payment step.

**Root cause:** callback and redirect updated state in varying orders; UI did not refresh when final state arrived late.

**Appropriate regression:** one representative E2E test for the journey, plus lower-layer tests if a specific root cause exists in callback or state updates.

The E2E test should verify:

- User initiates booking.
- Sandbox returns a successful payment result.
- Journey redirects back to the application.
- UI eventually displays confirmation.
- API or source-of-truth state confirms the appointment was properly created.

Do not check only a "Success" banner if persisted state and the actual appointment might remain unconfirmed.

## 8. Integrating Regression Tests into Pipelines

### 8.1. Running in Suites with Appropriate Speed

| Suite | Regression content | Suggested timing |
| --- | --- | --- |
| Unit/fast | Logic rules, boundary values, isolated defects | Every commit or pull request |
| Component | State and behavior within one component | Every pull request or relevant pipeline |
| Contract/integration | Schemas, APIs, databases, events, and dependencies | On boundary changes or CI schedule |
| System/API | Service contracts and system behavior | Major pull requests, candidate builds |
| E2E/smoke | High-risk business journeys | Candidate builds, staging, or suitable schedules |
| Performance/security | Non-functional regressions | Specialized pipelines, per change and schedule |

This is an organizational suggestion. Frequency must rely on duration, stability, environment cost, and risk level.

### 8.2. Avoiding Putting Every Test in the Fast Feedback Path

If a regression test requires many services and long duration, place it in the integration or E2E suite. However, if a smaller test can catch the exact cause, use that as the fast feedback layer while keeping the journey check if it protects a distinct risk.

Do not drop a regression test just because it is slow. Consider:

- Optimizing setup and data.
- Using dedicated or ephemeral environments.
- Running by change impact or tags.
- Splitting quick checks from deep checks.
- Running in parallel when tests are independent and resources isolated.

### 8.3. Tagging and Traceability

Each regression test should link to one or more details:

- Defect ID or incident ID.
- Requirement, acceptance criteria, or risk.
- Component and test layer.
- CI suite or tag.
- Owner when test maintenance is needed.

These links help teams understand why the test exists. Avoid generic names like `regression_123` lacking behavior descriptions.

## 9. Handling Unstable Regression Tests

### 9.1. Do Not Treat Retries as a Fix

If a test passes intermittently, classify the cause:

- Race conditions or async events.
- Shared data across tests.
- Uncontrolled clocks or time zones.
- Unstable dependencies or sandboxes.
- Improper timeouts.
- Oracles relying on unguaranteed timing or ordering.

Preserve the first failure, environment, and evidence. Retries help distinguish transient issues, yet must not erase the initial failure trace.

### 9.2. Fix the Test or Fix the Product?

When a new regression test fails after a change, determine:

1. Was there an approved change to the contract or requirement?
2. Did the product reintroduce the old defect?
3. Is test data still valid under the new schema?
4. Does the oracle reflect the current rule?
5. Are environments and dependencies compatible?

Do not alter expected results merely to make the pipeline green. If requirements changed, update criteria and traceability; if behavior is wrong, fix the product.

### 9.3. When May a Regression Test Be Removed?

Consider removal only when:

- The behavior is already protected at another layer with equal or better reliability.
- The test duplicates another without increasing coverage or signal.
- The feature was removed and no contract remains to protect.
- The test relied on obsolete implementation details and has been replaced.

Before removing, identify the defect/risk protected by the test and record the replacement test if any. Do not delete tests simply because they frequently turn pipelines red without investigating root causes.

## 10. Measuring Regression Suite Quality

Regression test count does not directly reflect ability to prevent recurrence. Track:

| Metric | Meaning |
| --- | --- |
| Defects with regression tests | Shows to what extent real bugs became automated checks |
| Regression tests failing before fix | Evidence tests actually catch bugs when reproducible |
| Flaky rate | Suite stability |
| Feedback time by suite | Cost of obtaining failure signals |
| Recurring defects | Signal of gaps in tests or workflows |
| Regressions by risk/component | Whether critical areas have protective layers |
| Zero-value tests | Duplicate tests, tests lacking oracles, or obsolete tests |

Do not make a single metric the goal. For example, increasing test count can bloat and duplicate the suite. Defect-with-test ratios must also be interpreted by reproducibility and risk level, not raw counts.

## 11. Regression Test Record Template for Defects

~~~text
Defect / incident ID:
Protected behavior name:
Detected version:
Environment:

Symptom:
Expected result:
Actual result:
Reproduction conditions:
- Data:
- Role:
- Initial state:
- Action/event sequence:
- Config/dependencies:

Root cause:
Violated contract or invariant:
Selected regression layer:
Rationale for layer choice:
Oracle / assertion:

Test failed on buggy version:
Result after fix:
Suite / pipeline:
Requirement or risk link:
Limitations and unprotected areas:
~~~

## 12. Checklist for Adding Regressions for Real Defects

- [ ] Defect includes symptom description, environment, and version.
- [ ] Data, roles, states, and event sequences triggering the bug are recorded.
- [ ] Bug was reproduced or inability-to-reproduce limits are clearly stated.
- [ ] Root cause and violated contract are defined specifically enough.
- [ ] Regression layer is selected by root cause and boundary to protect.
- [ ] Test uses minimal data while accurately reproducing conditions.
- [ ] Oracle checks relevant business outcomes, states, or side effects.
- [ ] Test failed on the buggy state when reproducible.
- [ ] Test passes post-fix and runs stably on repetition.
- [ ] Important boundary or nearby cases have been considered.
- [ ] Test does not depend on order, shared data, or unnecessary internal details.
- [ ] Regression test is placed in a suite/pipeline with appropriate speed.
- [ ] Test is linked to the defect, requirement, or risk.
- [ ] Risks left unprotected at other layers are documented.

Adding regressions for real defects turns experience from a failure into re-verifiable future evidence. By distinguishing symptoms from causes, choosing the right layer, confirming the test catches the bug, and placing it in the right pipeline, teams reduce recurrence without bloating test suites with redundant E2E tests.
