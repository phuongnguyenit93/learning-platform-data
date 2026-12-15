# Month, DayOfWeek, and Related Enums in java.time (Java 8+)

**Parent topic:** Local Date and Time. **Goal:** understand `java.time.Month`, `java.time.DayOfWeek`, and supporting enums such as `IsoEra`, `TextStyle`, `FormatStyle`, `ChronoField`, and `ChronoUnit`; apply them properly with `LocalDate`, `MonthDay`, `YearMonth`, `WeekFields`, and `TemporalAdjusters`; validate leap-day data, start/end of week, year-boundary weeks, locales, and business calendars.

The `Month` and `DayOfWeek` enums have been present since Java 8 and **remain current APIs**. The complete programs illustrate them in Java 17+ with fixed dates, without relying on current system time or machine time zones.

> **Key idea:** `Month.JANUARY.getValue() == 1`; `DayOfWeek.MONDAY.getValue() == 1`, `DayOfWeek.SUNDAY.getValue() == 7`. These are ISO standard values, **not** `ordinal()`. The enums express a **month** or **day of week** rather than a specific calendar date, and do not by themselves know holidays or "next Monday".

## 1. What Problem Do Month and DayOfWeek Solve?

In applications, a bare number `2` does not tell you whether it means February or Tuesday; a string `"Friday"` is prone to typos or language dependence. Enums provide a data type with a finite set of constants:

```java
Month month = Month.FEBRUARY;
DayOfWeek day = DayOfWeek.FRIDAY;
```

This is a **method-body snippet**; it requires importing `java.time.Month` and `java.time.DayOfWeek`. Both enums are immutable and safe to share across threads; they can be used in `switch`, `EnumSet`, `EnumMap`, or passed to other temporal APIs.

**Pay attention to three levels of data:**

- `Month`: month of the year, with no year or day. Example: `Month.FEBRUARY`.
- `DayOfWeek`: day of the week, carrying no specific calendar date. Example: `DayOfWeek.MONDAY`.
- `LocalDate`: **a complete date** in the ISO calendar, consisting of year–month–day. Example: `LocalDate.of(2024, 2, 29)`.

`LocalDate`, `LocalTime`, and `LocalDateTime` are immutable classes, **not enums**. `LocalDateTime` also contains no zone/offset, so it is insufficient by itself to represent a global instant.

### 1.1. ISO Month and Weekday Numbers

| Month | Value | Month | Value |
| --- | ---: | --- | ---: |
| `JANUARY` | 1 | `JULY` | 7 |
| `FEBRUARY` | 2 | `AUGUST` | 8 |
| `MARCH` | 3 | `SEPTEMBER` | 9 |
| `APRIL` | 4 | `OCTOBER` | 10 |
| `MAY` | 5 | `NOVEMBER` | 11 |
| `JUNE` | 6 | `DECEMBER` | 12 |

| DayOfWeek | ISO Value |
| --- | ---: |
| `MONDAY` | 1 |
| `TUESDAY` | 2 |
| `WEDNESDAY` | 3 |
| `THURSDAY` | 4 |
| `FRIDAY` | 5 |
| `SATURDAY` | 6 |
| `SUNDAY` | 7 |

This is the ISO-8601 ordering: **Monday = 1**, **Sunday = 7**. That rule does not change when you change the display locale. Some other systems, such as `java.util.Calendar` constants, number Sunday as 1; **never pass raw numbers across directly** without confirming the source's convention.

## 2. Constructing, Converting, and Validating Enums

Common `Month` methods:

```java
Month january = Month.of(1);               // JANUARY
Month february = Month.valueOf("FEBRUARY"); // FEBRUARY
int number = Month.DECEMBER.getValue();    // 12
Month fromDate = Month.from(
        LocalDate.of(2024, 2, 29));         // FEBRUARY
```

This is a **method-body snippet** importing `java.time.Month` and `LocalDate`. `Month.of(int)` accepts 1–12, whereas `Month.valueOf(String)` expects the **exact constant name**, case-sensitively. `Month.valueOf("february")` does not convert automatically to `FEBRUARY`; it throws `IllegalArgumentException`.

`DayOfWeek` works similarly:

```java
DayOfWeek monday = DayOfWeek.of(1); // MONDAY
DayOfWeek sunday = DayOfWeek.of(7); // SUNDAY
DayOfWeek fromDate = DayOfWeek.from(
        LocalDate.of(2024, 2, 29)); // THURSDAY
```

This is a method-body snippet. `DayOfWeek.of(0)` or `of(8)` throws `DateTimeException`; `Month.of(0)` and `Month.of(13)` likewise throw `DateTimeException`. `of` does **not** wrap out-of-range values; `plus`/`minus` are the methods that express cyclic shifting.

**Do not use `ordinal()` as the ISO number.** `JANUARY.ordinal() == 0` whereas `JANUARY.getValue() == 1`; `MONDAY.ordinal() == 0` whereas `MONDAY.getValue() == 1`. `ordinal()` belongs to the Enum mechanism and reflects 0-based declaration index; `getValue()` is the month/weekday numbering contract.

`Month.values()` returns an array containing all 12 constants in declaration order; `DayOfWeek.values()` returns all seven days. Both are useful for iteration, tests, and configuration, yet cannot check by themselves whether a specific date is valid in a given year.

## 3. Adding/Subtracting Months and Weekdays: Distinguish Enums from Real Dates

`Month.plus(long)` and `minus(long)` wrap in a 12-month cycle; `DayOfWeek.plus(long)` and `minus(long)` wrap in a 7-day cycle:

```java
Month m = Month.DECEMBER.plus(2);          // FEBRUARY
Month before = Month.JANUARY.minus(1);     // DECEMBER
DayOfWeek next = DayOfWeek.SUNDAY.plus(1); // MONDAY
DayOfWeek prev = DayOfWeek.MONDAY.minus(1); // SUNDAY
```

This is a method-body snippet. `Month.DECEMBER.plus(2)` **does not tell you what the new year is**; `DayOfWeek.SUNDAY.plus(1)` **does not return tomorrow's LocalDate**. The enum only shifts constants around a cycle.

To add **months to a date**, use `LocalDate.plusMonths`, because the calculation must also handle end-of-month clamping and year transitions:

```java
LocalDate result = LocalDate.of(2024, 1, 31)
        .plusMonths(1); // 2024-02-29
```

This snippet is placed inside a method. January 31 plus one month adjusts to February 29 in leap year 2024 under valid-date adjustment rules. In common year 2023, the corresponding result is `2023-02-28`. `Month.JANUARY.plus(1)` cannot produce this result because it holds neither year nor day.

## 4. Month: Day Count, Leap Years, First Day of Year, and Quarters

`Month` provides the following methods:

| Method | Meaning | Example |
| --- | --- | --- |
| `length(boolean leapYear)` | Number of days in the month per leap flag | `FEBRUARY.length(true) == 29` |
| `minLength()` | Shortest possible length of the month | `FEBRUARY.minLength() == 28` |
| `maxLength()` | Longest possible length of the month | `FEBRUARY.maxLength() == 29` |
| `firstDayOfYear(boolean leapYear)` | Day-of-year index of the 1st of the month from Jan 1 | `MARCH.firstDayOfYear(true) == 61` |
| `firstMonthOfQuarter()` | First calendar month of the current month's quarter | `MAY.firstMonthOfQuarter() == APRIL` |

**The `leapYear` flag must be supplied accurately by you.** `Month.FEBRUARY.length(true)` does not know the current year; it simply returns 29 for `true`. You can use `Year.isLeap(year)` or `Year.of(year).isLeap()` to check leap status in the ISO calendar.

Gregorian leap-year rule: divisible by 4, **except** divisible by 100 unless also divisible by 400. Example: **2024 and 2000 are leap years; 2023 and 1900 are not**.

When you have a **specific year**, `YearMonth` is usually preferable:

```java
YearMonth february = YearMonth.of(2024, Month.FEBRUARY);
int days = february.lengthOfMonth();     // 29
LocalDate last = february.atEndOfMonth(); // 2024-02-29
```

`YearMonth` is a **class**, not an enum. It stores both month and year, making it suitable for monthly invoices, reporting periods, closing periods, or computing end-of-month dates. Using only `Month.FEBRUARY` for a 2024 invoice loses the year information.

Calendar quarters consist of three months each: JANUARY–MARCH, APRIL–JUNE, JULY–SEPTEMBER, and OCTOBER–DECEMBER. `Month.firstMonthOfQuarter()` returns the first month of the quarter; a `LocalDate` can obtain the quarter number via `date.get(IsoFields.QUARTER_OF_YEAR)`. `IsoFields` is a **class containing fields**, not a `Quarter` enum. A company's **fiscal year** may follow rules different from calendar quarters, so do not assume this function covers all accounting needs.

## 5. Runnable Java 17+: Month and DayOfWeek Basics

Create file **`MonthAndDayOfWeekDemo.java`**:

```java
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.Month;
import java.time.MonthDay;
import java.time.Year;
import java.time.YearMonth;

public class MonthAndDayOfWeekDemo {
    public static void main(String[] args) {
        LocalDate leap = LocalDate.of(2024, 2, 29);

        System.out.println("Date: " + leap);
        System.out.println("Month: " + leap.getMonth()
                + " / " + leap.getMonthValue());
        System.out.println("Weekday: " + leap.getDayOfWeek()
                + " / " + leap.getDayOfWeek().getValue());

        System.out.println("February leap/common: "
                + Month.FEBRUARY.length(true) + "/"
                + Month.FEBRUARY.length(false));
        System.out.println("February min/max: "
                + Month.FEBRUARY.minLength() + "/"
                + Month.FEBRUARY.maxLength());
        System.out.println("March first day in leap year: "
                + Month.MARCH.firstDayOfYear(Year.isLeap(2024)));
        System.out.println("May quarter start: "
                + Month.MAY.firstMonthOfQuarter());

        System.out.println("December plus 2: "
                + Month.DECEMBER.plus(2));
        System.out.println("Sunday plus 1: "
                + DayOfWeek.SUNDAY.plus(1));
        System.out.println("Monday minus 1: "
                + DayOfWeek.MONDAY.minus(1));

        MonthDay anniversary = MonthDay.of(Month.FEBRUARY, 29);
        System.out.println("Leap Feb 29 valid: "
                + anniversary.isValidYear(2024));
        System.out.println("Common Feb 29 valid: "
                + anniversary.isValidYear(2023));
        System.out.println("YearMonth February days: "
                + YearMonth.of(2024, Month.FEBRUARY)
                        .lengthOfMonth());
    }
}
```

Compile and run:

```bash
javac --release 17 MonthAndDayOfWeekDemo.java
java MonthAndDayOfWeekDemo
```

**Stdout:**

```text
Date: 2024-02-29
Month: FEBRUARY / 2
Weekday: THURSDAY / 4
February leap/common: 29/28
February min/max: 28/29
March first day in leap year: 61
May quarter start: APRIL
December plus 2: FEBRUARY
Sunday plus 1: MONDAY
Monday minus 1: SUNDAY
Leap Feb 29 valid: true
Common Feb 29 valid: false
YearMonth February days: 29
```

Explanation: 2024 is a leap year, so `2024-02-29` is valid and falls on THURSDAY (ISO value 4). `Month.MARCH.firstDayOfYear(true)` = 61 because the first two months have 31 + 29 days. `DECEMBER.plus(2)` wraps to FEBRUARY without incrementing any year. `MonthDay` stores month–day without a year, so `isValidYear` must be used when applying it to a specific year.

## 6. Computing Specific Dates: TemporalAdjusters vs. Enum plus

When a user asks "What date is **next Monday**?", `DayOfWeek.MONDAY` is not enough; you need a starting date and a rule for picking the next date.

Commonly used adjusters:

- `TemporalAdjusters.next(DayOfWeek.MONDAY)`: finds the **Monday after the current date**, excluding the current date itself.
- `TemporalAdjusters.nextOrSame(DayOfWeek.MONDAY)`: returns **today if today is Monday**, otherwise the next Monday.
- `TemporalAdjusters.previous(...)` and `previousOrSame(...)`: variants going backward.
- `TemporalAdjusters.firstInMonth(DayOfWeek.MONDAY)`: first Monday of the month.
- `TemporalAdjusters.lastInMonth(DayOfWeek.FRIDAY)`: last Friday of the month.
- `TemporalAdjusters.firstDayOfNextMonth()`: day 1 of the next month.
- `TemporalAdjusters.lastDayOfMonth()`: last day of the current month.

**Crucial difference:**

```java
LocalDate friday = LocalDate.of(2026, 11, 6);

LocalDate mondayInSameIsoWeek =
        friday.with(DayOfWeek.MONDAY); // 2026-11-02

LocalDate nextMonday =
        friday.with(
                TemporalAdjusters.next(DayOfWeek.MONDAY));
        // 2026-11-09
```

This is a method-body snippet. `DayOfWeek` also implements `TemporalAdjuster`; calling `with(DayOfWeek.MONDAY)` directly adjusts the date to **Monday of the same ISO week**, not necessarily "next Monday". Use `next`/`nextOrSame` when the contract is to find an occurrence after today.

In enterprise calendar logic, always distinguish **whether the next occurrence may include today**. The difference between `next` and `nextOrSame` can cause a one-week discrepancy when the source date already matches the target weekday.

## 7. Workdays Are Not Hard-Coded in DayOfWeek

`DayOfWeek` has no standard `isWeekend()` method. Non-working days depend on country, organization, shift schedules, holidays, and exceptions. One business may treat `SATURDAY` and `SUNDAY` as days off, yet **you should not generalize that as a universal rule**.

For a **Monday-to-Friday** work schedule, `EnumSet` can be used:

```java
EnumSet<DayOfWeek> workdays =
        EnumSet.range(DayOfWeek.MONDAY, DayOfWeek.FRIDAY);
boolean working = workdays.contains(date.getDayOfWeek());
```

This is a method-body snippet importing `java.util.EnumSet` and `java.time.DayOfWeek`, where `date` is a `LocalDate`. The `EnumSet` is constructed **from policy**; if an organization's schedule differs, build it with `EnumSet.of(...)` according to configured days.

**Important distinction:** `EnumSet<DayOfWeek>` models a *weekly recurring* pattern and **does not contain year-specific holiday data**. To find a working day accounting for holidays, you need a holiday calendar source, business schedule, and explicit date/time exception handling.

## 8. Java 17+ Example: Work Schedule and Next Monday

Create file **`WeekScheduleDemo.java`**:

```java
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.temporal.TemporalAdjusters;
import java.time.temporal.WeekFields;
import java.util.EnumSet;

public class WeekScheduleDemo {
    static LocalDate nextWorkingDay(
            LocalDate date, EnumSet<DayOfWeek> workingDays
    ) {
        if (workingDays.isEmpty()) {
            throw new IllegalArgumentException("empty working days");
        }

        LocalDate candidate = date.plusDays(1);
        for (int i = 0; i < 7; i++) {
            if (workingDays.contains(candidate.getDayOfWeek())) {
                return candidate;
            }
            candidate = candidate.plusDays(1);
        }
        throw new IllegalStateException("no working day found");
    }

    public static void main(String[] args) {
        LocalDate friday = LocalDate.of(2026, 11, 6);
        EnumSet<DayOfWeek> workdays =
                EnumSet.range(DayOfWeek.MONDAY, DayOfWeek.FRIDAY);

        System.out.println("Today: " + friday + " "
                + friday.getDayOfWeek());
        System.out.println("Next working day: "
                + nextWorkingDay(friday, workdays));
        System.out.println("Next Monday: " + friday.with(
                TemporalAdjusters.next(DayOfWeek.MONDAY)));
        System.out.println("Next or same Friday: " + friday.with(
                TemporalAdjusters.nextOrSame(DayOfWeek.FRIDAY)));
        System.out.println("With Monday: "
                + friday.with(DayOfWeek.MONDAY));
        System.out.println("End month: " + friday.with(
                TemporalAdjusters.lastDayOfMonth()));

        System.out.println("Weekdays: " + workdays);
        System.out.println("Sunday ISO: "
                + DayOfWeek.SUNDAY.getValue());
        System.out.println("Sunday Sunday-start: "
                + LocalDate.of(2026, 11, 8).get(
                        WeekFields.SUNDAY_START.dayOfWeek()));
    }
}
```

Compile and run:

```bash
javac --release 17 WeekScheduleDemo.java
java WeekScheduleDemo
```

**Deterministic Stdout:**

```text
Today: 2026-11-06 FRIDAY
Next working day: 2026-11-09
Next Monday: 2026-11-09
Next or same Friday: 2026-11-06
With Monday: 2026-11-02
End month: 2026-11-30
Weekdays: [MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY]
Sunday ISO: 7
Sunday Sunday-start: 1
```

This is a **sample schedule** treating Monday–Friday as working days. `nextWorkingDay` searches starting *after* the `date` parameter so it never returns the current date; looping up to seven days guarantees finding at least one day in any non-empty subset within a weekly cycle. If holidays must be considered, add an exception calendar before using this logic in production.

The output `With Monday: 2026-11-02` demonstrates that `with(DayOfWeek.MONDAY)` is **not the same** as `next(MONDAY)`. Both Sunday results (7 and 1) are correct because one is **ISO getValue** and the other is **WeekFields Sunday-start**.

## 9. WeekFields: ISO Weeks Differ from Locale Weeks

`DayOfWeek.getValue()` always follows ISO with Monday 1 – Sunday 7. However, **which day starts the week**, **how many days week 1 must have in the new year**, and **week numbers** can depend on policy:

- `WeekFields.ISO`: week starts on MONDAY and week 1 must contain **at least four days** in that year.
- `WeekFields.SUNDAY_START`: week starts on SUNDAY and week 1 has **at least one day** in that year.
- `WeekFields.of(Locale locale)`: retrieves rules corresponding to the locale data used by Java.
- `WeekFields.of(DayOfWeek firstDay, int minimalDays)`: explicitly specifies the two parameters of a week rule.

**Do not equate ISO weekday numbers with WeekFields weekday numbers.** For example, Sunday 2026-11-08:

```java
LocalDate sunday = LocalDate.of(2026, 11, 8);
int iso = sunday.getDayOfWeek().getValue(); // 7
int local = sunday.get(
        WeekFields.SUNDAY_START.dayOfWeek()); // 1
```

This is a method-body snippet. Choosing Sunday-start rules only changes the **derived day-of-week field**, not the `DayOfWeek.SUNDAY` enum constant or its `getValue()` result.

### 9.1. Year-Boundary Weeks Are Very Easy to Get Wrong

`2021-01-01` belongs to **calendar year 2021**, yet in ISO it is **week 53 of week-based-year 2020**:

```java
LocalDate boundary = LocalDate.of(2021, 1, 1);
int calendarYear = boundary.getYear(); // 2021
int isoWeekYear = boundary.get(
        IsoFields.WEEK_BASED_YEAR); // 2020
int isoWeek = boundary.get(
        IsoFields.WEEK_OF_WEEK_BASED_YEAR); // 53
```

This is a method-body snippet importing `java.time.temporal.IsoFields`. When generating weekly reports, **do not** combine `getYear()` with `WEEK_OF_WEEK_BASED_YEAR` as an ISO week key. Obtain **both the week-based year and the week number** under the same rule set.

In multinational apps or custom business calendars, do not rely on the server's default locale to determine year–week values; pass a locale or fixed `WeekFields` per contract. This is critical when results must be reproducible across machines.

## 10. MonthDay and YearMonth: They Are Not Enums

`MonthDay` holds **month + day** without a year; `YearMonth` holds **year + month** without a day. These two immutable classes complement the `Month` enum:

| Type | Data stored | Suitable scenario |
| --- | --- | --- |
| `Month` | Month only | Grouping data across 12 recurring months |
| `MonthDay` | Month + day | Birthdays/anniversaries recurring across years |
| `YearMonth` | Year + month | Monthly invoices, monthly reporting periods |
| `LocalDate` | Year + month + day | A real date on the ISO calendar |

### 10.1. Feb 29 and Automatic Adjustment

`MonthDay.of(Month.FEBRUARY, 29)` is valid because leap years exist, yet it **has no year**. When applied to a specific year:

```java
MonthDay leapDay = MonthDay.of(Month.FEBRUARY, 29);
boolean in2024 = leapDay.isValidYear(2024); // true
boolean in2023 = leapDay.isValidYear(2023); // false
LocalDate adjusted = leapDay.atYear(2023); // 2023-02-28
```

This is a method-body snippet. **Note:** `MonthDay.atYear(2023)` adjusts Feb 29 to Feb 28 per the API contract instead of throwing an error. If business rules specify an anniversary exists only in leap years, check `isValidYear` and handle it separately; do not silently accept Feb 28 as a substitute.

`LocalDate.of(2023, 2, 29)` is **different**: it requests creating an invalid date, so it throws `DateTimeException`. `LocalDate.of(2024, 3, 31).with(Month.FEBRUARY)` is also an **adjustment of an existing date**, yielding 2024-02-29. Do not conflate date creation rules with date shifting/adjustment rules.

## 11. Actual Related Enums in Java

| Enum | Example constants | What is it used for? |
| --- | --- | --- |
| `IsoEra` | `BCE`, `CE` | Era of the ISO calendar |
| `TextStyle` | `FULL`, `SHORT`, `NARROW` and `STANDALONE` forms | Localized formatting style for month/weekday names |
| `FormatStyle` | `FULL`, `LONG`, `MEDIUM`, `SHORT` | Localized date–time formatting style |
| `ChronoField` | `MONTH_OF_YEAR`, `DAY_OF_WEEK`, `YEAR_OF_ERA` | Temporal data fields |
| `ChronoUnit` | `DAYS`, `WEEKS`, `MONTHS` | Temporal addition/subtraction units |

**Not enums:** `WeekFields`, `IsoFields`, `TemporalAdjusters`, `MonthDay`, `YearMonth`, `LocalDate`, `DateTimeFormatter`. For example, `IsoFields.QUARTER_OF_YEAR` is a `TemporalField` from the `IsoFields` class; Java has no standard `Quarter` enum in `java.time`.

### 11.1. IsoEra: BCE and CE

`IsoEra.BCE.getValue() == 0`; `IsoEra.CE.getValue() == 1`. `LocalDate` supports **proleptic years** including **year 0**: `LocalDate.of(0,1,1)` is year 1 BCE. Therefore:

```java
LocalDate historic = LocalDate.of(0, 1, 1);

IsoEra era = historic.getEra(); // BCE
int yearOfEra = historic.get(
        ChronoField.YEAR_OF_ERA); // 1
int prolepticYear = historic.getYear(); // 0
```

This is a method-body snippet importing `IsoEra` and `ChronoField`. When handling historical dates, distinguish **YEAR** and **YEAR_OF_ERA**; for ordinary modern work schedules, `Month` and `DayOfWeek` suffice without arbitrarily attaching eras.

### 11.2. TextStyle and Display Names

`Month.FEBRUARY.name()` returns the Java constant `"FEBRUARY"`, not a localized display name for users. To display names:

```java
String monthName = Month.FEBRUARY.getDisplayName(
        TextStyle.SHORT, Locale.ENGLISH);
String dayName = DayOfWeek.THURSDAY.getDisplayName(
        TextStyle.FULL, Locale.ENGLISH);
```

This is a method-body snippet requiring `java.time.format.TextStyle` and `java.util.Locale`. These display names are typically `"Feb"` and `"Thursday"` with English data, yet **locale data** can vary across runtimes/providers; do not treat them as stable IDs.

`TextStyle` offers FULL/SHORT/NARROW sizes plus STANDALONE variants. Some languages use different forms for month names standing alone versus inside a full date. `NARROW` may fail to distinguish months sharing the same initial letter. Never use short names as storage keys.

`Month.valueOf("FEBRUARY")` accepts the exact **enum identifier**; `valueOf("February")` and localized month names are not automatically parsed. For user date entry, use `DateTimeFormatter` with a matching locale and pattern, or ISO parsing for machine data.

### 11.3. FormatStyle, ChronoField, and ChronoUnit

`FormatStyle.FULL` selects the detail level when constructing a formatter:

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL)
                .withLocale(Locale.ENGLISH);
String display = LocalDate.of(2024, 2, 29).format(formatter);
```

This is a method-body snippet importing `DateTimeFormatter` and `FormatStyle`. Displayed strings depend on locale/provider. When transferring data between systems, prefer specified formats such as `DateTimeFormatter.ISO_LOCAL_DATE`.

`ChronoField` expresses a field:

```java
int monthNumber = Month.MARCH.get(
        ChronoField.MONTH_OF_YEAR); // 3
int weekdayNumber = DayOfWeek.SUNDAY.get(
        ChronoField.DAY_OF_WEEK); // 7
```

`ChronoUnit` expresses a **unit** for date arithmetic:

```java
LocalDate nextWeek = LocalDate.of(2026, 11, 6)
        .plus(1, ChronoUnit.WEEKS); // 2026-11-13
```

These are method-body snippets. Do not call `Month.get(ChronoField.DAY_OF_WEEK)`, because a `Month` enum alone cannot infer a day of the week. Choose the right level of data before querying a `TemporalField`.

## 12. Java 17+: MonthDay, IsoEra, and Year-Boundary Weeks

Create file **`MonthCalendarFieldsDemo.java`**:

```java
import java.time.LocalDate;
import java.time.Month;
import java.time.MonthDay;
import java.time.YearMonth;
import java.time.chrono.IsoEra;
import java.time.temporal.ChronoField;
import java.time.temporal.IsoFields;
import java.time.temporal.WeekFields;

public class MonthCalendarFieldsDemo {
    public static void main(String[] args) {
        MonthDay leapDay = MonthDay.of(Month.FEBRUARY, 29);

        System.out.println("Leap day 2024: "
                + leapDay.isValidYear(2024));
        System.out.println("Leap day 2023: "
                + leapDay.isValidYear(2023));
        System.out.println("Adjusted non-leap: "
                + leapDay.atYear(2023));

        YearMonth february = YearMonth.of(2024, Month.FEBRUARY);
        System.out.println("YearMonth: " + february);
        System.out.println("YearMonth end: "
                + february.atEndOfMonth());

        LocalDate boundary = LocalDate.of(2021, 1, 1);
        System.out.println("Calendar year: " + boundary.getYear());
        System.out.println("ISO week year/week: "
                + boundary.get(IsoFields.WEEK_BASED_YEAR) + "/"
                + boundary.get(IsoFields.WEEK_OF_WEEK_BASED_YEAR));

        LocalDate yearZero = LocalDate.of(0, 1, 1);
        System.out.println("Year zero era: " + yearZero.getEra());
        System.out.println("Year zero year-of-era: "
                + yearZero.get(ChronoField.YEAR_OF_ERA));
        System.out.println("BCE code: " + IsoEra.BCE.getValue());
        System.out.println("ISO first day: "
                + WeekFields.ISO.getFirstDayOfWeek());
        System.out.println("Sunday first day: "
                + WeekFields.SUNDAY_START.getFirstDayOfWeek());
    }
}
```

Run:

```bash
javac --release 17 MonthCalendarFieldsDemo.java
java MonthCalendarFieldsDemo
```

**Stdout:**

```text
Leap day 2024: true
Leap day 2023: false
Adjusted non-leap: 2023-02-28
YearMonth: 2024-02
YearMonth end: 2024-02-29
Calendar year: 2021
ISO week year/week: 2020/53
Year zero era: BCE
Year zero year-of-era: 1
BCE code: 0
ISO first day: MONDAY
Sunday first day: SUNDAY
```

This example confirms that `MonthDay.atYear(2023)` adjusts Feb 29, `IsoFields.WEEK_BASED_YEAR` can differ from the calendar year, `IsoEra.BCE` uses value 0, and `WeekFields.ISO` and `SUNDAY_START` specify different first days of the week.

## 13. EnumSet, EnumMap, and switch with Month/DayOfWeek

Because these two types are enums, you can use `EnumSet` for a set of weekdays and `EnumMap` for data keyed by enum:

```java
EnumSet<DayOfWeek> serviceDays =
        EnumSet.of(DayOfWeek.MONDAY,
                   DayOfWeek.WEDNESDAY,
                   DayOfWeek.FRIDAY);

EnumMap<DayOfWeek, String> activities =
        new EnumMap<>(DayOfWeek.class);
activities.put(DayOfWeek.MONDAY, "planning");
activities.put(DayOfWeek.FRIDAY, "review");
```

These lines belong inside a method importing `java.util.EnumSet` and `EnumMap`. `EnumMap` iterates keys in the enum's natural order, making it ideal when keys are just the seven weekdays. However, `EnumMap` and `EnumSet` are **mutable collections**, not thread-safe by default; the immutability of the enum elements does not make the collections safe when modified across multiple threads.

In Java 17+, a `switch` expression can handle enums directly:

```java
String label = switch (day) {
    case SATURDAY, SUNDAY -> "configured-weekend";
    default -> "configured-weekday";
};
```

This is a method-body snippet where `day` is a non-null `DayOfWeek`. The branch names intentionally include `configured` to emphasize that this is a **hypothetical policy**, not an international holiday classification.

For a specific monthly point such as the November 2026 accounting period, use `YearMonth` as the key; `Month.NOVEMBER` represents November of **every year**, so it cannot distinguish 2025 data from 2026 data.

## 14. Parsing, Locales, and "Today"

| Input data | Correct handling |
| --- | --- |
| ISO month number 1–12 | Parse/validate integer then `Month.of(number)` |
| Enum identifier, e.g., FEBRUARY | `Month.valueOf("FEBRUARY")` if the protocol specifies the exact identifier |
| ISO date, e.g., 2024-02-29 | `LocalDate.parse("2024-02-29")` |
| Date by user pattern/language | `DateTimeFormatter` with an explicit pattern and locale |
| Weekday number 1–7 from an external system | Confirm Monday-first vs. Sunday-first convention and convert explicitly |
| Current date in a specific region | `LocalDate.now(ZoneId.of("Asia/Ho_Chi_Minh"))` or the application's `Clock` |

An ISO date example:

```java
LocalDate parsed = LocalDate.parse("2024-02-29");
String machineValue = parsed.format(
        DateTimeFormatter.ISO_LOCAL_DATE); // "2024-02-29"
```

This is a method-body snippet importing `LocalDate` and `DateTimeFormatter`. Conversely, `"29/02/2024"` is not understood by default `LocalDate.parse(String)` because it is not ISO format.

Using the current date carries timezone-dependency risks:

```java
LocalDate today = LocalDate.now(
        ZoneId.of("Asia/Ho_Chi_Minh"));
```

This is a method-body snippet importing `ZoneId`. **There is no deterministic stdout** because the date depends on execution time. In unit tests, use `LocalDate.of(...)` or `Clock.fixed(...)`/an injected `Clock` rather than calling `LocalDate.now()` directly and hard-coding output.

In multi-region apps, locale data may govern month/weekday names and week numbering, yet it **never** changes `Month.getValue` or `DayOfWeek.getValue`. Keep display formatting separate from machine data formats.

## 15. Edge Cases and Common Mistakes

1. **Using `Month.JANUARY.ordinal()` as month 1:** wrong because ordinal is 0; use `getValue()`.
2. **Assuming `DayOfWeek.SUNDAY.getValue() == 1`:** wrong in ISO, its value is 7.
3. **Taking numbers from legacy date APIs and treating them as ISO numbers:** other systems may number the first day of the week differently.
4. **Thinking `Month.of(13)` wraps back to JANUARY:** `of` throws `DateTimeException`; only `plus/minus` wrap cyclically.
5. **Using `Month.valueOf("february")` on user strings:** `valueOf` requires the exact identifier.
6. **Treating Month as a specific date:** Month has no year/day; use `LocalDate`.
7. **Assuming `Month.FEBRUARY.length(true)` applies to every year:** you must verify leap status for the specific year.
8. **Thinking `LocalDate.of(2023,2,29)` auto-adjusts:** it reports an invalid date.
9. **Not checking `MonthDay.atYear`:** Feb 29 can clamp to Feb 28 in a non-leap year.
10. **Using `Month.plus` instead of `LocalDate.plusMonths`:** loses year and day information.
11. **Confusing `TemporalAdjusters.next` with `nextOrSame`:** `next` skips the source date itself.
12. **Thinking `date.with(DayOfWeek.MONDAY)` gives next Monday:** it adjusts to Monday of the ISO week containing `date`.
13. **Assuming non-working days are always SATURDAY/SUNDAY:** an organizational or regional policy is required.
14. **Using `EnumSet<DayOfWeek>` and assuming holidays are excluded:** a set of weekdays cannot express special holiday dates.
15. **Relying on the machine's default locale to count weeks:** results can vary by configuration; use consistent `WeekFields`.
16. **Pairing calendar year with ISO week number:** near year start/end this can use the wrong week-based-year.
17. **Confusing `MonthDay` and `YearMonth` with enums:** they are immutable classes holding different partial date fields.
18. **Thinking `IsoEra.BCE.getValue() == -1`:** the API uses BCE = 0, CE = 1.
19. **Considering proleptic year 0 invalid:** `LocalDate` allows year 0, corresponding to 1 BCE.
20. **Thinking `TextStyle` and `FormatStyle` are the same kind of thing:** `TextStyle` formats field names, while `FormatStyle` selects overall date/time detail level.
21. **Using `NARROW` names as unique IDs:** multiple months/weekdays can share the same narrow label.
22. **Thinking `WeekFields` is an enum:** it is a week-configuration class.
23. **Reading DAY_OF_WEEK from the Month enum:** Month lacks enough data to deduce a weekday.
24. **Assuming an enum field cannot be null:** enum variables are references and can still be null; validate if missing values are disallowed.
25. **Thinking immutable enums make every Map/Set containing them thread-safe:** mutable collections still require their own synchronization design.
26. **Using timezone-free `LocalDate.now()` for cross-region reports:** the date depends on the default zone.
27. **Using localized date formatters as data IDs/keys:** display strings can vary across locales/providers; machine protocols should use a unified standard.

## 16. Java 17+ Program Testing Boundary Values

Create file **`MonthWeekBoundaryChecks.java`**:

```java
import java.time.DateTimeException;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.Month;
import java.time.MonthDay;
import java.time.YearMonth;
import java.time.temporal.IsoFields;

public class MonthWeekBoundaryChecks {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        for (Month month : Month.values()) {
            check(Month.of(month.getValue()) == month,
                    "month mismatch");
        }
        System.out.println("All months: PASS");

        for (DayOfWeek day : DayOfWeek.values()) {
            check(DayOfWeek.of(day.getValue()) == day,
                    "day mismatch");
        }
        System.out.println("All weekdays: PASS");

        check(Month.DECEMBER.plus(1) == Month.JANUARY,
                "month rollover");
        check(DayOfWeek.SUNDAY.plus(1) == DayOfWeek.MONDAY,
                "weekday rollover");
        System.out.println("Rollover: PASS");

        check(Month.FEBRUARY.length(true) == 29,
                "leap February");
        check(Month.FEBRUARY.length(false) == 28,
                "common February");
        check(MonthDay.of(Month.FEBRUARY, 29)
                .isValidYear(2024), "leap 2024");
        check(!MonthDay.of(Month.FEBRUARY, 29)
                .isValidYear(2023), "common 2023");
        check(YearMonth.of(2024, 2)
                .atEndOfMonth()
                .equals(LocalDate.of(2024, 2, 29)),
                "February end");
        System.out.println("Leap years: PASS");

        LocalDate boundary = LocalDate.of(2021, 1, 1);
        check(boundary.get(IsoFields.WEEK_BASED_YEAR)
                == 2020, "week-based-year");
        check(boundary.get(IsoFields.WEEK_OF_WEEK_BASED_YEAR)
                == 53, "week number");
        System.out.println("ISO boundary week: PASS");

        boolean badMonthRejected = false;
        try {
            Month.of(13);
        } catch (DateTimeException ex) {
            badMonthRejected = true;
        }

        boolean badDayRejected = false;
        try {
            DayOfWeek.of(0);
        } catch (DateTimeException ex) {
            badDayRejected = true;
        }

        check(badMonthRejected && badDayRejected,
                "invalid input not rejected");
        System.out.println("Invalid inputs: PASS");
    }
}
```

Run:

```bash
javac --release 17 MonthWeekBoundaryChecks.java
java MonthWeekBoundaryChecks
```

**Stdout:**

```text
All months: PASS
All weekdays: PASS
Rollover: PASS
Leap years: PASS
ISO boundary week: PASS
Invalid inputs: PASS
```

The checks use `check` to throw `AssertionError` explicitly on failure, so JVM `-ea` does not need to be enabled. The loops test ISO number round-trips across all 12 months and 7 weekdays; the boundary checks also exercise Feb 29, day/month wrap-around, year-boundary weeks, and out-of-range enum values.

This test suite is deterministic, yet **does not replace** business tests for holidays, shift schedules, locale formatting, conversion from Sunday-first numbering, invalid inputs, timezones, and data-update rules.

## 17. Quick Data Type Selection Table

| Problem | Usually appropriate solution |
| --- | --- |
| Have a month without needing a year | `Month` |
| Have a weekday without needing a specific date | `DayOfWeek` |
| Need a full date | `LocalDate` |
| Need an invoice year–month | `YearMonth` |
| Need a recurring month–day anniversary | `MonthDay` |
| Want the number of days in February for a specific year | `YearMonth.lengthOfMonth` |
| Want the first month of a calendar quarter | `Month.firstMonthOfQuarter` |
| Want the quarter number from a date | `date.get(IsoFields.QUARTER_OF_YEAR)` |
| Want the next Monday | `TemporalAdjusters.next(MONDAY)` |
| Want to include today if it matches the weekday | `TemporalAdjusters.nextOrSame(...)` |
| Want the ISO week and week-based year | `IsoFields.WEEK_OF_WEEK_BASED_YEAR` + `WEEK_BASED_YEAR` |
| Want weeks by locale policy | `WeekFields` |
| Want localized month/weekday display names | `getDisplayName(TextStyle, Locale)` |
| Want localized date/time formatting | `DateTimeFormatter` + `FormatStyle` |
| Want BCE/CE era | `IsoEra` |
| Want an organization's workday schedule | `EnumSet<DayOfWeek>` + holiday exception calendar |

## 18. Self-Check Questions

1. What are `Month.JANUARY.ordinal()` and `Month.JANUARY.getValue()`? Which method should be used when storing the ISO month number?
2. What does `DayOfWeek.SUNDAY.getValue()` return? For the same Sunday, what does `WeekFields.SUNDAY_START.dayOfWeek()` return?
3. What does `Month.DECEMBER.plus(2)` return? Does it automatically update a year?
4. Why does `Month.FEBRUARY.length(true)` not prove the number of days in February 2023?
5. What date does `LocalDate.of(2024,1,31).plusMonths(1)` return? Why is the `Month` enum insufficient?
6. How does `TemporalAdjusters.next(MONDAY)` differ from `nextOrSame(MONDAY)`?
7. Given Friday 2026-11-06, what two dates do `date.with(DayOfWeek.MONDAY)` and `date.with(TemporalAdjusters.next(MONDAY))` return?
8. Does `MonthDay.of(FEBRUARY,29).atYear(2023)` throw an exception? If business rules forbid adjusting the date, what must you check?
9. Why does Friday 2021-01-01 fall into ISO week 53 of week-based-year 2020?
10. Is `IsoEra.BCE.getValue()` 0 or -1? Which era does `LocalDate.of(0,1,1)` belong to?
11. How does `TextStyle`'s role differ from `FormatStyle`?
12. Why shouldn't you use `Month.valueOf("February")` to parse month names in the user's language?
13. Does `EnumSet<DayOfWeek>` automatically exclude public holidays from a work schedule?
14. You need to import weekday numbers from an external service where Sunday is 1; can you call `DayOfWeek.of(1)` directly to get Sunday?

**Suggested answers:** (1) 0 and 1; use `getValue`. (2) 7 and 1. (3) FEBRUARY, with no year. (4) You must verify leap status for the specific year. (5) 2024-02-29 due to end-of-month adjustment. (6) `next` skips today; `nextOrSame` can keep today. (7) 2026-11-02 and 2026-11-09. (8) `atYear` adjusts to 2023-02-28; check `isValidYear`. (9) The first ISO week of a year must contain at least four days of the new year. (10) 0, BCE. (11) `TextStyle` styles month/weekday names, whereas `FormatStyle` sets the formatter's detail level. (12) `valueOf` only reads enum constant identifiers. (13) No; a holiday calendar is needed. (14) No; in ISO `of(1)` is MONDAY; you must convert between conventions explicitly.

**Conclusion:** `Month` and `DayOfWeek` are standard, expressive, immutable enum types. To avoid calendar bugs, always **use `getValue()` instead of `ordinal()`**, distinguish enum wrap-around from real date arithmetic, check leap years, separate ISO weeks from locale weeks, understand `next` vs. `nextOrSame`, and keep workday rules in the business layer. `MonthDay`, `YearMonth`, `IsoEra`, `TextStyle`, `FormatStyle`, `ChronoField`, and `ChronoUnit` are related types to choose when their data scope fits.

## Official Java Documentation (Still Supported APIs)

- `Month` — 12 months, `of`, `getValue`, `length`, `plus`, `firstDayOfYear`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Month.html
- `DayOfWeek` — 7 weekdays, ISO values, `plus`/`minus`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/DayOfWeek.html
- `LocalDate` — ISO date, month/weekday adjustments: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html
- `MonthDay` — month/day without year, `isValidYear`/`atYear`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/MonthDay.html
- `YearMonth` — year/month and end of month: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/YearMonth.html
- `TemporalAdjusters` — `next`/`nextOrSame`/`lastDayOfMonth`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalAdjusters.html
- `WeekFields` — ISO and Sunday-start, locale rules: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/WeekFields.html
- `IsoFields` — quarters, weeks, and week-based-year: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/IsoFields.html
- `IsoEra` — BCE/CE: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/IsoEra.html
- `TextStyle` — day/month name styles: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/TextStyle.html
- `FormatStyle` and `DateTimeFormatter`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/FormatStyle.html
- `ChronoField`, `ChronoUnit`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoField.html
