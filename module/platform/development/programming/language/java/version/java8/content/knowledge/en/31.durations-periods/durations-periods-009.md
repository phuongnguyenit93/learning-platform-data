# Testing End-of-Month, Leap Years, and Time Shifts in Java

**Topic:** Time Intervals (`java.time`, Java 8+). **Goal:** accurately test date-month calculations and time intervals across **month-ends**, **Feb 29 of leap years**, and **offset/time-zone transitions**. Learners need to choose properly between `Period` (calendar interval) and `Duration` (seconds-based length), write tests based on fixed dates, recognize invalid-date adjustments, and verify results that can differ by an hour due to daylight saving time (DST).

`LocalDate`, `YearMonth`, `Period`, `Duration`, `ZonedDateTime`, `ZoneId`, and `ZoneRules` are all **current Java SE APIs**, independent of deprecated legacy date-time handling. The programs below run on **Java 17+**. The transition dates used in this article are **historical events in Europe/Berlin in 2024**; future time-zone rules may change with tzdb updates.

> **Key point:** `Period.ofDays(1)` on a `ZonedDateTime` represents **one local calendar day**, whereas `Duration.ofDays(1)` is **exactly 86,400 seconds (24 hours)**. Across a clock transition, the two results can differ. Similarly, `LocalDate.plusMonths` can clamp day 31 to 28/29/30, and that clamping can cause recurring schedules to "drift" if chained from each previous result.

## 1. Choose the Right Time Model Before Testing

Not every "time interval" is a fixed number of hours.

| Type / API | Represents | Example Use Case |
| --- | --- | --- |
| `LocalDate` | ISO calendar date, **no time/zone** | Invoice issue date, due date |
| `LocalDateTime` | Date + local time, **no offset** | User enters an office appointment |
| `ZonedDateTime` | Date–time + `ZoneId` + resolved offset | Appointment in a specific city |
| `Instant` | Point on the global timeline | When an event actually occurred |
| `YearMonth` | A year and a month | Monthly billing period |
| `MonthDay` | A day in a year **without year** | Birthdays, anniversaries |
| `Period` | **ISO calendar** years–months–days amount | One-month renewal, scheduling one calendar day later |
| `Duration` | **Real-time** seconds/nanoseconds amount | 24-hour timeout, measuring execution duration |
| `ChronoUnit.DAYS.between` | Counts days per temporal type passed | Number of days between two `LocalDate`s |
| `TemporalAdjusters.lastDayOfMonth()` | Adjusts to the last day of the month | Computing closing/cutoff dates |

**Selection rule:** Phrases like "31st, next month, next year, business day" usually call for calendars with `LocalDate` / `YearMonth` / `Period`. Phrases like "after exact 24 hours, transaction duration, timeout" usually call for `Instant` / `Duration`. To keep "09:00 in Berlin" across many months, retain the `ZoneId`; a fixed offset cannot substitute for regional rules.

### 1.1. Where Does `Period` Differ from `Duration`?

`Period.ofDays(1)` holds `days=1`; it describes one calendar day without stipulating that the day has 24 hours in a DST region. `Duration.ofDays(1)` is strictly equivalent to `Duration.ofHours(24)`.

```java
Period calendarDay = Period.ofDays(1);
Duration elapsedDay = Duration.ofDays(1);
System.out.println(calendarDay);              // P1D
System.out.println(elapsedDay.toHours());       // 24
```

This is a **method-body snippet**, requiring imports for `java.time.Period` and `java.time.Duration`. The `//` lines are result notes, not logs of a standalone demo program.

`Period` generally pairs with `LocalDate.plus(period)` or `ZonedDateTime.plus(period)`. `Duration` can be added to `Instant` or `ZonedDateTime`; never call `Duration.between(LocalDate, LocalDate)` trying to count calendar days, because `LocalDate` lacks the second-based units `Duration` requires. Use `ChronoUnit.DAYS.between` or `Period.between` on `LocalDate`.

## 2. Essential Edge-Case Matrix

| Category | Example | What Should Be Verified |
| --- | --- | --- |
| 31-day month end | `2024-01-31 + 1 month` | `2024-02-29` |
| 30-day month end | `2024-04-30 + 1 month` | `2024-05-30` with direct addition |
| Common year | `2023-01-31 + 1 month` | `2023-02-28` |
| Leap year | `2024-02-29` | Valid date, `YearMonth.lengthOfMonth() == 29` |
| Invalid date | `2023-02-29` | `LocalDate` factory must throw `DateTimeException` |
| Century years | `1900`, `2000` | 1900 not leap, 2000 leap |
| Repeated month addition | `Jan31 + 1M + 1M` | Differs from `Jan31 + 2M` |
| `Period.between` | `Jan31 → Feb29` | Can be `P29D` rather than `P1M` |
| Starting in DST gap | Berlin `2024-03-31T02:30` | 0 valid offsets, shifts forward by default |
| Starting in overlap | Berlin `2024-10-27T02:30` | 2 valid offsets, 2 Instants |
| Adding day across spring DST | `2024-03-30T12:00` + 1 day | 23 real hours when preserving 12:00 |
| Adding day across autumn DST | `2024-10-26T12:00` + 1 day | 25 real hours when preserving 12:00 |
| Changing zone | Berlin → another zone | Distinguish preserving Instant vs. preserving local |
| Skipped start-of-month day | Calendar date in a region with large transition | `atStartOfDay(zone)` returns **earliest valid** point, not assumed midnight |
| Near Java limits | `LocalDate.MAX` / `MIN` | Does not wrap; may throw exception |
| Recurring date list | 12 month-end cycles | Does not drift onto 28/29 |

Examples **should not merely assert that two methods produce equal results**; assert against **explicit expected values** so two algorithms don't share the same bug.

## 3. End of Month: How Does `plusMonths` Adjust Dates?

`LocalDate.plusMonths(long)` tries to preserve **day-of-month** if that day exists in the target month. If not, the date is **clamped to the last valid day** of the target month.

Example:

```java
LocalDate jan31 = LocalDate.of(2024, 1, 31);
LocalDate feb29 = jan31.plusMonths(1); // 2024-02-29
LocalDate mar31 = jan31.plusMonths(2); // 2024-03-31
```

This is a **method-body snippet**, requiring `import java.time.LocalDate`. This is not "add 30 days" or "add 31 days": month length depends on both month and year.

**Distinguish adding one month twice from adding two months once:**

```java
LocalDate chained = jan31.plusMonths(1).plusMonths(1);
LocalDate direct = jan31.plusMonths(2);
```

Result: **`chained = 2024-03-29`**, **`direct = 2024-03-31`**. The first step clamped Jan 31 to Feb 29, so the second step moved from **the 29th** to Mar 29. Adding two months directly from **the 31st** yields Mar 31.

**Never assume** `date.plusMonths(a).plusMonths(b).equals(date.plusMonths(a+b))` in all cases; month-end clamping can make them unequal. This is why a billing schedule that is "**always on the last day of the month**" must not simply repeat `current = current.plusMonths(1)` from the prior cycle.

### 3.1. Calendar Terms and the 31st

If the contract genuinely says "**exact one month from signup date**", `plusMonths(1)` usually reflects the baseline calendar model, though the product must still stipulate how nonexistent days (28/29/30) are handled. If the contract says "**last day of every month**", use `YearMonth.atEndOfMonth()` for each cycle.

An important note about adding to the 30th:

```java
LocalDate april30 = LocalDate.of(2024, 4, 30);
System.out.println(april30.plusMonths(1)); // 2024-05-30
```

This is a method-body snippet. May has 31 days, yet `plusMonths(1)` **keeps day 30**; it does not magically infer that "Apr 30 is month-end so May 31 must also be month-end".

### 3.2. `YearMonth` for an Always-Month-End Rule

```java
YearMonth month = YearMonth.of(2024, 1);
LocalDate janEnd = month.atEndOfMonth();              // 2024-01-31
LocalDate febEnd = month.plusMonths(1).atEndOfMonth(); // 2024-02-29
LocalDate marEnd = month.plusMonths(2).atEndOfMonth(); // 2024-03-31
```

This is a method-body snippet requiring `import java.time.YearMonth` and `LocalDate`. `YearMonth` holds year/month without carrying a clamped day from the previous cycle, so it **accumulates zero drift** when generating month-end schedules.

Another option is `date.with(TemporalAdjusters.lastDayOfMonth())`, though when managing a sequence of distinct **monthly cycles**, `YearMonth` makes a clearer cycle key.

## 4. Complete Example: Comparing Month Addition and Month-End Schedules

Create file **`EndOfMonthDemo.java`**:

```java
import java.time.LocalDate;
import java.time.Period;
import java.time.YearMonth;

public class EndOfMonthDemo {
    public static void main(String[] args) {
        LocalDate jan31 = LocalDate.of(2024, 1, 31);

        System.out.println("Jan31 + 1 month: "
                + jan31.plusMonths(1));
        System.out.println("Jan31 + 2 months: "
                + jan31.plusMonths(2));
        System.out.println("Jan31 + 1m + 1m: "
                + jan31.plusMonths(1).plusMonths(1));
        System.out.println("Jan31 + Period(2m): "
                + jan31.plus(Period.ofMonths(2)));

        YearMonth january = YearMonth.of(2024, 1);
        for (int i = 0; i < 4; i++) {
            System.out.println("Billing " + i + ": "
                    + january.plusMonths(i).atEndOfMonth());
        }

        System.out.println("April30 + 1 month: "
                + LocalDate.of(2024, 4, 30).plusMonths(1));
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 EndOfMonthDemo.java
java EndOfMonthDemo
```

**Stdout:**

```text
Jan31 + 1 month: 2024-02-29
Jan31 + 2 months: 2024-03-31
Jan31 + 1m + 1m: 2024-03-29
Jan31 + Period(2m): 2024-03-31
Billing 0: 2024-01-31
Billing 1: 2024-02-29
Billing 2: 2024-03-31
Billing 3: 2024-04-30
April30 + 1 month: 2024-05-30
```

**Reading the output:** `Period.ofMonths(2)` on `LocalDate` shares the semantics of adding **two months directly from the source date**. Meanwhile, repeating `plusMonths(1)` on intermediate results can lose the original day-of-month. `YearMonth.plusMonths(i).atEndOfMonth()` produces four independent cycles, preserving exact month boundaries.

## 5. Leap Years: Testing with `Year`, `YearMonth`, and `MonthDay`

Java's `java.time` uses ISO proleptic Gregorian rules. Across common civil years:

- Years divisible by 4 are leap years, **except** years divisible by 100 that are **not** divisible by 400.
- `2024` is leap, `2023` is not leap.
- `1900` is not leap; `2000` is leap.
- `Year.isLeap(year)` is the standard API, eliminating repeated custom boolean expressions.

```java
boolean leap2024 = Year.isLeap(2024); // true
boolean leap2023 = Year.isLeap(2023); // false
boolean leap1900 = Year.isLeap(1900); // false
boolean leap2000 = Year.isLeap(2000); // true
```

This is a method-body snippet requiring `import java.time.Year`. For a specific year and month:

```java
int feb2024 = YearMonth.of(2024, 2).lengthOfMonth(); // 29
int feb2023 = YearMonth.of(2023, 2).lengthOfMonth(); // 28
```

This is a method-body snippet requiring `import java.time.YearMonth`. `YearMonth.atEndOfMonth()` yields the exact month-end date without manually guessing 28 or 29.

### 5.1. Creating Feb 29: Error or Clamped?

Distinguish:

- `LocalDate.of(2024, 2, 29)` is **valid**.
- `LocalDate.of(2023, 2, 29)` **throws `DateTimeException`**; constructing an invalid date does not silently clamp to Feb 28.
- `LocalDate.of(2024, 2, 29).plusYears(1)` gives **2025-02-28** because year addition clamps to a valid date.
- `MonthDay.of(2, 29)` represents a recurring month–day **without a year**; `isValidYear(2023)` returns `false`.
- `MonthDay.of(2, 29).atYear(2023)` **clamps to 2023-02-28** by default contract; it is not an error.

These APIs carry **different contracts** and must not be swapped without understanding data intent.

### 5.2. Adding Then Subtracting One Year Does Not Always Return to the Start Date

```java
LocalDate leapDay = LocalDate.of(2024, 2, 29);
LocalDate nextYear = leapDay.plusYears(1); // 2025-02-28
LocalDate back = nextYear.minusYears(1);  // 2024-02-28
```

This is a method-body snippet. The original `2024-02-29` **is not restored** because the first step clamped it to the 28th. Never write tests assuming `date.plusYears(1).minusYears(1).equals(date)` holds for every date.

If an application celebrates Feb 29 anniversaries, **define a rule**: in non-leap years, use Feb 28, Mar 1, skip, or warn that it does not exist. `MonthDay` helps store the month–day intent, and `isValidYear` lets you check before deciding.

## 6. Java 17+ Example: Leap Years and Invalid Input Data

Create file **`LeapYearEdgeDemo.java`**:

```java
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.MonthDay;
import java.time.Period;
import java.time.Year;
import java.time.YearMonth;
import java.time.temporal.ChronoUnit;

public class LeapYearEdgeDemo {
    public static void main(String[] args) {
        System.out.println("Leap 2024: " + Year.isLeap(2024));
        System.out.println("Leap 2023: " + Year.isLeap(2023));
        System.out.println("Leap 1900: " + Year.isLeap(1900));
        System.out.println("Leap 2000: " + Year.isLeap(2000));

        System.out.println("Feb 2024 days: "
                + YearMonth.of(2024, 2).lengthOfMonth());
        System.out.println("Feb 2023 days: "
                + YearMonth.of(2023, 2).lengthOfMonth());

        LocalDate leapDay = LocalDate.of(2024, 2, 29);
        System.out.println("Leap + 1y: "
                + leapDay.plusYears(1));
        System.out.println("Leap + 1y - 1y: "
                + leapDay.plusYears(1).minusYears(1));

        MonthDay feb29 = MonthDay.of(2, 29);
        System.out.println("Feb29 in 2023: "
                + feb29.isValidYear(2023));
        System.out.println("Feb29.atYear(2023): "
                + feb29.atYear(2023));

        LocalDate jan31 = LocalDate.of(2024, 1, 31);
        LocalDate febEnd = LocalDate.of(2024, 2, 29);
        System.out.println("Period Jan31-Feb29: "
                + Period.between(jan31, febEnd));
        System.out.println("Days Jan31-Feb29: "
                + ChronoUnit.DAYS.between(jan31, febEnd));

        try {
            LocalDate.of(2023, 2, 29);
            System.out.println("Invalid date rejected: false");
        } catch (DateTimeException ex) {
            System.out.println("Invalid date rejected: true");
        }
    }
}
```

Run:

```bash
javac --release 17 LeapYearEdgeDemo.java
java LeapYearEdgeDemo
```

**Stdout:**

```text
Leap 2024: true
Leap 2023: false
Leap 1900: false
Leap 2000: true
Feb 2024 days: 29
Feb 2023 days: 28
Leap + 1y: 2025-02-28
Leap + 1y - 1y: 2024-02-28
Feb29 in 2023: false
Feb29.atYear(2023): 2023-02-28
Period Jan31-Feb29: P29D
Days Jan31-Feb29: 29
Invalid date rejected: true
```

**Worth noting:** `Period.between(2024-01-31, 2024-02-29)` returns `P29D`—not `P1M`. Because Feb 29 has not reached day 31 in the target month, no full month has elapsed per `Period.between` rules. When you need **actual day counts**, use `ChronoUnit.DAYS.between` between two `LocalDate`s; when you need **second-based duration**, supply times of day and an appropriate timezone/offset.

## 7. `Period.between`, `ChronoUnit`, and `Duration.between` Are Not Synonymous

### 7.1. Period Between Two LocalDates

`Period.between(startInclusive, endExclusive)` returns a `Period` of **years, months, days**. It is not a `Duration` and has no "exact toDays" method for arbitrary month/year Periods because months vary in length.

Verified example:

```java
LocalDate jan31 = LocalDate.of(2024, 1, 31);
LocalDate feb29 = LocalDate.of(2024, 2, 29);
LocalDate mar31 = LocalDate.of(2024, 3, 31);

Period shortPeriod = Period.between(jan31, feb29); // P29D
Period months = Period.between(jan31, mar31);     // P2M
```

This is a method-body snippet. `Period.ofMonths(1).getDays() == 0` does not mean a month is 0 days long; `getDays()` is only the **days component** of the `Period`.

`Period.ofDays(30).getMonths() == 0`, not 1: Java does not convert 30 calendar days into a month because start date is unknown and month lengths vary.

### 7.2. normalized Does Not Convert Days into Months

```java
Period normalized = Period.ofMonths(15).normalized();
// P1Y3M
Period days = Period.ofDays(30).normalized();
// P30D
```

This is a method-body snippet. `normalized()` converts **months into years + months**, without turning 30 days into a month. `toTotalMonths()` sums years and months, **not** treating days as months.

### 7.3. Need Days, Hours, or Months?

| Question | Appropriate Approach |
| --- | --- |
| How many calendar days from 2024-02-28 to 2024-03-01? | `ChronoUnit.DAYS.between(localStart, localEnd)` → 2 |
| Difference in years/months/days between two LocalDates? | `Period.between(start, end)` |
| How many complete calendar months under Java rules? | `ChronoUnit.MONTHS.between(start, end)`, knowing end-of-month rules |
| How many actual hours between two events? | `Duration.between(startInstant, endInstant).toHours()` |
| How many seconds is one month? | **No universal constant**; requires start date and zone/rules |
| Need to measure an exact 24-hour timeout | `Duration.ofHours(24)` and the `Instant` timeline |

**Avoid:** `Duration.between(LocalDateTime, LocalDateTime)` can return a **local wall-clock** interval that misses offset transitions. When measuring true elapsed time, resolve each point to `ZonedDateTime`/`Instant` first.

### 7.4. End-Exclusive and Interval Sign

`Period.between` and `ChronoUnit.DAYS.between` use an **inclusive** start and **exclusive** end for time-difference semantics. If calculating "how many days a guest occupied a room from day A **through** day B", counting may add one per domain definition; never blindly add 1 in all problems because "counting inclusive dates" differs from "difference between two points".

When `end` precedes `start`, results can be negative. Do not coerce to absolute values if chronological order matters. For real-system time inputs, check `end.isBefore(start)` and decide whether negative intervals are permitted.

## 8. DST Transitions: Both Local Time and the Real Timeline Matter

A time zone such as `Europe/Berlin` changes offset according to historical and statutory rules. Data for 2024:

- **Spring forward:** on **2024-03-31**, clocks jump from `02:00 +01:00` to `03:00 +02:00`. Local range 02:00–02:59 does not exist (gap).
- **Fall back:** on **2024-10-27**, clocks fall back from `03:00 +02:00` to `02:00 +01:00`. Range 02:00–02:59 occurs twice (overlap).

A `LocalDateTime` **stores no `ZoneId`/offset**, so a local date–time does not always identify a unique `Instant`. `ZonedDateTime` holds a zone and resolved offset.

### 8.1. Why Can a Calendar Day Be 23 or 25 Hours Long?

Consider `2024-03-30T12:00` in Berlin:

- `start.plus(Period.ofDays(1))` → **2024-03-31T12:00+02:00** (preserves 12:00 on the **next day**).
- `start.plus(Duration.ofDays(1))` → **2024-03-31T13:00+02:00** (adds **exact 24 hours** on the `Instant` timeline).
- Real difference between `start` and the `Period.ofDays(1)` result is **23 hours**.

Consider `2024-10-26T12:00`:

- `plus(Period.ofDays(1))` → **2024-10-27T12:00+01:00** (one calendar day, **25 real hours**).
- `plus(Duration.ofDays(1))` → **2024-10-27T11:00+01:00** (24 real hours; local clock is one hour earlier).

**Do not equate** "after one calendar day" with "after 86,400 seconds". Similarly, `ZonedDateTime.plusDays(1)` operates on the local timeline, while `plusHours(24)` operates on the instant timeline.

### 8.2. Never Infer Real Hours from Two LocalDateTimes

`Duration.between(start.toLocalDateTime(), end.toLocalDateTime())` compares local fields, so it can return **24 hours** between two 12:00 points a calendar day apart, even when only **23 hours** elapsed across spring DST. Use:

```java
long elapsedHours = Duration.between(
        start.toInstant(),
        end.toInstant()
).toHours();
```

This is a method-body snippet where `start`/`end` are already valid `ZonedDateTime`s. When measuring elapsed time, working on `Instant` prevents wall-clock confusion.

## 9. Complete Program: `Period` and `Duration` Across Spring/Fall DST

Create file **`DstPeriodDurationDemo.java`**:

```java
import java.time.Duration;
import java.time.Period;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class DstPeriodDurationDemo {
    public static void main(String[] args) {
        ZoneId berlin = ZoneId.of("Europe/Berlin");

        ZonedDateTime spring = ZonedDateTime.of(
                2024, 3, 30, 12, 0, 0, 0, berlin);
        ZonedDateTime springCalendar =
                spring.plus(Period.ofDays(1));
        ZonedDateTime springElapsed =
                spring.plus(Duration.ofDays(1));

        System.out.println("Spring start: " + spring);
        System.out.println("Spring + Period: "
                + springCalendar);
        System.out.println("Spring + Duration: "
                + springElapsed);
        System.out.println("Spring elapsed hours: "
                + Duration.between(
                        spring.toInstant(),
                        springCalendar.toInstant()
                ).toHours());

        ZonedDateTime fall = ZonedDateTime.of(
                2024, 10, 26, 12, 0, 0, 0, berlin);
        ZonedDateTime fallCalendar =
                fall.plus(Period.ofDays(1));
        ZonedDateTime fallElapsed =
                fall.plus(Duration.ofDays(1));

        System.out.println("Fall start: " + fall);
        System.out.println("Fall + Period: " + fallCalendar);
        System.out.println("Fall + Duration: " + fallElapsed);
        System.out.println("Fall elapsed hours: "
                + Duration.between(
                        fall.toInstant(),
                        fallCalendar.toInstant()
                ).toHours());
        System.out.println("Duration one day hours: "
                + Duration.ofDays(1).toHours());
    }
}
```

Run:

```bash
javac --release 17 DstPeriodDurationDemo.java
java DstPeriodDurationDemo
```

**Stdout for Berlin 2024 DST data:**

```text
Spring start: 2024-03-30T12:00+01:00[Europe/Berlin]
Spring + Period: 2024-03-31T12:00+02:00[Europe/Berlin]
Spring + Duration: 2024-03-31T13:00+02:00[Europe/Berlin]
Spring elapsed hours: 23
Fall start: 2024-10-26T12:00+02:00[Europe/Berlin]
Fall + Period: 2024-10-27T12:00+01:00[Europe/Berlin]
Fall + Duration: 2024-10-27T11:00+01:00[Europe/Berlin]
Fall elapsed hours: 25
Duration one day hours: 24
```

**Lesson:** `Period.ofDays(1)` tries to keep 12:00 on the local calendar; `Duration.ofDays(1)` adds exactly 24 real hours. Both are **right under different contracts**. Tests must know whether the business rule is calendar-based or elapsed-time-based before writing expected values.

If an organization's schedule asks for "every day at 12:00 Berlin time", pick calendar/zone-based math. If a timeout begins at an `Instant` and ends 24 hours later, pick `Duration`/`Instant`. Never depend on tests running in a default timezone; declare `ZoneId.of("Europe/Berlin")` explicitly.

## 10. Nonexistent or Ambiguous Local Times: Gap and Overlap

When converting `LocalDateTime` to `ZonedDateTime`, there are three states:

| Number of Valid Offsets in `ZoneRules` | State | Consequence |
| --- | --- | --- |
| **1** | Normal | Local time maps to one instant |
| **0** | Gap | Local time never occurred |
| **2** | Overlap | Local time occurred twice, mapping to two instants |

Example:

```java
ZoneId berlin = ZoneId.of("Europe/Berlin");
ZoneRules rules = berlin.getRules();

LocalDateTime gap = LocalDateTime.of(2024, 3, 31, 2, 30);
LocalDateTime overlap = LocalDateTime.of(2024, 10, 27, 2, 30);

List<ZoneOffset> a = rules.getValidOffsets(gap); // []
List<ZoneOffset> b = rules.getValidOffsets(overlap);
// [+02:00, +01:00]
```

This is a **method-body snippet**, importing `java.time.*`, `java.time.zone.ZoneRules`, and `java.util.List`. When testing, check **the number of valid offsets**, not just whether `atZone` returns a result.

### 10.1. Gap: `atZone` Shifts the Time Automatically

`LocalDateTime.of(2024, 3, 31, 2, 30).atZone(berlin)` returns:

```text
2024-03-31T03:30+02:00[Europe/Berlin]
```

Although 02:30 does not exist, Java by default **shifts it forward by the gap length (one hour)**. That behavior differs from:

- **Reject:** reject the user-entered time because it does not exist.
- **Next valid:** pick the start of the next valid range, here **03:00**.
- **Shift forward by gap:** pick **03:30**.

Which policy is right depends on the booking/reminder system. Using `ZonedDateTime.ofStrict(local, offset, zone)` on a gap causes Java to **throw `DateTimeException`** because the chosen offset is invalid. Do not use `atZone` as strict validation.

### 10.2. Overlap: Two Occurrences of 02:30 Are Two Instants

`2024-10-27T02:30` in Berlin has offsets `+02:00` and `+01:00`. By `LocalDateTime.atZone`'s default, Java picks the **earlier** offset:

```text
First occurrence:  2024-10-27T02:30+02:00[Europe/Berlin]
Instant:           2024-10-27T00:30:00Z

Second occurrence: 2024-10-27T02:30+01:00[Europe/Berlin]
Instant:           2024-10-27T01:30:00Z
```

To select the second occurrence, use `withLaterOffsetAtOverlap()` or supply the valid offset to `ZonedDateTime.ofStrict`.

**Crucial misconception:** "Two `ZonedDateTime`s with the same local date-time represent the same instant." False when offsets differ. When comparing **actual points in time**, compare `toInstant()`; never use `toLocalDateTime()` alone to determine whether an event already happened.

### 10.3. Time-Zone Data Provided by Java Can Change

The 2024 Berlin transitions here are **historical**; future schedules can be changed by national legislation and updated in tzdb. Never hardcode that every DST gap is one hour; some regions have 30-minute shifts or have skipped an entire day. For future-booking apps, store the region `ZoneId` and gap/overlap resolution policy; when tzdb updates, decide whether future `Instant`s must be recomputed.

## 11. Java 17+ Program: Checking Gaps, Overlaps, and Offsets

Create file **`DstGapOverlapDemo.java`**:

```java
import java.time.DateTimeException;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.zone.ZoneRules;
import java.util.List;

public class DstGapOverlapDemo {
    public static void main(String[] args) {
        ZoneId berlin = ZoneId.of("Europe/Berlin");
        ZoneRules rules = berlin.getRules();
        LocalDateTime gap = LocalDateTime.of(
                2024, 3, 31, 2, 30);
        LocalDateTime overlap = LocalDateTime.of(
                2024, 10, 27, 2, 30);

        List<ZoneOffset> gapOffsets =
                rules.getValidOffsets(gap);
        List<ZoneOffset> overlapOffsets =
                rules.getValidOffsets(overlap);

        System.out.println("Gap offsets: " + gapOffsets);
        System.out.println("Gap atZone: "
                + gap.atZone(berlin));
        System.out.println("Overlap offsets: "
                + overlapOffsets);

        ZonedDateTime first = overlap.atZone(berlin);
        ZonedDateTime second =
                first.withLaterOffsetAtOverlap();

        System.out.println("First: " + first);
        System.out.println("Second: " + second);
        System.out.println("First instant: "
                + first.toInstant());
        System.out.println("Second instant: "
                + second.toInstant());

        boolean rejectedGap = false;
        try {
            ZonedDateTime.ofStrict(
                    gap, ZoneOffset.ofHours(1), berlin);
        } catch (DateTimeException ex) {
            rejectedGap = true;
        }
        System.out.println("Strict gap rejected: "
                + rejectedGap);
    }
}
```

Run:

```bash
javac --release 17 DstGapOverlapDemo.java
java DstGapOverlapDemo
```

**Stdout:**

```text
Gap offsets: []
Gap atZone: 2024-03-31T03:30+02:00[Europe/Berlin]
Overlap offsets: [+02:00, +01:00]
First: 2024-10-27T02:30+02:00[Europe/Berlin]
Second: 2024-10-27T02:30+01:00[Europe/Berlin]
First instant: 2024-10-27T00:30:00Z
Second instant: 2024-10-27T01:30:00Z
Strict gap rejected: true
```

**Explanation:** For a gap, `getValidOffsets` is empty and `atZone` shifts to 03:30. For an overlap, `getValidOffsets` has two elements; the two resolutions differ by one hour in `Instant`. `ofStrict` validates a local/offset/zone tuple against zone rules without silently shifting times.

If you need **03:00** as the start of valid time after the gap, use `rules.getTransition(gap).getDateTimeAfter()` (after confirming it is a gap and the transition is non-null), then construct a `ZonedDateTime` for the new local time. Never assume `atZone` represents every policy.

## 12. Transition at Start of Day: atStartOfDay Means "Earliest Valid Time"

`LocalDate.atStartOfDay(ZoneId)` is designed to return the **earliest valid time** in that zone for that date. It **does not guarantee returning 00:00 of the input date itself** if a zone transition eliminates midnight or skips an entire calendar date.

Historical example in `Pacific/Apia`: this region skipped local date **2011-12-30** when changing time zones, so:

```java
LocalDate requested = LocalDate.of(2011, 12, 30);
ZonedDateTime resolved = requested.atStartOfDay(
        ZoneId.of("Pacific/Apia"));
```

This is a method-body snippet; with a tzdb containing this historical transition, the result is:

```text
2011-12-31T00:00+14:00[Pacific/Apia]
```

**Why does it matter?** If user data requests **a specific local calendar day**, do not assume `atStartOfDay(zone)` always falls within that same date. For booking schedules and delivery dates, you need domain choices when a date is skipped.

This is a rare edge case yet a valuable proof that **you cannot deduce time zones by adding 24 hours or assuming every local date always has a midnight**. That does not mean Samoa skips Dec 30 every year today.

## 13. Designing Month-End Schedules, Recurring Schedules, and Timeouts

Several requirements look similar yet calculate differently:

### 13.1. "Generate Invoices at the End of Every Month"

Pick an **anchor cycle** `YearMonth`, and for each `i`:

```java
LocalDate dueDate = baseMonth
        .plusMonths(i)
        .atEndOfMonth();
```

This is a method-body snippet where `baseMonth` is a `YearMonth` and `i` is the month offset from the anchor cycle. **Never** run `current = current.plusMonths(1)` from the prior month's end date, as it will drift after February.

### 13.2. "Expires One Month After Signing Date"

`start.plusMonths(1)` is a direct calendar rule usually suitable when the contract allows **clamping nonexistent days**. Still specify clearly whether expiration boundaries are start/end inclusive or exclusive, and what time-of-day cutoff applies.

### 13.3. "A Daily Recurring Event at 09:00 in a Specific Location"

Store **local recurrence + region `ZoneId`**, converting to `ZonedDateTime` for each day per gap/overlap policy. `Duration.ofDays(1)` from an `Instant` keeps 24-hour spacing yet **does not guarantee 09:00 local time** after a DST shift.

### 13.4. "Token Expires Exactly 24 Hours After Issuance"

Use `Instant issuedAt` and `issuedAt.plus(Duration.ofHours(24))`. Do not use `Period.ofDays(1)` and the server's time zone when the requirement is exactly 86,400 seconds.

### 13.5. "Interval Between Two Occurred Transactions"

Use `Duration.between(startInstant, endInstant)`, not wall-clock hours. During an overlap, identical local `02:30` times can still represent two instants an hour apart.

### 13.6. "Last Day of the Month in a Region Undergoing a Clock Transition"

Compute `YearMonth.atEndOfMonth()` for the **date**, then use `LocalDate.atTime(...)` together with `ZoneRules` to resolve the **time**. Do not assume `LocalTime.MAX` or 23:59:59 always exists in every zone/day when timezone rules transition; for DB query intervals, a cleaner model is **`[startOfDay, startOfNextDay)`** resolved in the zone, while checking for skipped dates.

## 14. Testing Date Ranges as [start, end) Instead of Using 23:59:59

For timestamped data, a **half-open** interval design is practical:

```text
[startInclusive, endExclusive)
```

Example retrieving all transactions on 2024-03-31 in Berlin:

```java
ZoneId zone = ZoneId.of("Europe/Berlin");
LocalDate day = LocalDate.of(2024, 3, 31);

Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1)
        .atStartOfDay(zone)
        .toInstant();
```

This is a method-body snippet importing `LocalDate`, `ZoneId`, and `Instant`. Because that day has spring DST, `[start, end)` is **23 real hours long**, not 24, yet still aligns cleanly with the **local calendar day** boundaries in that zone.

**Do not construct `end` via `start.plus(Duration.ofDays(1))`** when intending a full *local day* across DST. That shifts the boundary an hour into the next day or misses an hour depending on the transition. For skipped dates like `Pacific/Apia` in 2011, handle empty intervals and verify requirement semantics.

The half-open pattern also avoids nano/millisecond precision assumptions around `"23:59:59.999..."`, and works cleanly with timestamp indexes:

```text
timestamp >= startInstant
AND timestamp < endInstant
```

This is **illustrative query pseudocode**, not standalone Java or complete SQL lacking table names and parameter bindings. It expresses the boundary semantics cleanly.

## 15. Testing Independently of Real Time and Default Time Zone

**Avoid:** calling `LocalDate.now()` in unit tests and expecting a fixed output. Today's date depends on the system `Clock` and default zone. Similarly, calling `ZoneId.systemDefault()` and asserting Berlin DST will fail on machines in other time zones.

**Prefer:**

```java
LocalDate fixedDate = LocalDate.of(2024, 2, 29);
ZoneId fixedZone = ZoneId.of("Europe/Berlin");
```

This is a method-body snippet. For production logic needing "today" while staying testable, inject `Clock`:

```java
Clock fixedClock = Clock.fixed(
        Instant.parse("2024-03-30T11:00:00Z"),
        ZoneId.of("Europe/Berlin"));

LocalDate testToday = LocalDate.now(fixedClock);
```

This is a method-body snippet importing `Clock`, `Instant`, `ZoneId`, and `LocalDate`. This timestamp corresponds to Berlin 12:00 on 2024-03-30; `testToday` is `2024-03-30`. Still, **DST tests must verify zone rules and chosen transition dates**, not merely pin `Instant` to an arbitrary hour.

In production code spanning multiple tzdb versions, verify environment versions or plan to recompute future schedules. For 2024 Berlin milestones that have already occurred, results in current tzdb versions provide a solid baseline for exercises.

## 16. Automated Java 17+ Test Suite: End-of-Month, Leap Years, and DST

Create file **`DateTimeBoundaryChecks.java`**. The `check` helper throws `AssertionError` directly, so it does not depend on whether the JVM runs with `-ea`:

```java
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.MonthDay;
import java.time.Period;
import java.time.Year;
import java.time.YearMonth;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.zone.ZoneRules;
import java.time.temporal.ChronoUnit;

public class DateTimeBoundaryChecks {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        LocalDate jan31 = LocalDate.of(2024, 1, 31);

        check(jan31.plusMonths(1)
                .equals(LocalDate.of(2024, 2, 29)),
                "Jan31 -> Feb29");
        check(jan31.plusMonths(2)
                .equals(LocalDate.of(2024, 3, 31)),
                "Jan31 -> Mar31");
        check(jan31.plusMonths(1).plusMonths(1)
                .equals(LocalDate.of(2024, 3, 29)),
                "chained month rollover");
        check(YearMonth.of(2024, 2)
                .atEndOfMonth()
                .equals(LocalDate.of(2024, 2, 29)),
                "end of leap February");
        System.out.println("Month ends: PASS");

        check(Year.isLeap(2024) && !Year.isLeap(2023),
                "ordinary leap years");
        check(Year.isLeap(2000) && !Year.isLeap(1900),
                "century leap years");
        check(!MonthDay.of(2, 29).isValidYear(2023),
                "invalid anniversary year");

        boolean invalidDayRejected = false;
        try {
            LocalDate.of(2023, 2, 29);
        } catch (DateTimeException ex) {
            invalidDayRejected = true;
        }
        check(invalidDayRejected, "invalid day accepted");
        System.out.println("Leap years: PASS");

        LocalDate feb29 = LocalDate.of(2024, 2, 29);
        check(Period.between(jan31, feb29)
                .equals(Period.ofDays(29)),
                "Period.between end-of-month");
        check(ChronoUnit.DAYS.between(jan31, feb29)
                == 29, "calendar day distance");
        System.out.println("Period vs days: PASS");

        ZoneId berlin = ZoneId.of("Europe/Berlin");
        ZonedDateTime spring = ZonedDateTime.of(
                2024, 3, 30, 12, 0, 0, 0, berlin);
        ZonedDateTime springTomorrow =
                spring.plus(Period.ofDays(1));
        check(Duration.between(
                spring.toInstant(),
                springTomorrow.toInstant()
        ).toHours() == 23, "spring elapsed hours");
        check(spring.plus(Duration.ofDays(1))
                .getHour() == 13, "spring + exact 24h");

        ZonedDateTime fall = ZonedDateTime.of(
                2024, 10, 26, 12, 0, 0, 0, berlin);
        ZonedDateTime fallTomorrow =
                fall.plus(Period.ofDays(1));
        check(Duration.between(
                fall.toInstant(),
                fallTomorrow.toInstant()
        ).toHours() == 25, "fall elapsed hours");
        check(fall.plus(Duration.ofDays(1))
                .getHour() == 11, "fall + exact 24h");
        System.out.println("23h/25h DST: PASS");

        ZoneRules rules = berlin.getRules();
        LocalDateTime gap = LocalDateTime.of(
                2024, 3, 31, 2, 30);
        LocalDateTime overlap = LocalDateTime.of(
                2024, 10, 27, 2, 30);

        check(rules.getValidOffsets(gap).isEmpty(),
                "gap not recognized");
        check(rules.getValidOffsets(overlap).size() == 2,
                "overlap not recognized");
        check(gap.atZone(berlin).getHour() == 3,
                "gap not shifted");
        ZonedDateTime first = overlap.atZone(berlin);
        ZonedDateTime second =
                first.withLaterOffsetAtOverlap();
        check(Duration.between(
                first.toInstant(),
                second.toInstant()
        ).toHours() == 1, "overlap instants differ");
        System.out.println("Gap/overlap: PASS");

        LocalDate day = LocalDate.of(2024, 3, 31);
        Instant start = day.atStartOfDay(berlin)
                .toInstant();
        Instant end = day.plusDays(1)
                .atStartOfDay(berlin).toInstant();
        check(Duration.between(start, end).toHours()
                == 23, "spring day bounds");
        System.out.println("Local day bounds: PASS");

        System.out.println("All checks: PASS");
    }
}
```

Run:

```bash
javac --release 17 DateTimeBoundaryChecks.java
java DateTimeBoundaryChecks
```

**Stdout:**

```text
Month ends: PASS
Leap years: PASS
Period vs days: PASS
23h/25h DST: PASS
Gap/overlap: PASS
Local day bounds: PASS
All checks: PASS
```

The test suite deliberately covers **31-day month-ends**, **century leap years**, **`P29D` instead of `P1M`**, **23/25-hour DST days**, **gaps/overlaps**, and **local day boundaries**. It does not attempt to benchmark speed or depend on actual runtime wall-clock dates.

**Limitations:** A fixed set of cases does not prove every calendar input is correct. Add tests for each region, tzdb version, recurring schedule requirement, holiday rule, and user-data handling policy that your product actually supports.

## 17. Extended Testing Strategy: Properties and Case Tables

Beyond example-based tests, design **invariants (properties)** and test across datasets:

### 17.1. Checking Exact Month-Ends

Across many years and all 12 months, `YearMonth.atEndOfMonth()` must:

- Have `getDayOfMonth() == yearMonth.lengthOfMonth()`.
- Have `getMonthValue() == yearMonth.getMonthValue()`.
- Have `getYear() == yearMonth.getYear()`.
- Adding one day enters the **1st of the following month** when still within supported bounds.

Test years `1899, 1900, 1999, 2000, 2023, 2024, 2100, 2400` to cover both leap and non-leap century years. Avoid automatically adding a day past `YearMonth.MAX`, which can throw out-of-range exceptions.

### 17.2. Testing Round-Trips Without Over-Strong Assumptions

For mid-month dates that aren't clamped, `plusMonths(1).minusMonths(1)` generally restores the date; for days 29/30/31 at month-ends, it is **not** guaranteed. Tests must reflect that limit rather than asserting a false universal property.

Likewise, `plusYears(1).minusYears(1)` does not restore Feb 29 when the intermediate year is non-leap. If the domain must retain "month-end" across years, store the **end-of-month rule** itself rather than trying to recover lost days.

### 17.3. Testing DST in Both Directions

For spring and autumn, test:

- `getValidOffsets` returns 0/1/2 offsets matching gap/normal/overlap.
- `atZone` shifts gaps per contract; `ofStrict` can reject nonexistent times.
- In overlaps, two valid offsets yield two distinct `Instant`s; policy selects earlier/later or requires explicit choice.
- `Duration.between(instants)` reflects **actual elapsed duration**.
- `Period.ofDays(1)` and `Duration.ofDays(1)` can yield different local times.
- Start/end of day in a zone are not always 24 hours apart.
- Converting zones to display an event uses `withZoneSameInstant`, not `withZoneSameLocal`.

### 17.4. Testing Independently of Default Clock

Use `Clock.fixed` or `LocalDate.of` in unit tests; pass `ZoneId` as a parameter. Never let tests rely on `ZoneId.systemDefault()` or execution date. When generating randomized test data, use a reproducible seed and explicitly include rare cases (Feb 29, 30/31, transition days).

### 17.5. Testing Exceptions

- `LocalDate.of(2023, 2, 29)` must be rejected.
- `MonthDay.of(2, 30)` is invalid (no year has February 30).
- `YearMonth.of(2024, 13)` must be rejected.
- If `ZonedDateTime.ofStrict` receives an invalid offset for local/zone, it must reject it.
- If additions exceed `LocalDate`/`Instant` limits, the API throws an exception; never expect wrap-around.
- If an interval ends before it starts, verify whether the domain permits or forbids negative durations.

Never "heal" invalid input by silently picking the nearest valid date unless **business rules** authorize it.

## 18. Common Mistakes to Avoid

1. **Confusing `Period.ofDays(1)` with `Duration.ofDays(1)`:** the former is a calendar day, the latter is exactly 24 hours.
2. **Using `Duration.ofDays(30)` as one month:** month lengths can be 28, 29, 30, or 31 days.
3. **Using `Period.ofMonths(1).getDays()` to find days in a month:** `getDays` is the days field, not total days.
4. **Assuming `Period.normalized` turns 30 days into one month:** `normalized` only normalizes years/months.
5. **Assuming `Jan31.plusMonths(1).plusMonths(1)` always equals `Jan31.plusMonths(2)`:** month-end clamping causes divergence.
6. **Chaining from the previous cutoff date to build an always-month-end schedule:** dates drift onto 28/29.
7. **Assuming `April30.plusMonths(1)` automatically jumps to May 31:** it stays on day 30 when valid.
8. **Confusing `MonthDay.atYear` with `LocalDate.of` on invalid Feb 29:** one adjusts, the other rejects.
9. **Thinking every year divisible by 100 is a leap year:** 1900 is not leap, 2000 is leap.
10. **Assuming adding one year then subtracting it always restores the original date:** Feb 29 can clamp to Feb 28.
11. **Using `Period.between` assuming a fixed number of seconds:** months/years have no common second length.
12. **Using `Duration.between(LocalDateTime, LocalDateTime)` to measure elapsed time across DST:** local times have no offsets.
13. **Using `Duration.between` with two `LocalDate`s expecting calendar days:** pick `ChronoUnit.DAYS.between`.
14. **Treating `ZonedDateTime.plusDays(1)` as exact 24 hours:** it can be 23 or 25 across DST.
15. **Treating `Instant.plus(Duration.ofDays(1))` as "same local time tomorrow":** it can shift by an hour.
16. **Thinking `LocalDateTime.atZone` throws an error on a gap:** by default it shifts forward.
17. **Thinking overlap has only one instant because the clock shows the same 02:30:** there are two offsets.
18. **Using `ZoneRules.getOffset(local)` to verify unique local time:** use `getValidOffsets(local)`.
19. **Hardcoding one-hour gaps:** transition lengths depend on zone and date.
20. **Storing only local time without zone/offset for auditing:** cannot distinguish the two occurrences in an overlap.
21. **Using `23:59:59` as the end of all daily transactions:** drops finer sub-second data; use half-open intervals ending at start-of-next-day.
22. **Calling `atStartOfDay(zone)` assuming the result must be midnight on the input date:** start-of-day can be skipped or shifted.
23. **Reading server default timezone in unit tests with fixed expectations:** tests cease to be portable.
24. **Replacing a regional `ZoneId` with a fixed `ZoneOffset` for recurring schedules:** fails to reflect future transition rules.
25. **Checking only that two sequential/parallel paths give equal outputs:** both can be wrong without independent expected values.
26. **Assuming historical transition rules stay fixed forever:** tzdb changes when national laws change.
27. **Using `LocalDateTime.now()` to generate transition test cases:** fails to reliably hit gaps/overlaps.
28. **Turning date-invalid exceptions into auto-fixed dates without notifying users:** loses original user intent.
29. **Assuming every local calendar day is 86,400 seconds:** wrong at clock shifts and skipped dates.
30. **Confusing calendar dates and UTC instants in DB storage/queries:** establish explicit zone boundaries.

## 19. Checklist Before Finishing a Date-Time Feature

Answer each in turn:

1. Does the domain need a **calendar date**, a **monthly cycle**, or an **exact-seconds duration**?
2. When adding one month to days 29/30/31, what is the month-end clamping policy?
3. For "always month-end" schedules, did you use `YearMonth.atEndOfMonth()` or an equivalent rule rather than chaining from prior dates?
4. If Feb 29 birthdays/anniversaries occur, how are non-leap years handled?
5. Does the test suite include 1900, 2000, 2023, and 2024 to verify leap-year rules?
6. Is `Period.between` mistakenly treated anywhere as a fixed `Duration`?
7. When measuring elapsed time, have points been converted to `Instant`?
8. Have `Duration.ofDays(1)` and `Period.ofDays(1)` been verified on 23/25-hour DST days?
9. For user-entered local times, have gaps/overlaps and product policies been addressed?
10. Are regional `ZoneId`s stored for appointments/recurring schedules instead of only current offsets?
11. Are daily ranges explicitly `[start, end)` to avoid 23:59:59 bugs?
12. Do tests use fixed dates and explicit time zones, avoiding server defaults?
13. If tzdb updates, are future bookings recomputed and users notified appropriately?
14. Are returned values compared using `equals`/`toInstant()` matching calendar vs. instant semantics?
15. Have invalid-date exceptions and domain boundary limits been tested?

## 20. Review Questions

1. Why can `Period.ofDays(1)` and `Duration.ofDays(1)` yield two different times when applied to `ZonedDateTime`?
2. What date does `2024-01-31.plusMonths(1)` produce? What about `plusMonths(1).plusMonths(1)`? Why does `plusMonths(2)` differ?
3. To generate invoices on the **last day of every month**, should you derive the date from `YearMonth` or add to the previous cycle's `LocalDate`?
4. What are `Year.isLeap(1900)` and `Year.isLeap(2000)`?
5. Do `LocalDate.of(2023, 2, 29)` and `MonthDay.of(2, 29).atYear(2023)` behave identically?
6. What does `Period.between(2024-01-31, 2024-02-29)` return? Is it `P1M`?
7. Can `Duration.between` on two `LocalDateTime`s a local day apart detect 23/25 hours across DST?
8. For Berlin spring 2024, how many hours is `ZonedDateTime.plus(Period.ofDays(1))` from the original `Instant` when starting at Mar 30 12:00?
9. For Berlin autumn 2024, how many hours is that same operation from the original `Instant`?
10. Which time does `LocalDateTime.of(2024, 3, 31, 2, 30).atZone(Berlin)` choose? Why?
11. Why does local `2024-10-27T02:30` in Berlin correspond to two `Instant`s?
12. When filtering data for all of 2024-03-31 in Berlin, why is `[startOfDay, startOfNextDay)` better than `"end = start + 24h"`?
13. Does `LocalDate.of(2011, 12, 30).atStartOfDay(Pacific/Apia)` guarantee staying within Dec 30?
14. Should data for a recurring 09:00 schedule in a city keep a regional `ZoneId` or just an offset?
15. To validate bad input such as `2023-02-29`, should you expect `LocalDate.of` to throw or clamp?

**Suggested answers:** (1) `Period` follows the local calendar whereas `Duration` is exactly 24 hours. (2) `2024-02-29`; `2024-03-29`; adding two months directly yields `2024-03-31` because day 31 isn't lost in an intermediate step. (3) `YearMonth.atEndOfMonth`. (4) `false` and `true`. (5) No: `LocalDate.of` throws, while `MonthDay.atYear` clamps to Feb 28. (6) `P29D`, not `P1M`. (7) No, it does not reflect offsets; use `Instant`. (8) 23 hours. (9) 25 hours. (10) `03:30` because `02:30` is in a gap and is shifted forward by one hour. (11) It has both `+02` and `+01` offsets, corresponding to two distinct `Instant`s. (12) The local day is 23 hours long in the example; `start + 24h` skews the boundary. (13) No; that date was skipped, so the earliest valid time is Dec 31. (14) A regional `ZoneId` to carry time-varying rules. (15) Throw `DateTimeException`.

**Conclusion:** Proper testing of time intervals must verify **both calendar semantics and elapsed-time semantics**, not just ordinary-day outputs. For **month-ends**, test clamped month addition and guard against drift in recurring schedules; for **leap years**, test Feb 29, century years, and create-vs-adjust behavior; for **clock transitions**, test 23/25-hour days, gaps/overlaps, offsets/Instants, scheduling policies, and zoned day boundaries. `Period`, `Duration`, `LocalDate`, `YearMonth`, and `ZonedDateTime` all remain current Java APIs—choose based on business intent first, then use independent expectations and boundary tests to safeguard correctness.

## Official Java Documentation — Current APIs

- `Period` — years/months/days intervals, differing from `Duration` across DST: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Period.html
- `Duration` — seconds/nanoseconds intervals, 1 day equals exact 24 hours: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html
- `LocalDate` — `plusMonths`, `plusYears`, `atStartOfDay(zone)`, and calendar arithmetic: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html
- `YearMonth` — `lengthOfMonth`, `atEndOfMonth`, and generating monthly cycles: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/YearMonth.html
- `Year` and `MonthDay` — leap-year checks, `isValidYear`, `atYear`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Year.html and https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/MonthDay.html
- `ZonedDateTime` — zoned time, adding days/hours, and DST handling: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html
- `ZoneRules` — checking valid offsets, gaps, and overlaps: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html
- `Instant` and `ZoneId` — real points in time and region IDs: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html and https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html
- `ChronoUnit` and `TemporalAdjusters` — computing days, months, and month-end adjustments: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoUnit.html and https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalAdjusters.html
