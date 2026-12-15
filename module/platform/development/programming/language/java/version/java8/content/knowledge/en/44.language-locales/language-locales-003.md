# Locale — Matching a Set of Languages or a Single Best-Match Language (Java 8+)

**Parent topic:** Languages and locales. **Problem statement:** Distinguish the two *language matching* mechanisms of `java.util.Locale` in Java 8+: **filtering** to find **the set of all matching locales/language tags**, and **lookup** to find **one best-matching locale/language tag** according to the user's priority list. Master `Locale.LanguageRange`, `q` weights, `Locale.filter`, `filterTags`, `lookup`, `lookupTag`, `Locale.FilteringMode`, wildcard `*`, BCP 47 language tags, and RFC 4647 rules. Know when application fallback is required, because "best match per RFC 4647" is neither a linguistic distance algorithm nor `ResourceBundle` fallback.

**Version:** The locale matching methods and `Locale.LanguageRange` have existed since **Java 8**; all remain supported in current Java. Complete runnable examples use **JDK 17+** with no external libraries. Only still-applicable APIs and knowledge are presented, without obsolete legacy localization techniques.

> **Quick reference:** `Locale.filter(priorityList, availableLocales)` returns **`List<Locale>`**, and `Locale.filterTags(priorityList, availableTags)` returns **`List<String>`**. They can return **multiple options** or an empty list. `Locale.lookup(priorityList, availableLocales)` returns **one `Locale` or `null`**, and `Locale.lookupTag(priorityList, availableTags)` returns **one `String` or `null`**. Filtering and lookup are **not interchangeable**: a request for `en` can filter out both `en-US` and `en-GB`, whereas lookup against only those tags can return `null` if **no exact `en` tag** exists in the offered set.

## 1. When does an application need language "matching"?

Suppose a service has UI translations for the following language tags:

```text
vi-VN, vi, en-US, en-GB, fr-FR, ja-JP
```

The user or browser sends a preferred order:

```text
fr-CA, en-GB;q=0.9, vi;q=0.8, en;q=0.5
```

The application may be asking one of two different questions:

1. **"Which translations match these preferences?"** For example, letting the user pick from a list, offering multiple options in a language selector, or building a list of available choices. That is **filtering**.
2. **"Which single best translation should be used to serve the response?"** For example, deciding the language of a notification or document. That is **lookup**, which may require a business fallback if Java returns null.

In this example, Java's actual results are:
- `filter`: `en-GB`, `vi-VN`, `vi`, `en-US`.
- `lookup`: `en-GB`.

Why is `fr-FR` not included? Preference `fr-CA` is **not** automatically synonymous with `fr-FR`. If the product wants "French of any region", the client must provide range `fr` or the application must add an explicit **fallback policy**. Do not implicitly collapse regional choices into the same locale just because two locales share the `fr` language subtag.

### 1.1. Four terms to distinguish

| Term | Meaning | Example |
| --- | --- | --- |
| **Language tag** | Language identifier string per BCP 47 | `vi-VN`, `zh-Hant-TW` |
| **Locale** | Java object containing language, script, region, variant/extensions… | `Locale.forLanguageTag("vi-VN")` |
| **Language range** | User-supplied preference pattern for matching one or more tags | `vi`, `en-US`, `zh-*-TW`, `*` |
| **Language Priority List** | List of `Locale.LanguageRange` sorted by priority/weight | `Locale.LanguageRange.parse("vi,en;q=0.5")` |

**A language range is not always a valid language tag for constructing a concrete locale.** Ranges like `*` or `zh-*-TW` are matching patterns, not actual translations. Do not pass them to `Locale.forLanguageTag` assuming you have a displayable application locale.

### 1.2. Related standards

- **BCP 47 / RFC 5646:** Grammar and language/script/region/variant/extension components of a language tag.
- **RFC 4647:** Language tag matching mechanisms: *filtering* and *lookup*.
- **HTTP Accept-Language:** A source of browser priority lists, typically with `q` weights. Check actual HTTP policies and impose limits on external input rather than trusting every client string as valid.

Java `Locale` provides RFC 4647 matching tools. It **does not** guarantee the application has resource files, accurate translations, legal policy compliance, or the "culturally closest" translation.

## 2. `Locale.LanguageRange`: Representing user preferences

A range provides:
- `getRange()`: normalized range name for matching, e.g., `en-us`, `vi`, `*`.
- `getWeight()`: `double` weight in the range **0.0..1.0**.
- `MAX_WEIGHT` is `1.0`; `MIN_WEIGHT` is `0.0`.
- `new Locale.LanguageRange(range)`: creates a range with the default weight.
- `new Locale.LanguageRange(range, weight)`: creates a weighted range.
- `Locale.LanguageRange.parse(String)`: parses a comma-separated list and sorts by priority.

```java
List<Locale.LanguageRange> ranges =
        Locale.LanguageRange.parse(
                "vi-VN,en-US;q=0.8,en;q=0.5");
```

This is an **in-method snippet**; import `java.util.List` and `java.util.Locale`.

In a weighted string:
- Omitting `q` → default weight `1.0`.
- `q=0.8` has lower priority than `q=1.0`.
- `q=0.0` states that the language is **not acceptable** in matching.
- Out-of-range `q` or syntactically invalid ranges can make `parse` throw `IllegalArgumentException`; `null` causes `NullPointerException`.

### 2.1. The list is sorted by weight, not merely by position in the header

Example:

```text
en-US;q=0.4, vi-VN, fr;q=0.7
```

Processing order is:
1. `vi-VN` — weight `1.0`.
2. `fr` — weight `0.7`.
3. `en-US` — weight `0.4`.

`Locale.LanguageRange.parse` sorts the list from highest to lowest priority. Do not read `ranges.get(0)` and conclude it is definitely the best language **supported by the server**; it is only the first **preference range**, which might not match any tag at all.

### 2.2. Why not parse manually with split(",") and split(";q=")?

Manual string splitting easily misses:
- Whitespace in the list.
- Invalid or out-of-range `[0,1]` weights.
- Duplicate ranges.
- Default weights.
- Case-insensitive matching.
- Equivalent language ranges from the IANA Language Subtag Registry.
- Extended language ranges containing `*` in subtags.

`LanguageRange.parse` handles syntax per Java's contract and can automatically add known equivalent ranges from the registry. However, it **only checks range syntax**; it does not replace IANA registry verification, HTTP header/input limits, authorization, or overall business rules.

### 2.3. The priority list may contain more elements than input ranges

JavaDoc notes that the parser may append equivalent language ranges based on registry data. Some language/region codes have aliases or newer preferred forms. Therefore, do not always assert:

```java
ranges.size() == header.split(",").length
```

This is a **counterexample** if you assume exact count preservation: the parser can add equivalents. If business logic needs to record "exactly how many ranges the client sent", store the bounded raw/parsed representation separately rather than inferring from list size after parser expansion.

Legacy codes like `iw` for Hebrew may be mapped/expanded by Java to equivalent `he`; this **explains compatibility**, not a recommendation to use legacy codes for new data. Always prefer current language tags when configuring resources.

## 3. Filtering: Returning a set of matching locales

Corresponding APIs:

```java
List<Locale> matches =
        Locale.filter(priorityList, availableLocales);

List<String> tagMatches =
        Locale.filterTags(priorityList, availableTags);
```

These are **in-method usage signatures**; variables `priorityList`, `availableLocales`, and `availableTags` must already be declared with matching types.

Characteristics:
1. Returns **a list** — may contain multiple elements, one element, or be empty.
2. Results are **ordered by priority/weight** in the priority list.
3. Returns only locales/tags **present in the offered set**; Java does not synthesize new translations.
4. Matching is **case-insensitive** on language tags.
5. Duplicate matching results are removed per contract; `filterTags` preserves the casing of the selected tag from the source collection.
6. If multiple candidates tie at the same priority level, **input collection order can affect appearance**; use an ordered `List` instead of `HashSet` when output/UX requires determinism.
7. If there is no match, returns an **empty list** — never null for the list itself.

### 3.1. How does basic filtering interpret range `en`?

With language range `en` and tags:

```text
en-US
en-GB
fr-FR
```

`Locale.filterTags(parse("en"), tags)` returns:

```text
[en-US, en-GB]
```

In **basic filtering**, `en` acts as a language prefix on a **subtag boundary**. It can match exact `en`, `en-US`, `en-GB`, `en-Latn-US`… but does not match `eng` just because both start with the letters "en". Matching respects the `-` subtag structure rather than arbitrary `String.startsWith`.

### 3.2. Filtering is not "all locales sharing the same language" in a general sense

Range `fr-CA` does not basic-filter-match `fr-FR` or `fr` because it specifies region CA. If broader matching is desired, include `fr` in the priority list; if you want fallback via an application-specific region/script map, configure it explicitly.

A range `zh-Hant` can filter `zh-Hant-TW` and `zh-Hant-HK`, but does not assume `zh-CN` shares the same writing system, because scripts differ or tags do not describe the same information. Script/region data defines a locale, not arbitrary suffixes to strip without checking requirements.

### 3.3. Filtering yields candidates, not necessarily the desired UX display order

An application might want to show native names `Locale.getDisplayName(locale)`, sort alphabetically, group by region, or place the user's language at the top. The filtering list ordered by **priority list** is matching data. If you re-sort for display, keep separate:
- **Selection priority** order.
- **UX display** order.

Do not sort matches alphabetically and then accidentally pick the first element as the "highest priority" language after altering the filter order.

## 4. Java 17+ runnable: Filtering by priority list

Create **`LocaleFilteringDemo.java`**:

```java
import java.util.List;
import java.util.Locale;

public class LocaleFilteringDemo {
    public static void main(String[] args) {
        List<Locale> available = List.of(
                Locale.forLanguageTag("vi-VN"),
                Locale.forLanguageTag("vi"),
                Locale.forLanguageTag("en-US"),
                Locale.forLanguageTag("en-GB"),
                Locale.forLanguageTag("fr-FR"),
                Locale.forLanguageTag("ja-JP"));

        List<Locale.LanguageRange> preferences =
                Locale.LanguageRange.parse(
                        "fr-CA, en-GB;q=0.9, vi;q=0.8, en;q=0.5");

        List<Locale> matches =
                Locale.filter(preferences, available);

        List<String> tags = available.stream()
                .map(Locale::toLanguageTag)
                .toList();

        System.out.println("Offered: " + tags);
        System.out.println("Filtered: "
                + matches.stream()
                        .map(Locale::toLanguageTag)
                        .toList());
        System.out.println("Filtered tags: "
                + Locale.filterTags(preferences, tags));

        Locale best = Locale.lookup(preferences, available);
        System.out.println("Lookup: "
                + (best == null
                        ? "<no match>"
                        : best.toLanguageTag()));

        String bestTag =
                Locale.lookupTag(preferences, tags);
        System.out.println("Lookup tag: " + bestTag);
    }
}
```

Run:

```bash
javac --release 17 LocaleFilteringDemo.java
java LocaleFilteringDemo
```

**Stdout:**

```text
Offered: [vi-VN, vi, en-US, en-GB, fr-FR, ja-JP]
Filtered: [en-GB, vi-VN, vi, en-US]
Filtered tags: [en-GB, vi-VN, vi, en-US]
Lookup: en-GB
Lookup tag: en-GB
```

**Explanation:**

1. `fr-CA` has weight 1.0 but does not match `fr-FR` due to different regions; French is not forced to France-French by default.
2. `en-GB` has weight 0.9 and matches exactly, so it appears first and is chosen by lookup.
3. `vi` has weight 0.8 and basic-filter-matches both `vi-VN` and `vi`, preserving their order from the input list.
4. `en` at weight 0.5 matches `en-US`; `en-GB` was already returned by a higher-priority range, so it is not duplicated.
5. `ja-JP` matches no range and is excluded.
6. `filterTags` returns **String tags** rather than `Locale` objects; both representations match identically here because the tags were generated from those exact Locales.
7. No need to call `Locale.setDefault`; the algorithm uses the explicit supported list.

`Stream.toList()` in the example was added in Java 16, suitable for JDK 17+. When writing code targeting **Java 8**, replace `.toList()` with `.collect(Collectors.toList())` and `List.of(...)` with `Arrays.asList(...)`.

## 5. Lookup: Only one "best match" choice per RFC 4647

API:

```java
Locale bestLocale =
        Locale.lookup(priorityList, availableLocales);

String bestTag =
        Locale.lookupTag(priorityList, availableTags);
```

Unlike filtering:
- Returns **one** result or `null` if there is no match.
- Based on range **priority/weight**.
- Searches from **more specific to less specific**.
- Each step strips the trailing subtag of the range when no matching tag exists, per RFC 4647 rules.
- Full wildcard `*` **is ignored** in lookup.
- It is not a linguistic algorithm measuring "distance" between regions or scripts.

### 5.1. Step-by-step range truncation rule

For example, preference `zh-Hant-TW`:

```text
zh-Hant-TW  ->  zh-Hant  ->  zh
```

Java tries levels from specific to general according to the lookup algorithm. If `available` contains `zh-Hant`, the result can be `zh-Hant`; if only `zh-Hant-TW` exists, it picks that tag. If only `zh-Hant-HK` exists, lookup does **not** jump from `zh-Hant-TW` to `zh-Hant-HK` just because they share a script; lookup looks for exact tags along the defined truncation steps.

Example `fr-CA`:
- Tries `fr-CA`.
- If absent, tries `fr`.
- Does not automatically try `fr-FR`.

Hence, if `offered` only contains `fr-FR`, the lookup result for `fr-CA` can be **`null`**. If `offered` contains `fr` and `fr-FR`, lookup can return `fr` because that is the exact tag found at the truncated step.

### 5.2. Lookup is not equivalent to basic filtering

Scenario:

```text
Preference range: en
Offered tags:     en-US, en-GB, fr-FR

Filtering -> [en-US, en-GB]
Lookup    -> null
```

Because basic filtering treats `en` as a prefix accepting longer tags, whereas lookup looks for exact tag `en` in the available set when the range is already `en`, without appending US/GB. This is a central distinction of this lesson.

**Do not write `Locale.lookup(parse("en"), supported)` expecting `en-US` to be selected if the server only stores resource `en-US`.** If you want the first element from the matching set under **filtering**, call `Locale.filterTags(...).get(0)` **after checking for non-emptiness**; however, that is a **different policy from lookup** and should be named clearly.

### 5.3. Lookup does not replace a fallback decision

If there is no match:
- `Locale.lookup` returns **null**.
- `Locale.lookupTag` returns **null**.

The application must define a fallback—for example `en-US` if only English and Vietnamese resources exist, or the locale configured in the user's profile. Do not default to `Locale.getDefault()` when requests are served by a multilingual server, because the JVM default can depend on host environment or process configuration.

## 6. Java 17+ runnable: Difference between filter and lookup

Create **`LocaleLookupDemo.java`**:

```java
import java.util.List;
import java.util.Locale;

public class LocaleLookupDemo {
    public static void main(String[] args) {
        List<String> english =
                List.of("en-US", "en-GB", "fr-FR");

        List<Locale.LanguageRange> en =
                Locale.LanguageRange.parse("en");

        System.out.println("Filter en: "
                + Locale.filterTags(en, english));
        System.out.println("Lookup en: "
                + Locale.lookupTag(en, english));

        List<Locale.LanguageRange> frenchCanada =
                Locale.LanguageRange.parse("fr-CA");

        System.out.println("Lookup fr-CA with fr-FR: "
                + Locale.lookupTag(
                        frenchCanada, List.of("fr-FR")));
        System.out.println("Filter fr with fr-FR: "
                + Locale.filterTags(
                        Locale.LanguageRange.parse("fr"),
                        List.of("fr-FR")));
        System.out.println("Lookup fr-CA with fr: "
                + Locale.lookupTag(
                        frenchCanada,
                        List.of("fr", "fr-FR")));

        List<Locale.LanguageRange> chinese =
                Locale.LanguageRange.parse("zh-Hant-TW");

        System.out.println("Lookup zh-Hant-TW: "
                + Locale.lookupTag(
                        chinese,
                        List.of("zh-Hant", "zh", "en-US")));

        System.out.println("Wildcard filter: "
                + Locale.filterTags(
                        Locale.LanguageRange.parse("*"),
                        List.of("en-US", "vi-VN")));
        System.out.println("Wildcard lookup: "
                + Locale.lookupTag(
                        Locale.LanguageRange.parse("*"),
                        List.of("en-US", "vi-VN")));
    }
}
```

Run:

```bash
javac --release 17 LocaleLookupDemo.java
java LocaleLookupDemo
```

**Stdout:**

```text
Filter en: [en-US, en-GB]
Lookup en: null
Lookup fr-CA with fr-FR: null
Filter fr with fr-FR: [fr-FR]
Lookup fr-CA with fr: fr
Lookup zh-Hant-TW: zh-Hant
Wildcard filter: [en-US, vi-VN]
Wildcard lookup: null
```

**Reading the output:**

- `lookup en: null` is not a Java bug; it follows the lookup contract when `offered` does not contain tag `en`.
- `lookup fr-CA with fr-FR: null` demonstrates **no automatic cross-region fallback**.
- `lookup fr-CA with fr: fr` because the range can truncate to `fr`.
- `lookup zh-Hant-TW: zh-Hant` because `offered` contains `zh-Hant`, a valid truncation step.
- Wildcard `*` can match all tags in filtering, but is ignored in lookup, returning **null**.
- The order of `offered` in the example is fixed with `List.of` so filtering results do not depend on `Set` iteration order.

## 7. `q` weights, priority lists, and how tags are ordered

Weights indicate user acceptance/preference level:
- `q=1.0`: highest level; default when `q` is omitted.
- `q=0.7`: lower level.
- `q=0.0`: range is **not acceptable**.
- Equal-weight ranges may depend on input order rules; do not invent a "natural" algorithm on tag names.

### 7.1. Results by weight

Header:

```text
en-US;q=0.4, vi-VN, fr;q=0.7
```

Server supports:

```text
fr-FR, vi-VN, en-US, ja-JP
```

Result:
- Priority list is sorted to `vi-VN` (1.0), `fr` (0.7), `en-US` (0.4).
- Filtering: `[vi-VN, fr-FR, en-US]`.
- Lookup: `vi-VN`.

### 7.2. `q=0` is not admitted merely for being a syntactic match

A header:

```text
fr-CA;q=0, en-US;q=0.8
```

states that `fr-CA` is unacceptable. Java matching here picks `en-US` if supported offers it.

When the header also includes a wildcard, a tag belonging to an explicitly excluded range should not slip through the wildcard in Java's matching mechanism. Verified example:

```text
en;q=0, *;q=0.5
```

With offered `en-US`, `en-GB`, `fr-FR`, `Locale.filterTags` returns only `[fr-FR]`.

**Fallback policy note:** If the application falls back to `en-US` after `filter/lookup` returns no match, the application may have **overridden the client's `q=0` rejection**. Fallback is a product/protocol decision, not a guarantee that Java enforces user acceptability once you choose a value outside the algorithm. For HTTP content-negotiated responses, define a clear policy when no acceptable representation exists.

### 7.3. Parse can automatically add equivalents

A language range may be expanded by the parser into multiple equivalent ranges. Thus, do not hard-code the count or names of parsed items for all aliases across all IANA data versions, unless your example picks tags without generated aliases or your tests are pinned to a specific JDK.

Applications should not re-sort the priority list alphabetically after parsing, as that destroys the user-sent weights.

## 8. Java 17+ runnable: Parse, weights, and q=0

Create **`WeightedLanguageMatchingDemo.java`**:

```java
import java.util.List;
import java.util.Locale;

public class WeightedLanguageMatchingDemo {
    public static void main(String[] args) {
        List<Locale.LanguageRange> preferences =
                Locale.LanguageRange.parse(
                        "en-US;q=0.4, vi-VN, fr;q=0.7");

        System.out.println("Priorities:");
        for (Locale.LanguageRange range : preferences) {
            System.out.println("  " + range.getRange()
                    + " = " + range.getWeight());
        }

        List<String> offered = List.of(
                "fr-FR", "vi-VN", "en-US", "ja-JP");

        System.out.println("Filter weighted: "
                + Locale.filterTags(preferences, offered));
        System.out.println("Lookup weighted: "
                + Locale.lookupTag(preferences, offered));

        List<Locale.LanguageRange> excludes =
                Locale.LanguageRange.parse(
                        "fr-CA;q=0, en-US;q=0.8");

        System.out.println("q=0 filter: "
                + Locale.filterTags(
                        excludes, List.of("fr-CA", "en-US")));
        System.out.println("q=0 lookup: "
                + Locale.lookupTag(
                        excludes, List.of("fr-CA", "en-US")));

        List<Locale.LanguageRange> header =
                Locale.LanguageRange.parse(
                        "Accept-Language: vi-VN, en;q=0.5");

        System.out.println("Header filter: "
                + Locale.filterTags(
                        header,
                        List.of("en-GB", "vi-VN", "en-US")));
    }
}
```

Run:

```bash
javac --release 17 WeightedLanguageMatchingDemo.java
java WeightedLanguageMatchingDemo
```

**Stdout:**

```text
Priorities:
  vi-vn = 1.0
  fr = 0.7
  en-us = 0.4
Filter weighted: [vi-VN, fr-FR, en-US]
Lookup weighted: vi-VN
q=0 filter: [en-US]
q=0 lookup: en-US
Header filter: [vi-VN, en-GB, en-US]
```

**Note:** `LanguageRange.parse` accepts both plain list form `"vi-VN,en;q=0.5"` and `"Accept-Language: ..."` prefixed form per JavaDoc. If an HTTP framework already provides only the header value (excluding the header name), pass that value; do not reconstruct strings or parse multiple times unnecessarily.

## 9. Wildcards and extended language ranges

There are two basic forms of ranges:

1. **Basic language range:** e.g., `vi`, `en-US`, `fr-CA`, or the full wildcard `*`.
2. **Extended language range:** has `*` at a subtag position, e.g., `zh-*-TW`, `es-*`, or `*-CH`.

Extended ranges allow more flexible matching than a simple prefix. For example, `zh-*-TW` can match `zh-Hant-TW`, despite the `Hant` subtag in the middle.

**Do not treat `*` like an arbitrary regular expression** or SQL `LIKE`. It is RFC 4647 range syntax with specific rules on subtag positions, order, and matching; when exact behavior is required, use the API and test suite instead of writing custom regexes.

### 9.1. `Locale.FilteringMode`

Main options:

| Mode | Effect |
| --- | --- |
| `AUTOSELECT_FILTERING` | Default; Java chooses basic or extended filtering depending on the range list |
| `EXTENDED_FILTERING` | Applies the extended filtering mechanism |
| `IGNORE_EXTENDED_RANGES` | Ignores extended ranges; uses the remaining basic ranges |
| `MAP_EXTENDED_RANGES` | Converts extended ranges to basic form per JDK/RFC mapping rules before filtering |
| `REJECT_EXTENDED_RANGES` | Throws `IllegalArgumentException` when an extended range is encountered |

If the `Locale.filter`/`filterTags` overload does **not** take a `FilteringMode`, its behavior is equivalent to `AUTOSELECT_FILTERING`.

### 9.2. Do not equate `IGNORE` with `MAP`

An extended range can be:
- Dropped completely when using `IGNORE_EXTENDED_RANGES`.
- Transformed into another basic pattern when using `MAP_EXTENDED_RANGES`.

The two approaches might coincidentally return the same result on **one set of tags**, but that does not mean their semantics are identical. When an application wants to reject unsupported wildcard patterns, pick `REJECT_EXTENDED_RANGES` and handle the exception at the input boundary instead of silently dropping user preferences.

### 9.3. Why can extended filtering differ from basic filtering?

With `zh-*-TW` and offered `zh-Hant-TW`, the wildcard allows the `Hant` subtag in between. A basic range without that structure does not express the same meaning. Do not blindly rewrite all extended ranges to `zh`; that could widen matches to Simplified Chinese resources unsuitable for a Traditional Chinese preference.

## 10. Java 17+ runnable: Comparing FilteringModes

Create **`ExtendedLanguageRangeDemo.java`**:

```java
import java.util.List;
import java.util.Locale;

public class ExtendedLanguageRangeDemo {
    public static void main(String[] args) {
        List<String> offered = List.of(
                "zh-Hans-CN",
                "zh-Hant-TW",
                "zh-Hant-HK",
                "zh-CN",
                "en-US",
                "en-GB",
                "de-CH",
                "fr-FR");

        List<Locale.LanguageRange> preferences =
                Locale.LanguageRange.parse(
                        "zh-*-TW, en;q=0.5");

        System.out.println("AUTO: "
                + Locale.filterTags(preferences, offered));
        System.out.println("EXTENDED: "
                + Locale.filterTags(
                        preferences,
                        offered,
                        Locale.FilteringMode.EXTENDED_FILTERING));
        System.out.println("IGNORE: "
                + Locale.filterTags(
                        preferences,
                        offered,
                        Locale.FilteringMode.IGNORE_EXTENDED_RANGES));
        System.out.println("MAP: "
                + Locale.filterTags(
                        preferences,
                        offered,
                        Locale.FilteringMode.MAP_EXTENDED_RANGES));

        try {
            Locale.filterTags(
                    preferences,
                    offered,
                    Locale.FilteringMode.REJECT_EXTENDED_RANGES);
            System.out.println("REJECT: no exception");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "REJECT: IllegalArgumentException");
        }
    }
}
```

Run:

```bash
javac --release 17 ExtendedLanguageRangeDemo.java
java ExtendedLanguageRangeDemo
```

**Stdout:**

```text
AUTO: [zh-Hant-TW, en-US, en-GB]
EXTENDED: [zh-Hant-TW, en-US, en-GB]
IGNORE: [en-US, en-GB]
MAP: [en-US, en-GB]
REJECT: IllegalArgumentException
```

**Interpretation:**

- `AUTO` selects extended filtering because `zh-*-TW` is present, thus matching `zh-Hant-TW`.
- `EXTENDED` yields the same result in this example.
- `IGNORE` drops the extended preference, leaving only `en` with weight 0.5.
- `MAP` converts the range; for **this specific offered set**, the result is also only English.
- `REJECT` refuses the extended range via a controlled exception rather than silently accepting an unwanted tag.
- Do not infer from a single test that `MAP` and `IGNORE` are **always equivalent**.

## 11. Choosing between `Locale.filter` and `filterTags`

Both APIs have similar matching semantics, but different input/output types:

| Goal | API |
| --- | --- |
| Already have `Locale` objects in the application | `Locale.filter(List<LanguageRange>, Collection<Locale>)` |
| Have BCP 47 strings used as resource, file, or database keys | `Locale.filterTags(List<LanguageRange>, Collection<String>)` |
| Select a single `Locale` | `Locale.lookup(...)` |
| Select a single key/tag from the source list | `Locale.lookupTag(...)` |

### 11.1. Why preserve the original tag?

If application resources are indexed by String `"en-GB"`, converting through `Locale.forLanguageTag` and then `toLanguageTag` may canonicalize spelling or aliases differently. `filterTags` returns **one of the supplied tag strings**, preserving casing per JavaDoc, making it usable directly as a resource key when the tag catalog is valid.

If the application wants to normalize tags before storage, canonicalize **intentionally at ingest time** and maintain an accurate mapping to resource IDs. Do not arbitrarily convert `en-GB` to `en-gb` and use it as a filename on case-sensitive filesystems.

### 11.2. Distinguishing case-insensitive matching from String comparison

`Locale.filterTags` matches languages **case-insensitively**. However, Java `String.equals` is **case-sensitive**. `"en-us".equals("EN-US")` returns false, whereas RFC 4647 matching treats both tags as identical in classification semantics. If resources store keys verbatim, do not use manual String comparisons as a replacement for the matching algorithm.

The `filterTags` JavaDoc also notes that if the offered collection contains duplicate tags differing only in case, the result retains **the first encountered version**. If `offered` is a `HashSet` without deterministic iteration order, the returned casing can vary. Use an ordered `List` or normalize with a clear policy.

### 11.3. Do not use `Locale.getAvailableLocales()` as the actual translation catalog

`Locale.getAvailableLocales()` returns locales supported by the runtime/providers for Java's **locale-sensitive operations**. It does **not** mean your service has translation files, legal copy, or email templates for all those locales.

The `availableLocales` list supplied to matching should come from **actually deployed resources**. Using the JDK list could cause `Locale.lookup` to return a locale for which the application has no translations whatsoever.

## 12. Choosing the best tag in practice for a web application

Suppose a web app only has three resource sets:

```text
en-US
fr-FR
vi-VN
```

The application wants to pick **one concrete resource** for the response. There are two different policies:

- **Strict RFC lookup:** prefers exact matching along range truncation steps; `Locale.lookupTag` can return null even when filtering finds a tag of the same language.
- **Filter-first policy:** filters all tags and takes the first element if matched; allows broad range `vi` to match `vi-VN`. This is an application policy built on `Locale.filterTags`, **and must not be mislabeled as RFC lookup**.

If the app wants `fr-CA` to be able to use `fr-FR` resources, specify an explicit fallback range `fr` (in preferences or server-side policy). Do not treat all French locales as interchangeable if regional linguistic differences or legal terminology matter.

### 12.1. Java 17+: Locale selection function with a fixed fallback

Create **`LanguageNegotiationDemo.java`**:

```java
import java.util.List;
import java.util.Locale;

public class LanguageNegotiationDemo {
    static String chooseUsingFilter(
            String acceptLanguage,
            List<String> offered,
            String fallback) {

        if (acceptLanguage == null || acceptLanguage.isBlank()) {
            return fallback;
        }

        try {
            List<Locale.LanguageRange> preferences =
                    Locale.LanguageRange.parse(acceptLanguage);

            List<String> matches =
                    Locale.filterTags(preferences, offered);

            return matches.isEmpty()
                    ? fallback
                    : matches.get(0);
        } catch (IllegalArgumentException ex) {
            // Policy demo: invalid header -> configured fallback.
            return fallback;
        }
    }

    public static void main(String[] args) {
        List<String> offered =
                List.of("en-US", "fr-FR", "vi-VN");
        String fallback = "en-US";

        System.out.println("French regional fallback: "
                + chooseUsingFilter(
                        "fr-CA, fr;q=0.8, en-US;q=0.5",
                        offered, fallback));

        System.out.println("No French generic: "
                + chooseUsingFilter(
                        "fr-CA, en-US;q=0.5",
                        offered, fallback));

        System.out.println("Vietnamese: "
                + chooseUsingFilter(
                        "vi;q=1.0,en;q=0.3",
                        offered, fallback));

        System.out.println("No match: "
                + chooseUsingFilter(
                        "de-DE",
                        offered, fallback));

        System.out.println("Invalid header: "
                + chooseUsingFilter(
                        "en;q=1.5",
                        offered, fallback));

        System.out.println("Wildcard: "
                + chooseUsingFilter(
                        "*",
                        offered, fallback));
    }
}
```

Run:

```bash
javac --release 17 LanguageNegotiationDemo.java
java LanguageNegotiationDemo
```

**Stdout:**

```text
French regional fallback: fr-FR
No French generic: en-US
Vietnamese: vi-VN
No match: en-US
Invalid header: en-US
Wildcard: en-US
```

**Key takeaways:**

1. `fr-CA,fr;q=0.8` has range `fr`, which is broad enough to filter-match `fr-FR`. This is the result of the **additional `fr` range**, not automatic regional inference.
2. `fr-CA,en-US;q=0.5` does not match the French resource, but matches `en-US`, so English is chosen.
3. `vi` matches `vi-VN` in filtering.
4. When there is no match, the application uses the configured fallback, which belongs to `offered`.
5. Invalid header `q=1.5` leads to `IllegalArgumentException`, handled by falling back per the **demo policy**.
6. With wildcard `*`, all offered tags are candidates; the first element `en-US` is chosen.
7. The code handles a single request without using global `Locale.setDefault` state. However, in a real system you must add **header size limits, safe logging/metrics, a q=0 policy, and HTTP error status handling**; demo code is not a complete HTTP content negotiation engine.

### 12.2. When is HTTP 406 or another fallback needed?

If a client only accepts languages the application lacks, defaulting to `en-US` may suit a general public website, but not an API committed to strict `Accept-Language` compliance. Depending on HTTP content negotiation design, the server can return **406 Not Acceptable**, or still respond with a documented default language and set `Content-Language`.

This is a **product/API decision**, not something `Locale.filterTags` decides on its own. If a tag is excluded by `q=0` yet the server falls back to that very tag anyway, treat that as a policy edge case to resolve explicitly rather than calling it a successful match.

### 12.3. Caching by Accept-Language

If the same URL can return different translations based on `Accept-Language`, HTTP caches need to know which header drives representation selection. `Vary: Accept-Language` is often appropriate; if using custom CDN cache keys or user profile languages, caching policy must be designed consistently. Never mix User A's Vietnamese response with User B's English response by caching solely on URL.

## 13. No implicit linguistic distance

This is a critical boundary of the **"best-match language"** problem:

`Locale.lookup` selects a "best match" **per RFC 4647**, not:
- Linguistic distance via CLDR likely subtags.
- Automatically mapping Traditional Chinese across regions.
- Automatically picking `"fr-FR"` because `"fr-CA"` shares the same language.
- Machine-translating from one language to another.
- Deciding the application's country fallback policy.
- Verifying that the user understands that language.
- Selecting an actual resource existing in a database/template system.

When a product truly requires **localization-semantic best-fit**, design an explicit algorithm or use a library/locale data set with a documented contract (and test scripts, regions, and variants). Do not claim Java's filter/lookup is broken because it failed to pick the "closest" locale in the way your product desired: the RFC algorithm is designed differently.

### 13.1. For Chinese, script is especially critical

`zh-Hans` and `zh-Hant` are two distinct script conventions. A user requesting `zh-Hant-TW` may accept `zh-Hant`, yet the system should not silently fall back to `zh-Hans-CN` simply because the language code is `zh`.

If you need business fallback `zh-Hant-TW` → `zh-Hant` → `zh` → app default, **define the actual resource list** and conditions for each step. RFC lookup supports truncating the range, but does not allow arbitrary reverse expansion from `zh` to any regional tag.

### 13.2. For English, "en" and "en-US" differ

A resource key `en` may be a neutral translation; `en-US` may carry US spelling/date rules; `en-GB` may differ. `Locale.lookup(parse("en"), List.of("en-US","en-GB"))` returns null, as shown, because `en` is absent. In that case the application can:
- Add a neutral `"en"` resource.
- Use a filter-first policy with a controlled offered order.
- Declare a default fallback, such as `en-US`.
- Use a best-fit library with verified CLDR/custom rules.

Which approach you pick depends on product requirements; never treat the accidental iteration order of a `HashSet` as business priority.

## 14. Locale matching, ResourceBundle, and default Locale are separate layers

`ResourceBundle.getBundle(baseName, locale)` has its own candidate-locale search and fallback mechanism. It is **not equivalent** to `Locale.lookup` and is not guaranteed to behave like RFC 4647.

A clearer flow:

```text
Accept-Language / user profile preferences
        |
        | LanguageRange.parse + filter/lookup + app policy
        v
A locale or resource key in the supported list
        |
        | Load deployed resources
        v
ResourceBundle / template / database content
        |
        | Format with selected locale
        v
Response (clear Content-Language / cache policy)
```

### 14.1. Do not automatically treat JVM default as the current user

`Locale.getDefault()` reflects the default locale configuration of the **process/JVM**, not an individual HTTP request's preference. Calling `Locale.setDefault(locale)` in a request handler is dangerous because it mutates **application-wide** state, potentially affecting other concurrent requests or library code.

Use a locale variable **passed explicitly** to formatters, resource loaders, and message templates; never let request logic mutate the global default.

### 14.2. Matching does not guarantee the formatter matches the user's regional conventions

A locale chosen for translating UI text does not necessarily dictate how numbers/dates should be formatted for that user. For example, an English speaker in Vietnam may want an English UI with Vietnamese date/currency formatting. Separate:
- **Content language preference**.
- **Regional formatting locale**.
- **Timezone**.
- **Currency/business region**.

These fields may relate, but are not identical. `Locale.lookup` only handles language tag matching; it does not decide timezone, currency, or tax laws.

### 14.3. Channels for determining preference

When choosing the language for a signed-in user, a system typically prioritizes:
1. User's manual selection or profile setting (if present).
2. Request preference (`Accept-Language`).
3. Product-configured fallback.

This is a **suggested policy**, not a fixed Java requirement. Some systems need to respect the header over the profile in content-delivery contexts, or allow per-document selection overrides.

## 15. BCP 47 APIs and Locale creation

To create a `Locale` from a tag:

```java
Locale locale = Locale.forLanguageTag("zh-Hant-TW");

System.out.println(locale.getLanguage()); // zh
System.out.println(locale.getScript());   // Hant
System.out.println(locale.getCountry());  // TW
System.out.println(locale.toLanguageTag()); // zh-Hant-TW
```

This is an **in-method snippet** using a BCP 47 language tag.

### 15.1. `Locale.forLanguageTag` is not a strict validator for bad input

`Locale.forLanguageTag` handles ill-formed tags per contract and does not necessarily throw exceptions for all syntax errors; it may discard unparseable parts. If you need **fail-fast** checks when ingesting resource keys, consider `new Locale.Builder().setLanguageTag(tag).build()` and handling `IllformedLocaleException` per the corresponding API.

Still, a **syntactically valid** tag does not guarantee an application resource exists, that it is domain-valid, or that IANA currently assigns it. Always check against an allowlist of deployed resources.

### 15.2. Tag input and output may change casing/canonicalization

`Locale.toLanguageTag()` outputs a normalized tag with lowercase language, title-case script, and uppercase country. Do not use `Locale.toString()` (typically underscore-separated Java locale representation) as a substitute for a BCP 47 language tag in HTTP.

For example:
- BCP 47 language tag: `en-US`.
- Traditional Java locale string form may be `en_US`.

In matching workflows, use `toLanguageTag()` for `Locale` collections or `filterTags/lookupTag` on normalized BCP 47 strings. Do not use `String.startsWith("en_")` to simulate standard matching.

## 16. Ordering rules and determinism

Several factors affect outcomes:

### 16.1. Different weights

Higher range weights are processed first. `Locale.LanguageRange.parse` organizes the priority list according to its rules. Do not add `sort(Comparator.comparing(LanguageRange::getRange))`, as it can invert user preferences.

### 16.2. One range matching multiple offered tags

Filtering returns all offered tags matching within the same range; collection iteration order can affect output order. For lookup with a pattern containing a wildcard subtag and multiple matches, JavaDoc specifies that the first tag encountered by the collection's iterator may be selected. Thus, use a **List with stable order** when intra-group ordering is a product decision.

### 16.3. Case duplicates and canonicalization

`filterTags` matches case-insensitively, but returns the spelling from the offered collection. If multiple Strings represent the same tag differing only in case, the first encountered one may be kept. Normalizing tags before putting them into the supported list prevents inconsistent output.

### 16.4. Do not assume an ordered source Set

A `HashSet<String>` can have iteration orders that vary across implementations or runs. Do not write unit tests asserting `Locale.lookupTag` always returns the same choice among tied matches when `offered` comes from an unordered `HashSet`.

### 16.5. Duplicate priority ranges

`LanguageRange.parse` states that if a range appears multiple times in the input, only the first occurrence is added to the priority list; equivalent ranges may also be added. Do not use repeated list entries to "add weights" for the same language.

## 17. Designing a testable matching function

A small architecture can separate three responsibilities:

**Step 1 – Receive and validate input.** Enforce header size and range count limits accepted by the product; handle null/blank; use `LanguageRange.parse`, catching expected exceptions; never assume headers are trustworthy.

**Step 2 – Match using Java.** Based on requirements:
- Want a list of acceptable choices → `filter`/`filterTags`.
- Want a single tag per RFC 4647 → `lookup`/`lookupTag`.
- Want a single choice under a filter-first policy → `filterTags` then take first if non-empty.

**Step 3 – Fallback/representation policy.** If there is no match, apply product/HTTP rules for fallback, errors, `Content-Language`, resource keys, and caching. This is not part of Java's matching API.

### 17.1. Ensure the resource actually exists

Use an offered list built from deployed resources; only select values within it. Before accessing template files:
- Use a **map from tag to internal resource ID**.
- Never concatenate raw `Accept-Language` into file paths.
- Never use wildcard ranges as filenames.
- Never return a tag without content merely because `Locale.getAvailableLocales()` includes it.

### 17.2. Input limits and logging

Headers can be sent arbitrarily by clients; parsing an overly long string or thousands of ranges consumes CPU/memory. Applications should limit request/header size at the gateway/framework, optionally bound the number of ranges, and avoid unboundedly logging raw user headers. On parse failures, log enough reason for observability, but avoid echoing large/sensitive input in error responses.

### 17.3. Caching

If the offered set is fixed, keep an immutable canonicalized list. There is no need to recreate all `Locale` objects on every request. If caching matching results by header, bound the cache size and avoid creating a new entry for every arbitrary header variation. Header negotiation has high cardinality, so unbounded memoization easily causes memory growth.

### 17.4. IANA/Unicode/JDK data versions

`LanguageRange.parse` can use equivalence data from the JDK-bundled registry. Different JDK versions can have different alias/canonicalization data, even under the same API contract. When the application requires highly stable output, write tests for supported domain tags and explicitly pin runtime/data versions in production.

## 18. Edge cases that must be tested

| Case | Expected result / check |
| --- | --- |
| Priority list `en`, offered `en-US,en-GB` | `filterTags` returns both; `lookupTag` can return null |
| Priority list `fr-CA`, offered only `fr-FR` | Does not match cross-region automatically |
| Preference `fr-CA`, offered `fr` | Lookup can truncate and pick `fr` |
| Priority list `zh-Hant-TW`, offered `zh-Hant` | Lookup picks `zh-Hant` |
| Range `*` in filtering | Matches provided tags |
| Only range `*` in lookup | `null` because wildcard is ignored |
| `q=1` and `q=0.5` | Higher-q range prioritized |
| `q=0` | Rejected language excluded from matching results |
| `q` outside [0,1] | `LanguageRange.parse` throws `IllegalArgumentException` |
| Null header | `parse` rejects null; caller handles |
| Empty offered | Filter returns empty list; lookup returns null |
| No matching language tag | Filter empty; lookup null |
| Two offered tags differing in case | Case-insensitive matching; verify output casing |
| Unordered offered input | Tie result may depend on iteration |
| Extended range `zh-*-TW` | AUTO/EXTENDED can match; REJECT throws exception |
| Mode IGNORE | Extended ranges ignored |
| Mode MAP | Extended ranges converted per rules, not equal to IGNORE |
| Repeated priority range | Parser deduplicates |
| Equivalence/alias | Parser may add ranges; do not hard-code size |
| Passing Locale instead of String | Use `filter/lookup`, map result via `toLanguageTag` |
| Server lacks translation bundle | Matching does not create resources |
| User request mutates JVM default | Never use `setDefault` per request |
| HTTP q=0 yet fallback picks forbidden tag | **Fallback policy** bug, not a successful match |
| Traditional/Simplified scripts | Never map arbitrarily between `zh-Hant` and `zh-Hans` |
| Caching different language responses | Consider `Vary: Accept-Language` and cache key |
| Using `Locale.forLanguageTag` to validate input | Not strict enough for all malformed tags |

## 19. Java 17+: Filtering and lookup contract test suite

Create **`LocaleMatchingChecks.java`**. The program includes a `check` helper that explicitly throws `AssertionError` without needing the `-ea` flag.

```java
import java.util.List;
import java.util.Locale;

public class LocaleMatchingChecks {
    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<String> english =
                List.of("en-US", "en-GB", "fr-FR");
        List<Locale.LanguageRange> en =
                Locale.LanguageRange.parse("en");

        check(Locale.filterTags(en, english)
                .equals(List.of("en-US", "en-GB")),
                "basic filtering");
        check(Locale.lookupTag(en, english) == null,
                "lookup must not extend en to en-US");
        System.out.println("Filter vs lookup: PASS");

        List<Locale.LanguageRange> region =
                Locale.LanguageRange.parse("fr-CA");

        check(Locale.lookupTag(
                region, List.of("fr-FR")) == null,
                "cross-region lookup");
        check("fr".equals(Locale.lookupTag(
                region, List.of("fr", "fr-FR"))),
                "lookup truncation");
        System.out.println("Regional truncation: PASS");

        List<Locale.LanguageRange> weighted =
                Locale.LanguageRange.parse(
                        "en-US;q=0.4, vi-VN, fr;q=0.7");

        List<String> offered =
                List.of("fr-FR", "vi-VN", "en-US");
        check(Locale.filterTags(weighted, offered)
                .equals(List.of("vi-VN", "fr-FR", "en-US")),
                "priority ordering");
        check("vi-VN".equals(Locale.lookupTag(
                weighted, offered)), "weighted lookup");
        System.out.println("Weighted priorities: PASS");

        List<Locale.LanguageRange> wild =
                Locale.LanguageRange.parse("*");
        check(Locale.filterTags(wild,
                        List.of("en-US", "vi-VN"))
                .equals(List.of("en-US", "vi-VN")),
                "wildcard filtering");
        check(Locale.lookupTag(
                wild, List.of("en-US", "vi-VN")) == null,
                "wildcard lookup");
        System.out.println("Wildcard: PASS");

        List<Locale.LanguageRange> extended =
                Locale.LanguageRange.parse(
                        "zh-*-TW, en;q=0.5");
        List<String> zh = List.of(
                "zh-Hans-CN", "zh-Hant-TW", "en-US");

        check(Locale.filterTags(extended, zh)
                .equals(List.of("zh-Hant-TW", "en-US")),
                "extended filtering");
        check(Locale.filterTags(
                        extended, zh,
                        Locale.FilteringMode.IGNORE_EXTENDED_RANGES)
                .equals(List.of("en-US")),
                "ignore extended");
        System.out.println("Extended ranges: PASS");

        List<Locale.LanguageRange> qZero =
                Locale.LanguageRange.parse(
                        "fr-CA;q=0,en-US;q=0.8");
        check(Locale.filterTags(
                        qZero, List.of("fr-CA", "en-US"))
                .equals(List.of("en-US")),
                "q=0 exclusion");
        System.out.println("q=0: PASS");

        boolean rejected = false;
        try {
            Locale.LanguageRange.parse("en-US;q=1.4");
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        check(rejected, "bad weight accepted");
        System.out.println("Input validation: PASS");

        System.out.println("All checks: PASS");
    }
}
```

Run:

```bash
javac --release 17 LocaleMatchingChecks.java
java LocaleMatchingChecks
```

**Stdout:**

```text
Filter vs lookup: PASS
Regional truncation: PASS
Weighted priorities: PASS
Wildcard: PASS
Extended ranges: PASS
q=0: PASS
Input validation: PASS
All checks: PASS
```

**Why this test suite is reliable:** Cases use explicitly ordered lists rather than `HashSet` for ties; simple language ranges avoid rare alias dependencies; q=0 and invalid weights are asserted under concrete conditions; nothing asserts thread names, the JVM's default Locale, or the runtime's available locale count.

## 20. Common mistakes to avoid

1. **Using `Locale.filter` when only one result is needed but forgetting to handle a multi-element list:** `filter` returns a List.
2. **Using `Locale.lookup` when all matching options are needed:** `lookup` returns one Locale or null.
3. **Mistakenly thinking `filterTags` returns `Locale`:** it returns `List<String>`.
4. **Mistakenly thinking `lookupTag` returns a list:** it returns `String` or null.
5. **Thinking `lookup(parse("en"), [en-US,en-GB])` must pick US:** lookup does not extend range `en` to longer tags.
6. **Thinking `filter(parse("fr-CA"), [fr-FR])` matches the same language:** different regions are not automatically equivalent.
7. **Assuming lookup and filtering always return the same first element:** they have different criteria.
8. **Not checking `null` from lookup:** can cause an NPE when calling `toLanguageTag`.
9. **Calling `matches.get(0)` on an empty filter result:** throws `IndexOutOfBoundsException`.
10. **Choosing a fallback language that does not exist in `offered`:** the response may lack resources.
11. **Using `Locale.getDefault()` as per-request user preference:** default belongs to the JVM/process.
12. **Calling `Locale.setDefault` during HTTP request handling:** affects other requests.
13. **Using `Locale.getAvailableLocales` as the list of translation files:** runtime formatting support does not mean the service has translated content.
14. **Ignoring `q` weights:** appearance order in the header does not always equal priority order.
15. **Ignoring `q=0` or falling back to a rejected tag:** violates client preference if policy requires compliance.
16. **Manually parsing with `split(",")` and writing prefix matching:** easily mishandles wildcards, equivalent ranges, and weights.
17. **Assuming `LanguageRange.parse` returns the exact number of ranges in the input:** the parser can add equivalent ranges.
18. **Assuming `Locale.forLanguageTag` always throws on invalid tags:** insufficient for strict validation.
19. **Using `Locale.toString()` as a BCP 47 language tag:** the Java underscore format can differ.
20. **Believing `String.startsWith("en")` equals RFC 4647 basic filter:** ignores subtag boundaries.
21. **Converting all extended ranges to base language tags:** can lose script/region distinctions.
22. **Confusing `FilteringMode.IGNORE` with `MAP`:** they have different contracts.
23. **Choosing `REJECT_EXTENDED_RANGES` without handling the exception:** valid extended headers can cause unexpected errors.
24. **Thinking wildcard `*` produces a lookup result:** in lookup `*` is ignored.
25. **Passing a wildcard range through `Locale.forLanguageTag` and using it as a resource key:** wildcard is not a concrete locale.
26. **Using a HashSet and expecting deterministic tie order:** iteration order is not guaranteed.
27. **Sorting ranges alphabetically after parsing and picking the first match:** destroys priority semantics.
28. **Confusing RFC best match with linguistic best-fit:** there is no linguistic distance calculation.
29. **Conflating resource locale with user timezone/currency:** those are separate preferences.
30. **Assuming matching automatically loads resources:** must connect to actual `ResourceBundle`/templates.
31. **Not limiting client header length/count:** can waste CPU/memory.
32. **Using raw `Accept-Language` values as filenames:** unsafe and outside the matching API.
33. **Caching translated content solely by URL when responses depend on `Accept-Language`:** risks serving the wrong language.
34. **Failing to test scripts in Chinese/Serbian or specific regions:** fallback may violate product expectations.
35. **Writing tests that assert the entire parser alias output across all JDKs:** registry data can change.
36. **Claiming filter-first is RFC lookup:** taking the first element of filtering is a different policy.
37. **Catching all exceptions and returning an arbitrary locale:** define explicit fallback and input error handling.
38. **Assuming case-insensitive matching means resource keys are case-insensitive:** filesystems may be case-sensitive.
39. **Using an unmanaged offered list** without knowing whether resources are deployed: matched results may be unservable.
40. **Assuming display locale and language resource must always match:** UI language and regional formatting can be separated.

## 21. Language selection API design checklist

- [ ] Do I need a **list of candidates** or **one best match**?
- [ ] If needing a list, do I use `filter`/`filterTags` and handle empty results?
- [ ] If needing one RFC match, do I use `lookup`/`lookupTag` and handle `null`?
- [ ] Have I distinguished **filter-first policy** from **RFC lookup**?
- [ ] Does the offered list contain **only actually deployed resources** in a stable order?
- [ ] Are headers/ranges parsed with `Locale.LanguageRange.parse` with input error handling?
- [ ] Is it clear that parse sorts by weight and may add equivalent ranges?
- [ ] Are `q=0` and wildcard differences between filter and lookup preserved?
- [ ] If using extended ranges, is `FilteringMode` chosen explicitly?
- [ ] Are region/script fallbacks like `fr-CA` and `fr-FR` confirmed by the product?
- [ ] Have I avoided using `Locale.forLanguageTag` as the sole strict validator?
- [ ] Do I use `toLanguageTag` rather than `toString` for BCP 47?
- [ ] Is global `Locale.setDefault` avoided per HTTP request?
- [ ] Is UI language separated from currency/formatting/timezone if required?
- [ ] On fallback, are resource existence and q=0/HTTP policies respected?
- [ ] When serving HTTP content negotiation, are `Content-Language` and `Vary: Accept-Language` considered?
- [ ] Are input size and cache cardinality bounded, with no raw headers used as paths?
- [ ] Do unit tests cover empty/null, weighted, wildcard, extended, script/region, q=0, and invalid headers?
- [ ] Do tests use an ordered `List` for offered tags when tie results must be deterministic?
- [ ] Is it clear that matching does not verify that translated resources are written and reviewed?

## 22. Review questions

1. When is filtering needed instead of lookup?
2. What type does `Locale.filter` return? What does `Locale.lookup` return if there is no match?
3. How does `Locale.filterTags` differ from `filter` in input and output?
4. What does `Locale.lookupTag` return when nothing matches?
5. Does range `en` basic-filter-match `en-GB`?
6. Does range `en` lookup-match `en-GB` if the server lacks tag `en`?
7. Why does `fr-CA` not automatically select `fr-FR` in lookup?
8. What ranges can `zh-Hant-TW` truncate to in lookup?
9. What is the range of `LanguageRange.getWeight`? What does omitting `q` mean?
10. Is a range with `q=0` considered acceptable in matching?
11. Does `LanguageRange.parse` always keep the original string order when `q` values differ?
12. Why can `parse` return extra ranges not literally present in the input?
13. How does wildcard `*` differ between filtering and lookup?
14. Is `zh-*-TW` a basic or extended language range?
15. What does `AUTOSELECT_FILTERING` mean?
16. Which exception can `REJECT_EXTENDED_RANGES` throw?
17. What can `Locale.filterTags(parse("vi"),["vi-VN"])` and `lookupTag(...)` return?
18. If there is no match in the deployed translation list, does Java translate or pick a default automatically?
19. Why should `Locale.setDefault` not be used in a multithreaded request handler?
20. Why are `ResourceBundle` and `Locale.lookup` not synonymous?
21. When resources are keyed by tag `en-US`, should you use `Locale.toString` or `toLanguageTag`?
22. Why can an offered `HashSet` yield unstable tie results?
23. If a client specifies `fr-CA` but the app only has `fr-FR`, what policy choices are valid?
24. How do you prevent caches from serving the wrong language for the same URL?
25. If an app needs best-fit based on linguistic distance and CLDR, is `Locale.lookup` alone enough?

**Suggested answers:** (1) When all matching locales/tags are needed. (2) `List<Locale>`; `Locale` or `null`. (3) `filterTags` uses BCP 47 `String`s, `filter` uses `Locale`s. (4) `null`. (5) Yes. (6) No, if only tag `en-GB` exists. (7) Lookup truncates the range to `fr` rather than expanding to region FR. (8) `zh-Hant-TW` → `zh-Hant` → `zh`. (9) 0..1; defaults to 1. (10) No. (11) No, it sorts by priority/weight. (12) Equivalents from the IANA registry may be added. (13) Filter matches multiple tags, lookup ignores `*`. (14) Extended. (15) Picks basic or extended filtering depending on the ranges. (16) `IllegalArgumentException`. (17) Filter returns `[vi-VN]`, lookup can return `null`. (18) No; application fallback is needed. (19) JVM default is global state. (20) `ResourceBundle` has its own resource/fallback algorithm. (21) `toLanguageTag`. (22) It has no guaranteed iteration order. (23) Add range `fr`, filter-first, custom mapping, or default fallback per policy. (24) Cache key/Vary by selected language. (25) No.

**Conclusion:** `Locale.filter`/`filterTags` and `Locale.lookup`/`lookupTag` solve **two different problems**: finding **a matching set** versus selecting **one best match per RFC 4647**. Understanding how `LanguageRange` expresses priority/weight, `q=0`, wildcards, extended ranges, and lookup truncation avoids bugs like "cannot pick en-US even though user asked for en" or "fr-CA does not pick fr-FR". In real applications, match against **actual translations**, define controlled fallbacks, keep request locales separate from the JVM default, and distinguish **RFC matching** from **linguistic best-fit** or `ResourceBundle` fallback. These Java 8+ techniques remain fully applicable in current Java releases.

## Official and still-applicable standards and documentation

- `Locale` (Java SE 26) — locale matching, `filter`, `filterTags`, `lookup`, `lookupTag`, and RFC 4647 explanation: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html
- `Locale.LanguageRange` (Java SE 26) — basic/extended ranges, parse, weight, equivalents, and mapEquivalents: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.LanguageRange.html
- `Locale.FilteringMode` (Java SE 26) — AUTOSELECT/EXTENDED/IGNORE/MAP/REJECT: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.FilteringMode.html
- `Locale.Builder` (Java SE 26) — creating locales and stricter validation via setLanguageTag: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.Builder.html
- `ResourceBundle` (Java SE 26) — looking up localized resources with its own fallback: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html
- **RFC 4647** — Matching of Language Tags: https://www.rfc-editor.org/rfc/rfc4647
- **RFC 5646** — Tags for Identifying Languages: https://www.rfc-editor.org/rfc/rfc5646
- **HTTP Accept-Language** — representation selection semantics and quality weights per modern HTTP: https://www.rfc-editor.org/rfc/rfc9110
