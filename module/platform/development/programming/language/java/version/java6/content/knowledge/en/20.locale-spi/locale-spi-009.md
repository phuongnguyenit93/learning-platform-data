# Locale SPI: Distinguishing Extension Mechanisms from Version-Dependent Locale Data

## Lesson Objectives

A Java program can call **NumberFormat.getNumberInstance(locale)**, **Locale.getDisplayLanguage(locale)**, or **DateTimeFormatter.ofLocalizedDate(...)** with unchanged source code for years and yet receive slightly different display strings after a JDK upgrade. That is **not necessarily a broken API**: most APIs preserve their exact contract, while **localization data (locale data)** updates across CLDR/JDK versions. Conversely, **Locale Service Provider Interface (Locale SPI)** is a **Java-code extension mechanism** for adding or prioritizing localized formatting/naming services for advertised Locales.

These two concerns are related but distinct:

- **Extension mechanism:** the application implements a provider, packages/registers it, and declares supported services and Locales; the runtime selects providers according to adapter order.
- **Changing data:** the runtime updates CLDR or other internationalization data; the same method/Locale/input may produce different symbols, names, patterns, or strings across JDK releases.

Studying this topic in the context of **Locale SPI** helps you distinguish output sources, write proper tests, decide when an SPI is needed, and plan safe JDK upgrades. After this lesson, you will be able to:

1. Explain why **API compatibility** does not imply **byte-for-byte locale output compatibility**.
2. Distinguish **Locale metadata**, **CLDR data**, **SPI implementations**, **HOST adapters**, **application resources**, and time-zone/currency data with separate origins.
3. Understand how **java.locale.providers=SPI,CLDR** prioritizes SPI, and why `ServiceLoader` locating an implementation does not prove JDK factories use it.
4. Implement a **LocaleNameProvider** example with a service descriptor, comparing **SPI,CLDR** against **CLDR-only** across two separate JVMs.
5. Treat localized number/date/name output as a **runtime snapshot**, never assuming it stays identical across JDK/CLDR versions.
6. Build a **compatibility test matrix** and golden tests separating product-controlled outputs from runtime-supplied data.
7. Recognize options when a product demands stable output: explicit patterns/symbols, dedicated bundles, custom SPIs, or pinning the runtime version, along with the trade-offs of each.

**Applicable Versions:** This material uses standard Java 17+ APIs still supported on modern JDKs. Examples were tested on **OpenJDK 24.0.2** using **javac --release 17**. Per-JDK CLDR data is cross-referenced against **LocaleServiceProvider Java SE 26** documentation; removed legacy locale data options are not recommended for modern use.

## 1. Three Layers to Separate in Internationalization

In a Java application, localized output typically passes through three layers:

~~~text
Application calls API (Java contract)
       │
       ▼
Locale-sensitive service lookup
       │
       ├── CLDR  ← locale data bundled with the JDK
       ├── SPI   ← implementation supplied by app/library
       └── HOST  ← host OS settings if supported by JDK/platform
       │
       ▼
Returned object/value
       │
       ├── NumberFormat, DateFormat, Collator...
       ├── Display names for language/country/currency...
       └── Patterns, symbols, localized output
~~~

**Layer 1 — API:** Classes and methods such as **Locale**, **NumberFormat**, **DateTimeFormatter**, **Currency**, and **LocaleServiceProvider**. Program source can stay unchanged across runtime versions.

**Layer 2 — Data source and implementation:** A call may use **CLDR** data shipped with the JDK, a custom **SPI** provider, or **HOST** data when supported. Selection ordering here shapes the result.

**Layer 3 — Actual data:** Day/month/year order, month names, region names, grouping separators, currency symbols, Unicode whitespace, and patterns that can evolve. Differences at this layer do not by themselves mean Java API signatures or contracts broke.

### 1.1. Quick Comparison Table

| Question | SPI extension mechanism | JDK/CLDR locale data |
| --- | --- | --- |
| Who supplies it? | Application/library author implementing a Java provider | JDK ships data imported from CLDR with runtime handling |
| What changes? | Java classes, service registration, algorithms, provider-managed local data | Localized patterns, names, symbols, updated rules/coverage |
| Access mechanism | Locale-sensitive API invokes provider if adapter selection picks SPI | Locale-sensitive API relies on the CLDR adapter |
| Depends on JDK version? | SPI API preserves its contract; runtime selection/compatibility needs testing | Data content can differ across JDK releases |
| Requires writing provider code? | Yes, to add or override a service | No, if using built-in JDK data only |
| How is it tested? | Test discovery, provider selection, and self-defined output | Compare behavior across JDK versions; policy-based assertions |
| Level of control | High for self-managed logic/data, subject to runtime lookup rules | Depends on runtime, JDK vendor/version, and data updates |
| When to use? | When genuinely adding or overriding a locale service | When supporting standard locales and tracking i18n updates |

**Example:** If an application defines a provider to display language name **fr** using a custom phrase in a test Locale, that is an **extension**. If a newer JDK updates a region name, decimal separator, or date pattern due to a CLDR update, that is **data evolution**. Both can occur simultaneously yet must be diagnosed separately.

## 2. Locale Is an Identifier, Not an Immutable Copy of Formatting Data

**java.util.Locale** describes components such as:

- **Language**: `vi`, `en`, `fr`, `zh`.
- **Script**: `Latn`, `Hant`, `Cyrl`.
- **Region**: `VN`, `US`, `FR`.
- **Variant**: convention-based variant subtag.
- **Unicode locale extensions**: e.g., **nu** for numbering system, **ca** for calendar.

A concrete Locale:

~~~java
// Illustrative Java snippet, not a standalone file.
Locale vietnamese = Locale.forLanguageTag("vi-VN");
String tag = vietnamese.toLanguageTag(); // "vi-VN"
~~~

**The `vi-VN` tag is a locale identifier**, not a snapshot containing every number pattern, month name, currency symbol, or date style. Hence, merely because **vi-VN** does not change between JDK 17 and JDK 26, you cannot conclude every formatter call will emit the exact same string.

### 2.1. Four Categories Often Conflated

| Category | Example | Meaning |
| --- | --- | --- |
| Locale tag | **vi-VN** | The Locale requested by the caller |
| CLDR data | decimal/grouping symbols, month names, date patterns | A versioned runtime dataset |
| Provider implementation | **DemoLocaleNameProvider** | Application extension code |
| Formatted string | **1.234.567,89**, **1 tháng 9, 2024** | Output shaped by data, provider, and options |

**Locale has no per-object "CLDR version" property.** To know which version of runtime data is active, check JDK release documentation or runtime metadata rather than inferring it from **Locale.toLanguageTag()**.

### 2.2. Unicode Extensions Also Affect Output

A locale carrying **-u-nu-latn** can request the Latin numbering system. A locale carrying **-u-ca-...** can indicate a calendar preference. Support rules depend on the API, provider, and bundled data.

**isSupportedLocale(Locale)** by default in `LocaleServiceProvider` compares the Locale after stripping extensions against Locales in **getAvailableLocales()**. If a provider genuinely supports certain extensions and must reject others, it can override `isSupportedLocale` per contract rather than using naive locale equality.

Never claim a provider automatically understands every Unicode extension just because it advertises the base locale.

## 3. What Is Locale SPI and Which Extension Points Still Apply?

**java.util.spi.LocaleServiceProvider** is the superclass for providers serving locale-sensitive operations in **java.util** and **java.text**. Common concrete providers:

| SPI | Function |
| --- | --- |
| **NumberFormatProvider** | Creates number/integer/currency/percent formatters |
| **DecimalFormatSymbolsProvider** | Supplies symbols for decimal formatting |
| **DateFormatProvider** | Supplies `java.text` date/time formatters |
| **DateFormatSymbolsProvider** | Supplies month/weekday names and related symbols |
| **LocaleNameProvider** | Supplies language/region/variant/script display names |
| **CurrencyNameProvider** | Supplies currency names and symbols per display locale |
| **TimeZoneNameProvider** | Supplies localized time-zone names |
| **CollatorProvider** | Supplies locale-aware collation |
| **BreakIteratorProvider** | Supplies character/word/sentence boundary iterators |
| **CalendarDataProvider / CalendarNameProvider** | Supplies calendar data/names for corresponding APIs |

These are **standard SPI classes** still present in Java SE 26 documentation. Even though an SPI is supported, not every newer API in the Java ecosystem routes through that SPI. For example, **java.time** has its own architecture; do not claim `java.text`'s `DateFormatProvider` automatically overrides every **DateTimeFormatter** or every `java.time` API.

### 3.1. General Contract

Providers typically implement:

~~~java
// Illustrative conceptual snippet, not a complete class.
@Override
public Locale[] getAvailableLocales() {
    return new Locale[] { Locale.forLanguageTag("qaa-QA") };
}
~~~

**getAvailableLocales()** advertises the locales the provider supports; **isSupportedLocale(...)** checks requests per contract. Specialized methods return appropriate objects or localized names. Never advertise a Locale merely "to get called" and then return invalid/unsupported data across methods.

There are two independent questions:

1. **Discovery:** Can the JVM locate the implementation through service registration?
2. **Selection:** When a locale-sensitive factory is invoked, do the adapter order and Locale support route the request to that provider?

That distinction separates an **extension mechanism** from **built-in JDK data**.

### 3.2. Classpath and Module Path

For **classpath/unnamed modules**, providers typically declare a resource:

~~~text
META-INF/services/java.util.spi.LocaleNameProvider
~~~

Contents:

~~~text
demo.spi.DemoLocaleNameProvider
~~~

The filename is the **fully qualified service interface/abstract class name**; the content is the implementation Java class name. The descriptor must be packaged with the build output in `ServiceLoader`'s UTF-8 format. The provider requires an appropriate constructor/instantiation path and must be visible to the runtime system classloader.

For **named modules**, providers use **provides ... with ...**:

~~~java
// Illustrative module-info.java snippet; requires appropriate module path/launch.
module demo.localedata {
    provides java.util.spi.LocaleNameProvider
            with demo.spi.DemoLocaleNameProvider;
}
~~~

Never treat successful compilation of a Java class as proof that the service descriptor or provider declaration exists in the final JAR/module.

## 4. CLDR and Why Data Can Change Across JDK Releases

**Unicode Common Locale Data Repository (CLDR)** is the internationalization data source used by the JDK Reference Implementation for many localized services. The data encompasses language/region names, patterns, symbols, and other display conventions.

**CLDR is actively maintained and updated data**, not an immutable set of Java API constants. When the JDK moves to a newer CLDR version, identical code with the identical Locale can emit slightly different output; those updates reflect data bug fixes or evolving localization conventions.

### 4.1. Example Version Mapping per Java SE 26 Documentation

| JDK line | CLDR version listed in JDK 26 `LocaleServiceProvider` docs |
| --- | --- |
| JDK 17 | **CLDR 39** |
| JDK 21 | **CLDR 43** |
| JDK 23 | **CLDR 45** |
| JDK 24 | **CLDR 46** |
| JDK 25 | **CLDR 47** |
| JDK 26 | **CLDR 48** |

**This information comes from the JDK 26 documentation mapping table**, not automated measurements across every JDK in our example. The hands-on exercise in Section 6 ran only on **JDK 24.0.2**.

Different CLDR versions **do not guarantee a particular output will change**: a pattern may stay identical across many releases. However, applications **must not assume outputs never change**. During JDK upgrades, use product regression tests to catch meaningful shifts.

### 4.2. What Can Change

- **Date/time formatting:** date component order, month names, weekday names, punctuation, spacing, time formats.
- **Number formatting:** grouping/decimal separators, grouping conventions, localized digit displays.
- **Currency display:** localized names, symbols, or spacing styles.
- **Language/region naming:** display names for countries/regions/languages, spelling updates, or official naming changes.
- **Localized sorting:** collation rules or variant/locale data updates.
- **Time-zone display names:** region names, GMT patterns, localized names.
- **Coverage:** additions/fixes for regions and data in less common locales.

Do not treat any of these items as frozen by the **Java SE specification**. When a product relies on character-by-character snapshot tests of formatted output, valid data updates can break tests.

### 4.3. Not All Internationalization Data Comes from CLDR

**Time-zone transition rules** generally come from the time-zone database (tzdb), distinct from **localized time-zone names** which typically involve CLDR. **Currency codes/region mappings** follow their own standards and update schedules. **HOST** can reflect OS customizations where supported. Application data like **ResourceBundle** and product translation catalogs belong to another layer of control.

When output changes, identify **which source changed** before blaming every difference on `"CLDR"`. An application upgrade might simultaneously advance the JDK, CLDR, tzdb, application bundles, and third-party libraries.

## 5. java.locale.providers: Choosing Sources Instead of Patching Data

Java provides the **java.locale.providers system property** to configure the priority order of locale-sensitive providers.

Adapter identifiers documented for modern JDK Reference Implementations:

| Value | Meaning |
| --- | --- |
| **CLDR** | Runtime locale data based on Unicode CLDR |
| **SPI** | `LocaleServiceProvider` implementations registered by applications/libraries |
| **HOST** | OS settings, if supported by runtime and platform |

Example:

~~~bash
java -Djava.locale.providers=SPI,CLDR -cp build demo.app.LocaleDataDemo
~~~

Meaning: **try SPI first**, then CLDR if the service/locale is not handled by SPI.

Conversely:

~~~bash
java -Djava.locale.providers=CLDR -cp build demo.app.LocaleDataDemo
~~~

selects only CLDR for applicable JDK locale-sensitive service lookups. **This does not remove the provider class from the classpath**; `ServiceLoader` can still see it if the descriptor remains present.

**Set the property on the JVM startup command.** Per the `LocaleServiceProvider` contract, lookup order is read and cached during initialization; mutating it with **System.setProperty** after locale services have already run is not a reliable test technique.

### 5.1. Default on Modern JDKs

Per Java SE 26 documentation, the default adapter order of the JDK Reference Implementation is essentially **CLDR** unless configured otherwise. Hence adding **META-INF/services** alone is not enough for JDK factories to select your extension code.

**Distinguish two conclusions:**

- **`ServiceLoader` finds the provider:** the service configuration is valid and the class is loadable.
- **Factory/locale lookup actually uses the provider:** you must verify adapter order, locale support, and behavior at the call site.

### 5.2. Do Not Restore Old Locale Data Using a Removed Adapter

Older guides may mention **JRE** or **COMPAT** data adapters. Those mechanisms are **no longer available on JDK 23 and later**: JDK 23 removed legacy locale data, so configuring `JRE`/`COMPAT` has no effect. For new code or modern upgrades, never plan long-term maintenance around "setting COMPAT to keep old output verbatim."

If a product genuinely requires a legacy format, express the pattern/symbols in application policy, manage dedicated data, or implement a well-defined provider and test it—rather than expecting newer JDKs to retain removed datasets.

## 6. Comparative Example: Same Service, Different Selected Source

This exercise uses **LocaleNameProvider** rather than `NumberFormatProvider` to focus on the contrast between **logic extension** and **locale name data**.

Create a provider for simulated **display Locale** **qaa-QA** with an intentionally unmistakable output:

~~~text
French from custom SPI
~~~

With adapter order **SPI,CLDR**, the provider returns that exact phrase as the display name for language **fr**. With adapter order **CLDR**, `ServiceLoader` still finds the provider, yet **Locale.FRENCH.getDisplayLanguage(...)** uses runtime data rather than the provider's string.

**qaa-QA is a test-only Locale, not real localization rules for any country or language.** Never expose demo phrasing in a production UI.

### 6.1. Exercise Directory Layout

~~~text
locale-spi-vs-data/
├── src/
│   └── demo/
│       ├── spi/DemoLocaleNameProvider.java
│       └── app/LocaleDataDemo.java
└── resources/
    └── META-INF/services/
        └── java.util.spi.LocaleNameProvider
~~~

The program also prints two formatted strings using the JDK's **vi-VN** Locale:

- A **number formatting sample** for `1234567.89`.
- A **localized date sample** for fixed date **2024-09-01**.

These two lines serve as **runtime locale-data observations**, not promises that all future JDKs will print identical characters.

### 6.2. Complete Provider Class

**src/demo/spi/DemoLocaleNameProvider.java**

~~~java
package demo.spi;

import java.util.Locale;
import java.util.spi.LocaleNameProvider;

public final class DemoLocaleNameProvider extends LocaleNameProvider {
    private static final Locale DISPLAY = Locale.forLanguageTag("qaa-QA");

    public DemoLocaleNameProvider() {}

    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[] { DISPLAY };
    }

    @Override
    public String getDisplayLanguage(String languageCode, Locale displayLocale) {
        if (!DISPLAY.equals(displayLocale.stripExtensions())) {
            throw new IllegalArgumentException("Unsupported display locale");
        }
        return "fr".equals(languageCode) ? "French from custom SPI" : null;
    }

    @Override
    public String getDisplayCountry(String countryCode, Locale displayLocale) {
        return null;
    }

    @Override
    public String getDisplayVariant(String variant, Locale displayLocale) {
        return null;
    }
}
~~~

**How the provider works:**

1. **getAvailableLocales()** advertises display Locale `qaa-QA`.
2. **getDisplayLanguage("fr", qaa-QA)** returns the custom test-controlled phrase.
3. Other names return **null** per the name provider contract when no custom translation exists, allowing the runtime to continue selection/fallback via its lookup algorithm.
4. **getDisplayCountry/getDisplayVariant** return `null` since the demo supplies no region/variant names; both overrides are required to implement the abstract class.
5. **stripExtensions()** lets the example match the base locale when `displayLocale` carries a Unicode extension, though a production provider needs a complete extension policy.
6. The provider does not call back into **Locale.getDisplayLanguage(...)** inside its own method for the same input, preventing recursion in service lookup.
7. The code does not depend on any CLDR version to produce the custom phrase; it depends strictly on application logic and the JDK actually selecting SPI.

**Warning:** For **localized names** APIs, a provider may return **null** when it lacks a name for a particular code. That differs from a provider creating `NumberFormat` instances, where factory methods must return a valid formatter for any supported Locale per contract.

### 6.3. Service Descriptor

File **resources/META-INF/services/java.util.spi.LocaleNameProvider** contains a single line:

~~~text
demo.spi.DemoLocaleNameProvider
~~~

The filename is the abstract service class name **java.util.spi.LocaleNameProvider**. This file must be copied into the runtime classes/JAR output. For classpath `ServiceLoader`, the resource requires **UTF-8** encoding, an accurate class name, and a usable constructor.

### 6.4. Complete Client Program

**src/demo/app/LocaleDataDemo.java**

~~~java
package demo.app;

import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;
import java.util.ServiceLoader;
import java.util.spi.LocaleNameProvider;

public final class LocaleDataDemo {
    public static void main(String[] args) {
        Locale display = Locale.forLanguageTag("qaa-QA");
        Locale vietnamese = Locale.forLanguageTag("vi-VN");
        String name = Locale.FRENCH.getDisplayLanguage(display);

        boolean found = ServiceLoader.load(LocaleNameProvider.class)
                .stream().anyMatch(item -> item.type().getName()
                        .equals("demo.spi.DemoLocaleNameProvider"));

        System.out.println("descriptorVisible=" + found);
        System.out.println("adapterOrder="
                + System.getProperty("java.locale.providers", "<default>"));
        System.out.println("customDisplayName=" + name);
        System.out.println("displayTag=" + display.toLanguageTag());
        System.out.println("javaFeature=" + Runtime.version().feature());

        String sampleNumber = NumberFormat.getNumberInstance(vietnamese)
                .format(1234567.89);
        String sampleDate = DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
                .withLocale(vietnamese)
                .format(LocalDate.of(2024, 9, 1));
        System.out.println("viNumber=" + sampleNumber);
        System.out.println("viDate=" + sampleDate);
    }
}
~~~

**Why include two output sources?**

- **customDisplayName** demonstrates **SPI-controlled behavior** when adapter order chooses SPI and the display Locale matches.
- **viNumber / viDate** demonstrate runtime localized output (per the call's adapter/service); this sample uses **locale vi-VN**, which the demo `LocaleNameProvider` is not registered to alter.
- **displayTag** and **javaFeature** are diagnostic metadata, not localized content themselves.
- **descriptorVisible** verifies service registration, whereas **customDisplayName** verifies whether SPI selection actually took effect for the language name.
- **LocaleDataDemo** is structured for easy diffing; baseline captures should always record JDK vendor/version, adapter order, and locale.

### 6.5. Build/Run on Bash/Linux/macOS

From the **locale-spi-vs-data** directory:

~~~bash
mkdir -p build/META-INF/services

javac -encoding UTF-8 --release 17 -d build \
    src/demo/spi/DemoLocaleNameProvider.java \
    src/demo/app/LocaleDataDemo.java

cp resources/META-INF/services/java.util.spi.LocaleNameProvider \
   build/META-INF/services/

java -Djava.locale.providers=SPI,CLDR \
    -cp build demo.app.LocaleDataDemo

java -Djava.locale.providers=CLDR \
    -cp build demo.app.LocaleDataDemo
~~~

Launch **two independent `java` processes** rather than trying to mutate the system property after locale services initialize.

### 6.6. Build/Run on PowerShell

~~~powershell
New-Item -ItemType Directory -Force build/META-INF/services | Out-Null

javac -encoding UTF-8 --release 17 -d build src/demo/spi/DemoLocaleNameProvider.java src/demo/app/LocaleDataDemo.java

Copy-Item resources/META-INF/services/java.util.spi.LocaleNameProvider build/META-INF/services/

java "-Djava.locale.providers=SPI,CLDR" -cp build demo.app.LocaleDataDemo

java "-Djava.locale.providers=CLDR" -cp build demo.app.LocaleDataDemo
~~~

**Note:** In PowerShell, quote **-Djava.locale.providers=SPI,CLDR** so the launcher receives it intact. Service descriptor files must be packaged as **UTF-8 without BOM** cleanly in your build pipeline.

### 6.7. Observed Stdout on OpenJDK 24.0.2

With **SPI,CLDR**:

~~~text
descriptorVisible=true
adapterOrder=SPI,CLDR
customDisplayName=French from custom SPI
displayTag=qaa-QA
javaFeature=24
viNumber=1.234.567,89
viDate=1 tháng 9, 2024
~~~

With **CLDR-only**:

~~~text
descriptorVisible=true
adapterOrder=CLDR
customDisplayName=French
displayTag=qaa-QA
javaFeature=24
viNumber=1.234.567,89
viDate=1 tháng 9, 2024
~~~

**These two outputs are verified execution results on OpenJDK 24.0.2, not universal golden results across all JDKs 17–26 or all vendors.** Both Java files compiled with **--release 17** and ran successfully; the runs confirm:

- **descriptorVisible=true** in both processes.
- **customDisplayName=French from custom SPI** when SPI is prioritized.
- Under CLDR-only, output is **not** the custom phrase; on the tested JDK 24 build it is **French**.
- The `vi-VN` number/date pair on JDK 24 is an observed runtime snapshot, not frozen as permanent policy.

### 6.8. Interpreting the Results Properly

**Point 1:** `ServiceLoader` finds the provider in both runs. A **service descriptor** declares the code is present; it does not force the JDK to invoke that code for every lookup.

**Point 2:** The `adapterOrder` lines differ because two JVMs launched with different system properties. With SPI-first, language-name lookup uses the application's implementation. With CLDR-only, the JDK uses built-in default data instead of the custom-defined phrase.

**Point 3:** `viNumber` and `viDate` match across both modes on the same JDK 24 run here because the provider only implements **LocaleNameProvider** for display Locale `qaa-QA`, not number/date formatting for `vi-VN`. Do not generalize that every adapter mode yields identical number/date output.

**Point 4:** If you upgrade the JDK while keeping provider code unchanged, **the custom phrase** stays stable whenever the provider is selected; yet CLDR fallback for other names, localized numbers/dates, and runtime compatibility/selection itself still require testing.

## 7. When Does CLDR Data Differ Without Any API Change?

Consider two runtimes:

~~~text
JDK A + CLDR version A
        │
        ├── Locale.forLanguageTag("vi-VN")
        └── DateTimeFormatter.ofLocalizedDate(LONG).withLocale(vi-VN)
                │
                ▼
          Localized date string A

JDK B + CLDR version B
        │
        ├── Locale.forLanguageTag("vi-VN")
        └── DateTimeFormatter.ofLocalizedDate(LONG).withLocale(vi-VN)
                │
                ▼
          Localized date string B
~~~

Both invoke the same methods with the same arguments. If **string A differs from B**, inspect release notes, CLDR versions, JDK vendor data, adapter order, and formatter options. Do not jump to conclusions that the JDK broke method signatures or the `Locale` parser has a bug.

### 7.1. Examples of Observable Changes

A new locale release may:

- Change digit grouping separators per updated data.
- Add or revise a geographic region's name.
- Adjust month name forms in date-formatting contexts.
- Change localized currency spacing or symbols.
- Add abbreviated forms for compact number formatting.
- Alter time-zone name phrasing.
- Refine other patterns per localization standards/surveys.

These illustrate **types of possible changes**, not claims that all of those changes occurred for `vi-VN` in every JDK.

### 7.2. CLDR Does Not Cover Every Kind of Internationalization Data

A **tzdb** update can alter historical or upcoming daylight-saving transitions with no API or CLDR name change. A **Currency** update can reflect monetary policy changes. **CLDR** holds localized names and formatting data, not every source of temporal or monetary metadata.

In QA reports for JDK upgrades, list **exact versions and data sources** instead of writing a vague `"locale changed"`.

## 8. Planning Multi-JDK Testing

To evaluate an upgrade, go beyond unit tests that simply compile APIs. Run the **same JAR**, **same locales**, **same inputs**, and **same adapter configurations** across all supported JDK versions.

### 8.1. First Classify What the Application Controls

| Behavior | Responsible source | Appropriate assertion |
| --- | --- | --- |
| SPI provider class discovered | Service descriptor / module metadata | **Must succeed** if artifact is valid |
| SPI-first selects custom phrase for `qaa-QA` | App provider + JVM adapter order | **Exact equality** with custom phrase |
| Locale tag `vi-VN` | `Locale` identifier data | **Exact equality** for chosen tag |
| CLDR date/number output | Runtime/versioned locale data | **Versioned snapshot** or semantic property checks |
| Digital signatures / byte hashes | Protocol / data contract | **Byte-for-byte**, never normalize arbitrarily |
| Monetary amount before formatting | Business data | **Numeric exactness**; never use display strings as source of truth |
| Message text in app `ResourceBundle` | App-managed translation files | Exact per app version, while still checking formatting/locale |
| Time-zone transitions | tzdb / runtime | Test against timezone version and business expectations |

Do not turn every assertion into an exact snapshot, nor delete assertions whenever a mismatch occurs. Classify data ownership first, then pick the assertion style.

### 8.2. Metadata to Record in Test Reports

At minimum:

- JDK vendor and full version, e.g., from **java -version**.
- Runtime feature version from **Runtime.version().feature()**.
- OS and relevant locale/environment settings if the product relies on HOST/default-locale behavior.
- **java.locale.providers** set at startup, including when unset.
- Full requested Locale, including Unicode extensions.
- Formatter API, style, currency, zone, rounding/parse settings, input values, and test scope.
- CLDR version per the corresponding JDK documentation; do not guess the version from formatting output.
- Versions of application SPIs/providers, resource bundles, and dependencies.
- Distinction between SPI-managed output and outputs from CLDR, `java.time`, tzdb, or other data.

Capturing full metadata ensures accurate root-cause analysis when tests fail after a JDK upgrade.

### 8.3. Suggested Upgrade Test Matrix

| Test case | Old JDK | New JDK | Expectation |
| --- | --- | --- | --- |
| Classpath SPI descriptor | Loads | Loads | Provider discoverable |
| SPI-first custom `LocaleNameProvider` | Custom phrase | Custom phrase | Exact string if code/contract unchanged |
| CLDR-only `Locale` display language | Observed | Observed | May change; verify per policy |
| `vi-VN` decimal/grouping | Observed | Observed | Verify separators/semantic behavior |
| `vi-VN` localized date | Observed | Observed | Review style, calendar, pattern, readability |
| Currency display | Observed | Observed | Correct `Currency` code and locale style |
| Parsing a string emitted by older JDK | Succeeds | Must verify | May fail if grammar/pattern changed |
| `ResourceBundle` app-managed text | Per artifact | Per artifact | Exact if resources unchanged |
| Named-module SPI discovery | Loads | Loads | `provides`/service resolution valid |

In CI, maintain **a set of contract-stable assertions** alongside **a set of JDK-version-labeled snapshots**. When valid data updates occur, review diffs and update baselines deliberately rather than rubber-stamping every change solely because the JDK is newer.

## 9. Compile-Once, Run-Across-Runtimes Testing

The example compiles with:

~~~bash
javac --release 17 -d build \
    src/demo/spi/DemoLocaleNameProvider.java \
    src/demo/app/LocaleDataDemo.java
~~~

This constrains Java language/APIs to **Java 17 compatibility** where the compiler supports `--release`. A binary built targeting Java 17 runs on newer compatible JDKs, yet **it does not freeze the CLDR data of the JDK running it**.

To evaluate an upgrade, run the exact same compiled classes/JAR on installed target runtimes:

~~~bash
# Illustrative script snippet; run only when both JDK paths exist.
"$JDK_OLD/bin/java" -Djava.locale.providers=SPI,CLDR \
    -cp build demo.app.LocaleDataDemo > old-spi.txt

"$JDK_NEW/bin/java" -Djava.locale.providers=SPI,CLDR \
    -cp build demo.app.LocaleDataDemo > new-spi.txt

diff -u old-spi.txt new-spi.txt
~~~

**JDK_OLD/JDK_NEW** are environment variables set by the operator. These two commands were not executed as part of this article; actual verification compiled and ran on OpenJDK 24.0.2 only.

When diffing, **javaFeature** obviously differs across major JDK releases; strip diagnostic metadata lines from behavior comparisons for accurate assertions. Follow up with two **CLDR-only** runs to observe the non-SPI baseline.

### 9.1. Do Not Demand Byte-Identical Stdout Across Every JDK

If a golden test compares full stdout including **javaFeature** or localized dates, it can fail due to **flawed expectations** rather than a product regression. Adjust verification:

- **French from custom SPI** is app-defined output: keep an exact assertion when the provider is selected.
- **displayTag=qaa-QA** is checked as an identifier.
- **javaFeature** must match the active test runtime rather than a cross-environment constant.
- **viNumber/viDate** are checked against locale-data/version expectations or semantic requirements rather than assuming identical punctuation/whitespace forever.
- When older JDKs' formatted strings must remain readable, write **backward-compatibility parse tests**, since locale data changes can cause parsers to reject legacy strings.

### 9.2. A JDK Upgrade Can Change More Than CLDR Data

Program output can also change because of:

- Environment default locale or time zone.
- Different JVM vendor or build options.
- Application changes to **Locale.Category.FORMAT** or **Locale.Category.DISPLAY**.
- Different CLDR provider selection from **java.locale.providers** configuration.
- Updated tzdb/currency metadata.
- New/changed SPI provider versions or classloader resolution differences.
- Modified application `ResourceBundle`s or parent resource fallback.
- Upgraded third-party formatting libraries.

Therefore, seeing "JDK changed" warrants investigating further before concluding **CLDR changed**.

## 10. How to Diagnose Unexpected Output Changes

A practical triage sequence:

1. **Verify inputs/Locale:** inspect **Locale.toLanguageTag()**, extensions, and **Locale.getDefault(Category.FORMAT/DISPLAY)** if APIs rely on defaults.
2. **Verify runtime:** record **java -version**, full vendor/build, OS, and launcher flags.
3. **Check adapter order:** did the JVM launch with **-Djava.locale.providers=SPI,CLDR**, **CLDR**, or default?
4. **Check service registration:** does `ServiceLoader` find the SPI implementation? Did the artifact include **META-INF/services** or named-module `provides`?
5. **Confirm actual provider selection:** verify using an app-controlled sentinel rather than `ServiceLoader` alone.
6. **Compare formatting:** which method was called, style/format options, `Currency`, rounding, time zone, and format Locale?
7. **Look up CLDR version in JDK docs:** inspect deltas/release notes for localized text updates.
8. **Inspect non-CLDR data:** app `ResourceBundle`s, tzdb, currency metadata, and OS/host overrides.
9. **Test old and new runtimes with the exact same artifact:** separate code changes from runtime data changes.
10. **Assess business impact:** is this a valid UI update, or did it break parsers, exports, or unique keys?
11. **Decide policy:** accept and update baselines, or pin format/data in the application.
12. **Preserve regression tests:** cover at least the locales and outputs critical to your users.

### 10.1. Symptoms and Causes

| Symptom | Potentially involved mechanism | What to check |
| --- | --- | --- |
| `ServiceLoader` finds provider yet output ignores custom logic | Adapter order lacks `SPI` | `java.locale.providers` and requested `Locale` |
| Custom output disappears after deployment | Descriptor/JAR/module classpath differs | Service resources, packaging, module path |
| Same Locale produces different region name after JDK upgrade | CLDR names update | JDK/CLDR versions, locale, release notes |
| Number separators or currency spacing changed | CLDR / `NumberFormat` implementation | Formatter data and numeric semantics |
| Date parsing fails on older strings | Locale date/pattern data updated | Cross-version round-trip tests; explicit input grammar |
| `ResourceBundle` text changed | App localization files, fallback, or packaging | Resource content/version; do not blame CLDR by default |
| Time-zone name differs while UTC offset stays right | Localized names vs. actual tzdb rules | `ZoneId`/tzdb and display locale |
| Actual offset or instant differs | Time-zone rules/tzdb or business logic | tzdb data/version, `ZoneId`, timestamps |
| Linux and Windows differ | `HOST` adapter, defaults, fonts/encoding | JVM settings, host provider availability |
| Locale extension ignored | Provider lacks extension support | `isSupportedLocale` and provider methods |
| Snapshot test fails only on newer JDK | Exact golden assertion bound to runtime data | Versioned snapshots + contract assertions |
| Formatting stayed identical across JDK upgrade | That locale's data didn't change or shares semantics | Cannot conclude both JDKs share the same CLDR version |

## 11. What If the Product Requires Stable Output?

First clarify what level of **"stability"** is needed:

- Stability of **computed values** (numeric amounts, timestamps, currency codes).
- Stability of **user-facing display** under current internationalization conventions.
- **Byte-for-byte** stability for exports, hashes, signatures, signed reports, or wire protocols.

These three goals are not identical, and no single Java flag solves all three.

### 11.1. Separate Canonical Data from Formatted Display

For example, monetary amounts should be stored as **BigDecimal + Currency code**, not solely as strings like **1.234.567,89 ₫**. Instants should be stored as **Instant** or domain-appropriate temporal types alongside `ZoneId` if local rendering is needed; avoid storing only localized formatted date strings.

Storing canonical data lets you update user display formats during CLDR upgrades without losing underlying values. Storing only localized strings leaves parsers vulnerable to older locale data changes.

### 11.2. Choose Explicit Patterns/Symbols When Format Is a Protocol

When an integration protocol requires **yyyy-MM-dd** or ASCII dot decimal separators, use a **format with an explicit contract** rather than the user's localized style.

Example:

~~~java
// Illustrative snippet; requires corresponding imports.
String machineDate = LocalDate.of(2024, 9, 1)
        .format(DateTimeFormatter.ISO_LOCAL_DATE); // 2024-09-01
~~~

**ISO_LOCAL_DATE** is for machine-readable canonical dates, unlike localized dates for UIs. For numbers, use a protocol-defined serializer/formatter (such as `BigDecimal.toPlainString` where appropriate) instead of a locale-dependent `NumberFormat`.

An explicit pattern reduces dependence on CLDR **patterns**, yet **does not guarantee all localized symbols/text are immutable** if the pattern still emits month names, numerals, or symbols from locale data; byte-level guarantees require controlling symbols and encoding too.

### 11.3. Manage Translations and Custom Formats at the Application Layer

For product-owned copy, use `ResourceBundle` or a dedicated localization system to version strings. For proprietary formats, store explicit symbols/patterns in application-versioned resources.

This lets CI compare app-managed artifacts deterministically. However, maintaining custom data shifts responsibility for linguistic updates, Unicode/locale testing, and policy synchronization onto your team.

### 11.4. When Should You Use Locale SPI?

Use SPI when you want **standard JDK locale-sensitive factories** to pick a custom implementation for a set of Locales. If you only need a custom formatter at one call site, constructing an explicit formatter directly is simpler and carries lower application-wide blast radius.

SPI is not a way to "lock all JDK data": it overrides only the services/Locales the provider genuinely supports and wins in adapter lookup. Other services or unsupported Locales continue using CLDR.

### 11.5. Pinning the Runtime: Useful, Not a Permanent Cure-All

Bundling a specific JDK build with your application reduces runtime variance and keeps CLDR data uniform within the current deployment. Yet when upgrading for security patches or newer JDKs, data can still change. **Never delay security updates just to preserve a localization snapshot**; if byte-level stability is mandatory, enforce explicit formats at system boundaries.

## 12. Pitfalls When Mixing SPIs with Versioned Data

### 12.1. A Custom Provider Does Not Override an Entire Locale

Implementing **LocaleNameProvider** for `qaa-QA` gives no default reason for **NumberFormat.getNumberInstance(vi-VN)** or **DateTimeFormatter** to change. Each service has its own lookup and scope.

Similarly, a **NumberFormatProvider** can override number/currency/percent factories for a Locale without affecting `DateFormat` or `Collator`.

### 12.2. Data Inside Your Provider Can Also Change

SPI is code you control, yet if your provider reads JSON, databases, configs, ICU/CLDR libraries, or updatable resources, your provider's own output changes whenever **provider data** updates. For reproducibility, version both code and data.

### 12.3. Provider Discovery Is Not Provider Selection

**ServiceLoader.load(...)** shows an implementation exists. **java.locale.providers** determines adapter priority at runtime when selecting a locale service; the provider must also advertise appropriate Locales and satisfy its contract.

A test asserting only **providerFound == true** is insufficient. The sample test also asserts **customDisplayName** matches under SPI-first and does not match under CLDR-only.

### 12.4. Do Not Assume HOST Is Always Present

The `HOST` data provider exists only on supported implementations/platforms and reflects partial OS settings. Including **HOST** in adapter order does not guarantee identical results across OSes. For deterministic server applications, evaluate carefully whether `HOST` belongs at all.

### 12.5. Do Not Implicitly Default Locales to the Environment

Many parameterless overloads use the JVM's default locale, which varies across users, regions, and host configs. Pass **Locale** explicitly in critical business logic to eliminate a source of variance.

### 12.6. Never Use Localized Strings as Protocol Keys

Strings like **"1 tháng 9, 2024"**, **"1.234.567,89"**, or translated region names belong in UIs, not as **canonical protocol representations**. Use ISO formats, numeric types, currency codes, and identifier contracts for long-lived serialization and parsing.

### 12.7. Avoid Removed APIs to Preserve Legacy Output

Modern JDKs no longer contain legacy `JRE`/`COMPAT` locale data providers. Migrate to CLDR, explicit formats, or well-defined modern SPIs. Solutions relying on JDK internals or removed flags increase maintenance cost and create a false sense of compatibility.

## 13. Hands-On Upgrade Behavior Exercises

### Exercise 1 — Verify the SPI Source

Run the program from Section 6 with:

~~~bash
java -Djava.locale.providers=SPI,CLDR -cp build demo.app.LocaleDataDemo
java -Djava.locale.providers=CLDR -cp build demo.app.LocaleDataDemo
~~~

Explain why **descriptorVisible=true** in both runs while **customDisplayName** contains the custom phrase only when SPI takes priority.

### Exercise 2 — Change Application Provider Data

Change **French from custom SPI** to another demo phrase in the provider, recompile, and run SPI-first. The output changes while JDK/CLDR remain unchanged: this is an **application provider change**, not CLDR data evolution.

### Exercise 3 — Try Another Locale

Switch the display Locale from **qaa-QA** to a Locale the provider does not advertise and observe runtime fallback. Refactor **getAvailableLocales/isSupportedLocale** for an expanded requirement rather than claiming support for every Locale indiscriminately.

### Exercise 4 — Observe CLDR Data Across Versions

If two valid JDK installations are available, run the same Java 17-compiled bytecode on both runtimes. Compare **viNumber**, **viDate**, and localized names. If they differ, check CLDR versions and related settings. If they match, do not assume the two JDKs share the exact same CLDR version.

### Exercise 5 — Parser Backward Compatibility

Take a date string formatted by an older JDK's localized formatter and attempt to parse it on a newer JDK with the corresponding locale/style. Write tests covering separator, pattern, or name changes. If this is long-lived machine data, redesign it around ISO format instead of localized text.

### Exercise 6 — Identifiers with Unicode Extensions

Create a Locale with a Unicode extension such as **vi-VN-u-nu-latn**. Check the provider's support/extension policy and compare with plain `vi-VN`. Distinguish whether lookup reports support from whether the method honors the extension.

### Exercise 7 — Package as a JAR or Named Module

Package the service descriptor into a JAR and verify its path. For a named module, use **provides java.util.spi.LocaleNameProvider with ...** in `module-info.java`. Verify via service discovery and output.

### Exercise 8 — Responsible Snapshot Testing

Design two test groups:

- **Exact:** SPI custom phrases, ISO protocol dates, canonical numeric values.
- **Version-aware:** localized dates/numbers/currencies/names from CLDR.

Record the JDK version and adapter order for each test result. When diffs occur, classify them as valid updates or actual regressions.

## 14. Checklist Before Upgrading JDKs or Adding Locale SPI

- [ ] Identify whether each localized output comes from **CLDR**, **SPI**, **HOST**, application bundles, or another source.
- [ ] Do not confuse a **stable Locale tag** with **immutable CLDR data**.
- [ ] Read release notes and CLDR version for the target JDK.
- [ ] Run tests on the JDK versions your product supports using the exact same artifact/inputs when comparing.
- [ ] Test both **formatting** and **parsing legacy data** if localized strings are persisted.
- [ ] If using SPI, verify descriptor/`provides`, classloader/module path, and Locale coverage.
- [ ] Verify **java.locale.providers** at startup rather than mutating the property after service initialization.
- [ ] Do not treat `ServiceLoader` discovery as sufficient proof of selection.
- [ ] Test custom SPI behavior using application-controlled sentinel values.
- [ ] Do not hard-code CLDR display strings as cross-JDK contracts unless required by business rules.
- [ ] Separate localized UI text from canonical persisted/protocol values.
- [ ] Where byte-for-byte output is needed, control patterns, symbols, encoding, and versioned data.
- [ ] Do not depend on `JRE`/`COMPAT` legacy data adapters removed in newer JDKs.
- [ ] Do not confuse tzdb time-zone rules with CLDR localized time-zone names.
- [ ] Assess impact on users, exports, business calculations, and security boundaries.
- [ ] Ensure thorough testing for Vietnamese locale **vi-VN**, Unicode punctuation/spacing, currencies, and dates/times per product needs.

## Conclusion

**Locale SPI is an extension mechanism involving Java implementations, service discovery, and adapter selection. CLDR is the runtime's locale data source, which can update across JDK releases.** They intersect at localization factories and APIs, yet they are **not the same thing**.

When adding an SPI, verify **both that the provider is discovered and that it is selected**. When upgrading a JDK, verify **CLDR data/version and actual formatting**, without equating a symbol/name/pattern shift to a Java API change. If a product needs deterministic output, manage canonical data and explicit format/data policies; when tracking modern internationalization standards, accept reviewed, responsibly tested updates.

**Currently Supported Official Documentation (verified at time of writing):**

- [LocaleServiceProvider — Java SE 26, SPI/CLDR/HOST, selection order, and CLDR version table](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html)
- [Locale — Java SE 26, Locale model and version-dependent data across JDK releases](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html)
- [LocaleNameProvider — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleNameProvider.html)
- [NumberFormat — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html)
- [ServiceLoader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html)
- [DateTimeFormatter — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Oracle JDK 26 Migration Guide — locale data changes and removal of JRE/COMPAT](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html)
- [JDK 26 Release Notes — CLDR 48 upgrade and localized format differences](https://www.oracle.com/java/technologies/javase/26all-relnotes.html)