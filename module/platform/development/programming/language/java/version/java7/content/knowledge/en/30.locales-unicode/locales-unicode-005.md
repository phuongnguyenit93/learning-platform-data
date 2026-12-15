# Distinguishing Display Locale from Format Locale in Java

## 1. One User, Two Different Localization Needs

In a multilingual application, a user may select **French as the display language** for the interface while preferring **numbers and dates formatted according to German conventions**. This scenario makes complete sense: the language a user wants to read is not necessarily the same region/convention they prefer for viewing and entering numbers, currencies, dates, and times.

Java provides `java.util.Locale` to describe combinations of language, region, script, and Unicode extensions. Since **Java 7**, `Locale.Category` lets the JVM store two **separate** default locales:

- **`Locale.Category.DISPLAY`:** the default locale for **displaying localized names**, such as `Locale.getDisplayLanguage()`, `getDisplayCountry()`, and `getDisplayName()`; this is the category for user-interface display.
- **`Locale.Category.FORMAT`:** the default locale for **formatting numbers, currencies, dates, and times**, such as `NumberFormat.getNumberInstance()`, `NumberFormat.getCurrencyInstance()`, `DateFormat.getDateInstance()`, and `DateTimeFormatter.ofLocalizedDate(...)`.

This lesson directly addresses **"Distinguishing Display Locale from Format Locale"**, under Java 7's parent topic **"Locale and Unicode"**. This API was introduced in Java 7 **and remains supported in Java SE 21 and modern Java releases**.

**Module Special Note:** cover only knowledge that remains applicable today; do not recommend outdated or legacy approaches as modern architecture. This lesson uses `Locale.Category`, `Locale.forLanguageTag`, `NumberFormat`, `java.time.format.DateTimeFormatter`, and explicit locale parameters. `java.text.DateFormat` appears for comparison among supported APIs, though for new date/time code `java.time` is generally the better choice. Deprecated `Locale` constructors on newer JDKs or runtime system-property hacks for defaults are not recommended.

### Objectives

After this lesson, you should be able to answer:

1. How `DISPLAY` and `FORMAT` differ in **function**, not just in name.
2. Why an application might use `fr-FR` to display locale names while using `de-DE` to format numbers/dates.
3. How to read and modify both default locales using `Locale.getDefault(Locale.Category)` and `Locale.setDefault(Locale.Category, Locale)`.
4. How `Locale.getDefault()` without a category differs from the two category defaults.
5. Why `Locale.setDefault(Locale)` simultaneously sets **both** category defaults.
6. Which APIs use DISPLAY, which APIs use FORMAT, and which APIs **do not automatically** use DISPLAY.
7. When to pass an explicit `Locale` instead of relying on JVM-wide defaults.
8. Why locale differs from Unicode charset, time zone, and business currency values.
9. How to write unit tests with deterministic output even when locale names and format patterns can change across locale-data providers.
10. How to design UI, APIs, batch jobs, logging, and multi-tenant services consistently.

## 2. `Locale.Category` Is a Current Enum

Definition since Java 7:

~~~java
public static enum Locale.Category {
    DISPLAY,
    FORMAT
}
~~~

This is an **illustrative code representation** of the enum constants, not code to declare yourself because the enum is already in the JDK. Oracle Java SE 21 Javadoc describes:

| Category | Meaning | Typical examples |
| --- | --- | --- |
| `Locale.Category.DISPLAY` | Default locale for displaying user-interface information | Names of language, country, script, variant, or another `Locale` |
| `Locale.Category.FORMAT` | Default locale for formatting dates, numbers, currencies | `NumberFormat`, `DateFormat`, `DateTimeFormatter` with default locale |

Code to read both values:

~~~java
Locale displayLocale =
        Locale.getDefault(Locale.Category.DISPLAY);
Locale formatLocale =
        Locale.getDefault(Locale.Category.FORMAT);
~~~

This is a snippet requiring `import java.util.Locale;`. They can be **the same or different**. Never assume `getDefault(DISPLAY).equals(getDefault(FORMAT))` is always true.

### 2.1. Why Are Categories Needed?

A single "default locale" value is often **insufficient** for all needs. A user may operate an English-UI application while working with German numeric data; a Vietnamese speaker in the United States might want a Vietnamese UI with specific number, date, or currency formatting conventions.

`DISPLAY` and `FORMAT` allow libraries to observe **two distinct defaults**. However, these are **JVM-wide default configurations**, not preferences scoped to an HTTP request or thread. In multi-user applications, passing explicit locales per user is much safer.

### 2.2. What Locale Is, and What It Is Not

A `Locale` can contain:

- **language:** language tag, e.g. `vi`, `en`, `fr`, `de`;
- **region:** territory code, e.g. `VN`, `US`, `FR`, `DE`;
- **script:** e.g. `Latn`, `Cyrl` when meaningful;
- **variants/Unicode locale extensions:** can express preferences for calendar, numbering system, and other regional attributes.

`Locale` is **not** directly:

- String `Charset`/encoding (Java `String` holds Unicode text; reading/writing bytes still needs a charset like UTF-8).
- A time `ZoneId` (time zone and locale are two distinct concepts).
- The monetary amount or transaction currency itself (locale can determine presentation, yet domain currency must still be specified).
- UI string translations; `Locale` is a signal for resource lookup, **not an automatic translator for arbitrary English text**.
- GPS location or user citizenship.
- A guarantee that the JDK includes complete localization data for every valid `Locale`.

### 2.3. Modern Ways to Obtain a Locale

~~~java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale french = Locale.forLanguageTag("fr-FR");
Locale german = Locale.forLanguageTag("de-DE");
Locale englishUS = Locale.US;
~~~

This snippet requires `import java.util.Locale;`. `forLanguageTag` reads BCP 47 tags, which are standard and portable on Java 17+. Java 19 added `Locale.of(...)`, yet `forLanguageTag` fits well when an application receives locales as tags, such as from a user profile.

**Do not blindly use `String.replace("_","-")` and assume every tag is validated.** When accepting network input, parse/validate against the application's supported locale list and fallback policy; a representable `Locale` does not guarantee all translation/formatting resources exist.

## 3. Three Defaults: General, DISPLAY, and FORMAT

Java provides these overloads:

~~~java
Locale general = Locale.getDefault();
Locale display = Locale.getDefault(Locale.Category.DISPLAY);
Locale format  = Locale.getDefault(Locale.Category.FORMAT);
~~~

`Locale.getDefault()` without a category returns the JVM's **general default locale**. The two category overloads return the **dedicated defaults** for DISPLAY and FORMAT. When an application sets one category individually, the general default may **remain unchanged**.

### 3.1. Setting Categories Independently

~~~java
Locale.setDefault(Locale.Category.DISPLAY, Locale.FRANCE);
Locale.setDefault(Locale.Category.FORMAT, Locale.GERMANY);
~~~

This is an illustrative snippet and should not be executed inside production server requests. After both calls:

- DISPLAY becomes `fr-FR`.
- FORMAT becomes `de-DE`.
- The general default `Locale.getDefault()` **is not automatically modified by these two category-specific setters**.

If the general default was previously `en-US`, it remains `en-US`. The full runnable program prints these exact three tags and verifies them independently.

### 3.2. Does `setDefault(Locale)` Affect Both Categories?

**Yes.** Java SE Javadoc specifies:

~~~java
Locale.setDefault(Locale.US);
~~~

This call sets the **general default** and simultaneously sets the **default of every `Locale.Category`** to `Locale.US`. If DISPLAY and FORMAT previously differed, `setDefault(Locale.US)` **resets that separation**, requiring the application to re-apply category-specific defaults if needed.

This detail is crucial when reading configuration code: a library calling `Locale.setDefault(Locale.X)` can wipe out the separate UI-language and number-formatting setup established by another component.

### 3.3. Changing One Category Does Not Alter the Other

~~~java
Locale.setDefault(Locale.Category.DISPLAY, Locale.ITALY);
~~~

If FORMAT was `de-DE`, it remains `de-DE` after this call. Similarly:

~~~java
Locale.setDefault(Locale.Category.FORMAT, Locale.JAPAN);
~~~

will not alter DISPLAY from `it-IT`. Inspect them using `getDefault(category)` when diagnosing state.

### 3.4. Defaults Are Not Per-Thread

`Locale.setDefault(...)` mutates **JVM-wide configuration**, affecting other threads that use the default locale. It is not `ThreadLocal<Locale>`. An HTTP request calling `setDefault(FORMAT, userLocale)` can cause another concurrent request to **format numbers with the wrong locale**.

When per-request behavior is required, **pass `Locale` directly** into formatters or components. The demo program spawns a secondary thread confirming that updated defaults are visible from another thread, without causing a race because all mutations finish before the secondary thread starts.

### 3.5. Source of Initial Defaults

The JVM initializes default locales at startup from the host environment and system properties. Some systems distinguish category-specific system properties such as `user.language.display` and `user.language.format` along with corresponding region/script properties.

However, **do not read these system properties directly to infer the current locale** when the application may call `setDefault` at runtime: Javadoc does not guarantee that setters write back to those properties. The reliable APIs for querying current state are `Locale.getDefault()` and `Locale.getDefault(category)`. Providers and configurations can affect display data; do not hardcode arbitrary formatted strings.

## 4. DISPLAY: Representing Locale Names for Human Readers

A `Locale` object can provide an **identifier code** or a **human-readable name**. Those are two distinct kinds of data.

~~~java
Locale target = Locale.GERMANY;

String code = target.toLanguageTag();
String shown = target.getDisplayName(Locale.FRANCE);
~~~

This is an illustrative snippet. `toLanguageTag()` yields a BCP 47 tag, such as `de-DE`, suitable for storing/exchanging identifiers. `getDisplayName(Locale.FRANCE)` produces a display name suitable for French readers if supported by the provider. **Do not use display names as IDs**: names can change across CLDR/JDK data updates and are neither guaranteed unique nor stable.

### 4.1. Methods Using the Default DISPLAY Locale

| No-arg API | DISPLAY role |
| --- | --- |
| `target.getDisplayLanguage()` | Language name of `target` for the viewer, per default DISPLAY |
| `target.getDisplayCountry()` | Country/region name of `target` per default DISPLAY |
| `target.getDisplayScript()` | Script name of `target` |
| `target.getDisplayVariant()` | Supported variant name |
| `target.getDisplayName()` | Composite display name of `target` |

With `Locale.setDefault(DISPLAY, Locale.FRANCE)`:

~~~java
String a = Locale.JAPAN.getDisplayName();
String b = Locale.JAPAN.getDisplayName(Locale.FRANCE);
boolean same = a.equals(b);
~~~

When both calls run under the same provider/configuration, `same` must be true because the no-arg overload uses default DISPLAY. The demo verifies this invariant **instead of printing French names that can vary across localization datasets**.

### 4.2. Overloads Accepting an Explicit Locale

~~~java
String english = Locale.GERMANY.getDisplayName(Locale.US);
String french = Locale.GERMANY.getDisplayName(Locale.FRANCE);
String vietnamese = Locale.GERMANY.getDisplayName(
        Locale.forLanguageTag("vi-VN"));
~~~

These return display names in the **supplied locale**, independent of the current `Locale.Category.DISPLAY`. Returned strings can vary by JDK locale-data provider or translation coverage. Do not assert a fixed natural-language string in tests across multiple runtimes without pinning the data version.

### 4.3. DISPLAY Does Not Automatically Translate Application UI

A common mistake is writing:

~~~java
Locale.setDefault(Locale.Category.DISPLAY, Locale.FRANCE);
System.out.println("Save changes");
~~~

The literal string `"Save changes"` **is not translated automatically**. The DISPLAY category only acts as the default referenced by APIs designed to display localized names/labels. For UI strings, use an appropriate resource bundle, message catalog, or translation system and pass the user's explicit locale.

Resource bundle example:

~~~java
Locale userUi = Locale.forLanguageTag("vi-VN");
ResourceBundle messages = ResourceBundle.getBundle(
        "i18n.Messages", userUi);
String buttonLabel = messages.getString("button.save");
~~~

This snippet is **not standalone**; it requires importing `java.util.ResourceBundle` and having bundle files such as `i18n/Messages_vi_VN.properties` or appropriate fallbacks on the classpath/module path. `Locale` does not synthesize translations on its own. In modular applications, resource encapsulation and service provider rules also apply.

### 4.4. `ResourceBundle.getBundle(baseName)` Does Not Prefer DISPLAY Automatically

**Subtle detail:** the overload `ResourceBundle.getBundle("i18n.Messages")` uses the **general default locale** via `Locale.getDefault()`, **not the `Locale.Category.DISPLAY` default** per its contract. Do not assume "setting DISPLAY=fr-FR guarantees `getBundle(baseName)` loads French."

If the goal is UI language, pass it explicitly:

~~~java
Locale ui = Locale.getDefault(Locale.Category.DISPLAY);
ResourceBundle bundle = ResourceBundle.getBundle("i18n.Messages", ui);
~~~

This is an illustrative snippet; in multi-user apps, use each user's own `uiLocale` instead of the JVM-wide default.

### 4.5. Display Text Is Mutable Data Across Releases

A target locale can have varying country/language name spellings across Unicode CLDR releases. Therefore:

- **Database keys/URLs:** store language tags like `"fr-FR"`, not `getDisplayName()`.
- **UI:** render display names via `getDisplayName(uiLocale)`.
- **Tests:** assert locale tags, codes, invariants, or pinned data; do not assert every translated phrase across all JDKs.
- **Search/sorting:** `Collator` and Unicode normalization are separate; changing DISPLAY does not automatically make every comparator locale-aware.

## 5. FORMAT: Number, Currency, and Date/Time Conventions

`Locale.Category.FORMAT` governs the default locale for many formatting and parsing APIs.

### 5.1. NumberFormat

~~~java
Locale.setDefault(Locale.Category.FORMAT, Locale.GERMANY);
NumberFormat numbers = NumberFormat.getNumberInstance();
String rendered = numbers.format(1234567.89);
~~~

This illustrative snippet requires `import java.text.NumberFormat`. Java SE Javadoc specifies that no-arg `NumberFormat.getNumberInstance()` is equivalent to `getNumberInstance(Locale.getDefault(Locale.Category.FORMAT))`.

German formatting normally uses a comma as the decimal separator and locale-specific grouping marks, yet **do not hardcode exact space/grouping characters in cross-runtime assertions**, because CLDR/providers can differ.

### 5.2. Currency Formatting

~~~java
NumberFormat money = NumberFormat.getCurrencyInstance(Locale.GERMANY);
String label = money.format(1234.5);
~~~

In this snippet, `Locale.GERMANY` selects the **presentation style** and usually defaults to the currency tied to that region if provider data exists. Yet the **transaction currency** should be specified independently:

~~~java
NumberFormat usdInGermanStyle =
        NumberFormat.getCurrencyInstance(Locale.GERMANY);
usdInGermanStyle.setCurrency(Currency.getInstance("USD"));
~~~

The snippet requires importing `java.util.Currency` and `NumberFormat`. When an actual transaction is in USD, do not let `getCurrencyInstance(Locale.GERMANY)` accidentally present it as EUR. Specify the domain currency, rounding rules, and formatting appropriate for financial requirements.

### 5.3. DateFormat (Still Supported) and Modern Alternatives

~~~java
DateFormat legacyInterop = DateFormat.getDateInstance(
        DateFormat.MEDIUM);
~~~

This is an illustrative snippet; `DateFormat.getDateInstance()` without a locale reads the **default FORMAT** and remains a supported API. However, for new date/time code, prefer `java.time` types such as `LocalDate` and `ZonedDateTime` with `DateTimeFormatter` instead of `Date`/`Calendar` where appropriate.

### 5.4. DateTimeFormatter

~~~java
LocalDate date = LocalDate.of(2026, 11, 4);
DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG);
String output = formatter.format(date);
~~~

This snippet requires importing `java.time.LocalDate`, `DateTimeFormatter`, and `FormatStyle`. Per Java SE 21 Javadoc, `ofLocalizedDate` uses the **default FORMAT locale** at the time the formatter is created. If FORMAT is `de-DE`, the formatter has `getLocale().equals(Locale.GERMANY)`.

**Key point:** `DateTimeFormatter` is immutable. If you later call `Locale.setDefault(FORMAT, Locale.JAPAN)`, the **already-created** formatter keeps `de-DE`. A **newly created** formatter after the change uses `ja-JP`. The demo program verifies both behaviors.

You can specify the locale explicitly via:

~~~java
DateTimeFormatter frenchDate = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.LONG)
        .withLocale(Locale.FRANCE);
~~~

or `DateTimeFormatter.ofPattern("d MMM uuuu", Locale.FRANCE)` when a specific pattern is desired. **Do not call `Locale.setDefault` per request just to create a formatter**; pass the user locale directly.

### 5.5. String.format

~~~java
String localized = String.format("%,.2f", 1234567.89);
String explicit = String.format(Locale.GERMANY, "%,.2f", 1234567.89);
~~~

`String.format` without a Locale parameter uses the default **FORMAT locale**. With `FORMAT=de-DE`, both results match within the same JDK. Note that in `%,.2f`, the comma is a grouping flag in the format specifier; it is **not** a guarantee that the output grouping character is literally a comma. Actual output depends on the locale.

When emitting machine-readable protocol data, use **a standardized format with an explicit contract**, not a mutable FORMAT default.

### 5.6. Date Time Zone Is a Separate Axis

`Locale.GERMANY` does not mean every instant should be interpreted in `Europe/Berlin`; `LocalDate` has no time zone, and `Instant` represents a global point in time. When formatting an instant in the user's time zone, supply an explicit `ZoneId`:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
DateTimeFormatter display = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(Locale.forLanguageTag("vi-VN"))
        .withZone(zone);
String shown = display.format(Instant.parse("2026-11-04T12:00:00Z"));
~~~

This illustrative snippet requires importing `ZoneId`, `Instant`, and formatter classes. `Locale` determines presentation conventions; `ZoneId` determines time-zone offsets and rules. **Never use `Locale` to deduce a user's unique time zone**.

## 6. When DISPLAY Differs from FORMAT: A Canonical Scenario

Suppose first:

~~~java
Locale.setDefault(Locale.US);
Locale.setDefault(Locale.Category.DISPLAY, Locale.FRANCE);
Locale.setDefault(Locale.Category.FORMAT, Locale.GERMANY);
~~~

Then:

| Question | API | Value |
| --- | --- | --- |
| General default locale? | `Locale.getDefault()` | `en-US` |
| Display locale? | `Locale.getDefault(DISPLAY)` | `fr-FR` |
| Format locale? | `Locale.getDefault(FORMAT)` | `de-DE` |
| Display language for `Locale.JAPAN` name? | `Locale.JAPAN.getDisplayName()` | Per `fr-FR` |
| Default number formatting? | `NumberFormat.getNumberInstance()` | Per `de-DE` |
| Default currency formatting? | `NumberFormat.getCurrencyInstance()` | Per `de-DE` |
| Default `DateTimeFormatter` localized date? | `DateTimeFormatter.ofLocalizedDate(LONG)` | Per `de-DE` |
| `ResourceBundle` without explicit locale? | `ResourceBundle.getBundle(baseName)` | Usually uses **general default `en-US`**, not DISPLAY |

A reliable testing pattern:

~~~java
boolean uiMatches = Locale.JAPAN.getDisplayName()
        .equals(Locale.JAPAN.getDisplayName(Locale.FRANCE));

boolean numbersMatch = NumberFormat.getNumberInstance()
        .format(1234567.89)
        .equals(NumberFormat.getNumberInstance(Locale.GERMANY)
                .format(1234567.89));
~~~

This illustrative snippet assumes the defaults above. Both booleans are true without needing to know the exact French name for Japan or the exact German digit-grouping character chosen by the provider.

### 6.1. Why Not Print Every Localized String to Fixed Stdout?

A JDK's locale-data provider (such as CLDR or other configurations) can change display names and formatting patterns across versions. Oracle JDK 21 also offers different locale data providers depending on platform/configuration. Therefore, the demo prints **fixed locale tags along with invariants comparing no-arg overloads to explicit overloads**. That keeps tests focused on the DISPLAY/FORMAT contract and much more stable.

### 6.2. Two Categories Do Not Reflect Individual User Preferences

When serving 10,000 users, a server still has only one general/DISPLAY/FORMAT default set. There is no automatic mapping to cookies, HTTP `Accept-Language`, user profiles, or mobile device locales. To personalize responses, read the user's preference and pass explicit locales into naming, translation, and formatting calls.

## 7. Multi-User Application Architecture: Prefer Explicit Locales

### 7.1. Do Not Mutate JVM Defaults Per Request

**Anti-pattern:**

~~~java
// Do not do this inside a request handler on a multi-user server:
Locale.setDefault(Locale.Category.FORMAT, userLocale);
String invoice = NumberFormat.getCurrencyInstance().format(total);
~~~

This is Java pseudocode where `userLocale` and `total` come from the application. If two requests run concurrently, request A may set German, request B may set US, and request A then formats in US unintentionally. `Locale.setDefault` is neither thread-scoped nor HTTP-request-scoped.

**Proper approach:**

~~~java
NumberFormat formatter = NumberFormat.getCurrencyInstance(userLocale);
String invoice = formatter.format(total);
~~~

In this illustrative snippet, each call uses an explicit locale without mutating global defaults. `NumberFormat` holds mutable state and should not be shared unsynchronized across threads; create instances per scope, clone/configure safely, or synchronize if required.

### 7.2. Separate the Preferences in a User Profile

A profile might store:

~~~json
{
  "uiLocale": "vi-VN",
  "formatLocale": "en-US",
  "timeZone": "Asia/Ho_Chi_Minh",
  "currencyCode": "USD"
}
~~~

This JSON illustrates domain data, **not** runtime config or a Java class. Each field has a distinct responsibility:

- `uiLocale` selects translation bundles and `getDisplayName(uiLocale)`.
- `formatLocale` creates `NumberFormat`/`DateTimeFormatter`.
- `timeZone` interprets/presents instants in local time.
- `currencyCode` is the business currency unit, not derived solely from the format locale.

For the same user, these values can refer to **different regions** and remain completely valid.

### 7.3. Passing Through Methods

~~~java
static String formatTotal(
        java.math.BigDecimal total,
        java.util.Currency currency,
        Locale formatLocale) {
    NumberFormat number = NumberFormat.getCurrencyInstance(formatLocale);
    number.setCurrency(currency);
    return number.format(total);
}
~~~

This is an illustrative method requiring `NumberFormat` and `Locale` imports along with caller/domain rules for rounding and fraction digits. It never touches `Locale.getDefault`.

### 7.4. Context Object or Request-Scoped Service

When multiple methods need locales, encapsulate them:

~~~java
record PresentationContext(
        Locale uiLocale,
        Locale formatLocale,
        ZoneId timeZone) {}
~~~

This is an illustrative fragment requiring `ZoneId`/`Locale` imports; the application layer passes the context to formatters and UI renderers. Never use a mutable global to pass user preferences between HTTP, service, and persistence layers.

### 7.5. What About a Single-User Desktop App?

If a desktop app serves a single user and wants to configure shared defaults at startup, calling `Locale.setDefault(DISPLAY, ui)` and `setDefault(FORMAT, fmt)` **can be acceptable** when the app owns the entire lifecycle. Even so, set them **once at initialization** and remember that components may have already cached locales or formatters beforehand.

Even in desktop apps, explicit locales keep library code easier to test and avoid hidden dependencies.

## 8. Designing Properly for Unicode and Internationalized Data

### 8.1. Unicode Does Not Change with Categories

Java `String` represents Unicode text; neither `DISPLAY` nor `FORMAT` determines file encoding. For byte I/O, choose a charset explicitly:

~~~java
String text = Files.readString(path, StandardCharsets.UTF_8);
~~~

This illustrative snippet requires importing `Files`, `StandardCharsets`, and a `path` variable. UTF-8 decoding is not chosen by `Locale.Category.FORMAT`, nor does it change when DISPLAY switches from French to Vietnamese.

### 8.2. Locale-Sensitive Case Conversion

No-arg `String.toLowerCase()` uses the **general default locale** per its contract, and some languages such as Turkish have casing rules different from English. Do not assume every language-related method reads DISPLAY.

For **identifiers or ASCII protocol tokens** without natural-language intent, use:

~~~java
String normalizedKey = input.toLowerCase(Locale.ROOT);
~~~

This is an illustrative snippet with an application-provided `input`; depending on the protocol, separate ASCII/Unicode normalization checks may still be needed. For usernames or natural text, locale-specific casing, Unicode case folding, and normalization may be required instead.

### 8.3. Collation and String Comparison

`String.compareTo` compares UTF-16 code units and does not automatically switch to linguistic sorting just because DISPLAY/FORMAT were configured. To sort display labels linguistically, create a `Collator` for an explicit locale:

~~~java
Collator collator = Collator.getInstance(uiLocale);
int comparison = collator.compare("a", "b");
~~~

This snippet requires `java.text.Collator` and `uiLocale`. `Collator` has mutable configuration; do not share an uncontrolled mutable instance across threads. If deterministic sorting across versions/providers is needed, pin the comparator strategy/data; locale-sensitive collation can evolve across CLDR versions.

### 8.4. Normalization Is Not Locale

Unicode normalization (NFC/NFD) uses `java.text.Normalizer` and Unicode rules—there is no "DISPLAY normalization" or "FORMAT normalization." Two visually identical strings can have different code-point sequences. If the application performs search or indexing, define dedicated normalization/case-folding policies rather than merely switching locales.

### 8.5. Language Tags Are Identifiers, Not Display Labels

`Locale.forLanguageTag("vi-VN")` creates a locale; `toLanguageTag()` serializes it for exchange as BCP 47. Never store `locale.getDisplayName()` in a database as a key because the text is localized and can change across data releases.

## 9. Formatter Lifecycle and Effects of Changing Defaults

### 9.1. Factories Read the Default at Creation Time

When calling:

~~~java
DateTimeFormatter german = DateTimeFormatter.ofLocalizedDate(
        FormatStyle.LONG);
~~~

if FORMAT is `de-DE` at that moment, the newly created object holds the German locale. After calling `setDefault(FORMAT, Locale.JAPAN)`:

~~~java
DateTimeFormatter japanese = DateTimeFormatter.ofLocalizedDate(
        FormatStyle.LONG);
~~~

`japanese` uses `ja-JP`, whereas `german` **retains the old locale**. This is immutable formatter behavior, not a live view of a mutable global default. The Java 21 program in Section 12 verifies this.

### 9.2. DateFormat and NumberFormat Have Mutable State

`java.text.NumberFormat`/`DateFormat` are configurable formatter objects and **are not guaranteed thread-safe** when a mutable instance is shared. When the user's format locale changes, instances built from the old locale do not update automatically to the new locale. Create an appropriate formatter or explicitly reconfigure when needed.

With `java.time.format.DateTimeFormatter`, instances are immutable and thread-safe by contract, so a formatter with an explicit locale can be reused broadly, keeping in mind that cache keys must include locale and pattern when serving multiple preferences.

### 9.3. When Should Tests Restore Defaults?

If a test must call `Locale.setDefault`, save **all three** values beforehand:

~~~java
Locale oldGeneral = Locale.getDefault();
Locale oldDisplay = Locale.getDefault(Locale.Category.DISPLAY);
Locale oldFormat = Locale.getDefault(Locale.Category.FORMAT);
~~~

After the test, inside `finally`:

~~~java
Locale.setDefault(oldGeneral);
Locale.setDefault(Locale.Category.DISPLAY, oldDisplay);
Locale.setDefault(Locale.Category.FORMAT, oldFormat);
~~~

Why not just `setDefault(oldGeneral)`? Because `setDefault(Locale)` resets **both DISPLAY and FORMAT** to `oldGeneral`, wiping out any prior difference between them. The complete program uses this exact restoration sequence.

**Important:** even with `finally`, mutating defaults affects other threads **while the test is running**. Do not run tests that mutate defaults in parallel in the same JVM; prefer explicit locales to avoid global mutation, or fork a separate test JVM when testing the defaults mechanism itself.

### 9.4. Exceptions and Validation of Category Setters

`Locale.getDefault(null)` and `Locale.setDefault(category, null)` are invalid and throw `NullPointerException` per contract. Do not pass null to mean "use default" to overloads requiring non-null arguments. Explicitly retrieve `Locale.getDefault(category)` if you want the current locale at that moment.

## 10. Methods That Do Not Use Categories the Way You Might Expect

The following table highlights why you must **read each API's contract** rather than guessing from method names:

| API | Locale used when no explicit locale is passed | How to avoid ambiguity |
| --- | --- | --- |
| `Locale.getDefault()` | General default | Use `getDefault(Category)` when a specific category is needed |
| `Locale.getDisplayName()` | Default DISPLAY | `getDisplayName(uiLocale)` |
| `Locale.getDisplayLanguage()` | Default DISPLAY | `getDisplayLanguage(uiLocale)` |
| `NumberFormat.getNumberInstance()` | Default FORMAT | `getNumberInstance(formatLocale)` |
| `NumberFormat.getCurrencyInstance()` | Default FORMAT | `getCurrencyInstance(formatLocale)` |
| `DateFormat.getDateInstance(...)` | Default FORMAT | Overload taking `Locale` |
| `DateTimeFormatter.ofLocalizedDate(...)` | Default FORMAT at creation time | `withLocale(formatLocale)` |
| `String.format(format, args)` | Default FORMAT | `String.format(formatLocale, format, args)` |
| `ResourceBundle.getBundle(baseName)` | General default, not DISPLAY | `getBundle(baseName, uiLocale)` |
| `String.toLowerCase()` | General default locale per contract | `toLowerCase(Locale.ROOT)` for non-linguistic keys |
| `LocalDate.toString()` | ISO-style date representation, ignores FORMAT | Explicit `DateTimeFormatter` for user display |
| `Locale.toLanguageTag()` | Identifier language tag, ignores DISPLAY | Use for storing tags, not display names |

There is no blanket rule like "all `String`/`java.util` APIs use DISPLAY" or "all `java.time` APIs use FORMAT." For instance, `LocalDate.toString()` does not vary by user locale; localized `DateTimeFormatter` is what applies locale choices.

## 11. Real-World Application: French UI, German Number Report

An accounting report has:

- UI language: `fr-FR`.
- Number formatting: `de-DE`.
- Transaction currency: `USD`.
- Time zone: `Asia/Ho_Chi_Minh`.

A proper design:

~~~java
Locale uiLocale = Locale.forLanguageTag("fr-FR");
Locale formatLocale = Locale.forLanguageTag("de-DE");
Currency currency = Currency.getInstance("USD");
ZoneId timeZone = ZoneId.of("Asia/Ho_Chi_Minh");

String countryName = Locale.JAPAN.getDisplayCountry(uiLocale);
NumberFormat price = NumberFormat.getCurrencyInstance(formatLocale);
price.setCurrency(currency);
String amountText = price.format(1234.5);
~~~

This is an illustrative snippet; required imports apply. This approach **never mutates any JVM default locale**, making it safe on multi-user servers.

### 11.1. Formatting for Display and Storing Data Are Two Different Problems

A database should store monetary amounts in an appropriate decimal/numeric type, not as formatted text with grouping separators. If a user submits `"1.234,50"`, parse it using the corresponding `formatLocale` with strict validation; never call `Double.parseDouble` as if every locale used a decimal dot.

Conversely, when emitting machine-to-machine JSON or CSV, follow schema, escaping, and canonical numeric representation; **never use `NumberFormat` backed by a changing default FORMAT**. Formatting is for human readers at the presentation layer.

### 11.2. Currency Does Not Automatically Match Regional Locale

`de-DE` may cause a formatter to default to EUR presentation, yet the actual transaction may be in USD, VND, or JPY. Separating the currency code from display conventions is mandatory when domain accuracy matters. Likewise, number formatting does not define tax rules, FX rates, or business rounding policies.

### 11.3. Dates/Times Require a Time Zone When Representing Instants

A `LocalDate` is a calendar date without a time zone; an `Instant` is a point in time. When reporting "order created at..." in the user's time zone, convert `Instant` to `ZonedDateTime` using `ZoneId` and format using `formatLocale`. Do not assume `vi-VN` implies a single fixed time zone for the user.

## 12. Complete Java 21 Example: Separating DISPLAY and FORMAT, Verifying, and Restoring

The program `demo.LocaleCategoryExample` performs **all operations inside one Java 21 process**, without external dependencies, locale files, or services:

1. Saves existing general/DISPLAY/FORMAT defaults to restore in `finally`.
2. Calls `Locale.setDefault(Locale.US)` and verifies **both categories** are synchronized to `en-US`.
3. Sets DISPLAY=`fr-FR`, FORMAT=`de-DE`; prints the three locale tags.
4. Verifies no-arg `getDisplayName()/getDisplayLanguage()` match the explicit `Locale.FRANCE` overloads.
5. Verifies no-arg `NumberFormat` (number/currency), `String.format`, and `DateFormat` match the explicit `Locale.GERMANY` overloads.
6. Verifies `DateTimeFormatter.ofLocalizedDate` captures `de-DE` and formats identically to explicit `withLocale(Locale.GERMANY)`.
7. Changes DISPLAY to `it-IT`, verifying general/FORMAT stay unchanged and display names use Italian.
8. Changes FORMAT to `ja-JP`, verifying general/DISPLAY stay unchanged, the existing formatter stays German, and a new formatter uses Japanese.
9. Spawns a secondary thread to prove default categories are JVM-wide, not request-local or thread-local.
10. Verifies a formatter using explicit `Locale.US` ignores the current Japanese default FORMAT.
11. Always restores **all three defaults** in `finally`; prints verification of restoration.
12. **Does not print natural localized strings** like country or month names, because they can vary across locale-data providers. Prints only fixed tags and tested boolean invariants.

**Execution note:** this program **intentionally mutates JVM global locale defaults during execution** to demonstrate the mechanism. Run it as a **standalone demo program**; do not copy the default-mutation code into HTTP request handlers of a production service. In a test suite, do not run it in parallel with other tests in the same JVM that rely on default locales.

### 12.1. Complete Source Code

Create file `src/main/java/demo/LocaleCategoryExample.java`:

~~~java
package demo;

import java.text.DateFormat;
import java.text.NumberFormat;
import java.time.Instant;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicBoolean;

public final class LocaleCategoryExample {
    private LocaleCategoryExample() {}

    public static void main(String[] args) throws InterruptedException {
        Locale originalGeneral = Locale.getDefault();
        Locale originalDisplay = Locale.getDefault(Locale.Category.DISPLAY);
        Locale originalFormat = Locale.getDefault(Locale.Category.FORMAT);

        try {
            Locale.setDefault(Locale.US);
            System.out.println("setDefault-updates-both="
                    + (Locale.getDefault(Locale.Category.DISPLAY).equals(Locale.US)
                    && Locale.getDefault(Locale.Category.FORMAT).equals(Locale.US)));

            Locale.setDefault(Locale.Category.DISPLAY, Locale.FRANCE);
            Locale.setDefault(Locale.Category.FORMAT, Locale.GERMANY);

            System.out.println("general=" + Locale.getDefault().toLanguageTag());
            System.out.println("display="
                    + Locale.getDefault(Locale.Category.DISPLAY).toLanguageTag());
            System.out.println("format="
                    + Locale.getDefault(Locale.Category.FORMAT).toLanguageTag());

            System.out.println("display-name-uses-fr="
                    + Locale.JAPAN.getDisplayName()
                            .equals(Locale.JAPAN.getDisplayName(Locale.FRANCE)));
            System.out.println("display-language-uses-fr="
                    + Locale.GERMANY.getDisplayLanguage()
                            .equals(Locale.GERMANY.getDisplayLanguage(Locale.FRANCE)));

            double amount = 1234567.89;
            System.out.println("number-uses-de="
                    + NumberFormat.getNumberInstance().format(amount)
                            .equals(NumberFormat.getNumberInstance(Locale.GERMANY)
                                    .format(amount)));
            System.out.println("currency-uses-de="
                    + NumberFormat.getCurrencyInstance().format(amount)
                            .equals(NumberFormat.getCurrencyInstance(Locale.GERMANY)
                                    .format(amount)));
            System.out.println("string-format-uses-de="
                    + String.format("%,.2f", amount)
                            .equals(String.format(Locale.GERMANY, "%,.2f", amount)));

            Date fixedDate = Date.from(Instant.parse("2026-11-04T12:00:00Z"));
            System.out.println("dateformat-uses-de="
                    + DateFormat.getDateInstance(DateFormat.MEDIUM)
                            .format(fixedDate)
                            .equals(DateFormat.getDateInstance(
                                    DateFormat.MEDIUM, Locale.GERMANY)
                                    .format(fixedDate)));

            LocalDate calendarDate = LocalDate.of(2026, 11, 4);
            DateTimeFormatter createdInDe =
                    DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG);
            System.out.println("datetimeformatter-locale="
                    + createdInDe.getLocale().toLanguageTag());
            System.out.println("datetimeformatter-uses-de="
                    + createdInDe.format(calendarDate)
                            .equals(DateTimeFormatter.ofLocalizedDate(
                                    FormatStyle.LONG).withLocale(Locale.GERMANY)
                                    .format(calendarDate)));

            Locale.setDefault(Locale.Category.DISPLAY, Locale.ITALY);
            System.out.println("changing-display-keeps-general-and-format="
                    + (Locale.getDefault().equals(Locale.US)
                    && Locale.getDefault(Locale.Category.FORMAT)
                            .equals(Locale.GERMANY)));
            System.out.println("display-name-now-uses-it="
                    + Locale.JAPAN.getDisplayName()
                            .equals(Locale.JAPAN.getDisplayName(Locale.ITALY)));

            Locale.setDefault(Locale.Category.FORMAT, Locale.JAPAN);
            System.out.println("changing-format-keeps-general-and-display="
                    + (Locale.getDefault().equals(Locale.US)
                    && Locale.getDefault(Locale.Category.DISPLAY)
                            .equals(Locale.ITALY)));
            System.out.println("existing-formatter-keeps-de="
                    + createdInDe.getLocale().equals(Locale.GERMANY));
            System.out.println("new-formatter-uses-ja="
                    + DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
                            .getLocale().equals(Locale.JAPAN));

            AtomicBoolean fromAnotherThread = new AtomicBoolean();
            Thread reader = new Thread(() -> fromAnotherThread.set(
                    Locale.getDefault(Locale.Category.DISPLAY).equals(Locale.ITALY)
                    && Locale.getDefault(Locale.Category.FORMAT)
                            .equals(Locale.JAPAN)));
            reader.start();
            reader.join();
            System.out.println("defaults-visible-across-threads="
                    + fromAnotherThread.get());

            System.out.println("explicit-formatter-ignores-default="
                    + NumberFormat.getNumberInstance(Locale.US).format(amount)
                            .equals(String.format(Locale.US, "%,.2f", amount)));
        } finally {
            Locale.setDefault(originalGeneral);
            Locale.setDefault(Locale.Category.DISPLAY, originalDisplay);
            Locale.setDefault(Locale.Category.FORMAT, originalFormat);
        }

        System.out.println("original-locales-restored="
                + (Locale.getDefault().equals(originalGeneral)
                && Locale.getDefault(Locale.Category.DISPLAY)
                        .equals(originalDisplay)
                && Locale.getDefault(Locale.Category.FORMAT)
                        .equals(originalFormat)));
    }
}
~~~

### 12.2. Compiling and Running

From the directory containing `src`, using JDK 21:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/LocaleCategoryExample.java
java -cp out demo.LocaleCategoryExample
~~~

There are no third-party dependencies and no data downloads needed. The program uses classes from built-in Java SE modules. `-Xlint:all` surfaces any warnings; the code directly from this Markdown compiled cleanly in the test environment.

### 12.3. Verified Exact Stdout

~~~text
setDefault-updates-both=true
general=en-US
display=fr-FR
format=de-DE
display-name-uses-fr=true
display-language-uses-fr=true
number-uses-de=true
currency-uses-de=true
string-format-uses-de=true
dateformat-uses-de=true
datetimeformatter-locale=de-DE
datetimeformatter-uses-de=true
changing-display-keeps-general-and-format=true
display-name-now-uses-it=true
changing-format-keeps-general-and-display=true
existing-formatter-keeps-de=true
new-formatter-uses-ja=true
defaults-visible-across-threads=true
explicit-formatter-ignores-default=true
original-locales-restored=true
~~~

**These are 20 lines of stdout**. The line count was verified against an actual JDK 21 execution, not inferred from separate code.

### 12.4. Reading the Assertions

| Line | What it proves |
| --- | --- |
| `setDefault-updates-both=true` | `setDefault(Locale)` resets both DISPLAY and FORMAT |
| `general=en-US` | General default stays US when setting categories individually |
| `display=fr-FR` | DISPLAY can differ from general |
| `format=de-DE` | FORMAT can differ from DISPLAY |
| `display-name-uses-fr=true` | `Locale.getDisplayName()` uses default DISPLAY |
| `display-language-uses-fr=true` | `getDisplayLanguage()` also uses default DISPLAY |
| `number-uses-de=true` | No-locale NumberFormat uses FORMAT |
| `currency-uses-de=true` | No-locale Currency formatter uses FORMAT |
| `string-format-uses-de=true` | No-locale String.format uses FORMAT |
| `dateformat-uses-de=true` | No-locale DateFormat uses FORMAT |
| `datetimeformatter-locale=de-DE` | Newly created DateTimeFormatter uses current FORMAT |
| `datetimeformatter-uses-de=true` | Localized date output matches explicit German |
| `changing-display-keeps-general-and-format=true` | Setting DISPLAY leaves general/FORMAT untouched |
| `display-name-now-uses-it=true` | DISPLAY updates independently |
| `changing-format-keeps-general-and-display=true` | Setting FORMAT leaves general/DISPLAY untouched |
| `existing-formatter-keeps-de=true` | Existing formatter is immutable; keeps old locale |
| `new-formatter-uses-ja=true` | New formatter reads current FORMAT |
| `defaults-visible-across-threads=true` | Locale defaults are JVM-wide |
| `explicit-formatter-ignores-default=true` | Explicit `Locale.US` is respected |
| `original-locales-restored=true` | General/DISPLAY/FORMAT are all restored |

### 12.5. Why Not Print the French Name of Japan?

Natural-language text can change when the JDK updates CLDR/localization data. This lesson tests **the relationship between implicit and explicit locale overloads** to verify the contract accurately, instead of turning the spelling of a country name into an invariant across runtimes.

### 12.6. Why Do the Fixed Dates Not Depend on Current Time?

`fixedDate` is built from a fixed `Instant`, and `calendarDate` is a fixed `LocalDate`. The program never calls `LocalDate.now()` or `new Date()` relying on the system clock. The `DateFormat` comparison in the same JVM shares the default time zone and compares only locale; `DateTimeFormatter` uses `LocalDate` with no time zone, so the result is semantically deterministic.

### 12.7. Why Does the Demo Spawn a Thread?

This demonstrates that changing a JVM default category **is not confined to the thread that called the setter**. The secondary thread only reads after `main` finishes updating, with no concurrent mutation, so it does not depend on scheduler races. In a real server, changing defaults per request is precisely what you must avoid.

## 13. Common Mistakes and How to Fix Them Correctly

| Mistake | What is wrong | Fix |
| --- | --- | --- |
| Treating DISPLAY and FORMAT as aliases for one locale | They can differ | Read `getDefault(DISPLAY)` and `getDefault(FORMAT)` |
| Thinking `Locale.getDefault()` always equals both categories | General can differ when categories are set separately | Query the right overload for your need |
| Thinking `setDefault(Locale.US)` changes only general | Actually resets both categories | Use `setDefault(Category,...)` when changing one category |
| Thinking `setDefault(FORMAT, ...)` affects only current thread | It is JVM-wide | Pass explicit locale per request |
| Using DISPLAY to format currency/dates | Wrong contract | Use FORMAT or explicit `formatLocale` |
| Using FORMAT to call `getDisplayName()` | Wrong contract | Use DISPLAY or explicit `uiLocale` |
| Thinking DISPLAY translates UI literals | It does not | Use translation resources/message catalogs |
| Thinking `ResourceBundle.getBundle(baseName)` uses DISPLAY | It uses general default | Pass `uiLocale` explicitly |
| Using `Locale.getDisplayName()` as a database key | Localized text can change | Use `toLanguageTag()` |
| Calling `Locale.setDefault` in an HTTP handler | Races across requests | Explicit locale, request context |
| Assuming old `DateTimeFormatter` updates when FORMAT changes | Formatter is immutable | Create new formatter or use `withLocale` |
| Sharing a mutable `NumberFormat` across threads | Not guaranteed thread-safe | Per-scope instance or synchronization |
| Assigning `formatLocale` as the transaction currency | Display style is not business currency | Separate `Currency`/ISO currency code |
| Equating locale with time zone | Region does not uniquely determine `ZoneId` | Use explicit `ZoneId` |
| Using implicit `NumberFormat` to serialize protocol numbers | Locale uses custom separators | Canonical serialization |
| Asserting fixed display names across all JDKs | CLDR/providers can change | Assert invariants/tags |
| Restoring tests with only `setDefault(originalGeneral)` | Loses original category values | Save and restore all three |
| Mutating defaults in parallel tests | Tests interfere with each other | Fork JVM or use explicit locales |
| Assuming every string API uses DISPLAY | Each API has its own contract | Check Javadoc; pass locale |
| Using default case folding for identifiers | Turkish/Unicode case rules may differ | `Locale.ROOT` or protocol-specific rules |
| Confusing locale with charset | Unicode/UTF-8 is a separate encoding concern | Specify Charset explicitly on I/O |
| Treating `Accept-Language` as one Locale without validation | App may not support it | Negotiation/fallback against allowlist |
| Assuming `Locale.forLanguageTag` guarantees UI translations exist | Locale object is not a resource bundle | Verify resources/providers |

## 14. Exercises with Solutions

**Q1.** Which Java version introduced `Locale.Category`?  
**Answer:** Java 7, and the API remains supported in modern JDKs.

**Q2.** What are the two categories?  
**Answer:** DISPLAY for displaying UI label information, FORMAT for formatting dates, numbers, and currencies.

**Q3.** If DISPLAY is `fr-FR` while FORMAT is `de-DE`, what does `Locale.JAPAN.getDisplayName()` use?  
**Answer:** `fr-FR`, because no locale was passed so it uses default DISPLAY.

**Q4.** What does `NumberFormat.getNumberInstance()` use in that state?  
**Answer:** `de-DE`, because it uses default FORMAT.

**Q5.** Does `DateTimeFormatter.ofLocalizedDate(LONG)` use FORMAT?  
**Answer:** Yes, the locale is captured from default FORMAT when the formatter is created.

**Q6.** Must `Locale.getDefault()` always equal DISPLAY?  
**Answer:** No. The general default can differ when categories are set independently.

**Q7.** Does `Locale.setDefault(Locale.US)` change category defaults?  
**Answer:** Yes. It resets all category defaults to US.

**Q8.** Does `setDefault(DISPLAY, Locale.ITALY)` alter FORMAT?  
**Answer:** No, the category setter alters only the specified category.

**Q9.** Is `Locale.setDefault(FORMAT, userLocale)` suitable for a multi-user HTTP server?  
**Answer:** No, because it changes JVM-wide state. Pass `userLocale` directly to the formatter.

**Q10.** Does `ResourceBundle.getBundle(baseName)` use DISPLAY by default?  
**Answer:** No; the no-locale overload uses the general default. Use `getBundle(baseName, uiLocale)`.

**Q11.** Does category DISPLAY automatically translate the literal `"Save"` into Vietnamese?  
**Answer:** No. Proper translation resources are required.

**Q12.** Does locale `de-DE` force monetary amounts to be EUR?  
**Answer:** No. Transaction currency is separate business data; declare `Currency` explicitly.

**Q13.** Does locale `vi-VN` automatically set the application's time zone?  
**Answer:** No. Time zone is `ZoneId` and should be kept separate.

**Q14.** Does `Locale.forLanguageTag("vi-VN")` create Vietnamese resource bundles?  
**Answer:** No. It creates a Locale object; resources must be supplied by the application or provider.

**Q15.** Why shouldn't `getDisplayName()` be used as an ID?  
**Answer:** Localized text can change by locale and provider data; use `toLanguageTag()`.

**Q16.** What should be done to format numbers safely per request?  
**Answer:** `NumberFormat.getNumberInstance(formatLocale)`, without mutating global FORMAT.

**Q17.** Does an already-created localized date formatter automatically switch locales when default FORMAT changes?  
**Answer:** No, `DateTimeFormatter` is immutable. Create a new formatter or use explicit `withLocale`.

**Q18.** What must a test that mutates default locales save?  
**Answer:** General, DISPLAY, and FORMAT, restoring all three in `finally`.

**Q19.** When should `Locale.ROOT` be used in `toLowerCase`?  
**Answer:** For non-linguistic machine keys/identifiers when the contract requires user-language-independent normalization; Unicode/protocol rules still need consideration.

**Q20.** Can `"1.234,50"` generally be parsed using `Double.parseDouble`?  
**Answer:** No. Use a parser matching the format locale with validation; do not confuse human formatting with machine numeric syntax.

**Q21.** Was `java.text.DateFormat` removed from Java 21?  
**Answer:** No. It remains a supported API; for new date/time code, `java.time` can be preferred.

**Q22.** If displayed language names differ between two JDKs, is the category API broken?  
**Answer:** Not necessarily; CLDR/locale-data providers and versions can provide different text. Test contracts/invariants instead of assuming fixed translations.

**Q23.** Why should locale, time zone, and currency be separate fields?  
**Answer:** They describe orthogonal concerns: UI language, formatting conventions, local time rules, and business currency unit.

**Q24.** Will another thread observe changes from `Locale.setDefault`?  
**Answer:** Yes, defaults belong to the JVM rather than a single thread; therefore do not mutate them during concurrent requests.

## 15. Implementation Checklist

- [ ] Explicitly recognize that **UI language** and **number/date formatting** preferences are independent.
- [ ] Know `Locale.Category.DISPLAY` and `FORMAT` from Java 7 remain supported.
- [ ] Use `getDefault(Category)` when a specific category is needed; do not grab general default and guess.
- [ ] Understand `setDefault(Locale)` simultaneously resets DISPLAY and FORMAT.
- [ ] Call `setDefault(Category,...)` only when intending to change the JVM's default.
- [ ] Never call default setters inside per-user/per-request handlers.
- [ ] Use `getDisplayName(uiLocale)` or matching overloads for UI names.
- [ ] Use resource catalogs with explicit languages for application messages.
- [ ] Remember `ResourceBundle.getBundle(baseName)` uses general default and is not guaranteed to use DISPLAY.
- [ ] Use `NumberFormat.getNumberInstance(formatLocale)` for user-displayed numbers.
- [ ] Use `getCurrencyInstance(formatLocale)` alongside the business currency code.
- [ ] Use `DateTimeFormatter.withLocale(formatLocale)` for user-displayed dates/times.
- [ ] Use explicit `ZoneId` for instant-to-local-time presentation.
- [ ] Never confuse locale with charset/UTF-8 or Unicode normalization.
- [ ] Store BCP 47 tags instead of localized display names.
- [ ] When accepting user-supplied language tags, check supported locales and fallback rules.
- [ ] When using `Collator`, pick the right `uiLocale` and consider provider/version behavior.
- [ ] When formatting/parsing user-facing strings, apply consistent locale policies and validation.
- [ ] When serializing machine data, use canonical schemas, not the FORMAT default.
- [ ] To change the locale of an existing formatter, create a new instance or use `withLocale`.
- [ ] Never share mutable `NumberFormat`/`DateFormat` instances arbitrarily across threads.
- [ ] In tests that mutate defaults, save and restore **general/DISPLAY/FORMAT** in `finally`.
- [ ] Do not run default-mutating tests in parallel in the same JVM.
- [ ] When testing localized strings, pin provider/version or assert category invariants.
- [ ] In new code, prefer `java.time` for dates/times with an explicit locale.
- [ ] Use only current APIs rather than outdated implementations.

## 16. Official Current Documentation

- [Oracle Java SE 21 — Locale.Category](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Locale.Category.html): the two categories DISPLAY and FORMAT, introduced in Java 7.
- [Oracle Java SE 21 — Locale](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Locale.html): `getDefault`/`setDefault` with or without category, `getDisplayName`, `forLanguageTag`, and language tags.
- [Oracle Java SE 21 — NumberFormat](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/NumberFormat.html): default FORMAT, locale overloads, formatting numbers and currencies.
- [Oracle Java SE 21 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/format/DateTimeFormatter.html): localized dates using default FORMAT, explicit `withLocale`, immutable formatter.
- [Oracle Java SE 21 — DateFormat](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/DateFormat.html): date formatting contract and locale overloads.
- [Oracle Java SE 21 — ResourceBundle](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ResourceBundle.html): bundle lookup with general default vs. explicit target locale.
- [Oracle Java SE 21 — Currency](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Currency.html): currency units and currency codes.
- [Oracle Java SE 21 — String](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html): `format` overloads and locale-aware case conversion.
- [Oracle Java SE 21 — Collator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Collator.html): locale-sensitive comparison/sorting.
- [Oracle JDK 21 — Supported Locales](https://www.oracle.com/java/technologies/javase/jdk21-supported-locales.html): locale-data providers and platform support scope.

**Conclusion:** `Locale.Category.DISPLAY` and `Locale.Category.FORMAT` serve **two distinct purposes**: displaying names/languages versus conventions for formatting numbers, currencies, and dates/times. `Locale.getDefault()` is the general default, while `getDefault(category)` separates the two; `setDefault(Locale)` resets both. In desktop apps, defaults may be set at startup; in multi-user servers, **pass explicit locales per user/request** instead of mutating JVM-wide defaults. Also keep currency, time zone, and charset separate by contract, use modern `java.time`, and avoid outdated guidance.