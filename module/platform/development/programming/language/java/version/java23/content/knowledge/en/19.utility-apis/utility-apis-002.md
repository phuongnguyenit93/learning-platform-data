# Negative, Zero, and Representation Limits for Time Intervals

`Duration` represents a directed amount of time: an interval can be positive, zero, or negative. `Instant` represents a point on the Java Time-Scale, with epoch `1970-01-01T00:00:00Z`. When computing the time between two points, a negative result is not automatically an error; it usually means the end point is before the start point. Conversely, when addition/subtraction exceeds the representable range, the API may throw `DateTimeException` or `ArithmeticException`.

In modern Java utility APIs, three tasks must be distinguished: checking the sign of a `Duration`, comparing two instants/durations without forcing conversion to smaller units, and explicitly handling cases where results exceed representation limits. This article uses standard `java.time` APIs according to Java SE 27 documentation; no preview flags or external libraries are required.

## 1. `Duration` Is a Directed Time Interval

`Duration` stores an amount of time in seconds and nanoseconds. It is not a calendar date/time pair, but a time length based on fixed units. `Duration.ofDays(1)` is always 24 hours (86,400 seconds), not the "next calendar day" in a time zone.

Three sign states can be checked directly:

| State | Check | Meaning |
| --- | --- | --- |
| Negative | `duration.isNegative()` | Length is less than 0 |
| Zero | `duration.isZero()` | No time distance |
| Positive | `duration.isPositive()` | Length is greater than 0 |

`isPositive()` has been available since Java 18; all three methods exist in JDK 27. Do not infer sign merely by inspecting `getNano()` or converting to milliseconds.

```java
import java.time.Duration;

public class DurationSignDemo {
    public static void main(String[] args) {
        Duration negative = Duration.ofNanos(-1);
        Duration zero = Duration.ZERO;
        Duration positive = Duration.ofMillis(250);

        printSign("negative", negative);
        printSign("zero", zero);
        printSign("positive", positive);
    }

    private static void printSign(String name, Duration value) {
        System.out.printf(
                "%s: negative=%s, zero=%s, positive=%s%n",
                name,
                value.isNegative(),
                value.isZero(),
                value.isPositive());
    }
}
```

Output:

```text
negative: negative=true, zero=false, positive=false
zero: negative=false, zero=true, positive=false
positive: negative=false, zero=false, positive=true
```

No `Duration` value is both negative and zero. Check `isZero()` separately if business logic needs to distinguish a zero timeout from a negative timeout.

## 2. How Negative `Duration` Storage Causes Confusion

`Duration` is stored as a `long` seconds and an `int` nano-of-second. The nano component is always in the range `0..999_999_999`, even when the total duration is negative. The negative sign is represented in the seconds component.

Example of a negative nanosecond:

```java
Duration value = Duration.ofNanos(-1);

System.out.println(value);             // PT-0.000000001S
System.out.println(value.getSeconds()); // -1
System.out.println(value.getNano());    // 999999999
System.out.println(value.isNegative()); // true
```

This value is normalized as follows:

<math block value="-1\\,\\text{ns} = -1\\,\\text{s} + 999\\,999\\,999\\,\\text{ns}" />

Therefore, `getNano()` is not a "signed fractional part." It is always a non-negative nano-of-second component. Do not manually check `getNano() < 0` to detect a negative `Duration`. Use `isNegative()`.

`Duration.parse(...)` also accepts ISO-8601 representations with a negative sign:

```java
Duration halfSecondBefore = Duration.parse("PT-0.5S");
Duration oneAndHalfSecondsBefore = Duration.parse("-PT1.5S");

System.out.println(halfSecondBefore.isNegative()); // true
System.out.println(oneAndHalfSecondsBefore);       // PT-1.5S
```

A string with a leading overall sign differs from a string with signs on individual components. For example, `PT-6H3M` means `-6 hours + 3 minutes`, whereas `-PT6H3M` means `-6 hours - 3 minutes`. When receiving time data from external systems, standardize the format rather than manually splitting strings on `-`.

## 3. Computing Intervals: Negative and Zero Results

`Duration.between(start, end)` returns the directed distance from `start` to `end`:

- `end` after `start`: positive `Duration`.
- `end` equals `start`: `Duration.ZERO`.
- `end` before `start`: negative `Duration`.

For two valid `Instant` values, every distance within the `Instant` range can be represented by `Duration`. For other general `Temporal` objects, `between` may throw `DateTimeException` if seconds cannot be obtained, or `ArithmeticException` if the distance exceeds the `Duration` range.

```java
import java.time.Duration;
import java.time.Instant;

public class DurationBetweenDemo {
    public static void main(String[] args) {
        Instant start = Instant.parse("2026-11-29T10:00:00Z");
        Instant later = Instant.parse("2026-11-29T10:00:05.250Z");
        Instant earlier = Instant.parse("2026-11-29T09:59:59.750Z");

        Duration forward = Duration.between(start, later);
        Duration same = Duration.between(start, start);
        Duration backward = Duration.between(start, earlier);

        System.out.println(forward);  // PT5.25S
        System.out.println(same);     // PT0S
        System.out.println(backward); // PT-0.25S
    }
}
```

Do not automatically call `abs()` on every negative result. If computing "time remaining until deadline," a passed deadline should yield a negative result so the program knows it is overdue. If computing a directionless difference, only then consider `abs()` and handle its overflow case.

Deadline check example:

Assume `deadline` is provided by the application:

```java
Duration remaining = Duration.between(Instant.now(), deadline);

if (remaining.isNegative()) {
    System.out.println("Overdue");
} else if (remaining.isZero()) {
    System.out.println("Exactly at deadline");
} else {
    System.out.println(remaining + " remaining until deadline");
}
```

## 4. Comparing `Duration` and `Instant` Without Losing Precision

Both `Duration` and `Instant` implement `Comparable`. Use `compareTo`, `isBefore`, `isAfter`, `isNegative`, and `isZero` instead of converting all values to milliseconds or nanoseconds for comparison.

```java
// Illustrative snippet; declare first/second variables before comparing.
Duration a = Duration.ofSeconds(3, 900_000_000);
Duration b = Duration.ofSeconds(4);

System.out.println(a.compareTo(b) < 0); // true

Instant first = Instant.parse("2026-11-29T10:00:00.000000001Z");
Instant second = Instant.parse("2026-11-29T10:00:00.000000002Z");

System.out.println(first.isBefore(second)); // true
System.out.println(first.compareTo(second)); // negative number
```

Direct comparison preserves the nanosecond component. If two `Instant` values are converted to epoch milliseconds, two points differing by one nanosecond may collapse into the same millisecond.

Do not subtract two `long` epoch values manually to compare them without overflow control. `Instant.compareTo` already compares by position on the timeline and is consistent with `equals`.

## 5. Nanosecond Precision Does Not Mean a Nanosecond-Accurate Clock

`Instant` stores epoch seconds and nano-of-second. The nano component is in the range `0..999_999_999`; this is the representational resolution of the data type. It does not guarantee that the system clock has actual precision or accuracy down to one nanosecond.

The `Instant` documentation states that clock implementations are not required to provide sub-second accuracy, nor are they required to advance uniformly or monotonically. Therefore:

- Use `Instant` to represent global points in time, event timestamps, or wall-clock deadlines.
- Use `System.nanoTime()` to measure elapsed time within the same process; this value has an arbitrary origin and is not an epoch timestamp.
- Pass in a `Clock` so time-dependent logic can be tested using `Clock.fixed(...)` or a mock clock.

Execution timing example:

```java
// Illustrative snippet; doWork() is application work.
long started = System.nanoTime();

doWork();

long elapsedNanos = System.nanoTime() - started;
Duration elapsed = Duration.ofNanos(elapsedNanos);
System.out.println("Elapsed: " + elapsed);
```

Subtracting `nanoTime` values is the intended way to measure elapsed intervals; do not interpret a standalone `nanoTime()` value as a date or time. This difference calculation is suitable for intervals smaller than `2^63` nanoseconds (approximately 292 years), which is the limit to keep the signed difference unambiguous.

To test logic that uses `Instant.now()`, inject `Clock` instead of hard-coding the system clock:

```java
import java.time.Clock;
import java.time.Instant;

Clock testClock = Clock.fixed(
        Instant.parse("2026-11-29T10:00:00Z"),
        java.time.ZoneOffset.UTC);

Instant now = Instant.now(testClock);
```

## 6. Representation Limits of `Duration`

`Duration` has a very large but finite range. It stores seconds as `long` and nano-of-second as `int`:

| Constant | Value |
| --- | --- |
| `Duration.MIN` | `Long.MIN_VALUE` seconds, 0 nanoseconds |
| `Duration.MAX` | `Long.MAX_VALUE` seconds, 999,999,999 nanoseconds |
| `Duration.ZERO` | 0 seconds, 0 nanoseconds |

Operations that produce a `Duration` can exceed this range. Operations such as `plus`, `minus`, `multipliedBy`, `negated`, `abs`, or factories that multiply days/hours into seconds can throw `ArithmeticException` when the result cannot be represented.

```java
import java.time.Duration;

public class DurationOverflowDemo {
    public static void main(String[] args) {
        expectArithmetic("toNanos", () ->
                Duration.ofSeconds(Long.MAX_VALUE).toNanos());

        expectArithmetic("toMillis", () ->
                Duration.ofSeconds(Long.MAX_VALUE).toMillis());

        expectArithmetic("negated MIN", () ->
                Duration.MIN.negated());

        expectArithmetic("abs MIN", () ->
                Duration.MIN.abs());

        expectArithmetic("ofDays", () ->
                Duration.ofDays(Long.MAX_VALUE));
    }

    static void expectArithmetic(String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError(label + " should overflow");
        } catch (ArithmeticException expected) {
            System.out.println(label + ": ArithmeticException");
        }
    }
}
```

### Why Is `toNanos()` Dangerous for Long Durations?

A `Duration` can hold hundreds of billions of years because seconds are stored as a `long`. However, total nanoseconds must fit in another `long` when calling `toNanos()`. The `long` nanosecond range corresponds to only about 292 years. Thus, a valid `Duration` may still be impossible to convert into `long` nanoseconds.

Conversions to larger units such as `toDays()` divide total seconds by 86,400 and discard the remainder. Because integer division truncates toward zero, `Duration.ofHours(-23).toDays()` returns `0` even though the `Duration` is negative. Do not use `toDays()` to determine the sign of an interval.

`toMillis()` has a larger range than `toNanos()` but is still finite; a sufficiently long `Duration` can still cause `ArithmeticException`. Do not assume `toMillis()` is always safe merely because the source value is a valid `Duration`.

When comparing two intervals, use `compareTo`. When computing remaining time, keep the result as `Duration`. Convert to `long` milliseconds/nanoseconds only at API boundaries that strictly require those units, and handle `ArithmeticException`.

### `abs()` and `negated()` Have a Special Edge Case

For signed integers, the absolute value of the minimum value cannot be represented in the same type because there is no corresponding positive number. `Duration.MIN` has the same issue: `Duration.MIN.abs()` and `Duration.MIN.negated()` throw `ArithmeticException`.

If business logic requires the unsigned magnitude of any `Duration`, it cannot always return a positive `Duration`. Keep the sign and compare directly, or use a larger numeric representation such as `BigInteger` when an absolute value exceeding the limit is genuinely needed.

## 7. Representation Limits of `Instant`

`Instant` represents a point on the Java timeline with epoch seconds and nano-of-second. JDK 27 defines the limits:

| Constant | Value |
| --- | --- |
| `Instant.MIN` | `-1000000000-01-01T00:00:00Z` |
| `Instant.MAX` | `+1000000000-12-31T23:59:59.999999999Z` |
| `Instant.EPOCH` | `1970-01-01T00:00:00Z` |

This range is far larger than historical and future dates normally used in applications, but it is still finite. `Instant.ofEpochSecond(long)` accepting a `long` parameter does not mean every `long` value is a valid `Instant`.

```java
import java.time.DateTimeException;
import java.time.Instant;

public class InstantRangeDemo {
    public static void main(String[] args) {
        System.out.println(Instant.MIN);
        System.out.println(Instant.MAX);

        expectDateTime("beyond MAX", () -> Instant.MAX.plusNanos(1));
        expectDateTime("before MIN", () -> Instant.MIN.minusNanos(1));
        expectDateTime("epoch second out of range", () ->
                Instant.ofEpochSecond(Long.MAX_VALUE));
    }

    static void expectDateTime(String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError(label + " should fail");
        } catch (DateTimeException expected) {
            System.out.println(label + ": DateTimeException");
        }
    }
}
```

`Instant.ofEpochSecond(epochSecond, nanoAdjustment)` allows negative nano adjustments or adjustments greater than one second and normalizes them into valid seconds/nanos. However, if the normalized result falls outside `Instant.MIN..Instant.MAX`, the API throws `DateTimeException`; if internal arithmetic overflows, the API may throw `ArithmeticException`.

## 8. Distinguishing `DateTimeException` and `ArithmeticException`

The two exceptions indicate two different kinds of limits:

| Exception | Meaning | Example |
| --- | --- | --- |
| `DateTimeException` | The result is not a valid time value within the type's range | `Instant.MAX.plusNanos(1)` |
| `ArithmeticException` | Intermediate arithmetic or numeric conversion overflowed | `Duration.toNanos()` on a very large `Duration`; `Duration.MIN.negated()` |
| `DateTimeParseException` | A string cannot be parsed into a time representation | `Duration.parse("not-a-duration")` |

`Instant.plus(Duration)` and `minus(Duration)` can throw `DateTimeException` when the result exceeds MIN/MAX and `ArithmeticException` when arithmetic overflows. Catch exceptions according to business policy; do not catch broad `RuntimeException` and silently replace it with zero, as that hides invalid input data or bad deadlines.

```java
// Illustrative snippet; base and amount are caller-supplied values.
static Instant addStrictly(Instant base, Duration amount) {
    try {
        return base.plus(amount);
    } catch (java.time.DateTimeException ex) {
        throw new IllegalArgumentException(
                "Result is outside Instant range", ex);
    } catch (ArithmeticException ex) {
        throw new IllegalArgumentException(
                "Time calculation overflowed", ex);
    }
}
```

The snippet above translates library exceptions into application-domain exceptions and preserves the cause for diagnostics. If callers need to distinguish the two cases, you can let the original exceptions propagate or define two separate exception types.

## 9. Safe Comparisons Without Forcing `Duration` to Smaller Units

A common mistake is using `toNanos()` to compare timeouts:

```java
// Unsafe for very large Durations:
boolean expired = elapsed.toNanos() >= timeout.toNanos();
```

Both conversions can throw `ArithmeticException`. The direct way is:

```java
boolean expired = elapsed.compareTo(timeout) >= 0;
```

Similarly, check positive/negative length with `isNegative`, `isZero`, and `isPositive`; check points in time with `isBefore`, `isAfter`, and `compareTo`. These APIs operate on the normalized internal representation and do not require forcing conversion into a narrower unit.

If milliseconds are truly required for an external protocol, define a clear policy:

- Reject overly large values with an exception.
- Clamp/saturate values to an allowed threshold if the business logic defines it that way.
- Keep seconds + nanos if the protocol allows it.

Do not manually write `seconds * 1_000_000_000 + nanos` with `long` without checking overflow. If total nanoseconds exceeding `long` range are needed, compute using `BigInteger`:

```java
import java.math.BigInteger;
import java.time.Duration;

static BigInteger toBigNanos(Duration duration) {
    return BigInteger.valueOf(duration.getSeconds())
            .multiply(BigInteger.valueOf(1_000_000_000L))
            .add(BigInteger.valueOf(duration.getNano()));
}
```

This representation preserves the sign and full nanosecond precision of `Duration`. Use it only when the system genuinely needs a combined integer value; normal time operations should continue using `Duration`.

## 10. Deadlines and Saturated Arithmetic in JDK 27

`Instant.plus(Duration)` throws an exception if the result exceeds the `Instant` range. Since Java 26, `Instant` has `plusSaturating(Duration)`, so JDK 27 can use this API when business policy prefers clamping the result at the boundary rather than failing:

```java
Instant deadline = Instant.now().plusSaturating(timeout);
```

If addition exceeds `Instant.MAX`, the result is `Instant.MAX`; if adding a negative `Duration` makes the result earlier than `Instant.MIN`, the result is `Instant.MIN`. This method does not throw `DateTimeException` or `ArithmeticException` due to range overflow on addition. It is a suitable choice when constructing deadlines that may come from very large configurations and the system defines "out of range means infinite in that direction."

Note: JDK 27 has `Instant.plusSaturating(Duration)`; there is no symmetric `minusSaturating(Duration)` method. If saturating subtraction is needed, you must define a policy and handle the `Duration.MIN` case that `negated()` cannot represent. For example, the following helper uses the mathematical fact that subtracting `Duration.MIN` always exceeds `Instant.MAX` because its magnitude is larger than the entire `Instant` range:

```java
import java.time.Duration;
import java.time.Instant;

static Instant minusSaturating(Instant instant, Duration amount) {
    java.util.Objects.requireNonNull(instant, "instant");
    java.util.Objects.requireNonNull(amount, "amount");
    if (amount.equals(Duration.MIN)) {
        return Instant.MAX;
    }
    return instant.plusSaturating(amount.negated());
}
```

This is an application-defined helper, not a built-in method on `Instant`. Use it only when business policy genuinely requires saturation. For deadlines where misconfiguration should be detected, `plus()` with exception handling is usually better because it does not hide out-of-range values.

## 11. `Duration` Days and Calendar Days Are Not the Same

`Duration` is a fixed length of time. One day in `Duration` is always 24 hours. A calendar day in a time zone can be 23, 24, or 25 hours long due to daylight saving time rules.

```java
import java.time.Duration;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId zone = ZoneId.of("Europe/Paris");
ZonedDateTime beforeTransition = LocalDate.of(2026, 3, 28)
        .atTime(12, 0)
        .atZone(zone);

ZonedDateTime nextCalendarDay = beforeTransition.plusDays(1);
ZonedDateTime after24Hours = beforeTransition.plus(Duration.ofDays(1));

System.out.println(Duration.between(beforeTransition, nextCalendarDay));
System.out.println(Duration.between(beforeTransition, after24Hours));
```

When the business requirement says "tomorrow at the same local time," use operations on `ZonedDateTime` or `LocalDate`/`Period`. When the requirement says "after exactly 24 hours," use `Duration.ofHours(24)`. Do not interchange the two concepts.

## 12. Checklist for Safe Time Calculations

1. **Determine direction:** a negative `Duration.between(start, end)` can be valid data; call `abs()` only if direction does not need to be preserved.
2. **Distinguish zero from negative:** use `isZero()` and `isNegative()` separately; do not treat a zero timeout as a negative timeout.
3. **Compare directly:** use `Duration.compareTo()` and `Instant.compareTo()` instead of converting to nanos/millis.
4. **Preserve precision:** `Instant` stores nanoseconds, but real clocks may not achieve nanosecond accuracy; do not confuse precision with accuracy.
5. **Check conversions:** `Duration.toMillis()`/`toNanos()` and `Instant.toEpochMilli()` can lose precision or throw `ArithmeticException` if exceeding target range.
6. **Handle `Instant` boundaries:** `plus`/`minus` can throw `DateTimeException` when exceeding `MIN`/`MAX`.
7. **Handle `Duration` overflow:** `plus`, `minus`, `multipliedBy`, `abs`, `negated`, and unit-multiplying factories can throw `ArithmeticException`.
8. **Choose strict or saturating:** use `Instant.plus()` when exceeding bounds is an error to detect; use `plusSaturating()` when business logic intentionally wants to clamp at MIN/MAX.
9. **Measure elapsed time:** use the difference of `System.nanoTime()` instead of subtracting two `Instant.now()` calls when measuring elapsed time in the same process.
10. **Distinguish duration from calendar:** use `Duration` for fixed time lengths; use `Period`/`ZonedDateTime` for calendar dates and months.

## 13. Java SE 27 References

- [Duration — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Duration.html) — negative/zero/positive sign, seconds+nanos representation, MIN/MAX, operations, and conversion overflow.
- [Instant — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html) — MIN/MAX, epoch seconds, nano precision, arithmetic, `plusSaturating`, and clock limitations.
- [Clock — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html) — replaceable time source for testing.
- [System.nanoTime — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#nanoTime()) — measuring elapsed time, not wall-clock timestamps.
- [Temporal — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/Temporal.html) — plus/minus operations and exception contracts.
- [ChronoUnit — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/ChronoUnit.html) — distinguishing fixed-time units from calendar date/month units.

When handling time intervals in Java applications, keep `Duration` and `Instant` intact as long as possible. Check signs with dedicated APIs, compare directly, choose an explicit overflow policy, and convert to millisecond/nanosecond numbers only when external contracts demand it. This approach preserves time direction, precision, and error detection at representation boundaries.
