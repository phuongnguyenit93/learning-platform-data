# Supported Locales and Fallback Selection in Java Locale SPI

## 1. Why "Supporting a Locale" Is More Than Having a Locale Object

Java uses `java.util.Locale` to represent language, region, script, variant, and Unicode extensions. However, **being able to construct a `Locale` does not mean every i18n service in the JDK has dedicated data for that locale**.

For example:

~~~java
Locale requested = Locale.forLanguageTag("qaa-QA");
NumberFormat formatter = NumberFormat.getNumberInstance(requested);
~~~

This is a Java snippet importing `java.util.Locale` and `java.text.NumberFormat`. `Locale.forLanguageTag(...)` merely builds an object holding subtags. `NumberFormat.getNumberInstance(...)` must then **choose an appropriate data source/implementation**: CLDR data shipped with the JDK, a locale-sensitive service provider installed via SPI, or a fallback mechanism when specialized data is absent.

The **Locale SPI** topic answers these questions:

- Which locales does a `LocaleServiceProvider` **advertise** via `getAvailableLocales()`?
- When Java calls `isSupportedLocale(...)`, how are locales with differing extensions, scripts, or regions evaluated?
- In what order does the JDK choose between **SPI**, **CLDR**, and **HOST**?
- What happens when the requested locale has no exact provider match—does it fall back to a less specific locale or root?
- When multiple users have distinct locales, is calling `Locale.setDefault(...)` the right way to select a provider?
- How do you package a provider on the classpath or module path, and verify the provider is actually selected?
- What is the difference between **Locale SPI fallback** and **ResourceBundle fallback**?

This lesson prioritizes **Java 17+ and current Java SE APIs**. The example includes complete Java source, service registration file, compile/run commands, and outputs tested on JDK 24.

## 2. Three Layers to Distinguish

~~~text
Application
  |
  | requested Locale (e.g., qaa-QA)
  v
NumberFormat.getNumberInstance(requested)
  |
  +--> Service source selection via java.locale.providers
  |         |
  |         +--> SPI  : NumberFormatProvider packaged by the application
  |         +--> CLDR : built-in JDK i18n data
  |         +--> HOST : OS data, if supported by JDK/platform
  |
  +--> Support check across locale / candidate locales
  |         |
  |         +--> isSupportedLocale(...)
  |         +--> less specific candidate when needed
  |         +--> root when no specialized data exists
  |
  v
Actual NumberFormat
  |
  v
format(12.5)
~~~

This is a **conceptual diagram**. Internal mechanics may differ across services, while the core components are defined in the `LocaleServiceProvider` Javadoc.

| Concept | Meaning | Observable API |
| --- | --- | --- |
| **Requested locale** | Locale the application wants to use, possibly user-chosen | `Locale.forLanguageTag(...)` |
| **Provider's available locales** | Locales the provider declares it can handle | `provider.getAvailableLocales()` |
| **Supported locale** | Result of checking whether a provider supports the requested locale | `provider.isSupportedLocale(locale)` |
| **Provider preference** | Priority order of i18n data sources | `-Djava.locale.providers=...` |
| **Candidate locale** | Less specific locale tried when no exact support is found | Rules in `LocaleServiceProvider` and `ResourceBundle.Control` Javadocs |
| **JDK root fallback** | Minimal baseline data of the Java environment | `Locale.ROOT` |
| **Service loader discovery** | JVM sees the SPI implementation on classpath/module path | `ServiceLoader` / `META-INF/services` or `provides` |

**Core insight:** "the provider is present", "the provider advertises a locale", "the provider is configured with priority", and "the provider is actually selected for a given call" are **four distinct things**.

## 3. `LocaleServiceProvider` and Specialized SPIs

Standard superclass:

~~~java
package java.util.spi;

public abstract class LocaleServiceProvider {
    public abstract Locale[] getAvailableLocales();
    public boolean isSupportedLocale(Locale locale) { /* ... */ }
}
~~~

This is an **API signature outline for explanation**, not code permitted to be compiled to replace a JDK class. `LocaleServiceProvider` lives in `java.util.spi` and has subclasses serving specific i18n areas:

| SPI | Service it provides |
| --- | --- |
| `java.text.spi.NumberFormatProvider` | Number, integer, percent, currency, and compact number formatting |
| `java.text.spi.DateFormatProvider` | Date/time formatting for `java.text.DateFormat` |
| `java.text.spi.DecimalFormatSymbolsProvider` | Decimal, grouping, digit, and related symbols |
| `java.text.spi.DateFormatSymbolsProvider` | Month, weekday, and era symbols for `DateFormat` |
| `java.text.spi.CollatorProvider` | Language-sensitive string comparison/sorting |
| `java.text.spi.BreakIteratorProvider` | Character, word, sentence, and line boundary detection |
| `java.util.spi.LocaleNameProvider` | Display names for languages, regions, and variants |
| `java.util.spi.CurrencyNameProvider` | Currency names and symbols |
| `java.util.spi.TimeZoneNameProvider` | Display names for time zones |
| `java.util.spi.CalendarDataProvider` | Regional calendar data such as first day of week |
| `java.util.spi.CalendarNameProvider` | Names of `Calendar` fields |

**Each SPI is a separate service.** Writing a `NumberFormatProvider` for `qaa-QA` does not automatically supply data for `DateFormat`, `Collator`, or `Locale.getDisplayName()`. Applications must identify **which localized data category is needed** and test the corresponding factory method directly.

Modern Java note: `java.time.format.DateTimeFormatter` is the current date-time API, whereas `DateFormatProvider` above targets `java.text.DateFormat`. **Do not assume writing a `DateFormatProvider` customizes all `java.time` output.** If an application relies primarily on `java.time`, verify the locale data mechanisms specific to that API.

## 4. `getAvailableLocales()`: Declaring a Provider's Capabilities

Every concrete subclass of `LocaleServiceProvider` must provide:

~~~java
@Override
public Locale[] getAvailableLocales() {
    return new Locale[] {
            Locale.forLanguageTag("qaa-QA")
    };
}
~~~

This is a **snippet inside a provider implementation**, not a standalone `main`. `qaa-QA` is chosen as a **synthetic test locale** to avoid colliding with common locales already supported by CLDR.

Per the Javadoc contract:

- The returned array lists the locales for which **the provider can supply** i18n objects or names for the corresponding service.
- Do not include two `Locale`s in the array that differ only by extensions.
- Do not advertise a locale and then return results violating the specialized factory method's contract.
- If a provider supports multiple locales, it can return a multi-element array; write test coverage for **every advertised locale**.
- A provider's array **does not represent** all locales in the JVM. The JDK/CLDR and other providers may support many additional locales.

For example, if a provider advertises only `qaa-QA`, do not infer that it also advertises `qaa-QB` (same language, different region). Sharing a language does not make two locales **equal**.

### 4.1. "Available Locales" APIs Operate at Different Scopes

| API | Question it answers |
| --- | --- |
| `myProvider.getAvailableLocales()` | Which locales does **this implementation** declare support for? |
| `NumberFormat.getAvailableLocales()` | Which locales can the number-formatting service support given deployed and configured sources/providers? |
| `Locale.getAvailableLocales()` | Set of locales provided by the Java runtime and deployed locale providers in the environment |
| `Locale.availableLocales()` | Corresponding `Stream<Locale>` in modern Java |

The set returned by factory/service APIs is not **the list of locales your product has fully translated**. A JDK may know how to format numbers for hundreds of locales while the application only has UI translations for two languages.

Do not populate a product UI language selector from `NumberFormat.getAvailableLocales()` without filtering through **the list of locales your application actually supports**. The UI menu, product fallback policy, and provider capabilities belong to separate layers of responsibility.

### 4.2. `Locale` Contains Language, Script, Region, Variant, and Extensions

A few examples:

~~~java
Locale a = Locale.forLanguageTag("fr-CA"); 
Locale b = Locale.forLanguageTag("zh-Hant-TW");
Locale c = Locale.forLanguageTag("qaa-QA-u-nu-latn");
~~~

These are Java snippets usable inside a method with `import java.util.Locale`.

- `fr-CA`: French in Canada.
- `zh-Hant-TW`: Chinese, Traditional Han script, Taiwan region.
- `qaa-QA-u-nu-latn`: simulated locale with Unicode extension `nu` specifying numbering system `latn`.

A provider implementation may care about extensions **or ignore them**. Do not assume every variant sharing a language is supported by a provider.

## 5. `isSupportedLocale(Locale)`: How Are Extensions Checked?

`LocaleServiceProvider.isSupportedLocale(Locale)` has a default implementation:

- Compares the queried locale against the list from `getAvailableLocales()`.
- By default **ignores locale extensions during comparison**.
- Returns `true` if the locale, after stripping extensions, matches one advertised by the provider.
- Returns `false` if there is no match; passing `null` throws `NullPointerException`.

If a provider advertises `qaa-QA`:

| Queried locale | Default `isSupportedLocale` | Reason |
| --- | --- | --- |
| `qaa-QA` | `true` | Matches advertised locale |
| `qaa-QA-u-nu-latn` | `true` | Extension ignored in default comparison |
| `qaa-QB` | `false` | Different region, not advertised by provider |
| `qaa` | `false` | Language-only differs from exact locale in list |
| `fr-CA` | `false` | Not in the simulated provider set |

**This does not mean a provider ignores extensions in its data.** Default behavior only states that **the support check** ignores extensions. If a service must honor a Unicode extension (such as numbering system `nu`), the subclass can override `isSupportedLocale(...)` and support precisely the extensions the real implementation handles.

Intentional validation pattern:

~~~java
@Override
public boolean isSupportedLocale(Locale locale) {
    if (locale == null) {
        throw new NullPointerException("locale");
    }
    // Provider-specific rules for region, script, extensions...
    return super.isSupportedLocale(locale);
}
~~~

This is a **structural guidance snippet**; there is no need to override it like this if you want exact default behavior. In the complete example below, we **do not override it** and verify that `-u-nu-latn` does not break support.

### 5.1. When Calling a Factory, the Passed Locale Need Not Be the Matched Candidate

Per the Javadoc, if no service directly supports the requested locale, the JDK tries less specific candidate locales. **Even when support is found via a candidate**, the provider's specialized factory method receives **the original requested locale**, including extensions, rather than necessarily receiving the stripped candidate object.

Consequence: if a provider advertises support only for `fr` and the JDK invokes it to satisfy a `fr-CA` request through candidate `fr`, the implementation must be designed and tested for the factory receiving `fr-CA`. Never enforce a rigid "`locale` must exactly equal an element of `getAvailableLocales()`" rule if the API may be invoked via fallback.

With `-u-nu-*` extensions, if a provider promises support for multiple numbering systems, the factory must actually honor them or document an explicit fallback policy. Returning a `NumberFormat` with default Latin digits for every numbering system regardless of user intent may be inappropriate for an internationalized product.

## 6. Selection and Fallback Mechanism in Java Locale SPI

The `LocaleServiceProvider` Javadoc describes the process conceptually:

1. A locale-sensitive API (such as `NumberFormat.getNumberInstance(requested)`) starts with the requested locale.
2. The environment selects data sources/implementations according to the configured **locale data provider order**.
3. The JDK or corresponding `LocaleServiceProvider` is queried for support of the locale.
4. If no source/provider supports the locale directly, the JDK generates a **list of candidate locales** and tries progressively less specific levels.
5. Finally, locale-sensitive services must have baseline support at the **root locale** so the search terminates.

The candidate list uses an algorithm similar to the default rules of `ResourceBundle.Control.getCandidateLocales(...)`. For a simple locale, imagine:

~~~text
requested fr-CA
     |
     v
candidate fr-CA
     |
     v
candidate fr
     |
     v
root
~~~

However, when **scripts, regions, variants, or language-specific special cases** are involved, the candidate list can have more steps. Do not write your own algorithm that merely trims `-CA` off a locale string for all cases.

### 6.1. No Arbitrary Sibling-Locale Fallback

If a custom provider exists only for `qaa-QA`, requesting `qaa-QB` does not automatically jump sideways from `qaa-QB` to `qaa-QA`. Those locales are **sibling** regions at the same level, not a parent-child relationship.

In the example, with `-Djava.locale.providers=SPI,CLDR`:

~~~text
qaa-QA     -> custom SPI formatter
qaa-QA-u-nu-latn -> custom SPI formatter (extension ignored for support)
qaa-QB     -> no matching custom candidate; JDK/CLDR fallback
~~~

The final output for `qaa-QB` in the test environment is the plain numeric string `12.5`, without the `SPI:` prefix. This is an **observation from the JDK 24 demo**, not a guarantee that every CLDR version/locale/provider writes decimal and grouping characters identically.

### 6.2. A Parent-Locale Provider May Receive Child-Locale Requests

If a provider supports `fr`, a request for `fr-CA` can resolve through candidate `fr` under service lookup rules. In that case, the implementation should account for Canadian regional semantics and not assume the method argument always has `getCountry().isEmpty()`.

Still, **another factory path may already be satisfied by CLDR/HOST first**, depending on the data source order. Having a provider does not guarantee it will be invoked.

### 6.3. Name Providers Have an Extra Fallback Path

Subclasses that **supply names** (such as `LocaleNameProvider`, `CurrencyNameProvider`, `TimeZoneNameProvider`, `CalendarNameProvider`) are permitted to return `null` for a specific missing name even when the locale is marked supported. Lookup can then continue searching subsequent sources/candidates per specification.

This **differs** from providers that create formatting objects (such as `NumberFormatProvider`), where factory methods are expected to return a valid `NumberFormat` object rather than using `null` to mean "name unknown." Do not assume all SPI subclasses share the same missing-data rules.

## 7. `java.locale.providers`: Choosing SPI, CLDR, or HOST

For current JDKs, the Javadoc lists the primary locale data sources:

| Configuration name | Role |
| --- | --- |
| `SPI` | Application-deployed implementations of `LocaleServiceProvider` |
| `CLDR` | Standard data from the Unicode Consortium Common Locale Data Repository, bundled in the JDK |
| `HOST` | Locale settings from the operating system, when supported by the JDK/platform |

Current JDKs **default to CLDR**. If an application wants a custom SPI to be used, explicitly configure `SPI` via the **`java.locale.providers`** system property, e.g.:

~~~sh
java -Djava.locale.providers=SPI,CLDR -cp out demo.LocaleSpiDemo
~~~

Then:

1. Searches the **SPI** source first for the requested locale/service.
2. If SPI has no matching support, tries **CLDR**.
3. If needed, continues searching candidate locales per the algorithm and falls back to root when no specialized support exists.

Meanwhile:

~~~sh
java -Djava.locale.providers=CLDR -cp out demo.LocaleSpiDemo
~~~

configures CLDR only. The provider class may still be on the classpath and found by `ServiceLoader`, yet **JDK locale-sensitive factories will not automatically pick it just because the service file exists**. That is a useful negative test.

### 7.1. Why Must the Property Be Set on the Startup Command Line?

Per the `LocaleServiceProvider` Javadoc, the `java.locale.providers` order is **read and cached when the relevant classes initialize**. Therefore, set it via `-D...` on the **java launcher** or application JVM configuration.

Do not design code like this:

~~~java
System.setProperty("java.locale.providers", "SPI,CLDR");
NumberFormat format = NumberFormat.getNumberInstance(requested);
~~~

This is a **discouraged snippet**. If the locale subsystem already initialized before `setProperty` was called, the provider order may not change as expected. For unit/integration tests comparing multiple configurations, **launch a separate JVM for each configuration**, as in the two demo commands below.

### 7.2. `HOST` Depends on the OS and JDK Build

Not every JDK/platform exposes the same `HOST` dataset. On some platforms, `HOST` reflects OS user settings for number/date formatting, yet applications still need CLDR fallback or explicit source configuration.

**Do not use removed compatibility providers** such as `COMPAT`/`JRE` as a foundation in modern Java documentation. On newer JDKs, CLDR is the default; if testing differences across a JDK upgrade, inspect the actual CLDR version in your target deployment.

### 7.3. Provider Configuration Is Not the Product's Language Policy

`java.locale.providers=SPI,CLDR` governs **i18n data source ordering**; it **does not choose each user's locale**. A product still must resolve separately:

- Which locale did the user request?
- Which locales are officially supported by the UI/backend?
- Should a fallback preference apply when a request is outside the supported list?
- Do numbers, dates/times, and display names use the same locale?
- If both SPI and CLDR handle a locale, which provider wins per configuration and product semantics?

Never use a global JVM setting as a substitute for per-request negotiation and validation.

## 8. Registering a Provider Properly

### 8.1. Classpath: `META-INF/services`

For a custom `NumberFormatProvider`:

~~~text
locale-spi-demo/
├── src/
│   └── demo/
│       ├── DemoNumberProvider.java
│       └── LocaleSpiDemo.java
└── out/
    ├── demo/
    │   ├── DemoNumberProvider.class
    │   └── LocaleSpiDemo.class
    └── META-INF/
        └── services/
            └── java.text.spi.NumberFormatProvider
~~~

The file **`out/META-INF/services/java.text.spi.NumberFormatProvider`** contains a single line:

~~~text
demo.DemoNumberProvider
~~~

Rules:

- The filename is the **fully qualified name of the service class**, here `java.text.spi.NumberFormatProvider`.
- The content is the **fully qualified name of the provider implementation**, here `demo.DemoNumberProvider`.
- The service descriptor file uses UTF-8 encoding.
- The concrete provider must be a class instantiable via service loading; e.g., having a default public constructor when no other constructor is declared.
- Both the descriptor file and the implementation class must be **equally visible to the system class loader**, not placed in an arbitrary path outside the classpath.
- When packaging into a JAR, preserve the `META-INF/services/...` paths alongside `demo/DemoNumberProvider.class`.

**Do not put a service file in `src/demo` with an arbitrary name and expect Java to find it automatically.** Services are discovered via `META-INF/services/<service-FQN>` or via `provides` in a named module.

### 8.2. Named Module: `provides`

When packaging a **provider** as a named module, declare:

~~~java
module demo.locale.provider {
    provides java.text.spi.NumberFormatProvider
            with demo.DemoNumberProvider;
}
~~~

This is an **illustrative `module-info.java` snippet for an alternative packaging style**, not part of the classpath example tested in Section 10. To run in module mode, move sources/outputs to a module path layout, compile the modules, ensure the provider module is resolved into the module graph, and configure `java.locale.providers` with `SPI`.

You do not need both `META-INF/services` and `provides` for the same provider; choose the mechanism matching your deployment model. The classpath demo intentionally uses the descriptor file for easy practice with `javac --release 17`.

## 9. Practical Provider Design and Quality Requirements

The demo provider uses a simulated locale `qaa-QA` for easily recognizable output. `getNumberInstance` returns a `DecimalFormat` with prefix `SPI:`, allowing direct distinction between custom provider formatters and CLDR formatters.

The abstract methods of `NumberFormatProvider` are:

~~~java
NumberFormat getNumberInstance(Locale locale);
NumberFormat getIntegerInstance(Locale locale);
NumberFormat getCurrencyInstance(Locale locale);
NumberFormat getPercentInstance(Locale locale);
~~~

This is an **API signature summary**, not a complete Java class. In the example, we implement all four methods so the class can be instantiated.

Several principles:

1. Each call returns **a new formatter object**, rather than sharing a single mutable `DecimalFormat` across threads. Many `NumberFormat` classes are not thread-safe when modified concurrently by multiple threads.
2. Use `DecimalFormatSymbols.getInstance(Locale.ROOT)` to obtain symbols for **test fixture values**, avoiding host-locale interference when only marking output. This is not a production technique for replacing native symbols.
3. `getIntegerInstance` must match integer formatting semantics, including rounding and parse-integer-only; the demo sets `RoundingMode.HALF_EVEN` and `setParseIntegerOnly(true)`.
4. `getPercentInstance` should scale ratios per `DecimalFormat` rules with a `%` sign. The demo uses a percent pattern prefixed with `SPI-PCT:`.
5. `getCurrencyInstance` in a real product must use proper currency symbols, fraction digits, locales, and currencies. The demo uses a synthetic label `SPI-CUR:` **solely to identify the provider**, not representing proper currency formatting for Qatar or any market.
6. `getCompactNumberInstance(...)` exists on `NumberFormatProvider`; the default implementation may throw `UnsupportedOperationException`. If a product requires compact number formatting for a new locale, override and test it separately. The example does not invoke the compact method.

A provider that advertises `qaa-QA` yet implements only `getNumberInstance` while returning `null` or broken formats from the other three creates an unreliable SPI. Limit advertised locales to those where the implementation genuinely meets its contract.

## 10. Runnable Java 17+ Example: Custom NumberFormatProvider and Fallback

This exercise consists of **two Java files + one service descriptor file**. It requires no external libraries, no JDK source edits, and no OS registry or system locale changes.

The output demonstrates:

- The provider advertises `qaa-QA`.
- `isSupportedLocale` accepts the exact locale and its extension per default implementation; it rejects the sibling region.
- `ServiceLoader` finds the provider descriptor regardless of whether the JDK selects that provider.
- `NumberFormat.getAvailableLocales()` reflects the provider's locale when `SPI` is in `java.locale.providers`.
- With `SPI,CLDR`: the custom formatter is used for `qaa-QA` and its Unicode extension variant.
- With `CLDR`: even though the service descriptor still loads, `NumberFormat` uses CLDR/root instead of the custom provider.
- With `qaa-QB`: the provider supports only `qaa-QA`, so requests for another region do not "jump sideways" to the simulated formatter.

### 10.1. Provider: `src/demo/DemoNumberProvider.java`

~~~java
package demo;

import java.math.RoundingMode;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.NumberFormat;
import java.text.spi.NumberFormatProvider;
import java.util.Locale;

public final class DemoNumberProvider extends NumberFormatProvider {
    private static final Locale DEMO = Locale.forLanguageTag("qaa-QA");

    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[] {DEMO};
    }

    private static DecimalFormat create(String pattern) {
        return new DecimalFormat(pattern,
                DecimalFormatSymbols.getInstance(Locale.ROOT));
    }

    @Override
    public NumberFormat getNumberInstance(Locale locale) {
        return create("'SPI:'0.00");
    }

    @Override
    public NumberFormat getIntegerInstance(Locale locale) {
        DecimalFormat format = create("'SPI-INT:'0");
        format.setRoundingMode(RoundingMode.HALF_EVEN);
        format.setParseIntegerOnly(true);
        return format;
    }

    @Override
    public NumberFormat getCurrencyInstance(Locale locale) {
        return create("'SPI-CUR:'0.00");
    }

    @Override
    public NumberFormat getPercentInstance(Locale locale) {
        return create("'SPI-PCT:'0%");
    }
}
~~~

**How to read it:**

- `getAvailableLocales()` advertises only `qaa-QA`; it does not advertise `qaa-QB` or all locales with language `qaa`.
- `LocaleServiceProvider.isSupportedLocale(...)` ignores extensions by default. The program tests this behavior rather than merely describing it.
- `create("'SPI:'0.00")` constructs a new `DecimalFormat` carrying an unmistakable marker; `12.5` formats as `SPI:12.50`.
- No constructor is explicitly declared, so the compiler generates a public default constructor matching the public class; `ServiceLoader` can instantiate the provider.
- The example is deliberately minimal: methods do not inspect the `locale` argument to vary output by region. A production provider must handle advertised locales/extensions per real i18n needs rather than printing a fixed marker.
- All four branches (number/integer/currency/percent) are implemented to make the provider a valid concrete class; the exercise calls only **number**.

### 10.2. Client: `src/demo/LocaleSpiDemo.java`

~~~java
package demo;

import java.text.NumberFormat;
import java.text.spi.NumberFormatProvider;
import java.util.Arrays;
import java.util.Locale;
import java.util.ServiceLoader;

public final class LocaleSpiDemo {
    public static void main(String[] args) {
        Locale exact = Locale.forLanguageTag("qaa-QA");
        Locale withExtension = Locale.forLanguageTag("qaa-QA-u-nu-latn");
        Locale unsupported = Locale.forLanguageTag("qaa-QB");

        DemoNumberProvider provider = new DemoNumberProvider();
        System.out.println("Provider locales: "
                + Arrays.toString(provider.getAvailableLocales()));
        System.out.println("Supports exact: "
                + provider.isSupportedLocale(exact));
        System.out.println("Supports with extension: "
                + provider.isSupportedLocale(withExtension));
        System.out.println("Supports other region: "
                + provider.isSupportedLocale(unsupported));

        boolean serviceFound = ServiceLoader.load(NumberFormatProvider.class)
                .stream().anyMatch(p -> p.type() == DemoNumberProvider.class);
        System.out.println("Service file found: " + serviceFound);

        boolean advertised = Arrays.stream(NumberFormat.getAvailableLocales())
                .anyMatch(exact::equals);
        System.out.println("NumberFormat advertises locale: " + advertised);
        System.out.println("Exact: "
                + NumberFormat.getNumberInstance(exact).format(12.5));
        System.out.println("With extension: "
                + NumberFormat.getNumberInstance(withExtension).format(12.5));
        System.out.println("Other region: "
                + NumberFormat.getNumberInstance(unsupported).format(12.5));
    }
}
~~~

**Testing notes:**

- `ServiceLoader.load(NumberFormatProvider.class).stream()` proves the class and descriptor are discoverable. It **does not prove `NumberFormat` actually selects SPI**.
- `NumberFormat.getAvailableLocales()` shows the locales advertised by the `NumberFormat` service in the active mode.
- `getNumberInstance(...)` is the **end-to-end** check showing which data source is actually selected.
- All three locales are created via `Locale.forLanguageTag`; that does not imply all three have dedicated providers.
- `NumberFormat` has no standard method equivalent to `ResourceBundle.getLocale()` to inspect the selected bundle locale. The example uses a marker in the output to observe the provider; production applications should rely on dedicated tests/telemetry rather than inferring everything solely from display strings.

### 10.3. Service Descriptor File

Placed at **`out/META-INF/services/java.text.spi.NumberFormatProvider`**:

~~~text
demo.DemoNumberProvider
~~~

The file contains only the class name—**no** quotes, Java comments, or module names. With Maven/Gradle, descriptor files typically live in `src/main/resources/META-INF/services/java.text.spi.NumberFormatProvider` and get packaged into the JAR. A plain `javac` example puts it straight into `out` for simplicity.

### 10.4. Compile and Run Commands

Create the directory from the project root:

~~~sh
mkdir -p out/META-INF/services
~~~

On Windows PowerShell, create the directory with:

~~~powershell
New-Item -ItemType Directory -Force out/META-INF/services | Out-Null
~~~

Create the descriptor file with the exact content shown (UTF-8 encoding in an editor) and then run:

~~~sh
javac --release 17 -d out src/demo/DemoNumberProvider.java src/demo/LocaleSpiDemo.java
java -Djava.locale.providers=SPI,CLDR -cp out demo.LocaleSpiDemo
java -Djava.locale.providers=CLDR -cp out demo.LocaleSpiDemo
~~~

On Windows, Linux, and macOS, the syntax above is equivalent because `-cp` uses **a single path** `out`. When a classpath has multiple entries, separators differ by OS; do not blindly join paths with `:` on Windows.

**Run each configuration in a separate JVM.** Do not try calling `System.setProperty("java.locale.providers", ...)` between two factory calls in the same process, because the provider order may already have been cached by the JDK during subsystem startup.

### 10.5. Exact Output with `SPI,CLDR`

Compiled with `javac --release 17` and run on JDK 24 in the test environment:

~~~text
Provider locales: [qaa_QA]
Supports exact: true
Supports with extension: true
Supports other region: false
Service file found: true
NumberFormat advertises locale: true
Exact: SPI:12.50
With extension: SPI:12.50
Other region: 12.5
~~~

Explanation:

1. `[qaa_QA]` is `Locale.toString()` for the custom locale in the array; its BCP 47 input tag is `qaa-QA`.
2. `Supports with extension: true` confirms the default `isSupportedLocale` implementation ignores `-u-nu-latn` when matching support.
3. `Supports other region: false` indicates `qaa-QB` is not in the advertised set.
4. `Service file found: true` proves the descriptor and implementation loaded via `ServiceLoader`.
5. `NumberFormat advertises locale: true` shows the `NumberFormat` service included the SPI locale in its advertised locales when SPI was enabled.
6. The two lines beginning with `SPI:` prove the provider was chosen for the custom locale.
7. `Other region: 12.5` shows the JDK used a fallback data source instead of the sibling `qaa-QA` formatter.

### 10.6. Exact Output with `CLDR`

Run in a **separate JVM** with `-Djava.locale.providers=CLDR`:

~~~text
Provider locales: [qaa_QA]
Supports exact: true
Supports with extension: true
Supports other region: false
Service file found: true
NumberFormat advertises locale: false
Exact: 12.5
With extension: 12.5
Other region: 12.5
~~~

What stays the same:

- The provider code can still be instantiated directly via `new DemoNumberProvider()`.
- `getAvailableLocales`/`isSupportedLocale` on the direct provider object return the same results as before.
- The `META-INF/services` file is still seen by `ServiceLoader`.

What changes:

- `NumberFormat` **does not include the custom locale among locales offered by this CLDR-only mode**.
- None of the three factory calls use the `SPI:` marker; the JDK falls back to an available formatter.

**This is the most important test to avoid "registered provider that is never actually used."** Passing `ServiceLoader` checks is not enough; you must test the JDK i18n APIs themselves and the `java.locale.providers` setting.

### 10.7. Do Not Treat the Fixture's Decimal Output as a Universal Contract

For real locales, `NumberFormat.format(12.5)` depends on CLDR data, provider order, numeral system, patterns, region, and JDK version. The `12.5` string in the non-SPI branch is a **verified result for this fixture on JDK 24**, not guaranteed across every OS/JDK/provider.

For cross-version test stability, assert **meaningful invariants** such as the custom provider being invoked with its marker, parse/format behavior matching the contract, and fallback not routing sibling locales to the provider; avoid asserting that CLDR separators never change across upgrades.

## 11. Application-Layer Fallback Selection

Locale SPI fallback belongs to the **Java environment**; many applications also need a product-level policy. For example, a backend supports UIs in `vi-VN`, `en-US`, and `fr-FR`, whereas the JDK supports number formatting for far more locales.

A sound flow:

~~~text
User preference / HTTP Accept-Language
                  |
                  v
       Parse and validate Locale
                  |
                  v
   Select from app-supported locales
                  |
                  +--> Exact locale available? choose it
                  |
                  +--> Matching language available? per product policy
                  |
                  +--> Otherwise? use product default
                  |
                  v
    chosen Locale per request
                  |
          +-------+--------+
          |                |
          v                v
 NumberFormat/JDK SPI   ResourceBundle UI
          |                |
          v                v
  numbers/dates/names    message text
~~~

Keep these distinct:

- **User preference**: the language/script/region requested by the user.
- **Supported product locales**: locales actually supported by the UI/business services.
- **Supported SPI locales**: locales advertised by a provider implementation.
- **JDK available locales**: locale data available in the runtime/configuration.
- **Product fallback**: e.g., preferring `fr-CA → fr-FR → en-US`, a business decision not automatically derived from `LocaleServiceProvider`.

Never build a product's language menu directly from `NumberFormat.getAvailableLocales()`. Having an app UI in Vietnamese and English while CLDR knows how to format numbers for Japanese **does not mean the app has a Japanese UI**.

### 11.1. Do Not Use `Locale.setDefault()` to Select Per-Request Locales

`Locale.setDefault(locale)` mutates the **JVM-wide** default, affecting other threads and components. On multi-user web servers, avoid changing the default locale per request; pass the locale explicitly to formatters, resource lookups, and business functions.

~~~java
Locale userLocale = Locale.forLanguageTag("vi-VN");
NumberFormat formatter = NumberFormat.getNumberInstance(userLocale);
~~~

This is an illustrative snippet inside a method. It **does not** alter the JVM's `Locale.getDefault()`, while still allowing the JDK to perform selection/fallback for the requested locale.

### 11.2. Do Not Use `java.locale.providers` to Select a User's Language

This property controls the **i18n data source order**, not a `Locale` value such as `fr-CA`. It does not replace a supported-locales list or resolve HTTP `Accept-Language`. Typically the property is configured **at JVM launch**, whereas each request's locale is chosen **inside the application**.

## 12. Comparing Locale SPI with `ResourceBundle`

Both mechanisms use `Locale` but have distinct scopes.

| Aspect | Locale SPI (e.g., `NumberFormatProvider`) | `ResourceBundle` |
| --- | --- | --- |
| Purpose | Adds data/implementations for **JDK locale-sensitive services** | Loads application messages/resources by locale |
| Registration | `META-INF/services` or JPMS `provides` | `Messages*.properties` family, class bundle, or module provider |
| Support list | `getAvailableLocales()`, `isSupportedLocale(...)` | Bundles actually located |
| Source order | `java.locale.providers=SPI,CLDR,...` | Bundle/parent lookup rules, classpath/module/control |
| Fallback | Candidate locales, root, and ordered sources/providers | Candidate bundles, optional default-locale fallback, parent key lookup |
| Observability | Usually no `getLocale()` on formatter objects | `ResourceBundle.getLocale()` |
| Missing key/data | Depends on service; name providers may return `null` | `getString(key)` walks parent; missing everywhere throws `MissingResourceException` |
| Testing | Real factories + provider registration + JVM config | `getBundle` + `getLocale` + `getString` + bundle fixtures |

Do not confuse `ResourceBundle.Control.getNoFallbackControl(...)` with `LocaleServiceProvider.isSupportedLocale(...)`. `ResourceBundle.Control` is **not** how you configure `NumberFormat`, `Collator`, or `LocaleNameProvider`.

For instance, the `NumberFormatProvider` in this lesson **does not change the contents of `Messages_fr_CA.properties`**, and creating a Vietnamese bundle **does not make `NumberFormat` automatically use a new provider's number rules**.

## 13. Testing Fallback and Actual Provider Selection

### 13.1. Minimum Test Suite

| Scenario | Expected outcome / assertion |
| --- | --- |
| Descriptor wrong or omitted from artifact | `ServiceLoader` does not find the expected implementation |
| Provider class cannot be instantiated | Clear service configuration or classloading error; test fails cleanly |
| `getAvailableLocales()` | Contains only locales genuinely supported by the provider, no duplicates differing only by extension |
| `isSupportedLocale(exact)` | `true` for `qaa-QA` in demo |
| `isSupportedLocale(withExtension)` | `true` per default extension-ignoring policy |
| `isSupportedLocale(sibling)` | `false` for `qaa-QB` |
| Property `SPI,CLDR` | `NumberFormat` factory picks `SPI:` marker for custom locale |
| Property `CLDR` | Factory does not pick `SPI:` marker |
| Unsupported locale | Valid fallback instead of jumping sideways to a sibling locale |
| Other APIs for same locale | `DateFormat`/`Collator` do not gain custom implementations just because `NumberFormatProvider` exists |
| Changing provider priority | Results verified in separate JVMs for each configuration |
| Runtime upgrade | Golden tests verify formatting/fallback semantics rather than immutable CLDR text |

### 13.2. Separate Unit Tests and Integration Tests

**Unit test calling the provider directly:**

~~~java
DemoNumberProvider provider = new DemoNumberProvider();
if (!provider.isSupportedLocale(Locale.forLanguageTag("qaa-QA"))) {
    throw new AssertionError("Locale not advertised");
}
~~~

This is a snippet inside a method requiring the project's classes/imports. It tests provider logic but **does not** ensure the system JDK has enabled SPI.

**Integration test for the locale service factory:**

~~~java
String actual = NumberFormat
        .getNumberInstance(Locale.forLanguageTag("qaa-QA"))
        .format(12.5);
if (!actual.startsWith("SPI:")) {
    throw new AssertionError("Custom provider was not selected");
}
~~~

This is also a snippet inside a method and **is only expected to PASS in a JVM launched with `-Djava.locale.providers=SPI,CLDR` and a valid descriptor**. Do not include this assertion in a `CLDR` run; negative `CLDR` tests should verify the custom provider is not chosen.

**Packaging test:** inspect the built JAR artifact to verify it contains `META-INF/services/java.text.spi.NumberFormatProvider` alongside the provider class, or `module-info.class` with the proper `provides`. This is a separate layer from running directly out of a source tree in an IDE.

### 13.3. Avoid Depending on CLDR Data That Changes Across Versions

The JDK draws locale data from CLDR; the CLDR version changes when the JDK is upgraded. Therefore:

- Do not hard-code decimal separators, grouping separators, currency names, or date patterns for **every** locale across all JDKs.
- For SPI functional tests, use a custom marker from your provider to prove selection.
- For product i18n tests, test on the exact runtime deployed in production and update golden outputs deliberately after reviewing CLDR changes.
- When fixed machine-readable output is required, do not use user-facing locale formats as a wire protocol; pick an explicit serialization/formatter specification.

## 14. Common Mistakes

### 14.1. "I created a Locale, so Java definitely has localization data for it"

False. `Locale.forLanguageTag(...)` constructs a locale descriptor object. Actual support depends on the **service type**, data source, and provider configuration.

**Fix:** check `getAvailableLocales()` on the relevant service and test factory output for the locales you need to support.

### 14.2. "ServiceLoader found the implementation, so the JDK will definitely use it"

False. `ServiceLoader` can find a provider even when `java.locale.providers=CLDR`. The demo explicitly verified this scenario.

**Fix:** verify launcher properties, the service descriptor, and `NumberFormat.getNumberInstance(...)` output inside a fresh JVM.

### 14.3. "`getAvailableLocales()` returns `qaa-QA`, so every `qaa-*` region is supported"

False. `qaa-QB` is a different region and does not gain support automatically. Candidate search may match a **parent locale** if advertised by a provider, but never hops across **sibling regions**.

**Fix:** advertise exact locales, configure `isSupportedLocale` sensibly, and test candidate fallback.

### 14.4. "Locale extensions will always cause the provider to reject the locale"

Not true under the default implementation. `isSupportedLocale` **ignores extensions** by default. However, a real provider must decide whether those extensions need to be honored functionally.

**Fix:** for numbering system, calendar, or other extension-aware cases, override `isSupportedLocale` and implement the extension's semantics in the factory.

### 14.5. "We can switch provider order between requests using `System.setProperty`"

Unreliable. The property is read and cached when the subsystem initializes. Switching provider configurations per request is not a stable supported mechanism.

**Fix:** pass `-Djava.locale.providers=...` on the launcher, pick per-request `Locale`s in application logic, and use separate JVMs when testing different provider orders.

### 14.6. "The JVM's default locale is the product's fallback language"

Not necessarily. Locale SPI fallback generally follows candidate/root and provider ordering; business requirements may dictate a UI fallback from `vi-VN` to `en-US` via different rules.

**Fix:** implement dedicated product locale negotiation, pass locales explicitly, and do not depend on the host default locale.

### 14.7. "One provider will automatically handle all i18n APIs"

False. `NumberFormatProvider`, `CollatorProvider`, `DateFormatProvider`, etc. are distinct SPIs. Support in one service does not imply support in another.

**Fix:** inventory the locale-sensitive APIs your application calls, choose the corresponding providers, and test each API.

### 14.8. "A provider can return a shared singleton formatter for all threads"

Risky. Many `NumberFormat` implementations are mutable and unsafe to share when configuration changes or formatting/parsing occur concurrently.

**Fix:** return a new instance per factory call or use an immutable/truly thread-safe design per contract; avoid sharing uncontrolled mutable `DecimalFormat` instances.

### 14.9. "We can rely on the old `COMPAT` provider to prevent CLDR differences"

Inappropriate for modern Java: legacy compatibility locale data has been removed in newer JDKs. Do not write new guidance depending on legacy providers.

**Fix:** use `CLDR`, `SPI`, or `HOST` where available, and validate rules against the deployed runtime.

## 15. Deploying in Production Applications

A practical workflow:

1. **Identify the data needing customization:** number formatting, region names, calendars, word segmentation, or collation, and select the matching SPI subclass.
2. **Define supported locales:** the set of locales for which the provider commits to accurate data, including scripts/regions/extensions as appropriate.
3. **Package the provider:** use a UTF-8 service descriptor on the classpath or `provides` in a named module, and verify the built artifact.
4. **Set provider order on the launcher:** `SPI,CLDR` if custom providers take precedence, adding `HOST` only if specifically required and supported on the platform.
5. **Select locale per user:** derive from validated preferences/requests; never call `Locale.setDefault` per request.
6. **Verify candidate fallback with tests:** inspect what happens for missing regions, language-only locales, Unicode extensions, and root.
7. **Ensure thread safety and performance:** return valid formatter objects and avoid shared mutable global state across calls.
8. **Run unit + integration + packaging tests:** check not just provider methods directly, but factory selection in a real configured JVM.
9. **Monitor JDK/CLDR upgrades:** test product-significant locales and review formatting, currency, and display-name changes.

### 15.1. Specify Behavior Explicitly When a Locale Is Unsupported

For user-facing numbers, falling back to a CLDR/root formatter is sensible in many cases. Yet if a feature requires formatting per legal rules of a specific region, **silent fallback may not be acceptable**.

In such cases, the application can check explicit support at the product layer before invoking the service:

~~~java
Set<Locale> supportedByProduct = Set.of(
        Locale.forLanguageTag("vi-VN"),
        Locale.forLanguageTag("en-US"));
if (!supportedByProduct.contains(requested)) {
    // Apply product fallback or report an unsupported locale.
}
~~~

This is a **snippet** requiring `import java.util.Set` and an existing `requested`; it is not a complete program with `main`. The `supportedByProduct` list is a **business rule**, not copied automatically from `NumberFormat.getAvailableLocales()`.

### 15.2. Do Not Rely on "Plausible-Looking" Output to Detect Fallback

An unsupported locale can still produce outputs like `1,234.5` or `12.5` via root fallback. Seeing a "readable" number does not mean the application picked the intended localization.

When a requirement demands a specialized provider, test provider selection explicitly. The demo uses the `SPI:` prefix to distinguish it; real implementations can use instrumentation or contract-specific tests without injecting markers into the UI.

## 16. Self-Check

**Question 1.** `Locale.forLanguageTag("qaa-QA")` runs without error. Does that confirm `NumberFormatProvider` supports it?

**Answer:** No. `Locale` objects are constructed independently of locale data. Check `provider.getAvailableLocales()`, `isSupportedLocale`, and the `NumberFormat.getNumberInstance(...)` factory in the active JVM configuration.

**Question 2.** A provider advertises `qaa-QA`; what does `isSupportedLocale("qaa-QA-u-nu-latn")` return by default?

**Answer:** `true`, because the default implementation strips locale extensions during the support check. That does not guarantee a real provider honors the numbering system extension; design explicitly if needed.

**Question 3.** A provider advertises `qaa-QA`, and the request is `qaa-QB`. Does it automatically fall back to `qaa-QA`?

**Answer:** No. The two regions are sibling branches. The JDK searches less specific candidates and matching i18n sources; in the JDK 24 fixture, calling `qaa-QB` uses the CLDR/root formatter without the `SPI:` marker.

**Question 4.** `ServiceLoader.load(NumberFormatProvider.class)` finds the provider, yet `NumberFormat.getNumberInstance(...)` does not apply custom formatting. What could cause this?

**Answer:** `java.locale.providers` may exclude `SPI`, or SPI is not prioritized for that locale/service. Also check supported locales, module visibility, and packaging.

**Question 5.** Why pass `-Djava.locale.providers=SPI,CLDR` at startup instead of calling `System.setProperty` after the app starts?

**Answer:** Provider order is read and cached by the JDK when the relevant classes initialize; mutating the property mid-runtime does not guarantee selection refreshes.

**Question 6.** Can `NumberFormat.getAvailableLocales()` serve as the product's language selection menu?

**Answer:** Not directly. It lists number-formatting support coverage, not whether your application has translated UI/messages for those locales. The product needs its own supported-locales list.

**Question 7.** Does a custom `NumberFormatProvider` make `Collator` or `ResourceBundle` adopt new rules automatically?

**Answer:** No. They are separate services with their own provider or resource lookup mechanisms. Each corresponding API must be configured and tested individually.

**Question 8.** A provider's `getAvailableLocales()` returns `fr`, and the call requests `fr-CA`. Will the specialized provider method always receive exact `fr` as its argument?

**Answer:** Do not assume so. Per Javadoc, lookup may find support at candidate `fr` yet invoke the factory method with **the original requested locale** (possibly including extensions); implementations must test and handle this sensibly.

**Question 9.** Should you enable the old `COMPAT` provider in modern JDKs to preserve legacy locale behavior?

**Answer:** No. That legacy path has been removed in modern JDKs. Evaluate differences against CLDR and build a dedicated SPI if there is a verified product need.

**Question 10.** Why do tests need two separate JVMs for `SPI,CLDR` and `CLDR`?

**Answer:** Because provider preferences can be cached at subsystem initialization. Two independent processes guarantee each configuration applies from startup and test results reflect the launcher property.

**Key Takeaway:** In **Locale SPI**, `getAvailableLocales()` is a provider's commitment; `isSupportedLocale(...)` checks support (ignoring extensions by default); the JDK selects locale data according to `SPI/CLDR/HOST` order and tries **candidate locales/root** when support is missing. Service discovery does not imply service selection. Enable `SPI` explicitly, test through real factories, and separate Java-level fallback from product locale policies.

### Official References (Current Java SE)

- [Oracle Java SE 26 — `LocaleServiceProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): supported/available locales, extensions, candidate fallback, provider order, deployment.
- [Oracle Java SE 26 — `NumberFormatProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/spi/NumberFormatProvider.html): factory methods, contracts, and compact number support.
- [Oracle Java SE 26 — `NumberFormat`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html): locale-sensitive number format factories.
- [Oracle Java SE 26 — `Locale`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): BCP 47, default locale, extensions, available locales.
- [Oracle Java SE 26 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): service descriptors and modular service loading.
- [Oracle — Supported Locales in JDK 26](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html): CLDR, SPI, HOST, and removal of legacy compatibility provider data.