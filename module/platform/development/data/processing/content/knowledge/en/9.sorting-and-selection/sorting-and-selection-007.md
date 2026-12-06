# Selecting Top K Without Full Sorting When Appropriate

> **Chapter:** Sorting and Selection  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines across normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while handling state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **full sorting** from **selecting only the top K best elements (top K)**; identify when both yield the same business outcome.
2. Compare time and memory costs of `sort + limit`, a K-sized heap, and quickselect based on input size `N`, value `K`, and output ordering requirements.
3. Implement a top-K algorithm with `PriorityQueue` in Java 17, defining a comparator with a secondary criterion to resolve tied scores.
4. Handle `K = 0`, `K > N`, equal values, duplicate data, invalid data, and outputs requiring deterministic order.
5. Analyze where top K sits in a pipeline alongside filtering, transformation, joining, grouping, aggregation, and time windows.
6. Explain how to scale to sequential/batch, continuous streaming, or distributed execution while verifying correctness and measuring practical gains.

## 2. The Top-K Problem: Select K Elements Without Always Ranking All N

Suppose a system has 10 million normalized transactions and needs to display the **100 highest-value orders**. The direct way is to sort every transaction by descending amount and take the first 100 rows:

```java
List<Order> largest = orders.stream()
    .sorted(Comparator.comparing(Order::amount).reversed())
    .limit(100)
    .toList();
```

This is clear and right in many cases. Yet when record counts are very high, full sorting consumes substantial memory and CPU even though only a tiny slice at the top of the list is used.

**Top K** is the problem of selecting the leading K elements under a defined order. A suitable algorithm retains only candidates currently qualifying for the top K; elements guaranteed not to make the cut are discarded from memory. To execute this accurately, you must know **how "better" is defined**, not just the number `K`.

For example, given normalized data:

| Order ID | Priority score |
|---|---:|
| `o-01` | 91 |
| `o-02` | 98 |
| `o-03` | 86 |
| `o-04` | 98 |
| `o-05` | 90 |
| `o-06` | 72 |

If selecting **K = 3** by descending score, breaking ties by **ascending** order ID, the result is:

| Rank | Order ID | Score |
|---|---|---:|
| 1 | `o-02` | 98 |
| 2 | `o-04` | 98 |
| 3 | `o-01` | 91 |

Needing only the three best records does not require constructing a full ranking of all six records; with millions of records and small K, the cost difference can be substantial.

## 3. Finalize the Contract Before Choosing an Algorithm

A requirement like "get the top 10" is rarely enough to code accurately:

| Question | Example rule to specify |
|---|---|
| Which field determines rank? | `score` descending, or `amount` descending |
| When is the score computed? | Raw score from source or post-enrich/join/aggregation score? |
| What happens on tied scores? | Pick `orderId` ascending; require a total order |
| Top K records or K **unique entities**? | An order has multiple updates; deduplicate by `orderId` before ranking? |
| Must output be sorted? | Ordered list from best to worst, or just the set of K elements |
| Include ties at the K threshold? | Exactly K rows or "top K with ties" (possibly > K rows) |
| What are the validity filters? | Only `PAID` orders, positive amount, within one business day |
| What is the top-K scope? | Global dataset, per region, per customer, per 1-hour window |
| Updates and late arrivals? | Order changes status; score updates; event time differs from ingestion time |

**The example above selects exactly K records**, forms a total order via `score DESC, orderId ASC`, and assumes each `orderId` is unique in the candidate set. If the requirement is to retain every row tied on score, a K-element heap solution needs adjustment because output row count can exceed K.

This contract also serves as the verification baseline. "Exactly K elements" and "all elements scoring at least as high as the Kth element" are two different outputs.

## 4. Cost of Three Approaches

Let `N` be the number of records evaluated and `K` be the number of elements to select (assuming `0 < K ≤ N`). The complexities below describe common cases where comparison cost is near constant:

| Approach | Idea | Time | Typical auxiliary memory | Output |
|---|---|---|---|---|
| **Full sort then take K** | Sort all N elements | `O(N log N)` | Up to `O(N)` with `Stream.sorted`/copy | K sorted elements |
| **K-sized heap** | Keep only the K best candidates | `O(N log K)`, plus `O(K log K)` if sorting the K results | `O(K)` | Can emit K sorted elements |
| **Quickselect / partition** | Partition the Kth element into place | `O(N)` average, `O(N²)` worst case with naive pivot; plus `O(K log K)` if sorting selected items | Usually operates on an N-element array; in-place uses little extra memory | K elements, not necessarily sorted |

In Java, `stream().sorted(comparator).limit(k)` still runs `sorted` on the finite stream before applying the limit; a trailing `limit` does not turn `sorted` into a top-K heap. Database engines or data frameworks with query optimizers may apply a top-N sort plan for `ORDER BY ... LIMIT`, though you should inspect the actual execution plan.

**A heap is the natural choice when K is small relative to N, data arrives sequentially, and only the best candidates are needed.** When K approaches N or the entire output must be ordered, full sorting can be simpler and faster in practice. Quickselect fits when data already resides in a mutable array, only a threshold selection is needed quickly, and pivot/partition handling is acceptable; it does not save source storage memory if the entire input must still fit in RAM.

### Do Not Confuse Input Storage Memory with Algorithm Memory

If you hold a `List<Order> orders` already containing N elements, a heap adds `O(K)` memory while the **source `List` still consumes `O(N)`**. To avoid holding all N records simultaneously, read from a file, cursor, or stream one element at a time and update the heap on the fly.

## 5. Why Use a Min-Heap for Top K Largest?

For top K **highest scores**, you need to identify the **worst candidate currently in the top K** immediately. When a new record arrives:

- If the heap has fewer than K elements: add it right away.
- If the heap already has K and the new record is **not better** than the worst element: discard the new record.
- If the new record is **better** than the worst element: evict the worst element and add the new record.

Java's `PriorityQueue` is a min-heap whose `peek()` returns the **smallest element under the queue's comparator**. Therefore, define the heap's comparator so the **worst candidate** sits at the head.

```mermaid
flowchart TD
    A["Receive normalized candidate"] --> B{"K = 0?"}
    B -->|Yes| Z["Empty result"]
    B -->|No| C{"Heap has fewer than K items?"}
    C -->|Yes| D["offer(candidate)"]
    C -->|No| E{"Candidate better than peek()?"}
    E -->|No| F["Discard candidate"]
    E -->|Yes| G["poll() worst candidate"]
    G --> H["offer(new candidate)"]
    D --> I["Read next candidate"]
    F --> I
    H --> I
    I -->|End of source| J["Sort up to K items for output"]
```

Core invariant after reading `i` records: **the heap holds the `min(K, i)` best elements among those `i` records**, under the agreed comparator. When the heap has under K items, add the new item. When full, replace the worst item only when the new candidate beats it. By induction, the invariant holds after every read, leaving the exact top K in the heap at the end.

`peek()` is `O(1)`; `offer()` and `poll()` are `O(log K)`. When K = 1, the algorithm essentially tracks a single best value, running in linear time over N.

## 6. Complete Java 17 Example: Top K by Score and Identifier

The program below defines **best-first order**:

1. Score `score` **descending**.
2. On equal scores, `orderId` **ascending**.

Thanks to both criteria, every record with a unique ID has a deterministic position regardless of source read order. To keep the worst element at the heap's `peek()`, we reverse the ranking comparator.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class TopKHeapExample {
    record Candidate(String orderId, long score) {}

    // Negative means a comes BEFORE b in the leaderboard.
    private static final Comparator<Candidate> BEST_FIRST =
        Comparator.comparingLong(Candidate::score)
            .reversed()
            .thenComparing(Candidate::orderId);

    static List<Candidate> topK(Iterable<Candidate> source, int k) {
        Objects.requireNonNull(source, "source");
        if (k < 0) {
            throw new IllegalArgumentException("k must be >= 0");
        }
        if (k == 0) {
            return List.of();
        }

        // peek() is the WORST candidate in the current top K.
        PriorityQueue<Candidate> worstFirst =
            new PriorityQueue<>(BEST_FIRST.reversed());

        for (Candidate candidate : source) {
            Objects.requireNonNull(candidate, "candidate");
            Objects.requireNonNull(candidate.orderId(), "orderId");

            if (worstFirst.size() < k) {
                worstFirst.offer(candidate);
            } else if (BEST_FIRST.compare(
                    candidate, worstFirst.peek()) < 0) {
                worstFirst.poll();
                worstFirst.offer(candidate);
            }
        }

        // A heap does not yield a leaderboard-sorted list on its own.
        List<Candidate> result = new ArrayList<>(worstFirst);
        result.sort(BEST_FIRST);
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<Candidate> source = List.of(
            new Candidate("o-01", 91),
            new Candidate("o-02", 98),
            new Candidate("o-03", 86),
            new Candidate("o-04", 98),
            new Candidate("o-05", 90),
            new Candidate("o-06", 72)
        );

        List<Candidate> result = topK(source, 3);
        result.forEach(c ->
            System.out.println(c.orderId() + ": " + c.score()));

        // Full sort as verification oracle on a small dataset.
        List<Candidate> reference = source.stream()
            .sorted(BEST_FIRST)
            .limit(3)
            .toList();
        if (!result.equals(reference)) {
            throw new AssertionError("TOP_K_MISMATCH");
        }
        System.out.println("Matches full sort: " + result.equals(reference));
    }
}
```

Expected output:

```text
o-02: 98
o-04: 98
o-01: 91
Matches full sort: true
```

### Why Must the Comparator Be Consistent?

If the heap compares only `score` and ignores `orderId`, two tied orders may be kept or evicted depending on arrival order. Under distributed execution or replay, arrival order can vary. A best-first comparator produces stable results when IDs are unique, and the heap's comparator is **`BEST_FIRST.reversed()`** so `peek()` is the worst element.

Never compare integers with subtraction `(int)(b.score() - a.score())` due to overflow risk, especially with `long` values. Use `Comparator.comparingLong` or `Long.compare`. For `BigDecimal` currency values, compare with `BigDecimal.compareTo` and add a secondary key; ensure uniform currency, precision, and rounding rules before ranking.

### Edge-Case Semantics

- `k < 0`: reject invalid request.
- `k = 0`: return empty list.
- `0 < N < k`: return all N sorted elements; never fabricate records.
- `k = 1`: keep one best candidate, near-constant memory.
- `k > N`: heap holds N elements, actual memory `O(min(K,N))`.
- Very large `k`: `new PriorityQueue<>()` does not preallocate a `k`-sized backing array here; nevertheless, if K is large, memory still grows with retained elements.
- Two records with the same `orderId`: **the example contract assumes unique IDs**; otherwise, deduplicate/version or add an immutable identifier field to enforce a total order.

## 7. Memory Footprint When Streaming Sequentially and Using the Stream API

`topK(Iterable<Candidate>, k)` processes each element from an `Iterable`; a prebuilt `List` is not required. For a large file, read line by line, parse into `Candidate`, and update the heap without accumulating the full dataset. With Java Streams, `Files.lines` also streams lazily, though it must be closed via `try-with-resources`:

```java
// Integration sketch; parseCandidate must enforce the source contract.
try (var lines = Files.lines(path, StandardCharsets.UTF_8)) {
    List<Candidate> result = TopKHeapExample.topK(
        () -> lines.map(MyParser::parseCandidate).iterator(),
        k
    );
}
```

This snippet illustrates wrapping a `Stream` as a single-pass `Iterable`; `path`, `k`, and `MyParser.parseCandidate` are application-provided. In production, organize a dedicated reader/parser layer to manage exceptions, resource closing, and malformed line counts. Use such an `Iterable` **once** over a finite stream; never reuse a consumed `Stream`.

If fewer classes are preferred, loop over `BufferedReader.readLine()` directly and execute the three `peek/poll/offer` steps inline. What matters is **never calling `collect(toList())` over the entire source before feeding the heap** if memory bounding is the goal.

`Stream.sorted` is a *stateful intermediate operation* because it must inspect elements to determine order. Putting `Stream.limit` **after** `sorted` does not guarantee bounding buffered elements. On parallel Java Streams, mutating a shared `PriorityQueue` inside `forEach` is unsafe; the heap example in the previous section assumes **sequential iteration**.

**Pipeline memory can still grow at other stages.** If `groupingBy(customerId)` precedes top K, the aggregation map may hold millions of groups. A heap bounds only the **selector**, not every upstream pipeline state.

## 8. Top K vs. Filtering, Normalization, and Transformation

Top K is accurate only when **evaluated on the right candidate set and final ranking values**. Stage order matters:

```mermaid
flowchart LR
    A[(Source)] --> B["Parse / Validate"]
    B --> C["Normalize & deduplicate per contract"]
    C --> D["Filter candidate set"]
    D --> E["Score / enrich if needed"]
    E --> F["Top K"]
    F --> G[(Result sink)]
    B -->|Invalid| X[(Error sink)]
```

### Filter Before Top K When Defined as "Top K of Valid Records"

Consider two orders:

| Order | Status | Score |
|---|---|---:|
| `o-01` | CANCELLED | 100 |
| `o-02` | PAID | 90 |

If the requirement is **top 1 PAID order**, `filter(PAID) → topK(1)` yields `o-02`. Conversely, `topK(1) → filter(PAID)` yields an empty list. Those are two different questions.

Remember to separate **validation** from **business filtering**: a `CANCELLED` order with malformed fields may still need routing to an error sink per contract. Early filtering optimizations must preserve required error/audit branches.

### Finish Computing Scores Before Taking Top K on Those Scores

If `finalScore` depends on `baseScore`, purchase count, or customer tier joined later, top K by `baseScore` is **not equivalent** to top K by `finalScore`. Select early on raw scores only if you can prove the transformation is **order-preserving** and tie-breaking constraints remain intact.

For example, multiplying non-negative scores by the same positive constant preserves order; adding per-customer bonuses does not. Converting from `double` to `BigDecimal` or rounding at different points can also turn previously distinct scores into ties, requiring tie checks.

### When You Need Top K Unique Orders

If the source emits multiple versions of the same `orderId`, you cannot keep the K highest-scoring events and deduplicate at the end: a single order can occupy multiple slots in the heap and crowd out other orders. The right rule may be:

```text
Source → select latest valid record per orderId → top K unique orders
```

Retaining the **latest version** requires an ordered version or timestamp plus a late-data policy. For very large sources, deduplication may require a disk-backed state store rather than keeping all IDs in RAM.

## 9. Top K After `groupBy`/Aggregate: Select After Knowing Totals

Suppose the requirement is "the 10 customers with the highest **total revenue** this month." Picking the top 10 largest individual transactions before grouping by customer can miss customers with many small transactions summing to the highest total.

Example:

| Customer | Transactions | Total |
|---|---|---:|
| A | 60, 60 | 120 |
| B | 100 | 100 |

Top 1 **transaction** is B's 100; top 1 **customer by total** is A with 120.

Right pipeline:

```text
Source → validate → filter PAID → groupBy(customerId)
       → sum(amount) → topK(customerTotal, K) → sink
```

In Java, a straightforward version aggregates in a `Map` first, then feeds entries into top K:

```java
record CustomerTotal(String customerId, BigDecimal amount) {}

Comparator<CustomerTotal> bestFirst =
    Comparator.comparing(CustomerTotal::amount)
        .reversed()
        .thenComparing(CustomerTotal::customerId);

Map<String, BigDecimal> totals = paidOrders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.reducing(
            BigDecimal.ZERO, Order::amount, BigDecimal::add
        )
    ));

// From totals.entrySet(), a K-sized heap with comparator bestFirst
// can select the K groups with the highest totals.
```

This snippet assumes `Order` has `customerId()` and `amount()`, with `import java.math.BigDecimal;`, `import java.util.Map;`, `import java.util.Comparator;`, and `import java.util.stream.Collectors;`. Memory for `totals` scales with distinct customer count even though the result heap holds only K elements. If group count is huge, use partial aggregation, disk spill, or a distributed engine.

When computing top K **per group** (e.g., top 3 products per region), each group needs its own selector. Peak heap memory is roughly `O(G × K)` for G groups, excluding the key/state map. When G is large or windows are numerous, state bounds, TTL, and storage strategy become crucial.

## 10. Ties: "Exact K" and "Top K with Ties" Differ

Given scores `[100, 90, 90, 80]` and `K = 2`:

- **Exact K:** returns 2 records; needs a tie-breaker to pick one of the two 90-point records.
- **Keep all ties at the Kth score:** returns 3 records: 100 and both 90s.

A heap bounded to K elements directly solves the first requirement. For `with ties`, you must know the **threshold score at position K** and then select every record scoring equal to or better than that threshold; this may require a second scan or extra state to buffer tied candidates.

On non-replayable streams, tied record counts can be huge—even approaching N. Thus, "keep all ties" no longer carries an `O(K)` memory guarantee. Confirm the exact definition with consumers before choosing an implementation.

If data uses `double`, define ordering for `NaN`, `Infinity`, `-0.0`, and missing values, as they can cause surprising orderings. Reject or normalize invalid special scores/amounts before top K; for money, `BigDecimal` in a single currency is usually preferable.

## 11. Distributed Top K: Local Top K and Global Top K

When N records span multiple partitions, a viable strategy is:

1. Each worker picks its **local top K** using the **same total order**.
2. Transfer at most K candidates from each worker to a merge step.
3. From the union of local candidates, pick the **global top K** using the same comparator.

```mermaid
flowchart LR
    P1[(Partition 1)] --> L1["Local top K"]
    P2[(Partition 2)] --> L2["Local top K"]
    P3[(Partition 3)] --> L3["Local top K"]
    L1 --> M["Merge candidates"]
    L2 --> M
    L3 --> M
    M --> G["Global top K"]
    G --> S[(Sink)]
```

**Why does this work here?** If a record X falls outside its partition's top K, that partition already holds at least K records preceding X under the total order. Thus X cannot enter the global top K. Only local top-K candidates need inspection at the global step.

This proof assumes each element is ranked **independently with its final score**, with no global deduplication, no updates, and no cross-partition aggregation needed before ranking. For top K **customers by total revenue**, sum revenue per customer across all partitions before selecting global top K; local top K of transactions or unmerged partial totals will not always suffice.

Consistent tie-breaking is vital: if workers pick by "first arrived," outputs vary with partitioning and retries. Using an immutable secondary key keeps results reproducible.

In memory terms, each worker uses only `O(K)` for its local selection heap. The merge step can maintain a single K-sized heap rather than buffering all `P × K` candidates simultaneously if reading candidates sequentially. Reading/serializing data and network shuffles still carry cost.

## 12. Streaming: Time Windows, Updates, and Retractions

On a **continuous unbounded stream**, "top 10 of all events ever seen" differs from "top 10 in the last 5 minutes":

| Requirement pattern | What state must be stored? | Notes |
|---|---|---|
| Top K over all events seen so far, immutable events | Heap of K candidates | Updates whenever a better event arrives, so output evolves over time |
| Top K within a 5-minute **tumbling window** | Per-window heap/candidates | Watermarks, event time, and late data govern window finalization |
| Top K within a **sliding window** of the last 5 minutes | Must know candidates that can re-enter top K as old items expire | A K-only heap is usually insufficient when winners expire |
| Top K over scores subject to **updates/deletes** | Maintain active versions and replacement candidates | Requires retractions, keyed state, or updatable ordered indexes |
| Top K by grouped totals within a window | Per-key sum state and an updating top-K selector | Cannot compute top K directly from raw events |

### Why Is a K-Heap Insufficient for Expiring Sliding Windows?

Suppose top 1 over the last 5 minutes is currently A (score 100); earlier came B (score 90), which was evicted from the `K = 1` heap. When A expires, **B must become top 1** if B is still inside the window. A heap holding only A no longer knows B exists. You must retain or retrieve eligible active candidates alongside expiration tracking.

### Event Time and Late Events

When windows use `eventTime`, data can arrive **late** or **out of order**. Specify window timezone, watermarks, allowed lateness, and whether the sink allows **updating already-emitted top-K results**. When a late transaction arrives within allowed lateness, an earlier window's leaderboard can change.

For append-only sinks, re-emitting the entire top K on every event creates duplicate rows. Define outputs as snapshots keyed by `windowId + rank`, upserts by `windowId + entityId`, or a retraction changelog—each with distinct semantics and write keys. End-to-end exactly-once requires checkpointing/transactions or idempotency, not just a heap.

### Backpressure and State Limits

Top K reduces data volume **after** the selector, yet the selector still reads and compares every candidate. If source rate spikes above parse/filter capacity or a downstream stage stalls, queues grow. Design bounded queues/batches and monitor `input_rate`, `processing_latency`, `queue_depth`, `state_size`, `watermark_lag`, and `late_event_count`.

## 13. Choosing a Solution in Practical Scenarios

| Scenario | Starting approach | Rationale |
|---|---|---|
| 100 items, need full ordered display | Full sort | Simple; negligible cost |
| 10 million items, need only top 50, sequential read | Heap K | Selector memory scales with K; single pass per record |
| In-RAM array, only need top K items without full order | Quickselect/partition | Linear average time, though mutates array and carries pivot risk |
| SQL with an index matching `ORDER BY score DESC LIMIT 50` | Let optimizer choose and inspect `EXPLAIN` | Can leverage index/top-N sort without app-level sorting |
| Top 10 customers by total revenue | Aggregate per customer first, then top K | Must know each customer's total |
| Top 5 orders per region | Separate heap per region | Isolate state per group; check group count and memory budget |
| Top 10 events in a sliding window | State structure supporting expiration/updates | Plain K-heap fails when winners expire |
| Top K across independent partitions, scores finalized | Local top K → global top K | Cuts candidate network transfer |

In systems that spill to disk, external sorting remains correct and operationally sound for large N; choosing between sort and heap involves weighing I/O cost, implementation complexity, and ordering/reprocessing requirements.

## 14. Verifying Results and Measuring Performance

Before deploying optimizations on large sources, use a **full sort on small datasets** as an oracle to compare against the heap algorithm. Under the same comparator, assert equal element lists in order and count:

```java
static List<Candidate> referenceTopK(
        List<Candidate> source, int k,
        Comparator<Candidate> bestFirst) {
    if (k < 0) {
        throw new IllegalArgumentException("k must be >= 0");
    }
    return source.stream().sorted(bestFirst).limit(k).toList();
}
```

Generate datasets with tied scores, distinct IDs, and permuted read orders; top-K outputs must remain identical when IDs are unique and the comparator forms a total order. Verification matrix:

| Test case | What to prove |
|---|---|
| N = 0, K = 0 or K > 0 | Empty result, no errors |
| K = 0, any N | Empty result |
| K = 1 | Picks exact best item and tie-breaker |
| K = N and K > N | Returns all records in exact order |
| Small K with large N | Heap never holds more than K elements |
| Many tied scores | Selected by secondary key, independent of read order |
| Missing secondary key / malformed score | Follows contract: reject/quarantine before top K |
| Duplicate IDs or update events | Proper deduplication/versioning before top K when ranking entities |
| Filter before vs. after top K | Confirms plan respects the intended eligible set |
| Top K by group totals | Aggregates first, matches full sort on grouped results |
| Multiple partitions | Global top K matches full sort when local/global assumptions hold |
| Late stream events or window expiration | Results update and state cleans up per time policy |

**Do not compare only the sum of scores of the K elements.** Two different lists can have the same sum while holding the wrong records. Compare IDs, scores, row counts, order, and contract metadata. If error/audit sinks must be preserved, test those outputs separately.

Benchmark on the same data and comparator measuring at least:

- `N`, `K`, ratio `K/N`, and end-to-end wall-clock time to complete results.
- Comparison count, CPU time, peak heap, GC activity, bytes read, and state consumption.
- Record counts passing validate/filter/aggregate/top K and emitted to sinks.
- For distributed runs: shuffle bytes, partition skew, and merge duration.
- For streaming: leaderboard update frequency, per-window state size, event-time lag, and retraction count.

Measure at `K = 1`, `K = 10`, `K = 100`, and `K` near `N` to observe where a heap loses its advantage over full sorting. Never draw conclusions solely from tiny examples or asymptotic notation alone.

## 15. Top-K Design Workflow in a Pipeline

1. **Define the ranked entity:** raw event, unique order, aggregated customer, or daily/regional group.
2. **Pin the full ordering:** primary criterion, direction, tie-breaker, missing-data handling, units, and tie policy.
3. **Place it accurately:** parse/normalize → validate → filter eligible set → deduplicate/join/aggregate as needed → top K → sink; reorder stages only after proving equivalence.
4. **Pick the algorithm:** full sort for small sets or complete order, heap when K is small and data streams sequentially, partition/quickselect on a mutable array needing only K candidates.
5. **Define state:** multiple groups/windows, updates/deletes/late data, and whether evicted candidates must ever be recovered.
6. **Design output:** ordered K records, snapshot/changelog, upsert keys, checkpoints, and replay/idempotency rules.
7. **Verify against an oracle:** full sort on small sets, boundary cases for K, ties, duplicates, partitions, errors, and late events.
8. **Benchmark:** peak heap, CPU, shuffle, latency, throughput, and sink capacity before broad rollout.

Design deliverables should include a dataflow diagram, comparator contract, tie rules, algorithm choice, state boundaries, and a verification suite.

## 16. Practice Exercises

**Exercise 1 — Analyzing K and Comparators.** Given `[(A, 80), (B, 95), (C, 95), (D, 90)]`, select K = 2 by descending score then ascending code. Trace the heap contents after each element, identify `peek()`, and compare with a full sort. What happens if only score is compared without a tie-breaker?

**Exercise 2 — Comparing Three Algorithms.** With N = 5,000,000 and K = 100, estimate selection memory overhead for full sort, a K-heap, and quickselect on an array. State assumptions about where the source resides, then explain when quoting only `O(N log K)` can mislead expectations of real-world performance.

**Exercise 3 — Top K by Customer Revenue.** Customer A has 100 transactions of 10,000 VND; customer B has 1 transaction of 500,000 VND. Show why selecting top 1 transaction before aggregating disagrees with "top 1 customer by total revenue," then design the proper pipeline using Java Collections and the Stream API.

**Exercise 4 — Top K with Updates.** An event source emits status and amount versions for the same order. Describe how to deduplicate by `orderId` and version, select the top 10 `PAID` orders, handle late events, and handle an order dropping out of the top 10 after a refund. What must a plain K-heap add?

**Exercise 5 — Distributed Top K.** Three independent partitions each hold 1 million orders with known ranking scores. Prove that local top 20 followed by global top 20 suffices when ranking independent orders under a total comparator. Give a counterexample when the ranked entity changes to **customers by total revenue** across partitions.

**Exercise 6 — Benchmarking and Verification in Java.** Extend `TopKHeapExample` to generate deterministic data with many duplicate scores, test K from 0 to N+1, reverse input order, and assert every result matches `sorted(BEST_FIRST).limit(k)`. Record runtime and peak heap across varying N/K sizes; explain why benchmarks must run under identical data and system conditions.

### Key Takeaways

**When only the K best elements are needed and K is small relative to N, a K-sized heap usually avoids full sorting** with roughly `O(N log K)` time and `O(K)` selector memory. Correctness depends on a total order with tie-breakers, a valid candidate set, and placing top K at the right pipeline stage. Finish computing scores and entity-level aggregations before selecting; in streaming or mutable datasets, add window management, expiration, state, and recovery.
