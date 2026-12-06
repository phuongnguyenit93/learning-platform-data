# Handling Nulls and String Comparison Rules

In **DATA_PROCESSING** pipelines, sorting and data selection are commonly used to pick priority orders, display customer lists, find top-K products, retrieve the latest record in each group, or determine report export order. A seemingly simple comparator can produce incorrect results if the compared field contains `null`, empty strings, accented characters, casing differences, or Unicode strings with multiple representations.

This lesson in the **Sorting and Selection** chapter explains how to define **testable sorting rules**: how missing values and `null` are handled, which rules govern string comparisons, how equal keys are broken, and how the same rules are maintained across Java Collections, the Stream API, batch, streaming, and distributed processing. These rules directly impact filtering, joining, grouping, aggregation, and publishing results.

## 1. Sorting Is a Data Contract, Not Just a `sort()` Call

A requirement like "sort product names A to Z" leaves out critical details:

- If the `name` field is missing, `null`, or `""`, where does the record belong?
- Do `"Ao"`, `"Áo"`, `"áo"`, and `"áo"` (the letter `a` plus a combining acute accent) compare equal or distinct?
- Is comparison case-sensitive? Does it distinguish Vietnamese diacritics?
- When names are treated as equivalent, which key determines record order?
- When selecting top-K, are missing values evaluated or routed to a separate inspection branch?
- Are a batch run and a streaming worker allowed to produce different orders?

A sorting contract must specify at least:

| Component | Required question | Example rule |
|---|---|---|
| **Sort key** | Which field, which type, after what normalization? | `displayName` as a valid string |
| **Sort direction** | Ascending or descending? | Ascending |
| **Null/missing policy** | Can missing or null participate? First, last, or excluded separately? | Null names always last; missing name → quarantine |
| **String comparison rule** | Binary, case-insensitive, or locale-aware? | `vi-VN`, accent-sensitive, case-insensitive |
| **Unicode normalization** | How are canonically equivalent character forms handled? | Normalize to NFC before comparing |
| **Secondary key** | When primary keys are equivalent, what breaks ties? | Binary compare on original name, then `productId` |
| **Policy version** | What happens if the comparator changes on data/JDK/engine upgrade? | `sortPolicyVersion` attached to outputs |
| **Scope** | Global, per-group, or per-window sort? | Top 10 per product category per business day |

The same set of records can yield different orders under `String.compareTo`, `String.CASE_INSENSITIVE_ORDER`, or `Collator`. Never infer "linguistically right order" merely because the program runs without errors.

## 2. Distinguishing Missing, Null, Empty, and Invalid Strings

In raw data, the following cases are **not necessarily equivalent**:

| State | Example JSON | Meaning to clarify | Possible policy choice |
|---|---|---|---|
| Missing field | `{"id":"P1"}` | Legacy schema or source omitted name | Quarantine or declared fallback |
| Field with `null` | `{"id":"P2","name":null}` | Name not yet defined | Keep and sort last, or quarantine |
| Empty string | `{"id":"P3","name":""}` | Field is present with zero characters | Reject, or sort as a distinct string |
| Whitespace-only string | `{"id":"P4","name":"   "}` | Value may require normalization | `strip()` then validate against schema |
| Well-formed string | `{"id":"P5","name":"Áo"}` | Valid name | Sort under chosen rules |
| Wrong type | `{"id":"P6","name":123}` | Not a string per schema | Validation error; do not coerce |
| Control characters in data | Name contains `\n` or unusual chars | Requires display/key contract check | Validate or escape under control |

A common rule is to **separate validation from the comparator**:

```text
[Read data]
     |
     v
[Parse and validate schema]
   |                 |
   | valid           +----> [Quarantine: missing/wrong type/invalid]
   v
[Permitted string normalization]
     |
     v
[Apply NULLS FIRST/LAST policy or exclude separately]
     |
     v
[Comparator + secondary key] -> [Sort / Top-K / Record selection]
```

If a null name is **business-valid** (for example, a list of items awaiting names), you can retain the record and sort it last. If name is a **mandatory** field, placing it at the end does not fix the data quality issue. Choose a policy that matches the data contract.

In Java, `Map.get("name") == null` does not distinguish a **non-existent key** from a **key mapped to null**. If the schema separates them, check `containsKey("name")` before mapping into a DTO. Once both become `String name = null`, the original distinction may be lost.

## 3. The `Comparator` Contract in Java

`Comparator<T>` compares two values and returns:

- A negative integer if the first element comes **before** the second.
- `0` if the two elements are considered **equivalent by the comparator**.
- A positive integer if the first element comes **after** the second.

A comparator must satisfy foundational properties for sorting algorithms and ordered data structures to work properly:

1. **Sign antisymmetry:** the sign of `compare(a,b)` is the opposite of the sign of `compare(b,a)`.
2. **Transitivity:** if `a < b` and `b < c`, then `a < c` according to the comparator.
3. **Equivalence consistency:** if `compare(a,b)==0`, the sign of comparing `a` with any `z` must match the sign of comparing `b` with `z`.
4. **Data stability:** the same pair of values must not arbitrarily flip order due to mutable state, system time, or external I/O.

When a comparator violates these constraints, algorithms can produce unpredictable results; some sort operations may throw `IllegalArgumentException` reporting a contract violation. Never write a subtraction-based comparator:

```java
// Wrong: can overflow if two integers are far apart.
Comparator<Integer> wrong = (a, b) -> a - b;

// Right when nulls do not need handling:
Comparator<Integer> right = Integer::compare;
```

For strings, a comparator returning `0` **does not necessarily imply `String.equals()`**. For instance, a case-insensitive comparator treats `"Java"` and `"java"` as equivalent, whereas `String.equals()` distinguishes them. This affects `TreeSet`, `TreeMap`, and order-based deduplication.

## 4. Handling Nulls with `Comparator.nullsFirst` and `nullsLast`

Java provides explicit ways to define where `null` belongs during comparison:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

List<String> labels = new ArrayList<>(
        java.util.Arrays.asList("áo", null, "Ao", "", "Bút"));

labels.sort(Comparator.nullsLast(Comparator.naturalOrder()));
System.out.println(labels);

// Null values first:
labels.sort(Comparator.nullsFirst(Comparator.naturalOrder()));
```

`Comparator.naturalOrder()` on strings uses `String.compareTo`, **not** Vietnamese alphabetical order. Under ascending natural order with nulls last, the example places `""` before `"Ao"`, `"Bút"`, `"áo"`, with `null` at the end.

If you naively write:

```java
rows.sort(Comparator.comparing(Row::name));
```

then `Comparator.comparing` uses the key's natural order. If `Row::name` returns `null`, comparison can throw `NullPointerException`. A clearer approach:

```java
Comparator<Row> byName = Comparator
        .comparing(Row::name,
                Comparator.nullsLast(Comparator.naturalOrder()));
```

This snippet assumes `Row` is a type with a `name()` method returning `String`. `nullsLast` handles only a **null key**; if the `Row` object itself is `null`, calling `Row::name` is still invalid. Either filter/quarantine null elements in the data layer or wrap the outer `Row` comparator with `Comparator.nullsLast(...)`.

### Reversing Direction While Keeping Nulls Last

A common mistake:

```java
// Ascending, nulls last:
Comparator<String> ascendingNullLast =
        Comparator.nullsLast(Comparator.naturalOrder());

// Reverses the ENTIRE comparator -> nulls move to the front:
Comparator<String> reversedAll = ascendingNullLast.reversed();
```

If the requirement is **descending with nulls still last**, reverse the comparator for **non-null values** before wrapping with the null policy:

```java
Comparator<String> descendingNullLast =
        Comparator.nullsLast(Comparator.reverseOrder());
```

Reference table:

| Rule | Comparator |
|---|---|
| String ascending, nulls last | `nullsLast(naturalOrder())` |
| String ascending, nulls first | `nullsFirst(naturalOrder())` |
| String descending, nulls last | `nullsLast(reverseOrder())` |
| String descending, nulls first | `nullsFirst(reverseOrder())` |

With multiple keys, place the null policy **on each individual key**; reversing the entire comparator also reverses secondary key order. For example, "score descending, name ascending, nulls last" must be constructed layer by layer rather than calling `reversed()` on the composed comparator.

## 5. What Does `String.compareTo` Compare?

`String.compareTo` compares left to right by **UTF-16 code units** in Java. The result is not human-expected alphabetical order, does not normalize Unicode, and does not ignore case or accents.

Sample data:

| Code | Name | Note |
|---|---|---|
| P01 | `Áo` | Uppercase Á |
| P02 | `ao` | Lowercase a |
| P03 | `áo` | Lowercase á |
| P04 | `null` | No name yet |
| P05 | `Bút` | Uppercase B |
| P06 | `""` | Empty string |

With `String.compareTo` ascending and nulls last, the order is:

```text
P06 ""  → P05 "Bút" → P02 "ao" → P01 "Áo" → P03 "áo" → P04 null
```

Explanation of leading characters: `B` (U+0042) precedes `a` (U+0061), `Á` (U+00C1), and `á` (U+00E1) in the example's UTF-16 comparison. This is a **consistent technical order**, not necessarily the Vietnamese order users desire.

### Precomposed and Combining Character Forms

Unicode allows some characters to have multiple visually equivalent representations:

```java
String composed = "\u00E1";   // á: U+00E1
String decomposed = "a\u0301"; // a + combining acute accent

System.out.println(composed.equals(decomposed)); // false
System.out.println(composed.compareTo(decomposed) == 0); // false
```

The two strings look identical yet have different code sequences. When data arrives from multiple sources, skipping normalization can **split groups** or **create two distinct keys** in `HashMap`/`TreeMap`, leading to semantically wrong aggregations and joins.

Java supports Unicode normalization:

```java
import java.text.Normalizer;

String a = Normalizer.normalize(composed, Normalizer.Form.NFC);
String b = Normalizer.normalize(decomposed, Normalizer.Form.NFC);
System.out.println(a.equals(b)); // true
```

`NFC` is a common choice for unifying canonically equivalent forms. `NFD` decomposes decomposable characters; `NFKC/NFKD` also folds **compatibility** differences and can merge characters the business wants kept distinct. Do not arbitrarily choose NFKC or strip accents on proper names, product codes, or identifier keys without a contract.

**Important:** `NFC` normalization is **not** equivalent to case-insensitive comparison, does **not** strip diacritics, and does **not** define language-specific dictionary order.

## 6. Casing, Vietnamese Diacritics, and Locale Rules

Different string comparison methods serve different purposes:

| Approach | Basis of comparison | Suitable for | Caveats |
|---|---|---|---|
| `String.compareTo` | UTF-16 code-unit order | Deterministic technical order inside the JVM | Not linguistic order |
| `String.CASE_INSENSITIVE_ORDER` | Java's case-insensitive rules | Simple technical filters/comparisons | Not locale-aware collation |
| `String.compareToIgnoreCase` | Case-insensitive string compare per Java rules | When this technical rule is accepted | Does not cover full linguistic rules or normalization |
| `Collator` with locale | Language-specific collation rules | Displaying user-facing lists | Depends on locale, strength, and collation data version |
| Normalize then compare | Normalize Unicode code points before comparing | Aligning equivalent character representations | Does not define accent or casing rules |

For Vietnamese names, `java.text.Collator` for the `vi-VN` locale can be used. An illustrative configuration:

```java
import java.text.Collator;
import java.text.Normalizer;
import java.util.Comparator;
import java.util.Locale;

Collator viCollator =
        Collator.getInstance(Locale.forLanguageTag("vi-VN"));

// PRIMARY: typically ignores many accent/case differences;
// SECONDARY: considers accent differences while typically ignoring case;
// TERTIARY: also considers case differences per collation data.
viCollator.setStrength(Collator.SECONDARY);
viCollator.setDecomposition(Collator.CANONICAL_DECOMPOSITION);

Comparator<String> vietnameseNames = (left, right) ->
        viCollator.compare(
                Normalizer.normalize(left, Normalizer.Form.NFC),
                Normalizer.normalize(right, Normalizer.Form.NFC));

Comparator<String> nullLastVietnamese =
        Comparator.nullsLast(vietnameseNames);
```

**This is a policy example:** `SECONDARY` is often appropriate when you want accent sensitivity without case sensitivity in collation systems like this; **verify against real Vietnamese datasets and the specific Java/locale version**. `PRIMARY`, `SECONDARY`, and `TERTIARY` represent comparison granularity in `Collator` data; do not equate them to a Vietnamese rule table guaranteed identical across all runtimes.

When you need both reader-friendly comparison and deterministic order between names considered equivalent by the collator, add a secondary key. For example, `"Áo"` and `"áo"` may compare as 0 under a case-insensitive setting, yet need to remain distinct records sorted by a technical rule last.

### Do Not Rely Solely on `toLowerCase()` as a Linguistic Sort Rule

Lowercasing every string before comparing can produce unexpected results for accents, complex case mappings, or locales. `toLowerCase()` without an explicit locale depends on the JVM's default locale, causing results to vary across machines. If you genuinely need a case-insensitive technical key, **specify the locale**, e.g., `toLowerCase(Locale.ROOT)`, while noting it is still **not complete Unicode case folding for all languages**.

The Turkish `I/İ/ı/i` case illustrates why locale matters; in Vietnamese, the placement of `Đ/đ` and tone marks also means "strip all accents to sort" is not automatically correct.

### Concurrency Considerations

`Collator` holds mutable configuration state; do not rely on sharing a mutable instance across threads without thread-safety controls. For parallel processing, create an instance per worker/thread or use precomputed collation keys under the same policy. Test consistency whenever JVM configuration, locale, or collation libraries change.

## 7. Java 17: Sorting Names with Nulls and Explicit Tie-Breakers

The example below defines an input record and uses two comparators:

1. **Technical order** by UTF-16, nulls last; identical names are broken by `id`.
2. **Vietnamese display order** via `Collator`, followed by UTF-16 comparison on raw strings to break ties the collator treats as equivalent, and finally by `id`.

```java
import java.text.Collator;
import java.text.Normalizer;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class SortNamesDemo {
    record Product(String id, String name, int quantity) {
        Product {
            Objects.requireNonNull(id, "id");
            if (id.isBlank()) {
                throw new IllegalArgumentException("id must not be blank");
            }
            // name may be null under this illustrative contract.
        }
    }

    static Comparator<Product> technicalOrder() {
        return Comparator
                .comparing(Product::name,
                        Comparator.nullsLast(Comparator.naturalOrder()))
                .thenComparing(Product::id);
    }

    static Comparator<Product> vietnameseDisplayOrder() {
        Collator col = Collator.getInstance(
                Locale.forLanguageTag("vi-VN"));
        col.setStrength(Collator.SECONDARY);
        col.setDecomposition(Collator.CANONICAL_DECOMPOSITION);

        Comparator<String> languageOrder = (left, right) ->
                col.compare(
                        Normalizer.normalize(left, Normalizer.Form.NFC),
                        Normalizer.normalize(right, Normalizer.Form.NFC));

        return Comparator
                .comparing(Product::name,
                        Comparator.nullsLast(languageOrder))
                // Break ties when Collator treats two names as equivalent:
                .thenComparing(Product::name,
                        Comparator.nullsLast(Comparator.naturalOrder()))
                // If names match, ID determines order:
                .thenComparing(Product::id);
    }

    public static void main(String[] args) {
        List<Product> products = List.of(
                new Product("P01", "Áo", 12),
                new Product("P02", "ao", 10),
                new Product("P03", "áo", 8),
                new Product("P04", null, 3),
                new Product("P05", "Bút", 7),
                new Product("P06", "", 2));

        List<Product> byTechnical = products.stream()
                .sorted(technicalOrder())
                .toList();

        // If empty name is forbidden, validate beforehand.
        List<Product> byVietnamese = products.stream()
                .sorted(vietnameseDisplayOrder())
                .toList();

        System.out.println("Technical order:");
        byTechnical.forEach(p ->
                System.out.println(p.id() + " | " + p.name()));

        System.out.println("Vietnamese display order:");
        byVietnamese.forEach(p ->
                System.out.println(p.id() + " | " + p.name()));
    }
}
```

Deterministic output of **`technicalOrder()`** on the sample set:

```text
P06 | 
P05 | Bút
P02 | ao
P01 | Áo
P03 | áo
P04 | null
```

For `vietnameseDisplayOrder()`, verify the actual order on the deployed runtime and collation data. **Never** hardcode an assumed Vietnamese order as a guarantee across all JDKs. What the comparator design guarantees is that nulls come last and keys treated as equivalent at the collation layer are further resolved by raw name then ID, keeping the full order stable for the same dataset and configuration.

In this example, `Product` is non-null, `id` is non-null, and every ID is assumed unique. If IDs duplicate, the comparator can still return `0` for two distinct records; achieving a total order across distinct records requires a sufficiently discriminating secondary key, such as `sourceId + recordVersion` per the contract.

**Business note:** the empty string `""` is still sorted here (it comes first under the technical rule). If the catalog forbids empty names, validate and route such records to an error branch before sorting; `nullsLast` does not handle empty values or schema violations.

## 8. Secondary Keys and Determinism on Equal Values

"Equal on the primary key" occurs in several ways:

- Two products share the same name.
- Two names differ in casing when the comparator ignores case.
- Two Unicode strings use different encodings yet are treated as equivalent by NFC/collator.
- Two records tie on score at the top-K boundary.

Without a **tie-breaker**, order can depend on the source's encounter order.

In Java:

- `List.sort(...)` is a **stable sort**: elements comparing equal preserve their initial relative order.
- `Stream.sorted(comparator)` is stable on **ordered streams**; on **unordered streams**, encounter order for equal elements is not guaranteed.
- `HashMap.values().stream()` should not be relied upon as a source with stable order across runs.
- Distributed execution, parallelism, shuffling, or reading multiple partitions can yield differing encounter orders.

Therefore, stable sort **does not replace** a meaningful, system-wide stable secondary key. For example:

```java
Comparator<Product> deterministic = Comparator
        .comparing(Product::name,
                Comparator.nullsLast(Comparator.naturalOrder()))
        .thenComparing(Product::id);
```

If `id` is unique, two products with the same `name` still have an unambiguous position. Similarly, for selecting the latest record, the rule is "`occurredAt` descending, then `eventId` ascending" to break ties when timestamps match.

### Consistency with `equals` and Sorted Collections

`TreeSet` and `TreeMap` consider two keys equivalent if the comparator returns `0`, even when `equals` returns `false`.

```java
import java.util.Comparator;
import java.util.Set;
import java.util.TreeSet;

Set<String> names = new TreeSet<>(
        String.CASE_INSENSITIVE_ORDER);

names.add("Java");
names.add("java");

System.out.println(names.size()); // 1
```

If the business wants to keep **both** spellings, a case-insensitive comparator is unsuitable for defining uniqueness in `TreeSet`. Use a structure that retains distinct records or add a technical secondary key; if the business intends to merge them, define explicitly what "duplicate" means.

Likewise, `TreeMap<String,Long>` with a case-insensitive comparator may merge distinct labels, whereas `HashMap` uses `String.equals/hashCode` and does not merge them. This directly affects **grouping**, **joins**, and **distinct counts**. Never automatically reuse a display-sorting rule as a business grouping key.

## 9. Full Sorting vs. Top-K Selection Are Different Jobs

Suppose you need the first 10 products by name out of millions of records. The naive way:

```java
List<Product> firstTen = products.stream()
        .sorted(deterministicComparator)
        .limit(10)
        .toList();
```

With `sorted()` on an unsorted stream, the engine typically needs to buffer the entire set before producing sorted output, which can be resource-heavy for very large inputs. A bounded heap of size `K` can select the **K smallest elements** with memory proportional to K.

### Java 17: Selecting the Smallest K with a Bounded Heap

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public final class SmallestK {
    public static <T> List<T> select(
            Iterable<T> input,
            int k,
            Comparator<? super T> ascending) {

        if (k < 0) {
            throw new IllegalArgumentException("k must be >= 0");
        }
        if (k == 0) {
            return List.of();
        }

        // Head is the LARGEST element among the K selected so far.
        PriorityQueue<T> heap =
                new PriorityQueue<>(k, ascending.reversed());

        for (T item : input) {
            if (item == null) {
                throw new IllegalArgumentException(
                        "null elements are not supported here");
            }
            if (heap.size() < k) {
                heap.add(item);
            } else if (ascending.compare(item, heap.peek()) < 0) {
                heap.poll();
                heap.add(item);
            }
        }

        List<T> result = new ArrayList<>(heap);
        result.sort(ascending);
        return List.copyOf(result);
    }
}
```

This snippet processes **non-null elements `T`**. The key field `Product.name` can be null if the comparator specifies `nullsLast`. If `K` exceeds the number of named products, top-K can include `name=null` products because `nullsLast` only places them at the end; to **exclude them completely**, filter/quarantine explicitly before feeding the heap.

Typical complexity for the heap approach is roughly **O(N log K)** time and **O(K)** memory for N input elements, excluding reading and key computation costs. Full sorting typically takes **O(N log N)** time and requires holding N-sized results if the dataset is materialized.

With a heap, the internal order of `PriorityQueue` is **not a sorted list**; sort the final result before displaying. `peek()` returns `null` when the heap is empty, so ensure the heap is non-empty before invoking the comparator, as shown in the template.

### If You Want "Top Highest" with Nulls Still Last

Never silently switch the selection rule to "reverse the whole comparator" and push nulls to the front. Design the **top-K priority comparator** in the exact order required, for example:

```java
Comparator<Product> highestNameFirstWithNullLast =
        Comparator.comparing(
                Product::name,
                Comparator.nullsLast(Comparator.reverseOrder()))
            .thenComparing(Product::id);
```

When selecting **top by score**, define `score` descending, tie-breaker ascending, and a business policy for null scores (exclude, quarantine, or nulls last), then pass that exact comparator to the selection algorithm.

### Ties at the Boundary

If the 10th and 11th products share the same score:

- **Exact-K top-K:** use a stable tie-breaker to select exactly 10.
- **Top-K including all ties:** may return **more than K** records; define "tied" based on the score key, not on the comparator that includes the ID.

These are two different requirements. When the comparator uses ID to break ties, `compare(a,b)==0` no longer reflects "two tied records" unless they share the same ID. Separate **business rank** from **total order**.

## 10. Comparing with SQL: Null Ordering and Collation

In SQL, `ORDER BY` often follows database-specific defaults for `NULL`, case sensitivity, and collation. Do not assume all database engines share the same defaults.

Example syntax supported by several engines:

```sql
SELECT product_id, display_name
FROM products
ORDER BY display_name ASC NULLS LAST, product_id ASC;
```

If the engine does not support `NULLS LAST` directly, express it with a secondary key:

```sql
SELECT product_id, display_name
FROM products
ORDER BY
    CASE WHEN display_name IS NULL THEN 1 ELSE 0 END ASC,
    display_name ASC,
    product_id ASC;
```

This pushes nulls to the end, yet **string order still depends on the database's collation**. Java's `Collator(vi-VN)` rules do not automatically match the SQL server's `COLLATE` or string ordering. If Java and SQL reports must match exactly, agree on one strategy: normalized keys, explicitly versioned collation, or sort keys generated in one central component.

### `ORDER BY` and Grouping Are Separate Operations

`ORDER BY display_name` determines display order. `GROUP BY display_name` determines group-key equivalence under SQL/collation semantics. For `"Áo"` and `"áo"`, a database may consider them equal or distinct depending on collation. Never assume Java's `String.equals` semantics apply to every database.

Using `LIMIT 10` without a stable secondary key can return different records at tie boundaries across queries. With offset pagination, an unstable order can duplicate or drop records when data changes. For reliable pagination, establish a total order and consider keyset pagination on the sort keys alongside an appropriate snapshot or update rule.

## 11. In Batch: Pick One Rule for the Whole Run

For finite batch jobs, the recommended sequence is:

1. **Read data** from a clearly scoped source snapshot/version.
2. **Normalize and validate:** reject/quarantine wrong types, distinguish missing/null/empty.
3. **Generate sort keys** per declared policy version and locale; if using `Collator`, specify strength and Unicode normalization.
4. **Sort or select Top-K** with a comparator that includes secondary keys.
5. **Group/join/aggregate** by dedicated business keys; never reuse display-comparator equivalence implicitly.
6. **Write outputs** together with policy version, data timestamp, and reconciliation counts.

If an input file has 1 million rows and only 10 rows have null names, never emit a clean-looking top-K and assume all input was valid. Record `records_seen`, `records_valid`, `records_null_key`, `records_missing_key`, `records_rejected`, and output record count.

When a batch reruns on the same snapshot and sort policy, the order must be reproducible. Use stable secondary keys rather than relying on incidental database or `HashMap` iteration order.

## 12. In Streaming: Total Order Does Not Exist on Unbounded Sources

A continuous stream **has no end** at which to "sort every record and print them all." You therefore need a **finite scope**:

- Top-K per **1-minute tumbling window**.
- Top-K per **10-minute sliding window**.
- Top-K per **product category** within a time interval.
- A stateful structure maintaining the **best K candidates known so far** and updating on each new event.

For example, an order stream aggregates revenue by SKU per event-time window, then picks the top 5 SKUs by revenue in each window. The rule needs two parts:

1. Order by `revenue DESC`, then `sku ASC` to break ties; null SKUs must be validated or handled by a dedicated policy.
2. Finalize/update results according to **watermark**, allowed lateness, and the engine's emission mechanism.

If a late event changes a SKU's revenue, the window's top-5 can change. The output must then support **upsert/retraction** or publish a new version. Never simply append a new top-5 record to an append-only sink if readers will treat it as an independent result.

### Null Keys in State

If `sku=null` and the system partitions state by `sku`, behavior depends on the framework/serializer/partitioner and may lack valid business meaning. Decide before `keyBy/groupBy`: quarantine, assign a published surrogate key, or route to a separate branch. Never assume `nullsLast` in sorting solves state routing.

### Backpressure and Sorting Cost

Windows with high key cardinality can hold substantial state in memory/disk. Heap-based Top-K over continuously updating data requires a strategy when **candidate values change**: a plain `PriorityQueue` does not reposition an element when you mutate its fields in place. Depending on the problem, you may need remove/reinsert, an indexed heap, another ordered structure, or recomputing Top-K from valid aggregated state on each trigger.

Increasing window size, allowed lateness, or distinct keys increases state. Measure latency, memory, GC, checkpoints, shuffle, and sink throughput under heavy load.

## 13. In Distributed Systems: Local Sort Differs from Global Sort

A dataset may be split into multiple partitions. Each worker sorting its own slice **does not produce a global order** if outputs are merely concatenated:

```text
Partition A: [Ao, Bút, null]
Partition B: [Áo, áo]

Concatenate A + B:
[Ao, Bút, null, Áo, áo]   // Not globally ordered
```

To achieve a global result, use strategies such as **merging sorted runs**, rule-based range partitioning, or a framework global shuffle/sort. Every worker must use the exact same comparator and null/locale policy.

### When Can Local Top-K Be Merged into Global Top-K?

If each partition selects its **K smallest elements** under the **same total order** (including tie-breakers), then the global top-K lies within the union of the local top-Ks. You can gather the local candidates and run a second K-selection with the same comparator.

Conditions to watch:

- Same direction, null policy, normalization, collation, and tie-breaker.
- Well-defined partition set and source snapshot/window.
- All eligible records are considered; no top-K candidates are dropped by inconsistent filtering or unaddressed data errors.
- For **all-ties** results, selecting strictly K per partition may not suffice to return all tied records; change the strategy accordingly.
- For time-varying aggregations, compare consistent aggregated revenue as of the comparison point.

If machine A uses one collation data version and machine B uses another, the same names can sort differently. Merging becomes inconsistent or non-reproducible. Pin the runtime/policy, test with multilingual string sets, and consider precomputing unified sort keys.

## 14. Testing Comparators and Selection Results

Do not merely check that the program throws no exceptions. Test cases must cover **ordering correctness**, **invalid-data classification**, and **reproducibility across reruns**.

| Test case | Input | Expectation |
|---|---|---|
| Null first/last | `["b", null, "a"]` | Matches `nullsFirst/nullsLast` |
| Reversed direction | `["a", null, "z"]` | Descending still keeps nulls last if contract requires |
| Empty string | `["a", ""]` | Ordered per policy or quarantined |
| Missing key vs. null | One JSON without `name`, one with `name:null` | Classified separately if schema requires |
| Wrong type | `name:123` | Never coerced to string for sorting |
| Case sensitivity | `"Java"` and `"java"` | Matches declared case sensitivity level |
| Diacritics | `"Ao"`, `"Áo"`, `"áo"` | Matches verified locale collation |
| NFC/NFD strings | `"\u00E1"` and `"a\u0301"` | Equivalent after canonical normalization if policy uses NFC |
| Tie | Two records with same name, different IDs | Secondary key enforces deterministic order |
| Comparator contract | Many random triples A, B, C | No sign-antisymmetry, transitivity, or equivalence violations |
| TreeSet | `"Java"`, `"java"` | Explicit awareness of key merging when comparator returns 0 |
| Top-K boundary | Multiple tied records at K | Handles exact K or all ties properly |
| K = 0 | Any set | Valid empty list result |
| K > N | Fewer than K records | Returns all N records per policy |
| Top-K with nulls | Multiple null names | Nulls are not "dropped" if policy is only `nullsLast` |
| Reordered input | Same set with different encounter orders | Total order with tie-breaker yields identical output |
| Distributed | Partitioned in two different ways | Merge yields same Top-K when algorithm assumptions hold |
| Late event | Window revenue changes after publish | Top-K updates/reconciles per policy |
| Locale/JDK change | Same Vietnamese string set across two runtimes | Detects collation drift before publishing |

### Testing Comparator Properties

On a finite test dataset, you can check comparator invariants:

```java
import java.util.Comparator;
import java.util.List;

static <T> void verifyComparator(
        List<T> values, Comparator<T> cmp) {
    for (T a : values) {
        for (T b : values) {
            int ab = Integer.signum(cmp.compare(a, b));
            int ba = Integer.signum(cmp.compare(b, a));
            if (ab != -ba) {
                throw new AssertionError("Sign symmetry violated");
            }

            for (T c : values) {
                int bc = cmp.compare(b, c);
                int ac = cmp.compare(a, c);

                if (ab > 0 && bc > 0 && ac <= 0) {
                    throw new AssertionError("Transitivity violated");
                }
                if (ab < 0 && bc < 0 && ac >= 0) {
                    throw new AssertionError("Transitivity violated");
                }
                if (ab == 0 && Integer.signum(ac)
                        != Integer.signum(cmp.compare(b, c))) {
                    throw new AssertionError(
                            "Comparator equivalence inconsistent");
                }
            }
        }
    }
}
```

This is a property-test example for small datasets (roughly **O(N³)** complexity), not a production algorithm for large data. Include **null** test cases if the comparator is designed to accept nulls; do not pass null objects into a comparator that only handles nulls on a key field.

## 15. Metrics and Audit Information

A pipeline with sorting/Top-K selection should track:

| Metric | Explanation |
|---|---|
| `records_seen_total` | Input record count |
| `sort_key_missing_total` | Key absent per schema |
| `sort_key_null_total` | Key present but null |
| `sort_key_invalid_total` | Key wrong type, empty, or malformed |
| `records_quarantined_total` | Records routed to the error branch |
| `sort_duration_seconds` | Time spent sorting/selecting candidates |
| `topk_candidates_total` | Number of records evaluated |
| `topk_output_count` | Number of records actually emitted |
| `topk_tie_at_boundary_total` | Count of ties occurring at the K boundary |
| `sort_state_bytes` / `sort_spill_bytes` | Memory and temporary disk used for sorting |
| `window_topk_revision_total` | Number of times a window's top-K had to be revised |
| `sort_policy_version` | Configuration version applied to output (low-cardinality metadata/label) |

Avoid attaching individual names, product IDs, or raw records as **metric labels** due to high cardinality; use controlled logs/traces when investigating. For sensitive data, log only what is necessary to avoid exposing PII.

If top-K includes only valid records, always report **total rejected/quarantined counts**; a clean-looking output list does not prove the input was error-free.

## 16. Common Mistakes and How to Prevent Them

1. **Calling `Comparator.comparing(Row::name)` on nullable data.** Prone to NPE; define a null policy or validate first.
2. **Using `nullsLast(...).reversed()` thinking nulls stay last.** Reversing the whole comparator moves nulls to the front.
3. **Treating missing and explicit null as identical.** Can mask schema bugs or misinterpret update operations.
4. **Equating empty string with null.** `""` is a present value; the contract must decide whether it is valid.
5. **Using `String.compareTo` and calling it "Vietnamese A–Z."** That is UTF-16 order, not locale-aware collation.
6. **Skipping Unicode normalization when business keys need canonical equivalence.** Can split one name into multiple groups due to precomposed/combining forms.
7. **Calling `toLowerCase()` with the default locale.** Risks non-reproducibility across machines or wrong linguistic rules.
8. **Omitting a secondary key for top-K or pagination.** Results can shift when input order changes.
9. **Using a case-insensitive comparator in `TreeSet` without intending deduplication.** Values that differ under `equals` get merged.
10. **Sharing the exact same comparator definition across display, join, and grouping without checking semantics.** Pretty display sorting does not prove business-key equivalence.
11. **Materializing an entire stream to fetch a few records.** `sorted().limit(K)` can consume far more memory than a bounded heap.
12. **Assuming local sort equals global sort.** Merge/global ordering under the same policy is required.
13. **Assuming streaming top-K never changes after publishing.** Late data and aggregate updates can alter results.
14. **Not versioning collation across JDK/engine upgrades.** Sort order can change across runtimes.

## 17. Checklist for Finalizing a String Comparison Contract

- [ ] Distinguished missing, null, empty, wrong-type, and valid values; dedicated routing exists for invalid mandatory fields.
- [ ] Explicitly chosen ascending/descending and null placement for **each key**, including under reversals.
- [ ] Defined binary, case-insensitive, or locale-aware comparison; selected strength and required Unicode normalization.
- [ ] Verified `Collator` and runtime changes against a real Vietnamese dataset.
- [ ] Included a stable secondary key when primary comparison ties; distinguished business-rank ties from total-order ties.
- [ ] Verified whether the comparator is consistent with `equals` before using `TreeSet`/`TreeMap`.
- [ ] For top-K, chose exact-K or all-ties, and handled K=0, K>N, and null data.
- [ ] For batch, established snapshot, policy version, and record reconciliation.
- [ ] For streaming, defined windows, watermarks, late events, TTL, and top-K update mechanisms.
- [ ] For distributed execution, ensured workers share the same comparator, collation, null policy, secondary keys, and merge/global sort mechanism.
- [ ] Added property tests for comparator invariants, determinism under input permutation, and sort-key quality metrics.

**Key takeaway:** `nullsFirst/nullsLast` controls **where nulls go**, while `String.compareTo`, `Collator`, or a custom comparator controls **the order of non-null strings**. Combine validation for missing data, declared Unicode normalization, and stable tie-breakers so sorting, top-K selection, pagination, and distributed processing in DATA_PROCESSING yield correct, verifiable, and reproducible results.
