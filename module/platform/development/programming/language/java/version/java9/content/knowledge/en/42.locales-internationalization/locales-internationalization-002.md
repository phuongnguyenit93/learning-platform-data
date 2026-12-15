# Locale Data Can Change Across JDK Updates

A **Locale** object only describes language, script, region, and extensions according to BCP 47. The rules for displaying dates, times, numbers, currencies, country names, time zone names, and many other regional details are supplied by the Java Runtime's locale data or installed `LocaleServiceProvider` implementations.

This data can change between JDK releases because the JDK updates its data from the **Unicode Common Locale Data Repository (CLDR)** and may update the implementation of internationalization APIs. As a result, the exact same Java code, same Locale, and same input data can still produce different display strings after a JDK upgrade. This is a behavioral change that needs to be tested as part of the runtime upgrade process.

## 1. Distinguishing Locale from Locale Data

Locale is a structured identifier, not a copy of all formatting rules.

For example:

~~~java
Locale locale = Locale.forLanguageTag("fr-FR");
~~~

This object represents French in France. It does not permanently store:

- Short or full date patterns.
- Thousands and decimal separator characters.
- Currency symbol position and spacing between the number and symbol.
- Month names, day-of-week names, country names, or time zone names.
- First day of the week and certain calendar rules.
- Translations and display names used by locale-sensitive APIs.

When calling `DateTimeFormatter`, `NumberFormat`, `DateFormat`, `Currency`, or similar APIs, Java looks up data from the appropriate provider for the requested Locale and service.

Therefore, there are two layers to distinguish:

| Component | Function | Stability level |
|---|---|---|
| Locale | Identifier for language, script, region, and extensions | Identifier value is stable per BCP 47 |
| Locale data | Formatting patterns, display names, week rules, symbols, and translations | May change across JDK, CLDR, or provider updates |
| LocaleServiceProvider | Supplies data for a group of locale-sensitive services | Depends on the deployed and configured provider |
| Default Locale | Default locale derived from the environment at JVM startup | May differ across machines, containers, and runtime environments |

`Locale.forLanguageTag("fr-FR")` explicitly selects the right locale. It does not freeze the CLDR data used by the JDK for `fr-FR`.

## 2. Why Does Locale Data Change When Upgrading the JDK?

The JDK uses the **Common Locale Data Repository (CLDR)** maintained by the Unicode Consortium. CLDR contains internationalization data for many languages and regions, including date/time patterns, numbers, currencies, place names, time zone names, and local conventions.

JDK 9 made CLDR the default locale data source under JEP 252. Since then, each JDK release line can bundle a new CLDR version. Newer CLDR versions add locales, fix translations, and adjust rules according to standards or local practices.

CLDR version table recorded in the JDK 26 `LocaleServiceProvider` Javadoc:

| JDK feature release | CLDR version |
|---:|---:|
| 9 | 29 |
| 10 | 29 |
| 11 | 33 |
| 12 | 33 |
| 13 | 35.1 |
| 14 | 36 |
| 15 | 37 |
| 16 | 38 |
| 17 | 39 |
| 18 | 39 |
| 19 | 41 |
| 20 | 42 |
| 21 | 43 |
| 22 | 44 |
| 23 | 45 |
| 24 | 46 |
| 25 | 47 |
| 26 | 48 |

According to the JDK documentation, update releases within the same feature release line typically use the same CLDR version unless the release notes state a specific change. That does not mean every different JDK release produces identical output: moving from JDK 24 to 25 bumps CLDR data from 46 to 47; from JDK 25 to 26 increases it to 48.

## 3. Real-World Example of Changes in CLDR 48

The JDK 26 release notes record several changes from CLDR 48 that can affect formatting output:

- Iceland's first day of the week was corrected from Monday to Sunday.
- Number grouping data for Switzerland was corrected.
- Several time patterns were changed, including how hours are represented when minutes are absent.
- Several metazone names and time zone aliases were adjusted.
- Hijrah calendar data and regional English locales were added or corrected.

These changes can affect `WeekFields`, `DateTimeFormatter`, `NumberFormat`, `DateFormatSymbols`, `TimeZone`, and APIs using the corresponding locale data.

For example, if an application displays a weekly calendar starting on Monday or Sunday, the output may change when the locale's data is updated. If an application compares currency strings against an old snapshot, changes in non-breaking spaces or grouping symbols can also cause tests to fail.

Not every locale-sensitive service reads data from the same source. The Oracle JDK 26 documentation notes that the CLDR provider does not supply data for `BreakIterator` and `Collator` in that JDK release. When checking a specific API, identify the actual provider and data used by that service itself.

## 4. APIs Most Likely to Be Affected

| API | Data that may change | Common impact |
|---|---|---|
| DateTimeFormatter.ofLocalizedDate() | Date pattern, weekday names, month names | Display string changes; old strings might fail to parse |
| DateTimeFormatter.ofLocalizedTime() | Time pattern, AM/PM, time zone names | Time string differs from before |
| DateTimeFormatter.ofLocalizedDateTime() | Combined date and time patterns | Order, separators, or display names change |
| NumberFormat | Decimal mark, grouping separator, digits | Number strings differ |
| NumberFormat.getCurrencyInstance() | Currency symbol, placement, and spacing | Currency strings differ |
| Currency.getDisplayName() | Localized currency name | Display labels change |
| DateFormatSymbols | Month names, weekday names, AM/PM | Calendar UI and date forms change |
| WeekFields | First day of week, minimal days in first week | Weekly calendars and weekly reports change |
| Locale display-name APIs | Language, region, and script names | Displayed locale lists differ |
| TimeZone / ZoneId | Time zone names and daylight saving rules | Names or conversion times may change |

In particular, formatting APIs and parsing APIs are closely coupled. A string generated by an older JDK may no longer match the localized date pattern of a newer JDK. Oracle's migration guide explicitly states that locale data changes can lead to different results or exceptions when parsing dates.

## 5. Distinguishing CLDR Changes from Time Zone Database Changes

Locale data and time zone data are related, but they are not the same dataset.

- CLDR provides many types of locale-sensitive information such as date/time patterns, display names, and symbols.
- The IANA Time Zone Database (tzdb) provides historical and future rules for time zones, including UTC offset changes and daylight saving time.
- JDK providers and the operating system environment can affect how data is obtained for each service.

For example, a JDK update may update tzdb to reflect a country's new legal decision regarding daylight saving time. In that case, converting between `Instant` and `ZonedDateTime` may produce a different result for a future timestamp, even though the Locale did not change.

JDK 26.0.2 updates IANA time-zone data to 2026b. This illustrates why, during a JDK upgrade, you need to test both locale data and time zone rules if the application handles calendars, scheduling, or regional reporting.

To avoid depending on the host machine's time zone, use an explicit `ZoneId` when business logic is tied to a specific region:

~~~java
ZoneId zone = ZoneId.of("Europe/Paris");
ZonedDateTime appointment = instant.atZone(zone);
~~~

Do not assume that `ZoneId.systemDefault()` is identical across development machines, CI, containers, and production.

## 6. Default Locale and Selected Provider

If no `Locale` is passed to a formatting API, Java usually uses the default Locale. This Locale is initialized based on the JVM's environment.

For example:

~~~java
NumberFormat defaultFormat = NumberFormat.getNumberInstance();
NumberFormat explicitFormat =
        NumberFormat.getNumberInstance(Locale.forLanguageTag("vi-VN"));
~~~

The two formatters can produce different results because they use different locales.

Java provides two default locale categories that are often important to watch:

- `Locale.Category.FORMAT`: used for formatting dates, times, numbers, and currencies.
- `Locale.Category.DISPLAY`: used for display names such as language or country names.

You can inspect them with:

~~~java
Locale formatLocale = Locale.getDefault(Locale.Category.FORMAT);
Locale displayLocale = Locale.getDefault(Locale.Category.DISPLAY);
~~~

To determine the source of locale data, the current JDK Reference Implementation has three main providers:

| Provider | Role |
|---|---|
| CLDR | Data based on the Unicode Common Locale Data Repository |
| HOST | Data reflecting custom operating system locale settings; support depends on JDK and platform |
| SPI | Providers implemented by applications or libraries via `java.text.spi` and `java.util.spi` |

In Oracle JDK 26, CLDR is the default provider. HOST can use operating system settings for the default locale on Windows and macOS; SPI uses installed `LocaleServiceProvider` implementations.

## 7. Configuring Locale Data Provider Order

You can set the provider search order using the `java.locale.providers` system property. Provider names are comma-separated and looked up in priority order.

For example:

~~~bash
java -Djava.locale.providers=CLDR MyApplication
~~~

This is the default behavior of the current JDK Reference Implementation.

If the application has a custom `LocaleServiceProvider` and wants to prioritize it before CLDR:

~~~bash
java -Djava.locale.providers=SPI,CLDR MyApplication
~~~

If you want to prioritize operating system locale data before CLDR on a JDK that supports HOST:

~~~bash
java -Djava.locale.providers=HOST,CLDR MyApplication
~~~

Notes:

- The property value is read and cached when `LocaleServiceProvider` is initialized.
- Configure it from the command line or launcher before the application starts.
- Calling `System.setProperty("java.locale.providers", ...)` after locale classes have already been initialized may not change the lookup order.
- HOST can make output machine- or OS-dependent; test on the actual deployment environment.
- SPI is only useful when the application actually packages a provider implementing the corresponding interfaces.

**Do not use COMPAT or JRE as a way to revert to old locale data.** These two names previously referred to the legacy locale data of JDK 8 and earlier JDKs. The legacy provider was removed in JDK 23; setting COMPAT/JRE in `java.locale.providers` on current JDKs does not restore old data.

If a specific business format must be preserved, define a formatter or custom `LocaleServiceProvider` according to the application's contract instead of relying on a removed provider.

## 8. Using Explicit Locale and ZoneId

One way to reduce environment-driven differences is to pass an explicit `Locale` to each formatter:

~~~java
Locale locale = Locale.forLanguageTag("fr-FR");

DateTimeFormatter dateFormatter =
        DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL)
                .withLocale(locale);

NumberFormat numberFormatter =
        NumberFormat.getNumberInstance(locale);
~~~

This prevents results from accidentally changing simply because the default Locale differs across host machines.

However, an explicit Locale only fixes the language and region selection. It does not lock the CLDR version. When upgrading the JDK, the same `fr-FR` Locale can still receive new date patterns, month names, or currency symbols.

If business logic requires a specific time zone, pass an explicit `ZoneId`:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime localTime = instant.atZone(zone);
~~~

If dates need to be formatted according to a fixed business convention, use an explicit pattern instead of a localized style. A fixed pattern stabilizes the structure, though textual month or weekday names are still drawn from locale data.

## 9. Do Not Use Display Strings as Exchange Data

Strings formatted for users should not become a storage format or an interchange protocol between systems.

Do not:

- Store `"08/03/2025"` and assume every JDK or locale parses it the same way.
- Store `"1.234,56 €"` as a monetary value in a database.
- Use localized month names or time zone names as data keys.
- Compare numbers using formatted strings.
- Send localized strings over an API and parse them back using the server's default locale.

Instead, store structured data:

| Data type | Appropriate storage/exchange representation |
|---|---|
| Calendar date without time | `LocalDate` or ISO-8601 `yyyy-MM-dd` |
| Absolute instant in time | `Instant` or ISO-8601 UTC |
| Zoned date-time | `LocalDateTime`/`ZonedDateTime` with explicit `ZoneId`, depending on business rules |
| Exact decimal numbers | `BigDecimal` or schema decimal type |
| Currency | Numeric value alongside ISO 4217 currency code |
| User locale | BCP 47 language tag, e.g., `fr-FR` or `vi-VN` |
| Display string | Generated at the UI boundary using the selected locale |

For example:

~~~java
LocalDate invoiceDate = LocalDate.of(2025, 3, 8);
String storedDate = invoiceDate.toString();

BigDecimal amount = new BigDecimal("1234567.89");
Currency currency = Currency.getInstance("EUR");
String currencyCode = currency.getCurrencyCode();
~~~

Stored values do not contain locale-dependent grouping separators or currency symbols. Only at display time does the application use `NumberFormat` with the selected locale and currency.

## 10. Fixed Formats When a Stable String Contract Is Required

If a system must exchange strings, define an explicit pattern and parsing rules instead of using a localized style.

ISO date example:

~~~java
DateTimeFormatter machineDate =
        DateTimeFormatter.ISO_LOCAL_DATE;

String encoded = machineDate.format(LocalDate.of(2025, 3, 8));
LocalDate parsed = LocalDate.parse(encoded, machineDate);
~~~

Result:

~~~text
2025-03-08
~~~

With an application-defined format:

~~~java
DateTimeFormatter businessDate =
        DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);
~~~

An explicit pattern fixes the field order and separators. If the pattern includes textual month or weekday names, those names can still depend on locale data. For machine protocols, prefer digits and symbols explicitly defined in the schema.

Do not write ambiguous custom parsers for strings like `03/04/2025` because the day/month order can vary. When receiving locale-formatted user input, parse it at the input boundary with the known locale, validate it, and then convert it into a canonical data type before storing.

## 11. Testing Before Upgrading the JDK

Locale data changes are a form of behavioral compatibility issue. Regression testing is needed before swapping the JDK in CI, staging, and production.

A useful workflow:

1. Record the current JDK vendor, feature version, and runtime version.
2. Record `java.locale.providers`, default `FORMAT`/`DISPLAY` Locales, and default `ZoneId`.
3. List the product's important locales, not just the developer machine's locale.
4. Run the format and parse test suite on both the current JDK and the target JDK.
5. Compare key display strings against approved golden outputs.
6. Verify round-trip parse/format behavior and edge cases.
7. Check weekly calendars, daylight saving time, time zone transition dates, and future timestamps.
8. Deliberately update snapshots if the change accurately reflects the new locale data.
9. Verify the runtime image if the application uses `jlink` to ensure required locale data is still packaged.

Tests should cover:

- `FULL`, `LONG`, `MEDIUM`, and `SHORT` dates across key locales.
- 12/24-hour times, AM/PM, and time zone names.
- Negative numbers, zero, numbers with many decimal places, and grouping separators.
- Currencies with multiple currency codes and locales.
- First day of the week and week-of-year numbers.
- Parsing strings stored from previous versions.
- Locales using non-Latin digits or Unicode extensions if supported by the application.

Do not run tests only on a single machine with a fixed default Locale. Pass explicit Locales in tests and run additional integration tests on the exact production OS/provider environment if `HOST` is used.

## 12. Inspecting the Runtime Environment

The following snippet helps log environment information to diagnose differences after an upgrade:

~~~java
import java.time.ZoneId;
import java.util.Locale;

public class LocaleEnvironment {
    public static void main(String[] args) {
        System.out.println("JDK: " + Runtime.version());
        System.out.println("java.locale.providers: " +
                System.getProperty("java.locale.providers", "<default>"));
        System.out.println("format locale: " +
                Locale.getDefault(Locale.Category.FORMAT).toLanguageTag());
        System.out.println("display locale: " +
                Locale.getDefault(Locale.Category.DISPLAY).toLanguageTag());
        System.out.println("system zone: " + ZoneId.systemDefault());
    }
}
~~~

Note that Java APIs do not provide a standard method to directly query the CLDR version embedded in the JDK. Record the JDK vendor/version and look up the CLDR table for the exact JDK release deployed.

If the application uses the time zone database, you can inspect the data version for a zone using `ZoneRulesProvider`:

~~~java
NavigableMap<String, ZoneRules> versions =
        ZoneRulesProvider.getVersions("Europe/Paris");
System.out.println(versions.lastKey());
~~~

The time zone database version and the CLDR version are two separate pieces of information. Record both when the application needs to reproduce formatting or time conversion results accurately.

## 13. Runtime Images and the jdk.localedata Module

For runtime images built with `jlink`, locale data can be stripped out to reduce image size.

In Oracle JDK 26, `java.base` contains US English locale data and the necessary parent locales; data for many other locales resides in the `jdk.localedata` module. If a runtime image omits that module or does not retain the needed locales, the application may lack data for certain locales.

Example of creating a runtime image keeping only English, Japanese, and Indian locales:

~~~bash
jlink --add-modules java.base,jdk.localedata \
      --include-locales en,ja,*-IN \
      --output runtime
~~~

The actual modules and locales needed depend on the application. Test the packaged runtime image itself, not just a full JDK on a developer workstation.

## 14. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Resolution |
|---|---|---|
| Thinking Locale already contains all formatting rules | Same Locale can produce different strings after a JDK upgrade | Treat Locale as an identifier; test provider data |
| Using the default Locale in business logic | Output depends on the runtime environment | Pass an explicit Locale |
| Thinking an explicit Locale freezes CLDR | CLDR data still changes across JDK releases | Re-test on the target JDK |
| Storing localized strings in a database | Old records may fail to parse after an upgrade | Store standard data types or fixed-schema strings |
| Comparing currency strings | Differences in spaces, symbols, or grouping characters break comparisons | Compare `BigDecimal` and currency code |
| Using HOST without testing the target environment | Output differs between Windows, macOS, or other systems | Use only when OS locale is needed and test on the target environment |
| Setting `java.locale.providers` via `System.setProperty` too late | Provider order may already be cached | Set the property at JVM startup |
| Using COMPAT/JRE to roll back to old data on newer JDKs | Legacy provider was removed in JDK 23 | Migrate to CLDR or define a custom formatter/provider |
| Testing only formatting, not parsing | New strings may break parsing of old data | Include compatibility tests parsing historical data |
| Testing only on a full JDK | Runtime image may lack `jdk.localedata` or required locales | Test the image built with `jlink` |
| Confusing CLDR with the time zone database | Missing time zone rule changes | Test CLDR and tzdb separately |
| Automatically accepting new snapshots | Unintended display changes slip into production | Review and approve golden outputs during upgrades |

## 15. Complete Example: Observing Locale Data by JDK

The following program uses an explicit Locale to format a date and currency. It also prints an ISO date to distinguish display data from a canonical storable value.

Save as **LocaleDataProbe.java**:

~~~java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

public class LocaleDataProbe {
    public static void main(String[] args) {
        Locale locale = Locale.forLanguageTag("fr-FR");
        LocalDate date = LocalDate.of(2025, 3, 8);

        DateTimeFormatter localizedDate =
                DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL)
                        .withLocale(locale);
        NumberFormat currency =
                NumberFormat.getCurrencyInstance(locale);

        System.out.println("JDK feature: " +
                Runtime.version().feature());
        System.out.println("locale tag: " + locale.toLanguageTag());
        System.out.println("localized date: " +
                localizedDate.format(date));
        System.out.println("localized currency: " +
                currency.format(new BigDecimal("1234567.89")));
        System.out.println("canonical date: " + date);
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all LocaleDataProbe.java
java LocaleDataProbe
~~~

Output when tested on OpenJDK 24.0.2:

~~~text
JDK feature: 24
locale tag: fr-FR
localized date: samedi 8 mars 2025
localized currency: 1 234 567,89 €
canonical date: 2025-03-08
~~~

The date and currency strings are display data formatted according to the `fr-FR` locale and the running JDK's CLDR data. When upgrading the JDK, re-run the program and inspect those strings. The `canonical date` line preserves the ISO form of `LocalDate` and is better suited for data exchange or storage.

## 16. Key Takeaways

- `Locale` is a BCP 47 identifier; formatting data is supplied by the runtime or a `LocaleServiceProvider`.
- Locale data can change between feature releases as the JDK updates CLDR.
- JDK 26 uses CLDR 48; JDK 25 uses CLDR 47, and JDK 24 uses CLDR 46.
- JDK 9 made CLDR the default locale data source.
- JDK 26 supports the CLDR, HOST, and SPI providers; COMPAT/JRE was removed in JDK 23.
- An explicit Locale reduces dependence on the default locale but does not lock the CLDR version.
- Locale data can affect formatting and parsing of dates, times, numbers, currencies, display names, and week rules.
- The time zone database is a separate data source; test tzdb when upgrading.
- Do not use localized strings as storage data or protocols.
- Store dates, instants, numbers, and currencies using canonical data types; format only for display.
- Set `java.locale.providers` before the JVM initializes locale services.
- Test on the target JDK and actual runtime image; review golden outputs before releasing.

## References

- [JEP 252 — Use CLDR Locale Data by Default](https://openjdk.org/jeps/252)
- [Locale — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html)
- [LocaleServiceProvider — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html)
- [JDK 26 Supported Locales](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html)
- [JDK 26 Release Notes — CLDR Version 48](https://www.oracle.com/java/technologies/javase/26all-relnotes.html)
- [JDK 26 Migration Guide — Changes to Locale Data](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html)
- [JDK 24 Supported Locales](https://www.oracle.com/java/technologies/javase/jdk24-suported-locales.html)
- [Unicode CLDR Releases](https://cldr.unicode.org/index/downloads)
