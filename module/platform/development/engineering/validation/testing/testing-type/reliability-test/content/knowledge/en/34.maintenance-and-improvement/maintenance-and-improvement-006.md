# Identifying Flaky Tests Caused by Timing, Environment, or Tooling

## Learning Objectives

After this lesson, learners can:

- Recognize flaky tests and distinguish reproducible product defects from unstable test outcomes.
- Classify root causes across timing, asynchronous synchronization, environment, data, resource contention, and test tooling.
- Collect sufficient evidence to reproduce failing runs, including seeds, versions, timestamps, logs, traces, and environment state.
- Use controlled repetitions and statistics to quantify instability without masking regressions.
- Replace fixed sleeps with condition-based synchronization using explicit timeouts and deadlines.
- Improve isolation, determinism, and observability in test environments and test harnesses.
- Manage quarantine, retries, and re-entry criteria transparently.

## 1. What Is a Flaky Test?

A flaky test is a test that can produce different outcomes when re-run under ostensibly equivalent conditions without any intentional change to code or inputs. On the same commit, it passes sometimes and fails other times; re-running immediately may pass with zero edits.

Flakiness is not always purely a test bug. A test can fail inconsistently because:

- The test synchronizes incorrectly with asynchronous operations.
- Timeouts are too short or rely on machine speed.
- Data, execution order, or shared state interferes across tests.
- CI runners lack resources or rely on unstable dependencies.
- Load generators, browsers, container runtimes, or clocks behave differently across runs.
- The product has a real race condition that triggers only under specific execution schedules.

Crucially, never assume every flaky test is simply a "badly written test." A concurrency bug in the product may appear infrequently, making repeated test failures valuable evidence of a reliability defect. Investigate before dismissing a failure as test noise.

A test is considered stable when identical test conditions produce consistent outcomes within understood bounds of variance, and when failures can be traced to a real defect or condition. The goal is not to make tests always pass; the goal is to make results accurately reflect system behavior.

## 2. Distinguishing Flaky Tests from Intermittent Product Defects

The two phenomena can look identical on the surface:

- **Test flakiness:** outcomes vary due to uncontrolled waiting logic, fixtures, environments, or tooling.
- **Intermittent product defect:** the product contains a schedule-, load-, timing-, or distributed-state-dependent defect that the test observes sporadically.

For example, a test waiting 100 ms for a message before failing might just have an overly short timeout. However, if messages occasionally go unprocessed by a consumer due to a race between commit and acknowledgment, that is a product defect.

Never draw conclusions from "it passed on rerun." A rerun only shows the next attempt did not trigger the failure; it does not prove the original failure was a false positive.

Ask:

1. Does the failing run show evidence of the product violating an invariant, contract, or SLO?
2. Is the test observing the right target and completion condition?
3. Are timeouts grounded in requirements rather than arbitrary guesses?
4. Did the environment change in CPU, memory, network, dependencies, or data?
5. Can the failure be reproduced intentionally by varying schedules, load, or latency?
6. Is there valid concurrency or eventual consistency that the test must wait for properly?

Whenever there is risk of data loss, duplicate side effects, out-of-order events, or SLO breaches, treat the failure as a product signal requiring investigation until proven otherwise.

## 3. Identifying Causes by Observable Symptoms

Common patterns:

| Symptom | Possible Causes | Evidence to Inspect |
| --- | --- | --- |
| Fails in CI, passes locally | Different resources, OS, runtime, timezone, or dependencies | Runner image, CPU/memory, environment variables, tool versions. |
| Fails in full suite, passes standalone | Shared state, test order, shared ports/files/databases | Test order, fixture cleanup, namespaces, and resource ownership. |
| Fails after a fixed elapsed time | Timeouts, TTLs, leases, token expiry, or scheduled jobs | Deadlines, timestamps, expirations, and event timelines. |
| Fails randomly under high load | Races, contention, queue buildup, or generator bottlenecks | Concurrency, queue age, pool wait, resource pressure. |
| Assertion sees stale data right after write | Eventual consistency or cache invalidation delay | Commit position, replica lag, cache version, and polling conditions. |
| Port already in use or file creation fails | Resource leaks or parallel tests colliding on shared resources | Port allocations, process lists, temp paths, and cleanup logs. |
| Browser test intermittently misses an element | Unsettled UI, animations, unstable locators, or browser timing | Screenshots, DOM snapshots, network idle, and locator strategy. |
| Fails after rerun with same input but different ordering | Random seeds, concurrency, or nondeterministic iteration | Seeds, execution order, map/set iteration order, and thread schedules. |
| Tests slow down over time | Leaks, backlogs, cache growth, or runner degradation | Heap, threads, file descriptors, queues, and runner health. |
| Test times out yet service logs show completion | Test harness dropped response or observed wrong boundary | Correlation IDs, request/response traces, and client timeouts. |

Track failure rates by test ID, commit, runner, timestamp, shard, and environment type. A test failing only on one runner pool points to image or capacity issues; failures scaling with load and thread count point to real races.

## 4. Causes Related to Timing and Synchronization

### 4.1 Fixed Sleeps Are Not Synchronization

A common pattern is:

```java
startAsyncOperation();
Thread.sleep(500);
assertThat(resultRepository.find(id)).isPresent();
```

This assumes the operation always finishes within 500 ms. When CI slows down, the database lags, or the scheduler stalls, the assertion runs prematurely. Raising the sleep to 5 seconds may fail less often, yet it slows the suite and still breaks whenever the system takes longer than 5 seconds.

Sleeps are appropriate only when intentionally testing elapsed time, such as verifying a TTL or rate-limit window. For asynchronous completion, wait on actual state.

### 4.2 Condition-Based Polling with Bounded Timeouts

Example using Awaitility:

```java
await()
    .alias("order becomes visible after commit")
    .pollInterval(Duration.ofMillis(200))
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Order order = repository.findById(orderId).orElseThrow();
        assertThat(order.status()).isEqualTo(OrderStatus.CONFIRMED);
    });
```

The test waits on the actual business condition, finishes immediately once met, and fails clearly on timeout. Choose timeouts based on requirements and actual timing distributions—do not inflate them indefinitely just to pass.

Because the condition runs repeatedly, it must be idempotent. Never create orders, charges, messages, or new side effects inside a polling lambda. Trigger the action once, capture its ID, and poll state by ID.

### 4.3 Nested Timeouts and End-to-End Deadlines

A test can involve several timeouts: HTTP client, database query, polling condition, test framework, and the overall CI job. If an inner operation's timeout exceeds the outer deadline, the test can overrun or skip cleanup.

Design a time budget:

| Layer | Role |
| --- | --- |
| Operation timeout | Bounds a single HTTP/JDBC/broker call. |
| Condition timeout | Bounds total wait time for an asynchronous state. |
| Scenario deadline | Bounds setup, fault, recovery, and assertions for a scenario. |
| Test/job timeout | Bounds the entire test process or pipeline stage. |

Timeouts must reflect the SLO or contract under test. If a test validates a 60-second RTO, do not allow readiness polling alone to wait 60 seconds before data validation even starts.

### 4.4 Eventual Consistency and Choosing the Right Wait Condition

A write can commit on the primary before replicas, caches, search indexes, or consumers see it. Reading immediately from an asynchronous replica can legitimately observe stale data briefly.

Define the consistency contract:

- Is read-after-write guaranteed?
- Must reads hit the primary, or are replicas permitted?
- Is there a version, sequence, or watermark indicating convergence?
- Within what SLO bound must data become visible?
- Is the final condition mere record existence or completed business state?

If the contract guarantees strong read-after-write consistency yet the test observes stale data, that may be a product defect. If the contract allows eventual consistency within 2 seconds, wait on the right watermark with an appropriate timeout and still fail if the bound is exceeded.

### 4.5 Clocks, Timezones, and Scheduling

Tests relying on `currentTimeMillis`, local dates, or long sleeps can flake across timezones, DST transitions, clock adjustments, or NTP drift. Use a monotonic clock to measure durations within a process. Use UTC and record timestamp sources for cross-component event timelines.

For TTLs, certificate expiries, leases, or scheduled jobs, inject a clock abstraction or freeze time where possible. Never assume the test runner's clock matches the service's clock exactly.

## 5. Causes Related to Environment

### 5.1 Unstable Runner Resources

CI runners often share CPU, memory, disk, and network with other jobs. Throttling or memory pressure alters test durations, delays thread scheduling, and causes timeouts. Slow disks stall database container startups and artifact uploads.

Collect:

- Per-core CPU utilization and throttling.
- Memory/RSS, swap, OOM events, and GC stats.
- Disk I/O, filesystem free space, and inodes.
- Network RTT, packet loss, and DNS latency.
- Process/thread counts and file descriptor limits.
- Container quotas, node pressure, and runner queue time.

Never raise timeouts merely to mask under-provisioned runners. If a test requires minimum resources, declare and verify those preconditions before execution.

### 5.2 Uncontrolled External Dependencies

Tests may depend on external APIs, DNS, identity providers, package registries, cloud services, or vendor sandboxes whose latency and availability fluctuate over time.

Choose strategies matching test goals:

- Unit/contract tests: use fakes or mocks with explicit contracts to isolate logic.
- Integration tests: use real dependencies or matching containers when verifying protocols and persistence.
- Reliability/DR tests: must test real dependency failures in permitted environments.
- End-to-end tests: keep selected real dependencies to validate full flows, while documenting dependencies and their limits.

Do not mock every dependency and claim the system survives dependency outages. Conversely, do not tie unit/logic tests to public internet services when testing those services is not the objective.

### 5.3 Shared Data and Shared State

Flakiness frequently arises when tests share database schemas, tenants, queues, buckets, cache keys, files, or ports. Test A may delete rows Test B is reading; parallel tests may collide on identical business keys.

Mitigations:

- Scope data and resources using unique namespaces or test run IDs.
- Use fixtures with explicit setup and teardown.
- Never rely on implicit test ordering without declared dependencies.
- Delete resources by owner ID; avoid broad wildcards.
- Generate unique keys and idempotency keys per test run.
- Wait for background cleanup completion or enforce clear TTLs.
- Ensure teardown executes even when setup or assertions fail.

### 5.4 Configuration and Version Drift

Differences across local, CI, staging, and production-like environments produce divergent results:

- Runtime/JDK/browser/driver versions.
- Locales, timezones, encodings, and environment variables.
- CPU/memory quotas, kernels, and container runtimes.
- Database/cache/broker versions and tuning parameters.
- TLS, certificates, DNS, proxies, and network policies.
- Feature flags, secrets, schemas, and migration states.

Record image digests, build IDs, config revisions, and dependency versions in test artifacts. Avoid `latest` tags or unpinned dependencies whenever reproducibility is required.

## 6. Causes Related to Test Tooling

### 6.1 Load Generators Failing to Produce Target Load

A load generator can hit CPU limits, socket exhaustion, or ephemeral port limits. When it does, actual arrival rates fall below configured targets, measured latency can reflect queuing inside the generator, and results stop representing the system under test.

Monitor:

- Configured arrival rate vs. actual arrival rate.
- Generator CPU/memory and network usage.
- Pending requests, sockets, and generator connection pools.
- Coordinated omission in latency reporting.
- Actual active clients/workers and generator-side errors.

If the generator fails to keep pace with its schedule, mark the run invalid for capacity claims. Never report the target system as "passing" merely because the generator failed to drive full load.

### 6.2 Browser Automation and UI Timing

Browser tests flake due to animations, rendering delays, in-flight network calls, brittle locators, or DOM element replacements. `sleep(1000)` does not guarantee UI readiness.

Best practices:

- Use locators based on semantic roles, labels, or stable test IDs.
- Wait for elements to become visible/enabled or for specific business states.
- Disable animations in test mode unless animations themselves are under test.
- Wait on required network/state transitions rather than global network idle on pages with continuous polling.
- Capture screenshots, DOM snapshots, and browser console logs on failure.
- Avoid relying on absolute pixel coordinates or fragile element ordering.

### 6.3 Containers and Test Orchestration

Test harnesses sometimes launch containers without waiting for genuine health/readiness. Dynamic port mapping, startup delays, cleanup, and network aliases must be verified.

Never equate a running container process with a ready service. Wait for health checks or readiness probes with finite timeouts; record container images/versions, startup logs, and exit codes. Clean up containers by test run ID so one job never destroys another job's resources.

### 6.4 Test Frameworks and Parallel Execution

Test frameworks may execute in parallel, reuse fixtures, or retain static state across tests. If tests depend on global variables, system properties, or execution order, results vary with worker count.

Verify:

- Parallelism levels and shard assignments.
- Shared singletons, mutable static state, and test extension lifecycles.
- Shared ports, file paths, schemas, and queues.
- Thread safety of setup/teardown hooks.
- Determinism of test execution order.
- Whether reporting or coverage agents distort timing.

Running a test in isolation is only a diagnostic step. After fixing, re-run inside the full suite at production-CI parallelism.

## 7. Systematic Investigation Method

### 7.1 Preserve Evidence from Failing Runs

Each run should save:

- Commit SHA, branch, build ID, and test ID.
- Scenario version, test data seed, and random seed.
- Runner ID, OS, runtime, container image, and tool versions.
- Parallelism, shard, resource limits, and non-sensitive environment variables.
- Start/end UTC timestamps and monotonic durations if available.
- Logs, traces, screenshots, browser console output, service metrics, and exit codes.
- Correlation IDs, transaction IDs, and data states.

Do not save only stack traces. A stack trace may show only an assertion timeout, whereas metrics and traces reveal a slow dependency or throttled runner.

### 7.2 Classify by Pattern

| Pattern | First Investigation Direction |
| --- | --- |
| Fails at same assertion after roughly fixed duration | Timeouts/deadlines or wrong contract. |
| Fails at varied points across the suite | Shared resources, environment pressure, or test ordering. |
| Fails only as parallelism increases | Races, shared state, port/data collisions, or capacity limits. |
| Fails only on one runner/image | Toolchain, OS, resource limits, or configuration. |
| Fails for specific seeds or inputs | Data-dependent bugs or nondeterministic ordering. |
| Fails after long durations | Leaks, TTL/expiry, queue growth, or scheduled jobs. |
| Fails when dependencies slow down | Timeouts, retries, eventual consistency, or failure propagation. |
| Fails after deploys/maintenance | Lifecycle handling, readiness, connection draining, or schema compatibility. |

Patterns guide initial hypotheses; confirm them using evidence from the actual failing run.

### 7.3 Controlled Repetitions

Repeated runs estimate failure frequency and expose reproduction triggers. Record run count, passes/fails, runners, seeds, parallelism, and durations. Vary one factor at a time when possible.

Example:

1. Run 20 times sequentially on the same runner with the same seed.
2. Run 20 times on a different runner with the same image and seed.
3. Run 20 times at realistic pipeline parallelism.
4. Inject controlled dependency latency.
5. Compare failure rates and runtime evidence.

Failing only under parallel runs points to races or shared state. Failing only on one runner points to environment issues. Failing when dependency latency increases suggests faulty timeouts or product resilience gaps.

Never loop indefinitely waiting for a pass. Define run counts and stop criteria upfront, then report observed frequencies alongside sample-size bounds.

## 8. Quantifying Flakiness and Interpreting Statistics

If a test fails `f` times across `n` equivalent runs, the observed failure rate is:

\[
\hat{p}_{fail} = \frac{f}{n}
\]

For example, 3 failures in 100 runs gives a 3% observed rate. This is an estimate, not the exact true probability. With small sample sizes, uncertainty is wide; always report both failure count and sample size.

Observing zero failures does not prove zero failure probability. Assuming independent runs under identical conditions, the Rule of Three gives an approximate 95% upper bound when zero failures are observed:

\[
p_{upper} \approx \frac{3}{n}
\]

For example, 0 failures in 30 runs implies an upper bound around 10%, which is insufficient to claim ultra-high stability. If runs share runners or state, they may be correlated, making this bound overly optimistic.

Stratify results by:

- Runner/image and execution region.
- Sequential/parallel mode and concurrency level.
- Seed/test data cohort.
- Dependency latency or fault conditions.
- Commit/release and config revision.
- Time of day, background load, and resource pressure.

Never aggregate across heterogeneous conditions into a single percentage if doing so masks a runner pool or workload with high failure rates.

## 9. Fixing Timing and Synchronization Flakiness

Practical rules:

1. Wait for the required condition, not an arbitrary duration.
2. Bound timeouts based on contracts/SLOs.
3. Keep each inner polling operation timeout shorter than the overall deadline.
4. Make polling conditions idempotent with zero side effects.
5. Ignore only specific expected transient exceptions; never swallow all exceptions.
6. Log the last observed value, poll count, and elapsed time on timeout.
7. Use monotonic clocks for durations and UTC for event timelines.
8. Wait on watermarks/versions when proving eventual consistency.

Simple custom polling illustration:

```java
long deadline = System.nanoTime() + timeout.toNanos();
while (System.nanoTime() < deadline) {
    if (conditionIsSatisfied()) {
        return;
    }
    Thread.sleep(pollInterval.toMillis());
}
throw new AssertionError("Condition was not satisfied before deadline");
```

This snippet illustrates the idea only. Production test helpers must validate positive timeouts/intervals, handle interrupts properly, bound each condition call's duration, and include the last observed state in error messages. If the project already uses Awaitility or a similar library, standardize on one consistent pattern rather than building ad-hoc helpers.

## 10. Fixing Environment and Shared-State Flakiness

### 10.1 Build Reproducible Environments

- Pin runtime, browser, driver, container image, and dependency versions.
- Declare resource requirements and verify runners pre-test.
- Use container/service fixtures with readiness probes.
- Allocate isolated namespaces, ports, schemas, buckets, and queues per test run.
- Use fixed seeds when determinism is needed; log seeds when randomizing.
- Verify timezone, locale, encoding, and clock assumptions.
- Clean up data by owner using idempotent cleanup routines.

### 10.2 Isolate Parallel Tests

Parallel tests require clear resource ownership. Use unique identifiers incorporating test run IDs, transaction IDs, and namespaces. When a test requires a singleton or shared dependency, enforce scoped serialization/locks with timeouts instead of relying on accidental execution order.

Never share mutable accounts or records across concurrent tests without reliable reset mechanisms. Snapshots/fixtures can establish consistent starting states provided versions and schemas are verified.

### 10.3 Safe Cleanup

Cleanup must run even when tests fail or cancel. However, cleanup must never delete resources owned by other tests. Tag/label resources with run IDs and verify ownership before deletion. For queues or databases, cleanup must account for committed transactions vs. in-flight work.

## 11. Fixing Tooling Issues

### 11.1 Load Generators

- Verify actual arrival rates and generator resources.
- Separate generator queuing time from service response latency.
- Use proper histograms and percentiles rather than averages alone.
- Check connection reuse, ephemeral ports, and socket states.
- Ensure generators do not throttle down when services slow if simulating open workloads.
- Pin tool versions and save load-generation configs.

### 11.2 Browser Automation

- Use stable semantic/test-ID locators.
- Wait on element states and business outcomes.
- Capture screenshots, DOM snapshots, and console/network logs on failure.
- Disable or synchronize with animations when motion is not under test.
- Isolate browser profiles, download directories, and sessions.
- Record browser/driver versions and viewport dimensions.

### 11.3 Containers and Test Orchestration

- Wait on real health/readiness rather than process startup.
- Use dynamic port mapping and query assigned ports at runtime.
- Record container logs, exit codes, and image digests.
- Enforce startup and teardown timeouts.
- Prevent one job's cleanup from tearing down another job's containers/networks.

## 12. Retries, Quarantine, and Managing Flaky Tests

### 12.1 Retries Aid Diagnostics but Do Not Prove a Clean Pass

Retries can gather extra evidence or reduce pipeline disruption during investigation. However, if a test fails first and passes on retry, record the result as flaky/retried—never as a clean pass.

Never use repeated retries to mask intermittent product defects. For tests checking data loss, duplicate payments, failover, or RTO/RPO, even a single failure is critical evidence that must be preserved.

### 12.2 Controlled Quarantine

If quarantining is necessary to protect pipelines, require:

- Rationale and flakiness evidence.
- An owner responsible for investigation.
- A tracking ticket/action item and review deadline.
- Risk severity of the behavior guarded by the test.
- An out-of-band schedule to keep running the test during quarantine.
- Clear re-entry criteria.

Never quarantine critical correctness or data-loss tests without compensating controls. Quarantine must never become a permanent ownerless graveyard.

### 12.3 Re-Entry Criteria

Before removing a test from quarantine:

1. Root cause is identified, or residual risk is explicitly accepted by an owner.
2. The test has been fixed or the environment/tooling stabilized.
3. Controlled repetitions pass under realistic parallelism.
4. Evidence confirms product defects are not being masked.
5. The test runs in the main suite and results are monitored post-re-entry.

## 13. Example: Intermittent Database Failover Test

A reliability test submits a transaction, triggers database failover, and queries an API to verify the transaction. The test uses `Thread.sleep(2_000)` before asserting. Locally it usually passes; in CI, queries intermittently return stale data.

Investigation reveals:

- The primary committed the transaction and returned an acknowledgment.
- After failover, a new replica was promoted, yet some reads still routed to another replica endpoint.
- The test checked only record existence without verifying version/commit position.
- CI runners have higher network latency, widening the replication lag window.

This cannot be dismissed simply as test timing. Check the contract: if the API guarantees read-after-write post-acknowledgment, returning stale data is a product defect. If the API allows eventual consistency, the test must wait on the right watermark within the SLO bound.

An improved version of the test:

1. Records transaction ID, idempotency key, and commit position.
2. Verifies failover switched the writer and enforced fencing properly.
3. Polls the API or authoritative store by transaction ID/version.
4. Sets timeouts aligned with recovery objectives and short per-operation timeouts.
5. Logs last observed version, route/region, and replication lag upon timeout.
6. Reconciles the ledger to detect missing, duplicate, or unknown transactions.
7. Repeats across multiple runners and loads to gauge environmental effects.

If the test still catches out-of-contract read-after-write violations, keep it tracked as a product defect—do not quarantine it simply due to low failure frequency.

## 14. Example: UI Test Flaky Due to Tooling and Animations

A browser test clicks "Submit," sleeps 1 second, and checks for a success banner. On fast laptops it passes; on slower CI runners, animations and API calls have not finished, causing assertions to fail.

Fixes:

- Use role/name or test-ID locators.
- Wait for the button to be enabled before clicking.
- Wait on the API response or specific order state.
- Wait for the success message to become visible with a finite timeout.
- Capture screenshots, DOM, and network traces on timeout.
- Isolate browser profiles and test data.

If the API legitimately returns an error or the order is not created, the test must fail. Never retry clicks or lengthen sleeps to hide backend errors.

## 15. Connecting Flakiness to SLIs/SLOs and Reliability Engineering

Flaky tests erode trust in test signals. When teams see frequent false alarms, they start ignoring real alerts or overusing retries and quarantine—reducing their ability to catch regressions before production.

Monitor test suite health as its own system:

- Flake rate by test, suite, runner, and release.
- First-attempt pass rate and retry pass rate.
- Median/p95 duration and timeout counts.
- Quarantined test percentage and quarantine age.
- Percentage of failures capturing complete artifacts.
- Rate of flaky tests root-caused and closed.
- Rate of real product defects caught by reliability scenarios.

Do not chase a zero flake rate by deleting hard tests or relaxing thresholds. Separate test instability from intermittent system behavior and prioritize tests by criticality.

For service SLIs/SLOs, tests must uphold the measurement contract. A test flake caused by broken polling must not count against product availability; conversely, real data defects or timeouts must be recorded. Clearly separate test-harness failures from service-under-test failures in reports.

## 16. Pre-Stabilization Sign-Off Checklist

- [ ] Test defines clear objectives and contract/SLO-aligned assertions.
- [ ] Test flakiness is distinguished from intermittent product defects.
- [ ] Fixed sleeps do not replace synchronization on asynchronous state.
- [ ] Polling enforces finite timeouts, per-operation timeouts, and an overall deadline.
- [ ] Polling conditions produce zero side effects and ignore only known transient exceptions.
- [ ] Timestamps, clocks, timezones, and TTLs are handled properly.
- [ ] Runner resources, dependencies, images, and tool versions are recorded.
- [ ] Test data, ports, schemas, queues, and browser sessions are isolated.
- [ ] Load generator actual rates and resources are verified.
- [ ] Failure artifacts capture seeds, versions, logs, traces, and environment state.
- [ ] Controlled repetitions report counts, sample sizes, rates, and bounds.
- [ ] Retries/quarantine have owners, deadlines, and re-entry criteria.
- [ ] Test is re-verified inside the full suite at realistic parallelism.
- [ ] Correctness bugs, data loss, duplicates, or SLO breaches are never masked.

## Conclusion

Flaky tests can stem from timing, environments, shared state, runner resources, or tooling—or signal real concurrency and reliability defects in the product. Preserve failure evidence, classify by pattern, run controlled repetitions, and check contracts before labeling a failure a false positive. Condition-based synchronization with finite timeouts, state isolation, pinned environments, verified generators, and transparent retry/quarantine governance strengthen test signal reliability without hiding regressions.
