# Java 10 – Locale Extensions: The `fw` Key for First Day of Week

> **Scope:** Java 10 → **Locale Extensions** → **The `fw` key for first day of week**. This lesson covers the Unicode locale extension **`fw`** (*first day of week*), how Java 10 supports it, and how to use it safely with `java.util.Locale`, `java.time.temporal.WeekFields`, `java.time.DayOfWeek`, and `java.time.LocalDate` on Java 17+ and modern JDKs. It does not rely on obsolete APIs or internal details of a single JDK release. The complete Java program was compiled with `javac --release 17` and its output verified.

## 1. Objectives and Practical Significance

After this lesson, you will be able to:

1. Explain that `fw` is a **Unicode locale key** specifying the **preferred first day of the week** when displaying or computing weeks by locale.
2. Read a language tag such as `en-US-u-fw-mon` and identify the language, region, Unicode extension key, and value.
3. Know the seven standard values `mon`, `tue`, `wed`, `thu`, `fri`, `sat`, and `sun`.
4. Create a Locale with `fw` using `Locale.forLanguageTag` or `Locale.Builder.setUnicodeLocaleKeyword`; read it back with `getUnicodeLocaleType("fw")`.
5. Use `WeekFields.of(locale).getFirstDayOfWeek()` to obtain the `DayOfWeek` designated by the locale.
6. Build calendar grids and compute **the start date of the week containing a given date** using `TemporalAdjusters.previousOrSame`.
7. Distinguish **first day of week** from **first working day** or **weekend days**; `fw` does not define weekend/work schedules.
8. Understand precedence between `fw` and the Unicode region override `rg`, without confusing an extended locale with changing country/language.
9. Distinguish `fw-mon` from **ISO-8601 week rules**: changing only the first day of week does not imply the **at least four days in the first week of the year** rule.
10. Distinguish locale-based day-of-week numbering from the fixed ISO values of `DayOfWeek.getValue()` and `ChronoField.DAY_OF_WEEK`.
11. Use `DateTimeFormatter`/`WeekFields` properly when formatting day-of-week or week-based-year by region.
12. Validate `fw` values from configuration/users, avoiding treating "syntactically valid tag" as "semantically valid day code."
13. Design explicit APIs without mutating the JVM-wide `Locale.setDefault` just to adjust calendar display for one user.
14. Write stable tests even though default locale/CLDR data may update across JDK versions.

**Quick takeaway:** In a Locale such as `en-US-u-fw-mon`, `fw=mon` requests Monday as the first day of the week, even though `US` regional data normally starts the week on Sunday. In modern Java, retrieve the result using `WeekFields.of(locale).getFirstDayOfWeek()`; if a task needs to **fix the week-numbering rules as well**, also specify `minimalDaysInFirstWeek` via `WeekFields.of(DayOfWeek, int)`.

## 2. Java 10 Context and Unicode Locale Extension Standards

Java has long used `Locale` to express language/region for date, number, and string formatting. The IETF BCP 47 standard allows attaching **extensions** to express specific localization preferences.

Java 10 expanded support in relevant APIs for four Unicode locale keywords:

| Key | Meaning | Example |
| --- | --- | --- |
| `cu` | Currency type | `en-US-u-cu-eur` |
| **`fw`** | **First day of week** | **`en-US-u-fw-mon`** |
| `rg` | Region override | `en-US-u-rg-gbzzzz` |
| `tz` | Time zone via Unicode locale type | `en-US-u-tz-usnyc` |

This is the **context** of the Java 10 feature; this lesson focuses on `fw`. Do not confuse `fw` with the `var` feature, with which language weekday names are written in, or with the time zone of an instant. `fw` is a **localization preference regarding week boundaries**.

Oracle *Internationalization Enhancements in JDK 10* and the `WeekFields.of(Locale)` Javadoc confirm this support. Unicode CLDR/UTS #35 defines the value set and semantics of `fw`.

### 2.1. Structure of a Language Tag with `fw`

~~~text
en-US-u-fw-mon
│  │  │ │  └── mon: Monday
│  │  │ └───── fw: first day of week
│  │  └─────── u: Unicode locale extension
│  └────────── US: United States region
└───────────── en: English language
~~~

A Locale with this tag still has:

- Language `en`.
- Base country/region `US`.
- Unicode extension `u`.
- Unicode keyword `fw` with type `mon`.

`fw` **does not replace** the `US` region with another region; it adds a **scoped override** for APIs that use first-day-of-week data.

~~~java
import java.util.Locale;

Locale custom = Locale.forLanguageTag("en-US-u-fw-mon");

System.out.println(custom.getLanguage());             // en
System.out.println(custom.getCountry());              // US
System.out.println(custom.getUnicodeLocaleType("fw")); // mon
System.out.println(custom.toLanguageTag());           // en-US-u-fw-mon
~~~

This is an illustrative code snippet inside a method; the standalone example in section 14 verifies the same properties.

### 2.2. Why Not Just Change the Country to Change the Start of Week?

Someone might want an English UI and US regional formats while having calendars start on Monday. If you simply switch `en-US` to `en-GB` to get Monday, the application could inadvertently change **other regional rules** such as date formatting, numbers, currency, or other conventions.

`fw` allows **expressing only the first-day-of-week preference**. This is why Unicode locale extensions are useful: they avoid changing the entire region when only one localization attribute should change.

## 3. Seven Valid Values of the `fw` Unicode Keyword

According to Unicode CLDR, the `fw` key has seven standard types:

| `fw` type | Java `DayOfWeek` | Day Name | ISO Value `DayOfWeek.getValue()` |
| --- | --- | --- | --- |
| `mon` | `MONDAY` | Monday | 1 |
| `tue` | `TUESDAY` | Tuesday | 2 |
| `wed` | `WEDNESDAY` | Wednesday | 3 |
| `thu` | `THURSDAY` | Thursday | 4 |
| `fri` | `FRIDAY` | Friday | 5 |
| `sat` | `SATURDAY` | Saturday | 6 |
| `sun` | `SUNDAY` | Sunday | 7 |

These values are **day codes in Unicode locale tags**, not `1..7` values passed directly into the tag.

Examples:

~~~text
vi-VN-u-fw-mon    // Vietnamese UI/context; calendar starts on Monday
en-US-u-fw-mon    // US language and region; calendar starts on Monday
fr-FR-u-fw-sun    // France region; calendar starts on Sunday
en-US-u-fw-sat    // US region; calendar starts on Saturday
en-US-u-fw-wed    // first day of week is Wednesday if the app requests it
~~~

**Do not limit `fw` to only `mon` and `sun`.** All seven days have standard codes; an application can let users choose any day. This **does not mean** every day is a country's default; it is a display/week-definition preference.

### 3.1. Day Codes Are Not Language Codes

`fw-mon` is not Mongolian, and `fw-sun` is not an option to enable holidays. They are simply keyword types meaning **Monday/Sunday**. The first day of the week can differ from the first day of the workweek and from the weekend days. Do not infer HR or work-schedule policies from `fw`.

## 4. Primary API: `WeekFields.of(Locale)`

In `java.time.temporal.WeekFields`:

~~~java
static WeekFields of(Locale locale)
DayOfWeek getFirstDayOfWeek()
int getMinimalDaysInFirstWeek()
~~~

Usage:

~~~java
import java.time.DayOfWeek;
import java.time.temporal.WeekFields;
import java.util.Locale;

Locale enWithMonday = Locale.forLanguageTag("en-US-u-fw-mon");
DayOfWeek start = WeekFields.of(enWithMonday).getFirstDayOfWeek();

System.out.println(start); // MONDAY
~~~

The Java SE 17 Javadoc specifies that `WeekFields.of(Locale)` looks up localization data and recognizes `fw` and `rg`. If both are present, **`fw` overrides the first day of week inferred from `rg`**.

### 4.1. Why Use `WeekFields` Instead of Checking Strings Manually in Every View?

An error-prone approach:

~~~java
// Do not hardcode first-day-of-week policy like this:
boolean startMonday = locale.getCountry().equals("VN");
~~~

This ignores:

- Locale rules based on CLDR and providers.
- Cases where the user attached `-u-fw-sun`.
- Region override cases `-u-rg-...`.
- Locales without an explicit region.
- Localization data updates across runtime versions.

`WeekFields.of(locale)` is the API-defined bridge to obtain the first day of the week **matching the selected Locale**. Applications should derive calendar layout from the resulting `DayOfWeek` rather than hardcoding tables by country code.

### 4.2. `WeekFields` Has Two Parameters, Not Just One

A week definition consists of:

1. **First day of week:** which day starts the seven-day cycle.
2. **Minimal days in first week:** at least how many days of the new year/month are needed for the week containing them to count as week 1.

Example:

~~~java
WeekFields local = WeekFields.of(enWithMonday);
System.out.println(local.getFirstDayOfWeek());       // MONDAY
System.out.println(local.getMinimalDaysInFirstWeek()); // 1 on the JDK/CLDR used in the demo
~~~

`fw=mon` sets **the first parameter**; it does not force **the second parameter** to 4. Therefore, `en-US-u-fw-mon` **is not automatically equivalent to `WeekFields.ISO`**.

## 5. `fw` and Regional Defaults

Without `fw`, results usually come from region-based locale data:

~~~java
Locale us = Locale.forLanguageTag("en-US");
Locale usMonday = Locale.forLanguageTag("en-US-u-fw-mon");

System.out.println(WeekFields.of(us).getFirstDayOfWeek());
// SUNDAY in the tested CLDR environment

System.out.println(WeekFields.of(usMonday).getFirstDayOfWeek());
// MONDAY because of the fw=mon override
~~~

Locale data bundled with the runtime or providers may be updated. Therefore:

- Do not base critical business logic on unversioned/uncontrolled **country defaults** if results must be strictly invariant.
- When a user simply prefers "Monday starts the week," use `fw-mon` to pass that preference explicitly.
- For reports requiring fixed standard rules, use `WeekFields.of(DayOfWeek, minimalDays)` rather than relying only on CLDR defaults.
- When localized display is needed for users without an override, calling `WeekFields.of(locale)` from the runtime is appropriate.

### 5.1. An Individual Locale Does Not Change the Global Default

~~~java
var userLocale = Locale.forLanguageTag("en-US-u-fw-mon");
var userWeeks = WeekFields.of(userLocale);
~~~

Creating `userLocale` only constructs a new Locale value. It **does not call `Locale.setDefault`** and does not affect the JVM-wide global default.

In a multi-user web application, pass `Locale` into methods or rendering services per request or profile. Avoid calling `Locale.setDefault(...)` whenever a user changes calendar settings; mutating the process-wide default can affect other requests.

## 6. When `rg` Is Also Present: Which Key Takes Precedence?

`rg` is the Unicode **region override**; its type has the form of a region with a standard suffix, such as `gbzzzz` for region GB. It can influence region-based rules, including first day of week and minimal days.

### 6.1. Only `rg`

~~~java
var locale = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
var weeks = WeekFields.of(locale);

System.out.println(weeks.getFirstDayOfWeek()); // MONDAY on the tested JDK
System.out.println(weeks.getMinimalDaysInFirstWeek()); // 4 on the tested JDK
~~~

Even though the Locale still has primary region `US`, `rg-gbzzzz` requests regional rules favoring GB in supporting APIs.

### 6.2. Both `fw` and `rg`

~~~java
var locale = Locale.forLanguageTag(
        "en-US-u-fw-sat-rg-gbzzzz");
var weeks = WeekFields.of(locale);

System.out.println(weeks.getFirstDayOfWeek());       // SATURDAY
System.out.println(weeks.getMinimalDaysInFirstWeek()); // 4 on the tested JDK
~~~

**Java SE Rule:** When both `fw` and `rg` are present, **`fw` takes higher precedence for the first day of week**. This does not mean all properties from `rg` are erased.

In the example:

- `fw-sat` → first day of week is Saturday.
- `rg-gbzzzz` → GB regional data can still govern other parameters, such as `minimalDaysInFirstWeek`.
- The combination `SATURDAY` + `4` is completely possible.

### 6.3. Precedence According to Unicode CLDR

For **first day of week**, the Unicode CLDR specification describes evaluating hints in order such as `fw` first, then `rg`, then other appropriate data sources. For Java, what to rely on directly is the contract in the `WeekFields.of(Locale)` Javadoc: **`fw` wins over the implicit rule from `rg`**.

Do not invent a different precedence order just because your code sees country `US`. Nor should you assume `fw` overrides time zones, work schedules, or currency formatting.

## 7. First Day of Week Differs from ISO-8601 Week Numbering Rules

This is the most important technical trap in this topic.

### 7.1. ISO-8601 Defines Both Factors

`WeekFields.ISO` corresponds to:

- `DayOfWeek.MONDAY`: week starts on Monday.
- `minimalDaysInFirstWeek = 4`: week 1 must contain at least four days of the new year/month per the corresponding rule.

~~~java
WeekFields iso = WeekFields.ISO;
System.out.println(iso.getFirstDayOfWeek());       // MONDAY
System.out.println(iso.getMinimalDaysInFirstWeek()); // 4
~~~

Conversely, for a US locale with `fw-mon`, in the tested environment:

~~~java
WeekFields usMonday =
        WeekFields.of(Locale.forLanguageTag("en-US-u-fw-mon"));

System.out.println(usMonday.getFirstDayOfWeek());       // MONDAY
System.out.println(usMonday.getMinimalDaysInFirstWeek()); // 1
~~~

Both start on Monday, yet **the first week of the year can be numbered differently**. Do not use `fw-mon` as shorthand for "ISO week" in financial reports, data exports, or business logic requiring ISO week dates.

### 7.2. The January 1, 2021 Example

`2021-01-01` is a Friday.

- Under `WeekFields.ISO`, it falls in **week 53 of week-based-year 2020**.
- With `en-US-u-fw-mon` and minDays=1 in the tested environment, it belongs to **week 1**.

~~~java
var date = java.time.LocalDate.of(2021, 1, 1);
var locale = Locale.forLanguageTag("en-US-u-fw-mon");

int localWeek = date.get(
        WeekFields.of(locale).weekOfWeekBasedYear());
int isoWeek = date.get(WeekFields.ISO.weekOfWeekBasedYear());
int isoWeekYear = date.get(WeekFields.ISO.weekBasedYear());

System.out.println(localWeek);    // 1
System.out.println(isoWeek);      // 53
System.out.println(isoWeekYear);  // 2020
~~~

Do not store only the week number `53` without **week-based-year** or the rule set. Near year boundaries, the week-based-year can differ from the calendar year.

### 7.3. When You Want Fixed Business Rules

~~~java
WeekFields businessWeeks =
        WeekFields.of(DayOfWeek.MONDAY, 4);
~~~

Here the application **explicitly selects** Monday + 4 without relying on changing regional data. The API checks that `minimalDays` is from 1 to 7; values outside that range throw `IllegalArgumentException`.

If the business says "our week starts on Monday, and week 1 must have at least four days of the year," use this object or `WeekFields.ISO`. If the business says "display the calendar per the user's preference," use `WeekFields.of(userLocale)`.

## 8. ISO `DayOfWeek` Differs from Locale-Specific Day Numbering

A `LocalDate` does not change simply by changing Locale. Sunday `2024-01-07` is still Sunday.

~~~java
var sunday = java.time.LocalDate.of(2024, 1, 7);
System.out.println(sunday.getDayOfWeek()); // SUNDAY
System.out.println(sunday.getDayOfWeek().getValue()); // 7
~~~

`DayOfWeek.getValue()` and `ChronoField.DAY_OF_WEEK` always use the ISO convention: Monday=1 … Sunday=7. `fw` does not modify this enum or these ISO numbers.

However, `WeekFields.dayOfWeek()` is a **locale-sensitive `TemporalField`**:

~~~java
var us = Locale.forLanguageTag("en-US");
var monStart = Locale.forLanguageTag("en-US-u-fw-mon");

System.out.println(sunday.get(WeekFields.of(us).dayOfWeek()));
// 1 because Sunday is the first day of the week in default en-US in the test environment

System.out.println(sunday.get(WeekFields.of(monStart).dayOfWeek()));
// 7 because the week starts on Monday, so Sunday is the seventh day of that week
~~~

### 8.1. Two Numbering Systems for the Same Day

| Context | Value for Sunday 2024-01-07 |
| --- | --- |
| `DayOfWeek.getValue()` | `7` |
| `ChronoField.DAY_OF_WEEK` | `7` |
| `WeekFields.of(en-US).dayOfWeek()` | `1` in the tested US data |
| `WeekFields.of(en-US-u-fw-mon).dayOfWeek()` | `7` |
| `WeekFields.of(en-US-u-fw-sat-rg-gbzzzz).dayOfWeek()` | `2` |

**Do not pass a localized `1..7` value into an API expecting ISO `DayOfWeek.of(1)` without proper conversion.** For example, if a calendar view numbers Sunday=1 and business logic calls `DayOfWeek.of(1)`, the result is Monday instead.

When persisting data stably in a database/API, store a well-defined representation such as the ISO weekday (1=Monday) or enum name; use localized numbering only at the presentation layer or in a protocol with an explicit schema.

## 9. Building Calendars and Computing the Start of Week for Any Date

The most common purpose of `fw` is rendering a calendar grid starting on the user's preferred day.

### 9.1. Finding the Day Opening the Week Containing a Date

~~~java
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.temporal.TemporalAdjusters;
import java.time.temporal.WeekFields;
import java.util.Locale;

static LocalDate startOfWeek(LocalDate date, Locale locale) {
    DayOfWeek firstDay = WeekFields.of(locale).getFirstDayOfWeek();
    return date.with(TemporalAdjusters.previousOrSame(firstDay));
}
~~~

This is a **sample method** inside a class. `previousOrSame(firstDay)` returns the date itself if `date` is already that day of the week; otherwise it steps back to the most recent occurrence of that weekday.

For `date = 2024-01-07` (Sunday):

| Locale | Week Start | Start of Week Containing 2024-01-07 |
| --- | --- | --- |
| `en-US` default in tested JDK | Sunday | `2024-01-07` |
| `en-US-u-fw-mon` | Monday | `2024-01-01` |
| `en-US-u-fw-sat-rg-gbzzzz` | Saturday | `2024-01-06` |

Choosing the start of week **does not change the actual instant or time zone**. If the user supplies an `Instant`, convert the `Instant` to a `LocalDate` in the appropriate `ZoneId` **before** computing the user's week; `fw` does not determine the time zone.

### 9.2. Generating Column Header Order for a Calendar Grid

~~~java
DayOfWeek first = WeekFields.of(locale).getFirstDayOfWeek();

var headerDays = java.util.stream.IntStream.range(0, 7)
        .mapToObj(i -> first.plus(i))
        .toList(); // Java 16+
~~~

`DayOfWeek.plus` wraps around the seven-day week, so:

- `fw-mon` → Monday, Tuesday, …, Sunday.
- `fw-sun` → Sunday, Monday, …, Saturday.
- `fw-wed` → Wednesday, Thursday, …, Tuesday.

To display weekday names in the user's language:

~~~java
var labels = headerDays.stream()
        .map(d -> d.getDisplayName(
                java.time.format.TextStyle.SHORT, locale))
        .toList();
~~~

`fw` selects the **order**, while `locale`/language data selects the **displayed names**. Do not hardcode English names or a fixed Mon→Sun table for all locales.

### 9.3. Things to Keep in Mind When Building a Month Grid

- A month's first and last days rarely align with week boundaries; grids usually need leading/trailing cells from adjacent months.
- `startOfWeek(firstDayOfMonth, locale)` gives the first cell of the grid when each row has seven cells.
- Use `LocalDate.plusDays(1)` to iterate cell by cell; do not calculate by adding fixed milliseconds because date/time with time zones and DST is a separate topic.
- If the UI displays **week numbers**, you must also agree on `minimalDaysInFirstWeek` and week-based-year; `fw` alone is not enough.
- If computing work hours in local time, you also need `ZoneId`; `Locale` does not replace a time zone.

## 10. How Far Does `fw` Affect `DateTimeFormatter`?

`java.time.format.DateTimeFormatter` supports several **localized** patterns for days/weekdays/weeks:

- `e`/`c` relate to localized day-of-week forms (numeric or text depending on character count/pattern).
- `E` usually outputs localized weekday names.
- `Y` relates to week-based-year per locale week rules; unlike `y`, which is year-of-era.

Example:

~~~java
var sunday = java.time.LocalDate.of(2024, 1, 7);
var locale = Locale.forLanguageTag("en-US-u-fw-mon");

var numeric = java.time.format.DateTimeFormatter.ofPattern("e", locale);
System.out.println(sunday.format(numeric)); // 7 on the tested JDK
~~~

Here, single-character `e` uses localized day-of-week numbering: Sunday is the seventh day if the week starts on Monday. `DateTimeFormatter.ofPattern("E", locale)` formats the **weekday name**; the Locale does not turn Sunday into Monday.

### 10.1. Avoid Confusing `Y` with `y`

When the first week of the year depends on `fw` and `minimalDaysInFirstWeek`, `weekBasedYear` can differ from the calendar year at the start/end of the year. Therefore:

- For calendar date strings, use the pattern/year matching requirements—typically `uuuu` for proleptic-year in technical dates and exact day/month patterns.
- For ISO week dates, use `WeekFields.ISO` and the week-based-year APIs.
- Do not use `YYYY-MM-dd` as a default recipe for ordinary dates; `Y` is week-based-year and can produce unexpected years near January 1.

If the user specifically requires the ISO-8601 week calendar, do not assume `fw-mon` sets `minimalDays=4`; it does not.

### 10.2. Do Not Assume Every Date Format Changes Because of `fw`

`fw` matters to **APIs that consume week-definition data**. It does not necessarily change all date text formats, month names, date/time styles, work schedules, or third-party tools. Do not test an unrelated format pattern and conclude that Locale `fw` "does not work." Check `WeekFields.of(locale)` directly.

## 11. Creating a Locale with `fw` Using Java APIs

There are two main ways, both suitable for Java 17+.

### 11.1. `Locale.forLanguageTag` When You Have a BCP 47 Tag

~~~java
Locale monday = Locale.forLanguageTag("en-US-u-fw-mon");
Locale saturday = Locale.forLanguageTag("en-US-u-fw-sat");
Locale frenchSunday = Locale.forLanguageTag("fr-FR-u-fw-sun");
~~~

This is convenient when receiving normalized tags from profiles, HTTP headers, or trusted configuration sources. Use `getUnicodeLocaleType("fw")` to inspect the stored type:

~~~java
System.out.println(monday.getUnicodeLocaleType("fw")); // mon
~~~

`Locale.forLanguageTag` is a language-tag parser, **not a validator of whether all Unicode keyword values are semantically valid in CLDR**. For untrusted input, validate business codes.

### 11.2. `Locale.Builder.setUnicodeLocaleKeyword` When Starting from a Base Locale

~~~java
Locale configured = new Locale.Builder()
        .setLocale(Locale.US)
        .setUnicodeLocaleKeyword("fw", "wed")
        .build();

System.out.println(configured.toLanguageTag()); // en-US-u-fw-wed
System.out.println(WeekFields.of(configured).getFirstDayOfWeek());
// WEDNESDAY
~~~

Advantages:

- Preserves the language/region and properties already present in `baseLocale`.
- Adds or replaces only the `fw` Unicode keyword.
- Validates the **syntax** of the key/type.
- Can remove a keyword by setting its type to `null`.

~~~java
Locale withoutOverride = new Locale.Builder()
        .setLocale(configured)
        .setUnicodeLocaleKeyword("fw", null)
        .build();

System.out.println(withoutOverride.getUnicodeLocaleType("fw") == null);
// true
~~~

**Do not confuse with `setExtension('u', ...)`**: that method replaces the entire `u` extension, which can drop other Unicode keywords if not reconstructed properly. When modifying just one keyword, `setUnicodeLocaleKeyword("fw", value)` is clearer.

### 11.3. Do Not Arbitrarily Call `setDefault`

`Locale.setDefault` alters the JVM-wide default setting and can easily affect other requests in a multi-tenant service. Instead, obtain or store the user/request's own `Locale` and pass it to `WeekFields.of`, `DateTimeFormatter`, and UI rendering logic.

If you need a default locale for formatting, `Locale.getDefault(Locale.Category.FORMAT)` may fit at UI boundaries; however, a user's individual choice should still be passed explicitly rather than using global mutation as a request-scoped mechanism.

## 12. Distinguishing **Syntactic Validity** from **Semantic Validity**

This requires special care when `fw` values come from user input.

`Locale.Builder` checks BCP 47 *well-formedness*, but **does not look up the registered values for every Unicode keyword** to confirm the type is semantically valid.

Executed example:

~~~java
Locale unusual = new Locale.Builder()
        .setLocale(Locale.US)
        .setUnicodeLocaleKeyword("fw", "xyz")
        .build();

System.out.println(unusual.getUnicodeLocaleType("fw")); // xyz
~~~

`xyz` consists of three letters, so it passes the **type syntax** check, yet it **is not among the seven standard first-day-of-week values** for `fw`. Do not rely on Builder accepting the string as proof that it is a valid user choice.

If the type is **syntactically** invalid, e.g., contains `!`:

~~~java
try {
    new Locale.Builder().setLanguage("en")
            .setUnicodeLocaleKeyword("fw", "m!");
} catch (java.util.IllformedLocaleException expected) {
    System.out.println("invalid syntax");
}
~~~

Distinguish clearly:

- **Invalid syntax:** Builder throws `IllformedLocaleException`.
- **Valid syntax but unregistered:** Builder can still accept it, like `xyz`.
- **Registered:** one of `mon` through `sun` in an exact allowlist, without guessing.
- **Fallback result when a type is unsupported:** may depend on data/provider; do not rely on it for input error handling.

### 12.1. Validate the Seven Codes Before Creating the Locale

~~~java
private static final java.util.Set<String> VALID_FW =
        java.util.Set.of("mon", "tue", "wed", "thu",
                         "fri", "sat", "sun");

static Locale withFirstDay(Locale base, String requestedFw) {
    java.util.Objects.requireNonNull(base, "base");
    java.util.Objects.requireNonNull(requestedFw, "requestedFw");

    String code = requestedFw.toLowerCase(Locale.ROOT);
    if (!VALID_FW.contains(code)) {
        throw new IllegalArgumentException(
                "Invalid first-day code: " + requestedFw);
    }
    return new Locale.Builder()
            .setLocale(base)
            .setUnicodeLocaleKeyword("fw", code)
            .build();
}
~~~

These are two **illustrative members placed inside a class**, not a standalone main application. `Locale.ROOT` is only used to normalize **technical ASCII codes**; for locale inputs from an untrusted parser, you may also need whitespace/canonical-casing/length-guard policies. Do not strip or auto-correct bad codes beyond the spec if the API requires exact codes only.

In a business API, you can return HTTP 400 / a validation error when `requestedFw` is not in the allowlist rather than silently defaulting in a way that confuses users.

## 13. What Does the `fw` Key **Not** Determine?

### 13.1. It Does Not Define Weekend Days

Unicode CLDR has separate **weekend start/end** data. The first day displayed in a week is different from:

- Whether the user works on Saturday/Sunday.
- Whether the country has public holidays.
- The organization's workweek start day.
- SLA calculation rules, business-day counts, or delivery schedules.
- Which day of the week a batch job runs.

For example, a user with `fw-mon` might still work Tuesday through Saturday. Do not compute business days by testing "days with localized index 1..5" without the system's work schedule and holiday calendar.

### 13.2. It Does Not Change the Time Zone

`Locale.forLanguageTag("en-US-u-fw-mon")` does not set a `ZoneId`. If a system receives an `Instant`, the local date depends on the time zone:

~~~java
java.time.Instant instant = java.time.Instant.parse(
        "2024-01-07T00:30:00Z");
java.time.LocalDate date = instant.atZone(
        java.time.ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();

DayOfWeek first = WeekFields.of(
        Locale.forLanguageTag("vi-VN-u-fw-mon"))
        .getFirstDayOfWeek();
~~~

This is an illustrative snippet. `ZoneId` determines **which local date** an instant falls on; `fw` determines **which day starts the week containing that local date**. Do not use `fw` in place of a time zone or trading-day cutoff.

### 13.3. It Does Not Alter the Actual Date or ISO Weekday Value

Using `fw-sat` does not make `LocalDate.of(2024,1,7)` a Saturday. It is still Sunday; Sunday is merely counted as **day 2 of a Saturday-start week** when using `WeekFields.dayOfWeek()`. Algorithms needing ISO values still use `DayOfWeek.getValue()` / `ChronoField.DAY_OF_WEEK`.

### 13.4. It Does Not Guarantee Every Third-Party Library Understands `fw`

A calendar UI library with its own `firstDayOfWeek` option might **not read** a Java Locale's BCP 47 Unicode extensions. When integrating, map `WeekFields.of(locale).getFirstDayOfWeek()` to the enum/code that library expects. Do not assume that appending `-u-fw-mon` automatically synchronizes every system from Java to the frontend.

## 14. Complete Tested Java 17+ Program

The program verifies regional defaults, `fw`, `rg`, Builder creation, localized numbering, start of week for a date, ISO weeks, and syntax vs. semantics for `fw` codes.

Save with the exact name **`LocaleFirstDayDemo.java`**:

~~~java
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoField;
import java.time.temporal.TemporalAdjusters;
import java.time.temporal.WeekFields;
import java.util.IllformedLocaleException;
import java.util.Locale;

public class LocaleFirstDayDemo {
    static LocalDate startOfWeek(LocalDate date, Locale locale) {
        DayOfWeek first = WeekFields.of(locale).getFirstDayOfWeek();
        return date.with(TemporalAdjusters.previousOrSame(first));
    }

    public static void main(String[] args) {
        Locale us = Locale.forLanguageTag("en-US");
        Locale usMon = Locale.forLanguageTag("en-US-u-fw-mon");
        Locale frSun = Locale.forLanguageTag("fr-FR-u-fw-sun");
        Locale gbOverride = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
        Locale fwWins = Locale.forLanguageTag("en-US-u-fw-sat-rg-gbzzzz");

        System.out.println("us-default=" + WeekFields.of(us).getFirstDayOfWeek());
        System.out.println("us-mon=" + WeekFields.of(usMon).getFirstDayOfWeek());
        System.out.println("us-mon-tag=" + usMon.toLanguageTag());
        System.out.println("us-mon-key=" + usMon.getUnicodeLocaleType("fw"));
        System.out.println("us-mon-region=" + usMon.getCountry());
        System.out.println("fr-sun=" + WeekFields.of(frSun).getFirstDayOfWeek());
        System.out.println("rg-gb=" + WeekFields.of(gbOverride).getFirstDayOfWeek());
        System.out.println("fw-over-rg=" + WeekFields.of(fwWins).getFirstDayOfWeek());
        System.out.println("us-minimal=" +
                WeekFields.of(usMon).getMinimalDaysInFirstWeek());
        System.out.println("gb-minimal=" +
                WeekFields.of(fwWins).getMinimalDaysInFirstWeek());

        LocalDate sunday = LocalDate.of(2024, 1, 7);
        System.out.println("iso-day=" + sunday.getDayOfWeek());
        System.out.println("iso-day-number=" +
                sunday.get(ChronoField.DAY_OF_WEEK));
        System.out.println("localized-mon-number=" +
                sunday.get(WeekFields.of(usMon).dayOfWeek()));
        System.out.println("localized-sun-number=" +
                sunday.get(WeekFields.of(us).dayOfWeek()));
        System.out.println("pattern-e-mon=" +
                sunday.format(DateTimeFormatter.ofPattern("e", usMon)));
        System.out.println("week-start-mon=" + startOfWeek(sunday, usMon));
        System.out.println("week-start-sun=" + startOfWeek(sunday, us));
        System.out.println("week-start-sat=" + startOfWeek(sunday, fwWins));

        LocalDate janFirst = LocalDate.of(2021, 1, 1);
        System.out.println("us-fw-mon-week=" +
                janFirst.get(WeekFields.of(usMon).weekOfWeekBasedYear()));
        System.out.println("iso-week=" +
                janFirst.get(WeekFields.ISO.weekOfWeekBasedYear()));
        System.out.println("iso-week-year=" +
                janFirst.get(WeekFields.ISO.weekBasedYear()));

        Locale built = new Locale.Builder()
                .setLocale(Locale.US)
                .setUnicodeLocaleKeyword("fw", "wed")
                .build();
        System.out.println("built-tag=" + built.toLanguageTag());
        System.out.println("built-first=" +
                WeekFields.of(built).getFirstDayOfWeek());
        Locale removed = new Locale.Builder()
                .setLocale(built)
                .setUnicodeLocaleKeyword("fw", null)
                .build();
        System.out.println("removed-key=" +
                (removed.getUnicodeLocaleType("fw") == null));
        Locale unknown = new Locale.Builder()
                .setLocale(Locale.US)
                .setUnicodeLocaleKeyword("fw", "xyz")
                .build();
        System.out.println("unknown-syntax-accepted=" +
                "xyz".equals(unknown.getUnicodeLocaleType("fw")));
        try {
            new Locale.Builder().setLanguage("en")
                    .setUnicodeLocaleKeyword("fw", "m!");
        } catch (IllformedLocaleException expected) {
            System.out.println("malformed-keyword=rejected");
        }

        System.out.println("iso-fixed=" +
                WeekFields.of(DayOfWeek.MONDAY, 4).equals(WeekFields.ISO));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 LocaleFirstDayDemo.java
java LocaleFirstDayDemo
~~~

**Verified stdout on the available JDK** (regional defaults/minimal days may be affected by JDK locale data, while explicit `fw` results and API rules are the main focus):

~~~text
us-default=SUNDAY
us-mon=MONDAY
us-mon-tag=en-US-u-fw-mon
us-mon-key=mon
us-mon-region=US
fr-sun=SUNDAY
rg-gb=MONDAY
fw-over-rg=SATURDAY
us-minimal=1
gb-minimal=4
iso-day=SUNDAY
iso-day-number=7
localized-mon-number=7
localized-sun-number=1
pattern-e-mon=7
week-start-mon=2024-01-01
week-start-sun=2024-01-07
week-start-sat=2024-01-06
us-fw-mon-week=1
iso-week=53
iso-week-year=2020
built-tag=en-US-u-fw-wed
built-first=WEDNESDAY
removed-key=true
unknown-syntax-accepted=true
malformed-keyword=rejected
iso-fixed=true
~~~

### 14.1. Breakdown by Output Group

**Reading and Writing Locale:**

- `us-mon-tag=en-US-u-fw-mon`: language tag is preserved per BCP 47.
- `us-mon-key=mon`: `getUnicodeLocaleType("fw")` returns the attached day type.
- `us-mon-region=US`: adding `fw` does not alter the base country.

**First-Day-of-Week Overrides:**

- `us-default=SUNDAY` vs. `us-mon=MONDAY`: same US language/region, different first-day-of-week preference.
- `fr-sun=SUNDAY`: although FR typically uses Monday, `fw-sun` overrides it to Sunday.
- `rg-gb=MONDAY` and `fw-over-rg=SATURDAY`: even with a region override present, `fw` decides the first day.
- `us-minimal=1`, `gb-minimal=4`: illustrates that `fw` does not automatically set minDays to 4; regional data still matters.

**Actual Weekday and Localized Day Number:**

- `iso-day=SUNDAY`, `iso-day-number=7`: `LocalDate` and ISO numbers do not change when Locale changes.
- `localized-mon-number=7` vs. `localized-sun-number=1`: the same Sunday is numbered differently when the week starts on a different day.
- `pattern-e-mon=7`: single-letter pattern `e` reflects locale-based numbering in the illustrated case.

**Shifting Week Boundaries:**

- `week-start-mon=2024-01-01`: Sunday Jan 7 belongs to the week starting Monday Jan 1.
- `week-start-sun=2024-01-07`: under Sunday-first, that date itself is the start of the week.
- `week-start-sat=2024-01-06`: under Saturday-first, the start of the week is the preceding Saturday.

**Week Numbering by Year:**

- `us-fw-mon-week=1` vs. `iso-week=53`, `iso-week-year=2020` for `2021-01-01`: both can start on Monday yet differ in `minimalDaysInFirstWeek`.

**Builder and Validation:**

- `built-tag=en-US-u-fw-wed`, `built-first=WEDNESDAY`: Builder attaches the keyword.
- `removed-key=true`: type `null` deletes the `fw` Unicode keyword.
- `unknown-syntax-accepted=true`: keyword type `xyz` is syntactically valid but not a registered `fw` value.
- `malformed-keyword=rejected`: Builder detects a type containing invalid characters.
- `iso-fixed=true`: explicit Monday + 4 equals `WeekFields.ISO`.

### 14.2. What the Example Does **Not** Claim

- Do not assume all countries keep identical CLDR defaults forever; data releases can be updated.
- Do not treat `fw-mon` as synonymous with ISO weeks for all Locales.
- Do not treat `Locale.Builder` as a semantic validator for Unicode keyword registrations.
- Do not assume `DateTimeFormatter` mutates `LocalDate` or ISO weekdays.
- Do not assume `fw` determines time zones, holidays, or an organization's work periods.

## 15. Good Unit Tests: Verify Contracts Instead of Arbitrary Regional Data

### 15.1. Tests You Should Have

~~~java
Locale custom = Locale.forLanguageTag("en-US-u-fw-mon");

assert WeekFields.of(custom).getFirstDayOfWeek()
        == DayOfWeek.MONDAY;

assert "mon".equals(custom.getUnicodeLocaleType("fw"));

assert WeekFields.of(
        Locale.forLanguageTag("en-US-u-fw-sat-rg-gbzzzz"))
        .getFirstDayOfWeek() == DayOfWeek.SATURDAY;
~~~

These are **test assertion patterns** inside a method importing `Locale`, `WeekFields`, and `DayOfWeek`; use JUnit assertions in real project tests because Java `assert` may be disabled without `-ea`.

These conditions rely on **explicit override values** and precedence contracts, making them more suitable for cross-JDK regression tests.

### 15.2. Avoid Tests Relying on Uncontrolled Defaults

~~~java
// Avoid treating this as an immutable business invariant:
assert WeekFields.of(Locale.forLanguageTag("en-US"))
        .getMinimalDaysInFirstWeek() == 1;
~~~

This is an **example of a test that should not be enforced when the product does not control the CLDR source**, not a statement that it is always false. Regional data can vary across providers/JDKs/versions; if reports need fixed rules, use `WeekFields.of(DayOfWeek.MONDAY, 4)` or explicit business configuration.

### 15.3. Test Across Year Boundaries

Include tests for dates such as:

- Dec 30, Dec 31, Jan 01, and start-of-month dates.
- Weeks with `minimalDays=1` vs. `minimalDays=4`.
- Calendars starting Sunday, Monday, Saturday.
- A user changing their `fw` preference without changing language/region.
- A Locale containing both `fw` and `rg`.
- Syntactically invalid `fw` input and syntactically valid input outside the seven registered values.
- Rendering calendar headers matching first day of week and seven-column order.
- When the application persists week numbers, storing **week-based-year + week number + week-rule version** sufficient for reconstruction.

## 16. Common Pitfalls

| Misconception | Consequence | Correct Understanding |
| --- | --- | --- |
| “`fw` is a weekend code” | Wrong work schedules, SLAs | `fw` is only first day of week |
| “`fw` only accepts `mon` or `sun`” | Blocks valid configurations | All seven codes `mon..sun` |
| “`fw-mon` is the same as ISO week” | Wrong week numbers at year boundaries | ISO also requires minDays=4 |
| “`fw` changes actual dates/`DayOfWeek`” | Broken date/time logic | `LocalDate` and ISO weekday do not change |
| “`DayOfWeek.getValue()` follows the locale” | Sunday is always 7 even in Sunday-first weeks | Use `WeekFields.dayOfWeek()` when locale numbering is needed |
| “Country alone suffices to know first day” | Ignores `fw`/`rg` | Use `WeekFields.of(locale)` |
| “`fw` overrides all of region `rg`” | Misunderstands minDays/other formats | `fw` takes precedence for first day; `rg` still has other effects |
| “`Locale.Builder` accepts `xyz`, so `fw=xyz` is valid” | Unrecognized configuration values | Validate against the allowlist of seven types |
| “A locale tag without a region has a fixed week start” | Depends on likely-subtags/provider | Verify runtime or set an explicit override |
| “Switch language to `en-GB` just to get Monday” | Accidentally changes other regional rules | Keep base locale and add `fw-mon` |
| “Having `fw` changes time zone too” | Wrong `LocalDate` from `Instant` | `ZoneId` is a separate concern |
| “Mutate `Locale.setDefault` per request” | Affects other requests in the JVM | Pass Locale explicitly |
| “`YYYY` and `yyyy` are the same” | Wrong year around ISO week-based-year boundaries | Distinguish `Y` from calendar year |
| “Every calendar library reads `fw` automatically” | Frontend and backend disagree on week order | Map explicit `DayOfWeek` if needed |
| “Testing regional defaults on one JDK applies forever” | Brittle tests after CLDR upgrades | Test explicit `fw`; version rules if business requires |
| “First day of week is the first working day” | Wrong shift/holiday schedules | Use separate work-calendar/holiday data |
| “Java 10 can only use legacy approaches” | Misses `java.time` and locale extensions | Prefer current `WeekFields`/`java.time` |
| “`fw` always makes week numbers match ISO weeks” | Inconsistent weekly reports | Specify minDays/week-based-year explicitly |

## 17. Self-Check Exercises with Answers

**Exercise 1.** In `en-US-u-fw-mon`, which key and value specify the start of the week?

**Answer:** `fw` is the Unicode locale key; `mon` is the type indicating Monday. `u` marks the Unicode extension.

**Exercise 2.** Why do you not need to switch `en-US` to `en-GB` to request Monday-first?

**Answer:** You can use `en-US-u-fw-mon`, preserving the primary language/region while overriding only the first-day attribute.

**Exercise 3.** What are the valid `fw` values?

**Answer:** `mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun`.

**Exercise 4.** Which API retrieves the first day of week determined by a `Locale`?

**Answer:** `WeekFields.of(locale).getFirstDayOfWeek()`, returning `DayOfWeek`.

**Exercise 5.** What is the value of `WeekFields.of(Locale.forLanguageTag("en-US-u-fw-mon")).getFirstDayOfWeek()`?

**Answer:** `DayOfWeek.MONDAY`.

**Exercise 6.** Does `fw-mon` automatically equal ISO-8601 week rules?

**Answer:** No. ISO requires Monday + at least four days in the first week of the year; `fw` sets only the first day. `minimalDaysInFirstWeek` still comes from the locale/region/provider.

**Exercise 7.** For `en-US-u-fw-sat-rg-gbzzzz`, what is the first day of the week?

**Answer:** `SATURDAY` because `fw-sat` takes precedence over the first day inferred from `rg-gbzzzz`.

**Exercise 8.** What is `Locale.getCountry()` of `en-US-u-fw-mon`?

**Answer:** `US`. The `fw` keyword does not change the base region.

**Exercise 9.** Does `LocalDate.of(2024,1,7).getDayOfWeek().getValue()` change with `fw`?

**Answer:** No; Sunday has ISO value 7. Locale only affects locale-sensitive APIs when passed to them.

**Exercise 10.** Why can Sunday be number 1 in a US calendar yet still have ISO number 7?

**Answer:** `WeekFields.dayOfWeek()` numbers from the locale's first day, whereas `ChronoField.DAY_OF_WEEK`/`DayOfWeek.getValue()` use fixed Monday=1..Sunday=7.

**Exercise 11.** How do you find the start of the week containing a `LocalDate` for a locale?

**Answer:** Obtain `DayOfWeek first = WeekFields.of(locale).getFirstDayOfWeek()`, then call `date.with(TemporalAdjusters.previousOrSame(first))`.

**Exercise 12.** If a user chooses Wednesday-first, what type is used and is it valid?

**Answer:** `fw-wed`; it is one of the seven registered types.

**Exercise 13.** Can you call `new Locale.Builder().setUnicodeLocaleKeyword("fw","xyz")` without a syntax error?

**Answer:** Yes, because Builder only checks **well-formed syntax**, not whether every type is meaningful in CLDR. Applications should reject `xyz` via an allowlist.

**Exercise 14.** What does the `!` character in type `m!` cause when using Builder?

**Answer:** `IllformedLocaleException` due to invalid language-tag extension syntax.

**Exercise 15.** Why is `Locale.setDefault(...)` unsuitable for per-user preferences in a web server?

**Answer:** It has JVM-global impact, affecting other requests/threads. Pass the Locale per request/user instead of mutating the process default.

**Exercise 16.** Does `fw-mon` automatically provide Saturday and Sunday as days off?

**Answer:** No. Display week start is distinct from weekend/working days/holidays. A separate work calendar is needed.

**Exercise 17.** If an application computes ISO weeks in financial reports, what should it use?

**Answer:** `WeekFields.ISO` or `WeekFields.of(DayOfWeek.MONDAY,4)`. Do not rely on `fw-mon` alone.

**Exercise 18.** Why can 2021-01-01 belong to week-based-year 2020?

**Answer:** Under ISO (Monday + minimalDays=4), 1/1/2021 is a Friday in week 53 of week-based-year 2020. Week-based-year does not necessarily equal calendar year.

**Exercise 19.** Does `fw` automatically change the time zone or the `LocalDate` derived from an `Instant`?

**Answer:** No. First convert the `Instant` using the user's `ZoneId` to get a `LocalDate`, then determine the week start based on `fw`.

**Exercise 20.** If a frontend calendar does not accept Unicode locale extensions, how should you handle it?

**Answer:** The backend or integration layer can translate `WeekFields.of(locale).getFirstDayOfWeek()` into the `firstDayOfWeek` configuration supported by the frontend; verify ISO/localized numbering mapping.

## 18. Checklist for Applying in Java Projects

Before using the `fw` key, verify:

1. Are you solving **display week start**, **week number in year**, or **first working day**? These are three different problems.
2. Does the base Locale have the right language/region, and must they stay intact?
3. Does the user have an explicit `fw` or rely on provider/CLDR defaults?
4. If building tags from input, have you validated against the exact seven `fw` types?
5. Are you obtaining the first day of week via `WeekFields.of(locale)` rather than hardcoding countries?
6. If `rg` is also present, do you understand `fw` takes precedence for first day?
7. If computing week numbers, have you agreed on `minimalDaysInFirstWeek` and week-based-year?
8. If ISO weeks are required, are you explicitly using `WeekFields.ISO` or Monday+4?
9. Are you confusing localized day-of-week index with ISO `DayOfWeek.getValue()`?
10. Are you obtaining `LocalDate` in the proper `ZoneId` before computing weeks?
11. Are you avoiding global `Locale.setDefault` when handling multiple users?
12. Does the UI use the same first-day preference as the backend?
13. For calendars showing weekday names, are names taken from Locale and ordering from `WeekFields`?
14. For scheduling/HR, do you have independent weekend/holiday/working-calendar rules?
15. Do unit tests cover `fw-mon`, `fw-sun`, `fw-sat`, and `fw`+`rg`?
16. Do tests near year boundaries check week and week-based-year?
17. Are locale/CLDR data changes controlled across JDK upgrades if the business needs strict invariance?
18. Is the API clearly documented regarding first day of week, weekday numbering, ISO weeks, and time zones?

## 19. Official Still-Applicable Documentation

1. [Oracle – Internationalization Enhancements in JDK 10](https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-10.htm): confirms Java 10 expanded support for Unicode locale extensions `cu`, `fw`, `rg`, and `tz`.
2. [Java SE 17 – WeekFields](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/temporal/WeekFields.html): `of(Locale)`, precedence of `fw` over `rg`, `getFirstDayOfWeek`, `getMinimalDaysInFirstWeek`, `dayOfWeek`, and week-numbering fields.
3. [Java SE 25 – WeekFields](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/WeekFields.html): evidence that `fw`/`rg` behavior still applies in modern JDKs.
4. [Java SE 17 – Locale](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html): BCP 47, Unicode locale keywords, `forLanguageTag`/`toLanguageTag`, and `getUnicodeLocaleType`.
5. [Java SE 17 – Locale.Builder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.Builder.html): `setUnicodeLocaleKeyword` and the difference between syntax checks and semantic checks.
6. [Unicode CLDR / UTS #35 – Unicode First Day Identifier](https://www.unicode.org/reports/tr35/tr35.html): definition of `fw` and the list of standard values for first day of week.
7. [Unicode CLDR – BCP47 calendar keyword registry](https://github.com/unicode-org/cldr/blob/main/common/bcp47/calendar.xml): the types `mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun`.
8. [Unicode CLDR – Week Data / First Day Overrides](https://www.unicode.org/reports/tr35/tr35-dates.html): first day vs. weekend/working day, and day-override precedence rules.
9. [Java SE 17 – DayOfWeek](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/DayOfWeek.html): ISO enum order and `getValue()`.
10. [Java SE 17 – TemporalAdjusters](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/temporal/TemporalAdjusters.html): `previousOrSame(DayOfWeek)` to obtain the start date of a week.
11. [Java SE 17 – DateTimeFormatter](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html): localized weekday patterns `e`/`c` and week-based-year `Y`.
12. [Java SE 17 – LocalDate](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/LocalDate.html): handling dates independently of Locale/ZoneId once you have a `LocalDate`.

**Summary:** The Unicode locale extension **`fw`** lets you specify the **first day of the week** without changing language or region: `en-US-u-fw-mon` means US English with Monday-first. `WeekFields.of(locale)` is the standard API to read that rule; `fw` takes precedence over the first day inferred from `rg`. Do not confuse the first-day preference with **weekends, working days, time zones**, or full **ISO-8601 week rules**. For fixed ISO week calculations, use `WeekFields.ISO`; for localized calendars, use a Locale with an explicit `fw` and validate input against the allowlist of seven values.