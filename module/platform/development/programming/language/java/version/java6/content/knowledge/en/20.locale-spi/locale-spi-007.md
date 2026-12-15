# Locale SPI: Data Source Scope Under Current JDK Configuration

## Lesson Objectives

A Java program can display the same monetary amount, date, or country name **differently** even when the API-calling code remains unchanged, if the JDK, Unicode CLDR data, operating system, service providers, or runtime configuration changes.

In modern Java, locale data sources are not a static list independent of the environment. **JDK 26** provides source selection via the `java.locale.providers` property with values **`CLDR`**, **`SPI`**, and **`HOST`**. In addition, locale coverage is affected by data modules in the runtime image, especially `jdk.localedata`.

After this lesson, you will be able to:

- Explain accurately how a **locale data source** differs from a **`Locale` object**, **default locale**, **locale-sensitive service**, **application `ResourceBundle`**, and **time-zone rules**.
- Understand the roles of `CLDR`, `SPI`, and `HOST` in current JDKs without relying on removed legacy data sources.
- Configure **priority order** via `-Djava.locale.providers=...` at JVM startup and understand that "present in the source list" does not guarantee a source is always selected.
- Understand the specific scope of `LocaleServiceProvider`, `getAvailableLocales()`, `isSupportedLocale(...)`, candidate locales, and fallback.
- Distinguish an **SPI providing a specific service** such as `NumberFormat` from supplying all data for an entire `Locale`.
- Test a real `NumberFormatProvider` in Java 17+ and observe differences across default, `CLDR,SPI`, and `SPI,CLDR` using **three separate JVM processes**.
- Recognize how to deploy a provider on the **classpath** via `META-INF/services` and on the **module path** via `provides`, without confusing the two mechanisms.
- Explain why omitting `jdk.localedata` in a runtime image built with `jlink` can leave an application without locale data even when the full JDK supports it.
- Test and plan migrations when the JDK upgrades CLDR versions, changing date/time patterns, number separators, or currency data.

**Applied Special Note:** this lesson focuses strictly on knowledge **still applicable to modern JDKs**. `CLDR`, `SPI`, and `HOST` are valid sources per Oracle JDK 26 documentation; historical provider names removed from the JDK are mentioned **solely to avoid misconfiguration**, not as instructions for reuse.

## 1. Understanding What a "Locale Data Source" Actually Is

Java has many locale-sensitive APIs:

```java
NumberFormat number = NumberFormat.getNumberInstance(Locale.FRANCE);
DateFormat date = DateFormat.getDateInstance(DateFormat.MEDIUM, Locale.FRANCE);
DecimalFormatSymbols symbols = DecimalFormatSymbols.getInstance(Locale.FRANCE);
String name = Locale.JAPAN.getDisplayCountry(Locale.FRENCH);
```

This is an **illustrative snippet inside a method**, requiring imports `java.text.*` and `java.util.Locale`; the complete runnable program appears in later sections.

These APIs need data to determine numeric separators, symbols, patterns, country names, or related display rules. That data can come from:

- **`CLDR`:** internationalization data from the Unicode Common Locale Data Repository bundled into the JDK.
- **`SPI`:** additional `LocaleServiceProvider` implementations supplied by an application or library and discovered via the service provider mechanism.
- **`HOST`:** certain localization settings supplied by the operating system, if supported by the JDK/platform.

`Locale.forLanguageTag("fr-FR")` merely constructs a **value describing a language/region**. It does not load CLDR files, inspect providers, or **prove** that every runtime formatter has dedicated data for `fr-FR`.

Separate four questions:

| Question | Mechanism |
| --- | --- |
| Which locale does the user request? | `Locale`, BCP 47 language tags, default locale or explicit locale |
| Which service's data does the runtime look up? | Factories such as `NumberFormat`, `DateFormat`, `Locale` display names, etc. |
| In what order are sources consulted? | `java.locale.providers`: `CLDR`, `SPI`, `HOST` |
| Which data does the runtime image actually contain? | JDK components/modules such as `java.base`, `jdk.localedata`, and packaged providers |

**A common mistake:** a program creates `new Locale...` or `Locale.forLanguageTag(...)` and assumes the JDK definitely has full formatting data for that locale. When data is missing, the runtime may fall back to another candidate locale, parent, or root per contract rather than throwing an error.

## 2. Three Data Sources in Current JDKs

Per the `java.util.spi.LocaleServiceProvider` Javadoc and the **JDK 26 Supported Locales** page, the current JDK reference implementation supports three sources:

| Name | Where data comes from | Important scope and limits |
| --- | --- | --- |
| **`CLDR`** | Unicode Common Locale Data Repository, bundled in the JDK | **Default** source. Data version depends on JDK; JDK 26 uses CLDR 48. Does not imply every locale/service has CLDR data. |
| **`SPI`** | Application/library provider classes in `java.text.spi` and `java.util.spi` | Supplies only **the services and locales implemented by the provider**; requires service registration and `SPI` in the provider order. |
| **`HOST`** | Operating system locale settings integrated by the JDK | Depends on **platform and JDK implementation**, primarily user default settings for date/time/number/currency. Not a mechanism for loading arbitrary OS locales. |

Do not think of `"CLDR"` as a Java class loaded by `ServiceLoader` from application code. CLDR is built-in data shipped with the JDK distribution. By contrast, SPI requires **explicit implementation and registration**.

### 2.1. CLDR Is the Default

In JDK 26, when `java.locale.providers` is unset, default behavior is **equivalent to**:

```text
java.locale.providers=CLDR
```

Java switched to CLDR by default in JDK 9; **JDK 26 uses CLDR 48**. Different versions can alter patterns, symbols, and locale coverage. For instance, numbers may change thousands separators; months/weekdays may change phrasing and parsing behavior.

**Never claim a localized output is permanently immutable across JDK releases.** For locale-sensitive formatting APIs, data is part of the runtime and has its own update lifecycle.

Per JDK 26 documentation, CLDR data for `BreakIterator` and `Collator` **is not applied by the JDK in the same way as other CLDR data**. Therefore, do not interpret `"CLDR default"` as "every locale service, including segmentation/collation, uses full CLDR data." Consult each API's Javadoc and JDK distribution documentation when results from those two services are critical.

### 2.2. SPI Is a Scoped Extension, Not a General Locale Database

`SPI` is a collection of implementations for specific service classes, such as `NumberFormatProvider` or `LocaleNameProvider`. A custom `NumberFormatProvider` **does not automatically** alter date patterns, time-zone names, or country names.

When `SPI` precedes `CLDR`, a custom provider can be selected for a locale/service it claims to support. When `CLDR` precedes `SPI`, CLDR data wins for services/locales CLDR supports; SPI can still be used when CLDR does not provide corresponding data.

Thus you must specify **all three conditions**: (1) service type, (2) requested locale, and (3) provider order.

### 2.3. HOST Is Platform-Dependent, Not a Universal Multi-Locale Source

Per Oracle JDK 26, `HOST` reflects operating system settings customizations for default locales (`Locale.Category.FORMAT` and/or `DISPLAY`). Oracle JDK 26 provides HOST on **Windows and macOS**; on other JDKs/runtime images, support may vary.

Example configuration:

```bash
java -Djava.locale.providers=HOST,CLDR -cp out demo.app.ProviderProbe false false
```

The command above is solely a **configuration example illustrating HOST followed by CLDR**; it is **not a test case with fixed stdout** in this lesson, because HOST depends on the OS and can behave differently from custom SPI tests. Controlled repeatable testing is performed with CLDR/SPI in the hands-on section.

Do not rely on `HOST` to request arbitrary OS-customized locales or as a replacement for packaging `jdk.localedata`.

## 3. Configuring `java.locale.providers` Correctly

`java.locale.providers` is a **system property** specifying the priority order for locale service lookup. Its value is a **comma-separated** list of provider names.

Examples:

```text
CLDR
SPI,CLDR
CLDR,SPI
HOST,CLDR
HOST,SPI,CLDR
```

Typical meanings:

- `CLDR`: uses built-in CLDR; equivalent to the JDK 26 default.
- `SPI,CLDR`: prioritizes application providers when a service exists for that locale; otherwise uses CLDR.
- `CLDR,SPI`: prioritizes CLDR, while allowing providers to fill in locales/services CLDR does not cover.
- `HOST,CLDR`: prioritizes services/locales with HOST support where applicable, then falls back to CLDR.
- `HOST,SPI,CLDR`: combines all three sources in an intentional order.

**Do not specify `SPI` alone thoughtlessly** if your product still needs CLDR fallback data. Omitting CLDR can strip away default data for services not covered by your custom provider.

### 3.1. Set the Argument When Launching the JVM

Bash:

```bash
java -Djava.locale.providers=SPI,CLDR -cp out demo.app.ProviderProbe true true
```

PowerShell:

```powershell
java '-Djava.locale.providers=SPI,CLDR' -cp out demo.app.ProviderProbe true true
```

**Place `-D...` before the class name, `-jar`, or `--module`** so the launcher treats it as a system property. In PowerShell, **quote the whole argument** containing commas; otherwise PowerShell may split/parse the argument unexpectedly.

`java.locale.providers` is read and **cached when the runtime's locale provider infrastructure initializes**. Therefore, do not write:

```java
System.setProperty("java.locale.providers", "SPI,CLDR");
// After locale services have initialized, changing provider order is not guaranteed.
```

Setting the property programmatically after the app is running may **have no effect**. The right way to test is to **launch separate JVM processes**, each with a consistent `-Djava.locale.providers=...`.

### 3.2. The Property Is Not a Switch to Change `Locale.getDefault()`

The data source determines **which dataset serves the call**, which differs from choosing **which locale** is used.

```java
Locale.forLanguageTag("vi-VN");            // Construct a Locale
Locale.getDefault(Locale.Category.FORMAT); // Default locale for formatters
Locale.getDefault(Locale.Category.DISPLAY);// Default locale for display names
```

These lines are illustrative calls/expressions inside a Java method.

- `Locale.getDefault(Locale.Category.FORMAT)` governs default formatting when an API receives no explicit `Locale`.
- `Locale.getDefault(Locale.Category.DISPLAY)` governs displaying locale/country/language names when an API receives no explicit display locale.
- `java.locale.providers` is neither equivalent to `Locale.setDefault(Locale.FRANCE)` nor equivalent to `-Duser.language`/`-Duser.country`.
- Passing `Locale.FRANCE` explicitly to `NumberFormat.getNumberInstance` requests that locale directly rather than substituting the default locale just because the provider order property has a different value.

For reports, public APIs, and interchange formatting/parsing, **pass an explicit `Locale`** instead of letting user/server defaults alter results across environments.

## 4. Scope by Service Category

`LocaleServiceProvider` is the base class for many concrete SPIs. Java SE 26 Javadoc lists groups such as:

| Service provider | Scope |
| --- | --- |
| `java.text.spi.NumberFormatProvider` | Supplies `NumberFormat` instances for numbers, integers, currency, and percentages |
| `java.text.spi.DecimalFormatSymbolsProvider` | Separators and symbols used for decimal formatting |
| `java.text.spi.DateFormatProvider` | `DateFormat` for dates/times by locale |
| `java.text.spi.DateFormatSymbolsProvider` | Month names, weekday names, and symbols related to `DateFormat` |
| `java.text.spi.CollatorProvider` | Supplies `Collator` by locale |
| `java.text.spi.BreakIteratorProvider` | Supplies `BreakIterator` by locale |
| `java.util.spi.LocaleNameProvider` | Localized language/country/variant/script names |
| `java.util.spi.CurrencyNameProvider` | Currency names/symbols by locale |
| `java.util.spi.TimeZoneNameProvider` | Display names of time zones |
| `java.util.spi.CalendarDataProvider` | Regional calendar data, such as first day of week |
| `java.util.spi.CalendarNameProvider` | Localized calendar field names |

This table describes **existing APIs**, not a claim that Java routes every library API through those providers. Read the specific contract of the factory you use. For instance, a `NumberFormatProvider` is not a `DateFormatSymbolsProvider`, and a service providing country names does not control number rules.

### 4.1. Do Not Equate `java.util.spi` with `ResourceBundle`

`ResourceBundle` is a mechanism for locating **application resource bundles** by baseName and locale. It has `ResourceBundleProvider` and `ResourceBundleControlProvider` APIs with their own contracts. They are **not the same** as the `CLDR/SPI/HOST` data source list for locale services.

An application bundle like:

```properties
title=Hello
button.save=Save
```

does not become a `NumberFormat` provider merely by sitting on the classpath. Conversely, setting `-Djava.locale.providers=SPI,CLDR` does not synthesize missing message bundles in your app.

**Do not assume:** everything with "locale" or "provider" in its API name is configured the same way.

### 4.2. Time-Zone Display Names Are Not Time-Zone Transition Rules

`TimeZoneNameProvider` deals with **display names** of time zones. Computing UTC offsets, daylight-saving transitions, and `java.time` time-zone rules involves time-zone database data (tzdb) and the `ZoneRulesProvider` API.

Therefore, changing the provider for time-zone names does not change time conversion rules. When business logic computes exact instants, manage **IANA zone IDs, tzdb versions, and parsing/formatting** separately.

## 5. Provider Order Is Not Provider Coverage

A frequent question: "If `CLDR,SPI` is configured, is SPI completely disabled?"

**No.** A provider may serve a locale for which CLDR lacks data for that service. Suppose we simulate a `NumberFormat` provider for:

```java
Locale.US
Locale.forLanguageTag("zz-ZZ")
```

In the demo, `zz-ZZ` is a **synthetic test locale**, not representing a real language/region to ship in production. It is chosen to easily observe the provider supplying a locale outside standard CLDR coverage.

When using `CLDR,SPI`:

- For **`Locale.US`**, CLDR has `NumberFormat` data, so the default result takes precedence; the provider's `SPI:` marker does not appear.
- For **`zz-ZZ`**, CLDR has no dedicated data, so SPI is selected if registered and claiming support.
- `NumberFormat.getAvailableLocales()` may include `zz-ZZ`, showing that **this service** has data augmented by SPI.

When using `SPI,CLDR`, the provider can simultaneously win for both `Locale.US` and `zz-ZZ`. That is a **priority change**, not adding or removing all `Locale` objects in Java.

**Specifically:** Calling `Locale.getAvailableLocales()` or `NumberFormat.getAvailableLocales()` merely to "list all locales" is insufficient to know **which provider is winning** or **how complete the data is**. Those methods reflect support scope, not a field-by-field provenance system.

## 6. `getAvailableLocales`, `isSupportedLocale`, and Fallback

Every `LocaleServiceProvider` must implement:

```java
@Override
public Locale[] getAvailableLocales() {
    return new Locale[] {Locale.US};
}
```

`getAvailableLocales()` declares the locales the provider can satisfy for **that specific service**. Do not list a locale just to make it show up in lists if the implementation lacks proper data.

`isSupportedLocale(Locale locale)` has a default implementation: checks the declared locales while **ignoring extensions** during comparison. If supporting Unicode locale extensions such as numbering system `u-nu-thai` matters to your implementation, override `isSupportedLocale` per contract.

### 6.1. Candidate Locale Search

If a service does not satisfy a requested locale, the runtime can try closer candidate locales using rules similar to `ResourceBundle.Control.getCandidateLocales`:

```text
Conceptual example: fr-CA -> fr -> ROOT
```

This is a **conceptual illustration**, not an exact list for every script/variant/Unicode extension; the actual algorithm is described in the Javadoc. `Locale.ROOT` must be supported by the runtime so the search terminates.

**A subtle point:** Per `LocaleServiceProvider`, even when a candidate locale determines that a provider can serve the request, the factory/name method may still be invoked with **the original requested Locale**, including extensions. Providers must understand that contract rather than naively assuming they only ever receive locales listed verbatim in their array.

### 6.2. Providers Permitted to Return `null`

Providers of **localized names** may return `null` for a specific missing name even when the corresponding locale is in `getAvailableLocales()`. The runtime continues searching for the name per service rules. Do not generalize that rule into claiming number/date factory providers can return `null` harmlessly—read each SPI's return contract.

### 6.3. Locales with Extensions

`Locale.forLanguageTag("en-US-u-nu-thai")` carries Unicode extension `nu` specifying a numbering system. Not every provider or JDK supports every extension value. Provider selection and effective behavior depend on service scope, `isSupportedLocale`, and available data.

Include tests for:

- Locales without extensions, e.g., `en-US`.
- Locales with numbering/currency/region extensions used by your application.
- Locales unsupported by the provider.
- Locales with variants or scripts.
- Root locale and parent fallback.
- A localized-name provider missing certain individual names.

## 7. Practical Java 17+ Demo: Custom NumberFormatProvider

This is a **classpath/unnamed-module** project building a custom `NumberFormatProvider`. The exact same call `NumberFormat.getNumberInstance(Locale.US)` produces different results when changing `java.locale.providers` at **JVM startup**.

The provider deliberately prepends `SPI:` to output to prove **which exact data source was selected**. In a real product, a number formatter must implement semantically valid formatting/parsing/currency/percent behavior; this marker prefix is strictly for testing.

### 7.1. Directory Tree

```text
locale-spi-demo/
├── src/
│   └── demo/
│       ├── spi/
│       │   └── DemoNumberProvider.java
│       └── app/
│           └── ProviderProbe.java
├── services/
│   └── META-INF/
│       └── services/
│           └── java.text.spi.NumberFormatProvider
└── out/                         (created during build)
```

### 7.2. Provider — `src/demo/spi/DemoNumberProvider.java`

```java
package demo.spi;

import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.NumberFormat;
import java.text.spi.NumberFormatProvider;
import java.util.Locale;

public final class DemoNumberProvider extends NumberFormatProvider {
    private static final Locale CUSTOM = Locale.forLanguageTag("zz-ZZ");

    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[] {Locale.US, CUSTOM};
    }

    private static NumberFormat newFormat(Locale locale) {
        if (!(locale.equals(Locale.US) || locale.equals(CUSTOM))) {
            throw new IllegalArgumentException("Unsupported locale: " + locale);
        }
        return new DecimalFormat("'SPI:'0.0",
                DecimalFormatSymbols.getInstance(Locale.ROOT));
    }

    @Override
    public NumberFormat getNumberInstance(Locale locale) { return newFormat(locale); }

    @Override
    public NumberFormat getIntegerInstance(Locale locale) { return newFormat(locale); }

    @Override
    public NumberFormat getCurrencyInstance(Locale locale) { return newFormat(locale); }

    @Override
    public NumberFormat getPercentInstance(Locale locale) { return newFormat(locale); }
}
```

### Analyzing the Provider

- Extends `NumberFormatProvider`, a subtype of `LocaleServiceProvider`.
- `getAvailableLocales()` advertises `Locale.US` and `zz-ZZ` for the **NumberFormat service**.
- All four factory methods are overridden because `NumberFormatProvider` requires them.
- `newFormat` uses `DecimalFormat` and `DecimalFormatSymbols.getInstance(Locale.ROOT)` to emit `SPI:`-prefixed output independent of the host locale's separators.
- Because the demo provider accepts only exact `Locale.US` and `zz-ZZ`, any other locale is rejected with `IllegalArgumentException` if invoked outside contract. In a production provider, implement `isSupportedLocale` and factories consistently with fallback/candidate locales and real extensions.
- The pattern `'SPI:'0.0` quotes `'...'` to escape the colon and text as a `DecimalFormat` literal; `0.0` requires one fractional digit. Never use an `SPI:` prefix in formatters displaying real money.

**Intentional limitation:** The demo emphasizes only **data source selection**. `getCurrencyInstance` and `getPercentInstance` return the same simple pattern and are **not** valid currency or percentage business formatters. In a real provider, each method must match its format type and locale; do not copy this test fixture into financial UIs.

### 7.3. Service Configuration File

File **`services/META-INF/services/java.text.spi.NumberFormatProvider`** contains only the line:

```text
demo.spi.DemoNumberProvider
```

These are classpath `ServiceLoader` rules:

- **Filename** is the exact fully qualified service type: `java.text.spi.NumberFormatProvider`.
- **Contents** are the fully qualified implementation class: `demo.spi.DemoNumberProvider`.
- At runtime, the file must sit at **`out/META-INF/services/java.text.spi.NumberFormatProvider`**, on the same classpath as the `.class` files.
- An equivalent classpath JAR can likewise include the service file at the same path inside the JAR.
- Having only the Java class file without the service configuration file is **not enough for the runtime to discover** this provider on the classpath.

### 7.4. Verification Program — `src/demo/app/ProviderProbe.java`

```java
package demo.app;

import java.text.NumberFormat;
import java.util.Arrays;
import java.util.Locale;

public final class ProviderProbe {
    private static void check(String label, boolean value) {
        if (!value) throw new AssertionError(label);
        System.out.println(label + "=true");
    }

    public static void main(String[] args) {
        boolean expectSpiUs = Boolean.parseBoolean(args[0]);
        boolean expectSpiVisible = Boolean.parseBoolean(args[1]);
        Locale custom = Locale.forLanguageTag("zz-ZZ");
        String us = NumberFormat.getNumberInstance(Locale.US).format(1234.5);
        check("spiForUs=" + expectSpiUs, us.startsWith("SPI:") == expectSpiUs);
        check("usTag", Locale.US.toLanguageTag().equals("en-US"));
        check("customVisible=" + expectSpiVisible,
                Arrays.asList(NumberFormat.getAvailableLocales())
                    .contains(custom) == expectSpiVisible);
        if (expectSpiVisible) {
            check("customUsesSpi",
                    NumberFormat.getNumberInstance(custom).format(12.5)
                            .equals("SPI:12.5"));
        }
        if (expectSpiUs) {
            check("usExactValue", us.equals("SPI:1234.5"));
        }
    }
}
```

### Why Does `ProviderProbe` Take Two Arguments?

- `args[0]`: whether SPI is expected to **win for `Locale.US`**.
- `args[1]`: whether the custom locale `zz-ZZ` is expected to **appear in `NumberFormat`'s available locales**.

These are **two independent observations**. With `CLDR,SPI`, CLDR still formats `US`, while `zz-ZZ` is contributed by SPI and appears in `NumberFormat.getAvailableLocales`.

`check(...)` throws `AssertionError` if any condition fails; stdout must not print `"PASS"` unconditionally. Each separate JVM run verifies one provider-order configuration from startup.

### 7.5. Running on Windows PowerShell

From the `locale-spi-demo` directory:

```powershell
New-Item -ItemType Directory -Force out/META-INF/services | Out-Null

javac --release 17 -d out src/demo/spi/DemoNumberProvider.java src/demo/app/ProviderProbe.java

Copy-Item services/META-INF/services/java.text.spi.NumberFormatProvider out/META-INF/services/java.text.spi.NumberFormatProvider

# Default: equivalent to CLDR
java -cp out demo.app.ProviderProbe false false

# CLDR first, still loads SPI for locales CLDR lacks
java '-Djava.locale.providers=CLDR,SPI' -cp out demo.app.ProviderProbe false true

# SPI prioritized before CLDR
java '-Djava.locale.providers=SPI,CLDR' -cp out demo.app.ProviderProbe true true
```

**PowerShell note:** Put `'-Djava.locale.providers=CLDR,SPI'` in quotes so PowerShell sends **one single JVM argument** containing the comma. Under `cmd.exe` or Bash, quoting rules differ; see the next section.

### 7.6. Running on Linux/macOS Bash

```bash
mkdir -p out/META-INF/services

javac --release 17 -d out \
  src/demo/spi/DemoNumberProvider.java \
  src/demo/app/ProviderProbe.java

cp services/META-INF/services/java.text.spi.NumberFormatProvider \
   out/META-INF/services/java.text.spi.NumberFormatProvider

java -cp out demo.app.ProviderProbe false false
java -Djava.locale.providers=CLDR,SPI -cp out demo.app.ProviderProbe false true
java -Djava.locale.providers=SPI,CLDR -cp out demo.app.ProviderProbe true true
```

### 7.7. Exact Output Observed on OpenJDK 24

**Process 1 — property unset (default CLDR):**

```text
spiForUs=false=true
usTag=true
customVisible=false=true
```

**Process 2 — `CLDR,SPI`:**

```text
spiForUs=false=true
usTag=true
customVisible=true=true
customUsesSpi=true
```

**Process 3 — `SPI,CLDR`:**

```text
spiForUs=true=true
usTag=true
customVisible=true=true
customUsesSpi=true
usExactValue=true
```

**A total of 12 assertions ran and passed** on Windows OpenJDK 24, compiled with `javac --release 17`. These are not mere theoretical claims: the provider class, SPI metadata, lookup, and actual data were verified across three JVM processes.

### 7.8. Analyzing the Output

**Process 1: default**

`Locale.US` uses the JDK formatter instead of the demo provider; locale `zz-ZZ` does not appear in `NumberFormat.getAvailableLocales()` because `SPI` was not included in the provider order.

**Process 2: `CLDR,SPI`**

CLDR continues to win for `en-US`. However, `zz-ZZ` is recognized from SPI, so `customVisible=true=true` and `customUsesSpi=true`. **This proves coverage and priority are two orthogonal axes.**

**Process 3: `SPI,CLDR`**

The provider takes precedence and formats `Locale.US` as exact `SPI:1234.5`. It also handles the synthetic locale `zz-ZZ`. If SPI did not cover a locale/service, CLDR would remain the next source.

**Never treat differing output as a "random" bug.** It is the result of intentional configuration. When comparing staging and production environments, record the startup property, JDK build, and where the service provider is deployed.

### 7.9. Why Doesn't the Demo Assert on Dates or OS Formats?

Date/time outputs and separators can vary with CLDR version, time zone, default locale, JDK distribution, or HOST settings. The demo intentionally emits a string with `SPI:` and two controlled decimals, avoiding fragile assertions tied to localized patterns that may shift between releases.

In CI, you can snapshot CLDR data against a **pinned JDK version**, while keeping in mind that the snapshot reflects that specific toolchain's expectations rather than an invariant law of the Java API.

## 8. SPI When Packaged in a Named Module

A service provider does not have to live on the classpath. The `LocaleServiceProvider` Javadoc supports deployment on the **application module path**, using `provides` in `module-info.java`.

Minimal provider module example:

```java
module demo.number.spi {
    provides java.text.spi.NumberFormatProvider
            with demo.spi.DemoNumberProvider;
}
```

Place `DemoNumberProvider` at `src/demo.number.spi/demo/spi/DemoNumberProvider.java` and compile alongside `module-info.java`. Do not use `META-INF/services` instead of `provides` inside an explicit named module.

Sample consumer:

```java
module demo.number.app {
    uses java.text.spi.NumberFormatProvider;
}
```

A `Main` class in `demo.number.app` calls:

```java
String text = NumberFormat.getNumberInstance(Locale.US).format(12.5);
boolean fromSpi = text.equals("SPI:12.5");
```

This is a **snippet inside a method**, requiring imports `java.text.NumberFormat` and `java.util.Locale`. Its goal is to verify that the same provider type is discovered from the module graph without consumer code instantiating the implementation directly.

### Short Verified Named-Module Example

Another independent fixture with two named modules was tested on JDK 24:

- `demo.number.spi` implements `NumberFormatProvider` and declares `provides`.
- `demo.number.app` declares `uses` and calls `NumberFormat.getNumberInstance(Locale.US)`.
- Launcher uses `-Djava.locale.providers=SPI,CLDR` and `--module-path`.

Sample commands with an appropriate module source tree:

```bash
mkdir -p mods
javac --release 17 --module-source-path src -d mods \
  $(find src -name '*.java')
java -Djava.locale.providers=SPI,CLDR \
  --module-path mods \
  --module demo.number.app/demo.app.Main
```

In the compiled fixture, `Main` asserts that it belongs to a named module and the formatter returns `SPI:12.5`, then prints:

```text
namedSpiProvider=true
```

**Limitation of this side snippet:** To run this exact command, you must have `demo.app.Main` and the module source tree laid out as described; this is a **modular adaptation sample**, not a drop-in replacement for the classpath project in Section 7. The complete classpath project in Section 7 is the end-to-end program for this lesson.

**Do not forget `-Djava.locale.providers=SPI,CLDR`:** having the provider module and `provides` declaration does not cause JDK 26's default `CLDR` to prioritize SPI for `Locale.US` automatically.

## 9. Actual Data Scope Depends on the Runtime Image

Choosing `CLDR` does not mean **every piece of data from a full JDK** exists in a stripped-down runtime image.

Per Oracle JDK 26 Supported Locales:

- `java.base` contains locale data for **US English and parent locales**, including `Locale.ROOT`.
- Remaining locale data resides primarily in the **`jdk.localedata`** module.
- A standard full JDK includes all distribution-supported locale data, whereas a **runtime image built with `jlink`** may contain only a subset.

For example, you can run:

```bash
java --list-modules
```

to inspect the runtime's module list. When using a custom runtime image, check whether `jdk.localedata` is present; inspecting `java.locale.providers` alone is not enough.

### `jlink --include-locales`

`jlink` supports `--include-locales` to retain a subset of CLDR data when building a runtime image:

```bash
jlink --add-modules java.base,jdk.localedata \
  --include-locales en,ja,*-IN \
  --output runtime-with-locales
```

This is an **illustrative dataset selection example** for guidance. In a real project, root modules and module paths must match your application, potentially requiring `--module-path` and additional flags. `--include-locales` does not mean every non-CLDR service is populated for the listed locales.

**Deployment trap:** development runs on a full JDK where testing `vi-VN` passes, while a Docker/custom image omits `jdk.localedata` or filters out Vietnamese data. The Java code and `-Djava.locale.providers=CLDR` remain identical, yet the runtime has narrower data coverage.

### Do Not Use `Locale.forLanguageTag` as a Test for Data Availability

`Locale.forLanguageTag("vi-VN")` constructs locale metadata only; it succeeds even when the runtime image lacks Vietnamese formatting data. Actually call the relevant API such as `NumberFormat.getNumberInstance(locale)` or `DateTimeFormatter` and verify behavior against the target runtime image per your defined expectations.

## 10. CLDR Version Is Part of the Environment

Java SE 26 Javadoc states that CLDR data is tied to the JDK release. For example:

| JDK | CLDR data version per API documentation |
| --- | --- |
| JDK 17 | CLDR 39 |
| JDK 21 | CLDR 43 |
| JDK 23 | CLDR 45 |
| JDK 24 | CLDR 46 |
| JDK 25 | CLDR 47 |
| JDK 26 | CLDR 48 |

**Do not treat this table as an invariant guarantee for every third-party distribution:** vendors/custom images may bundle differently or ship patches. Verify the actual environment whenever byte-for-byte stable output is required.

Locale data can change without any change to Java source code:

- Thousands/decimal separators may update per linguistic/regional conventions.
- Date/time patterns and month/weekday names may be revised.
- Country names, currency units, symbols, and translations may change.
- Unicode locale extensions alter output per requested numbering systems or region overrides.
- Parsing a previously generated date/time string may fail if default patterns change.

Therefore, if a product exchanges formatted values across APIs between systems, **never use localized display text as a wire format**. Use ISO dates/times (where appropriate), machine numeric formats, and explicit schemas; apply localized formatting only at the display boundary.

## 11. Formatting, Parsing, and Currency Data in Applications

### 11.1. Formatting Numbers for Users

`NumberFormat.getNumberInstance(locale)` reflects data from the selected source. Switching from `CLDR` to `SPI` for `Locale.US` as in the demo changes the output completely.

Formatting data encompasses far more than a comma: patterns, grouping characters, numeral system digits, percent rules, currency display styles, and more. A real provider must implement full domain-appropriate behavior.

### 11.2. `DateTimeFormatter` and `java.time`

In Java 17+ development, prefer the `java.time` API for new date/time handling. `DateTimeFormatter` also formats according to locale and CLDR data.

Illustrative example:

```java
Locale vi = Locale.forLanguageTag("vi-VN");
var formatter = java.time.format.DateTimeFormatter
        .ofLocalizedDate(java.time.format.FormatStyle.MEDIUM)
        .withLocale(vi);
String displayed = formatter.format(java.time.LocalDate.of(2026, 11, 5));
```

This snippet has **no fixed stdout** in this article because localized patterns can vary across JDKs/runtime images. The output is for **display** in the target environment, not a data key or cross-system wire format.

### 11.3. Formatting vs. Parsing Divergence

Do not assume a date/time string formatted on machine A with CLDR X will necessarily parse on machine B using CLDR Y or the HOST source.

At data boundaries:

- Use locale-independent formats for APIs/databases whenever possible.
- Use localized formats only for display or for user input under defined language rules.
- When accepting locale-formatted user input, keep formatter/locale choices and parsing rules explicit and runtime-tested.
- When upgrading the JDK, test both **formatting** and **parsing**, not just UI snapshots.

### 11.4. Currency Code Is Not Currency Display Name

`java.util.Currency` holds the ISO currency code and related metadata; `CurrencyNameProvider` is the service for **localized currency names/symbols**. Changing a symbol-display provider does not change ISO currency codes or monetary calculations protected by the domain model.

Monetary values should use numeric types and currency codes per contract; localized currency text is presentation only.

## 12. Choosing CLDR/SPI/HOST for Production Environments

| Goal | Configuration / direction | Required checks |
| --- | --- | --- |
| Want current JDK default data | Omit property or set `CLDR` | Pin JDK distribution/version; test CLDR data changes |
| Want to add application-specific locales | `CLDR,SPI` with appropriate provider service | Verify provider packaged and custom locale appears |
| Want to override JDK formatters for built-in locales | `SPI,CLDR` | Verify provider scope, formatting/parsing accuracy, no unintended service side effects |
| Want to reflect OS custom settings | `HOST,CLDR` on supported runtimes | Test on actual Windows/macOS JDKs; do not assume Linux parity |
| Want a compact runtime image | `jlink` with `jdk.localedata` and `--include-locales` as needed | Verify supported locales remain intact after linking |
| Need machine-stable output | Do not rely on localized patterns for wire formats | Appropriate ISO/schema/explicit fixed patterns |
| Need multiple distinct service families | Dedicated provider per `LocaleServiceProvider` | Installing `NumberFormatProvider` does not replace `DateFormatProvider` |
| Upgrading JDK/CLDR | Keep policy, run before/after test fixtures | Date/number/currency/names, parsing, fallback, extensions |

**General recommendation:** use `CLDR` by default unless you have a specific requirement otherwise. Add `SPI` or `HOST` to the search order only when the application genuinely supplies providers or intentionally honors user OS customizations. Enabling extra sources without purpose makes environments harder to reproduce.

## 13. Common Mistakes

### Mistake 1 — Assuming CLDR/SPI/HOST Are All Similar Resource Files

They are **data sources** with distinct implementations. CLDR is bundled in the JDK; SPI comes from registered application provider classes; HOST depends on the OS and implementation.

### Mistake 2 — Putting a Provider on the Classpath and Expecting It to Beat CLDR

JDK 26 defaults to `CLDR`. To load a classpath SPI provider, you must include `SPI` in `java.locale.providers`. For SPI to override existing JDK services, put `SPI` **before** `CLDR`.

### Mistake 3 — Setting `CLDR,SPI` and Assuming SPI Is Totally Disabled

SPI can still be selected for a locale/service that CLDR does not satisfy. The demo proved `zz-ZZ` appears and is handled by the custom `NumberFormat` even when CLDR comes first.

### Mistake 4 — Thinking the Number of Locales in `getAvailableLocales` Determines Winner

Available locale sets and provider precedence are not equivalent. A locale may be supported by multiple sources; the property order and service type determine which source wins among candidates.

### Mistake 5 — Calling `System.setProperty` After Using `NumberFormat`

Provider order is cached during initialization. Mutating the property mid-runtime is not a reliable way to switch data sources. Pass `-D` at JVM startup and run independent processes.

### Mistake 6 — Assuming HOST Is Always Available on Linux and for All Locales

Oracle JDK 26 documents HOST on Windows/macOS, reflecting primarily user default settings. Never expect identical behavior across all platforms or JDK vendors.

### Mistake 7 — Using Removed Data Sources

Legacy `JRE`/`COMPAT` providers were **removed from the JDK starting in JDK 23**; they are not a valid way to restore JDK 8 data in JDK 26. If strict format compatibility is needed, use explicit fixed patterns per contract or build an appropriate modern provider.

### Mistake 8 — Omitting `jdk.localedata` When Building a Custom Runtime Image

The application can still construct `Locale.forLanguageTag("vi-VN")`, yet localized resources outside `java.base` may be missing. Check module composition, `jlink --include-locales`, and end-to-end runtime behavior.

### Mistake 9 — Thinking `NumberFormatProvider` Replaces All Localized APIs

An SPI class provides only its **own service type**; it does not control `DateFormat`, `CurrencyName`, locale display names, or `TimeZoneName`.

### Mistake 10 — Hard-Coding One JDK's Output as the Java Specification

Localized formatting has versioned data and implementations. Snapshot tests can be valid for a pinned JDK, but must not be treated as immutable promises across all JDKs.

### Mistake 11 — Ignoring Locale Extensions

For instance, numbering system `-u-nu-thai` can affect formatters. Default `isSupportedLocale` ignores extensions when comparing; specialized providers must override it whenever extensions change supportability.

### Mistake 12 — Calling `Locale.getDefault()` When a User Profile Locale Exists

The server locale can differ from the user's locale. When user-facing content already has a BCP 47 tag, pass the locale explicitly to formatters and display-name APIs.

## 14. Pre-Deployment Checklist for Locale SPI

1. Identify your **JDK/vendor/build** and **CLDR data version** per distribution documentation.
2. Confirm whether code launches on the classpath or as named modules, and register/package the provider with the matching mechanism.
3. Specify `java.locale.providers` explicitly in JVM startup arguments in the intended order; never rely on setting it after startup.
4. For classpath SPI, verify `META-INF/services/<service-type>` exists in the JAR/output under the exact name.
5. For named modules, verify `module-info.java` declares `provides` and the module is resolved.
6. Verify the scope of `getAvailableLocales()` and `isSupportedLocale(...)`, including important extensions.
7. Include tests **proving the provider is actually selected**, not just loadable.
8. Test CLDR fallback when the provider lacks a service/locale.
9. Distinguish default category `FORMAT` vs. `DISPLAY`, avoiding accidental dependence on server locale.
10. When building a runtime image with `jlink`, verify `jdk.localedata` and `--include-locales` cover product languages/regions.
11. Test numbers, dates, currencies, and locale display names wherever those categories are in product scope.
12. Never use localized display text as stored or wire format when machine determinism is needed.
13. When upgrading JDKs, test parsing values produced by the older release—not just display labels.
14. Test locale extensions and unsupported locales to confirm accurate fallback/provenance.
15. If `HOST` matters, test on actual OS/user configurations and avoid cross-platform output snapshots.
16. Restrict providers to trusted sources: SPI code executes **in-process**, not as passive data.
17. Log necessary configuration diagnostics while avoiding sensitive user data.
18. Document compatibility when altering source order or updating localization patterns.

## 15. Self-Check Questions

**1. What primary locale data source types does JDK 26 support?**

`CLDR`, `SPI`, and `HOST`. `CLDR` is default; `SPI` is application-supplied; `HOST` depends on OS/JDK implementation.

**2. How do you prioritize SPI only for services implemented by the application while keeping CLDR as fallback?**

Launch with `-Djava.locale.providers=SPI,CLDR`. The provider must exist and be registered under the exact service type.

**3. Does `CLDR,SPI` disable all SPI providers?**

No. CLDR takes precedence for what it supports; SPI can still serve missing locales/services, such as `zz-ZZ` in the demo.

**4. Does `NumberFormatProvider` alter locale date/time patterns?**

No. It supplies `NumberFormat` only. Date/time localization uses separate APIs and services.

**5. Should you change `java.locale.providers` mid-runtime via `System.setProperty`?**

No: provider order is cached when runtime provider classes initialize. Use launcher arguments and separate JVM processes.

**6. Why might a provider class be in the JAR yet never get called?**

`SPI` may be missing from the provider order, `META-INF/services` or module `provides` may be wrong, the class/provider may not be visible, or CLDR came first and already satisfied the locale/service.

**7. Why does Vietnamese work on a full JDK yet fail on a `jlink` image?**

Locale data beyond English/ROOT in `java.base` lives primarily in `jdk.localedata`; a custom runtime image can omit or filter out that module or those locales.

**8. Does HOST provide full data for all locales on every OS?**

No. Oracle JDK 26 documents HOST on Windows/macOS, reflecting primarily user default settings. Scope depends on OS/JDK implementation.

**9. Does `Locale.forLanguageTag("vi-VN")` guarantee `NumberFormat` has dedicated data for `vi-VN`?**

No. Constructing a `Locale` is independent of available locale service data; the runtime may fall back or lack data depending on the image.

**10. Which CLDR version does JDK 26 use per Javadoc?**

CLDR 48. Do not assume CLDR 48 patterns remain immutable across future JDK versions.

**11. Is a provider guaranteed to receive the exact `Locale` instance listed in `getAvailableLocales` during fallback?**

Not necessarily. Per the `LocaleServiceProvider` contract, during candidate matching, the factory may pass **the original requested Locale**, including extensions, into the object/name creation method. The provider must follow the service contract.

**12. When an application needs stable parsing across JDK releases, should it rely on `DateFormat.getDateInstance(MEDIUM, locale)` as a protocol format?**

No. JDK patterns/data can change. Use a machine-stable format or explicitly managed pattern, and test against real data.

## Current Official Documentation

- [Oracle Java SE 26 — `LocaleServiceProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): `CLDR/SPI/HOST`, `java.locale.providers`, provider scope, `getAvailableLocales()`, `isSupportedLocale()`, fallback, and CLDR versions.
- [Oracle — JDK 26 Supported Locales](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html): three sources, CLDR 48, platform-dependent HOST, `jdk.localedata` module, and `jlink --include-locales`.
- [Oracle Java SE 26 — `NumberFormatProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/spi/NumberFormatProvider.html): factory methods a custom number provider must implement.
- [Oracle Java SE 26 — `NumberFormat`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html): factory methods and locale extensions.
- [Oracle Java SE 26 — `Locale`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): BCP 47, default locale, `getAvailableLocales()`, and locale data support.
- [Oracle Java SE 26 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): registering providers on classpath and JPMS.
- [Oracle Java SE 26 — `jlink`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html): `--add-modules`, `--include-locales`, and image composition.
- [Oracle Java SE 26 Migration Guide — Removed Components](https://docs.oracle.com/en/java/javase/26/migrate/removed-tools-components.html): notes `JRE/COMPAT` locale data was removed in JDK 23.
- [Oracle Java SE 26 — Internationalization Overview](https://docs.oracle.com/en/java/javase/26/intl/internationalization-guide.html): internationalization fundamentals and locale data scope.

**Key Takeaway:** **`Locale` selects the language/region; `java.locale.providers` selects data source order; `LocaleServiceProvider` defines a single service's scope; the runtime image determines what JDK data actually exists.** In JDK 26, `CLDR` is default, `SPI` provides specialized data, and `HOST` depends on the OS. For stable applications, pin your JDK/toolchain appropriately, pass `-D` flags at startup, and test along **service + locale + provider order + runtime image** rather than assuming all locale data is immutable or that any single provider covers every API.