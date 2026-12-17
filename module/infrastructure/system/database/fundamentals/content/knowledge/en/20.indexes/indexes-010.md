# Insert, Update, Delete, and Storage Costs of Maintaining Indexes

An orders table holds millions of records. Adding indexes makes queries finding orders by customer faster, yet every time the application inserts a new order, changes status, or deletes an order, the DBMS must maintain the corresponding indexes. Creating too many indexes can slow down writes, increase WAL generation, consume cache, and bloat storage.

**An index is an auxiliary data structure for locating rows more efficiently.** It reduces the volume of data read for certain queries, in exchange for building, updating, storing, and maintaining that structure. Those costs occur throughout the entire lifecycle of the data, not only at index creation time.

This lesson belongs to the **Indexes** chapter of the **DATABASE_FUNDAMENTALS** module, connecting tables, keys, SQL, queries, transactions, storage, and DBMS operations. Examples use PostgreSQL; index types, maintenance algorithms, and statistics details may differ across DBMSs.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why indexes accelerate certain read queries yet increase `INSERT`, `UPDATE`, and `DELETE` costs.
2. Describe the cost components: CPU, I/O, WAL, locking, buffer cache, and storage space.
3. Explain B-tree page splits, HOT updates, MVCC, and index bloat in PostgreSQL.
4. Conceptually compare maintenance costs of B-tree, Hash, GIN, GiST, and BRIN.
5. Analyze the impact of composite, partial, expression, and covering indexes.
6. Measure table/index sizes and read index usage statistics in PostgreSQL.
7. Decide when to add, keep, replace, or consider removing an index.
8. Plan read/write performance testing and safe index maintenance.

## 2. Indexes Are Auxiliary Structures, Not Free Data

A table may store rows in a heap structure (as in PostgreSQL), while indexes store keys and location metadata for finding rows. For example, a B-tree index on `customer_id` helps find a customer's orders without scanning the whole table.

```mermaid
flowchart LR
    Q["Query by customer_id"] --> I["B-tree index"]
    I --> P["Tuple location / heap page"]
    P --> H["Heap table: order rows"]
    W["INSERT / UPDATE / DELETE"] --> H
    W --> I
```

On reads, the DBMS can leverage the index to skip irrelevant pages. On writes, table modifications typically entail updating one or more indexes. Thus, an index is both a **query optimization** and **a structure that must be maintained**.

### 2.1. What can an index help with?

- Quickly locating rows by key or filter predicate.
- Supporting `JOIN`s on keys.
- Supporting sorting or range queries with suitable B-trees.
- Enforcing uniqueness when tied to `UNIQUE`/`PRIMARY KEY` constraints.
- Supporting specialized query types such as text search, spatial data, or arrays.

### 2.2. What price does an index carry?

- Dedicated storage space for the index structure.
- CPU to create and maintain index entries.
- I/O and WAL whenever index pages change.
- Buffer cache shared among heaps, indexes, and other workloads.
- Locks/latches and synchronization when concurrent sessions update the same index region.
- `VACUUM`, `REINDEX`, backup, replication, and recovery overhead.

Not every index equals exactly one physical disk write per row. The DBMS can coalesce changes in buffers, use group commit, or flush multiple pages together; actual cost depends on index type, key distribution, cache, and workload.

## 3. Cost During INSERT

When inserting a new row, PostgreSQL generally needs to:

1. Create a new tuple in a heap page.
2. Check applicable constraints such as `NOT NULL`, `CHECK`, `FOREIGN KEY`, and `UNIQUE`.
3. Create an index entry in **every index applicable to that row**.
4. Write necessary WAL records to make changes recoverable.
5. Potentially update multiple index pages and trigger page splits if target pages lack space.

### 3.1. More indexes mean more structures to update

Suppose the `orders` table has:

- `PRIMARY KEY` on `order_id`.
- Index on `customer_id`.
- Index on `created_at`.
- Composite index on `(customer_id, created_at)`.
- Partial index for open orders.

Inserting a single new order may require creating entries in the PK, customer index, time index, composite index, and partial index if the row satisfies its predicate. Only one new row was added to the table, yet multiple auxiliary structures had to be updated.

A partial index stores only rows matching its predicate; thus rows outside the condition do not need an entry in that index. However, the DBMS still must evaluate the predicate to determine whether the row belongs to the index.

### 3.2. Unique indexes must check for duplicates

A `UNIQUE` index not only speeds up lookups but also ensures no two keys collide under the index's rules. On `INSERT`, the DBMS must verify whether the new value conflicts with existing values or concurrent transactions.

Under contention, one session may have to wait for another transaction to finish before knowing whether the `INSERT` violates uniqueness. This is a necessary cost to safeguard data integrity.

### 3.3. Page splits in B-trees

B-trees store keys in ordered pages. When inserting an entry into a nearly full page, the DBMS may have to **split the page**: dividing entries onto a new page and updating tree structures.

Page splits can:

- Allocate extra pages and write WAL.
- Modify parent pages or related index levels.
- Increase I/O and reduce locality.
- Cause an index to occupy more pages over time.

Monotonically increasing keys tend to concentrate inserts at the rightmost edge of the B-tree; randomly distributed keys insert across many different leaf pages. Each pattern has distinct contention and split behaviors, with no single pattern optimal for all workloads.

## 4. Cost During UPDATE

`UPDATE` can be cheap or expensive depending on **which columns change** and which index structures depend on them.

### 4.1. Updating unindexed columns

If `UPDATE` modifies only columns not referenced by any index key, `INCLUDE` column, expression, or predicate, PostgreSQL can use a **HOT update (Heap-Only Tuple)** when enough free space remains on the current heap page.

HOT updates create a new tuple version on the same heap page without creating new index entries across all indexes. Main conditions are that no index-referenced columns change and the new tuple fits on the same page; therefore HOT is not guaranteed for every `UPDATE`.

For example, if the only secondary index is on `customer_id`:

```sql
UPDATE orders
SET internal_note = 'Confirmed by phone'
WHERE order_id = 1001;
```

If `internal_note` is not referenced by any index and space exists on the heap page, PostgreSQL can perform a HOT update. If the page lacks space, or a modified column is referenced by an index, the DBMS may have to update indexes.

### 4.2. Updating indexed columns

If `customer_id`, `created_at`, or an `INCLUDE` column changes, affected indexes must reflect the new value. Conceptually, the DBMS must ensure the old key no longer points solely to the outdated version and insert entries matching the new value; physical details are managed per MVCC and index type.

Example:

```sql
UPDATE orders
SET customer_id = 205
WHERE order_id = 1001;
```

If the table has an index on `customer_id` and a composite index `(customer_id, created_at)`, both structures may require maintenance. Other indexes not depending on `customer_id` may avoid new entries if HOT conditions and related rules are satisfied.

### 4.3. Expression indexes and partial indexes also create dependencies

An index may not list a column directly yet still depend on it via an expression or predicate.

Example:

```sql
CREATE INDEX users_lower_email_idx
ON users ((lower(email)));

CREATE INDEX orders_open_created_idx
ON orders (created_at)
WHERE status = 'OPEN';
```

When `email` changes, the expression key `lower(email)` may change. When `status` flips between `OPEN` and `CLOSED`, the row can enter or exit the partial index. The DBMS must keep the exact indexed entry set accurate.

### 4.4. HOT updates and fillfactor

HOT updates help by reducing index maintenance. To preserve HOT opportunities, heap pages need room for new tuple versions. A table `fillfactor` below 100 leaves free space in pages during creation/rewrites, at the trade-off of needing more pages for the table.

Do not lower `fillfactor` by guesswork. Measure:

- HOT update ratio in table statistics.
- `UPDATE` frequency and modified columns.
- Heap size growth.
- I/O and write duration before/after.

Table `fillfactor` and B-tree index `fillfactor` are distinct settings serving different purposes.

## 5. Cost During DELETE and MVCC

In PostgreSQL, `DELETE` does not immediately erase tuples physically from the heap and every index. It marks tuples as deleted by the transaction; other concurrent transactions may still need old versions under MVCC visibility rules.

Once no active snapshot needs old versions, `VACUUM` can clean up dead tuples and make space reusable. In indexes, obsolete entries are also cleaned up during maintenance.

```mermaid
flowchart TD
    A["DELETE a row"] --> B["Tuple marked dead under MVCC"]
    B --> C["Older snapshots may still need version"]
    C --> D["VACUUM once version is no longer needed"]
    D --> E["Space becomes reusable"]
    E --> F["Pages usually remain in relation, not necessarily returned to OS"]
```

### 5.1. Why doesn't DELETE immediately shrink file size?

`DELETE` makes rows invisible to newer snapshots, yet pages and index entries can remain allocated until cleanup. After a normal `VACUUM`, freed space is marked reusable inside the relation; filesystem file size usually does not shrink immediately.

`VACUUM FULL` can rewrite the table and return space to the OS, but it takes strong locks and temporary space. It is a heavy maintenance operation, not a routine step after deletes.

### 5.2. Deleting many rows and indexes

When deleting large volumes of rows:

- Heap pages accumulate many dead tuples.
- Indexes can retain entries pointing to dead tuple versions.
- `VACUUM` must process both the heap and related indexes.
- Repeated delete-and-reload cycles can grow bloat and call for maintenance review.

Indexes do not automatically shrink when row counts drop. Monitor sizes, dead tuples, usage metrics, and appropriate `VACUUM`/`REINDEX` plans.

## 6. WAL and Write Amplification

A single `INSERT`/`UPDATE`/`DELETE` can modify a heap page and several index pages. PostgreSQL logs WAL records to ensure crash recovery for those changes.

**Write amplification** describes how a small logical change can trigger much larger physical/logical write volume across storage layers and structures. For instance, updating one row can:

- Write a new tuple version in the heap.
- Update one or more indexes.
- Generate WAL records for heap and index changes.
- Trigger page splits or page cleanup.
- Add work for checkpoints, background writer, and `VACUUM`.

There is no fixed write-amplification multiplier per index. It depends on index count, index types, key width, key distribution, splits, fillfactor, cache hit rates, and update patterns.

### 6.1. Indexes increase WAL

Each modified index page can emit WAL records. With many indexes, WAL generated by write workloads rises, impacting:

- WAL write bandwidth.
- WAL flush latency at commit.
- WAL archive storage and replication stream volume.
- Standby replay speed.
- Crash recovery or PITR work.

### 6.2. Index writes compete with read queries

Index pages and heap pages share the buffer cache. Many large indexes can push the active working set past RAM, evicting hot pages. Read queries that used to hit cache may start incurring cache misses and I/O.

A rarely used index still consumes disk and creates cache pressure; it is not free merely because applications seldom query it directly.

## 7. Index Storage Size

Index size depends on multiple factors:

- Entry count.
- Key width (e.g., UUID, long text, or many columns).
- Extra `INCLUDE` columns.
- Index structure and internal pages.
- `fillfactor` and reserved free space.
- Page splits, dead entries, and bloat.
- Index type: B-tree, GIN, GiST, BRIN, and Hash have different footprints.

### 7.1. Why do wide keys inflate indexes?

A B-tree index stores keys for comparison and locating entries, plus tuple pointers. Multi-column keys or long text make each entry larger; pages hold fewer entries, and the tree can require more pages.

Adding `INCLUDE` columns enables covering queries, yet extra payload occupies space and raises write costs. `INCLUDE` columns do not participate in B-tree search order, though they remain stored in leaf tuples and must be maintained on changes.

### 7.2. Partial indexes reduce entry counts

Partial indexes store only rows matching a predicate:

```sql
CREATE INDEX orders_open_created_idx
ON orders (created_at)
WHERE status = 'OPEN';
```

If only 5% of orders are `OPEN`, this index can be vastly smaller than an index over all `created_at` values. When a row transitions away from `OPEN`, its entry leaves the partial index; when a row becomes `OPEN`, an entry must be inserted.

### 7.3. Composite indexes and column order

A composite index `(customer_id, created_at)` supports queries filtering `customer_id` and further filtering/sorting `created_at`. It does not necessarily replace a standalone `created_at` index for queries filtering solely by time without `customer_id`.

Avoid creating single-column indexes, composite indexes, and overlapping variants without proving each structure serves distinct workloads. Duplicate or redundant indexes inflate storage and write overhead with little read gain.

## 8. Costs by Index Type in PostgreSQL

Different index types have distinct structures and maintenance costs. Choose based on real query operators, not because one type sounds "faster."

| Index type | Queries commonly supported | Write / storage characteristics |
|---|---|---|
| **B-tree** | Equality, ranges, `ORDER BY`, suitable prefixes | Matching rows typically get entries; page splits, tree balancing, composite keys, and wide entries raise cost |
| **Hash** | Equality comparisons | Built for equality; lacks range/order support of B-tree; still incurs entries and WAL |
| **GIN** | Arrays, JSONB, full-text, multi-element rows | One row can generate many key entries; indexes can be large and expensive to update; uses pending list/`fastupdate` depending on settings |
| **GiST** | Spatial, ranges, specialized operator searches | Cost depends on operator class, tree layout, and overlap; no single uniform cost across types |
| **BRIN** | Large tables with physical page-range correlation, e.g., ascending timestamps | Usually tiny with far fewer entries; stores block-range summaries, may require heap rechecks and degrades if data scatters |

### 8.1. B-tree

B-tree is the common default for keys, equality, and ranges. It updates leaf pages when keys change and occasionally splits pages. Larger indexes can require extra tree levels, increasing page accesses.

### 8.2. GIN

GIN fits when one row contains multiple independently searchable elements, such as text tokens, array elements, or JSONB keys/values. One row can spawn many posting/index entries, making writes and storage heavier than single-value B-trees.

PostgreSQL GIN provides `fastupdate` and a pending list to batch modifications before merging into the main tree. This can speed up `INSERT`s in some workloads, yet the pending list must be cleaned up; if cleanup occurs mid-query or maintenance, latency can spike. Evaluate against write and query patterns.

### 8.3. BRIN

BRIN stores summaries per block range, staying very compact on huge tables correlated with physical order. New inserts can widen range summaries; random updates degrade summary selectivity and increase pages to recheck.

### 8.4. Partial and expression indexes

Partial indexes shrink stored rows using a predicate. Expression indexes store computed values such as `lower(email)`. Both can shrink size or serve specialized queries, yet relevant `INSERT`/`UPDATE` statements must evaluate predicates/expressions and keep entries synchronized.

## 9. PostgreSQL Example: Adding Indexes and Measuring Costs

This lab creates an events table and compares sizes before and after adding indexes. Run only in a learning database. Do not use production schemas or data for examples.

### 9.1. Create table and data

```sql
CREATE SCHEMA index_cost_lab;

CREATE TABLE index_cost_lab.events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    payload TEXT NOT NULL
);

INSERT INTO index_cost_lab.events
    (account_id, occurred_at, status, payload)
SELECT
    (g % 10000)::BIGINT,
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
        + g::DOUBLE PRECISION * INTERVAL '1 second',
    CASE WHEN g % 5 = 0 THEN 'OPEN' ELSE 'CLOSED' END,
    repeat('x', 100)
FROM generate_series(1, 200000) AS gs(g);

ANALYZE index_cost_lab.events;
```

The table already has a PK on `event_id`, so one index exists. Record initial sizes:

```sql
SELECT
    pg_size_pretty(
        pg_relation_size('index_cost_lab.events'::regclass)
    ) AS heap_size,
    pg_size_pretty(
        pg_indexes_size('index_cost_lab.events'::regclass)
    ) AS all_indexes_size,
    pg_size_pretty(
        pg_total_relation_size('index_cost_lab.events'::regclass)
    ) AS total_size;
```

### 9.2. Add indexes and measure again

```sql
CREATE INDEX events_account_idx
ON index_cost_lab.events (account_id);

CREATE INDEX events_account_time_idx
ON index_cost_lab.events (account_id, occurred_at DESC);

CREATE INDEX events_open_time_idx
ON index_cost_lab.events (occurred_at)
WHERE status = 'OPEN';
```

Measure again:

```sql
SELECT
    pg_size_pretty(
        pg_relation_size('index_cost_lab.events'::regclass)
    ) AS heap_size,
    pg_size_pretty(
        pg_indexes_size('index_cost_lab.events'::regclass)
    ) AS all_indexes_size,
    pg_size_pretty(
        pg_total_relation_size('index_cost_lab.events'::regclass)
    ) AS total_size;
```

Index size rises because three additional structures exist. `pg_relation_size` measures the main heap relation here; `pg_indexes_size` measures total index footprint on the table; `pg_total_relation_size` includes table, indexes, and related forks such as TOAST if present.

### 9.3. Inspect per-index sizes

```sql
SELECT
    indexrelname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
WHERE schemaname = 'index_cost_lab'
  AND relname = 'events'
ORDER BY pg_relation_size(indexrelid) DESC;
```

`idx_scan`, `idx_tup_read`, and `idx_tup_fetch` are cumulative statistics since stats were reset/initialized. `idx_tup_fetch` reflects heap fetches from index scans and is not simply a count of every row returned to applications across all plan types. A newly created unqueried index may show `idx_scan = 0`; that alone does not prove it is useless in other workloads or constraints.

### 9.4. Observe UPDATE costs

Try updating an unindexed column:

```sql
UPDATE index_cost_lab.events
SET payload = repeat('y', 100)
WHERE event_id BETWEEN 1000 AND 5000;
```

Then try updating an indexed column:

```sql
UPDATE index_cost_lab.events
SET account_id = account_id + 100000
WHERE event_id BETWEEN 1000 AND 5000;
```

The second update must maintain indexes containing `account_id`, including both single-column and composite indexes. Actual HOT update eligibility also depends on remaining page space and other indexes; never infer solely from column names.

### 9.5. Inspect table statistics

```sql
SELECT
    relname,
    n_tup_ins,
    n_tup_upd,
    n_tup_hot_upd,
    n_tup_del,
    n_dead_tup
FROM pg_stat_user_tables
WHERE schemaname = 'index_cost_lab'
  AND relname = 'events';
```

`n_tup_hot_upd` reports recorded HOT updates; compare against `n_tup_upd` to observe the share of updates avoiding new index entries. Statistics may lag slightly and reflect resets, autovacuum, or concurrent activity.

### 9.6. Observe a read query

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, account_id, occurred_at
FROM index_cost_lab.events
WHERE account_id = 123
ORDER BY occurred_at DESC
LIMIT 20;
```

The query can use composite index `events_account_time_idx`. Compare row counts, buffers, timings, and plans before and after indexing. Do not see `Index Scan` and immediately declare victory: an index can add more write overhead and space than the read benefit the workload actually receives.

## 10. VACUUM, Bloat, and REINDEX

### 10.1. What is bloat?

**Bloat** is wasted or underutilized space inside heaps/indexes caused by dead row versions, page splits, free gaps, and update/delete churn. Bloat forces structures to span more pages than needed, causing:

- Larger disk usage and backups.
- More pages read for the same amount of live data.
- Greater cache pressure.
- Potentially slower scans and maintenance.

Bloat cannot be diagnosed accurately by a single universal ratio; inspect size, dead tuples, page density, and appropriate measurement tools.

### 10.2. VACUUM

`VACUUM` generally helps:

- Reclaim dead tuples no longer needed by active snapshots.
- Allow space reuse within the relation.
- Update the visibility map, aiding `Index Only Scan`.
- Prevent transaction ID wraparound under PostgreSQL's maintenance mechanism.

Normal `VACUUM` generally does not shrink relation files back to the OS filesystem after heavy deletes. It mainly enables internal space reuse inside the relation.

### 10.3. REINDEX

`REINDEX` rebuilds an index and can help when an index has substantial bloat or corruption. However, it consumes CPU, I/O, and temporary disk space; locking depends on variant and version.

`REINDEX CONCURRENTLY` reduces read/write blocking compared to regular `REINDEX`, at the cost of multiple phases, longer runtime, and extra temporary space; it cannot run inside a transaction block. It still generates heavy load and requires operational planning.

Never schedule rigid periodic `REINDEX` jobs without evidence of bloat or performance degradation.

## 11. Index Creation Costs and DDL Operations

Building an index on a large table must read data, sort or construct the structure, write index pages, and emit WAL. During the build, it competes for CPU, memory, and I/O with application workloads.

### 11.1. Regular CREATE INDEX

```sql
CREATE INDEX events_status_idx
ON index_cost_lab.events (status);
```

Regular index creation can block write operations on the table while building; reads can usually proceed. Review lock modes and PostgreSQL version when planning.

### 11.2. CREATE INDEX CONCURRENTLY

```sql
CREATE INDEX CONCURRENTLY events_status_concurrent_idx
ON index_cost_lab.events (status);
```

`CONCURRENTLY` allows `INSERT`/`UPDATE`/`DELETE` to continue during most build phases, yet requires multiple table scans and waiting for concurrent transactions. It takes longer and consumes more I/O and CPU; if it fails, it can leave an `INVALID` index needing inspection/cleanup.

`CREATE INDEX CONCURRENTLY` cannot run inside a transaction block. It is a production rollout option requiring monitoring, not a free index build.

### 11.3. DROP INDEX

Removing an index can lower write costs and free disk space, yet verify first:

- Does the index back a `PRIMARY KEY` or `UNIQUE` constraint?
- Do critical queries depend on it?
- Does it serve seasonal or infrequent yet vital workloads?
- Have usage statistics covered a sufficiently long, representative window?

`DROP INDEX CONCURRENTLY` reduces blocking, though it has limitations and cannot drop constraint-backed indexes arbitrarily. Never drop an index just because `idx_scan = 0` over a brief observation window.

## 12. Balancing Read and Write Costs

An index pays off when read savings exceed the maintenance costs it imposes on the overall workload.

| Workload characteristics | Design tendency |
|---|---|
| Many selective `SELECT`s, light writes | Can tolerate more well-targeted indexes |
| Continuous heavy `INSERT`s | Minimize redundant indexes, keep only truly needed ones |
| Frequent `UPDATE`s on indexed columns | Weigh index maintenance cost, HOT updates, and query redesign |
| Large batch `DELETE`/`UPDATE`s | Monitor dead tuples, vacuum, WAL, and bloat |
| Multi-column filter queries | Consider composite/partial indexes with right order and predicates |
| Queries fetching just a few columns | Consider `INCLUDE`/covering indexes, balancing write footprint |
| Huge historical tables correlated with time | Consider BRIN or partitioning if workload fits |

### 12.1. Do not index every column

Indexing every column can:

- Slow down `INSERT`s by maintaining many structures.
- Make `UPDATE`s costly when touching indexed columns.
- Inflate storage, backups, and replication traffic.
- Fragment cache capacity.
- Increase `VACUUM` and maintenance work.

Indexes should come from real queries, constraints, and business requirements.

### 12.2. Composite indexes instead of many single indexes?

A composite index can support multiple queries sharing leading column prefixes. For example, `(customer_id, created_at)` serves filtering by `customer_id` and a customer's date ranges. It does not automatically replace a `created_at` index for queries filtering solely by time without `customer_id`.

Inspect workloads and actual plans; do not keep both types merely because "it might help."

### 12.3. Covering indexes have trade-offs

An `INCLUDE` index adds columns to satisfy queries without fetching everything from the heap. It can reduce heap fetches and improve reads, yet:

- Enlarges leaf entries.
- Increases storage and cache footprint.
- Modifying `INCLUDE` columns can forfeit HOT updates and require index maintenance.
- Wide payload columns bloat indexes and increase build/backup costs.

Only add `INCLUDE` when critical queries clearly benefit.

## 13. Process for Deciding Whether to Keep or Drop an Index

1. Identify which queries and constraints the index serves.
2. Gather usage statistics across full workload cycles.
3. Measure `idx_scan`, tuples read/fetched, and individual index sizes.
4. Inspect `EXPLAIN` for critical queries prior to changing anything.
5. Estimate write impact with representative `INSERT`/`UPDATE`/`DELETE` loads.
6. Check duplicate or prefix-overlapping indexes, verifying differences in column order, predicates, `INCLUDE`, and uniqueness.
7. Verify constraint dependencies and administrative jobs.
8. If considering removal, test in staging or use a rollback-capable rollout plan.
9. Monitor latency, throughput, WAL, lock waits, cache, and application errors afterward.

A rarely used index is not automatically useless: it may support a rare critical query, uniqueness constraint, or operational job. Decisions must weigh role and removal risk.

## 14. Common Misunderstandings

| Misunderstanding | Accurate understanding |
|---|---|
| "Indexes only speed up SELECTs without affecting writes." | `INSERT`/`UPDATE`/`DELETE` must maintain applicable indexes for rows. |
| "Each index slows INSERT by exactly one I/O." | Costs include CPU, WAL, page updates, cache, and possible page splits; no fixed constant applies. |
| "Updating unindexed key columns is always HOT." | Also depends on `INCLUDE`, expressions, predicates, and free space on the heap page. |
| "After DELETE, the index file shrinks immediately." | MVCC and `VACUUM` must clean entries; relation space typically becomes reusable internally rather than returning to OS at once. |
| "Indexes are large solely because of row counts." | Key width, `INCLUDE`, structure, `fillfactor`, page splits, and bloat all contribute. |
| "Partial indexes have zero write overhead." | They only omit entries outside the predicate; DBMS still evaluates predicates and maintains entries entering/leaving the subset. |
| "Covering indexes only add read benefits." | They increase size and write cost; updating `INCLUDE` columns can block HOT updates. |
| "REINDEX is a risk-free maintenance operation." | It consumes I/O/CPU/disk space and may take locks; it requires planning. |
| "`idx_scan = 0` means it can be safely dropped." | Check observation window, resets, constraints, rare workloads, and operational roles. |
| "CREATE INDEX CONCURRENTLY creates no load." | It reduces write blocking yet can require extra scans, duration, and system resources. |

## 15. Applied Exercises

### Exercise 1. INSERT cost

A table has a `PRIMARY KEY` and four secondary indexes. A new row satisfies predicates of three secondary indexes. List the structures requiring maintenance and at least three types of costs that may arise.

### Exercise 2. HOT update

A table has a B-tree index on `account_id`. An `UPDATE` modifies only `description`. Why can PostgreSQL use a HOT update? State two conditions preventing HOT.

### Exercise 3. Partial index

A table has 10 million orders, with only 4% `OPEN`. Compare a full-table index on `created_at` against a partial index holding only `OPEN` orders. Which costs does the partial index reduce, and what cost remains when order status changes?

### Exercise 4. DELETE and VACUUM

After deleting 50% of rows, `pg_total_relation_size` barely drops immediately. Explain why and distinguish regular `VACUUM` from `VACUUM FULL`.

### Exercise 5. Covering index

A query filters by `customer_id` and selects `status` and `created_at`. Propose a B-tree index with `INCLUDE`. State at least two trade-offs.

### Exercise 6. Deciding to drop an index

An index shows `idx_scan = 0` over 24 hours. Should it be dropped immediately? List checks required before deciding.

<details>
<summary>Suggested Answers</summary>

**Exercise 1.** The DBMS maintains the heap, the `PRIMARY KEY` index, and the three secondary indexes whose predicates the row satisfies. Costs may include CPU to build/compare entries, WAL for heap/index pages, I/O and page splits, cache footprint, and uniqueness/constraint checks.

**Exercise 2.** Because `description` is not referenced by any index and space remains on the same heap page, PostgreSQL can write the new tuple version on that page without updating indexes. HOT will not happen if the page lacks space or if `UPDATE` changes a column used in an index key, `INCLUDE`, expression, or predicate.

**Exercise 3.** The partial index holds only ~4% `OPEN` rows, so it can be smaller, reducing storage/cache pages and maintenance overhead for `CLOSED` rows outside the index. When status changes `CLOSED` → `OPEN`, an entry must be added; `OPEN` → `CLOSED` requires removing/marking the entry. Predicates still must be evaluated.

**Exercise 4.** `DELETE` marks tuples dead under MVCC; entries and pages are cleaned only once no snapshot needs old versions and `VACUUM` runs cleanup. Regular `VACUUM` allows internal space reuse inside the relation, usually without shrinking OS files; `VACUUM FULL` rewrites the table and can shrink file size, though it requires strong locks and temporary space.

**Exercise 5.**

```sql
CREATE INDEX orders_customer_cover_idx
ON orders (customer_id)
INCLUDE (status, created_at);
```

Trade-offs: larger index size; `INSERT`/`UPDATE` must maintain `INCLUDE` columns; modifying `status`/`created_at` can prevent HOT updates; extra I/O, WAL, and cache footprint. `Index Only Scan` still depends on the visibility map.

**Exercise 6.** Do not drop immediately. Check stats duration and last reset time, seasonal/periodic workloads, `PRIMARY KEY`/`UNIQUE` constraints, rare yet critical queries, dependencies, execution plans, and whether another index covers it. Test in staging or via a reversible deployment, then monitor afterward.

</details>

## 16. Summary

- Indexes reduce read costs for matching queries yet are auxiliary structures maintained throughout the data lifecycle.
- `INSERT` may create entries in every applicable index; `UPDATE` on index-referenced columns may maintain multiple indexes; `DELETE` requires MVCC cleanup and `VACUUM`.
- B-trees can trigger page splits; HOT updates reduce index maintenance when indexed columns stay unchanged and heap page space remains.
- Indexes increase WAL, I/O, cache footprint, storage size, backups, and recovery overhead.
- Partial indexes reduce entry counts; composite, expression, and covering indexes serve specific workloads while still carrying write/maintenance costs.
- GIN, GiST, BRIN, Hash, and B-tree have distinct cost profiles; choose according to query operators and data models.
- `pg_relation_size`, `pg_indexes_size`, `pg_total_relation_size`, `pg_stat_user_indexes`, and `pg_stat_user_tables` help measure sizes and usage behavior.
- `VACUUM`, `REINDEX`, and `CREATE INDEX CONCURRENTLY` consume resources; plan them around load and PostgreSQL version.
- Never create indexes by intuition or drop them solely from short-term low usage stats. Balance read benefits against write, storage, and operational costs.

Before adding an index, ask: **"Which queries will improve, how frequently do they run, and what extra price must every write pay?"**. Evaluating both read and write sides keeps index design aligned with the total workload rather than optimizing one `SELECT` in isolation.
