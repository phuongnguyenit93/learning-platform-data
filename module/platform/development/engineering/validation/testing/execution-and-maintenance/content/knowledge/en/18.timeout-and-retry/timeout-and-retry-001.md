# Setting Timeouts per Operation, Test, Suite, and Overall Job

A test run can hang on a UI action, wait on a request, execute setup code, wait for an entire test, or get stuck inside a large suite. If you only place a single timeout at the end of the pipeline, the team typically knows the job ran out of time but struggles to identify which work consumed it. If you set timeouts too short on individual operations, tests fail due to normal CI environment latency. Therefore, limits must be configured across multiple layers and time budgets allocated from the outside in.

In test operations, timeouts are part of test and CI/CD design. Appropriate timeouts help detect non-progressing operations, bound occupied resources, and make it possible to collect evidence. Timeouts must be paired with task cancellation, error handling, and controlled retries; merely stopping waiting while leaving background work running can leak resources or cause side effects.

## 1. Distinguishing Four Timeout Layers

A pipeline usually has at least four time layers. Each layer protects a different scope and needs its own error message.

| Layer | Scope | Examples | What you need to know on timeout |
|---|---|---|---|
| Operation / action | A specific action inside a test | Waiting for an element to be visible, loading a page, calling an API, downloading a file | Which action timed out, how long it waited, final state |
| Test | An entire test case, potentially including setup, actions, and assertions per the runner's rules | Login and profile update test | Which test timed out, the last step, logs and traces |
| Suite or project | A group of tests or a single runner execution | UI regression suite on Chromium | Which group did not finish, which test was running, remaining test count |
| Job or pipeline | The entire CI job, potentially including checkout, installing dependencies, build, tests, artifact upload | Browser testing job on a worker | Which stage consumed time, which step was terminated by the runner |

These layers have an inclusion relationship: an operation lives inside a test, a test lives inside a suite or project, and a suite runs inside a job. Outer-layer timeouts must be large enough for inner layers to finish under normal conditions, while still leaving time for teardown and artifact saving. If an operation timeout is longer than the test's remaining time, the job may terminate the test before the operation reports its own timeout; the resulting report is usually less useful.

An illustrative configuration might look like:

```text
CI Job                  30 minutes
└── Test suite          22 minutes
    ├── Test case       45 seconds
    │   ├── Navigation  12 seconds
    │   ├── UI action    8 seconds
    │   └── Assertion    5 seconds
    └── Teardown / report saving: remaining budget
```

The numbers above only illustrate the relationship between layers. Actual values must be based on project metrics, test type, CI resources, and feedback-time requirements. Do not copy a fixed set of numbers across every suite.

## 2. Setting Timeouts at the Operation Level

An operation timeout limits the wait time for a specific action. Examples include waiting for navigation, waiting for a locator to appear, awaiting a response, downloading a file, or calling a test service. This is usually the layer closest to the root cause, so errors must specify the action name and the condition being awaited.

Do not use the same limit for every action. Waiting for an already-rendered button usually needs less time than a large file upload flow or navigating through an external service. Categorize operations:

- **DOM interaction:** waiting for an element to be visible, enabled, stable, or receive an event.
- **Navigation:** waiting for URL, document, or application state after navigation.
- **Network/API:** waiting for a response, streaming, polling, or server-side asynchronous task.
- **Large resources:** uploading, downloading, generating reports, or file processing.
- **Business conditions:** waiting for order status, background jobs, or synchronized data.

Prefer waiting on meaningful conditions rather than sleeping for a fixed duration. For example, waiting for a "Saved" notification or the corresponding response lets the test finish as soon as the condition is met. `waitForTimeout(5000)` always waits a full five seconds even if the app finishes in 100 milliseconds, while still failing if the environment takes longer than five seconds.

Playwright example:

```ts
import { test, expect } from '@playwright/test';

test('save profile and confirm status', async ({ page }) => {
  await page.goto('/profile', { timeout: 12_000 });

  const saveButton = page.getByRole('button', { name: 'Save' });
  await expect(saveButton).toBeVisible({ timeout: 4_000 });
  await saveButton.click({ timeout: 5_000 });

  await expect(page.getByRole('status')).toHaveText('Saved', {
    timeout: 6_000,
  });
});
```

The limits in the example above are individual limits for each wait API. The test still needs an overall timeout large enough for the entire flow. When an operation fails, the error message must indicate whether it was waiting on navigation, a locator, or an assertion; do not catch every timeout and rethrow a generic "test failed" error.

## 3. Setting Timeouts at the Test Level

A test timeout limits how much time a single test case is allowed to consume. It protects the runner from tests hanging due to infinite loops, unresolved promises, events that never fire, or an operation without its own timeout.

Test timeouts need to cover the execution steps specified by the runner. Check your runner's documentation to know whether the timeout includes `beforeEach`, fixture setup, and teardown hooks; frameworks do not necessarily apply these identically. If teardown has a separate limit, an appropriate cleanup budget must be provided.

Playwright Test configuration example:

```ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  timeout: 45_000,
  expect: {
    timeout: 5_000,
  },
  use: {
    actionTimeout: 8_000,
    navigationTimeout: 15_000,
  },
});
```

`timeout` is the limit for a test, `expect.timeout` limits the wait time of auto-retrying assertions, and `actionTimeout` and `navigationTimeout` limit their respective operation types. Ensure individual operation configurations do not exceed the test's remaining budget. A single test can also set a dedicated timeout when there is a clear reason:

```ts
import { test, expect } from '@playwright/test';

test('generate large report', async ({ page }) => {
  test.setTimeout(90_000);

  await page.goto('/reports');
  await page.getByRole('button', { name: 'Generate report' }).click();
  await expect(page.getByText('Report ready')).toBeVisible();
});
```

Only increase individual timeouts for tests with justifiable characteristics, such as large report processing defined in requirements. If many tests repeatedly need higher timeouts, investigate slowness in fixtures, data, network, or test design rather than raising the default for the entire suite.

## 4. Setting Timeouts at the Suite or Project Level

A suite timeout limits a group of tests or a project running under a specific configuration. It prevents the pipeline from consuming unbounded time when many tests are slow, retries drag on, or workers get stuck. A suite may contain hundreds of tests; therefore, base the timeout on test count, parallelism, setup time, and report-saving overhead.

With Playwright Test, you can set `globalTimeout` to limit the runner's entire test run:

```ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  timeout: 45_000,
  workers: process.env.CI ? 2 : undefined,
  globalTimeout: 20 * 60 * 1000,
  reporter: [['list'], ['html', { open: 'never' }]],
});
```

`globalTimeout` limits the duration of the entire test run managed by Playwright. If you need a separate limit for a subset, organize corresponding projects or jobs and use the appropriate runner or CI timeout mechanism. Do not confuse a single test's timeout with the timeout of the entire test run.

When a suite times out, the report should help answer: which worker was busy, which test was running, which tests had finished, how much time retries consumed, and which artifacts were saved. If a suite frequently hits the limit, review test distribution, parallelism, browser startup time, shared data, and abnormally long-running tests.

## 5. Setting Timeouts at the CI/CD Job and Pipeline Level

The job timeout is the final safeguard enforced by the CI system or job orchestrator. It typically covers many steps beyond tests: checking out source code, restoring cache, installing dependencies, building, starting services, running tests, collecting artifacts, and cleaning up the environment.

GitHub Actions example:

```yaml
jobs:
  browser-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm

      - run: npm ci
      - run: npx playwright install --with-deps
      - run: npm run build
      - run: npx playwright test

      - name: Upload test artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: playwright-report
          path: playwright-report/
```

In this example, the job has a 30-minute limit. Installation and build steps also consume this budget. `if: always()` ensures the upload step is considered after previous steps finish, even when tests fail; however, if the runner forcibly terminates the job due to timeout, there is no guarantee the upload or cleanup step will get a chance to run. Therefore, the suite timeout should be shorter than the job timeout by enough margin to collect artifacts and execute teardown.

If a pipeline has multiple dependent jobs, a single job's time limit does not necessarily limit the entire workflow. Understand the CI platform's timeout policies, self-hosted runner limits, and deployment environment wait times. Explicitly document which job holds which deadline and which stages fall within that deadline.

## 6. Allocating Time Budgets from the Outside In

Instead of picking independent timeouts, start from the outermost deadline and allocate budgets down to each layer. This can be represented as follows:

```text
Job deadline
  ├── Checkout / install / build
  ├── Test run deadline
  │     ├── Test deadline
  │     │     ├── Setup / fixture
  │     │     ├── Operation deadline
  │     │     ├── Assertions
  │     │     └── Teardown
  │     └── Reporter / artifact preparation
  └── Upload artifacts / cleanup
```

A practical allocation approach:

1. Measure the duration of each stage in a representative CI environment, including under high load.
2. Determine the job deadline based on CI platform limits and team feedback-time needs.
3. Subtract checkout, dependency installation, build, and service startup time to determine the budget for the test run.
4. Subtract time reserved for the reporter, artifact upload, and cleanup to determine the suite limit.
5. Allocate time per test based on complexity, then set smaller timeouts for key operations.
6. Check nested limits so inner timeouts do not exceed the parent layer's remaining time.

For example, if a job has 30 minutes, installation and build typically take 5 minutes, and report upload and cleanup take 3 minutes, the suite should have a deadline below 22 minutes to leave a buffer. If the suite has 200 tests and two workers, you cannot simply divide 22 minutes by 200 to derive the test timeout; runtime depends on test distribution, fixtures, resources, and parallelism. Look at actual per-test and per-worker durations.

For systems that can propagate deadlines, pass the absolute expiration timestamp or remaining time down to inner layers. Each operation uses the smaller value between its own limit and the test's remaining budget. This prevents a request from starting when the test only has a few milliseconds left and continuing to run after the test has already timed out.

## 7. Choosing Timeout Values Based on Data

Timeouts that are too short produce false failures; timeouts that are too long delay detection of real bugs and tie up workers. Rely on metrics from a representative environment:

- Collect runtime distributions, not just averages. Percentiles like p50, p90, p95, and p99 reveal skew and distribution tails.
- Segment metrics by operation type, browser, OS, environment, data size, and load level.
- Measure setup, operation, assertion, teardown, and artifact-saving times separately.
- Account for variance during parallel CI runs, cold starts, cache misses, or slow downstream services.
- Set limits with a buffer appropriate to requirements and SLOs, and monitor timeout counts after changes.

Do not pick timeouts solely from a fast run on a personal laptop. CI runners may have less CPU or memory, run inside containers, execute multiple concurrent jobs, or reach services over a different network. Conversely, do not set an excessively long timeout to mask an operation that frequently takes too long.

If operation durations show a multimodal distribution, investigate the cause of each cluster. For instance, most navigations finish quickly, while one cluster is slow due to cache misses or service startup. A single large timeout can obscure this issue. Categorizing conditions and setting separate limits yields better diagnostics.

## 8. Cancelling Tasks When Timeouts Occur

A timeout is meaningful when the system stops waiting and the task actually gets a chance to stop. A common mistake is using `Promise.race()` with a timer and assuming the other promise was cancelled. `Promise.race()` only decides which promise settles first; it does not stop the underlying request, timer, database query, or background task.

For APIs that support `AbortSignal`, pass the cancellation signal to the operation. Example:

```ts
async function fetchWithTimeout(
  url: string,
  timeoutMs: number,
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => {
    controller.abort(new Error(`Request timed out after ${timeoutMs} ms`));
  }, timeoutMs);

  try {
    return await fetch(url, { signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}
```

When time expires, `fetch` receives the abort signal and rejects the promise. `finally` clears the timer in both success and failure paths. For libraries without cancellation support, check the library's own stop mechanism or enforce resource limits at an enclosing layer. Do not assume that the caller stopping its wait terminates server-side work.

Cancellation should also propagate across layers: when a test is cancelled, the running operation should receive the stop signal; afterward, the test can execute teardown within its remaining budget. If a task already sent a write command to the server, a client-side abort does not prove the server did not process it. Check state or use an idempotency key before deciding to resend.

## 9. Combining Timeouts with Controlled Retries

Retries help overcome transient failures such as flaky connections or briefly overloaded dependencies. However, retries are not a fix for a slow operation or a hanging test. Every retry consumes more time and can duplicate side effects if the first attempt was processed by the server even though the client never received the response.

A retry policy should clearly define:

- **Retryable conditions:** transient network errors, recoverable HTTP statuses, or well-defined resource errors.
- **Non-retryable conditions:** assertion failures, validation errors, programming errors, wrong selectors, or invalid input data.
- **Maximum attempts:** an explicit limit; never retry infinitely.
- **Wait interval:** increasing backoff and jitter so multiple workers do not resend simultaneously.
- **Total budget:** all attempts and wait intervals must fit within the test and job deadlines.
- **Safety:** the operation must be idempotent or have deduplication mechanisms before retrying.
- **Traceability:** record the original error, attempt count, wait intervals, and outcome of each attempt.

Example of backoff with jitter:

```ts
function retryDelayMs(attempt: number): number {
  const baseMs = 250;
  const maxMs = 4_000;
  const exponential = Math.min(maxMs, baseMs * 2 ** attempt);
  const jitter = Math.random() * exponential * 0.2;
  return exponential + jitter;
}
```

This is only a delay calculation function; it does not decide which errors to retry or when to stop. In reproducible tests, the jitter source must be controlled or logged. If the test's remaining time is less than the wait interval plus the minimum time needed to execute the operation, stop rather than starting an attempt guaranteed not to finish.

Do not blindly retry an entire test. If a test already created an order or updated a profile before timing out, re-running from the beginning can create duplicate records. Identify points with side effects and check actual state before retrying. For UI tests, retrying an assertion waiting for state may be appropriate; retrying an entire write workflow requires a reset mechanism or isolated data.

## 10. Distinguishing Timeouts, Slow Failures, and Flaky Tests

A timeout is a symptom that a time limit was exceeded; it is not yet the root cause. When encountering a timeout, classify it by evidence:

| Symptom | Investigation direction |
|---|---|
| An operation consistently exceeds the limit | Check selectors, wait conditions, requests, performance, and configured limits |
| Slow only in CI | Check CPU, RAM, workers, cold starts, caches, network, and service load |
| Sometimes succeeds, sometimes times out | Check race conditions, shared data, execution schedule, background tasks, and network variance |
| Test times out while individual operations do not | Check total setup time, many sequential steps, retries, and assertions |
| Suite times out while many tests are slightly slow | Check parallelism, test count, repeated fixtures, and worker distribution |
| Job times out before suite finishes | Check build/install, suite deadline, artifact upload, and runner limits |
| Timeout after side effects occurred | Check server-side state, sent requests, and idempotency before retrying |

If the same test alternates between green and red under similar conditions, it may be a flaky test. Record step-by-step timings, seed, worker, retries, and data state. Do not repeatedly raise timeouts without investigating why execution time fluctuates. A test that only stabilizes after increasing the limit from 10 to 90 seconds may be hiding a hanging request or waiting on the wrong condition.

## 11. Collecting Evidence on Timeout

A "timeout exceeded" message is insufficient for investigation. Each layer should provide appropriate evidence:

- Test name, operation name, or currently running step.
- Configured timeout, actual elapsed time, and remaining budget.
- Start/end timestamps, build, commit, browser, and worker.
- URL, locator, or endpoint being awaited; last observed state.
- Console logs, request/response logs, HTTP status codes, response latencies, and correlation IDs.
- Trace, screenshot, video, or stack trace at the time of failure.
- Retry count, retry reason, and time spent per attempt.
- Teardown status and which artifacts were saved successfully.

Log start and end events for critical stages. When deadlines exist, log both the deadline and remaining time to see whether an operation timed out because it was slow or because the parent layer ran out of budget. Synchronize timezones in logs to compare across runners and services; measure durations with a monotonic clock to avoid skew when system clocks are adjusted.

When saving traces, HAR files, logs, or screenshots, strip tokens, auth cookies, passwords, and personal data. Artifacts must be named and linked to the run ID, job, project, and test so the team can retrieve them. Never let logs leak secrets simply because a job failed.

## 12. Timeout Design and Operations Checklist

- [ ] Separate timeouts exist for operations, tests, suites/projects, and jobs.
- [ ] Nested timeouts fit within the parent layer's budget.
- [ ] Buffer time is reserved for teardown, reporter, artifact upload, and cleanup.
- [ ] Operation timeouts are chosen based on action type and empirical data.
- [ ] Condition-based waits are preferred over fixed sleeps.
- [ ] Cancellable tasks receive cancellation signals on timeout.
- [ ] Code does not assume `Promise.race()` automatically cancels remaining work.
- [ ] Retries have attempt limits, backoff, jitter, and a total budget.
- [ ] Only recoverable errors and safe or idempotent operations are retried.
- [ ] Timeout failures are classified, with required logs and artifacts saved.
- [ ] Timeout rate, duration, and retry count are tracked after each change.
- [ ] Timeouts are tuned based on data, not just to turn the pipeline green.

When timeouts are layered properly, teams can tell which operation is slow, which test consumes too much time, and which job lacks budget. Combining deadlines, task cancellation, bounded retries, and thorough evidence keeps test runs predictable in duration while preserving reproducibility and failure diagnosability.
