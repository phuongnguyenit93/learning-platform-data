# Finding Start of Month, End of Month, and Next Weekday with TemporalAdjusters (Java 8+)

In scheduling, accounting, and reporting applications, questions like "what is the first day of the month?", "what day does this month end?", or "what date does next Monday fall on?" arise constantly. Rather than manually calculating days per month, writing manual day additions, or relying on the machine's default time zone, Java provides the `java.time` APIs, which are expressive, immutable, and actively supported in modern JDKs.

This lesson focuses on `TemporalAdjusters.firstDayOfMonth()`, `lastDayOfMonth()`, `firstDayOfNextMonth()`, `next(DayOfWeek)`, `nextOrSame(DayOfWeek)`, `firstInMonth`, `lastInMonth`, and `dayOfWeekInMonth`, alongside `YearMonth` and `Clock`. The core point is distinguishing **calendar date**, **local time**, and **actual instant (Instant)**, while precisely determining whether "next" includes today or not.

## 1. Choosing Data Types by Contract

| Need | Java Type | Reason |
| --- | --- | --- |
| A calendar date without time/zone | `LocalDate` | Best suited for finding start/end of month and weekdays |
| A monthly period, e.g., `2024-02` | `YearMonth` | Avoids picking a dummy day in the month |
| Day of the week | `DayOfWeek` | Enum `MONDAY` through `SUNDAY` |
| Date adjustment strategy | `TemporalAdjuster` | Applied via `date.with(adjuster)` |
| Factory for standard adjustment rules | `TemporalAdjusters` | Provides `firstDayOfMonth`, `next`, `lastInMonth`, etc. |
| Today in a region with a testable clock | `Clock` + `LocalDate.now(clock)` | Independent of CI machine time zone/date |
| Date-time without a known time zone | `LocalDateTime` | Holds local date and local clock time |
| Date-time with a specific region | `ZonedDateTime` | Applies IANA/DST rules when needed |
| An event that has occurred | `Instant` | Has a definite position on the timeline |

**`LocalDate` is not a UTC timestamp.** March 1 can begin at different instants between Vietnam and the US. All "start of month" and "Monday" calculations should be determined first on a calendar date in the business region, converting to `Instant` only when a `ZoneId` and time of day are known.

## 2. `TemporalAdjuster`, `TemporalAdjusters`, and `with(...)`

`TemporalAdjuster` is an interface representing a rule for adjusting a `Temporal` value. The `TemporalAdjusters` class provides `static` factory methods creating common date rules. The clear, API-recommended way to apply one is calling `with(adjuster)` on the target object.

~~~java
import java.time.*;
import java.time.temporal.*;

LocalDate date = LocalDate.of(2024, 2, 15);

LocalDate first = date.with(TemporalAdjusters.firstDayOfMonth());
LocalDate last = date.with(TemporalAdjusters.lastDayOfMonth());
LocalDate nextMonday =
        date.with(TemporalAdjusters.next(DayOfWeek.MONDAY));
~~~

The results are `2024-02-01`, `2024-02-29`, and `2024-02-19`, respectively. Because `LocalDate` is immutable, `with(...)` **returns a new value** without modifying `date`. Calling `date.with(adjuster);` without assigning the result leaves `date` unchanged.

An adjuster can be reused:

~~~java
TemporalAdjuster monthEnd = TemporalAdjusters.lastDayOfMonth();

LocalDate leap = LocalDate.of(2024, 2, 15).with(monthEnd);
LocalDate normal = LocalDate.of(2025, 2, 15).with(monthEnd);
// leap = 2024-02-29; normal = 2025-02-28.
~~~

Standard `TemporalAdjusters` have immutable implementations. Do not apply an adjuster based on `DAY_OF_MONTH` directly to an `Instant` (which lacks calendar date fields): to get a month from an instant, first convert it to a `LocalDate` in the appropriate time zone.

## 3. Getting the First Day of the Month

For any `LocalDate`:

~~~java
LocalDate base = LocalDate.of(2024, 2, 15);
LocalDate first = base.with(TemporalAdjusters.firstDayOfMonth());
// 2024-02-01.
~~~

Other supported ways to express this:

~~~java
LocalDate byMethod = base.withDayOfMonth(1);
LocalDate byYearMonth = YearMonth.from(base).atDay(1);
~~~

They all refer to day 1 of the **month containing the source date**, not next month. If the source date is already day 1, the result has the same value; it does not jump to another month.

**Do not use `base.plusMonths(1)` to find the start of next month**: from `2024-02-15` that returns `2024-03-15`; use `firstDayOfNextMonth()` or advance `YearMonth` and call `atDay(1)`.

## 4. Finding the Last Day of the Month Correctly Including Leap Years

`TemporalAdjusters.lastDayOfMonth()` sets the day-of-month to the last valid day. The API uses the real month and year, automatically handling 28, 29, 30, or 31 days:

~~~java
LocalDate leap = LocalDate.of(2024, 2, 15)
        .with(TemporalAdjusters.lastDayOfMonth());
// 2024-02-29.

LocalDate common = LocalDate.of(2025, 2, 15)
        .with(TemporalAdjusters.lastDayOfMonth());
// 2025-02-28.
~~~

| Month | Last Day |
| --- | --- |
| `2024-01` | `2024-01-31` |
| `2024-02` (leap) | `2024-02-29` |
| `2025-02` (common) | `2025-02-28` |
| `2024-04` | `2024-04-30` |
| `2024-12` | `2024-12-31` |

Alternative approaches:

~~~java
LocalDate lastViaLength = base.withDayOfMonth(base.lengthOfMonth());
LocalDate lastViaMonth = YearMonth.from(base).atEndOfMonth();
~~~

Both are accurate when the input is a valid `LocalDate`. `YearMonth.atEndOfMonth()` is often clearest when the business concept is "monthly period closing date" without tying it to a specific input day.

Do not construct day `31` for every month: `LocalDate.of(2025,2,31)` throws `DateTimeException`. If the candidate day is unverified input, you can check with `YearMonth.isValidDay(day)`.

## 5. First Day of Next Month

`firstDayOfNextMonth()` handles year rollovers as well:

~~~java
LocalDate base = LocalDate.of(2024, 2, 15);
LocalDate nextStart =
        base.with(TemporalAdjusters.firstDayOfNextMonth());
// 2024-03-01.

LocalDate december = LocalDate.of(2024, 12, 20);
LocalDate january = december.with(
        TemporalAdjusters.firstDayOfNextMonth());
// 2025-01-01.
~~~

Equivalents:

~~~java
YearMonth month = YearMonth.from(base);
LocalDate nextStart2 = month.plusMonths(1).atDay(1);
LocalDate nextStart3 = base.withDayOfMonth(1).plusMonths(1);
~~~

**Distinction:** `date.plusMonths(1)` generally preserves the day number, whereas `firstDayOfNextMonth()` always yields day `1`. `LocalDate.of(2024,1,31).plusMonths(1)` gives `2024-02-29` because day 31 does not exist in February; `firstDayOfNextMonth()` from the same date gives `2024-02-01`.

## 6. `YearMonth` Helps Model Monthly Periods

`YearMonth` stores a year and month without a day, time, or zone. When a record represents a reporting period like `2024-02`, use `YearMonth` instead of a `LocalDate` with a dummy day:

~~~java
YearMonth period = YearMonth.of(2024, 2);
LocalDate first = period.atDay(1);
LocalDate last = period.atEndOfMonth();
int days = period.lengthOfMonth();
YearMonth next = period.plusMonths(1);
// 2024-02-01, 2024-02-29, 29, 2024-03.
~~~

| API | Role |
| --- | --- |
| `YearMonth.of(year,month)` | Create a monthly period |
| `YearMonth.from(localDate)` | Extract year/month from a date |
| `atDay(1)` | First day of the month |
| `atEndOfMonth()` | Last day of the month |
| `lengthOfMonth()` | Actual number of days in the month |
| `isLeapYear()` | Check ISO leap year |
| `isValidDay(day)` | Validate a day within the month |
| `plusMonths(n)` / `minusMonths(n)` | Shift period by whole months |
| `YearMonth.now(clock)` | Get monthly period from specified clock |

ISO/Gregorian leap-year rule: years divisible by 4 are normally leap years; century years not divisible by 400 are exceptions. Year 2000 is leap, 1900 is not, 2024 is leap, 2025 is not. The built-in API computes this accurately without writing a custom leap-year algorithm.

## 7. **Next** Day of Week: `next` vs. `nextOrSame`

Suppose the input is **Thursday 2024-02-15**. Both contracts are valid, yet different:

- `next(DayOfWeek.X)`: finds the first occurrence of weekday X **after the current date**, excluding today.
- `nextOrSame(DayOfWeek.X)`: if today is already weekday X, **keeps today**; otherwise, finds the next occurrence.

~~~java
LocalDate base = LocalDate.of(2024, 2, 15); // THURSDAY.

LocalDate nextMon = base.with(
        TemporalAdjusters.next(DayOfWeek.MONDAY));
// 2024-02-19.

LocalDate nextThu = base.with(
        TemporalAdjusters.next(DayOfWeek.THURSDAY));
// 2024-02-22.

LocalDate nextOrSameThu = base.with(
        TemporalAdjusters.nextOrSame(DayOfWeek.THURSDAY));
// 2024-02-15.
~~~

| Source Date | Adjuster | Result |
| --- | --- | --- |
| `2024-02-15` (THURSDAY) | `next(MONDAY)` | `2024-02-19` |
| `2024-02-15` | `next(FRIDAY)` | `2024-02-16` |
| `2024-02-15` | `next(THURSDAY)` | `2024-02-22` |
| `2024-02-15` | `nextOrSame(THURSDAY)` | `2024-02-15` |
| `2024-02-15` | `next(SUNDAY)` | `2024-02-18` |

When matching the target weekday, `next` jumps exactly **seven days**. Verify with Friday `2026-11-06`:

~~~java
LocalDate friday = LocalDate.of(2026, 11, 6);

LocalDate strictNext = friday.with(
        TemporalAdjusters.next(DayOfWeek.FRIDAY));
// 2026-11-13.

LocalDate inclusive = friday.with(
        TemporalAdjusters.nextOrSame(DayOfWeek.FRIDAY));
// 2026-11-06.
~~~

"Friday **next week**" and "**the nearest Friday, including today**" are not the same contract. Do not use `nextOrSame` merely for brevity; know whether today is valid for the business rule.

`DayOfWeek` uses ISO enum values `MONDAY` through `SUNDAY` (Monday = 1, Sunday = 7). Do not mix these with numeric constants from other calendar libraries; use `DayOfWeek.MONDAY` for self-documenting intent.

## 8. Finding Previous Weekdays: `previous` and `previousOrSame`

Two symmetric rules exist:

~~~java
LocalDate base = LocalDate.of(2024, 2, 15); // THURSDAY.

LocalDate previous = base.with(
        TemporalAdjusters.previous(DayOfWeek.THURSDAY));
// 2024-02-08.

LocalDate previousOrSame = base.with(
        TemporalAdjusters.previousOrSame(DayOfWeek.THURSDAY));
// 2024-02-15.
~~~

| API | When source date already matches target weekday |
| --- | --- |
| `next(DOW)` | Finds later date, +7 days |
| `nextOrSame(DOW)` | Keeps current date |
| `previous(DOW)` | Finds earlier date, -7 days |
| `previousOrSame(DOW)` | Keeps current date |

To find the **Monday starting the ISO week** containing a date, `date.with(previousOrSame(MONDAY))` is typically right. However, if a system defines weeks starting on Sunday or follows locale-based week rules, choose the policy via `WeekFields` instead of forcing every case to start on Monday.

## 9. First, Last, and N-th Weekday **Within the Month**

`TemporalAdjusters` provides month-scoped weekday rules:

~~~java
LocalDate date = LocalDate.of(2024, 2, 15);

LocalDate firstMonday = date.with(
        TemporalAdjusters.firstInMonth(DayOfWeek.MONDAY));
// 2024-02-05.

LocalDate lastFriday = date.with(
        TemporalAdjusters.lastInMonth(DayOfWeek.FRIDAY));
// 2024-02-23.

LocalDate secondFriday = date.with(
        TemporalAdjusters.dayOfWeekInMonth(2, DayOfWeek.FRIDAY));
// 2024-02-09.
~~~

| Rule | Result in February 2024 |
| --- | --- |
| `firstInMonth(MONDAY)` | `2024-02-05` |
| `lastInMonth(FRIDAY)` | `2024-02-23` |
| `dayOfWeekInMonth(2,FRIDAY)` | `2024-02-09` |
| `dayOfWeekInMonth(-1,FRIDAY)` | `2024-02-23` |
| `dayOfWeekInMonth(-2,FRIDAY)` | `2024-02-16` |

**The second occurrence of Friday** in a month differs from **the Friday in calendar week number 2**. Week numbering can depend on whether weeks start on Monday or Sunday, whereas `dayOfWeekInMonth(2,FRIDAY)` always counts `FRIDAY` occurrences from the start of the month.

### Ordinals Can Cross Month Boundaries

`TemporalAdjusters.dayOfWeekInMonth` handles ordinals **leniently**. It does not guarantee the result stays within the original month if a nonexistent occurrence is passed:

~~~java
LocalDate feb = LocalDate.of(2024, 2, 15);
LocalDate fifthFriday = feb.with(
        TemporalAdjusters.dayOfWeekInMonth(5, DayOfWeek.FRIDAY));
// 2024-03-01, no longer in February.
~~~

February 2024 only has Fridays on 02/02, 02/09, 02/16, and 02/23. The fifth occurrence falls on March 1. The API does not throw an exception to enforce "must remain in the month"; you must check:

~~~java
YearMonth period = YearMonth.from(feb);
boolean validOccurrence = YearMonth.from(fifthFriday).equals(period);
// false.
~~~

Ordinal `0` can also select the last occurrence of the previous month under lenient behavior; negative ordinals count backward from the end of the month. If the domain only allows occurrences 1–4/5 within the month, validate upfront and verify the result's `YearMonth`.

## 10. Chaining Adjusters in Clear Order

"The **first Monday of next month**" differs from "the **next Monday after today**":

~~~java
LocalDate base = LocalDate.of(2024, 2, 15);

LocalDate nextMonday = base.with(
        TemporalAdjusters.next(DayOfWeek.MONDAY));
// 2024-02-19.

LocalDate firstMondayNextMonth = base
        .with(TemporalAdjusters.firstDayOfNextMonth())
        .with(TemporalAdjusters.firstInMonth(DayOfWeek.MONDAY));
// 2024-03-04.
~~~

You can also start from `YearMonth`:

~~~java
YearMonth month = YearMonth.of(2024, 2).plusMonths(1);

LocalDate firstMonday = month.atDay(1).with(
        TemporalAdjusters.firstInMonth(DayOfWeek.MONDAY));
// 2024-03-04.

LocalDate lastFriday = month.atEndOfMonth().with(
        TemporalAdjusters.previousOrSame(DayOfWeek.FRIDAY));
// 2024-03-29.
~~~

Here `previousOrSame(FRIDAY)` is applied to the **last day of the month**, finding the last Friday of that same month. Chaining clearly named steps helps code reviewers avoid mixing up current and next periods.

### Repeating "End of Month" Schedules Across February

If a contract states "due on the last day of each month", derive each period from `YearMonth`:

~~~java
YearMonth anchor = YearMonth.of(2024, 1);

LocalDate jan = anchor.atEndOfMonth(); // 2024-01-31.
LocalDate feb = anchor.plusMonths(1).atEndOfMonth(); // 2024-02-29.
LocalDate mar = anchor.plusMonths(2).atEndOfMonth(); // 2024-03-31.
~~~

Do not compute the next period by taking the **previous due date** and repeatedly adding `plusMonths(1)`:

~~~java
LocalDate drift = LocalDate.of(2024, 1, 31)
        .plusMonths(1)
        .plusMonths(1);
// 2024-03-29, not the end of March.
~~~

January 31 is clamped to February 29 (leap February), and then day 29 carries forward to March 29. This is valid behavior for `plusMonths`, yet unsuitable for an **always-end-of-month** contract. Anchor the rule to the original year-month period.

## 11. `Clock`: "Today" in Which Region?

A `TemporalAdjuster` does not read the clock by itself. If the requirement is **next Monday starting from today**, first compute today in the user's or branch's zone:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock clock = Clock.systemUTC();

LocalDate today = LocalDate.now(clock.withZone(zone));
LocalDate nextMonday = today.with(
        TemporalAdjusters.next(DayOfWeek.MONDAY));
YearMonth currentMonth = YearMonth.from(today);
~~~

`Clock.systemUTC()` obtains instants from the system clock. `clock.withZone(zone)` gives a date/time view in the specific zone; `LocalDate.now(clock)` computes the calendar date using the clock's zone. Do not assume `LocalDate.now()` uses the user's time zone: the zero-argument overload depends on the JVM time zone.

### Testing with `Clock.fixed`

~~~java
Clock fixed = Clock.fixed(
        Instant.parse("2026-11-06T00:30:00Z"),
        ZoneOffset.UTC);

LocalDate inVietnam = LocalDate.now(
        fixed.withZone(ZoneId.of("Asia/Ho_Chi_Minh")));
// 2026-11-06.

LocalDate inNewYork = LocalDate.now(
        fixed.withZone(ZoneId.of("America/New_York")));
// 2026-11-05.
~~~

At the same `Instant`, two regions can be on **two different dates**. For reporting periods near a day/month boundary, if backend and frontend pick different zones, "this month" logic can fall out of sync. Passing `Clock` via constructor/dependency injection makes tests deterministic; use the system clock in production and `Clock.fixed(...)` in tests.

## 12. "Next Working Day" Differs from "Next Monday"

`next(MONDAY)` only finds the next **Monday**. It does not find the **next working day** from an arbitrary date. For instance, if today is Tuesday, the next working day under a Saturday/Sunday weekend schedule is Wednesday, whereas `next(MONDAY)` jumps to next week.

A simple function when **only weekends are off**:

~~~java
static LocalDate nextBusinessWeekday(LocalDate date) {
    LocalDate candidate = date.plusDays(1);
    while (candidate.getDayOfWeek() == DayOfWeek.SATURDAY
            || candidate.getDayOfWeek() == DayOfWeek.SUNDAY) {
        candidate = candidate.plusDays(1);
    }
    return candidate;
}
~~~

For Friday `2026-11-06`, the result is Monday `2026-11-09`. For Sunday `2026-11-08`, it is also `2026-11-09`.

To reuse this as a `TemporalAdjuster`, Java provides `TemporalAdjusters.ofDateAdjuster(...)`:

~~~java
TemporalAdjuster nextBusinessDay = TemporalAdjusters.ofDateAdjuster(
        day -> {
            LocalDate result = day.plusDays(1);
            while (result.getDayOfWeek() == DayOfWeek.SATURDAY
                    || result.getDayOfWeek() == DayOfWeek.SUNDAY) {
                result = result.plusDays(1);
            }
            return result;
        });

LocalDate next = LocalDate.of(2026, 11, 6).with(nextBusinessDay);
// 2026-11-09.
~~~

**This is not yet a full business calendar.** National holidays, observed holidays, banking calendars, cutoff times, or facility-specific work schedules are separate business data. When those requirements apply, supply holiday calendars via a managed service or dataset rather than treating every Monday–Friday as a working day.

## 13. Start of Month / Start of Day and Half-Open Range Queries

A `LocalDate` is a **calendar date**, not a real timestamp. For a table storing event `Instant` or timestamps, before filtering by a branch's monthly period you must select a `ZoneId`, and then convert **both boundaries** to `Instant`.

~~~java
YearMonth reportMonth = YearMonth.of(2024, 2);
LocalDate fromDate = reportMonth.atDay(1);
LocalDate toDateExclusive = reportMonth.plusMonths(1).atDay(1);
// fromDate = 2024-02-01.
// toDateExclusive = 2024-03-01.
~~~

The half-open date range `[fromDate, toDateExclusive)` covers all of February, including Feb 29, while excluding Mar 01. Unlike constructing `23:59:59` at month-end, a half-open range does not depend on the database's nano/micro/millisecond precision.

For events stored as instants:

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant from = fromDate.atStartOfDay(businessZone).toInstant();
Instant to = toDateExclusive.atStartOfDay(businessZone).toInstant();
~~~

Corresponding SQL filter:

~~~sql
SELECT event_id, occurred_at
FROM event_log
WHERE occurred_at >= :from_inclusive
  AND occurred_at < :to_exclusive
ORDER BY occurred_at, event_id;
~~~

Bind `from` and `to` to the timestamp type appropriate for the **actual driver/database**. If the column is SQL `DATE` carrying pure calendar-date semantics, use typed dates without forcing UTC conversion.

**Why not add days × 24 hours to derive the start of next month?** In a DST zone, a local day can contain 23 hours or 25 hours. For example, in New York:

~~~java
ZoneId ny = ZoneId.of("America/New_York");

ZonedDateTime start = LocalDate.of(2024, 3, 10)
        .atStartOfDay(ny);
ZonedDateTime end = LocalDate.of(2024, 3, 11)
        .atStartOfDay(ny);

long hours = Duration.between(
        start.toInstant(), end.toInstant()).toHours();
// 23 elapsed hours.
~~~

A monthly period in New York crossing a DST transition also has a total elapsed hour count different from `daysInMonth * 24`. Compute boundaries from two `LocalDate.atStartOfDay(zone)` calls to match the local calendar accurately.

**`atStartOfDay(zone)` does not always mean 00:00 on the clock.** For certain regions/historical dates with a transition right at midnight, the API selects the **earliest valid time** of that day. This is helpful for building local-date intervals without guessing offsets.

## 14. Using Adjusters on `LocalDateTime` and `ZonedDateTime`

Date adjustments do not necessarily discard existing time-of-day:

~~~java
LocalDateTime meeting = LocalDateTime.of(2024, 2, 15, 9, 30);

LocalDateTime atMonthStart = meeting.with(
        TemporalAdjusters.firstDayOfMonth());
// 2024-02-01T09:30.

LocalDateTime nextMonday = meeting.with(
        TemporalAdjusters.next(DayOfWeek.MONDAY));
// 2024-02-19T09:30.
~~~

`LocalDateTime` carries no offset and is not an `Instant`. These results are only **local clock dates/times**, not yet globally identified events. For real appointments, combine with a `ZoneId` and check DST times.

`ZonedDateTime.with(adjuster)` adjusts on the local timeline and then applies regional time zone rules. Never assume every local date/time has exactly one offset.

### DST Gap: Nonexistent Hour

New York on 2024-03-10 jumps from roughly 02:00 to 03:00. Hence **02:30 does not exist**:

~~~java
ZoneId ny = ZoneId.of("America/New_York");
LocalDateTime local = LocalDate.of(2024, 3, 10).atTime(2, 30);

List<ZoneOffset> choices = ny.getRules().getValidOffsets(local);
// [] — no valid offset.

ZonedDateTime adjusted = local.atZone(ny);
// 2024-03-10T03:30-04:00[America/New_York].
~~~

`atZone` has a default policy of **pushing the time forward** across a gap. In booking apps requiring the exact hour chosen by a customer, this may be undesirable: check `getValidOffsets`, reject nonexistent times, or ask for explicit confirmation.

During a fall **overlap**, a local time can have **two valid offsets**; you need a policy for choosing the earlier or later occurrence if a unique instant is required. Never use `LocalDateTime` alone as a unique event key when the region has DST overlaps.

When the task only concerns **days of the week**, compute the `LocalDate` first and combine it with `LocalTime`/`ZoneId` per business policy; this is easier to test than adjusting zone-unaware instants.

## 15. Start of Week: ISO vs. Locale

`DayOfWeek.MONDAY`, `TUESDAY`, etc. are ISO weekdays. However, the phrase "start of the week" is a **display and business rule**, not uniform across all locales.

For an ISO week starting on Monday:

~~~java
LocalDate date = LocalDate.of(2024, 2, 15);
LocalDate isoWeekStart = date.with(
        TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY));
// 2024-02-12.
~~~

`WeekFields.ISO` defines weeks starting on `MONDAY` and the minimum number of days in the first week. For localized products, `WeekFields.of(locale)` provides `getFirstDayOfWeek()`; do not use the server's default locale when a user contract specifies a particular locale.

Do not confuse:

- **`dayOfWeekInMonth(2,FRIDAY)`:** the **2nd occurrence** of Friday counted from the start of the month.
- **Week of month** via `WeekFields`: a week number determined by start-of-week and minimum-days rules. The 2nd Friday occurrence does not necessarily belong to week number 2 in every locale.

If the problem specifies an ISO week calendar, use ISO rules intentionally. If it specifies a Sunday-start week, state it explicitly and change `previousOrSame` to the matching weekday.

## 16. Concise API Selection by Task

| Primary Intent | Recommended API | Notes |
| --- | --- | --- |
| Start of month from a date | `date.with(firstDayOfMonth())` or `withDayOfMonth(1)` | Stays in current month |
| End of month from a date | `date.with(lastDayOfMonth())` | Handles leap years automatically |
| Start and end of `YearMonth` period | `atDay(1)` / `atEndOfMonth()` | Avoids dummy days |
| Start of next month | `firstDayOfNextMonth()` | Do not use `date.plusMonths(1)` |
| Weekday strictly after today | `next(DOW)` | Must be after, excludes today |
| Weekday today or after | `nextOrSame(DOW)` | Can return today |
| Weekday strictly before today | `previous(DOW)` | Excludes today |
| Weekday before or today | `previousOrSame(DOW)` | Can return today |
| First Monday of month | `firstInMonth(MONDAY)` | Occurrence within the month |
| Last Friday of month | `lastInMonth(FRIDAY)` | Different from next Friday |
| N-th occurrence of Friday | `dayOfWeekInMonth(n,FRIDAY)` | Check if it crossed out of the month |
| Next working day | Holiday calendar + custom adjuster | `next(MONDAY)` is insufficient |
| Today at a branch office | `LocalDate.now(clock.withZone(zone))` | Do not use server time zone |
| Filter events for a full month | Two `LocalDate`s: period start and next period start | Half-open interval, converted to `Instant` via `ZoneId` |

## 17. Complete, Compiled, and Tested Java Program

Create file **`MonthWeekAdjustersDemo.java`**. The program uses only APIs available since Java 8, compiles on JDK 17+, and needs no external libraries. All dates and clocks are fixed, independent of the machine's time zone or current date. The code demonstrates start/end of month, leap years, `next`/`previous` variants, weekdays in month, `Clock.fixed`, next working weekday, and DST boundaries; the end includes **9 invariant checks**.

~~~java
import java.time.*;
import java.time.temporal.*;
import java.util.*;

public class MonthWeekAdjustersDemo {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static LocalDate nextBusinessWeekday(LocalDate date) {
        LocalDate candidate = date.plusDays(1);
        while (candidate.getDayOfWeek() == DayOfWeek.SATURDAY ||
               candidate.getDayOfWeek() == DayOfWeek.SUNDAY) {
            candidate = candidate.plusDays(1);
        }
        return candidate;
    }

    public static void main(String[] args) {
        LocalDate source = LocalDate.of(2024, 2, 15);
        YearMonth month = YearMonth.from(source);
        LocalDate first = source.with(TemporalAdjusters.firstDayOfMonth());
        LocalDate last = source.with(TemporalAdjusters.lastDayOfMonth());
        LocalDate firstNext = source.with(
                TemporalAdjusters.firstDayOfNextMonth());
        System.out.println("source: " + source + " (" + source.getDayOfWeek() + ")");
        System.out.println("month start: " + first);
        System.out.println("month end: " + last);
        System.out.println("next month start: " + firstNext);
        System.out.println("YearMonth first: " + month.atDay(1));
        System.out.println("YearMonth last: " + month.atEndOfMonth());
        System.out.println("days in February 2024: " + month.lengthOfMonth());
        System.out.println("days in February 2025: " +
                YearMonth.of(2025, 2).lengthOfMonth());
        System.out.println("next Monday: " +
                source.with(TemporalAdjusters.next(DayOfWeek.MONDAY)));
        System.out.println("next Thursday: " +
                source.with(TemporalAdjusters.next(DayOfWeek.THURSDAY)));
        System.out.println("next-or-same Thursday: " +
                source.with(TemporalAdjusters.nextOrSame(DayOfWeek.THURSDAY)));
        System.out.println("previous Thursday: " +
                source.with(TemporalAdjusters.previous(DayOfWeek.THURSDAY)));
        System.out.println("previous-or-same Thursday: " +
                source.with(TemporalAdjusters.previousOrSame(DayOfWeek.THURSDAY)));
        System.out.println("first Monday in month: " +
                source.with(TemporalAdjusters.firstInMonth(DayOfWeek.MONDAY)));
        System.out.println("last Friday in month: " +
                source.with(TemporalAdjusters.lastInMonth(DayOfWeek.FRIDAY)));
        System.out.println("second Friday in month: " +
                source.with(TemporalAdjusters.dayOfWeekInMonth(2, DayOfWeek.FRIDAY)));
        System.out.println("month contains source: " +
                (!source.isBefore(first) && source.isBefore(firstNext)));

        LocalDateTime meeting = source.atTime(9, 30);
        System.out.println("meeting month start: " +
                meeting.with(TemporalAdjusters.firstDayOfMonth()));
        System.out.println("meeting next Monday: " +
                meeting.with(TemporalAdjusters.next(DayOfWeek.MONDAY)));

        LocalDate friday = LocalDate.of(2026, 11, 6);
        System.out.println("Friday strict next: " +
                friday.with(TemporalAdjusters.next(DayOfWeek.FRIDAY)));
        System.out.println("Friday next-or-same: " +
                friday.with(TemporalAdjusters.nextOrSame(DayOfWeek.FRIDAY)));
        System.out.println("next weekday after Friday: " +
                nextBusinessWeekday(friday));
        System.out.println("next weekday after Sunday: " +
                nextBusinessWeekday(friday.plusDays(2)));

        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-06T00:30:00Z"), ZoneOffset.UTC);
        ZoneId vn = ZoneId.of("Asia/Ho_Chi_Minh");
        ZoneId ny = ZoneId.of("America/New_York");
        System.out.println("fixed date in Vietnam: " +
                LocalDate.now(fixed.withZone(vn)));
        System.out.println("fixed date in New York: " +
                LocalDate.now(fixed.withZone(ny)));

        LocalDate dst = LocalDate.of(2024, 3, 10);
        ZonedDateTime dstStart = dst.atStartOfDay(ny);
        ZonedDateTime dstEnd = dst.plusDays(1).atStartOfDay(ny);
        System.out.println("NY DST day start: " + dstStart);
        System.out.println("NY DST next day start: " + dstEnd);
        System.out.println("NY DST day elapsed hours: " +
                Duration.between(dstStart.toInstant(), dstEnd.toInstant()).toHours());
        LocalDateTime invalidMeeting = dst.atTime(2, 30);
        System.out.println("NY invalid local offsets: " +
                ny.getRules().getValidOffsets(invalidMeeting));
        System.out.println("NY default meeting resolution: " +
                invalidMeeting.atZone(ny));

        check(first.equals(month.atDay(1)), "month start mismatch");
        check(last.equals(month.atEndOfMonth()), "month end mismatch");
        check(last.plusDays(1).equals(firstNext), "exclusive bound mismatch");
        check(source.with(TemporalAdjusters.next(DayOfWeek.THURSDAY))
                .equals(source.plusWeeks(1)), "strict next mismatch");
        check(source.with(TemporalAdjusters.nextOrSame(DayOfWeek.THURSDAY))
                .equals(source), "inclusive next mismatch");
        check(nextBusinessWeekday(friday).equals(LocalDate.of(2026, 11, 9)),
                "weekday policy");
        check(!source.isBefore(first) && source.isBefore(firstNext), "range");
        check(Duration.between(dstStart.toInstant(), dstEnd.toInstant())
                .equals(Duration.ofHours(23)), "DST month-day check");
        check(ny.getRules().getValidOffsets(invalidMeeting).isEmpty(),
                "DST gap must be empty");
        System.out.println("all checks passed");
    }
}
~~~

Compile/run:

~~~bash
javac --release 17 -encoding UTF-8 MonthWeekAdjustersDemo.java
java MonthWeekAdjustersDemo
~~~

**Verified exact stdout:**

~~~text
source: 2024-02-15 (THURSDAY)
month start: 2024-02-01
month end: 2024-02-29
next month start: 2024-03-01
YearMonth first: 2024-02-01
YearMonth last: 2024-02-29
days in February 2024: 29
days in February 2025: 28
next Monday: 2024-02-19
next Thursday: 2024-02-22
next-or-same Thursday: 2024-02-15
previous Thursday: 2024-02-08
previous-or-same Thursday: 2024-02-15
first Monday in month: 2024-02-05
last Friday in month: 2024-02-23
second Friday in month: 2024-02-09
month contains source: true
meeting month start: 2024-02-01T09:30
meeting next Monday: 2024-02-19T09:30
Friday strict next: 2026-11-13
Friday next-or-same: 2026-11-06
next weekday after Friday: 2026-11-09
next weekday after Sunday: 2026-11-09
fixed date in Vietnam: 2026-11-06
fixed date in New York: 2026-11-05
NY DST day start: 2024-03-10T00:00-05:00[America/New_York]
NY DST next day start: 2024-03-11T00:00-04:00[America/New_York]
NY DST day elapsed hours: 23
NY invalid local offsets: []
NY default meeting resolution: 2024-03-10T03:30-04:00[America/New_York]
all checks passed
~~~

Explanation of key points in the output:

1. `firstDayOfMonth()` and `YearMonth.atDay(1)` both return Feb 1; `lastDayOfMonth()` and `YearMonth.atEndOfMonth()` both return Feb 29 because 2024 is a leap year.
2. `next(THURSDAY)` returns Feb 22, while `nextOrSame(THURSDAY)` returns Feb 15 because today is allowed.
3. `lastInMonth(FRIDAY)` returns Feb 23 and `dayOfWeekInMonth(2, FRIDAY)` returns Feb 09—they are **two different requirements**.
4. `LocalDateTime.with(adjuster)` adjusts the date while keeping `09:30` because there is no zone at that step.
5. Friday 2026-11-06: `next(FRIDAY)` is Nov 13, whereas the "next working day" under weekend rules is Nov 09.
6. The same `Clock.fixed` can produce different dates in Vietnam and New York, illustrating why you must not depend on the server's time zone.
7. 2024-03-10 in New York has **23 elapsed hours** between the two start-of-day boundaries.
8. Local time `02:30` inside the DST gap has an empty list of valid offsets; the default resolver shifts it to `03:30`.
9. The line `all checks passed` is printed only after all **9 assertions** succeed.

## 18. Common Mistakes When Finding Month Boundaries and Weekdays

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming every month has 30 or 31 days | Wrong for February and 30-day months | `YearMonth.lengthOfMonth()` / `atEndOfMonth()` |
| Assuming February always ends on day 28 | Wrong in leap years | `lastDayOfMonth()` |
| Constructing Feb 31 to "get month-end" | `DateTimeException` | `YearMonth.atEndOfMonth()` |
| Using `date.plusMonths(1)` to find day 1 of next month | Usually keeps mid-month day | `firstDayOfNextMonth()` |
| Using `next(MONDAY)` when accepting Monday today | Jumps to next week | `nextOrSame(MONDAY)` |
| Using `nextOrSame` when strictly after today is required | Can return today itself | `next` |
| Calling `previous(MONDAY)` for start of week when date is Monday | Unintentionally steps back 7 days | `previousOrSame(MONDAY)` if week starts Monday |
| Confusing `next(FRIDAY)` and `lastInMonth(FRIDAY)` | Finds nearest Friday, not month-end | `lastInMonth` |
| Assuming `dayOfWeekInMonth(5,FRIDAY)` stays inside the month | May fall into next month | Verify `YearMonth.from(result)` |
| Confusing "2nd Friday" with "Friday in calendar week 2" | Wrong depending on locale/week definition | Distinguish occurrence vs. `WeekFields` |
| Calling `date.with(adjuster)` and ignoring return value | Original object does not change | Save the returned value |
| Using `LocalDate.now()` for all users' calendars | Depends on JVM default time zone | `LocalDate.now(clock.withZone(userZone))` |
| Passing `Instant` directly to a date adjuster | `Instant` lacks calendar fields | Determine zone first, then create `LocalDate` |
| Using end of month at `23:59:59` to filter logs | Can drop end-of-day events or lose precision | Half-open interval `[start,nextStart)` |
| Adding `daysInMonth*24` hours to derive next month start | Wrong across DST | Compute both month starts via `ZoneId` |
| Confusing `LocalDateTime` with a global instant | Missing offset/zone | Resolve with specific zone and DST policy |
| Applying an adjuster to DST schedules and ignoring gaps | A local time may shift to another hour | `getValidOffsets` and validation |
| Treating next Monday as next working day | Skips intervening working days | Dedicated business calendar |
| Skipping only Saturday/Sunday in financial calendars | Misses holidays/observed holidays | Authoritative holiday calendar source |
| Repeatedly calling `plusMonths(1)` from previous clamped month-end | Can drift day 31 → 29 | `YearMonth.plusMonths(n).atEndOfMonth()` |
| Using display strings `dd/MM/yyyy` to compare dates | Breaks by locale/format | Parse ISO `LocalDate`, compare with typed APIs |
| Tests depending on real date of CI machine | Flaky at day/month boundaries | `Clock.fixed` and explicit zone |

## 19. Exercises with Solutions

### Exercise 1 — February in Common and Leap Years

From `2024-02-15` and `2025-02-15`, find both month-end dates.

**Answer:**

~~~java
LocalDate end2024 = LocalDate.of(2024, 2, 15)
        .with(TemporalAdjusters.lastDayOfMonth());
LocalDate end2025 = LocalDate.of(2025, 2, 15)
        .with(TemporalAdjusters.lastDayOfMonth());
// 2024-02-29; 2025-02-28.
~~~

### Exercise 2 — First Day of Next Month vs. Adding One Month

From `2024-12-20`, what does `firstDayOfNextMonth()` return?

**Answer:** `2025-01-01`. Meanwhile, `plusMonths(1)` returns `2025-01-20`, which is not the start of the period.

### Exercise 3 — "Next Thursday" When Today Is Thursday

Source date is `2024-02-15`. How do `next(THURSDAY)` and `nextOrSame(THURSDAY)` differ?

**Answer:** `2024-02-22` vs. `2024-02-15`. One excludes today; the other includes today.

### Exercise 4 — First Monday of March

From `2024-02-15`, find the first Monday **of the next month**.

**Answer:**

~~~java
LocalDate answer = LocalDate.of(2024, 2, 15)
        .with(TemporalAdjusters.firstDayOfNextMonth())
        .with(TemporalAdjusters.firstInMonth(DayOfWeek.MONDAY));
// 2024-03-04.
~~~

Do not use `next(MONDAY)` alone because it returns Feb 19, still in February.

### Exercise 5 — Last Friday of the Month

From any date in February 2024, find the last Friday.

**Answer:** `with(TemporalAdjusters.lastInMonth(FRIDAY))` → `2024-02-23`. Alternatively, take `YearMonth.of(2024,2).atEndOfMonth()` and then `previousOrSame(FRIDAY)`.

### Exercise 6 — Nonexistent Fifth Friday in February

What does `dayOfWeekInMonth(5,FRIDAY)` give on February 2024?

**Answer:** `2024-03-01`, because February only has four Fridays. The result can spill into the next month due to lenient handling. Check `YearMonth.from(result)` before saving the period's schedule.

### Exercise 7 — Working Day After Friday

Friday `2026-11-06`, simple Saturday/Sunday weekend schedule. What is the next working day?

**Answer:** Monday `2026-11-09`. For banking or holiday-aware schedules, check the holiday calendar; `next(MONDAY)` does not replace next-business-day logic for all source dates.

### Exercise 8 — Two Different Dates from One Clock

With `Clock.fixed(2026-11-06T00:30Z)`, why is it Nov 06 in Vietnam yet Nov 05 in New York?

**Answer:** The two zones have different offsets at the same instant; `LocalDate.now(clock.withZone(zone))` computes the calendar date in each respective zone. Use the business zone when determining "this month" to avoid boundary errors.

### Exercise 9 — Filtering All of February Without Missing Day 29

Event data is stored as `Instant`. Need to filter February 2024 in Vietnam time. How do you construct the boundaries?

**Answer:** Use `YearMonth.of(2024,2).atDay(1)` and `YearMonth.of(2024,2).plusMonths(1).atDay(1)`, then convert both via `atStartOfDay(ZoneId.of("Asia/Ho_Chi_Minh")).toInstant()`. Query `>= from AND < to`.

### Exercise 10 — End-of-Month Schedule Without Date Drift

From January 2024, need the last day of January, February, and March. Should you take the previous month's result and add a month?

**Answer:** Use `YearMonth.of(2024,1).plusMonths(n).atEndOfMonth()` to get Jan 31, Feb 29, and Mar 31 respectively. Adding directly from Jan 31 to Feb 29 and then to Mar 29 would no longer be the last day of March.

### Exercise 11 — DST and Appointment Booking

A user chooses `2024-03-10` at `02:30` in New York. Can you lock in an instant without asking further?

**Answer:** This time falls in a DST gap, so `getValidOffsets(local)` is empty. `atZone` defaults to adjusting to `03:30`; if the business requires the exact chosen time, reject it or apply a published policy.

## 20. Pre-Production Checklist

- [ ] Distinguished `LocalDate`, `YearMonth`, and `Instant` by semantics?
- [ ] Start of month uses `firstDayOfMonth` or `atDay(1)`?
- [ ] End of month uses `lastDayOfMonth` or `atEndOfMonth`, never hardcoding 28/30/31?
- [ ] Tested leap years, February, and December-to-January transitions?
- [ ] Used `firstDayOfNextMonth` instead of `date.plusMonths(1)` when wanting the start of the next period?
- [ ] Checked whether `next` or `nextOrSame` fits the requirement for including today?
- [ ] Verified `previous` and `previousOrSame` when the input date matches the target weekday?
- [ ] When finding the last Friday of the month, used `lastInMonth` instead of `next`?
- [ ] When requesting the n-th occurrence, verified the result remains inside the month?
- [ ] Distinguished the n-th occurrence from week number n under `WeekFields`?
- [ ] Assigned the return value of `with(adjuster)` because date types are immutable?
- [ ] Computed "today" and "this month" using `Clock` with the user/branch zone?
- [ ] Tests use `Clock.fixed` and fixed source dates, independent of the runner machine?
- [ ] Monthly queries use `[startInclusive,endExclusive)`?
- [ ] When filtering `Instant` timestamps, converted both boundaries through the same `ZoneId`?
- [ ] If schedules use local time, handled DST gap/overlap when creating instants?
- [ ] Working-day logic incorporates real holidays/vacations when required by the app?
- [ ] End-of-month recurrences are anchored to `YearMonth` instead of repeated month additions on clamped dates?
- [ ] Avoided turning calendar dates into UTC midnight without a zone?
- [ ] API/DB data is parsed/formatted with clearly typed date-time representations?

**Remember:** `firstDayOfMonth()` and `lastDayOfMonth()` find **calendar date** boundaries, `YearMonth` models a **monthly period**, `next(DOW)` finds the matching weekday **after the current date**, and `nextOrSame(DOW)` can return today itself. Combining `Clock`, `ZoneId`, and half-open month boundaries keeps calculations free from server time zone dependencies and DST errors.

### Actively Maintained Official Oracle Documentation

- [`TemporalAdjusters` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalAdjusters.html): `firstDayOfMonth`, `lastDayOfMonth`, `firstDayOfNextMonth`, `next`, `nextOrSame`, `firstInMonth`, `lastInMonth`, and `dayOfWeekInMonth`.
- [`TemporalAdjuster` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalAdjuster.html): date-adjustment strategy, `adjustInto`.
- [`LocalDate` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html): `with`, `lengthOfMonth`, `atStartOfDay(ZoneId)`.
- [`YearMonth` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/YearMonth.html): `atDay`, `atEndOfMonth`, `lengthOfMonth`, and `plusMonths`.
- [`DayOfWeek` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/DayOfWeek.html): ISO weekdays and enum values.
- [`Clock` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html): `fixed`, `withZone`, clock dependency injection.
- [`ZonedDateTime` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html): local timeline, DST gap/overlap.
- [`WeekFields` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/WeekFields.html): week rules by ISO or locale.
