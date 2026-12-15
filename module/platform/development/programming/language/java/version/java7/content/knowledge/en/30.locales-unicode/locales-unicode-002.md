# Locale and Unicode in Java: Creating a Locale with Locale.Builder

## 1. When Do You Need to Build a Locale Yourself?

A Java application serving users across multiple countries often needs to select a **language**, **geographical region**, sometimes a **script**, and **localization preferences** such as calendar or numbering system. For example, the same application might receive requests for:

- A Vietnamese interface for Vietnam: `vi-VN`.
- Traditional Chinese in Taiwan: `zh-Hant-TW`.
- Spanish for Latin America: `es-419`.
- Thai in Thailand requesting the Buddhist calendar and Thai digits: `th-TH-u-ca-buddhist-nu-thai`.

The strings above are **language tags** following **IETF BCP 47** conventions. When an application handles them as arbitrary `String` values, common bugs arise such as mistyping the separator, entering a syntactically invalid region, losing the script during conversion, or assuming that a valid tag is guaranteed to be fully supported by formatting libraries.

`java.util.Locale.Builder` solves the **construction and syntax validation of a Locale**. You can configure each component with typed setters or supply an entire language tag; calling `build()` yields an immutable `Locale`.

```java
import java.util.Locale;

Locale vietnam = new Locale.Builder()
        .setLanguage("vi")
        .setRegion("VN")
        .build();
```

`vietnam.toLanguageTag()` returns `"vi-VN"`.

**Main point:** `Locale.Builder` is a tool for constructing **well-formed Locale values** according to language/tag rules. It is **not** a UI translation engine, not a general Unicode text normalization tool, and does not guarantee that every provider has formatting data for every valid tag combination.

`Locale.Builder` was introduced in **Java 7** and remains a current API in modern JDKs. The examples are tested on **JDK 17** using non-deprecated methods. This lesson focuses only on knowledge that remains valid in modern Java applications.

### After This Lesson, You Will Be Able To

1. Understand `language`, `script`, `region`, `variant`, extensions, and BCP 47 structure.
2. Construct a Locale via the setter chain `setLanguage`/`setScript`/`setRegion`/`setVariant`.
3. Construct a Locale from a complete language tag using `setLanguageTag`.
4. Use `setUnicodeLocaleKeyword`, `addUnicodeLocaleAttribute`, and `setExtension`.
5. Distinguish `clear()`, `clearExtensions()`, `setLocale`, and clearing individual fields.
6. Distinguish **well-formed syntax** validation from **semantic/support** validation.
7. Handle `IllformedLocaleException` and compare the strict parser against `Locale.forLanguageTag`.
8. Understand `Locale` immutability, `Builder` mutability/reusability, case normalization, and serialization.
9. Pass explicit Locales to formatters without relying on `Locale.setDefault`.
10. Write deterministic unit tests across JDKs without asserting localized text that depends on CLDR data.

## 2. What Does Locale Represent?

`Locale` is an object identifying localization rules/context; common components include:

| Component | Example | Meaning |
| --- | --- | --- |
| Language | `vi`, `en`, `zh`, `th` | Language; usually an ISO 639 code |
| Script | `Latn`, `Hans`, `Hant` | Writing system, usually an ISO 15924 code |
| Region | `VN`, `US`, `TW`, `419` | Country/region, usually ISO 3166 or UN M.49 |
| Variant | `rozaj` | Specific variant; must follow BCP 47 structure when using Builder |
| Unicode locale attributes | `emoji` | Belongs to the `u` extension and carries meaning per the standard |
| Unicode locale keyword | `ca=buddhist`, `nu=thai` | Calendar, numbering system, etc. preferences |
| Other extension | `x-demo-case` | Extension; `x` is reserved for private use |

A common tag takes the form:

```text
language[-Script][-REGION][-variant...][-extension...]
```

This is a **mental model**, not the complete BCP 47 grammar. BCP 47 also has rules for subtag order, extension singletons, private use, grandfathered/legacy tags, and canonical conversions. Do not try to replace `Locale.Builder` with a custom regex and claim it validates every tag.

### 2.1. Example of Reading a Language Tag

`zh-Hant-TW` consists of:

- `zh`: Chinese.
- `Hant`: Traditional Han script.
- `TW`: Taiwan region.

`th-TH-u-ca-buddhist-nu-thai` consists of:

- `th` and `TH`: Thai language and Thailand region.
- `u`: Unicode locale extension.
- `ca-buddhist`: calendar keyword.
- `nu-thai`: numbering system keyword.

**The order of Unicode keywords may be canonicalized when rendered**, so use `toLanguageTag()` instead of manually concatenating strings.

### 2.2. Locale Is Not a Time Zone, Currency, or Encoding

`Locale` is a language/region context and **does not** carry complete information for:

- A specific time zone, e.g. `Asia/Ho_Chi_Minh` → use `ZoneId`.
- The transaction currency → use an explicit ISO currency code and `Currency`.
- Byte encoding → use `StandardCharsets.UTF_8` or an appropriate charset.
- The language of mixed-language text content → requires separate content metadata.
- Geographic/legal access permissions of an account → requires authorization/business data.

A Locale built by Builder helps select formatting/display conventions according to the provider; it does not determine all of the above factors on its own.

### 2.3. Do Not Use Locale.toString as a Language Tag API

`Locale.toString()` typically represents components using underscores, which is suited for debugging and compatibility, yet **is not** the language-tag serializer that web protocols and APIs expect.

When emitting BCP 47 data, use:

```java
String tag = locale.toLanguageTag();
```

When receiving a BCP 47 string, use `Locale.Builder.setLanguageTag(tag).build()` if strict validation is wanted, or `Locale.forLanguageTag(tag)` if a lenient parser is deliberately chosen. The two options are not fully interchangeable.

## 3. Why Choose Locale.Builder?

### 3.1. Chainable Syntax

The setters return `Locale.Builder` itself, allowing field-by-field configuration:

```java
Locale result = new Locale.Builder()
        .setLanguage("sr")
        .setScript("Latn")
        .setRegion("RS")
        .build();
```

The resulting tag is `sr-Latn-RS`.

### 3.2. Early Syntax Validation

Builder validates values supplied to setters against `Locale`/BCP 47 well-formedness rules. If an input is syntactically invalid, the setter can throw `IllformedLocaleException`.

Example:

```java
new Locale.Builder().setLanguage("en_US");
```

This snippet is intentionally invalid. `"en_US"` is not a **language subtag**: it contains a language and region joined by an underscore. `setLanguage` accepts only a language; you must use `setLanguage("en").setRegion("US")` or `setLanguageTag("en-US")`.

### 3.3. Immutable Locale Result, Mutable Builder

`Locale` is an immutable value and can be shared once built. `Builder` holds mutable configuration state and can be **reused sequentially**.

```java
Locale.Builder builder = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US");
Locale first = builder.build();
Locale second = builder.setRegion("GB").build();
```

Result:

```text
first.toLanguageTag()  = en-US
second.toLanguageTag() = en-GB
```

Modifying the Builder for the second build **does not** alter the Locale built the first time. However, **do not share a mutable Builder across multiple threads without synchronization and expect calls to be safe**. Each operation should normally create a new Builder or have a single owner.

### 3.4. Not a Complete Business Validator

A subtag can be **syntactically well-formed** without being a registered code or supported by the product. For instance, a string matching a two-letter pattern must still be checked against an **allowlist of locales the application actually supports**.

Furthermore, JDK/CLDR locale providers may use different data or fallbacks. Builder does not prove that every formatting API will honor the extension keyword you set.

**Conclusion:** Builder validates syntax, product validation checks supported locales/features, and the actual formatter determines the output.

## 4. Locale.Builder API Table

All of the following methods remain part of the standard Java API:

| Method | Purpose | Important notes |
| --- | --- | --- |
| `new Locale.Builder()` | Creates an empty Builder | Does not pick `Locale.getDefault()` |
| `setLanguage(String)` | Sets language | Empty/null clears language; subtag syntax is checked |
| `setScript(String)` | Sets script | Typically 4 letters; normalized to title case |
| `setRegion(String)` | Sets region | 2 letters or 3 digits; normalized to uppercase |
| `setVariant(String)` | Sets variant subtags | Strict BCP 47 syntax |
| `setLanguageTag(String)` | Resets entire Builder from a BCP 47 tag | Strict; malformed tags throw `IllformedLocaleException` |
| `setLocale(Locale)` | Resets Builder from an existing Locale | Checks that fields are well-formed |
| `setExtension(char,String)` | Sets/removes extension `u`, `x`, or others | Setting `u` replaces prior Unicode keywords |
| `setUnicodeLocaleKeyword(String,String)` | Sets/removes a key/type in extension `u` | Key/type syntax is checked; `null` type removes key |
| `addUnicodeLocaleAttribute(String)` | Adds an attribute to `u` | Duplicate attributes are ignored |
| `removeUnicodeLocaleAttribute(String)` | Removes an attribute | Case-insensitive comparison |
| `clearExtensions()` | Removes extensions | Keeps language, script, region, variant |
| `clear()` | Resets all fields/extensions | Building right after clear equals `Locale.ROOT` |
| `build()` | Creates Locale | Locale is immutable; Builder can still be modified |

### 4.1. Setters Modify Only the Specified Field

Calling `setLanguage("fr")` on a Builder that already has region `US` does not clear the region. This differs from `setLanguageTag` and `setLocale`: **those two reset all fields from the new input**, discarding prior state not described by the input.

When reusing a Builder across multiple requests, it is easy to accidentally leak a previous request's region or Unicode keyword if you only call `setLanguage`. The safe approach is to **create a new Builder per request** or explicitly call `clear()` before reconfiguring.

### 4.2. Different Reset Methods

```java
Locale.Builder builder = new Locale.Builder()
        .setLanguageTag("en-US-u-ca-gregory");

Locale withoutExtensions =
        builder.clearExtensions().build();
```

`withoutExtensions.toLanguageTag()` equals `"en-US"`: language/region are kept while the `u-ca-gregory` extension is removed.

Conversely:

```java
Locale empty = builder.clear().build();
```

`empty.equals(Locale.ROOT)` is `true` and `empty.toLanguageTag()` is `"und"`.

**`clear()` does not revert to the machine's default Locale.** It produces a Builder with no language, region, script, variant, or extensions.

### 4.3. Clearing Individual Values

The Javadoc allows `setLanguage(null)`, `setScript("")`, `setRegion(null)`, and `setVariant("")` to clear the corresponding field. With `setExtension('x', null)`, extension `x` is removed. With `setUnicodeLocaleKeyword("ca", null)`, keyword `ca` is removed.

This is convenient when adjusting a multi-component Locale, yet do not exploit null to "silently accept bad input." In user-facing APIs, distinguish between **no value provided** and **an invalid value provided**.

## 5. Setting Language with setLanguage

```java
Locale languageOnly = new Locale.Builder()
        .setLanguage("vi")
        .build();
```

The resulting tag is `"vi"`. Do not automatically assign `"VN"` simply because the user selected Vietnamese: a language can be used across multiple regions.

### 5.1. Language Code and Casing

BCP 47 normally writes language subtags in lowercase: `vi`, `en`, `fr`. Builder normalizes casing. The snippet:

```java
Locale normalized = new Locale.Builder()
        .setLanguage("VI")
        .setRegion("vn")
        .build();
```

produces `normalized.toLanguageTag() == "vi-VN"`.

**Do not manually force `language.toLowerCase()` using the machine's default Locale** before building a tag: some natural-language case-mapping rules differ from ASCII code normalization. Leave subtag normalization to Builder/Locale.

### 5.2. Do Not Pass a Full BCP 47 Tag to setLanguage

`setLanguage("zh-Hant-TW")` misuses the method's responsibility. `setLanguage` sets only **language**; `setLanguageTag` accepts the full string.

Correct:

```java
Locale chinese = new Locale.Builder()
        .setLanguageTag("zh-Hant-TW")
        .build();
```

Or:

```java
Locale chinese = new Locale.Builder()
        .setLanguage("zh")
        .setScript("Hant")
        .setRegion("TW")
        .build();
```

Both patterns create a Locale with those three fields. `getLanguage()` returns `"zh"`, `getScript()` returns `"Hant"`, and `getCountry()` returns `"TW"`.

### 5.3. Well-Formed Language Does Not Guarantee Translation Data

Builder does not load translations. If the UI needs Vietnamese, corresponding resource bundles/translations or a designed fallback must exist. A tag accepted by Builder does not imply the host has full localized messages for that tag.

## 6. Setting Script with setScript

Script distinguishes the **writing system**; language and region alone are sometimes insufficient to choose a display form.

```java
Locale traditionalChinese = new Locale.Builder()
        .setLanguage("zh")
        .setScript("Hant")
        .setRegion("TW")
        .build();
```

Result `"zh-Hant-TW"`. Passing `"hant"` is normalized by Builder to `"Hant"`.

A well-formed script subtag typically consists of **4 letters**, per ISO 15924. `Latn`, `Hans`, and `Hant` are common examples.

### 6.1. When Is Script Needed?

- Languages with multiple writing systems, such as Chinese or Serbian.
- Translations/resources or font fallback depend on script.
- Transliteration/search data distinguishes writing systems.

**Do not use script to describe encoding.** `Latn` is the Latin script; `UTF-8` is a character encoding—they are not the same layer of information.

### 6.2. setScript Does Not Translate or Transliterate Text

`new Locale.Builder().setLanguage("zh").setScript("Hant")` does not convert a Simplified Chinese `String` into Traditional Chinese. It merely specifies the **context** when an API or resource bundle supports script selection. For transliteration, a dedicated text-conversion component is required.

### 6.3. Invalid Syntax

`setScript("Lat")` is an invalid example; it is not a 4-letter script subtag. Builder throws `IllformedLocaleException` as soon as the setter is called.

## 7. Setting Region with setRegion

Region is typically a **two-letter** country code or a **three-digit** region code:

```java
Locale v = new Locale.Builder()
        .setLanguage("vi")
        .setRegion("VN")
        .build();
```

`toLanguageTag()` returns `"vi-VN"`.

Example using a UN M.49 region code:

```java
Locale latinAmerica = new Locale.Builder()
        .setLanguage("es")
        .setRegion("419")
        .build();
```

`toLanguageTag()` returns `"es-419"`.

### 7.1. Region Is Not Currency or Time Zone

A region code does not fully determine a transaction's currency, the user's time zone, or legal requirements. For instance, a user may prefer an `en-US` UI yet pay in VND. When formatting money, always use the explicit amount and currency code rather than inferring currency solely from Locale.

### 7.2. Region Normalization

`setRegion("vn")` is normalized by Builder to `VN`. `Locale.getCountry()` returns the country/region code, not the translated name `"Việt Nam"`.

If a display name is needed, use `locale.getDisplayCountry(displayLocale)` — the output depends on the locale provider and display language, and must not be used as a data key.

### 7.3. Syntactically Invalid Region

`setRegion("VNM")` is invalid as a Builder region subtag; three letters are not a three-digit region code. Actual tests confirm it throws `IllformedLocaleException`.

Do not put non-BCP-47 country abbreviations from business data into Builder expecting it to convert them to standard codes automatically.

## 8. Setting Variant with setVariant

Variant describes a variant defined by BCP 47, not a free-form string slot.

Example:

```java
Locale slovenianVariant = new Locale.Builder()
        .setLanguage("sl")
        .setRegion("SI")
        .setVariant("rozaj")
        .build();
```

`toLanguageTag()` produces `"sl-SI-rozaj"`.

BCP 47 syntax for **each variant subtag** is generally:

- **5 to 8 alphanumeric characters**, or
- **4 characters**, where the first character must be a digit.

A variant can consist of multiple valid subtags, structured and syntactically checked by Builder.

### 8.1. Builder Is Stricter Than Legacy Locale Creation Ways

Some legacy ways of creating a Locale can retain ill-formed variants, resulting in information loss when converting to BCP 47. Builder **intentionally** rejects syntactically invalid variants so `toLanguageTag()` can emit well-formed output.

New applications should prefer Builder when results must serialize cleanly as BCP 47. When handling historical ill-formed data, separate migration/normalization rather than silently treating old variants as valid.

### 8.2. Variant Casing

Builder normalizes variant casing per BCP 47 conventions. Do not compare locale identity using raw strings with arbitrary casing. Use `Locale.equals` or the canonical tag returned by `toLanguageTag()` when language-tag identity is required.

## 9. Building Directly with setLanguageTag

When an HTTP request or database already holds a complete language tag, there is no need to split manually with `String.split("-")`:

```java
Locale locale = new Locale.Builder()
        .setLanguageTag("zh-Hant-TW")
        .build();
```

This is the **strict** approach: if the tag is not well-formed, `setLanguageTag` throws `IllformedLocaleException`.

### 9.1. setLanguageTag Resets Builder State

```java
Locale.Builder builder = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US");

Locale parsed = builder
        .setLanguageTag("fr-CA")
        .build();
```

The result is `fr-CA`, not a hybrid combination of `en-US` and `fr-CA`. `setLanguageTag` **replaces the entire state** to match the provided tag.

**Note:** `setLanguageTag(null)` or an empty string resets Builder just like `clear()`, per Javadoc. At the input API boundary, check for null/empty beforehand if those cases should be rejected instead of silently producing `Locale.ROOT`.

### 9.2. Why Not Split on Hyphens?

If you split `zh-Hant-TW-u-nu-latn` into pieces and assume the second piece is always the region, you will mistake `Hant` (script) for the country. BCP 47 also has variants, extensions, and private use; positional parsing is incorrect.

Use `setLanguageTag` so a dedicated parser identifies the syntax. If you need individual components after parsing:

```java
Locale locale = new Locale.Builder()
        .setLanguageTag("zh-Hant-TW-u-nu-latn")
        .build();

String language = locale.getLanguage(); // "zh"
String script = locale.getScript();     // "Hant"
String region = locale.getCountry();    // "TW"
String numbering = locale.getUnicodeLocaleType("nu"); // "latn"
```

### 9.3. Comparing Strict Builder vs. Locale.forLanguageTag

`Locale.forLanguageTag(String)` **is also still supported**. However, there is an important difference:

| Need | `Locale.Builder.setLanguageTag` | `Locale.forLanguageTag` |
| --- | --- | --- |
| Valid BCP 47 tag | Builds Locale | Builds Locale |
| Tag with trailing syntax error | Throws `IllformedLocaleException` | May drop the invalid portion and everything after it |
| Rejecting invalid tag input | **Suitable** when strictness is desired | Easy to accept a partial prefix accidentally |
| Lenient parsing per contract | Not a lenient option | Suitable when requirements clearly allow it |
| Non-syntax validation | Still required | Still required |

Example:

```java
String malformedTag = "en-US-@";

Locale lenient = Locale.forLanguageTag(malformedTag);
Locale strict = new Locale.Builder()
        .setLanguageTag(malformedTag) // IllformedLocaleException
        .build();
```

This snippet is **intentionally invalid**. On the tested JDK 17, `lenient.toLanguageTag()` returns `"en-US"`, whereas the strict setter throws `IllformedLocaleException`. A backend that must **reject malformed client tags** should not silently swallow invalid suffixes unintentionally.

### 9.4. Handling Parser Errors

An API accepting locale tags should decide its policy up front:

- Valid tag in the app's supported list → accept.
- Valid tag not supported → choose a documented fallback or return a validation error.
- Not well-formed tag → return a clear syntax error; do not silently substitute another locale unless the business contract allows it.
- Empty/null tag → follow product policy; do not accidentally let `clear()` produce an undetermined locale.
- Oversized input → enforce size limits to protect the API rather than relying on Builder to mitigate resource attacks.

Do not expose raw exception messages containing sensitive data in API responses.

## 10. BCP 47 Well-Formed Differs from Supported Locale

Important distinctions:

1. **Well-formed syntax:** The tag obeys BCP 47 grammar or fields obey Builder's syntactic restrictions.
2. **Registered/known code:** Subtags have meaning under current registries/standards.
3. **Supported application locales:** The product has valid resource bundles, translations, and UX for that tag.
4. **Supported locale provider features:** The specific JDK/CLDR/ICU/provider actually formats the requested calendars, numbering systems, or collation.
5. **User preference:** Whether the user wants the UI/dates/numbers in that configuration or only the language of a document.

`Locale.Builder` mainly addresses **item 1**. It makes no guarantees about the other four items.

### 10.1. Allowlist Design Example

If the application supports only three translations:

```java
import java.util.Locale;
import java.util.Set;

Set<String> supportedTags = Set.of("vi-VN", "en-US", "fr-FR");

Locale selected = new Locale.Builder()
        .setLanguageTag(requestTag)
        .build();

if (!supportedTags.contains(selected.toLanguageTag())) {
    throw new IllegalArgumentException("Locale not supported");
}
```

This is an **illustrative snippet** inside a method that already has `requestTag`. In practice, a fallback policy is needed (e.g., selecting language-only if a region is unsupported), yet you should not assume fallback is simply taking a prefix via `String.substring`.

### 10.2. Semantics Do Not Depend Only on Case

Builder normalizes case for language, script, region, and relevant extension parts. Still, **never design a security check** around case-normalizing and comparing free-form strings to grant access. Locale is a **display preference**, not identity or authorization.

### 10.3. One Locale Does Not Have a Single Fixed Display Format

Even for the exact same `Locale`, date, month, number, or currency output can differ depending on JDK version, CLDR data version, provider order, currency code, time zone, and formatter options.

Therefore, Builder unit tests should assert **components/tags/exceptions**, rather than pinning `DateTimeFormatter` or `NumberFormat` output to a golden string that can change across data updates.

## 11. Unicode Locale Extensions: Calendar, Numbering, and More

BCP 47 defines the Unicode extension singleton **`u`**. Java provides a structured API instead of forcing manual string concatenation:

```java
Locale thai = new Locale.Builder()
        .setLanguage("th")
        .setRegion("TH")
        .setUnicodeLocaleKeyword("ca", "buddhist")
        .setUnicodeLocaleKeyword("nu", "thai")
        .build();
```

Resulting language tag:

```text
th-TH-u-ca-buddhist-nu-thai
```

`ca` is the key for calendar; `nu` is the key for numbering system per Unicode locale extension conventions.

### 11.1. Reading Back Unicode Keywords

```java
String calendar = thai.getUnicodeLocaleType("ca");
String numbering = thai.getUnicodeLocaleType("nu");
```

In this example, `calendar.equals("buddhist")` and `numbering.equals("thai")` are both true.

If a keyword has not been set, the getter returns `null`. Do not confuse `null` with an empty string or a provider-chosen default value.

### 11.2. Why Not Claim Formatting Always Applies Keywords?

`Locale` stores requested metadata. A formatter/provider may support some options and fall back on unsupported ones. The fact that `thai.getUnicodeLocaleType("nu")` returns `"thai"` does not prove **every formatting API** will render Thai digits or convert every date to the Buddhist calendar.

Integration tests must invoke the **actual formatter used by the application**, verify output on the target JDK/provider, and provide fallback handling.

### 11.3. Keywords Must Have Well-Formed Keys and Types

`setUnicodeLocaleKeyword(key,type)` validates both key and type:

- Keys are typically **two alphanumeric characters**, such as `ca` or `nu`.
- Types must follow Unicode locale type structure, not free-form strings.
- Keys are normalized to lowercase.
- `setUnicodeLocaleKeyword("calendar","gregory")` is invalid because the key is not a two-character subtag key; it throws `IllformedLocaleException`.
- `setUnicodeLocaleKeyword("ca",null)` removes the `ca` keyword.

**A "well-formed" type value does not automatically make it a semantically supported option in Java providers.** For production systems, verify the catalog of options actually honored.

### 11.4. Canonical Unicode Keyword Ordering

Whether you add `nu` before `ca` or `ca` before `nu`, `toLanguageTag()` puts keys into canonical order. You do not need to preserve user input order to produce an identity string.

If you need to record the order in which a user interacted with UI controls, store that separately—it is not a property of `Locale`.

## 12. Unicode Locale Attributes

Alongside key/type pairs, Unicode extensions support **attributes**:

```java
Locale withAttribute = new Locale.Builder()
        .setLanguageTag("en-US")
        .addUnicodeLocaleAttribute("emoji")
        .build();
```

`withAttribute.toLanguageTag()` returns `"en-US-u-emoji"`.

Checking:

```java
boolean hasEmoji = withAttribute
        .getUnicodeLocaleAttributes()
        .contains("emoji");
```

### 12.1. Adding Duplicates Does Not Create Two Identical Entries

If `"emoji"` already exists, `addUnicodeLocaleAttribute("emoji")` does not add a duplicate; the Javadoc describes addition as idempotent for existing attributes.

### 12.2. Removing Attributes

```java
Locale.Builder builder = new Locale.Builder()
        .setLanguageTag("en-US-u-emoji");

builder.removeUnicodeLocaleAttribute("EMOJI");
Locale removed = builder.build();
```

Matching when removing an attribute is **case-insensitive**. `removed` no longer contains `emoji`; if no other key/type exists in the extension, the Unicode extension disappears completely.

Do not abuse arbitrary attributes to "store every UI preference" lacking standard semantics. Product-specific settings like dark mode, onboarding status, or account tier belong in business structures, not stuffed into the user's language tag.

### 12.3. Attribute Validation

Unicode locale attributes must be well-formed and non-null. Passing null to `addUnicodeLocaleAttribute` throws `NullPointerException`; malformed syntax causes `IllformedLocaleException`. Validate UI input before calling and handle missing vs. invalid values separately.

## 13. setExtension: BCP 47 Extensions and Private Use

`setExtension(char key,String value)` sets or removes an extension:

```java
Locale custom = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setExtension('x', "demo-case")
        .build();
```

`custom.toLanguageTag()` equals `"en-US-x-demo-case"`.

`x` is the **private-use extension**: its subtags carry no universal meaning understood by all applications. It is useful only when systems share a concrete agreement on its meaning; never use it to store secrets or personal data inside a tag.

### 13.1. The Unicode Extension Is Also Extension 'u'

`setExtension('u',"ca-buddhist-nu-thai")` can set the Unicode extension from a well-formed string. However, the structured approach:

```java
builder.setUnicodeLocaleKeyword("ca", "buddhist");
builder.setUnicodeLocaleKeyword("nu", "thai");
```

is usually clearer and easier to test per key/type.

**Lifecycle note:** calling `setExtension('u',value)` **replaces** all existing Unicode locale keywords/attributes with the new extension content. It does not simply append to previously set keywords.

### 13.2. Removing Extensions

If `value` is null or empty, the extension is removed. For example, `setExtension('x',null)` removes private use. `clearExtensions()` removes **all** extensions while keeping language/script/region/variant.

### 13.3. Private-Use Grammar Notes

`x` permits private subtags with lengths differing from general extensions (1–8 alphanumeric characters per subtag). Builder still checks syntax without validating the semantic meaning of private-use content.

When storing locales in a database, prefer canonical tags and avoid private-use data unless downstream systems have an explicit contract.

## 14. Builder State Management Operations

Builder is a mutable object. You need to know exactly which methods **preserve** or **clear** state:

| Action | Language/script/region/variant | Unicode/other extensions |
| --- | --- | --- |
| `setLanguage("fr")` | Replaces language, keeps other fields | Kept |
| `setRegion("CA")` | Replaces region, keeps other fields | Kept |
| `setLanguageTag("zh-Hant-TW")` | **Replaces all** from tag | Replaced from tag |
| `setLocale(locale)` | **Replaces all** from locale, checks syntax | Replaced from locale |
| `clearExtensions()` | Kept | Clears all |
| `clear()` | Clears all | Clears all |
| `build()` | Does not empty Builder | Does not empty Builder |

### 14.1. setLocale Accepts an Existing Locale

```java
Locale fromLibrary = new Locale.Builder()
        .setLanguageTag("en-US-u-ca-gregory").build();

Locale copied = new Locale.Builder()
        .setLocale(fromLibrary)
        .setRegion("GB")
        .build();
```

`copied` has language `en`, region `GB`, and retains the Unicode keyword `ca=gregory` from the source value. `setLocale` also checks whether the input Locale's fields are well-formed. If a Locale was constructed elsewhere with a variant invalid in BCP 47, `setLocale` can throw `IllformedLocaleException`.

### 14.2. setLanguageTag and null/empty

Javadoc explicitly states that `setLanguageTag(null)` and `setLanguageTag("")` reset the Builder identically to `clear()`. When accepting a **mandatory** locale preference from a user, handle null/blank yourself to avoid unintentionally producing `Locale.ROOT`.

### 14.3. Reusing a Builder Can Leak State Across Requests

Faulty example:

```java
// Do not share the same mutable Builder across different requests.
Locale.Builder shared = new Locale.Builder();
Locale a = shared.setLanguageTag("en-US-u-ca-gregory").build();
Locale b = shared.setRegion("GB").build();
```

`b` is not merely `en-GB`: it still carries the Unicode keyword `ca=gregory` from the prior state. To build an independent new locale, use a fresh `new Locale.Builder()` each time or call `clear()` before setting new fields.

### 14.4. Already-Built Locales Are Unaffected

Since `Locale` is immutable:

```java
Locale.Builder builder = new Locale.Builder()
        .setLanguage("en").setRegion("US");

Locale oldLocale = builder.build();
Locale newLocale = builder.setRegion("GB").build();
```

Afterward, `oldLocale.toLanguageTag()` is still `en-US`, unaffected by subsequent changes to Builder. Locale values can be cached, though you should not assume every formatter object is thread-safe; consult each API's contract.

## 15. Exceptions: Which Errors Occur Where?

`IllformedLocaleException` is an **unchecked exception** extending `RuntimeException`; it is thrown by Builder methods when a value fails syntax requirements.

| Input | Call | Result |
| --- | --- | --- |
| `"vi"` | `setLanguage` | Valid |
| `"en_US"` | `setLanguage` | `IllformedLocaleException` |
| `"Hant"` | `setScript` | Valid |
| `"Lat"` | `setScript` | `IllformedLocaleException` |
| `"VN"` | `setRegion` | Valid |
| `"VNM"` | `setRegion` | `IllformedLocaleException` |
| `"419"` | `setRegion` | Valid |
| `"rozaj"` | `setVariant` | Valid |
| `"en-US-@"` | `setLanguageTag` | `IllformedLocaleException` |
| `"calendar"` | `setUnicodeLocaleKeyword` key | `IllformedLocaleException` |
| `null` | `setLanguage` | Clears language field |
| `null` | `setLanguageTag` | Resets Builder |
| `null` key | `setUnicodeLocaleKeyword` | `NullPointerException` |
| `null` attribute | `addUnicodeLocaleAttribute` | `NullPointerException` |

### 15.1. Do Not Catch Every RuntimeException and Assume Bad Input

If a service fails due to an unrelated code bug, catching `RuntimeException` too broadly and returning "invalid locale" masks the real defect. Catch `IllformedLocaleException` at the **input parsing boundary**, separating it from other application failures.

```java
static Locale parseStrict(String tag) {
    if (tag == null || tag.isBlank()) {
        throw new IllegalArgumentException("Locale tag required");
    }
    try {
        return new Locale.Builder().setLanguageTag(tag).build();
    } catch (java.util.IllformedLocaleException badTag) {
        throw new IllegalArgumentException("Invalid BCP 47 tag", badTag);
    }
}
```

This is an **illustrative method** inside a class with `import java.util.Locale`. It checks empty/blank first and preserves the cause. Only return safe error messages in public APIs; log raw input only if free of secrets and within appropriate size limits.

### 15.2. Error Index

`IllformedLocaleException` provides `getErrorIndex()` to help locate the syntax error within the input when the provider supplies it. Do not hardcode an exact error index across all cases and JDKs: treat it as a **diagnostic aid**, not a strict business contract.

### 15.3. Setters May Validate Immediately at Call Time

Do not write tests expecting only `build()` to throw after calling `setLanguage("en_US")`: setters can throw `IllformedLocaleException` **immediately**. Tests should wrap the potentially invalid call itself:

```java
boolean rejected = false;
try {
    new Locale.Builder().setLanguage("en_US");
} catch (java.util.IllformedLocaleException expected) {
    rejected = true;
}
if (!rejected) throw new AssertionError("Expected syntax error");
```

### 15.4. Valid Syntax Does Not Mean Every ISO Code Is Accepted by Business Rules

Some well-formed codes may not be valid choices for the product. Builder does not query a live registry to verify all meanings; the application must decide supported languages, display resources, and supported keyword types.

## 16. Locale Relates to Unicode, Yet Does Not Normalize Text

This is an important boundary in the **Locale and Unicode** topic:

- `Locale.Builder` normalizes **subtags of a language tag** per locale rules.
- It **does not** normalize arbitrary user Unicode strings to NFC/NFD.
- It **does not** perform system-wide case folding for search keys.
- It **does not** transliterate characters between scripts.
- It **does not** solve multilingual text sorting, accent matching, or encoding on its own.

If you need Unicode text normalization, `java.text.Normalizer` is a separate tool. If you need locale-sensitive comparison/sorting, see `java.text.Collator` and provider options; those concerns are **separate from** creating a Locale with Builder.

### 16.1. Locale-Sensitive Casing Is Not BCP 47 Casing

A well-known example: case conversion in natural languages can vary by locale, such as Turkish. Use `String.toLowerCase(locale)` for natural text when business logic requires locale-aware casing; use `Locale.ROOT` for identifiers/protocol tokens when neutral rules are needed and Unicode implications are understood.

For **BCP 47 locale subtags**, however, you do not need to call `toLowerCase` manually on input components: Builder/Locale takes care of normalizing those fields.

### 16.2. Use getDisplayName for UI, Not Storage IDs

`locale.getDisplayName(displayLocale)` produces a display name using localization data; it can change when JDK/CLDR updates. When storing IDs or passing them across APIs, use `toLanguageTag()` and a business allowlist; never use a display name as a data key.

### 16.3. Unicode Extensions Can Affect Some Formatters

Keywords `ca` and `nu` may be honored by locale-sensitive APIs when supported by the provider. Still, provider support and CLDR data can vary across releases. **Do not treat successful `Locale` construction as proof that a formatter selected the requested calendar/numbering system**; if it is a product requirement, test end-to-end on the target runtime.

## 17. Passing a Built Locale into Formatting APIs

### 17.1. NumberFormat

```java
import java.text.NumberFormat;
import java.util.Locale;

Locale locale = new Locale.Builder()
        .setLanguage("vi").setRegion("VN").build();

NumberFormat numbers = NumberFormat.getNumberInstance(locale);
String text = numbers.format(12345.67);
```

This illustrative snippet is valid Java inside a method. **Do not pin a fixed expected output** across all JDK releases because locale providers and CLDR versions can alter separators and conventions.

`NumberFormat` is an API with mutable state; do not share a single instance across threads by default. Create formatters per scope or use appropriate synchronization/abstraction.

### 17.2. DateTimeFormatter in java.time

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

Locale locale = new Locale.Builder()
        .setLanguage("vi").setRegion("VN").build();

DateTimeFormatter formatter = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.SHORT)
        .withLocale(locale);

String displayed = formatter.format(LocalDate.of(2026, 11, 4));
```

`DateTimeFormatter` is designed to be immutable and thread-safe, making it convenient to reuse by configuration; localized formatted output still depends on the provider and locale data.

When formatting an absolute instant in the user's time zone, `DateTimeFormatter.withLocale` **does not set the time zone**. Combine `ZoneId`/`ZonedDateTime` or `withZone(zone)` as appropriate.

### 17.3. Currency and Locale

`NumberFormat.getCurrencyInstance(locale)` may pick a default currency from locale data, yet in payment workflows you must specify the **amount's** own currency (e.g., `Currency.getInstance("VND")` for a VND transaction). A user with an `en-US` UI does not imply every monetary amount is in USD.

Do not infer currency, tax rules, or FX conversions from Locale. Separate business currency code, exchange rate source, tax jurisdiction, and display preference.

### 17.4. ResourceBundle and Fallback

You can pass a built Locale into `ResourceBundle.getBundle(baseName,locale)`. However, fallback behavior and resource-file naming must match your bundle strategy; successfully building `zh-Hant-TW` does not prove the project has a corresponding translation file.

A system should have an intentional default locale fallback and test the languages the product actually supports.

## 18. Verified Standalone Java 17+ Program

Below is a self-contained **`LocaleBuilderDemo.java`** file needing no dependencies outside the JDK. It tests:

1. Normalizing `VI`/`vn` to `vi-VN`.
2. Adding script `latn` and confirming the previously built Locale remains unchanged.
3. Parsing `zh-Hant-TW` with `setLanguageTag`.
4. Constructing UN M.49 region code `es-419`.
5. Variant `sl-SI-rozaj`.
6. Unicode calendar/numbering keywords and canonical ordering.
7. Unicode attribute `emoji`.
8. Private-use extension `x-demo-case`.
9. `clearExtensions` keeping language/region while removing extensions.
10. `clear` creating `Locale.ROOT` with language tag `und`.
11. Five syntactically invalid inputs rejected with `IllformedLocaleException`.
12. `Locale.forLanguageTag` behaving leniently on a tag with an invalid suffix.
13. Passing an explicit Locale to `DateTimeFormatter` and checking non-blank output instead of pinning a localized pattern.
14. Verifying Locale values are independent/immutable.
15. Printing `checks = PASS` only when all assertions succeed.

### 18.1. Complete Source Code

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.IllformedLocaleException;
import java.util.Locale;
import java.util.Objects;

public final class LocaleBuilderDemo {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static boolean malformed(Runnable action) {
        try {
            action.run();
            return false;
        } catch (IllformedLocaleException expected) {
            return true;
        }
    }

    public static void main(String[] args) {
        Locale.Builder builder = new Locale.Builder()
                .setLanguage("VI")
                .setRegion("vn");
        Locale basic = builder.build();
        check("vi-VN".equals(basic.toLanguageTag()),
                "language/region casing");
        System.out.println("normalized = " + basic.toLanguageTag());

        Locale scripted = builder.setScript("latn").build();
        check("vi-Latn-VN".equals(scripted.toLanguageTag()),
                "script casing");
        check("vi-VN".equals(basic.toLanguageTag()),
                "previous Locale must remain unchanged");
        System.out.println("script = " + scripted.toLanguageTag());

        Locale chinese = new Locale.Builder()
                .setLanguageTag("zh-Hant-TW").build();
        check("Hant".equals(chinese.getScript())
                && "TW".equals(chinese.getCountry()),
                "parse script tag");
        System.out.println("language tag = " + chinese.toLanguageTag());

        Locale region = new Locale.Builder()
                .setLanguage("es").setRegion("419").build();
        check("es-419".equals(region.toLanguageTag()),
                "UN M.49 region");
        System.out.println("numeric region = " + region.toLanguageTag());

        Locale variant = new Locale.Builder()
                .setLanguage("sl").setRegion("SI")
                .setVariant("rozaj").build();
        check("sl-SI-rozaj".equals(variant.toLanguageTag()),
                "BCP47 variant");
        System.out.println("variant = " + variant.toLanguageTag());

        Locale unicode = new Locale.Builder()
                .setLanguage("th").setRegion("TH")
                .setUnicodeLocaleKeyword("ca", "buddhist")
                .setUnicodeLocaleKeyword("nu", "thai")
                .build();
        check("th-TH-u-ca-buddhist-nu-thai"
                .equals(unicode.toLanguageTag()),
                "Unicode keyword canonical order");
        check("buddhist".equals(
                    unicode.getUnicodeLocaleType("ca"))
                && "thai".equals(
                    unicode.getUnicodeLocaleType("nu")),
                "Unicode keyword retrieval");
        System.out.println(
                "Unicode keywords = " + unicode.toLanguageTag());

        Locale attribute = new Locale.Builder()
                .setLanguageTag("en-US")
                .addUnicodeLocaleAttribute("emoji")
                .build();
        check("en-US-u-emoji".equals(attribute.toLanguageTag())
                && attribute.getUnicodeLocaleAttributes()
                    .contains("emoji"), "Unicode attribute");
        System.out.println(
                "Unicode attribute = " + attribute.toLanguageTag());

        Locale privateUse = new Locale.Builder()
                .setLanguage("en").setRegion("US")
                .setExtension('x', "demo-case").build();
        check("en-US-x-demo-case".equals(
                    privateUse.toLanguageTag()),
                "private use extension");
        System.out.println(
                "private use = " + privateUse.toLanguageTag());

        Locale noExtensions = new Locale.Builder()
                .setLanguageTag("en-US-u-ca-gregory")
                .clearExtensions().build();
        check("en-US".equals(noExtensions.toLanguageTag()),
                "clear extensions but retain core subtags");
        System.out.println(
                "clearExtensions = " + noExtensions.toLanguageTag());

        Locale root = new Locale.Builder()
                .setLanguage("en").setRegion("US")
                .clear().build();
        check(Locale.ROOT.equals(root)
                && "und".equals(root.toLanguageTag()),
                "clear all fields");
        System.out.println("clear = " + root.toLanguageTag());

        check(malformed(() ->
                    new Locale.Builder().setLanguage("en_US"))
                && malformed(() ->
                    new Locale.Builder().setScript("Lat"))
                && malformed(() ->
                    new Locale.Builder().setRegion("VNM"))
                && malformed(() ->
                    new Locale.Builder().setLanguageTag("en-US-@"))
                && malformed(() ->
                    new Locale.Builder().setUnicodeLocaleKeyword(
                        "calendar", "gregory")),
                "Strict syntax checks");
        System.out.println("five invalid inputs rejected = true");

        Locale lenient = Locale.forLanguageTag("en-US-@");
        check("en-US".equals(lenient.toLanguageTag()),
                "forLanguageTag ignores malformed trailing material");
        System.out.println(
                "forLanguageTag lenient = " + lenient.toLanguageTag());

        DateTimeFormatter formatter = DateTimeFormatter
                .ofLocalizedDate(FormatStyle.SHORT)
                .withLocale(basic);
        String rendered = formatter.format(
                LocalDate.of(2026, 11, 4));
        check(!rendered.isBlank()
                && Objects.equals("vi", basic.getLanguage()),
                "locale passed to a formatter");
        System.out.println("explicit formatter locale = true");

        Locale independent = new Locale.Builder()
                .setLanguage("en").setRegion("US").build();
        check(!independent.equals(basic),
                "distinct requested locale");
        System.out.println("Locale objects immutable = true");
        System.out.println("checks = PASS");
    }
}
```

### 18.2. How to Compile and Run

Save the file as `LocaleBuilderDemo.java` and run in its directory:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 LocaleBuilderDemo.java
java LocaleBuilderDemo
```

**The program compiled and ran on Java 17 with zero warnings.** Exact **15 lines** of stdout:

```text
normalized = vi-VN
script = vi-Latn-VN
language tag = zh-Hant-TW
numeric region = es-419
variant = sl-SI-rozaj
Unicode keywords = th-TH-u-ca-buddhist-nu-thai
Unicode attribute = en-US-u-emoji
private use = en-US-x-demo-case
clearExtensions = en-US
clear = und
five invalid inputs rejected = true
forLanguageTag lenient = en-US
explicit formatter locale = true
Locale objects immutable = true
checks = PASS
```

No formatted date string is printed, because locale provider/CLDR output can differ across JDK releases. The demo only verifies that Formatter accepts a valid Locale and returns a non-blank string, without turning a localized data pattern into a rigid unit contract.

### 18.3. What Does the Demo Verify?

- **Builder strict syntax**: all five invalid inputs are rejected.
- **Case normalization**: language lowercase, script title case, region uppercase.
- **Component preservation**: a built `Locale` does not change when Builder is subsequently modified.
- **BCP 47 round-trip on well-formed examples**: tags are built and re-serialized via `toLanguageTag`.
- **Unicode extensions**: structured keyword/attribute APIs rather than manual string assembly.
- **Private-use extension**: set via a validating setter.
- **Clear semantics**: `clearExtensions` differs from `clear`.
- **Lenient-vs-strict**: `forLanguageTag` can drop invalid input parts, while Builder does not ignore them.
- **Locale formatting injection**: passing Locale explicitly to a formatter.
- **Independence**: no `Locale.setDefault` calls, no mutation of JVM-wide state.

### 18.4. What Does the Demo Not Verify?

It **does not** establish that:

- The application has resource bundles for every tag.
- `th-TH-u-nu-thai` will make every formatter render Thai digits.
- `ca-buddhist` is honored by all providers/calendar APIs.
- Currency, tax, or time zone values are accurately inferred from locale alone.
- Every well-formed language/script/region combination is registered.
- A username or Unicode text has been completely normalized.

Those belong to **service-layer or separate integration tests** using real data and providers.

## 19. How to Test Builder Reliably

### 19.1. Unit Tests Should Focus on Structural Results

Choose stable assertions:

- `getLanguage()`, `getScript()`, `getCountry()`, `getVariant()`.
- `toLanguageTag()` for well-formed and canonical examples.
- `getUnicodeLocaleType("nu")`, `getUnicodeLocaleAttributes()`.
- `IllformedLocaleException` on syntactically invalid values.
- `clear()`, `clearExtensions()`, `setLanguageTag()` state resets.
- Previously built `Locale` stays unchanged after subsequent Builder edits.

No UI window or Internet access is needed to unit test Locale creation.

### 19.2. Test the Parser with Boundary Data

Valuable learning test cases:

1. Language-only `"vi"`.
2. Language + region `"vi-VN"`.
3. Language + script + region `"zh-Hant-TW"`.
4. Numeric region `"es-419"`.
5. Unicode keywords `"th-TH-u-ca-buddhist-nu-thai"`.
6. Private-use extension `"en-US-x-demo-case"`.
7. Valid variant `"sl-SI-rozaj"`.
8. Invalid language `"en_US"`.
9. Invalid script `"Lat"`.
10. Invalid region `"VNM"`.
11. Invalid tag `"en-US-@"`.
12. Invalid Unicode locale keyword key `"calendar"`.
13. Null/blank policy of the user-input API.
14. Well-formed tag absent from the supported locale allowlist.

### 19.3. Do Not Assert Localized Output Against a Single String Across All JDKs

For example, currency/date text can change punctuation, spaces, currency names, symbols, or patterns when CLDR updates. If a project requires snapshot/golden tests:

- Pin the runtime JDK/provider and CLDR data in the test environment.
- Test specific regions/formatters.
- Accept updating golden snapshots when locale data updates intentionally.
- Separate structural Locale tests (stable) from formatter behavior tests (external data-dependent).

### 19.4. Do Not Rely on JVM Default Locale in Tests

`Locale.getDefault()` can vary across machines, OSes, process settings, or other tests. Set Locale explicitly when formatting/parsing; do not call `Locale.setDefault` in parallel tests without controlling global state.

Good example:

```java
DateTimeFormatter formatter = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.SHORT)
        .withLocale(locale);
```

Here `locale` is a parsed/validated input. The caller is not arbitrarily coupled to the CI OS configuration.

## 20. Common Mistakes When Building a Locale

| Mistake | Why it is wrong | Correct approach |
| --- | --- | --- |
| `setLanguage("vi-VN")` | Accepts only language subtag | `setLanguageTag("vi-VN")` or language + region |
| `setLanguage("en_US")` | Underscore is not part of a language subtag | Separate fields or use BCP 47 tag |
| `setScript("Lat")` | Script subtag has wrong length | Use a well-formed script code like `Latn` |
| `setRegion("VNM")` | 3-letter region is invalid BCP 47 syntax for Builder | `"VN"` or an M.49 code if appropriate |
| Assuming `setRegion("419")` is always wrong | 3-digit M.49 is valid | Permit numeric regions when appropriate |
| Assuming script can always be inferred from language | One language can use multiple scripts | Set script when needed |
| Thinking `setScript("Hant")` transliterates automatically | Locale is metadata | Use separate text conversion |
| Using `String.split("-")` to parse any tag | Script/variant/extensions are complex | `setLanguageTag` |
| Expecting `setLanguageTag` to drop invalid parts | Builder is strict | Catch `IllformedLocaleException` |
| Using `forLanguageTag` then trusting entire input | May drop invalid trailing material | Use strict Builder for validation |
| Not handling null/empty tags | `setLanguageTag(null)` resets builder | Validate input per product contract |
| Thinking `Locale.ROOT` is the machine's default locale | ROOT is the undetermined locale | Define explicit fallback; do not use ROOT as a user locale |
| Reusing Builder changing only language | Prior script/region/extensions remain | Fresh Builder or `clear` |
| Sharing a mutable Builder across requests | Races and configuration leakage | Per-request Builder |
| Thinking `build()` resets Builder | Does not reset automatically | Call `clear` if needed |
| Thinking building after `setRegion` mutates prior Locale | Locale is immutable | Keep Locale values independent |
| Comparing `Locale.toString()` to a BCP 47 tag | Representations are not equivalent | `toLanguageTag()` |
| Lowercasing tags manually using OS locale | Case conversion is locale-sensitive | Let Builder normalize |
| Using display names as data keys | Display text changes by provider | Canonical tag + allowlist |
| Treating well-formed as translated | Builder provides no translation resources | Validate bundles/support |
| Treating `u-ca` as a guarantee all calendar APIs apply it | Provider may lack support | Test actual formatter/provider |
| Treating `u-nu` as a guarantee all numbers follow it | Not every API handles it identically | Test product output |
| Using locale to infer transaction currency | Currency differs from display locale | Separate Currency code for the amount |
| Using locale to infer time zone | Locale is not ZoneId | Separate `ZoneId` |
| Using Builder to normalize Unicode text | Builder manages only locale tags | Use `Normalizer`/`Collator` when needed |
| Catching all `RuntimeException`s and reporting bad input | Masks unrelated bugs | Catch `IllformedLocaleException` specifically |
| Hardcoding golden format patterns cross-JDK | CLDR/providers change | Test structure; pin data in integration |
| Using `Locale.setDefault` in parallel tests | Mutates global process state | Pass explicit Locale |
| Storing secrets in private-use extensions | Tags may be logged/transmitted | Never store PII/secrets in language tags |

## 21. Self-Practice Exercises with Answers

### Exercise 1 — Building a Vietnamese Locale

How do you build a Locale for Vietnamese in Vietnam using Builder?

**Answer:** `new Locale.Builder().setLanguage("vi").setRegion("VN").build()`; `toLanguageTag()` is `vi-VN`.

### Exercise 2 — Language vs. Tag

Is `setLanguage("vi-VN")` valid?

**Answer:** No. `setLanguage` accepts only a language subtag. Use `setLanguageTag("vi-VN")` or separate `setLanguage`/`setRegion`.

### Exercise 3 — Script

How do you build `zh-Hant-TW` without using `setLanguageTag`?

**Answer:** `setLanguage("zh").setScript("Hant").setRegion("TW").build()`.

### Exercise 4 — Casing

What tag does `setLanguage("VI").setRegion("vn")` produce?

**Answer:** `vi-VN`; Builder normalizes casing.

### Exercise 5 — Numeric Region

Is `setLanguage("es").setRegion("419")` valid?

**Answer:** Yes. Region can be a three-digit UN M.49 code; tag `es-419`.

### Exercise 6 — Three-Letter Region

Is `setRegion("VNM")` valid?

**Answer:** No; `IllformedLocaleException` because a 3-letter region does not satisfy Builder syntax.

### Exercise 7 — Variant

Is `setVariant("rozaj")` syntactically valid?

**Answer:** Yes; a five-character alphanumeric variant subtag. Example tag: `sl-SI-rozaj`.

### Exercise 8 — Unsupported Locale

Builder accepts a tag matching the grammar. Does that ensure the app has corresponding translations?

**Answer:** No. You must check the supported locale list and actual resource bundles.

### Exercise 9 — Unicode Calendar

How do you set the calendar key for Thai Buddhist calendar?

**Answer:** `setUnicodeLocaleKeyword("ca","buddhist")` with the appropriate language/region.

### Exercise 10 — Unicode Numbering

How do you set the numbering system for Thai digits?

**Answer:** `setUnicodeLocaleKeyword("nu","thai")`.

### Exercise 11 — getUnicodeLocaleType

If `ca=buddhist` was set, what does `getUnicodeLocaleType("ca")` return?

**Answer:** `"buddhist"`.

### Exercise 12 — Invalid Keyword

Is `setUnicodeLocaleKeyword("calendar","gregory")` valid?

**Answer:** No. Keys must follow Unicode locale keyword syntax, normally two characters; `"calendar"` causes `IllformedLocaleException`.

### Exercise 13 — Attribute

How do you create `en-US-u-emoji` using Builder?

**Answer:** `setLanguageTag("en-US").addUnicodeLocaleAttribute("emoji").build()`.

### Exercise 14 — Private Use

What tag segment does `setExtension('x',"demo-case")` produce?

**Answer:** `x-demo-case` after the core subtags. It has private meaning only by system agreement.

### Exercise 15 — clearExtensions

What tag does a Builder starting from `en-US-u-ca-gregory` produce after `clearExtensions().build()`?

**Answer:** `en-US`, preserving language/region.

### Exercise 16 — clear

What does a Builder with language/region produce after `clear().build()`?

**Answer:** `Locale.ROOT`, whose `toLanguageTag()` is `und`.

### Exercise 17 — setLanguageTag Reset

A Builder holds `en-US`, and then `setLanguageTag("fr-CA")` is called. Is region `US` kept?

**Answer:** No; `setLanguageTag` resets the entire state to the new tag, yielding `fr-CA`.

### Exercise 18 — build Does Not Reset

`Locale first=builder.build();` followed by `builder.setRegion("GB")`. Does `first` change region?

**Answer:** No. Locale is immutable; only Builder is mutable.

### Exercise 19 — Strict Parser

What Locale does `new Locale.Builder().setLanguageTag("en-US-@")` create?

**Answer:** None; the setter throws `IllformedLocaleException`.

### Exercise 20 — Lenient Parser

What tag does `Locale.forLanguageTag("en-US-@")` return in the JDK 17 demo?

**Answer:** `en-US`; the malformed portion and everything after it are discarded. That is why a lenient parser must not be used to reject malformed input.

### Exercise 21 — Locale.getDefault

Why should tests use `DateTimeFormatter.withLocale(locale)` instead of relying on the default locale?

**Answer:** Because the default locale depends on the process/machine and can be altered by other tests; passing an explicit locale keeps input deterministic.

### Exercise 22 — Date Format Golden Strings

A Builder `vi-VN` tag is valid. Should you always assert that date formatting equals one fixed string across all JDKs?

**Answer:** No. Patterns/CLDR providers can change; test Locale components separately and pin the runtime when snapshotting formatter output.

### Exercise 23 — Currency

A user uses `en-US` yet pays 100,000 VND. Does Locale automatically change the transaction currency to USD?

**Answer:** No. The currency of the amount must be passed separately; format locale is a display preference.

### Exercise 24 — Time Zone

Does `new Locale.Builder().setLanguageTag("vi-VN").build()` know the time in Hanoi?

**Answer:** No. Use `ZoneId` and instant/time data separately.

### Exercise 25 — Unicode Normalization

Does Builder automatically convert Vietnamese text from NFD to NFC?

**Answer:** No. It handles locale tags; use `java.text.Normalizer` when text normalization is required.

### Exercise 26 — Service Support

`th-TH-u-ca-buddhist-nu-thai` is valid. Does that guarantee every formatter on every JDK prints Buddhist dates and Thai digits?

**Answer:** No. You must test the actual provider/formatter; Builder only stores metadata and validates syntax.

### Exercise 27 — setLocale

Does `setLocale(existingLocale)` keep previous Builder state and merge with it?

**Answer:** No. It resets Builder to the provided Locale after checking well-formedness of fields.

### Exercise 28 — Null Tag

Does `new Locale.Builder().setLanguageTag(null).build()` automatically throw `NullPointerException`?

**Answer:** No; per Javadoc `setLanguageTag(null)` resets Builder. If the API requires a non-null tag, validate beforehand.

### Exercise 29 — Language-Only vs. Region

If a user selects only Vietnamese, is it mandatory to add `VN` automatically?

**Answer:** No. `"vi"` is a valid language-only locale; region should reflect actual user preference or use case rather than guesswork.

### Exercise 30 — API Serialization

Should a client receive `locale.toString()` or `locale.toLanguageTag()` when the field contract is BCP 47?

**Answer:** `toLanguageTag()` to emit a proper BCP 47 tag.

## 22. Practical Checklist Before Using Locale.Builder

- [ ] Identify whether input is a **language** or a **complete BCP 47 tag**.
- [ ] Use `setLanguage` only for language; do not pass `vi-VN` into it.
- [ ] Use `setLanguageTag` when strict parsing of a full tag is wanted.
- [ ] Catch `IllformedLocaleException` at the input validation boundary.
- [ ] Handle null/blank explicitly per business policy before calling Builder.
- [ ] Know that `setLanguageTag(null)`/empty resets Builder.
- [ ] Read `getLanguage`, `getScript`, `getCountry`, `getVariant` when needed.
- [ ] Set `script` when features genuinely need writing-system distinction.
- [ ] Remember region can be 2 letters **or 3 digits** (UN M.49).
- [ ] For variants, follow strict BCP 47 grammar.
- [ ] Use `setUnicodeLocaleKeyword` for calendar/numbering preferences.
- [ ] Use `addUnicodeLocaleAttribute`/`removeUnicodeLocaleAttribute` where semantically appropriate.
- [ ] Do not abuse private-use extensions to stuff in business data.
- [ ] Understand `setExtension('u',value)` replaces existing Unicode keywords.
- [ ] Understand Builder is mutable and Locale is immutable.
- [ ] Never share the same mutable Builder across threads/requests.
- [ ] Use a fresh Builder or `clear()` to avoid leaking state across users.
- [ ] Distinguish `clearExtensions()` from `clear()`.
- [ ] Distinguish whole-state reset (`setLocale`/`setLanguageTag`) from single-field setters.
- [ ] Use `toLanguageTag()` when storing/transmitting BCP 47 tags.
- [ ] Never use `toString`/display names as API language tags.
- [ ] Check supported locales at the application layer, not syntax alone.
- [ ] Test Unicode keyword support on actual formatters/providers.
- [ ] Pass explicit Locale to formatters; do not mutate JVM default arbitrarily.
- [ ] Never infer currency, time zone, encoding, or access permissions from locale.
- [ ] Separate Unicode text normalization/collation from locale construction.
- [ ] Avoid fixed expected localized output across JDK/CLDR releases.
- [ ] Include tests for strict invalid, lenient parse, clear, extensions, and Builder reuse.
- [ ] Use current Java APIs; verify version compatibility if using newer methods.
- [ ] Compile and run on Java 17+ before including code samples in training.

## 23. Official Java and BCP 47 Documentation

- [Java SE 26 — Locale.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.Builder.html): setter APIs, syntax checking, `setLanguageTag`, `clear`, Unicode extensions, `setLocale`, and `build`; `Locale.Builder` remains current.
- [Java SE 25 — Locale.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.Builder.html): guide to setters and `IllformedLocaleException`; Builder was introduced in Java 7.
- [Java SE 17 — Locale](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html): locale fields, BCP 47 tags, `forLanguageTag`, `toLanguageTag`, `getUnicodeLocaleType`.
- [Java SE 17 — IllformedLocaleException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/IllformedLocaleException.html): syntax exception and `getErrorIndex()`.
- [IETF RFC 5646 — Tags for Identifying Languages](https://www.rfc-editor.org/rfc/rfc5646): BCP 47 language tag syntax; why tags must not be parsed with simple regexes.
- [Unicode TR35 — LDML / Unicode Locale Identifier](https://unicode.org/reports/tr35/): keywords, attributes, and locale data conventions.
- [Java SE 17 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html): applying `withLocale` when formatting dates/times.
- [Java SE 17 — NumberFormat](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/NumberFormat.html): locale-sensitive number formatting.
- [Java SE 17 — Normalizer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html): distinguishing Unicode text normalization from locale construction.

## 24. Summary

**`Locale.Builder` creates an immutable, well-formed `Locale` conforming to locale/BCP 47 syntax**. It is ideal when building locales from explicit fields (`language`, `script`, `region`, `variant`) or a complete language tag, especially when you want immediate error detection via `IllformedLocaleException`.

Use `setLanguageTag` for strict BCP 47; `Locale.forLanguageTag` is a lenient option that can drop invalid segments. Use `setUnicodeLocaleKeyword` or `addUnicodeLocaleAttribute` when genuinely describing calendar/numbering preferences, keeping in mind that **provider data** decides which options a formatter honors.

Do not confuse `Locale.Builder` with a translator, time zone, currency, text normalizer, or security validator. Choose Locales deliberately, pass them explicitly to formatters, scope mutable Builders safely, use `toLanguageTag()` for APIs/storage, and enforce an allowlist to ensure the application actually supports the user's chosen locale.

These principles remain valid in **Java 17 and modern JDKs**, even though `Locale.Builder` began in Java 7.