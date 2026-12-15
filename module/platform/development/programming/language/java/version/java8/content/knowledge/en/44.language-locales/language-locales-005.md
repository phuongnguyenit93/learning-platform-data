# Formatting According to Current Locale Data in Java

> **Module:** Java 8 — **Languages and locales**. The goal is to use JDK locale data to display **numbers, percentages, currencies, dates/times, and messages** according to the user's language/region; understand the `Locale.Category.FORMAT` default, use explicit locales, separate locale from timezone and actual currency, handle parsers that may accept partial input, and design systems resilient to **CLDR locale data changes across JDK releases**. The core APIs have existed since Java 8 and remain relevant in modern Java.

## 1. Why does the same data have multiple valid display formats?

A numeric value in a data model might be `1234567.5`, yet its display depends on cultural conventions:

| Display context | Common illustrative example | Things to note |
| --- | --- | --- |
| English, United States | `1,234,567.50` | Comma grouping, dot decimal |
| German, Germany | `1.234.567,50` | Dot grouping, comma decimal |
| French, France | Decimal comma and special whitespace for grouping | Grouping character may be narrow no-break space |
| Vietnamese, Vietnam | Separators defined by JDK's `vi-VN` data | Do not hard-code from personal memory |

The examples above illustrate the concept, **not an immutable golden string across all JDKs**. Locale providers, CLDR versions, runtime configuration, and formatter styles can all alter characters, text, whitespace, or display order.

Similarly, a single date `2024-02-29` may appear as month/day/year in the US and day.month.year in Germany. Yet **the date in the model** remains the exact same `LocalDate`. Changing the locale only changes presentation, **not the meaning of the date**.

A well-designed system separates:

1. **Underlying data**: `BigDecimal` numbers, `LocalDate`, `Instant`, `Currency` code…
2. **Formatting intent**: displaying money, percentage, SHORT/LONG date, messages.
3. **Applicable locale**: BCP 47 tag such as `vi-VN`, `de-DE`, `en-US`.
4. **Available locale data**: JDK/CLDR supplies symbols, patterns, month names, and conventions.
5. **Timezone, actual currency, and business rules**: never infer everything solely from locale.

## 2. What is Locale? Not a timezone or an immutable format repository

`java.util.Locale` is an identifier for language/region/variant, for example:

~~~java
Locale vietnam = Locale.forLanguageTag("vi-VN");
Locale germany = Locale.GERMANY;
Locale unitedStates = Locale.US;

System.out.println(vietnam.toLanguageTag()); // vi-VN
~~~

This is a **Java 8 illustrative snippet**, requiring `import java.util.Locale;`. The string `vi-VN` is a BCP 47 language tag; `vi` describes language, `VN` describes region. A Locale can also carry script and extensions.

**Locale is an identifier for looking up rules**, not an object holding fixed format patterns forever. `NumberFormat`, `DateTimeFormatter`, and `Currency` use the locale to select corresponding display data/rules in the current Java environment.

### 2.1. What Locale can affect

- Thousands grouping and decimal separators.
- Digit characters and grouping styles in some locales.
- Currency symbol and placement.
- Percentage formatting and spacing around the percent sign.
- Day–month–year ordering; month and weekday names.
- 12/24-hour clock display, AM/PM, and timezone display names when the formatter has that data.
- Message patterns with number/date subformats.
- Certain calendar data such as first day of week via related APIs.

### 2.2. What Locale does not decide on its own

- The user's **actual timezone**. `Locale.US` does not mean the entire United States shares one clock.
- The **`Instant`** corresponding to a local date-time without a zone.
- The **actual transaction currency**. A user in Vietnam can still pay in USD.
- **Foreign exchange rates** or rounding rules of a payment system.
- **Business calendar/chronology** if the system uses a non-ISO calendar.
- Schema validity of input, access permissions, or translated text.
- Every styling/rendering detail in a browser/mobile UI.

**Principle:** Locale affects **presentation**, while timezone, currency, precision, and business validation must be chosen/recorded independently.

## 3. "Current locale" has three concepts to distinguish

### 3.1. JVM default locale

~~~java
Locale current = Locale.getDefault();
~~~

This is the JVM-wide default, initially determined by the runtime from the host environment. It is **not** synonymous with the language of each web user accessing the service.

### 3.2. FORMAT category: formatting dates, numbers, and currencies

~~~java
Locale formattingLocale =
        Locale.getDefault(Locale.Category.FORMAT);

NumberFormat formatter =
        NumberFormat.getNumberInstance(formattingLocale);
~~~

`Locale.Category.FORMAT` selects the default locale for **date/number/currency formatting**. Parameterless factories such as `NumberFormat.getNumberInstance()` use the default `FORMAT` locale per the Java 8 contract.

### 3.3. DISPLAY category: language, region, and UI names

~~~java
Locale displayLocale =
        Locale.getDefault(Locale.Category.DISPLAY);
~~~

`Locale.Category.DISPLAY` is for displaying locale/language/region names and related UI metadata. The two categories **can differ**; do not assume format locale must equal display locale in every runtime.

For example, an application can show English menus while formatting numbers per German conventions. Both needs can coexist.

### 3.4. Default FORMAT is not the request locale

In a multi-user backend:

~~~text
User A: vi-VN -> format numbers/dates for Vietnam
User B: de-DE -> format numbers/dates for Germany
User C: en-US -> format numbers/dates for United States
                           |
                           v
                      Same single JVM
~~~

If code simply calls `NumberFormat.getInstance()` without a locale, **all three requests may share the JVM default**, failing personalization requirements.

Prefer passing the locale from the request context:

~~~java
String formatAmount(BigDecimal amount, Locale locale) {
    NumberFormat f = NumberFormat.getNumberInstance(locale);
    f.setMinimumFractionDigits(2);
    f.setMaximumFractionDigits(2);
    return f.format(amount);
}
~~~

This is an **illustrative method**; real monetary formatting also needs currency, scale, and rounding policy, not merely two fraction digits.

### 3.5. Do not call Locale.setDefault per request

~~~java
// ANTI-PATTERN in a multi-user web server:
Locale.setDefault(Locale.GERMANY);
~~~

`setDefault` mutates **shared process-wide state**. If request A changes the default while request B is formatting for another user, results can be corrupted, hard to test, and racy. Reserve the default locale for JVM-wide configuration; pass request locales **explicitly to each formatter**.

## 4. Obtain Locale from the user's request, do not guess from IP address

In real applications, locale can come from:

1. Settings chosen by the user and saved in their profile.
2. Request parameters with appropriate access checks/validation.
3. HTTP `Accept-Language` if the user has not chosen one.
4. Product configuration or tenant default.
5. Application default (e.g., `en-US` or `vi-VN`).

This is an **illustrative precedence order**, not a mandatory rule. The product must explicitly define precedence and fallback. A server located in Vietnam does not prove every user wants `vi-VN` formatting; an IP address does not guarantee nationality or preferences.

### 4.1. Accepting standard tags

~~~java
Locale requested = Locale.forLanguageTag("vi-VN");

String language = requested.getLanguage(); // "vi"
String country = requested.getCountry();   // "VN"
~~~

`Locale.forLanguageTag` supports BCP 47, suitable when input is a language tag. It may normalize/drop non-conforming portions per parser rules; **never treat an arbitrary tag as product-supported merely because it threw no exception**.

### 4.2. Validate against the supported set

For instance, if the app only supports `vi-VN`, `en-US`, and `de-DE`:

~~~java
Set<String> allowed = new HashSet<>(
        Arrays.asList("vi-VN", "en-US", "de-DE"));

String tag = inputLanguageTag;
if (!allowed.contains(tag)) {
    // Reject or pick a product-approved fallback.
}
~~~

This is an **illustrative snippet** requiring `inputLanguageTag` declaration and imports `Set`, `HashSet`, `Arrays`. A real system needs to canonicalize tags and handle case/region/script properly before checking the allowlist; never use unchecked raw strings as keys.

### 4.3. A BCP 47 tag does not prove all locale data exists

The runtime may fall back to parent language/region data when specific locale data is missing. Supported locale lists also vary by implementation and runtime packaging (`jlink` can strip locale data). Test the locales your product commits to supporting on the actual deployment runtime.

### 4.4. Avoid relying on Locale.toString() for standard storage

`Locale.toLanguageTag()` is appropriate for exchanging BCP 47 tags. `Locale.toString()` uses a Java-specific historical format and should not be parsed with substrings as a standard wire format.

## 5. NumberFormat: formatting numbers using locale data

### 5.1. Preferred factory

~~~java
NumberFormat us = NumberFormat.getNumberInstance(Locale.US);
NumberFormat de = NumberFormat.getNumberInstance(Locale.GERMANY);

String usText = us.format(1234567.5);
String deText = de.format(1234567.5);
~~~

`NumberFormat.getNumberInstance(locale)` creates a general-purpose number formatter for the locale. Exact output depends on locale data, default maximum/minimum fraction digits, and rounding.

**If your problem requires a specific number of decimal digits, configure it explicitly:**

~~~java
NumberFormat fmt = NumberFormat.getNumberInstance(Locale.GERMANY);
fmt.setMinimumFractionDigits(2);
fmt.setMaximumFractionDigits(2);
String text = fmt.format(1234567.5);
~~~

A typical German example is `1.234.567,50`. However, long-term compatible tests should verify **behavior/semantics** and matching data sets rather than locking down every locale-generated string across CLDR releases.

### 5.2. Grouping and fractional digits are two separate policies

~~~java
NumberFormat fmt = NumberFormat.getNumberInstance(Locale.US);
fmt.setGroupingUsed(true);
fmt.setMinimumFractionDigits(2);
fmt.setMaximumFractionDigits(2);
~~~

- `setGroupingUsed(true)` enables grouping presentation per formatter rules.
- `setMinimumFractionDigits(2)` requires at least two fraction digits.
- `setMaximumFractionDigits(2)` caps at two fraction digits and may round.
- `setRoundingMode(...)` selects the rounding rule if needed and supported by the implementation.

For sensitive decimal values, establish **precision/rounding at the business layer** first; final display formatting should not be the sole arithmetic step controlling the result.

### 5.3. Obtaining DecimalFormatSymbols by locale

~~~java
DecimalFormatSymbols symbols =
        DecimalFormatSymbols.getInstance(Locale.GERMANY);

char decimal = symbols.getDecimalSeparator();
char grouping = symbols.getGroupingSeparator();
~~~

This is Java 8; requires `import java.text.DecimalFormatSymbols`. Never hard-code separators for all countries, and do not assume the grouping separator is always an ASCII space. Some locales use NBSP/narrow NBSP or different digit/formatting characters.

### 5.4. DecimalFormat when a custom pattern is required

~~~java
DecimalFormatSymbols symbols =
        DecimalFormatSymbols.getInstance(Locale.US);

DecimalFormat df = new DecimalFormat("#,##0.00", symbols);
df.setRoundingMode(RoundingMode.HALF_UP);

String result = df.format(new BigDecimal("1234.565"));
// result.equals("1,234.57") == true with this explicit profile.
~~~

This is a **Java 8 illustrative snippet**, requiring imports `java.text.DecimalFormat`, `java.math.RoundingMode`, `java.math.BigDecimal`. An explicit pattern and symbols suit applications requiring a **fixed formatting profile**, rather than "live locale conventions that update automatically".

### 5.5. NumberFormat.parse is not a strict format validator

~~~java
NumberFormat formatter =
        NumberFormat.getNumberInstance(Locale.GERMANY);

ParsePosition pos = new ParsePosition(0);
Number n = formatter.parse("1234xyz", pos);
~~~

This illustrative snippet requires importing `ParsePosition`. Many formatters can parse the leading `1234` and stop before `xyz`. Thus, merely seeing `n != null` **does not prove the entire input is valid**.

Check at minimum:

~~~java
boolean consumedAll = n != null
        && pos.getIndex() == input.length();
~~~

This is an **illustrative snippet**, requiring `input` to be the String passed to parse. Yet **consuming all text is still insufficient to verify canonical syntax**: formatters can be lenient, accept alternate symbols, unexpected grouping, or perform rounding. If input must follow a strict contract, use a grammar/schema validator and an appropriate parser.

### 5.6. Do not switch locales between writing and reading without metadata

The string `1.234` can mean 1,234 (thousands separator) or 1.234 (decimal fraction) depending on locale. Storing user-entered text without storing its locale/format profile easily corrupts data upon later parsing.

**For numbers that need persistence:** store structured numeric values (`BigDecimal`, integer minor units, etc.), treating localized text purely as presentation or contextual input.

## 6. Percent and currency: same values, different semantics

### 6.1. Percent uses ratios, not pre-multiplied 100 values

~~~java
NumberFormat percent =
        NumberFormat.getPercentInstance(Locale.US);

percent.setMinimumFractionDigits(1);
percent.setMaximumFractionDigits(1);

String text = percent.format(0.125);
// "12.5%"
~~~

`0.125` is a 12.5% ratio. `getPercentInstance` multiplies by 100 when formatting. If the app already stores `12.5` meaning "12.5 percent" and passes it straight to a percent formatter, it will display `1,250%`. Standardize internal representation first.

### 6.2. Currency formatter picks placement/symbol by locale

~~~java
NumberFormat display =
        NumberFormat.getCurrencyInstance(Locale.JAPAN);

String text = display.format(1234.5);
~~~

The output string comes from JDK locale data, and default fraction digits vary across currencies. Never assume every currency has two decimal places.

### 6.3. User locale is not the transaction currency

A user with locale `vi-VN` can pay in `USD`. If business state holds:

~~~text
amount: 1234.56
currencyCode: "USD"
displayLocale: "vi-VN"
~~~

you must not simply call `NumberFormat.getCurrencyInstance(viLocale)` and implicitly treat the amount as VND. **Store `currencyCode` independently** and configure the formatter with the actual currency code.

### 6.4. Set currency explicitly

~~~java
Locale locale = Locale.forLanguageTag("vi-VN");
Currency usd = Currency.getInstance("USD");

NumberFormat money = NumberFormat.getCurrencyInstance(locale);
money.setCurrency(usd);
String displayed = money.format(new BigDecimal("1234.56"));
~~~

This is a **Java 8 illustrative snippet**. In production, also define fraction digits and rounding per business/currency contract. **`setCurrency` must never be mistaken for currency conversion**, and symbol/placement choice still depends on locale. Some formatters derive initial fraction digit defaults from the locale's currency; after changing currency, verify/reconfigure precision if business rules require it.

### 6.5. Currency codes, symbols, and defaultFractionDigits

~~~java
Currency usd = Currency.getInstance("USD");

String code = usd.getCurrencyCode();    // "USD"
int digits = usd.getDefaultFractionDigits();
String symbol = usd.getSymbol(Locale.US);
~~~

Symbols depend on locale and data and can collide across currencies. `"$"` alone cannot distinguish USD, CAD, or other currencies without context. Use **ISO currency codes** in data/transactions; symbols are for display only.

`Currency.getDefaultFractionDigits()` reflects runtime currency metadata and **does not replace** precision policies for payment systems or special currency rules.

### 6.6. Exact money: use BigDecimal or minor units

For money, use `BigDecimal`, currency minor units, or another domain model that avoids binary `double` rounding errors. Never round-trip an amount by formatting it for the user and parsing it back in business calculations.

## 7. Date and time: DateTimeFormatter with FormatStyle and Locale

Java 8 has `java.time.format.DateTimeFormatter` and `FormatStyle`:

- `FULL`: full style, richest detail.
- `LONG`: detailed.
- `MEDIUM`: intermediate level.
- `SHORT`: concise.

### 7.1. LocalDate: localized date

~~~java
LocalDate date = LocalDate.of(2024, 2, 29);

DateTimeFormatter us = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.SHORT)
        .withLocale(Locale.US);

DateTimeFormatter de = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.SHORT)
        .withLocale(Locale.GERMANY);

String usText = date.format(us);
String deText = date.format(de);
~~~

Both formatters receive the same date yet typically produce different outputs. In particular, `SHORT` may use a two-digit year; never treat a localized short string as an unambiguous storage format.

### 7.2. DateTimeFormatter is immutable and thread-safe

~~~java
DateTimeFormatter german = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.SHORT)
        .withLocale(Locale.GERMANY);

DateTimeFormatter american = german.withLocale(Locale.US);

// german still uses Locale.GERMANY.
~~~

`withLocale` returns **a new formatter**; it does not mutate the original instance. `DateTimeFormatter` is immutable and thread-safe per the Java 8 contract, so it can be reused once locale/zone/pattern are properly configured.

### 7.3. Other date/time factories

~~~java
DateTimeFormatter dateFmt = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.LONG)
        .withLocale(Locale.US);

DateTimeFormatter timeFmt = DateTimeFormatter
        .ofLocalizedTime(FormatStyle.SHORT)
        .withLocale(Locale.US);

DateTimeFormatter both = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(Locale.US);
~~~

This illustrative snippet requires `DateTimeFormatter`/`FormatStyle` imports. You must pass a compatible temporal object to `format`: `LocalDate` has no time fields, and certain date-time styles require zone information. Do not apply a `FULL` formatter to an object lacking the fields the pattern expects.

### 7.4. ofPattern with locale for month names

~~~java
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("dd MMM uuuu", Locale.GERMANY);

String text = LocalDate.of(2024, 2, 29).format(formatter);
~~~

The pattern fixes the ordering, yet `MMM` month names still come from locale data. If you want an interchange format independent of month names, pick ISO or an appropriate fixed numeric format.

**Pattern note:** in `DateTimeFormatter`, `u` is proleptic year while `y` is year-of-era. Do not blindly copy `yyyy` when systems involve historical/era requirements; `uuuu` is usually clearer for ISO proleptic years in technical patterns.

### 7.5. Do not use localized dates as a long-term wire format

If an API needs exact dates, use ISO date:

~~~java
String stored = date.format(DateTimeFormatter.ISO_LOCAL_DATE);
// "2024-02-29"
~~~

For `Instant`, use ISO instant with `Z`/appropriate offset; for events in local time, include zone/offset to avoid ambiguity. Display locales may change, whereas contract storage formats must stay stable.

## 8. Locale, timezone, and chronology: three independent axes

### 8.1. Locale does not change the timezone

~~~java
Instant instant = Instant.parse("2025-01-15T08:30:00Z");

ZonedDateTime utc = instant.atZone(ZoneId.of("UTC"));
ZonedDateTime hcm =
        instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

Both represent **the exact same instant** with different local wall times. The viewer's locale **must not** be used as a substitute for `ZoneId`. A Vietnamese speaker can be in Germany; a German speaker can be in Vietnam.

### 8.2. Render with BOTH chosen locale and zone

~~~java
DateTimeFormatter textFormat = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(Locale.forLanguageTag("vi-VN"));

String forUser = textFormat.format(
        instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh")));
~~~

This is a **Java 8 illustrative snippet**. The proper flow is **Instant → ZoneId → ZonedDateTime → locale formatter**. Locale data determines how text is written; zone determines the displayed clock time. `DateTimeFormatter.withZone(zone)` is also valid when formatting an `Instant`, though locale still must be selected separately.

### 8.3. Chronology is not timezone

`Chronology` defines the calendar system and date rules; `ZoneId` defines offsets/timezone rules. A locale sometimes carries Unicode extensions affecting calendar/numbering choices, depending on API and version. Never assume a particular calendar is selected merely because a user uses a locale; if the app requires a specific calendar, specify the chronology explicitly and test it.

### 8.4. DST creates nonexistent or ambiguous local times

Some timezones observe DST, so a `LocalDateTime` can be ambiguous or nonexistent during clock transitions. Locale does not solve this. For real events, use `Instant` and `ZoneId` or `OffsetDateTime` per contract; when converting user-entered local times, handle DST/zone rules explicitly.

### 8.5. A local date is not automatically an Instant

`LocalDate` is strictly a calendar date without time or zone. Do not use `Locale.getDefault()` to arbitrarily turn it into a UTC timestamp. If business logic needs a point in time, define the timezone and time-of-day rules explicitly.

## 9. Parsing localized dates/numbers: must preserve the same context

### 9.1. Parse dates with the matching locale formatter

~~~java
LocalDate date = LocalDate.of(2024, 2, 29);

DateTimeFormatter f = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.SHORT)
        .withLocale(Locale.GERMANY);

String text = f.format(date);
LocalDate restored = LocalDate.parse(text, f);

// restored.equals(date) == true in this example case.
~~~

If text is entered in one locale and parsed on the server with another, errors or wrong dates can result. Attach locale context to the request or enforce a clear machine input convention.

### 9.2. SHORT dates and two-digit years are ambiguous

A localized short date may only have a two-digit year and rely on parser rules to infer the century. A demo round-tripping 2024 **does not prove all historical/future dates round-trip**. For long-term accurate date storage, use ISO local dates with four-digit years and a consistent schema.

### 9.3. NumberFormat parsing is often lenient

`NumberFormat.parse(String)` can accept a valid prefix or apply lenient parsing rules. A non-null `Number` result does not mean the entire input is well-formed. Use `ParsePosition` to detect trailing text; when a domain requires canonical grammar, apply independent validation.

### 9.4. Parsing does not automatically establish business precision

A localized number may parse into `Long` or `Double` depending on content/formatter. For exact money, if using `DecimalFormat`, consider `setParseBigDecimal(true)` (Java 8 API) and validate the result/scale. Never pass monetary values through `double` expecting all decimal digits to survive.

### 9.5. Avoid format → parse as a calculation step

Code such as:

~~~java
String s = NumberFormat.getCurrencyInstance(locale).format(amount);
// Parsing s and adding it to other amounts: not recommended.
~~~

can lose fractional digits due to display rounding, or fail to parse currency/locale data. Business logic should operate on `BigDecimal`/typed numeric values, formatting only at the final presentation step.

## 10. String.format and Formatter: locale should be an explicit parameter

`String.format` has an overload accepting `Locale`:

~~~java
String us = String.format(
        Locale.US, "%,.2f", 12345.5);

String de = String.format(
        Locale.GERMANY, "%,.2f", 12345.5);
~~~

`%,.2f` requests grouping and two fraction digits, with separators taken from the locale. Calling `String.format("%,.2f",...)` without a locale uses the default format locale, producing different output across machines.

### 10.1. Appropriate cases

- Quick display text in UI or human-readable logs.
- Short messages needing formatting in the user's locale.
- Generating sample CLI output with a chosen locale.

### 10.2. Cases that must not depend on the default locale

- Machine-to-machine protocol keys/values.
- JSON numeric fields expecting real numbers, not grouped text.
- CSV/TSV defined with fixed standard delimiters.
- Identifiers, checksums, canonical signatures.
- Filenames or database keys requiring stability.

When producing "number-like" text for machines, use `BigDecimal.toPlainString()`, ISO timestamps, and clear schemas—never localized `NumberFormat.format` as a canonical format.

## 11. MessageFormat: locale-based message formatting

To combine translated sentence templates with number/date/currency arguments, Java 8 provides `java.text.MessageFormat`.

~~~java
MessageFormat message = new MessageFormat(
        "You''ve got {0,number,integer} items",
        Locale.US);

String result = message.format(new Object[] {3});
// "You've got 3 items"
~~~

Here `{0,number,integer}` formats argument index 0 as an integer. `MessageFormat` uses the locale when creating subformats; code should not concatenate numbers/dates with `+` identically across all languages.

### 11.1. Special single-quote rule

In `MessageFormat` patterns, the single quote `'` quotes literal text; to display **one single quote**, you typically must write `''`.

~~~text
Pattern: You''ve got {0,number,integer} items
Output:  You've got 3 items
~~~

If translators edit message patterns without knowing the quoting rule, placeholders can accidentally become quoted literals and stop substituting arguments. Add tests for messages containing apostrophes, braces, and multiple arguments.

### 11.2. Do not call setLocale expecting existing subformats to update automatically

`MessageFormat.setLocale` changes the locale used for subsequent subformat creation/comparison, yet subformats already built from an earlier pattern **do not necessarily update**. Instead of mutating a shared formatter across different request locales, construct a dedicated `MessageFormat(pattern, requestLocale)`, or manage immutable configuration + fresh formatters.

### 11.3. MessageFormat vs. ResourceBundle

- `ResourceBundle` selects **translated string content** by locale (with fallback/control rules).
- `MessageFormat` substitutes arguments and **formats values** inside that string by locale.
- `NumberFormat` and `DateTimeFormatter` handle numbers/dates independently of sentence text.

A locale number formatter does not automatically translate labels like "Order", "Total", or "Paid". Internationalizing a UI requires both translation content and formatting.

### 11.4. Limitations of MessageFormat for multilingual grammar

Basic `MessageFormat` has indexed arguments and choice formats, yet does not automatically solve plural/gender/grammar rules for every language. For products requiring rich internationalization, consider localization tooling supporting standard plural rules appropriate for your stack and translation workflow.

## 12. Different JDK versions can use DIFFERENT locale data

### 12.1. "Current" means runtime data, not a frozen table

Per Oracle documentation, since JDK 9, CLDR locale data has been preferred by default. Newer JDK releases continue updating CLDR, changing display text such as date/time patterns, currency symbols, grouping, month/era names, or related rules.

**Current evidence:** Oracle JDK 26 uses **CLDR 48**. Never assume exact formatted strings stay identical across JDK 8, 17, 21, 25, and 26, even with the same `Locale` and code.

### 12.2. Example difference scenario

A system with a hardcoded test:

~~~text
DateFormat.MEDIUM(Locale.UK) == "19-Mar-2024"
~~~

can break after a JDK/CLDR upgrade when date formatting conventions update. **Do not fix the test by forcing every locale back to the old pattern** if the product genuinely wants up-to-date locale conventions.

Solutions by goal:

1. **Live localized UI:** accept/review locale data updates, test semantics + versioned visual snapshots.
2. **Strict fixed output contract:** use explicit patterns/ISO/decimal symbols and version the contract.
3. **Locale data versioning policy:** record JDK/CLDR/runtime versions per deployment and evaluate regressions during upgrades.

### 12.3. Do not depend on legacy provider mechanisms

Some older guides advise `java.locale.providers=COMPAT` or `JRE` to restore legacy behavior. This is **not recommended for modern Java**: Oracle removed legacy `COMPAT/JRE` locale data in JDK 23. Modern JDKs default to CLDR; `HOST` and `SPI` may also exist depending on platform/config.

If your application needs a provider preference, the `java.locale.providers` property is read/cached when locale services initialize; configure it at **launcher/runtime deployment**, rather than expecting runtime `System.setProperty` calls between requests to take effect immediately.

### 12.4. Do not use old patterns to force "current grammar"

If the product intends to display current locale standards, use localized factories:

~~~java
NumberFormat.getNumberInstance(locale);
DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
        .withLocale(locale);
~~~

These let the runtime supply current locale data. Use fixed patterns only when product requirements genuinely mandate "always use this exact order and punctuation", accepting that output may **not match the newest locale conventions**.

### 12.5. Locale data is not tzdb

The JDK also updates timezone data (`tzdb`) for local legislative changes. **CLDR** affects display names/formats; **tzdb** affects offsets/DST. Test both when applications schedule appointments, flights, invoices in local time, or cross-timezone events.

## 13. Complete Java 8 example: using locale data while testing reliably

This sample verifies:

1. Reading `Locale.Category.FORMAT` and `DISPLAY`.
2. Proving no-arg `NumberFormat.getNumberInstance()` follows the `FORMAT` default.
3. Formatting numbers for US/Germany and checking the two representations differ.
4. Round-tripping a number with the German formatter/locale, checking full input consumption via `ParsePosition`.
5. Detecting that the parser can accept an input prefix.
6. Formatting percent `0.125` for US.
7. Checking currency codes for US, JP, VN without hard-coding currency symbols.
8. Formatting + parsing SHORT dates for US/Germany on the same date.
9. Using ISO local date for stable data.
10. Proving `DateTimeFormatter.withLocale` does not mutate the original.
11. Proving timezone changes wall time while keeping the same `Instant`.
12. `MessageFormat` with apostrophe escaping.
13. Custom `DecimalFormat` with explicit symbols, pattern, and rounding policy.
14. `String.format(Locale,...)` differing by locale.

**Because localized output can change across JDK/CLDR versions, the demo prints semantic boolean results instead of locking down all localized strings.** Only contract-fixed strings (`vi-VN` tag, ISO, currency codes, English MessageFormat, explicit decimal profile) are printed verbatim. This is the right way to test "current locale data".

Save to **LocaleFormattingDemo.java**:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.MessageFormat;
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Currency;
import java.util.Locale;

public final class LocaleFormattingDemo {
    public static void main(String[] args) {
        Locale vietnam = Locale.forLanguageTag("vi-VN");
        System.out.println("Vietnam language tag = " + vietnam.toLanguageTag());
        System.out.println("FORMAT category exists = "
                + (Locale.getDefault(Locale.Category.FORMAT) != null));
        System.out.println("DISPLAY category exists = "
                + (Locale.getDefault(Locale.Category.DISPLAY) != null));

        double value = 1234567.5;
        String implicit = NumberFormat.getNumberInstance().format(value);
        String explicit = NumberFormat.getNumberInstance(
                Locale.getDefault(Locale.Category.FORMAT)).format(value);
        System.out.println("default FORMAT matched = "
                + implicit.equals(explicit));

        NumberFormat usNumbers = NumberFormat.getNumberInstance(Locale.US);
        NumberFormat deNumbers = NumberFormat.getNumberInstance(Locale.GERMANY);
        usNumbers.setMinimumFractionDigits(2);
        usNumbers.setMaximumFractionDigits(2);
        deNumbers.setMinimumFractionDigits(2);
        deNumbers.setMaximumFractionDigits(2);
        String german = deNumbers.format(value);
        String american = usNumbers.format(value);
        System.out.println("number locale styles differ = "
                + !german.equals(american));

        ParsePosition pos = new ParsePosition(0);
        Number roundTrip = deNumbers.parse(german, pos);
        System.out.println("German numeric round trip = "
                + (roundTrip != null
                    && roundTrip.doubleValue() == value
                    && pos.getIndex() == german.length()));
        ParsePosition partialPos = new ParsePosition(0);
        Number partial = deNumbers.parse("1234xyz", partialPos);
        System.out.println("partial parse detectable = "
                + (partial != null && partialPos.getIndex() < 7));

        NumberFormat percent = NumberFormat.getPercentInstance(Locale.US);
        percent.setMinimumFractionDigits(1);
        percent.setMaximumFractionDigits(1);
        System.out.println("US percent = " + percent.format(0.125));

        System.out.println("US currency code = "
                + Currency.getInstance(Locale.US).getCurrencyCode());
        System.out.println("JP currency code = "
                + Currency.getInstance(Locale.JAPAN).getCurrencyCode());
        System.out.println("VN currency code = "
                + Currency.getInstance(vietnam).getCurrencyCode());
        System.out.println("currency formatter uses JP currency = "
                + NumberFormat.getCurrencyInstance(Locale.JAPAN)
                    .getCurrency().equals(Currency.getInstance(Locale.JAPAN)));

        LocalDate date = LocalDate.of(2024, 2, 29);
        DateTimeFormatter usDate = DateTimeFormatter
                .ofLocalizedDate(FormatStyle.SHORT).withLocale(Locale.US);
        DateTimeFormatter deDate = DateTimeFormatter
                .ofLocalizedDate(FormatStyle.SHORT).withLocale(Locale.GERMANY);
        String formattedUs = date.format(usDate);
        String formattedDe = date.format(deDate);
        System.out.println("US date round trip = "
                + LocalDate.parse(formattedUs, usDate).equals(date));
        System.out.println("DE date round trip = "
                + LocalDate.parse(formattedDe, deDate).equals(date));
        System.out.println("date styles differ = "
                + !formattedUs.equals(formattedDe));
        System.out.println("ISO date = "
                + date.format(DateTimeFormatter.ISO_LOCAL_DATE));

        DateTimeFormatter changed = deDate.withLocale(Locale.US);
        System.out.println("date formatter immutable = "
                + (deDate.getLocale().equals(Locale.GERMANY)
                    && changed.getLocale().equals(Locale.US)));

        Instant instant = Instant.parse("2025-01-15T08:30:00Z");
        ZonedDateTime utc = instant.atZone(ZoneId.of("UTC"));
        ZonedDateTime hcm = instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
        System.out.println("zones keep same instant = "
                + utc.toInstant().equals(hcm.toInstant()));
        System.out.println("zones change wall time = "
                + !utc.toLocalTime().equals(hcm.toLocalTime()));

        MessageFormat message = new MessageFormat(
                "You''ve got {0,number,integer} items", Locale.US);
        System.out.println("message apostrophe = "
                + message.format(new Object[] {3}));

        DecimalFormatSymbols symbols = DecimalFormatSymbols.getInstance(Locale.US);
        symbols.setDecimalSeparator('.');
        symbols.setGroupingSeparator(',');
        DecimalFormat fixed = new DecimalFormat("#,##0.00", symbols);
        fixed.setRoundingMode(RoundingMode.HALF_UP);
        System.out.println("explicit decimal profile = "
                + fixed.format(new BigDecimal("1234.565")));

        String usPrintf = String.format(Locale.US, "%,.2f", 12345.5);
        String dePrintf = String.format(Locale.GERMANY, "%,.2f", 12345.5);
        System.out.println("String.format differs by locale = "
                + !usPrintf.equals(dePrintf));
    }
}
~~~

Compile and run on a JDK supporting target Java 8:

~~~bash
javac --release 8 LocaleFormattingDemo.java
java LocaleFormattingDemo
~~~

If using JDK 8 directly, the compile command is `javac LocaleFormattingDemo.java`. The code uses Java 8 APIs; on newer JDKs, the compiler may warn about legacy target 8 while still compiling/running cleanly.

**Actual stdout run and verified:**

~~~text
Vietnam language tag = vi-VN
FORMAT category exists = true
DISPLAY category exists = true
default FORMAT matched = true
number locale styles differ = true
German numeric round trip = true
partial parse detectable = true
US percent = 12.5%
US currency code = USD
JP currency code = JPY
VN currency code = VND
currency formatter uses JP currency = true
US date round trip = true
DE date round trip = true
date styles differ = true
ISO date = 2024-02-29
date formatter immutable = true
zones keep same instant = true
zones change wall time = true
message apostrophe = You've got 3 items
explicit decimal profile = 1,234.57
String.format differs by locale = true
~~~

### 13.1. Why is default FORMAT matched true?

`NumberFormat.getNumberInstance()` without a locale uses the `Locale.Category.FORMAT` default. Comparing it with the factory given the explicit `FORMAT` locale verifies the contract without depending on the host machine's formatting strings.

In real systems, **do not call the default factory for multi-user requests**; pass the request locale explicitly.

### 13.2. Why not print exact localized text for Germany/Vietnam?

The goal is semantic testing that stays valid when the JDK updates CLDR data. If you print and assert every localized string verbatim, a completely valid upgrade (grouping separator, date style, symbol) can break tests unrelated to logic.

In products needing screenshot/layout QA, you can **visually inspect real text** in tests pinned to a JDK/CLDR version, alongside stable semantic tests like this demo.

### 13.3. Why is successfully parsing German text insufficient to guarantee input is always valid?

In the example, the parser re-reads the exact string generated by the German formatter and uses `ParsePosition` to confirm full consumption. However, another string with a valid numeric prefix and trailing garbage can still yield a non-null `Number`. Hence the demo prints `partial parse detectable = true`.

**Important:** checking `pos.getIndex()==input.length()` is necessary in many use cases, yet not sufficient validation for canonical numeric text.

### 13.4. Why are currency codes stable while symbols are not printed?

`Currency.getInstance(Locale.US/JAPAN/vi-VN)` yields currency codes `USD`, `JPY`, `VND` in the tested runtime data. Symbols and symbol placement are display data that vary by locale/profile/JDK, so the demo only asserts that the formatter selects the corresponding currency.

If an actual transaction has a `currencyCode` different from the region's currency, the application must specify the actual currency and test the transaction's currency code.

### 13.5. Why do dates round-trip in the demo?

`DateTimeFormatter.ofLocalizedDate(SHORT)` with US or Germany formats 2024-02-29 into a localized string and parses it back with **the same formatter**. This verifies the tested case, **not that every historical date round-trips with a two-digit year short pattern**.

### 13.6. Why does timezone change wall time but not Instant?

`08:30Z` in UTC and local time in `Asia/Ho_Chi_Minh` are two views of **the exact same point in time**. Zone rules govern local clock time; locale governs how it is written for the viewer. Both axes must be selected independently.

### 13.7. Why does a custom decimal profile differ from a localized number factory?

`DecimalFormat("#,##0.00", DecimalFormatSymbols(Locale.US))` with `HALF_UP` rounding produces output under **locked rules**. It is useful when a contract demands exact grouping/digits/rounding. Conversely, localized factories let the runtime apply current conventions for a locale.

### 13.8. What the program does not do

- Does not mutate the JVM default locale, avoiding shared mutable global state.
- Does not require internet access or external resource bundles.
- Does not hard-code expected CLDR month names.
- Does not use volatile current-time clocks.
- Does not benchmark formatter throughput.
- Does not assert that localized text across all JDK/versions will be identical.

## 14. Multi-user backend design and caching formatters

### 14.1. Request context should carry all three pieces of info

An event display model typically needs:

~~~text
localeTag    = "vi-VN"
zoneId       = "Asia/Ho_Chi_Minh"
currencyCode = "USD"  // If displaying amounts in USD
~~~

**Do not store only `Locale` and infer zone/currency.** A user can switch preferred language without changing timezone, or transact in multiple currencies.

### 14.2. DateTimeFormatter can be cached by locale/style/zone if configured properly

Because `DateTimeFormatter` is immutable/thread-safe, fully configured formatters can be cached by locale and format style when workloads warrant it. Note that runtime data updates occur upon deployment; do not assume CLDR refreshes mid-flight inside a running JVM.

### 14.3. NumberFormat and DecimalFormat are not thread-safe

Java 8 JavaDoc states `NumberFormat` is generally not synchronized. `DecimalFormat` is a mutable subclass with setters such as `setMinimumFractionDigits`, `setRoundingMode`, and `setCurrency`.

**Do not** place a mutable `NumberFormat` in a global singleton and call format/parse concurrently from hundreds of requests:

~~~java
// ANTI-PATTERN:
static final NumberFormat SHARED =
        NumberFormat.getNumberInstance(Locale.US);
~~~

Even without switching locales between calls, sharing a mutable formatter without external synchronization is not thread-safe. Create formatters per call/per thread, clone safely where appropriate, or pool properly. On modern JVMs, simply **creating the formatter per request** is usually preferable before introducing complex caching.

### 14.4. MessageFormat is also mutable

`MessageFormat` has `setLocale`, `applyPattern`, `setFormat`; never share a mutable instance across concurrent requests without synchronization/proper protocol. In particular, changing locale does not necessarily re-create previously created subformats.

### 14.5. Cache keys must include all configuration affecting output

If caching:

~~~text
Key = (localeTag, style, fractionDigits,
       roundingMode, currencyCode, zoneId)
~~~

this is an **illustrative schema**, not a Java API. Parameters irrelevant to a specific formatter type can be omitted. However, forgetting `currencyCode` or `timezone` where needed can leak one user's settings into another's output.

### 14.6. Localized data is also a build/runtime dependency

If a service uses a custom runtime image where `jdk.localedata` was stripped, some locales may fall back unexpectedly. Verify locale coverage on the actual deployed artifact, not solely on a developer's laptop.

## 15. Proper test suite for current locale data

### 15.1. Separating three test categories

| Test type | Goal | How to assert |
| --- | --- | --- |
| **Semantic unit test** | Format/parse adhere to contract, zone and amount are accurate | Typed values and invariants |
| **Locale integration test** | Formatter pulls proper locale data on the deployment runtime | Check outputs/format elements for selected locale |
| **Visual snapshot/golden test** | UI layout, RTL spacing, NBSP, currency symbols | Pin JDK/CLDR version or review snapshot updates |

Do not force every locale-sensitive test to assert exact strings across disparate JDKs. Conversely, if a product contract **mandates a specific representation**, exact output tests are appropriate and the format profile/runtime should be pinned.

### 15.2. Recommended locale matrix

- `vi-VN` for Vietnamese users.
- `en-US` for US number separators/date ordering.
- `de-DE` for grouping/decimal opposite of US.
- `fr-FR` for special grouping whitespace.
- `ja-JP` for different currency patterns/fraction digits.
- A locale using a different numbering system if supported by the product.
- An RTL locale if the UI supports RTL.
- An unsupported locale to test fallback.

Pick only the locales your product actually supports when gating releases. Each locale may need checking against runtime providers/config.

### 15.3. Number test cases

1. Zero, negative, and positive integers.
2. Fractions less than 1.
3. Large values with grouping.
4. Currencies with varying fraction digit counts.
5. Business-policy rounding.
6. Input using another locale's grouping separator.
7. Partially valid parsed input.
8. Data containing NBSP/narrow NBSP whitespace characters.
9. High-precision `BigDecimal` values.
10. Currency code differing from user locale.
11. Percent formatting with ratio input vs pre-multiplied 100.
12. `null`/`NaN`/`Infinity` values if applicable in the domain.

### 15.4. Date and time test cases

1. Feb 29 in a leap year.
2. Start/end of year dates.
3. Short dates with two-digit years.
4. Month/day text with diacritics and Unicode characters.
5. Same `Instant` across multiple zones.
6. DST gap/overlap in DST-observing timezones.
7. Formatter requiring fields absent in the temporal object.
8. Parsing a date with a different locale than formatted.
9. ISO output for machine protocols.
10. JDK/CLDR upgrades changing localized strings.

### 15.5. Code and deployment test cases

- Single JVM handling concurrent requests A/B with different locales.
- No `Locale.setDefault` calls per request.
- Mutable `NumberFormat` not shared unsafely.
- Each request uses the right `currencyCode` and `zone`.
- Runtime image contains required locale data.
- `MessageFormat` apostrophe/brace escaping works properly.
- Special digits/formats render without font/layout breakage.
- Tests do not assume all users share a timezone inferred from locale.

## 16. Common mistakes when formatting by locale

### Mistake 1 — Using Locale.US for all users

UI shows wrong conventions for non-US users. **Fix:** select the request locale and pass it to formatters.

### Mistake 2 — Using the JVM default as each request's locale

Multi-tenant backends cannot rely on a single global default. **Fix:** carry locale in request/user context.

### Mistake 3 — Calling Locale.setDefault between requests

Introduces shared global mutable state and races. **Fix:** pass locale explicitly.

### Mistake 4 — Confusing FORMAT with DISPLAY

Region/language names and data formatting can need two distinct locales. **Fix:** use `Locale.getDefault(Category.FORMAT)` for default date/number/currency, `DISPLAY` for display names/UI where appropriate.

### Mistake 5 — Thinking Locale changes timezone

Locale does not determine `ZoneId`. **Fix:** store zone independently and apply to `Instant`.

### Mistake 6 — Treating user locale as transaction currency

A `vi-VN` user can still pay in USD. **Fix:** keep `currencyCode` independent.

### Mistake 7 — Hard-coding grouping/decimal separators

Separators vary across locales and can use Unicode spaces. **Fix:** use `NumberFormat`/`DecimalFormatSymbols`.

### Mistake 8 — Assuming grouping separator is always an ASCII space

Some locales use NBSP/narrow NBSP. **Fix:** verify actual data and Unicode UI handling.

### Mistake 9 — Formatting 12.5 as a percent without normalizing

Percent formatter treats 0.125 as 12.5%. **Fix:** standardize internally on ratio 0..1 or percent 0..100.

### Mistake 10 — Assuming all currencies have two decimal places

JPY, VND, and other currencies differ. **Fix:** consult currency metadata and precision contracts.

### Mistake 11 — Thinking Currency.getSymbol uniquely identifies currency

Symbols collide and are locale-dependent. **Fix:** store ISO currency codes.

### Mistake 12 — Using Double for exact monetary amounts

Binary floating point introduces rounding errors in financial math. **Fix:** `BigDecimal`/minor-unit model.

### Mistake 13 — Storing localized number text as a DB numeric value

It can vary by locale/JDK. **Fix:** store structured numeric types.

### Mistake 14 — Parsing numbers with a different locale than entered

`1.234` can flip meaning. **Fix:** parse with the agreed input locale/context.

### Mistake 15 — Only checking that NumberFormat.parse returns non-null

The parser can accept a prefix. **Fix:** `ParsePosition` + stricter validation if needed.

### Mistake 16 — Assuming full consumption means canonical syntax

Lenient parsers accept many variants. **Fix:** schema/grammar validation for strict technical inputs.

### Mistake 17 — Passing LocalDate to a time-only formatter

Temporal lacks time fields so formatting throws. **Fix:** match temporal type to format style.

### Mistake 18 — Using Locale instead of ZoneId when formatting Instant

`Instant` has no local clock. **Fix:** convert to `ZonedDateTime` with a zone before formatting.

### Mistake 19 — Thinking SHORT dates round-trip for every year

Two-digit years apply century inference rules. **Fix:** ISO dates for storage, test edge years.

### Mistake 20 — Hard-coding CLDR month/weekday names in cross-JDK unit tests

Locale data evolves validly. **Fix:** semantic tests and version-pinned golden tests where required.

### Mistake 21 — Relying on legacy COMPAT/JRE locale providers on modern Java

Legacy providers were removed in JDK 23. **Fix:** migrate to CLDR and define explicit patterns when contracts are fixed.

### Mistake 22 — Changing java.locale.providers at runtime

Locale services cache provider preferences at startup. **Fix:** configure at launcher/deployment and restart/test properly.

### Mistake 23 — Sharing mutable NumberFormat across threads

`NumberFormat` does not guarantee thread safety. **Fix:** create instances per operation/thread or synchronize.

### Mistake 24 — Sharing mutable MessageFormat and repeatedly calling setLocale

Existing subformats do not fully update. **Fix:** instantiate fresh formatters per locale/pattern.

### Mistake 25 — Thinking DateTimeFormatter.withLocale mutates the instance

It returns a new formatter; the old one is unchanged. **Fix:** capture the returned instance.

### Mistake 26 — Calling String.format without a locale at API boundaries

Output depends on the JVM default. **Fix:** pass explicit `Locale` for human-facing text, or use invariant formats for machines.

### Mistake 27 — Using localized dates inside signed tokens/IDs

Strings can change across runtime versions. **Fix:** use ISO or canonical binary/JSON representations.

### Mistake 28 — Concatenating currency via "$" + amount

Placement, symbol, and spacing vary across locales; `$` is ambiguous. **Fix:** currency formatter with the proper `currencyCode`.

### Mistake 29 — Using ISO format assuming every user finds it friendly

ISO excels at interoperability, not always user friendliness. **Fix:** ISO for machines, localized formatting for display.

### Mistake 30 — Applying ASCII whitespace regexes to French numbers

NBSP/narrow NBSP can be stripped or mishandled. **Fix:** test Unicode input and locale-aware parsers.

### Mistake 31 — Thinking Locale.forLanguageTag validates user preferences

BCP 47 parsing is not a product allowlist. **Fix:** canonicalize, whitelist/fallback, and record request locale.

### Mistake 32 — Omitting region when formatting currency

A language-only locale may not identify a national currency. **Fix:** supply explicit region/currency.

### Mistake 33 — Confusing ResourceBundle with numeric formatting

`ResourceBundle` provides translated strings, not localized numbers/dates. **Fix:** combine translation + `NumberFormat`/`DateTimeFormatter`.

### Mistake 34 — Forgetting to escape apostrophes in MessageFormat

Unescaped quotes can treat placeholders as literals. **Fix:** test `''` and curly braces in translation tests.

### Mistake 35 — "Fixing" every JDK upgrade with a hardcoded pattern

Can unintentionally stop the UI from tracking real locale updates. **Fix:** distinguish live CLDR UI from fixed machine contracts.

### Mistake 36 — Not testing custom jlink runtimes

Missing locale data alters fallback compared to a full JDK. **Fix:** test the actual deployed runtime image.

### Mistake 37 — Treating locale data as static source code

CLDR can change without code changes. **Fix:** pin/record runtime versions and test release changes.

### Mistake 38 — Not separating display formatting from business validation

A nicely formatted localized value can still violate limits/rounding/currency rules. **Fix:** validate typed domain values before formatting.

## 17. Production deployment checklist

| Question | Verification rule |
| --- | --- |
| Where does Locale come from? | Clear precedence across user preference/Accept-Language/fallback |
| Is the runtime FORMAT default used accidentally? | Explicit locale factories in request code |
| Are Locale and timezone stored separately? | Explicit `ZoneId` |
| Is ISO `currencyCode` stored separately? | Never inferred solely from locale |
| How many fraction digits do numbers need? | Business rounding/precision policy |
| Are percentages handled as 0..1? | Consistent internal representation |
| Is localized input parsed? | Locale metadata and `ParsePosition`/validation |
| Are SHORT dates used for storage? | Convert to ISO/typed values |
| Does `DateTimeFormatter` match the temporal type? | Matching date/time fields and zone |
| Is `NumberFormat` shared across threads? | Per call/per thread/synchronized |
| Is `MessageFormat` used? | Test apostrophes/braces |
| Are Unicode spaces/RTL/digits handled? | Locale-specific visual QA |
| Which JDK provides CLDR data? | Record runtime/provider version |
| Is anything relying on COMPAT/JRE? | Avoid legacy providers |
| Is a custom `jlink` runtime used? | Verify sufficient locale data |
| Are product-supported locales tested? | `vi-VN`, `en-US`, `de-DE`, etc. |
| Are machine-to-machine protocols stable? | ISO/typed numbers/currency codes |
| Are there DST-sensitive events? | Test zone rules and ambiguous times |
| Is metadata sufficient for audit? | Locale/zone/currency/version as needed |

### 17.1. Priority regression test suite

1. Same amount formats differently in US and DE locales.
2. Parameterless `NumberFormat` matches the `FORMAT` default.
3. `Locale.DISPLAY` can differ from `FORMAT`; do not merge them.
4. Numeric value round-trips semantically through formatter → parser in tested cases.
5. Input with trailing text is detected.
6. Currency formatter displays using the transaction's currency code.
7. Percent formatter uses proper ratio values.
8. US/DE date locales differ in style; ISO date remains stable.
9. `DateTimeFormatter.withLocale` returns a new instance.
10. Same `Instant` across two zones keeps the same instant and changes wall time.
11. `MessageFormat` apostrophe escaping works properly.
12. Thread pools do not share mutable `NumberFormat`/`MessageFormat` unsafely.
13. JDK/CLDR upgrades undergo review of legitimate formatting shifts.
14. UI handles NBSP/narrow NBSP, RTL, and diverse scripts.
15. Compact runtimes bundle `jdk.localedata` for the supported scope.
16. Localized display strings are never used as DB keys or signatures.

## 18. Self-check questions

**Question 1.** Is Locale a timezone?

**Answer:** No. Locale determines display conventions; `ZoneId` determines local clock/offset from an `Instant`.

**Question 2.** Are `Locale.getDefault()` and `Locale.getDefault(Locale.Category.FORMAT)` always identical?

**Answer:** Not necessarily, especially when the app or OS configures category-specific defaults.

**Question 3.** Which default does `NumberFormat.getNumberInstance()` use?

**Answer:** Default `Locale.Category.FORMAT`.

**Question 4.** Should `Locale.setDefault` be used for each user request?

**Answer:** No. It mutates process-wide global state and easily affects other requests.

**Question 5.** What does `Locale.forLanguageTag("vi-VN")` provide?

**Answer:** Creates a `Locale` from a BCP 47 tag; still requires validation/fallback against the product's supported list.

**Question 6.** Why shouldn't locale grouping separators be hard-coded?

**Answer:** Locale data governs separators; Unicode spaces and CLDR updates can change output.

**Question 7.** How does `NumberFormat.getPercentInstance` interpret 0.125?

**Answer:** As a 12.5% ratio, formatted per locale conventions; do not pass `12.5` if you want `12.5%`.

**Question 8.** What should you do when a `vi-VN` user has a USD transaction?

**Answer:** Keep `currencyCode` `USD` separate, construct the currency formatter with display locale `vi-VN`, and set the actual currency; control precision/rounding separately.

**Question 9.** Why shouldn't `Currency.getSymbol` be used as an identifier?

**Answer:** Symbols are locale-dependent and can collide; store the ISO currency code.

**Question 10.** Can `NumberFormat.parse("1234xyz",pos)` succeed?

**Answer:** It can parse the prefix and stop before `"xyz"`; check `ParsePosition.getIndex` and domain grammar.

**Question 11.** Does `DateTimeFormatter.ofLocalizedDate(SHORT)` alter a `LocalDate`?

**Answer:** No. It formats the existing date into text; the underlying date value is unchanged.

**Question 12.** Is `DateTimeFormatter.withLocale` thread-safe?

**Answer:** `DateTimeFormatter` is immutable/thread-safe, and `withLocale` returns a reconfigured copy.

**Question 13.** Can Locale determine the user's current timezone?

**Answer:** No. You need an explicit `ZoneId`/preference or business location context.

**Question 14.** Does locale data remain 100% identical from JDK 8 to JDK 26?

**Answer:** No. JDK updates CLDR; localized strings/patterns can change. JDK 26 uses CLDR 48.

**Question 15.** Should `-Djava.locale.providers=COMPAT` be used on modern Java to preserve old UI output?

**Answer:** No. Legacy `COMPAT/JRE` provider data was removed in JDK 23; migrate to CLDR or define an explicit format contract when needed.

**Question 16.** Is `NumberFormat` thread-safe to share?

**Answer:** Not guaranteed; normally instantiate per thread/per call or synchronize.

**Question 17.** Does `MessageFormat` translate text inside its pattern automatically?

**Answer:** No. It formats arguments; translations come from `ResourceBundle`/translation services.

**Question 18.** Why must you write `You''ve` in a `MessageFormat` pattern?

**Answer:** To produce one literal apostrophe; a single quote acts as a quoting delimiter in patterns.

**Question 19.** Should localized `SHORT` dates be used in JSON APIs?

**Answer:** No, if a stable machine format is needed. Use ISO 8601/typed schemas and timezone/offset per data semantics.

**Question 20.** Can a countryless `Locale` determine a national default currency?

**Answer:** Not always. For money, specify `currencyCode` explicitly; do not assume language equals currency.

**Question 21.** Why didn't the demo print the German date verbatim?

**Answer:** Because localized text can change across CLDR/JDK releases; the demo tests semantics and cross-locale comparison. Golden outputs should pin versions if the product requires them.

**Question 22.** What happens if `NumberFormat` parses US-formatted input using a German locale?

**Answer:** It can fail or misinterpret separators. Keep input locale context or use a stable machine grammar.

**Question 23.** When a partner integration requires an exact fixed numeric string, should you use a localized factory or a pattern?

**Answer:** Use an agreed wire-format/pattern/schema with explicit rounding and symbols. Localized factories are for human-facing output following current conventions.

**Question 24.** How do CLDR and tzdb differ?

**Answer:** CLDR holds language/region display data; tzdb holds timezone/DST rules. Locale and timezone must be managed separately.

**Question 25.** Why test on the production runtime rather than only on a laptop?

**Answer:** JDK/provider/CLDR versions, timezone databases, OS settings, and runtime-image locale coverage can all differ.

## 19. Summary

- **`Locale` is a display-convention identifier**, not a timezone, transaction currency, or frozen snapshot of all format data.
- **`Locale.Category.FORMAT`** is the default category for number/date/currency formatting; **`DISPLAY`** is for locale/UI names. Multi-user JVM backends should pass locales **explicitly** per request.
- **`NumberFormat`**, `DecimalFormat`, `DecimalFormatSymbols`, and `Currency` render numbers, percentages, and money; precision/rounding/currencyCode rules remain the application's responsibility.
- **`DateTimeFormatter.ofLocalizedDate/Time/DateTime`** combines `FormatStyle` and `withLocale`; formatters are immutable and safe to reuse. **`ZoneId`** still must be specified separately.
- **`NumberFormat.parse` can be lenient or parse prefixes**; if canonical validation is required, checking non-null alone is insufficient.
- **`MessageFormat`** combines messages with number/date subformats, while translation content and apostrophe quoting require separate testing.
- **CLDR locale data is not static across JDK releases**: Oracle JDK 26 uses CLDR 48, and legacy `COMPAT/JRE` providers were removed in JDK 23+.
- **Format by current locale data for UI**, and use **ISO/typed numbers/currency codes** for durable storage and data exchange.
- **The runnable Java 8 demo was verified** for `FORMAT` default, US/DE number/date variation, parser prefixes, currencies, timezone, `MessageFormat`, and an explicit decimal profile.
- All key APIs and practices **remain applicable today**, adhering to the principle of presenting non-legacy knowledge.

### Official references

- [Oracle Java SE 8 — Locale, Categories, and BCP 47](https://docs.oracle.com/javase/8/docs/api/java/util/Locale.html)
- [Oracle Java SE 8 — Locale.Category](https://docs.oracle.com/javase/8/docs/api/java/util/Locale.Category.html)
- [Oracle Java SE 8 — NumberFormat](https://docs.oracle.com/javase/8/docs/api/java/text/NumberFormat.html)
- [Oracle Java SE 8 — DecimalFormat](https://docs.oracle.com/javase/8/docs/api/java/text/DecimalFormat.html)
- [Oracle Java SE 8 — DecimalFormatSymbols](https://docs.oracle.com/javase/8/docs/api/java/text/DecimalFormatSymbols.html)
- [Oracle Java SE 8 — Currency](https://docs.oracle.com/javase/8/docs/api/java/util/Currency.html)
- [Oracle Java SE 8 — DateTimeFormatter](https://docs.oracle.com/javase/8/docs/api/java/time/format/DateTimeFormatter.html)
- [Oracle Java SE 8 — FormatStyle](https://docs.oracle.com/javase/8/docs/api/java/time/format/FormatStyle.html)
- [Oracle Java SE 8 — MessageFormat](https://docs.oracle.com/javase/8/docs/api/java/text/MessageFormat.html)
- [Oracle Java SE 8 — ResourceBundle](https://docs.oracle.com/javase/8/docs/api/java/util/ResourceBundle.html)
- [Oracle Java SE 26 — LocaleServiceProvider and CLDR versions](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html)
- [Oracle JDK 26 — Supported Locales](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html)
- [Oracle JDK 8 → JDK 26 Migration Guide — Locale Data](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html)
- [Oracle Java SE 26 — NumberFormat](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html)
