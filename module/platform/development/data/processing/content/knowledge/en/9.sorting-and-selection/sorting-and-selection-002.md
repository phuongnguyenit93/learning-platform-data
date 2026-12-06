# Multi-Field Sorting with Tie-Breaking Rules

In a data pipeline, a requirement like "sort the transactions" is rarely enough to produce correct, reproducible results. Two transactions can share the same priority, timestamp, or monetary amount. If you sort by only a single field, the relative positions of records tied on that field can depend on read order, partitioning, or the execution run. **Multi-field sorting** defines the comparison precedence; **tie-breaking** defines what to do when one or more fields are equal.

In the **Sorting and Selection** chapter of the **DATA_PROCESSING** module, this skill connects directly to normalization, filtering, transformation, grouping, joining, aggregation, and Top-K selection with Java Collections and the Stream API. A clear ordering contract also enables stable pagination, selecting the latest record per key, emitting reconcilable batch reports, and merging results across distributed workers. For continuous streaming sources, time boundaries and state are additionally required to know which dataset is being sorted.

## 1. Multi-Field Ordering and Tie-Breaking Rules

Suppose processing requests must be sorted under this contract:

1. **`priority` descending**: higher priority is processed first.
2. **`eventTime` ascending**: within the same priority, earlier events come first.
3. **`amountUsd` descending**: when priority and time match, larger amounts come first.
4. **`sourceId` ascending**, then **`orderId` ascending**: final tie-breaker using stable identifiers.

This rule is **lexicographic ordering** over a key tuple: compare the first field; if they differ, decide immediately; if equal, move to the next field. A later field only takes effect when all preceding fields are tied.

| Record | priority | eventTime (UTC) | amountUsd | sourceId | orderId |
|---|---:|---|---:|---|---|
| A | 9 | 08:00 | 200.00 | GW | ORD-002 |
| B | 9 | 08:00 | 200.00 | GW | ORD-001 |
| C | 9 | 08:00 | 250.00 | GW | ORD-003 |
| D | 9 | 07:00 | 100.00 | GW | ORD-004 |
| E | 8 | 06:00 | 500.00 | GW | ORD-005 |

Assume all times in the table are on **2026-11-29 UTC**. **Result order: D → C → B → A → E.** D comes first because it occurred earliest within priority 9; C follows D but precedes B/A due to a larger amount at 08:00; B precedes A because `ORD-001` precedes `ORD-002` in code order; E is last because its priority is 8, despite its early time and large amount.

Key takeaway: the rule "`eventTime` ascending" does **not** override "`priority` descending." The column comparison sequence is part of the business contract.

## 2. Sort Keys, Business Keys, and Uniqueness

Distinguish three concepts:

| Concept | Purpose | Example |
|---|---|---|
| **Primary sort key** | Identifies the most important criterion | `priority` |
| **Tie-breaker keys** | Distinguish records when preceding criteria match | `eventTime`, `amountUsd`, `sourceId`, `orderId` |
| **Business identifier key** | Identifies which entity the record/event belongs to | `(sourceId, orderId)` |

A sort key is not necessarily a unique key. Two records with the same priority are still two distinct records. In this example, the pair `(sourceId, orderId)` is **assumed unique and stable within the normalized record set**. Placed at the end of the comparison chain, that pair ensures two distinct records can be told apart if preceding fields tie.

If the source can emit multiple versions of the same `(sourceId, orderId)`, you must **select one version or append a stable revision/version** before claiming the ordering is unique. Appending `UUID.randomUUID()` or `Instant.now()` at sort time is **not** a valid tie-breaker for reproducible results: replaying the same record would yield a different key.

Sometimes ordering only needs to group records into *tied ranks* (such as shared rankings) rather than distinguishing every record. In that case, explicitly separate "equal under ranking criteria" from "unique presentation order": users may expect everyone with the same score to share a rank, while a paginated UI still needs a final ID to place them in deterministic positions.

## 3. Preconditions: Normalize Before Comparing

A syntactically valid comparator can still yield wrong results if fields lack consistent semantics.

| Field | Input contract | Common mistake |
|---|---|---|
| `priority` | Integer within the published priority range, higher means more urgent | One source treats 1 as highest, another treats 9 as highest |
| `eventTime` | `Instant` of the event time, not an ambiguous timezone string | Comparing datetime strings under different locales or confusing with ingestion time |
| `amountUsd` | Non-negative `BigDecimal` in USD; do not use `double` for money | Mixing USD/EUR or comparing `"100"` and `"9"` as strings |
| `sourceId` / `orderId` | Non-empty IDs; consistent casing and normalization rules | Uppercasing in one worker while leaving raw casing in another |
| Missing data | `null` handling must be decided upfront | Dropping rows in one place and pushing `null` first elsewhere without a contract |

For example, `"9" > "100"` in lexicographic string comparison, even though `9 < 100` numerically. A date string `"02/12/2026"` cannot be used for global sorting without knowing the date pattern and timezone. If records use different currencies, include `amount` in the comparator only after converting or grouping by currency per business rules.

A sound pipeline typically follows this sequence:

```text
Source -> parse/validate -> normalize -> filter -> compute comparison keys
       -> sort/Top-K -> group/join/aggregate or emit output
```

Sorting does not always precede grouping/joining. Sorting to pick the latest record per group can be applied **within each group**; sorting for a report is often applied **after aggregation** to order the results. Where sorting sits depends on the goal and cost, and should be stated explicitly in the contract.

## 4. Java 17: Building a Multi-Level `Comparator`

The example uses an immutable `record` so each record carries all fields needed for comparison. Input parsing/validation is assumed to guarantee: compared fields are non-`null`, `priority` is valid, monetary amounts are in USD, and the identifier pair is unique.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Comparator;
import java.util.List;

record OrderRow(
    String sourceId,
    String orderId,
    int priority,
    Instant eventTime,
    BigDecimal amountUsd
) {}

final class OrderRanking {
    private OrderRanking() {}

    // Contract: priority DESC, eventTime ASC, amountUsd DESC,
    //           sourceId ASC, orderId ASC.
    static final Comparator<OrderRow> BEST_FIRST =
        Comparator.comparingInt(OrderRow::priority)
            .reversed()
            .thenComparing(OrderRow::eventTime)
            .thenComparing(
                OrderRow::amountUsd,
                Comparator.reverseOrder()
            )
            .thenComparing(OrderRow::sourceId)
            .thenComparing(OrderRow::orderId);

    static List<OrderRow> sortedCopy(List<OrderRow> input) {
        return input.stream()
            .sorted(BEST_FIRST)
            .toList();
    }
}
```

Usage:

```java
List<OrderRow> input = List.of(
    new OrderRow("GW", "ORD-002", 9,
        Instant.parse("2026-11-29T08:00:00Z"),
        new BigDecimal("200.00")),
    new OrderRow("GW", "ORD-001", 9,
        Instant.parse("2026-11-29T08:00:00Z"),
        new BigDecimal("200.00")),
    new OrderRow("GW", "ORD-003", 9,
        Instant.parse("2026-11-29T08:00:00Z"),
        new BigDecimal("250.00")),
    new OrderRow("GW", "ORD-004", 9,
        Instant.parse("2026-11-29T07:00:00Z"),
        new BigDecimal("100.00")),
    new OrderRow("GW", "ORD-005", 8,
        Instant.parse("2026-11-29T06:00:00Z"),
        new BigDecimal("500.00"))
);

List<OrderRow> sorted = OrderRanking.sortedCopy(input);
List<String> ids = sorted.stream().map(OrderRow::orderId).toList();
// [ORD-004, ORD-003, ORD-001, ORD-002, ORD-005]
```

**Why does this comparator produce the right order?**

- `comparingInt(OrderRow::priority).reversed()` reverses **only the first priority comparator** before chaining the other criteria.
- `thenComparing(OrderRow::eventTime)` uses the natural order of `Instant`: earlier instants come first.
- `thenComparing(OrderRow::amountUsd, Comparator.reverseOrder())` reverses **only the monetary amount**.
- The final two `thenComparing` calls use IDs to break ties. When the ID pair is unique, the comparator will not treat two distinct records as equal after comparing all five fields.

`Stream.sorted(comparator)` returns a sorted stream and `toList()` creates the result list. For a finite input `List`, this is clear and leaves `input` unmodified. If you need to sort a mutable list in place, use `list.sort(BEST_FIRST)`; do not call `sort` on `List.of(...)` or lists returned by `Stream.toList()` because they are unmodifiable.

### A Very Common Pitfall with `reversed()`

The two snippets below are **not equivalent**:

```java
// CORRECT: priority descending, eventTime ascending.
Comparator<OrderRow> c1 =
    Comparator.comparingInt(OrderRow::priority)
        .reversed()
        .thenComparing(OrderRow::eventTime);

// DIFFERENT CONTRACT: reverses the entire chained comparator.
Comparator<OrderRow> c2 =
    Comparator.comparingInt(OrderRow::priority)
        .thenComparing(OrderRow::eventTime)
        .reversed();
// c2: priority descending, eventTime also descending.
```

Place `reversed()` **immediately after the comparator of the field to reverse**, or pass `Comparator.reverseOrder()` for that specific field. Never end the entire chain with `reversed()` when you only want to flip one criterion's direction.

## 5. Strong-Enough Tie-Breaking: From Ranking to Unique Order

When a comparator returns `0`, it only means **the two elements are indistinguishable under the declared chain of criteria**. It does not prove the two records represent the same event or share identical content.

For instance, if you sort only by `priority` and `eventTime`:

```java
Comparator<OrderRow> incomplete =
    Comparator.comparingInt(OrderRow::priority)
        .reversed()
        .thenComparing(OrderRow::eventTime);
```

Transactions B and C in the earlier table share the same `priority` and `eventTime`, so `incomplete.compare(B, C) == 0`, even though their amounts and IDs differ. If the table is populated from two partitions without a stable input order, the two transactions can swap places across runs. Therefore, when a total order over unique records is required, add a final tie-breaker that is **stable and unique within the scope being sorted**.

### Stable Sort Does Not Replace Tie-Breaking

A **stable** sort preserves the initial relative order of two elements when the comparator returns `0`. For a `List` with an encounter order, `Stream.sorted` guarantees stability on ordered streams; `List.sort` is also a stable sort.

However, stability means **preserving input order**, which does not mean the input order is always identical:

- Input collected from `HashMap`/`HashSet` has no guaranteed encounter order.
- A database query without `ORDER BY` makes no row-order guarantee.
- Multiple partitions can arrive and merge in different timings.
- Replays or batch reruns can read files in a different sequence.

Thus, for paginated reports, Top-K, data exports, or post-incident replay, **break ties with a stable identifier** rather than relying solely on a stable sorting algorithm.

### When to Intentionally Preserve Tied Groups?

When ranking employees by sales, two people with equal scores may need to **share the same rank**. In that case:

1. Use a first comparator covering only the **ranking criteria** to identify tied groups.
2. Add a **stable ID** in a presentation comparator so display/pagination order is deterministic.
3. Compute rank from the ranking criteria; **do not** assign different ranks merely because two IDs differ.

Separating "rank" from "display position" prevents a final tie-breaker from unintentionally breaking shared-rank semantics.

## 6. Comparator Contracts and Pitfalls to Avoid

A `Comparator` used in sorting, `PriorityQueue`, and ordered structures must satisfy a consistent ordering relation. Key properties:

- **Sign antisymmetry:** the sign of `compare(a,b)` must be the opposite of `compare(b,a)`.
- **Transitivity:** if `a < b` and `b < c`, then `a < c` under the comparator.
- **Consistency at point of use:** compared data does not mutate during sorting; the same two values under the same configuration must yield the same result.
- **Comparator equality:** `compare(a,b)==0` may differ from `a.equals(b)`. That can be valid, but you must understand the consequences if the comparator serves as the equivalence relation in `TreeSet`/`TreeMap`.

Illustrative mistakes:

| Mistake | Problem | Fix |
|---|---|---|
| `(int) (a.amount - b.amount)` | Can overflow or truncate fractional digits | Use `Integer.compare`, `Long.compare`, `BigDecimal.compareTo` |
| Returning only `1` or `-1`, even when equal | Violates comparator contract | Return `0` when criteria are equal |
| Using `Math.random()` in a comparator | Same pair gives different results each time | Use deterministic, immutable keys |
| Comparing `"100"` and `"9"` as text | Wrong numeric order | Parse into numeric types first |
| Mutating `priority` of an element inside a `TreeSet` | Corrupts ordered structure invariants | Use immutable types; remove and reinsert properly |
| Comparing amounts without checking currency | Mixes incompatible quantities | Convert currency or group by currency |
| Ignoring `NaN`/`Infinity` in `double` | Floating-point ordering has special values | Define validity policy; consider `BigDecimal` for money |

With `BigDecimal`, `compareTo` compares numeric value: `new BigDecimal("1.0")` and `new BigDecimal("1.00")` have `compareTo(...) == 0`, while `equals(...)` may return `false` due to differing scales. This is another reason not to use a monetary comparator to conclude two records are identical objects. In a `TreeSet<BigDecimal>` using natural order, those two numbers are treated as occupying the same comparison position and only one element is retained; choose data structures deliberately.

## 7. Missing Values, Localized Text, and Time Keys

### 7.1. `null` Policy

If `eventTime` is permitted to be missing and you want those records pushed to the end **within the same priority group**, you can define:

```java
import java.time.Instant;
import java.util.Comparator;

Comparator<OrderRow> withMissingTimes =
    Comparator.comparingInt(OrderRow::priority)
        .reversed()
        .thenComparing(
            OrderRow::eventTime,
            Comparator.nullsLast(Comparator.naturalOrder())
        )
        .thenComparing(OrderRow::sourceId)
        .thenComparing(OrderRow::orderId);
```

Under this contract, two records with equal priority and `null` `eventTime` still break ties by ID. **`nullsLast` applies to the timestamp field**, not to `null` values in the ID fields. If the timestamp is mandatory to determine business order, reject missing-field records at validation time instead of silently sorting them last.

The `null` policy must remain consistent when moving from Java to SQL or distributed engines. Default `NULLS FIRST/LAST` rules vary across databases and sort directions; declare them explicitly when crossing systems.

### 7.2. Locale-Aware Text Comparison

For person or product names, Unicode code-unit order does not necessarily match the linguistic order users expect. Java provides `Collator` for locale-based sorting, for example:

```java
import java.text.Collator;
import java.util.Comparator;
import java.util.Locale;

Collator viCollator = Collator.getInstance(
    Locale.forLanguageTag("vi-VN")
);
Comparator<String> displayOrder =
    (a, b) -> viCollator.compare(a, b);
```

`Collator` and its configuration should be scoped appropriately; do not share a mutable instance across threads while mutating settings concurrently. Locale, accent/case sensitivity strength, and runtime/version-dependent collation data can affect ordering; normalize and pin the contract if output must be reproducible across machines.

For **technical keys** like `customerId` or `orderId`, you generally want deterministic schema comparison rules (after ID normalization) rather than human-name display collation. If the collation comparator treats two distinct strings as equal, append a stable ID last to avoid ambiguous presentation order if the contract requires it.

### 7.3. Time and Timezone

Compare normalized `Instant` values when sorting by actual occurrence time. `2026-11-29T09:00:00+07:00` and `2026-11-29T02:00:00Z` represent the **exact same instant**, despite differing strings. If the problem requires sorting by a branch's business date, select the `ZoneId` per contract and convert to `LocalDate` before comparing. Do not infer timezone from string formatting or user language.

Some systems distinguish **`eventTime`** from **`receivedAt`**: the two fields yield different orders when events arrive late. Choose one field by business meaning, and use the other only as a tie-breaker if acceptable and guaranteed stable.

## 8. Full Sort or Top-K Selection?

If every element is needed in order, a full sort is appropriate at a typical cost of roughly `O(n log n)`, with memory depending on the implementation and data source. When you only need the **top K elements**, sorting the entire dataset is not always necessary.

### 8.1. Direct Approach with the Stream API

```java
List<OrderRow> firstTen = input.stream()
    .sorted(OrderRanking.BEST_FIRST)
    .limit(10)
    .toList();
```

Semantically right for a finite set with a clear comparator; however, `sorted` is a stateful operation that generally must inspect the entire source before determining the Top-K. Do not assume `sorted().limit(k)` buffers only K records in RAM across all implementations.

### 8.2. Top-K with a Bounded Heap

When only the K best results are needed, maintain a `PriorityQueue` holding at most K elements. The priority queue is ordered with the **worst element among the K retained elements at the head**, so it can be replaced quickly when a better element arrives.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

final class TopOrders {
    private TopOrders() {}

    static List<OrderRow> bestK(
            Iterable<OrderRow> source, int k) {
        if (k < 0) {
            throw new IllegalArgumentException("k must not be negative");
        }
        if (k == 0) {
            return List.of();
        }

        Comparator<OrderRow> bestFirst = OrderRanking.BEST_FIRST;
        // PQ.peek() must be the worst element in the retained set.
        PriorityQueue<OrderRow> heap =
            new PriorityQueue<>(bestFirst.reversed());

        for (OrderRow candidate : source) {
            if (heap.size() < k) {
                heap.offer(candidate);
            } else if (bestFirst.compare(candidate, heap.peek()) < 0) {
                heap.poll();
                heap.offer(candidate);
            }
        }

        List<OrderRow> selected = new ArrayList<>(heap);
        selected.sort(bestFirst);
        return List.copyOf(selected);
    }
}
```

For N records and K smaller than N, processing takes roughly `O(N log(K+1))` time and `O(K)` heap memory, plus `O(K log K)` to sort the K results at the end. Writing `log(K+1)` covers the `K = 1` case with linear cost. If the source has fewer than K elements, all are returned. Input preconditions remain normalized, non-`null` records with unique identifiers if a fixed final order is required.

**Why `bestFirst.compare(candidate, heap.peek()) < 0`?** The `BEST_FIRST` comparator places better elements ahead, meaning a better element compares "less than" a worse element under the sort rule. `heap.peek()` is the worst of the current K elements, so replace it only when `candidate` strictly precedes it.

Note that Top-K does not perform business deduplication on its own. If an event is delivered twice, both copies can occupy two slots in K. Deduplicate before ranking whenever the contract requires each event to appear at most once.

## 9. Per-Group Sorting and Selecting the Latest Record

Not every problem requires a global order. "Get each customer's latest order" is **per-group selection**, requiring an ordering defined within each group.

For example, select the record with the greatest `eventTime`; if timestamps match, break ties by `sourceId` and `orderId` so the result is deterministic. After normalizing data and confirming valid IDs:

```java
import java.util.Comparator;
import java.util.Map;
import java.util.function.BinaryOperator;
import java.util.stream.Collectors;

Comparator<OrderRow> latestFirst =
    Comparator.comparing(OrderRow::eventTime).reversed()
        .thenComparing(OrderRow::sourceId)
        .thenComparing(OrderRow::orderId);

// source is organized into customerId groups by the input contract.
// For example, if OrderRow had a customerId field, one could write:
// Map<String, OrderRow> latestByCustomer = rows.stream().collect(
//     Collectors.toMap(
//         OrderRow::customerId,
//         java.util.function.Function.identity(),
//         BinaryOperator.minBy(latestFirst)
//     )
// );
```

The `OrderRow` type in this chapter omits `customerId` to stay focused on the five sorting fields; the grouping snippet above is just a **pattern illustration for data models that include a group key**. For standalone runnable code using the record from Section 4, you can group by `sourceId` (which solves a different question: the latest record per source):

```java
Map<String, OrderRow> latestBySource = input.stream().collect(
    Collectors.toMap(
        OrderRow::sourceId,
        java.util.function.Function.identity(),
        BinaryOperator.minBy(latestFirst)
    )
);
```

`BinaryOperator.minBy(latestFirst)` picks the element that **comes first** under the comparator—here the newer timestamp; when timestamps tie, `sourceId` then `orderId` break the tie. Using `maxBy` with an already reversed comparator produces the opposite of what was intended.

For an unbounded streaming source, there is no "final latest record" for a key without defining a window, deadline, watermark, or update policy. You need per-key state and retention limits; calling `collect` on an infinite Java stream without termination produces no final output.

## 10. Stable Pagination: `ORDER BY` and Keyset

Sorting for pagination requires a **unique, deterministic** order. Under the same `OrderRow` schema assumptions, the corresponding SQL is:

```sql
SELECT source_id, order_id, priority, event_time, amount_usd
FROM orders
ORDER BY
    priority DESC,
    event_time ASC,
    amount_usd DESC,
    source_id ASC,
    order_id ASC
LIMIT 50;
```

Omitting `source_id, order_id` leaves transactions tied on the first three fields without deterministic positions; they can shift pages between two queries. Adding tie-breaker fields makes the order deterministic **for a fixed dataset**, though it does not solve every case of data mutating during pagination.

### Keyset/Cursor Pagination

With a multi-field ordering, the cursor for the next page must carry the **full tuple of keys needed to distinguish the last position**, such as:

```text
(priority=9, eventTime=08:00, amountUsd=200.00,
 sourceId=GW, orderId=ORD-002)
```

The next-page predicate must find elements that **follow** that key tuple under the exact comparator, with lexicographic branches matching each ASC/DESC direction. You cannot just use `event_time > cursorTime` because that ignores `priority`, `amount`, and timestamp ties. In SQL dialects supporting tuple comparisons, be careful when ASC and DESC directions are mixed; direct natural-order tuple comparison may **not be equivalent** to a mixed-direction comparator.

On a changing table, a stable cursor alone still does not guarantee a consistent snapshot. Rows inserted or updated after the first page can alter the result set; pages may not represent the same point in time. When duplicate-free, gap-free pagination over a fixed set is required, combine a **snapshot/transaction or snapshot token** with an `ORDER BY` that breaks all ties.

## 11. Impact in Batch, Streaming, and Distributed Processing

### 11.1. Batch

In finite batch jobs, the straightforward approach is to read finalized data, normalize it, and run `sorted(BEST_FIRST)`. If the dataset exceeds RAM, use **external sort**: sort chunks, write sorted runs, and perform a **k-way merge** to produce one globally ordered stream. All runs must share the same comparator, normalization version, dataset snapshot, and `null` policy.

If only Top-K is required, a heap reduces memory usage. When writing output files, record metadata including input snapshot, comparator version, timezone/currency, record count, and checksum to reproduce the order. Changing chunk size or batch splitting must not change the result order when the comparator defines a unique order over a consistent source.

### 11.2. Streaming

Continuous sources can emit late events and have no natural end. You cannot globally sort an unbounded stream and emit a "final result" without **processing boundaries**. Common designs include:

- **Windowed sorting:** collect events belonging to `[start, end)` by event time, then sort when emission conditions are met per watermark/completion policy.
- **Continuously updated Top-K:** maintain state of the K best elements per group or window; emit updates when positions change.
- **Point-in-time ranking:** must define update/delete/retraction events and how stale contributions are removed.

Watermarks estimate event-time progress; they do not guarantee no further late events will arrive. If late updates exist, the sink needs stable result keys and update versions so order/Top-K can be adjusted safely. You must also bound state retention, buffers, and apply backpressure when downstream slows down. `java.util.stream.Stream` does not provide streaming runtime watermarks, checkpoints, or backpressure on its own.

### 11.3. Distributed Processing

In distributed execution, each partition can sort locally, but **concatenating locally sorted lists does not produce a global order**. Sorted sequences must be merged using the **same comparator**, or range-partitioned and sorted consistently with partition boundaries.

For example:

```text
Partition A (sorted): priority 9, 7, 3
Partition B (sorted): priority 8, 6, 4

Concatenate A + B -> 9,7,3,8,6,4    (wrong global order)
Merge             -> 9,8,7,6,4,3    (correct under priority DESC)
```

If workers use different comparator, locale, or timezone versions, merging no longer preserves the right order. For reproducible global ranking, workers need the same schema, normalization rules, comparator version, and unique tie-breaker. For summed amounts or ranking by computed scores, overflow handling, precision, and rounding rules must also match.

**Distributed Top-K:** each partition can pick its local Top-K under the same comparator, then merge and pick the global Top-K. For pure Top-K selection on a fixed set, an element outside its partition's Top-K cannot be in the global Top-K (when the comparator defines a unique order), which cuts network transfer. Prerequisites are complete, non-duplicate partitioning, consistent K, and a stable global tie-breaker. If late events, updates, or deletes occur, dedicated state update and recovery mechanisms are needed.

## 12. Verifying Sorting Rules

Testing a comparator must use records that **deliberately tie on multiple fields**, not just completely distinct values.

| Test case | Input data | Expected result |
|---|---|---|
| Primary key | priority 9 vs. 8, opposing times/amounts | 9 precedes 8 regardless of trailing fields |
| Priority tie | Equal priority; eventTime 07:00 vs. 08:00 | 07:00 precedes 08:00 |
| Priority and time tie | Equal priority/eventTime; 250 USD vs. 200 USD | 250 precedes 200 |
| Three-field tie | Equal priority/time/amount; IDs ORD-001 vs. ORD-002 | ORD-001 precedes ORD-002 |
| Different sources | Same `orderId` with different `sourceId` | Not treated as the same ID when contract uses the key pair |
| Reversed input order | Same set with randomized input order | Final output lists match when tie-breaker is unique |
| Nulls | Missing timestamp where permitted | Follows `nullsLast` or rejects per contract |
| Numeric units | Source strings `"100"` and `"9"` | Compared after numeric parsing, not lexicographically |
| Comparator contract | Triples of adjacent/close records | No violations of sign antisymmetry or transitivity |
| Top-K | Compare heap Top-K against full sort + limit K | Exact same set and order of selected elements |
| Partitioning | Sort across workers then merge | Same global order as a single-pass sort |
| Pagination | First page ends in the middle of tied records | No skipped/duplicated items with full cursor and stable snapshot |

Basic Java verification example using the records from Section 4:

```java
List<String> expected = List.of(
    "ORD-004", "ORD-003", "ORD-001", "ORD-002", "ORD-005"
);
List<String> actual = OrderRanking.sortedCopy(input).stream()
    .map(OrderRow::orderId)
    .toList();
if (!actual.equals(expected)) {
    throw new AssertionError("Wrong multi-field sort order: " + actual);
}

List<String> topThree = TopOrders.bestK(input, 3).stream()
    .map(OrderRow::orderId)
    .toList();
if (!topThree.equals(expected.subList(0, 3))) {
    throw new AssertionError("Wrong Top-K");
}

List<OrderRow> reversedInput = new java.util.ArrayList<>(input);
java.util.Collections.reverse(reversedInput);
if (!OrderRanking.sortedCopy(reversedInput)
        .equals(OrderRanking.sortedCopy(input))) {
    throw new AssertionError("Result depends on input order");
}
```

In production systems, add cases for duplicate IDs, missing data, keys changing across replays, differing timezones, boundary-adjacent amounts, high load, and post-sort joins/grouping. When running across multiple workers, test both k-way merge and distributed Top-K selection under different partitioning schemes.

## 13. Multi-Field Comparator Design Checklist

Before putting a sorting rule into a pipeline, answer these questions:

1. What is the **precedence order of fields** and is each ASC or DESC? Are there tie examples at every level?
2. Have fields been **normalized for type, unit, currency, and time**?
3. Is a **unique, reproducible** display order needed, or should **tied groups** be preserved under business criteria?
4. Is the final tie-breaker **stable and unique within the dataset scope**? How are multiple revisions of an ID handled?
5. How are `null` values, empty strings, unknown enums, and missing timestamps handled?
6. Is the comparator consistent, transitive, independent of clocks/randomness, and free of data mutation?
7. Should you full-sort, pick Top-K, or sort per group/window to fit memory and latency?
8. When paginating or running distributed, are there a **snapshot/cut**, full-key cursor, and a unified comparator version?
9. When the source updates or late events arrive, do consumers need **updates/retractions** or only final results?
10. Have invariants been tested under input reordering, batch/partition splits, replays, and tie scenarios?

**Conclusion:** multi-field sorting is an **ordering selection contract**, not just a `sorted` call. Explicitly publish field precedence, comparison direction, data semantics, and final tie-breaking with a stable key. Combining that contract with input normalization, a sound comparator, appropriate snapshots, and tie-scenario tests enables your pipeline to produce deterministic orders for reports, pagination, Top-K, batch, and distributed processing.
