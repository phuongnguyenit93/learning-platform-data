# Choosing Nested-Loop, Hash, or Sort-Merge Join Algorithms

In a data processing pipeline, a **join** combines records from two sources under defined conditions. For example, sales events only carry `productId`; to analyze revenue by category, we must join events with a product table carrying `categoryCode`. The same business join can be implemented using different physical algorithms: **nested-loop join**, **hash join**, or **sort-merge join**. Choosing the wrong algorithm can turn a simple join into a CPU, memory, disk, or network bottleneck.

This lesson belongs to the **Joining and Enrichment** chapter of the **DATA_PROCESSING** module. Concepts are placed in the context of the full pipeline: reading, normalizing, and filtering data; transforming and matching keys; joining; grouping and aggregating with Java Collections/Stream API; while examining batch, streaming, distributed processing, state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Define **join semantics** (inner, left outer, one-to-one, one-to-many, many-to-many) before selecting an execution algorithm.
2. Explain how nested-loop, hash, and sort-merge joins work, including requirements for keys, ordering, and memory.
3. Compare computational cost in terms of both input sizes and **actual output row count**.
4. Use Java Collections and the Stream API to implement all three join approaches on the same dataset and verify equivalent outputs.
5. Choose strategies suited for small reference tables, large tables, pre-sorted data, inequality predicates, and skewed key distributions.
6. Recognize differences among batch, streaming, and distributed joins, particularly regarding state management, watermarks, skew, and failures.
7. Reconcile record counts, key correctness, join outputs, and downstream aggregations.

## 2. Understand Join Requirements Before Optimizing

Suppose we have two input sets:

**Sales events (left side):**

| `eventId` | `productId` | `quantity` |
|---|---|---:|
| E-01 | P-1 | 1 |
| E-02 | P-1 | 2 |
| E-03 | P-2 | 1 |
| E-04 | P-X | 1 |

**Product catalog data (right side):**

| `productId` | `categoryCode` |
|---|---|
| P-1 | PHONE |
| P-1 | ACCESSORY |
| P-2 | LAPTOP |

Performing an `INNER JOIN` on `productId` yields:

| `eventId` | `productId` | `categoryCode` |
|---|---|---|
| E-01 | P-1 | PHONE |
| E-01 | P-1 | ACCESSORY |
| E-02 | P-1 | PHONE |
| E-02 | P-1 | ACCESSORY |
| E-03 | P-2 | LAPTOP |

**There are five rows**, even though the left side has four: each P-1 record matches **two** right-side rows. E-04 has no P-X in the product table so it does not appear in `INNER JOIN`. With `LEFT JOIN`, E-04 remains as one row, with absent right-side fields (typically `NULL` in SQL).

> Do not treat a reference table containing two P-1 rows lightly. If business rules require **each product to have exactly one category**, this is a data quality issue to fix before joining. All three algorithms will produce the same **business-incorrect** result if mapping data is duplicated.

### 2.1. Calculating Result Row Count

For an equi-join (joining on key equality), let `L_k` be the number of left rows with key `k`, and `R_k` be the number of right rows with key `k`. Over valid keys:

```text
INNER JOIN row count = sum over all keys k of (L_k × R_k)
```

In the example, `L_P-1 = 2`, `R_P-1 = 2`; `L_P-2 = 1`, `R_P-2 = 1`; `L_P-X = 1`, `R_P-X = 0`:

```text
2 × 2 + 1 × 1 + 1 × 0 = 5 rows
```

If a key appears 100,000 times on both sides, that key alone can emit **10,000,000,000 matching pairs**. No exact join algorithm can emit that full result with less work than the output size. This is **join fanout**, which must be checked before rushing to swap algorithms.

### 2.2. Join Forms and Conditions

| Form | Semantics | Impact on algorithm choice |
|---|---|---|
| Inner join | Keep only pairs satisfying the condition | All three algorithms apply to equi-joins |
| Left outer join | Keep all left rows; missing right yields empty values | Must track unmatched left records |
| Semi join | Keep left row if at least one match exists; no multiplication by right count | Can use membership lookup or existence check |
| Anti join | Keep left rows with no match | Can use a hash set or existence check |
| Equi-join | Key equality condition, e.g., `a.productId = b.productId` | Well suited for hash join and sort-merge join |
| Range / non-equi join | e.g., `a.amount BETWEEN b.min AND b.max` | Nested loop is flexible; merge/range joins need specialized algorithms depending on predicate |
| Temporal/as-of join | Match reference record effective at event time | Requires key **and** effective interval, not just a current-ID lookup |

**Semantics** must be preserved when switching algorithms. Changing `INNER JOIN` to `LEFT JOIN` or changing many-to-many to a one-to-one lookup is not pure optimization—it alters the result.

## 3. Algorithm 1: Nested-Loop Join

Nested-loop join inspects each left record in turn and checks right records for matches:

```text
for each leftRow in LEFT:
    for each rightRow in RIGHT:
        if match(leftRow, rightRow):
            emit(leftRow, rightRow)
```

If left has `N` rows, right has `M` rows, and output has `K` rows, a naive nested loop typically takes `O(N × M + K)` work and only `O(1)` auxiliary memory for the join step, **excluding** input or output storage. Swapping the two sides does not change `N × M` if both sides are scanned in full.

### When to Use It?

- Both sides are **very small** (e.g., lists of a few dozen rows), making hash-table or sort overhead negligible.
- The join condition **is not pure key equality**, such as complex time-interval relationships or predicates lacking an index/hash strategy.
- The right side has an **index** supporting key queries: an **indexed nested-loop join** performs index lookups instead of scanning all M rows; cost then depends on lookup count, selectivity, caching, and index structure rather than defaulting to `O(N × M)`.
- One side has very few rows after early filtering and the other supports efficient searching.

### Limitations

If `N = 1,000,000` and `M = 100,000`, a naive nested scan checks roughly **100 billion pairs** before even accounting for output emission. At scale, this is rarely viable when an equi-join can use hashing or sorting.

Nested loops also do not mitigate hot-key load: even without a hash table, emitting millions of matching pairs still takes time.

## 4. Algorithm 2: Hash Join

A hash join typically has two phases:

1. **Build:** read one side (usually the smaller one) and construct `HashMap<JoinKey, List<Row>>`.
2. **Probe:** scan the other side, fetch the list of rows by key, and emit all matching pairs.

```text
RIGHT:
  P-1 -> [PHONE, ACCESSORY]
  P-2 -> [LAPTOP]

LEFT E-01 / P-1 --> lookup P-1 --> 2 pairs
LEFT E-03 / P-2 --> lookup P-2 --> 1 pair
LEFT E-04 / P-X --> lookup P-X --> 0 pairs
```

With a well-distributed hash function and consistent `equals/hashCode` rules on keys, expected time complexity is `O(N + M + K)` for equi-joins, with build memory around `O(M)` if building on the right side. Constant factors, hash collisions, record sizes, GC, and the cost of emitting `K` rows still matter greatly.

**Do not store `Map<Key, Row>` with overwriting `put()`** when the right side can have multiple rows per key. That silently drops matches in many-to-many joins. Use `Map<Key, List<Row>>` or an appropriate multimap structure.

### When to Use It?

- The join condition is **key equality** and inputs are not suitably pre-sorted.
- The build side fits in memory, or the engine supports **partitioned/grace hash join** with disk spilling when data exceeds RAM.
- A small lookup table can be **broadcast** to multiple workers so each joins locally against its partition of events.
- Many key lookups are needed, amortizing hash-index construction across probes.

### Limitations

- Memory must be allocated for the hash table; an oversized build side can spill, thrash, or throw out-of-memory errors if unbounded.
- Hash joins do not produce **key-ordered output**; if business requirements need sorting, a separate `sort` step is needed.
- Keys with many duplicate records create large buckets, especially **hot keys**. Choosing a good hash function does not split a single key processed under the same key hash.
- Hashing only narrows down **candidates**; output must still satisfy the complete match predicate, especially for composite keys, nulls, or extra filters.

## 5. Algorithm 3: Sort-Merge Join

Sort-merge join first ensures both inputs are sorted by the **same join key and same comparator**. It then advances two pointers in tandem:

```text
Sorted LEFT:  [P-1/E-01, P-1/E-02, P-2/E-03, P-X/E-04]
Sorted RIGHT: [P-1/PHONE, P-1/ACCESSORY, P-2/LAPTOP]

i on LEFT, j on RIGHT
- If leftKey < rightKey: advance i
- If leftKey > rightKey: advance j
- If equal: identify the full same-key group on both sides,
  emit the Cartesian product of the two groups, then advance past both groups
```

If **unsorted**, in-memory sorting typically costs `O(N log N + M log M)`, followed by merging in `O(N + M + K)`. If **both sides are already suitably sorted**, the merge phase runs linearly in input size plus output size: `O(N + M + K)`.

When data exceeds RAM, engines can use **external sort**, writing sorted runs to disk and merging them; disk I/O and spill costs must be factored in rather than looking solely at CPU complexity.

### Duplicate Keys Must Be Handled Properly

If left has 2 rows for P-1 and right has 2 rows for P-1, the merge must emit **4 pairs** for P-1. A naive implementation that matches one pair and advances both pointers will **drop results**. A correct merge join must buffer or rewind the duplicate-key group on at least one side, depending on engine strategy.

### When to Use It?

- Both sources are **already sorted by the join key**, e.g., from an earlier sort/range-partition step or storage order guarantees.
- Joining large datasets where sort/external merge is preferable to holding the entire build side in RAM.
- Downstream operations can exploit key ordering, **provided** the framework preserves that order and the execution plan actually uses it.
- The engine supports merge join for certain range predicates; this is engine-specific, so never assume all non-equi joins run as merge joins.

**Important:** two datasets "each sorted locally per partition" does not automatically mean **globally compatible ordering** for a single merge join. Distributed systems require matching key/range partitioning, shuffling, or per-partition merges across aligned pairs.

## 6. Comparison Table of the Three Algorithms

Let `N` be left rows, `M` be right rows, and `K` be result rows. The table describes **basic implementations**, not a substitute for an engine's cost model:

| Criterion | Nested-loop | Hash join | Sort-merge |
|---|---|---|---|
| Idea | Test record pairs | Build hash table and probe | Sort by key and scan synchronously |
| Suitable predicates | Any testable predicate; good for small data or indexed lookups | Primarily equi-joins | Typically equi-joins; range variants are engine-dependent |
| Reference time | `O(N×M + K)` for naive scan | Expected `O(N+M+K)` | Sort `O(NlogN+MlogM)`, merge `O(N+M+K)` |
| Auxiliary memory | Small when streaming directly | Build side; can be large | Depends on sort/spill and duplicate-key group sizes |
| Needs sorted input? | No | No | Yes, or must sort first |
| Duplicate right keys | Emits all pairs if loops are correct | Must store multiple records per key | Must process entire duplicate-key group |
| Output ordering | Do not rely on it without a contract | No business ordering guaranteed | Can follow key order in a specific merge plan, though `ORDER BY` is still needed when required |
| Major risk | `N×M` too large | RAM and hot-key buckets | Sort/spill, large key groups |
| Typical scenario | Small tables, special predicates, indexed lookup | Equi-join with build side fitting in memory | Large pre-sorted sources or cost-effective sorting |

**No single algorithm is always best.** Cost models must weigh **post-filter row counts**, **distinct key counts**, **hot-key skew**, **row byte size**, **selectivity**, **K**, existing ordering, RAM/disk/network resources, and join type.

## 7. Java 17: Three Join Approaches on the Same Dataset

The following example demonstrates a **many-to-many inner equi-join** on the dataset from Section 2. All three methods return a list of matched pairs; since traversal orders can differ, the verification code compares the **result multiset** (each pair and its occurrence count), without requiring identical row ordering.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.function.Function;

public class JoinAlgorithmsDemo {
    record Sale(String eventId, String productId, long quantity) {}
    record Product(String productId, String categoryCode) {}
    record Match(Sale sale, Product product) {}

    // INNER JOIN with key-equality predicate, skipping null keys like SQL '='.
    static List<Match> nestedLoop(
            List<Sale> left, List<Product> right) {
        List<Match> out = new ArrayList<>();
        for (Sale sale : left) {
            if (sale.productId() == null) continue;
            for (Product product : right) {
                if (product.productId() != null
                        && sale.productId().equals(product.productId())) {
                    out.add(new Match(sale, product));
                }
            }
        }
        return out;
    }

    static List<Match> hashJoin(
            List<Sale> left, List<Product> right) {
        Map<String, List<Product>> index = new HashMap<>();
        for (Product product : right) {
            if (product.productId() == null) continue;
            index.computeIfAbsent(
                    product.productId(), key -> new ArrayList<>()
            ).add(product);
        }

        List<Match> out = new ArrayList<>();
        for (Sale sale : left) {
            if (sale.productId() == null) continue;
            for (Product product : index.getOrDefault(
                    sale.productId(), List.of())) {
                out.add(new Match(sale, product));
            }
        }
        return out;
    }

    static List<Match> sortMerge(
            List<Sale> left, List<Product> right) {
        List<Sale> sortedLeft = left.stream()
                .filter(s -> s.productId() != null)
                .sorted(Comparator.comparing(Sale::productId))
                .toList();
        List<Product> sortedRight = right.stream()
                .filter(p -> p.productId() != null)
                .sorted(Comparator.comparing(Product::productId))
                .toList();

        List<Match> out = new ArrayList<>();
        int i = 0;
        int j = 0;
        while (i < sortedLeft.size() && j < sortedRight.size()) {
            String leftKey = sortedLeft.get(i).productId();
            String rightKey = sortedRight.get(j).productId();
            int cmp = leftKey.compareTo(rightKey);

            if (cmp < 0) {
                i++;
            } else if (cmp > 0) {
                j++;
            } else {
                // Identify the full duplicate-key group on each side.
                int endI = i;
                while (endI < sortedLeft.size()
                        && sortedLeft.get(endI).productId()
                                .equals(leftKey)) {
                    endI++;
                }
                int endJ = j;
                while (endJ < sortedRight.size()
                        && sortedRight.get(endJ).productId()
                                .equals(rightKey)) {
                    endJ++;
                }

                // Many-to-many equi-join: emit all pairs across both groups.
                for (int a = i; a < endI; a++) {
                    for (int b = j; b < endJ; b++) {
                        out.add(new Match(
                                sortedLeft.get(a), sortedRight.get(b)));
                    }
                }
                i = endI;
                j = endJ;
            }
        }
        return out;
    }

    static Map<Match, Long> asMultiset(List<Match> matches) {
        return matches.stream().collect(Collectors.groupingBy(
                Function.identity(), Collectors.counting()));
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
                new Sale("E-01", "P-1", 1),
                new Sale("E-02", "P-1", 2),
                new Sale("E-03", "P-2", 1),
                new Sale("E-04", "P-X", 1)
        );
        List<Product> products = List.of(
                new Product("P-1", "PHONE"),
                new Product("P-1", "ACCESSORY"),
                new Product("P-2", "LAPTOP")
        );

        List<Match> loop = nestedLoop(sales, products);
        List<Match> hash = hashJoin(sales, products);
        List<Match> merge = sortMerge(sales, products);

        if (!asMultiset(loop).equals(asMultiset(hash))
                || !asMultiset(hash).equals(asMultiset(merge))) {
            throw new AssertionError("Three algorithms produced different results");
        }

        System.out.println("left=" + sales.size());   // 4
        System.out.println("right=" + products.size()); // 3
        System.out.println("matches=" + loop.size());  // 5
        System.out.println("sameMultiset=true");
    }
}
```

Expected output:

```text
left=4
right=3
matches=5
sameMultiset=true
```

The example simplifies several concerns to focus on the algorithms:

- Data is already in `List`s, and methods allocate `List<Match>`, holding **all K result pairs** in memory. In large pipelines, stream matched pairs to a consumer/sink in batches or via an iterator API instead of materializing huge lists.
- `sortMerge` creates sorted copies of both lists, using `O(N + M)` extra memory in the example. A merge join over pre-sorted sources or external sort has different memory/I/O profiles.
- `hashJoin` uses the right side as the build side because the example assumes the right side is smaller; in practice, choose the build side based on **post-filter byte size and row count**, outer join type, and engine constraints.
- `null` keys do not match `null` keys, simulating SQL `=` equi-join behavior. Other engines or APIs may offer null-safe comparisons with different semantics.
- `Match` is a `record`; `groupingBy(identity(), counting())` compares **both record pairs and their multiplicity**, not merely total counts.

### 7.1. Why Not Use `Map<String, Product>`?

Suppose we wrote:

```java
Map<String, Product> index = new HashMap<>();
for (Product product : products) {
    index.put(product.productId(), product);
}
```

Upon seeing the second P-1, `put` overwrites the first P-1. Both P-1 events then join with only one product row each, violating the **many-to-many** semantics of the data. If the business promises the product table has **one** row per `productId`, **verify uniqueness** before using `Map<String, Product>`. Never "fix" duplicate data by accidentally dropping matches.

### 7.2. Stream API Support for Indexing

A cleaner way to build the hash index with the Stream API:

```java
Map<String, List<Product>> index = products.stream()
        .filter(p -> p.productId() != null)
        .collect(Collectors.groupingBy(Product::productId));
```

`Collectors.groupingBy` builds groups by key, ideal for constructing a lookup index when the build side is small. However, if you only need `EXISTS`/semi-join, build a `Set<String>` instead of storing full lists; if you need a single unique row per key, enforce uniqueness or apply an explicit selection policy.

`parallelStream()` does not automatically create a distributed join or make an arbitrary mutable `HashMap` thread-safe when updated concurrently. Parallel optimization requires examining collector characteristics, shared state, synchronization overhead, partitioning, and output row counts.

## 8. Algorithm Selection Workflow

```mermaid
flowchart TD
    A[Understand join semantics and conditions] --> B{Primarily equi-join?}
    B -->|No| C[Evaluate indexed nested-loop or specialized range algorithm]
    B -->|Yes| D{Is one side small after filtering and fits in RAM?}
    D -->|Yes| E[Evaluate build/hash or broadcast hash join]
    D -->|No| F{Are both sides already sorted by same key?}
    F -->|Yes| G[Evaluate sort-merge join]
    F -->|No| H[Compare costs of repartition hash, spill, and external sort + merge]
    C --> I[Estimate fanout, skew, network, and correctness]
    E --> I
    G --> I
    H --> I
    I --> J[Benchmark, inspect execution plan, verify results]
```

Follow these steps in order:

1. **Define business output:** join conditions, inner/outer/semi/anti type, key uniqueness, and `null` behavior.
2. **Normalize keys before joining:** unify data types, catalog codes, time formats, and source/tenant scopes; avoid lossy transforms like stripping leading zeros when `"01"` differs from `"1"`.
3. **Filter early when valid:** compute `N` and `M` after pushdown-eligible filters; 100 million raw rows might drop to a few thousand after filtering.
4. **Measure sizes and distributions:** row counts, bytes, key cardinality, top hot keys, missing-key rates, duplicate rates on both sides, and estimated `K`.
5. **Inspect execution infrastructure:** existing sort orders/indexes, RAM/spill limits, worker count, network cost, and broadcast feasibility.
6. **Test on representative data**, inspect the engine's execution plan, measure time/shuffled bytes/state/GC, and reconcile results.

**Illustrative guidelines:**

| Scenario | Algorithm/strategy to consider | Rationale |
|---|---|---|
| 100 left rows, 10 right rows; custom predicate | Nested-loop | Scan cost is tiny and code stays simple |
| 1 million events, 10k products, small mapping fits RAM | Hash join, possibly broadcast | Build once and probe many times |
| Two very large datasets already sorted by key | Sort-merge | Synchronous scan avoids huge in-RAM hash tables |
| Large table with effective index; very small outer side | Indexed nested-loop | Per-row lookups can beat full scans/sorts |
| Very large equi-join, neither side fits in RAM | Partitioned/spilling hash or external sort-merge | Depends on bytes, disk, and engine |
| Hot keys on both sides emitting billions of pairs | Re-examine semantics/fanout first | No algorithm eliminates the cost of emitting K valid pairs |

Do not treat these examples as rigid thresholds. Database management systems and distributed engines rely on **cost-based optimizers** with their own statistics and techniques; the optimal default plan can shift as stats, memory, data, or indexes change.

## 9. Joins in SQL and Verifying Execution Plans

Enriching events with products:

```sql
SELECT
    s.event_id,
    s.product_id,
    s.quantity,
    p.category_code
FROM sales_event AS s
LEFT JOIN product_reference AS p
    ON s.product_id = p.product_id;
```

`LEFT JOIN` preserves all left rows, yet if the right table has two rows with the same productId, left rows can still multiply. **LEFT does not mean one-to-one.** To count unmatched events, you can filter `WHERE p.product_id IS NULL` on the left-join result *when the right join key is guaranteed non-null and conditions are unambiguous*; alternatively use `NOT EXISTS`/anti-join.

### 9.1. Predicates in `ON` vs. `WHERE`

For example, attach only active product details while keeping every event:

```sql
SELECT s.event_id, p.category_code
FROM sales_event AS s
LEFT JOIN product_reference AS p
    ON s.product_id = p.product_id
   AND p.is_active = TRUE;
```

Moving `p.is_active = TRUE` down to `WHERE` without proper null handling eliminates unmatched `LEFT JOIN` rows where `p.is_active = NULL`, altering the result set. Execution optimizations must never alter outer-join semantics.

### 9.2. Reading Execution Plans

When using a SQL engine, inspect the actual execution plan with tools like `EXPLAIN`; use `EXPLAIN ANALYZE` when permitted to run real queries in a controlled environment. Useful details to examine:

- **Join strategy:** nested loop, hash join, merge join, broadcast/shuffle, or variants.
- **Estimated vs. actual rows:** stale statistics can cause the engine to pick an oversized build side or misjudge fanout.
- **Build/probe side, sort, index scan:** whether existing sort orders and indexes are leveraged.
- **Memory, spill, shuffle, bytes read:** whether the join spills past memory or saturates the network.
- **Skew, task duration:** whether one partition/worker takes vastly longer than others.

Operator names and representations vary by engine. Do not hardcode `HASH JOIN` or `MERGE JOIN` hints into queries without concrete measurements: the optimizer may have sound reasons for choosing another plan.

## 10. Distributed Processing: Broadcast, Shuffle, and Hot Keys

In multi-worker systems, join cost is not just key comparison. Data must be **brought together where it can be matched**:

| Strategy | Description | Trade-offs |
|---|---|---|
| Broadcast hash join | Send small table to workers; workers build hash and probe local events | Minimizes shuffling the large table; multiplies RAM across workers |
| Repartition/hash join | Distribute both sides via same key hash function, join per partition | Heavy shuffle; hot keys can concentrate on a single worker |
| Distributed sort-merge | Compatible range/hash repartition, sort each side per partition, then merge | Requires shuffle/sort/spill; viable for large tables |
| Indexed/lookup join | Workers query an external service or index | Increases network requests, latency, and DB/pool pressure |

### 10.1. How Does Skew Affect Execution?

A key `P-1` appearing heavily on the left and multiple times on the right will:

- Route disproportionate records to a single partition when hash-partitioning by key.
- Create oversized hash buckets or large duplicate-key groups in sort-merge.
- Emit `L_P-1 × R_P-1` matching pairs, placing heavy pressure on the sink.

If the right table is a **key-unique** dimension, broadcasting the small table avoids shuffling all events. If both sides have hot keys in a many-to-many join, evaluate skew-aware strategies, controlled key splitting, and corresponding right-side replication rules so **pairs are neither dropped nor duplicated**. Never arbitrarily salt one side and run a standard equi-join.

### 10.2. Resource Limits and Backpressure

Even with fast join CPU, a massive `K` output count can overwhelm downstream stages. Control batch sizes, in-flight result counts, shuffle bandwidth, spill limits, and queues. Do not hold all results in a `List` just because the Java demo does so. For one-to-one enrichment joins, validating the lookup table beforehand is often the most effective defense against unintended inflation.

## 11. Streaming Joins: Windows, State, and Effective Time

Joining **two event streams** differs from joining an event stream with a small snapshotted reference table.

### 11.1. Stream–Table Join

An order event stream can look up product, customer, or exchange-rate tables for enrichment:

- For small tables, workers can hold keyed snapshots/caches and perform hash-like lookups.
- For time-varying tables, explicitly choose between the **current version at processing time** and the **version effective at event time**.
- For reproducible historical reports, past events typically join against the reference version effective at the defined time rather than arbitrarily using the latest version.
- A TTL cache alone does not ensure historical accuracy when reference data changes; snapshots/versions or history storage are required.

For example, P-1's category mapping changes on 2026-01-01. An event with `eventTime = 2025-12-31` is reprocessed on 2026-02-01: if business logic demands the category **on the event date**, the lookup must evaluate `validFrom <= eventTime < validTo`, not the processing-day category.

### 11.2. Stream–Stream Join

Suppose we join `OrderCreated` with `PaymentCompleted` by `orderId` within 30 minutes of order creation. We cannot retain all records forever; systems typically maintain **keyed state** for both sides, time bounds, and late-event policies:

```mermaid
flowchart LR
    A[OrderCreated stream] --> C[Normalize and partition by orderId]
    B[PaymentCompleted stream] --> D[Normalize and partition by orderId]
    C --> E[Order state by key/time]
    D --> F[Payment state by key/time]
    E --> G[Check key and time interval]
    F --> G
    G --> H[Emit valid pairs]
    H --> I[Sink / aggregation]
    E --> J[Watermark / TTL / checkpoint]
    F --> J
```

In an interval join, only pairs satisfying **both key and time bounds** match. **Watermarks** determine when records are too old to participate in valid matches; **allowed lateness** governs late-event handling and when results finalize or retract. Evicting state too early causes contract-valid late arrivals to miss their counterparts.

In **streaming outer joins**, confirming "no match" often requires **waiting out the entire window where a counterpart could arrive**, rather than immediately emitting `NULL` as in batch. Some frameworks emit provisional outputs and later update/retract them; inspect runtime and sink semantics rather than guessing.

### 11.3. Checkpoints, Retries, and Correctness

Streaming joins typically synchronize:

1. Read offsets across both sources.
2. Pending match state on both sides.
3. Emitted result pairs and sink write state.
4. Reference data versions or join configuration.

If a process crashes after writing results but before committing checkpoints, replay can produce duplicate pairs. Neither hash join, merge join, nor nested loop **provides exactly-once on its own**. You need state/sink-consistent checkpoints, transactions, or idempotency keys per matched pair. Never collapse distinct payment records merely because they share `orderId` when business rules allow multiple valid payments.

## 12. Key Normalization, Nulls, and Data Errors

Before choosing an algorithm, inspect the data contract:

- **Data types:** `"001"` may be a distinct code from `"1"`; casting to integer and back corrupts keys.
- **Source/tenant:** the same `customerId` can exist across systems; include scope in composite keys when needed.
- **Case sensitivity and Unicode:** normalize identically on both sides per approved rules. Never strip diacritics or hyphens if that risks merging distinct IDs.
- **Missing keys:** in SQL, `NULL = NULL` does not evaluate to true; Java APIs like `Objects.equals(null, null)` behave differently, requiring explicit decisions.
- **Duplicate reference records:** if one-to-one mapping is required, catch duplicates before joining. For effective-time history, check for overlapping intervals.
- **Duplicate events:** deduplicate by proper key before joining when each event may contribute only once; avoid dropping valid updates.
- **Malformed records:** route to an error/quarantine stream with metrics or fail the batch per policy; never drop silently and claim the join succeeded.

### Multi-Column Joins

If the key is `(tenantId, productId)`, use a `record JoinKey(String tenantId, String productId)` as the map key in Java; in SQL, put **both** columns into the `ON` clause. Unescaped string concatenation with delimiters risks collisions. Key equality and comparators must be consistent across the entire key domain.

## 13. Verifying Join Results

### 13.1. Invariants for the Sample Dataset

| Metric | Expected value |
|---|---:|
| Left event rows | 4 |
| Right reference rows | 3 |
| Inner join rows | 5 |
| Left rows with at least one match | 3 |
| Unmatched left rows | 1 |
| Left join rows | 6 |

With `LEFT JOIN` on the sample dataset, E-04 is retained as an extra row `(E-04, NULL)`, while other matches stay intact, giving 6 rows. **There is no general formula `leftJoinRows = leftRows + rightRows`**.

In a left join, each left row with at least one match contributes **its match count**; each left row with no matches contributes one empty-right row. Thus:

```text
LEFT JOIN rows
  = INNER JOIN matched pairs
    + number of left rows with zero matches
```

Left join row count is always **at least the left row count** under standard left-join semantics, but can be vastly larger if right keys repeat.

### 13.2. Reconciling via Multisets and Keys

When comparing the three algorithms, **do not** compare only `count`, because two wrong outputs can share the same row count. Compare:

1. The set of `(leftRecordId, rightRecordId)` pairs and **how many times each pair appears**.
2. Matched/unmatched left row counts; `null` or unmapped key counts.
3. Total matches per key, especially top-frequency keys.
4. Downstream aggregation invariants: e.g., revenue **after a one-to-one enrichment join** must equal valid pre-join event revenue if no rows are dropped.
5. Stability across input reordering, partitioning, worker counts, and retries/replays.

In our example, sales record E-01 is emitted twice because the right table has two P-1 categories. If the business goal is "each event belongs to exactly one category", total `quantity` post-inner-join becomes `1×2 + 2×2 + 1×1 = 7`, whereas input sum was `1+2+1+1 = 5`. This discrepancy signals an **invalid mapping model for the reporting objective**, not a random bug in hash or merge algorithms.

### 13.3. Test Cases

| Dataset | What to verify |
|---|---|
| One or both sides empty | Inner returns empty; left preserves left rows if right is empty |
| Unique keys on both sides | Accurate match counts with zero multiplication |
| One key repeated multiple times on both sides | Emits full `L_k × R_k` pair product |
| `null` or blank keys | Follows null/invalid contract; no accidental matches |
| Keys differing in case or leading zeros | Uniform normalization, no false merges |
| One side has heavy hot keys | Measure fanout, execution time, skew, and state |
| Two pre-sorted sources with duplicate-key groups | Sort-merge does not drop pairs |
| Many-to-many join after deduplication | Distinguish duplicate retransmissions from valid multi-match outputs |
| Re-partitioning / reordering inputs | Output multiset invariant even if emission order shifts |
| Streaming with late events and restarts | Matches and sink state match watermark/checkpoint rules |
| Lookup against historical versioned table | Event time selects the exact effective record |

### 13.4. Operational Metrics

Monitor `input_left_count`, `input_right_count`, `output_count`, `matched_left_count`, `unmatched_left_count`, `match_rate`, max/percentile fanout, top duplicated keys, build-side RAM, spill bytes, shuffle bytes, lookup source latency, lag, state size, checkpoint latency, and p95/p99 processing time.

A spike in **output_count** can stem from duplicated reference data, replayed events, or legitimate business shifts; investigate by key and mapping version rather than relying solely on global row-count thresholds.

## 14. Common Mistakes

1. **Choosing an algorithm by name alone without checking post-filter row counts and output size.** Fanout can dwarf input sizes.
2. **Using full nested-loop scans on two large tables when a better equi-join exists.** `N×M` work explodes quickly.
3. **Using `Map<Key, Row>` and overwriting duplicate keys.** Silently turns many-to-many into arbitrary single lookups, dropping matches.
4. **Assuming hash joins always use little memory.** Large build sides can OOM or spill heavily.
5. **Assuming sort-merge only compares one pair per key.** Drops products of duplicate-key groups.
6. **Assuming two locally sorted partitions can simply concatenate into a global sort.** Violates partitioning and merge requirements.
7. **Expecting hash or SQL joins to preserve input order by default.** Output needs an explicit `ORDER BY`/sort if order is required.
8. **Skipping source key and mapping version validation.** Produces wrong joins or irreproducible historical reports.
9. **Using `LEFT JOIN` with right-table predicates in `WHERE`, dropping unmatched rows.**
10. **Hashing on hot keys without measuring skew.** Single workers bottleneck, especially with many-to-many outputs.
11. **Equating streaming joins with batch joins.** Missing watermarks, TTLs, state management, and pending outer-join results.
12. **Relying solely on row counts without comparing matched pair contents.** Two algorithms can share row counts while pairing wrong keys.

## 15. Practice Exercises

**Exercise 1 — Calculating Fanout.** Left has 3 rows with key A, 2 rows with key B, and 1 row with key C. Right has 4 rows with key A, 1 row with key B, and none with C. Compute inner-join rows, left-join rows, and unmatched left rows.

**Exercise 2 — Algorithm Selection.** You have 5 million events and 8,000 small reference rows that fit in RAM; neither side is sorted, and the condition is `productId` equality. Explain why hash/broadcast hash join is worth considering; list missing checks before finalizing the choice.

**Exercise 3 — Indexed Nested Loop.** You have 200 post-filter orders and a massive product table indexed on `productId`. When can indexed nested loop compete with hash join? How should lookup count, selectivity, and I/O latency be measured?

**Exercise 4 — Sort-Merge and Duplicate Keys.** Both sides are sorted; key X appears 5 times on the left and 7 times on the right. How many pairs must the merge algorithm emit? How would an implementation that advances both pointers after each match fail?

**Exercise 5 — Correctness.** Modify `JoinAlgorithmsDemo` to output a `LEFT JOIN`, representing unmatched rows with `Optional<Product>` or a record carrying explicit status. Prove the sample dataset produces 6 rows.

**Exercise 6 — Streaming.** `OrderCreated` and `PaymentCompleted` streams join within 30 minutes in event time. Describe the state kept on both sides, when it can be evicted, and the impact of a payment arriving late after the watermark passes the threshold.

**Exercise 7 — Historical Keys.** P-1's category table changes over time. Choose how to join an event that occurred before a change date but is processed afterward, if the goal is reporting by category at event time.

**Exercise 8 — Skew and Reconciliation.** A key appears 50,000 times on each side. Why won't increasing partition count alone solve the issue? If business rules dictate each product has exactly one reference row, should you fix the data or the algorithm?

### Hint for Exercise 1

`INNER JOIN` produces `3×4 + 2×1 + 1×0 = 14` pairs. There is one unmatched left row with key C, so `LEFT JOIN` produces `14 + 1 = 15` rows. Rows for keys A and B still keep their respective fanout; left join does not deduplicate.

## 16. Summary

**Nested-loop join** fits small datasets, effective indexes, or custom predicates; **hash join** excels on equi-joins when a suitable hash table can be built; **sort-merge join** shines when inputs are already sorted or benefit from sort/merge plans. All three are **execution strategies**, never substitutes for contracts covering keys, nulls, cardinality, inner/outer semantics, and effective time.

In DATA_PROCESSING, always **normalize keys and validate reference tables first**, measure `N`, `M`, distinct keys, and fanout `K`; then evaluate RAM, ordering, indexes, shuffling, skew, and spill behavior. Streaming adds state, watermarks, late events, and checkpoints. Finally, verify the **multiset of matched pairs** and post-join business invariants, because a fast join that drops or duplicates data is still a broken pipeline.
