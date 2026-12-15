# TemporalAdjuster, TemporalAdjusters, and Calendar Adjustments in Java

## 1. Problem Statement and Goals

In real-world applications, many time rules are not "add exactly N days": getting the **last day of the month**, **next Monday**, **last Friday of the month**, **first working day after a holiday**, or **meeting time according to a local calendar**. These are operations with calendar semantics, not simply measuring seconds on a timeline.

Since Java 8, the **java.time.temporal** package provides the **TemporalAdjuster** mechanism and the **TemporalAdjusters** factory class to encapsulate date-time adjustment rules. These APIs **remain actively supported** in modern JDKs and are well-suited to replace manual day-addition/subtraction logic that easily breaks across month boundaries, leap years, or daylight saving transitions.

After this lesson, you will be able to:

1. Distinguish **Temporal**, **TemporalAccessor**, **TemporalAdjuster**, and **TemporalAdjusters**.
2. Understand the **temporal.with(adjuster)** call and the contract of **adjustInto(Temporal)**.
3. Use standard adjusters: **firstDayOfMonth**, **lastDayOfMonth**, **firstDayOfNextMonth**, **firstDayOfYear**, **lastDayOfYear**, **firstDayOfNextYear**.
4. Use **next**, **nextOrSame**, **previous**, **previousOrSame**, **firstInMonth**, **lastInMonth**, and **dayOfWeekInMonth** in the right scenarios.
5. Recognize the difference between calendar-date adjustment and adding a **Duration**.
6. Write custom adjusters using **TemporalAdjusters.ofDateAdjuster** or by directly implementing the **TemporalAdjuster** interface.
7. Design "working day" rules covering weekends, configured holidays, and **strictly next** vs. **or same** semantics.
8. Handle calendar adjustments on LocalDate, LocalDateTime, and ZonedDateTime; understand the limitations of dateless types like LocalTime and Instant.
9. Avoid errors caused by **DST gaps/overlaps**, system time zones, and recurring schedules across multiple regions.
10. Verify calendar rules using **Clock.fixed** and Java 17 programs with deterministic stdout.

**Version Note / Special Note:** The TemporalAdjuster, TemporalAdjusters, LocalDate, LocalDateTime, ZonedDateTime, Clock, ZoneId, and ChronoField APIs are all current Java Time APIs; do not use legacy date-time approaches. The seven standalone examples below compile and run on **JDK 17+**.

## 2. Why Calendar Adjustment Differs from Adding Days

Consider two requirements:

- "In 7 days" can use LocalDate.plusDays(7) when the meaning is **7 calendar days**.
- "Next Monday" needs to find a date with **DayOfWeek.MONDAY**, not a fixed number of days from every starting date.
- "Last day of the month" must know the month's length: February 2024 has 29 days, while a common year has 28.
- "Next working day" requires weekend rules and the company's holiday calendar; adding one day is not enough if today is Friday.
- "24 elapsed hours from now" is adding a **Duration** to an Instant; it should not be modeled as changing a calendar date in a ZoneId with DST.

TemporalAdjuster represents a **strategy for transforming a temporal object according to a calendar rule**. It separates the rule from calling code, gives the behavior a clear name, and makes it reusable and testable at boundary dates.

~~~java
// Code snippet; requires importing java.time.* and java.time.temporal.*.
LocalDate date = LocalDate.of(2024, 2, 15);
LocalDate last = date.with(TemporalAdjusters.lastDayOfMonth());
// last = 2024-02-29; date remains 2024-02-15.
~~~

Here the **with(adjuster)** method does not mutate the original date. LocalDate is immutable; the result is a new date object.

## 3. Four Concepts: TemporalAccessor, Temporal, TemporalAdjuster, TemporalAdjusters

| Concept | Role | Examples |
|---|---|---|
| **TemporalAccessor** | Allows querying temporal fields, such as day of month; itself does not commit to modifying fields | LocalDate, Instant, MonthDay |
| **Temporal** | Extends query capability to adjust fields or add/subtract temporal units | LocalDate, LocalDateTime, ZonedDateTime, LocalTime, Instant |
| **TemporalAdjuster** | Strategy interface: takes a Temporal and returns an adjusted Temporal | Valid lambda or custom implementing class |
| **TemporalAdjusters** | Utility class providing factory methods for standard adjusters | lastDayOfMonth(), next(MONDAY) |

Key distinction: **TemporalAdjuster** is an *interface*, whereas **TemporalAdjusters** (ending in s) is a class containing static factory methods. There is no method on the TemporalAdjusters class to transform a date directly without creating an adjuster or using the adjuster it returns.

~~~java
// Code snippet; requires importing java.time.temporal.TemporalAdjuster.
TemporalAdjuster endOfMonth = TemporalAdjusters.lastDayOfMonth();
LocalDate adjusted = date.with(endOfMonth);
~~~

Although LocalDate and several Java Time types also implement TemporalAdjuster, in this lesson the common idiom is **passing an adjuster rule into the Temporal's with method**.

### Recommended Syntax

The TemporalAdjuster Javadoc describes two semantically equivalent ways:

~~~java
// Code snippet; temporal is a Temporal and adjuster is a TemporalAdjuster.
Temporal result1 = adjuster.adjustInto(temporal);
Temporal result2 = temporal.with(adjuster);
~~~

**temporal.with(adjuster)** is generally recommended because it reads naturally: "take temporal and apply this rule". When the variable has static type LocalDate, LocalDateTime, or ZonedDateTime, the corresponding with method typically returns the **same static type**, which is convenient for chaining.

### Important Contract of adjustInto

A contract-compliant TemporalAdjuster must:

1. Accept a non-null Temporal and apply the documented rule accurately.
2. **Not mutate the input directly**; return an adjusted result.
3. Return a Temporal with the **same observable type** as the input.
4. Be safe for concurrent invocation across multiple threads; logic must be thread-safe.
5. Clearly state its supported scope: some adjusters only apply to types with date fields (such as LocalDate), not every Temporal.
6. Handle/throw DateTimeException if adjustment is impossible and ArithmeticException on numeric overflow.

Standard adjusters from TemporalAdjusters are **immutable** per the Javadoc. For custom adjusters, use immutable state and avoid mutable shared state or unnecessary I/O inside date calculations.

## 4. Frequently Used Standard Factories

| TemporalAdjusters Method | Result in ISO Date | Use Case |
|---|---|---|
| **firstDayOfMonth()** | Day 1 of the current month | Monthly reporting period |
| **lastDayOfMonth()** | Last day of the current month | Month-end close, monthly deadline |
| **firstDayOfNextMonth()** | Day 1 of the following month | Next period boundary |
| **firstDayOfYear()** | Jan 1 of the current year | Start of year |
| **lastDayOfYear()** | Dec 31 of the current year | End of year |
| **firstDayOfNextYear()** | Jan 1 of the following year | Next annual cycle |
| **firstInMonth(day)** | First occurrence of that weekday in the month | First Monday of month |
| **lastInMonth(day)** | Last occurrence of that weekday in the month | Last Friday of month |
| **dayOfWeekInMonth(n, day)** | The n-th occurrence by ordinal rule | Second Tuesday of month |
| **next(day)** | Next occurrence **strictly after** the base date | Next Monday |
| **nextOrSame(day)** | Base date if matching; otherwise next occurrence | Do not postpone deadline if already on that weekday |
| **previous(day)** | Nearest occurrence **strictly before** the base date | Previous Friday |
| **previousOrSame(day)** | Base date if matching; otherwise previous occurrence | Weekday no later than base date |
| **ofDateAdjuster(operator)** | Uses UnaryOperator<LocalDate> to build an adjuster | Custom business-day rule |

The DayOfWeek argument is the **MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, SATURDAY, SUNDAY** enum in java.time, not a locale-dependent day number. The ISO DayOfWeek convention sets Monday=1, Sunday=7; when handling market-specific weeks, do not assume "Sunday is always a non-working day" for every business.

### Start and End of Month/Year Factories

For LocalDate **2024-02-15**:

~~~text
firstDayOfMonth       -> 2024-02-01
lastDayOfMonth        -> 2024-02-29
firstDayOfNextMonth   -> 2024-03-01
firstDayOfYear        -> 2024-01-01
lastDayOfYear         -> 2024-12-31
firstDayOfNextYear    -> 2025-01-01
~~~

These factories are accurate because they rely on the supported chronology's month/year length rules, rather than adding or subtracting a fixed 28, 30, or 365 days.

## 5. Complete Example 1 — Start and End of Month and Year

Create file **BuiltInAdjustersDemo.java**:

~~~java
import java.time.*;
import java.time.temporal.TemporalAdjusters;

public class BuiltInAdjustersDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2024, 2, 15);
        System.out.println("base=" + date);
        System.out.println("firstMonth=" + date.with(TemporalAdjusters.firstDayOfMonth()));
        System.out.println("lastMonth=" + date.with(TemporalAdjusters.lastDayOfMonth()));
        System.out.println("firstNextMonth=" + date.with(TemporalAdjusters.firstDayOfNextMonth()));
        System.out.println("firstYear=" + date.with(TemporalAdjusters.firstDayOfYear()));
        System.out.println("lastYear=" + date.with(TemporalAdjusters.lastDayOfYear()));
        System.out.println("firstNextYear=" + date.with(TemporalAdjusters.firstDayOfNextYear()));
        LocalDateTime meeting = LocalDateTime.of(2024, 2, 15, 16, 45);
        System.out.println("dateTimeLastMonth="
                + meeting.with(TemporalAdjusters.lastDayOfMonth()));
        System.out.println("original=" + date);
    }
}
~~~

Compile/run with JDK 17 or later:

~~~text
javac --release 17 BuiltInAdjustersDemo.java
java BuiltInAdjustersDemo
~~~

Exact stdout:

~~~text
base=2024-02-15
firstMonth=2024-02-01
lastMonth=2024-02-29
firstNextMonth=2024-03-01
firstYear=2024-01-01
lastYear=2024-12-31
firstNextYear=2025-01-01
dateTimeLastMonth=2024-02-29T16:45
original=2024-02-15
~~~

**Analysis:**

- 2024 is a leap year, so the end of February is day 29.
- firstDayOfNextMonth transitions cleanly to 2024-03-01 without manually computing the month's day count.
- lastDayOfYear returns Dec 31, while firstDayOfNextYear returns 2025-01-01.
- When applying lastDayOfMonth to LocalDateTime, the **16:45 time part is preserved**, and only date fields change per the rule.
- The original LocalDate remains Feb 15 because it is immutable; discarding the return value of with will not update date.

### Comparison with with(field, value)

Direct operations can still make sense in some cases:

~~~java
// Code snippet; LocalDate date already exists.
LocalDate first = date.withDayOfMonth(1);
LocalDate last = date.with(TemporalAdjusters.lastDayOfMonth());
~~~

first can be written concisely as withDayOfMonth(1), whereas lastDayOfMonth expresses intent clearly and respects month lengths automatically. Do not write withDayOfMonth(31) for every month, as shorter months will throw DateTimeException or fail validity.

## 6. next vs. nextOrSame: Off by a Week Because of OrSame

The four weekday-adjusting factories have a crucial distinction:

- **next(day)** always finds a matching date **after** the base date. If the base date is already the target weekday, it advances **7 days**.
- **nextOrSame(day)** keeps the base date if it already matches; otherwise, it advances to the next occurrence.
- **previous(day)** always finds a matching date **before** the base date. If it already matches, it goes back **7 days**.
- **previousOrSame(day)** keeps the base date if it matches; otherwise, it goes back to the previous occurrence.

For example, starting from Friday **2024-05-17**, looking for FRIDAY:

~~~text
next(FRIDAY)           -> 2024-05-24
nextOrSame(FRIDAY)     -> 2024-05-17
previous(FRIDAY)       -> 2024-05-10
previousOrSame(FRIDAY) -> 2024-05-17
~~~

Business requirements must distinguish "**the next Friday after this date**" from "**the nearest Friday not earlier than this date**". Picking the wrong one shifts a report schedule by a week or delays a payment.

### DayOfWeek Itself Is a TemporalAdjuster, but Differs from next

~~~java
// Code snippet.
LocalDate friday = LocalDate.of(2024, 5, 17);
LocalDate sameWeekMonday = friday.with(DayOfWeek.MONDAY);
LocalDate nextMonday = friday.with(TemporalAdjusters.next(DayOfWeek.MONDAY));
~~~

sameWeekMonday is **2024-05-13**, while nextMonday is **2024-05-20**. Calling with(DayOfWeek.MONDAY) effectively sets the day-of-week field to MONDAY within the same ISO week, **not** finding the next Monday. Reading the method semantics carefully avoids adjusting in the wrong direction.

## 7. Complete Example 2 — Weekday Adjustments

Create file **WeekdayAdjustersDemo.java**:

~~~java
import java.time.*;
import java.time.temporal.TemporalAdjusters;
import static java.time.DayOfWeek.*;

public class WeekdayAdjustersDemo {
    public static void main(String[] args) {
        LocalDate friday = LocalDate.of(2024, 5, 17);
        System.out.println("base=" + friday);
        System.out.println("nextFri=" + friday.with(TemporalAdjusters.next(FRIDAY)));
        System.out.println("nextOrSameFri="
                + friday.with(TemporalAdjusters.nextOrSame(FRIDAY)));
        System.out.println("previousFri="
                + friday.with(TemporalAdjusters.previous(FRIDAY)));
        System.out.println("previousOrSameFri="
                + friday.with(TemporalAdjusters.previousOrSame(FRIDAY)));
        System.out.println("nextMon=" + friday.with(TemporalAdjusters.next(MONDAY)));
        System.out.println("setMonday=" + friday.with(MONDAY));
        System.out.println("firstMondayMay="
                + friday.with(TemporalAdjusters.firstInMonth(MONDAY)));
        System.out.println("lastMondayMay="
                + friday.with(TemporalAdjusters.lastInMonth(MONDAY)));
    }
}
~~~

Run:

~~~text
javac --release 17 WeekdayAdjustersDemo.java
java WeekdayAdjustersDemo
~~~

Stdout:

~~~text
base=2024-05-17
nextFri=2024-05-24
nextOrSameFri=2024-05-17
previousFri=2024-05-10
previousOrSameFri=2024-05-17
nextMon=2024-05-20
setMonday=2024-05-13
firstMondayMay=2024-05-06
lastMondayMay=2024-05-27
~~~

**Applications:**

- Meeting scheduled **after today**, never on the same day: next.
- Deadline on Friday **today or later**, not moved if today is Friday: nextOrSame.
- Getting a weekday within the **same ISO week**: use DayOfWeek directly if that is genuinely the intended semantics.
- First/last Monday of a month: firstInMonth/lastInMonth rather than next, because next depends on the starting date.

## 8. firstInMonth, lastInMonth, and dayOfWeekInMonth

Many business rules take the form "second Tuesday of the month" or "last Friday of the month". TemporalAdjusters provides three main tools:

- **firstInMonth(day)**: first occurrence of that weekday in the month.
- **lastInMonth(day)**: last occurrence of that weekday in the month.
- **dayOfWeekInMonth(ordinal, day)**: occurrence by ordinal position.

For **dayOfWeekInMonth**:

| ordinal | Basic Meaning |
|---:|---|
| 1 | First occurrence from the start of the month |
| 2 | Second occurrence from the start of the month |
| 3 | Third occurrence from the start of the month |
| 4 | Fourth occurrence from the start of the month |
| -1 | Last occurrence of that weekday in the month |
| -2 | Second-to-last occurrence |
| 0 | Special case: last occurrence of that weekday in the **previous month** |
| 5 or large positive number | May **overflow into the next month** if the month lacks enough occurrences |
| Negative number with large magnitude | May **underflow into the previous month** |

**Important:** dayOfWeekInMonth does not require every result to stay within the **original month**. The Javadoc permits ordinal 0 and ordinals exceeding the actual count; it is not a validator enforcing "the N-th weekday must belong to the current month".

For example, May 2024 has four Tuesdays: **07, 14, 21, 28**. Calling dayOfWeekInMonth(5,TUESDAY) yields **2024-06-04**, not an exception. If the business rule demands "the fifth Tuesday *within* the month, or else error", you must **check the month** after adjusting.

### firstInMonth and lastInMonth Differ from next

From May 15, next(TUESDAY) is May 21, whereas firstInMonth(TUESDAY) is May 7. firstInMonth does not require the returned date to be after the base date; it finds the position within the **month of the base date**. The method name reflects the frame of reference used.

## 9. Complete Example 3 — N-th Weekday in Month

Create file **OrdinalWeekdayDemo.java**:

~~~java
import java.time.*;
import java.time.temporal.TemporalAdjusters;
import static java.time.DayOfWeek.*;

public class OrdinalWeekdayDemo {
    public static void main(String[] args) {
        LocalDate base = LocalDate.of(2024, 5, 15);
        System.out.println("firstTue="
                + base.with(TemporalAdjusters.dayOfWeekInMonth(1, TUESDAY)));
        System.out.println("secondTue="
                + base.with(TemporalAdjusters.dayOfWeekInMonth(2, TUESDAY)));
        System.out.println("lastTue="
                + base.with(TemporalAdjusters.dayOfWeekInMonth(-1, TUESDAY)));
        System.out.println("previousMonthTue="
                + base.with(TemporalAdjusters.dayOfWeekInMonth(0, TUESDAY)));
        System.out.println("fifthTue="
                + base.with(TemporalAdjusters.dayOfWeekInMonth(5, TUESDAY)));
        System.out.println("lastFri="
                + base.with(TemporalAdjusters.dayOfWeekInMonth(-1, FRIDAY)));
        System.out.println("secondLastFri="
                + base.with(TemporalAdjusters.dayOfWeekInMonth(-2, FRIDAY)));
    }
}
~~~

Run:

~~~text
javac --release 17 OrdinalWeekdayDemo.java
java OrdinalWeekdayDemo
~~~

Stdout:

~~~text
firstTue=2024-05-07
secondTue=2024-05-14
lastTue=2024-05-28
previousMonthTue=2024-04-30
fifthTue=2024-06-04
lastFri=2024-05-31
secondLastFri=2024-05-24
~~~

The easiest pitfall is **ordinal=0** and **ordinal=5**. Per the API, both are valid calculations, yet they can step outside the original month. If a user selects "N-th occurrence **in this month**", add a check:

~~~java
// Code snippet; parameters month, ordinal, weekday are provided by business logic.
LocalDate candidate = month.atDay(1).with(
        TemporalAdjusters.dayOfWeekInMonth(ordinal, weekday));
if (!YearMonth.from(candidate).equals(month)) {
    throw new IllegalArgumentException("Nth weekday is not within the month");
}
~~~

This condition turns the **mathematical rule of the adjuster** into a business rule that **cannot cross out of the month**.

## 10. TemporalAdjusters.ofDateAdjuster — Extending with UnaryOperator<LocalDate>

Standard adjusters do not include a built-in rule for "skip Saturdays, Sundays, and company-specified holidays". To encapsulate a date transformation, use:

~~~java
// Code snippet:
TemporalAdjuster rule =
        TemporalAdjusters.ofDateAdjuster(date -> date.plusDays(1));
~~~

The factory takes a **UnaryOperator<LocalDate>**, i.e., a function taking a LocalDate and returning a LocalDate. It uses LocalDate as its logic domain and then adjusts the input temporal via the corresponding mechanism. Thus it applies cleanly to LocalDate and LocalDateTime; the time-of-day portion can be preserved when only the date changes.

### Defining "Working Day" Semantics Accurately

You need to decide:

- Is the company's workweek Monday–Friday or a different shift schedule?
- Are there holidays by country, province/city, organization, or employee group?
- Can a holiday shift or be observed on a substitute day?
- Is **next business day** a working day strictly **after** the current date or can it be **the current date itself**?
- When the base date is Friday and Monday is a holiday, must the system pick Tuesday or keep Monday?
- Is there an intraday cut-off time, e.g., orders after 16:00 are not processed same-day?
- Which time zone defines the working day, and are there shifts crossing midnight?

There is no single **business day** concept built into core Java Time. TemporalAdjusters.ofDateAdjuster lets you execute **application-defined** rules; the JDK itself does not ship holiday calendars for individual organizations.

### Pure Logic, Without Implicitly Reading System Time

A good adjuster computes a date strictly from the **input date and immutable configuration**. If a lambda calls LocalDate.now() internally or accesses unsynchronized mutable data, tests become hard to reproduce and rules can shift between calls. Pass Clock or holiday schedules into a service constructor/config at the system boundary, and use that data to construct explicit rules.

## 11. Complete Example 4 — Next Business Day with Holidays

In the following program, **2024-09-02** is declared as an **illustrative holiday in configuration**. It serves as sample input for the example, not a claim that every organization observes a holiday on that date.

Create file **NextBusinessDayDemo.java**:

~~~java
import java.time.*;
import java.time.temporal.*;
import java.util.Set;

public class NextBusinessDayDemo {
    private static final Set<LocalDate> HOLIDAYS =
            Set.of(LocalDate.of(2024, 9, 2));

    private static boolean isNonWorkingDay(LocalDate date) {
        DayOfWeek day = date.getDayOfWeek();
        return day == DayOfWeek.SATURDAY
                || day == DayOfWeek.SUNDAY
                || HOLIDAYS.contains(date);
    }

    public static void main(String[] args) {
        TemporalAdjuster nextBusinessDay = TemporalAdjusters.ofDateAdjuster(
                date -> {
                    LocalDate candidate = date.plusDays(1);
                    while (isNonWorkingDay(candidate)) {
                        candidate = candidate.plusDays(1);
                    }
                    return candidate;
                });
        TemporalAdjuster businessDayOrSame = TemporalAdjusters.ofDateAdjuster(
                date -> {
                    LocalDate candidate = date;
                    while (isNonWorkingDay(candidate)) {
                        candidate = candidate.plusDays(1);
                    }
                    return candidate;
                });

        LocalDate friday = LocalDate.of(2024, 8, 30);
        LocalDate saturday = LocalDate.of(2024, 8, 31);
        LocalDate tuesday = LocalDate.of(2024, 9, 3);
        LocalDateTime deadline = friday.atTime(17, 30);

        System.out.println("friday.next=" + friday.with(nextBusinessDay));
        System.out.println("saturday.next=" + saturday.with(nextBusinessDay));
        System.out.println("friday.orSame=" + friday.with(businessDayOrSame));
        System.out.println("tuesday.orSame=" + tuesday.with(businessDayOrSame));
        System.out.println("deadline.next="
                + deadline.with(nextBusinessDay));
        System.out.println("original=" + friday);
    }
}
~~~

Run:

~~~text
javac --release 17 NextBusinessDayDemo.java
java NextBusinessDayDemo
~~~

Stdout:

~~~text
friday.next=2024-09-03
saturday.next=2024-09-03
friday.orSame=2024-08-30
tuesday.orSame=2024-09-03
deadline.next=2024-09-03T17:30
original=2024-08-30
~~~

**Interpretation:**

1. From Friday Aug 30, the strictly-next rule tries Saturday, skips Saturday and Sunday, skips the configured holiday Sep 02, and selects Tuesday Sep 03.
2. From Saturday Aug 31, the strictly-next result is also Sep 03.
3. OrSame keeps Friday because it is a working day and not in the holiday set.
4. OrSame also keeps Sep 03 because it is a working day.
5. LocalDateTime 17:30 remains 17:30 after changing the date through the adjuster. **Changing the date and changing the time are separate business operations**.
6. The input LocalDate is not mutated.

**Production warning:** The holiday set in this example is a **fixed Set** for demonstration. Real systems must consult an official holiday calendar per region/market and have policies for observed/compensatory holidays, shift schedules, special working days, time zones, missing data, effective-date changes, and loop bounds. Never assume Saturday/Sunday are non-working days for every business.

## 12. Implementing the TemporalAdjuster Interface Directly for Greater Control

TemporalAdjusters.ofDateAdjuster is a good fit for simple LocalDate rules. When you need a named domain class whose constructor accepts configuration and enforces its own contract, you can **implements TemporalAdjuster**:

~~~java
// Illustrative snippet; requires importing java.time.temporal.Temporal.
class MyAdjuster implements TemporalAdjuster {
    @Override
    public Temporal adjustInto(Temporal input) {
        // Return a Temporal with the same observable type, without mutating input.
        return input;
    }
}
~~~

For ISO-date-based adjustments, one implementation pattern is:

1. Extract the date via **LocalDate.from(input)**.
2. Compute the new date using LocalDate methods and standard TemporalAdjusters.
3. Apply the new date via **input.with(ChronoField.EPOCH_DAY, candidate.toEpochDay())**.
4. Return that result; do not mutate input.

This preserves the time-of-day portion for temporal types that can update EPOCH_DAY, such as LocalDateTime; however, **not every Temporal supports EPOCH_DAY**. Passing LocalTime or Instant directly may raise DateTimeException/UnsupportedTemporalTypeException. You must document the adjuster's supported input types, or expose an API taking only LocalDate if that is the real domain.

### Observable Type, Immutability, and Thread-Safety

A TemporalAdjuster must return an object of the **same observable type** as the input per its contract. Returning a LocalDate when given a LocalDateTime violates the contract; returning input.with(EPOCH_DAY,...) generally preserves the type for classes supporting that field.

Application-defined mutable classes can implement Temporal, yet an adjuster must still obey the contract **not to mutate input**. Do not mutate state stored on the adjuster across invocations; an adjuster may be shared across multiple threads.

## 13. Complete Example 5 — Adjuster Class Finding the Last Weekday (Mon–Fri) of the Month

This is an example of **last weekday of month**, excluding only Saturday and Sunday, **without checking public holidays**. If the business needs the last *business* day with holidays, a holiday calendar must be added to the rule.

Create file **LastBusinessDayDemo.java**:

~~~java
import java.time.*;
import java.time.temporal.*;

public class LastBusinessDayDemo {
    private static boolean weekend(LocalDate d) {
        return d.getDayOfWeek() == DayOfWeek.SATURDAY
                || d.getDayOfWeek() == DayOfWeek.SUNDAY;
    }

    static final class LastWeekdayOfMonth implements TemporalAdjuster {
        @Override
        public Temporal adjustInto(Temporal input) {
            LocalDate date = LocalDate.from(input);
            LocalDate candidate = date.with(TemporalAdjusters.lastDayOfMonth());
            while (weekend(candidate)) {
                candidate = candidate.minusDays(1);
            }
            return input.with(ChronoField.EPOCH_DAY, candidate.toEpochDay());
        }
    }

    public static void main(String[] args) {
        TemporalAdjuster adjuster = new LastWeekdayOfMonth();

        LocalDate march = LocalDate.of(2024, 3, 12);
        LocalDate april = LocalDate.of(2024, 4, 12);
        LocalDate feb = LocalDate.of(2024, 2, 12);
        LocalDateTime meeting = march.atTime(9, 45);

        System.out.println("march=" + march.with(adjuster));
        System.out.println("april=" + april.with(adjuster));
        System.out.println("leapFeb=" + feb.with(adjuster));
        System.out.println("meeting=" + meeting.with(adjuster));
    }
}
~~~

Run:

~~~text
javac --release 17 LastBusinessDayDemo.java
java LastBusinessDayDemo
~~~

Stdout:

~~~text
march=2024-03-29
april=2024-04-30
leapFeb=2024-02-29
meeting=2024-03-29T09:45
~~~

**Month-by-month explanation:**

- March 2024 ends on Sunday Mar 31, so the last weekday is Friday Mar 29.
- April 2024 ends on Tuesday Apr 30, so no backward shift is needed.
- February 2024 ends on Thursday Feb 29 due to the leap year.
- LocalDateTime moves from Mar 12 09:45 to Mar 29 09:45, preserving the time part.

This demonstrates implementing **TemporalAdjuster.adjustInto**, returning the result via EPOCH_DAY on the input Temporal itself. Temporal types that do not support date fields are out of scope; do not use this class directly on Instant, LocalTime, or a different chronology without verifying the contract.

### Do You Always Need a Custom Class Instead of ofDateAdjuster?

Not always. You can use TemporalAdjusters.ofDateAdjuster for equivalent logic, especially when adjusting only LocalDate. A dedicated class is useful when you want a clear rule name, constructor injection for CalendarPolicy/holidays, input validation, unit testing, and DI. Pick the clearest approach rather than writing a class solely to replace a short lambda.

## 14. Adjustments on LocalDateTime and ZonedDateTime

Adjusters like lastDayOfMonth or next(MONDAY) primarily modify **date fields**, so on LocalDateTime they can preserve **hour/minute/second/nano**. For example:

~~~java
// Code snippet:
LocalDateTime local = LocalDateTime.of(2024, 2, 15, 9, 30);
LocalDateTime monthEnd = local.with(
        TemporalAdjusters.lastDayOfMonth());
// 2024-02-29T09:30
~~~

However, on ZonedDateTime, **keeping the same local clock time** does not necessarily preserve the same elapsed interval. When shifting dates across a DST transition night, the offset can change and a LocalDateTime may **not exist** or may **occur twice** under ZoneId rules.

### Why Is a Calendar Day Not Always 24 Hours?

Paris had a DST transition on 2024-03-31:

~~~text
2024-03-30 12:00 +01:00   -> 2024-03-30T11:00:00Z
2024-03-31 12:00 +02:00   -> 2024-03-31T10:00:00Z

Advancing one day on the local clock:
elapsed time = 23 hours, not 24 hours.
~~~

If you call **ZonedDateTime.with(TemporalAdjusters.next(SUNDAY))** from Saturday noon Mar 30, it moves to Sunday noon Mar 31, yet the distance between the two Instants is **23 hours**. This is a calendar adjustment, distinct from **instant.plus(Duration.ofHours(24))**.

### DST Gap: Nonexistent Local Time

In Europe/Paris on 2024-03-31, clocks jump from roughly 02:00 to 03:00. **2024-03-31T02:30** is a LocalDateTime with valid fields, yet it has no valid offset in that ZoneId. When calling atZone, Java defaults to adjusting forward to **03:30+02:00**. For critical appointments, do not shift silently without a policy; use ZoneRules.getValidOffsets and decide whether to reject, prompt the user, or shift per policy.

### DST Overlap: Local Time Occurs Twice

When clocks fall back, a local time can correspond to two offsets/Instants. A **date-shifting** adjuster does not automatically resolve every business rule regarding the earlier vs. later occurrence of an appointment. For overlaps, you can choose the earlier or later offset per policy, or use strict APIs to validate.

**General rule:** If the business needs "next Monday at 09:00 in Paris", compute the **LocalDate** by calendar rules first, combine with LocalTime, and then attach ZoneId with DST handling. If the business needs "exactly 24 hours from now", use **Instant + Duration**.

## 15. Clock Only Helps Choose Today's Date; Adjusters Do Not Replace Clock

TemporalAdjusters provides **rule-based date shifting logic**; it does not determine **what date today is** or in which time zone. When you need to start from the current date, obtain today from an explicitly passed **Clock** and **ZoneId**:

~~~java
// Code snippet:
Clock fixed = Clock.fixed(
        Instant.parse("2024-03-30T10:00:00Z"),
        ZoneId.of("Europe/Paris"));
LocalDate today = LocalDate.now(fixed);
LocalDate nextMonday = today.with(
        TemporalAdjusters.next(DayOfWeek.MONDAY));
~~~

Clock.fixed enables deterministic tests, unlike Clock.systemUTC which fixes only the zone to UTC while still advancing in real time. In production, inject Clock and business ZoneId to avoid depending on the server's time zone. Then apply adjusters to LocalDate; real scheduling also requires **time of day**, **ZoneRules**, holiday calendars, and transaction policies.

## 16. Complete Example 6 — Clock, DST Gap, and Weekly Schedule

Create file **CalendarDstAndClockDemo.java**:

~~~java
import java.time.*;
import java.time.temporal.TemporalAdjusters;

public class CalendarDstAndClockDemo {
    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");
        Clock clock = Clock.fixed(
                Instant.parse("2024-03-30T10:00:00Z"), paris);
        LocalDate today = LocalDate.now(clock);
        LocalDate sunday = today.with(
                TemporalAdjusters.next(DayOfWeek.SUNDAY));
        LocalDate monday = today.with(
                TemporalAdjusters.next(DayOfWeek.MONDAY));

        LocalDateTime nonexistentLocal = sunday.atTime(2, 30);
        ZonedDateTime resolved = nonexistentLocal.atZone(paris);
        ZonedDateTime mondayMeeting = monday.atTime(9, 0).atZone(paris);

        ZonedDateTime saturdayNoon =
                today.atTime(12, 0).atZone(paris);
        ZonedDateTime sundayNoon = saturdayNoon.with(
                TemporalAdjusters.next(DayOfWeek.SUNDAY));

        System.out.println("today=" + today);
        System.out.println("nextSunday=" + sunday);
        System.out.println("gapOffsets="
                + paris.getRules().getValidOffsets(nonexistentLocal));
        System.out.println("gapResolved=" + resolved);
        System.out.println("nextMondayMeeting=" + mondayMeeting);
        System.out.println("nextMondayInstant=" + mondayMeeting.toInstant());
        System.out.println("calendarDayHours="
                + Duration.between(
                        saturdayNoon.toInstant(),
                        sundayNoon.toInstant()).toHours());
    }
}
~~~

Run:

~~~text
javac --release 17 CalendarDstAndClockDemo.java
java CalendarDstAndClockDemo
~~~

Stdout:

~~~text
today=2024-03-30
nextSunday=2024-03-31
gapOffsets=[]
gapResolved=2024-03-31T03:30+02:00[Europe/Paris]
nextMondayMeeting=2024-04-01T09:00+02:00[Europe/Paris]
nextMondayInstant=2024-04-01T07:00:00Z
calendarDayHours=23
~~~

**Reading the output:**

1. Clock.fixed fixes the instant on 2024-03-30 in the Paris zone, so LocalDate.now(clock) is 2024-03-30.
2. TemporalAdjusters.next(SUNDAY) selects 2024-03-31.
3. 02:30 on that day falls inside a DST gap, so getValidOffsets is empty; atZone defaults to shifting to 03:30.
4. Next Monday is 2024-04-01, and the 09:00 Paris meeting has Instant **07:00Z**.
5. Saturday noon to Sunday noon is one calendar day yet only **23 elapsed hours**.

**Note:** This demo uses Europe/Paris 2024 historical rules; future DST laws can change when tzdb/JDK is updated. Never hardcode offsets +01/+02 across all years.

## 17. Not Every Temporal Supports Calendar-Date Adjusters

The **Temporal** interface name does not promise every field exists. For example:

- **LocalDate** has day, month, and year fields; suitable for lastDayOfMonth.
- **LocalDateTime** has date and time fields; lastDayOfMonth changes the date and keeps the time.
- **ZonedDateTime** has local date/time plus offset/zone; adjusting can encounter DST rules.
- **LocalTime** only has hour/minute/second; it has no DAY_OF_MONTH.
- **Instant** is a timeline point; it does not contain a regional day-of-month to apply lastDayOfMonth directly.

Some adjusters will throw DateTimeException or UnsupportedTemporalTypeException when the temporal lacks a required field. **UnsupportedTemporalTypeException** is a subclass of DateTimeException.

If you start with an Instant and want the end of the month in a market zone:

~~~java
// Code snippet:
Instant event = Instant.parse("2024-02-15T10:00:00Z");
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant result = event.atZone(businessZone)
        .with(TemporalAdjusters.lastDayOfMonth())
        .toInstant();
~~~

This adjusts the **local date** in businessZone and converts back to an Instant. It **differs** from shifting Instant to month-end by adding a fixed number of seconds. If you need an end-of-day deadline, besides the date adjuster you must also select a **cutoff time** and handle DST per policy.

### Never Blindly Cast the Result

The **TemporalAdjuster.adjustInto** interface method returns Temporal; a compliant adjuster must return the **same observable type** as the input. In custom classes, do not cast LocalDate to LocalDateTime just thinking "having a date is enough". Apply the adjustment via input.with(...), return the exact type, and test all temporal types the adjuster declares it supports.

## 18. Complete Example 7 — Supported Temporal Types

Create file **TypeSafetyDemo.java**:

~~~java
import java.time.*;
import java.time.temporal.*;

public class TypeSafetyDemo {
    public static void main(String[] args) {
        LocalDateTime input = LocalDateTime.of(2024, 2, 15, 14, 25);
        TemporalAdjuster monthEnd = TemporalAdjusters.lastDayOfMonth();

        System.out.println("dateTime=" + input.with(monthEnd));
        System.out.println("sameLocalTime="
                + input.toLocalTime().equals(input.with(monthEnd).toLocalTime()));

        try {
            LocalTime.of(10, 0).with(monthEnd);
        } catch (DateTimeException expected) {
            System.out.println("localTime=DateTimeException");
        }

        Instant instant = Instant.parse("2024-02-15T10:00:00Z");
        ZonedDateTime utc = instant.atZone(ZoneOffset.UTC);
        System.out.println("instantAdjusted="
                + utc.with(monthEnd).toInstant());
        System.out.println("original=" + instant);
    }
}
~~~

Run:

~~~text
javac --release 17 TypeSafetyDemo.java
java TypeSafetyDemo
~~~

Stdout:

~~~text
dateTime=2024-02-29T14:25
sameLocalTime=true
localTime=DateTimeException
instantAdjusted=2024-02-29T10:00:00Z
original=2024-02-15T10:00:00Z
~~~

**Explanation:**

- With LocalDateTime, the date adjusts to Feb 29 while LocalTime 14:25 remains unchanged.
- With LocalTime, date fields are unsupported and a DateTimeException is thrown.
- With Instant, the example converts to a ZonedDateTime first, adjusts, and converts back to Instant; original remains unchanged.

## 19. Choosing the Right API by Real-World Scenario

| Requirement | Approach |
|---|---|
| Last day of month for a LocalDate | date.with(lastDayOfMonth()) |
| Start of next month's reporting period | date.with(firstDayOfNextMonth()) |
| Monday after the current date | date.with(next(MONDAY)) |
| Monday today or after today | date.with(nextOrSame(MONDAY)) |
| Last Friday of the month | date.with(lastInMonth(FRIDAY)) |
| Second Tuesday of the month | date.with(dayOfWeekInMonth(2,TUESDAY)) |
| N-th weekday guaranteed within the month | dayOfWeekInMonth then **validate YearMonth** |
| Next business day | Custom adjuster using work schedule and holiday calendar |
| End of month on LocalDateTime | with(lastDayOfMonth()), preserving LocalTime |
| End of month in market ZoneId from Instant | atZone -> adjust date/time -> toInstant |
| Deadline exactly 48 hours later | Instant.plus(Duration.ofHours(48)), **do not use calendar adjuster** |
| Weekly recurring meeting in a DST zone | Compute LocalDate by rule -> pick LocalTime -> resolve ZoneRules |
| Unit tests for schedules starting from today | Inject Clock.fixed and business ZoneId |

### A Calendar Date Can Contain Multiple Deadline Points

"Until **the end of the month**" still does not identify a unique Instant unless you specify:

- End of the month in **which time zone**?
- Is the deadline **through the end of the last day** or **the start of the first day of next month**?
- Does the system use **inclusive** or **exclusive** bounds?
- Are there cutoff hours and business/banking holiday calendars?

For time-range queries, it is usually convenient to use a **half-open interval**: from the start of the first day of the month (inclusive) to the start of the first day of the next month (exclusive), computed in the business ZoneId and then converted to Instant. Do not use "23:59:59.999" as month-end if the database stores nanoseconds, as events occurring after .999 in the final second may be missed.

## 20. Combining TemporalAdjuster with YearMonth and Monthly Calendars

**YearMonth** is ideal for representing a year-month period like 2024-02 without attaching a day. When the last day of the month is needed, it provides the expressive **atEndOfMonth()**:

~~~java
// Code snippet:
YearMonth period = YearMonth.of(2024, 2);
LocalDate end = period.atEndOfMonth();
// 2024-02-29
~~~

If you already have a LocalDate, date.with(lastDayOfMonth()) is readable. If business data only has a **month** without a day, start from YearMonth and create a LocalDate only when boundaries are needed to avoid inventing a dummy day.

Because TemporalAdjuster accepts Temporal, you should not call with(adjuster) on arbitrary TemporalAccessor types that do not support adjustment. Choose APIs with **matching data fields** rather than casting.

### Computing Days in Month and Leap Days

~~~java
// Code snippet:
LocalDate date = LocalDate.of(2024, 2, 15);
int length = date.lengthOfMonth();    // 29
LocalDate end = date.with(TemporalAdjusters.lastDayOfMonth());
~~~

lastDayOfMonth already handles leap years according to the chronology. Do not write ad-hoc if (year % 4...) checks, because full leap-year rules and chronology ranges are handled by Java Time.

## 21. Common Mistakes and How to Fix Them

### 21.1. Thinking nextOrSame Is Identical to next

If today already matches the desired DayOfWeek, nextOrSame returns **today**, whereas next advances **7 days**. Clarify whether the requirement means "after" or "today or after".

### 21.2. Confusing with(DayOfWeek.MONDAY) with next(MONDAY)

with(MONDAY) sets the weekday within the **current week**, which may move backward into the past; next(MONDAY) finds the Monday strictly after the base date.

### 21.3. Assuming ordinal=5 Always Falls Inside the Month

dayOfWeekInMonth(5,TUESDAY) can spill over into the next month. Validate YearMonth if the domain restricts it to the same month.

### 21.4. Assuming ordinal=0 Is a Valid Day Inside the Month

The Javadoc allows ordinal=0 and returns the corresponding occurrence **prior to the base month**, not a 0-th occurrence within the same month.

### 21.5. Adding 30 Days to Find the Start of Next Month

Months are 28, 29, 30, or 31 days long. Use firstDayOfNextMonth or YearMonth.plusMonths(1).atDay(1) depending on your input type.

### 21.6. Using lastDayOfMonth Alone to Define an Instant Month-End Cutoff

lastDayOfMonth picks only the **date**. You must still specify cutoff time, ZoneId, and inclusive/exclusive convention. Do not blindly treat 23:59:59.999 as the final boundary for nanosecond-precision databases.

### 21.7. Using a Business-Day Adjuster Without a Holiday Calendar

Skipping Saturday/Sunday is only a weekend adjuster. Public holidays depend on country, organization, and observed-holiday rules; design a proper configuration source.

### 21.8. Forgetting to Distinguish Strictly Next vs. Or Same for Business Days

If today is already a working day, "the working day after today" differs from "today or the next working day". One OrSame distinction impacts SLAs and deadlines.

### 21.9. Computing Today from the Server's Default Time Zone

LocalDate.now() uses the default zone. The server may run in UTC while users are in Vietnam or Paris. Use LocalDate.now(clock) with a Clock configured to the business ZoneId.

### 21.10. Adjusting ZonedDateTime While Assuming Every Day Has 24 Hours

Across DST, a calendar day can be 23 or 25 elapsed hours. Use Instant/Duration for absolute durations, and calendar rules for selecting dates.

### 21.11. Assuming Every Valid LocalDateTime Maps to an Instant

During a DST gap, a local time may not exist; during an overlap, it can map to two Instants. Check ZoneRules and resolver policies when precise scheduling is required.

### 21.12. Applying Calendar Adjusters Directly to Instant or LocalTime

Instant does not store zoned date fields; LocalTime has no date. Convert to an appropriate LocalDate/ZonedDateTime before applying the adjuster.

### 21.13. Custom Adjuster Mutating Input or Returning the Wrong Observable Type

adjustInto must not mutate input and must return a Temporal of the same observable type; returning LocalDate from a LocalDateTime input violates the contract.

### 21.14. Placing Mutable State Inside Shared Adjusters

Adjusters can be called concurrently and must be thread-safe. Use immutable state, read-only holiday calendars, or versioned snapshots, with no unsynchronized shared counters.

### 21.15. Writing Unbounded Loops Against Bad Calendar Data

If configuration says "no working days at all" or holidays are unbounded, a loop searching for the next working day can run infinitely or overflow date bounds. Validate configuration and enforce a business loop limit when a source could mark every day as a holiday.

### 21.16. Adding Unnecessary Side Effects Inside Adjusters

An adjuster should be a predictable transformation. Avoid sending emails, updating databases, or making network calls in adjustInto; separate calendar calculation from I/O tasks to simplify testing and avoid repeated side effects on retries.

### 21.17. Forgetting That Next Month Can Cross into a New Year

firstDayOfNextMonth from December must advance to **Jan 01 of the next year**, never month=13 or unchecked day increments.

### 21.18. Assuming Every Chronology Is ISO Without Checking

TemporalAdjuster can receive temporals from other chronologies. Standard adjusters are generally designed for multiple calendars, whereas custom adjusters using **LocalDate.from** assume an ISO projection; if supporting non-ISO calendars is required, document and test separately.

## 22. Guidelines for Designing High-Quality Custom Adjusters

1. **Name rules precisely:** NextBusinessDay differs from BusinessDayOrSame; LastWeekdayOfMonth differs from LastBusinessDayOfMonth if holidays are not considered.
2. **Declare the input domain:** Only LocalDate, or also LocalDateTime/ZonedDateTime? Are non-ISO chronologies supported?
3. **Define inclusivity:** Is the base date itself allowed as the result?
4. **Specify calendar rules:** Which holidays? What authoritative source? When configuration changes, recalculate or keep locked schedules?
5. **Handle boundaries:** Leap years, 28/29/30/31-day months, year-end, DST gap/overlap, consecutive non-working days.
6. **Stay immutable and thread-safe:** Avoid shared mutable state; return a new temporal without modifying input.
7. **Test invariants:** Result has expected weekday, satisfies policy, never moves backward when "next" is requested, stays within month if required by domain.
8. **Control exceptions:** If input lacks fields or exceeds bounds, let/convert DateTimeException per contract rather than silently substituting a wrong date.
9. **Never silently pull Clock.systemDefaultZone:** Accept Clock and ZoneId as explicit dependencies when "today" is needed.
10. **Separate scheduling from execution:** Adjusters compute dates; schedulers/transactions execute actual jobs with proper retry/idempotency.

### Invariants Worth Testing

For next(MONDAY), verify:

~~~text
result.getDayOfWeek() == MONDAY
result.isAfter(input)
1 <= DAYS.between(input, result) <= 7
~~~

For nextOrSame(MONDAY), replace isAfter with **not before** (input equal to result is valid); the difference can range from 0 to 6 days. For lastDayOfMonth, result shares the same **YearMonth** as input, and result.getDayOfMonth() == result.lengthOfMonth() in ISO.

For last weekday of month, the result must fall in the base month, be MONDAY..FRIDAY, and every subsequent day through month-end must be Saturday or Sunday. For business days with holidays, an invariant must also ensure the returned date is not in the holiday set.

## 23. Self-Check Exercises

**Q1.** How do TemporalAdjuster and TemporalAdjusters differ?

*Answer:* TemporalAdjuster is the strategy interface with adjustInto; TemporalAdjusters is the utility class providing factory methods that return adjusters.

**Q2.** Should you use temporal.with(adjuster) or adjuster.adjustInto(temporal)?

*Answer:* Both are semantically equivalent; the Javadoc recommends with because it is easier to read.

**Q3.** From 2024-02-15, what date does lastDayOfMonth return?

*Answer:* 2024-02-29 because it is a leap year.

**Q4.** Today is Friday; does next(FRIDAY) return today?

*Answer:* No. It returns the Friday 7 days later; nextOrSame is the one that keeps today.

**Q5.** Why does friday.with(DayOfWeek.MONDAY) differ from friday.with(next(MONDAY))?

*Answer:* The first sets Monday within the same ISO week, which can move backward; the second finds the next Monday strictly after the base date.

**Q6.** Can dayOfWeekInMonth(5,TUESDAY) return a date in the next month?

*Answer:* Yes. The Javadoc allows ordinals beyond the number of occurrences in the month; validate yourself if the domain disallows it.

**Q7.** What does ordinal=0 mean?

*Answer:* It denotes the corresponding occurrence immediately **before the start of the month**, such as the last Tuesday of the previous month.

**Q8.** What function type does ofDateAdjuster accept?

*Answer:* UnaryOperator<LocalDate>, taking a LocalDate and returning a LocalDate.

**Q9.** Why is LocalTime.with(lastDayOfMonth()) unsuitable?

*Answer:* LocalTime has no day-of-month field; it may throw DateTimeException.

**Q10.** Should you use Instant.with(lastDayOfMonth()) to get the end of the month in Vietnam?

*Answer:* Not directly. Convert Instant to ZonedDateTime with the business ZoneId, adjust the date, then decide cutoff time and convert back to Instant.

**Q11.** Is moving a ZonedDateTime from noon Mar 30 to noon Mar 31, 2024 in Paris always 24 hours?

*Answer:* No, in 2024 it is 23 hours due to DST.

**Q12.** Why does an immutable holiday Set make an adjuster easier to test?

*Answer:* Logic depends solely on input and known configuration, avoiding races, unintended mutations, and varying results across calls.

**Q13.** How do firstInMonth(MONDAY) and next(MONDAY) differ?

*Answer:* firstInMonth gets the first Monday **of the input's month** (which may precede the input); next gets the first Monday **after the input**.

**Q14.** If a user requires the N-th weekday to lie within the same month, what must you check?

*Answer:* After dayOfWeekInMonth, compare the result's YearMonth with the input's YearMonth; if they differ, handle according to policy.

**Q15.** May a TemporalAdjuster mutate a mutable input?

*Answer:* No, the contract requires leaving input unmodified and returning a result of the same observable type; adjusters must also be thread-safe for concurrent calls.

## 24. Pre-Production Checklist

- Have you clarified "next" vs. "next or same" according to business rules?
- Have you separated **calendar date adjustments** from **absolute duration additions**?
- Did you select the right factory among lastDayOfMonth, firstDayOfNextMonth, firstInMonth, and lastInMonth?
- Did you handle ordinal 0/negative/overflow-month cases if using dayOfWeekInMonth?
- Do custom adjusters return a Temporal with the same observable type without mutating input?
- Do supported Temporal inputs contain all required date fields?
- Are weekends/holidays/cutoffs configured for the right market without hardcoded global assumptions?
- If recurring schedules involve DST, are gaps/overlaps validated and real ZoneIds used?
- Is Clock passed explicitly for "today" logic and tested with Clock.fixed?
- Are leap-year February, 30/31-day months, year-ends, and consecutive holidays tested?
- When snapshotting month-end deadlines, did you use `[start,nextStart)` boundaries and suitable precision?
- Does documentation clearly state inclusive/exclusive behavior and behavior when no valid day exists?

## Actively Maintained Official Oracle Javadocs

- Java SE 25 — **TemporalAdjuster**, adjustInto contract, same observable type, and thread safety: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/TemporalAdjuster.html
- Java SE 25 — **TemporalAdjusters**, all factories and dayOfWeekInMonth ordinal handling: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/TemporalAdjusters.html
- Java SE 25 — **Temporal**, the with(adjuster) method: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/Temporal.html
- Java SE 25 — **ChronoField**, including EPOCH_DAY: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/ChronoField.html
- Java SE 25 — **DayOfWeek**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/DayOfWeek.html
- Java SE 25 — **LocalDate**, adding/subtracting days and YearMonth: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html
- Java SE 25 — **YearMonth**, atEndOfMonth: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/YearMonth.html
- Java SE 25 — **ZonedDateTime**, ZoneRules and DST: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html
- Java SE 25 — **Clock**, testing time: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Clock.html

**Conclusion:** TemporalAdjuster encapsulates **rules for adjusting** a Temporal, while TemporalAdjusters provides standard rules for start/end of month, start/end of year, weekdays, and N-th weekdays in a month. Use temporal.with(adjuster) to express intent; when writing your own, preserve observable type, input immutability, and thread safety. Compute calendars with appropriate LocalDate/ZoneId/Clock values, avoid confusing calendar adjustments with Duration, and explicitly test cross-month ordinals, holidays, and DST.
