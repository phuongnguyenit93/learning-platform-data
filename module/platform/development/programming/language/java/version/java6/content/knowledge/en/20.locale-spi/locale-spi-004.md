# LocaleNameProvider and Display Names for Languages and Countries

## 1. Why Does LocaleNameProvider Exist?

A multilingual application may store locale codes in BCP 47 format, such as `vi-VN`, `fr-FR`, or `en-US`. Yet when displaying a list of languages or countries to users, the application usually wants human-readable names rather than raw codes.

~~~text
Target locale:   fr-FR
Language code:   fr
Region code:     FR

Displayed in English (en-US):
    language -> French
    country  -> France

Displayed in French (fr-FR):
    language -> français
    country  -> France
~~~

`java.util.Locale` already provides `getDisplayLanguage(Locale)`, `getDisplayCountry(Locale)`, `getDisplayScript(Locale)`, and `getDisplayVariant(Locale)` for this purpose. Java generally sources locale name data from **CLDR (Common Locale Data Repository)**.

However, a product sometimes needs **custom display names**, for instance:

- Language/region names from a domain-specific dictionary.
- A test code or internal code that is structurally valid, yet lacks a display name in standard locale data.
- Region or variant names tailored specifically for a product interface.
- Supplying additional data for display locales not yet sufficiently supported by the JDK.
- Adjusting how an application labels languages/regions while continuing to use standard `Locale.getDisplay...` APIs.

Java provides **`java.util.spi.LocaleNameProvider`** (a subclass of `java.util.spi.LocaleServiceProvider`) so you can supply display names for languages, countries/regions, variants, scripts, and certain Unicode locale extensions.

**Key takeaway of this lesson:** this is an **SPI for display names of locale codes**, not a mechanism for translating general sentences or UI buttons; it does not replace `ResourceBundle`. The `LocaleNameProvider` API has existed since Java 6 and **remains applicable in Java SE 26**. The main examples use JDK 17+ to avoid obsolete concepts or configurations.

## 2. Two Locale Objects Serving Different Roles

Consider:

~~~java
Locale target = Locale.forLanguageTag("fr-FR");
Locale displayLocale = Locale.forLanguageTag("en-US");

String name = target.getDisplayLanguage(displayLocale);
~~~

This is an **excerpt**, assuming `import java.util.Locale;`.

- `target` is **the locale being described**. It has language code `fr` and region code `FR`.
- `displayLocale` is **the language/locale in which the reader wants to see the display name**—here `en-US`.
- `name` is normally `"French"` per the JDK's English data, though localized name data may vary across JDK/CLDR versions or due to custom SPIs.

In `LocaleNameProvider`:

~~~java
String getDisplayLanguage(String languageCode, Locale locale)
String getDisplayCountry(String countryCode, Locale locale)
~~~

`languageCode` and `countryCode` are the codes **to be named**; the `locale` parameter is **the locale used to render the name**.

For example, if a caller asks for the English name of a Vietnamese code:

~~~text
languageCode="vi"  -> display name, e.g., "Vietnamese"
locale=en-US       -> name rendered in English
~~~

**Do not confuse** the `locale` parameter in the callback with the `Locale` being described. If a provider looks up entries in a database dictionary, it should typically query by `(displayLocale, code)`, not by the target's language code alone.

### 2.1. Language, Script, Region, and Variant

A `Locale` can contain:

| Component | Example | API to retrieve code |
| --- | --- | --- |
| Language | `vi`, `fr`, `en` | `getLanguage()` |
| Script | `Latn`, `Cyrl` | `getScript()` |
| Region/country | `VN`, `FR`, `US`; can be a three-digit UN M.49 code | `getCountry()` |
| Variant | A valid variant subtag per Locale/BCP 47 rules | `getVariant()` |
| Unicode locale extensions | For example, key `nu` and a numbering system value | `getUnicodeLocaleKeys()`, `getUnicodeLocaleType(key)` |

The `Locale.getDisplay...` methods return **display names** when matching data exists; otherwise, the API uses fallback mechanisms, potentially falling back to English names or the raw code. Therefore, a caller should not assume "every name is fully translated into the requested language."

### 2.2. getDisplayName() Combines Components

`Locale.getDisplayName(displayLocale)` combines the display names of language, script, country, variant, and certain extensions into a composite name. The result may include parentheses, commas, and separators depending on locale data. **Test each component individually** when testing a `LocaleNameProvider`, rather than comparing the entire `getDisplayName` string against a fixed layout across all JDKs.

## 3. Core API of LocaleNameProvider

`LocaleNameProvider` is an **abstract class**:

~~~java
public abstract class LocaleNameProvider extends LocaleServiceProvider {
    public abstract String getDisplayLanguage(String languageCode, Locale locale);
    public abstract String getDisplayCountry(String countryCode, Locale locale);
    public abstract String getDisplayVariant(String variant, Locale locale);
    public String getDisplayScript(String scriptCode, Locale locale);
    public String getDisplayUnicodeExtensionKey(String key, Locale locale);
    public String getDisplayUnicodeExtensionType(String type, String key, Locale locale);
}
~~~

This is a **method signature outline for learning**, not a complete Java class to paste and run. `getDisplayScript` and the Unicode extension methods already have default implementations returning `null`, whereas the language, country, and variant methods must be implemented by a concrete subclass.

| Method | Primary input | Return value |
| --- | --- | --- |
| `getDisplayLanguage(String, Locale)` | Language code such as `"qzz"` and display locale | Localized language name, or `null` if the provider has none |
| `getDisplayCountry(String, Locale)` | Region code such as `"ZZ"` and display locale | Country/region name, or `null` |
| `getDisplayVariant(String, Locale)` | Variant code and display locale | Variant name, or `null` |
| `getDisplayScript(String, Locale)` | Title Case script code such as `"Qaaa"` and display locale | Script name, or `null`; default implementation returns `null` |
| `getDisplayUnicodeExtensionKey(String, Locale)` | Unicode extension key and display locale | Localized key name, or `null`; API since Java 10 |
| `getDisplayUnicodeExtensionType(String, String, Locale)` | Extension type, key, and display locale | Localized type name, or `null`; API since Java 10 |
| `getAvailableLocales()` *(inherited)* | None | The **display locales** this provider can support |
| `isSupportedLocale(Locale)` *(inherited)* | A display locale | Whether the provider supports this locale |

Several `getDisplay...` methods require well-formed, non-`null` input codes and require the display locale to be within the advertised supported set. Calling provider APIs directly outside the contract can throw `NullPointerException` or `IllegalArgumentException` per the Javadoc.

### 3.1. getAvailableLocales Refers to the Locale of Name Translations

Suppose a provider can supply a name for language code `qzz` in US English, but has no translation in French. Then:

~~~java
@Override
public Locale[] getAvailableLocales() {
    return new Locale[] { Locale.US };
}
~~~

This means **the provider supplies display names in locale `en-US`**, **not** that the provider may only supply the name of the "English" language. It can still supply names for `qzz`, `vi`, `de`, etc. in English if it has data for them.

This is a common misunderstanding: `getAvailableLocales()` is **not the list of language codes to be displayed**. Its scope is the locales that the provider **can use to render translated names**.

In the example, only `Locale.US` is advertised so test results stay deterministic. In production, every returned display locale should actually have dictionary/lookup support. Do not return hundreds of locales if data exists for only one locale.

### 3.2. isSupportedLocale and Extensions

`LocaleServiceProvider.isSupportedLocale(locale)` by default checks whether the locale is in `getAvailableLocales`, **ignoring extensions** during comparison. If support depends on a Unicode extension (for example, a dedicated policy for an extension), the provider may override `isSupportedLocale`.

Do not override it carelessly just to always return `true`: Java may then invoke callbacks for display locales where the provider has no actual data, making fallback less predictable.

### 3.3. Returning null When No Name Exists

For **display-name providers**, `return null` is a **valid result** when no name exists for the requested code and display locale. The framework can then try another provider or fallback locale. **Do not map every unknown code to an empty string**: `""` is a returned `String` value, unlike `null` which signals that no name is available.

In the test, the callback for code `qzx` returns `null`. `Locale.getDisplayLanguage(Locale.US)` for that code ultimately falls back to the code `qzx` itself. This illustrates the difference between:

- **Direct callback invocation:** the provider may return `null`.
- **Consumer `Locale` API:** applies search/fallback logic to return a final display text.

### 3.4. Country Is a Region Code

`getDisplayCountry` receives a BCP 47 region code: typically **two uppercase Latin letters** such as `US`, `FR`, `VN`, or **three digits** from UN M.49 where applicable. It does not accept a name like `"United States"` as a country code.

`getDisplayLanguage` receives a lowercase language code; `getDisplayScript` receives a four-letter Title Case script code such as `Latn`; `variant` follows `Locale`'s representation.

**Do not arbitrarily change the casing of country/language codes on the caller side once you have a `Locale`.** Use `target.getLanguage()`, `target.getCountry()`, and `target.getScript()` to obtain canonical forms from `Locale`, and let the JDK invoke callbacks as designed.

## 4. How Locale Data Flows Through CLDR, SPI, and HOST

Modern Java has three main locale data sources (provider adapters):

| Name | Role |
| --- | --- |
| `CLDR` | Standard locale data supplied by the JDK, based on Unicode CLDR |
| `SPI` | Java providers implementing `LocaleServiceProvider`, including `LocaleNameProvider` |
| `HOST` | Operating system settings data when supported by the JDK and platform |

**In modern JDKs, CLDR is the default.** In Java SE 26, the default corresponds to `CLDR`. For an application provider on the **classpath** to be selected, you must add `SPI` to the order at **JVM startup**:

~~~text
-Djava.locale.providers=SPI,CLDR
~~~

With that configuration, Java tries SPI first; if SPI lacks a matching name, Java can use CLDR data. If configured as `CLDR,SPI`, CLDR data may take precedence for display locales/names that CLDR already supports.

**Do not use old configuration examples such as `JRE,SPI` or `COMPAT`**: the old COMPAT/JRE provider adapters were removed in modern JDKs; follow the documentation for the JDK you are running.

### 4.1. Set the Property on the Launcher; Do Not Rely on System.setProperty

The locale provider order is read and cached by the JVM when the locale service subsystem initializes. Therefore:

~~~bash
java '-Djava.locale.providers=SPI,CLDR' -cp out demo.LocaleNamesDemo
~~~

is how you establish the choice before the program runs. Do not treat:

~~~java
System.setProperty("java.locale.providers", "SPI,CLDR");
~~~

as a reliable way to switch provider order **after the JVM has already initialized locale services**. This is a **cautionary snippet**, not instructions for enabling SPI at runtime. Tests should pass `-D...` on the command line of a **fresh JVM**.

### 4.2. CLDR and Display Output Can Change

The JDK may upgrade its CLDR version across releases. Language/country names in localization data can therefore change spelling or phrasing over time. **Do not hard-code assertions like "French must always be written as this exact string"** across all JDK versions and locales.

For this lesson's provider test, pick **custom test codes** and custom values we control, and assert those exact values. Standard CLDR names are used only as fallback, not as a fixed content contract for an application provider.

### 4.3. Locale Fallback When Data Is Missing

If a provider only supports display locale `en-US`, a request to display in `en-US` can use the provider. If a caller requests `en-GB` and the provider does not declare support for it, the JDK may inspect candidate locales and other data sources; in that case, there is **no guarantee** it will use the exact `en-US` entry.

If you intend to support multiple English variants deliberately, include the corresponding display locales in `getAvailableLocales` (or override `isSupportedLocale` with a matching contract). Do not expect the framework to treat every locale with language `en` as identical to `en-US`.

## 5. Registering LocaleNameProvider on the Classpath

For classpath/unnamed-module projects, Java uses a Service Provider Configuration file:

~~~text
META-INF/services/java.util.spi.LocaleNameProvider
~~~

The file contains the **fully qualified provider class name**, one per line:

~~~text
demo.spi.CustomLocaleNames
~~~

The file is **UTF-8 text**. The provider class must be a valid implementation, instantiable by `ServiceLoader`, and present on the JVM classpath alongside the `META-INF/services/...` resource.

Diagram:

~~~text
Application
    |
    v
Locale.getDisplayLanguage(Locale.US)
    |
    v
Java locale service resolution
    |
    +--> SPI (if enabled and prioritized)
    |     |
    |     +--> META-INF/services/java.util.spi.LocaleNameProvider
    |     |     |
    |     |     +--> demo.spi.CustomLocaleNames
    |     |
    |     +--> getAvailableLocales()
    |     +--> getDisplayLanguage("qzz", Locale.US)
    |
    +--> CLDR fallback when needed
    |
    v
Localized display name
~~~

**Both conditions are required:** a **valid** service configuration file **and** `SPI` **enabled** on the JVM. Having a `META-INF/services` file is not enough when running a modern JDK that defaults to `CLDR` only.

## 6. Complete Java 17+ Code: Custom Display-Name Provider

For clear testing, we use **simulated codes for this lesson**:

- Language `qzz`: a three-letter code in the range reserved for testing/private use, named `"Example Language"` here.
- Country/region `ZZ`: simulated region code, named `"Example Territory"`.
- Script `Qaaa`: test script code, named `"Example Script"`.
- Variant `CUSTOM`: example variant, named `"Custom Edition"`.
- **Display locale**: `en-US`, i.e., `Locale.US`.

Do not interpret `"Example..."` names as official country/language names or CLDR translations. They are chosen to **unmistakably show that the application's SPI was called**, rather than accidentally hitting JDK data.

### 6.1. Project Structure

~~~text
locale-name-demo/
├── src/
│   └── demo/
│       ├── LocaleNamesDemo.java
│       └── spi/
│           └── CustomLocaleNames.java
└── out/
    ├── demo/... (.class after compilation)
    └── META-INF/
        └── services/
            └── java.util.spi.LocaleNameProvider
~~~

Only JDK 17+ is required—no Maven, Gradle, or external dependencies. Placing the service file in `out` simplifies direct execution; in a production JAR, package the file inside the JAR.

### 6.2. File src/demo/spi/CustomLocaleNames.java

~~~java
package demo.spi;

import java.util.Locale;
import java.util.spi.LocaleNameProvider;

public final class CustomLocaleNames extends LocaleNameProvider {
    private static final Locale DISPLAY = Locale.US;

    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[] { DISPLAY };
    }

    @Override
    public String getDisplayLanguage(String code, Locale inLocale) {
        return DISPLAY.equals(inLocale) && "qzz".equals(code)
                ? "Example Language" : null;
    }

    @Override
    public String getDisplayCountry(String code, Locale inLocale) {
        return DISPLAY.equals(inLocale) && "ZZ".equals(code)
                ? "Example Territory" : null;
    }

    @Override
    public String getDisplayVariant(String code, Locale inLocale) {
        return DISPLAY.equals(inLocale) && "CUSTOM".equals(code)
                ? "Custom Edition" : null;
    }

    @Override
    public String getDisplayScript(String code, Locale inLocale) {
        return DISPLAY.equals(inLocale) && "Qaaa".equals(code)
                ? "Example Script" : null;
    }
}
~~~

**Key points:**

1. `public final class` has an implicit public no-arg constructor because no other constructor is declared, suitable for classpath service instantiation.
2. `extends LocaleNameProvider`, rather than implementing `LocaleNameProvider` as an interface (it is an abstract class).
3. `getAvailableLocales()` returns a new array containing `Locale.US`. Do not declare `Locale.FRANCE` since the provider has no French names.
4. Callbacks check the **display locale** before returning a name for a known code.
5. When no data is present, return **`null`**, allowing Java to try another source/candidate.
6. `getDisplayScript(...)` is not mandatory to override because its default returns `null`; the example overrides it to demonstrate script customization.
7. Do not use a mutable static `Map` or cross-request state; the provider may be called concurrently within the application.

In a real application, replace conditional branches with an **immutable lookup table or repository snapshot** keyed by `(display locale, code)`. Language/country names are not secrets, yet admin-entered data must still be appropriately sanitized before rendering to HTML or logs.

### 6.3. File src/demo/LocaleNamesDemo.java

~~~java
package demo;

import demo.spi.CustomLocaleNames;
import java.util.Locale;
import java.util.ServiceLoader;
import java.util.spi.LocaleNameProvider;

public final class LocaleNamesDemo {
    static void check(boolean condition, String description) {
        if (!condition) throw new AssertionError(description);
    }

    public static void main(String[] args) {
        Locale display = Locale.US;
        Locale target = Locale.forLanguageTag("qzz-Qaaa-ZZ-CUSTOM");
        LocaleNameProvider provider = ServiceLoader.load(LocaleNameProvider.class)
                .findFirst().orElseThrow();

        check(provider instanceof CustomLocaleNames, "service not discovered");
        System.out.println("service-found=true");
        check(provider.isSupportedLocale(display), "en-US not supported");
        check(!provider.isSupportedLocale(Locale.FRANCE), "fr-FR unexpectedly supported");
        System.out.println("en-US-supported=true");
        System.out.println("fr-FR-supported=false");

        String lang = target.getDisplayLanguage(display);
        String country = target.getDisplayCountry(display);
        String script = target.getDisplayScript(display);
        String variant = target.getDisplayVariant(display);
        System.out.println("language=" + lang);
        System.out.println("country=" + country);
        System.out.println("script=" + script);
        System.out.println("variant=" + variant);

        check("Example Language".equals(lang), "wrong language");
        check("Example Territory".equals(country), "wrong country");
        check("Example Script".equals(script), "wrong script");
        check("Custom Edition".equals(variant), "wrong variant");

        check(provider.getDisplayLanguage("qzx", display) == null,
                "expected null for an unknown name");
        check("qzx".equals(Locale.forLanguageTag("qzx").getDisplayLanguage(display)),
                "fallback-to-code mismatch");
        System.out.println("unknown-provider=null");
        System.out.println("unknown-locale=qzx");
        System.out.println("tests=PASS");
    }
}
~~~

**Distinguish the two checks** in this file:

- `ServiceLoader.load(LocaleNameProvider.class).findFirst()` verifies **service registration** in the fixture (there is only one provider on the demo classpath). Do not rely on `findFirst` ordering if multiple providers of the same type exist.
- `target.getDisplayLanguage(display)`, `getDisplayCountry`, `getDisplayScript`, and `getDisplayVariant` verify that **the Java Locale API actually uses the provider**, not just that the provider can be constructed.

A service can be discovered by `ServiceLoader` yet **never prioritized by `Locale`** if `java.locale.providers` does not enable `SPI`, the provider does not support the display locale, or CLDR has higher priority. Therefore, the second check is essential to prove real integration.

## 7. Compiling and Running the Classpath Application

### 7.1. Linux/macOS (Bash)

From the `locale-name-demo` directory containing `src`:

~~~bash
mkdir -p out/META-INF/services
javac -encoding UTF-8 --release 17 -d out src/demo/spi/CustomLocaleNames.java src/demo/LocaleNamesDemo.java
printf 'demo.spi.CustomLocaleNames\n' > out/META-INF/services/java.util.spi.LocaleNameProvider
java '-Djava.locale.providers=SPI,CLDR' -cp out demo.LocaleNamesDemo
~~~

### 7.2. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force 'out/META-INF/services' | Out-Null
javac -encoding UTF-8 --release 17 -d out src/demo/spi/CustomLocaleNames.java src/demo/LocaleNamesDemo.java
$serviceFile = 'out/META-INF/services/java.util.spi.LocaleNameProvider'
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($serviceFile, 'demo.spi.CustomLocaleNames' + [Environment]::NewLine, $utf8NoBom)
java '-Djava.locale.providers=SPI,CLDR' -cp out demo.LocaleNamesDemo
~~~

**UTF-8 note:** Service provider configuration files must be encoded in UTF-8. Older versions of PowerShell can insert a BOM with certain text-writing cmdlets; the example uses `UTF8Encoding($false)` to write **UTF-8 without a BOM**, preventing a leading BOM character from breaking service discovery on the class name.

**Windows PowerShell argument note:** wrap the entire `-Djava.locale.providers=SPI,CLDR` option in single quotes so the shell passes it as one intact argument to the Java launcher. `-D...` options must appear **before the main class name** in the `java` command.

### 7.3. Verified Output

The program **compiled and ran successfully on OpenJDK 24 with `--release 17`**. Exact stdout:

~~~text
service-found=true
en-US-supported=true
fr-FR-supported=false
language=Example Language
country=Example Territory
script=Example Script
variant=Custom Edition
unknown-provider=null
unknown-locale=qzx
tests=PASS
~~~

Run the test in a fresh JVM with `java.locale.providers=SPI,CLDR`; without enabling SPI under the default CLDR configuration, the assertions for `"Example Language"` will fail, as the test is designed to detect.

### 7.4. Why unknown-locale=qzx?

`provider.getDisplayLanguage("qzx", Locale.US)` returns `null` because the provider does not recognize that code. When calling `Locale.forLanguageTag("qzx").getDisplayLanguage(Locale.US)`, the system checks locale data sources and ultimately falls back to the code `qzx` when no other name is found.

When designing a UI, do not assume every code has a friendly display name. You can show the unknown code like `"qzx"`, mark it untranslated, or route it to a translation workflow. Do not convert a `null` returned from a provider into a fake name or throw an exception just to "force a string."

## 8. Deploying LocaleNameProvider in Named Modules (JPMS)

Beyond the classpath, modern Java supports registering locale-sensitive SPIs using `module-info.java`. In a **named module containing the provider**, declare:

~~~java
module demo.names {
    provides java.util.spi.LocaleNameProvider with demo.names.CustomLocaleNames;
}
~~~

No `META-INF/services` file is needed to register the provider in this setup. The JVM must **resolve the provider module** and apply a provider order that includes `SPI`; the example below passes `--add-modules demo.names` at launch to ensure the provider module enters the module graph.

**Do not confuse** this SPI with `java.util.spi.ResourceBundleProvider`: `ResourceBundleProvider` serves **message bundles** for named modules, whereas `LocaleNameProvider` is a **locale-sensitive name provider** invoked by Java `Locale` APIs when display names are needed.

### 8.1. Two-Named-Module Layout

~~~text
locale-module-demo/
└── src/
    ├── demo.names/
    │   ├── module-info.java
    │   └── demo/
    │       └── names/
    │           └── CustomLocaleNames.java
    └── demo.app/
        ├── module-info.java
        └── demo/
            └── app/
                └── App.java
~~~

### 8.2. Provider Module Source

File `src/demo.names/module-info.java`:

~~~java
module demo.names {
    provides java.util.spi.LocaleNameProvider with demo.names.CustomLocaleNames;
}
~~~

File `src/demo.names/demo/names/CustomLocaleNames.java`:

~~~java
package demo.names;

import java.util.Locale;
import java.util.spi.LocaleNameProvider;

public final class CustomLocaleNames extends LocaleNameProvider {
    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[]{Locale.US};
    }

    @Override
    public String getDisplayLanguage(String code, Locale inLocale) {
        return Locale.US.equals(inLocale) && "qzz".equals(code)
                ? "Example Language" : null;
    }

    @Override
    public String getDisplayCountry(String code, Locale inLocale) {
        return Locale.US.equals(inLocale) && "ZZ".equals(code)
                ? "Example Territory" : null;
    }

    @Override
    public String getDisplayVariant(String code, Locale inLocale) {
        return null;
    }
}
~~~

Unlike the full classpath demo, this minimal provider module supplies only language/country names. `getDisplayVariant` is abstract so it still must be overridden; having no variant name, it returns `null`. `getDisplayScript` does not need to be implemented because it has a default implementation.

The provider class does not need to export its package externally if it is provided solely via a `provides` service. The registration must point to a valid provider class. `module-info.java` uses an exact fully qualified name verified by the compiler.

### 8.3. Caller Module and Application

File `src/demo.app/module-info.java`:

~~~java
module demo.app {}
~~~

File `src/demo.app/demo/app/App.java`:

~~~java
package demo.app;

import java.util.Locale;

public final class App {
    public static void main(String[] args) {
        Locale target = Locale.forLanguageTag("qzz-ZZ");
        String language = target.getDisplayLanguage(Locale.US);
        String country = target.getDisplayCountry(Locale.US);

        System.out.println("module-language=" + language);
        System.out.println("module-country=" + country);

        if (!"Example Language".equals(language)
                || !"Example Territory".equals(country)) {
            throw new AssertionError("module provider not used");
        }
        System.out.println("module-test=PASS");
    }
}
~~~

The application uses standard `Locale` APIs without calling `ServiceLoader` directly inside the consumer module. This is how Java's locale subsystem consumes providers to enrich display-name data. `demo.app` does not need to import the provider implementation or require the provider package to be exported.

### 8.4. Compiling and Running Named Modules

From `locale-module-demo`, create `out` if needed:

~~~bash
mkdir -p out
~~~

or in PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
~~~

Command to compile both modules:

~~~bash
javac -encoding UTF-8 --release 17 -d out --module-source-path src src/demo.names/module-info.java src/demo.names/demo/names/CustomLocaleNames.java src/demo.app/module-info.java src/demo.app/demo/app/App.java
~~~

Command to run:

~~~bash
java '-Djava.locale.providers=SPI,CLDR' --module-path out --add-modules demo.names -m demo.app/demo.app.App
~~~

**Exact stdout** verified on OpenJDK 24 (`--release 17`):

~~~text
module-language=Example Language
module-country=Example Territory
module-test=PASS
~~~

In production, service binding and module resolution may be orchestrated through module dependencies or service configuration. Passing `--add-modules` is an **explicit** way to ensure the provider module is resolved, helping learners avoid the error of "compiled cleanly but locale SPI not found at runtime."

## 9. When to Use LocaleNameProvider Instead of Other Mechanisms

| Requirement | Appropriate API |
| --- | --- |
| Turn code `fr` into `"French"` for a display locale | `Locale.getDisplayLanguage`, extended with `LocaleNameProvider` if needed |
| Turn code `FR` into a region name for a display locale | `Locale.getDisplayCountry`, extended with `LocaleNameProvider` if needed |
| Display a full label including language, script, country, and variant | `Locale.getDisplayName(displayLocale)` |
| Translate UI phrases like `button.save=Save` | `ResourceBundle`, `MessageFormat`, and localization catalogs |
| Format dates, numbers, and currencies by locale | `DateTimeFormatter`, `NumberFormat`, and corresponding locale data |
| Produce display names for currencies or time zones | `CurrencyNameProvider`, `TimeZoneNameProvider` if SPI customization is genuinely needed |
| Compare/sort strings by language rules | `Collator`; do not use `LocaleNameProvider` |
| Display standard country name lists | Usually `Locale` + CLDR/JDK data alone; no custom provider needed |

### 9.1. Display Names Are Not the Application's Supported Locale List

The fact that `Locale.getAvailableLocales()` or `LocaleNameProvider.getAvailableLocales()` includes a locale **does not mean your UI is fully translated for that locale**. A provider might name a language/region code even when the application lacks `ResourceBundle`s, formatters, help text, or legal support for it.

The list of "Languages the application lets users choose" should come from **the product's language support configuration**, not by inferring from every locale available in the JVM. `LocaleNameProvider` is a **display-naming layer**, not what determines product localization coverage.

### 9.2. Do Not Override CLDR Just to Change One Label

If only one dropdown needs a custom label (for instance, a shorter marketing name), a label map at the UI layer is easier to control than a JVM-wide SPI. `LocaleNameProvider` is appropriate when you want consistent integration across **the `Locale.getDisplay...` methods themselves** throughout the application/JVM.

Locale SPI is part of a **JVM-wide** locale handling policy, so altering data source priority can affect other code running in the same process. Evaluate the impact before setting `-Djava.locale.providers=SPI,CLDR` in production.

### 9.3. Country Names Depend on Linguistic and Legal Policies

Region/place names can be updated by CLDR, and different organizations have distinct copy, compliance, and internationalization policies. When customizing, **choose an authoritative data source**, manage versioning, review legal requirements, and plan updates. Never treat a display name as an immutable ISO identifier.

For inter-service data exchange, store **BCP 47 tags and standard codes**, not localized strings like `"Example Territory"` as primary join keys.

## 10. Designing a Provider for Real Data

The small example uses `if` branches on codes. With many display locales and many names, you can structure the data like:

~~~text
translations[displayLocaleTag][componentType][code] = localizedName

translations["en-US"]["language"]["qzz"] = "Example Language"
translations["en-US"]["region"]["ZZ"]   = "Example Territory"
translations["en-US"]["script"]["Qaaa"]  = "Example Script"
translations["en-US"]["variant"]["CUSTOM"] = "Custom Edition"
~~~

**This is a data-structure sketch**, not runnable Java syntax. In production, you can use immutable `Map`s, database snapshots, or parsed localization data files.

### 10.1. Thread Safety

A provider can be invoked from multiple threads. Never let `getDisplayLanguage` or `getDisplayCountry` mutate a shared unsynchronized `HashMap`. Better: load an immutable snapshot at initialization so callbacks perform read-only lookups. If data must change at runtime, atomically swap immutable snapshots with explicit versioning and concurrency tests.

### 10.2. Performance and I/O

A screen listing hundreds of regions may call `Locale.getDisplayCountry` repeatedly. If every callback queries a database or HTTP endpoint, the UI will slow down or depend on unreliable network calls. **Prefetch/cache** data by display locale and version, with timeouts if external calls are ever used and fallbacks when data is missing.

`LocaleNameProvider` does not provide cache TTL semantics like `ResourceBundle.Control`. Do not assume editing a file on disk will immediately invalidate `Locale.getDisplay...` results already cached by the JDK. Depending on hot-reload needs, you may need a dedicated application display-name service rather than relying on undocumented refreshes of the runtime locale cache.

### 10.3. Validate and Normalize Codes

Distinguish **BCP 47 codes** from **display strings**:

- `languageCode`: language codes are normally lowercase.
- `countryCode`: two uppercase letters or three digits for regions.
- `scriptCode`: typically four letters in Title Case.
- `variant`: follows `Locale`/BCP 47 and application rules.

Do not reverse-map a localized name to uniquely infer a country code where aliases or renames can occur over time. When accepting external input, parse with `Locale.forLanguageTag` or `Locale.Builder` per validation requirements, then use `getLanguage`/`getCountry`/`getScript` rather than splitting strings with `split("-")` while ignoring extensions.

### 10.4. Return null Sensibly When a Translation Is Missing

The set of language/country codes and extensions is large and evolves over time. **A name provider is permitted to return `null`** even for an advertised display locale. That lets Java try other data sources or locales. If your product requires 100% coverage for its own dropdown, test the set of **product-supported codes** rather than forcing the provider to return empty placeholders for every unknown code.

### 10.5. Logging and Observability

In an environment with multiple data sources, SPI misconfigurations often show up as **falling back to CLDR names or raw codes** rather than throwing exceptions. Include integration tests verifying a few provider-supplied sentinel names, like `"Example Language"` in the example.

Do not log sensitive data or assume every `getDisplay...` call originates from your UI. Other subsystems in the JVM may request locale names when generating reports or logs.

## 11. Comprehensive Testing for LocaleNameProvider

Test suites should be layered:

| Case | How to verify |
| --- | --- |
| Provider class compiles on target JDK | `javac --release 17` |
| Classpath SPI is registered | Resource `META-INF/services/java.util.spi.LocaleNameProvider` is discovered |
| Provider is actually chosen by `Locale` API | Launch a new JVM with `-Djava.locale.providers=SPI,CLDR` and call `Locale.getDisplay...` |
| Correct display locale | `Locale.US` supported, `Locale.FRANCE` not |
| Language display name | `qzz` gets custom name |
| Region/country display name | `ZZ` gets custom name |
| Script/variant | `Qaaa`, `CUSTOM` get custom names |
| Unknown name | Callback returns `null` and `Locale` API falls back appropriately |
| Named-module resolution | `module-info.java provides`, module-path/`--add-modules` |
| Independence from global default locale | Pass display locale **explicitly** |
| Runtime without SPI enabled | Control test must not expect custom markers to appear |
| Multiple providers of the same type | Define priority/data rules; do not rely on `ServiceLoader.findFirst()` when multiple services exist |
| Security and concurrency | Immutable snapshot; no unbounded network queries in callbacks |
| Different JDK/CLDR versions | Assert application-owned markers rather than hard-coding volatile CLDR translations |

**Test execution note:** `java.locale.providers` is processed when the locale subsystem initializes. If a test runner has already called `Locale.getDisplayLanguage` before you call `System.setProperty`, the provider order may already be cached. Use a **fresh child JVM** in integration tests or configure JVM options on the test task from the start.

### 11.1. Unit Tests and Integration Tests

A **unit test** can instantiate `new CustomLocaleNames()` and call `getDisplayLanguage("qzz", Locale.US)` directly to verify null handling, validation, and data mappings. However, it **does not prove service registration is right**.

An **integration test** must test end-to-end from the `Locale` API to the provider inside a JVM with SPI enabled. The test in Section 7 checks both: confirming `ServiceLoader` finds the provider and `Locale.getDisplay...` returns custom markers. For modules, the test in Section 8 confirms `provides` registration works.

### 11.2. Avoid Character-by-Character Assertions on CLDR Output

For example, `Locale.FRANCE.getDisplayCountry(Locale.US)` normally returns a region name from English data, yet CLDR phrasing can change across versions, especially for place names. When testing standard JDK behavior, assert valid/non-empty output or record the toolchain/version in the fixture; assert exact strings only for data you supply yourself.

## 12. Common Pitfalls

| Symptom | Cause to check | Solution |
| --- | --- | --- |
| Code compiles but custom names do not appear | `SPI` not enabled; JDK defaults to `CLDR` | Pass `-Djava.locale.providers=SPI,CLDR` on JVM launcher |
| `ServiceLoader` does not find provider | Wrong service filename or file missing from classpath/JAR | Use exact `META-INF/services/java.util.spi.LocaleNameProvider` |
| `ServiceConfigurationError` | Wrong class name, non-public/uninstantiable provider, file BOM | Check UTF-8 service file and public no-arg class |
| Language name works but country name does not | Callback checks wrong region code or unimplemented | Check `getDisplayCountry("ZZ", Locale.US)` and target code |
| Provider returns names for the wrong display locale | Confusing `target locale` and `display locale` | Remember callback `locale` is **the language for displaying the name** |
| `getAvailableLocales` lists only target `qzz` | Misunderstanding supported locales | Return display locales (e.g. `Locale.US`), not codes to be named |
| `getDisplayName` differs from expected string | Composition/separator rules depend on locale/JDK | Test `getDisplayLanguage/Country/Script/Variant` individually |
| `getDisplayLanguage` returns raw code | Neither SPI nor CLDR has a name and API falls back | If product requires a name, add data and test coverage |
| SPI works on classpath but not in named module | Only `META-INF/services` used and module unresolved | Declare `provides` in `module-info`, ensure module is resolved |
| `System.setProperty` does not change order as expected | Locale provider order already cached | Set property at JVM startup |
| Country translation differs between two JDKs | Different CLDR version | Pin toolchain/test policy; avoid hard-coding CLDR text |
| UI slows down from frequent locale-name calls | Callback queries DB/HTTP | Cache snapshot, prefetch, avoid I/O per lookup |
| Display name used as primary key | Localized labels are not stable codes | Store language tag/region code; render display names separately |
| Calling `LocaleNameProvider` to translate all UI sentences | Confusing SPI display names with message localization | Use `ResourceBundle` for message strings |
| `JRE,COMPAT` config copied from old docs | Legacy locale adapters removed | Use `SPI,CLDR` or other supported policy |
| Test results depend on system locale | Using overloads that omit display locale | Pass `Locale.US` or the tested display locale explicitly |

## 13. Self-Assessment Questions

**Question 1.** Is `LocaleNameProvider` meant to translate `"Save changes"` in a multilingual app?

**Answer:** No. It supplies display names for language/region/script/variant codes. Free-form UI phrases belong in `ResourceBundle` or an appropriate localization catalog.

**Question 2.** When calling `getDisplayLanguage("qzz", Locale.US)`, what do the two parameters mean?

**Answer:** `qzz` is the **language code to be named**; `Locale.US` is the **display locale used to write the name**, here US English.

**Question 3.** Must `getAvailableLocales()` return `Locale.forLanguageTag("qzz")` to name `qzz`?

**Answer:** No. It must advertise the **display locales** for which data exists, such as `Locale.US`; the provider can then return names for many target codes.

**Question 4.** When the provider does not know a name for a code, what should it return?

**Answer:** `null` to indicate no localized name is available and allow fallback. Do not return `""` to pretend a translation exists.

**Question 5.** Is adding `META-INF/services/...` enough for Java 26 to use an SPI on the classpath?

**Answer:** No. Modern JDKs default to CLDR; `SPI` must appear in `java.locale.providers` at JVM startup.

**Question 6.** Can provider order be changed with `System.setProperty` after the app has called locale services?

**Answer:** Not reliably, because the order may already be read/cached. Use a JVM command-line option before launching.

**Question 7.** Is overriding `getDisplayScript(...)` mandatory?

**Answer:** No. It has a default implementation returning `null`; override it if you want custom script names. `getDisplayLanguage`, `getDisplayCountry`, and `getDisplayVariant` are abstract.

**Question 8.** How do you register a provider in a named module?

**Answer:** Use `provides java.util.spi.LocaleNameProvider with ...` in `module-info.java`, ensure the module is resolved, and enable SPI in the provider order. You do not need `META-INF/services` instead of `provides`.

**Question 9.** Should `getDisplayName()` be used as a database key?

**Answer:** No. Localized names can change across display locales, CLDR versions, and product policies. Use a BCP 47 language tag or standard code as identifying data.

### Practice Exercises

1. Add display locale `Locale.FRANCE` to the provider and supply French names for `qzz` and `ZZ`; write tests for both display locales.
2. Have `getDisplayLanguage` return `null` for an unknown code and verify `Locale.getDisplayLanguage` fallback without hard-coding CLDR names of other codes.
3. Add a three-digit UN M.49 region code (choosing only a spec-valid code) and write tests for both the callback and the `Locale` API.
4. Write a unit test verifying `getAvailableLocales()` contains no `null` and no duplicate locales differing only by extensions.
5. Package the provider into a JAR and verify `META-INF/services/java.util.spi.LocaleNameProvider` is actually inside the JAR.
6. Run the same code with `java.locale.providers=CLDR,SPI` and `SPI,CLDR`; record the differences and explain precedence.
7. Practice deploying your own provider via a named module and observe the effect of omitting `--add-modules demo.names`.
8. Design a `(displayLocale, languageCode/regionCode) -> name` dictionary, implement an immutable snapshot, and test multi-threaded lookups.

## 14. Current Official Documentation

- [Java SE 26 — LocaleNameProvider](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleNameProvider.html): class, language, country, script, variant, and Unicode extension APIs.
- [Java SE 26 — LocaleServiceProvider](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): `getAvailableLocales`, `isSupportedLocale`, service registration, `SPI/CLDR/HOST`, and JVM property.
- [Java SE 26 — Locale](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): `getDisplayLanguage/Country/Script/Variant/Name`, BCP 47 tags, and default DISPLAY locale.
- [Java SE 17 — LocaleNameProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/spi/LocaleNameProvider.html): API reference for `--release 17` lab work.
- [Java SE 26 — ServiceLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): provider configuration files and Java module services.
- [Oracle JDK 26 Supported Locales](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html): CLDR and current list of locale data providers.
- [Java SE 26 — Internationalization Guide](https://docs.oracle.com/en/java/javase/26/intl/): internationalization concepts, providers, and locale data.
- [IETF BCP 47 — RFC 5646](https://www.rfc-editor.org/rfc/rfc5646): language, script, region, and language tag syntax.

**Remember:** `LocaleNameProvider` supplies **localized display names for language/region/script/variant codes**, where the callback's `locale` parameter is **the language in which the name should be displayed**. On the classpath, you need both the service file **and** `SPI` enabled; in a named module, use `provides` and ensure the module is resolved. Use `getAvailableLocales` for supported display locales, return `null` when no name is available, and keep `CLDR` as a sensible fallback. This API is supported in modern Java, but customize it only when product requirements genuinely call for replacing or augmenting display-name data.