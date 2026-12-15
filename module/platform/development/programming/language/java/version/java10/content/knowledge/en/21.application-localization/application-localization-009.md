# Combining the `ca`, `nu`, `rg`, and `tz` keys in Java Locale

*Topic: Java 10 — Locale in applications. Content focuses on using the Unicode locale extensions `ca`, `nu`, `rg`, and `tz` **together**, how they affect modern formatters, precedence order, support limits, testing, and common mistakes. Examples are compiled with Java 17 and use only APIs still applicable on current JDKs.*

## 1. Problem: a single Locale can carry multiple distinct preferences

Suppose a user wants:

- Day/month names in **English**, rather than switching the UI language.
- Dates displayed in the **Thai Buddhist calendar**.
- Digits displayed in the **Arabic-Indic numbering system**.
- Certain **UK (GB) regional conventions** even though the base locale is `en-US`.
- Timestamps formatted in the **Los Angeles time zone**.

The last four requirements are not a single concept. In Java, we can express them with one **BCP 47 language tag containing Unicode locale extensions**:

~~~text
en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax
~~~

Creating the object:

~~~java
Locale options = Locale.forLanguageTag(
        "en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax");
~~~

In this tag:

| Component | Meaning | Example |
| --- | --- | --- |
| `en` | Base language | English |
| `US` | Base region of Locale | United States |
| `u` | Starts the Unicode locale extension group | `-u-` |
| `ca-buddhist` | Calendar type | Buddhist calendar |
| `nu-arab` | Numbering system | Arabic-Indic digits |
| `rg-gbzzzz` | Region override | Use GB regional conventions in supporting APIs |
| `tz-uslax` | Time-zone type | Unicode identifier corresponding to the Los Angeles region |

This is **one Locale**, yet each key serves a different function. Not all four keys modify the same value, and not every Java API uses all four.

**Principle:** A Locale is both metadata and a **request to i18n services**. Storing a key in a tag does not automatically guarantee every formatter understands and applies that key.

## 2. Java 10 context and current scope

Java supported BCP 47 and Unicode locale extensions before Java 10. Two foundational keys:

- `ca` — calendar type.
- `nu` — numbering system.

were already supported in internationalization APIs prior to Java 10. **JEP 314, released with Java 10**, expanded support for additional keys:

- `cu` — currency type.
- `fw` — first day of week.
- `rg` — region override.
- `tz` — time zone.

This lesson focuses on **combining `ca`, `nu`, `rg`, and `tz`**: two pre-existing keys combined with two extensions whose support expanded in Java 10.

An especially important API is:

~~~java
DateTimeFormatter.localizedBy(Locale locale)
~~~

Introduced in **Java 10**, this method applies the locale along with supported extensions to update relevant settings such as **chronology**, **numbering/decimal style**, **region**, and **time zone**—unlike `withLocale(locale)`, which primarily sets the locale for localized text and patterns.

Core APIs such as `Locale.forLanguageTag`, `Locale.Builder`, `DateTimeFormatter.localizedBy`, `WeekFields.of`, `Currency.getInstance`, `NumberFormat`, `Chronology`, and `ZoneId` remain useful on Java 17+; this is not a lesson about deprecated APIs.

## 3. Rules for expressing Unicode locale extensions

### 3.1. The `-u-` marker and key–type pairs

General format:

~~~text
language[-Script][-REGION]-u-key-type[-key-type...]
~~~

Examples:

~~~text
en-US-u-ca-buddhist
en-US-u-nu-arab
en-US-u-rg-gbzzzz
en-US-u-tz-uslax
en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax
~~~

In this group, `ca`, `nu`, `rg`, and `tz` are two-letter keys; what follows is the corresponding type.

- Do not construct strings like `ca=buddhist,nu=arab` and pass them to `Locale.forLanguageTag` expecting BCP 47 parsing.
- Do not invent nonexistent types and expect formatters to carry out your intended meaning.
- Do not mix up `rg-gbzzzz` and `rg-gb`: region override requires the specified type form for the corresponding region.
- Do not write `tz-America/Los_Angeles` in a language tag: slashes and raw IANA names **are not** valid Unicode `tz` types. The valid form here uses `tz-uslax`.

You can use `Locale.forLanguageTag` to parse a normalized tag:

~~~java
Locale locale = Locale.forLanguageTag(
        "en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax");

System.out.println(locale.toLanguageTag());
// en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax
~~~

`toLanguageTag()` output can **canonicalize the ordering or casing** of tag components; when comparing locales, use `Locale.equals` or semantic values rather than relying on the original typed key order.

### 3.2. Reading each parsed key

~~~java
System.out.println(locale.getUnicodeLocaleType("ca")); // buddhist
System.out.println(locale.getUnicodeLocaleType("nu")); // arab
System.out.println(locale.getUnicodeLocaleType("rg")); // gbzzzz
System.out.println(locale.getUnicodeLocaleType("tz")); // uslax
~~~

`getUnicodeLocaleType(key)` returns the stored type for that key, or `null` if absent. **Reading a type does not mean a formatter supports that type.** The application must verify target APIs and which calendar/numbering/time-zone types are actually supported.

### 3.3. Building with `Locale.Builder`

When constructing dynamically from validated configuration choices:

~~~java
Locale options = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("ca", "buddhist")
        .setUnicodeLocaleKeyword("nu", "arab")
        .setUnicodeLocaleKeyword("rg", "gbzzzz")
        .setUnicodeLocaleKeyword("tz", "uslax")
        .build();
~~~

`Locale.Builder` checks **syntax** far better than arbitrary string concatenation, but it **is not a registry confirming every type is supported by all providers**. If an application accepts user options from an API, it still needs an allowlist of valid product values.

### 3.4. No need to alter the JVM default Locale

~~~java
// Recommended:
var formatter = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.SHORT)
        .localizedBy(options);
~~~

Never call `Locale.setDefault(...)` per request to change `ca`/`nu`/`rg`/`tz` for the current user: the default locale is **process-wide** state and easily causes cross-request conflicts. Passing `Locale` as a parameter or into an immutable formatter is clearer and safer.

## 4. `ca` — calendar type is a calendar rule, not a time zone

### 4.1. Meaning

`ca` (*calendar*) specifies the calendar system, e.g.:

~~~text
en-US-u-ca-buddhist
en-US-u-ca-japanese
en-US-u-ca-gregory
~~~

- `buddhist`: Thai Buddhist calendar system.
- `japanese`: Japanese calendar with eras.
- `gregory`: Gregorian calendar, typically aligning with ISO chronology in `java.time`.

This does not mean every CLDR calendar name has a `Chronology` implementation in the JDK. Check which chronologies your runtime/version supports; `java.time.chrono.Chronology` and individual chronologies have their own contracts.

In the verified example:

~~~java
Locale calendarLocale =
        Locale.forLanguageTag("en-US-u-ca-buddhist");

var formatter = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.LONG)
        .localizedBy(calendarLocale);

System.out.println(formatter.getChronology().getId());
// ThaiBuddhist
~~~

`DateTimeFormatter.localizedBy` combines the locale and calendar extension to produce a formatter using `ThaiBuddhistChronology` where appropriate. `getChronology()` reports the formatter's chronology override.

### 4.2. Converting the same actual date to another chronology

Example for the same ISO date:

~~~java
LocalDate iso = LocalDate.of(2026, 11, 7);

var buddhistChronology = formatter.getChronology();
var buddhistDate = buddhistChronology.date(iso);

System.out.println(iso.getYear()); // 2026
System.out.println(buddhistDate.get(ChronoField.YEAR)); // 2569
~~~

This snippet uses `LocalDate`, `ChronoField`, and the `localizedBy` formatter from the previous example. **Both represent the same day on the timeline**, belonging to two calendar systems with different year numbers.

**Critical mistake:** Do not call `ThaiBuddhistChronology.date(2026,11,7)` thinking it "converts ISO 2026 to Buddhist." The integer year/month/day overload interprets **2026 as a year in that target chronology**. To convert the same ISO date, use `chronology.date(isoDate)` or convert via epoch day / temporal accessor.

### 4.3. `ca` does not select a time zone

`ca=buddhist` can change how years/calendars render, yet it never sets a time zone. When displaying **an `Instant`**, specify the zone separately via `ZoneId` or a `tz` extension when supported by the API. Calendar and time zone are two distinct dimensions.

## 5. `nu` — numbering system and `DecimalStyle`, without changing mathematical values

### 5.1. Meaning

`nu` (*numbering system*) selects a digit symbol set or number rendering rules in supporting services:

~~~text
en-US-u-nu-latn
en-US-u-nu-arab
en-US-u-nu-thai
~~~

- `latn` typically denotes Latin digits `0–9`.
- `arab` denotes Arabic-Indic digits.
- `thai` may be supported by services as the Thai numbering system.

In Java, `DateTimeFormatter` uses `DecimalStyle` for numeric digits and separators where appropriate. Example:

~~~java
Locale digitsLocale = Locale.forLanguageTag("en-US-u-nu-arab");

var formatter = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.SHORT)
        .localizedBy(digitsLocale);

char zero = formatter.getDecimalStyle().getZeroDigit();

System.out.println(Integer.toHexString(zero)); // 660
~~~

`0x0660` is the Unicode code point for Arabic-Indic Digit Zero (`U+0660`). An appropriate `nu` causes numeric parts of formatted date strings to use the matching digit set on supporting runtimes.

### 5.2. Numeric values stay unchanged

~~~java
String formatted = NumberFormat
        .getNumberInstance(digitsLocale)
        .format(1234.5);
~~~

Java's numeric data remains the value `1234.5`. Only presentation (digit glyphs and possibly separators) changes. For protocol numbers or machine-readable storage fields, do not substitute localized strings for raw numeric values.

On the tested JDK, the first digit of the `NumberFormat` string with `en-US-u-nu-arab` has code point `U+0661`, distinct from `U+0031` for Latin digit `1`.

### 5.3. Do not confuse digits with language

`en-US-u-nu-arab` still has:

~~~java
locale.getLanguage(); // "en"
locale.getCountry();  // "US"
~~~

An application can display day/month names in English while digits are Arabic-Indic. `nu` does not translate arbitrary text content into Arabic.

**Proper testing:** inspect `getDecimalStyle().getZeroDigit()`, Unicode code points, or official locale data; do not rely solely on screenshots, as fonts can render glyphs differently.

## 6. `rg` — regional convention override without changing the Country field

### 6.1. Semantics

`rg` is **region override**. It instructs supporting APIs to draw cultural/formatting conventions from a region other than the Locale's base region.

Example:

~~~java
Locale regionOverride =
        Locale.forLanguageTag("en-US-u-rg-gbzzzz");

System.out.println(regionOverride.getLanguage()); // en
System.out.println(regionOverride.getCountry());  // US
~~~

The two base fields **remain `en` and `US`**. Yet services supporting `rg` can apply **GB conventions** for specified aspects.

In testing:

~~~java
System.out.println(
        Currency.getInstance(regionOverride).getCurrencyCode());
// GBP
~~~

Here `Currency.getInstance(locale)` uses the region override to look up the default currency code for GB, even though `getCountry()` still returns `US`.

**Do not confuse:** this is not a USD-to-GBP exchange-rate conversion. In real transactions, the currency code must come from business data or an explicit user-confirmed choice, never inferred as a settlement value from locale alone.

### 6.2. Region override also affects week rules

~~~java
Locale base = Locale.forLanguageTag("en-US");
Locale withRegion = Locale.forLanguageTag("en-US-u-rg-gbzzzz");

System.out.println(WeekFields.of(base).getFirstDayOfWeek());
// SUNDAY on tested JDK

System.out.println(WeekFields.of(withRegion).getFirstDayOfWeek());
// MONDAY on tested JDK
~~~

Note, however, that `WeekFields` also has a dedicated Unicode key `fw` for first day of the week. If both `rg` and `fw` appear, check the service's precedence rules; do not assume one key always overrides every other choice.

In this lesson, we combine the four keys `ca`, `nu`, `rg`, and `tz`, so the example uses region override without adding `fw` to keep interactions clear to observe.

### 6.3. `rg` does not identify physical location

Locale `en-US-u-rg-gbzzzz` **does not** indicate the user is located in the UK, subject to UK tax law, or has a UK shipping address. It is solely a locale formatting preference.

Never use `rg` in place of geographic location, residency status, legal jurisdiction, tax region, or authorization state. Those fields require verified sources of truth.

## 7. `tz` — Unicode time-zone code, not directly an IANA `ZoneId`

### 7.1. Representation

~~~text
en-US-u-tz-uslax
~~~

`uslax` is a **Unicode time-zone type** in a language tag; on supporting JDKs, it corresponds to time zone **America/Los_Angeles**.

Do not write:

~~~text
en-US-u-tz-America/Los_Angeles
~~~

That is not a proper BCP 47 Unicode locale extension. In standard Java time-handling code, you can and usually should use directly:

~~~java
ZoneId zone = ZoneId.of("America/Los_Angeles");
~~~

Meanwhile, `tz` is suitable when receiving **i18n preferences encoded in a Locale** that a supporting service can apply.

### 7.2. Effect when using `localizedBy`

~~~java
Locale timeLocale =
        Locale.forLanguageTag("en-US-u-tz-uslax");

var formatter = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.SHORT)
        .localizedBy(timeLocale);

System.out.println(formatter.getZone());
// America/Los_Angeles on tested JDK
~~~

The time zone affects the **local clock time displayed for an instant**. It does not alter the stored `Instant` itself.

For instance, `Instant.parse("2026-11-07T12:00:00Z")` remains the exact same instant whether formatted in UTC, Los Angeles, or Vietnam. Different dates/times may be displayed after zone conversion.

### 7.3. `tz` does not change the JVM-wide default `TimeZone`

Merely because a Locale contains `tz=uslax` does not mean the JVM, other threads, database connections, or the entire program automatically switch their default time zone to Los Angeles. The formatter applies the extension only in APIs that actually support it.

When storing transactions, appointments, or timestamps, store an `Instant` or appropriate temporal type plus a separate `ZoneId` when local time must be determined. Never infer a zone solely from `Locale.getCountry()`: a single country can span multiple time zones.

## 8. Combining all four keys on one Locale

Consider:

~~~java
Locale options = Locale.forLanguageTag(
        "en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax");
~~~

Expectations in supporting APIs:

| Component | Choice | Specific effect |
| --- | --- | --- |
| Language | `en` | Localized month/day names and labels can use English |
| Base region | `US` | Still returned by `getCountry()` |
| `ca=buddhist` | Buddhist calendar | `DateTimeFormatter.localizedBy` uses Buddhist chronology |
| `nu=arab` | Arabic-Indic digits | `DecimalStyle`/`NumberFormat` use Arabic-Indic digits |
| `rg=gbzzzz` | GB regional conventions | Services supporting region overrides can use GB, e.g., `Currency`/`WeekFields` |
| `tz=uslax` | Los Angeles | Supporting formatters select zone `America/Los_Angeles` |

Core insight: they change **different presentation layers**.

- Calendar determines year numbering/structure when rendering dates.
- Numbering system determines how digits are written.
- Region override guides locale data for certain regional conventions.
- Time zone determines how an instant maps to local date/time.
- Base locale language continues serving relevant linguistic content without switching languages automatically.

### 8.1. Precedence order when `ca` or `nu` coexists with `rg`

The `DateTimeFormatter.localizedBy` Javadoc specifies clear rules:

- If **both `ca` and `rg`** are specified, chronology from **`ca` takes precedence** over any chronology implicitly inferred from `rg`.
- If **both `nu` and `rg`** are specified, numbering system from **`nu` takes precedence** over any numbering system implicitly inferred from `rg`.

Therefore, `rg=gbzzzz` does not erase explicit choices `ca=buddhist` and `nu=arab`. Experiments confirm chronology remains `ThaiBuddhist` and zero digit is `U+0660`.

This **does not** mean `ca` or `nu` dominates **all** other aspects. Each takes precedence within the scope where that key applies. `rg` can still affect `Currency`, week rules, and regional formatting; `tz` still sets zone when supported.

### 8.2. Easy-to-follow processing model

~~~text
Base locale: en-US
  |
  +-- ca=buddhist ------> Chronology: ThaiBuddhist
  |
  +-- nu=arab ----------> DecimalStyle: Arabic-Indic digits
  |
  +-- rg=gbzzzz --------> GB regional conventions in supporting APIs
  |
  +-- tz=uslax ---------> Zone: America/Los_Angeles
  |
  v
DateTimeFormatter.localizedBy(options)
  |
  +-- formatter chronology/decimal style/zone selected
  +-- formats the same Instant under those conventions
~~~

This diagram illustrates **responsibilities**, not a guarantee of internal JVM execution ordering.

## 9. How does `withLocale` differ from `localizedBy`?

This is a common pitfall when combining multiple keys.

### 9.1. `withLocale(locale)`

~~~java
var template = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.LONG)
        .withZone(ZoneId.of("UTC"));

var byLocale = template.withLocale(options);
~~~

`withLocale` creates a new formatter with the locale for localized text/pattern lookups. It **does not automatically apply all `ca`/`nu`/`tz` as chronology/decimalStyle/zone overrides**.

In the verified example:

~~~text
withLocale chronology = ISO
withLocale zone = UTC
withLocale zero digit = U+30
~~~

Do not claim `withLocale` completely "ignores Unicode extensions": documentation notes extensions may still be used when looking up text/localized patterns. However, it **does not perform the corresponding chronology, zone, and decimal-style overrides** that `localizedBy` performs.

### 9.2. `localizedBy(locale)` — API since Java 10

~~~java
var localized = template.localizedBy(options);
~~~

On the tested JDK:

~~~text
localizedBy chronology = ThaiBuddhist
localizedBy zone = America/Los_Angeles
localizedBy zero digit = U+660
~~~

`localizedBy` does more than switch label language. It applies calendar/region/numbering/time-zone choices where supported by the formatter and **can supersede prior settings**.

### 9.3. Original formatter is not mutated

`DateTimeFormatter` is immutable:

~~~java
var original = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.LONG)
        .withZone(ZoneId.of("UTC"));

var changed = original.localizedBy(options);

// original still retains ISO chronology and UTC zone.
// changed can use ThaiBuddhist chronology and Los Angeles zone.
~~~

No locks are needed when reusing immutable `DateTimeFormatter` instances across threads, yet you must never mutate global locale settings per request. Each request selects or caches a formatter for its **exact locale/zone configuration**.

## 10. Call order of `localizedBy` and `withXxx` can change the result

`DateTimeFormatter.localizedBy` can **overwrite** previously configured chronology, numbering, and zone. Hence chaining order matters.

### 10.1. Setting zone first, then applying Locale

~~~java
var formatter = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.SHORT)
        .withZone(ZoneId.of("UTC"))
        .localizedBy(options);

System.out.println(formatter.getZone());
// America/Los_Angeles
~~~

`tz=uslax` is applied in the later `localizedBy` step and replaces the zone.

### 10.2. Applying Locale first, then setting an explicit zone

~~~java
var formatter = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.SHORT)
        .localizedBy(options)
        .withZone(ZoneId.of("UTC"));

System.out.println(formatter.getZone()); // UTC
~~~

Now `withZone(UTC)` is called **last**, determining the formatter's final zone.

This matters when a user's locale includes `tz`, yet business rules mandate **formatting all report data in UTC**: apply the explicit zone deliberately and test call ordering.

### 10.3. Same for chronology

~~~java
var isoFormatter = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.SHORT)
        .localizedBy(options)
        .withChronology(IsoChronology.INSTANCE);
~~~

The trailing `withChronology(IsoChronology.INSTANCE)` overwrites the chronology chosen from `ca=buddhist`; `getChronology().getId()` returns `ISO`.

Do not call `localizedBy` after other overrides assuming those earlier overrides will always win. Establish a clear rule: determine the **final source of authority** for calendar, digits, and time zone, then chain formatter configuration intentionally.

## 11. Complete Java 17+ program with verified output

The following program uses **one tag containing `ca`, `nu`, `rg`, `tz` simultaneously**, inspects each dimension via meaningful APIs, compares `withLocale` vs. `localizedBy`, tests override precedence, and uses the same ISO date to obtain the Buddhist calendar year.

~~~java
// File: LocaleExtensionCombinationDemo.java
import java.text.NumberFormat;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.chrono.IsoChronology;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.time.temporal.ChronoField;
import java.time.temporal.WeekFields;
import java.util.Currency;
import java.util.Locale;

public class LocaleExtensionCombinationDemo {
    public static void main(String[] args) {
        Locale base = Locale.forLanguageTag("en-US");
        Locale options = Locale.forLanguageTag(
                "en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax");

        System.out.println("tag = " + options.toLanguageTag());
        System.out.println("language = " + options.getLanguage());
        System.out.println("country = " + options.getCountry());
        for (String key : new String[] {"ca", "nu", "rg", "tz"}) {
            System.out.println(key + " = " + options.getUnicodeLocaleType(key));
        }

        System.out.println("base currency = "
                + Currency.getInstance(base).getCurrencyCode());
        System.out.println("region-override currency = "
                + Currency.getInstance(options).getCurrencyCode());
        System.out.println("base first day = "
                + WeekFields.of(base).getFirstDayOfWeek());
        System.out.println("override first day = "
                + WeekFields.of(options).getFirstDayOfWeek());

        var template = DateTimeFormatter
                .ofLocalizedDateTime(FormatStyle.LONG)
                .withZone(ZoneId.of("UTC"));
        var byLocale = template.withLocale(options);
        var localized = template.localizedBy(options);

        System.out.println("withLocale chronology = "
                + byLocale.getChronology().getId());
        System.out.println("withLocale zone = " + byLocale.getZone());
        System.out.println("withLocale zero digit = U+"
                + Integer.toHexString(byLocale.getDecimalStyle().getZeroDigit()));
        System.out.println("localizedBy chronology = "
                + localized.getChronology().getId());
        System.out.println("localizedBy zone = " + localized.getZone());
        System.out.println("localizedBy zero digit = U+"
                + Integer.toHexString(localized.getDecimalStyle().getZeroDigit()));
        System.out.println("original chronology = "
                + template.getChronology().getId());
        System.out.println("original zone = " + template.getZone());

        String number = NumberFormat.getNumberInstance(options).format(1234.5);
        System.out.println("number first digit = U+"
                + Integer.toHexString(number.codePointAt(0)));

        var date = LocalDate.of(2026, 11, 7);
        System.out.println("ISO year = " + date.getYear());
        System.out.println("Buddhist same date year = "
                + localized.getChronology().date(date).get(ChronoField.YEAR));

        var instantFormatter = DateTimeFormatter
                .ofLocalizedDateTime(FormatStyle.SHORT)
                .localizedBy(options);
        System.out.println("instant formatter zone = "
                + instantFormatter.getZone());
        System.out.println("instant has formatted digits = "
                + instantFormatter.format(Instant.parse("2026-11-07T12:00:00Z"))
                        .codePoints().anyMatch(Character::isDigit));

        System.out.println("localized then explicit zone = "
                + localized.withZone(ZoneId.of("UTC")).getZone());
        System.out.println("localized then explicit chronology = "
                + localized.withChronology(IsoChronology.INSTANCE)
                        .getChronology().getId());
        System.out.println("explicit zone then localized = "
                + template.localizedBy(options).getZone());

        var built = new Locale.Builder()
                .setLanguage("en")
                .setRegion("US")
                .setUnicodeLocaleKeyword("ca", "buddhist")
                .setUnicodeLocaleKeyword("nu", "arab")
                .setUnicodeLocaleKeyword("rg", "gbzzzz")
                .setUnicodeLocaleKeyword("tz", "uslax")
                .build();

        System.out.println("builder equals parsed = " + built.equals(options));
        System.out.println("base unchanged = " + base.toLanguageTag());
    }
}
~~~

Run on JDK 17 or later:

~~~bash
javac --release 17 LocaleExtensionCombinationDemo.java
java LocaleExtensionCombinationDemo
~~~

**Stdout verified on JDK 24**:

~~~text
tag = en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax
language = en
country = US
ca = buddhist
nu = arab
rg = gbzzzz
tz = uslax
base currency = USD
region-override currency = GBP
base first day = SUNDAY
override first day = MONDAY
withLocale chronology = ISO
withLocale zone = UTC
withLocale zero digit = U+30
localizedBy chronology = ThaiBuddhist
localizedBy zone = America/Los_Angeles
localizedBy zero digit = U+660
original chronology = ISO
original zone = UTC
number first digit = U+661
ISO year = 2026
Buddhist same date year = 2569
instant formatter zone = America/Los_Angeles
instant has formatted digits = true
localized then explicit zone = UTC
localized then explicit chronology = ISO
explicit zone then localized = America/Los_Angeles
builder equals parsed = true
base unchanged = en-US
~~~

### 11.1. Detailed analysis

**Block 1 — Tag parsing:** `getLanguage` is `en`, `getCountry` is `US`, and `getUnicodeLocaleType` reads all four types properly. Extensions do not mutate the base language/country fields.

**Block 2 — Region override:** `Currency.getInstance(base)` picks USD; `Currency.getInstance(options)` picks GBP due to `rg=gbzzzz` on the tested JDK. Similarly, `WeekFields` picks Monday for GB while base US is Sunday. These observations confirm `rg` takes effect **alongside the other keys**.

**Block 3 — Locale and chronology:** `withLocale(options)` keeps the chronology/zone/decimal style already configured on the template, whereas `localizedBy(options)` applies Buddhist, Los Angeles, and Arabic-Indic digits. `original chronology`/`original zone` confirm the original formatter was not mutated.

**Block 4 — Digits:** `number first digit = U+661` is the code point for Arabic-Indic Digit One (`U+0661`) in the `NumberFormat` string. `localizedBy zero digit = U+660` is Arabic-Indic Digit Zero. Avoiding direct printing of varying digit glyphs prevents console font dependencies.

**Block 5 — Calendar:** an ISO `LocalDate` has year 2026, yet converting **the same date** to Buddhist chronology gives year 2569. Those are **two representations of the same day**, not unconditional addition of 543 to input data across all calendars.

**Block 6 — Zone:** `localizedBy` picks the Los Angeles zone. The program formats a real `Instant` and only checks that digits exist in output, avoiding tying documentation to a specific localized date/time pattern that can change across locale datasets.

**Block 7 — Override order:** calling `withZone(UTC)` or `withChronology(ISO)` after `localizedBy` changes that single setting. When `localizedBy` comes after `withZone`, `tz=uslax` re-applies the LA zone.

**Block 8 — Builder:** both construction approaches represent the exact same locale. The program does not alter JVM defaults and assigns no locale values to shared state.

### 11.2. Limits of stdout

Results were verified on JDK 24 with matching locale data; chronology IDs, zone IDs, and code points are concrete observations. A minimal custom runtime image, different locale provider settings, or an updated CLDR dataset may alter **display details**. In production, test against the actual runtime your system deploys; never freeze full localized strings as permanent protocol contracts.

## 12. `rg`, `ca`, `nu`, and `tz` do not replace dedicated business data

Three layers must be kept clearly separate:

| Data | Purpose | Do not confuse with |
| --- | --- | --- |
| `Locale` with Unicode extensions | Display conventions and i18n preferences | Citizenship, physical location, access rights |
| `ZoneId`/`Instant` | Exact point-in-time semantics | Country name or UI language |
| `Currency`/amount | Transaction currency and monetary value | `rg` or `cu` used only for display defaults |
| `Chronology`/`LocalDate` | Calendar system and calendar date | Concrete timestamp when lacking a time zone |
| `NumberFormat`/`DecimalStyle` | Numeric formatting rules | Java numeric value or JSON number format |

Suppose a user chooses Buddhist calendar display, Arabic-Indic digits, and GB region override; their transaction can still have:

~~~text
amount = 100.00
currency = USD
instant = 2026-11-07T12:00:00Z
business time zone = Asia/Ho_Chi_Minh
~~~

These fields do not automatically change simply because the display form carries `en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax`. If the system uses `tz=uslax` to **display** a report, that is a presentation choice. Changing the business time zone of an appointment requires an explicit policy, not inference from Locale syntax.

### 12.1. Do not use calendar type to store canonical dates

An application can store dates as ISO `LocalDate` or a calendar-specific date model as required, and convert to another calendar **on display**. Never write a localized Buddhist date string into a field where another parser expects ISO-8601.

When transmitting timestamps between services, use `Instant` or a standard time format with an explicit zone/offset. Formatting by `ca/nu/tz` serves end users, not a replacement protocol for canonical time data.

### 12.2. Do not let `nu` alter machine-to-machine numeric representation

A numeric string with Arabic-Indic digits is not necessarily accepted by JSON, CSV, or internal protocol parsers. If an API requires JSON numbers, use a standard serializer; reserve `NumberFormat` for UIs and human-readable reports.

### 12.3. Do not use `rg` to verify legal jurisdiction

`rg=gbzzzz` is **a formatter's regional rule**. It does not prove a user resides in GB, owes GB taxes, or is authorized to view region-restricted content. Use verified legal/authentication data sources rather than treating locale as an authorization condition.

## 13. Checking support: valid parsing differs from effective extension application

`Locale` construction/parsing methods preserve keys/types in language tags, yet:

- A calendar type may lack a matching chronology in the Java runtime.
- A numbering system type may not be understood by a formatter/provider.
- A region override may not be consulted by a given API for rule selection.
- A Unicode time-zone type may not map to a zone supported by the runtime.
- Month names, regional rules, and date/time patterns can vary by provider.

Therefore, **inspect the actual properties applied to the formatter**:

~~~java
var formatter = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.SHORT)
        .localizedBy(options);

var chronology = formatter.getChronology();
var digits = formatter.getDecimalStyle().getZeroDigit();
var zone = formatter.getZone();
~~~

Do not merely check:

~~~java
options.getUnicodeLocaleType("ca") != null
~~~

That expression proves only that the key was stored, **not** that the chronology was selected.

In systems with strict constraints, check at application configuration time:

~~~java
if (!"ThaiBuddhist".equals(chronology.getId())) {
    throw new IllegalStateException("Required chronology unavailable");
}
~~~

This snippet illustrates a policy **when the system specifically requires the Buddhist calendar**; if policy permits fallback, select an explicit fallback and report appropriately instead of throwing. Never assume all locales are supported identically.

## 14. Related APIs and each API's responsibility

| API | Primary role | Relevant keys in this context |
| --- | --- | --- |
| `Locale.forLanguageTag` | Parses language tags/Unicode extensions | Stores `ca`, `nu`, `rg`, `tz` |
| `Locale.getUnicodeLocaleType` | Reads a key's type | Any Unicode key present in the tag |
| `Locale.Builder.setUnicodeLocaleKeyword` | Constructs structured tags | Passed keys |
| `DateTimeFormatter.localizedBy` | Applies localization and matching overrides | `ca`, `nu`, `rg`, `tz` |
| `DateTimeFormatter.withLocale` | Sets locale used for text/patterns | Does not fully apply chronology/zone/decimal style overrides |
| `DateTimeFormatter.withChronology` | Selects explicit chronology | Can overwrite `ca` result if called after |
| `DateTimeFormatter.withDecimalStyle` | Selects explicit decimal symbols | Can overwrite `nu` result if called after |
| `DateTimeFormatter.withZone` | Selects explicit `ZoneId` | Can overwrite `tz` result if called after |
| `NumberFormat.getNumberInstance(locale)` | Formats numbers per locale | `nu` and `rg` when supported |
| `DecimalStyle.of(locale)` | Numeric symbols for `java.time` formatters | `nu` and `rg` when supported |
| `Currency.getInstance(locale)` | Default currency code per locale | `rg` (and `cu` key if present) |
| `WeekFields.of(locale)` | Week rules | `rg` (and `fw` key if present) |
| `Chronology.ofLocale(locale)` | Looks up supported chronology | `ca` when matching chronology is supported |
| `ZoneId.of(...)` | Selects explicit IANA `ZoneId` | Does not require Unicode `tz` |

**Not every method applies every key.** JEP 314 lists the exact APIs extended for each key. Using an unlisted API does not imply it understands all Unicode locale extensions.

### 14.1. Focusing on modern `java.time`

This lesson uses `java.time` because `Instant`, `LocalDate`, `ZoneId`, `Chronology`, and `DateTimeFormatter` cleanly separate instant, calendar date, time zone, and display. The i18n APIs `java.text` and `java.util.Currency` remain useful in their domains, but avoid legacy date/time types from older examples when `java.time` serves modern needs better.

## 15. Designing UIs with multiple preferences

A sample configuration for an application:

~~~java
record PresentationOptions(
        Locale uiLocale,
        Locale dateTimeLocale,
        ZoneId businessZone,
        Currency transactionCurrency
) {
    PresentationOptions {
        Objects.requireNonNull(uiLocale);
        Objects.requireNonNull(dateTimeLocale);
        Objects.requireNonNull(businessZone);
        Objects.requireNonNull(transactionCurrency);
    }
}
~~~

This is an **illustrative snippet** requiring imports for `Locale`, `ZoneId`, `Currency`, `Objects`; place it in an appropriate Java class/file per project layout. Because all components here are suitable value-like objects, a record makes configuration easier to inspect; do not assume a record is deeply immutable for arbitrary mutable fields added later.

Usage:

~~~java
var prefs = new PresentationOptions(
        Locale.forLanguageTag("vi-VN"),
        Locale.forLanguageTag(
                "en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax"),
        ZoneId.of("Asia/Ho_Chi_Minh"),
        Currency.getInstance("USD")
);
~~~

Four fields address **four layers**:

1. `uiLocale=vi-VN` chooses UI resource language. Date-formatter language can still be `en`.
2. `dateTimeLocale` carries extensions for date/digit/region/zone presentation per config.
3. `businessZone` is the dedicated time zone for business calculations/scheduling when required by the enterprise; it may differ from `tz` in the locale.
4. `transactionCurrency` records the actual currency of transaction data; it may differ from the default currency suggested by `rg`.

A clear rule must be decided: **when the presentation locale carries `tz` while `businessZone` holds a different value, which source wins when formatting reports?** If users view times in their locale zone, use `localizedBy`; if the application enforces the business zone, call `withZone(prefs.businessZone())` **after** `localizedBy`. This prevents subtle bugs caused by chaining order.

### 15.1. Never mutate the default `Locale` on servers

Avoid:

~~~java
Locale.setDefault(localeForCurrentUser);
~~~

on each HTTP request. `Locale.setDefault` affects the **entire JVM**, not just one request. Concurrent requests will interfere with one another. Pass locale/zone directly into formatters or obtain them from immutable per-user preferences.

### 15.2. Never use a single locale string as the sole source for everything

You can persist the tag `"en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax"` to remember date-time UI preferences. Yet in the domain model, transaction time zone and currency still must be stored explicitly per business needs. One i18n tag does not replace domain data modeling.

## 16. Concurrency, caching, and immutability

`Locale`, `DateTimeFormatter`, and `ZoneId` follow value semantics well suited for sharing once constructed. You do not need to recreate formatters inside every loop just to format a single token; you can cache them by **the full configuration key**.

However, cache keys must capture all information that alters output:

- Base locale language and region.
- `ca`, `nu`, `rg`, and `tz` extensions.
- `DateTimeFormatter` style or pattern.
- Any `withZone`/`withChronology`/`withDecimalStyle` overrides applied last.
- Other business policies if applicable.

**Do not share a cache entry** between `en-US` and `en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax` just because `getLanguage()` is `en` for both. The two formatters can produce different chronologies, digit symbols, region patterns, and time zones.

If JDK/CLDR data changes on a runtime upgrade, presentation results may change; never store formatted snapshots in a database as canonical protocol values when the system needs stable computation or re-parsing.

## 17. Common pitfalls when combining keys

| Misconception | Correct understanding |
| --- | --- |
| "A locale can hold only one Unicode key." | Multiple keys can be combined after `-u-`. |
| "Having `ca`, `nu`, `rg`, `tz` means every Java API understands all four." | Each API/provider applies relevant keys per contract. |
| "`ca=buddhist` modifies the stored `Instant`." | No; it changes date representation in the selected chronology. |
| "ISO date 2026 converts to Buddhist via `date(2026,11,7)`." | Wrong; the integer overload interprets the year in the target chronology. Convert from the same `LocalDate`. |
| "`nu=arab` turns the value `1234.5` into a different number." | No; it changes display glyphs without altering mathematical value. |
| "`rg=gbzzzz` makes `getCountry()` return `GB`." | No; base country remains `US`. |
| "`rg` proves the user is in GB." | No; region override is a locale formatting preference. |
| "`tz=uslax` is an IANA `ZoneId` you can pass straight to `ZoneId.of`." | No; Unicode types and IANA IDs have different naming rules. |
| "Locale selects the exact time zone solely from country." | No; a geographic region can span multiple zones. |
| "`withLocale` and `localizedBy` always behave identically." | No; `localizedBy` applies chronology/decimal style/zone when supported. |
| "Calling `withZone(UTC)` before `localizedBy` guarantees UTC stays final." | `localizedBy` afterward can apply `tz` and replace the zone. |
| "If `rg` is present, `ca` and `nu` are ignored." | The opposite: explicit `ca`/`nu` take precedence in their scopes over implicit values from `rg`. |
| "`Locale.format` numbers return canonical JSON numbers." | Display formatting is neither a JSON serializer nor canonical numeric representation. |
| "Creating a Locale with a syntactically valid tag guarantees extensions take effect." | You must verify service/provider support and effective values. |
| "To have a Vietnamese UI, all formatting locales must be `vi-VN`." | UI language and formatting conventions can be chosen independently. |
| "`DateTimeFormatter` is mutated in place by `localizedBy`." | It is immutable; methods return another formatter. |
| "A Formatter can be cached by `getLanguage()` alone." | Wrong when extensions/region/zone alter formatting. |
| "`tz` changes the JVM-wide default timezone." | No; it applies only in supporting i18n APIs. |
| "Currency obtained from `rg` is the transaction's currency." | It is only a hint/convention; business data determines the actual currency. |

## 18. Exercises with answers

### Exercise 1 — Reading a composite tag

~~~java
Locale loc = Locale.forLanguageTag(
        "en-US-u-ca-buddhist-nu-arab-rg-gbzzzz-tz-uslax");
~~~

**Question:** What are `loc.getLanguage()` and `loc.getCountry()`?

**Answer:** `en` and `US`. The four Unicode extensions are additional metadata and do not modify the two base fields.

### Exercise 2 — Reading a key

~~~java
loc.getUnicodeLocaleType("nu")
~~~

**Answer:** `"arab"`. This is the stored type, not formatted Arabic digits.

### Exercise 3 — Selecting a calendar

~~~java
var formatter = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.LONG)
        .localizedBy(loc);
~~~

**Answer:** On a runtime supporting `ca=buddhist`, `getChronology().getId()` is `ThaiBuddhist`.

### Exercise 4 — Converting the same ISO date

~~~java
LocalDate iso = LocalDate.of(2026, 11, 7);
var buddhist = formatter.getChronology().date(iso);
~~~

**Answer:** In the Thai Buddhist calendar, `buddhist.get(ChronoField.YEAR)` is `2569`. Do not call `date(2026,11,7)` to represent "converting from ISO" because those year parameters are interpreted in the target chronology.

### Exercise 5 — Digits

`getDecimalStyle().getZeroDigit()` returns `U+0660`. Which extension produced this digit?

**Answer:** `nu=arab`. It affects numeric glyphs in supporting formatters without changing language `en`.

### Exercise 6 — Region override

~~~java
Locale loc = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
~~~

**Question:** Is `loc.getCountry()` equal to `GB`?

**Answer:** No, still `US`. However, `Currency.getInstance(loc)` can select GBP based on `rg` on supporting runtimes.

### Exercise 7 — Precedence between `ca` and `rg`

A Locale contains both `ca=buddhist` and `rg=gbzzzz`. Which determines chronology?

**Answer:** `DateTimeFormatter.localizedBy` gives precedence to chronology from explicit `ca` over chronology implicitly derived from `rg`.

### Exercise 8 — Precedence between `nu` and `rg`

A Locale contains both `nu=arab` and `rg=gbzzzz`. Which determines the numbering system?

**Answer:** `localizedBy` gives precedence to the numbering system specified by `nu` within its scope; region override can still affect other regional rules.

### Exercise 9 — Zone

~~~java
Locale loc = Locale.forLanguageTag("en-US-u-tz-uslax");
var f = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.SHORT)
        .localizedBy(loc);
~~~

**Answer:** On the tested JDK, `f.getZone()` is `America/Los_Angeles`. That is the formatter's zone; it does not alter the JVM default time zone.

### Exercise 10 — Chaining order

~~~java
var a = template.withZone(ZoneId.of("UTC")).localizedBy(loc);
var b = template.localizedBy(loc).withZone(ZoneId.of("UTC"));
~~~

With `loc` containing `tz=uslax`, **answer:** `a` can receive the Los Angeles zone, whereas `b` has zone UTC due to the trailing `withZone` call.

### Exercise 11 — `withLocale`

Starting from the same template, why can `withLocale(loc)` and `localizedBy(loc)` behave differently?

**Answer:** `withLocale` primarily stores the locale for text/patterns, whereas `localizedBy` can additionally apply chronology, decimal style, and zone from Unicode extensions. Never treat the two methods as aliases.

### Exercise 12 — Currency

`rg` selects GBP, yet the transaction stores `currency="USD"`. At checkout, may the numeric value automatically be labeled GBP?

**Answer:** No. Currency in a locale is a convention/hint; currency conversion requires transparent business/FX rules and the transaction's real currency data.

### Exercise 13 — Data protocol

An API expects ISO dates, JSON numbers, and UTC instants. Should you send Buddhist/Arabic-numeral formatter output as machine-readable fields?

**Answer:** No, unless the protocol explicitly specifies that format. Keep standard data formats; use extensions only for human-facing display.

### Exercise 14 — Testing across JDKs

A test hardcoded full month-name and time-zone display strings and broke after a CLDR upgrade. How can the test be written better?

**Answer:** Assert chronology, `ZoneId`, digit code points, and business invariants instead of freezing all translated strings. When exact UI snapshots are needed, run tests on a pinned, documented provider/runtime with a snapshot-update policy.

### Exercise 15 — Wrong `tz` type

Passing `en-US-u-tz-America/Los_Angeles` to `Locale.forLanguageTag` expecting the LA zone. Why is this wrong?

**Answer:** Unicode locale types do not use IANA `ZoneId` syntax. Use the specified type such as `uslax`, or keep `ZoneId.of("America/Los_Angeles")` as a separate config field.

### Exercise 16 — Parsed tag but provider does not apply it

`getUnicodeLocaleType("ca")` returns the expected value, yet the formatter lacks the expected chronology. Why?

**Answer:** Tag parsing and runtime support are two separate layers. Check Javadoc, supported `Chronology` instances, formatter kind, locale providers, and fallback behavior. Never assume storing a type forces every formatter to apply it.

## 19. Code review checklist

- [ ] Does the language tag have valid BCP 47 syntax and `-u-` when using Unicode keys?
- [ ] Are base language/region clearly separated from the `rg` region override?
- [ ] Does `ca` correspond to a chronology supported by the JDK?
- [ ] When converting an ISO date to another calendar, is the same-date conversion API used rather than re-entering the old year number?
- [ ] Does `nu` affect the formatter actually used to display numbers/dates?
- [ ] Are digit glyphs verified via `DecimalStyle`/code points rather than visual font inspection alone?
- [ ] Is `rg` used strictly for regional formatting rules, never as verified country or tax data?
- [ ] Does `tz` use a valid Unicode time-zone type, never confused with an IANA ID?
- [ ] Is formatting zone separated from the business time zone of a timestamp?
- [ ] Is `localizedBy` used when `ca`/`nu`/`rg`/`tz` need to be applied, rather than `withLocale` alone?
- [ ] Is the call order of `localizedBy` relative to `withZone`, `withChronology`, and `withDecimalStyle` explicit?
- [ ] If both `ca` and `rg` are present, is `ca` precedence honored per Javadoc?
- [ ] If both `nu` and `rg` are present, is `nu` precedence honored per Javadoc?
- [ ] Are effective values `getChronology`, `getDecimalStyle`, and `getZone` inspected?
- [ ] Are runtime locale provider/CLDR support and fallback checked when unsupported?
- [ ] Is `Locale.setDefault` avoided per HTTP request?
- [ ] Are transaction data such as currency, monetary amount, `Instant`, and business `ZoneId` stored separately?
- [ ] Are localized number/date strings kept out of machine-to-machine API fields expecting standard formats?
- [ ] Is locale never used as proof of geographic location, citizenship, or access permissions?
- [ ] Are all four keys tested together on one Locale, not solely in isolation?
- [ ] Do formatter cache keys include the full Locale/zone/chronology configuration?
- [ ] Are one `Instant` in two zones and one `LocalDate` in two chronologies tested to prevent conversion misconceptions?

## 20. Official documentation still applicable

- [JEP 314 — Additional Unicode Language-Tag Extensions (Java 10)](https://openjdk.org/jeps/314): original specification expanding `cu`, `fw`, `rg`, `tz` and the list of affected APIs. `ca`/`nu` were already supported earlier.
- [Java SE 25 API — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html): details of `localizedBy(Locale)` (Since: 10), `withLocale`, `ca/nu` vs. `rg` precedence, chronology, decimal style, and zone.
- [Java SE 17 API — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html): confirms API availability with `--release 17`, including `localizedBy`.
- [Java SE API — `Locale`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): BCP 47/Unicode locale extensions, `getUnicodeLocaleType`, `forLanguageTag`, and `Locale.Builder`.
- [Java SE API — `NumberFormat`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): `nu`/`rg` support and limits by locale provider.
- [Java SE API — `DecimalStyle`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DecimalStyle.html): digit symbols appropriate for locale/numbering system.
- [Java SE API — `Chronology`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/chrono/Chronology.html): calendar systems, `ofLocale`, and date conversion.
- [Java SE API — `ThaiBuddhistChronology`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/chrono/ThaiBuddhistChronology.html): Buddhist calendar system and year representation.
- [Java SE API — `WeekFields`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/WeekFields.html): week rules and region override.
- [Java SE API — `Currency`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Currency.html): effect of region override on default currency when supported.
- [Java SE API — `ZoneId`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneId.html): IANA time zones and explicit usage when handling instants.
- [Unicode LDML / UTS #35](https://unicode.org/reports/tr35/): definitions of Unicode locale keys/types and how internationalized applications interpret them.
- [BCP 47 — RFC 5646](https://www.rfc-editor.org/rfc/rfc5646.html): language tag rules.

**Summary:** You can combine `ca=buddhist`, `nu=arab`, `rg=gbzzzz`, and `tz=uslax` in a single BCP 47 `Locale`. Java 10 added `DateTimeFormatter.localizedBy(locale)` and expanded support for related extensions so formatters can apply chronology, digits, regional conventions, and zone where appropriate. **Explicit `ca` and `nu` take precedence** in their respective domains over implicit values from `rg`. **The call order of `localizedBy` relative to `withZone`/`withChronology` matters.** A Locale used for presentation never replaces business data such as `Instant`, `ZoneId`, currency code, or physical address.
