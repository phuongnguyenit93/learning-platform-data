# Locale SPI: Testing Consistency of Numbers and Display Names in Java

## 1. Goal and Real-World Scenario

When a Java application serves multiple languages, **the same `Locale`** can drive two distinct kinds of output:

1. **Numeric representation**: decimals, grouping separators, decimal separators, currency, percentages, and parsing text back into numbers.
2. **Display names**: language names, country/region names, script names, variant names, and composite locale names shown to users.

In modern JDKs, this data normally comes from **CLDR**. Java also allows installing a **Locale Service Provider Interface (Locale SPI)** to supply custom per-locale rules. If configuration or packaging is inconsistent, a UI can end up pulling number formatting from provider A while pulling language names from provider B or CLDR—making an isolated test appear to pass while the actual user experience is mixed.

**This lesson answers:** How do you verify that **number formats** and **localized display names** route through the intended locale data sources under application policy; how do you distinguish "SPI installed" from "SPI selected by the JDK"; and how do you design tests that remain resilient across JDK/CLDR upgrades?

Concrete example installing two providers:

- `java.text.spi.NumberFormatProvider`: formats numbers for test locale `zz-ZZ` using the pattern `12_345~67` (grouping `_`, decimal `~`).
- `java.util.spi.LocaleNameProvider`: displays names for `vi` and `VN` using sentinel strings `Lang-vi` and `Region-VN` when the **display locale** is `zz-ZZ`.

This is a **synthetic locale strictly for testing**, not a natural locale a user would pick. Using sentinels lets tests prove **which exact provider** was chosen, rather than hard-coding CLDR translations that can vary across releases.

A Java 17+ program with two provider implementations, two service files, and a runner executed across **two separate JVMs** was verified on OpenJDK 24: `SPI,CLDR` mode achieved **14/14 assertions PASS** from both the class directory and packaged JAR; `CLDR` mode achieved **7/7 assertions PASS** and intentionally avoided the SPI sentinels.

### After This Lesson, You Will Be Able To

- Distinguish `LocaleServiceProvider`, `NumberFormatProvider`, `LocaleNameProvider`, and related SPIs.
- Understand `java.locale.providers=SPI,CLDR`, provider selection order, the `CLDR` default, and why you cannot alter the property after initialization.
- Register SPIs on the **classpath** via `META-INF/services`, package a JAR, and verify service visibility.
- Distinguish **content locale** from **display locale**, along with the two categories `Locale.Category.FORMAT` and `Locale.Category.DISPLAY`.
- Test number formatting **and parsing**, number/integer/currency/percent factories, display language/country/name, and fallback for unsupported locales.
- Diagnose mixed-provider symptoms, missing service descriptors, disabled SPI, CLDR interference, or wrong currency separators.
- Write tests around **product data contracts**, rather than forcing every JDK/CLDR release to freeze formatting forever.

## 2. What Is Locale SPI and Why Does It Still Matter?

`java.util.spi.LocaleServiceProvider` is the superclass for providers of locale-sensitive services in `java.text` and `java.util`. It exposes **the set of locales supported by a provider** and helps determine whether a given locale is served by that provider.

Related SPIs:

| SPI | Data / service responsibility | Consumer-facing API |
| --- | --- | --- |
| `NumberFormatProvider` | Creates number, integer, currency, and percent formatters | `NumberFormat.getNumberInstance(locale)` and sibling factories |
| `DecimalFormatSymbolsProvider` | Decimal/grouping/percent/monetary symbols | `DecimalFormatSymbols.getInstance(locale)` |
| `LocaleNameProvider` | Language, region, script, variant, and select Unicode extension names | `Locale#getDisplayLanguage(displayLocale)`, `getDisplayCountry(...)`, `getDisplayName(...)` |
| `CurrencyNameProvider` | Currency names and symbols by locale | `Currency#getDisplayName(locale)`, `getSymbol(locale)` |
| `DateFormatProvider` | Date/time formatter factories | `DateFormat.getDateInstance(..., locale)` |
| `DateFormatSymbolsProvider` | Month, weekday, and era symbols | `DateFormatSymbols.getInstance(locale)` |
| `CalendarNameProvider` | Calendar field names | Calendar display name APIs |
| `TimeZoneNameProvider` | Time-zone names | `TimeZone.getDisplayName(...)` |
| `CollatorProvider` | Locale-sensitive text collation | `Collator.getInstance(locale)` |
| `BreakIteratorProvider` | Text boundary segmentation | `BreakIterator.getWordInstance(locale)` |

**No single provider controls all of i18n.** For example, `NumberFormatProvider` does not change `Locale.getDisplayLanguage(...)`; you need `LocaleNameProvider` for those names. Conversely, `LocaleNameProvider` does not alter `NumberFormat`'s grouping separator.

`NumberFormatProvider` constructs **formatter instances**. `DecimalFormatSymbolsProvider` supplies **symbol data** fetched via `DecimalFormatSymbols` factories. They are **two separate SPI contracts**. An implementation may manually construct `DecimalFormatSymbols` as in the demo, yet that **does not turn** the provider into a `DecimalFormatSymbolsProvider`.

### Modern Java: CLDR Is the Default

Per Java SE 26 Javadoc, the default value of `java.locale.providers` is equivalent to:

```text
java.locale.providers=CLDR
```

When an application wants classpath Locale SPIs to be used, it **must enable `SPI` explicitly**, for example:

```bash
java '-Djava.locale.providers=SPI,CLDR' -cp app.jar demo.app.LocaleConsistencyDemo spi
```

This setting states: **prioritize SPI, and consult CLDR if no suitable service/locale is found**. `CLDR,SPI` means something different when both support a locale; never assume a custom SPI takes precedence merely because the service file exists.

`HOST` is an OS/JDK-implementation-dependent provider not available in every environment. `JRE`/`COMPAT` previously supplied legacy compatibility locale data and **were removed starting in JDK 23**: do not use them to resolve formatting differences in new projects.

**Do not modify `java.locale.providers` via `System.setProperty(...)` mid-execution** expecting existing formatters or runtime lookups to change immediately. Per contract, provider order is read and cached when `LocaleServiceProvider` initializes; set the property on the **java launcher** and launch a **fresh JVM** for each configuration under test.

Official sources: [LocaleServiceProvider Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html); [JDK 26 Supported Locales](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html).

## 3. Three Things Often Confused: Input Locale, Display Locale, Provider Source

Separate at least three variables:

1. **Content locale:** e.g., `Locale.forLanguageTag("vi-VN")`, describing the language/region being named.
2. **Display locale:** the language/region in which **the viewer** wants to read the content locale's name. For example, `Locale.ENGLISH` yields `"Vietnamese"`, `"Vietnam"`.
3. **Provider source:** CLDR, SPI, or HOST chosen by the JDK to fulfill a specific locale-sensitive service.

Example:

```java
Locale subject = Locale.forLanguageTag("vi-VN");
Locale displayLocale = Locale.ENGLISH;

String language = subject.getDisplayLanguage(displayLocale);
String country = subject.getDisplayCountry(displayLocale);
String composed = subject.getDisplayName(displayLocale);
```

Here `subject` is **the language being described**; `displayLocale` is **the language used for the display labels**. Passing `subject` as the display locale by mistake causes the UI to render Vietnamese names instead of English.

For formatting:

```java
Locale formatLocale = Locale.forLanguageTag("vi-VN");
NumberFormat numbers = NumberFormat.getNumberInstance(formatLocale);
String text = numbers.format(12345.67);
```

This is the **format locale** for numbers, which need not match the display locale for names. A financial app may intentionally use:
- `Locale.US` for formatting amounts per a CSV or backend contract.
- `Locale.forLanguageTag("vi-VN")` for user-facing labels.

This is **not a bug** when governed by policy. "Consistency" does not mean forcing format and display locales to always be the exact same object; it means **every component adheres to the defined locale/provider selection policy**.

### Two Default Locale Categories

`Locale` defines:

```java
Locale formatDefault =
        Locale.getDefault(Locale.Category.FORMAT);
Locale displayDefault =
        Locale.getDefault(Locale.Category.DISPLAY);
```

Overloads without an explicit locale can rely on different defaults: `NumberFormat.getNumberInstance()` uses **FORMAT**, while zero-argument `Locale#getDisplayLanguage()` uses **DISPLAY**.

In applications requiring reproducible output on CI or multi-user backends, **pass explicit locales** to every API rather than implicitly depending on environment defaults. Tests should record or assert both categories if the architecture relies on default locales.

## 4. How Locale SPI Lookup Works

A simplified flow:

```text
Application calls NumberFormat.getNumberInstance(locale)
                      │
                      ▼
     JDK reads locale provider order (startup)
                      │
              SPI, CLDR, ...
                      │
       ┌──────────────┴──────────────┐
       ▼                             ▼
 Matching SPI provider?         If not found
       │                             │
       ▼                             ▼
 NumberFormatProvider         CLDR / candidate fallback
   getNumberInstance                 │
       │                             │
       └──────────────┬──────────────┘
                      ▼
               NumberFormat instance

Application calls someLocale.getDisplayLanguage(displayLocale)
                      │
                      ▼
           LocaleNameProvider / CLDR
                      │
                      ▼
                Display name text
```

Providers are selected **per service**. Number providers and name providers are independent: registering only a `NumberFormatProvider` does not customize `Locale#getDisplayLanguage`.

The `LocaleServiceProvider` base layer defines:

```java
Locale[] getAvailableLocales();
boolean isSupportedLocale(Locale locale);
```

`getAvailableLocales` is the contract advertising supported locales. `isSupportedLocale` has default behavior checking the locale while normally ignoring Unicode locale extensions. If a different policy is required for extensions such as `u-nu-latn`, you may need to override it per Javadoc.

**When a provider does not support a locale**, Java may try candidate/parent locales and fall back down the order. `LocaleNameProvider` is also allowed to return `null` for a **specific untranslated name**, even when it supports the display locale. Thus "LocaleNameProvider is present" does **not** mean every language/country/script/variant is customized.

### Services Must Be Declared; They Do Not Activate Automatically

Compiling a class extending `NumberFormatProvider` into a JAR is **not enough**. Classpath deployment requires `META-INF/services/java.text.spi.NumberFormatProvider` naming the implementation. `LocaleNameProvider` requires its own descriptor.

Furthermore, even when `ServiceLoader` finds the implementations, `java.locale.providers=CLDR` still prevents the JDK from **selecting SPI**. That distinction is central to integration testing.

## 5. NumberFormatProvider and the Numeric Contract

`java.text.spi.NumberFormatProvider` exposes these factories:

- `getNumberInstance(Locale)`: standard numbers.
- `getIntegerInstance(Locale)`: integers.
- `getCurrencyInstance(Locale)`: currency values.
- `getPercentInstance(Locale)`: percentages.
- `getCompactNumberInstance(Locale, NumberFormat.Style)`: API for compact numbers, with separate implementation/default behavior that must be tested if your product uses it.

In the demo, the factories return `DecimalFormat` instances configured with specific `DecimalFormatSymbols`. Choosing the synthetic locale `zz-ZZ` yields **CLDR-independent expected output**:

```text
12345.67 → 12_345~67
1200     → 1_200
0.25     → 25%
```

Note: this is a **test format**, not a real country's linguistic convention. It lets learners check "which provider was selected" without tying golden outputs to a CLDR locale that may evolve.

### Formatting vs. Parsing

`NumberFormat.format(...)` converts numbers to text; `NumberFormat.parse(...)` converts text back into a `Number`. The two methods can behave differently on malformed inputs, trailing characters, grouping, decimals, and strictness.

`parse(String)` should not be used to assume **the entire input is valid** unless you verify all characters were consumed. In tests:

```java
NumberFormat fmt = NumberFormat.getNumberInstance(locale);
String output = fmt.format(12345.67);

ParsePosition position = new ParsePosition(0);
Number parsed = fmt.parse(output, position);

boolean complete =
        parsed != null
        && position.getIndex() == output.length();
```

This snippet illustrates code inside a method with `locale` and imports `NumberFormat` and `ParsePosition`. When parsing floating-point numbers, compare with a tolerance if the input uses `double` and formatting rounds. For money, use `BigDecimal` and domain-exact parse settings; **never** compare `double` values to assert exact monetary amounts.

### Currency Symbols Have Two Separator Pairs

An especially important verified detail: `DecimalFormatSymbols` holds **ordinary grouping/decimal separators**, and also holds **monetaryGroupingSeparator/monetaryDecimalSeparator** for currency patterns.

```java
DecimalFormatSymbols symbols =
        DecimalFormatSymbols.getInstance(Locale.ROOT);

symbols.setGroupingSeparator('_');
symbols.setDecimalSeparator('~');

// Must also be set separately for currency:
symbols.setMonetaryGroupingSeparator('_');
symbols.setMonetaryDecimalSeparator('~');
```

If you set only the two ordinary symbols, `new DecimalFormat("¤#,##0.00", symbols)` may still use `,` and `.` for currency formatting. That is not a NumberFormat SPI bug, but the **contract having two separate symbol pairs**. The `setMonetaryGroupingSeparator` API has existed since Java 15, so the example works under `--release 17`.

### CurrencyNameProvider Is a Separate Class

`NumberFormat.getCurrencyInstance(locale)` formats a monetary amount, whereas names/symbols for specific currencies also involve `Currency`, `CurrencyNameProvider`, and currency rules. When formatting money in production, specify the ISO 4217 currency code explicitly (such as `Currency.getInstance("VND")`) rather than guessing currency purely from the locale. The synthetic demo locale `zz-ZZ` has no real national currency; the `¤` placeholder here only illustrates factory behavior.

## 6. LocaleNameProvider and the Display-Name Contract

`java.util.spi.LocaleNameProvider` has these methods:

| Method | Sample query | Meaning |
| --- | --- | --- |
| `getDisplayLanguage(languageCode, displayLocale)` | `"vi"` + `zz-ZZ` | Language name written in `displayLocale` |
| `getDisplayCountry(countryCode, displayLocale)` | `"VN"` + `zz-ZZ` | Region/country name written in `displayLocale` |
| `getDisplayScript(scriptCode, displayLocale)` | `"Latn"` + `zz-ZZ` | Script name written in `displayLocale` |
| `getDisplayVariant(variant, displayLocale)` | Variant code + `zz-ZZ` | Variant name |
| `getDisplayUnicodeExtensionKey(...)` | Unicode locale extension | Extension key name when supported |
| `getDisplayUnicodeExtensionType(...)` | Unicode locale extension type | Extension type name when supported |

The **required abstract methods** `getDisplayLanguage`, `getDisplayCountry`, and `getDisplayVariant` must be implemented. Other methods have default implementations returning `null`. A provider may return `null` for an unavailable name; doing so does not mark the entire locale unsupported.

**Avoid reversing the parameter roles**:

```java
Locale subject = Locale.forLanguageTag("vi-VN");
Locale displayLocale = Locale.forLanguageTag("zz-ZZ");

String language = subject.getDisplayLanguage(displayLocale);
String country = subject.getDisplayCountry(displayLocale);
```

The runtime may invoke the implementation with:
- `languageCode="vi", locale=zz-ZZ`.
- `countryCode="VN", locale=zz-ZZ`.

`displayLocale` is not the language being named. If the UI needs `"Việt Nam"` in Vietnamese, pass a Vietnamese display locale; if it needs `"Vietnam"` in English, pass an English display locale—it need not match the content locale.

### Composite Name `getDisplayName`

`subject.getDisplayName(displayLocale)` combines language, script, country, variant, and extension names into a single label. Parentheses, commas, and punctuation depend on locale data. Production tests should verify **meaningful components** rather than hard-coding every punctuation character unless the product mandates an exact layout.

The demo checks:

```java
subject.getDisplayName(displayLocale).contains("Lang-vi")
&& subject.getDisplayName(displayLocale).contains("Region-VN")
```

to prove both provider-supplied names contributed to the composite label without pinning the label's separator punctuation.

## 7. Java 17+ Project: Two Providers and a Test Runner

A classpath layout requiring no Maven or Gradle:

```text
locale-spi-demo/
├── src/
│   └── demo/
│       ├── spi/
│       │   ├── TestNumberProvider.java
│       │   └── TestNameProvider.java
│       └── app/
│           └── LocaleConsistencyDemo.java
├── resources/
│   └── META-INF/
│       └── services/
│           ├── java.text.spi.NumberFormatProvider
│           └── java.util.spi.LocaleNameProvider
└── build/
    ├── classes/
    └── locale-spi-demo.jar
```

**Important:** The two files in `META-INF/services` are **plain-text service descriptor files**, not Java classes. Each filename is the **fully qualified service type**, and its content is the **fully qualified concrete implementation class name**. The files must sit at the **classpath root of the directory or JAR**, not inside the `demo` package.

The three source files below are **self-contained when assembled in this project** and were actually compiled targeting Java 17. The implementations are deliberately minimal to focus on lookup and testing; production providers must validate locale/code inputs and cover all names/formats the product claims to support.

### 7.1. `src/demo/spi/TestNumberProvider.java`

```java
package demo.spi;

import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.NumberFormat;
import java.text.spi.NumberFormatProvider;
import java.util.Locale;

public final class TestNumberProvider extends NumberFormatProvider {
    public static final Locale DEMO =
            Locale.forLanguageTag("zz-ZZ");

    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[] { DEMO };
    }

    private static NumberFormat format(String pattern) {
        DecimalFormatSymbols x =
                DecimalFormatSymbols.getInstance(Locale.ROOT);

        x.setGroupingSeparator('_');
        x.setDecimalSeparator('~');
        x.setMonetaryGroupingSeparator('_');
        x.setMonetaryDecimalSeparator('~');
        x.setPercent('%');

        return new DecimalFormat(pattern, x);
    }

    @Override
    public NumberFormat getNumberInstance(Locale locale) {
        return format("#,##0.00");
    }

    @Override
    public NumberFormat getIntegerInstance(Locale locale) {
        NumberFormat f = format("#,##0");
        f.setParseIntegerOnly(true);
        return f;
    }

    @Override
    public NumberFormat getCurrencyInstance(Locale locale) {
        return format("\u00A4#,##0.00");
    }

    @Override
    public NumberFormat getPercentInstance(Locale locale) {
        return format("#,##0%");
    }
}
```

**How it works:**

1. `DEMO` is the synthetic locale `zz-ZZ`, making the custom provider easy to detect in tests.
2. `getAvailableLocales` advertises a single locale. In production, advertise accurately only the locales you support.
3. `DecimalFormatSymbols.getInstance(Locale.ROOT)` retrieves stable baseline symbols and **explicitly overrides** the characters needed for testing.
4. Both `setMonetaryGroupingSeparator` and `setMonetaryDecimalSeparator` are called because currency patterns use separate separator rules.
5. Factory methods return a fresh `NumberFormat` per call rather than sharing a mutable instance.
6. `\u00A4` in the pattern is Unicode **CURRENCY SIGN** (`¤`), a placeholder in `DecimalFormat` patterns—not an actual currency unit.
7. `getIntegerInstance` sets `parseIntegerOnly(true)` to reflect integer parsing semantics in the fixture.
8. These methods are invoked by the JDK via SPI. For a general-purpose provider, add `null`/unsupported-locale checks per contract and decide how to handle compact formats.

**Never copy these `_` and `~` characters as an official format for Vietnam.** They are strictly recognizable test sentinels.

### 7.2. `src/demo/spi/TestNameProvider.java`

```java
package demo.spi;

import java.util.Locale;
import java.util.spi.LocaleNameProvider;

public final class TestNameProvider extends LocaleNameProvider {

    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[] { TestNumberProvider.DEMO };
    }

    @Override
    public String getDisplayLanguage(
            String code, Locale displayLocale) {
        return "Lang-" + code;
    }

    @Override
    public String getDisplayCountry(
            String code, Locale displayLocale) {
        return "Region-" + code;
    }

    @Override
    public String getDisplayVariant(
            String code, Locale displayLocale) {
        return "Variant-" + code;
    }

    @Override
    public String getDisplayScript(
            String code, Locale displayLocale) {
        return "Script-" + code;
    }
}
```

**Why use `Lang-` and `Region-` prefixes?**

- Keeps tests independent of real translations in the current CLDR release.
- Proves which method ran without guessing natural-language output.
- If output still shows `Vietnamese` and `Vietnam`, the JDK is likely using CLDR instead of the custom provider.
- Lets tests confirm both the number provider and the name provider **are selected together** when `SPI,CLDR` is configured.

This implementation illustrates a **test double**. A production provider must return meaningful names, accept only valid codes, respect `displayLocale`, and return `null` for untranslated names so the JDK can perform lookup/fallback. Never ship strings like `Lang-vi` to a production UI.

### 7.3. `resources/META-INF/services/java.text.spi.NumberFormatProvider`

File contents (single line):

```text
demo.spi.TestNumberProvider
```

### 7.4. `resources/META-INF/services/java.util.spi.LocaleNameProvider`

File contents:

```text
demo.spi.TestNameProvider
```

Both files must be UTF-8 plain text; do not use JSON/XML, quotes, or relative class paths. Service filenames distinguish package `java.text.spi` from `java.util.spi`.

Inside the JAR, the class loader must see:

```text
META-INF/services/java.text.spi.NumberFormatProvider
META-INF/services/java.util.spi.LocaleNameProvider
demo/spi/TestNumberProvider.class
demo/spi/TestNameProvider.class
demo/app/LocaleConsistencyDemo.class
```

If descriptors are omitted, the source still compiles, yet `ServiceLoader` and JDK locale SPI selection will not automatically discover those providers under standard classpath rules.

### 7.5. `src/demo/app/LocaleConsistencyDemo.java`

```java
package demo.app;

import demo.spi.TestNumberProvider;
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.text.spi.NumberFormatProvider;
import java.util.Locale;
import java.util.ServiceLoader;
import java.util.spi.LocaleNameProvider;

public final class LocaleConsistencyDemo {
    private static int passed;

    private static void check(String label, boolean ok) {
        if (!ok) {
            throw new AssertionError("FAIL " + label);
        }
        System.out.println("PASS " + label);
        passed++;
    }

    public static void main(String[] args) {
        if (args.length != 1 ||
                (!args[0].equals("spi")
                && !args[0].equals("cldr"))) {
            throw new IllegalArgumentException(
                    "mode must be spi or cldr");
        }

        boolean spi = args[0].equals("spi");
        Locale custom = TestNumberProvider.DEMO;
        Locale subject = Locale.forLanguageTag("vi-VN");

        NumberFormat fmt =
                NumberFormat.getNumberInstance(custom);
        String text = fmt.format(12345.67);

        String language = subject.getDisplayLanguage(custom);
        String country = subject.getDisplayCountry(custom);

        check("explicit-locale",
                custom.toLanguageTag().equals("zz-ZZ"));

        check("service-number-installed",
                ServiceLoader.load(NumberFormatProvider.class)
                        .stream().anyMatch(p ->
                                p.type().getName().equals(
                                        "demo.spi.TestNumberProvider")));

        check("service-name-installed",
                ServiceLoader.load(LocaleNameProvider.class)
                        .stream().anyMatch(p ->
                                p.type().getName().equals(
                                        "demo.spi.TestNameProvider")));

        check("number-provider-selected",
                text.equals("12_345~67") == spi);

        check("name-provider-selected",
                (language.equals("Lang-vi")
                && country.equals("Region-VN")) == spi);

        if (spi) {
            ParsePosition pos = new ParsePosition(0);
            Number parsed = fmt.parse(text, pos);

            check("number-roundtrip",
                    parsed != null
                    && Math.abs(parsed.doubleValue() - 12345.67) < 1e-9
                    && pos.getIndex() == text.length());

            check("display-language",
                    language.equals("Lang-vi"));

            check("display-country",
                    country.equals("Region-VN"));

            check("display-name-composed",
                    subject.getDisplayName(custom)
                            .contains("Lang-vi")
                    && subject.getDisplayName(custom)
                            .contains("Region-VN"));

            check("integer-format",
                    NumberFormat.getIntegerInstance(custom)
                            .format(1200).equals("1_200"));

            check("currency-monetary-separators",
                    NumberFormat.getCurrencyInstance(custom)
                            .format(1234.5).contains("1_234~50"));

            check("percent-format",
                    NumberFormat.getPercentInstance(custom)
                            .format(0.25).equals("25%"));

            check("cldr-plain-fallback",
                    !NumberFormat.getNumberInstance(Locale.US)
                            .format(12345.67)
                            .equals("12_345~67"));

            check("default-categories-not-used",
                    !Locale.getDefault(Locale.Category.FORMAT)
                            .equals(custom)
                    && !Locale.getDefault(Locale.Category.DISPLAY)
                            .equals(custom));

        } else {
            check("cldr-number-no-spi",
                    !text.equals("12_345~67"));

            check("cldr-name-no-spi",
                    !language.equals("Lang-vi")
                    && !country.equals("Region-VN"));
        }

        System.out.println("mode=" + args[0]);
        System.out.println("number=" + text);
        System.out.println("language=" + language);
        System.out.println("country=" + country);
        System.out.println("passed=" + passed);
    }
}
```

**Intentional test structure:**

- `ServiceLoader.load(...).stream()` verifies that both implementations are **installed** on the classpath/JAR.
- `number-provider-selected` and `name-provider-selected` verify that **the JDK actually selects** them via public APIs.
- Separating `spi` and `cldr` modes does not switch properties inside one JVM; it tells the test runner which JVM configuration was launched.
- `ParsePosition` ensures the parser reads **the entire formatted text**, not just a prefix.
- `getDisplayName` asserts only the sentinel components since composite-name punctuation can vary.
- The currency check verifies only the simulated numeric characters; it does not assume `zz-ZZ` has a real legal currency code.
- `Locale.US` proves that when the synthetic provider does not cover a real locale, the JDK still falls back properly (via CLDR).
- Neither `Vietnamese` nor `Vietnam` is hard-coded in CLDR-only assertions, avoiding tight coupling to a specific CLDR version.

### 7.6. Explaining the "Consistency" Assertions

| Test | What it protects |
| --- | --- |
| `service-number-installed` / `service-name-installed` | Provider files and classes are packaged and discoverable |
| `number-provider-selected` | `NumberFormat` picks the intended source per JVM config |
| `name-provider-selected` | Locale display names pick the source under the same config |
| `number-roundtrip` | Formatter/parser agree on value and consume full text |
| `display-language` / `display-country` | Both name components are free of accidental CLDR mixing |
| `display-name-composed` | Composite name incorporates the provider-supplied components |
| `integer-format` | Integer factory yields formatting per custom locale |
| `currency-monetary-separators` | Currency formatter uses **monetary** decimal/grouping symbols |
| `percent-format` | `0.25` formats as percentage per provider |
| `cldr-plain-fallback` | Locales outside custom support do not receive sentinels |
| `default-categories-not-used` | Test passes explicit custom locale instead of relying on defaults |
| `cldr-number-no-spi` / `cldr-name-no-spi` | Installed providers are not chosen when configured for CLDR only |

**Never run `ServiceLoader` alone and declare integration verified.** It proves JAR service declarations are valid, not that the JDK is selecting SPI as its locale data source.

## 8. Compiling, Copying Service Descriptors, and Running (Linux/macOS)

Open a terminal in `locale-spi-demo`. Create the output folder, compile all three Java files, and copy `META-INF` to the classpath root:

```bash
mkdir -p build/classes

javac --release 17 -encoding UTF-8 \
  -d build/classes \
  src/demo/spi/TestNumberProvider.java \
  src/demo/spi/TestNameProvider.java \
  src/demo/app/LocaleConsistencyDemo.java

cp -R resources/META-INF build/classes/

java '-Djava.locale.providers=SPI,CLDR' \
  -cp build/classes \
  demo.app.LocaleConsistencyDemo spi

java '-Djava.locale.providers=CLDR' \
  -cp build/classes \
  demo.app.LocaleConsistencyDemo cldr
```

**Why copy?** `javac` does not automatically copy plain-text service configuration files. Without `META-INF/services`, provider classes exist yet the JDK **does not** register them as service providers.

**Why run twice?** `java.locale.providers` is read when JDK locale services initialize. Attempting to call `System.setProperty(...)` inside the same test process may not alter provider selection. Each `java` command starts a fresh JVM with a distinct startup property.

## 9. Equivalent Commands on Windows PowerShell

```powershell
New-Item -ItemType Directory -Path build/classes -Force |
    Out-Null

javac --release 17 -encoding UTF-8 -d build/classes src/demo/spi/TestNumberProvider.java src/demo/spi/TestNameProvider.java src/demo/app/LocaleConsistencyDemo.java

Copy-Item -LiteralPath resources/META-INF -Destination build/classes -Recurse

java '-Djava.locale.providers=SPI,CLDR' -cp build/classes demo.app.LocaleConsistencyDemo spi

java '-Djava.locale.providers=CLDR' -cp build/classes demo.app.LocaleConsistencyDemo cldr
```

In Windows PowerShell 5.1, wrap the entire `-Djava.locale.providers=...` argument in single quotes to avoid unexpected argument splitting. The `,` inside the property specifies JVM provider order, **not** a classpath entry separator.

If you need multiple JARs in `-cp`, use `;` on Windows and `:` on Linux/macOS.

## 10. Verified Stdout from Actual Execution

### 10.1. With `-Djava.locale.providers=SPI,CLDR`

Output on OpenJDK 24:

```text
PASS explicit-locale
PASS service-number-installed
PASS service-name-installed
PASS number-provider-selected
PASS name-provider-selected
PASS number-roundtrip
PASS display-language
PASS display-country
PASS display-name-composed
PASS integer-format
PASS currency-monetary-separators
PASS percent-format
PASS cldr-plain-fallback
PASS default-categories-not-used
mode=spi
number=12_345~67
language=Lang-vi
country=Region-VN
passed=14
```

**Reading the output:** both number formatting and display names come from the custom SPI; because `SPI,CLDR` is enabled, the JDK chooses the providers for `zz-ZZ` and falls back to CLDR for another locale not covered by the provider.

### 10.2. With `-Djava.locale.providers=CLDR`

Using the exact same JAR/classes and the exact same two service files, but launching the process with CLDR only, OpenJDK 24 prints:

```text
PASS explicit-locale
PASS service-number-installed
PASS service-name-installed
PASS number-provider-selected
PASS name-provider-selected
PASS cldr-number-no-spi
PASS cldr-name-no-spi
mode=cldr
number=12,345.67
language=Vietnamese
country=Vietnam
passed=7
```

**Important note:** The three lines `number=12,345.67`, `language=Vietnamese`, and `country=Vietnam` are **observations on the OpenJDK 24 test environment**, not mandatory golden assertions across all JDK/CLDR versions/locales. The `cldr` mode assertions **only require that the sentinels are absent**. Java 26 bundles a newer CLDR version than Java 24; translations and grouping characters can evolve over time.

`ServiceLoader` still finds the providers in CLDR-only mode, yet public locale APIs do not select them. This is the clearest proof of **installed vs. selected**.

## 11. Packaging the JAR and Re-Testing the Artifact

Once `build/classes` holds both `.class` files **and** `META-INF/services`:

```bash
jar --create --file build/locale-spi-demo.jar \
  -C build/classes .

jar --list --file build/locale-spi-demo.jar
```

At minimum, the JAR must contain:

```text
demo/spi/TestNumberProvider.class
demo/spi/TestNameProvider.class
demo/app/LocaleConsistencyDemo.class
META-INF/services/java.text.spi.NumberFormatProvider
META-INF/services/java.util.spi.LocaleNameProvider
```

`jar --list` may include manifest/directory entries; do not assert entry order. Verify the service files **sit at the root**, not relocated by a shading plugin.

Run the packaged artifact:

```bash
java '-Djava.locale.providers=SPI,CLDR' \
  -cp build/locale-spi-demo.jar \
  demo.app.LocaleConsistencyDemo spi
```

Verified result: **14/14 PASS**, identical stdout to Section 10.1. No need to extract the JAR to disk. Testing from the JAR catches a bug often hidden when running inside an IDE: missing service resources in the final build output.

On Windows PowerShell:

```powershell
jar --create --file build/locale-spi-demo.jar -C build/classes .

java '-Djava.locale.providers=SPI,CLDR' -cp build/locale-spi-demo.jar demo.app.LocaleConsistencyDemo spi
```

**`java -cp ... MainClass` does not require a `Main-Class` manifest attribute**. Running `java -jar` has separate manifest requirements; the demo intentionally uses `-cp` to keep classpath lookup explicit.

## 12. Why Are Both NumberFormatProvider and LocaleNameProvider Needed?

Suppose an application installs `TestNumberProvider` and omits `TestNameProvider`. The JDK can still format using sentinel `12_345~67` when `SPI` takes priority, yet:

```java
subject.getDisplayLanguage(custom);
subject.getDisplayCountry(custom);
```

is not handled by your name provider. The runtime may use CLDR/locale fallback or system substitute names.

This is a **mixed-provider** situation: part of the UI uses custom data while another part uses CLDR. It is not an intrinsic JDK bug, though it may **violate product requirements** if you intend a synthetic/custom locale suite to stay unified.

If an application needs only custom numeric rules while keeping CLDR display names, mixed-provider behavior **can be completely valid**. Tests should express the policy:

```text
Policy A — custom locale application:
NumberFormat -> SPI required
Locale display name -> SPI required

Policy B — number-customizing application only:
NumberFormat -> SPI required
Locale display name -> CLDR allowed

Policy C — no customization:
NumberFormat -> CLDR
Locale display name -> CLDR
```

"Consistency" means **adhering to policy**, not forcing the same vendor source for every service regardless of intent.

### What Other Providers Might Need Consideration?

If your product formats additional types, check as well:

- `DecimalFormatSymbolsProvider`: symbols when the application calls that factory directly.
- `CurrencyNameProvider`: currency display names and symbols.
- `DateFormatProvider`, `DateFormatSymbolsProvider`: dates/times.
- `CalendarNameProvider`, `TimeZoneNameProvider`: calendar and time-zone names.
- `CollatorProvider`: locale-aware sorting rules.
- `BreakIteratorProvider`: word/sentence boundary segmentation.

Testing only numbers and display names does not prove the entire date/currency/collation stack is aligned.

## 13. Display Names Can Fall Back Component by Component

When querying:

```java
Locale subject = Locale.forLanguageTag("vi-Latn-VN");
String label = subject.getDisplayName(displayLocale);
```

`getDisplayName` may combine **language + script + country**. A provider might know the display language but not the display script. Javadoc permits name providers to return `null` for an untranslated item; the runtime can then attempt provider/locale fallback per rules.

Test **each component**:

```java
String l = subject.getDisplayLanguage(displayLocale);
String s = subject.getDisplayScript(displayLocale);
String c = subject.getDisplayCountry(displayLocale);
String all = subject.getDisplayName(displayLocale);
```

This is an illustrative snippet given an already defined `displayLocale`. Do not assert `all.startsWith(...)` if business requirements care about accurate **country** or **script**. Composite names can vary in punctuation/locale grammar, so assert punctuation only when required by UX.

### Language Codes and Region Codes Are Not "Display Names"

`subject.getLanguage()` normally returns a code like `vi`. `subject.getCountry()` returns a region like `VN`. `getDisplayLanguage(displayLocale)` and `getDisplayCountry(displayLocale)` return **user-facing names**, which vary by provider and display locale.

Never use `getDisplayName` as a stable database or API key. Display names can change across JDK/CLDR versions, locales, or translation policies. Store identifiers using normalized `Locale.toLanguageTag()` / language tags per contract.

## 14. Choosing Explicit Locales: FORMAT and DISPLAY Categories

A UI may format amounts using `Locale.Category.FORMAT` while displaying language labels using `Locale.Category.DISPLAY`. Both default categories can be configured independently.

```java
Locale f = Locale.getDefault(Locale.Category.FORMAT);
Locale d = Locale.getDefault(Locale.Category.DISPLAY);

NumberFormat amount = NumberFormat.getNumberInstance(f);
String name = Locale.FRANCE.getDisplayCountry(d);
```

Avoid writing:

```java
NumberFormat fmt = NumberFormat.getNumberInstance();
String label = Locale.FRANCE.getDisplayName();
```

and assuming output will match across a developer laptop, a Windows service, and Linux CI. Zero-argument overloads use runtime defaults. For canonical reports, file exports, or fixed API protocols, pass `Locale` explicitly on both sides.

### Consistency Testing Under Product Policy

Example UI policy:
- Labels render in `displayLocale` chosen from the user profile.
- Amounts format in `formatLocale` chosen from the user profile.
- All custom locales must be supported by both SPIs when the feature flag is enabled.
- Other locales fall back to CLDR per JVM config.

Tests must apply **the same configuration** throughout a request. Yet when `formatLocale != displayLocale` is intentional policy, tests **must not treat it as a failure**.

## 15. Consistency Across Format – Parse – Display

Selecting the right formatter is not enough to prove the UI works end-to-end. Given a sample amount `12345.67`, test three dimensions:

1. **Format**: `format(12345.67)` returns the expected sentinel `12_345~67`.
2. **Parse**: `parse("12_345~67", pos)` returns an equivalent number, and `pos.getIndex() == text.length()`.
3. **Display names**: user-facing locale labels route through the intended provider rather than unexpectedly falling back to CLDR.

Do not interpret round-trip as requiring **formatting and parsing every `BigDecimal` to preserve exact precision**. Formatting can round, truncate fraction digits, insert grouping, or attach currency signs. Test contracts must specify precision and rounding policy.

### High-Value Test Inputs

| Group | Input | What to check |
| --- | --- | --- |
| Zero | `0` | No spurious grouping separators |
| Negative | `-1234.5` | Proper minus sign and separators |
| Large | `123456789.25` | Multi-level grouping remains stable |
| Fractions | `0.25` | Number vs. percent factory semantics differ |
| Currency | `1234.50` | Monetary separators, ISO currency policy |
| Boundary rounding | `1.005` or `BigDecimal` variant | Clear rounding mode/precision |
| Parse valid | `12_345~67` | Parsed value and full input consumption |
| Parse trailing | `12_345~67xyz` | Under strict input, trailing content must be rejected |
| Parse wrong separator | `12,345.67` in custom locale | Do not silently accept unintended values |
| Locale unsupported by SPI | `Locale.US` | Falls back per policy without using custom sentinels |
| Display language | `vi` in custom display locale | Yields `Lang-vi` when SPI is selected |
| Display country | `VN` in custom display locale | Yields `Region-VN` when SPI is selected |
| Composite name | `vi-VN` | Contains both components; avoid brittle punctuation hard-coding |

### ParsePosition Is Essential

Some number parsers read a **valid prefix** and stop at the first invalid character. When strict ingestion is needed, verify `ParsePosition.getIndex()` reached **the end of the full string**, while also checking `parsed != null` and error index as needed.

For newer APIs supporting strict parsing settings, consult the Javadoc of your target Java version. Because the demo compiles with `--release 17`, it uses the long-standing `ParsePosition` technique rather than APIs newer than Java 17.

### Thread Safety

`NumberFormat`/`DecimalFormat` are **mutable** objects and should not be shared unsynchronized across request threads. Provider factories in the demo return a new object per call; callers should maintain clear ownership. Likewise, never call `Locale.setDefault` per request, as it affects the entire JVM.

## 16. Providers Must Be Configured Per JVM, Not Switched Mid-Run

`LocaleServiceProvider` reads and caches the provider order configuration. To compare two configurations:

```bash
# First JVM:
java '-Djava.locale.providers=SPI,CLDR' \
  -cp build/classes demo.app.LocaleConsistencyDemo spi

# Second JVM:
java '-Djava.locale.providers=CLDR' \
  -cp build/classes demo.app.LocaleConsistencyDemo cldr
```

If using JUnit within a single JVM and merely running:

```java
System.setProperty("java.locale.providers", "SPI,CLDR");
runTestA();

System.setProperty("java.locale.providers", "CLDR");
runTestB();
```

there is **no guarantee** service lookup will change as intended because provider configuration is already cached. The right approach is:

- Use **forked test JVMs** (Maven Surefire forks, Gradle forked test workers, or `ProcessBuilder`).
- Pass `-Djava.locale.providers` at JVM startup.
- Use one provider configuration per fork.
- Verify both startup property and actual provider selection in output.

If a product dynamically loads plugin providers, classloader visibility and JDK lookup scope add complexity. Never assume dropping a new JAR onto disk makes a new provider appear inside an already-running JVM.

## 17. Classpath, ServiceLoader, and Packaging Providers

### 17.1. Provider Class vs. Service File

In the project:

```text
demo/spi/TestNumberProvider.class
META-INF/services/java.text.spi.NumberFormatProvider
```

Both must be present. If the class exists without the descriptor, `ServiceLoader` will not find the provider. If the descriptor exists but the implementation class cannot be loaded, `ServiceConfigurationError` may be thrown during discovery.

The descriptor must contain the **fully qualified class name**, one class name per line. The file uses UTF-8 and allows comments per service provider configuration syntax. Misspelled packages, renamed classes without descriptor updates, or broken JAR shading all cause runtime errors.

### 17.2. You Must Observe Whether the Provider Is Selected

Running:

```java
boolean installed = ServiceLoader.load(
        NumberFormatProvider.class).stream()
        .anyMatch(x -> x.type().getName().equals(
                "demo.spi.TestNumberProvider"));
```

This illustrative snippet inside a method with appropriate imports proves the provider is **discoverable**, not that `NumberFormat.getNumberInstance(...)` is actually using it.

Next, test the sentinel output:

```java
boolean chosen = NumberFormat
        .getNumberInstance(Locale.forLanguageTag("zz-ZZ"))
        .format(12345.67)
        .equals("12_345~67");
```

A service can be installed **and** discovered successfully yet never selected because `java.locale.providers=CLDR`. The demo's `cldr` mode demonstrates this exact scenario.

### 17.3. Classpath vs. Module Path

Locale service providers can be deployed on either the **application classpath** or the **module path**:

- **Classpath**: uses `META-INF/services/<fully.qualified.Service>`.
- **Named module**: uses `provides ... with ...` in `module-info.java`, ensuring the provider is visible via the system class loader/module resolution per `LocaleServiceProvider` documentation.

Illustrative module descriptor (**not part of the runnable classpath demo**):

```java
module demo.locale.spi {
    provides java.text.spi.NumberFormatProvider
        with demo.spi.TestNumberProvider;
    provides java.util.spi.LocaleNameProvider
        with demo.spi.TestNameProvider;
}
```

When moving to JPMS, configure the module path and module resolution properly. Do not simply copy a classpath `META-INF/services` file and expect it to act as the sole mechanism for a named module. Also remember the JVM must still include `SPI` in `java.locale.providers` to select custom providers.

### 17.4. Provider Visibility and Class Loaders

Documentation requires providers to be visible via the **system class loader** so locale-sensitive service lookup can find them. Frameworks using plugin class loaders, child-first loaders, or custom module layers can exhibit different visibility from an application's direct `ServiceLoader.load(...)` call.

Before concluding "the JDK isn't calling my provider", verify:

1. The provider class is loadable in the runtime context.
2. Service descriptors are packaged properly.
3. The class loader sees the files.
4. The JVM property includes `SPI` in the intended order.
5. `getAvailableLocales` actually includes the expected locale.
6. Provider methods return valid objects/names without throwing exceptions.
7. Under JPMS, the module containing `provides` is resolved.

Do not patch system-level locale properties mid-runtime to cover up a missing service descriptor in the artifact.

## 18. CLDR Can Change Across JDK Upgrades

The JDK uses CLDR data from the Unicode Consortium. Punctuation, localized names, grouping, currency symbols, number patterns, and parsing behavior can change when the CLDR version advances.

Java SE 26 `LocaleServiceProvider` Javadoc lists sample mappings:
- JDK 24 uses **CLDR 46**.
- JDK 25 uses **CLDR 47**.
- JDK 26 uses **CLDR 48**.

CLDR data can update even when Java APIs remain unchanged. Therefore, a test like:

```java
assertEquals("Vietnamese", subject.getDisplayLanguage(Locale.ENGLISH));
```

may make sense if the product mandates an exact English label under a pinned dataset, yet it is a poor choice if you want a generic "locale supported" check across all JDKs and providers.

To write durable tests:

- For **custom SPIs**, use stable sentinel outputs you own and assert them strictly.
- For **CLDR**, assert business/validity invariants, or pin the JDK+CLDR version for golden snapshots.
- When upgrading the JDK, review significant CLDR changes rather than trying to use `COMPAT/JRE` (removed in JDK 23).
- Separate **format output** from **parse rules**: when parsing persisted strings created by an older JDK, test migration against real data and new formats.
- If business rules require byte-for-byte stable formatting, consider a `DecimalFormat` with explicitly defined patterns/symbols or an application-managed locale provider.

Never treat `Locale.ROOT` as an automatic way to freeze all localizations when real user-facing languages are needed. `ROOT` is useful as a neutral locale, not a replacement for locale policies and data sources.

## 19. Testing Consistency in CI and Maven/Gradle

### 19.1. Minimum Matrix

| Environment | Startup providers | What the test must prove |
| --- | --- | --- |
| Directory classpath | `SPI,CLDR` | Custom number + name chosen; 14 PASS |
| Directory classpath | `CLDR` | Both providers still installed but **not** selected; 7 PASS |
| Packaged JAR | `SPI,CLDR` | Service descriptors intact, 14 PASS |
| JAR missing `META-INF/services` | `SPI,CLDR` | Discovery fails or no custom selection; never reports "pass" |
| Different provider order | `CLDR,SPI` | Output follows priority and locale coverage; do not assume SPI wins |
| Locale unsupported by provider | `SPI,CLDR` | Valid fallback to CLDR |
| Named module | `SPI,CLDR` | `provides` and module resolution work |
| JDK upgrade | `SPI,CLDR` and `CLDR` | Custom golden assertions unchanged; CLDR snapshots reviewed |
| Wrong display locale | Any | Labels follow display locale, not confused with subject |
| FORMAT vs. DISPLAY defaults | Any | No hidden dependence when explicit locales are passed |
| Number parsing | Custom SPI | Round-trip within tolerance and full consumption |
| Currency | Custom SPI | Monetary separators independent and policy-compliant |
| Concurrency | Any | Formatter instances not unexpectedly shared mutably |

### 19.2. Forked JVM Tests

With build tools, configure two separate JVM forks with distinct system properties:

```text
test-spi:
  JVM option: -Djava.locale.providers=SPI,CLDR
  args: spi

test-cldr:
  JVM option: -Djava.locale.providers=CLDR
  args: cldr
```

This is a **test matrix description**, not YAML for a specific build tool. In Maven Surefire or Gradle Test, configure fork options on the test task/worker itself. Do not pass properties to the Maven daemon or Gradle daemon and assume test workers inherit them across separate processes.

**Important:** Passing tests on JDK 24 targeting Java 17 **does not guarantee** identical bytes or CLDR English labels on JDK 26. Test provider policy and sentinels rather than hard-coding things outside your contract.

## 20. Validating Names, Formatting, and Parsing Untrusted Input

Numeric input from users may use `,`, `.`, ordinary spaces, or narrow no-break spaces depending on locale. Display output may also use digits from non-ASCII numeral systems. Never parse a localized number simply via:

```java
Double.parseDouble(userInput);
```

when the UI displays or accepts numbers formatted via `NumberFormat` outside Java's floating-point literal syntax. Conversely, never emit `NumberFormat.format(...)` as machine-readable protocol/JSON fields where contracts specify locale-independent numbers.

**Rules:**

- **UI:** format/parse per locale and policy.
- **JSON/API numeric fields:** serialize numbers per protocol contract, without localized grouping.
- **DB numerics:** store exact numeric or decimal values, not formatted strings, for calculations.
- **Localized display names:** store stable language tags/codes; render names only for display.
- **Input security:** bound input length, detect trailing characters, validate minus signs, separators, special values, and numeric ranges.

Do not blindly apply `String.replace(",", "")` or `replace("~", ".")` across all locales. Characters carry different meanings across languages; mutating strings without validation can corrupt data silently.

## 21. Common Errors

**Error 1 — Implementation present without `META-INF/services`.**  
Having the class in the JAR is not enough. Add a service descriptor with the exact service type name and implementation class name.

**Error 2 — Service descriptor present without enabling SPI.**  
The Java SE 26 default is `CLDR`. Pass `-Djava.locale.providers=SPI,CLDR` at startup when providers should be selected.

**Error 3 — Assuming `ServiceLoader` seeing a provider means the JDK uses it.**  
Discovery differs from selection; verify actual `NumberFormat` and `Locale.getDisplay...` outputs.

**Error 4 — Installing `NumberFormatProvider` while forgetting `LocaleNameProvider`.**  
Numbers come from SPI while display names come from CLDR; tests should detect this when policy requires consistency.

**Error 5 — Confusing `NumberFormatProvider` with `DecimalFormatSymbolsProvider`.**  
One SPI builds formatters; the other builds symbol objects. Test both separately if the app uses both paths.

**Error 6 — Calling `setGroupingSeparator` and `setDecimalSeparator` and expecting currency to follow automatically.**  
Currency patterns use separate **monetaryGroupingSeparator/monetaryDecimalSeparator** settings; set both pairs.

**Error 7 — Swapping subject and display locale.**  
`subject.getDisplayLanguage(displayLocale)` returns the name of `subject` in the viewer's language; do not format `subject` in itself unless intentional.

**Error 8 — Treating `Locale.getDisplayName()` as an identifier key.**  
Names vary with display locale, provider, and CLDR. Store stable language tags/codes.

**Error 9 — Failing to distinguish `Locale.Category.FORMAT` and `DISPLAY`.**  
Overloads omitting a locale argument can consult two distinct default categories.

**Error 10 — Changing `java.locale.providers` via `System.setProperty` between two tests.**  
Provider order is cached; fork a fresh JVM with the startup property.

**Error 11 — Using `COMPAT`/`JRE` to demand old formats on JDK 26.**  
Legacy provider data was removed in JDK 23. Use CLDR, explicit patterns, or a contract-compliant custom SPI.

**Error 12 — Asserting verbatim CLDR English display names forever.**  
CLDR data changes across JDKs. Pin golden strings only when pinning the data/JDK version or when mandated by UX contracts.

**Error 13 — Failing to verify parsing consumed the whole input.**  
`NumberFormat.parse` can accept a prefix. Use `ParsePosition` and confirm the index reached the end.

**Error 14 — Using `double` to store exact money.**  
`double` suffers binary rounding error; use `BigDecimal` and a precision policy for money, formatting with `NumberFormat` only for display.

**Error 15 — Skipping fallback tests when a custom locale is absent.**  
When SPI does not cover a locale, the JDK may use candidate locales or CLDR. Test real cases outside `getAvailableLocales`.

**Error 16 — Dropping service descriptors when shading/building a fat JAR.**  
Build plugins may overwrite `META-INF/services`. Inspect final artifact contents and test running directly from the JAR.

**Error 17 — Sharing a mutable `NumberFormat` across threads.**  
Not thread-safe by default. Create or clone formatters per request and test concurrency.

**Error 18 — Expecting `getDisplayName` to have fixed punctuation across locales.**  
Components and separators localize. Test individual components unless UX mandates a fixed layout.

**Error 19 — Expecting a locale SPI to translate every single name even when unavailable.**  
A name provider may return `null` for unknown names; fallback is part of the framework contract. Test coverage for required names.

**Error 20 — Overlooking policies where FORMAT and DISPLAY intentionally differ.**  
Numbers and labels do not always share the same locale. Consistency means honoring **the designed policy**, not forcing everything to one locale.

## 22. Knowledge Self-Check

**1. What is the default `java.locale.providers` on Java SE 26?**  
`CLDR`. If custom classpath locale SPIs are needed, enable `SPI` explicitly.

**2. Does `NumberFormatProvider` automatically change `Locale.getDisplayCountry`?**  
No. Country names belong to `LocaleNameProvider`.

**3. If `ServiceLoader` finds a provider, is the JDK guaranteed to select it?**  
No. Provider order and locale coverage govern selection.

**4. Which setting prioritizes SPI first and falls back to CLDR?**  
`-Djava.locale.providers=SPI,CLDR`, passed at JVM startup.

**5. Why shouldn't you change this property between two JUnit tests in the same JVM?**  
Provider order is read and cached; you must fork separate JVMs.

**6. Why does the demo use `zz-ZZ` instead of a real locale?**  
It is a synthetic sentinel locale that tests source selection without depending on any real country's CLDR golden data.

**7. Which locale's name does `subject.getDisplayLanguage(displayLocale)` return?**  
The language name **of `subject`**, rendered in **`displayLocale`**.

**8. Why must the demo currency formatter call both monetary setters?**  
Monetary grouping and decimal separators can differ from ordinary number separators.

**9. How do you verify parsing consumed all of `"12_345~67"`?**  
Check the parsed value and `ParsePosition.getIndex() == text.length()`.

**10. What are the two service filenames in the demo?**  
`META-INF/services/java.text.spi.NumberFormatProvider` and `META-INF/services/java.util.spi.LocaleNameProvider`.

**11. How do you install providers in a named module?**  
Use `provides ... with ...` in `module-info.java` and ensure the module is resolved, rather than relying solely on classpath descriptors.

**12. Can `COMPAT`/`JRE` restore legacy data on JDK 26?**  
No. That legacy data was removed in JDK 23.

**13. Why does CLDR-only mode still PASS the `service-installed` tests?**  
Because service discovery still locates the provider classes, even though the JDK does not select them when configured for CLDR only.

**14. If amounts use format locale `en-US` while labels use display locale `vi-VN`, is that automatically a bug?**  
No, if that matches the application's policy.

**15. Why shouldn't localized display names be used as database primary keys?**  
Names can vary by locale, CLDR version, and provider. Store stable language tags/codes.

## Maintained Official Documentation

- [Oracle Java SE 26 — `LocaleServiceProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): provider order, `java.locale.providers`, CLDR default, SPI classpath/module deployment, fallback, and caching.
- [Oracle Java SE 26 — `NumberFormatProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/spi/NumberFormatProvider.html): number/integer/currency/percent factories and provider contract.
- [Oracle Java SE 26 — `LocaleNameProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleNameProvider.html): language/region/script/variant names, returning `null` for unknown names, and display-locale rules.
- [Oracle Java SE 26 — `Locale`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): `FORMAT`/`DISPLAY` categories, language tags, and `getDisplay...` methods.
- [Oracle Java SE 26 — `NumberFormat`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html): locale-aware formatting/parsing, currency/percent/integer/number methods.
- [Oracle Java SE 26 — `DecimalFormatSymbols`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DecimalFormatSymbols.html): ordinary vs. monetary decimal/grouping separators.
- [Oracle Java SE 26 — `DecimalFormat`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DecimalFormat.html): localized decimal patterns and parsing.
- [Oracle Java SE 26 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): provider declarations, discovery, modules, and services.
- [Oracle JDK 26 Supported Locales](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html): provider categories and bundled CLDR version in the JDK.
- [Oracle JDK Migration Guide — `JRE`/`COMPAT` removed](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html): guidance on migrating from legacy data to CLDR or custom providers.

**Key Takeaway:** Locale SPI is more than dropping a JAR on disk. To keep **numbers and display names consistent**, identify content/display/format locales, verify each SPI has its proper service descriptor, enable `SPI` at JVM startup, and assert against **actual locale-sensitive APIs** rather than `ServiceLoader` alone. Assert custom sentinels strictly; test CLDR outputs by policy and data version rather than forcing every Java release to freeze translations or punctuation forever.