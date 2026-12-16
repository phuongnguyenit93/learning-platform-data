# Waiting for Bounded Conditions Instead of Assuming Sleep Times

Asynchronous testing often requires waiting for something to happen after a test submits a request: a job gets processed, a message gets consumed, data appears in a database, the UI updates, or status transitions to completed. An easy-to-write yet unreliable approach is to sleep for a fixed duration and then assert. If the system runs slower than the sleep duration, the test fails even though the feature would succeed shortly after. If the system runs faster, the test wastes waiting time.

Instead of guessing how long the system needs, **wait for a time-bounded condition**. The test polls or listens to synchronization signals to observe the condition, stops as soon as the condition holds, and fails clearly when the deadline expires. This avoids unnecessary waiting while imposing a bound so tests never hang forever.

Bounded waiting does not mean looping forever until a test turns green. The condition must be predefined, the deadline reasonable, checks observable, and timeout failures must supply sufficient evidence for investigation. This lesson presents how to replace arbitrary sleeps with deadline-driven polling, events, or synchronization primitives, how to manage clocks and cancellation, and how to build stable tests for eventually consistent systems.

## Learning Objectives

After this lesson, learners will be able to:

- Explain why fixed sleeps commonly produce slow and flaky tests.
- Write condition waits with deadlines instead of guessing wait durations.
- Distinguish an individual operation's timeout from the overall test deadline.
- Use a monotonic clock to measure durations and calculate remaining time.
- Select appropriate polling intervals and avoid busy-waiting.
- Prefer events, callbacks, futures, latches, or condition variables when reliable signals exist.
- Handle timeouts, cancellations, retries, and transient errors per contract.
- Design assertions for eventually consistent states and background tasks.
- Record final state, attempt counts, and timeout causes.
- Avoid race conditions, checking wrong conditions, and overly broad timeouts.

## 1. Why Are Fixed Sleeps Unreliable?

Sleep pauses the test thread for a duration. It does not prove the required condition has occurred.

Example:

~~~javascript
await submitAssignment();
await sleep(2000);
expect(await getAssignmentStatus()).toBe("PROCESSED");
~~~

The test assumes processing always finishes within two seconds. This assumption fails when:

- CI is under heavy load or the test runner is slow.
- A worker waits behind messages in a queue.
- The database needs time to sync or update indexes.
- An external service responds slowly.
- Another test shares resources.
- A cold first run needs to initialize caches or connections.

If processing finishes in 2.1 seconds, the test fails. If processing finishes in 100 milliseconds, the test still wastes 1.9 seconds.

### 1.1. Sleep Does Not Synchronize Two Components

A sleep interval only delays the test. It establishes no happens-before relationship between the test and the worker. The test does not know whether the worker received the request, started processing, or got stuck.

Elapsed time also does not guarantee state changed. If a message was dead-lettered or a worker crashed, sleeping longer merely makes the test slower.

### 1.2. Two Failure Modes of Sleep

| Sleep Setting | Consequence |
|---|---|
| Too short | Test fails intermittently when the environment is slow |
| Too long | Slow tests, bloated suites, and delayed failure feedback |
| Chained sleeps | Large total runtime and unclear which step was slow |
| Sleep then check once | Misses conditions satisfied right after the check or intermediate states |
| Fixed sleep in a loop | Can wait too long or generate unnecessary query load |

Sleep still has a place when time itself is under test, such as verifying a rate limit or debounce window. Even then, prefer controlling the clock or using proper synchronization mechanisms over arbitrarily pausing the test.

## 2. Waiting for a Bounded Condition

A condition wait repeatedly observes a predicate until:

1. The predicate returns true: condition met, test proceeds.
2. Deadline expires: test fails with a timeout.
3. Predicate raises an unrecoverable error: test fails immediately.
4. Test is cancelled: wait stops and releases resources per contract.

General model:

~~~text
deadline = monotonicNow() + timeout

repeat:
    state = observe()
    if condition(state):
        return state

    remaining = deadline - monotonicNow()
    if remaining <= 0:
        fail with timeout and last observed state

    wait for min(pollInterval, remaining)
~~~

The key difference is calculating `deadline` once. Each iteration uses only the remaining budget. Resetting the full timeout on every check can allow total wait time to far exceed the intended limit.

### 2.1. The Predicate Must Express the Required Condition

A predicate is an expression defining when the test may proceed. It must:

- Inspect the exact state specified by requirements.
- Return an unambiguous result.
- Be safe to observe repeatedly.
- Produce no unintended side effects.
- Not depend on an unstable transient value.

For instance, if the goal is waiting for submission processing to complete, the predicate should verify business status is `Processed` and results are persisted, not merely that an HTTP call returned or a loading spinner vanished.

### 2.2. Success Conditions vs. Failure Conditions

Some states are transient, while others are terminal:

| Observed State | Common Handling |
|---|---|
| `QUEUED` | Keep waiting |
| `RUNNING` | Keep waiting |
| `PROCESSED` | Succeed if result data is ready |
| `FAILED` | Fail immediately if contract defines this as terminal |
| `CANCELLED` | Fail or verify cancellation per test objective |
| Not found | May be transient right after creation, or terminal error per contract |

Do not wait until timeout expires when the system has already reported a terminal failure state. The predicate or wait loop must distinguish "not done yet" from "cannot succeed."

### 2.3. Bounded Waits Must Have Deterministic Outcomes

A well-written wait helper returns the reached state or throws a contextual timeout error. It must never silently return null, default to success, or keep running past the deadline.

On timeout, the message should report:

- Which condition was not met.
- Configured deadline or timeout.
- Last observed value.
- Number of checks performed.
- Task, request, or correlation ID.
- Most recent observed error, if any.

## 3. Deadlines and the Monotonic Clock

Measuring durations requires a monotonic clock. This clock advances steadily with runtime and is unaffected by system clock synchronization or timezone changes.

Wall clocks can jump forward or backward when the OS syncs time, an administrator changes the clock, or timezone settings change. Therefore, never compute timeouts by subtracting two wall-clock timestamps when the platform provides a monotonic clock.

### 3.1. Compute Deadline Once

~~~javascript
const deadline = performance.now() + timeoutMs;

while (true) {
  const state = await observeState();
  if (isReady(state)) return state;

  const remaining = deadline - performance.now();
  if (remaining <= 0) {
    throw new Error("Timed out waiting for ready state");
  }

  await delay(Math.min(pollIntervalMs, remaining));
}
~~~

Here, `performance.now()` serves as the monotonic time source in supported environments. Avoid `Date.now()` for measuring durations if the system clock can be adjusted.

### 3.2. Single-Operation Timeout vs. Overall Deadline

A test may contain multiple asynchronous steps. If every step gets its own separate timeout without an overall deadline, total test runtime can far exceed expectations.

Example:

- Wait for job acceptance: up to 5 seconds.
- Wait for job completion: up to 20 seconds.
- Wait for readable data: up to 5 seconds.

If each step starts a fresh full timeout, total wait can reach 30 seconds plus overhead. If the test has a 25-second overall deadline, each step should receive remaining time from that shared deadline.

### 3.3. Pass Deadlines Instead of Resetting Timeouts

When an operation invokes multiple helpers, pass an absolute deadline or remaining budget:

~~~text
testDeadline = monotonicNow() + 25 seconds

waitUntilAccepted(deadline = testDeadline)
waitUntilProcessed(deadline = testDeadline)
waitUntilReadable(deadline = testDeadline)
~~~

Each helper computes its own remaining time. This ensures the whole workflow obeys one shared bound.

### 3.4. Timeouts Are Not Exact Real-Time Guarantees

A 5-second timeout is generally a target upper bound, not a guarantee that a function returns at millisecond 5000. Schedulers, GC pauses, machine load, and callback execution time can cause slightly later returns.

Tests should use realistic thresholds while maintaining an overall test-runner timeout to prevent infinite hangs. Do not set timeouts so tight that tests become sensitive to normal environment jitter; nor so huge that they mask slow processing.

## 4. Choosing a Polling Interval

Polling checks a predicate periodically. The delay between checks is the polling interval.

### 4.1. Interval Too Short

- Generates excessive status read requests.
- Increases database, API, or service load.
- Wastes CPU and can slow down the system under test.
- Contends with the task being tested.

### 4.2. Interval Too Long

- Detects condition satisfaction late.
- Wastes test time even after state is ready.
- Can overshoot the deadline even though the condition became true right before.

### 4.3. Choose Intervals Based on Observation Cost

If the predicate reads an in-memory variable, it can check frequently. If the predicate calls an API or queries a database, use a larger interval to avoid load spikes.

No single interval suits all tests. Consider:

- Normal system latency.
- Cost of the observe call.
- Required detection granularity.
- CI load and parallel execution.
- Business deadline or SLO.

### 4.4. Backoff When Needed

For external dependencies or rate-limited APIs, gradually increase polling spacing:

~~~text
interval = initialInterval

while before deadline:
    observe condition
    if ready: return
    wait min(interval, remaining)
    interval = min(interval * multiplier, maxInterval)
~~~

Backoff reduces load during longer waits. In tests, keep an explicit upper cap and deadline. Jitter helps when multiple clients poll simultaneously to prevent load synchronization; for single isolated tests with deterministic data, you may omit jitter to keep timing reproducible.

### 4.5. Polling Must Have Time or Attempt Bounds

The deadline is the primary bound. You can add `maxAttempts` as a safeguard if clocks or helpers are misconfigured. If both are used, clarify which terminates first.

Never write unbounded polling loops. Never busy-wait tightly without yielding or a small sleep, as it can peg CPU and starve the very task trying to finish.

## 5. Prefer Synchronization Signals When Available

Polling is a practical choice when state can only be observed via APIs or databases. If a component offers a reliable completion signal, use that signal instead of repeated queries.

Common mechanisms:

- Completed `Promise` or `Future`.
- Callback or event.
- Latch, semaphore, or barrier.
- Condition variable.
- Message acknowledgement.
- WebSocket or server-sent events.
- Test hook emitted on state transitions.

### 5.1. Await Futures or Promises

If an API returns a `Promise` representing task completion, await that `Promise` with a timeout. No need to sleep and poll status if the `Promise` is the completion contract.

~~~javascript
const result = await withTimeout(
  processAssignment(input),
  10_000
);
expect(result.status).toBe("PROCESSED");
~~~

`withTimeout` here is a hypothetical helper. Ensure the timeout does not leave unmanaged background work behind. `Promise.race` with a timer only stops the caller from waiting; it does not cancel the underlying task.

### 5.2. Latches or Barriers

In multithreaded tests, a latch can signal that one or more tasks have reached a synchronization point. A barrier lets multiple tasks wait for each other before proceeding.

Example:

1. Start two workers.
2. Each worker signals readiness via a latch.
3. Test waits on the latch with a timeout.
4. Test releases the barrier so both workers execute concurrently.
5. Test waits for completion and checks invariants.

Never replace synchronization primitives with sleeps hoping two threads arrive at the same point.

### 5.3. Condition Variables

A condition variable lets a thread sleep until notified of a state change. Always evaluate the predicate inside a loop because wakeups can be spurious or state may change before the thread reacquires the lock.

Pattern:

~~~text
lock
while not predicate:
    wait(condition, deadline)
unlock
~~~

Condition variables must be paired with the language's proper mutex or synchronization primitive. Never call `notify` before updating state per synchronization rules.

### 5.4. Avoid Races Between Listener Registration and State Checks

A common bug:

1. Check status: not done yet.
2. Task finishes and emits event.
3. Test registers listener.
4. Test waits for event until timeout.

To avoid missing events:

- Register the listener first, then check current state.
- Use an API offering atomic wait-for-condition.
- Use a sequence number or cursor to receive events from a known position.
- Use a state source that can be re-read after subscribing.

Always include a timeout in case the signal never arrives.

## 6. Example Bounded waitUntil Helper

A general helper should accept a predicate, timeout, polling interval, and description. It should return the value that satisfied the condition to avoid re-reading after waiting.

~~~typescript
type WaitOptions = {
  timeoutMs: number;
  intervalMs: number;
  description: string;
};

async function waitUntil<T>(
  observe: () => Promise<T>,
  predicate: (value: T) => boolean,
  options: WaitOptions
): Promise<T> {
  const deadline = performance.now() + options.timeoutMs;
  let attempts = 0;
  let lastValue: T | undefined;
  let lastError: unknown;

  while (true) {
    attempts += 1;

    try {
      lastValue = await observe();
      lastError = undefined;
      if (predicate(lastValue)) return lastValue;
    } catch (error) {
      lastError = error;
    }

    const remaining = deadline - performance.now();
    if (remaining <= 0) {
      throw new Error(
        "Timed out waiting for " + options.description +
        "; attempts=" + attempts +
        "; lastValue=" + JSON.stringify(lastValue) +
        "; lastError=" + String(lastError)
      );
    }

    await new Promise(resolve =>
      setTimeout(resolve, Math.min(options.intervalMs, remaining))
    );
  }
}
~~~

This is an illustrative example, not a ready-made helper for every environment. Adjust as follows:

- Do not swallow all exceptions. Only retry errors known to be transient; authentication errors, programming errors, or terminal errors must fail immediately.
- If `observe` can hang past the deadline, give it its own timeout or pass an `AbortSignal` to cancel observation.
- `JSON.stringify` can fail on circular objects or expose sensitive data; timeout messages should use a safe formatter.
- If the predicate throws an error, clarify whether that represents a test bug failing immediately or a transient state.
- If timeouts come from a test runner, avoid creating competing deadlines.

### 6.1. Classifying Observation Errors

For example, a status-read API may return:

| Error | Handling |
|---|---|
| `404` right after job creation | May be transient if the system has propagation delay |
| `401` or `403` | Usually fail immediately due to misconfigured permissions |
| `429` | Can wait per `Retry-After` and deadline |
| Transient `5xx` | Limited retry if contract allows |
| Malformed response schema | Fail immediately; do not mask with polling |
| Network timeout | Can retry observation, but log and bound it |

Do not turn every error into "not ready yet." Doing so can hide defects until timeout.

## 7. Example: Waiting for Asynchronous Submission Processing

Suppose a submission API returns immediately with a submission ID and status `QUEUED`. A background worker processes the file and updates status to `PROCESSED` or `FAILED`.

### 7.1. Poor Test

~~~javascript
const response = await submitFile(file);
await sleep(5000);
const submission = await getSubmission(response.id);
expect(submission.status).toBe("PROCESSED");
~~~

This test assumes every file finishes within five seconds. It cannot distinguish an unstarted worker, a running worker, a failure, or a lost message.

### 7.2. Bounded Wait Test

~~~javascript
const response = await submitFile(file);

const submission = await waitUntil(
  () => getSubmission(response.id),
  value => value.status === "PROCESSED",
  {
    timeoutMs: 15_000,
    intervalMs: 250,
    description: "submission " + response.id + " to be processed"
  }
);

expect(submission.fileHash).toBe(expectedHash);
expect(submission.processedAt).toBeDefined();
~~~

In a real implementation, if status transitions to `FAILED`, the helper should abort immediately with error details instead of polling for the rest of the 15 seconds.

### 7.3. Predicate with Terminal States

~~~text
observe submission:
    if status == PROCESSED:
        return success(submission)
    if status == FAILED:
        fail immediately with failureCode and details
    if status in [QUEUED, RUNNING]:
        continue waiting
    otherwise:
        fail because state is unknown
~~~

Once `PROCESSED` appears, the test must verify persisted data is genuinely readable if required by the contract. Do not rely solely on a status flag if data writes and status updates are non-atomic.

## 8. Waiting for Conditions in User Interfaces

UIs update asynchronously due to network requests, rendering, animations, or state updates. Fixed sleeps commonly make UI tests flaky.

### 8.1. Waiting for Elements to Appear

Prefer framework APIs such as `waitFor`, `expect(locator).toBeVisible`, or equivalents:

~~~javascript
await page.getByRole("button", { name: "Nộp bài" }).click();
await expect(page.getByText("Đã nộp bài")).toBeVisible();
~~~

Assertions with built-in retry and timeouts keep checking until the condition holds or the timeout expires.

### 8.2. Waiting for Elements to Disappear

If waiting for a spinner to vanish, understand what that means. The spinner may disappear when a request completes even if data has not persisted yet. If the requirement is that the submission is processed, wait for the business status or result content.

### 8.3. Waiting for Requests or Responses

If an action must trigger a specific request, register the response wait before clicking to avoid races:

~~~javascript
const responsePromise = page.waitForResponse(
  response => response.url().includes("/submissions") &&
              response.request().method() === "POST"
);

await page.getByRole("button", { name: "Nộp bài" }).click();
const response = await responsePromise;
expect(response.status()).toBe(202);
~~~

Still wait for background processing afterward if the API returns `202 Accepted`. A `202` response only confirms request acceptance, not task completion.

### 8.4. Avoid Overly Broad Selectors

Waiting for a generic text like "Success" might match an old toast or another widget. Use locators tied to the target object and state under test, such as the submission ID or the newly created submission's detail section.

## 9. Waiting for Eventual Consistency

In distributed systems, a write may complete in one component before data appears on read components. This is eventual consistency.

Example:

1. API writes a record to primary.
2. Read replica has not received the data yet.
3. Search index is not updated yet.
4. Consumer receives the event and updates the projection.

Tests reading immediately from the search API may find the data missing even though the write succeeded.

### 9.1. Identify Which State to Wait For

Distinguish:

- Write committed.
- Event published.
- Event consumed.
- Projection updated.
- Search index reflects data.
- UI loaded and displayed data.

Each milestone can have a different timing contract. Waiting for "data to appear everywhere" may be unnecessary if the test only verifies the write API.

### 9.2. Wait on the Right Data Source

If a test verifies that a job consumer updates a projection, wait on that specific projection. If a test verifies an event was emitted, observe the broker or event sink. Never read an unrelated source and infer the entire workflow finished.

### 9.3. Align Deadlines with System Expectations

Choose timeouts based on:

- Latency commitments or SLOs.
- Typical processing time.
- Sync latency in the test environment.
- Expected load and payload sizes.
- Test cost and impact of timeouts.

Do not arbitrarily bump timeouts every time a test flakes. First diagnose why it was slow and whether it reflects a performance regression.

## 10. Controlling Clocks in Tests

Some tests depend on time such as expiry, debounce, retry delays, scheduled jobs, or deadlines. Using real clocks makes tests slow and hard to reproduce.

### 10.1. Inject Clock

Rather than calling system time directly everywhere, inject an abstraction:

~~~typescript
interface Clock {
  now(): Date;
  monotonicNow(): number;
}
~~~

In production, implementations read system clocks. In tests, fake clocks allow advancing time deliberately.

### 10.2. Wall Clock vs. Monotonic Clock Have Different Purposes

- Wall clock is for business timestamps like `createdAt`, `dueAt`, or display times.
- Monotonic clock is for measuring elapsed time, timeouts, and deadlines.

Do not use a fake wall clock to test elapsed timeouts if code reads a separate monotonic clock. Tests must control the exact time source the code uses.

### 10.3. Fake Timers

Fake timers advance timers without waiting in real time:

~~~javascript
vi.useFakeTimers();

const promise = scheduleReminder();
await vi.advanceTimersByTimeAsync(60_000);
await promise;

expect(sendReminder).toHaveBeenCalledTimes(1);
vi.useRealTimers();
~~~

API names vary by framework. When using fake timers:

- Clean up and restore timers in `finally` or `afterEach`.
- Watch out for Promise microtasks and timer macrotasks needing separate flushing.
- Do not assume every library or external I/O obeys fake timers.
- If code uses both `Date` and `performance`, verify whether the framework fakes both sources.
- Never let fake timers leak into subsequent tests.

### 10.4. Testing Expiry Without Sleeping

If a session expires after 30 minutes:

1. Create the session at time T.
2. Verify session is valid before the deadline.
3. Advance fake clock to immediately before the deadline.
4. Verify session remains valid if contracted.
5. Advance to right at the deadline.
6. Verify boundary behavior.
7. Advance past the deadline and verify rejection.

This test is faster and more reproducible than waiting 30 real minutes.

## 11. Timeouts, Retries, and Cancellation

Timeout limits waiting time. Retry decides whether to try again after failure. Cancellation lets the caller ask work to stop. These three concepts relate but do not substitute for one another.

### 11.1. Timeout Does Not Automatically Cancel Work

If a test uses `Promise.race` between work and a timer, the work `Promise` may keep running after the timer wins. Background tasks can still write data or emit events after the test finishes.

To prevent this:

- Use `AbortSignal`, cancellation tokens, or dependency cancel APIs if available.
- Wait for the task to finish or verify it was cancelled.
- Clean up resources and listeners.
- Use isolated test data so late tasks do not pollute other tests.
- Flag work still running after timeout if disallowed by the contract.

### 11.2. Retry Only Retryable Errors

Do not retry all errors:

- Timeouts or transient network errors may be retried per contract.
- `429` may need to honor `Retry-After`.
- `5xx` can be transient depending on operation semantics.
- `400` from invalid data should normally not be retried.
- `401`/`403` normally require fixing auth or permissions.
- Invalid schema errors should fail immediately.

If an operation has side effects, retries require idempotency or reconciliation to avoid duplicate transactions.

### 11.3. Deadlines Must Encompass All Retries

Do not grant a full timeout to each retry if an overall deadline applies. Example:

~~~text
deadline = monotonicNow() + 8 seconds

while before deadline:
    remaining = deadline - monotonicNow()
    call dependency with timeout <= remaining
    if success: return
    if error is not retryable: fail
    wait min(backoff, remaining)

fail with timeout and retry history
~~~

### 11.4. Cancellation While Waiting

When a test is cancelled:

- Stop polling.
- Cancel active observation requests if supported.
- Remove event listeners.
- Release latches or resources.
- Do not turn cancellation into a generic timeout.
- Do not allow background tasks to mutate test data after teardown.

## 12. Testing Negative Conditions

Waiting for a condition to occur is usually easier than proving a condition does not occur. For instance, verifying no confirmation event is emitted when payment is declined.

An instantaneous assertion "event is not present yet" does not prove the event won't arrive later.

### 12.1. Define an Observation Window

To verify an event does not occur during a time period:

- Define the observation window per contract or processing boundaries.
- Start observing before triggering the action.
- Monitor events or state across the entire window.
- Stop at the deadline.
- Report explicitly that no event occurred within the inspected window.

Never interpret "no event seen in 100 ms" as "the event never happens."

### 12.2. Prefer State-Based Evidence

If the contract specifies a declined payment creates no enrollment, inspect the final state of the repository or event log after the workflow ends. That is usually stronger evidence than waiting briefly and hoping no event shows up.

### 12.3. Assert Absence of Side Effects at the Boundary

If you can verify the payment gateway is not called when a course is closed, a spy/mock at that boundary catches the call immediately. Pair this with final state checks rather than relying purely on a single interaction assertion.

## 13. Waiting for Multiple Conditions

A workflow may be considered complete only when multiple conditions hold together:

- Job status is `PROCESSED`.
- Result record is persisted.
- Event was emitted.
- Projection was updated.

### 13.1. Waiting for All Conditions

The predicate can inspect an aggregated snapshot or individual sources:

~~~text
ready =
    job.status == PROCESSED
    AND resultRecord.exists
    AND eventLog.contains(expectedEventId)
~~~

If sources update non-atomically, the predicate must tolerate intermediate states and check all parts under a shared deadline.

### 13.2. Waiting for One of Multiple Outcomes

An operation may succeed or fail:

~~~text
while before deadline:
    state = observe()
    if state == PROCESSED: return success
    if state == FAILED: fail immediately
    otherwise continue waiting
~~~

Do not wait solely for the success state if a terminal failure state exists; the test will delay error reporting until timeout.

### 13.3. Consistent Snapshots

If reading three separate data sources, they might reflect three different points in time. When verifying a consistent state, use an aggregated API, transaction snapshot, version number, or correlation ID to ensure observations belong to the same execution.

## 14. Choosing Reasonable Timeouts

Too-short timeouts cause false failures; too-long timeouts mask defects and slow down suites. Choose based on test level and system commitments.

| Test Type | Basis for Choosing Timeout |
|---|---|
| In-memory unit test | Short; mainly guards against deadlocks or unresolved promises |
| Component test | Latency of the component and mocked/faked dependencies |
| Integration test | Actual database, broker, or service latency in the test environment |
| End-to-end test | SLO or acceptable business completion time |
| Scheduled job | Run cadence and committed lag |
| Eventual consistency | Sync SLA and projection update time |

### 14.1. Base Decisions on Distributions, Not Single Runs

Observe completion durations across multiple runs in a representative environment:

- Median for typical duration.
- High percentiles like p95 or p99 to understand the long tail.
- Timeout and error rates.
- Differences between local machines and CI.

Test timeouts should be wide enough not to fail on normal noise, yet tight enough to detect regressions. Never choose a timeout from a single fastest run.

### 14.2. Distinguish Functional Timeouts from Performance Timeouts

A functional test may simply confirm a job finishes within reasonable bounds. A performance test measures detailed latency, distributions, and load. Never turn a generous functional timeout into a performance benchmark, nor apply tight benchmark limits to general integration tests.

### 14.3. Avoid Inconsistent Nested Timeouts

If the test runner has a 10-second timeout while a wait helper has a 30-second timeout, the runner kills the test before the helper can emit useful diagnostics. Establish a clear hierarchy:

- Operation timeout < test deadline.
- Test deadline < suite or CI job timeout.
- Teardown has enough time to cancel tasks and release resources.

## 15. Diagnosing Timeouts

A useful timeout error must reveal which condition was unmet and what state the system was in.

Information to record:

- Name of the awaited condition.
- Start time and deadline in monotonic elapsed time.
- Elapsed duration.
- Number of polling attempts.
- Last observed value.
- Terminal state or most recent error.
- Request ID, job ID, event ID, or correlation ID.
- Relevant environment, version, and configuration.

Example message:

~~~text
Timed out waiting for submission to become PROCESSED.
submissionId=sub-204
elapsed=15000ms
attempts=31
lastStatus=RUNNING
lastWorkerHeartbeat=12s ago
correlationId=req-882
~~~

This message distinguishes whether the worker never picked up the job, is still running long, lost its heartbeat, or failed to update the projection. Avoid logging sensitive payloads or auth tokens in timeout errors.

### 15.1. Record a Bounded History of Observations

Sometimes the final value alone is not enough. Keep a bounded history of recent observations:

~~~text
[
  { elapsed: 0ms, status: QUEUED },
  { elapsed: 250ms, status: RUNNING },
  { elapsed: 500ms, status: RUNNING },
  { elapsed: 750ms, status: RUNNING }
]
~~~

Cap the number of entries to avoid bloated logs. Sanitize observed data before recording.

## 16. Why Tests Still Flake Even When Using waitUntil

Switching from sleep to polling does not automatically stabilize a test. Predicates, data sources, or state management can still be flawed.

| Cause | Symptom | Resolution |
|---|---|---|
| Predicate checks wrong state | Test passes prematurely | Check final business condition |
| Reading from lagging replica | Stale state repeats | Identify read source and consistency SLA |
| Polling overloads system | System slows down during tests | Increase interval or use events |
| Subscribe race | Missed event | Subscribe first or use atomic wait API |
| Observation call hangs | Deadline not checked in time | Add timeout and cancellation to observe |
| Catching all exceptions | Real errors masked until timeout | Retry only transient errors |
| Timeout reset every iteration | Test runs longer than intended | Use an absolute deadline |
| Background work persists after timeout | Subsequent tests break | Cancel and wait for cleanup |
| Shared test data | State mutated by another test | Use unique IDs and isolated namespaces |
| Negative window too short | Late events missed | Use defined observation window or final state check |
| Timeout too wide | Regressions caught late | Tune to latency and test objective |

## 17. Example: Synchronizing Two Workers in a Contention Test

Suppose two learners simultaneously enroll in a course with one seat remaining. The goal is verifying capacity is not exceeded.

Sleep does not guarantee both requests arrive together:

~~~text
start worker A
sleep 10ms
start worker B
~~~

The two workers may execute sequentially depending on the scheduler.

### 17.1. Using a Barrier

~~~text
barrier = Barrier(2)

worker A:
    wait(barrier, timeout=2s)
    enroll(learnerA)

worker B:
    wait(barrier, timeout=2s)
    enroll(learnerB)

start both workers
wait until both reached barrier with deadline
release barrier
wait for both results with deadline

assert exactly one enrollment is confirmed
assert activeEnrollments <= capacity
~~~

A barrier creates an intentional synchronized start. Afterward, wait for both results with a deadline and verify final data state.

### 17.2. Do Not Assume Who Wins

Tests should not require learner A to always win unless the contract defines priority. Assert only invariants:

- Exactly one enrollment succeeds.
- The other enrollment is rejected as full or conflicted per contract.
- Capacity is never exceeded.
- No leaked reservations remain.

If the system relies on locks or transactions, integration tests must run against a real database to verify concurrency semantics.

## 18. Process for Replacing Sleeps with Condition Waits

Whenever encountering a `sleep` in a test, follow these steps:

1. **Identify the wait goal.** State the exact status or signal the test needs.
2. **Find the observation source.** API, database, event, UI locator, `Future`, latch, or callback.
3. **Classify states.** Transient, success, terminal failure, and unknown.
4. **Pick a mechanism.** Events/synchronization if available; polling if only state is observable.
5. **Set a deadline.** Based on contract, latency, and overall test timeout.
6. **Select an interval.** Balance detection latency against observation cost.
7. **Handle observation errors.** Retry transient errors; fail fast on terminal errors.
8. **Design cancellation.** Stop tasks, listeners, and polling on timeout or test cancellation.
9. **Add diagnostics.** Log final state, attempts, and correlation ID.
10. **Verify stability.** Re-run in CI, checking load and shared state.
11. **Keep timeouts meaningful.** Never raise timeouts solely to hide a defect.

## 19. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Fixed sleep before checking | Flaky or wastes execution time | Wait on a predicate with a deadline |
| Unbounded polling | Tests can hang indefinitely | Enforce deadlines and runner timeouts |
| Resetting timeout every loop | Total duration has no clear cap | Compute deadline once |
| Polling too fast | Increases load and slows system | Choose interval based on observation cost |
| Waiting for intermediate state | Test passes before business work finishes | Wait for terminal state and related data |
| Swallowing all errors during polling | Masks real defects | Separate retryable and terminal errors |
| `Promise.race` abandoning work | Task keeps running after test ends | Cancel or manage task lifecycle |
| Registering listener after trigger | Missed events | Subscribe before triggering or use atomic wait |
| Using wall clock for timeouts | Clock adjustments skew durations | Use monotonic clock |
| Overly long timeouts | Masks regressions and slows suite | Choose per SLO and latency distribution |
| Asserting non-occurrence instantaneously | Misses late events | Use an observation window or final state check |
| Not recording final state | Hard to investigate timeouts | Add structured diagnostics |

## 20. Bounded Condition-Wait Checklist

- [ ] Wait target is a concrete predicate or signal.
- [ ] Predicate reflects the business state requiring verification.
- [ ] Success, transient, and terminal states are distinguished.
- [ ] An absolute deadline exists and never resets during polling.
- [ ] Elapsed duration is measured with a monotonic clock.
- [ ] Polling interval matches observation cost.
- [ ] No busy-wait or unbounded loops exist.
- [ ] Observation errors are classified by retryability.
- [ ] Observation calls cannot hang past limits uncontrolled.
- [ ] Event listeners have no registration races.
- [ ] Timeouts and cancellations stop polling and clean up resources.
- [ ] Background tasks do not cause unintended side effects after timeout.
- [ ] Timeouts align with SLOs and test-runner timeouts.
- [ ] Timeout errors include last observed state and correlation IDs.
- [ ] Negative conditions use explicit observation windows.
- [ ] Data and state are isolated across tests.
- [ ] Fake clocks and fake timers are restored after tests.
- [ ] Tests are run repeatedly in representative environments to detect flakiness.

## Conclusion

Fixed sleeps merely pause tests without proving conditions were met. For asynchronous operations, define a predicate, observe via bounded polling or rely on synchronization signals. Compute the deadline once with a monotonic clock, tune intervals to observation cost, separate transient states from terminal failures, and stop tasks cleanly on timeout or cancellation. Timeouts should report diagnostic context including final state, check counts, and correlation IDs. When waits accurately reflect the contract and remain bounded, tests respond fast on success and fail informatively when the system fails to finish.
