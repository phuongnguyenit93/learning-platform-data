# DecimalFormatSymbolsProvider and Number Formatting Symbol Sets in Java Locale SPI

`java.text.spi.DecimalFormatSymbolsProvider` is a **Service Provider Interface (SPI)** that lets an application or library supply number formatting symbol sets for supported `Locale`s. These symbol sets live in `java.text.DecimalFormatSymbols`: decimal separator, grouping separator, zero digit, minus sign, percent sign, per-mille sign, infinity/NaN representations, and currency symbols.

The `DecimalFormatSymbolsProvider` API was introduced in Java 6 and **remains applicable in Java 17+ and current JDKs**. It is a form of locale data extension, not a way to create a new formatter or a replacement for numeric computation. In modern JDKs, **CLDR is the default locale data source**; for the JVM to discover and use an application-supplied provider, you must register the service properly and **configure `SPI` in `java.locale.providers`**.

This guide covers in full:

- How `DecimalFormatSymbolsProvider` differs from `DecimalFormatSymbols` and `DecimalFormat`.
- `getAvailableLocales`, `isSupportedLocale`, `getInstance(Locale)`, and the provider contract.
- Key symbols and their effect on formatting/parsing.
- Packaging the `META-INF/services` descriptor and choosing `SPI`/`CLDR` ordering.
- A **Java 17+ example compiled, run, and verified** on JDK 24.
- How to avoid recursion when a provider calls `DecimalFormatSymbols.getInstance`.
- Unicode numbering systems, multi-threaded applications, JPMS, currency, parsing, and common pitfalls.

## 1. Three Abstractions to Distinguish

| API | Role | Usage |
| --- | --- | --- |
| `DecimalFormatSymbols` | Mutable object holding **symbols** for number formatting. | `DecimalFormatSymbols.getInstance(locale)`, separator getters/setters. |
| `DecimalFormatSymbolsProvider` | **SPI** factory returning symbol sets for locales the provider declares it supports. | Subclass it and register in `META-INF/services` or JPMS `provides`. |
| `DecimalFormat` | Formatter/parser using patterns, rounding, grouping, and symbols. | `new DecimalFormat("#,##0.00", symbols)`. |
| `NumberFormat` | Base API for formatting numbers, percentages, and currencies. | `NumberFormat.getNumberInstance(locale)` or other factories. |
| `NumberFormatProvider` | A **separate SPI** for `NumberFormat` instances. | Not automatically replaced by `DecimalFormatSymbolsProvider`. |

One way to visualize it:

```text
Locale zz-ZZ or en-US
          |
          v
DecimalFormatSymbols.getInstance(locale)
          |
          v
Locale providers: SPI / CLDR / HOST
          |
          v
DecimalFormatSymbols { decimal=':', grouping='|' }
          |
          v
new DecimalFormat("#,##0.00", symbols)
          |
          v
      "12|345:67"
```

This is a conceptual diagram, not a trace guaranteed by the Java API. Actual results depend on the locale, provider source order, supported locales, Unicode extensions, and formatter.

**Note:** `DecimalFormatSymbolsProvider` is an **abstract class**, even though it is called a "service provider interface". It extends `java.util.spi.LocaleServiceProvider` in `java.base`; no external dependencies beyond the JDK are needed.

## 2. Symbols Held by DecimalFormatSymbols

| Method | Meaning | Example |
| --- | --- | --- |
| `getDecimalSeparator()`, `setDecimalSeparator(char)` | Symbol separating integer and fractional parts. | `'.'` or `','` |
| `getGroupingSeparator()`, `setGroupingSeparator(char)` | Digit grouping separator. | `','`, space, `'|'` in demo |
| `getZeroDigit()`, `setZeroDigit(char)` | Zero digit of the appropriate localized numeral system. | `'0'` |
| `getMinusSign()`, `setMinusSign(char)` | Negative sign. | `'-'` |
| `getPercent()`, `setPercent(char)` | Percent symbol. | `'%'` |
| `getPerMill()`, `setPerMill(char)` | Per-mille symbol. | `'‰'` |
| `getInfinity()`, `setInfinity(String)` | String representing infinity. | `"∞"` |
| `getNaN()`, `setNaN(String)` | String representing not-a-number. | `"NaN"` |
| `getDigit()`, `setDigit(char)` | Digit placeholder symbol in localized patterns. | `'#'` |
| `getPatternSeparator()`, `setPatternSeparator(char)` | Separates positive/negative subpatterns in localized patterns. | `';'` |
| `getMonetaryDecimalSeparator()`, `setMonetaryDecimalSeparator(char)` | Decimal symbol in currency formatting. | May differ from ordinary separator |
| `getMonetaryGroupingSeparator()`, `setMonetaryGroupingSeparator(char)` | Grouping symbol in currency formatting. | May differ from ordinary separator |
| `getCurrencySymbol()`, `setCurrencySymbol(String)` | Display currency symbol. | `"$"` |
| `getInternationalCurrencySymbol()`, `setInternationalCurrencySymbol(String)` | International currency code. | `"USD"` |
| `getExponentSeparator()`, `setExponentSeparator(String)` | Exponent symbol for scientific notation. | `"E"` |

**Symbols do not cover all rules:** `DecimalFormat` also defines the pattern, fraction digit counts, rounding mode, grouping size, prefixes/suffixes, and parsing behavior. A locale provider returning the right grouping separator does not mean the application automatically has proper **currency rules**, **numeric precision**, or **formatting for financial calculations**.

### 2.1. Patterns and Output Symbols Are Different

```java
// Code snippet inside a method, with Locale locale and imports in place:
DecimalFormatSymbols symbols = DecimalFormatSymbols.getInstance(locale);
DecimalFormat formatter = new DecimalFormat("#,##0.00", symbols);
String value = formatter.format(12345.67);
```

The pattern `"#,##0.00"` uses **non-localized syntax**: `','` and `'.'` in the pattern are structural symbols. If `symbols` contains `grouping='|'` and `decimal=':'`, the output is `"12|345:67"`. **You do not need to—and must not—change the pattern to `"#|##0:00"`** when using the `DecimalFormat(String, DecimalFormatSymbols)` constructor.

Distinguish `applyPattern` (non-localized) from `applyLocalizedPattern` (reads pattern symbols according to the locale), and distinguish pattern placeholders from printed symbols. For instance, `'#'` in a pattern means "optional digit", not a literal character to emit in the result.

### 2.2. Display Data Is Not Calculation Data

`"12|345:67"` is **localized text**, not a `double` or `BigDecimal`. Never store localized text as the source numeric value if the data must be reused across environments; keep numbers in an appropriate numeric type and format only for display.

For currency, use `BigDecimal` alongside a currency/rounding policy rather than relying on a nice-looking symbol to determine precision. Monetary decimal separators can differ from ordinary ones; a provider should configure monetary symbols accordingly when needed.

## 3. Java Contract of DecimalFormatSymbolsProvider

The class should be declared as:

```java
public final class MyProvider extends DecimalFormatSymbolsProvider {
    // getAvailableLocales() and getInstance(Locale)
}
```

This is an illustrative skeleton; imports and method implementations are omitted. The provider must be a concrete class that the runtime can load and instantiate according to `ServiceLoader`/module rules.

### 3.1. `getAvailableLocales()`

```java
@Override
public Locale[] getAvailableLocales() {
    return new Locale[] {
        Locale.forLanguageTag("zz-ZZ"),
        Locale.US
    };
}
```

- The method returns an array of locales the provider claims to have data for.
- Return a fresh array or copy rather than letting callers mutate a shared array.
- Do not advertise locales you cannot serve accurately.
- Do not return `null` instead of an array or put `null` elements inside it.
- `zz-ZZ` in this lesson is a **simulated locale** to demonstrate the SPI mechanism, not a real country's number formatting standard.
- `Locale.US` is added solely to test **precedence between SPI and CLDR** for a locale already supported by the JDK.

`DecimalFormatSymbols.getAvailableLocales()` may return locales from multiple active runtime sources. That list **does not prove** which provider is actually selected for a given locale.

### 3.2. `getInstance(Locale locale)`

```java
@Override
public DecimalFormatSymbols getInstance(Locale locale) {
    Objects.requireNonNull(locale, "locale");
    if (!isSupportedLocale(locale)) {
        throw new IllegalArgumentException("Unsupported locale: " + locale);
    }
    DecimalFormatSymbols symbols =
            DecimalFormatSymbols.getInstance(Locale.ROOT);
    symbols.setGroupingSeparator('|');
    symbols.setDecimalSeparator(':');
    return symbols;
}
```

This is a snippet inside the provider, requiring imports for `DecimalFormatSymbols`, `Objects`, and `Locale`. The method must:

1. Accept the requested `Locale`.
2. Return a **new `DecimalFormatSymbols`** for a locale the provider declares it supports.
3. Throw `NullPointerException` when `locale` is null.
4. Throw `IllegalArgumentException` when the requested locale is not among those supported by the provider.
5. Never return `null` or share a single mutable `DecimalFormatSymbols` singleton across callers.
6. Respect Unicode locale extensions according to the data policy declared by the provider.

### 3.3. Warning Against Recursive Provider Lookup

When `SPI` takes priority and the provider includes `Locale.US` in `getAvailableLocales()`, calling inside the provider:

```java
// Anti-pattern when the provider also supports Locale.US:
DecimalFormatSymbols symbols =
        DecimalFormatSymbols.getInstance(Locale.US);
```

can cause the runtime to call back into **the same provider**, resulting in recursive lookup/stack overflow. In the demo, the provider uses `DecimalFormatSymbols.getInstance(Locale.ROOT)`: `Locale.ROOT` is **not in the set supported by the demo provider**, so the baseline comes from another source without re-entering the same branch.

In production, it is better to have an independent baseline data source, clearly define supported locales, and test for recursion. Never work around it by catching `StackOverflowError`; fix the lookup design.

### 3.4. `isSupportedLocale(Locale)`

`LocaleServiceProvider` provides a default implementation of `isSupportedLocale(locale)` based on `getAvailableLocales()`. During the default check, **Unicode locale extensions are ignored**, yet real requests can contain `-u-nu-...` to specify a numbering system.

If you need to distinguish extensions such as `u-nu-latn` and `u-nu-arab`, the provider must have an explicit compatibility policy and may override `isSupportedLocale`. Checking only `locale.getLanguage()` and blindly returning the same symbol set for every numbering system can yield incorrect output.

## 4. Locale Data Sources and the java.locale.providers Property

Sources in current JDKs:

| Provider type | Role | When to use |
| --- | --- | --- |
| `CLDR` | Standard locale data in the JDK from Unicode CLDR. | Default on modern JDKs. |
| `SPI` | Locale Service Providers installed by applications/libraries. | Must be added to provider order to use custom SPIs. |
| `HOST` | Data matching operating system locale settings, if supported by the implementation. | Use deliberately; consistency across OSes is not guaranteed. |

`java.locale.providers` is a JVM system property **read and cached when the locale service infrastructure initializes**:

```text
-Djava.locale.providers=SPI,CLDR
```

Prioritizes SPI, falling back to CLDR if no suitable provider exists. Conversely:

```text
-Djava.locale.providers=CLDR,SPI
```

Prioritizes CLDR for locales supported by CLDR; SPI is consulted according to fallback/availability as applicable.

**Important:**

- The modern Java default is equivalent to `CLDR`; do not expect a custom service provider on the classpath to alter output until you enable `SPI`.
- Set `-Djava.locale.providers=...` on the **JVM startup command**; do not expect `System.setProperty(...)` mid-execution to replace the cached configuration.
- **Do not use legacy `COMPAT`/`JRE` locale-data providers in new solutions**; that legacy data has been removed from current JDKs.
- Provider order affects multiple categories of locale-sensitive services, not just a single isolated call.
- Each SPI is a distinct service. `DecimalFormatSymbolsProvider` and `NumberFormatProvider` are not interchangeable.
- The CLDR version bundled with the JDK can change behavior across runtime upgrades, so test the official locales your product uses.

## 5. Working Java 17+ Example: Create, Register, and Verify a Provider

This exercise uses **two classes** and **one service configuration file**. No external libraries beyond the JDK are needed.

**Goal:** create a provider supporting `zz-ZZ` and `en-US` with simulated symbols `grouping='|'`, `decimal=':'`. Then run two commands with different provider orders to observe the effect.

### 5.1. Project Structure

```text
locale-spi-demo/
  provider-src/
    demo/
      spi/
        CustomSymbolsProvider.java
  app-src/
    demo/
      LocaleSpiDemo.java
  build/                         (created when running commands)
    provider/
      demo/spi/CustomSymbolsProvider.class
      META-INF/services/java.text.spi.DecimalFormatSymbolsProvider
    app/
      demo/LocaleSpiDemo.class
```

`build/provider` and `build/app` keep the provider implementation separate from the application class. The `ServiceLoader` configuration file sits **inside the provider's output**.

### 5.2. `provider-src/demo/spi/CustomSymbolsProvider.java`

```java
package demo.spi;

import java.text.DecimalFormatSymbols;
import java.text.spi.DecimalFormatSymbolsProvider;
import java.util.Locale;
import java.util.Objects;

public final class CustomSymbolsProvider extends DecimalFormatSymbolsProvider {
    private static final Locale CUSTOM = Locale.forLanguageTag("zz-ZZ");

    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[] {CUSTOM, Locale.US};
    }

    @Override
    public DecimalFormatSymbols getInstance(Locale locale) {
        Objects.requireNonNull(locale, "locale");
        if (!isSupportedLocale(locale)) {
            throw new IllegalArgumentException("Unsupported locale: " + locale);
        }
        DecimalFormatSymbols symbols = DecimalFormatSymbols.getInstance(Locale.ROOT);
        symbols.setGroupingSeparator('|');
        symbols.setDecimalSeparator(':');
        symbols.setMonetaryGroupingSeparator('|');
        symbols.setMonetaryDecimalSeparator(':');
        return symbols;
    }
}
```

Four points to observe:

1. The provider **extends `DecimalFormatSymbolsProvider`**, not `DecimalFormatSymbols`.
2. `getAvailableLocales` declares both a simulated locale and a locale already present in CLDR.
3. `getInstance` validates the locale and returns a **new symbols instance**.
4. `Locale.ROOT` serves as the baseline so there is **no recursion** back into this provider for `Locale.US`, which the provider itself supports.

In a real product, each locale requires standards-compliant symbols. The `'|'`/`':'` characters here serve only to verify SPI lookup and should not go straight into a user interface.

### 5.3. `app-src/demo/LocaleSpiDemo.java`

```java
package demo;

import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.util.Locale;

public final class LocaleSpiDemo {
    private static void show(String label, Locale locale) {
        DecimalFormatSymbols symbols = DecimalFormatSymbols.getInstance(locale);
        System.out.println(label + ".symbols=" +
                symbols.getGroupingSeparator() + symbols.getDecimalSeparator());
        DecimalFormat format = new DecimalFormat("#,##0.00", symbols);
        System.out.println(label + ".formatted=" + format.format(12345.67));
    }

    public static void main(String[] args) {
        show("custom", Locale.forLanguageTag("zz-ZZ"));
        show("enUS", Locale.US);
    }
}
```

Why instantiate `DecimalFormat` directly? Because this lesson tests **`DecimalFormatSymbolsProvider`**. `NumberFormat.getNumberInstance(locale)` may go through a separate factory/source, so you should not call it and assume all symbols come from this custom provider.

### 5.4. Registering `META-INF/services`

Create a file at the exact path:

```text
build/provider/META-INF/services/java.text.spi.DecimalFormatSymbolsProvider
```

**UTF-8** content (single line):

```text
demo.spi.CustomSymbolsProvider
```

The filename must be the **fully qualified service type name**, and the file lists the **fully qualified implementation class name**. Do not add a `.txt` suffix, do not misspell it as `javax.text.spi`, and ensure the file appears at the proper location in the classpath/provider JAR.

### 5.5. Bash Commands (Linux/macOS)

From the project directory:

```bash
mkdir -p build/provider/META-INF/services build/app
javac --release 17 -d build/provider provider-src/demo/spi/CustomSymbolsProvider.java
printf 'demo.spi.CustomSymbolsProvider\n' > build/provider/META-INF/services/java.text.spi.DecimalFormatSymbolsProvider
javac --release 17 -d build/app app-src/demo/LocaleSpiDemo.java

java -Djava.locale.providers=SPI,CLDR -cp "build/provider:build/app" demo.LocaleSpiDemo
java -Djava.locale.providers=CLDR,SPI -cp "build/provider:build/app" demo.LocaleSpiDemo
```

On Linux/macOS, `:` separates classpath entries. `-D...` must appear before the main class name so the JVM treats it as a system property.

### 5.6. PowerShell (Windows)

```powershell
New-Item -ItemType Directory -Force build/provider,build/app,build/provider/META-INF/services | Out-Null
javac --release 17 -d build/provider provider-src/demo/spi/CustomSymbolsProvider.java

$utf8 = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText("build/provider/META-INF/services/java.text.spi.DecimalFormatSymbolsProvider", "demo.spi.CustomSymbolsProvider" + [Environment]::NewLine, $utf8)

javac --release 17 -d build/app app-src/demo/LocaleSpiDemo.java

java '-Djava.locale.providers=SPI,CLDR' -cp 'build/provider;build/app' demo.LocaleSpiDemo
java '-Djava.locale.providers=CLDR,SPI' -cp 'build/provider;build/app' demo.LocaleSpiDemo
```

On Windows, the classpath uses `;`. `UTF8Encoding($false)` in the PowerShell example writes the service file **without a BOM**, avoiding hidden characters before the class name.

### 5.7. Verified Execution Results

Compiled with `javac --release 17` and run with JDK 24 on Windows, using proper SPI registration and two separate JVMs.

**With `SPI,CLDR`:**

```text
custom.symbols=|:
custom.formatted=12|345:67
enUS.symbols=|:
enUS.formatted=12|345:67
```

**With `CLDR,SPI`:**

```text
custom.symbols=|:
custom.formatted=12|345:67
enUS.symbols=,.
enUS.formatted=12,345.67
```

Interpretation:

- `SPI,CLDR`: the custom provider is chosen first for both `zz-ZZ` and `en-US`.
- `CLDR,SPI`: in the JDK 24 test, CLDR supplies the standard symbol set for `en-US`, while the synthetic locale `zz-ZZ` continues to be handled by SPI.
- This is **output from verified execution**, not merely a prediction from documentation.
- CLDR and locale coverage can evolve across JDKs; test against your target runtime rather than assuming every synthetic locale will always belong to SPI.

**Conclusion:** you must have the provider code, service descriptor, runtime classpath, and proper provider order all in place. Having just one of the four is not enough to guarantee the service is used.

## 6. Why You Should Not Confuse SPI Factories

`java.text.spi.DecimalFormatSymbolsProvider` supplies **symbols**. `java.text.spi.NumberFormatProvider` supplies **number formatter instances**, which is a separate extension point.

Therefore:

```java
// Tests the symbols provider registered by the application:
DecimalFormatSymbols symbols = DecimalFormatSymbols.getInstance(locale);
DecimalFormat custom = new DecimalFormat("#,##0.00", symbols);
```

is not equivalent to:

```java
// NumberFormat factory path, which may use another source/provider:
NumberFormat number = NumberFormat.getNumberInstance(locale);
```

Both are illustrative code snippets requiring imports and a supplied `locale`. Do not write a test that only calls `NumberFormat.getNumberInstance` and conclude `DecimalFormatSymbolsProvider` is broken; test the `DecimalFormatSymbols.getInstance` API first.

When you only need to change symbol sets on **one screen**, a manually configured `DecimalFormatSymbols` passed to `DecimalFormat` is usually simpler than installing an application-wide provider. SPI fits when you have a **genuine source of locale data**, need consistent behavior across call sites, manage many locales, and control provider lookup.

## 7. Unicode Locale Extensions and Numbering Systems

A `Locale` can also contain **BCP 47 Unicode extensions**. For example:

```java
// Java 17+ snippet; requires import java.util.Locale:
Locale arabicDigits = Locale.forLanguageTag("ar-u-nu-arab");
Locale latinDigits = Locale.forLanguageTag("ar-u-nu-latn");
```

`nu` requests a specific **numbering system**. Hence, the same language `ar` may need different digits or symbols depending on the extension.

`LocaleServiceProvider.isSupportedLocale` by default **ignores extensions during comparison**. If a provider selects symbols solely by `locale.getLanguage()`, it may return the wrong result for the requested numeral system.

In a real implementation:

1. Determine which extensions the provider can support.
2. Read `locale.getUnicodeLocaleType("nu")` when `nu` is meaningful to the data.
3. Advertise in `getAvailableLocales` only where genuine coverage exists.
4. Consider overriding `isSupportedLocale` if specific extensions must be distinguished.
5. Choose symbols, zero digit, and separators appropriate to the numbering system.
6. Test both **formatting and parsing**, because a string can display nicely yet fail to parse consistently.

`DecimalFormatSymbols.setZeroDigit(char)` is used when the numeral system has a contiguous range of digits; not every numeral system in the world maps to ten consecutive `char` values. For complex requirements, evaluate formatter limits and suitable supporting libraries.

## 8. Formatting and Parsing Must Be Tested Separately

If an app displays `"12|345:67"` using the sample provider, **`Double.parseDouble("12|345:67")` will not understand it** as a localized number. `Double.parseDouble` uses standard non-localized numeric syntax; formatted values should be parsed with a formatter configured with matching symbols if the business logic genuinely accepts localized numbers.

Pattern for checking that a parser consumed the entire input:

```java
// Integration snippet; requires importing java.text.ParsePosition,
// java.text.DecimalFormat, and java.text.DecimalFormatSymbols.
DecimalFormatSymbols symbols = DecimalFormatSymbols.getInstance(locale);
DecimalFormat format = new DecimalFormat("#,##0.00", symbols);
format.setParseBigDecimal(true);

String input = "12|345:67";
ParsePosition position = new ParsePosition(0);
Number parsed = format.parse(input, position);
if (parsed == null || position.getIndex() != input.length()) {
    throw new IllegalArgumentException("Invalid localized number");
}
```

This checks whether the **entire string was accepted**, though it does not by itself enforce strict grouping or business validity. If the parser is lenient, it may accept strings that do not match the exact layout you intend. Newer JDKs provide APIs to control parsing strictness; if targeting Java 17, write validation suited to your target version.

The symbol set must be designed to avoid ambiguity—for example, keeping grouping and decimal separators **distinct**. Percent, per-mille, currency symbol, negative prefix/suffix, and zero digit also need testing.

For machine-to-machine data, use JSON numbers/`BigDecimal` or protocols with deterministic syntax—**never use localized output** as a stored value or identifier key.

## 9. Installing a Provider on the Module Path

On the classpath, providers are registered with `META-INF/services` as shown in the example. On the **JPMS module path**, you can use `module-info.java` with `provides`:

```java
// Illustrative module-info.java for the provider module:
module demo.symbols.provider {
    provides java.text.spi.DecimalFormatSymbolsProvider
        with demo.spi.CustomSymbolsProvider;
}
```

This is an **illustrative module descriptor**, not a standalone runnable modular project. The provider implementation must have the right class name and visibility, the module must be resolved by the runtime for service loading, and the application must still include `SPI` in `java.locale.providers` when SPI should be used.

**Do not confuse `ServiceLoader` with locale service lookup:** `ServiceLoader.load(DecimalFormatSymbolsProvider.class)` may find the implementation, yet `DecimalFormatSymbols.getInstance(locale)` is still governed by provider order and locale support. The mere presence of the service class does not guarantee it is selected.

You do not need to patch `java.base` or modify JDK classes to install a provider.

## 10. Designing a Safe and Maintainable Provider

### 10.1. Return New Objects; Do Not Share Mutable DecimalFormatSymbols

`DecimalFormatSymbols` has setters and is a mutable object. A provider returning a shared static singleton lets one caller modify separators and cause unexpected side effects for another caller.

```java
// Illustrative anti-pattern: do not use in production.
private static final DecimalFormatSymbols SHARED =
        DecimalFormatSymbols.getInstance(Locale.ROOT);

@Override
public DecimalFormatSymbols getInstance(Locale locale) {
    return SHARED;
}
```

This snippet is not a standalone class. A contract-compliant provider must return a **new instance**, or clone appropriate underlying data on every call, and validate the requested locale.

### 10.2. Do Not Share a Static DecimalFormat Across Threads

`DecimalFormat` is mutable and is not guaranteed to be thread-safe if the same instance is shared with state changes. In multi-threaded web applications, create a formatter per operation/request, or synchronize if genuinely shared. Never mutate the symbols of a formatter currently in use by another thread.

### 10.3. Avoid Unpredictable Performance and Side Effects

`getInstance(locale)` may be called frequently. If an implementation repeatedly fetches data over a network or from disk without proper caching or timeouts, formatting a number can become slow, prone to I/O errors, or an internal DoS vector.

Your design should:

- Use locale data from reliable, tested sources.
- Cache **immutable data**, rather than caching and returning the same mutable `symbols` instance.
- Have a clear policy for locale data updates/versions.
- Fail explicitly when data is invalid rather than guessing and misformatting.
- Avoid logging sensitive monetary values or configurations in errors and traces.
- Ensure a locale's symbols remain stable enough for consistent formatting/parsing.

### 10.4. Locale Data and JDK Versions

The JDK may update CLDR data across versions, altering separators, currency symbols, or locale coverage. Applications must test on the actual deployed JDK and distinguish output **guaranteed by a custom provider** from output **dependent on CLDR/OS**.

**Do not use obsolete `COMPAT`/`JRE` locale-data sources** in new solutions. Those legacy providers have been removed in current JDKs; use `CLDR`/`SPI`/`HOST` per current documentation.

## 11. Common Errors and Troubleshooting

| Symptom | Common cause | Solution |
| --- | --- | --- |
| Custom provider has no effect | JVM defaults to CLDR; `SPI` is not enabled. | Launch with `-Djava.locale.providers=SPI,CLDR`. |
| App sees service via `ServiceLoader` but symbols are unchanged | Locale data lookup chooses CLDR first or locale is unsupported. | Check property and `getAvailableLocales`. |
| `ServiceConfigurationError` on load | Wrong service filename/class name, inaccessible provider class, bad constructor. | Verify classpath, UTF-8 descriptor, fully qualified name. |
| File in wrong location inside JAR | `META-INF/services` not packaged properly. | Inspect `jar tf provider.jar` and build resources. |
| Provider returns `null` | Violates `getInstance` contract; caller gets no valid symbols. | Return a new instance or throw an explicit error. |
| `IllegalArgumentException` when calling provider directly | Locale outside supported set. | Check `isSupportedLocale`/`getAvailableLocales`. |
| Recursion / `StackOverflowError` | Provider fetches baseline from `getInstance` for a locale it serves itself. | Obtain baseline independently or from a locale not served by this provider. |
| Changing property at runtime has no effect | Provider order was already cached. | Pass property on the `java -D...` launcher. |
| `en-US` still uses standard symbols even though provider includes `en-US` | `CLDR` precedes `SPI`. | Check source order; do not confuse registration with priority. |
| Changing `"#,##0.00"` to `"#|##0:00"` | Confusing pattern syntax with output symbols. | Keep non-localized pattern and configure symbols. |
| `NumberFormat.getNumberInstance` gives unexpected output | `NumberFormatProvider` is a separate SPI. | Instantiate `DecimalFormat` directly or implement the required provider. |
| Parsing accepts only a numeric prefix | Lenient parser or full input not checked. | Use `ParsePosition` and validation/strict policy. |
| Decimal and grouping separators are identical | Parser cannot distinguish components. | Choose distinct symbols and test round-trip. |
| `-u-nu-` locale extension is ignored | Provider checks base locale only. | Honor numbering system extensions. |
| Currency format differs from number format | Monetary separators and currency settings are separate. | Inspect and test monetary symbols as well. |
| Shared `DecimalFormat` yields erratic output | Mutable formatter shared across threads. | Use a separate formatter per request. |
| Snapshot tests change after JDK upgrade | CLDR version and locale data changed. | Maintain regression tests and pin JDK in deployment. |
| Provider module is not visible | Missing `provides`, unresolved module, or missing classpath/module path. | Check module descriptor and service discovery. |

## 12. Implementation Checklist

1. Is a JVM-wide provider actually needed, or do you only need custom symbols in one place?
2. Does the provider extend `java.text.spi.DecimalFormatSymbolsProvider` properly?
3. Does `getAvailableLocales()` list only genuinely supported locales?
4. Does `getInstance` check for null/unsupported locales and return a **new** symbols instance?
5. Does the provider avoid recursive lookup when building its baseline?
6. Are decimal/grouping separators valid, distinct, and free of parsing ambiguity?
7. Are monetary separators, currency metadata, zero digit, and signs configured as needed?
8. Are `-u-nu-`/Unicode locale extensions accounted for in inputs?
9. Is the UTF-8 `META-INF/services/java.text.spi.DecimalFormatSymbolsProvider` file created accurately?
10. Are the service descriptor and implementation class on the proper classpath or module path?
11. Is `java.locale.providers` set on the **JVM launcher**, with `SPI` in the intended position?
12. Are both a synthetic SPI-only locale and an existing CLDR locale tested?
13. Is `DecimalFormatSymbols.getInstance` tested directly rather than inferred via `NumberFormatProvider`?
14. Are non-localized patterns distinguished from localized symbols?
15. Do both formatting and parsing round-trip on sample data, including negative/percent/currency cases?
16. Have you avoided using localized display strings as financial or protocol data?
17. Are mutable formatters and symbols used safely in multi-threaded environments?
18. Have JDK/CLDR version differences been tested with regression tests in place?
19. Have you avoided relying on removed legacy locale sources?

## 13. Practice Exercises

**Exercise A — Change provider order.** Run `SPI,CLDR` and `CLDR,SPI` from the example and record the four output lines of each command. Explain why `en-US` changes source while `zz-ZZ` still uses SPI on the tested JDK.

**Exercise B — Without SPI.** Run the app without setting `-Djava.locale.providers`. Predict the effect of the default CLDR configuration; do not work around it by calling `new CustomSymbolsProvider()` directly, since that bypasses discovery testing.

**Exercise C — Change supported locales.** Remove `Locale.US` from `getAvailableLocales`. Re-run `SPI,CLDR` and observe whether `en-US` is still served by the custom provider. Verify `getInstance` rejects unsupported locales.

**Exercise D — Different symbols.** Change the grouping separator to a space and the decimal separator to `','`. Run `DecimalFormat("#,##0.00", symbols)` with a sample number without altering the pattern syntax.

**Exercise E — Parsing.** Use `ParsePosition` to verify the entirety of `"12|345:67"` is parsed. Append a non-numeric suffix and verify your policy rejects it when input is not fully consumed.

**Exercise F — Unicode extensions.** Inspect `ar-u-nu-arab` and `ar-u-nu-latn`. Write a policy distinguishing numbering systems, and examine the implications of default `isSupportedLocale`.

**Exercise G — JPMS.** Write a provider module using `provides ... with ...`, run it from the module path with `SPI`, and compare with classpath service registration.

## 14. Self-Check Questions

**Question 1.** How do `DecimalFormatSymbolsProvider` and `DecimalFormatSymbols` differ?

**Answer:** The provider is a per-locale SPI factory; `DecimalFormatSymbols` is a mutable data object used by formatters.

**Question 2.** With the provider in the JAR, why does `en-US` still use CLDR?

**Answer:** Provider order determines precedence. The default is CLDR; you must include `SPI` in `java.locale.providers` and order it ahead if you want the custom provider to win.

**Question 3.** Which class names belong to the `META-INF/services` file?

**Answer:** The filename is the fully qualified service type `java.text.spi.DecimalFormatSymbolsProvider`, while the file contents hold the implementation name `demo.spi.CustomSymbolsProvider`.

**Question 4.** Why does the demo provider draw its baseline from `Locale.ROOT`?

**Answer:** Because it does not declare support for ROOT; fetching symbols for a locale the provider itself supports (like `en-US`) when SPI has priority can re-enter the provider and cause recursion.

**Question 5.** Should a provider return a mutable `DecimalFormatSymbols` singleton?

**Answer:** No. The `getInstance` contract requires a new instance; reusing the same object lets callers overwrite each other's symbols.

**Question 6.** When the decimal symbol is `':'` and grouping is `'|'`, do you have to change the pattern to `"#|##0:00"`?

**Answer:** No. `DecimalFormat` uses the non-localized syntax `"#,##0.00"` and then applies the symbols to the output.

**Question 7.** Is `NumberFormat.getNumberInstance(locale)` guaranteed to use `DecimalFormatSymbolsProvider`?

**Answer:** Do not assume so. `NumberFormatProvider` and formatter construction are a separate SPI/factory path; test the exact code path your application uses.

**Question 8.** What if a locale has Unicode extension `u-nu`?

**Answer:** The extension can request a different numbering system. The provider should handle it or define an explicit rejection/unsupported policy rather than silently ignoring it and returning wrong symbols.

## 15. Current Official Documentation

- [DecimalFormatSymbolsProvider — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/spi/DecimalFormatSymbolsProvider.html): SPI class, `getInstance`, locale coverage.
- [LocaleServiceProvider — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): packaging, supported locales, Unicode extensions, provider order, and `java.locale.providers` property.
- [DecimalFormatSymbols — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DecimalFormatSymbols.html): number/currency symbols.
- [DecimalFormat — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DecimalFormat.html): patterns, localized symbols, formatting/parsing.
- [NumberFormatProvider — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/spi/NumberFormatProvider.html): SPI supplying number formatters.
- [Locale — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): BCP 47/Unicode extensions.
- [JDK 26 Supported Locales](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html): CLDR, SPI, HOST, and status of legacy locale providers.
- [ServiceLoader — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): registering/providing service implementations.

**Key Takeaway:** `DecimalFormatSymbolsProvider` supplies number formatting **symbol sets**, not the formatter itself. You must declare supported locales, return new instances, register the service, and **enable `SPI` in the provider order at JVM startup**. Display symbol sets and pattern syntax are two separate layers, just as UI number formatting differs from numeric data used for calculations. These rules remain current Java knowledge and do not depend on legacy locale-data providers.