# Complexity Analysis by Record Count and Key Count

> **Chapter:** Algorithms and Resources  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; while distinguishing batch, streaming, distributed processing, state, time windows, backpressure, failures, and result verification.

A pipeline processing 10 million transactions can run fast when all data belongs to 10 regions, yet consume a huge amount of memory if grouped by 10 million distinct `transactionId` values. Both cases have **10 million input records**, but the number of **unique group keys** is completely different.

Conversely, sorting all 10 million records can be expensive even with only a few regions. A join with a reference table also does not depend only on the record count on one side: you must account for the size of the other table, the number of matched rows, and key cardinality.

In DATA_PROCESSING, you cannot just say "O(N) complexity" and conclude that a pipeline uses few resources. To design a reliable solution, you must separate **the volume of records flowing through each stage**, **the number of keys that must be remembered**, **the number of generated output rows**, **state size over time**, **distributed overhead**, and **the correctness of the aggregation**.

## 1. Learning Outcomes

After this lesson, learners can:

1. Define notation for record count, key count, reference record count, window count, and output size before analyzing a pipeline.
2. Estimate time and memory complexity for `map`, `filter`, `distinct`, `sorted`, `limit`, `groupingBy`, `partitioningBy`, `toMap`, `reduce`, joins, and top-K.
3. Explain why `groupingBy(key, counting())` typically holds memory proportional to the key count, whereas `groupingBy(key)` holds lists with memory proportional to the record count.
4. Compare iterating per key against single-pass grouping, nested-loop join against hash join, and full sort against heap-based top-K.
5. Analyze active key/window counts in streaming and the impact of TTL, watermarks, late events, and backpressure.
6. Recognize cases where distributed processing is still slow due to key skew, shuffle, snapshots, and large state; design proper merge operations.
7. Verify with test datasets and real metrics instead of treating Big-O notation as an absolute prediction of runtime or RAM.

## 2. Start with Meaningful Input Variables

Before estimating, identify **which dataset boundary you are measuring**. The raw record count differs from the post-filter record count, post-join row count, or post-`flatMap` row count.

| Symbol | Meaning | Example |
| --- | --- | --- |
| `N` | Number of input **record occurrences** entering the stage under consideration | 10,000,000 transactions |
| `N'` | Number of records after filter/transform/flatMap | 8,000,000 after filter |
| `K` | Number of **unique group keys** in the stage | 100 regions or 9,000,000 customer IDs |
| `M` | Number of rows in the reference table used for joining | 200,000 SKUs |
| `E` | Number of rows resulting from a join | Can be less than, equal to, or greater than `N` |
| `D` | Number of unique identifiers stored for deduplication | 7,000,000 event IDs |
| `T` | Number of candidates to select for top-T | Top 100 |
| `P` | Number of partitions/workers participating in parallel processing | 16 partitions |
| `W` | Number of active windows within the state retention period | 12 uncleaned 5-minute windows |
| `Q` | Number of **(key, window)** pairs that actually hold state | 30,000 pairs in memory |
| `F` | Average or maximum number of windows/labels **one** record contributes to | 10-minute sliding window, 1-minute slide: typically at most 10 |
| `L` | Length/processing cost of a key or payload, when not treated as constant | Long code strings, large JSON |

Several fundamental constraints apply:

- When each input is assigned exactly **one** valid key, `0 ≤ K ≤ N`.
- If all `K` keys hold state in each of the `W` windows, the number of potential combinations is `K × W`; however, the number of combinations that **actually exist** is `Q ≤ K × W`, as not every pair necessarily occurs.
- A one-to-many join can produce `E > N`; if cardinality is ignored, post-join CPU, RAM, and revenue estimates can all be wrong.
- A `flatMap` generating an average of `F` rows per input sends roughly `NF` rows to the downstream stage, no longer `N`.
- One key can be very "hot": the same `K` and `N` with different load distributions across keys yield different performance.

**Key takeaway:** `N` measures the volume of data passing through; `K` measures the number of state domains to retain. Big-O notation must be tied to a **specific stage** and **assumptions about data structures**.

## 3. What Big-O Can and Cannot Tell You

The notation `O(f(N))` describes how a cost bound grows with input size under certain assumptions. It is **not** a direct conversion from N to seconds or bytes.

For example, two programs both have an average cost of `O(N)`:

- Program A only checks a single Boolean field in each record.
- Program B parses large JSON, normalizes Unicode, performs multiple `BigDecimal` calculations, and writes results over the network.

B can be vastly slower than A because their **constants and system costs** differ. Similarly, a `HashMap` lookup is considered `O(1)` *on average assuming suitable hashing*; this does not mean every lookup takes a single CPU instruction or is immune to hash collisions, key length, GC, and memory overhead.

When planning resources, describe all of the following:

1. **CPU time:** how many parses, comparisons, key hashes, monetary additions, and business logic calls?
2. **Retained memory:** including inputs, indexes, accumulators, group lists, streaming state, temporary objects, and overhead?
3. **I/O:** how many bytes read/written, how many DB/HTTP calls, and how many records shuffled across workers?
4. **Latency:** batch completion time, per-event latency, lookup p95/p99, and watermark wait time?
5. **Correctness:** do post-optimization results remain accurate with duplicates, missing keys, one-to-many joins, version revisions, and reprocessing?

### Total Cost Across Stages

Suppose a pipeline consists of parsing `O(N)`, filtering `O(N)`, grouping `O(N)` on average, and sorting **K group results** `O(K log K)`. We can write:

\[
T(N,K) = O(N + K\log K).
\]

This is more informative than `O(N\log N)` when `K ≪ N`. However, if `K` can approach `N`, the worst-case scaling can still be near `O(N\log N)`.

For memory, if all inputs do not need to be kept in RAM and the collector only stores one accumulator per key:

\[
S(N,K) = O(K)
\]

for **additional aggregation state**, excluding the data source memory, materialized batches, framework buffers, or other in-memory results. If the source is a `List` already loaded with N elements, the program's total memory still includes `O(N)` for that list.

## 4. Map, Filter, and Per-Record Transformations

For a stage that reads and processes each record exactly once:

| Operation | Typical Time | Additional Memory (row-by-row processing) | Notes |
| --- | --- | --- | --- |
| `map(f)` | `O(N × C_f)` | Near `O(1)` for stateless logic, excluding retained output | `C_f` is the per-call cost of `f` |
| `filter(p)` | `O(N × C_p)` | Near `O(1)` when forwarding directly | Using `toList()` requires memory to hold retained rows |
| `flatMap` | Depends on generated rows, typically `O(N + E_{\mathrm{out}})` plus transform cost | Depends on whether output is materialized | One input can produce 0 to many rows |
| `map(...).filter(...).count()` | Typically traverses required elements according to pipeline and Stream optimizations | May not need to retain elements | Do not rely on `map` side effects being guaranteed to run |
| `toList()` | Roughly `O(N')` to build output | `O(N')` | Not bounded streaming state; stores full result |
| `forEach` writing to DB | At least proportional to records sent | Depends on buffering | Round-trips and transactions may dominate |

The `Stream API` has intermediate operations that are generally **lazy**; `map` and `filter` are chained sequentially without necessarily creating a new list after every stage. When a terminal operation such as `collect` is invoked, the pipeline can pass each element through the stages one by one. You should not count the number of `.map()` calls in code to infer how many list copies are created.

A normalization operation on a code of length `L` may need to scan every character; in that case, cost is no longer simply `O(N)` if `L` grows with the data:

\[
T_{\mathrm{normalize}} = O\left(\sum_{i=1}^{N} L_i\right).
\]

Operations such as JSON parsing, regex, unit conversion, or Unicode handling should be measured with actual profiling. Increasing the record count is only one of several variables.

## 5. Grouping by Key: O(N) Time Does Not Mean O(1) Memory

### 5.1. Grouping That Retains All Records

```java
Map<String, List<Sale>> byRegion = sales.stream()
    .collect(Collectors.groupingBy(Sale::region));
```

With a source of `N` elements and `K` distinct regions, the collector retains a list of elements per group:

- **Average time:** roughly `O(N)` for hashing/inserting elements, assuming key extraction and hash/equals have bounded average cost.
- **Additional memory:** `O(K + N)` for the map, lists, and references to the grouped elements; even if upstream still holds the input list, these extra references still consume memory without deep-copying `Sale`.
- **Risk:** when `N` is very large, even a handful of keys still hold vast numbers of references across lists.

If you only need total revenue and counts, there is no need to retain every row per group.

### 5.2. Grouping That Retains Only an Accumulator

```java
Map<String, Long> counts = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::region,
        Collectors.counting()
    ));
```

- **Average time:** roughly `O(N)`.
- **Memory for the group table:** `O(K)` because each key holds one counter, plus map overhead.
- **If `K ≈ N`:** memory is still `O(N)`; data where "nearly every record has its own key" gains little from grouping.
- **If run as a parallel stream:** thread/task-local accumulators and maps may exist before merging, causing **peak temporary memory** to exceed the final result's `O(K)`.

To compute multiple metrics, a per-key accumulator can hold `count`, `sum`, `min`, `max`, or other required fields. As long as each accumulator's size is bounded independently of the number of rows in the group, primary state memory tracks `K`.

### 5.3. Boolean Partitioning

```java
Map<Boolean, Long> paidCounts = sales.stream()
    .collect(Collectors.partitioningBy(
        sale -> sale.paid(),
        Collectors.counting()
    ));
```

For **two** Boolean buckets, a counting collector needs `O(1)` state in terms of group count; `N` records are traversed. However, `partitioningBy(predicate)` without a downstream counting collector holds **two lists** containing `N` elements in total, thus requiring `O(N)` references in the result.

**Lesson:** the same grouping function can have vastly different cost profiles depending on its **downstream collector**.

### 5.4. Multi-Dimensional Grouping

If grouping by `(region, status, window)`, the key count is no longer just the number of regions. Let `K_r` be the number of regions, `K_s` the number of statuses, and `W` the number of open windows; the theoretical number of combinations is:

\[
K_{\mathrm{potential}} = K_r \times K_s \times W.
\]

However, memory primarily tracks the number of combinations that **actually occur and have not been evicted**, denoted `Q`:

\[
S_{\mathrm{aggregate}} = O(Q).
\]

If a single customer has thousands of classification labels, multi-dimensional grouping can trigger a **cardinality explosion** even when `N` per minute stays constant. You must monitor actual `K` and `Q` over time rather than estimating solely from a catalog.

## 6. Java 17: Comparing Per-Key Scans Against Single-Pass Grouping

Suppose you have a list of parsed/normalized transactions by region. The goal is to compute transaction count and total amount per region.

**Slow approach:** for each region, scan the entire transaction list to compute count and sum; if there are `K` regions, you scan roughly `N × K` times.

**Better approach:** traverse transactions in **one pass**; each record updates an accumulator keyed by `region`. With a hash map and valid keys, expected time is near `O(N)` and accumulator memory is near `O(K)`.

The complete example below runs on Java 17+. Save it as `RecordsAndKeysComplexityDemo.java`.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class RecordsAndKeysComplexityDemo {
    record Sale(
        String id, String region, BigDecimal amount, Instant eventTime
    ) {
        Sale {
            id = Objects.requireNonNull(id, "id").strip();
            region = Objects.requireNonNull(
                region, "region").strip().toUpperCase(Locale.ROOT);
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(eventTime, "eventTime");

            if (id.isBlank() || region.isBlank() ||
                    amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid sale");
            }
        }
    }

    record Summary(long count, BigDecimal total) {
        Summary {
            Objects.requireNonNull(total, "total");
        }
    }

    static final class Acc {
        private long count;
        private BigDecimal total = BigDecimal.ZERO;

        void add(Sale sale) {
            count = Math.addExact(count, 1L);
            total = total.add(sale.amount());
        }

        Acc merge(Acc other) {
            count = Math.addExact(count, other.count);
            total = total.add(other.total);
            return this;
        }

        Summary snapshot() {
            return new Summary(count, total);
        }
    }

    // O(N*K): each key scans N transactions again.
    static Map<String, Summary> naive(
        List<Sale> sales, List<String> uniqueRegions
    ) {
        Map<String, Summary> result = new java.util.HashMap<>();

        for (String region : uniqueRegions) {
            long count = 0;
            BigDecimal total = BigDecimal.ZERO;
            for (Sale sale : sales) {
                if (sale.region().equals(region)) {
                    count = Math.addExact(count, 1L);
                    total = total.add(sale.amount());
                }
            }
            result.put(region, new Summary(count, total));
        }
        return Map.copyOf(result);
    }

    // Expected O(N) time, O(K) state (excluding input).
    static Map<String, Summary> grouped(
        List<Sale> sales, boolean parallel
    ) {
        var source = parallel
            ? sales.parallelStream()
            : sales.stream();

        Map<String, Summary> result = source.collect(
            Collectors.groupingBy(
                Sale::region,
                Collector.of(
                    Acc::new,
                    Acc::add,
                    Acc::merge,
                    Acc::snapshot
                )
            )
        );
        return Map.copyOf(result);
    }

    // Sort K group results instead of N source rows.
    static List<Map.Entry<String, Summary>> rankByTotal(
        Map<String, Summary> totals
    ) {
        return totals.entrySet().stream()
            .sorted(
                Comparator.<Map.Entry<String, Summary>, BigDecimal>
                    comparing(entry -> entry.getValue().total())
                    .reversed()
                    .thenComparing(Map.Entry::getKey)
            )
            .toList();
    }

    public static void main(String[] args) {
        Instant t = Instant.parse("2026-11-29T01:00:00Z");
        List<Sale> sales = List.of(
            new Sale("s1", " hcm ", new BigDecimal("100.00"), t),
            new Sale("s2", "HN", new BigDecimal("20.00"), t),
            new Sale("s3", "HCM", new BigDecimal("25.00"), t),
            new Sale("s4", "DN", new BigDecimal("40.00"), t),
            new Sale("s5", "HN", new BigDecimal("30.00"), t)
        );

        List<String> regions = sales.stream()
            .map(Sale::region).distinct().toList();

        Map<String, Summary> slow = naive(sales, regions);
        Map<String, Summary> fast = grouped(sales, false);
        Map<String, Summary> parallel = grouped(sales, true);

        if (!slow.equals(fast) || !fast.equals(parallel)) {
            throw new AssertionError("Different aggregation results");
        }

        Summary hcm = fast.get("HCM");
        Summary hn = fast.get("HN");
        Summary dn = fast.get("DN");

        if (hcm == null || hcm.count() != 2 ||
            hcm.total().compareTo(new BigDecimal("125.00")) != 0 ||
            hn == null || hn.count() != 2 ||
            hn.total().compareTo(new BigDecimal("50.00")) != 0 ||
            dn == null || dn.count() != 1 ||
            dn.total().compareTo(new BigDecimal("40.00")) != 0) {
            throw new AssertionError("Wrong totals: " + fast);
        }

        var ranked = rankByTotal(fast);
        if (!ranked.stream()
                .map(Map.Entry::getKey)
                .toList().equals(List.of("HCM", "HN", "DN"))) {
            throw new AssertionError("Wrong ranking");
        }

        System.out.println("N=" + sales.size());
        System.out.println("K=" + fast.size());
        System.out.println("HCM total=" + hcm.total());
        System.out.println("Ranked regions=" +
            ranked.stream().map(Map.Entry::getKey).toList());
    }
}
```

Expected output:

```text
N=5
K=3
HCM total=125.00
Ranked regions=[HCM, HN, DN]
```

### Complexity Analysis of the Example

**`naive` approach:**

- Iterates through `K` region names, scanning `N` sales per region → roughly `N × K` key checks, taking `O(NK)` time assuming bounded key comparison cost.
- Retains only `K` summaries in the output, so auxiliary memory is `O(K)`, excluding the input list and region name list.
- If `K = 1`, this may be acceptable. If `K ≈ N`, runtime approaches `O(N²)`, which is very expensive.

**`grouped` approach:**

- Each sale is dispatched into a hash key; average time is near `O(N)` for the main stage.
- Each unique key holds one `Acc`; state memory is `O(K)`.
- `Map.copyOf` creates a snapshot distinct from the mutable map, incurring additional time/memory proportional to `K` at completion.
- `Collector.of(Acc::new, ...)` creates accumulators **local to the collection execution**; no mutable static variables are shared across runs.
- In parallel mode, multiple temporary group tables and a merge step may exist, so peak RAM and CPU may be higher even when wall-clock time across multiple cores decreases.

**`rankByTotal` approach:**

- Sorts only the `K` output entries, with standard comparison sort cost roughly `O(K log K)`.
- Output is a list of `K` entries, requiring `O(K)` memory.
- `thenComparing(Map.Entry::getKey)` provides a deterministic tie-breaker for regions with identical totals; it does not depend on the iteration order of `Map.copyOf`.

**Important assumptions:** input data is already normalized, no DB reads are needed, there are no duplicate events, no row-multiplying joins occur, and key extraction plus hash/equals are sufficiently cheap. When relaxing these assumptions, the cost model must add the corresponding overhead and potential row multiplication.

### Distinguishing Algorithmic Efficiency from Benchmarking

The `N=5, K=3` example only verifies **correctness**. It is not enough to prove how much faster one approach is in percentage terms. On small datasets, collector instantiation, JVM warm-up, JIT compilation, and allocation costs can outweigh asymptotic strategy benefits.

For serious performance measurement, use a realistic dataset, a warmed-up JVM, and a proper benchmarking tool; measure throughput, latency distribution, allocation/GC, and peak heap. Never draw optimization conclusions from a single `System.nanoTime()` measurement over a few records.

## 7. HashMap, TreeMap, and Key Creation Cost

`HashMap` has near `O(1)` average lookup/insert time under good hashing assumptions. `TreeMap` maintains ordered keys and typically takes `O(log K)` for search/insert.

| Structure | Typical Lookup/Insert | Key Ordering | Resource/Trade-offs |
| --- | --- | --- | --- |
| `HashMap` | Average `O(1)` | No iteration order guarantee | Usually efficient for grouping by key |
| `LinkedHashMap` | Average `O(1)` | Configured iteration order (usually insertion order) | Extra overhead to maintain order links |
| `TreeMap` | `O(log K)` | Sorted by key comparator | Useful when ordered traversal or range queries by key are needed |
| `ConcurrentHashMap` | Concurrent lookup/update with contention-dependent performance | No overall iteration order guarantee | Does not automatically isolate separate jobs |
| `HashSet` | Average `O(1)` for `contains/add` | No business ordering | ID deduplication within retention scope |

**Key cost also matters.** Hashing a `String` may traverse its contents if the hash code is not cached; comparing long strings can be costly. Constructing keys by string concatenation, generating JSON, or building complex objects per event can cause heavy allocation even when the map structure has favorable Big-O.

Prefer keys with explicit, immutable types:

```java
record GroupKey(String region, Instant windowStart) {}
```

Never use a key object whose fields can be mutated after insertion into a `HashMap`; changing hash/equals can make the entry unreachable.

### Worst-Case Is Not Average-Case

Never promise that every hash operation is **worst-case O(1)**. Hash collisions, bucket layout, key distribution, memory footprint, and GC increase actual cost; in modern Java, `HashMap` handles heavily colliding buckets using tree structures when conditions are met, yet final performance still depends on key types and JDK version contracts.

Therefore, write "**average/expected O(N)** for hash-based grouping" rather than claiming "O(N) in all cases."

## 8. Sort the Entire Dataset or Only the Group Results?

### Sorting N Records

```java
List<Sale> ordered = sales.stream()
    .sorted(Comparator.comparing(Sale::eventTime))
    .toList();
```

A standard comparison sort takes roughly `O(N log N)` time; `Stream.sorted()` is a stateful operation and, when producing a full sorted result, typically buffers the data to sort it. If `N` is very large, this step can dominate both CPU and RAM.

### Grouping First, Then Sorting K Results

If the goal is "which region has the highest revenue," sorting every transaction is unnecessary. You can do:

```text
N sales -> groupingBy(region, sum) -> K group results
        -> sort K group results -> ranked report
```

Expected cost:

\[
T = O(N + K\log K), \qquad
S_{\mathrm{aggregate+rank}} = O(K)
\]

excluding the input if already loaded into RAM. When `K ≪ N`, sorting cost drops dramatically.

**Do not reorder group/sort arbitrarily.** If the requirement is "the 10 most recent transactions," you must compare individual **transactions**—you cannot group by region and sort total revenue to produce that list.

### Top-T via Heap

If you only need the top `T` results out of `K` groups:

- Sorting all `K` groups: roughly `O(K log K)` time, `O(K)` output memory.
- Maintaining a heap of size `T`: roughly `O(K log T)` time, `O(T)` candidate memory; at the end, the `T` results can be sorted for display.

`PriorityQueue` does not guarantee FIFO order for tied elements. You must use a comparator with a **deterministic tie-breaker**, such as descending revenue followed by ascending region code. In streaming, a top-T heap can retain only T candidates, but if previously emitted candidates can be revised or retracted, additional state is needed to handle corrections. You cannot discard all data while still supporting arbitrary historical queries.

## 9. Deduplication by Unique ID Count

Given `N` events and `D` unique IDs:

```java
Set<String> seen = new HashSet<>();
List<Event> unique = new ArrayList<>();

for (Event event : events) {
    if (seen.add(event.id())) {
        unique.add(event);
    }
}
```

- **Average time:** `O(N)` hash/insert operations.
- **State memory:** `O(D)` for `seen`, plus `O(D)` for the `unique` list if retaining results.
- **If only counting unique items:** you can omit the list, but you still must store the seen IDs to count accurately unless using an alternative method with specific bounds.

However, **deduplication is not conflict resolution**. If the same `eventId` arrives with two different payloads, the code above keeps the first seen and drops subsequent ones. The outcome depends on input order unless a versioning policy exists. You must distinguish exact replays, valid revisions, and conflicts requiring quarantine.

### Streaming and TTL

On an unbounded stream, retaining all IDs forever causes `D` to grow indefinitely over time. If IDs are only kept for a TTL or window, memory depends on **the number of active IDs**, not total IDs ever seen.

This introduces a trade-off:

- Short TTL: lower RAM, but late duplicates arriving after the TTL may slip through.
- Long TTL: preserves more history, but increases RAM/state store/checkpoint size.
- Exact full-history deduplication: typically requires durable storage, unique constraints, or a scoped arbitration process; you cannot assume an in-memory `HashSet` suffices.

Approximate distinct counting can be used when only an **estimate of unique elements** is needed; however, estimation is unsuitable for deciding accurately whether a payment ID has already been processed.

## 10. Joins: N, M, and Output Row Count E

Suppose there are `N` transactions and `M` rows in a product reference table.

### 10.1. Nested-Loop Join

The naive approach:

```text
for each sale in N:
    for each product in M:
        if sale.sku == product.sku:
            emit joined row
```

This performs roughly `N × M` key comparisons, taking `O(NM)` time before counting the work of emitting `E` output rows. When both sources are large, this complexity is prohibitively expensive.

### 10.2. Hash Join

Prepare an index on the reference side:

```text
Build index: M product rows -> Map<sku, product>
Probe:       N sale rows -> lookup sku
Emit:        E joined rows according to cardinality
```

If each SKU has exactly **one** valid reference row and hashing behaves well:

\[
T_{\mathrm{hashJoin}} = O(M+N+E)
\]

under the average-cost model, with index-building memory around `O(M)`. For a many-to-one join, `E ≤ N` for an inner join, and for a left join producing one outcome per sale, `E = N`.

**Never load duplicate SKUs via `Map.put` and silently treat it as a valid join.** A reference table with duplicate keys and differing payloads requires a conflict-resolution policy; otherwise, the map silently keeps the last row, while a SQL join could emit multiple rows and multiply monetary totals.

### 10.3. One-to-Many and Many-to-Many

Let `m_i` be the number of right-hand rows matching transaction `i`; for an inner join:

\[
E = \sum_{i=1}^{N} m_i.
\]

If one key appears in all `N` transactions and all `M` reference rows, `E` can approach `N × M`. In that case, even though hash lookup is fast, **the cost of generating and storing the output remains enormous**.

Materialized output memory generally includes an `O(E)` component; even if emitted in streaming fashion with smaller immediate buffers, I/O and downstream processing cost still scale with `E`.

### 10.4. Sort-Merge Join and Temporal Join

With two unsorted inputs, a sort-merge join can take roughly:

\[
O(N\log N+M\log M+E)
\]

for sorting and emitting results. If both inputs are already appropriately ordered, the merge phase can be near `O(N+M+E)`, depending on cardinality and duplicate-key handling.

For a versioned reference table where each key has `v_k` validity intervals, a `NavigableMap<Instant, Version>` can look up the effective start timestamp via `floorEntry` in roughly `O(log v_k)`, **provided the index is properly prepared and `validTo`/overlap checks are performed**. Never look up the "current version" when the requirement asks for the value effective at **event time**.

## 11. Time Windows and Active State Count

In streaming, the total record count since system startup can grow without bound. Therefore, Big-O in terms of total `N_{\mathrm{ever}}` does not help estimate RAM when state is properly expired.

Instead, examine:

- `K_{\mathrm{active}}`: number of keys with live events or state;
- `W_{\mathrm{active}}`: number of open windows or windows retained for late data;
- `Q_{\mathrm{active}}`: number of `(key, window)` pairs actually holding an accumulator;
- `D_{\mathrm{active}}`: number of event IDs retained for deduplication;
- `R_{\mathrm{active}}`: number of results/corrections awaiting sink confirmation.

If each pair only holds a bounded-size accumulator, primary memory takes the form:

\[
S_{\mathrm{state}} =
O(Q_{\mathrm{active}} + D_{\mathrm{active}} + R_{\mathrm{active}}),
\]

excluding payload bytes, indexes/references, logs/checkpoints, and engine overhead. `Q_{\mathrm{active}}` is upper-bounded by `K_{\mathrm{active}} × W_{\mathrm{active}}`, though it can be much smaller if not every key is active in every window.

### Tumbling Window

With a 5-minute window, each event belongs to exactly one window if event time is valid and half-open intervals `[start,end)` are used. Feeding `N` events into a keyed window and summing takes near `O(N)` average time; state memory scales with the number `Q` of retained `(key, window)` pairs.

If each window requires the full list of records for sorting, memory also depends on the number of events buffered in the window, not just `Q`.

### Sliding Window and Fan-Out Factor F

A 10-minute window sliding every minute causes an event to belong to up to roughly **10 windows** under normal conditions. Here the fan-out is `F ≈ 10`:

\[
T_{\mathrm{updates}} = O(NF)
\]

and the number of state pairs can scale accordingly. A framework may optimize this by sharing subwindows or accumulating per pane, but that is an **implementation-specific optimization**, not a guarantee of every sliding-window algorithm.

### Session Window

With session windows, the number of sessions created depends on inter-event gaps per key and the session gap rule. Late events can **merge two previously separated sessions**, requiring state merging and result retractions. Cost analysis must account for session state count and merge overhead, not just incoming event count.

### TTL, Allowed Lateness, and Watermarks

The longer state is retained to accept late events, the larger `W_{\mathrm{active}}` and `Q_{\mathrm{active}}` can become. Watermarks coordinate window emission/closing by event time, but they do not prove that no late events remain.

A TTL that is too short can purge a window before the lateness policy expires; a TTL that is too long inflates RAM and checkpoint size. You must estimate **peak state under backlog/backpressure**, not just the average during healthy operation.

## 12. Distributed Processing: P Workers Do Not Guarantee P× Speedup

Suppose `N` events are split across `P` partitions. If split evenly and each worker performs `O(N/P)` work, throughput can increase. In practice, however, there are also:

- Network shuffle costs to co-locate matching keys;
- Serialization/deserialization, checkpointing, and state storage costs;
- Size of data that must be broadcast;
- Merging of partial aggregates;
- **Key skew** causing one partition to process far more data than others.

Let `N_i` be the number of events processed by worker `i`. If workers are comparable and run in parallel, the time of the parallelizable portion is typically dominated by:

\[
T_{\mathrm{critical}} \gtrsim
\max_{1\le i\le P} T_i,
\]

where `T_i` generally grows with `N_i` and that partition's state, plus communication/coordination overhead. When a hot key receives 70% of events, most of the load can funnel into a single partition, creating a bottleneck even while many other workers sit idle.

### Key Partitioning and Key Distribution

Two inputs with the same `N=10^7` and `K=10^4` can behave very differently:

- **Uniform distribution:** each key receives roughly 1,000 events.
- **Skewed distribution:** one key receives 7 million events, while 9,999 keys split the remainder.

Same N, same K, same average Big-O, yet throughput and p99 latency can differ drastically. You must measure **largest group size**, top hot keys, per-partition event rates, peak state, and checkpoint duration.

### Local Pre-Aggregation

If the aggregation operation is associative, you can do:

```text
Worker A: events -> partial Summary(key)
Worker B: events -> partial Summary(key)
Worker C: events -> partial Summary(key)
                   ↓
        Merge Summary by key
                   ↓
                  Sink
```

Instead of sending every event over the network, each worker can emit one summary per local key. When each partition has `K_i` keys, the potential volume of records exchanged drops from roughly `N` down to `ΣK_i`; actual savings depend on key distribution and overhead. It does not always shrink if every event has a distinct key.

**Correctness condition:** summaries must retain enough information to merge. For example, an average must retain `(sum,count)`, not just the partial average; corrections/retractions must have defined update rules. For selecting the "latest record," there must be a deterministic comparator/sequence rather than picking whichever task finishes last.

### Broadcasting a Reference Table

A small table of `M` rows can be broadcast to `P` workers for fast local lookups, but total copies across the system can approach `P×M` (plus overhead). If the reference table is large, partitioning the reference or using remote lookups may make more sense, trading off increased shuffle, network latency, or load on the reference store.

When the reference table updates, versions must be synchronized across workers; one record processed with v1 and an identical record processed with v2 can end up with different categories/amounts, even when the join lookup itself is `O(1)`.

## 13. Backpressure: Records per Second Is Not Enough

A pipeline has an arrival rate `λ` (events/second) and an available processing rate `μ` (events/second). If `λ > μ` over a sustained interval, backlog tends to grow proportionally to the gap between the two rates. As backlog grows:

1. Processing-time lag increases relative to event time.
2. Events sitting in queues/buffers increase; RAM or queue storage grows.
3. More windows/state remain open longer because watermarks advance slowly.
4. Reference lookups using "current processing time" easily diverge from versions effective at event time.
5. Checkpoints or state snapshots take longer.

Do not use a single Big-O formula to predict backpressure. Measure **ingress/egress rates**, queue depth, CPU, heap, GC, I/O, event-time lag, checkpoint duration, and active window count.

Even if average arrival rate is below processing rate, bursty input can still cause significant backlog spikes and p99 latency. In a multi-stage system, overall pipeline throughput is governed by **the slowest stage or resource bottleneck**, not the sum of theoretical stage capacities.

### Ways to Reduce Load While Preserving Semantics

| Measure | Benefit | Condition to Verify |
| --- | --- | --- |
| Early filtering | Reduces N for downstream | Predicate does not depend on later-computed fields and does not drop audit records |
| Local aggregation | Reduces shuffled rows | Merge function is sound and does not discard details needed for corrections |
| Index reference data | Avoids scanning M rows per lookup | Unique keys, consistent snapshot/version |
| Top-T via heap | Avoids sorting all K groups | Tie-breaking policy and modified/late records |
| Bounded TTL | Limits long-lived state | Does not violate dedup/late-event contract |
| Increase partitions | Increases parallelism for distributable load | Check key skew, network, and merge overhead |
| Spill to disk | Prevents OOM when state/lists grow large | Increased I/O and latency; consistency must remain intact |
| Batch lookup/caching | Reduces network round-trips | Version-aware cache; never serve wrong stale reference data |

## 14. Real Memory: Never Estimate Solely from sizeof(value)

Suppose you store `K` entries in `HashMap<String, Summary>`. Each entry usually consumes far more bytes than the key text and count alone:

- Map/node/bucket objects and references;
- `String` objects and character arrays, or intermediate key objects;
- `Summary` or accumulator objects;
- `BigDecimal` objects and internal numeric representations;
- Object headers, padding/alignment, and JVM characteristics;
- Collector buffers, streams, hash table resizing, and snapshots/copies;
- Objects still referenced from inputs, queues, logs, and checkpoints.

Thus, **`O(K)` does not mean "only 8 bytes per key."** If `K` grows from 1,000 to 10 million, entry overhead and allocation can outweigh the cost of monetary additions.

### Contrasting N and K

| Scenario | N in Batch | K Unique Keys | Per-Key Count/Sum State | Dominant Risk |
| --- | ---: | ---: | --- | --- |
| Revenue across 20 regions | 10,000,000 | 20 | `O(20)` accumulators | Read/parse CPU and I/O dominate |
| Revenue across 1M customers | 10,000,000 | 1,000,000 | `O(10^6)` accumulators | RAM, GC, checkpointing, hotspots |
| Group by event ID | 10,000,000 | Near 10,000,000 | Near `O(N)` state | Group-by barely reduces data size |
| Group & keep lists for 20 regions | 10,000,000 | 20 | `O(N+K)` references | Lists retain all N records |
| 20 regions in 12 open windows | Stream rate | Up to 20 region keys | Up to 240 pairs if all regions active | State retention and lateness |
| 1M customers in 12 windows | Stream rate | 1,000,000 | Theoretical max 12 million pairs | High cardinality; state store can become huge |

These illustrative numbers highlight the **shape of complexity**, not specific RAM benchmarks. For capacity provisioning, measure actual bytes/key, peak key count, update frequency, snapshots/checkpoints, and safety margins.

### From Big-O to Resource Budgeting

A pragmatic approach is measuring on a representative sample:

1. Determine record count `N_sample` and key count `K_sample`; measure the largest group.
2. Measure live heap after GC, peak heap, allocation rate, and processing time.
3. Compare two samples with **the same N but different K**, and two samples with **the same K but different N**.
4. Project growth using a model with components `aN + bK + cQ + dE`, using **measured** coefficients and confidence bounds.
5. Reserve budget for bursts, checkpoints, fan-out, buffers, JVM overhead, and concurrent versions.
6. Re-measure after changing collectors, DTOs, rules, reference tables, or partition counts.

Never extrapolate unconditionally from a uniformly distributed sample to a production system with heavy skew or many late events.

## 15. Choosing Structures by Goal

The summary table below gives typical **in-memory** estimates assuming well-behaved hash keys and valid inputs. `S` denotes **stage-local auxiliary memory**, not necessarily the full input or sink.

| Requirement | Approach | Expected Time | Expected State/Memory |
| --- | --- | --- | --- |
| Read & normalize row-by-row | `map`, `filter` | `O(N)` × per-record cost | `O(1)` if emitted directly |
| Materialize filtered output | `filter().toList()` | `O(N)` | `O(N')` |
| Count by Boolean | `partitioningBy(p, counting())` | `O(N)` | `O(1)` |
| Collect all rows into per-key lists | `groupingBy(key)` | Average `O(N)` | `O(N+K)` |
| Count/sum by key | `groupingBy(key, downstream)` | Average `O(N)` | `O(K)` |
| Exact ID deduplication | `HashSet` / keyed state | Average `O(N)` | `O(D)` |
| Sort N records | `sorted(comparator)` | Typically `O(N log N)` | Possibly `O(N)` when materialized |
| Sort K computed groups | Sort `Map.Entry` | Typically `O(K log K)` | `O(K)` |
| Top-T from K groups | Heap of size T | Typically `O(K log T)` | `O(T)`, excluding group input |
| Nested-loop join | Scan N × M | `O(NM+E)` | Depends on result retention |
| Hash join with reference | Build M, probe N | Average `O(M+N+E)` | `O(M)` + output if retained |
| As-of lookup by key | `floorEntry` over `v_k` versions | `O(log v_k)` per query | `O(M)` history/index |
| Tumbling keyed aggregate | One update per event | Average `O(N)` over measurement scope | `O(Q_{\mathrm{active}})` |
| Sliding keyed aggregate | Event enters F windows | Typically `O(NF)` without pane sharing | Proportional to live key-window pairs |
| Multi-label `flatMap` | F assignments per event | `O(NF)` | Depends on materialization vs aggregation |
| Distributed partial aggregate | Local + merge | Local by N_i, merge by partial key count | Proportional to `ΣK_i` and per-worker state |

Do not apply this table mechanically to operators with side effects, external lookups, expensive comparators, unbounded sources, or strict late-correction requirements. When a step produces `E` rows, **downstream's N becomes E**, no longer the pre-join N.

## 16. Verifying Complexity and Correctness via Controlled Experiments

To verify a design, vary **one variable at a time**:

| Experiment | Fixed | Varied | What to Observe |
| --- | --- | --- | --- |
| Few vs many group keys | `N` and payload size | `K` from 10 to near N | Heap, allocation, checkpointing |
| Scale with N | `K`, key distribution | `N` increased 10× | CPU/throughput, operation counts |
| Key skew | `N` and `K` | Uniform → 1 hot key | Max partition lag, p99 latency |
| Join cardinality | `N, M` | Reference matches per key | `E`, output bytes, revenue |
| Top-T | `K` | Small `T` → large `T` | Heap/sort CPU, candidate RAM |
| Sliding windows | N, K | `F` and allowed lateness | Active Q, update/state CPU |
| Snapshot/reference | `N` | `M` and effective version count | Index memory, lookup latency |
| Parallelism | `N, K`, skew | `P` workers | Actual speedup, shuffle/merge overhead |
| TTL | Event rate | Short/long retention | State bytes and late duplicates |

**Never trade correctness for impressive benchmark numbers.** Every algorithmic change must pass a suite of data invariants:

1. **Conservation:** the number of records received at a defined boundary equals the sum of accepted/rejected/quarantined under non-overlapping classification.
2. **Group total:** if each valid record belongs to exactly one group, the sum of `count` across groups equals the number of accepted records after deduplication.
3. **Amount total:** the `BigDecimal` sum across groups equals the sum of valid amounts under the rounding and currency policy.
4. **Join cardinality:** under a many-to-one contract, each input produces at most one matched row; unmatched rows are tracked separately.
5. **Replay/idempotency:** replaying the same ID and version does not increase contributions; a correction that changes a group must subtract the old and add the new.
6. **Partition invariance:** for the same multiset of data, changing partitioning or encounter order does not alter group totals when the merge operation is properly associative.
7. **Top-T semantics:** elements at tie boundaries follow a deterministic tie-breaker, independent of worker completion scheduling.
8. **Reference version:** identical inputs with the same snapshot/rule version produce identical outputs; any version difference must explain any delta.

### Test That Increases K Without Increasing N

A useful test: generate two batches of 100,000 records each, where batch A has only 10 `regionKey` values and batch B has 90,000 distinct `customerId` values. After `groupingBy(counting())`, batch A holds roughly 10 accumulators while batch B holds roughly 90,000 accumulators. This directly demonstrates **memory complexity scaling with K, not solely with N**.

### Test Join Before and After Increasing Cardinality

Take 1,000 sales where each sale matches exactly one product reference: `E=1,000`. Then add two duplicate-SKU reference rows per product; if a many-to-many join occurs, `E` can become 3,000. If revenue triples, that is a **data contract bug**, not merely a performance issue. Duplicate keys and join multiplicity must be caught before summing money.

### Operational Metrics to Publish

At minimum, track:

- `input_events_total`, `output_events_total`, `join_output_rows`, `quarantine_total`;
- `distinct_group_keys`, `active_key_window_pairs`, `active_dedup_ids`;
- `max_group_size`, `hot_key_fraction`, per-partition key count;
- `heap_used_bytes`, `allocation_rate`, `gc_pause`, `state_store_bytes`;
- `processing_latency`, `event_time_lag`, `backpressure_queue_depth`;
- `checkpoint_size`, `checkpoint_duration`, `late_event_count`;
- `reference_version` and `rule_version` of the output.

Metrics must have consistent measurement scopes. The number of keys in one batch, the number of live keys in streaming state, and the number of keys ever seen since system startup are **three distinct quantities**.

## 17. Applied Exercise

An e-commerce platform runs the following pipeline:

```text
raw orders
  → validate / normalize
  → dedup by eventId
  → join product reference
  → filter paid
  → group by (region, category, windowStart)
  → aggregate amount/count
  → top 20 category-regions by revenue
  → sink supporting result updates
```

Suppose a batch has 30 million events, 25 million unique IDs, 5,000,000 products in the reference table, 50 regions, 200 categories, and 5-minute time windows. The system runs in parallel across 16 partitions. Some regions are extremely hot, events can arrive up to several hours late, and the product reference changes versions by effective timestamp.

Tasks:

1. Assign the variables `N, N', K, M, D, E, P, W, Q, T` at **the exact boundaries** of the pipeline. Do not assume K is 50: consider the `(region, category, windowStart)` combination.
2. Estimate time/memory for deduplication, reference preparation, hash join, grouping, and top-T; explicitly state the assumptions required to claim average `O(N)`.
3. Analyze two cases: each event matches at most one reference row, and each event can match three reference rows. Identify what changes affect `E` and downstream totals.
4. Compare three grouping approaches: retaining `List<Order>` per key, using a `count/sum` accumulator, and rescanning all N per K. Analyze both `K≪N` and `K≈N`.
5. Choose a top-20 strategy: sorting all groups vs a heap of size T; design a tie-breaker so replays produce consistent results.
6. Estimate active key-window pairs under a multi-hour allowed lateness policy; explain why state TTL must not be calculated as just "one 5-minute window."
7. Analyze key skew when 70% of events concentrate in one region; propose partial aggregation or repartitioning and the conditions needed to avoid double counting.
8. Propose at least six resource metrics and four data quality invariants across batch, streaming, and distributed execution.
9. Design three test datasets: (a) same N, different K; (b) same N and K, different key distributions; (c) same N and M, different join output row counts.
10. Propose a before/after verification plan proving actual CPU/RAM reductions without changing monetary totals, counts, or duplicate/correction resolution decisions.

**Completion criteria:** a reader of your design document can answer **how many rows are scanned, how many keys are retained, how many rows are produced after joins, how many windows are live, and which resource is the real bottleneck**; all assumptions and limits of each estimate are clearly stated.

## Key Takeaways

**Record count N drives the volume of work flowing through a pipeline; key count K typically drives group-state memory.** However, a join can generate `E` rows, streaming can retain `Q` key-window pairs and `D` dedup IDs, and distributed systems are shaped by `P` workers, key skew, shuffle, and checkpointing. Never equate `groupingBy`'s average `O(N)` with "always fast" or "low RAM."

In DATA_PROCESSING, choose data structures to match your goal: process row-by-row when possible; retain only accumulators instead of full lists when only totals are needed; prepare reference tables before joining; sort K groups instead of N rows where appropriate; use a heap for contracted top-T; bound keyed/window state over time; and verify gains with real metrics. **A sound analysis must identify which variable is growing, which resource is being held, and which results must be preserved.**
