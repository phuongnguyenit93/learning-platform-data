# between, until, and ChronoUnit in Java: Measuring Time Intervals with the Right Semantics

`ChronoUnit.between(start, end)`, `Temporal.until(end, unit)`, `Duration.between(start, end)`, and `Period.between(startDate, endDate)` all belong to the `java.time` API introduced in Java 8 and **remain supported in modern Java**. They all process two points in time, yet **answer different questions**:

- `ChronoUnit.DAYS.between(start, end)`: how many **complete day units**, according to the rules of the input temporal type?
- `start.until(end, ChronoUnit.DAYS)`: the same complete-days measurement, just a different call style.
- `Duration.between(start, end)`: a length described in **seconds/nanoseconds**, suited for measuring elapsed time.
- `Period.between(startDate, endDate)`: an **ISO calendar** interval broken down into years, months, and days.

For example, two local times in New York **two calendar days** apart may actually be **47 real hours** apart when springing forward to daylight saving time, or **49 hours** apart when falling back to standard time. An interval from Jan 31 to Feb 29 may contain 29 days yet contain zero **complete months** according to `MONTHS.between`. These are common bugs when choosing an API by name rather than by business requirement.

This article covers calculation semantics, start/end boundaries, complete units, negative results, leap days and end-of-month, differences between `Period` and `Duration`, time zones and DST, unit constraints, standalone Java examples, and testing.

## 1. Choose the Right Type and Unit Before Calculating

| Business Question | Appropriate Input Type | Commonly Used API |
|---|---|---|
| How many calendar days apart are two dates? | `LocalDate` | `ChronoUnit.DAYS.between` |
| How many complete months or years? | `LocalDate` | `MONTHS.between`, `YEARS.between` |
| What is the calendar interval in years, months, days? | `LocalDate` | `Period.between` |
| How many actual seconds apart are two events? | `Instant` | `Duration.between` |
| How many elapsed hours between two zoned points? | `ZonedDateTime` | `HOURS.between` or `Duration.between` |
| How many calendar days between two points in a zone? | `ZonedDateTime` | `DAYS.between` |
| Need to count working days excluding weekends and holidays | Date + business calendar | Working-day calendar algorithm, not `ChronoUnit` alone |
| Need to schedule at 09:00 local time | `LocalDateTime` + `ZoneId` | Calendar and explicit DST rules |

**Types to understand:**

- `LocalDate` represents an ISO calendar date, **with no time of day or time zone**.
- `LocalDateTime` holds a wall-clock date and time **without an offset/`ZoneId`**, so it does not uniquely identify an instant.
- `Instant` identifies a point on the UTC timeline.
- `ZonedDateTime` has date-time, region, and offset/DST rules.
- `Duration` describes a length in seconds and nanoseconds.
- `Period` describes a **calendar** interval in years, months, and days.

There is no single definition of "day" across all types. `DAYS.between` on `Instant` counts complete 86,400-second blocks; on `ZonedDateTime`, it counts days on the **local timeline** and can span 23- or 25-hour days due to DST.

## 2. What Is ChronoUnit?

`java.time.temporal.ChronoUnit` is an enum implementing `TemporalUnit` that provides standard time units. Use it to measure distance in a unit, or pass it to `until`/`plus`/`minus` when supported by the temporal type.

| ChronoUnit Value | Meaning | Notes |
|---|---|---|
| `NANOS`, `MICROS`, `MILLIS` | Nano-, micro-, millisecond | Measures very small intervals; can overflow `long` for huge spans |
| `SECONDS`, `MINUTES`, `HOURS` | Second, minute, hour | Time-based; suitable for measuring elapsed length |
| `HALF_DAYS` | 12 hours | Still a valid, supported API constant |
| `DAYS`, `WEEKS` | Day and week | Date-based; on `ZonedDateTime` depends on the local timeline |
| `MONTHS`, `YEARS` | Calendar month and year | Cannot be converted accurately using a fixed day count |
| `DECADES`, `CENTURIES`, `MILLENNIA` | 10, 100, 1,000 years | Used for long-term calendars |
| `ERAS` | Calendar era | Not a typical seconds-based measurement |
| `FOREVER` | Symbolic infinite unit | Not used for counting finite units |

Temporal types **do not support every unit**. For instance:

~~~java
LocalDate date = LocalDate.of(2024, 2, 28);

boolean daysSupported = date.isSupported(ChronoUnit.DAYS);   // true
boolean hoursSupported = date.isSupported(ChronoUnit.HOURS); // false
~~~

This snippet requires `import java.time.*;` and `import java.time.temporal.*;`. `LocalDate` has a date but no time of day; calling `HOURS.between` with two `LocalDate` instances throws `UnsupportedTemporalTypeException`. `Instant` measures on the UTC timeline but does not inherently know **which region's calendar month** to use; do not call `MONTHS.between` on two `Instant` instances.

### 2.1. Is a Day in ChronoUnit Always 24 Hours?

~~~java
ChronoUnit.DAYS.isDurationEstimated();  // true
ChronoUnit.HOURS.isDurationEstimated(); // false
ChronoUnit.DAYS.getDuration();          // PT24H
~~~

`getDuration()` returns the **nominal** length of the unit. For date-based units like `DAYS`, the length can be **estimated**: a calendar day can be 23 or 25 hours long in a DST region. `MONTHS` and `YEARS` even more clearly lack a fixed number of seconds across all start dates.

Do not take `ChronoUnit.MONTHS.getDuration()` and divide a `Duration` by that estimated figure to count calendar months. When you need complete months between dates, use `MONTHS.between` with an appropriate date type.

## 3. ChronoUnit.between: Number of Complete Units

Standard syntax:

~~~java
long amount = ChronoUnit.DAYS.between(start, end);
~~~

`TemporalUnit.between` takes `startInclusive` and `endExclusive`. It computes a **`long` integer representing complete units**, never returning a fractional number or rounding up.

- `end` after `start`: the result is typically positive.
- Both points equal: the result is `0`.
- `end` before `start`: the result is negative.
- Interval shorter than one unit: the result can be `0` or only the completed units.
- Both temporal types must be compatible; the unit must be supported.
- The method is read-only and does not mutate either date-time object.
- It can throw `DateTimeException`, `UnsupportedTemporalTypeException`, or `ArithmeticException` if it cannot be computed.

### 3.1. Start-Inclusive and End-Exclusive Is Not Counting Both Dates

~~~java
LocalDate start = LocalDate.of(2024, 3, 1);
LocalDate end = LocalDate.of(2024, 3, 2);

long days = ChronoUnit.DAYS.between(start, end); // 1
~~~

The result is 1 because the span from **start of Mar 1 to start of Mar 2** is exactly one day. It is **not** counting how many date labels ("Mar 1 and Mar 2") are in a list.

In hotel booking logic, `DAYS.between(checkIn, checkOut)` is typically the number of **nights stayed**. In reports counting both endpoints, a different rule may apply after validating the dates. Do not blindly add 1 to every `between` result without verifying requirements.

### 3.2. Java Knows Leap Years Automatically

~~~java
LocalDate from = LocalDate.of(2024, 2, 28);
LocalDate to = LocalDate.of(2024, 3, 1);

long leapDays = ChronoUnit.DAYS.between(from, to); // 2
~~~

2024 has Feb 29, so from the start of Feb 28 to the start of Mar 1 is **two days**. Do not hand-code day/month subtraction arithmetic or assume every month has 30 days.

### 3.3. Reverse Direction and Negative Values

~~~java
long forward = ChronoUnit.DAYS.between(
        LocalDate.of(2024, 2, 28),
        LocalDate.of(2024, 3, 1)); // 2

long backward = ChronoUnit.DAYS.between(
        LocalDate.of(2024, 3, 1),
        LocalDate.of(2024, 2, 28)); // -2
~~~

When an SLA or payment due date needs to know whether it is overdue, **the positive/negative sign has business meaning**. If an end point must not precede a start point, reject invalid inputs instead of taking `abs` and masking the bug. Note also that `Math.abs(long)` cannot represent a positive value for `Long.MIN_VALUE`.

### 3.4. Incomplete Units Are Truncated

~~~java
LocalDateTime a = LocalDateTime.of(2024, 1, 1, 11, 30);
LocalDateTime b = LocalDateTime.of(2024, 1, 1, 13, 29);

long hours = ChronoUnit.HOURS.between(a, b);   // 1
long minutes = ChronoUnit.MINUTES.between(a, b); // 119
~~~

A 1-hour-59-minute interval contains **one complete hour**, not 2. Similarly, a 9-day span measured in `WEEKS` contains only 1 complete week. If you need to represent 1 hour and 59 minutes, use `Duration.between` and extract appropriate components; do not treat `HOURS.between` as rounding up.

### 3.5. Do Not Mix Arbitrary Temporal Types

The contract allows some compatible conversions and may **convert the second temporal to match the type of the first**, but not every pairing is valid. Ideally, pass the **same temporal type** chosen for the requirement:

~~~java
Instant a = Instant.parse("2024-01-01T00:00:00Z");
Instant b = Instant.parse("2024-01-02T00:00:00Z");

long hours = ChronoUnit.HOURS.between(a, b); // 24
~~~

If one endpoint is `LocalDateTime` and the other is `ZonedDateTime`, decide whether time-zone and DST rules apply and convert both to the same model. Do not rely on implicit conversions for business decisions.

## 4. Temporal.until: Same Measurement, Called from Start

`Temporal.until(endExclusive, unit)` calculates the number of complete units from the target object to the end point. The following two lines are **equivalent** when both temporals and the unit are compatible:

~~~java
long byUnit = ChronoUnit.DAYS.between(start, end);
long byTemporal = start.until(end, ChronoUnit.DAYS);
~~~

When `start` and `end` are `LocalDate`, `byUnit == byTemporal`. Choose whichever reads more clearly:

- `DAYS.between(start, end)` emphasizes the **unit**.
- `start.until(end, DAYS)` emphasizes the **start point**.

There is no hidden difference such as one including the end date while the other excludes it. Nor does `until` default to the current time: the caller always supplies `end`.

### 4.1. Two LocalDate.until Overloads Return Different Types

~~~java
LocalDate start = LocalDate.of(2024, 1, 15);
LocalDate end = LocalDate.of(2025, 3, 18);

long months = start.until(end, ChronoUnit.MONTHS); // 14
Period period = start.until(end);                  // P1Y2M3D
~~~

`until(end, MONTHS)` returns a **`long`**: 14 complete months. `LocalDate.until(end)` with no unit parameter returns **`Period`**: one year, two months, and three days. Do not write `long x = start.until(end)`—that is a type error—and do not use `period.getMonths()` as the total number of months.

If you need today's date in production code, pass a `Clock` into the service and obtain the date using the appropriate `ZoneId`. In tests, prefer fixed dates rather than `LocalDate.now()` so results do not change with execution time.

## 5. Complete Months Differ from Adding One Month

A common trap with end-of-month dates:

~~~java
LocalDate jan31 = LocalDate.of(2024, 1, 31);
LocalDate feb29 = LocalDate.of(2024, 2, 29);

long wholeMonths = ChronoUnit.MONTHS.between(jan31, feb29); // 0
LocalDate next = jan31.plusMonths(1);                     // 2024-02-29
Period calendar = Period.between(jan31, feb29);          // P29D
~~~

`plusMonths(1)` clamps **Jan 31 to Feb 29** in a leap year because February has no 31st day. However, `MONTHS.between(Jan 31, Feb 29)` does not count one **complete month under day-of-month comparison rules**, so the result is **0**. `Period.between` represents this interval as 29 days.

Therefore, **`plusMonths` and `MONTHS.between` are not exact inverses across every date**. For payroll cycles, contract renewals, or age in "full months", explicitly define the end-of-month rule.

Longer-span example:

~~~java
LocalDate from = LocalDate.of(2024, 1, 15);
LocalDate to = LocalDate.of(2025, 3, 18);

long fullMonths = ChronoUnit.MONTHS.between(from, to); // 14
Period parts = Period.between(from, to);              // P1Y2M3D
~~~

`parts.getYears()` is 1, `getMonths()` is 2, and `getDays()` is 3. **`getMonths()` is not the total number of months between the two points**, just as `getDays()` is not the total number of days between them. When you need the actual total calendar days, use `ChronoUnit.DAYS.between(from, to)`.

**Do not treat 365 days as one year or 30 days as one month.** Leap years and month lengths vary; `ChronoUnit.YEARS`/`MONTHS` use complete calendar rules rather than dividing by an average day count.

## 6. Period.between: An ISO Calendar Interval

`Period.between(LocalDate startDateInclusive, LocalDate endDateExclusive)` computes the interval in **ISO calendar years, months, and days**.

~~~java
Period p = Period.between(
        LocalDate.of(2024, 1, 15),
        LocalDate.of(2025, 3, 18));

System.out.println(p); // P1Y2M3D
~~~

Two equivalent ways to write this on `LocalDate`:

~~~java
Period p1 = Period.between(startDate, endDate);
Period p2 = startDate.until(endDate);
~~~

Unlike `Duration`, `Period.ofMonths(1)` **is not a fixed number of seconds**. Depending on the start date, a calendar month has 28/29/30/31 days; when tied to a region with DST, the actual number of hours can also vary.

`Period` has no built-in knowledge of "working days" or public holidays. If you need to calculate 5 working days, you need a business calendar, weekend rules, holidays, and the appropriate region.

### 6.1. Adding Period on ZonedDateTime

~~~java
ZonedDateTime meeting = ZonedDateTime.of(
        2024, 3, 9, 12, 0, 0, 0,
        ZoneId.of("America/New_York"));

ZonedDateTime plusCalendar = meeting.plus(Period.ofDays(2));
ZonedDateTime plusElapsed = meeting.plus(Duration.ofHours(48));
~~~

Across the spring-forward transition to daylight saving time, `plusCalendar` lands on **12:00 on Mar 11** in local time, whereas `plusElapsed` lands on **13:00 on Mar 11** because it adds exactly 48 elapsed hours. These are two distinct calendar requirements. Do not use a 48-hour `Duration` in place of two civil days if the product must keep the same wall-clock time.

## 7. Duration.between: Time Based on Seconds and Nanos

`Duration.between(start, end)` returns a `Duration`, not months or years. It is useful for measuring intervals on the timeline:

~~~java
Instant start = Instant.parse("2024-01-01T00:00:00Z");
Instant end = Instant.parse("2024-01-01T01:30:00Z");

Duration elapsed = Duration.between(start, end); // PT1H30M
long fullHours = ChronoUnit.HOURS.between(start, end); // 1
~~~

A `Duration` can be negative if `end` is earlier than `start`. `Duration.toHours()` and `toMinutes()` also provide **whole unit counts**; if you need broken-down parts, use `toHoursPart()`/`toMinutesPart()` (Java 9+) or compute from the seconds/nano components.

### 7.1. LocalDateTime Has No Time Zone

~~~java
LocalDateTime a = LocalDateTime.of(2024, 1, 1, 11, 30);
LocalDateTime b = LocalDateTime.of(2024, 1, 1, 13, 29);

Duration localDifference = Duration.between(a, b); // PT1H59M
~~~

This measures **local date-time without a ZoneId**. It does not know whether a region underwent a DST change. When you need actual elapsed time between two moments in a city, select a `ZoneId` and resolve local times into `ZonedDateTime`/`Instant` before measuring.

### 7.2. Duration.between Cannot Be Used Directly on LocalDate

`Duration` requires a temporal supporting second-based units. `LocalDate` has no seconds:

~~~java
LocalDate a = LocalDate.of(2024, 1, 1);
LocalDate b = LocalDate.of(2024, 1, 2);

// Duration.between(a, b); // UnsupportedTemporalTypeException
long days = ChronoUnit.DAYS.between(a, b); // 1
Period p = Period.between(a, b);          // P1D
~~~

Do not inject an assumed "00:00 UTC" onto plain dates just to force `Duration` creation if the domain has not specified a time zone. Use calendar dates or require time-of-day information.

## 8. DST: Two Calendar Days Might Not Be 48 Hours

In `America/New_York` in 2024:

~~~java
ZoneId ny = ZoneId.of("America/New_York");

ZonedDateTime from = ZonedDateTime.of(
        2024, 3, 9, 12, 0, 0, 0, ny);
ZonedDateTime to = ZonedDateTime.of(
        2024, 3, 11, 12, 0, 0, 0, ny);

long calendarDays = ChronoUnit.DAYS.between(from, to); // 2
long elapsedHours = ChronoUnit.HOURS.between(from, to); // 47
Duration realElapsed = Duration.between(from, to);     // PT47H
~~~

Over that weekend, clocks sprang forward to DST, "losing" one hour. From 12:00 on the 9th to 12:00 on the 11th is **two calendar days**, yet only **47 real hours**.

In the fall transition back to standard time:

~~~java
ZonedDateTime a = ZonedDateTime.of(
        2024, 11, 2, 12, 0, 0, 0, ny);
ZonedDateTime b = ZonedDateTime.of(
        2024, 11, 4, 12, 0, 0, 0, ny);

long days = ChronoUnit.DAYS.between(a, b);  // 2
long hours = ChronoUnit.HOURS.between(a, b); // 49
~~~

The snippets above are **illustrative fragments in separate scopes**, requiring `import java.time.*` and `import java.time.temporal.*`.

### 8.1. Why Can the Same API Return Different Day Counts?

`ZonedDateTime.until` computes:

- **Date-based units** like `DAYS`, `MONTHS`: on the **local timeline**, reflecting local date-time in the zone.
- **Time-based units** like `HOURS`, `SECONDS`: on the **instant timeline**, reflecting real elapsed time.

If we convert the two spring `ZonedDateTime` values above to `Instant`:

~~~java
long daysFromZoned = ChronoUnit.DAYS.between(from, to); // 2

long daysFromInstant = ChronoUnit.DAYS.between(
        from.toInstant(), to.toInstant()); // 1

long hoursFromLocal = ChronoUnit.HOURS.between(
        from.toLocalDateTime(), to.toLocalDateTime()); // 48

long hoursFromInstant = ChronoUnit.HOURS.between(
        from.toInstant(), to.toInstant()); // 47
~~~

**There is no contradiction.** On `Instant`, `DAYS` corresponds to **24-hour** blocks: 47 hours contains only one complete 24-hour block. On `ZonedDateTime`, `DAYS` is the number of complete days on the local timeline. On `LocalDateTime`, the two wall-clock times are 48 hours apart because DST information was discarded.

### 8.2. Be Careful When Comparing Two ZonedDateTimes in Different Zones

By the `ZonedDateTime.until` contract, if the end point has a different zone, it is converted to the zone of the start point before calculating. If you need to measure **real hours**, converting both to `Instant` expresses that clearly:

~~~java
Duration elapsed = Duration.between(
        first.toInstant(), second.toInstant());
~~~

If you need to measure **calendar days**, first pick the business zone, convert both points to that same `ZoneId` via `withZoneSameInstant`, and measure `DAYS`. Do not let the server's implicit default zone decide something that needs consistency.

## 9. Cases Not Supported by the API

Not every unit works with every type:

~~~java
LocalDate from = LocalDate.of(2024, 2, 28);
LocalDate to = LocalDate.of(2024, 3, 1);

// Wrong: ChronoUnit.HOURS.between(from, to);
// Wrong: Duration.between(from, to);

boolean canMeasureHours = from.isSupported(ChronoUnit.HOURS);
// false
~~~

The two commented-out invalid calls would throw `UnsupportedTemporalTypeException` if executed. If inputs have no time of day, an honest total hour count cannot be determined.

**Errors you should proactively check for:**

- Unsupported unit: `UnsupportedTemporalTypeException`.
- Incompatible or non-convertible temporals: `DateTimeException`.
- Very large intervals with small units: `ArithmeticException` from overflow.
- Invalid or null input: API-specific exceptions; validate contracts up front.
- End before start: negative results are meaningful, not automatically errors.

`ChronoUnit.between` returns `long`; do not cast to `int` if long calendar spans could exceed 2,147,483,647 units. With nanoseconds, even ranges much shorter than years—or distant epochs—can overflow `long`.

## 10. Business Scenarios: Choosing the API by the Question

### 10.1. Nights Stayed

~~~java
LocalDate checkIn = LocalDate.parse("2024-07-01");
LocalDate checkOut = LocalDate.parse("2024-07-04");

long nights = ChronoUnit.DAYS.between(checkIn, checkOut); // 3
~~~

This is the number of nights from check-in day up to before check-out day. If check-out precedes check-in, report an error rather than using `Math.abs` to hide reversed ordering. For same-day stays, product policy determines whether it is permitted.

### 10.2. Age in Complete Years

~~~java
LocalDate birth = LocalDate.parse("2000-06-10");
LocalDate asOf = LocalDate.parse("2024-06-09");

long completeYears = ChronoUnit.YEARS.between(birth, asOf); // 23
~~~

For a Feb 29 birth date, some legal policies specify different anniversary dates in non-leap years; `ChronoUnit.YEARS` follows ISO calendar measurement and does not replace local regulations.

### 10.3. API Latency and TTL

~~~java
Instant created = Instant.parse("2024-01-01T00:00:00Z");
Instant expires = created.plus(Duration.ofMinutes(90));

Duration ttl = Duration.between(created, expires); // PT1H30M
~~~

For timeouts/TTLs needing **90 actual minutes**, use `Instant` and `Duration`. For a notification schedule like "09:00 daily in New York", use `LocalTime`/`ZoneId` and calendar rules—do not replace daily schedules with a fixed 24-hour interval.

When measuring **execution duration inside a single process** with a monotonic clock, consider `System.nanoTime()` to avoid wall-clock shifts; for stored points compared across machines, use `Instant` with an appropriate time-synchronization policy.

### 10.4. End-of-Month Contract Terms

~~~java
LocalDate signedAt = LocalDate.of(2024, 1, 31);
LocalDate nextBillDate = signedAt.plusMonths(1); // 2024-02-29

long elapsedFullMonths =
        ChronoUnit.MONTHS.between(signedAt, nextBillDate); // 0
~~~

These are two distinct semantics. The rule "next billing date is the last day of the month if the corresponding day does not exist" is solved by calendar addition; measuring "how many complete months have passed according to ChronoUnit" is a different question. Document the policy in product specs and test month-ends and leap years.

### 10.5. Working Days Are Not Calendar Days

From Friday to Monday is three calendar days in many date pairs, which does not mean three **working** days. If working days are needed, incorporate weekend rules, holidays, and relevant `ZoneId`/location; `ChronoUnit.DAYS` knows nothing of company holiday calendars.

## 11. Complete Verified Java Program

Create file **`BetweenUntilDemo.java`**. The program below runs on JDK 17+ and uses only `java.time` APIs available since Java 8, with no external libraries. All points in time are fixed so stdout does not depend on execution time or the machine's default time zone.

~~~java
import java.time.*;
import java.time.temporal.*;

public class BetweenUntilDemo {
    public static void main(String[] args) {
        LocalDate from = LocalDate.of(2024, 2, 28);
        LocalDate to = LocalDate.of(2024, 3, 1);
        System.out.println("Leap days: "
                + ChronoUnit.DAYS.between(from, to));
        System.out.println("Until DAYS: "
                + from.until(to, ChronoUnit.DAYS));
        System.out.println("Reverse days: "
                + ChronoUnit.DAYS.between(to, from));
        System.out.println("Nine days in weeks: "
                + ChronoUnit.WEEKS.between(
                        LocalDate.of(2024, 1, 1),
                        LocalDate.of(2024, 1, 10)));

        LocalDate jan31 = LocalDate.of(2024, 1, 31);
        LocalDate feb29 = LocalDate.of(2024, 2, 29);
        System.out.println("Full months Jan31-Feb29: "
                + ChronoUnit.MONTHS.between(jan31, feb29));
        System.out.println("One calendar month added: "
                + jan31.plusMonths(1));
        System.out.println("Period Jan31-Feb29: "
                + Period.between(jan31, feb29));

        LocalDate yStart = LocalDate.of(2024, 1, 15);
        LocalDate yEnd = LocalDate.of(2025, 3, 18);
        System.out.println("Whole months: "
                + ChronoUnit.MONTHS.between(yStart, yEnd));
        System.out.println("Calendar period: "
                + Period.between(yStart, yEnd));

        LocalDateTime t1 = LocalDateTime.of(2024, 1, 1, 11, 30);
        LocalDateTime t2 = LocalDateTime.of(2024, 1, 1, 13, 29);
        System.out.println("Complete hours: "
                + ChronoUnit.HOURS.between(t1, t2));
        System.out.println("Complete minutes: "
                + t1.until(t2, ChronoUnit.MINUTES));
        System.out.println("Reverse hours: "
                + ChronoUnit.HOURS.between(t2, t1));
        System.out.println("Duration: "
                + Duration.between(t1, t2));

        ZoneId ny = ZoneId.of("America/New_York");
        ZonedDateTime springStart =
                ZonedDateTime.of(2024, 3, 9, 12, 0, 0, 0, ny);
        ZonedDateTime springEnd =
                ZonedDateTime.of(2024, 3, 11, 12, 0, 0, 0, ny);
        System.out.println("Spring date-based DAYS: "
                + ChronoUnit.DAYS.between(springStart, springEnd));
        System.out.println("Spring elapsed HOURS: "
                + ChronoUnit.HOURS.between(springStart, springEnd));
        System.out.println("Spring Duration: "
                + Duration.between(springStart, springEnd));
        System.out.println("Spring instant DAYS: "
                + ChronoUnit.DAYS.between(
                        springStart.toInstant(), springEnd.toInstant()));
        System.out.println("Spring local HOURS: "
                + ChronoUnit.HOURS.between(
                        springStart.toLocalDateTime(),
                        springEnd.toLocalDateTime()));

        ZonedDateTime fallStart =
                ZonedDateTime.of(2024, 11, 2, 12, 0, 0, 0, ny);
        ZonedDateTime fallEnd =
                ZonedDateTime.of(2024, 11, 4, 12, 0, 0, 0, ny);
        System.out.println("Fall date-based DAYS: "
                + ChronoUnit.DAYS.between(fallStart, fallEnd));
        System.out.println("Fall elapsed HOURS: "
                + ChronoUnit.HOURS.between(fallStart, fallEnd));

        System.out.println("DAYS estimated: "
                + ChronoUnit.DAYS.isDurationEstimated());
        System.out.println("HOURS estimated: "
                + ChronoUnit.HOURS.isDurationEstimated());
        System.out.println("Nominal day duration: "
                + ChronoUnit.DAYS.getDuration());
        System.out.println("LocalDate supports HOURS: "
                + from.isSupported(ChronoUnit.HOURS));

        try {
            ChronoUnit.HOURS.between(from, to);
        } catch (UnsupportedTemporalTypeException expected) {
            System.out.println("HOURS on LocalDate rejected");
        }
        try {
            Duration.between(from, to);
        } catch (UnsupportedTemporalTypeException expected) {
            System.out.println("Duration on LocalDate rejected");
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 BetweenUntilDemo.java
java BetweenUntilDemo
~~~

Verified stdout:

~~~text
Leap days: 2
Until DAYS: 2
Reverse days: -2
Nine days in weeks: 1
Full months Jan31-Feb29: 0
One calendar month added: 2024-02-29
Period Jan31-Feb29: P29D
Whole months: 14
Calendar period: P1Y2M3D
Complete hours: 1
Complete minutes: 119
Reverse hours: -1
Duration: PT1H59M
Spring date-based DAYS: 2
Spring elapsed HOURS: 47
Spring Duration: PT47H
Spring instant DAYS: 1
Spring local HOURS: 48
Fall date-based DAYS: 2
Fall elapsed HOURS: 49
DAYS estimated: true
HOURS estimated: false
Nominal day duration: PT24H
LocalDate supports HOURS: false
HOURS on LocalDate rejected
Duration on LocalDate rejected
~~~

**Explanation of each output group:**

1. `Leap days: 2`, `Until DAYS: 2` prove the two methods return identical values; reversing the order yields `Reverse days: -2`.
2. `Nine days in weeks: 1` counts **one complete week** in 9 days.
3. `Full months Jan31-Feb29: 0` and `One calendar month added: 2024-02-29` illustrate the difference between measuring complete months and adding one calendar month.
4. `Period Jan31-Feb29: P29D`; `Whole months: 14` and `Calendar period: P1Y2M3D` distinguish total unit counts from broken-down calendar components.
5. `Complete hours: 1`, `Complete minutes: 119`, and `Duration: PT1H59M` illustrate truncated fractional remainders.
6. `Spring date-based DAYS: 2` differs from `Spring elapsed HOURS: 47` and `Spring instant DAYS: 1` due to DST. `Spring local HOURS: 48` illustrates `LocalDateTime` lacking zone information.
7. `Fall elapsed HOURS: 49` occurs when clocks roll back one hour.
8. `DAYS estimated: true` yet `Nominal day duration: PT24H` because calendar days may not be exactly 24 hours long.
9. `LocalDate supports HOURS: false` and the two rejected lines demonstrate unit checks, avoiding forcing `LocalDate` into second-based measurements.

The New York data fixes the 2024 DST transition dates for exact verification. Do not infer that DST rules remain immutable for all future years; regional data can be updated by law.

## 12. Testing Essential Invariants

| Scenario | Expected Result |
|---|---|
| Same two dates | `DAYS.between` returns 0 |
| Earlier to later | Positive result equal to complete units |
| Reversed endpoints | Negative result |
| 1 hour 59 minutes in HOURS | Only 1 complete hour |
| 9 days in WEEKS | 1 complete week |
| Across 2024 leap year | Accurately counts Feb 29 |
| From Jan 31 to Feb 29, 2024 | `MONTHS.between` is 0; `plusMonths(1)` gives Feb 29 |
| `LocalDate.until(end)` | Returns `Period` |
| `LocalDate.until(end, DAYS)` | Returns `long` |
| `Duration.between` with LocalDate | Rejected; no seconds field |
| `HOURS.between` with LocalDate | `UnsupportedTemporalTypeException` |
| Two calendar days across spring DST in New York | `DAYS` on `ZonedDateTime` = 2, `HOURS` = 47 |
| Two calendar days across fall DST in New York | `DAYS` = 2, `HOURS` = 49 |
| `DAYS` on two Instants 47h apart | 1 complete 24-hour block |
| Incompatible input types | Clear error or documented conversion |
| Very large span measured in nanoseconds | Check for `long` overflow |
| Working-day requirement | Dedicated holiday/weekend calendar |

An equivalence test:

~~~java
LocalDate a = LocalDate.of(2024, 2, 28);
LocalDate b = LocalDate.of(2024, 3, 1);

long x = ChronoUnit.DAYS.between(a, b);
long y = a.until(b, ChronoUnit.DAYS);

if (x != y || x != 2) {
    throw new AssertionError("Wrong number of days");
}
~~~

In date-time tests, use **fixed points** rather than `LocalDate.now()` or `ZoneId.systemDefault()` when deterministic output is desired. If production needs "now", inject `Clock` into services and pass `Clock.fixed(...)` in tests.

For DST, test both **wall-clock hours** and **actual `Instant` values**; looking only at a `DAYS` count can hide duration bugs. When testing working-day algorithms, use a holiday dataset controlled by the application itself rather than expecting `java.time` to know local holiday calendars.

## 13. Common Mistakes

**1. Assuming `between` counts both start and end dates.** The API uses start-inclusive/end-exclusive; inclusive day counting is a separate business rule.

**2. Treating `between` as returning fractional units.** It returns a `long` count of complete units; 1 hour 59 minutes in `HOURS` is 1.

**3. Confusing the two overloads of `LocalDate.until`.** With a unit it returns `long`; without a unit it returns `Period`.

**4. Using `Duration` for two `LocalDate`s.** `LocalDate` does not support seconds; use `DAYS` or `Period`.

**5. Converting months by dividing days by 30.** Month lengths vary; calendar months require `ChronoUnit.MONTHS`/`Period`.

**6. Believing `plusMonths` is an exact inverse of `MONTHS.between`.** Month-ends can be clamped; Jan 31 → Feb 29 differs from complete-month measurement.

**7. Using `Period.getMonths()` as total months.** `P1Y2M3D` has component `months=2`, while total complete months may be 14.

**8. Assuming a `ZonedDateTime` day is always 24 hours.** DST can make calendar days 23 or 25 hours long.

**9. Treating `LocalDateTime` as a UTC instant.** It has no `ZoneId` or offset and does not reflect DST.

**10. Measuring calendar days using `DAYS.between` on `Instant`.** `Instant` counts 24-hour blocks; `ZonedDateTime` counts local calendar days in the zone.

**11. Using `ZoneId.systemDefault()` to interpret every user's time.** The server may be in a different time zone; pass the domain's `ZoneId`.

**12. Calling `MONTHS.between` on `Instant`.** `Instant` lacks a regional calendar to measure months.

**13. Thinking `DAYS.getDuration() == PT24H` guarantees all calendar days are 24h.** Date-based units have estimated durations.

**14. Failing to check negative values.** For deadlines, `end` before `start` can indicate an error; do not call `abs` blindly and hide inverted ordering.

**15. Using `ChronoUnit.DAYS` for working days.** It does not exclude weekends or holidays.

**16. Mixing `Period` and `Duration` as interchangeable.** One is calendar-based, the other is seconds-based.

**17. Failing to check unit support.** `LocalDate` has no `HOURS`, `Instant` has no `MONTHS`; choose the right type.

**18. Forgetting overflow when returning `long` or casting to `int`.** With huge spans and tiny units, `ArithmeticException` or cast overflow can happen.

## 14. Self-Study Exercises

1. What is `DAYS.between(2024-02-28, 2024-03-01)`? What if the order is reversed?
2. Why does `HOURS.between(11:30, 13:29)` equal 1, while `MINUTES.between` equals 119?
3. For 2024-01-31 and 2024-02-29, what is `MONTHS.between`? What date does `plusMonths(1)` return?
4. How is `Period.between(2024-01-15, 2025-03-18)` represented? Does `getMonths()` equal total months?
5. Do `start.until(end)` and `start.until(end, ChronoUnit.DAYS)` return the same type or different types?
6. Why is `Duration.between(LocalDate, LocalDate)` inappropriate?
7. In New York, how many real hours apart are two calendar days from 2024-03-09 12:00 to 2024-03-11 12:00?
8. Convert the two `ZonedDateTime` values from question 7 to `Instant` and measure `DAYS`; what do you get?
9. Across fall DST from Nov 2 to Nov 4, 2024 in New York, at 12:00, how many hours?
10. When needing an exact 48-hour wait, should you use a 2-day `Period` or a 48-hour `Duration`?
11. When wanting to always send a notification at 09:00 local time, which types should you use?
12. Is there a contradiction between `ChronoUnit.DAYS.isDurationEstimated()` being `true` and `getDuration()` being `PT24H`?
13. Can working days be calculated using only `DAYS.between`?
14. Name two unsupported measurements for `LocalDate` or `Instant`.

**Suggested answers:** (1) 2 and -2. (2) Because only complete units are counted. (3) 0 and 2024-02-29. (4) `P1Y2M3D`; `getMonths` is 2, not 14. (5) Different: `Period` and `long`. (6) Missing seconds information. (7) 47 hours. (8) 1 day of 24 hours. (9) 49 hours. (10) 48h `Duration`. (11) `LocalTime`/`LocalDate` + `ZoneId` with DST policies. (12) No; calendar days can be 23 or 25 hours long. (13) No; a business/holiday calendar is needed. (14) `HOURS.between(LocalDate, LocalDate)`, `MONTHS.between(Instant, Instant)`, or `Duration.between(LocalDate, LocalDate)`.

## Summary

`ChronoUnit.between` and `Temporal.until(end, unit)` are two **equivalent ways to compute complete unit counts**. `LocalDate.until(end)` without a unit returns `Period`, while `Duration.between` describes a length in seconds/nanos. For calendar days/months/years, prefer `LocalDate` with `ChronoUnit`/`Period`. For real seconds/hours, prefer `Instant`/`ZonedDateTime` with `Duration`. Across DST, **a calendar day is not identical to a 24-hour interval**, and a calendar month is not identical to 30 days. Design the requirements, inputs, and units clearly before writing code.

### Current Official Documentation

- [Oracle Java SE 27 — ChronoUnit](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/ChronoUnit.html)
- [Oracle Java SE 27 — TemporalUnit.between](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/TemporalUnit.html)
- [Oracle Java SE 27 — Temporal.until](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/Temporal.html)
- [Oracle Java SE 27 — LocalDate.until](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalDate.html)
- [Oracle Java SE 27 — Period](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Period.html)
- [Oracle Java SE 27 — Duration.between](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Duration.html)
- [Oracle Java SE 27 — ZonedDateTime.until and DST](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZonedDateTime.html)
- [Oracle Java SE 27 — Instant](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html)
