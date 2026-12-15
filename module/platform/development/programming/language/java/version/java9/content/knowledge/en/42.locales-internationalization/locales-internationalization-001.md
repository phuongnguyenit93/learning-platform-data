# CLDR as the Default Locale Data Source in Java

## Objective

In the **Locale and translations** group, Java 9 selects locale data from the **Unicode Common Locale Data Repository (CLDR)** as the default. CLDR provides language- and region-specific conventions so locale-sensitive APIs can display dates, times, numbers, currencies, country names, language names, and cultural information appropriately.

**Locale** and **CLDR** have different roles. Locale specifies the language, region, and cultural attributes requested by the program; CLDR provides the data for Java APIs to fulfill that request. The same numeric or date value can be displayed differently when using different Locales.

This article explains why Java 9 switched to CLDR, how to select a locale provider on current JDKs, which APIs use locale data, and how to test and handle data changes when upgrading the JDK.

## 1. What is CLDR?

**CLDR** is a locale data repository maintained by the Unicode Consortium. The data is organized by language and region, covering conventions such as:

- Integer and decimal separators.
- Digit grouping in large numbers.
- Currency symbols and names.
- Day, month, year order and date/time formatting patterns.
- Names of months, days of the week, countries, languages, and time zones.
- Locale-specific rules for displaying, sorting, and segmenting text.

For example, the same value `1234567.89` can be displayed as follows:

| Locale | Number display |
|---|---|
| `en-US` | `1,234,567.89` |
| `de-DE` | `1.234.567,89` |
| `fr-FR` | `1 234 567,89` |

The separators and spaces in the example are locale-based presentation data; they do not change the underlying numeric value inside the program.

CLDR also provides currency names and currency symbols. This data is not exchange rates; to convert currencies, an application must use a separate exchange rate source.

## 2. Why Did CLDR Become the Default Starting in Java 9?

CLDR was included in JDK 8, but it was not initially the default locale source. **JEP 252** changed the default selection starting in JDK 9 so Java uses standardized data maintained by Unicode CLDR.

This gives Java a richer and more consistent set of locale data across regions of the world. Affected APIs may include:

- `NumberFormat` and `DecimalFormatSymbols`.
- `DateFormat` and locale-based formatters.
- `DateTimeFormatter` when using localized formatting styles.
- `Collator` and `BreakIterator`.
- APIs in `java.util` and `java.text` that retrieve language, country, currency names, or locale information.

One noticeable change is that date, number, or currency strings may differ between JDK 8 and JDK 9+, even when the source code is unchanged. Even `printf()` may use locale rules if no locale is explicitly specified.

CLDR is the data source for the JDK's locale services. It does not automatically translate an application's own messages; UI content such as buttons, error messages, and product descriptions still needs to be managed with the application's translation resources.

## 3. Locale Is the Request, CLDR Is the Data

A **Locale** object represents a language and region identifier. It does not contain all formatting rules itself. An API that receives a Locale uses the appropriate data from the provider selected by the runtime.

Create a Locale using a BCP 47 language tag:

`````````java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale englishUS = Locale.forLanguageTag("en-US");
Locale frenchCanada = Locale.forLanguageTag("fr-CA");
`````````

Built-in constants can be used where appropriate:

`````````java
Locale us = Locale.US;
Locale uk = Locale.UK;
Locale germany = Locale.GERMANY;
`````````

A Locale can contain language, script, region, variant, and extensions. For example, `zh-Hant-TW` specifies Chinese with Traditional script in Taiwan. Using only the language while omitting the script or region can cause the program to select unintended conventions.

Do not assume that every API supports the exact same set of Locales. Support depends on the specific locale service and available providers. When control is needed, test the exact API and Locale used by the application.

## 4. Current Locale Providers

The JDK reference implementation provides three main sources of locale data:

| Provider | Role |
|---|---|
| `CLDR` | Data from the Unicode Common Locale Data Repository |
| `HOST` | Custom settings of the current operating system |
| `SPI` | Locale services installed by the application or libraries via the Service Provider Interface |

The current default is equivalent to:

`````````bash
java -Djava.locale.providers=CLDR MyApplication
`````````

If `java.locale.providers` is not set, the runtime uses `CLDR` by default. Because this is the default choice, there is normally no need to add this property.

The provider priority order can be changed. For example, if an application installs its own locale service provider and wants to try that provider before CLDR:

`````````bash
java -Djava.locale.providers=SPI,CLDR MyApplication
`````````

The runtime searches for data in the declared order. If an earlier provider does not supply the required service or Locale, the lookup continues with subsequent providers.

`HOST` can be used when you want to pick up locale customizations from the operating system:

`````````bash
java -Djava.locale.providers=HOST,CLDR MyApplication
`````````

Support for `HOST` depends on the JDK implementation. This provider works with the user's default locale and mainly applies to date/time, number, and currency formatting. It does not mean every Locale passed by the application is replaced with operating system settings.

## 5. Configuring the Provider at the Right Time

The `java.locale.providers` property is read and cached when `LocaleServiceProvider` is initialized. Therefore, set it directly on the JVM launch command:

`````````bash
java -Djava.locale.providers=SPI,CLDR -jar application.jar
`````````

Do not wait until the application is already running and then call:

`````````java
System.setProperty("java.locale.providers", "SPI,CLDR");
`````````

Changing the system property after the locale service classes have initialized may not change the provider order in use.

If the application runs in a container or service manager, set the property in the corresponding launch configuration, then verify the actual configuration in the deployment environment. Do not rely on a development terminal's configuration to infer the configuration of the production process.

## 6. Creating a Custom Locale Service Provider with SPI

When CLDR and HOST do not provide the needed rules, an application can implement a **Locale Service Provider**. Java provides SPIs corresponding to locale services, such as:

- `DateFormatProvider`.
- `NumberFormatProvider`.
- `DateFormatSymbolsProvider`.
- `CurrencyNameProvider`.
- `LocaleNameProvider`.
- `CollatorProvider`.

A provider must declare the supported Locales and implement the corresponding service properly. For modules, declare the service using the `provides` directive. For the class path, use a configuration file in `META-INF/services`.

Example of provider configuration in `module-info.java`:

`````````java
module com.example.locale {
    provides java.text.spi.DateFormatProvider
        with com.example.locale.CustomDateFormatProvider;
}
`````````

After implementing and packaging the provider, launch the application with SPI ahead of CLDR:

`````````bash
java -Djava.locale.providers=SPI,CLDR -jar application.jar
`````````

The JDK needs to see the provider through the system class loader according to SPI deployment rules. Verify the module path or class path and confirm that the provider supports the Locales requested by the application.

There is no need to write a custom provider just to change a simple date pattern. If an application only needs a fixed format for a data field, a formatter with an explicit pattern is usually easier to implement and test.

## 7. CLDR Data Changes Across JDK Versions

CLDR is updated over time. Each JDK bundles a specific CLDR version, so localized formatting results can change when upgrading the JDK.

Some version milestones:

| JDK | CLDR version |
|---|---|
| JDK 9 | 29 |
| JDK 17 | 39 |
| JDK 23 | 45 |
| JDK 24 | 46 |
| JDK 25 | 47 |
| JDK 26 | 48 |

This is why locale-formatted strings should not be used as a storage format or an interchange protocol between systems. For example, if one service sends a date using the display string from `DateTimeFormatter.ofLocalizedDate()`, the receiving system might use a different CLDR version or Locale and fail to parse that string.

You should distinguish:

- **Display to users**: use a localized formatter and an explicit Locale.
- **Storage or data transmission**: use a stable format such as ISO-8601, ISO currency codes, or structured numeric/date types.
- **Testing**: do not assume every JDK will always produce the same localized string if CLDR data can be updated.

JDK 23 removed the legacy `COMPAT`/`JRE` locale data. Therefore, do not rely on these old provider values to configure modern applications. If a specific display pattern must be preserved due to business requirements, use an explicit pattern or implement an appropriate locale service provider.

## 8. Using Explicit Locales in Formatting APIs

### Formatting numbers

Use `NumberFormat` with a specific Locale:

`````````java
NumberFormat germanNumbers =
        NumberFormat.getNumberInstance(Locale.GERMANY);

String text = germanNumbers.format(1234567.89);
System.out.println(text);
`````````

Do not rely on the machine's default Locale if results must be consistent across environments. One server with a default locale of `en-US` and another with `de-DE` may produce different strings if the program calls factory methods without passing a Locale.

### Formatting currencies

Use `NumberFormat.getCurrencyInstance(locale)` to format according to the Locale's conventions:

`````````java
NumberFormat usCurrency =
        NumberFormat.getCurrencyInstance(Locale.US);

System.out.println(usCurrency.format(1234.56));
`````````

If monetary amounts need to be stored, store the numeric value together with the currency code, such as `BigDecimal` and `USD`. Do not store strings like `$1,234.56` as canonical financial data because the symbol, position, and separators depend on the locale.

### Formatting dates with java.time

For dates displayed according to user conventions:

`````````java
DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM)
                .withLocale(Locale.UK);

String dateText =
        formatter.format(LocalDate.of(2024, 3, 19));
`````````

For data exchanged between systems, use an ISO formatter:

`````````java
String wireDate =
        DateTimeFormatter.ISO_LOCAL_DATE
                .format(LocalDate.of(2024, 3, 19));
`````````

The ISO format does not depend on how CLDR selects a display date pattern for a Locale.

### Distinguishing default locales

Java has default locales for APIs that do not take an explicit Locale:

`````````java
Locale current = Locale.getDefault();
Locale formatLocale = Locale.getDefault(Locale.Category.FORMAT);
Locale displayLocale = Locale.getDefault(Locale.Category.DISPLAY);
`````````

`FORMAT` is typically used for dates, numbers, and currencies; `DISPLAY` is used for display names of languages, countries, and locale components. Passing an explicit Locale avoids results that depend on the runtime environment.

`Locale.setDefault()` changes the JVM-wide default state and can affect other components. Only change it when the application genuinely intends to adjust the default locale for that scope; normally, pass the Locale directly to APIs.

## 9. CLDR Does Not Replace Application ResourceBundle

CLDR provides shared locale rules, such as how dates, numbers, currencies, and language names are displayed. It does not contain an individual application's own translations.

Use `ResourceBundle` to manage application-owned messages:

`````````java
ResourceBundle messages =
        ResourceBundle.getBundle("messages", Locale.forLanguageTag("vi-VN"));

String greeting = messages.getString("greeting");
`````````

For example, an application can package `messages_vi_VN.properties` containing the Vietnamese translation of the `greeting` message. CLDR data does not generate that content automatically.

When building a multilingual application, combine:

- `Locale` to identify the language/region.
- CLDR or an appropriate provider to format data according to locale conventions.
- `ResourceBundle` or a dedicated translation system to manage UI content.
- `DateTimeFormatter`/`NumberFormat` to display dates, numbers, and currencies.

## 10. Complete Java Example

The following program demonstrates the same values formatted according to three different Locales. The example uses explicit Locales and does not depend on the machine's default locale.

Create the file **CldrLocaleDemo.java**:

`````````java
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Currency;
import java.util.Locale;

public class CldrLocaleDemo {
    public static void main(String[] args) {
        Locale germany = Locale.GERMANY;
        Locale unitedStates = Locale.US;
        Locale unitedKingdom = Locale.UK;

        NumberFormat germanNumber =
                NumberFormat.getNumberInstance(germany);
        NumberFormat usCurrency =
                NumberFormat.getCurrencyInstance(unitedStates);
        DateTimeFormatter ukDate =
                DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM)
                        .withLocale(unitedKingdom);

        System.out.println("java.version="
                + Runtime.version().feature());
        System.out.println("java.locale.providers="
                + System.getProperty(
                        "java.locale.providers", "<default: CLDR>"));
        System.out.println("Germany number="
                + germanNumber.format(1234567.89));
        System.out.println("US currency="
                + usCurrency.format(1234.56));
        System.out.println("UK medium date="
                + ukDate.format(LocalDate.of(2024, 3, 19)));
        System.out.println("US currency code="
                + Currency.getInstance(unitedStates).getCurrencyCode());
    }
}
`````````

Compile and run on Java 17+:

`````````bash
javac --release 17 -Xlint:all CldrLocaleDemo.java
java CldrLocaleDemo
`````````

Stdout observed on OpenJDK 24:

`````````text
java.version=24
java.locale.providers=<default: CLDR>
Germany number=1.234.567,89
US currency=$1,234.56
UK medium date=19 Mar 2024
US currency code=USD
`````````

If you want to specify CLDR explicitly in the run configuration:

`````````bash
java -Djava.locale.providers=CLDR CldrLocaleDemo
`````````

The output of the example shows that the Locale determines the display conventions used by the APIs. Localized strings are presentation data; store dates, numbers, and currencies as structured data to avoid depending on the CLDR version.

## 11. Common Mistakes and How to Avoid Them

1. **Assuming Locale contains all formatting rules**: Locale only identifies the language/region; the provider supplies data for locale-sensitive APIs.
2. **Using the default locale across all environments**: pass an explicit Locale when output must remain consistent for a business region.
3. **Confusing CLDR with application translations**: use `ResourceBundle` or a dedicated translation system for UI content.
4. **Storing formatted date or currency strings**: store standard data types and format only at the presentation layer.
5. **Assuming newer JDKs always produce the exact same localized strings**: CLDR data is updated; test when upgrading the JDK.
6. **Changing java.locale.providers after runtime initialization**: set the property on the command line before locale services are initialized.
7. **Configuring SPI without deploying the provider**: the provider must be properly packaged and visible on the module path or class path.
8. **Assuming HOST is available on every JDK**: support depends on the implementation and applies only to certain formats of the default locale.
9. **Using locale data to infer exchange rates**: CLDR provides currency symbols/names, not conversion rates.
10. **Using COMPAT/JRE on current JDKs**: this legacy locale data was removed starting in JDK 23; choose CLDR or a current provider.
11. **Confusing time zone names with time conversion rules**: CLDR contains localized display names; actual time zone rules are managed by the JDK's separate time-zone data.
12. **Testing localized strings in only one environment**: test across the JDKs/Locales that need support and use ISO or explicit patterns for data with a stable contract.

## Conclusion

Since Java 9, CLDR has been Java's default locale data source. It helps APIs format dates, times, numbers, currencies, and language names according to each region's conventions. Current JDKs provide the CLDR, HOST, and SPI providers; selection order is controlled via `java.locale.providers` at JVM startup.

Pass an explicit Locale for formatting operations, use `ResourceBundle` for application-specific translations, test during JDK upgrades, and use standard formats for stored or exchanged data. This keeps the user display experience locale-appropriate without tying business data to CLDR changes.

## References

- [JEP 252 — Use CLDR Locale Data by Default](https://openjdk.org/jeps/252)
- [JDK 26 Internationalization Overview — CLDR Locale Data Enabled by Default](https://docs.oracle.com/en/java/javase/26/intl/internationalization-overview.html)
- [JDK 26 LocaleServiceProvider API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html)
- [JDK 26 Migration Guide — Changes to Locale Data](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html)
