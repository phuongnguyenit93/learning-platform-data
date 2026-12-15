# LocaleServiceProvider and Adding Localization Data in Java 17+

## 1. What Is Locale SPI?

Java provides many **locale-sensitive** APIs, such as formatting numbers, currencies, dates and times, language names, region names, time zones, and string collation order. By default, modern JDKs draw most localization data from **Unicode CLDR**. For example:

```java
Locale locale = Locale.forLanguageTag("vi-VN");
NumberFormat numberFormat = NumberFormat.getNumberInstance(locale);
String display = numberFormat.format(12345.67);
```

This is a **snippet** inside a method that imports `java.util.Locale` and `java.text.NumberFormat`; the output string is not fixed because CLDR data can change across JDK versions.

If a product needs to **add a locale that lacks suitable data** or apply custom formatting rules, Java provides the **Locale Service Provider Interface (Locale SPI)**. Providers can participate in the selection path of standard factories, such as `NumberFormat.getNumberInstance(locale)`. Application code does not need to instantiate a concrete provider class directly.

**`java.util.spi.LocaleServiceProvider`** is the abstract base class. An application must implement a **concrete service type**, such as `java.text.spi.NumberFormatProvider` or `java.util.spi.LocaleNameProvider`; do not register the abstract superclass as a generic service.

This guide covers:
- Distinguishing `Locale`, CLDR data, `LocaleServiceProvider`, `ServiceLoader`, and `ResourceBundle`.
- Understanding `getAvailableLocales`, `isSupportedLocale`, and locale extensions.
- Registering a provider using `META-INF/services` or `provides` in JPMS.
- Prioritizing a provider via `-Djava.locale.providers=SPI,CLDR`.
- Running a Java 17+ example with a custom provider and verified stdout.
- Avoiding reliance on `COMPAT/JRE`, as that data was removed starting in JDK 23.

## 2. Localization Data Selection Architecture

```text
Application
   |
   +-- NumberFormat.getNumberInstance(Locale)
                       |
              JDK locale provider lookup
                       |
             java.locale.providers order
                /                 \
             SPI                  CLDR
              |                    |
     NumberFormatProvider      JDK data
              |                    |
              +---------+----------+
                        |
                 NumberFormat object
                        |
                    format(...)
```

| Component | What it does | What it does not do |
| --- | --- | --- |
| `Locale` | Identifies language/script/region/variant/extensions. | Does not contain translations or formatters. |
| CLDR | Standard localization data built into the JDK. | Does not handle every product-specific rule. |
| `LocaleServiceProvider` | Base contract for locale-sensitive providers. | Does not provide all service types by itself. |
| `NumberFormatProvider` | Creates number/integer/currency/percent formatters. | Does not translate all application messages. |
| `ServiceLoader` | Discovers registered concrete providers. | Does not guarantee that a JDK factory will prioritize SPI. |
| `java.locale.providers` | Sets the search order of `SPI`, `CLDR`, and applicable sources. | Does not create a provider when no implementation exists. |
| `ResourceBundle` | Looks up key/value pairs by locale. | Does not customize `NumberFormat` on its own. |

**Discovering an implementation ≠ selecting that implementation.** In a project, `ServiceLoader` may find the provider while the factory still uses CLDR due to the `java.locale.providers` configuration or because the locale is not provided.

## 3. Supported Concrete Locale SPIs

Common subclasses of `LocaleServiceProvider`:

| Service type | Package | Role |
| --- | --- | --- |
| `NumberFormatProvider` | `java.text.spi` | Standard numbers, integers, currencies, percentages, compact numbers. |
| `DecimalFormatSymbolsProvider` | `java.text.spi` | Digit symbols, grouping separators, decimal separators, currency symbols. |
| `DateFormatProvider` | `java.text.spi` | Date/time formats by locale. |
| `DateFormatSymbolsProvider` | `java.text.spi` | Month/day/era names and date symbols. |
| `BreakIteratorProvider` | `java.text.spi` | Word, sentence, and character boundary segmentation. |
| `CollatorProvider` | `java.text.spi` | Locale-sensitive string comparison/sorting. |
| `CalendarDataProvider` | `java.util.spi` | First day of week, minimal days in first week. |
| `CalendarNameProvider` | `java.util.spi` | Calendar field names. |
| `CurrencyNameProvider` | `java.util.spi` | Currency names and symbols by language. |
| `LocaleNameProvider` | `java.util.spi` | Language, country, script/variant names. |
| `TimeZoneNameProvider` | `java.util.spi` | Localized time-zone names. |

Each service has its own contract. If you want `NumberFormat.getNumberInstance` to use your implementation, you must create a **`NumberFormatProvider`** subclass and register **`java.text.spi.NumberFormatProvider`**. A service file for `LocaleNameProvider` does not provide a number formatter and vice versa.

**Do not confuse with `java.util.spi.ResourceBundleProvider`:** that is an SPI for `ResourceBundle` in JPMS, not a concrete subclass of `LocaleServiceProvider`.

## 4. The getAvailableLocales and isSupportedLocale Contracts

`LocaleServiceProvider` has two important APIs:

```java
public abstract Locale[] getAvailableLocales();
public boolean isSupportedLocale(Locale locale);
```

These are **illustrative signatures**, not a standalone class. The `isSupportedLocale` method has a default implementation.

### 4.1. getAvailableLocales

A provider advertises **only the locales it actually serves**. For example:

```java
private static final Locale CUSTOM =
        Locale.forLanguageTag("qaa-QZ");

@Override
public Locale[] getAvailableLocales() {
    return new Locale[] { CUSTOM };
}
```

This is a snippet inside a `NumberFormatProvider` subclass. Returning a new array prevents callers from mutating internal state. According to the API contract, the list should not contain multiple locales that differ only by Unicode extensions.

`qaa-QZ` is a **synthetic locale used for testing**, not a real country's standard financial/cultural rule set. Choosing this tag helps distinguish custom output from built-in CLDR data.

### 4.2. isSupportedLocale

By default, `isSupportedLocale` compares the requested locale against `getAvailableLocales()` while **ignoring extensions**. For an extension requesting a different numbering system, the provider may need to inspect it explicitly:

```java
@Override
public boolean isSupportedLocale(Locale locale) {
    if (!CUSTOM.stripExtensions()
            .equals(locale.stripExtensions())) {
        return false;
    }
    String numbering = locale.getUnicodeLocaleType("nu");
    return numbering == null || numbering.equals("latn");
}
```

This is an **optional** snippet and is not in the runnable version below. It illustrates a policy that accepts only the default/Latin numbering system. If a provider claims to support an extension, the returned formatter must accurately reflect that extension; otherwise, it should reject it via `isSupportedLocale`.

### 4.3. Fallback

The JDK has a mechanism to try candidate locales if the requested locale is not served, similar to some lookup rules of `ResourceBundle`. For providers that return localized names such as `LocaleNameProvider`, a specific name request may return `null` so lookup can continue trying. For providers that create objects such as `NumberFormatProvider`, you must follow the contract by returning a formatter and throwing appropriate exceptions; do not return `null` arbitrarily.

## 5. Registering an SPI on the Classpath

When running on the classpath/unnamed module, provide a **UTF-8** text file:

```text
META-INF/services/java.text.spi.NumberFormatProvider
```

Contents:

```text
demo.spi.CustomNumberFormatProvider
```

**The filename is the service type name**, and the content is the fully qualified implementation class name. The provider class must be loadable, its dependencies must be present, its constructor must be valid, and the resource file must be packaged at the **runtime classpath root**.

The standard location in Gradle/Maven is `src/main/resources/META-INF/services/java.text.spi.NumberFormatProvider`. When building a fat/shadow JAR containing multiple service files, you must **merge** them instead of overwriting so that providers are not lost.

**Placing the provider JAR on the classpath alone is not enough** for factories to prioritize it. In modern Java, you must declare `SPI` in the provider ordering at JVM startup.

## 6. java.locale.providers and JDK 23+ Changes

Launching the JVM:

```bash
java -Djava.locale.providers=SPI,CLDR -cp out demo.app.Main
```

- `SPI`: checks application-installed locale providers first.
- `CLDR`: uses standard JDK locale data if no provider handles the request.
- `HOST`: provider reflecting certain OS settings, available only when supported by the JDK/OS.
- `COMPAT` and `JRE`: legacy data sets that were **removed starting in JDK 23**. On JDK 25, you should not rely on these two values.

**The property must be passed at startup.** The runtime reads and caches the provider order configuration during initialization. Calling `System.setProperty("java.locale.providers", "...")` after the locale subsystem has already run may not change the order.

CLDR can change between JDK releases, so if formatting/parsing is part of a data contract, regression-test on the actual JDKs running in production. Locale SPI does not automatically pin the Unicode/CLDR data version.

## 7. Complete Java 17+ Example: Custom NumberFormatProvider

The demo uses locale `qaa-QZ` with artificial symbols:
- `_` for the thousands grouping separator.
- `:` for the decimal separator.
- Monetary grouping/decimal separators are also `_` and `:`, respectively.
- Test currency symbol `USD`.
- Formatting styles for number, integer, currency, and percent.

This is a **recognizable test format**, not a recommendation for displaying real currency in any country.

### 7.1. Directory Structure

```text
locale-spi-demo/
  src/
    demo/
      spi/
        CustomNumberFormatProvider.java
      app/
        Main.java
  resources/
    META-INF/
      services/
        java.text.spi.NumberFormatProvider
```

No `module-info.java` is needed for this classpath example.

### 7.2. File src/demo/spi/CustomNumberFormatProvider.java

```java
package demo.spi;

import java.math.RoundingMode;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.NumberFormat;
import java.text.spi.NumberFormatProvider;
import java.util.Locale;

public final class CustomNumberFormatProvider
        extends NumberFormatProvider {

    private static final Locale CUSTOM =
            Locale.forLanguageTag("qaa-QZ");

    public CustomNumberFormatProvider() {
    }

    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[] { CUSTOM };
    }

    private static DecimalFormat format(
            Locale locale, String pattern) {

        if (!CUSTOM.stripExtensions()
                .equals(locale.stripExtensions())) {
            throw new IllegalArgumentException(
                    "Unsupported locale: " + locale);
        }

        DecimalFormatSymbols symbols =
                DecimalFormatSymbols.getInstance(Locale.ROOT);
        symbols.setInternationalCurrencySymbol("USD");
        symbols.setCurrencySymbol("USD");
        symbols.setGroupingSeparator('_');
        symbols.setDecimalSeparator(':');
        symbols.setMonetaryGroupingSeparator('_');
        symbols.setMonetaryDecimalSeparator(':');

        DecimalFormat value = new DecimalFormat(pattern, symbols);
        value.setRoundingMode(RoundingMode.HALF_EVEN);
        return value;
    }

    @Override
    public NumberFormat getNumberInstance(Locale locale) {
        return format(locale, "#,##0.00");
    }

    @Override
    public NumberFormat getIntegerInstance(Locale locale) {
        DecimalFormat value = format(locale, "#,##0");
        value.setParseIntegerOnly(true);
        return value;
    }

    @Override
    public NumberFormat getCurrencyInstance(Locale locale) {
        return format(locale, "\u00A4 #,##0.00");
    }

    @Override
    public NumberFormat getPercentInstance(Locale locale) {
        return format(locale, "#,##0%");
    }
}
```

Explanation:
- `NumberFormatProvider` extends `LocaleServiceProvider` and has the four abstract methods shown above.
- `getAvailableLocales` advertises the single locale served by this implementation.
- `DecimalFormatSymbols` configures normal separators **and** monetary separators; the monetary APIs are available in Java 17+.
- `\u00A4` in a Java pattern is the currency placeholder character, which renders `USD` here.
- A new formatter is created each time to avoid sharing a mutable `DecimalFormat` across threads.
- `getIntegerInstance` sets `setParseIntegerOnly(true)` and `HALF_EVEN` rounding.
- Do not call `NumberFormat.getNumberInstance(CUSTOM)` inside the provider itself, to avoid recursion through the SPI factory.

### 7.3. File resources/META-INF/services/java.text.spi.NumberFormatProvider

```text
demo.spi.CustomNumberFormatProvider
```

This is a UTF-8 file with a **single line** containing the concrete provider name, not Java source code.

### 7.4. File src/demo/app/Main.java

```java
package demo.app;

import java.text.NumberFormat;
import java.text.spi.NumberFormatProvider;
import java.util.Arrays;
import java.util.Locale;
import java.util.ServiceLoader;

public final class Main {

    public static void main(String[] args) {
        Locale custom = Locale.forLanguageTag("qaa-QZ");

        boolean found = ServiceLoader.load(
                NumberFormatProvider.class).stream()
                .anyMatch(provider ->
                        provider.type().getName().equals(
                                "demo.spi.CustomNumberFormatProvider"));

        System.out.println("spiDiscovered=" + found);
        System.out.println("locale=" + custom.toLanguageTag());

        boolean available = Arrays.asList(
                NumberFormat.getAvailableLocales())
                .contains(custom);
        System.out.println("supported=" + available);

        System.out.println("number="
                + NumberFormat.getNumberInstance(custom)
                        .format(12345.67));
        System.out.println("integer="
                + NumberFormat.getIntegerInstance(custom)
                        .format(12345.67));
        System.out.println("currency="
                + NumberFormat.getCurrencyInstance(custom)
                        .format(12345.67));
        System.out.println("percent="
                + NumberFormat.getPercentInstance(custom)
                        .format(0.25));
    }
}
```

`Main` does not import the concrete `CustomNumberFormatProvider`; it calls the JDK factory. `ServiceLoader` is only used to verify registration, not as a replacement for the factory.

### 7.5. Compiling and Running on Linux/macOS

From the `locale-spi-demo` directory:

```bash
mkdir -p out/META-INF/services
javac -encoding UTF-8 -d out src/demo/spi/CustomNumberFormatProvider.java src/demo/app/Main.java
cp resources/META-INF/services/java.text.spi.NumberFormatProvider out/META-INF/services/
java -Djava.locale.providers=SPI,CLDR -cp out demo.app.Main
```

`javac -d out` only produces class files; it does not automatically copy the service resource. Therefore, the `cp` step ensures the service descriptor sits at the classpath root.

### 7.6. PowerShell Commands

```powershell
New-Item -ItemType Directory -Force out/META-INF/services | Out-Null
javac -encoding UTF-8 -d out src/demo/spi/CustomNumberFormatProvider.java src/demo/app/Main.java
Copy-Item resources/META-INF/services/java.text.spi.NumberFormatProvider out/META-INF/services/
java '-Djava.locale.providers=SPI,CLDR' -cp out demo.app.Main
```

This is PowerShell syntax. For `cmd.exe`, use Command Prompt's argument quoting rules.

### 7.7. Exact Stdout Verified with JDK

```text
spiDiscovered=true
locale=qaa-QZ
supported=true
number=12_345:67
integer=12_346
currency=USD 12_345:67
percent=25%
```

The output was verified by compiling the Java code, placing `META-INF/services` in the proper location, and launching with `SPI,CLDR`. The lines show:
1. `spiDiscovered=true`: `ServiceLoader` sees the implementation.
2. `locale=qaa-QZ`: the JVM recognizes the test tag.
3. `supported=true`: the JDK advertises this locale in `NumberFormat.getAvailableLocales()` when SPI is integrated.
4. `number=12_345:67`: custom grouping/decimal separators are used.
5. `integer=12_346`: integer formatting with `HALF_EVEN` rounding.
6. `currency=USD 12_345:67`: monetary separators and symbol specific to the example.
7. `percent=25%`: formats the ratio `0.25` as a percentage.

To observe failure behavior, run again **without the `SPI,CLDR` startup property**. `ServiceLoader` may still find the provider, but the factory may use CLDR, shown by output no longer having the custom symbols.

## 8. Why Is a Provider Discovered but Not Selected?

| Check | Proves | Does not prove |
| --- | --- | --- |
| `ServiceLoader.load(NumberFormatProvider.class)` finds class | Descriptor and class are loadable. | JDK factory prioritizes that class. |
| `getAvailableLocales` contains `qaa-QZ` | Provider advertises the locale. | Every locale-sensitive service is supported. |
| `-Djava.locale.providers=SPI,CLDR` | SPI is requested to be checked before CLDR. | Provider class/JAR is actually packaged. |
| `NumberFormat.getNumberInstance` returns `12_345:67` | Custom formatting is selected. | Currency/compact/date/timezone are correct if untested. |

You must verify **both registration and factory output**. If a locale already exists in CLDR (`en-US`, `vi-VN`), overriding it requires choosing an explicit provider order and regression-testing. Do not install a global SPI if only a single screen needs a special pattern; in narrow cases, a local `DecimalFormat` can be simpler.

## 9. NumberFormatProvider and Compact Number Format

The four abstract methods of `NumberFormatProvider` are `getNumberInstance`, `getIntegerInstance`, `getCurrencyInstance`, and `getPercentInstance`.

JDK 12+ also provides:

```java
NumberFormat compact = NumberFormat.getCompactNumberInstance(
        Locale.US, NumberFormat.Style.SHORT);
```

The corresponding provider has `getCompactNumberInstance(Locale, NumberFormat.Style)`, but **the default implementation can throw `UnsupportedOperationException`**. The demo does not call compact formatting. If a real product needs compact numbers, you must override this method and return a true compact formatter (`SHORT`/`LONG`), testing large/small numbers, negative numbers, rounding, and locale data. Returning a regular `DecimalFormat` and calling it compact is not sufficient.

## 10. JPMS: Provider in a Named Module

For the module path, use `provides` in `module-info.java`:

```java
module demo.locale.provider {
    provides java.text.spi.NumberFormatProvider
            with demo.spi.CustomNumberFormatProvider;
}
```

This is a **module descriptor snippet**, not a complete runnable project. `java.base` is read implicitly. The provider module must be resolved/visible, sometimes requiring `--add-modules demo.locale.provider` depending on how the application is launched.

If an application module **directly calls `ServiceLoader.load(NumberFormatProvider.class)`** like the demo, the application module also declares:

```java
module demo.locale.app {
    uses java.text.spi.NumberFormatProvider;
}
```

To run this for real, you still need a complete modular source layout, module path, provider class, and runtime configuration. JDK documentation emphasizes that locale-sensitive providers must be visible to the **system class loader**. Do not assume that loading a JAR in an arbitrary isolated plugin classloader will automatically change JVM factories.

In a named module, `provides` is the standard way to declare a service; `META-INF/services` files are primarily for the classpath. Do not mix classpath and module path arbitrarily.

## 11. Gradle/Maven: Installing a Provider at Runtime

In Gradle Groovy DSL, if the app does not import the concrete class:

```groovy
dependencies {
    runtimeOnly project(':locale-spi')
}

application {
    mainClass = 'demo.app.Main'
    applicationDefaultJvmArgs =
            ['-Djava.locale.providers=SPI,CLDR']
}
```

This is a **snippet**, assuming `settings.gradle` already declares the modules, plugins, and toolchain appropriately. The provider project must place its service descriptor at `src/main/resources/META-INF/services/java.text.spi.NumberFormatProvider` so it is packaged into the JAR.

With Maven as well, ensure the JAR is on the **runtime classpath**, the service file is present, and the property is passed in the launcher/container. When building a fat/shadow JAR, **merge service files** when packaging multiple providers; overwriting files can drop implementations.

**Do not confuse `annotationProcessor` in Gradle with Locale SPI:** annotation processing runs at compile time, whereas locale providers are used by the JDK **at runtime**.

## 12. LocaleServiceProvider vs. ResourceBundle

| Tool | Purpose |
| --- | --- |
| `LocaleServiceProvider` and subclasses | Adds services such as `NumberFormat`, locale/time-zone names, `Collator`, `DateFormat`. |
| `ResourceBundle` | Translates product messages/labels by key and locale. |
| `ResourceBundle.Control` | Customizes ResourceBundle sources/candidate locales/cache on unnamed modules. |
| `java.util.spi.ResourceBundleProvider` | SPI for providing bundles in JPMS architecture. |
| CLDR in the JDK | Standard locale data for most APIs. |

`NumberFormatProvider` **does not automatically produce** `bundle.getString("welcome")`, and a `Messages_vi.properties` file **does not automatically change** the currency formatter of `NumberFormat`. Use the right API for the type of data you need to extend.

## 13. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `spiDiscovered=false` | Missing service file or wrong path/FQCN; JAR missing resource. | Check `META-INF/services` in classpath/JAR. |
| `ServiceConfigurationError` | Provider cannot be loaded or constructor/dependency error. | Check root cause, classpath, constructor. |
| `spiDiscovered=true` but factory does not use SPI | Provider order missing `SPI` or different locale. | Pass `-Djava.locale.providers=SPI,CLDR` at JVM launch. |
| `getAvailableLocales` missing tag | Implementation advertises wrong locales or runtime ignores provider. | Check returned array, descriptor, and provider order. |
| Currency separator differs from number separator | Currency API has separate monetary separators. | Configure `setMonetaryGroupingSeparator` and `setMonetaryDecimalSeparator`. |
| `isSupportedLocale` returns false | Base locale/script/region/extensions differ. | Check `Locale.toLanguageTag` and extension policy. |
| Compact format fails | Provider does not support compact method. | Override properly if product needs compact formatting. |
| `System.setProperty` has no effect | Provider order is already cached. | Set system property at JVM startup. |
| `COMPAT` has no effect on JDK 25 | Legacy data was removed in JDK 23. | Use CLDR/SPI. |
| App works on classpath but fails on module path | Missing `provides`, `uses`, or unresolved module. | Configure module graph and service visibility. |
| Fat JAR loses provider | Incorrect resource merging; service file overwritten. | Merge `META-INF/services` with verification. |
| Wrong format under multiple threads | Shared mutable formatter. | Create a new formatter each time or synchronize properly. |

## 14. Security, Performance, and Quality

- **A provider is executable Java code:** install only from trusted sources, review dependencies and execution permissions.
- **Do not alter global locale data unnecessarily:** a provider can affect multiple modules/formatters in the application.
- **`DecimalFormat` has mutable state** and is not inherently thread-safe. The demo returns a new formatter per factory call.
- **Currency requires accurate data and precise numeric types:** `BigDecimal` and `Currency` are better suited than formatted strings for monetary calculations.
- **Respect extensions:** do not claim locale support when the requested numbering system or script cannot be fulfilled.
- **Do not put sensitive information in logs** when debugging formatters/providers.
- **Locale text still needs output-context escaping** when used in HTML, XML, or SQL; SPI does not replace injection protection.
- **Test on target JDK/CLDR versions:** the same API does not guarantee identical display data across all releases.
- **Verify the built artifact:** successful compilation without the service resource can render an SPI ineffective.
- **Consider behavior preservation:** when changing provider order over persisted data, regression-test parsing/formatting and business rules.

## 15. Exercises and Review Questions

**Exercise 1.** Run the demo with `SPI,CLDR` and then without the option. Check `spiDiscovered` and the number formatting; explain the difference between discovery and factory selection.

**Exercise 2.** Override `isSupportedLocale` to support a specific Unicode numbering extension; write a test for an unsupported case.

**Exercise 3.** Package the provider JAR with Gradle, ensuring the `META-INF/services` file is inside the JAR; run it via a `runtimeOnly` dependency.

**Exercise 4.** Write a `LocaleNameProvider` for a synthetic locale, comparing how localized names are returned versus formatter objects.

**Exercise 5.** Migrate the provider to a JPMS named module with `provides`, add `uses` if the app calls `ServiceLoader` directly, and test on the module path.

**Question 1:** How do `LocaleServiceProvider` and `NumberFormatProvider` differ?

**Answer:** The former is the abstract superclass; the latter is the concrete service type for number formats and defines the required methods.

**Question 2:** Should you register `java.util.spi.LocaleServiceProvider` as the service filename when you need `NumberFormat`?

**Answer:** No. You must use `java.text.spi.NumberFormatProvider` as the service name with an appropriate implementation.

**Question 3:** Can `getAvailableLocales` list every locale even if it only supports one?

**Answer:** It should not. Only return locales for which the provider has accurate data and behavior.

**Question 4:** Why does `ServiceLoader` finding a provider not prove that a JDK factory uses it?

**Answer:** The JDK also selects providers based on `java.locale.providers` configuration and locale/service support.

**Question 5:** Why not use `COMPAT/JRE` on JDK 25?

**Answer:** Legacy locale data was removed starting in JDK 23, so current CLDR and/or SPI must be used.

**Question 6:** Does Locale SPI translate `ResourceBundle` messages?

**Answer:** No. They are two different mechanisms.

**Question 7:** Does `NumberFormatProvider` support compact number formatting by default?

**Answer:** Not by default. The compact method has its own contract; the default implementation can throw `UnsupportedOperationException`.

## 16. Implementation Checklist

1. Choose the **right service type**; do not register the abstract superclass.
2. `getAvailableLocales` lists only locales actually supported.
3. `isSupportedLocale` handles extensions if needed.
4. Register `META-INF/services` for the classpath or `provides` for a named module.
5. Set `-Djava.locale.providers=SPI,CLDR` at JVM launch when prioritizing SPI before CLDR.
6. Do not rely on deprecated/removed `COMPAT/JRE`.
7. Verify both `ServiceLoader` discovery and public factory output.
8. Package the service file in the runtime artifact and merge properly in fat JARs.
9. Do not share mutable `DecimalFormat` instances without synchronization.
10. Regression-test on the deployed JDK/CLDR version.
11. Do not confuse Locale SPI with `ResourceBundle`/`ResourceBundleProvider`.
12. If only local formatting is needed, consider using `DecimalFormat` directly instead of a global SPI.

## 17. Official Documentation Sources

- [Java SE 17 — LocaleServiceProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): base class, locale support, classpath SPI registration.
- [Java SE 25 — LocaleServiceProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): provider order, CLDR/SPI/HOST, modules.
- [Java SE 17 — NumberFormatProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/spi/NumberFormatProvider.html): methods and compact formatting.
- [Java SE 17 — NumberFormat](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/NumberFormat.html): factory/parse/format and thread safety.
- [Java SE 17 — DecimalFormatSymbols](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/DecimalFormatSymbols.html): normal/monetary separators.
- [Java SE 17 — ServiceLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ServiceLoader.html): classpath/module service discovery.
- [JDK 23 Release Notes — Legacy Locale Data Removal](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): `COMPAT/JRE` removed.
