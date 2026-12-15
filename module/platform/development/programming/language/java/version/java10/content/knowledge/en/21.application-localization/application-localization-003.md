# `WeekFields.of(Locale)` and the `fw` extension

## 1. Problem: for the same date, applications may start weeks on different days

In many applications, a weekly calendar is more than a sequence of seven days. Calendar UIs, weekly revenue reports, shift scheduling, "current week" charts, or week-of-year numbers may follow regional conventions or user settings.

For example:

- One calendar is configured with weeks starting on **Monday**.
- Another calendar shows **Sunday** in the first column.
- A user wants to view an English calendar while setting **Saturday** as the first day of the week.
- An accounting department follows **ISO-8601**, where the week starts on Monday and the first week of the year must contain at least four days of that year.

Java provides `java.time.temporal.WeekFields` to describe **two parameters**:

1. **First day of week**: `DayOfWeek` from `MONDAY` to `SUNDAY`.
2. **Minimal days in the first week** of the month/year: an integer from `1` to `7`.

`WeekFields.of(Locale)` retrieves week rules from the `Locale`'s localization data. Starting in **Java 10**, the relevant libraries additionally recognize the Unicode locale extension **`fw`** (*first day of week*) so that a `Locale` can **override the first day of the week**.

~~~java
// Java 17+ example, inside a method with corresponding imports.
Locale mondayFirst = Locale.forLanguageTag("en-US-u-fw-mon");
WeekFields fields = WeekFields.of(mondayFirst);

System.out.println(fields.getFirstDayOfWeek()); // MONDAY
~~~

This allows setting the **first day of the week according to user preference without forcing a change to the Locale's language or country**.

**Key point to remember:** `fw` affects the first day of the week; it **does not automatically set minimal days to 4**, does not automatically turn week rules into ISO, does not change the time zone, and does not define weekend holidays.

## 2. Supported APIs

### `WeekFields` existed before Java 10; `fw` support is the Java 10 enhancement

`WeekFields` belongs to `java.time.temporal` and has been available since **Java 8**. Java 10 did not reinvent this class; instead, it expanded support for Unicode locale keywords so `WeekFields.of(Locale)` can accept additional rules from tags.

Key methods:

~~~java
// API signatures for reading, not declarations at the top of a program.
static WeekFields of(Locale locale);
static WeekFields of(DayOfWeek firstDayOfWeek,
                     int minimalDaysInFirstWeek);

DayOfWeek getFirstDayOfWeek();
int getMinimalDaysInFirstWeek();

TemporalField dayOfWeek();
TemporalField weekOfMonth();
TemporalField weekOfYear();
TemporalField weekOfWeekBasedYear();
TemporalField weekBasedYear();
~~~

The two `of` overloads serve different purposes:

- `WeekFields.of(locale)`: retrieves week definitions by **Locale**, taking `fw` and `rg` into account when supported.
- `WeekFields.of(DayOfWeek.MONDAY, 4)`: retrieves an **explicit** definition with Monday and a minimum of four days, without depending on locale data.

`WeekFields` is an immutable class and thread-safe to share. Instances with the same pair of parameters are reused by contract; applications should compare rules by value/`equals` rather than building business logic around identity.

### Two constants to distinguish

~~~java
WeekFields iso = WeekFields.ISO;
WeekFields sundayStart = WeekFields.SUNDAY_START;

System.out.println(iso.getFirstDayOfWeek()); // MONDAY
System.out.println(iso.getMinimalDaysInFirstWeek()); // 4

System.out.println(sundayStart.getFirstDayOfWeek()); // SUNDAY
System.out.println(sundayStart.getMinimalDaysInFirstWeek()); // 1
~~~

`WeekFields.ISO` has the exact pair `(MONDAY,4)`. `WeekFields.SUNDAY_START` has the pair `(SUNDAY,1)`. Do not assume that every Locale starting the week on Monday must have `minimalDays=4`.

## 3. How is the Unicode locale extension `fw` written?

Java uses `Locale` with BCP 47 language tags. A Unicode extension begins with `-u-` and consists of keyword–type pairs.

Common pattern:

~~~text
language-REGION-u-fw-day
~~~

Examples:

~~~text
en-US-u-fw-mon
en-US-u-fw-sun
en-US-u-fw-sat
vi-VN-u-fw-mon
~~~

Breakdown of `en-US-u-fw-mon`:

| Component | Meaning |
| --- | --- |
| `en` | English language |
| `US` | United States region/country |
| `u` | Unicode locale extension segment |
| `fw` | *First day of week* keyword |
| `mon` | Selects Monday as the first day of the week |

`fw` values by day of the week:

| Type | DayOfWeek |
| --- | --- |
| `mon` | `MONDAY` |
| `tue` | `TUESDAY` |
| `wed` | `WEDNESDAY` |
| `thu` | `THURSDAY` |
| `fri` | `FRIDAY` |
| `sat` | `SATURDAY` |
| `sun` | `SUNDAY` |

`fw` is a configuration value for **the first day of the week**. It is not equivalent to "first working day," does not assume Monday is always a workday, and does not directly specify Saturday/Sunday as non-working days.

### Creating a Locale from a language tag

~~~java
// Java 17+.
Locale firstMonday = Locale.forLanguageTag("en-US-u-fw-mon");
Locale firstSaturday = Locale.forLanguageTag("en-US-u-fw-sat");

System.out.println(firstMonday.getUnicodeLocaleType("fw")); // mon
System.out.println(
        WeekFields.of(firstMonday).getFirstDayOfWeek()
); // MONDAY
System.out.println(
        WeekFields.of(firstSaturday).getFirstDayOfWeek()
); // SATURDAY
~~~

`Locale.getUnicodeLocaleType("fw")` **reads the keyword**. `WeekFields.of(Locale)` is what applies the locale data and keyword to week rules.

Do not confuse `locale.getCountry()` with the `fw` value: the country can still be `US`, while the first day of the week is overridden to Monday or Saturday.

### Creating a Locale with Builder

~~~java
Locale mondayFirst = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("fw", "mon")
        .build();

System.out.println(
        WeekFields.of(mondayFirst).getFirstDayOfWeek()
); // MONDAY
~~~

`Locale.Builder` validates BCP 47 syntax better than guessing or manually concatenating strings. When a program has multiple locale preferences, it attaches keywords cleanly. Note: the Builder validates **syntax**, not that every keyword value has meaning supported by the provider; the application still needs to validate business requirements.

## 4. Where does `WeekFields.of(Locale)` get its rules?

~~~java
WeekFields fields = WeekFields.of(locale);
~~~

This method queries the JDK's **locale data provider** for the appropriate week rules. Application code does not rely on a single hardcoded table of first days for every country.

For a normal Locale **without `fw`**, the first day of the week is determined from the corresponding localization data, which may follow the region/country or other override rules. Per current Javadoc:

- If the Locale has a valid `fw` Unicode extension, that value determines the **first day of the week**.
- If the Locale has an `rg` (*region override*) extension, the overridden region's data can influence week rules.
- If **both `fw` and `rg`** are provided, `fw` **takes precedence** over the first day of the week implied by `rg`.
- `getMinimalDaysInFirstWeek()` is a separate property obtained from the appropriate week definition in locale data. Do not assume it defaults to `4` when `fw=mon`.

An example with both extensions:

~~~java
Locale mixed = Locale.forLanguageTag(
        "en-US-u-fw-sat-rg-gbzzzz");

System.out.println(mixed.getUnicodeLocaleType("fw")); // sat
System.out.println(mixed.getUnicodeLocaleType("rg")); // gbzzzz

WeekFields fields = WeekFields.of(mixed);
System.out.println(fields.getFirstDayOfWeek()); // SATURDAY
~~~

Meaning:

- Base language/region remains `en-US`.
- `rg-gbzzzz` requests using the GB region as a region override for relevant locale-sensitive rules.
- `fw-sat` explicitly sets the first day of the week to **Saturday**, and **wins** over the first day implied by region `GB`.

**Note:** `rg` uses the region syntax with `zzzz` in this example; do not write `rg-gb` and assume it means the same thing. When accepting locale tags from outside the application, validate both structure and supported values.

### Do not hardcode `minimalDays` by locale in general unit tests

Example:

~~~java
WeekFields fields = WeekFields.of(
        Locale.forLanguageTag("en-US-u-fw-mon"));

System.out.println(fields.getFirstDayOfWeek()); // MONDAY

int minDays = fields.getMinimalDaysInFirstWeek();
// Assert minDays is within [1,7].
// Do not automatically assert minDays == 4 just because fw=mon.
~~~

The value of `minDays` can be influenced by locale/provider data. The JDK version, CLDR data, and runtime configuration all form part of the context. If business logic **requires** exact Monday / four-day rules, request them explicitly:

~~~java
WeekFields rules = WeekFields.of(DayOfWeek.MONDAY, 4);
// Or use the WeekFields.ISO constant.
~~~

Do not call `WeekFields.of(Locale.forLanguageTag("en-US-u-fw-mon"))` and treat it as ISO without verifying both parameters.

## 5. Two parameters of a week: first day and minimal days

### First day of week: `firstDayOfWeek`

Having Monday vs. Sunday first affects:

- The order of the seven columns in a calendar UI.
- Which week a given date falls into.
- The **locally numbered day of the week**.
- Week boundaries when aggregating statistics or computing weekly schedules.
- Potentially the week-based year near New Year boundaries.

In ISO, Monday is first and days of the week are numbered `1..7` from Monday through Sunday.

Under Sunday-start rules, **Sunday** is day `1` when read through `WeekFields.dayOfWeek()`.

~~~java
LocalDate sunday = LocalDate.of(2021, 1, 3);

int isoNumber = sunday.get(WeekFields.ISO.dayOfWeek());
int sundayStartNumber = sunday.get(
        WeekFields.SUNDAY_START.dayOfWeek());

System.out.println(isoNumber);         // 7
System.out.println(sundayStartNumber); // 1
~~~

This **does not change the `DayOfWeek.SUNDAY` enum** and does not change `ChronoField.DAY_OF_WEEK`. Only `WeekFields`'s **localized day-of-week** field numbers days starting from the configured first day.

### Minimal days: `minimalDaysInFirstWeek`

A value from 1 to 7 determines which week counts as **week 1** of the month/year.

- If `1`, at least one day in the new month/year suffices.
- If `4`, a week counts as the first week only when it has at least four days in the new month/year.
- If `7`, the first week must contain all seven days in the new month/year.

~~~java
WeekFields iso = WeekFields.of(DayOfWeek.MONDAY, 4);

System.out.println(iso.getFirstDayOfWeek());        // MONDAY
System.out.println(iso.getMinimalDaysInFirstWeek()); // 4
~~~

The two parameters are independent. For instance, `WeekFields.of(DayOfWeek.SATURDAY, 4)` is valid, though not ISO standard. `fw=sat` sets the first day of the week; it **does not directly specify** `minimalDays`.

### `minimalDays` outside `[1,7]`

~~~java
// Illustration of catching the error.
try {
    WeekFields.of(DayOfWeek.MONDAY, 0);
} catch (IllegalArgumentException expected) {
    System.out.println("invalid minimal days");
}
~~~

`WeekFields.of(DayOfWeek, int)` throws `IllegalArgumentException` when minimal days is not in `1..7`. This is an input validation distinct from Unicode `fw` configuration.

## 6. Using `WeekFields` to read fields of `LocalDate`

`WeekFields` provides week-specific `TemporalField`s.

| Field | Core meaning | Notes |
| --- | --- | --- |
| `dayOfWeek()` | Day of week, numbered 1..7 from firstDay | Differs from fixed ISO numbering unless week starts on Monday |
| `weekOfMonth()` | Week number in the month; weeks do not cross month boundaries | May have week 0 |
| `weekOfYear()` | Week number in the **calendar year** | May have week 0 near start of year |
| `weekOfWeekBasedYear()` | Week number in the **week-based year** | Typically 1..52 or 53 |
| `weekBasedYear()` | Week-based year | Can differ from `LocalDate.getYear()` near New Year boundaries |

Example reading fields:

~~~java
LocalDate date = LocalDate.of(2021, 1, 1);

WeekFields iso = WeekFields.ISO;

int calendarYear = date.getYear();                  // 2021
int weekYear = date.get(iso.weekBasedYear());        // 2020
int weekNumber = date.get(iso.weekOfWeekBasedYear()); // 53

System.out.println(calendarYear); // 2021
System.out.println(weekYear);     // 2020
System.out.println(weekNumber);   // 53
~~~

**2021-01-01** is a Friday. Under ISO, the first week of 2021 begins on Monday **2021-01-04**, because that is the first week with at least four days in 2021. Consequently, Jan 1 still belongs to **week 53 of week-based-year 2020**.

### `weekOfYear` vs. `weekOfWeekBasedYear`

Under ISO rules:

~~~java
LocalDate date = LocalDate.of(2021, 1, 1);
WeekFields iso = WeekFields.ISO;

System.out.println(date.get(iso.weekOfYear())); // 0
System.out.println(date.get(iso.weekOfWeekBasedYear())); // 53
~~~

`weekOfYear()` belongs to the **calendar year of that date**: days at the start of the year before week 1 belong to week 0. `weekOfWeekBasedYear()` belongs to the **week-based-year system** and can return a week of the previous week-based year. This is not a bug.

### Sunday-start rule with `minimalDays=1`

~~~java
LocalDate date = LocalDate.of(2021, 1, 1);
WeekFields sunday = WeekFields.SUNDAY_START;

System.out.println(date.get(sunday.weekBasedYear())); // 2021
System.out.println(date.get(sunday.weekOfWeekBasedYear())); // 1
~~~

For the same `LocalDate`, changing the pair of week rules produces a different year/week. Therefore, **week codes used in reports must accompany the week definition**. You should not store a bare `week=1` and assume every consumer interprets it as the same time period.

## 7. `WeekFields.of(Locale)` and week-based date formatting

An application may want to display:

~~~text
2020-W53-5
~~~

This is a representation by **week-based-year / week number / localized day-of-week**, not a calendar date string.

### Pattern letters to watch in `DateTimeFormatter`

In `DateTimeFormatter`:

- `u`: calendar year (proleptic year), e.g., `uuuu-MM-dd`.
- `y`: year-of-era, usually matching the modern calendar year but carrying era semantics.
- `Y`: **locale-based week-based-year**, which may differ from the date's calendar year.
- `w`: week number within the locale-based week-based-year.
- `W`: week number within the month.
- `e`: localized numeric day of the week.
- `E`: textual day-of-week name.

Example:

~~~java
Locale locale = Locale.forLanguageTag("en-US-u-fw-mon");

DateTimeFormatter localizedWeek = DateTimeFormatter.ofPattern(
        "YYYY-'W'ww-e", locale);

String rendered = localizedWeek.format(LocalDate.of(2021, 1, 1));
// Output depends on the locale's full week rules, not just fw.
~~~

Here the formatter receives a Locale with `fw` to use the corresponding week rules. **Do not claim** the result above is `2020-W53-5` without controlling `minimalDaysInFirstWeek`; `fw=mon` alone does not guarantee ISO.

### When exact ISO is needed

Use `WeekFields.ISO` and `DateTimeFormatterBuilder` to select the exact fields and avoid locale-data dependencies:

~~~java
WeekFields iso = WeekFields.ISO;

DateTimeFormatter isoWeekFormatter = new DateTimeFormatterBuilder()
        .appendValue(iso.weekBasedYear(), 4)
        .appendLiteral("-W")
        .appendValue(iso.weekOfWeekBasedYear(), 2)
        .appendLiteral('-')
        .appendValue(iso.dayOfWeek(), 1)
        .toFormatter(Locale.ROOT);

System.out.println(
        isoWeekFormatter.format(LocalDate.of(2021, 1, 1))
); // 2020-W53-5
~~~

`LocalDate.of(2021,1,1)` is a Friday (ISO day-of-week `5`), belonging to ISO week 53 / week-based-year 2020.

### Pitfall of `YYYY` in regular date formatting

~~~java
// Anti-pattern if the goal is a calendar date:
DateTimeFormatter wrong = DateTimeFormatter.ofPattern(
        "YYYY-MM-dd", Locale.US);
~~~

`YYYY` is **week-based-year**, not calendar year. Near the start/end of a year, it may disagree with the year of the month/day being printed. When formatting a normal calendar date, prefer a pattern such as:

~~~java
DateTimeFormatter calendarDate = DateTimeFormatter.ofPattern(
        "uuuu-MM-dd", Locale.ROOT);
~~~

If you want locale week numbers, use week fields/formatters deliberately rather than accidentally putting `Y` in a calendar date pattern.

## 8. Computing week ranges in UIs and reports

To render a seven-column UI, you often need the **first day of the week containing a `LocalDate`**. Do not hardcode Monday when the Locale has `fw`.

~~~java
LocalDate date = LocalDate.of(2021, 1, 3); // Sunday.
Locale custom = Locale.forLanguageTag("en-US-u-fw-sat");
WeekFields fields = WeekFields.of(custom);

DayOfWeek start = fields.getFirstDayOfWeek();

LocalDate first = date.with(
        TemporalAdjusters.previousOrSame(start));
LocalDate last = first.plusDays(6);

System.out.println(first); // 2021-01-02
System.out.println(last);  // 2021-01-08
~~~

`previousOrSame` moves to the nearest Saturday on or before the target date; adding six days gives the exact 7-day range.

This code constructs a **calendar-date range**, not a UTC instant interval. If you need to query records with `Instant` / `ZonedDateTime`, you should:

1. Determine the business unit's or user's `ZoneId`.
2. Determine the start of the week using `LocalDate` and `WeekFields`.
3. Convert **start-of-day at `ZoneId`** to an `Instant` for the start boundary.
4. Compute the exclusive end boundary with `first.plusDays(7).atStartOfDay(zone)`, forming the half-open interval **[start, end)**.

Do not take a timestamp and blindly add `7 × 24` hours to represent every local week, because DST transitions can change the actual elapsed duration. `fw` selects the first day of the week; it **does not carry a time zone**.

### Building seven calendar columns

~~~java
LocalDate first = LocalDate.of(2021, 1, 3)
        .with(TemporalAdjusters.previousOrSame(
                WeekFields.of(
                        Locale.forLanguageTag("en-US-u-fw-sat"))
                .getFirstDayOfWeek()));

for (int i = 0; i < 7; i++) {
    LocalDate cell = first.plusDays(i);
    // Render cell using the UI locale's formatter.
}
~~~

With `fw=sat`, the first column is Saturday. Do not infer that this day is the start of the workweek or a non-working day: week display configuration and work/holiday calendars are separate concepts.

## 9. Precedence order of `fw` and `rg`: scenarios to test

Some applications let users choose a different country/region for formatting while keeping a separate preference for the first day of the week. The locale extension `rg` acts as a region override; `fw` is an explicit first-day-of-week choice.

| Locale configuration | Precedence meaning |
| --- | --- |
| `en-US` | Follows US locale data, not forced by a hardcoded value |
| `en-US-u-fw-mon` | First day of week is Monday |
| `en-US-u-fw-sat` | First day of week is Saturday |
| `en-US-u-rg-gbzzzz` | Applies GB region override for relevant data, including week rules |
| `en-US-u-fw-sat-rg-gbzzzz` | `fw=sat` wins over the first day implied by `rg` |

Precedence is documented in the `WeekFields.of(Locale)` Javadoc. If both keys are present, the **first day of the week** comes from `fw`. However, **`minimalDays`** still must be read from `getMinimalDaysInFirstWeek()` when using locale-based rules.

Example using Builder instead of manual tag concatenation:

~~~java
Locale settings = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("rg", "gbzzzz")
        .setUnicodeLocaleKeyword("fw", "sat")
        .build();

System.out.println(
        WeekFields.of(settings).getFirstDayOfWeek()
); // SATURDAY
~~~

If a business rule requires the fixed standard `(MONDAY,4)`, prefer `WeekFields.ISO`; there is no need to pass local extensions into that standardized calculation.

## 10. Complete Java 17+ program with stable stdout

Program goals:

- Verify that `fw=mon`, `fw=sat`, `fw=tue` take effect.
- Prove that `fw` takes precedence over `rg` for the first day of the week.
- Read keywords with `Locale.getUnicodeLocaleType`.
- Assert `minimalDays` is within `1..7`, without hardcoding a single JDK's CLDR value.
- Distinguish localized `dayOfWeek` from ISO day-of-week.
- Compute year and week numbers at the 2021 boundary using two **explicit** rule sets.
- Compute a Saturday-starting week from a Sunday date.
- Test `minimalDays=0` and an application-unsupported `fw` value.

Save file **`WeekFieldsFwDemo.java`** with the following contents:

~~~java
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.temporal.TemporalAdjusters;
import java.time.temporal.WeekFields;
import java.util.Locale;

public class WeekFieldsFwDemo {

    static DayOfWeek checkedFw(String keyword) {
        if (keyword == null) {
            throw new IllegalArgumentException("fw is missing");
        }

        return switch (keyword) {
            case "mon" -> DayOfWeek.MONDAY;
            case "tue" -> DayOfWeek.TUESDAY;
            case "wed" -> DayOfWeek.WEDNESDAY;
            case "thu" -> DayOfWeek.THURSDAY;
            case "fri" -> DayOfWeek.FRIDAY;
            case "sat" -> DayOfWeek.SATURDAY;
            case "sun" -> DayOfWeek.SUNDAY;
            default -> throw new IllegalArgumentException(
                    "unsupported fw: " + keyword);
        };
    }

    public static void main(String[] args) {
        Locale mondayLocale = Locale.forLanguageTag(
                "en-US-u-fw-mon");
        Locale saturdayLocale = Locale.forLanguageTag(
                "en-US-u-fw-sat");
        Locale withRegionOverride = Locale.forLanguageTag(
                "en-US-u-fw-sat-rg-gbzzzz");

        WeekFields monday = WeekFields.of(mondayLocale);
        WeekFields saturday = WeekFields.of(saturdayLocale);
        WeekFields mixed = WeekFields.of(withRegionOverride);

        System.out.println("fwTag="
                + mondayLocale.getUnicodeLocaleType("fw"));
        System.out.println("fwMonday="
                + (monday.getFirstDayOfWeek()
                        == DayOfWeek.MONDAY));
        System.out.println("fwSaturday="
                + (saturday.getFirstDayOfWeek()
                        == DayOfWeek.SATURDAY));
        System.out.println("rgTag="
                + withRegionOverride.getUnicodeLocaleType("rg"));
        System.out.println("fwOverridesRg="
                + (mixed.getFirstDayOfWeek()
                        == DayOfWeek.SATURDAY));
        System.out.println("checkedFw="
                + checkedFw(mondayLocale.getUnicodeLocaleType("fw")));

        int minimumDays = monday.getMinimalDaysInFirstWeek();
        System.out.println("minDaysRange="
                + (minimumDays >= 1 && minimumDays <= 7));

        Locale built = new Locale.Builder()
                .setLanguage("en")
                .setRegion("US")
                .setUnicodeLocaleKeyword("fw", "tue")
                .build();

        System.out.println("builderTuesday="
                + (WeekFields.of(built).getFirstDayOfWeek()
                        == DayOfWeek.TUESDAY));

        WeekFields iso = WeekFields.ISO;
        WeekFields sunday = WeekFields.SUNDAY_START;

        System.out.println("isoRule="
                + (iso.getFirstDayOfWeek() == DayOfWeek.MONDAY
                        && iso.getMinimalDaysInFirstWeek() == 4));
        System.out.println("sundayRule="
                + (sunday.getFirstDayOfWeek() == DayOfWeek.SUNDAY
                        && sunday.getMinimalDaysInFirstWeek() == 1));

        LocalDate jan3 = LocalDate.of(2021, 1, 3);
        System.out.println("isoDayOfSunday="
                + jan3.get(iso.dayOfWeek()));
        System.out.println("mondayLocalDayOfSunday="
                + jan3.get(monday.dayOfWeek()));
        System.out.println("sundayLocalDayOfSunday="
                + jan3.get(sunday.dayOfWeek()));

        LocalDate jan1 = LocalDate.of(2021, 1, 1);
        System.out.println("calendarYear=" + jan1.getYear());
        System.out.println("isoWeekYear="
                + jan1.get(iso.weekBasedYear()));
        System.out.println("isoWeek="
                + jan1.get(iso.weekOfWeekBasedYear()));
        System.out.println("isoWeekOfCalendarYear="
                + jan1.get(iso.weekOfYear()));
        System.out.println("sundayWeekYear="
                + jan1.get(sunday.weekBasedYear()));
        System.out.println("sundayWeek="
                + jan1.get(sunday.weekOfWeekBasedYear()));

        LocalDate first = jan3.with(
                TemporalAdjusters.previousOrSame(
                        saturday.getFirstDayOfWeek()));
        System.out.println("satWeekStart=" + first);
        System.out.println("satWeekEnd="
                + first.plusDays(6));

        try {
            WeekFields.of(DayOfWeek.MONDAY, 0);
        } catch (IllegalArgumentException expected) {
            System.out.println("minDaysRejected=true");
        }

        try {
            checkedFw("xyz");
        } catch (IllegalArgumentException expected) {
            System.out.println("unsupportedFwRejected=true");
        }
    }
}
~~~

Compile/run with **JDK 17 or newer supporting `--release 17`**:

~~~bash
javac --release 17 WeekFieldsFwDemo.java
java WeekFieldsFwDemo
~~~

**Exact stdout per the first-day-of-week contract and the two fixed rule sets ISO/SUNDAY_START:**

~~~text
fwTag=mon
fwMonday=true
fwSaturday=true
rgTag=gbzzzz
fwOverridesRg=true
checkedFw=MONDAY
minDaysRange=true
builderTuesday=true
isoRule=true
sundayRule=true
isoDayOfSunday=7
mondayLocalDayOfSunday=7
sundayLocalDayOfSunday=1
calendarYear=2021
isoWeekYear=2020
isoWeek=53
isoWeekOfCalendarYear=0
sundayWeekYear=2021
sundayWeek=1
satWeekStart=2021-01-02
satWeekEnd=2021-01-08
minDaysRejected=true
unsupportedFwRejected=true
~~~

### Reviewing important results

**`fwMonday=true` and `fwSaturday=true`:** the Unicode locale keyword `fw` in both Locales is applied by Java 10+ in `WeekFields.of`. There is no need to replace `Locale.US` with a different Locale to customize the first day of the week.

**`rgTag=gbzzzz` and `fwOverridesRg=true`:** `rg` remains present in the Locale, but `fw=sat` takes precedence when determining the first day of the week. This tests the exact highlight feature of Java 10's support.

**`minDaysRange=true`:** the program checks the **valid range** instead of asserting `en-US-u-fw-mon` has a fixed minimal days count. Since JDK locale data can be updated, this lesson avoids expected stdout that depends on a configuration-dependent CLDR detail.

**`isoDayOfSunday=7` vs. `sundayLocalDayOfSunday=1`:** the same Sunday receives two different numbering values under different rules. The `DayOfWeek.SUNDAY` enum and ISO `ChronoField.DAY_OF_WEEK` do not change.

**`calendarYear=2021` yet `isoWeekYear=2020` / `isoWeek=53`:** `2021-01-01` lies in the last week of ISO week-based-year 2020. `isoWeekOfCalendarYear=0` shows how `weekOfYear` differs from `weekOfWeekBasedYear`.

**`sundayWeekYear=2021` / `sundayWeek=1`:** under Sunday-start rules with `minimalDays=1`, `2021-01-01` counts as week 1 of week-based-year 2021.

**`satWeekStart=2021-01-02` and `satWeekEnd=2021-01-08`:** the week containing Sunday Jan 3, 2021 starts on Saturday Jan 2 when `fw=sat`. `TemporalAdjusters.previousOrSame` and adding six days produce the date boundaries.

**Two `Rejected=true` lines:** the first confirms `minimalDays` must lie in `1..7`; the second shows how the application can validate the received `fw` type itself. Do not assume `Locale.Builder` knows whether every keyword value is semantically supported by your application.

## 11. What to check when receiving a Locale from users

### Validate both syntax and keyword meaning

`Locale.forLanguageTag(String)` is well suited for reading existing BCP 47 tags. However, successfully constructing a `Locale` object **does not mean** every Unicode keyword value is understood by the runtime and applied as intended. `Locale.Builder` can verify syntactic form, but **does not fully validate semantic validity** of registered keyword–types.

For example, business logic accepts only one of the seven `fw` types:

~~~java
static boolean isSupportedFw(String fw) {
    return "mon".equals(fw)
            || "tue".equals(fw)
            || "wed".equals(fw)
            || "thu".equals(fw)
            || "fri".equals(fw)
            || "sat".equals(fw)
            || "sun".equals(fw);
}
~~~

This function expects a **lowercase-normalized type string** such as from `Locale.getUnicodeLocaleType("fw")`. If accepting free-form text directly from users, normalize using `Locale.ROOT` or use a predefined selection structure, while handling `null` and invalid strings.

**Do not assume `fw=xyz` is a valid day simply because the tag parses.** When an application has a first-day-of-week dropdown, verify it matches one of the seven values before saving.

### Do not depend on `Locale.getDefault()` when business rules must be stable

~~~java
// Suitable when display rules genuinely follow the environment:
WeekFields environmentRules = WeekFields.of(
        Locale.getDefault(Locale.Category.FORMAT));
~~~

The default locale can change based on environment, JVM, user, or runtime settings. Do not use it to encode accounting periods or stable week identifiers across servers when the system specifies an enterprise rule.

Choice based on need:

- **Per-user UI:** obtain a validated Locale from user/request settings and use `WeekFields.of(locale)`.
- **ISO accounting rules:** use `WeekFields.ISO`.
- **Custom product rules:** use `WeekFields.of(firstDay, minimalDays)`.
- **Reports shared across regions:** store the week definition explicitly in metadata or queries, not just a week number.

### CLDR data can change when upgrading the JDK

`WeekFields.of(Locale)` relies on the runtime's locale data provider. Different JDK releases may bundle different CLDR versions, or an application's custom runtime image may include only a subset of locale data. Therefore:

- Testing `fw=mon` → `MONDAY` per contract is sound.
- Avoid writing generic tests requiring every locale/provider to always return a specific `minimalDays` value observed on one machine.
- If week results must remain invariant in stored data, choose a concrete rule pair and store the policy/version alongside it if needed.
- When upgrading the JDK or changing the runtime image, rerun localization integration tests to detect changes affecting application behavior.

Do not assume a country keeps a fixed week-start rule forever. The authoritative source is the active locale data set or product policy.

## 12. Common mistakes and how to fix them

| False assumption | Why is it wrong? | Correct practice |
| --- | --- | --- |
| `WeekFields.of(Locale)` was introduced in Java 10 | `WeekFields` has existed since Java 8; Java 10 expanded `fw`/`rg` keyword support | Distinguish API age from extension support milestone |
| `fw=mon` always equals `WeekFields.ISO` | `fw` sets only the first day, not `minimalDays=4` | Use `WeekFields.ISO` or `of(MONDAY,4)` when ISO is needed |
| Every Locale starts the week on Monday | Locale data differs across regions | Read `getFirstDayOfWeek()` or specify explicit rules |
| When both `fw` and `rg` exist, `rg` always wins | Javadoc specifies `fw` takes precedence for first day | Use `fw` for explicit first-day selection |
| `fw` defines weekend holidays | It only determines the first column of the week | Use dedicated work-calendar/holiday data |
| `fw` controls the time zone | Locale week definitions are independent of `ZoneId` | Handle time zones separately when converting `LocalDate` to `Instant` |
| `DayOfWeek.SUNDAY.getValue()` becomes `1` when `fw=sun` | The `DayOfWeek` enum remains ISO: Sunday=7 | Use `date.get(fields.dayOfWeek())` for localized day numbers |
| `weekOfYear()` is always identical to `weekOfWeekBasedYear()` | Calendar-year weeks can have week 0; week-based years can shift | Read the right field and document its definition |
| `YYYY-MM-dd` is always a calendar date | `Y` is the locale's week-based year | Use `uuuu-MM-dd` for calendar dates |
| `Locale.forLanguageTag` always validates `fw` type semantics | It primarily parses locale tag syntax | Verify the type is one of the seven supported values |
| Assert a specific CLDR locale week number across all JDKs | Locale data/versions/configs can change | Test the contract or use explicit `WeekFields` |
| Store only `week=1` to query global reports | Missing `firstDay`/`minDays` and `weekBasedYear` | Store full period identifiers or date ranges |
| Add `7 × 24` hours to reach the next week | DST can make local weeks differ from a fixed hour count | Compute using `LocalDate` and `ZoneId` |
| Use `java.util.Calendar` for new designs despite `java.time` | Misses the modern date-time API model | Prefer `WeekFields`, `LocalDate`, `ZoneId`, `DateTimeFormatter` |

## 13. Design and testing checklist

### Pre-implementation checklist

1. Have you decided whether the goal is **locale-based calendar display** or **fixed business week numbering**?
2. If per-user, can the Locale contain `fw`? Are the seven day types parsed and validated?
3. Is the `rg` extension needed, and is the case where both `fw`/`rg` appear tested?
4. Is it clear that `fw` affects only the first day of the week and does not set `minimalDays` or weekends?
5. Did you pick the right choice among `WeekFields.of(locale)`, `WeekFields.ISO`, or `WeekFields.of(day,minDays)`?
6. Does the UI use `fields.getFirstDayOfWeek()` to determine calendar column order and period starts?
7. When computing week numbers, is `weekOfWeekBasedYear` paired properly with `weekBasedYear` for week-based-year reports?
8. Does calendar date formatting avoid confusing formatter `Y` with `u`/`y`?
9. Are week-start boundaries combined accurately with `ZoneId` when querying timestamps?
10. Do tests include year-start/year-end boundary data such as `2021-01-01`?
11. Do results requiring long-term stability use explicit rule pairs rather than depending on defaults or JDK locale data?
12. When updating JDK/CLDR, are i18n integration tests re-verified?
13. If week info is used in cache keys, DB keys, or reports, are both `weekBasedYear` and the week definition included?
14. Have you avoided using a bare week number to imply an "international week" when users can set custom `fw`?

### Self-assessment questions

**Question 1.** Was `WeekFields.of(Locale)` created in Java 10?

**Answer:** No. `WeekFields`/`of(Locale)` has existed since Java 8. Java 10 added support for Unicode locale keywords such as `fw` in relevant locale-sensitive behaviors.

**Question 2.** What does `Locale.forLanguageTag("en-US-u-fw-mon")` affect?

**Answer:** `WeekFields.of(locale).getFirstDayOfWeek()` returns `MONDAY` on Java 10+, even though the base locale is `en-US`.

**Question 3.** If `fw=mon`, is `minimalDays` always 4?

**Answer:** No. `fw` is *first day of week*. Minimal days is an independent parameter from locale data; for ISO, use `WeekFields.ISO` or `of(MONDAY,4)`.

**Question 4.** Which day starts the week for `en-US-u-fw-sat-rg-gbzzzz`?

**Answer:** `SATURDAY`, because an explicit `fw` takes precedence over the first day of the week implied by `rg`.

**Question 5.** Does `DayOfWeek.SUNDAY.getValue()` become `1` when using `fw=sun`?

**Answer:** No. Java's enum fixes Sunday=7. For the localized day number, read `date.get(fields.dayOfWeek())`; with Sunday-first, Sunday has value 1.

**Question 6.** Why can `2021-01-01` belong to the last week of 2020?

**Answer:** Under ISO (Monday, `minimalDays=4`), that date falls in week 53 of **week-based-year 2020**, even though the calendar year is 2021.

**Question 7.** Can `weekOfYear()` ever be 0?

**Answer:** Yes. Days at the start of a year falling before week 1 according to the `minimalDays` rule can belong to week 0 of the **calendar year**.

**Question 8.** What should be used to store stable ISO reporting periods?

**Answer:** `WeekFields.ISO` (Monday/4), storing both `weekBasedYear` and `weekOfWeekBasedYear`, or storing the exact `LocalDate` range of the period per business rules.

**Question 9.** Does `fw` help determine weekends or time zones?

**Answer:** No. It is a first-day-of-week setting; holidays and time zones are separate configurations.

**Question 10.** Does `Locale.Builder.setUnicodeLocaleKeyword("fw","xyz")` guarantee that `"xyz"` is a valid day?

**Answer:** Do not rely on the Builder for semantic validation of every Unicode key/type. The app must check that `fw` is one of `mon,tue,wed,thu,fri,sat,sun`.

## 14. Current official sources

- [Oracle Java SE 17 — WeekFields](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/temporal/WeekFields.html): specification of `WeekFields.of(Locale)`, the two week parameters, `fw`/`rg` and precedence, and `TemporalField`s.
- [Oracle Java SE 25 — WeekFields](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/WeekFields.html): confirms the API/Unicode extension remains supported in recent JDKs.
- [Oracle JDK 10 — Internationalization Enhancements](https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-10.htm): added support for `fw`, `rg`, and other extensions starting in Java 10.
- [OpenJDK JEP 314 — Additional Unicode Language-Tag Extensions](https://openjdk.org/jeps/314): milestone and goals for expanding Unicode locale keywords in Java 10.
- [Oracle Java SE 17 — Locale](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html): BCP 47, `forLanguageTag`, `getUnicodeLocaleType`, and the difference between syntax and semantic support.
- [Oracle Java SE 17 — Locale.Builder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.Builder.html): `setUnicodeLocaleKeyword` and Locale construction rules.
- [Oracle Java SE 17 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html): pattern symbols `Y`, `w`, `e`, `u`, `y` and date/week formatting.
- [Oracle Java SE 17 — DateTimeFormatterBuilder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html): building formatters with specific `TemporalField`s.
- [Oracle Java SE 17 — TemporalAdjusters](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/temporal/TemporalAdjusters.html): `previousOrSame` for week start dates.
- [Unicode CLDR / UTS #35 — Dates, first-day overrides](https://www.unicode.org/reports/tr35/tr35-dates.html): locale week rules and `fw` / `rg` overrides.

**Remember:** `WeekFields.of(Locale)` retrieves week definitions from a Locale. Starting in Java 10, the Unicode extension `fw` allows overriding the **first day of the week** as in `en-US-u-fw-mon`, and `fw` takes precedence over `rg` when both are present. **Do not equate `fw=mon` with ISO**: first day of week and minimal days in the first week are **two separate parameters**. Use `WeekFields.ISO` for fixed ISO standards, use `WeekFields.of(locale)` for per-user UI display, and test year-start/year-end boundaries when computing week numbers.
