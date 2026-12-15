# ResourceBundle, Locale, and Locale-Aware Formatting in Java 27

Applications serving users across multiple countries often need to vary **display language**, **number formatting**, **currency**, **dates and times**, and certain text-processing rules. In Java 27, three key groups of APIs address these requirements:

- `java.util.Locale`: represents the user's choice of language, script, and region.
- `java.util.ResourceBundle`: retrieves messages, labels, and resources translated for a `Locale`.
- Formatting APIs such as `java.text.MessageFormat`, `java.text.NumberFormat`, and `java.time.format.DateTimeFormatter`: produce text, numbers, and dates/times following each locale's conventions.

This lesson focuses on using current Java SE 27 APIs, organizing UTF-8 translations, fallback mechanisms, and practical considerations for real-world application deployment.

## 1. Internationalization and Localization

**Internationalization (i18n)** is designing an application so it can adapt to multiple languages and regions without modifying business logic for each market.

**Localization (l10n)** is providing translations and specific presentation rules for a given language or region.

For example, an ordering application has the same underlying data:

~~~text
User name: An
Order count: 1250
Expected delivery date: 2026-12-02
Payment amount: 1250000 VND
~~~

Yet it can be displayed in Vietnamese or English, with corresponding number and date conventions. **The data values do not change**, while the user-facing representation varies by locale.

Three concerns must be separated:

| Concept | Answers the question | Example |
|---|---|---|
| Language | What language does the user read messages in? | Vietnamese, English |
| Region and display conventions | How are numbers, dates, and symbols formatted? | `vi-VN`, `en-US` |
| Time zone | What local time did an instant occur at the observer's location? | `Asia/Ho_Chi_Minh`, `Europe/Paris` |

`Locale` does not automatically translate application-authored text and does not determine the time zone. Provide translations via `ResourceBundle` and choose a `ZoneId` when the problem involves absolute instants.

## 2. Locale: Language, Region, and BCP 47

`Locale` belongs to the `java.util` package. This object describes language and regional preferences, typically based on a **BCP 47 language tag**.

Examples:

| Language tag | Common meaning |
|---|---|
| `vi` | Vietnamese, region unspecified |
| `vi-VN` | Vietnamese in Vietnam |
| `en-US` | English in the United States |
| `en-GB` | English in the United Kingdom |
| `fr-FR` | French in France |
| `zh-Hant-TW` | Chinese, Traditional script, in Taiwan |

In a language tag, subtags are typically joined with hyphens (`-`). Language codes are usually lowercase, region codes uppercase, and script codes written like `Hant` or `Latn`.

### 2.1. Creating and Reading a Locale

In Java 27, the simplest approach is `Locale.forLanguageTag(...)`:

~~~java
import java.util.Locale;

public class LocaleExample {
    public static void main(String[] args) {
        Locale vietnam = Locale.forLanguageTag("vi-VN");
        Locale britishEnglish = Locale.forLanguageTag("en-GB");

        System.out.println(vietnam.getLanguage());         // vi
        System.out.println(vietnam.getCountry());          // VN
        System.out.println(vietnam.toLanguageTag());       // vi-VN
        System.out.println(britishEnglish.toLanguageTag()); // en-GB
    }
}
~~~

You can also use `Locale.of("vi", "VN")` when you already have separate language and region codes. When input arrives as a language tag, `forLanguageTag` expresses intent clearly and preserves appropriate BCP 47 components.

`Locale.ROOT` is the language- and region-neutral locale. It is useful for operations needing results independent of the user's language; it is not a choice for translating or presenting user-facing content.

### 2.2. Valid Language Tags Differ from Supported Translations

`Locale.forLanguageTag("fr-FR")` creates a `Locale` object; that **does not mean** the application already has French translations.

Similarly, the runtime may include formatting data for a locale, yet the application must still supply its own labels, content, and messages.

`Locale.forLanguageTag` handles certain malformed tags leniently. When input is a user-submitted string, validate it and check against the list of locales the application actually supports. If strict BCP 47 syntax validation is needed, use `Locale.Builder`:

~~~java
import java.util.IllformedLocaleException;
import java.util.Locale;

static Locale parseStrictly(String tag) {
    try {
        return new Locale.Builder()
                .setLanguageTag(tag)
                .build();
    } catch (IllformedLocaleException ex) {
        throw new IllegalArgumentException(
                "Invalid language tag: " + tag, ex
        );
    }
}
~~~

Syntax validation is only one step; the application must also decide whether to support that locale.

### 2.3. Default Locale and Locale.Category

The JVM has a default locale. You can read it via:

~~~java
Locale current = Locale.getDefault();

Locale forFormatting =
        Locale.getDefault(Locale.Category.FORMAT);

Locale forDisplay =
        Locale.getDefault(Locale.Category.DISPLAY);
~~~

The two categories serve different meanings: `FORMAT` governs formatting conventions, whereas `DISPLAY` applies to display names of languages and regions.

In applications with multiple users or concurrent requests, **pass Locale explicitly** to the APIs being used:

~~~java
Locale locale = Locale.forLanguageTag("vi-VN");
NumberFormat format = NumberFormat.getNumberInstance(locale);
~~~

`Locale.setDefault(...)` alters a global JVM setting and can affect other components. Therefore, never mutate the application-wide default locale whenever a single user switches languages.

## 3. What Is ResourceBundle?

`ResourceBundle` is an API for looking up resources by **key** and locale. A resource bundle typically stores application labels, headings, notifications, and sentence templates.

For instance, instead of hardcoding:

~~~java
System.out.println("Welcome back!");
~~~

an application can look it up:

~~~java
ResourceBundle bundle =
        ResourceBundle.getBundle("i18n.messages", locale);

System.out.println(bundle.getString("welcome.back"));
~~~

This call searches for the value of key `welcome.back` in the bundle appropriate for `locale`. Vietnamese or English text lives in resource files, while business code only references the key.

Benefits:

- Separates translations from Java code.
- Keeps shared keys consistent across languages.
- Supports selecting translations by language and region.
- Includes a parent-locale lookup mechanism when a key or specific bundle is missing.
- Allows adding new languages without duplicating business logic.

**ResourceBundle is not an automatic translation system.** The content for each key must be supplied by the application or a localization workflow.

## 4. Organizing Bundles with `.properties` Files

For plain string translations, the standard implementation uses `.properties` files loaded by Java through `PropertyResourceBundle`.

Example project layout:

~~~text
locale-demo/
├── src/
│   └── I18nDemo.java
├── resources/
│   └── i18n/
│       ├── messages.properties
│       ├── messages_vi.properties
│       ├── messages_vi_VN.properties
│       └── messages_en.properties
└── out/
~~~

These files belong to the same bundle family with the **base name** `i18n.messages`.

| File | When applied |
|---|---|
| `messages.properties` | Root bundle, used as the fallback resource |
| `messages_vi.properties` | General Vietnamese translation |
| `messages_vi_VN.properties` | Regional overrides for Vietnamese in Vietnam |
| `messages_en.properties` | English translation |

Note the difference: language tags use hyphens (`vi-VN`), whereas bundle filenames use underscores (`messages_vi_VN.properties`). Dots in the base name `i18n.messages` correspond to the directory path `i18n/messages...`.

### 4.1. Defining Content for Each Bundle

Contents of `resources/i18n/messages.properties`:

~~~properties
app.title=Localization example
welcome=Hello, {0}!
order.count=You have {0,number,integer} orders.
delivery.date=Expected delivery date:
~~~

Contents of `resources/i18n/messages_vi.properties`:

~~~properties
app.title=Ví dụ bản địa hóa
welcome=Xin chào, {0}!
order.count=Bạn có {0,number,integer} đơn hàng.
delivery.date=Ngày giao hàng dự kiến:
~~~

Contents of `resources/i18n/messages_vi_VN.properties`:

~~~properties
app.title=Ví dụ bản địa hóa tại Việt Nam
~~~

Contents of `resources/i18n/messages_en.properties`:

~~~properties
app.title=Localization example
welcome=Hello, {0}!
order.count=You have {0,number,integer} orders.
delivery.date=Expected delivery date:
~~~

`messages_vi_VN.properties` overrides only the `app.title` key. Other keys can be resolved from the parent bundle `messages_vi.properties` and then the root bundle.

### 4.2. UTF-8 in Java 27

`.properties` files containing Vietnamese should be saved in **UTF-8**. `PropertyResourceBundle` in modern Java supports reading UTF-8 by default when loaded from byte streams; it includes fallback to ISO-8859-1 if invalid UTF-8 sequences are detected in default mode.

For new projects, standardize all translation files on UTF-8 so they can be read and edited directly:

~~~properties
account.created=Your account has been created successfully.
~~~

There is no need to convert every accented character into legacy Unicode escape sequences. However, **syntax characters of properties files still carry special meaning**, such as `=`, `:`, `#`, `!`, or backslashes. If they are needed in special positions within a key or value, apply properties-format escaping rules.

## 5. Complete Example: Loading ResourceBundle by Locale

Create `src/I18nDemo.java`:

~~~java
import java.text.MessageFormat;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;
import java.util.ResourceBundle;

public class I18nDemo {
    public static void main(String[] args) {
        String languageTag = args.length > 0 ? args[0] : "vi-VN";
        Locale locale = Locale.forLanguageTag(languageTag);

        ResourceBundle bundle =
                ResourceBundle.getBundle("i18n.messages", locale);

        String greeting = new MessageFormat(
                bundle.getString("welcome"), locale
        ).format(new Object[] {"An"});

        String orders = new MessageFormat(
                bundle.getString("order.count"), locale
        ).format(new Object[] {1234});

        String number = NumberFormat.getNumberInstance(locale)
                .format(1234567.89);

        String delivery = LocalDate.of(2026, 12, 2).format(
                DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
                        .withLocale(locale)
        );

        System.out.println(bundle.getString("app.title"));
        System.out.println(greeting);
        System.out.println(orders);
        System.out.println(number);
        System.out.println(
                bundle.getString("delivery.date") + " " + delivery
        );
    }
}
~~~

The program accepts a language tag via command-line arguments and uses the same locale for both message translations and data formatting.

From the project root directory, compile:

~~~shell
javac -encoding UTF-8 -d out src/I18nDemo.java
~~~

Run on **Windows**:

~~~powershell
java -cp "out;resources" I18nDemo vi-VN
java -cp "out;resources" I18nDemo en-US
~~~

Run on **Linux/macOS**:

~~~shell
java -cp "out:resources" I18nDemo vi-VN
java -cp "out:resources" I18nDemo en-US
~~~

The `resources` directory must be on the classpath so the JVM can locate `i18n/messages.properties`. The `javac` command compiles Java code; it **does not automatically copy `.properties` files** into `out`.

When run with `vi-VN`, the program picks the title from `messages_vi_VN.properties`, inherits the remaining messages from the Vietnamese bundle, and formats numbers and dates using the corresponding locale data. With `en-US`, the program uses the English bundle and US English formatting conventions.

Thousands separators, month names, and presentation details can vary depending on the locale data bundled with the JDK. Therefore, do not treat a formatted output string printed on machine A as an immutable contract across every JDK release or operating system.

## 6. ResourceBundle Lookup and Fallback Mechanism

The call:

~~~java
Locale locale = Locale.forLanguageTag("vi-VN");
ResourceBundle bundle =
        ResourceBundle.getBundle("i18n.messages", locale);
~~~

typically looks up candidates from most specific to most general:

~~~text
i18n/messages_vi_VN.properties
             |
             v
i18n/messages_vi.properties
             |
             v
i18n/messages.properties
~~~

If the `vi_VN` bundle exists but does not contain the key `welcome`, Java can find that key in the parent `vi` bundle. If files for the requested language do not exist, the default bundle-loading algorithm may also check the **JVM's default locale** before falling back to the root bundle. Thus, do not assume fallback always maps directly from an unsupported locale to English.

### 6.1. Checking the Actual Selected Bundle Locale

~~~java
Locale requested = Locale.forLanguageTag("vi-VN");

ResourceBundle bundle =
        ResourceBundle.getBundle("i18n.messages", requested);

System.out.println("Requested: " + requested.toLanguageTag());
System.out.println("Bundle: " + bundle.getLocale().toLanguageTag());
~~~

`getLocale()` reports the locale of the **actual selected bundle**, which can differ from the requested locale after fallback. For the root bundle, the returned locale may be `Locale.ROOT`.

This method helps diagnose missing translations. However, it does not tell whether an individual key came from the leaf bundle or a parent bundle.

### 6.2. What Happens When a Bundle or Key Cannot Be Found?

If no bundle matching the base name is found, `ResourceBundle.getBundle` throws `MissingResourceException`.

If a bundle is found but a key is missing from that bundle and its entire parent chain, `bundle.getString(key)` also throws `MissingResourceException`.

~~~java
import java.util.MissingResourceException;
import java.util.ResourceBundle;

try {
    String label = bundle.getString("menu.settings");
    System.out.println(label);
} catch (MissingResourceException ex) {
    System.err.println("Missing translation key: menu.settings");
}
~~~

In the snippet above, `bundle` is assumed to be the object loaded in the previous step. In real applications, catch missing keys in tests and release checks. Catching the exception to display placeholder text should only be an explicit design decision, not a way to silently ignore localization bugs.

### 6.3. Controlling Fallback Policy

For products supporting only a defined set of languages, resolve the application's supported locale **before** calling `getBundle`:

~~~java
import java.util.Locale;
import java.util.Set;

static Locale selectSupportedLocale(String input) {
    Set<String> supported = Set.of("vi-VN", "en-US");

    if (!supported.contains(input)) {
        return Locale.forLanguageTag("vi-VN");
    }

    return Locale.forLanguageTag(input);
}
~~~

This is a simple allowlist example; production systems may also need to normalize valid language tags and match user preferences.

If custom fallback logic is needed in an unnamed-module application, `ResourceBundle.Control` can customize bundle lookup. **In named modules, `getBundle` overloads taking `ResourceBundle.Control` are not supported.** In modern modular designs needing custom providers, look into the `ResourceBundleProvider` mechanism.

The simplest approach for most applications remains organizing complete bundle files, supporting only tested locales, and keeping a valid root bundle.

## 7. Parameterized Messages with MessageFormat

For messages containing user names, counts, or dynamic values, avoid concatenating fragments in fixed Java word order:

~~~java
// Hard to translate when each language has different word order
String message = "Hello, " + name + "!";
~~~

Define the entire sentence in the resource file and insert data via placeholders.

Example `messages_vi.properties`:

~~~properties
greeting=Xin chào, {0}!
payment=Đơn {0} có {1,number,integer} sản phẩm.
~~~

Example `messages_en.properties`:

~~~properties
greeting=Hello, {0}!
payment=Order {0} has {1,number,integer} items.
~~~

Java code:

~~~java
import java.text.MessageFormat;
import java.util.Locale;
import java.util.ResourceBundle;

static String translate(
        ResourceBundle bundle,
        Locale locale,
        String key,
        Object... args) {

    MessageFormat format =
            new MessageFormat(bundle.getString(key), locale);

    return format.format(args);
}
~~~

Calling the method:

~~~java
String message = translate(
        bundle,
        locale,
        "payment",
        "A1024",
        1250
);
~~~

Key placeholders:

| Pattern | Meaning |
|---|---|
| `{0}` | First argument |
| `{1}` | Second argument |
| `{1,number}` | Second argument, formatted as a locale-aware number |
| `{1,number,integer}` | Second argument, formatted as an integer |
| `{1,number,percent}` | Second argument, formatted as a percentage |

Translators can reorder `{0}` and `{1}` to match the grammar of the target language without altering Java code.

### 7.1. Single Quotes in MessageFormat

`MessageFormat` uses single quotes `'` to mark text segments that should not be parsed for placeholders. Therefore, to display a literal single quote in a pattern, write two consecutive single quotes.

Example:

~~~properties
# messages_en.properties
message=You''re viewing {0}.
~~~

When `"Java"` is passed, the displayed message is `You're viewing Java.`.

If a translator violates escaping rules, placeholders may fail to substitute as expected. Validate all message patterns during localization testing.

### 7.2. Limitations with Plurals and Complex Grammar

Not every language forms plural sentences by adding a single suffix. Standard Java `MessageFormat` supports certain formatting styles and choices, yet fully handling language-specific plural and gender rules requires careful design.

For products with complex pluralization requirements, choose a solution supporting the target locales' rules and test with translators. Do not manually append `"s"` or copy English plural structures across all languages.

## 8. Formatting Numbers, Percentages, and Currencies

`NumberFormat` in `java.text` provides locale-dependent number formats. Example:

~~~java
import java.text.NumberFormat;
import java.util.Locale;

public class NumberLocaleExample {
    public static void main(String[] args) {
        Locale vietnam = Locale.forLanguageTag("vi-VN");
        Locale unitedStates = Locale.forLanguageTag("en-US");

        double amount = 1234567.89;
        double ratio = 0.125;

        System.out.println(
                NumberFormat.getNumberInstance(vietnam).format(amount)
        );
        System.out.println(
                NumberFormat.getNumberInstance(unitedStates).format(amount)
        );

        System.out.println(
                NumberFormat.getPercentInstance(vietnam).format(ratio)
        );
        System.out.println(
                NumberFormat.getPercentInstance(unitedStates).format(ratio)
        );
    }
}
~~~

`getNumberInstance(locale)` chooses digits, grouping separators, and decimal separators per locale. `getPercentInstance(locale)` takes a ratio, such as `0.125` mathematically corresponding to 12.5%; display and rounding depend on formatting rules.

Do not store business data or pass API payloads using user-formatted number strings. Keep appropriate numeric types for computation, and apply localization only at the presentation layer.

### 8.1. Currency Depends on Both Locale and Currency Unit

`NumberFormat.getCurrencyInstance(locale)` usually defaults to the currency associated with that locale. However, the **transaction currency** is a separate piece of business data.

For example, a customer in the United States might view a product price in VND. To format an amount using the reader's locale and a specific currency code, combine `NumberFormat` and `Currency`:

~~~java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

public class CurrencyExample {
    public static void main(String[] args) {
        Locale displayLocale = Locale.forLanguageTag("en-US");
        Currency currency = Currency.getInstance("VND");
        BigDecimal amount = new BigDecimal("1250000");

        NumberFormat format =
                NumberFormat.getCurrencyInstance(displayLocale);

        format.setCurrency(currency);

        int digits = currency.getDefaultFractionDigits();
        if (digits >= 0) {
            format.setMinimumFractionDigits(digits);
            format.setMaximumFractionDigits(digits);
        }

        System.out.println(format.format(amount));
    }
}
~~~

`setCurrency` changes the formatter's currency unit, yet **does not automatically guarantee updating the fraction digit count**. Therefore, the snippet explicitly applies the currency's default fraction digits when defined.

In financial systems, rounding rules, decimal precision, and representation may follow dedicated domain rules. `Locale` addresses presentation conventions only.

### 8.2. Formatting Is Not Input Validation

`NumberFormat` can also parse a locale-formatted number string with `parse(...)`. However, parsing may accept only a prefix of the string depending on mode and configuration.

For input forms, verify that the entire string was parsed and validate business rules. Do not blindly strip commas or periods before parsing, because those characters carry different meanings across locales.

## 9. Formatting Dates and Times with java.time

In Java 27, `java.time` and `DateTimeFormatter` are the right choices for working with dates and times. These APIs support locale-aware formatting while cleanly separating dates/times, instants, and time zones.

Example formatting a date:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

public class DateLocaleExample {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2026, 12, 2);

        Locale vietnam = Locale.forLanguageTag("vi-VN");
        Locale englishUS = Locale.forLanguageTag("en-US");

        DateTimeFormatter vietnamese =
                DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
                        .withLocale(vietnam);

        DateTimeFormatter american =
                DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
                        .withLocale(englishUS);

        System.out.println(date.format(vietnamese));
        System.out.println(date.format(american));
    }
}
~~~

`FormatStyle` provides levels such as `SHORT`, `MEDIUM`, `LONG`, and `FULL`. Depending on the locale and date-time type, this affects month names, weekdays, component ordering, and output verbosity.

Avoid using a single hardcoded pattern across all languages when you intend to display according to regional conventions.

### 9.1. Locale Is Not a Time Zone

An `Instant` represents a point on the timeline. To display that instant to a user, a time zone must be specified.

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

public class ZonedDateExample {
    public static void main(String[] args) {
        Instant instant = Instant.parse("2026-11-27T08:30:00Z");

        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Locale locale = Locale.forLanguageTag("vi-VN");

        ZonedDateTime localTime = instant.atZone(zone);

        DateTimeFormatter formatter =
                DateTimeFormatter.ofLocalizedDateTime(FormatStyle.LONG)
                        .withLocale(locale);

        System.out.println(localTime.format(formatter));
    }
}
~~~

Here, `Asia/Ho_Chi_Minh` determines the local wall-clock time, while `vi-VN` determines how the date and time are phrased. The two choices can vary independently: a user selecting English may still want to view times in Vietnam.

For data exchanged between systems, use standardized time formats such as ISO 8601 or an explicit instant. Locale-based formatting belongs in the user interface.

### 9.2. DateTimeFormatter and Concurrency

`DateTimeFormatter` is immutable once created and can be safely reused across threads.

By contrast, formatters such as `NumberFormat` and `MessageFormat` are generally not synchronized for shared concurrent use across threads. Create separate instances per operation or guard concurrent access according to your application design.

## 10. String Sorting and Case Conversion

Localization also affects text processing. Linguistic sorting order does not necessarily match the Unicode code-unit order of `String.compareTo`.

### 10.1. Using Collator for Linguistic Ordering

~~~java
import java.text.Collator;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class CollationExample {
    public static void main(String[] args) {
        Locale locale = Locale.forLanguageTag("vi-VN");
        Collator collator = Collator.getInstance(locale);

        List<String> names =
                new ArrayList<>(List.of("Bình", "Ánh", "An", "Đức"));

        names.sort(collator);
        System.out.println(names);
    }
}
~~~

`Collator` applies locale-specific text collation rules when supported by runtime data. You can tune sensitivity to case or diacritics as required; do not assume sort results remain identical across every locale dataset.

When a stable order is needed for machine keys or protocols, define explicit rules; locale-based ordering is typically suited for user-facing lists.

### 10.2. Locale-Aware Case Conversion

~~~java
String input = "Istanbul";

String forDisplay =
        input.toLowerCase(Locale.forLanguageTag("tr-TR"));

String forMachine =
        input.toLowerCase(Locale.ROOT);
~~~

Some languages have case-conversion rules that differ from English. Therefore, when converting case for displayed content or user-language search, account for the specific locale.

`Locale.ROOT` is useful when reducing dependence on the default locale in operations on technical identifiers. However, lowercasing alone is not sufficient normalization for every identifier type or Unicode matching problem.

## 11. Packaging Resources When Building Applications

In the command-line example, we added both `out` and `resources` to the classpath. When using Maven, Gradle, or another build tool, configure resource files so they are **packaged into the matching location on the runtime classpath or inside the module**.

For example, in a standard JAR:

~~~text
app.jar
├── I18nDemo.class
└── i18n/
    ├── messages.properties
    ├── messages_vi.properties
    ├── messages_vi_VN.properties
    └── messages_en.properties
~~~

`ResourceBundle.getBundle("i18n.messages", locale)` can then locate the appropriate resources.

In applications using the Java Platform Module System, resource loading is also governed by module encapsulation and resource accessibility rules. Resources inside the calling module can be loaded appropriately; when distributing bundles across separate provider modules, use the module mechanisms and `ResourceBundleProvider`.

`ResourceBundle` also caches loaded bundles. Modifying `.properties` files while the application is running does not guarantee subsequent calls will immediately see new translations. If a product requires runtime translation reloading, design cache invalidation and reload lifecycles explicitly.

## 12. Common Errors and Fixes

| Symptom | Common cause | Resolution |
|---|---|---|
| `MissingResourceException` when calling `getBundle` | No resource bundle matches the base name | Check package name, resource path, classpath, or module configuration |
| `MissingResourceException` when calling `getString` | Key is absent from the bundle and parent bundles | Compare key sets across files, add missing keys, or build intentional fallback |
| Translation appears in the wrong language | Fell back to the default locale or root bundle | Inspect `bundle.getLocale()` and the supported language list |
| Vietnamese characters are corrupted | File is not UTF-8 or encoding handling is wrong | Save resources in UTF-8 and inspect packaging |
| Placeholder `{0}` is not substituted | `MessageFormat` was not called, or pattern has quote errors | Check the pattern and single-quote `'` escaping rules |
| Numbers and dates format inconsistently | Default locale used in some code paths | Pass the same explicit `Locale` to all formatters |
| Currency shows the wrong unit | Used locale's default currency instead of transaction currency | Store ISO currency code and select `Currency` from business data |
| Displayed time is wrong | Changed locale without setting `ZoneId` | Convert `Instant` to the target time zone before formatting |
| List of names sorts unexpectedly | Sorted with `String.compareTo` by character codes | Consider `Collator` matching the user's language |
| Updating translation files still shows old text | Bundle is cached or file was not repackaged | Design deployment/reload workflow and inspect runtime artifact |

### 12.1. Do Not Use Display Output to Verify Data Accuracy

Thousands separators, decimal points, month spellings, and currency symbols belong to **presentation**. At the data and business-logic layers, use appropriate types such as `BigDecimal`, `LocalDate`, `Instant`, and ISO currency codes.

When writing tests, separate two categories:

- Tests for **business values** independent of locale.
- Tests for **localization** across the locales and runtime data versions supported by the application.

Formatted strings can be affected by CLDR and JDK versions, so control the runtime environment when asserting exact formatted text.

### 12.2. Testing ResourceBundle Across a Locale Matrix

Suppose an application supports `vi-VN` and `en-US`. You can verify:

1. Each supported locale loads its bundle successfully.
2. Required keys such as `app.title`, `welcome`, and `order.count` exist.
3. `MessageFormat` patterns are syntactically valid and retain the right placeholders.
4. Representative inputs format properly: `0`, negative numbers, decimals, percentages, and dates near month/year boundaries.
5. Vietnamese diacritics remain intact after build and packaging.
6. Unsupported locales are handled per application policy.
7. Instants format using the selected time zone, independent of language.

## 13. Applying This Workflow in Real Projects

A maintainable architecture looks like:

~~~text
Request / user preferences
           |
           v
   Determine language tag
           |
           v
  Validate supported locale
           |
           v
     Request Locale
       /          \
      v            v
ResourceBundle   Locale-aware formatters
  (messages)     (numbers, dates, currency)
      \            /
       v          v
       Presentation UI
~~~

For each request or session, use the selected locale consistently. When displaying instants, also apply the determined time zone. When displaying currency, use the transaction's currency code and business rounding rules.

Practical guidelines:

- Name keys after stable semantics, e.g., `checkout.total` or `account.created`.
- Translate complete sentences; do not concatenate sentence fragments based on one language's grammar.
- Keep placeholder names/indexes and types consistent across translations.
- Ensure resource files are packaged with the application and saved as UTF-8.
- Use `MessageFormat` for parameterized messages, `NumberFormat` for numbers/currencies, and `DateTimeFormatter` for dates/times.
- Keep locale, time zone, and currency code separate; they serve three distinct purposes.
- Check fallbacks, missing keys, and missing translations before release.
- Never alter the JVM-wide default locale per user.

## 14. Key Takeaways

- `Locale` represents language/region, but does not automatically supply application translations.
- `ResourceBundle` loads resources by base name and locale, supporting key lookup along a parent bundle chain.
- `.properties` filenames use suffixes like `_vi_VN`, whereas BCP 47 language tags use `vi-VN`.
- Java 27 supports UTF-8 `.properties` files; save Vietnamese text directly in UTF-8.
- `ResourceBundle` falls back through parent locales and may consult the JVM default locale; verify your fallback policy.
- `MessageFormat` allows placeholder order to vary by language.
- `NumberFormat` and `DateTimeFormatter` accept explicit locales to format data regionally.
- `Currency` and `ZoneId` are independent data: a locale alone does not determine transaction currency or time zone.
- `Collator` is better suited than character-code comparison when sorting user-facing text.
- For a reliable application, store structured data, localize at the presentation layer, and test the locales actually supported.

## Official References

- [Locale — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html)
- [ResourceBundle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ResourceBundle.html)
- [PropertyResourceBundle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/PropertyResourceBundle.html)
- [MessageFormat — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/MessageFormat.html)
- [NumberFormat — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/NumberFormat.html)
- [Currency — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Currency.html)
- [DateTimeFormatter — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Collator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/Collator.html)
- [ResourceBundleProvider — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/spi/ResourceBundleProvider.html)
