# Distinguishing Display Language from Formatting Region in `Locale` (Java 10+)

*Context: Java 10 — Locale Extensions. This lesson explains how Java separates **display language for text** from **cultural/geographic region for formatting conventions**, how to use the two default locale categories `DISPLAY` and `FORMAT`, and which Unicode locale extensions Java 10 added support for. The APIs and recommendations below remain appropriate for Java 17+ and current JDKs.*

## 1. The Practical Problem

An application displays its interface to a user in **Vietnamese**, yet that user wants **German number formatting** and works with **USD currency**. How should these choices be represented?

Do not assume a single string like `"vi-VN"` handles every requirement: 

- **Interface language**: messages such as "Saved successfully," country names, language names, headings, and other translations.
- **Formatting region**: thousands/decimal separators, date formats, week rules, and certain default currency choices.
- **Transaction currency**: must come from business data, not merely inferred from the country on `Locale`.
- **Time zone**: a separate choice such as `Asia/Ho_Chi_Minh` or `Europe/Berlin`; do not assume `Locale` uniquely identifies a time zone.
- **Numbering system, calendar, or region override**: can be expressed via Unicode locale extensions in a language tag.

Java provides APIs to **separate** these layers of information. There are two key principles:

1. `Locale.getLanguage()`, `Locale.getCountry()`, `getDisplayLanguage(...)`, and `getDisplayCountry(...)` **do not return the same kind of information**.
2. Operations requiring display names can use the `Locale.Category.DISPLAY` default, whereas number/date formatting factories typically use the `Locale.Category.FORMAT` default or an explicitly passed `Locale`.

Example:

~~~java
Locale preferredLabels = Locale.forLanguageTag("vi-VN");
Locale numberConventions = Locale.GERMANY;

String countryNameForUi = Locale.US.getDisplayCountry(preferredLabels);
String amountForUi =
        NumberFormat.getNumberInstance(numberConventions).format(12345.67);
~~~

The two lines produce data **for two different purposes**: `countryNameForUi` expresses the US region's name in the Vietnamese display language; `amountForUi` formats the number according to German numeric conventions (on the tested JDK, `12.345,67`). This snippet assumes `import Locale` and `NumberFormat` inside a method.

## 2. What Does `Locale` Contain?

`java.util.Locale` encapsulates information about **language**, **script**, **country/region**, **variant**, and optional extensions. It implements BCP 47 language-tag rules and the corresponding Unicode locale extensions.

Examples:

| Language tag | Language | Region | Basic Meaning |
| --- | --- | --- | --- |
| `en-US` | `en` | `US` | English with United States regional context |
| `en-GB` | `en` | `GB` | English with United Kingdom regional context |
| `en-DE` | `en` | `DE` | English with Germany regional context |
| `de-DE` | `de` | `DE` | German with Germany regional context |
| `vi-VN` | `vi` | `VN` | Vietnamese with Vietnam regional context |
| `fr-CA` | `fr` | `CA` | French with Canada regional context |
| `zh-Hant-TW` | `zh` | `TW` | Chinese, Traditional script, Taiwan region |

Creating locales with current APIs that work on Java 17:

~~~java
Locale us = Locale.forLanguageTag("en-US");
Locale englishInGermany = Locale.forLanguageTag("en-DE");
Locale vietnamese = Locale.forLanguageTag("vi-VN");

System.out.println(us.getLanguage());          // en
System.out.println(us.getCountry());           // US
System.out.println(englishInGermany.getLanguage()); // en
System.out.println(englishInGermany.getCountry());  // DE
~~~

In `en-DE`, `en` and `DE` are two independent components. From language `en` you cannot deduce the country must be `US` or `GB`; from region `DE` you cannot deduce all UI text must be German.

### 2.1. Language Code Differs from Display Language Name

~~~java
Locale german = Locale.GERMAN;
String code = german.getLanguage(); // "de"
String inEnglish = german.getDisplayLanguage(Locale.ENGLISH);
String inVietnamese = german.getDisplayLanguage(
        Locale.forLanguageTag("vi-VN"));
~~~

- `getLanguage()` is the language **code**, suitable for storage in configuration, data, or language tags.
- `getDisplayLanguage(displayLocale)` is the **localized label**, suitable for a language-selection menu. That label is rendered in `displayLocale`.
- The exact wording/phrasing of display names depends on the locale data provided by the JDK; do not hardcode a translated language string in portable unit tests.

Do not call `getDisplayLanguage()` to obtain the code `"de"`; do not use `getLanguage()` to display "German" or "Tiếng Đức" directly to users.

### 2.2. Country Code Differs from Display Country Name

~~~java
Locale us = Locale.US;

String regionCode = us.getCountry();             // "US"
String nameEnglish = us.getDisplayCountry(Locale.ENGLISH);
String nameVietnamese = us.getDisplayCountry(
        Locale.forLanguageTag("vi-VN"));
~~~

Both `nameEnglish` and `nameVietnamese` refer to **the same US region**. The difference lies in **the language used to name that region**, not that the region itself changed.

Do not use localized country-name strings as database keys. Use region codes like `US`, `DE`, or `VN` per appropriate conventions; display names are solely for UI presentation. If actual data requires ISO 3166 country codes or UN M.49 region codes, define that contract upfront.

### 2.3. Do Not Confuse `Locale` with Physical Geographic Location

`getCountry() == "VN"` only says **the locale's region is set to VN**. It does not prove the device is in Vietnam, does not prove the user holds Vietnamese citizenship, and does not prove they pay in VND. UI language, number formatting, time zone, shipping address, nationality, and transaction currency are distinct data categories.

## 3. Two Default Locales in Java: `DISPLAY` and `FORMAT`

Java maintains separate defaults per **`Locale.Category`**:

~~~java
Locale displayDefault = Locale.getDefault(Locale.Category.DISPLAY);
Locale formatDefault = Locale.getDefault(Locale.Category.FORMAT);
~~~

### 3.1. `Locale.Category.DISPLAY`

Used for operations obtaining **localized display names**, for example:

~~~java
Locale.US.getDisplayCountry()
Locale.GERMANY.getDisplayLanguage()
Locale.getDefault(Locale.Category.DISPLAY)
~~~

In `getDisplayXXX()` calls **without a locale argument**, the implementation uses the `DISPLAY` default. Therefore:

~~~java
Locale.US.getDisplayCountry();
~~~

corresponds semantically to:

~~~java
Locale.US.getDisplayCountry(
    Locale.getDefault(Locale.Category.DISPLAY));
~~~

If an application needs country names in a **user-specific language**, passing `displayLocale` explicitly is safer:

~~~java
Locale.US.getDisplayCountry(Locale.forLanguageTag("vi-VN"));
~~~

### 3.2. `Locale.Category.FORMAT`

Used as the default for many number/date formatting APIs when the caller omits a locale:

~~~java
NumberFormat.getNumberInstance();
NumberFormat.getCurrencyInstance();
Locale.getDefault(Locale.Category.FORMAT);
~~~

For example:

~~~java
NumberFormat.getNumberInstance().format(12345.67);
~~~

uses conventions matching the JVM's `FORMAT` default in that environment. In principle, it corresponds to:

~~~java
NumberFormat.getNumberInstance(
    Locale.getDefault(Locale.Category.FORMAT))
    .format(12345.67);
~~~

Consequently, **the `DISPLAY` default and `FORMAT` default can differ**. A machine or process may display country names in Vietnamese while using German decimal and grouping separators.

### 3.3. Do Not Assume `Locale.getDefault()` Always Equals Both Categories

~~~java
Locale generic = Locale.getDefault();
Locale display = Locale.getDefault(Locale.Category.DISPLAY);
Locale format = Locale.getDefault(Locale.Category.FORMAT);
~~~

These three results may match or differ depending on JVM configuration and calls that modify defaults. Do not use `Locale.getDefault()` in place of `Locale.getDefault(DISPLAY/FORMAT)` when an API requires the distinction. Above all, do not use the "server locale" as a stand-in for user selections in multi-account systems.

## 4. Configuring the Two Default Categories Properly in Tests/Demos

Java provides the API:

~~~java
Locale.setDefault(Locale.Category.DISPLAY, displayLocale);
Locale.setDefault(Locale.Category.FORMAT, formatLocale);
~~~

Example in a **standalone single-process** demo program:

~~~java
Locale previousDisplay =
        Locale.getDefault(Locale.Category.DISPLAY);
Locale previousFormat =
        Locale.getDefault(Locale.Category.FORMAT);

try {
    Locale.setDefault(Locale.Category.DISPLAY,
            Locale.forLanguageTag("vi-VN"));
    Locale.setDefault(Locale.Category.FORMAT, Locale.GERMANY);

    String countryName = Locale.US.getDisplayCountry();
    String formatted =
            NumberFormat.getNumberInstance().format(12345.67);
} finally {
    Locale.setDefault(Locale.Category.DISPLAY, previousDisplay);
    Locale.setDefault(Locale.Category.FORMAT, previousFormat);
}
~~~

This snippet assumes importing `Locale` and `NumberFormat` inside a method. Previous defaults must be saved and restored so tests do not pollute the environment afterward.

**Important warning:** `setDefault` changes **JVM-wide** configuration, not a single user or request. In a multithreaded web server, mutating global defaults between requests affects other users, creates race conditions, and causes hard-to-reproduce bugs. Never use `Locale.setDefault(...)` to switch language/formatting per request.

In multi-user applications, keep `Locale` values as user/request data and pass them explicitly:

~~~java
String label = region.getDisplayCountry(userDisplayLocale);
String number = NumberFormat.getNumberInstance(userFormatLocale)
        .format(amount);
~~~

That avoids global state dependency. Mutable formatter objects like `NumberFormat` should also never be shared carelessly across threads.

## 5. Language Determines Label Language; Region Contributes to Conventions

A `Locale` has both language and region, and **locale-sensitive services consider that combination**, along with any extensions. Therefore, you cannot simply say "number formatting only checks country and ignores language." Proper design:

- Determine UI language via the **display locale** and translation resources.
- Determine the **format locale** for numbers/dates via the user's regional convention preference, which does not have to match the display locale.
- If a specific protocol format is needed, pass the exact format locale or use a specified machine-to-machine format instead of relying on the default locale.
- Do not assume the country in a locale completely dictates all formatting rules across every JDK version.

Example verified on the tested JDK:

~~~java
double amount = 12345.67;

NumberFormat.getNumberInstance(Locale.US).format(amount);
// "12,345.67"

NumberFormat.getNumberInstance(Locale.GERMANY).format(amount);
// "12.345,67"

NumberFormat.getNumberInstance(Locale.forLanguageTag("en-DE"))
        .format(amount);
// "12.345,67" on the tested JDK, even though language is still "en".
~~~

The key takeaway is that `en-DE` **is not synonymous** with `en-US` for all formatting conventions; interface language and regional rules can be separated.

**Portability note:** exact representations of numbers/dates/region names are affected by available locale data and providers. Java does not promise that every provider/JDK emits the exact same display strings across all versions. In critical tests, compare behavior with an explicitly passed formatter locale or isolate tests to the chosen runtime.

## 6. Example: Vietnamese UI, German Number Formatting

Suppose a user's configuration consists of:

~~~java
record UiPreferences(
        Locale displayLocale,
        Locale formatLocale
) {
    UiPreferences {
        Objects.requireNonNull(displayLocale);
        Objects.requireNonNull(formatLocale);
    }
}
~~~

This is an illustrative record, requiring `import java.util.Locale` and `java.util.Objects`. It makes explicit the intent to store two independent preferences.

Usage:

~~~java
var prefs = new UiPreferences(
        Locale.forLanguageTag("vi-VN"),
        Locale.GERMANY);

String selectedRegionLabel =
        Locale.US.getDisplayCountry(prefs.displayLocale());

String amountLabel =
        NumberFormat.getNumberInstance(prefs.formatLocale())
                .format(12345.67);
~~~

Results:

- `selectedRegionLabel` is the US region label in the chosen **display language**.
- `amountLabel` is the number formatted in the chosen **formatting conventions**.
- Having `displayLocale=vi-VN` does not mean every string is automatically translated into Vietnamese. Translating `"Save"` to `"Lưu"` requires application-managed translations, such as `ResourceBundle`, an i18n service, or a framework solution.

An e-commerce application might hold separate preferences:

~~~text
UI language:      vi-VN
Number/date style: de-DE
Transaction money: USD (explicit business field)
Time zone:        Asia/Ho_Chi_Minh (explicit ZoneId)
~~~

That is a **valid configuration by design**, not a "mismatched" country/language combination. Do not force all settings to the same country code if product requirements allow them to vary independently.

## 7. Directly Related Java 10 Topic: JEP 314 Expands Unicode Locale Extensions

Beyond `Locale.Category.DISPLAY` and `FORMAT` (which **existed before Java 10**), Java 10 implemented **JEP 314 — Additional Unicode Language-Tag Extensions**.

Do not attribute the entire `Locale` class or the two categories to Java 10. Previously existing extensions include:

- `ca` — calendar type.
- `nu` — numbering system.

Java 10 expanded support in corresponding i18n APIs for four keys:

- `cu` — **currency type**, e.g., selecting EUR even when the base locale is `en-US`.
- `fw` — **first day of week**, e.g., week starting on Monday.
- `rg` — **region override**, applying conventions of a specified region different from the base region.
- `tz` — **time zone**, supported in certain time/formatting APIs.

Unicode locale extension structure:

~~~text
language-region-u-key-type[-key-type...]

en-US-u-cu-eur
en-US-u-fw-mon
en-US-u-rg-gbzzzz
en-US-u-tz-uslax
en-US-u-nu-arab
~~~

`-u-` is the Unicode extension singleton; keys are two characters, followed by the key's type. An arbitrary string is not guaranteed to affect every API: **each provider and API has its own set of supported keys/types**. Check the contract of the API you actually call.

### 7.1. `cu`: Selecting Currency Type Without Changing Language

~~~java
Locale base = Locale.forLanguageTag("en-US");
Locale withEuro = Locale.forLanguageTag("en-US-u-cu-eur");

System.out.println(Currency.getInstance(base).getCurrencyCode());
// USD
System.out.println(Currency.getInstance(withEuro).getCurrencyCode());
// EUR
~~~

In the tested example, `Currency.getInstance(withEuro)` reads `cu=eur` from the locale and returns the EUR `Currency`. Base language `en` and country `US` **do not change**.

Do not infer that changing `cu` converts exchange rates, nor that a USD price in a database became EUR. `Currency` is metadata about the currency unit; real money conversion requires the transaction amount, applicable exchange rate, rounding, and business rules.

### 7.2. `fw`: First Day of Week Separate from Display Language

~~~java
Locale base = Locale.forLanguageTag("en-US");
Locale mondayStart = Locale.forLanguageTag("en-US-u-fw-mon");

System.out.println(WeekFields.of(base).getFirstDayOfWeek());
// SUNDAY on the tested JDK
System.out.println(WeekFields.of(mondayStart).getFirstDayOfWeek());
// MONDAY
~~~

`WeekFields.of(Locale)` in `java.time.temporal` supports first-day-of-week rules. `en-US-u-fw-mon` stays English and region US in its base fields while requesting Monday as the first day of the week in APIs supporting the extension.

Do not confuse `fw` with the language of weekday names on the calendar. First day of week affects **week calculations and calendar column order**, whereas names like "Monday/Thứ Hai" are language-dependent display data.

### 7.3. `rg`: Region Convention Override Does Not Modify Base Country

~~~java
Locale overridden = Locale.forLanguageTag(
        "en-US-u-rg-gbzzzz");

System.out.println(overridden.getCountry()); // US
System.out.println(
        Currency.getInstance(overridden).getCurrencyCode()); // GBP
~~~

`getCountry()` remains `US` because the tag's base region component is still US. However, APIs supporting `rg=gbzzzz` can fetch **GB regional conventions** as the override preference; in testing, `Currency.getInstance` returns GBP.

**Do not mistake `rg` for changing the user's country.** It is a hint adjusting locale data for supporting services. For geographic requirements, billing, taxes, shipping, or time zones, use actual business attributes. An extension on a format locale is not proof of shipping address or legal jurisdiction.

### 7.4. `tz`: Time-Zone Extension for Suitable APIs, Not a Replacement for Explicit `ZoneId`

~~~java
Locale withZone = Locale.forLanguageTag(
        "en-US-u-tz-uslax");

DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDateTime(FormatStyle.SHORT)
                .localizedBy(withZone);

System.out.println(withZone.getUnicodeLocaleType("tz"));
// uslax
System.out.println(formatter.getZone());
// America/Los_Angeles on the tested JDK
~~~

Here `DateTimeFormatter.localizedBy` examines relevant extensions, including time zone. This differs from:

~~~java
DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDateTime(FormatStyle.SHORT)
                .withLocale(withZone);

System.out.println(formatter.getZone());
// null when no other override zone is set, on the tested JDK
~~~

`withLocale` changes the locale used for text, whereas `localizedBy` can apply extensions such as calendar and time zone. Do not treat the two methods as strict aliases.

When an application must determine the business time zone of an event or user, use `ZoneId.of("America/Los_Angeles")` or a `ZoneId` explicitly selected by user/policy and attach it to the relevant calculations/formatting. Locale extensions are not a general replacement for a time model.

### 7.5. `nu`: Numbering System, Distinct from Language and Region

~~~java
Locale arabDigits = Locale.forLanguageTag("en-US-u-nu-arab");
System.out.println(arabDigits.getUnicodeLocaleType("nu"));
// arab
~~~

The `nu` extension selects a numbering system in supporting formatting APIs. A user may read English text while preferring a non-Latin numbering system. This **does not** alter `getLanguage()` or `getCountry()`.

How digits appear also depends on provider support, locale data, and the formatter. To test a specific numbering system, use an appropriate `NumberFormat`/`DecimalStyle` on the target runtime; do not assume every locale extension is honored by every API.

## 8. Complete Java 17+ Program — Language, Region, Two Categories, and Java 10 Extensions

The following program runs on Java 17+ without relying on fixed Vietnamese country names in stdout. Display labels can vary across CLDR/JDK datasets, so the checks compare **behavior**: country names differ when display language changes, and `DISPLAY`/`FORMAT` defaults govern the corresponding APIs.

~~~java
// File: DisplayLanguageRegionDemo.java
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.time.temporal.WeekFields;
import java.util.Currency;
import java.util.Locale;

public class DisplayLanguageRegionDemo {
    public static void main(String[] args) {
        Locale us = Locale.forLanguageTag("en-US");
        Locale germanRegionEnglish = Locale.forLanguageTag("en-DE");
        Locale displayVi = Locale.forLanguageTag("vi-VN");
        Locale displayEn = Locale.ENGLISH;

        System.out.println("en-US language = " + us.getLanguage());
        System.out.println("en-US region = " + us.getCountry());
        System.out.println("en-DE language = "
                + germanRegionEnglish.getLanguage());
        System.out.println("en-DE region = "
                + germanRegionEnglish.getCountry());
        System.out.println("US country display localized = "
                + !us.getDisplayCountry(displayVi).equals(
                        us.getDisplayCountry(displayEn)));

        double amount = 12345.67;
        System.out.println("US number = "
                + NumberFormat.getNumberInstance(Locale.US).format(amount));
        System.out.println("German number = "
                + NumberFormat.getNumberInstance(Locale.GERMANY).format(amount));
        System.out.println("en-DE number = "
                + NumberFormat.getNumberInstance(germanRegionEnglish).format(amount));

        Locale initialDisplay =
                Locale.getDefault(Locale.Category.DISPLAY);
        Locale initialFormat =
                Locale.getDefault(Locale.Category.FORMAT);
        try {
            Locale.setDefault(Locale.Category.DISPLAY, displayVi);
            Locale.setDefault(Locale.Category.FORMAT, Locale.GERMANY);
            System.out.println("DISPLAY category = "
                    + Locale.getDefault(Locale.Category.DISPLAY).toLanguageTag());
            System.out.println("FORMAT category = "
                    + Locale.getDefault(Locale.Category.FORMAT).toLanguageTag());
            System.out.println("default country label follows DISPLAY = "
                    + us.getDisplayCountry().equals(
                            us.getDisplayCountry(displayVi)));
            System.out.println("default number follows FORMAT = "
                    + NumberFormat.getNumberInstance().format(amount)
                            .equals(NumberFormat.getNumberInstance(
                                    Locale.GERMANY).format(amount)));
        } finally {
            Locale.setDefault(Locale.Category.DISPLAY, initialDisplay);
            Locale.setDefault(Locale.Category.FORMAT, initialFormat);
        }

        Locale currencyType = Locale.forLanguageTag("en-US-u-cu-eur");
        Locale regionOverride = Locale.forLanguageTag(
                "en-US-u-rg-gbzzzz");
        Locale weekStartOverride = Locale.forLanguageTag(
                "en-US-u-fw-mon");

        System.out.println("base currency = "
                + Currency.getInstance(us).getCurrencyCode());
        System.out.println("cu currency = "
                + Currency.getInstance(currencyType).getCurrencyCode());
        System.out.println("rg country field unchanged = "
                + regionOverride.getCountry());
        System.out.println("rg currency = "
                + Currency.getInstance(regionOverride).getCurrencyCode());
        System.out.println("base first weekday = "
                + WeekFields.of(us).getFirstDayOfWeek());
        System.out.println("fw first weekday = "
                + WeekFields.of(weekStartOverride).getFirstDayOfWeek());

        Locale withNu = Locale.forLanguageTag("en-US-u-nu-arab");
        System.out.println("nu locale keyword = "
                + withNu.getUnicodeLocaleType("nu"));
        System.out.println("locale immutable base = "
                + us.toLanguageTag());
        System.out.println("vi-VN label available = "
                + !us.getDisplayCountry(displayVi).isBlank());

        LocalDate date = LocalDate.of(2026, 11, 7);
        String usDate = DateTimeFormatter
                .ofLocalizedDate(FormatStyle.LONG)
                .withLocale(Locale.US).format(date);
        String deDate = DateTimeFormatter
                .ofLocalizedDate(FormatStyle.LONG)
                .withLocale(Locale.GERMANY).format(date);
        System.out.println("date text differs by locale = "
                + !usDate.equals(deDate));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 DisplayLanguageRegionDemo.java
java DisplayLanguageRegionDemo
~~~

Verified stdout on the tested JDK:

~~~text
en-US language = en
en-US region = US
en-DE language = en
en-DE region = DE
US country display localized = true
US number = 12,345.67
German number = 12.345,67
en-DE number = 12.345,67
DISPLAY category = vi-VN
FORMAT category = de-DE
default country label follows DISPLAY = true
default number follows FORMAT = true
base currency = USD
cu currency = EUR
rg country field unchanged = US
rg currency = GBP
base first weekday = SUNDAY
fw first weekday = MONDAY
nu locale keyword = arab
locale immutable base = en-US
vi-VN label available = true
date text differs by locale = true
~~~

### 8.1. Result Explanation

1. `en-US` and `en-DE` both have `getLanguage() == "en"`, yet have different `getCountry()` values `US` and `DE`. That directly illustrates that **language and region are independent components**.
2. `getDisplayCountry(Locale.ENGLISH)` vs. `getDisplayCountry(vi-VN)` renders the same US region in two display languages. The program prints only a "localized" boolean instead of locking unit tests onto a specific translation string.
3. `NumberFormat` yields `12,345.67` (US) and `12.345,67` (Germany) in the test environment. `en-DE` retains language `en` while receiving German regional number formatting there.
4. Temporarily setting `DISPLAY=vi-VN` and `FORMAT=de-DE`: no-argument `getDisplayCountry()` follows `DISPLAY`, while no-argument `NumberFormat.getNumberInstance()` follows `FORMAT`. The `finally` block then restores both JVM defaults.
5. Extension `cu=eur` makes `Currency.getInstance(...)` return EUR in the example. `rg=gbzzzz` makes Currency use GBP, while `getCountry()` on that locale stays US.
6. `fw=mon` makes `WeekFields.of(locale).getFirstDayOfWeek()` return Monday, whereas the base US locale in the test environment yields Sunday.
7. `nu=arab` is preserved in the Locale and read back via `getUnicodeLocaleType("nu")`. The program does not assume specific digit glyphs are supported on every runtime.
8. `DateTimeFormatter.ofLocalizedDate(...).withLocale(...)` produces different date text between US and Germany; the check compares the difference rather than pinning a specific translation or pattern.

**Scope of the test:** Values here were verified on a JDK with common locale data. A minimal runtime or different provider may lack localization data or alter presentation; the API should not be treated as the sole source of pre-translated UI strings. In particular, the `setDefault` example suits single-threaded demos/tests, **not multi-user server architecture**.

## 9. Common Mistakes When Using Default Categories

### 9.1. Using the `FORMAT` Default to Choose Menu Language

~~~java
// Intent is Vietnamese labels, but mistakenly reads the FORMAT locale:
Locale selected = Locale.getDefault(Locale.Category.FORMAT);
String label = Locale.US.getDisplayCountry(selected);
~~~

If the `FORMAT` default is `de-DE`, the label may appear in German even though the UI is Vietnamese. Properly, use the display locale chosen for the UI:

~~~java
String label =
        Locale.US.getDisplayCountry(userDisplayLocale);
~~~

In applications without user-specific locales, `Locale.getDefault(Locale.Category.DISPLAY)` can serve as an appropriate default for display labels.

### 9.2. Using the `DISPLAY` Default to Format Transaction Numbers

~~~java
Locale uiLocale = Locale.getDefault(Locale.Category.DISPLAY);
String number = NumberFormat.getNumberInstance(uiLocale)
        .format(12345.67);
~~~

If the user chose a Vietnamese UI with German number formatting, the snippet above **ignores the `FORMAT` preference**. Pass the proper `userFormatLocale`, or use the `FORMAT` default when that is the intended contract.

### 9.3. Changing the Global Default per Request

~~~java
// Unsuitable design in a multi-user web server:
Locale.setDefault(Locale.Category.FORMAT, requestLocale);
String amount = NumberFormat.getNumberInstance().format(12345.67);
~~~

Another request may overwrite the default concurrently, formatting values with an unintended locale. Pass explicit arguments instead of mutating global state.

### 9.4. Treating Localized Region Names as Canonical Codes

Do not use `getDisplayCountry()` as a database key or send it as a country code in an API. Translated names vary across languages and JDKs; `getCountry()` or a canonical address field is the data code.

## 10. Translation Language Is Not Automatically Determined by Number Formatting

A "Language: Vietnamese" setting normally controls:

- UI messages, buttons, error descriptions.
- Display language and country names.
- Sorting/punctuation and grammar when the application provides appropriate i18n resources.

A "Regional format: Germany" setting normally controls:

- Grouping/decimal separators in numbers.
- Month/day ordering in locale-formatted date strings.
- First day of week and similar conventions.
- Certain currency formatting defaults if the application intentionally relies on locale services.

**This does not mean Java translates arbitrary content automatically.** For example:

~~~java
String literal = "Save changes";
String result = String.format(
        Locale.forLanguageTag("vi-VN"), "%s", literal);

// result is still "Save changes".
~~~

`String.format` processes format specifiers; it does not translate English strings into Vietnamese. If Vietnamese messages are needed, the system needs localized message resources (such as `ResourceBundle` with appropriate bundles).

### 10.1. Selecting Translations Using a Language Tag

You can store preferences `"vi-VN"` or `"en-US"` and load bundles by locale. However:

- Do not assume `ResourceBundle.getBundle(...)` will find a translation simply because that locale exists.
- Java uses fallback and candidate-locale rules; you must supply actual resource files.
- UI language can be chosen independently of number format; this pair must be stored in the request/user model.
- Language-tag input must be validated/constrained to languages actually supported by the application rather than assuming every syntactically valid tag has translations.

When falling back, displaying English for untranslated messages can be a product choice, but it must be an explicit policy rather than an accidental side effect of a country code.

## 11. Selecting Formatting Regions for Dates and Times

Modern `java.time` APIs support locale-based formatting:

~~~java
LocalDate date = LocalDate.of(2026, 11, 7);

String us = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.LONG)
        .withLocale(Locale.US)
        .format(date);

String de = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.LONG)
        .withLocale(Locale.GERMANY)
        .format(date);
~~~

This snippet requires importing `LocalDate`, `DateTimeFormatter`, `FormatStyle`, and `Locale`. The same `LocalDate` renders differently depending on the locale. If the task requires a **real point in time** (an instant) rather than a time-less calendar date, you must also pick a `ZoneId` to convert to local time before displaying.

Distinguish clearly:

| Information | Recommended API or Data Type |
| --- | --- |
| Language of day/month names | `Locale` passed to formatter |
| Date presentation rules | `DateTimeFormatter` localized pattern |
| Time zone | `ZoneId`, `ZonedDateTime`, or explicit zone configuration |
| First day of week | `WeekFields.of(locale)` or equivalent configuration |
| Calendar/numbering system | Appropriate Unicode locale extensions in supporting APIs |
| Stored timestamp | `Instant`/appropriate time type; never store locale-formatted display strings as canonical values |

You can display a time in the Berlin time zone in Vietnamese; there is no contradiction in that data. `Locale` and `ZoneId` serve orthogonal axes of information.

### 11.1. When Using the `tz` Extension

`DateTimeFormatter.localizedBy(locale)` can apply the Unicode locale extension `tz`, such as `uslax` for Los Angeles. However, `withLocale(locale)` mainly swaps the locale for text and should not be treated as equivalent to `localizedBy` when chronology/zone adjustments are required.

If a service needs an exact time zone and DST handling, supply an explicit `ZoneId`, for example:

~~~java
ZoneId zone = ZoneId.of("Europe/Berlin");
ZonedDateTime timestamp =
        instant.atZone(zone);
~~~

This illustrative snippet assumes `instant` is an `Instant` and imports `ZoneId`/`ZonedDateTime`. A country code like `US` does not uniquely identify a time zone.

## 12. Extensions and Compatibility Across JDKs/Runtimes

A BCP 47 language tag can carry many types of Unicode extensions. However, **parsing an extension** does not guarantee **every locale-sensitive service** will apply it.

For example:

~~~java
Locale custom = Locale.forLanguageTag("en-US-u-nu-arab");
System.out.println(custom.getUnicodeLocaleType("nu")); // arab
~~~

`getUnicodeLocaleType("nu")` returns the type stored in the tag. `NumberFormat` applies that numbering system only if the provider supports it; Java does not guarantee every type is recognized in every runtime.

### 12.1. Extensions Do Not Automatically Alter Every API

- `cu` gained Java 10 support in `Currency.getInstance(locale)`. That does not imply every currency-related API updates all values or symbols according to a desired policy.
- `fw` is supported in week logic such as `WeekFields.of(locale)`; it does not automatically change an enterprise work schedule.
- `rg` can be consulted by appropriate formatting or currency factories, **without modifying** the base country component.
- `tz` has effect in supporting time APIs, **without configuring the process time zone or external connections**.
- `nu` and `ca` affect certain formatters/data providers, not the entire Java runtime.

Consult the Javadoc of the actual service rather than assuming a key in a language tag suffices.

### 12.2. CLDR Data and Locale Providers

Language data, formats, currency symbols, region names, and the like can vary across Unicode/CLDR versions and runtime configurations. Available locales may also be restricted in a minimized runtime image.

Therefore:

- Do not store translated country names as canonical codes.
- Do not hardcode a provider translation as an invariant across JDKs.
- For machine-readable data, use explicitly specified formats instead of localized output.
- For critical UI, test against the actual target JDK/provider and supported language tags.
- If an extension is unsupported by a provider, have an explicit product fallback/policy.

## 13. Configuration Design: Separating `uiLocale`, `formatLocale`, `currency`, and `zone`

A clean model:

~~~java
record UserPresentationOptions(
        Locale uiLocale,
        Locale formatLocale,
        Currency currency,
        ZoneId zoneId
) {
    UserPresentationOptions {
        Objects.requireNonNull(uiLocale);
        Objects.requireNonNull(formatLocale);
        Objects.requireNonNull(currency);
        Objects.requireNonNull(zoneId);
    }
}
~~~

This snippet requires importing `Locale`, `Currency`, `ZoneId`, and `Objects`. Each field represents a distinct preference. Using `record` (Java 16+) conveniently creates a data carrier whose fields cannot be reassigned; `Locale`, `Currency`, and `ZoneId` are all suitable value types. If mutable objects are ever added to a record in practice, defensive copying should still be considered.

Example reading the configured options:

~~~java
var prefs = new UserPresentationOptions(
        Locale.forLanguageTag("vi-VN"),
        Locale.GERMANY,
        Currency.getInstance("USD"),
        ZoneId.of("Asia/Ho_Chi_Minh"));

String regionName = Locale.US
        .getDisplayCountry(prefs.uiLocale());

String amountText = NumberFormat
        .getNumberInstance(prefs.formatLocale())
        .format(12345.67);
~~~

This is strictly for presentation. Do not use `NumberFormat.getCurrencyInstance(Locale.GERMANY)` and assume the transaction is in EUR when the contract specifies USD. When formatting an amount **in a specific currency**, obtain a currency formatter for the format locale, then call `setCurrency(prefs.currency())` on that dedicated formatter instance and manage fraction digits/rounding per business rules.

### 13.1. Do Not Tie Formatting Region to Access Permissions

Do not make feature-access decisions based on `Locale.getCountry()`. A locale's country is merely a formatting context preference, not a verified source of legal jurisdiction, user address, or authorization.

A user might choose `en-US` for the UI while residing in another country; that is normal. Keep sensitive data and authorization logic separate from user preferences.

## 14. Language-Tag Codes and Validation

`Locale.forLanguageTag(String)` is suitable for accepting common BCP 47 language tags:

~~~java
Locale a = Locale.forLanguageTag("vi-VN");
Locale b = Locale.forLanguageTag("en-US-u-fw-mon");
Locale c = Locale.forLanguageTag("zh-Hant-TW");
~~~

If the system needs stricter **syntax** validation, consider `Locale.Builder`:

~~~java
Locale supported = new Locale.Builder()
        .setLanguageTag("vi-VN")
        .build();
~~~

`Locale.Builder` can throw `IllformedLocaleException` if a field or tag is syntactically invalid. Yet **valid syntax** does not guarantee **translations exist** or every extension is supported: validate against the set of locales permitted by your product.

### 14.1. A Language Tag Is Not Free-Text Describing a Country Name

Do not pass `"Vietnamese in Germany"` straight into `Locale.forLanguageTag` expecting it to understand your intent. Language tags follow a formal grammar; use `vi-DE` or two separate locales when the actual requirement is Vietnamese UI and German formatting. Do not overload too many independent business choices into a single tag when they are orthogonal.

### 14.2. Store Codes, Not Translated Names

In databases/configs, store `"vi-VN"`, `"de-DE"`, or product-supported codes. Display names like "Tiếng Việt" or "Deutsch" are generated **at UI render time** from the current display locale, rather than treated as immutable IDs.

### 14.3. Missing or Unsupported Inputs

Maintain an ordered fallback policy: user-selected locale → organization locale → application locale. Avoid relying implicitly on the server default, especially in multi-region deployments. For machine-facing formatting, use protocol-specified canonical formats rather than user preferences.

## 15. Choosing UI Language and Format Locale in HTTP

The `Accept-Language` header can **hint** at which language the user prefers for content. However, do not directly infer from this header:

- Current physical country.
- Order currency.
- Tax or shipping address.
- Time zone.
- An account-pinned UI language explicitly saved by the user.

An application can offer separate language and regional format settings. A sensible policy:

1. If the user has saved a UI language, prioritize that setting.
2. Otherwise, negotiate against the set of **genuinely supported** languages, optionally using `Accept-Language`.
3. If the user has a separate regional format preference, use it for numbers/dates.
4. Otherwise, use a well-defined product default.
5. Currency and time zone must come from business data/contracts or dedicated selections.

Java provides `Locale.LanguageRange` and `Locale.lookup`/`filter` for matching language tags, though usage must align with the application's supported locale list. Matching a tag does not conjure translations if resource bundles do not exist.

## 16. Common Misconceptions

| Misconception | Fact |
| --- | --- |
| “`getLanguage()` returns the translated language name.” | It returns a code like `en`, `vi`, `de`. Use `getDisplayLanguage(displayLocale)` for display names. |
| “`getCountry()` returns the user-visible country name.” | It returns a region code like `US`, `DE`; use `getDisplayCountry(displayLocale)` for localized names. |
| “The country code on `Locale` tells you the current geographic location.” | No; it is a locale configuration component. |
| “UI language and number formatting must share the same locale.” | No. You can separate `uiLocale` and `formatLocale`. |
| “`Locale.Category.DISPLAY` and `FORMAT` were introduced in Java 10.” | No; categories existed earlier. Java 10 expanded certain **Unicode language-tag extensions** via JEP 314. |
| “No-argument `getDisplayCountry()` uses the `FORMAT` default.” | No; it uses the `DISPLAY` default. |
| “No-argument `NumberFormat.getNumberInstance()` uses the `DISPLAY` default.” | No; it uses the `FORMAT` default. |
| “`Locale.getDefault()` is guaranteed to equal both `DISPLAY` and `FORMAT`.” | Not when category defaults are configured differently. |
| “Calling `Locale.setDefault` per request is a safe personalization approach.” | No; it mutates global JVM state and can affect other users. |
| “`en-DE` is equivalent to `en-US` because both have language `en`.” | No; regions differ and can produce different formatting conventions. |
| “`Locale.GERMANY` automatically translates all English text to German.” | No. Separate translation resources are required. |
| “`rg` automatically changes `getCountry()` on the tag.” | No. Region override affects supporting APIs while the base country remains unchanged. |
| “`cu` exchanges money and applies FX rates for a transaction.” | No. It is an extension selecting currency metadata in appropriate APIs. |
| “`fw` always changes the language of weekday names.” | No; it affects the first day of week in supporting APIs. |
| “`tz` sets the system time zone for all operations.” | No; only certain i18n/time services apply the extension. |
| “`DateTimeFormatter.withLocale` is identical to `localizedBy` for `tz`/calendar extensions.” | They must not be treated as equivalent. |
| “A syntactically valid tag guarantees the JDK has full localization data.” | No; it depends on providers and locale data. |
| “Localized output from `NumberFormat` can be stored as an invariant numeric protocol.” | No; use proper protocol formats/serializers for machine-to-machine exchange. |
| “Using translated country names as database keys is stable.” | No; store appropriate standard region codes. |
| “`Locale` also determines the currency of every business monetary amount.” | No; currency code and transaction amount should be kept separate. |

## 17. Practice Questions and Answers

### Question 1 — Identifying Language and Region

~~~java
Locale locale = Locale.forLanguageTag("en-DE");
~~~

**Question:** What do `getLanguage()` and `getCountry()` return?

**Answer:** `"en"` and `"DE"`, respectively. English is preserved in the language field; region is Germany.

### Question 2 — Country Name in Different Languages

~~~java
Locale target = Locale.US;
var name1 = target.getDisplayCountry(Locale.ENGLISH);
var name2 = target.getDisplayCountry(
        Locale.forLanguageTag("vi-VN"));
~~~

**Answer:** Both describe the US region; the displayed names in the two languages can differ. `target.getCountry()` remains `US`.

### Question 3 — Using the Wrong Default Category

An application wants country names in Vietnamese UI language, but retrieves `Locale.getDefault(Locale.Category.FORMAT)` (currently `de-DE`) and passes it to `getDisplayCountry(...)`.

**Answer:** It may receive German names, unsuitable for the UI. Use the user's display locale or the `DISPLAY` default.

### Question 4 — German Number Formatting

~~~java
var amount = NumberFormat
        .getNumberInstance(Locale.GERMANY)
        .format(12345.67);
~~~

**Answer:** The result on the tested JDK is `12.345,67`. Formatting rules are selected by the explicitly passed locale.

### Question 5 — Setting Both Categories Independently

How can `Locale.US.getDisplayCountry()` use Vietnamese while `NumberFormat.getNumberInstance()` uses German conventions?

**Answer:** You can set the `DISPLAY` default to `vi-VN` and the `FORMAT` default to `de-DE` in a **demo/JVM you control**, or better yet in multi-user applications pass the two locales explicitly to each API. Do not mutate global defaults per request.

### Question 6 — Currency Extension

~~~java
Locale loc = Locale.forLanguageTag("en-US-u-cu-eur");
Currency currency = Currency.getInstance(loc);
~~~

**Answer:** `currency.getCurrencyCode()` is `EUR` on JDKs supporting JEP 314 as in the test environment. Base language and region remain `en` and `US`; no exchange-rate conversion takes place.

### Question 7 — Region Override

~~~java
Locale loc = Locale.forLanguageTag("en-US-u-rg-gbzzzz");
~~~

**Question:** Is `loc.getCountry()` equal to `GB`?

**Answer:** No, it stays `US`. `rg=gbzzzz` is an extension directing certain APIs to use GB regional conventions. With `Currency.getInstance(loc)` in the tested environment, the result is GBP.

### Question 8 — First Day of Week

~~~java
var loc = Locale.forLanguageTag("en-US-u-fw-mon");
var day = WeekFields.of(loc).getFirstDayOfWeek();
~~~

**Answer:** `MONDAY` on APIs supporting the `fw` extension. This does not change the language field to another language.

### Question 9 — Time Zone and Formatter

~~~java
var tz = Locale.forLanguageTag("en-US-u-tz-uslax");
var f = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.SHORT)
        .localizedBy(tz);
~~~

**Answer:** On the tested JDK, `f.getZone()` is `America/Los_Angeles`. `withLocale(tz)` is not completely equivalent to `localizedBy(tz)` regarding time-zone overrides.

### Question 10 — `nu` Does Not Translate Content

~~~java
Locale loc = Locale.forLanguageTag("en-US-u-nu-arab");
~~~

**Answer:** Language remains `en` and country remains `US`; the `nu=arab` extension is only a numbering-system hint for supporting formatting APIs. It does not translate the label "Save."

### Question 11 — Choosing Time Zone from Country

A user has locale `en-US`. Can you assert their time zone is New York?

**Answer:** No. The United States spans multiple time zones and `Locale` is only a locale preference. Use an explicitly determined `ZoneId`.

### Question 12 — Country Name as a Data Key

You want to store the US region in a database, and currently hold the string from `getDisplayCountry(vi-VN)`.

**Answer:** Store the region **code** `US` or an appropriate standard business code, not the translated country name, because translated names can change across languages and providers.

### Question 13 — Number Formatting for a Parser

Service A sends numbers to Service B using a protocol requiring `.` as the decimal point. Should you let `NumberFormat` pick the user's locale?

**Answer:** No. Use the protocol-specified format and an appropriate serializer; the user's locale applies only to **presentation**.

### Question 14 — Language Tag Parsed, Yet Support Missing

`Locale.forLanguageTag("...")` constructs an object, yet the service does not change formatting as expected. Is Java ignoring the entire Locale?

**Answer:** Not necessarily. Certain extensions/types may be unsupported by that API/provider; check the service contract, available locale data, and fallbacks. Parsing a tag is distinct from applying all extensions.

### Question 15 — Risks of Mutating Global Defaults

An endpoint calls `Locale.setDefault(Locale.Category.FORMAT,...)` for every request, then executes `NumberFormat.getNumberInstance()`.

**Answer:** This design is unsafe under concurrent requests. Store the locale per request/user and pass it to `NumberFormat.getNumberInstance(locale)`; do not mutate global JVM state for per-user personalization.

## 18. Checklist When Building Multi-Language and Multi-Region UIs

- [ ] Is **UI language** stored separately (`uiLocale`) and used to select translation resources?
- [ ] Are **formatting conventions** stored separately (`formatLocale`) and passed to number/date formatters?
- [ ] Are `getLanguage()` and `getDisplayLanguage(...)` clearly distinguished?
- [ ] Are `getCountry()` and `getDisplayCountry(...)` clearly distinguished?
- [ ] When an API takes no locale, do you know whether it reads the `DISPLAY` or `FORMAT` default?
- [ ] Is `Locale.setDefault` avoided for individual requests?
- [ ] Are `Locale.forLanguageTag` or `Locale.Builder` used with supported language tags?
- [ ] Is it clear that `en-US` and `en-DE` share a language but differ in region?
- [ ] Do you avoid inferring geolocation, address, or citizenship from region?
- [ ] Are `Currency` and transaction monetary values separated from format locales?
- [ ] Is `ZoneId` stored separately for time data?
- [ ] Are `nu`, `ca`, and Java 10 extensions `cu`, `fw`, `rg`, `tz` considered only where genuinely needed?
- [ ] Have you verified that the specific i18n API supports the chosen extension?
- [ ] Has CLDR/provider data been checked in actual target runtimes (especially minimized runtime images)?
- [ ] Have you avoided hardcoding display names as database codes or column values?
- [ ] Is the set of locales/languages restricted to those the application actually translates?
- [ ] Are machine-to-machine protocols formatted canonically, independent of UI locale?
- [ ] Are locale tests isolated from global defaults in multithreaded servers?
- [ ] Are combinations like `vi-VN` display + `de-DE` format tested to catch swapped locales?

## 19. Official Still-Applicable Documentation

- [Java SE API — `Locale`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): language tag structure, `getLanguage`, `getCountry`, `getDisplayLanguage`, `getDisplayCountry`, the two `Locale.Category` values, category defaults, and Unicode extensions.
- [JEP 314 — Additional Unicode Language-Tag Extensions (Java 10)](https://openjdk.org/jeps/314): the `cu`, `fw`, `rg`, `tz` keys and APIs expanded in Java 10.
- [Internationalization Enhancements in JDK 10](https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-10.htm): official release-specific internationalization guide.
- [Java SE API — `NumberFormat`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): format locale, `FORMAT` default, and relevant Unicode locale extensions.
- [Java SE API — `Currency`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Currency.html): resolving currency code by locale and `cu`/`rg` extensions when supported.
- [Java SE API — `WeekFields`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/WeekFields.html): first day of week, week rules, and relevant locale extensions.
- [Java SE API — `DateTimeFormatter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html): `withLocale`, `localizedBy`, and locale/extension-aware date/time formatting.
- [Java SE API — `ZoneId`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneId.html): time-zone IDs independent of display locale and country code.
- [Java SE API — `ResourceBundle`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ResourceBundle.html): resolving translation resources by locale and fallbacks.
- [BCP 47 — IETF Language Tags](https://www.rfc-editor.org/rfc/rfc5646.html): language tag standard compatible with `Locale.forLanguageTag`.
- [Unicode LDML / UTS #35](https://unicode.org/reports/tr35/): Unicode locale extension keywords and formatting data, with support varying by JDK/provider.

**Final takeaway:** **Language** indicates the language or translation context; **region** contributes to cultural and formatting conventions; **display locale** governs how language/country names are rendered to users; **format locale** governs how numbers/dates are represented in appropriate APIs. Java provides two default categories `DISPLAY`/`FORMAT` to separate purposes, and Java 10 expanded usability of `cu`, `fw`, `rg`, and `tz`. Pass locales explicitly in multi-user applications, manage currency and time zones separately, and never confuse translated labels with data codes or physical location.