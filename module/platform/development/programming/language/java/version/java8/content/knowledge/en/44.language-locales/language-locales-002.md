# Locale.filter, filterTags, lookup, and lookupTag in Java

**`java.util.Locale`** provides four language-matching methods that are very useful in internationalization (*i18n*) applications: **`Locale.filter`, `Locale.filterTags`, `Locale.lookup`, and `Locale.lookupTag`**. Added in **Java 8**, they implement **filtering** and **best-match language selection** (*lookup*) per **RFC 4647 Matching of Language Tags**. These remain the official APIs and still apply in modern Java.

Scenario: the user prefers `fr-CA, en-US;q=0.8`, while the server offers a limited set of locales. We need to know **which locales satisfy the preferences** to display a list, or **select a single locale** to serve content. If you treat filtering and lookup as the same, mishandle unmatched results, or implement String matching yourself with `startsWith`, the application may misprioritize languages, return non-standard results, or inadvertently depend on the JVM's default locale.

This lesson belongs to **Languages and locales**. Topics covered include: BCP 47 language tags; `Locale.LanguageRange` and `q`-weighted priority lists; comparing `filter`/`filterTags` with `lookup`/`lookupTag`; **basic vs extended filtering** and the five `Locale.FilteringMode` values; distinguishing empty results from `null`; priority, case sensitivity, duplicates, and IANA aliases; designing application fallback and handling `Accept-Language`. It includes **six complete Java 17+ programs with output verified on OpenJDK 24**, along with review checklists, tests, and current JavaDoc links. **The four matching methods and core enum/range types also work on Java 8**; newer Java syntax used in the programs is noted in the compatibility section.

## 1. The problem: user wants a language, application supports a limited set

Suppose the server has corresponding resources for:

```text
Supported:
  vi-VN
  en-US
  en-GB
  fr-FR

User preferences:
  fr-CA, en-GB;q=0.9, vi-VN;q=0.8
```

If you need **all languages that can satisfy the preferences**, use `Locale.filter` or `Locale.filterTags`. The result may contain multiple elements.

If you need to **select exactly one locale for the current page**, use `Locale.lookup` or `Locale.lookupTag` and then apply a fallback policy when the result is `null`.

With the set above, **`fr-CA` is not automatically treated as identical to `fr-FR`**: different regions. `en-GB` is offered and can be selected by lookup. `vi-VN` is the next option. If nothing matches, Java does not default to `Locale.getDefault()` for you; the application must choose an explicit fallback.

**The selected language is not automatic translation.** The API only selects a locale/tag from the supported set; it does not generate translations, guarantee resource existence, or apply any unstandardized "looks close enough" regional ordering.

## 2. What is a BCP 47 language tag?

**BCP 47** uses a sequence of *subtags* separated by **`-`**. Some examples:

| Language tag | Common meaning |
| --- | --- |
| `en` | English, region unspecified |
| `en-US` | English in the United States |
| `en-GB` | English in the United Kingdom |
| `fr-CA` | French in Canada |
| `fr-FR` | French in France |
| `zh-Hant-TW` | Chinese, Traditional script, Taiwan region |
| `zh-Hans-CN` | Chinese, Simplified script, China region |
| `sr-Latn-RS` | Serbian, Latin script, Serbia region |
| `vi-VN` | Vietnamese in Vietnam |

The first subtag is the **language** code; it may be followed by **script**, **region**, **variant**, and **extensions**. Script, region, and locale are not synonymous. `zh-Hant-TW` is not just a longer way of writing `zh-TW`: it explicitly specifies the writing script.

To construct a Java Locale from a standard tag:

```java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale traditional = Locale.forLanguageTag("zh-Hant-TW");

System.out.println(vietnamese.toLanguageTag());
System.out.println(traditional.toLanguageTag());
```

This is a snippet inside a method with `import java.util.Locale;`. `Locale.forLanguageTag` and `toLanguageTag` have existed since Java 7 and work in Java 8+.

Distinguish between a **`Locale` object** and a **tag `String`**. `Locale.filter`/`lookup` work with `Collection<Locale>`; `filterTags`/`lookupTag` work with `Collection<String>`. The matching methods rely on BCP 47—do not use `Locale.toString()` (underscore format like `en_US`) as an input tag.

## 3. Language Range vs. specific Locale tag

A **language range** is a language preference pattern. For example:
- `en` is a basic range that can filter out `en`, `en-US`, `en-GB`.
- `en-US` is a more specific range; basic filtering matches `en-US` and extensions on a subtag boundary, not `en-GB`.
- `de-*-DE` is an **extended language range** with a wildcard in the middle.
- `*` is the general wildcard; its behavior differs between **filter** and **lookup**.

A **language tag** like `en-US` describes a supported locale; a **range** `en` describes a set of candidates matching that preference during filtering. Do not treat `*` as an arbitrary regex: RFC 4647 has its own rules, not Java `Pattern`.

In Java, a range is represented by:

```java
Locale.LanguageRange language = new Locale.LanguageRange("en");
Locale.LanguageRange weighted =
        new Locale.LanguageRange("fr-CA", 0.9);
```

The constructor validates the range syntax and weight. It **does not check every subtag in the IANA registry** to prove a language actually has translations.

## 4. Language Priority List and `q`

The HTTP `Accept-Language` header typically expresses preferences as follows:

```http
Accept-Language: fr-CA, en-US;q=0.8, fr;q=0.4
```

Ranges are ordered by **weight `q`**:
- `fr-CA` defaults to `q=1.0`.
- `en-US` has `q=0.8`.
- `fr` has `q=0.4`.
- `q` values are in the range **0.0 to 1.0**.
- `q=0` expresses lowest acceptability/exclusion in matching semantics; do not use it as a positive preference.
- If multiple ranges share the same weight, do not assume the matching algorithm follows some unstandardized "naturally close" locale order.

Main API:

```java
List<Locale.LanguageRange> priorities =
        Locale.LanguageRange.parse(
                "fr-CA, en-US;q=0.8, fr;q=0.4");
```

This snippet requires `import java.util.*;` and works on Java 8+. `parse` accepts both text prefixed with `Accept-Language:` (as in HTTP) and an unprefixed list of ranges. It performs a **syntactic check**, sorts by priority/weight, and may add **equivalent ranges** from IANA data; therefore, the list size **does not necessarily equal** the number of tokens in the input string.

A common pitfall: `Locale.LanguageRange.parse` returns a processed `List<LanguageRange>`; it is **not** a `List<Locale>`. Pass it directly to `Locale.filter`/`lookup` along with the set of supported locales.

## 5. Four matching methods: comparison table

| Method | 2nd Parameter | Result | When no match is found |
| --- | --- | --- | --- |
| `Locale.filter(priority, locales)` | `Collection<Locale>` | `List<Locale>` containing all matching locales, deduplicated | **Empty list** |
| `Locale.filterTags(priority, tags)` | `Collection<String>` | `List<String>` containing all matching tags, preserving the selected tag's casing | **Empty list** |
| `Locale.lookup(priority, locales)` | `Collection<Locale>` | **One `Locale`** selected by lookup | **`null`** |
| `Locale.lookupTag(priority, tags)` | `Collection<String>` | **One String** representing the selected tag | **`null`** |

The two filtering methods also have overloads accepting `Locale.FilteringMode`. The two lookup methods **do not have `FilteringMode` overloads** because they implement the RFC 4647 lookup mechanism, not the filtering modes of `filter`.

All four matching methods are **static methods on `java.util.Locale`** (Java 8+). `filterTags` does not return `Locale` objects; `lookup` does not return a `List`.

The collection and preference list parameters must not be `null`; JavaDoc specifies `NullPointerException` if either required list is null. Applications should proactively validate API input instead of using `null` to signal "user sent no header".

## 6. Basic filtering: range matches prefix on **subtag boundaries**

Basic filtering is not arbitrary `String.contains` or `String.startsWith`. A range `en` matches:
- `en`;
- `en-US`;
- `en-GB`;
- `en-Latn-US` (if valid and offered).

However, it does not match `fr-EN` or a tag starting with similar letters without a subtag boundary. Results are returned according to range priority/weight and the input collection per matching rules.

Example:

```java
List<Locale.LanguageRange> preferred =
        Locale.LanguageRange.parse("fr;q=0.9,en;q=0.6");

List<String> offered = List.of(
        "en-US", "fr-CA", "fr-FR",
        "en-GB", "vi-VN");

List<String> matched = Locale.filterTags(
        preferred, offered);
```

This is a **Java 9+ snippet** because it uses `List.of`; the `Locale` API is Java 8. On Java 8, replace `List.of` with `Arrays.asList`. Logical result: `fr-CA`, `fr-FR`, then `en-US`, `en-GB`. `vi-VN` is not in the preferences.

The result of `filterTags` is a **new, modifiable** list, not a view backed by the input list. Still, modifying the returned list **does not** update the server's supported locale configuration.

## 7. Program 1 — `Locale.filter` and `filterTags`

Create `BasicFilterDemo.java`:

```java
import java.util.*;
import java.util.stream.*;

public class BasicFilterDemo {
    static List<String> tags(List<Locale> locales) {
        return locales.stream()
                .map(Locale::toLanguageTag)
                .toList();
    }

    public static void main(String[] args) {
        List<String> offered = List.of(
                "en-US", "fr-CA", "fr-FR",
                "en-GB", "vi-VN", "FR-ca");

        List<Locale.LanguageRange> priority =
                Locale.LanguageRange.parse(
                        "fr;q=0.9,en;q=0.6");

        System.out.println(
                "tags=" +
                Locale.filterTags(priority, offered));

        List<Locale> locales = offered.stream()
                .map(Locale::forLanguageTag)
                .toList();

        System.out.println(
                "locales=" +
                tags(Locale.filter(priority, locales)));

        System.out.println(
                "fr-only=" +
                Locale.filterTags(
                        Locale.LanguageRange.parse("fr"),
                        offered));

        System.out.println(
                "no-match=" +
                Locale.filterTags(
                        Locale.LanguageRange.parse("ja"),
                        offered));
    }
}
```

Compile/run on JDK 17+:

```bash
javac -encoding UTF-8 BasicFilterDemo.java
java BasicFilterDemo
```

Verified output:

```text
tags=[fr-CA, fr-FR, en-US, en-GB]
locales=[fr-CA, fr-FR, en-US, en-GB]
fr-only=[fr-CA, fr-FR]
no-match=[]
```

**Detailed explanation**:
- Range `fr` has weight 0.9, so French tags appear before range `en` with weight 0.6.
- `fr-CA` and `FR-ca` are duplicates under **case-insensitive** matching; `filterTags` returns only one result (the first occurrence, `fr-CA`).
- `filter` uses `Locale.forLanguageTag` to convert Strings to Locale objects and returns `List<Locale>`, so `toLanguageTag` produces the canonical form `fr-CA`.
- No Japanese tag is offered, so `no-match=[]`, not null.
- **Do not use `Locale.toString()`** to compare tags: `Locale.forLanguageTag("fr-CA").toString()` can be `fr_CA`; RFC language tags use `-`.

**Version note**: `List.of` (Java 9+) and `Stream.toList` (Java 16+); this is a JDK 17+ example. On Java 8, replace `List.of` with `Arrays.asList` and `stream.toList()` with `stream.collect(Collectors.toList())`.

## 8. Why does `filterTags` differ from `filter` even when both give the same result?

Both use the same filtering mechanism, but differ in types and presentation.

**`filterTags`**:
- Accepts `Collection<String>` of language tags.
- Returns matched **Strings**.
- Preserves the **original casing** of the selected tag; matching is case-insensitive.
- If the input list contains the same tag in different cases (`de-ch` and `de-CH`), only **one** is kept; per JavaDoc, the first encountered during iteration is retained.
- Convenient when the application stores its catalog as String keys, cache keys, or BCP 47 metadata.

**`filter`**:
- Accepts `Collection<Locale>`.
- Returns `List<Locale>` with deduplicated locales.
- Useful when downstream APIs (formatting, `ResourceBundle`, `DateTimeFormatter`, `NumberFormat`) require `Locale` objects.
- Avoids forcing callers to manually convert a list of `Locale`s into tags just for filtering.

Do not treat `filterTags` as a way to "translate" a tag into a `Locale`. It keeps the provided String tags. If a tag String is invalid, parsing/matching behavior and downstream usage may differ; validate your catalog at application startup.

## 9. Lookup selects **one candidate** per RFC 4647

Whereas filtering treats a basic range as **a prefix accepting multiple tags**, lookup treats a priority range as **the most specific tag to search for**. It tries matching at the current level; if none is found, it **progressively truncates subtags from right to left** per RFC 4647 rules before moving to the next priority range.

Given priority:
```text
zh-Hant-TW, en-US;q=0.7
```

Conceptually, the algorithm checks in this order:
```text
zh-Hant-TW
zh-Hant
zh
en-US
en
```

If the application offers `zh-Hant` but not `zh-Hant-TW`, lookup can return `zh-Hant`. If only `zh-Hans-CN` is offered, it is **not** treated as equivalent to `zh-Hant`; it has a different script, and lookup continues per matching rules.

**Crucial property**: with a preference of only `en` and candidates containing only `en-US`, Java `lookupTag` returns **`null`** in this test; meanwhile, `filterTags` with range `en` returns `en-US`. In other words, **lookup is not simply taking the first element of the filter result**.

A standalone `*` wildcard is **ignored in lookup**, unlike in filter where it can select all candidates. Do not call `lookupTag(parse("*"), tags)` expecting the first tag.

## 10. Program 2 — lookup and subtag-by-subtag fallback

Create `LookupDemo.java`:

```java
import java.util.*;

public class LookupDemo {
    public static void main(String[] args) {
        List<String> offered = List.of(
                "zh-Hant", "en-GB", "en", "fr-FR");

        List<Locale.LanguageRange> priority =
                Locale.LanguageRange.parse(
                        "zh-Hant-TW,en-US;q=0.7");

        System.out.println(
                "lookupTag fallback=" +
                Locale.lookupTag(priority, offered));

        List<Locale> locales = offered.stream()
                .map(Locale::forLanguageTag)
                .toList();

        Locale best = Locale.lookup(priority, locales);

        System.out.println(
                "lookup locale=" +
                (best == null
                        ? "null"
                        : best.toLanguageTag()));

        System.out.println(
                "second choice=" +
                Locale.lookupTag(
                        priority,
                        List.of("zh-Hans-CN", "en-US", "en-GB")));

        System.out.println(
                "wildcard lookup=" +
                Locale.lookupTag(
                        Locale.LanguageRange.parse("*"),
                        offered));

        System.out.println(
                "en-only lookup=" +
                Locale.lookupTag(
                        Locale.LanguageRange.parse("en"),
                        List.of("en-US")));

        System.out.println(
                "en-only filter=" +
                Locale.filterTags(
                        Locale.LanguageRange.parse("en"),
                        List.of("en-US")));
    }
}
```

```bash
javac -encoding UTF-8 LookupDemo.java
java LookupDemo
```

```text
lookupTag fallback=zh-Hant
lookup locale=zh-Hant
second choice=en-US
wildcard lookup=null
en-only lookup=null
en-only filter=[en-US]
```

Interpretation:
- `zh-Hant-TW` is absent, but `zh-Hant` is present → selects `zh-Hant`.
- If `offered` only contains `zh-Hans-CN` and English variants, preference `zh-Hant-TW` finds no matching script; the next preference `en-US` is chosen.
- `*` is a wildcard meaningful in filtering, but **produces no best match** in lookup.
- In lookup, `en` does not automatically become `en-US`; the application needs **its own fallback policy** if it wants to pick a regional locale from a language-only preference.
- This example demonstrates that `Locale.filter(...).get(0)` and `Locale.lookup(...)` **are not equivalent ways of writing the same thing**.

## 11. `lookupTag` returns String, `lookup` returns Locale or null

`Locale.lookup(priority, locales)`:
- 2nd parameter is `Collection<Locale>`.
- Result is a **`Locale`** or **`null`** if there is no match.
- Does not automatically return `Locale.getDefault()`; the caller decides fallback.
- Does not verify that actual translation resources exist (you must pass the real supported Locales).

`Locale.lookupTag(priority, tags)`:
- 2nd parameter is `Collection<String>`.
- Result is the selected **String tag**, **preserving original casing**.
- Returns **`null`** if there is no match.
- If multiple tags match equally, iteration order can affect the choice; prefer an input list with a stable order.

Safe pattern:

```java
Locale selected =
        Locale.lookup(priorities, supportedLocales);

if (selected == null) {
    selected = applicationFallback;
}
```

This is a snippet inside a method where `priorities`, `supportedLocales`, and `applicationFallback` are properly declared. The fallback should be **a locale actually supported by the application**; do not unconditionally use `Locale.getDefault()` because the server's timezone/region and deployment host language may differ from the intended experience.

If `filter` returns an empty List, use `isEmpty()`; **do not** check `filter(...) == null`. If `lookup` returns null, check explicitly before calling `toLanguageTag()` or `getLanguage()`.

## 12. What choices does FilteringMode offer?

`Locale.FilteringMode` (Java 8+) has **five values**:

| Mode | Behavior |
| --- | --- |
| `AUTOSELECT_FILTERING` | Default: if all ranges are basic, uses basic; if any extended range is present, selects extended |
| `EXTENDED_FILTERING` | Applies **extended filtering** regardless of whether ranges are basic or extended |
| `IGNORE_EXTENDED_RANGES` | Uses basic filtering and **ignores** extended ranges |
| `MAP_EXTENDED_RANGES` | Maps extended ranges to basic ranges before filtering |
| `REJECT_EXTENDED_RANGES` | Throws `IllegalArgumentException` if the priority list contains an extended range |

Default:

```java
Locale.filterTags(priority, tags)
```

is equivalent to:

```java
Locale.filterTags(
        priority, tags,
        Locale.FilteringMode.AUTOSELECT_FILTERING)
```

The same applies to `Locale.filter`. These modes are **not** sort modes or default-locale selection rules. They change **the matching algorithm type** for basic/extended language ranges.

**Note**: `IGNORE_EXTENDED_RANGES` does not return null when no matching ranges remain; `filterTags` still returns an **empty List**. `REJECT_EXTENDED_RANGES` throws an exception rather than returning "null".

## 13. Extended filtering: differs from basic in wildcards and intermediate subtags

For example, range **`de-DE`** is a basic range. Basic filtering typically only matches `de-DE` and `de-DE-1996`, **not** `de-Latn-DE`, because `Latn` sits between `de` and `DE`.

Extended filtering can match tags with an intervening script when comparing `de-DE`, because the extended mechanism searches for non-wildcard subtags in order while skipping intermediate subtags per the rules. Range `de-*-DE` explicitly expresses allowing a wildcard position between language and region.

Example tree:

```text
de
de-DE
de-Deva
de-Deva-DE
de-Latn-DE
de-DE-1996
de-Latn-DE-1996
en-US
```

With `de-*-DE`:
- `AUTOSELECT_FILTERING` detects the extended range and chooses extended.
- `EXTENDED_FILTERING` also uses extended.
- `IGNORE_EXTENDED_RANGES` drops the `de-*-DE` range, yielding no matches in an example with only that range.
- `MAP_EXTENDED_RANGES` converts `de-*-DE` into `de-DE` and runs basic filtering.
- `REJECT_EXTENDED_RANGES` rejects the input with an exception.

**Do not implement extended matching yourself with a simple String regex**: RFC 4647 defines specific rules for subtags, wildcards, singleton extensions, and ordering; custom code easily diverges from JavaDoc.

## 14. Program 3 — all five FilteringModes

Create `FilteringModeDemo.java`:

```java
import java.util.*;

public class FilteringModeDemo {
    public static void main(String[] args) {
        List<String> tags = List.of(
                "de", "de-DE", "de-Deva",
                "de-Deva-DE", "de-Latn-DE",
                "de-DE-1996", "de-Latn-DE-1996",
                "en-US");

        List<Locale.LanguageRange> priority =
                Locale.LanguageRange.parse("de-*-DE");

        for (Locale.FilteringMode mode :
                Locale.FilteringMode.values()) {

            try {
                System.out.println(
                        mode + "=" +
                        Locale.filterTags(
                                priority, tags, mode));
            } catch (IllegalArgumentException ex) {
                System.out.println(
                        mode + "=IllegalArgumentException");
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 FilteringModeDemo.java
java FilteringModeDemo
```

```text
AUTOSELECT_FILTERING=[de-DE, de-Deva-DE, de-Latn-DE, de-DE-1996, de-Latn-DE-1996]
EXTENDED_FILTERING=[de-DE, de-Deva-DE, de-Latn-DE, de-DE-1996, de-Latn-DE-1996]
IGNORE_EXTENDED_RANGES=[]
MAP_EXTENDED_RANGES=[de-DE, de-DE-1996]
REJECT_EXTENDED_RANGES=IllegalArgumentException
```

`MAP_EXTENDED_RANGES` **cannot** be assumed to mean "keep all candidates containing de and DE anywhere"; it strips `*` to form basic range `de-DE`, so `de-Latn-DE` does not match in basic mode. `AUTOSELECT` with an extended range matches `de-Latn-DE`.

All methods/enums used in this program belong to Java 8+, except `List.of` (Java 9+). If Java 8 compilation is needed, replace `List.of` with `Arrays.asList`; the `Locale` methods remain unchanged.

## 15. Why is `AUTOSELECT_FILTERING` not always Basic?

Many people assume that because `filterTags` JavaDoc mentions *basic filtering*, the default overload always uses basic. In fact, JavaDoc states that **the default is equivalent to `AUTOSELECT_FILTERING`**:
- **All ranges are basic** → basic filtering.
- **At least one extended range is present** → extended filtering for the list.

This means a request header containing a non-standalone wildcard can change the matching mode for other ranges in the same list. If your application only permits basic ranges due to protocol constraints or operational safety, consider **`REJECT_EXTENDED_RANGES`** to catch violations instead of silently switching to extended.

Policy example:

```java
List<String> accepted = Locale.filterTags(
        priority,
        supportedTags,
        Locale.FilteringMode.REJECT_EXTENDED_RANGES);
```

This is a snippet inside a method with existing variables. It is **not a mandatory recommendation for every HTTP Accept-Language**: HTTP can handle basic or extended ranges appropriately, so the application must decide its policy per contract. `REJECT` is useful when input is constrained to basic syntax only.

Another point: `lookup`/`lookupTag` **do not accept `FilteringMode`**; do not try to force `MAP_EXTENDED_RANGES` into lookup when no such overload exists.

## 16. Parse: from header to weighted priorities

`Locale.LanguageRange.parse` (Java 8+) accepts:
- `"ja,en;q=0.4"`;
- `"Accept-Language: ja,en;q=0.4"`;
- `"fr-CA,en-US;q=0.8,fr;q=0.4"`.

The default weight is `MAX_WEIGHT` = 1.0; minimum is `MIN_WEIGHT` = 0.0. `getRange()` returns the range canonicalized as stored by Java; `getWeight()` returns the weight.

**Subtle points**:
1. Parsing **only checks syntax**; it does not verify that translation files exist for that language or that the region code is genuinely supported.
2. `parse` orders ranges by weight/priority. Do not re-sort alphabetically because that corrupts preference order.
3. If a range repeats, per JavaDoc only the **first occurrence** is kept in the priority list; weights are not summed or averaged.
4. `parse` may **expand equivalents** based on the IANA Language Subtag Registry, e.g., from legacy code `iw` (Hebrew) to `he`.
5. Region/script codes follow BCP 47. Do not rely on a hardcoded custom table assuming Java will always match it identically.

If the client header is invalid (bad weight, bad range), `parse` throws `IllegalArgumentException`. You need an API-level policy to return an error response, treat the header as absent, or fall back; do not let one malformed request crash overall request handling unexpectedly.

## 17. Program 4 — q weights, duplicates, and aliases

Create `LanguageRangeDemo.java`:

```java
import java.util.*;

public class LanguageRangeDemo {
    public static void main(String[] args) {
        List<Locale.LanguageRange> p =
                Locale.LanguageRange.parse(
                        "Accept-Language: " +
                        "fr-CA,en-US;q=0.8,fr;q=0.4");

        for (Locale.LanguageRange range : p) {
            System.out.printf(
                    Locale.ROOT,
                    "%s=%.1f%n",
                    range.getRange(),
                    range.getWeight());
        }

        List<Locale.LanguageRange> duplicates =
                Locale.LanguageRange.parse(
                        "en-US;q=0.7,en-US;q=0.2,fr");

        System.out.println(
                "duplicates=" +
                duplicates.stream()
                        .map(x -> x.getRange()
                                + ":" + x.getWeight())
                        .toList());

        List<Locale.LanguageRange> aliases =
                Locale.LanguageRange.parse(
                        "iw,en-US;q=0.7");

        System.out.println(
                "aliases=" +
                aliases.stream()
                        .map(Locale.LanguageRange::getRange)
                        .toList());

        try {
            Locale.LanguageRange.parse("en;q=1.1");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "bad-q=IllegalArgumentException");
        }

        try {
            Locale.LanguageRange.parse("en-!");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "bad-range=IllegalArgumentException");
        }
    }
}
```

```bash
javac -encoding UTF-8 LanguageRangeDemo.java
java LanguageRangeDemo
```

```text
fr-ca=1.0
en-us=0.8
fr=0.4
duplicates=[fr:1.0, en-us:0.7]
aliases=[iw, he, en-us]
bad-q=IllegalArgumentException
bad-range=IllegalArgumentException
```

Interpretation:
- `fr-CA` is stored as range `fr-ca` with default q 1.0.
- `fr` with q=0.4 is placed after `en-us` with q=0.8, regardless of its position in the input string.
- Duplicate `en-US` keeps only the first range (q=0.7), while unweighted `fr` has q=1.0.
- `iw` is the legacy Hebrew code; the parser can insert the equivalent `he` from the registry.
- q=1.1 is outside the valid range; `en-!` has invalid syntax; both throw `IllegalArgumentException`.

**Alias results can depend on the registry data bundled with the JDK.** If your application checks translations by name or requires long-term exact output, test on the target deployment JDK, use current standard tags, and avoid assuming every specific alias is always present across all runtimes.

## 18. Weight `q=0`, wildcard `*`, and application choices

Common questions:

**What if q=0?** Under weighted matching, `q=0` is not a positive preference. Tested on the current JDK:
```java
Locale.filterTags(
        Locale.LanguageRange.parse("en;q=0"),
        List.of("en", "en-US", "fr")); // []
```

```java
Locale.lookupTag(
        Locale.LanguageRange.parse("en;q=0"),
        List.of("en", "en-US", "fr")); // null
```

These are JDK 17+ snippets due to `List.of`. In an HTTP environment, understand `Accept-Language` semantics and your application's resource policy; do not use q=0 to mark high priority or as a forced fallback.

**What if only wildcard `*` is given?**
- `filterTags(parse("*"), tags)` can return all candidate tags (filtered by Java).
- `lookupTag(parse("*"), tags)` returns null because a standalone wildcard is ignored in lookup.

**What if no header is sent?** Do not pass `null` or `""` to `parse` unhandled; choose the app's fallback policy. If the caller sends a syntactically ill-formed header, decide whether to reject or fall back per the API contract. The application may log raw headers for debugging with safeguards against sensitive data, but should not rely on parsing alone to sanitize all dangerous input.

Wildcard **does not** mean "translate into any language and pick the closest"; it only governs matching against an existing set of supported tags.

## 19. Case-insensitive matching and duplicate tags

RFC 4647 matching is **case-insensitive** for language tags, but `Locale.filterTags` and `lookupTag` **preserve the original casing** of the selected String result.

Example candidates:
```text
de-ch
de-CH
de-DE
en-US
```

When filtering range `de`, `de-ch` and `de-CH` are considered a duplicate matching tag differing only in case. JavaDoc specifies that the **first encountered tag** is retained. When matching `de-CH`, `lookupTag` also returns the first encountered form, e.g., `de-ch`.

This matters if catalog tags are stored as Strings:
- Use an ordered collection, such as `List`, for deterministic results.
- Do not rely on `HashSet` iteration order to decide which tag wins in case-duplicate/tie scenarios.
- At the application level, **normalize catalog tags once** (for example via `Locale.forLanguageTag(...).toLanguageTag()` when valid) and avoid duplicates.
- Do not rely solely on case-sensitive `equals` when the protocol specifies case-insensitive matching.

With `List<Locale>`, `Locale` objects already carry structured language/script/region fields; printing `toLanguageTag` typically yields the BCP 47 normalized form. `Locale.filter` returns **`Locale`**, not the original raw input String casing.

## 20. Program 5 — case, duplicates, and lookupTag

Create `CaseAndDedupDemo.java`:

```java
import java.util.*;

public class CaseAndDedupDemo {
    public static void main(String[] args) {
        List<String> tags = List.of(
                "de-ch", "de-CH", "de-DE", "en-US");

        List<Locale.LanguageRange> range =
                Locale.LanguageRange.parse("de");

        System.out.println(
                "filterTags=" +
                Locale.filterTags(range, tags));

        List<Locale> locales = tags.stream()
                .map(Locale::forLanguageTag)
                .toList();

        System.out.println(
                "filter locales=" +
                Locale.filter(range, locales)
                        .stream()
                        .map(Locale::toLanguageTag)
                        .toList());

        System.out.println(
                "lookupTag preserves case=" +
                Locale.lookupTag(
                        Locale.LanguageRange.parse("de-CH"),
                        tags));

        System.out.println(
                "lookupTag no exact de=" +
                Locale.lookupTag(range, tags));
    }
}
```

```bash
javac -encoding UTF-8 CaseAndDedupDemo.java
java CaseAndDedupDemo
```

```text
filterTags=[de-ch, de-DE]
filter locales=[de-CH, de-DE]
lookupTag preserves case=de-ch
lookupTag no exact de=null
```

`filterTags` chooses `de-ch` because it is the variant appearing first in the input list. `filter` receives two Locale objects created from `de-ch` and `de-CH`, deduplicates them, and prints normalized `de-CH`. `lookupTag` looks up range `de-CH` and returns the preserved input casing `de-ch`.

The last line further illustrates the difference between filter and lookup: range `de` filters `de-ch` and `de-DE`, but lookup does not promote a short range `de` to regional tag `de-CH` when no standalone `de` tag exists.

## 21. Building locale negotiation for a web application

Safe steps:
1. The application defines a **supported locale catalog** that genuinely has resources; e.g., `vi-VN`, `en-US`, `en-GB`, `fr-FR`.
2. Choose a **fallback locale** guaranteed to be in the catalog, e.g., `vi-VN`.
3. Read the `Accept-Language` header if provided by the request; enforce length and format limits per HTTP/framework standards.
4. Use `Locale.LanguageRange.parse` to build the priority list.
5. Use `Locale.lookup` to **select a single locale** if that is the application's policy.
6. If lookup returns null, use the defined fallback. You may apply a **custom policy** if the product wants to choose a region within the same language (but do not describe that as automatic `lookup` behavior).
7. Only after selecting a valid locale should you invoke `ResourceBundle`/formatting/rendering.
8. If response caches/CDNs depend on the header, design appropriate cache keys and `Vary: Accept-Language` to avoid serving the wrong language response.
9. Consider whether user-selected preferences in account/URL should **take precedence over the header** per product rules.
10. Log unmatched cases without unboundedly logging raw headers from untrusted requests.

**Do not take the supported list from `Locale.getAvailableLocales()` and assume every locale known to the JVM has translations in your application.** The JDK's locale set reflects locale data providers, not your product's resource bundles. Always source the supported list from your actual language catalog.

## 22. Program 6 — filtering, selection, and fallback for a web page

Create `LocaleNegotiationDemo.java`:

```java
import java.util.*;

public class LocaleNegotiationDemo {
    static Locale choose(
            String raw,
            List<Locale> supported,
            Locale fallback) {

        List<Locale.LanguageRange> priorities =
                Locale.LanguageRange.parse(raw);

        Locale best = Locale.lookup(
                priorities, supported);

        return best != null ? best : fallback;
    }

    public static void main(String[] args) {
        List<Locale> supported = List.of(
                Locale.forLanguageTag("vi-VN"),
                Locale.forLanguageTag("en-US"),
                Locale.forLanguageTag("en-GB"),
                Locale.forLanguageTag("fr-FR"));

        String header =
                "fr-CA,en-GB;q=0.9,vi-VN;q=0.8";

        List<Locale.LanguageRange> priority =
                Locale.LanguageRange.parse(header);

        System.out.println(
                "filtered=" +
                Locale.filter(priority, supported)
                        .stream()
                        .map(Locale::toLanguageTag)
                        .toList());

        System.out.println(
                "selected=" +
                choose(
                        header,
                        supported,
                        Locale.forLanguageTag("vi-VN"))
                        .toLanguageTag());

        System.out.println(
                "fallback=" +
                choose(
                        "ja-JP,de-DE",
                        supported,
                        Locale.forLanguageTag("vi-VN"))
                        .toLanguageTag());

        System.out.println(
                "all-no=" +
                Locale.filterTags(
                        Locale.LanguageRange.parse("ja"),
                        List.of("vi-VN", "en-US"))
                        .isEmpty());
    }
}
```

```bash
javac -encoding UTF-8 LocaleNegotiationDemo.java
java LocaleNegotiationDemo
```

```text
filtered=[en-GB, vi-VN]
selected=en-GB
fallback=vi-VN
all-no=true
```

Explanation:
- The server has `fr-FR` while the user wants `fr-CA`. Basic filtering does not treat those two locales as a match; `fr-FR` does not appear in `filtered`.
- `en-GB` is a matching candidate at q=0.9; `vi-VN` also matches at q=0.8.
- `Locale.lookup` selects `en-GB`.
- When the user only wants Japanese/German and the server has no matching candidate, `lookup` returns null; `choose` applies the product fallback `vi-VN`.
- `all-no=true` confirms that unmatched filtering returns an empty List.

**Demo limitations:** `choose` assumes the raw header has valid syntax and the fallback is in the supported list. Production APIs must handle empty/malformed headers, supported catalog validation, app-specific preferences, and caching policy. Do not casually use `Locale.getDefault()` to fill gaps because the JVM default may differ across deployment environments.

## 23. What if we only support `en-US` and the user only sends `en`?

This is the most common scenario in applications with region-specific language resources.

```java
List<String> tags = List.of("en-US");
List<Locale.LanguageRange> languageOnly =
        Locale.LanguageRange.parse("en");

System.out.println(
        Locale.filterTags(languageOnly, tags));
System.out.println(
        Locale.lookupTag(languageOnly, tags));
```

This is a JDK 17+ snippet; output:
```text
[en-US]
null
```

**Do not explain this** as lookup "automatically choosing en-US because en partially matches"; lookup is a different algorithm from filtering. There are three clear options for the application:
- **Policy 1:** also store a generic `en` resource locale in the supported catalog if exact generic English lookup is desired.
- **Policy 2:** define an **explicit language-to-default-region mapping**, e.g., `en → en-US`, handled before/or after matching; this is a product rule and must be tested.
- **Policy 3:** select a fixed supported fallback regardless of the language-only preference.

If you need a compromise such as "if there is an English region candidate, select it", you may consider `filter` as a fallback step when lookup returns null, **but you must define precedence** and avoid letting collection order dictate the choice among multiple variants. Do not swap `lookup` for `filter(...).get(0)` without documenting the semantic change.

## 24. `Locale.forLanguageTag`, `Locale.Builder`, and tag validation

There are three distinct goals:
1. **Parse a tag** into a Locale: `Locale.forLanguageTag("zh-Hant-TW")`.
2. **Build a Locale with per-field syntax checking**: `new Locale.Builder().setLanguageTag("zh-Hant-TW").build()`.
3. **Match preferences** against an offered catalog: `Locale.filter`/`lookup`.

`Locale.forLanguageTag` may handle certain incomplete inputs by ignoring invalid parts per contract, so if you need **fail-fast syntax checking** for admin-configured supported tags, consider `Locale.Builder` (which throws `IllformedLocaleException` on syntactically invalid tags). Also note that being **syntactically well-formed** does not guarantee the language/region is registered or that translation resources exist.

Do not use `Locale.toString()` to emit BCP 47 tags: from a selected `Locale`, use `toLanguageTag()`. In Java 8, `new Locale("en","US")` was common and still exists on older runtimes, but modern JDK docs recommend **`Locale.of(...)`** for direct construction in newer releases; `Locale.of` was added after Java 8. For portable Java 8+ code and proper BCP 47 representation, `Locale.forLanguageTag` is a good choice.

**Version note:** Some legacy `Locale` constructors are marked deprecated in modern JDKs; this lesson does not rely on them. The matching methods taught here are **not deprecated** per Java SE 26 documentation.

## 25. LanguageRange.parse has automatic alias expansion

Input `iw` (the legacy Hebrew code) can be expanded by the parser to `he` based on IANA equivalence data. For instance, `LanguageRangeDemo` printed:

```text
aliases=[iw, he, en-us]
```

This has a practical benefit: users or legacy systems may send a historical language range while the supported catalog uses current tags; matching can find the equivalent without you maintaining a conversion table manually.

However, do not confuse this:
- "Parser expands equivalents" **does not mean** it automatically translates resources.
- "Some codes have aliases" **does not mean** every language has synonyms expanded automatically.
- "Equivalent language code" **does not mean** `fr-CA` and `fr-FR` are the same locale.
- "Matching syntax" **does not mean** Java validates country existence in IANA exhaustively.
- "JDK data" can change across versions; test if your project depends on an exact expansion list.

If the product needs custom mappings, `Locale.LanguageRange.mapEquivalents(priority,map)` and `parse(ranges,map)` allow custom mapping. Only add a map when there is a concrete business requirement, and check duplicates/weights; do not modify aliases without understanding how Java already expands them.

## 26. Ordered results are not a "cultural closeness" ranking

`filter`/`filterTags` sort by the priority/weight of the language ranges. `lookup`/`lookupTag` pick according to preference order and truncation. Both perform **BCP 47 substring/subtag matching per RFC 4647**, not machine learning to measure "language similarity" or geographic proximity.

For example, `pt-PT` and `pt-BR` are both Portuguese in different regions; translation compatibility depends on the domain. RFC 4647 does not evaluate cultural differences, date formatting, decimals, or legal policies. If you only have one regional locale and want to fall back to another region of the same language, **explicitly define** the fallback order and verify the resources are appropriate.

Another trap: seeing `filterTags` return an ordered List and taking the first element as the **best match**. That result may fit a **custom policy**, but it is **not the RFC 4647 `lookupTag` result** in all cases, as the `en` range example proved.

With multiple equal-priority candidates, provide an application-defined ordered `List`. `HashSet` or unordered collections can make case-duplicate/first-matching-tag selection vary across runs.

## 27. Empty results, null, exceptions, and fallback

Scenario table:

| Scenario | Behavior | Application handling |
| --- | --- | --- |
| `filter` has no match | Empty `List<Locale>` | `isEmpty()` / show no options |
| `filterTags` has no match | Empty `List<String>` | `isEmpty()` |
| `lookup` has no match | `null` | Fallback locale from catalog |
| `lookupTag` has no match | `null` | Fallback tag from catalog |
| `parse` sees invalid q or range | `IllegalArgumentException` | Reject or fall back per contract |
| `REJECT_EXTENDED_RANGES` sees extended range | `IllegalArgumentException` | Report policy / accept basic ranges only |
| `filter`/`lookup` receives null collection | `NullPointerException` | Validate input first |
| Supported catalog is empty | No matches | Policy must handle missing resources/config |
| Header not provided | Do not call `parse(null)` | Use user preference / app default |
| Catalog has case-duplicate tags | Deduplicated; keeps first case with `filterTags` | Normalize catalog and order |

Questions to decide **before coding**: Fall back to "application default", "browser locale", "user profile", or "first supported"? Every option is a **product rule**, not something `Locale.lookup` infers on its own.

Be careful with **malformed headers**: "silently fall back" may be reasonable for a public website, whereas a strict-contract API may return an error. The same header can pass through different proxies/frameworks; code must have integration tests.

## 28. HTTP Accept-Language does not override explicit user preferences

The client header is a useful hint, yet users may choose a specific language inside the application. A commonly considered policy order is:
1. **Explicit choice** in an authenticated profile/URL/cookie.
2. **`Accept-Language`** when no explicit choice exists.
3. **Application fallback locale** when there is no match.

This is an **example policy**, not a mandatory Java rule. If the product specifies otherwise, follow that specification.

For response caching, locale-dependent pages may require a cache key containing the selected locale and a **`Vary: Accept-Language`** header if the content actually depends on the header and HTTP caching is used. If user profile affects content, caching has additional constraints. Do not simply use a single language-agnostic cache entry for all users.

Some HTTP APIs only accept languages by language code rather than region. Define the real `supportedTags` set and optionally build a custom fallback layer, but **do not use matching as a security validation mechanism**. Headers are external input requiring reasonable length limits, parse try/catch, and avoiding unbounded logging.

## 29. Comparison with ResourceBundle fallback

`ResourceBundle.getBundle(baseName,locale)` has its own **candidate locale and fallback mechanism** to find properties/resources. It is **not identical** to `Locale.lookup` or `Locale.filter`.

For instance, suppose there is a `messages_en_US.properties` bundle and a request for `en`. `Locale.lookupTag(parse("en"), List.of("en-US"))` can return `null`; `ResourceBundle` has its own candidate/fallback rules for finding resources by name and default locale. If you run `Locale` matching before `ResourceBundle`, you must understand **both layers of logic** and not assume `lookup` has guaranteed that a resource file exists.

A sound workflow:
- Declare **supported locales** from the resources you actually deploy.
- Negotiate a `Locale` based on the supported list and policy.
- Use the selected `Locale` to load the `ResourceBundle`.
- Test "does the bundle exist for that exact locale?" and "resource fallback" separately.
- Do not assume that because JVM `getAvailableLocales()` includes a locale, the application provides content for it.

This is also why it is good practice to separate a `negotiateLocale(request, supported)` service from resource loading/formatting code. Product policy changes become easier to review, and matching tests do not require booting the entire application.

## 30. Java 8 and modern JDK compatibility

| API/syntax | Java 8 | Modern Java 17+ |
| --- | --- | --- |
| `Locale.filter` / `Locale.filterTags` | Yes | Still supported |
| `Locale.lookup` / `Locale.lookupTag` | Yes | Still supported |
| `Locale.LanguageRange.parse` | Yes | Still supported |
| `Locale.FilteringMode` | Yes | Still supported |
| `Locale.forLanguageTag` / `toLanguageTag` | Yes | Still supported |
| `Locale.Builder` | Yes | Still supported |
| `Arrays.asList` | Yes | Yes |
| `List.of` | No | Yes (Java 9+) |
| `Stream.toList` | No | Yes (Java 16+) |
| `Locale.of("en","US")` | No | Yes in newer JDKs (Java 19+) |
| Legacy Locale constructors | Yes | Some deprecated; prefer factories/tags |

The six programs in this lesson use `List.of`/`Stream.toList`, so they compile with **JDK 17+**, while all **topic-relevant APIs are Java 8-compatible**. To port the examples to Java 8:
- `List.of(a,b)` → `Arrays.asList(a,b)`.
- `stream.toList()` → `stream.collect(Collectors.toList())`.
- Do not call `Locale.of(...)` if targeting Java 8.
- Keep `Locale.forLanguageTag`, `LanguageRange.parse`, and the matching methods unchanged.

Newer JDK updates to locale data/CLDR can alter some display data or aliases, so if exact output is a system requirement, test on the target JDK rather than assuming all JVMs print identical region names.

## 31. Performance, caching, and thread safety

**`Locale` objects and matching results do not need to be recomputed for every line of text.** For a request with a language header, typically parse/lookup **once against the supported catalog**, store the selected `Locale` in the request context, and reuse it across all formatting/rendering steps.

Practices:
- Keep `List<Locale> supported` stable and immutable, or protect it from concurrent mutation.
- Cache negotiation results only if needed, and ensure the cache key includes all affecting variables: raw/canonical preferences, supported list version, policy version.
- Do not cache unboundedly by untrusted raw headers; attackers can send countless distinct headers causing memory growth.
- Do not mutate a shared supported-locales `ArrayList` while other requests are matching.
- Do not turn `Locale.setDefault` into a per-request locale selector; it is **global JVM state**, causing threads/requests to interfere with one another.
- Prefer passing `Locale` explicitly to formatters, `ResourceBundle`, and business logic.
- With a small number of supported locales, parse/filter cost is rarely the bottleneck; **measure before introducing a complex caching layer**.

Do not use an unordered `HashSet` when case-duplicate/first-match selection must be deterministic. Normalize and fix the catalog order at application startup.

## 32. Locale matching testing checklist

**Basic tests**:
- Range `fr` matches `fr-CA`/`fr-FR` via `filter`.
- Range `en` matches `en-US` via `filterTags`, whereas `lookupTag` can return null if exact `en` is missing.
- Priorities with different `q` values produce the expected filter order.
- Parsing headers with and without the `Accept-Language:` prefix.
- Parsing duplicate ranges keeps only the first occurrence.
- Legacy/current aliases are handled properly on the target JDK.

**Advanced tests**:
- `de-*-DE` under all five `FilteringMode` values.
- `REJECT_EXTENDED_RANGES` throws `IllegalArgumentException`.
- `lookup` tries truncation `zh-Hant-TW → zh-Hant`.
- Unmatched `lookupTag` returns null; unmatched `filterTags` returns an empty List.
- Wildcard `*` behaves differently in filtering and lookup.
- Case-duplicate tags: input order can affect which casing is preserved.
- Headers with q=0, invalid q, invalid range; error/fallback policy.
- Empty supported catalog, duplicates, or missing fallback.
- Is user profile preference prioritized per product policy?
- Do JDK/locale data changes alter alias lists or formatting?
- Does caching properly isolate results by language?
- No global `Locale.setDefault` usage in request handlers.

A good test suite should assert **matching results per standard and business policy**, not merely check that code runs without throwing exceptions. This lesson provides six programs covering basics, lookup, modes, parsing, case/dedup, and negotiation.

## 33. Common errors and how to avoid them

| Mistake | Why is it wrong? | How to fix |
| --- | --- | --- |
| Calling `Locale.lookup` expecting a List | API returns **one** Locale or null | Distinguish lookup vs filter |
| Calling `Locale.filter` and checking for null when unmatched | API returns an **empty List** | `isEmpty()` |
| Calling `lookupTag` with `Collection<Locale>` | Parameter requires String tags | Use `lookup` |
| Calling `filterTags` expecting Locale objects | Returns Strings | Use `filter` if Locale is needed |
| Assuming `filter(...).get(0)` always equals `lookup` | Different algorithms | Choose the exact RFC 4647 behavior needed |
| Assuming `lookup` of `en` automatically picks `en-US` | Lookup is not prefix filtering | Explicit fallback mapping |
| Using `String.startsWith("en")` | Does not respect subtag boundaries/modes | Use Locale matching |
| Using `Locale.toString()` as a BCP 47 tag | Often contains `_` | `toLanguageTag()` |
| Using `en_US` as a BCP 47 header | BCP 47 uses `-` | `en-US` |
| Not parsing `q` | Produces wrong preference order | `LanguageRange.parse` |
| Sorting priorities alphabetically | Loses weights/priority | Preserve LanguageRange list order |
| Averaging duplicate q values | Java parse keeps first occurrence | Understand `parse` contract |
| Treating `*` in lookup as "pick anything" | Standalone wildcard is ignored | Separate fallback policy |
| Treating q=0 as high priority | Wrong weight semantics | Handle per semantics and policy |
| Using extended ranges with `REJECT` without catching | Throws IllegalArgumentException | Catch/block input |
| Thinking `IGNORE_EXTENDED_RANGES` returns null | Filter always returns a List | Expect [] |
| Choosing `MAP_EXTENDED_RANGES` thinking middle wildcard remains | Converts to basic | Understand mapping `de-*-DE → de-DE` |
| Thinking `AUTOSELECT` is always basic | Extended range present → extended | Choose mode intentionally |
| Thinking matching is case-sensitive | RFC matching is case-insensitive | Use standard APIs |
| Thinking `filterTags` lowercases output | Preserves casing of first matched tag | Normalize catalog if needed |
| Using HashSet input when deterministic first case is needed | Unstable iteration order | Ordered List |
| Not handling `lookup == null` | Downstream NPE | Fallback locale |
| Using `Locale.getDefault()` as user language | JVM default does not represent user | Explicit application default |
| Using `getAvailableLocales` as supported translation list | JVM has data, app may lack resources | Actual catalog |
| Treating Locale matching as a translator | Only selects tag/locale | Separate i18n content |
| Calling `Locale.setDefault` per request | Global state causes cross-request effects | Pass Locale explicitly |
| Using `Locale.of` in Java 8 code | Not available in Java 8 | `Locale.forLanguageTag` |
| Using `List.of`/`Stream.toList` when compiling for Java 8 | Newer JDK APIs | `Arrays.asList`/`Collectors.toList` |
| Not limiting client header size | Abuse/memory/cache issues | Limits/validation/fallback |
| Forgetting to vary cache by locale | May serve wrong language | Cache key/Vary per policy |

## 34. Self-check: 22 questions

**1. What candidate type does `Locale.filter` accept?**  
`Collection<Locale>` and returns `List<Locale>`.

**2. What does `Locale.filterTags` return?**  
`List<String>` containing tags matching the preference.

**3. What does `Locale.lookup` return when there is no match?**  
`null`, not an empty List.

**4. What does `Locale.lookupTag` return when there is no match?**  
`null`, without automatically picking an app default.

**5. In which Java version were all four methods introduced?**  
Java 8, and they remain supported.

**6. Which API creates `LanguageRange`s from a header?**  
`Locale.LanguageRange.parse(String)`.

**7. What does `q=0.8` mean?**  
A priority/quality weight of 0.8 in the Language Priority List.

**8. When `q` is omitted, what is the default?**  
1.0.

**9. What does `filterTags(parse("fr"), List.of("fr-CA","fr-FR"))` return?**  
Both `fr-CA` and `fr-FR` under basic filtering.

**10. What does `lookupTag(parse("en"), List.of("en-US"))` return?**  
`null` in this case; lookup does not promote a generic tag to a regional variant.

**11. What about `filterTags(parse("en"), List.of("en-US"))`?**  
Returns `[en-US]`.

**12. `lookupTag(parse("zh-Hant-TW"), List.of("zh-Hant"))`?**  
Returns `zh-Hant` via subtag truncation.

**13. Does wildcard `*` in lookup always pick the first candidate?**  
No; standalone wildcard is ignored.

**14. What is the default filtering mode?**  
`AUTOSELECT_FILTERING`.

**15. If an extended range is present, what does `AUTOSELECT` choose?**  
Extended filtering for the priority list.

**16. What does `IGNORE_EXTENDED_RANGES` return given only `de-*-DE`?**  
An empty List in the example, because the range is ignored.

**17. How does `MAP_EXTENDED_RANGES` handle `de-*-DE`?**  
Converts it to basic `de-DE` and matches in basic mode.

**18. How does `REJECT_EXTENDED_RANGES` handle an extended range?**  
Throws `IllegalArgumentException`.

**19. Does `filterTags` normalize the casing of the input String in its output?**  
No; it preserves the casing of the selected matched tag (for case duplicates, the first one wins).

**20. How does `Locale.forLanguageTag` differ from `LanguageRange.parse`?**  
The former builds one `Locale` from a tag; the latter builds a priority list of ranges for matching.

**21. Why is `Locale.getDefault()` not a mandatory fallback?**  
It is the JVM/deployment default, not necessarily the product's or user's language.

**22. Does Locale matching automatically translate content?**  
No; it only chooses a resource locale/tag from the supported list.

## 35. Summary

- **`Locale.filter`** filters a set of `Locale`s, returning multiple results as `List<Locale>`.
- **`Locale.filterTags`** filters a set of **String language tags**, returning multiple Strings while preserving matched tag casing.
- **`Locale.lookup`** selects the single best `Locale` per RFC 4647 lookup, or `null`.
- **`Locale.lookupTag`** selects a single String tag, or `null`.
- **Filtering and lookup are two different mechanisms**; do not treat `lookup` as taking the first element of `filter`.
- **`Locale.LanguageRange.parse`** converts a priority list/`Accept-Language` into weighted `q` ranges, sorts by priority, and may expand aliases.
- **`FilteringMode` has five options**, notably `AUTOSELECT` using extended when extended ranges are present, `MAP` converting extended to basic, and `REJECT` throwing an exception.
- **Basic filtering** matches prefixes on subtag boundaries; **lookup** progressively truncates more specific ranges, and standalone `*` is ignored.
- **No match:** filter returns an **empty List**, lookup returns **null**. The application is responsible for choosing a fallback locale.
- Matching is **case-insensitive**, while `filterTags`/`lookupTag` preserve original String casing.
- The supported locales set must reflect **actual translations/resources**, not every locale available in the JVM.
- These Java 8 APIs remain supported today. This lesson uses Java 17+ syntax for runnable examples without conflating `List.of`/`Stream.toList` with Java 8.

### Official, currently maintained documentation

- [Oracle Java SE 26 — `Locale`: Locale Matching](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): `filter`, `filterTags`, `lookup`, `lookupTag`, RFC 4647, basic vs extended, result semantics.
- [Oracle Java SE 26 — `Locale.LanguageRange`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.LanguageRange.html): `parse`, `getRange`, `getWeight`, aliases, and `mapEquivalents`.
- [Oracle Java SE 26 — `Locale.FilteringMode`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.FilteringMode.html): all five values and example outcomes.
- [Oracle Java SE 8 — `Locale`](https://docs.oracle.com/javase/8/docs/api/java/util/Locale.html): confirms matching methods have existed since Java 8.
- [RFC 4647 — Matching of Language Tags](https://www.rfc-editor.org/rfc/rfc4647): basic/extended filtering and lookup mechanisms.
- [RFC 5646 — Tags for Identifying Languages](https://www.rfc-editor.org/rfc/rfc5646): BCP 47 tag syntax and subtags.
