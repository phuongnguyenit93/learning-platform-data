# Locale SPI: Registering Providers via the SPI Mechanism in Modern Java

## 1. Goal: Successful Registration Differs from Being Prioritized at Runtime

Java provides language/region-dependent APIs such as `Locale.getDisplayLanguage`, `NumberFormat`, `DateFormat`, `Collator`, and `BreakIterator`. The JDK ships with its own locale data, currently based mainly on the **Unicode Common Locale Data Repository (CLDR)**. When an application needs specialized language names, data for a new locale, or custom formatters, it can implement a **Locale Service Provider Interface (Locale SPI)**.

There are **two independent steps**:

1. **Registration/discovery:** the JDK can locate the application-supplied provider class via `META-INF/services` on the classpath or `provides ... with ...` in a JPMS module.
2. **Data source selection:** JDK locale APIs decide whether to prioritize **SPI** over **CLDR** or other sources. On modern JDKs, the default is `CLDR`; if a custom Locale SPI should take precedence, you generally need to configure it **before JVM startup**:

~~~bash
java -Djava.locale.providers=SPI,CLDR ...
~~~

**Common mistake:** Seeing `ServiceLoader.load(...)` find a provider does not mean `Locale.getDisplayLanguage(...)` will invoke it if the configuration still prioritizes CLDR. This lesson clearly separates **provider visible** from **provider used**.

Two current registration mechanisms in Java 17+:

- **JAR/classpath:** a `META-INF/services/<fully.qualified.ServiceType>` file containing the implementation class name.
- **JPMS/explicit named module:** `module-info.java` containing `provides <ServiceType> with <ImplementationType>;`, with the provider module resolved in the module graph.

This article uses a self-contained Java 17+ example verified against OpenJDK 24.0.2. It does not recommend obsolete packaging such as the Java Extension Mechanism or `JRE/COMPAT` locale data configurations that were removed in JDK 23.

## 2. Concepts That Must Not Be Equated

| Concept | Role in the application |
| --- | --- |
| `Locale` | Describes language, script, country/region, variant, and extensions |
| `LocaleServiceProvider` | Abstract superclass of concrete Locale SPIs; defines `getAvailableLocales` and `isSupportedLocale` |
| `LocaleNameProvider` | A concrete Locale SPI returning display names for languages/countries/variants/scripts |
| `java.text.spi.NumberFormatProvider` | Provider for locale-sensitive number formatters |
| **Implementation** | A concrete Java class, such as `demo.spi.QaaLocaleNameProvider` |
| **Service type** | The exact name the JDK searches for, such as `java.util.spi.LocaleNameProvider` |
| **Service descriptor** | File `META-INF/services/java.util.spi.LocaleNameProvider` inside a classpath JAR |
| `module-info.java` | Named-module registration via `provides java.util.spi.LocaleNameProvider with ...` |
| `ServiceLoader` | General API discovering providers by service type; useful for diagnosing discovery |
| `java.locale.providers` | Configures the lookup order of locale data sources for JDK locale-sensitive APIs |
| `CLDR` | Default locale data source of modern JDKs |
| `SPI` | Locale data source from providers implementing concrete Locale SPIs |

**You must register the exact service type.** For example, if a provider extends `LocaleNameProvider`, the filename is **not** `META-INF/services/java.util.spi.LocaleServiceProvider`. `LocaleServiceProvider` is the superclass, not the service queried by language-name APIs in this example.

Similarly, if you write a `java.text.spi.NumberFormatProvider`, the service file must be named `META-INF/services/java.text.spi.NumberFormatProvider`. These SPIs share the `ServiceLoader` syntax but have **different implementation contracts**.

### Distinguishing the Locale Being Named from the Display Locale

Method of `LocaleNameProvider`:

~~~java
String getDisplayLanguage(String languageCode, Locale locale)
~~~

- `languageCode` is **the language code whose name is requested**, e.g., `"qaa"`.
- `locale` is **the locale in which the user wants to view that name**, e.g., `en-US`.

When a provider supplies English names for code `qaa`, `getAvailableLocales()` must advertise the **display locale** `en-US`, not necessarily `qaa`. Mixing these up is a semantic bug that often causes a "registered" provider not to be called.

`qaa` is in the ISO 639 range reserved for **local/private use**; it is used here as easily distinguishable test data. Never expose such test names in a product's public language catalog.

## 3. Contract for Implementing `LocaleNameProvider`

`java.util.spi.LocaleNameProvider` is an abstract class extending `LocaleServiceProvider`. A minimal example requires:

1. A public concrete class, non-abstract, with a **public no-argument constructor** when using classpath service configuration.
2. `Locale[] getAvailableLocales()` listing the display locales supported by the provider.
3. `String getDisplayLanguage(String languageCode, Locale locale)` returning the appropriate name or `null` if unavailable.
4. `getDisplayCountry(...)` and `getDisplayVariant(...)` implemented because they are abstract methods.
5. Never arbitrarily return an incorrect name for all `languageCode` inputs: name provider methods are allowed to return `null` so the runtime can fall back.
6. When supporting script or Unicode extension display names, override the corresponding methods per current APIs; they have default implementations and are **optional** for a minimal example.

`LocaleServiceProvider.isSupportedLocale` by default checks `getAvailableLocales()` and normally ignores locale extensions. If extensions are part of your implementation's support criteria, override `isSupportedLocale` per contract and test both extension-supported and unsupported cases.

Do not return a list of every locale just so "the provider is always selected" when data exists for only a few locales. Over-advertising in `getAvailableLocales` while returning `null` from methods almost everywhere makes diagnostics harder and creates unnecessary fallback overhead.

## 4. Classpath Registration: `META-INF/services`

Suppose a project has the structure:

~~~text
locale-spi-demo/
├── src/
│   └── demo/
│       ├── spi/QaaLocaleNameProvider.java
│       └── app/LocaleSpiDemo.java
├── provider-classes/                      (created by build)
├── app-classes/                           (created by build)
└── locale-provider.jar                    (created by build)
~~~

After compilation and packaging, **inside `locale-provider.jar`** there must be at least:

~~~text
demo/spi/QaaLocaleNameProvider.class
META-INF/services/java.util.spi.LocaleNameProvider
~~~

Exact content of the service descriptor, one UTF-8 line:

~~~text
demo.spi.QaaLocaleNameProvider
~~~

`ServiceLoader` contract:

- The **filename** is the fully qualified name of the **service**, not the implementation.
- The contents consist of fully qualified names of **provider implementations**, one class per line.
- The descriptor is **UTF-8** encoded; blank lines, surrounding spaces/tabs, and `#` comments are allowed.
- Duplicate provider names are ignored per contract; do not try to engineer runtime priority by repeating the same name in a descriptor.
- The provider implementation must be loadable, compatible with the service type, and have an appropriate constructor; provider dependencies must also be accessible on the classpath/module path.
- The file must reside **inside the JAR** at the exact path `META-INF/services/...`, not sitting next to the JAR on disk.

With Maven/Gradle, the descriptor is normally placed in `src/main/resources/META-INF/services/java.util.spi.LocaleNameProvider` for build packaging. In the manual example below, the file is created **after compiling the provider**, followed by `jar`.

Do not use service descriptors like an Annotation Processor (`javax.annotation.processing.Processor`), `java.util.spi.ResourceBundleProvider`, or an arbitrary service name as a substitute for `LocaleNameProvider`.

## 5. Complete Java 17+ Program with Zero Third-Party Libraries

The example has two source files: a provider and an observing app. The app tests **two phenomena**: whether direct `ServiceLoader` sees the implementation, and whether `Locale.getDisplayLanguage` fetches data from CLDR or SPI.

### 5.1. `src/demo/spi/QaaLocaleNameProvider.java`

~~~java
package demo.spi;

import java.util.Locale;
import java.util.spi.LocaleNameProvider;

public final class QaaLocaleNameProvider extends LocaleNameProvider {
    private static final Locale DISPLAY = Locale.forLanguageTag("en-US");

    public QaaLocaleNameProvider() {}

    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[] { DISPLAY };
    }

    @Override
    public String getDisplayLanguage(String languageCode, Locale locale) {
        if ("qaa".equals(languageCode) && DISPLAY.equals(locale)) {
            return "Demo language QAA";
        }
        return null;
    }

    @Override
    public String getDisplayCountry(String countryCode, Locale locale) {
        return null;
    }

    @Override
    public String getDisplayVariant(String variant, Locale locale) {
        return null;
    }
}
~~~

**Explanation:**

- `DISPLAY` is locale `en-US`, used to display **language names in English**.
- `getAvailableLocales()` lists only the locale supported by the provider; it does not list `qaa` because `qaa` is the code being named.
- The provider returns the custom-defined name `Demo language QAA` for that single request, and `null` for everything else.
- The no-arg constructor is declared `public` for compatibility with classpath provider instantiation.
- `Locale.forLanguageTag("en-US")` works on Java 17 and avoids `new Locale(...)`, which is deprecated in newer Java releases.
- These methods may be invoked from multiple threads in an application; the demo is stateless, avoiding mutable state or I/O.

### 5.2. `src/demo/app/LocaleSpiDemo.java`

~~~java
package demo.app;

import java.util.Locale;
import java.util.ServiceLoader;
import java.util.spi.LocaleNameProvider;

public final class LocaleSpiDemo {
    public static void main(String[] args) {
        Locale display = Locale.forLanguageTag("en-US");
        Locale language = Locale.forLanguageTag("qaa");

        long providerCount = ServiceLoader.load(LocaleNameProvider.class)
                .stream()
                .filter(p -> p.type().getName()
                        .equals("demo.spi.QaaLocaleNameProvider"))
                .count();

        System.out.println("registered provider visible: " + (providerCount == 1));
        System.out.println("display name: " + language.getDisplayLanguage(display));
    }
}
~~~

`ServiceLoader.load(LocaleNameProvider.class)` performs standard service discovery. `stream().filter(...).count()` looks up the provider type by its known name; `ServiceLoader.Provider.type()` can be inspected without necessarily instantiating the provider. If the descriptor is invalid, service loading may throw `ServiceConfigurationError`.

The call `language.getDisplayLanguage(display)` tests the **actual locale API**. It may fetch data from CLDR or the provider depending on runtime preferences. Both checks must be observed separately; `registered provider visible: true` alone does not prove `java.locale.providers` is ordered as intended.

## 6. Building and Running on the Classpath: Verifying Two Cases

The following commands use **Bash/Linux/macOS** or a shell with equivalent POSIX utilities, executed in the `locale-spi-demo` directory containing the two files from Section 5.

### 6.1. Compile the Provider, Place the Service Descriptor, and Build the JAR

~~~bash
mkdir -p provider-classes/META-INF/services app-classes

javac --release 17 \
  -d provider-classes \
  src/demo/spi/QaaLocaleNameProvider.java

printf '%s\n' 'demo.spi.QaaLocaleNameProvider' \
  > provider-classes/META-INF/services/java.util.spi.LocaleNameProvider

jar --create --file locale-provider.jar -C provider-classes .

javac --release 17 \
  -d app-classes \
  src/demo/app/LocaleSpiDemo.java
~~~

**Why this order?** The provider class must exist and the descriptor must be copied into the right output directory before creating the JAR. `LocaleSpiDemo` does not need to import the provider implementation; the app compiles independently against standard APIs, adhering to the principle that service consumers do not depend on implementations.

You can inspect the JAR:

~~~bash
jar --list --file locale-provider.jar
~~~

Key entries that must be visible:

~~~text
demo/spi/QaaLocaleNameProvider.class
META-INF/services/java.util.spi.LocaleNameProvider
~~~

These are only the **two entries that must be present**, not the full stdout of listing the JAR; manifest and directory entries will also appear.

### 6.2. Default CLDR: Provider Still Visible to ServiceLoader

~~~bash
java -cp app-classes:locale-provider.jar demo.app.LocaleSpiDemo
~~~

Stdout **verified on OpenJDK 24.0.2**:

~~~text
registered provider visible: true
display name: qaa
~~~

On this JDK, `ServiceLoader` sees the provider because the JAR and descriptor are valid. However, `Locale.getDisplayLanguage` still uses default CLDR in the test; the unknown name falls back to the code `qaa`. Do not mistake the `qaa` output for a "registration failure."

### 6.3. Enable `SPI,CLDR`: Locale API Selects the Custom Provider

~~~bash
java -Djava.locale.providers=SPI,CLDR \
  -cp app-classes:locale-provider.jar \
  demo.app.LocaleSpiDemo
~~~

Stdout **verified on OpenJDK 24.0.2**:

~~~text
registered provider visible: true
display name: Demo language QAA
~~~

Now `SPI` is prioritized before `CLDR`. The provider supplies a name for `qaa` in `en-US`, so the result comes from our implementation. If the provider had no value or returned `null`, the runtime could fall back to CLDR or another candidate locale/provider per API rules.

Classpath delimiters differ by operating system. For example, in **PowerShell/Windows**, as a single-line command:

~~~powershell
java '-Djava.locale.providers=SPI,CLDR' -cp 'app-classes;locale-provider.jar' demo.app.LocaleSpiDemo
~~~

On Windows, `;` is the classpath separator; Linux/macOS uses `:`. `-Djava.locale.providers` must appear as a **JVM option before the main class name**, not as an argument passed to `main(String[])`.

**Scope of expected output:** All three runs were executed on JDK 24.0.2 with `--release 17`. The CLDR fallback value without a custom provider may differ on another JDK/CLDR version; `Demo language QAA` is the marker produced by our demo provider.

## 7. JPMS: Registering via `provides ... with ...`

With the Java Platform Module System (Java 9+), a provider in an **explicit named module** does not need a classpath service descriptor file. Instead, declare the service in `module-info.java`.

Create `module-src/demo.locale.spi/module-info.java`:

~~~java
module demo.locale.spi {
    provides java.util.spi.LocaleNameProvider
            with demo.spi.QaaLocaleNameProvider;
}
~~~

This is a **complete module descriptor** for the provider example. `java.base` is read implicitly, so `requires java.base` is unnecessary. The implementation package `demo.spi` does not need to be `exports`-ed merely for `ServiceLoader` to instantiate it via `provides`.

File layout:

~~~text
module-src/
└── demo.locale.spi/
    ├── module-info.java
    └── demo/spi/QaaLocaleNameProvider.java
~~~

Copy the **exact provider contents** from Section 5.1 into the module source tree and build:

~~~bash
mkdir -p module-src/demo.locale.spi/demo/spi module-classes
cp src/demo/spi/QaaLocaleNameProvider.java \
  module-src/demo.locale.spi/demo/spi/QaaLocaleNameProvider.java

javac --release 17 \
  -d module-classes \
  module-src/demo.locale.spi/module-info.java \
  module-src/demo.locale.spi/demo/spi/QaaLocaleNameProvider.java

jar --create --file locale-provider-module.jar -C module-classes .
~~~

Run the application `demo.app.LocaleSpiDemo` **on the classpath**, the provider **on the module path**, and resolve the provider module:

~~~bash
java -Djava.locale.providers=SPI,CLDR \
  --module-path locale-provider-module.jar \
  --add-modules demo.locale.spi \
  -cp app-classes \
  demo.app.LocaleSpiDemo
~~~

Stdout **verified on OpenJDK 24.0.2**:

~~~text
registered provider visible: true
display name: Demo language QAA
~~~

### Why Add `--add-modules`?

Placing a JAR on `--module-path` does not by itself guarantee the provider module is **resolved into the module graph** for this test. `--add-modules demo.locale.spi` forces resolution of that module. A full modular application can resolve it through appropriate module/service binding mechanisms; the key requirement is that **the provider module must be present in the runtime graph**.

If the application is also a **named module** and directly calls `ServiceLoader.load(LocaleNameProvider.class)`, the consumer's descriptor requires `uses`:

~~~java
module demo.locale.app {
    uses java.util.spi.LocaleNameProvider;
}
~~~

This is an **illustrative consumer module descriptor snippet**, separate from the provider's `module-info.java`. `uses` declares that the module **consumes a service**; `provides ... with ...` declares that the module **supplies a provider**. If the service type belongs to another module, the consumer must also have module readability to it; here `LocaleNameProvider` resides in `java.base`.

**Note:** A named module does not have to export its provider implementation package. `ServiceLoader` can instantiate the provider via `provides` without allowing the consumer to import that class directly.

## 8. The `java.locale.providers` Policy in Java 17+

The `LocaleServiceProvider` Javadoc defines a property controlling the **order of locale data sources**:

~~~text
java.locale.providers=SPI,CLDR
~~~

| Value | Purpose |
| --- | --- |
| `SPI` | Application-installed Locale Service Provider implementations |
| `CLDR` | Unicode CLDR data bundled with the JDK |
| `HOST` | Operating system locale configuration when supported by the JDK/platform |
| Property unset | Defaults to `CLDR` in current JDKs |

`SPI,CLDR` tries SPI first; `CLDR,SPI` tries CLDR first for services/locales that have CLDR data. Do not treat ordering inside a service descriptor as a substitute for this property: the descriptor governs **whether a provider is discovered**, whereas the property governs **which source gets asked first**.

### Must Be Configured at JVM Startup

The JDK reads and caches the locale provider order when the subsystem initializes. Use:

~~~bash
java -Djava.locale.providers=SPI,CLDR -cp app-classes:locale-provider.jar demo.app.LocaleSpiDemo
~~~

Do not rely on calling:

~~~java
System.setProperty("java.locale.providers", "SPI,CLDR");
~~~

**after the program is already running** expecting the runtime to reinitialize the locale provider pool. The system property may already have been read and cached, so late updates are **not guaranteed to take effect**. To compare behavior between two policies, launch **two separate JVM processes**.

### JDK 23+ Removed Legacy Locale Data

JDK 23 removed `JRE`/`COMPAT` locale data. Do not use `-Djava.locale.providers=JRE,SPI` as a modern way to obtain JDK 8-era data. If a system previously depended on legacy formatting, re-test under CLDR and, where genuinely required, write an explicit formatter/policy or a controlled SPI provider.

CLDR data changes across JDK versions; outputs such as language names, number symbols, and date/month formats can differ after an upgrade. For systems requiring stable output, write test vectors aligned with your runtime/locale policy rather than blindly comparing full formatted strings across versions.

## 9. Concrete Locale SPIs and Service Filenames

| Concrete SPI | Data/capability provided | Registration file on classpath |
| --- | --- | --- |
| `java.util.spi.LocaleNameProvider` | Localized language/country/script/variant names | `META-INF/services/java.util.spi.LocaleNameProvider` |
| `java.util.spi.CurrencyNameProvider` | Currency names or symbols | `META-INF/services/java.util.spi.CurrencyNameProvider` |
| `java.util.spi.TimeZoneNameProvider` | Localized time-zone names | `META-INF/services/java.util.spi.TimeZoneNameProvider` |
| `java.text.spi.NumberFormatProvider` | Locale-specific `NumberFormat` instances | `META-INF/services/java.text.spi.NumberFormatProvider` |
| `java.text.spi.DateFormatProvider` | Locale-specific `DateFormat` instances | `META-INF/services/java.text.spi.DateFormatProvider` |
| `java.text.spi.DecimalFormatSymbolsProvider` | Decimal formatting symbols | `META-INF/services/java.text.spi.DecimalFormatSymbolsProvider` |
| `java.text.spi.DateFormatSymbolsProvider` | Date/time formatting symbols | `META-INF/services/java.text.spi.DateFormatSymbolsProvider` |
| `java.text.spi.CollatorProvider` | Locale-sensitive string comparison/sorting | `META-INF/services/java.text.spi.CollatorProvider` |
| `java.text.spi.BreakIteratorProvider` | Locale-sensitive word/sentence segmentation | `META-INF/services/java.text.spi.BreakIteratorProvider` |

`NumberFormatProvider`, `DateFormatProvider`, `CollatorProvider`, and other subclasses have **different abstract methods**; you cannot copy `LocaleNameProvider` code, swap the class name, and expect it to compile. Consult the specific Javadoc when implementing each one.

### `ResourceBundleProvider` Is Not a Locale SPI

`java.util.spi.ResourceBundleProvider` is an SPI for resource bundle services, particularly useful in JPMS. It is **not a subclass of `LocaleServiceProvider`**. Registering a `ResourceBundleProvider` follows module/provider rules specific to resource bundles and is **not** activated simply by setting `java.locale.providers` to `SPI,CLDR`.

Likewise, an annotation processor uses `javax.annotation.processing.Processor`. All of them may use `ServiceLoader` or module `provides`, yet each service has its **own consumer and activation contract**.

## 10. Distinguishing Direct `ServiceLoader` from the Locale API

### Test A: Is the Provider Visible?

~~~java
long providerCount = ServiceLoader.load(LocaleNameProvider.class)
        .stream()
        .filter(p -> p.type().getName()
                .equals("demo.spi.QaaLocaleNameProvider"))
        .count();
System.out.println("registered provider visible: " + (providerCount == 1));
~~~

This snippet is part of the full app. Returning `true` means the provider type is discoverable by the caller's service loader. If custom output still does not appear when calling `Locale.getDisplayLanguage`, do not jump to the conclusion that the descriptor is invalid.

**ClassLoader note:** The `LocaleServiceProvider` documentation requires locale providers to be visible to the **system class loader**. `ServiceLoader.load(service, customChildLoader)` can locate a provider inside an application-created child loader, which does not mean JDK locale factories automatically search arbitrary child loaders. Do not treat service lookup through a custom loader as proof that the provider is integrated into the locale subsystem.

### Test B: Does the Locale API Select the Provider?

~~~java
Locale display = Locale.forLanguageTag("en-US");
Locale language = Locale.forLanguageTag("qaa");
System.out.println(language.getDisplayLanguage(display));
~~~

This is an illustrative snippet. When running the example JAR properly with `SPI,CLDR`, the custom name is `Demo language QAA`. If Test A is `true` yet Test B still prints `qaa` or another CLDR result, check:

1. Is `-Djava.locale.providers=SPI,CLDR` placed **before the main class** at JVM launch?
2. Does `getAvailableLocales` contain the **display locale `en-US`**, rather than mistakenly containing the language code `qaa`?
3. Does `getDisplayLanguage("qaa", en-US)` return a non-`null` custom string?
4. Is the provider actually on a system-loader-visible classpath or resolved module path?
5. Is another provider or CLDR taking precedence under a different policy?
6. Is the app calling the API corresponding to `LocaleNameProvider` rather than a different SPI service?
7. Do the JDK/CLDR version, locale extensions, or fallback policy differ from test assumptions?

When a provider returns `null` for a name, fallback is **valid behavior**. A Locale SPI provider does not need to supply names for every code in existence.

### `ServiceLoader.reload()` Is Not a Global Locale Reload

`ServiceLoader.reload()` clears the provider cache of **that specific `ServiceLoader` instance** you hold. It does not force the JDK to re-read `java.locale.providers`, does not change CLDR/SPI ordering after initialization, and does not refresh JVM-wide locale service caches. Never build hot deployment assuming `reload()` suffices.

## 11. Following the Right Lifecycle in Production Systems

### Classpath and Module Boundaries

Provider JARs must be visible where the JDK looks at startup. If you use custom plugins with child `ClassLoader`s and swap JARs between requests, do not assume JDK locale factories will switch providers dynamically. In many systems, **changing locale providers is a process-level configuration change**, because provider preferences are read/cached and data may be cached at runtime.

If a product must serve different names or locale data per tenant per request, use an **application-managed per-tenant abstraction** or appropriately scoped `ResourceBundle`s instead of treating `java.locale.providers` as a dynamic per-request router.

### Common Failure Cases

| Error | Cause | Resolution |
| --- | --- | --- |
| Provider not found | Missing descriptor, wrong path, or wrong service name | Check `jar --list` and filename inside `META-INF/services` |
| `ServiceConfigurationError` | Provider class cannot be loaded, missing dependency, bad constructor, or incompatible service type | Check implementation + dependencies and error details |
| `ServiceLoader` finds provider but output stays CLDR | Default is `CLDR` only | Pass `SPI,CLDR` at JVM startup |
| SPI enabled but no custom value | Display locale absent from `getAvailableLocales` or method returns `null` | Check language code and display locale |
| Module built yet service still invisible | Forgot `provides` or module not resolved | Check `module-info.java`, `--module-path`, `--add-modules` |
| Named consumer fails calling `ServiceLoader` | Missing `uses` declaration | Add `uses <service>;` to consumer module descriptor |
| Putting only classpath descriptor in explicit module | Not following required JPMS model | Use `provides ... with ...` |
| Updating property in `main` has no effect | JDK already cached provider preference | Set `-Djava.locale.providers` before startup; test in a new JVM |
| Running on JDK 23+ with `COMPAT/JRE` | Legacy providers removed | Rely on current CLDR/SPI/HOST |
| Keeping only one locale in tests | Misses fallback bugs and provider differences | Test inputs with/without custom values and multiple display locales |
| JDK upgrade produces different names | CLDR data changed | Pin toolchain when needed; run compatibility tests |
| Mixing `Locale.getDefault()` into tests | Tests non-reproducible across machines | Pass `Locale.forLanguageTag` explicitly |

### Security and Safety

A locale provider is **Java code executing inside the JVM process**, not a harmless static data file. A seemingly read-only call for a language name can trigger provider instantiation and execute provider methods. Therefore:

- Accept provider JARs/modules and dependencies only from trusted sources; verify versions and artifact provenance.
- Minimize side effects, network/file I/O, and blocking operations inside provider methods, as they can run on critical request paths.
- Keep providers stateless or thread-safe if multiple threads access locale services concurrently.
- Do not assume a separate `ClassLoader` creates a security sandbox restricting file, network, or process permissions.
- Establish policies for locale codes, display locales, supported extensions, fallback, and output formatting, and test across supported toolchains.
- Never log secrets or untrusted external inputs.
- For business number and date formatting, manage time zones, rounding, parsing policies, and CLDR versions separately; proper provider registration **does not by itself guarantee correctness** in every context.

## 12. Pre-Release Checklist

1. Select the exact **concrete service type** such as `LocaleNameProvider` or `NumberFormatProvider`; never accidentally register the `LocaleServiceProvider` superclass.
2. Provider class is public concrete, has a public no-arg constructor for classpath usage, and implements all abstract methods.
3. `getAvailableLocales()` reflects actually supported **display locales**; missing names return `null` for fallback.
4. Classpath JAR contains `META-INF/services/<service>` in UTF-8 with the exact implementation name.
5. Explicit named modules use `provides ... with ...` accurately and are present in the resolved runtime module graph.
6. Application named modules use direct `ServiceLoader` only with the corresponding `uses` declaration.
7. JVM launches with the desired provider order, typically `-Djava.locale.providers=SPI,CLDR`.
8. No late `System.setProperty` calls attempting to alter a cached order.
9. Verify **service discovery** and **actual Locale API output** with two separate assertions.
10. Test provider `null` returns, unsupported locales, and CLDR fallback cases.
11. Test supported JDK/platform versions, accounting for CLDR data differences and the removal of `COMPAT` in JDK 23.
12. Have a restart/rollback plan when updating providers; do not treat `ServiceLoader.reload` as a global reset.
13. Audit dependency security and runtime permissions of provider Java code.

## 13. Self-Check Questions

1. **What is the SPI filename for `QaaLocaleNameProvider`?** `META-INF/services/java.util.spi.LocaleNameProvider`.
2. **Does the service descriptor hold the service name or implementation name?** The filename is the service; the file content is the implementation name.
3. **With only the JAR on the classpath, does the Locale API use SPI first?** No; CLDR is the default, so you must configure the order to prioritize SPI.
4. **What two locale roles appear in `getDisplayLanguage("qaa", en-US)`?** `qaa` is the language to be named; `en-US` is the display locale.
5. **Why can `ServiceLoader` report true while the display name remains `qaa`?** Discovery succeeded, but the API did not choose SPI as its data source.
6. **If a provider has no name for a code, what should it return?** `null` to allow fallback.
7. **How do you register it in a JPMS named module?** `provides java.util.spi.LocaleNameProvider with demo.spi.QaaLocaleNameProvider;`.
8. **What does a consumer module calling `ServiceLoader` directly need?** `uses` for that service.
9. **How does `--module-path` differ from `--add-modules`?** The former provides module candidates; the latter requires resolving the named module.
10. **Is `exports demo.spi;` needed in the provider module just for `ServiceLoader` to load it?** No.
11. **Why is `System.setProperty("java.locale.providers", ...)` at runtime unreliable?** The order may already have been read and cached by the JDK.
12. **Do JDK 23+ releases still support the legacy `COMPAT` locale provider?** No.
13. **Does `ServiceLoader.reload()` change the global locale runtime preference?** No.
14. **Does `ResourceBundleProvider` share the `java.locale.providers` preference mechanism with `LocaleNameProvider`?** No; it is a separate service with its own contract.

## 14. Applicable Official API Documentation

- [Java SE 25 — LocaleServiceProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): classpath/module packaging, `getAvailableLocales`, and `SPI/CLDR/HOST` ordering.
- [Java SE 25 — LocaleNameProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/spi/LocaleNameProvider.html): display language, country, variant, script, and fallback.
- [Java SE 25 — ServiceLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html): service descriptors, `uses/provides`, provider loading, and `reload`.
- [Java SE 25 — Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): `forLanguageTag` and display-name APIs.
- [Java SE 25 — java.text.spi](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/spi/package-summary.html): locale-sensitive formatter, `Collator`, and `BreakIterator` providers.
- [Java SE 25 — java.util.spi](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/spi/package-summary.html): locale service interfaces and distinction from `ResourceBundleProvider`.
- [Oracle JDK 23 Release Notes — Removal of Legacy Locale Data](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): `JRE/COMPAT` removed.
- [JEP 252 — Use CLDR Locale Data by Default](https://openjdk.org/jeps/252): transition to CLDR and compatibility notes.

**Conclusion:** **Registration** makes a provider discoverable; **`java.locale.providers`** determines data source priority; **each SPI method's contract and `getAvailableLocales()`** determine whether the provider has data for a request. Test both classpath and JPMS, compare direct `ServiceLoader` results against real Locale API outputs, and avoid removed legacy locale configurations.