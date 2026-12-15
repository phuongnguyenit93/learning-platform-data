# Distinguishing Year `u`, `y`, and Week-Based Year `Y` in Java `DateTimeFormatter`

## Lesson Objectives

In Java, the three pattern letters **`u`**, **`y`**, and **`Y`** in `DateTimeFormatter` are **not synonymous**. For most modern Common Era dates, `uuuu` and `yyyy` print the same number; however, when handling year 0, BCE years, strict parsing, or week-based calendars, their differences become critical. Capitalizing a single letter by mistake can cause a system to tag **2020-12-31** with a different year in reports, data keys, or exported date strings.

This lesson belongs to the **Date-Time Formatting** topic of Java 8, focusing on APIs **that remain applicable today** in `java.time`. After studying it, you will be able to:

1. Explain **`u` = proleptic year (`YEAR`)**, **`y` = year-of-era (`YEAR_OF_ERA`)**, and **`Y` = localized week-based-year**.
2. Use **`uuuu-MM-dd`** properly for ISO calendar dates where years can cross the 1 BCE/1 CE boundary; use **`G`** when an era must be expressed alongside year-of-era.
3. Understand why Java uses **year 0** for 1 BCE and **year -1** for 2 BCE in the ISO proleptic model.
4. Distinguish **the year of a calendar date** from **the year containing a week computed under week rules**, especially around Dec 29–31 and Jan 1–3.
5. Understand **`WeekFields`**, first day of week, minimal days in the first week, and why **`Y` depends on `Locale`**.
6. Use **`w`** (week of week-based-year) and **`e`** (localized day of week) properly with `Y`; do not confuse `w` with **`W`** (week-of-month).
7. Parse ISO dates with **`ResolverStyle.STRICT`** intentionally; recognize why `yyyy-MM-dd` without an era can fail under STRICT.
8. Use **`DateTimeFormatter.ISO_LOCAL_DATE`**, **`ISO_WEEK_DATE`**, **`IsoFields`**, or **`WeekFields.ISO`** for APIs/reports requiring stable ISO rules.
9. Avoid mislabeling years in weekly reports, storage keys, data partitioning, cross-timezone calendar handling, and `Locale` changes.
10. Run Java 17+ programs demonstrating outputs, parsing, and tests at year boundaries.

**Version:** `DateTimeFormatter`, `WeekFields`, `IsoFields`, `ResolverStyle`, and `LocalDate` are Java 8 APIs that remain supported in modern JDKs. Examples use these APIs and compile with **`javac --release 17`**; no legacy date-time formatting solutions are needed.

## 1. Quick comparison table: lowercase and uppercase carry different meanings

| Pattern letter | Temporal field | Meaning | Question it answers |
|---|---|---|---|
| **`u`** | `ChronoField.YEAR` | Proleptic year (year on a continuous axis) | Which ISO year does the date belong to, including year 0 and negatives? |
| **`y`** | `ChronoField.YEAR_OF_ERA` | Year-of-era | Which year number is it within an era? |
| **`Y`** | `WeekFields.weekBasedYear()` per `Locale` | Week-based-year | Which week-year is the week containing this date assigned to? |
| **`G`** | `ChronoField.ERA` | Era | BC or AD, or era name per chronology? |
| **`w`** | Week-of-week-based-year per `Locale` | Week number within week-based-year | Which week number is it in the week-based-year? |
| **`W`** | Week-of-month per `Locale` | Week of month | Which week number is it according to month rules? |
| **`e`** | Localized day-of-week | Day of week per `Locale` | Which day number is it if the week starts per that `Locale`? |
| **`E`** | Text day-of-week | Weekday name | Mon, Tue, or localized equivalent |

**`Y`** and **`y`** are completely different: **`Y`** does not mean "uppercase YEAR to print four prettier digits"; it is the **week-based year**. Likewise, **`u`** is not a newer version of **`Y`**. Each letter selects a different temporal field.

Pattern strings:

~~~java
// Code snippet; requires importing java.time.format.DateTimeFormatter.
DateTimeFormatter calendar =
        DateTimeFormatter.ofPattern("uuuu-MM-dd");
DateTimeFormatter eraYear =
        DateTimeFormatter.ofPattern("G yyyy-MM-dd");
DateTimeFormatter weekDate =
        DateTimeFormatter.ofPattern("YYYY-'W'ww-e");
~~~

The first line formats a **calendar date**; the second formats **era + year-of-era**; the third formats **week-based-year + week + localized day-of-week**. When using `Y`/`w`/`e`, you must explicitly specify the `Locale` or week rules.

### One date can have two different year numbers with zero contradiction

The date **2019-12-30** is in calendar year 2019, yet it is **Monday of week 1 of ISO week-based-year 2020**:

~~~text
ISO calendar date:      2019-12-30
Calendar year (u):      2019
Year in era (y):        2019 AD
ISO week-based-year:    2020
ISO week number:        01
ISO day-of-week:        1 (Monday)

ISO week date:          2020-W01-1
~~~

The actual date is still **December 30, 2019**. The value `2020` in the week date specifies **the year of the week**, not that the calendar jumped to December 30, 2020.

## 2. `u` — proleptic year in the ISO calendar

**`u`** is the proleptic year, corresponding to **`ChronoField.YEAR`**. In the default ISO chronology:

- 2024 CE is year `u=2024`.
- 1 CE is `u=1`.
- 1 BCE is `u=0`.
- 2 BCE is `u=-1`.
- 3 BCE is `u=-2`.

**Proleptic** means the year axis extends continuously backward into the past; it includes a **year 0** in `java.time`'s ISO numbering system. This is useful for calendar arithmetic and mapping BCE dates, though it differs from the traditional "1 BCE" notation.

Example:

~~~java
// Code snippet: requires importing java.time.LocalDate.
LocalDate oneBce = LocalDate.of(0, 1, 1);
LocalDate twoBce = LocalDate.of(-1, 1, 1);
~~~

These two values are **not errors**, because `LocalDate` supports the proleptic ISO calendar within its API range. With **`uuuu-MM-dd`**, year 0 prints as **`0000`**, and year -1 prints as **`-0001`**.

### When should you use `uuuu`?

- When creating a **full-year ISO calendar date** format.
- When parsing with **`ResolverStyle.STRICT`** without an era.
- When needing to consistently distinguish dates with proleptic year 0 or negative years.
- When building a `LocalDate` "calendar date" storage key rather than a "week-based-year" key.

An even safer choice than manual patterns for ISO dates is **`DateTimeFormatter.ISO_LOCAL_DATE`** or **`LocalDate.toString()`**. They express ISO calendar-date semantics directly and avoid mistyping `Y` for `y`/`u`.

**Note:** Four letters **`uuuu`** do not restrict years to `0000..9999`; a proleptic year with magnitude larger than four digits can be formatted with a sign and extra digits per `DateTimeFormatter` rules. Do not enforce a four-digit regex if your business range requires very distant years.

## 3. `y` — year-of-era must be understood alongside `G`

**`y`** is **year-of-era**, corresponding to `ChronoField.YEAR_OF_ERA`. It answers "which year number within this era?", **not** a signed year across the BCE/CE axis.

In the ISO chronology:

| `LocalDate` | `u` (`YEAR`) | `y` (`YEAR_OF_ERA`) | `G` (`ERA` with English locale) |
|---|---:|---:|---|
| 2024-01-01 | 2024 | 2024 | AD |
| 0001-01-01 | 1 | 1 | AD |
| 0000-01-01 | 0 | 1 | BC |
| -0001-01-01 | -1 | 2 | BC |

Thus both **1 CE** and **1 BCE** have `y=1`. If you only store or display **`yyyy`** without **`G`** in a domain supporting BCE, era information is lost. The pattern **`G yyyy-MM-dd`** distinguishes `BC 0001-01-01` from `AD 0001-01-01`.

### `y` and `u` usually match for modern data

For dates like `2024-01-01` in ISO/AD, both **`yyyy`** and **`uuuu`** print `2024`. That is why mistakes easily slip past unit tests that only use modern dates. However, two formatters producing identical output on positive modern dates **does not prove** the two patterns are equivalent in every context.

### Why does Java have year 0 while the BC era starts at 1?

Proleptic year is a signed/zero/positive axis that simplifies year-based algorithms. Year-of-era is how human readers pair a year with an era name; the BCE/CE system has no "0 BCE." Under the ISO chronology, the relationship can be understood as:

~~~text
Proleptic YEAR >= 1: era AD, YEAR_OF_ERA = YEAR

Proleptic YEAR <= 0: era BC, YEAR_OF_ERA = 1 - YEAR

Example YEAR =  0 => 1 BCE
        YEAR = -1 => 2 BCE
~~~

**Do not blindly apply the ISO formula** to every chronology. `DateTimeFormatter` can use another chronology; when displaying a different calendar system, era meaning and year-of-era numbering follow that chronology.

## 4. Complete example 1 — `u` and `y` across the BCE/CE boundary

Create **`YearLettersDemo.java`**:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class YearLettersDemo {
    public static void main(String[] args) {
        DateTimeFormatter formatter =
                DateTimeFormatter.ofPattern(
                        "uuuu | yyyy | G yyyy", Locale.ENGLISH);

        LocalDate modern = LocalDate.of(2024, 1, 1);
        LocalDate firstCe = LocalDate.of(1, 1, 1);
        LocalDate firstBce = LocalDate.of(0, 1, 1);
        LocalDate secondBce = LocalDate.of(-1, 1, 1);

        System.out.println("modern=" + modern.format(formatter));
        System.out.println("firstCE=" + firstCe.format(formatter));
        System.out.println("firstBCE=" + firstBce.format(formatter));
        System.out.println("secondBCE=" + secondBce.format(formatter));
    }
}
~~~

Compile and run:

~~~text
javac --release 17 YearLettersDemo.java
java YearLettersDemo
~~~

Stdout:

~~~text
modern=2024 | 2024 | AD 2024
firstCE=0001 | 0001 | AD 0001
firstBCE=0000 | 0001 | BC 0001
secondBCE=-0001 | 0002 | BC 0002
~~~

Explanation:

1. For modern years, `u` and `y` print the same number.
2. Proleptic year 0 (1 BCE) is printed by `uuuu` as `0000`, whereas `yyyy` prints `0001`; `G` is required to know this `0001` is BC.
3. Proleptic year -1 is 2 BCE, so `yyyy` produces `0002`.
4. `Locale.ENGLISH` is used solely to fix the `AD`/`BC` text in stdout; proleptic year and era logic are determined by the chronology.

**Application:** If data only has ISO dates and needs a full round-trip, pick **`uuuu-MM-dd`**. If you want to print dates in historical BCE/CE phrasing, pick **`G yyyy-MM-dd`** with an explicit `Locale`.

## 5. `Y` — week-based-year is not the calendar year

**Uppercase `Y`** represents the **week-based-year**. A week must belong to **a single** week-year, even if its seven days span two different calendar years.

To determine week 1 and the week-based-year, two rules are required:

1. **Which day of the week** does the week start on?
2. **At least how many days** of the first week must fall in the new calendar year?

Java represents these via **`WeekFields`**. For **`WeekFields.ISO`**:

- Weeks start on **Monday**.
- The first week must have **at least 4 days** in the new year.
- This is the ISO-8601 rule; often described as "the week containing January 4" or "the week containing the first Thursday of the year."
- An ISO week has seven days, numbered Monday=1 through Sunday=7.
- Some week-years have **52** weeks, and some have **53** weeks.

Year-end examples:

~~~text
2019-12-29 (Sun) -> 2019-W52-7
2019-12-30 (Mon) -> 2020-W01-1
2019-12-31 (Tue) -> 2020-W01-2
2020-01-01 (Wed) -> 2020-W01-3

2020-12-31 (Thu) -> 2020-W53-4
2021-01-01 (Fri) -> 2020-W53-5
2021-01-03 (Sun) -> 2020-W53-7
2021-01-04 (Mon) -> 2021-W01-1
~~~

**2021-01-01** has `u=2021`, yet ISO week-based-year=`2020`. Therefore, using `Y` to output **calendar date** data easily attaches the wrong year label; it is only right when you are genuinely working with **weeks**.

### `Y` does not default to ISO in every `Locale`

In `DateTimeFormatter.ofPattern`, week-based-year fields **follow the `Locale`**. Many setups in the United States use:

- Sunday as the first day of the week.
- Only 1 minimal day in the new year required for the first week.

That is the **`WeekFields.SUNDAY_START`** rule (Sunday, `minimalDays=1`), different from ISO. `Locale.US` typically uses that rule; `Locale.UK` typically uses Monday/`minimalDays=4`. This can change `Y` and `w` on dates around the turn of the year.

**Reproducibility note:** Week configuration for a `Locale` comes from JDK/provider locale data and can be updated. If a system requires an **ISO contract invariant across machines**, prefer **`WeekFields.ISO`, `IsoFields`, or `DateTimeFormatter.ISO_WEEK_DATE`** rather than implicitly relying on the default `Locale`.

## 6. `WeekFields`, `IsoFields`, and week-number fields

Do not equate the following fields:

- **`WeekFields.ISO.weekBasedYear()`**: ISO week-based year.
- **`WeekFields.ISO.weekOfWeekBasedYear()`**: week number **within the week-based-year**, from 1 to 52/53.
- **`WeekFields.ISO.weekOfYear()`**: week number **inside the calendar year**, which can be week 0 at the start of the year; **different** from `weekOfWeekBasedYear`.
- **`WeekFields.ISO.dayOfWeek()`**: day of week under ISO rules.
- **`IsoFields.WEEK_BASED_YEAR`** and **`IsoFields.WEEK_OF_WEEK_BASED_YEAR`**: fixed ISO-8601 fields, convenient for reporting code.
- **`ChronoField.DAY_OF_WEEK`**: ISO day of week, Monday=1 to Sunday=7.

Ways to read the fields:

~~~java
// Code snippet; requires importing java.time.temporal.*.
LocalDate date = LocalDate.of(2021, 1, 1);

int calendarYear = date.getYear();
int isoWeekYear = date.get(IsoFields.WEEK_BASED_YEAR);
int isoWeekNumber =
        date.get(IsoFields.WEEK_OF_WEEK_BASED_YEAR);
int isoDayNumber =
        date.get(ChronoField.DAY_OF_WEEK);
~~~

The values are `calendarYear=2021`, `isoWeekYear=2020`, `isoWeekNumber=53`, `isoDayNumber=5`.

### A look-alike name trap

**`weekOfYear()`** in `WeekFields` is **not** `weekOfWeekBasedYear()`. `weekOfYear` tries to divide weeks inside calendar-year boundaries, so **week 0** can appear; whereas `weekOfWeekBasedYear` computes by week-year and can span across the Dec 31 boundary. For ISO week-date reporting, you must use **`weekOfWeekBasedYear`** or **`IsoFields.WEEK_OF_WEEK_BASED_YEAR`**.

## 7. Complete example 2 — comparing ISO and US week-years at year boundaries

Create **`WeekBoundaryDemo.java`**:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class WeekBoundaryDemo {
    public static void main(String[] args) {
        DateTimeFormatter iso = DateTimeFormatter.ISO_WEEK_DATE;
        DateTimeFormatter us = DateTimeFormatter.ofPattern(
                "YYYY-'W'ww-e", Locale.US);

        LocalDate[] days = {
                LocalDate.of(2018, 12, 30),
                LocalDate.of(2018, 12, 31),
                LocalDate.of(2019, 12, 29),
                LocalDate.of(2019, 12, 30),
                LocalDate.of(2020, 12, 31),
                LocalDate.of(2021, 1, 1),
                LocalDate.of(2022, 1, 1)
        };

        for (LocalDate day : days) {
            System.out.println(day
                    + " ISO=" + day.format(iso)
                    + " US=" + day.format(us));
        }
    }
}
~~~

Run:

~~~text
javac --release 17 WeekBoundaryDemo.java
java WeekBoundaryDemo
~~~

Stdout (under tested JDK 17 locale rules):

~~~text
2018-12-30 ISO=2018-W52-7 US=2019-W01-1
2018-12-31 ISO=2019-W01-1 US=2019-W01-2
2019-12-29 ISO=2019-W52-7 US=2020-W01-1
2019-12-30 ISO=2020-W01-1 US=2020-W01-2
2020-12-31 ISO=2020-W53-4 US=2021-W01-5
2021-01-01 ISO=2020-W53-5 US=2021-W01-6
2022-01-01 ISO=2021-W52-6 US=2022-W01-7
~~~

Key takeaways:

1. **2018-12-30** has ISO week-year 2018, yet US week-year 2019.
2. **2019-12-29** belongs to ISO `2019-W52`, yet US `2020-W01`.
3. **2020-12-31** belongs to ISO `2020-W53`, yet US `2021-W01`.
4. **2021-01-01** belongs to ISO week 53 of 2020, whereas the US week already belongs to 2021.
5. In US rules, pattern `e` has Sunday=1; in ISO, Monday=1. Thus the two strings do not just differ in `Y`/`w`—they also differ in weekday numbering `e`.

**Do not mix** the year from one locale with the week number from another locale: for example, taking `Y` from US and `w` from ISO produces an incorrect or inconsistent key.

## 8. Why is `YYYY-MM-dd` a serious bug?

A common anti-pattern when intending to format a **calendar date** is:

~~~java
// COUNTER-EXAMPLE if the intent is a calendar date:
DateTimeFormatter wrong = DateTimeFormatter.ofPattern(
        "YYYY-MM-dd", Locale.US);
String printed = LocalDate.of(2020, 12, 31).format(wrong);
~~~

Under US week rules, **`printed` is `2021-12-31`**, even though the original `LocalDate` is `2020-12-31`. The month and day come from the original calendar date, **while `Y` takes the week-based year**. The string is a mix of fields from different temporal coordinate systems.

If used to name files, partition tables, build Redis keys, compute digital signatures, generate URLs, or write logs, the same date can get tagged with the wrong year at the boundary. When parsing back, combining `Y` with `M`/`d` is also **not a valid set of fields** to recover a calendar date via the resolver; do not rely on formatting "working" and assume round-tripping will be right.

**Right when needing a calendar date:**

~~~java
// Snippet:
String safe = LocalDate.of(2020, 12, 31)
        .format(DateTimeFormatter.ISO_LOCAL_DATE);
// "2020-12-31"
~~~

Or use the pattern `uuuu-MM-dd` with ISO chronology and appropriate parsing rules.

**Right when needing an ISO week date:**

~~~java
// Snippet:
String weekDate = LocalDate.of(2020, 12, 31)
        .format(DateTimeFormatter.ISO_WEEK_DATE);
// "2020-W53-4"
~~~

**Do not treat the two strings as serving the same purpose.** A calendar date gives year-month-day; an ISO week date gives week-year, week, and weekday.

## 9. Related patterns: `Y`, `w`, `W`, `e`, `E`, and `G`

Some mistakes related to letter casing:

| Pattern | Meaning | Warning |
|---|---|---|
| `uuuu-MM-dd` | Proleptic calendar year + month + day | Appropriate for ISO `LocalDate` |
| `yyyy-MM-dd` | Year-of-era + month + day | Without `G`, may fail to resolve in STRICT |
| `G yyyy-MM-dd` | Era + year-of-era + month + day | Can distinguish BCE/CE |
| `YYYY-'W'ww-e` | Localized week-year + week + localized day-of-week | Requires explicit `Locale` |
| `YYYY-'W'ww` | Year + week, without weekday | Does not identify a single day |
| `YYYY-MM-dd` | Week-year combined with calendar month/day | Wrong intent if only a calendar date is needed |
| `W` | Week-of-month | Cannot substitute for `w` |
| `w` | Week-of-week-based-year | Must be paired with the matching week-year |
| `e` | Localized weekday number | Sunday can be 1 in US |
| `E` | Day-of-week name | Mon, Tue, ... per `Locale` |
| `G` | Era | BC/AD with ISO + English |

### `Y` is not automatically the ISO year in every environment

A formatter like `DateTimeFormatter.ofPattern("YYYY-'W'ww-e")` **without passing a `Locale`** picks up the environment's default `Locale`. Running on machines configured with `Locale.US` and `Locale.UK` can produce different week-years or weekday numbers.

When needing fixed data exchange between systems, use **`DateTimeFormatter.ISO_WEEK_DATE`**. If a different policy is needed, use **`WeekFields.of(DayOfWeek, minimalDays)`** so the rule is an application decision rather than an accident of the environment.

## 10. Parsing vs. formatting: `uuuu` and `yyyy` under STRICT

`DateTimeFormatter` performs both **parsing text into fields** and **resolving fields into a meaningful date**. These two steps are not the same.

**`u` = `YEAR`** can directly provide the proleptic year for `LocalDate`. **`y` = `YEAR_OF_ERA`** supplies the year within an era, so if **`G`/`ERA` is absent from the input**, under `STRICT` mode the resolver does not know whether it is BCE or CE.

Example:

~~~java
// Code snippet; requires importing java.time.format.* and java.util.Locale.
DateTimeFormatter strictU = DateTimeFormatter
        .ofPattern("uuuu-MM-dd", Locale.ENGLISH)
        .withResolverStyle(ResolverStyle.STRICT);

DateTimeFormatter strictY = DateTimeFormatter
        .ofPattern("yyyy-MM-dd", Locale.ENGLISH)
        .withResolverStyle(ResolverStyle.STRICT);
~~~

With input **`2024-02-29`**:

- `LocalDate.parse(input, strictU)` **succeeds** because `YEAR=2024` and the date is valid.
- `LocalDate.parse(input, strictY)` **fails** when resolving to `LocalDate` because `YEAR_OF_ERA=2024` has no `ERA` under STRICT.
- Using **`G yyyy-MM-dd`** and an input with an era, such as **`BC 0001-01-01`**, supplies enough data to resolve to proleptic year 0.

### Default `ResolverStyle.SMART` can mask the difference

`DateTimeFormatter.ofPattern` defaults to **`ResolverStyle.SMART`**. In the ISO chronology, SMART can infer AD when a positive year-of-era lacks an era; hence many applications parse `yyyy-MM-dd` successfully for modern dates.

SMART can also **adjust nonexistent dates**. For instance, `2023-02-29` can be adjusted to `2023-02-28` when parsed with a year/month/day pattern under SMART. If the API contract demands strictly valid dates, you need STRICT and the right year field letter.

**Recommendation:** When strictly validating ISO calendar date inputs, use **`DateTimeFormatter.ISO_LOCAL_DATE`**, or **`uuuu-MM-dd`** with `ResolverStyle.STRICT`. Use **`G yyyy-MM-dd`** when the input genuinely expresses year-of-era with an era name.

## 11. Complete example 3 — strict parsing, SMART, and era

Create **`StrictYearParsingDemo.java`**:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;

public class StrictYearParsingDemo {
    public static void main(String[] args) {
        DateTimeFormatter strictU = DateTimeFormatter
                .ofPattern("uuuu-MM-dd", Locale.ENGLISH)
                .withResolverStyle(ResolverStyle.STRICT);

        DateTimeFormatter strictY = DateTimeFormatter
                .ofPattern("yyyy-MM-dd", Locale.ENGLISH)
                .withResolverStyle(ResolverStyle.STRICT);

        DateTimeFormatter strictEra = DateTimeFormatter
                .ofPattern("G yyyy-MM-dd", Locale.ENGLISH)
                .withResolverStyle(ResolverStyle.STRICT);

        DateTimeFormatter smartY = DateTimeFormatter
                .ofPattern("yyyy-MM-dd", Locale.ENGLISH);

        System.out.println("strictU="
                + LocalDate.parse("2024-02-29", strictU));

        try {
            LocalDate.parse("2024-02-29", strictY);
        } catch (DateTimeParseException expected) {
            System.out.println("strictY=DateTimeParseException");
        }

        System.out.println("smartY="
                + LocalDate.parse("2024-02-29", smartY));
        System.out.println("smartAdjusted="
                + LocalDate.parse("2023-02-29", smartY));

        System.out.println("bce="
                + LocalDate.parse("BC 0001-01-01", strictEra));

        try {
            LocalDate.parse("2023-02-29", strictU);
        } catch (DateTimeParseException expected) {
            System.out.println("badLeap=DateTimeParseException");
        }
    }
}
~~~

Run:

~~~text
javac --release 17 StrictYearParsingDemo.java
java StrictYearParsingDemo
~~~

Stdout:

~~~text
strictU=2024-02-29
strictY=DateTimeParseException
smartY=2024-02-29
smartAdjusted=2023-02-28
bce=0000-01-01
badLeap=DateTimeParseException
~~~

**Read closely:**

1. `uuuu` with STRICT supplies `YEAR` and verifies leap year 2024.
2. `yyyy` with STRICT lacks an era, so it is insufficient to construct a `LocalDate`.
3. Default SMART with `yyyy` accepts valid dates and can **adjust** nonexistent `2023-02-29` to `2023-02-28`.
4. `G` + `yyyy` provides both BC and `year-of-era=1`, recovering proleptic year 0.
5. STRICT with `uuuu` rejects `2023-02-29`.

The decision is about **what kind of data you want to accept**, not that "`uuuu` is always better than `yyyy`." When the domain genuinely uses an era-based chronology, `y` and `G` carry the right meaning. For ISO `LocalDate` without an era, `uuuu` is more suitable.

## 12. Parsing week dates: identical text can mean two different dates

The pattern **`YYYY-'W'ww-e`** uses year, week, and day-of-week **by `Locale`**. Since `e` also depends on `Locale`, the exact same string **`2020-W01-1`** can be interpreted differently:

- Under ISO/UK rules: week 1 of 2020 starts **Monday 2019-12-30**; `e=1` is Monday.
- Under US rules: week 1 of 2020 starts **Sunday 2019-12-29**; `e=1` is Sunday.

Therefore, never serialize a localized week date without documenting **which week rules were applied**.

### Safe solution for ISO weeks

`DateTimeFormatter.ISO_WEEK_DATE` supports formatting and parsing ISO week dates. Example:

~~~java
// Snippet:
LocalDate date = LocalDate.parse(
        "2020-W01-1", DateTimeFormatter.ISO_WEEK_DATE);
// Resulting LocalDate is 2019-12-30.
~~~

This formatter uses the ISO week system rather than US/UK defaults. It is designed to keep year-of-week, week number, and ISO day-of-week consistent.

### STRICT mode for week 53

Not every week-based-year has week 53. ISO week-based-year 2020 has week 53, whereas 2021 does not. Strict parsing of a string like **`2021-W53-1`** with `ISO_WEEK_DATE` will fail. Do not arbitrarily allow week 53 to roll over into the next year if the data represents a reporting key or business schedule.

## 13. Complete example 4 — same week-date string, two Locales

Create **`LocaleWeekParsingDemo.java`**:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;

public class LocaleWeekParsingDemo {
    public static void main(String[] args) {
        DateTimeFormatter uk = DateTimeFormatter
                .ofPattern("YYYY-'W'ww-e", Locale.UK)
                .withResolverStyle(ResolverStyle.STRICT);

        DateTimeFormatter us = DateTimeFormatter
                .ofPattern("YYYY-'W'ww-e", Locale.US)
                .withResolverStyle(ResolverStyle.STRICT);

        String text = "2020-W01-1";
        System.out.println("ISO="
                + LocalDate.parse(text, DateTimeFormatter.ISO_WEEK_DATE));
        System.out.println("UK=" + LocalDate.parse(text, uk));
        System.out.println("US=" + LocalDate.parse(text, us));

        try {
            LocalDate.parse("2021-W53-1",
                    DateTimeFormatter.ISO_WEEK_DATE);
        } catch (DateTimeParseException expected) {
            System.out.println("invalidISOWeek=DateTimeParseException");
        }
    }
}
~~~

Run:

~~~text
javac --release 17 LocaleWeekParsingDemo.java
java LocaleWeekParsingDemo
~~~

Stdout:

~~~text
ISO=2019-12-30
UK=2019-12-30
US=2019-12-29
invalidISOWeek=DateTimeParseException
~~~

The ISO/UK lines and the US line differ by **one day** despite identical input strings. This is especially hazardous when one service formats with `Locale.US` while another parses with `Locale.UK`. If a protocol needs reliably exchangeable week dates, standardize on `ISO_WEEK_DATE` or publish the protocol's explicit `WeekFields` rules.

## 14. ISO week-based years can have week 53

Many people assume every year has 52 weeks. In the ISO week-based calendar, however, some years have **53** weeks.

Examples:

- ISO week-year 2019 has 52 weeks.
- ISO week-year 2020 has 53 weeks.
- ISO week-year 2021 has 52 weeks.
- 2020-12-31 belongs to `2020-W53`.
- 2021-01-01 still belongs to `2020-W53`.
- 2021-01-04 is `2021-W01`.

**Do not hardcode maximum weeks = 52** when validating a week-based-year. Read the week number field from `LocalDate`/`IsoFields`, or use `ISO_WEEK_DATE` with a STRICT resolver to validate valid weeks of the year.

### `WeekFields.ISO` vs. `IsoFields`

Two direct ways to compute ISO week year/week:

~~~java
// Snippet:
int yearA = date.get(IsoFields.WEEK_BASED_YEAR);
int weekA = date.get(IsoFields.WEEK_OF_WEEK_BASED_YEAR);

int yearB = date.get(WeekFields.ISO.weekBasedYear());
int weekB = date.get(WeekFields.ISO.weekOfWeekBasedYear());
~~~

For `LocalDate` and ISO rules, the two pairs yield the same week-year and week-number information. **`IsoFields`** expresses ISO fields directly; **`WeekFields`** also permits other rules, such as starting the week on Sunday and requiring 1 minimal day.

### Transparent custom week rules

~~~java
// Snippet:
WeekFields sundayRules = WeekFields.of(
        DayOfWeek.SUNDAY, 1);

int customWeekYear = date.get(sundayRules.weekBasedYear());
int customWeekNo = date.get(sundayRules.weekOfWeekBasedYear());
~~~

This approach makes the system's conditions explicit rather than depending on the runtime's default `Locale`.

## 15. Application: creating weekly grouping keys without corrupting calendar dates

A common reporting mistake is building a week key using **`yyyy-ww`**. Year-of-era is a calendar year, whereas `w` is the week number of the week-based-year; the two fields can conflict around New Year. Another mistake is using **`YYYY-MM-dd`** as a date key.

**Proper pattern when ISO weekly grouping is needed:**

1. Resolve each event into a **`LocalDate` in the reporting time zone**.
2. From that `LocalDate`, extract **`IsoFields.WEEK_BASED_YEAR`** and **`IsoFields.WEEK_OF_WEEK_BASED_YEAR`**.
3. Combine them into a structured key or consistent format: e.g., `2020-W53`.
4. Do not mix calendar month/day into a key containing `Y`.
5. Do not take `WeekFields` from one `Locale` and combine it with `e`/`w` from another `Locale`.

If an event is stored as an `Instant`, you must decide the **business `ZoneId`** before obtaining a `LocalDate`. Daily reporting for a store in Vietnam does not necessarily share the same `LocalDate` as UTC, because some instants fall near day transitions.

### Consistency when grouping

If storing two `int` fields **`weekYear`** and **`weekNumber`** instead of a string, treat them as a pair. For example, `2020-W53` is valid whereas `2021-W53` is invalid in ISO. When receiving API input, validate both together against the proper rules rather than merely checking `1 <= week <= 53`.

## 16. Complete example 5 — ISO weekly reporting

Create **`IsoWeekReportingDemo.java`**:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.temporal.IsoFields;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class IsoWeekReportingDemo {
    public static void main(String[] args) {
        List<LocalDate> dates = List.of(
                LocalDate.of(2020, 12, 30),
                LocalDate.of(2020, 12, 31),
                LocalDate.of(2021, 1, 1),
                LocalDate.of(2021, 1, 4),
                LocalDate.of(2022, 1, 1)
        );

        Map<String, Long> grouped = dates.stream().collect(
                Collectors.groupingBy(
                        date -> String.format(Locale.ROOT, "%04d-W%02d",
                                date.get(IsoFields.WEEK_BASED_YEAR),
                                date.get(IsoFields.WEEK_OF_WEEK_BASED_YEAR)),
                        TreeMap::new,
                        Collectors.counting()
                )
        );

        LocalDate lastDay = LocalDate.of(2020, 12, 31);
        DateTimeFormatter wrong = DateTimeFormatter
                .ofPattern("YYYY-MM-dd", Locale.US);

        System.out.println("grouped=" + grouped);
        System.out.println("calendar="
                + lastDay.format(DateTimeFormatter.ISO_LOCAL_DATE));
        System.out.println("weekDate="
                + lastDay.format(DateTimeFormatter.ISO_WEEK_DATE));
        System.out.println("badMixedPattern="
                + lastDay.format(wrong));
    }
}
~~~

Run:

~~~text
javac --release 17 IsoWeekReportingDemo.java
java IsoWeekReportingDemo
~~~

Stdout:

~~~text
grouped={2020-W53=3, 2021-W01=1, 2021-W52=1}
calendar=2020-12-31
weekDate=2020-W53-4
badMixedPattern=2021-12-31
~~~

**Why is the report correct?**

- All three dates 2020-12-30, 2020-12-31, and 2021-01-01 belong to ISO week-year 2020, week 53.
- 2021-01-04 belongs to ISO `2021-W01`.
- 2022-01-01 belongs to ISO `2021-W52`.
- `TreeMap` guarantees key ordering for deterministic stdout.
- The pattern **`YYYY-MM-dd`** under `Locale.US` produces a string looking like calendar date **`2021-12-31`** from an actual `LocalDate` of **`2020-12-31`**. This is a concrete demonstration of the uppercase letter bug.

**Note:** `String.format` with four digits is a presentation sample for modern years in the example. If the business domain spans negative years or years above 9999, use an appropriate ISO formatter or a value object for the `weekYear`/`weekNumber` pair instead of assuming the year is always four digits.

## 17. From `Instant` to `LocalDate`: pick `ZoneId` before computing `u`/`y`/`Y`

Patterns `u`/`y`/`Y` are meaningful on **a resolved calendar date**. An `Instant` near midnight can fall on two different `LocalDate` values when viewed from two `ZoneId`s.

For example, `Instant` **`2021-01-01T00:30:00Z`**:

- In UTC, `LocalDate` is **`2021-01-01`**, calendar year 2021.
- In `America/Los_Angeles` (winter 2020), `LocalDate` is **`2020-12-31`**, calendar year 2020.
- Both dates belong to **ISO week-year 2020, week 53**.

Therefore, before choosing calendar-year, week-year, or reporting period for an event, you must decide on the **reporting time zone**. Choosing `uuuu` instead of `YYYY` only fixes the year type; it does not fix deriving the date in the wrong `ZoneId`.

## 18. Complete example 6 — time zone and both year types

Create **`InstantCalendarWeekDemo.java`**:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.temporal.IsoFields;

public class InstantCalendarWeekDemo {
    public static void main(String[] args) {
        Instant event =
                Instant.parse("2021-01-01T00:30:00Z");

        LocalDate utc = event.atZone(ZoneOffset.UTC).toLocalDate();
        LocalDate losAngeles = event
                .atZone(ZoneId.of("America/Los_Angeles"))
                .toLocalDate();

        System.out.println("UTC.date=" + utc);
        System.out.println("LA.date=" + losAngeles);
        System.out.println("UTC.calendarYear=" + utc.getYear());
        System.out.println("LA.calendarYear=" + losAngeles.getYear());
        System.out.println("UTC.isoWeekYear="
                + utc.get(IsoFields.WEEK_BASED_YEAR));
        System.out.println("LA.isoWeekYear="
                + losAngeles.get(IsoFields.WEEK_BASED_YEAR));
        System.out.println("UTC.weekDate="
                + utc.format(DateTimeFormatter.ISO_WEEK_DATE));
        System.out.println("LA.weekDate="
                + losAngeles.format(DateTimeFormatter.ISO_WEEK_DATE));
    }
}
~~~

Run:

~~~text
javac --release 17 InstantCalendarWeekDemo.java
java InstantCalendarWeekDemo
~~~

Stdout:

~~~text
UTC.date=2021-01-01
LA.date=2020-12-31
UTC.calendarYear=2021
LA.calendarYear=2020
UTC.isoWeekYear=2020
LA.isoWeekYear=2020
UTC.weekDate=2020-W53-5
LA.weekDate=2020-W53-4
~~~

**Explanation:** One `Instant` can be Jan 1 in UTC while still Dec 31 in Los Angeles. Once `LocalDate` is resolved per region, calendar-year and ISO week-year rules apply consistently. Use the `LocalDate` of the actual business region when computing reports, rather than defaulting to the server's zone.

## 19. Formatting, parsing, `Locale`, and chronology

A formatter has several components that affect semantics:

- **Pattern**: selects fields to format/parse, such as `u`, `y`, `Y`, `w`, `e`, `G`.
- **`Locale`**: affects era/weekday text and **week definitions when using `Y`/`w`/`e`**.
- **Chronology**: calendar and era rules; BCE/CE examples in this article use the default ISO chronology.
- **`ResolverStyle`**: controls field-to-date verification and resolution.
- **`ZoneId`**: when formatting/parsing a zoned instant, controls the local representation per contract.
- **`DecimalStyle`**: digit symbols and signs; does not change the year type.

`DateTimeFormatter` is **immutable** and **thread-safe**, so a formatter with a defined pattern/`Locale`/resolver style can be reused. Do not rely on changing the default `Locale` per request or on the server to tweak output arbitrarily.

### When designing an API or schema

Clearly define:

1. Is the data a **calendar date** or a **week date**?
2. If a calendar date, is BCE/CE needed? Use proleptic ISO or year-of-era + era?
3. If a week date, are weeks ISO or regional rules? First day of week, minimal days?
4. Is the formatter's `Locale` passed explicitly?
5. Is input parsed with STRICT? Are invalid dates rejected?
6. Is `Instant` converted to `LocalDate` using the right `ZoneId` before grouping?
7. Are December/January boundaries and 52/53-week years tested?

These questions are **data contracts**, not decorative choices of display templates.

## 20. Common mistakes

### 20.1. Using `YYYY-MM-dd` to print a date

This is the most dangerous mistake: `Y` picks week-based-year while `MM`/`dd` pick calendar month/day. Certain year-end dates get printed with the wrong year. Use `ISO_LOCAL_DATE` or `uuuu-MM-dd`.

### 20.2. Using `yyyy-ww` for a week key

`yyyy` is the calendar year-of-era; `ww` is the week of the week-based-year. They are not a pair from the same system. Use `Y` with `w` under explicit rules, or ideally use `IsoFields` with ISO.

### 20.3. Thinking `yyyy` and `uuuu` are equivalent at all times

They only print the same digits for dates in the AD era. Year 0, negative years, and STRICT parsing produce different outcomes. If using `y` for BCE, `G` must be included.

### 20.4. Thinking `Y` is automatically the ISO year

In `DateTimeFormatter` patterns, `Y`/`w`/`e` rely on locale week fields; US can differ from ISO. Use `ISO_WEEK_DATE` or `IsoFields`/`WeekFields.ISO` to pin the standard.

### 20.5. Not choosing `Locale` explicitly

Formatting `YYYY-'W'ww-e` with the default `Locale` can differ between dev and production machines. Pin the `Locale` or `WeekFields` according to business logic.

### 20.6. Using `w` instead of `W` or vice versa

`w` is week-of-week-based-year; `W` is week-of-month. Calling `W` instead of `w` yields numbers like `0..5/6` instead of `1..52/53`. Read the pattern table carefully.

### 20.7. Using `e` and assuming Monday is always 1

`e` is localized day-of-week. In US, Sunday is typically 1. If you need ISO day-of-week Monday=1, use `ChronoField.DAY_OF_WEEK` or `ISO_WEEK_DATE`.

### 20.8. Assuming an ISO year always has 52 weeks

ISO week-year 2020 has week 53. Do not hardcode max weeks = 52. Validate against the specific year.

### 20.9. Parsing `yyyy-MM-dd` with STRICT while omitting `G`

`YEAR_OF_ERA` without `ERA` may fail to resolve to `LocalDate`. Use `uuuu` or supply `G` properly when an era is needed.

### 20.10. Only testing mid-year dates

Between March and October of AD years, `u`/`y`/`Y` usually yield the same year number. You must test **late December/early January**, BCE dates, leap days, and 53-week years.

### 20.11. Fixing the format but still computing `LocalDate` in the wrong `ZoneId`

Report events in a business `ZoneId`. One `Instant` can fall on Dec 31 in one region and Jan 1 in another; choosing `uuuu` does not fix a wrong zone.

### 20.12. Writing week-year while naming the field `calendarYear`

Misleading field or column names cause downstream bugs. Name fields clearly: **`calendarYear`**, **`yearOfEra`**, **`isoWeekYear`**, **`isoWeekNo`**.

### 20.13. Thinking 2-digit `YY` suits every year

Two `Y` letters still mean week-based-year, not calendar year. Abbreviated year patterns have special parsing rules for two-digit years. For data needing full year preservation over long spans, use a full-year format or structured type.

### 20.14. Combining a week number from one rule with a year from another

Computing one part with `Locale.US` and the other with ISO can produce invalid weeks or strings that fail round-trips. Choose the same `WeekFields` for all fields.

## 21. QA checklist for date-time systems

- Does the data need **calendar year**, **year-of-era**, or **week-based-year**?
- If an ISO `LocalDate` is needed, are `ISO_LOCAL_DATE`/`uuuu-MM-dd` used?
- If an era is needed, are `G` and `YEAR_OF_ERA` handled properly?
- When parsing strictly, has the case of `yyyy` without an era been tested?
- Is SMART normalization being mistaken for valid input?
- If using `Y`, are `Locale` or `WeekFields` explicitly specified?
- If using `w`, is the matching `weekBasedYear` from the same rule set attached?
- Have `w` and `W`, `e` and `E` been properly distinguished?
- Have `2019-12-30`, `2020-12-31`, `2021-01-01`, and a 53-week year been tested?
- Have both US and ISO been tested if the software runs across multiple locales?
- If the raw data is `Instant`, is the business `ZoneId` chosen before extracting `LocalDate`?
- Are `STRICT`/`ISO_WEEK_DATE` used when validating week-date inputs?
- Are formatters reused as immutable objects without relying on an implicit default `Locale`?

## 22. Self-check questions

**Q1.** How do `u`, `y`, and `Y` differ?

*Answer:* `u` is proleptic `YEAR`; `y` is `YEAR_OF_ERA`; `Y` is localized week-based-year.

**Q2.** Why are `yyyy` and `uuuu` usually the same for year 2024?

*Answer:* In the ISO chronology and AD era, year-of-era equals proleptic year; they differ in BCE/year 0 or when strictly parsing without an era.

**Q3.** Which year does `LocalDate.of(0, 1, 1)` correspond to?

*Answer:* Proleptic year 0, corresponding to **1 BCE** in the ISO chronology; `y=1`, `G=BC`.

**Q4.** Which ISO week-based-year does `2019-12-30` belong to?

*Answer:* `2020`, week 1, Monday (`2020-W01-1`). The calendar year is still `2019`.

**Q5.** Which ISO week does `2021-01-01` belong to?

*Answer:* `2020-W53-5`, not `2021-W01`.

**Q6.** Is `YYYY-MM-dd` suitable as a calendar date key?

*Answer:* No. It mixes week-based-year with calendar month/day. Use `ISO_LOCAL_DATE` or `uuuu-MM-dd`.

**Q7.** Why can `Locale.US` produce a different year `Y` than `Locale.UK`?

*Answer:* Because their week rules differ in the first day of the week and minimal days in week 1.

**Q8.** How does pattern `W` differ from `w`?

*Answer:* `W` is week-of-month; `w` is week-of-week-based-year.

**Q9.** Will parsing `2024-02-29` with `yyyy-MM-dd` under STRICT and without `G` necessarily succeed?

*Answer:* No. `YEAR_OF_ERA` without `ERA` is insufficient to resolve to `LocalDate` under STRICT; use `uuuu-MM-dd` or supply `G`.

**Q10.** What should be used to exchange ISO week dates between systems?

*Answer:* `DateTimeFormatter.ISO_WEEK_DATE`, or consistent `IsoFields`/`WeekFields.ISO`; do not rely on the default `Locale`.

**Q11.** Why can `2023-02-29` under SMART turn into `2023-02-28`?

*Answer:* SMART has a resolution policy that adjusts nonexistent dates; if rejection is needed, use STRICT with the appropriate field set.

**Q12.** Can a single `Instant` produce different calendar years in two regions?

*Answer:* Yes. When converted to `LocalDate` in different `ZoneId`s near midnight, the date and calendar year can differ.

## 23. Advanced practice and extensions

- Design an **`IsoWeekKey(int weekYear, int weekNumber)`** type validating that `weekNumber` exists in `weekYear` per ISO; do not use `calendarYear` separately.
- In JSON/DB schemas, name the **`date`** field (ISO calendar date) distinctly from **`isoWeekYear`** and **`isoWeekNumber`**; ensure migrations do not silently convert week-based-year into calendar year.
- When displaying to users, localized week notation may be chosen, **but do not use the same string as an exchange key** if the two sides have different `Locale`s.
- In market-based reports, determine the market's `ZoneId` and appropriate week rules before converting `Instant` to `LocalDate`, and only then group.
- If an application supports non-ISO chronologies, re-verify the meaning of `G`/`y`; do not assume the ISO BCE formula applies to every calendar system.
- For multilingual systems, add year-end regression tests rather than only sampling dates in June.
- Re-running a report with newer JDK/tzdb/locale data can alter localized week rules if an implicit `Locale` is used; for reproducibility, store and publish explicit ISO rules or specific `WeekFields`.

## Official, actively maintained API documentation

- Oracle Java SE 25 — `DateTimeFormatter`, pattern symbol table and `ISO_WEEK_DATE`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html
- Oracle Java SE 25 — `ResolverStyle` (`STRICT`, `SMART`, `LENIENT`): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/ResolverStyle.html
- Oracle Java SE 25 — `WeekFields`, first day-of-week and minimal days: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/WeekFields.html
- Oracle Java SE 25 — `IsoFields`, `WEEK_BASED_YEAR`, `WEEK_OF_WEEK_BASED_YEAR`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/IsoFields.html
- Oracle Java SE 25 — `ChronoField`, `YEAR`, `YEAR_OF_ERA`, `ERA`, `DAY_OF_WEEK`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/ChronoField.html
- Oracle Java SE 25 — `LocalDate` and proleptic ISO calendar: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html
- Oracle Java SE 25 — `DateTimeFormatterBuilder` for formatters with explicitly specified fields: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html

**Conclusion:** **`u`** is the proleptic calendar year; **`y`** is the year-of-era, so **`G`** is needed to distinguish BCE/CE; **`Y`** is the week-based year and depends on the `Locale`'s week rules. Use **`uuuu-MM-dd`** or **`ISO_LOCAL_DATE`** for ISO dates, and **`ISO_WEEK_DATE`/`WeekFields.ISO`/`IsoFields`** for ISO week-based data. Never use **`YYYY-MM-dd`** to output calendar dates, especially when data falls near New Year's Eve.
