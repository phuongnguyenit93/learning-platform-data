# Bounded Condition Waits Instead of Fixed Sleeps

Many APIs do not finish their work within the initial request. A request might create a job, put a message on a queue, trigger a worker, or wait on another system. Data can also take time to synchronize between services or appear in a read model. In these situations, tests must wait until an observable condition meets requirements.

Using fixed sleeps such as `Thread.sleep(5000)` typically makes tests slow when the system responds quickly and still flaky when the system takes longer than expected. A more stable approach is conditional waiting with an explicit deadline, reasonable check intervals, policies for handling transient errors, and evidence when time runs out. This technique keeps API and asynchronous flow tests reproducible, diagnosable, and maintainable in CI/CD.

## 1. Why do fixed sleeps cause flaky tests?

Suppose a test sends an order creation request and then waits for a worker to move its state to `READY`.

```java
submitOrder();
Thread.sleep(5000);
assertEquals("READY", getOrderStatus());
```

This test makes two unguaranteed assumptions:

- The worker always finishes within the exact chosen duration.
- After that wait, read queries already reflect the updated state.

If the worker finishes in 300 ms, the test wastes nearly 4.7 seconds. If the worker takes 5.2 seconds under CI load, the test fails even though the system works properly. If the read model updates more slowly than the worker, the test can still read stale state.

Fixed sleeps also inflate total suite duration. With hundreds of tests, an extra few seconds per test extends the pipeline substantially. Increasing sleeps to "stabilize" tests only hides unmeasured latency and pushes failures downstream.

A sleep can still appear inside a polling loop as the pause between checks. The key difference is that the test exits immediately when the condition is met and stops when the deadline expires; it never assumes a single sleep duration equates to job completion.

## 2. Components of a bounded condition wait

A solid waiting mechanism should clearly define these components:

| Component | Meaning | Example |
|---|---|---|
| Success condition | Observable state proving the goal was reached. | Job has `status = SUCCEEDED` and outputs are persisted. |
| Overall deadline | Final point in time the test is willing to wait. | Complete within 15 seconds from when waiting starts. |
| Poll interval | Delay between checks. | Recheck after 100–300 ms. |
| Per-request timeout | Time limit for a single API call or data read. | A single GET takes at most 2 seconds or remaining time. |
| Retryable errors | Transient errors policy allows continuing to wait through. | `503`, `429` honoring `Retry-After`, transient connection errors. |
| Terminal errors | Situations that cannot succeed by continuing to poll. | Job in `FAILED` state, bad request `400`, permission denied. |
| Final evidence | Details explaining why time expired. | Job ID, poll count, last state, response code, and correlation ID. |

The overall deadline must encompass the execution time of the checks themselves. If each GET can hang indefinitely, the polling loop is not truly bounded even if the clock is checked between calls. Therefore, per-request timeout must be less than or equal to the remaining time in the deadline.

### 2.1. Wait for an observable condition

The condition should tie to the business result being verified, not merely that a request was sent or a worker started.

Examples:

- Good: "Order has status `READY` and `readyAt` is populated."
- Insufficient: "HTTP request returned `202 Accepted`."
- Good: "Read API returns the exact data version created by the command."
- Insufficient: "Queue received the message."
- Good: "Consumer processed the event and created the result record linked to event ID."
- Insufficient: "Consumer thread is running."

`202 Accepted` usually means only that the request was accepted for processing. It does not assert that the work has finished.

### 2.2. Use a monotonic clock for deadlines

When measuring wait duration within a process, prefer a monotonic clock such as `System.nanoTime()` in Java or `time.monotonic()` in Python. This clock measures elapsed time and is unaffected when the system clock is adjusted or timezone-shifted.

Do not compute deadlines by comparing calendar timestamps such as `LocalDateTime.now()` or `Date.now()` when the goal is simply bounding in-process runtime. Calendar timestamps belong in logs; monotonic clocks belong in elapsed-time calculations.

## 3. State model of an asynchronous API

An asynchronous API should give clients a way to track work. A common pattern returns `202 Accepted` alongside a job ID or status URL.

```text
Client                  API                    Worker / Queue
  |                       |                           |
  | POST /exports         |                           |
  |---------------------->|                           |
  |                       | Create job, enqueue msg   |
  | 202 + jobId           |-------------------------->|
  |<----------------------|                           |
  |                                                   |
  | GET /jobs/{jobId}     |                           |
  |---------------------->|                           |
  | 200 PROCESSING        |                           |
  |<----------------------|                           |
  |                                                   | processing
  | GET /jobs/{jobId}     |                           |
  |---------------------->|                           |
  | 200 SUCCEEDED         |<--------------------------|
  |<----------------------|                           |
  |                                                   |
```

Actual states depend on the API contract, yet can generally be grouped:

| Group | Example States | Test Handling |
|---|---|---|
| Pending | `QUEUED`, `PENDING`, `ACCEPTED` | Keep waiting within the deadline. |
| In progress | `RUNNING`, `PROCESSING` | Keep waiting; optionally record progress. |
| Succeeded | `SUCCEEDED`, `COMPLETED`, `READY` | Stop waiting and verify final outcomes. |
| Failed | `FAILED`, `REJECTED`, `CANCELLED` | Stop immediately and report business failure. |
| Unknown | Non-existent ID, out-of-contract state | Stop or classify per contract; do not wait blindly. |

Do not treat every state other than `SUCCEEDED` as pending. If a job is already `FAILED`, polling until timeout only obscures the real root cause.

## 4. Designing a polling loop with a deadline

A basic polling loop has these steps:

1. Compute the deadline from start time and total timeout.
2. Call the endpoint or read the data source to retrieve latest state.
3. If the success condition holds, return the result.
4. If the state is a terminal failure, fail immediately.
5. If an error is retryable or state is still processing, compute remaining time.
6. Sleep no longer than the poll interval or remaining deadline.
7. Repeat until the condition holds or time expires.

Pseudo-code:

```text
deadline = monotonic_now() + timeout
last_observation = none
attempts = 0

while monotonic_now() < deadline:
    remaining = deadline - monotonic_now()
    attempts += 1

    observation = read_condition(timeout <= remaining)
    last_observation = observation

    if observation indicates success:
        return observation

    if observation indicates terminal failure:
        fail immediately with observation

    remaining = deadline - monotonic_now()
    if remaining <= 0:
        break

    wait(min(next_poll_interval, remaining))

fail with timeout, attempts and last_observation
```

Crucially, the deadline must never reset after each poll. If each retry grants a fresh 10-second timeout, total elapsed time can grow unbounded.

### 4.1. Bound each individual request

Suppose 700 ms remain before the deadline, yet the HTTP client is configured with a 5-second timeout. A single poll can overrun the overall limit. Before calling the API, compute remaining time and cap the request timeout to at most that remainder.

If a request timeout happens before the deadline, retry only when test policy classifies that error as transient. If the timeout itself is the behavior under test—for example, verifying how a client handles an unresponsive provider—the test must conclude per that assertion instead of auto-retrying.

### 4.2. Distinguish transient errors from terminal errors

Do not catch every exception and keep polling. Doing so can turn programming bugs, auth failures, or wrong endpoints into confusing timeouts.

A sample policy:

| Error / Response | Typically Appropriate Handling |
|---|---|
| `200` with `QUEUED`/`PROCESSING` | Continue waiting. |
| `200` with `SUCCEEDED` | Success; verify final outcomes. |
| `200` with `FAILED` | Stop immediately and report job failure. |
| `404` for a newly created job ID | Possibly eventual consistency if contract allows; otherwise stop and report error. |
| `401`/`403` | Stop immediately; authentication or permission misconfiguration. |
| `400`/`422` | Stop immediately; request is invalid or rejected. |
| `429` | Honor `Retry-After` if present and still within deadline. |
| `502`/`503`/`504` | Retry only if test policy treats these as transient errors. |
| DNS/TCP errors | Classify by goal; do not ignore all connection errors by default. |

This policy must follow the API contract and test goal. For example, a test verifying `503` handling may want to fail/assert immediately, whereas a test monitoring a job may permit the status endpoint to briefly return `503`.

## 5. Java examples with Awaitility

Awaitility is a Java library for expressing conditional waits with timeouts and polling intervals. The following example waits for an order to transition to `READY`:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

import org.junit.jupiter.api.Test;

class OrderAsyncTest {
    @Test
    void waitsUntilOrderIsReady() {
        String orderId = submitOrder();

        await()
            .pollDelay(Duration.ZERO)
            .pollInterval(Duration.ofMillis(200))
            .atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> {
                OrderStatus status = getOrderStatus(orderId);
                assertEquals("READY", status.value());
            });
    }
}
```

`untilAsserted` repeats the assertion until it succeeds or times out. This concise form works well when every non-passing state should continue waiting. If a `FAILED` state needs to stop immediately, read the status and classify explicitly rather than letting assertions wait out the timeout.

Example checking conditions and stopping when a job fails:

```java
await()
    .pollDelay(Duration.ZERO)
    .pollInterval(Duration.ofMillis(200))
    .atMost(Duration.ofSeconds(15))
    .until(() -> {
        JobStatus status = getJobStatus(jobId);

        if (status.isFailed()) {
            throw new AssertionError(
                "Job failed: " + status.failureReason()
            );
        }

        return status.isSucceeded();
    });
```

The snippet assumes `jobId` was created in an earlier submission step.

In real projects, confirm how Awaitility handles exceptions inside conditions under your active configuration; do not enable broad exception-ignoring modes that swallow terminal errors. When retrying specific exceptions is needed, configure ignore rules for those exact exception types only.

Maven/Gradle test dependencies must pin an approved Awaitility version. Avoid dynamic versions in CI.

## 6. Java example using a monotonic deadline

When exact control over retry policies and diagnostics is needed, write a small helper. The example below illustrates polling a status endpoint with Java's HTTP Client:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

static HttpResponse<String> waitForCompleted(
        HttpClient client,
        URI statusUri,
        Duration totalTimeout) throws IOException, InterruptedException {

    long deadline = System.nanoTime() + totalTimeout.toNanos();
    long pollMillis = 200;
    String lastObservation = "no response";
    int attempts = 0;

    while (true) {
        long remainingNanos = deadline - System.nanoTime();
        if (remainingNanos <= 0) {
            throw new AssertionError(
                "Timed out waiting for job; attempts=" + attempts
                    + ", last=" + lastObservation
            );
        }

        long requestLimit = Duration.ofSeconds(2).toNanos();
        Duration requestTimeout = Duration.ofNanos(
            Math.min(remainingNanos, requestLimit)
        );

        HttpRequest request = HttpRequest.newBuilder(statusUri)
            .timeout(requestTimeout)
            .GET()
            .build();

        attempts++;
        HttpResponse<String> response;
        try {
            response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
            );
        } catch (HttpTimeoutException timeout) {
            lastObservation = "status request timed out";
            if (System.nanoTime() >= deadline) {
                throw new AssertionError(
                    "Deadline expired while reading job status", timeout
                );
            }
            continue; // Only appropriate if status read timeouts are treated as transient.
        }

        lastObservation = "HTTP " + response.statusCode();

        if (response.statusCode() != 200) {
            throw new AssertionError(
                "Unexpected status response: " + lastObservation
            );
        }

        String state = parseJobState(response.body());
        lastObservation += ", state=" + state;
        if ("SUCCEEDED".equals(state)) {
            return response;
        }
        if ("FAILED".equals(state) || "CANCELLED".equals(state)) {
            throw new AssertionError(
                "Job reached terminal state " + state + ": " + lastObservation
            );
        }

        remainingNanos = deadline - System.nanoTime();
        if (remainingNanos <= 0) {
            break;
        }

        long sleepNanos = Math.min(
            TimeUnit.MILLISECONDS.toNanos(pollMillis),
            remainingNanos
        );
        TimeUnit.NANOSECONDS.sleep(sleepNanos);
    }

    throw new AssertionError(
        "Timed out waiting for job; attempts=" + attempts
            + ", last=" + lastObservation
    );
}
```

`parseJobState` represents the project's JSON parser. The snippet intentionally retries timeouts only when reading the status endpoint; in real systems, decide explicitly whether such read timeouts should be retried or treated as test failures. Redact bodies before embedding them in messages if responses hold sensitive data. This example illustrates deadline bounding; shared helpers should add policies for `429`, `5xx`, `Retry-After`, interruption, and cancellation per the service contract.

When a thread is interrupted, do not swallow `InterruptedException`. Propagate the interruption or restore the interrupt flag per framework conventions so the test runner can abort work cleanly.

## 7. JavaScript/TypeScript example with Playwright

Playwright provides `expect.poll` to wait for an expression to reach an expected value within a timeout. This example uses the `request` fixture of type `APIRequestContext`; `submitExport` is a project helper taking that context and returning a job ID:

```typescript
import { test, expect } from '@playwright/test';

test('waits for an export job', async ({ request }) => {
  const jobId = await submitExport(request);

  await expect.poll(
    async () => {
      const response = await request.get(`/api/jobs/${jobId}`, {
        timeout: 1_000,
      });
      if (!response.ok()) {
        return `HTTP_${response.status()}`;
      }
      const body = await response.json();
      return body.status;
    },
    {
      message: `Job ${jobId} should complete`,
      timeout: 15_000,
      intervals: [100, 200, 500, 1_000],
    }
  ).toBe('SUCCEEDED');
});
```

This works well when any returned value other than `SUCCEEDED` should continue polling. If the API has a terminal `FAILED` state that must stop immediately, use an explicit wait helper capable of classifying terminal states rather than letting assertions wait until timeout. `request.get` has its own timeout to bound a single call. Under strict deadlines, helpers should compute remaining time before each request because a final poll could start just before overall time runs out.

Do not set one large timeout for the whole test without setting per-call timeouts on API calls. If the first request hangs longer than remaining wait time, the test cannot exit on time at the deadline.

## 8. Eventual consistency and data read conditions

A command may write to the primary database while read APIs read from a replica, cache, search index, or asynchronously updated read model. Consequently, command success does not mean every read endpoint immediately sees the change.

### 8.1. Identify the right observation source

Before writing wait conditions, determine which source holds authority for confirming state:

- If testing a command API, verify the command response and returned resource ID.
- If testing a read model, poll the exact read endpoint users access.
- If testing event processing, verify consumer-created results or event acknowledgements.
- If testing database constraints, read from the database/schema owned by the test.

Do not poll a cache with no freshness guarantees and conclude the system is buggy if the cache hasn't been invalidated per contract. Also do not query the database directly in place of the API when the test goal is client-visible behavior.

### 8.2. Correlation IDs and versions

Whenever possible, attach request IDs, job IDs, event IDs, or versions to the condition. This prevents reading stale data or results from another test run.

For instance, instead of waiting only for `status = READY`, wait concurrently for:

- `jobId` matches the newly created job.
- `sourceRequestId` matches the test's request ID.
- `status = READY`.
- `resultVersion` is greater than or equal to the command's version.

Correlation IDs also help tie logs across the API gateway, worker, queue, and database when tests time out.

### 8.3. Distinguish eventual consistency from data errors

If stale state briefly appears, that can match the consistency model. However, if data is corrupted, relationships are missing, or states transition to terminal failure, polling cannot fix those bugs.

Tests must establish acceptable windows based on SLOs or system contracts. Do not pick arbitrary timeouts just to keep pipelines green. When timeouts trigger frequently, investigate latency and review operational targets.

## 9. Choosing poll intervals and backoff

Poll intervals affect detection latency and system load.

- Too-short intervals increase request volume, logs, and database/API load.
- Too-long intervals delay test feedback even after conditions are met.
- Fixed intervals are predictable and often sufficient for fast internal jobs.
- Exponential backoff reduces load when jobs run long or services apply rate limits.

An escalating polling schedule could be 100 ms, 200 ms, 400 ms, 800 ms, capped at 1 second. Cap intervals and never exceed the overall deadline.

### 9.1. Exponential backoff

A common formula:

\[
  delay_n = \min(base \times 2^n, maxDelay)
\]

For example, `base = 100 ms`, `maxDelay = 1 s`. Each wait grows progressively without exceeding the cap.

In tests, backoff does not always need jitter. Jitter helps when many real clients retry together to prevent synchronized load spikes. In test suites, deterministic schedules aid reproducibility; add jitter only when testing concurrency behaviors and logging the wait schedule.

### 9.2. Honor Retry-After

If an API returns `429 Too Many Requests` or `503 Service Unavailable` with a `Retry-After` header, clients should obey it per contract. The value may represent seconds or an HTTP date.

If the `Retry-After` duration exceeds remaining deadline, the test should stop and report timeout/blocked per policy; never shorten it arbitrarily and keep sending requests against the server's instruction.

### 9.3. Polling is not command retrying

Polling a status endpoint is a read operation. Retrying a command that creates data or triggers side effects is a different behavior with higher risk.

If `POST /orders` times out on the client, it is unknown whether the server created the order. Resending POST risks creating duplicate orders. Only retry commands when the API supports idempotency keys or verified deduplication. After issuing a command, use the returned ID to poll status instead of resending the command.

## 10. Timeout budgets and tiered wait limits

A test can have multiple layered deadlines:

- HTTP connection timeout.
- Per-request response timeout.
- Job completion wait deadline.
- Test method timeout.
- Test suite or CI job timeout.

Limits must be compatible. For example, if a test method times out at 20 seconds, do not configure a 30-second bounded wait inside it. Leave room for final assertions, saving evidence, and cleanup.

| Layer | Illustrative Example | Principle |
|---|---:|---|
| Single HTTP request | 1–2 seconds | Prevent one poll from consuming the entire budget. |
| Job wait | 10–15 seconds | Grounded in job processing characteristics/SLO. |
| Test method | 20–25 seconds | Larger than bounded waits, leaving time for cleanup. |
| CI job | Several minutes or per pipeline | Covers setup, full suite, and report collection. |

Numbers are examples only, not universal defaults. Timeouts must reflect normal processing times, CI variance, and defect-detection goals.

## 11. Waiting for events, messages, and webhooks

Not all asynchronous flows provide a status endpoint. Services may emit broker events, deliver webhooks, or publish messages for consumers.

### 11.1. Awaiting messages by correlation ID

Tests can subscribe to a test topic/queue, issue a command, and wait for a message carrying the matching correlation ID. Finish only after receiving the exact message and verifying payload/schema.

Do not wait for "queue has at least one message" if the queue is shared; that message could belong to another test. Use dedicated topics, consumer groups, correlation IDs, or routing keys per test run.

### 11.2. Awaiting webhooks

When testing providers that send webhooks to the application, spin up a test-dedicated receiver endpoint and use a latch/queue to await callbacks within the deadline. Record event ID, signature validation result, and timestamp. Never use `sleep` before inspecting the webhook inbox.

If webhooks can be sent repeatedly, tests must check idempotency: the same event ID must not trigger duplicate side effects. If a callback arrives before the test begins waiting, the receiver must store events so conditions can observe them rather than relying on signals caught only after latch creation.

### 11.3. Awaiting consumer processing

If the goal is the final database outcome, poll an authorized read API or permitted query by event ID. If the goal is consumer acks, use appropriate ack/offset observation mechanisms. Never confuse a published message with a processed message.

### 11.4. Using event notifications when appropriate

Event notifications or callbacks can cut poll counts and speed detection. Still, tests need deadlines to avoid hanging forever if an event is dropped. A solid pattern is receiving an event wakeup and then querying authoritative state to confirm the condition, avoiding treating the wakeup signal itself as final proof.

## 12. Designing shared wait helpers

When multiple tests await similar conditions, build a helper with a clear API rather than copying loops with inconsistent timeout handling.

A helper should accept:

- Condition name or description of the resource awaited.
- Overall deadline/timeout.
- State-reading function.
- Success predicate.
- Terminal-failure predicate or exception.
- Policy for retryable exceptions/statuses.
- Poll schedule or interval.
- Diagnostics collection callback.

Helpers should return the final observation on success. On timeout, exceptions must include elapsed wait time, poll count, and last observation. Avoid throwing generic `Condition not met` errors lacking context.

### 12.1. Do not mask assertions and programming bugs

If a predicate throws `NullPointerException`, `ClassCastException`, or a parsing error from test code, do not assume it represents unready state and retry until timeout. Retry only explicitly defined transient exceptions.

If a response body fails to parse, that may be an API defect or contract mismatch; retry only if temporarily incomplete responses are explicitly allowed by contract. Never catch generic `Exception` and return `false`.

### 12.2. Cancellation and interrupts

When the test runner cancels a test or a CI job aborts, wait helpers must exit quickly and release resources. In Java, preserve interrupt status or propagate `InterruptedException` per convention. In JavaScript, use `AbortSignal` where HTTP clients support it. Stop polling once a test is canceled.

### 12.3. Do not share state across wait helpers

Each wait should have its own deadline, attempt counter, and last observation. Using a singleton helper with shared mutable fields allows parallel tests to overwrite state and report wrong results.

## 13. Diagnosing timeouts

A timeout is an informative outcome, not merely "a slow test." When a deadline expires, collect enough data to tell whether work never finished, the endpoint was unreadable, or the condition was misdefined.

Useful details include:

- Test run ID, test case ID, and worker ID.
- Job ID, request ID, event ID, or correlation ID.
- Wait start timestamp and elapsed duration.
- Poll count and interval schedule used.
- HTTP statuses, redacted response bodies, and per-request latencies.
- Last observed state and its timestamp.
- Related API, worker, queue, or consumer logs.
- `Retry-After`, network errors, and transient error counts.
- Whether cleanup ran or resources were retained for investigation.

Never log tokens, cookies, credentials, or unnecessary personal data. If bodies hold sensitive details, record only status fields, error codes, and needed IDs.

### 13.1. Classifying timeouts

| Last Observation | Investigation Direction |
|---|---|
| Job still `QUEUED` | Worker hasn't picked it up, queue backlog, or wrong routing. |
| Job still `RUNNING` | Slow execution, deadlock, external dependency, or hung worker. |
| Job `SUCCEEDED` yet read API stale | Eventual consistency, cache invalidation, or reading stale replica. |
| Status API repeatedly `503` | Service health, internal rate limiting, or dependency outage. |
| Missing job ID after command | Command wasn't accepted or response lost; check idempotency and request traces. |
| Event missing though job finished | Wrong consumer/subscription or test waiting for wrong event type. |
| Condition met after deadline | Under-provisioned timeout budget or system latency exceeding SLO. |

### 13.2. Preserve final observations

Do not save only the first or last response. For hard-to-reproduce defects, store a bounded set of observations: the first, each state transition, and the last. Cap log sizes to avoid bloating CI artifacts.

## 14. Anti-patterns to avoid

| Anti-pattern | Why It's Unsound | Alternative |
|---|---|---|
| `sleep(10s)` then assert | Wastes time and can still fall short. | Poll condition with a deadline. |
| Increasing sleep when tests fail | Masks root causes and slows the suite. | Measure latency, state, and define the right condition. |
| Infinite polling | Can hang workers/CI. | Overall deadline and request timeouts. |
| Resetting deadline on each retry | Total duration becomes unbounded. | One monotonic deadline for the entire wait loop. |
| Retrying every exception | Swallows programming, auth, or contract bugs. | Allowlist transient errors. |
| Treating every non-success state as pending | Ignores terminal failures. | Model the state machine explicitly. |
| Resending POST on unknown outcome | Risks creating duplicate data. | Idempotency keys and polling by resource ID. |
| Polling too aggressively | Adds load and triggers rate limits. | Pick appropriate intervals/backoff. |
| Checking only if queue has any message | Risks reading another test's message. | Correlation IDs or dedicated queues. |
| Timeout larger than test/CI timeout | Runner kills the test before wait helper finishes. | Tier timeouts and leave room for cleanup. |
| Logging only "condition false" | Hard to investigate. | Log attempts, elapsed time, last state, and correlation ID. |

## 15. Example test design for asynchronous exports

Suppose an export generation API returns `202 Accepted` and `jobId`. The test must confirm the file is created, metadata is complete, and the file can be downloaded.

**Step 1: Send the command once**

```http
POST /v1/exports
Idempotency-Key: run-1842-export-01
Content-Type: application/json

{"format":"CSV","filter":{"status":"PAID"}}
```

Verify the `202` response, store `jobId` and request ID. Do not resend POST just because the job isn't done yet.

**Step 2: Wait for terminal state within deadline**

Poll `GET /v1/exports/{jobId}` with a 30-second total timeout and 2-second request timeout. Continue waiting on `QUEUED`/`RUNNING`; stop immediately on `FAILED`; proceed to verification on `SUCCEEDED`.

**Step 3: Verify final outcomes**

- `jobId` matches the initial command.
- `status = SUCCEEDED`.
- `fileId` is non-empty.
- `completedAt` has a value.
- Metadata reflects the requested filter and format.
- Download endpoint returns the file with the right content type and readable contents.

**Step 4: On timeout**

Save job ID, last state, poll count, request latencies, correlation ID, and worker logs. If the job is still running, retain temporary files or job records per investigation retention policy and clean up afterward.

**Step 5: Cleanup**

Delete the run-owned export file and job after necessary evidence is saved. Clean up by `jobId`/run ID; do not delete exports belonging to other tests.

## 16. Checklist for reviewing bounded waits

### Conditions and deadlines

- [ ] Success condition is observable and tied to the test's resource.
- [ ] State machine distinguishes pending, success, and terminal failure.
- [ ] Overall deadline uses a monotonic clock.
- [ ] Deadline does not reset after each poll.
- [ ] Per-request timeout does not exceed remaining time.
- [ ] Wait timeout is shorter than test method and CI job timeouts.

### Polling and retries

- [ ] Poll interval fits service latency and load.
- [ ] Caps/backoff exist for long-running work or rate-limited services.
- [ ] Only explicitly transient errors are retried.
- [ ] `Retry-After` is honored when required by contract.
- [ ] Side-effecting commands are not retried without idempotency.
- [ ] Interrupts/cancellations are not swallowed.

### Evidence and isolation

- [ ] Job/request/event/correlation IDs are captured.
- [ ] Timeout reports log elapsed time, attempts, and last observation.
- [ ] Logs/responses redact sensitive data.
- [ ] Queues/events are filtered by correlation ID or dedicated namespaces.
- [ ] Cleanup is scoped to the run and preserves necessary evidence.
- [ ] Tests cover terminal failure, timeout, and success states.

## 17. Maintaining bounded waits in CI/CD

Keep timeouts and polling policies in shared helpers or versioned test configuration rather than letting each test pick arbitrary sleeps. Track distributions of job completion times, poll counts, timeouts, and transient error counts. These metrics distinguish under-provisioned test timeouts from degrading services.

Whenever workers, queues, retry policies, or read models change, revisit observation conditions and timeout budgets. If completion times climb steadily, treat it as an operational signal to investigate rather than raising timeouts endlessly. If a test times out yet the job finishes afterward, save the job ID and trace to locate the bottleneck.

Bounded condition waits allow tests to finish as soon as the system reaches the expected state while guaranteeing they never wait forever. With clearly defined deadlines, retry policies, terminal states, and diagnostics, API and async testing becomes faster, less flaky, and fully traceable in CI/CD.