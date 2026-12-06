# Distinguishing System.nanoTime from Wall-Clock Time

## 1. Context and Goals

When measuring execution time, setting timeouts, or recording timestamps for logs, Java provides two time sources with different purposes:

- **System.currentTimeMillis()** returns the system clock time in milliseconds since the Unix epoch (00:00:00 UTC on January 1, 1970). This is calendar time, suitable for generating timestamps and displaying date and time.
- **System.nanoTime()** returns a value from the runtime's high-resolution monotonic time source. Its origin is not defined relative to the epoch; only the difference between two readings within the same process is meaningful for measuring elapsed intervals.

Both methods return `long`, but they are not interchangeable. Using the calendar clock to measure duration can give wrong results when the system clock is adjusted. Using `nanoTime()` as a timestamp produces a number that cannot be interpreted as a calendar date and time.

`System.nanoTime()` was introduced in Java 5 and remains the standard choice for measuring elapsed time in modern Java. This lesson distinguishes calendar time from monotonic time, how to calculate durations safely, how to build timeouts, and the limitations when benchmarking.

After this lesson, you will be able to:

- Choose the right API for timestamps, durations, and timeouts.
- Understand why `nanoTime()` is not an epoch timestamp.
- Compute time differences via safe subtraction before converting units.
- Avoid bugs when the system clock jumps forward or backward.
- Write timeouts resilient to counter overflow.
- Distinguish the nanosecond unit from the actual precision of the clock.
- Design performance measurements with warm-up and multiple samples.
- Avoid comparing or passing `nanoTime()` values across different JVMs/machines.

## 2. Two Kinds of Time Solve Two Different Problems

| Need | Appropriate API | Reason |
| --- | --- | --- |
| Record when an event occurred | System.currentTimeMillis() | Epoch-referenced value, convertible to date and time. |
| Display date and time to users | Wall-clock-based date/time API | Needs calendar time and display time zone. |
| Measure how long an operation runs | System.nanoTime() | Uses the difference between two readings from a monotonic clock. |
| Measure wait time or timeouts | System.nanoTime() | Not directly affected by calendar clock adjustments. |
| Measure elapsed intervals within the same JVM | System.nanoTime() | Does not require knowing the counter's origin. |
| Synchronize timestamps across systems | Wall-clock timestamps and clock sync mechanisms | `nanoTime()` is not a shared time reference across machines. |

You can remember it briefly:

- **Wall clock** answers: "What time did the event happen?"
- **Monotonic clock** answers: "How long has elapsed?"

Do not use `currentTimeMillis()` to measure durations just because its output is easy to read. Do not use `nanoTime()` to generate date and time just because its unit is smaller.

## 3. currentTimeMillis(): The Calendar Clock

`System.currentTimeMillis()` returns the number of milliseconds since the Unix epoch:

~~~java
long timestampMillis = System.currentTimeMillis();
System.out.println("Epoch milliseconds: " + timestampMillis);
~~~

This value is an absolute epoch timestamp, not local time. A time zone is only applied when formatting the timestamp into a date/time string for display.

Example:

~~~java
import java.text.SimpleDateFormat;
import java.util.Date;

long eventTime = System.currentTimeMillis();
Date date = new Date(eventTime);
SimpleDateFormat formatter =
        new SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS");

System.out.println(formatter.format(date));
~~~

This example uses APIs present in Java 5 to illustrate display formatting. `SimpleDateFormat` is stateful and not thread-safe; if used in multithreaded applications, create a separate formatter per thread/request or synchronize its usage. In modern Java, you can use `java.time` (from Java 8) with `Instant` and `DateTimeFormatter`; those are APIs added after Java 5.

### 3.1. The Wall Clock Can Change

`currentTimeMillis()` relies on the system clock. Its value can jump forward or backward due to:

- Time synchronization via NTP or similar services.
- An administrator adjusting the clock.
- A virtual machine or runtime environment adjusting the clock.
- Hardware clock or operating system drift corrections.

For example, an application reads `currentTimeMillis()` at the start, and then the system clock is stepped backward by 5 seconds. The later reading may be smaller than the first, making the subtracted duration negative even though the operation actually moved forward in time.

Conversely, if the clock is stepped forward, the measurement may be larger than the actual elapsed time. Therefore, the wall clock is not an appropriate choice for measuring elapsed time.

### 3.2. Timestamps Do Not Carry a Time Zone

`currentTimeMillis()` represents a point in time in epoch milliseconds. It does not contain a timezone or display format. Two machines in two different time zones can still represent the exact same epoch timestamp; differences appear only when converting to local time.

When storing timestamps, store a uniform point-in-time value such as epoch milliseconds or a standard UTC format. Apply time zones only when displaying to users or processing calendar rules.

## 4. nanoTime(): The Monotonic Time Source

`System.nanoTime()` returns the value of the highest-resolution time source the JVM uses to measure elapsed time:

~~~java
long start = System.nanoTime();

doWork();

long elapsed = System.nanoTime() - start;
System.out.println("Elapsed (ns): " + elapsed);
~~~

The origin of `nanoTime()` is arbitrary. It is not January 1, 1970, not the JVM startup time, and has no meaning for direct conversion to calendar date and time. Its value can be negative; never assume a single reading is always greater than 0.

What matters is the difference between two readings:

~~~java
long start = System.nanoTime();
// Thực hiện công việc
long elapsedNanos = System.nanoTime() - start;
~~~

This subtraction yields the duration elapsed according to the monotonic clock, provided the measured span is smaller than the representation limit of a `long` difference (approximately 292 years). For typical timeouts and benchmarks, this condition is satisfied.

### 4.1. Nanosecond Units Do Not Mean One-Nanosecond Accuracy

The API name and returned unit are nanoseconds, but that does not guarantee the clock has an actual resolution or accuracy of one nanosecond. Resolution depends on the operating system, hardware, JVM, and virtualization environment.

For example, multiple consecutive readings may return the same value, or the value may only advance in steps larger than one nanosecond. The API allows expressing results in nanoseconds, but does not promise measurement accuracy down to each individual nanosecond.

Distinguish:

- **Unit:** how the result is expressed, here nanoseconds.
- **Resolution:** the smallest step the clock can distinguish in that environment.
- **Accuracy:** how close it is to true elapsed time.

Do not infer resolution or accuracy from the unit name alone.

## 5. Wrong Example: Using currentTimeMillis to Measure Duration

The following snippet can produce wrong results when the wall clock is adjusted:

~~~java
long start = System.currentTimeMillis();

doWork();

long elapsedMillis = System.currentTimeMillis() - start;
~~~

The problem is not in subtracting milliseconds, but in the clock source being able to jump forward/backward. The measurement can become negative or spike abruptly even though the operation had no corresponding behavior.

For durations, use:

~~~java
long start = System.nanoTime();

doWork();

long elapsedNanos = System.nanoTime() - start;
long elapsedMillis = elapsedNanos / 1000000L;
~~~

Convert to milliseconds only after computing the nanosecond difference. If you divide two individual `nanoTime()` readings first and then subtract, division can lose fractional parts and introduce larger error.

## 6. Converting Units with TimeUnit

Java 5 provides `java.util.concurrent.TimeUnit` to convert units and make code more readable:

~~~java
import java.util.concurrent.TimeUnit;

long elapsedNanos = System.nanoTime() - start;
long elapsedMillis =
        TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

System.out.println("Elapsed ms: " + elapsedMillis);
~~~

Commonly used units:

| Unit | Constant |
| --- | --- |
| Nanosecond | TimeUnit.NANOSECONDS |
| Microsecond | TimeUnit.MICROSECONDS |
| Millisecond | TimeUnit.MILLISECONDS |
| Second | TimeUnit.SECONDS |
| Minute | TimeUnit.MINUTES |

`TimeUnit` makes units explicit on both sides of the conversion. Conversions to larger units normally truncate fractional parts; for example, 1,500,000 nanoseconds converted to milliseconds yields 1 millisecond.

Do not confuse unit conversion with increasing precision. If the clock only resolves in microsecond steps, converting the result to nanoseconds creates no additional timing information.

## 7. Measuring an Operation and Reporting Results

A simple measurement pattern:

~~~java
long start = System.nanoTime();
long result = calculate();
long elapsed = System.nanoTime() - start;

System.out.println("Result: " + result);
System.out.println("Elapsed ns: " + elapsed);
~~~

In real applications, separate measurement from business logic:

~~~java
public long measureOperation() {
    long start = System.nanoTime();
    performOperation();
    return System.nanoTime() - start;
}
~~~

Include units explicitly in variable and metric names, such as `elapsedNanos`, `durationMillis`, or `timeoutNanos`. Avoid ambiguous names like `time` or `duration` if the system uses multiple units.

### 7.1. Avoid Measuring Out-of-Scope Work by Mistake

Place start and end points around the exact portion to measure. If generating input data, opening files, or connecting to a database is outside the benchmark target, perform those before the start point. If the goal is measuring an entire end-to-end request, those steps may be in scope and should remain included.

Do not add logging, string formatting, or file writes inside the measured region if they are not part of the workload being evaluated. Such side operations can dominate the result of very short tasks.

## 8. Writing Safe Timeouts with nanoTime

A common approach is recording the start time and comparing the elapsed difference against the timeout:

~~~java
long timeoutNanos = TimeUnit.MILLISECONDS.toNanos(500);
long start = System.nanoTime();

while (!conditionSatisfied()) {
    if (System.nanoTime() - start >= timeoutNanos) {
        throw new RuntimeException("Operation timed out");
    }

    doSmallStep();
}
~~~

Comparing `now - start >= timeout` is safer than computing an absolute deadline and checking `now >= deadline`. The `nanoTime()` counter can overflow across the `long` boundary; elapsed subtraction still yields the right result when the measured span is less than roughly half the `long` range.

In production code, validate that timeouts are non-negative and cap timeouts well below `Long.MAX_VALUE` nanoseconds. Practical timeouts such as milliseconds, seconds, or minutes are very far from this limit.

### 8.1. Reusable Timeout Checking Helper

~~~java
public final class Deadline {
    private final long startNanos;
    private final long timeoutNanos;

    public Deadline(long timeout, TimeUnit unit) {
        if (timeout < 0) {
            throw new IllegalArgumentException("timeout must be non-negative");
        }
        if (unit == null) {
            throw new IllegalArgumentException("unit is required");
        }
        long converted = unit.toNanos(timeout);
        if (converted == Long.MAX_VALUE) {
            throw new IllegalArgumentException("timeout is too large");
        }
        this.startNanos = System.nanoTime();
        this.timeoutNanos = converted;
    }

    public boolean isExpired() {
        return System.nanoTime() - startNanos >= timeoutNanos;
    }
}
~~~

This example illustrates how to encapsulate a timeout. In real applications, verify `unit` is non-null and clearly define the semantics of a 0 timeout. `TimeUnit` saturates when converting excessively large values; if an application accepts unbounded input values, validate and enforce business limits before creating a deadline.

Do not use `currentTimeMillis()` for internal timeouts because system clock adjustments can cause timeouts to expire too early or too late.

## 9. Avoiding Overflow Bugs When Measuring Duration

`nanoTime()` returns `long`; values advance over time and can eventually wrap around the representation range. Do not write:

~~~java
long deadline = System.nanoTime() + timeoutNanos;
if (System.nanoTime() >= deadline) {
    // ...
}
~~~

Comparing directly against a deadline can fail when the addition or counter crosses the `long` boundary.

Prefer:

~~~java
long start = System.nanoTime();

// ...

if (System.nanoTime() - start >= timeoutNanos) {
    // Timeout đã hết.
}
~~~

This subtraction remains accurate across counter overflow if the measured span is smaller than 2^63 nanoseconds. 2^63 nanoseconds equals roughly 292 years; an application timeout should be vastly shorter than this limit.

Do not use this subtraction to compare two values coming from two different clock sources or two unrelated JVM runs.

## 10. nanoTime Is Not CPU Time

`nanoTime()` measures elapsed (elapsed/wall duration) time between two points. During that interval, the thread may be:

- Running on the CPU.
- Paused by the scheduler.
- Waiting on a lock or I/O.
- Delayed by GC or other system activity.
- Waiting for another thread to complete work.

Therefore, elapsed time does not equal the CPU time a thread actually consumed. If the question is "how much CPU did the thread use?", you need a separate CPU-time source, such as `ThreadMXBean` when the VM supports thread CPU-time monitoring. This is a different metric and also requires checking capability before use.

For user-facing latency, elapsed time is usually the quantity to measure. For CPU analysis, combine CPU profiling or thread CPU-time metrics; do not infer CPU utilization from `nanoTime()`.

## 11. Benchmarking Requires More Than a Pair of nanoTime Calls

`nanoTime()` is the right clock for measuring duration, but calling the API properly is not enough to make a reliable benchmark. Single-run results can be affected by:

- JIT compilation and warm-up.
- Class loading and lazy initialization.
- Garbage collection.
- Scheduler, context switches, and other processes.
- CPU caches, data caches, and system state.
- Compiler optimizations such as dead-code elimination.
- Overhead of the measurement harness itself.

A sound measurement typically:

1. Runs warm-up so the JVM has a chance to load classes and compile frequently used code.
2. Performs multiple iterations and multiple forks/processes as needed.
3. Ensures results are consumed to avoid dead-code elimination.
4. Measures the workload separately without mixing unrelated setup.
5. Reports distributions or percentiles rather than a single average number.
6. Keeps the environment and configuration identical when comparing.

In modern Java, JMH is the dedicated benchmarking tool generally preferred for microbenchmarks. JMH is not part of Java 5; it is an external tool for projects running on an appropriate JDK. Do not write a short `nanoTime()` loop yourself and conclude one method is faster from a single run.

## 12. Sampling Multiple Times

Simple example recording multiple duration samples:

~~~java
int iterations = 1000;
long totalNanos = 0L;

for (int i = 0; i < iterations; i++) {
    long start = System.nanoTime();
    performOperation();
    long elapsed = System.nanoTime() - start;
    totalNanos += elapsed;
}

double averageNanos =
        (double) totalNanos / (double) iterations;
System.out.println("Average ns: " + averageNanos);
~~~

This only illustrates computing an average, not a complete benchmark. The total duration can overflow `long` if the iteration count or durations are very large; when large-scale measurement is needed, record individual samples or use an overflow-checked accumulator. Averages also obscure outliers and dispersion, so they should not be the sole statistic.

If `performOperation()` returns a result, consume that result appropriately. If the JVM can prove the result is unused, it may optimize the work out of the measured region.

## 13. Do Not Pass nanoTime Across System Boundaries

Do not store `nanoTime()` values as timestamps in a database or send them to another service for comparison:

- Its origin is arbitrary, not an epoch.
- There is no contract for comparing values across machines.
- There is no contract for reusing values across different JVM restarts.
- An absolute value cannot be converted into date and time.

If you need to measure processing time across multiple services, each service can measure its internal duration with a monotonic clock and send durations with explicit units. If you need to correlate events on a distributed timeline, use wall-clock timestamps with time synchronization while accounting for clock skew; tracing systems typically combine event timestamps with durations/spans recorded in each process.

## 14. Testing Time-Dependent Code

Code calling `System.nanoTime()` directly is often hard to test accurately for exact timeout cases. You can wrap the monotonic clock source behind a small interface:

~~~java
public interface NanoTicker {
    long read();
}

public final class SystemNanoTicker implements NanoTicker {
    public long read() {
        return System.nanoTime();
    }
}
~~~

In production, inject `SystemNanoTicker`. In unit tests, inject a fake implementation returning predetermined values to verify:

- Timeout has not expired yet.
- Exactly hitting the timeout threshold.
- Counter crossing the `long` boundary.
- Timeout equal to 0.
- Negative timeout input rejected.

Do not rely on `Thread.sleep()` as the sole way to test exact timeouts; sleep can run longer than requested due to the scheduler. For logic tests, a fake clock provides deterministic time control without real waiting.

For wall clocks in Java 8 and above, `java.time.Clock` can be injected to test timestamps and dates. The `Clock` API does not exist in Java 5; for Java 5 sources, you can create a separate abstraction for the wall clock if needed.

## 15. Common Mistakes

| False assumption | Reality |
| --- | --- |
| `nanoTime()` is nanoseconds since epoch. | Origin is arbitrary; only the difference between two readings is meaningful. |
| `nanoTime()` always returns a positive number. | Do not assume the sign of the absolute value. |
| Nanosecond unit guarantees 1-ns precision. | Resolution and accuracy depend on the platform/runtime. |
| `currentTimeMillis()` is suitable for measuring timeouts. | Wall clock can be stepped forward/backward; use a monotonic clock. |
| `nanoTime()` is suitable for recording log timestamps. | Cannot convert absolute values to date/time; use a wall clock. |
| Each `nanoTime()` reading should be converted to milliseconds before subtracting. | Subtract first, convert units afterward to avoid losing fractional parts. |
| You can compare `now >= start + timeout`. | Adding and comparing an absolute deadline can fail on overflow; compare `now - start`. |
| Elapsed time is CPU time. | Elapsed time includes waiting time and scheduler pauses. |
| One run is enough to conclude a benchmark. | Warm-up, multiple samples, dead-code elimination control, and noise control are needed. |
| `nanoTime()` values from two JVMs can be compared. | Origin is not a cross-process time reference; do not compare absolute values. |
| `Thread.sleep()` always sleeps for the exact number of milliseconds. | The scheduler and OS can make actual sleep duration longer. |

## 16. Self-Check Exercises

**Question 1.** Which API is appropriate for recording an event timestamp?

**Answer:** `System.currentTimeMillis()` because it returns epoch milliseconds that can be converted to date and time.

**Question 2.** Which API is appropriate for measuring a method's execution time?

**Answer:** `System.nanoTime()`, taking the difference between start and end times.

**Question 3.** Can a `nanoTime()` value be converted directly into a calendar date and time?

**Answer:** No. Its origin is arbitrary and is not an epoch.

**Question 4.** Why can `currentTimeMillis()` make timeouts inaccurate?

**Answer:** The system clock can be adjusted forward or backward while the operation is running.

**Question 5.** Why should two `nanoTime()` values be subtracted before converting units?

**Answer:** To preserve fractional nanoseconds and avoid rounding errors on each individual timestamp before subtraction.

**Question 6.** Which timeout comparison is safer when the counter overflows?

**Answer:** Checking `System.nanoTime() - start >= timeoutNanos`, with timeouts smaller than 2^63 nanoseconds.

**Question 7.** Does `nanoTime()` measure a thread's CPU time or elapsed time?

**Answer:** Elapsed time. The thread may be running, waiting on I/O, waiting on locks, or paused by the scheduler during that span.

**Question 8.** Does returning values in nanoseconds guarantee the clock is accurate to every single nanosecond?

**Answer:** No. The representation unit is distinct from actual resolution and accuracy.

## Key Takeaways

`currentTimeMillis()` is for epoch-based timestamps and displaying calendar dates and times; because this clock can be adjusted, it is unsuitable for measuring durations. `nanoTime()` is for elapsed time and timeouts; its origin is arbitrary, and only the difference between two readings has meaning. Compute the difference first, then convert units with `TimeUnit`. Write timeouts using `now - start >= timeout`, avoiding overflow-prone absolute deadlines. Nanosecond units do not guarantee one-nanosecond resolution; benchmarks require warm-up, multiple samples, and noise control. Do not store or compare absolute `nanoTime()` values across different JVMs or machines.

### References

- [Java SE API — System.nanoTime()](https://docs.oracle.com/javase/8/docs/api/java/lang/System.html#nanoTime--): monotonic time source, arbitrary origin, and computing differences.
- [Java SE API — System.currentTimeMillis()](https://docs.oracle.com/javase/8/docs/api/java/lang/System.html#currentTimeMillis--): epoch milliseconds and wall-clock timestamps.
- [Java SE API — TimeUnit](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/TimeUnit.html): time unit conversions.
- [OpenJDK JMH](https://openjdk.org/projects/code-tools/jmh/): dedicated Java benchmarking tool for modern Java.
