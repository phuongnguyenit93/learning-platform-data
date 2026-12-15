# Keeping tests independent of the host machine's default `Locale` — Java 10+ and modern Java

## 1. Why does the same test pass on one machine and fail on another?

Consider a number-formatting helper:

```java
static String price(double value) {
    return String.format("%,.2f", value);
}
```

The test author expects:

```java
assertEquals("1,234.50", price(1234.5));
```

This may pass when the default environment uses US number formatting, yet fail if the environment uses German decimal conventions, where the corresponding string can be `1.234,50`.

**The bug lies in an implicit test assumption:** `String.format(String, Object...)` takes no explicit `Locale` and depends on the **default formatting Locale**. The test is implicitly testing the runner machine's configuration rather than solely testing application logic.

A similar problem arises with letter casing:

```java
String key = "TITLE".toLowerCase();
```

In many locales, the result is `title`. Yet in the Turkish locale, the letter `I` has special lowercasing rules, so `"TITLE".toLowerCase()` can produce `tıtle` — whose second character is a **dotless i** (`ı`, U+0131) rather than `i`.

For protocol keys, configuration codes, and technical field names, this is a real bug, not merely a UI difference.

**Lesson goal:** write applications and tests whose outcomes **are governed by inputs and declared rules**, rather than depending on the default language/region of a laptop, server, CI runner, or container.

This lesson belongs to **Locale in applications** in the Java 10 module. `Locale` and the APIs used here existed prior to Java 10 yet **apply fully in modern Java**; they are not presented as features newly introduced only in Java 10.

## 2. Learning objectives

You will learn how to:

1. Explain `Locale.getDefault()`, `Locale.getDefault(Locale.Category.FORMAT)`, and `DISPLAY`.
2. Distinguish tests of **pure logic** from tests that accidentally assert OS/JVM configuration.
3. Pass explicit `Locale` arguments to `String.format`, `NumberFormat`, `DecimalFormatSymbols`, `DateTimeFormatter`, and other region-sensitive APIs.
4. Use `Locale.ROOT` for language-independent technical operations, especially normalizing keys with `toLowerCase`/`toUpperCase`.
5. Use `Locale.US`, `Locale.GERMANY`, or appropriate business locales when testing numeric UIs.
6. Separate **Locale** from **Charset**, **`ZoneId`/`Clock`**, and **Currency**, avoiding sneaking other dependencies into tests.
7. Parse numbers from locale-formatted text, verify the entire input is consumed, and use `BigDecimal` when needed.
8. Test locale-aware behavior across multiple locales **without mutating JVM-wide state**.
9. Recognize when to assert literal strings versus semantic properties because CLDR/providers can change.
10. Isolate and restore state when genuinely forced to test legacy code that relies on the default locale.
11. Avoid race conditions during parallel test execution; understand how to use JUnit Jupiter's resource locking mechanism.
12. Run the same tests on JVMs with different default locales without modifying source code.

## 3. What is `Locale`, and when is there a "default"?

`java.util.Locale` describes language, region, script, and extension options that can affect text, date-time, number, display-name formatting, and certain character-case operations.

Examples:

```java
Locale us = Locale.US;
Locale germany = Locale.GERMANY;
Locale turkish = Locale.forLanguageTag("tr-TR");
Locale neutral = Locale.ROOT;
```

This is an illustrative snippet inside a method with `import java.util.Locale`.

- `Locale.US`: English in the United States.
- `Locale.GERMANY`: German in Germany.
- `Locale.forLanguageTag("tr-TR")`: Turkish in Turkey.
- `Locale.ROOT`: **neutral locale, tied to no specific language or region**.

### JVM Default Locale

When an API is not passed a `Locale`, it typically falls back to an appropriate default locale:

```java
Locale current = Locale.getDefault();
```

The initial default locale is determined when the JVM starts based on system environment and configuration. An application can also change the default at runtime via `Locale.setDefault(...)`.

**There is no guarantee** that developer machines, CI, user machines, and container images share the same default Locale. Therefore do not design tests relying on English strings or period decimals simply because your local machine produces them.

### Reading properties of a Locale

```java
Locale locale = Locale.forLanguageTag("de-DE");
System.out.println(locale.getLanguage()); // de
System.out.println(locale.getCountry());  // DE
```

A Locale is **convention configuration data**, not a mandatory global variable. Most logic can receive `Locale` as a parameter instead of reading the default implicitly.

## 4. There is no single default locale for all operations

Since Java 7, Java distinguishes two categories:

- `Locale.Category.FORMAT`: default used for tasks such as formatting numbers, date-times, and currencies.
- `Locale.Category.DISPLAY`: default used for display names of locales/languages/regions in UIs.

Reading them separately:

```java
Locale base = Locale.getDefault();
Locale formatting = Locale.getDefault(Locale.Category.FORMAT);
Locale display = Locale.getDefault(Locale.Category.DISPLAY);
```

On some machines they match; on others, **the categories may differ** depending on configuration.

Example:

```java
Locale.setDefault(Locale.Category.FORMAT, Locale.GERMANY);
Locale.setDefault(Locale.Category.DISPLAY, Locale.US);
```

This **illustrates manipulating global state**, **discouraged in parallel test suites**. It makes locale-less formatting APIs use German FORMAT rules while locale-less name-display APIs use US DISPLAY rules.

### Which category do APIs commonly use?

| API | When Locale is omitted | How to avoid dependency |
| --- | --- | --- |
| `NumberFormat.getNumberInstance()` | Default `FORMAT` | `getNumberInstance(locale)` |
| `NumberFormat.getCurrencyInstance()` | Default `FORMAT` | `getCurrencyInstance(locale)` |
| `String.format("%,.2f", n)` | Default locale for formatting | `String.format(locale, "%,.2f", n)` |
| `Locale.GERMANY.getDisplayCountry()` | Default `DISPLAY` | `getDisplayCountry(locale)` |
| `"TITLE".toLowerCase()` | `Locale.getDefault()` without category | `toLowerCase(Locale.ROOT)` for technical keys |
| `"title".toUpperCase()` | `Locale.getDefault()` without category | `toUpperCase(Locale.ROOT)` for technical keys |
| `DateTimeFormatter.ofPattern("MMMM")` | Default FORMAT locale when creating formatter | `ofPattern("MMMM", locale)` |

**Important property:** `Locale.setDefault(locale)` (the category-less overload) resets **both the base default and both category defaults**. In contrast, `Locale.setDefault(Category.FORMAT, locale)` sets only that category's default. Thus a test that saves only `Locale.getDefault()` may **fail to fully restore state** if FORMAT/DISPLAY were configured separately beforehand.

## 5. Preferred design rule: pass Locale as an explicit input

Region-sensitive functions should take `Locale` as an argument or configured dependency:

```java
static String formatPrice(BigDecimal price, Locale locale) {
    return String.format(locale, "%,.2f", price);
}
```

This snippet requires importing `BigDecimal` and `Locale`. Test:

```java
BigDecimal amount = new BigDecimal("1234.50");

System.out.println(formatPrice(amount, Locale.US));      // 1,234.50
System.out.println(formatPrice(amount, Locale.GERMANY)); // 1.234,50
```

Both outcomes are governed **by the parameter**, not by the OS. Advantages:

- Unit tests are easy to write and run reliably on machines with different languages.
- Code reviewers immediately see which format is expected.
- The same function serves multiple locales.
- No need to call `Locale.setDefault` in tests.
- Tests can run in parallel without contending over global default Locale (assuming no other dependency mutates it).
- When a user selects a new locale, call the function with the new locale instead of mutating shared state.

In real applications, the Locale parameter can come from user profile settings, request headers, configuration, or a validated `FormattingContext`.

### Do not pass `Locale.getDefault()` everywhere thinking you achieved independence

```java
formatPrice(amount, Locale.getDefault()); // Still depends on the host machine
```

Accepting an explicit Locale parameter is good, **and tests must pass a concrete Locale**. If a product requirement says "use the user's default," test the formatting logic with concrete parameters and add a dedicated integration test for resolving the user's Locale.

## 6. `Locale.ROOT` for language-independent technical processing

When a string is a machine code, protocol token, enum key, column name, identifier, or configuration key, you usually want stable casing rules.

Avoid:

```java
String key = "TITLE".toLowerCase(); // Can change under Turkish locale
```

Prefer:

```java
String key = "TITLE".toLowerCase(Locale.ROOT);
System.out.println(key); // title
```

`Locale.ROOT` does not represent "everyone's Locale"; it is a **neutral context to avoid language-specific rules**.

### The Turkish I case

```java
Locale turkish = Locale.forLanguageTag("tr-TR");

System.out.println("TITLE".toLowerCase(Locale.ROOT));
// title

System.out.println("TITLE".toLowerCase(turkish));
// tıtle (dotless ı)
```

Lowercasing `I` differs between non-Turkish rules and Turkish rules. If a test asserts `"title"` while running on a Turkish-configured machine with no-arg `toLowerCase()`, the test fails.

**Distinguish goals:**

- **Technical identifiers:** use `Locale.ROOT` when language-independent casing matches the protocol.
- **Human-facing text:** use the language/user's real Locale when linguistically correct casing is required.
- **Full Unicode case folding / caseless matching:** `String.toLowerCase(Locale.ROOT)` is not a canonicalization algorithm guaranteed across all scripts, Unicode normalization, or anti-spoofing. When those guarantees are needed, design explicitly per domain standards.

### Uppercasing machine codes

```java
String code = "usd".toUpperCase(Locale.ROOT);
System.out.println(code); // USD
```

This works well for normalizing alphabetic codes per contract. If input can contain characters outside the protocol's allowed alphabet, validate separately rather than treating `toUpperCase` as validation.

## 7. Testing number formatting: always choose a Locale

Patterns that easily make tests machine-dependent:

```java
String a = String.format("%,.2f", 1234.5);
NumberFormat b = NumberFormat.getNumberInstance();
```

If output is expected in US or German style, select explicitly:

```java
String us = String.format(Locale.US, "%,.2f", 1234.5);
String de = String.format(Locale.GERMANY, "%,.2f", 1234.5);

System.out.println(us); // 1,234.50
System.out.println(de); // 1.234,50
```

This snippet requires `import java.util.Locale`.

### `NumberFormat` also requires a Locale

```java
var amount = new BigDecimal("1234.50");

NumberFormat format = NumberFormat.getNumberInstance(Locale.GERMANY);
format.setGroupingUsed(true);
format.setMinimumFractionDigits(2);
format.setMaximumFractionDigits(2);

String formatted = format.format(amount);
// "1.234,50" with standard matching locale data
```

This illustrative snippet requires `NumberFormat`, `BigDecimal`, and `Locale`.

**Mutability note:** `NumberFormat`/`DecimalFormat` hold mutable state such as grouping, min/max fraction digits, and rounding. Never share a mutable formatter across tests or threads without coordination.

### Should `Locale.ROOT` be used for all number formatting?

No. `Locale.ROOT` fits when you want to avoid language/region bias under an appropriate data contract; **user interfaces** should use the product-chosen Locale. For machine-to-machine protocols with their own numeric syntax (such as JSON numbers), use a protocol-compliant serializer/parser rather than assuming `NumberFormat(Locale.ROOT)` output matches every protocol.

## 8. Parsing numbers in tests: choose a Locale on the input side too

Tests are not affected solely during formatting. When parsing user-entered text, thousands/decimal separators must also be interpreted per region.

Example:

```java
String german = "1.234,50";

NumberFormat parser =
        NumberFormat.getNumberInstance(Locale.GERMANY);

Number result = parser.parse(german);
System.out.println(result.doubleValue()); // 1234.5
```

This snippet requires `NumberFormat`, `Locale`, and handling `ParseException`. If you use `NumberFormat.getNumberInstance()` instead of passing `Locale.GERMANY`, results can differ on a US-default machine.

### Parsing to `BigDecimal` when exact decimals are needed

```java
DecimalFormat formatter = new DecimalFormat(
        "#,##0.00",
        DecimalFormatSymbols.getInstance(Locale.GERMANY));
formatter.setParseBigDecimal(true);

Number parsed = formatter.parse("1.234,50");
BigDecimal value = (BigDecimal) parsed;
```

This snippet requires `DecimalFormat`, `DecimalFormatSymbols`, `BigDecimal`, `Locale`, and handling `ParseException`.

To rigorously test a number-only field, verify **the entire text was consumed** using `ParsePosition`; parsers may otherwise accept a valid prefix and ignore trailing garbage.

```java
ParsePosition pos = new ParsePosition(0);
Number parsed = formatter.parse(input, pos);

if (parsed == null || pos.getIndex() != input.length()) {
    throw new IllegalArgumentException("Invalid number");
}
```

This snippet assumes `formatter` and `input` are already defined. Checking full consumption catches trailing suffixes, though it does not enforce stricter domain schemas such as exact grouping or maximum scale. If business rules impose a tight numeric schema, add corresponding validation.

### `Double.parseDouble` and `BigDecimal(String)`

These APIs parse strings according to a fixed canonical syntax and **do not take decimal marks from the default Locale**:

```java
System.out.println(new BigDecimal("1234.50")); // 1234.50
// new BigDecimal("1.234,50"); // NumberFormatException
```

For canonicalized machine-to-machine data, that is an advantage. For country-formatted UI inputs, parse with a locale-aware parser before performing calculations.

## 9. Date and time: specify Locale, and do not forget time zone is another variable

A date test can depend on at least three inputs:

1. **Locale:** language of month/weekday names and cultural patterns.
2. **ZoneId:** time zone when interpreting an instant as local date/time.
3. **Clock:** current time when calling `now()`.

These are **three independent concepts**. Changing Locale does not change time zone; using `Locale.US` does not prevent `LocalDate.now()` from rolling over at midnight.

### Specifying Locale for `DateTimeFormatter`

```java
LocalDate date = LocalDate.of(2024, 1, 2);

DateTimeFormatter english =
        DateTimeFormatter.ofPattern("d MMMM uuuu", Locale.US);

DateTimeFormatter german =
        DateTimeFormatter.ofPattern("d MMMM uuuu", Locale.GERMANY);

String enText = english.format(date);
String deText = german.format(date);
```

This snippet requires importing `LocalDate`, `DateTimeFormatter`, and `Locale`. Month-name language is chosen explicitly on the formatter.

**Do not hardcode every month name or whitespace character in date formats across all JDKs/providers** if the requirement is simply "independent of default locale." CLDR data and providers can change. Asserting invariance across default-locale changes is more resilient, or pin both environment and output when business rules strictly require exact text.

### ISO formatters for machine-to-machine data

```java
LocalDate date = LocalDate.of(2024, 1, 2);
String stable = DateTimeFormatter.ISO_LOCAL_DATE.format(date);

System.out.println(stable); // 2024-01-02
```

If a protocol expects ISO dates, use an ISO formatter instead of a localized one.

### Fixed `Clock` when tests involve current time

```java
Clock fixed = Clock.fixed(
        Instant.parse("2024-01-02T03:04:05Z"),
        ZoneOffset.UTC);

LocalDate date = LocalDate.now(fixed);
System.out.println(date); // 2024-01-02
```

This snippet requires importing `Clock`, `Instant`, `ZoneOffset`, and `LocalDate`.

**Default-Locale independence** is insufficient if tests still invoke `LocalDate.now()` or rely on the host's default time zone. A deterministic test controls all relevant sources of variation.

## 10. Charset is not Locale: reading test fixtures consistently

A test can still fail even with the right Locale if it **reads fixture files with the wrong charset**.

For example, Vietnamese or German data must be decoded properly:

```java
String text = Files.readString(
        Path.of("fixture.txt"),
        StandardCharsets.UTF_8);
```

This snippet requires the fixture to exist, imports for `Files`, `Path`, `StandardCharsets`, and handling `IOException`.

**Charset** determines how bytes decode into a `String`. **Locale** determines how numbers, language-sensitive casing, or display names are parsed/formatted once you have a string.

Separate them cleanly:

```text
UTF-8 file bytes ── Charset.UTF_8 ──► "1.234,50"
                                    │
                                    └─ Locale.GERMANY ──► BigDecimal 1234.50
```

Even though many modern JDK APIs default to UTF-8 per JEP 400 (Java 18+), explicitly declare the fixture/protocol charset when tests need deterministic byte-to-text decoding. **Never equate `Locale.GERMANY` with `ISO-8859-1` encoding**: the two concepts are not directly tied.

## 11. Why should you avoid mutating `Locale.setDefault(...)` in regular unit tests?

`Locale.setDefault(locale)` mutates **JVM-wide state**, affecting every API relying on the default Locale across the entire process.

Example that easily introduces flakiness:

```java
@Test
void testGermanNumber() {
    Locale.setDefault(Locale.GERMANY);
    assertEquals("1.234,50", String.format("%,.2f", 1234.5));
}
```

This is an **illustrative JUnit snippet**, not a standalone Java file; import `@Test`/`assertEquals` per your JUnit version.

Problems:

- If not restored, subsequent tests inherit the German Locale.
- An earlier test may have switched the default to another locale.
- Tests running **in parallel** can overwrite the default while this test executes.
- Formatters/caches/objects created before the change may retain their creation-time configuration, making results unpredictable.
- `Locale.setDefault(locale)` alters **both category defaults**, not just formatting inside the test.

Instead of mutating the global default to test a simple helper, **pass the Locale directly to the function under test**:

```java
@Test
void testGermanNumber() {
    assertEquals("1.234,50",
            formatPrice(new BigDecimal("1234.50"), Locale.GERMANY));
}
```

When tests do not mutate shared state, parallel execution has far less risk, and failures reflect function logic rather than test execution order.

### Do not use `System.setProperty("user.language", "de")` as an instant Locale switcher

Current Javadoc notes that locale properties like `user.language`/`user.country` are read **when the runtime initializes the default Locale**. Calling `System.setProperty(...)` after JVM startup **does not automatically update `Locale.getDefault()`**. If you genuinely must alter the default at runtime, the API is `Locale.setDefault`—keeping in mind it is global state.

To test **JVM startup** configuration, launch a separate JVM process with `-Duser.language` and `-Duser.country` as shown in Section 13.

## 12. When you are forced to test code paths using the default Locale

Sometimes you maintain a legacy API whose signature accepts no Locale, or must verify a feature that intentionally "uses the JVM default." In that case, write an **isolated integration test**, change the default in a controlled manner, and **restore it**.

### You must save all three default values

```java
Locale beforeBase = Locale.getDefault();
Locale beforeFormat = Locale.getDefault(Locale.Category.FORMAT);
Locale beforeDisplay = Locale.getDefault(Locale.Category.DISPLAY);

try {
    Locale.setDefault(Locale.GERMANY);

    // Run only assertions sensitive to default Locale here.
    // DO NOT run in parallel with other tests touching global Locale.

} finally {
    Locale.setDefault(beforeBase);
    Locale.setDefault(Locale.Category.FORMAT, beforeFormat);
    Locale.setDefault(Locale.Category.DISPLAY, beforeDisplay);
}
```

This is an illustrative Java snippet. Restoration order matters: `setDefault(beforeBase)` **overwrites both category defaults**; hence `FORMAT` and `DISPLAY` must be restored afterward in case they differed from base before the test.

### Why is `try/finally` still insufficient under parallel execution?

`finally` ensures this test attempts cleanup when finished, yet does not stop another test from **reading or mutating the default** in between. That is a race condition on JVM-wide state.

For tests that genuinely need to change the default:

- Prefer a **separate child JVM process** so the main suite is untouched.
- Or mark the test **non-parallel** relative to any tests touching Locale.
- With JUnit Jupiter, `@ResourceLock(Resources.LOCALE)` (see Section 14) can coordinate if every test touching the shared resource uses the same lock.
- Do not synchronize on an arbitrary private object assuming third-party libraries or other tests honor that lock.

In new code, the best option remains **dependency injection of `Locale`** rather than mutating global state.

## 13. Testing across multiple JVMs with different default Locales

To uncover hidden environment dependencies, run the exact same program in separate **processes**:

```bash
javac --release 17 -encoding UTF-8 LocaleIndependentTestsDemo.java

java -Duser.language=en -Duser.country=US LocaleIndependentTestsDemo
java -Duser.language=de -Duser.country=DE LocaleIndependentTestsDemo
java -Duser.language=tr -Duser.country=TR LocaleIndependentTestsDemo
```

In the commands above:

- Each `java` invocation launches **a fresh JVM**.
- `user.language` and `user.country` are supplied **before the JVM initializes its default Locale**.
- Properly written tests relying on explicit Locale assertions should PASS in all three processes.
- You do not need to guess the end user's default Locale; the test matrix proactively exercises multiple configurations.

**Note:** if the deployment environment specifies `user.language.format`, `user.country.format`, `user.language.display`, `user.country.display`, or custom locale providers, account for those properties in your test matrix. `-Duser.language=...` is one way to set up a test environment, not a guarantee of overriding category-specific properties supplied separately.

A CI matrix can run Java tests across environments **without changing source code or mutating global Locale inside the running process**.

## 14. JUnit Jupiter: protecting tests forced to change Locale

This is an **illustrative JUnit snippet**, **not** part of the standalone Java program in Section 16, and applies only when your project includes JUnit Jupiter dependencies:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.junit.jupiter.api.parallel.Resources;

class LegacyLocaleTest {
    @Test
    @ResourceLock(Resources.LOCALE)
    void legacyFormatterUsesGermanDefault() {
        Locale oldBase = Locale.getDefault();
        Locale oldFormat =
                Locale.getDefault(Locale.Category.FORMAT);
        Locale oldDisplay =
                Locale.getDefault(Locale.Category.DISPLAY);

        try {
            Locale.setDefault(Locale.GERMANY);
            assertEquals("1.234,50",
                    String.format("%,.2f", 1234.5));
        } finally {
            Locale.setDefault(oldBase);
            Locale.setDefault(Locale.Category.FORMAT, oldFormat);
            Locale.setDefault(Locale.Category.DISPLAY, oldDisplay);
        }
    }
}
```

The snippet also needs `import java.util.Locale`. `@ResourceLock(Resources.LOCALE)` declares usage of the shared Locale resource; JUnit Jupiter coordinates access during parallel runs.

**Limit to understand properly:** `ResourceLock` coordinates **only tests running within the same JUnit scheduler** that declare the matching lock. It does not prevent code outside JUnit, arbitrary background threads, or other libraries from changing global defaults. When an environment has uncontrolled Locale mutators, process isolation is cleaner.

Normal tests passing `Locale.US`/`Locale.GERMANY` directly into the subject under test **do not need** locks of this kind.

## 15. Testing semantic results; avoiding brittle CLDR string assertions

Not every localized string remains strictly identical across JDK releases.

Example of a date-formatter test:

```java
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("d MMMM uuuu", Locale.GERMANY);

String actual = formatter.format(LocalDate.of(2024, 1, 2));
```

This snippet requires importing `DateTimeFormatter`, `LocalDate`, and `Locale`. Month names, currency symbols, digit grouping, and certain spacing characters can shift when **CLDR/provider data** updates.

### Choosing the right assertion level

**If the contract genuinely mandates exact literal output** (e.g., an internal API must output `"1,234.50"` under your pattern):

- Use an explicit Formatter/pattern and explicit Locale.
- Pick test data with minimal provider variance where possible.
- If exact spacing/names are required, pin or document the provider/runtime version and specify the format explicitly.

**If the goal is solely "invariant when the default locale changes"**:

- Invoke the same formatter/function with an explicit Locale in two different environments.
- Compare outputs of **the same Locale** across two default-locale changes, rather than hardcoding all month names or currency symbols.
- Verify **round-trip parsing** or key semantic attributes (currency code, numeric value, date) when supported.
- Never call `Locale.getDefault()` to compute the expected value; that duplicates the very dependency you want to eliminate.

### Warning on locale providers and data

The JDK supports multiple locale data sources such as CLDR, service providers, or the `HOST` provider on certain platforms. A test passing on one JDK can see localized text shift on a JDK upgrade or provider change while still honoring the API contract.

Independence from the **default Locale** is one goal; independence from **localization data versions** is another. Never claim that passing an explicit Locale guarantees every localized string stays identical forever across all JDKs/providers.

## 16. Standalone Java 17+ program demonstrating invariance under default changes

Create file **`LocaleIndependentTestsDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.ParsePosition;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class LocaleIndependentTestsDemo {
    static String formatPrice(BigDecimal amount, Locale locale) {
        return String.format(locale, "%,.2f", amount);
    }

    static BigDecimal parseNumber(String text, Locale locale) {
        var symbols = DecimalFormatSymbols.getInstance(locale);
        var parser = new DecimalFormat("#,##0.00", symbols);
        parser.setParseBigDecimal(true);

        var position = new ParsePosition(0);
        Number parsed = parser.parse(text, position);
        if (parsed == null || position.getIndex() != text.length()) {
            throw new IllegalArgumentException("Invalid number");
        }
        return (BigDecimal) parsed;
    }

    static String protocolKey(String text) {
        return text.toLowerCase(Locale.ROOT);
    }

    static String localizedMonth(LocalDate date, Locale locale) {
        return DateTimeFormatter.ofPattern("MMMM", locale).format(date);
    }

    static void require(boolean ok, String name) {
        if (!ok) {
            throw new AssertionError(name);
        }
    }

    public static void main(String[] args) {
        var amount = new BigDecimal("1234.50");
        var date = LocalDate.of(2024, 1, 2);
        Locale tr = Locale.forLanguageTag("tr-TR");

        // Pure assertions: independent of the JVM's default Locale.
        String us = formatPrice(amount, Locale.US);
        String de = formatPrice(amount, Locale.GERMANY);
        require("1,234.50".equals(us), "us-number");
        require("1.234,50".equals(de), "de-number");
        require("title".equals(protocolKey("TITLE")), "root-case");
        require(amount.compareTo(parseNumber(de, Locale.GERMANY)) == 0,
                "parse-german");

        System.out.println("us=" + us);
        System.out.println("de=" + de);
        System.out.println("rootKey=" + protocolKey("TITLE"));
        System.out.println("turkishExplicitDifferent="
                + !protocolKey("TITLE").equals("TITLE".toLowerCase(tr)));
        System.out.println("germanParsed="
                + parseNumber(de, Locale.GERMANY).toPlainString());

        System.out.println("isoDate="
                + DateTimeFormatter.ISO_LOCAL_DATE.format(date));

        Clock clock = Clock.fixed(
                Instant.parse("2024-01-02T03:04:05Z"),
                ZoneOffset.UTC);
        System.out.println("fixedDate=" + LocalDate.now(clock));

        byte[] utf8 = "Tiếng Việt".getBytes(StandardCharsets.UTF_8);
        String restored = new String(utf8, StandardCharsets.UTF_8);
        System.out.println("utf8RoundTrip="
                + "Tiếng Việt".equals(restored));

        // Test independent of literal month name, yet with explicit Locale.
        String monthUS = localizedMonth(date, Locale.US);
        String monthDE = localizedMonth(date, Locale.GERMANY);
        require(!monthUS.isBlank() && !monthDE.isBlank(), "month-nonblank");

        // Illustrates changing default solely inside an isolated test process.
        // Do not run this part concurrently with other tests in the same JVM.
        Locale oldBase = Locale.getDefault();
        Locale oldFormat = Locale.getDefault(Locale.Category.FORMAT);
        Locale oldDisplay = Locale.getDefault(Locale.Category.DISPLAY);

        try {
            Locale.setDefault(Locale.US);
            String implicitUS = String.format("%,.2f", amount);
            String explicitUS1 = formatPrice(amount, Locale.US);
            String monthUS1 = localizedMonth(date, Locale.US);
            String keyRoot1 = protocolKey("TITLE");

            Locale.setDefault(Locale.GERMANY);
            String implicitDE = String.format("%,.2f", amount);
            String explicitUS2 = formatPrice(amount, Locale.US);
            String monthUS2 = localizedMonth(date, Locale.US);
            String keyRoot2 = protocolKey("TITLE");

            System.out.println("implicitChanged="
                    + !implicitUS.equals(implicitDE));
            System.out.println("explicitStable="
                    + explicitUS1.equals(explicitUS2));
            System.out.println("monthStableAcrossDefaults="
                    + monthUS1.equals(monthUS2));
            System.out.println("rootKeyStableAcrossDefaults="
                    + keyRoot1.equals(keyRoot2));

            Locale.setDefault(tr);
            System.out.println("implicitTurkishCaseDifferent="
                    + !"title".equals("TITLE".toLowerCase()));
            System.out.println("explicitRootStillTitle="
                    + "title".equals(protocolKey("TITLE")));

            Locale.setDefault(Locale.Category.FORMAT, Locale.GERMANY);
            Locale.setDefault(Locale.Category.DISPLAY, Locale.US);
            System.out.println("formatCategory="
                    + Locale.getDefault(
                            Locale.Category.FORMAT).toLanguageTag());
            System.out.println("displayCategory="
                    + Locale.getDefault(
                            Locale.Category.DISPLAY).toLanguageTag());
            System.out.println("categoryNumber="
                    + String.format("%,.2f", amount));
        } finally {
            // Full restoration, including when categories previously differed from base.
            Locale.setDefault(oldBase);
            Locale.setDefault(Locale.Category.FORMAT, oldFormat);
            Locale.setDefault(Locale.Category.DISPLAY, oldDisplay);
        }

        System.out.println("defaultsRestored="
                + (oldBase.equals(Locale.getDefault())
                && oldFormat.equals(
                        Locale.getDefault(Locale.Category.FORMAT))
                && oldDisplay.equals(
                        Locale.getDefault(Locale.Category.DISPLAY))));

        System.out.println("testResult=PASS");
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 LocaleIndependentTestsDemo.java
java LocaleIndependentTestsDemo
```

**Exact expected stdout:**

```text
us=1,234.50
de=1.234,50
rootKey=title
turkishExplicitDifferent=true
germanParsed=1234.50
isoDate=2024-01-02
fixedDate=2024-01-02
utf8RoundTrip=true
implicitChanged=true
explicitStable=true
monthStableAcrossDefaults=true
rootKeyStableAcrossDefaults=true
implicitTurkishCaseDifferent=true
explicitRootStillTitle=true
formatCategory=de-DE
displayCategory=en-US
categoryNumber=1.234,50
defaultsRestored=true
testResult=PASS
```

### Explaining each result group

1. **`us` and `de`**: same value `1234.50`, different regional formatting patterns. Assertions remain identical even if the runner machine has another default Locale.
2. **`rootKey`**: technical identifier `TITLE` always becomes `title` thanks to `Locale.ROOT`.
3. **`turkishExplicitDifferent`**: Turkish letter casing differs, proving why default Locale must not be used for protocol keys.
4. **`germanParsed`**: `DecimalFormatSymbols(Locale.GERMANY)` and `ParsePosition` parse German numbers without ignoring trailing suffixes.
5. **`isoDate` and `fixedDate`**: ISO formatter and fixed `Clock` remove two more common environment dependencies in date-time tests.
6. **`utf8RoundTrip`**: charset is specified explicitly, independent of default Locale.
7. **`implicitChanged`**: calling `String.format` **without a Locale** produces different output when the default switches US → Germany.
8. **`explicitStable`, `monthStableAcrossDefaults`, `rootKeyStableAcrossDefaults`**: functions with explicit Locale or `ROOT` stay invariant across default changes.
9. **`implicitTurkishCaseDifferent`** vs. **`explicitRootStillTitle`**: clearly demonstrates the Turkish-I bug of no-arg `toLowerCase()`.
10. **`formatCategory` and `displayCategory`**: both categories are set independently and hold distinct values.
11. **`categoryNumber`** demonstrates that locale-less `String.format` uses the configured `FORMAT` rules.
12. **`defaultsRestored`**: `finally` restores base, `FORMAT`, and `DISPLAY` even if they initially differed.
13. **`testResult=PASS`** prints only if none of the program's logical assertions throw `AssertionError`.

**Very important test-management point:** this program intentionally mutates the default Locale to demonstrate the contrast, yet runs as **a standalone program**. Never copy the global-default mutation section into parallel unit tests; the best practice remains testing functions that take explicit Locales as shown at the top of the program.

## 17. Re-running the program under multiple default Locales

After compiling, run separate invocations:

```bash
java -Duser.language=en -Duser.country=US LocaleIndependentTestsDemo
java -Duser.language=de -Duser.country=DE LocaleIndependentTestsDemo
java -Duser.language=tr -Duser.country=TR LocaleIndependentTestsDemo
```

By spawning a new JVM, each command starts with a different initial default locale. Because the program:

- Uses explicit Locales for logic requiring stability;
- Mutates the default only in an illustrative section guarded by `finally` restoration;
- Avoids asserting volatile localized text beyond well-defined, common number patterns;
- Avoids `LocalDate.now()` without a `Clock` and avoids the default charset;

the behaviors under test can PASS across all three environments.

**However, exact-content tests still have their own scope:** non-standard locale providers or custom-configured JDKs can produce different locale-specific strings. If a product team wants to guarantee exact output across every environment, it must either standardize the localization data source or implement a fixed formatting algorithm per product specification.

### Also test under surprising Locales

Beyond US and Germany, try Turkish to catch `toLowerCase()`/`toUpperCase()` bugs, or a locale with different grouping/space symbols to catch unchecked literal comparisons. You do not need to test every existing Locale: pick **the cases that contrast most strongly with your code's assumptions**.

## 18. Common testing mistakes

### Mistake A: Asserting US-formatted numbers without passing Locale

```java
String actual = String.format("%,.2f", 1234.5);
assertEquals("1,234.50", actual); // Depends on default FORMAT!
```

**Fix:** `String.format(Locale.US, "%,.2f", 1234.5)`.

### Mistake B: Using `String.toLowerCase()` on technical identifiers

```java
String actual = "TITLE".toLowerCase();
```

**Fix:** `toLowerCase(Locale.ROOT)` for protocol keys; use the user's Locale for natural-language text.

### Mistake C: Switching the CI runner to an English machine as a "fix"

Setting the CI default to US merely masks the bug temporarily. **Proper fix:** pass Locale explicitly in production code and tests, and run a test matrix under additional Locales.

### Mistake D: Calling `Locale.setDefault(Locale.US)` once in `@BeforeAll`

This mutates JVM-global state, potentially affecting other tests and violating assumptions of other modules. **Fix:** test functions accepting Locale; mutate global state only in isolated tests with full rollback.

### Mistake E: Restoring only `Locale.getDefault()`

If a test mutates `FORMAT` and `DISPLAY` separately, saving/restoring only the base locale does not preserve each category's original setting.

**Fix:** save base + `FORMAT` + `DISPLAY` and restore them in the right order.

### Mistake F: Thinking `try/finally` solves parallel test execution

`finally` handles cleanup for **the current test**, yet does not stop other threads/tests from reading the global Locale while it is mutated.

**Fix:** process isolation or scheduler coordination such as JUnit Jupiter resource locks when appropriate.

### Mistake G: Passing the right Locale while dates still differ due to time zone

`LocalDate.now()` or system timestamps can shift by time zone and execution time. **Fix:** pass `Clock.fixed`/`ZoneId` whenever tests involve points in time.

### Mistake H: Passing the right Locale while fixtures fail due to charset

`Locale.GERMANY` does not turn ISO-8859-1 bytes into UTF-8. **Fix:** decode with `StandardCharsets.UTF_8` or the contract-specified charset.

### Mistake I: Hardcoding currency symbols across all JDKs

Symbols, spacing, month names, and some format patterns can change when CLDR/providers update. **Fix:** assert by contract—checking codes and semantic properties—and pin runtime/provider only when exact output is mandated.

### Mistake J: Using `new BigDecimal(0.1)` and blaming Locale

`double` representation inaccuracy is an arithmetic issue, not a Locale issue. **Fix:** use canonical decimal strings or a locale-aware `BigDecimal` parser.

### Mistake K: Calling `NumberFormat.parse(String)` and assuming every character is valid

A parser can consume only a leading prefix. **Fix:** inspect `ParsePosition` and perform domain validation.

### Mistake L: Sharing mutable `NumberFormat`/`DecimalFormat` across tests

Even with an explicit Locale, a shared formatter object can have state like grouping, min/max fraction digits, or rounding modified across tests. **Fix:** create a separate formatter per test or synchronize properly.

### Mistake M: Calling `System.setProperty("user.language", ...)` and assuming the default Locale changed

The JVM initializes the default locale at startup; changing system properties later does not automatically update the default `Locale`.

**Fix:** use a separate process with `-D...` when testing startup behavior, or `Locale.setDefault` in an isolated test if truly necessary.

## 19. Pre-test review checklist for internationalization

1. **What is the test's goal?** Environment-independent logic or real Locale-based presentation?
2. **Are there `String.format`/`printf` calls without a Locale argument?**
3. **Are there `NumberFormat.getInstance()` or `DateFormat.getDateInstance()` calls without a Locale?**
4. **Are there `DateTimeFormatter.ofPattern(...)` calls missing a Locale when patterns contain month/day names?**
5. **Are there no-arg `toLowerCase()`/`toUpperCase()` calls on protocol keys?**
6. **Are `Locale.Category.FORMAT` and `DISPLAY` distinguished?**
7. **Is the Locale passed from validated input rather than silently read from the environment?**
8. **Does the test assert literal output or semantic behavior?** Literals depending on CLDR need an explicit contract.
9. **When parsing numbers, is full input consumption verified?**
10. **Is `BigDecimal` used when decimal exactness is required?**
11. **Are default time zones or uncontrolled `now()` calls used?**
12. **Is the default charset relied upon when reading fixtures?**
13. **Are currency symbols used as IDs or localized names hardcoded?**
14. **Is `Locale.setDefault(...)` used in the test?** If so, check whether it can be eliminated.
15. **If global state cannot be eliminated, are all three defaults (base/FORMAT/DISPLAY) saved and restored?**
16. **Do tests run in parallel?** Is a resource lock or separate process needed?
17. **Are mutable formatters shared?**
18. **Does the test matrix include `en-US`, `de-DE`, and `tr-TR` for critical assumptions?**
19. **Are startup system properties and providers involved?** Check CI configuration.
20. **When a failure occurs on another machine, have you identified whether the dependency is `Locale`, `ZoneId`, `Clock`, `Charset`, or `CLDR`?**

## 20. Self-check questions

**Question 1.** Why can `String.format("%,.2f", 1234.5)` return different text on two machines?

**Question 2.** Which way of writing it makes US-style number formatting independent of the default Locale?

**Question 3.** For a technical key `"TITLE"`, why avoid no-arg `toLowerCase()`?

**Question 4.** When is `Locale.ROOT` appropriate, and when is it not?

**Question 5.** How does `Locale.Category.FORMAT` differ from `DISPLAY`?

**Question 6.** Does `Locale.setDefault(Locale.GERMANY)` change only `FORMAT`?

**Question 7.** If a test must restore Locale state after changing categories, what must it save?

**Question 8.** Why is `try/finally` insufficient to prevent races among parallel tests?

**Question 9.** Which tests can coordinate via `@ResourceLock(Resources.LOCALE)`?

**Question 10.** Why is calling `System.setProperty("user.language","de")` after JVM startup not a reliable way to change the default locale?

**Question 11.** If a date-formatting test using `Locale.US` still flakes around midnight, what sources of variation remain?

**Question 12.** If a test reads a Vietnamese file differently across machines, what should you check besides Locale?

**Question 13.** Why should you avoid hardcoding every space/currency symbol across JDK upgrades or provider changes?

**Question 14.** If `NumberFormat.parse(...)` returns a `Number`, does that mean the entire input string was valid?

**Question 15.** Should you test the same function in German and US conventions by mutating the global Locale or by passing Locale arguments?

**Question 16.** Why are Java `Locale` and Java `Charset` two distinct dependencies?

**Question 17.** What is a better way to test default Locale behavior at **JVM startup**?

**Question 18.** Why is switching production code to `Locale.ROOT` everywhere not a good internationalization strategy?

**Answers:**

1. Because the locale-less overload uses the default `FORMAT` locale, which can differ across machines.
2. `String.format(Locale.US, "%,.2f", 1234.5)`.
3. Turkish locale has different `I`/`i` rules, corrupting technical keys.
4. Appropriate for language-independent processing such as protocol keys; does not replace real user Locales for UI display.
5. `FORMAT` is for numbers/dates/currencies; `DISPLAY` is for UI/locale display names.
6. No, the category-less overload sets both base and category defaults.
7. `Locale.getDefault()`, `getDefault(FORMAT)`, and `getDefault(DISPLAY)`; restore base first, then both categories.
8. Because other threads/tests can still observe or mutate shared state while the test is running.
9. JUnit Jupiter tests that read/mutate the shared default Locale and cooperate via the resource lock.
10. The default Locale was already initialized from startup properties; mutating properties afterward does not update the `Locale` object.
11. Current `Clock`/time and `ZoneId`/time zone, which must be controlled separately.
12. The charset used to decode fixture bytes, e.g., UTF-8.
13. CLDR/provider data can alter minor localized details; assert per contract.
14. No; it may have parsed only a prefix. Check `ParsePosition` and validate.
15. Pass Locale explicitly; there is no need to contend over global state.
16. Locale governs cultural formatting rules; Charset governs byte↔character encoding.
17. Run the test in a separate JVM process with `-Duser.language`/`-Duser.country` and category flags if needed.
18. `Locale.ROOT` does not reflect a user's language/regional needs; use real Locales for UIs.

## 21. Summary and valid official documentation

- **Core goal:** tests must determine outcomes from inputs and **explicit Locales**, never depending on OS/JVM default configurations.
- `Locale.getDefault()` has a base value plus two categories, `FORMAT` and `DISPLAY`. APIs that take no Locale may consult one of those defaults.
- For **technical identifiers**, `toLowerCase(Locale.ROOT)` and `toUpperCase(Locale.ROOT)` prevent Turkish-I bugs.
- For **user interfaces**, pass meaningful Locales such as `Locale.US` or `Locale.GERMANY` into formatters.
- For **date/time**, pass Locale and independently control `Clock` and `ZoneId` when tests involve instants.
- For **fixture I/O**, specify a deterministic charset, typically `StandardCharsets.UTF_8`.
- Minimize mutating `Locale.setDefault` in unit tests; if unavoidable, isolate, use `try/finally`, restore base + categories, and avoid parallel execution.
- With **CLDR/providers**, an explicit Locale achieves independence from the default Locale, yet does not guarantee all localized text stays frozen across runtime versions.
- These APIs and principles remain valid on Java 17/21/26; avoid deprecated workarounds.

Official sources:

1. [Java SE 26 — `java.util.Locale`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): default Locale, category-specific defaults, how to change/restore them, and how the JVM initializes them.
2. [Java SE 26 — `Locale.Category`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.Category.html): meaning of `FORMAT` and `DISPLAY`.
3. [Java SE 26 — `String.toLowerCase(Locale)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html#toLowerCase(java.util.Locale)): case conversion rules, Turkish I, and `Locale.ROOT` guidance for identifiers.
4. [Java SE 26 — `NumberFormat`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html): locale-based number formatting/parsing, mutable formatters, and concurrency.
5. [Java SE 26 — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html): `ofPattern(..., Locale)`, `withLocale`, and ISO formatters.
6. [Java SE 26 — `DecimalFormat`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DecimalFormat.html): formatting/parsing decimals with locale symbols.
7. [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): explains modern Java's default charset (distinct from Locale).
8. [JUnit Jupiter — Parallel Execution, ResourceLock](https://docs.junit.org/current/user-guide/#writing-tests-parallel-execution-synchronization): locking mechanism for `LOCALE` when tests share JVM global state.
