# Creating a `Locale` from a Language Tag or `Locale.Builder` (Java 10+)

## 1. The Problem: Representing Language and Regional Conventions Properly

In Java, `java.util.Locale` represents **a language/region identifier**, which may include a language, writing system (script), region, variant, and extensions for local conventions. It is commonly used to select formatting rules for numbers, dates, currencies, translation resources, and locale-sensitive string collation.

Examples:

- `vi-VN`: Vietnamese in Vietnam.
- `en-US`: English in the United States.
- `en-GB`: English in the United Kingdom.
- `zh-Hant-TW`: Chinese with Traditional script (`Hant`) and Taiwan region (`TW`).
- `es-419`: Spanish in the region with numeric code `419`.
- `en-US-u-ca-buddhist-nu-thai`: a tag with Unicode locale extensions requesting a calendar type and numbering system.

If a system stores locale settings as a tag like `vi-VN`, the direct way to create the object is:

```java
import java.util.Locale;

Locale locale = Locale.forLanguageTag("vi-VN");
System.out.println(locale.toLanguageTag()); // vi-VN
```

These are illustrative statements **inside a method**. `Locale.forLanguageTag(String)` parses a language tag according to **IETF BCP 47**; `Locale.Builder` allows building from separate parts or performing strict syntax validation.

**Version history note:** The `Locale.forLanguageTag` and `Locale.Builder` APIs have been available since Java 7, and still work in Java 10 and current JDKs. This lesson presents **usage that remains appropriate in modern Java**, without claiming that Java 10 was the first version to introduce them. The `new Locale(...)` constructors were marked deprecated in Java 19; new code should prefer `forLanguageTag`, `Builder`, or `Locale.of(...)` when running on a supported JDK.

## 2. Understanding BCP 47 Tag Structure

BCP 47 is a way of writing a language tag as a string using hyphens `-`. An intuitive pattern is:

```text
language [- Script] [- REGION] [- variant] [- extension ...]

vi-VN
en-US
zh-Hant-TW
es-419
en-US-u-ca-buddhist-nu-thai
```

Not all components always appear, and the full BCP 47 syntax is more detailed than the simplified pattern above.

| Component | Example | Meaning |
| --- | --- | --- |
| Language (`language`) | `vi`, `en`, `zh` | Language code |
| Script | `Latn`, `Hans`, `Hant` | Writing system used |
| Region | `VN`, `US`, `GB`, `419` | Country or area |
| Variant | `posix` | Specific variant; must follow BCP 47 subtag rules |
| Extension `u` | `u-ca-buddhist`, `u-nu-thai` | Unicode locale conventions such as calendar and numbering system |
| Private use `x` | `x-team` | Private extension; formatting support is not guaranteed |

The common casing convention is **lowercase language**, **title-case script**, **uppercase region**, and **lowercase extensions**. BCP 47 tag comparisons are fundamentally case-insensitive; `Locale` normalizes several parts according to this convention.

The proper format is **`vi-VN`**, not `vi_VN`. The underscore `_` often appears in `Locale.toString()` output, but it **is not the standard delimiter for BCP 47 language tags**.

Important: a **syntactically valid** tag is not necessarily registered in the IANA Language Subtag Registry or fully supported by all providers/JDKs. `Locale.Builder` primarily verifies **syntax**, not whether every locale actually has translation resources, CLDR data, or the desired formatting rules available.

## 3. Approach 1: `Locale.forLanguageTag(String)`

`Locale.forLanguageTag` creates a `Locale` from a BCP 47 string:

```java
Locale vi = Locale.forLanguageTag("vi-vn");
Locale us = Locale.forLanguageTag("en-US");
Locale traditional = Locale.forLanguageTag("zh-Hant-TW");

System.out.println(vi.toLanguageTag()); // vi-VN
System.out.println(vi.getLanguage());   // vi
System.out.println(vi.getCountry());    // VN
System.out.println(traditional.getScript()); // Hant
```

These lines require `import java.util.Locale;` and must be placed inside a method. Java distinguishes **`getCountry()`** (which returns the region/country) from `getLanguage()` and `getScript()`.

Characteristics to know:

1. Accepts a BCP 47 language tag string.
2. Normalizes casing for language, script, region, and extensions according to `Locale` rules.
3. Returns a `Locale`; no need to split segments manually with `String.split("-")`.
4. **Quite lenient with malformed tags:** if a syntactically invalid subtag is encountered, it **discards the first invalid subtag and all following subtags**.
5. Does not throw an error by default simply because a language/region code lacks corresponding formatting data on the JDK.

The characteristic in item 4 is easy to overlook. For example:

```java
Locale result = Locale.forLanguageTag("en-US-bad!");
System.out.println(result.toLanguageTag()); // en-US
```

The subtag `bad!` is syntactically invalid. `forLanguageTag` **does not throw** `IllformedLocaleException` in this case; instead it truncates the invalid portion and keeps `en-US`. If the data comes from critical configuration or user input, ignoring the trailing portion can **hide input errors**.

For a tag `en_US` containing an underscore:

```java
Locale invalid = Locale.forLanguageTag("en_US");
System.out.println(invalid.toLanguageTag()); // und
```

`und` is the "Undetermined" subtag in BCP 47; it does not mean Java understood `en_US` properly. **Do not use `forLanguageTag` as a strict validator** and assume every string that returns a `Locale` was valid input.

## 4. Approach 2: `Locale.Builder` Builds a Locale from Fields

When locale parts are collected separately, `Locale.Builder` makes the intent clear:

```java
Locale locale = new Locale.Builder()
        .setLanguage("zh")
        .setScript("Hant")
        .setRegion("TW")
        .build();

System.out.println(locale.toLanguageTag()); // zh-Hant-TW
```

Key methods:

| Method | Role | Example |
| --- | --- | --- |
| `setLanguage(String)` | Sets the language code | `"vi"` |
| `setScript(String)` | Sets the writing script | `"Hant"` |
| `setRegion(String)` | Sets the region | `"TW"` or `"419"` |
| `setVariant(String)` | Sets the variant per BCP 47 syntax | `"posix"` |
| `setLanguageTag(String)` | Parses a tag and **replaces the entire builder state** | `"en-US"` |
| `setLocale(Locale)` | Copies information from another Locale into the builder | `Locale.US` |
| `setUnicodeLocaleKeyword(key, type)` | Adds/updates a Unicode locale keyword | `"nu", "latn"` |
| `setExtension(key, value)` | Sets a general extension | `'x', "team"` |
| `clearExtensions()` | Clears extensions while keeping language/script/region/variant | No arguments |
| `clear()` | Clears the entire builder state | No arguments |
| `build()` | Creates a `Locale` from the current state | No arguments |

Example building a locale from fields managed by the application:

```java
String language = "es";
String region = "419";

Locale latinAmerica = new Locale.Builder()
        .setLanguage(language)
        .setRegion(region)
        .build();

System.out.println(latinAmerica.toLanguageTag()); // es-419
```

This pattern is especially useful when the frontend collects language, region, and script separately, or when the backend needs to **adjust one field** while preserving the remaining information.

**Do not concatenate strings manually when components come from different sources** and skip syntax checking. Builder already enforces BCP 47 structural constraints and raises the appropriate exception type when a field is invalid.

## 5. The Most Important Difference: Handling Invalid Tags

`Locale.forLanguageTag(String)` and `new Locale.Builder().setLanguageTag(String)` serve different purposes when input is **syntactically invalid**.

```java
var lenient = Locale.forLanguageTag("en-US-bad!");
System.out.println(lenient.toLanguageTag()); // en-US

// The call below throws IllformedLocaleException:
new Locale.Builder()
        .setLanguageTag("en-US-bad!")
        .build();
```

The official Java documentation states clearly:

- **`forLanguageTag`:** when encountering a malformed subtag → drops the first malformed subtag **and all following subtags**; it is not a strict error-reporting mechanism.
- **`Builder.setLanguageTag`:** when encountering a malformed tag → throws **`IllformedLocaleException`**.
- **Per-field Builder setters:** also check whether the field conforms to the appropriate syntax; throw `IllformedLocaleException` if invalid.
- **However,** Builder does not verify that every subtag is registered in the IANA registry or that locale resources actually exist on the JDK.

Decision table:

| Data Source | Preferred Approach | Why |
| --- | --- | --- |
| Trusted tag, quick read | `Locale.forLanguageTag(tag)` | Direct and concise |
| Tag from a config file that must fail on bad input | `new Locale.Builder().setLanguageTag(tag).build()` | Does not silently truncate errors |
| Language/script/region collected separately by the app | Per-field Builder setters | Checks structure and expresses intent clearly |
| Business-allowed list of locales | Builder + **allowlist** or custom validation | Valid syntax does not mean allowed |
| Config running on JDK 19+ with already-trusted language/region | `Locale.of(...)` | Current factory, though it **does not validate syntax as strictly as Builder** |

**Suggested validation code:**

```java
static Locale parseStrict(String tag) {
    Objects.requireNonNull(tag, "localeTag");
    if (tag.isBlank()) {
        throw new IllegalArgumentException("localeTag must not be blank");
    }
    return new Locale.Builder().setLanguageTag(tag).build();
}
```

This is an illustrative method inside a class; it requires importing `java.util.Locale` and `java.util.Objects`. The rule rejecting blank strings is an **application policy**, not automatic `Builder` behavior: the Javadoc notes that `Builder.setLanguageTag("")` or `null` **resets the builder** just like `clear()`. If a field must require a non-empty tag, you must **explicitly forbid blank/null** beforehand.

Beyond syntax, an application may also require "only `vi-VN` and `en-US` are supported"; in that case you must validate the allowed locales for the specific use case. Builder does not replace this business validation step.

## 6. BCP 47 Tags and `toLanguageTag()`: The Right Format for Exchange

Once you have a `Locale`, use `toLanguageTag()` to emit a BCP 47 tag:

```java
Locale locale = Locale.forLanguageTag("zh-hant-tw");

String tag = locale.toLanguageTag(); // zh-Hant-TW
```

`Locale.toString()` and `Locale.toLanguageTag()` **are not interchangeable**:

```java
Locale vi = Locale.forLanguageTag("vi-VN");

String protocolTag = vi.toLanguageTag(); // vi-VN
String debugText = vi.toString();        // vi_VN
```

- `toLanguageTag()` is the IETF BCP 47 representation, appropriate when storing or exchanging language tags.
- `toString()` is Java's historical representation, which may contain `_` and other structural characters; it is mainly suitable for debugging.
- `getLanguage()`, `getScript()`, `getCountry()`, and `getVariant()` allow reading individual components if genuinely needed.

Some tags undergo alias/legacy conversion or have parts that do not map exactly to `Locale`'s model, so you should not assume that `toLanguageTag()` **is always character-for-character identical to the original input** or round-trips 100% identically in every case. When you need to store the **exact original string** entered by a user for auditing, store that string separately alongside the canonicalized tag if appropriate.

Do not use `locale.toString().replace('_','-')` to generate a tag: this can fail when script, extensions, variants, or special data are present. Use the proper `toLanguageTag()` API.

## 7. Unicode Locale Extensions: Calendars, Numbering Systems, and Conventions

BCP 47 includes the `u` extension for Unicode locale attributes. For example:

```text
en-US-u-ca-buddhist-nu-thai
  |  |  |  |        |
  |  |  |  |        +-- numbering system: thai
  |  |  |  +----------- calendar: buddhist
  +--+--+-------------- locale base: en-US
```

You can read this tag directly:

```java
Locale settings = Locale.forLanguageTag(
        "en-US-u-ca-buddhist-nu-thai");

System.out.println(settings.toLanguageTag());
// en-US-u-ca-buddhist-nu-thai

System.out.println(settings.getUnicodeLocaleType("ca"));
// buddhist

System.out.println(settings.getUnicodeLocaleType("nu"));
// thai
```

The snippet above is illustrative code inside a method.

When you want to build the extension from components:

```java
Locale numbered = new Locale.Builder()
        .setLanguage("en")
        .setRegion("GB")
        .setUnicodeLocaleKeyword("nu", "latn")
        .build();

System.out.println(numbered.toLanguageTag());
// en-GB-u-nu-latn
```

**Correct understanding:**

- `ca` is the calendar keyword, e.g., `buddhist`, `gregory`.
- `nu` is the numbering system keyword, e.g., `latn`, `thai`.
- Builder converts the keywords into the `u` extension in the tag.
- `getUnicodeLocaleType(key)` reads back the type stored in the locale; if the key is absent, it returns `null`.
- Not every formatter, provider, or JDK version **is required to support every extension value**, even if the tag is valid. The API consuming the locale may apply fallback rules or use only the parts it supports.

**Do not assume that changing `nu` in a tag will always force every library to print those digits.** `Locale` expresses *a request/preference for conventions*, while actual execution depends on the library and the environment's locale data.

## 8. Builder Is Stateful, but the Built `Locale` Is Immutable

`Locale.Builder` is a mutable configuration object: each setter updates state and returns the builder itself for method chaining. Each call to `build()` produces a `Locale` representing the configuration at that moment.

```java
var builder = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US");

Locale us = builder.build();

builder.setRegion("GB");
Locale gb = builder.build();

System.out.println(us.toLanguageTag()); // en-US
System.out.println(gb.toLanguageTag()); // en-GB
```

Modifying `builder` **does not mutate** the already-created `us`. This is a good model for local configuration within a processing flow.

However, there are also operations that **replace the entire state**:

```java
var builder = new Locale.Builder()
        .setLanguage("vi")
        .setRegion("VN");

builder.setLanguageTag("en-US"); // replaces the entire previous state
Locale result = builder.build();
// result.toLanguageTag() == "en-US"
```

`setLanguageTag` is not an "append suffix" operation on the old locale; it **resets the builder and populates it from the new tag**. `setLocale(Locale)` likewise replaces state with the passed object.

If you only want to strip extensions while keeping language/region:

```java
Locale withNumbering = new Locale.Builder()
        .setLanguageTag("en-GB-u-nu-latn")
        .build();

Locale withoutNumbering = new Locale.Builder()
        .setLocale(withNumbering)
        .clearExtensions()
        .build();

// withoutNumbering.toLanguageTag() == "en-GB"
```

`clearExtensions()` removes the extension part; `clear()` removes **all** builder fields. Do not use `clear()` when you only intend to remove Unicode conventions.

## 9. Script Differs from Region: Do Not Infer One Field from the Other

A locale may need a script field to distinguish writing systems, for example:

```java
Locale traditional = new Locale.Builder()
        .setLanguage("zh")
        .setScript("Hant")
        .setRegion("TW")
        .build();

Locale simplified = new Locale.Builder()
        .setLanguage("zh")
        .setScript("Hans")
        .setRegion("CN")
        .build();
```

- `zh` identifies the language.
- `Hant` and `Hans` describe the script.
- `TW` and `CN` describe the region.
- Not every language needs a script specified; many common locales only need language and region.

An application should not automatically conclude that everyone in the same region uses the same language/script, or that everyone using the same language always has identical date/currency formats. A Locale is a **selected configuration parameter**, not an exact guess of an individual's preferences.

If the backend needs to know the language and region **selected by the user**, prefer storing/receiving the tag (or separate fields) rather than guessing from IP address, time zone, or country code alone.

## 10. `Locale.of` on Newer JDKs: Use When Appropriate, Do Not Confuse with Builder

Since Java **19**, the factory `Locale.of(...)` creates a locale from language, country, and variant:

```java
// Only use when compiling/running on JDK 19+:
Locale vi = Locale.of("vi", "VN");
```

This is an illustrative snippet specific to JDK 19+; do **not** put it into the Java 17 sample program in the later section.

Because the `new Locale("vi", "VN")` constructors were deprecated in Java 19, new code should consider:

- **Java 17+ and input is a tag:** `Locale.forLanguageTag("vi-VN")`.
- **Java 17+ and strict field/tag validation needed:** `new Locale.Builder()...build()`.
- **JDK 19+ and fields are already trusted:** `Locale.of("vi","VN")`.

**Note:** `Locale.of` **does not perform full BCP 47 well-formedness checking** like `Locale.Builder`. Therefore, if data comes from users or configuration and must report syntax errors, Builder is usually more appropriate, even on newer JDKs.

Do not change Java 17 code to `Locale.of(...)` if the project still needs to compile on JDK 17.

## 11. A Syntactically Valid Locale Does Not Guarantee Translations or Formatting Data

`Locale` only describes a choice of language/conventions. Creating `Locale.forLanguageTag("vi-VN")` **does not make the application automatically translate** English strings into Vietnamese.

Classes that can use a locale:

```java
Locale vietnam = Locale.forLanguageTag("vi-VN");

NumberFormat numberFormat =
        NumberFormat.getNumberInstance(vietnam);

DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
                .withLocale(vietnam);
```

These lines require importing `java.util.Locale`, `java.text.NumberFormat`, `java.time.format.DateTimeFormatter`, and `java.time.format.FormatStyle`; this is an illustrative snippet inside a method.

Notes:

- `NumberFormat` selects separators, numbering rules, etc. according to the locale data supported by the implementation.
- `DateTimeFormatter` selects the date representation according to the configured formatter/locale; a specific date must be supplied when formatting.
- `ResourceBundle` can select resources **supplied by the application itself** and apply fallback rules; creating a Locale does not automatically generate translations.
- Text output of formatters can vary depending on locale provider/JDK data. **Do not hardcode a specific Vietnamese output string in tests** if the test does not control the CLDR data version or formatting rules.

If a tag has valid subtags that are not yet supported by the environment, the application may need to select a well-defined fallback locale (such as `en-US` or `vi-VN`) according to product requirements.

## 12. `Locale.getDefault()` and Environment Effects

Java has a **default locale** depending on the environment/runtime:

```java
Locale current = Locale.getDefault();
System.out.println(current.toLanguageTag());
```

The output of the snippet above is **not fixed**; it can differ across developer machines, CI, and production. This is not an appropriate example for writing an exact expected stdout.

When code must produce results for a specific locale, pass the locale **explicitly** to the formatter/parser:

```java
Locale locale = Locale.forLanguageTag("en-US");
NumberFormat parser = NumberFormat.getNumberInstance(locale);
```

Do not call `Locale.setDefault(...)` in a unit test just to make formatting deterministic: changing the JVM's default locale can affect other tests or threads. Instead, pass the locale directly to the API under test.

For web applications, the server's default locale **is not automatically each request's language preference**. Read the user's choice or headers through an appropriate process and pass a per-operation locale accordingly.

## 13. The `Accept-Language` Header Is Not a Single Language Tag

An HTTP header such as:

```text
Accept-Language: vi-VN,vi;q=0.9,en-US;q=0.7
```

**Must not** be passed wholesale as `"vi-VN,vi;q=0.9,en-US;q=0.7"` into `Locale.forLanguageTag(...)` expecting Java to understand all the priority weights. This is a **list of language ranges with q-values**, not a single BCP 47 tag.

Java has the current `Locale.LanguageRange.parse(...)` API and `Locale.lookup(...)` / `Locale.filter(...)` mechanisms per RFC 4647 to match against the list of locales supported by the application.

Illustrative example:

```java
var preferred = Locale.LanguageRange.parse(
        "vi-VN,vi;q=0.9,en-US;q=0.7");

var supported = List.of(
        Locale.forLanguageTag("vi-VN"),
        Locale.forLanguageTag("en-US"));

Locale chosen = Locale.lookup(preferred, supported);
```

The snippet above requires importing `java.util.Locale` and `java.util.List`.

**Do not confuse:**

- `Locale.forLanguageTag`: parses **one tag**.
- `Locale.LanguageRange.parse`: parses a **priority list of language ranges**.
- `Locale.lookup/filter`: finds a suitable match within the set of locales **supported by the application**.

Selecting a suitable locale may also be governed by product-specific fallback rules. If no matching locale is found, `Locale.lookup` may return `null`; the application should define a fallback and check the result.

## 14. Data Boundary Contracts: Store a Tag or Store Fields?

How you design the data depends on how the application receives the locale.

### Case A: A Preconfigured BCP 47 Tag

```java
String configuredTag = "vi-VN";
Locale locale = new Locale.Builder()
        .setLanguageTag(configuredTag)
        .build();
```

If configuration needs to fail fast on bad syntax, Builder helps detect invalid input. Afterward, you can check whether that locale is in the application's **supported list**.

### Case B: Frontend Lets Users Pick Language and Region Separately

```java
String language = "vi";
String region = "VN";

Locale locale = new Locale.Builder()
        .setLanguage(language)
        .setRegion(region)
        .build();
```

Structured input should use per-field setters; if the region is syntactically invalid, Builder reports an error instead of creating an unusual Locale.

### Case C: Special Preferences Must Be Preserved

```java
Locale locale = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("ca", "buddhist")
        .setUnicodeLocaleKeyword("nu", "thai")
        .build();
```

To store/exchange extensions, use `locale.toLanguageTag()`. Avoid storing only `locale.getLanguage()` and `locale.getCountry()`, which drops important scripts or Unicode extensions.

**Advice:** when persistence/protocols allow, storing a canonicalized BCP 47 string via `toLanguageTag()` preserves more information than recording only the two fields language and region.

## 15. Errors and Exceptions to Check

| Input / Operation | Behavior | How to Handle |
| --- | --- | --- |
| `Locale.forLanguageTag("en-US-bad!")` | Drops invalid part, leaves `en-US` | If strictness is needed, use Builder |
| `new Locale.Builder().setLanguageTag("en-US-bad!")` | `IllformedLocaleException` | Return a contextual validation error |
| `Locale.forLanguageTag("en_US")` | Not interpreted as BCP 47; in example `toLanguageTag()` is `und` | Accept `en-US`, do not use underscores |
| `new Locale.Builder().setLanguageTag(null)` | Resets builder | If the field is required, check for null beforehand |
| `new Locale.Builder().setLanguageTag("")` | Resets builder | Forbid blank strings explicitly if required by the domain |
| `new Locale.Builder().setRegion("USA")` | `IllformedLocaleException` because region does not match syntax | Use `US` or a valid 3-digit numeric code |
| `Locale.of("en","US")` on JDK 17 | API does not exist to compile | Use `forLanguageTag` or Builder |
| `Locale.getDefault()` in tests needing stable output | Depends on environment | Pass a fixed Locale |
| `Locale.toString()` sent over a protocol expecting BCP 47 | May output `vi_VN`, not a valid tag format | Use `toLanguageTag()` |
| `new Locale.Builder().setLanguage("xx").setRegion("YY")` | May pass syntax checks even if not a business-allowed locale | Perform separate allowlist/registry validation |

**Do not use the deprecated `new Locale(...)` constructors in new code** when corresponding factories/Builder exist. Using current classes and methods keeps code compliant with modern practices while still running on Java 17+.

## 16. Complete Java 17+ Program: Normalization, Builder, and Strict Validation

Create the file `LocaleBuilderDemo.java`:

```java
import java.util.IllformedLocaleException;
import java.util.Locale;

public class LocaleBuilderDemo {

    static void expectIllformed(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + "=none");
        } catch (IllformedLocaleException e) {
            System.out.println(
                    label + "=" + e.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        var vi = Locale.forLanguageTag("vi-vn");
        System.out.println("vi=" + vi.toLanguageTag());
        System.out.println("parts="
                + vi.getLanguage() + "," + vi.getCountry());

        var chinese = new Locale.Builder()
                .setLanguage("zh")
                .setScript("Hant")
                .setRegion("TW")
                .build();
        System.out.println("chinese=" + chinese.toLanguageTag());
        System.out.println("script=" + chinese.getScript());

        var latinAmerica = new Locale.Builder()
                .setLanguage("es")
                .setRegion("419")
                .build();
        System.out.println("region419=" + latinAmerica.toLanguageTag());

        var augmented = new Locale.Builder()
                .setLanguageTag("en-US")
                .setRegion("GB")
                .setUnicodeLocaleKeyword("nu", "latn")
                .build();
        System.out.println("augmented=" + augmented.toLanguageTag());
        System.out.println("numbering="
                + augmented.getUnicodeLocaleType("nu"));

        var ext = Locale.forLanguageTag(
                "en-US-u-ca-buddhist-nu-thai");
        System.out.println("extension=" + ext.toLanguageTag());
        System.out.println("calendar="
                + ext.getUnicodeLocaleType("ca"));
        System.out.println("numbering2="
                + ext.getUnicodeLocaleType("nu"));

        var truncated = Locale.forLanguageTag("en-US-bad!");
        System.out.println("lenient=" + truncated.toLanguageTag());

        expectIllformed("strict",
                () -> new Locale.Builder()
                        .setLanguageTag("en-US-bad!")
                        .build());

        var clean = new Locale.Builder()
                .setLocale(augmented)
                .clearExtensions()
                .build();
        System.out.println("clean=" + clean.toLanguageTag());

        System.out.println("same="
                + vi.equals(Locale.forLanguageTag("vi-VN")));

        System.out.println("underscore="
                + Locale.forLanguageTag("en_US").toLanguageTag());
    }
}
```

Compile and run:

```bash
javac LocaleBuilderDemo.java
java LocaleBuilderDemo
```

Verified output:

```text
vi=vi-VN
parts=vi,VN
chinese=zh-Hant-TW
script=Hant
region419=es-419
augmented=en-GB-u-nu-latn
numbering=latn
extension=en-US-u-ca-buddhist-nu-thai
calendar=buddhist
numbering2=thai
lenient=en-US
strict=IllformedLocaleException
clean=en-GB
same=true
underscore=und
```

**Stdout explanation:**

1. `vi=vi-VN`: tag `vi-vn` has its casing normalized; `getLanguage/getCountry` return `vi,VN`.
2. `chinese` and `script`: Builder preserves language `zh`, script `Hant`, region `TW`.
3. `region419=es-419`: region can be a syntactically valid three-digit numeric code, not only a two-letter country code.
4. `augmented` and `numbering`: sets language tag then changes region and adds Unicode keyword `nu=latn`.
5. `extension`, `calendar`, `numbering2`: reads a tag with two Unicode locale keywords.
6. `lenient=en-US`: `forLanguageTag` discards the invalid part.
7. `strict=IllformedLocaleException`: Builder handles the same input in strict syntax mode.
8. `clean=en-GB`: `clearExtensions` removes the numbering extension while keeping language and region.
9. `same=true`: two representations of `vi-VN` produce equivalent locales; use `equals` instead of `==`.
10. `underscore=und`: `en_US` is not recognized as `en-US` under BCP 47.

The example uses only APIs available in Java 17, **without requiring Java 19's `Locale.of`**. All output lines intentionally use ASCII to avoid variations from console locale, terminal encoding, and local formatting data.

## 17. Additional Cases to Test

**A. Valid Tags with Differing Casing**

```java
Locale a = Locale.forLanguageTag("EN-us");
Locale b = Locale.forLanguageTag("en-US");

if (!a.equals(b)) {
    throw new AssertionError("Locale normalization failed");
}
```

**B. Builder Detects Syntactically Invalid Region**

```java
// In a JUnit test:
// assertThrows(IllformedLocaleException.class,
//         () -> new Locale.Builder().setRegion("USA"));
```

**C. Input Tag Is Silently Truncated**

```java
String userInput = "en-US-bad!";
Locale lenient = Locale.forLanguageTag(userInput);
// lenient.toLanguageTag() == "en-US"
```

This test proves why you should **not rely solely on `forLanguageTag` to validate user input**.

**D. Valid Syntax Does Not Guarantee Resources**

```java
Locale hypothetical = new Locale.Builder()
        .setLanguageTag("xx-YY")
        .build();
```

Builder only checks syntactic structure. Whether `xx-YY` is a product-supported choice is a separate concern of your **allowlist**/resources. Do not use a successful `build()` to conclude that "all translations and formatters for this locale exist."

**E. Extensions and Information Preservation**

```java
Locale original = Locale.forLanguageTag(
        "en-US-u-ca-buddhist-nu-thai");

String persistedTag = original.toLanguageTag();
// Avoid storing only original.getLanguage() when extensions matter.
```

Do not discard script, variant, and extensions merely because current storage only has language/country columns.

## 18. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `Locale.forLanguageTag` to strictly validate user config | Invalid tag parts may be truncated and errors hidden | Use `new Locale.Builder().setLanguageTag(tag).build()` |
| Using `en_US` as a BCP 47 tag | Not understood as `en-US` | Use `en-US` |
| Using `locale.toString()` to write a language tag for REST/DB | May use `_` and internal syntax | Use `locale.toLanguageTag()` |
| Calling `setLanguageTag` after setting multiple fields expecting it to append | It resets builder state | Set tag first, then override fields you want to change |
| Calling `clear()` when you only want to remove a Unicode keyword | Loses language/script/region too | Use `clearExtensions()` or remove the specific keyword |
| Thinking `Locale.Builder` checks IANA registration and supported locales | It primarily checks syntax | Check registry/allowlist/business support separately |
| Thinking a tag with `nu-thai` forces every formatter to print Thai digits | Depends on provider/API support | Test actual APIs and have a fallback |
| Picking `Locale.getDefault()` and hardcoding test output | Depends on machine and JDK locale data | Pass a specific Locale, avoid asserting localized strings indiscriminately |
| Using `Locale.of` when the project must compile on JDK 17 | API only exists from JDK 19 | Use Builder/forLanguageTag for Java 17 |
| Using deprecated `Locale` constructors in new code | Does not follow current Locale creation APIs | Use `forLanguageTag`/Builder/`Locale.of` |
| Thinking Locale is a text translator | No automatic translation resources | Provide resource translations/fallbacks |
| Passing an entire `Accept-Language` with q-values to `forLanguageTag` | Input is not a single BCP 47 tag | Parse `Locale.LanguageRange` and match supported locales |

## 19. Self-Check Exercises

### Question 1: Reading a Tag

```java
var locale = Locale.forLanguageTag("zh-hant-tw");
```

What are the values of `locale.toLanguageTag()`, `getLanguage()`, `getScript()`, and `getCountry()`?

**Answer:** `zh-Hant-TW`, `zh`, `Hant`, `TW`. Java normalizes casing based on subtag position.

### Question 2: Handling Syntax Errors

```java
var a = Locale.forLanguageTag("en-US-bad!");
var b = new Locale.Builder()
        .setLanguageTag("en-US-bad!");
```

What happens?

**Answer:** `a.toLanguageTag()` is `en-US` because `forLanguageTag` discards the invalid subtag and everything after it. The statement constructing builder `b` **throws `IllformedLocaleException`** immediately in `setLanguageTag`, before assignment to `b`.

### Question 3: Builder and Overriding Region

```java
var result = new Locale.Builder()
        .setLanguageTag("en-US")
        .setRegion("GB")
        .build();
```

What is `result.toLanguageTag()`?

**Answer:** `en-GB`. First, the builder loads the `en-US` tag; the subsequent setter changes the region to `GB`.

### Question 4: Extension

```java
var locale = new Locale.Builder()
        .setLanguage("en")
        .setRegion("GB")
        .setUnicodeLocaleKeyword("nu", "latn")
        .build();
```

What are `locale.getUnicodeLocaleType("nu")` and `toLanguageTag()`?

**Answer:** `latn` and `en-GB-u-nu-latn`. This alone does not guarantee that every formatter library uses the same numbering mechanism; inspect the formatter's contract.

### Question 5: Which Approaches Are Valid on Java 17?

Among `Locale.forLanguageTag("vi-VN")`, `new Locale.Builder().setLanguage("vi").setRegion("VN").build()`, and `Locale.of("vi","VN")`, which can be used when compiling with JDK 17?

**Answer:** The first two. `Locale.of` only exists from Java 19; using it in source code that must compile on Java 17 is a compatibility error.

### Question 6: Syntactically Valid Tag Not Supported by the Application

If `new Locale.Builder().setLanguageTag("xx-YY").build()` succeeds, can you conclude that the application already has all translations and formats for `xx-YY`?

**Answer:** No. Builder checks syntax; you must define the application's supported locale list, resource data, and fallback policy.

## 20. Checklist When Creating a `Locale`

1. Determine whether the input is **a single BCP 47 language tag** or separate language/script/region fields.
2. For trusted tags, use `Locale.forLanguageTag`; for input that must fail fast on invalid syntax, use `Locale.Builder.setLanguageTag`.
3. For separate fields, use `setLanguage`, `setScript`, and `setRegion` instead of ad-hoc string concatenation.
4. Do not use `_` in tags; prefer `vi-VN`, `en-US`, `zh-Hant-TW`.
5. When storing/exchanging, use `toLanguageTag`, not `toString`.
6. If Unicode locale extensions are present, preserve them via the tag and manipulate them with `setUnicodeLocaleKeyword` when appropriate.
7. Remember that `setLanguageTag` **resets** the Builder; `clearExtensions` differs from `clear`.
8. Separate **syntax validation** from **validation of product-supported locales**.
9. Do not assume `Locale` carries translations/formats by itself; handle fallbacks when libraries or resources are missing.
10. Avoid output depending on `Locale.getDefault()` in tests; pass a fixed Locale.
11. Do not pass a raw `Accept-Language` header into `forLanguageTag`; parse ranges and select from supported locales.
12. For Java 17 code, do not use `Locale.of` (Java 19+); avoid deprecated `new Locale(...)` constructors on modern JDKs.

## Conclusion

To create a modern `Locale` from a language tag, `Locale.forLanguageTag("vi-VN")` is the concise choice when input is already trusted. When you need **strict syntax validation**, **construction from language/script/region**, or **adding Unicode extensions**, `Locale.Builder` provides validating setters and `build()` returns an immutable Locale.

Keep the most important distinction in mind: **`forLanguageTag` can truncate invalid subtags; `Builder.setLanguageTag` throws `IllformedLocaleException`**. Use `toLanguageTag()` for BCP 47 exchange rather than relying on `toString()`, and distinguish a syntactically valid tag from a locale actually supported by your application/JDK. These APIs remain appropriate for Java 10 and current Java 17+.

## Official References

- [Java SE 26 — `java.util.Locale`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): language/script/region/extension model, `forLanguageTag`, `toLanguageTag`, `Locale.of`, and recommendation to avoid deprecated constructors.
- [Java SE 26 — `Locale.Builder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.Builder.html): setters, strict `setLanguageTag`, `setUnicodeLocaleKeyword`, `clearExtensions`, and `build`.
- [Java SE 26 — `IllformedLocaleException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/IllformedLocaleException.html): exception thrown when Builder receives malformed locale parts.
- [RFC 5646 — Tags for Identifying Languages](https://www.rfc-editor.org/rfc/rfc5646): BCP 47 syntax and subtags.
- [RFC 4647 — Matching of Language Tags](https://www.rfc-editor.org/rfc/rfc4647): selection/matching of language preferences.
- [Java SE 26 — `Locale.LanguageRange`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.LanguageRange.html): processing language range lists.
- [Unicode CLDR Project](https://cldr.unicode.org/): localization data source used by library platforms; results depend on the actual version/provider.
