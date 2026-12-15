# Testing Vietnamese Text and Avoiding Machine-Dependent Format Strings

In multilingual applications, the same date, monetary amount, or message can be presented differently depending on `Locale`, time zone, JDK localization data, and encoding. This guide shows how to write Vietnamese (`vi-VN`) tests that run reliably on personal machines, CI, and servers—even when the operating system is not configured for Vietnamese. The examples use Java APIs that remain appropriate today; the main program compiles on Java 17 and later.

## 1. Objectives and Java 9 Context

After this lesson, you will be able to:

- Verify Vietnamese accented strings across UTF-8 and equivalent Unicode forms without losing data meaning.
- Distinguish **business values** from **localized display strings** and from **translations owned by the development team**.
- Pass `Locale`, `ZoneId`, `Currency`, `Charset`, and fixed instants explicitly, avoiding tests that depend on host machine configuration.
- Write assertions for numbers, money, dates, and translations matching the product's actual contract, knowing when exact format string matching should or should not be used.
- Run Vietnamese tests across multiple JVM default configurations and diagnose CI discrepancies.

**Java 9 relevance:** JDK 9 prioritized CLDR (Common Locale Data Repository) data for many locale services. Some date, number, and localized name formatting results may differ from earlier JDKs; CLDR also continues to be updated in subsequent JDK releases. Also starting in Java 9, *property resource bundles* read UTF-8 by default. Both changes remain relevant today: do not treat a single JDK version's formatted literals as a universal oracle across all runtimes, and manage the encoding of Vietnamese resources explicitly.

## 2. Separating Three Layers of Data When Testing

| Layer | Example | What to verify |
| --- | --- | --- |
| Business data | `BigDecimal("123456.50")`, `LocalDate`, `Instant`, `Currency("VND")` | Numbers, dates, instants, currency codes, and rounding rules are accurate |
| User presentation | Grouped numbers, dates with month names, money with symbols | Right Locale, right time zone, meaningful display per UI requirements |
| Application-owned text | `"Xin chào, Lan!"`, error messages, Vietnamese labels | Spelling/accents, phrasing, translation keys, parameters, and fallback |

A `NumberFormat` can output two different strings from the same number while both are valid for the corresponding Locale. The same holds for `DateTimeFormatter`. By contrast, a hand-written translated string `"Xin chào, Lan!"` owned by the product team can be asserted character for character.

**Principle:** keep strongly typed values inside the program; format only at the display boundary. Service-to-service APIs should use machine-to-machine contract data, such as JSON numbers or ISO 8601 for appropriate timestamps, rather than user-facing formatted number/date strings.

## 3. Why Do Results Vary Across Machines?

There are at least six independent sources of variation:

1. `Locale.getDefault()`, and especially `Locale.getDefault(Locale.Category.FORMAT)`, is initialized by the JVM from the startup environment and can change at runtime. Methods without a `Locale` parameter such as `NumberFormat.getInstance()` typically use the default `FORMAT` Locale. `System.out.printf(...)` is also Locale-sensitive.
2. `ZoneId.systemDefault()` reflects the host machine's time zone. The same `Instant` can be different calendar dates in UTC and in Vietnam. **Locale is not synonymous with time zone.**
3. Encoding: when crossing files, byte streams, HTTP, or external systems, use `StandardCharsets.UTF_8` wherever exact reproducibility is required. Do not assume the default charset is identical across all JVM versions/configurations.
4. CLDR/provider data can change date patterns, decimal marks, grouping separators, non-breaking spaces, currency symbols, or display names. These values are not immutable constants controlled by the application.
5. `ResourceBundle` can fall back when a Vietnamese bundle is missing. The application still displays text, but in the wrong language.
6. Unicode has precomposed strings and decomposed strings with combining marks that look identical visually, while `String.equals` compares exact code units.

**Good test design:** pass the user's `Locale` into formatting APIs; pass the display context's `ZoneId`; inject a `Clock` into time-dependent logic; specify encoding when converting to bytes. Avoid calling `Locale.setDefault(...)` to alter the environment in tests running in parallel, because defaults are JVM-wide shared state.

## 4. Self-Contained Java 17+ Example Without External Libraries

Create a file named **`VietnameseLocaleChecks.java`** saved as UTF-8. The program contains 10 checks covering Locale, Vietnamese text, Unicode, numbers, dates, time zones, currency, and technical keys.

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Currency;
import java.util.Locale;

public final class VietnameseLocaleChecks {
    private static final Locale VI = Locale.forLanguageTag("vi-VN");
    private static final ZoneId VN_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    private static int passed;

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
        passed++;
    }

    private static NumberFormat vndFormatter(Locale locale) {
        NumberFormat formatter = NumberFormat.getCurrencyInstance(locale);
        formatter.setCurrency(Currency.getInstance("VND"));
        return formatter;
    }

    public static void main(String[] args) {
        // 1. Locale vi-VN is created via a BCP 47 language tag.
        check("vi".equals(VI.getLanguage()) && "VN".equals(VI.getCountry()),
                "Locale vi-VN");

        // 2. Converting through UTF-8 bytes preserves Vietnamese accents.
        String name = "Tiếng Việt: Tết, Đà Nẵng, Nguyễn Thị Ánh";
        byte[] utf8 = name.getBytes(StandardCharsets.UTF_8);
        check(name.equals(new String(utf8, StandardCharsets.UTF_8)),
                "UTF-8 round-trip");

        // 3–4. Precomposed characters and combining marks have different representations.
        String composed = "\u1EAF";
        String decomposed = "a\u0306\u0301";
        check(!composed.equals(decomposed), "Raw Unicode differs");
        check(Normalizer.normalize(composed, Normalizer.Form.NFC)
                .equals(Normalizer.normalize(decomposed, Normalizer.Form.NFC)),
                "NFC equivalence");

        // 5. Verify numeric semantics without hardcoding grouping/decimal separators.
        NumberFormat numberFormat = NumberFormat.getNumberInstance(VI);
        double amount = 1234567.5;
        String numberText = numberFormat.format(amount);
        ParsePosition position = new ParsePosition(0);
        Number parsedNumber = numberFormat.parse(numberText, position);
        check(parsedNumber != null
                && position.getIndex() == numberText.length()
                && Math.abs(parsedNumber.doubleValue() - amount) < 0.0000001,
                "Number semantic round-trip");

        // 6. Format and re-parse date with the same explicit Locale.
        LocalDate date = LocalDate.of(2026, 11, 7);
        DateTimeFormatter dateFormat =
                DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG).withLocale(VI);
        check(date.equals(LocalDate.parse(dateFormat.format(date), dateFormat)),
                "Localized date round-trip");

        // 7. Specify the time zone instead of using the CI machine's time zone.
        Instant moment = Instant.parse("2026-11-07T00:00:00Z");
        check(moment.atZone(VN_ZONE).getHour() == 7, "Explicit zone");

        // 8. Machine-to-machine format is explicitly defined via ISO.
        check("2026-11-07T00:00:00Z"
                .equals(DateTimeFormatter.ISO_INSTANT.format(moment)),
                "Stable ISO instant");

        // 9. Currency has code VND, without hardcoding symbol or spacing.
        Currency vnd = Currency.getInstance("VND");
        String shownMoney = vndFormatter(VI).format(new BigDecimal("123456"));
        check("VND".equals(vnd.getCurrencyCode()) && !shownMoney.isBlank(),
                "VND presentation");

        // 10. Technical keys should be processed using Locale.ROOT.
        check("admin".equals("ADMIN".toLowerCase(Locale.ROOT)),
                "Stable technical key");

        System.out.println("PASS: " + passed + " checks");
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 VietnameseLocaleChecks.java
java VietnameseLocaleChecks
```

Stdout when all checks pass:

```text
PASS: 10 checks
```

Test the same program under two different default configurations. Note that JVM `-D` options go before the class name:

```bash
java -Duser.language=vi -Duser.country=VN -Duser.timezone=Asia/Ho_Chi_Minh VietnameseLocaleChecks
java -Duser.language=en -Duser.country=US -Duser.timezone=UTC VietnameseLocaleChecks
```

Both runs must complete all 10 checks because the program does not rely on default Locale/time zone for the tested logic. This is a small check to catch hidden dependencies; a real system should extend testing to endpoints, persistence, and the UI.

### Explaining the key assertions

**Numbers:** the code does not assert `"1.234.567,5"` because it avoids locking separator characters to a specific CLDR version. `NumberFormat.parse(String)` can parse just a valid prefix; therefore, use `ParsePosition` and require `position.getIndex() == numberText.length()` to ensure no trailing junk remains. Round-tripping is meaningful when formatting precision preserves the value; for example, `.5` was chosen to avoid unwanted rounding.

**Dates:** use the same `DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG).withLocale(VI)` for both formatting and parsing, then compare `LocalDate`. The presentation pattern/wording may be updated by the JDK, while the business date must remain intact.

**Money:** `Currency.getInstance("VND")` identifies the currency code. Symbol display, ordering, spacing, and fractional digits can be governed by locale data. A currency `NumberFormat` may round according to the currency unit, so **do not** parse a formatted currency string and expect to always recover the exact original `BigDecimal`.

**Unicode:** `composed` and `decomposed` are not equal under `String.equals`, but after normalizing both to NFC they are equivalent. Normalization should only be applied if the text-processing contract requires it; source data sometimes needs to be preserved down to the exact code unit/byte.

## 5. Testing Vietnamese Unicode Thoroughly

Test data should include `"Nguyễn"`, `"Trường"`, `"Đặng"`, `"Đà Nẵng"`, `"Thừa Thiên Huế"`, `"ắ"`, `"ẫ"`, `"ỵ"`, `"đ/Đ"`, and Unicode combining-mark strings. For each case, define the expected behavior: exact storage/retrieval, search, name normalization, case conversion, display, or report export.

- **UTF-8:** compare data before and after `getBytes(StandardCharsets.UTF_8)` and `new String(..., StandardCharsets.UTF_8)`. For web/DB/file applications, check encoding configuration at every boundary rather than testing only in-memory strings.
- **NFC/NFD:** if the system treats two canonical Unicode representations as the same search value, normalize both sides before comparing. If exact input preservation is required, keep the original string and test verbatim round-tripping; do not silently normalize on save.
- **Vietnamese diacritics:** stripping accents can make distinct names or words collapse into the same string. `Normalizer` does not "remove accents" by default; if accent-insensitive search is needed, that is a separate feature that must be specified and tested.
- **Length:** `String.length()` counts UTF-16 code units, not user-perceived characters. Combining-mark strings or supplementary characters outside the BMP can make those counts differ. Length-limit tests need to clarify the product's unit of measurement.
- **Whitespace and rendering:** NBSP/narrow NBSP can legitimately appear in currency or number formatting. Do not blindly replace all whitespace with regular spaces just to make assertions pass; that can hide UX issues or corrupt text.
- **Case conversion:** process user names and user language according to locale/feature requirements. `toLowerCase(Locale.ROOT)` is appropriate for **technical keys**, and should not be treated as Vietnamese linguistic comparison rules in every scenario.

Distinguish **verifying application-owned content** (where exact matching of names and messages is warranted) from **verifying JDK-generated strings** (where semantic assertions or UI tests under a controlled runtime should be chosen).

## 6. Numbers and Money: Common Causes of Fragile Tests

Use the right API for each purpose: `NumberFormat.getNumberInstance(locale)`, `getPercentInstance(locale)`, `getCurrencyInstance(locale)`. Do not send Vietnamese user-formatted numbers (with grouping/decimal separators) across machine-to-machine APIs unless the contract defines such a format. Store numbers in numeric data types and separate parsing user input from formatting output.

| Scenario | Resilient test | Fragile test |
| --- | --- | --- |
| Total after tax | Compare `BigDecimal` value, defined scale, and `RoundingMode` | Compare currency strings from `NumberFormat` |
| VND currency | Verify `"VND"` code and business amount | Hardcode `₫` symbol and space position across all JDKs |
| Numbers entered from UI | Parse with declared Locale, use `ParsePosition`, verify entire input | Arbitrarily call `replace(",", ".")` or `replace(".", "")` |
| Percentages | Test numeric ratio before/after the specified formatting policy | Assume `%` always has the same spacing from the number |
| API payloads | Numeric type, JSON number, or decimal string per explicit schema | Send strings formatted with the server's Locale |

`NumberFormat` is a mutable stateful formatter (`setCurrency`, fraction digits configuration, etc.). Do not share a mutable instance across multiple threads without synchronization. In service code, create formatters per operation or choose a thread-safe design; `DateTimeFormatter`, by contrast, is immutable and safe to share.

When handling financial data requiring high precision, keep `BigDecimal` in the domain model; if parsing exact decimals via `DecimalFormat`, configure it to parse as `BigDecimal` (`setParseBigDecimal(true)`) and confirm full input consumption. Even so, a currency string rounded for display is not a source for recovering original accounting precision.

## 7. Dates and Times: Controlling Locale, ZoneId, and Clock

Three concepts to distinguish:

- `LocalDate`: a calendar date without a time zone.
- `Instant`: an absolute point on the timeline.
- `ZoneId`: rules converting an instant to local date/time, e.g., `Asia/Ho_Chi_Minh`.

`DateTimeFormatter.withLocale(VI)` selects localization data for display; it does **not** set the Vietnam time zone. For time information from an `Instant`, convert explicitly to the target display zone. For machine-to-machine communication, use the appropriate ISO format, such as `DateTimeFormatter.ISO_INSTANT` for `Instant`.

If logic depends on "today", do not call `LocalDate.now()` directly inside an uncontrollable function; inject a `Clock` so it is testable:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId vnZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-11-07T00:00:00Z"), vnZone);
LocalDate todayInVn = LocalDate.now(fixedClock);

if (!LocalDate.of(2026, 11, 7).equals(todayInVn)) {
    throw new AssertionError("Unexpected local date");
}
```

This is a snippet to place inside a method or test, **not** a standalone Java file. In production code, inject `Clock` and `ZoneId` from outside the business component.

A test suite should check at least two zones, such as `UTC` and `Asia/Ho_Chi_Minh`, especially around midnight boundaries. Do not use `new Date().toString()`, `ZoneId.systemDefault()`, or machine-default format output to build expected values for time logic. When the UI requires an exact character-for-character date string, write a dedicated presentation test and control the runtime/locale data version used for snapshots.

## 8. Testing Application Translations and Fallback

Application-authored messages are data you can assert exactly. Suppose two UTF-8 files exist on the classpath:

**`messages.properties`**

```properties
welcome=Hello, {0}!
```

**`messages_vi.properties`**

```properties
welcome=Xin chào, {0}!
```

The following code can be placed in a test method or `main` once both resources are on the classpath; this is an illustrative snippet depending on resource files, not a standalone program:

```java
import java.text.MessageFormat;
import java.util.Locale;
import java.util.ResourceBundle;

Locale vi = Locale.forLanguageTag("vi-VN");
ResourceBundle bundle = ResourceBundle.getBundle("messages", vi);

// Avoid tests accidentally accepting a translation that fell back to another language.
if (!"vi".equals(bundle.getLocale().getLanguage())) {
    throw new AssertionError("Vietnamese bundle was not selected");
}

String actual = new MessageFormat(bundle.getString("welcome"), vi)
        .format(new Object[] {"Lan"});
if (!"Xin chào, Lan!".equals(actual)) {
    throw new AssertionError("Wrong Vietnamese message: " + actual);
}
```

`messages_vi.properties` is a valid Vietnamese translation selectable for Locale `vi-VN` through the candidate locales mechanism. Matching `"Xin chào, Lan!"` exactly is appropriate because the team owns the phrasing. Checking `bundle.getLocale()` also catches situations where the `vi` bundle is missing and the system silently falls back to the default bundle.

**Encoding:** starting in JDK 9, `PropertyResourceBundle` reads UTF-8 by default with a fallback for legacy byte resources. This does not apply to all `.properties`-reading APIs (for example, `Properties.load(InputStream)` has its own encoding rule). Save resources as UTF-8, verify encoding in the build, and when encoding errors must be caught immediately, select the strict reading mode per specification.

Translation tests should cover: required keys, Vietnamese accents, placeholders `{0}`, `{1}` and argument types, unintended fallback, overly long labels causing UI overflow, and error messages when resources are missing. Merely asserting `getString(key) != null` does not prove a Vietnamese translation actually exists.

## 9. Casing, Comparison, Collation, and Technical Keys

For an ID or key used strictly in technical logic, `Locale.ROOT` produces consistent transformations across environments:

```java
String key = "ADMIN".toLowerCase(Locale.ROOT); // "admin"
```

For Vietnamese content meant for human readers, define specific comparison requirements: case sensitivity, accent sensitivity, NFC normalization, or accent-stripped search support. `String.compareTo()` uses code unit order and does not equal Vietnamese alphabetical sorting; `Collator.getInstance(Locale.forLanguageTag("vi-VN"))` can be used when business logic requires linguistic ordering. Test properties and product rules, avoiding freezing a single JDK's collation order list unless a controlled snapshot requirement exists.

Also avoid calling `Locale.setDefault(...)` in individual parallel JUnit tests to simulate users. `setDefault` mutates JVM-wide state. Pass `Locale` via dependencies or parameters; if an API relying on the default genuinely needs testing, isolate it in a separate JVM process or a strictly managed sequential test environment.

## 10. CI Test Matrix

| Test group | Recommended configuration | Pass criteria |
| --- | --- | --- |
| Vietnamese | `vi-VN`, UTF-8, `Asia/Ho_Chi_Minh` | Data preserves accents; displayed per passed Locale |
| Other locales | `en-US`, optionally `fr-FR` | No default `FORMAT` Locale leakage into `vi-VN` output |
| Time zones | `UTC` and `Asia/Ho_Chi_Minh` | Instant/date logic has accurate boundary tests |
| Unicode | Precomposed chars, combining marks, `đ/Đ`, multi-accent names | Comparison/storage/retrieval follow specified rules |
| Resources | Complete Vietnamese translations and intentionally missing key/bundle cases | Detects wrong fallback, mismatched messages, and parameters |
| JDK upgrades | Currently supported runtime and target upgrade version | Logic unchanged; CLDR changes reviewed at the presentation layer |

When CI tests fail, log environment information **for diagnostics**:

```java
System.out.println("java.version=" + System.getProperty("java.version"));
System.out.println("default FORMAT locale="
        + Locale.getDefault(Locale.Category.FORMAT));
System.out.println("system zone=" + java.time.ZoneId.systemDefault());
System.out.println("default charset=" + java.nio.charset.Charset.defaultCharset());
```

Do not use these lines as expected results or business configuration. If exact pixel/text snapshots are required for UI, document the JDK, Locale, and localization data version. During JDK upgrades, distinguish acceptable presentation updates from real product regressions.

A useful check is to run the same test suite with the JVM defaulting to Vietnamese and then to English while varying the time zone. If a test designed to depend only on passed Locale/Zone changes its outcome based on machine settings, look for API calls missing an explicit Locale/Zone or relying on the default charset.

## 11. Anti-Patterns and Alternatives

| Anti-pattern | Problem | Alternative |
| --- | --- | --- |
| `NumberFormat.getInstance()` then hardcoding separators | Uses default `FORMAT` Locale; CLDR data can change | `getNumberInstance(locale)`, check semantics |
| `String.format("%,.2f", n)` for API payloads | Output can depend on machine Locale | Use schema numeric types or `String.format(Locale.ROOT, ...)` for technical formatting |
| `NumberFormat.parse(...)` without checking trailing chars | Parser may accept a prefix and ignore trailing text | Use `ParsePosition` and verify full consumption |
| `new Date().toString()` as expected output | Depends on machine time zone/format | Explicit `Instant`, `ZoneId`, ISO when needed |
| `LocalDate.now()` in test logic | Coupled to the real-time clock | `Clock.fixed(...)` / inject `Clock` |
| `String.toLowerCase()` for system keys | Can depend on default Locale | `toLowerCase(Locale.ROOT)` |
| Asserting only `getString(...)` is non-null | Fallback can hide missing Vietnamese translations | Verify selected locale, key, and app-owned text |
| Stripping accents or replacing `,`/`.` globally | Destroys name/number meaning; breaks other locales | Define normalization/parsers per Locale |
| Calling `Locale.setDefault(...)` in parallel tests | Creates race conditions on JVM state | Pass `Locale`, or isolate the JVM |
| Sharing an unsynchronized mutable `NumberFormat` | Formatter is stateful and unsafe for concurrent use | Create local formatters or manage access deliberately |

## 12. Completion Checklist for a Vietnamese Feature

- [ ] UTF-8 test cases exist across relevant file/HTTP/DB boundaries; Vietnamese accents are preserved.
- [ ] Unicode NFC/NFD cases exist; policy for preserving verbatim vs. normalizing text is stated clearly.
- [ ] `Locale` is passed explicitly when formatting/parsing numbers, money, dates, and messages.
- [ ] `ZoneId`, `Instant`, `LocalDate`, and `Clock` are used for their proper roles, without relying on machine clock or time zone.
- [ ] Numbers/money retain business types and precision; UI formatting is strictly a presentation step.
- [ ] Assertions distinguish semantics from UI strings, avoiding blindly locking CLDR output across all JDKs.
- [ ] Vietnamese resource bundles have complete keys, placeholders, and accents without silent fallback.
- [ ] Tests pass consistently under two different default Locale/Zone configurations.
- [ ] If exact UI snapshots exist, the environment and review process for JDK/CLDR updates are defined.

## Official Documentation for Further Reading

- [JDK 9 Migration Guide – Use CLDR Locale Data by Default](https://docs.oracle.com/javase/9/migrate/)
- [JDK 9 Internationalization Enhancements – UTF-8 Properties Files](https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-9.htm)
- [Locale (Java SE 17)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html)
- [NumberFormat (Java SE 17)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/NumberFormat.html)
- [DateTimeFormatter (Java SE 17)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Normalizer (Java SE)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html)

**Key takeaway:** `vi-VN` is an output localization requirement, not a storage format. Good testing keeps business data accurate and application-owned Vietnamese text correct; formatting details supplied by the JDK are verified according to the product's actual commitment level.