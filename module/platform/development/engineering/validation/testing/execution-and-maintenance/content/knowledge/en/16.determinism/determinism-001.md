# Distinguishing Nondeterministic Results from Environmental Variation

A test that sometimes passes and sometimes fails even with no code changes is commonly called a flaky test. However, "flaky" only describes the symptom of unstable results; it does not explain the cause. In some cases, the test itself or the product logic is nondeterministic due to race conditions, randomness, timing, or shared state. In other cases, a test is stable within the same environment, but its result changes across different browsers, databases, operating systems, configurations, or system loads. There are also cases where environmental variation increases the probability that a race condition will surface.

Distinguishing these causes helps you choose the right fix. If the failure stems from uncontrolled execution order, you need to make synchronization explicit or eliminate shared state. If the failure only occurs on a specific browser version or database configuration, you need to control the environment and verify compatibility. If both interact, you need to reproduce the issue with controlled experiments to isolate the triggering factor.

The goal of this article is to build an evidence-based investigation approach: keep code and inputs fixed, repeat execution in the same environment, vary one environmental factor at a time, record seed/timing/resources, and compare results. You should not conclude the root cause from a single successful rerun.

## 1. Two Concepts to Distinguish

A **nondeterministic result** is an outcome that can change across executions even when inputs and conditions are supposedly identical. The variation usually comes from uncontrolled factors in the logic or execution, such as thread ordering, random seed, system clock timing, data order, or shared state.

**Environmental variation** is a difference between runs caused by changing execution conditions: browser version, OS image, database engine, locale, timezone, configuration, CPU/RAM resources, network latency, service availability, or runner load.

Both phenomena can coexist. For example, a test may have a race condition that only fails when CI experiences CPU contention. The race condition is a weakness in the test or product; the CPU load is an environmental factor that increases the probability of failure.

| Criterion | Nondeterministic Result | Environmental Variation |
| --- | --- | --- |
| What changes | Results across runs with conditions held fixed | Run conditions across environments or times |
| Common sources | Race, random, clock, ordering, shared state, async timing | OS, browser, DB version, config, network, resource quota |
| Symptom | Same runner/configuration, yet repeated runs produce different results | Results correlate with a specific runner, image, version, or configuration |
| Useful experiment | Repeat the same test, keep the environment fixed, vary seed/order in a controlled way | Keep code/test fixed and change exactly one environmental factor |
| Remediation direction | Make ordering, seed, clock, fixtures, and synchronization explicit | Standardize, pin versions, fix configuration, or define a support matrix |

Not every failure that happens once is nondeterminism. A failure may depend on specific data, a rare environmental condition, or a defect that always exists but is only triggered by a particular input. Record inputs and conditions before classifying.

## 2. Reproducibility and Repeatability

Two commonly used operational terms:

- **Repeatability:** rerunning the same test under controlled conditions and observing whether the result is stable.
- **Reproducibility:** another person or another environment can recreate the result given the corresponding code, data, configuration, and instructions.

The team should define these terms clearly in internal processes. What matters is knowing which conditions must be kept identical for a comparison to be meaningful.

A run can be considered under the same conditions when, at minimum, the following are controlled:

- Same commit/build and dependency lock.
- Same test ID, parameters, and initial data.
- Same browser/driver, runtime, OS/container image, and database version.
- Same configuration, feature flags, locale, and timezone.
- Same random seed or recorded actual seed.
- Same parallelism level or recorded worker/order.
- Same resource class and significant CPU/RAM/network limits.

If any of these factors changes without being recorded, concluding "same environment" may be inaccurate.

## 3. Sources of Nondeterminism Inside Tests and Products

### Race Conditions and Concurrency

Two threads or processes accessing shared state without proper synchronization can produce different results depending on execution order. For example, two tests modifying the same record, two workers writing to the same file, or one thread reading state before another finishes updating it.

Common symptoms:

- The test passes when run in isolation but fails when run in parallel.
- Failures vary with worker count or CPU load.
- Stack traces and data states differ across runs.
- Adding `sleep()` makes the failure appear less often without truly fixing it.

### Uncontrolled Randomness

Tests or product code may use randomness to generate IDs, data, ordering, or branch decisions. If the seed is not recorded, a failing run may not be reproducible. Randomness is not always bad; the problem is being unable to trace back the generated inputs.

### System Time and Scheduling

Tests relying on `now()`, expiration times, schedules, timezones, or date rollovers can fail near time boundaries. The system clock can be adjusted; tests can also depend on scheduler speed.

### Unguaranteed Ordering

Some collections do not guarantee iteration order; SQL queries without `ORDER BY` do not guarantee row order; event consumers may process concurrently. Tests that assume a specific order when the contract makes no ordering guarantee will be unstable.

### Shared State and Leftover Data

Static fields, mutable singletons, shared browser profiles, fixed database records, or colliding temporary file names can cause tests to affect one another. An earlier test leaves behind state that a later test unintentionally consumes.

### Asynchrony and Eventual Consistency

An operation may return before a worker or consumer has finished. A test reading data immediately may observe stale state. Using a fixed wait makes the test slow when the system is fast and still fail when the system is slower than the wait duration.

## 4. Sources of Environmental Variation

Environmental variation can originate from multiple layers:

| Layer | Changing Factor | Observable Impact |
| --- | --- | --- |
| Runner/host | CPU contention, RAM, disk I/O, process limit | Timeouts, scheduler shifts, slow browser |
| OS/container | Kernel, image, libraries, fonts, locale | Differences in runtime, rendering, or file behavior |
| Runtime | JDK, Node, Python, dependency versions | Differences in API, GC, scheduling, or serialization |
| Browser/device | Browser version, driver, DPR, viewport, GPU | Differences in DOM behavior, layout, screenshots |
| Database | Engine/version, collation, isolation, pool config | Differences in query plans, lock behavior, transactions |
| Network | DNS, latency, packet loss, proxy, TLS | Timeouts, retries, intermittent connections |
| External services | Availability, rate limits, sandbox data | Changes in responses or response times |
| Configuration | Feature flags, environment variables, secret references | Different code paths or access permissions |
| Data | Seeds, fixture versions, dataset snapshots | Different initial state and business outcomes |

A "staging" environment does not automatically mean a fixed configuration. Images can be updated, services can be deployed between two runs, feature flags can change, and the database can accumulate new data.

## 5. Identifying Nondeterminism vs. Environmental Failures

No single signal is sufficient for classification. You need a sequence of controlled experiments.

| Observation | Possibilities to Consider | Next Experiment |
| --- | --- | --- |
| Same runner, same commit, same data, yet alternating pass/fail | Nondeterminism, shared state, or async timing | Repeat the same test, record seed/order, and run isolated then in parallel |
| Always passes locally, always fails on a CI image | Environmental variation or environment-specific configuration | Run the same image locally or on another runner and compare manifests |
| Fails only under high parallelism | Race, data collision, or resource contention | Reduce workers, isolate fixtures, and gradually increase parallelism |
| Fails only on a specific browser version | Browser/driver compatibility or rendering change | Pin version, test adjacent versions, and save capabilities |
| Fails near midnight or month-end | Clock, timezone, or boundary logic | Fix clock/timezone and test around boundaries |
| Fails when network is slow or service is overloaded | Timeout policy or latency-induced race | Control latency and check retry/timeout behavior |
| Fails after another test in the same suite | Test pollution or shared state | Run test alone, change order, and inspect cleanup |
| Rerun passes with no config change | Potentially flaky; insufficient to conclude cause | Preserve failing run logs and repeat with the same seed/runner |

If you change multiple factors at once, experiment results become hard to interpret. For example, switching browsers, increasing timeout, and reducing parallelism in a single attempt does not tell you which factor made the test pass.

## 6. Controlled Experiment Process

### Step 1: Freeze the Baseline

Record the commit, build, test ID, data, configuration, dependencies, environment, seed, and execution command. Save the logs of the initial failing run before rerunning.

### Step 2: Repeat Under Identical Conditions

Rerun the same test on the same runner/image, with the same data and configuration. Record the outcome of every attempt, not just the final outcome. If the failure does not reproduce, increase the repetition count or select tests with higher failure probability to gather more data.

### Step 3: Run Isolated vs. With the Suite

Compare the test running standalone against running inside the full suite. If it only fails within the suite, inspect ordering, shared state, fixture cleanup, and shared resources.

### Step 4: Vary One Factor at a Time

Pick a single variable such as browser version, timezone, worker count, database version, or network latency. Keep all other factors fixed and compare results.

### Step 5: Retest in a Control Environment

Run the same commit and test data on another documented runner/image. If only one environment fails consistently, investigate environmental differences. If both environments exhibit random pass/fail, look into nondeterminism in the code or test.

### Step 6: Verify the Hypothesis

Create a small test or targeted instrumentation focused on the suspected cause. For example, add a barrier to control thread order, use a fixed clock to check boundaries, or pin a browser version to confirm correlation.

### Step 7: Fix and Prove

After fixing, run the test repeatedly under the same conditions, run the related suite, and run in the control environment. Retain evidence showing that the root cause was addressed rather than temporarily masked.

## 7. Cause-Isolation Experiment Matrix

The matrix below helps organize experiments without changing too many factors at once.

| Experiment | Code/Data | Environment | Parallelism | Purpose |
| --- | --- | --- | --- | --- |
| A. Repeat baseline | Unchanged | Unchanged | Unchanged | Measure initial stability |
| B. Run isolated | Unchanged | Unchanged | Single worker | Detect suite/concurrency dependencies |
| C. Run in parallel | Unchanged | Unchanged | Controlled increase | Find races and data collisions |
| D. Change runner image | Unchanged | Change image/host only | Unchanged | Detect environment dependencies |
| E. Change browser/DB version | Unchanged | Change selected version only | Unchanged | Check compatibility |
| F. Fix clock/seed | Logic unchanged | Controlled clock/seed | Unchanged | Check timing/randomness factors |
| G. Vary latency | Unchanged | Change network delay only | Unchanged | Check timeouts and async timing |

You do not necessarily need to run every row. Select experiments based on symptoms and risk, and explicitly record the independent variable and the variables held constant.

## 8. Recording Evidence for Each Attempt

A pass/fail outcome is only useful with sufficient context. Each attempt should have its own record, including retry attempts.

Fields to record:

- Run ID, attempt number, test ID, and test class/method.
- Commit, build ID, and dependency lock/versions.
- Runner ID, OS/container image, and resource limits.
- Browser/driver, database engine/version, and service versions if applicable.
- Locale, timezone, non-sensitive environment variables, and feature flags.
- Random seed, clock source, and test data/fixture identifiers.
- Test order, worker ID, and parallelism.
- Start/end time, duration, and timeout settings.
- Outcome, exception, stack trace, assertion, and retry reason.
- Screenshots, video, console logs, application logs, trace ID, and relevant queries/reports.

Example manifest:

```yaml
run_id: ci-2026-12-11-0842
test_id: ORDER-ASYNC-021
attempt: 2
commit: 7a91c2e
runner:
  image: test-runner:2026.12.1
  os: linux
  cpu_limit: "4"
  memory_limit: "8Gi"
runtime:
  jdk: "21.0.x"
  browser: "chrome-pinned-version"
  driver: "matching-driver-version"
  database: "postgres-pinned-version"
test:
  random_seed: 18427
  timezone: UTC
  locale: en-US
  parallel_workers: 4
  order: "randomized"
result:
  status: FAILED
  duration_ms: 12034
  error_category: TIMEOUT
```

This is an illustrative structure. Store only permitted configuration values; do not write secrets, tokens, passwords, or personal data into the manifest.

## 9. Controlling Random Seeds

If a test uses randomness to generate data or ordering, the seed must be saved so it can be reproduced. The same seed only guarantees the same random sequence if the algorithm, library version, and order of random calls are also identical.

Java example:

```java
long seed = 18427L;
Random random = new Random(seed);

int quantity = random.nextInt(5) + 1;
String reference = "test-" + random.nextInt(1_000_000);
```

When a test fails, record the seed in the report and allow rerunning with that seed. In CI, you can pick a new seed per run, provided you store the actual seed used. Do not use a single fixed seed for all tests if the goal is to explore many data combinations; instead, record the seed each time and provide a replay mode.

Randomized test ordering must also record the order or the seed that generated it. Otherwise, failures from test pollution can disappear when rerunning in default order.

## 10. Controlling Time and Timezones

Tests should not depend directly on the system clock when exact boundary checking is required. Inject `Clock` or a time abstraction so tests can fix the point in time.

Example:

```java
final class SubscriptionService {
    private final Clock clock;

    SubscriptionService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}

@Test
void expiresAtTheBoundaryInstant() {
    Clock fixed = Clock.fixed(
        Instant.parse("2026-12-11T03:00:00Z"),
        ZoneOffset.UTC
    );
    SubscriptionService service = new SubscriptionService(fixed);

    assertTrue(service.isExpired(Instant.parse("2026-12-11T03:00:00Z")));
}
```

Keep UTC instants separate from display timezones. If a test checks business dates in the Vietnam timezone, specify the timezone explicitly and test times near midnight as well. Do not implicitly mutate the runner-wide timezone.

## 11. Eliminating Dependencies on Unguaranteed Ordering

A test should rely on ordering only if the contract actually specifies that order.

### SQL Result Order

SQL does not guarantee result order without `ORDER BY`. If a test requires ordering by time or ID, specify it explicitly:

```sql
SELECT id, created_at, status
FROM orders
WHERE customer_id = ?
ORDER BY created_at ASC, id ASC;
```

Adding a tie-breaker such as `id` keeps ordering stable when multiple rows share the same `created_at`.

### Collection Iteration

Do not assume a `HashMap` or any collection without an ordering guarantee will always iterate in the same order. If results must be stable, sort by key or use a collection whose contract specifies order.

### Events and Async Processing

If consumers process in parallel, completion order may differ from arrival order. If business logic requires per-aggregate ordering, use appropriate partitioning/keying or sequence numbers; tests must verify the ordering contract rather than relying on incidental execution timing.

## 12. Controlling Concurrency Without Fixed Sleeps

`Thread.sleep()` only delays a thread; it does not prove that a condition has occurred. A test may pass on a fast machine and fail on a slow runner, or vice versa.

Prefer:

- `CountDownLatch`, `CyclicBarrier`, or `Phaser` to control thread ordering.
- `Future`/`CompletionStage` to wait for task completion.
- Condition-based polling with an explicit deadline for asynchronous systems.
- Awaitility or an equivalent mechanism to wait for an eventual condition.
- Actual events or acknowledgments instead of assuming a fixed duration is enough.

Example with a latch:

```java
CountDownLatch bothReady = new CountDownLatch(2);
CountDownLatch startTogether = new CountDownLatch(1);

Runnable worker = () -> {
    bothReady.countDown();
    await(startTogether);
    performConcurrentOperation();
};

executor.submit(worker);
executor.submit(worker);

assertTrue(bothReady.await(5, TimeUnit.SECONDS));
startTogether.countDown();
```

Real code should add executor cleanup and timeout/interruption handling. The goal is to control concurrent conditions explicitly rather than relying on incidental scheduling.

## 13. Controlling Test Data and Shared State

Test data must have clear ownership. One test should never delete or modify records used by another test. When running in parallel, namespace by run/worker/test or use separate databases/schemas.

Measures:

- Generate unique IDs or IDs prefixed by run/worker.
- Create fixtures in setup and clean them up in teardown using `finally`/resource lifecycle hooks.
- Do not share mutable static objects across tests.
- Use isolated browser profiles and download directories.
- Verify that transaction rollback actually covers all operations that need rolling back.
- Do not rely on pre-existing data in a shared environment unless it is version-managed.
- Keep seed/reference data immutable throughout the suite.

If a test only fails after a specific preceding test, run the test in isolation and change the order. If the outcome depends on order, inspect uncleaned resources, singleton state, caches, or shared fixtures.

## 14. Controlling Environmental Variation

The goal is not to force every environment to be identical at all costs, but to know which differences are supported and which must be eliminated from the experiment.

### Pin Versions and Images

- Lock JDK/runtime and dependencies via lockfiles or version catalogs.
- Use container images with fixed tags; for critical environments, also record the digest.
- Pin browsers and drivers or manage them with controlled tooling.
- Record database engine/version and migration version.
- Do not let CI automatically pull `latest` for critical dependencies.

### Standardize Configuration

- Set timezone and locale explicitly.
- Manage feature flags per test profile.
- Separate test configuration from developer machine configuration.
- Store config revision/hash without storing secrets.
- Configure timeouts and retries according to each layer's contract.

### Manage Resources

- Record CPU/RAM limits and parallel worker count.
- Avoid oversubscription that overloads browsers or databases.
- Monitor disk space, file descriptors, and connection pools.
- Use readiness checks for dependent services.
- Record network/proxy profiles and latency when investigating connectivity failures.

### Use Controlled Test Dependencies

For unit/component tests, stubs or fakes can eliminate variation from external services. For integration tests, use containers/sandboxes with pinned versions and isolated data. Do not replace all dependencies with mocks when the goal is to verify real integration.

## 15. Analyzing Load and Resources as a Trigger

A test may be stable when run alone yet fail when CI runs many concurrent jobs. That does not automatically prove the fault is purely infrastructure. Load can expose an already fragile race condition or timeout policy.

Cross-check:

- CPU utilization, load average, and throttling.
- Memory pressure, garbage collection, and process RSS.
- Disk I/O, temp directories, and remaining disk space.
- Browser session count and Grid queue depth.
- Active/pending database connections, lock waits, and query latency.
- Network latency, DNS, and service response time.
- Worker count, shards, and concurrently executing tests.

If reducing parallelism makes the test pass, investigate both possibilities: actual resource contention exceeding supported thresholds, or shared state/races hidden by sequential execution. Simply lowering worker count can be a temporary mitigation; you still need to establish supported operational limits and protect tests from cross-interference.

## 16. Interpreting Failure Rates Across Multiple Runs

A single pass does not prove a test is stable. When repeating runs, record the number of attempts, failures, passes, and the conditions of each attempt.

Example:

| Attempt | Environment | Seed | Parallelism | Result |
| ---: | --- | ---: | ---: | --- |
| 1 | runner image A | 18427 | 4 | PASS |
| 2 | runner image A | 18427 | 4 | FAIL: timeout |
| 3 | runner image A | 18427 | 4 | PASS |
| 4 | runner image A | 18427 | 4 | PASS |
| 5 | runner image A | 18427 | 4 | FAIL: timeout |

In this example, 2 of 5 attempts failed. This is a signal of instability, though it does not yet identify the cause. You must inspect timeout layers, resources, thread scheduling, and logs from the two failing attempts.

When calculating a failure rate, state the total run count and conditions. Rates from small sample sizes carry high uncertainty; do not compare two tests if attempt counts or environments differ without noting it. Never delete failed attempts from records simply because a subsequent retry passed.

## 17. Retry and Flaky Test Policy in CI

Retries can keep a pipeline moving and gather extra evidence, but they should not turn flaky tests into false passes.

A policy can specify:

- Retain the outcome of the first attempt and every subsequent attempt.
- Report a `FLAKY` or `PASSED_AFTER_RETRY` status when the first attempt fails and a retry passes.
- Do not count that test as a clean pass in quality trend metrics.
- Cap retries to prevent unbounded pipeline delays.
- Assign an owner and file a defect for flaky tests.
- Set a remediation deadline and un-quarantine criteria.
- Do not quarantine critical tests without an owner and alternative coverage.

If retries are used for diagnosis, preserve the seed, test order, and environment of the first attempt. A retry running on a different runner or with different data is not an equivalent repetition.

### Controlled Quarantine

Quarantine can reduce the impact of confirmed flaky tests on the main pipeline, but you must record the reason, owner, review date, and replacement suite if any. Tests should not remain quarantined indefinitely or be stripped from reporting altogether. Track failure rates and fix progress to ensure defects are not hidden.

## 18. Investigation Example: UI Test Passing and Failing Intermittently in CI

Suppose a test verifies that the "Pay" button becomes enabled once a form is valid. The test passes on a laptop but occasionally times out in CI.

### Initial Evidence

- Same commit and test data.
- CI browser version is recorded.
- Failures occur when running the suite in parallel.
- Screenshots show the loading spinner is still visible.
- Browser logs show a request to the inventory service taking a long time.

### Experiments

1. Run the test standalone on the same runner image: repeat multiple times.
2. Run the same test with increasing parallelism, keeping the image unchanged.
3. Correlate service latency and Grid queue depth during failing attempts.
4. Use a mock server in a component test to verify that the UI handles loading and timeouts properly.
5. Run an integration test against the real inventory service under controlled load.

### Interpretation

If failures only appear when the Grid or inventory service is overloaded, environmental variation is involved. If the test ignores the loading state and waits a fixed duration, the test also has a synchronization issue. Both the wait condition and runner resource limits may need fixing. Simply increasing the timeout may slow the test down without addressing the root cause.

## 19. Investigation Example: Database Test Failing by Execution Order

One test creates an order with a fixed ID and another deletes that order. When run separately, both pass; when run in the suite, the second test occasionally cannot find the record.

Experiments:

1. Run each test individually.
2. Run the two tests in order A then B.
3. Run B then A.
4. Run in parallel with separate schemas/namespaces.
5. Inspect cleanup and transaction rollback.

If the outcome depends on order, the most likely cause is shared state or fixture ownership. If it only fails on a specific database version or collation, also check environmental variation. Creating isolated data per test ID and cleaning up under the right owner eliminates unwanted dependencies.

## 20. Investigation Example: Expiration Test Failing by Timezone

A test checks that a subscription expires on the last day of the month. Local runs in UTC; CI runs in a different timezone. The same instant can format into different calendar dates.

Record timestamps with timezones, fix the clock in unit tests, and clarify whether the business rule uses a UTC instant or a local date. If the requirement is a local date, the timezone must be part of the test input. If the requirement is an instant, compare `Instant` values rather than formatted date strings.

Tests should cover instants immediately before, exactly at, and immediately after the boundary. Do not use `sleep()` to wait across a real time boundary.

## 21. Common Premature Conclusions

| Hasty Conclusion | Why Evidence Is Insufficient | Better Way to Verify |
| --- | --- | --- |
| Rerun passed, so the bug is gone | A single pass does not rule out rare failures | Repeat under the same conditions and keep attempt history |
| Fails only on CI, so CI is broken | CI may expose a race or misconfiguration | Compare manifests and run the same image elsewhere |
| Reducing workers passes, so just lower parallelism | May mask shared state or races | Check fixtures, locks, and resource contention |
| Increasing timeout fixes it | May just hold resources longer | Measure duration at each layer and find the slowdown cause |
| Test uses random, so just remove randomness | Randomness is useful if seeds are managed | Record seeds and support replay |
| Any difference between local and CI is environmental | Test order, data, and concurrency may also differ | Record these variables in the run manifest |
| Retry passed, so report PASS | Loses information about the first failing attempt | Report flaky/passed-after-retry and track separately |
| A single test failure is a product defect | Could be test setup or infrastructure | Classify using logs, traces, and controlled experiments |

## 22. Checklist for Distinguishing Nondeterminism and Environmental Variation

When a test produces unstable results, verify:

- [ ] Logs, reports, and artifacts from the first failing attempt have been saved.
- [ ] Commit, build, test ID, data, and configuration have been recorded.
- [ ] Runner/image, runtime, browser/driver, and database version have been recorded.
- [ ] Timezone, locale, random seed, test order, and parallelism have been recorded.
- [ ] The test was repeated under the same conditions before changing configuration.
- [ ] Isolated execution was compared with suite/parallel execution.
- [ ] Each experiment changed only one primary factor.
- [ ] Races, shared state, cleanup, and async wait conditions were checked.
- [ ] Resource metrics, network, and dependency availability were checked.
- [ ] The layer where the timeout occurred was identified.
- [ ] Browser/OS/DB/config differences were checked for correlation with the failure.
- [ ] Retry history is preserved and does not hide flaky status.
- [ ] After fixing, repeated runs and control-environment verification were performed.
- [ ] Conclusion, evidence, and owner are recorded in the defect or test maintenance record.

Distinguishing nondeterminism from environmental variation requires controlled experiments and per-attempt data. If code, data, and environment are held fixed and results still vary, investigate randomness, timing, ordering, concurrency, and shared state. If results vary systematically by browser, runner, database, configuration, or load, inspect environmental differences. When the environment merely increases the probability of a race or timeout, address both the weakness in the test/product and the operating conditions. This approach reduces flaky tests while preserving reliable quality signals in CI/CD.
