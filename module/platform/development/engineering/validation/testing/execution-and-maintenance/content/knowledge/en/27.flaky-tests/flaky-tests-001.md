# What Is a Flaky Test and How to Distinguish It from Intermittent Product Bugs

A test can pass on one run and fail on another even when the team believes the code, data, and configuration have not changed. This phenomenon is commonly called a flaky test. It erodes pipeline trust: a failure may be dismissed because a retry passes, while a real product bug may be mislabeled as a "flaky test."

A flaky test describes the instability of test results across executions that are assumed to be equivalent. The term describes a symptom; it does not identify the cause. The source of variation may lie in the test, the data, the environment, a dependency, or the product itself. An intermittent product bug can also appear only under specific load, ordering, or timing; a test that catches that bug is not evidence that the test is wrong.

To distinguish them properly, you need to preserve every attempt, reproduce under controlled conditions, find the factor that changes the outcome, and verify whether the failure reflects incorrect business behavior or merely an observation/synchronization issue in the test. Passing on retry must not be used as the sole criterion to conclude that a test is flaky.

## Learning Outcomes

After this lesson, learners can:

- Explain what a flaky test is and distinguish the symptom from the cause.
- Distinguish test/harness flakiness from intermittent product defects.
- Identify sources of variation from data, ordering, parallelism, timing, environment, and dependencies.
- Design repeated runs that record seed, attempt, and metadata.
- Use isolated runs, ordered runs, parallel runs, and controlled variations to narrow down the cause.
- Read assertions, logs, traces, and business state to evaluate whether a failure is valid.
- Estimate the degree of flakiness without over-interpreting from a small number of runs.
- Decide when to fix the test, fix the product, investigate infrastructure, or apply temporary quarantine.
- Manage retries and quarantine without masking defects.
- Track flaky rates and verify effectiveness after a fix.

## 1. What Is a Flaky Test?

A flaky test is a test that produces unstable results across executions under conditions expected to be equivalent. For example, with the same commit and the same test data, the test sometimes passes and sometimes fails without any intentional change in code or configuration.

A flaky test may:

- Pass when run in isolation but fail when run in the full suite.
- Pass when run sequentially but fail when run in parallel.
- Fail in CI but pass on a developer machine.
- Fail on the first attempt but pass on retry.
- Fail only with a specific random seed or a specific test order.
- Fail intermittently due to a race condition or eventual consistency.

### 1.1. Flaky Describes Stability, Not a Conclusion About the Fault

When a test passes and fails inconsistently, we know the result has variance. We do not yet know where that variance comes from. It may be:

1. The test does not synchronize properly with the application.
2. The test uses shared data or shared resources.
3. The product has a race condition or timing-dependent bug.
4. An external service is unstable.
5. The runner lacks resources or the environment changed.
6. The testing tool, browser, or driver has an issue.

Therefore, do not label a failure as a "flaky test" and close the defect immediately just because a retry passes. You must investigate the source of variation and evaluate whether the failure represents product behavior.

### 1.2. Separating Three Questions

When a test produces unstable results, separate three questions:

- **Symptom:** Does the test result change across attempts?
- **Cause:** Which factor causes the result to change?
- **Product significance:** Does the failure indicate that users or the system can encounter incorrect behavior?

A test can be flaky because of a real race condition in the product. In that case, the test is unstable, yet the failure is still a defect that needs to be fixed.

## 2. Distinguishing Flaky Tests from Intermittent Product Bugs

This is the most important distinction. Both can produce results that alternate between pass and fail, yet they require different handling.

| Criterion | Test/Harness Flakiness | Intermittent Product Bug |
|---|---|---|
| Behavior under test | Assertion, locator, wait, or setup does not accurately reflect state | The product actually violates requirements under certain conditions |
| Common signs | Test reads too early, ambiguous selector, shared data | Race condition, lost update, deadlock, timeout, or wrong state |
| During manual execution | May be hard to reproduce because the harness creates different conditions | Can be reproduced when recreating the right load, ordering, or timing |
| Evidence | Logs show incorrect test action, unready data, or faulty cleanup | Traces/logs show an incorrect code path or business state |
| Fix direction | Fix synchronization, fixture, assertion, isolation, or harness | Fix code, transaction, concurrency, timeout, or system design |

### 2.1. Example of Test-Caused Flakiness

A UI test clicks the Submit button and immediately checks for a success message. The application needs time to send the request and update the interface. If the test reads the DOM before the update completes, it may fail even though the application works correctly.

This test needs to wait for a meaningful condition, such as the alert appearing or the response completing, instead of sleeping for a fixed duration and assuming the state is ready.

Another example is a test finding an element using a selector that matches multiple nodes. When DOM order changes, the test may interact with the wrong element. This is a locator or UI test contract issue.

### 2.2. Example of an Intermittent Product Bug

Two concurrent requests update the same balance. In some execution schedules, both requests read the old value and overwrite each other's result. The test may pass when requests run sequentially and fail when they run concurrently.

If real users can also send two concurrent requests, this is a product concurrency bug. The fact that the test fails only in certain execution schedules does not make that bug a false positive.

### 2.3. A Flaky Test Can Still Be a Good Test

A test may uncover a rare race condition that the product genuinely suffers from. If the test reflects a valid condition and the failure demonstrates an incorrect business outcome, you must fix the product or redesign the concurrency test to reproduce it more reliably.

Do not quarantine a test simply because it is hard to reproduce if the failure is meaningful to users. Preserve the evidence and assess product risk before deciding.

## 3. Common Sources of Variation

Finding the cause begins by classifying factors that can vary across attempts.

### 3.1. Timing and Synchronization

- The test waits using a fixed sleep.
- Assertions run before the UI/API finishes updating.
- Animations, debouncing, or polling have not completed.
- Eventual consistency causes data to appear with delay.
- Timeouts are too low relative to actual execution time.
- Threads or processes have not finished before the test reads the result.

### 3.2. Shared State and Shared Data

- Tests depend on execution order.
- A test modifies a static field or system property without restoring it.
- Multiple workers share a record, schema, queue, or file.
- Cleanup fails to run when a test fails.
- Fixtures depend on leftover data from a previous run.
- Caches or singletons retain state between tests.

### 3.3. Concurrency and Race Conditions

- Multiple threads access the same resource.
- Tests run in parallel while resources are not isolated.
- Locks do not cover the right critical section.
- Shared mutable state is not synchronized.
- An old process or worker continues running after the coordinator retries.
- Messages are processed twice or out of order.

### 3.4. Environment and Infrastructure

- CPU throttling, memory pressure, or GC pauses.
- Different versions of runner image, JDK, browser, or driver.
- Network latency, DNS, TLS, or proxy issues.
- Container restarts, unready services, or missing health checks.
- Full disk, file permissions, or filesystem differences.
- Inconsistent clock, locale, timezone, or encoding.

### 3.5. External Dependencies and Services

- API sandbox rate limits or outages.
- Overloaded database/broker.
- External data changes.
- Tests depend on an uncontrolled endpoint.
- Services return transient errors or non-deterministic responses.

### 3.6. Randomness

- Random seed is not saved.
- The test generates random data without logging the values used.
- Collection/map iteration order is not guaranteed.
- The test relies on current time or uncontrolled UUIDs.

## 4. Categorizing Failures Before Fixing

Do not start by increasing timeouts or adding retries. First, categorize the failure based on evidence.

| Category | Symptoms | Investigation Direction |
|---|---|---|
| Incorrect assertion | Expected/actual mismatch | Check requirements, test data, and product state |
| Synchronization | Timeout, element not yet visible, response not yet received | Check wait conditions and asynchronous lifecycle |
| Test isolation | Passes alone, fails in suite | Check shared state, ordering, and cleanup |
| Concurrency | Fails only when run in parallel | Check race conditions in both test and product |
| Infrastructure | Runner/service restart, resource pressure | Check runner, containers, network, and dependencies |
| External dependency | Failures tied to specific endpoint or time window | Check quota, availability, response, and sandbox |
| Tooling | Browser/driver crash, forked JVM exits unexpectedly | Check versions, process logs, and compatibility |
| Product intermittent | Valid request yields wrong business outcome inconsistently | Reproduce with traces and appropriate load/concurrency |

A failure may belong to multiple categories. For instance, CPU pressure on the runner slows the test down; the test timeout is too tight; and the product also exhibits abnormal latency. Record contributing factors instead of forcing every failure into a single cause.

## 5. Controlled Reproduction Process

The goal of reproduction is to identify the conditions that trigger the failure and distinguish between hypotheses. Re-running repeatedly without recording conditions usually produces data that is difficult to interpret.

### 5.1. Freeze Inputs

Before re-running, record:

- Commit and build artifact.
- Test ID and suite.
- JDK, build tool, browser/driver, and OS image.
- Dependency versions and service images.
- Test data namespace and fixture version.
- Random seed.
- Locale, timezone, and clock.
- Worker count, shard, and test order.
- Timeout and retry policy.
- Run ID, worker ID, and attempt ID.

Do not assume "same commit" means an identical environment. Runner images, dynamic dependencies, or external services may have changed.

### 5.2. Run the Test in Isolation

Run the failing test alone in the same environment and data namespace if possible. If it passes in isolation but fails in the suite, prioritize investigating ordering, shared state, cleanup, and concurrency.

Passing in isolation does not prove the test is correct; it only helps rule out or narrow down certain sources of variation.

### 5.3. Run by Order

If test ordering is suspected:

1. Run test B in isolation.
2. Run A then B.
3. Run B then A.
4. Run A and B in fresh processes.
5. Compare state before and after each test.

If only A→B triggers the failure, inspect the resources A leaves behind and cleanup before B starts.

### 5.4. Sequential vs. Parallel Runs

Compare:

- One worker, one fork.
- Multiple workers with isolated data.
- Multiple workers sharing a dependency.
- Gradually increasing parallelism.

If the failure occurs only in parallel execution, identify shared resources and critical sections. Then distinguish whether the test harness is overwriting data or the product has a genuine concurrency bug.

### 5.5. Repeat with a Fixed Seed

If the test uses random data, save the seed and support re-running with that seed. Once a failing seed is found, preserve it as a regression input. If the failure disappears when fixing the seed, that indicates randomness is involved, though it does not yet identify which code is wrong.

### 5.6. Do Not Change Multiple Variables at Once

Do not simultaneously increase timeouts, reduce workers, switch browsers, reset the database, and modify fixtures, then claim you found the root cause. Change one factor at a time or design a controlled matrix to know which factor has an effect.

## 6. Measuring Flakiness and Interpreting Repeated Results

Pass/fail counts help describe instability, but they must be interpreted carefully.

### 6.1. Observed Failure Rate

If a test fails 3 times in 100 attempts, the observed failure rate is 3%. This describes the observed sample, not a guarantee of the true probability across all environments.

Record both the number of runs and the number of failures:

| Test | Attempts | Failures | Observed Failure Rate |
|---|---:|---:|---:|
| Test A | 100 | 3 | 3% |
| Test B | 20 | 2 | 10% |
| Test C | 5 | 1 | 20% |

Test C has a high observed rate, but the sample size is very small. Severity should not be ranked solely by percentage while ignoring run count, impact, and execution conditions.

### 6.2. Zero Failures Does Not Prove Stability

If you run n times with no failures, a rare failure can still exist. Assuming independent runs under identical conditions, the approximate "3/n" rule gives the 95% upper bound of the failure rate when observing 0 failures. For example, 0/100 only suggests the rate may be below roughly 3%, not proven to be 0.

The independence assumption often does not strictly hold: runs may share the same runner, cache, service, or seed. Therefore, use this number as an intuition for sample limits, not a quality certification.

### 6.3. Stratify by Conditions

An aggregate rate can hide failure-inducing conditions. Break down results by:

- Runner image or host.
- JDK/browser version.
- Worker count.
- Shard or test order.
- Random seed.
- Service dependencies and time of day.
- Data fixture or namespace.

For example, a test may pass 100% sequentially yet fail 8% with 8 workers. An overall rate does not reveal that relationship as clearly as stratification.

### 6.4. Store Every Attempt

Do not store only the final result after retries. Every attempt should record:

- Status and failure category.
- Start/end timestamps.
- Stack trace and assertion.
- Logs/traces/artifacts.
- Environment metadata.
- Seed, order, worker, and shard.
- Retry or cancellation reason.

If the first attempt fails and a subsequent attempt passes, the aggregated report must show both.

## 7. Distinguishing Test Bugs from Product Bugs Using Evidence

This step evaluates the significance of a failure. Do not just ask "can it be reproduced?"—also ask "does the failure reflect incorrect product behavior under valid conditions?"

### 7.1. Inspect Assertions and Requirements

- Does the expected value match current requirements?
- Does the test use valid input data and initial state?
- Does the assertion check what users care about or unstable internal details?
- Does the test assume an ordering or timing that is not guaranteed?
- Does the observed response/state belong to the right request/test attempt?

Wrong or overly tight assertions can cause false positives. However, if an assertion fails because the product returns an incorrect business outcome, that is a defect.

### 7.2. Inspect Waiting Mechanisms

Avoid fixed sleeps as general-purpose synchronization:

~~~java
Thread.sleep(2000);
assertTrue(order.isCompleted());
~~~

Two seconds may be too short on a slow runner and too long on a fast runner. Instead, wait for a meaningful condition with an explicit timeout:

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .until(() -> orderRepository.isCompleted(orderId));
~~~

This example uses Awaitility. The condition must represent the state to verify and be safe to query repeatedly; do not poll an endpoint that causes side effects or excessive load.

### 7.3. Inspect Business State

If a test fails when two requests update the same data, check:

- Is there a lost update or overwritten data?
- Is a business invariant violated?
- Are transaction isolation and optimistic/pessimistic locking configured properly?
- Does request retry create duplicate side effects?
- Could the wrong result happen to real users?

If yes, the failure has product significance even if it appears only under rare timing.

### 7.4. Cross-Reference Multiple Sources

Combine:

- Test reports and assertions.
- Application logs with correlation IDs.
- Distributed traces and downstream spans.
- Database state or transaction evidence.
- Container/runner logs.
- Browser console/network traces for UI tests.

Absence of logs does not prove an event did not happen. Check sampling, flushing, collectors, and cleanup timing.

### 7.5. Indicators Pointing Toward a Harness Issue

- Locator matches multiple elements or depends on DOM order.
- Test reads state before the UI/API finishes.
- Test shares files, accounts, or database records.
- Teardown closes the browser before capture finishes.
- Assertion depends on uncontrolled timestamps/UUIDs.
- Test passes with proper wait conditions and isolated data, without modifying the product.

### 7.6. Indicators Pointing Toward a Product Bug

- Valid request returns an incorrect business result.
- Traces show a race condition or transaction conflict.
- Failure occurs under valid load/concurrency.
- Database state violates an invariant after a request.
- The bug is observable via API or UI outside the test harness.
- Changing product code or concurrency control makes the failure disappear under equivalent conditions.

These are guiding indicators, not an automated checklist for conclusions. A product bug may only surface when the test harness creates the right rare conditions.

## 8. Diagnostic Examples

### 8.1. Intermittent UI Test Pass/Fail

**Symptom:** The test clicks Save and sometimes does not see the success notification.

**Test hypothesis:** The test checks the alert before the response completes.

**Product hypothesis:** The save request sometimes fails or gets dropped.

**Evidence to collect:** Browser trace, network response, console logs, request ID, and record state after the action.

**How to distinguish:** If the response is 200 and the record is saved, yet the alert appears after the assertion, fix the wait/locator. If the response is 500 or the record is not saved in some attempts, investigate the product.

### 8.2. API Test Fails Only in Parallel Runs

**Symptom:** The test creates a user with a hardcoded email. With one worker it passes; with multiple workers it occasionally receives a conflict.

**Test/data hypothesis:** Multiple workers attempt to create the same email simultaneously.

**Product hypothesis:** The system handles uniqueness or transactions improperly.

**Evidence:** Worker ID, payload, database constraints, request trace, and data namespace.

**How to distinguish:** Use worker-specific emails to verify isolation. Then run an intentional concurrency test with the same business key to verify whether the product handles conflicts according to contract.

### 8.3. Test Fails After Another Test

**Symptom:** Test B passes alone but fails when run after A.

**Hypothesis:** A leaves behind a system property, static state, database record, or temporary file.

**Evidence:** Test order, setup/teardown logs, before/after state, and output files.

**How to distinguish:** Run B in a fresh process; run A→B; verify cleanup; run B→A. If fixing A's cleanup stabilizes B, the root cause lies in isolation/lifecycle.

### 8.4. Test Fails Only on CI

**Symptom:** Passes locally, fails on CI with a timeout.

**Hypothesis:** Runner CPU throttling or slow service readiness.

**Product hypothesis:** The system has tail latency exceeding SLA under CI-equivalent load.

**Evidence:** Runner resource metrics, service traces, JDK/browser/image versions, timeout layer, and test duration breakdown.

**How to distinguish:** Run the same artifact on a runner with equivalent resources; measure each phase's duration; do not merely increase timeout to make it pass.

### 8.5. Retry Passes After First Attempt Fails

**Symptom:** The first attempt hits a connection reset; the second attempt passes.

**Cannot conclude immediately:** This could be a transient network error, a service restart, a race in test setup, or a product bug masked by retry.

**Evidence:** Preserve logs from both attempts, request ID, container events, service health, retry timing, and side effects.

**How to distinguish:** Verify whether the first request created data; check service/network health at that timestamp; perform controlled re-runs. If retry can cause duplicate side effects, idempotency or reconciliation is needed.

## 9. Techniques for Fixing Flaky Tests

Fix only after forming a sound hypothesis. The goal is to eliminate unwanted sources of variation while preserving the ability to catch product bugs.

### 9.1. Wait on Conditions

Prefer explicit waits or bounded polling over fixed sleeps. Wait conditions must bind to the state being verified: element visible, response completed, message consumed, or record reaching the expected state.

Do not increase timeouts indefinitely. If the system fails to reach the condition within a reasonable limit, the test must fail with clear evidence.

### 9.2. Dedicated Data per Test

- Create records with unique IDs per run/test/worker.
- Use isolated schemas/tenants/namespaces when needed.
- Do not depend on data from preceding tests.
- Clean up only data owned by the test.
- Record seed and fixture version.

If a test needs to verify contention on the same business key, set up the shared scenario intentionally inside that test; do not let unrelated tests collide inadvertently.

### 9.3. Isolate Shared State

- Restore system properties in `finally`.
- Reset static state and singletons between tests if design allows.
- Do not share mutable objects across workers.
- Use locks when a resource must genuinely be shared.
- Disable parallelism narrowly when a test cannot be isolated immediately, while filing a defect to address the root cause.

### 9.4. Stable Assertions

Assert on stable behavior or contracts. Avoid depending on:

- Un-guaranteed element order.
- Exact timestamp values when no clock is injected.
- Random IDs with no business meaning.
- Frequently changing CSS classes or internal DOM structure.
- Locale-dependent error messages or implementation details.

### 9.5. Controllable Clock and Randomness

Inject `Clock` into time-dependent code. Fix the seed when random data must be reproducible. If a test verifies randomness itself, use appropriate statistical criteria instead of expecting a specific sequence.

### 9.6. Dependencies and Service Readiness

Use health/readiness checks instead of sleeps. Pin service image versions, record endpoints/versions, and isolate data per run. If an external dependency is unstable, consider contract tests or controlled stubs for tests that do not need to verify that dependency directly.

## 10. Using JUnit to Detect and Isolate Flakiness

JUnit Jupiter supports repeated tests, lifecycle callbacks, and execution mode control. These tools help with diagnosis, though they do not replace root-cause analysis.

### 10.1. Bounded Repeated Tests

~~~java
@RepeatedTest(20)
void createsOrder() {
    // Arrange with isolated data for this invocation
    // Execute the operation
    // Assert the business outcome
}
~~~

Repeated tests help observe failure rates within the same process/configuration. Ensure each invocation uses isolated data or properly resets state; otherwise, repetitions interfere with one another.

### 10.2. Diagnosing Concurrency

You can temporarily run tests sequentially to check whether the failure is concurrency-related:

~~~java
@Execution(ExecutionMode.SAME_THREAD)
class SharedResourceTest {
    // Tests that temporarily require serialized execution
}
~~~

This is an isolation or scoping measure when resources must be shared. It does not fix product race conditions and does not serialize across separate processes or CI jobs.

### 10.3. Logging Attempts and Seeds

Use extensions or listeners to record:

- Unique test ID.
- Repetition index or retry attempt.
- Random seed.
- Worker/thread ID.
- Start/end times.
- Failure category and exception.

Ensure context is cleared after each test so it does not leak to other invocations.

### 10.4. Preserving the First Failure

If the framework or CI retries tests, store reports and logs for every attempt. Aggregated results must distinguish:

- Failed then passed after retry.
- Failed on all attempts.
- Passed on first attempt.
- Aborted/cancelled or not run.

Do not turn a "failed then passed" outcome into an unannotated green result.

## 11. Retries and Quarantine

Retries and quarantine are operational management tools, not root-cause fixes.

### 11.1. When to Retry?

Retries can be useful when:

- A transient infrastructure failure is identified.
- Additional evidence is needed to categorize a failure.
- Policy allows a bounded single retry.

Retries should not be used to:

- Mask business-meaningful assertion failures.
- Turn intermittent product bugs into passes.
- Loop indefinitely until one attempt passes.
- Ignore side effects that could be duplicated.

### 11.2. Explicitly Record Flaky Outcomes

If the first attempt fails and a retry passes, mark the status as `FLAKY` or `RETRIED_PASS` according to your system's convention. Save the initial failure, note any unresolved cause, and link to a tracking defect.

### 11.3. Time-Boxed Quarantine

A flaky test can be temporarily removed from blocking gates if it severely disrupts the pipeline, provided it includes:

- Reason and evidence.
- Responsible owner.
- Linked defect/ticket.
- Affected suite scope.
- Quarantine date and review deadline.
- Execution in a separate job to keep collecting results.
- Re-entry criteria to restore the test to the gate.

Do not delete tests or stop running them without a plan. If a failure likely represents a serious product bug, do not quarantine it to hide the risk; evaluate it based on impact.

### 11.4. Re-Entry Criteria

A test should only return to the blocking gate after:

- The source of variation has been fixed or controlled.
- Repeated runs under representative conditions succeed.
- Runs under relevant ordering and parallelism succeed.
- No unexplained failures remain in the observed sample.
- Reports and the owner confirm resolution.

The required number of passing runs depends on risk and prior failure frequency; no single number fits all tests.

## 12. Tracking Flaky Tests in CI/CD

CI should record flaky outcomes separately rather than keeping only the final pass/fail status.

### 12.1. Metrics to Track

- Number of tests with at least one fail-then-pass result.
- Flaky rate by test, suite, and module.
- Average attempts per test.
- Failure rate by runner image/JDK/browser.
- Failure rate by worker count and shard.
- Quarantined tests and time spent in quarantine.
- Time from detection to fix.
- Number of failures confirmed as product defects.

### 12.2. Avoid Misleading Rankings

Tests that run very frequently have more opportunities to exhibit failures than rarely run tests. When comparing, report both attempt count and failure count. Stratify by environment and conditions so tests are not blamed merely for running in heavier suites.

### 12.3. Retain Attempt History

History reveals whether a test started degrading after a change or fails only on a specific runner. Keep metadata and artifacts with sufficient retention to compare before and after fixes.

### 12.4. Targeted Alerts

Set alerts when the flaky rate exceeds a team-defined threshold, or when a test begins exhibiting continuous fail-then-pass behavior. Alerts should route to an owner and specific action, not just send a long leaderboard.

## 13. Flaky Test Handling Workflow

A practical workflow:

1. Record the test, run ID, attempt, and initial failure.
2. Preserve logs, reports, traces, seed, and environment metadata.
3. Verify whether the test actually ran with the same code, config, and data.
4. Run the test in isolation under equivalent conditions.
5. Run the test in suspected orderings and in a fresh process.
6. Compare sequential vs. parallel execution.
7. Check data, cleanup, clock, randomness, and dependencies.
8. Evaluate whether the failure reflects incorrect product behavior.
9. Write a hypothesis and test to distinguish test/harness issues from product defects.
10. Fix the cause at the appropriate layer.
11. Run regressions and controlled repeated executions.
12. If temporary quarantine is needed, record owner, deadline, and re-entry plan.
13. Monitor flaky rate after the fix.

Diagram:

~~~mermaid
flowchart TD
    A["Test produces unstable results"] --> B["Preserve each attempt and metadata"]
    B --> C["Run isolated, ordered, and parallel"]
    C --> D["Classify source of variation"]
    D --> E{"Does failure reflect wrong product behavior?"}
    E -->|Yes or not ruled out| F["Investigate product defect"]
    E -->|No, harness/test issue is clear| G["Fix test or environment"]
    F --> H["Fix root cause and add regression"]
    G --> H
    H --> I["Run controlled repeated executions"]
    I --> J{"Results stable and matching contract?"}
    J -->|Yes| K["Restore to gate and monitor"]
    J -->|No| D
~~~

## 14. Common Mistakes

- **Calling every fail-then-pass a harmless flaky test:** It may be an intermittent product bug.
- **Retrying until it passes:** Masks failures and destroys quality signals.
- **Immediately increasing timeouts:** Can hide deadlocks, latency regressions, or broken waits.
- **Using fixed sleeps:** Can still fail on slow runners and slows down suites on fast runners.
- **Running only in isolation:** Misses state leaks and races within the suite.
- **Running only sequentially:** Can mask real concurrency bugs.
- **Not saving random seeds:** Cannot reproduce failing inputs.
- **Not saving the first attempt:** Loses evidence when retries pass.
- **Using shared data:** Tests can overwrite or delete each other's data.
- **Indefinite quarantine:** Tests are permanently removed from quality control.
- **Modifying tests to accept wrong outcomes:** Reduces defect-detection capability.
- **Looking only at percentages:** Ignores sample size and execution conditions.
- **Treating "cannot reproduce" as "not a bug":** Rare races can still impact users.
- **Changing multiple factors at once:** Prevents identifying the true cause.
- **Not monitoring after a fix:** Failures may reappear under different conditions.

## Checklist for Distinguishing Flaky Tests and Intermittent Product Bugs

- [ ] Clearly record test ID, run ID, worker, attempt, and commit.
- [ ] Preserve logs/reports/traces of every attempt, including failures before retries.
- [ ] Record JDK, browser, OS, runner image, and dependency versions.
- [ ] Record test data namespace, fixture version, and random seed.
- [ ] Verify timeouts, retry policy, and test order.
- [ ] Run the test in isolation under equivalent conditions.
- [ ] Run in suspected orderings and check for cleanup/state leaks.
- [ ] Compare sequential and parallel execution.
- [ ] Check assertions, locators, and wait conditions.
- [ ] Inspect requests/traces and business state when the failure occurs.
- [ ] Determine whether the failure can affect users under valid conditions.
- [ ] Distinguish test, product, dependency, runner, and tooling errors.
- [ ] Change one factor at a time under control when reproducing.
- [ ] Report both attempt count and failure count; do not extrapolate from tiny samples.
- [ ] If a retry passes, still record fail-then-pass status and link a defect.
- [ ] Quarantine with owner, reason, deadline, and restoration plan.
- [ ] Regression verifies the right root-cause layer has been fixed.
- [ ] Monitor flaky rate after the test returns to the gate.

## Conclusion

A flaky test is a symptom where test results change across runs assumed to be equivalent; it does not by itself tell you whether the fault lies in the test or the product. To distinguish them, preserve every attempt and execution condition, reproduce via isolated/ordered/parallel runs, inspect data and synchronization, and cross-reference assertions against business state and traces. If a failure demonstrates that the product violates requirements under valid conditions, it is an intermittent product bug that must be addressed even if it is hard to reproduce. Retries and quarantine are only temporary operational aids; fixing the root cause, running controlled regressions, and monitoring afterward are what restore trust in the test suite.
