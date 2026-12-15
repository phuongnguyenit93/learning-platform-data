# Testing Currency, First Day of Week, and Time Zones by Locale (Java 10+)

## 1. Comprehensive Hands-on Problem: One Transaction, Multiple Local Conventions

An application serves users in Vietnam, the United States, France, and Japan. For the exact same transaction instant, the UI may need to display:

- **Currency** according to a language/region and the **actual business currency** of the transaction.
- **First day of the week** according to the market—for instance, weeks in the US typically start on Sunday, while France starts on Monday.
- **Date/time** according to the geographical region chosen by the user or event, such as `America/New_York`, `Europe/Paris`, or `Asia/Ho_Chi_Minh`.

These three requirements all appear "locale-based," yet **they are not the same thing**. Using `Locale` to guess time zones or asserting currency strings against hardcoded literals across all JDKs makes test suites brittle.

This is a hands-on project in the **Java 10** module. The APIs used—`Locale.forLanguageTag`, `Currency`, `NumberFormat`, `WeekFields`, `Instant`, `ZoneId`, `DateTimeFormatter`—remain supported in current Java releases. The main program compiles with **Java 17+**. Specifically, `DateTimeFormatter.localizedBy(Locale)` was introduced in **Java 10** and is used to explain how a `Locale` carrying a Unicode extension can affect time zones.

### Objectives

After completing this lesson, you can:

1. Construct `Locale` using BCP 47 without relying on the test machine's default locale.
2. Use `Currency.getInstance(Locale)` to obtain the ISO 4217 code and `NumberFormat.getCurrencyInstance(Locale)` to format money, without confusing **currency** with **display symbol**.
3. Use `WeekFields.of(Locale)` to check the first day of the week and minimal days in the first week, distinguishing it from `WeekFields.ISO`.
4. Use `ZoneId`/`Instant`/`ZonedDateTime` to compute exact instants and offsets, decoupling time zones from language conventions.
5. Understand the special case where `localizedBy(Locale)` reads Unicode extension `u-tz-...` and `WeekFields` reads `u-fw-...`.
6. Write tests that are **stable at the semantic level** rather than hardcoding strings that may shift across CLDR, locale providers, or TZDB versions.
7. Test year/week boundaries, DST gaps/overlaps, fraction digits, and time-zone offsets.
8. Identify assertions dependent on JDK data that should be **environment-pinned or reviewed on runtime upgrades**.
9. Build a verification program with **real assertions** that exits non-zero when expectations fail.

**Convention:** monetary amounts are business values of type `BigDecimal`; `Locale` is a presentation convention; `Currency` is the settlement unit; `ZoneId` holds a region's time rules; `Instant` is an absolute point in time. Never collapse those four distinct concepts into one "country" variable.

## 2. Clearly Separating Three Questions

| Business question | Primary API | Right input | What CANNOT be inferred automatically |
| --- | --- | --- | --- |
| "Currency unit and display format?" | `Currency`, `NumberFormat` | Currency code and `Locale` | `Locale` does not reliably tell you the transaction's currency |
| "Which day starts the week?" | `WeekFields.of(locale)` | `Locale` or business calendar rule | Cannot assume ISO Monday for every country |
| "At what local time did the event occur where?" | `Instant`, `ZoneId`, `ZonedDateTime` | `Instant` + `ZoneId`/IANA region | `Locale` usually does not identify a unique time zone |

For instance, a user has `Locale.forLanguageTag("fr-FR")` while viewing an event hosted in New York. They may expect:

- settlement currency: `USD` (because the transaction was priced in US dollars);
- number and date formatting: `fr-FR` (French language conventions);
- calendar week: possibly French, starting `MONDAY`;
- event time zone: `America/New_York` (even though the user's language is French).

Picking `Europe/Paris` simply because the `Locale` has region `FR` would **display the wrong event time**. A single country can also span multiple time zones, so no universal `Locale → ZoneId` mapping works accurately for all users.

### Fourth Dimension: Business Records May Enforce Fixed Rules

A company might define "revenue weeks start on Monday" across all markets regardless of `Locale`. In that case, use `WeekFields.ISO` or `WeekFields.of(DayOfWeek.MONDAY, 4)` per business contract, **not** blindly `WeekFields.of(userLocale)`. Selecting the right policy matters more than whatever locale data happens to ship on the machine.

## 3. Creating `Locale` Properly on Modern JDKs

### 3.1. BCP 47 Language Tags

Use:

```java
Locale us = Locale.forLanguageTag("en-US");
Locale fr = Locale.forLanguageTag("fr-FR");
Locale jp = Locale.forLanguageTag("ja-JP");
Locale vn = Locale.forLanguageTag("vi-VN");
```

This is an **illustrative snippet inside a method**; add `import java.util.Locale;` when using it. `Locale.forLanguageTag` supports IETF BCP 47 syntax and is supported on Java 17+.

Main components:

- `en`, `fr`, `ja`, `vi`: **language**.
- `US`, `FR`, `JP`, `VN`: **region**.
- BCP 47 also supports script/variant subtags and Unicode locale extensions (`u-...`).

Do not use `Locale.toString()` as a durable cross-system interchange identifier; prefer `toLanguageTag()` and individually validated fields.

### 3.2. Do Not Use Deprecated Constructors in New Code

On modern JDKs, constructors such as `new Locale("en", "US")` have been **deprecated since Java 19**. Although historically common, they should no longer be recommended for new code.

Prefer `Locale.forLanguageTag("en-US")` or `Locale.Builder`. `Locale.of(...)` also exists on newer JDKs, yet **was added after Java 17**; to keep examples runnable from Java 17 onward, this lesson uses `forLanguageTag`.

### 3.3. A `Locale` Need Not Have a Region

`Locale.forLanguageTag("en")` specifies only a language, with no country/region code. `Currency.getInstance(locale)` requires a valid region and can throw `IllegalArgumentException` if no country is present.

**Never** assume `Locale.getDefault()` always has a valid region to infer a currency. If a user only picks language `en`, the application must retrieve the country/currency from the profile, contract, billing location, or explicit user choice.

### 3.4. Default `DISPLAY` and `FORMAT` Locales

Java distinguishes:

- `Locale.getDefault(Locale.Category.DISPLAY)`: default for UI labels/names.
- `Locale.getDefault(Locale.Category.FORMAT)`: default for formatting dates, numbers, and money.
- `Locale.getDefault()`: general VM default.

Factory methods that omit a `Locale` parameter may use the `FORMAT` default. Thus a test like:

```java
NumberFormat.getCurrencyInstance().format(1234.50)
```

can produce different output on a developer laptop vs. a CI runner.

**In tests, pass `Locale` explicitly.** Avoid calling `Locale.setDefault(...)` in parallel unit tests: it mutates **global VM state** and can affect unrelated tests. If you must test default-locale behavior, isolate the process or guarantee strict isolation and state restoration.

## 4. Testing Currencies: ISO 4217 Code vs. Display String

### 4.1. Obtaining `Currency` by Region

```java
Locale locale = Locale.forLanguageTag("vi-VN");
Currency currency = Currency.getInstance(locale);
String isoCode = currency.getCurrencyCode(); // VND in the test JDK
```

`Currency.getInstance(Locale)` associates a currency with the **Locale's country/region**, not primarily its language. JDK data can update when countries change currencies over time. It can also return `null` for regions without a currency.

Snapshot verified on OpenJDK 24.0.2:

| Locale | ISO code | Default fraction digits |
| --- | --- | ---: |
| `en-US` | `USD` | 2 |
| `fr-FR` | `EUR` | 2 |
| `ja-JP` | `JPY` | 0 |
| `vi-VN` | `VND` | 0 |

`getDefaultFractionDigits()` is the default decimal precision from currency metadata; it is **not** a complete rounding specification for payment systems. When handling money, define units, scale, rounding, tax, cash rounding, and payment-method rules explicitly in the contract.

### 4.2. Use `BigDecimal` to Represent Money

```java
BigDecimal amount = new BigDecimal("1234.50");
```

Constructing `BigDecimal` from a decimal string literal avoids binary floating-point inaccuracies of `double` for monetary calculations. Never pass `new BigDecimal(0.1)` expecting exact decimal `0.1`.

**Distinguish the numeric amount from the currency code.** A bare `BigDecimal("100")` does not say whether it is 100 VND, 100 EUR, or 100 JPY. Applications should store the **currency code** alongside the amount (e.g., a Money domain type) rather than guessing from the user's `Locale`.

### 4.3. Formatting by Locale

```java
NumberFormat fmt = NumberFormat.getCurrencyInstance(locale);
String display = fmt.format(amount);
```

For the same amount, output can vary in:

- grouping and decimal separators;
- currency symbol placement;
- `$`/`€`/`¥`/`₫` symbols vs. ISO codes;
- ordinary space, NBSP, or narrow NBSP;
- fraction-digit count;
- runtime CLDR data and locale providers.

Sample formats a reader might see (illustrative, **not** to be used as literal assertions across all JDKs):

```text
en-US: $1,234.50
fr-FR: 1 234,50 €
ja-JP: ￥1,234
vi-VN: 1.234 ₫
```

Whitespace characters in localized outputs may be Unicode NBSP or narrow NBSP; never call `trim()` or ad-hoc replacements assuming semantics remain intact.

### 4.4. Writing Tests Resilient to Unicode/CLDR Changes

**Do check:**

- `Currency.getInstance(locale).getCurrencyCode()` matches the business code or expected snapshot;
- `fmt.getCurrency()` equals the `Currency` configured on the formatter;
- formatted text is non-blank;
- sign and decimal places if required by policy;
- when parsing back, match exact formatter, locale, and rounding policy.

**Avoid:**

```java
// Fragile example, not a recommended assertion.
assert formatted.equals("1 234,50 €");
```

It can fail because an ordinary space differs from NBSP/narrow NBSP even when the JDK formatted everything properly.

### 4.5. `setCurrency` Does Not Automatically Update Fraction Digits

Suppose a transaction is in CHF while the user selects `en-US`:

```java
NumberFormat fmt = NumberFormat.getCurrencyInstance(
        Locale.forLanguageTag("en-US"));
fmt.setCurrency(Currency.getInstance("CHF"));
```

**Easy-to-miss detail:** per `NumberFormat.setCurrency`'s API docs, changing the currency **does not automatically update** the formatter's minimum/maximum fraction digits. When formatting must match the new currency's fraction digits, configure scale/fraction digits explicitly per policy rather than assuming `setCurrency` alone suffices.

If a payment amount is in VND while the user's `Locale` is France, never pick EUR just because of `fr-FR`. Set `Currency` from the **transaction's currency**, and `Locale` from **display conventions**. Those are two independent axes.

### 4.6. `NumberFormat` Is Mutable

`NumberFormat`/`DecimalFormat` expose setters and are not thread-safe for concurrent access. Never share a single instance across requests while calling `setCurrency` on it. Create formatters per request, clone/confine per thread, or use a cache without concurrent mutation.

`Currency` and `Locale` are immutable value-like data objects suitable for reuse; mutable formatters require separate lifecycle management.

### 4.7. Currency Data Is a Runtime Snapshot

`Currency.getInstance(locale)` reads the Java runtime's database; countries can change currencies over time. Hardcoding "Country X always uses currency Y" when interpreting years-old accounting records can misread historical data.

For transactions, **persist the ISO currency code as of transaction time**. Use locale lookup only for UI defaults or selection, overridable whenever the contract requires.

## 5. Testing First Day of Week with `WeekFields.of(Locale)`

### 5.1. A Week Has Two Parameters, Not Just One

`WeekFields` specifies:

1. `getFirstDayOfWeek()` — which day begins the week.
2. `getMinimalDaysInFirstWeek()` — minimum number of days in the new year required for **week 1**.

Verified snapshot examples:

| Locale | First day | Minimal days in first week |
| --- | --- | ---: |
| `en-US` | `SUNDAY` | 1 |
| `fr-FR` | `MONDAY` | 4 |
| `ja-JP` | `SUNDAY` | 1 |
| `vi-VN` | `MONDAY` | 1 |

**Note:** `vi-VN` starts on Monday in the tested JDK data yet has `minimalDays=1`, **differing** from `WeekFields.ISO` which has Monday and `minimalDays=4`. Checking only the first day is therefore insufficient if software calculates `week-of-year`.

Week data comes from the runtime's locale service provider/CLDR and can be updated. Region-specific expectations should be **reviewed** when upgrading JDK/CLDR.

### 5.2. `WeekFields.ISO` Is Its Own Fixed Rule

`WeekFields.ISO` defines:

- first day of week: `MONDAY`;
- minimal 4 days in the first week of the year.

`WeekFields.of(Locale.US)` typically **differs** from ISO. `WeekFields.of(Locale.FRANCE)` in this lesson's snapshot **happens to match** ISO rules, yet should not be treated as the definition of ISO. ISO is a fixed standard; `Locale` provides cultural/regional data.

### 5.3. January 1 Can Belong to the Previous Week-Based Year

Example `LocalDate.of(2021, 1, 1)`:

| Week policy | Week-based year | Week number |
| --- | ---: | ---: |
| `WeekFields.of(Locale.US)` | 2021 | 1 |
| `WeekFields.of(Locale.FRANCE)` | 2020 | 53 |
| `WeekFields.ISO` | 2020 | 53 |

This is a crucial **year-boundary** case: calendar date 2021-01-01 can fall in **week 53 of week-based-year 2020**. Never take `date.getYear()` and blindly pair it with `weekOfWeekBasedYear()`.

### 5.4. Querying All Week Components

```java
WeekFields wf = WeekFields.of(locale);
LocalDate date = LocalDate.of(2021, 1, 1);

int week = date.get(wf.weekOfWeekBasedYear());
int weekYear = date.get(wf.weekBasedYear());
DayOfWeek first = wf.getFirstDayOfWeek();
int minimal = wf.getMinimalDaysInFirstWeek();
```

This snippet illustrates usage inside a method without standalone declarations/imports. Tests should verify the **pair `(weekYear, week)`**, not just the week number alone.

### 5.5. Finding the Start of the Week for a `LocalDate`

```java
LocalDate startOfWeek = date.with(
        TemporalAdjusters.previousOrSame(wf.getFirstDayOfWeek()));
```

Given a `LocalDate`, this aligns the date to the start of its week under the `Locale`'s rules. There is **no** need to apply time zones in pure calendar-date arithmetic, because `LocalDate` does not represent an instant on the timeline.

**However**, when starting from an `Instant`, convert the `Instant` to the required `ZoneId` **before** calling `toLocalDate()`, otherwise the date can shift near midnight across time zones.

### 5.6. Unicode `fw` Extension Can Override First Day of Week

BCP 47 locale:

```java
Locale mondayUS = Locale.forLanguageTag("en-US-u-fw-mon");
DayOfWeek first = WeekFields.of(mondayUS).getFirstDayOfWeek();
```

In the tested JDK, the result is `MONDAY` instead of standard `en-US`'s `SUNDAY`. This Unicode extension can express a user preference or policy encoded inside the locale identifier.

**Do not** blindly strip locale extensions when requirements say "follow user preference" without evaluating the impact. Conversely, if the application mandates ISO, do not let a Unicode `fw` extension alter business rules; use explicit `WeekFields.ISO`.

### 5.7. Pattern `Y` Differs from `y`

In `DateTimeFormatter` patterns:

- `y` is **year-of-era** for the calendar date under the chronology;
- `Y` is **localized week-based-year**;
- `w` is week of week-based-year;
- `W` is week of month;
- `E` is day-of-week name; `e`/`c` are localized day-of-week forms.

Around the December/January boundary, pattern `YYYY-MM-dd` can display a **week-based year** differing from the **calendar year**, making a valid `LocalDate` appear wrong. For calendar dates, prefer `uuuu-MM-dd` (ISO local date); for weeks, use `WeekFields.weekBasedYear()`/`weekOfWeekBasedYear()` or patterns verified for the target `Locale`.

## 6. Time Zones: `Locale` Is Presentation, `ZoneId` Holds Time Rules

### 6.1. Two Users Can Share a `Locale` in Different Time Zones

People using `Locale.US` may live in New York, Los Angeles, or Honolulu. Conversely, a user with `Locale.FRANCE` may be traveling in Japan.

Therefore:

```java
Locale locale = Locale.forLanguageTag("fr-FR");
ZoneId zone = ZoneId.of("America/New_York");
```

is a completely valid combination. `Locale` governs display formatting, while `ZoneId` governs **how an instant converts into local date and time**.

Never rely on `Locale.getCountry()` to guess an IANA zone. Country-to-default-zone tables are **business preferences** to ask about or confirm, not reliable universal deductions.

### 6.2. `Instant`, `ZonedDateTime`, and `LocalDateTime` Differ

| Type | Knows absolute instant? | Knows zone/rules? | Use when |
| --- | --- | --- | --- |
| `Instant` | **Yes** | UTC timeline, no region zone attached | Event timestamps, logs, transactions |
| `ZonedDateTime` | **Yes**, date/time + zone/offset | **Yes** | Region-aware schedules/events with DST |
| `OffsetDateTime` | **Yes** | Knows fixed offset only, not full region rules | API payloads carrying an offset |
| `LocalDateTime` | **No** | **No** | Wall-clock time without a zone, business-hour configs |
| `LocalDate` | **No** | **No** | Calendar date independent of time of day |

Never store a `LocalDateTime` as a transaction timestamp without its **zone/offset** or conversion contract, because it can land inside a DST gap or overlap.

### 6.3. Use Region-Based IANA `ZoneId`s

Examples:

```java
ZoneId.of("America/New_York");
ZoneId.of("Europe/Paris");
ZoneId.of("Asia/Tokyo");
ZoneId.of("Asia/Ho_Chi_Minh");
```

These are unambiguous zone IDs supported in the test JDK. They carry historical **`ZoneRules`** and transition rules. Never use ambiguous abbreviations like `CST` in business data: they have multiple regional meanings, and several short IDs have been deprecated or remapped across TZDB versions.

### 6.4. Do Not Confuse a Fixed Offset with a Time-Zone Region

`ZoneOffset.ofHours(1)` is a fixed `+01:00` offset, unaware that Paris uses `+02:00` during summer.

`ZoneId.of("Europe/Paris")` uses region rules; early January 2024 is `+01:00` and mid-July 2024 is `+02:00` in the tested JDK data. Using fixed `+01:00` for all Paris timestamps would miscalculate summer schedules.

### 6.5. Same `Instant`, Four Time Displays

The lesson uses two fixed instants:

```text
WINTER = 2024-01-15T12:00:00Z
SUMMER = 2024-07-15T12:00:00Z
```

Verified offsets on OpenJDK 24.0.2:

| `ZoneId` | January offset | July offset |
| --- | --- | --- |
| `America/New_York` | `-05:00` | `-04:00` |
| `Europe/Paris` | `+01:00` | `+02:00` |
| `Asia/Tokyo` | `+09:00` | `+09:00` |
| `Asia/Ho_Chi_Minh` | `+07:00` | `+07:00` |

**These come from region and instant data, never inferred from `Locale`.** Historical and future offsets depend on TZDB; governments can change rules, and runtimes receive updates. For strict CI reproducibility, **pin the JDK/tzdb build** and review snapshot diffs on upgrades.

### 6.6. DST Gaps and Overlaps

In `America/New_York`:

- **2024-03-10 02:30** is a local time inside a **gap** when clocks spring forward (zero valid offsets).
- **2024-11-03 01:30** is a local time inside an **overlap** when clocks fall back (two valid offsets).

Using:

```java
ZoneId ny = ZoneId.of("America/New_York");

int gapOffsets = ny.getRules()
        .getValidOffsets(LocalDateTime.of(2024, 3, 10, 2, 30)).size();

int overlapOffsets = ny.getRules()
        .getValidOffsets(LocalDateTime.of(2024, 11, 3, 1, 30)).size();
```

The tested JDK snapshot yields `gapOffsets=0` and `overlapOffsets=2`. **Never** assume every `LocalDateTime` maps to a unique `Instant`.

When accepting wall-clock times from users, define policies for gaps and overlaps: reject, prompt for offset selection, or apply agreed resolution rules. Never adjust manually by adding/subtracting hours.

## 7. `DateTimeFormatter`: Formatting with `Locale` and Explicit `ZoneId`

### 7.1. Safe, Unambiguous Approach

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDateTime(FormatStyle.FULL)
                .withLocale(locale)
                .withZone(zone);

String label = formatter.format(instant);
```

- `ofLocalizedDateTime(FormatStyle.FULL)` picks a localized style.
- `withLocale(locale)` picks language and presentation pattern.
- `withZone(zone)` picks the zone used to convert `Instant` into local date/time.
- `format(instant)` uses both settings.

**Do not hardcode `label`** in cross-JDK tests: CLDR updates can change weekday names, comma placement, Unicode spaces, time-zone names, or phrases like "Summer Time."

Instead, verify `formatter.getLocale()` / `formatter.getZone()`, ensure `label` is non-blank, and verify the `Instant`-to-zone logic.

### 7.2. `withLocale` Does Not Switch to the Country's Time Zone

`withLocale(Locale.FRANCE)` changes text/pattern localization only. A formatter already configured with `withZone(ZoneId.of("Europe/Paris"))` keeps the Paris zone even if its locale changes to `en-US`.

In the demo, we verify the exact same **Paris zone** is preserved when creating English and French formatters. This proves the two choices are **independent**.

### 7.3. Important Java 10 Addition: `localizedBy(Locale)`

`DateTimeFormatter.localizedBy(Locale)` was added **in Java 10**. Unlike `withLocale`, which sets only the locale override, `localizedBy` can also extract **calendar**, **numbering system**, **region override**, and **time zone** from Unicode extensions:

- `u-ca-...` for chronology/calendar;
- `u-nu-...` for numbering system;
- `u-rg-...` for region override;
- `u-tz-...` for time zone.

Verified example on JDK 24:

```java
Locale special = Locale.forLanguageTag("en-US-u-tz-usnyc");

DateTimeFormatter a = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.FULL)
        .withLocale(special);

DateTimeFormatter b = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.FULL)
        .localizedBy(special);
```

- `a.getZone()` remains `null` if the base formatter had no zone override.
- `b.getZone()` becomes `America/New_York` per the tested JDK's locale/tz mapping data.

**Know this detail so you do not overstate "`Locale` can never affect time zones."** More accurately: **Locale normally controls only presentation conventions; for reliable business behavior, pass `ZoneId` explicitly**. The `localizedBy` API has a dedicated mechanism to apply Unicode `tz` extensions per the JDK 10+ contract.

### 7.4. Order of `localizedBy` and `withZone` Matters

Per the API docs, `localizedBy` can override a previously configured zone if the `Locale` carries a Unicode `tz` extension. Thus:

```java
base.withZone(zone).localizedBy(localeWithTzExtension)
```

may not behave the same as:

```java
base.localizedBy(localeWithTzExtension).withZone(zone)
```

If business logic requires an explicit zone to override any user locale extensions, place `withZone(zone)` last (or use `withLocale(locale)` when only localized text is wanted), and write a test locking in that order against regressions.

### 7.5. `FormatStyle.FULL` Requires a Zone When Formatting Instants

Per the API, `LONG`/`FULL` localized formatters typically require time-zone information when formatting instants. With an `Instant` input, supply a zone via `withZone`, or format a `ZonedDateTime` that already carries a zone.

**Do not** assume `Locale.forLanguageTag("fr-FR")` alone suffices to format an `Instant` in Paris time. Missing a zone causes `DateTimeException` or lacks time-zone context.

## 8. Test Dataset: Four Regions, Two Instants, One Year Boundary

The lab uses:

| Case | Locale tag | Expected currency | Week first/min | Explicit `ZoneId` |
| --- | --- | --- | --- | --- |
| US | `en-US` | `USD` | `SUNDAY` / 1 | `America/New_York` |
| France | `fr-FR` | `EUR` | `MONDAY` / 4 | `Europe/Paris` |
| Japan | `ja-JP` | `JPY` | `SUNDAY` / 1 | `Asia/Tokyo` |
| Vietnam | `vi-VN` | `VND` | `MONDAY` / 1 | `Asia/Ho_Chi_Minh` |

**Expected values are an empirical snapshot on OpenJDK 24.0.2.** Because locale, currency, and tzdb data can change, treat this as a **regression matrix**: if a JDK upgrade causes a mismatch, determine whether it is a legitimate data update or an application bug before changing tests.

A good practice: separate **API invariants** (`Instant` is zone-independent, a week has 7 days, `Currency` has an ISO code) from **localization snapshots** (USD/EUR/JPY/VND, first day, translated labels, tz offsets at the test instants).

## 9. Standalone Java 17+ Program with Real Assertions

The following program is a **runnable test harness** using only the standard JDK—no JUnit or external dependencies needed:

- exercises `Locale`, `Currency`, and `NumberFormat`;
- verifies first day / minimal days via `WeekFields`;
- checks offsets of two fixed `Instant`s;
- verifies week 1 / 2021-01-01 across US, France, and ISO;
- checks New York DST gap and overlap;
- checks Unicode `fw` and `tz` extensions;
- distinguishes `withLocale` vs. `localizedBy`;
- fails with `AssertionError` if expectations break, instead of printing `false` and exiting 0.

**Save as `LocaleCurrencyWeekZone428.java`:**

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.time.temporal.WeekFields;
import java.util.Currency;
import java.util.List;
import java.util.Locale;

public final class LocaleCurrencyWeekZone428 {
    private static final Instant WINTER =
            Instant.parse("2024-01-15T12:00:00Z");
    private static final Instant SUMMER =
            Instant.parse("2024-07-15T12:00:00Z");

    private record Scenario(
            String tag,
            String currencyCode,
            int fractionDigits,
            DayOfWeek firstDay,
            int minimalDays,
            String zoneId,
            String winterOffset,
            String summerOffset) {}

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void verify(Scenario s) {
        Locale locale = Locale.forLanguageTag(s.tag());
        Currency currency = Currency.getInstance(locale);
        WeekFields weeks = WeekFields.of(locale);
        ZoneId zone = ZoneId.of(s.zoneId());

        check(currency != null, "missing currency: " + s.tag());
        check(currency.getCurrencyCode().equals(s.currencyCode()),
                "currency code changed: " + s.tag());
        check(currency.getDefaultFractionDigits() == s.fractionDigits(),
                "fraction digits changed: " + s.tag());
        check(weeks.getFirstDayOfWeek() == s.firstDay(),
                "first day changed: " + s.tag());
        check(weeks.getMinimalDaysInFirstWeek() == s.minimalDays(),
                "minimal days changed: " + s.tag());

        String winterOffset = WINTER.atZone(zone).getOffset().getId();
        String summerOffset = SUMMER.atZone(zone).getOffset().getId();
        check(winterOffset.equals(s.winterOffset()),
                "winter offset changed: " + s.zoneId());
        check(summerOffset.equals(s.summerOffset()),
                "summer offset changed: " + s.zoneId());

        NumberFormat money = NumberFormat.getCurrencyInstance(locale);
        check(currency.equals(money.getCurrency()),
                "formatter currency changed: " + s.tag());
        String formatted = money.format(new BigDecimal("1234.50"));
        check(!formatted.isBlank(), "empty money text: " + s.tag());

        DateTimeFormatter dateTime =
                DateTimeFormatter.ofLocalizedDateTime(FormatStyle.FULL)
                        .withLocale(locale)
                        .withZone(zone);
        check(!dateTime.format(WINTER).isBlank(),
                "empty localized time text: " + s.tag());
        check(zone.equals(dateTime.getZone()),
                "zone override lost: " + s.tag());

        System.out.printf(Locale.ROOT,
                "locale=%s currency=%s digits=%d first=%s min=%d "
                        + "zone=%s winter=%s summer=%s moneyTextPresent=true%n",
                s.tag(), currency.getCurrencyCode(),
                currency.getDefaultFractionDigits(),
                weeks.getFirstDayOfWeek(),
                weeks.getMinimalDaysInFirstWeek(),
                zone.getId(), winterOffset, summerOffset);
    }

    public static void main(String[] args) {
        List<Scenario> scenarios = List.of(
                new Scenario("en-US", "USD", 2, DayOfWeek.SUNDAY, 1,
                        "America/New_York", "-05:00", "-04:00"),
                new Scenario("fr-FR", "EUR", 2, DayOfWeek.MONDAY, 4,
                        "Europe/Paris", "+01:00", "+02:00"),
                new Scenario("ja-JP", "JPY", 0, DayOfWeek.SUNDAY, 1,
                        "Asia/Tokyo", "+09:00", "+09:00"),
                new Scenario("vi-VN", "VND", 0, DayOfWeek.MONDAY, 1,
                        "Asia/Ho_Chi_Minh", "+07:00", "+07:00")
        );
        scenarios.forEach(LocaleCurrencyWeekZone428::verify);

        LocalDate firstJanuary = LocalDate.of(2021, 1, 1);
        WeekFields us = WeekFields.of(Locale.US);
        WeekFields fr = WeekFields.of(Locale.FRANCE);
        WeekFields iso = WeekFields.ISO;

        int usYear = firstJanuary.get(us.weekBasedYear());
        int usWeek = firstJanuary.get(us.weekOfWeekBasedYear());
        int frYear = firstJanuary.get(fr.weekBasedYear());
        int frWeek = firstJanuary.get(fr.weekOfWeekBasedYear());
        int isoYear = firstJanuary.get(iso.weekBasedYear());
        int isoWeek = firstJanuary.get(iso.weekOfWeekBasedYear());

        check(usYear == 2021 && usWeek == 1, "US year boundary");
        check(frYear == 2020 && frWeek == 53, "FR year boundary");
        check(isoYear == 2020 && isoWeek == 53, "ISO year boundary");
        System.out.println("jan1_2021_US=" + usYear + "-W" + usWeek);
        System.out.println("jan1_2021_FR=" + frYear + "-W" + frWeek);
        System.out.println("jan1_2021_ISO=" + isoYear + "-W" + isoWeek);

        ZoneId newYork = ZoneId.of("America/New_York");
        int gap = newYork.getRules()
                .getValidOffsets(LocalDateTime.of(2024, 3, 10, 2, 30))
                .size();
        int overlap = newYork.getRules()
                .getValidOffsets(LocalDateTime.of(2024, 11, 3, 1, 30))
                .size();
        check(gap == 0 && overlap == 2, "New York DST transition");
        System.out.println("nyGapValidOffsets=" + gap);
        System.out.println("nyOverlapValidOffsets=" + overlap);

        DayOfWeek mondayOverride = WeekFields.of(
                Locale.forLanguageTag("en-US-u-fw-mon"))
                .getFirstDayOfWeek();
        check(mondayOverride == DayOfWeek.MONDAY,
                "Unicode fw extension");
        System.out.println("unicodeFwFirstDay=" + mondayOverride);

        ZoneId paris = ZoneId.of("Europe/Paris");
        DateTimeFormatter base =
                DateTimeFormatter.ofLocalizedDateTime(FormatStyle.FULL)
                        .withZone(paris);
        DateTimeFormatter english = base.withLocale(Locale.US);
        DateTimeFormatter french = base.withLocale(Locale.FRANCE);
        check(paris.equals(english.getZone())
                        && paris.equals(french.getZone()),
                "withLocale changed explicit zone");
        check(!english.format(WINTER).isBlank()
                        && !french.format(WINTER).isBlank(),
                "localized label is blank");
        System.out.println("withLocaleKeepsExplicitZone=true");

        Locale timeZoneExtension =
                Locale.forLanguageTag("en-US-u-tz-usnyc");
        DateTimeFormatter unlocalized =
                DateTimeFormatter.ofLocalizedDateTime(FormatStyle.FULL)
                        .withLocale(timeZoneExtension);
        DateTimeFormatter localized =
                DateTimeFormatter.ofLocalizedDateTime(FormatStyle.FULL)
                        .localizedBy(timeZoneExtension);
        check(unlocalized.getZone() == null, "withLocale zone");
        check(newYork.equals(localized.getZone()),
                "localizedBy Unicode tz extension");
        System.out.println("localizedByTzZone=" + localized.getZone());

        boolean languageOnlyRejected = false;
        try {
            Currency.getInstance(Locale.forLanguageTag("en"));
        } catch (IllegalArgumentException expected) {
            languageOnlyRejected = true;
        }
        check(languageOnlyRejected, "currency needs region");
        System.out.println("languageOnlyCurrencyRejected=true");

        check(WINTER.atZone(paris).toInstant()
                        .equals(WINTER.atZone(newYork).toInstant()),
                "an Instant must be zone independent");
        System.out.println("sameInstantAcrossZones=true");
        System.out.println("allChecksPassed=true");
    }
}
```

### 9.1. Compile

```bash
javac --release 17 -encoding UTF-8 LocaleCurrencyWeekZone428.java
```

`--release 17` targets Java 17 APIs, source, and bytecode. The program uses `record` (standardized in JDK 16), `java.time` APIs, and `NumberFormat`, avoiding Java 19+ APIs to retain Java 17 compatibility.

### 9.2. Run

```bash
java LocaleCurrencyWeekZone428
```

**Exact verified stdout on OpenJDK 24.0.2 (CLDR/TZDB of the tested JDK build):**

```text
locale=en-US currency=USD digits=2 first=SUNDAY min=1 zone=America/New_York winter=-05:00 summer=-04:00 moneyTextPresent=true
locale=fr-FR currency=EUR digits=2 first=MONDAY min=4 zone=Europe/Paris winter=+01:00 summer=+02:00 moneyTextPresent=true
locale=ja-JP currency=JPY digits=0 first=SUNDAY min=1 zone=Asia/Tokyo winter=+09:00 summer=+09:00 moneyTextPresent=true
locale=vi-VN currency=VND digits=0 first=MONDAY min=1 zone=Asia/Ho_Chi_Minh winter=+07:00 summer=+07:00 moneyTextPresent=true
jan1_2021_US=2021-W1
jan1_2021_FR=2020-W53
jan1_2021_ISO=2020-W53
nyGapValidOffsets=0
nyOverlapValidOffsets=2
unicodeFwFirstDay=MONDAY
withLocaleKeepsExplicitZone=true
localizedByTzZone=America/New_York
languageOnlyCurrencyRejected=true
sameInstantAcrossZones=true
allChecksPassed=true
```

**Important:** this is verified stdout for **the tested JDK build**, not a guarantee that CLDR/TZDB tables remain frozen across every future JDK update. Snapshot assertions on first day, currency, or offsets will throw `AssertionError` if environment data changes—evaluate whether that reflects a valid data update or an application regression.

### 9.3. The Program Genuinely Fails When Expectations Break

The `check` helper:

```java
private static void check(boolean condition, String message) {
    if (!condition) {
        throw new AssertionError(message);
    }
}
```

ensures any mismatch terminates the Java process with a **non-zero exit code** rather than just printing `false`. Use this style of assertion as a smoke/CI gate when JUnit is absent. When using JUnit 5 or another framework, convert checks into named test cases with clear failure reports.

### 9.4. Why Not Print Localized Money/Time Strings?

In the program, `money.format(...)` and `dateTime.format(WINTER)` **are genuinely invoked** and checked to be non-blank. We omit locale-sensitive Unicode strings from expected stdout because:

- `fr-FR` may use narrow no-break space instead of regular space;
- currency symbols, patterns, and time-zone names can be updated;
- CLDR providers and Unicode versions differ;
- locale-specific punctuation and translated names can shift;
- literal string comparisons can fail even when localization is completely valid.

In UI tests, use screenshot/accessibility reviews or format tests established against a **pinned provider version**, updating golden snapshots deliberately on JDK upgrades.

## 10. Distinguishing API Contract Tests from Regional Data Tests

### 10.1. API Contracts Are More Stable Than Translated Strings

Assertion design table:

| Requirement to verify | Test to write | Can change on data updates? |
| --- | --- | --- |
| `Locale` has a region | `!locale.getCountry().isEmpty()` | No if input tag is fixed |
| Transaction currency code | Compare stored ISO code | Country-to-currency mappings can change |
| `NumberFormat` uses right `Currency` | `fmt.getCurrency().equals(currency)` | Yes if provider/config changes |
| Regional first day of week | `WeekFields.of(locale).getFirstDayOfWeek()` | Yes per CLDR/config |
| Minimal days | `getMinimalDaysInFirstWeek()` | Yes per locale data |
| An `Instant` is zone-independent | Compare `zdt.toInstant()` | Semantic invariant |
| 2024 offset in a region | Check `ZoneRules` at fixed `Instant` | Yes on TZDB updates |
| Week-based-year at boundary | `weekBasedYear` + `weekOfWeekBasedYear` | Yes if week rules change |
| Localized money/time strings | Avoid literal snapshots across versions | Very likely to change |
| `withLocale` preserves zone override | Check `getZone()` | API contract |
| `localizedBy` applies Unicode `tz` extension | Check `getZone()` with pinned mapping | Contract + locale data |

Do not demand that a single test be both "JDK-independent" and "match every JDK-updated Unicode symbol/offset verbatim": those two goals conflict. Separate **unit tests for fixed logic** from **compatibility tests for localized data**.

### 10.2. Pin Runtime and Track Deliberate Changes

For reproducible CI, record:

- `java --version` and vendor/build;
- CLDR/locale data version if provided;
- TZDB version and rule update date;
- OS/container locale and JVM startup properties;
- default zone if any tests still depend on it;
- business expectations for currency and week policies.

However, **staying permanently on an outdated JDK/TZDB** just to keep tests green is not recommended, since time-zone and currency data need updates. On upgrades, review diffs against business policy.

### 10.3. Inspecting Current TZDB Versions

`java.time.zone.ZoneRulesProvider.getVersions(zoneId)` reports the rule versions exposed by the provider for a region. Useful in diagnostics:

```java
var versions = java.time.zone.ZoneRulesProvider
        .getVersions("Europe/Paris")
        .keySet();
```

**This is an illustrative snippet**, not an assertion that a JDK always exposes a single specific version or TZDB label. Different providers may differ from stock OpenJDK; log the metadata of the **running runtime** and compare actual behavior.

### 10.4. Never Store Formatted Money Strings as Source of Truth

Some systems have stored `"1.234 €"` or `"$1,234.50"` in databases. That makes parsing and migrations painful whenever `Locale`, exchange rates, or units change.

**Store instead:** numeric amount in decimal with explicit scale/contract, ISO currency code, timestamp as `Instant` (or equivalent), and event zone when local context must be preserved. **Format only at the presentation layer** using the chosen `Locale`.

## 11. Business Scenarios and How to Test Them

### Case A — 100 USD for a French-Speaking User

Input:

```text
amount = 100.00
currency = USD
userLocale = fr-FR
eventZone = America/New_York
```

The right behavior is formatting numbers/currency according to French conventions **while keeping currency = USD**. Do not call `Currency.getInstance(fr_FR)` and switch the transaction to EUR—that **changes the monetary unit**, not just formatting.

Tests should verify: `Currency.getInstance("USD")`, formatter with `fr-FR` configured with the right currency, and fraction digits/rounding configured per business rules.

### Case B — Work Schedules Always Start on Monday

A company scheduling app enforces `Monday + minimalDays=4` globally. When a user is in the US, `WeekFields.of(Locale.US)` starts on Sunday, yet business rules still require Monday/4.

Use:

```java
WeekFields businessWeek = WeekFields.ISO;
```

Do not call `WeekFields.of(userLocale)` merely because the UI has a US locale. Conversely, when building a personal calendar matching regional standards, `WeekFields.of(locale)` may be right.

### Case C — "Week 1 of 2021" Report

Having only `year=2021` and `week=1` is insufficient; you must specify:

- ISO week or localized week?
- first day / minimal days?
- in which zone is the event date computed?
- is the report cutoff by local date or UTC date?

In code, obtain the **pair `(weekBasedYear, week)`** from the exact same `WeekFields` to prevent mismatches.

### Case D — An Event Near Midnight

One `Instant` can be **yesterday** in New York and **tomorrow** in Tokyo. If you extract `LocalDate` in UTC first and then format under a different locale, the "transaction date" can be off by a day.

Convert via `Instant.atZone(eventZone).toLocalDate()` first, and only then apply `WeekFields` or business calendars.

### Case E — Scheduling in a DST Gap

A user selects `2024-03-10 02:30` in New York. That wall-clock time does not exist locally. Tests should detect `getValidOffsets(localDateTime).isEmpty()` and apply the required policy (reject, prompt for another time, etc.).

**Never** call `LocalDateTime.atZone(...)` blindly assuming the user realizes it shifted across the gap. Define UX explicitly.

### Case F — Scheduling in a DST Overlap

A user selects `2024-11-03 01:30` in New York; it maps to two distinct `Instant`s. Allow confirming earlier vs. later occurrence or picking `ZoneOffset` per policy; tests must not assume only one instant exists.

### Case G — Tests Pass on Dev Machine, Fail on CI

If code relies on `Locale.getDefault()` and `ZoneId.systemDefault()`, a developer in Vietnam and a UTC CI runner can compute different dates, weeks, or currencies.

**Fix:** pass explicit `Locale`, `ZoneId`, and `Instant`, pinning test fixtures. Never mutate global VM defaults in parallel test runs.

### Case H — JDK Upgrade Changes Currency Whitespace

A newer JDK/CLDR release may change a space to NBSP or narrow NBSP in `fr-FR`. If formatting still follows current standards, a literal-string test failure may be an **overly rigid test**.

Handle it by inspecting Unicode code points, asserting business invariants, checking actual presentation, and updating golden snapshots with review—do not strip all Unicode spaces in production code.

## 12. Common Pitfalls

**Pitfall 1 — "Locale tells you the user's time zone."**  
False in general. Supply `ZoneId` explicitly; a country can span multiple zones and users travel.

**Pitfall 2 — "Locale determines the currency of every transaction."**  
False. It can suggest a regional currency, yet transactions must carry their actual currency code.

**Pitfall 3 — "Language `en` suffices for `Currency.getInstance` to infer USD."**  
False. Without a region, the API cannot determine a country currency.

**Pitfall 4 — "Monetary amounts should be stored as formatted strings."**  
False. Store decimal amount + currency code; format in the UI.

**Pitfall 5 — "`new BigDecimal(0.1)` equals exact `0.1`."**  
False. Use string literals or `BigDecimal.valueOf` appropriately.

**Pitfall 6 — "`setCurrency` updates all fraction digits automatically."**  
False. `NumberFormat.setCurrency` does not update min/max fraction digits per contract.

**Pitfall 7 — "Every country starts the week on Monday."**  
False. `en-US` and `ja-JP` in the snapshot start on Sunday.

**Pitfall 8 — "Same first day means same week numbers."**  
False. Minimal days in the first week matter too: `vi-VN` and ISO both use Monday yet differ in minimal days.

**Pitfall 9 — "2021-01-01 is always in week 1 of 2021."**  
False under FR/ISO, where it is week 53 of week-based-year 2020.

**Pitfall 10 — "`YYYY-MM-dd` is always a calendar date."**  
False. `Y` is week-based-year and diverges from calendar year at year boundaries.

**Pitfall 11 — "`ZoneOffset.ofHours(1)` equals `Europe/Paris` year-round."**  
False. Paris observes DST, reaching `+02:00` in summer.

**Pitfall 12 — "`LocalDateTime` uniquely identifies an `Instant`."**  
False. DST gaps have 0 valid offsets and overlaps have 2.

**Pitfall 13 — "Changing `Locale` with `withLocale` shifts time to that Locale's zone."**  
False. `withLocale` sets only the locale override; use `withZone` for explicit time zones.

**Pitfall 14 — "Locale can never affect time zones."**  
Overstatement. `localizedBy(Locale)` since Java 10 can apply Unicode `tz` extensions; know the exact API.

**Pitfall 15 — "Order of `localizedBy` and `withZone` does not matter."**  
False. A Unicode `tz` extension can override the zone depending on call order.

**Pitfall 16 — "Formatting money always yields the exact same Unicode bytes on every JDK."**  
False. CLDR/locale providers update and can change text, spaces, and symbols.

**Pitfall 17 — "One JDK keeps current currency and DST rules forever."**  
False. Currency and TZDB data evolve with updates over time.

**Pitfall 18 — "Calling `Locale.setDefault` in parallel tests is harmless."**  
False. Default `Locale` is VM-wide mutable state causing test races.

**Pitfall 19 — "`NumberFormat` is immutable so sharing it while calling `setCurrency` is safe."**  
False. Formatters are mutable; manage instances and thread safety explicitly.

**Pitfall 20 — "If a test just prints `false`, CI will fail automatically."**  
False. Assertions must throw or exit with a non-zero status.

**Pitfall 21 — "Computing start-of-week with `LocalDate` never needs a zone."**  
True only if the input **is already a business `LocalDate`**. If starting from an `Instant`, convert to the event zone first.

**Pitfall 22 — "Future-dated DST tests remain valid forever."**  
False. Governments can alter time-zone rules; snapshot tests must account for TZDB version.

**Pitfall 23 — "`Locale.of` must be used because this is a Java 10 lesson."**  
False. `Locale.of` appeared after Java 17; `Locale.forLanguageTag` fits Java 17+ and modern code.

**Pitfall 24 — "Currencies with 0 fraction digits can be rounded arbitrarily."**  
False. Monetary rounding depends on payment contracts; JDK default fraction digits are only unit metadata.

## 13. Extended Exercises with Guided Solutions

**Exercise 1 — Switch Locale for the Same Instant:** keep `ZoneId.of("Europe/Paris")` and test `en-US`, `fr-FR`, `vi-VN`.  
**Guided solution:** `getZone()` must remain Paris while localized text differs.

**Exercise 2 — Compare January and July:** measure offsets for New York, Paris, Tokyo, and Vietnam at both fixed instants.  
**Solution:** US `-05/-04`, France `+01/+02`, Japan `+09/+09`, Vietnam `+07/+07` on the test JDK.

**Exercise 3 — USD Transaction with a `vi-VN` User:** format under `vi-VN` without changing currency.  
**Solution:** configure `Currency.getInstance("USD")` and fraction digits/rounding per policy.

**Exercise 4 — Start of Week for 2021-01-01:** test US, France, and ISO.  
**Solution:** inspect week-based-year too: US `2021-W1`, France/ISO `2020-W53`.

**Exercise 5 — Locale Unicode `fw`:** compare `en-US` and `en-US-u-fw-mon`.  
**Solution:** first day of week differs in the test JDK: `SUNDAY` vs. `MONDAY`.

**Exercise 6 — Locale Unicode `tz`:** compare `withLocale` and `localizedBy`.  
**Solution:** with `en-US-u-tz-usnyc`, the test JDK's `localizedBy` sets the zone to New York, whereas `withLocale` leaves the zone unset when the base formatter had none.

**Exercise 7 — DST Gap:** `2024-03-10T02:30` New York.  
**Solution:** `getValidOffsets` returns 0; do not accept this wall-clock time as a single `Instant`.

**Exercise 8 — DST Overlap:** `2024-11-03T01:30` New York.  
**Solution:** `getValidOffsets` returns 2; select an offset according to policy.

**Exercise 9 — CI with Different Default Locale:** run the program with different JVM properties/defaults.  
**Solution:** the example passes explicit `Locale`/`ZoneId`, so assertions do not depend on defaults; tests calling unparameterized defaults may differ.

**Exercise 10 — Catching Brittle String Assertions:** inspect Unicode spaces in formatted French EUR.  
**Solution:** inspect code points / locale data and avoid unpinned literal snapshots.

**Exercise 11 — Add Locale `de-DE`:** fetch Currency, WeekFields, and zone `Europe/Berlin`; add JDK-verified expectations.  
**Solution:** Currency is typically EUR, first day Monday, and zone must be passed explicitly rather than inferred solely from country `DE`.

**Exercise 12 — Convert an Instant's Date to Start of Week:** compute `instant.atZone(zone).toLocalDate()` then `previousOrSame(weekFields.getFirstDayOfWeek())`.  
**Solution:** changing the zone can shift the `LocalDate` and start of week across midnight boundaries.

**Exercise 13 — Persisting Transactions:** design `record Money(BigDecimal amount, Currency currency)` plus separate event `Instant`/`ZoneId`.  
**Solution:** never store formatted text instead of numeric amounts; `Locale` belongs to presentation/context.

**Exercise 14 — Switching from Display Locale to Business Week Policy:** use `WeekFields.ISO` instead of locale-derived rules.  
**Solution:** weeks must follow the required business policy rather than always following regional defaults.

**Exercise 15 — Tracking Data Changes:** when upgrading Java runtimes, compare outputs of the four test cases and note legitimate CLDR/TZDB updates before updating baselines.  
**Solution:** never downgrade the JDK solely to keep stale snapshot tests green.

## 14. Production i18n/l10n Testing Checklist

- [ ] Incoming `Locale`s are valid BCP 47 tags with understood language, region, and extensions.
- [ ] No deprecated `Locale` constructors used in new code.
- [ ] Currency codes come from the **transaction/business domain**, not defaulted from UI language.
- [ ] `Currency.getInstance(locale)` is used only when a region is present, with null/invalid cases handled.
- [ ] `BigDecimal` with explicit scale/rounding policy is used for monetary math.
- [ ] `NumberFormat.getCurrencyInstance(locale)` is used for display, respecting formatter mutability.
- [ ] When calling `setCurrency`, fraction-digit settings and UI rounding are verified.
- [ ] Localized text tests do not rely on byte-for-byte matches outside pinned golden snapshots.
- [ ] `WeekFields.of(locale)` is used for regional weeks; `WeekFields.ISO` when business policy requires ISO.
- [ ] `minimalDaysInFirstWeek` and year/week boundaries are checked, not only the first day.
- [ ] `YYYY` is not used to format calendar years where `uuuu` is needed.
- [ ] Timestamps are stored as `Instant` (or equivalent contract), never zone-less `LocalDateTime` as a unique instant.
- [ ] Explicit IANA region `ZoneId` is used rather than guessing a unique zone from `Locale`/country.
- [ ] DST gaps and overlaps are handled when accepting local date-times from users.
- [ ] Differences among `withLocale`/`withZone` and `localizedBy` with Unicode extensions are understood.
- [ ] Fixed `Instant`s / test `Clock`s are used in deterministic assertions instead of `now()`.
- [ ] JDK/CLDR/TZDB versions are recorded for snapshot compatibility tests.
- [ ] CI fails via assertions/non-zero exit codes rather than merely printing `false`.
- [ ] Data changes are reviewed upon JDK upgrades while staying on maintained runtimes.
- [ ] Actual UI is checked with labels, screen readers, Unicode spaces, and time-zone names.

## 15. Key Takeaways

1. **`Locale` = localization conventions**; **`Currency` = monetary unit**; **`WeekFields` = week policy**; **`ZoneId` = time-zone rules**; **`Instant` = absolute point in time**.
2. `Currency.getInstance(Locale)` primarily derives currency from the region, **not the actual currency of every transaction**.
3. Money formatting via `NumberFormat` shifts with CLDR and Unicode updates; test **semantics** rather than unpinned exact strings.
4. Use `BigDecimal` for monetary values; `setCurrency` does not automatically update min/max fraction digits.
5. `WeekFields.of(Locale)` provides both **first day and minimal days**, both of which affect `week-based-year`.
6. US: `SUNDAY/1`, France: `MONDAY/4`, Japan: `SUNDAY/1`, Vietnam: `MONDAY/1` are **snapshots verified on OpenJDK 24**.
7. `WeekFields.ISO` is `MONDAY/4`; specify it explicitly when business contracts require ISO.
8. **Time zones cannot be inferred reliably from `Locale`**; pass an explicit IANA `ZoneId` when converting `Instant` to local date/time.
9. `DateTimeFormatter.withLocale` does not change zones; **`localizedBy` since Java 10 can apply Unicode `tz` extensions**.
10. Test DST **gap = 0 offsets** and **overlap = 2 offsets** to prevent ambiguous timestamps.
11. JDK/CLDR/TZDB update over time; **pin runtimes for snapshots and review diffs on upgrades**.
12. Good tests **genuinely fail** when expectations break, throwing assertions and exiting non-zero.

## Official Current References

- **Oracle Java SE 26 — Locale API**: BCP 47 tags, Unicode extensions, default DISPLAY/FORMAT, constructors deprecated since Java 19: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html
- **Oracle Java SE 25 — Currency API**: `getInstance(Locale)`, `getCurrencyCode()`, `getDefaultFractionDigits()`, region-to-currency mapping: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Currency.html
- **Oracle Java SE 26 — NumberFormat API**: `getCurrencyInstance(Locale)`, `setCurrency` not updating fraction digits, formatter behavior: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html
- **Oracle Java SE 26 — WeekFields API**: `of(Locale)`, `ISO`, `weekBasedYear`, `getFirstDayOfWeek`, and `getMinimalDaysInFirstWeek`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/WeekFields.html
- **Oracle Java SE 26 — DateTimeFormatter API**: `ofLocalizedDateTime`, `withLocale`, `withZone`, and `localizedBy(Locale)` (Since Java 10): https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html
- **Oracle Java SE 26 — ZoneId API**: IANA region IDs, `ZoneRules`, default time zone, and historical/future updates: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html
- **Oracle Java SE 26 — ZoneRules API**: `getValidOffsets`, DST gaps/overlaps: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html
- **Oracle Java SE 26 — Instant API**: UTC timeline independent of presentation zone: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html
- **Oracle Java SE 26 — BigDecimal API**: decimal arithmetic, scale/rounding: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html
- **Oracle Java SE 26 — TemporalAdjusters API**: `previousOrSame` when computing start of week: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalAdjusters.html
