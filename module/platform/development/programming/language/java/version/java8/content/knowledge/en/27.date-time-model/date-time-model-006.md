# Nanosecond Precision and System Clock Limits in Java

## 1. Objectives

Java supports representing a point in time or a duration with fractional seconds down to the **nanosecond** via `java.time.Instant` and `java.time.Duration`. However, a data type having nine sub-second digits does not mean the system clock actually measures time accurately to each nanosecond.

By the end of this lesson, you will be able to:

- Distinguish **representational precision**, **resolution/granularity**, **accuracy** relative to a standard reference, and **measurement source stability**.
- Understand `Instant.getEpochSecond()`, `getNano()`, and `Duration` down to the nanosecond level.
- Explain the limitations of `Instant.now()` and `Clock.systemUTC()`.
- Choose `System.currentTimeMillis()` for epoch milliseconds and `System.nanoTime()` for measuring elapsed time, avoiding mixing up the two APIs.
- Deliberately preserve or discard precision when converting to milliseconds/microseconds, formatting, or persisting to a database.
- Use `Clock.fixed`, `Clock.offset`, and `Clock.tick` to test nanosecond boundaries deterministically.
- Avoid assuming timestamps are unique, strictly monotonic, or that raw `nanoTime()` values can be compared across JVMs.

`java.time`, `Clock`, and the time APIs above remain in use in current JDKs. The content covers only still-applicable knowledge; examples requiring `List.of`/`Stream.toList` will note Java 17+, while the core concepts have existed since Java 8.

## 2. Precision, Resolution, and Accuracy Are Distinct Concepts

| Concept | Question it answers | Example |
| --- | --- | --- |
| **Representational precision** | How small a difference can the data type distinguish? | `Instant` can hold the nanosecond fraction within a second |
| **Resolution/granularity** | What is the smallest step by which the actual clock source advances? | Some machines only return distinct timestamps after several microseconds or milliseconds |
| **Accuracy** | How far does the clock drift from the reference standard? | It can drift by milliseconds even when the timestamp has 9 fractional digits |
| **Latency/jitter** | How much is execution delayed or fluctuating? | The OS scheduler may preempt a thread between two measurements |
| **Monotonic elapsed source** | Is it suitable for measuring execution intervals/timeouts? | `System.nanoTime()` is dedicated to elapsed time, not UTC |

Units:

| Unit | Equal to how many seconds? | Nanoseconds |
| --- | --- | --- |
| 1 second | `1` | `1_000_000_000 ns` |
| 1 millisecond | `0.001` | `1_000_000 ns` |
| 1 microsecond | `0.000001` | `1_000 ns` |
| 1 nanosecond | `0.000000001` | `1 ns` |

Suppose an instant is printed as:

```text
2026-04-05T12:34:56.123456789Z
                    ^^^^^^^^^
              9-digit fractional part
```

This proves the *value* represents fractional seconds down to nanoseconds, **not** that a physical sensor or hardware clock determined that moment with error smaller than 1 ns. Those trailing digits may come from arithmetic on a fixed value, extrapolation, formatting, or system algorithms. If genuine physical measurement accuracy is required, investigate the clock/hardware source, time synchronization, and independent calibration.

## 3. `Instant` Stores Epoch Seconds and Nanoseconds-of-Second

`Instant` represents a point on the timeline, not a zoneless local time. Two key components:

- `getEpochSecond()`: seconds since the epoch `1970-01-01T00:00:00Z`; may be negative.
- `getNano()`: nanosecond fraction within the second, always from **0 to 999,999,999**.

`Instant` is immutable; `plusNanos`, `minusNanos`, and `truncatedTo` return new values. An `Instant` can represent two moments 1 ns apart within its supported range, yet calling `Instant.now()` twice does not guarantee receiving two values separated by at least 1 ns.

Save `InstantNanosecondDemo.java`:

```java
import java.time.Instant;
import java.time.temporal.ChronoField;

public class InstantNanosecondDemo {
    public static void main(String[] args) {
        Instant time =
                Instant.parse("2026-04-05T12:34:56.123456789Z");

        System.out.println("instant = " + time);
        System.out.println("nanos = " + time.getNano());
        System.out.println("micros = " +
                time.get(ChronoField.MICRO_OF_SECOND));
        System.out.println("millis = " +
                time.get(ChronoField.MILLI_OF_SECOND));

        Instant normalized =
                Instant.ofEpochSecond(1, 500_000_123);
        System.out.println("normalized = " + normalized);
    }
}
```

```bash
javac InstantNanosecondDemo.java
java InstantNanosecondDemo
```

```text
instant = 2026-04-05T12:34:56.123456789Z
nanos = 123456789
micros = 123456
millis = 123
normalized = 1970-01-01T00:00:01.500000123Z
```

`getNano()` returns the nanosecond fraction within **the current second**, not total nanoseconds since the epoch. Similarly, `MICRO_OF_SECOND` and `MILLI_OF_SECOND` merely query the corresponding digits from the stored value.

When representing an `Instant` as the pair `(epochSeconds, nanoOfSecond)`, the nanosecond part is non-negative even for timestamps before 1970. Do not build a global nanosecond timestamp via `getEpochSecond() * 1_000_000_000L + getNano()` without checking range: the multiplication/addition can overflow `long` even for completely valid `Instant`s.

## 4. `Duration` Holds Time Lengths Down to the Nanosecond

`Duration` models **a length of time**, distinct from `Instant`, which is **a point in time**. Useful APIs include `ofNanos`, `between`, `getSeconds`, `getNano`, `toNanos`, and `toMillis`.

Save `DurationNanosecondDemo.java`:

```java
import java.time.Duration;
import java.time.Instant;

public class DurationNanosecondDemo {
    public static void main(String[] args) {
        Duration d = Duration.ofNanos(1_500_000_123L);

        System.out.println("duration = " + d);
        System.out.println("seconds = " + d.getSeconds());
        System.out.println("nanoPart = " + d.getNano());
        System.out.println("totalNanos = " + d.toNanos());
        System.out.println("totalMillis = " + d.toMillis());

        Instant a = Instant.parse("2026-01-01T00:00:00Z");
        Instant b = a.plusNanos(321);
        System.out.println("betweenNanos = " +
                Duration.between(a, b).toNanos());

        Duration negative = Duration.ofNanos(-1);
        System.out.println("negativeSeconds = " +
                negative.getSeconds());
        System.out.println("negativeNanoPart = " +
                negative.getNano());
    }
}
```

```bash
javac DurationNanosecondDemo.java
java DurationNanosecondDemo
```

```text
duration = PT1.500000123S
seconds = 1
nanoPart = 500000123
totalNanos = 1500000123
totalMillis = 1500
betweenNanos = 321
negativeSeconds = -1
negativeNanoPart = 999999999
```

Points to remember:

1. `getNano()` is only the nano-of-second component, **not total nanoseconds**. If the total fits in a `long`, use `toNanos()`.
2. `toMillis()` drops anything smaller than 1 ms. `1.500000123 seconds` becomes `1500 ms`, losing the remaining `123 ns` sub-millisecond part.
3. For negative durations, Java normalizes the seconds/nanos pair. `Duration.ofNanos(-1)` is represented as `-1 second + 999_999_999 ns`. Do not rely on `getNano() >= 0` to conclude a duration is non-negative.
4. `Duration.toNanos()` can throw `ArithmeticException` for large durations exceeding `long` nanoseconds. `Duration` itself is not restricted to ±292 years because it stores seconds and nanoseconds separately.

**Distinction:** `Duration.between(a,b)` on two known `Instant`s is an operation on the timeline. However, if you take `a = Instant.now()`, `b = Instant.now()` and treat the difference as a reliable elapsed timer for a timeout, you are still relying on a **wall clock that can be adjusted**. For internal elapsed time, prefer `System.nanoTime()`.

## 5. `Instant.now()` Does Not Promise 1-Nanosecond Measurement Accuracy

`Instant.now()` reads from the system clock. `Clock.systemUTC()` uses the best available time source provided by the JDK/OS. Oracle documentation states this source **may use `System.currentTimeMillis()` or a higher-resolution clock if available**.

Consequently:

- Two closely spaced calls to `Instant.now()` **may be equal**.
- The nanosecond part may be a multiple of 1 million ns in one environment, or advance in finer steps in another.
- There is no global guarantee that the JDK always rounds to ms, nor that it always resolves down to 1 ns.
- Resolution can vary by operating system, virtual machine, hardware, clock-sync policy, and JDK build.
- The calendar wall clock can be adjusted during synchronization; reading UTC time is not a mechanism that guarantees strict monotonic ordering across all events.

Timestamp capture pattern:

```java
Instant createdAt = Instant.now();
```

*This snippet requires `import java.time.Instant;`. Because it depends on real time, there is no deterministic stdout.*

**Do not use printed string length to measure resolution.** For example, a formatter can print trailing zeros, yet those zeros carry no new measurement information.

## 6. `Clock`: A Replaceable, Testable Time Source

`java.time.Clock` provides these current factories:

| Factory | Purpose |
| --- | --- |
| `Clock.systemUTC()` | Real time source from system clock, UTC |
| `Clock.system(ZoneId)` | System time source with chosen zone |
| `Clock.fixed(Instant, ZoneId)` | Fixed point in time, keeping unit tests independent of real time |
| `Clock.offset(base, Duration)` | Simulates earlier or later than a base clock |
| `Clock.tick(base, Duration)` | Truncates to tick intervals |
| `Clock.tickMillis(zone)` | Returns millisecond ticks from the system source |
| `Clock.tickSeconds(zone)` / `tickMinutes(zone)` | Returns second/minute ticks |

**`Clock.tick` does not increase hardware resolution.** It limits the granularity at which values change or are observed. Javadoc also permits implementations to cache, so observing a new tick can lag behind when the base clock crosses the boundary.

Save `ClockResolutionDemo.java`:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

public class ClockResolutionDemo {
    public static void main(String[] args) {
        Instant value =
                Instant.parse("2026-03-04T05:06:07.123456789Z");

        Clock base = Clock.fixed(value, ZoneOffset.UTC);
        Clock tenMillis = Clock.tick(base, Duration.ofMillis(10));
        Clock second = Clock.tick(base, Duration.ofSeconds(1));
        Clock offset = Clock.offset(base, Duration.ofMillis(250));

        System.out.println("base = " + Instant.now(base));
        System.out.println("tick10ms = " + Instant.now(tenMillis));
        System.out.println("tickSecond = " + Instant.now(second));
        System.out.println("offset = " + Instant.now(offset));
        System.out.println("zone = " + base.getZone());
    }
}
```

```bash
javac ClockResolutionDemo.java
java ClockResolutionDemo
```

```text
base = 2026-03-04T05:06:07.123456789Z
tick10ms = 2026-03-04T05:06:07.120Z
tickSecond = 2026-03-04T05:06:07Z
offset = 2026-03-04T05:06:07.373456789Z
zone = Z
```

`Clock.tick(base, Duration.ofMillis(10))` truncates the fractional part to a multiple of 10 ms. `Clock.offset` adds 250 ms to the time model without performing real measurement. `Clock.fixed` is constructed from an `Instant` with nine fractional digits, so the example yields deterministic output even on machines that only have millisecond resolution.

**Note:** `tickDuration` must satisfy the API preconditions. For durations with a sub-millisecond component, the whole duration must divide one second evenly; you cannot pass arbitrary fractional values and assume the clock accepts them. Common ticks like 1 ms, 10 ms, 1 second, or 1 minute are appropriate.

### 6.1. When Should You Inject `Clock`?

Pass `Clock` to time-dependent services instead of hardcoding `Instant.now()` in every method. Production can inject `Clock.systemUTC()`; tests use `Clock.fixed`/`offset` to test deadlines, TTLs, validity windows, or date-time boundary crossings. Do not use a fixed clock for benchmarking because it does not advance in real time.

## 7. `System.currentTimeMillis()`: Millisecond Units, OS-Dependent Resolution

`System.currentTimeMillis()` returns a `long` representing **milliseconds since the 1970 UTC epoch**. This is useful for APIs/protocols expecting epoch milliseconds, yet the **returned unit** does not mean the clock updates every 1 ms. Javadoc notes that granularity depends on the operating system and is sometimes larger than one millisecond.

Illustrative snippet:

```java
long epochMillis = System.currentTimeMillis();
```

There is no fixed stdout because the value depends on execution time. False conclusions to avoid:

- "`currentTimeMillis()` always increases after every millisecond" — no guarantee.
- "Two events with the same `epochMilli` were definitely simultaneous" — they may simply fall within the source's granularity window.
- "`currentTimeMillis()` measures benchmarks with nanosecond detail" — wrong unit and wrong purpose.
- "The calendar clock is never adjusted" — false; time-sync or manual clock adjustments can affect it.

Use `Instant.now(clock)` when you want a timestamp with stronger type semantics that can be injected and tested.

## 8. `System.nanoTime()`: High-Resolution Source for Measuring Elapsed Time

`System.nanoTime()` returns a `long` from the JVM's high-resolution time source, **in nanosecond units**, yet its origin is **arbitrary** and unrelated to the UTC epoch. According to Javadoc:

- The origin may lie "in the future" relative to the returned value, so raw numbers can be negative.
- All calls within **the same JVM** share the same origin; another JVM may use a different origin.
- Only **the difference between two readings from the same JVM** is meaningful for measuring duration.
- Representational precision is nanoseconds, **but resolution is not guaranteed to be 1 nanosecond**.
- Differences exceeding roughly 292 years can overflow `long`; most application measurements are vastly shorter.

Measurement pattern:

```java
long startNanos = System.nanoTime();
try {
    performWork();
} finally {
    long elapsedNanos = System.nanoTime() - startNanos;
    // Record duration in a metric with unit ns.
}
```

*This snippet is not standalone: `performWork()` is an application-defined operation. Real elapsed values have no fixed stdout.*

**Never store raw `System.nanoTime()` in a `createdAtUtc` field or pass it to `Instant.ofEpochSecond(...)`.** Raw values are not UTC time. Never compare raw `nanoTime` values across two JVMs, two process restarts, or two machines.

### 8.1. Checking Timeouts Without Addition Overflow

The `System.nanoTime()` Javadoc recommends comparing the **difference** rather than computing a deadline by adding to raw `nanoTime`:

```java
long start = System.nanoTime();
long timeoutNanos = Duration.ofSeconds(2).toNanos();

// At a later check:
if (System.nanoTime() - start >= timeoutNanos) {
    // Elapsed time budget has been exceeded.
}
```

*Snippet uses `import java.time.Duration;`. Timeout must be a valid value representable in `long` nanoseconds.* Avoid `System.nanoTime() >= start + timeoutNanos` because both the addition and raw counter comparison can fail across numeric overflow boundaries. `System.nanoTime()` is also not a gauge of "scheduled UTC time," so calendar deadlines (due dates, event start times) belong on `Instant`/`ZonedDateTime`.

### 8.2. Do Not Benchmark with a Single Run

`System.nanoTime()` is the semantically right source for elapsed duration, yet a single measurement includes noise from JIT compilation, warm-up, GC, scheduler preemption, caching, I/O, and contention. For serious benchmarks, use **JMH** and representative methodology. Never print an observed measurement and claim it is "exact" reproducible stdout across all machines.

## 9. Table for Choosing the Right API for the Purpose

| Need | Appropriate API | Limit to remember |
| --- | --- | --- |
| Record creation timestamp | `Instant.now(clock)` | System accuracy/resolution is not fixed |
| Obtain epoch milliseconds | `System.currentTimeMillis()` or `Instant.toEpochMilli()` | Drops everything smaller than 1 ms |
| Measure method execution duration | Difference of `System.nanoTime()` in the same JVM | Never use raw value as UTC |
| Compare two existing instants | `Instant.compareTo` or `Duration.between` | Source timestamps may skew if clocks are unsynchronized |
| Test expiration conditions | `Clock.fixed`/`offset` | Simulates exact values; does not measure machine resolution |
| Truncate timestamp to 1 ms multiples | `truncatedTo(MILLIS)` or `Clock.tick` | Intentionally discards information |
| Order events with identical timestamps | Sequence/ID or separate ordering logic | Timestamps do not guarantee uniqueness/strict increase |
| Measure elapsed time across services | Distributed tracing with proper sync/calibration | Raw `nanoTime` cannot be compared across JVMs |

**Specifically:** `Duration.between(Instant.now(), Instant.now())` still relies on two wall-clock reads. For measuring elapsed time in timeouts or benchmarks inside a JVM, `nanoTime()` is more appropriate.

## 10. Converting to Epoch Milliseconds Loses Nanoseconds

Suppose an `Instant` has sub-second part `.123456789`. When calling `toEpochMilli()`, digits beyond milliseconds are discarded. Converting back with `Instant.ofEpochMilli(...)` cannot recover the lost microseconds/nanoseconds.

Common APIs:

- `Instant.truncatedTo(ChronoUnit.MILLIS)`: truncates to millisecond step.
- `Instant.truncatedTo(ChronoUnit.MICROS)`: truncates to microsecond step.
- `Instant.toEpochMilli()`: returns `long` milliseconds from epoch.
- `Instant.ofEpochMilli(long)`: constructs an `Instant` whose nanosecond part is a multiple of 1 million.

Save `EpochPrecisionLossDemo.java`:

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

public class EpochPrecisionLossDemo {
    public static void main(String[] args) {
        Instant original =
                Instant.parse("2026-08-01T00:00:00.123456789Z");

        Instant micros = original.truncatedTo(
                ChronoUnit.MICROS);
        Instant millis = original.truncatedTo(
                ChronoUnit.MILLIS);
        Instant restored =
                Instant.ofEpochMilli(original.toEpochMilli());

        System.out.println("original = " + original);
        System.out.println("micros = " + micros);
        System.out.println("millis = " + millis);
        System.out.println("restored = " + restored);
        System.out.println("equal = " +
                original.equals(restored));
    }
}
```

```bash
javac EpochPrecisionLossDemo.java
java EpochPrecisionLossDemo
```

```text
original = 2026-08-01T00:00:00.123456789Z
micros = 2026-08-01T00:00:00.123456Z
millis = 2026-08-01T00:00:00.123Z
restored = 2026-08-01T00:00:00.123Z
equal = false
```

`truncatedTo` **truncates** toward the unit boundary, rather than rounding to the nearest unit. For instance, `.123789000` truncates to `.123` at millisecond precision; a round-to-nearest rule might yield `.124`. If business logic requires rounding, define and test explicit rules, including negative/pre-epoch values.

Data passing through databases, JSON, message queues, log exporters, or REST APIs can lose precision at any of these layers. `Instant` supporting nanoseconds does not guarantee the receiver or DB column stores all 9 digits. Check the contract of the **actual database/driver/serializer** and run round-trip tests.

### 10.1. Watch Out for Pre-1970 Timestamps

`Instant.getEpochSecond()` can be negative, yet `getNano()` is always non-negative. Manually computing `epochSecond * 1000 + nanoPart / 1_000_000` without considering conversion rules can produce errors around the epoch boundary. Use the standard API.

Save `BeforeEpochDemo.java`:

```java
import java.time.Instant;

public class BeforeEpochDemo {
    public static void main(String[] args) {
        Instant before =
                Instant.parse("1969-12-31T23:59:59.999999999Z");

        System.out.println("epochSecond = " +
                before.getEpochSecond());
        System.out.println("nanoPart = " + before.getNano());
        System.out.println("epochMilli = " +
                before.toEpochMilli());
        System.out.println("restored = " +
                Instant.ofEpochMilli(before.toEpochMilli()));
    }
}
```

```bash
javac BeforeEpochDemo.java
java BeforeEpochDemo
```

```text
epochSecond = -1
nanoPart = 999999999
epochMilli = -1
restored = 1969-12-31T23:59:59.999Z
```

An instant just 1 ns before the epoch is represented as `-1 second + 999999999 ns`. `toEpochMilli()` returns `-1`, not `0`. In addition, for instants very far in the past or future, `toEpochMilli()` can throw `ArithmeticException` if the result does not fit in a `long`.

## 11. Nanoseconds in LocalDateTime Do Not Supply a Time Zone

`LocalTime`, `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime` can all carry nanosecond fractions, yet they represent different concepts:

- `LocalDateTime` holds only **local** date and time, without offset or time zone; it does not identify a unique UTC instant.
- `OffsetDateTime` has a UTC offset.
- `ZonedDateTime` has a zone with calendar rules, which can involve DST, overlap, or gap.
- `Instant` describes a point on the UTC timeline.

Save `ZoneNanosecondDemo.java`:

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

public class ZoneNanosecondDemo {
    public static void main(String[] args) {
        Instant instant =
                Instant.parse("2026-07-01T12:00:00.000000321Z");

        ZonedDateTime plusSeven =
                instant.atZone(ZoneOffset.ofHours(7));

        System.out.println("utc = " + instant);
        System.out.println("localPlus7 = " +
                plusSeven.toLocalDateTime());
        System.out.println("nanoPart = " + plusSeven.getNano());
        System.out.println("sameInstant = " +
                instant.equals(plusSeven.toInstant()));
    }
}
```

```bash
javac ZoneNanosecondDemo.java
java ZoneNanosecondDemo
```

```text
utc = 2026-07-01T12:00:00.000000321Z
localPlus7 = 2026-07-01T19:00:00.000000321
nanoPart = 321
sameInstant = true
```

Here we convert to fixed offset `+07:00` for deterministic output; neither the `Instant` nor the nanosecond fraction is altered or lost. In real systems with daylight saving rules, choose the proper `ZoneId` rather than assuming a fixed year-round offset. A `LocalDateTime` with nine nanosecond digits is still **not a UTC timestamp** without an offset/zone.

## 12. Converting `ChronoUnit`/`TimeUnit` and Overflow

`ChronoUnit.NANOS.between(start, end)` computes whole nanoseconds between two points if it fits in `long`; `Duration.between(start,end).toNanos()` yields the same result for small intervals. `TimeUnit` supports converting nano/micro/milli/second when interoperating with `java.util.concurrent` APIs.

Save `NanosecondUnitsDemo.java`:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.concurrent.TimeUnit;

public class NanosecondUnitsDemo {
    public static void main(String[] args) {
        Instant start =
                Instant.parse("2026-01-01T00:00:00Z");
        Instant end = start.plusNanos(1_234_567);

        Duration diff = Duration.between(start, end);

        System.out.println("chronoNanos = " +
                ChronoUnit.NANOS.between(start, end));
        System.out.println("durationNanos = " + diff.toNanos());
        System.out.println("durationMillis = " + diff.toMillis());
        System.out.println("timeUnitMillis = " +
                TimeUnit.NANOSECONDS.toMillis(1_234_567));
        System.out.println("fiveMillisNanos = " +
                TimeUnit.MILLISECONDS.toNanos(5));
    }
}
```

```bash
javac NanosecondUnitsDemo.java
java NanosecondUnitsDemo
```

```text
chronoNanos = 1234567
durationNanos = 1234567
durationMillis = 1
timeUnitMillis = 1
fiveMillisNanos = 5000000
```

A total of `1,234,567 ns` contains only **1 whole millisecond**. Do not assume `toMillis()` preserves the remaining nanoseconds. `Duration.toNanos()` can throw `ArithmeticException` on overflow; some `TimeUnit` conversions instead saturate at `Long.MIN_VALUE`/`MAX_VALUE`. Always check the contract of the API you are calling rather than assuming all conversions behave identically.

## 13. Testing Nanosecond Logic with `Clock.fixed` and `offset`

Testing deadlines, TTLs, validity windows, or token expiration with `Thread.sleep(...)` leads to flaky tests. Inject a clock source into the code instead.

Save `FixedClockExpiryDemo.java`:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

public class FixedClockExpiryDemo {
    private final Clock clock;

    public FixedClockExpiryDemo(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiry) {
        return !Instant.now(clock).isBefore(expiry);
    }

    public static void main(String[] args) {
        Instant created =
                Instant.parse("2026-09-01T00:00:00.000000123Z");
        Instant expiry = created.plusNanos(750_000_000);

        Clock original = Clock.fixed(created, ZoneOffset.UTC);
        Clock before = Clock.offset(
                original, Duration.ofNanos(749_999_999));
        Clock at = Clock.offset(
                original, Duration.ofNanos(750_000_000));
        Clock after = Clock.offset(
                original, Duration.ofNanos(750_000_001));

        System.out.println("before = " +
                new FixedClockExpiryDemo(before).isExpired(expiry));
        System.out.println("at = " +
                new FixedClockExpiryDemo(at).isExpired(expiry));
        System.out.println("after = " +
                new FixedClockExpiryDemo(after).isExpired(expiry));
    }
}
```

```bash
javac FixedClockExpiryDemo.java
java FixedClockExpiryDemo
```

```text
before = false
at = true
after = true
```

The test clearly defines the rule **expires when `now >= expiry`**. The boundaries 1 ns before, exactly at, and 1 ns after the deadline are verified using **simulated values**, independent of real clock resolution. Do not conflate the ability to unit-test a 1 ns comparison with a machine's ability to measure two physical events 1 ns apart.

If you need to test timeout algorithms based on `System.nanoTime()`, consider a separate abstraction for the elapsed-time source (such as `LongSupplier`) and control its ticks in tests. `Clock.fixed` is a **fixed calendar clock**, not an appropriate substitute for real elapsed-time measurement in benchmarks.

## 14. Timestamps Do Not Guarantee Unique IDs or Strictly Increasing Order

Two calls to `Instant.now()` can return the same value if the source resolution is too coarse; truncating to milliseconds increases collisions further. Wall clocks can also be adjusted, so they are not a source of global total ordering across servers.

Example intentionally creating two identical timestamps with a fixed clock, save `TimestampCollisionDemo.java`:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

public class TimestampCollisionDemo {
    public static void main(String[] args) {
        Instant original =
                Instant.parse("2026-03-04T05:06:07.123456789Z");
        Clock fixed = Clock.fixed(original, ZoneOffset.UTC);
        Clock millis = Clock.tick(fixed, Duration.ofMillis(1));

        Instant first = Instant.now(millis);
        Instant second = Instant.now(millis);

        System.out.println("first = " + first);
        System.out.println("second = " + second);
        System.out.println("same = " + first.equals(second));
    }
}
```

```bash
javac TimestampCollisionDemo.java
java TimestampCollisionDemo
```

```text
first = 2026-03-04T05:06:07.123Z
second = 2026-03-04T05:06:07.123Z
same = true
```

Do not use timestamps as unique keys when the domain requires strict uniqueness. Use a database sequence, UUID, or another ID generated under an explicit contract. When **total ordering** across multiple machines is required, add sequences, logical clocks, or transaction ordering; merely printing 9 fractional digits on a timestamp does not solve distributed ordering.

## 15. Storage, JSON, and Databases: Verify Precision End-to-End

When persisting timestamps with nanoseconds, data loss can occur at several hops:

1. `Instant` in Java holds up to 9 fractional digits.
2. A serializer might write ISO-8601 with minimal digits, or coerce to `long epochMillis`.
3. A database timestamp column might limit precision to ms/µs/ns depending on the engine, column type, and schema declaration.
4. JDBC/ORM mappings might convert types, alter offsets/zones, or apply rounding/truncation.
5. A JSON consumer might parse only milliseconds and convert back to `Instant`.

**Never guess column precision from the name `TIMESTAMP` or `DATETIME` alone.** Check the specific DB/driver and run a round-trip test with `.123456789`. If one layer keeps only microseconds, raw `Instant` comparisons before and after will fail unless normalized under a shared precision policy.

API documentation should clearly specify:

- UTC epoch or local date-time? Is offset/zone included?
- How many fractional-second digits are supported at most?
- When digits exceed capacity, truncate or round? Are negative/pre-epoch values handled properly?
- Are parse/format behaviors consistent? Do they preserve order and the actual point in time?
- Is the timestamp an identifier key or merely observational metadata?

`Instant.toString()` does not guarantee always printing 9 digits: Java may output `.123Z`, `.123456Z`, or `.123456789Z` depending on the value. If a protocol strictly requires fixed length, use `DateTimeFormatterBuilder.appendFraction(ChronoField.NANO_OF_SECOND, 9, 9, true)` with a valid zone/offset. Formatting with 9 digits still **does not increase the source's accuracy**.

## 16. Common Misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| `Instant.getNano()` is total nanos since epoch | It is only the nano component within the second, 0 to 999,999,999 |
| A timestamp string has 9 digits ⇒ clock measures to 1 ns accuracy | Only proves representational granularity |
| Every call to `Instant.now()` returns a different value | Not guaranteed |
| `Clock.systemUTC()` always uses a 1 ns resolution source | Uses the best source the system supports; resolution can be coarser |
| `Clock.tickMillis` makes the machine clock more accurate | Only truncates to millisecond ticks, potentially reducing granularity |
| `System.currentTimeMillis()` always updates every 1 ms | Granularity depends on the OS |
| `System.nanoTime()` is a UTC timestamp | Origin is arbitrary; only take differences within one JVM |
| Comparing raw `nanoTime` from two JVMs | No guaranteed shared origin |
| Checking timeout with `nowNano >= startNano + timeout` | Risk of overflow; compare the difference instead |
| `Duration.getNano()` is total nanos | Only the nano component; use `toNanos()` if appropriate |
| `Duration.toNanos()` never overflows | Can throw `ArithmeticException` |
| `Instant.toEpochMilli()` preserves nanoseconds | Drops anything below milliseconds |
| `truncatedTo(MILLIS)` rounds | It truncates fractional parts toward the unit boundary |
| A `LocalDateTime` with 9 digits is a UTC instant | Lacks offset/zone to define a timeline point |
| Timestamps are always monotonic and unique | Wall clocks can be adjusted and values can collide |
| A 1 ns sleep test suffices to test a 1 ns deadline | Scheduler and timer resolution do not guarantee this; use fixed/offset clocks |
| A single `nanoTime()` measurement suffices for benchmarking | Requires multi-iteration methodology, warm-up, and environment analysis |

## 17. Exercises with Solutions

**Exercise 1.** Three events occur within the same second, offset from a fixed reference by `100 ns`, `500 ns`, and `900 ns`. Sort them ascending using `Instant` and compute the offset between the first two events.

**Exercise 2.** Convert all three points to `epoch milliseconds`. Why can the count of distinct `epochMillis` values be 1 even though all three `Instant`s differ?

**Exercise 3.** You need to measure how long a block of code runs. Explain why `System.nanoTime()` differs semantically from `Instant.now()` and why raw `nanoTime` must not be stored as a record creation timestamp.

**Exercise 4.** You need to test a token expiring right at a timestamp with nanosecond precision. Write logic using `Clock.fixed`/`offset` instead of `Thread.sleep`.

**Exercise 5.** An API receives `"2026-08-01T00:00:00.123456789Z"` yet returns `epochMillis`. Describe the unrecoverable information and design a clear storage contract if nanoseconds must be preserved.

Save solutions for exercises 1–2 in `NanosecondPractice.java`:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

public class NanosecondPractice {
    public static void main(String[] args) {
        Instant base =
                Instant.parse("2026-09-01T00:00:00Z");

        List<Instant> input = List.of(
                base.plusNanos(900),
                base.plusNanos(100),
                base.plusNanos(500)
        );

        List<Instant> sorted = input.stream()
                .sorted()
                .toList();

        List<Long> offsets = sorted.stream()
                .map(i -> Duration.between(base, i).toNanos())
                .toList();

        long gap = Duration.between(
                sorted.get(0), sorted.get(1)).toNanos();

        long uniqueMillis = sorted.stream()
                .map(Instant::toEpochMilli)
                .distinct()
                .count();

        System.out.println("offsets = " + offsets);
        System.out.println("firstGap = " + gap);
        System.out.println("uniqueEpochMillis = " + uniqueMillis);
    }
}
```

```bash
javac NanosecondPractice.java
java NanosecondPractice
```

```text
offsets = [100, 500, 900]
firstGap = 400
uniqueEpochMillis = 1
```

The three `Instant`s sort accurately by nanosecond offset; after converting to milliseconds they all fall within **one millisecond bucket**. Exercise 3: use `nanoTime` for duration, `Instant` for UTC timestamps. Exercise 4: see `FixedClockExpiryDemo`. Exercise 5: store `(seconds, nanos)` pairs or an ISO-8601 string with a precision contract, avoiding coercing everything to epoch milliseconds.

## 18. Adoption Checklist

- Am I modeling an **instant**, a **local date-time**, or a **duration**?
- Have I confused `Instant`'s representational precision with clock resolution or accuracy?
- Have I verified the real environment's clock source and documented its limits?
- Does elapsed-time measurement inside the JVM use differences of `System.nanoTime()`?
- Have I avoided comparing raw `nanoTime` across JVMs or using it as a UTC timestamp?
- Do timeouts use `now - start >= timeout` instead of comparing against `start + timeout`, which can overflow?
- If converting down to millis/micros, have I documented the discarded nanosecond fraction and rounding/truncation policy?
- Do timestamps stored across database/JSON/API layers share the same bidirectional precision contract?
- Have I avoided confusing `Duration.getNano()` with `toNanos()` or overlooking overflow?
- If a zone is needed, have I chosen `Instant`/`OffsetDateTime`/`ZonedDateTime` with the right semantics?
- If uniqueness or ordering is needed, is there an independent ID/sequence/logical ordering?
- Do nanosecond-boundary unit tests inject `Clock.fixed`/`offset` and assert deterministic output?
- Is performance evaluated with proper methodology rather than a single ad-hoc measurement?

## 19. Current Java Documentation

- Oracle Java SE 26 — `Instant`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html
- Oracle Java SE 26 — `Duration`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html
- Oracle Java SE 26 — `Clock`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html
- Oracle Java SE 26 — `System.currentTimeMillis` and `System.nanoTime`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html
- Oracle Java SE 26 — `ChronoUnit`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoUnit.html
- Oracle Java SE 26 — `TimeUnit`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/TimeUnit.html
- Oracle Java SE 26 — `DateTimeFormatterBuilder`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html

**Conclusion:** `Instant` and `Duration` can represent nanoseconds, yet **the system clock does not promise 1-nanosecond measurement accuracy**. `Instant.now(clock)` is for UTC points in time, and `System.nanoTime()` is for measuring execution intervals within a single JVM. When converting to milliseconds or passing across storage/API boundaries, specify the lost granularity. Timestamps do not substitute for a reliable ID or ordering mechanism.
