# Testing week boundaries, currency conventions, and time zones with `Locale` in Java applications

## 1. Objectives and scope

In multilingual applications, `Locale` affects how calendars, weeks, numbers, and currencies are displayed. However, **`Locale` is not a time zone**, does not guarantee a single universal week-numbering algorithm, and cannot replace business rules regarding money or points in time.

Bugs frequently surface only at **boundaries**: which week number a year-start/year-end date falls into, which currency is chosen when a user's region differs from the business region, or which local clock time is **skipped or repeated** during Daylight Saving Time (DST) transitions.

Java 10 expanded support for the Unicode Locale Extensions **`cu`** (currency), **`fw`** (first day of week), **`rg`** (region override), and **`tz`** (time zone) in relevant APIs. Java 10 also added `DateTimeFormatter.localizedBy(Locale)`. These APIs **remain valid in modern Java**. The keys `ca` (calendar) and `nu` (numbering system) existed prior to Java 10 and may appear alongside the keys above.

After this lesson, you can:

- Design test suites around week starts/ends and **week-based year** boundaries.
- Distinguish `WeekFields.ISO`, `WeekFields.of(locale)`, and `WeekFields.SUNDAY_START`, along with first-day-of-week and minimal-days-in-first-week rules.
- Validate `fw`, `rg`, `cu`, and the precedence order of Unicode locale keywords.
- Test `Currency` selection and currency formatting without depending on `$`, `€` symbols or separators that vary across CLDR updates.
- Test time zones with `ZoneId`, `Instant`, `LocalDateTime`, and `ZoneRules`; detect DST **gaps** and **overlaps**.
- Understand `tz` in BCP 47 and the difference between `DateTimeFormatter.localizedBy(locale)` and `withLocale(locale)`.
- Run Java 17+ tests with deterministic output and know what must be verified on the real deployment environment.

> Guiding principle: **separate core data from presentation**, specify locale/zone/currency explicitly per contract, test using fixed dates and instants, and never use today's date or host defaults as fixtures.

## 2. Three categories of boundaries to test

| Category | Core data | Depends on | Pitfalls |
| --- | --- | --- | --- |
| Weeks | `LocalDate` | First day of week, minimal days in first week, week-based-year rules | Jan 1 can belong to the **previous week-based year** |
| Currencies | `BigDecimal`, `Currency` code | ISO 4217 code, region/`cu` key, display rules, rounding | Language `en` does not imply USD; symbols can collide |
| Time zones | `Instant`, `ZoneId`, or local date-time with conversion policy | IANA time-zone rules, DST and tzdb version, `tz` key where supported | A local clock hour may **not exist** or may **occur twice** |

A single `Locale` can express multiple preferences simultaneously, e.g.:

~~~text
en-US-u-cu-eur-fw-mon-tz-usnyc
~~~

Here:

- `en-US`: English language, United States region.
- `cu-eur`: prefers Euro in supporting currency services.
- `fw-mon`: week starts on Monday in supporting calendar/week services.
- `tz-usnyc`: Unicode time-zone type for New York in services supporting `tz`.

**Note:** a Locale tag expresses **preferences** only. There is no guarantee every API honors every extension; check the **contract of each API actually called**.

## 3. Testing the first day of the week: `fw`, `rg`, and `WeekFields`

`java.time.temporal.WeekFields` defines two factors:

1. **First day of week**: e.g., Monday or Sunday.
2. **Minimal days in first week**: minimum number of days in the new year required for a week to count as **week 1 of the week-based year**.

Knowing only the first day of the week is **not enough** to determine week numbers at the start or end of a year.

~~~java
import java.time.DayOfWeek;
import java.time.temporal.WeekFields;
import java.util.Locale;

Locale mon = Locale.forLanguageTag("en-US-u-fw-mon");
Locale sun = Locale.forLanguageTag("en-US-u-fw-sun");

WeekFields mondayFirst = WeekFields.of(mon);
WeekFields sundayFirst = WeekFields.of(sun);

System.out.println(mondayFirst.getFirstDayOfWeek()); // MONDAY
System.out.println(sundayFirst.getFirstDayOfWeek()); // SUNDAY
~~~

Starting in Java 10, `WeekFields.of(Locale)` honors **`fw`** and **`rg`** extensions when supported by locale/provider data. If both are present, **explicit `fw` takes precedence** over the first day implied by `rg`.

For example, `rg-gbzzzz` requests GB regional conventions (where weeks normally start on Monday), while `fw-sun` explicitly requests Sunday:

~~~java
Locale override = Locale.forLanguageTag(
        "en-US-u-fw-sun-rg-gbzzzz"
);

DayOfWeek first = WeekFields.of(override).getFirstDayOfWeek();
// SUNDAY on JDKs supporting Unicode locale extensions
~~~

Do not look solely at `locale.getCountry()` to infer all conventions: `rg` can override the region **used for localization data** while the base country subtag remains `US`.

### 3.1. `fw` does not set `minimalDaysInFirstWeek` to ISO

An important misconception: `fw-mon` **only requests Monday as the first day of the week**; it does not promise `getMinimalDaysInFirstWeek() == 4`.

On the tested JDK, for `en-US-u-fw-mon`:

~~~java
WeekFields fields = WeekFields.of(
        Locale.forLanguageTag("en-US-u-fw-mon")
);

System.out.println(fields.getFirstDayOfWeek()); // MONDAY
System.out.println(fields.getMinimalDaysInFirstWeek()); // 1
~~~

Meanwhile:

~~~java
WeekFields iso = WeekFields.ISO;
System.out.println(iso.getFirstDayOfWeek()); // MONDAY
System.out.println(iso.getMinimalDaysInFirstWeek()); // 4
~~~

**Both rule sets start the week on Monday, yet they can yield different week numbers at year boundaries.**

If business rules require ISO-8601, use **`WeekFields.ISO`** explicitly. If user-regional rules are desired, use `WeekFields.of(locale)`; when stable test assertions are required, specify the locale provider or assert the returned properties individually.

## 4. Year boundary: week 53 of the previous year or week 1 of the new year?

Consider **Friday, 2021-01-01**:

~~~java
import java.time.LocalDate;
import java.time.temporal.WeekFields;

LocalDate date = LocalDate.of(2021, 1, 1);

int isoWeek = date.get(WeekFields.ISO.weekOfWeekBasedYear());
int isoWeekYear = date.get(WeekFields.ISO.weekBasedYear());

int sundayWeek = date.get(
        WeekFields.SUNDAY_START.weekOfWeekBasedYear()
);
int sundayWeekYear = date.get(
        WeekFields.SUNDAY_START.weekBasedYear()
);
~~~

Results:

| Rule | First day of week | Minimal days in first week | Week number | Week-based year |
| --- | --- | --- | --- | --- |
| `WeekFields.ISO` | Monday | 4 | **53** | **2020** |
| `WeekFields.SUNDAY_START` | Sunday | 1 | **1** | **2021** |

This is not a bug: `2021-01-01` belongs to **calendar year 2021**, yet under ISO it lies in **week 53 of week-based year 2020**.

Three distinct fields:

- `date.getYear()`: calendar year, `2021`.
- `date.get(wf.weekBasedYear())`: week-based year per selected `WeekFields`, here `2020`.
- `date.get(wf.weekOfWeekBasedYear())`: week number within that week-based year, here `53`.

Never combine `date.getYear()` with `weekOfWeekBasedYear()` indiscriminately to produce `2021-W53`: that can be a wrong week label.

### 4.1. Dates to include in a test suite

| Date fixture | Reason |
| --- | --- |
| 2020-12-28 (Monday) | Start of the final ISO week of 2020 |
| 2020-12-31 | Last day of 2020, inside ISO week 53 |
| **2021-01-01** | First day of the year, yet belongs to ISO week-based-year 2020 |
| 2021-01-03 | Sunday, right at the week-transition point under different rules |
| 2021-01-04 (Monday) | Start of ISO week 1 of week-based-year 2021 |
| Month-transition date, e.g., 2024-09-01 | Checks that `weekOfMonth()` can differ when changing `fw`/minimal days |

Tests should not hardcode every week number against user locale data. Separate **invariant ISO contract tests** from **locale-sensitive tests** verified against the target environment's provider.

### 4.2. `weekOfYear()` differs from `weekOfWeekBasedYear()`

`WeekFields.weekOfYear()` counts weeks **within the calendar year** and can return **week 0** for days preceding week 1 under minimal-days rules. `weekOfWeekBasedYear()` pairs with `weekBasedYear()` and gives the week number of the corresponding **week-based year**.

When storing week codes for reports, clarify whether you use **ISO week-year** or **calendar-year week**; never switch between the two models while keeping the same `year`, `week` field names.

A formatting choice requiring care:

~~~java
// YYYY is week-based-year; uuuu is proleptic calendar year.
// Pattern "YYYY-'W'ww-e" uses the week rules of the formatter's Locale.
~~~

Use `DateTimeFormatter.ISO_WEEK_DATE` or `WeekFields.ISO` if storage formatting demands ISO; do not rely on the JVM's default Locale.

## 5. Testing currency conventions with `cu` and `rg`

`Currency.getInstance(Locale)` inspects the region code and relevant Unicode locale keywords. Since Java 10, **`cu`** can explicitly specify a currency, while **`rg`** can override the region used to choose the default currency.

~~~java
import java.util.Currency;
import java.util.Locale;

Locale euroInUS = Locale.forLanguageTag("en-US-u-cu-eur");
Locale gbRegion = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
Locale gbButEuro = Locale.forLanguageTag(
        "en-US-u-cu-eur-rg-gbzzzz"
);

System.out.println(Currency.getInstance(euroInUS).getCurrencyCode()); // EUR
System.out.println(Currency.getInstance(gbRegion).getCurrencyCode()); // GBP
System.out.println(Currency.getInstance(gbButEuro).getCurrencyCode()); // EUR
~~~

**Precedence:** when both `cu` and `rg` are present, the currency code from **explicit `cu` takes precedence** over the currency implicitly chosen via `rg`. Language `en` and base region `US` do not force formatting in USD in all cases.

### 5.1. Check currency codes, not display glyphs

~~~java
import java.text.NumberFormat;

NumberFormat formatter = NumberFormat.getCurrencyInstance(euroInUS);
Currency selected = formatter.getCurrency();

System.out.println(selected.getCurrencyCode()); // EUR
~~~

When formatting amounts, **currency symbols**, thousands separators, symbol placement, whitespace, and decimal marks depend on locale/provider and can change when CLDR updates. Hence if your goal is verifying the **selected currency**, tests should compare **`getCurrencyCode()`** rather than strictly matching strings like `"€12.50"`.

Only compare full rendered strings when **that exact UI output** is under test and you control the locale provider and runtime. Keep in mind that symbols such as `$` do not uniquely identify a currency without regional context.

### 5.2. Rounding rules and decimal fractions are not uniform

Currencies do not all have **two** decimal places under standard rules. `Currency.getDefaultFractionDigits()` looks up standard digit counts or returns `-1` for currencies without defined fraction digits.

In payment logic, never assume:

~~~java
// Wrong if treated as a rule for every currency:
int fractionDigits = 2;
~~~

Use `BigDecimal` for monetary amounts, an **explicitly stated** rounding policy (such as `RoundingMode.HALF_EVEN` if mandated by business rules), and the appropriate `Currency` code. Currency metadata can update over time; **settlement rules of payment processors or banks** need not match the JDK's default fraction digits.

Example inside a method:

~~~java
BigDecimal amount = new BigDecimal("12.50");
Currency currency = Currency.getInstance("EUR");

System.out.println(currency.getCurrencyCode()); // EUR
System.out.println(amount.toPlainString());      // 12.50
~~~

Store **amount and currency unit** separately; format into localized strings **at the display boundary**. Never parse a string formatted in another locale to determine the settlement amount.

### 5.3. `Locale` does not prove a transaction is permitted to use that currency

`cu-eur` expresses a **display/selection preference** supported by the API; it does not convert a stored amount's unit, does not perform EUR/USD FX conversion, and does not verify that a payment method supports EUR. Separate:

- **Transaction currency**: actual currency of the transaction, usually governed by business contracts.
- **Display locale/currency**: presentation choice for the viewer.
- **Exchange rate/conversion**: separate business process when converting funds; never performed automatically inside `Currency` or `NumberFormat`.

Never call `Currency.getInstance(userLocale)` and blindly replace the currency code stored with a transaction.

## 6. Time zones: `Locale` and `ZoneId` are two different things

A `Locale` describes formatting preferences; **`ZoneId`** represents the set of rules computing time-zone offsets over time.

In Java, for a concrete instant:

~~~java
import java.time.Instant;
import java.time.ZoneId;

Instant when = Instant.parse("2024-07-01T12:00:00Z");
ZoneId newYork = ZoneId.of("America/New_York");

System.out.println(when.atZone(newYork).toLocalTime()); // 08:00
~~~

`ZoneId.of("America/New_York")` is an **IANA region-based identifier**. `America/New_York` carries DST transition rules across time; it is not merely a fixed `-05:00` offset.

Do not treat **`en-US`** as the New York time zone: one country can span multiple time zones, and `Locale.forLanguageTag("en-US")` does not change `ZoneId.systemDefault()`.

### 6.1. Unicode key `tz` in Java 10

The Unicode Locale Extension `tz` has its own standard types, e.g.:

~~~text
en-US-u-tz-usnyc
~~~

`usnyc` is the Unicode time-zone type for New York, **not the IANA string `America/New_York`**. Never pass `usnyc` to `ZoneId.of` expecting a valid IANA ID.

In supporting APIs such as `DateTimeFormatter.localizedBy(Locale)` (Java 10+), this code can resolve to the corresponding `ZoneId`:

~~~java
import java.time.format.DateTimeFormatter;
import java.util.Locale;

Locale locale = Locale.forLanguageTag("en-US-u-tz-usnyc");
DateTimeFormatter base = DateTimeFormatter.ofPattern(
        "uuuu-MM-dd HH:mm XXX", Locale.US
);
DateTimeFormatter localized = base.localizedBy(locale);

// On tested JDKs: localized.getZone() is America/New_York.
~~~

For business scheduling in a user's region, it is usually clearer to store an **explicit IANA `ZoneId`** in user/system configuration and `Instant` for timestamps. Use `tz` to drive formatters when the application accepts localization preferences via Unicode language tags.

### 6.2. `withLocale` is not equivalent to `localizedBy`

`DateTimeFormatter.withLocale(locale)` sets the Locale, primarily for strings/patterns containing localizable elements. It **does not automatically apply** all Unicode keywords to set chronology, numbering system, or time zone.

Conversely, `localizedBy(locale)` can apply `ca`, `nu`, `rg`, and `tz` per contract:

~~~java
Locale tz = Locale.forLanguageTag("en-US-u-tz-usnyc");
DateTimeFormatter f = DateTimeFormatter.ofPattern(
        "uuuu-MM-dd HH:mm XXX", Locale.US
);

System.out.println(f.withLocale(tz).getZone()); // null
System.out.println(f.localizedBy(tz).getZone()); // America/New_York
~~~

If `withZone(...)` was explicitly configured and `localizedBy(...)` is also called, **chaining order affects the result**: the later call can overwrite the earlier setting. Always inspect the final formatter with `getZone()` and test with a fixed `Instant`.

## 7. DST boundaries: non-existent hours and repeated hours

Common sources of scheduling bugs are **DST gaps** and **DST overlaps**. Use historical dates in `America/New_York` in **2024** for testing instead of relying on the current year.

### 7.1. Gap: 02:30 on 2024-03-10 does not exist

When New York transitions from UTC-05:00 to UTC-04:00 on the morning of March 10, 2024, clocks jump from **01:59:59** to **03:00:00**. Therefore:

~~~java
ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime gap = LocalDateTime.of(2024, 3, 10, 2, 30);

int validOffsets = zone.getRules().getValidOffsets(gap).size();
// 0: no valid offsets.
~~~

Normally, calling `gap.atZone(zone)` **adjusts** the non-existent time forward past the gap (here `03:30`) instead of throwing by default. If business rules **forbid silently shifting appointments**, inspect `ZoneRules.getValidOffsets(localDateTime)` and reject or ask the user to confirm.

### 7.2. Overlap: 01:30 on 2024-11-03 occurs twice

When New York returns to UTC-05:00, **01:30** happens twice with two valid offsets:

~~~java
LocalDateTime overlap = LocalDateTime.of(2024, 11, 3, 1, 30);
var offsets = zone.getRules().getValidOffsets(overlap);

// 2 valid offsets: -04:00 and -05:00.
~~~

Without a disambiguation policy, `overlap.atZone(zone)` defaults to the earlier offset of the overlap (`-04:00` here). This is a testable rule, yet **never assume that default fits every business case**.

For appointments, you may need the user to select the **first 01:30 or the second**. Once selected, store the `Instant` or a `ZonedDateTime` with the actual offset, not merely the string `2024-11-03 01:30`.

### 7.3. Checking the duration of a local calendar day

A calendar "day" is not always 24 hours measured by `Duration`:

~~~java
ZoneId ny = ZoneId.of("America/New_York");

long springHours = Duration.between(
        LocalDate.of(2024, 3, 10).atStartOfDay(ny),
        LocalDate.of(2024, 3, 11).atStartOfDay(ny)
).toHours(); // 23

long autumnHours = Duration.between(
        LocalDate.of(2024, 11, 3).atStartOfDay(ny),
        LocalDate.of(2024, 11, 4).atStartOfDay(ny)
).toHours(); // 25
~~~

For **local-date** reporting windows, compute boundaries using `LocalDate.atStartOfDay(zone)` of the start date and the following day. Never take start-of-day and add a fixed `24` hours across all regions, as DST alters day lengths.

When measuring elapsed physical time between two instants, use `Instant` and `Duration`. When advancing calendar days, use `LocalDate.plusDays(1)` and convert via the appropriate `ZoneId`. Never equate "add one calendar day" with "add 24 hours."

## 8. Java 17+ program verifying all three boundary groups

The following program uses **fixed dates/times**, independent of the default time zone or `LocalDate.now()`. It uses APIs from Java 10 onward, while compiling and running directly on **JDK 17+**.

Save as **LocaleBoundaryTests.java**:

~~~java
import java.text.NumberFormat;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.temporal.WeekFields;
import java.util.Currency;
import java.util.Locale;

public class LocaleBoundaryTests {
    private static void require(boolean condition, String name) {
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    public static void main(String[] args) {
        // (1) fw, rg keys and week-year boundaries.
        Locale mon = Locale.forLanguageTag("en-US-u-fw-mon");
        Locale sun = Locale.forLanguageTag("en-US-u-fw-sun");
        Locale both = Locale.forLanguageTag(
                "en-US-u-fw-sun-rg-gbzzzz"
        );

        WeekFields monday = WeekFields.of(mon);
        WeekFields sunday = WeekFields.of(sun);

        System.out.println("fw mon: " + monday.getFirstDayOfWeek());
        System.out.println("fw sun: " + sunday.getFirstDayOfWeek());
        System.out.println(
                "fw beats rg: "
                        + WeekFields.of(both).getFirstDayOfWeek()
        );
        System.out.println(
                "fw mon minimal days: "
                        + monday.getMinimalDaysInFirstWeek()
        );

        LocalDate jan1 = LocalDate.of(2021, 1, 1);
        WeekFields iso = WeekFields.ISO;
        WeekFields sunStart = WeekFields.SUNDAY_START;

        System.out.println("ISO week: "
                + jan1.get(iso.weekOfWeekBasedYear()));
        System.out.println("ISO week-year: "
                + jan1.get(iso.weekBasedYear()));
        System.out.println("Sunday week: "
                + jan1.get(sunStart.weekOfWeekBasedYear()));
        System.out.println("Sunday week-year: "
                + jan1.get(sunStart.weekBasedYear()));

        // (2) cu/rg and currency code, avoiding CLDR-dependent symbols.
        Locale eur = Locale.forLanguageTag("en-US-u-cu-eur");
        Locale gb = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
        Locale gbEur = Locale.forLanguageTag(
                "en-US-u-cu-eur-rg-gbzzzz"
        );

        System.out.println("cu override: "
                + Currency.getInstance(eur).getCurrencyCode());
        System.out.println("rg override: "
                + Currency.getInstance(gb).getCurrencyCode());
        System.out.println("cu beats rg: "
                + Currency.getInstance(gbEur).getCurrencyCode());
        System.out.println("currency formatter: "
                + NumberFormat.getCurrencyInstance(eur)
                        .getCurrency().getCurrencyCode());

        // (3) DST gap/overlap: use region-based ZoneId.
        ZoneId ny = ZoneId.of("America/New_York");
        LocalDateTime gap = LocalDateTime.of(2024, 3, 10, 2, 30);
        LocalDateTime overlap = LocalDateTime.of(2024, 11, 3, 1, 30);

        System.out.println("gap valid offsets: "
                + ny.getRules().getValidOffsets(gap).size());
        System.out.println("overlap valid offsets: "
                + ny.getRules().getValidOffsets(overlap).size());
        System.out.println("gap adjusted time: "
                + gap.atZone(ny).toLocalTime());
        System.out.println("overlap earlier offset: "
                + overlap.atZone(ny).getOffset());

        Instant before = Instant.parse("2024-03-10T06:59:59Z");
        Instant after = before.plusSeconds(1);

        System.out.println("before transition: "
                + before.atZone(ny).toLocalTime() + " "
                + before.atZone(ny).getOffset());
        System.out.println("after transition: "
                + after.atZone(ny).toLocalTime() + " "
                + after.atZone(ny).getOffset());

        long springHours = Duration.between(
                LocalDate.of(2024, 3, 10).atStartOfDay(ny),
                LocalDate.of(2024, 3, 11).atStartOfDay(ny)
        ).toHours();
        long fallHours = Duration.between(
                LocalDate.of(2024, 11, 3).atStartOfDay(ny),
                LocalDate.of(2024, 11, 4).atStartOfDay(ny)
        ).toHours();

        System.out.println("spring day hours: " + springHours);
        System.out.println("fall day hours: " + fallHours);

        // (4) tz from Unicode Locale Extension.
        Locale tz = Locale.forLanguageTag("en-US-u-tz-usnyc");
        DateTimeFormatter base = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd HH:mm XXX", Locale.US
        );
        DateTimeFormatter localized = base.localizedBy(tz);

        System.out.println("tz token: "
                + tz.getUnicodeLocaleType("tz"));
        System.out.println("localized zone: " + localized.getZone());
        System.out.println("withLocale zone: "
                + base.withLocale(tz).getZone());
        System.out.println("localized instant: " + localized.format(
                Instant.parse("2024-07-01T12:00:00Z")
        ));
        System.out.println("explicit zone wins: "
                + localized.withZone(ZoneId.of("UTC")).getZone());

        // Critical invariants, independent of currency text.
        require(monday.getFirstDayOfWeek().toString()
                .equals("MONDAY"), "fw-mon");
        require(sunday.getFirstDayOfWeek().toString()
                .equals("SUNDAY"), "fw-sun");
        require(jan1.get(iso.weekOfWeekBasedYear()) == 53,
                "ISO week");
        require(jan1.get(iso.weekBasedYear()) == 2020,
                "ISO week-year");
        require(Currency.getInstance(gbEur).getCurrencyCode()
                .equals("EUR"), "cu beats rg");
        require(ny.getRules().getValidOffsets(gap).isEmpty(),
                "DST gap");
        require(ny.getRules().getValidOffsets(overlap).size() == 2,
                "DST overlap");
        require(springHours == 23 && fallHours == 25,
                "DST day length");

        System.out.println("assertions: PASS");
    }
}
~~~

Compile and run:

~~~bash
javac LocaleBoundaryTests.java
java LocaleBoundaryTests
~~~

Output verified on a JDK with matching Unicode locale and tzdb data:

~~~text
fw mon: MONDAY
fw sun: SUNDAY
fw beats rg: SUNDAY
fw mon minimal days: 1
ISO week: 53
ISO week-year: 2020
Sunday week: 1
Sunday week-year: 2021
cu override: EUR
rg override: GBP
cu beats rg: EUR
currency formatter: EUR
gap valid offsets: 0
overlap valid offsets: 2
gap adjusted time: 03:30
overlap earlier offset: -04:00
before transition: 01:59:59 -05:00
after transition: 03:00 -04:00
spring day hours: 23
fall day hours: 25
tz token: usnyc
localized zone: America/New_York
withLocale zone: null
localized instant: 2024-07-01 08:00 -04:00
explicit zone wins: UTC
assertions: PASS
~~~

These results highlight the **API contract** and boundary cases rather than claiming every runtime shares identical CLDR/tzdb versions. If deploying on a custom runtime stripped of locale data or using a different tzdb version, verify on that target environment. The ISO week assertions and core behavior checks help separate logic bugs from localization data differences.

## 9. Explaining the key tests

### 9.1. Locale-based weeks are not necessarily equivalent to ISO

The line `fw mon minimal days: 1` emphasizes that `fw-mon` does not promote week rules to ISO. For US and the tested JDK data, Monday-first still has **minimal days = 1**, versus ISO = 4. `WeekFields.of(locale)` fits when user-regional rules are desired; `WeekFields.ISO` fits when a protocol or report mandates ISO.

### 9.2. `cu` and `rg` select currency units, not exchange-rate conversions

`rg-gbzzzz` makes Java pick GBP from the override region; adding `cu-eur` makes EUR take precedence. However, an amount stored in GBP is not converted to EUR. `NumberFormat.getCurrencyInstance(eur).getCurrency()` proves which currency the formatter selected, not that a transaction amount was converted.

### 9.3. DST gap/overlap is a problem of turning local time into an instant

`ZoneRules.getValidOffsets(local)` reveals the number of options:

| List size | Meaning | Application policy to decide |
| --- | --- | --- |
| `1` | Normal local time | Maps to a single instant |
| `0` | Gap: non-existent hour | Reject, shift time, or prompt user again |
| `2` | Overlap: hour occurs twice | Choose earlier/later offset per business logic |

`LocalDateTime.atZone(zone)` has default behavior for resolving gaps/overlaps. Not every scheduling app wants that default. When accepting `LocalDateTime` from user forms, check `zone.getRules().getValidOffsets(...)` before storing a concrete `Instant`.

### 9.4. `tz` is applied by `localizedBy`, not implicitly used by every API

`localized.getZone()` verifies the formatter received the `tz=usnyc` choice. `base.withLocale(tz).getZone() == null` in the program reminds us that **merely setting the locale** does not set the zone. Calling `withZone(UTC)` after `localizedBy` yields UTC; configuration order must be explicit.

## 10. Application-level test scenarios

A solid unit-test suite should pair with integration tests in real environments. Build a checklist by layer:

| Layer / flow | Fixture | What to verify |
| --- | --- | --- |
| ISO week reporting API | 2021-01-01 | Returns `2020-W53`, not `2021-W53` |
| US locale calendar UI | `fw=sun` | First column is Sunday |
| US UI calendar where user chooses Monday | `fw=mon` | First column is Monday; **do not assume ISO week-year** |
| Region override with explicit `fw` | `en-US-u-fw-sun-rg-gbzzzz` | `fw` takes precedence |
| Overridden currency formatting | `en-US-u-cu-eur` | `Currency` has code `EUR` |
| Implicit currency from region override | `en-US-u-rg-gbzzzz` | Selects `GBP` per runtime metadata |
| Both `cu` and `rg` present | `en-US-u-cu-eur-rg-gbzzzz` | `cu=EUR` takes precedence |
| Appointment at DST gap | New York, 2024-03-10 02:30 | Detects **zero valid offsets** |
| Appointment at DST overlap | New York, 2024-11-03 01:30 | Detects **two offsets**, applies selection policy |
| Daily report across DST | 2024-03-10 and 2024-11-03 in New York | Actual window spans 23 and 25 hours respectively |
| Formatter reading `tz` | `en-US-u-tz-usnyc` | Inspect `getZone()` after `localizedBy` |
| Changing host default timezone | Run tests under two different `user.timezone` settings | Logic using explicit `ZoneId` remains unchanged |
| Different provider/CLDR | Target JDK runtime | Confirm glyphs/symbols/patterns needed by UX |

For UI week-start logic, you can compute the start of a week like this:

~~~java
LocalDate date = LocalDate.of(2024, 9, 1);
WeekFields fields = WeekFields.of(
        Locale.forLanguageTag("en-US-u-fw-mon")
);

LocalDate startOfWeek = date.with(
        java.time.temporal.TemporalAdjusters.previousOrSame(
                fields.getFirstDayOfWeek()
        )
);
~~~

This is an **illustrative snippet inside a method**. Stepping back to the first day of the week handles the date range for display; when calculating week numbers/week-years, still apply the matching `minimalDaysInFirstWeek` rule.

## 11. Writing stable unit tests with `Clock` and explicit config

In production code, functionality reading current time should accept a `Clock` or external timestamp for testability:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;

Clock fixed = Clock.fixed(
        Instant.parse("2024-03-10T07:00:00Z"),
        ZoneId.of("America/New_York")
);

Instant now = Instant.now(fixed);
// Always equals 2024-03-10T07:00:00Z in tests.
~~~

For local-date logic:

~~~java
LocalDate localToday = LocalDate.now(fixed);
// 2024-03-10 in this fixture.
~~~

**Never use no-arg `LocalDate.now()`** in date-sensitive tests, or `ZoneId.systemDefault()` when testing user time zones; both couple tests to CI environments, developer laptops, and execution clock time.

Also avoid calling global `Locale.setDefault(...)` in regular tests when `Locale` can be passed explicitly: mutating JVM-wide defaults can interfere with tests running in parallel.

With JUnit 5, the `require(...)` checks in the runnable program can be turned into `assertEquals`/`assertTrue` per fixture. However, this lesson requires no extra dependencies; `main` lets you verify contracts using standard `javac`/`java`.

## 12. Time zones are not fixed offsets

Commonly confused types:

| Type | Meaning | When to use |
| --- | --- | --- |
| `Instant` | Absolute point in time | Recording when an event/transaction happened |
| `ZoneId.of("America/New_York")` | Region with historical and DST rules | Scheduling or displaying a user's local time |
| `ZoneOffset.ofHours(-5)` | Fixed UTC-05:00 offset | Data with an already-known concrete offset; does not model DST |
| `LocalDateTime` | Wall-clock date/time without zone/offset | User display input; must be resolved when converting to an instant |
| `ZonedDateTime` | Date/time with zone and resolved offset | Geographic scheduling with time-zone rules |

If you store only `UTC-05:00` for New York year-round, summer DST timestamps will be off by one hour because New York uses `UTC-04:00`. To represent a region's full rules, store the **IANA `ZoneId`**, not just an offset.

Time-zone rules can change due to legislative decisions and **tzdb** updates. Therefore tests far in the future should not treat DST transitions as immutable truths. When upgrading JDK/tzdb, review time-zone fixtures and scheduling policies.

## 13. Common mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Thinking every Monday-start week is ISO | ISO also requires minimal 4 days in week 1 | Use `WeekFields.ISO` for ISO; check `minimalDaysInFirstWeek` |
| Pairing `date.getYear()` with `weekOfWeekBasedYear()` | Can mismatch year and week at Jan 1 boundary | Pair `weekBasedYear()` with `weekOfWeekBasedYear()` |
| Confusing `weekOfYear` with `weekOfWeekBasedYear` | Different contracts; `weekOfYear` can return week 0 | Pick one model and test boundaries |
| Thinking `fw` overrides all week rules | `fw` selects only the first day of the week | Check `minimalDays` as well |
| Thinking country `US` always forces USD | `cu` and `rg` can override selection | Inspect `Currency.getCurrencyCode()` |
| Asserting exact currency strings across providers in unit tests | Symbols, grouping, spacing, and patterns can change | Test currency codes and formatting separately |
| Assuming every currency has 2 decimal digits | ISO and business rules vary | Use explicit `Currency`/financial rules |
| Thinking changing `Locale` converts monetary values | `Locale` supports display preferences only | Handle FX rates/transactions independently |
| Thinking `Locale` is a time zone | `Locale` is not equivalent to `ZoneId` | Store explicit geographic zones |
| Using a fixed offset for New York year-round | Ignores DST and history | Use `America/New_York` |
| Thinking every local time is valid and unique | Gaps have 0 offsets; overlaps have 2 | Check `ZoneRules.getValidOffsets` |
| Thinking a day always equals 24 elapsed hours | Days crossing DST can be 23 or 25 hours | Compute from start-of-day of both dates in the zone |
| Thinking `withLocale` applies `tz` like `localizedBy` | The two methods have different contracts | Use `localizedBy` to apply Unicode keywords |
| Passing `usnyc` directly to `ZoneId.of` | That is a Unicode timezone type, not an IANA `ZoneId` | Use `America/New_York` for business zones |
| Tests relying on `now`, default locale/timezone | Tests become flaky across CI and run times | Use fixed fixtures, `Clock.fixed`, explicit Locale and `ZoneId` |
| Mutating `Locale.setDefault` in parallel tests | Affects the entire JVM | Pass Locale directly to APIs |

## 14. Self-assessment questions

### Question 1 — week-year boundary

For `LocalDate.of(2021,1,1)`, what do `WeekFields.ISO.weekOfWeekBasedYear()` and `weekBasedYear()` return?

**Answer:** `53` and `2020`. The calendar year of that date is still 2021.

### Question 2 — specifying `fw-mon`

If `WeekFields.of(Locale.forLanguageTag("en-US-u-fw-mon"))` has Monday as its first day, can you conclude it is identical to `WeekFields.ISO`?

**Answer:** No. `minimalDaysInFirstWeek` still differs; on the tested JDK, US locale with `fw-mon` still has minimal days = 1, whereas ISO has 4.

### Question 3 — `cu` and `rg` precedence

Which currency does Locale `en-US-u-cu-eur-rg-gbzzzz` request from `Currency.getInstance`?

**Answer:** **EUR**, because `cu` is specified explicitly and takes precedence over the currency chosen via `rg`.

### Question 4 — the `$` symbol

A unit test compares `NumberFormat.getCurrencyInstance(locale).format(amount)` against a fixed string containing `$`. Is that test sufficient to confirm the transaction uses USD?

**Answer:** No. Symbols depend on locale/provider and can be ambiguous. Inspect the **ISO currency code** on both the transaction and formatter; monetary math/FX conversion is separate business logic.

### Question 5 — non-existent time

A user picks New York, **2024-03-10**, at **02:30**. How many offsets does `ZoneRules.getValidOffsets` return?

**Answer:** **0**. That is a DST gap; the application must have a policy to reject or adjust rather than silently treating it as a unique instant.

### Question 6 — repeated time

A user picks New York, **2024-11-03**, at **01:30**. How many valid offsets exist?

**Answer:** **2** (`-04:00` and `-05:00`). To identify a unique point in time, choose an offset per business policy.

### Question 7 — `tz` in Locale

Do `DateTimeFormatter.localizedBy(Locale.forLanguageTag("en-US-u-tz-usnyc"))` and `withLocale(...)` have the same effect on zone?

**Answer:** No. `localizedBy` can map `tz` to the New York zone; `withLocale` does not automatically override zone from extensions in that way.

### Question 8 — right problem scope

A daily New York report sets `start` at midnight 2024-03-10 and computes `end = start.plusHours(24)`. Is `end` guaranteed to be the start of 2024-03-11?

**Answer:** **No**. Due to DST, March 10 lasts only **23 actual hours**; compute the next day's start using `LocalDate.plusDays(1).atStartOfDay(zone)` for calendar-day reports.

## 15. Takeaways and reference documentation

- Java 10 expanded Unicode locale keywords **`cu`, `fw`, `rg`, `tz`**; the APIs remain active in current Java.
- Week testing must verify both **first day of the week** and **minimal days in the first week**. For ISO standards, use `WeekFields.ISO`; for user display, consider `WeekFields.of(locale)`.
- `weekBasedYear()` **can differ from calendar year** at year boundaries.
- For currencies, explicit `cu` takes precedence over `rg` when supported by the API. Always assert **ISO currency codes**, not only symbols or localized text.
- `Currency`/`NumberFormat` do not automatically perform FX conversions or validate transactions.
- `Locale` does not replace `ZoneId`; use **IANA `ZoneId`** for temporal business logic.
- DST can create **gaps = 0 offsets** and **overlaps = 2 offsets**. Calendar days crossing DST are not always 24 hours long.
- Java 10's `DateTimeFormatter.localizedBy(Locale)` can apply `tz`; `withLocale(Locale)` is not equivalent.
- Reliable tests use **fixed dates/`Instant`s**, `Clock.fixed`, explicit locale/zone/currency, and verify the target CLDR/tzdb runtime environment.

Official standards still applicable:

- [Oracle — Internationalization Enhancements in JDK 10](https://docs.oracle.com/en/java/javase/17/intl/internationalization-enhancements1.html)
- [Java SE 17 — `Locale` and Unicode Locale Extensions](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html)
- [Java SE 17 — `WeekFields.of(Locale)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/temporal/WeekFields.html)
- [Java SE 17 — `Calendar`, first week and `fw`/`rg`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Calendar.html)
- [Java SE 17 — `Currency.getInstance(Locale)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Currency.html)
- [Java SE 17 — `NumberFormat.getCurrencyInstance(Locale)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/NumberFormat.html)
- [Java SE 17 — `DateTimeFormatter.localizedBy(Locale)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Java SE 17 — `ZoneRules.getValidOffsets(LocalDateTime)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/zone/ZoneRules.html)
- [Java SE 17 — `ZoneId`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZoneId.html)

**Conclusion:** To test `Locale` in applications, intentionally choose fixtures at **week/year boundaries**, **overridden currency codes**, and **DST gap/overlap instants**. Never turn display preferences into business rules or depend on runtime defaults. Proper tests validate **data contracts and temporal rules** first, and verify locale display strings in the target environment second.
