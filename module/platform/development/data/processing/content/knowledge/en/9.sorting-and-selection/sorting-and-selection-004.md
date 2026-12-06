# Distinguishing Source Order from Result Order

When building data processing pipelines, the record that **arrives first** is not necessarily the record that **must appear first** in the output. A file has line order, a Java list has element order, a message broker partition has offset order, while a business report may require sorting by event timestamp, total revenue, or priority. Failing to separate these concepts causes pipelines to pick the wrong first record, compute wrong top-k results, assign events to wrong windows, or emit unstable reports across runs.

This lesson sits in the **Sorting and Selection** chapter of the **DATA_PROCESSING** module. Ordering principles run across normalization, filtering, transformation, grouping, joining, and aggregation pipelines; they also relate to Java Collections and the Stream API, batch, streaming, distributed processing, state, time windows, backpressure, error handling, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **source order**, **encounter order**, and **result order**.
2. Identify when a source provides a reliable order and when it makes no ordering guarantee.
3. Write sort criteria using `Comparator`, `List.sort()`, `Stream.sorted()`, and `ORDER BY` with explicit tie-breaking rules.
4. Distinguish full sorting from selecting the first, last, or top-k elements.
5. Recognize the impact of `groupBy`, `join`, parallel processing, multiple partitions, and time windows on order.
6. Define invariants and verification checks to ensure accurate, reproducible results.

## 2. An Example: Read Order Differs from Required Output Order

Suppose a sales file contains three events in this exact line order:

| Position in file | `eventId` | `eventTime` (UTC) | `amountCents` |
|---:|---|---|---:|
| 1 | E-03 | 10:02:00 | 500 |
| 2 | E-02 | 10:00:00 | 700 |
| 3 | E-01 | 10:00:00 | 300 |

The file was written in the order the system received records, or merged from multiple channels. The report requires sorting **ascending by `eventTime`**, then **ascending by `eventId`** when timestamps match.

```text
Source line order: E-03, E-02, E-01
          |
          |  Sort by (eventTime ASC, eventId ASC)
          v
Result order:      E-01, E-02, E-03
```

Key distinction: "which record **arrived first**?" is a different question from "which record **occurred earlier**?" and also different from "which record **tops the ranking**?" Each question demands a specific comparison key and scope.

### Three Concepts to Separate

| Concept | Meaning | Example |
|---|---|---|
| **Source order** | Sequence observable or guaranteed by the source on read | Line order in a file, offset order within **one** Kafka partition |
| **Encounter order** | Element sequence of a source that a Java Stream traversal can preserve, if the source is *ordered* | `List.stream()` order; `HashSet.stream()` has no guaranteed encounter order |
| **Result order** | Sequence the output **must satisfy under the business contract** | Revenue descending; time ascending, breaking ties by ID |

Source order does not automatically become result order. Even if both orders happen to match on sample data, the output contract must state explicitly whether sorting is required.

## 3. How Much Order Can a Data Source Guarantee?

| Source or operation | Order guarantee to understand accurately | What not to infer |
|---|---|---|
| Text file read sequentially | Line sequence within **that specific file** | All files in a directory have a fixed concatenation order |
| `ArrayList` or ordered `List` | Iteration follows current element positions | That order equals business chronological order |
| `HashMap` / `HashSet` | No deterministic iteration order guaranteed | That iterating across JVM runs or writes produces identical order |
| `LinkedHashMap` | Insertion order by default (or access order if configured) | Key order by magnitude or business criteria |
| `TreeMap` | Key order per comparator | Elements inside each map value are also sorted |
| SQL `SELECT` without outer `ORDER BY` | No result order guaranteed | Physical disk order, index order, or prior run order will hold |
| Partitioned message broker, e.g. Kafka | Offset order within **each partition** | Global order across all partitions |
| Distributed join/shuffle | Output order depends on plan, partitions, and scheduling unless sorted explicitly | Original read order survives data exchange |

**Note on multiple files:** if reading order across files is a requirement, define how files are ordered—such as by filename, write timestamp, or trusted metadata—and process by that rule. Do not assume directory listing APIs return files in a desired order.

**Note on databases:** `ORDER BY` applies at the outer query returning final results. An incidental order arising from an index, execution plan, or subquery sort does not replace an outer `ORDER BY` contract.

## 4. Turning "Result Order" into a Contract

Before writing code, specify:

1. **Target to sort:** all events, customer list, post-aggregation groups, or records **within each group**?
2. **Sort key:** `eventTime`, `amountCents`, `priority`, `customerId`, or a composite tuple?
3. **Direction:** ascending (`ASC`) or descending (`DESC`) for **each field**?
4. **Tie handling:** if two records share the primary key, what is the secondary criterion?
5. **Missing values:** are `null` values rejected, placed first, or placed last?
6. **Scope:** an entire batch, one partition, one customer, or one time window?
7. **Finalization point:** are provisional outputs needed or only published once the window meets completion conditions?

An example contract:

> Each customer's transaction list is sorted by `eventTime` ascending, then `eventId` ascending. `eventTime` and `eventId` must not be empty. `eventId` is a unique identifier within the list scope; duplicate IDs must be resolved per business rules before publishing.

This contract is clearer than "sort by time": it states scope, secondary order, and abnormal-data handling.

### Total Order and Tie-Breaker Keys

When two records share the same `eventTime`, a time-only comparator treats them as equal in order. If reproducible outputs are needed, append a stable secondary key such as a **unique** `eventId`. If `eventId` is not unique, add a confirmed criterion such as `sourceSystem` and `sourceSequence`, or a unique event key supplied by the source.

**Do not use source line number or ingestion timestamp** as a default tie-breaker in distributed jobs: they can change when data is repartitioned, rerun, or merged from different sources. Use them only when source order itself is the intended semantic and sequence numbering is guaranteed stable.

### "Stable Sort" Differs from "Stable Results Across Runs"

A **stable sort** preserves the relative order of elements whose comparison keys are equal **given an ordered input**. Yet if the input order itself changes, the output order of tied elements can still change. Therefore, when reproducible output is required, use a **sufficiently discriminating secondary key** instead of relying solely on stable sorting.

## 5. Java Collections: Sorting by the Right Keys

Java 17+ example:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public class SourceAndResultOrder {
    record Event(String eventId, Instant eventTime, long amountCents) {}

    public static void main(String[] args) {
        List<Event> source = List.of(
                new Event("E-03", Instant.parse("2026-11-29T10:02:00Z"), 500),
                new Event("E-02", Instant.parse("2026-11-29T10:00:00Z"), 700),
                new Event("E-01", Instant.parse("2026-11-29T10:00:00Z"), 300)
        );

        Comparator<Event> byEventTimeThenId =
                Comparator.comparing(Event::eventTime)
                        .thenComparing(Event::eventId);

        // A new list; leaves the source list intact.
        List<Event> result = source.stream()
                .sorted(byEventTimeThenId)
                .toList();

        // Sort in place on a mutable List.
        List<Event> mutable = new ArrayList<>(source);
        mutable.sort(byEventTimeThenId);

        System.out.println(
                source.stream().map(Event::eventId).toList());
        System.out.println(
                result.stream().map(Event::eventId).toList());
    }
}
```

Output:

```text
[E-03, E-02, E-01]
[E-01, E-02, E-03]
```

In this example, `source` is unmodifiable; `stream().sorted(...).toList()` creates a new result list. `List.sort()` mutates the target list itself, so the example creates a separate `ArrayList`. Choose based on the function's contract: if input order must remain intact for reconciliation, do not sort shared objects in place.

### Multi-Level Comparators

Suppose events must be sorted by **amount descending**, breaking ties by **ID ascending**:

```java
Comparator<SourceAndResultOrder.Event> byAmountDescThenId =
        Comparator.comparingLong(
                SourceAndResultOrder.Event::amountCents
        ).reversed()
        .thenComparing(SourceAndResultOrder.Event::eventId);
```

`reversed()` is placed right after the amount key so it **reverses only the primary criterion**. Calling `reversed()` at the end of a multi-level comparator reverses the entire comparison relation, including ID order.

For integers, use `Integer.compare(a, b)` or `Long.compare(a, b)`, never subtraction `a - b` as a comparison value: subtraction can overflow and break the comparator. A comparator must satisfy transitivity and consistency rules required for proper sorting.

### Nulls, Locale, and Data Types

- If timestamps are mandatory, **validate and reject missing values** before sorting. If allowed to be missing, use `Comparator.nullsFirst(...)` or `Comparator.nullsLast(...)` per the contract.
- Never sort numeric strings: `"10"` vs. `"2"` lexicographically is not equivalent to numeric comparison. Parse into numeric types first.
- For dates/times, use `Instant` or an appropriate temporal type, and specify timezone interpretation; do not rely on unstandardized date strings.
- For natural-language strings, Unicode/`String.compareTo` order may differ from user-expected linguistic order; consider `Collator` with a fixed locale if the contract requires it. When using a locale-aware comparator, add a secondary key if two strings may be treated as equivalent.

## 6. Java Stream API: Encounter Order and Transformations

A Java Stream does not always have an encounter order. `ArrayList.stream()` has list traversal order; `HashSet.stream()` does not guarantee order. On an ordered stream:

| Operation | Effect to know |
|---|---|
| `map(f)` | Transforms each element; preserves encounter order on ordered sources |
| `filter(p)` | Drops non-matching elements; preserves relative order of remaining elements on ordered sources |
| `sorted(c)` | Establishes order defined by the comparator; stateful operation |
| `limit(k)` | Takes the **first k elements in current encounter order**, not top-k by default |
| `skip(k)` | Skips the first k elements in current encounter order |
| `findFirst()` | Finds the first element in encounter order if the stream is ordered |
| `findAny()` | May return any matching element; more flexible in parallel scenarios |
| `forEach(action)` | Does not guarantee execution order when running in parallel |
| `forEachOrdered(action)` | Preserves encounter order on ordered streams; may reduce parallel throughput |
| `unordered()` | Relaxes encounter-order constraints for downstream operations; does not sort data |

Compare two Java snippets:

```java
// Wrong if the requirement is the 2 earliest events by eventTime:
var firstTwoInSource = source.stream().limit(2).toList();

// Right under the time + eventId contract:
var earliestTwo = source.stream()
        .sorted(byEventTimeThenId)
        .limit(2)
        .toList();
```

The first returns `E-03` and `E-02` because they sit first in the **source**. The second returns `E-01` and `E-02` because they sit first in the **defined result order**.

An example of parallel stream output:

```java
source.parallelStream()
        .map(SourceAndResultOrder.Event::eventId)
        .forEach(System.out::println); // May print out of source order.

source.parallelStream()
        .map(SourceAndResultOrder.Event::eventId)
        .forEachOrdered(System.out::println); // Preserves source encounter order.
```

`forEachOrdered` preserves encounter order if present; it **does not sort by time**. If the source has no guaranteed order to begin with, `forEachOrdered` does not turn the data into a business-meaningful sequence either.

> The Java Stream API processes finite/in-program sequences of elements. It is **not** a continuous stream-processing system like a consumer reading a message broker and maintaining state, watermarks, and checkpoints over hours.

## 7. Distinguishing Sorting, Selecting an Element, and Top-K

Not every "get largest/smallest" requirement needs a full sort of all records.

| Requirement | Typical approach | Reference complexity |
|---|---|---|
| Sort all N records | `sort` or `sorted` | `O(N log N)` time, memory depends on algorithm |
| Find smallest/largest element | Single pass with `min`/`max` | `O(N)` time, `O(1)` auxiliary memory |
| Select top-k in batch | Min-heap or bounded priority queue | `O(N log k)` time, `O(k)` memory |
| Take first k elements in source order | `limit(k)` on ordered source | No sorting needed |
| Select ranked elements by multi-column rules | Multi-level comparator or `ORDER BY ... LIMIT` query | Depends on algorithm and storage engine |

`min`/`max` uses a comparator and therefore guarantees a single deterministic result only when a sufficiently discriminating tie-breaker is included. If multiple elements compare equal and the business needs **one** specific element, add a secondary key. If **all** elements sharing the maximum value are needed, design for a "with ties" requirement rather than assuming `limit(k)` suffices.

### Memory-Bounded Top-K Example

Example selecting the **k latest events** by `eventTime` descending, breaking ties by `eventId` ascending, assuming `eventId` is unique. Uses a heap to avoid sorting the entire input:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class TopKEvents {
    record Event(String eventId, java.time.Instant eventTime) {}

    static List<Event> latestK(Iterable<Event> events, int k) {
        if (k < 0) {
            throw new IllegalArgumentException("k must be >= 0");
        }
        if (k == 0) {
            return List.of();
        }

        // Better records come first in the RESULT list.
        Comparator<Event> bestFirst =
                Comparator.comparing(Event::eventTime)
                        .reversed()
                        .thenComparing(Event::eventId);

        // Heap head is the WORST record in the current top-k.
        PriorityQueue<Event> heap =
                new PriorityQueue<>(bestFirst.reversed());

        for (Event event : events) {
            if (heap.size() < k) {
                heap.add(event);
            } else if (bestFirst.compare(event, heap.peek()) < 0) {
                heap.remove();
                heap.add(event);
            }
        }

        List<Event> result = new ArrayList<>(heap);
        result.sort(bestFirst); // Heap does not guarantee iteration order.
        return result;
    }
}
```

Note: `PriorityQueue` does **not** return an iterator in priority order; you must sort the remaining at most k elements before emitting the output. Complexity over roughly `N` elements is `O(N log k + k log k)` with `O(k)` auxiliary memory for `k > 0`. When `k >= N`, the result has at most N records.

If the source is an **unending** event stream, you cannot run `sorted().limit(k)` to obtain a finite global top-k across the whole stream: `sorted` must see all data before knowing the order. You must instead define a bounded scope such as a batch or window, or maintain a continuously updated top-k leaderboard with a finalization policy.

## 8. `GroupBy`, `Join`, and Result Order

Common DATA_PROCESSING transformations alter semantics and sometimes order as well.

### After `groupBy`

`groupBy` forms groups by key, without automatically ranking groups. For instance, summing revenue by category:

```java
Map<String, Long> totalByCategory = orders.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                Order::categoryCode,
                java.util.stream.Collectors.summingLong(Order::amountCents)
        ));
```

Here, the map type and grouping operation **do not guarantee output key order**. To rank categories by descending revenue, sort the results **after aggregation**:

```java
var ranked = totalByCategory.entrySet().stream()
        .sorted(
                Map.Entry.<String, Long>comparingByValue()
                        .reversed()
                        .thenComparing(Map.Entry::getKey)
        )
        .toList();
```

Adding secondary key `categoryCode` stabilizes order when two groups share the same total revenue. A `TreeMap` sorting **category keys** differs from sorting **by total revenue**. Within each group, if you need transactions ordered chronologically, sort each group's list separately or maintain an appropriate structure.

### After `join`

A join answers **which record matches which key**, without guaranteeing output order by default. In SQL, hash joins, merge joins, and nested-loop joins can produce different sequences when execution plans change; never rely on an accidentally observed order. In a one-to-many join, the same source record can appear multiple times in the output; when sorting, specify the unique key of an **output row**, such as `(leftEventId, rightEventId)`.

### Filter and Normalize Before or After Sorting?

If you need the **10 earliest valid transactions**, you typically filter valid records first, then sort and take 10. Applying `limit(10)` before validation can yield fewer than 10 valid transactions even when enough valid data exists.

If sort key fields are raw strings, parse and normalize them to the right types before comparing. Modifying keys via normalization, joining, or aggregation can change result order; sorting at the end at the right result grain expresses the contract most clearly.

## 9. SQL: Order Is Guaranteed Only When Explicitly Requested

To fetch the 10 earliest events after filtering:

```sql
SELECT event_id, event_time, amount_cents
FROM events
WHERE is_valid = TRUE
ORDER BY event_time ASC, event_id ASC
LIMIT 10;
```

Verify that `event_id` is unique and `event_time` is non-null per the contract; otherwise add criteria or a null policy. `LIMIT 10` without `ORDER BY` merely picks an arbitrary set of 10 rows chosen by the engine's execution plan; it does not mean "the 10 earliest rows."

Example selecting the latest transaction **per customer**:

```sql
WITH ranked AS (
    SELECT
        customer_id,
        event_id,
        event_time,
        amount_cents,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY event_time DESC, event_id ASC
        ) AS row_num
    FROM events
    WHERE is_valid = TRUE
)
SELECT customer_id, event_id, event_time, amount_cents
FROM ranked
WHERE row_num = 1
ORDER BY customer_id ASC;
```

`ROW_NUMBER()` assigns ranks **within each logical partition** (`customer_id`). The final `ORDER BY customer_id` determines the order of **emitted rows**. Those serve two different purposes.

If the business wants **all transactions tied at the latest timestamp**, `ROW_NUMBER() = 1` is wrong: it selects only one row via the secondary key. Use `RANK()`/`DENSE_RANK()` with appropriate criteria or compare against the maximum timestamp to retain tied records.

Across SQL engines, `LIMIT` syntax may be replaced by `FETCH FIRST` or `TOP`. What matters more than syntax is the **contract for order and ties**.

## 10. Batch: When to Sort and Resource Costs

In batch processing, datasets have finite boundaries. You can:

1. Read and decode the source, clarifying whether source order is guaranteed.
2. Normalize types and validate timestamps, keys, and malformed records.
3. Filter or deduplicate per contract before ranking if the requirement applies to valid records.
4. Group/join/aggregate if sorting applies to post-aggregation results.
5. Sort with a complete-key comparator and emit outputs in the defined order.
6. Reconcile counts, multiset contents, and final order.

Sorting all `N` records typically requires `O(N log N)` comparisons and can consume significant memory. When data exceeds RAM, use external sort or distributed sorting: split into sorted runs and merge. If only top-k is needed, a bounded heap of k elements cuts memory substantially.

**Do not substitute sorting individual files/partitions for global sorting.** Simply concatenating two sorted lists can still be wrong; merge using the comparator or use an appropriate global sorting mechanism.

## 11. Streaming: Arrival Order, Event Time, and Windowed Results

For continuously arriving data, distinguish:

- **Arrival/ingestion order:** sequence in which the system receives messages.
- **Processing order:** sequence in which workers actually process messages; can shift due to threads, retries, and backpressure.
- **Event time:** when the event actually occurred according to business data.
- **Result order:** the committed order for results in a window, top-k, or report table.

Example of three arriving messages:

```text
1st arrival: event E-03, eventTime 10:02
2nd arrival: event E-01, eventTime 10:00
3rd arrival: event E-02, eventTime 10:00
```

If the goal is an **ingestion-time log**, keep arrival order within the guaranteed scope. If the goal is an **occurrence-time list**, sort by `eventTime` and a secondary key. If the goal is a sum for the 10:00–10:05 window, all three records belong to the same window despite arriving out of chronological order.

### Watermarks and Late Events

In stream processing, a watermark tracks the system's event-time progress. It helps decide when a window can finalize under an allowed-lateness policy. A watermark does **not** guarantee no late events will arrive afterward: rules for handling late events (drop, update, compensate, or route to a side stream) must be defined.

With windowed top-k, results can change as new or late events arrive. A system may emit **provisional updates** and then a **finalized result** once window-closing conditions are met. Consumers must distinguish the two result types and handle updates or retractions if needed.

```mermaid
flowchart LR
    A[Events arrive in ingestion order] --> B[Parse eventTime and key]
    B --> C[Assign window by event time]
    C --> D[Maintain top-k / aggregate in window]
    D --> E{Ready to finalize?}
    E -->|No| F[Emit provisional update if needed]
    E -->|Yes| G[Sort results by comparator]
    G --> H[Emit finalized result and checkpoint]
```

The diagram shows the logical relationship between steps. Checkpoint/commit behavior in actual implementations depends on the framework and sink; calling `sorted()` or marking a window complete does not automatically guarantee exactly-once delivery.

### State Limits and Backpressure

Sorting all records in a window may require holding a lot of data in state. A window with hot keys or a long open duration easily drives memory up. If only top-10 is needed, a bounded 10-element structure per group/window is usually cheaper than retaining all records. However, if **deletes/retractions/updates** to emitted results must be supported, a 10-element heap alone may not suffice because elements outside the top-10 might need to be promoted when a leading element is retracted; choose state and algorithms accordingly.

When downstream slows down, queues of unsorted data can grow: bound in-flight records, memory, and open windows, and apply backpressure to the source.

## 12. Distributed Processing: Local Order vs. Global Order

Suppose two workers receive data:

```text
Partition A: (E-01, 10:00), (E-04, 10:03)
Partition B: (E-02, 10:01), (E-03, 10:02)
```

Both partitions are sorted by event time, yet concatenating A then B gives global order 10:00, 10:03, 10:01, 10:02—**no longer ascending**. You need a comparison-based merge or a key-range partitioning design that enforces global boundaries.

In distributed systems:

- **Local sort:** guarantees order only within a single partition/task.
- **Global sort:** must define how data is distributed and final results are merged to satisfy the comparator across the whole dataset.
- **Hash partitioning by key:** keeps records with the same key together, useful for `groupBy`/joins, without creating ascending order by key or timestamp across partitions.
- **Range partitioning:** can support global sorting when range boundaries, keys, and merges are designed carefully; watch for hot keys, skew, and shuffle cost.
- **Retry/task scheduling:** can change task completion order, so completion order cannot serve as result order unless business logic defines it that way.

If the final output is a **keyed set of groups**, workers can emit groups and sort the small aggregated list at the end. Sorting all raw records is unnecessary if the requirement only ranks groups by total amount.

## 13. Verifying Order and Correctness

### Verifying Sorting

For a **pure sort**, key invariants are:

1. Output record count equals input record count.
2. The set of records with multiplicities (**multiset**) is unchanged; only order changes.
3. For every adjacent pair in the output, `comparator.compare(previous, current) <= 0`.
4. When reproducibility is needed, tied keys are resolved by a consistent secondary rule over an unchanged dataset.

Java order-checking example:

```java
static <T> boolean isSorted(
        List<T> items,
        Comparator<? super T> comparator
) {
    for (int i = 1; i < items.size(); i++) {
        if (comparator.compare(items.get(i - 1), items.get(i)) > 0) {
            return false;
        }
    }
    return true;
}
```

This function **checks only order**; it does not prove records were not dropped or duplicated. Check the multiset or reconcile IDs and counts separately.

### Verifying Top-K

For top-k with a sufficiently discriminating tie-breaker:

```text
expected = fullSort(input, comparator).take(k)
actual   = heapTopK(input, k, comparator)
expected == actual
```

This is a useful oracle check on small test sets, including `k = 0`, `k = 1`, `k >= N`, equal timestamps, and adjacent IDs. For per-group or per-window top-k, compare within the **same group/window**, not across the combined set.

### Recommended Test Cases

| Scenario | What to verify |
|---|---|
| Source already ordered | Sort does not break result order |
| Reversed source | Output still follows business comparator |
| Multiple records with same timestamp | Secondary key determines order unambiguously |
| Duplicate or missing IDs | Deduplication/rejection policy or valid secondary criterion |
| Negative, huge, or boundary amounts | Accurate numeric comparator, no overflow |
| Malformed timestamp or missing timezone | Input validation before sorting |
| `HashMap`/`HashSet` as source | Never depends on incidental iteration order |
| `parallelStream` with `forEach` | Never assumes print order |
| `groupBy` then rank groups | Sort by metric after aggregation, with tie-breaker |
| Two individually sorted partitions | Merge is required for global order |
| Late event alters top-k | Result updated/finalized per window policy |
| Retry or replay on same data | Comparator and rule version yield reproducible results |

### Metrics to Observe

In production pipelines, measure record/byte counts before and after sort, tied-key counts, timestamp-error counts, buffer usage, sort duration, shuffle/merge duration, top-k element count, partition skew, and window publication latency. In streaming, also monitor watermarks, late-event counts, state size, checkpoint duration, and backlog.

## 14. Common Mistakes

1. **Assuming file order equals business chronological order.** Files may be written by arrival time or merged from multiple sources.
2. **Believing SQL always preserves index order.** Only an outer `ORDER BY` establishes a sorting contract.
3. **Calling `limit(k)` before `sorted()` when top-k is needed.** Evaluates only the first k source records, ignoring the rest.
4. **Omitting a tie-breaker.** Tied primary keys allow output to shift after repartitioning, replay, or parallel runs.
5. **Writing subtraction comparators `a - b`.** Prone to overflow and contract violations.
6. **Assuming `groupBy` automatically sorts groups.** Grouping and ranking are separate operations.
7. **Assuming `join` preserves left-side order.** Execution plans and many-to-many data can alter both order and row count.
8. **Using `forEachOrdered` to "sort by time."** It only respects existing encounter order.
9. **Sorting each partition and concatenating.** Does not guarantee global order without a proper merge.
10. **Trying to full-sort an unbounded stream.** There is no end point for global ranking; bounded windows or bounded selection are needed.
11. **Confusing event time with processing time.** With delays or retries, arrival order does not reflect occurrence time.
12. **Checking only order while skipping count reconciliation.** A list can be properly sorted yet missing or duplicating records.

## 15. Practice Exercises

**Exercise 1 — Distinguishing Three Orders.** A file contains three IDs `C, A, B` with timestamps `10:03, 10:01, 10:02` respectively. State the source order, the encounter order of `List.stream()` built from the file, and the result order when sorting ascending by timestamp.

**Exercise 2 — Picking Top-K Correctly.** Data has five orders with amounts `10, 80, 20, 60, 40` (in source order). Compare `limit(2)` with `sorted(comparingAmountDescending).limit(2)`. Why can taking the first two elements never guarantee finding the two highest-value orders?

**Exercise 3 — Tie-Breaking.** Two transactions share the same `eventTime`. If one job uses `eventId` as a secondary key and another does not, how can their results diverge under parallel execution? What makes a secondary key sufficiently discriminating?

**Exercise 4 — Per-Group SQL.** Write a query selecting the latest transaction per customer and ordering the output rows by `customer_id`; explain the distinct roles of `ORDER BY` inside `ROW_NUMBER()` versus the outer query's `ORDER BY`.

**Exercise 5 — Distributed Batch.** Two partitions are each sorted ascending by timestamp. Give a counterexample showing that concatenating the two partitions produces the wrong order, then propose a comparison-based merge step.

**Exercise 6 — Streaming.** Event `E-2` with event time 10:01 arrives after `E-3` with event time 10:03. A report needs the top-1 latest event in the 10:00–10:05 window. Explain why arrival position does not decide the outcome, when provisional results can be emitted, and how late events are handled.

**Exercise 7 — Reconciliation.** A sort receives 10,000 inputs and emits 9,999 outputs, yet every adjacent pair in the output satisfies the comparator. Does the pipeline pass verification? List the additional invariants to check.

### Short Hint for Exercise 2

`limit(2)` returns **10 and 80** from the source. Sorting descending and taking the first two returns **80 and 60**—the two genuinely largest orders in the set.

## 16. Key Takeaways

**Source order** describes how data is observed or received from a source; **encounter order** is the traversal ordering property of a stream when the source guarantees one; **result order** is the sequence demanded by the business contract. They coincide only with clear justification and an explicit contract. In DATA_PROCESSING, define the keys, directions, tie-breakers, scope, and finalization timing of sorting before choosing `sort`, `min`/`max`, top-k, or `limit`. After `filter`, `groupBy`, join, windowing, or distributed shuffling, re-verify order at the exact output boundary while also confirming counts, contents, and reproducibility.
