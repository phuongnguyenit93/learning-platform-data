# Nanosecond Precision vs. Actual Timer Resolution

Java provides `System.nanoTime()` to measure elapsed time intervals. The return value is expressed in nanoseconds, yet that does not mean the machine's clock changes every single nanosecond or that every measurement is accurate to that level. Actual resolution depends on the JVM, operating system, hardware, and runtime environment.

The key when using this API is distinguishing **representation unit**, **resolution**, **accuracy**, and **observed execution time**. A measurement with nanosecond units can still advance in microsecond or millisecond steps; the measurement call itself also consumes time and is subject to scheduling, JIT, GC, and system load.

`System.nanoTime()` has existed since Java 5 and remains the standard choice for measuring elapsed time in modern Java. Use it for durations, timeouts, and wait intervals; use a calendar clock such as `System.currentTimeMillis()` or `java.time.Instant` for timestamps tied to actual date and time.

## 1. Nanosecond Is a Unit, Not a Resolution Guarantee

One second consists of smaller units:

| Unit | Symbol | Conversion |
| --- | --- | ---: |
| Second | s | 1 s |
| Millisecond | ms | 1,000,000 ns |
| Microsecond | µs | 1,000 ns |
| Nanosecond | ns | 1 ns |

In terms of units:

\[
1\text{ s} = 10^3\text{ ms} = 10^6\text{ µs} = 10^9\text{ ns}
\]

`System.nanoTime()` returns a `long` in nanoseconds. The API states this is the JVM's high-resolution time source; it does not guarantee every read increments by exactly 1 ns. On one runtime, multiple consecutive calls may return the same value; on another runtime, values may jump in steps of tens, hundreds, or more nanoseconds.

For example, if two reads are 80 ns apart according to the returned values, you cannot conclude the work in between always took exactly 80 ns. The result is merely the difference from the clock source provided by the JVM at the two read instants, within the resolution and overhead limits of the environment.

**Unit of measurement** tells you how to interpret the number. **Resolution** tells you the smallest observable change. These two concepts are not identical.

## 2. Distinguishing Resolution, Accuracy, and Overhead

When evaluating time measurements, separate these factors:

| Concept | Practical meaning | Example impact |
| --- | --- | --- |
| Unit | The unit the API uses to represent the result | `nanoTime()` returns nanoseconds |
| Resolution | The smallest step the clock source can express | Clock only updates every few hundred nanoseconds |
| Accuracy | Closeness to the true duration being measured | Clock source, platform drift, and calibration |
| Call overhead | Time consumed by the clock-reading operation itself | The measurement call can be large relative to tiny code |
| Scheduling latency | Time a thread waits to be scheduled onto a CPU | Thread is preempted or machine is under heavy load |
| Jitter | Variance across similar measurements | GC, JIT compilation, CPU frequency, and I/O |

A timer can return nanosecond figures while having much coarser resolution. A measurement with good resolution can still suffer noise from scheduling or background work. Therefore, do not use the number of decimal digits or trailing zeros in a result to infer accuracy.

Java provides no portable API to query the exact physical resolution of `System.nanoTime()` across all JVMs. You can observe step deltas between reads in a specific environment, but such a test describes only the runtime/machine being tested and creates no guarantee for another run.

## 3. nanoTime and currentTimeMillis Serve Different Purposes

Two commonly confused APIs:

| API | Time type | Used for |
| --- | --- | --- |
| `System.nanoTime()` | Monotonic clock for measuring durations | Benchmarks, timeouts, relative deadlines, latency |
| `System.currentTimeMillis()` | Wall clock, milliseconds since Unix epoch | Log timestamps, creation/update times, system integration |

`currentTimeMillis()` represents a calendar point in time. The system clock can be adjusted by time synchronization, administrators, or virtualization environments; therefore, the difference of two reads is not the best choice for measuring elapsed time.

`nanoTime()` has an arbitrary origin, not the Unix epoch. Values can be negative and have no meaning as calendar date/time. Only the difference between two values read within the same JVM instance is meaningful:

```java
long start = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - start;

System.out.println("Elapsed ns: " + elapsedNanos);
```

Do not record `nanoTime()` as a timestamp, do not convert it directly into date/time, and do not compare absolute values across two machines or two JVM restarts. If you need log timestamps, record `Instant.now()` on Java 8+ or `currentTimeMillis()` on a Java 5 baseline; if you need duration, measure with `nanoTime()`.

## 4. Proper Elapsed-Time Measurement Pattern

The basic pattern always takes the difference between two readings:

```java
long startedAt = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - startedAt;
long elapsedMicros =
        TimeUnit.NANOSECONDS.toMicros(elapsedNanos);

System.out.println("Elapsed: " + elapsedMicros + " microseconds");
```

Principles:

- Capture the start point right before the segment to measure.
- Capture the end point after the segment completes.
- Use subtraction `end - start`; do not interpret individual values as timestamps.
- Keep results in `long` to avoid 32-bit limits.
- Convert units only at the display step or when a target API requires another unit.

Do not convert individual `nanoTime()` readings to milliseconds before subtracting. That conversion can discard fractional parts and cause a very short segment to display as 0 ms.

## 5. Why Subtraction Still Works When Long Overflows

`nanoTime()` values use signed `long` and the time source can wrap around after a very long period. Do not rely on the end value always being numerically greater than the start value.

The proper idiom is:

```java
long start = System.nanoTime();
performOperation();
long elapsed = System.nanoTime() - start;
```

This subtraction still produces the right result for measured intervals shorter than \(2^{63}\) nanoseconds, equivalent to roughly 292 years. This is a very large practical limit for a single elapsed-time measurement.

Avoid checking:

```java
if (end >= start) {
    long elapsed = end - start;
}
```

The `end >= start` condition is unnecessary and can fail when the counter wraps around. Also avoid adding a timeout to the start time and comparing absolutely in an overflow-prone manner. Compute elapsed duration by subtraction.

## 6. TimeUnit and Unit Conversions

`java.util.concurrent.TimeUnit` has existed since Java 5 and provides standard units:

- `NANOSECONDS`
- `MICROSECONDS`
- `MILLISECONDS`
- `SECONDS`
- `MINUTES`
- `HOURS`
- `DAYS`

Common methods:

| Method | Meaning |
| --- | --- |
| `toNanos(value)` | Convert value to nanoseconds |
| `toMicros(value)` | Convert value to microseconds |
| `toMillis(value)` | Convert value to milliseconds |
| `toSeconds(value)` | Convert value to seconds |
| `convert(value, sourceUnit)` | Convert from another TimeUnit |

Example:

```java
long timeoutNanos = TimeUnit.SECONDS.toNanos(3L);
long elapsedNanos = 1250000L;

long elapsedMillis =
        TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

System.out.println(timeoutNanos); // 3 giây theo đơn vị ns
System.out.println(elapsedMillis); // 1 ms
```

When converting from a smaller unit to a larger unit, fractional parts are truncated by integer division. For example, `999999` nanoseconds converted to milliseconds becomes `0`. This does not mean the code took 0 time; it only means less than one millisecond elapsed.

`TimeUnit` conversions saturate when the result exceeds the `long` range: results clamp at `Long.MAX_VALUE` or `Long.MIN_VALUE` instead of wrapping to the opposite sign. Nevertheless, applications must still choose reasonable units and timeout bounds; a saturated value does not accurately represent the original duration.

## 7. Comparing Durations Without Losing Resolution

If the goal is checking whether an operation took less than a threshold, keep nanoseconds in the comparison:

```java
long startedAt = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - startedAt;

long budgetNanos = TimeUnit.MILLISECONDS.toNanos(5L);
if (elapsedNanos > budgetNanos) {
    System.out.println("Operation exceeded 5 ms");
}
```

Convert to milliseconds or seconds only when displaying to operators. Do not convert to milliseconds before comparison if the threshold may be below one millisecond.

At the same time, do not over-interpret results. If clock resolution is coarser than the threshold being measured, the measurement cannot reliably distinguish cases right at the threshold. When evaluating performance, measure multiple times, use representative workloads, and inspect the distribution rather than concluding from a single sample.

## 8. Using nanoTime for Timeouts and Relative Deadlines

A timeout is a relative duration. Do not rely on the wall clock because system time adjustments can move deadlines forward/backward unexpectedly.

Remaining-time calculation pattern:

```java
long timeoutNanos = TimeUnit.SECONDS.toNanos(2L);
long startedAt = System.nanoTime();

while (!conditionSatisfied()) {
    long elapsed = System.nanoTime() - startedAt;
    long remaining = timeoutNanos - elapsed;

    if (remaining <= 0L) {
        throw new TimeoutException("Operation timed out");
    }

    waitForProgress(remaining);
}
```

`waitForProgress()` is the wait step matching the application's synchronization mechanism. The loop must recompute remaining time after every wakeup, because the thread can wake up early, be interrupted, or find the condition still unsatisfied.

For `Condition`, Java 5 provides `awaitNanos()`:

```java
lock.lock();
try {
    long remaining = TimeUnit.SECONDS.toNanos(2L);
    while (!conditionSatisfied()) {
        if (remaining <= 0L) {
            return false;
        }
        remaining = condition.awaitNanos(remaining);
    }
    return true;
} finally {
    lock.unlock();
}
```

`awaitNanos()` returns an estimate of remaining nanoseconds upon wakeup. A condition-checking loop is still required because condition waits can wake up spuriously or wake up when the business condition is still false.

Current synchronization APIs such as `Future.get(timeout, unit)`, `BlockingQueue.poll(timeout, unit)`, `Lock.tryLock(timeout, unit)`, and `Condition.awaitNanos()` accept timeouts with units. They spare code from manually converting to milliseconds while preserving relative-timeout semantics.

## 9. Nanoseconds in Sleep and Park Do Not Mean Waking Up on Time

Several APIs accept nanosecond parameters:

- `Thread.sleep(long millis, int nanos)`
- `Object.wait(long timeoutMillis, int nanos)`
- `LockSupport.parkNanos(long nanos)`
- `Condition.awaitNanos(long nanos)`

The nanosecond parameter specifies a requested duration or wait limit. It does not force the operating system to wake the thread at that exact nanosecond. Threads can wake late due to the scheduler, CPU load, timer resolution, GC pauses, or contention.

`parkNanos()` can also return due to `unpark`, interruption, or unexpected wakeups. Always place it inside a condition-checking loop and recompute remaining time from `nanoTime()`.

Do not use `sleep(1)` or `parkNanos(1)` as a way to create an exact 1-millisecond or 1-nanosecond delay. If the application needs deadlines, use relative timeouts and accept that scheduling latency may cause an operation to complete later than the deadline.

## 10. Resolution Depends on Runtime and Platform

Time sources can depend on:

- JDK/JVM vendor and runtime version.
- Operating system and timer APIs used by the JVM.
- Hardware counters and how the system synchronizes CPU cores.
- Virtual machines, containers, hypervisors, or cloud environments.
- Power-saving policies and CPU frequency scaling.
- System load and background activity.

Therefore, two machines running the same Java version can exhibit different timer characteristics. Even the same machine after changing the kernel, JDK, or virtualization settings can have different resolution/overhead.

Do not hard-code claims like "nanoTime is always accurate to 1 ns" or "each call takes X ns". If you need to know the characteristics in production, measure/observe on the exact target runtime and record environment details alongside; observed results are not Java API guarantees.

## 11. Measuring Very Short Code Segments

When the code segment being measured is shorter than or close to timer resolution, a single measurement is easily dominated by quantization and overhead:

```java
long start = System.nanoTime();
int result = smallCalculation();
long elapsed = System.nanoTime() - start;

System.out.println(result + " in " + elapsed + " ns");
```

If `elapsed` is 0 or looks tiny, do not conclude the operation takes no time. The delta may be smaller than observable resolution, or the measurement may have been affected by JIT optimization.

For micro-measurements:

1. Measure many times rather than relying on a single invocation.
2. Separate warmup from measurement so the JIT has time to compile hot code.
3. Prevent dead-code elimination by legitimately consuming the result.
4. Use multiple forks to avoid conclusions tied to one JVM process.
5. Record distributions, outliers, and the execution environment.
6. Avoid running benchmarks alongside other heavy workloads on the test machine.

Do not write your own `nanoTime()` loop and treat the average as a reliable benchmark. Hand-written loops can measure harness overhead, be folded/optimized by the JIT, or be skewed by GC.

## 12. Modern Java Benchmarking with JMH

For comparable JVM benchmarks, JMH (Java Microbenchmark Harness) is the dedicated tool widely used in the OpenJDK ecosystem. JMH is not part of Java SE and requires a separate dependency, yet it fits modern Java performance measurement far better than hand-rolled loops.

A minimal benchmark:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Param;

@State(Scope.Thread)
public class CalculationBenchmark {

    @Param({"37", "41"})
    public int left;

    @Param({"41", "37"})
    public int right;

    @Benchmark
    public int calculate() {
        return left * right;
    }
}
```

In real projects, configure JMH with appropriate warmup, measurement, fork, mode, and output settings. For results worth keeping, record JDK, CPU, OS, flags, benchmark parameters, and code version.

JMH generally manages timing using the harness's appropriate clock. Benchmark authors do not need to wrap each operation in two `nanoTime()` calls when using JMH. Read the JMH documentation and avoid interpreting benchmark scores directly as production latency if the benchmark workload differs from real workloads.

## 13. Use Wall Clock for Timestamps, nanoTime for Durations

A system typically needs both points in time and durations:

| Need | Appropriate API |
| --- | --- |
| Record when a request arrived | `Instant.now()` on Java 8+, or `currentTimeMillis()` |
| Measure request processing time inside one JVM | `System.nanoTime()` |
| Set wait timeouts on locks or futures | Timed APIs with `TimeUnit` |
| Store business timestamps in a database | Timestamp/Instant per data contract |
| Compute latency of a processing stage | Difference of two `nanoTime()` readings |

Example combining timestamps and duration in modern Java:

```java
Instant receivedAt = Instant.now();
long startedAt = System.nanoTime();

processRequest();

long durationNanos = System.nanoTime() - startedAt;
Instant completedAt = Instant.now();

logRequest(receivedAt, completedAt, durationNanos);
```

`Instant` belongs to `java.time`, available since Java 8; this example is for modern code, not source required to compile on Java 5. On a Java 5 baseline, you can use `System.currentTimeMillis()` for timestamps and `System.nanoTime()` for elapsed durations.

Do not subtract two `nanoTime()` values obtained on two different machines. The origin of a monotonic clock is not a shared epoch. In distributed systems, transmit calendar-clock timestamps and use appropriate tracing/telemetry to analyze cross-service latency, while accounting for clock skew across hosts.

## 14. Recording and Presenting Measurements

To make measurements useful for operations:

- Include units directly in metric names or metadata, e.g. `request.duration` with unit `nanoseconds`.
- Convert units at the presentation layer without losing resolution during calculations.
- Use histograms/percentiles to monitor p50, p95, and p99 instead of recording only averages.
- Tag metrics with operation, application version, and environment.
- Do not log every tiny measurement on hot paths if logging creates significant overhead.
- Separate I/O wait time, CPU time, and queue time if you need to pinpoint latency causes.

When exporting milliseconds, you can round for readability, but do not use rounded values for timeout or SLO decisions. Keep raw values and explicit conversion conventions.

## 15. Common Mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Thinking nanosecond unit means 1-ns resolution | Draws false precision conclusions | Distinguish unit from resolution and accuracy |
| Using `currentTimeMillis()` to measure latency | Calendar clock can be adjusted | Use the difference of two `nanoTime()` readings |
| Treating `nanoTime()` values as timestamps | Logs lack an epoch and cannot compare across machines | Use wall-clock/Instant for points in time |
| Comparing `end >= start` | Wrong when counter wraps around | Use `end - start` for real spans |
| Converting to milliseconds before subtracting | Loses sub-millisecond durations | Subtract in nanoseconds, then convert units |
| Dividing duration by 1,000,000 without checking types | May accidentally perform integer division | Keep `long`, choose floating-point when decimals are needed |
| Treating a 0 ns result as zero-cost work | Ignores resolution limits and overhead | Measure batches, repeat runs, and use a benchmark harness |
| Calling `sleep(1)` to wait exactly 1 ms | Thread may wake up late | Use timeouts/deadlines and accept scheduler latency |
| Calling `parkNanos()` once and assuming condition holds | Misses spurious wakeups or interrupts | Check the condition in a loop |
| Writing hand-rolled microbenchmarks with simple loops | JIT/GC/dead-code elimination skew results | Use JMH and configure warmup/fork/measurement |
| Comparing `nanoTime()` across two JVMs | Monotonic clock origin is not shared | Only take differences within the same JVM instance |
| Hard-coding a machine's timer resolution | Breaks when JDK/OS/VM changes | Observe the target environment and do not treat as an API guarantee |

## 16. Hands-On Exercises

### Exercise 1 — Unit and resolution

`System.nanoTime()` returns values in nanoseconds. Does that guarantee every read increases by exactly 1 ns?

**Answer:** no. Nanosecond is the representation unit; actual resolution depends on the JVM and platform.

### Exercise 2 — Choosing a clock

To measure request processing time inside a JVM, should you use `currentTimeMillis()` or `nanoTime()`?

**Answer:** use `nanoTime()` to measure elapsed duration. Use a wall clock such as `Instant` or `currentTimeMillis()` to record when the request occurred.

### Exercise 3 — Origin of nanoTime

Can a `nanoTime()` result be converted directly into a UTC date and time?

**Answer:** no. Its origin is arbitrary, and only the difference between two readings within the same JVM instance is meaningful.

### Exercise 4 — Safe subtraction

Why should you compute `end - start` instead of checking `end >= start`?

**Answer:** subtraction is the idiom designed to handle counter wrap-around for spans smaller than the `long` limit; absolute comparisons can be wrong.

### Exercise 5 — TimeUnit conversion

What does `TimeUnit.NANOSECONDS.toMillis(999999L)` return?

**Answer:** `0`, because converting to milliseconds truncates the fractional part. The duration is not zero.

### Exercise 6 — Timeout

Why does a condition wait loop need to recompute remaining time after each wakeup?

**Answer:** threads can wake up spuriously, be interrupted, or find the condition not yet satisfied; recomputing from `nanoTime()` prevents exceeding the timeout across waits.

### Exercise 7 — Sleep

Does `parkNanos(1)` guarantee the thread resumes after exactly 1 ns?

**Answer:** no. Scheduler, timer resolution, interrupts, and `unpark` can make the resume time differ from what was requested.

### Exercise 8 — Benchmark

Why shouldn't you draw performance conclusions from a single `nanoTime()` measurement around a very short method?

**Answer:** timer resolution/overhead, JIT, GC, and scheduling can exceed the time being measured. Use JMH, warmup, multiple forks, and multiple samples.

## Key Takeaways

- `System.nanoTime()` has existed since Java 5 and is used for measuring elapsed time; nanosecond units do not guarantee 1-ns resolution.
- Only the difference between two readings in the same JVM instance is meaningful; the origin can be arbitrary and values can be negative.
- Use `end - start`; do not rely on `end >= start` because the counter can wrap around.
- `currentTimeMillis()`/`Instant` are for timestamps; `nanoTime()` is for durations and timeouts.
- `TimeUnit` has existed since Java 5, helping convert and pass timeouts with clear units; converting to larger units can truncate fractional parts.
- Sleep, park, and timed waits accepting nanoseconds do not mean the scheduler wakes threads with nanosecond precision.
- Measuring short code requires multiple samples and controlling JIT/GC/scheduling; JVM benchmarks should use JMH.
- Do not compare `nanoTime` values across processes or hosts; use calendar clocks and appropriate tracing for distributed systems.
- Record metric units explicitly, preserve resolution during calculations, and round only when presenting results.
