# System.nanoTime for Measuring Elapsed Time

## 1. Why Do We Need an Elapsed-Time Clock?

A Java application often needs to know how long an operation took, how long a request has been waiting, whether a task has exceeded a deadline, or whether a change improved performance. These are questions about **elapsed time**, not calendar time.

Java provides `System.nanoTime()` starting in Java 5 for measuring elapsed time. This method reads a high-resolution time source of the JVM. The returned value is an arbitrary origin, not the number of nanoseconds since the Unix epoch, and cannot be used as a timestamp.

Basic rule:

1. Read `System.nanoTime()` right before the operation.
2. Read it again after the operation finishes.
3. Compute the difference `end - start` to get the duration in nanoseconds.
4. Convert units only when displaying or passing to another API.

In the `JAVA_VERSION_JAVA5` module, this topic is foundational for measuring latency, timeouts, deadlines, and performance analysis. The principles still apply in modern JDKs; the `System.nanoTime()` API has not been replaced by a calendar clock.

## 2. nanoTime vs. currentTimeMillis

Java has two commonly confused methods:

| Method | Purpose | Characteristics |
| --- | --- | --- |
| `System.nanoTime()` | Measure elapsed time | Arbitrary origin, high resolution, use difference of two readings |
| `System.currentTimeMillis()` | Get calendar time | Milliseconds since Unix epoch, may be adjusted by the system clock |

`currentTimeMillis()` is suitable for generating log timestamps, recording creation times, or displaying date/time. It is unsuitable for measuring durations because the system clock can be synced by NTP, adjusted manually, or changed by OS policy.

For example, if the calendar clock is stepped backward while a request is running, subtracting two `currentTimeMillis()` readings can produce a negative or skewed duration. `nanoTime()` is designed for elapsed-time measurement and does not depend on calendar clock adjustments.

Do not use `nanoTime()` to answer "what time is it right now?". Do not use `currentTimeMillis()` to decide how much time has elapsed for a timeout.

## 3. The nanoTime Origin Is Arbitrary

The return value of `System.nanoTime()` can be negative, positive, or change per JVM startup. Reading a single value and interpreting it as a real point in time has no meaning.

Only the difference between two readings within the same JVM has meaning for measuring duration:

```java
long start = System.nanoTime();

// Thực hiện công việc cần đo.
performOperation();

long elapsedNanos = System.nanoTime() - start;
```

Do not store `nanoTime` values in a database as timestamps, do not send those values to another machine for comparison, and do not compare them directly with `currentTimeMillis()`. The two kinds of values have different epochs and semantics.

If you need to record when an event occurred, capture a wall-clock timestamp separately. If you need duration, capture a `nanoTime` difference separately. Both pieces of data can be logged in the same telemetry record, but must not substitute for one another.

## 4. Measuring a Basic Operation

The most common measurement pattern:

```java
long start = System.nanoTime();

doWork();

long elapsed = System.nanoTime() - start;

System.out.println("Elapsed: " + elapsed + " ns");
```

Subtraction should be performed directly on the two `long` values. There is no need to check `end >= start`; that check can be wrong when the counter wraps around. Using the difference `end - start` remains correct for durations smaller than roughly half the range of `long`.

Place the start point immediately before the region to measure and the end point immediately after it. If placed too broadly, the duration will include setup, logging, data allocation, or work outside the measurement target.

If the operation can throw an exception, decide explicitly whether failure time should also be measured. You can record duration in `finally` to cover both success and failure paths.

## 5. Precision and Resolution Are Not the Same

Having "nano" in the method name does not mean every measurement is accurate down to the nanosecond.

- **Representation unit:** values are returned in nanoseconds.
- **Resolution:** the smallest interval the clock source can actually distinguish.
- **Accuracy:** how close the measurement is to the true duration.
- **Clock-reading cost:** time consumed by the `nanoTime()` call itself.

Resolution depends on the operating system, hardware, JVM, and runtime environment. Multiple consecutive reads can return the same value; an ultra-short interval can be smaller than the effective resolution.

For operations faster than or comparable to the measurement cost, results are dominated by overhead. Do not interpret a nanosecond figure as an exact CPU-level measurement.

## 6. Converting Units Properly

`System.nanoTime()` returns a `long` in nanoseconds. You can convert to milliseconds or other units using `TimeUnit`, an API available since Java 5:

```java
import java.util.concurrent.TimeUnit;

long elapsedNanos = System.nanoTime() - start;

long elapsedMillis =
        TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

long elapsedMicros =
        TimeUnit.NANOSECONDS.toMicros(elapsedNanos);
```

Conversions to larger units normally truncate fractional parts. For example, 1,900,000 nanoseconds converted to milliseconds becomes 1 millisecond. If you need to display decimals, keep nanoseconds until the formatting step:

```java
double elapsedMillis = elapsedNanos / 1_000_000.0;
double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
```

Avoid dividing two integers and then assigning to `double`, because the fractional part has already been discarded. Also avoid multiplying large durations by a constant if the multiplication could overflow `long`; use `TimeUnit` or convert to floating-point at presentation time.

## 7. Subtraction and Long Overflow

`long` is a 64-bit signed integer. `nanoTime` values advance with the clock source and can eventually wrap around. The Java API notes that the difference between two readings is only guaranteed to compute accurately for spans shorter than roughly 292 years (approximately half of the signed nanosecond representation cycle).

In typical applications, timeouts and benchmarks are far shorter than that limit. The right way to write it is:

```java
long start = System.nanoTime();

// ... công việc ...

long elapsed = System.nanoTime() - start;
if (elapsed >= timeoutNanos) {
    handleTimeout();
}
```

Do not write `System.nanoTime() >= start + timeoutNanos` as a general deadline check. Adding the deadline can overflow, and absolute comparison fails to take advantage of modular subtraction. Use elapsed time differences or concurrency library timeout APIs.

When receiving a duration value from configuration, validate that it is non-negative and within business bounds. Do not let an enormous or negative timeout accidentally turn into an infinite wait.

## 8. Using nanoTime to Check Timeouts

To check a timeout manually, record the start point and compare elapsed time against the limit:

```java
long timeoutNanos = TimeUnit.SECONDS.toNanos(3);
long start = System.nanoTime();

while (!operationCompleted()) {
    long elapsed = System.nanoTime() - start;
    long remaining = timeoutNanos - elapsed;

    if (remaining <= 0L) {
        throw new RuntimeException("Operation timed out");
    }

    waitForProgress(remaining);
}
```

`waitForProgress()` is application-specific coordination logic that must support bounded waiting and waking up on progress. Do not use a busy spin loop to continuously read `nanoTime`, because it consumes CPU and can slow down the very work that needs to finish.

If a library already provides an overload accepting a timeout and `TimeUnit`, prefer that API. Standard concurrency APIs like `BlockingQueue.poll(timeout, unit)`, `Future.get(timeout, unit)`, and `Condition.awaitNanos()` manage timeouts more accurately and avoid writing manual wait loops.

## 9. Using Condition.awaitNanos for Deadlines

`Condition.awaitNanos(long)` returns the estimated remaining time after waking up. This is a useful way to wait on a condition with a timeout while handling early wakeups:

```java
lock.lockInterruptibly();
try {
    long remaining = timeoutNanos;

    while (!ready && remaining > 0L) {
        remaining = condition.awaitNanos(remaining);
    }

    if (!ready) {
        throw new TimeoutException("Timed out waiting for ready");
    }
} finally {
    lock.unlock();
}
```

The `while` loop is required because a condition can wake up from a signal before the condition holds, or from a spurious wakeup. Always re-check the predicate under the lock.

`awaitNanos()` has existed since Java 5 and is designed for wait durations. When an API already provides the remaining time, use the returned value to continue rather than building an overflow-prone deadline by addition.

## 10. Prefer Built-In Timeout APIs

Many modern Java APIs already accept a timeout along with `TimeUnit`. They help reduce deadline calculation bugs and handle interruption:

```java
Future<Result> future = executor.submit(task);

try {
    Result result = future.get(2, TimeUnit.SECONDS);
    consume(result);
} catch (TimeoutException e) {
    future.cancel(true);
    handleTimeout(e);
}
```

For queues:

```java
Item item = queue.poll(500, TimeUnit.MILLISECONDS);
if (item == null) {
    handleNoItemBeforeTimeout();
}
```

These APIs do not guarantee that a canceled task will stop immediately. `cancel(true)` requests an interrupt; the task must cooperate with interruption or underlying resource timeouts. `nanoTime()` helps measure duration and check deadlines, but does not by itself cancel work, close sockets, or release locks.

## 11. Timeouts vs. Timestamps and Business Deadlines

Deadlines can be represented in two ways depending on purpose:

- **In-process duration deadline:** measured with `nanoTime`, suited for "at most 2 seconds remaining".
- **Calendar deadline:** represents a specific point in time, e.g. "processing deadline at 15:00 UTC", suited for timestamps and business schedules.

If a request receives an absolute deadline from another system, convert it explicitly according to the protocol and clock policy. Do not send `nanoTime` timestamps directly over the network, because those values only have meaning within a single JVM.

A common pattern is to receive a wall-clock deadline, compute remaining duration from the calendar clock at the system boundary, and then use monotonic elapsed time to enforce internal timeouts. Account for clock skew between machines and rules when a deadline has already passed.

## 12. Measuring Multiple Stages in a Request

A request may include parsing, authentication, database querying, and response serialization. Measuring each stage helps locate where latency arises:

```java
long requestStart = System.nanoTime();

long parseStart = System.nanoTime();
Request request = parse(input);
long parseNanos = System.nanoTime() - parseStart;

long queryStart = System.nanoTime();
Data data = repository.load(request);
long queryNanos = System.nanoTime() - queryStart;

long encodeStart = System.nanoTime();
byte[] response = encode(data);
long encodeNanos = System.nanoTime() - encodeStart;

long totalNanos = System.nanoTime() - requestStart;
recordTimings(parseNanos, queryNanos, encodeNanos, totalNanos);
```

Total time may not equal the sum of stages if time is spent outside the measured regions, such as queueing, scheduling, or callbacks. If stages overlap/nest, summing durations can double-count time.

Name metrics with clear units, such as `request_duration_nanos`, or export durations in seconds per your metrics system's convention. Avoid vague names like `time`.

## 13. Measuring Time in Concurrent Code

In multithreaded applications, a measurement around `submit()` only measures the time to enqueue the task into the executor, not the time until task completion. To measure end-to-end, start before `submit` and finish after receiving the result:

```java
long start = System.nanoTime();

Future<Result> future = executor.submit(task);
Result result = future.get();

long endToEndNanos = System.nanoTime() - start;
consume(result);
```

To measure execution time inside the task, place start and end timestamps inside the `Callable`/`Runnable`, then export that measurement separately. The two metrics answer two different questions: caller-side wait + execution time, and actual task execution time on the worker.

In concurrent environments, elapsed time can include queue wait, lock contention, scheduler delay, I/O, and GC pauses. Do not call that entire duration CPU time.

## 14. Wall-Clock, Elapsed Time, and CPU Time

Three concepts often mixed up:

| Time type | Answers the question | Appropriate API/tool |
| --- | --- | --- |
| Wall-clock timestamp | When did the event happen? | `System.currentTimeMillis()`, `Instant.now()` |
| Elapsed time | How long has passed? | `System.nanoTime()` |
| CPU time | How long did the thread/process actually use CPU? | `ThreadMXBean` if supported by JVM, JFR, or profiler |

A request taking 500 ms of elapsed time does not mean the thread used 500 ms of CPU. The thread may have waited on the database for 450 ms and used CPU for 50 ms.

`ThreadMXBean` can provide per-thread CPU time when supported by the runtime and the corresponding capability is enabled. This is a different metric from `nanoTime`. When investigating CPU, use CPU time or a profiler; when investigating latency, use elapsed time and break down the stages.

## 15. Benchmarking Is Not the Same as Measuring One Request

A simple measurement around a method is useful for recording the latency of a real operation, but is insufficient to conclude which implementation is faster. Results can be affected by:

- JIT compilation and tiered compilation.
- Class loading and lazy initialization.
- Garbage collection and allocation.
- CPU frequency scaling, scheduler, and machine load.
- Warm/cold caches and input data.
- Dead-code elimination or JIT optimizations.
- Overhead of the instrumentation itself.

Do not draw benchmark conclusions from a single run. Run multiple iterations, fork multiple processes when appropriate, use representative data, and compare distributions rather than a single value.

## 16. Why Hand-Written Loops Easily Give Misleading Results

Naive benchmark example:

```java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    calculateSomething();
}

long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
```

This snippet can measure an interval, yet the result may not reflect the real cost of one invocation. The JIT can inline, eliminate computations producing no observable result, hoist invariants, or optimize away the entire loop.

In addition, the loop can include loop counter and branch overhead. If the method allocates objects, GC can happen inside the measured region. If run immediately after startup, the initial portion may incur class loading and compilation.

Use such code for rough in-app measurements or quick checks, not as the sole evidence for performance optimization decisions.

## 17. Using JMH for Microbenchmarks

JMH (Java Microbenchmark Harness) is a benchmarking tool for the JVM maintained in the OpenJDK ecosystem. JMH handles warmup, measurement iterations, forks, state, and result consumption to reduce common biases in hand-written benchmarks.

Example benchmark structure:

```java
@State(Scope.Thread)
public class ParseBenchmark {
    @Param({"12345", "987654"})
    public String input;

    @Benchmark
    public int parseInteger() {
        return Integer.parseInt(input);
    }
}
```

This is a structural example; you must set up a benchmark project with a current JMH version and a dedicated build configuration. JMH is not part of the JDK and is not a Java 5 API. Use it in modern JDK environments when comparing microbenchmarks.

Do not add manual `System.nanoTime()` calls inside JMH benchmark loops. The harness measures and orchestrates iterations automatically; benchmark methods should describe only the operation being compared.

## 18. Warmup, Measurement, and Forking

JVM benchmarks should separate three phases:

- **Warmup:** allows class loading, JIT, and runtime to reach a steadier state.
- **Measurement:** collects samples after warmup according to the configured settings.
- **Fork:** runs benchmarks in fresh JVM processes to reduce cross-run state influence.

A good benchmark records JDK vendor/version, JVM flags, CPU, operating system, thread count, input data, library versions, and JMH settings. If benchmarking in a container, record CPU quota and memory limits.

Warmup does not make every factor fixed. GC, OS scheduling, CPU throttling, and machine load can still introduce variance. Run benchmarks in controlled environments and repeat them to verify stability.

## 19. Production Latency Measurement and Percentiles

In production, measure latency with `nanoTime` around request or stage boundaries. Store histograms to compute percentiles such as p50, p95, and p99.

Averages can hide tail latency. For example, most requests may finish quickly while a small group hits long queues or GC pauses, causing p99 to spike sharply.

Principles:

- Record durations in consistent units.
- Use an appropriate histogram or distribution summary.
- Separate queue, service, and end-to-end time if possible.
- Tag metrics with low-cardinality labels.
- Do not emit a metric time series per request ID.
- Use controlled sampling or tracing for detailed analysis.

Do not compute aggregate percentiles by averaging percentiles across instances. Histograms/buckets must be merged in the manner supported by your metrics system.

## 20. Instrumentation Cost and Placement

Every `nanoTime` call has a cost. Placing too many measurements inside an ultra-hot loop can alter the workload and create significant overhead.

Measure at meaningful boundaries: requests, tasks, I/O operations, queue waits, or business stages. If detailed per-method profiling is needed, use JFR or a profiler instead of inserting timestamps on every line of code.

Instrumentation should:

- Be toggleable or sampled according to policy.
- Avoid allocating large objects on the hot path.
- Avoid synchronous logging for every measurement.
- Avoid holding shared locks when exporting metrics.
- Avoid unbounded cardinality growth.
- Use bounded buffers or exporters with backpressure handling.

Good measurement must provide enough information for decision-making without significantly altering system behavior.

## 21. Testing Timeout Logic with a Replaceable Ticker

Code calling `System.nanoTime()` directly is difficult to test accurately because real time keeps advancing. You can wrap the time source behind a small interface to inject a fake clock:

```java
public interface Ticker {
    long read();
}

public final class SystemTicker implements Ticker {
    public long read() {
        return System.nanoTime();
    }
}
```

In unit tests, use a fake ticker returning controlled values:

```java
public final class FakeTicker implements Ticker {
    private long nanos;

    public long read() {
        return nanos;
    }

    public void advance(long deltaNanos) {
        nanos += deltaNanos;
    }
}
```

Timeout logic accepts `Ticker` via constructor or method parameter. Tests can advance fake time to verify boundaries, timeouts, and retries without using `Thread.sleep()`.

A fake ticker should test cases where elapsed time equals the exact timeout, is less than the timeout, and is greater than the timeout. If the code supports long durations, add a test simulating `long` wrap-around and ensure comparisons use subtraction rather than absolute timestamp comparisons.

## 22. Common Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using `currentTimeMillis()` to measure duration | Calendar clock can be adjusted | Use `nanoTime()` |
| Treating a `nanoTime` value as a timestamp | Start origin is arbitrary | Use only the difference of two readings |
| Comparing `end >= start` | Can fail when counter wraps around | Compute `end - start` |
| Using `start + timeout` and comparing directly | Deadline addition can overflow | Compare elapsed with timeout |
| Thinking nanosecond means 1-ns precision | Resolution depends on runtime/hardware | Measure long enough and repeat |
| Converting to milliseconds too early | Loses fractional part | Keep nanoseconds until display step |
| Measuring once and concluding | JIT, GC, and scheduler add noise | Warmup, repeat, and use JMH |
| Benchmarking methods without observable output | JIT may eliminate the computation | Use JMH and consume outputs |
| Calling elapsed time CPU time | Duration includes wait time | Use ThreadMXBean/JFR for CPU |
| Comparing `nanoTime` across two JVMs | Origin is not shared across processes | Measure duration within the same JVM |
| Busy spinning to wait for timeout | Consumes CPU and increases load | Use blocking wait APIs with timeout |
| Instrumenting every tiny statement | Overhead distorts results | Place measurements at meaningful boundaries |

## 23. Self-Check Exercises

### Exercise 1. Choosing an API

You need to measure how long a request takes to process within 250 ms. Use `currentTimeMillis()` or `nanoTime()`?

**Answer:** Use `System.nanoTime()` before and after the request and take the difference. `currentTimeMillis()` is for calendar timestamps.

### Exercise 2. Arbitrary origin

Why should you not store the result of `System.nanoTime()` as a record's creation timestamp?

**Answer:** The origin is arbitrary and only has meaning when taking differences within the same JVM. Use wall-clock timestamps for real points in time.

### Exercise 3. Overflow

Why is checking `end >= start` not a good way to verify duration?

**Answer:** The counter can wrap around. Subtracting `end - start` is how the API is designed to compute elapsed time within valid spans.

### Exercise 4. Precision

Does `nanoTime()` returning nanosecond units mean the clock advances every single nanosecond?

**Answer:** No. Representation unit and actual resolution are two different concepts.

### Exercise 5. Timeout

Why should you use `Future.get(timeout, TimeUnit)` instead of polling continuously yourself?

**Answer:** Standard timeout APIs manage waiting and appropriate exceptions, avoiding busy loops and hand-rolled deadline bugs.

### Exercise 6. Benchmark

Why is warmup needed when benchmarking Java?

**Answer:** The JVM performs class loading and JIT compilation; early iterations may not represent steady-state execution.

### Exercise 7. CPU time

Does a request taking 1 second of elapsed time mean the thread used 1 second of CPU?

**Answer:** No. The request may have waited on I/O, locks, queues, or the scheduler. CPU time must be measured separately.

### Exercise 8. Testing timeouts

How can you test timeout logic without relying on `Thread.sleep()`?

**Answer:** Inject a `Ticker` and use a fake ticker to control time in tests.

## 24. Production Checklist

1. Use `System.nanoTime()` for durations and timeouts within the same JVM.
2. Use a separate wall-clock API for timestamps and calendar points in time.
3. Take the difference `end - start`; do not compare absolute `nanoTime` values.
4. Keep nanoseconds until the conversion or display step.
5. Validate that timeouts are non-negative and within business bounds.
6. Prefer standard timeout APIs on `Future`, queues, locks, and conditions.
7. Handle interruption and cancellation per the task's contract.
8. Do not use busy spins to wait for deadlines.
9. Measure at the right request/task/stage boundaries.
10. Separate elapsed time from CPU time.
11. Do not draw benchmark conclusions from a single run.
12. Use JMH for microbenchmarks and configure warmup/measurement/fork appropriately.
13. Collect many samples and examine p95/p99 when analyzing latency.
14. Keep instrumentation overhead and metric cardinality bounded.
15. Test timing logic using a replaceable ticker.
16. Record JDK, JVM flags, CPU quota, and environment when benchmarking.

## 25. References

- [Java SE 26 API — System.nanoTime()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#nanoTime()): API contract and how to use the difference of two readings.
- [Java SE 26 API — TimeUnit](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/TimeUnit.html): unit conversion and timeout parameters.
- [Java SE 26 API — Condition.awaitNanos()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/Condition.html#awaitNanos(long)): waiting on a condition with remaining duration.
- [Java SE 26 API — Future.get(timeout, unit)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html#get(long,java.util.concurrent.TimeUnit)): getting results with a timeout.
- [OpenJDK JMH](https://github.com/openjdk/jmh): harness for JVM microbenchmarks, warmup, and measurement.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/26/jfapi/): observing allocations, threads, GC, and runtime events.

**Key takeaway:** `System.nanoTime()` is for elapsed time, not timestamps. Take the difference of two readings within the same JVM, use subtraction to avoid deadline comparison bugs when the counter wraps around, and prefer standard timeout APIs. For benchmarks, warmup, repetition, and JMH matter more than simply calling `nanoTime` more frequently.
