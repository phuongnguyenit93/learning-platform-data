# Fallback and Default Locale Selection with ResourceBundle in Java

## 1. The Problem: Requesting a Language with Incomplete Resources

`java.util.ResourceBundle` is the current Java SE API for selecting messages and resources by `Locale`. An application can store greetings, button labels, validation errors, or interactive content across multiple bundles belonging to the same **family**. When a user selects `fr-CA`, the application should display Canadian French resources if available; untranslated keys can fall back to the general French bundle and then to the root bundle.

But what happens when there is **no German bundle at all** for a `de-DE` request and the JVM is using default locale `en-US`? Under standard lookup rules, `ResourceBundle` may **select the English bundle** before falling back to the root bundle. This is a completely different fallback from **a missing key** inside an already selected French bundle.

To avoid confusion, this lesson separates four concepts:

- **Target/requested locale:** the `Locale` passed by code to `ResourceBundle.getBundle(baseName, locale)`, e.g., `Locale.CANADA_FRENCH`.
- **JVM default locale:** the value of `Locale.getDefault()`, typically obtained by the JVM from the environment at startup; `getBundle(baseName)` uses this value when no `Locale` argument is provided.
- **Selected/actual bundle locale:** the actual locale of the resolved bundle; inspected via `bundle.getLocale()`. It **can differ from both requested and default**.
- **Parent bundle chain:** the chain of bundles used **to look up a key** missing in the selected bundle; e.g., `Messages_fr_CA → Messages_fr → Messages`.

Two important types of fallback are not the same:

1. **Fallback when *selecting* a bundle:** searches names matching the target locale; if no localized bundle exists, it may search the JVM default locale, and finally use the root bundle.
2. **Fallback when *looking up a key*:** once a bundle is selected, `getString(key)` searches that bundle and its **parents**; it **does not jump to the JVM default locale** merely because a key does not exist in the selected branch.

The goal of a multilingual application is deliberate target locale selection, a clear baseline root bundle, and predictable behavior along both fallback paths.

## 2. Key APIs

| API | Role |
| --- | --- |
| `Locale.getDefault()` | Retrieves the JVM-wide default locale |
| `Locale.setDefault(locale)` | Changes the JVM-wide default locale; should be avoided in multi-user servers |
| `Locale.forLanguageTag("fr-CA")` | Creates a locale from a BCP 47 tag |
| `ResourceBundle.getBundle(baseName)` | Looks up a family using the current default locale |
| `ResourceBundle.getBundle(baseName, locale)` | Looks up a family using the caller-chosen target locale |
| `ResourceBundle.getBundle(baseName, locale, loader)` | Looks up using a specified class loader when visibility management is needed |
| `ResourceBundle.getBundle(baseName, locale, module)` | Looks up a bundle on behalf of a specified module in JPMS |
| `ResourceBundle.getBundle(baseName, locale, control)` | Controls bundle selection on **classpath/unnamed module** |
| `ResourceBundle.Control.getNoFallbackControl(formats)` | Prevents fallback to the default locale without omitting parent/root bundles |
| `ResourceBundle.getLocale()` | Reports **the locale of the actually selected bundle** |
| `ResourceBundle.getString(key)` | Retrieves a string by searching the bundle and its parent chain |
| `ResourceBundle.containsKey(key)` | Checks whether a key can be found in the bundle or its parents |
| `ResourceBundle.keySet()` | Set of all retrievable keys, including inherited keys |

All runnable examples below use **Java 17+** and APIs that still exist in modern Java SE. `ResourceBundle`, `Locale`, `PropertyResourceBundle`, and `ResourceBundle.Control` all belong to module `java.base`; no external library dependencies are required to run classpath examples.

**Package note:** `java.util.ResourceBundle` handles bundle selection; `java.util.Locale` represents locale identifiers; `java.text.MessageFormat` or `NumberFormat` solves other **formatting** problems and does not replace bundle selection.

## 3. What Files Belong to a Family?

Example family `Messages` on the classpath:

~~~text
bundle-demo/
├── BundleFallbackDemo.java
├── Messages.properties
├── Messages_en.properties
├── Messages_fr.properties
└── Messages_fr_CA.properties
~~~

These files share the **base name** `Messages`; the suffixes indicate the locales that have translations:

| File | Bundle Locale | Purpose |
| --- | --- | --- |
| `Messages.properties` | `Locale.ROOT` | Root bundle, shared/baseline resources |
| `Messages_en.properties` | `en` | English translation |
| `Messages_fr.properties` | `fr` | French translation |
| `Messages_fr_CA.properties` | `fr-CA` | Canadian French translation |
| `Messages_de.properties` | Absent in demo | Used to test fallback away from German |
| `Messages_en_US.properties` | Absent in demo | Demonstrates `en-US` selecting parent `en` |

For a bundle in package `com.example.i18n`, the base name is `com.example.i18n.Messages` and files typically reside on the classpath at `com/example/i18n/Messages*.properties`. A bundle name **is not a filename with the `.properties` extension**; `getBundle(...)` takes the family name.

There is no requirement to create files for every language/country. In practice, you should have a root bundle containing **all default keys** and add locale-specific files containing only translations that differ from the baseline. This pattern reduces duplication, though the policy on which language serves as the baseline must be explicit.

In modern Java, `PropertyResourceBundle` files are read as UTF-8 by default (with encoding compatibility behavior described in the Javadoc). Examples use ASCII values so output can be tested consistently. When storing accented Vietnamese or French translations, use UTF-8 files and verify the build toolchain does not alter encoding.

## 4. First Mechanism: Finding a Bundle for the Target Locale

### 4.1. Candidate Locales for `fr-CA`

When calling:

~~~java
ResourceBundle bundle =
        ResourceBundle.getBundle("Messages", Locale.CANADA_FRENCH);
~~~

This is an **in-program snippet** importing `ResourceBundle` and `Locale`. For the demo family/locale set, typical candidates in order are:

~~~text
Messages_fr_CA
Messages_fr
Messages
~~~

These candidates correspond to:

~~~text
fr-CA -> fr -> root
~~~

If `Messages_fr_CA.properties` exists, it is selected as the **primary bundle**. `Messages_fr.properties` and `Messages.properties` may be linked as the **parent chain** to resolve missing keys.

If `Messages_fr_CA.properties` does not exist but `Messages_fr.properties` does, `getBundle(...)` selects `fr` and returns `bundle.getLocale()` corresponding to `fr`. The application does not need to modify the requested locale to reach the general language.

Candidate order is not always simply `language_country → language → root`. For locales with scripts, variants, or special locales, `ResourceBundle.Control.getCandidateLocales(...)` follows more detailed ordering rules, such as names with `language_script_country`. When checking complex cases like `zh-Hant-TW`, use the API and Javadoc rather than manually concatenating strings with a naive rule.

### 4.2. Finding the Root Bundle May Not End Bundle Selection

An easily overlooked detail: if no localized bundle exists for the target but `Messages.properties` exists, Java by default **may hold root as a fallback option** and then try localized bundles for the JVM default locale **before** deciding to use root.

Example:

~~~text
Target locale  = de-DE
JVM default    = en-US

Present: Messages.properties
Present: Messages_en.properties
Absent:  Messages_de_DE.properties
Absent:  Messages_de.properties
Absent:  Messages_en_US.properties
~~~

The default search path is equivalent to:

~~~text
Target pass:
  Messages_de_DE -> absent
  Messages_de    -> absent
  Messages       -> root found, held in reserve

Fallback pass to JVM default en-US:
  Messages_en_US -> absent
  Messages_en    -> found -> select en bundle
  Parent of en   -> Messages root

Result:
  bundle.getLocale() = en
~~~

Therefore, **`getBundle("Messages", Locale.GERMANY)` does not guarantee selecting root just because German files are missing**. If the JVM default is `en-US` and `Messages_en.properties` exists, English may be the selected bundle.

This makes sense for many desktop applications with a controlled default locale, but it can surprise multi-tenant servers when the host's default locale does not match each user's fallback language.

### 4.3. Once a Localized Bundle Is Found for the Target

If a `fr-CA` request finds `Messages_fr_CA` or at least `Messages_fr`, Java uses the target-matching branch and its parent chain. It **does not fall back to the default locale `en-US`** just because a few keys are missing in the `fr` branch.

This exact distinction explains why a `fr-CA` bundle can still lack the key `only_en` even though `Messages_en.properties` contains it. Key lookup is detailed in Section 5.

## 5. Second Mechanism: Looking Up Keys in the Parent Chain

Suppose the example files contain:

~~~properties
# Messages.properties
greeting=Base hello
shared=Base shared
~~~

~~~properties
# Messages_fr.properties
greeting=Bonjour
~~~

~~~properties
# Messages_fr_CA.properties
region=Quebec
~~~

When the program calls `getBundle("Messages", Locale.CANADA_FRENCH)`, the selected bundle is `fr-CA`. Subsequent calls draw from different sources:

| Call | Value | Retrieved From |
| --- | --- | --- |
| `bundle.getString("region")` | `Quebec` | `Messages_fr_CA` |
| `bundle.getString("greeting")` | `Bonjour` | `Messages_fr` (parent) |
| `bundle.getString("shared")` | `Base shared` | `Messages` (root parent) |

Per the Javadoc, `ResourceBundle.getObject(key)` (and `getString`) searches the current bundle; if the key is absent, it continues searching **parent bundles**. That is **per-key fallback**.

Now suppose `Messages_en.properties` has:

~~~properties
greeting=Hello
only_en=English only
~~~

`fr-CA` lacks `only_en`, `fr` lacks it, and root lacks it as well. Calling `frCa.getString("only_en")` throws **`MissingResourceException`**. Java **does not jump over to the `en` bundle** because `en` is not in the parent chain of `fr-CA`.

**Conclusion:** "I configured the default locale to English" does not mean "every missing French key will automatically fall back to English." To fall back **per key** to a specific language, you must design a baseline root bundle or an additional application lookup layer.

### 5.1. Root Bundle Is the Most Predictable Per-Key Fallback

If root contains every required key and each locale-specific file contains only its own translations, key lookup naturally traverses the parent chain:

~~~text
locale-specific value (if present)
     |
     v
language-level value (if present)
     |
     v
root/default text
~~~

Do not place required keys **only** in `Messages_en.properties` and expect a French application to find them when missing. If your product's standard fallback is English, a simple approach is to store the English baseline content directly in `Messages.properties`, or define and test a custom application fallback mechanism.

### 5.2. Checking Key Existence

`bundle.containsKey("greeting")` includes parent bundles, not just keys declared directly in the selected file. `bundle.keySet()` also includes keys from the parent chain.

Therefore, `containsKey(...)` **does not prove that a translation specific to this locale exists**. To audit translation coverage, read the source data directly or build a per-file translation checker; counting `keySet()` on a fallback-enabled bundle misrepresents localization completeness.

If you expect a key might not exist, handle `MissingResourceException` (or `containsKey`) explicitly; do not broadly catch `RuntimeException` and silently return an empty string.

## 6. JVM Default Locale: Where It Comes From and When It Is Used

### 6.1. `Locale.getDefault()` Differs from an Explicit Target Locale

Java provides:

~~~java
Locale defaultLocale = Locale.getDefault();
ResourceBundle automatic = ResourceBundle.getBundle("Messages");
~~~

`getBundle(baseName)` is equivalent to requesting the family with the **JVM's current default locale**, logically `ResourceBundle.getBundle(baseName, Locale.getDefault())` in the corresponding caller module. The default locale is typically determined from OS/environment settings when the JVM starts, and can be changed by code calling `Locale.setDefault(...)`.

On the other hand:

~~~java
Locale preferred = Locale.forLanguageTag("fr-CA");
ResourceBundle explicit = ResourceBundle.getBundle("Messages", preferred);
~~~

passes the caller's preference directly. **However**, if this preference has no localized bundle, Java by default **can still fall back to the JVM default locale**; passing a target locale does not disable default fallback.

**Recommendation:** In multi-user backends, do not rely on `Locale.getDefault()` to determine the UI language for every user. Choose a `Locale` per request/session/user before calling `getBundle(...)`, and explicitly define the policy when that language has no bundle.

### 6.2. Do Not Use `Locale.setDefault(...)` to Switch Language per Request

`Locale.setDefault(locale)` **mutates global state across the JVM**, which can affect other threads and libraries. If two concurrent requests call `setDefault(fr)` and `setDefault(en)`, content may get mixed up or formatting may change unexpectedly.

The lesson's example uses `setDefault(Locale.US)` **only to make test output independent of machine settings**. The program saves the original default and restores it in `finally`; it is a simple runnable example, **not a code pattern for a production web service**. In real applications, define the default product policy via configuration and pass locales explicitly; avoid mutating global state in request handlers.

### 6.3. `DISPLAY` and `FORMAT` Locales Are Not the Same Selection

Java supports `Locale.Category.DISPLAY` (for UI display strings) and `Locale.Category.FORMAT` (dates, numbers, currencies, etc.). You can call `Locale.getDefault(Locale.Category.DISPLAY)` or `Locale.getDefault(Locale.Category.FORMAT)` when designing an i18n application that separates the two concerns.

**However, `ResourceBundle.getBundle(baseName)` is documented to use `Locale.getDefault()`**, and does not automatically infer all UI policies from another category. If a product wants UI text to use the DISPLAY preference, **retrieve or configure that locale and pass it explicitly** to `getBundle(baseName, locale)`.

For example, menus might use French while currency amounts are formatted for `en-US`. `ResourceBundle` selects message text; `NumberFormat`/`DateTimeFormatter` formats data according to the separately supplied locale.

## 7. Complete Java 17+ Example: Bundle Selection, Default Fallback, and Parent Key Lookup

This example includes **one Java file and four `.properties` files**, requiring no Maven/Gradle or external libraries. It demonstrates precisely:

1. The JVM default is temporarily set to `en-US` so test results are deterministic.
2. Requesting `fr-CA` selects `fr-CA`; key `region` comes from `fr-CA`, `greeting` from `fr`, and `shared` from root.
3. Key `only_en`, present only in English, **remains missing** in the `fr-CA` branch.
4. Requesting `fr-FR` selects bundle `fr` when `fr-FR` is absent.
5. Requesting `de-DE` selects English `en` due to **default-locale fallback**.
6. With `ResourceBundle.Control.getNoFallbackControl(...)`, requesting `de-DE` uses root instead of `en`.
7. `getBundle(BASE)` without a locale uses the default `en-US`, actually selecting bundle `en`.
8. Retrieving the candidate locale list for `fr-CA`.

The example runs in the **classpath/unnamed module** to use the `ResourceBundle.Control` overload. Differences with named modules are explained in Section 9.

### 7.1. Create the Exact File Structure

~~~text
bundle-demo/
├── BundleFallbackDemo.java
├── Messages.properties
├── Messages_en.properties
├── Messages_fr.properties
└── Messages_fr_CA.properties
~~~

**`Messages.properties`:**

~~~properties
greeting=Base hello
shared=Base shared
~~~

**`Messages_en.properties`:**

~~~properties
greeting=Hello
only_en=English only
~~~

**`Messages_fr.properties`:**

~~~properties
greeting=Bonjour
~~~

**`Messages_fr_CA.properties`:**

~~~properties
region=Quebec
~~~

**Do not create `Messages_de.properties`, `Messages_de_DE.properties`, `Messages_fr_FR.properties`, or `Messages_en_US.properties`** in the demo; intentionally omitting those files creates the fallback scenarios being tested.

### 7.2. Complete Java File: `BundleFallbackDemo.java`

~~~java
import java.util.List;
import java.util.Locale;
import java.util.MissingResourceException;
import java.util.ResourceBundle;
import java.util.stream.Collectors;

public class BundleFallbackDemo {
    private static final String BASE = "Messages";

    private static String label(Locale locale) {
        return Locale.ROOT.equals(locale)
                ? "root" : locale.toLanguageTag();
    }

    private static String optional(ResourceBundle bundle, String key) {
        try {
            return bundle.getString(key);
        } catch (MissingResourceException e) {
            return "<missing>";
        }
    }

    public static void main(String[] args) {
        Locale previous = Locale.getDefault();
        try {
            Locale.setDefault(Locale.US);
            System.out.println("Default: " + label(Locale.getDefault()));

            ResourceBundle frCa = ResourceBundle.getBundle(
                    BASE, Locale.CANADA_FRENCH);
            System.out.println("fr-CA selected: " + label(frCa.getLocale()));
            System.out.println("fr-CA region: " + frCa.getString("region"));
            System.out.println("fr-CA greeting: " + frCa.getString("greeting"));
            System.out.println("fr-CA shared: " + frCa.getString("shared"));
            System.out.println("fr-CA only_en: " + optional(frCa, "only_en"));

            ResourceBundle frFr = ResourceBundle.getBundle(BASE, Locale.FRANCE);
            System.out.println("fr-FR selected: " + label(frFr.getLocale()));

            ResourceBundle deDe = ResourceBundle.getBundle(BASE, Locale.GERMANY);
            System.out.println("de-DE selected: " + label(deDe.getLocale()));
            System.out.println("de-DE greeting: " + deDe.getString("greeting"));

            ResourceBundle.Control noFallback =
                    ResourceBundle.Control.getNoFallbackControl(
                            ResourceBundle.Control.FORMAT_PROPERTIES);
            ResourceBundle strict = ResourceBundle.getBundle(
                    BASE, Locale.GERMANY, noFallback);
            System.out.println("de-DE no fallback selected: "
                    + label(strict.getLocale()));
            System.out.println("de-DE no fallback greeting: "
                    + strict.getString("greeting"));

            ResourceBundle automatic = ResourceBundle.getBundle(BASE);
            System.out.println("No locale selected: "
                    + label(automatic.getLocale()));

            List<String> candidates =
                    ResourceBundle.Control.getControl(
                            ResourceBundle.Control.FORMAT_PROPERTIES)
                    .getCandidateLocales(BASE, Locale.CANADA_FRENCH)
                    .stream().map(BundleFallbackDemo::label)
                    .collect(Collectors.toList());
            System.out.println("fr-CA candidates: " + candidates);
        } finally {
            Locale.setDefault(previous);
        }
    }
}
~~~

**Explanation of non-obvious parts:**

- `label(Locale.ROOT)` returns the string `root` for readability. `Locale.ROOT.toLanguageTag()` may display differently from "root" in the console, so the code handles it explicitly.
- `optional(...)` catches specifically `MissingResourceException` for **an intentionally nonexistent key** and maps it to `<missing>` so the demo does not abort. This is an example-specific display policy, not a default behavior of `ResourceBundle`.
- `try/finally` restores the default locale at the end. This is only suitable for a single-process demo; a server must not mutate the default locale between requests.
- `ResourceBundle.Control.FORMAT_PROPERTIES` restricts lookup to `.properties` files in the no-fallback test branch. Default `getBundle(...)` calls can search class-based bundles before property bundles if both exist.
- `getCandidateLocales(...)` returns a list of `Locale`s; the code prints BCP 47 tags to illustrate the order.
- Example values are all ASCII to avoid encoding/console differences when copying and running, though `ResourceBundle` supports Unicode.

### 7.3. Compile and Run Commands

Open a terminal in the `bundle-demo` directory containing all five files:

~~~sh
javac --release 17 BundleFallbackDemo.java
java BundleFallbackDemo
~~~

Do not add a `package` declaration to the Java class in this example; the `.properties` files and `BundleFallbackDemo.class` sit together on the **current classpath** when run from that directory. If running from another directory, specify `-cp` so both class and resource files are on the classpath.

**Exact stdout** (compiled with `javac --release 17` and run on JDK 24):

~~~text
Default: en-US
fr-CA selected: fr-CA
fr-CA region: Quebec
fr-CA greeting: Bonjour
fr-CA shared: Base shared
fr-CA only_en: <missing>
fr-FR selected: fr
de-DE selected: en
de-DE greeting: Hello
de-DE no fallback selected: root
de-DE no fallback greeting: Base hello
No locale selected: en
fr-CA candidates: [fr-CA, fr, root]
~~~

The output is reproducible with the **exact** source files listed and a compatible Java 17+ environment. It does not depend on the prior default locale because `main` temporarily sets `Locale.US` and restores it afterward.

### 7.4. Reading the Results Across Three Scenarios

**Scenario A — target has a localized bundle:** `fr-CA` selects `Messages_fr_CA`. `getLocale()` returns `fr-CA`. Key `greeting`, absent in Canada, resolves to `Messages_fr`; key `shared` continues to root; key `only_en` remains missing because `Messages_en` is not on the `fr-CA` branch.

**Scenario B — target lacks regional bundle but has language bundle:** `fr-FR` lacks `Messages_fr_FR`, but `Messages_fr` exists, so the selected locale is `fr` instead of `fr-FR`. This is fallback **within the target's candidate chain**, not switching to the JVM default.

**Scenario C — no localized bundle exists for the target:** `de-DE` has neither `de-DE` nor `de`, while the JVM default is `en-US` and `Messages_en` exists. The default lookup picks `en`, whereas using `getNoFallbackControl(FORMAT_PROPERTIES)` skips searching the `en-US` default and uses root `Messages.properties`.

## 8. `getNoFallbackControl`: Controlling Fallback to the JVM Default Locale

In many products, the desired fallback is:

~~~text
requested locale -> requested language -> root baseline
~~~

rather than:

~~~text
requested locale -> requested language -> JVM default language -> root
~~~

On the classpath/unnamed module, you can use `ResourceBundle.Control`:

~~~java
ResourceBundle.Control noFallback =
        ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);

ResourceBundle bundle = ResourceBundle.getBundle(
        "Messages", requestedLocale, noFallback);
~~~

This is a **snippet** with `requestedLocale` as a valid `Locale`, importing `java.util.ResourceBundle` and `java.util.Locale` in the method. `getNoFallbackControl(...)` creates a control whose `getFallbackLocale(...)` returns `null`, thereby **not trying the JVM's default language** when a localized bundle is missing for the request.

**It does not disable all fallback.** `getCandidateLocales(...)` can still try `fr-CA → fr → root`. Keys in the selected bundle can still come from the parent chain. The API name "NoFallback" refers to **falling back from the target locale to the JVM default locale**, not accepting only the exact `Messages_fr_CA` file.

`FORMAT_PROPERTIES` here restricts the control to property-based bundles; if an application has both `ListResourceBundle` classes and `.properties` files, restricting the format can change which bundle is selected. To support both in default order, see `ResourceBundle.Control.FORMAT_DEFAULT` in environments that allow Control. Do not arbitrarily switch formats when implementing application logic.

### 8.1. What If the Root Bundle Is Also Missing?

When no localized bundle matches the target, fallback to default is disabled, and root does not exist, `getBundle(...)` will **throw `MissingResourceException`**. That may be the right behavior for required configuration; do not catch it and silently print empty text.

For applications that must always display a message, having a root bundle with all essential keys is a sound choice. However, to prevent exposing untranslated content, some products choose to fail fast in tests/CI rather than accepting root unconditionally. Depending on policy, you can inspect `getLocale()` and block disallowed fallbacks.

### 8.2. Named Modules: Do Not Use the `Control` Overload Like the Classpath Demo

`ResourceBundle.getBundle(...)` overloads accepting `ResourceBundle.Control` throw **`UnsupportedOperationException` when called from a named module**. Therefore, **do not copy the no-fallback snippet above directly into a class inside a named module and expect it to work**.

In modern JPMS:

- Use `getBundle(baseName, locale)` in the caller module or `getBundle(baseName, locale, module)` when targeting a specific module.
- Organize resource bundles inside modules or via a **`ResourceBundleProvider`** service per the module contract.
- Resource encapsulation/visibility rules in modules can affect bundle lookup; check the `ResourceBundle` Javadoc on resource access and the module path.
- If the product requires a special fallback policy, implement it at the **application/service layer** or via an appropriate provider mechanism rather than relying on `Control` in a named module.

`ResourceBundle.Control` remains a current API for supported contexts like the classpath/unnamed module, not a "legacy API"—it simply has usage boundaries under JPMS.

## 9. Default Locale in Multi-User Applications: Deliberate Selection

### 9.1. Target Locale Should Come from User Preference/Session/Request

An explicit way to select a locale:

~~~java
Locale requested = Locale.forLanguageTag("vi-VN");
ResourceBundle messages = ResourceBundle.getBundle(
        "com.example.i18n.Messages", requested);
~~~

This is a **snippet**, assuming the `com.example.i18n.Messages` family is packaged on the application's classpath/module. In practice, preferences can come from account settings, user sessions, or validated request attributes.

If an application receives an HTTP `Accept-Language` header, it must **parse and choose a supported locale** per application policy before calling `getBundle(...)`. `ResourceBundle` is not an engine that automatically solves full HTTP content negotiation or infers which locales a product supports.

For example, a user wants `es-MX` while the product only supports `en` and `fr`. You can design the supported-locale resolution step to pick `en`, rather than passing `es-MX` directly and accidentally depending on differing JVM defaults across servers. Product choices should be explicitly tested and logged.

### 9.2. Establish a Fixed Product Fallback Convention

There are two common policy layers:

**Approach 1 — root baseline:** place vetted default content in `Messages.properties`. When a key is missing in a localized bundle, the parent chain resolves to root. To avoid falling back to the JVM default during bundle selection, use the no-fallback Control **only when the caller is in the unnamed module** or use an appropriate application mechanism in named modules.

**Approach 2 — explicit fallback policy:** when the target has no match, code selects a supported locale from a product-controlled priority list (e.g., `vi-VN → vi → en-US`), then loads the bundle for that selected target. Distinguish "no supported bundle" from "bundle exists but key is missing", and write unit tests for each branch.

Do not treat the server's `Locale.getDefault()` as an immutable product policy. Scaling out instances, running containers, or changing OS locales can cause the same request to render a different language if you rely on JVM global state.

### 9.3. When Is `getBundle(baseName)` Still Appropriate?

Single-user desktop applications, CLI tools following the environment's language, or jobs with an explicitly configured default locale can use `getBundle(baseName)` naturally. Just remember it **implicitly selects the JVM locale**, which is not always `Locale.ENGLISH`.

If the product needs logs/metrics for debugging, record all three:

~~~text
requestedLocale = fr-CA
defaultLocale   = en-US
selectedLocale  = fr-CA
~~~

and when default fallback occurs:

~~~text
requestedLocale = de-DE
defaultLocale   = en-US
selectedLocale  = en
~~~

These are **illustrative values from the demo**, not a mandatory logging format. This information is especially helpful when investigating why a user sees English when their request was German.

## 10. Selecting a Resource Bundle and Formatting Dates/Numbers Are Independent

Suppose a user wants a French UI while formatting currency in US dollars. You can obtain:

~~~java
ResourceBundle ui = ResourceBundle.getBundle(
        "Messages", Locale.CANADA_FRENCH);
NumberFormat amounts = NumberFormat.getCurrencyInstance(Locale.US);
~~~

This is a **snippet** in code having both `java.util.ResourceBundle` and `java.text.NumberFormat`, with `Messages*` files on the classpath. One side selects **templates/labels**, while the other formats **monetary amounts**. Do not assume `ui.getLocale()` automatically changes `NumberFormat`'s default locale.

Similarly, if a message contains parameters, `String.format(...)` or `MessageFormat` should receive an **explicit** locale whenever the output affects number/date formatting. `ResourceBundle` does not automatically localize every argument just because it selected a French translation.

A data note: if you want to format numbers/dates using a locale different from the UI language, pass two separate locales intentionally. This prevents language translations from being implicitly tied to a currency format.

## 11. Handling `MissingResourceException` Properly

Two errors are often mislabeled as "fallback isn't working":

1. **Bundle family not found:** wrong base name, resources missing from classpath/module path, or no matching candidate/root exists. `getBundle(...)` may throw `MissingResourceException` immediately on load.
2. **Bundle found, but key missing across the entire parent chain:** `bundle.getString(key)` or `getObject(key)` throws `MissingResourceException` for that key.

To debug, separate the stages clearly:

~~~java
try {
    ResourceBundle b = ResourceBundle.getBundle("Messages", requested);
    String label = b.getString("greeting");
} catch (MissingResourceException e) {
    // Classify/log the error and handle according to product policy.
}
~~~

This is a **snippet** with `requested` as a valid `Locale`, not a standalone program. If the application needs to display a fallback placeholder, generate the placeholder only at the appropriate UI layer. Do not catch all `Exception`s and silently return a default: missing-key errors usually indicate **translation quality or resource packaging defects**.

**Checking `containsKey(...)` also does not distinguish direct keys from inherited keys.** If product policy mandates 100% key coverage per locale with no fallback, tests should inspect the raw resource files directly for completeness rather than merely calling `bundle.containsKey(key)`.

### 11.1. `getLocale()` Detects Bundle-Selection Fallback, Not Per-Key Origins

In the demo, `frCa.getLocale()` is `fr-CA`, even though `getString("greeting")` comes from `fr` and `getString("shared")` comes from root. `getLocale()` only identifies the **primary selected bundle**, not "the source bundle of the key just looked up."

If you need telemetry on "which level translated this key," you must inspect the source data or build a bundle abstraction with dedicated metadata. Do not infer that every key in `frCa` has a Canadian-specific translation just because `getLocale() == fr-CA`.

## 12. Resource Files, Charsets, and Deployment

### 12.1. UTF-8 on Java 17+

Since Java SE 9, property resource bundles are read as UTF-8 by default; for invalid UTF-8 byte sequences, fallback decoding behavior applies per the `PropertyResourceBundle` specification. **You do not need to escape every Unicode character as `\uXXXX` just to use Java 17+**. However, when using build tools that filter or merge resource files, verify that the charset is not altered.

Do not confuse `PropertyResourceBundle` with **`Properties.load(InputStream)`** in `java.util.Properties`: those APIs have different encoding contracts. For project data, use the mechanism supported by `ResourceBundle` and test an accented Vietnamese file to verify the toolchain encodes and decodes correctly.

For example, a UTF-8 bundle can contain:

~~~properties
greeting=Xin chào
button.save=Lưu
validation.required=Trường này là bắt buộc
~~~

This is an **illustrative resource example**, not one of the demo program's five files, because changing `Messages.properties` would alter the verified output.

### 12.2. Classpath Versus Module Path

On the classpath, resource files are placed at paths matching the base name. With JARs, `com/example/i18n/Messages*.properties` must actually reside inside the JAR under that directory; a wrong path or unpackaged file leads to a missing bundle.

In named modules, bundles are also subject to **encapsulation rules**, module/resource visibility, and provider registration per the Javadoc. `getBundle(baseName, locale)` searches from the caller module, whereas `getBundle(baseName, locale, module)` lets you specify a target module. Do not assume a resource accessible via a class loader from any module can be read if its package is encapsulated.

### 12.3. Class-Based Bundles and Properties-Based Bundles

`ResourceBundle` can use class-based resource bundles (such as `ListResourceBundle` subclasses) or property-based bundles. Under the default classpath mechanism, if both a class and a property file exist for the same candidate name, the format order can cause the class-based bundle to be chosen first.

The example uses `.properties` files and provides no class-based `Messages_xx`, so results depend only on the listed files. When debugging a bundle that "reads a file yet returns values different from the file," check whether a same-named class-based bundle exists on the classpath.

## 13. Caching, Editing Translations, and Lifecycle

`ResourceBundle.getBundle(...)` **caches bundles** to avoid repeatedly recreating them. Repeated calls can reuse an already loaded bundle instance; negative lookup results (no bundle found) may also be cached. Consequently:

- **Do not expect editing `Messages_fr.properties` on disk to make every running request see the new translation immediately.**
- In typical deployments, ship updated translations as part of the artifact, test them, and restart/redeploy per your workflow.
- If dynamic reloading is needed, look into `ResourceBundle.clearCache()` or `clearCache(loader)` in the proper class loader/context, and consider consistency for in-flight requests holding older objects.
- In classpath environments supporting `Control`, `getTimeToLive` and `needsReload` can support advanced cache policies, but require careful implementation and testing; do not treat them as a workaround for missing files in deployment.
- In named modules, provider/module mechanisms and caching have their own rules; do not port a classpath `Control` verbatim and ignore `UnsupportedOperationException`.

**Do not call `clearCache()` after every message lookup.** Doing so defeats caching and can significantly increase I/O load; in normal apps, resource bundle lifecycles align with artifact/deployment lifecycles.

### 13.1. Caching Does Not Mean Fallback Locale Is Permanently Fixed

Bundle selection depends on base name, requested locale, default locale, and visibility/loader. When the global default locale changes, later lookups can yield different results. However, cached entries and previously retrieved objects persist within their respective scopes.

The safe approach for multi-user applications is to **pass the locale through business APIs**, rather than relying on the order in which requests happened to alter the default locale or cache.

## 14. Test Fallback with a Matrix, Not Just One Language

With the demo's resources and default `en-US`:

| Requested Locale | Bundle Selected by Default Lookup | Sample Value | Reason |
| --- | --- | --- | --- |
| `fr-CA` | `fr-CA` | `region=Quebec` | Dedicated Canadian file exists |
| `fr-FR` | `fr` | `greeting=Bonjour` | No `fr-FR`, `fr` exists |
| `de-DE` | `en` | `greeting=Hello` | No `de`, falls back to JVM default `en-US` and finds `en` |
| `de-DE` + no-fallback Control | `root` | `greeting=Base hello` | Does not try default locale; root remains |
| No locale passed | `en` | `greeting=Hello` | `Locale.getDefault()` is `en-US`, parent `en` exists |
| `fr-CA`, key `only_en` | **Missing key** | `<missing>` in demo wrapper | `only_en` is not on the `fr-CA → fr → root` branch |

Do not equate **falling back to another bundle** with **falling back to a parent's key**. A good test matrix verifies `getLocale()`, key values, and `MissingResourceException` cases.

If your project involves scripts or variants, add cases for:

- `zh-Hant-TW` with bundles for script `Hant` and country `TW`.
- `sr-Latn` for language groups with multiple writing systems.
- `pt-BR` and `pt-PT` when sharing a common `pt` language bundle.
- `es-MX` when only `es`/root exist and the default locale is a different language.
- `Locale.ROOT` when intentionally targeting the baseline bundle.

Do not assert exact candidate ordering for every script/variant combination without checking `Control.getCandidateLocales(...)` against the runtime/Javadoc. In named modules, write integration tests with real resources rather than assuming all `Control` features are supported.

## 15. Common Pitfalls and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `getBundle(baseName)` in a multi-user server | Every request uses the JVM default locale | Pass the user/session/request locale explicitly |
| Assuming `getBundle(baseName, locale)` never falls back to default | Unexpectedly receiving another language's bundle | Inspect `getLocale()`; define an explicit fallback policy |
| Assuming root is always picked before default locale when target is absent | Wrong guess at displayed language | Understand that root can be held provisionally before trying default |
| Assuming missing keys in `fr` automatically check `en` because default is `en-US` | `MissingResourceException` | Provide keys in parent/root or an app-level lookup policy |
| Checking only `getLocale()` to measure translation completeness | Overlooking keys inherited from parents | Audit each translation source and test keys |
| Using `getNoFallbackControl` and thinking it omits root/parent chain | Misunderstanding `ResourceBundle` fallback | Distinguish default-locale fallback from parent lookup |
| Calling a `Control` overload from a named module | `UnsupportedOperationException` | Use module/provider APIs or service-layer fallback |
| Calling `Locale.setDefault` per request | Race conditions affecting other threads | Pass locales explicitly; avoid global mutable state |
| Omitting `Messages.properties` without completeness checks | Errors when locale is missing or keys are absent | Create a baseline bundle and test fallback |
| Passing path `com/foo/Messages` as baseName arbitrarily | Lookup mismatches naming conventions | Use full family name like `com.foo.Messages` |
| Editing `.properties` files at runtime and expecting auto-reload | Cache returns already-loaded bundle | Implement a proper reload or redeploy strategy |
| Relying on dev machine system default | CI/containers run in a different language | Test with fixed locales; configure product fallback |
| Forgetting to check package encapsulation in JPMS | Resources cannot be found | Check module boundaries/providers and proper `getBundle` API |
| Taking a text bundle and assuming numbers format in the same locale | Inconsistent UI and formatting | Choose formatting locales explicitly |
| Altering file encoding during build | Corrupted Unicode text | Use UTF-8 per modern Java; test real resources |

## 16. Self-Check Questions and Exercises

**Question 1.** The JVM default is `en-US`, and both root and `Messages_en.properties` exist. If `de-DE` is requested with no German files, which bundle is selected by the default mechanism?

**Answer:** `Messages_en` may be selected, because after finding no localized German candidates, lookup tries the **default locale `en-US`** before falling back to the root bundle that was found. In the demo files, `getLocale()` is `en`.

**Question 2.** `fr-CA` selected `Messages_fr_CA`. Key `greeting` exists only in `Messages_fr`; does `getString("greeting")` return `Bonjour`?

**Answer:** Yes. `Messages_fr` is the parent of `Messages_fr_CA` in the candidate chain, so the key is resolved from the parent.

**Question 3.** Key `only_en` exists only in `Messages_en.properties`. Will `fr-CA` receive `English only` if the JVM default is `en-US`?

**Answer:** No. Once the `fr-CA` bundle is selected, key lookup only traverses `fr-CA → fr → root`. The result is `MissingResourceException` if none of the three has the key.

**Question 4.** Does `getNoFallbackControl(FORMAT_PROPERTIES)` disable parent-key lookup?

**Answer:** No. It disables **falling back to the JVM default locale during bundle selection**, while candidate locales and the parent chain still work. In the demo, `de-DE` uses the root bundle instead of English.

**Question 5.** Can an application running in a named module use `getBundle(baseName, requested, noFallback)` as-is?

**Answer:** No. Overloads taking `ResourceBundle.Control` are unsupported when the caller is in a named module and may throw `UnsupportedOperationException`. Use module/resource provider APIs or build an application-level fallback policy.

**Question 6.** `bundle.getLocale()` is `fr-CA`. Can you conclude every key has been translated into Canadian French?

**Answer:** No. `getLocale()` reports the **selected bundle**. Keys may still come from `fr` or root; verify completeness by auditing source data and writing tests.

**Question 7.** Should you call `Locale.setDefault(Locale.US)` whenever a user switches pages to force English fallback?

**Answer:** Not in a multi-request server. `setDefault` changes JVM-wide global state and affects other requests. Select the target locale explicitly and define the default product policy at the application layer.

**Question 8.** If only `Messages.properties` exists and no locale-specific translations are present, will an error always occur?

**Answer:** No. Root can serve as a fallback bundle and provide default keys. Errors occur when a required bundle cannot be found or a key does not exist in the root/parent chain, depending on the call.

**Question 9.** ResourceBundle selected French; are monetary amounts automatically formatted for `fr-CA`?

**Answer:** No. Bundles select message text, whereas numbers, dates, and currencies are formatted by dedicated APIs with explicitly passed/configured locales.

**Question 10.** Why test both `fr-FR` and `de-DE`?

**Answer:** `fr-FR` tests fallback **within the target candidate chain** (from region to language), while `de-DE` tests fallback **to the JVM default locale** when no localized candidate exists for the target. The two mechanisms differ and easily hide bugs if only one locale is tested.

**Takeaway:** With `ResourceBundle`, keep **requested locale**, **JVM default locale**, **selected bundle locale**, and **parent chain** clearly distinct. Bundle selection may fall back to the default locale when localized candidates are missing; key lookup only follows the selected bundle's parent chain. Use `getLocale()` to observe results, provide a complete root baseline, avoid `setDefault(...)` per user, and watch the `Control` restriction in named modules. These are the current Java SE mechanisms for multilingual systems.

### Official References

- [Oracle Java SE 26 — `ResourceBundle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html): default-locale fallback, parent key lookup, caching, and named modules.
- [Oracle Java SE 26 — `ResourceBundle.Control`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.Control.html): candidate locales, `getFallbackLocale`, `getNoFallbackControl`, and formats.
- [Oracle Java SE 26 — `Locale`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): `getDefault`, `setDefault`, language tags, and locale categories.
- [Oracle Java SE 26 — `PropertyResourceBundle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/PropertyResourceBundle.html): properties and decoding of property bundles.
- [Oracle Java SE 26 — `ResourceBundleProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ResourceBundleProvider.html): service provider when packaging bundles in JPMS.
