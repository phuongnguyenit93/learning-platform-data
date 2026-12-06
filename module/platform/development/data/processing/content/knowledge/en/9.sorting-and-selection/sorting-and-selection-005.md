# Stable Sorting and the Need to Preserve Relative Order

> **Chapter:** Sorting and Selection  
> **Module:** DATA_PROCESSING — Designing data processing pipelines across normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; addressing batch, streaming, distributed processing, state, time windows, backpressure, errors, and result verification.

A transaction processing system needs to rank records by descending priority. If three transactions share the same priority, users expect them to **keep their ingestion order** for easy reconciliation. An algorithm could output priorities in the right order while shuffling those three transactions. In that case, the result is still "sorted," yet it breaks the business requirement.

**Stable sorting** solves this exact problem: elements considered *equal* by the comparator must preserve their relative order from the input sequence. Stability is especially useful in multi-criteria processing, top-K selection, displaying tied records, and chaining transformation stages. However, a stable sort **does not create a consistent input order** on its own when the source is unordered or partitions emit data without a shared merge convention.

## 1. Learning Outcomes

After this lesson, learners can:

1. Formulate stability precisely in terms of a comparator and element positions, distinguishing stability from sorting by the right key.
2. Explain why preserving relative order matters in leaderboards, processing schedules, auditing, filtering, and top-K selection.
3. Use Java APIs such as `List.sort`, `Collections.sort`, `Arrays.sort` for objects, and `Stream.sorted` in alignment with their stability contracts.
4. Distinguish encounter order, map key order, concurrent execution order, and global order in distributed systems.
5. Combine multiple keys via `Comparator.thenComparing` or multi-pass stable sorts; know when secondary keys are required for determinism.
6. Design pipelines for batch, streaming/windows, and distributed processing without accidentally losing order; test tied-key cases thoroughly.

## 2. What Does Stability Mean?

Suppose the input list arrives in this order:

| Initial index | Transaction | Priority |
| ---: | --- | ---: |
| 0 | A | 2 |
| 1 | B | 1 |
| 2 | C | 2 |
| 3 | D | 2 |
| 4 | E | 1 |

Sorting **descending by priority** can produce:

- **Stable:** `A, C, D, B, E`. Priority-2 items retain `A → C → D`; priority-1 items retain `B → E`.
- **Unstable:** `D, A, C, E, B`. Priorities are still in descending order, yet transactions with identical priority swapped positions.

If `compare(a, b) == 0`, the comparator treats two elements as equal **under the sort criterion**, even if `a.equals(b)` is `false`. For example, two orders with different IDs can share the same priority.

Formal statement: given an input sequence `x₀, x₁, ..., xₙ₋₁`, sorting by comparator `cmp` is stable if for all `i < j` such that `cmp(xᵢ, xⱼ) == 0`, element `xᵢ` still appears before `xⱼ` in the output.

This condition **does not force** two elements with different priorities to keep their original order. The essence of sorting is moving elements to satisfy key order; stability protects order *only within each group of equal keys*.

### Visual Diagram

```text
Input (in encounter order):    A(2)  B(1)  C(2)  D(2)  E(1)
                                     |           |
Sort priority descending:      A(2)  C(2)  D(2)  B(1)  E(1)
                              \______ ___/      \___/
                                 A,C,D            B,E
                           internal order unchanged
```

## 3. Why Does Relative Order Matter?

### 3.1. Maintaining User-Facing Consistency

If a dashboard only specifies "highest priority first," tied records usually need to keep their previously displayed order. If tied ranks shuffle randomly on every refresh, users struggle to compare rows and may think the underlying data changed.

However, **stability preserves only the input order of that particular run**. If an API source returns tied records in different orders across queries, a stable sort preserves *two different input orders* and still produces two different outputs. When page results must stay fixed across runs, design a **deterministic secondary key**.

### 3.2. Protecting Arrival Order Within an Ordered Stream

For example, a system receives two commands of equal priority within one partition and has a "first arrived, first served" rule. When sorting the table by priority, a stable sort protects the arrival order of those two commands in that partition **when the input has a reliable arrival order**.

Do not rely on stability to implicitly claim FIFO fairness across concurrent sources without defining "first arrived" via a timestamp, sequence number, or shared arbitration order.

### 3.3. Combining Multi-Criteria Orders

A summary table is first sorted by ascending timestamp, then stably sorted by descending priority. Within each priority group, the chronological order from the first pass is preserved.

This constructs a multi-key order by sorting from **secondary key first to primary key last**. Using an unstable algorithm on the final pass destroys the earlier pass's work.

### 3.4. Explaining Top-K Selection

When a list is stably sorted by descending score, `limit(K)` favors records that appeared earlier in the tied group at the cutoff boundary. This is a meaningful policy if "input order" is trusted business information. For reports that must be reproducible independently of input order, add an explicit secondary key.

## 4. Which Java APIs Guarantee Stable Sorting?

| API | Key characteristic | Caveat |
| --- | --- | --- |
| `List.sort(Comparator)` | **Stably** sorts elements in the list | Mutates the list in place; list must support `set` |
| `Collections.sort(List, Comparator)` | **Stably** sorts | Operates on the original list; typically delegates to `List.sort` |
| `Arrays.sort(T[], Comparator)` | **Stably** sorts object arrays | Differs from primitive array sorting |
| `Stream.sorted(Comparator)` | **Stable on ordered streams** | Stability is not guaranteed on unordered streams |
| `Stream.sorted()` | Stable on ordered streams under natural order | Elements must support natural ordering (`Comparable`) |
| `PriorityQueue` | Does **not** provide FIFO order for equal-priority elements | Polls by comparator; tie order is not guaranteed |
| `HashMap` / `HashSet` | Does not guarantee encounter order by insertion | Using `values()` or `stream()` does not yield a reliable initial order |
| `LinkedHashMap` / `LinkedHashSet` | Maintains a defined traversal order per configuration | Useful for preserving insertion order, but check update/access behavior |

**Never infer stability from a generic algorithm name.** With Java APIs, rely on the exact contract of the overload and data type. `Arrays.sort(int[])` holds only `int` values with no attached payload to observe "relative order of two equal elements"; if you need to preserve an ID attached to each number, sort objects containing both the key and the ID.

### Mutating the Source List vs. Creating a New Result

```java
List<Row> input = new ArrayList<>(rows);
input.sort(Comparator.comparingInt(Row::priority)); // Mutates input

List<Row> sortedCopy = rows.stream()
    .sorted(Comparator.comparingInt(Row::priority))
    .toList(); // Creates an unmodifiable result list (Java 16+)
```

Both approaches can use the same stable comparator, yet differ in **data ownership**. In a multi-stage pipeline, sorting the original list in place can cause another stage to observe an altered order. When lists are shared, prefer a copy or `Stream.sorted().toList()` so upstream stages are unaffected.

## 5. Java 17 Example: Proving Stability via IDs

The following runs standalone on Java 17+. `Row` stores ID, region, priority, event time, and an arrival index already present in the source; `record` models the input data cleanly.

```java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public class StableSortingDemo {
    record Row(
        String id,
        String region,
        int priority,
        Instant eventTime,
        long arrivalIndex
    ) {
        Row {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(eventTime, "eventTime");
        }
    }

    private static List<String> ids(List<Row> rows) {
        return rows.stream().map(Row::id).toList();
    }

    static List<Row> stablePriorityDescending(List<Row> rows) {
        return rows.stream()
            .sorted(Comparator.comparingInt(Row::priority).reversed())
            .toList();
    }

    static List<Row> priorityThenTime(List<Row> rows) {
        Comparator<Row> order = Comparator
            .comparingInt(Row::priority).reversed()
            .thenComparing(Row::eventTime)
            .thenComparingLong(Row::arrivalIndex)
            .thenComparing(Row::id);

        return rows.stream().sorted(order).toList();
    }

    public static void main(String[] args) {
        Instant t0 = Instant.parse("2026-11-29T01:00:00Z");

        List<Row> rows = List.of(
            new Row("A", "HCM", 2, t0.plusSeconds(30), 0),
            new Row("B", "HN",  1, t0.plusSeconds(10), 1),
            new Row("C", "HCM", 2, t0.plusSeconds(20), 2),
            new Row("D", "HCM", 2, t0.plusSeconds(40), 3),
            new Row("E", "HN",  1, t0.plusSeconds(50), 4)
        );

        List<Row> stable = stablePriorityDescending(rows);
        if (!ids(stable).equals(List.of("A", "C", "D", "B", "E"))) {
            throw new AssertionError("Stable sort lost relative order");
        }

        List<Row> priorityAndTime = priorityThenTime(rows);
        if (!ids(priorityAndTime)
                .equals(List.of("C", "A", "D", "B", "E"))) {
            throw new AssertionError("Wrong multi-key order");
        }

        // Pass 1 sorts by time, pass 2 stably sorts by priority:
        // result matches multi-key order in this example.
        List<Row> twoPass = rows.stream()
            .sorted(Comparator.comparing(Row::eventTime))
            .sorted(Comparator.comparingInt(Row::priority).reversed())
            .toList();

        if (!ids(twoPass).equals(ids(priorityAndTime))) {
            throw new AssertionError("Two-pass sort differs");
        }

        System.out.println(ids(stable));         // [A, C, D, B, E]
        System.out.println(ids(priorityAndTime)); // [C, A, D, B, E]
        System.out.println(ids(twoPass));         // [C, A, D, B, E]
    }
}
```

Explanation:

1. `stablePriorityDescending` compares only `priority`. For `A`, `C`, and `D`, the comparator returns 0 for every pair because all have priority 2; `sorted` preserves `A → C → D`.
2. `priorityThenTime` compares **priority descending**, then **eventTime ascending**, `arrivalIndex`, and `id`. Because the priority-2 records have different timestamps, that group's order becomes `C → A → D`. This is **correct multi-key comparator behavior**, not a broken stable sort.
3. `twoPass` sorts by time first, then stably sorts by priority. The second pass preserves chronological order *among elements with equal priority*. This is the **sort secondary key first, primary key last** technique.
4. `arrivalIndex` in this example is an ordered index provided by the dataset. It does not automatically become a global sequence when data arrives from multiple partitions. `id` is the final tie-breaker when other comparator fields match, assuming IDs are stable and unique.
5. No operation mutates `rows`: `Stream.sorted` produces a new result; stability is verified via the **ID sequence**, not merely the `priority` sequence.

### Adding a Secondary Key Can Change Semantics

If the requirement is "priority descending, keep arrival order," use a priority-only comparator on an **input with a reliable arrival order**. Adding `thenComparing(Row::eventTime)` reorders equal-priority records by timestamp, breaking the "keep arrival order" policy even though the sort itself remains stable.

Conversely, if the requirement is "priority descending, ties broken by earliest event time," the multi-key comparator is the right one. **Stability and multi-key ordering are two distinct contracts**: stability protects elements the comparator genuinely considers equal, whereas secondary keys stop elements from being equal under the comparator.

## 6. From One Comparator to Multiple Criteria

Java provides these core methods:

```java
Comparator<Row> comparator = Comparator
    .comparingInt(Row::priority).reversed()
    .thenComparing(Row::eventTime)
    .thenComparing(Row::id);
```

Read left to right: higher priority first; on equal priority, earlier event first; if timestamps also match, lexicographic ID order.

### Common Comparator Mistakes

**Using subtraction to compare integers:**

```java
// Wrong: can overflow int.
Comparator<Row> bad = (a, b) -> b.priority() - a.priority();

// Right: use an overflow-safe comparison method.
Comparator<Row> good =
    Comparator.comparingInt(Row::priority).reversed();
```

**Forgetting null handling:** if `eventTime` can be missing, `Comparator.comparing(Row::eventTime)` can throw `NullPointerException`. Decide upfront whether records missing time go to an error stream, sit at the bottom of the ranking, or are excluded. If the business approves placing nulls last:

```java
Comparator<Row> byTimeNullLast = Comparator.comparing(
    Row::eventTime,
    Comparator.nullsLast(Comparator.naturalOrder())
);
```

In the complete class example above, the constructor forbids `eventTime = null`, so no null-handling comparator is needed there.

**Non-compliant comparator:** a comparator must be sign-consistent, antisymmetric, and transitive. If a comparator claims `A < B`, `B < C`, and `C < A`, sorting can produce wrong results or throw an exception. A comparator does not have to align with `equals` for every sort use case, yet in structures like `TreeSet` and `TreeMap`, `compare(a, b) == 0` treats two keys as duplicates and can drop elements unintentionally.

**Reversing an already-sorted list instead of reversing the comparator:**

```java
// Suppose rows was sorted ascending by priority, with tied pairs
// currently preserving arrival order.
List<Row> ascending = rows.stream()
    .sorted(Comparator.comparingInt(Row::priority))
    .toList();

// Wrong for the tie-preservation policy:
List<Row> reversedList = new java.util.ArrayList<>(ascending);
java.util.Collections.reverse(reversedList);

// Right: sort directly with the reversed comparator.
List<Row> descending = rows.stream()
    .sorted(Comparator.comparingInt(Row::priority).reversed())
    .toList();
```

`Collections.reverse` reverses the order of tied elements as well; a `reversed()` comparator still returns 0 for elements with equal keys, allowing stable sort to preserve original order within each group.

## 7. Stability Only Matters When Input Has an Order

### 7.1. Ordered Streams and Unordered Streams

```java
List<Row> orderedRows = List.copyOf(rows);

List<Row> preservesTies = orderedRows.stream()
    .sorted(Comparator.comparingInt(Row::priority))
    .toList();
```

`List` generally has a deterministic encounter order: elements at indices 0, 1, 2... On ordered streams, `sorted` carries a stability contract. When reading from a `HashSet` or calling `unordered()`:

```java
List<Row> noGuaranteedTieOrder = rows.stream()
    .unordered()
    .sorted(Comparator.comparingInt(Row::priority))
    .toList();
```

Do not assert that equal-priority elements in `noGuaranteedTieOrder` will follow the order of `rows`. `unordered()` lets the pipeline drop encounter-order constraints; stable sort has no guaranteed input order to protect.

### 7.2. `HashMap` Does Not Preserve Historical Data Order

After grouping:

```java
Map<String, List<Row>> grouped = rows.stream()
    .collect(Collectors.groupingBy(Row::region));
```

`Collectors.groupingBy` does not guarantee a map type or key iteration order by default. Do not infer region order `HCM`, `HN` from source row order. If you need to preserve the **first-appearance order of each region** when running sequentially on an ordered stream, choose:

```java
Map<String, List<Row>> groupedInEncounterOrder = rows.stream()
    .collect(Collectors.groupingBy(
        Row::region,
        LinkedHashMap::new,
        Collectors.toList()
    ));
```

Include `import java.util.Map;`, `import java.util.LinkedHashMap;`, and `import java.util.stream.Collectors;` for the two snippets. Choosing `LinkedHashMap` preserves key iteration order in the map structure during sequential accumulation; it **does not sort rows within each group by priority**. If per-group sorting is needed, stably sort each group's list using the defined comparator.

### 7.3. `distinct`, `limit`, and Input Order

On an ordered stream, `distinct` retains the first-occurring representative among elements considered equal by `equals`. On an unordered stream, which representative is kept is non-deterministic. If events duplicate on `eventId` while differing in other fields, `distinct` is insufficient: apply a deduplication policy based on business key, version number, and conflict handling.

`limit(k)` takes only the first `k` elements in encounter order (when the source is ordered). Thus:

```java
List<Integer> values = List.of(5, 9, 7);

List<Integer> topTwo = values.stream()
    .sorted(Comparator.reverseOrder())
    .limit(2)
    .toList(); // [9, 7]

List<Integer> firstTwo = values.stream()
    .limit(2)
    .sorted(Comparator.reverseOrder())
    .toList(); // [9, 5]
```

Swapping `sorted` and `limit` changes **selection semantics**, not just performance.

## 8. Combining Stability with Top-K Selection and Tie Handling

Suppose you need the **top 3 customers by revenue**. If third place has two customers tied on revenue, the system must answer "how are ties resolved?"

Three common policies:

| Policy | Result when tied | When appropriate |
| --- | --- | --- |
| Stable top-K by encounter order | Picks the element appearing earlier in an ordered input list | Display lists, queues with an established arrival order |
| Top-K with explicit tie-breaker | Picks by secondary key such as `customerId`, `eventTime`, sequence | Reports needing reproducibility across runs and partitions |
| Top-K **including all ties at the threshold** | May return more than K elements | Leaderboards wanting to keep all tied scorers |

Example:

```text
Descending scores: A(100), B(90), C(80), D(80), E(70)
K = 3

Stable top-3:         A, B, C  (C precedes D in source)
All ties at threshold:A, B, C, D  (4 elements)
Deterministic top-3:  decided by secondary-key comparator
```

If you run `sorted(...).limit(3)` on a set with an unstable encounter order, "C or D gets picked" can vary between runs. Adding an explicit tie-breaking comparator or switching the tie policy makes the result explainable.

### Top-K Pattern with Deterministic Tie-Breaking

```java
Comparator<Row> rankOrder = Comparator
    .comparingInt(Row::priority).reversed()
    .thenComparing(Row::eventTime)
    .thenComparing(Row::id);

List<Row> top3 = rows.stream()
    .sorted(rankOrder)
    .limit(3)
    .toList();
```

For very large sets, `sorted(...).limit(k)` may need to buffer/sort many elements just to pick a few. A bounded K-heap or top-K collector cuts memory, yet **`PriorityQueue` does not guarantee tie order**. When optimizing, keep the full comparator intact and sort the final result if the sink needs ranked order.

### Pagination Can Still Fail Despite Stable Sort

Suppose page 1 fetches 10 rows and page 2 fetches the next 10 rows from two independent queries. If source data changes between queries, stable sort cannot prevent rows from duplicating or slipping between pages. For resilient pagination, consider a snapshot/as-of version and a unique last key. Keyset pagination requires a **total order** to determine the next position; if the comparator checks only priority, tied rows lack a unique boundary.

## 9. Multi-Pass Sorting vs. Multi-Key Sorting: When Are They Equivalent?

Suppose you want **priority descending**, and within each priority group **eventTime ascending**. There are two ways:

**Approach A — Multi-key comparator:**

```java
Comparator<Row> priorityThenTime = Comparator
    .comparingInt(Row::priority).reversed()
    .thenComparing(Row::eventTime);

List<Row> resultA = rows.stream()
    .sorted(priorityThenTime)
    .toList();
```

**Approach B — Two stable passes:**

```java
List<Row> resultB = rows.stream()
    .sorted(Comparator.comparing(Row::eventTime))
    .sorted(Comparator.comparingInt(Row::priority).reversed())
    .toList();
```

Both produce the exact same order for those keys **when using the same comparator, same data, same null policy, and stable sorts**. If both `priority` and `eventTime` match, both preserve encounter order for the remaining tied rows.

Never do it backwards:

```java
// Wrong for the requirement "priority is the primary key":
List<Row> wrong = rows.stream()
    .sorted(Comparator.comparingInt(Row::priority).reversed())
    .sorted(Comparator.comparing(Row::eventTime))
    .toList();
```

Here `eventTime` becomes the **primary key** because the final sort pass is free to reorder different priority groups.

When there are many keys (e.g., region, priority, eventTime, id), a `thenComparing` comparator is easier to read and avoids multiple sort passes. Multi-pass stable sorting remains useful when data arrives already sorted by a secondary key from an upstream stage and only needs a new primary key layered on top.

## 10. Pipeline Context: Normalization, Filtering, Joining, and Aggregation

### 10.1. Normalize Before Sorting

If `"hcm"`, `" HCM "`, and `"TP.HCM"` are defined as the same region, canonicalize before sorting by region; otherwise records of the same entity may split into separate groups due to casing, whitespace, or aliases.

Do not "normalize" identifiers by stripping leading zeros or guessing missing values unless the source contract allows it. Changing keys alters the comparator and can create false ties between records from different groups.

### 10.2. Filter Before and After Sorting

For a side-effect-free predicate based solely on record content and independent of position, `filter(p).sorted(cmp)` and `sorted(cmp).filter(p)` retain the same records in the same sorted order, assuming all records are valid and error handling is equivalent.

However, **position-based or top-K filters** lack that property. `sorted(cmp).limit(K).filter(p)` is not equivalent to `filter(p).sorted(cmp).limit(K)`: the first can return fewer than K rows because it may drop records after picking top-K.

### 10.3. Joins Rarely Preserve Encounter Order

A join can match one left record to multiple right records (one-to-many), increasing row count. Join output **does not inherently guarantee** preserving source order unless the implementation explicitly specifies it. If relative order is needed post-join, carry source positioning metadata—such as `sourcePartition`, `sourceOffset`, `lineIndex`, or `eventTime`—and sort the output per business policy.

A "stable sort after join" alone is insufficient if the join emits rows in a non-deterministic order.

### 10.4. Grouping and Aggregation Discard Row-Level Order

After `groupingBy(region)`, each region may have held many source rows. After `sum(amount)`, only the per-region total remains; the order among individual transactions in that region cannot be recovered from the sum.

If a report needs "the 5 most recent events per region" alongside the total amount, maintain a separate structure for per-timestamp/ID top-K or output a ranked list. Never expect a trailing stable sort to reconstruct order already discarded by aggregation.

### 10.5. Output Order When Writing Results

A `Map` after collecting may have an undefined iteration order. If an API requires descending total amount order, convert entries to a list and sort with a tie-breaking comparator:

```java
record RegionTotal(String region, BigDecimal total) {}

List<RegionTotal> ranked = totals.entrySet().stream()
    .map(entry -> new RegionTotal(entry.getKey(), entry.getValue()))
    .sorted(Comparator
        .comparing(RegionTotal::total).reversed()
        .thenComparing(RegionTotal::region))
    .toList();
```

The example assumes `totals` is `Map<String, BigDecimal>` with appropriate imports. Because `region` serves as a tie-breaker, the output is reproducible independently of map traversal order; if two regions share the same revenue, the lexicographically smaller region code comes first.

## 11. Batch: Stability Alone Is Not Enough for Reproducible Replay

In a batch job from a `List<Row>` with fixed order, a stable sort by priority produces a fixed order among ties. In practice, however:

- A SQL query **without `ORDER BY`** does not guarantee row order; to serve a FIFO policy, add an explicit ordering column or mechanism.
- Multiple files or partitions read in parallel may merge in scheduling-dependent order; define merge rules rather than relying on task completion timing.
- When records share the same timestamp, timestamp alone does not establish a **total order**; add sequence, offset, ID, or a business criterion.
- If comparator rules evolve over time, version the comparator, alias tables, and locales so replays remain explainable.
- `Collections.sort` and `List.sort` mutate the passed list; guard ownership or copy the list if other stages still require the original order.

**Practical formula:** to make result order fully reproducible, combine **fixed data source + deterministic comparator + stable/unique tie-breaker + pinned rule version**. Stable sorting preserves order within tied groups, but replaces none of those four pillars.

## 12. Streaming: Windows, Lateness, and Backpressure

In an unbounded stream, "sort everything then emit" is usually infeasible because there is never a final record. You must define a bounded scope: micro-batches, time windows, keyed top-K, or a session's events.

```mermaid
flowchart LR
    A["Incoming events"] --> B["Parse, normalize key, validate event time"]
    B --> C["Partition by key / event-time window"]
    C --> D["State for bounded window"]
    D --> E{"Ready to emit per watermark?"}
    E -->|Yes| F["Sort by comparator + tie-break"]
    F --> G["Publish snapshot with window/version"]
    E -->|No| D
    B --> H["Late/invalid event policy"]
    H --> I["Quarantine, drop, or update result"]
```

### 12.1. Event Time Differs from Processing Time

**Event time** is when the event occurred at the source; **processing time** is when the system actually processes it. Two events with equal `eventTime` may arrive at different processing times. A stable sort by `eventTime` preserves **the encounter order within the collected set**, rather than determining which event truly happened first when timestamps match.

If business logic demands strict ordering, use a source sequence or ID with clear semantics. Never use `Instant.now()` as a secondary key to "stabilize" historical results: retries and backpressure change that value.

### 12.2. Watermarks and Late Events

In many streaming systems, a watermark estimates that most events prior to a timestamp have been observed. A watermark **does not guarantee** no more late events will arrive. Policy must define:

- Which windows are eligible for sorting and publishing;
- Whether late events are dropped, routed to an error stream, or update results;
- If updating, how the sink handles `upsert/retraction` or emits new result versions;
- Which tie-breaker applies when event times match and late data arrives.

Order within a window snapshot may be completely right yet the snapshot still requires versioning if late events arrive later.

### 12.3. Continuous Top-K and Memory Bounds

If you only need the top 10 by priority per region every 5 minutes, maintain a bounded heap or ordered state rather than storing every event. For deterministic tie-breaking, the comparator uses priority and a source-supplied **tie-breaker**. If the policy is "keep all elements tied at the Kth score," output and state size can exceed K, requiring resource caps.

**Backpressure** slows processing, alters arrival-schedule encounter order, and can increase state awaiting window closure. Stable sort protects the order of **data already received in a specific order**, but does not solve memory pressure or network-induced reordering. Use watermarks, TTL/state cleanup, window bounds, and proper load strategies.

## 13. Distributed Processing: Global Order Must Be Designed

Partitions can preserve local order without automatically creating global order. Example:

```text
Partition 0: A(priority=2, offset=10), C(priority=2, offset=11)
Partition 1: B(priority=2, offset=7),  D(priority=2, offset=8)
```

"Stable sorting" each partition keeps `A before C` and `B before D`. When merging the two partitions, however, there is not enough information to conclude `A before B` or `B before A` in "system-wide arrival order," unless a shared ordering criterion exists.

Depending on requirements, pick one of these contracts:

1. **Preserve order per partition only:** explicitly document global order as unspecified; fits independent per-key processing.
2. **Total order by an agreed key:** e.g., `eventTime ASC → sourceId ASC → partitionId ASC → sourceOffset ASC`; specify when timestamps are compared and ties are broken. This is a **technical order**, not necessarily physical occurrence order.
3. **Coordinator-assigned order:** if business strictly requires a meaningful global sequence, use a single sequence issuer or arbitration mechanism; weigh cost and bottlenecks.
4. **Distributed Top-K:** keep local top-K candidates using the **same total comparator**, merge candidates, and select global K. If tie-breaking is inconsistent across nodes, selection at the K threshold will not be reproducible.

In aggregation, many reductions like summing money are **order-independent** when using exact arithmetic and consistent rounding. Conversely, picking the "first record," ordered string concatenation, or keeping top-K is **order-dependent**. Do not conflate addition's associativity with sorting stability.

## 14. Performance and Structure Choices

Reference complexities:

| Approach | Typical time / bounds | Memory or notes |
| --- | --- | --- |
| Full comparison sort of N elements | `O(N log N)` for common comparison sorts | May require auxiliary memory; Java API/types matter |
| Full sort then take K | Typically `O(N log N)` | Simple, good when N is moderate and full sorted list is desired |
| Heap keeping K candidates | Typically `O(N log K)` | Keeps ~K elements; must handle tie-breaking and sort output for display |
| Per-group sort after grouping | Total cost depends on group-size distribution | Requires sufficient per-group state, e.g. event list |
| Sort within streaming window | Cost scales with events per window | Never sort unbounded streams; need watermark/TTL/state bounds |

Actual cost also depends on the comparator: comparing long strings, locale transformations, looking up reference data inside the comparator, or parsing timestamps on every comparison slows sorting significantly. **Parse and normalize before sorting** so the comparator compares typed values directly with zero side effects.

Never build a comparator that makes network calls or mutates state: sorting algorithms invoke the comparator multiple times in an unspecified order. If the comparator reads a "current" value that changes between comparisons, it can violate transitivity and corrupt the result.

When optimizing with a heap/top-K, write tests comparing against a `sorted(comparator).limit(K)` baseline on data with many ties, reversed order, multiple partitions, and fewer than K elements.

## 15. Verifying Stability and Determinism

Checking only that `priority` increases or decreases is **insufficient**. Tests must inspect the ID order of records considered equal by the comparator.

### 15.1. Concrete Check on the Example

```java
// Uses StableSortingDemo.Row and stablePriorityDescending.
List<StableSortingDemo.Row> sample = List.of(
    new StableSortingDemo.Row(
        "A", "HCM", 2, Instant.parse("2026-11-29T01:00:00Z"), 0),
    new StableSortingDemo.Row(
        "B", "HCM", 1, Instant.parse("2026-11-29T01:01:00Z"), 1),
    new StableSortingDemo.Row(
        "C", "HCM", 2, Instant.parse("2026-11-29T01:02:00Z"), 2)
);

List<String> actualIds = StableSortingDemo
    .stablePriorityDescending(sample)
    .stream().map(StableSortingDemo.Row::id).toList();

if (!actualIds.equals(List.of("A", "C", "B"))) {
    throw new AssertionError("Relative order not preserved");
}
```

### 15.2. Invariants for Broader Dataset Checks

Given input `x₀ ... xₙ₋₁` and sorted output `y₀ ... yₙ₋₁`:

1. **Permutation:** output contains the exact elements of input—none dropped, none duplicated; verify by ID/identity rather than count alone.
2. **Sortedness:** for every adjacent pair, `cmp(yᵢ, yᵢ₊₁) <= 0`.
3. **Stability:** for every input pair `i < j` with `cmp(xᵢ, xⱼ) == 0`, the two IDs retain their original relative order in the output.
4. **Tie-break determinism:** the same dataset, total comparator, and rule version yield the exact same ID sequence even when input is permuted if the comparator has a unique key.
5. **Top-K semantics:** top K per comparator; when ties occur at the threshold, output follows the published policy.
6. **No side effects:** source list/objects remain unmutated when the API advertises returning a new result.
7. **Window/partition correctness:** records go to the right group/window; local and global order are measured against the contract rather than task completion timing.

### 15.3. Checking the Comparator

To catch comparator bugs, generate many triples `a, b, c` and verify:

- If `cmp(a,b) > 0`, then `cmp(b,a) < 0`;
- If `cmp(a,b) > 0` and `cmp(b,c) > 0`, then `cmp(a,c) > 0`;
- If `cmp(a,b) == 0`, comparisons against a third element have matching signs per the comparator contract.

These checks guard sorting APIs against non-transitive or dynamically changing comparators. Never let a comparator read system clocks, randomness, or mutating data structures.

### 15.4. Essential Edge-Case Matrix

| Case | Expectation |
| --- | --- |
| Empty or single-element list | No error; data unchanged |
| All equal priority | Stable sort produces exact input order |
| All distinct priorities | Matches comparator; no tie-handling needed |
| Priority values at `Integer.MIN_VALUE` and `Integer.MAX_VALUE` | Accurate comparison; no subtraction overflow |
| Multiple rows with equal priority, distinct ID/time | Preserves encounter order if comparator checks only priority |
| Adding `thenComparing(eventTime)` | Order changes properly per secondary key |
| `HashSet` source or `unordered()` call | Never write tests asserting source insertion order is kept |
| `limit(K)` cutting inside a tied group | Applies the chosen representative selection policy |
| Multiple partitions/replay | Result stable under total tie-breaker or documented order bounds |
| Late event in already-emitted window | Traceable update/versioning or rejection policy |

## 16. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Right comparator key but algorithm/source lacks stability guarantee | Shuffles tied records | Use Java APIs with stability contract and ordered sources |
| Assuming stability means "same order on every run" | Batch depends on file/SQL read order or partition merge | Supply a deterministic source order and tie-breaker |
| Using `Collections.reverse(sortedAscending)` to sort descending | Reverses order inside tied groups too | Use `reversed()` comparator directly inside stable sort |
| Using `PriorityQueue` assuming equal-priority items pop FIFO | Inconsistent tie selection | Add sequence/tie-breaker and verify popped order |
| Sorting after aggregation | Original event-level order is lost | Retain metadata or top-K state before aggregating |
| Sorting on unnormalized raw strings | Equivalent codes split into separate groups | Parse/canonicalize per schema before sorting |
| Subtraction comparator `b - a` | Integer overflow corrupts results | Use `Integer.compare` / `Comparator.comparingInt` |
| Assuming `TreeSet` is a sorted list keeping equal-key records | Drops records when comparator returns 0 | Use `List` for sorting, or a comparator with distinct keys if set semantics allow |
| Unbounded sorting in streaming | Unbounded state growth, backpressure | Bound by window/top-K and state-closing strategy |
| Using processing time as tie-breaker | Replays and retries produce different results | Use stable event metadata/sequence/version |

## 17. Practice Exercise

A system receives order events from three partitions. Each event has `eventId`, `region`, `priority`, `amount`, `eventTime`, `partitionId`, and `offset`. A dashboard needs the top 20 priority transactions per region within a 5-minute window and must explain the order when multiple transactions tie on priority.

Tasks:

1. Distinguish two contracts: (a) equal priority keeps encounter order within each partition, (b) equal priority orders by event time, then partition ID and offset. State which contract yields a total order and under what conditions.
2. Write a Java comparator for each contract; explain when stable sort preserves relative order and when a secondary key intentionally alters order.
3. Design the pipeline `read → parse → normalize → filter → assign window → select top 20 → sink`; specify where deduplication by `eventId` happens and how conflicting duplicate payloads are handled.
4. Provide an example of at least six transactions containing three equal-priority events, one late event, and one event with region alias `" tp.hcm "`. Compute the result order under each policy.
5. Explain why stable sorting per partition does not guarantee global order, and propose an appropriate merge rule.
6. Compare `sorted(comparator).limit(20)` against a heap keeping 20 candidates in terms of cost, tie-breaking, and reproducibility.
7. Write at least five tests covering tie preservation, selection at the K threshold, extreme numeric values in the comparator, event windows, replay, and late events.

**Completion criterion:** another engineer can read the ordering contract to know precisely what counts as "tied," which records get picked when top-K cuts at the threshold, where data ordering originates, and whether results reproduce after retries.

## Key Takeaways

**Stable sorting preserves the relative order of elements the comparator treats as equal.** In Java, `List.sort`, `Collections.sort`, `Arrays.sort` for objects, and `Stream.sorted` on ordered streams are reliable tools. Yet stability only protects **existing order**; it does not manufacture encounter order for unordered sources, does not turn `PriorityQueue` into FIFO, and does not create global order for distributed data.

In DATA_PROCESSING, normalize keys before sorting, place filters and top-K in the right order, define tie-breakers for reproducible results, distinguish event time from processing time in streaming, and persist rules/windows/versions in outputs. Whenever order is part of business semantics, it must be specified, verified, and maintained across the entire pipeline.
