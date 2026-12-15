# Duration, Period, and Time-Interval Arithmetic

## 1. Two Distinct Concepts of Time

In Java 27, the phrase **"one day"** does not always carry the same meaning. One task may need to wait exactly 24 hours; an appointment may need to repeat at 09:00 the next day in local time; a contract may expire after one calendar month. Those requirements must be modeled differently.

- **Duration** is an amount of time based on **seconds and nanoseconds**, used for actual elapsed time, timeouts, expiration points, and differences between two timestamps.
- **Period** is an amount of time based on **ISO calendar years, months, and days**, used for ages, due dates, monthly renewals, and recurring schedules.
- **ChronoUnit** helps compute the number of complete units between two temporal values, such as calendar days or actual hours.

The two classes **java.time.Duration** and **java.time.Period** are **immutable** and **thread-safe** value types, remaining the official, current APIs in Java 27. There is no need to use legacy date/time mechanisms or preview features.

~~~mermaid
flowchart TD
    A["Time-interval calculation requirement"] --> B{"Meaning of the interval?"}
    B -->|"Actual seconds/nanoseconds"| D["Duration"]
    B -->|"Calendar years, months, days"| P["Period"]
    B -->|"Counting calendar days"| C["ChronoUnit.DAYS + LocalDate"]
    D --> I["Instant / ZonedDateTime"]
    P --> L["LocalDate / ZonedDateTime with ZoneId"]
~~~

**Rule:** Choose the type based on the business contract; do not substitute `Duration` and `Period` for one another simply because both provide an **ofDays(1)** method.

## 2. Related Point-in-Time Types

Before computing an interval, you must know what data types the two endpoints belong to.

| Type | Information represented | Example application |
|---|---|---|
| **Instant** | A point on the UTC timeline | Event timestamps, expiration instants |
| **LocalDate** | Calendar date, no time or time zone | Date of birth, delivery date |
| **LocalTime** | Time of day, no date or zone | Opening hours |
| **LocalDateTime** | Local date + time, no offset/ZoneId | Local schedule with zone unspecified |
| **OffsetDateTime** | Date-time with UTC offset | Timestamps with offset from APIs |
| **ZonedDateTime** | Date-time with ZoneId and valid offset | Appointments in a DST-observing zone |
| **Duration** | Amount of seconds and nanoseconds | Timeouts, elapsed time |
| **Period** | Calendar years/months/days | Age, monthly terms |

~~~java
import java.time.*;

Instant event = Instant.parse("2026-11-27T10:00:00Z");
LocalDate dueDate = LocalDate.of(2026, 12, 1);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime appointment = ZonedDateTime.of(
    2026, 12, 1, 9, 0, 0, 0, zone
);

Duration timeout = Duration.ofSeconds(3);
Period billingCycle = Period.ofMonths(1);
~~~

**Instant** represents a well-defined point on the timeline. **LocalDateTime** does not by itself identify an `Instant`: an offset or `ZoneId` must be chosen, and cases where the local clock shifts must be handled.

## 3. Creating `Duration` from Exact Units

**Duration** uses a pair consisting of seconds (**long**) and nanoseconds (**int**, from 0 to 999,999,999). A duration can be positive, zero, or negative.

~~~java
import java.time.Duration;

Duration seconds = Duration.ofSeconds(45);
Duration millis = Duration.ofMillis(250);
Duration minutes = Duration.ofMinutes(30);
Duration hours = Duration.ofHours(2);
Duration days = Duration.ofDays(1);
Duration nanos = Duration.ofNanos(500);

System.out.println(seconds); // PT45S
System.out.println(minutes); // PT30M
System.out.println(hours);   // PT2H
System.out.println(days);    // PT24H
~~~

One day in **Duration.ofDays(1)** always equals **86,400 seconds**, i.e., 24 standard hours, **not** the actual length of a calendar day in a given time zone.

Durations can be combined:

~~~java
Duration timeout = Duration.ofSeconds(2).plusMillis(500);

System.out.println(timeout);           // PT2.5S
System.out.println(timeout.toMillis()); // 2500
~~~

The **plus**, **minus**, **multipliedBy**, and **dividedBy** methods return a new `Duration` without modifying the original object.

## 4. Formatting `Duration` and Parsing Strings

**Duration.parse** accepts duration strings in supported ISO-8601 notation:

~~~java
Duration value = Duration.parse("PT1H30M15S");

System.out.println(value);              // PT1H30M15S
System.out.println(value.getSeconds()); // 5415
System.out.println(value.toMinutes());  // 90
~~~

In **PT1H30M15S**, **P** starts the period/duration designator and **T** starts the time portion; **H**, **M**, and **S** denote hours, minutes, and seconds.

~~~java
Duration a = Duration.parse("PT0.25S");
Duration b = Duration.parse("P1DT3H");

System.out.println(a.toMillis()); // 250
System.out.println(b.toHours());  // 27
~~~

The letter **M** in the time portion after `T` in `Duration` means **minutes**, whereas **M** in `Period` means **months**. A month has no fixed number of seconds to produce an equivalent `Duration`.

Malformed input can throw **DateTimeParseException**. For external configuration, always validate bounds and policies regarding negative, zero, or overly large values.

## 5. `Duration.between` Measures Actual Elapsed Time Between Two `Instant`s

For timestamps, prefer **Instant** to compute exact differences:

~~~java
import java.time.Duration;
import java.time.Instant;

Instant started = Instant.parse("2026-11-27T08:00:00Z");
Instant finished = Instant.parse("2026-11-27T09:20:15Z");

Duration elapsed = Duration.between(started, finished);

System.out.println(elapsed);           // PT1H20M15S
System.out.println(elapsed.toSeconds()); // 4815
System.out.println(elapsed.toMinutes()); // 80
~~~

**Duration.between(start, end)** is directed. If you reverse the order:

~~~java
Duration reverse = Duration.between(finished, started);

System.out.println(reverse.isNegative()); // true
System.out.println(reverse.abs().toSeconds()); // 4815
~~~

**Do not automatically call `abs()`** when a negative interval could indicate invalid event ordering. Validate invariants such as **end >= start** and report invalid data appropriately.

**Do not call `Duration.between` directly on two `LocalDate`s**, because `LocalDate` holds only a date and does not support the second units required by `Duration`. When you need a calendar-day difference, use **Period.between** or **ChronoUnit.DAYS.between**.

## 6. `Duration.toHours` vs. `toHoursPart`

The methods **toDays**, **toHours**, **toMinutes**, **toSeconds**, and **toMillis** return values in **total units**. Methods ending in **Part** return the individual component within a day/hour/minute/second breakdown.

~~~java
Duration total = Duration.ofHours(26)
    .plusMinutes(7)
    .plusSeconds(9)
    .plusMillis(250);

System.out.println(total.toHours());      // 26
System.out.println(total.toMinutes());    // 1567
System.out.println(total.toDays());       // 1

System.out.println(total.toDaysPart());    // 1
System.out.println(total.toHoursPart());   // 2
System.out.println(total.toMinutesPart()); // 7
System.out.println(total.toSecondsPart()); // 9
System.out.println(total.toMillisPart());  // 250
~~~

For negative `Duration`s, the seconds and nanoseconds model is normalized in a way that is non-obvious if split manually:

~~~java
Duration negativeHalfSecond = Duration.ofMillis(-500);

System.out.println(negativeHalfSecond.getSeconds()); // -1
System.out.println(negativeHalfSecond.getNano());    // 500000000
System.out.println(negativeHalfSecond.toMillis());   // -500
~~~

Do not read only **getSeconds()** and discard **getNano()** when high precision is needed. Total conversions like **toNanos()** or **toMillis()** can throw **ArithmeticException** if the result exceeds `long` range, even though the `Duration` itself is valid.

## 7. `Duration` Is the Right Choice for Timeouts and Wait Limits

A method taking **Duration timeout** communicates units far more clearly than **long timeout**, because a `long` parameter does not indicate whether it is seconds or milliseconds.

~~~java
import java.time.Duration;
import java.util.Objects;

record RetryPolicy(Duration initialDelay, Duration maxDelay) {
    RetryPolicy {
        Objects.requireNonNull(initialDelay, "initialDelay");
        Objects.requireNonNull(maxDelay, "maxDelay");

        if (initialDelay.isNegative()
                || initialDelay.isZero()
                || maxDelay.compareTo(initialDelay) < 0) {
            throw new IllegalArgumentException("invalid retry policy");
        }
    }
}

RetryPolicy policy = new RetryPolicy(
    Duration.ofMillis(200),
    Duration.ofSeconds(5)
);
~~~

The contract must still clarify:

1. Is `Duration.ZERO` valid? If valid, does it mean no wait or wait indefinitely?
2. Are negative `Duration`s accepted?
3. Does the target API support nanoseconds or only milliseconds?
4. Does a timeout cancel the work or only stop waiting for the result?
5. During retries, what happens if an operation succeeded remotely but its response was lost?

A positive `Duration` shorter than one millisecond can become 0 when converted to integer milliseconds. Never pass 0 arbitrarily to an API whose contract treats 0 as "wait forever" when the intent was "wait very briefly".

## 8. `Period` Uses Calendar Years, Months, and Days

**Period** describes an amount of time in the three ISO-8601 calendar components **years**, **months**, and **days**:

~~~java
import java.time.Period;

Period threeDays = Period.ofDays(3);
Period twoWeeks = Period.ofWeeks(2);
Period oneMonth = Period.ofMonths(1);
Period oneYear = Period.ofYears(1);
Period combined = Period.of(1, 2, 10);

System.out.println(threeDays); // P3D
System.out.println(twoWeeks);  // P14D
System.out.println(oneMonth);  // P1M
System.out.println(oneYear);   // P1Y
System.out.println(combined);  // P1Y2M10D
~~~

**Period.ofWeeks(2)** is stored as **14 days**, because `Period` has no separate `weeks` field.

You cannot convert **Period.ofMonths(1)** to a fixed `Duration` without a starting calendar date. February can have 28 or 29 days; March has 31 days. Likewise, a calendar year can be 365 or 366 days long.

## 9. Parsing `Period` and Negative Values

**Period.parse** and **Period.toString** provide year/month/day representations:

~~~java
Period parsed = Period.parse("P1Y2M15D");

System.out.println(parsed.getYears());  // 1
System.out.println(parsed.getMonths()); // 2
System.out.println(parsed.getDays());   // 15
System.out.println(parsed);             // P1Y2M15D
~~~

| String | Type | Meaning |
|---|---|---|
| **PT30M** | Duration | 30 minutes |
| **PT24H** | Duration | 24 hours |
| **P1D** | Period | 1 calendar day |
| **P2M** | Period | 2 calendar months |
| **P1Y3M** | Period | 1 year and 3 calendar months |

A `Period` can contain negative components:

~~~java
Period backward = Period.ofMonths(-2);

System.out.println(backward);             // P-2M
System.out.println(backward.isNegative()); // true
~~~

Components can even have mixed signs if constructed directly, such as **Period.of(1, -2, 0)**. Therefore, a business API accepting a `Period` should specify which sign combinations are allowed, rather than checking only the total number of months.

## 10. `Period.between`: Age and Calendar Intervals

**Period.between(LocalDate start, LocalDate end)** calculates an interval in years/months/days, not elapsed seconds.

~~~java
import java.time.LocalDate;
import java.time.Period;

LocalDate born = LocalDate.of(2000, 4, 15);
LocalDate reference = LocalDate.of(2026, 11, 27);

Period age = Period.between(born, reference);

System.out.println(age.getYears());  // 26
System.out.println(age.getMonths()); // 7
System.out.println(age.getDays());   // 12
~~~

The method counts complete months and then computes the remaining days; you cannot divide total days by 30 to obtain the same result.

If `end` is before `start`, `Period` carries negative signs reflecting direction:

~~~java
Period negative = Period.between(
    LocalDate.of(2026, 12, 1),
    LocalDate.of(2026, 11, 1)
);

System.out.println(negative); // P-1M
~~~

To compare two dates chronologically, use **LocalDate.isBefore/isAfter**. Do not compare the magnitude of two arbitrary `Period`s using only **getMonths** or **getDays**.

## 11. Total Calendar Days: `ChronoUnit.DAYS.between`

When you only need **how many calendar days lie between two dates**, use **ChronoUnit.DAYS.between**:

~~~java
import java.time.LocalDate;
import java.time.Period;
import java.time.temporal.ChronoUnit;

LocalDate from = LocalDate.of(2024, 2, 28);
LocalDate to = LocalDate.of(2024, 3, 1);

System.out.println(ChronoUnit.DAYS.between(from, to)); // 2
System.out.println(Period.between(from, to));          // P2D
~~~

Across multiple months:

~~~java
LocalDate from = LocalDate.of(2024, 1, 15);
LocalDate to = LocalDate.of(2024, 3, 18);

System.out.println(Period.between(from, to));          // P2M3D
System.out.println(ChronoUnit.DAYS.between(from, to)); // 63
~~~

The two calculations express different things: one returns a **calendar year/month/day structure**, while the other returns the **total number of calendar days**.

Many lodging, scheduling, or contract rules use half-open intervals **[start, end)**: inclusive of the start date, exclusive of the end date. If a business rule requires counting both endpoints, define and implement that rule explicitly; do not blindly add 1 in all situations.

**`DAYS.between(LocalDate, LocalDate)` cannot tell how many actual hours separate two instants.** That requires date/time and a `ZoneId` to resolve an `Instant`.

## 12. Adding and Subtracting `Period` on `LocalDate`

A `Period` can be added to or subtracted from a `LocalDate` directly:

~~~java
LocalDate issued = LocalDate.of(2026, 11, 27);

LocalDate expiry = issued.plus(Period.ofMonths(3));
LocalDate reminder = expiry.minus(Period.ofDays(7));

System.out.println(expiry);   // 2027-02-27
System.out.println(reminder); // 2027-02-20
~~~

When working with a single unit, **plusMonths**, **plusYears**, and **plusDays** are often easier to read:

~~~java
LocalDate nextMonth = issued.plusMonths(1);
LocalDate nextYear = issued.plusYears(1);
LocalDate nextWeek = issued.plusWeeks(1);
~~~

End-of-month dates follow calendar clamping rules:

~~~java
LocalDate jan31 = LocalDate.of(2024, 1, 31);

System.out.println(jan31.plusMonths(1)); // 2024-02-29
System.out.println(jan31.plusYears(1));  // 2025-01-31
~~~

If the target month lacks a matching day, adding months/years adjusts to the last valid day of that month per `LocalDate` rules. That is why "adding one month" **differs** from "adding 30 days".

## 13. Date Drift Trap When Adding Months Repeatedly

A monthly cycle should not automatically use the previous period's date as the base if the business requirement is to **preserve the original anchor day**.

~~~java
LocalDate anchor = LocalDate.of(2024, 1, 31);

LocalDate step1 = anchor.plusMonths(1); // 2024-02-29
LocalDate step2 = step1.plusMonths(1);  // 2024-03-29

LocalDate direct = anchor.plusMonths(2); // 2024-03-31

System.out.println(step2.equals(direct)); // false
~~~

Either policy can be valid:

- **Relative to previous period:** Jan 31 → Feb 29 → Mar 29.
- **Anchored on day 31:** Jan 31 → Feb 29 → Mar 31.

If the second policy is required, compute from the anchor date and period index:

~~~java
import java.time.LocalDate;
import java.time.YearMonth;

static LocalDate monthlyAnniversary(LocalDate anchor, long months) {
    YearMonth target = YearMonth.from(anchor).plusMonths(months);

    int day = Math.min(
        anchor.getDayOfMonth(),
        target.lengthOfMonth()
    );

    return target.atDay(day);
}
~~~

~~~java
LocalDate anchor = LocalDate.of(2024, 1, 31);

System.out.println(monthlyAnniversary(anchor, 1)); // 2024-02-29
System.out.println(monthlyAnniversary(anchor, 2)); // 2024-03-31
~~~

For financial terms, insurance, or billing schedules, explicitly document end-of-month, holiday, and leap-day policies in business specifications.

## 14. `Period.normalized` Does Not Convert Days into Months

**Period.normalized()** only adjusts years/months so that months have an absolute value less than 12; **days** are left untouched.

~~~java
Period raw = Period.of(1, 15, 45);
Period normalized = raw.normalized();

System.out.println(raw);        // P1Y15M45D
System.out.println(normalized); // P2Y3M45D
~~~

~~~java
Period months = Period.ofMonths(15);

System.out.println(months);                // P15M
System.out.println(months.normalized());   // P1Y3M
System.out.println(months.toTotalMonths()); // 15
~~~

**toTotalMonths()** computes `years * 12 + months` and **ignores the days component**. There is no universal conversion such as "45 days = 1 month and 15 days" independent of a start date.

Also note that `Period.equals` compares individual fields: a `Period` representing 12 months is not equal to a `Period` representing 1 year before normalization.

## 15. DST: A Calendar Day Can Last 23 or 25 Hours

A primary reason to distinguish `Duration` and `Period` is **daylight saving time (DST)**.

For example, in **America/New_York**, on **2026-03-08**, clocks spring forward from 02:00 to 03:00. That calendar day has **23 actual hours**.

~~~java
import java.time.*;

ZoneId zone = ZoneId.of("America/New_York");

ZonedDateTime start = ZonedDateTime.of(
    2026, 3, 7, 12, 0, 0, 0, zone
);

ZonedDateTime calendarNext =
    start.plus(Period.ofDays(1));

ZonedDateTime elapsedNext =
    start.plus(Duration.ofDays(1));

System.out.println(calendarNext.toLocalTime()); // 12:00
System.out.println(elapsedNext.toLocalTime());  // 13:00

System.out.println(Duration.between(start, calendarNext).toHours());
// 23

System.out.println(Duration.between(start, elapsedNext).toHours());
// 24
~~~

| Addition | Meaning | Result |
|---|---|---|
| **plus(Period.ofDays(1))** | Move to next calendar day, trying to preserve local time | 12:00 on Mar 08; actually **23 hours** elapsed |
| **plus(Duration.ofDays(1))** | Add exactly 86,400 seconds | 13:00 on Mar 08; **24 hours** elapsed |

When clocks fall back to standard time in the autumn, a calendar day can last **25 hours**.

**Asia/Ho_Chi_Minh** currently has no DST, yet multi-region applications must never assume every `ZoneId` has 24-hour days.

## 16. `ZonedDateTime.plusDays` and `plusHours` Also Have Different Semantics

On **ZonedDateTime**, **plusDays** operates on the **local timeline**; **plusHours** operates on the **instant timeline**.

~~~java
ZonedDateTime byDate = start.plusDays(1);
ZonedDateTime byHours = start.plusHours(24);

System.out.println(byDate.toLocalTime());  // 12:00
System.out.println(byHours.toLocalTime()); // 13:00
~~~

Summary:

- **plusDays / plusMonths / plusYears**: compute on the local calendar and resolve offset changes.
- **plusHours / plusMinutes / plusSeconds**: add actual elapsed time.
- **plus(Duration)**: add seconds/nanoseconds by elapsed duration.
- **plus(Period)**: add calendar years/months/days.

The target temporal type and chosen unit determine the semantics. Do not assume the word "day" in every method means 24 hours.

## 17. Gaps and Overlaps: Local Time Is Not Always Unique

When converting **LocalDateTime** to **ZonedDateTime**, there are three cases:

1. **Normal:** one valid offset.
2. **Gap:** no valid offset because clocks sprang forward.
3. **Overlap:** two valid offsets because clocks fell back.

For example, **01:30 on 2026-11-01** in New York occurs twice when DST ends:

~~~java
ZoneId newYork = ZoneId.of("America/New_York");

LocalDateTime ambiguous = LocalDateTime.of(
    2026, 11, 1, 1, 30
);

ZonedDateTime earlier = ambiguous.atZone(newYork);
ZonedDateTime later = earlier.withLaterOffsetAtOverlap();

System.out.println(
    earlier.toLocalTime().equals(later.toLocalTime())
); // true

System.out.println(earlier.getOffset()); // -04:00
System.out.println(later.getOffset());   // -05:00

System.out.println(Duration.between(earlier, later).toHours());
// 1
~~~

Even though both read **01:30**, the two objects represent **two different `Instant`s**, one hour apart.

In a **gap**, **LocalDateTime.atZone** normally pushes the time forward past the jump to the next valid local time. For critical appointments, specify the required behavior explicitly rather than silently accepting any adjustment.

**Instant** and a valid offset are appropriate for recording events that have happened. **LocalDate + LocalTime + ZoneId + DST rules** are appropriate for describing recurring appointments on a local clock.

## 18. Why `Duration.between` on `LocalDateTime` Can Mislead

~~~java
LocalDateTime begin = LocalDateTime.of(2026, 3, 7, 12, 0);
LocalDateTime end = LocalDateTime.of(2026, 3, 8, 12, 0);

System.out.println(Duration.between(begin, end).toHours()); // 24
~~~

The result is 24 hours on a **timezone-less local date-time axis**. However, if those two times are in New York, only 23 actual hours elapsed.

~~~java
ZoneId zone = ZoneId.of("America/New_York");

ZonedDateTime actualStart = begin.atZone(zone);
ZonedDateTime actualEnd = end.atZone(zone);

Duration actual = Duration.between(
    actualStart.toInstant(),
    actualEnd.toInstant()
);

System.out.println(actual.toHours()); // 23
~~~

**Do not attach the machine's default time zone** to a `LocalDateTime` received from another system. Rely on metadata, API contracts, or known regional configuration to pick the `ZoneId`.

## 19. `ChronoUnit.between`: Complete Whole Units

Sometimes you need an integer count like "how many calendar days" or "how many completed hours" rather than a `Duration`/`Period`.

~~~java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;

LocalDate from = LocalDate.of(2026, 1, 1);
LocalDate to = LocalDate.of(2026, 2, 15);

System.out.println(ChronoUnit.DAYS.between(from, to));   // 45
System.out.println(ChronoUnit.WEEKS.between(from, to));  // 6
System.out.println(ChronoUnit.MONTHS.between(from, to)); // 1
~~~

**ChronoUnit.between** returns the number of **complete** units according to the rules of the temporal type used.

~~~java
Instant first = Instant.parse("2026-11-27T10:00:00Z");
Instant second = Instant.parse("2026-11-27T11:59:59Z");

System.out.println(ChronoUnit.HOURS.between(first, second)); // 1
System.out.println(Duration.between(first, second)); // PT1H59M59S
~~~

A result of **1** complete hour does not mean the `Duration` is only one hour long.

When "complete months" is required, check **ChronoUnit.MONTHS.between(LocalDate, LocalDate)** rules against your application's contract, especially when starting on the 29th, 30th, or 31st.

## 20. Negative Values, Zero, Comparison, and Overflow

`Duration` has a natural ordering and clear directional operations:

~~~java
Duration a = Duration.ofMinutes(1);
Duration b = Duration.ofSeconds(90);

System.out.println(a.compareTo(b) < 0); // true
System.out.println(Duration.ZERO.isZero()); // true
System.out.println(b.minus(a)); // PT30S
~~~

**`Period` has no general `compareTo`** to compare the exact length of years/months/days. For example:

~~~java
Period oneMonth = Period.ofMonths(1);
Period thirtyDays = Period.ofDays(30);

// Cannot decide which Period is longer
// without knowing the start date.
~~~

Both `Duration` and `Period` can throw **ArithmeticException** when multiplication/addition or unit conversions exceed integer ranges. Date/time operations can also throw **DateTimeException** if calendar limits are exceeded.

For user input, validate negative/zero values, maximum limits, permitted precision, and parse errors, translating them into clear domain errors at the appropriate boundary.

## 21. `Clock` Enables Testing Without Depending on Wall-Clock Time

To compute deadlines relative to the current time, pass a **Clock** into services rather than calling **Instant.now()** directly everywhere.

~~~java
import java.time.*;

Clock fixed = Clock.fixed(
    Instant.parse("2026-11-27T10:00:00Z"),
    ZoneOffset.UTC
);

System.out.println(Instant.now(fixed));
// 2026-11-27T10:00:00Z
~~~

Service example:

~~~java
final class ExpiryService {
    private final Clock clock;

    ExpiryService(Clock clock) {
        this.clock = java.util.Objects.requireNonNull(clock);
    }

    boolean isExpired(Instant deadline) {
        return !Instant.now(clock).isBefore(deadline);
    }
}
~~~

Testing:

~~~java
ExpiryService service = new ExpiryService(
    Clock.fixed(
        Instant.parse("2026-11-27T10:00:00Z"),
        ZoneOffset.UTC
    )
);

System.out.println(service.isExpired(
    Instant.parse("2026-11-27T09:59:59Z")
)); // true
~~~

**Clock.fixed** is suited for determining "now". If you need to **measure the execution time of a block of code**, use a monotonic timer such as **System.nanoTime()**, not the difference between two wall-clock readings that can be adjusted.

~~~java
long startedNanos = System.nanoTime();

// Run the operation to measure.

long elapsedNanos = System.nanoTime() - startedNanos;
Duration processingTime = Duration.ofNanos(elapsedNanos);
~~~

Use only the **difference** between two `nanoTime` readings to measure elapsed time. An absolute `nanoTime` value is not a timestamp and must not replace `Instant`.

## 22. Choosing the Right Type in Common Scenarios

| Requirement | Suitable type | Reason |
|---|---|---|
| Token expires exactly 15 minutes after creation | **Instant + Duration.ofMinutes(15)** | Absolute deadline |
| 3-second HTTP timeout | **Duration.ofSeconds(3)** | Elapsed-time limit |
| Daily reminder at 09:00 local time | **LocalTime + ZoneId + schedule/Period** | Preserves local time across DST |
| Contract renewing monthly | **LocalDate/YearMonth + Period** | Calendar months |
| Age on a reference date | **Period.between(LocalDate, LocalDate)** | Years/months/days |
| Number of nights stayed between two dates | **ChronoUnit.DAYS.between(LocalDate, LocalDate)** | Calendar-day difference |
| Processing time inside the JVM | **System.nanoTime() → Duration** | Execution duration measurement |
| Interval between two recorded timestamps | **Duration.between(Instant, Instant)** | Actual seconds and nanoseconds |

A recurring schedule needs to store complete information on **local date/time, time zone, DST policy, and end-of-month rules**. A single `Duration` cannot fully express those rules.

## 23. Serialization and Data Contracts

**Duration.toString()** and **Period.toString()** produce string representations:

~~~java
Duration delay = Duration.ofMinutes(90);
Period cycle = Period.of(1, 2, 3);

System.out.println(delay); // PT1H30M
System.out.println(cycle); // P1Y2M3D

System.out.println(Duration.parse("PT1H30M").equals(delay)); // true
System.out.println(Period.parse("P1Y2M3D").equals(cycle));    // true
~~~

Saying only "ISO string" is not enough for a good API contract. Specify:

- Field **retryDelay** uses `Duration`, elapsed units, bounded from 1 ms to 30 seconds.
- Field **billingCycle** uses `Period`, accepting months/years, disallowing negative values.
- Field **eventAt** is an `Instant`, not a `Duration`.
- Field **dailyReminder** requires local time + `ZoneId` and a DST policy.

Do not store a `Period` as a fixed number of seconds without a reference start date; do not store a `Duration` as an unlabelled integer and leave clients to guess the unit. If choosing milliseconds, watch out for nanosecond loss and overflow.

## 24. Standalone Example: `Duration`, `Period`, Month-End, and DST

Save the code in **TimeAmountsDemo.java** and run with JDK 27.

~~~java
import java.time.*;

public class TimeAmountsDemo {
    static LocalDate anniversary(LocalDate anchor, long months) {
        YearMonth target = YearMonth.from(anchor).plusMonths(months);
        int day = Math.min(
            anchor.getDayOfMonth(), target.lengthOfMonth()
        );
        return target.atDay(day);
    }

    public static void main(String[] args) {
        // Technical timeout.
        Duration timeout = Duration.ofSeconds(2).plusMillis(500);
        System.out.println("timeout=" + timeout);
        System.out.println("timeoutMillis=" + timeout.toMillis());

        // Calendar age.
        LocalDate born = LocalDate.of(2000, 4, 15);
        LocalDate reference = LocalDate.of(2026, 11, 27);
        Period age = Period.between(born, reference);

        System.out.println("ageYears=" + age.getYears());
        System.out.println("ageMonths=" + age.getMonths());
        System.out.println("ageDays=" + age.getDays());

        // Renewal preserving anchor day.
        LocalDate anchor = LocalDate.of(2024, 1, 31);
        System.out.println("renewal1=" + anniversary(anchor, 1));
        System.out.println("renewal2=" + anniversary(anchor, 2));

        // Two ways to add "one day" across DST.
        ZoneId zone = ZoneId.of("America/New_York");
        ZonedDateTime before = ZonedDateTime.of(
            2026, 3, 7, 12, 0, 0, 0, zone
        );

        ZonedDateTime byCalendar =
            before.plus(Period.ofDays(1));
        ZonedDateTime byDuration =
            before.plus(Duration.ofDays(1));

        System.out.println("calendarTime="
            + byCalendar.toLocalTime());
        System.out.println("elapsedTime="
            + byDuration.toLocalTime());

        System.out.println("calendarElapsedHours="
            + Duration.between(before, byCalendar).toHours());
        System.out.println("elapsedHours="
            + Duration.between(before, byDuration).toHours());

        // Fixed clock for testing.
        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-27T10:00:00Z"),
            ZoneOffset.UTC
        );

        Duration sinceEvent = Duration.between(
            Instant.parse("2026-11-27T09:59:10Z"),
            Instant.now(fixed)
        );

        System.out.println("secondsSinceEvent="
            + sinceEvent.toSeconds());
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 TimeAmountsDemo.java
java TimeAmountsDemo
~~~

Expected output when tzdb includes the 2026 New York DST rules:

~~~text
timeout=PT2.5S
timeoutMillis=2500
ageYears=26
ageMonths=7
ageDays=12
renewal1=2024-02-29
renewal2=2024-03-31
calendarTime=12:00
elapsedTime=13:00
calendarElapsedHours=23
elapsedHours=24
secondsSinceEvent=50
~~~

The program uses a fixed point in time so output is predictable. In real systems, **tzdb** updates can change a country's future time rules; long-term schedules need an explicit policy.

## 25. Common Design Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Using `Duration` to represent "one month" | Months vary in length | Use `Period.ofMonths` and an anchor date |
| Reminders shift by one hour across DST | Adding 24 hours instead of next calendar day | Schedule with `LocalTime` + `ZoneId` |
| Using `LocalDateTime` to measure real elapsed time | Lacks offset/time zone | Convert to `Instant` using zone rules |
| Renewal day 31 permanently turns into 29 | Repeatedly adding months to clamped results | Preserve the anchor date |
| Treating calendar days as hours / 24 | DST has 23- or 25-hour days | Use `Instant` to measure actual hours |
| **Duration.between(LocalDate, LocalDate)** fails | `LocalDate` has no second units | Use `Period` or `DAYS.between` |
| Assuming **getSeconds()** is the entire duration | `Duration` also holds nanoseconds | Use total/`Part` methods appropriately |
| **toNanos()** overflows | Result exceeds `long` | Bound inputs and handle `ArithmeticException` |
| **Period.normalized()** does not change days | Days per month is not fixed | Normalizes only years/months |
| Local time lands in a DST gap | No valid offset exists | Have an adjustment or rejection policy |
| One local time maps to two `Instant`s | DST overlap | Store the right offset or `Instant` |
| Unit tests depend on execution time | Calling `Instant.now()` directly | Inject `Clock.fixed` |
| Measuring runtime with the system wall clock | Wall clock can be adjusted | Use `System.nanoTime()` |
| Confusing **P1M** with **PT1M** | `M` is months in `Period`, minutes in `Duration` | Define exact value types |
| Taking absolute value of negative `Duration` | Masks ordering bugs | Validate endpoint ordering invariants |

## 26. Practice Exercises

**Exercise 1 — `Duration` and units.** Create 2 hours, 15 minutes, 400 milliseconds. Print **toHours**, **toMinutes**, **toMillis**, **toHoursPart**, **toMinutesPart**, and **toMillisPart**. Explain why total minutes and the minutes part differ.

**Exercise 2 — Calendar age.** Given birth date 2004-02-29, compute the `Period` up to 2026-02-28 and 2026-03-01. Compare with age calculation under specific business rules; do not assume one rule applies across all jurisdictions.

**Exercise 3 — End-of-month drift.** Starting from 2024-01-31, generate 6 renewal dates under two policies: adding one month to the previous period, and adding by period index from the anchor date. Record the outputs and explain the difference.

**Exercise 4 — DST transition.** In New York, pick 12:00 on 2026-03-07. Compare **plusDays(1)**, **plusHours(24)**, **plus(Period.ofDays(1))**, and **plus(Duration.ofDays(1))** in local time and elapsed time.

**Exercise 5 — Expiry with `Clock`.** Write a service taking a `Clock` and a `Duration` TTL. Test before expiry, right at expiry, and after expiry using `Clock.fixed`.

**Exercise 6 — Overlap.** For 01:30 on 2026-11-01 in `America/New_York`, create two `ZonedDateTime` values with the two valid offsets. Demonstrate that `LocalDateTime` is identical while `Instant` differs by one hour.

**Exercise 7 — Protocol design.** Choose data types and serialization formats for: a 250 ms timeout, a daily 08:30 reminder schedule, monthly renewal, a UTC deadline, and a batch job's processing duration.

## 27. Checklist for Using `Duration` and `Period` in Java 27

- [ ] Distinguish **elapsed time** from **calendar time** starting from requirements.
- [ ] Use **Duration** for timeouts, seconds/nanoseconds, and `Instant` differences.
- [ ] Use **Period** for ISO calendar years/months/days.
- [ ] Use **ChronoUnit.DAYS.between(LocalDate, LocalDate)** when total calendar days are needed.
- [ ] Do not assume a month is always 30 days or a year is always 365 days.
- [ ] Do not treat `LocalDateTime` as an absolute timestamp without a zone or offset.
- [ ] Use **ZoneId** for local schedules and handle DST gaps and overlaps by policy.
- [ ] Distinguish **Period.ofDays(1)** from **Duration.ofDays(1)** when adding to `ZonedDateTime`.
- [ ] Define rules for days 29, 30, 31, and leap years.
- [ ] Store an anchor date for recurring schedules if date drift must be avoided.
- [ ] Do not confuse **Duration.toMinutes()** with **toMinutesPart()**.
- [ ] Handle parse errors, overflow, and value bounds.
- [ ] Decide whether negative/zero `Duration`s are valid under the contract.
- [ ] Inject **Clock** to test code depending on the current time.
- [ ] Use **System.nanoTime()** for elapsed processing time.
- [ ] Test month-ends, leap years, DST, and interval start/end boundaries.
- [ ] Serialize `Duration`, `Period`, and `Instant` with unambiguous types, formats, and units.

**Conclusion:** `Duration` and `Period` are not two ways of writing the same time amount. **Duration** measures elapsed seconds and nanoseconds; **Period** expresses calendar years, months, and days. Combining them properly with **Instant**, **LocalDate**, **ZonedDateTime**, **ZoneId**, and **Clock** enables Java 27 applications to handle timeouts, recurring schedules, due dates, and daylight saving transitions accurately, unambiguously, and testably.

## References

- [Java SE 27 — Duration](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Duration.html): `Duration`, `between`, `parse`, seconds and nanoseconds.
- [Java SE 27 — Period](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Period.html): `Period`, `normalized`, between two `LocalDate`s, and differences from `Duration`.
- [Java SE 27 — ZonedDateTime](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZonedDateTime.html): local timeline, instant timeline, gaps, and overlaps.
- [Java SE 27 — LocalDate](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalDate.html): calendar arithmetic, month-ends, and leap years.
- [Java SE 27 — Instant](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html): timestamps and timeline.
- [Java SE 27 — Clock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html): replaceable time source for tests.
- [Java SE 27 — ChronoUnit](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/ChronoUnit.html): counting complete units.
