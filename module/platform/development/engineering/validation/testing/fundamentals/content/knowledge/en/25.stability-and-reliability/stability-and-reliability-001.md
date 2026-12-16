# Test Determinism and Repeatability

A test that passes today but fails tomorrow even though the code has not changed makes it hard for the team to tell what is a real regression and what is environmental noise. A test that depends on data from a previous test may pass when running the whole suite but fail when run in isolation. An asynchronous test may read state too early; a test using real time may change its result when crossing midnight; a randomized test may not be reproducible if its seed and execution conditions are not saved.

For test results to be trustworthy, the same software version, the same inputs, and the same initial state must lead to a consistent conclusion under defined conditions. Testers need to control sources of variability, isolate data and dependencies, observe at the right time, and record enough information for others to reproduce a failure.

**Determinism** describes the ability of a test to produce a predictable result when the relevant conditions are the same. **Repeatability** is the ability to re-run a test under the same conditions and obtain a consistent result. **Reproducibility** emphasizes the ability of another person or another environment to reconstruct the conditions and confirm the same phenomenon based on recorded information.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds the foundation of software testing from distinguishing error, defect, and failure to verification, validation, test levels, and test types. Learners practice designing test cases, preparing data and environments, choosing between manual and automated testing, logging defects, and evaluating coverage based on risk. This lesson focuses on determinism and repeatability so that test results can be trusted, compared, and used as evidence.

After this lesson, learners can:

- Distinguish determinism, repeatability, reproducibility, and flaky tests.
- Identify sources of nondeterminism from time, randomness, execution order, shared data, concurrency, and external dependencies.
- Control clocks, seeds, fixtures, environments, and configurations.
- Design isolated tests that can run independently or in parallel without depending on each other.
- Synchronize asynchronous tests using observable conditions and timeouts instead of fixed sleeps.
- Distinguish business retries from test runner retries and avoid masking failures.
- Record sufficient evidence to reproduce failures on another machine or in CI.
- Evaluate flaky tests, classify root causes, and prioritize fixes based on risk.

## 1. Why Does Determinism Matter?

A test is a measurement of software behavior under specific conditions. If conditions are not controlled or the result is governed by unintended random factors, the measurement may not reflect the quality of the version under test.

When tests are stable:

- New failures are more meaningful because there is less noise.
- Developers can trust signals from CI.
- Defects are easier to reproduce and investigate.
- Results can be compared across builds.
- The test suite can run in parallel and scale.
- Test evidence can be reviewed and audited.
- The team spends less time re-running or investigating false failures.

When tests lack determinism:

- A real regression may be treated as flaky and ignored.
- A test may pass due to leftover data from a previous run.
- Results depend on timing, execution order, or the execution machine.
- Others cannot reproduce the failure.
- Retries mask failures and increase feedback time.
- The team loses trust in the pipeline and begins ignoring alerts.

### 1.1. Determinism Does Not Mean Every Run Takes the Same Duration

A test may take 1.2 seconds on one machine and 1.8 seconds on another and still be deterministic if both runs satisfy the functional criteria. Determinism primarily concerns the conclusion and verified behavior, not requiring every operational metric to be identical.

For performance tests, execution time is the subject of measurement, so load, hardware, warm-up, noise, and sampling must be controlled. In that case, results are typically evaluated against distributions or statistical thresholds, rather than requiring an identical absolute number on every run.

### 1.2. A Stable Result Does Not Mean a Good Test

A test that always passes because it has no assertions can be very stable yet produce no evidence. A test that always fails due to misconfiguration is also stable yet useless. Determinism must go together with a proper oracle, appropriate observation, and assertions capable of detecting incorrect behavior.

## 2. Distinguishing Determinism, Repeatability, Reproducibility, and Flakiness

These terms are related but describe different aspects.

| Concept | Meaning | Practical Question |
| --- | --- | --- |
| Determinism | Same relevant conditions produce a predictable result | Given the same code, input, state, and environment, does the test reach the same conclusion? |
| Repeatability | Re-running under the same conditions yields a consistent result | Does re-running on the same machine, same build, and same fixture reproduce the result? |
| Reproducibility | Another person or environment can reconstruct the phenomenon from recorded information | Can a teammate or CI reproduce the failure with the same version and configuration? |
| Flakiness | Unexplained outcome variation across equivalent runs | Why does the same test sometimes pass and sometimes fail? |

### 2.1. Repeatability Within the Same Environment

For example, an API test runs on the same container, the same database fixture, and the same build. If run 20 times, it must produce a consistent result according to the contract.

If the first run passes but the second run fails because the previous test did not clean up data, the test lacks independence and has low repeatability.

### 2.2. Reproducibility Across Environments

For example, a defect appears only in CI and not on a developer's machine. To reproduce it, you need to know:

- The exact commit and build.
- Runtime, dependencies, and container image.
- Operating system, timezone, and locale.
- Configuration and feature flags.
- Test data and seed.
- Execution command, test filter, and parallelism level.
- Logs, traces, and failure timestamp.

Not every environment needs to be byte-for-byte identical. However, factors that can affect the outcome must be recorded or standardized.

### 2.3. Flaky Tests

A flaky test is a test that can produce different outcomes across runs where the code and relevant conditions have not changed significantly. The cause may lie in the test, the product, the environment, or a dependency.

Do not conclude a test is flaky just because it fails once. Gather evidence, re-run in a controlled manner, and identify what changed. A real race condition defect can also cause unstable failures; calling it flaky does not mean it can be ignored.

## 3. Sources of Nondeterministic Results

Sources of variability often appear across multiple layers. A test may be affected simultaneously by clocks, random generators, shared databases, schedulers, and external services.

### 3.1. Real Time

Tests that directly use the system clock may change results depending on:

- Date or time of execution.
- Timezone.
- Daylight saving time in applicable regions.
- Timestamp precision.
- Clock skew between machines.
- Time elapsed between setup and assertion.

For example, a test verifies a coupon expiring at 00:00 on June 15. If run near the boundary, real time may advance between creating the fixture and calling the API.

### 3.2. Random Numbers

Tests generating random data may produce different inputs each run. Without saving the seed or specific data, failures are difficult to reproduce.

Randomness can appear in:

- Test data generators.
- Product algorithms.
- Auto-generated UUIDs or IDs.
- Randomized test order.
- Distributed schedulers or load balancers.
- Mock data generated by a framework.

### 3.3. Test Execution Order

Tests that depend on state created by other tests will produce different results when:

- Run in isolation.
- Run as part of the full suite.
- Run in a different order.
- Run in parallel.
- Re-run after a failing test.

A test should not rely on a previous test having created a user, logged in, or configured data, unless it is an explicitly managed integration scenario.

### 3.4. Shared Data and Leftover State

Resources prone to contention:

- Shared users or tenants.
- Records with unique keys.
- Message queues.
- Files with the same name.
- Shared buckets or directories.
- Caches or sessions.
- Inventory, quotas, and reservations.
- Sandbox data with accumulated state.

Missing cleanup or cleanup in the wrong order can leave subsequent tests with unexpected state.

### 3.5. Concurrency and Race Conditions

Concurrent threads, processes, workers, or requests can change event ordering. A race bug can appear when two operations both read a value and then both update it.

Do not remove all concurrency from tests. If concurrency is a product risk, test it in a controlled manner. The goal is to distinguish:

- Noise from tests competing over data themselves.
- Real race conditions in the product.
- Scheduling differences that do not affect the contract.

### 3.6. Dependencies and Networks

External APIs, DNS, TLS, rate limits, sandboxes, message brokers, or authentication services can be unstable. Tests must know when they are testing the product and when they are testing a dependency.

Test doubles can be used for unit tests, but contract or integration tests are still needed at critical boundaries. Do not assume a stable mock proves the real provider is stable.

### 3.7. Environment and Configuration

Differences can come from:

- Runtime or library versions.
- Locale, encoding, or timezone.
- Environment variables and feature flags.
- Browser or driver.
- Database version, collation, and isolation level.
- Resource limits and CPU scheduling.
- Network proxies and certificates.
- Cache or retry configuration.

A test may be stable on a developer's machine yet fail to reproduce in CI because the two environments are not equivalent.

## 4. Controlling Time in Tests

Business logic should not depend directly on a real clock when tests need to verify a specific point in time.

### 4.1. Injecting a Clock or Time Provider

Instead of calling the system clock in many places, the application can accept a Clock interface or Time Provider. Tests pass a fixed clock.

Illustrative example:

~~~python
class FixedClock:
    def now(self):
        return "2026-06-15T10:00:00Z"

def test_coupon_expired():
    clock = FixedClock()
    service = CouponService(clock=clock)
    coupon = make_coupon(expires_at="2026-06-15T09:59:59Z")

    result = service.validate(coupon)

    assert result.is_valid is False
    assert result.reason == "EXPIRED"
~~~

The example uses time strings for illustration; in real code, use timezone-aware time types and explicit comparisons.

### 4.2. Testing Before, At, and After Boundaries

For a coupon expiring at T, design cases for:

- T minus one unit of precision: still valid if the rule allows.
- Exactly T: result according to inclusive or exclusive rules.
- T plus one unit: expired.

Clearly determine whether the contract is **now < expiresAt** or **now <= expiresAt**. Do not assume boundary handling.

### 4.3. Controlling Timezone and Formatting

- Use timezone-aware timestamps or an explicit UTC convention.
- Convert at boundaries according to the business timezone.
- Do not rely on the execution machine's default timezone.
- Specify date formats and locales.
- Check leap days and date transitions if relevant.
- Avoid lexicographical string comparison of dates if the format does not guarantee chronological order.

### 4.4. Controlling Timeouts and Deadlines

Tests waiting for an asynchronous state should use bounded deadlines and an appropriate clock. Distinguish test harness timeouts from product request timeouts.

Explicitly specify:

- Maximum wait duration.
- Completion condition.
- Final state upon timeout.
- Number of polls or retries.
- Dependency execution duration if observable.

## 5. Controlling Randomness and Seeds

Random data is useful for expanding the input domain, especially in property-based testing and fuzz testing. However, random tests must be reproducible.

### 5.1. Using a Recordable Seed

A seed initializes a random number generator. When a failure occurs, record the seed so the corresponding data sequence can be regenerated.

Example:

~~~python
seed = 481516
rng = Random(seed)
payload = generate_order(rng)

result = validate_order(payload)

assert result.is_valid == expected_validity(payload)
~~~

Real tests need to record the generated payload, seed, generator version, and configuration parameters. A seed alone may not suffice if there are multiple random generators or if the generator call order changes.

### 5.2. Using Dedicated Generators Instead of Global Random State

A shared random generator can have numbers consumed by other tests, causing the result sequence to change with execution order. Creating a dedicated generator per test or per property run isolates the source of randomness.

### 5.3. Recording Inputs on Failure

When a random test fails, save:

- The seed.
- The specific generated input.
- The generator and algorithm versions.
- Bound or value-range parameters.
- The loop count or iteration index.
- The build, environment, and test configuration.

The concrete input is useful evidence even when the seed can no longer regenerate it because the generator has changed.

### 5.4. Shrinking and Minimizing Inputs

Property-based testing can often shrink a failing input to find the simplest case that still reproduces the failure. For example, a 100-line-item list might be shrunk to two lines that trigger a summation bug.

When logging a defect, save both the original input and the shrunk input, along with the seed and run metadata. Do not save only a "property failed" message.

### 5.5. Do Not Eliminate Randomness From All Tests

Randomness can help explore diverse inputs and uncover unexpected defects. What is required:

- Clear oracles or properties.
- Reproducible seeds and inputs.
- Limits on iteration count and execution time.
- A way to minimize failures.
- Classification between product bugs and generator bugs.

## 6. Isolated and Reproducible Test Data

Test data should be purposefully created, have a clear initial state, and not depend on previous runs.

### 6.1. Arrange Data Directly Inside the Test

Each test should prepare the data it needs, or use a shared fixture with a clear contract and invariants. Avoid depending on pre-existing manually created data that is not verified.

Examples:

- Create a dedicated user for an authorization test.
- Create a dedicated order for an order-cancellation test.
- Seed a catalog with a specific version.
- Prepare exact inventory quantities needed for the check.
- Create a course with explicit capacity and state.

### 6.2. Verify Preconditions

Before Act, verify the fixture is in the expected state:

- The coupon is actually active or expired.
- The user has the right role.
- Inventory has the exact quantity.
- No duplicate record already exists.
- The queue or topic has no old messages from other tests.

A fixture's name does not replace evidence of its actual state.

### 6.3. Use Unique Data and Namespaces

When tests run in parallel, unique IDs or namespaces prevent collisions. Run IDs, test IDs, or dedicated tenants can be used, provided generated values can be recorded and cleaned up.

Do not use plain timestamps as unique IDs if multiple tests can create data within the same timestamp precision.

### 6.4. Safe Cleanup

Cleanup must:

- Execute even when assertions fail.
- Delete in dependency order.
- Never delete shared data.
- Be idempotent (repeatable).
- Not mask the primary failure.
- Save evidence before deletion if investigation is needed.

For irreversible operations, use an appropriate sandbox or simulation mechanism.

### 6.5. Avoid Order-Dependent Tests

A test should be able to run independently. If a test requires a sequence of business steps, group those steps into an intentional scenario rather than depending on another test case.

Independence can be verified by:

- Running the test in isolation.
- Running tests in random order.
- Running the test repeatedly.
- Running in parallel when appropriate.
- Running the suite against a clean database.

If results change, look for shared state or hidden dependencies.

## 7. Controlling the Environment for Reproducibility

A test environment does not need to match production in every detail, but it must be compatible with the claim under test and clearly described.

### 7.1. Versions and Configuration

Record:

- Commit or build ID.
- Runtime and dependency versions.
- Container image or OS.
- Database engine and version.
- Browser and driver if UI tests exist.
- Feature flags.
- Locale, encoding, and timezone.
- Timeout, retry, and concurrency configuration.

### 7.2. Immutable Configuration

Prefer versioned configuration loaded reproducibly. Avoid manually modifying a shared environment without recording the change.

If secret configuration is needed:

- Use a secret manager or secure provisioning mechanism.
- Never write secrets to logs.
- Use dedicated credentials for tests.
- Restrict permissions and lifetimes.
- Revoke them when no longer needed.

### 7.3. External Dependencies

For unit tests, use test doubles to isolate dependencies. For contract/integration tests, use a sandbox or managed test service.

Explicitly record:

- Whether the dependency is real or simulated.
- Endpoint and contract version.
- Sandbox data.
- Rate limits or quotas.
- Service status at execution time.

If a test fails because a provider is unavailable, do not immediately conclude the product has a defect. Nor should you change the test to Pass; report Error or Inconclusive per convention and save evidence.

### 7.4. Hermetic Tests

A hermetic test is isolated from unnecessary external dependencies and can run in a controlled environment. A hermetic unit test typically does not depend on networks, real clocks, shared data, or external filesystems.

Not every integration test needs to be strictly hermetic. For integration tests, dependencies are part of what is being tested. What matters is knowing which dependencies are included, their conditions, and how to reproduce the environment.

## 8. Handling Asynchrony and Concurrency

### 8.1. Wait on Conditions Instead of Fixed Sleeps

A worker may process an event after a few hundred milliseconds or a few seconds. A fixed 500 ms sleep may be too short in CI and too long on a fast machine.

Prefer waiting on a condition with a timeout:

~~~python
deadline = monotonic_now() + 5.0
while monotonic_now() < deadline:
    state = repository.get(order_id).status
    if state == "CONFIRMED":
        break
    wait_for_next_poll()

assert state == "CONFIRMED"
~~~

This is pseudocode. The implementation must handle cases where the repository returns an error, data does not exist yet, and timeouts; never use a stale `state` value if the final read failed.

### 8.2. Synchronize with Barriers or Latches

When testing race conditions, you need to control when actors start to create intentional contention. Barriers or latches bring two requests to a critical point together before continuing.

Tests should record:

- Initial state.
- Number of actors.
- Synchronization point.
- Result of each actor.
- Final state.
- Invariant to be protected.

### 8.3. Distinguish Test Races from Product Races

A race in tests can happen when multiple tests modify the same record. A race in the product occurs when two valid user operations violate an invariant.

To distinguish them:

- Isolate test data.
- Use unique IDs and namespaces.
- Check logs and correlation IDs.
- Run dedicated concurrency tests with defined initial data.
- Verify the final state from an authoritative source.

Do not solve a product race by serializing all tests if concurrency is a real risk that needs testing.

### 8.4. Eventual Consistency

If the contract allows delayed updates, tests must verify state convergence within a defined deadline rather than demanding immediacy. Specify:

- Expected final state.
- Acceptable deadline.
- How progress is observed.
- Behavior upon exceeding the deadline.
- Possible intermediate states.

Do not wait indefinitely and do not ignore timeouts.

## 9. Retries: When Are They Helpful and When Do They Mask Bugs?

Retries are a common source of misunderstanding in testing. Distinguish application-level retries from test-runner retries.

### 9.1. Product-Layer Retries

Business or technical retries may be part of the contract—for example, a client retrying a request on transient errors. Tests need to verify:

- Which conditions allow retries.
- Maximum retry count.
- Backoff and time limits.
- Idempotency to avoid duplicate side effects.
- Handling when the previous attempt's outcome is unknown.
- Final outcome when retries are exhausted.

This is product behavior and must be tested explicitly.

### 9.2. Test Runner Retries

A test runner may re-run a test after a failure. This sometimes helps collect more information about instability, but it does not make the initial failure disappear.

If used:

- Limit retry count.
- Preserve the first run's outcome.
- Record the retry reason.
- Track which tests retry frequently.
- Do not count a retried test as a clean Pass if policy requires first-run stability.

### 9.3. Retries Do Not Replace Investigation

If a test fails 1 in 10 runs, find the source of variability. It could be a real race condition, shared data, a too-short timeout, or an unstable dependency. Simply increasing timeouts or retry counts can mask defects and slow down CI.

### 9.4. Idempotency When Retrying Operations with Side Effects

For operations like creating payments, sending emails, or reserving resources, retries can cause duplicate side effects without idempotency. Tests should check:

- The same idempotency key does not create two logical transactions.
- Retried requests return a consistent result per the contract.
- Requests with different keys are processed independently.
- A timeout after the provider has already processed the request does not create a duplicate transaction.

## 10. Designing Reproducible Tests

A test case can be described using the following elements:

| Component | Details to Record |
| --- | --- |
| Claim | Behavior or invariant to verify |
| Build | Commit, version, or artifact |
| Environment | OS, runtime, database, browser, config |
| Input | Payload, fixture, and seed |
| Initial state | Verified starting state |
| Action | Executed command or operation |
| Observation | Response, state, event, log, or metric |
| Oracle | Source determining the correct result |
| Timing | Clock, timezone, deadline, timeout |
| Concurrency | Actor count, parallelism level, sync points |
| Outcome | Pass, Fail, Error, Skipped, or Inconclusive |
| Artifacts | Logs, traces, screenshots, payloads, reports |

### 10.1. Record Commands and Run Filters

Do not just write "ran unit tests." Record the exact command, test filter, profile, relevant environment variables, and parallelism level. Two different commands may run different test subsets or configurations.

### 10.2. Save Specific Inputs

If a test generates data, save the actual payload alongside the seed. If data contains sensitive information, mask it or use synthetic data before sharing.

### 10.3. Save Initial State

Record the state needed to reproduce: relevant records, feature flags, inventory, queue offsets, or sandbox state. There is no need to dump the entire system if only a small subset is relevant.

### 10.4. Failure Evidence

Collect:

- Test ID and run attempt.
- Timezone-aware timestamp.
- Build and environment.
- Seed and input.
- Expected and actual.
- Stack trace.
- Logs with correlation IDs.
- Redacted request/response.
- State before and after the operation.

Evidence must be sufficient for reproduction without exposing secrets or personal data.

## 11. Methodical Investigation of Flaky Tests

Do not fix a flaky test by increasing timeouts or retries before knowing the cause. Use a structured process.

### Step 1: Confirm the Phenomenon

Re-run in a controlled manner with the same build, input, and configuration. Record Pass/Fail for each run. Do not change multiple factors at once.

### Step 2: Classify Sources of Variability

Check these categories:

- Time and timezone.
- Randomness and seed.
- Shared data.
- Execution order.
- Concurrency.
- Dependency/network.
- Environment and configuration.
- Insufficient oracle or observation.

### Step 3: Isolate

Run the test alone, run the suite in a different order, and run in parallel or sequentially under controlled conditions. Each experiment needs a clear hypothesis to pinpoint the source.

### Step 4: Narrow Down

Reduce inputs, actor count, or step count while preserving the failure. Disable unrelated dependencies one by one if the goal is finding the source of noise.

### Step 5: Fix the Root Cause

Examples:

- Inject a clock instead of using real time.
- Use a dedicated RNG and save the seed.
- Create isolated fixtures.
- Wait on conditions instead of sleeping.
- Synchronize concurrency using barriers.
- Isolate dependencies or add contract tests.
- Standardize timezone and environment versions.

### Step 6: Verify the Fix

Re-run:

- The failing test.
- Related tests sharing the same boundary.
- The test in isolation and within the suite.
- In parallel if relevant.
- A controlled number of repetitions to evaluate stability.

### Step 7: Monitor

Track flaky rate, retries, investigation time, and quarantined tests. If unexplained failures persist, do not mark the issue as resolved.

## 12. Testing the Stability of the Test Suite Itself

A test suite is also a system that needs testing.

### 12.1. Isolated Execution

Run each test individually to detect tests missing setup or depending on prior state.

### 12.2. Randomized Order Execution

Randomize execution order to find order-dependent tests. When a failure appears, save the seed or actual order to reproduce it.

### 12.3. Repeated Execution

Run critical tests multiple times under equivalent conditions. An unstable failure rate is a signal to investigate, though repetition count does not replace root-cause analysis.

### 12.4. Parallel Execution

Run in parallel to detect resource collisions and races in the test harness. If a test is not designed for parallel execution, document the limitation and reason; do not assume all tests are parallel-safe.

### 12.5. Clean Environment Execution

Create a fresh database/container or namespace to verify tests do not rely on stale state. Compare with long-lived environments to spot leftover data.

## 13. Measuring Stability and Managing Flaky Tests

### 13.1. Useful Metrics

- Pass/Fail rate across equivalent runs.
- Confirmed flaky rate.
- Rate of tests requiring retries.
- Number of quarantined tests.
- Mean time to investigate failures.
- Failure reproducibility rate in other environments.
- Suite duration and variance.
- Number of real defects detected after noise reduction.

### 13.2. Status Classification

| Status | Meaning |
| --- | --- |
| Pass | Assertions executed and succeeded |
| Fail | Assertions indicate incorrect behavior |
| Error | Test did not complete due to harness, environment, or non-business errors |
| Skipped | Test skipped per condition or configuration |
| Inconclusive | Insufficient evidence to draw a conclusion |
| Flaky suspected | Signs of changing outcomes across runs |
| Quarantined | Test temporarily isolated under management; not counted as Pass |

Never merge Error, Skipped, Inconclusive, or Quarantined into Pass.

### 13.3. Time-Bounded Quarantine

If a test must be quarantined:

- Assign an owner.
- Record the reason and evidence.
- Assess release impact.
- Set a review deadline.
- Create a tracking issue.
- Keep the test in reports with a clear status.

Quarantine is a temporary measure, not a way to suppress failure signals.

## 14. Practical Example: Testing Expiration and Timezones

Requirement: a coupon is valid until 23:59:59 in the business timezone. After that point, the coupon must be rejected.

### 14.1. Nondeterministic Test

~~~python
def test_coupon_expiry():
    coupon = make_coupon(expires_at=system_now() + one_minute())
    assert service.validate(coupon).is_valid
~~~

The test may fail if execution takes longer than one minute or if clocks differ. Both fixture and assertion depend on real time.

### 14.2. Clock-Controlled Test

~~~python
def test_coupon_valid_before_expiry():
    clock = FixedClock("2026-06-15T23:59:58+07:00")
    coupon = make_coupon(expires_at="2026-06-15T23:59:59+07:00")

    result = service(clock).validate(coupon)

    assert result.is_valid is True
~~~

### 14.3. Testing At and After the Boundary

Create separate tests for:

- 23:59:58: valid.
- 23:59:59: outcome per confirmed inclusive/exclusive rule.
- 00:00:00 next day: expired.

Convert times properly to UTC when the system stores UTC. Check both the business timezone and the execution environment's timezone to catch wrong assumptions.

## 15. Practical Example: Randomized Testing for Summation

An order total calculation function takes a list of line items, quantities, unit prices, discounts, and taxes.

### 15.1. Properties to Protect

Example properties:

- The total is non-negative if all components per contract are non-negative.
- Adding a positive-value line item does not decrease the pre-tax subtotal, unless a threshold discount rule applies.
- The result must match an independent calculation model and rounding rules.

Do not use the production function itself as the oracle for the property.

### 15.2. Seeded Data Generation

Each iteration uses its own generator, recording the seed and payload. If the test fails, save the concrete input to create a deterministic regression test.

### 15.3. Shrinking Failures

If a bug appears with 30 line items, reduce item counts and values to find a minimal case. A regression test can be created from the shrunk input alongside the general property test.

### 15.4. Bounds and Controls

Set appropriate iteration counts and timeouts. Never let randomized tests create real transactions, send emails, or mutate external resources. Use safe fixtures and environments.

## 16. Practical Example: Two Concurrent Reservation Requests

Requirement: if one spot remains, at most one of two concurrent requests may be confirmed.

### 16.1. Initial State

- Course capacity is 10.
- 9 valid enrollments already exist.
- Two requests belong to two different learners.
- Both are eligible.

### 16.2. Creating Controlled Concurrency

1. Prepare two independent actors.
2. Synchronize so both requests start nearly simultaneously.
3. Capture responses and correlation IDs.
4. Wait for transactions to complete.
5. Read the count of valid enrollments from the database.

### 16.3. Assertions

- Exactly one request is confirmed if the contract requires a successful reservation for one person.
- The other request receives a sold-out or contention error per the contract.
- Total valid enrollments do not exceed 10.
- No duplicate reservations or events exist.

### 16.4. Reproduction and Investigation

Record the seed or schedule if supported by the tool, initial state, actor count, start timestamps, and traces. Do not save only the responses of the two requests; the final state is critical evidence.

## 17. Common Mistakes

- **Using real time in every test:** tests change depending on when they run.
- **Not saving seeds:** random failures cannot be reproduced.
- **Using a global RNG:** test order changes generated data.
- **Sharing fixtures:** isolated runs and suite runs produce different results.
- **Missing cleanup:** stale state makes subsequent tests pass or fail erroneously.
- **Using fixed sleeps:** asynchronous tests become flaky and slow.
- **Unconditional retries:** masks real failures.
- **Serializing all tests:** avoids harness collisions but misses concurrency defects.
- **Not recording environment:** cannot tell what difference caused CI failures.
- **Saving only final logs:** lacks inputs, initial state, and traces needed for reproduction.
- **Confusing dependency errors with product defects:** failing to classify Error vs. Fail.
- **Indefinite quarantine:** the suite gradually loses protective coverage with no one tracking it.
- **Equating stability with correctness:** a test can always pass while having meaningless assertions.

## 18. Checklist for Designing Deterministic and Repeatable Tests

### Inputs and State

- [ ] Test has clear claim, oracle, and assertions.
- [ ] Initial data is created or verified inside the test.
- [ ] Test does not depend on state from other tests.
- [ ] IDs, namespaces, and shared resources are isolated.
- [ ] Random seeds and concrete inputs are saved when needed.

### Time and Synchronization

- [ ] Clocks and timezones are controlled.
- [ ] Time boundary values are clearly defined.
- [ ] Asynchronous tests wait on conditions with timeouts.
- [ ] Concurrency is controlled or tested intentionally.
- [ ] Retries are bounded and do not mask failures.

### Environment and Dependencies

- [ ] Build, runtime, dependencies, and config are recorded.
- [ ] Real dependencies, sandboxes, and test doubles are distinguished.
- [ ] Locale, encoding, and timezone are standardized when relevant.
- [ ] Secrets and sensitive data are protected.
- [ ] Cleanup is safe, repeatable, and does not delete necessary evidence.

### Results and Reproducibility

- [ ] Test can run isolated, within the suite, and in different orders.
- [ ] Can run in parallel if the test is designed for concurrency.
- [ ] Failures save inputs, seeds, initial state, build, and traces.
- [ ] Pass, Fail, Error, Skipped, Inconclusive, and Quarantined are distinguished.
- [ ] Flaky tests have an owner, root cause, or investigation plan.
- [ ] Retries or quarantine are not used to hide risk.

## Conclusion

Determinism and repeatability are the foundation for treating test results as trustworthy evidence. To achieve them, control time, randomness, data, execution order, concurrency, dependencies, and environments, while observing the right state with a clear oracle. Tests must prepare and isolate their own data, save seeds and inputs when using randomness, wait on asynchronous conditions with timeouts, and record builds and configurations so others can reproduce failures. Retries are only an investigative aid or part of a business contract—never a way to turn a Fail into a Pass. A good suite is both stable and sensitive to defects, and honestly reports every inconclusive state.
