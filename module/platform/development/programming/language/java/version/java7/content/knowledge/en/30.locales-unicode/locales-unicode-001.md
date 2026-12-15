# Locale and Unicode in Java: BCP 47 Language Tags in Data Exchange

## 1. Objectives and Real-World Scenario

A multilingual application may receive requests from browsers, mobile apps, content management systems, and external services. All parties need to **agree on a standard way to represent the language of content** rather than passing ad-hoc names like `vietnamese`, `English_UK`, or `中文繁體`. The **IETF BCP 47** standard provides language tag strings such as `vi-VN`, `en-US`, `sr-Latn-RS`, and `zh-Hant-TW`.

The lesson **"BCP 47 Language Tags in Data Exchange"** belongs to the **"Locale and Unicode"** topic of Java 7; the APIs covered remain in use in **Java 17+**. Learners should master:

1. The structure of a language tag, including **language / script / region / variant / extension / private-use** and writing rules.
2. Distinguishing **exchange tags** from `java.util.Locale` objects and actual Unicode text data.
3. Using `Locale.forLanguageTag(...)`, `Locale.toLanguageTag()`, `Locale.Builder.setLanguageTag(...)`, `getLanguage()`, `getScript()`, and `getCountry()`.
4. Knowing the difference between a **lenient** parser and a **syntax-validating** strict parser, as well as the limits of IANA registry validation.
5. Understanding the semantics of **`Accept-Language`**, **`Content-Language`**, and `q` priority weights in modern HTTP (RFC 9110).
6. Using `Locale.LanguageRange.parse(...)`, `Locale.lookupTag(...)`, and `Locale.filterTags(...)` to select languages actually supported by the system per RFC 4647.
7. Designing JSON/APIs/databases with consistent language tag fields; avoiding confusion among **language**, **encoding**, and **geographic location**.
8. Testing Java 17+ code thoroughly with reproducible stdout, including malformed tags and fallbacks.

**Up-front conclusion:** data exchange should use string BCP 47 tags (e.g. `zh-Hant-TW`); on the Java side, convert to `Locale` using dedicated APIs, then match against languages actually available. Never treat `Locale.toString()` or a localized language display name as a standard exchange format.

## 2. What Is BCP 47, and Is It "One RFC"?

**BCP 47** is an IETF *Best Current Practice*; it is defined by **RFC 5646** (structure/registration of language tags) **together with RFC 4647** (matching of language tags). Specifically:

- **RFC 5646:** What structure a valid tag string has, what each subtag means, and how the IANA Language Subtag Registry manages registered subtags.
- **RFC 4647:** How to represent **language ranges** and how to *filter/lookup* between user preferences and the languages an application has available.
- **RFC 9110:** How modern HTTP uses those tags/ranges in `Content-Language` and `Accept-Language`, including `q` weights and transmission semantics.

BCP 47 **is not a character encoding**. It does not require Vietnamese strings to be UTF-8 encoded, does not turn `zh-Hant` into a font set, and does not dictate the Java programming language or JSON.

### 2.1. Sample Tags

```text
sr-Latn-RS
│  │    └── region: RS
│  └─────── script: Latn
└────────── language: sr

zh-Hant-TW
│  │    └── region: TW
│  └─────── script: Hant
└────────── language: zh
```

**`sr-Latn-RS`** represents Serbian using Latin script associated with region RS; **`zh-Hant-TW`** associates Chinese with Traditional Han script and region TW. Script and region are two independent pieces of information: **`zh-Hant` is not synonymous with `zh-TW`**, even though they may correlate in a specific product. When distributing translations, distinguishing script can be more important than region.

### 2.2. The Separator Must Be `-`, Not `_`

BCP 47 uses an **ASCII hyphen `-`** between subtags. `en-US` is the standard form; `en_US` is a legacy locale representation in many libraries/systems and **is not a syntactically valid BCP 47 tag**.

In Java:
- `locale.toLanguageTag()` uses `-`.
- `locale.toString()` typically uses `_` and includes Java-specific representation intended for debugging; **do not send it over the wire as BCP 47**.
- Do not blindly replace every underscore with a hyphen without checking legacy protocols, variants, and private-use tags.

## 3. Structure of a Language Tag

A simplified representation of the common structure is:

```text
language [- script] [- region] [- variant ...]
         [- extension ...] [- private-use ...]

Examples:
en
en-US
sr-Latn-RS
zh-Hant-TW
de-CH-1901
en-US-u-ca-gregory
de-DE-x-company
```

**This is a learning diagram**, not a replacement for the full ABNF in RFC 5646; the RFC also includes *extlang*, grandfathered tags, private-use-only tags, and detailed ordering rules.

| Component | Common form | Examples | Meaning |
| --- | --- | --- | --- |
| Language | ISO 639 language code (often 2–3 letters) | `vi`, `en`, `zh` | Primary language |
| Extlang | Historical/specialized subtag with syntactic constraints | `zh-cmn` | Part of BCP 47 syntax; not always needed |
| Script | 4 ISO 15924 letters | `Latn`, `Cyrl`, `Hant`, `Hans` | Writing system |
| Region | 2 letters or 3 digits per registry | `VN`, `US`, `419` | Geographical/registered region |
| Variant | Typically 5–8 alphanumeric chars or 4 chars starting with a digit | `1901` | Rule-governed dialect/orthography variant |
| Extension | A singleton followed by valid subtags | `u-ca-gregory` | Registered supplemental information |
| Private use | `x` followed by private subtags | `x-company` | Meaningful by private agreement between parties |

Not all subtags need to appear. `vi` can be used when content is classified simply as Vietnamese; `vi-VN` is used when the application actively distinguishes a version associated with region VN.

### 3.1. Language Is Not Always Two Letters

RFC 5646 permits valid language subtags that are not only two characters. Java `Locale` can also hold three-letter or longer language codes with appropriate syntax. Do not write a rigid validator:

```java
// INCORRECT as a general BCP 47 validator:
tag.matches("[a-z]{2}-[A-Z]{2}");
```

This regex rejects `en`, `zh-Hant`, `sr-Latn-RS`, `es-419`, extensions, and many other valid tags.

### 3.2. Script Matters Greatly

`zh-Hans` (Simplified Han) and `zh-Hant` (Traditional Han) are two tags differing in script; do not deduce script from region using an arbitrary mapping. `sr-Latn` and `sr-Cyrl` also differ. Deciding when an application needs separate translations is a content decision, not something Java translates automatically.

### 3.3. Region Does Not Prove the User's Physical Location

`en-US` identifies a language variety/region, **not a GPS location signal**, citizenship, or safe authorization attribute. Someone in Vietnam can perfectly well choose `en-US` content. Do not use a tag as proof of identity origin.

### 3.4. Variants Follow the Registry

`de-CH-1901` includes the variant `1901` related to spelling conventions; do not add arbitrary variants simply because they match the character count. Valid syntax does not guarantee a subtag has registered semantics for that language.

### 3.5. Unicode Locale Extension `u`

`en-US-u-ca-buddhist-nu-thai` carries a Unicode locale extension:
- `u`: singleton for this extension type.
- `ca-buddhist`: calendar keyword.
- `nu-thai`: numbering-system keyword.

These extensions can be useful for **locale formatting**, yet **do not imply the source text is written in another language**. A document can still be in English even when the UI uses a different calendar or numbering system.

### 3.6. Private-Use `x`

`de-DE-x-internal` is an example with a private-use subtag. Outside a private protocol between two systems, the subtag `internal` has no standardized universal meaning. Do not treat private-use values as default assumptions in a public API without an explicit agreement.

## 4. Casing and Canonical Form

BCP 47 tags are compared **case-insensitively** in standard syntax. However, consistent formatting helps code review and storage:

- Language is usually **lowercase**: `sr`, `en`, `vi`.
- Script is usually **Title Case**: `Latn`, `Hant`, `Cyrl`.
- Region is usually **UPPERCASE**: `RS`, `TW`, `VN`.
- Extensions are typically normalized to lowercase.

Example:

```java
Locale locale = Locale.forLanguageTag("SR-latn-rs");
String canonical = locale.toLanguageTag(); // "sr-Latn-RS"
```

This is a snippet inside a method with `java.util.Locale` imported. `Locale` normalizes case during parsing and tag rendering.

**Do not confuse "canonical spelling" with "every subtag verified by IANA."** `Locale.toLanguageTag()` can produce a *well-formed* tag from input without consulting the full IANA registry to guarantee every language/region code is registered.

### 4.1. A Plausible-Looking Tag Can Still Be Meaningless in the Application

For example, `xx-YY` satisfies the two-letter language/region form, yet the subtags need not have valid registrations or corresponding application content. If the system only has translations for `vi-VN`, `en-US`, and `zh-Hant-TW`, you must **allowlist supported tags** instead of accepting any regex-passing string as an available language.

### 4.2. Grandfathered/Legacy Tags

BCP 47 retains compatibility paths for certain grandfathered tags. `Locale.forLanguageTag(...)` has rules to convert legacy codes that have preferred values. Do not maintain a full mapping from memory or assume canonicalization across two JDK versions always preserves the initial string verbatim. If preserving the sender's exact text is required, store the raw input alongside the canonical version.

### 4.3. Empty/Undetermined Tag

`und` is the code for **undetermined language**. It has valid semantics in BCP 47, but a "mandatory translation language" API may reject it. Distinguish:
- **Syntax:** `und` can be a well-formed tag.
- **Product policy:** should the `preferredLanguage` field be an actual language with translations?

The demo in Section 13 has an **application policy** that rejects `und` when a primary language is required; it does not claim `und` is invalid BCP 47.

## 5. BCP 47 in Java 17+: `Locale` and Core APIs

### 5.1. From Wire String to `Locale`

```java
Locale locale = Locale.forLanguageTag("zh-Hant-TW");

System.out.println(locale.getLanguage());    // zh
System.out.println(locale.getScript());      // Hant
System.out.println(locale.getCountry());     // TW
System.out.println(locale.toLanguageTag());  // zh-Hant-TW
```

This is a runnable snippet inside `main` with `import java.util.Locale;`; the complete program is provided in Section 13.

`Locale` represents a locale selection, not translations or business rules. To format dates, numbers, or currencies, pass `Locale` to `DateTimeFormatter`, `NumberFormat`, `Collator`, or the appropriate API, subject to the runtime's locale data limitations.

### 5.2. Turning `Locale` Back into an Exchange String

```java
String wireTag = locale.toLanguageTag();
```

Use `toLanguageTag` instead of `toString` when writing language metadata to HTTP headers, JSON, databases, or message buses. `Locale.toString` returns a Java debug representation that may include `_`, `#`, or other details that are not BCP 47 wire format.

### 5.3. `Locale` Is Immutable and Thread-Safe for Reading

`Locale` is an immutable class; an instance can be shared as a configuration value, yet **you should not mutate `Locale.setDefault(...)` globally** to handle requests in different languages on the same server. The JVM's default locale has too broad a scope and invites data races and misformatting. Pass `Locale` explicitly down to formatters and services within the request context.

### 5.4. Do Not Rely on the Default Locale to Produce Tags

`Locale.getDefault()` reflects the process environment configuration, not user preferences. A container service defaulting to `en-US` must not assume every customer wants English. Tag strings should come from **verified user settings**, negotiated requests, or explicit content metadata.

## 6. Distinguishing a Lenient Parser from a Strict Validator

This is **the most dangerous trap** when accepting tags across an API, because malformed input can be silently "repaired into validity" without the caller noticing.

### 6.1. `Locale.forLanguageTag` Is a Tolerant Parser

Per the Javadoc, `Locale.forLanguageTag(tag)` **ignores the first ill-formed subtag and all following subtags**. Thus:

```java
String result = Locale.forLanguageTag("en_US").toLanguageTag();
// "und" on JDK 17 in this example.
```

Because `en_US` lacks valid BCP 47 structure, the parser throws no exception and instead creates a locale from whatever prefix could be parsed (here, no valid language). Code that uses `forLanguageTag` without verification can silently alter data meaning.

### 6.2. `Locale.Builder.setLanguageTag` Checks Well-Formedness

```java
try {
    Locale strict = new Locale.Builder()
            .setLanguageTag("en_US")  // IllformedLocaleException
            .build();
} catch (IllformedLocaleException expected) {
    // Reject syntactically invalid input.
}
```

Use `Locale.Builder` when **you do not want malformed portions silently ignored**. The exception is `java.util.IllformedLocaleException` (a subclass of `RuntimeException`).

### 6.3. Strict Syntax ≠ Registry/Allowlist Validation

`Builder.setLanguageTag` checks *well-formed syntax*, **not whether every subtag exists in the IANA Language Subtag Registry**. Applications need additional layers of control if business logic requires it:

1. Reject `null` or empty strings for mandatory fields.
2. Bound input length (to prevent parser abuse).
3. Validate syntax via `Locale.Builder.setLanguageTag`.
4. Require a primary language if `preferredLanguage` disallows `und` or pure private-use tags.
5. Check against an **allowlist of tags for which the system actually has translations**.
6. If full registry semantics are needed, use managed, up-to-date registry data/libraries rather than a regex missing subtag rules.

### 6.4. Handling Bad Input Should Be an API Policy Decision

For requests that create or mutate data with an invalid language field, return an appropriate validation error (e.g., HTTP 400) rather than silently falling back. For **UI language negotiation** from an optional header, falling back without failing the entire request is reasonable. The two policies serve different purposes; do not apply one behavior to every endpoint.

### 6.5. Do Not Use `new Locale(...)` Just to Parse Wire Tags

The legacy constructor taking `language`/`country`/`variant` uses arguments differing from BCP 47 syntax and is no substitute for a parser. Instead, construct via:

```java
Locale locale = Locale.forLanguageTag("sr-Latn-RS");
```

or:

```java
Locale locale = new Locale.Builder()
        .setLanguageTag("sr-Latn-RS")
        .build();
```

Do not attempt to split `sr-Latn-RS` manually into `language, country, variant` via `split("-")` and guess indexes, because script, region, variants, and extensions are all optional.

## 7. Unicode Locale Extensions and Formatting Meaning

BCP 47 has an extension mechanism; `u` carries Unicode locale keywords, for example:

```java
Locale locale = Locale.forLanguageTag(
        "en-US-u-ca-buddhist-nu-thai");
String calendar = locale.getUnicodeLocaleType("ca"); // buddhist
String numbering = locale.getUnicodeLocaleType("nu"); // thai
```

You can read `calendar` and `numbering` from the locale object. However:
- `u-ca` describes a **calendar preference**; it does not mean the text is written in Thai.
- `u-nu` describes a **numbering system**; it does not state the user's nationality.
- A formatting API may support only a subset of locale data depending on the JDK/provider. **Do not claim every Unicode extension necessarily produces distinct formatting** on every system.
- If a product API permits only `language-script-region`, you may strip extensions according to a **documented policy**, but do not silently discard meaningful data when the schema promised to preserve full tags.

### 7.1. Store the Whole Tag or Separate Fields?

If the intent is to preserve full locale preferences, storing **a single BCP 47 string** keeps script, variant, and extensions intact. If the application needs to search/filter by language or region separately, derive index columns while keeping a clear source of truth.

### 7.2. Do Not Infer Unicode Normalization from a Tag

`vi-VN` does not specify whether Unicode strings are NFC or NFD. Two visually identical strings can have different code points. When text must be compared or stored in a specific normalization form, use `java.text.Normalizer` per business contract. **BCP 47 neither normalizes text nor translates it.**

## 8. Exchange in JSON, Message Buses, and Databases

A simple data schema might contain:

```json
{
  "id": "article-42",
  "languageTag": "vi-VN",
  "title": "BCP 47 Example",
  "body": "Content written in Vietnamese."
}
```

This is a **sample payload**; `languageTag` is an application-chosen field name, not a mandatory field name across all JSON standards. A contract between two services should agree on:
- Field name, string type, and nullability.
- Whether generic languages like `vi` are allowed or only specific ones like `vi-VN`.
- Whether script/region/variant/extensions are accepted.
- Strictness of syntax and allowlist/registry validation.
- How to respond when no translation exists for a tag.
- Whether to canonicalize on storage, and whether raw input must be retained for auditing.
- Trust level between language metadata and actual text content.

### 8.1. Storing Metadata per Translation

Example:

```json
{
  "documentId": "policy-42",
  "translations": {
    "vi-VN": {"title": "Điều khoản"},
    "en-US": {"title": "Terms"},
    "zh-Hant-TW": {"title": "條款"}
  }
}
```

The keys are BCP 47 tags; frontend and backend can exchange them consistently. If the **translation team** updates the wording of a translation, the tag labels the translation entry without guaranteeing the prose actually matches that language.

When using language tags as JSON keys:
- Normalize before writing and enforce an appropriate unique constraint.
- Define a case-insensitive comparison policy so `en-US` and `en-us` do not become two distinct logical keys.
- Do not mix `en_US` into the same map.
- Define fallback behavior when an exact key is absent.

### 8.2. What Should the Database Schema Choose?

A `language_tag VARCHAR(...)` column can store canonical BCP 47 strings and be indexed for lookup. Do not pick `CHAR(2)` merely because some languages have two letters. Column length should follow schema/application policy (BCP 47 allows multiple subtags); if bounded, validate with an error message instead of truncating the string.

If separate `locale_region` or `script` columns exist, derive them with a consistent parser and maintain a clear source of truth. Do not silently overwrite a customer's chosen language tag based on IP geolocation.

### 8.3. Event/Message Contracts

An event can carry both `contentLanguage` (language of the payload) and `preferredLanguage` (language desired by the recipient). Avoid a single ambiguous `locale` field that a consumer might interpret as physical location or time zone. In asynchronous systems, schema versions and fallback policies must remain consistent between producer and consumer.

### 8.4. Do Not Use Tags as an Authorization Mechanism

Language tags supplied by users or headers are **untrusted input**. `Accept-Language: en-US` does not prove permission to access US-restricted content. Authorization, data residency, licensing, and locale negotiation are distinct policies.

## 9. HTTP `Accept-Language`: Not a Single Language Tag

HTTP `Accept-Language` (RFC 9110 `12.5.4`) is a **prioritized list of language ranges**, optionally with `q` weights:

```http
GET /articles HTTP/1.1
Host: example.test
Accept-Language: fr-CA, en-GB;q=0.8, vi-VN;q=0.5
```

This is a **protocol example**, where `example.test` is an illustrative domain. Meaning:
- Highest priority is `fr-CA` (default `q` is `1.0`).
- Accepts `en-GB` with priority `0.8`.
- Accepts `vi-VN` with priority `0.5`.
- If the server **only has `en-GB` and `vi-VN`**, the sensible lookup choice is `en-GB`, without fabricating an `fr-CA` translation.
- The header does not imply the client's request body is necessarily in `fr-CA`.

### 9.1. `q` Weights

RFC 9110 defines `qvalue` in the range `0` to `1`. Omitting `q` defaults the weight to `1`. `q=0` indicates that representation is unacceptable; senders should not generate more than three decimal digits in a qvalue.

Examples:

```text
Accept-Language: en-US;q=0.9, vi-VN;q=0.8
Accept-Language: de, en;q=0.5
Accept-Language: *
```

`*` is a wildcard language range used in matching, not a concrete content tag. Do not store `*` in `Content-Language` or in a database column requiring **a single** BCP 47 language tag.

### 9.2. Language Preference Declarations Can Leak Information

`Accept-Language` is typically sent by browsers according to user configuration. A detailed list of many tags can contribute to fingerprinting, so servers should avoid storing full raw headers indefinitely when unnecessary. Do not treat the header as a reliable identifier or always-accurate fact; clients can omit, misconfigure, or intentionally alter it.

### 9.3. Ranges Differ from Tags

`Accept-Language: en` is a **range requesting English**. A representation tagged `en-US` or `en-GB` may belong to the candidate set depending on matching policy. By contrast, **`Content-Language: en-US`** is a **tag attached to actual content**. The two headers have different roles.

### 9.4. Servers May Have Other Preferences

Some services prioritize a language saved in the user profile, an explicit route choice (`/vi/...`), or a query parameter over the browser header. This is a **product rule** that should be documented. `Accept-Language` should not silently override a user's saved selection.

## 10. HTTP `Content-Language`: Representation Metadata

RFC 9110 `8.5` describes `Content-Language` as metadata for the **audience language of the representation**, which can contain one or more language tags.

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Language: vi-VN
Vary: Accept-Language
```

In this response example:
- `Content-Language: vi-VN` states the payload is associated with Vietnamese.
- `Content-Type: application/json; charset=utf-8` states the media type/encoding and **does not determine natural language**.
- `Vary: Accept-Language` informs caches that the representation may vary based on that request header; add `Vary` only when that header actually drives response selection.

### 10.1. Do Not Confuse `Content-Language` with `Accept-Language`

| Header | Where does it appear? | Meaning |
| --- | --- | --- |
| `Accept-Language` | Usually request | Which languages the client prefers and in what priority |
| `Content-Language` | Request or response when appropriate | Language(s) of the intended audience for the attached representation |
| `Content-Type` | Request/response | Media type and parameters such as charset |
| `Vary` | Response | Request headers affecting representation selection for caching |

If a JSON response contains multiple translations, `Content-Language` may not capture field-level semantics. In such cases, field-level metadata or a translation map matters more. Do not arbitrarily attach a single `Content-Language` tag and assume every string inside the JSON uses that tag.

### 10.2. Language, Script, Region, and Encoding Are Separate

`zh-Hant-TW` expresses language/script/region; `UTF-8` is a byte encoding for Unicode. `zh-Hant` does not define a separate codepage, does not mandate a single font, and does not replace charset/MIME encoding headers.

### 10.3. Add `Vary` Appropriately

If the response body depends on `Accept-Language`, `Vary: Accept-Language` is the proper HTTP caching mechanism. If the application varies responses by user profile or personalized content, appropriate privacy/cache controls are needed beyond `Vary` alone. Never rely solely on language tags to partition access-controlled data.

## 11. RFC 4647: Lookup and Filtering Have Different Goals

RFC 4647 specifies *language matching* techniques.

### 11.1. Lookup: Selecting **One** Representation

A service returning a single translation can use `Locale.lookupTag`:

```java
List<Locale.LanguageRange> priorities =
        Locale.LanguageRange.parse(
            "fr-CA, en-GB;q=0.8, vi-VN;q=0.5");

List<String> supported =
        List.of("vi-VN", "en-GB", "en-US", "zh-Hant-TW");

String selected = Locale.lookupTag(priorities, supported);
// "en-GB" given the candidates above.
```

The snippet requires `import java.util.*`. `lookupTag` returns **the best-matching tag from the supplied set**, or `null` when nothing matches. Never synthesize a tag for which the server lacks real content.

**Note:** Tags like `fr-CA` might not match a candidate like `fr-FR` in lookup the way intuition expects; the RFC 4647 algorithm follows specific range-truncation rules. If you want dialect fallback within a language family, explicitly design and test that policy rather than assuming all variants of a language are interchangeable.

### 11.2. Filtering: Returning **Multiple** Matching Representations

`Locale.filterTags` returns a list of tags matching the ranges per the filtering mechanism:

```java
List<String> matches = Locale.filterTags(
    Locale.LanguageRange.parse("zh, en;q=0.5"),
    List.of("en-US", "zh-Hant-TW", "vi-VN", "zh-Hans-CN"));

// With the current candidates/test:
// [zh-Hant-TW, zh-Hans-CN, en-US]
```

Key differences:
- Lookup: selects **one** candidate or yields no result.
- Filtering: returns **a set** of matching candidates ordered by priority policy.
- Filtering does not automatically translate `zh-Hans-CN` into `zh-Hant-TW`.
- Do not let an unfamiliar filtered tag be treated as "content exists" when the system has no corresponding translation file/strings.

### 11.3. Language Priority Lists from Headers

`Locale.LanguageRange.parse` has been available since Java 8 and remains valid on Java 17. It supports priority list syntax, q-weights, and can expand equivalent language ranges via JDK registry mappings. Do not write your own `header.split(",")` parser that ignores `q`; such approaches break easily on extensions, whitespace, and malformed syntax.

### 11.4. What If There Is No Match?

`Locale.lookupTag(...)` can return `null`; the application needs a **predefined fallback**. For example:
- Application default: `vi-VN`.
- Original source language of the article: `en-US`.
- A user-selected tag verified to have content.

BCP 47 imposes no single universal fallback across all products. If a tag has `q=0` (not acceptable), avoid picking that exact rejected tag just to produce a response; design sensible RFC 9110 and minimal-content policies.

### 11.5. Do Not Use Matching as Access Control

If a user requests `fr` and no translation exists, some applications return the default, some show a language picker, and some may return `406 Not Acceptable` depending on HTTP semantics and policy. **Never** let negotiation control access to confidential data.

## 12. Language Selection in the Backend: A Maintainable Flow

A typical request flow:

```text
HTTP request
    |
    +-- Explicit user choice? ---- Yes ---> Validate & select supported tag
    |
    +-- Saved profile preference? - Yes --> Validate & select supported tag
    |
    +-- Accept-Language present? -- Yes --> Parse LanguageRange + RFC4647 lookup
    |
    +-- No match --------------------------> Documented default/fallback
    |
    v
Load actual content/translation for selected tag
    |
    v
Set Content-Language according to response representation
Set Vary: Accept-Language when request header drives selection
    |
    v
Serialize UTF-8 response with explicit metadata if needed
```

This is an **application pattern**, not a mandatory RFC ordering. If the user explicitly picks a language in their account, the application can prioritize that choice above the browser header.

### 12.1. Input Must Be Bounded

`Accept-Language` is a client-controlled header. Enforce reasonable size and element-count limits to prevent oversized input parsing. Catch specific exceptions and apply a clear fallback or HTTP error policy. Avoid logging raw headers on every request unnecessarily.

### 12.2. Supported Tags Should Reflect Real Content

`List.of("vi-VN","en-GB","en-US",...)` must reflect **deployed translations**, not every locale recognized by the JDK. Just because `Locale.forLanguageTag("eo")` succeeds does not mean your application has an Esperanto translation.

### 12.3. Fallback Must Not Become Silent Data Corruption

In UI negotiation, falling back to a default on a bad header may be acceptable. In a database mutation, if a client sends `languageTag=en_US`, normalizing it to `und` and persisting that is a business bug. Return a field-specific validation error instead.

### 12.4. Set the Right Tag on the Response

Suppose a client requests `fr-CA` while the server selects `en-GB`. The response header must reflect **the translation actually sent** (e.g., `Content-Language: en-GB`), rather than echoing the requested `fr-CA` as if the response were in French.

## 13. Complete Java 17+ Program: Parse, Validate, Negotiate, and Serialize Tags

File **`Bcp47ExchangeDemo.java`** uses **JDK 17+** with no external libraries. It verifies:

1. `Locale.forLanguageTag("SR-latn-rs")` normalizes to `sr-Latn-RS` and extracts language/script/region.
2. Unicode extension `u-ca-buddhist-nu-thai` provides calendar and numbering keywords.
3. The tolerant parser turns `en_US` into `und`; strict `Locale.Builder` validation **rejects `en_US`**.
4. Application validation policy can reject `und` when a primary language is required.
5. `Accept-Language` with q-weights selects `en-GB` when `fr-CA` is absent from the supported list.
6. Script-aware lookup selects `zh-Hant-TW`.
7. No match or malformed header falls back to `vi-VN` under the **UI selection policy**.
8. `filterTags` returns candidates ordered by preference.
9. Normalizing a tag before generating the response `Content-Language`.

**Verification scope:** the program was compiled and executed with `javac/java` on JDK 17+, exit code 0, producing the exact stdout below. This tests **API behavior** and the demo policy; it does not verify IANA registry semantics for arbitrary tags or real application translation content.

### 13.1. Complete Code `Bcp47ExchangeDemo.java`

```java
import java.util.*;
import java.util.stream.Collectors;

public final class Bcp47ExchangeDemo {
    private static void check(boolean yes, String message) {
        if (!yes) throw new AssertionError(message);
    }

    // Application validation: strict syntax, no undefined/only-private tag.
    public static String canonicalTag(String raw) {
        if (raw == null || raw.isBlank() || raw.length() > 100) {
            throw new IllegalArgumentException("missing or oversized tag");
        }
        final Locale locale;
        try {
            locale = new Locale.Builder().setLanguageTag(raw).build();
        } catch (IllformedLocaleException ex) {
            throw new IllegalArgumentException("malformed BCP 47 tag", ex);
        }
        if (locale.getLanguage().isEmpty()) {
            throw new IllegalArgumentException("language required");
        }
        return locale.toLanguageTag();
    }

    // UI fallback policy. Not a substitute for validating a stored tag.
    public static String selectResponseTag(
            String acceptLanguage, List<String> supported, String fallback) {
        if (acceptLanguage == null || acceptLanguage.isBlank()
                || acceptLanguage.length() > 512) {
            return fallback;
        }
        try {
            List<Locale.LanguageRange> priorities =
                    Locale.LanguageRange.parse(acceptLanguage);
            String selected = Locale.lookupTag(priorities, supported);
            return selected == null ? fallback : selected;
        } catch (IllegalArgumentException malformedHeader) {
            return fallback;
        }
    }

    public static void main(String[] args) {
        Locale serbian = Locale.forLanguageTag("SR-latn-rs");
        check("sr-Latn-RS".equals(serbian.toLanguageTag()), "canonical");
        check("sr".equals(serbian.getLanguage()), "language");
        check("Latn".equals(serbian.getScript()), "script");
        check("RS".equals(serbian.getCountry()), "region");
        System.out.println("canonical.tag=" + serbian.toLanguageTag());
        System.out.println("canonical.parts=sr|Latn|RS");

        Locale unicode = Locale.forLanguageTag(
                "en-US-u-ca-buddhist-nu-thai");
        check("buddhist".equals(unicode.getUnicodeLocaleType("ca")),
                "calendar extension");
        check("thai".equals(unicode.getUnicodeLocaleType("nu")),
                "numbering extension");
        System.out.println("unicode.calendar="
                + unicode.getUnicodeLocaleType("ca"));
        System.out.println("unicode.numbers="
                + unicode.getUnicodeLocaleType("nu"));

        check("und".equals(
                Locale.forLanguageTag("en_US").toLanguageTag()),
                "lenient truncation");
        boolean strictRejects = false;
        try {
            canonicalTag("en_US");
        } catch (IllegalArgumentException expected) {
            strictRejects = true;
        }
        check(strictRejects, "strict syntax");
        System.out.println("parse.lenientUnd=true");
        System.out.println("parse.strictRejected=true");
        check("zh-Hant-TW".equals(canonicalTag("ZH-hant-tw")),
                "strict canonicalization");
        System.out.println("parse.strictCanonical=zh-Hant-TW");
        boolean undRejected = false;
        try {
            canonicalTag("und");
        } catch (IllegalArgumentException expected) {
            undRejected = true;
        }
        check(undRejected, "application requires a language");
        System.out.println("parse.undRejectedByPolicy=true");

        List<String> supported =
                List.of("vi-VN", "en-GB", "en-US", "zh-Hant-TW");
        check("en-GB".equals(selectResponseTag(
                "fr-CA, en-GB;q=0.8, vi-VN;q=0.5",
                supported, "vi-VN")), "weighted lookup");
        System.out.println("http.weightedLookup=en-GB");
        check("zh-Hant-TW".equals(selectResponseTag(
                "zh-Hant-TW, en-US;q=0.6", supported, "vi-VN")),
                "script-aware");
        System.out.println("http.scriptLookup=zh-Hant-TW");
        check("vi-VN".equals(selectResponseTag(
                "de-DE", supported, "vi-VN")), "fallback");
        System.out.println("http.noMatchFallback=vi-VN");
        check("vi-VN".equals(selectResponseTag(
                "en_US;q=wat", supported, "vi-VN")), "invalid header");
        System.out.println("http.invalidFallback=vi-VN");

        List<String> filtered = Locale.filterTags(
                Locale.LanguageRange.parse("zh, en;q=0.5"),
                List.of("en-US", "zh-Hant-TW", "vi-VN", "zh-Hans-CN"));
        check(filtered.equals(
                List.of("zh-Hant-TW", "zh-Hans-CN", "en-US")),
                "filter order");
        System.out.println("http.filter=" + String.join(",", filtered));

        String outgoingContentLanguage = canonicalTag("VI-vn");
        check("vi-VN".equals(outgoingContentLanguage), "response tag");
        System.out.println("http.contentLanguage=" + outgoingContentLanguage);
        System.out.println("checks=PASS");
    }
}
```

### 13.2. Run Commands

```bash
javac -encoding UTF-8 Bcp47ExchangeDemo.java
java Bcp47ExchangeDemo
```

Only JDK 17+ is required. No web server, HTTP client, database, ICU4J, i18n library, or external JARs are needed. The code is self-contained and simulates language selection policy from supplied inputs.

### 13.3. Verified Exact Stdout

```text
canonical.tag=sr-Latn-RS
canonical.parts=sr|Latn|RS
unicode.calendar=buddhist
unicode.numbers=thai
parse.lenientUnd=true
parse.strictRejected=true
parse.strictCanonical=zh-Hant-TW
parse.undRejectedByPolicy=true
http.weightedLookup=en-GB
http.scriptLookup=zh-Hant-TW
http.noMatchFallback=vi-VN
http.invalidFallback=vi-VN
http.filter=zh-Hant-TW,zh-Hans-CN,en-US
http.contentLanguage=vi-VN
checks=PASS
```

The printed output is independent of time, network, or the OS default locale. This is actual stdout from compiling and running the Java demo, not speculative output.

### 13.4. Explaining `canonical.*`

Locale receives `SR-latn-rs`, yet `toLanguageTag()` returns `sr-Latn-RS`. `getLanguage()`, `getScript()`, and `getCountry()` return each respective component. **Spelling normalization** does not confirm the user is physically in RS.

### 13.5. Explaining `unicode.*`

`en-US-u-ca-buddhist-nu-thai` is parsed by Java into calendar preference `buddhist` and numbering-system preference `thai`. The demo only reads the keywords; **do not assume every formatter supports and applies them identically**.

### 13.6. Explaining `parse.*`

`Locale.forLanguageTag("en_US")` throws no exception, drops the invalid portion, and returns a locale serialized as `und` in this test. `new Locale.Builder().setLanguageTag("en_US")` throws an exception, which the application converts into a validation failure. `und` is a valid tag meaning "undetermined," yet the demo intentionally rejects it under a **policy requiring an identified language**.

### 13.7. Explaining `http.weightedLookup`

Supported list: `vi-VN`, `en-GB`, `en-US`, `zh-Hant-TW`. The user prefers `fr-CA` most, yet the server has no matching version; `en-GB` is the next-highest matching candidate, so it is selected. Do not serve English content disguised under a fake `fr-CA` tag.

### 13.8. Explaining `http.scriptLookup`

The requested range `zh-Hant-TW` matches an available representation. This illustrates why `Hant` and `Hans` must remain distinct; do not use bare `zh` and accidentally send Simplified Chinese to someone requesting Traditional Chinese when the product separates the two.

### 13.9. Explaining `http.filter`

`Locale.filterTags(...)` returns three matching candidates ordered by preference in the input/test. `vi-VN` is excluded because it matches neither `zh` nor `en`. This is **filtering**, not "translating" or generating results from a model.

### 13.10. Explaining `http.contentLanguage`

The output policy calls `canonicalTag("VI-vn")`, producing `vi-VN`. That is the appropriate tag to attach as metadata to a response chosen to be the Vietnamese version. **Do not blindly take this tag from raw `Accept-Language`**; base it on the actual content being sent.

## 14. Designing Tests for BCP 47

### 14.1. Minimum Test Matrix

| Input / scenario | Test objective |
| --- | --- |
| `vi-VN` | Parse into language `vi`, region `VN` |
| `en` | Tag without region remains valid |
| `sr-Latn-RS` | Extract script and region |
| `zh-Hant-TW` | Preserve script distinction |
| `es-419` | Region can be 3 digits |
| `en-US-u-ca-buddhist` | Unicode calendar extension |
| `en-US-u-nu-thai` | Unicode numbering extension |
| `de-CH-1901` | Variant and registered semantics |
| `en_US` | Strict validation rejects |
| `und` | Field-dependent policy; not inherently invalid BCP 47 |
| `null`, blank strings | Return validation error on required fields |
| Very long tag | Bound input length |
| Unsupported yet syntactically well-formed | Do not assume translation exists |
| `Accept-Language` with `q` | Prioritize by quality values |
| `Accept-Language` with `*` | Handle wildcard per matching/fallback policy |
| Malformed `Accept-Language` | Clear fallback or validation policy |
| No matching candidate | Null result + documented fallback |
| `Content-Language` | Tag reflects actual content |
| JSON keys with mixed casing | Canonicalize / enforce uniqueness constraint |
| NFC/NFD content | Unicode normalization is a separate concern |
| API restricting supported tags | Select only content that actually exists |

### 14.2. Useful Property-Based Checks

Some useful properties:
- For any app-accepted tag, `Locale.toLanguageTag()` returns a non-empty string with BCP 47 syntax.
- After canonicalization, different input casings do not create two distinct logical keys.
- Matching never returns a tag outside the **supported list**.
- Fallback is always a tag actually supported by the service.
- Response `Content-Language` matches the selected resource/translation.
- On invalid input, the system never silently persists `und` as if it were a valid article language.

**Note:** Java Javadoc does not guarantee every language tag *round-trips* preserving the original string identically due to legacy mappings/variants. Do not assert `tag.equals(Locale.forLanguageTag(tag).toLanguageTag())` for **every** possible tag.

### 14.3. Test Content, Not Only Parsers

BCP 47 identifies language labels; **it does not check translation prose**. An endpoint returning `Content-Language: vi-VN` with an English body can pass syntax tests while failing business correctness. Integration tests should check a known key and compare the actual translation/metadata against the translation catalog and fallback policy.

### 14.4. Testing HTTP Cache Negotiation

If the response body varies with `Accept-Language`, verify the response includes `Vary: Accept-Language` and that CDN/cache keys are properly designed. Do not share personalized cached responses across users simply because their language matches.

## 15. Common Mistakes and Fixes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Passing `en_US` as a BCP 47 tag | Invalid syntax; parser may drop bad parts | Use `en-US` |
| Storing `Locale.toString()` in APIs | Not guaranteed wire tag; uses `_` | `toLanguageTag()` |
| Using `split("-")` and guessing field 2 is region | Script/variants/extensions are optional | `Locale.forLanguageTag` / Builder |
| Accepting only regex `xx-YY` | Rejects many valid tags | Use a BCP 47 parser |
| Treating `forLanguageTag` as a strict validator | Silently drops ill-formed subtags | `Locale.Builder.setLanguageTag` |
| Assuming Builder syntax pass means IANA registration | Can be well-formed yet unregistered | Registry data/allowlist per requirements |
| Treating `und` as an RFC error | `und` means undetermined | Product policy decides |
| Treating region as residence/citizenship | Wrong semantics | Treat only as language variety metadata |
| Treating script as region | Loses `Hant/Hans`, `Latn/Cyrl` distinction | Store and match script |
| Treating BCP 47 as encoding | Confuses language with charset | UTF-8 and Content-Language are independent |
| Assuming valid tag implies a translation exists | Resources may not exist | Supported list from catalog |
| Writing `Accept-Language.split(",")` ignoring `q` | Wrong priority order | `Locale.LanguageRange.parse` |
| Treating `Accept-Language` as a single tag | Contains lists and wildcards | RFC 4647 ranges |
| Ignoring `q=0` | May select unacceptable representation | Apply HTTP negotiation policy |
| Copying raw preference into `Content-Language` | Header may mismatch selected body | Set according to actual response |
| Lacking a clear fallback | Null errors or random languages | Documented default |
| Confusing filter and lookup | One returns many, one returns one | Pick API by goal |
| Calling `Locale.setDefault` per request | Global effect, prone to races | Pass Locale per request |
| Treating language tag as authorization | Permission/licensing flaw | Authorize independently |
| Logging every long raw header | Storage waste and privacy risk | Bound/filter logs |
| Thinking `u-nu` changes text language | Represents numbering preference | Separate language and formatting |
| Using tags instead of Unicode Normalizer | NFC/NFD are unrelated directly | Normalize text when needed |
| Copying locale headers without encoding | Transport may fail | Separate UTF-8/media type |

## 16. Practical Application Checklist

- [ ] Schema explicitly defines the field as a **BCP 47 language tag**, not a display name.
- [ ] Values use `-`, not `_`, on the wire.
- [ ] Language/script/region are distinguished when needed by the product.
- [ ] A region is not forced onto language-only tags.
- [ ] Unicode extensions are preserved if required by contract.
- [ ] Nationality/location is never inferred from a tag.
- [ ] `Locale.toLanguageTag()` is used for serialization.
- [ ] `Locale.Builder.setLanguageTag` is used when strict syntax is needed.
- [ ] Valid syntax is not equated with IANA registry validity.
- [ ] An allowlist exists for translations the app actually supports.
- [ ] Input size bounds are enforced.
- [ ] Explicit policies exist for `und` and private-use tags.
- [ ] `Accept-Language` is read as a priority list, not a single tag.
- [ ] Weights/qvalues are handled per RFC 9110.
- [ ] `Locale.LanguageRange.parse` and `lookupTag` / `filterTags` are chosen by goal.
- [ ] Documented fallback exists when no match is found.
- [ ] Request language is never echoed in response headers when content differs.
- [ ] `Content-Language` reflects the actual representation when appropriate.
- [ ] `Vary: Accept-Language` is set when the header affects cached responses.
- [ ] Encoding (UTF-8) and language metadata are handled separately.
- [ ] Global default locale is never mutated per request.
- [ ] In APIs storing user preferences, syntax errors never silently turn into `und`.
- [ ] JSON/database canonicalization and uniqueness have been verified.
- [ ] Language tags are never used as proof of authorization/region access.
- [ ] Test cases cover scripts, variants, extensions, and invalid syntax.
- [ ] Flow is tested against the product's actual supported translations.
- [ ] JDK 17+ Java code compiles/runs and stdout matches.

## 17. FAQ

**1. Is BCP 47 the name of a language?**  
No. It is a standard best practice for **labeling languages**, comprising RFC 5646 and RFC 4647.

**2. Is `en_US` a valid BCP 47 tag?**  
No. The BCP 47 form uses `en-US`. `en_US` can appear in legacy locale representations, but should not be used in new APIs.

**3. Does `Locale.forLanguageTag` throw an exception on invalid tags?**  
Not strictly: it drops the first ill-formed subtag and everything after it. To report syntax errors, use `Locale.Builder.setLanguageTag`.

**4. Is `Locale.toString` equivalent to `toLanguageTag`?**  
No. `toLanguageTag` yields an IETF BCP 47 string suitable for data exchange.

**5. Is `zh-Hant` the same as `zh-TW`?**  
No. The former specifies script, while the latter specifies region. Do not interchange them blindly.

**6. What does `sr-Latn-RS` split into?**  
Language `sr`, script `Latn`, region `RS`.

**7. Do we always need to send a region like `VN`?**  
No. `vi` can be sufficient. Choose specificity according to content and product contract.

**8. Is `und` an error?**  
Not inherently. It represents an undetermined language; an application can reject it per its own policy.

**9. Does valid syntax mean IANA registered?**  
No. Separate registry/validity checks or an allowlist are needed if it matters.

**10. Is `Accept-Language` just a single tag?**  
No. It is a **weighted/ordered set of ranges**, possibly including wildcards.

**11. What does `q=0.8` mean?**  
A quality weight expressing relative preference; not the probability that a user knows the language.

**12. How do lookup and filtering differ?**  
Lookup picks one tag or null; filtering returns a list of matching tags.

**13. What if a client wants `fr-CA` but the server only has `en-GB`?**  
Apply your published matching and fallback policy. Do not fabricate a translation the system does not have.

**14. Should `Content-Language` copy `Accept-Language` verbatim?**  
No. It describes the representation actually sent.

**15. Does `Content-Language` replace `charset=utf-8`?**  
No. Language and character encoding are two separate properties.

**16. Should `Locale.setDefault` be called per request?**  
No. It affects the entire JVM; pass `Locale` explicitly per request.

**17. What do `u-ca` and `u-nu` do?**  
They are Unicode locale extension keywords for calendar and numbering preferences; they do not translate text.

**18. Can `x-private` be used on public APIs?**  
It has valid private-use syntax in defined cases, yet its meaning exists only by mutual agreement; avoid using it instead of standard tags unless necessary.

**19. Does a language tag reveal where a user is located?**  
No. Do not use it for authorization, taxes, residency, or content licensing.

**20. How do I verify a real application?**  
Test the parser, matching, translation catalog, response headers, and cache behavior; the demo tests only confirm a subset of API behaviors.

## 18. Conclusion and Current Standards

For durable language metadata exchange across systems:

1. **Use BCP 47 tags** such as `vi-VN`, `sr-Latn-RS`, and `zh-Hant-TW`.
2. **Serialize with `Locale.toLanguageTag()`**, not `Locale.toString()`.
3. **Separate parsing and validation:** `forLanguageTag` is tolerant; `Locale.Builder.setLanguageTag` enforces strict syntax, yet does not replace registry/allowlist checks.
4. **Distinguish tags from ranges:** `Content-Language` describes content language; `Accept-Language` conveys priorities/ranges.
5. **Match using Java 17+ APIs** such as `Locale.LanguageRange.parse`, `Locale.lookupTag`, or `Locale.filterTags`, serving only translations that actually exist.
6. **Have a clear fallback** and never use language preferences as authorization data.
7. **Do not confuse language with encoding, Unicode normalization, time zone, or country**.
8. **Use RFC 5646, RFC 4647, RFC 9110, and the IANA registry** as standards to verify semantics.

### Official Documentation

- [Oracle Java SE 17 — `Locale`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html): `toLanguageTag`, `forLanguageTag`, `lookupTag`, `filterTags`.
- [Oracle Java SE 17 — `Locale.Builder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.Builder.html): `setLanguageTag` and `IllformedLocaleException`.
- [Oracle Java SE 17 — `Locale.LanguageRange`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.LanguageRange.html): `parse` and language priority lists.
- [Oracle Java SE 17 — `IllformedLocaleException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/IllformedLocaleException.html): exception when tag syntax is malformed.
- [RFC 5646 — Tags for Identifying Languages (BCP 47)](https://www.rfc-editor.org/rfc/rfc5646): language tag structure, registry, script/region/variant/extensions/private-use.
- [RFC 4647 — Matching of Language Tags (BCP 47)](https://www.rfc-editor.org/rfc/rfc4647): matching, lookup, and filtering.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `8.5 Content-Language`, `12.5.4 Accept-Language`, `12.4.2 Quality Values`, and `Vary`.
- [IANA Language Subtag Registry](https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry): registered subtags and preferred values.
- [Unicode UTS #35 — Locale Data Markup Language](https://unicode.org/reports/tr35/): Unicode locale extensions and exchanging locale preferences.
- [Oracle Java SE 17 — `Normalizer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html): Unicode normalization is a separate function, not language tagging.