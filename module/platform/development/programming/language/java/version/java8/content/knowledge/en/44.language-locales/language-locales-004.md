# Fallback by Application Need: Choosing the Right Language and Locale in Java

When an application supports multiple languages without translations for every region, "falling back to another language" is a **product decision**, not merely calling a Java method. A user requests `fr-CA` (French in Canada), and the product has `fr` but not `fr-CA`: using `fr` may be appropriate. A user requests `de-DE` (German in Germany), and the product only has English and Vietnamese: choosing English may work **if that is the application's designated default language**. A legal contract screen, however, might require a region-specific approved translation and must not automatically fall back to the nearest match.

Java provides two groups of tools still in active use in modern Java:

- **`Locale`**, `Locale.LanguageRange`, `Locale.lookup`, and `Locale.filter`: represent language tags (BCP 47) and select a locale from the list that **the application genuinely supports**. These RFC 4647 matching APIs were introduced in Java 8.
- **`ResourceBundle`** and `ResourceBundle.Control`: locate resources by locale variant, inherit from closer language bundles and the root bundle to read translation keys. Search and fallback behavior can be configured on the classpath/unnamed module.

**Four types of fallback must be kept separate:**

1. **Choosing a locale for the request**: when the user wants `fr-CA` but the app only supports `fr`, `en`, and `vi`, which locale is chosen?
2. **Locating the resource bundle**: for the selected locale, if `Messages_fr_CA` does not exist, should it try `Messages_fr`, then `Messages`, or look up the JVM default locale?
3. **Looking up a translation key**: if `Messages_fr` lacks `checkout.button`, should it pull from parent `Messages`, show a substitute label, or report an error?
4. **Data formatting and domain policy**: English UI text does not imply monetary amounts must use USD, timestamps must be in London time, or a legal contract is permitted in English.

This lesson belongs to **Languages and locales**, topic **Fallback by application need**. All presented knowledge and Java APIs **still apply today**; the main example uses Java 8 APIs, runs on JDK 17+, and was verified with Java 8-compatible compilation.

## 1. Locale is not just a country code

`java.util.Locale` describes a set of attributes that may include:

- **Language**: `vi`, `en`, `fr`, `zh`.
- **Script**: `Latn` (Latin), `Hans` (Simplified Han), `Hant` (Traditional Han).
- **Region**: `VN`, `US`, `GB`, `CA`, `TW`.
- **Variant**: variations for linguistic needs.
- **Extensions**: e.g., Unicode locale extensions for selecting calendar, numbering system, collation, or formatting.

Example:

~~~java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale canadianFrench = Locale.forLanguageTag("fr-CA");
Locale traditionalChinese = Locale.forLanguageTag("zh-Hant-TW");

System.out.println(vietnamese.getLanguage()); // vi
System.out.println(canadianFrench.getCountry()); // CA
System.out.println(traditionalChinese.getScript()); // Hant
~~~

This is an **illustrative snippet**; import `java.util.Locale`. BCP 47 tags use hyphens `-`. `Locale.toLanguageTag()` is useful for generating normalized representations for HTTP or configuration.

### 1.1. Do not conflate language and country

- `en-US` and `en-GB`: same language, but spelling/terminology, dates, and measurement units can differ.
- `fr-CA` and `fr-FR`: same language family, yet vocabulary, legal standards, and marketing copy can differ.
- `zh-Hans` and `zh-Hant`: different **scripts**; do not merge them arbitrarily just because both share `zh`.
- `pt-BR` and `pt-PT`: content in the two regions may need separate editing.
- `sr-Latn` and `sr-Cyrl`: script is critical when selecting display resources.

**There is no universal fallback rule that is always right** for every language. A product might reasonably do `fr-CA → fr`, yet cannot casually serve `zh-Hans` as a translation to someone requesting `zh-Hant`, especially in critical content.

### 1.2. Locale.ROOT does not mean "English"

`Locale.ROOT` has empty language/region attributes. In `ResourceBundle`, it typically represents the **base bundle** such as `Messages.properties` or class `Messages`. Text inside the base bundle may be written by the application authors in English, Vietnamese, or a neutral language.

Therefore:

~~~java
Locale.ROOT.equals(Locale.ENGLISH); // false
~~~

Do not use `Locale.ROOT` as an alias for `Locale.ENGLISH`. **The actual content of the base bundle** determines the final text, not the name `ROOT`.

## 2. Define the fallback policy before calling APIs

A multi-tenant application might adopt these priority tiers:

~~~text
Priority high -> low
1. User's saved account locale (if still supported)
2. Locale actively chosen by the user in the request or UI
3. Browser Accept-Language, with q priority weights
4. Tenant or product default locale
5. A clearly specified final behavior: ROOT / error message / rejection
~~~

**This is an example policy order**, not something Java applies automatically. An API with an explicit `lang` parameter might prioritize the request override over account settings; email notifications might prioritize the recipient's language; public pages might prioritize `Accept-Language`. Establish consistent rules by product.

Clearly document:

- The list of locales for which the application **has tested resources**.
- The default locale of the application or each tenant.
- Whether fallback **within the same language** across regions/scripts is allowed.
- When a **translation key** is missing, whether to use the base bundle, log/warn visibly, or fail the build.
- Whether legal, security, payment, or medical content is allowed to fall back.
- Whether the **formatting** locale is separated from the **UI translation** locale.

### 2.1. "Supported by app" matters more than "JDK knows the locale"

`Locale.getAvailableLocales()` describes the capabilities of locale-sensitive providers in the runtime, **not your product's translation list**. The JDK may know `de-DE` for date formatting while the application has no `Messages_de.properties` at all.

**Mistake:** taking `Locale.getAvailableLocales()` as all languages the product supports.

**Better:** maintain a `Set<Locale>` or BCP 47 list **managed by the product/l10n team**, verified in CI alongside resource bundles, and negotiate strictly against that set.

## 3. Selecting a locale from Accept-Language using RFC 4647

HTTP `Accept-Language` can represent a priority list:

~~~http
Accept-Language: fr-CA, en-US;q=0.8, vi;q=0.5
~~~

`q` is a language preference weight, normally from 0 to 1. Java 8 provides:

~~~java
List<Locale.LanguageRange> preferences =
    Locale.LanguageRange.parse("fr-CA, en-US;q=0.8, vi;q=0.5");

List<Locale> supported = Arrays.asList(
    Locale.ENGLISH,
    Locale.UK,
    Locale.FRENCH,
    Locale.forLanguageTag("vi"));

Locale result = Locale.lookup(preferences, supported);
~~~

This is an **illustrative snippet** with imports `Locale`, `List`, `Arrays`. `Locale.lookup` picks a matching result according to the RFC 4647 *lookup* mechanism. In the supported list above, preference `fr-CA` can truncate to `fr`; `result.toLanguageTag()` is `fr`.

### 3.1. Lookup and filtering are two different tasks

| API | What is it for? | Returns |
| --- | --- | --- |
| `Locale.LanguageRange.parse` | Parse a priority list with optional q weights | `List<LanguageRange>` |
| `Locale.lookup` | Select **one best-matching locale** from the supported set per RFC 4647 | `Locale` or `null` |
| `Locale.lookupTag` | Select one String language tag from a tag set | `String` or `null` |
| `Locale.filter` | Retrieve **all matching locales** from the supported list | `List<Locale>` |
| `Locale.filterTags` | Retrieve matching language tags | `List<String>` |
| `Locale.forLanguageTag` | Parse a single BCP 47 language tag into an object | `Locale` |

**`lookup` does not automatically pick your application's English when there is no match.** It returns `null`, at which point **the application** must decide the default fallback:

~~~java
Locale selected = Locale.lookup(preferences, supported);

if (selected == null) {
    selected = Locale.ENGLISH; // Application rule.
}
~~~

If a request carries `Accept-Language: de-DE` while you only support `en` and `vi`, Java has no way to know English is your product's preferred fallback. That is your configuration, not the HTTP standard.

### 3.2. Request headers are untrusted data

Headers can be absent, oversized, malformed, or contain language tags the product does not support. On a real server:

1. Enforce header length / item count limits per service configuration.
2. Parse inside `try/catch IllegalArgumentException`.
3. Never use raw header values directly as file paths, class names, or arbitrary resource paths.
4. Only select locales present in the supported list.
5. When there is no match or input is invalid, apply the **defined application fallback**.
6. If the API requires preserving q=0, wildcards, "not acceptable" policies, or legal rules, test thoroughly against HTTP semantics and your application's rules.

Do not treat `Locale.forLanguageTag(headerRaw)` as a substitute parser for **an entire `Accept-Language` list**, because it only accepts a single language tag and does not interpret q-weighted ranges like `LanguageRange.parse`.

### 3.3. Testing selection order

Suppose an application supports:

~~~text
en
en-GB
fr
vi
~~~

| Input preference | Locale selected by app | Reason |
| --- | --- | --- |
| `fr-CA, en-US;q=0.8` | `fr` | Same language is an allowed match via lookup |
| `en-AU` | `en` | Progressive subtag truncation per RFC lookup |
| `en-GB` | `en-GB` | Exact supported locale exists |
| `de-DE` | `en` | No match; English **default policy** |
| Missing header | `en` | **Default policy** |
| Malformed string | `en` | Parse error handled by app fallback |

**This output reflects this example's policy/list**, not a rule that every app should fall back to English. A Vietnamese-focused product might pick `vi`; a Canadian product might prefer `fr-CA` or `en-CA`; a legal product might reject instead of falling back.

## 4. ResourceBundle handles the resource lookup layer

A traditional organization that still works well:

~~~text
src/main/resources/i18n/
  Messages.properties
  Messages_en.properties
  Messages_en_GB.properties
  Messages_fr.properties
  Messages_vi.properties
~~~

When loading from the classpath:

~~~java
ResourceBundle bundle = ResourceBundle.getBundle(
    "i18n.Messages",
    Locale.forLanguageTag("fr-CA"));

String title = bundle.getString("screen.title");
~~~

This is **illustrative code**; the path and property key must exist in the project. If `Messages_fr.properties` exists without `Messages_fr_CA.properties`, `ResourceBundle` can select the French bundle. For a key missing from the French bundle, it walks the **parent chain**, potentially reaching `Messages.properties`.

### 4.1. Candidate locale rules

For simple locales, the order is typically:

~~~text
fr-CA:
  Messages_fr_CA
  Messages_fr
  Messages                 (ROOT/base)

en-GB:
  Messages_en_GB
  Messages_en
  Messages                 (ROOT/base)
~~~

With script/variant, the candidate list has more levels. Conceptually:

~~~text
zh-Hant-TW:
  Messages_zh_Hant_TW
  Messages_zh_Hant
  Messages_zh_TW
  Messages_zh
  Messages
~~~

**This is a generalized structural overview**, not a replacement for the `ResourceBundle.Control.getCandidateLocales` JavaDoc: certain special language tags/locales have extra candidates or different ordering. The rule does not mean Java "translates" Simplified to Traditional Chinese; it only searches **resource bundles packaged by the application**.

### 4.2. getBundle and getString can fall back at two different points

Two questions:

1. Which locale does `ResourceBundle.getBundle(...)` select for the **representative bundle object**?
2. Does `bundle.getString(key)` find the key **in that bundle or in a parent**?

Example:

~~~text
Messages.properties:
  title=Hello (root)
  status=Status (root)

Messages_fr.properties:
  title=Bonjour
  (no status)

Request: fr-CA
Selected bundle: fr
getString("title")  -> Bonjour
getString("status") -> Status (root)
~~~

**`bundle.getLocale()` returns the locale of the selected bundle**, not which parent level supplied a specific key. In the example `getLocale() == fr` even though `status` actually fell back to the root bundle.

### 4.3. MissingResourceException

Two common situations:

- **No bundle found at all**, including ROOT/base per search rules: `ResourceBundle.getBundle` can throw `MissingResourceException`.
- **Key not found in the bundle or its parent chain**: `bundle.getString(key)` can throw `MissingResourceException`.

~~~java
try {
    String label = bundle.getString("checkout.pay");
} catch (MissingResourceException ex) {
    // Choose policy: telemetry, test failure, substitute text,
    // or a friendly message. Do not swallow errors silently.
}
~~~

This is an illustrative snippet. Do not return raw `null` and trigger a `NullPointerException` later; have a documented policy.

### 4.4. containsKey includes parents too

`ResourceBundle.containsKey(key)` checks the bundle **and its parent chain**, not just the concrete locale file. Thus:

~~~java
boolean exists = bundle.containsKey("status");
~~~

can return true even if `Messages_fr` never translated `status` itself, because `Messages.properties` has that key.

**Consequence for translation QA:** if you want to measure translation completeness for `fr`, **do not** simply count `containsKey` on a fallback-enabled bundle. Compare **per-locale raw resources** at the build/tooling layer instead of only calling public inherited lookup.

## 5. Implicit fallback to the JVM default locale: a subtle trap

A seemingly deterministic statement:

~~~java
ResourceBundle bundle =
    ResourceBundle.getBundle("i18n.Messages", requested);
~~~

Under the default strategy, after trying candidates for `requested`, `ResourceBundle` can try the **JVM's default locale** before finally falling back to ROOT/base. As a result, a program with identical code and resource files can return different languages if the JVM locale configuration differs.

Example:

~~~text
requested  = de-DE
JVM locale = fr
Available: Messages_fr and Messages

Default getBundle result:
  May pick Messages_fr
  even though the app intended to fall back to English ROOT.
~~~

This is **Java's bundle lookup behavior**, not necessarily your desired product policy. On a developer machine defaulting to `en-US`, the bug stays hidden; when deployed to a container/server whose locale is `fr-FR`, the UI unexpectedly switches to French.

### 5.1. Avoid treating Locale.getDefault() as the user locale

`Locale.getDefault()` is **JVM-wide** state. A server handling Vietnamese, French, and English users concurrently must not call `Locale.setDefault(...)` per HTTP request. Doing so causes requests to interfere with one another and affects many formatting APIs.

Instead of:

~~~java
// ANTI-PATTERN on a multi-user server:
Locale.setDefault(userLocale);
String label = ResourceBundle.getBundle("i18n.Messages")
                             .getString("title");
~~~

pass `Locale selected` **explicitly** through the call chain, template engine, service, or request context, and use formatters/bundles that accept an explicit locale.

### 5.2. Control without falling back to the JVM default

In applications running on the **classpath/unnamed module**, you can use:

~~~java
ResourceBundle.Control noJvmFallback =
    ResourceBundle.Control.getNoFallbackControl(
        ResourceBundle.Control.FORMAT_DEFAULT);

ResourceBundle bundle = ResourceBundle.getBundle(
    "i18n.Messages",
    chosenLocale,
    MyApp.class.getClassLoader(),
    noJvmFallback);
~~~

This is illustrative code; `MyApp` represents the application class. `FORMAT_DEFAULT` allows loading class-based bundles followed by property bundles. `getNoFallbackControl` only skips the **fallback to the JVM's default locale** step; it **does not disable same-language fallback** (`fr-CA → fr`) and **does not remove the ROOT base bundle**.

**Important limitation in modern Java:** `ResourceBundle.Control` is not supported for `getBundle` with `Control` when called **from a named module (JPMS)**; JavaDoc states it throws `UnsupportedOperationException`. For modular applications, design resource bundles using appropriate module/provider mechanisms (such as `ResourceBundleProvider`), or negotiate to a supported locale and ensure resources are packaged without relying on implicit fallback. Do not copy `Control` overloads verbatim from classpath examples into a `module-info.java` project expecting them to work.

### 5.3. Do not use Control to mask missing translations

If the application supports `fr` but lacks several keys, disabling JVM-default fallback **only alters bundle resolution**, not missing keys. You still need a complete base bundle or a key-level policy. For critical legal notices, you may need to **fail closed** / refuse displaying content in the wrong language rather than silently pulling an English key.

## 6. Three fallback policies can coexist

| Content type | Commonly considered policy | Reason |
| --- | --- | --- |
| Buttons, general UI labels | Region → language → ROOT/default | Users can still operate when a few translations are missing |
| Transaction notifications/emails | Recipient preference → verified language → app default | Keep messages readable, log actual locale used |
| Legal/consent content | Locale/region with approved copy; otherwise report unavailable | Avoid showing legally invalid text |
| Customer support text | Closest supported locale, labeled with displayed language | Reduce misunderstanding |
| Technical config, logs, error codes | Stable error code + optional localized display text | Logs/machines should not depend on translated messages |
| Product names, country codes, currencies | From domain data; do not translate arbitrarily | These are not ordinary translation keys |
| Safety/security notices | QA-approved translation, and clear behavior if missing | Avoid misleading messaging |

For example, in an e-commerce app: the `Buy now` button can fall back from `en-GB` to `en`. However, country-specific "Refund Terms" must come from a **legally approved version**, not merely the nearest locale. "Fallback by application need" means **per-use-case** policy rather than one blind fallback path across the entire system.

## 7. Complete Java program: negotiation and ResourceBundle with explicit fallback

The **`LocaleFallbackDemo.java`** program below uses self-contained `ListResourceBundle` classes, requiring no external `.properties` files. It uses:

1. An application-supported locale set: `en`, `en-GB`, `fr`, `vi`.
2. `Locale.LanguageRange.parse` + `Locale.lookup` to select based on preferences.
3. Application default `en` on no match or invalid header.
4. `ResourceBundle.Control.getNoFallbackControl(FORMAT_CLASS)` to use language/parent/ROOT **without accidentally following the JVM default**, on the classpath.
5. Nested bundles `Messages`, `Messages_en`, `Messages_en_GB`, `Messages_fr`, `Messages_vi`.
6. `MessageFormat` receiving the **selected locale** to format message arguments.
7. Checking a key present in parent ROOT but missing in `fr`.
8. Simulating JVM default `fr` within a `try/finally` block to compare implicit fallback vs controlled fallback.

**The program was compiled with `javac --release 8` and tested on OpenJDK 24.** Although the demo temporarily mutates the JVM default to illustrate the fallback trap, that is **not** how a multi-user server should run; `finally` restores the default immediately after the check.

~~~java
import java.text.MessageFormat;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.ListResourceBundle;
import java.util.Locale;
import java.util.MissingResourceException;
import java.util.ResourceBundle;

public final class LocaleFallbackDemo {
    private static final String BASE = "LocaleFallbackDemo$Messages";
    private static final Locale DEFAULT = Locale.ENGLISH;
    private static final List<Locale> SUPPORTED =
            Collections.unmodifiableList(Arrays.asList(
                Locale.ENGLISH,
                Locale.UK,
                Locale.FRENCH,
                Locale.forLanguageTag("vi")));
    private static final ResourceBundle.Control NO_JVM_FALLBACK =
            ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_CLASS);

    public static Locale negotiate(String header) {
        if (header == null || header.trim().isEmpty() ||
                header.length() > 256) {
            return DEFAULT;
        }
        try {
            Locale matched = Locale.lookup(
                Locale.LanguageRange.parse(header), SUPPORTED);
            return matched == null ? DEFAULT : matched;
        } catch (IllegalArgumentException ex) {
            return DEFAULT;
        }
    }

    private static ResourceBundle bundle(Locale locale) {
        return ResourceBundle.getBundle(
            BASE, locale,
            LocaleFallbackDemo.class.getClassLoader(),
            NO_JVM_FALLBACK);
    }

    public static class Messages extends ListResourceBundle {
        @Override
        protected Object[][] getContents() {
            return new Object[][] {
                {"title", "Hello (root)"},
                {"status", "Status (root)"},
                {"greeting", "Hello, {0}!"}
            };
        }
    }

    public static class Messages_en extends ListResourceBundle {
        @Override
        protected Object[][] getContents() {
            return new Object[][] {
                {"title", "Hello"},
                {"greeting", "Hello, {0}!"}
            };
        }
    }

    public static class Messages_en_GB extends ListResourceBundle {
        @Override
        protected Object[][] getContents() {
            return new Object[][] {
                {"title", "Hello, UK"}
            };
        }
    }

    public static class Messages_fr extends ListResourceBundle {
        @Override
        protected Object[][] getContents() {
            return new Object[][] {
                {"title", "Bonjour"},
                {"greeting", "Bonjour, {0}!"}
            };
        }
    }

    public static class Messages_vi extends ListResourceBundle {
        @Override
        protected Object[][] getContents() {
            return new Object[][] {
                {"title", "Xin chào"},
                {"greeting", "Xin chào, {0}!"}
            };
        }
    }

    public static void main(String[] args) {
        Locale selected = negotiate("fr-CA, en-US;q=0.8");
        ResourceBundle french = bundle(selected);
        System.out.println("selected=" + selected.toLanguageTag());
        System.out.println("bundleLocale=" +
                french.getLocale().toLanguageTag());
        System.out.println("title=" + french.getString("title"));
        System.out.println("status=" + french.getString("status"));
        System.out.println("greeting=" +
                new MessageFormat(
                    french.getString("greeting"), selected)
                    .format(new Object[] {"Lan"}));
        System.out.println("enAU=" +
                negotiate("en-AU").toLanguageTag());
        System.out.println("noMatch=" +
                negotiate("de-DE").toLanguageTag());
        System.out.println("enGBTitle=" +
                bundle(Locale.UK).getString("title"));
        System.out.println("viVNTitle=" +
                bundle(Locale.forLanguageTag("vi-VN"))
                    .getString("title"));
        boolean missing = false;
        try {
            french.getString("unknown-key");
        } catch (MissingResourceException ex) {
            missing = true;
        }
        System.out.println("missingKey=" + missing);
        Locale original = Locale.getDefault();
        try {
            Locale.setDefault(Locale.FRENCH);
            ResourceBundle implicit = ResourceBundle.getBundle(
                BASE, Locale.GERMANY,
                LocaleFallbackDemo.class.getClassLoader());
            ResourceBundle explicit = bundle(Locale.GERMANY);
            System.out.println("implicitJvmFallback=" +
                    implicit.getLocale().toLanguageTag());
            System.out.println("noJvmFallbackUsesRoot=" +
                    explicit.getLocale().equals(Locale.ROOT));
        } finally {
            Locale.setDefault(original);
        }
    }
}
~~~

### 7.1. Compile and run

Save the Java file as **UTF-8** (filename matching the public class):

~~~bash
javac -encoding UTF-8 LocaleFallbackDemo.java
java LocaleFallbackDemo
~~~

On JDKs supporting target Java 8 compilation, you can also verify with `javac --release 8 -encoding UTF-8 LocaleFallbackDemo.java`; any deprecation/age warning for `--release 8` does **not** invalidate Java 8 API compatibility.

### 7.2. Verified output

~~~text
selected=fr
bundleLocale=fr
title=Bonjour
status=Status (root)
greeting=Bonjour, Lan!
enAU=en
noMatch=en
enGBTitle=Hello, UK
viVNTitle=Xin chào
missingKey=true
implicitJvmFallback=fr
noJvmFallbackUsesRoot=true
~~~

### 7.3. Explaining the results

- `selected=fr`: the app supports generic French, not `fr-CA`; `Locale.lookup` places the user on locale `fr`.
- `bundleLocale=fr`: `ResourceBundle` loads `Messages_fr`; not `Locale.CANADA_FRENCH`.
- `title=Bonjour`: key is translated in `Messages_fr`.
- `status=Status (root)`: key is **missing in `Messages_fr`**, so parent `Messages` is used. `getLocale()==fr` does not tell you which level supplied each key.
- `greeting=Bonjour, Lan!`: pattern from `fr` and `MessageFormat` uses the selected locale.
- `enAU=en`: via lookup, preference `en-AU` truncates to supported `en`.
- `noMatch=en`: `de-DE` is not in the supported set, so **the application** picks DEFAULT `en`.
- `enGBTitle=Hello, UK`: regional variant locale is used when that resource exists.
- `viVNTitle=Xin chào`: locale `vi-VN` can use bundle `vi`; no need to duplicate a `vi_VN` file when no real difference exists.
- `missingKey=true`: `unknown-key` is absent in `fr` and ROOT, so `getString` throws `MissingResourceException`.
- `implicitJvmFallback=fr`: requested `de-DE` while JVM default was just set to `fr`; default lookup selects French before ROOT.
- `noJvmFallbackUsesRoot=true`: Control prevents fallback to the JVM default, so requested `de-DE` finds no region/language bundle and lands on ROOT. Here the app **directly calls an unsupported locale solely to demonstrate the behavior**; normal requests should be negotiated to `en` first.

**Does not depend on thread races, wall clock time, collection iteration order, or OS configuration** for deterministic output: the program sets the locale itself for the experiment and restores it in `finally`.

### 7.4. Why does the demo use class-based bundles?

Internal `ListResourceBundle` classes allow running **a single standalone Java file**, directly verifying correctness without creating and packaging multiple resource files. In real applications, localization teams usually use `.properties` files or a translation management system. Both approaches work if packaged and supported properly at runtime; **do not confuse file-format choice with fallback-policy choice**.

## 8. Using .properties in real projects

Example structure in Maven/Gradle:

~~~text
src/main/resources/i18n/
  Messages.properties
  Messages_en.properties
  Messages_fr.properties
  Messages_vi.properties
~~~

**`Messages.properties`** (base bundle):

~~~properties
title=Hello
status=Status
greeting=Hello, {0}!
~~~

**`Messages_fr.properties`**:

~~~properties
title=Bonjour
greeting=Bonjour, {0}!
~~~

**`Messages_vi.properties`**:

~~~properties
title=Xin chào
greeting=Xin chào, {0}!
~~~

With `ResourceBundle.getBundle("i18n.Messages", Locale.forLanguageTag("fr-CA"))`, if `Messages_fr_CA` is missing but `Messages_fr` exists, `title` is read in French; `status` comes from `Messages.properties`.

### 8.1. Encoding notes by Java version

**Do not repeat the outdated advice "every ResourceBundle .properties file must always be written in ISO-8859-1".** Java has changed:

- On **Java 8 and earlier**, `PropertyResourceBundle` reads streams as **ISO-8859-1**; characters outside that set were typically written with `\uXXXX` escapes or via an appropriate conversion step.
- Since **Java 9**, loading property resource bundles from `InputStream` defaults to **UTF-8**; when a byte sequence is invalid UTF-8, the runtime falls back to ISO-8859-1 per specification. System property `java.util.PropertyResourceBundle.encoding` can adjust this for legacy compatibility.
- For **JDK 17+/21+/26** projects, using UTF-8 translation files with a tested build pipeline is the natural choice.
- For projects required to **run on Java 8**, handle Java 8 encoding properly (e.g., Unicode escapes, class-based bundles, or a controlled UTF-8 loader). **Do not** write an unescaped UTF-8 `.properties` example and claim it displays Vietnamese properly by default on JDK 8.

**This lesson's complete program avoids that difference**, because it uses `ListResourceBundle` inside a Unicode Java source file compiled with `-encoding UTF-8`, rather than the `.properties` parser.

### 8.2. When to use class-based bundles?

Class-based bundles can hold non-String objects alongside Strings, useful for complex resources/configurations in some situations. However, translations are usually much easier to maintain in data files that localization translators can edit independently. Do not choose class-based bundles merely to avoid verifying project encoding/packaging.

### 8.3. Named modules (JPMS)

Since Java 9, named modules enforce encapsulation rules. `ResourceBundle.Control` does not work via the `Control` overload in named modules; `ResourceBundleProvider` is the proper mechanism for providing resources from modules, or using resource loading permitted across the module graph.

**This lesson's sample runs on the classpath/unnamed module.** When migrating to `module-info.java`, verify API overloads, visibility, providers, and resource access; never copy `Control` verbatim without adapting the architecture.

## 9. Fallback for parameterized messages

Display messages are not always plain strings; they can contain **numbers, dates, proper names, or plural forms**.

~~~properties
welcome=Hello, {0}!
items=You have {0,number,integer} items.
~~~

When formatting, pass the **right locale**:

~~~java
String pattern = bundle.getString("items");

MessageFormat fmt = new MessageFormat(pattern, selectedLocale);
String result = fmt.format(new Object[] {5});
~~~

This is an illustrative snippet given existing `bundle` and `selectedLocale`. `MessageFormat` uses the locale to select supported number/date formatting rules instead of accidentally falling back to the JVM's `Locale.getDefault()`.

### 9.1. Avoid passing user-formatted values directly as patterns

~~~java
// ANTI-PATTERN: untrusted input treated as a format pattern.
MessageFormat fmt = new MessageFormat(userInput, selectedLocale);
~~~

This poses logic/syntax and untrusted-content risks. Patterns must come from the **controlled resource set**, while user input is passed strictly as arguments. When rendering HTML, still apply **context-aware escaping**, as `MessageFormat` is not an HTML sanitizer.

### 9.2. Plurals/gender and context cannot always be solved with a single key

Languages differ in plural and grammatical rules. Do not hardcode concatenation like:

~~~text
"You have " + count + " items"
~~~

and merely swap two English words. Standard `MessageFormat` offers `ChoiceFormat` and basic formats, which does not replace full CLDR plural/gender/context rules in a complex multilingual product. For rich localization requirements, consider modern i18n frameworks/engines such as ICU4J or an appropriate message catalog system, and **test every locale**.

### 9.3. Fallback must preserve the same argument contract

If `Messages_fr` lacks a key and uses the pattern from ROOT, the caller must still pass the exact expected argument count/types. A translation with swapped `{0}`/`{1}` placeholders can silently produce wrong messages.

In CI, validate:
- All required keys exist in the canonical source.
- Placeholder IDs and parameter types match across locales.
- Valid `MessageFormat` syntax.
- No data loss or ambiguity when formatting numbers/units.
- Edge cases tested: 0, 1, many, negative numbers, and long names.

## 10. UI locale differs from data-formatting locale

A user may want an **English UI**, **prices displayed in VND**, **Vietnamese number formatting**, and **timezone `Asia/Ho_Chi_Minh`**. These are related preferences, yet **not identical**.

### 10.1. Number and currency formatting

~~~java
Locale uiLocale = Locale.ENGLISH;
Locale numberLocale = Locale.forLanguageTag("vi-VN");

NumberFormat number = NumberFormat.getNumberInstance(numberLocale);
NumberFormat price = NumberFormat.getCurrencyInstance(numberLocale);

price.setCurrency(Currency.getInstance("VND"));
~~~

This is **illustrative code** requiring imports `NumberFormat`, `Currency`, and `Locale`. `uiLocale` selects the bundle; `numberLocale` formats values. Never guess an order's currency solely from a locale; currency must come from **transaction pricing data**. If a user in Canada pays in USD, `Locale.CANADA` does not turn the transaction currency into CAD.

**Do not hardcode `NumberFormat` output strings across all JDKs:** symbols, spacing, grouping separators, and CLDR locale data can vary across runtimes/providers. Assert semantics (values, currency, intended rules), and only snapshot exact strings in controlled environments.

### 10.2. Date and time formatting

~~~java
Locale displayLocale = Locale.forLanguageTag("fr-CA");

DateTimeFormatter formatter =
    DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM)
                     .withLocale(displayLocale);

String dateText = formatter.format(LocalDate.of(2026, 11, 6));
~~~

This is an **illustrative snippet** requiring imports `java.time.LocalDate`, `DateTimeFormatter`, and `FormatStyle`. Formatting follows the locale; do not use UI language to guess an `Instant`'s timezone. When displaying time from an `Instant`, use a user/application `ZoneId`:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime local = instant.atZone(zone);
~~~

`instant` is an existing value. **Language (`Locale`), time zone (`ZoneId`), and currency (`Currency`) are three independent axes.** If business logic falls back in language from `fr-CA` to `fr`, do not automatically change the user's timezone or currency.

### 10.3. Collation and search depend on more than translations

`Collator` provides locale-sensitive string comparison/sorting, yet search normalization, diacritics, text indexing, and database full-text search often follow their own rules. Do not overlook case folding or diacritic differences just because the UI picked a fallback bundle.

## 11. Fallback when critical keys lack translations

Not all missing keys should be treated identically:

| Key type | Example | Policy worth considering |
| --- | --- | --- |
| Secondary label | Rare tooltip | May fall back to ROOT and record a metric |
| Primary button | `checkout.confirm` | QA-approved fallback, never a misleading label |
| Auth error | `auth.invalidCredentials` | Do not leak sensitive data; verify localized wording |
| Legal content | `terms.regionPolicy` | May require exact region/version; never fall back blindly |
| OTP email | `mail.otp` | Safe wording, accurate placeholders and instructions |
| Invoice description | `billing.taxExplanation` | Requires market/tax rules, not just shared language |
| Machine error code | `error.code` | Keep error code stable; translate only display text |

### 11.1. Fail-open vs. fail-closed strategies

- **Fail open on translations:** still show default-language text so the user can proceed, accompanied by fallback logging/metrics.
- **Fail closed:** do not display or allow the business action unless an approved translation exists, especially for legal, consent, or safety flows.
- **Partial fallback:** only certain keys fall back automatically, while mandatory keys must be complete.

Choose the strategy based on **business risk**. A multinational banking app should not pull another country's legal terms merely because the language tags share a language subtag.

### 11.2. Do not expose internal key names to end users unintentionally

When a translation is missing:

~~~text
error.payment.limitExceeded
~~~

is a convenient identifier for developers, not necessarily a valid message for users. If keys are used as a last-resort fallback in development, separate dev/prod behavior with alerts/telemetry. Production can choose a safe message, an appropriate error page, or return an unsupported status per policy.

### 11.3. Do not mask missing translations until release

`ResourceBundle`'s parent chain lets the app keep rendering, yet some keys may silently fall back to ROOT without the translation team noticing. At build/test time, compare **each file's raw keys** against the canonical catalog, tracking:
- Key completion rate per locale.
- Missing or extra keys.
- Placeholder/ICU pattern mismatches.
- Blank values, escaping errors, encoding issues.
- Locales with policy updates requiring re-approval.
- Legal content requiring region-specific versions.

**Calling `containsKey` on a bundle with parents is not a raw-key coverage check**; worth repeating because it is a common QA bug.

## 12. ResourceBundle caching and reloading

`ResourceBundle.getBundle` has built-in **caching**. Reloading the same base name/locale can return a cached resource; this reduces I/O and parsing, but requires planning if the service updates translations at runtime.

### 12.1. Deploying new resource files does not guarantee live reload

If a process is running and bundles are already cached, replacing an underlying `.properties` file will not make every request see the new content immediately. `ResourceBundle.clearCache()` (and classloader overloads) exists, and `Control` offers TTL/`needsReload` mechanisms where supported. However, **clearing the application-wide cache on every request** introduces unnecessary overhead and contention.

Modern services typically follow one of two strategies:
1. Package translations with each release and deploy/restart through the release pipeline.
2. Use a message catalog/config service with designed cache TTL/versioning and invalidation.

### 12.2. Thread safety and locale variables

`ResourceBundle` is designed to be used across multiple threads in normal scenarios, yet **never share a mutable `currentLocale` field** on a singleton service across all users. Each request should carry its chosen locale as immutable input data and cache bundles by locale if appropriate.

`MessageFormat` is mutable and **not thread-safe by default when multiple threads format using a single shared instance**. If sharing patterns, construct `MessageFormat` per request or synchronize/manage instances properly; do not confuse `ResourceBundle`'s thread safety with the safety of every related formatter.

### 12.3. Make the selected locale observable

Systems should emit sensible traces/logs:

~~~text
requested=fr-CA
selected=fr
bundle=fr
fallbackKey=status (ROOT)
policyVersion=ui-locales-v3
~~~

This is an **illustrative log format**. Do not log `Accept-Language`, user IDs, or sensitive data unboundedly; record necessary metadata per policy. Fallback metrics by locale/key help localization teams catch behavior shifts after releases.

**With named modules**, caching/provider mechanisms and `Control` availability must be designed around module APIs rather than copying classpath code verbatim.

## 13. HTTP caching and SEO with language selection

If a server returns HTML based on `Accept-Language`, a reverse proxy/CDN may cache the first response and serve the wrong language to subsequent users if the cache key does not distinguish languages.

**Design options:**

- For pages selecting locale via request headers, consider `Vary: Accept-Language` per HTTP caching policy. Note that many header combinations can fragment caches.
- For apps with locale-explicit URLs like `/vi/...`, `/en/...`, route-based caching is much more predictable.
- Set `Content-Language` appropriately when the response has a well-defined language.
- For public multilingual pages, use appropriate canonical/`hreflang` tags and route policies rather than swapping page text under a single URL/cache entry.
- If language is stored in an account/cookie, caching must account for **user-specific data** and prevent leaking personal responses.

**Never let locale fallback cause cross-user data leakage.** Even though language is display metadata, accidentally caching a previous user's personal information has consequences far beyond translation issues.

## 14. Application-specific script and locale choices

### 14.1. Chinese: zh-Hans and zh-Hant

For the two main scripts, an app can maintain separate `zh_Hans` and `zh_Hant` bundles. Someone choosing `zh-Hant-HK` can fall back to `zh-Hant`; falling back to `zh-Hans`, however, is not necessarily appropriate. If no suitable version exists, use the default language or prompt the user per policy rather than serving text that is hard to read.

### 14.2. Portuguese: pt-BR and pt-PT

An e-commerce app may launch `pt-BR` first and add `pt-PT` later. Do not assume tax, payment, or return-policy notices can automatically use the other country's copy. You might fall back UI labels while separating legal copy.

### 14.3. A generic locale may suffice for some screens

If a product's Vietnamese content does not yet distinguish `vi-VN` and `vi`, a single `Messages_vi` bundle can serve `vi-VN` requests. There is no need to duplicate files for every language-region combination when the content is identical.

### 14.4. Preserve text direction and accessibility

A locale using a right-to-left script like `ar`/`he` may require layout direction, bidi isolation, fonts, keyboard accessibility, and proper formatting. Falling back to English text does not automatically fix RTL layout or name/date/unit formatting. Localization must test the **entire user experience**, not just string content.

## 15. Common mistakes in fallback design

### Mistake 1 — Using Locale.getDefault() as the user locale

A server hosts many users inside one JVM. The default locale belongs to the process, not each user. Select an explicit locale on the request/session and pass it down to services.

### Mistake 2 — Calling Locale.setDefault per request

It is global state; requests can interfere with each other. Only use it temporarily in an isolated single-process test (restored in `finally`), never as a policy in a multithreaded app.

### Mistake 3 — Assuming ResourceBundle always goes to ROOT before JVM default

The default strategy can try the **JVM default locale** before returning the base bundle when no match exists for the requested locale. If a different policy is desired, negotiate explicitly and use `Control` where valid or an appropriate provider.

### Mistake 4 — Thinking getNoFallbackControl means "no fallback at all"

It only blocks fallback **to the JVM default**; candidate locales and ROOT still apply. If you want to reject all region/key fallbacks, implement your own policy and validation/resources.

### Mistake 5 — Using Control inside a named module

In Java 9+, `ResourceBundle.Control` overloads are restricted in named modules and can throw `UnsupportedOperationException`. Use supported provider/module mechanisms instead of copying classpath code.

### Mistake 6 — Using containsKey to conclude a translation file is complete

`containsKey` walks the parent chain. It does not prove the key was translated in the current locale; compare raw resources during the build step.

### Mistake 7 — Using getLocale to conclude every key came from that same language

`getLocale()` reports the **selected bundle**, not which parent resource supplied each individual key. A page can mix `fr` and ROOT.

### Mistake 8 — Choosing supported locales from getAvailableLocales instead of app translations

The JDK knowing many locales for formatting does not mean the product has message bundles. Use the product's supported list.

### Mistake 9 — Guessing cross-script/cross-region fallbacks without product sign-off

`zh-Hans` and `zh-Hant` have different scripts; some `fr-CA` and `fr-FR` content differs legally. Policies must be driven by product needs.

### Mistake 10 — Treating Locale.ROOT as an alias for en

ROOT is the empty locale; the base bundle's actual language is determined by app content. If using English as root, document that as explicit policy.

### Mistake 11 — Forgetting to set the locale on MessageFormat

`MessageFormat.format(pattern,args)` is convenient, yet can rely on the default locale while formatting. On a server, construct `new MessageFormat(pattern, selectedLocale)` for consistency with the user.

### Mistake 12 — Sharing one mutable MessageFormat instance across threads

`MessageFormat` is not thread-safe by default. Create instances per request or manage concurrency safely.

### Mistake 13 — Using the default locale to determine currency and timezone as well

UI language does not identify transaction currency or the user's `ZoneId`. Separate display locale, money currency, and calendar/timezone by domain.

### Mistake 14 — Ignoring CLDR/JDK locale data updates

Punctuation, number/date formats can change when upgrading JDK/CLDR. Write semantic tests or control the environment when exact text snapshots genuinely matter.

### Mistake 15 — Saving UTF-8 Vietnamese .properties and running on Java 8 defaults

Java 8 reads property resource bundles as ISO-8859-1, unlike Java 9+ defaulting to UTF-8. Use escapes or a suitable loader when Java 8 support is required; on modern JDKs verify proper UTF-8 files.

### Mistake 16 — Catching MissingResourceException and always returning the raw key name

Users may see an opaque technical identifier. In production, provide a clear fallback message/telemetry and test that required keys are never missing.

### Mistake 17 — Failing to validate placeholders on fallback

A translation might omit `{0}` or swap arguments, breaking meaning. QA `MessageFormat`/ICU patterns per locale.

### Mistake 18 — Caching responses without varying by language

When using `Accept-Language`/cookies behind a shared CDN cache, users can see the wrong language or another user's data. Design appropriate `Vary`/cache keys and privacy boundaries.

### Mistake 19 — Thinking Locale.forLanguageTag validates supported languages

A `Locale` object does not prove the app has resources. Validate against the allowlist and apply policy.

### Mistake 20 — Assuming missing legal translations can fall back like UI buttons

Legal and consent text may require region-approved translations; never pull another country's legal text merely due to shared language.

### Mistake 21 — Not bounding the Accept-Language header

Requests can be oversized or malformed; enforce resource limits and an exception policy instead of unbounded parsing. Never concatenate headers directly into resource class names/paths.

### Mistake 22 — Using translation language as an access-control signal

Locale is a display preference; it is not a role, tenant authorization, data residency, or legal license. Those conditions require independent policy data.

## 16. Designing unit tests for fallback policies

| Scenario | Input/fixture | What must be guaranteed |
| --- | --- | --- |
| Exact supported locale | `en-GB` | Selects `en-GB` and regional bundle if present |
| Region without bundle | `fr-CA`, `fr` exists | Selects `fr` per policy, does not pick an unrelated language |
| Unsupported locale | `de-DE`, app default `en` | Selects `en` per policy |
| Missing header | null/blank | Selects application default |
| Malformed header | `fr;q=oops` | Does not crash; app fallback |
| q-weighted preferences | `fr-CA, en-US;q=0.8` | Respects priority policy |
| Key missing in child | `status` absent in `fr`, present in ROOT | Returns ROOT value, logs fallback if needed |
| Key missing in all bundles | `unknown-key` | Handles `MissingResourceException` per policy |
| Different JVM default | JVM `fr`, requested `de-DE` | Does not distort application policy |
| Different scripts | `zh-Hant` and `zh-Hans` | Never swaps without verification |
| Currency/timezone | UI `en`, VND, `Asia/Ho_Chi_Minh` | Does not infer currency/zone from UI |
| Missing legal text | Mandatory-type key | Fails closed / marks unavailable per policy |
| Named module | module-info and ResourceBundle provider | Does not use forbidden Control overload |
| UTF-8 source on JDK8 | `.properties` with Vietnamese diacritics | Compiles/loads with proper encoding |
| Hot reload translations | Multiple requests + cache | Clear versioning/invalidation strategy |
| HTTP cache | Requests with different Accept-Language | Does not serve wrong translation/user data |

### 16.1. Tests must not rely on machine state as expected output

A test that only passes on a laptop with an English JVM default may pass by accident because implicit fallback matches policy. To test rigorously, also run under at least one other JVM default, **without mutating `Locale.setDefault` concurrently across parallel tests** unless process-isolated.

You can pass locales explicitly or run isolated JVM test processes with controlled locale configuration. The demo performed its mutation inside `try/finally` in a standalone process to guarantee stable stdout.

### 16.2. Test both the selected locale and actual content

`assert selectedLocale == Locale.FRENCH` does not prove `bundle.getString("key")` is actually in French; the key might reside in ROOT. Test both layers:
1. Negotiation picks the right locale.
2. The catalog has the right keys/translations and valid fallback per product spec.

When translation quality matters, test translations directly from resource files/source of truth, not solely via inherited `containsKey`.

## 17. Production deployment checklist

- [ ] Is the product's supported locale list managed and tested independently of JDK available locales?
- [ ] Is the priority order across account, request override, browser, tenant, and app default clearly defined?
- [ ] Is `Accept-Language` parsed with weights, length limits, and error handling?
- [ ] Are `Locale.lookup/filter` used appropriately with `null` handling?
- [ ] Is the **app-selected locale** distinguished from the **actually loaded bundle locale**?
- [ ] Is the region → language/script → ROOT order and its special cases understood?
- [ ] Is implicit fallback to the JVM default prevented when deterministic policy is required?
- [ ] If using `ResourceBundle.Control`, does the app run on an unnamed module/classpath as required?
- [ ] If using named modules, have `ResourceBundleProvider` and encapsulation been verified?
- [ ] Have misuses of `getLocale` and `containsKey` to infer per-key origins been avoided?
- [ ] Does the base/ROOT bundle have all mandatory keys, and have language bundles undergone coverage QA?
- [ ] Is there a clear policy for missing keys: fallback, telemetry, unavailable, or fail closed?
- [ ] Do legal, security, and payment texts have region/version-specific fallback rules?
- [ ] Are `MessageFormat`/ICU placeholders compatible across locales?
- [ ] Is locale passed explicitly to `MessageFormat` without unsafe sharing of mutable formatters?
- [ ] Is UI locale separated from `NumberFormat`, `Currency`, `ZoneId`, and domain data?
- [ ] Do `.properties` resources match the target JDK encoding (Java 8 vs JDK 9+)?
- [ ] If hot-reloading, is cache TTL/invalidation defined instead of assuming new files load automatically?
- [ ] Does telemetry distinguish requested, negotiated, bundle, and key-level fallback?
- [ ] Are different scripts, RTL, long strings, number/date formats, and fonts tested?
- [ ] Do language-dependent HTTP responses have proper cache keys/`Vary`/`Content-Language`?
- [ ] Have uses of locale/headers as authorization or data-residency signals been avoided?
- [ ] Are integration tests run upon JDK/CLDR upgrades and translation updates?

**Conclusion:** Fallback is not a single global on/off switch. Applications need to **select a locale by clear policy** (against a supported list), then use `ResourceBundle` to resolve resources along language/script/region specificity and the parent chain, **controlling JVM-default fallback** whenever it conflicts with requirements. Missing translation keys, legal copy, number/date formatting, currency/timezone, and HTTP caching each require dedicated policies. `Locale.lookup`, `Locale.LanguageRange`, and `ResourceBundle` remain current Java APIs; what determines quality is application rules, translation quality, and thorough testing across all fallback layers.

## Official documentation and standards

- [Oracle Java SE 26 — Locale: BCP 47, RFC 4647 lookup/filter, language tags](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html)
- [Oracle Java SE 26 — Locale.LanguageRange: parse weighted language preferences](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.LanguageRange.html)
- [Oracle Java SE 26 — ResourceBundle: candidate locales, parent chain, default fallback, cache, getLocale](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html)
- [Oracle Java SE 26 — ResourceBundle.Control: getNoFallbackControl and named module restrictions](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.Control.html)
- [Oracle Java SE 26 — ListResourceBundle: bundle classes for standalone examples](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ListResourceBundle.html)
- [Oracle Java SE 26 — MessageFormat and parameter formatting rules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/MessageFormat.html)
- [Oracle Java SE 26 — PropertyResourceBundle: Unicode/UTF-8 and encoding](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/PropertyResourceBundle.html)
- [Oracle — Internationalization Enhancements in JDK 9: UTF-8 default for property bundles](https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-9.htm)
- [Oracle Java SE 26 — ResourceBundleProvider for named modules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ResourceBundleProvider.html)
- [RFC 4647 — Matching of Language Tags](https://www.rfc-editor.org/rfc/rfc4647)
- [MDN — Accept-Language header, q weights, and HTTP content negotiation](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Accept-Language)
