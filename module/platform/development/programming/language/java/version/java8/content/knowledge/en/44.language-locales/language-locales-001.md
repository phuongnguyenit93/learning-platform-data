# Locale.LanguageRange and Language Priority Order in Java 8+

> **Parent topic:** Languages and locales. When an application supports multiple translations, users can send a prioritized list of languages (for example, HTTP `Accept-Language: vi-VN, en-US;q=0.8, en;q=0.6`). `java.util.Locale.LanguageRange` represents **a weighted language range**. `Locale.LanguageRange.parse`, `Locale.filter`/`filterTags`, and `Locale.lookup`/`lookupTag` match those preferences against the languages **the application actually supports**. This is a Java 8+ API implementing the RFC 4647 language matching mechanism and still applies on modern JDKs.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish `Locale` from `Locale.LanguageRange` and BCP 47 language tags.
2. Read a *Language Priority List* from HTTP `Accept-Language` or a custom string, and understand the `q` weight.
3. Create/read `LanguageRange` using constructors, `parse`, `getRange`, `getWeight`, `MIN_WEIGHT`, and `MAX_WEIGHT`.
4. Explain why priority order follows **descending q**, not necessarily the order of appearance in the header.
5. Use `filter/filterTags` to retrieve **multiple** candidates and `lookup/lookupTag` to select **one** best candidate.
6. Distinguish basic/extended ranges, `Locale.FilteringMode`, and the `*` wildcard.
7. Handle `q=0`, unmatched lists, malformed input, duplicates, and alias ranges.
8. Design an explicit fallback based on the available language set, without relying on the JVM default.
9. Avoid confusing language negotiation with access control, timezone, country, resource loading, or currency formatting.
10. Run a complete Java 8 program that tests parse, filter, lookup, extended modes, custom equivalents, and fallback.

## 2. Locale, language tag, and language range

`Locale` represents a language/region/script/extension configuration for internationalization. `Locale.toLanguageTag()` outputs a BCP 47 language tag such as `vi-VN`, `en-US`, `en-GB`, or `zh-Hant-TW`.

```java
Locale vn = Locale.forLanguageTag("vi-VN");
Locale uk = Locale.forLanguageTag("en-GB");
System.out.println(vn.toLanguageTag()); // vi-VN.
System.out.println(uk.getLanguage());    // en.
```

`Locale.LanguageRange`, on the other hand, is **a language selection pattern** that can match multiple tags. For example, `"en"` matches English tags such as `"en-US"` and `"en-GB"`. `"zh-*-TW"` contains a wildcard between subtags and is an extended range.

```java
Locale.LanguageRange wanted =
        new Locale.LanguageRange("en", 0.8);

String range = wanted.getRange();  // "en".
double weight = wanted.getWeight(); // 0.8.
```

Different roles:

| Concept | Example | Purpose |
| --- | --- | --- |
| BCP 47 language tag | `en-US` | Describes a language/region |
| `Locale` | `Locale.forLanguageTag("en-US")` | Used by formatter/resource APIs |
| `Locale.LanguageRange` | `new LanguageRange("en",0.8)` | Pattern and priority level |
| Language Priority List | `en-GB,vi;q=0.7,en;q=0.5` | Multiple desired languages in priority order |
| Supported tags | `[vi-VN,en-US,en-GB]` | Set of translations actually available in the application |
| `lookup` | Returns one `Locale` or `null` | Selects the best candidate |
| `filter` | Returns a list of `Locale` | Finds all matching candidates |

A `LanguageRange` **does not prove** the application has the corresponding resource. Authority over the supported list belongs to the server/app.

## 3. Priority lists and the `q` weight

Example HTTP format:

```http
Accept-Language: vi-VN, en-US;q=0.8, en;q=0.6, fr;q=0.4
```

| Range | Weight | Meaning |
| --- | ---: | --- |
| `vi-VN` | 1.0 default | Highest priority |
| `en-US;q=0.8` | 0.8 | US English after vi-VN |
| `en;q=0.6` | 0.6 | Accepts multiple English locales |
| `fr;q=0.4` | 0.4 | French at lower priority |

`Locale.LanguageRange.MAX_WEIGHT` is 1.0 and `MIN_WEIGHT` is 0.0. `q` ranges from 0 to 1; omitting `q` is equivalent to 1.0. In matching, `q=0` indicates that the range is **not acceptable**. Higher values take precedence.

Even if the input string is not ordered by q, `Locale.LanguageRange.parse` returns a priority list sorted by **descending weight**:

```java
List<Locale.LanguageRange> priorities =
        Locale.LanguageRange.parse(
                "fr;q=0.2, vi;q=0.8, en;q=1.0");
// Result is ordered en (1.0), vi (0.8), fr (0.2).
```

If multiple items have equal q, do not arbitrarily interpret them as a "correct country" policy or a fixed ranking beyond the API contract. If product-specific tie-breaking is needed, define it explicitly at the application layer and use a stable input collection.

### 3.1. q is not translation quality

`q=0.8` reflects the user's **preference**, not that the translation is 80% accurate, that the user resides there, or that they want to use that country's currency. Locale/region, currency, legal jurisdiction, timezone, and authorization must be modeled separately.

## 4. `Locale.LanguageRange.parse`

Supported signatures:

```java
static List<Locale.LanguageRange> parse(String ranges);

static List<Locale.LanguageRange> parse(
        String ranges, Map<String,List<String>> map);
```

Input accepts a comma-separated ranges string or a form prefixed with `Accept-Language:`:

```java
List<Locale.LanguageRange> a = Locale.LanguageRange.parse(
        "vi-VN, en-US;q=0.8, en;q=0.6");

List<Locale.LanguageRange> b = Locale.LanguageRange.parse(
        "Accept-Language: vi-VN, en-US;q=0.8, en;q=0.6");
```

HTTP frameworks usually return only the header **value**, without the `Accept-Language:` prefix. In that case, simply pass the value to `parse`; do not prepend the header name again.

### 4.1. Getting range and q via getters

```java
for (Locale.LanguageRange r : a) {
    String normalizedRange = r.getRange();
    double q = r.getWeight();
    // Use typed data.
}
```

`getRange()` usually returns the lowercase-normalized range, such as `"en-gb"`. `getWeight()` returns the numeric weight. `toString()` is useful for debugging, but you should not parse its display string by splitting it as a custom protocol.

### 4.2. Valid syntax differs from actual available resources

`parse` checks range/weight syntax but **does not validate against the entire IANA Language Subtag Registry** and does not check translations on the server.

```java
Locale.LanguageRange.parse("en;q=1.5");
// IllegalArgumentException: weight outside [0,1].

Locale.LanguageRange.parse("en_US");
// IllegalArgumentException: underscore is invalid.
```

BCP 47 and language ranges use hyphens `-`; do not turn the underscore display format of `Locale.toString()` into an HTTP language tag arbitrarily. For trusted data, `Locale.toLanguageTag()` produces normalized BCP 47 formatting.

### 4.3. Constructors and constants

```java
Locale.LanguageRange english = new Locale.LanguageRange("en", 0.7);
Locale.LanguageRange vietnamese = new Locale.LanguageRange("vi");

double maxWeight = Locale.LanguageRange.MAX_WEIGHT; // 1.0.
double minWeight = Locale.LanguageRange.MIN_WEIGHT; // 0.0.
```

Constructors also validate range/weight. Do not expect `new LanguageRange("en",2.0)` to silently clamp to 1.0. Before parsing external input, apply length and item-count limits according to your application's API policy.

### 4.4. Duplicate and equivalent language ranges

`parse` deduplicates ranges according to API rules; adding the same range twice does not count as two votes that sum q. Java also has a mechanism to expand known **equivalent ranges** for certain language codes/aliases. Therefore, for some inputs with old codes/new names, the list may have **more items than the original count**; do not hard-code the size from the number of commas if the input is unconstrained.

Equivalence of language ranges **does not mean** an equivalent translation is guaranteed to exist on the server. You must still match against the actual set of supported tags.

## 5. Filtering: `filterTags` / `filter`

**Filtering** retrieves **all** candidates matching the ranges in the priority list, in priority order. For example, suppose the server supports:

```java
List<String> supported = Arrays.asList(
        "vi-VN", "en-US", "en-GB", "fr-FR", "ja-JP");

List<Locale.LanguageRange> wanted =
        Locale.LanguageRange.parse(
                "en-GB, vi-VN;q=0.9, en;q=0.7, fr;q=0.4");

List<String> matching = Locale.filterTags(wanted, supported);
// [en-GB, vi-VN, en-US, fr-FR].
```

Explanation:
- `en-GB` has q=1.0, so it comes first.
- `vi-VN` with q=0.9 comes next.
- `en` with q=0.7 additionally matches `en-US`; `en-GB` is already present, so it is not repeated.
- `fr` with q=0.4 matches `fr-FR`.
- `ja-JP` has no matching range, so it does not appear.

`Locale.filterTags` returns a `List<String>`, preserving the original casing of the selected candidate tags and removing duplicate results per contract. `Locale.filter` does the equivalent over a `Collection<Locale>` and returns a `List<Locale>`:

```java
List<Locale> supportedLocales = Arrays.asList(
        Locale.forLanguageTag("vi-VN"),
        Locale.forLanguageTag("en-US"),
        Locale.forLanguageTag("en-GB"),
        Locale.forLanguageTag("fr-FR"));

List<Locale> matchingLocales =
        Locale.filter(wanted, supportedLocales);
```

If the UI needs to show multiple compatible options, or the application wants a list of suitable tags, use `filter`. It is **not** a single-language selection.

### 5.1. Case-insensitive matching

`"en-us"` can match `"en-US"`; `filterTags` results can still preserve the casing from the supported tags input. For duplicate tags differing only in case, a collection with unstable iteration order like `HashSet` can make the retained case variant unpredictable. Normalize supported tags from trusted configuration and prefer an ordered `List` if you want deterministic output/tests.

## 6. Lookup: `lookupTag` / `lookup`

**Lookup** selects a single best candidate according to RFC 4647 priority:

```java
String bestTag = Locale.lookupTag(wanted, supported);
// "en-GB".

Locale bestLocale =
        Locale.lookup(wanted, supportedLocales);
// Locale representing "en-GB".
```

`lookupTag` returns `String` and `lookup` returns `Locale`; **both can return `null`** when there is no match. Do not confuse `lookup` with `filter(...).get(0)`: filtering and lookup are two different RFC 4647 algorithms and can produce different results in specificity/script/region scenarios.

### 6.1. Lookup reduces specificity step by step

If the request is `zh-Hant-TW`, the lookup algorithm can look for `zh-Hant-TW` first, then truncated levels such as `zh-Hant` and `zh`, and only then try lower-priority language ranges, per RFC 4647 rules.

Matching is based on **subtag boundaries**, not arbitrary `startsWith("en")` comparisons. `en` does not match every string starting with those two letters; use the API instead of writing a custom prefix algorithm.

### 6.2. Fallback must be explicit

```java
String missing = Locale.lookupTag(
        Locale.LanguageRange.parse("ko-KR"), supported);
// null.

String selected = missing != null ? missing : "en-US";
// Choose app default; assuming en-US is in supported.
```

Do not assume "the user definitely wants English" when lookup fails. The server must define a default **that actually has translations**, fitting the product and HTTP contract. The JVM's `Locale.getDefault()` is not necessarily the desired default and can vary across deployment environments.

### 6.3. The `*` wildcard behaves differently in the two algorithms

`*` is a special range: in **lookup**, it is **ignored**; if only the wildcard is present, the lookup result can be `null`:

```java
String selected = Locale.lookupTag(
        Locale.LanguageRange.parse("*"), supported);
// null.
```

In **filtering**, the wildcard means selecting a broad matching set according to filter rules. Do not treat the wildcard as always meaning "take the first language in supported". Choose an explicit fallback when a single result is needed.


## 7. Basic, extended ranges, and FilteringMode

| Type | Examples | Meaning |
| --- | --- | --- |
| Basic range | `en`, `en-US`, `vi-VN`, `*` | A basic sequence of subtags or a full wildcard |
| Extended range | `zh-*-TW`, `zh-Hant-*`, `*-CH` | Wildcard can appear in intermediate/subtag positions |

Java provides `Locale.FilteringMode`:

- `AUTOSELECT_FILTERING`: default mode; uses basic filtering if the list contains only basic ranges, and selects extended filtering if extended ranges are present.
- `EXTENDED_FILTERING`: always uses extended filtering.
- `IGNORE_EXTENDED_RANGES`: ignores extended ranges in the list.
- `MAP_EXTENDED_RANGES`: maps extended ranges to basic form according to API rules.
- `REJECT_EXTENDED_RANGES`: rejects extended ranges with `IllegalArgumentException`.

Example:

```java
List<String> chineseTags = Arrays.asList(
        "zh-Hant-TW", "zh-TW", "zh-Hans-CN", "en-US");

List<Locale.LanguageRange> requested =
        Locale.LanguageRange.parse("zh-*-TW");

List<String> matches = Locale.filterTags(
        requested, chineseTags,
        Locale.FilteringMode.EXTENDED_FILTERING);
// [zh-Hant-TW, zh-TW].
```

Here, the range ending in `TW` accepts both `zh-Hant-TW` and `zh-TW` under extended filtering. `zh-Hans-CN` does not match. A manual `tag.startsWith("zh-")` check would not fully preserve script/region constraints.

If an endpoint only allows basic ranges:

```java
try {
    Locale.filterTags(
        requested, chineseTags,
        Locale.FilteringMode.REJECT_EXTENDED_RANGES);
    throw new AssertionError("Expected exception");
} catch (IllegalArgumentException expected) {
    // Extended range rejected by policy.
}
```

**Note:** Snippets containing `wanted`, `supported`, `chineseTags`, etc. are standalone learning excerpts in the described context; not all of them are separate compilable files. The `LanguagePriorityDemo.java` program below includes full class and import declarations.

## 8. `q=0`, duplicates, and edge cases

### 8.1. q=0 does not mean "low priority but still acceptable"

```java
List<Locale.LanguageRange> none =
        Locale.LanguageRange.parse("fr;q=0");

List<String> offered = Arrays.asList("fr-FR", "en-US");

List<String> filtered = Locale.filterTags(none, offered);
// [].
```

`q=0` is the minimum weight and the sample filter result does not select `fr-FR`. For HTTP clients, q=0 is typically used to indicate "this language is not acceptable". Do not ignore q=0 if you write matching logic.

### 8.2. A duplicate range is not a new "vote"

`Locale.LanguageRange.parse("fr,fr;q=0.2,en")` should not be counted as two separate French preferences. The API deduplicates ranges according to its parse policy. If the business requires preference histories or specific tie-breaking, store that data model separately.

### 8.3. Empty lists, null input, invalid syntax

`LanguageRange.parse` / `Locale.lookupTag` / `filterTags` have clear exception/return contracts. `parse(null)` leads to `NullPointerException`, while an ill-formed range/weight leads to `IllegalArgumentException`. When no candidate matches, `lookupTag` returns `null` and `filterTags` returns an empty list. Check null/empty headers **before** parsing, then choose a fallback or error response according to the API policy.

Do not call `get(0)` on a filter list without checking for emptiness. Do not use `Locale.forLanguageTag` as a complete validator for all language codes from a header: selecting a `Locale` and parsing/filtering ranges have different contracts.

### 8.4. q does not determine country/timezone

A user might request `en-GB` while in an Asian timezone. `Accept-Language` does not determine currency, residency, local time, or access permissions. Do not use preference headers as a security boundary.

## 9. Custom language equivalents

`Locale.LanguageRange.mapEquivalents` can build a new priority list from an equivalence map according to **application policy**.

```java
Map<String, List<String>> equivalents = new LinkedHashMap<>();
equivalents.put("es", Arrays.asList("es", "es-mx"));

List<Locale.LanguageRange> custom =
        Locale.LanguageRange.mapEquivalents(
                Locale.LanguageRange.parse("es,en;q=0.8"),
                equivalents);
// Ranges in example: es, es-mx, en.
```

The `es → es/es-mx` mapping is a **customization example**, not a mandatory rule for every website. There is also a `parse(String, Map)` overload that applies the mapping during parsing. Do not expand ranges using internal aliases without approval from the product language policy.

**Language equivalents do not automatically create resource bundles.** Expanded ranges must still be matched against the application's set of supported locales; having `es-mx` in the priority list does not make Mexican Spanish translation files appear automatically.

## 10. JVM default Locale does not represent the user request

```java
Locale jvmDefault = Locale.getDefault();
Locale displayDefault =
        Locale.getDefault(Locale.Category.DISPLAY);
Locale formatDefault =
        Locale.getDefault(Locale.Category.FORMAT);
```

These are JVM environment settings, not per-request preferences. **Do not call `Locale.setDefault` on every HTTP request** to switch languages: it is shared state that can affect other threads/requests.

After lookup picks `selectedLocale`, pass it to formatters/resources:
- `DateTimeFormatter.ofLocalizedDate(...).withLocale(selectedLocale)` to display dates.
- `NumberFormat.getNumberInstance(selectedLocale)` to format numbers.
- `ResourceBundle.getBundle(baseName, selectedLocale)` or the app's message bundle system to fetch translated strings.

**`ResourceBundle` has its own fallback mechanism**, which is not driven by `Locale.lookup`. If a translation key is missing in the chosen bundle, the app needs a separate resource/key fallback. A language locale also does not automatically set each user's timezone.

## 11. Selecting a language in HTTP/API production

Suppose a server manages the supported set:
`[vi-VN, en-US, en-GB, fr-FR, ja-JP]`.
A clear selection flow is:

```text
HTTP Accept-Language (untrusted)
    |
    v
Limit header length / range count
    |
    v
Locale.LanguageRange.parse(header)
    |
    v
Locale.lookupTag(priorityList, SUPPORTED_TAGS)
    |
    +-- Match found => use that supported tag
    +-- No match => explicit application fallback
    |
    v
Select resource/formatter and Content-Language response header
```

### 11.1. Negotiation example with fallback

```java
private static final List<String> SUPPORTED =
        Collections.unmodifiableList(Arrays.asList(
                "vi-VN", "en-US", "en-GB", "fr-FR", "ja-JP"));
private static final String DEFAULT_TAG = "en-US";

static String negotiate(String header) {
    if (header == null || header.trim().isEmpty()) {
        return DEFAULT_TAG;
    }
    try {
        List<Locale.LanguageRange> requested =
                Locale.LanguageRange.parse(header);
        String selected = Locale.lookupTag(requested, SUPPORTED);
        return selected == null ? DEFAULT_TAG : selected;
    } catch (IllegalArgumentException malformed) {
        return DEFAULT_TAG;
    }
}
```

The snippet above must be placed inside a class with `import java.util.*;`. It only demonstrates fallback: a strict API may reject invalid input with 400 instead of falling back. **Limit header length and range count before parsing** to avoid oversized requests. In production, `DEFAULT_TAG` must be in supported tags and integrated with the application's profile/URL/header policy.

### 11.2. Operational principles

- **The supported set** must come from configuration that has real translations; do not let a user send an arbitrary header and select a file path/SQL resource directly from raw input.
- **Explicit preference** from user profile/URL can take precedence over the HTTP header, if the product specifies so. Define the precedence order once rather than having each endpoint behave differently.
- **Response metadata** should reflect the language actually selected, optionally using HTTP `Content-Language`. When caching content by language, consider `Vary: Accept-Language` and normalized cache keys; avoid creating separate cache keys for unbounded combinations of header strings.
- **Privacy:** Do not log the entire `Accept-Language` header unnecessarily; preference lists can expose non-essential information.
- **Error handling:** An ill-formed header can return an error or fall back; do not cause unhandled NPEs or 500s. When there is no match, `lookupTag` returns null rather than picking a translation automatically.
- **Test with real supported tags:** Do not only test en/vi if your application has multiple scripts, regions, aliases, or tags with extensions.

## 12. Real-world problems and choosing the right API

| Need | Suitable API/design |
| --- | --- |
| Read `Accept-Language` string | `Locale.LanguageRange.parse` |
| Single best translation only | `Locale.lookup/lookupTag` + fallback |
| List of all compatible languages | `Locale.filter/filterTags` |
| BCP 47 string → Locale | `Locale.forLanguageTag` |
| Locale → BCP 47 string | `Locale.toLanguageTag` |
| Has `zh-*-TW` or `*-CH` | `Locale.filter` with appropriate FilteringMode |
| Allow basic ranges only | `REJECT_EXTENDED_RANGES` (or validation policy) |
| Expand aliases by custom rules | `LanguageRange.mapEquivalents` |
| Load translated resources | ResourceBundle/app resource layer after negotiation |
| Choose timezone/currency/business region | Separate data sources; do not infer from language weight |
| Malformed/unmatched header | Validation and product-defined default |

## 13. Complete Java 8 program

The program below uses **supported tags with a fixed order** for deterministic output. It tests: parsing HTTP prefix; q; filter and lookup; extended filter; reject extended; q=0; wildcard lookup; no match; fallback; custom equivalents; rejecting invalid syntax. It does not depend on an HTTP server or the JVM's default Locale.

**Save as `LanguagePriorityDemo.java`:**


```java
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;

public class LanguagePriorityDemo {
    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static String showRanges(List<Locale.LanguageRange> ranges) {
        return ranges.stream()
                .map(r -> r.getRange() + "=" + r.getWeight())
                .collect(Collectors.joining(", "));
    }

    public static void main(String[] args) {
        String acceptLanguage =
                "Accept-Language: en-GB, vi-VN;q=0.9, en;q=0.7, fr;q=0.4";
        List<Locale.LanguageRange> preferences =
                Locale.LanguageRange.parse(acceptLanguage);
        List<String> supported = Arrays.asList(
                "vi-VN", "en-US", "en-GB", "fr-FR", "ja-JP");
        List<String> filtered = Locale.filterTags(preferences, supported);
        String selectedTag = Locale.lookupTag(preferences, supported);

        List<Locale> availableLocales = supported.stream()
                .map(Locale::forLanguageTag)
                .collect(Collectors.toList());
        Locale filteredLocale = Locale.lookup(
                preferences, availableLocales);

        List<Locale.LanguageRange> sorted = Locale.LanguageRange.parse(
                "fr;q=0.2, vi;q=0.8, en;q=1.0");
        List<String> extendedCandidates = Arrays.asList(
                "zh-Hant-TW", "zh-TW", "zh-Hans-CN", "en-US");
        List<String> extended = Locale.filterTags(
                Locale.LanguageRange.parse("zh-*-TW"),
                extendedCandidates,
                Locale.FilteringMode.EXTENDED_FILTERING);

        boolean rejectedExtended = false;
        try {
            Locale.filterTags(
                    Locale.LanguageRange.parse("zh-*-TW"),
                    extendedCandidates,
                    Locale.FilteringMode.REJECT_EXTENDED_RANGES);
        } catch (IllegalArgumentException expected) {
            rejectedExtended = true;
        }

        List<String> qZero = Locale.filterTags(
                Locale.LanguageRange.parse("fr;q=0"),
                supported);
        String wildcardLookup = Locale.lookupTag(
                Locale.LanguageRange.parse("*"), supported);
        String missing = Locale.lookupTag(
                Locale.LanguageRange.parse("ko-KR"), supported);
        String fallback = missing != null ? missing : "en-US";

        Map<String, List<String>> equivalents = new LinkedHashMap<>();
        equivalents.put("es", Arrays.asList("es", "es-mx"));
        List<Locale.LanguageRange> customized =
                Locale.LanguageRange.mapEquivalents(
                        Locale.LanguageRange.parse("es,en;q=0.8"),
                        equivalents);
        List<String> customTags = customized.stream()
                .map(Locale.LanguageRange::getRange)
                .collect(Collectors.toList());

        boolean invalidWeight = false;
        try {
            Locale.LanguageRange.parse("en;q=1.5");
        } catch (IllegalArgumentException expected) {
            invalidWeight = true;
        }
        boolean invalidUnderscore = false;
        try {
            Locale.LanguageRange.parse("en_US");
        } catch (IllegalArgumentException expected) {
            invalidUnderscore = true;
        }

        System.out.println("Parsed: " + showRanges(preferences));
        System.out.println("Weight of vi-VN: "
                + preferences.get(1).getWeight());
        System.out.println("Filtered tags: " + filtered);
        System.out.println("Lookup tag: " + selectedTag);
        System.out.println("Lookup locale: "
                + filteredLocale.toLanguageTag());
        System.out.println("Sorted weights: " + showRanges(sorted));
        System.out.println("Extended filter: " + extended);
        System.out.println("Reject extended: " + rejectedExtended);
        System.out.println("q=0 filter: " + qZero);
        System.out.println("Wildcard lookup: " + wildcardLookup);
        System.out.println("Missing lookup: " + missing);
        System.out.println("Explicit fallback: " + fallback);
        System.out.println("Custom equivalents: " + customTags);
        System.out.println("Invalid weight rejected: " + invalidWeight);
        System.out.println("Invalid underscore rejected: "
                + invalidUnderscore);

        require(preferences.size() == 4, "Unexpected range count");
        require("en-gb".equals(preferences.get(0).getRange()),
                "Unexpected first preference");
        require(preferences.get(1).getWeight() == 0.9,
                "Unexpected q-value");
        require(filtered.equals(Arrays.asList(
                        "en-GB", "vi-VN", "en-US", "fr-FR")),
                "Unexpected filtering");
        require("en-GB".equals(selectedTag), "Unexpected lookupTag");
        require("en-GB".equals(filteredLocale.toLanguageTag()),
                "Unexpected lookup");
        require(sorted.get(0).getRange().equals("en")
                && sorted.get(1).getRange().equals("vi")
                && sorted.get(2).getRange().equals("fr"),
                "Weight order not descending");
        require(extended.equals(Arrays.asList(
                        "zh-Hant-TW", "zh-TW")),
                "Unexpected extended filtering");
        require(rejectedExtended, "Extended ranges not rejected");
        require(qZero.isEmpty(), "q=0 must not be offered");
        require(wildcardLookup == null && missing == null,
                "Expected no exact lookup");
        require("en-US".equals(fallback), "Wrong fallback");
        require(customTags.equals(Arrays.asList(
                        "es", "es-mx", "en")),
                "Incorrect custom equivalents");
        require(invalidWeight && invalidUnderscore,
                "Invalid input was not rejected");
        System.out.println("Checks passed.");
    }
}
```

Compile with JDK 17+ targeting Java 8, or use a JDK 8 compiler:

```bash
javac --release 8 LanguagePriorityDemo.java
java LanguagePriorityDemo
```

**Stdout run and verified on OpenJDK 24:**


```text
Parsed: en-gb=1.0, vi-vn=0.9, en=0.7, fr=0.4
Weight of vi-VN: 0.9
Filtered tags: [en-GB, vi-VN, en-US, fr-FR]
Lookup tag: en-GB
Lookup locale: en-GB
Sorted weights: en=1.0, vi=0.8, fr=0.2
Extended filter: [zh-Hant-TW, zh-TW]
Reject extended: true
q=0 filter: []
Wildcard lookup: null
Missing lookup: null
Explicit fallback: en-US
Custom equivalents: [es, es-mx, en]
Invalid weight rejected: true
Invalid underscore rejected: true
Checks passed.
```

### 13.1. Explaining stdout

- `Parsed` shows the order of ranges and q after parsing; `getRange()` normalizes to lowercase. `vi-vn` has q=0.9, and `en-gb` has q=1.0 because none was declared.
- `Filtered tags` returns four tags in the attempted priority order, where `en-US` matches the generic `en` range; `ja-JP` does not match.
- `Lookup tag` and `Lookup locale` both choose `en-GB`, because it matches the range with the highest q.
- `Sorted weights` proves `parse` sorts by descending q even when the original string lists `fr` first.
- `Extended filter` selects `zh-Hant-TW` and `zh-TW`. `REJECT_EXTENDED_RANGES` throws `IllegalArgumentException`, which the program verifies.
- `q=0 filter` is empty; `Wildcard lookup` and `Missing lookup` are null. `Explicit fallback` selects `en-US` per the assumed application rule.
- `Custom equivalents` shows the list after applying the application mapping `es -> [es,es-mx]`.
- Both `en;q=1.5` and `en_US` are rejected as invalid. `Checks passed` is printed only when all conditions are confirmed via an explicit `AssertionError`, without needing the `-ea` flag.

This does not rely on the host machine's locale/timezone/date-time settings; supported tags and inputs are fixed. Some codes have default aliases in the runtime that can expand the range list, but the example uses stable codes and checks those exact chosen cases.

## 14. Common mistakes

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Treating `Locale` and `LanguageRange` as the same | Locale is a localization object; Range is a weighted pattern | Use the right API |
| Using `Locale.forLanguageTag` to parse an entire Accept-Language header | The header contains multiple ranges and `;q=` | `LanguageRange.parse` |
| Taking the first header item and ignoring q | Priority can differ from position | Use the parsed priority list |
| Treating `q=0` as still acceptable | Contradicts minimum preference semantics | Respect q=0 |
| Splitting `toString()` manually to get q | Display format is not a protocol | `getRange/getWeight` |
| Manual `startsWith("en")` matching | Does not handle subtag boundaries and RFC 4647 properly | `filter/lookup` |
| Calling `filter().get(0)` without empty check | Can throw `IndexOutOfBoundsException` | Check emptiness or use `lookup` |
| Treating filtering and lookup as identical | One returns many, the other picks best by a different algorithm | Pick API by need |
| Thinking `lookupTag("*",...)` picks the first item | Lookup ignores wildcard | Explicit fallback |
| Confusing `en_US` with a BCP 47 range | Underscore is not a valid separator | Use `en-US` |
| Not handling extended ranges | May match wrong script/region | Choose `FilteringMode` |
| Thinking alias mapping creates new translations | Only changes the priority list | Manage supported resources separately |
| Using JVM default locale to represent the user | Server global is not the request locale | Pass selected locale explicitly |
| Calling `Locale.setDefault` per request | Races and JVM-wide side effects | Do not mutate global state |
| Using Accept-Language for permissions/pricing | Untrusted header; not a legal region | Separate permission/pricing policies |
| Caching by raw header without limits | Too many key variants | Key by selected tag/canonical policy |
| Trusting HTTP input without limits | Long headers, many ranges, parse errors | Validation and input limits |
| Assuming matched locale guarantees all resource keys exist | Matching does not load translations | Separate resource fallback |

## 15. Exercises with answers

**1.** What does `new Locale.LanguageRange("en",0.8)` represent? — An English range with weight 0.8; it does not automatically choose `en-US` or `en-GB`.

**2.** In `"vi-VN,en;q=0.6"`, what is the q of `vi-VN`? — 1.0 by default.

**3.** For `"fr;q=0.2, vi;q=0.8, en;q=1"`, which range does `parse` prioritize? — `en`, then `vi`, then `fr`.

**4.** How do `filterTags` and `lookupTag` differ? — Filter returns multiple matching tags; lookup returns only one best tag or null.

**5.** What does `Locale.filterTags(parse("en"),["vi-VN","en-US","en-GB"])` return? — `[en-US,en-GB]` for the candidates in the given order.

**6.** Why can `lookupTag(parse("*"),tags)` return null? — Wildcards are ignored in lookup; an explicit fallback is required.

**7.** Is `Locale.LanguageRange.parse("en_US")` valid? — No, use `en-US`.

**8.** What kind of range is `zh-*-TW`? — Extended; use `EXTENDED_FILTERING` if you want matching of that kind.

**9.** Should `q=0` be used as a low-priority range selected as a last resort? — No; treat the language as excluded and fall back according to your own policy.

**10.** If lookup has no match, should you use `Locale.getDefault()`? — Only if the product **deliberately** chooses it; usually you should use an explicit supported default tag.

**11.** Can you call `Locale.setDefault(selected)` to serve each HTTP request? — No, because changing the default is JVM-wide and affects other requests.

**12.** If the server selects `vi-VN` but a translation key is missing, what handles it? — The resource/bundle layer and key fallback; `LanguageRange`/`lookup` does not load resources.

**13.** Can `q=0.9` be treated as proof that the user lives in Vietnam? — No. It is only a preference weight.

**14.** If you want to apply aliases according to product rules, which API is used? — `Locale.LanguageRange.mapEquivalents` or `parse(String,Map)`, after reviewing policy.

## 16. Suggested QA matrix for production

| Input header | Supported | What to verify |
| --- | --- | --- |
| `vi-VN,en-US;q=0.8` | `vi-VN,en-US` | Selects `vi-VN` |
| `en-GB,en;q=0.8` | `en-US,en-GB` | Selects `en-GB` |
| `en;q=0.8,fr;q=0.5` | `en-US,fr-FR` | Selects `en-US` |
| `ko-KR` | `vi-VN,en-US` | Lookup null, explicit fallback |
| `*` | `en-US,vi-VN` | Lookup null per wildcard rule |
| `fr;q=0` | `fr-FR,en-US` | Does not select `fr-FR` due to q0 |
| `zh-*-TW` | `zh-Hant-TW,zh-Hans-CN` | Extended mode picks TW properly |
| `en;q=1.5` | Any | Parse throws `IllegalArgumentException` |
| `en_US` | Any | Parse throws `IllegalArgumentException` |
| Extremely long header | Any | Limit input before parsing |
| Missing header | Any | Uses supported default |
| Profile preference differs from header | Any | Priority order follows product policy |

In addition to unit tests, integration tests are needed to ensure that **after negotiation, the right message bundle is actually selected, numbers/dates are formatted with the selected locale, and resource fallback works**. Do not treat `lookup` unit tests as a substitute for full i18n testing.

## 17. Still-applicable official references

- [Oracle Java SE 27 — Locale.LanguageRange](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.LanguageRange.html): basic/extended syntax, q, parse, getters, alias mapping.
- [Oracle Java SE 27 — Locale](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html): RFC 4647 filtering/lookup, return types, matching, and wildcard.
- [Oracle Java SE 27 — Locale.FilteringMode](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.FilteringMode.html): AUTOSELECT, EXTENDED, IGNORE, MAP, REJECT.
- [Oracle Java SE 8 — Locale.LanguageRange](https://docs.oracle.com/javase/8/docs/api/java/util/Locale.LanguageRange.html): reference for API available since Java 8.
- [RFC 4647 — Matching of Language Tags](https://www.rfc-editor.org/rfc/rfc4647): rules for language ranges, filtering, and lookup.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): semantics of the `Accept-Language` header in modern HTTP.

**Summary:** `Locale.LanguageRange` describes **a desired language and its `q` weight**; `parse` builds a priority list, `filter/filterTags` returns all matching candidates, and `lookup/lookupTag` selects a single best candidate. Always match against **real supported languages**, handle `null` and q0/wildcards per contract, define an explicit fallback, and do not confuse language with authorization, timezone, or resource loading.
