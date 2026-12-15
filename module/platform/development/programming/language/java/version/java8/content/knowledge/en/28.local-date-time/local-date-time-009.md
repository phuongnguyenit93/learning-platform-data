# Leap Years, End of Month, and Calendar Arithmetic (Java 8+)

> **Topic:** Local Date and Time. This article shows how to handle leap dates, find the last day of a month, and perform **calendar-based** arithmetic using `LocalDate`, `Year`, `YearMonth`, `Period`, and `TemporalAdjusters` in `java.time`. These are Java 8 APIs that remain appropriate on modern JDKs. The main examples are Java 8 compatible and can be compiled with `javac --release 8` on JDK 17+.

## 1. Objectives

You will learn how to check leap years using the 4–100–400 rule; construct and validate dates; use `YearMonth.atEndOfMonth` and `TemporalAdjusters.lastDayOfMonth`; distinguish `plusDays`, `plusMonths`, `plusYears`, and `Period`; design recurring schedules without **day drift** across February; and distinguish one **calendar day** from exactly **24 hours** when time zones and DST are involved.

## 2. Which Data Type Makes Sense?

| Type | Meaning | When to use |
| --- | --- | --- |
| `LocalDate` | ISO year–month–day, no time/zone | Birthdays, closing dates, date-based deadlines |
| `Year` | Just a year | Leap-year checks |
| `YearMonth` | Year and month, no day chosen | Reporting periods, billing periods |
| `Period` | Amount of **calendar** years/months/days | One month later, one year later |
| `Duration` | Amount of seconds/nanoseconds | Exactly 24 hours later |
| `ZonedDateTime` | Date and time in a region `ZoneId` | Appointments with local time and DST |

`LocalDate` does not represent a UTC instant. When you need to log a timeline timestamp, use `Instant`; when you need an appointment at a specific location, attach `ZoneId` and handle that region's clock rules. These `java.time` types are immutable: every `plus...`/`with...` returns a **new copy** without mutating the original date.

```java
LocalDate original = LocalDate.of(2024, 1, 31);
LocalDate next = original.plusMonths(1);
// original is still 2024-01-31; next is 2024-02-29.
```

## 3. ISO/Gregorian Leap Years

Rules:

1. Divisible by **4** may be a leap year.
2. Yet divisible by **100** is not a leap year.
3. Exception: divisible by **400** is still a leap year.

Expressed mathematically:

```java
boolean leap = year % 4 == 0
        && (year % 100 != 0 || year % 400 == 0);
```

The snippet above merely illustrates the rule with an assumed `year` variable. In real programs, prefer the API:

```java
boolean leap2024 = Year.isLeap(2024); // true.
boolean leap2000 = Year.of(2000).isLeap(); // true.
boolean leapOfDate = LocalDate.of(2024, 2, 1).isLeapYear(); // true.
```

| Year | Result | Reason |
| ---: | --- | --- |
| 1900 | Common | Divisible by 100 but not 400 |
| 2000 | Leap | Divisible by 400 |
| 2024 | Leap | Divisible by 4, not 100 |
| 2025 | Common | Not divisible by 4 |
| 2100 | Common | Century exception |
| 2400 | Leap | Divisible by 400 |

`java.time` uses the **proleptic ISO/Gregorian calendar** (applying Gregorian rules across all supported years). If studying local historical calendars before Gregorian adoption, use an appropriate calendar model; do not assume all historical records followed the same rules.

### 3.1. Getting Month and Year Lengths

```java
int febLeap = YearMonth.of(2024, 2).lengthOfMonth(); // 29.
int febNormal = YearMonth.of(2025, 2).lengthOfMonth(); // 28.

int days2024 = LocalDate.of(2024, 1, 1).lengthOfYear(); // 366.
int days2025 = LocalDate.of(2025, 1, 1).lengthOfYear(); // 365.
```

Months 1, 3, 5, 7, 8, 10, 12 have 31 days; months 4, 6, 9, 11 have 30 days; February varies by leap year. `YearMonth.lengthOfMonth` avoids hard-coding a month-length table without leap-year handling.

### 3.2. `LocalDate.of` Validates Dates

```java
LocalDate valid = LocalDate.of(2024, 2, 29);

// LocalDate.of(2025, 2, 29) -> DateTimeException.
// LocalDate.of(2024, 4, 31) -> DateTimeException.
```

When **constructing** an invalid date with `of`, Java does not auto-adjust. End-of-month clamping only appears in **certain calendar adjustment/addition methods** like `plusMonths` and `plusYears`. Do not confuse the two mechanisms.

## 4. Finding the Last Day of the Month

### `YearMonth.atEndOfMonth()`

```java
LocalDate end2024 = YearMonth.of(2024, 2).atEndOfMonth();
// 2024-02-29.

LocalDate end2025 = YearMonth.of(2025, 2).atEndOfMonth();
// 2025-02-28.

LocalDate endApril = YearMonth.of(2024, 4).atEndOfMonth();
// 2024-04-30.
```

This is the clearest option when an application starts with a **monthly period**.

### `TemporalAdjusters.lastDayOfMonth()`

```java
LocalDate day = LocalDate.of(2024, 4, 15);

LocalDate last = day.with(TemporalAdjusters.lastDayOfMonth());
// 2024-04-30.

LocalDate alsoLast = day.withDayOfMonth(day.lengthOfMonth());
// 2024-04-30.
```

Both `YearMonth.atEndOfMonth` and `TemporalAdjusters.lastDayOfMonth` handle leap years. Never equate the last calendar day of the month with the last business day: Saturdays, Sundays, and holidays belong to **different business policies**.

### Distinguishing a Specific Day from End of Month

```java
YearMonth april = YearMonth.of(2024, 4);
LocalDate last = april.atEndOfMonth(); // 2024-04-30.

// april.atDay(31) will throw DateTimeException.
```

`atDay(31)` means "the 31st day specifically or error", not "try to get the end of the month". When the requirement is the last day of the month, use `atEndOfMonth`.

## 5. Adding Days, Weeks, Months, and Years on the Calendar

### 5.1. `plusDays` and `plusWeeks`

```java
LocalDate leapDay = LocalDate.of(2024, 2, 29);

LocalDate tomorrow = leapDay.plusDays(1);
// 2024-03-01.

LocalDate aWeekLater = leapDay.plusWeeks(1);
// 2024-03-07.

LocalDate yesterday = leapDay.minusDays(1);
// 2024-02-28.
```

For `LocalDate`, `plusWeeks(1)` is equivalent to adding 7 calendar days; month and year boundaries are handled automatically. Do not jump to assuming one calendar day always equals 86,400 seconds, because `LocalDate` holds neither timezone nor time. When a zone and DST are involved, one calendar day can have 23 or 25 elapsed hours.

### 5.2. `plusMonths` Adjusts When the Target Day Does Not Exist

`LocalDate.plusMonths(n)` performs:

1. Adds `n` to the month.
2. Tries to keep the same day of month.
3. If that day does not exist in the target month, chooses the **last valid day of the target month**.

```java
LocalDate jan31 = LocalDate.of(2024, 1, 31);

LocalDate feb = jan31.plusMonths(1); // 2024-02-29.
LocalDate mar = jan31.plusMonths(2); // 2024-03-31.
LocalDate apr = jan31.plusMonths(3); // 2024-04-30.
```

| Original date | Operation | Result |
| --- | --- | --- |
| 2023-01-31 | `plusMonths(1)` | 2023-02-28 |
| 2024-01-31 | `plusMonths(1)` | 2024-02-29 |
| 2024-01-31 | `plusMonths(2)` | 2024-03-31 |
| 2024-01-31 | `plusMonths(3)` | 2024-04-30 |
| 2024-03-31 | `plusMonths(1)` | 2024-04-30 |

**Major pitfall: adding 2 months directly differs from adding 1 month twice.**

```java
LocalDate jan31 = LocalDate.of(2024, 1, 31);

LocalDate direct = jan31.plusMonths(2);
// 2024-03-31.

LocalDate repeated = jan31.plusMonths(1).plusMonths(1);
// 2024-03-29.
```

When passing through February, day 31 gets **clamped down to 29**. The next step sees only 29 as its base day and does not remember 31. Meanwhile, adding 2 months directly from Jan 31 to March still lands on day 31.

This also means adding and then subtracting months **is not necessarily reversible**:

```java
LocalDate start = LocalDate.of(2024, 1, 31);

LocalDate after = start.plusMonths(1).minusMonths(1);
// 2024-01-29, not 2024-01-31.
```

If an undo feature is needed, save the original date or anchor rule; do not rely on `minusMonths` as a guaranteed inverse.

### 5.3. `plusYears` and February 29

```java
LocalDate leap = LocalDate.of(2024, 2, 29);

LocalDate nextYear = leap.plusYears(1); // 2025-02-28.
LocalDate afterFour = leap.plusYears(4); // 2028-02-29.
LocalDate nextDay = leap.plusDays(1); // 2024-03-01.
```

`plusYears` also preserves month/day if valid, or clamps to end of month. However, a Feb 29 anniversary in a common year may be governed by **Feb 28 or Mar 1** depending on business/legal policy. The API cannot decide that policy on the application's behalf.

The anchor day can also be lost when adding years step by step:

```java
LocalDate start = LocalDate.of(2024, 2, 29);

LocalDate direct = start.plusYears(4); // 2028-02-29.
LocalDate chained = start.plusYears(1).plusYears(3);
// 2028-02-28.
```

Once reduced from 29 to 28 in a common year, day 29 is not automatically restored upon reaching a leap year. For anniversaries, always keep the **original anchor date** or an explicit policy.

## 6. `Period` Differs from `Duration`

`Period` describes an amount of **calendar years, months, and days**:

```java
Period oneMonth = Period.ofMonths(1);
Period oneYear = Period.ofYears(1);
Period quarter = Period.ofMonths(3);

LocalDate start = LocalDate.of(2024, 1, 31);
LocalDate a = start.plusMonths(1);
LocalDate b = start.plus(Period.ofMonths(1));
// Both a and b are 2024-02-29.
```

One `Period` month has no fixed number of days. `Duration.ofDays(30)` is 30 × 24 real hours, whereas "one calendar month" can correspond to 28, 29, 30, or 31 days depending on the starting date and clamp rule.

`Period.between(a,b)` returns **calendar components** (years/months/days), not directly a total day count. To count days between two `LocalDate`s, use `ChronoUnit.DAYS.between(a,b)`:

```java
LocalDate a = LocalDate.of(2024, 2, 1);
LocalDate b = LocalDate.of(2024, 3, 1);

Period period = Period.between(a, b);
// P1M: one month.

long days = ChronoUnit.DAYS.between(a, b);
// 29 days.
```

Do not equate adding `Period.ofMonths(1)` with adding 30 days. If a contract specifies "1 calendar month", explicitly state how due dates are computed in shorter months.

## 7. Generating Recurring Schedules WITHOUT Day Drift

### Policy A — Always the Last Day of the Month

For closing cycles on "the last day of every month", take each period's `YearMonth` and call `atEndOfMonth`:

```java
YearMonth start = YearMonth.of(2024, 1);

List<LocalDate> schedule = IntStream.range(0, 4)
        .mapToObj(i -> start.plusMonths(i).atEndOfMonth())
        .collect(Collectors.toList());
// [2024-01-31, 2024-02-29, 2024-03-31, 2024-04-30].
```

Do not loop `current = current.plusMonths(1)` from Jan 31 assuming every period stays at the end of the month: after February, the day will drift.

### Policy B — Day 30, or Last Day If Shorter

```java
static LocalDate dayOfMonthOrLast(YearMonth month, int requestedDay) {
    if (requestedDay < 1 || requestedDay > 31) {
        throw new IllegalArgumentException("day must be 1..31");
    }
    return month.atDay(Math.min(requestedDay, month.lengthOfMonth()));
}
```

This is a method snippet inside a class, used in the complete program below.

```java
YearMonth jan = YearMonth.of(2024, 1);

List<LocalDate> dates = IntStream.range(0, 4)
        .mapToObj(i -> dayOfMonthOrLast(jan.plusMonths(i), 30))
        .collect(Collectors.toList());
// [2024-01-30, 2024-02-29, 2024-03-30, 2024-04-30].
```

Day 30 is the **separately stored anchor day**. After February temporarily uses 29, March returns to 30 rather than adopting 29 as the new anchor.

### Policy C — Annual Feb 29

You must specify the policy when the target year is not a leap year: use Feb 28 or Mar 1. `plusYears(1)` defaults to Feb 28; do not treat that as universal for every rule. Generate each occurrence from the target year and the **original anchor day/rule**, rather than advancing from the previous year's adjusted date.

### Policy D — Last Business Day of the Month

`atEndOfMonth` knows nothing about public holidays or work schedules. If you only need to avoid weekends, you can step backward from month-end:

```java
LocalDate d = YearMonth.of(2024, 8).atEndOfMonth();

while (d.getDayOfWeek() == DayOfWeek.SATURDAY
        || d.getDayOfWeek() == DayOfWeek.SUNDAY) {
    d = d.minusDays(1);
}
```

This only handles weekends, **not** national/regional holidays. Products need explicit policies on business days, shifting forward vs. backward, and holiday calendar data.

**Recommended storage design:** initial period, anchor rule type (e.g., `END_OF_MONTH` or `DAY_N_OR_LAST`), value of N if applicable, period count, and holiday policy. Never store only a clamped date and use it as the source of truth for all future periods.

## 8. A Calendar Day May Not Be 24 Real Hours

For timezone-free `LocalDate`, `plusDays(1)` simply means "the next day". When a time and a DST-observing region zone are attached, `ZonedDateTime.plusDays(1)` preserves **local date and wall-clock time**, whereas `plus(Duration.ofHours(24))` adds **24 real elapsed hours**.

Example in Paris around the spring DST transition:

```java
ZoneId paris = ZoneId.of("Europe/Paris");

ZonedDateTime start = ZonedDateTime.of(
        2024, 3, 30, 12, 0, 0, 0, paris);

ZonedDateTime calendarDay = start.plusDays(1);
// 2024-03-31T12:00+02:00[Europe/Paris].

ZonedDateTime elapsed24h = start.plus(Duration.ofHours(24));
// 2024-03-31T13:00+02:00[Europe/Paris].
```

This day has a **DST gap**: from 12:00 the previous day to 12:00 the next day, only **23 real hours** elapse. Adding exactly 24 hours lands on 13:00 the next day. If the requirement is "tomorrow at the same time", choose calendar arithmetic; if it is "after exactly 24 hours", choose `Duration`/`Instant`.

Region rules change over history and with timezone database updates. For appointments in regions with nonexistent or repeated hours, applications need an explicit handling policy rather than relying on `LocalDateTime` alone to infer a unique `Instant`.

## 9. Complete Java Program

Create file **`CalendarArithmeticDemo.java`**. The program verifies leap years, month-end dates, direct vs. repeated addition, anchor-based schedules, invalid date rejection, and DST. Because it never calls `now()`, its output is deterministic.

```java
import java.time.DateTimeException;
import java.time.Duration;
import java.time.LocalDate;
import java.time.Period;
import java.time.Year;
import java.time.YearMonth;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.temporal.ChronoUnit;
import java.time.temporal.TemporalAdjusters;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class CalendarArithmeticDemo {
    static LocalDate dayOfMonthOrLast(YearMonth month, int requestedDay) {
        if (requestedDay < 1 || requestedDay > 31) {
            throw new IllegalArgumentException("day must be 1..31");
        }
        return month.atDay(Math.min(requestedDay, month.lengthOfMonth()));
    }

    public static void main(String[] args) {
        YearMonth feb24 = YearMonth.of(2024, 2);
        YearMonth feb25 = YearMonth.of(2025, 2);
        LocalDate jan31 = LocalDate.of(2024, 1, 31);
        LocalDate leapDay = LocalDate.of(2024, 2, 29);

        LocalDate byOneMonth = jan31.plusMonths(1);
        LocalDate directTwoMonths = jan31.plusMonths(2);
        LocalDate chainedTwoMonths = jan31.plusMonths(1).plusMonths(1);
        LocalDate byPeriod = jan31.plus(Period.ofMonths(1));
        LocalDate anniversary = leapDay.plusYears(1);
        LocalDate aprilEnd = LocalDate.of(2024, 4, 15)
                .with(TemporalAdjusters.lastDayOfMonth());

        List<LocalDate> monthEnds = IntStream.range(0, 4)
                .mapToObj(i -> YearMonth.from(jan31)
                        .plusMonths(i).atEndOfMonth())
                .collect(Collectors.toList());

        List<LocalDate> day30 = IntStream.range(0, 4)
                .mapToObj(i -> dayOfMonthOrLast(
                        YearMonth.of(2024, 1).plusMonths(i), 30))
                .collect(Collectors.toList());

        boolean rejected = false;
        try {
            LocalDate.of(2025, 2, 29);
        } catch (DateTimeException ex) {
            rejected = true;
        }

        ZonedDateTime paris = ZonedDateTime.of(
                2024, 3, 30, 12, 0, 0, 0,
                ZoneId.of("Europe/Paris"));
        ZonedDateTime calendarDay = paris.plusDays(1);
        ZonedDateTime fixed24Hours = paris.plus(Duration.ofHours(24));
        long actualHours = Duration.between(paris, calendarDay).toHours();

        System.out.println("Leap 1900/2000/2024/2025: "
                + Year.isLeap(1900) + "/" + Year.isLeap(2000)
                + "/" + Year.isLeap(2024) + "/" + Year.isLeap(2025));
        System.out.println("February 2024/2025: "
                + feb24.lengthOfMonth() + "/" + feb25.lengthOfMonth());
        System.out.println("Last days: "
                + feb24.atEndOfMonth() + " / " + feb25.atEndOfMonth());
        System.out.println("Jan31 +1 month: " + byOneMonth);
        System.out.println("Jan31 +2 direct: " + directTwoMonths);
        System.out.println("Jan31 +1 +1: " + chainedTwoMonths);
        System.out.println("Jan31 +Period 1M: " + byPeriod);
        System.out.println("Feb29 +1 year: " + anniversary);
        System.out.println("Feb29 +1 day: " + leapDay.plusDays(1));
        System.out.println("April end: " + aprilEnd);
        System.out.println("Month-end schedule: " + monthEnds);
        System.out.println("Day-30 schedule: " + day30);
        System.out.println("Invalid date rejected: " + rejected);
        System.out.println("Feb 2024 days: " + ChronoUnit.DAYS.between(
                LocalDate.of(2024, 2, 1), LocalDate.of(2024, 3, 1)));
        System.out.println("Paris calendar +1 day: " + calendarDay);
        System.out.println("Paris duration +24h: " + fixed24Hours);
        System.out.println("Elapsed hours for calendar day: " + actualHours);

        if (Year.isLeap(1900) || !Year.isLeap(2000)
                || !Year.isLeap(2024) || Year.isLeap(2025)
                || feb24.lengthOfMonth() != 29
                || feb25.lengthOfMonth() != 28
                || !byOneMonth.equals(leapDay)
                || !directTwoMonths.equals(LocalDate.of(2024, 3, 31))
                || !chainedTwoMonths.equals(LocalDate.of(2024, 3, 29))
                || !byPeriod.equals(leapDay)
                || !anniversary.equals(LocalDate.of(2025, 2, 28))
                || !aprilEnd.equals(LocalDate.of(2024, 4, 30))
                || !monthEnds.equals(Arrays.asList(
                       LocalDate.of(2024,1,31), LocalDate.of(2024,2,29),
                       LocalDate.of(2024,3,31), LocalDate.of(2024,4,30)))
                || !day30.equals(Arrays.asList(
                       LocalDate.of(2024,1,30), LocalDate.of(2024,2,29),
                       LocalDate.of(2024,3,30), LocalDate.of(2024,4,30)))
                || !rejected || actualHours != 23
                || !calendarDay.toString().equals(
                       "2024-03-31T12:00+02:00[Europe/Paris]")
                || !fixed24Hours.toString().equals(
                       "2024-03-31T13:00+02:00[Europe/Paris]")) {
            throw new AssertionError("Calendar arithmetic mismatch");
        }
        System.out.println("Checks passed.");
    }
}
```

Compile and run on JDK 17+:

```bash
javac --release 8 CalendarArithmeticDemo.java
java CalendarArithmeticDemo
```

**Verified Stdout on OpenJDK 24:**

```text
Leap 1900/2000/2024/2025: false/true/true/false
February 2024/2025: 29/28
Last days: 2024-02-29 / 2025-02-28
Jan31 +1 month: 2024-02-29
Jan31 +2 direct: 2024-03-31
Jan31 +1 +1: 2024-03-29
Jan31 +Period 1M: 2024-02-29
Feb29 +1 year: 2025-02-28
Feb29 +1 day: 2024-03-01
April end: 2024-04-30
Month-end schedule: [2024-01-31, 2024-02-29, 2024-03-31, 2024-04-30]
Day-30 schedule: [2024-01-30, 2024-02-29, 2024-03-30, 2024-04-30]
Invalid date rejected: true
Feb 2024 days: 29
Paris calendar +1 day: 2024-03-31T12:00+02:00[Europe/Paris]
Paris duration +24h: 2024-03-31T13:00+02:00[Europe/Paris]
Elapsed hours for calendar day: 23
Checks passed.
```

The self-check inside the program avoids Java's `assert` statement (which can be disabled without `-ea`) and throws `AssertionError` directly if any result disagrees. This makes the example stdout self-verifying.

## 10. Common Mistakes

| Mistake | Why is it wrong? | Solution |
| --- | --- | --- |
| Divisible by 4 is always a leap year | 1900/2100 are century exceptions | `Year.isLeap` |
| February always has 28 days | Leap years have 29 | `YearMonth.lengthOfMonth` |
| `LocalDate.of(2025,2,29)` auto-adjusts | `of` throws an exception for invalid dates | Validate input |
| Calling `withDayOfMonth(31)` on April | Day 31 does not exist | `atEndOfMonth` if end-of-month is desired |
| Repeating `plusMonths(1)` always keeps end of month | Clamping loses the anchor day | Compute from each `YearMonth` and original policy |
| Adding 2 months directly always equals adding 1 month twice | False when clamping occurs | Test Jan 31 anchor |
| Adding and subtracting months returns the original date | Clamping can lose information | Store original anchor date |
| Feb 29 + 1 year fits every legal rule automatically | API picks Feb 28, policy might pick Mar 1 | Define policy |
| `Period.ofMonths(1)` equals 30 days | Month lengths vary | Distinguish calendar periods |
| `Period.between` gives total days | Result has years/months/days | `ChronoUnit.DAYS.between` |
| One calendar day equals exactly 24 real hours | DST changes elapsed hours | `plusDays` vs. `Duration` |
| Last day of month is last business day | Weekends/holidays still apply | Separate holiday calendar |
| Using `LocalDate.now()` to test boundary dates | Depends on execution time | `LocalDate.of` / `Clock.fixed` |

## 11. Testing and Exercises

Tests should cover: 1900, 2000, 2024, 2025, 2100; valid and invalid Feb 29; Jan 31 plus months in leap and common years; Mar 31 into April; Dec 31 across new year; subtracting months; end of month falling on weekends; anchor rules; and DST if local times are involved. To extract a date from an `Instant`, convert it to the **business time zone** before calling `toLocalDate()`.

**Exercise 1.** Are 2100 and 2400 leap years? — 2100 **no**, 2400 **yes**.

**Exercise 2.** Last day of February 2028:

```java
LocalDate last = YearMonth.of(2028, 2).atEndOfMonth();
// 2028-02-29.
```

**Exercise 3.** What date is 2025-01-31 plus one month?

```java
LocalDate result = LocalDate.of(2025, 1, 31).plusMonths(1);
// 2025-02-28.
```

**Exercise 4.** Adding two months directly to 2024-01-31 vs. adding one month twice. — Respectively **Mar 31** and **Mar 29**. The intermediate step through February clamped the day.

**Exercise 5.** Generate the last days of February, March, and April 2024:

```java
YearMonth feb = YearMonth.of(2024, 2);
List<LocalDate> dates = IntStream.range(0, 3)
        .mapToObj(i -> feb.plusMonths(i).atEndOfMonth())
        .collect(Collectors.toList());
// [2024-02-29, 2024-03-31, 2024-04-30].
```

**Exercise 6.** Day 30 of every month is needed, yet February has no day 30. Should March after Feb 2024 be the 29th or the 30th? — **Mar 30**, because the anchor is day 30, not the clamped date of the previous month.

**Exercise 7.** What does `LocalDate.plusYears` return for 2024-02-29 plus one year? — **2025-02-28**; if a contract specifies Mar 1, design an explicit policy.

**Exercise 8.** Is `Period.ofMonths(1)` the same as `Duration.ofDays(30)`? — **No**. A calendar month amount and 30 × 24 real hours are different concepts.

**Exercise 9.** In Paris on a DST transition day, do "tomorrow at the same local time" and "after exactly 24 hours" always yield the same result? — **No**. Use `plusDays` for local calendar time and `Duration` for elapsed time.

**Exercise 10.** Does `YearMonth.atDay(31)` on April automatically fall back to day 30? — **No**; it throws `DateTimeException`. Use `atEndOfMonth` when end-of-month is intended.

## 12. Current API References

- [Oracle Java SE 25 — LocalDate](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html): `isLeapYear`, `lengthOfMonth`, `plusDays`, `plusMonths`, `plusYears`, and clamp rules.
- [Oracle Java SE 25 — Year](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Year.html): `isLeap`, `length`.
- [Oracle Java SE 25 — YearMonth](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/YearMonth.html): `lengthOfMonth`, `atDay`, `atEndOfMonth`.
- [Oracle Java SE 25 — TemporalAdjusters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/TemporalAdjusters.html): `lastDayOfMonth`.
- [Oracle Java SE 25 — Period](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Period.html) and [Duration](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Duration.html): calendar period vs. elapsed duration.
- [Oracle Java SE 25 — ZonedDateTime](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html): local timeline, `plusDays`, and DST.
- [Oracle Java SE 8 — java.time](https://docs.oracle.com/javase/8/docs/api/java/time/package-summary.html): foundational API introduced in Java 8.

**Summary:** `YearMonth.atEndOfMonth()` is the clearest solution for month-end dates; `Year.isLeap` handles the 100/400 century exceptions; `plusMonths` and `plusYears` adjust nonexistent dates yet **do not remember the old anchor day**. Correct recurring schedules must be recomputed from the target year/month and anchor-day policy, not by chaining repeatedly onto clamped results.
