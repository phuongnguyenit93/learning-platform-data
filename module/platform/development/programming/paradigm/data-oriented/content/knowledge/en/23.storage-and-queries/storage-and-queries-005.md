# Hash Join, Sort-Merge Join, and Nested-Loop Join

Two tables may hold separate data, yet a query needs to combine related rows. For example, a sales system stores `orders` and `customers`; to display the customer name for each order, a query must find the matching customer by `customer_id`. In SQL, we describe the **logical result** using `JOIN`. However, the database must still decide **how to execute the join**: nested loops (*nested-loop join*), building a hash table (*hash join*), or sorting and merging (*sort-merge join*).

All three algorithms can produce **the same result** for the same join condition, while consuming different CPU, I/O, and memory. Nested-loop can be great when the outer set is small and an index exists; hash join typically fits equality joins over large sets when sufficient memory is available; sort-merge benefits when data is already sorted by key or when order can be exploited. No single algorithm is always fastest across all data sizes and distributions.

This lesson belongs to the **Storage and Queries** chapter of the `DATA_ORIENTED_PROGRAMMING` module. Data-oriented programming thinking helps clarify contracts, reduce hard-to-control mutable state, separate processing from data representation, and evaluate layout, locality, ECS, batching, and SIMD against real workloads. Here, that mindset helps us choose **data access paths and join algorithms** based on size, selectivity, key relationships, ordering, and memory budgets—not merely on the syntax of the SQL statement.

After this lesson, you can:

1. Distinguish SQL `JOIN` semantics from physical execution algorithms.
2. Explain nested-loop, block/index nested-loop, hash join, and sort-merge join step by step.
3. Estimate preliminary costs in terms of row counts, pages, output size, and memory.
4. Correctly handle duplicate keys, `NULL`, many-to-many joins, and potentially exploding result sizes.
5. Implement three equijoin strategies in Java 17 and verify they produce the same **multiset** of row pairs.
6. Read basic indicators in PostgreSQL's `EXPLAIN (ANALYZE, BUFFERS)`.
7. Connect these choices to SoA, cache locality, batching, and JIT/SIMD optimizations.

## 1. JOIN: Logical Result and Physical Plan Are Two Different Layers

SQL example:

```sql
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON o.customer_id = c.customer_id
WHERE o.created_at >= TIMESTAMP '2026-01-01 00:00:00';
```

This query states that:

- Only orders satisfying the time condition are considered.
- For each order, find customer rows with the same `customer_id`.
- Output the two fields `order_id` and `customer_name`.

SQL **does not specify** whether to use hash join, sort-merge, or nested-loop. The *query optimizer* selects a plan based on metadata, indexes, statistics, configuration, constraints, and a cost model. The same SQL query can yield different plans as data grows, indexes change, or DBMS versions differ.

### 1.1. Sample Data: Duplicate Keys and NULL Values

To see join semantics clearly, consider two row sets without enforcing uniqueness on the join key:

| Left table `L` | `left_id` | `join_key` |
| --- | ---: | ---: |
| L1 | 1 | 10 |
| L2 | 2 | 20 |
| L3 | 3 | 10 |
| L4 | 4 | `NULL` |
| L5 | 5 | 30 |

| Right table `R` | `right_id` | `join_key` |
| --- | ---: | ---: |
| R1 | 101 | 10 |
| R2 | 102 | 10 |
| R3 | 103 | 20 |
| R4 | 104 | `NULL` |
| R5 | 105 | 40 |

`INNER JOIN ON L.join_key = R.join_key` produces:

| `left_id` | `right_id` | `join_key` |
| ---: | ---: | ---: |
| 1 | 101 | 10 |
| 1 | 102 | 10 |
| 2 | 103 | 20 |
| 3 | 101 | 10 |
| 3 | 102 | 10 |

There are **5 row pairs**. Key 10 appears twice on each side, producing `2 × 2 = 4` pairs. `NULL = NULL` does not evaluate to `TRUE` in standard SQL, so L4 and R4 do **not** join under the `=` operator. Keys 30 and 40 do not match.

This illustrative query can run in PostgreSQL without creating real tables:

```sql
WITH l(left_id, join_key, label) AS (
    VALUES
      (1, 10, 'L1'), (2, 20, 'L2'), (3, 10, 'L3'),
      (4, NULL, 'L4'), (5, 30, 'L5')
),
r(right_id, join_key, label) AS (
    VALUES
      (101, 10, 'R1'), (102, 10, 'R2'), (103, 20, 'R3'),
      (104, NULL, 'R4'), (105, 40, 'R5')
)
SELECT l.left_id, r.right_id, l.join_key
FROM l
JOIN r ON l.join_key = r.join_key
ORDER BY l.left_id, r.right_id;
```

### 1.2. SQL Usually Preserves Duplicate Records: Bag Semantics

SQL operates on **multisets** (*bags*) by default: two rows with identical projected values are not automatically deduplicated unless `DISTINCT` or an operator with specific semantics is used. Therefore, a many-to-many join can generate a very large result set.

With frequencies of key `k` on the two sides being `f_L(k)` and `f_R(k)` respectively, the number of output pairs for an equijoin using `=` is:

\[
K=\sum_{k\ne\mathrm{NULL}} f_L(k)\, f_R(k).
\]

If a single key appears 10,000 times in each table, that key alone generates **100 million pairs**. No algorithm can materialize all 100 million results without paying the corresponding output cost. Do not blame every slow join plan on algorithm selection; sometimes **result size** is the bottleneck.

### 1.3. JOIN Types Cannot Be Conflated

| Logical join | Meaning | Implementation notes |
| --- | --- | --- |
| `INNER JOIN` | Only matching pairs. | The three algorithms in this lesson focus on this equijoin form. |
| `LEFT OUTER JOIN` | Keeps all left rows; unmatched rows get `NULL` for right columns. | Must not drop left rows just because no key match was found. |
| `RIGHT OUTER JOIN` | Keeps all right rows. | Preserved-side rules affect build/probe design. |
| `FULL OUTER JOIN` | Keeps unmatched rows from both sides. | Must track match state on both sides. |
| `SEMI JOIN` | Returns left row if at least one match exists. | Does not multiply left rows by the number of right matches. |
| `ANTI JOIN` | Returns rows with no match under the condition. | `NOT EXISTS` and `NOT IN` have critical differences when `NULL` is present. |
| `CROSS JOIN` | Cartesian product; requires no join condition. | Result size can be `|L| × |R|`. |

Do not rewrite a `LEFT JOIN` into an `INNER JOIN` just to make a hash join easier. The join type is a **result contract**; the physical algorithm must preserve that contract.

## 2. Quantities That Determine Join Cost

Before comparing algorithms, we must know what we are measuring:

- `N`: number of left-side rows after applying pushable filters.
- `M`: number of right-side rows after filtering.
- `K`: number of output pairs (including multiplicity from duplicate keys).
- `B(L), B(R)`: number of data pages to read from each side.
- `F`: memory/buffer budget available to one join operator, not total machine RAM.
- **Selectivity:** fraction of rows/pairs that actually satisfy the predicate.
- **Row width / key width:** bytes that must be loaded and held in intermediate structures.
- **Key distribution:** uniform, skewed, or having extremely hot keys.
- **Existing ordering:** whether inputs are already sorted by join key or have suitable indexes.

### 2.1. Counting Rows Is Not Enough to Know Cost

Two tables may both have 1 million rows, yet one has three primitive columns while the other contains large JSON. Joining only on `id` can be cheaper if reading an index or columnar data instead of full payloads. Conversely, if the entire JSON must be materialized in the output, costs can shift to allocation, serialization, and bandwidth.

With DOP, distinguish **data needed to find matches** from **data needed to build output**. You can process `(key, rowId)` pairs and fetch payloads late (*late materialization*) where appropriate, provided ID/row mappings remain consistent.

### 2.2. CPU, I/O, and Memory Do Not Convert Simply

A join can be bottlenecked by:

1. **CPU:** key comparisons, hashing, probing, predicate evaluation, and result construction.
2. **Cache/DRAM:** pointer chasing in hash tables, random-address reads.
3. **Disk/remote storage:** page scans, index reads, partition spills, external sorts.
4. **Temporary memory:** hash tables, sort runs, duplicate key groups, output buffers.
5. **Network and distribution:** shuffling rows with the same join key to the same node.
6. **Output:** constructing result rows, writing intermediate tables, sending responses.

Big-O notation is a first step to narrow choices, not a complete measurement. A sequential scan over many rows sometimes beats thousands of random index lookups; an `O(N+M)` join can still be slow if the hash table spills or keys are heavily skewed.

## 3. Nested-Loop Join

The simplest idea: for each outer row, scan every inner row to check the condition.

```text
for each l in L:
    for each r in R:
        if l.key is not NULL and r.key is not NULL
           and l.key == r.key:
            emit (l, r)
```

For an equality equijoin, the L/R example in Section 1 produces the exact same 5 pairs. Swapping `L` and `R` in the outer loop does not change the **logical multiset of pairs** of an inner equijoin, though it can change emission order and I/O cost.

### 3.1. Basic Nested-Loop Cost

Without indexes or reuse techniques, the worst case checks nearly `N × M` pairs:

\[
T_{\text{nested}}\in O(NM+K).
\]

If `N=1,000` and `M=10,000`, roughly **10 million condition checks** may occur even though the output has only a few hundred pairs. When one table is very small or post-filter rows are few, nested-loop can still be good because startup is simple and no hash/sort is needed.

### 3.2. Page Nested-Loop and Block Nested-Loop

On page-based storage, data reads can matter more than CPU comparisons. Suppose:

- Table L has `B(L)=600` pages.
- Table R has `B(R)=40` pages.
- The join is allocated `F=100` buffer pages.

With **page nested-loop** putting L on the outer side and scanning R for each page of L, read cost is roughly:

\[
B(L)+B(L)\times B(R)=600+600\times40=24{,}600\text{ pages}.
\]

With **block nested-loop**, hold a block of roughly `F-2=98` pages of L (leaving the rest for reading R and output), then scan R once per block. Simple model:

\[
B(L)+\left\lceil \frac{B(L)}{F-2}\right\rceil B(R)
=600+\left\lceil\frac{600}{98}\right\rceil40
=880\text{ page reads}.
\]

If R (40 pages) is chosen as the outer side, all of R fits in one 98-page block, so modeled cost drops to roughly `40+600=640` page reads. These numbers only illustrate **data reads and buffer capacity**, excluding output materialization, caching, vectorization, parallelism, or network.

**Lesson:** for the same join, outer-side selection, buffers, and blocking strongly change I/O. On in-memory systems, a page model may not reflect cache/CPU bottlenecks accurately.

### 3.3. Index Nested-Loop Join

If R has an index on `R.key`, for each row of L we can **look up the index** instead of scanning every row of R:

```text
for each l in filtered_L:
    if l.key is NULL: continue
    matches = index_R.lookup(l.key)
    for each r in matches:
        emit (l, r)
```

Approximate cost:

\[
T_{\text{index-NL}}\approx
\operatorname{scan}(L)+N\times\operatorname{lookupCost}(R.key)+K.
\]

With a B-tree, lookup typically depends on tree height and leaf/payload access cost. You cannot take `O(\log M)` and assume every lookup takes a single cache read: right-side rows may span many pages, and the index may be covering or non-covering.

**Index nested-loop is especially useful when**:

- Filtered L is small.
- R has an index matching the predicate with good selectivity.
- Lookups have locality or index pages are already cached.
- First results need to be emitted early without building a full hash table.

**It can perform poorly when** there are millions of outer rows, each looking up nearly random storage regions, or when join keys have many duplicates causing repeated fetches.

### 3.4. Batching, Caching, and Outer Loop Placement

An engine can **batch** outer keys, sort/group lookups, or cache repeated keys to reduce overhead. Note that if changing read order affects observable output order, SQL guarantees no output order without `ORDER BY`; non-SQL side effects like side-effecting functions must also be considered according to DBMS behavior.

If the outer side has only 20 rows, building a hash table for a right table of several million rows can be wasteful. If the outer side has 20 million rows, repeated random index lookups can cost more than scan + hash. **Post-filter set size**, not raw table row count alone, is the deciding factor.

## 4. Hash Join: Build a Hash Table, Then Probe

Hash join is typically used for **equijoins** when keys have clear hashing and equality operations.

Idea:

1. Pick one side as the **build side**, usually the smaller side after filtering if join constraints allow.
2. Read build rows, hash `join_key`, and place them into buckets.
3. Read each row from the other side (**probe side**), hash its key, and look up the corresponding bucket.
4. **Compare actual keys** in the bucket to filter out hash collisions, then emit each matching pair.

```mermaid
flowchart TD
    L["Build input (usually smaller)"] --> H["Hash key → bucket → store row/rowId"]
    R["Probe input"] --> P["Hash key and find bucket"]
    H --> C["Compare actual keys"]
    P --> C
    C --> M["Emit all matching pairs under bag semantics"]
```

### 4.1. Build/Probe on Sample Data

Build from R:

```text
hash buckets (simplified):
key = 10 -> [R1, R2]
key = 20 -> [R3]
key = 40 -> [R5]
key = NULL -> excluded from table for inner equijoin "="

probe L1(key 10) -> (L1,R1), (L1,R2)
probe L2(key 20) -> (L2,R3)
probe L3(key 10) -> (L3,R1), (L3,R2)
probe L4(NULL)   -> no match under "="
probe L5(key 30) -> empty bucket -> no match
```

A hash bucket can hold multiple rows **with the same key** as well as different keys **with the same hash value**. You must compare keys using the join's equality semantics to confirm matches; **comparing hashes alone is not enough**.

### 4.2. Expected Cost and Limits

When the hash table fits in memory, hashing distributes reasonably well, each row is read once, and hash operations average near constant time, expected work is near:

\[
T_{\text{hash}}\in O(N+M+K).
\]

The hash table requires memory roughly proportional to **row count and build payload size**, plus buckets, pointers/indexes, alignment, and runtime overhead. If only keys and rowIds are needed during matching, omitting large payloads can reduce the memory footprint.

This model **does not guarantee linear worst-case time**: hash collisions, skewed distributions, GC/allocator costs, memory spills, serialization, and large output counts can all increase real execution time.

### 4.3. Why Usually Build the Smaller Side?

Hash table memory is proportional to the build side. Placing the smaller table on the build side usually helps:

- Fewer elements in the hash table.
- Fewer allocations and less pointer chasing.
- Higher chance the hash table fits in cache/allowed memory.
- Reduced or avoided disk spills.

However, for outer/semi/anti joins, the DBMS must preserve the required side and output semantics. **Do not swap build/probe sides if doing so drops unmatched rows or NULL values.**

### 4.4. When the Hash Table Exceeds RAM: Partition and Spill

A Grace/hybrid hash join can divide both inputs into **partitions by hash key** so that matching keys land in corresponding partition pairs:

```mermaid
flowchart LR
    A["L input"] --> AL["Hash partition L0, L1, ..."]
    B["R input"] --> BR["Hash partition R0, R1, ..."]
    AL --> P["For each Li/Ri pair: build + probe"]
    BR --> P
    P --> O["Result"]
```

If a partition does not fit in memory, the engine can spill partitions to storage and read them back later. This increases I/O, hash computations, and latency. Do not assume hash join reads each table only once under all conditions: **spilling** is a major factor in practice.

Optimization techniques like Bloom filters can reject **probe keys guaranteed not to exist** on the build side, provided the implementation does not drop rows that an outer join must keep. Bloom filters have false positives and must never drop true matches; they are a pre-filter, not a replacement for key comparison.

### 4.5. Skew: A Few Keys Are Overly Popular

If 90% of rows share one key, that key's bucket or partition can become huge. Hash join can suffer from:

- Output pair count `K` dominating total work.
- Imbalance across partitions/workers, causing one straggler worker to drag out runtime.
- Long buckets or extra tables needed to handle collisions.
- Spills even though total data seemed to fit average per-partition memory.

Mitigations depend on the system: heavy-hitter statistics, special handling for hot keys, choosing a different plan, changing shuffle strategy, or considering existence checks (`SEMI JOIN`) instead of materializing all pairs **if the business logic only asks for existence**.

### 4.6. Hash Join Does Not Guarantee Output Order

Hash join may emit results in probe order, bucket order, or parallel worker completion order, and SQL **guarantees no order** without `ORDER BY`. Never treat "hash join currently returns rows in input order" as a contract; a DBMS upgrade or plan change can alter that order.

## 5. Sort-Merge Join: Sort Both Sides, Then Merge

For equijoins with a comparable key order, sort-merge join has two phases:

1. Ensure both inputs are **sorted by the same join key and compatible comparison rules**.
2. Scan with two pointers; advance the pointer with the smaller key; when keys are equal, emit pairs from the matching duplicate-key groups.

```mermaid
flowchart TD
    L["L records"] --> SL["Sort or use existing order"]
    R["R records"] --> SR["Sort or use existing order"]
    SL --> M["Two pointers compare join keys"]
    SR --> M
    M --> G["When keys equal: process both duplicate groups"]
    G --> O["Emit all matching pairs"]
```

### 5.1. Two-Pointer Scan

After discarding `NULL` keys (for inner equijoin `=`) and sorting ascending by key:

```text
L: [(L1,10), (L3,10), (L2,20), (L5,30)]
R: [(R1,10), (R2,10), (R3,20), (R5,40)]

i=0,j=0: key=10 equal:
           group L=[L1,L3], group R=[R1,R2]
           emit 4 pairs
i=2,j=2: key=20 equal:
           group L=[L2], group R=[R3]
           emit 1 pair
i=3,j=3: key L=30 < key R=40:
           advance i, finish
```

### 5.2. Handling Duplicate Groups Is Mandatory

An incorrect version:

```text
if left.key == right.key:
    emit(left, right)
    left++
    right++
```

For key 10 with two rows on each side, the version above emits only two pairs, whereas SQL equijoin must emit **four pairs**. You must detect group boundaries and produce the Cartesian product of the **two equal-key groups**.

An algorithm may buffer the right group in memory or mark a position to rewind and rescan for each matching left row. If a group is huge or streamed from disk, it may require buffering/spilling or multiple passes. Never assume duplicate groups are always small.

### 5.3. Cost When Already Sorted vs. Unsorted

If inputs are already sorted by the right key, a merge pass has expected cost near:

\[
T_{\text{merge-after-sort}}\in O(N+M+K).
\]

If both inputs must be sorted in memory with standard comparison sorting:

\[
T_{\text{sort-merge}}\in
O(N\log N+M\log M+K).
\]

These expressions are abstract models; external sorting when exceeding RAM involves multiple run writes/reads, duplicate groups may need buffering/rescanning, and data distributions affect actual runtime.

### 5.4. When Sort-Merge Fits Well

- Both inputs already carry usable order from indexes, upstream sorts, or partitioned streams.
- Very large datasets must be processed sequentially while the hash build side does not fit in memory.
- The system has an efficient external sort and wants to exploit sequential I/O.
- A downstream operator also needs key order that the merge plan can preserve.

However, **having `ORDER BY` in SQL does not force the optimizer to choose merge join**. The optimizer weighs extra sorting costs, whether the join order matches `ORDER BY`, hash/index costs, and the physical requirements of the entire plan.

### 5.5. Merge Join and Non-Equality Conditions

Classic sort-merge explained here targets **equijoins**. Some systems use order-based algorithms for range joins, as-of joins, or inequalities; their implementations and costs differ significantly. Do not mechanically apply the two-pointer equal-key algorithm to `L.start <= R.time AND R.time < L.end` without designing how to maintain the active interval set.

## 6. Comparing the Three Execution Strategies

| Criterion | Nested-loop | Hash join | Sort-merge join |
| --- | --- | --- | --- |
| Condition shape | Very flexible; evaluates arbitrary predicates. | Strongest on equijoins with valid hash/equality. | Strong on equijoins with compatible sort order. |
| Basic algorithmic cost | `O(NM+K)` if full scan, no index. | Expected `O(N+M+K)` if fits in RAM. | `O(N+M+K)` after sort; extra cost if sorting needed. |
| Indexes | Very beneficial if inner has index and outer is small. | Usually needs no index for hash condition. | Can leverage order from an index. |
| Temporary memory | Small for tuple; blocks need buffer; index managed by storage. | Build-side hash table; can spill. | Sort runs, duplicate-group buffer; can spill. |
| I/O | Can cause many random lookups or repeated reads. | Relatively good sequential scans; spills add I/O. | Favorable ordered scans; external sort adds I/O. |
| Skew | Many matches increase `K`; repeated lookups on hot keys. | Skew affects buckets, partitions, parallelism. | Large duplicate groups affect buffering/rescanning and `K`. |
| Time to first result | Can be good when outer is small and index exists. | Usually must finish build before probing. | May need to finish sort first; if pre-sorted, streams well. |
| Ordered output? | No SQL guarantee without `ORDER BY`. | No SQL guarantee. | No SQL guarantee; merge physical order does not replace `ORDER BY`. |
| Common sweet spot | Few lookups/small outer/selective index. | Large equijoin, build fits in RAM. | Pre-sorted data or efficient external sort. |

### 6.1. Do Not Decide from One Line of Big-O

A table that becomes small after `WHERE` may favor nested-loop + index even if the base table is huge. Hash join is expected `O(N+M)` yet an oversized build table can spill repeatedly. Sort-merge pays to sort both sides, yet if inputs are already sorted, it can be very competitive.

The choice also depends on **which filters are pushed down**, which columns are read, partitioning, cache hits, worker count, and row width. In practice, inspect the query plan and measure on representative data.

### 6.2. Many-to-Many Joins That Make Every Algorithm Slow

Suppose `clicks` has 50,000 rows with `campaign_id = 7` and `impressions` has 80,000 rows with the same key 7. Joining directly on `campaign_id` alone creates:

\[
50{,}000 \times 80{,}000 = 4{,}000{,}000{,}000\text{ pairs}.
\]

If the business requirement only needs click count and impression count per campaign, the right query can **aggregate each side first and then join campaign summaries**, instead of materializing four billion pairs. This is an optimization of **query shape and result semantics**, not swapping hash join for merge join to process four billion rows faster.

## 7. Java 17 Example: Three Algorithms for the Same Equijoin

The following example builds **three inner equijoin implementations** over the same data:

1. `nestedLoop` compares every pair of rows.
2. `hashJoin` builds `HashMap<key, List<RightRow>>` and probes from the left.
3. `sortMerge` sorts by key, identifies duplicate-key groups, and emits the Cartesian product between the two groups.

They return `List<Match>` containing pairs of **row identifiers**, not just keys, so SQL bag semantics can be verified. `leftId`/`rightId` are unique within **each input**; join `key` may repeat or be `null`. All three intentionally skip `null` for SQL `L.key = R.key`.

### 7.1. Standalone Program

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class ThreeJoinsDemo {
    record LeftRow(int id, Integer key, String label) {}
    record RightRow(int id, Integer key, String label) {}
    record Match(int leftId, int rightId) {}

    static List<Match> nestedLoop(
            List<LeftRow> left, List<RightRow> right) {
        List<Match> result = new ArrayList<>();
        for (LeftRow l : left) {
            if (l.key() == null) {
                continue; // SQL NULL = x is not TRUE.
            }
            for (RightRow r : right) {
                if (r.key() != null && l.key().equals(r.key())) {
                    result.add(new Match(l.id(), r.id()));
                }
            }
        }
        return List.copyOf(result);
    }

    static List<Match> hashJoin(
            List<LeftRow> left, List<RightRow> right) {
        // Build side: R. Keep all rows with duplicate join keys.
        Map<Integer, List<RightRow>> buckets = new HashMap<>();
        for (RightRow r : right) {
            if (r.key() != null) {
                buckets.computeIfAbsent(
                    r.key(), ignored -> new ArrayList<>()).add(r);
            }
        }

        List<Match> result = new ArrayList<>();
        for (LeftRow l : left) {
            if (l.key() == null) {
                continue;
            }
            for (RightRow r : buckets.getOrDefault(
                    l.key(), List.of())) {
                // Map already grouped by Integer.equals(...).
                result.add(new Match(l.id(), r.id()));
            }
        }
        return List.copyOf(result);
    }

    static List<Match> sortMerge(
            List<LeftRow> left, List<RightRow> right) {
        // Create sorted lists without mutating caller inputs.
        List<LeftRow> a = left.stream()
            .filter(row -> row.key() != null)
            .sorted(Comparator.comparingInt(row -> row.key()))
            .toList();
        List<RightRow> b = right.stream()
            .filter(row -> row.key() != null)
            .sorted(Comparator.comparingInt(row -> row.key()))
            .toList();

        List<Match> result = new ArrayList<>();
        int i = 0;
        int j = 0;
        while (i < a.size() && j < b.size()) {
            int leftKey = a.get(i).key();
            int rightKey = b.get(j).key();

            if (leftKey < rightKey) {
                i++;
                continue;
            }
            if (leftKey > rightKey) {
                j++;
                continue;
            }

            // Two groups share the same key. Find both group bounds.
            int endI = i;
            while (endI < a.size() &&
                   a.get(endI).key().intValue() == leftKey) {
                endI++;
            }
            int endJ = j;
            while (endJ < b.size() &&
                   b.get(endJ).key().intValue() == rightKey) {
                endJ++;
            }

            // Bag semantics: every pair across the two groups matches.
            for (int x = i; x < endI; x++) {
                for (int y = j; y < endJ; y++) {
                    result.add(new Match(a.get(x).id(), b.get(y).id()));
                }
            }

            i = endI;
            j = endJ;
        }
        return List.copyOf(result);
    }

    static List<Match> ordered(List<Match> matches) {
        List<Match> copy = new ArrayList<>(matches);
        copy.sort(Comparator.comparingInt(Match::leftId)
            .thenComparingInt(Match::rightId));
        return List.copyOf(copy);
    }

    public static void main(String[] args) {
        List<LeftRow> left = List.of(
            new LeftRow(1, 10, "L1"),
            new LeftRow(2, 20, "L2"),
            new LeftRow(3, 10, "L3"),
            new LeftRow(4, null, "L4"),
            new LeftRow(5, 30, "L5")
        );
        List<RightRow> right = List.of(
            new RightRow(101, 10, "R1"),
            new RightRow(102, 10, "R2"),
            new RightRow(103, 20, "R3"),
            new RightRow(104, null, "R4"),
            new RightRow(105, 40, "R5")
        );

        List<Match> expected = List.of(
            new Match(1, 101), new Match(1, 102),
            new Match(2, 103), new Match(3, 101),
            new Match(3, 102)
        );

        List<Match> fromNested = ordered(nestedLoop(left, right));
        List<Match> fromHash = ordered(hashJoin(left, right));
        List<Match> fromMerge = ordered(sortMerge(left, right));

        if (!expected.equals(fromNested) ||
            !expected.equals(fromHash) ||
            !expected.equals(fromMerge)) {
            throw new AssertionError(
                "All three algorithms must produce the exact 5 row pairs");
        }
        System.out.println(fromHash.size()); // 5
        for (Match match : fromHash) {
            System.out.println(match.leftId() + " -> " +
                               match.rightId());
        }
    }
}
```

### 7.2. Why Is This a Multiset Test?

`Match` preserves **each row's ID**, so two rows with the same key but different IDs still produce distinct results. `ordered` only sorts the list of ID pairs for comparison—it **does not use `Set` and does not drop duplicates**. The sample data yields exactly 5 pairs.

If an input has two rows duplicating both data and ID (violating the unique-ID assumption), a `Set<Match>` would wrongly drop duplicates; a list preserves multiplicity. In real systems, every row needs a clear physical or logical identity to distinguish and test duplicates.

`hashJoin` stores a **List of all RightRows in each bucket**, not just a single `RightRow` per key. Using `Map<Integer, RightRow>` would overwrite R1 with R2, losing half of the matches for key 10.

`sortMerge` scans to the end of **both duplicate-key groups** and generates all pairs. Advancing both `i` and `j` together on each match would miss results.

### 7.3. This Is an Algorithm Example, Not a Database Engine

The code intentionally uses Java records and collections to clarify relationships, rather than simulating full engine mechanics:

- Disk pages, buffer manager, B-tree indexes, and shared page cache.
- Hash-join partition spills or external sorts when exceeding RAM.
- Parallel workers, MVCC snapshots, and transaction isolation.
- Outer/semi/anti joins, locales/collations, or complex hash/equality operators.
- Output streaming and backpressure: all three versions **materialize all Matches**, requiring `O(K)` output memory.

Records with `Integer` fields are boxed and incur object overhead. If a workload is genuinely hot, keys and rowIds can be represented with primitive arrays, while retaining a **validity bit for NULL** and consistent index alignment across columns. Never discard `NULL` semantics just to replace `Integer` with `int`.

### 7.4. A Design Variant: Map-Based Index Nested-Loop

`hashJoin` in the example **builds the map on every call**. If the right table changes infrequently, you can build an index once and reuse it across many queries:

```text
Build index_R(key -> list of right row IDs) once.
For each batch L:
    for l in batch:
        for rightId in index_R.lookup(l.key):
            emit(l.id, rightId)
```

Algorithmically, this traversal resembles **index nested-loop** with an existing index. The important distinction is **which lifecycle pays for building/refreshing the index**, not merely the `HashMap` data structure name. In a DBMS, real indexes must also be maintained on insert/update/delete and obey transaction visibility.

## 8. NULL, Key Types, Outer Joins, and Business Correctness

A fast plan that produces wrong results is unacceptable.

### 8.1. SQL NULL Does Not Equal NULL Under `=`

Under SQL three-valued logic, `NULL = NULL` evaluates to **UNKNOWN**, not TRUE. `INNER JOIN ... ON a.key = b.key` keeps pairs only when the condition is TRUE.

If business logic truly treats two `NULL`s as the same group, choose a null-safe condition supported by the DBMS, for example in PostgreSQL:

```sql
WITH l(left_id, join_key) AS (
    VALUES (4, NULL::integer)
),
r(right_id, join_key) AS (
    VALUES (104, NULL::integer)
)
SELECT l.left_id, r.right_id
FROM l
JOIN r
  ON l.join_key IS NOT DISTINCT FROM r.join_key;
```

This **changes semantics**: L4 and R4 in the example will match. Do not assume the database must use the exact same hash join as `=`; the physical plan depends on operator support and the optimizer.

### 8.2. LEFT JOIN and Conditions in ON vs. WHERE

Consider:

```sql
-- Keep all orders; if customer is inactive, customer columns may be NULL.
SELECT o.order_id, c.customer_name
FROM orders o
LEFT JOIN customers c
  ON c.customer_id = o.customer_id
 AND c.is_active = TRUE;
```

If `c.is_active = TRUE` is moved into `WHERE`:

```sql
SELECT o.order_id, c.customer_name
FROM orders o
LEFT JOIN customers c
  ON c.customer_id = o.customer_id
WHERE c.is_active = TRUE;
```

Orders with no matching customer have `c.is_active = NULL` after the outer join and are filtered out by `WHERE`. The query becomes equivalent to an inner join in many cases. **This changes the logical result**, not merely moving a condition for speed.

### 8.3. Key Types and Collation

Are `"ABC"` and `"abc"` equal? That depends on data type, collation, and comparison operators in the DBMS. Two tables using `VARCHAR` with different collations or one storing numbers as text can cause:

- Comparisons requiring casts or normalization.
- Indexes not being used as expected.
- Changed equality definitions and duplicate groupings.
- Incorrect optimizer match estimates.

Do not write custom hash functions carelessly without guaranteeing that **if two keys are equal under the join operator, they produce compatible hashes**. In Java, `HashMap` uses `equals`/`hashCode` on the key; if a case-insensitive join is required, normalize keys by contract or use a key type with consistent equality and hashing.

### 8.4. References and Fan-Out

If `orders.customer_id` references `customers.customer_id` with a valid `PRIMARY KEY`/`UNIQUE` constraint, each order matches at most one customer on that key. This is a many-to-one join, avoiding fan-out on the customer side.

If you join `order_lines` with `order_discounts` only on `order_id` when an order has multiple lines and multiple discounts, pairs multiply crosswise. Do not use `DISTINCT` to mask a relational modeling error when accurate quantities or totals are needed; re-identify each table's grain and join conditions by the actual keys.

## 9. Reading Real Plans: PostgreSQL EXPLAIN

To choose algorithms on real data, use **statistics and execution plans**. In PostgreSQL, the following displays the estimated plan:

```sql
EXPLAIN
SELECT o.order_id, li.product_id
FROM orders AS o
JOIN line_items AS li
  ON li.order_id = o.order_id
WHERE o.order_id BETWEEN 1000 AND 1010;
```

To observe execution, use:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT o.order_id, li.product_id
FROM orders AS o
JOIN line_items AS li
  ON li.order_id = o.order_id
WHERE o.order_id BETWEEN 1000 AND 1010;
```

`EXPLAIN ANALYZE` **actually executes** the query rather than only estimating it. Even though the `SELECT` example is read-only, avoid running it on massive workloads or queries with unwanted side effects; when analyzing UPDATE/DELETE/INSERT, take special care with transactions/rollbacks and read-only tooling.

### 9.1. Common Plan Nodes and Metrics

| Plan indicator | Suggested meaning | Next questions |
| --- | --- | --- |
| `Nested Loop` | Iterates outer, runs inner scan/index per iteration. | How many outer rows? How many inner `loops`? |
| `Hash Join` and `Hash` | Builds hash table, probes keys. | What is `Hash Cond`? Memory usage/batches, skew/spill? |
| `Merge Join` | Both inputs have compatible order. | `Merge Cond`? Is there an expensive extra `Sort` node? |
| `Index Scan` / `Index Only Scan` | Accesses via index. | Is `Index Cond` applied? Heap fetches/caching? |
| `Seq Scan` | Scans entire table or input. | Reasonable because table is small or low selectivity? |
| `estimated rows` vs. `actual rows` | Accuracy of cardinality estimates. | Stale stats, skew, or correlation? |
| `actual ... loops` | Node executed multiple times. | Watch per-loop vs. total figures when interpreting. |
| `Buffers: shared hit/read` | Pages served from shared buffers or read into buffers. | Do not equate `shared read` strictly with raw physical disk I/O. |
| `Sort Method: external merge` | Sort spilled to temporary storage to some extent. | Can sort/work_mem/input order be improved? |
| `Hash ... Batches` or temp info | Hash split into batches / spilled. | Did build side exceed allocated memory or were stats off? |

A plan is **an operator tree**, not just a single "Hash Join" line. Inspect input scans, filter pushdown, actual rows, bytes, buffer reads, per-node timings, and output costs.

### 9.2. Cardinality Estimates Can Be Wrong

The optimizer relies on statistics such as row counts, distinct value counts, histograms/most-common values, and sometimes extended statistics. When keys are skewed or columns correlated, `K` estimates can be wildly off. For example:

```text
Estimated: 1,000 matching rows
Actual:  800,000 matching rows
```

A nested-loop + index plan that made sense for 1,000 matches can turn terrible with 800,000 matches and random fetches. Check whether statistics are fresh, whether predicates use hard-to-optimize functions/casts, and whether test data resembles production distributions.

Do not artificially alter `WHERE` or drop duplicate keys just to make a plan "look nice" if business rules need those rows. First understand actual cardinality.

### 9.3. Disciplined Experimentation

1. Use the same query and same data snapshot.
2. Measure end-to-end baseline, `rows/loops`, memory, disk spills, and output count.
3. If a bad plan is suspected, inspect statistics and indexes first.
4. In a **test environment**, vary one factor such as an index, session `work_mem`, or planner settings if the DBMS allows, then re-measure.
5. Never keep `enable_hashjoin=off` or plan-forcing flags as a system-wide "default optimization" just because it won on one dataset.

In PostgreSQL, settings like `enable_hashjoin`, `enable_mergejoin`, and `enable_nestloop` can influence plan selection for experiments, but they are **not stable plan hints and do not guarantee suppressing all node types**. Verify the generated plan itself, keep changes scoped to the test session/transaction, and measure across multiple dataset sizes.

### 9.4. Having an Index Does Not Mean Index Nested-Loop Always Wins

An index on `line_items(order_id)` can help a query filtering 11 orders, yet if you need to join all orders with all line items on large tables, repeated index scans can cost more I/O than sequential scans plus hashing. Indexes also consume storage, write maintenance, and have varying selectivity by key.

If a query joins on `CAST(li.order_id AS text) = o.order_id_text`, direct index usage may be lost. Fixing schemas and unifying key types is usually more worthwhile than adding extra indexes to compensate for mismatched representations.

## 10. DOP, Storage Layout, Locality, and Vectorized Execution

Join algorithms do not exist apart from data layout. A pipeline can receive object data at the boundary, pack batches of primitive columns, and join by keys and rowIds.

```mermaid
flowchart LR
    A["Row records / DB pages"] --> V["Validate keys, NULL & version"]
    V --> C["Columns: key[], rowId[], validity[]"]
    C --> J["Build/probe or sort/merge"]
    J --> P["Matched row-id pairs"]
    P --> F["Fetch payload when needed"]
    F --> O["Projection / aggregation / output"]
```

### 10.1. AoS vs. SoA Changes Access Patterns

With AoS via Java objects:

```java
record Row(long rowId, int joinKey, String payload) {}
Row[] rows = new Row[1_000_000];
```

In Java 17, `Row[]` is an array of object references. Scanning keys may require dereferencing and carries object/layout overhead.

With SoA:

```java
long[] rowIds = new long[1_000_000];
int[] joinKeys = new int[1_000_000];
boolean[] keyPresent = new boolean[1_000_000];
```

A join operator needing only keys and rowIds can work over contiguous primitive arrays. This can improve locality, reduce bytes loaded per row, and favor scans/batching. However, when reordering/sorting, every corresponding column (including `keyPresent`) must use **the same permutation**; otherwise, the join pairs the wrong entities.

### 10.2. Hash Tables and Memory Locality

A hash join may use a pointer-heavy hash table or an array-backed structure with bucket metadata, keys, and rowIds; each has trade-offs:

- Object-heavy tables create allocation overhead and pointer chasing.
- Open-addressing tables can improve locality, yet require managing load factor, collisions, and deletions.
- A build side storing large payloads creates cache pressure; keeping rowId and fetching payloads late may perform better.
- Skew makes certain buckets/partitions dense, reducing parallel efficiency.

Never claim an SoA hash table will always beat `HashMap` on the JVM; benchmark build, resize, lookup, duplicate counts, GC, and peak heap on real workloads.

### 10.3. Merge Scan, Batching, and SIMD

Sort-merge after sorting both key columns scans sequentially with two pointers, creating cache-friendly access patterns. With primitive numeric keys, certain comparisons/scans/filters have vectorization opportunities, though handling duplicate groups and emitting `K` pairs can still dominate.

Block nested-loop can leverage cache or SIMD to compare one outer key against multiple inner keys in a batch. This **does not eliminate `NM` pair cost** when unindexed and does not fix a join at the wrong grain.

In ECS, systems typically join components by **entity identity**: e.g., `Position` and `Velocity` of the same entity. If the data layout and query engine align entity indices or archetypes, a general hash join may not be needed; queries can iterate entities holding both components. When components live in differently ordered stores, however, entity ID → row mappings and generational handles must still be maintained to avoid mis-pairing.

### 10.4. Distributed Execution

A distributed join may need to bring rows with matching keys to the same worker:

- **Broadcast join:** send the smaller side to workers processing the larger side; works when the build side is small enough and network allows.
- **Shuffle/partition join:** hash-partition both sides by key, then join each partition pair.
- **Sort-based exchange:** sort/partition by key to merge or pipeline stages.

Network transfer, serialization, skew, and per-worker memory can outweigh key comparison costs. Distributed optimization must measure **bytes shuffled, spills, skew, and wall-clock latency**, not just single-task CPU.

## 11. Choosing an Algorithm via Hypotheses and Measurement

Before optimizing, establish **correct results** and **representative workloads**, then evaluate plans:

| Workload | First reasonable candidate | Why | What to verify |
| --- | --- | --- | --- |
| 10 filtered orders, lookup lines by `order_id` with B-tree index | Index nested-loop | Very small outer, indexed lookup | Lines per order, index/heap fetches, cache. |
| Two large equijoin sets, smaller build fits RAM | Hash join | Near-linear build/probe | Hash memory, spill, skew, output pair count. |
| Two large streams already sorted by same key | Sort-merge | No re-sort; sequential reads | Duplicate groups, collation, buffer/sort reuse. |
| Complex inequality join, few rows after filter | Nested-loop or specialized range algorithm | Not a simple equijoin | Exact predicate, index/range usability. |
| Many-to-many keys generating huge output | Rewrite problem at right grain if contract allows | `K` is the bottleneck | Does aggregate/semi/anti satisfy requirements? |
| Distributed join, very small dimension table | Broadcast hash join | Minimal shuffle of large side | Per-worker memory, replication, and skew. |

### 11.1. Distinguish Core Benchmarks from End-to-End

For the Java demo, the three functions can be benchmarked separately, but conclusions must account for:

- **Setup:** is creating the hash table/index or sorting inputs counted per query?
- **Amortization:** how many times is an index reused, and how is it maintained on insert/delete?
- **Output:** are `K` pairs materialized in a list or streamed directly into an aggregate?
- **Memory:** allocations, peak heap and GC, batch sizes.
- **Data distribution:** unique keys, uniform duplicates, and heavy hitters.
- **Warmup/JIT:** has the JVM stabilized across enough iterations/forks?
- **Workload:** row count, distinct key count, null fraction, row width, and selectivity.

JMH can measure compute kernels on the JVM; for a DBMS, use **EXPLAIN ANALYZE, metrics, I/O, and load tests** on an appropriate system. A faster microbenchmark does not prove API p95 or overall pipeline CPU improved.

### 11.2. Keep Data and Semantics Identical When Comparing

Do not compare a hash join on unique keys against a nested-loop on data with duplicate rows and claim hash join has "smaller output." Both algorithms must receive **the exact same input snapshot and join condition**. Before timing, verify a checksum or sorted multiset of `(leftRowId, rightRowId)` pairs against a baseline.

Switching from an outer join to an inner join, dropping `NULL`, adding `DISTINCT`, or altering aggregation **changes the problem**, rather than giving a pure algorithm comparison.

## 12. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Assuming SQL `JOIN` uses only one algorithm | Cannot explain why plans change with data | Separate logical join from physical operator. |
| Picking nested-loop when outer is huge and inner unindexed | `N × M` comparisons and heavy I/O | Try hash/merge, early filters, or add a suitable index. |
| Assuming hash join is always `O(N+M)` on every workload | Ignores `K`, collisions, skew, spills | Account for output, memory, and worst cases. |
| Using `Map<key, oneRow>` for many-to-many joins | Overwrites duplicates, misses results | Store a list of rows/rowIds per key. |
| Advancing both pointers on equal keys in sort-merge | Loses product of duplicate groups | Emit every pair across both equal-key groups. |
| Treating `NULL = NULL` as TRUE | Wrong matches under SQL `=` | Preserve three-valued logic or use an explicit null-safe operator. |
| Using incompatible hash/equality functions | Equal keys land in different buckets | Match hash/comparator to key/collation contract. |
| Relying on incidental join order | Reports break when optimizer changes plan | Specify `ORDER BY` explicitly. |
| Pushing `ON` filters to `WHERE` in outer joins | Drops preserved unmatched rows | Test preserved-side logic. |
| Confusing `row count` with `output cardinality` | Cannot explain fan-out | Measure `K`, key distribution, and data grain. |
| Seeing an index and assuming index nested-loop is fast | Random fetches and many lookups cost more than scan | Measure `loops`, pages, selectivity, and cache. |
| Reading only optimizer total cost estimate | Misses stale stats and actual skew | Compare estimated vs. actual rows, BUFFERS, spills. |
| Sorting only `key[]` in SoA | RowId pairs with wrong payload | Apply identical permutation to all columns/validity. |
| Trying to "fix" billion-row join output with SIMD | Fast math, still oversized output | Revisit grain and business aggregation. |
| Forcing plans in production from one trial | Causes regressions as workloads shift | Use scoped test settings and monitor rollouts. |

## 13. Testing the Three Algorithms by Invariants

Beyond the 5 pairs in the Java demo, tests should cover:

1. **Both inputs empty:** inner join result is empty.
2. **One input empty:** result is empty, no exceptions.
3. **Unique keys on both sides:** at most one match per key.
4. **Duplicate keys on both sides:** `a` left rows and `b` right rows sharing a key yield `a×b` pairs.
5. **NULL on both sides with `=`:** produces no NULL–NULL pairs.
6. **One side all NULL:** inner equijoin result is empty.
7. **Disjoint keys:** produces no matches.
8. **Negative keys or values near `int` bounds:** comparators must not subtract `a-b` and overflow.
9. **Reversed input order:** same multiset of pairs (output ordering not required to match).
10. **Heavy hitter:** one key with many records; verify large `K` without dropped pairs.
11. **Outer join:** unmatched preserved-side rows appear once with opposite columns `NULL`.
12. **Index state:** when right table updates, indexes reflect insert/update/delete at the right snapshot.
13. **Concurrency:** a single snapshot yields consistent results without mixing rowId/key versions.
14. **Spill and sort memory:** when dataset exceeds budget, output still matches baseline.

### 13.1. Property-Based Testing

Randomly generate small `L` and `R` with keys from a bounded domain, including duplicates and `NULL`. Run all three Java functions, sort results by `(leftId,rightId)`, and compare **multiset lists**. Use a fixed seed to reproduce failures and ensure unique row IDs.

An independent check can compute:

\[
K_{\text{expected}} =
\sum_{k\ne\mathrm{NULL}}
\operatorname{count}_L(k)\operatorname{count}_R(k)
\]

Matching counts **alone are not enough** to prove every pair is right; compare result IDs as well.

## 14. Checklist Before Finalizing a Join Plan

```text
Logical result: INNER/LEFT/RIGHT/FULL/SEMI/ANTI or range join?
Are join predicate and equality/collation/types exact?
How must NULL and duplicate rows be handled?
Grain/key uniqueness of both inputs and expected fan-out:
Filters/projections applicable before the join:
N, M, K, row width, page counts, and actual key distribution:
Available indexes, selectivity, and covering/clustered access:
Is data already ordered by join key? Does sorting add cost?
Expected bytes for hash build side and spill risk:
Is nested-loop outer rows × index lookups viable?
Can merge duplicate groups exceed memory?
Skew/heavy hitters and partitions/parallel workers:
Stats/EXPLAIN: estimated vs. actual rows, loops, BUFFERS:
Peak memory, temp I/O, network shuffle, CPU, p95/p99:
Are AoS/SoA, validity bitmaps, and rowId mappings synchronized?
Same snapshot and same result multiset when benchmarking?
Do output count/bytes dominate the whole pipeline?
Break-even point and conditions requiring re-benchmarking:
```

**Practice Exercise.** A sales analytics system has two sets: `purchases` and `promotions`. After date filtering, `purchases` has 300,000 rows and `promotions` has 12,000 rows; `campaign_id` on both sides is **non-unique**. Some campaigns appear thousands of times. The goal is to find matching pairs, while a separate report only needs purchase counts per campaign.

1. Distinguish "listing every pair" from "counting purchases per campaign." When must you emit the Cartesian product of duplicate-key groups, and when can you pre-aggregate?
2. Design three plans: simple nested-loop, hash join building `promotions`, and sort-merge join. State CPU, memory, I/O, and output costs.
3. For a campaign with 2,000 purchase rows and 3,000 promotion rows, compute `K` for that campaign alone. Explain why choosing hash or merge does not make those output pairs disappear.
4. If `promotions` has an index on `campaign_id`, evaluate index nested-loop with 15 filtered purchases vs. 300,000 purchases.
5. Using the block nested-loop formula in Section 3, compute I/O for the `600` and `40` page example with `100` buffer pages, then compare swapping the outer side.
6. Write a Java 17 or SQL test with 2×2 duplicate keys, `NULL` on both sides, and an unmatched key; verify bag semantics.
7. Explain the bug if `campaignId[]` is sorted alone without `purchaseRowId[]` in an SoA layout.
8. Using PostgreSQL in a test environment, inspect `EXPLAIN (ANALYZE, BUFFERS)` and record estimated vs. actual rows, loop count, and spill/temp usage; propose hypotheses if the plan differs from expectations.
9. Propose a deployment decision with guardrails for correctness, peak memory, latency, output bytes, and when to re-benchmark.

**Conclusion:** **Nested-loop, hash join, and sort-merge join are three physical strategies** for executing the relational join described by a query. Nested-loop is flexible and strong when the outer set is small or indexed; hash join fits many large equijoins when the build side fits in memory; sort-merge exploits ordering and sequential scans, while requiring full handling of duplicate-key groups. Every strategy must preserve `NULL`, multiset multiplicity, join type, and row identity. Choose using cardinality, key distribution, indexes, memory, I/O, and **measured results**, and only then decide whether to tune SoA, cache locality, batching, or SIMD. Proper query optimization starts from **data contracts and result shape**, not algorithm names.
