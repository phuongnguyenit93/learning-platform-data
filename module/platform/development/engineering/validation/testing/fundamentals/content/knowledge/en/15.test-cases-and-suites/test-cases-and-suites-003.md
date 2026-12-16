# Preconditions and Required Initial State

## 1. Why Does a Test Case Need to Describe the State Before Execution?

An auto repair booking application lets customers pick a time slot, submit a request, and wait for shop confirmation. A tester writes a test case: "When the customer cancels the booking, the system transitions the booking to CANCELLED and frees the spot." The test PASSES on one tester's environment, yet FAILS when re-run in CI. Another time, the test appears to PASS, but in reality the booking was already cancelled beforehand, so cancelling again fails to verify the intended behavior.

The cause is that the test case does not clearly describe the **initial state** and the conditions required before execution. The test may depend on:

- What state is the booking in?
- Does the booking belong to the logged-in customer?
- Does the time slot have availability or is it full?
- Does the user have permission to cancel?
- Is the current time still within the allowed cancellation window?
- Is data freshly created for this run or reused from a previous test?

If these conditions are unclear, the same test case can run against different states and produce different results. In that case, a PASS/FAIL result is no longer reliable or easy to reproduce.

**Preconditions** describe what must be true before starting the test case. **Initial state** describes the specific state of the system, data, and related objects at the start time. The two concepts are closely related but not identical: preconditions state the conditions that must be satisfied; initial state concretizes those conditions into a verifiable state.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build software testing foundations from distinguishing error, defect, and failure to verification, validation, testing levels, and testing types. Learners know how to design test cases, prepare data and environments, choose manual or automated testing, log defects, and evaluate risk-based coverage. This lesson belongs to the **Test Cases and Suites** chapter and focuses on how to describe, set up, and verify preconditions/initial state so tests execute repeatably and yield reliable evidence.

After this lesson, you can:

- Distinguish preconditions, initial state, test data, environment, and execution steps.
- Identify the conditions required before running a test case.
- Describe initial state using data, business state, roles, permissions, time, and required dependencies.
- Set up data and state using UI, API, fixtures, or appropriate tools.
- Verify that setup succeeded before executing the action under test.
- Make tests independent, isolated, repeatable, and equipped with safe cleanup.
- Design tests for valid, invalid, boundary, and state-transition conditions.
- Analyze failures caused by the product, setup, data, or environment.

## 2. Distinguishing the Concepts

In a test case, the following parts are often written near each other but answer different questions:

| Component | Question | Cancellation Test Example |
| --- | --- | --- |
| **Precondition** | What must be true before the test begins? | Customer is logged in with the account owning the booking; booking is allowed to be cancelled |
| **Initial state** | What specific state are the object and system in? | Booking BK-101 is CONFIRMED; slot has one booking; current time is before the cancellation deadline |
| **Test data** | Which specific values are used? | Customer C-101, booking BK-101, slot S-09, time 08:00 UTC |
| **Test environment** | Under what infrastructure/config conditions does the test run? | Build 2.4, staging, test PostgreSQL, feature flag booking-v2 enabled |
| **Test steps** | What does the person/test runner do? | Send DELETE /bookings/BK-101 request |
| **Expected result** | After the action, what must happen? | Booking transitions to CANCELLED; spot is freed exactly once |
| **Postcondition** | After the test, what state must be ensured or restored? | Booking is cancelled; test data is cleaned up or reset per rule |

### 2.1. Preconditions Are Not Execution Steps

For example:

- Precondition: the user is logged in with account C-101.
- Execution step: click the "Cancel booking" button.

If you put the login action into preconditions without specifying who executes it and how the session is prepared, the test runner may not know how the logged-in state is created. Login can be described in a setup procedure or a prerequisite test case, but you must indicate how a valid session is guaranteed.

### 2.2. Initial State Is Not Expected Result

For a state transition test:

~~~text
Initial state: booking.status = CONFIRMED
Action: customer submits cancellation request
Expected state: booking.status = CANCELLED
~~~

If the initial state is already CANCELLED, the test does not prove that the system transitions from CONFIRMED to CANCELLED. The test might be checking duplicate cancellation behavior (idempotency), but that is a different objective and needs to be described explicitly.

### 2.3. Test Data Is More Than Just Request Input

Test data includes every value affecting the outcome, including:

- Database records and related states.
- Roles, permissions, tokens, or sessions.
- Configuration, feature flags, and active policies.
- Time, timezone, clock, and effective dates.
- State of dependencies, queues, caches, or external services.
- Data created by another test case if dependencies exist.

A request with a valid body can still yield the wrong result if the database is already in a different state.

## 3. Structure of a Good Precondition

Preconditions must be specific, verifiable, and sufficient to understand why the test can start. Avoid writing vague statements like "valid data", "system prepared", or "user exists".

### 3.1. Common Precondition Categories

| Category | What to Describe | Example |
| --- | --- | --- |
| **Account state** | Account exists, active, verified, or locked | Customer C-101 is activated and not locked |
| **Roles and permissions** | Identity, role, access scope | Session belongs to the customer owning booking BK-101 |
| **Business state** | State of order, payment, booking, profile | Booking is CONFIRMED |
| **Related data** | Records, relationships, quantities, totals | Slot S-09 has one CONFIRMED booking |
| **Time conditions** | Timestamp, timezone, deadlines, and effective dates | At least 2 hours remain before appointment time in UTC |
| **Configuration** | Feature flag, policy version, tenant, locale | Booking policy V2 is enabled for tenant T-01 |
| **Dependencies** | Services, queues, providers, or mocks | Notification provider uses sandbox and is ready |
| **Environment** | Build, schema, browser, OS, network | Build 2.4 on staging with schema version 18 |
| **Concurrency conditions** | Locks, in-flight requests, workers, or resource counts | No other request is holding the slot before the test starts |

Not every test case needs all categories. Record only the conditions that affect the behavior under test.

### 3.2. Preconditions Must Be Verifiable

Compare:

| Vague Description | Verifiable Description |
| --- | --- |
| Valid user | Customer C-101 has status ACTIVE, verified email, and permission to cancel booking BK-101 |
| Valid booking | Booking BK-101 is in CONFIRMED state and appointment time has not started |
| Slot has spots | Slot S-09 has capacity 2 and currently has 1 CONFIRMED booking |
| Voucher is valid | Voucher V-01 has status ACTIVE, valid_from ≤ test time < valid_until |
| Service is working | Health/readiness endpoint of the service returns ready; required dependencies meet test conditions |
| Paid order | Payment record P-101 has status CAPTURED per test contract |

Example values and states must match the actual domain model. If state names differ, use the exact approved contract.

### 3.3. Only Put Truly Necessary Conditions in Preconditions

Do not turn everything into a precondition. For example, if a test aims to verify that the system rejects a locked account, then "account is ACTIVE" is the wrong precondition. The LOCKED state is the required input condition to execute the test.

An overly broad precondition can accidentally exclude the exact situation you need to test. Distinguish between:

- Conditions required to execute the test.
- Conditions being modified or verified by the test.
- Conditions that are merely the author's unverified assumptions.

## 4. Determining Initial State from the Business Model

Many defects only surface when an object is in a specific state or when transitioning from one state to another. Therefore, identify the state model before preparing data.

### 4.1. Example State Model for Booking

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED: Staff confirms
    PENDING --> EXPIRED: Deadline passed
    PENDING --> CANCELLED: Customer cancels if allowed
    CONFIRMED --> CANCELLED: Valid cancellation
    CONFIRMED --> COMPLETED: Service completed
    CANCELLED --> [*]
    EXPIRED --> [*]
    COMPLETED --> [*]
~~~

This is an illustrative diagram, not a state model applicable to every booking application. Actual states and transitions must come from confirmed requirements.

### 4.2. Initial State Determines the Meaning of the Test

| Test Objective | Required Initial State | Action | Expected Result |
| --- | --- | --- | --- |
| Cancel pending booking | PENDING | Customer cancels | CANCELLED if policy allows |
| Cancel confirmed booking | CONFIRMED | Customer cancels | CANCELLED and frees resource per policy |
| Cancel expired booking | EXPIRED | Customer requests cancellation | Reject or return idempotent result per contract |
| Cancel completed booking | COMPLETED | Customer requests cancellation | No state change if policy disallows |
| Confirm booking | PENDING, slot has capacity | Staff confirms | CONFIRMED and capacity reserved accurately |
| Confirm when full | PENDING, slot at full capacity | Staff confirms | Not transitioned to CONFIRMED; full-slot message shown |

If a test only states "booking exists", that is insufficient to determine behavior. State the initial state and affecting data relationships explicitly.

### 4.3. Transition Tests Must Verify Both Before and After

For a transition, check:

1. State before action matches the precondition.
2. Actor has permission to perform the action.
3. Action is sent with valid data.
4. State after action matches expected.
5. Related invariants remain true.
6. Side effects like capacity, events, notifications, or payments are not duplicated or wrong.

For example, cancelling a booking is not just changing the `status` column to CANCELLED. If the booking holds a slot, the system may have to free the slot, emit an event, and send a notification per policy. These must be included in expected results or related test conditions.

## 5. Detailed Example: Setting Initial State for a Booking Cancellation Test

Illustrative requirement: a customer can cancel a CONFIRMED booking at least 2 hours before the appointment time. Upon successful cancellation, the booking transitions to CANCELLED and one spot is freed.

### 5.1. Test Case

~~~text
Test ID: BK-CANCEL-01
Objective: Verify the owning customer can cancel a CONFIRMED booking
           before the 2-hour deadline and free one spot.

Preconditions:
  - Customer C-101 exists, is ACTIVE, and is logged in.
  - C-101 owns booking BK-101.
  - BK-101 has status = CONFIRMED.
  - BK-101 is linked to slot S-09.
  - S-09 has capacity = 2 and 2 CONFIRMED bookings before the test.
  - Current time is 08:00 UTC.
  - Slot start time is 11:00 UTC.
  - Policy cancellation-v2 is active.

Initial state:
  - BK-101 = CONFIRMED.
  - S-09.confirmed_count = 2.
  - S-09.available_count = 0.

Steps:
  1. Send cancellation request for BK-101 using C-101's session.
  2. Read booking status and S-09 spot count.

Expected:
  - API returns result per successful cancellation contract.
  - BK-101 transitions to CANCELLED.
  - S-09.confirmed_count decreases to 1.
  - S-09.available_count increases to 1.
  - No more than one spot is freed.

Evidence:
  - Request/correlation ID.
  - Sanitized response.
  - Booking and slot state before/after.
~~~

The time values in the example are chosen to be 3 hours before the appointment, greater than the 2-hour limit. If the objective is to test the exact 2-hour boundary, create separate tests with timestamps right before, right at, and right after the threshold according to the confirmed comparison rule.

### 5.2. Do Not Let Other Tests' Data Alter the Initial State

If BK-101 is shared across multiple tests:

- One test might cancel the booking before BK-CANCEL-01 starts.
- Another test might change capacity.
- Parallel tests might operate on S-09 simultaneously.
- Cleanup from a prior test might delete the booking or slot.

Then BK-CANCEL-01 no longer receives the described state. A better approach is for each run to create its own booking and slot, or reset data to a controlled fixture.

## 6. Setting Up Preconditions and Initial State

There are several ways to prepare test data. Choose the approach matching your objective and test level.

### 6.1. Setup via User Interface

Testers can log in, create a booking, confirm the booking, and prepare data via the UI.

**Advantages:**

- Goes through realistic user behavior.
- Requires no direct database access tools.
- Suitable for exploratory or acceptance tests.

**Limitations:**

- Time-consuming.
- Can depend on many unrelated steps and states.
- Hard to create certain rare states or boundary data.
- UI setup can fail before reaching the test objective.

If a test aims to verify cancellation, performing many UI steps to create a booking can make the test slow and hard to diagnose. You can use APIs/fixtures to prepare, then test the cancellation behavior via UI if the objective permits.

### 6.2. Setup via API or Service Test Interface

A test setup API can create the customer, slot, and booking in the required state. For example:

~~~http
POST /test-support/bookings
Content-Type: application/json

{
  "customer_ref": "C-101",
  "slot_ref": "S-09",
  "status": "CONFIRMED"
}
~~~

This is an illustrative API for a test environment, not a recommended production endpoint. Test support interfaces must be secured, restricted to appropriate environments, and never expose arbitrary data-modification permissions to real users.

API setup is usually fast and reproducible, but must ensure it creates a valid state respecting invariants. Do not create a CONFIRMED booking without updating capacity if the system requires those two pieces of data to stay consistent.

### 6.3. Setup via Fixtures or Factories

Fixtures/factories are a way to declare baseline data for reuse across tests:

~~~python
def confirmed_booking_factory(
    customer_id,
    slot_id,
    booking_id="BK-TEST-01",
):
    return {
        "id": booking_id,
        "customer_id": customer_id,
        "slot_id": slot_id,
        "status": "CONFIRMED",
    }
~~~

Factories help create consistent data and reduce code duplication. However, fixtures should not hide important conditions. If a test depends on a CONFIRMED booking, readers need to see that state clearly in the test case or fixture name.

### 6.4. Setup Directly via Database

In some integration/component tests, data can be seeded directly into the test database. This is useful for creating complex states, but carries risks:

- Bypasses validation or business rules enforced by the service.
- Does not produce related events/caches/indexes.
- Creates inconsistent data across tables.
- Couples to internal schema, making tests fragile during migrations.
- Risks targeting the wrong environment or real data.

If seeding directly, verify invariants, use a dedicated test DB, document schema/version, and clean up data under control. Never run arbitrary delete/reset commands on production.

### 6.5. Choosing Setup Method by Objective

| Objective | Typically Suitable Setup | Notes |
| --- | --- | --- |
| Test domain logic | Create objects/inputs directly | No DB needed if not testing persistence |
| Test component | Factory/fixture and fake/stub dependencies | Keep internal parts of the component running for real |
| Test API + database | Setup via test API or seed test DB | Verify real transactions and invariants |
| Test user journey | UI setup or API setup combined with UI action | Do not let setup skip the very behavior under test |
| Test migration | Create old-version schema/data then run migration | Check data before/after and appropriate rollback capability |

## 7. Verifying Initial State Before Running the Action

A setup step succeeding does not guarantee the actual state matches expectations. Tests should have a check or assertion for critical conditions before executing the action.

### 7.1. Setup Verification

For example:

~~~python
def test_cancel_confirmed_booking(client, booking_factory, db):
    booking = booking_factory(
        status="CONFIRMED",
        customer_id="C-101",
        slot_id="S-09",
    )

    initial = db.get_booking(booking["id"])
    assert initial.status == "CONFIRMED"
    assert initial.customer_id == "C-101"

    response = client.delete(
        f"/bookings/{booking['id']}",
        headers=customer_session("C-101"),
    )

    assert response.status_code == 200
    assert db.get_booking(booking["id"]).status == "CANCELLED"
~~~

This is pseudocode. In real projects, DB reads and session authentication must follow the architecture and tools in use.

### 7.2. When Setup Verification Fails

If a precondition assertion fails, do not proceed with the action and log a defect against the feature under test. For example, the test requires a CONFIRMED booking, but the DB returns PENDING. This could be a factory/setup bug or state modified by another test.

Classification:

- **Setup failure:** data or initial condition was not created properly.
- **Environment failure:** DB, API, auth service, or dependency is unavailable.
- **Product failure:** setup was verified correct, but the action produced an actual result differing from expected.
- **Oracle uncertainty:** initial state or rule is not clearly defined.

Separating these cases keeps defect reports accurate and avoids misattributing faults to the product.

## 8. Time, Timezones, and Clock-Dependent Conditions

Tests involving deadlines, effective dates, schedules, tokens, vouchers, or timeouts are particularly sensitive to time.

### 8.1. Specify Timestamp and Timezone

Do not write "test runs at 8 o'clock" without a timezone. For example:

- Current time: 2026-12-14 08:00 UTC.
- Appointment time: 2026-12-14 11:00 UTC.
- Cancellation deadline: at least 2 hours before appointment time.

If the system uses the store's timezone, document the store's timezone and conversion rules. Do not rely on the test runner machine's default timezone.

### 8.2. Controlling the Clock

For unit/component tests, you can inject a clock or use a fixed clock to set time:

~~~python
class FixedClock:
    def __init__(self, instant):
        self.instant = instant

    def now(self):
        return self.instant
~~~

That way, tests can verify exact expiration thresholds without waiting in real time. For integration/system tests, verify that the application and dependencies use appropriate time sources, synchronize timezones, and handle clock skew per requirements.

### 8.3. Time Boundary Testing

Suppose policy allows cancellation if **at least 2 hours** remain. Key test conditions:

| Remaining Time | Question | Expected Under "At Least 2 Hours" |
| ---: | --- | --- |
| 2 hours + 1 second | Above limit | Allow cancellation |
| Exactly 2 hours | Exact boundary | Allow cancellation |
| 1 hour 59 minutes 59 seconds | Below limit | Reject |

If the requirement only says "before 2 hours", clarify how the exact 2-hour mark is evaluated. Testers should not pick `>` or `>=` on their own without an oracle.

## 9. Independence, Isolation, and Repeatability

A good test case should be able to run independently and receive consistent results under equivalent conditions.

### 9.1. Do Not Depend on Test Order

Do not assume test A always runs before test B to create data. If B needs state from A:

- Create the state directly in B's setup if appropriate.
- Use fixtures with clear ownership and lifecycle.
- Or describe a test workflow with explicit dependencies if the objective is to test a process chain.

Do not turn a test suite into an implicit dependency chain where tests cannot run individually.

### 9.2. Data Isolation

Common approaches:

- Use unique IDs per run.
- Use dedicated databases/schemas/containers.
- Transaction rollback after test if appropriate and it does not mask commit behavior under test.
- Reset fixtures to initial state.
- Create dedicated test accounts per worker or test suite.

Avoid sharing one customer, booking, or payment record across parallel tests if they can mutate each other.

### 9.3. Cleanup and Postconditions

Cleanup must be designed safely:

- Delete or deactivate test data created by the test itself.
- Revoke temporary tokens/sessions and resources.
- Clear test queue messages or use separate namespaces.
- Revert modified feature flags/configurations.
- Close browsers, connections, and file handles.

Data should not always be deleted immediately. Some tests need to retain evidence for investigation or audit trail checks. In that case, use retention policies and separate namespaces so test data does not affect subsequent runs.

### 9.4. Tests with Side Effects That Cannot Be Simply Rolled Back

If a test sends emails, SMS, collects payments, or calls real partners, cleanup may not be reversible. Use sandboxes, fakes, or partner-supported test accounts. If testing in production is unavoidable, guardrails and proper approvals are mandatory; never create real transactions simply to simplify setup.

## 10. Preconditions and Test Suites

When a suite has multiple test cases, decide which data is shared and which is created individually.

### 10.1. Suite-Level Setup vs. Test-Level Setup

| Setup Scope | Purpose | Example |
| --- | --- | --- |
| **Suite-level** | Initialize shared, stable resources not mutated by tests | Start DB container or create separate namespace |
| **Test-level** | Create dedicated state for each test | Create new customer, booking, and slot |
| **Step-level** | Set up state arising between steps in a workflow | Confirm booking before testing cancellation |
| **Teardown** | Reclaim or reset resources after test | Delete test data, stop container, or revoke tokens |

Do not place mutable business state at suite-level if tests can alter it and affect one another.

### 10.2. Shared Fixtures Must Be Immutable or Isolated

A read-only product catalog fixture can be shared if no test modifies it. A CONFIRMED booking may not be safe to share if tests cancel or reschedule it.

Rules:

- Shared data should remain immutable throughout the suite.
- Mutable data should be created individually or reset before each test.
- Each test should know who owns the data and who cleans it up.
- When running in parallel, namespaces and IDs must avoid collisions.

### 10.3. Do Not Let Setup Obscure the Test Objective

If a test aims to verify the booking confirmation API, setup can create a PENDING booking directly. However, if the objective is to test the entire flow of creating a booking and then confirming it, do not seed the final state and skip the creation step.

Setup is allowed to shortcut parts **outside the test's objective**. It must never bypass the very behavior requiring verification.

## 11. Example Test Cases with Multiple Initial States

Suppose booking policy states:

- PENDING bookings do not occupy capacity yet.
- Only CONFIRMED bookings occupy one spot.
- Slot has maximum capacity 2.
- Staff can only confirm when spots remain.

### 11.1. Initial State Table

| Test ID | Initial State | Action | Expected |
| --- | --- | --- | --- |
| BK-CONF-01 | Slot capacity 2, 0 CONFIRMED, PENDING booking | Staff confirms | Booking CONFIRMED, 1 spot left |
| BK-CONF-02 | Slot capacity 2, 1 CONFIRMED, PENDING booking | Staff confirms | Booking CONFIRMED, 0 spots left |
| BK-CONF-03 | Slot capacity 2, 2 CONFIRMED, PENDING booking | Staff confirms | Not confirmed; state unchanged |
| BK-CONF-04 | Booking is already CANCELLED | Staff re-confirms | Rejected per state model |
| BK-CONF-05 | PENDING booking but slot is closed | Staff confirms | Rejected per policy |

### 11.2. Avoid Modifying Only One Field in the DB

If test BK-CONF-03 needs a full slot, do not just set `available_count = 0` while forgetting to create the two associated CONFIRMED bookings if the system requires consistent counts. If denormalized data or caches may exist, create state via fixtures/services that ensure synchronization or verify all related data sources.

## 12. Preconditions in API and Database Testing

### 12.1. API Tests

Before calling an API, clarify:

- Endpoint and version.
- Identity, role, and token.
- Request body/path/query.
- Resource state in the backend.
- Feature flags and tenant.
- Whether dependencies are real, sandbox, or stubbed.
- Rate limits or concurrency conditions if any.

For example, an API test fetching order details for customer A must have at least two accounts and two orders to prove cross-access control. Creating only one account and checking 200 is insufficient for an authorization objective.

### 12.2. Database Tests

Database preconditions may include:

- Schema/migration version.
- Related records and foreign key relationships.
- Constraints, indexes, and transaction isolation.
- Seed data and access permissions.
- Transaction state before the test.

If a test checks transaction rollback, determine accurately which data is committed and which is uncommitted. Do not read state through the same transaction holding uncommitted changes and conclude as though another client could see it.

### 12.3. Message Queues and Asynchronous Processing

For event-driven tests, determine:

- Are queues/topics/consumer groups dedicated or shared?
- Are there leftover messages from prior tests?
- What state are offsets/acks in?
- Are other consumers processing concurrently?
- Are event IDs and correlation IDs unique?
- How are wait durations and completion conditions defined?

Do not use `sleep(5)` as the sole way to assert an event has been processed. It is better to wait for an observable condition with a reasonable timeout, record the correlation ID, and check the final state.

## 13. Analyzing Failures Related to Preconditions

When a test fails, before opening a defect, verify whether the test started from the right state.

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| Test expects CONFIRMED booking but DB has PENDING | Faulty fixture/setup or another test altered data | Check setup logs, booking ID, and parallel execution schedule |
| Test intermittently PASSES and FAILS | Shared data, race condition, or uncontrolled clock | Save seed, timestamp, request ID, and run in isolation |
| API returns 401 instead of expected 200 | Expired session/token or wrong role setup | Verify identity, claims, and token expiration |
| Voucher test expires unexpectedly | Clock/timezone or wrong fixture date | Check UTC, valid_from/valid_until, and clock source |
| Test DB sees data but API does not | Uncommitted transaction, cache, or replica lag | Verify transaction, consistency, and read path |
| Test does not receive event | Old messages in queue, wrong consumer group, or unready dependency | Check topic, offset, consumer health, and correlation ID |
| Test is BLOCKED | Environment, account, or dependency unavailable | Record blocker, owner, and unverified risk |

### 13.1. Suggested Triage Order

1. Confirm correct build and environment.
2. Check that setup/fixtures ran successfully.
3. Read actual initial state against preconditions.
4. Check identity, permissions, time, and configuration.
5. Verify dependencies and that data was not affected by other tests.
6. Only once initial conditions are valid, analyze actual vs. expected to confirm a product failure.

If preconditions are not met, the test result may be BLOCKED or setup failure per team convention; do not log a product defect without evidence.

## 14. Writing Clear Preconditions in a Test Case

A self-contained test case should enable someone else to prepare the exact same initial state without asking the author.

### 14.1. Test Case Template

~~~text
Test ID:
Name:
Objective:
Requirement / Risk:
Test level / Type:

Preconditions:
  - Account/role conditions:
  - Business conditions:
  - Data conditions:
  - Time conditions:
  - Config/dependency conditions:

Initial state:
  - Object:
  - State:
  - Data relationships/invariants:

Test data:
  - ID/values:
  - Data creation source:

Environment:
  - Build:
  - Environment:
  - Configuration:

Steps:
  1.
  2.

Expected results:
  - Direct outcome:
  - Post-state:
  - Side effects/invariants:

Postconditions / cleanup:
  - Data to retain/delete:
  - Resources to release:

Evidence:
  - Request/trace/log/result:
~~~

Not every test needs every field written out in long prose. You can reference standard fixtures or environments, but ensure the executor can resolve them and knows which version applies.

### 14.2. Shortened Template for Unit Tests

~~~text
Test ID: UNIT-PRICE-04
Objective: Gold gets free shipping at exact threshold

Preconditions:
  - Policy V2 confirmed in test fixture.

Initial state:
  - No external state; function receives inputs directly.

Test data:
  - tier = Gold
  - net_amount_vnd = 400000

Action:
  - Call shipping_fee(tier, net_amount_vnd)

Expected:
  - fee = 0
~~~

Unit tests may not need a database or accounts. Explicitly writing "no external state" clarifies scope and avoids creating unnecessary preconditions.

## 15. Precondition Design and Verification Checklist

- [ ] Every precondition relates directly to the test objective.
- [ ] Initial state is described with specific values, avoiding vague wording.
- [ ] Actors, roles, permissions, and resource ownership are specified.
- [ ] Related data relationships and invariants are set up consistently.
- [ ] Time, timezone, clock, and effective dates are controlled when needed.
- [ ] Build, schema, configuration, and dependencies are recorded.
- [ ] Setup does not skip the very behavior the test needs to check.
- [ ] Initial state is verified before executing the action.
- [ ] Data is isolated, independent of execution order or other tests.
- [ ] Parallel tests do not share conflicting resources.
- [ ] Cleanup is safe, retaining evidence when investigation is needed.
- [ ] Setup failures are distinguished from product failures.
- [ ] Enough information exists for others to reproduce the test on an appropriate build/environment.

## 16. Practice Exercises

### Exercise 1 — Writing Preconditions for a Login Test

Objective: verify that a locked user cannot log in.

Write the required preconditions and initial state. Clearly separate account data from the login action.

**Hint:**

- Account U-101 exists.
- Status = LOCKED per confirmed rule.
- Test password is correct so the test does not fail due to wrong credentials.
- No other secondary lockout or uncontrolled MFA state.
- Test environment and auth policy version recorded.
- Action is sending the login request; expected result is rejection per contract and no valid session created.

### Exercise 2 — Separating Setup from Action

Test objective: "A paid order cannot be cancelled per policy."

Classify the following items into precondition, initial state, test data, action, or expected result:

1. Order O-101 has status PAID.
2. Customer C-101 is the order owner.
3. Send DELETE /orders/O-101.
4. System rejects cancellation per contract.
5. Build 3.2 on staging.
6. Payment record P-101 has status CAPTURED.

**Hint:** (1) initial state; (2) precondition/identity and ownership relationship; (3) action; (4) expected; (5) environment; (6) initial data state.

### Exercise 3 — Detecting Inconsistent Initial State

A test creates a CONFIRMED booking, yet the slot still has available_count = 2 while capacity = 2. Policy specifies CONFIRMED occupies one spot.

What is wrong? How would you fix the setup?

**Hint:** Booking and slot are inconsistent. Create the booking via a service/fixture that guarantees capacity updates, or seed both booking and slot respecting invariants. Verify CONFIRMED booking count and available_count before the action.

### Exercise 4 — Designing Time Tests

Policy allows cancellation if at least 2 hours remain before the appointment time. Create three initial states to test right above, right at, and right below the threshold.

**Hint:** Use a fixed clock or controlled time; 2 hours + 1 second, exact 2 hours, 1 hour 59 minutes 59 seconds. Record UTC/timezone and comparison oracle.

### Exercise 5 — Investigating Flaky Tests

A booking cancellation test occasionally FAILS with "booking not found". Another test runs in parallel and cleans up bookings upon completion.

Identify the cause and remediation.

**Hint:** Shared data and cleanup collision. Use unique booking IDs per execution, separate namespaces, and clean up only data owned by the test; if fixtures must be shared, disallow modifications/deletions within the suite.

### Exercise 6 — Writing a Self-Contained Test Case

Pick a stateful feature, such as ordering, refunds, authorization, or sending notifications. Write a full test case following the template in section 14, including:

- Precondition and initial state.
- Test data and environment.
- Steps and expected results.
- Postcondition/cleanup.
- Evidence to preserve.

**Hint:** Someone else must be able to recreate the exact same initial state without asking you. If a condition is unconfirmed, note the assumption explicitly and do not turn it into an oracle.

## 17. Key Takeaways

**Preconditions state what must be true before starting; initial state describes what state the system and data are actually in.** They determine the meaning of the action in a test case and directly affect result reproducibility.

Describe verifiable conditions, set up consistent data, check state before execution, and isolate tests from other runs. Choose UI, API, fixture, or database setup according to the test objective; do not let setup bypass the behavior needing verification. When preconditions are wrong, classify it as a setup or environment issue before concluding the product has a defect. A reliable test case begins with **a well-understood and reproducible initial state**.
