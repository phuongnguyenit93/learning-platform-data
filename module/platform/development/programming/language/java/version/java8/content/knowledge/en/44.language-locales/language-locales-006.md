# Testing Unsupported Locales and Regional Name Differences in Java

## 1. Objectives and scope

In multilingual applications, a `Locale` such as `fr-CA`, `en-US`, or `zh-Hant-TW` describes a user's choice of language, script, and region. However, **being able to construct a `Locale` object does not prove the runtime, a specific API, or the application has sufficient data for that locale**. Java may fall back to a parent locale or default data; country names, dates, and numbers can vary by locale, data provider, and JDK version.

This lesson belongs to **Languages and locales** and focuses on two requirements:

- **Testing unsupported languages/locales:** distinguishing malformed language tags, well-formed tags lacking data, locales unsupported by a particular service, and locales lacking application translations.
- **Testing regional name differences:** distinguishing the region being described from the language used to display that region's name; testing country names, number formatting, and the impact of default locales.

The APIs used are `java.util.Locale`, `Locale.Builder`, `Locale.LanguageRange`, `NumberFormat`, `DateFormat`, `LocaleServiceProvider`, and current locale-sensitive APIs. These APIs remain maintained in modern JDKs. The lesson focuses on current locale data providers: CLDR, HOST, and SPI. Standalone programs are compiled with **`javac --release 17`**; stdout outputs are explicitly recorded as tested on **OpenJDK 24.0.2**.

After this lesson, you will be able to:

1. Distinguish locale identifier, well-formed language tag, registered locale, and locale with supported data.
2. Inspect the runtime-wide locale list and per-service locale lists for `NumberFormat`/`DateFormat`.
3. Explain candidate locale fallback when a service lacks data for an exact locale.
4. Write tests for a syntactically valid locale not supported by the runtime.
5. Understand `Locale.getDisplayCountry(displayLocale)` and why the same region has different names depending on display language.
6. Test regional number formatting, such as decimal separators and thousands grouping.
7. Distinguish `Locale.Category.DISPLAY` from `Locale.Category.FORMAT`.
8. Validate language tags with `Locale.Builder` and negotiate locales with `Locale.lookup`.
9. Handle CLDR/provider data changes across JDKs without creating brittle tests.
10. Design reliable fallback, resource bundles, locale allowlists, and integration tests.

## 2. Locale is an identifier, not a translation bundle

A `Locale` identifies a combination of cultural/geographical attributes. It can contain:

- **Language**: e.g., `en`, `fr`, `vi`.
- **Script**: writing system, e.g., `Latn`, `Hant`, `Cyrl`.
- **Region**: region/country, e.g., `US`, `CA`, `TW`, or a numeric area code.
- **Variant**: additional variation for special cases.
- **Extensions**: BCP 47 extensions, e.g., Unicode extensions to select calendar or numbering system.

For example, tag `zh-Hant-TW-u-nu-hanidec` can be read as Chinese, Traditional script, Taiwan region, with an extension selecting the Han decimal numbering system.

~~~text
zh-Hant-TW-u-nu-hanidec
|  |    |  |
|  |    |  +-- Unicode locale extension: numbering system
|  |    +----- Region
|  +---------- Script
+------------- Language
~~~

**`Locale` does not bundle all translations, region names, or formatting rules inside itself.** That data comes from runtime locale data or deployed `LocaleServiceProvider`s. Therefore, the same `Locale` can be supported by one service while another only falls back; or be supported by the JDK while the application lacks any corresponding resource bundle.

### Four concepts never to equate

| Concept | Question to answer | Example |
|---|---|---|
| Well-formed tag | Does the string follow language tag syntax? | fr-CA |
| Registered subtag | Are the codes in the corresponding registry? | Check per BCP 47/IANA |
| Runtime/service support | Does the JDK have data for a specific API? | `NumberFormat.getAvailableLocales()` |
| Application support | Does the product have translations and flows for that language? | Resource bundle `messages_fr_CA` |

A string can be **well-formed yet unregistered or lacking locale data**. And the runtime may format numbers for a locale while the application still lacks UI translations for that language.

### Why does this distinction matter?

If code merely does:

~~~java
Locale locale = Locale.forLanguageTag(userInput);
return showPage(locale);
~~~

that is not enough to conclude the user can use the product in that language. You must validate the tag, choose a product-supported locale, define fallback, and check each required locale-sensitive service.

## 3. BCP 47: syntax, canonical form, and validation

Java `Locale` implements language tags per BCP 47. Components are canonicalized by convention: language lowercase, script title-case, region uppercase; extension keys/values typically lowercase. Use `toLanguageTag()` to obtain a standard language tag representation.

~~~java
// Snippet: create a Locale from a BCP 47 language tag.
Locale locale = new Locale.Builder()
        .setLanguageTag("zh-Hant-TW-u-nu-hanidec")
        .build();

System.out.println(locale.toLanguageTag());
~~~

### Locale.forLanguageTag and Locale.Builder differ

- **`Locale.forLanguageTag(String)`** is more permissive: upon encountering a malformed portion of a language tag, it discards the invalid part and everything after it per API rules, returning a `Locale` from the valid prefix.
- **`new Locale.Builder().setLanguageTag(tag).build()`** verifies the tag is well-formed; if syntactically invalid, it throws `IllformedLocaleException`.
- `Locale.Builder` checks **field syntax**, without verifying whether every value is registered in the IANA registry or has JDK data.
- For new code, prefer `Locale.forLanguageTag` or `Locale.Builder` to make language tag usage and validation policy explicit.

If input from HTTP `Accept-Language`, configuration files, or user profiles needs strict validation, `Locale.Builder` is better than silently accepting a truncated tag. Afterward, still validate against the product's locale allowlist.

### Example of a syntactically invalid tag

`en_US` uses an underscore, not standard BCP 47 syntax. Calling `Locale.Builder.setLanguageTag("en_US")` throws `IllformedLocaleException`. Meanwhile, constructing a `Locale` from individual fields only checks the corresponding API rules and does not turn arbitrary codes into supported locales.

**Do not blindly replace underscores with hyphens on all untrusted input** and treat it as valid; if the product has legacy data requiring migration, perform intentional migration and test permitted aliases.

## 4. Well-formed does not mean supported

To test unsupported locales, first clarify **at which layer support is checked**.

### Runtime-wide locales

`Locale.getAvailableLocales()` returns the set of locales supported by the Java runtime and installed `LocaleServiceProvider`s. It contains at least `Locale.ROOT` and `Locale.US`. Do not rely on the returned array's order, as order is not part of the contract.

### Per-service locales

Each locale-sensitive API can expose its own list. For example:

~~~java
Locale[] runtimeLocales = Locale.getAvailableLocales();
Locale[] numberLocales = NumberFormat.getAvailableLocales();
Locale[] dateLocales = DateFormat.getAvailableLocales();
~~~

`NumberFormat.getAvailableLocales()` describes locales for which `NumberFormat` factories can return localized instances. `DateFormat.getAvailableLocales()` describes the corresponding scope for `DateFormat`. **Do not use `NumberFormat`'s list to conclude `DateFormat`, `Collator`, or `ResourceBundle` supports the exact same set.**

### Does an unlisted locale always throw an exception?

No. A factory like `NumberFormat.getNumberInstance(locale)` can look up a **parent candidate locale** if the requested locale is unsupported, then use data from an appropriate candidate. When region-specific data is missing, the formatter can use language-level or root-level data. Hence, a well-formed locale absent from `NumberFormat.getAvailableLocales()` can still construct a `NumberFormat` without throwing.

This is intentional fallback behavior, not proof that the service has dedicated data for the requested locale.

### Which list should you check?

| Test goal | Source to check |
|---|---|
| Whether a locale is in the runtime set | `Locale.getAvailableLocales()` |
| Whether number formatting has locale data | `NumberFormat.getAvailableLocales()` |
| Whether date formatting has locale data | `DateFormat.getAvailableLocales()` |
| Whether collation/sorting is supported | `Collator.getAvailableLocales()` |
| Whether product UI language has translations | Application allowlist / resource bundles |
| Whether a custom provider supports it | Corresponding `LocaleServiceProvider` |

**Never use `Locale.getAvailableLocales()` as the product's language allowlist.** The runtime may have locale data where the product has no translations; conversely, the application can supply its own resources for a locale lacking dedicated JDK formatter data.

## 5. Candidate locale fallback when exact data is missing

When a locale-sensitive service finds no data for the requested locale, Java checks candidate locales along parent relationships. For instance, a regional request may try region, language, and root in turn. Exact resolution follows the candidate-locale algorithm defined for locale services and `ResourceBundle`.

~~~text
Request: fr-CA
       |
       v
Data for fr-CA exists?
   | Yes      | No
   v          v
Use fr-CA   Data for fr exists?
               | Yes      | No
               v          v
             Use fr     Use ROOT if service supports it
~~~

For example, if a service lacks data for `fr-CA` but has `fr`, it can use `fr` data. Passing the original `Locale` to the formatter still matters: the service can retain extensions from the requested `Locale` when constructing the object even when base data comes from a parent candidate locale.

### Fallback does not mean mutating the application's Locale

Suppose the request is `zz-ZZ` and the formatter falls back to `ROOT`. That does not mean the original `Locale` object turned into `Locale.ROOT`, nor does it mean the app has `zz-ZZ` translations. Record all three values clearly in logs/tests:

- **`requestedLocale`**: locale requested by the user.
- **`resolved/applicationLocale`**: locale the product decided to use after negotiation/fallback.
- **`serviceLocaleData`**: locale data/provider a specific API might use to produce results.

Not every API directly exposes the chosen `serviceLocaleData`. When there is no direct way to observe it, test the output contract and record requested/application locales rather than guessing implementation internals.

## 6. Complete Java Example 1 — syntactically valid yet unsupported locale

Create **`UnsupportedLocaleFallbackDemo.java`**:

~~~java
import java.text.NumberFormat;
import java.util.Arrays;
import java.util.Locale;

public class UnsupportedLocaleFallbackDemo {
    public static void main(String[] args) {
        Locale unsupported = new Locale.Builder()
                .setLanguage("zz").setRegion("ZZ").build();
        boolean runtimeLists = Arrays.asList(Locale.getAvailableLocales())
                .contains(unsupported);
        boolean numberLists = Arrays.asList(NumberFormat.getAvailableLocales())
                .contains(unsupported);
        String actual = NumberFormat.getNumberInstance(unsupported)
                .format(12345.67);
        String root = NumberFormat.getNumberInstance(Locale.ROOT)
                .format(12345.67);
        System.out.println("requested=" + unsupported.toLanguageTag());
        System.out.println("runtimeLists=" + runtimeLists);
        System.out.println("numberFormatLists=" + numberLists);
        System.out.println("formatted=" + actual);
        System.out.println("sameAsRoot=" + actual.equals(root));
    }
}
~~~

Run:

~~~text
javac --release 17 UnsupportedLocaleFallbackDemo.java
java UnsupportedLocaleFallbackDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
requested=zz-ZZ
runtimeLists=false
numberFormatLists=false
formatted=12,345.67
sameAsRoot=true
~~~

**Explanation:**

1. `Locale.Builder` constructs the locale per language/region field syntax. This verifies syntax only, not registry membership or data provider presence.
2. `zz-ZZ` does not appear in runtime locales or `NumberFormat` locales in the test environment.
3. `NumberFormat.getNumberInstance(unsupported)` still constructs a formatter.
4. Formatted output matches `NumberFormat` for `Locale.ROOT` on this runtime, demonstrating fallback.
5. Do not claim every unsupported locale will always output `"12,345.67"`; root data and providers can vary across runtimes.
6. The test independently confirms two facts: **the locale is unlisted** and **the factory falls back rather than throwing**.

**Production takeaway:** If the product wants to reject unsupported locales, check the application allowlist and return an explicit error before formatting. Do not wait for `NumberFormat` to throw an exception to detect an unsupported language.

## 7. Regional names: described locale vs. display locale are two different arguments

A common source of confusion is country names. For instance, to display the region name of `Locale.US` in French, write:

~~~java
String name = Locale.US.getDisplayCountry(Locale.FRENCH);
~~~

Here:

- `Locale.US` is the **described locale**: English language, United States region.
- `Locale.FRENCH` is the **display locale**: the language used to express the region's name.
- The result is the country name in French.

Related methods:

- `getDisplayLanguage(displayLocale)`: language name in the display language.
- `getDisplayScript(displayLocale)`: script name in the display language.
- `getDisplayCountry(displayLocale)`: region/country name in the display language.
- `getDisplayName(displayLocale)`: full locale name in the display language.

**Do not confuse the display locale with the region of the target locale.** To ensure region names do not depend on the host machine, pass `displayLocale` explicitly. Parameterless overloads use the default `DISPLAY` locale, so identical code can produce different names across machines.

### Unrecognized regions or regions without localized names

A region code can be syntactically valid yet lack a name in the data provider. Display output can fall back to something like `"Unknown Region"` or the raw code/label per the data provider. Never use a fallback display string for region validation logic; validate regions against specifications and application policy.

## 8. Complete Java Example 2 — one region's name in multiple display languages

Create **`RegionalDisplayNamesDemo.java`**:

~~~java
import java.util.Locale;

public class RegionalDisplayNamesDemo {
    public static void main(String[] args) {
        Locale us = Locale.US;
        Locale unknown = new Locale.Builder()
                .setLanguage("en").setRegion("ZZ").build();
        System.out.println("regionTag=" + us.toLanguageTag());
        System.out.println("english=" + us.getDisplayCountry(Locale.ENGLISH));
        System.out.println("french=" + us.getDisplayCountry(Locale.FRENCH));
        System.out.println("japanese=" + us.getDisplayCountry(Locale.JAPANESE));
        System.out.println("unknownRegion="
                + unknown.getDisplayCountry(Locale.ENGLISH));
    }
}
~~~

Run:

~~~text
javac --release 17 RegionalDisplayNamesDemo.java
java RegionalDisplayNamesDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
regionTag=en-US
english=United States
french=États-Unis
japanese=アメリカ合衆国
unknownRegion=Unknown Region
~~~

**Analysis:**

- `regionTag` shows the locale being described is `en-US`.
- `english`, `french`, and `japanese` are three ways to display the same region under three display locales.
- `Locale.US` itself does not change; only the `displayLocale` argument changes.
- Region `ZZ` in this example produces `Unknown Region` on the tested runtime's locale data. This is data output, not a validation error message.
- Display names can change across CLDR/JDK versions. If snapshotting exact strings in tests, pin the runtime/provider; otherwise assert behavior and essential properties rather than hard-coding global localized names.

### Why not assert parameterless getDisplayCountry() in tests?

Because that method depends on the default `DISPLAY` locale. A developer laptop in English and a CI runner in French or Japanese can emit different outputs for identical code. Passing `Locale.ENGLISH` or the desired display locale makes tests explicit and reproducible.

## 9. Regional differences go beyond country names

Keeping the same language while changing region can alter:

- Thousands grouping rules and decimal separators.
- Date patterns and day/month/year ordering.
- Default currency and symbol placement.
- Plural rules, month names, weekday names, and cultural labels.
- Calendar, numbering system, and Unicode locale extensions when supported by the service.

For example, `NumberFormat` for 12,345.67 can use different grouping and decimal separators:

| Locale | Illustrative output | Grouping separator | Decimal separator |
|---|---|---|---|
| en-US | 12,345.67 | , | . |
| de-DE | 12.345,67 | . | , |
| fr-FR | 12 345,67 | narrow no-break space | , |

In the French string, the grouping character can be **U+202F NARROW NO-BREAK SPACE**, not an ASCII space. Do not write tests merely by eyeballing strings on screen; inspect code points or `DecimalFormatSymbols` when needed.

### Do not infer currency solely from region names

`NumberFormat.getCurrencyInstance(locale)` uses currency data tied to the locale. However, currencies can change over time and across data providers; a locale is not an accounting source of truth. If business logic has an explicit currency code, use `Currency.getInstance("USD")` or the business currency code, then format with the display locale where appropriate. Never let the machine's default currency dictate transaction values.

### Display formatting is not storage formatting

- Numbers for APIs/databases should have clear schemas and machine-readable conventions.
- Stored dates/times should use proper temporal types and timezones, not localized date strings as the primary source of truth.
- Format only when presenting to users; when parsing user input, pass an explicit locale and check strictness/range per requirements.

## 10. Complete Java Example 3 — same number, different regional formatting

Create **`RegionNumberFormatDemo.java`**:

~~~java
import java.text.NumberFormat;
import java.util.Locale;

public class RegionNumberFormatDemo {
    public static void main(String[] args) {
        double amount = 12345.67;
        System.out.println("us="
                + NumberFormat.getNumberInstance(Locale.US).format(amount));
        System.out.println("germany="
                + NumberFormat.getNumberInstance(Locale.GERMANY).format(amount));
        System.out.println("france="
                + NumberFormat.getNumberInstance(Locale.FRANCE).format(amount));
    }
}
~~~

Run:

~~~text
javac --release 17 RegionNumberFormatDemo.java
java RegionNumberFormatDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
us=12,345.67
germany=12.345,67
france=12 345,67
~~~

In the `france` line, between `12` and `345` is **U+202F**, a narrow no-break space. This detail matters when testing localized strings: a regular space and a narrow no-break space look nearly identical yet are not equal.

**What should tests do?**

- Pass locales explicitly rather than using defaults when testing regional rules.
- Verify grouping and decimal separators via `DecimalFormatSymbols` when appropriate.
- Avoid exact string comparisons if tests run across multiple JDKs/providers and the goal is not CLDR snapshot testing.
- If the product must display one exact approved format, pin data/runtime or apply an explicit formatter and pattern per product requirements, rather than expecting every CLDR version to emit one string forever.

## 11. Complete Java Example 4 — validating language tags and Unicode extensions

Create **`LocaleTagValidationDemo.java`**:

~~~java
import java.util.IllformedLocaleException;
import java.util.Locale;

public class LocaleTagValidationDemo {
    public static void main(String[] args) {
        Locale locale = new Locale.Builder()
                .setLanguageTag("zh-Hant-TW-u-nu-hanidec").build();
        System.out.println("tag=" + locale.toLanguageTag());
        System.out.println("language=" + locale.getLanguage());
        System.out.println("script=" + locale.getScript());
        System.out.println("region=" + locale.getCountry());
        System.out.println("numbering=" + locale.getUnicodeLocaleType("nu"));
        try {
            new Locale.Builder().setLanguageTag("en_US");
        } catch (IllformedLocaleException expected) {
            System.out.println("badTag=IllformedLocaleException");
        }
    }
}
~~~

Run:

~~~text
javac --release 17 LocaleTagValidationDemo.java
java LocaleTagValidationDemo
~~~

Stdout:

~~~text
tag=zh-Hant-TW-u-nu-hanidec
language=zh
script=Hant
region=TW
numbering=hanidec
badTag=IllformedLocaleException
~~~

**Explanation:**

1. `setLanguageTag` accepts a BCP 47 tag with language, script, region, and Unicode extension.
2. `toLanguageTag` returns the canonical representation.
3. `getUnicodeLocaleType("nu")` reads the numbering-system extension.
4. `en_US` is not a well-formed BCP 47 language tag, so `Builder` throws `IllformedLocaleException`.
5. This example only verifies tag syntax and field reading. It does not guarantee that `zh-Hant-TW` or a particular numbering system has full service data across all JDKs.

### Extensions are not supported equally by all services

A Unicode locale extension can request a calendar, numbering system, collation, or currency format. `Locale.Builder` preserves syntactically valid extensions; a service may apply, ignore, or fall back if an extension is unsupported. Always test **the actual service's output**, not merely that `Locale` carries the extension.

## 12. Negotiating locales against the product's supported list

Applications often receive a priority list from `Accept-Language` or user settings. Do not just take the first language and assume the product supports it. Match the requested list against the **application's supported locales**.

Java provides:

- **`Locale.LanguageRange.parse(String)`**: parses a list of language ranges and `q` weights.
- **`Locale.lookup(priorityList, locales)`**: finds the best matching locale per RFC 4647 lookup matching.
- **`Locale.filter(priorityList, locales)`**: returns matching locales via filtering.
- If `lookup` finds no locale, it returns **`null`**; the application needs an explicit fallback, such as a configured default locale or an unsupported-language notice.

~~~java
// Snippet.
List<Locale> supported = List.of(
        Locale.forLanguageTag("fr-CA"),
        Locale.FRANCE,
        Locale.US
);
List<Locale.LanguageRange> requested =
        Locale.LanguageRange.parse("fr-CA,fr;q=0.9,en;q=0.8");
Locale selected = Locale.lookup(requested, supported);
~~~

The lookup result is picked from the **application-supplied supported list**. It does not search all JDK locales, load translations, or guarantee a specific `NumberFormatProvider` has data.

## 13. Complete Java Example 5 — negotiating by Accept-Language

Create **`LocaleNegotiationDemo.java`**:

~~~java
import java.util.List;
import java.util.Locale;

public class LocaleNegotiationDemo {
    public static void main(String[] args) {
        List<Locale> supported = List.of(
                Locale.forLanguageTag("fr-CA"),
                Locale.FRANCE,
                Locale.US
        );
        List<Locale.LanguageRange> requested =
                Locale.LanguageRange.parse("fr-CA,fr;q=0.9,en;q=0.8");
        Locale selected = Locale.lookup(requested, supported);
        Locale noMatch = Locale.lookup(
                Locale.LanguageRange.parse("ja-JP"),
                List.of(Locale.US, Locale.FRANCE));
        System.out.println("selected="
                + (selected == null ? "none" : selected.toLanguageTag()));
        System.out.println("noMatch="
                + (noMatch == null ? "none" : noMatch.toLanguageTag()));
    }
}
~~~

Run:

~~~text
javac --release 17 LocaleNegotiationDemo.java
java LocaleNegotiationDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
selected=fr-CA
noMatch=none
~~~

**Explanation:**

- `supported` is the three locales the application decided it can serve.
- `Accept-Language` asks for `fr-CA` first, then `fr` and `en` with different quality weights.
- `lookup` selects `fr-CA` from the supported list.
- When requesting only `ja-JP` while the app only offers `en-US` and `fr-FR`, `lookup` returns `null`; the code does not assume a Japanese translation exists automatically.
- If the app wants to fall back to a default locale, implement an explicit policy after lookup and log both `requestedLocale` and `selectedLocale`.

### Lookup and service fallback are different

`Locale.lookup` is **language negotiation against client priority lists**. Candidate locale fallback in `NumberFormat`/`DateFormat` is a **data-provider lookup mechanism when a service lacks data for a requested locale**. The two processes have different purposes and do not replace each other.

## 14. Default locale has two important categories

Java has two default locale categories:

- **`Locale.Category.FORMAT`**: used by number, date, time, and currency formatting APIs when the caller omits `Locale`.
- **`Locale.Category.DISPLAY`**: used for language, country, script, and locale display names when the caller omits `displayLocale`.

Example:

~~~java
NumberFormat implicit = NumberFormat.getInstance();
String name = Locale.US.getDisplayCountry();
~~~

Those two results can depend on two separate default categories. Thus, one machine can format numbers in German while displaying region names in French if default `FORMAT` is `de-DE` and default `DISPLAY` is `fr`.

### Passing Locale explicitly remains best practice

In multi-tenant apps or servers handling concurrent users, never change the global default per request. If request A sets default French while request B needs German, they can interfere because the default locale is JVM-wide state.

Prefer:

~~~java
NumberFormat format = NumberFormat.getInstance(requestLocale);
String country = Locale.US.getDisplayCountry(displayLocale);
~~~

If a test must verify default category behavior, run it in **an isolated test JVM**, save prior values, and restore them in `finally`. Never run tests mutating the default locale in parallel with other default-dependent tests.

## 15. Complete Java Example 6 — FORMAT and DISPLAY are not the same

Create **`LocaleCategoryDemo.java`**:

~~~java
import java.text.NumberFormat;
import java.util.Locale;

public class LocaleCategoryDemo {
    public static void main(String[] args) {
        Locale oldFormat = Locale.getDefault(Locale.Category.FORMAT);
        Locale oldDisplay = Locale.getDefault(Locale.Category.DISPLAY);
        try {
            Locale.setDefault(Locale.Category.FORMAT, Locale.GERMANY);
            Locale.setDefault(Locale.Category.DISPLAY, Locale.FRENCH);
            System.out.println("defaultFormat="
                    + Locale.getDefault(Locale.Category.FORMAT).toLanguageTag());
            System.out.println("implicit="
                    + NumberFormat.getInstance().format(12345.67));
            System.out.println("explicitUS="
                    + NumberFormat.getInstance(Locale.US).format(12345.67));
            System.out.println("defaultDisplay="
                    + Locale.getDefault(Locale.Category.DISPLAY).toLanguageTag());
            System.out.println("displayName=" + Locale.US.getDisplayCountry());
        } finally {
            Locale.setDefault(Locale.Category.FORMAT, oldFormat);
            Locale.setDefault(Locale.Category.DISPLAY, oldDisplay);
        }
    }
}
~~~

Run:

~~~text
javac --release 17 LocaleCategoryDemo.java
java LocaleCategoryDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
defaultFormat=de-DE
implicit=12.345,67
explicitUS=12,345.67
defaultDisplay=fr
displayName=États-Unis
~~~

**Explanation:**

1. The program saves both initial default categories so it leaves no JVM-wide state dirty after the test.
2. `NumberFormat.getInstance()` omits a locale, so it uses `FORMAT` default `de-DE`.
3. `NumberFormat.getInstance(Locale.US)` ignores the default and formats for US.
4. `Locale.US.getDisplayCountry()` omits `displayLocale`, so it uses `DISPLAY` default French.
5. `finally` restores both values whether the test succeeds or throws.

**Never put `Locale.setDefault` in request-handling code.** It is JVM-wide configuration, not a per-user variable. If an app serves multiple locales, pass `Locale` into each formatter/renderer.

## 16. Case conversion also has language-specific differences

A famous example is the letter I in Turkish. Locale-sensitive case conversion can differ from language-independent rules:

Snippet:

~~~java
String value = "TITLE";
String root = value.toLowerCase(Locale.ROOT);
String turkish = value.toLowerCase(Locale.forLanguageTag("tr"));
~~~

In Turkish, uppercase `I` converts to `ı` (LATIN SMALL LETTER DOTLESS I). This is linguistically correct, yet can corrupt identifier/protocol token normalization if a developer relies on the default locale.

**Practical rules:**

- Human-readable prose: convert case using the appropriate locale when business rules require it.
- Field names, HTTP headers, ASCII tokens, or technical identifiers: use locale-independent rules, typically `Locale.ROOT` or protocol-defined ASCII/Unicode comparisons.
- Never use parameterless `String.toLowerCase()` to normalize protocol keys on servers whose default locale depends on the host environment.

## 17. Unsupported application languages: resource bundles are a separate layer

JDK locale data and UI translations come from two distinct sources. For instance, `NumberFormat` can format `fr-CA` by falling back to `fr`, yet the app can still lack both `messages_fr_CA` and `messages_fr`.

With `ResourceBundle`, the app must define:

- The base bundle or default resource.
- Which locale bundles are actually packaged.
- The candidate locale chain for a specific request.
- Fallback policy to a default locale or the base bundle.
- Behavior when a key is missing, a bundle is missing, or a bundle is unreadable.

Conceptual example:

~~~java
Locale requested = Locale.forLanguageTag("fr-CA");
ResourceBundle messages =
        ResourceBundle.getBundle("i18n.Messages", requested);
Locale bundleLocale = messages.getLocale();
String title = messages.getString("page.title");
~~~

`messages.getLocale()` reports the locale of the loaded bundle. It can differ from `requested` if resolution fell back to a parent/fallback bundle. That information is valuable for logging and testing.

**Note:** `ResourceBundle` has its own candidate search and default-locale fallback; do not infer bundle outcomes merely from `NumberFormat.getAvailableLocales()`. If the product does not want implicit fallback to the host language, configure resource lookup/policy appropriately and test that fallback path separately.

### Test resource fallback with small fixtures

A good test suite can prepare:

- Base bundle containing required keys.
- Bundle for `fr`.
- Bundle for `fr-CA`.
- A locale with no bundle.
- A key missing in a child bundle but present in a parent bundle.

Assert both the selected bundle locale and the actual key value. Do not merely check that no `MissingResourceException` is thrown; a parent bundle might load cleanly while serving text in a language different from what the user requested.

## 18. Complete Java Example 7 — locale-sensitive case conversion

Create **`TurkishCaseDemo.java`**:

~~~java
import java.util.Locale;

public class TurkishCaseDemo {
    public static void main(String[] args) {
        String value = "TITLE";
        System.out.println("root=" + value.toLowerCase(Locale.ROOT));
        System.out.println("turkish="
                + value.toLowerCase(Locale.forLanguageTag("tr")));
    }
}
~~~

Run:

~~~text
javac --release 17 TurkishCaseDemo.java
java TurkishCaseDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
root=title
turkish=tıtle
~~~

In the Turkish output, the middle character is **U+0131 LATIN SMALL LETTER DOTLESS I**. This illustrates that locale affects not only country names or number separators, but also linguistic rules for text operations.

**Testing rule:** When processing identifiers, protocol names, or technical keys, test with `Locale.ROOT` to prevent dependence on the default locale. When processing natural-language text, test against the actual locales your product supports.

## 19. Locale data providers and LocaleServiceProvider

Java obtains locale data from the runtime or installed providers. In modern JDKs, the main providers are:

| Provider | Role |
|---|---|
| CLDR | Data from Unicode Common Locale Data Repository; the default source in modern JDKs |
| HOST | Reflects certain OS locale settings; support depends on JDK/OS |
| SPI | `LocaleServiceProvider` implementations supplied by applications/libraries |

### Provider order

System property **`java.locale.providers`** configures preference order across sources. For example:

~~~text
java -Djava.locale.providers=SPI,CLDR -jar app.jar
~~~

With that configuration, `SPI` providers are consulted before `CLDR`. If a higher-priority provider has no data for the requested service/locale, the lookup proceeds down the configured order.

**Set the property at JVM startup.** JavaDoc specifies that the property is read and cached when `LocaleServiceProvider` initializes; calling `System.setProperty("java.locale.providers", ...)` after startup may not alter lookup order.

The modern default corresponds to CLDR. `HOST` may be unavailable on some JDK reference implementations. Never assume Windows, macOS, Linux, and containers return identical `HOST` data.

### What is LocaleServiceProvider used for?

If the runtime lacks needed locale data, an application can implement the corresponding SPI, such as:

- `NumberFormatProvider`: formatting numbers, currencies, percentages.
- `DateFormatProvider`: formatting dates/times by locale.
- `DateFormatSymbolsProvider`: month names, weekdays, AM/PM.
- `CollatorProvider`: locale-sensitive string comparison/sorting.
- `LocaleNameProvider`: language, script, region, and variant names.
- `TimeZoneNameProvider`: timezone names.

A concrete provider declares its supported locales and implements the SPI's factory/name methods. For example, a `NumberFormatProvider` must provide `getAvailableLocales()`, `isSupportedLocale(Locale)`, and the appropriate `NumberFormat` factory methods.

### How to register a provider

- On classpath: provide a UTF-8 file in `META-INF/services` named after the service interface, e.g., `java.text.spi.NumberFormatProvider`, containing the fully qualified provider class name.
- On module path: declare `provides java.text.spi.NumberFormatProvider with ...` in `module-info.java`.
- The provider must be visible to the system class loader per the SPI contract.
- To make the runtime use SPI, configure provider order at JVM startup so `SPI` is included in `java.locale.providers`.

### isSupportedLocale and extensions

`LocaleServiceProvider` checks locale support via `isSupportedLocale`. By default, **locale extensions are ignored when checking support**; providers only inspect extensions if they override the appropriate method. Thus, do not compare raw `Locale` objects and assume every Unicode extension is honored by the provider.

### Supporting a locale does not mean every name is available

For name providers (such as language/region names), JavaDoc permits a provider to return `null` for specific name requests even when the locale appears in `getAvailableLocales()`. When a name is missing, lookup can continue falling back through candidate locales. Therefore, testing a specific name still requires calling the name lookup method itself, not merely checking the locale list.

## 20. CLDR and differences across JDK versions

Java draws locale data from Unicode CLDR for many `java.text` and `java.util` APIs. Because CLDR evolves over time, region names, date patterns, currency symbols, plural rules, and other details can change across JDK releases.

Oracle documents corresponding CLDR milestones for JDK lines, for example:

| JDK | CLDR locale data |
|---|---|
| JDK 17 | CLDR 39 |
| JDK 24 | CLDR 46 |
| JDK 25 | CLDR 47 |

This is why a display string snapshotted on one JDK can change when run on a newer JDK, even when your `Locale` code has not changed.

### Test stably against contracts, not accidental snapshots

Separate two kinds of tests:

**Contract tests** verify durable behavior:

- Language tags canonicalize properly.
- Selected locales belong to the application allowlist.
- Unsupported locales fall back per policy.
- `NumberFormat` output can be parsed back with the same locale/formatter.
- Display names are non-empty when the service provides them; otherwise fall back per policy.
- Formatting calls use the explicit `Locale`.
- Default locale is never used unintentionally.

**Snapshot tests** verify exact localized strings:

- Enable only when the product genuinely requires character-for-character string exactness.
- Pin JDK vendor/build, CLDR data/provider, and locale.
- Upon upgrading the JDK, review snapshot diffs as localization data changes rather than blindly overwriting expected values.

### Do not hardcode region names as business data

Never use `"United States"`, `"États-Unis"`, or `"アメリカ合衆国"` to compare region identity. Store standard region codes such as `US`, `CA`, `TW`, or domain-specific codes; call `getDisplayCountry(displayLocale)` only when rendering for humans.

Similarly, never compare displayed currency symbols to identify currency codes. Store ISO currency codes and amounts in the domain model; localized formatters handle presentation only.

## 21. Designing a test matrix for unsupported locales

A strong locale test suite needs more than one "supported" case and one "unsupported" case. Partition tests across these classes:

| Case | Input | What to check | Expected outcome |
|---|---|---|---|
| Well-formed, supported | en-US, fr-FR | Service-specific available locales | Present in service list on pinned runtime |
| Well-formed, unsupported | zz-ZZ | Whether Locale builds, whether service lists it | Locale builds; service may fall back |
| Malformed syntax | en_US | `Locale.Builder.setLanguageTag` | `IllformedLocaleException` |
| Has language, lacks region data | A child locale without data | Candidate fallback | Uses parent locale if available |
| Lacks app translation | Locale absent from allowlist/bundles | Application support | Picks defined fallback or rejects |
| Region name in multiple display locales | `Locale.US` + EN/FR/JA | `getDisplayCountry(displayLocale)` | Name varies by display language |
| Regional formatting | US/DE/FR | `NumberFormat` with explicit `Locale` | Grouping/decimal separators follow locale |
| Different default categories | FORMAT=DE, DISPLAY=FR | Parameterless factory and display name | Each API uses its respective category |
| Unmatched language negotiation | `Accept-Language: ja-JP`, app only US/FR | `Locale.lookup` | `null` and intentional app fallback |
| Across JDK versions | JDK 17/24/25 | Region names, symbols, patterns | Review data shifts, do not assume code bugs blindly |

### Test layers to keep separate

1. **Parsing/validation tests:** check BCP 47 syntax and canonicalization.
2. **Support tests:** check service-specific locale availability on the defined runtime/provider.
3. **Fallback tests:** check behavior when a locale has no dedicated data.
4. **Display-name tests:** check region/language names per display locale.
5. **Formatting tests:** check numbers/dates/currencies per `FORMAT` locale.
6. **Negotiation tests:** check locale selection within the application allowlist.
7. **Resource tests:** check translations and bundle fallback independently of JDK locale data.
8. **Cross-runtime tests:** check CLDR/provider shifts when upgrading JDKs.

Never lump everything into one test using the developer laptop's default locale. If a test mutates `Locale.setDefault`, isolate it or ensure it never runs in parallel with other tests.

## 22. Writing resilient assertions

### Test membership, not array order

`getAvailableLocales()` returns an array with no ordering guarantee. Use a `Set` or `Arrays.asList(...).contains(locale)`, rather than asserting exact array indices like a snapshot.

~~~java
Set<Locale> supported =
        new HashSet<>(Arrays.asList(NumberFormat.getAvailableLocales()));
assertTrue(supported.contains(Locale.US));
~~~

If using another service, check that service's list. Never use one list for every API.

### Test formatting with explicit locales

~~~java
String formatted =
        NumberFormat.getNumberInstance(Locale.GERMANY).format(12345.67);
~~~

If a test only needs to verify grouping/decimal separators, fetch `DecimalFormatSymbols` for that locale and inspect grouping/decimal separators directly. That is clearer than comparing full strings containing special whitespace characters.

### Test fallback against a pinned runtime

If you want to assert `zz-ZZ` falls back identically to `Locale.ROOT`, pin the JDK/provider and verify no custom SPI supporting `zz-ZZ` is installed in the test environment. On a runtime with a custom provider, that same locale could be genuinely supported, making a different output valid.

### Test display names

When verifying an API honors the right display locale, pass explicit display locales and snapshot against a pinned runtime. When only checking presence, assert non-empty. Do not hardcode all region names across all languages and JDKs.

### Test default locales

By default, avoid parameterless locale APIs in business logic or tests needing deterministic results. When explicitly testing defaults, save `FORMAT`/`DISPLAY` separately, update via `setDefault(category, locale)`, and restore in `finally`. Run such tests serially because defaults are JVM-wide state.

## 23. Common mistakes

### 23.1. Thinking creating a Locale means runtime support

`Locale` is an identifier. Locale data is provided separately by the runtime or providers. Check the specific service API.

### 23.2. Using Locale.getAvailableLocales for every service

A locale can exist in the runtime while lacking dedicated `NumberFormat`/`DateFormat` data. Check `getAvailableLocales()` on the specific service under test.

### 23.3. Using JDK available locales as the product's language list

The JDK may support many locales the app has not translated; the app may also supply its own resources. Use the application's allowlist/resource registry.

### 23.4. Assuming unsupported locales always throw exceptions

Many factories fall back along the candidate locale chain and still return a formatter. Check the actual data/locale used per contract and product policy.

### 23.5. Thinking locale fallback mutates the requested Locale

No. The requested locale remains the original request; fallback is simply how the service locates data to do its job.

### 23.6. Using Locale.forLanguageTag for strict validation

`forLanguageTag` drops malformed suffixes. To reject malformed tags, use `Locale.Builder.setLanguageTag` and catch `IllformedLocaleException`.

### 23.7. Confusing well-formed with registered or supported

`Builder` checks syntax, without guaranteeing codes are in the IANA registry or runtime data. Separate checks are required.

### 23.8. Using parameterless getDisplayCountry() in snapshot tests

Output depends on the JVM's default `DISPLAY` locale. Pass an explicit display locale.

### 23.9. Confusing display locale with format locale

Country names use `DISPLAY`; numbers/dates/currencies use `FORMAT` in parameterless factories. Test the right category.

### 23.10. Mutating the default locale per request

`Locale.setDefault` alters JVM state, causing concurrent requests/tests to interfere. Pass `Locale` into each API.

### 23.11. Comparing localized country names to identify country codes

Display names vary by language and CLDR. Store canonical region codes; format names solely for display.

### 23.12. Assuming locale data never changes across JDKs

CLDR updates across releases; region names, symbols, and date patterns can change. Pin runtimes for snapshot tests or assert stable contracts.

### 23.13. Ignoring Unicode spaces in output

French number formatting can use U+202F. When comparing strings, account for code points rather than arbitrarily normalizing all whitespace to ASCII spaces.

### 23.14. Using default formatters to parse machine data

The host's default locale can vary. For protocols, file formats, and identifiers, use an explicitly specified locale/charset/grammar rather than user defaults.

### 23.15. Assuming a base language match makes all regions identical

`fr-CA` and `fr-FR` can differ in regional rules, currencies, and display names despite sharing a language. Test both language and region when the product requires it.

### 23.16. Not handling null from Locale.lookup

If no matching locale exists in the product's supported list, `lookup` returns `null`. Fall back or reject explicitly without dereferencing null.

### 23.17. Installing a custom provider without configuring provider order

An SPI must be registered and listed in the runtime's provider lookup order. Check module/service descriptors and set `java.locale.providers` at startup.

### 23.18. Changing java.locale.providers via System.setProperty at runtime

The property is read and cached when services initialize. Configure it at JVM launch and test in separate processes.

### 23.19. Checking only that a bundle loads without checking its locale

`ResourceBundle` can fall back to parent bundles or the default locale. Inspect `getLocale()` and critical keys instead of merely checking that no exception is thrown.

### 23.20. Treating a missing region name as an invalid locale

A provider can lack an individual display name even when the locale is supported. Display names, service data, and region-code validation are separate concerns.

## 24. Pre-release localization checklist

- Are input language tags parsed per BCP 47 with malformed input rejected?
- Does the product maintain its own locale allowlist rather than using all of `Locale.getAvailableLocales()`?
- Is app translation support distinguished from JDK service data support?
- For each service, is its own `getAvailableLocales()` list verified?
- Is there an explicit fallback policy for unsupported languages/regions?
- Are both requested locale and the locale actually selected by the app logged/recorded?
- When `lookup` finds no locale, is `null` handled properly?
- Are region names rendered with an explicit display locale?
- Do `NumberFormat`/`DateFormat` receive an explicit `FORMAT` locale where needed?
- Is `Locale.setDefault` avoided in request handlers?
- Are distinct regions within the same language (e.g., `fr-CA` and `fr-FR`) tested?
- Are Unicode spaces and grouping separators in localized output accounted for?
- Is `ResourceBundle` fallback tested separately from formatter fallback?
- If using custom `LocaleServiceProvider`s, are providers registered and ordered at JVM startup?
- Are JDK/providers pinned for snapshot tests of region names or format patterns?
- When upgrading JDKs, are CLDR data changes reviewed and tests updated intentionally?
- Do identifiers/protocol tokens use `Locale.ROOT` or machine-readable rules instead of the default locale?
- Are region/currency codes stored as stable codes rather than display names?

## 25. Review questions

**Question 1.** Does creating a `Locale` prove the JDK supports that locale?

*Answer:* No. `Locale` is an identifier; the runtime/providers might lack data for the required service.

**Question 2.** How do `Locale.getAvailableLocales()` and `NumberFormat.getAvailableLocales()` differ?

*Answer:* The former is the set of locales supported across the runtime and `LocaleServiceProvider`s generally; the latter is the set for which `NumberFormat` can construct localized instances. Support must be checked per service.

**Question 3.** What does `Locale.Builder` validate?

*Answer:* It validates syntax/well-formedness of language tags and fields; it does not verify that every subtag is registered or backed by locale data.

**Question 4.** When should you use `Locale.forLanguageTag` vs. `Locale.Builder`?

*Answer:* `forLanguageTag` tolerates and drops invalid suffixes; `Builder` is appropriate when malformed tags must be rejected with `IllformedLocaleException`.

**Question 5.** Why might `NumberFormat.getNumberInstance(zz-ZZ)` not throw an exception?

*Answer:* Locale-sensitive services perform candidate locale fallback and can use a parent locale or root when no data exists for the requested locale.

**Question 6.** What does `getDisplayCountry(Locale.FRENCH)` change?

*Answer:* It keeps the described region unchanged, returning that region's name in the French display language.

**Question 7.** What is the difference between `FORMAT` and `DISPLAY` categories?

*Answer:* `FORMAT` governs number/date/currency formatting; `DISPLAY` governs locale/language/region display names.

**Question 8.** Why should you not set the default locale per request?

*Answer:* Default locale is JVM-wide state; other concurrent requests and threads can be affected.

**Question 9.** What does `Locale.lookup` returning `null` mean?

*Answer:* No locale in the application-supplied list matched the language ranges; the app must fall back or reject.

**Question 10.** Why can country name snapshots change after a JDK upgrade?

*Answer:* CLDR locale data updates across versions; newer runtimes/providers can update names and formatting rules.

**Question 11.** If `NumberFormat` supports `fr-CA`, does the app definitely have `fr-CA` translations?

*Answer:* No. JDK locale data and application resource bundles are independent sources.

**Question 12.** What are SPI providers used for?

*Answer:* Supplying additional locale-sensitive services/data to the runtime, such as `NumberFormatProvider` or `DateFormatProvider`.

**Question 13.** Why should `java.locale.providers` be set at startup?

*Answer:* Provider order is read and cached when `LocaleServiceProvider` initializes; changing the system property later may have no effect.

**Question 14.** Why shouldn't region names be used as storage keys?

*Answer:* Localized region names depend on display locale and CLDR version; store stable region codes and render names for the user.

**Question 15.** When testing unsupported locales, what should be recorded?

*Answer:* Requested tag, syntax validity, runtime/service availability, provider/runtime used, actual fallback behavior, and the locale selected by the app.

## 26. Official documentation still maintained

- Oracle Java SE 25 — **Locale**: BCP 47, locale fields, default locale, available locales, and display names: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html
- Oracle Java SE 25 — **Locale.Builder**: language tag validation and `IllformedLocaleException`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.Builder.html
- Oracle Java SE 25 — **LocaleServiceProvider**: locale support, candidate fallback, and provider order: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/spi/LocaleServiceProvider.html
- Oracle Java SE 25 — **NumberFormat**: `Locale`-based factories and supported locales: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html
- Oracle Java SE 25 — **DateFormat**: factories and available locales: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/DateFormat.html
- Oracle Java SE 25 — **ResourceBundle**: candidate locale search and bundle fallback: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ResourceBundle.html
- Oracle Java SE 25 — **Internationalization Overview**: locale identification, localization, and locale data providers: https://docs.oracle.com/en/java/javase/25/intl/internationalization-overview.html
- Oracle — **JDK 25 Supported Locales**: CLDR, HOST, SPI, and current locale data: https://www.oracle.com/latam/java/technologies/javase/jdk25-supported-locales.html
- IETF — **RFC 5646**: Tags for Identifying Languages: https://www.rfc-editor.org/rfc/rfc5646
- IETF — **RFC 4647**: Matching of Language Tags: https://www.rfc-editor.org/rfc/rfc4647
- Unicode Consortium — **CLDR**: locale data used across internationalization APIs: https://cldr.unicode.org/

**Conclusion:** `Locale` in Java is an identifier, while actual data is supplied per locale-sensitive service and provider. A syntactically valid tag may lack runtime support; factories can fall back instead of throwing. Region names depend on display locale, while number/date formatting depends on format locale and data providers. Validate tags, use an application allowlist, verify support per service, pass `Locale` explicitly, and design tests accounting for CLDR/JDK versions. When custom data is needed, implement `LocaleServiceProvider` properly; when application translations are needed, manage resource bundles and fallback independently.
