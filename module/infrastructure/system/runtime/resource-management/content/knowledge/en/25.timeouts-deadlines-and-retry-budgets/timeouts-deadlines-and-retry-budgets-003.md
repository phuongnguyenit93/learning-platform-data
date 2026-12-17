# Measuring Elapsed Time with the Right Monotonic Clock

## Objectives

Applications must measure time to enforce timeouts, compute latencies, bound deadlines, and decide whether to continue retrying. A common mistake is using a wall clock such as `System.currentTimeMillis()` to measure intervals. Wall clocks can be adjusted by time synchronization, administrators, or virtualization environments; consequently, subtracting two timestamps may not accurately reflect elapsed time.

In Java, `System.nanoTime()` is the right time source for measuring elapsed time within a single JVM. Its return value is not a calendar timestamp, has no meaningful epoch, and is not for displaying dates or times. To record timestamps for logs, audits, or business data, use `Instant` or a wall clock.

After completing this lesson, learners will be able to:

- Distinguish wall-clock time from monotonic time.
- Use `System.nanoTime()` to measure elapsed durations.
- Distinguish resolution, precision, and the nanosecond unit.
- Compute timeouts and deadlines safely across `nanoTime` wrap-around.
- Propagate a single deadline across multiple processing layers.
- Convert between `Duration` and `TimeUnit` without accidentally dropping timeouts.
- Avoid using monotonic timestamps across different JVMs or machines.
- Test timeout logic deterministically with a controllable clock/ticker.
- Combine calendar timestamps for observability with monotonic durations for latency.

The examples use Java. Actual timeout APIs and timer resolution depend on the JDK, operating system, drivers, and libraries; always inspect the contract of the API in use.

## 1. Two types of time serve two different purposes

Applications typically need answers to two distinct questions:

1. At what date and time did the event happen?
2. How much time elapsed from start to finish?

These two questions require two different clocks:

| Purpose | Appropriate time source | Example |
| --- | --- | --- |
| Calendar timestamp | Wall clock | `Instant.now()`, `Clock.systemUTC()` |
| Measuring elapsed time | Monotonic clock | `System.nanoTime()` |

A wall clock is tied to UTC/epoch calendar time and can be adjusted to stay synchronized with external time sources. A monotonic clock provides values that advance steadily over time for comparing intervals between two readings within the same process.

Do not use a single clock for both purposes. Timestamps are meaningful for storage and cross-system exchange; monotonic values are meaningful for measuring elapsed time locally.

## 2. Wall clocks can jump or be adjusted

`System.currentTimeMillis()` returns milliseconds since the Unix epoch. `Instant.now()` represents a point on the UTC timeline. Both rely on the system wall clock.

A wall clock can change due to:

- NTP adjusting the clock to synchronize with a time source.
- An administrator changing the system date or time.
- A VM or host correcting its clock after suspend/resume.
- Initial time synchronization detecting significant clock drift.
- A test environment intentionally shifting the clock.

If system time jumps backward, subtracting `end - start` can yield a negative duration. If it jumps forward, the measured elapsed duration can exceed the actual time passed.

Timezone or DST adjustments primarily affect local date-time formatting; however, wall-clock changes still affect timestamps. When storing events, prefer UTC `Instant` and convert to a timezone only at display time.

## 3. Monotonic clocks and System.nanoTime()

`System.nanoTime()` returns a value from a monotonic time source suited for measuring elapsed time between two readings:

~~~java
long startedAt = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - startedAt;
~~~

Key points:

- The raw value does not represent a time of day.
- Never convert `nanoTime` into an `Instant` or calendar date/time.
- Never compare `nanoTime` against `currentTimeMillis`.
- Use the difference between two readings to obtain an elapsed duration.
- Use the same monotonic clock source for both start and end.

The JDK does not guarantee that `nanoTime` has a fixed origin or can be interpreted outside the JVM. The origin may be arbitrary and differ between runs.

## 4. Why not use currentTimeMillis to measure latency?

Inappropriate example:

~~~java
long startedAt = System.currentTimeMillis();
doWork();
long elapsedMillis = System.currentTimeMillis() - startedAt;
~~~

If the wall clock is adjusted while `doWork()` is running, `elapsedMillis` can be wrong or even negative.

Appropriate example:

~~~java
long startedAt = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - startedAt;
long elapsedMillis =
    TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
~~~

Convert to milliseconds only when displaying or exporting in that unit. Keep nanoseconds in internal calculations to avoid losing resolution from premature conversion.

## 5. Nanoseconds are a unit, not a guarantee of accuracy

The name `nanoTime()` and the nanosecond unit do not imply nanosecond-level clock accuracy.

Distinguish between:

- **Unit**: the unit used to express the value—here, nanoseconds.
- **Resolution**: the smallest increment the clock can observe or step by.
- **Precision**: the granularity and repeatability of the measurement.
- **Accuracy**: how close the measurement is to the true elapsed interval.

A system may return values in nanoseconds while the underlying clock updates in coarser steps. Resolution depends on the platform. Do not interpret a 1 ns difference as an exact measurement.

For service latencies, what usually matters is consistent measurement using the right clock over sufficient samples, rather than assuming timer hardware is accurate down to the nanosecond.

## 6. Measuring elapsed time safely

Basic pattern:

~~~java
long startedAt = System.nanoTime();
try {
    doWork();
} finally {
    long elapsed = System.nanoTime() - startedAt;
    recordLatency(elapsed, TimeUnit.NANOSECONDS);
}
~~~

Place the ending reading in a `finally` block if you need to record latency for both success and exception paths. If `recordLatency()` can throw, prevent telemetry errors from masking the original work exception; telemetry implementations should be lightweight and never throw into the business path.

If measuring only successful calls, you can record right after the call. Decide explicitly whether the metric includes failures and keep semantics consistent.

## 7. nanoTime subtraction and overflow

`System.nanoTime()` returns a `long`. Because the value is a counter that can wrap around, never check elapsed time by comparing two absolute values directly:

~~~java
// Do not use this approach
if (System.nanoTime() >= deadline) {
    timeout();
}
~~~

Instead, compute the difference:

~~~java
long elapsed = System.nanoTime() - startedAt;
if (elapsed >= timeoutNanos) {
    timeout();
}
~~~

Subtraction between two readings is designed for measuring intervals as long as the span being measured is less than roughly $2^{63}$ nanoseconds, or approximately 292 years.

For request, connection, or task timeouts, this limit far exceeds practical operating lifetimes. Use elapsed subtraction instead of direct `nanoTime` comparisons.

## 8. Relative deadlines from a start timestamp

An in-process deadline can be expressed using a monotonic start time and a budget:

\[
T_{\text{remaining}} =
T_{\text{budget}} - T_{\text{elapsed}}
\]

Where:

\[
T_{\text{elapsed}} = \text{nanoTime}_{\text{now}} -
\text{nanoTime}_{\text{start}}
\]

If `remaining` is less than or equal to 0, the deadline has expired.

Example:

~~~java
long startedAt = System.nanoTime();
long timeoutNanos = TimeUnit.MILLISECONDS.toNanos(500);

doFirstStep();

long elapsed = System.nanoTime() - startedAt;
long remaining = timeoutNanos - elapsed;
if (remaining <= 0) {
    throw new TimeoutException("Deadline exceeded");
}

doSecondStep(remaining, TimeUnit.NANOSECONDS);
~~~

The remaining timeout is calculated from the same `startedAt`. Do not grant another 500 ms for the second step, or total execution time could exceed the original deadline.

## 9. Creating a Deadline helper to share a budget

A helper can encapsulate elapsed and remaining calculations:

~~~java
public final class Deadline {
    private final long startedAtNanos;
    private final long budgetNanos;

    private Deadline(long budgetNanos) {
        if (budgetNanos < 0) {
            throw new IllegalArgumentException("negative timeout");
        }
        this.startedAtNanos = System.nanoTime();
        this.budgetNanos = budgetNanos;
    }

    public static Deadline after(Duration timeout) {
        if (timeout.isNegative()) {
            throw new IllegalArgumentException("negative timeout");
        }
        long nanos;
        try {
            nanos = timeout.toNanos();
        } catch (ArithmeticException overflow) {
            nanos = Long.MAX_VALUE;
        }
        return new Deadline(nanos);
    }

    public long remainingNanos() {
        long elapsed = System.nanoTime() - startedAtNanos;
        if (elapsed >= budgetNanos) {
            return 0;
        }
        return budgetNanos - elapsed;
    }

    public boolean isExpired() {
        return remainingNanos() == 0;
    }
}
~~~

This is a minimal example for non-negative timeouts. `Duration.toNanos()` can throw `ArithmeticException` if the value exceeds `long` range; the example above saturates to `Long.MAX_VALUE`. An application may choose to reject excessively large timeouts instead of saturating, provided the policy is documented.

A `nanoTime`-based deadline is only meaningful within the process that created it. Never serialize `startedAtNanos` to send to another machine or store durably.

## 10. Zero and negative timeouts

Java APIs do not share identical semantics for a zero timeout:

- Some APIs interpret 0 as "do not wait."
- Some APIs interpret 0 as "wait indefinitely."
- Some APIs reject negative values.
- Some APIs treat negative timeouts as already expired.

For example, `Socket.setSoTimeout(0)` means a blocking read has no timeout. Consequently, if a remaining duration rounds down to 0, an application can accidentally turn a short timeout into an infinite wait.

Standardize policy at the application layer:

- Negative timeout: reject configuration or handle as an error.
- Zero timeout: explicitly define whether it means immediate timeout or unlimited; avoid ambiguity.
- Positive timeout: convert according to the target API's semantics.

Never pass `0` directly to an API without reading its documentation.

## 11. Unit conversion can drop remaining time

`TimeUnit.NANOSECONDS.toMillis()` truncates downward (floor). For instance, 900,000 ns converts to 0 ms.

If the target API treats 0 as infinite, this conversion is dangerous. When converting a positive timeout to a coarser unit, you may need to round up (ceiling):

~~~java
static long nanosToMillisCeiling(long nanos) {
    if (nanos <= 0) {
        return 0;
    }
    return 1 + ((nanos - 1) / 1_000_000);
}
~~~

After conversion, still enforce the target API's data type bounds. If the API takes `int` milliseconds, overly large values must be clamped or rejected per policy.

Avoid converting back and forth repeatedly between nanos, millis, and seconds. Maintain one consistent internal unit—usually nanoseconds or `Duration`—and convert only at boundaries.

## 12. Setting lock and Future timeouts using remaining budget

`ReentrantLock` and `Future` provide timeout-accepting APIs:

~~~java
long remaining = deadline.remainingNanos();
if (remaining <= 0 ||
        !lock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("Timed out waiting for lock");
}
try {
    updateState();
} finally {
    lock.unlock();
}
~~~

With `Future`:

~~~java
long remaining = deadline.remainingNanos();
if (remaining <= 0) {
    throw new TimeoutException("Deadline exceeded");
}
Result result = future.get(remaining, TimeUnit.NANOSECONDS);
~~~

If waiting for the lock consumed 100 ms out of a 500 ms budget, the `Future` has at most 400 ms left. Never pass the full 500 ms to each step.

A `Future.get()` timeout only bounds how long the caller waits. It does not guarantee background work stops; ownership-based cancellation and cleanup are still required.

## 13. Socket timeouts and millisecond-only APIs

Some network APIs take `int` milliseconds. You should:

1. Read the remaining monotonic duration.
2. If expired, stop before calling the API.
3. Convert to milliseconds using ceiling rounding.
4. Clamp to `int` bounds.
5. After I/O returns, re-check the overall deadline.

Conversion example:

~~~java
static int socketTimeoutMillis(long remainingNanos) {
    if (remainingNanos <= 0) {
        throw new IllegalStateException("deadline expired");
    }
    long millis = 1 + ((remainingNanos - 1) / 1_000_000);
    return (int) Math.min(millis, Integer.MAX_VALUE);
}
~~~

Socket `SO_TIMEOUT` typically applies to a single blocking read, not the total duration of the entire response. If a response spans multiple reads, recalculate remaining time and update the timeout before each read if supported by the API.

Socket timeouts do not replace end-to-end deadlines. A peer can send one byte before each read timeout expires while keeping the total response open far too long.

## 14. Layer timeouts must stay within the overall deadline

A request may flow through:

~~~text
HTTP request
    |
    +-- acquire connection
    |
    +-- DNS / connect
    |
    +-- write request
    |
    +-- wait response
    |
    +-- parse body
    |
    +-- retry or fallback
    |
    +-- return response
~~~

If every layer receives an independent 500 ms timeout, total request time can stretch to multiple seconds. Establish one overall deadline and pass the remaining budget down to each step.

Example with an 800 ms total deadline:

| Stage | Time spent | Remaining budget |
| --- | ---: | ---: |
| Start | 0 ms | 800 ms |
| Pool wait | 120 ms | 680 ms |
| Connect | 180 ms | 500 ms |
| Send request | 40 ms | 460 ms |
| Wait response | 300 ms | 160 ms |
| Parse | 60 ms | 100 ms |

Each step consumes from what remains without restarting the clock.

## 15. Retries and backoff also consume the deadline

Retries do not create extra time beyond the overall deadline. Backoff intervals, DNS lookups, connection acquisition, and every attempt must all subtract from the same budget.

Before retrying:

1. Check that the deadline is still active.
2. Compute the planned backoff.
3. If remaining time is insufficient for the backoff plus a useful attempt, stop retrying.
4. After backoff, recompute remaining time.
5. Assign an attempt timeout that does not exceed the remaining budget.

Example:

~~~java
long remaining = deadline.remainingNanos();
long backoff = computeBackoffNanos(attempt);

if (backoff >= remaining ||
        minimumAttemptBudgetNanos > remaining - backoff) {
    throw new TimeoutException("Insufficient budget for retry");
}

sleepNanos(backoff);
long attemptBudget = deadline.remainingNanos();
callDependency(attemptBudget, TimeUnit.NANOSECONDS);
~~~

This is pseudocode; `backoff` and `minimumAttemptBudgetNanos` must be non-negative. The check uses `remaining - backoff` after confirming `backoff` is less than `remaining` to avoid overflow when adding two budgets. `sleepNanos` must handle interruption and deadlines; do not use sleep instead of a scheduler or asynchronous delay in high-concurrency workloads.

## 16. Timeout does not mean work is cancelled

A timeout usually means the caller can no longer keep waiting within its budget. It does not automatically stop running work.

Examples:

- `Future.get(timeout)` expires while the task keeps running.
- An HTTP client stops waiting while the socket or request body stays active if cancellation is not sent.
- A thread is interrupted while a library blocked in a native call does not stop immediately.
- JDBC query timeout behavior depends on the driver and database; transactions still require cleanup.

When a deadline expires:

- Stop starting new work.
- Cancel or abort the operation if supported by the API.
- Close caller-owned resources per contract.
- Defer cleanup until the operation truly finishes if it is still using the resource.
- Never release buffers or connections while another worker still accesses them.

Cancellation must respect ownership. Never force-close a resource from another thread simply because the deadline passed if the API does not permit it.

## 17. Wall-clock timestamps and monotonic durations in logs

Logs need timestamps to order events across systems:

~~~java
Instant eventTime = Instant.now();
long startedAt = System.nanoTime();

try {
    handleRequest();
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    logRequest(eventTime, elapsedNanos);
}
~~~

The timestamp records the calendar time when the event occurred. `elapsedNanos` records the interval measured by the monotonic clock.

Never store raw `nanoTime` as a log timestamp. When correlating across services, use trace/span IDs and UTC timestamps; each service measures its own durations with its own monotonic clock.

## 18. Never compare nanoTime across JVMs or machines

`nanoTime` values have arbitrary origins. Never send a `nanoTime` value over RPC assuming the receiving machine shares the same origin.

Avoid:

~~~text
Service A sends deadlineNanoTime = 123456789
Service B compares it with System.nanoTime()
~~~

Two processes can have completely different origins, rendering the comparison meaningless.

Options when propagating deadlines across services:

- Propagate remaining timeout per protocol and let the receiving service construct a local monotonic deadline.
- Use a UTC wall-clock deadline when the protocol requires an absolute timestamp while handling clock skew.
- Use the RPC framework's built-in deadline propagation when available.
- Keep the caller's original deadline and cancel the request when the caller's budget expires.

When sending remaining duration, network transit time between send and receive may not yet be deducted from the server-side budget. For strict requirements, subtract a safety margin or use a protocol with explicit deadline semantics; the caller must still enforce the end-to-end deadline.

## 19. Clock skew in distributed systems

Wall clocks across machines can drift apart. If Service A sends an absolute UTC deadline and Service B compares against its own clock:

- If B's clock runs slow, B may think more time remains than actually does.
- If B's clock runs fast, B may reject the request prematurely.
- NTP can adjust clocks while a request is in flight.

Absolute deadlines are convenient across multiple processes but require a skew policy. Relative timeouts avoid cross-machine origin dependencies but must account for network transit time.

No raw cross-machine `nanoTime` comparison solves clock skew. Choose an appropriate propagation protocol and always give the original caller authority to terminate the request when its own deadline expires.

## 20. CPU time vs. elapsed time

Elapsed time measures wall-clock span, including:

- Thread CPU execution time.
- Time waiting on locks.
- Time blocked on I/O.
- Scheduler delays.
- Time waiting in queues or on downstream calls.

CPU time measures only the CPU time actually consumed by the thread or process as reported by the corresponding instrumentation.

A request with 1 second elapsed time and only 20 ms CPU time likely spent most of its time waiting on I/O or locks. A request with 100 ms elapsed time and nearly 100 ms CPU time is likely CPU-bound.

Do not use CPU time to configure network timeouts. Do not use elapsed time to conclude how much CPU a thread consumed.

## 21. Schedulers and sleep do not guarantee exact wakeup times

`Thread.sleep(100)` requests pausing the thread for the specified interval, but actual resumption depends on timer resolution and the scheduler; the thread may wake up late under system load.

Similarly:

- `ScheduledExecutorService` may run tasks late when workers are busy.
- `Condition.await(timeout)` can return due to signal, interrupt, or timeout.
- `Future.get(timeout)` limits caller wait time, not a hard real-time guarantee.

After the API returns, re-check the remaining deadline rather than assuming it woke up at the exact target time.

## 22. Measuring time in asynchronous pipelines

In asynchronous pipelines, start and completion may occur on different threads. `System.nanoTime()` still works for measuring intervals within the same JVM:

~~~java
long startedAt = System.nanoTime();

return client.sendAsync(request, handler)
    .whenComplete((response, failure) -> {
        long elapsed = System.nanoTime() - startedAt;
        requestTimer.record(elapsed, TimeUnit.NANOSECONDS);
    });
~~~

The metric above measures until the future completes. If you need to measure until the body is consumed or the stream closes, place the end marker at the corresponding lifecycle point.

Do not measure only until response headers arrive and label it the full download duration if the body is still being read.

## 23. Testing timeouts with a controllable clock

Code that calls `System.nanoTime()` directly everywhere is hard to test accurately for timeout edge cases. Wrap the monotonic source:

~~~java
@FunctionalInterface
interface Ticker {
    long readNanos();
}

final class TestableDeadline {
    private final Ticker ticker;
    private final long startedAt;
    private final long budgetNanos;

    TestableDeadline(Ticker ticker, long budgetNanos) {
        this.ticker = ticker;
        this.startedAt = ticker.readNanos();
        this.budgetNanos = budgetNanos;
    }

    long remainingNanos() {
        long elapsed = ticker.readNanos() - startedAt;
        return elapsed >= budgetNanos ? 0 : budgetNanos - elapsed;
    }
}
~~~

In tests, a fake ticker can advance deterministically:

~~~java
AtomicLong now = new AtomicLong(0);
Ticker ticker = now::get;

TestableDeadline deadline = new TestableDeadline(ticker, 1_000);
now.addAndGet(400);
assertEquals(600, deadline.remainingNanos());
now.addAndGet(600);
assertEquals(0, deadline.remainingNanos());
~~~

In production, use an implementation backed by `System.nanoTime()`. In tests, controlling the ticker verifies timeout boundaries without real sleeps.

## 24. Edge cases to test

Deadline and timeout tests should cover:

- Timeout equal to 0.
- Negative timeout.
- Very large duration causing overflow when converting to nanoseconds.
- Remaining time less than one millisecond.
- Conversion to millisecond-based APIs.
- Wall clock jumping forward or backward.
- Monotonic ticker crossing `long` wrap-around boundaries.
- Lock wait consuming most of the budget.
- Retry backoff leaving insufficient budget.
- Future timeout while the task keeps running.
- Cancellation and interruption.
- RPC transit time and clock skew.
- Timer recorded even when code throws an exception.

Wall-clock adjustment tests should not be used to validate `nanoTime` directly; separate both time sources behind abstractions to prove durations do not depend on calendar timestamps.

## 25. Observing timeouts and latency

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `request_duration_seconds` | End-to-end elapsed duration |
| `dependency_duration_seconds` | Dependency elapsed duration |
| `timeout_total` | Timeout count |
| `deadline_remaining_seconds` | Budget remaining at a boundary |
| `retry_backoff_seconds` | Wait time between attempts |
| `retry_attempts_total` | Attempt count |
| `cancellation_total` | Cancelled operations count |
| `queue_wait_seconds` | Queue wait duration |
| `lock_wait_seconds` | Lock wait duration |

Use histograms for durations and counters for events. Never use raw request IDs as metric labels. Use UTC for log/trace timestamps and a monotonic source for elapsed durations.

Measure durations at the right boundaries. For example, HTTP header latency, response body consumption, and total request duration are three distinct intervals.

## 26. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `currentTimeMillis` for elapsed time | Clock adjustments corrupt durations | Use `nanoTime` |
| Treating `nanoTime` as a timestamp | Cannot interpret as date/time | Use only differences between two readings |
| Comparing `now >= deadline` directly | Breaks across `long` wrap-around | Compare difference / remaining |
| Granting full timeout to each layer | Total request exceeds SLA | Propagate remaining budget |
| Retrying without accounting for backoff | Retries continue past deadline | Subtract backoff from budget |
| Converting nanos to millis via floor | Positive timeout becomes 0 | Round up (ceiling) at API boundary |
| Assuming timeout 0 works the same everywhere | Accidental infinite waits | Verify each API's semantics |
| Sending `nanoTime` over RPC | Clock origins differ | Propagate relative budget or deadline protocol |
| Treating `Future` timeout as task stopped | Task still holds resources | Ownership-based cancellation and cleanup |
| Treating nanoseconds as accuracy | Over-interpreting timer resolution | Distinguish unit, resolution, and precision |
| Using CPU time as request timeout | Ignores waiting time | Use elapsed duration |
| Using `sleep` to hit exact deadlines | Scheduler may wake late | Re-check remaining time after waking |

## 27. Monotonic timing checklist

- [ ] Use `System.nanoTime()` for elapsed durations and timeouts within the JVM.
- [ ] Use `Instant`/`Clock` for calendar timestamps and date/time records.
- [ ] Never mix wall-clock timestamps with `nanoTime`.
- [ ] Measure elapsed time as the difference between two monotonic clock readings.
- [ ] Never compare `nanoTime` directly against an absolute deadline value.
- [ ] Understand that `long` subtraction is only safe for spans shorter than roughly $2^{63}$ ns.
- [ ] Maintain a single budget/deadline per request.
- [ ] Compute remaining time before every step and every retry.
- [ ] Deduct backoff, queue wait, and acquisition wait from the budget.
- [ ] Convert units at boundaries and avoid truncating down to a 0 timeout.
- [ ] Check target API semantics for zero and negative timeouts.
- [ ] Handle `Duration.toNanos()` overflow.
- [ ] Never pass raw `nanoTime` across JVMs or machines.
- [ ] Account for transit time and clock skew when propagating deadlines over RPC.
- [ ] Distinguish caller timeout from task cancellation.
- [ ] Use the monotonic clock for asynchronous durations within the same JVM.
- [ ] Measure the right lifecycle, such as body consumption rather than headers alone.
- [ ] Provide a ticker/clock abstraction for deterministic testing.
- [ ] Record UTC timestamps alongside elapsed durations in logs/traces where needed.
- [ ] Inspect duration histograms alongside timeout, retry, and cancellation metrics.

Measuring elapsed time with a monotonic clock keeps timeouts and latencies accurate even when the wall clock is adjusted. In Java, use `System.nanoTime()` and differences between two readings; use `Instant` for calendar timestamps. Create one deadline from the initial budget, compute remaining time at each layer, and include queueing, I/O, backoff, and retries. Watch out for `long` overflow, `Duration` conversions, and zero-timeout semantics at target APIs. Never transmit raw `nanoTime` across machines; use relative timeouts or a deadline protocol with clock skew handling. Finally, timeouts only bound waiting; cancellation and cleanup must still follow task and resource ownership.
