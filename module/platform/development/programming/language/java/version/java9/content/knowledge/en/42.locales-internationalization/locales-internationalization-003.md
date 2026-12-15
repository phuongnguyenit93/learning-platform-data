# Testing Locale-Sensitive Date, Number, and Currency Formatting in Java

## 1. Objectives

A single data value can be displayed differently depending on the user's language and region. For example, the same number `1234567.89` can appear as `1,234,567.89` in `en-US` but as `1.234.567,89` in `de-DE`. Dates can change day–month–year order and month names; currencies also vary in symbols, symbol placement, whitespace, and decimal places.

After this article, you will be able to:

- Choose explicit `Locale` values and build a test matrix covering multiple regions.
- Test date formatting with `java.time`; numbers and currencies with `NumberFormat`, `Currency`, and `BigDecimal`.
- Verify both display strings and parsing strings back to the original value (`round-trip`), under the right conditions.
- Distinguish application bugs from locale/CLDR data differences across JDK versions.
- Write maintainable automated tests without assuming every locale uses the same dots, commas, `$` symbols, or spaces.

**Technology scope:** `Locale`, `java.time.format.DateTimeFormatter`, `java.text.NumberFormat`, `java.util.Currency`, and `BigDecimal` continue to be used in modern Java. The standalone program below is compatible with Java 9+ syntax (`List.of` was introduced in Java 9), so it can be compiled on JDK 17/21 or newer. For new code, prefer `java.time` for dates and times.

## 2. Separating Data from Presentation

| Component | What does it represent? | Rules when testing |
| --- | --- | --- |
| `LocalDate` | A calendar date in ISO chronology, without a time zone | Fix a specific date; use `DateTimeFormatter` with the selected `Locale` |
| `Instant` and `ZoneId` | A global point in time and a time zone used for display | When testing *date-time*, fix both the instant and `ZoneId`; `Locale` does not replace a time zone |
| `BigDecimal` | A decimal value, suitable for representing monetary amounts | Construct from strings such as `new BigDecimal("1234.50")`; do not construct money from `double` |
| `Locale` | Presentation rules by language/region, e.g., `vi-VN`, `en-US` | Pass explicitly to formatters; do not depend on `Locale.getDefault()` |
| `Currency` | Currency unit by ISO 4217 code, e.g., `USD`, `EUR`, `JPY`, `VND` | Fix the currency unit independently of the locale; do not infer the currency code from the display symbol |

A locale may be associated with a default currency in a region, but that is not necessarily the transaction currency. For example, a Vietnamese interface can still display amounts in **USD**. Keep `BigDecimal amount` and `String currencyCode` separate in business data; format only at the UI boundary.

Appropriate APIs:

- Dates: `DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG).withLocale(locale)`, then `format` or `LocalDate.parse`.
- Numbers: `NumberFormat.getNumberInstance(locale)`, configuring grouping and fraction digits as required.
- Currencies: `NumberFormat.getCurrencyInstance(locale)`, `setCurrency(Currency.getInstance("USD"))`, then adjust the fraction digits.
- `Currency.getDefaultFractionDigits()` usually returns `2` for USD/EUR, `0` for JPY/VND, and may return `-1` for special currencies without a defined minor unit. Business rounding rules must still be decided separately.

**Easy-to-miss detail:** `NumberFormat.setCurrency(...)` **does not automatically update** `minimumFractionDigits` and `maximumFractionDigits`. If you switch a formatter defaulting to VND over to USD without resetting those two values, the output may lose USD's two decimal places.

## 3. Designing the Locale and Test Data Matrix

Do not test only on one machine with a default locale. Select cases representing diverse conventions:

| Locale | Testing focus |
| --- | --- |
| `vi-VN` | Grouping/decimal separators, Vietnamese date formatting, VND typically has no fractional digits |
| `en-US` | Numbers typically use comma grouping and dot decimal; textual month names in long dates |
| `de-DE` | Number separator conventions different from `en-US`, German date order and month names |
| `fr-FR` | Decimal comma; grouping separator may be a narrow non-breaking Unicode space (`U+202F`) |
| `ja-JP` | Japanese-style dates and month/day labels; JPY typically has 0 fractional digits |

Suggested test dataset:

- **Dates:** `2026-11-07`, plus `2028-02-29` (leap day), `2026-12-31` (year boundary).
- **Numbers:** `1234567.89` to observe grouping and decimal separator; `0`, `-1234.50`, and `0.005` to catch negative sign bugs, zero handling, and precision/rounding issues.
- **Money:** `1234.50 USD`, `1234.50 EUR`, `1234 JPY`, and `1234 VND`; verify currency code and displayed digit counts according to agreed rules.
- **Unusual inputs:** empty strings, strings with trailing characters, separators from the wrong locale, negative numbers, Unicode whitespace characters.

Each test case should define a **fixed input**, **locale**, **currency (if any)**, **formatting rules**, **expected outcome**, and **environment conditions**. If the product requires exact character-for-character strings, the JDK and locale data source must also be controlled.

## 4. Three Levels of Assertions to Use

1. **Data invariants:** Formatting a date and parsing it back with the same formatter must return the original date. For numbers that are not rounded, the parsed value must equal the input value. This is a `round-trip` test.
2. **Presentation rules committed by the product:** For instance, specifically `en-US` must display `1,234.50` and `de-DE` must display `1.234,50` for the same number with exactly two decimal digits. Only hardcode exact string expectations for confirmed cases with a controlled execution environment.
3. **Input handling safety:** When parsing numbers, verify that the entire string was consumed using `ParsePosition`. A partial parse success does not mean the whole input is valid. For financial forms, add business-level validation because `NumberFormat` can parse quite permissively.

Do not compare strings after calling `replace(",", ".")` or stripping all whitespace: doing so destroys the meaning of grouping, decimal separators, and Unicode whitespace. Do not force different locales to always produce different strings: some locale pairs share display conventions.

## 5. Standalone Test Program

Save **all** of the following code into a file named `LocaleFormattingChecks.java`. The code uses one date value, one decimal number, and three currencies, testing five locales. Each call creates a fresh formatter so it is not affected by configuration state from another run.

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Currency;
import java.util.List;
import java.util.Locale;

public class LocaleFormattingChecks {
    private static final LocalDate DATE = LocalDate.of(2026, 11, 7);
    private static final BigDecimal NUMBER = new BigDecimal("1234567.89");

    public static void main(String[] args) {
        List<Locale> locales = List.of(
                Locale.forLanguageTag("vi-VN"),
                Locale.US,
                Locale.GERMANY,
                Locale.FRANCE,
                Locale.JAPAN
        );

        Currency usd = Currency.getInstance("USD");
        Currency jpy = Currency.getInstance("JPY");
        Currency vnd = Currency.getInstance("VND");

        for (Locale locale : locales) {
            String dateText = checkDate(locale);
            String numberText = checkNumber(locale);
            String usdText =
                    checkCurrency(locale, usd, new BigDecimal("1234.50"));

            checkCurrency(locale, jpy, new BigDecimal("1234"));
            checkCurrency(locale, vnd, new BigDecimal("1234"));

            System.out.printf(
                    "%s | date=%s | number=%s | USD=%s%n",
                    locale.toLanguageTag(), dateText, numberText, usdText
            );
        }

        System.out.println("PASS: 5 locales, 5 checks per locale");
    }

    private static String checkDate(Locale locale) {
        DateTimeFormatter formatter = DateTimeFormatter
                .ofLocalizedDate(FormatStyle.LONG)
                .withLocale(locale);

        String text = DATE.format(formatter);
        LocalDate parsed = LocalDate.parse(text, formatter);

        if (!DATE.equals(parsed)) {
            throw new AssertionError(
                    "Date failed for " + locale + ": " + text
            );
        }
        return text;
    }

    private static String checkNumber(Locale locale) {
        NumberFormat formatter = NumberFormat.getNumberInstance(locale);
        formatter.setGroupingUsed(true);
        formatter.setMinimumFractionDigits(2);
        formatter.setMaximumFractionDigits(2);

        String text = formatter.format(NUMBER);
        checkNumberRoundTrip(formatter, text, NUMBER, locale);
        return text;
    }

    private static String checkCurrency(
            Locale locale, Currency currency, BigDecimal amount) {
        NumberFormat formatter = NumberFormat.getCurrencyInstance(locale);
        formatter.setCurrency(currency);

        int digits = currency.getDefaultFractionDigits();
        if (digits >= 0) {
            formatter.setMinimumFractionDigits(digits);
            formatter.setMaximumFractionDigits(digits);
        }

        if (!currency.equals(formatter.getCurrency())) {
            throw new AssertionError("Wrong currency for " + locale);
        }

        String text = formatter.format(amount);
        checkNumberRoundTrip(formatter, text, amount, locale);
        return text;
    }

    private static void checkNumberRoundTrip(
            NumberFormat formatter, String text,
            BigDecimal expected, Locale locale) {
        ParsePosition position = new ParsePosition(0);
        Number parsed = formatter.parse(text, position);

        boolean valid = parsed != null
                && position.getErrorIndex() < 0
                && position.getIndex() == text.length()
                && Math.abs(parsed.doubleValue()
                            - expected.doubleValue()) < 0.000001d;

        if (!valid) {
            throw new AssertionError(
                    "Number failed for " + locale + ": " + text
            );
        }
    }
}
```

Compile and run in the directory containing the source file:

```bash
javac -encoding UTF-8 LocaleFormattingChecks.java
java LocaleFormattingChecks
```

The program prints five observation lines, each containing the locale, formatted date, number, and USD amount. The exact strings (especially spaces, USD symbol, and month names) may vary depending on the JDK's locale data. **If all checks pass, the last line is always:**

```text
PASS: 5 locales, 5 checks per locale
```

**Explanation of the checks:**

- `checkDate` verifies that the `LocalDate` obtained from `format → parse` equals the original ISO date.
- `checkNumber` sets two decimal places and then parses the number back. Because standard `NumberFormat.parse` can return `Double`/`Long`, the illustrative check uses a small tolerance; **do not use floating-point comparisons like this to decide payment amounts**.
- `checkCurrency` enforces the transaction currency code and configures the corresponding fractional digits. The JPY/VND cases use integer amounts so no discrepancies arise from display rounding.
- `ParsePosition.getIndex() == text.length()` checks that the parser consumed the entire string. This is a *full consumption* check, not a replacement for a strict input validator tailored to input requirements.
- If an assertion fails, the program throws `AssertionError` and does not print the `PASS` line.

## 6. Putting Concrete Expectations into JUnit 5

Round-trip checks are generally more resilient across JDK upgrades. However, if the product design **requires** an exact display format for a locale, test the corresponding string. The following example test class uses JUnit Jupiter with `junit-jupiter-params` already present in the project's test configuration. This is a **JUnit test class**, run by the project's test runner rather than as a standalone `main` program.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

class LocaleFormattingContractTest {
    @ParameterizedTest
    @ValueSource(strings = {
            "vi-VN", "en-US", "de-DE", "fr-FR", "ja-JP"
    })
    void dateRoundTrips(String languageTag) {
        Locale locale = Locale.forLanguageTag(languageTag);
        DateTimeFormatter formatter = DateTimeFormatter
                .ofLocalizedDate(FormatStyle.LONG)
                .withLocale(locale);
        LocalDate date = LocalDate.of(2028, 2, 29);

        String formatted = formatter.format(date);

        assertEquals(date, LocalDate.parse(formatted, formatter));
    }

    @ParameterizedTest
    @CsvSource({
            "en-US, '1,234.50'",
            "de-DE, '1.234,50'"
    })
    void numberUsesApprovedDisplay(
            String languageTag, String expected) {
        Locale locale = Locale.forLanguageTag(languageTag);
        NumberFormat formatter = NumberFormat.getNumberInstance(locale);
        formatter.setGroupingUsed(true);
        formatter.setMinimumFractionDigits(2);
        formatter.setMaximumFractionDigits(2);

        assertEquals(
                expected,
                formatter.format(new BigDecimal("1234.50"))
        );
    }
}
```

The first test protects date values across multiple locales. The second test protects an **approved display contract** for `en-US` and `de-DE`. If the JDK/CLDR version changes and snapshots start diverging, verify whether the change is linguistically valid before updating the expected values. Do not copy expectations from screenshots on another machine without knowing the environment.

For CI pipelines, pin the JDK version used to approve display contracts; after upgrading the JDK, re-run the locale matrix. Use fixed dates and numbers so results do not depend on when the tests run.

## 7. Testing Dates and Date-Times: Key Distinctions

**Date only:** `LocalDate` contains no offset or time zone. `Locale` affects the formatting pattern, month names, and presentation, not shifting the underlying date to another time zone. `FormatStyle.SHORT` may use a two-digit year in some locales; when less ambiguous round-tripping is needed, prefer testing `LONG`/`MEDIUM` and configure the parser to match the input.

**With instant and time:** if the input is an `Instant`, convert it to a `ZonedDateTime` using a specific `ZoneId` (such as `Asia/Ho_Chi_Minh` or `Europe/Berlin`) before formatting by locale. The same `Instant` can fall on different local dates when changing time zones. Date-time tests should cover day boundaries, offsets/DST in regions with clock changes, and timestamps near year transitions. Do not rely on `ZoneId.systemDefault()` if you expect CI to reproduce results.

**Values exchanged between systems:** use a structured representation or ISO 8601 for machine-readable data, such as `DateTimeFormatter.ISO_LOCAL_DATE`; reserve localized formats for user screens and documents. Do not parse an arbitrary date string with a different locale than the one used to generate it.

## 8. Testing Numbers and Currencies: Precision and Rounding

**Grouping and decimal separators:** although `en-US` and `de-DE` make a good pair to illustrate separators, never hardcode or guess separator characters from a fixed assumption. In particular, many locales use `U+00A0` (NBSP) or `U+202F` (NNBSP) as grouping whitespace in numbers/currencies. A common mistake is a test where two strings look identical on screen but actually differ in code points.

**Negative numbers, zero, and very large numbers:** add tests for `-1234.50`, `0`, and large values to catch missing signs, wrong grouping, or precision loss. When parsing numeric input needs to **preserve exact `BigDecimal` values**, check whether the implementation is `instanceof DecimalFormat`, enable `DecimalFormat.setParseBigDecimal(true)`, and parse with `ParsePosition`. Do not cast to `DecimalFormat` unconditionally: a `NumberFormat` provider may return a different implementation class.

**Rounding:** formatting may round the displayed number. To display two digits for `1234.567`, decide the business rule upfront (such as `RoundingMode.HALF_EVEN` or a specific accounting rule) and the expected value after rounding. Do not expect parsing a rounded string to return the unrounded original value. Never mix monetary calculations with `double`, even when the formatter prints exactly two digits.

**Currency codes and symbols:** the USD symbol may appear as `$`, `US$`, or another form depending on the locale and JDK data. Never use the display symbol to identify the transaction currency; check `Currency.getCurrencyCode()` or the currency code stored in data. Test separately for currencies with `0` fractional digits such as JPY/VND, currencies with `2` digits such as USD/EUR, and the system's actual rounding policy.

## 9. Common Failures and How to Address Them

| Symptom | Common cause | Fix / test approach |
| --- | --- | --- |
| Tests pass only on a developer's machine | Using default locale or default time zone | Fix `Locale`; for instants, fix both `Instant` and `ZoneId` |
| USD loses `.50` when displayed in some regions | Calling `setCurrency("USD")` without setting fraction digits | Set `minimumFractionDigits` and `maximumFractionDigits` per contract/currency |
| `fr-FR` test fails even though it looks identical to expected | ASCII space vs. NBSP/NNBSP difference | Inspect Unicode code points; do not arbitrarily trim/replace |
| Parser accepts `"1,234xyz"` | Parse consumed only a prefix of the string | Use `ParsePosition` to verify the full string was consumed, combined with stricter validation |
| Off by a few cents or failed money comparisons | Creating `BigDecimal` from `double`, or comparing already-rounded values | Use `BigDecimal(String)`; compare by scale and business rounding rules |
| Date/currency snapshot tests break after JDK upgrade | Locale/CLDR data source or regional conventions changed | Keep value-invariant tests; review exact snapshots against the deployed JDK |
| Shared formatter corrupts data under parallel runs | Sharing mutable `NumberFormat` across threads | Create a separate formatter per thread/operation or synchronize access |
| Currency string mistaken for another currency | Relying only on symbol instead of ISO code | Store/pass `Currency` or ISO code separately from display text |

When investigating Unicode issues, `formatted.codePoints()` can be used to inspect each code point in hexadecimal; this helps spot non-breaking spaces, Unicode minus signs, or digits from another numbering system. For real UIs, also check fonts and copy/paste behavior, as pure Java tests do not catch every rendering issue.

## 10. Acceptance Checklist

- [ ] Test dates, numbers, monetary amounts, and currency codes are fixed, with boundary test cases.
- [ ] `Locale` is passed directly; date-time cases have an explicit `ZoneId`.
- [ ] At least one locale uses separators different from `en-US` and one uses non-ASCII scripts/Unicode characters.
- [ ] Dates round-trip back to the exact `LocalDate`; unrounded numbers round-trip to an equivalent value.
- [ ] All parses are checked for trailing unparsed characters; external input is validated per product requirements.
- [ ] Currencies follow ISO codes; fraction digits and rounding policy are defined.
- [ ] Exact string expectations are used only for deliberate display contracts; JDK/locale-data is managed where snapshots matter.
- [ ] `double` is not used for monetary math and mutable formatters are not shared across threads.
- [ ] Automated tests run after formatter changes, JDK upgrades, or adding supported languages/regions.

## Official API Documentation

- [DateTimeFormatter — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [NumberFormat — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/NumberFormat.html)
- [DecimalFormat — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/DecimalFormat.html)
- [Currency — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Currency.html)

Treat **correct data values, correct currency, and approved display rules** as three distinct acceptance criteria. This testing approach enables i18n expansion while still identifying real regressions when JDK locale data changes.