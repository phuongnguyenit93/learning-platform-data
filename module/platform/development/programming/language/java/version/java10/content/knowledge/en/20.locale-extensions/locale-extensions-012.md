# Impact of JDK-Provided Localization Data (Java 10+)

## 1. Why Can the Same `Locale` Produce Different Formatting Results?

When writing Java applications for multiple languages and countries, we commonly pass a `java.util.Locale` to a formatter:

```java
var locale = java.util.Locale.forLanguageTag("vi-VN");
var number = java.text.NumberFormat.getNumberInstance(locale);
System.out.println(number.format(1234567.5));
```

This snippet clearly expresses: **format a number for a user preferring Vietnamese in Vietnam**. However, `Locale.forLanguageTag("vi-VN")` **does not contain a frozen copy of all number formatting rules**. It primarily represents a *localization identifier/preference*. Formatting patterns, symbols, month names, week-start rules, currency names, and many other display strings are retrieved by JDK services from **locale data**.

The key point of this lesson is: **source code, inputs, and `Locale` can remain identical, yet output strings can change when the JDK, CLDR dataset, locale provider configuration, or runtime image changes.** This is not necessarily a bug; often it reflects updates to local conventions.

For example, on a JDK with appropriate CLDR data:

```text
en-US: 1,234,567.5
vi-VN: 1.234.567,5
```

These strings are **illustrations of regional formatting differences**; they are not a promise that every JDK version, every provider, and every configuration will forever emit those exact separators.

This lesson helps you understand:

- **What information** `Locale` supplies and which parts are **determined by JDK data**.
- What CLDR is, and why **JEP 252** and **JEP 314** matter when studying Java 10.
- Affected APIs such as `NumberFormat`, `DateTimeFormatter`, `Currency`, `WeekFields`, and `Locale.getDisplayName`.
- The roles of `CLDR`, `HOST`, `SPI`, the `jdk.localedata` module, and runtimes built with `jlink`.
- How to upgrade JDKs without turning **user-facing display strings** into brittle, rigid data protocols.
- How to test differences with a Java 17+ program and manage version-related risks.

**Module Special Note:** Only Java mechanisms **still applicable today** are recommended. Removed locale data configurations are mentioned solely **to avoid using them**, not as current solutions.

## 2. Distinguishing `Locale`, Locale Data, and Locale-Sensitive Services

Three conceptual layers are frequently conflated:

| Layer | Example | Responsibility |
| --- | --- | --- |
| **Localization identifier** | `Locale.forLanguageTag("vi-VN")` | Expresses language, script, region, and Unicode locale extensions; a Java object |
| **Localization data source** | **Unicode CLDR** data bundled in the JDK | Supplies rules, symbols, name patterns, and formats by language and region |
| **Data-applying API** | `NumberFormat`, `DateTimeFormatter`, `Currency`, `WeekFields` | Uses Locale and locale data to format, parse, or resolve a rule |

Diagram:

```text
             Locale("vi-VN-u-fw-mon")
                         |
                         v
         Locale-sensitive Java API
       /           |              \
NumberFormat  DateTimeFormatter  WeekFields
       \           |              /
        \          v             /
      Locale data supplied by JDK/provider
             (CLDR, HOST, SPI...)
                         |
                         v
       Selected display string / rule
```

### 2.1. `Locale` Is Not a CLDR Data Table

`Locale` holds fields such as:

- language: `vi`, `en`, `ja`;
- script: `Latn`, `Cyrl`;
- region: `VN`, `US`, `JP`;
- extensions, such as Unicode `-u-fw-mon` or `-u-cu-eur`.

`Locale` is an **immutable** object. Methods like `getLanguage()`, `getCountry()`, and `toLanguageTag()` reveal the stored identifier. However, they **do not themselves return** thousands-grouping rules, month naming conventions, or every value used by a formatter.

Example:

```java
var locale = java.util.Locale.forLanguageTag("vi-VN");
System.out.println(locale.getLanguage());    // vi
System.out.println(locale.getCountry());     // VN
System.out.println(locale.toLanguageTag());  // vi-VN
```

Those results are relatively stable under the `Locale` contract, whereas `NumberFormat.getInstance(locale).format(...)` additionally depends on service data and implementation.

### 2.2. Locale Data Is More Than Translations

Beyond vocabulary such as weekday and month names, locale data can include:

- date, time, number, and currency patterns;
- decimal points, digit grouping separators, percent signs;
- currency presentation styles and localized currency names;
- first day of week and minimal days in the first week;
- localized language and country names;
- regional rules tied to Unicode locale extensions.

**Not every service in the JDK uses the exact same dataset or provider.** For instance, the supported locales for `NumberFormat` do not necessarily match every other service. Text segmentation and collation algorithms have data-source nuances in each JDK. You should not claim "CLDR governs all localization behavior of every Java class."

## 3. CLDR and Its Relationship to Java 10

**CLDR (Common Locale Data Repository)** is a localization data project of the Unicode Consortium supplying data across many software ecosystems. Modern JDKs bundle CLDR data to implement many locale-sensitive services in Java.

### 3.1. JEP 252: CLDR Became the Default Data Source in Java 9

**JEP 252 — Use CLDR Locale Data by Default** was implemented in **JDK 9**. This change meant affected APIs began prioritizing the CLDR dataset rather than the legacy JDK locale data kept for backward compatibility with earlier releases.

This directly impacts Java 10 code: **Java 10 already runs in the era where CLDR is used by default**. Therefore, when migrating an older application to Java 10, the same date/time/number formatting code can produce different output than Java 8.

Possible differences include:

- decimal or grouping separators;
- ordinary spaces vs. other Unicode whitespace characters;
- date/month wording or date separators;
- capitalization, abbreviations, region/currency names;
- locale-sensitive patterns used when **parsing** date or number strings.

**Do not treat data changes as an excuse to "hardcode" every display string.** CLDR is updated to reflect local conventions more accurately. Rather than clinging to old output, separate **UI locales** clearly from **machine data formats**.

### 3.2. JEP 314: Java 10 Expanded Support for Unicode Locale Extensions

**JEP 314 — Additional Unicode Language-Tag Extensions** was delivered in **JDK 10**. It increased support for these Unicode locale keywords in relevant APIs:

| Key | Effect | Representative API |
| --- | --- | --- |
| `cu` | Currency type | `Currency.getInstance(Locale)` |
| `fw` | First day of week | `WeekFields.of(Locale)` |
| `rg` | Region override | `Currency`, `NumberFormat`, `WeekFields`, and services applying regional data |
| `tz` | Time zone | `DateFormat` and supporting time formatters |

Two keys—`ca` (calendar) and `nu` (numbering system)—already had support in relevant APIs **prior to Java 10**.

These are **two distinct stories**:

- **JEP 252**: changed the **default locale data source**, introduced in Java 9.
- **JEP 314**: expanded how certain APIs **interpret Unicode locale extensions**, introduced in Java 10.

Example:

```java
var euro = java.util.Locale.forLanguageTag("en-US-u-cu-eur");
var ukRegion = java.util.Locale.forLanguageTag("en-US-u-rg-gbzzzz");
var monday = java.util.Locale.forLanguageTag("en-US-u-fw-mon");

System.out.println(
        java.util.Currency.getInstance(euro).getCurrencyCode());    // EUR
System.out.println(
        java.util.Currency.getInstance(ukRegion).getCurrencyCode()); // GBP
System.out.println(
        java.time.temporal.WeekFields.of(monday).getFirstDayOfWeek());
// MONDAY
```

These are illustrative statements inside a method and can run with corresponding imports or fully qualified class names. The complete program is in section 11.

With `rg-gbzzzz`, `Locale.getCountry()` remains `US` if the base tag is `en-US`; a **service** can use region override `GB` to look up relevant data. **Do not confuse overriding data with mutating the region property of the `Locale` object.**

### 3.3. Do Not Equate "Java Supports a Keyword" with "Every API Supports It"

`Locale.forLanguageTag(...)` can store a syntactically valid `-u-...` extension, yet a formatter is only responsible for applying keys declared in its contract.

For instance, `fw-mon` pertains to first day of week and `WeekFields`; it does not make `Currency.getInstance` return another currency. `cu-eur` can affect currency without changing the server's time zone. `Locale` itself **does not verify that every Unicode type has active execution data**.

## 4. Why Does CLDR Data Differ Across JDK Releases?

JDKs can bundle different CLDR versions. According to the table in the Java SE 27 `LocaleServiceProvider` Javadoc:

| JDK Release | CLDR Version Used in Corresponding Release |
| --- | --- |
| JDK 10 | CLDR 29 |
| JDK 11 | CLDR 33 |
| JDK 17 | CLDR 39 |
| JDK 21 | CLDR 43 |
| JDK 25 | CLDR 47 |
| JDK 26 | CLDR 48 |
| JDK 27 | CLDR 48.2 |

This table is a **version snapshot as of the Java 27 documentation**, not a rule that all future updates will forever keep the same CLDR version. To inspect a specific environment, consult the release notes/Javadoc of **the exact JDK you deploy**.

### 4.1. Changes Likely to Affect Output

CLDR can update:

- new locale data and coverage for regions;
- language, country, city, or time-zone names;
- date/time patterns, AM/PM markers, spacing usage;
- digit grouping, separators, digit counts, or currency symbols;
- first-day-of-week rules and related calendar info.

Practical example: a CLDR update may replace an ordinary space with a **narrow no-break space** (U+202F) in a formatted date/time string. They may **look almost identical** on screen yet **fail `String.equals`** or break parsers expecting the old space character.

A test like:

```java
// Expecting an exact localized formatted string,
// including separators and spaces:
assertEquals("...", formatter.format(date));
```

is only a **test-pattern illustration**, not a standalone runnable example. It easily becomes brittle if CLDR output is treated as a permanent string contract. When you must verify exact UI output, pin the test environment (JDK/provider/locale versions) and update snapshots deliberately when upgrading runtimes.

### 4.2. JDK 27 Shows That Data Continues to Evolve

JDK 27 (released September 2026) integrates **CLDR 48.2**. Release notes document data updates that can affect **Date/Time/Number formats**, alongside new regional data or fixes.

Therefore, do not rely on the reasoning: "Java 10 code still compiles, so formatted strings on Java 27 must match Java 10 identically." **API compatibility** does not guarantee **data compatibility** for all localization-dependent strings.

## 5. Locale Data Sources in Modern JDKs

The JDK can use multiple **locale service providers**. For Oracle JDK 27, the documentation lists three primary sources:

| Provider | Data Source | When Appropriate |
| --- | --- | --- |
| `CLDR` | Unicode CLDR data bundled in the JDK | **Default** for supporting services; suitable for standard i18n needs |
| `HOST` | Host OS locale settings | When the app intentionally reflects OS customizations and the provider/platform supports it |
| `SPI` | `LocaleServiceProvider` implemented by app/library | When custom localization data must be supplied via the proper SPI mechanism |

**Note on `HOST`:** support scope is platform-dependent. Oracle JDK 27 documentation lists `HOST` on Windows and macOS; do not assume a Linux deployment has this provider with equivalent behavior.

### 5.1. Configuring `java.locale.providers`

The `java.locale.providers` system property specifies the **data-source search order**, for example:

```bash
java "-Djava.locale.providers=CLDR" LocaleDataDemo
```

With JDK 27, **the default is equivalent to `CLDR`**. The command above explicitly demonstrates the choice, though it is unnecessary when accepting the default.

If an application installs a custom SPI provider:

```bash
java "-Djava.locale.providers=SPI,CLDR" YourApplication
```

`YourApplication` here is an **illustrative class name for a real application**, not a class in the sample program. The command succeeds only when the application, classpath/modulepath, and service provider are configured properly.

With `SPI,CLDR`: the JDK checks `SPI` for an appropriate service first; if none matches that request, it continues searching `CLDR`. This configuration does **not** mean "every API is forced to use the same provider" or "`SPI` always overrides every format."

**Configure the provider at JVM startup.** Do not call `System.setProperty("java.locale.providers", ...)` mid-execution expecting already-created formatters or cached data to reconfigure themselves.

### 5.2. Do Not Recommend `JRE`/`COMPAT` in Current Applications

Older JDKs included a pre-CLDR compatibility locale provider named `JRE` / `COMPAT`. **JDK 23 removed that legacy data**. Specifying `java.locale.providers=JRE` or `COMPAT` **is no longer a way to restore legacy data in JDK 23+**.

If a project depended on old locale behavior, the modern path is:

- identify which outputs/patterns are **actual business contracts**;
- use formatters with **explicit rules** for formats that must stay fixed;
- provide a **custom locale service provider** if a proprietary i18n scheme is required;
- run compatibility tests on the target runtime.

**Do not advise learners to use removed flags as a long-term workaround.**

### 5.3. Provider Selection Is Not Locale Selection

`java.locale.providers=CLDR` only chooses the **preferred data source**. It does not turn every request into `Locale.US` or `Locale.VIETNAM`. Callers must still pass an appropriate `Locale` to services.

Likewise, `Locale.setDefault(...)` alters the process's default Locale within its scope; it is not a way to select a CLDR version. In a multi-user server application, **pass an explicit Locale per request** instead of mutating a shared default for all requests.

## 6. Which APIs Are Affected by Locale Data?

### 6.1. `NumberFormat` and `DecimalFormatSymbols`

`NumberFormat.getNumberInstance(locale)` uses data such as decimal separator, digit grouping, and number display rules. `NumberFormat.getCurrencyInstance(locale)` additionally incorporates currency conventions.

```java
var us = java.text.NumberFormat.getNumberInstance(
        java.util.Locale.US);
var vn = java.text.NumberFormat.getNumberInstance(
        java.util.Locale.forLanguageTag("vi-VN"));

System.out.println(us.format(1234567.5));
System.out.println(vn.format(1234567.5));
```

Specific output strings should be viewed as **observed output on the runtime in use**. Separators can change when providers or CLDR upgrade. If you need to inspect invisible characters closely, print each Unicode code point of the formatted string rather than eyeballing it.

`DecimalFormatSymbols.getInstance(locale)` supplies symbols such as decimal separator, grouping separator, or digit characters; it too is affected by the locale data source. If a protocol design demands a fixed `.` decimal point, **do not use localized `NumberFormat` output as a machine format**.

### 6.2. `DateTimeFormatter` with Localized Formats

`java.time.format.DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)` selects a date pattern by locale.

```java
var date = java.time.LocalDate.of(2026, 11, 7);
var formatter = java.time.format.DateTimeFormatter
        .ofLocalizedDate(java.time.format.FormatStyle.LONG)
        .withLocale(java.util.Locale.forLanguageTag("vi-VN"));

String displayed = formatter.format(date);
```

This snippet is illustrative inside a method with corresponding imports or qualified names.

One JDK release might render this date with one Vietnamese phrase; another might adjust wording, spaces, or pattern. The `Locale` is still `vi-VN`. **The formatter plus JDK data** determines the output.

Do not use this long display format as a data key, API input, or persistent storage if you need strings stable across runtime versions. For an ISO date, use:

```java
String machine = java.time.format.DateTimeFormatter
        .ISO_LOCAL_DATE.format(date);
// "2026-11-07"
```

`ISO_LOCAL_DATE` uses ISO rules suited for machine data, not CLDR-dependent localized month names.

### 6.3. `Currency` and Regional Meaning

`Currency.getInstance(locale)` can resolve default currency by region, or apply appropriate Unicode extensions such as `cu` and `rg`.

```java
var currencyLocale = java.util.Locale.forLanguageTag(
        "en-US-u-cu-eur");
var regionLocale = java.util.Locale.forLanguageTag(
        "en-US-u-rg-gbzzzz");

System.out.println(
        java.util.Currency.getInstance(currencyLocale)
                .getCurrencyCode()); // EUR
System.out.println(
        java.util.Currency.getInstance(regionLocale)
                .getCurrencyCode()); // GBP
```

When you need the exact currency code of a transaction, **store the transaction's ISO currency code** (e.g., EUR) instead of storing only the Locale and re-deriving a default currency from the region on each run. Real-world country/currency mappings can change over time; `Locale` is not an accounting model.

### 6.4. `WeekFields` and First-Day-of-Week Rules

`java.time.temporal.WeekFields.of(locale)` uses regional week data and can also apply the Unicode extensions `fw` and `rg`.

```java
var mondayLocale = java.util.Locale.forLanguageTag(
        "en-US-u-fw-mon");

System.out.println(
        java.time.temporal.WeekFields
                .of(mondayLocale).getFirstDayOfWeek());
// MONDAY
```

If business requirements always start the week on Monday, define it directly:

```java
var fixed = java.time.temporal.WeekFields.of(
        java.time.DayOfWeek.MONDAY, 4);
```

This call specifies **Monday** and **4 minimal days in the first week** without inferring from locale data. Only pass `4` if it actually fits the application's contract.

### 6.5. `Locale.getDisplayName` and Localized Names

`getDisplayLanguage`, `getDisplayCountry`, `getDisplayName`, and display-name APIs depend on locale data and the **display Locale**.

```java
var target = java.util.Locale.forLanguageTag("vi-VN");
String label = target.getDisplayName(
        java.util.Locale.forLanguageTag("en-US"));
```

`label` can be used in a language-picker UI, yet it is **not a stable identifier key**. A newer CLDR release can revise display names, spelling, or translations. Store `target.toLanguageTag()` as the identifier; render display names from locale data at presentation time.

### 6.6. Distinguish Locale Data from Time-Zone Rules

A JDK also contains the **IANA time-zone database (tzdb)** for offset and daylight saving time rules, alongside CLDR for certain **localized display names and conventions**.

- `ZoneId` and `ZoneRules` govern actual time-zone transition rules.
- A formatter may pull localized time-zone display names from locale data.
- JDK updates can change **tzdb** independently of **CLDR** updates.

Do not blame all daylight saving time changes on CLDR; distinguish **actual time-zone rules** from **translations/display names**.

## 7. The `jdk.localedata` Module and Runtime Image Impact

Since Java introduced the module system (Java 9+), locale data is partitioned across modules. JDK 27 documentation notes:

- `java.base` contains minimal baseline data, including US English and related parent locales.
- `jdk.localedata` contains most other locale data.
- In a **full JDK**, appropriate data is normally available.
- A **custom runtime image** built with `jlink` might omit full locale data or retain only a selected subset of locales.

### 7.1. Why Can Running in a Minimal Container/Runtime Differ from a Dev Machine?

Suppose you test `vi-VN` on a developer laptop with a full JDK, then deploy using a runtime image containing only `en-US` data. Localization APIs **may have to fall back** instead of using the detailed rules seen during development.

Example of building a runtime image deliberately including required locale data:

```bash
jlink --add-modules java.base,jdk.localedata \
      --include-locales vi,en \
      --output runtime-i18n
```

The command above illustrates a **POSIX shell environment** (`\` line continuation); on Windows, write it on a single line or use the shell's line-continuation syntax. `jlink` requires a full JDK and the corresponding modules.

**Do not copy another project's `--include-locales` configuration without checking** your application's actual Locales. Filtering data to optimize runtime size must be accompanied by testing all supported languages/regions.

To avoid shell syntax differences, write on one line:

```bash
jlink --add-modules java.base,jdk.localedata --include-locales vi,en --output runtime-i18n
```

This is a deployment illustration explaining module data; it **does not** replace a project's full build/packaging pipeline.

### 7.2. Check Services, Not Just Tags

`Locale.forLanguageTag("vi-VN")` can still construct a `Locale` object even if the runtime lacks `vi-VN` data for a service. **Parsing a tag does not prove complete locale data exists in the image.**

To investigate:

- inspect the list of modules in the runtime image;
- check whether `jdk.localedata` was packaged as intended;
- consult the supported-locales documentation for your exact JDK release;
- check `NumberFormat.getAvailableLocales()` or the `getAvailableLocales()` API of **the specific service**;
- run a real formatter with `vi-VN` and confirm expected output on the deployment target.

`Locale.getAvailableLocales()` does not replace testing individual services if the application uses multiple formatters and SPIs.

## 8. Differences When Changing Providers: How Does Selection Affect Output?

Suppose we have the same Locale:

```java
var locale = java.util.Locale.forLanguageTag("fr-FR");
```

Yet two environments have different configurations:

- Environment A uses the JDK's `CLDR` provider.
- Environment B prioritizes the `HOST` provider on a supporting OS or an application-supplied `SPI`.

Both have `locale.toLanguageTag()` equal to `fr-FR`, yet formatted output **can differ**, because data and rules originate from different providers.

### 8.1. Checking Provider Support

`java.util.spi.LocaleServiceProvider` is the standard mechanism for locale-sensitive service providers. An application can implement an appropriate SPI and configure lookup order.

**Do not assume** the provider name alone dictates every output: if a requested service/locale is unsupported by that provider, the JDK may continue searching subsequent providers. You must test the actual **API, Locale, and data**.

### 8.2. How to Isolate Issues When Upgrading JDKs

If formatting changes after a JDK upgrade, check sequentially:

1. **JDK version** and release notes: did CLDR or tzdb upgrade?
2. **Actual Locale passed**: did language, script, region, or Unicode extensions change?
3. **Provider preference**: is `java.locale.providers` or SPI/HOST configured?
4. **Runtime image**: are `jdk.localedata` and the needed locales included?
5. **Which exact API changed?** Numbers, dates, currency, first weekday, or display names?
6. **What must remain stable?** Is UI copy allowed to evolve with new data, or is the string a strict API contract?

Only after separating these layers should you decide whether to adjust code, pick another provider, declare an explicit pattern, or update tests.

## 9. Display Formats Should Not Become Storage Formats

### 9.1. Output Intended for Humans

Example:

```java
NumberFormat displayNumber =
        NumberFormat.getNumberInstance(userLocale);

String label = displayNumber.format(amount);
```

This is a snippet **inside a method**, assuming `userLocale` is a `Locale` and `amount` is an appropriate numeric type. The output serves a user interface, so it should accommodate updates when local conventions evolve, subject to proper QA.

### 9.2. Output Intended for Other Systems

If an application sends monetary values over REST/JSON/CSV or stores them in a database, it needs a **protocol-defined** format independent of locale data. For example:

- For ISO dates: use `DateTimeFormatter.ISO_LOCAL_DATE` for `LocalDate`.
- For instants on the timeline: use `Instant` with standardized serialization, such as ISO-8601 with appropriate offset/UTC.
- For numbers: use JSON numbers or decimal representations with protocol-defined notation, **never raw `NumberFormat` strings meant for user display**.
- For currencies: store the **currency code** alongside amount/scale and business rules, not just locale-dependent symbols like `$`/`€`.

`Locale.ROOT` can be helpful in certain operations that should avoid user-locale bias, **but do not treat every formatter localized with `Locale.ROOT` as a fixed serialization protocol**. When a contract demands an exact string, pick an explicitly specified formatter/pattern/data type.

### 9.3. Why Is Parsing Also Affected?

If you store a value as a localized string under an older JDK and later parse it with a localized formatter under a newer JDK, changes in date patterns or separator characters can cause the parser to reject older strings. This is a risk highlighted in the Oracle Migration Guide.

**Solution:** migrate storage formats to locale-independent forms, or maintain an explicitly defined backward-compatible parser for historical data. Never treat a UI-formatted string as a long-term file format merely because it parses cleanly today.

## 10. When to Use Explicit `Locale` vs. Default?

### 10.1. Calls Without Passing a Locale

```java
var format = java.text.NumberFormat.getNumberInstance();
```

This call uses **the default locale for `Locale.Category.FORMAT`**. It can vary by environment or runtime configuration, so different tests or deployments may yield different output.

### 10.2. Passing Locale per Request

```java
var format = java.text.NumberFormat.getNumberInstance(
        java.util.Locale.forLanguageTag("vi-VN"));
```

This **eliminates dependence on the default Locale when picking the identifier**, yet **does not eliminate dependence on CLDR/providers**. In other words, an explicit Locale is a **necessary condition** for predictable behavior, though not a guarantee of byte-for-byte identical output forever.

### 10.3. Do Not Mutate the JVM-Wide Default for One User

`Locale.setDefault(...)` mutates shared runtime state within the method's category scope. If a server handles concurrent requests from multiple users with different preferences, setting the default locale per request causes requests to interfere with one another.

**Good design:** pass `Locale` as part of the request context into APIs that need it. When choosing providers, configure at JVM deployment level rather than abusing default Locale to mimic provider selection.

## 11. Complete Java 17+ Program and Verified Test Output

The snippet below intentionally checks **two groups of outputs**:

- **Outputs backed by well-defined API contracts**, such as language tags, currency codes from extensions, `WeekFields`, and ISO formatters.
- **Localized formatted strings** dependent on JDK/CLDR, observed for demonstration **without requiring every JDK to print identically**.

Save all code below into **`LocaleDataDemo.java`**:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.time.temporal.WeekFields;
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

public class LocaleDataDemo {
    public static void main(String[] args) {
        Locale vietnam = Locale.forLanguageTag("vi-VN");
        Locale us = Locale.forLanguageTag("en-US");
        Locale euro = Locale.forLanguageTag("en-US-u-cu-eur");
        Locale region = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
        Locale week = Locale.forLanguageTag("en-US-u-fw-mon");

        System.out.println("tag=" + vietnam.toLanguageTag());
        System.out.println("language=" + vietnam.getLanguage());
        System.out.println("country=" + vietnam.getCountry());
        System.out.println("keywordCU=" + euro.getUnicodeLocaleType("cu"));
        System.out.println("baseRegion=" + region.getCountry());
        System.out.println("currencyFromCU=" +
                Currency.getInstance(euro).getCurrencyCode());
        System.out.println("currencyFromRG=" +
                Currency.getInstance(region).getCurrencyCode());
        System.out.println("weekStart=" +
                WeekFields.of(week).getFirstDayOfWeek());

        NumberFormat usNumbers = NumberFormat.getNumberInstance(us);
        NumberFormat vnNumbers = NumberFormat.getNumberInstance(vietnam);
        String usText = usNumbers.format(1234567.5);
        String vnText = vnNumbers.format(1234567.5);
        System.out.println("usNumber=" + usText);
        System.out.println("viNumber=" + vnText);
        System.out.println("numberTextDiffers=" +
                !usText.equals(vnText));

        LocalDate date = LocalDate.of(2026, 11, 7);
        DateTimeFormatter formatter =
                DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
                        .withLocale(vietnam);
        String dateText = formatter.format(date);
        System.out.println("viDate=" + dateText);
        System.out.println("sameRuntimeDateRoundTrip=" +
                LocalDate.parse(dateText, formatter).equals(date));

        System.out.println("machineDate=" +
                DateTimeFormatter.ISO_LOCAL_DATE.format(date));
        System.out.println("formatLocaleIsExplicit=" +
                !vietnam.equals(Locale.ROOT));
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 LocaleDataDemo.java
java LocaleDataDemo
```

If you want to **explicitly select the CLDR source** on a supporting JDK:

```bash
java "-Djava.locale.providers=CLDR" LocaleDataDemo
```

**Actual stdout verified on OpenJDK Zulu 24.0.2, CLDR provider:**

```text
tag=vi-VN
language=vi
country=VN
keywordCU=eur
baseRegion=US
currencyFromCU=EUR
currencyFromRG=GBP
weekStart=MONDAY
usNumber=1,234,567.5
viNumber=1.234.567,5
numberTextDiffers=true
viDate=7 tháng 11, 2026
sameRuntimeDateRoundTrip=true
machineDate=2026-11-07
formatLocaleIsExplicit=true
```

**Important:** `usNumber`, `viNumber`, `viDate`, and in some environments even `numberTextDiffers` are **observations on the tested runtime**, **not** fixed output strings specified for every CLDR version/provider. The example illustrates the lesson's goal: formatting depends on JDK data.

### 11.1. Output Analysis

1. `tag=vi-VN`, `language=vi`, and `country=VN` are properties of `Locale`; they do not tell you the numeric separators.
2. `keywordCU=eur` is the stored Unicode extension value. `currencyFromCU=EUR` is the result when the **Currency API applies key `cu`**.
3. `baseRegion=US` yet `currencyFromRG=GBP` proves **region override `rg`** is understood by the service without altering `getCountry()`.
4. `weekStart=MONDAY` is the `WeekFields.of` result for `fw-mon`.
5. `usNumber` and `viNumber` come from **the same API** with different Locales. Decimal and grouping separators in the output reflect the locale data chosen by the runtime.
6. `viDate` is produced with `ofLocalizedDate(FormatStyle.LONG)`; users see presentation suited to the active locale. The string may change in another CLDR version.
7. `sameRuntimeDateRoundTrip=true`: formatter and parser ran **within the same runtime/provider** using the same configuration. This does not prove a string saved years ago will always parse after a JDK upgrade.
8. `machineDate=2026-11-07`: `ISO_LOCAL_DATE` gives the ISO representation of a `LocalDate`, better suited when the system wants strings independent of local data.
9. `formatLocaleIsExplicit=true` simply confirms the example built an explicit `vi-VN` Locale instead of using `Locale.ROOT` as the identifier.

### 11.2. Why Not Use a Series of Rigid `assertEquals` Strings?

The goal of i18n is typically **picking the right Locale and honoring formatting contracts**, not locking every output character of a single CLDR release. Tests comparing entire strings can fail after valid JDK upgrades even when the application did nothing wrong.

Conversely, for internal APIs requiring fixed formats, tests should **pin to the specification**, such as `ISO_LOCAL_DATE`. If a UI strictly requires an exact phrase or symbol, turn that requirement into an explicit contract and test on the exact deployment runtime.

## 12. Testing and JDK Upgrade Strategy

### 12.1. Classify What Must Stay Fixed

| Data or Goal | What Tests Should Focus On | Should You Hardcode Locale-Sensitive Output? |
| --- | --- | --- |
| `Locale.toLanguageTag()` | Valid tag, language, region, extensions | Can test per canonicalization contract |
| `Currency.getInstance` with `cu-eur` | Correct currency code resolved | Normally test the code; do not assume all display symbols |
| `WeekFields.of` with `fw-mon` | First day is `MONDAY` | Test behavior by extension |
| `NumberFormat` in UI | Right locale, ability to display/parse, valid data | Lock exact strings only if explicitly required and environment is controlled |
| `DateTimeFormatter.ofLocalizedDate` | Locale support, format/parse per design, compatibility tests | Avoid treating current pattern as an immutable storage format |
| Dates/times exchanged between systems | ISO-8601 or dedicated contract | **Yes**, when format is a protocol contract |
| Minimal runtime image | Sufficient modules/locales included | Test on the actual image |

### 12.2. Test Across Representative Locales

For multilingual applications, pick groups with distinct conventions:

- primary product language and region, e.g., `vi-VN`;
- a region using different separators, e.g., `en-US`;
- a locale with another calendar or numbering system if supported by the product;
- Unicode extensions accepted by the app, such as `fw`, `cu`, `rg`, or `tz`;
- cases where a runtime lacks a locale or providers fall back (if using custom runtimes).

Test both **formatting and parsing**, not formatting alone. Note that for legacy UI strings, round-trip parse tests **on the same JDK** are insufficient to catch compatibility breakages upon upgrade.

### 12.3. Diagnosing Outputs with "Visually Identical yet Different" Whitespace

If two strings look nearly identical yet `String.equals` returns `false`, print their Unicode code points:

```java
String text = formatter.format(value);
text.codePoints().forEach(
        codePoint -> System.out.printf("U+%04X ", codePoint));
```

This is an **illustrative snippet inside a method** with `formatter` and `value` already defined with appropriate types. It reveals differences between `U+0020` (space), `U+00A0` (no-break space), `U+202F` (narrow no-break space), or changed separators.

Do not "fix" output by unconditionally stripping all Unicode whitespace: that can corrupt content or word separation in other languages. Understand **the contract your application intends to guarantee**.

### 12.4. Note on Time-Zone and Currency Data

Even when display patterns stay unchanged, **time-zone** or **currency** data updated across JDK releases can affect results. Check release notes and the corresponding data sources before blaming an API.

If the application handles accounting, invoices, or historical transactions, **do not re-derive business data from the current Locale** when the domain requires preserving finalized values. For example, store the transaction's currency code and amount rather than only the user's region.

## 13. Common Mistakes

**Mistake 1 — Thinking `Locale.forLanguageTag("vi-VN")` contains all Vietnamese formatting rules.**  
False. `Locale` holds the identifier; actual data comes from runtime providers.

**Mistake 2 — Thinking JEP 252 and JEP 314 are the same.**  
False. JEP 252 (JDK 9) made CLDR the default; JEP 314 (JDK 10) expanded support for four Unicode locale keys in relevant APIs.

**Mistake 3 — Treating one JDK's output as an eternal standard.**  
False. CLDR updates. Separators, whitespace, display names, date patterns, and currency rendering can change.

**Mistake 4 — Using `Locale.ROOT` and believing outputs will never change with CLDR.**  
False. `ROOT` is helpful in locale-neutral scenarios, yet formatters can still rely on data/implementations. For protocols, use explicitly specified formats.

**Mistake 5 — Using `COMPAT`/`JRE` to patch formatting on JDK 27.**  
False. These legacy data providers were removed in JDK 23; do not recommend them as current solutions.

**Mistake 6 — Assuming every JDK API reads the exact same CLDR source.**  
False. There are SPI/host providers and per-service exceptions. Consult the API Javadoc and supported-locales docs for your JDK version.

**Mistake 7 — Seeing `Locale.forLanguageTag` succeed and assuming the image has complete locale data.**  
False. Custom runtimes can lack `jdk.localedata` or specific locales; `Locale` can still represent the tag.

**Mistake 8 — Calling `Locale.setDefault` on every incoming request.**  
Wrong for multi-user server design: defaults are process-wide within their scope; pass Locale explicitly.

**Mistake 9 — Using localized date/number strings to store or exchange data between services.**  
Wrong if contracts require stability. Choose ISO/JSON/decimal representations per specification.

**Mistake 10 — Assuming Unicode extensions always change every service.**  
False. `cu` pertains to currency, `fw` to start of week, `tz` to certain time services. Only supporting APIs apply them.

**Mistake 11 — Treating a JDK upgrade as only a compilation check.**  
False. You must test **data-dependent behavior**, especially formatting/parsing and displayed output.

**Mistake 12 — Confusing CLDR with tzdb.**  
CLDR describes many localization rules and display names; tzdb governs actual time-zone rules. The two sources can be upgraded independently.

## 14. Self-Check Questions and Exercises

**Question 1.** Why can two machines running the exact same `NumberFormat.getInstance(Locale.forLanguageTag("vi-VN"))` display different results?  
**Answer:** Because the result depends on locale data and providers/runtime; JDK versions, CLDR, HOST/SPI, or locale data modules may differ.

**Question 2.** What is the main difference between JEP 252 and JEP 314?  
**Answer:** JEP 252 made CLDR the default source starting in JDK 9; JEP 314 added handling of `cu`, `fw`, `rg`, and `tz` in relevant APIs starting in JDK 10.

**Question 3.** What does `Locale.forLanguageTag("en-US-u-rg-gbzzzz").getCountry()` return?  
**Answer:** `US`. Region override `GB` is used by supporting services without changing the `Locale` object's base country.

**Question 4.** If Monday must always be the first day of the week, should you rely solely on `WeekFields.of(userLocale)`?  
**Answer:** Not necessarily. You can use Unicode extension `fw-mon` or construct `WeekFields.of(DayOfWeek.MONDAY, minimalDays)` per exact business rules.

**Question 5.** Is `java.locale.providers=COMPAT,CLDR` still an appropriate approach for apps on JDK 27?  
**Answer:** No. Legacy `COMPAT/JRE` locale data was removed in JDK 23. Use current CLDR, explicit formatters, or a custom SPI if genuinely required.

**Question 6.** If a `jlink` image lacks `vi-VN` data, must `Locale.forLanguageTag("vi-VN")` throw an exception?  
**Answer:** No. It builds a Locale descriptor, while individual services may fall back or lack expected data levels. Test the actual image and APIs.

**Question 7.** Can `DateTimeFormatter.ISO_LOCAL_DATE` replace a localized LONG date when saving dates sent over an API?  
**Answer:** Yes, if the contract specifies ISO `yyyy-MM-dd` dates. It is far more suitable for machine communication than a Locale-based pattern that can shift on CLDR updates.

**Question 8.** Why is `NumberFormat.getNumberInstance(Locale.US)` not guaranteed to output `"1,234.5"` forever on every JDK?  
**Answer:** The Locale pins the region identifier, yet data/providers inside the formatter can change across versions and configurations. For exact output, specify and test against an appropriate contract.

**Question 9.** What issues can arise when two date strings differ solely between `U+0020` and `U+202F`?  
**Answer:** `String.equals` fails, and regexes or parsers expecting the older space character may reject the input. Separate UI formatting rules from storage formats.

**Question 10.** Why should you not store only a `Locale` to re-derive an invoice's currency years later?  
**Answer:** Currency mappings and regional data can change, and `Locale` does not capture the transaction's accounting decision. Store the selected currency code alongside the amount and required business metadata.

## 15. Takeaways

1. **`Locale` is an identifier/preference; JDK locale data determines many display details.** A fixed Locale alone does not guarantee byte-for-byte invariant formatted strings forever.
2. **JEP 252 / JDK 9** made CLDR the default source; **JEP 314 / JDK 10** expanded support for `cu`, `fw`, `rg`, and `tz`.
3. **CLDR keeps evolving across JDKs**: JDK 10 used CLDR 29, while JDK 27 uses CLDR 48.2 per corresponding documentation. JDK upgrades require testing locale-sensitive formatting and parsing.
4. The `CLDR` provider is default; `HOST` and `SPI` have specific scopes. **`COMPAT/JRE` was removed in JDK 23** and is no longer a locale-data configuration to recommend.
5. **`jdk.localedata` and `jlink` configuration** affect locale data coverage in custom runtimes.
6. **UI** should format using the user's Locale; **machine data** should use contracts independent of localized display patterns, such as ISO-8601/JSON and currency codes.
7. **Test behavior and version boundaries**: do not rely on month names, Unicode spaces, or separators of one CLDR version unless they belong to a fixed business contract.
8. Distinguish **CLDR** from **tzdb**, provider selection from Locale selection, and syntactically valid tags from actual service support.

## Official Still-Applicable References

- OpenJDK **JEP 252 — Use CLDR Locale Data by Default** (JDK 9): https://openjdk.org/jeps/252
- OpenJDK **JEP 314 — Additional Unicode Language-Tag Extensions** (JDK 10): https://openjdk.org/jeps/314
- Java SE 27 API — `Locale`: BCP 47 structure, Locale data, and localization services: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html
- Java SE 27 API — `LocaleServiceProvider`: provider ordering and CLDR version table by JDK: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/spi/LocaleServiceProvider.html
- Oracle JDK 27 Release Notes — **CLDR 48.2**, Date/Time/Number changes: https://www.oracle.com/java/technologies/javase/27-relnote-issues.html
- Oracle JDK 27 — Supported Locales, `CLDR`/`HOST`/`SPI`, and `jdk.localedata`: https://wwwcmsapi.oracle.com/java/technologies/javase/jdk27-suported-locales.html
- Java SE 27 API — `NumberFormat` and `DateTimeFormatter`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/NumberFormat.html ; https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatter.html
- Java SE 27 API — `Currency` and `WeekFields`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Currency.html ; https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/WeekFields.html
- Oracle Java SE Migration Guide — internationalization changes, CLDR, and removal of legacy locale providers in JDK 23: https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html
- Unicode Consortium — CLDR Releases: https://cldr.unicode.org/index/downloads