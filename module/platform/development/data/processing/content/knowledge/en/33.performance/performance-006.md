# Optimizing Joins, Aggregations, and Sorting Based on Actual Data Distribution

A data pipeline can use the exact same `join`, `groupBy`, and `sort` operations yet show vastly different performance between two days: an ordinary day has one million transactions distributed evenly across customers, whereas a promotion day sends 70% of transactions to a small set of product codes. Even with the **same record count**, partitioning, memory, network, join, and aggregation costs can differ completely.

In the **DATA_PROCESSING** module, learners design pipelines that normalize, filter, transform, join, group, and aggregate data with Java Collections/Stream API, then scale to batch, streaming, and distributed processing. This lesson belongs to the **Performance** chapter: optimization must be driven by **actual data distribution**, filter **selectivity**, **join fan-out**, and **number of groups**, rather than looking solely at total row count or picking a data structure out of habit.

The goal is to answer: when to build a `HashMap` index, when a sort-merge join makes sense, when to pre-aggregate, when top-K suffices instead of full sorting, and how to spot a hot key bottlenecking a JVM or cluster.

## 1. Performance is shaped by data shape

Consider two sources: `orders(orderId, customerId, amount)` with N transactions and `customers(customerId, tier)` with M customers. The pipeline must join both sources, compute revenue by `tier`, and return the top 10 groups.

Characteristics that govern execution:

| Characteristic | Diagnostic question | Optimization implication |
| --- | --- | --- |
| **Cardinality** | How many distinct `customerId` keys exist? | Dictates join index size, group count, and aggregation state size. |
| **Frequency distribution** | How often does each key appear? Do a few keys dominate records? | Hot keys cause skewed load, oversized partitions, or concentrated state. |
| **Join selectivity** | How many records match? Is the join one-to-one or one-to-many? | Determines intermediate row counts and shuffle/write costs. |
| **Null/missing keys** | How many keys are null or missing on the other side? | Affects inner/outer join accuracy, output row count, and error handling. |
| **Row width** | Does a record hold a few integers or a multi-KB JSON payload? | Dictates memory, serialization, and network traffic. |
| **Existing order** | Is the input already clustered/sorted by key? | Can leverage merge joins or streaming aggregation without re-sorting. |
| **Number of groups** | After `groupBy`, are there 10 groups or millions? | Drives choice of in-memory map, disk spill, or distributed processing. |
| **Top-K ratio** | Do we only need the top 10 results or the full sorted order? | A size-K heap is typically far cheaper than a full sort when K is small. |
| **Time dynamics** | Does the distribution shift by hour/window or stay steady? | Partition/state thresholds and execution plans need ongoing monitoring. |

**Illustrative example**, all with N = 1,000,000 events:

| Distribution | Unique keys | Load on hottest key | Risk |
| --- | ---: | ---: | --- |
| Roughly uniform | 100,000 | ~10–20 events/key | Many groups, higher memory to retain keys. |
| Heavily skewed | 100,000 | 450,000 events on one key | A single partition/task can become the bottleneck. |
| Few groups | 20 | ~50,000 events/key if uniform | Aggregation is compact; key joins still need fan-out checks. |
| Nearly unique | 950,000 | Mostly 1 event/key | Large map/group state, low benefit from pre-aggregation. |

These are hypothetical numbers for illustration, not benchmarks. Two sources with equal N yet different key counts and skew can call for completely different optimization plans.

### Looking beyond Big-O

Theoretical complexity shows how an algorithm scales, yet misses key practical costs:

- `HashMap` offers expected near-O(1) lookup, yet pays node/bucket allocation, hashing, collision, GC, and cache-locality costs.
- Java's `sorted()` costs O(N log N) in general; comparator cost and object size are also significant.
- On a cluster, a `groupBy` can be dominated by **shuffle**, serialization, and key skew, even when adding numbers is trivial.
- A one-to-many join can produce **more rows than its input**. Total cost cannot be lower than generating/writing all required outputs.

Therefore, before optimizing, measure input/output row counts at **each step**, not just end-to-end runtime.

## 2. Measure the actual distribution before choosing an algorithm

An initial profiling pass should answer:

1. **N, M, row size:** record counts per source, total bytes, and mean/p95 row width.
2. **Distinct count:** distinct keys on each join side and output group count.
3. **Key frequencies:** top 10–100 hottest keys and share of records held by the top 1% of keys.
4. **Null/invalid/missing:** null keys, malformed keys, and keys missing in lookup sources.
5. **Fan-out:** how many right-side rows match each left key, especially one-to-many or many-to-many.
6. **Selectivity:** pass-through ratio after filter, row count after join, row count after aggregate.
7. **Order/partitioning:** whether sorted by key, partition size imbalance, and existing indexes/buckets.
8. **Time variance:** how these statistics shift by hour, day, season, and batch.

Example profiling record:

```text
orders_rows               = 2,000,000
customers_rows            =   180,000
distinct_order_customers  =   165,000
orders_with_null_key      =       500
orders_without_customer   =    12,000
hot_key_share             =     23.5%   (illustrative)
distinct_tiers_after_join =         4
estimated_output_rows     = 1,987,500  (if customerId is unique)
p95_row_size_bytes        =       220
```

Counts cannot be assumed accurate or consistent if sampled at different times from a mutating source. For streaming data, sample over the **same time window**, separating late events, duplicates, and filtered records.

### Distribution charts reveal what averages hide

Suppose keys average 100 events each, yet one key gets 100,000 events while most get 1–5. Averages hide the fact that a single worker can choke on that hot key. Observe:

- Percentage of data held by the top 1, top 10, or top 1% of keys.
- Histogram of events per key and frequency percentiles p50/p95/p99.
- Ratio `max_partition_rows / median_partition_rows`.
- Maximum group size after join/aggregate.
- State growth over time, not just a single snapshot.

Counting exact distinct keys on massive sources can consume too much memory; estimate cardinality via approximate distinct-count sketches, weighted sampling, or engine statistics. **Estimates** must be labeled as such and never replace exact counts in result reconciliation.

Uniform row sampling can miss rare keys or sudden bursts; inspect time-windowed samples, per-source/partition samples, and known hot keys too.

## 3. Joins: choosing a strategy by size and key relationship

Given N rows on the left and M rows on the right, main execution options include:

| Strategy | Conceptual cost | When suitable | What to verify |
| --- | --- | --- | --- |
| **Nested-loop join** | O(N × M) if scanning the entire right side per left row. | Very small datasets, complex predicates, or a right-side index cutting scan cost. | Quickly bottlenecks when N and M grow. |
| **Hash join** | Expected O(N + M + R), where R is output pairs produced. | Equi-joins where one side/index fits in memory. | Build-side memory, hash collisions, duplicate keys, fan-out. |
| **Sort-merge join** | If sorting needed: ~O(N log N + M log M + R); if pre-sorted: linear scan plus output cost. | Two large sources already sorted/readable in key order, or avoiding full hash index in RAM. | Sort/shuffle cost, duplicate key groups, many-to-many handling. |
| **Index lookup / broadcast join** | Depends on index/lookup and left row count; not automatically O(1) over DB/network. | Small dimension table, indexed lookup, or broadcastable table. | Network RTT, stale cache, API quotas, dimension versioning. |

`R` is the actual count of matched pairs emitted. If a key appears A times on the left and B times on the right, an **inner join on that key produces A × B rows**. Do not treat this as a performance bug fixable by adding threads; first confirm **join semantics are right**.

### Example of unexpected fan-out expansion

```text
orders:       customerId = C1 appears 10,000 times
customerTags: customerId = C1 appears    200 times

Inner join on customerId for C1:
10,000 × 200 = 2,000,000 output rows
```

If `customerTags` was supposed to have one row per customer, this is a **data/contract bug** to fix upstream. If one-to-many is genuinely intended, check whether you actually need every pair or just a tag list, tag count, or `EXISTS` check.

### Design rules

1. **Filter early** on rows guaranteed unnecessary downstream, while preserving null, outer-join, and filter semantics.
2. **Project only needed columns** to shrink row width, memory, and shuffles.
3. **Verify uniqueness** on the build side before constructing a single-value-per-key map.
4. If the dimension table is small and stable, consider **broadcast/hash lookup**; if too large, consider sort-merge or partitioned joins.
5. When fan-out occurs, measure **output cardinality**. Do not reflexively add `distinct()` on outputs—that can mask meaningful duplicates or trigger costly shuffles.
6. With skewed keys, assess partition skew and work redistribution before raising parallelism.

A "fast" join choice is worthless if it silently turns an inner join into a lookup that drops keys or loses valid duplicate rows.

## 4. Java 17: using a hash index to join and aggregate

The self-contained example below assumes dimension data has a **unique customer key**. Each order is joined with its customer tier, then revenue is summed by tier. For integer currency in smallest units, `long` with `Math.addExact` catches overflow; production monetary pipelines can also use `BigDecimal` with explicit scale and rounding rules.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class JoinAggregateExample {
    record Customer(String id, String tier) {}
    record Order(String id, String customerId, long amountCents) {}
    record TierTotal(String tier, long amountCents) {}
    record Result(List<TierTotal> totals, int unmatchedOrders) {}

    static Result aggregate(
            List<Order> orders, List<Customer> customers) {

        // Build index on the dimension side (unique customerId).
        Map<String, Customer> byId = new HashMap<>();
        for (Customer c : customers) {
            if (c.id() == null || c.id().isBlank()) {
                throw new IllegalArgumentException("Empty customer ID");
            }
            if (byId.putIfAbsent(c.id(), c) != null) {
                throw new IllegalArgumentException(
                        "Duplicate customer ID: " + c.id());
            }
        }

        Map<String, Long> sumByTier = new HashMap<>();
        int missing = 0;

        for (Order o : orders) {
            if (o.amountCents() < 0) {
                throw new IllegalArgumentException(
                        "Negative amount for order " + o.id());
            }
            Customer customer = byId.get(o.customerId());
            if (customer == null) {
                missing++;
                continue; // Inner join: count unmatched orders for reconciliation.
            }
            sumByTier.merge(
                    customer.tier(), o.amountCents(), Math::addExact);
        }

        List<TierTotal> totals = new ArrayList<>();
        sumByTier.forEach((tier, value) ->
                totals.add(new TierTotal(tier, value)));

        totals.sort(
                Comparator.comparingLong(TierTotal::amountCents)
                        .reversed()
                        .thenComparing(TierTotal::tier));
        return new Result(List.copyOf(totals), missing);
    }

    public static void main(String[] args) {
        List<Customer> customers = List.of(
                new Customer("C1", "VIP"),
                new Customer("C2", "REGULAR"),
                new Customer("C3", "VIP"));

        List<Order> orders = List.of(
                new Order("O1", "C1", 1500),
                new Order("O2", "C2",  400),
                new Order("O3", "C1",  500),
                new Order("O4", "C3",  700),
                new Order("O5", "UNKNOWN", 300));

        Result result = aggregate(orders, customers);
        System.out.println(result.totals());
        System.out.println("Unmatched orders: "
                + result.unmatchedOrders());
    }
}
```

Output:

```text
[TierTotal[tier=VIP, amountCents=2700], TierTotal[tier=REGULAR, amountCents=400]]
Unmatched orders: 1
```

Expected cost (assuming reasonable hash distribution) is roughly **O(M)** to build the index, **O(N)** to probe and accumulate, and **O(G log G)** to sort G output groups, where `G` is tier count. Extra memory is around O(M + G), not O(N × M). Compare this with calling `customers.stream().filter(...)` for **every** order, which risks scanning M customers N times.

**Assumptions and constraints of this example:**

- `customerId` in the dimension must be unique. Otherwise the code intentionally fails instead of silently picking the "first record."
- When `orders.customerId` has no match, the inner join skips that order **while counting it** for reconciliation; if the business requires keeping unmatched rows, implement left-join semantics accordingly.
- `tier` is assumed non-null; if null is valid input, map it to a fallback group before calling `merge`.
- `Math.addExact` throws `ArithmeticException` if a sum overflows `long`; never overflow silently.
- The code is single-threaded and does not share a mutable `HashMap` across threads. With parallel Streams, use proper concurrent collectors/combiners and verify correctness.

### When the dimension is too large

If a map holding tens of millions of objects drives heap up sharply, you can:

- Read the dimension by partition or use an optimized external index/database lookup.
- Consider sort-merge if both sources can be streamed in key order without loading everything.
- Strip unused columns and shrink key sizes in the index.
- Move to a distributed engine if data scale and SLAs demand it—while still measuring shuffle and skew.

Index construction time must be included in benchmarks if the index is built per job. If an index is reused across many batches, you can separate **preparation cost** from **lookup cost**, provided cache lifetime and dimension refresh mechanics are documented.

## 5. Pre-aggregation before joining: when does it truly cut volume?

Suppose one million transactions belong to 50,000 customers, each customer has **exactly one** `tier`, and only total revenue by tier is needed. One strategy is:

```mermaid
flowchart LR
    O[1,000,000 orders] --> A[Aggregate by customerId]
    A --> C[~50,000 customer totals]
    C --> J[Join with unique dimension]
    D[Customers] --> J
    J --> T[Aggregate by tier]
    T --> R[Revenue by tier]
```

Instead of producing one million order–customer pairs, pre-aggregation yields one total per customer, then joins ~50,000 rows. On this workload, data crossing the join boundary drops substantially.

**However, this rewrite preserves results only when all conditions hold:**

- The aggregation is associative over the relevant grouping (e.g., summing amounts) and order-independent under business rules.
- The dimension is truly one-to-one per key or follows unambiguous join semantics.
- No **per-order post-join filter** depends on fields discarded by pre-aggregation.
- Detailed `orderId` records are not needed in output, or details are stored/reconciled elsewhere.
- It is not a temporal join where a customer's tier can change over the span of individual orders.

For instance, customer C1 moved from REGULAR to VIP. If older orders must attach to the tier at **transaction time**, summing all C1 orders first and joining against current state is wrong. Perform the temporal/versioned join first, or pre-aggregate using keys that include the effective version/time slice.

### Pre-aggregation feasibility by operation type

| Operation | Can pre-aggregate per partition? | Conditions |
| --- | --- | --- |
| `sum`, `count` | Yes. | Preserve exact input rows, keys, numeric precision, and overflow rules. |
| `min`, `max` | Yes. | Consistent dataset and comparison rules. |
| `average` | Yes, by keeping **sum + count**. | Never take an unweighted average of averages. |
| Exact `distinct count` | Cannot simply sum local counts if elements repeat across partitions. | Requires distinct sets, set merging, or a specialized algorithm. |
| Approximate distinct | Yes, with mergeable sketches. | Approximate result; document error bounds and algorithm version. |
| Exact percentile/median | Cannot simply merge per-partition medians. | Requires mergeable quantile summaries or controlled approximation algorithms. |
| Global top-K | Can emit local candidates and merge using total comparator and tie-breakers. | Must rank on the right unit/metric; avoid per-partition top-K when operations are non-mergeable. |

**Floating-point warning:** summing `double` values in parallel can introduce differences due to addition order and floating-point rounding. When exact currency math is required, use integer minor units or `BigDecimal` with verified overflow/scale and rounding policies.

## 6. Optimizing `groupBy` by group count and skew

Grouping usually relies on an in-memory `Map<Key, Accumulator>` or partitioned distributed aggregation. Costs differ sharply with distinct key count and frequency skew.

### Few groups

If 10 million transactions belong to just four regions, each region needs only one accumulator, keeping the map tiny. For simple sums, use a `for` loop or `Collectors.groupingBy(..., summingLong(...))`; never materialize a `List` of all transactions per region when only the total is needed.

```java
Map<String, Long> amountByRegion = orders.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                Order::region,
                java.util.stream.Collectors.summingLong(
                        Order::amountCents)));
```

This snippet is **illustrative** for an application `Order` type exposing `region()` and `amountCents()` (distinct from the `Order` record in Section 4). If overflow detection is required rather than `summingLong`'s default `long` wraparound, use a checked addition like `Math.addExact` in an explicit collector/accumulator.

### Very many groups

When nearly every row has its own key, storing a map entry per record can consume far more memory than expected. In that case:

- Estimate key cardinality and accumulator footprint before loading everything.
- Consider partitioned execution, sorting by key followed by streaming aggregation, or external merge/spill to disk.
- Avoid materializing `groupingBy(key)` into `Map<Key, List<Row>>` when only count/sum is needed; each list pins rows and fuels GC pressure.
- Monitor throughput, heap, allocation rate, GC pauses, and spilled bytes.

### Hot keys

If 60% of events belong to one key, the accumulator for that key does not necessarily use huge RAM; the bottleneck is usually **all records funneling through one logical partition/task or single state-update path**. Especially on clusters, hash partitioning by key sends every record for that key to a single partition.

One conditional technique is **key salting and two-stage aggregation**:

```mermaid
flowchart LR
    I[Event key=HOT] --> S[Distribute across controlled salts]
    S --> P1[Subtotal HOT#0]
    S --> P2[Subtotal HOT#1]
    S --> P3[Subtotal HOT#2]
    P1 --> M[Merge subtotals for HOT]
    P2 --> M
    P3 --> M
    M --> O[Exact total for HOT]
```

This technique works for mergeable operations like `sum/count/min/max`. Ensure every event enters **exactly one** salt branch, the final stage merges all salts, and event-time/window/checkpoint semantics stay intact.

**Never salt join keys blindly:** in normal joins, salting one side without handling the other drops matches. For hot one-to-many joins, you may need to replicate the small dimension side, route hot keys separately, and validate both correctness and cost.

## 7. Sorting and top-K: do you really need a full sort?

Suppose `groupBy` leaves G = 3,000,000 groups, yet the UI displays only the **top 10 revenue groups**. Sorting all G groups typically costs O(G log G), whereas a heap keeping the **K best items** costs O(G log K) with O(K) ranking memory (excluding input data or the aggregation map).

| Need | Suitable approach | Conceptual cost |
| --- | --- | --- |
| Output every group sorted by descending revenue | Full sort with consistent comparator. | O(G log G). |
| Pick top 10 out of huge G | Min-heap/priority queue ordered "worst on top." | O(G log K), O(K) memory. |
| Input already sorted by grouping key | Streaming aggregation across consecutive groups. | O(N) scan with current-group state, if order holds. |
| Need only median/percentiles | Selection or sketch algorithms matching SLA/error bounds. | No full sort needed. |
| Must sort data larger than RAM | External sort / distributed sort. | Disk I/O and shuffle dominate cost. |

### Comparators must break ties deterministically

If two groups share the same total, define a tie-breaker: e.g., descending total followed by ascending group name. Otherwise, boundary items in top-K can shift with `HashMap` order, thread counts, or partitions, causing flaky tests.

```java
record GroupTotal(String group, long totalCents) {}

Comparator<GroupTotal> bestFirst =
        Comparator.comparingLong(GroupTotal::totalCents)
                .reversed()
                .thenComparing(GroupTotal::group);
```

### Java code: top-K via `PriorityQueue`

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class TopKExample {
    record GroupTotal(String group, long totalCents) {}

    static List<GroupTotal> topK(List<GroupTotal> items, int k) {
        if (k < 0) {
            throw new IllegalArgumentException("k must be >= 0");
        }
        if (k == 0) {
            return List.of();
        }

        Comparator<GroupTotal> bestFirst =
                Comparator.comparingLong(GroupTotal::totalCents)
                        .reversed()
                        .thenComparing(GroupTotal::group);

        // Reversed comparator keeps the worst retained element at the heap head.
        PriorityQueue<GroupTotal> heap =
                new PriorityQueue<>(bestFirst.reversed());

        for (GroupTotal candidate : items) {
            if (heap.size() < k) {
                heap.add(candidate);
            } else if (bestFirst.compare(candidate, heap.peek()) < 0) {
                // Candidate beats the worst item currently kept.
                heap.poll();
                heap.add(candidate);
            }
        }

        ArrayList<GroupTotal> result = new ArrayList<>(heap);
        result.sort(bestFirst);
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        var groups = List.of(
                new GroupTotal("A", 200),
                new GroupTotal("B", 500),
                new GroupTotal("C", 500),
                new GroupTotal("D", 100));

        System.out.println(topK(groups, 2));
        // [GroupTotal[group=B, totalCents=500],
        //  GroupTotal[group=C, totalCents=500]]
    }
}
```

This function assumes the input list contains one entry per **already aggregated group**. If the same group appears multiple times, merge totals before ranking; feeding unmerged subtotals directly into top-K gives wrong results.

If input is pre-sorted by group key, a **streaming reduce** can sum per group holding only the current group's accumulator. Yet if ranking must be ordered by **total value**, key order on input does not eliminate the final ranking step.

### Notes on sorting in the Java Stream API

- `sorted(comparator)` is generally a **stateful operation**: it must observe all relevant elements before emitting sorted results.
- `stream.sorted().limit(k)` expresses intent cleanly, yet do not assume the engine turns it into an O(N log K) heap algorithm. Measure actual execution.
- `parallelStream()` does not automatically speed up sorting; split/merge overhead and memory cost can outweigh benefits.
- `HashMap` does not guarantee iteration order; when deterministic output is required, always specify a comparator/tie-breaker or an ordered structure.

## 8. Joins and sorting in streaming: state, windows, and late events

In finite batches, you can read both sources completely before finalizing outputs. In unbounded streaming, holding all history for global joins or global sorts is infeasible without processing bounds.

A streaming pipeline typically flows as:

```mermaid
flowchart LR
    A[(Continuous events)] --> F[Validate / Filter]
    F --> K[Partition by key]
    K --> W[Event-time window]
    W --> G[Aggregate state]
    G --> T[Windowed Top-K]
    T --> O[(Output / materialized view)]
    WM[Watermark] -. time bound .-> W
    CP[Checkpoint] -. recovery .-> G
```

Key design decisions:

- **Windowing:** 5-minute tumbling, 30-minute sliding, or session windows. State keys must include both key and window identifier.
- **Watermarks and allowed lateness:** dictate when windows emit intermediate/final results and purge state. Late events may revise top-K if policy allows.
- **State TTL:** must align with late-arrival expectations and state retention needs; too short drops needed join partners, too long bloats state.
- **Stream–stream joins:** require time/key join bounds and state eviction policies. Joining two unbounded streams without bounds grows state infinitely.
- **Continuous top-K:** instead of "sorting the whole stream," maintain rankings within a bounded window or state table supporting retractions/updates when old ranks change.
- **Backpressure:** slow sinks inflate backlog and latency; optimizing join CPU does not help if output is throttled.

A late record can alter a group's sum and **flip the top-K ranking**. If rankings were already pushed to clients, define correction/upsert/retraction semantics rather than emitting a new row while leaving stale rows intact.

Do not try to reuse a plain `PriorityQueue` as in Section 7 to replace stateful ranking in all streaming engines: heaps fit bounded finite inputs, whereas continuous time-based updates/deletes demand dedicated state structures and changelog mechanics.

## 9. Scaling to Spark/Flink: distribution drives shuffle costs

Both Apache Spark and Apache Flink execute joins, group-bys, and aggregations across clusters. When data is partitioned by key, rows sharing a key typically move to the same logical partition; when keys are heavily skewed, a few tasks run far longer than others.

### Signs of skewed partitions

Example across 100 partitions after a shuffle:

```text
Median partition:  2.5 million rows
P95 partition:     3.3 million rows
Max partition:    48.0 million rows
Hot key share:      19%
```

When most tasks finish while a few linger, check partition sizes and hot keys before adding executors. Raising parallelism cannot split a single key mapped to one partition; you may need to change join strategy or pre-aggregate.

### Engine-level optimization directions

| Issue | Spark (conceptual) | Flink (conceptual) |
| --- | --- | --- |
| Very small dimension table | Consider broadcast join; check build/replication cost and Spark SQL planner strategy. | Consider broadcast state or lookup/temporal join depending on semantics and API. |
| Joining two large tables | Inspect physical plan, partitioning/shuffle, sort-merge/hash join, statistics, and adaptive execution. | Inspect source partitioning, network exchanges, operator parallelism, and supported Table/SQL joins. |
| Hot-key skew | Check Spark version skew handling, switch join strategy, or apply salting/pre-agg with proven correctness. | Monitor backpressure/busy ratio and per-partition state; apply split-load/pre-agg per case. |
| High-key-count aggregation | Prefer partial aggregation before shuffle when valid; watch group count and memory/spill. | Use local/global aggregation if planner supports it; assess state size and parallelism. |
| Global ordering | Global sort causes heavy shuffle; for `LIMIT K`, inspect top-K physical plan. | Check execution plan and sort/top-N limits in bounded vs. unbounded mode. |
| Stateful streaming | Measure state store, micro-batch duration, input lag, and watermarks. | Measure keyed state, checkpoints, watermarks, backpressure, and recovery time. |

This table offers architectural guidance rather than promising every version or connector supports every optimization. With distributed engines, inspect the **actual execution plan** and live job metrics; never assume from SQL/API syntax alone that the planner picked an optimal join or top-K.

### Key partitioning may differ from output file partitioning

Data hash-partitioned by `customerId` for a join is unlikely to match partitioning by `businessDate` for Parquet output. Account for repartitioning costs at each stage. Forcing one partition scheme across every stage can trigger extra shuffles or produce many small files.

## 10. Verifying correctness after changing execution plans

Pipeline optimization is not solely about latency. Every strategy shift must uphold the result contract.

| Optimization change | Risk of silent error | Mandatory test cases |
| --- | --- | --- |
| `Map` replacing dimension scan | Duplicate keys overwritten; null/unmatched keys silently dropped. | Duplicate keys, missing keys, inner/left semantics. |
| Pushing filter before join | On outer joins, alters row counts or null semantics. | Unmatched keys and filters on nullable side. |
| Pre-aggregation before join | Loses order-level granularity, ignores time-varying dimensions or fan-out. | Temporal joins, one-to-many, per-row predicates. |
| Salting hot keys | Duplicate or dropped records during salt split and merge. | Post-merge sum = pre-merge sum, exact per-key event counts. |
| Top-K heap replacing full sort | Altered tie-breaking, wrong boundary items. | K=0, K>N, tied totals, negative values, reversed inputs. |
| Parallel aggregation | Changed floating-point addition order, race conditions, non-associative combiners. | Outputs reconciled within stated precision tolerance. |
| Changing state/window strategy | Late events/TTL drop updates; incompatible checkpoints. | Out-of-order, late arrivals, restarts, output reconciliation. |

### A small, intentional reference dataset

Include a fixture containing:

- One customer with multiple orders and two customers sharing a tier.
- A duplicate dimension key to ensure violations are caught.
- An order with an unmatched key, an order with `amount = 0`, and a negative amount per policy.
- Two groups with identical totals to verify tie-breaking.
- A hot key accounting for most simulated traffic.
- A record right on a window boundary and a late-arriving record.
- A replayed order to check idempotency if checkpoints/retries exist.

At large scale, reconcile **counts, sums, distinct counts, and well-defined hashes/checksums** before and after optimizing; note that ad-hoc checksums do not prove every invariant, and sums alone miss offsetting swaps or duplicate-plus-drop errors.

## 11. Realistic benchmarking: right volume and full cost scope

A result claiming "HashMap is 8x faster than Stream" means little if the benchmark mismatches production workloads. Measure on at least two layers:

1. **Microbenchmark:** isolates lookup, collector, comparator, or heap cost. On the JVM, prefer JMH with warm-up, forks, and `Blackhole` consumption; avoid taking a single `System.nanoTime()` loop as proof.
2. **End-to-end benchmark:** measures source read → filter → join → aggregate → sort/top-K → sink write under shared datasets, SLAs, and resource limits.

### Load matrix to cover

| Test axis | Illustrative values | Purpose |
| --- | --- | --- |
| Dataset size | 10,000 / 1,000,000 / 50,000,000 rows | Observe scaling behavior. |
| Group cardinality | 10 / 100,000 / ~N | Compare map, state, and sort costs. |
| Skew | Uniform / 10% / 50% / 90% on hot key | Expose partition bottlenecks. |
| Dimension size | 100 / 100,000 / 10,000,000 rows | Evaluate build-side and memory pressure. |
| Join fan-out | 1:1 / 1:N / N:M | Catch output explosion and semantic bugs. |
| Pre-sortedness | By key / random | Validate sort-merge and streaming aggregate gains. |
| Output scope | Full / top 10 / top 1,000 | Compare full sort vs. heap. |
| Row width | Narrow / large JSON or payloads | Measure allocations and network/shuffle. |

Metrics to record:

- Wall-clock duration, throughput, and p95/p99 if tasks repeat or carry per-event SLAs.
- CPU usage, peak heap, allocation rate, GC pauses, and disk spills.
- Shuffle volume, bytes read/written, partition counts, and task duration skew.
- Input/output counts, filtered/unmatched rows, group counts, and reconciliation results.
- Index build and data preparation costs when part of the real job.
- Run-to-run variance; avoid relying on a single run.

**Fair comparisons:** identical hardware, threads, data, cache warmth, and output semantics. If a `HashMap` test excludes index build time while the alternative builds from scratch every run, the comparison is skewed. If two variants output different row counts, fix correctness first before comparing speed.

## 12. Optimization workflow applicable to pipelines

```mermaid
flowchart TD
    A[Define SLA and exact output] --> B[Profile distribution: N, distinct, skew, fan-out]
    B --> C[Measure per-stage baseline]
    C --> D{Main bottleneck?}
    D -->|Join| J[Check key uniqueness, build side, filters, strategy]
    D -->|Aggregate| G[Shrink row width, partial agg, cardinality, hot keys]
    D -->|Sort| S[Top-K, existing order, spill]
    J --> T[Make one controlled change]
    G --> T
    S --> T
    T --> Q[Verify data and edge-case tests]
    Q --> M[Benchmark identical workload]
    M --> X{Meets SLA and correctness?}
    X -->|No| B
    X -->|Yes| Y[Deploy, monitor drift, and tune]
```

A practical workflow:

1. Define the **business output**: join type, expected row behavior, currency unit, null rules, and output ordering.
2. Measure a baseline on representative datasets including peak spikes, logging row counts across stages.
3. Profile key distributions and fan-out to distinguish CPU, memory, network, I/O, or skew issues.
4. Pick one targeted change: hash lookup, swapped build side, early filter, pre-aggregation, top-K, repartitioning, or salting.
5. Run correctness tests covering duplicate keys, missing keys, one-to-many, ties, and late events.
6. Re-measure end-to-end with identical resources, including preparation and write costs.
7. Monitor production drift; if distributions shift daily or by campaign, yesterday's optimal plan may stop fitting.

Do not start by adding threads or heap before checking whether one hot key, a join fan-out, or a full sort drives the cost.

## 13. Applied scenarios

**Scenario A.** A batch has 5 million orders and 5,000 customers, each with a unique customer ID. Current code scans the entire customer list for every order. What should replace it?

**Solution guide:** Build a hash index on the customer side for expected O(1) lookup per order; measure index build cost, handle unmatched keys, and reconcile order count and total revenue post-join.

**Scenario B.** A 1-million-order table joins a tag table with 200 rows for a single customer; output expands tenfold. Should we just increase parallelism?

**Solution guide:** First verify whether fan-out is valid business logic or a non-unique key bug. If you only need "customer has tag X," switch to an existence check/semijoin. If every pair is genuinely required, account for output volume and cost before tuning partitioning.

**Scenario C.** After `groupBy`, there are 4 million groups, yet the UI needs only the top 20. What should be done?

**Solution guide:** Retain the top 20 via a heap with an explicit comparator and tie-breaker, costing O(G log 20) for selection—while still accurately computing each group's sum beforehand.

**Scenario D.** Forty percent of Kafka events carry one `productId`. Increasing partitions from 16 to 128 leaves one task still slow. Why?

**Solution guide:** Events sharing the same key still route to one logical partition. Check skew, partial aggregation feasibility, two-stage key salting if the operation allows, and state/checkpoint costs.

**Scenario E.** A team pre-aggregates order totals by `customerId` and then joins a slow-changing `tier` history table. Tier totals end up wrong despite faster execution.

**Solution guide:** This is a versioned/temporal join: a customer's orders can span multiple tiers by `eventTime`. Preserve time context during the join or adjust pre-aggregation granularity to include effective tier versions.

**Scenario F.** Two programs summing revenue with `double` on `parallelStream` differ by a few parts per million. Is that definitely a race condition?

**Solution guide:** Not necessarily. Floating-point addition is not strictly associative and changes order under parallel execution; check collector thread safety and switch to exact monetary types if required.

## 14. Optimization decision checklist

- Have N, M, distinct keys, hot-key share, fan-out, and row width been measured on peak-season data?
- Does the join require inner, left, semijoin, or temporal semantics? Are uniqueness and null rules confirmed?
- Can filters or column projections run **before** shuffle/join without altering results?
- Is pre-aggregation before join valid? Does the operation merge cleanly and retain needed keys/time bounds?
- Do you actually need all rows per group or only counts/sums?
- Is a full sort required or only top-K? Are tie-breakers defined?
- Does a hot key stall a single partition? Is there a mathematically sound load-splitting plan?
- For streaming, are windows, watermarks, TTL, late data, and top-K updates clearly defined?
- Have memory/GC/shuffle/spill, index build cost, and end-to-end duration been measured?
- Have record counts and business outputs been reconciled before/after optimization, with ongoing drift monitoring?

**Key takeaway:** Optimizing `join`, `aggregate`, and `sort` starts with the **actual shape of the data**. Hash joins shine when the build side fits in memory and keys cooperate; sort-merge excels when both sources are large or pre-sorted; pre-aggregation is valid only when semantics hold; top-K avoids full-sort cost when only a small slice is needed. In DATA_PROCESSING, combine cardinality, skew, fan-out, and streaming-state analysis with real benchmarks and correctness checks to accelerate pipelines without corrupting data.
