# Measuring Execution Time with a Monotonic Clock in Java

## 1. The Problem: "How Long Did It Take?" Differs from "What Time Did It Happen?"

Within **Time Intervals**, the question of **measuring execution time using a monotonic clock** (*monotonic elapsed-time clock*) is vital because software must measure request latency, algorithm runtime, timeout waits, task progress, and I/O call latency. Not every clock in Java is suited for this task.

Two questions have fundamentally different natures:

1. **When did an event occur?** You need a UTC-timeline timestamp for logging, API payloads, or database storage. Use `Instant.now()`, `Clock`, or `System.currentTimeMillis()` when an API specifically requires epoch milliseconds.
2. **How much elapsed time did a task spend?** You need the difference between two readings of a stable elapsed-time source. In Java, use **`System.nanoTime()`**.

`System.nanoTime()` has been in Java since before Java 8 and **is not obsolete**. It remains the direct approach recommended in current JDK documentation for measuring elapsed time within a single JVM. On most systems, the JVM uses a time source with monotonic properties suited for measuring time intervals, rather than a civil wall-clock that can be adjusted.

Core pattern:

```java
long started = System.nanoTime();
try {
    doWork();
} finally {
    long elapsedNanos = System.nanoTime() - started;
    recordElapsed(elapsedNanos);
}
```

This is an **illustrative snippet inside a method**: `doWork()` and `recordElapsed(...)` represent the application's work and metric recording. Complete, compilable/runnable, and verified Java programs appear in later sections.

**Never use raw `nanoTime()` values as timestamps, never subtract `currentTimeMillis()` from `nanoTime()`, and never subtract `nanoTime` values from two different JVMs.**

## 2. Wall Clock vs. Elapsed-Time Clock

**A wall clock** answers "what time is it now" in civil time or UTC epoch. It is essential for schedules, event timestamps, inter-machine communication, and time-zone display, yet it can jump when the system clock is synchronized, adjusted by an administrator, or modified by time-source updates.

**A monotonic time source** serves to measure **elapsed time**. Rather than anchoring to 1970-01-01 UTC, it uses an internal origin, and you care only about the difference `end - start`. Calling it "monotonic" highlights its goal of preventing civil clock adjustments from making elapsed measurements negative or wrong.

| Question | Suitable API | Avoid Using Instead |
| --- | --- | --- |
| When was the request received in UTC? | `Instant.now()` | `System.nanoTime()` as a timestamp |
| Print date-time for a user | `ZonedDateTime` / `DateTimeFormatter` | Nano ticks |
| How many ms did an API call take? | `System.nanoTime()` **difference** | Difference of `LocalDateTime.now()` |
| Has a 250 ms timeout expired? | Nano tick difference vs. `TimeUnit.MILLISECONDS.toNanos(250)` | Comparing epoch timestamps subject to adjustment |
| How much CPU time did work consume? | A CPU timer like `ThreadMXBean` if supported | Nano elapsed time when wanting CPU-only time |
| Calendar monthly/yearly cycles | `Period` or calendar date/month types | `Duration` or nano ticks |
| Store an elapsed duration in a report | `Duration` or a number with explicit unit | Raw `nanoTime()` |

**Daylight saving time (DST) does not by itself jump epoch milliseconds**: changing local display offsets does not alter the underlying UTC epoch. The wall-clock risk for elapsed time comes from **system clock adjustments** and non-monotonic behavior, not `currentTimeMillis()` automatically jumping backward on DST days.

## 3. Exact Contract of `System.nanoTime()`

The `System.nanoTime()` Javadoc describes it as "the current value of the running Java Virtual Machine's high-resolution time source, in **nanoseconds**." Key points:

- **Only for measuring elapsed time**, unrelated directly to wall-clock date/time or UTC.
- Values represent nanoseconds from **a fixed but arbitrary origin**; that origin may even lie in the future, so **negative values are valid**.
- Calls within **the same JVM instance** share an origin; different JVMs can have different origins.
- Values have **nanosecond units**, yet there is no guarantee the clock can distinguish every 1 ns interval. **Representational precision does not equal source resolution**.
- Differences exceeding roughly **2^63 nanoseconds (~292 years)** cannot be computed accurately with a simple `long` subtraction due to overflow.
- **Only the difference between two readings has meaning**. Never treat raw values as timestamps or compare them with epoch time.

Therefore:

```java
long t0 = System.nanoTime();
// Work to measure.
long t1 = System.nanoTime();
long elapsedNanos = t1 - t0;
```

Do not write:

```java
long timestamp = System.nanoTime(); // Wrong semantics: not a UTC timestamp.
```

Nor call `Instant.ofEpochSecond(System.nanoTime())`: nano ticks are not epoch seconds; that conversion fabricates a meaningless civil timestamp.

### "Monotonic" Does Not Mean Every Call Must Exceed the Previous One

The time source can have **finite resolution**; two consecutive readings very close together may return the exact same value, `elapsedNanos == 0`, especially for very short blocks. The name "nanoTime" does not promise every operation takes at least one nanosecond or that every reading differs.

Furthermore, time-source characteristics across suspend/resume, virtualization, OS configurations, and hardware can vary. Never extrapolate `nanoTime()` into an idealized physical clock across every environment. This API remains the right choice **under the Java contract** for measuring task execution intervals within the same JVM.

## 4. Minimal Measurement Pattern and Measurement Boundaries

Typical workflow:

1. Capture `start = System.nanoTime()` **immediately before the code to measure**.
2. Execute the exact work defined.
3. Capture `elapsed = System.nanoTime() - start` **immediately after the code to measure**.
4. Convert units if needed, record metrics, or check timeouts.
5. If the work can throw an exception, consider `try/finally` so elapsed time is still recorded.

```java
long started = System.nanoTime();

int total = calculateTotal();

long elapsed = System.nanoTime() - started;
double elapsedMillis = elapsed / 1_000_000.0;
```

This is an illustrative snippet inside a method containing `calculateTotal()`. `elapsedMillis` can have a fractional part, e.g., `1.234567` ms. Divide by `1_000_000.0` (with a decimal point) for floating-point division; dividing by `1_000_000L` produces a **truncated integer**.

### What Is Being Measured?

Measuring an entire method can include:
- CPU executing Java code.
- Lock contention, scheduling, and context switches.
- Third-party execution time.
- Garbage collection or runtime pauses.
- Waiting on I/O, network, database, or filesystem.
- Synchronous work inside the span bounded by the two timestamps.

This is **elapsed wall latency**, not "pure CPU time". If you only intend to measure a computation yet put `println`, framework initialization, file reading, or data setup inside the measured block, the result includes that overhead. Set start/end boundaries to match the exact question being asked.

## 5. Units: Nanoseconds, Microseconds, Milliseconds, Seconds

Fundamental constants:

```text
1 second      = 1,000 milliseconds
1 millisecond = 1,000 microseconds
1 microsecond = 1,000 nanoseconds
1 millisecond = 1,000,000 nanoseconds
1 second      = 1,000,000,000 nanoseconds
```

To convert from `elapsedNanos`:

```java
long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
double elapsedMillisPrecise = elapsedNanos / 1_000_000.0;
Duration duration = Duration.ofNanos(elapsedNanos);
```

Illustrative snippet inside a method with `import java.util.concurrent.TimeUnit`, `java.time.Duration`.

| Representation | Meaning | Warning |
| --- | --- | --- |
| `elapsedNanos` | Raw duration in `long` nanoseconds | Not a timestamp |
| `TimeUnit.NANOSECONDS.toMillis(nanos)` | Milliseconds as `long` | Sub-1 ms fraction is discarded |
| `nanos / 1_000_000.0` | Milliseconds as `double` for display | Can lose floating-point precision |
| `Duration.ofNanos(nanos)` | Immutable duration value, formattable/comparable | `Duration` does not provide a clock |
| `TimeUnit.MILLISECONDS.toNanos(250)` | 250 ms → 250 million ns | Avoids manual multiplication overflow on huge timeouts |

`TimeUnit` performs **unit conversions** and is used in many Java concurrency APIs like `Future.get(timeout, unit)`. Note that converting to a coarser unit can **truncate**; converting to a finer unit can **saturate** at `long` bounds per `TimeUnit`'s contract. Never compute `milliseconds * 1_000_000` in unchecked `long` arithmetic.

`Duration.ofNanos` fits well when representing elapsed time as a meaningful value object, though it merely wraps the measured result. `Duration.between(Instant.now(), Instant.now())` takes two wall-clock readings and **is no substitute** for monotonic measurement.

## 6. Complete Java Program: Measuring a Real Computation

Create file `RealElapsedDemo.java`:

```java
import java.util.concurrent.TimeUnit;

public class RealElapsedDemo {
    static long sumUpTo(int end) {
        long total = 0;
        for (int i = 1; i <= end; i++) {
            total += i;
        }
        return total;
    }

    public static void main(String[] args) {
        long start = System.nanoTime();
        long result = sumUpTo(10_000);
        long elapsed = System.nanoTime() - start;

        System.out.println("result = " + result);
        System.out.println("elapsed nonnegative = " +
                (elapsed >= 0));
        System.out.println("elapsed nanos captured = " +
                (elapsed >= 0));
        System.out.println("elapsed millis >= 0 = " +
                (TimeUnit.NANOSECONDS.toMillis(elapsed) >= 0));
    }
}
```

```bash
javac -encoding UTF-8 RealElapsedDemo.java
java RealElapsedDemo
```

On a normally functioning `nanoTime` source for elapsed-time measurement, the program prints:

```text
result = 50005000
elapsed nonnegative = true
elapsed nanos captured = true
elapsed millis >= 0 = true
```

The goal of this example is to illustrate **placing two measurements** while avoiding tying the lesson to a single hardcoded timing number. The sum `1 + ... + 10000 = 50005000` is fixed, whereas **actual `elapsed` varies by CPU, JIT, GC, system load, and run**.

If you want to view a decimal number:

```java
System.out.printf(
        java.util.Locale.ROOT,
        "elapsed = %.6f ms%n",
        elapsed / 1_000_000.0);
```

This line is an **additional snippet inside `main`**; its numeric output fluctuates, so no fixed stdout is listed verbatim. For short measured blocks, the reading also includes clock-read overhead; **never draw conclusions about algorithm speed from a single run**.

## 7. Stopwatch as an Interval Abstraction

When an application measures intervals in many places, starting, reading elapsed time, stopping, and converting units can be encapsulated into a small **Stopwatch**.

Design contract:
- Record `started` once at start.
- Read the current ticker and take the **difference** relative to `started`.
- After `stop()`, retain a constant stopped value.
- Never expose raw ticks as user-facing timestamps.
- Do not assume a `Stopwatch` is safe for concurrent threads unless designed with synchronization.
- Support **ticker injection** so tests don't need real sleeps.

Java has the `LongSupplier` interface (Java 8)—a function taking no arguments and returning `long`. Use `System::nanoTime` in production and a mock `AtomicLong::get` in tests.

## 8. Complete Example: Stopwatch with Swappable Test Ticker

Create `MonotonicStopwatchDemo.java`:

```java
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.LongSupplier;

public class MonotonicStopwatchDemo {
    static final class Stopwatch {
        private final LongSupplier ticker;
        private final long started;
        private long stoppedAt;
        private boolean stopped;

        private Stopwatch(LongSupplier ticker) {
            this.ticker = Objects.requireNonNull(ticker);
            this.started = ticker.getAsLong();
        }

        static Stopwatch start(LongSupplier ticker) {
            return new Stopwatch(ticker);
        }

        long elapsedNanos() {
            return (stopped ? stoppedAt : ticker.getAsLong())
                    - started;
        }

        long stop() {
            if (!stopped) {
                stoppedAt = ticker.getAsLong();
                stopped = true;
            }
            return stoppedAt - started;
        }
    }

    public static void main(String[] args) {
        AtomicLong fake = new AtomicLong(1_000_000_000L);
        Stopwatch sw = Stopwatch.start(fake::get);

        fake.addAndGet(123_456_789L);

        System.out.println("running nanos = " +
                sw.elapsedNanos());
        System.out.println("stop nanos = " + sw.stop());

        fake.addAndGet(200_000_000L);

        System.out.println("after stop nanos = " +
                sw.elapsedNanos());
        System.out.println("millis truncated = " +
                TimeUnit.NANOSECONDS.toMillis(sw.stop()));

        System.out.printf(Locale.ROOT,
                "millis decimal = %.6f%n",
                sw.stop() / 1_000_000.0);
    }
}
```

```bash
javac -encoding UTF-8 MonotonicStopwatchDemo.java
java MonotonicStopwatchDemo
```

```text
running nanos = 123456789
stop nanos = 123456789
after stop nanos = 123456789
millis truncated = 123
millis decimal = 123.456789
```

`AtomicLong fake` here is a **simulated time source**, not a real clock. After `stop()`, even when `fake` advances by 200 million nanoseconds, `elapsedNanos()` continues returning the latched result.

In production, you can call:

```java
Stopwatch stopwatch = Stopwatch.start(System::nanoTime);
try {
    // Measure only the essential work.
} finally {
    long nanos = stopwatch.stop();
    // Record metric in nanos.
}
```

This snippet illustrates usage **within scope of the `Stopwatch` class** and is not a standalone program. If a `Stopwatch` is shared across threads, define ownership/synchronization explicitly; the simple class above is **single-owner** and does not promise thread safety merely because the ticker is an `AtomicLong`.

## 9. Testing Monotonic Clocks Without Thread.sleep

Tests that "sleep 50 ms and assert elapsed == 50 ms" are flaky due to OS scheduling, clock resolution, GC pauses, and system load. For unit conversions, deadlines, pause/resume, or stopwatch state, **injecting a fake ticker** is far more reliable:

```java
AtomicLong ticker = new AtomicLong(1_000L);
long started = ticker.get();

ticker.addAndGet(250_000_000L);

long elapsed = ticker.get() - started;
// Exactly 250_000_000 nanos = 250 milliseconds.
```

This snippet requires `import java.util.concurrent.atomic.AtomicLong`. No need to wait a real 250 ms to test.

Separate two kinds of tests:
- **Logic unit tests**: use a simulated source to test math, boundaries, timeouts, and stopped state.
- **Integration/production observation**: use real `System.nanoTime` to measure behavior on the target runtime and hardware.

When testing **civil calendar events** like "tomorrow's appointment", inject `java.time.Clock`. When testing **elapsed ticks**, inject `LongSupplier` or a custom `Ticker` abstraction. `Clock.fixed(...)` supplies a **fixed `Instant`**, yet **does not turn `System.nanoTime()` into a controllable test clock**.

## 10. Timeouts: Compare **Time Differences**, Not Timestamp Plus Timeout

When checking "have 250 ms elapsed?", the clean pattern is:

```java
long started = System.nanoTime();
long timeoutNanos = TimeUnit.MILLISECONDS.toNanos(250L);

// ... inside loop or check point ...
boolean expired =
        System.nanoTime() - started >= timeoutNanos;
```

This snippet assumes `import java.util.concurrent.TimeUnit`. Keep **both sides in the same unit**. When `timeoutNanos` is under `Long.MAX_VALUE` and the actual elapsed span fits in a representable difference, this avoids wrap-around bugs in raw `long` comparisons.

**Not recommended:**

```java
long deadline = started + timeoutNanos;
boolean expired = System.nanoTime() >= deadline;
```

Because `nanoTime` has an arbitrary origin and `long` can wrap past `Long.MAX_VALUE` into negative values, comparing **raw values** with `>=` can reach the wrong conclusion. Subtracting **`now - started`** is the pattern shown in the Javadoc.

Never take `started` from one JVM and `now` from another; origins are not shared across processes. For distributed timeouts, use protocols and deadline designs with explicit time and network-latency semantics rather than passing raw nano ticks.

### Understanding Overflow Boundaries

Signed `long` spans from `Long.MIN_VALUE` to `Long.MAX_VALUE`. `System.nanoTime()` can start negative, and ticks can wrap. For actual intervals shorter than about **292 years**, taking the **ordered difference** still recovers the right elapsed value in `long` even when the raw counter crosses the boundary.

There is **no promise**, however, that a 300-year span fits in a single `long` of nanoseconds. Do not use this pattern as infinite duration storage; for practical timeouts in milliseconds/seconds/minutes/hours, the `long` range is ample.

## 11. Complete Example: Pitfall at the Long.MAX_VALUE Boundary

Create `TimeoutArithmeticDemo.java`:

```java
import java.util.concurrent.TimeUnit;

public class TimeoutArithmeticDemo {
    static boolean expired(
            long started, long now, long timeoutNanos) {
        if (timeoutNanos < 0) {
            throw new IllegalArgumentException(
                    "negative timeout");
        }
        return now - started >= timeoutNanos;
    }

    public static void main(String[] args) {
        long started = Long.MAX_VALUE - 5;
        long timeout = 20;

        long before = started + 5;
        long after = started + 25;
        long deadline = started + timeout;

        System.out.println("before elapsed = " +
                (before - started));
        System.out.println("before expired = " +
                expired(started, before, timeout));
        System.out.println("after elapsed = " +
                (after - started));
        System.out.println("after expired = " +
                expired(started, after, timeout));

        System.out.println("naive before >= deadline = " +
                (before >= deadline));
        System.out.println("timeout millis->nanos = " +
                TimeUnit.MILLISECONDS.toNanos(250));
        System.out.println("negative origin permitted = " +
                (Long.MIN_VALUE < 0));
    }
}
```

```bash
javac -encoding UTF-8 TimeoutArithmeticDemo.java
java TimeoutArithmeticDemo
```

```text
before elapsed = 5
before expired = false
after elapsed = 25
after expired = true
naive before >= deadline = true
timeout millis->nanos = 250000000
negative origin permitted = true
```

We construct **simulated values near `Long.MAX_VALUE`** to observe wrap-around, which does not mean a fresh JVM's `System.nanoTime()` always starts near this value. When only **5 ns** have elapsed (less than the 20 ns timeout), raw comparison `before >= deadline` evaluates to **`true`** because adding `deadline` overflowed into negative territory—a false timeout. Meanwhile, `before - started` = 5, so difference comparison rightly returns `false`.

Once 25 ns elapse, `after - started` = 25 even though raw ticks wrapped. That is why **`now - started >= timeoutNanos`** is the right formula for elapsed/timeout checks.

Note that when timeout = 0, the condition typically means expired immediately; for negative timeouts, the example deliberately rejects invalid input instead of guessing an interpretation. Other library APIs may define custom semantics for zero/negative timeouts—read each API's contract.

## 12. Avoid Busy-Wait Loops When Waiting on Timeouts

An example to avoid in real systems:

```java
long started = System.nanoTime();
long timeoutNanos = TimeUnit.MILLISECONDS.toNanos(500);

while (System.nanoTime() - started < timeoutNanos) {
    // Busy spin: burns CPU doing nothing.
}
```

The measurement formula is **not wrong**, yet the waiting design **can be wrong**:
- The loop calls `nanoTime` continuously, burning CPU.
- Does not guarantee waking or stopping to the exact nanosecond.
- Can starve other threads of CPU resources.
- If waiting on I/O, locks, or futures, libraries usually offer far better blocking primitives.

Prefer built-in timeout APIs, for example:

```java
Future<String> future = executor.submit(task);
try {
    String result = future.get(250, TimeUnit.MILLISECONDS);
    // Use result.
} catch (TimeoutException ex) {
    future.cancel(true); // Only sends a cancellation/interruption request.
}
```

This is an illustrative snippet **inside a method**, assuming `executor` and `task` exist and `java.util.concurrent.*` is imported; you must also handle `InterruptedException` and `ExecutionException` per application contract. `cancel(true)` does not guarantee immediate task termination, as the task must cooperate with interruption.

There are also `Thread.sleep`, `LockSupport.parkNanos`, `Condition.awaitNanos`, and blocking calls with timeouts depending on the use case. **Setting a timeout does not mean the scheduler guarantees waking at an exact instant**; timeout detection latency depends on system load and library implementation.

## 13. Why Not Subtract `System.currentTimeMillis()`?

`System.currentTimeMillis()` returns **epoch milliseconds** tied to the UTC wall clock. Two readings can be convenient for printing timestamps, yet if the system clock is adjusted forward or backward, wall-clock difference no longer accurately reflects true elapsed time.

Hypothetical scenario:
- Before the task, the wall clock is at `T`.
- While the task runs for 80 ms, the system clock is set back by 120,000 ms.
- The difference between the two wall timestamps can be roughly **-120,000 ms**, even though the task did not run backward in time.
- An elapsed-tick source decoupled from wall-clock adjustments can still report near **80 ms**.

**This simulation intentionally simplifies** to two mock time sources and does not claim every JDK/OS handles NTP identically. It illustrates why wall clocks should not be chosen for elapsed time.

`Instant.now()` and `Clock.systemUTC()` likewise serve calendars/timestamps; they do not guarantee wall-clock monotonicity like an elapsed ticker. Conversely, `nanoTime()` cannot tell you the UTC time of an event. For logging, you can record **both a UTC timestamp to locate the event and a monotonic duration to measure latency**, never substituting one for the other.

## 14. Complete Program: Simulating a Backward Wall-Clock Jump

Create `WallClockJumpDemo.java`:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public class WallClockJumpDemo {
    public static void main(String[] args) {
        AtomicLong wallMillis =
                new AtomicLong(1_700_000_000_000L);
        AtomicLong tickNanos =
                new AtomicLong(500_000_000_000L);

        long startWall = wallMillis.get();
        long startTick = tickNanos.get();

        // Simulate a 2-minute backward jump on the wall clock.
        wallMillis.addAndGet(-120_000L);

        // Elapsed ticker still advances 80 milliseconds.
        tickNanos.addAndGet(80_000_000L);

        System.out.println("simulated wall delta ms = " +
                (wallMillis.get() - startWall));
        System.out.println("simulated elapsed ms = " +
                TimeUnit.NANOSECONDS.toMillis(
                        tickNanos.get() - startTick));
        System.out.println("same origin needed = true");
    }
}
```

```bash
javac -encoding UTF-8 WallClockJumpDemo.java
java WallClockJumpDemo
```

```text
simulated wall delta ms = -120000
simulated elapsed ms = 80
same origin needed = true
```

Both time sources are **mocked `AtomicLong`s**, accessing no real clock. The purpose is to test measurement policy, not describe how a specific OS handles NTP.

Worth noting: the difference between two raw ticks is meaningful only when read from **the same ticker sharing an origin**. Never subtract ticks from one JVM and another, even on the same machine. For request analysis across multiple services, measure each service's span with its own ticker and aggregate traces/metrics using a proper observability protocol.

## 15. Recording Duration Even When a Task Fails

If measuring an operation that can throw an exception, recording elapsed time **after** the call will be skipped if an exception occurs:

```java
long started = System.nanoTime();
sendRequest();
long elapsed = System.nanoTime() - started;
// Never runs if sendRequest() throws.
```

Common pattern:

```java
long started = System.nanoTime();
try {
    sendRequest();
} finally {
    long elapsed = System.nanoTime() - started;
    metrics.record(elapsed);
}
```

This is an illustrative snippet inside a method with application-provided `sendRequest()` and `metrics`. The `finally` block executes whether `try` exits normally or via an exception (barring sudden JVM/process termination), capturing latency of failed requests, which is equally valuable to monitor.

**Be careful:** if `metrics.record(...)` itself throws an exception, it can **mask the original exception** from `sendRequest()`. In practice, make metric observers reliable or catch/handle recording errors per policy so instrumentation never alters business outcomes. Also, `finally` cannot record metrics if the process is killed or hardware fails.

### Measuring One Operation vs. an Entire Pipeline?

- Measuring a high-level transaction: spans from receiving the request to completing the response (end-to-end).
- Measuring individual steps: database calls, serialization, HTTP requests, business processing.
- Measuring failed tasks: use `finally` to record duration alongside an explicit status.
- Measuring asynchronous work: start before the task begins, and end at **actual completion**, not merely when submitting/scheduling the task.

Layers can overlap; **never add overlapping span durations together and call that end-to-end latency**.

## 16. Complete Program: try/finally Preserving Exceptions

Create `FinallyTimingDemo.java`:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.LongConsumer;
import java.util.function.Supplier;

public class FinallyTimingDemo {
    static <T> T measured(
            Supplier<T> work, LongConsumer report) {

        long started = System.nanoTime();
        try {
            return work.get();
        } finally {
            long elapsed = System.nanoTime() - started;
            report.accept(elapsed);
        }
    }

    public static void main(String[] args) {
        AtomicInteger reports = new AtomicInteger();

        System.out.println("success = " +
                measured(
                        () -> "done",
                        nanos -> reports.incrementAndGet()));

        try {
            measured(
                    () -> {
                        throw new IllegalStateException("boom");
                    },
                    nanos -> reports.incrementAndGet());
        } catch (IllegalStateException ex) {
            System.out.println("failure = " +
                    ex.getClass().getSimpleName());
        }

        System.out.println("reported intervals = " +
                reports.get());
    }
}
```

```bash
javac -encoding UTF-8 FinallyTimingDemo.java
java FinallyTimingDemo
```

```text
success = done
failure = IllegalStateException
reported intervals = 2
```

`report.accept(elapsed)` is invoked **both on success and when `work` throws**, so the counter reaches 2. Actual durations are not printed because they vary randomly at runtime. If sending metrics to a backend, ensure the reporting callback neither breaks flow nor hides original errors.

The demo uses Java 8's generic `Supplier<T>` and `LongConsumer`; it can be extended for `Runnable`, checked exceptions, or built-in instrumentation as needed, while keeping `try/finally` semantics and clear measurement scope.

## 17. Measuring CPU Time Differs from Elapsed Time

Suppose a thread:
- Computes for 20 ms on the CPU.
- Waits on a database connection for 150 ms.
- Is preempted by the scheduler for 30 ms.

In this simple model, **elapsed latency is around 200 ms**, whereas the **thread's CPU time is around 20 ms**. `System.nanoTime()` measures **elapsed time**, unaware of whether code was executing on a core or waiting.

If the goal is per-thread CPU usage, explore `java.lang.management.ThreadMXBean` (e.g., `getCurrentThreadCpuTime()`), **checking `isCurrentThreadCpuTimeSupported()`, enabled state, and implementation behavior before using it**. It has a different contract and overhead than `System.nanoTime()`; never view it as a "faster way to measure elapsed time".

| Metric | Nature | What to Measure With |
| --- | --- | --- |
| Wall/elapsed latency | Time from start to end, including waits | `System.nanoTime()` |
| Thread CPU time | CPU time attributed to a thread when supported | `ThreadMXBean` |
| Throughput | Completed operations per unit time | Count completions + clear measurement window |
| Deadline miss | Whether a limit was exceeded | Elapsed ticks vs. timeout |
| Timestamp | When an event occurred in UTC | `Instant.now(clock)` |
| Allocation/GC/lock wait | Specific resource costs | Profiler / JFR / corresponding metrics |

**Never conclude an algorithm is CPU-heavy solely because p99 latency increased**. Latency can spike due to I/O, queues, lock contention, GC, connection limits, external calls, or background load.

## 18. Aggregating Samples: Min/Median/Mean Is Not the Whole Picture

A single run is only one observation. To characterize application behavior, collect multiple samples under clear test conditions:
- **min**: lowest observed latency.
- **median / p50**: half the samples are at or below it, half at or above it by the chosen percentile definition.
- **mean**: arithmetic average, easily skewed by outliers.
- **p95, p99**: capture the tail of the latency distribution, often critical for user experience.
- **max**: highest in the sample set, often dominated by a pause or background event.

Do not compare two code changes using only the **min of a few runs** and declare a meaningful improvement. JIT warmup, GC, OS scheduling, background load, and input distribution all shift results; use sufficient sample counts, baselines, variance, and well-defined environments and modes.

When measuring huge numbers of requests, avoid holding unbounded samples in RAM. Use histograms or a metrics library to compute percentiles with bounded memory. The example below uses a small fixed array to illustrate the math of these statistics, **not a real benchmark**.

## 19. Complete Program: Simulated Samples and Statistics

Create `TimingStatisticsDemo.java`:

```java
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

public class TimingStatisticsDemo {
    public static void main(String[] args) {
        // Simulated durations, not real machine measurements.
        long[] durationsNs = {
                5_000_000L,
                3_000_000L,
                11_000_000L,
                4_000_000L,
                7_000_000L
        };

        Arrays.sort(durationsNs);

        long sum = 0;
        for (long value : durationsNs) {
            sum += value;
        }

        System.out.println("samples millis = " +
                Arrays.toString(
                        Arrays.stream(durationsNs)
                                .map(value ->
                                        TimeUnit.NANOSECONDS
                                                .toMillis(value))
                                .toArray()));

        System.out.println("min ms = " +
                TimeUnit.NANOSECONDS
                        .toMillis(durationsNs[0]));
        System.out.println("median ms = " +
                TimeUnit.NANOSECONDS
                        .toMillis(
                                durationsNs[durationsNs.length / 2]));
        System.out.println("max ms = " +
                TimeUnit.NANOSECONDS
                        .toMillis(
                                durationsNs[durationsNs.length - 1]));

        System.out.printf(Locale.ROOT,
                "mean ms = %.1f%n",
                (sum / (double) durationsNs.length)
                        / 1_000_000.0);
    }
}
```

```bash
javac -encoding UTF-8 TimingStatisticsDemo.java
java TimingStatisticsDemo
```

```text
samples millis = [3, 4, 5, 7, 11]
min ms = 3
median ms = 5
max ms = 11
mean ms = 6.0
```

The numbers are **simulated data**, so the output is deterministic. The code shows unit conversion via `TimeUnit` and computing the mean with `double` to preserve fractions. For arrays of even length, median requires averaging the two middle values per your chosen definition; with many samples, guard `sum` against overflow and pick an appropriate metrics library.

**Simulated statistics do not prove real performance.** In production, measure under representative workloads and input distributions while tracking p95/p99, error rate, throughput, and resource utilization as needed.

## 20. Microbenchmarking on the JVM: When Must You Use JMH?

`System.nanoTime()` suffices for measuring real latency, logging, and simple unit checks. However, when comparing **two very short algorithms/methods on the JVM**, manual timing inside `main` can mislead due to:
- **JIT compilation / warm-up:** early runs include interpretation, class loading, and tiered compilation.
- **Dead-code elimination:** the JIT may remove computations whose results go unused.
- **Constant folding:** operations on constant data may be precomputed.
- **Inlining and escape analysis:** the runtime reshapes code structure and allocation costs.
- **Clock-read overhead:** a few-nanosecond calculation can be swamped by timer overhead.
- **GC, CPU scheduling, and CPU frequency scaling:** introduce noise unrelated to real differences.
- **Non-representative workloads:** running a few tiny inputs differs sharply from production data.
- **Loop compiler optimizations:** timing many loop iterations does not yield true per-iteration cost if the loop is optimized away or unrolled unexpectedly.

**JMH (Java Microbenchmark Harness)** is the current OpenJDK project tool for JVM microbenchmarking. It supports warmup, measurement iterations, forked JVMs, blackhole result consumption, benchmark parameters, and modes like throughput, average time, and sample time. Use JMH whenever drawing reliable conclusions about **short-code performance**, rather than writing a `for` loop around a timer and dividing by N.

### Illustrative JMH Sample (Requires Dependencies, Not Standalone Plain Java)

```java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class SampleBenchmark {
    private int input = 12_345;

    @Benchmark
    public long calculate() {
        long sum = 0;
        for (int i = 1; i <= input; i++) {
            sum += i;
        }
        return sum; // JMH consumes the return value to limit DCE.
    }
}
```

This code is **strictly a JMH snippet**, not a file runnable with plain `javac` because the annotations live in the JMH library. To build a real benchmark, follow the OpenJDK JMH project setup and dependencies; do not merely drop `jmh-core` onto the classpath and invoke a normal class. When comparing variants, run multiple forks, proper warmups, and representative parameters.

Never report "JMH shows X ns" unless you actually ran the benchmark on the specific target environment. The goal here is understanding **when `System.nanoTime()` suffices for elapsed measurement and when JMH is required for microbenchmark comparisons**.

## 21. Measuring Asynchronous Tasks: Start and End Must Span Actual Completion

Consider this case:

```java
long started = System.nanoTime();
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(this::fetchValue);
long elapsed = System.nanoTime() - started;
```

This is an **illustrative snippet inside a method** assuming an application `fetchValue()` method and `CompletableFuture` import. `elapsed` above measures only the time to **initiate/schedule the async work**, not how long `fetchValue` took to actually finish.

If the goal is **end-to-end latency from submission until the result is ready**, measure up to completion:

```java
long started = System.nanoTime();
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(this::fetchValue);

String result = future.join();
long elapsed = System.nanoTime() - started;
```

This illustrates **intentionally waiting with `join()`** (which can throw `CompletionException`) and is not required for non-blocking pipelines. In a non-blocking pipeline, capture start and record the metric inside `whenComplete(...)`:

```java
long started = System.nanoTime();
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(this::fetchValue);

future.whenComplete((value, error) -> {
    long elapsed = System.nanoTime() - started;
    // Record elapsed and error status separately.
});
```

This snippet illustrates capturing elapsed time in a completion callback, though callbacks may execute on another thread and slightly after true completion; if high precision or separating queue time is needed, place instrumentation at the exact internal boundaries. `System.nanoTime()` shares an origin within a single JVM, yet synchronization, scheduling, and thread hops affect the measured span.

For distributed requests spanning multiple JVMs, **never subtract raw nano ticks from two processes**. Measure each span using that process's own ticker and aggregate traces/metrics using your observability protocol.

## 22. How Measurement Affects Program Behavior

Instrumentation **also consumes resources**. Common mistakes:
- Calling `System.out.println` inside a hot loop on every iteration, making console I/O dominate runtime.
- Inserting multiple `System.nanoTime()` calls around tiny operations, then reporting "measured a few ns" without accounting for measurement overhead.
- Creating objects/strings/JSON inside the benchmarked region, making comparisons dominated by allocation.
- Running synchronous formatters or remote metric exporters on hot paths, introducing new latency.
- Catching task exceptions and altering return outcomes purely for statistics.
- Failing to separate **setup time** from **business processing time**.
- Optimizing for a single latency figure unrepresentative of real load.

A practical solution is recording raw elapsed nanos into lightweight metric structures and performing aggregation/formatting in a separate observability layer. Sample when frequencies are very high, and measure instrumentation overhead when warranted.

Never prioritize reporting speed over correctness: bad measurement boundaries, swallowed exceptions, or mutated program state produce useless metrics no matter how "fast" the tool is.

## 23. Distinguishing Duration, Clock, Instant, and Nano Ticks

These APIs are all time-related yet not interchangeable:

| API | Represents | Best Used For |
| --- | --- | --- |
| `System.nanoTime()` | Single elapsed-ticker reading, arbitrary origin | `end - start` inside the same JVM |
| `Duration.ofNanos(elapsed)` | **Time amount**, no clock source | Storing/formatting/comparing durations |
| `Instant.now()` | Current UTC moment from wall-clock source | Event/log timestamps |
| `Clock.fixed(Instant, ZoneId)` | Simulated wall-clock source | Testing dates/times, not faking `nanoTime` |
| `LocalDateTime.now()` | Local date-time without zone/offset in the value | Local policy display, not an elapsed ticker |
| `System.currentTimeMillis()` | Wall-clock epoch milliseconds | Passing `long` timestamps when API requires it |
| `ThreadMXBean` | Per-thread CPU/management info | Analyzing CPU usage when supported |

Using `Duration` to represent a measured result is clean:

```java
long start = System.nanoTime();
// ... work ...
long elapsedNanos = System.nanoTime() - start;
Duration took = Duration.ofNanos(elapsedNanos);
```

However, do not deduce from `Duration` that its measurement source was monotonic: **`Duration` is just a time-amount value**. `Duration.between(a, b)` inherits the semantics of the two temporals passed in, without controlling which clock produced `a` and `b`.

Keep precision vs. accuracy in mind: `Duration` can represent nanoseconds, yet those nanoseconds do not guarantee 1-nanosecond physical accuracy.

## 24. Common Mistakes and How to Fix Them

| Mistake | Problem | Right Way |
| --- | --- | --- |
| Storing `System.nanoTime()` as a UTC timestamp | Arbitrary origin, can be negative | `Instant.now()` for timestamps |
| Subtracting `nanoTime` from two JVMs | Origins are not guaranteed to match | Measure each span inside its own JVM |
| `System.nanoTime() >= start + timeout` | `long` overflow and wrong raw comparison | `System.nanoTime() - start >= timeoutNanos` |
| Dividing nano ticks by `1_000_000` for epoch ms | Unrelated to Unix epoch | Use `System.currentTimeMillis()` for epoch |
| `System.currentTimeMillis()` to benchmark latency | Clock can adjust and has coarse resolution | Use `nanoTime` differences |
| Assuming `nanoTime` has 1 ns physical accuracy | Nanosecond unit ≠ clock resolution | Evaluate time source and distributions |
| Computing `nanos / 1_000_000L` expecting decimals | Integer division truncates | `nanos / 1_000_000.0` for display |
| Calling `TimeUnit.MILLISECONDS.toNanos` after manual multiplication | Can overflow before conversion | Convert directly with `TimeUnit` |
| Using `Duration.between(Instant.now(), Instant.now())` as a monotonic timer | Two wall-clock `Instant`s | `nanoTime` difference, then `Duration.ofNanos` |
| Putting `start` before heavy setup when measuring an operation | Metric includes setup | Place boundaries around the target |
| Putting `end` right after `supplyAsync` | Measures only scheduling | Measure at completion |
| Measuring `Thread.sleep(10)` expecting exact 10 ms | Scheduler makes no exact guarantee | Use tolerances or mocks in tests |
| Busy-spinning on `nanoTime` to wait | Burns CPU, no wake-up guarantee | Use future/lock/condition timeouts |
| Using `nanoTime` to measure "CPU time" | Includes waits, preemption, I/O | Use CPU timer/profiler if appropriate |
| Running a single loop to compare microbenchmarks | Dominated by JIT/GC/scheduling | JMH with warmup and forks |
| Ignoring computed results in benchmarks | JIT eliminates dead code | JMH consumes return values |
| Recording latency after `try` without `finally` | Exceptions drop metrics | Record in `finally` or callback |
| Metric callbacks throwing errors | Can mask business errors | Isolate/handle instrumentation errors |
| Summing overlapping spans | Double-counts elapsed time | Use tracing and clear span boundaries |
| Treating a duration as a timestamp | Confuses time amount with UTC point | Distinguish `Duration` / `Instant` |

A sound measurement system generally records **duration, timestamp, status, and workload size**, because a single number alone is rarely enough to diagnose why a system is slow.

## 25. Practical Workflow for Measuring Execution Time

When adding instrumentation to a Java service:

1. **Choose the question**: end-to-end latency, DB-only time, queue wait time, or CPU time?
2. **Pick start/end boundaries** tightly wrapping the target work. For async, measure to real completion.
3. **Use `System.nanoTime()` differences**; never convert raw ticks into UTC.
4. **Use consistent units**: keep nanos internally, and label units or convert via `TimeUnit`/`Duration` at reporting.
5. **Handle both success and failure**; never let metric recording alter task exceptions.
6. **Choose built-in timeout APIs** instead of busy-spinning.
7. **Collect multiple samples** with workload size and success/failure status; examine median/p95/p99 when sample size suffices.
8. **Distinguish latency from CPU time**; never extrapolate one to mean the other.
9. **For microbenchmark comparisons**, use JMH and controlled test environments.
10. **Test timing math with a fake ticker** to avoid flakiness from `Thread.sleep` and real clocks.
11. **Never compare raw nano ticks across different processes**, even on the same machine.
12. **Document limitations**: finite time-source resolution, VM/OS scheduling, GC, clock configuration, accuracy, and runtime version.

If the goal is monitoring production requests, you do not always need a custom Stopwatch library; project-standard metrics/tracing frameworks work well provided they rely on sound elapsed-time semantics. **What matters is choosing the right clock, units, measurement boundaries, and statistics**.

## 26. Self-Check Exercises

**Q1.** Why shouldn't `System.nanoTime()` be saved in a `created_at` column?  
**Answer:** Its origin is arbitrary and can be negative; it has no link to UTC. Use `Instant`/epoch timestamps per your data contract.

**Q2.** What is the basic formula to measure duration?  
**Answer:** Capture `start = System.nanoTime()`, then `elapsed = System.nanoTime() - start` within the same JVM.

**Q3.** What does `TimeUnit.NANOSECONDS.toMillis(123456789L)` return?  
**Answer:** `123`, because integer conversion truncates sub-millisecond fractions. For decimal display, divide `123456789 / 1_000_000.0 = 123.456789` ms.

**Q4.** Can `nanoTime()` return negative values?  
**Answer:** Yes. The origin is arbitrary; negative raw ticks do not mean the JVM is running backward in time.

**Q5.** Why avoid checking `now >= start + timeout`?  
**Answer:** Adding/comparing raw `long`s can fail across overflow. Check `now - start >= timeoutNanos` within representable duration bounds.

**Q6.** When a user asks "did this request arrive by 10:30 UTC?", use `nanoTime` or `Instant`?  
**Answer:** `Instant.now()` or an equivalent wall-clock API, because you need a civil instant rather than an elapsed duration.

**Q7.** Can you take `nanoTime` before on JVM A and after on JVM B and subtract them?  
**Answer:** No. Origins are not shared between JVMs.

**Q8.** Does `Clock.fixed` freeze `System.nanoTime()` as well?  
**Answer:** No. `Clock.fixed` is for `java.time` wall clocks. To test elapsed tickers, inject a custom `LongSupplier`/`Ticker`.

**Q9.** Why can a task sleeping on slow I/O have large elapsed time yet tiny CPU time?  
**Answer:** Elapsed time includes waiting and scheduling; CPU time counts only CPU cycles used under the corresponding measurement mechanism.

**Q10.** Does `System.nanoTime()` guarantee consecutive calls differ by 1 ns?  
**Answer:** No. The API uses nanosecond units, yet the underlying source may have coarser resolution.

**Q11.** What does placing `end` immediately after `CompletableFuture.supplyAsync` measure?  
**Answer:** Mostly scheduling/submission overhead, not the full async work. Measure at completion or in a callback.

**Q12.** What should happen to metrics if an exception occurs mid-measurement?  
**Answer:** Record in `finally`/completion callback so failed-attempt latency is captured without letting the observer mask the original error.

**Q13.** Should you compare two ultra-short algorithms with a `for` loop and a single `nanoTime`?  
**Answer:** Do not treat it as a reliable benchmark; JIT, DCE, GC, and many factors interfere. Use JMH for JVM microbenchmarks.

**Q14.** Do "has run for 24 hours" and "is now tomorrow" mean the same thing?  
**Answer:** No. Elapsed time measures duration; calendar dates depend on `ZoneId` and can be affected by DST. Pick the API matching the question.

**Q15.** Can a service across two machines use `nanoTime` to compute total latency?  
**Answer:** Do not subtract raw ticks across processes directly. Measure each span inside its own process and use tracing/metrics for end-to-end analysis.

## 27. Key Takeaways

- **`System.nanoTime()`** is a high-resolution time source for measuring **elapsed time** within a JVM; raw values have an arbitrary origin and are not timestamps.
- **Measure by difference:** `long elapsed = System.nanoTime() - start;`. Never ascribe meaning to raw ticks or compare them with epoch time.
- **Timeouts should compare differences**: `System.nanoTime() - start >= timeoutNanos`, avoiding raw deadline comparisons and enforcing consistent units.
- **Nanosecond precision does not guarantee 1 ns resolution/accuracy.** Results reflect scheduling, JIT, GC, clock sources, and workload.
- `Duration` **represents a time amount**, `Instant`/`Clock` serve civil points in time, and `ThreadMXBean` serves CPU analysis when appropriate.
- Use `try/finally` or completion callbacks so failed tasks aren't dropped from metrics; measure to **actual completion** for async work.
- Test formulas with **controllable tickers**, not exact sleeps; for **microbenchmarks**, use JMH.
- Prefer current APIs and clarify **units, measurement boundaries, reliability, and statistical meaning**.

### Official Documentation and Maintained Projects

- [Java SE 26 — `System.nanoTime()` and `System.currentTimeMillis()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html)
- [Java SE 26 — `TimeUnit` and unit conversions, timeouts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/TimeUnit.html)
- [Java SE 26 — `Duration`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html)
- [Java SE 26 — `Instant`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html)
- [Java SE 26 — `Clock`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html)
- [Java SE 26 — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [OpenJDK JMH — guide and source code](https://github.com/openjdk/jmh) — JVM benchmarking with warmups, forks, and dead-code elimination samples.
