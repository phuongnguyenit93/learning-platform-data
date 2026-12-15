# Java 10 – Locale in applications: Effects on Chronology, DecimalStyle, and ZoneId

> **Scope:** Java 10 → **Locale in applications** → **Effects on Chronology, DecimalStyle, and ZoneId**. The focus is `DateTimeFormatter.localizedBy(Locale)`, introduced in Java 10, and how the Unicode locale extensions `ca` (calendar), `nu` (numbering system), `rg` (region override), and `tz` (time zone) affect date-time formatters. Content covers only knowledge that remains applicable on Java 17+ and modern JDKs. The program at the end of the lesson was compiled with `javac --release 17` and executed for verification.

## 1. Objectives and core takeaways

After this lesson, you can:

1. Distinguish the four aspects **Locale, Chronology, DecimalStyle, and ZoneId** in date-time processing.
2. Understand how `DateTimeFormatter.withLocale(locale)` differs from `DateTimeFormatter.localizedBy(locale)` introduced in Java 10.
3. Use the Unicode locale extension `ca` to select calendars such as Japanese or Thai Buddhist, and know when to keep storing data in ISO.
4. Use `nu` to select numbering systems (Latin, Thai, Arabic-Indic) via `DecimalStyle`, without confusing it with currency/decimal formatting in `NumberFormat`.
5. Use `tz` as a time-zone hint for formatters; distinguish short Unicode codes such as `usnyc` from IANA IDs such as `America/New_York`.
6. Understand how `rg` influences regional rules and how `ca`/`nu` take precedence within their own scopes.
7. Know why the call order of `localizedBy` relative to `withChronology`/`withDecimalStyle`/`withZone` can change the result.
8. Explain why formatting an `Instant` under a different `ZoneId` does not mutate the `Instant` itself, and why `Locale` does not automatically set the system time zone.
9. Use `Chronology.ofLocale`, `DecimalStyle.of`, `DateTimeFormatter.getChronology()`, `getDecimalStyle()`, and `getZone()` to inspect effective settings.
10. Handle untrusted locale inputs, unsupported calendar errors, and CLDR/tzdb data dependencies.
11. Design multi-user/multi-tenant APIs using immutable formatters, explicit locales, explicit time zones, and contract-based tests.
12. Run a Java 17+ example with deterministic output for key behaviors.

**Main message:** `Locale` is a set of language/region choices and extension preferences, whereas **Chronology, DecimalStyle, and ZoneId are independent operational components**. Simply storing `Locale` in a formatter via `withLocale` **does not** mean `ca`/`nu`/`tz` overrides are applied. To make those choices part of the formatter's state, use **`localizedBy(locale)`** or call `withChronology`, `withDecimalStyle`, and `withZone` explicitly.

## 2. Four distinct components—do not equate them

| Component | Role | Example / API |
| --- | --- | --- |
| `Locale` | Language, region, and Unicode locale keywords for localizing presentation | `Locale.forLanguageTag("en-US-u-ca-japanese")` |
| `Chronology` | Calendar system used to interpret/display year, month, day, and era | `IsoChronology`, `JapaneseChronology`, `ThaiBuddhistChronology` |
| `DecimalStyle` | Digit set 0–9, positive/negative signs, and decimal separator for **date/time formatting** | `DecimalStyle.of(locale).getZeroDigit()` |
| `ZoneId` | Time-zone rules for converting an `Instant` to local date-time | `ZoneId.of("America/New_York")` |

A date-time formatter exposes these related states:

~~~java
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm VV", Locale.US);

Locale locale = formatter.getLocale();
Chronology chronology = formatter.getChronology(); // May be null
DecimalStyle decimalStyle = formatter.getDecimalStyle();
ZoneId zone = formatter.getZone();                  // May be null
~~~

This is an **illustrative snippet inside a method with the corresponding imports**, not a standalone program. For an ordinary `ofPattern` formatter, `getChronology()` and `getZone()` may return `null` because there is no **override**. That **does not mean** a `LocalDate` passed in lacks a chronology; `LocalDate` itself uses the ISO calendar system.

**Important distinctions:**

- Changing **display language**: month/weekday names, localized patterns, and era names can change.
- Changing **chronology**: era/year representation and date interpretation can change.
- Changing **decimal style**: the shape of digits in date/time output can change.
- Changing **zone**: the same instant can display as a different clock time and sometimes a different **date**.

These four changes are related yet **not synonymous**. A user may want an English UI, Thai digits, the Japanese calendar, and New York time. A `Locale` with multiple extensions can express part of these preferences; the application must still define explicit data contracts.

## 3. Syntax of relevant Unicode locale extensions

BCP 47 supports `-u-` to append Unicode locale key/type pairs. Example:

~~~text
en-US-u-ca-japanese-nu-thai-tz-usnyc
│  │  │ │        │  │    │  └── usnyc: Unicode time-zone type
│  │  │ │        │  │    └───── tz: time-zone preference
│  │  │ │        │  └────────── thai: numbering system
│  │  │ │        └───────────── nu: numbering-system key
│  │  │ └────────────────────── japanese: calendar type
│  │  └──────────────────────── ca: calendar key
│  └─────────────────────────── u: Unicode locale extension
└────────────────────────────── en-US: base language and region
~~~

Each key has a distinct meaning:

| Key | Example | Primary effect |
| --- | --- | --- |
| `ca` | `ca-japanese` | Selects chronology when supported by the API |
| `nu` | `nu-thai`, `nu-arab`, `nu-latn` | Numbering system / numeric symbols |
| `rg` | `rg-gbzzzz` | Region override used in certain locale rules |
| `tz` | `tz-usnyc` | Maps to a time zone for supporting formatters |
| `fw` | `fw-mon` | First day of the week; belongs to `WeekFields`, does not directly alter the three overrides above |

In Java:

~~~java
var locale = Locale.forLanguageTag(
        "en-US-u-ca-japanese-nu-thai-tz-usnyc");

System.out.println(locale.getUnicodeLocaleType("ca")); // japanese
System.out.println(locale.getUnicodeLocaleType("nu")); // thai
System.out.println(locale.getUnicodeLocaleType("tz")); // usnyc
~~~

The code `tz-usnyc` is **not** the same syntax as `ZoneId.of("America/New_York")`. Java maps the Unicode time-zone type to a recognized `ZoneId` when requested by relevant APIs. Never concatenate or transform strings by guessing IANA time-zone names.

### 3.1. What did Java 10 actually add?

Unicode keys `ca` and `nu` already had support prior to Java 10 in relevant parts of Java. Java 10 expanded support for keys such as `cu`, `fw`, `rg`, and `tz`, and added **`DateTimeFormatter.localizedBy(Locale)`** to pull localized calendar/region/decimal style/time-zone values into a formatter.

Thus, the focus of this lesson is not "Java 10 invented Chronology or ZoneId," but that **Java 10 made applying such Locale selections onto a formatter explicit**. These `java.time` APIs continue to be used and maintained in modern JDKs.

## 4. `withLocale(locale)` differs from `localizedBy(locale)`

This is the easiest distinction to overlook.

~~~java
var locale = Locale.forLanguageTag(
        "en-US-u-ca-japanese-nu-thai-tz-usnyc");

var base = DateTimeFormatter.ofPattern(
        "uuuu-MM-dd HH:mm VV", Locale.US);

var textOnly = base.withLocale(locale);
var fullyLocalized = base.localizedBy(locale);
~~~

### 4.1. What does `withLocale` do?

`withLocale(locale)` returns a **new formatter** with the locale used to look up localizable items such as month names, weekday names, era text, or localized patterns. Per Javadoc, the Locale is stored as passed, **without extra processing to automatically set chronology/timezone/decimal style overrides from Unicode extensions**. Extensions may still be used **later during text processing** depending on the API.

With `base` above on the tested JDK:

~~~text
withLocale-chronology=none
withLocale-zero=U+0030
withLocale-zone=none
~~~

Here `none` means `getChronology()` or `getZone()` returns `null`, not that the formatter cannot format any date. `U+0030` is the ASCII `'0'` character.

### 4.2. What does `localizedBy` do?

`localizedBy(locale)` was added in **Java 10**; the Javadoc states it returns a new formatter with localized values for locale, calendar, region, decimal style, and/or time zone, which can **override values already present on the formatter**.

With a Locale combining `ca-japanese`, `nu-thai`, and `tz-usnyc`:

~~~text
localized-chronology=Japanese
localized-zero=U+0E50
localized-zone=America/New_York
~~~

- `ca-japanese` → chronology is `JapaneseChronology`.
- `nu-thai` → `DecimalStyle` zero digit is Thai digit zero `U+0E50`.
- `tz-usnyc` → time zone from Unicode type is mapped to `America/New_York`.

**Both methods return a new formatter and do not mutate the original formatter** because `DateTimeFormatter` is immutable and thread-safe by API contract.

### 4.3. Method selection comparison table

| Requirement | `withLocale` | `localizedBy` |
| --- | --- | --- |
| Only select month/weekday names and localized patterns | Appropriate | Appropriate, though it may also apply other overrides |
| Want `ca` to control chronology | Does not set override automatically | **Applies it** |
| Want `nu` to control DecimalStyle | Does not set override automatically | **Applies it** |
| Want `tz` to control ZoneId | Does not set override automatically | **Applies it** |
| Want to preserve an existing explicit `withZone(UTC)` | Avoids auto-overwriting zone | Check call order because it can replace it |
| Need chronology/zone controlled by business rules | Pair with explicit `withXxx` methods | Can call `localizedBy` then finalize with `withXxx` |
| Formatter immutability and thread safety | Yes | Yes |

There is no rule to "always use `localizedBy` regardless of context." If the application needs to keep a user's zone from a separate profile field or keep ISO chronology in technical data, override order and type must be chosen deliberately.

## 5. How does `ca` affect `Chronology`?

`java.time.chrono.Chronology` represents a **calendar system**; standard implementations supported in Java include ISO, Japanese, Thai Buddhist, Minguo, and Hijrah (depending on specific type).

Retrieving chronology directly from a Locale:

~~~java
import java.time.chrono.Chronology;
import java.util.Locale;

var iso = Chronology.ofLocale(Locale.forLanguageTag("en-US"));
var japanese = Chronology.ofLocale(
        Locale.forLanguageTag("en-US-u-ca-japanese"));
var buddhist = Chronology.ofLocale(
        Locale.forLanguageTag("th-TH-u-ca-buddhist"));
~~~

On the tested JDK:

~~~text
ofLocale-th-TH=ISO
ofLocale-japanese=Japanese
ofLocale-buddhist=ThaiBuddhist
~~~

Points to emphasize:

- `Chronology.ofLocale` normally returns `IsoChronology` when no `ca` Unicode keyword is present.
- `th-TH` **does not automatically request** Thai Buddhist Chronology; to request it, use `th-TH-u-ca-buddhist`.
- `ca-japanese` selects Japanese Chronology without **altering `Instant`** or stored ISO epoch days.
- Selecting another chronology can affect how era/year values render when formatting or how date fields are interpreted when parsing.
- If the specified calendar type is not supported by the Java runtime, `Chronology.ofLocale` may throw `DateTimeException`; do not assume every CLDR calendar value has a `java.time.chrono` implementation in the JDK.

### 5.1. Japanese example: one date, a different era representation

~~~java
var date = java.time.LocalDate.of(2024, 1, 2);
var jpLocale = Locale.forLanguageTag("en-US-u-ca-japanese");

var fmt = java.time.format.DateTimeFormatter
        .ofPattern("G y", Locale.US)
        .localizedBy(jpLocale);

System.out.println(fmt.format(date)); // Reiwa 6 on the tested JDK
~~~

`G` is the era and `y` is **year-of-era**. Do not use `uuuu` and assume it always prints "the sixth year of Reiwa"; `uuuu` has proleptic-year semantics, different from `y`. This distinction matters when an application handles Japanese, Thai Buddhist, or similar calendars.

**Domain correctness:** Just because a user selects a Japanese display calendar **does not mean** all timestamps in the database must change storage format. Java recommends ISO date-times for general business layers, converting/formatting to the desired chronology at the display or contract-governed interop boundary.

### 5.2. Chronology and parsing

When a formatter has a chronology override:

- During formatting, the date can be converted to the override chronology.
- During parsing, date fields can be interpreted under the override chronology unless the text directly specifies a chronology and resolution rules apply.
- Era/year tokens in patterns must be handled properly, especially for multi-era calendars.
- Do not assume every date string in a chronology parses safely into ISO `LocalDate` without checking semantics and bounds.

If you truly need to work with date objects in a non-ISO calendar, see `ChronoLocalDate` and specific date classes; if you only display ISO dates according to user preferences, keeping `LocalDate` and formatting with a chronology override is usually better.

### 5.3. Invalid or unsupported calendar types

~~~java
try {
    Chronology.ofLocale(
            Locale.forLanguageTag("en-US-u-ca-xyz"));
} catch (java.time.DateTimeException expected) {
    System.out.println("unknown-calendar=rejected");
}
~~~

Constructing a `Locale` with `forLanguageTag` **does not prove** every Unicode keyword type in it corresponds to an entity in Java. When accepting inputs from APIs or user profiles, validate calendar choices against an allowlist and handle `DateTimeException` at the boundary.

## 6. How does `nu` affect `DecimalStyle`?

`java.time.format.DecimalStyle` is the **numeric symbol set for date/time formatting and parsing**, not all number rules across an application.

Typical properties:

- `getZeroDigit()`: character representing digit 0; digits 1–9 are derived from the digit block in use.
- `getPositiveSign()` and `getNegativeSign()`: positive/negative signs.
- `getDecimalSeparator()`: decimal separator symbol for relevant date-time components.
- `withZeroDigit(...)`, `withPositiveSign(...)`, `withNegativeSign(...)`, `withDecimalSeparator(...)` create updated styles; `DecimalStyle` is immutable and thread-safe.

### 6.1. Examples `nu-thai`, `nu-latn`, `nu-arab`

~~~java
var thai = java.time.format.DecimalStyle.of(
        Locale.forLanguageTag("en-US-u-nu-thai"));
var latin = java.time.format.DecimalStyle.of(
        Locale.forLanguageTag("en-US-u-nu-latn"));
var arabic = java.time.format.DecimalStyle.of(
        Locale.forLanguageTag("en-US-u-nu-arab"));
~~~

On the tested JDK:

| Locale numbering key | Zero character | Code point |
| --- | --- | --- |
| `nu-thai` | Thai digit zero `๐` | `U+0E50` |
| `nu-latn` | ASCII zero `0` | `U+0030` |
| `nu-arab` | Arabic-Indic digit zero `٠` | `U+0660` |

Locale data can evolve across JDK/provider updates. With explicit, common, supported codes like the ones above, behavior is far more reliable than inferring default digits from a language name alone.

### 6.2. Difference inside `DateTimeFormatter`

~~~java
var locale = Locale.forLanguageTag("en-US-u-nu-thai");
var date = java.time.LocalDate.of(2024, 1, 2);
var base = java.time.format.DateTimeFormatter.ofPattern(
        "uuuu-MM-dd", Locale.US);

var textOnly = base.withLocale(locale);
var localized = base.localizedBy(locale);

System.out.println(textOnly.format(date)); // 2024-01-02
// localized.format(date) uses Thai digits for numeric fields
~~~

Here `withLocale` does not automatically alter `DecimalStyle`, so numeric fields in that formatter still use the old style's digits. `localizedBy` brings the numbering system from `nu` into the formatter. In the full demo, the program compares a String containing Unicode escapes to print `localized-thai-digits=true` without depending on how a console displays Thai glyphs.

### 6.3. `DecimalStyle` does not replace `NumberFormat`

When formatting **currencies, thousands grouping, percentages, or localized decimals**, use `java.text.NumberFormat` or a dedicated numeric library rather than using `DateTimeFormatter`'s `DecimalStyle` as a financial formatter.

`DecimalStyle.getDecimalSeparator()` is merely the symbol used by date-time formatters for relevant fields; it **does not** define grouping, currency rounding modes, or `NaN` representation. These are two separate API scopes.

### 6.4. Parsing must match digit style

A formatter configured to format with Thai digits may need the same `DecimalStyle` to parse input containing Thai digits. Do not format with one style and parse with another without explicit design. For machine-to-machine data, normally keep canonical ISO/ASCII and reserve local digits for UIs.

## 7. `tz` affects the formatter's `ZoneId`

`tz` is the Unicode time-zone extension. For example, `en-US-u-tz-usnyc` uses type `usnyc`, which the tested JDK maps to `America/New_York` when handled by `DateTimeFormatter.localizedBy`.

~~~java
var nyLocale = Locale.forLanguageTag("en-US-u-tz-usnyc");
var fmt = java.time.format.DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm VV", Locale.US)
        .localizedBy(nyLocale);

System.out.println(fmt.getZone()); // America/New_York
~~~

**Distinctions:**

- `tz-usnyc`: Unicode locale type in a BCP 47 tag.
- `America/New_York`: standard IANA/tzdb `ZoneId` used by Java.
- `ZoneId.of("UTC")`: explicit `ZoneId`.
- `ZoneId.systemDefault()`: JVM/OS default zone or runtime configuration; constructing a Locale with `tz` **does not alter** this global value.

`Locale` has no simple public API like `locale.getZoneId()` guaranteed to map all `tz` codes. When you need a `ZoneId` for job scheduling, transaction cutoffs, or converting `Instant`s, prefer storing an **explicit `ZoneId`** in user profiles and using `ZoneId.of(id)`. `tz` is useful when an application's presentation/interchange standard is based on Unicode locale extensions.

### 7.1. Same `Instant`, different displayed date/time

~~~java
var instant = java.time.Instant.parse("2024-01-01T00:00:00Z");

var fmt = java.time.format.DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm VV", Locale.US);

System.out.println(fmt.localizedBy(
        Locale.forLanguageTag("en-US-u-tz-usnyc"))
        .format(instant));
// 2023-12-31 19:00 America/New_York

System.out.println(fmt.withZone(java.time.ZoneId.of("UTC"))
        .format(instant));
// 2024-01-01 00:00 UTC
~~~

Both outputs represent **the exact same instant**. New York is five hours behind UTC at the example timestamp (Jan 1, 2024), so the local date in New York is still Dec 31, 2023. Shifting time zones for display does not modify the original `Instant`.

If the input is a `LocalDateTime` **without time zone or offset**, applying `withZone` does not mean "the original instant is known unambiguously" unless local-time and DST resolution rules are supplied. When converting local date-times to instants, your business logic needs a zone and a DST gap/overlap strategy.

### 7.2. Formatting an `Instant` with a calendar/time pattern without a zone can fail

~~~java
var fmt = DateTimeFormatter.ofPattern(
        "uuuu-MM-dd HH:mm VV", Locale.US);

// fmt.format(Instant.now());
// May throw UnsupportedTemporalTypeException because Instant does not directly
// contain the calendar/zone fields required by the pattern.
~~~

Correct approach:

~~~java
var display = fmt.withZone(ZoneId.of("UTC"));
String text = display.format(java.time.Instant.parse(
        "2024-01-01T00:00:00Z"));
~~~

`localizedBy` with a suitable `tz` can also attach a zone to the formatter. However, **never rely on an arbitrary zone from untrusted input** when the application must guarantee the time zone of reports, invoices, events, or scheduled tasks.

### 7.3. `tz` codes and DST

Never equate a time zone with a fixed offset. `America/New_York` has varying offset rules over time due to daylight saving time and tzdb updates. Use `ZoneId`/`ZoneRules`; never hardcode "New York is always UTC-5."

When scheduling in local time, an hour may occur twice or not exist at all across DST transitions. `Locale` and `tz` only select a zone; gap/overlap policies must be defined separately.

## 8. `rg`: region override and precedence with `ca`/`nu`

Unicode keyword `rg` provides a regional hint for certain localization rules without modifying the Locale's base language or region. Example:

~~~java
var locale = Locale.forLanguageTag(
        "en-US-u-rg-gbzzzz");
~~~

In `DateTimeFormatter.localizedBy`:

- `rg` can influence region-based locale values, including default calendar or numbering rules.
- If both `ca` and `rg` are present, **`ca` takes precedence for chronology** over the value implicitly derived from `rg`.
- If both `nu` and `rg` are present, **`nu` takes precedence for numbering system/`DecimalStyle`** over the value implicitly derived from `rg`.
- `rg` does not mean it overrides a selected `tz` time zone; they are separate preferences.
- Because CLDR/provider locale data can change, avoid writing tests requiring every region to always have a single hardcoded default style unless your business environment pins it.

**Example of semantics:** An English US UI with `rg-gbzzzz` may request certain GB regional rules, while the user simultaneously specifies `ca-japanese` and `nu-thai`; those two explicit overrides take precedence within their respective scopes.

There is no reason to write hardcoded tables like `if (locale.getCountry().equals("TH")) ...` that ignore `ca`/`nu`/`rg`. For date-time formatting, rely on the JDK's specialized factories and formatters per their public contracts.

## 9. Chaining order: `localizedBy` can overwrite `withXxx`

The Java 17 Javadoc explicitly states: **unlike `withLocale`**, the result of `localizedBy` can depend on the call order with `withXxx` methods.

### 9.1. Time zone: the later call determines the final override

~~~java
var base = DateTimeFormatter.ofPattern(
        "uuuu-MM-dd HH:mm VV", Locale.US);
var nyLocale = Locale.forLanguageTag("en-US-u-tz-usnyc");

var a = base.withZone(ZoneId.of("UTC"))
            .localizedBy(nyLocale);
var b = base.localizedBy(nyLocale)
            .withZone(ZoneId.of("UTC"));

System.out.println(a.getZone()); // America/New_York
System.out.println(b.getZone()); // UTC
~~~

In `a`, `localizedBy` processes `tz` afterward and replaces the prior zone. In `b`, `withZone(UTC)` runs last, so **UTC wins**. If your application has a rule "invoices always display in UTC," place explicit `withZone(UTC)` **after** locale customization.

### 9.2. Chronology: `ca` and `withChronology`

~~~java
var japanese = Locale.forLanguageTag("en-US-u-ca-japanese");
var base = DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.US);

var a = base.withChronology(IsoChronology.INSTANCE)
            .localizedBy(japanese);
var b = base.localizedBy(japanese)
            .withChronology(IsoChronology.INSTANCE);

System.out.println(a.getChronology().getId()); // Japanese
System.out.println(b.getChronology().getId()); // ISO
~~~

If business logic requires calculating/storing dates in ISO, you can let the locale control month/weekday names while explicitly locking `IsoChronology.INSTANCE` via `withChronology` at the end, or use `withLocale` when you do not want chronology auto-derived.

### 9.3. DecimalStyle: `nu` and `withDecimalStyle`

~~~java
var thai = Locale.forLanguageTag("en-US-u-nu-thai");
var base = DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.US);

var a = base.withDecimalStyle(DecimalStyle.STANDARD)
            .localizedBy(thai);
var b = base.localizedBy(thai)
            .withDecimalStyle(DecimalStyle.STANDARD);
~~~

- `a.getDecimalStyle().getZeroDigit()` → `U+0E50` (Thai digit zero) on the tested JDK.
- `b.getDecimalStyle().getZeroDigit()` → `U+0030` (ASCII zero).

**Easy operational rule to remember:** If you want the **locale** to take precedence, call `localizedBy(locale)` at the end of the customization chain; if you want **application policy** to take precedence, call `localizedBy(locale)` first and then lock in your desired `withChronology`/`withDecimalStyle`/`withZone` calls at the end. However, be sure to check all relevant overrides, not just one.

## 10. `LocalDate`, `LocalDateTime`, `Instant`, and calendar systems

Clarifying these types prevents "changing locale" from breaking business logic.

| Type | Nature | Things to keep in mind |
| --- | --- | --- |
| `LocalDate` | ISO date without time zone | Formatting with another chronology can change displayed era/year; the object itself is not altered |
| `LocalDateTime` | Local date and time without offset/zone | Does not determine an `Instant` until a `ZoneId` and zone rules are applied |
| `Instant` | A point on the UTC timeline | Converted to a zone for display without modifying the point in time |
| `ZonedDateTime` | Date-time + `ZoneId` and offset per zone rules | `withZoneSameInstant` preserves the instant; `withZoneSameLocal` has different semantics |
| `ChronoLocalDate` | Date belonging to a specific chronology | Use carefully for domain logic and calendar conversions |

A user may prefer the Japanese calendar while the system still stores `Instant` and ISO `LocalDate` in internal APIs. That reduces risk when adding days, comparing dates, and exchanging data across services. Converting to a local chronology on display belongs in the **representation** layer; when the domain itself operates natively in a non-ISO calendar, design dedicated data types and operations.

### 10.1. When storing event date-times

- For past events that occurred at an exact instant, store `Instant` or a timestamp with an explicit offset/zone per schema.
- For "schedule 09:00 local time on Mondays," you need a `ZoneId` and local scheduling rules; a single fixed `Instant` cannot represent future recurrences.
- For date-only fields like birth dates or due dates, typically use `LocalDate` and document the input/output chronology.
- Avoid storing strings formatted with Thai digits or Japanese eras as the sole machine-readable format without accompanying chronology/zone metadata and matching parsers.

### 10.2. `Locale` is not a time zone

~~~java
Locale l = Locale.forLanguageTag("en-US-u-tz-usnyc");
ZoneId z = ZoneId.of("America/New_York");
~~~

`l` is a locale preference carrying a Unicode extension; `z` is a concrete zone ID. Creating `l` does not call `TimeZone.setDefault` and does not turn `ZoneId.systemDefault()` into New York.

If the system already has a dedicated `userTimeZone` field (typically an IANA ID), prefer it for business calculations; use `tz` when protocols/formatters explicitly specify taking the zone from the locale.

## 11. Creating and validating Locales properly

### 11.1. Using `forLanguageTag` with BCP 47

~~~java
Locale displayLocale = Locale.forLanguageTag(
        "en-US-u-ca-japanese-nu-thai-tz-usnyc");

String calendar = displayLocale.getUnicodeLocaleType("ca");
String numbers = displayLocale.getUnicodeLocaleType("nu");
String zoneType = displayLocale.getUnicodeLocaleType("tz");
~~~

A `Locale` can carry Unicode keywords that specific services **do not support**. Just because the parser accepts a tag does not prove that calendar, numbering, or time-zone type is available in every runtime.

### 11.2. Using `Locale.Builder` when updating individual keywords

~~~java
Locale configured = new Locale.Builder()
        .setLocale(Locale.US)
        .setUnicodeLocaleKeyword("ca", "japanese")
        .setUnicodeLocaleKeyword("nu", "thai")
        .setUnicodeLocaleKeyword("tz", "usnyc")
        .build();
~~~

`Locale.Builder` checks BCP 47 syntax appropriately, yet does not verify that every type is **semantically supported**. You can remove a keyword with `setUnicodeLocaleKeyword("ca", null)`.

When receiving user input such as `"ca=xyz"`, you should:

1. Limit the length of the tag or individual type.
2. Parse/validate syntax using appropriate APIs.
3. Check against an allowlist of calendars/numbering systems/zones supported by the product.
4. Resolve to `Chronology`/`DecimalStyle`/`ZoneId` and catch conversion errors at the boundary.
5. If a required key is unsupported, reject cleanly instead of silently falling back to a different calendar that corrupts business meaning.

### 11.3. Arbitrary strings cannot be turned directly into an IANA `ZoneId`

A valid Unicode value `tz-usnyc` can be mapped by Java to `America/New_York`, whereas the IANA name `America/New_York` is **not** a valid Unicode locale type to paste verbatim into `tz`. Do not replace slashes with dashes or split text to "convert types" without an official mapping table.

If the system already accepts IANA zone IDs, use `ZoneId.of(userZoneId)` with explicit validation instead of detouring through `Locale`. In typical web applications, storing `Locale` and `ZoneId` separately in user preferences provides a cleaner contract.

## 12. Multi-user/multi-tenant API design: do not mutate global defaults

`DateTimeFormatter` is immutable and thread-safe, so shared/fixed formatters can be stored safely. For per-user preferences:

~~~java
static DateTimeFormatter userDateTimeFormatter(
        Locale locale, ZoneId zone) {
    return DateTimeFormatter
            .ofPattern("uuuu-MM-dd HH:mm", Locale.ROOT)
            .localizedBy(locale)
            .withZone(zone);
}
~~~

This is an **illustrative method**, assuming `locale` and `zone` are validated and non-`null`. Notice the order: `localizedBy(locale)` applies chosen calendar/digit rules, and then `withZone(zone)` ensures the **user's validated `ZoneId`** takes precedence over any `tz` inside the locale.

If business logic requires ISO chronology and ASCII digits for machine-to-machine output:

~~~java
static DateTimeFormatter machineFormatter(ZoneId zone) {
    return DateTimeFormatter
            .ofPattern("uuuu-MM-dd'T'HH:mm:ssXXX", Locale.ROOT)
            .withChronology(IsoChronology.INSTANCE)
            .withDecimalStyle(DecimalStyle.STANDARD)
            .withZone(zone);
}
~~~

This is also an illustrative method; in many machine-to-machine protocols, use `DateTimeFormatter.ISO_OFFSET_DATE_TIME`/`ISO_INSTANT` directly instead of a custom pattern, depending on the contract.

**Never call `Locale.setDefault`, `TimeZone.setDefault`, or modify system properties per request** in a multi-tenant web server. Global mutations can bleed into concurrent requests and make tests flaky. Pass `Locale`/`ZoneId` explicitly across API boundaries.

### 12.1. Do not cache per-user state via mutable formatters

`DateTimeFormatter` is immutable, whereas a **user's stored Locale/ZoneId preferences** may change when the user updates their profile. Cache formatters by a complete key with an invalidation policy, or construct formatters on demand if cost is acceptable. Never keep a global formatter that is "mutated" per request—`withXxx` methods return new instances without mutating existing ones.

### 12.2. Adapting across different contexts

- **UI:** may let users choose calendar, digits, and timezone.
- **Logs/metrics:** typically use a stable format such as ISO UTC, avoiding user locales in technical records.
- **Billing:** `ZoneId`, local cutoffs, currency, and calendar rules must be domain-defined, never inferred from country/locale.
- **Event scheduling:** display timezone and chronology are not necessarily the calendar logic used to compute recurrences.
- **API responses:** document format, zone, calendar/era, and numbering in schemas/metadata if multiple representations are permitted.

## 13. Complete Java 17+ example compiled and executed

The example uses valid Java SE APIs and prints technically meaningful values:

- Compares `withLocale` against `localizedBy`.
- Demonstrates `ca-japanese`, `nu-thai`, and `tz-usnyc` mapped onto the formatter.
- Distinguishes `Chronology.ofLocale(th-TH)` from explicit `ca-buddhist`.
- Verifies Thai/Latin/Arabic digits by Unicode code points so terminal font support is not required.
- Formats an `Instant` in New York and UTC.
- Proves method-chaining order alters chronology/decimal style/zone.
- Uses `2024-01-02` to illustrate Japanese era formatting and ISO `LocalDate`.
- Handles unsupported calendar types.

Save with exact name **`LocaleFormatterExtensionsDemo.java`**:

~~~java
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.chrono.Chronology;
import java.time.chrono.IsoChronology;
import java.time.format.DateTimeFormatter;
import java.time.format.DecimalStyle;
import java.util.Locale;

public class LocaleFormatterExtensionsDemo {
    static String chrono(DateTimeFormatter formatter) {
        return formatter.getChronology() == null ? "none"
                : formatter.getChronology().getId();
    }

    static String zone(DateTimeFormatter formatter) {
        return formatter.getZone() == null ? "none"
                : formatter.getZone().getId();
    }

    static String hex(char digit) {
        return String.format(Locale.ROOT, "U+%04X", (int) digit);
    }

    public static void main(String[] args) {
        var japanese = Locale.forLanguageTag("en-US-u-ca-japanese");
        var thaiNumbers = Locale.forLanguageTag("en-US-u-nu-thai");
        var newYork = Locale.forLanguageTag("en-US-u-tz-usnyc");
        var combined = Locale.forLanguageTag(
                "en-US-u-ca-japanese-nu-thai-tz-usnyc");

        var base = DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm VV", Locale.US);
        var textOnly = base.withLocale(combined);
        var full = base.localizedBy(combined);

        System.out.println("locale-tag=" + combined.toLanguageTag());
        System.out.println("ca-key=" + combined.getUnicodeLocaleType("ca"));
        System.out.println("nu-key=" + combined.getUnicodeLocaleType("nu"));
        System.out.println("tz-key=" + combined.getUnicodeLocaleType("tz"));
        System.out.println("base-chronology=" + chrono(base));
        System.out.println("withLocale-chronology=" + chrono(textOnly));
        System.out.println("localized-chronology=" + chrono(full));
        System.out.println("withLocale-zero=" +
                hex(textOnly.getDecimalStyle().getZeroDigit()));
        System.out.println("localized-zero=" +
                hex(full.getDecimalStyle().getZeroDigit()));
        System.out.println("withLocale-zone=" + zone(textOnly));
        System.out.println("localized-zone=" + zone(full));

        System.out.println("ofLocale-th-TH=" +
                Chronology.ofLocale(Locale.forLanguageTag("th-TH")).getId());
        System.out.println("ofLocale-japanese=" +
                Chronology.ofLocale(japanese).getId());
        System.out.println("ofLocale-buddhist=" +
                Chronology.ofLocale(Locale.forLanguageTag(
                        "th-TH-u-ca-buddhist")).getId());

        var numericBase = DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.US);
        var date = LocalDate.of(2024, 1, 2);
        var numericTextOnly = numericBase.withLocale(thaiNumbers);
        var numericLocalized = numericBase.localizedBy(thaiNumbers);
        System.out.println("withLocale-numbers=" +
                numericTextOnly.format(date));
        System.out.println("localized-thai-digits=" +
                numericLocalized.format(date).equals("\u0E52\u0E50\u0E52\u0E54-\u0E50\u0E51-\u0E50\u0E52"));
        System.out.println("decimal-thai=" + hex(
                DecimalStyle.of(thaiNumbers).getZeroDigit()));
        System.out.println("decimal-latin=" + hex(
                DecimalStyle.of(Locale.forLanguageTag(
                        "en-US-u-nu-latn")).getZeroDigit()));
        System.out.println("decimal-arab=" + hex(
                DecimalStyle.of(Locale.forLanguageTag(
                        "en-US-u-nu-arab")).getZeroDigit()));

        var instant = Instant.parse("2024-01-01T00:00:00Z");
        var timeFormatter = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd HH:mm VV", Locale.US);
        System.out.println("time-n-y=" +
                timeFormatter.localizedBy(newYork).format(instant));
        System.out.println("time-utc=" +
                timeFormatter.withZone(ZoneId.of("UTC")).format(instant));
        System.out.println("instant-unchanged=" + instant.toString());

        var zoneBefore = timeFormatter.withZone(ZoneId.of("UTC"))
                .localizedBy(newYork);
        var zoneAfter = timeFormatter.localizedBy(newYork)
                .withZone(ZoneId.of("UTC"));
        System.out.println("localized-last-zone=" + zone(zoneBefore));
        System.out.println("withZone-last-zone=" + zone(zoneAfter));

        var caBefore = numericBase.withChronology(IsoChronology.INSTANCE)
                .localizedBy(japanese);
        var caAfter = numericBase.localizedBy(japanese)
                .withChronology(IsoChronology.INSTANCE);
        System.out.println("localized-last-ca=" + chrono(caBefore));
        System.out.println("withChronology-last-ca=" + chrono(caAfter));

        var decimalBefore = numericBase
                .withDecimalStyle(DecimalStyle.STANDARD)
                .localizedBy(thaiNumbers);
        var decimalAfter = numericBase.localizedBy(thaiNumbers)
                .withDecimalStyle(DecimalStyle.STANDARD);
        System.out.println("localized-last-zero=" +
                hex(decimalBefore.getDecimalStyle().getZeroDigit()));
        System.out.println("withDecimalStyle-last-zero=" +
                hex(decimalAfter.getDecimalStyle().getZeroDigit()));

        System.out.println("japanese-era-year=" +
                DateTimeFormatter.ofPattern("G y", Locale.US)
                        .localizedBy(japanese).format(date));
        System.out.println("iso-date-unchanged=" + date);

        try {
            Chronology.ofLocale(Locale.forLanguageTag("en-US-u-ca-xyz"));
        } catch (DateTimeException expected) {
            System.out.println("unknown-calendar=rejected");
        }

        System.out.println("locale-not-global=" +
                !Locale.getDefault().equals(combined));
    }
}
~~~

Verification commands on JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 LocaleFormatterExtensionsDemo.java
java LocaleFormatterExtensionsDemo
~~~

**Exact stdout on the tested JDK environment:**

~~~text
locale-tag=en-US-u-ca-japanese-nu-thai-tz-usnyc
ca-key=japanese
nu-key=thai
tz-key=usnyc
base-chronology=none
withLocale-chronology=none
localized-chronology=Japanese
withLocale-zero=U+0030
localized-zero=U+0E50
withLocale-zone=none
localized-zone=America/New_York
ofLocale-th-TH=ISO
ofLocale-japanese=Japanese
ofLocale-buddhist=ThaiBuddhist
withLocale-numbers=2024-01-02
localized-thai-digits=true
decimal-thai=U+0E50
decimal-latin=U+0030
decimal-arab=U+0660
time-n-y=2023-12-31 19:00 America/New_York
time-utc=2024-01-01 00:00 UTC
instant-unchanged=2024-01-01T00:00:00Z
localized-last-zone=America/New_York
withZone-last-zone=UTC
localized-last-ca=Japanese
withChronology-last-ca=ISO
localized-last-zero=U+0E50
withDecimalStyle-last-zero=U+0030
japanese-era-year=Reiwa 6
iso-date-unchanged=2024-01-02
unknown-calendar=rejected
locale-not-global=true
~~~

**Stability note:** Most lines verifying explicit `ca/nu/tz` and overrides were validated against the API in the tested environment. The era name `Reiwa`, localized data, and timezone mappings depend on the JDK's locale/tzdb data; the example reflects the tested environment. The final line `locale-not-global=true` merely reflects that **the tested environment's default locale does not equal the custom tag**; that is not a meaningful assertion across all systems and does not belong in cross-JDK unit tests. The program does not mutate the global Locale.

## 14. Explaining output by group

### 14.1. Locale and Unicode keywords

~~~text
locale-tag=en-US-u-ca-japanese-nu-thai-tz-usnyc
ca-key=japanese
nu-key=thai
tz-key=usnyc
~~~

`Locale.forLanguageTag` accepts a tag with three keywords. `getUnicodeLocaleType` returns each type attached to the Locale. **Storing the tag does not mean every service changes automatically**; you must use APIs that recognize those extensions.

### 14.2. `withLocale` vs. `localizedBy`

~~~text
base-chronology=none
withLocale-chronology=none
localized-chronology=Japanese
withLocale-zero=U+0030
localized-zero=U+0E50
withLocale-zone=none
localized-zone=America/New_York
~~~

The formatter created by `ofPattern(..., Locale.US)` initially has no Chronology/ZoneId override. `withLocale` preserves the override state; `localizedBy` applies the Unicode selections `ca/nu/tz`. This is the core distinction from Java 10.

### 14.3. Calendar and numbering

~~~text
ofLocale-th-TH=ISO
ofLocale-japanese=Japanese
ofLocale-buddhist=ThaiBuddhist
withLocale-numbers=2024-01-02
localized-thai-digits=true
decimal-thai=U+0E50
decimal-latin=U+0030
decimal-arab=U+0660
~~~

`Chronology.ofLocale` requires an explicit calendar type for non-ISO calendars in these cases. `DecimalStyle.of` with `nu` selects the zero-digit character; `localizedBy` can apply it to numeric fields of a date-time formatter.

### 14.4. `ZoneId` and `Instant`

~~~text
time-n-y=2023-12-31 19:00 America/New_York
time-utc=2024-01-01 00:00 UTC
instant-unchanged=2024-01-01T00:00:00Z
~~~

A single `Instant` is formatted under two different zones. The zone changes local-time presentation, **not the instant itself**.

### 14.5. Chaining order

~~~text
localized-last-zone=America/New_York
withZone-last-zone=UTC
localized-last-ca=Japanese
withChronology-last-ca=ISO
localized-last-zero=U+0E50
withDecimalStyle-last-zero=U+0030
~~~

Whichever override method is called later can determine the formatter's final state. That is why code reviews must inspect **method-chain order**, not merely the presence of `localizedBy`/`withZone`.

### 14.6. Era, original data, and errors

~~~text
japanese-era-year=Reiwa 6
iso-date-unchanged=2024-01-02
unknown-calendar=rejected
~~~

Switching presentation to Japanese chronology does not mutate the ISO `LocalDate`. A calendar type with no supported implementation in `Chronology.ofLocale` must be caught/validated at the boundary.

## 15. Pitfalls when formatting/parsing internationalized date-times

### 15.1. Treating a chronology-formatted year as an ISO year

When a pattern uses `G y`, the result may be **era + year-of-era**, unlike ISO year `uuuu`. Never parse `Reiwa 6` with a pure ISO formatter expecting year 2024. To support multiple calendars, select the matching chronology and a pattern containing full era/month/day fields.

### 15.2. Thinking `nu-thai` alters `LocalDate`'s numeric data

`LocalDate.of(2024,1,2)` still represents ISO date 2024-01-02. `nu-thai` affects **glyphs used during formatting/parsing** under an appropriate `DecimalStyle`, without turning the date into another `LocalDate` kind or changing `getYear()`.

### 15.3. Thinking `tz` unambiguously determines the instant of a `LocalDateTime`

`LocalDateTime` lacks offset and zone. Converting it to an `Instant` requires choosing a `ZoneId` and accounting for DST. A locale context with `tz` is only a hint allowing a formatter to apply a zone; it does not modify the input date-time object.

### 15.4. Confusing date-time formatting with numeric/currency formatting

`DecimalStyle` belongs to `java.time.format`; when generating invoices, monetary amounts, or percentages, use dedicated numeric/currency APIs and rounding/precision policies. Do not use `DateTimeFormatter` for monetary math.

### 15.5. Accidentally using an overridden formatter to parse machine data

If a machine-readable API expects ISO 8601 with Latin digits, using a formatter driven by user Locale can alter digits, calendar, and zone in output or parsing. Use `DateTimeFormatter.ISO_INSTANT`, `ISO_LOCAL_DATE`, or an explicit technical formatter with a strict contract rather than UI formatters.

### 15.6. Relying too heavily on the default locale

CLDR data and timezone rules evolve across JDK releases; the default locale also depends on the environment. If a system requires strictly reproducible financial totals or reports, store explicit metadata for zone, chronology, and calendar rules and use explicit IDs instead of relying on the server's default locale.

## 16. Error handling and untrusted inputs

| Case | Risk | Mitigation |
| --- | --- | --- |
| Unsupported `ca` | `Chronology.ofLocale` may throw `DateTimeException` | Allowlist and handle errors at the API boundary |
| Unknown `nu` | May fall back or fail expectations | Validate numbering systems accepted by the product |
| `tz` fails to map as expected | Formatter gets no zone or a different zone | Use a validated IANA `ZoneId` for business logic |
| Malformed tag syntax | Locale parser/builder may normalize/truncate or throw depending on API | Use Builder and controlled validation |
| `null` `Locale`/`ZoneId` | Factories/overrides may throw `NullPointerException` | Validate at boundaries |
| Formatting `Instant` with zoneless calendar pattern | `DateTimeException`/`UnsupportedTemporalTypeException` | Attach `withZone` or use a zoned temporal |
| Parsing Thai digits with ASCII `DecimalStyle` | Parse failure or misinterpretation | Use matching formatter/`DecimalStyle` |
| Handling `LocalDateTime` in DST gap/overlap | Non-existent or ambiguous local time | Select `ZoneId` and explicit policy |
| Hardcoding era/zone display names | Varies across CLDR and locales | Test invariants; avoid locking text unless controlled |
| Mutating default Locale across requests | Races / cross-user contamination | Pass `Locale` explicitly |
| Wrong override order | Final zone/chronology/digits overwritten | Lock explicit `withXxx` at the end |
| Storing UI strings as canonical timestamps | Breaks when user preferences change | Store `Instant`/`LocalDate` per schema and format on read |

If a system stores a UTC `Instant` and a user selects `ca-japanese`, `nu-thai`, `tz-usnyc`, the typical pipeline is: validate `Instant` → obtain validated config/locale → build UI formatter → convert/format → escape for UI context. Never let locale input directly alter time synchronization logic or billing rules.

## 17. API decision table by goal

| Goal | Appropriate API | What must not be inferred |
| --- | --- | --- |
| Change only month/weekday name language | `withLocale(locale)` | Does not auto-set chronology/zone/DecimalStyle |
| Apply Unicode `ca/nu/tz/rg` to formatter | `localizedBy(locale)` | Does not mutate `LocalDate`/`Instant` |
| Select Japanese calendar from Locale | `Chronology.ofLocale(locale)` or `localizedBy` | Not every calendar type is supported |
| Select Thai digits for date-time | `DecimalStyle.of(locale)` or `localizedBy` | Does not format currency or thousands grouping |
| Select business time zone with known ID | `withZone(ZoneId.of(id))` | Do not infer zone solely from country |
| Format an `Instant` in user's zone | `formatter.withZone(zone).format(instant)` | `Instant` stays unchanged |
| Stable ISO 8601 output | `ISO_INSTANT`, `ISO_LOCAL_DATE`, explicit zone | Never apply UI locale to machine data |
| Let Locale override take precedence | Call `localizedBy(locale)` after prior overrides | Must know which keys the JDK supports |
| Let application policy take precedence | `localizedBy(locale)` then `withXxx` | Method call order matters |
| Evaluate untrusted locale input | Parser/Builder + allowlist + try/catch | BCP 47 syntax does not verify semantic support |
| Handle work calendars | Dedicated work-calendar/holiday data | `ca`/`tz` do not determine holidays |

## 18. Self-check exercises with answers

**Exercise 1.** Does `withLocale(en-US-u-ca-japanese)` automatically set `JapaneseChronology` on a `DateTimeFormatter.ofPattern` that initially had no chronology override?

**Answer:** No. Per Javadoc, `withLocale` only stores the locale for display lookups; use `localizedBy` or `withChronology` to set a chronology override.

**Exercise 2.** Which important method did Java 10 add to apply `ca`/`nu`/`tz` onto a formatter?

**Answer:** `DateTimeFormatter.localizedBy(Locale)`, `Since: 10`.

**Exercise 3.** What does `Chronology.ofLocale(Locale.forLanguageTag("th-TH"))` return in the example?

**Answer:** `ISO`. Without an explicit `ca`, the method normally returns ISO chronology.

**Exercise 4.** To obtain Thai Buddhist Chronology via Locale, what tag should be used?

**Answer:** E.g., `th-TH-u-ca-buddhist`; `Chronology.ofLocale` returns `ThaiBuddhist` when supported by the runtime.

**Exercise 5.** Does `ca-japanese` transform an existing `LocalDate` into a different object?

**Answer:** No. It only changes how the formatter converts/interprets dates; the `LocalDate` object is not mutated.

**Exercise 6.** What problem does `DecimalStyle` serve?

**Answer:** Digit symbols, positive/negative signs, and decimal separators for date-time formatting/parsing; it is not a general-purpose processor for money or percentages.

**Exercise 7.** What zero-digit code point does `nu-thai` give in the demo?

**Answer:** `U+0E50`.

**Exercise 8.** What zero-digit code point does `nu-latn` give?

**Answer:** `U+0030`, ASCII `0`.

**Exercise 9.** What zero-digit code point does `nu-arab` give in the demo?

**Answer:** `U+0660`, Arabic-Indic zero.

**Exercise 10.** Which `ZoneId` does `tz-usnyc` correspond to on the verified JDK?

**Answer:** `America/New_York`.

**Exercise 11.** Can you call `ZoneId.of("usnyc")` to turn the Unicode type directly into a `ZoneId`?

**Answer:** Never assume that. `usnyc` is a Unicode locale type, whereas the standard ID used in `ZoneId` is `America/New_York`; proper mapping is needed.

**Exercise 12.** What date/time does the instant `2024-01-01T00:00:00Z` format to in New York in the demo?

**Answer:** `2023-12-31 19:00` in `America/New_York` at that point in time. The original `Instant` does not change.

**Exercise 13.** To make UTC win over `tz-usnyc`, what order makes sense?

**Answer:** `formatter.localizedBy(locale).withZone(ZoneId.of("UTC"))`.

**Exercise 14.** To make ISO chronology win over `ca-japanese`, what should you do?

**Answer:** `formatter.localizedBy(locale).withChronology(IsoChronology.INSTANCE)`.

**Exercise 15.** To make ASCII digits win over `nu-thai` in a formatter, what should you do?

**Answer:** `formatter.localizedBy(locale).withDecimalStyle(DecimalStyle.STANDARD)`.

**Exercise 16.** If both `ca` and `rg` are present, which takes precedence for chronology?

**Answer:** Explicit `ca` takes precedence over the chronology implicitly derived from `rg`, per `localizedBy` Javadoc.

**Exercise 17.** If both `nu` and `rg` are present, which takes precedence for numbering system?

**Answer:** Explicit `nu` takes precedence over numbering implicitly derived from `rg`.

**Exercise 18.** Does `Locale.forLanguageTag("en-US-u-ca-xyz")` guarantee a valid Chronology exists?

**Answer:** No. Tag parsing acceptance does not mean the runtime has that calendar; `Chronology.ofLocale` can throw `DateTimeException`.

**Exercise 19.** Should you change `Locale.setDefault` per request if multiple users choose different calendars?

**Answer:** No. Pass locale/zone per user/request and avoid mutating JVM-wide defaults.

**Exercise 20.** When storing timestamps for another system to read independently of locale, what should you choose?

**Answer:** Use `Instant`/ISO UTC (or an offset ISO format with an explicit schema), rather than storing only a localized date-time string formatted per user preferences.

**Exercise 21.** Why can `G y` in the Japanese calendar differ from `uuuu`?

**Answer:** `G` is era and `y` is year-of-era; `uuuu` is proleptic year. Pick patterns according to data semantics rather than assuming every "year" is identical.

**Exercise 22.** Are a `LocalDateTime` and a `Locale` with `tz` sufficient to uniquely identify an `Instant` for an appointment on a DST transition day?

**Answer:** You need a validated `ZoneId` and a policy for handling repeated/missing local times. `LocalDateTime` itself carries no offset/zone; `Locale` is only a localization preference.

## 19. Practical project checklist

1. **Are you handling display or business logic?** Use Locale for UI; use explicit chronology/zone when business logic requires exact calculations.
2. **Do you only need to translate month/weekday names?** If so, `withLocale` suffices; avoid accidentally applying calendar/zone overrides.
3. **Do you need Unicode `ca`/`nu`/`tz`?** If so, consider Java 10's `localizedBy`.
4. **Is `rg` present?** Do you understand the precedence of `ca`/`nu` over regional defaults?
5. **Is the Chronology supported by the JDK?** Are calendar types validated?
6. **Does the numbering system match UI requirements?** Have you tested `DecimalStyle.of(locale)` and formatting/parsing?
7. **Does `ZoneId` carry business meaning?** Are explicit IANA IDs stored instead of inferred from country?
8. **Is method-chaining order clear?** Place whichever override must win after `localizedBy`.
9. **Is the input an `Instant`, `LocalDateTime`, or `LocalDate`?** Each has distinct time-zone semantics.
10. **Are you using immutable `DateTimeFormatter`s created per profile instead of mutating global defaults?**
11. **Are Unicode/era/time-zone names tested against the target JDK/CLDR?**
12. **Do machine-to-machine fields require fixed ISO formatting unaffected by locale profiles?**
13. **Are unsupported types, invalid tags, `NullPointerException`, and `DateTimeException` handled?**
14. **Do parsers use the same chronology/decimal style/zone as the input?**
15. **Do you need tzdb or calendar rule versioning when reproducing historical reports?**
16. **Do unit tests assert `getChronology()/getDecimalStyle()/getZone()` state rather than relying solely on display strings from one locale dataset?**
17. **Do multi-user requests keep `Locale`/`ZoneId` isolated from one another?**
18. **Are display formatting and business calendars, working days, holidays, billing cutoffs, and scheduling kept separate?**

## 20. Current official references

1. [Java SE 17 – DateTimeFormatter](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html): `withLocale`, `localizedBy` (Since 10), `withChronology`, `withDecimalStyle`, `withZone`, and `getXxx`; chaining order.
2. [Java SE 26 – DateTimeFormatter](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html): confirms the `localizedBy` model remains maintained in modern JDK docs.
3. [Java SE 17 – Chronology](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/chrono/Chronology.html): `ofLocale`, `ca` key, ISO default, and unsupported calendar errors.
4. [Java SE 17 – DecimalStyle](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DecimalStyle.html): `of(Locale)` with `nu`/`rg`, `getZeroDigit`, signs, and decimal separator.
5. [Java SE 17 – Locale](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html): BCP 47 Unicode extensions, `getUnicodeLocaleType`, and notes on service support.
6. [Java SE 17 – Locale.Builder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.Builder.html): `setUnicodeLocaleKeyword` and syntax validation.
7. [Java SE 17 – ZoneId](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZoneId.html): IANA zone IDs, zone rules, and time-zone handling.
8. [Java SE 17 – Instant](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Instant.html): timeline and locale-independent instants.
9. [Oracle – Internationalization Enhancements in JDK 10](https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-10.htm): Unicode locale keys added in Java 10 such as `rg`/`tz`.
10. [Unicode LDML – UTS #35](https://www.unicode.org/reports/tr35/): Unicode locale keys/types and localization data.
11. [Unicode CLDR – BCP47 timezone types](https://github.com/unicode-org/cldr/blob/main/common/bcp47/timezone.xml): time-zone types used in Unicode locale extensions.

**Conclusion:** To let Unicode locale extensions influence calendar, digits, and time zone when formatting date-times, Java 10 introduced **`DateTimeFormatter.localizedBy(locale)`**. `withLocale(locale)` does not automatically apply these overrides. `ca` can select `Chronology`, `nu` can select `DecimalStyle`, and `tz` can set `ZoneId` on the formatter; `rg` further affects regional rules, with explicit `ca`/`nu` taking precedence. Always distinguish **display** preferences from **business time data**, control `withXxx` ordering, never mutate global defaults per user, and keep machine-to-machine formats under explicit ISO/`ZoneId` contracts.
