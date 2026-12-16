# Flaky Tests: Changing Outcomes When Relevant Conditions Are Uncontrolled

## Learning Objectives

A test run multiple times against the same product version and objective sometimes passes and sometimes fails, even though the team has identified no change explaining the outcome. This is a sign of a flaky test. The phenomenon erodes trust in the test suite, making it hard for the team to know whether a failure is a new defect or merely noise from data, environment, timing, or the test itself.

A flaky test is not merely a "hard-to-run" test. It is a problem of determinism and evidence reliability. In some cases the fault lies in the testware or environment; in others, instability reflects a real product defect such as a race condition or flawed asynchronous handling. Therefore, root causes must be investigated rather than automatically dismissing the result.

After this lesson, learners can:

- Explain flaky tests and distinguish them from reliably reproducible defects, environment errors, and poorly designed tests.
- Identify sources of unstable outcomes such as timing, concurrency, shared data, execution order, randomness, and external dependencies.
- Collect sufficient evidence to compare execution runs.
- Reproduce in a controlled manner by fixing data, clocks, seeds, and environments.
- Use condition waits, synchronization, and isolation instead of arbitrary sleeps.
- Evaluate retries, quarantine, and returning tests to the main suite.
- Measure flaky rates and prioritize fixes based on impact.
- Preserve the meaning of the first-attempt outcome and prevent retries from masking failures.

## 1. What Is a Flaky Test?

A **flaky test** is a test with unstable outcomes across runs when conditions are presumed equivalent and no intentional change explains the difference. Same test, same build, same logical data, and same expected conditions—yet the outcome can change.

Examples:

- A login test passes in 8 runs but fails on the 9th because the request occasionally times out.
- An email verification test occasionally fails because the message arrives after the assertion runs.
- An inventory test passes when run alone but fails when run in parallel with another test sharing the same product.
- A UI test occasionally clicks the wrong element because the page has not finished rendering.

Not every failure that appears once and vanishes is a flaky test. A defect may manifest only when a specific condition occurs, and a re-run fails to reproduce it because that condition changed. Until equivalent conditions are established, do not jump to concluding it is a flaky test.

### 1.1. Test Determinism

A test is deterministic when the same inputs and controlled relevant conditions lead to the same observable outcome. This does not mean every run must have the same execution time or the same random IDs. It means irrelevant differences do not alter the test's conclusion.

For example, a test checking addition should not depend on the runner machine's timezone. A test checking token expiration needs to control the clock. A test checking message processing needs to define the condition under which a message counts as processed.

### 1.2. How Flaky Tests Affect Evidence Quality

When tests are unstable:

- A failure can create a false alarm and slow down investigation.
- A pass after retry can mask a defect.
- The team may ignore alerts because they grow accustomed to noise.
- Pipelines waste time re-running multiple times.
- Developers struggle to trust regression results.
- Coverage reports may overestimate actual verification confidence.

A large but unstable suite can provide poorer evidence than a smaller suite with trustworthy, traceable results.

## 2. Distinguishing Flaky Tests from Other Error Types

Before fixing, classify the problem properly. Unstable outcomes can originate from the test, the product, the environment, or a combination of them.

| Type | Symptoms | Investigation Direction |
| --- | --- | --- |
| Reliably reproducible defect | Same conditions consistently produce the same deviation | Check product logic, requirements, and data |
| Flaky test due to testware | Incorrect assertions, selectors, setup, or waits | Check scripts, oracles, fixtures, and synchronization |
| Flaky test due to environment | Changing resources, services, or configuration | Compare builds, load, dependencies, and config |
| Timing-nondeterministic defect | Race condition or state contention | Investigate concurrency and event ordering |
| Unstable data | Shared fixtures, stale data, or exhausted quotas | Check seeds, resets, and namespaces |
| External dependency | Unstable partner APIs, sandboxes, or network responses | Check contracts, timeouts, and service status |

### 2.1. Flaky Does Not Mean False Positive

A test may fail only when two requests arrive nearly simultaneously. That can be a real defect in locking or transaction handling. When the test is re-run without contention, it passes. The fact that the outcome changed does not invalidate the original failure.

Therefore, ask:

- What condition differed between the PASS and FAIL runs?
- Does the test control that condition?
- Does product behavior violate requirements when that condition occurs?
- Is there evidence of invalid state or side effects?

### 2.2. Distinguishing from Tests with Wrong Expected Results

If the expected result is wrong or unclear, a test may fail consistently even when the product behaves correctly. That is an oracle or test design error, not necessarily flakiness. When expected results vary depending on who runs the test, standardize the rules before assessing stability.

## 3. Common Sources of Flaky Tests

### 3.1. Timing and Asynchronous Processing

A test sends a request and waits a fixed duration before checking state. If the system processes fast, it passes; if load is high or queues are slow, it fails.

Common causes:

- Fixed sleeps that do not reflect completion conditions.
- UI not yet finished rendering.
- Background jobs not yet processing messages.
- Caches or read replicas not yet updated.
- Callbacks arriving after assertions.
- Timeouts too short or mismatched with the environment.

The solution is to wait on meaningful conditions with finite timeouts and capture state when time expires.

### 3.2. Race Conditions and Concurrency

Two tests or two requests can read and then update a resource concurrently. Outcomes depend on scheduler ordering or commit timing.

Examples:

- Two tests both consuming the last redemption of a promo code.
- Two requests ordering a product when inventory is 1.
- One test deleting an account while another test is logging into it.
- Two workers writing to the same file or the same record.

If concurrency is the test objective, control and observe it intentionally. If it is not the objective, isolate resources or run sequentially where isolation is not possible.

### 3.3. Shared or Unreset Data

Tests may depend on data created by previous runs:

- Locked accounts.
- Exhausted quotas.
- Already created orders.
- Used promo codes.
- Stale messages left in queues.
- Duplicate records in the database.

When setup fails to bring data to a known state, tests become dependent on order and environment history.

### 3.4. Execution Order and Hidden Dependencies

A test passes when run after test A but fails when run standalone, or vice versa. This usually indicates the test shares state, global variables, caches, configurations, or fixtures.

A test must prepare its own preconditions. Never rely on a preceding test to create required data or configuration.

### 3.5. Randomness and Randomly Generated Data

Tests using random data can hit rare edge cases. Without saving the random seed and concrete input, failures are difficult to reproduce.

Even when the seed is saved, changing the generator, call order, or library version can alter the sequence of values. Save the failing input, generator/version, and seed if applicable.

### 3.6. Time, Timezones, and Calendars

Tests involving expiration, schedules, recurring billing, or reports can depend on:

- System clock.
- Runner machine timezone.
- Daylight saving time where applicable.
- Day, month, and year boundaries.
- Timestamp precision in seconds versus milliseconds.
- Holidays or business calendars.

Tests should use simulated clocks or fixed timestamps when appropriate, while recording timezones and time units.

### 3.7. Network and Dependent Services

Networks have latency and transient errors. External services may throttle requests, enter maintenance, or change responses. Sandboxes may be less stable than internal test environments.

Do not assume every connection error is a product defect. Yet do not ignore retry, timeout, or unknown-state handling errors if those are the product's responsibility.

### 3.8. Resources and Environment Load

Tests can become unstable when:

- CPU or memory is contended.
- Disk or connection pools are exhausted.
- Containers start slowly.
- Ports are already occupied.
- Disk space is insufficient.
- CI runners differ in specs from developer machines.

Record resource usage and execution duration per run to separate environment issues from logic bugs.

### 3.9. UI, Selectors, and Animations

UI tests can depend on:

- Non-unique or position-based selectors.
- Obscured or not-yet-interactive elements.
- Incomplete animations.
- Lazy-loaded content.
- Differing viewports, fonts, or resolutions.
- Changing focus or hover states.

Prefer locators by role, label, or stable identifier; wait for interactive conditions instead of sleeping.

## 4. Diagnosing by Comparing Runs

One FAIL run and one PASS run are the starting point of an investigation, not a conclusion. Collect metadata to find differences.

### 4.1. Save Metadata for Each Run

Record:

- Execution ID, test ID, and test suite.
- Build, commit, and test code version.
- Environment profile and key configuration.
- Dataset/fixture version and resource IDs.
- Random seed and concrete inputs if applicable.
- Timestamp, timezone, and clock mode.
- Worker, execution order, and concurrency level.
- Retry count and outcome of each attempt.
- Logs, traces, screenshots, and requests/responses.

Never store secrets or real personal data in artifacts. Use safe references and mask sensitive information.

### 4.2. Compare PASS and FAIL Runs

Build a difference table:

| Factor | PASS Run | FAIL Run | Question |
| --- | --- | --- | --- |
| Build | 4.8.2 | 4.8.2 | Is it the same artifact? |
| Dataset | orders-v3 | orders-v3 | Is it the same initial state? |
| Worker | 1 | 4 | Is there a race or shared resource? |
| Timestamp | 10:00 UTC | 10:03 UTC | Is it near an expiration boundary? |
| Dependency | Stable sandbox | Timeout | External failure or flawed retry handling? |
| Test order | Run standalone | Run after suite | Dependency on prior state? |

Do not compare only environment labels. Check actual configuration and state at runtime.

### 4.3. Controlled Repeated Execution

A test can be re-run to estimate instability, but keep relevant conditions constant and record each run's result.

Examples:

- Run standalone with fresh fixtures.
- Run within the suite.
- Run in parallel with other workers.
- Run on the same build and same profile.
- Run with a fixed random seed.

Change one factor at a time to identify the relevant variable. Changing build, data, runner, and config simultaneously makes results hard to interpret.

### 4.4. Reproduce the Failing Condition

Once you have a hypothesis, recreate conditions as close as possible to the FAIL run:

1. Use the exact build and test version.
2. Restore fixtures and initial state.
3. Fix clocks or random seeds where relevant.
4. Recreate concurrency or event ordering.
5. Collect complete logs and traces.
6. Re-run and verify the failure still occurs.

If the failure vanishes, document the difference. Do not automatically close the defect or delete original artifacts.

## 5. Making Tests Stable by Controlling Time

### 5.1. Condition Waits Instead of Arbitrary Sleeps

Instead of waiting a fixed 5 seconds before reading state, wait until the required condition holds or a timeout expires:

~~~python
deadline = monotonic_now() + 10
while monotonic_now() < deadline:
    state = read_order_state(order_id)
    if state == "PAID":
        break
    wait_briefly()
else:
    raise TimeoutError("Order did not reach PAID")
~~~

This is illustrative pseudocode. In projects, use wait helpers with clear polling intervals and timeouts. Upon timeout, record the final state, request ID, and relevant logs.

### 5.2. Choose Evidence-Based Timeouts

Timeouts should be based on SLAs, environment characteristics, and test objectives. Too-short timeouts cause false failures; too-long timeouts slow pipelines and hide issues.

Distinguish:

- Request timeout.
- Asynchronous state wait timeout.
- Overall test deadline.
- Environment startup timeout.

Each timeout needs a meaningful error message indicating what failed to complete.

### 5.3. Simulated Clocks

For time-dependent tests, use a controllable clock to:

- Set the current instant.
- Advance the clock in steps.
- Test before, at, and after deadlines.
- Reproduce month-end dates or leap years.

Do not change the runner's shared system clock if it can affect other tests. Prefer clock injection in the component under test.

### 5.4. Avoid Animation and Rendering Dependencies

For UI tests:

- Wait for elements to be visible and interactive.
- Wait for responses or loading states to finish.
- Use stable semantic locators.
- Disable animations in the test environment if appropriate without defeating the test objective.
- Record viewport and browser.

## 6. Controlling Data and State

### 6.1. Test-Independent Fixtures

Each test should create its own data or use immutable fixtures. For mutable data like balances, quotas, inventory, and order status, prefer execution-scoped namespaces.

### 6.2. Safe Setup and Cleanup

Setup must establish a known state and verify it afterward. Cleanup deletes only resources owned by the test, is idempotent, and does not mask the primary failure.

If a test is killed abruptly, use TTLs, leases, or cleanup jobs for orphaned resources. Never delete shared data using broad queries.

### 6.3. Check for Order Dependencies

Run tests:

- Individually.
- In reverse order.
- In random order.
- Within the full suite.
- In parallel if the suite supports it.

If only one order fails, look for state or resources left behind by preceding tests.

### 6.4. Reset Caches and Queues

Leftover cache entries or queue messages can cause tests to read stale data or process messages from another run. Use separate keys, topics, or correlation IDs; delete or reset by namespace; verify state before starting.

## 7. Controlling Randomness and Concurrency

### 7.1. Save Random Seeds and Inputs

For property-based testing or fuzzing, save:

- Random seed.
- Generator and version.
- Iteration count and data bounds configuration.
- Concrete failing input.
- Test code version.

Concrete inputs matter because changing generator call order can alter the random sequence even with the same seed.

### 7.2. Minimize Inputs

If a large input causes a failure, gradually reduce elements, length, or structure, re-running after each change. Keep both the original and minimized versions. Never mark an input as minimized if the failure has disappeared.

### 7.3. Control Concurrency

For race issues:

- Use barriers or latches to control timing.
- Record worker count and event ordering.
- Allocate separate resources unless testing contention.
- Read state before and after operations.
- Repeat under controlled execution schedules.

Sleeping does not guarantee two workers actually run concurrently. Observable synchronization points are needed.

### 7.4. Distinguish Concurrency Flakiness from Concurrency Defects

If two requests concurrently order the last item and the system creates two orders exceeding stock, that can be a product defect. If two tests accidentally share a fixture and delete each other's data, that is a testware isolation bug. Verify data ownership boundaries and business outcomes before classifying.

## 8. External Dependencies and Environments

### 8.1. Stubs, Fakes, and Sandboxes

For external dependencies, stubs or fakes can control responses in unit/component tests. Integration tests must verify contracts against real services or suitable sandboxes.

When using a sandbox, document limits on load, quota, state, and stability. Never let tests depend on shared sandbox data if the provider can alter it.

### 8.2. Application-Layer Retries

Retry is product behavior that needs testing. Do not simply increase test runner retries to make the pipeline green.

If the product retries requests:

- Verify which error types are retried.
- Check retry count and intervals.
- Check idempotency.
- Verify no duplicate side effects are created.
- Record state when timeouts occur after commit.

### 8.3. Runner Configuration and Resources

Record key configuration: CPU/memory limits, worker count, runtime versions, browser, locale, timezone, endpoints, and feature flags. If failures appear only on heavily loaded runners, inspect resources before arbitrarily increasing timeouts.

## 9. Evaluating Retries and Quarantine

Retries and quarantine can help keep pipelines running during investigation, but they must not erase stability data.

### 9.1. Retries Do Not Turn Failures into PASS

If the first attempt fails and the second passes, the result must record:

- Attempt 1: FAIL.
- Attempt 2: PASS.
- Summary: flaky/retried, needs investigation.

Never display only the final PASS status while erasing traces of the first attempt. Otherwise, defects or testware issues can be hidden.

### 9.2. When to Use Retries?

Retries can be useful to:

- Gather more evidence on unstable failures.
- Determine reproduction rates.
- Temporarily reduce pipeline disruption while an issue is tracked.

Retries should not be a long-term fix for unstable tests. Retry counts must be bounded and each attempt's result saved.

### 9.3. Quarantining Tests

Quarantine isolates an unstable test from the main gate during investigation. When quarantining:

- Record test ID and reason.
- Assign an owner.
- Create a tracking issue.
- Document reduced test scope.
- Set a review deadline.
- Run in a separate job if evidence collection is still needed.

Never delete tests or silently ignore them. Quarantine means the main suite currently does not use that test as a gate, and coverage risk must be reported.

### 9.4. Criteria for Returning a Test

Before removing quarantine:

- Root cause is identified or risk is controlled.
- Test has clear setup, data, and oracle.
- Repeated runs succeed in the target environment.
- Tested standalone and within the suite.
- Tested in parallel if relevant.
- Artifacts and per-attempt statuses are traceable.

Do not require a fixed number of PASS runs as absolute proof. Choose run counts and conditions appropriate to the risk.

## 10. Measuring Flaky Rate and Prioritizing Fixes

Measurement reveals impact and identifies which tests need attention first.

### 10.1. Flaky Rate

A simple metric is:

\[
\text{Flaky rate} =
\frac{\text{executions with outcome changes across attempts}}
{\text{total evaluated executions}}
\times 100\%
\]

The denominator definition must be consistent. It can be measured per test, per execution, or per pipeline. State the time window, run count, and retry handling rules.

### 10.2. Additional Metrics

- Rate of initial FAIL followed by PASS after retry.
- Number of unique flaky tests.
- Number of pipeline blocks caused by flaky tests.
- Mean investigation time.
- Quarantined test rate.
- Age of unresolved flaky issues.
- Proportion of failures classified as product, testware, or environment.

### 10.3. Impact-Based Prioritization

Prioritize fixing:

1. Tests critical to transactions, security, or data integrity.
2. Tests frequently blocking pipelines or generating false alerts.
3. Tests whose unstable failures mask real defects.
4. Tests fixable with simple setup, selector, or synchronization improvements.
5. Lower-frequency or lower-risk tests.

Do not rank solely by frequency. A rare flaky test involving payments or authorization can still carry high impact.

## 11. End-to-End Example: Asynchronous Payment Confirmation

A test submits a payment request and waits for the order to transition to PAID. The test currently uses a 2-second sleep before reading state. Under high pipeline load, the callback can arrive after 2 seconds, causing the test to FAIL. On re-run, the callback has processed, so the test passes.

### 11.1. Initial Hypotheses

- Callbacks are processed asynchronously.
- Fixed sleep is not tied to completion state.
- The test might be reading from an unsynchronized replica.
- Test runner retry might run against an already updated order.

### 11.2. Evidence to Collect

- Order ID and payment request ID.
- Timestamps for request sent, callback received, and state updated.
- Correlation ID between payment service and order service.
- Database or API state at each timestamp.
- Build, environment, load, and worker count.
- Outcome of each attempt, not just the final one.

### 11.3. How to Fix the Test

1. Create a new order scoped to the execution namespace.
2. Send the payment request.
3. Wait until state is PAID or a reasonable timeout expires.
4. On timeout, save final state and traces.
5. Read the order back via the API or appropriate observation point.
6. Clean up by namespace after preserving needed artifacts.

~~~python
deadline = monotonic_now() + 15
while monotonic_now() < deadline:
    order = get_order(order_id)
    if order["status"] == "PAID":
        break
    wait_briefly()
else:
    capture_trace(order_id)
    raise TimeoutError("Payment callback was not applied in time")

assert order["status"] == "PAID"
~~~

This is pseudocode. If requirements specify a maximum processing time, the timeout must align with that criterion. Never increase timeouts indefinitely just to make a test pass.

### 11.4. Separate Product Verification

Beyond fixing the wait mechanism, verify callbacks are handled properly when:

- Duplicate callbacks arrive.
- Callbacks arrive late.
- Callbacks arrive out of order.
- The initial request times out after the transaction has committed.
- Two callbacks arrive nearly simultaneously.

The flaky test uncovered an unstable area; investigation should not stop at replacing sleep with polling if the product still has idempotency or state defects.

## 12. Process for Handling a Flaky Test

1. **Record:** keep test ID, execution ID, first attempt, and artifacts.
2. **Confirm:** re-run under recorded conditions without changing multiple factors at once.
3. **Compare:** cross-check build, fixture, environment, timing, worker, and dependencies.
4. **Classify hypotheses:** testware, data, environment, dependency, or product defect.
5. **Reproduce:** control seed, clock, state, and concurrency.
6. **Fix root cause:** improve test, isolate data, synchronize, or fix product.
7. **Verify:** run standalone, within suite, and under relevant conditions.
8. **Monitor:** update flaky rate and issue.
9. **Time-bounded quarantine if needed:** keep the test tracked, never ignored.
10. **Return to gate:** when stability evidence matches the risk.

~~~mermaid
flowchart TD
    A[Unstable Test FAIL] --> B[Preserve artifacts and metadata]
    B --> C[Controlled re-run]
    C --> D{Run conditions equivalent?}
    D -->|No| E[Compare environment, data, and config]
    E --> C
    D -->|Yes| F[Classify testware, environment, or product]
    F --> G[Fix root cause and reproduce]
    G --> H{Sufficient stability evidence?}
    H -->|Not yet| I[Monitor or time-bound quarantine]
    I --> C
    H -->|Yes| J[Return to suite and monitor flaky rate]
~~~

## 13. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Increasing sleep until the test passes | Slow yet can still be flaky | Wait on meaningful condition with clear timeout |
| Retrying and keeping only final result | Masks the initial failure | Save all attempts and aggregate status |
| Assuming flaky is always a test bug | May miss product race conditions | Check state and side effects |
| Using shared mutable data | Order-dependent tests | Dedicated fixtures or controlled resets |
| Not saving random seed/input | Cannot reproduce failing case | Save seed, generator, and concrete input |
| Re-running in a different environment | Cannot isolate differing factor | Keep equivalent profiles and builds |
| Indefinite quarantine | Coverage drops with no accountability | Owner, issue, deadline, and review |
| Testing only standalone execution | Misses suite collisions | Run suite, shuffled order, and parallel |
| Position-based selectors | Minor UI changes break tests | Stable semantic locators |
| Increasing timeout without basis | Masks performance issues | Base on SLA and record actual times |
| Cleanup deletes data before saving evidence | Loses investigation capability | Save artifacts before cleanup |
| Returning test to suite after a few passes | Insufficient evidence | Verify across relevant conditions |

## 14. Test Stability Review Checklist

1. **Inputs:** Are data and preconditions deterministic?
2. **Isolation:** Does the test use shared mutable resources?
3. **Time:** Are there fixed sleeps or unjustified timeouts?
4. **Asynchrony:** Does the test wait for actual completion state?
5. **Order:** Can the test run standalone without depending on prior tests?
6. **Concurrency:** Are resources and workers controlled when needed?
7. **Randomness:** Are seeds and failing inputs saved?
8. **Environment:** Are build, profile, dependencies, and runner resources recorded?
9. **UI:** Are selectors and interaction conditions stable?
10. **Oracle:** Is the expected result clear and independent?
11. **Evidence:** Do all attempts have logs, traces, and execution IDs?
12. **Retries:** Is the initial outcome preserved?
13. **Quarantine:** Are owner, issue, and review deadline set?
14. **Classification:** Has the possibility of a product defect been evaluated?

## 15. Self-Check Exercise

An automated test verifies last-spot booking. The test creates a slot with one remaining spot, sends a booking request, and verifies remaining spots equal 0. The test passes when run standalone. In CI, two workers occasionally run the test concurrently on a shared slot; one worker receives a "sold out" error while the other passes. The team configured two retries and the dashboard displays only the final PASS.

Tasks:

1. Classify the possible causes of flakiness.
2. Propose evidence to preserve from each worker.
3. Explain how to redesign the fixture if the goal is testing a normal booking flow.
4. Explain how to design the test if the goal is testing contention for the last spot.
5. Propose how to report retries without masking the issue.

<details>
<summary>Suggested Answer</summary>

- If the goal is a normal booking flow, two workers must not share a consumable slot. Create dedicated fixtures or slots scoped by execution ID, verify preconditions, and clean up by namespace.
- If the goal is concurrency, intentionally use one shared slot, synchronize two requests with a barrier, and verify only one request succeeds while remaining state matches the contract. This is an intentional concurrency test, not accidental data sharing.
- Preserve execution ID, worker ID, request ID, send timestamps, before/after state, build, fixture ID, logs, and traces from both workers.
- Save each attempt: first attempt FAIL due to sold out, retry PASS if applicable. The dashboard must display a flaky/retried indicator rather than showing only the final PASS.
- Investigate whether the API handles conflicts and slot-availability consistency properly. Do not conclude this is merely a test bug before checking last-spot booking rules.

</details>

## Key Takeaways

A flaky test indicates that test results are not sufficiently deterministic under conditions presumed equivalent. Causes may reside in testware, data, environment, external dependencies, or product defects like race conditions. Preserve metadata and every attempt, compare PASS/FAIL runs, control time, state, randomness, and concurrency, and prefer condition waits and isolated fixtures. Retries only assist evidence gathering; they never turn a failure into a PASS. Quarantine must have an owner and deadline. Return tests to the gate only with stability evidence commensurate with risk while clearly reporting coverage limitations.
