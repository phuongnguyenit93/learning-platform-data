# Epoch Second, Epoch Milli, and the Nanosecond Part in Java Instant

## Objectives

The same point in time can be described by seconds since the epoch, milliseconds since the epoch, or an epoch-second + nano-of-second pair. However, they **differ in units and precision**. If a millisecond value is interpreted as seconds, the time will be drastically off; if only milliseconds are kept, sub-millisecond data may be lost.

This lesson helps you:

1. Explain the Java epoch as 1970-01-01T00:00:00Z.
2. Correctly use Instant.ofEpochSecond, Instant.ofEpochMilli, getEpochSecond, getNano, and toEpochMilli.
3. Understand the structure of Instant as a `long` epoch-second and a non-negative `int` nano-of-second.
4. Normalize a negative nanoAdjustment or one greater than one billion.
5. Handle pre-1970 data using Math.floorDiv/floorMod rather than semantically inaccurate integer division.
6. Detect precision loss and overflow when converting timestamps.
7. Choose JSON/DB storage approaches with an explicit contract for units and resolution.
8. Avoid confusing Instant with offsets, System.nanoTime, or physical clock accuracy.

**Version and Special Note:** java.time.Instant was introduced in Java 8 and remains applicable in modern JDKs. All standalone examples below run on Java 17+; where `record` (Java 16+) is used, the lesson notes the version. Legacy APIs and habits are not used.

## 1. Epoch and Units

The epoch is the reference point 1970-01-01T00:00:00Z. In Java's Instant representation, points after the epoch are positive, and points before the epoch are negative.

| Point in Time | Epoch-second | Epoch-milli |
|---|---:|---:|
| 1969-12-31T23:59:59Z | -1 | -1000 |
| 1969-12-31T23:59:59.999Z | -1 | -1 |
| 1970-01-01T00:00:00Z | 0 | 0 |
| 1970-01-01T00:00:00.001Z | 0 | 1 |
| 1970-01-01T00:00:01Z | 1 | 1000 |

Factors to remember: **1 second = 1000 milliseconds = 1,000,000 microseconds = 1,000,000,000 nanoseconds**. One millisecond equals one million nanoseconds; one microsecond equals one thousand nanoseconds.

A number such as 1700000000 does not declare whether it is seconds or milliseconds. Guessing the unit based solely on the number of digits is unreliable, especially with historical data or small timestamps in unit tests. The source contract must define the unit.

The epoch is a timeline milestone, **not a local clock**. Changing ZoneId/ZoneOffset for display does not alter the Instant or its epoch numbers.

## 2. Instant Stores Two Components

According to the Javadoc, the `java.time.Instant` model consists of:

- **epochSecond**, type `long`: whole seconds from the epoch.
- **nanoOfSecond**, type `int`: nanoseconds since the start of the second, in the range 0..999999999.

~~~text
Instant = (epochSecond: long, nanoOfSecond: int)
0 <= nanoOfSecond < 1_000_000_000

1970-01-01T00:00:03.123456789Z
  epochSecond=3
  nanoOfSecond=123456789

1969-12-31T23:59:59.999999999Z
  epochSecond=-1
  nanoOfSecond=999999999
~~~

The second point in time is **only 1 nanosecond before the epoch**, even though epochSecond=-1. The nano-of-second component remains non-negative. It is neither the total nanoseconds since 1970 nor a signed nanosecond part.

The mathematical formula for its meaning is `epochSecond + nanoOfSecond/1,000,000,000` seconds. **Do not use double to store that formula** when nanosecond accuracy is required, because floating-point numbers cannot accurately represent every nanosecond at large epoch values.

Instant is immutable, thread-safe, and value-based. Use equals/compareTo to compare two Instants; do not rely on reference identity or `synchronized` on an Instant instance.

## 3. Important APIs

| API | Data Type | Meaning |
|---|---|---|
| Instant.EPOCH | Instant | Reference point 1970-01-01T00:00:00Z |
| Instant.ofEpochSecond(s) | long seconds | Creates point at `s` seconds, nano=0 |
| Instant.ofEpochSecond(s, nanoAdjustment) | two longs | Normalizes seconds and nanosecond adjustment |
| Instant.ofEpochMilli(ms) | long milliseconds | Creates point from epoch-millis |
| instant.getEpochSecond() | long seconds | Normalized seconds component |
| instant.getNano() | int nanos | Nanosecond component from 0 to 999999999 |
| instant.toEpochMilli() | long milliseconds | May drop sub-1 ms fraction and overflow |
| instant.plusNanos(n) | Instant | Creates a new point after adding `n` nanoseconds |
| instant.truncatedTo(MILLIS) | Instant | Truncates precision down to milliseconds |
| instant.atOffset(offset) | OffsetDateTime | Represents the same timeline point at an offset |
| instant.atZone(zone) | ZonedDateTime | Represents the same timeline point in a zone |

The two lines below have **the same input number but represent different points in time**:

~~~java
// Code snippet; requires import java.time.Instant.
Instant fromSeconds = Instant.ofEpochSecond(1_700_000_000L);
Instant fromMillis = Instant.ofEpochMilli(1_700_000_000L);
~~~

Factories do not guess units. Do not pass epoch seconds into `ofEpochMilli` or vice versa.

## 4. Complete Example 1 — Comparing Seconds, Millis, and Nanos

Create file **EpochUnitsDemo.java**:

~~~java
import java.time.Instant;

public class EpochUnitsDemo {
    public static void main(String[] args) {
        Instant precise = Instant.ofEpochSecond(
                1_700_000_000L, 123_456_789L);
        Instant millisOnly =
                Instant.ofEpochMilli(1_700_000_000_123L);
        Instant secondsOnly =
                Instant.ofEpochSecond(1_700_000_000L);

        System.out.println("precise=" + precise);
        System.out.println("epochSeconds=" + precise.getEpochSecond());
        System.out.println("nanoOfSecond=" + precise.getNano());
        System.out.println("epochMillis=" + precise.toEpochMilli());
        System.out.println("millisOnly=" + millisOnly);
        System.out.println("secondsOnly=" + secondsOnly);
        System.out.println("preciseEqualsMillis="
                + precise.equals(millisOnly));
        System.out.println("milliRoundTrip="
                + Instant.ofEpochMilli(millisOnly.toEpochMilli())
                        .equals(millisOnly));
    }
}
~~~

Run with JDK 17+:

~~~text
javac --release 17 EpochUnitsDemo.java
java EpochUnitsDemo
~~~

Expected stdout:

~~~text
precise=2023-11-14T22:13:20.123456789Z
epochSeconds=1700000000
nanoOfSecond=123456789
epochMillis=1700000000123
millisOnly=2023-11-14T22:13:20.123Z
secondsOnly=2023-11-14T22:13:20Z
preciseEqualsMillis=false
milliRoundTrip=true
~~~

`precise` has a nano part of 123456789, whereas `millisOnly` only has 123000000 nanoseconds. Two Instants can share the same epoch-milli and still be different. When an Instant is already accurate only to milliseconds, `ofEpochMilli(toEpochMilli(...))` recovers it; this **does not hold for any Instant with a sub-millisecond nanosecond fraction**.
## 5. NanoAdjustment: Can Be Negative or Exceed One Billion

The second parameter of `Instant.ofEpochSecond(long epochSecond, long nanoAdjustment)` is a **nanosecond adjustment amount**, not the final nano-of-second field. The JDK allows `nanoAdjustment` to be negative or greater than 999999999, normalizing both seconds and nanoseconds afterward.

~~~java
// Code snippet: same Instant, 3 seconds and 1 nanosecond after epoch.
Instant.ofEpochSecond(3, 1);
Instant.ofEpochSecond(4, -999_999_999);
Instant.ofEpochSecond(2, 1_000_000_001);
~~~

Normalization logic:

~~~text
secondNormalized = s + floorDiv(n, 1_000_000_000)
nanoNormalized   = floorMod(n, 1_000_000_000)

0 <= nanoNormalized < 1_000_000_000
~~~

Use Java Time factories to check range and overflow instead of doing unchecked `long` addition yourself. To advance an Instant by 500 ns, use `instant.plusNanos(500)`; meanwhile, `with(ChronoField.NANO_OF_SECOND, value)` **replaces the nano field within the valid bounds**, rather than adding nanoseconds across second boundaries.

## 6. Negative Epoch: Why Is the Nanosecond Part Still Non-Negative?

A point just 1 ns before the epoch:

~~~text
Instant.ofEpochSecond(0, -1)
= 1969-12-31T23:59:59.999999999Z

getEpochSecond() = -1
getNano() = 999999999
toEpochMilli() = -1
~~~

The normalized seconds+nanos pair is (-1, 999999999), **not** (0, -1). `getNano` is not a signed nanosecond count.

For negative epoch-millis, Java integer division with `/` rounds **toward 0**. For example:

~~~text
-1001 / 1000 = -1
Math.floorDiv(-1001, 1000) = -2
Math.floorMod(-1001, 1000) = 999

-1001 ms = -2 s + 999 ms
          = epochSecond=-2, nanoOfSecond=999000000
~~~

When you need to split negative milliseconds into a seconds+nanos pair, use `floorDiv` and `floorMod`:

~~~java
// Code snippet: epochMillis of type long.
long s = Math.floorDiv(epochMillis, 1000L);
long remainder = Math.floorMod(epochMillis, 1000L);
Instant restored = Instant.ofEpochSecond(
        s, remainder * 1_000_000L);
~~~

If you only need to create an Instant, call `Instant.ofEpochMilli(epochMillis)` directly. Never replace `getEpochSecond` with `toEpochMilli()/1000` in general: for -1 ms, `getEpochSecond=-1`, whereas `long` division `-1/1000=0`.

## 7. Complete Example 2 — Normalization and Pre-Epoch Points

Create file **NegativeEpochDemo.java**:

~~~java
import java.time.Instant;

public class NegativeEpochDemo {
    public static void main(String[] args) {
        Instant a = Instant.ofEpochSecond(3, 1);
        Instant b = Instant.ofEpochSecond(4, -999_999_999);
        Instant c = Instant.ofEpochSecond(2, 1_000_000_001);

        System.out.println("normalized=" + a);
        System.out.println("sameThree=" + (a.equals(b) && b.equals(c)));

        Instant before = Instant.ofEpochSecond(0, -1);
        System.out.println("before=" + before);
        System.out.println("before.seconds=" + before.getEpochSecond());
        System.out.println("before.nanos=" + before.getNano());
        System.out.println("before.millis=" + before.toEpochMilli());

        Instant negativeMilli = Instant.ofEpochMilli(-1001);
        System.out.println("negativeMilli=" + negativeMilli);
        System.out.println("negativeMilli.seconds="
                + negativeMilli.getEpochSecond());
        System.out.println("negativeMilli.nanos="
                + negativeMilli.getNano());

        long ms = -1001;
        long seconds = Math.floorDiv(ms, 1000L);
        long remainder = Math.floorMod(ms, 1000L);
        Instant rebuilt = Instant.ofEpochSecond(
                seconds, remainder * 1_000_000L);

        System.out.println("floorDiv=" + seconds);
        System.out.println("floorMod=" + remainder);
        System.out.println("rebuiltEquals=" + rebuilt.equals(negativeMilli));
        System.out.println("integerDiv=" + (ms / 1000L));
    }
}
~~~

Run:

~~~text
javac --release 17 NegativeEpochDemo.java
java NegativeEpochDemo
~~~

Stdout:

~~~text
normalized=1970-01-01T00:00:03.000000001Z
sameThree=true
before=1969-12-31T23:59:59.999999999Z
before.seconds=-1
before.nanos=999999999
before.millis=-1
negativeMilli=1969-12-31T23:59:58.999Z
negativeMilli.seconds=-2
negativeMilli.nanos=999000000
floorDiv=-2
floorMod=999
rebuiltEquals=true
integerDiv=-1
~~~

The example verifies that `nanoAdjustment` can be negative, while `getNano` is always non-negative. The -1001 ms value requires `floorDiv=-2` to match the normalized pair.
## 8. toEpochMilli Loses Sub-Millisecond Resolution

An Instant can have up to 9 digits in its nanosecond part. However, `toEpochMilli` returns a `long` in milliseconds, thereby discarding anything smaller than a millisecond:

~~~text
2024-04-05T06:07:08.123456789Z
                  123 ms + 456789 ns remainder

toEpochMilli() -> only preserves up to 123 ms in the second
ofEpochMilli(...) -> 2024-04-05T06:07:08.123Z
~~~

The difference from the source is **456789 ns**. This is not rounding to the nearest millisecond.

### Negative Timestamps: Do Not Round Toward 0 Like Floating-Point

For an Instant just 1 ns before the epoch:

~~~text
Before: 1969-12-31T23:59:59.999999999Z (-1 ns)
toEpochMilli() = -1
After:  1969-12-31T23:59:59.999Z (-1 ms)
~~~

The restored Instant is **999999 ns** earlier than the source. Do not simulate `toEpochMilli` by casting to `double` or dividing `long` toward 0; use standard APIs and test negative milestones explicitly.

### When Intentionally Reducing Precision

- `instant.truncatedTo(ChronoUnit.MILLIS)` returns an **Instant** with sub-millisecond parts stripped.
- `instant.toEpochMilli()` returns a **long** in milliseconds.
- `Instant.ofEpochMilli(ms)` restores the millisecond point; it cannot reconstruct lost nanoseconds.
- To round according to business rules, explicitly implement round-half-up, ceil, or floor per contract rather than assuming `toEpochMilli` rounds to the nearest millisecond.

Two Instants with the same epoch-milli count can still be unequal, because they differ in their sub-millisecond nanosecond parts.

## 9. Complete Example 3 — Losing Nanoseconds and Shifting the Point in Time

Create file **PrecisionLossDemo.java**:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

public class PrecisionLossDemo {
    public static void main(String[] args) {
        Instant original = Instant.parse(
                "2024-04-05T06:07:08.123456789Z");
        long epochMillis = original.toEpochMilli();

        Instant fromMillis = Instant.ofEpochMilli(epochMillis);
        Instant truncated = original.truncatedTo(ChronoUnit.MILLIS);
        long remainderNanos =
                Duration.between(fromMillis, original).toNanos();

        System.out.println("original=" + original);
        System.out.println("fromMillis=" + fromMillis);
        System.out.println("truncated=" + truncated);
        System.out.println("equalAfterRoundTrip="
                + original.equals(fromMillis));
        System.out.println("truncatedMatches="
                + truncated.equals(fromMillis));
        System.out.println("lostNanos=" + remainderNanos);
        System.out.println("after500Nanos="
                + original.plusNanos(500));

        Instant tinyNegative = Instant.ofEpochSecond(0, -1);
        System.out.println("tinyNegative.milli="
                + tinyNegative.toEpochMilli());
        System.out.println("tinyNegative.roundTrip="
                + Instant.ofEpochMilli(tinyNegative.toEpochMilli()));
    }
}
~~~

Run:

~~~text
javac --release 17 PrecisionLossDemo.java
java PrecisionLossDemo
~~~

Stdout:

~~~text
original=2024-04-05T06:07:08.123456789Z
fromMillis=2024-04-05T06:07:08.123Z
truncated=2024-04-05T06:07:08.123Z
equalAfterRoundTrip=false
truncatedMatches=true
lostNanos=456789
after500Nanos=2024-04-05T06:07:08.123457289Z
tinyNegative.milli=-1
tinyNegative.roundTrip=1969-12-31T23:59:59.999Z
~~~

The `.123456789` part becomes `.123` after going through millis; `plusNanos` creates a new Instant without modifying `original`. For negative timestamps, converting to millis can shift the restored point nearly one millisecond into the past.

## 10. Epoch Nanoseconds Are Not getNano

`getNano` is only the nanoseconds **within the second**, repeating `0..999999999` each second. For example, if `epochSecond=100` and `nano=250000000`, the total epoch nanoseconds is 100250000000, not 250000000.

Do not take `getNano` alone as a timestamp ID or to compare across the full timeline. You must keep `epochSecond`.

A `long` epoch-nanos value has a **much shorter time span than Instant**. Instant in the core API does not provide a `toEpochNano()` returning `long`. If you compute it manually:

~~~java
// ANTI-EXAMPLE: long arithmetic can overflow.
long total = instant.getEpochSecond() * 1_000_000_000L
        + instant.getNano();
~~~

very large numbers can overflow silently. Within the bounded `long` range, use `Math.multiplyExact`/`Math.addExact` to detect overflow. If larger numbers are needed, use `BigInteger` or store the `seconds+nanos` pair.

~~~java
// Code snippet, with import java.math.BigInteger.
BigInteger total = BigInteger.valueOf(
        instant.getEpochSecond())
        .multiply(BigInteger.valueOf(1_000_000_000L))
        .add(BigInteger.valueOf(instant.getNano()));
~~~

`BigInteger` supports negative total epoch nanos before 1970 and does not overflow like `long`. Do not confuse total epoch nanos with the `nanoAdjustment` accepted by `Instant.ofEpochSecond`.
## 11. When an Exact Round-Trip Is Needed, Store Seconds + Nanos

A transparent data structure is:

~~~text
epochSecond: long
nanoOfSecond: int (0..999999999)
~~~

It preserves the full fractional part and does not lose pre-epoch points. For Java 17+, a `record` is a concise DTO type:

~~~java
// Java 17+ snippet; requires import java.time.Instant.
record EpochParts(long seconds, int nanos) {
    EpochParts {
        if (nanos < 0 || nanos >= 1_000_000_000) {
            throw new IllegalArgumentException("invalid nanos");
        }
    }
    Instant toInstant() {
        return Instant.ofEpochSecond(seconds, nanos);
    }
    static EpochParts from(Instant instant) {
        return new EpochParts(instant.getEpochSecond(), instant.getNano());
    }
}
~~~

**The DTO's `nanos` field is a normalized nano-of-second**, not a signed `nanoAdjustment`. If a source sends a negative `nanoAdjustment`, create an Instant via `ofEpochSecond` and then extract `getEpochSecond`/`getNano` to normalize before storing.

| Criterion | seconds+nanos Pair | Single `long` epoch-millis |
|---|---|---|
| Resolution | Nanosecond | Millisecond |
| Number of fields | 2 | 1 |
| Recovers sub-millisecond Instant | Yes | No |
| Pre-1970 points | Negative seconds, non-negative nanos | Signed millis |
| Range | Instant domain | Bounded by `long` millis |
| Common errors | Negative/unnormalized nanos | Confusing seconds/millis, precision loss |

When another protocol also uses two `seconds+nanos` fields, you still must verify its contract regarding year limits, numeric ranges, leap seconds, and field definitions. Do not assume every Timestamp type matches `java.time.Instant` identically.

### When Putting Data into a DB or JSON

Do not store `seconds`, `nanos`, and `millis` as three independent sources of truth without synchronization rules; `millis` may mismatch due to losing the sub-millisecond fraction. Choose one canonical form and derive others when needed.

When a backend requires nanosecond-accurate timestamps but the database only has microsecond resolution, you must choose an appropriate schema/encoding or accept precision loss under an explicit contract. Test round-trips with a `.123456789` fraction and negative milestones, rather than testing only whole-second timestamps.

## 12. Complete Example 4 — record and BigInteger

Create file **EpochPartsDemo.java**:

~~~java
import java.math.BigInteger;
import java.time.Instant;

public class EpochPartsDemo {
    record EpochParts(long seconds, int nanos) {
        EpochParts {
            if (nanos < 0 || nanos >= 1_000_000_000) {
                throw new IllegalArgumentException(
                        "nanos out of range");
            }
        }

        Instant toInstant() {
            return Instant.ofEpochSecond(seconds, nanos);
        }

        static EpochParts from(Instant instant) {
            return new EpochParts(
                    instant.getEpochSecond(), instant.getNano());
        }

        BigInteger epochNanoseconds() {
            return BigInteger.valueOf(seconds)
                    .multiply(BigInteger.valueOf(1_000_000_000L))
                    .add(BigInteger.valueOf(nanos));
        }
    }

    public static void main(String[] args) {
        Instant source = Instant.ofEpochSecond(0, -1);
        EpochParts fields = EpochParts.from(source);

        System.out.println("parts=" + fields);
        System.out.println("roundTrip=" + fields.toInstant());
        System.out.println("equal=" + source.equals(fields.toInstant()));
        System.out.println("epochNanos=" + fields.epochNanoseconds());

        EpochParts positive = EpochParts.from(
                Instant.ofEpochSecond(100, 250_000_000));
        System.out.println("positiveNanos="
                + positive.epochNanoseconds());

        try {
            new EpochParts(3, -1);
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidParts=IllegalArgumentException");
        }
    }
}
~~~

Run:

~~~text
javac --release 17 EpochPartsDemo.java
java EpochPartsDemo
~~~

Stdout:

~~~text
parts=EpochParts[seconds=-1, nanos=999999999]
roundTrip=1969-12-31T23:59:59.999999999Z
equal=true
epochNanos=-1
positiveNanos=100250000000
invalidParts=IllegalArgumentException
~~~

Even though total epoch nanos is -1, the `nanos` part in the DTO remains non-negative. The record validates data before storing; `BigInteger` computes total nanos accurately without relying on 64-bit limits across the entire Instant domain.

## 13. Overflow and Time Range Limits

Java Instant has a very wide date-time range, yet **not every Instant can be represented as a `long` epoch-milli**. Distinguish:

- **Instant.ofEpochSecond(Long.MAX_VALUE)**: the input is a valid `long` but outside Instant's range, throwing `DateTimeException`.
- **Instant.ofEpochSecond(s, nanoAdjustment)**: can throw `DateTimeException` when exceeding Instant's domain or `ArithmeticException` if arithmetic overflows.
- **Instant.MAX.toEpochMilli()**: the millisecond count does not fit in a `long`, throwing `ArithmeticException`.
- Multiplying `seconds * 1000` or `seconds * 1_000_000_000` in `long` can **overflow silently**.
- **Math.multiplyExact** and **Math.addExact** detect overflow if you must do arithmetic in `long`.

Do not use `Instant.MAX.toEpochMilli()` to find the maximum valid millisecond value. Do not assume that because a parser accepts a `long epochSecond`, the value creates a valid Instant; validate through Java Time factories.

For algorithms calculating duration between two distant points, APIs returning `long` nanos may also fail to fit the range. Check the `Duration`/`ChronoUnit` contract and use `BigInteger` or change representation when needed.
## 14. Clock, Precision, and Duration Measurement

Instant has a nanosecond component, yet **the ability to represent down to a nanosecond does not mean the physical clock is accurate to 1 ns**. `Clock.systemUTC` and `Instant.now` can rely on system sources with finite resolution or clock adjustments.

In unit tests, use `Clock.fixed` for deterministic timestamps:

~~~java
// Code snippet, requires import java.time.*.
Clock clock = Clock.fixed(
        Instant.parse("2024-01-01T00:00:00.123456789Z"),
        ZoneOffset.UTC);
Instant now = Instant.now(clock);
~~~

`Clock.fixed` returns the same Instant on every call. `ZoneOffset.UTC` only dictates how date-time is interpreted when using Clock with `LocalDate`/`LocalTime`; Instant itself stores no time zone.

### currentTimeMillis and nanoTime Are Not the Same

| API | Result | When to Use |
|---|---|---|
| System.currentTimeMillis() | `long` milliseconds from epoch per system clock | Raw millisecond timestamp |
| Instant.now(clock) | An Instant, with seconds + nanos | Event/deadline milestones |
| System.nanoTime() | Nanoseconds from an **arbitrary** origin, not epoch | Measuring elapsed time between two calls |
| Duration.between(a,b) | Duration between two points | When two Instants reflect the timeline accurately |

Despite having "nano" in its name, **System.nanoTime is not Unix nanoseconds**. Do not pass it into APIs expecting a UTC timestamp. When measuring program execution time within a process, use the difference between two `nanoTime` calls; never interpret a single value as a calendar date.

`System.nanoTime` is suitable for measuring elapsed time; `Instant.now` relies on a wall clock that is not guaranteed to be monotonic. Physical clocks can be adjusted, and actual accuracy depends on the OS, NTP, and hardware.

## 15. Complete Example 5 — Testing Clock and Overflow

Create file **EpochRangeAndClockDemo.java**:

~~~java
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.ZoneOffset;

public class EpochRangeAndClockDemo {
    public static void main(String[] args) {
        Instant source = Instant.parse(
                "2024-01-01T00:00:00.123456789Z");
        Clock fixed = Clock.fixed(source, ZoneOffset.UTC);
        Instant measured = Instant.now(fixed);

        System.out.println("clockInstant=" + measured);
        System.out.println("clockNanos=" + measured.getNano());
        System.out.println("clockMillis=" + measured.toEpochMilli());

        try {
            Instant.MAX.toEpochMilli();
        } catch (ArithmeticException expected) {
            System.out.println("maxMillis=ArithmeticException");
        }

        try {
            Instant.ofEpochSecond(Long.MAX_VALUE);
        } catch (DateTimeException expected) {
            System.out.println("hugeSeconds=DateTimeException");
        }

        try {
            Math.multiplyExact(Long.MAX_VALUE, 1000L);
        } catch (ArithmeticException expected) {
            System.out.println("multiply=ArithmeticException");
        }
    }
}
~~~

Run:

~~~text
javac --release 17 EpochRangeAndClockDemo.java
java EpochRangeAndClockDemo
~~~

Stdout:

~~~text
clockInstant=2024-01-01T00:00:00.123456789Z
clockNanos=123456789
clockMillis=1704067200123
maxMillis=ArithmeticException
hugeSeconds=DateTimeException
multiply=ArithmeticException
~~~

`Clock.fixed` makes stdout deterministic; this lesson does not promise that a real clock has 9 accurate nanosecond digits. The example also proves that a valid `long` is not necessarily a valid epoch-second, and a valid Instant is not necessarily convertible to epoch-milli.

## 16. Epoch Second Does Not Change When Changing Offset or Zone

Instant represents a point on the timeline. To display it in Vietnam or Paris time, use **atOffset** or **atZone**:

~~~java
// Code snippet.
Instant event = Instant.parse("2024-06-01T02:30:15.123456789Z");
OffsetDateTime vietnam = event.atOffset(ZoneOffset.ofHours(7));
ZonedDateTime paris = event.atZone(ZoneId.of("Europe/Paris"));
~~~

Both views have the same **toInstant()**, **getEpochSecond**, and **getNano** as `event`. Only the local date-time and offset differ.

**Anti-example:** `event.plusSeconds(7 * 3600)` is **not** how you convert the display to UTC+07. It creates a new Instant seven hours later, changing the event itself.

If you only have a `LocalDateTime`, you cannot yet derive an epoch-second because the offset/zone is missing:

~~~java
// Code snippet.
LocalDateTime local =
        LocalDateTime.of(2024, 6, 1, 9, 30, 15, 123_456_789);
ZoneOffset offset = ZoneOffset.ofHours(7);

long seconds = local.toEpochSecond(offset);
Instant instant = local.toInstant(offset);
~~~

`toEpochSecond(offset)` returns a `long` **only to second granularity**, without carrying nanos. `toInstant(offset)` preserves the fraction. If the context is a geographic region with DST, you must use `ZoneId` and choose a policy for gaps/overlaps instead of attaching a guessed offset.

## 17. Complete Example 6 — Same Epoch, Different Clocks

Create file **OffsetAndEpochDemo.java**:

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

public class OffsetAndEpochDemo {
    public static void main(String[] args) {
        Instant event = Instant.parse(
                "2024-06-01T02:30:15.123456789Z");

        OffsetDateTime vietnam =
                event.atOffset(ZoneOffset.ofHours(7));
        ZonedDateTime paris =
                event.atZone(ZoneId.of("Europe/Paris"));

        System.out.println("event=" + event);
        System.out.println("vietnam=" + vietnam);
        System.out.println("paris=" + paris);
        System.out.println("sameInstant="
                + (event.equals(vietnam.toInstant())
                    && event.equals(paris.toInstant())));

        LocalDateTime local = LocalDateTime.of(
                2024, 6, 1, 9, 30, 15, 123_456_789);
        ZoneOffset plusSeven = ZoneOffset.ofHours(7);

        System.out.println("converted=" + local.toInstant(plusSeven));
        System.out.println("secondsEqual="
                + (local.toEpochSecond(plusSeven)
                    == event.getEpochSecond()));
        System.out.println("nanosPreserved="
                + (local.toInstant(plusSeven).getNano()
                    == event.getNano()));
    }
}
~~~

Run:

~~~text
javac --release 17 OffsetAndEpochDemo.java
java OffsetAndEpochDemo
~~~

Stdout:

~~~text
event=2024-06-01T02:30:15.123456789Z
vietnam=2024-06-01T09:30:15.123456789+07:00
paris=2024-06-01T04:30:15.123456789+02:00[Europe/Paris]
sameInstant=true
converted=2024-06-01T02:30:15.123456789Z
secondsEqual=true
nanosPreserved=true
~~~

An Instant can be expressed under multiple offsets/zones without changing its epoch-second and nano-of-second. `LocalDateTime` needs a valid offset to convert into an Instant; with that offset, the nanosecond part is preserved by `toInstant`.
## 18. ISO Strings with Fractions: Reading 3, 6, and 9 Digits Correctly

The following strings are all ISO-8601 representations of an Instant, differing in their fraction:

~~~text
2024-01-01T00:00:00Z
2024-01-01T00:00:00.123Z
2024-01-01T00:00:00.123456Z
2024-01-01T00:00:00.123456789Z
~~~

| Fraction in String | getNano() |
|---|---:|
| None | 0 |
| .123 | 123000000 |
| .123456 | 123456000 |
| .123456789 | 123456789 |

**The string `.123` means 123 milliseconds, not 123 nanoseconds.** The number of fractional digits determines the place value of the decimal part. `Instant.toString` can print 0, 3, 6, or 9 fractional digits depending on the data, without promising all 9 digits every time. The length of the printed string does not prove the physical resolution of a clock.

When formatting timestamps only down to milliseconds, micro/nanosecond data can be truncated. If an accurate round-trip is required, use ISO strings with the full fraction or a `seconds+nanos` pair. Do not pass epoch seconds with a fractional part via `double` when the problem demands nanosecond precision: IEEE-754 `double` has precision limits.

### Comparison with Duration

`Duration.between(a,b)` computes elapsed time between two Instants. However, converting an entire Duration to `long` nanos can overflow if the duration is too large; do not use it in place of an unbounded `BigInteger` epoch-nanos value. Note that Duration and Instant are different data types: Duration is a **time span**, whereas Instant is a **point in time**.

## 19. JSON and Database Contracts

The following payloads have different precision:

~~~json
{
  "epochSecond": 1700000000,
  "nanoOfSecond": 123456789
}
~~~

~~~json
{
  "epochMillis": 1700000000123
}
~~~

The first payload retains full nanoseconds; the second only retains milliseconds. When designing an API, specify:

1. Are fields measured in seconds, milliseconds, microseconds, or nanoseconds?
2. Is the reference point the Unix epoch 1970-01-01T00:00:00Z or another epoch?
3. Are negative timestamps accepted, and what is the value range?
4. Is `nanoOfSecond` a **0..999999999** field, or an arbitrary `nanoAdjustment` that must be normalized?
5. Should unsupported fractional precision be truncated, rounded, or rejected?
6. Can clients read/write the full `long` without losing digits?

For example, frontends using JavaScript `Number` only represent integers accurately within a finite range; a very large `long` can lose low-order bits. When full 64-bit fidelity is needed, choose numeric strings or a serialization mechanism with a suitable contract.

### A Time Column Type Does Not Automatically Guarantee Nanoseconds

A SQL column named `TIMESTAMP` does not clearly tell whether it stores an `Instant` or `LocalDateTime`, whether it stores millis, micros, or nanos, or whether it retains the original `ZoneId`. Many databases and drivers only support partial fractional seconds. If you write `.123456789` and read back `.123456`, you have lost 789 ns.

Verify the real schema/driver and write round-trip tests with negative milestones and 9-digit fractional timestamps. Some applications can **accept** milli/micro resolution, but that should be an intentional decision rather than a side effect of calling `toEpochMilli`.

### Logs and Event Ordering

Two distinct events can share the same epoch-milli. Even two calls to `Instant.now()` can return the same timestamp if the clock lacks sufficient resolution. If strict event ordering is required, you may need a sequence ID, monotonic sequence, or separate protocol ordering rather than relying on timestamps alone.

Do not use `getNano()` as a unique ID: values `0..999999999` repeat every second.

## 20. Common Mistakes to Avoid

### 20.1. Mixing Up Seconds and Milliseconds

~~~java
// ANTI-EXAMPLE: the epochSeconds variable is actually in seconds.
Instant wrong = Instant.ofEpochMilli(epochSeconds);
~~~

Correct is `Instant.ofEpochSecond(epochSeconds)`. Include units in variable names to reduce errors.

### 20.2. Losing Nanoseconds When a Round-Trip Is Needed

~~~java
// ANTI-EXAMPLE when original contains sub-millisecond data.
Instant restored = Instant.ofEpochMilli(original.toEpochMilli());
~~~

If full precision must be preserved, use a `seconds+nanos` pair or an ISO encoding that retains the full fraction.

### 20.3. Assigning Negative Nanos to a Normalized DTO

`Instant.ofEpochSecond(0,-1)` accepts a negative `nanoAdjustment`, but the returned data pair is `(-1,999999999)`. Do not store `nanos=-1` under the name `nanoOfSecond`.

### 20.4. Dividing Negative Epoch Millis Using the `/` Operator

Java integer division rounds toward 0; it does not always match `getEpochSecond`. Use `floorDiv`/`floorMod` or the `Instant.ofEpochMilli` factory.

### 20.5. Assuming toEpochMilli Rounds to the Nearest Millisecond

It drops fractions smaller than 1 ms per its contract. Test negative timestamps like `-1 ns`, where the millisecond value is `-1` rather than `0`.

### 20.6. Multiplying Seconds by One Billion Without Checking Overflow

No `long` can store the entire epoch-nanos range of Instant. Use `Math.multiplyExact`/`BigInteger` if you need to compute total nanos.

### 20.7. Using System.nanoTime as a Unix Timestamp

`System.nanoTime` is for relative elapsed time; it contains no epoch date. Use `Instant.now(clock)` or an API providing epoch millis when an absolute point in time is needed.

### 20.8. Adding an Offset to an Instant Just to Display Local Time

Adding an offset alters the Instant. Use `atOffset`/`atZone` to keep the timeline point unchanged.

### 20.9. Treating 9 Nanosecond Digits as Proof of 1 ns Clock Precision

Instant can represent nanoseconds, but real clocks have resolution and accuracy limits. Use `Clock.fixed` for tests.

### 20.10. Calling Instant.MAX.toEpochMilli and Expecting a Valid long

Instant's domain is wider than 64-bit epoch millis. `toEpochMilli` can throw `ArithmeticException`.

## 21. Practical Checklist

- Does the field explicitly specify the unit: seconds/millis/micros/nanos?
- Does business logic need to distinguish events less than 1 ms apart?
- Can timestamps be negative (before 1970)?
- Is `nanos` a non-negative nano-of-second or a `nanoAdjustment` that needs normalization?
- Are `floorDiv`/`floorMod` used when splitting negative epoch millis?
- Is overflow detected when multiplying units or converting very distant Instants to epoch millis?
- Is the distinction between `System.nanoTime` and epoch time clear?
- When displaying in another region, is the same Instant preserved?
- Do JSON/DB serializers retain 9 fractional digits if needed?
- Do tests cover cases right before the epoch, 9-digit fractions, and large ranges?

## 22. Self-Check Exercises

**Question 1.** Are epoch-second 1 and epoch-milli 1 different?

*Answer:* Yes. The first is 1 second after the epoch; the second is 1 millisecond after the epoch.

**Question 2.** What does `Instant.ofEpochSecond(1,500000000)` represent?

*Answer:* 1970-01-01T00:00:01.500Z.

**Question 3.** What are `getEpochSecond` and `getNano` of `ofEpochSecond(0,-1)`?

*Answer:* -1 and 999999999, even though it is only one nanosecond before the epoch.

**Question 4.** Does `ofEpochMilli(-1)` have negative nanos?

*Answer:* No. `epochSecond=-1` and `nanoOfSecond=999000000`.

**Question 5.** Are two Instants with the same epoch-milli guaranteed to be `equals`?

*Answer:* No. They can differ in their sub-millisecond parts.

**Question 6.** Why is `Math.floorDiv` necessary when splitting negative epoch-millis?

*Answer:* Because normal `long` division rounds toward 0, whereas Instant's seconds/nanos pair is normalized with non-negative nanos.

**Question 7.** Are `Instant.ofEpochSecond(3,1)` and `Instant.ofEpochSecond(2,1000000001)` equal?

*Answer:* Yes, `nanoAdjustment` is normalized.

**Question 8.** Can `System.nanoTime` be used as Unix nanoseconds in JSON?

*Answer:* No. It is a relative counter meant for measuring duration.

**Question 9.** If a nanosecond-precise Instant is stored in a `long` epoch-milli, how can the full value be recovered?

*Answer:* It cannot be recovered once sub-millisecond data is dropped. You must store the extra nanos or keep another exact representation from the start.

**Question 10.** Does adding 7 hours to an Instant convert its display to Vietnam time?

*Answer:* No. It shifts the event on the timeline. Use `atOffset(+07:00)` or `atZone`.

## Current Official Documentation

- Oracle Java SE 25 — Instant: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Instant.html
- Oracle Java SE 25 — Clock: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Clock.html
- Oracle Java SE 25 — Duration: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Duration.html
- Oracle Java SE 25 — ZoneOffset: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneOffset.html
- Oracle Java SE 25 — OffsetDateTime: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/OffsetDateTime.html
- Oracle Java SE 25 — ChronoField: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/ChronoField.html
- Oracle Java SE 25 — ChronoUnit: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/ChronoUnit.html

**Conclusion:** Instant is a point on the timeline with an **epochSecond and non-negative nanoOfSecond** pair. A `long` epoch-milli is convenient, yet can drop sub-millisecond fractions and has range limits. For negative timestamps, normalize with `floorDiv`/`floorMod`; for high precision, store full `seconds+nanos`. Document units/precision in every API and avoid confusing display offsets with time addition.
