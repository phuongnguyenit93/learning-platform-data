# Controllability of Inputs, Time, and State

## Learning Objectives

After this lesson, learners will be able to:

1. Explain testability and the role of controllability in creating scenarios that need to be tested.
2. Identify hard-to-control factors such as inputs, time, state, random data, dependencies, and asynchronous tasks.
3. Design control points via parameters, dependency injection, clock abstractions, random seeds, and state-preparation mechanisms.
4. Distinguish legitimate test control from modifying product behavior just to make tests pass easily.
5. Create tests that are repeatable, run independently, and test rare or hard-to-reach states.
6. Choose mocks, stubs, fakes, simulators, or real services according to objectives and risks.
7. Evaluate the impact of controllability on test quality and propose product design improvements.

## 1. What Are Testability and Controllability?

Software is easy to test when the team can set up required conditions, execute behavior, observe results, and repeat tests reliably. Testability is a characteristic of the product and environment that makes quality evaluation effective.

An important aspect of testability is **controllability**: the degree to which testers can proactively put the system into a required state and supply deterministic inputs.

For example, consider testing a feature that automatically locks a login session after 30 minutes of inactivity. If a test must wait for a real clock to run for a full 30 minutes, testing is slow and easily affected by the environment. If the system allows using a clock abstraction controllable in tests, the tester can set simulated time right up to the threshold, past the threshold, and verify the result in milliseconds.

Controllability typically relates to:

- **Inputs:** can valid, invalid, boundary, and rare data be provided?
- **Time:** can clocks, deadlines, schedules, and event timestamps be controlled?
- **State:** can initial states be created, observed, and restored?
- **Dependencies:** can external services be replaced, simulated, or controlled?
- **Randomness:** can random sequences and auto-generated data be reproduced?
- **Concurrency:** can execution schedules or synchronization points be created to reproduce race conditions?

Controllability goes hand in hand with observability. If you can create a state but cannot tell what state the system is in, tests still struggle to draw conclusions. A testable design requires both the ability to place the system into a scenario and the ability to gather evidence of its response.

## 2. How Does Controllability Differ from Bypassing Real Behavior?

The goal of controllability is to create deterministic conditions to verify behavior. It does not mean allowing tests to alter results or skip product rules.

Examples:

- Valid: passing a simulated clock into an expiration calculator to test expiry dates.
- Valid: replacing an email gateway with a fake mailbox to verify generated email content.
- Valid: seeding a random number generator to reproduce the exact same case.
- Invalid: adding a test flag to skip permission checks and using that result to conclude authorization works.
- Invalid: mutating state directly after `Act` so assertions always see the expected result.
- Invalid: mocking the exact logic under test and only verifying that the mock was called.

A test double helps isolate dependencies, but replacing the target component itself means the test no longer evaluates that component. Clearly distinguish what is the subject under test and what is controlled as a dependency.

## 3. Controlling Inputs

Inputs are not limited to function parameters. They can be requests, stored data, configurations, messages, user states, or signals from another system.

### 3.1. Clarify Input Entry Points

Before designing tests, identify where inputs enter the system:

- Function or constructor parameters.
- HTTP API, GraphQL, or other protocols.
- Forms or UI interactions.
- Message queues, webhooks, or events.
- Files, streams, or imported data.
- Environment variables, feature flags, and configurations.
- Databases, caches, or data stores.

Clear input entry points help tests send intentional data. If logic depends directly on global variables, fixed config files, or singleton services, changing test conditions can be harder.

### 3.2. Controlling Inputs via Explicit Parameters

Fee calculation function example:

~~~python
def calculate_shipping_fee(distance_km, service_type, is_remote):
    base_fee = 5000
    rate = 2000 if service_type == "STANDARD" else 3500
    distance = math.ceil(distance_km)
    surcharge = 3000 if is_remote else 0
    return base_fee + rate * distance + surcharge
~~~

The function receives required inputs through parameters. Tests can control distance, service type, and region without modifying global variables.

~~~python
def test_standard_delivery_fee_for_ten_kilometers():
    # Arrange
    distance_km = 10
    service_type = "STANDARD"
    is_remote = False
    expected_total = 25000

    # Act
    actual = calculate_shipping_fee(
        distance_km, service_type, is_remote
    )

    # Assert
    assert actual == expected_total
~~~

The expected 25,000 VND here must come from confirmed rules. Tests must not arbitrarily copy the implementation algorithm and use that algorithm itself as the oracle.

### 3.3. Distinguishing Inputs from Environmental Data

Identical requests can produce different results because of:

- Different locales or timezones.
- Different feature flags.
- Accounts with different roles.
- Different tax or fee configurations.
- Different versions of reference data.

Record these factors as part of the test context. If they affect behavior, there must be ways to configure and observe them.

### 3.4. Controlling Boundary and Abnormal Data

Good control points help supply:

- Minimum and maximum values.
- Values immediately below, at, and immediately above boundaries.
- Empty strings, Unicode characters, maximum length.
- Null values or missing fields.
- Negative numbers, very large numbers, and malformed formats.
- Conflicting or mutually dependent field combinations.

Not every abnormal input is valid for every layer. For example, an API may reject overly long strings before data reaches the calculation layer. Choose test points according to the component's objectives and contract.

## 4. Controlling Dependencies with Dependency Injection

A component often depends on a clock, database, email sender, payment gateway, random generator, or external API. If dependencies are created directly inside logic, tests struggle to swap or simulate them.

**Dependency injection (DI)** is providing dependencies to a component from outside instead of letting the component instantiate or access global dependencies itself. DI lets you swap dependency implementations in tests without changing the logic under test.

### 4.1. Hidden Dependencies

~~~python
class SubscriptionService:
    def renew(self, subscription):
        now = datetime.now()
        payment = StripeClient().charge(subscription.amount)
        if payment.success:
            subscription.renewed_at = now
        return payment
~~~

This snippet directly fetches the current time and constructs the payment client. Tests struggle to:

- Set a fixed time.
- Simulate timeouts or payment failures.
- Verify handling of specific responses.
- Avoid unintended calls to external services.

### 4.2. Explicit Dependency Injection

~~~python
class SubscriptionService:
    def __init__(self, clock, payment_gateway):
        self.clock = clock
        self.payment_gateway = payment_gateway

    def renew(self, subscription):
        now = self.clock.now()
        payment = self.payment_gateway.charge(subscription.amount)
        if payment.success:
            subscription.renewed_at = now
        return payment
~~~

In production, the system clock and real payment gateway can be injected. In tests, a fake clock and fake gateway can be injected. The `renew` logic remains the logic under test.

### 4.3. Choosing the Appropriate Level of Substitution

| Substitution | Purpose | Example |
| --- | --- | --- |
| Stub | Return predetermined results | Payment gateway returns `success=True`. |
| Mock | Record interactions to verify calls | Verify the gateway receives the right amount and idempotency key. |
| Fake | Simple yet working implementation | In-memory repository replacing a database in unit tests. |
| Simulator | Simulate dependency behaviors or conditions | Payment sandbox simulator producing timeouts or declines. |
| Real service | Verify actual integration | Calling a sandbox payment provider in integration tests. |

Do not use mocks at every level. Unit tests may need fakes or mocks to isolate logic; integration tests need to verify real interactions between components; end-to-end tests need to verify journeys through a realistic environment.

### 4.4. Avoid Mocking the Subject Under Test

If a test replaces the `renew` method with a mock and only verifies `renew` was called, the test does not prove the renewal logic works. Only replace dependencies outside the subject under test, unless the goal is to test coordination in a different layer.

## 5. Controlling Time

Time is a common source of non-reproducibility. Behavior can depend on current date, deadlines, business hours, schedules, timeouts, token expiration, or event arrival times.

### 5.1. Avoid Scattered System Clock Calls

If many places in the application call the OS clock API directly, tests struggle to establish the same timestamp for an entire operation. Two clock reads can differ by a few milliseconds and push a test into two different branches.

Extract the clock into a dependency with a clear interface:

~~~python
class SystemClock:
    def now(self):
        return datetime.now(timezone.utc)


class FakeClock:
    def __init__(self, initial_time):
        self.current_time = initial_time

    def now(self):
        return self.current_time

    def advance(self, delta):
        self.current_time += delta
~~~

Tests can set a point in time and actively advance the clock:

~~~python
def test_session_expires_after_thirty_minutes():
    # Arrange
    start = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)
    clock = FakeClock(start)
    session = SessionService(clock=clock).create_session()

    # Act
    clock.advance(timedelta(minutes=31))
    result = SessionService(clock=clock).is_valid(session.id)

    # Assert
    assert result is False
~~~

This example assumes the session service uses the same injected clock. In real implementations, instantiate the service once with the clock and reuse that instance throughout the test.

### 5.2. Testing Time Boundaries

If a session expires after 30 minutes, clarify the rule:

- Valid when current time is less than `expires_at`?
- Expired when equal to `expires_at`?
- Is there a grace period?

Once the rule is confirmed, test:

| Time Point | Expected if Expired at `expires_at` |
| --- | --- |
| 1 second before `expires_at` | Valid |
| Exact `expires_at` | Expired |
| 1 second after `expires_at` | Expired |

Do not assume `<` versus `<=`. This is a business rule requiring an oracle.

### 5.3. Wall Clock vs. Monotonic Clock

- **Wall clock** represents calendar time such as UTC date and time. Use it for timestamps, expiry dates, business schedules, and recording points in time.
- **Monotonic clock** only guarantees moving forward and is suitable for measuring durations, timeouts, and deadlines. It does not represent calendar date and time.

Do not measure elapsed time by subtracting two wall-clock timestamps if the system clock can be adjusted backward or jump forward. For timeouts, use a monotonic clock or runtime deadline mechanisms.

### 5.4. Timezones and Daylight Saving Time

Date/time tests need to specify:

- Whether timestamps are stored in UTC or local time.
- Which business timezone applies.
- Whether start/end dates are inclusive.
- How ambiguous or nonexistent times during daylight saving time transitions are handled in applicable regions.
- Whether schedules use a fixed timezone or user timezones.

Do not use the runner machine's clock as the expected source if machines have different timezones. Specify timezones explicitly and use offset-aware timestamps.

### 5.5. Testing Timeouts Without Waiting Long

If logic uses a clock abstraction, simulated time can be controlled. However, network or runtime timeouts may depend on internal clocks that cannot be replaced by a fake clock. For these cases, use a dependency simulator or configure small timeouts in the test environment if the contract permits.

Do not shorten product timeouts in tests and then conclude the product meets production SLAs. Distinguish between timeouts modified to test error paths and real timeouts that need measurement.

## 6. Controlling Random Data

Randomness appears in ID generation, tokens, allocation, sampling algorithms, simulations, or property-based testing. Without control, failures are hard to reproduce.

### 6.1. Seeding Random Number Generators

~~~python
import random

def test_randomized_allocation_is_repeatable():
    # Arrange
    rng = random.Random(4815)

    # Act
    allocation = allocate_items([10, 20, 30], rng=rng)

    # Assert
    assert sum(allocation) == 60
~~~

Using a dedicated random instance keeps the test from mutating global random state. When a test fails, log the seed and input data for reproduction.

### 6.2. Seeds Do Not Replace Meaningful Assertions

A fixed seed makes a random sequence reproducible, but tests still need to check the right properties. If a test only compares results against a hard-coded sequence without an oracle, the seed alone does not prove the algorithm is correct.

In property-based testing, save the seed, generated example, and shrunk case when a failure is found. This allows reproduction without retaining all thousands of tried inputs.

### 6.3. Controlling UUIDs and Auto-Generated IDs

If the goal is to test ID-assignment logic, an ID generator can be injected:

~~~python
class FixedIdGenerator:
    def __init__(self, value):
        self.value = value

    def new_id(self):
        return self.value
~~~

If the goal is to test uniqueness or collision resistance, do not rely solely on a generator that always returns the same ID. Instead, test the real generator or intentionally simulate probabilities/collisions.

## 7. Controlling Initial State and State Transitions

Many defects only surface when the system is in a specific state: locked account, paid order, low inventory, expired token, or revoked session.

### 7.1. Creating State Through Public Interfaces

Prefer creating state through APIs, commands, or supported setup workflows. This ensures tests pass through system invariants and validations.

For example, to test order cancellation:

1. Create an order in `PENDING_PAYMENT` state.
2. Verify the order was created properly.
3. Invoke the cancel action.
4. Verify `CANCELLED` state and related side effects.

If the goal is to test transitioning from `PAID` to `CANCELLED`, establish the `PAID` state through a valid path or a confirmed fixture.

### 7.2. When to Use Fixtures or State Seeding?

Some states are hard to create via public flows, such as:

- Very old historical data.
- Rare states that only exist after a long sequence of events.
- Corrupted records for testing malformed-data handling.
- Post-migration recovery states.

Fixtures, snapshots, or dedicated setup tools can be used if:

- Data has clear provenance and versioning.
- Setup does not violate invariants outside the target scope.
- Readers know how the state was constructed.
- The test still verifies the behavior under test.

Do not modify the database directly to create a state and then conclude the entire business workflow that produces that state works. If the goal is to test the state-transition workflow, exercise that behavior.

### 7.3. Reset and Isolation

Tests should start from a known state. You can use:

- Transaction rollbacks where supported.
- Dedicated data per test/run.
- Snapshots or separate databases/schemas.
- Fixture resets via admin APIs.
- Deleting resources belonging to the test namespace after the run.

Do not reset shared data while other tests are running. Cleanup must have clear scope, ownership, and verification to avoid accidental deletion.

## 8. Controlling Asynchronous Execution and Event Ordering

Event-driven systems can process messages at different times and in different orders. Tests need to control synchronization points to reproduce important scenarios.

### 8.1. Condition-Based Waiting Instead of Fixed Sleeps

~~~python
deadline = monotonic() + 10
while monotonic() < deadline:
    status = order_repository.get_status(order_id)
    if status == "CONFIRMED":
        break
    sleep(0.1)
else:
    raise AssertionError("Order did not become CONFIRMED")
~~~

This example waits for a status within a deadline. The deadline should be based on requirements or SLOs; the test should record the elapsed time and final status on expiration.

### 8.2. Controlling Execution Schedules

In unit tests, fake schedulers or controllable executors can be used to:

- Run callbacks when requested by the test.
- Pause between two steps.
- Emit events in a deterministic order.
- Test behavior when callbacks arrive late.

In integration tests, barriers, latches, or test hooks can synchronize workers. Avoid using random sleeps hoping a race condition will occur.

### 8.3. Intentionally Triggering Race Conditions

For example, two requests both read inventory as 1 and both order 1 item. If both read before either updates, overselling can happen.

A concurrency test must control:

1. Creating initial inventory of 1.
2. Preparing two independent requests.
3. Synchronizing so both start nearly simultaneously or at a defined barrier.
4. Letting both execute stock reservation.
5. Verifying only one request succeeds if rules forbid overselling.
6. Verifying final inventory and order states are consistent.

Do not use a sequential test to claim race conditions were tested. Clearly identify contention points and synchronization mechanisms that create the race condition.

## 9. Mocks, Stubs, Fakes, and Simulators: Choosing the Right Boundary

Test doubles help control dependencies, but each type serves a different purpose.

| Type | Characteristics | When Appropriate |
| --- | --- | --- |
| Stub | Returns predefined data | Testing handling branches for a specific response. |
| Mock | Records calls and arguments | Verifying communication or call counts is part of the requirement. |
| Fake | Simple stateful implementation | Testing logic with a simulated repository or queue in unit tests. |
| Simulator | Simulates multiple system behaviors and errors | Testing timeouts, declines, latency, disconnections. |
| Real sandbox | Test service provided by a vendor | Testing integration with a provider under permitted conditions. |

### 9.1. When Is Mocking Too Much?

If a test mocks every repository, service, clock, and validator and only verifies that mocks were called, it may not be testing real business logic. Keep the subject under test real and replace dependencies outside the target scope.

### 9.2. When Are Integration Tests Needed?

Unit tests with a fake repository can prove branching logic. They do not prove SQL, transactions, serialization, or actual connection configurations are right. Integration tests are needed for critical boundaries.

Similarly, mocking a payment gateway can test how the application reacts to a timeout. It does not prove real sandbox integration works. Choose test levels based on the risks to verify.

## 10. Test Hooks and Bounded Controllability

Some systems provide test hooks or admin endpoints to:

- Set the test environment clock.
- Seed state.
- Trigger callbacks or jobs.
- Fake dependency responses.
- Observe internal state for diagnostics.

Test hooks can improve controllability, but must be carefully designed:

- Active only in permitted environments and configurations.
- Enforcing authentication and authorization.
- Opening no shortcut into production.
- Allowing no users to bypass business rules.
- Logged and audited.
- Disabled or excluded from production deployment by design.

Do not add a parameter like `skip_validation=true` just to make tests run easily and then use those tests as proof that validation works. If test hooks exist, verify both normal behavior and hook protection mechanisms.

## 11. Complete Example: Testing Login Session Expiration

### 11.1. Illustrative Rules

- A session is valid for 30 minutes from creation.
- A session expires at or after `expires_at`.
- A revoked session is always invalid, even if not yet expired.

### 11.2. Designing a Controllable Component

~~~python
class SessionService:
    def __init__(self, clock, repository):
        self.clock = clock
        self.repository = repository

    def is_valid(self, session_id):
        session = self.repository.get(session_id)
        if session is None:
            return False
        if session.revoked:
            return False
        return self.clock.now() < session.expires_at
~~~

The component receives its clock and repository externally. Tests can control time and storage state without waiting for a real clock or connecting to a real database.

### 11.3. Cases to Test

| Test ID | Current Time | Session State | Expected |
| --- | --- | --- | --- |
| SES-01 | 1 second before `expires_at` | Not revoked | Valid |
| SES-02 | Exact `expires_at` | Not revoked | Invalid |
| SES-03 | 1 second after `expires_at` | Not revoked | Invalid |
| SES-04 | Before `expires_at` | Revoked | Invalid |
| SES-05 | Any | Session not found | Invalid |

### 11.4. Test Example with Fake Clock

~~~python
def test_session_is_invalid_at_expiration_time():
    # Arrange
    expires_at = datetime(
        2026, 12, 14, 10, 30, tzinfo=timezone.utc
    )
    clock = FakeClock(expires_at)
    repository = InMemorySessionRepository()
    repository.save(
        Session(
            id="SESSION-001",
            expires_at=expires_at,
            revoked=False,
        )
    )
    service = SessionService(clock, repository)

    # Act
    actual = service.is_valid("SESSION-001")

    # Assert
    assert actual is False
~~~

The test sets the clock right at the expiration time and verifies the boundary rule. It runs fast, does not depend on the OS clock, and is repeatable.

## 12. Evaluating Whether a Test Has Good Controllability

Consider these questions:

| Aspect | Question |
| --- | --- |
| Input | Can valid, invalid, and boundary inputs be supplied intentionally? |
| Time | Can time be fixed or simulated when needed? |
| State | Can initial state be created and reset? |
| Dependencies | Can external dependencies be replaced or simulated? |
| Randomness | Can seeds be recorded or generated data reproduced? |
| Concurrency | Can synchronization points be created and contention reproduced? |
| Isolation | Is the test independent of other tests' data and execution order? |
| Observability | Can state and evidence be observed after `Act`? |
| Safety | Are control mechanisms bounded and free of production shortcuts? |

A test does not necessarily have to control every factor. What matters is that any factor capable of affecting the expected result is identified, controlled, or recorded.

## 13. Common Mistakes

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Calling system clock in many places | Tests depend on execution time | Inject clock and use UTC for calendar time. |
| Using long sleeps to test timeouts | Slow and flaky tests | Control clock or use simulators/deadlines. |
| Using global unseeded randomness | Failures hard to reproduce | Use a dedicated generator and save the seed. |
| Creating dependencies inside constructors | Hard to substitute and isolate | Use dependency injection or factories. |
| Mocking every component | Tests do not verify real integration logic | Keep subject real, substitute at proper boundaries. |
| Mutating state directly after `Act` | Assertions do not reflect real behavior | Prepare state before `Act` or use an explicit setup workflow. |
| Creating invalid state without documentation | Hard to understand and may break invariants | Versioned fixtures with clear provenance. |
| Using test hooks in production | Creates shortcuts or security risks | Restrict environments, authenticate, audit, and disable properly. |
| Uncontrolled parallel test data | Races and random results | Namespaces, owner IDs, barriers, or proper locks. |
| Testing only with unit tests and fakes | Misses real integration defects | Add integration tests at risky boundaries. |

## 14. Controllability Design Checklist

### Inputs and Data

- [ ] Input entry points are clearly identified.
- [ ] Necessary boundary and abnormal data can be supplied.
- [ ] Configurations, roles, and feature flags affecting behavior are recorded.
- [ ] Test data is scoped, isolated, and reproducible.

### Time and Randomness

- [ ] Time-dependent logic uses a clock abstraction when control is needed.
- [ ] Timeouts use a monotonic clock or appropriate deadlines.
- [ ] Timezones and boundary-time rules are defined.
- [ ] Random generators have seeds or reproduction mechanisms.

### State and Dependencies

- [ ] There is a clear way to establish initial state.
- [ ] Safe reset/cleanup mechanisms exist.
- [ ] External dependencies can be stubbed, faked, simulated, or sandboxed as appropriate.
- [ ] The subject under test is not mocked out.
- [ ] Asynchronous tasks have synchronization points and deadlines.
- [ ] Parallel tests do not overwrite shared data.

### Evidence and Safety

- [ ] Actual results are observed from appropriate sources.
- [ ] Logs/IDs/traces exist for reproduction.
- [ ] Test hooks are restricted and protected.
- [ ] No shortcuts bypass validation under test.
- [ ] Conclusions reflect only the scope controlled and observed.

## 15. Hands-On Exercises

### Exercise 1 — Controlling Time

A test verifies a token expires after 15 minutes, but must wait 15 real minutes. Propose design changes so the test runs fast and is repeatable.

**Self-check hint:** Extract the clock as a dependency; use a fake clock; set deterministic creation and expiration times; test before, at, and after expiration. If the goal is to test real infrastructure timeouts, keep a separate test with a realistic deadline.

### Exercise 2 — Controlling Randomness

A property-based test occasionally finds a bug that cannot be reproduced on a developer's machine. What information needs to be saved?

**Self-check hint:** Seed, generator/framework version, shrunk input, test ID, build, configuration, and environment. Use an isolated generator so other tests do not mutate global random state.

### Exercise 3 — Choosing Test Doubles

A test verifies how `SubscriptionService` handles a payment gateway timeout. Which type of substitution should replace the dependency? When is a real sandbox needed?

**Self-check hint:** A stub/mock or simulator that can intentionally generate a timeout for unit/integration tests. Use a real sandbox when verifying actual provider protocols and integration; do not replace the subject under test.

### Exercise 4 — Creating Initial State

You need to test cancelling a paid order. Should you update the database directly to set status to `PAID`?

**Self-check hint:** If the goal is solely cancellation logic and a `PAID` fixture is already verified, a dedicated fixture/setup with clear provenance can be used. If the goal includes the payment flow transitioning the order to `PAID`, establish the state through the payment behavior or corresponding integration flow. Do not use direct updates to claim the payment flow was tested.

### Exercise 5 — Reproducing a Race Condition

Inventory is 1, yet two concurrent requests both succeed in placing an order. Describe how to control the test to reproduce this intentionally.

**Self-check hint:** Create inventory data of 1; prepare two separate requests; use a barrier or synchronization hook so both pass the read/check point before writing; execute under contention; verify only one request is accepted and final inventory/order states are consistent. Save traces and execution schedules.

## Key Takeaways to Apply

Controllability enables testers to set up the right inputs, timing, states, and dependency conditions to evaluate behavior. Make factors affecting results explicit via parameters, dependency injection, clock abstractions, random seeds, fixtures, and synchronization mechanisms.

Test control must not distort the behavior under test. Keep the subject under test real, substitute dependencies at proper boundaries, verify initial states, and observe results at appropriate points. When a scenario can be recreated and tested intentionally, the team finds rare bugs faster and gains more trustworthy evidence.
