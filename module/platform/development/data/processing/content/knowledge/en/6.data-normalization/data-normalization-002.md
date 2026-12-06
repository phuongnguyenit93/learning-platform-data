# Unicode Normalization and Character Comparison Rules

## 1. Why Does Unicode Affect Data Processing Results?

In the **DATA_PROCESSING** module, pipelines read data from collections, files, queries, or event streams, then normalize, filter, transform, group, join, and aggregate using Java Collections, the Stream API, or distributed batch/streaming systems. When data contains Vietnamese or multilingual characters, two strings that **look identical** on screen are not necessarily considered equal by a computer.

Suppose two sources send a customer code that looks like `KH-Ắ`:

- Source A uses the character `Ắ` represented as a single precomposed Unicode code point.
- Source B uses the character `A` combined with a breve (`◌̆`) and an acute accent (`◌́`).

If join or grouping keys are compared with `String.equals()` on raw strings, records may end up in **two different groups**. The system runs without throwing an error, yet reports undercount revenue or join match rates drop.

Conversely, arbitrarily stripping diacritics to "make strings equal" can merge names like `ma`, `má`, and `mà`, losing business meaning. Normalization rules must always depend on **the semantics of the field**.

After this lesson, learners will be able to:

1. Distinguish character encoding, code points, UTF-16 code units, combining characters, and grapheme clusters.
2. Explain and properly use the Unicode normalization forms **NFC, NFD, NFKC, and NFKD**.
3. Distinguish **normalization for equality comparison** from **collation for language-specific sorting**.
4. Use `java.text.Normalizer`, `String`, `Locale`, and `java.text.Collator` in Java.
5. Design normalized keys for `filter`, `join`, `groupingBy`, deduplication, and replayable distributed processing.
6. Recognize risks involving letter case, diacritics, whitespace, visually similar characters, Unicode versions, and differences between Java and databases.

## 2. Fundamentals: Visible Characters vs. In-Memory Strings

### 2.1. Code Points, UTF-8, and UTF-16

A **Unicode code point** is an identifier for an abstract character or symbol, usually written as `U+XXXX`. **UTF-8** and **UTF-16** are encodings that map code points to sequences of storage units. They do not determine whether two spellings carry the same meaning.

Java `String` stores content as a sequence of **UTF-16 code units**. Therefore:

- `String.length()` counts **UTF-16 code units**, not necessarily the number of code points or user-perceived characters.
- `charAt(index)` accesses one UTF-16 code unit; characters outside the Basic Multilingual Plane may require a **surrogate pair** of two units.
- `codePointCount(0, text.length())` counts code points.
- `codePoints()` iterates by code point, which is better than `chars()` when inspecting characters outside the BMP.
- A user-perceived character (**grapheme cluster**) may contain multiple code points, such as an accented letter or an emoji with a zero-width joiner.

Java 17 example:

~~~java
public class UnicodeUnits {
    public static void main(String[] args) {
        String emoji = "😀"; // U+1F600
        System.out.println(emoji.length());                         // 2
        System.out.println(emoji.codePointCount(0, emoji.length())); // 1

        String composed = "ắ";                 // U+1EAF
        String decomposed = "a\u0306\u0301";   // a + breve + acute accent

        System.out.println(composed.length());   // 1
        System.out.println(decomposed.length()); // 3
        System.out.println(composed.equals(decomposed)); // false
    }
}
~~~

The same visual appearance can have multiple internal representations. When storing data, distinguish **decoding with the right encoding** from **normalizing Unicode representation**. If UTF-8 bytes are decoded with the wrong encoding, turning text into garbled characters like `HÃ ` or replacement characters `` (U+FFFD), calling `Normalizer` alone **cannot recover the original data**.

### 2.2. Canonical Equivalence and Compatibility Equivalence

Unicode defines two important equivalence relationships:

- **Canonical equivalence**: strings with different representations that Unicode considers canonically equivalent, such as `ắ` and `a + ◌̆ + ◌́`.
- **Compatibility equivalence**: a broader equivalence in presentation or function, such as fullwidth Latin `Ａ` and `A`, or circled digit `①` and `1`. These differences sometimes carry **business meaning**, so they should not be merged automatically in every case.

Unicode normalization defines how to transform text into a consistent representation. It is a technical rule for **representation**, and does not by itself determine that two accounts, two product codes, or two person names refer to the same entity.

## 3. The Four Unicode Normalization Forms

Java provides `java.text.Normalizer` with four main normalization forms:

| Form | Full name | Characteristics | Use cases |
| --- | --- | --- | --- |
| **NFC** | Normalization Form C | Canonical decomposition followed by canonical composition | Common canonical form for text and keys that must preserve semantic distinctions |
| **NFD** | Normalization Form D | Canonical decomposition and ordering of combining marks per Unicode rules | Diacritic analysis or algorithms requiring separated combining characters |
| **NFKC** | Normalization Form KC | Compatibility decomposition followed by canonical composition | Intentional normalization of compatibility variants in search or constrained inputs |
| **NFKD** | Normalization Form KD | Compatibility decomposition without recomposition | Compatibility character analysis and specialized search processing |

The letter **K** indicates applying **compatibility decomposition**. An NFKC/NFKD conversion can erase distinctions that NFC/NFD preserve.

Examples:

| Input | NFC | NFD | NFKC | Meaning |
| --- | --- | --- | --- | --- |
| `"ắ"` and `"a\u0306\u0301"` | Same NFC representation | Same NFD representation | Same NFKC representation | Canonical equivalence |
| `"Ａ"` (fullwidth Latin A) | Keeps `Ａ` | Keeps `Ａ` | `A` | Compatibility equivalence |
| `"①"` | Keeps `①` | Keeps `①` | `1` | Can lose the "circled number" meaning |
| `"ﬃ"` (ligature) | Keeps ligature | Keeps ligature | `ffi` | Can alter text representation |

This table illustrates typical outcomes, not the complete Unicode rule set.

### 3.1. Practicing with `Normalizer` in Java

~~~java
import java.text.Normalizer;
import java.text.Normalizer.Form;

public class NormalizationExample {
    static String nfc(String value) {
        return Normalizer.normalize(value, Form.NFC);
    }

    public static void main(String[] args) {
        String a = "ắ";
        String b = "a\u0306\u0301";

        System.out.println(a.equals(b));           // false
        System.out.println(nfc(a).equals(nfc(b)));  // true
        System.out.println(Normalizer.isNormalized(b, Form.NFC));
        // false

        System.out.println(
            Normalizer.normalize("Ａ", Form.NFKC)); // A
        System.out.println(
            Normalizer.normalize("①", Form.NFKC)); // 1
    }
}
~~~

A useful property of normalizing with the same form is **idempotence**: normalizing a string already in NFC form again does not alter it. However, after other transformations such as case conversion, you may need to normalize again to ensure the output retains the desired form.

### 3.2. Should NFKC Be Used for All Data?

No. For example, a product code might use `①` to distinguish a circled-symbol product line from code `1`. Applying NFKC across all data can cause two distinct codes to collide on the same key.

Common design decisions:

- **Display names:** normalize to NFC to reduce representation variants, while keeping diacritics and the raw value for display/audit.
- **Business identifiers:** use NFC or the published identifier rule. Do not strip diacritics or alter case if the identifier contract distinguishes them.
- **Search keys:** you may maintain an additional search key using NFKC, lowercasing, diacritic stripping, or collation as needed; do not use a search key as the primary identifier.
- **Machine codes, tokens, verification codes:** must follow the issuer's exact byte/character contract. Do not normalize tokens, signatures, passwords, signed URLs, or integrity-check keys.
- **Report labels:** can be compared for canonical equivalence using NFC, while language-specific sorting uses collation.

**Important rule:** normalization scope must be defined **per field** in the schema, not as a single "clean all strings" function applied system-wide.

## 4. Five Ways to Compare Strings That Must Be Distinguished

Strings are compared for different purposes: checking identifier equality, filtering a keyword, sorting names, approximate search, or enforcing uniqueness.

| Comparison method | Java example | Characteristics |
| --- | --- | --- |
| Exact comparison | `a.equals(b)` | Compares UTF-16 code unit sequences by value; distinguishes every difference |
| Canonical comparison | `nfc(a).equals(nfc(b))` | Unifies canonically equivalent representations |
| Case-insensitive comparison | `equalsIgnoreCase` or case-folding rules | Requires specifying locale, multi-character mappings, and application contract |
| Locale-sensitive comparison | `Collator.compare(a, b)` | Used for natural-language sorting/searching; depends on locale and strength |
| Approximate comparison | Diacritic stripping, fuzzy matching, search index | Can cause collisions; not an identifier-equality relation by default |

### 4.1. `String.equals` and `String.compareTo`

`String.equals` and `String.compareTo` operate on the UTF-16 code units inside `String`. They do not perform Unicode normalization and are **not** lexicographical comparators following language rules.

~~~java
import java.text.Normalizer;

String left = "Café";                 // precomposed é
String right = "Cafe\u0301";          // e + acute accent

System.out.println(left.equals(right)); // false
System.out.println(
    Normalizer.normalize(left, Normalizer.Form.NFC)
        .equals(Normalizer.normalize(right, Normalizer.Form.NFC))
); // true
~~~

`compareTo` remains useful when a deterministic code-unit ordering is needed for technical values, but it should not be used to determine Vietnamese alphabetical order in UIs or user lists.

### 4.2. Uppercase, Lowercase, and Locale

Case conversion is not simply replacing a single letter unit. Some rules depend on language, and casing can produce additional code points.

~~~java
import java.util.Locale;

String label = "İSTANBUL"; // U+0130: LATIN CAPITAL LETTER I WITH DOT ABOVE
System.out.println(label.toLowerCase(Locale.ROOT));
System.out.println(label.toLowerCase(Locale.forLanguageTag("tr-TR")));
~~~

The two outputs can differ because Turkish distinguishes `I`, `İ`, `i`, and `ı`. Therefore:

- For **locale-independent identifiers**, you can choose `Locale.ROOT` if the contract permits lowercasing, then re-normalize if needed.
- For **natural-language text**, choose the appropriate locale and test the actual rules.
- `equalsIgnoreCase` **does not fully replace** Unicode case folding and does not perform locale-aware comparison. For example, comparing single character `ß` with two-character string `SS` requires an explicit Unicode case-folding policy; do not assume `equalsIgnoreCase` handles it.
- Java's `String.toLowerCase(Locale.ROOT)` is case conversion, **not synonymous** with full Unicode Default Case Folding or `NFKC_Casefold`. When those standards are required, use a library that officially supports them (such as ICU4J) and pin its version.

Calling `toLowerCase()` without a locale relies on the process's default locale. In a distributed environment, nodes configured with different locales can produce **different join/group keys** from the same input.

### 4.3. Accented Characters and Semantic Differences

In Vietnamese, `ma`, `má`, `mà`, `mả`, `mã`, and `mạ` are distinct strings that can denote different words. Stripping diacritics in identifier matching destroys distinction.

A common "diacritic removal" trick normalizes to NFD and removes characters in the Unicode combining mark category. This is **lossy** and does not handle letters such as `đ`, which do not decompose into `d` plus a combining mark. If search features allow accent-insensitive matching, build a **separate search key**, keep the raw text, explicitly specify `đ/d` handling, and test for collisions. Never use that result as a payment key or identity key without a contract.

## 5. Language-Specific Sorting with `Collator`

`java.text.Collator` compares text using `Locale`-dependent collation rules. This suits **displaying sorted name lists**, but is not suitable by default for constructing exact identifier keys.

### 5.1. Vietnamese String Sorting Example

~~~java
import java.text.Collator;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class VietnameseSorting {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
            List.of("Anh", "Ánh", "Ân", "An", "Đạt", "Dũng")
        );

        Collator collator = Collator.getInstance(
            Locale.forLanguageTag("vi-VN")
        );
        collator.setDecomposition(Collator.CANONICAL_DECOMPOSITION);
        collator.setStrength(Collator.TERTIARY);

        names.sort(collator::compare);
        System.out.println(names);
        // Order is determined by the JDK/locale collation rule set.
    }
}
~~~

`setDecomposition(Collator.CANONICAL_DECOMPOSITION)` instructs the `Collator` to treat canonically equivalent strings consistently. Common `strength` levels mean:

| Strength | Typical effect | Notes |
| --- | --- | --- |
| `PRIMARY` | Distinguishes base letters; typically ignores many diacritic/case differences | Exact behavior depends on locale |
| `SECONDARY` | Also considers secondary differences such as diacritics | Rules vary by language |
| `TERTIARY` | Also considers differences such as uppercase/lowercase | Usually more appropriate for accurate display sorting |
| `IDENTICAL` | Final tie-breaker when upper levels treat strings as equal | Slower and finer-grained; check decomposition rules |

Descriptions of `PRIMARY` or `SECONDARY` collapsing accents and case reflect typical behavior; do not assume identical results across all locales or JDK versions. When exact sort order is a business requirement, write tests with real Vietnamese data on **the exact JDK and collation library deployed**.

### 5.2. Comparator "Equality" Differs from `String.equals`

If `collator.compare(a, b) == 0`, the two strings are considered equivalent **under the selected collation rules**. That does not mean `a.equals(b)` returns `true`.

Important consequences:

- `HashMap<String, V>` and `HashSet<String>` use `equals/hashCode` and do not automatically use `Collator`.
- `TreeSet<String>` or `TreeMap<String, V>` given a comparator treats two distinct strings as **the same key** if the comparator returns `0`.
- Using `PRIMARY` collation for `TreeMap` keys can cause inserting one name to overwrite another name's value, even though they differ under `String.equals`.
- Collation results can change when the JDK, locale data, or collation configuration changes; do not use sort keys generated by an unpinned collation implementation as permanent IDs.

**Separate concerns:** use contract-defined canonical keys for **join/group/dedup**, and use `Collator` for **sort/display/search** when natural-language ordering is required.

## 6. Designing Per-Field Normalization Policies

A payment pipeline has fields `eventId`, `customerId`, `customerName`, `currency`, and `note`. Each field requires an independent rule:

| Field | Illustrative policy | Rationale |
| --- | --- | --- |
| `eventId` | Keep exact if issued under an exact-match contract; apply NFC only if both sides agree | Ensures dedup/idempotency never merges distinct valid IDs |
| `customerId` | NFC; preserve case sensitivity per contract; validate allowed characters | Shared key for joins, partitioning, and grouping |
| `customerName` | Store raw for traceability; optionally store NFC for display | Accents carry meaning; do not infer identity from name |
| `nameSearchKey` | Separate search key that may use case-folding/NFKC or accent stripping as required | Flexible search; allows key duplicates, not used for unique customer identification |
| `currency` | Published code standard (e.g., three uppercase ASCII letters per contract) | Prevents misgrouping monetary sums; validates value domain |
| `note` | Keep raw text; apply NFC if required; do not strip control/whitespace arbitrarily | Preserves text content and context |

The condition **NFC for `customerId`** here is merely an illustrative assumption. If codes are issued by an external system whose contract requires byte-for-byte matching, keep the code exact per contract; normalizing could create collisions.

In particular, publish explicit **whitespace rules**:

- Regular space `U+0020` differs from **no-break space** `U+00A0`.
- `String.strip()` relies on `Character.isWhitespace`, which does not remove every whitespace-like code point; several non-breaking spaces are not treated as whitespace by this method.
- `String.trim()` uses legacy code-unit rules and is not a substitute for a Unicode whitespace policy.
- Zero-width joiners and combining marks can be valid text components; deleting all "invisible" characters corrupts content in several scripts and emoji.

If you want to trim/normalize whitespace, explicitly document which code points are accepted, removed, or replaced. Separate **input validation** from **input transformation** so out-of-contract data is not hidden.

## 7. Java Example: Normalizing Before `groupingBy` and Join

Scenario: a batch source sends customer IDs in NFC form, while an event stream sends the same ID in decomposed form. Grouping directly on raw strings splits the data into separate groups.

The example below uses Java 17 with no external libraries:

~~~java
import java.math.BigDecimal;
import java.text.Normalizer;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class UnicodePipelineExample {

    record Payment(String eventId,
                   String rawCustomerId,
                   BigDecimal amount) {}

    static String canonicalCustomerId(String raw) {
        Objects.requireNonNull(raw, "customerId");
        if (raw.isEmpty()) {
            throw new IllegalArgumentException("Empty customerId");
        }
        // Sample contract: NFC only; do not change case, strip accents, or trim whitespace.
        return Normalizer.normalize(raw, Normalizer.Form.NFC);
    }

    static Map<String, BigDecimal> totalsByCustomer(
            List<Payment> input) {
        return input.stream()
            .collect(Collectors.groupingBy(
                p -> canonicalCustomerId(p.rawCustomerId()),
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Payment::amount,
                    BigDecimal::add
                )
            ));
    }

    public static void main(String[] args) {
        String composed = "KH-Ắ";
        String decomposed = "KH-A\u0306\u0301";
        System.out.println(composed.equals(decomposed)); // false

        List<Payment> rows = List.of(
            new Payment("e-1", composed, new BigDecimal("12.50")),
            new Payment("e-2", decomposed, new BigDecimal("7.25"))
        );

        Map<String, BigDecimal> totals = totalsByCustomer(rows);
        System.out.println(totals); // {KH-Ắ=19.75}
        System.out.println(totals.size()); // 1
    }
}
~~~

The program groups the same customer together because the two canonically equivalent forms normalize to the same **NFC** string. `BigDecimal` is used so monetary sums avoid binary floating-point errors from `double`; currency rules, decimal scales, and anomaly handling require dedicated validators.

**Intentional limitations of the example:** `canonicalCustomerId` does not validate whitespace, control characters, length, or identifier domain. It illustrates only Unicode NFC. Production systems must enforce those constraints in the schema contract.

### 7.1. Using the Same Key for Joins

If `Map<String, Customer>` is built from a lookup table, **the same normalization rule** must be applied to both the customer catalog and the transactions:

~~~java
// Customer is an application-defined business model.
// Before calling Map.get:
String lookupKey = canonicalCustomerId(payment.rawCustomerId());
Customer customer = customersByCanonicalId.get(lookupKey);
~~~

`customersByCanonicalId` must be constructed using `canonicalCustomerId` itself, rather than normalizing only one side.

Before building the map, check for **collisions**: whether two distinct `rawCustomerId` values produce the same NFC key. They may be two encodings of the same customer, or two identities distinguished by the source system. Do not automatically use `Collectors.toMap(..., (first, second) -> first)` to drop conflicts without confirming their meaning.

To audit collisions across a key set, build a `canonicalKey → list of rawKeys` map and investigate groups with multiple raw values. Merge only after the identity contract confirms that canonically equivalent representations denote the same entity.

### 7.2. When to Normalize in the Pipeline

A common structure is:

~~~mermaid
flowchart LR
    A["Collection / File / JDBC / Event"] --> B["Decode with correct UTF-8 / charset"]
    B --> C["Parse + schema validation"]
    C --> D["Per-field Unicode policy"]
    D --> E["Canonical record + raw metadata"]
    E --> F["Validate keys + detect collisions"]
    F --> G["Dedup / join / group / aggregate"]
    G --> H["Sink + reconciliation"]
    C --> X["Data errors / quarantine"]
    D --> X
    F --> X
~~~

Normalize **before creating keys for joins, grouping, partitioning, or deduplication** so equivalent representations do not take different paths. When storing normalized keys in data, record `normalizationPolicyVersion` or the schema version to preserve traceability when rules change later.

Concrete processing order:

1. Read bytes using the right charset; detect decoding errors.
2. Parse fields and determine the schema version.
3. Apply NFC to fields permitted by the contract.
4. Validate required fields, length, character sets, and uniqueness within the business domain.
5. Detect collisions among raw keys; keep raw values for lookup/audit.
6. Execute deduplication, filtering, joining, grouping, and aggregation on the canonical key.
7. Reconcile results and commit checkpoints only after outputs are durably processed under the chosen mechanism.

## 8. Unicode Normalization in Batch, Streaming, and Distributed Processing

### 8.1. Batch and Backfill

In batch processing, a job may read millions of strings from multiple sources written at different times. If sources used different input methods or encodings, today's report might form different groups than last month's report.

Key considerations:

- **Stable rules:** canonical keys must share one policy across the entire run and across all batches that reconcile with one another.
- **Versioning:** switching from NFC to NFKC or changing case-folding policies can merge previously distinct keys; assess collisions and backfills first.
- **Sorting:** if output requires Vietnamese order, sort via `Collator` at the presentation or reporting stage using tested settings.
- **Resources:** calling `Normalizer.normalize` inside every comparator invocation repeats a lot of work. Normalize once at the ingest boundary or when building the required projection.
- **Reconciliation:** compare key counts before/after, collision counts, and per-key revenue totals to catch unintended merges.

For example, seeing `records_read = 100000` while `distinct(rawCustomerId)` drops from `5000` to `distinct(canonicalCustomerId) = 4980` does not by itself prove normalization succeeded. Inspect the 20 merged groups to confirm the identity contract permits them.

### 8.2. Streaming, Partitioning, and State

In streaming, the same customer may arrive in multiple Unicode forms. If partitioned by **`rawCustomerId`**, two variants can land in **two partitions** and build two separate aggregate states. At that point, normalizing inside an operator downstream of partitioning may be too late.

You must specify:

- **Partition key:** normalize before hashing/routing if all events for one identity must reach the same processor; this may require updating the producer or adding a repartition step.
- **Keyed state:** changing normalization in a new application version can generate **new state keys**, making old state unreachable; plan state/checkpoint migration or a reconciled reset.
- **Dedup:** `eventId` and `customerId` may have separate rules; do not apply one policy mechanically to both.
- **Replay:** replaying historical data must either use a reproducible policy or document that rules changed and perform a controlled backfill.
- **Windows:** Unicode normalization does not replace timestamp normalization; malformed or late records require separate watermark and output policies.
- **Backpressure:** normalizing and validating long strings consumes CPU and memory; cap input lengths, bound in-flight work, and monitor queue lag, throughput, and processing latency.

In distributed processing, every node must share **the same normalization policy, compatible runtime/library versions, and locale settings**. If one node lowercases using `Locale.getDefault()` while another uses `Locale.ROOT`, inconsistent keys can emerge.

### 8.3. When Java and the Database Have Different Comparison Rules

Databases have their own collations, data types, and comparison rules. For example:

- `WHERE customer_name = ?` may use a case-insensitive or accent-insensitive collation, whereas Java's `String.equals` is sensitive to both.
- `GROUP BY customer_name` in SQL may group differently from `Collectors.groupingBy(Payment::customerName)`.
- A unique index under a database collation may reject two raw strings that a Java `HashSet` treats as distinct.
- SQL `LOWER` and Java `toLowerCase(Locale.ROOT)` do not automatically share identical rules across all languages.

To avoid drift, establish a **canonical key rule** shared by both sides, such as storing a `customer_key_nfc` column per contract with a unique constraint using an appropriate collation. If you do this, you must have a collision-handling policy before writing data.

## 9. Safety, Consistency, and Limitations of Normalization

### 9.1. Visually Similar Characters with Different Code Points

Latin `a` (U+0061) and Cyrillic `а` (U+0430) look alike in many fonts but are **not** canonically equivalent. NFC/NFKC do not collapse all look-alike characters into one.

This affects usernames, product codes, paths, domains, and external identifiers. To prevent confusion or **homoglyph/confusable** spoofing, enforce an allowed character policy, script checks, and/or dedicated Unicode confusables data. Do not treat a normalizer as a spoofing detector.

### 9.2. Do Not Silently "Fix" Every Invalid String

An unusual-looking string is not necessarily invalid. Zero-width joiners, combining marks, emoji variation selectors, and special whitespace can be valid depending on language. Conversely, an ASCII-only identifier field should reject values outside its defined character table.

A safe approach is:

1. Define the valid character set for each field.
2. Retain the raw value for reconciliation and diagnostics according to data security policies.
3. Run the published normalization and validate post-normalization.
4. Detect collisions against existing data.
5. Route unprocessable records to quarantine/DLQ with clear error codes rather than silently substituting characters.
6. Never apply unauthorized normalization to data used for digital signatures, passwords, or tokens.

UTF-8 decoding errors, disallowed control characters, strings consisting only of combining marks, oversized keys, or customer codes containing disallowed scripts must all be checked against the **business contract**, not merely `Normalizer.isNormalized`.

### 9.3. Policy Changes Affect Stored Data

Suppose v1 uses NFC only, while v2 switches `customerId` to NFKC. Codes `"Ａ-001"` and `"A-001"` were two keys before; after the upgrade they may collide. Such a change impacts:

- Database unique keys and lookup indexes.
- Historical batch data, joins, and materialized views.
- Hash partitioning, keyed state, and checkpoints.
- Stored aggregate results and rollback capability.
- Queued data, replays, or CDC emitted from older versions.

Therefore, changing a normalization policy must be managed as a **data contract change**: build an impact matrix, test for collisions, plan migration/backfill, monitor, and prepare rollback.

## 10. Testing Unicode Rules

Tests here need both expected outputs and **declared rules**, because not every use case wants to merge the same characters.

| Data or scenario | Expected behavior to verify |
| --- | --- |
| `"ắ"` vs `"a\u0306\u0301"` | `String.equals` is false; equal after NFC |
| `"Café"` vs `"Cafe\u0301"` | Same key if the field uses NFC |
| `"Ａ"` vs `"A"` | Kept distinct by NFC; may merge under NFKC |
| `"①"` vs `"1"` | Kept distinct by NFC; merged by NFKC, verify semantics |
| `"ma"`, `"má"`, `"mà"` | Not merged in identifier keys requiring diacritic distinction |
| `"đ"` and `"d"` | Do not assume NFD turns `đ` into `d` |
| `"I"`, `"İ"`, `"i"`, `"ı"` | Case mapping under `Locale.ROOT` and Turkish locale can differ |
| `"ß"` vs `"SS"` | Do not rely on `equalsIgnoreCase` as full Unicode case folding |
| Latin `"a"` vs Cyrillic `"а"` | Not merged by NFC/NFKC; detect confusables via dedicated policy |
| Regular space and `U+00A0` | Test explicit whitespace rules; do not assume `strip` removes all types |
| Strings with only emoji and combining marks | Measure length/code points/graphemes using tools matching requirements |
| Customer ID with two NFC-equivalent spellings | Forms one group once shared identity is confirmed; log collision |
| `TreeSet` with `PRIMARY` Collator | Can merge strings that differ under `String.equals`; verify before use |
| Java vs SQL with different collations | Group counts and unique key counts must not diverge beyond defined policy |
| v1 + v2 data across multiple nodes | Every node produces the same canonical key for the same raw input |
| Policy change mid-batch or mid-stream | Do not mix rules silently; require versioning and migration |
| Replay after restart | Join/group/dedup and aggregate results show no unexpected differences |

### 10.1. Verifying Aggregation Correctness

For the two events in the Java example:

- `e-1`: code `KH-Ắ` in precomposed form, amount `12.50`.
- `e-2`: code `KH-A\u0306\u0301` in decomposed form, amount `7.25`.

If the contract confirms they belong to the same customer, **the correct output must be one group totaling 19.75**. Without normalization, two groups totaling `12.50` and `7.25` could appear.

A real system also needs a test case where **two distinct raw IDs collide after normalization without representing the same entity**, ensuring the system alerts and rejects invalid merges.

Track at least these metrics:

- `input_records`, `invalid_unicode_records`, `normalization_failures`.
- `distinct_raw_keys`, `distinct_canonical_keys`, `canonical_collisions`.
- `join_match_rate` before/after rule updates.
- `dedup_count`, `records_quarantined`, totals by business key.
- Normalization duration, pipeline latency, RAM/CPU usage, and per-partition lag/retries in streaming.

**A difference in group counts alone is not enough to prove failure or success.** Trace each merged group, explain it against the contract, and reconcile related aggregations.

## 11. Case Study: Consolidating Vietnamese Customer Data

An e-commerce system has three sources:

- Historical CSV files containing `customerId` in NFC Unicode form.
- An entry API that may return Vietnamese names with combining characters and inconsistent casing.
- A Kafka topic emitting new transactions, subject to replay and duplicate `eventId`s.

The system needs to join transactions with the customer catalog, aggregate revenue, and display the customer list in Vietnamese alphabetical order. Some source data mixes `U+00A0` with regular spaces.

**Design requirements:**

1. Specify which fields use `String.equals`, which should normalize to NFC, and which may have a separate search key.
2. Choose the policy for `customerId`: is it case- and whitespace-sensitive; what happens if diacritics are stripped or NFKC is applied?
3. Write a Java adapter converting source schemas to canonical records while preserving provenance and policy version.
4. Perform the join on the canonical key on both sides; specify collision detection and join-rate reconciliation.
5. Sort the `customerName` list using `Collator` with locale `vi-VN` and write appropriate tests.
6. Describe repartitioning/state migration when changing canonical key rules in a distributed Kafka pipeline.
7. Design tests for both spellings of `ắ`, Latin/Cyrillic look-alikes, special whitespace, and transaction replays.

**Solution hints:**

- Customer IDs must follow the identity contract; apply NFC only if sources agree canonical equivalence implies the same ID.
- `customerName` stores the raw value, optionally adding an NFC copy for display handling. Do not join customers by name due to homonyms and spelling variations.
- `Collator` solves only Vietnamese sorting requirements and does not replace grouping/dedup keys.
- Kafka needs canonical partition keys prior to routing or a repartition step, along with a plan for existing state after policy changes.
- Backfills must verify merged key counts, duplicate transactions, join match rates, and before/after revenue.

## 12. Checklist for Applying in DATA_PROCESSING Pipelines

- Decode with the right encoding and distinguish decoding errors from Unicode canonical differences.
- Define **per-field** normalization rules and business justification for NFC/NFKC.
- Do not equate `String.length` with visible character count; know when code points or grapheme clusters are needed.
- Separate identifier comparison, case-insensitive search, and locale-sensitive sorting.
- Never silently strip diacritics, alter case, or delete whitespace unless permitted by the contract.
- Use the same canonical key for join, `groupingBy`, dedup, and partition keys; keep the raw value for traceability.
- Detect collisions and handle out-of-contract strings explicitly.
- Test Java/JDBC/database collations, multiple locales, multiple sources, and all supported schema versions.
- Evaluate backfills, checkpoints, keyed state, event replays, and rollback paths when changing policies.
- Maintain metrics, Vietnamese test cases, and reconciliation of group counts, join rates, and aggregate totals.

**Conclusion:** Unicode normalization ensures equivalent representations are processed consistently, yet it does not by itself determine whether two strings share identity or business meaning. In Java, `Normalizer` is suited to producing canonical representations per contract; `Collator` handles language-aware comparison and sorting. When bringing these rules into batch, streaming, and distributed pipelines, define per-field policies, handle collisions, and verify join/group/aggregate results across data versions.
