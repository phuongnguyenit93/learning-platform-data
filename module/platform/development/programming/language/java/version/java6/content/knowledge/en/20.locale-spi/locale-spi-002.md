# Locale SPI: NumberFormatProvider and Number, Currency, and Percent Formatting

## Learning Objectives

**java.text.spi.NumberFormatProvider** is a standard Java **Locale Service Provider Interface (Locale SPI)**. It allows a library to supply ways to construct **NumberFormat** instances for the locales an application needs to support, rather than forcing every program to rely solely on formatting data shipped with the JDK. This provider supports **standard number, integer, currency, and percent formatting**; API consumers still call familiar factories such as **NumberFormat.getNumberInstance(locale)**.

A common point of confusion is that **writing a provider and registering the service is not enough to guarantee NumberFormat will use it**. The JDK also has a mechanism for selecting localization data sources (**CLDR**, **SPI**, and in some environments **HOST**) according to a configured order. In modern JDKs, you need to understand **java.locale.providers**, the locales advertised by the provider, and the service discovery mechanism.

After this lesson, you will be able to:

1. Distinguish **NumberFormat**, **DecimalFormat**, **DecimalFormatSymbols**, **NumberFormatProvider**, **LocaleServiceProvider**, **Currency**, and service registration.
2. Fully implement **getAvailableLocales()**, **getNumberInstance(Locale)**, **getIntegerInstance(Locale)**, **getCurrencyInstance(Locale)**, and **getPercentInstance(Locale)**.
3. Register a provider on the **classpath** via **META-INF/services/java.text.spi.NumberFormatProvider**, or declare **provides ... with ...** in a named module.
4. Enable SPI in the locale lookup path with **-Djava.locale.providers=SPI,CLDR** at JVM startup; test the difference against **CLDR**.
5. Understand **multiplying percentages by 100 on display**, integer formatting with rounding/parse-integer policy, currency formatting using **Currency**, and **monetary** separators.
6. Recognize why `ServiceLoader` discovering a provider **does not by itself prove** `NumberFormat.get*Instance` selected that provider.
7. Test behavior with deterministic data, avoiding over-reliance on the host locale, CLDR version, or service provider ordering.
8. Design a **new formatter per call**, keep the provider free of shared mutable state, and distinguish **formatting for display** from actual **currency calculations**.

**Current Scope:** Uses Java 17+ and currently supported APIs; examples are compiled with **OpenJDK 24.0.2** using **--release 17**. Removed locale provider mechanisms or techniques specific to obsolete JDKs are not covered.

## 1. What Problem Does NumberFormatProvider Solve?

Java already supports many locales out of the box. Typically, an application only needs:

~~~java
// Illustrative code snippet, not a standalone file.
Locale viVN = Locale.forLanguageTag("vi-VN");
NumberFormat number = NumberFormat.getNumberInstance(viVN);
NumberFormat money = NumberFormat.getCurrencyInstance(viVN);
NumberFormat percent = NumberFormat.getPercentInstance(viVN);
~~~

The factories return formatters according to the runtime's locale rules. However, there are cases where you want **custom rules** for a business locale or want to supply rules that the JDK does not provide:

- The application has a **synthetic/test Locale** to verify the formatting pipeline.
- A specialized system has custom display rules and wants client APIs to keep calling **NumberFormat.get*Instance(Locale)**.
- A product needs to ship a **locale-sensitive service implementation** as a library discovered through Java SPI.
- An organization wants to standardize formatter selection for the same Locale across multiple codebases sharing a runtime, with control over provider management and lookup order.

**NumberFormatProvider is not the default solution for every application.** If you only need a custom formatter in one place, the simpler approach is to create **NumberFormat.getNumberInstance(locale)** or **DecimalFormat** and configure it locally. Use SPI when you genuinely need to **plug a service provider into the JDK's core factory**.

### 1.1. Four Classes/Concepts to Distinguish

~~~text
Application
   │
   │ NumberFormat.getNumberInstance(locale)
   ▼
JDK locale-sensitive service lookup
   │
   ├── CLDR (runtime locale data)
   ├── SPI  (external NumberFormatProvider)
   └── HOST (if supported by runtime/OS)
   │
   ▼
Selected concrete provider for Locale
   │
   └── returns a new NumberFormat
               │
               ├── NumberFormat (API type)
               └── possibly DecimalFormat (implementation)
                         │
                         └── DecimalFormatSymbols
                             grouping separator, decimal separator,
                             monetary symbols, digits...
~~~

- **NumberFormat**: abstract class providing the API to format/parse numbers by Locale and static factory methods.
- **DecimalFormat**: a concrete implementation with a pattern and configuration for rounding, grouping, and parsing.
- **DecimalFormatSymbols**: holds the symbols used by `DecimalFormat` when displaying/parsing; normal grouping separators may differ from monetary grouping separators.
- **NumberFormatProvider**: abstract service provider capable of creating `NumberFormat` instances by Locale; it is not itself a `NumberFormat`.
- **LocaleServiceProvider**: superclass defining how supported locales are advertised and checked.
- **Currency**: describes a currency unit with its ISO 4217 code, default fraction digits, and related metadata; not the same as a country/locale name or a decorative symbol.

## 2. Required Methods of NumberFormatProvider

**NumberFormatProvider** in package **java.text.spi** extends **java.util.spi.LocaleServiceProvider**.

| Method | Source | Responsibility |
| --- | --- | --- |
| **getAvailableLocales()** | `LocaleServiceProvider`, abstract | Advertises the set of Locales supported by the provider |
| **getNumberInstance(Locale)** | `NumberFormatProvider`, abstract | Creates a standard number formatter |
| **getIntegerInstance(Locale)** | `NumberFormatProvider`, abstract | Creates an integer formatter |
| **getCurrencyInstance(Locale)** | `NumberFormatProvider`, abstract | Creates a currency formatter |
| **getPercentInstance(Locale)** | `NumberFormatProvider`, abstract | Creates a percent formatter |
| **isSupportedLocale(Locale)** | `LocaleServiceProvider`, default implementation | Checks whether a Locale is supported by the provider |
| **getCompactNumberInstance(Locale, Style)** | `NumberFormatProvider`, default implementation | Compact number formatter if the provider supports this option |

**Current Update:** `NumberFormatProvider` also has **getCompactNumberInstance(Locale, NumberFormat.Style)** (since Java 12). This is **not** one of the four required abstract methods in the example; the default implementation **throws UnsupportedOperationException**. If your production provider must support compact numbers such as `1K`/`1M`, study and implement that contract separately; do not assume the four patterns above will automatically handle compact numbers.

### 2.1. getAvailableLocales Must Accurately Reflect Support

~~~java
// Illustrative snippet inside NumberFormatProvider.
private static final Locale SUPPORTED =
        Locale.forLanguageTag("qaa-QA");

@Override
public Locale[] getAvailableLocales() {
    return new Locale[] { SUPPORTED };
}
~~~

The example uses demo Locale **qaa-QA**, a choice strictly for **SPI testing**, making no claim that these are real language or currency rules for users in Qatar. A production provider must advertise only those Locales for which **all four formatters** genuinely satisfy the contract.

**getAvailableLocales()** is not a list of all Locales in the world. It is only the list this specific provider supplies. **NumberFormat.getAvailableLocales()** at the JDK level returns the union of Locales supported by the runtime and active providers, so do not confuse the two.

### 2.2. isSupportedLocale and Unicode Locale Extensions

The default implementation of **LocaleServiceProvider.isSupportedLocale(locale)** generally compares against available locales **after stripping Unicode extensions**. Thus, a Locale with an extension such as a numbering system may be considered supported even if the provider only advertised the base tag.

A real-world provider should decide explicitly how to handle extensions such as **nu** (numbering system), **rg** (region override), **cf** (currency formatting style), or **cu** (currency type) if they fall within the contract supported by your runtime/provider.

The simple example below handles **only exact qaa-QA without extensions/variants** and actively rejects other Locales. It is runnable code for this lesson, **not a drop-in template for any arbitrary requested Locale**. In a production provider supporting locale fallback/extensions, validation must be compatible with **isSupportedLocale** and the runtime rule that the factory may be invoked with the **original requested Locale** even when lookup matched a less specific candidate.

### 2.3. Method Behavior When a Locale Is Unsupported

According to the API, factory methods must:

- Reject a **null Locale** by throwing **NullPointerException**.
- Not silently create a formatter for an out-of-scope Locale; throw **IllegalArgumentException** when the provider is called directly with a Locale invalid under its contract.
- Return a **new NumberFormat** for valid calls, never returning `null`.
- For **getIntegerInstance**: the formatter must satisfy integer requirements, including **HALF_EVEN** rounding when formatting non-integers and **parse-integer-only** when parsing per contract.
- Not share a single mutable instance across threads; `NumberFormat` and `DecimalFormat` hold mutable configuration and must not be treated as thread-safe.

If the application calls **NumberFormat.get*Instance(locale)**, the JDK manages provider selection and fallback. If you call **new DemoNumberFormatProvider().getNumberInstance(locale)** directly, you are invoking the implementation directly and must meet that provider's Locale preconditions, **without receiving JDK fallback**.

## 3. Three Formatting Families and an Integer Variant

### 3.1. Standard Numbers

**NumberFormat.getNumberInstance(locale)** handles numbers with thousands grouping and decimal digits according to the locale.

Example of a formatter configured for a test:

~~~text
Input Number          : 1234567.89
Grouping separator    : _
Decimal separator     : ~
Output                : 1_234_567~89
~~~

The **_** and **~** characters are **visually distinct demo markers**, not standard formatting for any real language. In an internationalized product, use separators, ordering, and rounding appropriate for the chosen Locale.

### 3.2. Integers

**getIntegerInstance(locale)** creates a formatter to **format** as an integer, typically including rounding to an integer, and is configured with **parseIntegerOnly=true**.

~~~text
Input number         : 1234567.6
Rounding mode        : HALF_EVEN
Output               : 1_234_568
parseIntegerOnly     : true
~~~

Key points:

- **Formatting** a decimal number to an integer string may round; it is not equivalent to casting with **(int)** or truncating the fractional part.
- **Parsing** under an integer-only policy is a separate contract from rounding during formatting. A parser may stop at the decimal portion when reading a string.
- **HALF_EVEN** differs from other rounding modes only on exact ties halfway between two values (e.g., numbers ending in `.5`); in the test, `1234567.6` is not a tie.
- When business logic needs exact integer values, do not use the formatted string as the source of truth; validate the input and numeric type first.

### 3.3. Currency

**getCurrencyInstance(locale)** creates a formatter for a **monetary amount**. **Currency** itself and display formatting must be kept distinct:

- **Currency.getCurrencyCode()** returns a currency code such as **USD**.
- The **currency symbol** can vary by region or display policy.
- The number of fraction digits usually depends on the **currency unit** (e.g., some currencies use 0, 2, or other scales).
- The **monetary decimal separator** and **monetary grouping separator** may differ from those used for ordinary numbers.
- The **¤** pattern (currency sign placeholder) tells `DecimalFormat` to use currency information/symbols; it does not grant an application the right to invent a new currency unit with a single character.

In the demo, to make it obvious the output went through the provider, the formatter uses **Currency USD** while **attaching a simulated Q$ display symbol**. Output:

~~~text
Q$1_234~50
~~~

**Q$ is only a test display label, not an ISO 4217 code or a real currency unit.** Never apply this directly to financial reports or transactions. A real monetary system must bind **Currency** to domain data, choosing the right currency code and display rules per user/contract; never infer transaction currency solely from Locale.

### 3.4. Percentages

**getPercentInstance(locale)** displays a numeric ratio as a percentage. `DecimalFormat`'s percent pattern **multiplies the value by 100 when formatting** and includes a percent sign in the output.

~~~text
Input ratio : 0.125
Output      : 12~5%
Meaning     : 12.5 percent
~~~

**Do not multiply by 100 in the business layer before passing to a Percent NumberFormat** if the input value is already a ratio: doing so produces results 100 times larger than intended. For example, a 15% rate should be stored as **0.15** in standard ratio calculations, and the percent formatter renders it according to locale policy.

When parsing a percentage back to a number, the percent formatter reverses the scaling back to a ratio; verify the parsing contract and precision with your system's data rather than assuming every user input can be parsed simply because it looks like `12.5%`.

## 4. Why Might an SPI Not Be Selected Even After Registration?

**LocaleServiceProvider** allows the runtime to use different sources of locale data.

| Adapter name | Meaning |
| --- | --- |
| **CLDR** | Standard internationalization data from the Unicode Common Locale Data Repository, the default source of modern JDK Reference Implementations |
| **SPI** | **LocaleServiceProvider** implementations supplied by applications/libraries |
| **HOST** | Formatting data based on host OS settings if supported by the JDK/runtime; not available on all platforms |

To tell lookup to **prioritize SPI** before CLDR, pass the JVM option at startup:

~~~bash
java -Djava.locale.providers=SPI,CLDR \
    -cp build/classes demo.app.NumberProviderDemo
~~~

**java.locale.providers** is the system property that controls **adapter lookup order**. With **SPI,CLDR**, if an SPI has a matching service, it is tried first; otherwise, the runtime can continue searching CLDR.

**Do not call System.setProperty("java.locale.providers", ...) after the application has started using locale-sensitive APIs and expect the order to change.** `LocaleServiceProvider` reads/caches the configuration during initialization; JDK docs recommend setting the property on the **java launcher command line**.

### 4.1. CLDR Default and a Useful Negative Test

In modern JDKs, **CLDR** is the default choice when no other adapters are specified. In the demo, the command:

~~~bash
java -Djava.locale.providers=CLDR \
    -cp build/classes demo.app.NumberProviderDemo
~~~

can still produce:

~~~text
serviceDiscovered=true
localeOffered=false
providers=CLDR
~~~

Because **ServiceLoader** directly still sees the descriptor and provider class on the classpath, yet **NumberFormat factories** do not include SPI when the adapter order contains only CLDR.

That is a crucial debugging distinction: **"ServiceLoader found the provider" does not mean "the JDK locale factory selected the provider"**.

In the OpenJDK 24 test, CLDR-only formatting reverted to standard number separators and the runtime locale/region currency code. Do not rely on exact CLDR spacing/currency symbol characters as fixed expected output across all JDK releases, since CLDR data and Unicode locale preferences evolve between versions.

### 4.2. Priority When Providers Overlap on a Locale

If both SPI and CLDR supply a formatter for the same requested locale, the configured adapter order determines which implementation is used. When a product wants its own provider to take precedence, explicitly configure **SPI,CLDR** and test the specific behavior rather than assuming `ServiceLoader` registration alone suffices.

If SPI does not support the requested Locale or a matching Locale in the candidate chain, the runtime can use CLDR. Do not force every general locale through a custom provider; a provider should advertise only the Locales it actually handles.

### 4.3. Differences Between CLDR and JDK Versions

CLDR supplies locale data that is updated over time. Grouping separators, currency symbols, percentage rendering, accounting formats, and locale changes are details that can vary across JDK/CLDR versions.

When writing tests:

- Verify **which provider was selected** via distinctive demo markers and adapter configuration.
- For real monetary amounts, verify rules against the toolchain version your product supports.
- Do not hard-code Unicode spaces, NBSP, currency symbols, or grouping across all JDK vendors/versions unless required by a strict contract.
- Pin the test runtime version when product policy demands byte-identical output.

## 5. Registering NumberFormatProvider via the Java Service Provider Mechanism

For the **classpath/unnamed module**, the provider is a public Java class with a public no-argument constructor, extending `NumberFormatProvider`, inside an artifact containing the registration resource:

~~~text
META-INF/services/java.text.spi.NumberFormatProvider
~~~

**Single-line** content (fully qualified provider class name):

~~~text
demo.spi.DemoNumberFormatProvider
~~~

Java service configuration files are encoded in **UTF-8**. In real projects, this file is typically placed at:

~~~text
src/main/resources/META-INF/services/java.text.spi.NumberFormatProvider
~~~

The build system copies the resource into the JAR/classes directory. The service file must have the **exact abstract service type name**—do not use `NumberFormat`, the client class name, or another annotation name. If artifact shading/packaging renames the class, the descriptor must be updated accordingly.

A **META-INF/services** directory placed mistakenly under the **demo/spi/** package or omitted from the runtime classpath will prevent Java from discovering the provider from the classpath.

### 5.1. Two Distinct Processes

~~~text
(1) Service discovery
META-INF/services/java.text.spi.NumberFormatProvider
                    │
                    ▼
ServiceLoader.finds demo.spi.DemoNumberFormatProvider

(2) Locale service selection
NumberFormat.getNumberInstance(qaa-QA)
                    │
       java.locale.providers=SPI,CLDR ?
                    │
           does provider support locale?
                    │
                    ▼
               NumberFormat
~~~

**Service discovery** answers "Does the JAR declare an implementation?". **Locale service selection** answers "Does the JDK use that implementation for this call?". Both must align.

### 5.2. Packaging with a Named Module

If the provider is packaged as a **named Java module**, use **provides** in the module descriptor instead of relying on a classpath descriptor:

~~~java
// Illustrative module-info.java snippet, not a complete module.
module demo.numberformats {
    provides java.text.spi.NumberFormatProvider
            with demo.spi.DemoNumberFormatProvider;
}
~~~

The provider needs appropriate public/accessibility visibility and must sit on the **module path** used by the runtime to locate modules/services. Configure the launcher/module path properly; do not add a standalone `module-info.java` to the classpath example below.

Both classpath `ServiceLoader` configuration and JPMS `provides` declarations **remain current standard mechanisms**. Choose the packaging approach that fits how your application runs.

## 6. Runnable Java 17+ Example: A Complete NumberFormatProvider

The example uses **Locale.forLanguageTag("qaa-QA")** for demonstration. The symbols do not follow any real country's conventions:

- Grouping separator: **_**
- Decimal separator: **~**
- Demo currency symbol: **Q$**
- Currency object for API verification: **USD**
- Percent sign: **%**

These values are chosen **solely to make it obvious that the provider ran**, not as guidance for real transaction formatting.

### 6.1. Project Structure

~~~text
numberformat-spi-demo/
├── src/
│   └── demo/
│       ├── spi/DemoNumberFormatProvider.java
│       └── app/NumberProviderDemo.java
└── resources/
    └── META-INF/
        └── services/
            └── java.text.spi.NumberFormatProvider
~~~

### 6.2. Provider Class

Create **src/demo/spi/DemoNumberFormatProvider.java** with the following code:

~~~java
package demo.spi;

import java.math.RoundingMode;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.NumberFormat;
import java.text.spi.NumberFormatProvider;
import java.util.Currency;
import java.util.Locale;

public final class DemoNumberFormatProvider extends NumberFormatProvider {
    private static final Locale SUPPORTED = Locale.forLanguageTag("qaa-QA");

    public DemoNumberFormatProvider() {}

    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[] { SUPPORTED };
    }

    private static void requireSupported(Locale locale) {
        if (locale == null) {
            throw new NullPointerException("locale");
        }
        if (!SUPPORTED.equals(locale)) {
            throw new IllegalArgumentException("Unsupported locale: " + locale);
        }
    }

    private static DecimalFormat create(String pattern) {
        DecimalFormatSymbols symbols =
                DecimalFormatSymbols.getInstance(Locale.ROOT);
        symbols.setGroupingSeparator('_');
        symbols.setDecimalSeparator('~');
        symbols.setCurrency(Currency.getInstance("USD"));
        symbols.setCurrencySymbol("Q$");
        symbols.setMonetaryGroupingSeparator('_');
        symbols.setMonetaryDecimalSeparator('~');
        DecimalFormat result = new DecimalFormat(pattern, symbols);
        result.setRoundingMode(RoundingMode.HALF_EVEN);
        return result;
    }

    @Override
    public NumberFormat getNumberInstance(Locale locale) {
        requireSupported(locale);
        return create("#,##0.00");
    }

    @Override
    public NumberFormat getIntegerInstance(Locale locale) {
        requireSupported(locale);
        DecimalFormat result = create("#,##0");
        result.setParseIntegerOnly(true);
        return result;
    }

    @Override
    public NumberFormat getCurrencyInstance(Locale locale) {
        requireSupported(locale);
        return create("\u00A4#,##0.00");
    }

    @Override
    public NumberFormat getPercentInstance(Locale locale) {
        requireSupported(locale);
        return create("#,##0.0%");
    }
}
~~~

### 6.3. Explanation of Design Choices in the Provider

**Public no-arg constructor:** `ServiceLoader`/classpath registration can instantiate the class using the appropriate constructor. The abstract superclass has a protected constructor, and the concrete subclass provides a public constructor.

**getAvailableLocales():** returns a fresh array containing `qaa-QA`. Do not return a static mutable array whose elements could be altered externally.

**requireSupported(...):** checks for null and accepts only exact `qaa-QA`. This is a demo policy; if you want locale extensions or fallback variants, design validation compatible with `isSupportedLocale`/locale lookup rather than blindly copying this equality check.

**create(pattern):** creates a separate **DecimalFormatSymbols**, sets the demo symbols, and creates a **new DecimalFormat**. Do not call **NumberFormat.getNumberInstance(SUPPORTED)** inside the provider's **getNumberInstance(...)**: doing so can call back into the provider itself and cause recursion/stack overflow.

**setGroupingSeparator('_')** and **setDecimalSeparator('~')** configure symbols for ordinary numbers.

**setCurrency(Currency.getInstance("USD"))** attaches a valid `Currency` object. **setCurrencySymbol("Q$")** changes only the rendered symbol in the example. The currency code remains **USD**.

**setMonetaryGroupingSeparator('_')** and **setMonetaryDecimalSeparator('~')** are two critical calls: **currency patterns with the ¤ placeholder can use monetary separators distinct from ordinary separators**. Changing only ordinary grouping/decimal separators can leave currency output using default separators even when regular number output changed. This was observed and verified when running the program on JDK 24.

**setRoundingMode(HALF_EVEN):** demonstrates the rounding policy. For integers, the formatter has a pattern without decimal places; **setParseIntegerOnly(true)** satisfies the integer formatter's parsing policy.

**The get*Instance methods:** each method returns a **new formatter**. They do not store a mutable `DecimalFormat` in a static field and return the same reference to all clients/threads.

**Percent:** the pattern **#,##0.0%** turns ratio `0.125` into `12~5%`; do not pre-multiply the input value.

### 6.4. Client Class Using NumberFormat Factories

Create **src/demo/app/NumberProviderDemo.java**:

~~~java
package demo.app;

import java.math.BigDecimal;
import java.text.NumberFormat;
import java.text.spi.NumberFormatProvider;
import java.util.Arrays;
import java.util.Locale;
import java.util.ServiceLoader;

public final class NumberProviderDemo {
    private static final Locale CUSTOM = Locale.forLanguageTag("qaa-QA");

    public static void main(String[] args) {
        boolean discovered = ServiceLoader.load(NumberFormatProvider.class)
                .stream().anyMatch(p -> p.type().getName()
                        .equals("demo.spi.DemoNumberFormatProvider"));
        System.out.println("serviceDiscovered=" + discovered);
        System.out.println("localeOffered="
                + Arrays.asList(NumberFormat.getAvailableLocales()).contains(CUSTOM));
        System.out.println("providers=" + System.getProperty("java.locale.providers"));

        NumberFormat number = NumberFormat.getNumberInstance(CUSTOM);
        NumberFormat integer = NumberFormat.getIntegerInstance(CUSTOM);
        NumberFormat money = NumberFormat.getCurrencyInstance(CUSTOM);
        NumberFormat percent = NumberFormat.getPercentInstance(CUSTOM);
        System.out.println("number=" + number.format(new BigDecimal("1234567.89")));
        System.out.println("integer=" + integer.format(1234567.6));
        System.out.println("parseIntegerOnly=" + integer.isParseIntegerOnly());
        System.out.println("currency=" + money.format(new BigDecimal("1234.5")));
        System.out.println("currencyCode=" + money.getCurrency().getCurrencyCode());
        System.out.println("percent=" + percent.format(new BigDecimal("0.125")));
        System.out.println("separateInstances="
                + (number != NumberFormat.getNumberInstance(CUSTOM)));
    }
}
~~~

**Why use BigDecimal in the example?** When a number is represented from a decimal string and exact control of the initial value is required, **new BigDecimal("...")** avoids binary representation inaccuracy that can arise from constructing a decimal number as a **double**. Even so, **formatting does not replace financial calculations**, and `BigDecimal` itself still requires rounding/scale/domain policy.

**Why test with unusual symbols?** If `NumberFormat` truly selects the provider, the output will contain **1_234_567~89**, very different from typical CLDR formats. Checking **serviceDiscovered=true** alone is not sufficient to verify the selection path.

### 6.5. Service Provider Configuration File

Create a file at the exact path **resources/META-INF/services/java.text.spi.NumberFormatProvider** with content:

~~~text
demo.spi.DemoNumberFormatProvider
~~~

No **.txt** or **.java** extension. The file contains the **fully qualified class name** of the provider, not of the client. When packaging a JAR, the resource must sit at **META-INF/services/java.text.spi.NumberFormatProvider**.

### 6.6. Compile/Run on Linux, macOS, or Bash

From the **numberformat-spi-demo** directory:

~~~bash
mkdir -p build/classes/META-INF/services

javac -encoding UTF-8 --release 17 \
    -d build/classes \
    src/demo/spi/DemoNumberFormatProvider.java \
    src/demo/app/NumberProviderDemo.java

cp resources/META-INF/services/java.text.spi.NumberFormatProvider \
   build/classes/META-INF/services/

java -Djava.locale.providers=SPI,CLDR \
    -cp build/classes demo.app.NumberProviderDemo
~~~

**Note:** The option **-Djava.locale.providers=SPI,CLDR** belongs to the **java launcher**, not an application argument after the main class name. Place it **before -cp or before the main class** so the JVM reads the configuration at initialization.

If you want to run the demo directly in Maven/Gradle, the resource-processing phase must copy the descriptor to the right output path. Compiling the two Java files while forgetting the service descriptor is not enough.

### 6.7. Compile/Run on Windows PowerShell

Keep the Java source identical; create the output directory, compile, and copy the descriptor:

~~~powershell
New-Item -ItemType Directory -Force build/classes/META-INF/services | Out-Null

javac -encoding UTF-8 --release 17 -d build/classes src/demo/spi/DemoNumberFormatProvider.java src/demo/app/NumberProviderDemo.java

Copy-Item resources/META-INF/services/java.text.spi.NumberFormatProvider build/classes/META-INF/services/

java "-Djava.locale.providers=SPI,CLDR" -cp build/classes demo.app.NumberProviderDemo
~~~

The service descriptor file must be valid UTF-8 text. If you create the descriptor in PowerShell 5.1 instead of copying an existing UTF-8 file, avoid write commands that might add an unwanted BOM; you can use **System.IO.File.WriteAllText** with **UTF8Encoding(false)**.

### 6.8. Exact Verified Stdout

Running the exact command with **SPI,CLDR** on OpenJDK 24.0.2:

~~~text
serviceDiscovered=true
localeOffered=true
providers=SPI,CLDR
number=1_234_567~89
integer=1_234_568
parseIntegerOnly=true
currency=Q$1_234~50
currencyCode=USD
percent=12~5%
separateInstances=true
~~~

**These are the exact 10 lines of stdout**, verified line by line after compiling with **--release 17**.

Key takeaways:

- **serviceDiscovered=true**: `ServiceLoader` found the registered provider.
- **localeOffered=true**: in the active configuration, `NumberFormat.getAvailableLocales` includes `qaa-QA`.
- **providers=SPI,CLDR**: the adapter list prioritizes SPI.
- **number**: custom grouping and ordinary decimal separators work.
- **integer**: input is rounded to an integer per the pattern and policy.
- **parseIntegerOnly=true**: the integer formatter supports integer-only parsing.
- **currency**: custom monetary grouping/decimal separators and the demo symbol work.
- **currencyCode=USD**: the currency code on the `Currency` object remains USD.
- **percent**: the input ratio `0.125` is multiplied by 100 on display.
- **separateInstances=true**: two factory calls returned distinct `NumberFormat` objects in the verification run, following the rule against sharing mutable formatters.

## 7. Negative Test: Provider Discovered but Not Selected

Run the same compiled classes and the same service descriptor, changing only the **adapter configuration**:

~~~bash
java -Djava.locale.providers=CLDR \
    -cp build/classes demo.app.NumberProviderDemo
~~~

In PowerShell:

~~~powershell
java "-Djava.locale.providers=CLDR" -cp build/classes demo.app.NumberProviderDemo
~~~

In the OpenJDK 24.0.2 test, the first three lines:

~~~text
serviceDiscovered=true
localeOffered=false
providers=CLDR
~~~

The number/currency/percent lines used CLDR formatting instead of the provider's **_** and **~** rules. In this particular run, standard numbers printed as **1,234,567.89**, while currency came from CLDR data for region QA rather than the demo **Q$** symbol.

**Do not treat the entire CLDR-only stdout as a fixed golden output across JDK versions**: currency symbols, spacing, and locale data can change. What needs to be proven is that **the service descriptor exists**, **ServiceLoader still sees the provider**, yet **the adapter list excludes SPI so NumberFormat factories do not use that provider**.

### 7.1. When to Use a Separate JVM

The **java.locale.providers** property is processed during locale service initialization. To compare `SPI,CLDR` and `CLDR`-only, launch **two separate java processes**, as in the two commands above. Do not attempt to change `System.setProperty` within the same process and treat the result as strong evidence, because the adapter order may already be cached.

### 7.2. How to Diagnose When Output Lacks Demo Markers

Check in order:

1. Does **META-INF/services/java.text.spi.NumberFormatProvider** exist?
2. Does the descriptor contain the exact **demo.spi.DemoNumberFormatProvider** without a BOM/stray characters that break parsing?
3. Are the provider class and its dependencies on the runtime classpath/module path visible to the **system classloader**?
4. Does **java.locale.providers** include **SPI** and was it set at startup?
5. Is the **Locale** passed to the factory exact **qaa-QA**, rather than defaulting to `en-US`/`vi-VN`?
6. Do the provider's **getAvailableLocales()** and **isSupportedLocale(...)** agree on advertising the Locale?
7. Does the code call **NumberFormat.getNumberInstance(CUSTOM)** or accidentally call the zero-argument overload using the default **Locale.Category.FORMAT**?
8. Does another adapter listed before SPI provide that Locale?
9. Are there classloader/module boundaries, duplicate services, or does the provider lack a valid constructor?
10. Was the result produced from the current build artifact rather than stale output from an old compile?

## 8. Formatting, Parsing, and Rounding Policy

### 8.1. NumberFormat Is Used for Both Formatting and Parsing

**NumberFormat.format(number)** produces a locale-formatted string. **NumberFormat.parse(text)** parses according to the formatter's syntax and can return a **Number** whose concrete type depends on the implementation.

Do not assume:

- Every provider returns **DecimalFormat**.
- Every parser consumes the entire input string.
- A value formatted to 2 decimal places can exactly recover the entire original input.
- A percent formatter parses identically to a standard number formatter.
- Grouping separators, currency signs, and whitespace can be ignored across different locales when parsing.
- Currency codes can be extracted accurately solely by parsing display text when symbols are ambiguous.

If you need to **verify that the entire input was parsed**, use **ParsePosition**:

~~~java
// Illustrative snippet; requires importing java.text.NumberFormat, ParsePosition.
ParsePosition pos = new ParsePosition(0);
Number parsed = formatter.parse(input, pos);

boolean complete = parsed != null
        && pos.getIndex() == input.length()
        && pos.getErrorIndex() < 0;
~~~

**formatter** and **input** must be supplied by the program. The snippet above only illustrates how to check that the parser did not stop mid-string while reporting partial success.

### 8.2. DecimalFormat and BigDecimal

If you actually have a **DecimalFormat** and want to parse decimal data as `BigDecimal` per that implementation's contract, you can configure:

~~~java
// Illustrative snippet; does not apply if the returned type is not DecimalFormat.
if (formatter instanceof DecimalFormat decimal) {
    decimal.setParseBigDecimal(true);
}
~~~

Do not cast **NumberFormat** to `DecimalFormat` unconditionally: an SPI may return a different `NumberFormat` subclass. When formatting currency in real code, **BigDecimal** should be paired with **Currency** and the domain's scale/rounding rules rather than letting formatting decide transaction amounts.

### 8.3. Rounding Mode and Fraction Digits

**NumberFormat.setMaximumFractionDigits(...)**, **setMinimumFractionDigits(...)**, and **setRoundingMode(...)** (if supported by the implementation) can alter the output. Those settings control **rounding for display** and do not mutate the underlying `BigDecimal` value.

With integer types, tie cases like **2.5** and **3.5** help test `HALF_EVEN`: the nearest even integers are **2** and **4**, respectively. Avoid using `double` representation directly for exact monetary requirements whenever possible, especially when accumulating operations across multiple steps.

### 8.4. Percent Input Is a Ratio, Not a Pre-Multiplied Percentage

If business data stores **0.125** for 12.5%, pass it directly to the percent formatter. If an API gives you **12.5** meaning "12.5 percent", normalize the semantics before formatting rather than calling **getPercentInstance().format(12.5)** and expecting `12.5%`.

Use the field contract documentation to distinguish them:

| Field | Meaning | Value passed to Percent NumberFormat |
| --- | --- | --- |
| `ratio` | 0.125 = 12.5% | **0.125** |
| `percentPoints` | 12.5 = 12.5 percentage points | Convert to **0.125** to display 12.5% |
| `integerPercent` | 15 = 15% | Convert to **0.15** per business rules |

## 9. Monetary Symbols Are Not Ordinary Symbols

This is a detail that trips up even developers familiar with `DecimalFormat`.

**DecimalFormatSymbols** provides:

| API | Role |
| --- | --- |
| **setGroupingSeparator(char)** | Grouping separator for ordinary numbers |
| **setDecimalSeparator(char)** | Decimal separator for ordinary numbers |
| **setMonetaryGroupingSeparator(char)** | Grouping separator for monetary format |
| **setMonetaryDecimalSeparator(char)** | Decimal separator for monetary format |
| **setCurrency(Currency)** | Attaches the `Currency` object |
| **setCurrencySymbol(String)** | Sets the currency symbol for display |
| **setInternationalCurrencySymbol(String)** | Sets the international currency code per contract; be careful with supplied values |

With pattern **¤#,##0.00**, `DecimalFormat` may use **monetary** symbols rather than ordinary number symbols. That explains why setting only ordinary separators can produce **number=1_234_567~89** while currency still shows **1,234.50**.

In the example provider, **both ordinary and monetary separators** were configured, so currency output renders **Q$1_234~50** as required by the test.

**Do not equate setCurrencySymbol with setCurrency.** Changing the symbol does not change the ISO metadata of the `Currency` object. A payment system must never infer exact monetary amounts/currencies from a display string with an arbitrary symbol.

### 9.1. Currency Symbols May Not Be Unique

The **$** sign can be used for multiple currencies. A UI formatter may use localized symbols, country-prefixed symbols, or ISO codes to avoid ambiguity. The choice must follow the product contract, for example when displaying multiple currencies on the same screen.

Some currencies have **0 fraction digits** per ISO rules; many business domains have custom rules. Do not hard-code 2 decimal places for every `Currency`. The demo uses USD and two digits to verify the SPI, not as a general financial formatter.

### 9.2. When a Locale Has Unicode Extensions

A Locale can carry **nu** for numbering system, **rg** for region override, **cf** for currency format style, or **cu** for currency type. Runtime support for each extension depends on the provider/data; you cannot assume every implementation understands every value.

If a `NumberFormatProvider` intends to support extensions thoroughly, it should:

- Inspect the base Locale and extensions deliberately in **isSupportedLocale**.
- Not silently ignore a currency override if the contract promised to honor it.
- Read/apply numbering system, currency selection, and rounding accurately.
- Include tests for unsupported extensions to verify the chosen error/fallback behavior.

## 10. Stateless Provider Rules, Thread Safety, and Lifecycle

**NumberFormat** and **DecimalFormat** expose setters, making formatters mutable objects. In a multi-threaded application:

- Do not share a single static **DecimalFormat** across threads that call `format` and mutate configuration.
- On each factory call, the provider returns a **new formatter** per contract.
- The provider class itself may be reused by the runtime. The provider should hold **no shared mutable state across requests**, or must synchronize/design for thread safety when unavoidable.
- When caching immutable metadata or templates, keep the cached data immutable; never return the same mutable `DecimalFormat` from a cache.
- Do not let the service constructor or setup trigger unnecessary side effects depending on invocation timing, host locale, or network.
- If a custom `NumberFormat` subclass overrides `format`/`parse`, ensure its basic overloads, rounding/parse settings, and semantics stay consistent.
- If considering **clone()** for formatters, verify the specific implementation and ownership; creating a new instance is usually easiest to control in this example.

A provider is not a place to store per-user/session business state. It supplies a **formatting strategy**, and should not retain transaction amounts or personal information in mutable singleton state.

## 11. Distinguishing NumberFormatProvider from Related SPIs

Within package **java.text.spi**, there are providers for different areas of internationalization:

| SPI | Responsibility |
| --- | --- |
| **NumberFormatProvider** | Creates formatters for number/integer/currency/percent |
| **DecimalFormatSymbolsProvider** | Supplies symbol sets for `DecimalFormat` by Locale |
| **DateFormatProvider** | Creates `java.text` date/time formatters |
| **DateFormatSymbolsProvider** | Supplies symbols for date/time formatting |
| **CollatorProvider** | Supplies locale-sensitive text comparison/sorting |
| **BreakIteratorProvider** | Supplies paragraph/character/word/sentence boundary iterators |
| **CurrencyNameProvider** | Supplies currency names/symbols by Locale |
| **LocaleNameProvider** | Supplies display names for Locale components |

**Changing symbols is not equivalent to implementing a full NumberFormatProvider.** If you only need to alter a currency symbol or decimal separator in a single formatter, first consider configuring **DecimalFormatSymbols** locally. If you want to supply symbols at the system factory level, **DecimalFormatSymbolsProvider** is the right role.

**CurrencyNameProvider** affects currency names/symbols for a Locale; it does not replace `NumberFormatProvider` for creating formatters with rounding, grouping, or percent semantics.

Likewise, **NumberFormatProvider** does not decide the application's user **Locale** selection order; locale resolution/selection policy is a separate concern.

## 12. Classpath Packaging, JARs, and JPMS

### 12.1. What Does a Provider JAR Typically Contain?

~~~text
demo-numberformats.jar
├── demo/spi/DemoNumberFormatProvider.class
└── META-INF/services/java.text.spi.NumberFormatProvider
~~~

In a real project, classes in the JAR will have additional dependencies if the provider relies on other libraries. The JDK needs the **system classloader** to see the relevant service provider when locale service lookup occurs.

A descriptor can contain multiple provider class names (one per line), though you must avoid duplicate names/resources when shading multiple JARs. If different JARs register multiple implementations of the same service for the same Locale, selection must be tested and governed by an explicit packaging/order policy.

### 12.2. When Should You Create a Dedicated Module?

If using JPMS, a module can declare the service:

~~~java
module demo.numberformats {
    provides java.text.spi.NumberFormatProvider
            with demo.spi.DemoNumberFormatProvider;
}
~~~

This is an **illustrative module descriptor snippet**, excluding the full structure of a modular application. Add dependencies/module path and appropriate launch flags in your project. **Do not** add **META-INF/services** to a named module and omit the module declaration if you intend to use the standard modular service mechanism.

### 12.3. Why Test the Built Artifact, Not Just Class Sources?

When running from an IDE, the class output directory may happen to contain the descriptor in the right folder. When packaging a JAR, resource copying or shading steps can drop the descriptor. Result: the Java classes compile, yet `ServiceLoader` can no longer find the provider.

Inspect the packaged artifact with an appropriate tool, for example:

~~~bash
jar tf demo-numberformats.jar
~~~

You must see **META-INF/services/java.text.spi.NumberFormatProvider** or a properly built module declaration. Do not treat "compiler reported no errors" as proof that service registration works.

## 13. Common Errors and How to Fix Them

| Symptom | Possible cause | Check/fix |
| --- | --- | --- |
| **serviceDiscovered=false** | Missing descriptor, wrong path/class name, or classloader cannot see provider | Inspect `META-INF/services` in artifact, package, and constructor |
| `ServiceLoader` finds provider but formatting does not change | Adapter list omits `SPI` or uses another priority order | Run with **-Djava.locale.providers=SPI,CLDR** at startup |
| **localeOffered=false** in `NumberFormat.getAvailableLocales` | SPI not selected at runtime | Check `java.locale.providers` and service metadata |
| Factory returns standard separators instead of demo separators | Provider not selected, wrong Locale, or higher-priority data adapter | Check requested Locale, SPI order, and output |
| **ServiceConfigurationError** | Provider class cannot be loaded, constructor error, or invalid descriptor | Inspect stack trace, public class/constructor, runtime dependencies |
| **IllegalArgumentException: Unsupported locale** | Factory called directly or runtime passed a Locale outside provider's validation assumptions | Check `getAvailableLocales`/`isSupportedLocale`/locale extensions |
| **NullPointerException** in provider | Null Locale or required configuration is null | Validate locale/options; never return null formatter |
| **StackOverflowError** when creating formatter | Provider calls back into `NumberFormat.get*Instance` for the same locale | Construct the implementation directly to avoid recursive factory calls |
| Standard numbers use demo separators but currency does not | Monetary separators not configured | Call `setMonetaryGroupingSeparator` and `setMonetaryDecimalSeparator` |
| Percentage is 100x too large | Caller multiplied by 100 before passing to percent formatter | Pass ratios like `0.125` for 12.5% |
| Currency code is not the display symbol | Confusing symbol with `Currency` object | Check `getCurrency().getCurrencyCode()`, symbol, and domain |
| Inconsistent output across threads | Shared mutable formatter | Factory returns a new object; manage caching/thread safety |
| Unit tests differ across JDKs | CLDR/currency symbols/spacing or rounding config differs | Pin toolchain/test data; avoid snapshotting uncontrolled host output |
| Parse stops mid-input but returns a `Number` | Lenient parser or unverified consumed length | Use `ParsePosition`/full-consumption validation |
| Integer format parses fractional part | `parseIntegerOnly` not set | Configure and test `getIntegerInstance` |
| Descriptor has BOM or wrong encoding | Service file not valid UTF-8 format | Save descriptor as valid UTF-8 without BOM |
| Provider works in IDE but fails in JAR | Descriptor dropped during packaging or missing dependency | Check JAR contents, module/classloader |
| Fails for Locales with extensions | Provider only checks exact `equals` | Design `isSupportedLocale` + factory for extensions/fallback |
| Using `NumberFormat` for financial transactions | Confusing display with real monetary amounts and rounding | Store exact `BigDecimal`/`Currency` per domain; format only for UI |

### 13.1. Step-by-Step Debugging Order

1. Check **Locale.forLanguageTag(...).toLanguageTag()** of the request.
2. Verify the descriptor with **ServiceLoader.load(NumberFormatProvider.class)**.
3. Check whether `NumberFormat.getAvailableLocales()` includes the demo Locale when SPI is configured.
4. Print **System.getProperty("java.locale.providers")** (without logging sensitive data).
5. Confirm the JVM was launched with **SPI,CLDR** before locale services initialized.
6. Compare distinctive sample output, e.g. **1_234_567~89**.
7. If currency is wrong, check `MonetaryDecimal`/`GroupingSeparator` and the `Currency` object.
8. If percent is wrong, check ratio vs. `percentPoints` semantics.
9. If parsing fails, check symbols, rounding, `parseIntegerOnly`, and full consumption.
10. If it happens only in deployment, inspect JAR/modules, system classloader, and provider dependencies.
11. Re-run on the same JDK version with a clean build output to eliminate stale artifacts.

## 14. When Should You Not Create a Custom NumberFormatProvider?

Not every formatting requirement calls for an SPI.

**Only displaying numbers/currencies/percentages for standard Locales:** use the built-in factories:

~~~java
// Illustrative code snippet.
Locale locale = Locale.forLanguageTag("vi-VN");
NumberFormat number = NumberFormat.getNumberInstance(locale);
NumberFormat money = NumberFormat.getCurrencyInstance(locale);
NumberFormat percent = NumberFormat.getPercentInstance(locale);
~~~

**Only tweaking a single formatter:** obtain a `NumberFormat` and use supported setters or construct a local `DecimalFormat` + `DecimalFormatSymbols` without affecting the entire JVM.

**Wanting to change number symbols per Locale across the runtime:** look into **DecimalFormatSymbolsProvider**, while still weighing adapter order and side effects for shared libraries.

**Wanting to change monetary calculation rules:** `NumberFormatProvider` is not enough. Monetary amounts, currencies, rounding/tax/FX rates, and financial policies require business-layer implementations with dedicated tests. `NumberFormat` is responsible only for representation and parsing.

**Wanting to format non-Number data types:** build a domain-specific formatter instead of forcing everything into `NumberFormatProvider`.

**Wanting to support standard existing locales:** check the current JDK's CLDR data first; do not copy a local format snapshot into a new provider unless there is a genuine override requirement.

## 15. Practice Exercises

1. Change the number pattern from **#,##0.00** to **#,##0.000** and re-run, checking the fractional part of `1234567.89`.
2. Try formatting `2.5` and `3.5` with the integer formatter; explain `HALF_EVEN` and how it differs from truncation.
3. Change **0.125** to **0.075** with the Percent `NumberFormat`. Predict the output from the pattern and rounding.
4. Intentionally remove both **setMonetaryGroupingSeparator** and **setMonetaryDecimalSeparator**. Compare currency output with number output and explain why they differ.
5. Run one JVM with **SPI,CLDR** and another with **CLDR**. Write a regression test proving `ServiceLoader` can discover the provider even when the factory does not select it.
6. Update **getAvailableLocales()** to advertise an additional Locale without updating `requireSupported`; observe the error to understand consistency between discovery and factory behavior.
7. Write tests for a null Locale, an unsupported Locale, and a Locale with a Unicode extension, then implement a suitable handling contract (instead of only exact `equals`).
8. Add a **DecimalFormatSymbolsProvider** and explain how it differs from `NumberFormatProvider`; do not assume the JDK automatically uses both without SPI configuration.
9. Package the provider into a JAR and verify **META-INF/services/java.text.spi.NumberFormatProvider** is inside the archive.
10. Convert the provider to a named module, declare **provides**, and run via a separate module path; verify service discovery.
11. Write a `ParsePosition` test ensuring a numeric string with trailing characters is not treated as a full successful parse.
12. Write a use case displaying prices in multiple currencies; distinguish `Currency` code, symbol, and viewer's Locale.

## 16. Production Checklist

- [ ] Need for SPI is clear; if formatting is only needed in one place, use a local formatter.
- [ ] `NumberFormatProvider` advertises Locales accurately and consistently across all factory methods.
- [ ] Has a public no-arg constructor and valid classpath service registration or valid `provides` in a named module.
- [ ] JVM adapter order is configured at startup when SPI needs priority.
- [ ] Tests prove **the factory actually selects the provider**, not just that `ServiceLoader` sees the class.
- [ ] `getNumberInstance`, `getIntegerInstance`, `getCurrencyInstance`, and `getPercentInstance` all behave correctly.
- [ ] Integer formatting/parsing complies with rounding and parse-integer policies.
- [ ] Percent input has clear ratio semantics; never multiplied by 100 twice.
- [ ] `Currency` object, symbol, fraction digits, and monetary separators are handled properly.
- [ ] Test currency symbols like `Q$` are never used as real currency metadata.
- [ ] Locale extensions/candidate fallback and unsupported Locales have clear contracts.
- [ ] Factory returns a new formatter or an object with a clear thread-safety contract, never sharing a mutable `DecimalFormat`.
- [ ] Provider does not call back into the same `NumberFormat` factory causing recursion.
- [ ] Formatted output is never used as the source for monetary calculations.
- [ ] Tests separate provider-controlled formatting from JDK-release-dependent CLDR output.
- [ ] Classpath/JAR/module metadata is verified in the final artifact.
- [ ] No obsolete or unsupported adapter options or provider mechanisms are used.

## Conclusion

**NumberFormatProvider** is the standard **Locale SPI** extension point for `NumberFormat` factories. A proper implementation must **advertise Locales**, construct **four formatters** with appropriate semantics, register the provider for runtime discovery, and place **SPI** in the adapter lookup order when `NumberFormat` factories should actually use it.

Standard numbers, integers, currencies, and percentages each have distinct contracts: **grouping/decimal symbols**, **rounding + parseIntegerOnly**, **Currency + monetary symbols**, and **multiplying ratios by 100 when formatting percentages**. In modern Java, you must also account for **CLDR/SPI priority**, locale extensions, startup caching behavior, classpath/module deployment, and thread safety when multiple threads perform formatting concurrently.

**Current Official Documentation:**

- [NumberFormatProvider — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/spi/NumberFormatProvider.html)
- [LocaleServiceProvider — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html)
- [NumberFormat — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html)
- [DecimalFormat — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DecimalFormat.html)
- [DecimalFormatSymbols — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DecimalFormatSymbols.html)
- [Currency — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Currency.html)
- [ServiceLoader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html)