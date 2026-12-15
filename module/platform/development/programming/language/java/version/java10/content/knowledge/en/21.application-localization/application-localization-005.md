# `DateTimeFormatter.localizedBy(Locale)` — applying Locale and Unicode extensions when formatting date-time values (Java 10+)

## 1. Concept and key distinctions

`java.time.format.DateTimeFormatter.localizedBy(Locale locale)` is a method **added in Java 10** and remains a standard API in modern Java releases. It returns **a new formatter** with localized values applied according to `Locale`, including settings related to **calendar**, **numbering system**, **regional rules**, and **time zone** when the locale contains supported Unicode extensions.

API signature:

~~~java
public DateTimeFormatter localizedBy(Locale locale)
~~~

This is a library method signature, **not** a function you need to write yourself. `locale` must not be `null`.

There are two application requirements that are easy to confuse:

1. **Changing display language** (month names, day names, localized pattern lookup): usually uses `withLocale(locale)` or creates a formatter with a locale.
2. **Applying settings requested by Unicode extensions in the locale** — such as `ca=buddhist`, `nu=thai`, `tz=usnyc`: uses `localizedBy(locale)`.

Short example:

~~~java
import java.time.format.DateTimeFormatter;
import java.util.Locale;

// Placed inside a method:
DateTimeFormatter base =
        DateTimeFormatter.ofPattern("uuuu-MM-dd");

Locale thaiLocale = Locale.forLanguageTag(
        "th-TH-u-ca-buddhist-nu-thai");

DateTimeFormatter localized = base.localizedBy(thaiLocale);
~~~

In this example, the resulting formatter can apply the **Thai Buddhist calendar era/year** and **Thai digits**, rather than changing only language labels. `base` is **not modified**.

**Exact summary per Javadoc:**

- `localizedBy(locale)` returns a copy of the formatter configuration.
- It uses the locale when looking up localized text/patterns.
- It can override chronology, decimal style, and zone from the Unicode locale extensions `ca`, `nu`, `rg`, `tz`.
- When both `ca` and `rg` are present, **`ca` takes precedence** in determining the calendar; for numbering systems, `nu` likewise takes precedence over the implicit value from `rg`.
- The call order of `localizedBy` relative to `withZone`, `withChronology`, `withDecimalStyle`, etc. **can change the result**.
- The new formatter configuration **does not** mutate the original formatter object.

## 2. What is a Unicode Locale Extension?

A **BCP 47** language tag can include a **`-u-`** segment describing localization preferences:

~~~text
th-TH-u-ca-buddhist-nu-thai-tz-usnyc
~~~

Interpretation:

| Component | Meaning |
| --- | --- |
| `th` | Thai language |
| `TH` | Thailand region |
| `u` | Starts the Unicode locale extension |
| `ca-buddhist` | Requests the `buddhist` calendar system |
| `nu-thai` | Requests the `thai` numbering/digit system |
| `tz-usnyc` | Requests the time zone identified by Unicode type `usnyc` |

Keys explicitly mentioned in the Javadoc for `DateTimeFormatter.localizedBy`:

| Key | Topic | Effect in formatter |
| --- | --- | --- |
| `ca` | Calendar | Selects the requested calendar chronology, if supported |
| `nu` | Numbering system | Selects the corresponding digit rules/`DecimalStyle` |
| `rg` | Region override | Requests alternate regional rules for relevant locale data; may influence default choices |
| `tz` | Time zone | Selects the corresponding override time zone when recognized |

**`tz-usnyc` is not an IANA string `America/New_York` placed directly into BCP 47.** `usnyc` is a Unicode time-zone type mapped by the JDK to a `ZoneId` such as `America/New_York`.

BCP 47 tags **cannot be concatenated arbitrarily from unvalidated strings**. When receiving tags from configuration or users, parse and verify choices supported by your business rules. Never assume every calendar, numbering system, or time-zone code exists on every JDK/provider.

### Creating and inspecting a Locale

~~~java
import java.util.Locale;

// Placed inside a method:
Locale requested = Locale.forLanguageTag(
        "th-TH-u-ca-buddhist-nu-thai-tz-usnyc");

System.out.println(requested.getLanguage()); // th
System.out.println(requested.getCountry());  // TH
System.out.println(requested.getUnicodeLocaleType("ca")); // buddhist
System.out.println(requested.getUnicodeLocaleType("nu")); // thai
System.out.println(requested.getUnicodeLocaleType("tz")); // usnyc
~~~

`Locale.forLanguageTag` parses the tag; `getUnicodeLocaleType(key)` reads an extension value or returns `null` if that key is absent.

When data comes from separate fields, use the builder:

~~~java
Locale requested = new Locale.Builder()
        .setLanguage("th")
        .setRegion("TH")
        .setUnicodeLocaleKeyword("ca", "buddhist")
        .setUnicodeLocaleKeyword("nu", "thai")
        .setUnicodeLocaleKeyword("tz", "usnyc")
        .build();
~~~

`Locale.Builder` and `Locale.forLanguageTag` have existed since before Java 10 and remain appropriate today. The Builder checks syntactic validity of tags; the application must still validate allowed business values.

## 3. Crucial difference: `withLocale` vs. `localizedBy`

This is the core of the lesson.

### `withLocale(Locale)`

The Javadoc describes `withLocale` as returning a copy of the formatter with a **new locale**. It stores the locale as passed and uses it when looking up localized elements such as month names or localized patterns. If the locale has Unicode extensions, they **may be used later during text processing**, but `withLocale` **does not proactively set chronology, override zone, and decimal style from extensions** the way `localizedBy` does.

~~~java
DateTimeFormatter onlyLocale = base.withLocale(requested);
~~~

When you only need to change English month names to French for a pattern containing month text, `withLocale(Locale.FRANCE)` is usually clear enough.

### `localizedBy(Locale)`

~~~java
DateTimeFormatter fullyLocalized =
        base.localizedBy(requested);
~~~

This method **performs the extra step of applying settings from the locale and Unicode extensions**. In the `ca=buddhist`, `nu=thai`, and `tz=usnyc` example, chronology, decimal style, and zone may differ from the previous formatter configuration.

| Behavior | `withLocale(locale)` | `localizedBy(locale)` |
| --- | --- | --- |
| Returns a formatter without mutating the original | Yes | Yes |
| Changes locale used to look up month names/patterns | Yes | Yes |
| Stores locale and Unicode extensions | Yes | Yes |
| Proactively applies `ca` to chronology | Not per `withLocale`'s own rule | Yes when supported |
| Proactively applies `nu` to decimal style | Not per `withLocale`'s own rule | Yes when supported |
| Proactively applies `tz` to zone override | Not per `withLocale`'s own rule | Yes when supported |
| Result can depend on chaining order with `withZone`/... | Does not apply extensions in the same override manner | **Yes** |

**Do not overstate that `withLocale` completely "ignores extensions."** The documentation notes that extensions may still be used in subsequent text-processing steps. The core difference is that `localizedBy` **applies them to the formatter's intrinsic properties**.

## 4. Calendar `ca`: changes chronology, not the actual point in time

Example of an ISO date:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

LocalDate date = LocalDate.of(2024, 1, 2);

DateTimeFormatter base =
        DateTimeFormatter.ofPattern("uuuu-MM-dd");

DateTimeFormatter buddhist = base.localizedBy(
        Locale.forLanguageTag("en-US-u-ca-buddhist"));

System.out.println(base.format(date));      // 2024-01-02
System.out.println(buddhist.format(date));  // 2567-01-02
~~~

`ThaiBuddhistChronology` counts years in the Thai Buddhist era, so the same date corresponds to year **2567** instead of **2024** in this example. **The actual date is not shifted forward by 543 years**; what changes is the **calendar-system representation** of that same date.

Note pattern symbol choices:

- `uuuu` is the proleptic year in the active calendar system.
- `yyyy` is the year of era; to unambiguously interpret BCE dates or multi-era calendars, an era symbol `G` may be needed.
- `MM` and `dd` are month and day; depending on the chronology, do not assume every calendar shares the exact month/era structure of ISO.

You can inspect the formatter's chronology:

~~~java
System.out.println(
        buddhist.getChronology().getId()); // ThaiBuddhist
~~~

In patterns that already have a chronology or zone override, `localizedBy` can **overwrite the previous configuration** with values from the locale. If business rules require keeping the ISO calendar, choose a locale without a non-ISO `ca` or set the chronology explicitly **after** localization when appropriate.

## 5. Numbering system `nu`: a code point is not always a Latin digit

With a locale requesting Thai digits:

~~~java
import java.time.format.DateTimeFormatter;
import java.util.Locale;

DateTimeFormatter digits = DateTimeFormatter
        .ofPattern("uuuu-MM-dd")
        .localizedBy(
                Locale.forLanguageTag("en-US-u-nu-thai"));
~~~

The localized formatter can use Thai digits, such as:

~~~text
Latin : 0 1 2 3 4 5 6 7 8 9
Thai  : ๐ ๑ ๒ ๓ ๔ ๕ ๖ ๗ ๘ ๙
~~~

`DecimalStyle` holds number-rendering rules such as the **zero digit**, positive/negative signs, and decimal separator. When `nu=thai` is supported, you can inspect the zero digit:

~~~java
char zero = digits.getDecimalStyle().getZeroDigit();

System.out.println(
        String.format(Locale.ROOT, "U+%04X", (int) zero));
// U+0E50
~~~

In this example, `U+0E50` is the Thai digit `๐`.

**Do not confuse formatting with altering numeric data:** the date inside `LocalDate` remains temporal fields, not a Unicode string stored in Thai digits. `DateTimeFormatter` transforms how strings are **formatted/parsed**. Formatting again with another formatter can yield Latin digits.

### Do not pin every Unicode symbol set in cross-environment tests

Locale data and providers can change across JDK versions. When testing a **supported numbering system in a controlled environment**, comparing the zero digit is effective. For cross-version/provider tests, prefer verifying **`getDecimalStyle()`, Locale, and agreed properties** instead of requiring every formatted string to share identical spacing or punctuation.

## 6. Time zone `tz`: converting when an instant is given

With the `-u-tz-usnyc` tag:

~~~java
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

DateTimeFormatter base = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm VV")
        .withZone(ZoneId.of("UTC"));

DateTimeFormatter ny = base.localizedBy(
        Locale.forLanguageTag("en-US-u-tz-usnyc"));

System.out.println(ny.getZone());
// America/New_York (with tested JDK data)
~~~

`getZone()` reports the zone override currently used by the formatter. It does not change `ZoneId.systemDefault()` or the JVM-wide time zone.

To observe a time difference, you need a specific **instant**:

~~~java
import java.time.Instant;

Instant moment = Instant.parse("2024-01-02T12:34:56Z");

System.out.println(base.format(moment));
// 2024-01-02 12:34 UTC

System.out.println(ny.format(moment));
// 2024-01-02 07:34 America/New_York
~~~

On Jan 2, 2024, New York was on UTC-05, so the same instant renders as `07:34` in New York. **This is a presentation conversion by time zone**, not a modification of the underlying instant.

When formatting a `LocalDateTime` without offset or instant information, a unique absolute instant cannot be inferred from `Locale` alone. So if an application needs to convert an instant from UTC to another time zone, work with `Instant`/`ZonedDateTime` rather than treating `LocalDateTime` as sufficient to determine an offset.

**Especially important:** the `tz` value in a Unicode language tag does not accept arbitrary `ZoneId.of` syntax; for example, `usnyc` maps according to Unicode timezone data. For time zones lacking a suitable Unicode type, specify the `ZoneId` explicitly with `withZone(ZoneId)`.

## 7. Region override `rg` and precedence among extensions

The Unicode key `rg` supplies a **region override** so locale services can choose alternate regional rules. For example:

~~~text
en-US-u-rg-gbzzzz
~~~

In `rg=gbzzzz`, `GB` indicates the region to apply, and `zzzz` is the formatting suffix for a Unicode region override. It **does not mean** the base language changed to British English; `getCountry()` can still be `US`.

`DateTimeFormatter.localizedBy` honors `rg` per the API contract when selecting appropriate localized values. However, do not assume **every formatter, custom pattern, or other extension** changes visibly whenever `rg` is present; effects depend on the formatter kind and active locale data.

When **both `ca` and `rg` are specified**, the Javadoc states clearly:

- **`ca` takes precedence** for chronology over any chronology implied by `rg`.
- **`nu` takes precedence** for numbering system over any numbering system implied by `rg`.

Example:

~~~java
Locale complex = Locale.forLanguageTag(
        "en-US-u-ca-buddhist-nu-thai-rg-gbzzzz");

DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("uuuu-MM-dd")
                .localizedBy(complex);
~~~

Intent expressed: even if GB regional rules would affect defaults, explicit `ca=buddhist` and `nu=thai` retain priority for the calendar and numbering system respectively.

Do not confuse `rg` with `tz`: a region override is no substitute for choosing an explicit `ZoneId` with DST rules and offset history.

## 8. Method call order is part of the design

The Javadoc emphasizes that, unlike `withLocale`, **`localizedBy` can produce different results depending on chaining order with other `withXXXX()` methods**.

Consider determining the final time zone:

~~~java
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

DateTimeFormatter base =
        DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm")
                .withZone(ZoneId.of("UTC"));

Locale newYork = Locale.forLanguageTag(
        "en-US-u-tz-usnyc");

// Final step is withZone(UTC).
DateTimeFormatter zoneLast = base
        .localizedBy(newYork)
        .withZone(ZoneId.of("UTC"));

// Final step is localizedBy(locale with tz).
DateTimeFormatter localeLast = base
        .withZone(ZoneId.of("UTC"))
        .localizedBy(newYork);

System.out.println(zoneLast.getZone());   // UTC
System.out.println(localeLast.getZone()); // America/New_York
~~~

**Read from left to right:** whichever method sets a property later can win for that property. If you want the locale to decide the time zone, typically call `localizedBy` **after** creating the base formatter. If you want to enforce a business-specified zone, call `withZone` **after** `localizedBy`.

Similarly, with chronology:

~~~java
DateTimeFormatter thai =
        base.localizedBy(
                Locale.forLanguageTag("en-US-u-ca-buddhist"));

// Force ISO calendar after processing the ca request:
DateTimeFormatter forcedIso =
        thai.withChronology(
                java.time.chrono.IsoChronology.INSTANCE);
~~~

And with digit style:

~~~java
DateTimeFormatter thaiDigits =
        base.localizedBy(Locale.forLanguageTag("en-US-u-nu-thai"));

// Override decimal style last if Latin digits are desired:
DateTimeFormatter latinDigits =
        thaiDigits.withDecimalStyle(
                java.time.format.DecimalStyle.STANDARD);
~~~

These are **formatter transformation methods** that return new objects; there is no "in-place mutation."

### Rule you can apply in applications

Decide configuration precedence **once** and keep the order consistent:

1. Choose the base formatter/pattern.
2. Apply user-requested locale and extensions if permitted.
3. Apply mandatory system overrides last (`withZone`, `withChronology`, `withDecimalStyle` as appropriate).
4. Inspect the final configuration with `getLocale()`, `getZone()`, `getChronology()`, `getDecimalStyle()`, and test both formatting and parsing.

Avoid random chaining orders across modules. A small change in call order can cause the application to display a different calendar or time zone even when input date-time data is unchanged.

## 9. Does `localizedBy` rewrite explicit patterns or automatically "translate" everything?

Distinguish **fixed patterns** from **localized formatting styles**.

### Explicit patterns

~~~java
DateTimeFormatter fixedPattern =
        DateTimeFormatter.ofPattern("uuuu-MM-dd");

DateTimeFormatter french =
        fixedPattern.localizedBy(Locale.FRANCE);
~~~

The pattern has a fixed `year-month-day` field order; `localizedBy(Locale.FRANCE)` **does not automatically rewrite `uuuu-MM-dd` into `dd/MM/uuuu`** just because the locale is France. However, if the pattern uses textual month fields (such as `MMMM`), month names can be looked up in the locale's language.

### Formatters using `FormatStyle`

~~~java
import java.time.format.FormatStyle;

DateTimeFormatter localizedDate =
        DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
                .localizedBy(Locale.FRANCE);
~~~

With `ofLocalizedDate`/`ofLocalizedDateTime` formatters, the **localized pattern** is chosen from the locale during formatting. This is the right choice when you want culturally appropriate date display rather than a rigid technical pattern.

Do not hardcode exact punctuation or spacing across all providers, as CLDR data can change across JDK releases. If you need a stable machine-readable format, use an ISO formatter or an explicit locale-independent technical pattern.

### Should ISO formatters be altered with `localizedBy`?

`DateTimeFormatter.ISO_LOCAL_DATE`, `ISO_INSTANT`, and other ISO constants are designed for standardized representations. When you need ISO strings for inter-system data exchange, **do not apply `localizedBy` with another calendar just to "decorate" ISO strings**. Keep interchange formats stable and create separate formatters for user interfaces.

## 10. Effects on formatting and parsing

A formatter with chronology, decimal style, and zone overrides can affect **both formatting and parsing**. For example, with the Thai Buddhist calendar and Thai digits:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

DateTimeFormatter thai = DateTimeFormatter
        .ofPattern("uuuu-MM-dd", Locale.US)
        .localizedBy(
                Locale.forLanguageTag(
                        "en-US-u-ca-buddhist-nu-thai"));

LocalDate date = LocalDate.of(2024, 1, 2);
String text = thai.format(date);

System.out.println(text); // ๒๕๖๗-๐๑-๐๒
System.out.println(LocalDate.parse(text, thai)); // 2024-01-02
~~~

Why does `LocalDate.parse` return the ISO date 2024?

- During **formatting**, the input ISO date is represented in `ThaiBuddhist` chronology with year **2567**.
- During **parsing**, the formatter reads Thai digits and interprets the year/date according to the requested chronology.
- `LocalDate.parse` returns an **ISO `LocalDate`**, so the equivalent ISO date is `2024-01-02`.

Do not assume every string from any calendar can be parsed directly into `LocalDate`. A pattern lacking fields to resolve a date, invalid data, or a chronology unable to convert as expected may throw `DateTimeParseException` or a suitable exception.

If the application needs to keep date objects in a specific calendar system, use `java.time.chrono` APIs such as `ThaiBuddhistDate` or query the appropriate chronology rather than coercing everything to `LocalDate`.

### Parsing does not automatically infer an instant

If a string contains only a local date-time without sufficient zone/offset information, a **unique `Instant`** cannot always be determined. To parse into `Instant` or `ZonedDateTime`, the pattern, formatter, and input must supply enough data per the contract. `localizedBy` is not a timezone guesser for arbitrary text.

## 11. Complete Java program with verifiable output

Save the following as **`LocalizedByLocaleDemo.java`**. The example uses APIs available since Java 10 or earlier and runs on **JDK 17+**.

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.chrono.IsoChronology;
import java.time.format.DateTimeFormatter;
import java.time.format.DecimalStyle;
import java.util.Locale;

public class LocalizedByLocaleDemo {
    public static void main(String[] args) {
        Locale requested = Locale.forLanguageTag(
                "th-TH-u-ca-buddhist-nu-thai-tz-usnyc");

        DateTimeFormatter base =
                DateTimeFormatter
                        .ofPattern("uuuu-MM-dd HH:mm VV", Locale.US)
                        .withChronology(IsoChronology.INSTANCE)
                        .withDecimalStyle(DecimalStyle.STANDARD)
                        .withZone(ZoneId.of("UTC"));

        DateTimeFormatter localized = base.localizedBy(requested);
        DateTimeFormatter onlyLocale = base.withLocale(requested);

        Instant instant =
                Instant.parse("2024-01-02T12:34:56Z");

        System.out.println(
                "baseTag=" + base.getLocale().toLanguageTag());
        System.out.println(
                "requestedTag=" + requested.toLanguageTag());
        System.out.println(
                "calendarKey=" + requested.getUnicodeLocaleType("ca"));
        System.out.println(
                "numbersKey=" + requested.getUnicodeLocaleType("nu"));
        System.out.println(
                "zoneKey=" + requested.getUnicodeLocaleType("tz"));

        System.out.println("localizedChrono="
                + localized.getChronology().getId());
        System.out.println("withLocaleChrono="
                + onlyLocale.getChronology().getId());

        System.out.println("localizedZero="
                + String.format(Locale.ROOT, "U+%04X",
                        (int) localized.getDecimalStyle().getZeroDigit()));
        System.out.println("withLocaleZero="
                + String.format(Locale.ROOT, "U+%04X",
                        (int) onlyLocale.getDecimalStyle().getZeroDigit()));

        System.out.println("localizedZone=" + localized.getZone());
        System.out.println("withLocaleZone=" + onlyLocale.getZone());

        System.out.println("localizedText=" + localized.format(instant));
        System.out.println("withLocaleText=" + onlyLocale.format(instant));
        System.out.println("originalText=" + base.format(instant));

        System.out.println("zoneLast="
                + base.localizedBy(requested)
                        .withZone(ZoneId.of("UTC")).getZone());
        System.out.println("localeLast="
                + base.withZone(ZoneId.of("UTC"))
                        .localizedBy(requested).getZone());

        DateTimeFormatter dateFormatter =
                DateTimeFormatter
                        .ofPattern("uuuu-MM-dd", Locale.US)
                        .localizedBy(
                                Locale.forLanguageTag(
                                        "en-US-u-ca-buddhist-nu-thai"));

        String thaiText =
                dateFormatter.format(LocalDate.of(2024, 1, 2));

        System.out.println("thaiDate=" + thaiText);
        System.out.println("parsedISO="
                + LocalDate.parse(thaiText, dateFormatter));

        System.out.println("baseStillUTC="
                + base.getZone().equals(ZoneId.of("UTC")));

        try {
            base.localizedBy(null);
        } catch (NullPointerException ex) {
            System.out.println("nullLocale=NPE");
        }
    }
}
~~~

Compile and run (specify UTF-8 encoding so Thai digits in source/output behave as intended):

~~~bash
javac -encoding UTF-8 LocalizedByLocaleDemo.java
java LocalizedByLocaleDemo
~~~

**`stdout` verified on JDK 24 with default locale data:**

~~~text
baseTag=en-US
requestedTag=th-TH-u-ca-buddhist-nu-thai-tz-usnyc
calendarKey=buddhist
numbersKey=thai
zoneKey=usnyc
localizedChrono=ThaiBuddhist
withLocaleChrono=ISO
localizedZero=U+0E50
withLocaleZero=U+0030
localizedZone=America/New_York
withLocaleZone=UTC
localizedText=๒๕๖๗-๐๑-๐๒ ๐๗:๓๔ America/New_York
withLocaleText=2024-01-02 12:34 UTC
originalText=2024-01-02 12:34 UTC
zoneLast=UTC
localeLast=America/New_York
thaiDate=๒๕๖๗-๐๑-๐๒
parsedISO=2024-01-02
baseStillUTC=true
nullLocale=NPE
~~~

How to read each result group:

1. **`requestedTag` and `calendarKey`/`numbersKey`/`zoneKey`** prove the locale retains the Unicode extensions.
2. **`localizedChrono=ThaiBuddhist`** versus **`withLocaleChrono=ISO`**: `localizedBy` applied `ca`; `withLocale` in the example kept the existing ISO chronology.
3. **`localizedZero=U+0E50`** versus **`withLocaleZero=U+0030`**: `nu=thai` was applied to `DecimalStyle`.
4. **`localizedZone=America/New_York`** versus **`withLocaleZone=UTC`**: `tz=usnyc` changed the zone override in the localized formatter.
5. **`localizedText`** uses the Buddhist year, Thai digits, and New York time for the same instant that the original formatter prints in ISO/UTC.
6. **`zoneLast=UTC`** vs. **`localeLast=America/New_York`** demonstrates that chaining order determines the final override value.
7. **`thaiDate`** and **`parsedISO`** illustrate formatting/parsing with a non-ISO chronology and converting back to `LocalDate`.
8. **`baseStillUTC=true`** confirms `localizedBy` does not mutate the original formatter object.
9. **`nullLocale=NPE`** confirms the locale argument cannot be `null`.

Do not conclude that a formatter returned Latin digits just because a particular console fails to display Thai digits: that can be a font/encoding limitation of the console. Inspecting `getZeroDigit` and Unicode code points is a clearer way to verify configuration.

## 12. Immutability, thread safety, and formatter reuse

`DateTimeFormatter` is designed to be **immutable** and **thread-safe**. Every `withLocale`, `localizedBy`, `withZone`, `withChronology`, and `withDecimalStyle` method returns an updated formatter configuration without modifying the original object.

Example:

~~~java
DateTimeFormatter base = DateTimeFormatter
        .ofPattern("uuuu-MM-dd", Locale.US);

DateTimeFormatter a = base.localizedBy(Locale.FRANCE);
DateTimeFormatter b = base.localizedBy(Locale.JAPAN);
~~~

Created formatters can be reused across multiple threads to format/parse according to their respective configurations. **There is no need to synchronize each `format` call** on the same immutable `DateTimeFormatter` just because multiple threads read it concurrently.

However:

- **`Locale.setDefault(...)`** alters the default used by APIs without an explicit locale; avoid changing the JVM default in multi-user applications just to serve a single request.
- If caching formatters by locale, **the cache key must distinguish all extensions** and remaining overrides; caching only by `getLanguage()` can return a formatter with the wrong calendar, zone, or digits.
- If timezone data or locale providers change upon a JDK upgrade, rendered outputs may differ; test against your application's specific requirements.
- An immutable formatter does not mean input data is pre-validated: parsing can still throw `DateTimeParseException` for invalid text.

### How should formatters be created per request?

Keep a reusable base formatter and apply the user-specific locale:

~~~java
private static final DateTimeFormatter BASE =
        DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm VV")
                .withZone(ZoneId.of("UTC"));

// Inside a method handling one request:
DateTimeFormatter requestFormatter =
        BASE.localizedBy(userLocale);
~~~

This is an **illustrative snippet inside a class**, where `userLocale` must be determined by the application. If you want to **enforce UTC** regardless of the user's `tz` extension, write:

~~~java
DateTimeFormatter requestFormatter =
        BASE.localizedBy(userLocale)
                .withZone(ZoneId.of("UTC"));
~~~

With multiple users, **never modify the process-wide default `Locale`** hoping per-user formatters get configured properly.

## 13. Common mistakes

| Misconception | Explanation and fix |
| --- | --- |
| "`localizedBy` is just another name for `withLocale`." | No. It can also apply chronology, decimal style, and zone from Unicode extensions. |
| "Adding `u-ca-buddhist` only translates month names." | It can select `ThaiBuddhistChronology` and change the displayed year. |
| "`u-nu-thai` alters the contents of `LocalDate` into Thai strings." | No. It changes how digits are formatted/parsed by the formatter. |
| "`u-tz-usnyc` is a Java `ZoneId` you can pass directly to `ZoneId.of`." | It is a Unicode timezone type; the JDK maps it to the appropriate timezone. |
| "`localizedBy` mutates `base` in place." | No. Formatters are immutable and return a new object/configuration. |
| "Calling `withZone` then `localizedBy` is always the same as the reverse order." | No. The later call can override the earlier one's value. |
| "Changing zone automatically converts any `LocalDateTime` into the right instant." | `LocalDateTime` carries no zone/offset to identify a unique point in time. |
| "`localizedBy(Locale.FRANCE)` always turns `uuuu-MM-dd` into `dd/MM/uuuu`." | Fixed patterns do not rewrite into regional patterns; use `ofLocalizedDate(...)` for localized styles. |
| "`withLocale` always ignores all Unicode extensions." | Javadoc notes extensions may be used later in text processing, though it does not proactively set chronology/zone/decimal style like `localizedBy`. |
| "You can rely on identical formatted text across all JDKs." | Locale patterns, text, and timezone data can vary across providers and JDK versions. |
| "The Buddhist calendar shifts timestamps forward by 543 years." | It changes the calendar system representing the same date, not the actual instant. |
| "Formatters work only for formatting, unrelated to parsing." | Chronology/numbering/zone also affect string parsing. |
| "You can pass `null` for locale to pick the default." | `localizedBy(null)` is invalid and throws `NullPointerException`. |

## 14. Choosing the right API in your application

**Case A — display month names in a language** without changing calendar/zone:

~~~java
DateTimeFormatter fmt =
        DateTimeFormatter.ofPattern("dd MMMM uuuu")
                .withLocale(Locale.FRANCE);
~~~

Appropriate when you only need French month names while keeping existing overrides.

**Case B — user supplies a BCP 47 tag with calendar, digits, and timezone:**

~~~java
DateTimeFormatter fmt =
        DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm VV")
                .localizedBy(Locale.forLanguageTag(
                        "th-TH-u-ca-buddhist-nu-thai-tz-usnyc"));
~~~

Appropriate when the application **genuinely supports** the specified extensions and wants the formatter to honor them.

**Case C — logs, API payloads, comparison keys** requiring consistent ISO date-times:

~~~java
String value = DateTimeFormatter.ISO_INSTANT.format(
        Instant.parse("2024-01-02T12:34:56Z"));
~~~

Do not apply a user's calendar/language to machine-readable strings. When logging date-times, use ISO/UTC or an agreed system protocol format.

**Case D — UI needs a local short or long date style:**

~~~java
DateTimeFormatter fmt =
        DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
                .localizedBy(Locale.FRANCE);
~~~

Choose a `FormatStyle`-based formatter instead of trying to guess every field order and language with hardcoded patterns.

**Case E — must enforce a business-required zone even if locale contains `tz`:**

~~~java
DateTimeFormatter fmt =
        DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm VV")
                .localizedBy(requestedLocale)
                .withZone(ZoneId.of("UTC"));
~~~

Call `withZone` after `localizedBy` to establish the final precedence clearly.

## 15. Self-check exercises

### Exercise 1 — Reading tag structure

Which keys are present in `th-TH-u-ca-buddhist-nu-thai-tz-usnyc`?

**Answer:** `ca=buddhist` requests the Buddhist calendar, `nu=thai` requests the Thai numbering system, and `tz=usnyc` requests the New York time zone. Language remains `th`, base region remains `TH`.

### Exercise 2 — Difference between `withLocale` and `localizedBy`

Given a base formatter with ISO chronology and UTC zone, and a locale tag with `ca=buddhist`, `nu=thai`, `tz=usnyc`. Which method proactively applies those extensions to chronology, decimal style, and zone?

**Answer:** `localizedBy(locale)`. `withLocale(locale)` stores the locale for text/pattern lookup and does not proactively set those three properties from extensions under its own contract.

### Exercise 3 — Override order

~~~java
var ny = Locale.forLanguageTag("en-US-u-tz-usnyc");

var f1 = DateTimeFormatter.ISO_DATE_TIME
        .localizedBy(ny)
        .withZone(ZoneId.of("UTC"));

var f2 = DateTimeFormatter.ISO_DATE_TIME
        .withZone(ZoneId.of("UTC"))
        .localizedBy(ny);
~~~

What is `getZone()` on each formatter on a JDK supporting `tz=usnyc`?

**Answer:** `f1` uses `UTC`; `f2` uses `America/New_York`. The final step overrides the zone.

### Exercise 4 — `LocalDate` and two calendars

What year can `LocalDate.of(2024,1,2)` formatted with `uuuu-MM-dd` and `u-ca-buddhist` produce?

**Answer:** `2567` in the Thai Buddhist calendar for the same ISO date 2024-01-02. This changes the calendar representation, not the instant.

### Exercise 5 — Thai digits

If `getDecimalStyle().getZeroDigit()` returns the character `๐`, what is the corresponding Unicode code point?

**Answer:** `U+0E50`; that is the Thai digit zero. It is not the Latin digit `0`, which has code point `U+0030`.

### Exercise 6 — Parsing a non-ISO calendar

A formatter localized with `ca=buddhist` and `nu=thai` prints `๒๕๖๗-๐๑-๐๒`. When calling `LocalDate.parse(text, formatter)`, what is the equivalent ISO date?

**Answer:** `2024-01-02` in the example. The formatter parses per its chronology, and `LocalDate` represents the equivalent date in the ISO system.

### Exercise 7 — Explicit patterns vs. localized styles

You use `ofPattern("uuuu-MM-dd")` and call `localizedBy(Locale.FRANCE)`. Is the pattern guaranteed to change to `dd/MM/uuuu`?

**Answer:** No. `ofPattern` formats according to the specified pattern. If you want regional field order/style, use `ofLocalizedDate(FormatStyle...)` with the appropriate locale.

### Exercise 8 — What is safe in multithreaded environments?

Can a single `DateTimeFormatter` created via `localizedBy` be shared across multiple threads?

**Answer:** Yes, `DateTimeFormatter` is immutable and thread-safe. However, you must ensure each request picks the formatter configured for its own locale and never mutates the JVM-wide default locale.

## 16. Conclusion

- **`DateTimeFormatter.localizedBy(Locale)` was introduced in Java 10 and remains current.**
- It does more than store a locale: it can **apply `ca`, `nu`, `rg`, `tz`** to select chronology, numbering/decimal style, and zone per the API contract.
- **`withLocale` differs from `localizedBy`**: `withLocale` does not proactively convert Unicode extensions into formatter overrides, even though extensions may still participate in text processing.
- **Chaining order matters**: calling `withZone`/`withChronology`/`withDecimalStyle` after `localizedBy` can overwrite settings just applied by the locale, and vice versa.
- **Calendar, numbering system, and time zone are distinct dimensions**. Changing presentation does not alter the underlying instant.
- When parsing/formatting, be clear on **whether input date-times represent an instant or only a local date-time**, whether patterns contain enough fields, and whether output is for localized UI or ISO data exchange.
- `DateTimeFormatter` is immutable and safe to share across threads once configured; calling `localizedBy` never mutates the original formatter.

### Official documentation

1. [Java SE 26 — DateTimeFormatter.localizedBy(Locale)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html#localizedBy(java.util.Locale)) — behavior, `ca/nu/rg/tz`, precedence, differences from `withLocale`, `Since: 10`.
2. [Java SE 26 — DateTimeFormatter.withLocale(Locale)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html#withLocale(java.util.Locale)) — locale for text/pattern lookup, extensions, and immutable formatter.
3. [Java SE 26 — DateTimeFormatter, Predefined/Localized Formatters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html) — patterns, `FormatStyle`, parse/format, thread safety.
4. [Java SE 26 — Locale and Unicode locale extensions](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html) — BCP 47, `getUnicodeLocaleType`, `Locale.Builder`.
5. [Java SE 26 — DecimalStyle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DecimalStyle.html) — zero digit, signs, and localized numeric characters.
6. [Java SE 26 — ThaiBuddhistChronology](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/ThaiBuddhistChronology.html) — Thai Buddhist calendar system.
7. [OpenJDK JEP 314 — Additional Unicode Language-Tag Extensions](https://openjdk.org/jeps/314) — expanded handling of Unicode language-tag extensions in Java 10.
