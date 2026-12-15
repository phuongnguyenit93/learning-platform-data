# Computing, Comparing, and Testing Negative Time Intervals

A negative time interval is a valid result when the end point precedes the start point. Examples include a deadline that has already passed, data arriving late relative to a reference point, or comparing two timestamps in reverse order. In Java, you should not manually negate millisecond counts or manually add/subtract time components; the `java.time` API already represents directed time intervals, compares them accurately, and handles boundary cases.

The key is choosing the right data type. `Duration` describes an exact amount of time in seconds and nanoseconds; `Period` describes a calendar-based amount of time consisting of years, months, and days. Both can carry negative values, but their comparison rules and meanings differ.

## 1. When Do Negative Time Intervals Occur?

An interval computed from `start` to `end` is directed:

- `end` after `start`: positive interval.
- `end` equal to `start`: zero interval.
- `end` before `start`: negative interval.

For example, in a scheduling system, if the current time is 10:05 but the deadline is 10:00, the remaining time is negative 5 minutes. A negative value is useful because it tells you how overdue the deadline is. If you only need to know whether the deadline has expired, you can compare the ordering of the two `Instant` values directly.

```java
Instant deadline = Instant.parse("2026-11-27T10:00:00Z");
Instant now = Instant.parse("2026-11-27T10:05:00Z");

Duration remaining = Duration.between(now, deadline);
System.out.println(remaining);       // PT-5M
System.out.println(remaining.isNegative()); // true
```

`Duration.between(startInclusive, endExclusive)` returns the directed duration from the first argument to the second. If the second argument precedes the first, the result is a negative `Duration`; the API does not automatically convert it to an absolute value.

## 2. Duration Represents Negative Time Intervals

`java.time.Duration` represents an amount of time in seconds and nanoseconds. It has nanosecond resolution and can be positive, zero, or negative. `Duration` is immutable and thread-safe.

Common methods for checking sign:

| Method | Meaning |
|---|---|
| `isNegative()` | Overall length is less than 0 |
| `isZero()` | Length equals 0 |
| `isPositive()` | Overall length is greater than 0; available since Java 18 |
| `abs()` | Returns a copy with non-negative length |
| `negated()` | Reverses the sign of the length |
| `compareTo(other)` | Compares two Durations by exact length |

Example checking all three states:

```java
Duration late = Duration.ofMinutes(-5);
Duration noDelay = Duration.ZERO;
Duration early = Duration.ofSeconds(30);

System.out.println(late.isNegative());   // true
System.out.println(noDelay.isZero());    // true
System.out.println(early.isPositive());  // true
```

Do not use `duration.getSeconds() < 0` as the sole way to understand the structure or magnitude of a `Duration`. The value is stored in two normalized parts: seconds and nano-of-second. For a negative duration smaller than one second, seconds can be `-1` while nano-of-second remains positive.

### 2.1. Why Does -1 Nanosecond Have seconds = -1?

`Duration` always normalizes nano-of-second into the range `0` to `999_999_999`. Therefore, negative one nanosecond is represented as follows:

```java
Duration minusOneNano = Duration.ofNanos(-1);

System.out.println(minusOneNano);            // PT-0.000000001S
System.out.println(minusOneNano.getSeconds()); // -1
System.out.println(minusOneNano.getNano());    // 999999999
System.out.println(minusOneNano.isNegative()); // true
```

The two components `getSeconds()` and `getNano()` must be interpreted together. The total length is `-1` nanosecond, not `-1` second plus nearly one second in ordinary arithmetic terms. This normalization rule ensures a unique representation for each duration value; use `isNegative()` to check the sign and `compareTo()` to compare.

### 2.2. Creating Negative Durations

Negative Durations can be created via factories, calculations, or `between()`:

```java
Duration a = Duration.ofSeconds(-12);
Duration b = Duration.ofMillis(-250);
Duration c = Duration.ofSeconds(0, -1); // -1 nanosecond

Instant start = Instant.parse("2026-11-27T10:00:00Z");
Instant end = Instant.parse("2026-11-27T09:59:59.750Z");
Duration d = Duration.between(start, end); // -250 ms
```

Factories such as `ofSeconds`, `ofMillis`, and `ofNanos` accept negative numbers. With `ofSeconds(seconds, nanoAdjustment)`, the nano adjustment can also be negative; the factory normalizes the two components into a valid internal representation.

## 3. Comparing Durations Without Losing Precision

`Duration` implements `Comparable<Duration>`. Use `compareTo()` when a total ordering is needed:

```java
Duration a = Duration.ofMillis(-500);
Duration b = Duration.ofMillis(-250);
Duration zero = Duration.ZERO;

System.out.println(a.compareTo(b) < 0);    // true: -500 ms is less than -250 ms
System.out.println(b.compareTo(zero) < 0); // true
System.out.println(a.compareTo(b) == 0);   // false
```

`compareTo()` compares the total length of two Durations and is consistent with `equals()`. Do not convert both to `toNanos()` for comparison because a large Duration can exceed the `long` nanosecond range and throw `ArithmeticException`. Comparing directly with `compareTo()` avoids a conversion step that risks overflow.

Do not write comparison logic by subtracting two millisecond values:

```java
// Avoid: long subtraction can overflow.
long difference = end.toEpochMilli() - start.toEpochMilli();
```

Instead, compare two `Instant` objects directly or construct a `Duration`:

```java
boolean endBeforeStart = end.isBefore(start);
Duration difference = Duration.between(start, end);
boolean negative = difference.isNegative();
```

If you only need to determine order, `Instant.isBefore()`/`isAfter()` is simpler. If you need to measure the distance, `Duration` preserves nanosecond precision.

## 4. Using abs() and negated() for the Right Purpose

`abs()` returns a copy with non-negative length. `negated()` reverses the sign of the duration. Neither method modifies the original instance because `Duration` is immutable:

```java
Duration delay = Duration.ofSeconds(-7);

Duration magnitude = delay.abs();
Duration reversed = delay.negated();

System.out.println(magnitude); // PT7S
System.out.println(reversed); // PT7S
System.out.println(delay);    // PT-7S, original value unchanged
```

Only use `abs()` when business logic genuinely needs the magnitude regardless of direction, such as displaying "7 seconds late." Do not use it when the negative sign indicates a state requiring handling, such as an expired deadline or out-of-order timestamp data.

### 4.1. Overflow at Duration Boundaries

JDK 26 adds the constants `Duration.MIN` and `Duration.MAX`. `MIN` is the smallest representable value: `Long.MIN_VALUE` seconds; `MAX` is `Long.MAX_VALUE` seconds plus `999_999_999` nanoseconds. These values are useful for sentinels and boundary testing.

Because the signed integer range is asymmetric, the absolute value of the minimum value cannot be represented by the corresponding type. Thus `Duration.MIN.abs()` and `Duration.MIN.negated()` can throw `ArithmeticException`. Addition, subtraction, multiplication, and conversions to milliseconds/nanoseconds can also overflow:

```java
try {
    Duration largestPositive = Duration.MIN.abs();
} catch (ArithmeticException ex) {
    // Cannot represent the absolute value of Duration.MIN.
}

try {
    long nanos = Duration.ofDays(200_000).toNanos();
} catch (ArithmeticException ex) {
    // Duration is too large to hold total nanoseconds in a long.
}
```

Do not assume `abs()`, `negated()`, `toMillis()`, or `toNanos()` always succeed. If receiving timestamps or intervals from external data, define business value ranges and handle `ArithmeticException` at conversion boundaries.

## 5. Computing Intervals from Two Points in Time

Choose the temporal type suited to the data:

| Data | Interval API | Characteristics |
|---|---|---|
| Two absolute instants | `Duration.between(Instant, Instant)` | Compares on timeline, time-zone independent |
| Two instants with offsets | `Duration.between(OffsetDateTime, OffsetDateTime)` | Computes based on actual instant corresponding to offsets |
| Two zoned date-times | `Duration.between(ZonedDateTime, ZonedDateTime)` | Computes actual seconds between two points, accounting for offset/DST changes |
| Two calendar dates | `Period.between(LocalDate, LocalDate)` | Returns calendar years, months, days |
| Whole days between two dates | `ChronoUnit.DAYS.between(start, end)` | Returns signed day count as `long` |

`Duration.between()` requires temporals supporting the `SECONDS` unit; for full precision, they must support `NANOS` or `NANO_OF_SECOND`. `LocalDate` has no hours/seconds and is therefore unsuitable for computing a `Duration`; use `Period` or `ChronoUnit.DAYS`.

```java
LocalDate today = LocalDate.of(2026, 11, 27);
LocalDate earlier = LocalDate.of(2026, 11, 20);

Period calendarGap = Period.between(today, earlier);
long dayGap = ChronoUnit.DAYS.between(today, earlier);

System.out.println(calendarGap.isNegative()); // true
System.out.println(dayGap);                   // -7
```

With `LocalTime`, there is no accompanying date, so `Duration.between(23:00, 01:00)` represents negative 22 hours within the same day, rather than automatically interpreting it as 2 hours across midnight. If business logic can span days, use `LocalDateTime` or `ZonedDateTime` with a full date.

## 6. Distinguishing Negative Duration from Negative Period

`Duration` measures exact elapsed time. `Period` describes calendar changes with three components: years, months, and days. A `Period` cannot always be converted into a fixed number of seconds because months have different lengths, years can have leap days, and calendar days can be 23 or 25 hours long across DST transitions.

`Period.between(startDate, endDate)` returns a negative Period if the end date precedes the start date. In this reverse calculation, the signs of the year, month, and day components are adjusted in the same direction:

```java
LocalDate start = LocalDate.of(2026, 6, 10);
LocalDate end = LocalDate.of(2026, 6, 1);

Period backwards = Period.between(start, end);
System.out.println(backwards.isNegative()); // true
System.out.println(backwards.isZero());     // false
```

`Period.isNegative()` has its own specific meaning: it returns `true` if **any** of the years, months, or days components is less than 0. A `Period` can hold mixed-sign components because operations apply to each unit individually without automatic normalization:

```java
Period mixed = Period.of(1, -2, 3);

System.out.println(mixed.isNegative()); // true because months = -2

LocalDate base = LocalDate.of(2026, 1, 1);
System.out.println(base.plus(mixed));  // 2026-11-04, still after base
```

This example shows that `Period.isNegative()` is not a general check for the direction of the result when applying a Period to a specific date. It only checks whether any component is negative. If you need to know whether a date after applying a Period is before or after the base point, apply the Period to the same base date and compare the two `LocalDate` instances.

### 6.1. Period Does Not Have compareTo()

`Period` does not implement `Comparable` and has no `compareTo()`. It is not possible to order all Periods solely from their year/month/day numbers because the meaning of months and years depends on the start date. For instance, adding one month to the 31st can land on the last day of the next month, whereas adding one month to the 15th preserves the 15th.

If two calendar adjustments must be compared in a specific business context, specify a base date:

```java
LocalDate baseDate = LocalDate.of(2026, 1, 31);
Period p1 = Period.ofMonths(1);
Period p2 = Period.ofDays(30);

LocalDate result1 = baseDate.plus(p1);
LocalDate result2 = baseDate.plus(p2);

int comparison = result1.compareTo(result2);
```

The comparison result is meaningful only for the chosen `baseDate`. Do not convert `Period` to `Duration` by assuming one month equals 30 days or one year equals 365 days.

### 6.2. normalized() Does Not Turn a Period into a Scalar Time Value

`Period.normalized()` only normalizes the years and months parts, bringing months into a range smaller than 12 and adjusting years accordingly. The days part does not change; normalization does not calculate actual day counts and does not eliminate mixed-sign components:

```java
Period original = Period.of(1, -25, 3);
Period normalized = original.normalized();

System.out.println(original);   // P1Y-25M3D
System.out.println(normalized); // P-1Y-1M3D
```

Because days remains `+3D`, the normalized Period still has components with opposite signs. `normalized()` is not a conversion for comparing Periods as an integer number of days.

## 7. Duration and Period Differ Across DST

A calendar day is not always exactly 24 hours long in time zones with daylight saving time. `Period.ofDays(1)` adds one calendar day and attempts to preserve local time; `Duration.ofDays(1)` always adds exactly 86,400 seconds.

```java
ZoneId paris = ZoneId.of("Europe/Paris");
ZonedDateTime beforeDst = ZonedDateTime.of(
        2026, 3, 28, 12, 0, 0, 0, paris);

ZonedDateTime nextCalendarDay = beforeDst.plus(Period.ofDays(1));
ZonedDateTime after24Hours = beforeDst.plus(Duration.ofDays(1));

System.out.println(Duration.between(beforeDst, nextCalendarDay)); // PT23H
System.out.println(Duration.between(beforeDst, after24Hours));    // PT24H
```

In this example, Paris switches to summer time on 2026-03-29. Adding one calendar day keeps 12:00 local time while only 23 actual hours elapse; adding `Duration.ofDays(1)` elapses exactly 24 hours and results in 13:00 local time.

When checking negative intervals involving appointments, deadlines, or zoned events, use `Instant`/`ZonedDateTime` to represent exact instants and `Duration` to measure real elapsed time. When calculating age, monthly terms, or calendar day spans, use `LocalDate`/`Period` per business rules.

## 8. Checking Deadlines and Negative Intervals

A common pattern is computing the remaining time until a deadline:

```java
static Duration remainingUntil(Instant deadline, Clock clock) {
    return Duration.between(clock.instant(), deadline);
}

static boolean isExpired(Instant deadline, Clock clock) {
    return !clock.instant().isBefore(deadline);
}
```

If `remainingUntil()` returns a negative Duration, the deadline has passed; if zero, the current time equals the deadline; if positive, the deadline is still in the future. `isExpired()` uses direct instant comparison and treats the instant equal to the deadline as expired. Define this boundary rule clearly in business logic.

Injecting `Clock` makes code testable without waiting for real time. Do not use `Thread.sleep()` to test deadlines because tests become slow and dependent on the host scheduler:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class DeadlineTest {
    private static final Instant NOW =
            Instant.parse("2026-11-27T10:00:00Z");
    private static final Clock CLOCK =
            Clock.fixed(NOW, ZoneOffset.UTC);

    private static Duration remainingUntil(Instant deadline, Clock clock) {
        return Duration.between(clock.instant(), deadline);
    }

    private static boolean isExpired(Instant deadline, Clock clock) {
        return !clock.instant().isBefore(deadline);
    }

    @Test
    void deadlineInPastProducesNegativeDuration() {
        Instant deadline = NOW.minusSeconds(5);

        Duration remaining = remainingUntil(deadline, CLOCK);

        assertEquals(Duration.ofSeconds(-5), remaining);
        assertTrue(remaining.isNegative());
        assertTrue(isExpired(deadline, CLOCK));
    }

    @Test
    void deadlineAtNowIsExpiredButDurationIsZero() {
        Duration remaining = remainingUntil(NOW, CLOCK);

        assertTrue(remaining.isZero());
        assertFalse(remaining.isNegative());
        assertTrue(isExpired(NOW, CLOCK));
    }

    @Test
    void deadlineInFutureProducesPositiveDuration() {
        Instant deadline = NOW.plusNanos(1);

        Duration remaining = remainingUntil(deadline, CLOCK);

        assertEquals(Duration.ofNanos(1), remaining);
        assertFalse(remaining.isNegative());
        assertFalse(isExpired(deadline, CLOCK));
    }
}
```

The `remainingUntil()` and `isExpired()` methods are illustrative application code. In a project, place them in the class under test and inject `Clock` via constructor or parameter rather than reading `Instant.now()` directly inside the logic.

## 9. Testing Negative and Boundary Cases Specifically

Beyond deadline testing, test the easily misunderstood behaviors of `Duration` and `Period`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.time.LocalDate;
import java.time.Period;
import org.junit.jupiter.api.Test;

class NegativeAmountTest {
    @Test
    void negativeSubsecondDurationIsStillNegative() {
        Duration value = Duration.ofNanos(-1);

        assertTrue(value.isNegative());
        assertFalse(value.isZero());
        assertEquals(-1, value.getSeconds());
        assertEquals(999_999_999, value.getNano());
    }

    @Test
    void compareNegativeDurationsByTheirTotalLength() {
        Duration longerDelay = Duration.ofSeconds(-5);
        Duration shorterDelay = Duration.ofSeconds(-2);

        assertTrue(longerDelay.compareTo(shorterDelay) < 0);
        assertEquals(Duration.ofSeconds(5), longerDelay.abs());
        assertEquals(Duration.ofSeconds(5), longerDelay.negated());
    }

    @Test
    void reversedDateRangeProducesNegativePeriod() {
        LocalDate later = LocalDate.of(2026, 6, 10);
        LocalDate earlier = LocalDate.of(2026, 6, 1);

        Period value = Period.between(later, earlier);

        assertTrue(value.isNegative());
        assertFalse(value.isZero());
    }

    @Test
    void mixedSignPeriodIsNegativeWhenAnyComponentIsNegative() {
        Period value = Period.of(1, -2, 3);
        LocalDate base = LocalDate.of(2026, 1, 1);

        assertTrue(value.isNegative());
        assertTrue(base.plus(value).isAfter(base));
    }
}
```

Tests should not assume `Period.isNegative()` means the overall calendar shift always moves backward. Separately test the API contract and the result after applying the Period to a base date if that is what the business logic needs to verify.

### 9.1. Testing Overflow

For operations that can hit data-type limits, test exceptions explicitly:

```java
@Test
void absoluteValueOfMinimumDurationOverflows() {
    assertThrows(ArithmeticException.class, () -> Duration.MIN.abs());
}

@Test
void convertingHugeDurationToNanosOverflows() {
    assertThrows(ArithmeticException.class,
            () -> Duration.ofDays(200_000).toNanos());
}
```

These are boundary tests under the JDK 26 API. `Duration.MIN` and `Duration.MAX` were added in JDK 26; if source must run on older JDKs, construct the boundary value with `Duration.ofSeconds(Long.MIN_VALUE)` instead of the `MIN` constant.

## 10. Common Mistakes When Handling Negative Intervals

| Pitfall | Problem | Appropriate Practice |
|---|---|---|
| Always calling `abs()` right after `between()` | Hides that end precedes start | Check `isNegative()` first; only take absolute value if business logic needs it |
| Comparing using `toNanos()` | Can overflow with large Durations | Use `compareTo()` |
| Looking only at `getNano()` to determine sign | Nano-of-second is always between 0 and 999,999,999 | Use `isNegative()` |
| Using `Duration` for two `LocalDate`s | `LocalDate` has no seconds unit | Use `Period` or `ChronoUnit.DAYS` |
| Treating a day as always 24 hours | Incorrect when adding calendar days across DST | Distinguish `Period` and `Duration` |
| Treating `Period.isNegative()` as overall sign | True as soon as any single component is negative | Inspect individual components or apply to a base date |
| Converting Period to days using 30 days/month | Months and years have varying lengths | Keep Period or compute on a specific base date |
| Calling `Instant.now()` inside testable logic | Tests depend on the real clock | Inject `Clock` and use `Clock.fixed()` |
| Using `Thread.sleep()` to test deadlines | Tests become slow and flaky | Shift a fixed Clock to test past/present/future |
| Not handling `ArithmeticException` | Calculations or conversions can overflow | Define valid value ranges and test boundaries |

## 11. Choosing an API by Purpose

- Use `Duration` when measuring real time between two `Instant`s, timeouts, processing time, latency, or distance to a deadline.
- Use `Period` when computing calendar-based changes such as age, contract months, renewal dates, or calendar day spans.
- Use `ChronoUnit` when only an integer count of a specific unit is needed, such as the number of days between two `LocalDate`s.
- Use `Clock` when logic depends on the current time and requires deterministic testing.
- Use `Instant.isBefore()`/`isAfter()` if only timestamp ordering is needed without creating a `Duration`.

The `java.time.Duration`, `Period`, `Instant`, `LocalDate`, `ZonedDateTime`, and `Clock` APIs have been standard since Java 8, continue to apply on JDK 26, and do not require enabling preview. JDK 26 adds `Duration.MIN` and `Duration.MAX`; the rest of this lesson covers standard usage of current stable APIs, with no dependency on incubator or preview features.

## References

- [Java SE 26 API: Duration](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html)
- [Java SE 26 API: Period](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Period.html)
- [Java SE 26 API: Instant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html)
- [Java SE 26 API: Clock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html)
- [Java SE 26 API: ChronoUnit](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoUnit.html)
- [Java SE 26 Date-Time User Guide](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/package-summary.html)
