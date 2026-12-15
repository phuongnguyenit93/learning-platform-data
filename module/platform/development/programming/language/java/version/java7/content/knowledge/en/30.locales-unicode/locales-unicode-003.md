# Locale Conversion with forLanguageTag and toLanguageTag (Java 17+)

## 1. Objectives

In multilingual applications, we often receive a string representing **language, script, territory, and localization preferences**, such as `vi-VN`, `en-US`, or `zh-Hant-TW`. Java uses `java.util.Locale` to carry this information into APIs for text, number, date/time, and UI resource processing.

Two methods you must master:

- `Locale.forLanguageTag(String languageTag)`: **parses an IETF BCP 47 language tag** and creates a `Locale` object.
- `locale.toLanguageTag()`: **represents a `Locale` as a syntactically well-formed BCP 47 language tag string**.

Short example:

~~~java
import java.util.Locale;

Locale locale = Locale.forLanguageTag("vi-VN");
String tag = locale.toLanguageTag();

System.out.println(locale.getLanguage()); // vi
System.out.println(locale.getCountry());  // VN
System.out.println(tag);                  // vi-VN
~~~

The snippet above is a **fragment that must be placed inside a Java method**. This API has existed since Java 7 and **is still supported in Java 17+**; a complete compilable and runnable example is provided in Section 7.

After this lesson, you will be able to read and write BCP 47 properly, understand case normalization, choose between lenient parsing and strict syntax checking, handle Unicode locale extensions, and avoid false assumptions about round-tripping.

## 2. What is a BCP 47 Language Tag?

**BCP 47** is a language tag format that uses a **hyphen `-`** to separate components (*subtags*). In common cases:

~~~text
language[-Script][-REGION][-variant...][-extension...]
   vi       (no script)       VN
   zh             Hant         TW
   en             (none)       US      -u-ca-gregory
~~~

Important components:

| Component | Meaning | Examples |
| --- | --- | --- |
| Language | Language code, usually ISO 639 | `vi`, `en`, `ja`, `zh` |
| Script | Writing system (ISO 15924), 4 letters | `Latn`, `Cyrl`, `Hant`, `Hans` |
| Region | Country/region (2 letters or standard numeric region code) | `VN`, `US`, `TW`, `419` |
| Variant | Language variant per BCP 47 rules | `de-CH-1901` |
| Extension | Extension options, commonly Unicode extension `u` | `en-US-u-nu-thai` |
| Private use | Agreed-upon part between parties, prefix `x` | `en-x-company` |

Examples:

- `vi-VN`: Vietnamese in Vietnam.
- `en-US`: English in the United States.
- `zh-Hant-TW`: Chinese, Traditional Han script, Taiwan region.
- `sr-Latn-RS`: Serbian written in Latin script, Serbia region.
- `en-US-u-ca-gregory-nu-latn`: US English with Gregorian calendar and Latin digits preferences as a Unicode locale extension.

**Do not confuse the BCP 47 format with `Locale.toString()`**: `toString()` uses Java's own technical representation, typically with underscores `_`. For URLs, APIs, configuration, or data exchange, use **`toLanguageTag()`** instead of `toString()`.

A language tag **does not describe the character encoding of a text string**. `vi-VN` does not mean "UTF-8"; encoding, Unicode normalization (`NFC/NFD`), and `Locale` selection are separate concerns.

## 3. `Locale.forLanguageTag(String)`: String → Locale

### Syntax and Meaning

~~~java
public static Locale forLanguageTag(String languageTag)
~~~

Example:

~~~java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale traditionalChinese =
        Locale.forLanguageTag("zh-Hant-TW");

System.out.println(vietnamese.getLanguage());   // vi
System.out.println(vietnamese.getCountry());    // VN
System.out.println(traditionalChinese.getScript());  // Hant
~~~

These are illustrative fragments inside a method. `getLanguage()` returns the language code; `getScript()` returns the script code; `getCountry()` returns the territory/region (the method is named `getCountry` for API history reasons, but a BCP 47 tag can use a numeric region code).

`forLanguageTag` decodes the tag according to `Locale` rules, normalizing several fields into canonical/common forms:

- Language to **lowercase**, e.g. `EN` → `en`.
- Script to **title case (first letter uppercase)**, e.g. `hANT` → `Hant`.
- Region to **uppercase** for two-letter codes, e.g. `us` → `US`.
- Extensions normalized to lowercase and ordered according to defined rules when rendered.
- Variants have specific compatibility rules and cases; you should not promise that all strings will be preserved verbatim.

Therefore:

~~~java
Locale loc = Locale.forLanguageTag("ZH-hant-tw");
System.out.println(loc.toLanguageTag()); // zh-Hant-TW
~~~

Two representations with different casing can be equivalent in locale information. If you need to compare locales, compare the **normalized objects/properties**, rather than using case-sensitive string comparison on raw input tags.

### `forLanguageTag` Performs *Lenient* Parsing

A common pitfall: **`forLanguageTag` does not reject every malformed tag**. According to the Java SE 17 documentation, when encountering an invalid subtag, the method **ignores the first ill-formed subtag and everything following it**.

~~~java
Locale parsed = Locale.forLanguageTag("en-US-@");
System.out.println(parsed.toLanguageTag()); // en-US
~~~

The original tag contains the invalid `@`, yet the preceding `en-US` part is still retained. If input comes from HTTP/APIs and you need **strict error detection**, do not use `forLanguageTag` as a strict validator.

Wrong separator case:

~~~java
Locale wrong = Locale.forLanguageTag("en_US");
System.out.println(wrong.toLanguageTag()); // und
~~~

`en_US` is not a BCP 47 tag using `-`. In this example, Java cannot parse a valid language part and represents the result as `und` (*undetermined*). **Do not blindly replace every `_` with `-` if the data has no clear contract**; standardize on BCP 47 format right at the system boundary.

### Handling `null`

~~~java
Locale.forLanguageTag(null); // throws NullPointerException
~~~

The line above only illustrates error behavior and should not be run directly without `try/catch`. The application must define its own policy for `null`, empty strings, undetermined tags, or unsupported tags. Do not silently pick the default locale for every invalid input if doing so causes the system to switch languages unexpectedly.

## 4. `locale.toLanguageTag()`: Locale → String

### Syntax and Meaning

~~~java
public String toLanguageTag()
~~~

Example:

~~~java
Locale locale = new Locale.Builder()
        .setLanguage("sr")
        .setScript("Latn")
        .setRegion("RS")
        .build();

System.out.println(locale.toLanguageTag()); // sr-Latn-RS
~~~

`Locale.Builder` is the current public API for creating a `Locale` with BCP 47 components, including script and extensions.

**Unlike `toString()`**, `toLanguageTag()` returns a syntactically well-formed BCP 47 tag suitable for data exchange. It may **normalize, convert, or omit** components that cannot be represented under BCP 47 rules (especially if the `Locale` was built from legacy ill-formed data).

Some important outputs:

| Object or input | `toLanguageTag()` result | What to understand |
| --- | --- | --- |
| `Locale.forLanguageTag("vi-VN")` | `vi-VN` | Basic tag |
| `Locale.forLanguageTag("EN-us")` | `en-US` | Case normalization |
| `Locale.forLanguageTag("ZH-hant-tw")` | `zh-Hant-TW` | Language/script/region normalization |
| `new Locale.Builder().setLanguage("sr").setScript("Latn").setRegion("RS").build()` | `sr-Latn-RS` | Build locale from explicit fields |
| `Locale.ROOT` | `und` | Root locale with no specified language |
| `Locale.forLanguageTag("en_US")` | `und` | Underscore `_` makes BCP 47 input ill-formed in this example |

`und` is the BCP 47 subtag meaning **undetermined language**. When a `Locale` has an empty language (such as `Locale.ROOT`), `toLanguageTag()` produces `und`. Conversely, `Locale.forLanguageTag("und")` maps the language code back to an empty string. This is **not an encoding error**.

### Representable Does Not Mean Registered Code

Javadoc only promises that `toLanguageTag` produces a string that is **well-formed** per BCP 47 syntax; it does not promise that every subtag is registered in the IANA registry. A system can generate a syntactically valid code that does not represent a registered language/region or one supported by a localization service.

Separate three concepts:

1. **Syntactically well-formed**: valid character structure, separators, and subtag lengths.
2. **Registered/recognized**: language, script, region, and variant are actually registered/recognized.
3. **Supported by service**: the formatting library and resource bundle actually have the required data for that locale.

`forLanguageTag` and `Locale.Builder` do not replace the list of locales your application actually supports.

## 5. Normalization and Round-Trip: Not Always Symmetric

Two conversions are often chained together:

~~~java
Locale parsed = Locale.forLanguageTag(inputTag);
String normalizedTag = parsed.toLanguageTag();

Locale again = Locale.forLanguageTag(normalizedTag);
~~~

For common well-formed tags, this process is usually stable:

~~~java
Locale a = Locale.forLanguageTag("EN-us");
Locale b = Locale.forLanguageTag(a.toLanguageTag());

System.out.println(a.toLanguageTag()); // en-US
System.out.println(a.equals(b));       // true
~~~

However, **Java SE 17 explicitly states that `toLanguageTag()` and `forLanguageTag()` are not guaranteed to round-trip in all cases**. Some ill-formed input strings have their tails truncated; some legacy locales have variants that cannot be represented verbatim; and some conversion rules exist for compatibility.

Therefore, distinguish:

- **String round-trip:** `inputTag.equals(parsed.toLanguageTag())` is **not guaranteed**. Even `EN-us` becoming `en-US` already changes the string.
- **Locale object round-trip:** `Locale.forLanguageTag(locale.toLanguageTag()).equals(locale)` is also **not an absolute guarantee** across all `Locale` sources.
- **Common use case:** use the normalized tag for storage/exchange after verifying that the input is well-formed and in the supported list.

If the system needs to preserve the exact characters the user entered for auditing purposes, **store the original input separately**. Do not use `toLanguageTag()` as a byte-preserving function.

## 6. Unicode Locale Extensions: Calendar and Numbering Examples

BCP 47 allows extensions. `Locale` supports the Unicode locale extension starting with `u`; some common **keys/types**:

| Key | Common meaning | Examples |
| --- | --- | --- |
| `ca` | Calendar type | `ca-buddhist`, `ca-gregory` |
| `nu` | Numbering system | `nu-thai`, `nu-latn` |
| `co` | Collation/sorting rules | `co-phonebk` |
| `hc` | Hour cycle | `hc-h12`, `hc-h23` |

Tag with extension:

~~~text
zh-Hant-TW-u-ca-buddhist-nu-thai
│   │   │  │  │            └── Thai digits
│   │   │  │  └── Buddhist calendar type
│   │   │  └── Unicode locale extension
│   │   └── Region TW
│   └── Script Hant
└── Language zh
~~~

Access individual fields using typed APIs:

~~~java
Locale detailed = Locale.forLanguageTag(
        "ZH-hant-tw-u-nu-thai-ca-buddhist");

System.out.println(detailed.toLanguageTag());
// zh-Hant-TW-u-ca-buddhist-nu-thai

System.out.println(detailed.getUnicodeLocaleType("ca"));
// buddhist

System.out.println(detailed.getUnicodeLocaleType("nu"));
// thai
~~~

The two keys in the input string are ordered `nu` then `ca`, but on output, Java sorts keys in canonical order `ca` then `nu`. This illustrates **same meaning but different string representation**.

Related APIs:

- `getExtension(Locale.UNICODE_LOCALE_EXTENSION)`: returns the content string of extension `u` (or `null` if absent).
- `getUnicodeLocaleKeys()`: returns the set of present Unicode locale keys.
- `getUnicodeLocaleType("ca")`: returns the corresponding type, or `null` if the key is absent.
- `Locale.Builder.setUnicodeLocaleKeyword("nu", "latn")`: builds/modifies a Unicode locale key with syntax validation.

**Note:** carrying `u-ca-*` or `u-nu-*` in a tag **does not guarantee** that every formatter, provider, or runtime will apply that exact preference. Actual behavior depends on the localization API and data available in the JDK, library, or application.

## 7. Standalone Runnable Java 17+ Program

The example below demonstrates: two-way conversion, case normalization, script/region, Unicode locale extensions, handling ill-formed input, and `Locale.ROOT`. No dependencies outside the JDK are needed.

Create file **`LocaleTagDemo.java`**:

~~~java
import java.util.Locale;
import java.util.IllformedLocaleException;

public class LocaleTagDemo {
    public static void main(String[] args) {
        Locale vietnamese = Locale.forLanguageTag("vi-VN");
        System.out.println("vi: " + vietnamese.toLanguageTag());

        Locale complex = Locale.forLanguageTag(
                "ZH-hant-tw-u-nu-thai-ca-buddhist");
        System.out.println("normalized: " + complex.toLanguageTag());
        System.out.println("language: " + complex.getLanguage());
        System.out.println("script: " + complex.getScript());
        System.out.println("region: " + complex.getCountry());
        System.out.println(
                "calendar: " + complex.getUnicodeLocaleType("ca"));
        System.out.println(
                "numbers: " + complex.getUnicodeLocaleType("nu"));

        Locale fromBuilder = new Locale.Builder()
                .setLanguage("sr")
                .setScript("Latn")
                .setRegion("RS")
                .build();
        System.out.println("builder: " + fromBuilder.toLanguageTag());

        // forLanguageTag ignores the ill-formed segment and everything following it.
        Locale lenient = Locale.forLanguageTag("en-US-@");
        System.out.println("lenient: " + lenient.toLanguageTag());

        // Builder can report an error if the tag is ill-formed.
        try {
            new Locale.Builder().setLanguageTag("en-US-@");
            System.out.println("strict: accepted");
        } catch (IllformedLocaleException expected) {
            System.out.println("strict: rejected");
        }

        System.out.println("root: " + Locale.ROOT.toLanguageTag());

        // This specific case round-trips successfully;
        // do not infer that every Locale behaves this way.
        System.out.println("round-trip: " +
                Locale.forLanguageTag(complex.toLanguageTag())
                        .equals(complex));

        // BCP 47 uses '-', not '_'.
        System.out.println("underscore: " +
                Locale.forLanguageTag("en_US").toLanguageTag());
    }
}
~~~

Compile and run with **JDK 17+** in the directory containing the file:

~~~bash
javac --release 17 LocaleTagDemo.java
java LocaleTagDemo
~~~

`stdout`:

~~~text
vi: vi-VN
normalized: zh-Hant-TW-u-ca-buddhist-nu-thai
language: zh
script: Hant
region: TW
calendar: buddhist
numbers: thai
builder: sr-Latn-RS
lenient: en-US
strict: rejected
root: und
round-trip: true
underscore: und
~~~

Explanation:

1. `vi-VN` is parsed into `Locale` and serialized back in the same BCP 47 form.
2. `ZH-hant-tw-u-nu-thai-ca-buddhist` is case-normalized and its extension keys are sorted, rather than simply copying the raw string.
3. `getLanguage`, `getScript`, `getCountry` yield `zh`, `Hant`, `TW`.
4. `getUnicodeLocaleType` accurately reads `ca=buddhist` and `nu=thai`.
5. `Locale.Builder` constructs `sr-Latn-RS` from individual fields.
6. `forLanguageTag` accepts the well-formed prefix of `en-US-@` and returns `en-US`; `Builder` rejects the same string and throws `IllformedLocaleException`.
7. `Locale.ROOT` has no specific language so it is represented as `und`.
8. Round-trip with `complex` here returns `true`. The program **does not** verify or claim that round-trip always holds for every `Locale`.
9. The string `en_US` is ill-formed for BCP 47 in this example, so it yields `und`.

The output here consists of Java API parsing/tag information, not language names or number/date formatting results that may depend on each runtime's locale data.

## 8. When Strict Syntax Checking Is Needed: Locale.Builder

If your API receives tags from users and **must reject** ill-formed tags instead of silently truncating them, use:

~~~java
import java.util.IllformedLocaleException;
import java.util.Locale;

static Locale parseStrictLanguageTag(String rawTag) {
    if (rawTag == null || rawTag.isBlank()) {
        throw new IllegalArgumentException("Missing language tag");
    }

    try {
        return new Locale.Builder()
                .setLanguageTag(rawTag)
                .build();
    } catch (IllformedLocaleException ex) {
        throw new IllegalArgumentException(
                "Malformed language tag: " + rawTag, ex);
    }
}
~~~

This is **a method to place inside an application class**, not a standalone Java program. `String.isBlank()` is available in Java 17. Unlike `forLanguageTag`, `Locale.Builder.setLanguageTag` normally throws `IllformedLocaleException` for ill-formed tags.

You can also construct a locale from individual fields using `Builder`:

~~~java
Locale serbian = new Locale.Builder()
        .setLanguage("sr")
        .setScript("Latn")
        .setRegion("RS")
        .build();
~~~

**Important:** `Builder` verifies syntax; it does not assert that all subtags are registered in the IANA Language Subtag Registry or that every locale is actually supported by the application. If the UI only supports `vi-VN`, `en-US`, `ja-JP`, you **must add a separate allowlist check** after parsing.

Design example when receiving a locale from a request:

~~~java
// Code inside an endpoint that already has the parseStrictLanguageTag method.
Locale requested = parseStrictLanguageTag(rawTag);

if (!SUPPORTED_LOCALES.contains(requested)) {
    throw new IllegalArgumentException("Unsupported locale");
}
~~~

This is only an **illustrative fragment**; `rawTag` and `SUPPORTED_LOCALES` are supplied by the application. `SUPPORTED_LOCALES` should be defined as a fixed managed set of `Locale`s, rather than taken from all locales on the machine. Do not use strict parsing as a security authorization mechanism: locale is configuration/presentation data, whereas access permissions must be checked separately.

### Parser Selection Table

| Need | Suitable approach | Why |
| --- | --- | --- |
| Read valid BCP 47 tag from trusted source | `Locale.forLanguageTag(tag)` | Simple, returns a `Locale` |
| Normalize tag for exchange | `Locale.forLanguageTag(tag).toLanguageTag()` | Yields normalized string assuming valid input |
| Reject invalid syntax instead of silently truncating tail | `new Locale.Builder().setLanguageTag(tag).build()` | Throws `IllformedLocaleException` |
| Build locale from language/script/region/extensions | `Locale.Builder` | Clear structure with syntax validation |
| Restrict to product-supported languages | Parse then check against allowed locale set | Valid syntax does not imply the app has translations |
| Parse full `Accept-Language` with `q` weights | `Locale.LanguageRange.parse(...)` and proper matching | The header is a **list**, not a single language tag |
| Preserve exact input string for auditing | Store raw input separately | Normalization can alter the string |

## 9. Connection to Multilingual Applications and Unicode

### 9.1. Passing Locale to Localization APIs

Once you have a `Locale`, pass it to the API performing formatting/display:

~~~java
import java.text.NumberFormat;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

Locale locale = Locale.forLanguageTag("vi-VN");

NumberFormat numberFormat = NumberFormat.getNumberInstance(locale);
String amount = numberFormat.format(1234567.89);

DateTimeFormatter dateFormatter =
        DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM)
                .withLocale(locale);
~~~

This is an **illustrative fragment** (must be inside a method), with no guaranteed stdout: formatting results and resources can vary by JDK/provider/CLDR and application choices. Note that `DateTimeFormatter` operates on appropriate Java Time date/time types rather than deriving a time zone from `Locale`. **Locale and time zone are two separate concepts**.

In web applications, it is better to pass `Locale` per request or context rather than calling `Locale.setDefault(...)` per user: the default locale is shared state across the JVM and easily leaks across concurrent requests on different threads.

### 9.2. `Accept-Language` Is Not a Single Tag

An HTTP header may look like:

~~~text
Accept-Language: vi-VN, en-US;q=0.8, en;q=0.7
~~~

The string after the colon **is not a single BCP 47 tag**. Do not call:

~~~java
// Wrong intent: the header contains a weighted list.
Locale.fromLanguageTag("vi-VN, en-US;q=0.8");
~~~

The line above is an **anti-example of API intent**, not runnable code: in Java 17 there is **no** `Locale.fromLanguageTag`. The real API is `Locale.forLanguageTag`, yet **you must not pass the whole header to it either**. When handling priority lists, use `Locale.LanguageRange.parse(...)` to parse the header value, then `Locale.lookup(...)` or `Locale.filter(...)` to select a locale from the supported set. HTTP frameworks can also handle this step.

### 9.3. Locale Does Not Replace Unicode Normalization

`Locale.forLanguageTag("vi-VN")` only selects locale metadata; it **does not convert** Vietnamese characters to Unicode NFC, does not fix UTF-8 content, and does not change the code points of any string.

If the problem is comparing Unicode strings with different combining sequences, use the appropriate API such as `java.text.Normalizer` per text-processing requirements; if the problem is formatting numbers/dates/strings according to local conventions, pass `Locale` as a parameter to the formatter. Avoid mixing these two tasks.

## 10. Common Pitfalls

| Symptom | Cause | Solution |
| --- | --- | --- |
| `en_US` becomes `und` | Using `_`, not BCP 47 `-` | Normalize input protocol to `en-US` at trusted sources |
| `EN-us` prints as `en-US` | `Locale` normalizes case | Compare semantic meaning instead of requiring exact character preservation |
| `forLanguageTag("en-US-@")` returns `en-US` | Lenient parser drops invalid part and tail | Use `Locale.Builder.setLanguageTag` if bad syntax must be rejected |
| `Builder` accepts an odd/unrecognized code | Builder checks syntax, not registry or translation packs | Add check against application's supported locale set |
| `toLanguageTag()` differs from original string | Normalization, extension sorting, compatibility conversions | Store raw input separately if exact preservation is needed |
| `Locale.ROOT.toLanguageTag()` returns `und` | Language undetermined | Treat `und`/empty language as a defined state |
| Extensions lost when using other representations | `toString()` is not BCP 47 exchange format | Store/exchange via `toLanguageTag()` and parse with `forLanguageTag` |
| Setting `ca-buddhist` does not produce expected formatter output | Provider/API lacks full option support | Test on target JDK/provider and select an appropriate formatter |
| Changing `Locale.setDefault` per request | Default is shared across the entire JVM | Pass explicit `Locale` per request/formatter |
| `NullPointerException` when parsing | Calling `forLanguageTag(null)` | Check for null at system boundaries |
| Treating entire `Accept-Language` as one tag | Header is a list of languages and `q` weights | Use `Locale.LanguageRange` or HTTP framework resolution |
| Assuming tag indicates UTF-8/UTF-16 | Locale and encoding are two different concepts | Handle charset and Unicode normalization separately |

## 11. Implementation Checklist

1. Standardize exchange data on **BCP 47** with `-`, such as `vi-VN`, instead of the debug string `Locale.toString()`.
2. Choose `Locale.forLanguageTag(tag)` when parsing from a trusted source where lenient rules are acceptable.
3. Choose `Locale.Builder.setLanguageTag(tag)` when ill-formed tags must be rejected; handle `IllformedLocaleException` explicitly.
4. Do not equate **well-formed** with **registered** or **having translations/resources**; verify against the product's supported locale list.
5. Before comparing or storing, understand that `toLanguageTag()` can normalize case and sort extensions.
6. Do not promise absolute round-trip fidelity for every `Locale` object or input string.
7. Use `getLanguage`/`getScript`/`getCountry` and `getUnicodeLocaleType` when logic needs individual components, instead of splitting strings manually by `-` positions.
8. Do not pass an entire HTTP `Accept-Language` header (with commas/`q`) to `forLanguageTag`; use a language-range parser.
9. Pass `Locale` explicitly to formatters per request; do not mutate the global default to serve individual users.
10. Separate locale selection from character encoding, Unicode normalization, and time zone settings.
11. Test against the actual JDK, providers, and language list supported by the application.

**Key takeaway:**

~~~text
BCP 47 String --Locale.forLanguageTag--> Locale
Locale         --locale.toLanguageTag-->  BCP 47 String

Examples:
"ZH-hant-tw" -> Locale -> "zh-Hant-TW"
"en-US-@"    -> Locale -> "en-US"      (lenient parser!)
Locale.ROOT  ------------> "und"
~~~

`forLanguageTag` and `toLanguageTag` are a convenient API pair for **interpreting and representing language tags**, but they are **not a comprehensive validator and not a lossless preservation function for every string or Locale**.

## Current Java References

- [Java SE 17 — java.util.Locale](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html): `forLanguageTag`, `toLanguageTag`, locale structure, Unicode extensions, normalization rules, and round-trip limits.
- [Java SE 17 — Locale.Builder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.Builder.html): building well-formed locales, `setLanguageTag`, `setLanguage`, `setScript`, `setRegion`, and `setUnicodeLocaleKeyword`.
- [Java SE 17 — Locale.LanguageRange](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.LanguageRange.html): handling weighted language priority lists.
- [IETF RFC 5646 — Tags for Identifying Languages](https://www.rfc-editor.org/rfc/rfc5646): standard BCP 47 rules.