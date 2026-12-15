# Normalizing Unicode Before Searching, Comparing, or Storing Keys in Java

## 1. The Practical Problem: Looking Alike Does Not Mean the Same String

A system receiving usernames, product labels, search terms, or identifiers from browsers, phones, and import files can encounter **multiple Unicode representations for visually identical text**. For example, the character `é` can be represented as:

- `U+00E9`: a single code point **LATIN SMALL LETTER E WITH ACUTE**.
- `U+0065 U+0301`: the letter `e` followed by a combining acute accent (**COMBINING ACUTE ACCENT**).

They are **canonically equivalent** under Unicode, yet their representations inside a `String` are not necessarily the same:

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";
System.out.println(composed.equals(decomposed)); // false
~~~

This is a valid Java **snippet** placed inside a method; the full runnable code is in section 7. `String.equals(...)` compares UTF-16 string content and does not perform Unicode normalization automatically. If raw text is stored directly as a key in a `HashMap`, index, or unique-constrained column, equivalent representations can be treated as two different values.

This issue also occurs with Vietnamese: accented vowels such as `ắ`, `ệ`, or `ộ` can take either precomposed character forms or base-letter-plus-combining-marks forms. When coming from different systems, **do not rely on appearance or string length to verify equality**.

**Solution:** define a **normalization policy** for each data domain, apply **the same transformation** at both write time and query time, and compare or index on the normalized result.

~~~text
Input from UI / API / import
         |
         v
   Identify context, data type
         |
         v
 Unified normalization policy
         |
         +--> Original display data (if preserved)
         |
         +--> Canonical/search key
                    |
       +------------+------------+
       |                         |
       v                         v
 Comparison/HashMap         DB index/UNIQUE
       |                         |
       +----------+--------------+
                  |
           Query also normalized
                  |
                  v
              Consistent match
~~~

**Unicode normalization does not automatically replace every kind of comparison.** It resolves Unicode canonical/compatibility equivalence. Case sensitivity, accent-insensitive search, linguistic collation, and confusable-character detection are **independent policies** that must be designed separately.

## 2. Current Java API: `java.text.Normalizer`

Java SE provides the `java.text.Normalizer` class in the `java.base` module, present in Java 17+ and still maintained today.

~~~java
import java.text.Normalizer;

String key = Normalizer.normalize(input, Normalizer.Form.NFC);
boolean alreadyNfc =
        Normalizer.isNormalized(input, Normalizer.Form.NFC);
~~~

This is a **snippet**, assuming `input` is a non-`null` `String`. `normalize(CharSequence, Form)` returns a normalized `String`. `isNormalized(CharSequence, Form)` checks whether the string is already in the selected form. Both require non-`null` source and form; otherwise the API throws `NullPointerException`.

### 2.1. Four Normalization Forms

| Form | Full Name | Effect | When to Consider |
| --- | --- | --- | --- |
| `Normalizer.Form.NFC` | Canonical Decomposition, followed by Composition | Unifies **canonically equivalent** representations, preferring composed form when possible | **Sensible default for natural text, canonical keys, and exact comparison under canonical equivalence** |
| `Normalizer.Form.NFD` | Canonical Decomposition | Decomposes precomposed forms into base letters and combining marks | Mark/code-point processing algorithms, detailed inspection |
| `Normalizer.Form.NFKC` | Compatibility Decomposition, followed by Composition | In addition to canonical equivalence, **folds compatibility distinctions** | Certain identifier or search policies that need width/ligature/compatibility folding |
| `Normalizer.Form.NFKD` | Compatibility Decomposition | Canonical and compatibility decomposition | Internal processing when component breakdown is required |

`NFC` and `NFD` preserve **canonical equivalence**; `NFKC` and `NFKD` can **lose compatibility distinctions** that users or business logic consider distinct. For example, circled digit `①` can become `1` through `NFKC`; full-width Latin letters can revert to their ASCII counterparts. This is not merely “accent normalization”.

According to Unicode Normalization Forms (UAX #15), choosing a form should be based on the data domain. Unicode recommends **NFC for general text**; NFKC/NFKD are suitable for domains requiring broader matching rules, not as an unconditional replacement for NFC on every field.

### 2.2. Classic Example of the Difference

~~~java
String a = "\u00E9";
String b = "e\u0301";

boolean rawSame = a.equals(b); // false
boolean canonicalSame =
        Normalizer.normalize(a, Normalizer.Form.NFC)
                .equals(Normalizer.normalize(b, Normalizer.Form.NFC));
// true
~~~

The code above is a **snippet** illustrating canonical equivalence, not a program with `main`. If both inputs were normalized to `NFD` instead of `NFC`, this pair would also be equal. The key point is using **the same form** at every comparison site.

For full-width Latin:

~~~java
String fullWidth = "\uFF2A\uFF41\uFF56\uFF41";
boolean withNfc = Normalizer.normalize(
        fullWidth, Normalizer.Form.NFC).equals("Java");   // false
boolean withNfkc = Normalizer.normalize(
        fullWidth, Normalizer.Form.NFKC).equals("Java");  // true
~~~

This illustrates **compatibility normalization**, not a reason to force all proper names or display text to NFKC.

## 3. Properly Define “Equality” Before Writing a Key Function

An application may need several kinds of equivalence:

| Policy | Desired Example | Approach |
| --- | --- | --- |
| **Exact code-unit equality** | Token bytes/code-units, processing audit trail must match strictly | `String.equals` on input string per contract |
| **Canonical equality** | Precomposed `é` equals `e` + combining acute | Same `Normalizer.Form.NFC` or `NFD`, then `equals` |
| **Simple case-insensitive key** | `École` matches `E\u0301COLE` | NFC + case mapping with `Locale.ROOT` + NFC per policy |
| **Full Unicode caseless matching** | `Straße` and `STRASSE` may need to be treated as equivalent | **Unicode full case folding**, not just `toLowerCase` |
| **Compatibility-insensitive matching** | Full-width `Ｊａｖａ` and ASCII `Java` | Choose `NFKC` under an explicit policy |
| **Accent-insensitive search** | `cafe` finds `café` | Separate search/index rule, accounting for language |
| **Locale-aware collation** | Natural word sorting by region/language | `Collator` with locale/strength configuration |
| **Security-sensitive identifier** | Usernames must not spoof each other | Normalization + separate identifier/confusable/allowlist rules |

**No single normalization form implements all of these policies on its own.** For example, `NFC` does not change `A` to `a`; `NFKC` does not resolve all lookalike characters across scripts; `toLowerCase(Locale.ROOT)` is not equivalent to full Unicode case folding.

Before implementing, confirm with business requirements:

1. Are Vietnamese accents a mandatory part of identity? For usernames, `ma` and `má` usually **should not** automatically be treated as the same value.
2. Is uppercase/lowercase distinction meaningful? Internal codes might be case-sensitive; search UI might not.
3. Should full-width characters, ligatures, and circled digits be unified? That is a **compatibility matching** decision, not merely “clean Unicode”.
4. Are there language-specific comparison requirements? For instance, Turkish has special `I/i` rules.
5. Is the string display text, an ID, token, password, path, or signature payload? **Do not apply the same key function to every field**.

## 4. Practical Pipelines for Exact Keys and Search Keys

### 4.1. Choosing a “Canonical Key” Based on NFC

If the requirement is **ignoring Unicode representation differences while preserving canonical content**, the rule is simple:

~~~java
static String canonicalKey(String input) {
    return Normalizer.normalize(input, Normalizer.Form.NFC);
}
~~~

This is a **snippet inside a class importing `java.text.Normalizer`**. The function remains **case-sensitive**, does not fold `cafe` with `café`, and does not alter compatibility characters such as circled numbers.

**Use consistently everywhere:** build the key on insert/update; build the query key on select; build the key on cache lookup; run the same policy in batch imports and other services. If you normalize data on storage but forget to normalize the query, lookups can still fail.

### 4.2. Simple Case-Insensitive Search Key on Java 17+

An example policy for **simple locale-independent** search:

~~~java
static String lookupKey(String value) {
    String canonical = Normalizer.normalize(
            value, Normalizer.Form.NFC);
    return Normalizer.normalize(
            canonical.toLowerCase(Locale.ROOT),
            Normalizer.Form.NFC);
}
~~~

This is a snippet importing `java.util.Locale` and `Normalizer`. The steps:

1. **First NFC:** bring the source into a unified canonical form.
2. **`toLowerCase(Locale.ROOT)`:** perform neutral-locale case mapping, avoiding unexpected results tied to the machine's default locale.
3. **Second NFC:** return the case-mapped result to canonical form when case mapping introduces or alters combining marks.

For instance, `"École"` and `"E\u0301COLE"` produce the same key after this pipeline; yet `"cafe"` and `"café"` **still have different keys**. This is a good option for **simple product matching** when full case folding or linguistic collation is not required.

**Important limitation:** `String.toLowerCase(Locale.ROOT)` **is not Unicode full case folding**. For example, `Straße` and `STRASSE` do not share the same key under this pipeline because lowercasing does not turn `ß` into `ss`. If business logic requires **Unicode-compliant caseless matching** (including 1→n mappings), use a full case-folding mechanism such as `String.equalsFoldCase(...)` on **Java 26+** for direct comparison, or a library providing case-folded keys for Java 17.

**Do not lowercase the display string itself if user casing must be preserved.** Maintain both in parallel:

~~~text
display_text = "École"
lookup_key   = "école"  (NFC + lower ROOT + NFC)
~~~

Having the key differ from display text is intentional. If the product wants to show what the user entered, store the original/display version separately; never blindly use the normalized key as the UI label.

### 4.3. Do Not Confuse Normalize with Trimming or Cleaning Whitespace

`Normalizer.normalize(...)` **does not strip leading/trailing spaces**, collapse whitespace, fix punctuation, or transliterate accented letters into unaccented letters.

If policy requires trimming leading/trailing spaces, add `strip()` at a defined step. If policy requires collapsing “multiple whitespace characters into a single space”, design an explicit rule for allowed whitespace characters rather than assuming `String.trim()`, `strip()`, or a single regex covers all Unicode whitespace (such as NBSP).

This is especially critical for sensitive data: passwords, tokens, signatures, or content where whitespace is significant **must not be arbitrarily stripped or normalized** when their contract demands verbatim comparison.

## 5. Required Properties of a Normalization Policy

A good key-generation function must satisfy essential business properties.

### 5.1. Deterministic and Idempotent

Given the same version, rules, and inputs, a policy must yield the same output. `Normalizer.normalize(s, Form.NFC)` is **idempotent**:

~~~java
String once = Normalizer.normalize(s, Normalizer.Form.NFC);
String twice = Normalizer.normalize(once, Normalizer.Form.NFC);
boolean same = once.equals(twice); // true
~~~

This is a snippet with non-`null` `s`. Idempotence prevents a string from mutating endlessly across system layers. Conversely, a custom pipeline combining multiple transformations must be **explicitly tested for idempotence** rather than assumed idempotent just because `Normalizer` is.

### 5.2. Do Not Collapse More Than Policy Permits

When two original values map to the same key, that is a **policy collision**. For example, `École` and `E\u0301COLE` yielding the same search key is intended. But `①` and `1` becoming equal after `NFKC` can be an **unwanted collision** if the data carries symbolic or technical meaning.

Therefore, choose the form **before real data arrives**, document it as an explicit contract, and write tests for pairs that “must match / must not match”.

### 5.3. Stable Across Services and Over Time

In a multi-service environment, if one service uses NFC, another uses NFKC, and another uses default-locale lowercasing, the same data will generate different keys. You need a **policy version** shared across Java backends, mobile apps, batch imports, migration tools, and indexing systems.

When changing a policy, do not just update one method and deploy: consider legacy data, unique constraints, cache keys, downstream systems, and collision handling. A key persisted in a database is **a physical value with history**; it does not update automatically when application code changes.

## 6. Notes on Unicode Characters and the `String` Model

### 6.1. UTF-16 Code Units, Code Points, and Grapheme Clusters

`String` in Java is a sequence of UTF-16 code units. A Unicode code point outside the BMP can occupy **two `char`s** (a surrogate pair). A symbol the user sees as one character can consist of **multiple code points** (a letter + combining marks or an emoji sequence).

`String.length()` counts code units; `String.codePointCount(...)` counts code points; neither **directly counts grapheme clusters**. Normalization can change the code point count and `String.length()` without changing visual appearance.

For example, `"\u00E9"` has one code point and `"e\u0301"` has two code points, yet after NFC both become the same representation. Do not enforce username length limits using `String.length()` assuming it always equals “visible character count”.

### 6.2. Combining Mark Ordering

Normalization can **reorder combining marks by canonical combining class** and/or compose them with a base character. Do not manually reorder marks by input order or strip marks without understanding Unicode rules.

This matters for Vietnamese because many vowels combine phonetic marks (such as circumflex, horn, breve) with tone marks. `NFC` handles canonical equivalence properly according to Unicode; a custom “alphabet lookup table” easily misses cases.

### 6.3. Normalization Is Not Transliteration

NFC/NFD/NFKC/NFKD **do not convert Hanzi to pinyin, do not turn accented Vietnamese into unaccented Vietnamese, and do not turn every lookalike character into ASCII**. If a product needs a search for “Ha Noi” to find “Hà Nội”, an independent search rule / diacritic folding step is needed, explicitly defining how `đ/Đ`, combining marks, proper names, and other scripts are handled.

Do not strip all accents when storing a **unique key** for personal names if the domain distinguishes accented words. You can create a **search-only auxiliary field** for expanded search while keeping the canonical key strict enough to avoid merging distinct entities.

## 7. Complete Java 17+ Example: Normalizing for Comparison and Lookup

The following example verifies in code:

1. Raw `String.equals` does not treat precomposed `é` and `e + combining acute` as identical.
2. NFC makes equivalent representations equal; normalizing a second time does not change the result.
3. A search key using NFC + `Locale.ROOT` lowercase + NFC lets `École` and `E\u0301COLE` look up the same entry.
4. NFC **does not** fold full-width Latin characters with ASCII; NFKC does.
5. NFKC turns circled digits into ordinary digits, showing compatibility normalization is many-to-one.
6. Accents remain preserved in the simple search key.
7. Lowercasing still **differs** from full Unicode case folding.

Save the file as **`UnicodeKeyDemo.java`**:

~~~java
import java.text.Normalizer;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public class UnicodeKeyDemo {
    private static String nfc(String value) {
        return Normalizer.normalize(
                Objects.requireNonNull(value, "value"), Normalizer.Form.NFC);
    }

    public static String lookupKey(String value) {
        String canonical = nfc(value);
        return nfc(canonical.toLowerCase(Locale.ROOT));
    }

    public static void main(String[] args) {
        String precomposed = "\u00E9";
        String decomposed = "e\u0301";

        System.out.println("Raw equal: " + precomposed.equals(decomposed));
        System.out.println("NFC equal: "
                + nfc(precomposed).equals(nfc(decomposed)));
        System.out.println("NFC idempotent: "
                + nfc(precomposed).equals(nfc(nfc(precomposed))));

        String title = "\u00C9cole";
        String query = "E\u0301COLE";
        System.out.println("Search keys equal: "
                + lookupKey(title).equals(lookupKey(query)));

        String wide = "\uFF2A\uFF41\uFF56\uFF41";
        System.out.println("NFC width equal: " + nfc(wide).equals("Java"));
        System.out.println("NFKC width equal: "
                + Normalizer.normalize(wide, Normalizer.Form.NFKC)
                        .equals("Java"));
        System.out.println("NFKC circled digit equals 1: "
                + Normalizer.normalize("\u2460", Normalizer.Form.NFKC)
                        .equals("1"));

        Map<String, Integer> counts = new HashMap<>();
        counts.merge(lookupKey(title), 1, Integer::sum);
        counts.merge(lookupKey(query), 1, Integer::sum);
        System.out.println("Distinct keys: " + counts.size());
        System.out.println("Matched count: "
                + counts.get(lookupKey("e\u0301cole")));

        System.out.println("Accent is preserved: "
                + !lookupKey("cafe").equals(lookupKey("caf\u00E9")));
        System.out.println("Lowercase is not full case folding: "
                + !lookupKey("Stra\u00DFe").equals(lookupKey("STRASSE")));
    }
}
~~~

This is a **complete standalone** program requiring no external libraries. The `\uXXXX` literals make the source easy to copy and reproduce byte-for-byte in editors/terminals without consistent Unicode configuration; Java translates them into the corresponding Unicode characters while processing the source.

Run in the directory containing the file:

~~~sh
javac --release 17 UnicodeKeyDemo.java
java UnicodeKeyDemo
~~~

**Exact stdout** (compiled/run on JDK 24 with `--release 17`):

~~~text
Raw equal: false
NFC equal: true
NFC idempotent: true
Search keys equal: true
NFC width equal: false
NFKC width equal: true
NFKC circled digit equals 1: true
Distinct keys: 1
Matched count: 2
Accent is preserved: true
Lowercase is not full case folding: true
~~~

### 7.1. Why `Distinct keys: 1`?

The two statements:

~~~java
counts.merge(lookupKey(title), 1, Integer::sum);
counts.merge(lookupKey(query), 1, Integer::sum);
~~~

store into the `HashMap` under **the same normalized key**, so incrementing the counter twice creates only **one key** with a sum of `2`. The line `counts.get(lookupKey("e\u0301cole"))` then queries using the same policy and retrieves `2`.

If raw input were used directly as the key, the two different forms would create two entries even though the user expects to search the same word. When the normalization policy is unified, both insertion and lookup become predictable.

### 7.2. Why Doesn't the Code Use `NFKC` for All Lookups?

The program intentionally demonstrates `NFKC` only **in dedicated comparisons**. If applied indiscriminately without context, both `①` and `1` collapse to a single key, which may be inappropriate for product codes, document versions, or display names. Choosing NFC for canonical keys is a **more conservative** decision for much natural text.

If the application genuinely wants compatibility-insensitive search, create **a separate search key type** with a clearly named policy, constrained data domain, and collision testing. Do not “upgrade” all unique keys from NFC to NFKC without analyzing existing data.

### 7.3. Why Still Use `Locale.ROOT`?

`String.toLowerCase()` with no arguments uses **the JVM's default locale**. For example, the Turkish locale has special mappings for the letter `I`; running the same data on servers with different default locales could produce different keys.

`toLowerCase(Locale.ROOT)` specifies a neutral locale enabling **simple case conversion independent of user configuration**. Yet it is still not equivalent to Unicode full case folding. If a task has genuine linguistic requirements (such as Turkish search), a specific locale or appropriate collation engine may be more accurate than `Locale.ROOT`.

## 8. Choosing the Right Comparison: `equals`, `equalsIgnoreCase`, Case Folding, and `Collator`

### 8.1. `String.equals` After Normalization

With a fixed canonical key, `String.equals(...)` checks **exact normalized key representation**. `HashMap`/`HashSet` use `equals` and `hashCode`, so they work consistently when only **normalized keys** are inserted into those structures.

You do not need `Collator` for simple hash keys if the rule is purely canonical equivalence (NFC) plus explicitly chosen lowercasing. What matters is that both strings pass through **the same function**, not just one side.

### 8.2. `equalsIgnoreCase` Does Not Perform Normalization

`"É".equalsIgnoreCase("e\u0301")` is not a reliable way to handle canonical equivalence. `equalsIgnoreCase` focuses on simple code-point case comparison; **it does not convert strings to NFC/NFD**.

Even if both strings are NFC, `equalsIgnoreCase` rules are also not equivalent to **full Unicode case folding** for one-to-many character mappings. Thus, if you need a stable storage/lookup key, specify an explicit policy rather than putting all expectations on `equalsIgnoreCase`.

### 8.3. Full Case Folding and Java 26+

**Java 26** adds `String.equalsFoldCase(String)` and `String.compareToFoldCase(String)` for comparison using **Unicode full case folding**. This API supports 1→n mappings such as `ß` to `ss` per Unicode rules.

~~~java
boolean equal = "Fu\u00DF".equalsFoldCase("FUSS"); // true on Java 26+
~~~

This is a **snippet specific to Java 26 and later**; it **does not** compile with `javac --release 17`, so it is excluded from the Java 17 sample program. If both canonical equivalence **and** full case folding are needed, normalization must still be handled as a separate defined step when required — **case folding does not replace all normalization**.

If you need to produce **full case-folded key strings** while still targeting Java 17, use an appropriate Unicode library such as ICU4J with an explicit version and contract. Do not hand-roll a few lines of character replacements to mimic full case folding; you cannot reliably cover all mappings and Unicode versions that way.

### 8.4. `Collator` for Linguistic Comparison

`java.text.Collator` is used for **locale-aware comparison and sorting of natural text**, differing from binary key equality:

~~~java
Collator collator = Collator.getInstance(Locale.forLanguageTag("vi"));
collator.setDecomposition(Collator.CANONICAL_DECOMPOSITION);
int order = collator.compare("A", "B");
~~~

This **snippet** requires importing `java.text.Collator` and `java.util.Locale`. The negative/positive/zero result of `order` reflects collation order per configuration. When wanting accent-insensitive matching, consider `Collator.PRIMARY` (specific differences at each strength and locale are governed by collation rules), rather than stripping marks with arbitrary regexes.

**`Collator` is not a permanent storage key encoder.** `CollationKey` can help optimize repeated comparisons within a single collation context, but do not default to serializing/persisting it as an immutable ID or directly comparing keys produced by **different Collators**. Locale/strength/decomposition configuration and provider/runtime are part of the behavior that must be managed.

If DB indexing/sorting uses a database collation, that may be **a different rule system** from Java `Collator`. Ensure business semantics match between application and DB, especially when using unique constraints backed by case-insensitive or accent-insensitive collations.

## 9. Normalizing Before Search

### 9.1. Exact Search Using a Canonical Key

Suppose you have a dataset:

~~~text
raw_title:     "École"
canonical_key: NFC(raw_title)
search_key:    NFC(lowerRoot(NFC(raw_title)))
~~~

When a user sends the query `E + combining acute + COLE`, apply **the same `searchKey`** to the query, then look up the `search_key` index. This is an easily explainable model for simple case-insensitive exact search.

If only prefix/contains search is needed, the flow must still normalize **both document and query** before applying prefix/substring matching; however, specific issues arise:

- Code-unit offsets in the normalized string can differ from offsets in the raw string, so **do not use normalized offsets to highlight UI raw text** without an offset mapping.
- Word tokenization depends on language; NFC does not tokenize words for every language.
- Regexes on normalized strings can match differently than on raw text because combining marks are composed or decomposed.
- Normalized string length can change; query length limits must use a clearly defined measurement basis.

For full-text and multilingual search, it is usually better to let the search engine run its own analyzer/normalizer/tokenizer, and **test compatibility between index-time and query-time analyzers**. Do not treat a lone NFC step as a complete full-text search system.

### 9.2. Accent-Insensitive Search Is a Separate Feature

A product may want the query `"Ha Noi"` to match `"Hà Nội"`. This is **not** what NFC does. You need a secondary search index, for instance with a strategy converting diacritics and language-specific letters into a matchable form.

A common idea is NFD followed by stripping Unicode combining marks; however, do not claim that handles every case:

- Letters such as `đ`/`Đ` are not simply “d + combining mark”, so stripping marks **does not automatically turn them into `d`**.
- Stripping accents can cause two words with different meanings in Vietnamese to become the same search key, increasing false positives.
- If an index is used to **uniquely confirm an identity**, overly aggressive accent folding can create disallowed collisions.
- Search results should be ranked and/or display raw strings, rather than replacing raw display text with folded keys.

Clearly distinguish **search-only matching** from **identifier uniqueness** as two different goals. A product might use an NFC+lower key for uniqueness while adding a secondary expanded index for approximate accent-insensitive search.

## 10. Normalizing Before Comparison and Condition Checks

Beyond search, normalized representation is also critical when:

- Checking whether a label **duplicates** an existing label in a `Set<String>`.
- Comparing values entered from multiple devices before merging.
- Keying in-memory `Map<String, Value>` structures and caches.
- Checking whether imported names match names in the DB.
- Deduplicating file metadata/titles in document-processing tools.

Canonical equivalence comparison pattern:

~~~java
boolean same = Normalizer.normalize(left, Normalizer.Form.NFC)
        .equals(Normalizer.normalize(right, Normalizer.Form.NFC));
~~~

This is a snippet with non-`null` `String`s `left`/`right`; if either side can be `null`, apply a separate policy before calling normalization. Do not “just normalize everything” in domains needing exact code-point distinction, such as digital signature payloads or protocol keys with fixed byte sequences.

### 10.1. Comparing Empty Strings and Null

You must distinguish:

- `null`: missing data.
- `""`: empty string, valid or invalid depending on the field.
- `" "`: ASCII spaces only.
- Other Unicode whitespace: has varied properties.

`Normalizer.normalize(null, ...)` throws `NullPointerException`; do not turn `null` into an empty string unless business rules agree. For unique keys, check null/blank/length per schema before or after normalization as documented, and run **final validation on the canonical representation** before saving.

### 10.2. Validation Before and After Transformation

A safe processing flow typically requires:

1. Check that input data is present and does not exceed raw resource limits.
2. Apply normalization/case mapping according to policy.
3. **Validate the normalized value** for allowed character set, length, format, reserved words, and uniqueness.
4. Store raw/display and canonical key if schema requires both.
5. Ensure all consumers apply the same policy.

Why validate after normalizing? Because transformation can alter representation or expose ASCII/compatibility forms of characters that previously looked different. Yet you must also enforce **raw input limits** to avoid processing huge strings before resource policies apply.

## 11. Normalizing Before Storing Keys in a Database

### 11.1. Schema Pattern Separating Display Value and Key

Database-agnostic schema idea:

~~~sql
CREATE TABLE categories (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(256) NOT NULL,
    name_key VARCHAR(256) NOT NULL,
    UNIQUE (name_key)
);
~~~

This is an **illustrative SQL example**, not bound strictly to any specific database. Choose appropriate actual data types, collation, encoding, indexes, and lengths for your RDBMS. `display_name` is for display; `name_key` is generated using **a versioned normalization policy**.

Example:

~~~text
display_name = "École"
name_key     = "école"
~~~

Both create and update must refresh `name_key`. Exact queries must also normalize the user query with the same key function.

### 11.2. Unique Index Must Prevent Collisions at the Database

Do not merely check:

~~~text
if (!exists(name_key)) insert(...)
~~~

Because two concurrent requests can both see “does not exist” and both insert. **A DB unique index/constraint** is the final layer preventing race conditions. The application must catch uniqueness errors and translate them into an appropriate message.

If the database uses a case-insensitive or accent-insensitive collation, DB comparison/uniqueness may **differ** from Java `String.equals` on the normalized key. Verify:

- Which collation is the DB using to compare `name_key`?
- Is a **binary/code-unit-aware collation** needed so the DB treats keys produced by the application strictly?
- Do the DB and Java agree on folding case, accents, and compatibility?
- Which charset encodes stored input (typically UTF-8 at the DB, though verify)?
- Does the index have a byte length limit differing from Java code unit count?

Do not assume `UNIQUE(name_key)` automatically means “unique per Java policy”; that also depends on DB collation and configuration.

### 11.3. Do Not Use Normalized Display Text as an Immutable ID Without Care

If `name_key` is a **business lookup key**, it can change when names or policies change. A stable row ID (UUID/numeric ID) is usually better for foreign keys, audit trails, and internal URLs. Use normalized names for lookup, while using immutable IDs for entity identity when durability over time is needed.

For values that are already ASCII protocol IDs (standard UUIDs, machine-readable codes with fixed rules), **do not arbitrarily add Unicode normalization** simply because the tool is available. Every ID type must follow its domain's specification.

## 12. Changing Normalization Policy on Existing Data

Suppose a system initially stored raw titles, and later wants to switch to `NFC + toLowerCase(Locale.ROOT) + NFC`. This is a **data and business contract migration**, not just refactoring a function.

Safe workflow:

1. **Freeze the new policy version** (e.g., `lookup-v2`), specifying exact form, locale, case mapping, whitespace, length, and validation conditions.
2. **Compute new keys for all existing data** in a staging table or new column; do not overwrite display text without authorization.
3. **Group collisions by the new key**. For example, two existing names differing only in composed/decomposed form or case may now map to one key.
4. **Resolve collisions by business decision**: merge, rename alias, reject one account, or retain an exception. Do not automatically pick the “first” record when dealing with user identities.
5. **Dual-read or controlled cutover** during rollout: avoid having one service use v1 keys and another use v2 keys, causing inconsistent lookups.
6. **Create the unique index with proper collation** after data has been reconciled; run the migration in DB-appropriate transactions/batches.
7. **Update caches, search indexes, message consumers, and batch jobs**; have rollback/redirect mechanisms if old keys appeared in URLs or integrations.
8. **Monitor metrics:** collision count, uniqueness errors, lookup mismatches, un-reindexed record count.

If you only apply normalization in new middleware without reindexing legacy data, new queries may fail to find keys stored under the old policy. Also do not delete old keys until confirming downstream systems no longer reference them.

## 13. Security: Normalization Reduces Ambiguity but Does Not Prevent Spoofing

Normalization helps eliminate **one class of equivalent representations**. However, it **does not detect all visually similar characters**:

- Latin `a` and a similar-looking character from another script can remain **different code points** and are not merged by NFC.
- Case, accents, and compatibility characters can have distinct semantics.
- Strings with bidirectional controls, zero-width characters, or unusual combining marks need domain-specific **display/identifier validation**.
- Lookalike characters across scripts are handled by **confusable detection / identifier restriction** policies per relevant standards like Unicode Security Mechanisms (UTS #39), not by Normalizer alone.

For usernames, domain names, access identifiers, or authorization keys:

1. Define allowed character sets/scripts and normalize **before final validation**.
2. Check collisions/uniqueness under the canonical key policy.
3. If impersonation protection is required, add confusable checks and appropriate identifier rules.
4. Display the original value cleanly so users can spot unusual characters; optionally warn on near-identical names.
5. Do not treat normalization output as proof that content is authenticated.

**Do not arbitrarily normalize passwords, cryptographic tokens, digital signatures, hash inputs, URL canonicalization, or IDN/domain names** unless the protocol standard permits it. For URLs and domain names, apply the exact rules of those components (such as IDNA for domains), rather than replacing them with “`Normalizer.NFKC` and save”.

## 14. Unicode Version, JDK, and Reproducibility

The JDK's `Normalizer` relies on Unicode normalization rules; the Unicode properties and **case mappings** supported by the runtime depend on the JDK's Unicode version. Systems running multiple JDKs or multiple Unicode libraries concurrently may behave differently for characters introduced in later Unicode versions.

Unicode provides normalization stability guarantees for already-defined characters, but you must not conclude that **all lowercasing/case-folding, collation, tokenization, and character classification** are invariant across every JDK and provider. Specifically:

- `toLowerCase(Locale.ROOT)` depends on the Unicode case mappings supported by the runtime.
- `Collator` can be affected by provider/CLDR, locale, and strength/decomposition settings.
- A service using ICU4J might not use the exact same Unicode data version as another JDK.
- New features like `String.equalsFoldCase` exist only from Java 26 onward; Java 17 code must use compatible APIs or a library with an explicit policy.

For persisted keys, **record the policy version** and test golden cases against the deployed JDK/DB/search engine versions. If a runtime change could affect keys, run tests and prepare a reindex/migration plan before cutover.

### 14.1. Example Test Matrix to Maintain

| Category | Data Pair | Expected under NFC + lowercase ROOT + NFC |
| --- | --- | --- |
| Canonical equivalent | `é` and `e\u0301` | Same key |
| Simple case | `École` and `E\u0301COLE` | Same key |
| Vietnamese tones | `ma` and `má` | **Different** keys |
| Compatibility width | Full-width `Ｊａｖａ` and `Java` | **Different** keys |
| Compatibility symbol | `①` and `1` | **Different** keys |
| Full case folding | `Straße` and `STRASSE` | **Different** keys under this simple policy |
| Null | `null` | Reject or handle per schema; do not pass unconditionally to Normalizer |
| Empty | `""` | Explicitly decide whether allowed as a key |
| Combining order | Unicode marks in canonically equivalent orders | Same key after NFC |
| Supplementary characters | Non-BMP characters | Do not split surrogate pairs; preserve per rules |
| Multiple JDKs/services | Same input across deployed runtimes | Test golden outputs before release |

This is the **test contract of the example policy**, not a definition that “all Unicode strings should be treated identically” across every application.

## 15. Performance, Caching, and Bulk Processing

`Normalizer.normalize(...)` consumes CPU work and may allocate new strings. In search systems or high-volume imports:

- **Normalize upon entering the pipeline** and store the key in the index; avoid re-normalizing every document on every query.
- At query time, normalize only **the query input** and look up the indexed key.
- Use `Normalizer.isNormalized(s, Form.NFC)` if the check makes sense in your specific workload; **do not assume it is always faster than calling normalize** without benchmarking.
- Avoid normalizing the same string hundreds of times in one request; cache the key in an appropriate scope or pass normalized data along.
- Do not cache unbounded user-entered strings; weigh benefits against RAM/GC and privacy.
- Cap input size and total processing budget before normalization to prevent long inputs from causing unbounded resource consumption.
- For batch migrations, log collisions and progress by ID; avoid holding all raw strings and normalized keys in memory simultaneously if data is large.

Do not optimize by writing stripped-down custom Unicode rules without measuring and understanding the standard. The cost of data-consistency bugs usually outweighs the CPU saved.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `String.equals` on raw Unicode expecting canonical equality | Misses composed/decomposed pairs | NFC/NFD on **both sides** |
| Normalizing only on write, forgetting queries | Lookup misses | One key function across insert/query/cache |
| Using `NFKC` for all text | Loses compatibility distinctions business needs | Choose policy per field; NFC for general text |
| Thinking NFC converts uppercase to lowercase | Case mismatch | Separate case policy |
| Thinking `toLowerCase(Locale.ROOT)` is full case folding | Misses mappings like `ß` ↔ `ss` | Full case-fold API/library if required |
| Using locale-less `toLowerCase()` in multi-env keys | Keys differ by default locale | `Locale.ROOT` or explicit locale |
| Stripping all accents to form unique usernames | Collisions, merging distinct words | Keep canonical key strict; accent-insensitive in secondary search index |
| Using Java `Collator` and assuming DB unique index shares logic | Duplicates/mismatch across layers | Test DB collation, index, and policy |
| Using normalized offsets to highlight raw text | Wrong character positions | Proper UI offset/index mapping |
| Changing policy without data migration | Old keys and new keys live in different domains | Policy versioning, collision audit, reindex |
| Trusting Normalizer to catch homoglyphs/confusables | Identifier spoofing risk | Dedicated Unicode security controls |
| Arbitrarily normalizing passwords/tokens/hash inputs | Alters secret or breaks signatures | Preserve protocol semantics |
| Using Java 26 APIs in a `--release 17` build | Compile failure | Distinguish APIs by Java version |
| Equating `String.length()` with user-visible character count | Wrong length limits | Choose code units/code points/graphemes per requirements |

## 17. Self-Check Questions

**Question 1.** User enters precomposed `é`, while the DB stores `e + combining acute`. Is calling `String.equals` alone enough?

**Answer:** No. The two strings have different code units. If business rules want canonical equality, apply `Normalizer.normalize(..., NFC)` on both key write and lookup.

**Question 2.** When might `NFKC` be considered instead of `NFC`?

**Answer:** When the domain **deliberately** wants to fold compatibility distinctions, such as a clearly defined identifier or search key type. Never pick NFKC for all natural text or display data without checking collisions.

**Question 3.** Does `toLowerCase(Locale.ROOT)` turn every Unicode string into a full case-folded key?

**Answer:** No. It is locale-neutral lowercasing, not full case folding. Java 26+ provides `String.equalsFoldCase(...)` for full case-folded comparison; Java 17 needs a separate solution/library if that policy is required.

**Question 4.** To make query `"Ha Noi"` find `"Hà Nội"`, is NFC alone sufficient?

**Answer:** No. Canonical normalization preserves meaningful accent differences. A separate search rule supporting accent-insensitive matching is needed, avoiding using that expanded key as a unique identifier.

**Question 5.** Can `CollationKey` be stored as an immutable ID across all JDKs and locales?

**Answer:** You should not. Collation depends on locale, provider, and configuration. Use `Collator` for linguistic comparison/sorting; identity storage must have an explicit, tested policy.

**Question 6.** What is needed when changing a key policy from NFC to NFKC with existing data?

**Answer:** Recompute keys, detect collisions, resolve duplicates, check unique constraints and collations, reindex, update all consumers, and perform controlled cutover/rollback.

**Question 7.** Does normalization completely eliminate the risk of usernames that look alike but have different code points?

**Answer:** No. Cross-script confusables, invisible characters, and other Unicode security issues require dedicated identifier/validation rules; NFC/NFKC are not enough.

**Question 8.** Why did the example apply `NFC` again after lowercasing?

**Answer:** Case mapping can alter code points and combining marks; a final NFC ensures the key output conforms to the chosen canonical form. The entire pipeline must be applied identically on insert and lookup.

**Key takeaway:** **Unicode normalization must follow an explicit policy before searching, comparing, or storing keys**. For natural text, **NFC is the practical default**; for simple case-insensitive search on Java 17+, **NFC → lowercase `Locale.ROOT` → NFC** can be used, though it **is not full case folding**. Distinguish canonical/compatibility, accent/case, locale-aware collation, and identifier security; store keys separately from display text, control unique collisions, and version policies when data already exists.

### Current Official References

- [Oracle Java SE 26 — java.text.Normalizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): `normalize`, `isNormalized`, NFC/NFD/NFKC/NFKD.
- [Oracle Java SE 26 — String](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html): `equals`, `equalsIgnoreCase`, `toLowerCase(Locale)`, `equalsFoldCase` (Java 26+).
- [Oracle Java SE 26 — java.text.Collator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Collator.html): locale-aware comparison, strength, decomposition, and `CollationKey`.
- [Unicode Consortium — UAX #15: Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): current normalization specification.
- [Unicode Consortium — Normalization FAQ](https://www.unicode.org/faq/normalization.html): comparing canonical/compatibility and choosing appropriate forms.
- [Unicode Consortium — Unicode Security Mechanisms (UTS #39)](https://www.unicode.org/reports/tr39/): complementary mechanisms for identifier/confusable security.
