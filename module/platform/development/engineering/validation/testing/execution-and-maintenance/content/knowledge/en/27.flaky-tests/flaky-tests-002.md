# Root-Cause Categories: Timing, Ordering, Concurrency, and Environment

A flaky test is a test that produces different results across runs even though the source code, input data, and conditions are assumed to be equivalent. Sometimes the test passes, sometimes it fails; occasionally the error disappears when run in isolation or surfaces when CI is under heavy load. This phenomenon erodes pipeline confidence: the team cannot tell whether a red build is a real regression, a bug in the test, or environmental fluctuation.

Most flaky tests can be investigated across four root-cause categories: timing, execution order, concurrency, and environment. These categories can overlap. A wait that is too short may fail only when multiple workers load the backend; a test depending on stale data may surface only when execution order changes; a slower browser in CI may expose a race condition more easily. Categorization helps formulate hypotheses and choose appropriate tests, though evidence is required to confirm the root cause.

## 1. Identifying Flaky Tests and Distinguishing from Consistent Regressions

A test is considered flaky when the same execution conditions can yield inconsistent results. However, you must verify whether the conditions are truly identical. Differences in commit, browser version, data, seed, worker count, or environment can explain discrepancies without being flakiness in the narrow sense.

Common signs:

- A test fails once and passes on re-run with no source code changes.
- A test fails only on CI, while always passing on developer machines.
- A test fails only when running the full suite, reversing order, or enabling multiple workers.
- A test times out inconsistently despite identical actions and data.
- A test depends on time of day, wait durations, system load, or external service state.
- Retries turn the pipeline green, yet the initial failure has no clear cause.

Distinguishing three situations:

| Situation | Characteristics | Handling Direction |
|---|---|---|
| Consistent regression | Same conditions reproduce the failure almost every time | Treat as a product defect or incorrect test assertion |
| Flaky test | Equivalent conditions yield changing results | Find the source of variation and eliminate uncontrolled dependencies |
| Changed run conditions | Build, data, browser, configuration, or load differs | Standardize and record conditions before comparing |

Do not label every CI-only failure as flaky. If CI accurately simulates production load or configuration and the product consistently times out, that may be a performance or reliability defect requiring a fix.

## 2. Timing-Related Causes

This category occurs when a test assumes an action will finish within a fixed duration, or when results depend on clocks, schedules, or when an asynchronous task updates state.

### 2.1. Fixed Sleeps Instead of Condition Waits

A test uses `sleep(1000)` after clicking a button, assuming the UI will update within one second. On a fast machine, the test passes; on a busy CI runner or slow network, the update is incomplete and the assertion fails. Increasing sleep to 5 seconds may lower the failure probability, but it lengthens the suite and still provides no guarantee.

Unstable example:

```ts
await page.getByRole('button', { name: 'Lưu' }).click();
await page.waitForTimeout(1000);
await expect(page.getByRole('status')).toHaveText('Đã lưu');
```

Wait on a meaningful condition instead:

```ts
await page.getByRole('button', { name: 'Lưu' }).click();
await expect(page.getByRole('status')).toHaveText('Đã lưu', {
  timeout: 8000,
});
```

Waiting on conditions lets the test proceed as soon as the state is reached and reports a specific error if it is not met within the limit. Timeouts should still be chosen based on empirical measurements; do not increase them indefinitely to mask hanging requests.

### 2.2. Asynchrony and Eventual Consistency

An operation may complete on the frontend before data is written or synchronized on the backend. For example, the UI shows "Sent" once a message enters the queue, while a consumer needs more time to update the database. A test reading the database immediately may see stale data.

Identify the exact completion condition per the system contract:

- Was the request sent or was a successful response received?
- Was the message accepted into the queue or processed by the consumer?
- Did the transaction commit or is the data readable from a replica?
- Did the UI show optimistic state or did the server confirm the final state?

Tests should wait for an observable final state, using bounded polling or waiting for an appropriate event/acknowledgement. Do not substitute an arbitrary sleep for synchronization.

### 2.3. Clocks, Dates, and Timezones

Tests depending on `Date.now()`, the current date, timezones, or daylight saving time (DST) can vary depending on when they run. Common failures include tokens expiring mid-test, month rollovers, midnight transitions, locale-specific date formatting, or duration calculations skewed by DST.

Mitigations:

- Inject a clock or use fake timers for time logic that needs control.
- Fix timezone/locale when tests require deterministic outcomes.
- Construct data with explicit timestamps rather than relying on the current date.
- Use UTC for storing and comparing instants; test timezone conversions separately.
- Cover boundaries such as end of day, end of month, leap years, and DST transitions.
- Distinguish wall-clock time for recording timestamps from monotonic clocks for measuring durations.

Do not fake all time in tests that need to verify real integration with a scheduler or expiration system. For such tests, use a controllable service clock if available, or construct bounded, isolated time scenarios.

### 2.4. Animations, Debouncing, Polling, and Timeouts

UIs with animations, debouncing, or throttling may render elements late, enter transitional states, or delay events. A test clicking as soon as an element begins appearing may fire before it stabilizes. A test checking search results immediately after typing may read results from an earlier query.

Wait for the final state or completion signal, such as locator visible/enabled, the response of a specific request, a new URL, or result content matching the current query. If animation is out of scope for the test, reduced motion can be enabled in test configuration to reduce variance, though dedicated tests are still needed for motion behavior if the product supports it.

## 3. Execution-Order Causes

This category occurs when a test implicitly relies on data, configuration, or state produced by another test. When the suite runs in a familiar order, the dependency may stay hidden; when the runner shuffles tests or splits shards, the failure surfaces.

### 3.1. Fixture and Data Leakage

One test creates a shared user without cleaning up; another test looks up that user and assumes only one record exists. Under a different execution order, the user may not exist yet or multiple stale records may exist. This is an order dependency.

Each test should create its own fixtures with unique IDs rather than using results left by other tests. Shared data should be immutable with clear ownership. Cleanup should delete only resources created by the current test.

### 3.2. Unrestored Process State and Hooks

Tests can alter global variables, environment variables, mocks, fake timers, module caches, or event listeners. If not restored during teardown, subsequent tests observe altered state.

For example, one test enables fake timers without calling `useRealTimers()`; the next test awaits a real promise or timeout and never progresses. Another test modifies `process.env.TZ` or a feature flag and forgets to restore it.

Save prior values, restore them in `finally` or teardown hooks, and verify teardown runs even when assertions fail. For module state that is hard to reset, consider running tests in separate processes or using the runner's module-reset API in a controlled way.

### 3.3. Hook and Cleanup Ordering

`beforeAll`, `beforeEach`, `afterEach`, and `afterAll` have different scopes. A suite-level fixture may be mutated by multiple tests. An `afterAll` cleanup might execute while another worker is still using a shared resource if fixture scope is misdesigned.

Track when fixtures are created and destroyed, check which test owns which data, and ensure cleanup matches the corresponding scope. Avoid using global hooks to create mutable state for all tests.

### 3.4. Detecting via Randomization

Reversing or shuffling execution order is a way to uncover hidden dependencies. Record the seed, algorithm, and actual order list. If a failure appears only after test A, try A then B and B then A, then run B with a clean fixture. If needed, bisect the preceding tests to isolate the interfering test.

Do not fix this by hardcoding suite order unless ordering is part of an explicitly documented integration workflow. Hardcoding order hides the issue and makes the suite brittle as new tests are added.

## 4. Concurrency-Related Causes

This category surfaces when multiple tests, workers, or jobs access a mutable resource simultaneously. Outcomes depend on the interleaving schedule of reads, writes, locks, and cleanups.

### 4.1. Shared Data Contention

Two tests modify the same account, reserve the last item in stock, or delete the same cache key. One test reads state before the other writes; both then assume the precondition still holds.

The primary fix is isolating data per test/run/worker. When business logic genuinely requires handling contention, use transactions, atomic updates, or appropriate locking and write integration tests verifying invariants. Do not use sleeps to reduce the probability of overlapping operations.

### 4.2. Contended Infrastructure Resources

Multiple workers may bind to the same port, write to the same file, share a download directory, exhaust a connection pool, call a sandbox API, or start services on the same port. This causes errors that occur only during parallel execution.

Each worker should have its own namespace, port, or temporary directory. For databases, bound connections and isolate schemas; for queues, use distinct topics or correlation IDs; for files, create directories keyed by run ID and worker ID. If isolation is not possible, limit concurrency specifically for the contending test group.

### 4.3. Races in the Application or Test Harness

A non-atomic read-modify-write can lose updates. A test may click a button twice because the event was not disabled; two requests create duplicate data. A background promise may keep running after a test finishes and alter state for the next test.

Use traces, request IDs, and timestamped logs to reconstruct read/write ordering. Check for unawaited promises, unremoved listeners, and uncancelled tasks. At the product layer, apply transactions, atomic updates, idempotency, or locks per business requirements. At the test layer, await proper state and close resources after each test.

### 4.4. Concurrency Overload

As worker count rises, the backend or runner may become overloaded. Requests slow down, browsers take longer to launch, databases hit connection limits, and timeouts appear. This may be test flakiness, or it may be a real product performance issue.

Measure CPU, RAM, throttling, database connections, queue depth, request latency, and test duration by worker count. Increase concurrency step by step and compare. If reducing workers stabilizes the test, that points to contention or capacity; the next step is identifying the exact bottleneck, not locking the suite to one worker forever.

## 5. Environment-Related Causes

Tests may run on the same commit while receiving different environments. Differences include software, configuration, data, resources, network, and external services.

### 5.1. Runtime and Browser Version Differences

Node.js, Java, Python, browser engines, drivers, fonts, or system libraries can differ between local machines and CI. Subtle differences in timing, CSS, APIs, or serialization can destabilize tests.

Pin runtime and browser versions in CI, record image/container digests, and update intentionally. When a failure occurs only on one browser or OS, preserve that exact version and configuration during reproduction. Do not just log "Chrome" or "Linux"; record the exact version.

### 5.2. Configuration, Locale, and Feature Flags

Missing or differing environment variables, timezones, locales, encodings, feature flags, and permissions can send tests down different code paths. For instance, a test assumes `MM/DD/YYYY` date formatting while CI uses `vi-VN`; a feature flag is enabled only in staging; a token holds different permissions across runners.

Manage test configuration centrally, validate required variables before running, and log an allowlist of non-sensitive metadata. Do not dump the entire environment into logs, as this can leak secrets.

### 5.3. Environment Data and External Services

Staging may contain mutable data altered by others, sandboxes have quotas, third-party APIs enforce rate limits, or services get deployed mid-run. Tests relying on live shared data are hard to reproduce.

Prefer isolated fixtures, service containers, or mocks at proper boundaries when the goal is not testing the external provider. For external integration tests, use dedicated sandbox accounts, manage quotas, and record service health. Pre-suite health checks help distinguish `blocked` due to environment from `fail` due to the product.

### 5.4. Runner Network and Resources

DNS, proxies, VPNs, packet loss, latency, CPU throttling, insufficient RAM, full disks, or cache misses can make execution times fluctuate. Tests with tight timeouts fail more often under these conditions.

Collect network latency and errors, resource metrics, and runner status. Set timeouts based on actual duration distributions with headroom. Do not raise timeouts to mask a runner repeatedly hitting OOM or an overloaded dependency.

## 6. Symptom-Based Diagnostic Table

The following table helps choose the first diagnostic experiment. It serves as an investigation guide, not an automatic conclusion.

| Observed Symptom | Category to Check First | Discriminating Experiment |
|---|---|---|
| Passes alone, fails in suite | Ordering / shared state | Run the group containing the failing test, reverse order, check fixtures and cleanup |
| Fails only with multiple workers | Concurrency / capacity | Run 1 worker then increase gradually; check DB, files, ports, and queues |
| Fails after a short wait or slow CI | Timing | Replace sleep with condition wait; log step-by-step duration |
| Fails at midnight or month-end | Clock / timezone | Fix clock, timezone, and temporal data |
| Fails only on one browser/OS | Environment | Pin version and compare engine, fonts, viewport, locale |
| Retries frequently make it pass | Timing / race / environment | Preserve first attempt, compare requests, seed, worker, and resource metrics |
| Failures rise when running multiple staging jobs | Capacity / environment data | Limit jobs, separate namespaces, and monitor service latency |
| Results change after deploy or dependency update | Environment drift | Compare commit, image digest, lockfile, and configuration |

## 7. Controlled Investigation Process

When a flaky test is reported, preserve evidence of the first failure and vary one factor at a time to identify the root cause.

1. **Freeze run information:** Save run ID, commit, test ID, attempt, seed, browser/version, OS, worker, shard, locale, timezone, data, and artifacts.
2. **Confirm the symptom:** Re-run on the same commit and configuration; record pass/fail counts, not just the final outcome.
3. **Isolate scope:** Run the test alone, run in suite, reverse order, and run seeded randomization.
4. **Check concurrency:** Run with one worker, then step up gradually; keep data and order constant when comparing.
5. **Check timing:** Log duration of each action, request, and assertion; look for fixed sleeps, bad polling, and unfinished background tasks.
6. **Check environment:** Compare browser, runtime, image, config, locale, network, and service health.
7. **Form hypothesis and verify:** Choose one small change to test the hypothesis; record before/after results.
8. **Fix the root cause:** Isolate data, synchronize operations, standardize the environment, or fix the product bug.
9. **Verify:** Reproduce the failing condition, re-run relevant suites, and monitor flaky rate in CI.

Avoid changing seed, workers, browser, timeout, and data simultaneously. If multiple variables change at once, a green result does not tell you which cause was resolved.

## 8. Designing Tests to Reduce Timing Variance

Tests should wait on state, control clocks, and avoid relying on external schedules. Practices include:

- Wait for locator visible/enabled or business state instead of fixed sleeps.
- Use bounded timeouts per action and per test; log clearly which action timed out.
- Inject clocks for date/time logic and use fake timers with guaranteed teardown.
- Wait for specific responses or events; do not match a generic URL if multiple similar requests fire.
- Wait for background tasks to finish per contract, not by guessing durations.
- Avoid asserting on animations or unsettled content; enable reduced motion where appropriate.
- Do not use current time to generate data unnecessarily; use fixed timestamps in fixtures.

Example of bounded polling for an asynchronous state:

```ts
async function waitForStatus(
  readStatus: () => Promise<string>,
  expected: string,
  timeoutMs: number,
): Promise<void> {
  const deadline = performance.now() + timeoutMs;

  while (performance.now() < deadline) {
    if (await readStatus() === expected) return;
    await new Promise((resolve) => setTimeout(resolve, 200));
  }

  throw new Error(`Status did not become ${expected} within ${timeoutMs} ms`);
}
```

This is an illustrative helper. Real projects need cancellation support, logging of the final observed state, and appropriate backoff; if an API provides events or subscriptions, prefer event waiting over polling. `performance.now()` is used for a monotonic deadline unaffected by system clock adjustments.

## 9. Designing Tests to Reduce Order Dependencies

- Each test creates its own required data and state.
- Use unique IDs per run/test/attempt for mutable data.
- Scope fixtures clearly: per-test, per-worker, per-suite, or run-wide immutable.
- Restore mocks, timers, listeners, environment variables, and global state.
- Clean up only test-owned resources and ensure cleanup is idempotent.
- Do not allow tests to consume results or records created by other tests.
- Run randomization and reverse-order checks periodically to detect new dependencies.
- If a workflow requires sequential steps, model it intentionally within one test scenario.

A test suite does not require every test to have zero internal sequence. A workflow test can have sequential steps because that is the behavior under verification. What must be avoided is independent test cases implicitly relying on state left behind by other tests.

## 10. Designing Parallel-Safe Tests

- Isolate database schemas, tenants, queue topics, cache keys, and temporary directories per run or worker.
- Use transactions, atomic updates, or locks when business logic requires protecting concurrent updates.
- Allocate dynamic ports or dedicated containers for services needing isolation.
- Bound connection pools and worker counts to dependency capacity.
- Do not share mutable accounts across concurrent tests.
- Await all promises and stop background tasks before a test finishes.
- Prevent one worker's teardown from deleting resources in use by another worker.
- Increase concurrency incrementally and monitor CPU, RAM, DB latency, queue depth, and request rate.

If a resource cannot be isolated, serialize only the specific group of tests that require it and document why. Do not throttle the entire suite down to one worker if only one test group shares a resource.

## 11. Standardizing Environments and Run Conditions

A reproducible run must record and control the following values:

| Category | Information to Pin or Record |
|---|---|
| Source | Commit SHA, branch, test version |
| Runtime | Node/Java/.NET version, package lockfile, OS/container image digest |
| Browser | Engine, product/version, driver, and device profile |
| Configuration | Feature flags, allowlisted env vars, locale, timezone, encoding |
| Data | Fixture version, seed, namespace, initial state |
| Schedule | Worker, shard, test order, retry, timeout |
| Resources | CPU quota, RAM limit, disk, network/proxy, and runner load |
| Dependencies | Service version, health, quota, and sandbox status |

Pinning versions helps reproduce specific conditions, yet intentional browser/runtime upgrade plans remain necessary to catch compatibility issues with new versions. Do not keep environments outdated forever just to keep tests green.

## 12. Managing Retries and Quarantine

Retries can keep a pipeline moving during transient errors, but they are not a fix for flakiness. Every attempt must be saved with seed, timestamp, worker, status, and artifacts. If the first attempt fails and a retry passes, mark the test flaky and create investigation data.

Quarantine can be used temporarily for severely noisy tests, provided it defines:

- Reason and evidence for quarantining the test.
- Responsible owner.
- Start date and review deadline.
- Scope excluded from release gates and accepted risk.
- Isolated or nightly run setup to continue collecting data.
- Exit criteria for removing quarantine and verifier.

Do not delete flaky tests or ignore them indefinitely. If a test covers a critical flow, evaluate alternative testing measures during quarantine.

## 13. Tracking Flaky Rate and Fix Effectiveness

Track by test, browser, worker, environment, and root-cause category to locate hotspots. Useful metrics include:

- Proportion of tests with inconsistent results across attempts under the same conditions.
- First-attempt pass rate vs. pass-after-retry rate.
- Failures broken down by timing, order, concurrency, or environment.
- Quarantined test ratio and mean quarantine age.
- Investigation time and time from detection to fix.
- Reoccurrence rate after defects are closed.
- Pipeline duration and resource cost before/after fixes.

Define denominators clearly. For example, `flaky rate` can be computed as tests with at least one inconsistent outcome divided by total tests run within a window. Some organizations compute by attempts; document the formula consistently to compare over time. Do not treat a single retry pass as proof that a test is stable.

## 14. Example Diagnostic Matrix

Suppose test `checkout-submit` fails inconsistently. The team can run the following experiments and store results:

| Experiment | Controlled Change | If Failure Disappears or Appears, Examine |
|---|---|---|
| Isolated run | Run only `checkout-submit` with clean fixture | Dependency on other tests or the test itself |
| Reverse order | Run suspected tests before/after `checkout-submit` | Shared state, setup, or cleanup |
| Single worker | Keep data, reduce workers to 1 | Races or capacity under parallel execution |
| Multi-worker | Increase workers incrementally | DB, queue, port, file, or CPU/RAM contention |
| Condition wait | Replace sleep with response/state assertion | Timing and eventual consistency |
| Fixed clock/locale | Lock time and locale | Date boundaries, timezone, or formatting |
| Locked runtime/browser | Use exact image and version from failing run | Environment drift |
| Low/high load | Run on idle runner and busy runner | Resource contention or performance bug |

Change only one dimension per experiment. Record negative results too, as they eliminate hypotheses. Once minimal triggering conditions are found, create a regression test or harness reproducing that exact condition.

## 15. Triage and Resolution Checklist

- [ ] Confirmed runs share the same commit, data, and necessary configuration.
- [ ] Saved first attempt, retries, seed, ordering, and artifacts.
- [ ] Checked timing causes: sleeps, timeouts, clocks, async, and eventual consistency.
- [ ] Checked ordering causes: fixtures, hooks, global state, and cleanup.
- [ ] Checked concurrency causes: shared data, locks, ports, queues, and capacity.
- [ ] Checked environment causes: runtime, browser, locale, config, network, and services.
- [ ] Varied one factor at a time to test hypotheses.
- [ ] Fixed at the source rather than merely increasing timeouts or retries.
- [ ] Re-ran under the exact failing condition and related regression suite.
- [ ] If quarantined, recorded owner, reason, review deadline, and risk scope.
- [ ] Tracked metrics confirming flaky rate dropped while pipeline duration remains reasonable.

The timing, ordering, concurrency, and environment categories provide a practical framework for investigating flaky tests. When teams record full run conditions, vary one variable under control, and fix the true source of variance, tests become more stable while continuing to expose real product and operational environment risks.
