# DISTINCT and Deduplication Cost on Large Datasets

## Lesson Objectives

`DISTINCT` removes duplicate rows from query results. On a small table, this operation is straightforward. On tens or hundreds of millions of rows, the DBMS must determine which values match, retain one representative per group, and potentially sort or build a large hash structure. CPU, memory, and temporary I/O costs can therefore become the most expensive part of the query.

Within the **Sorting and Aggregation** chapter of the **DATABASE_PERFORMANCE** module, this lesson analyzes the semantics of `DISTINCT`, sort-based and hash-based deduplication strategies, `DISTINCT ON`, window functions, and alternative query patterns. The module teaches database performance optimization grounded in workload measurement, execution plans, statistics, and data access mechanics; therefore, you must measure deduplication cost across the whole query, identify the true business keys, and inspect the impact on both read and write workloads.

After this lesson, you will be able to:

- Precisely identify which rows qualify as duplicates based on the `SELECT DISTINCT` expression list.
- Explain two common strategies: sort-then-deduplicate and hash-based aggregation.
- Read `Sort`, `Unique`, `HashAggregate`, memory metrics, and spills in execution plans.
- Choose among `DISTINCT`, `DISTINCT ON`, `ROW_NUMBER()`, `EXISTS`, `GROUP BY`, and `UNION ALL` according to result requirements.
- Evaluate the role of indexes, row width, statistics, and concurrency.
- Verify changes using row counts, timings, buffers, temporary I/O, and result correctness.

## 1. How Does DISTINCT Remove Duplicate Rows?

`SELECT DISTINCT` returns unique rows across **the entire list of selected expressions**. It has no inherent knowledge of the table's business key, nor does it automatically pick the latest record in each group.

For example, the `orders` table contains multiple orders for the same customer:

```sql
SELECT DISTINCT customer_id
FROM orders;
```

This query returns each `customer_id` once. However, if `order_id` is also selected:

```sql
SELECT DISTINCT customer_id, order_id
FROM orders;
```

two rows are considered duplicates only if both `customer_id` and `order_id` match. If `order_id` is a unique key, `DISTINCT` eliminates virtually no rows and merely adds processing overhead.

### 1.1. DISTINCT Is Not "One Row per Key"

Suppose you need the latest order for each customer. The following statement does not satisfy that requirement:

```sql
SELECT DISTINCT customer_id, status, created_at
FROM orders;
```

It only removes rows sharing all three values. A customer with multiple orders having different timestamps or statuses still appears multiple times. To pick a representative record by business rules, you must define a priority order—such as latest timestamp and an order ID tie-breaker.

### 1.2. NULLs and Equivalence Comparisons

During deduplication, rows sharing the same pattern of NULL values are grouped together as duplicates. For example:

```sql
SELECT DISTINCT region
FROM customers;
```

If many customers have `region IS NULL`, the result contains only a single NULL row. This differs from a standard `NULL = NULL` comparison expression, which does not evaluate to TRUE under SQL three-valued logic.

For string data, how two values are judged equivalent also depends on data type and collation. Case-insensitive or accent-insensitive collations may treat distinct byte sequences as equal according to that collation's rules. When tuning or changing collations, verify that deduplication semantics do not change unintentionally.

### 1.3. DISTINCT Does Not Guarantee Result Order

Without `ORDER BY`, the returned row order is not guaranteed. The plan might use hash aggregation, sorting, or another access path; an order observed in one run is not a guarantee for future runs.

If the application needs a stable order, explicitly specify `ORDER BY` with enough keys to break ties. Never rely on PostgreSQL happening to use `Sort` for deduplication and assume results will always arrive in that order.

## 2. Why Is DISTINCT Expensive on Large Datasets?

To deduplicate, the DBMS must compare or look up previously seen values. If a query reads N rows and there are only D distinct values, the engine still must process input rows to determine which rows belong to already-seen groups, unless a specialized access path significantly curtails the work.

Contributing factors include:

- **Input row count (N):** the more rows examined, the higher the CPU and data read cost.
- **Number of distinct values (D):** affects the number of groups held in a hash structure or elements processed after sorting.
- **Row width:** comparing and storing many columns—especially long strings or complex expressions—increases CPU and memory usage.
- **Data type and collation:** some comparisons or string normalizations cost significantly more than integer comparisons.
- **Available memory:** sort/hash structures may exceed memory limits and fall back to temporary storage.
- **Filter selectivity:** discarding rows before deduplication shrinks the volume needing processing.
- **Input order:** data already ordered by the deduplication keys can avoid a separate sort step.

You cannot judge query cost from duplication ratio alone. A table with hundreds of millions of rows and only a few thousand distinct values may still require scanning huge amounts of input data to identify those groups.

## 3. Two Common Deduplication Strategies

PostgreSQL can use different physical strategies to execute `DISTINCT`. Two common plan shapes are sort combined with `Unique`, or hash-based aggregation. Other DBMSs have their own node names and mechanisms.

### 3.1. Sort Then Deduplicate

One approach is sorting rows by the expressions to deduplicate. Once identical rows are adjacent, the executor keeps just one representative row from each contiguous group.

```text
Unique
  -> Sort
       Sort Key: customer_id
       -> Scan orders
```

For N rows, general sorting typically has roughly (O(N \log N)) cost. After sorting, the `Unique` step scans sequentially to discard consecutive duplicates. If input already arrives ordered by matching keys from an index or downstream node, the DBMS can shrink or eliminate the sort step.

Sorting requires memory for intermediate data. If limits are exceeded, PostgreSQL may write sorted runs to disk and merge them. The plan typically displays `Sort Method: external merge` and `Disk` size; `BUFFERS` output may show temp reads/writes.

### 3.2. Hash-Based Aggregation

Another approach uses a hash table keyed by the expressions to deduplicate. Reading row by row, the executor probes the hash table; if the key exists it discards the row, otherwise it inserts a new group.

```text
HashAggregate
  Group Key: customer_id
  -> Scan orders
```

For `SELECT DISTINCT customer_id`, PostgreSQL can use `HashAggregate` with `customer_id` as the group key. Expected cost is roughly linear in input rows when hashing performs well, though memory requirements grow with group count and key width. When the hash table exceeds memory, the executor may split into batches and use temporary disk; output can display `Batches`, `Memory Usage`, and `Disk Usage`.

### 3.3. Comparing Sort and Hash

| Criterion | Sort + Unique | HashAggregate |
|---|---|---|
| Mechanism | Sort by keys then discard adjacent duplicates | Track seen keys in a hash table |
| Typical cost | Sort uses CPU and may spill; Unique scans sequentially | Fast hash lookups when fitting, but needs memory for groups |
| Can leverage input order | Yes; index or pre-sorted node can avoid sort | Does not require ordered input |
| Risk under memory pressure | External sort and temp I/O | Multiple batches or disk spill |
| Ordered output | Sort produces internal order, but does not replace `ORDER BY` guarantee | Order not guaranteed |

No single algorithm is best in all scenarios. The optimizer weighs estimated row counts, group counts, sort/hash costs, available ordering, and memory settings. Read actual plans instead of forcing algorithms by rule of thumb.

## 4. Reading EXPLAIN to Identify Deduplication Cost

In PostgreSQL, use `EXPLAIN` to view the estimated plan. `EXPLAIN (ANALYZE, BUFFERS)` executes the query and reports actual row counts, timings, and buffer statistics:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT DISTINCT customer_id
FROM orders
WHERE status = 'PAID';
```

### 4.1. Common Nodes and Fields

| Node/Field | Analytical Meaning |
|---|---|
| `HashAggregate` | Deduplicates by grouping via a hash table |
| `Sort` | Sorts data by keys; inspect sort method and space used |
| `Unique` | Eliminates adjacent duplicates from compatibly ordered input |
| `Group Key` | Expressions defining a unique group |
| `Sort Key` | Expressions used for sorting |
| `actual rows` | Actual output rows produced by the node |
| `loops` | Number of times the node executed |
| `Sort Method` | E.g., `quicksort`, `external merge`, or other version-specific method |
| `Memory Usage` / `Disk Usage` | Memory or temporary storage reported by the node |
| `Batches` | Batch count of the hash operation; >1 batch indicates the hash did not fit wholly in memory |
| `Buffers` | Shared/local/temp buffer activity per output |
| `Planning Time` / `Execution Time` | Planning and execution durations for the measured run |

### 4.2. Identifying Sort Spills

Illustrative output example:

```text
Unique
  -> Sort
       Sort Key: customer_id
       Sort Method: external merge  Disk: 64000kB
       -> Seq Scan on orders
            Filter: (status = 'PAID')
```

`external merge` indicates the sort wrote temporary runs to disk. Investigate this if sorting dominates execution time. Check input row count, key/row width, `work_mem`, temp reads/writes, and concurrency. Do not raise `work_mem` the moment you see a spill without calculating total memory demand across concurrent queries.

### 4.3. Identifying Hash Spills

Illustrative output example:

```text
HashAggregate
  Group Key: customer_id
  Batches: 8
  Memory Usage: 4096kB
  Disk Usage: 32768kB
  -> Seq Scan on orders
       Filter: (status = 'PAID')
```

Multiple batches and `Disk Usage` show that hash aggregate spilled to temporary storage. Inspect actual group count, key width, input row count, and memory limits. If estimated groups are far lower than actuals, inspect statistics and data skew.

The numbers in these examples merely illustrate how to read output, not target thresholds for every system.

## 5. Reducing Data Before Deduplication

Usually, shrinking the input row count is the most direct way to cut deduplication cost, provided business results remain identical.

Example needing a list of customers with paid orders during a month:

```sql
SELECT DISTINCT customer_id
FROM orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-01 00:00:00';
```

Status and time predicates restrict the input set prior to deduplication. A workload-appropriate index—such as a B-tree on `(status, created_at, customer_id)` or another layout based on selectivity and related queries—may help. There is no universal optimal column order; inspect the plan, rows read, and write overhead.

### 5.1. How Can Indexes Help?

A B-tree ordered by the deduplication key can supply pre-sorted input, enabling a `Unique` plan without a dedicated sort node. For a query filtering by status and listing customers, a composite index can be considered:

```sql
CREATE INDEX idx_orders_status_customer
ON orders (status, customer_id);
```

When `status` is fixed by equality, entries within that index slice are ordered by `customer_id`. However, the engine may still read many index entries to identify every distinct customer. An index does not automatically guarantee skipping all duplicates or beating sequential scan + hash aggregate.

If the query adds a time filter, evaluate column placement and range scan behavior. For instance, `(status, created_at, customer_id)` filters time well yet does not supply global `customer_id` order across the time range; `(status, customer_id, created_at)` provides customer ordering yet may inspect more entries for the time filter. Choose based on workload and actual plans.

### 5.2. Filtering Before Joining

If `DISTINCT` is used to eliminate duplicates introduced by a join, check whether inputs can be reduced or the join type changed. For example, if you only need customers with at least one paid order, `EXISTS` expresses the intent directly:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

Compared to joining all orders and applying `DISTINCT`, `EXISTS` lets the optimizer use a semi-join and stop searching once one matching row is found where appropriate. More importantly, it makes clear the application cares only about existence, not every customer-order pair.

Never use `DISTINCT` to paper over a broken join condition. If a table is expected to have one row per `customer_id` but actually has many, check unique constraints and join predicates. Trailing deduplication can mask data or modeling bugs while still paying heavy execution costs.

## 6. Picking a Representative Record: DISTINCT ON and Window Functions

Many tasks labeled "deduplication" actually require selecting one row by priority—such as the newest record, active status, or highest event version.

### 6.1. DISTINCT ON in PostgreSQL

PostgreSQL provides `DISTINCT ON`, which keeps the first row for each group of expressions. Example fetching the latest event per customer:

```sql
SELECT DISTINCT ON (customer_id)
       customer_id,
       event_id,
       event_type,
       created_at
FROM customer_events
ORDER BY customer_id, created_at DESC, event_id DESC;
```

Key rules to remember:

- `DISTINCT ON (customer_id)` defines the group needing one representative row.
- `ORDER BY` determines which row is considered first in each group.
- `DISTINCT ON` expressions must match the leading `ORDER BY` expressions per PostgreSQL rules.
- `event_id DESC` acts as a tie-breaker so results stay deterministic when multiple events share `created_at`.
- `DISTINCT ON` is a PostgreSQL extension, not standard SQL portable across all DBMSs.

Omitting `ORDER BY` or leaving ordering ambiguous makes the retained row non-deterministic. Do not use `DISTINCT ON` as shorthand for `SELECT DISTINCT` when the goal is simply removing completely identical rows.

A B-tree can support this ordering:

```sql
CREATE INDEX idx_customer_events_latest
ON customer_events (customer_id, created_at DESC, event_id DESC)
INCLUDE (event_type);
```

The index can help supply matching order and payload columns. Yet depending on data distribution, row counts, visibility, and access cost, the optimizer may still pick another plan. With extensive history per customer, scanning entries to find the first row of each group still incurs cost; do not assume an index automatically jumps over all duplicates.

### 6.2. ROW_NUMBER() When Flexibility Is Needed

Window functions suit cases requiring multi-criteria selection or retaining ranking metadata:

```sql
WITH ranked_events AS (
    SELECT
        customer_id,
        event_id,
        event_type,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, event_id DESC
        ) AS rn
    FROM customer_events
)
SELECT customer_id, event_id, event_type, created_at
FROM ranked_events
WHERE rn = 1;
```

`ROW_NUMBER()` numbers rows within each partition in the specified order. `rn = 1` keeps one row. If all tied rows at the newest timestamp must be kept, consider `RANK()` or `DENSE_RANK()` and specify business rules explicitly.

Window functions may require sorting by partition key and sort order. On large datasets, inspect `WindowAgg`, `Sort`, input row counts, and temp I/O. Do not assume window functions are always faster than `DISTINCT ON`; benchmark both in PostgreSQL when they produce identical required output.

## 7. Alternatives and When to Use Them

| Goal | Usually Appropriate Construct | Performance/Semantic Notes |
|---|---|---|
| Remove identical rows across all selected columns | `SELECT DISTINCT ...` | Must evaluate every expression in the select list |
| Pick one row per group by priority in PostgreSQL | `DISTINCT ON (...)` | Must specify `ORDER BY` and tie-breaker keys |
| Select/rank rows per group with flexible rules | `ROW_NUMBER()` | May require sort and WindowAgg |
| Check only whether related rows exist | `EXISTS` | Enables semi-join, avoiding unnecessary row multiplication |
| Compute aggregates per group | `GROUP BY` with aggregates | Use when `COUNT`, `SUM`, `MIN`, `MAX`, or group values are needed |
| Combine result sets without deduplicating | `UNION ALL` | Avoids the global deduplication step of `UNION` |
| Combine result sets and remove duplicates | `UNION` | Incurs deduplication cost across combined results |
| Prevent duplicates at write time | `UNIQUE` constraint/index | Protects data integrity instead of relying solely on read queries |

### 7.1. DISTINCT vs. GROUP BY

If only a list of unique groups is needed:

```sql
SELECT customer_id
FROM orders
GROUP BY customer_id;
```

generally produces the same result semantics as:

```sql
SELECT DISTINCT customer_id
FROM orders;
```

Do not switch to `GROUP BY` expecting it to always be faster. Optimizers can often compile both into similar physical plans. Use `GROUP BY` when aggregates are involved or when grouping better communicates the model.

### 7.2. COUNT(DISTINCT)

`COUNT(DISTINCT customer_id)` counts distinct values while ignoring NULLs per `COUNT` rules:

```sql
SELECT COUNT(DISTINCT customer_id)
FROM orders
WHERE status = 'PAID';
```

This can be expensive on large datasets because the engine must identify distinct values before counting. Inspect the plan and aggregate implementation. Do not rewrite to `COUNT(*)` over a subquery without verifying NULL handling and equivalence.

### 7.3. UNION vs. UNION ALL

`UNION` deduplicates across the combined result set; `UNION ALL` preserves all rows. If the two sources are guaranteed disjoint or duplicates are acceptable, `UNION ALL` avoids unnecessary deduplication.

```sql
-- Keep all rows from both sources
SELECT customer_id FROM active_customers
UNION ALL
SELECT customer_id FROM archived_customers;
```

Only switch `UNION` to `UNION ALL` after confirming deduplication is unnecessary. If both sources can contain the same customer and each customer must appear once, changing it alters correctness.

## 8. When Duplicates Should Be Prevented Upfront

If business rules dictate a key may appear only once, consider enforcing that rule with a `UNIQUE` constraint or unique index instead of repeatedly deduplicating on every read query.

For example, each external source may import only one event per source event ID:

```sql
CREATE TABLE imported_events (
    source_name text NOT NULL,
    source_event_id text NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(),
    payload jsonb NOT NULL,
    CONSTRAINT uq_imported_event
        UNIQUE (source_name, source_event_id)
);
```

When ingesting potentially repeated payloads, PostgreSQL supports `ON CONFLICT`:

```sql
INSERT INTO imported_events
    (source_name, source_event_id, payload)
VALUES
    ('partner_a', 'evt-1001', '{"type":"created"}'::jsonb)
ON CONFLICT (source_name, source_event_id) DO NOTHING;
```

A unique constraint ensures correctness under concurrent writes while checking duplicate keys at write time. However, it increases `INSERT` and `UPDATE` overhead as well as index storage. If duplicate records must be preserved for auditing or reprocessing, do not discard them arbitrarily at the write layer.

## 9. Memory, Spills, and Concurrency

### 9.1. work_mem Is Not a Per-Query RAM Limit

In PostgreSQL, `work_mem` is the base memory budget for certain sort and hash operations before spilling to temporary storage. It applies per operation, not as a single cap for an entire query or server. A query with multiple sort/hash nodes, parallel workers, or many concurrent sessions can consume many multiples of `work_mem`.

`hash_mem_multiplier` (in supported PostgreSQL versions) scales the hash memory budget relative to `work_mem`. Before changing it, verify version, node types, and concurrency. Raising global settings excessively can exhaust RAM when multiple heavy queries run together.

### 9.2. Grounded Approach to Resolving Spills

When seeing sorts or hashes spill to temporary disk:

1. Identify the spilling node and input row count.
2. Check whether early filtering, projection narrowing, or row reduction can happen before deduplication.
3. Check whether statistics misestimate group count or data width.
4. Confirm whether the spill actually dominates runtime via temp I/O and node timings.
5. Test memory adjustments at session or test-workload scope, measuring both single queries and concurrent load.
6. Check total memory consumption and neighboring queries afterward.

Increasing memory can eliminate spills, yet it cannot fix a query processing far too many unnecessary rows. When N is massive, shrinking inputs or re-expressing business logic often yields larger gains.

## 10. Workflow for Optimizing DISTINCT on Large Datasets

**Step 1 — Define what "duplicate" means.** Specify business keys, expressions to distinguish, NULL handling, collation, and whether any row or a priority-ordered row is required.

**Step 2 — Capture a baseline.** Run `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate environment. Record input/output row counts, sort/hash/unique nodes, timings, CPU, buffers, temp reads/writes, and workload p95/p99 latency.

**Step 3 — Look for input reduction opportunities.** Check filters, partition pruning, join conditions, and columns passed into deduplication. Verify filter pushdown preserves semantics.

**Step 4 — Choose the right query construct.** Use `DISTINCT` for unique select-list rows; `DISTINCT ON` or `ROW_NUMBER()` for representative selection; `EXISTS` for existence checks; `UNION ALL` when cross-source deduplication is unneeded.

**Step 5 — Evaluate indexes.** Check whether existing indexes can aid filtering or supply input ordered by the deduplication key. Account for index entry reads, heap fetches, size, and write cost.

**Step 6 — Check memory and spills.** Inspect `Sort Method`, `Disk Usage`, `Batches`, temp buffers, and group counts. Test controlled memory adjustments if data confirms spills are the bottleneck.

**Step 7 — Verify result correctness.** Compare before/after result sets, including NULLs, ties, and duplicate keys. For representative-row queries, confirm tie-breaking rules.

**Step 8 — Re-measure under representative load.** Compare timings, p95/p99, throughput, CPU, I/O, temp spills, memory, and write latency. Repeat across varying selectivities and concurrency levels.

**Step 9 — Decide based on total workload.** Keep changes when business results remain equivalent and benefits outweigh index maintenance, memory, write, and operational costs.

## 11. Common Misconceptions

- **"DISTINCT deduplicates by the table's primary key."** It deduplicates across all expressions in the select list.
- **"DISTINCT picks the newest row."** It has no temporal selection rule; use `DISTINCT ON` with `ORDER BY` or a window function.
- **"Adding DISTINCT automatically sorts results."** Output order is never guaranteed without `ORDER BY`.
- **"Hash is always faster than sort."** Hashing can consume heavy memory and spill; sorting can leverage existing index order.
- **"Creating an index on the DISTINCT key is enough."** The engine may still read many index entries; benefit depends on filters, ordering, and data distribution.
- **"Higher work_mem is always better."** Memory multiplies across operations and concurrent sessions; excessive settings risk RAM exhaustion.
- **"GROUP BY is guaranteed faster than DISTINCT."** Both often compile to comparable physical plans.
- **"Replacing UNION with UNION ALL is always safe."** Only safe when business logic does not require removing duplicates across sets.
- **"DISTINCT fixes a bad join."** It can hide row-multiplication bugs from incorrect join keys or misunderstood one-to-many relationships.
- **"Heap or temp reads always mean physical disk reads."** Buffer statistics and OS cache must be examined together to assess actual I/O.

## 12. Checklist for Effective Deduplication

- [ ] Accurately defined the expressions or business key identifying duplicate rows.
- [ ] Determined whether a priority-ordered representative row or simply unique values are needed.
- [ ] Checked handling of NULLs, collation, and ties.
- [ ] Measured input row count and output group count.
- [ ] Inspected `Sort`, `Unique`, `HashAggregate` nodes and memory/disk/batch metrics.
- [ ] Checked whether filters can apply earlier while preserving semantics.
- [ ] Checked whether an index can assist filtering or input ordering.
- [ ] Considered `EXISTS`, `DISTINCT ON`, `ROW_NUMBER()`, `GROUP BY`, or `UNION ALL` for the exact goal.
- [ ] Inspected spills and concurrency before modifying `work_mem`.
- [ ] Verified correctness and performance before/after on representative data.
- [ ] Accounted for write cost, index size, and impact on other workloads.

## Conclusion

`DISTINCT` removes duplicate rows across all selected expressions. On large datasets, this process may require sorting or hashing, consuming CPU and memory, and potentially spilling temporary data to disk. Indexes can supply order or shrink inputs, but do not automatically eliminate all read and comparison costs.

Before tuning, define the exact meaning of duplicate. If you need the newest representative record, use `DISTINCT ON` or a window function with an explicit tie-breaker; if you only need existence checks, consider `EXISTS`; if cross-source deduplication is unneeded, use `UNION ALL`. Read execution plans, measure sort/hash spills, and verify before/after results to pick the solution best suited to your overall workload.
