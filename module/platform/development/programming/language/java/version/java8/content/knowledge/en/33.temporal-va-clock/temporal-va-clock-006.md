# WeekFields, IsoFields, and Week Rules in Java 8

A single date can belong to **calendar year 2021** while belonging to **week-based year 2020**. This is no contradiction: `2021-01-01` is January 1, 2021, and at the same time **Friday of ISO week 53 of 2020**. If a timekeeping, KPI, weekly payout, or reporting system mistakenly uses the calendar year as the week-based year, data at year boundaries will be grouped into the wrong bucket, dropped, or duplicated.

In Java 8, `java.time.temporal.WeekFields` describes **rules for defining weeks**: which weekday starts the week and the minimum number of days required in the first week of a year/month. `java.time.temporal.IsoFields` provides fields and temporal units **according to ISO-8601**, including week of week-based year, week-based year, and quarter fields. Both APIs are actively used parts of `java.time`, suitable for modern Java applications.

This lesson progresses from the concept of **ISO weeks**, locale- or company-configured week rules, `TemporalField`/`TemporalUnit`, the difference between `weekOfYear` and `weekOfWeekBasedYear`, week 53, formatting/parsing week-dates, to building weekly query ranges. Six complete Java 8 examples have been compiled and run, with stdout demonstrating exact results.

**Foundational principle:** before asking "which week number is this?", you must know **under which week rule**. ISO weeks, `Locale.US` weeks, and internal accounting weeks can yield different numbers even for the **exact same `LocalDate`**.

## 1. A Week Is More Than Just "7 Consecutive Days"

A week has seven days, yet splitting a year into weeks requires at least two choices:

1. **First day of the week:** Monday, Sunday, or another weekday.
2. **Minimum days in the first week:** does a week with only 1 day in the new year already count as week 1, or must it contain at least 4 days, etc.?

For example, take `2021-01-01`:

- Under **ISO-8601**, weeks start on **Monday**, and week 1 must have **at least four days** in the new year. This date belongs to **2020-W53**.
- Under the **US** convention commonly used in Java, weeks start on **Sunday**, and week 1 only needs **one day** in the new year. This date belongs to **2021-W01**.
- Under a custom company policy, a week might start on Saturday with its own minimum-days rule. In that case, the result can differ from both choices above.

If an application stores only `week=1` without storing the **week-based year** and the **week rule**, that data is insufficient to identify the date range being referenced.

### Three Non-Interchangeable Values

| Value | Question answered |
| --- | --- |
| `LocalDate.getYear()` | Which **calendar year** is the date in? |
| `date.get(WeekFields.ISO.weekBasedYear())` | Which **ISO week-based year** does the date belong to? |
| `date.get(WeekFields.ISO.weekOfWeekBasedYear())` | Which **ISO week number** within that week-based year is it? |

For `2021-01-01`, the three values are **2021, 2020, and 53**, respectively.

## 2. ISO-8601 Week Rules

ISO-8601 specifies:

- Weeks start on **Monday**.
- Week 1 is the week containing **at least four days of the corresponding calendar year**.
- Equivalently: week 1 is the week containing **January 4** or the **first Thursday of the year**.
- ISO weekdays are numbered **1 (Monday)** through **7 (Sunday)**.
- A week-based year normally has **52 weeks**, and some years have **53 weeks**.
- An ISO week is never split across the Dec 31–Jan 01 boundary: all seven days of the same week share the same **week-based year** and week number.

Example:

```text
Monday      2020-12-28   ISO 2020-W53-1
Tuesday     2020-12-29   ISO 2020-W53-2
Wednesday   2020-12-30   ISO 2020-W53-3
Thursday    2020-12-31   ISO 2020-W53-4
Friday      2021-01-01   ISO 2020-W53-5
Saturday    2021-01-02   ISO 2020-W53-6
Sunday      2021-01-03   ISO 2020-W53-7

Monday      2021-01-04   ISO 2021-W01-1
```

The first day of the calendar year is not necessarily the first day of the week-based year. Conversely, **2020-W53** spans two calendar years.

### Implications for Reporting

A system grouping data by `(date.getYear(), weekNumber)` will place Jan 1–3, 2021 into the **wrong year** if `weekNumber` is an ISO week number. You must group by the pair:

```text
(weekBasedYear, weekOfWeekBasedYear)
```

and apply the ISO rule consistently across the entire pipeline.

## 3. IsoFields: ISO Week and Quarter Fields

`IsoFields` resides in `java.time.temporal`. Important fields:

| Member | Type | Meaning |
| --- | --- | --- |
| `IsoFields.WEEK_BASED_YEAR` | `TemporalField` | ISO week-based year |
| `IsoFields.WEEK_OF_WEEK_BASED_YEAR` | `TemporalField` | ISO week number 1–52 or 53 |
| `IsoFields.QUARTER_OF_YEAR` | `TemporalField` | ISO quarter of year: 1–4 |
| `IsoFields.DAY_OF_QUARTER` | `TemporalField` | Day number within the quarter |

There are also two temporal units:

| Member | Type | Meaning |
| --- | --- | --- |
| `IsoFields.WEEK_BASED_YEARS` | `TemporalUnit` | Add/subtract by ISO week-based years |
| `IsoFields.QUARTER_YEARS` | `TemporalUnit` | Add/subtract by ISO quarters |

These fields can be used with methods of classes implementing `TemporalAccessor` or `Temporal`, such as `LocalDate`:

```java
// Illustrative snippet inside a method importing java.time.* and
// java.time.temporal.*.
LocalDate date = LocalDate.of(2021, 1, 1);

int calendarYear = date.getYear(); // 2021
int weekYear = date.get(IsoFields.WEEK_BASED_YEAR); // 2020
int week = date.get(IsoFields.WEEK_OF_WEEK_BASED_YEAR); // 53
```

**Do not confuse `IsoFields.WEEK_BASED_YEAR` with `ChronoField.YEAR`.** Both look like year numbers, yet they have different definitions around year boundaries.

### When to Use IsoFields?

When the contract specifies **ISO weeks**, choose `IsoFields` or `WeekFields.ISO`. When the contract specifies **local/company weeks**, choose `WeekFields` with the corresponding rule rather than using `IsoFields` and tweaking results with arbitrary offsets.

## 4. Complete Example 1 — ISO Week-Year Across the Year Boundary

File **`IsoWeekBoundaryDemo.java`**:

```java
import java.time.*;
import java.time.temporal.*;

public class IsoWeekBoundaryDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static void show(LocalDate date) {
        int weekYear = date.get(IsoFields.WEEK_BASED_YEAR);
        int week = date.get(IsoFields.WEEK_OF_WEEK_BASED_YEAR);
        int day = date.getDayOfWeek().getValue();
        System.out.printf("%s -> ISO %d-W%02d-%d%n",
                          date, weekYear, week, day);
    }

    public static void main(String[] args) {
        LocalDate dec31 = LocalDate.of(2020, 12, 31);
        LocalDate jan1 = LocalDate.of(2021, 1, 1);
        LocalDate jan4 = LocalDate.of(2021, 1, 4);

        check(dec31.get(IsoFields.WEEK_BASED_YEAR) == 2020,
              "end of year 2020");
        check(jan1.getYear() == 2021, "calendar year");
        check(jan1.get(IsoFields.WEEK_BASED_YEAR) == 2020,
              "week based year differs");
        check(jan1.get(IsoFields.WEEK_OF_WEEK_BASED_YEAR) == 53,
              "week 53");
        check(jan4.get(IsoFields.WEEK_BASED_YEAR) == 2021
            && jan4.get(IsoFields.WEEK_OF_WEEK_BASED_YEAR) == 1,
              "first week 2021");

        show(dec31);
        show(jan1);
        show(jan4);
        System.out.println("PASS");
    }
}
```

Run with JDK 8 or later:

```bash
javac -encoding UTF-8 IsoWeekBoundaryDemo.java
java IsoWeekBoundaryDemo
```

If using a newer JDK and wanting to verify the code calls only Java 8 APIs:

```bash
javac --release 8 -encoding UTF-8 IsoWeekBoundaryDemo.java
java IsoWeekBoundaryDemo
```

**Verified stdout:**

```text
2020-12-31 -> ISO 2020-W53-4
2021-01-01 -> ISO 2020-W53-5
2021-01-04 -> ISO 2021-W01-1
PASS
```

Explanation:

- Thursday 2020-12-31 and Friday 2021-01-01 both belong to ISO week **2020-W53**.
- Monday 2021-01-04 opens ISO week **2021-W01**.
- `getYear()` for Jan 01 is 2021, while `get(IsoFields.WEEK_BASED_YEAR)` is 2020.
- The assertions catch bugs if a developer accidentally uses the calendar year instead of the week-based year.
- `getDayOfWeek().getValue()` uses ISO numbering: Monday=1, ... Sunday=7; not every locale's day-of-week index.

## 5. WeekFields: Configuring How a Region or Business Defines Weeks

`WeekFields` describes week conventions via two parameters:

```java
// Illustrative code.
WeekFields iso = WeekFields.ISO;
WeekFields sunday = WeekFields.SUNDAY_START;

WeekFields custom =
    WeekFields.of(DayOfWeek.MONDAY, 4);

WeekFields userRules =
    WeekFields.of(Locale.US);
```

- `WeekFields.ISO` corresponds to **Monday + minimum 4 days**.
- `WeekFields.SUNDAY_START` corresponds to **Sunday + minimum 1 day**.
- `WeekFields.of(firstDayOfWeek, minimalDaysInFirstWeek)` creates an **explicit** rule. Valid `minimalDays` values are 1 to 7.
- `WeekFields.of(locale)` obtains week rules from runtime locale data. This is useful for **displaying according to user conventions**, but should not be used unconditionally as a business reporting rule.

Reading the two parameters:

```java
DayOfWeek first = rules.getFirstDayOfWeek();
int minimal = rules.getMinimalDaysInFirstWeek();
```

**Important:** `Locale` governs language and regional conventions, whereas `ZoneId` governs time zones. `WeekFields.of(Locale.US)` does not convert a `LocalDate` to US time; it only determines **week boundaries and numbering** from locale data.

### `WeekFields.of(locale)` or Explicit Configuration?

For **calendar UIs** matching a user's local conventions, `WeekFields.of(locale)` is often reasonable. For financial reports, contract deadlines, shifts, or KPIs requiring **consistent numbers regardless of who opens the report**, use a fixed `WeekFields` chosen by the business. If the same data is grouped by each viewer's personal locale, "week 1" totals can mean different things on different screens.

## 6. Fields of WeekFields

A `WeekFields` instance provides the following `TemporalField`s:

| Method | Meaning |
| --- | --- |
| `dayOfWeek()` | Day of the week **numbered per the chosen convention**, where the first day of the week is 1 |
| `weekOfMonth()` | Week number **within the month**, can be **0** |
| `weekOfYear()` | Week number **within the calendar year**, can be **0** |
| `weekOfWeekBasedYear()` | Week number of the **week-based year** |
| `weekBasedYear()` | Week-based year according to that `WeekFields` rule |

Do not equate `weekOfYear()` with `weekOfWeekBasedYear()`. For example, at the boundary:

- Under ISO, `2021-01-01` belongs to **2020-W53**, yet its `WeekFields.ISO.weekOfYear()` is **0**: the week containing that day does not qualify as week 1 **in calendar year 2021**.
- `WeekFields.ISO.weekOfMonth()` for `2021-01-01` can also be **0**, because the first partial week of the month lacks 4 days in that month.
- `weekOfWeekBasedYear()` for the same day is **53**, and `weekBasedYear()` is **2020**.

**Week 0 is not an error:** it is a valid representation of `weekOfYear`/`weekOfMonth` under the `minimalDays` rule. However, the pair `(weekBasedYear, weekOfWeekBasedYear)` has different semantics: days belonging to the previous year's week carry a valid week number within the **previous week-based year**.

### Localized Day-of-Week Numbering

`WeekFields.dayOfWeek()` is **1 for the first day of the week**, continuing up to 7. In ISO, Monday is 1. In US Sunday-start, Sunday is 1, Monday is 2, and Friday is 6. Meanwhile, `DayOfWeek.FRIDAY.getValue()` is always 5 in ISO.

When rendering weekly calendars, remember to distinguish the **fixed ISO weekday number** from the **position within the localized week**.

## 7. Complete Example 2 — US, France, and Week 0

File **`LocaleWeekRulesDemo.java`**:

```java
import java.time.*;
import java.time.temporal.*;
import java.util.*;

public class LocaleWeekRulesDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        WeekFields us = WeekFields.of(Locale.US);
        WeekFields fr = WeekFields.of(Locale.FRANCE);
        WeekFields explicitIso = WeekFields.of(DayOfWeek.MONDAY, 4);
        LocalDate date = LocalDate.of(2021, 1, 1);

        check(us.getFirstDayOfWeek() == DayOfWeek.SUNDAY
              && us.getMinimalDaysInFirstWeek() == 1,
              "US rules");
        check(fr.getFirstDayOfWeek() == DayOfWeek.MONDAY
              && fr.getMinimalDaysInFirstWeek() == 4,
              "France rules");
        check(explicitIso.equals(WeekFields.ISO), "explicit ISO");
        check(date.get(us.weekBasedYear()) == 2021
              && date.get(us.weekOfWeekBasedYear()) == 1,
              "US week");
        check(date.get(fr.weekBasedYear()) == 2020
              && date.get(fr.weekOfWeekBasedYear()) == 53,
              "FR week");
        check(date.get(fr.weekOfYear()) == 0
              && date.get(fr.weekOfMonth()) == 0,
              "partial week 0");

        System.out.println("usFirst=" + us.getFirstDayOfWeek());
        System.out.println("usMinimal=" + us.getMinimalDaysInFirstWeek());
        System.out.println("usWeekBasedYear=" + date.get(us.weekBasedYear()));
        System.out.println("usWeek=" + date.get(us.weekOfWeekBasedYear()));
        System.out.println("frFirst=" + fr.getFirstDayOfWeek());
        System.out.println("frMinimal=" + fr.getMinimalDaysInFirstWeek());
        System.out.println("frWeekBasedYear=" + date.get(fr.weekBasedYear()));
        System.out.println("frWeek=" + date.get(fr.weekOfWeekBasedYear()));
        System.out.println("frWeekOfYear=" + date.get(fr.weekOfYear()));
        System.out.println("frWeekOfMonth=" + date.get(fr.weekOfMonth()));
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 LocaleWeekRulesDemo.java
java LocaleWeekRulesDemo
```

**Verified stdout on the example's JDK:**

```text
usFirst=SUNDAY
usMinimal=1
usWeekBasedYear=2021
usWeek=1
frFirst=MONDAY
frMinimal=4
frWeekBasedYear=2020
frWeek=53
frWeekOfYear=0
frWeekOfMonth=0
PASS
```

These locale rules match the test environment and common conventions. When developing applications that require consistent figures across JDK versions or locale providers, **do not treat `WeekFields.of(locale)` results as an immutable business rule**; instead use explicit configuration, such as `WeekFields.of(DayOfWeek.MONDAY,4)`.

### A Common Bug: Grouping Data by `weekOfYear()`

If the requirement is **ISO week-year**, group by:

```java
int keyYear = date.get(WeekFields.ISO.weekBasedYear());
int keyWeek = date.get(WeekFields.ISO.weekOfWeekBasedYear());
```

Do not group by `date.getYear()` and `date.get(WeekFields.ISO.weekOfYear())`, because week 0 at the start of the year can cause reports to emit an unexpected "week 0". Use the week ordering that matches the grouping definition.

## 8. How Do `IsoFields` and `WeekFields.ISO` Relate?

For normal ISO dates, the corresponding week fields yield identical results:

```java
// Illustrative.
int isoYearA = date.get(IsoFields.WEEK_BASED_YEAR);
int isoWeekA = date.get(IsoFields.WEEK_OF_WEEK_BASED_YEAR);

int isoYearB = date.get(WeekFields.ISO.weekBasedYear());
int isoWeekB = date.get(WeekFields.ISO.weekOfWeekBasedYear());
```

For `LocalDate`, pairs A and B describe the same ISO rule. So which should you pick?

- Pick **`IsoFields`** when the domain is fixed to **ISO-8601** and you want to state "ISO week-based year" right at the call site.
- Pick **`WeekFields.ISO`** when a generic algorithm accepts a `WeekFields` and in this case uses the ISO configuration.
- Pick **`WeekFields.of(...)`** when you need non-ISO rules.
- Do not use `WeekFields.of(Locale.US)` and assume it matches `IsoFields`.

**Scope note:** `IsoFields` has contracts for the ISO calendar and temporals supporting the corresponding fields. `LocalDate` is the most fitting illustrative object. Do not assume an ISO field supports every temporal type—for example, `LocalTime` has no date and thus cannot compute week-of-year.

## 9. Week 53 Exists, Yet Not Every Year Has It

Do not validate all week numbers with the condition 1–52. Under ISO:

- Most years have **52 weeks**.
- Some years have **53 weeks**.
- ISO year 2020 has week **2020-W53**.
- ISO year 2021 does not have week 53.

For instance, `2020-W53-5` is **2021-01-01**. Meanwhile, `2021-W53-5` is an **invalid ISO week-date** and should be rejected when parsing with `ISO_WEEK_DATE`.

If an API receives `year=2021, week=53`, do not automatically map it to week 1 of next year or silently adjust it via unchecked week addition. Validate the week number against the **chosen week-based year**, not merely against 1–53.

### How to Check Whether Week 53 Exists

You can inspect the week number of the last days of the ISO week-based year, or use a strict parser. For systems accepting ISO week-dates, `DateTimeFormatter.ISO_WEEK_DATE` is the standard, current tool—no manual substring parser needed.

## 10. DateTimeFormatter.ISO_WEEK_DATE: Formatting and Parsing ISO Weeks

`DateTimeFormatter.ISO_WEEK_DATE` formats a date according to the structure:

```text
YYYY-Www-d

ISO week-date example:
2020-W53-5
^^^^    ^^ ^
week-year / week / ISO weekday
```

Here `2020-W53-5` means **Friday, ISO week 53 of week-based year 2020**, corresponding to calendar date `2021-01-01`.

**Distinguish the ISO week-date format from the standard `yyyy-MM-dd` format.** ISO week-dates are meant for systems representing **week and day-of-week**, not as a mandatory replacement for calendar dates across all APIs.

For dates in ordinary APIs, `DateTimeFormatter.ISO_LOCAL_DATE` and `LocalDate` strings like `2021-01-01` remain clearer when the business does not need week-based years.

## 11. Complete Example 3 — ISO Week-Date Round-Trip and Rejecting Invalid Week 53

File **`IsoWeekDateRoundTripDemo.java`**:

```java
import java.time.*;
import java.time.format.*;

public class IsoWeekDateRoundTripDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2021, 1, 1);
        String weekDate = date.format(DateTimeFormatter.ISO_WEEK_DATE);
        LocalDate roundTrip = LocalDate.parse(
            weekDate, DateTimeFormatter.ISO_WEEK_DATE);

        boolean invalidWeekRejected = false;
        try {
            LocalDate.parse("2021-W53-5",
                            DateTimeFormatter.ISO_WEEK_DATE);
        } catch (DateTimeParseException expected) {
            invalidWeekRejected = true;
        }

        check("2020-W53-5".equals(weekDate), "ISO week date");
        check(date.equals(roundTrip), "round trip");
        check(invalidWeekRejected, "week 53 invalid in ISO 2021");

        System.out.println("date=" + date);
        System.out.println("isoWeekDate=" + weekDate);
        System.out.println("roundTrip=" + roundTrip);
        System.out.println("invalidWeekRejected=" + invalidWeekRejected);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 IsoWeekDateRoundTripDemo.java
java IsoWeekDateRoundTripDemo
```

**Verified stdout:**

```text
date=2021-01-01
isoWeekDate=2020-W53-5
roundTrip=2021-01-01
invalidWeekRejected=true
PASS
```

**Takeaways:**

1. Calendar date and week-date are two representations of the same date.
2. The ISO week-date parser checks whether week 53 actually exists in the specified ISO year.
3. Round-tripping back to `LocalDate` separates week-date display from primary date storage.
4. Do not use "the current calendar year" as the week-date year if a user picked an early-January date that can belong to the prior week-based year.

## 12. Formatting Pitfall: YYYY, yyyy, and uuuu Are Not the Same

This is a widespread bug in Java: using `YYYY` for the calendar year when formatting date-like strings.

In `DateTimeFormatter.ofPattern`:

| Pattern | Meaning |
| --- | --- |
| `u`, `uuuu` | Proleptic calendar year |
| `y`, `yyyy` | Year-of-era |
| `Y`, `YYYY` | **Week-based year** per locale week rules |
| `w`, `ww` | Week of week-based year per locale |
| `e` | Localized day of week |
| `M`, `MM` | Numeric month |
| `d`, `dd` | Day of month |

If you want a calendar date string `2021-01-01`, use `uuuu-MM-dd` (or the ISO formatter). Never use `YYYY-MM-dd`.

**Why?** Under ISO, `2021-01-01` belongs to week-based year `2020`, so pattern `YYYY-MM-dd` with a France-style week locale can print **2020-01-01**, producing a string that looks like a valid calendar date yet has the **wrong year**.

### Week-Year in Patterns Can Depend on Locale

The pattern `YYYY-'W'ww-e` is not automatically ISO in every `Locale`. With US, `2021-01-01` can be `2021-W01-6`; with France, `2020-W53-5`. If a data exchange contract requires **ISO regardless of user locale**, use `DateTimeFormatter.ISO_WEEK_DATE`.

**Watch out for `Y` vs. `y` during code review.** This bug is notoriously subtle because most mid-year dates produce the exact same number, surfacing only at year boundaries.

## 13. Complete Example 4 — Uppercase Y and Locale Trap

File **`PatternWeekYearTrapDemo.java`**:

```java
import java.time.*;
import java.time.format.*;
import java.util.*;

public class PatternWeekYearTrapDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2021, 1, 1);
        DateTimeFormatter usWeek =
            DateTimeFormatter.ofPattern("YYYY-'W'ww-e", Locale.US);
        DateTimeFormatter frWeek =
            DateTimeFormatter.ofPattern("YYYY-'W'ww-e", Locale.FRANCE);
        DateTimeFormatter calendar =
            DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.ROOT);
        String badCalendar =
            date.format(DateTimeFormatter.ofPattern(
                "YYYY-MM-dd", Locale.FRANCE));

        String us = date.format(usWeek);
        String fr = date.format(frWeek);
        String iso = date.format(DateTimeFormatter.ISO_WEEK_DATE);

        check("2021-W01-6".equals(us), "US week fields");
        check("2020-W53-5".equals(fr), "France week fields");
        check("2020-W53-5".equals(iso), "ISO week date");
        check("2021-01-01".equals(date.format(calendar)),
              "calendar year");
        check("2020-01-01".equals(badCalendar),
              "Y is week-based year");

        System.out.println("usLocalizedWeek=" + us);
        System.out.println("frLocalizedWeek=" + fr);
        System.out.println("isoWeekDate=" + iso);
        System.out.println("calendarDate=" + date.format(calendar));
        System.out.println("wrongMixOfYearFields=" + badCalendar);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 PatternWeekYearTrapDemo.java
java PatternWeekYearTrapDemo
```

**Verified stdout:**

```text
usLocalizedWeek=2021-W01-6
frLocalizedWeek=2020-W53-5
isoWeekDate=2020-W53-5
calendarDate=2021-01-01
wrongMixOfYearFields=2020-01-01
PASS
```

The final line is **deliberately semantically wrong as a calendar date**, demonstrating how mixing `YYYY` (week-based year) with `MM-dd` (calendar month-day) produces misleading output. Do not use this pattern for date APIs. For machine-readable calendar dates, prefer `DateTimeFormatter.ISO_LOCAL_DATE`; for ISO week-dates, prefer `DateTimeFormatter.ISO_WEEK_DATE`.

## 14. WeekFields.weekOfYear and weekOfMonth: Understanding Week Number 0

The `weekOfYear` and `weekOfMonth` fields operate within the **calendar year** or **current month**, which is not identical to the week-based-year pair. Due to `minimalDays`, early days of a month/year that do not yet qualify as the first full week can be assigned **week 0**.

Example `2021-01-01` under ISO rules:

```text
Calendar year:           2021
WeekFields.ISO.weekOfYear:   0
WeekFields.ISO.weekOfMonth:  0

Week-based-year:         2020
Week of week-based-year:   53
```

Why are these values consistent?

- `weekOfYear=0` states that the partial week containing Jan 1 is not yet week 1 **of calendar year 2021**.
- `weekOfWeekBasedYear=53` states that the complete week still belongs to **ISO week-based year 2020**.
- `weekOfMonth=0` states that the partial week starting January has not reached the minimum days required for the **first week of the month**.

Therefore:

- If business requirements ask for reporting **by week-based year**, use `weekBasedYear` + `weekOfWeekBasedYear`.
- If business requirements ask for numbering **weeks inside each calendar month/year**, you can use `weekOfMonth`/`weekOfYear`, **but you must allow week 0** when the week rule produces it.
- Do not take week 0 and arbitrarily turn it into week 1 because "week numbers must start at 1" without a matching business specification.

## 15. Locale Weeks vs. Reporting Weeks: Durable Data Modeling

A product often has three levels of rules:

1. **Personal calendar display rule:** can follow `WeekFields.of(userLocale)`.
2. **Internal operations rule:** can be a company-defined `WeekFields`.
3. **Financial or standard reporting rule:** may mandate ISO regardless of `Locale`.

If every layer independently calls `WeekFields.of(Locale.getDefault())`, week numbers on dashboards can differ across servers, workers, batch jobs, and browsers. Put the week rule in **business configuration** and apply it consistently when grouping, querying, exporting, or paginating.

### When Storing Period Keys

Suppose you store weekly aggregated results. Keys should contain at least:

```text
weekRuleId + weekBasedYear + weekNumber
```

If all data always uses ISO, `weekRuleId` can be a constant documented in the schema. If multiple week rules are supported, never treat the pair `(2021,1)` under US and ISO as **the same week**.

You must also specify **`ZoneId`** if the raw data consists of timestamped events: an event at 23:30 UTC can fall on the **next local date** at a branch office, and thus belong to a different local week. `WeekFields` does not convert an `Instant` to a local date; it only applies week rules to the date you supply.

## 16. IsoFields.QUARTER_OF_YEAR and DAY_OF_QUARTER

`IsoFields` is not limited to weeks. It also provides ISO quarter fields:

- `QUARTER_OF_YEAR` returns quarters **1 through 4**.
- `DAY_OF_QUARTER` returns the ordinal day within the quarter.
- `QUARTER_YEARS` is the unit for adding/subtracting quarters.

For `2026-11-06`:

```text
Quarter:          Q4 (Oct–Dec)
Day of quarter:   37 (31 days of Oct + 6 days of Nov)
Quarter start:    2026-10-01
Plus 1 quarter:   2027-02-06
```

For `2024-02-29`, it is day **60** of quarter 1 due to the leap year.

**Limitation:** ISO quarters divide the calendar year into three-month blocks starting in months 1, 4, 7, and 10. A company with a **fiscal year starting in April** will have its own quarter rules. Do not use `IsoFields.QUARTER_OF_YEAR` as a fiscal quarter if reporting rules do not match ISO quarters.

### Quarter Addition vs. Week-Based-Year Addition Differ

`date.plus(1, IsoFields.QUARTER_YEARS)` adds one ISO quarter, equivalent to stepping three months per date logic. It differs from adding "91 days" because quarter lengths vary.

`date.plus(1, IsoFields.WEEK_BASED_YEARS)` alters the **week-based year**, attempting to preserve week number and day-of-week per the rule. If the target year has no week 53, the week number can be clamped down to week 52. Do not treat this operation as calendar `plusYears(1)`.

## 17. Complete Example 5 — Quarters, Day of Quarter, and WEEK_BASED_YEARS

File **`IsoQuarterAndWeekYearDemo.java`**:

```java
import java.time.*;
import java.time.temporal.*;

public class IsoQuarterAndWeekYearDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2026, 11, 6);
        LocalDate leapDay = LocalDate.of(2024, 2, 29);
        LocalDate week53 = LocalDate.of(2020, 12, 31);

        int quarter = date.get(IsoFields.QUARTER_OF_YEAR);
        int dayOfQuarter = date.get(IsoFields.DAY_OF_QUARTER);
        LocalDate quarterStart = date.with(
            IsoFields.DAY_OF_QUARTER, 1);
        LocalDate nextQuarterSameDay = date.plus(
            1, IsoFields.QUARTER_YEARS);
        LocalDate nextWeekBasedYear = week53.plus(
            1, IsoFields.WEEK_BASED_YEARS);

        check(quarter == 4 && dayOfQuarter == 37, "Q4 day 37");
        check(quarterStart.equals(LocalDate.of(2026, 10, 1)),
              "quarter start");
        check(nextQuarterSameDay.equals(LocalDate.of(2027, 2, 6)),
              "next quarter");
        check(leapDay.get(IsoFields.DAY_OF_QUARTER) == 60,
              "leap year quarter day");
        check(nextWeekBasedYear.equals(LocalDate.of(2021, 12, 30)),
              "week 53 clamped in 52-week year");

        System.out.println("quarter=" + quarter);
        System.out.println("dayOfQuarter=" + dayOfQuarter);
        System.out.println("quarterStart=" + quarterStart);
        System.out.println("plusOneQuarter=" + nextQuarterSameDay);
        System.out.println("leapDayOfQuarter=" +
            leapDay.get(IsoFields.DAY_OF_QUARTER));
        System.out.println("plusOneWeekBasedYear=" + nextWeekBasedYear);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 IsoQuarterAndWeekYearDemo.java
java IsoQuarterAndWeekYearDemo
```

**Verified stdout:**

```text
quarter=4
dayOfQuarter=37
quarterStart=2026-10-01
plusOneQuarter=2027-02-06
leapDayOfQuarter=60
plusOneWeekBasedYear=2021-12-30
PASS
```

**Detailed explanation of week-based-year addition:**

- `2020-12-31` is Thursday in **ISO 2020-W53**.
- Adding one `WEEK_BASED_YEARS` targets week-based year **2021**, yet ISO 2021 has only 52 weeks.
- Therefore the result is clamped to week 52, preserving Thursday, yielding **2021-12-30**.
- If a contract calls for "Dec 31 of next year", `WEEK_BASED_YEARS` is unsuitable; use the corresponding calendar-year operation.
- If a quarterly report uses a special fiscal calendar, `IsoFields.QUARTER_YEARS` may not express that rule either.

## 18. Building a Week Date Range Using WeekFields

Many systems need a week's date range for filtering or aggregating data. A clean approach is:

1. Choose `WeekFields` per contract (ISO or regional rule).
2. For `LocalDate date`, obtain the localized day of week via `date.get(rules.dayOfWeek())` (1..7).
3. Step back `localizedDow-1` days to get the **first day of the week**.
4. Take `start.plusWeeks(1)` as the **first day of the following week**, used as end-exclusive.

Example:

```java
// Illustrative snippet; rules is a WeekFields.
int localizedDow = date.get(rules.dayOfWeek());
LocalDate start = date.minusDays(localizedDow - 1);
LocalDate endExclusive = start.plusWeeks(1);
```

Use the half-open date interval **`[start,endExclusive)`** to avoid double-counting at week boundaries.

**Do not assume the start of a week is always Monday**, because `WeekFields` can be configured as Sunday-start or another rule. Do not blindly use `date.with(DayOfWeek.MONDAY)` for every locale if the week contract is not ISO.

### Example: One Date Falling in Two Different Ranges by Rule

For `2021-01-01`:

| Rule | Start inclusive | End exclusive |
| --- | --- | --- |
| ISO (Monday-start) | `2020-12-28` | `2021-01-04` |
| US (Sunday-start) | `2020-12-27` | `2021-01-03` |

Both ranges contain Jan 1, yet **the week boundaries differ**. Data grouped by week will differ accordingly.

## 19. Complete Example 6 — ISO and US Week Ranges

File **`IsoWeekRangeDemo.java`**:

```java
import java.time.*;
import java.time.temporal.*;
import java.util.*;

public class IsoWeekRangeDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static LocalDate startOfWeek(LocalDate date, WeekFields rules) {
        int localizedDow = date.get(rules.dayOfWeek());
        return date.minusDays(localizedDow - 1);
    }

    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2021, 1, 1);
        LocalDate isoStart = startOfWeek(date, WeekFields.ISO);
        LocalDate isoEndExclusive = isoStart.plusWeeks(1);
        WeekFields usRules = WeekFields.of(Locale.US);
        LocalDate usStart = startOfWeek(date, usRules);
        LocalDate usEndExclusive = usStart.plusWeeks(1);

        check(isoStart.equals(LocalDate.of(2020, 12, 28)),
              "ISO Monday");
        check(isoEndExclusive.equals(LocalDate.of(2021, 1, 4)),
              "ISO next Monday");
        check(usStart.equals(LocalDate.of(2020, 12, 27)),
              "US Sunday");
        check(usEndExclusive.equals(LocalDate.of(2021, 1, 3)),
              "US next Sunday");

        System.out.println("isoStart=" + isoStart);
        System.out.println("isoEndExclusive=" + isoEndExclusive);
        System.out.println("usStart=" + usStart);
        System.out.println("usEndExclusive=" + usEndExclusive);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 IsoWeekRangeDemo.java
java IsoWeekRangeDemo
```

**Verified stdout:**

```text
isoStart=2020-12-28
isoEndExclusive=2021-01-04
usStart=2020-12-27
usEndExclusive=2021-01-03
PASS
```

The code uses `WeekFields.dayOfWeek()` to compute the day position within the **chosen week**, avoiding separate branches for Monday-start and Sunday-start. The output also shows that the same `LocalDate` falls into different week ranges when grouping rules differ.

### Converting a Date Range into an Instant Range for Timestamp Queries

If the underlying data consists of **events with `Instant`** and reports define dates/weeks in a branch's local time, you need the **branch's `ZoneId`**:

```java
// Illustrative snippet; start/endExclusive are the week's LocalDates,
// and zone is the selected business ZoneId.
Instant from = start.atStartOfDay(zone).toInstant();
Instant until = endExclusive.atStartOfDay(zone).toInstant();

// Query events in [from, until).
```

This does not assume a local week always spans exactly **7 × 24 hours**, because if the week crosses a DST transition its real elapsed length can differ. `WeekFields` divides **calendar dates into weeks**; it does not resolve time zones or daylight saving shifts by itself.

## 20. WeekFields Is Neither ZoneId Nor Clock

Within the **Temporal and Clock** group, distinguish:

- `WeekFields`: defines **week boundaries and numbering**.
- `IsoFields`: **ISO** week and quarter fields/units.
- `ZoneId`: time-zone rules for determining **local date from an Instant**.
- `Clock`: time source for obtaining testable "now/today".
- `LocalDate`: a specific calendar date, to which `WeekFields` can be applied without `Clock`.

Example of processing a newly received event:

```java
// Illustrative snippet.
Clock clock = Clock.systemUTC();
Instant receivedAt = Instant.now(clock);
ZoneId branchZone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate branchDate = receivedAt.atZone(branchZone).toLocalDate();
WeekFields businessWeeks = WeekFields.ISO;

int weekYear = branchDate.get(businessWeeks.weekBasedYear());
int week = branchDate.get(businessWeeks.weekOfWeekBasedYear());
```

**Correct semantic order:** determine the instant → pick `ZoneId` to get the local date → apply week rules to that date. Do not take the week from the UTC date and treat it as the local-date week for every branch office.

In unit tests, pass `Clock.fixed(Instant.parse(...), ZoneId.of(...))` to fix "today" and test dates near midnight, Dec 31, and Jan 01. `Clock` does not replace `WeekFields`, and `WeekFields` is not a time zone.

## 21. Designing Weekly Reports and Storage Schemas

A weekly data aggregation model can use:

```text
ruleId = "ISO"
weekBasedYear = 2020
weekNumber = 53
startDateInclusive = 2020-12-28
endDateExclusive = 2021-01-04
```

This information is sufficient to communicate week semantics to downstream systems as long as the `ISO` rule is documented.

### Why Not Store Only startDate?

If you only store `startDate`, some problems can still identify the week from the 7-day span. However, if a report requires a label like "W53/2020", the system needs `WeekFields`. Storing or documenting **`ruleId`** avoids recomputing it with the viewer's rule.

### Why Not Store Only weekNumber?

Week 1 repeats every year and can start on different dates under different rules. A key like `week=1` does not uniquely identify a date range.

### What If You Need the First Day of a Week in a Week-Based Year?

Do not simply take Jan 01 and add `(weekNumber-1)×7`. Under ISO, week 1 can begin **in December of the prior year**. Use the ISO week-date formatter, `TemporalField` utilities, or anchor from Jan 4 and adjust per the rule, while validating week 53.

### What If Reports Have Custom Fiscal Weeks?

A business may have a **4-4-5** fiscal calendar, 52/53-week years, or weekly periods that do not match the ISO calendar. `WeekFields` models only **`firstDayOfWeek` and `minimalDaysInFirstWeek`** on a standard calendar. It is **not** a complete modeling tool for every kind of 4-4-5 fiscal calendar. If fiscal rules involve extra leap weeks, starting years on special business dates, or 4/4/5 periods, define a custom domain calendar/lookup table and verify every boundary.

## 22. Paginating, Querying, and Sorting Weekly Data

When an API returns weekly summaries, decide clearly:

- Sort by **weekBasedYear then weekNumber**, never mixing `calendarYear` with ISO week numbers.
- When the same report supports multiple week rules, sort/partition by **`ruleId`** before comparing week keys.
- Query events over half-open date/Instant intervals to prevent boundary double-counting.
- Data stored as UTC `Instant` can be converted to **local dates in the business `ZoneId`** before grouping by week.
- If weeks are computed in the **viewer's time zone**, results can change when a user switches zones; clarify that this is a presentation/report view rather than a global storage key.

An aggregation table can define a composite key:

```text
PRIMARY KEY (rule_id, week_based_year, week_number)
```

This is just a modeling pattern; real schemas need entity dimensions such as branch, report type, or effective period if applicable. The key rule is that a week must be identified by **both week-based year and week number within a clear rule**.

### Do Not Use Strings as Primary Ordering

Strings like `"2020-W53"` are useful as display labels, yet grouping/sorting logic should operate on **year numbers, week numbers, and rules** or validated date ranges. If accepting strings externally, parse strictly instead of slicing characters by position without validating week 53.

## 23. Common Mistakes and Fixes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Using `date.getYear()` as ISO week-year | Early/late-year dates can belong to another week-year | `IsoFields.WEEK_BASED_YEAR` |
| Using `WeekFields.ISO.weekOfYear()` instead of `weekOfWeekBasedYear` | Can return **week 0** | Choose the field matching grouping semantics |
| Using `YYYY-MM-dd` for calendar dates | `YYYY` is week-based year | `uuuu-MM-dd` or `ISO_LOCAL_DATE` |
| Assuming `YYYY-'W'ww-e` is always ISO | Pattern uses locale week rules | `ISO_WEEK_DATE` when stable ISO is needed |
| Allowing week 53 for every year | Not all ISO years have 53 weeks | Validate against the week-based year |
| Storing only `weekNumber` | Collides across years and week rules | Store `weekBasedYear` + rule |
| Getting week 1 from Jan 01 | ISO week 1 can start in previous December | Use ISO rules/`WeekFields` |
| Using `WeekFields.of(Locale.getDefault())` for standard reports | Server locale alters numbers | Use fixed business `WeekFields` |
| Thinking `Locale.US` means US time zone | `Locale` is not `ZoneId` | Separate time zone and week rule |
| Thinking `WeekFields` converts `Instant` to date | `WeekFields` operates on dates/Temporals | Derive `LocalDate` in `ZoneId` first |
| Assuming every week is exactly 168 hours | Across DST a local week can be shorter/longer | Filter `Instant` via `startOfDay(zone)` |
| Using `DayOfWeek.getValue()` as localized weekday number | ISO Monday=1 does not fit every locale | `rules.dayOfWeek()` |
| Thinking `weekOfMonth()` always starts at 1 | Can return 0 | Understand `minimalDays` |
| Adding `WEEK_BASED_YEARS` like calendar years | Different rules; week 53 may be clamped | Pick the semantically right `TemporalUnit` |
| Using `IsoFields.QUARTER_OF_YEAR` for all fiscal quarters | Fiscal years may start in different months | Dedicated fiscal calendar model |
| Grouping data by each viewer's rule and sharing one key | Same label `W01` covers different date spans | Attach `ruleId`, stay consistent |
| Not testing Dec 31 and Jan 01 | Bugs only surface at boundaries | Test week-year boundaries |
| Formatting/parsing week strings non-strictly | May accept invalid week 53 | `ISO_WEEK_DATE` or equivalent validation |
| Testing locale output character-for-character across all JDKs | Locale providers can vary | Test semantics, pin provider if needed |
| "Fixing" off-by-one week numbers with arbitrary `plusWeeks` | Masks broken week definitions | Specify exact `firstDay`/`minimalDays` |

## 24. Recommended Test Matrix

| Test | Expected |
| --- | --- |
| Mid-year date like `2026-11-06` | `IsoFields` week and `WeekFields.ISO` agree |
| `2020-12-31` | ISO `2020-W53-4` |
| `2021-01-01` | ISO `2020-W53-5` |
| `2021-01-04` | ISO `2021-W01-1` |
| ISO year 2020 | Has week 53 |
| ISO year 2021 | Week 53 rejected on parse |
| `DateTimeFormatter.ISO_WEEK_DATE` round-trip | Returns exact original `LocalDate` |
| Pattern `yyyy`/`uuuu` vs. `YYYY` | Calendar year differs from week-based year at boundary |
| `Locale.US` and `Locale.FRANCE` | Can differ in `firstDay`/`minimalDays` |
| Environment-dependent locale weeks | Tested or JDK/provider configured explicitly |
| `WeekFields.ISO.weekOfYear` on `2021-01-01` | 0 |
| `WeekFields.ISO.weekOfWeekBasedYear` same date | 53 |
| `WeekFields.ISO.weekOfMonth` at start of month | Can be 0 |
| `weekOfWeekBasedYear` + `weekBasedYear` | Correct period key pair |
| `WeekFields.dayOfWeek` US | Sunday=1, Friday=6 |
| `WeekFields.dayOfWeek` ISO | Monday=1, Friday=5 |
| ISO week range | `[2020-12-28, 2021-01-04)` |
| US week range | `[2020-12-27, 2021-01-03)` |
| Quarter of `2026-11-06` | Q4, day 37 of quarter |
| `2024-02-29` | Day 60 of Q1 |
| Adding one ISO `QUARTER_YEARS` | Equivalent to three months by date rules |
| Adding `WEEK_BASED_YEARS` from `2020-W53` | May clamp down to week 52 |
| Timestamp near UTC midnight | Local date and week may differ from UTC |
| Filtering a week with DST | Date range converted to `Instant` via `ZoneId`, not assuming 168 hours |
| Fiscal 4-4-5 | Do not use `WeekFields` as a full fiscal calendar |
| Multi-locale reports | Week rule predetermined, independent of viewer |

Tests around Jan 1 are especially important. Most dates during the year have identical calendar year and week-based year, so `YYYY`/`yyyy` bugs easily survive unnoticed for a long time.

## 25. Practice Exercises with Answers

**Exercise 1 — New Year's Day:** `2021-01-01` has year 2021. Under ISO, what are its week-based year and week?

**Answer:** week-based year **2020**, week **53**, day **5** of the ISO week. The ISO week-date is `2020-W53-5`.

**Exercise 2 — Two locales:** Use `WeekFields` for US and France on the same date `2021-01-01`. Why can the week-year results differ?

**Answer:** US typically uses Sunday-start and `minimalDays=1`, whereas France uses Monday-start and `minimalDays=4`. The same date belongs to **US 2021-W01** yet **ISO/France 2020-W53** under the tested rules.

**Exercise 3 — Grouping key:** An API stores `calendarYear=2021` and `isoWeek=53` for 2021-01-01. Which key is wrong?

**Answer:** Pairing `calendarYear` with ISO week. You must use **`weekBasedYear=2020`** if reporting under ISO.

**Exercise 4 — Week 0:** `weekOfYear()` for 2021-01-01 under ISO returns 0. Should you automatically change it to 1?

**Answer:** No. If you need weeks per week-based year, use `weekOfWeekBasedYear` with `weekBasedYear`. Week 0 has its own defined meaning in `weekOfYear`.

**Exercise 5 — Wrong format:** Formatting 2021-01-01 with `YYYY-MM-dd` under France yields `2020-01-01`. Why?

**Answer:** `Y` is the week-based year, while `M` and `d` are calendar month and day. This pattern mixes two year systems; use `uuuu-MM-dd` or `ISO_LOCAL_DATE`.

**Exercise 6 — Week 53:** A parser receives `2021-W53-5` per ISO. Is it valid?

**Answer:** No. ISO week-year 2021 does not have week 53; the strict `ISO_WEEK_DATE` parser rejects it.

**Exercise 7 — Data query:** A user wants events for the ISO week containing 2021-01-01 in Hanoi time. Which interval should you choose?

**Answer:** Take the date interval **`[2020-12-28, 2021-01-04)`**, convert both start-of-day boundaries with `ZoneId.of("Asia/Ho_Chi_Minh")` to `Instant`, and filter using the half-open interval.

**Exercise 8 — ISO quarter:** Which quarter and day-of-quarter does 2026-11-06 belong to?

**Answer:** Quarter 4, day **37**, with quarter start **2026-10-01**.

**Exercise 9 — 4-4-5 fiscal calendar:** A company requires a fiscal year made of 4-, 4-, and 5-week periods. Does `WeekFields` model this entire calendar by itself?

**Answer:** No. `WeekFields` only sets week boundaries and numbering via first-day/minimal-days; you need a dedicated fiscal calendar model for 4-4-5 years, extra weeks, and custom periods.

**Exercise 10 — Clock:** A job runs after UTC midnight yet before the branch's midnight. Should it use `LocalDate.now(Clock.systemUTC())` to compute the branch's week?

**Answer:** No, if reporting by local date. Obtain the `Instant`, convert it via the branch's `ZoneId`, and then apply the company's `WeekFields`.

## 26. Self-Check Questions

**1. Which day does an ISO week start on?**  
Monday.

**2. How many days in the new year does ISO week 1 require at minimum?**  
Four days.

**3. Which ISO week-year does `2021-01-01` belong to?**  
2020, week 53.

**4. Is `WeekFields.of(Locale.US)` required to return the same rules as `WeekFields.ISO`?**  
No. Locale rules can differ from ISO.

**5. Do `weekOfYear` and `weekOfWeekBasedYear` differ?**  
Yes. One counts within the calendar year, the other within the week-based year.

**6. Why can `weekOfYear` be 0?**  
Because early days of the year do not yet form a week 1 with the minimum required days under the active rule.

**7. Why should pattern `YYYY` not be used for calendar dates?**  
Because `Y` represents the week-based year, which can differ from the calendar year around boundaries.

**8. When should `DateTimeFormatter.ISO_WEEK_DATE` be used?**  
When communicating or parsing **ISO week-dates** that are explicitly specified.

**9. Does every ISO year have 53 weeks?**  
No, most have 52 weeks.

**10. Does `WeekFields` automatically resolve DST/ZoneId for an `Instant`?**  
No. You must convert the `Instant` to a `LocalDate` in the business `ZoneId` first.

**11. What fields does `IsoFields` provide besides weeks?**  
Quarter of year, day of quarter, and the unit for adding quarters.

**12. Is adding one `WEEK_BASED_YEARS` always the same as `plusYears(1)`?**  
No. Week-based years can have 52 or 53 weeks, and addition follows ISO week-date logic.

**13. When generating ISO weekly reports, should you rely on the server's default `Locale`?**  
No. Use `WeekFields.ISO`/`IsoFields` explicitly.

**14. For a week containing DST, can you take `startInstant.plus(Duration.ofHours(168))` as the end?**  
No, if you want a local calendar week. Use the start of day of the following week in the `ZoneId`.

## Official Java SE 8 Documentation

- [WeekFields](https://docs.oracle.com/javase/8/docs/api/java/time/temporal/WeekFields.html): first day, minimal days, day/week/month/year fields, and week-based year.
- [IsoFields](https://docs.oracle.com/javase/8/docs/api/java/time/temporal/IsoFields.html): ISO weeks, week-based year, quarters, day-of-quarter, `WEEK_BASED_YEARS`/`QUARTER_YEARS`.
- [TemporalField](https://docs.oracle.com/javase/8/docs/api/java/time/temporal/TemporalField.html): date-time field interface.
- [TemporalUnit](https://docs.oracle.com/javase/8/docs/api/java/time/temporal/TemporalUnit.html): unit for temporal addition/subtraction.
- [LocalDate](https://docs.oracle.com/javase/8/docs/api/java/time/LocalDate.html): `get`/`with`/`plus` and calendar date arithmetic.
- [DayOfWeek](https://docs.oracle.com/javase/8/docs/api/java/time/DayOfWeek.html): ISO weekdays, Monday=1 through Sunday=7.
- [DateTimeFormatter](https://docs.oracle.com/javase/8/docs/api/java/time/format/DateTimeFormatter.html): `ISO_WEEK_DATE`, `ISO_LOCAL_DATE`, and `Y`/`y`/`u` pattern differences.
- [Clock](https://docs.oracle.com/javase/8/docs/api/java/time/Clock.html): testable time source.
- [ZoneId](https://docs.oracle.com/javase/8/docs/api/java/time/ZoneId.html): converting `Instant` to local date before computing weeks.
- [Locale](https://docs.oracle.com/javase/8/docs/api/java/util/Locale.html): regional conventions, not synonymous with time zone.

**Remember:** a single date can have a **calendar year different from its week-based year**. When needing ISO weeks, use `IsoFields.WEEK_BASED_YEAR` alongside `WEEK_OF_WEEK_BASED_YEAR` or `WeekFields.ISO`; when needing locale or business weeks, choose `WeekFields` with explicit **`firstDayOfWeek` + `minimalDaysInFirstWeek`**. Do not mix `getYear()` with ISO week numbers, do not use `YYYY-MM-dd` for calendar dates, do not assume every year has week 53, and do not assume a local week is always exactly 168 elapsed hours.
