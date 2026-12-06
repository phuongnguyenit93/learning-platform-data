# Observing Query Execution Plans Before and After Adding an Index

In the **Integrated Persistence Practice** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, learners connect schema design, queries, indexes, transactions, performance measurement, and operations into a repeatable experiment: **read PostgreSQL's execution plan before creating an index, choose an index for a specific use case, and re-measure the exact same query after adding the index**.

A SQL query that returns the right rows does not necessarily use resources efficiently. On a table with a few hundred rows, PostgreSQL can scan the whole table quickly; on millions of rows, the same query can generate heavy reads, spike CPU, slow down responses, and hold Java application connections open longer. Yet **adding an index does not always make a query faster**: queries returning most of a table, indexes missing the right columns, or tiny tables can leave sequential scans cheaper. Indexes also consume disk space, WAL volume, and write maintenance overhead.

The goal of this lesson is to learn how to **form a testable hypothesis**, **capture a baseline before changing anything**, **read the key parts of `EXPLAIN`**, **weigh an index's benefits against its costs**, and **decide whether to keep, revise, or drop the index based on evidence**. All PostgreSQL commands below are intended for an **isolated lab database**—never run DDL, drops, or hundred-thousand-row synthetic seeds directly against production.

## 1. Learning Objectives and Completion Criteria

After completing this practice, learners can:

1. Explain the difference between `EXPLAIN` and `EXPLAIN ANALYZE`, and between planner cost estimates and measured execution time.
2. Define a concrete Java query use case to optimize, covering filters, sorting, pagination, projection, and data size.
3. Generate representative synthetic test data and record a baseline without impacting live environments.
4. Read core plan nodes such as `Seq Scan`, `Index Scan`, `Bitmap Heap Scan`, `Sort`, `Limit`, and `Index Only Scan`.
5. Explain the roles of selectivity, cardinality, statistics, index column ordering, and query shape.
6. Compare before/after using execution plans, actual rows, buffers, timings, and resources, avoiding claims based on a single run.
7. Identify index overhead on `INSERT`/`UPDATE`/`DELETE`, WAL, storage, migrations, and backups.
8. Propose a tested index change with a rollback plan and deployment criteria.

**Practice deliverables:** two or more `EXPLAIN (ANALYZE, BUFFERS)` outputs for **the exact same `SELECT`**, a comparison table, and an evidence-based conclusion. All measurements must come from your own actual runs; illustrative numbers in this lesson are not claimed benchmark results.

## 2. Business Context: Recent Orders Page

Suppose a Java service exposes an endpoint:

```text
GET /api/tenants/{tenantId}/orders?status=PENDING&limit=25
```

The application needs the **25 most recent orders** for one tenant in a specific status. Business constraints:

- Every returned record belongs to the authenticated tenant.
- Status must match an allowed value.
- Results sort newest-first by `created_at`, then `id` for stability on tied timestamps.
- Return only display fields—never load an entire entity graph including customer, lines, and audit rows.
- Never alter data or weaken tenant isolation just for speed.

Target SQL query:

```sql
SELECT id, tenant_id, status, created_at, total_cents
FROM lab_orders
WHERE tenant_id = 42
  AND status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 25;
```

When the table is small, scanning the whole table can be sensible. When it holds hundreds of thousands to millions of rows, the planner must locate a small subset and sort to return the top 25. This makes it a strong candidate for testing a **composite B-tree index matching the filter and sort predicates**.

**Hypothesis to test:** does an index on `(tenant_id, status, created_at DESC, id DESC)` help PostgreSQL scan fewer rows, eliminate or shrink sorting, touch fewer buffers, and improve latency on realistic data?

## 3. Path Diagram: From Java to Execution Plan

```text
HTTP request
     |
     v
OrderQueryService
     |
     v
PreparedStatement (tenant_id, status, limit)
     |
     v
PostgreSQL parser / planner / executor
     |
     +-- Table and column statistics (ANALYZE)
     +-- Available indexes?
     +-- Distribution of tenant/status?
     +-- WHERE, ORDER BY, LIMIT clauses?
     |
     v
Select execution plan
     |
     +-- Seq Scan + Sort + Limit
     |        or
     +-- Index Scan + Limit
     |        or another plan
     |
     v
Rows / buffers / timing
     |
     v
Java maps DTOs and returns response
```

An index is not a command saying “you must use me.” PostgreSQL selects a plan based on its cost model and current statistics. After creating an index, the planner **may or may not** use it; your job as the engineer measuring it is to explain why.

## 4. Preparing an Isolated Test Environment

**Never run these DDL or seed commands in production.** Use a local PostgreSQL instance, a CI-provisioned database, or Testcontainers. Recommended setup:

| Component | How to Prepare | Purpose |
| --- | --- | --- |
| PostgreSQL | Same major version or explicitly chosen version; record it. | Avoid comparing plans across different engines/dialects. |
| Database | A lab DB/schema not shared with any real application. | Safe to create/drop tables and indexes. |
| Credentials | Test role scoped to lab data; never production credentials. | Reduce blast radius. |
| Data | Hundreds of thousands of synthetic rows with deliberate tenant/status distribution. | Large enough to reveal plan changes. |
| Resources | Record CPU, RAM, storage, config, and background load. | Explain measurement noise. |
| Tools | `psql`/SQL client, `EXPLAIN`, `ANALYZE`, and DB stats views. | Observe planner and executor. |
| Java app | Real JDBC driver and repository/query in tests. | Measure impact including DTO mapping. |

Record environment settings in the test DB:

```sql
SELECT version();
SHOW server_version;
SHOW default_transaction_isolation;
SHOW work_mem;
SHOW effective_cache_size;
SHOW random_page_cost;
```

These parameters **should not be tweaked** just to force a desired plan. Recording them ensures fair comparisons, since versions, statistics, and cost parameters influence planner decisions.

**Safety tip:** this lab uses a table named `lab_orders` rather than `orders`; this reduces the chance of confusing it with a real business table, yet **never replaces verifying your database target and connection privileges**.

## 5. Creating the Test Table and Controlled Data Distribution

Run the following **only in the lab database**. Because the table defines a primary key on `id`, an index already exists for primary-key lookups; no secondary index exists yet for the tenant/status query pattern.

```sql
CREATE TABLE lab_orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    INTEGER NOT NULL,
    status       TEXT NOT NULL
                 CHECK (status IN ('PAID', 'PENDING', 'CANCELLED')),
    created_at   TIMESTAMPTZ NOT NULL,
    total_cents  BIGINT NOT NULL CHECK (total_cents >= 0),
    note         TEXT
);
```

Generate 600,000 synthetic rows containing no real personal data:

```sql
INSERT INTO lab_orders (
    tenant_id, status, created_at, total_cents, note
)
SELECT
    (g * 37 % 1009) + 1 AS tenant_id,
    CASE
        WHEN g % 20 < 17 THEN 'PAID'
        WHEN g % 20 < 19 THEN 'PENDING'
        ELSE 'CANCELLED'
    END AS status,
    TIMESTAMPTZ '2025-01-01 00:00:00+00'
        + g * INTERVAL '1 minute' AS created_at,
    10000 + (g % 50000) AS total_cents,
    'synthetic lab row' AS note
FROM generate_series(1, 600000) AS g;

ANALYZE lab_orders;
```

Here:

- `tenant_id` spreads across 1,009 tenants using modulo 1009; multiplier 37 preserves uniform coverage because it is coprime to 1009.
- `status` distributes **roughly** 85% `PAID`, 10% `PENDING`, and 5% `CANCELLED`.
- `created_at` advances by one minute per row so “recent orders” filtering is meaningful.
- `ANALYZE` builds/updates statistics so the planner estimates selectivity from current data rather than stale or missing stats.
- 600,000 rows is a demo scale, **not a universal benchmark target**; adjust for lab resources, PostgreSQL version, block layout, and environment.

Never use a tiny 100-row table and conclude indexes are useless. Conversely, do not seed tens of millions of rows if your environment lacks disk space and the goal is simply observing how two access paths differ.

### Verify Distribution Before Measuring

```sql
SELECT COUNT(*) AS total_rows
FROM lab_orders;

SELECT status, COUNT(*) AS rows_per_status
FROM lab_orders
GROUP BY status
ORDER BY status;

SELECT tenant_id, status, COUNT(*) AS n
FROM lab_orders
WHERE tenant_id IN (42, 43)
GROUP BY tenant_id, status
ORDER BY tenant_id, status;
```

Confirm the tenant/status combination yields enough rows to inspect. If you modified the seed query, re-check distribution before comparing plans. Never cite assumed row counts from the lesson text if your own local seed differed.

## 6. Recording a Baseline Before Adding the Index

Before changing anything, save a copy of the exact SQL and parameters. Run:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, tenant_id, status, created_at, total_cents
FROM lab_orders
WHERE tenant_id = 42
  AND status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 25;
```

In PostgreSQL:

- `EXPLAIN` (without `ANALYZE`) shows the **estimated plan** and normally **does not execute** the query.
- `EXPLAIN (ANALYZE)` **executes** the query, records actual row counts and timings, and prints the plan; for this `SELECT`, no business data is mutated.
- `BUFFERS` adds counts of buffer blocks touched across plan nodes.
- Planning Time and Execution Time reflect server-side planning and execution, **not full Java HTTP p95 latency**.

**Critical warning:** `EXPLAIN ANALYZE` on `INSERT`/`UPDATE`/`DELETE` or statements with side effects **actually executes those mutations**. To analyze DML, use a lab database or carefully designed transaction while accounting for sequences, triggers, and external effects; never treat it as a “dry run.”

### What Plan Shape Might You See?

Before adding a secondary index, a plan often takes a shape like this (**an illustrative sketch, not real measured output**):

```text
Limit
  -> Sort
       Sort Key: created_at DESC, id DESC
       Sort Method: top-N heapsort (if chosen by planner/executor)
       -> Seq Scan on lab_orders
            Filter: (tenant_id = 42 AND status = 'PENDING')
            Rows Removed by Filter: ...
Planning Time: ...
Execution Time: ...
```

The planner may pick a different plan depending on cardinality, statistics, parallel workers, memory, and configuration. Never label `Seq Scan` a “bug” without knowing data size and selectivity.

### Record Baseline Metrics in a Log Table

| Metric | Before Index — Fill from Your Machine | Why It Matters |
| --- | --- | --- |
| PostgreSQL version / relevant settings | … | Ensures apples-to-apples environment comparison. |
| Total rows and table size | … | Provides scale context. |
| Scan / sort node types | … | Shows the query's access path. |
| Estimated rows vs. actual rows | … | Exposes stale or skewed statistics. |
| Rows Removed by Filter | … | Shows how many rows were read and discarded. |
| Shared hit/read buffers | … | Blocks touched or requested into buffer cache. |
| Planning Time | … | Cost of choosing the plan. |
| Execution Time | … | Server-side execution cost. |
| Returned rows / ordering | … | Proves query semantics stay unchanged. |

**Do not fill in numbers without actually running the experiment.** The ellipses mark fields for learners to populate from real output.

## 7. Reading `EXPLAIN` in an Intuitive Order

An execution plan is a **tree of nodes**: child nodes feed rows up to parent nodes. Read from leaf scans upward through `Sort` and `Limit`, noting where each filter applies.

| Node / Field | How to Interpret | Pitfall to Avoid |
| --- | --- | --- |
| `Seq Scan` | Reads the relation sequentially, applying filters on the fly. | Not automatically slow; optimal for small tables or broad filters. |
| `Index Scan` | Walks an index to locate rows, fetching extra columns from the heap as needed. | Can incur many random heap accesses if returning many rows. |
| `Bitmap Index Scan` + `Bitmap Heap Scan` | Collects matching row locations in a bitmap, then reads heap pages in sequential-friendly order. | Having an index does not force a plain `Index Scan`. |
| `Index Only Scan` | Reads needed columns directly from index entries; visibility map determines heap fetches. | Never promises “zero heap reads.” |
| `Filter` | Predicate applied after rows come from the access path. | Many rows may be read only to be discarded. |
| `Index Cond` | Predicate used by the planner to bound index traversal. | Do not conflate every `WHERE` clause with an index condition. |
| `Sort` | Sorts rows; may use top-N heapsort when paired with `LIMIT`. | A small in-memory sort can be very cheap. |
| `Limit` | Stops after returning the requested row count. | Does not mean the underlying scan always read only 25 rows. |
| `cost=...` | Relative cost estimate from the cost model. | **Not milliseconds**. |
| `rows=...` | Estimated row count at that node. | Not actual row count until you check `actual rows`. |
| `actual time=...` | Measured time spent at that node in this run. | Do not naively sum nested node times. |
| `loops=...` | Number of times the node executed. | `actual rows` is per-loop average. |
| `Buffers: shared hit/read` | Blocks found in shared buffers (`hit`) vs. requested from OS/disk (`read`). | `read` is not always **physical disk I/O**, due to OS page cache. |
| `Heap Fetches` | Heap visibility checks performed during an index-only scan. | Can be high unless visibility map marks pages all-visible. |

To find bottlenecks, do not glance only at the top node. Ask: Which node reads the most rows or buffers? Which filters were not pushed into an access path? Did any sort or hash spill to temp disk? Did the planner estimate 10 rows when actual rows were 100,000?

## 8. Choosing an Index Matching Filter and Sort Patterns

For the query:

```sql
WHERE tenant_id = 42
  AND status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 25
```

A strong candidate is a composite B-tree index:

```sql
CREATE INDEX lab_orders_tenant_status_recent_idx
ON lab_orders (
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
```

Explanation:

1. `tenant_id` and `status` use **equality comparisons**, narrowing the scan to a contiguous slice of the index.
2. `created_at DESC` and `id DESC` match the required sort order within that tenant/status slice.
3. If the planner chooses this index path, it can walk the newest matching entries and **stop after 25 rows** without sorting the entire set.
4. `id` acts as a tie-breaker when multiple orders share `created_at`; omitting `id` from `ORDER BY` can make pages unstable.
5. `total_cents` is not in the index, so `Index Scan` fetches it from the heap; for `LIMIT 25`, that cost is usually small.

**Column order matters.** Putting `status` first can also work when both tenant and status have equality filters, yet reusability for other queries, statistics, and selectivity will differ. There is no universal “always put the highest-cardinality column first” rule for all composite indexes. Base the choice on **your real query set**, leftmost prefixes, sorting, and write costs.

Because this lesson compares **one change**, create **one candidate index** first and re-measure before testing variants. Adding three indexes at once obscures which index helped and which merely added overhead.

## 9. Re-Measuring After Adding the Index Without Changing the SQL

After creating the index, rerun the query **keeping filters, sorting, `LIMIT`, projection, and data identical**:

```sql
ANALYZE lab_orders;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, tenant_id, status, created_at, total_cents
FROM lab_orders
WHERE tenant_id = 42
  AND status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 25;
```

PostgreSQL may produce a plan resembling (**shape illustration only, not recorded measurements**):

```text
Limit
  -> Index Scan using lab_orders_tenant_status_recent_idx
       on lab_orders
       Index Cond: (tenant_id = 42 AND status = 'PENDING')
Planning Time: ...
Execution Time: ...
```

When the planner picks the index for a **narrow tenant + small `LIMIT`**, scanned rows and touched buffers typically drop sharply. Still, claim that only after verifying actual output.

If output remains `Seq Scan`, do not immediately assume PostgreSQL “ignored the index.” The planner may calculate that sequential scanning is cheaper for the table size, data distribution, or predicate. Check statistics, selectivity, whether the index exists in the queried schema, and whether query expressions match the index keys.

## 10. Comparing Before and After Using the Same Yardstick

Build a comparison table:

| Metric | Before Index | After Index | Evaluation |
| --- | --- | --- | --- |
| Scan plan node | Fill measured | Fill measured | `Seq Scan` → `Index Scan`? |
| `Sort` node present? | Fill | Fill | Was sorting eliminated? |
| Actual rows at scan node | Fill | Fill | Did work processed drop? |
| Rows Removed by Filter | Fill | Fill | Were fewer discarded rows scanned? |
| Shared hit/read blocks | Fill | Fill | Did block touches drop? |
| Planning Time | Fill | Fill | Any planning-time trade-off? |
| Execution Time | Fill | Fill | Consistent improvement across runs? |
| Returned 25 rows | Compare IDs/hash | Compare IDs/hash | **Must be identical** on unchanged data. |
| New index size | None | Fill | Storage price paid for the speedup. |

Never fill a comparison table with “roughly estimated” numbers and declare victory. **Baseline and after measurements must come from identical workloads, schemas (save the index), data, and documented conditions.**

### Example Improvement Calculations

If your actual runs recorded `t_before` and `t_after` (in the same unit), speedup factor is:

\[
\text{speedup} = \frac{t_{\text{before}}}{t_{\text{after}}}
\]

Percentage time reduction:

\[
\text{reduction} = \frac{t_{\text{before}}-t_{\text{after}}}{t_{\text{before}}} \times 100\%
\]

If before was 80 ms and after was 8 ms **in a hypothetical example**, that is a 10x speedup and 90% reduction. It does not mean every query in the system became 10x faster—only this query under these specific conditions.

## 11. Measuring Multiple Times and Understanding Warm vs. Cold Caches

The first run may read blocks not yet in shared buffers or the OS page cache. Later runs benefit from warm caches. After building an index, cache residency differs from before, so comparing **a single before run against a single after run** easily misleads.

Recommendations:

1. Finish seeding/DDL and verify no background worker is mutating the lab table.
2. Run warm-up queries briefly, then collect multiple measurements of the same query.
3. Repeat runs across both states, labeling whether runs intentionally tested cold or warm caches.
4. Report median, p95, or spread (depending on sample count), never just the **single fastest run**.
5. Compare buffer counts and plans alongside timings, as buffers explain variance caused by background CPU load.
6. If testing cold caches, use approved lab reset procedures; **never drop OS caches or restart production** to run experiments.

For example, dropping from 5,000 shared buffers before the index to 30 shared buffers after—with identical rows and output—is stronger evidence of reduced DB work than a 1–2 ms timing delta on a noisy shared CI host.

**Note:** `shared hit` counts blocks already in PostgreSQL shared buffers; `shared read` counts requests to load blocks into shared buffers, which may still come from the **OS page cache**. Do not label every `shared read` a physical disk read. Enabling `track_io_timing` (with proper privileges) exposes I/O timing fields, though that still excludes full application latency.

## 12. Estimated Rows, Actual Rows, and Statistics

The planner estimates matching rows from statistics gathered by `ANALYZE`. When estimates diverge wildly from reality, suboptimal plans follow.

Hypothetical example:

```text
Planner estimated: rows=500
Executor observed: actual rows=75,000
```

Large discrepancies suggest:

- Stale statistics after major data distribution shifts.
- Multi-column correlation between `tenant_id` and `status` poorly captured by single-column stats.
- Skewed data where one tenant owns most rows.
- Filter expressions, casts, or functions obscuring selectivity.
- A generic prepared-statement plan poorly matched to specific parameter values.

Start by running `ANALYZE` appropriately and re-checking actuals. PostgreSQL offers **extended statistics** for correlated columns when warranted:

```sql
-- Test in lab when column correlation is evidenced:
CREATE STATISTICS lab_orders_tenant_status_stats
    (dependencies, mcv)
ON tenant_id, status
FROM lab_orders;

ANALYZE lab_orders;
```

Extended statistics can improve row estimates, yet they **do not replace indexes** and never guarantee the planner will choose an index. Any statistics object introduced for real workloads should also be reviewed and versioned in migrations.

### When Statistics Are Not the Problem

If a query returns 80% of the table, `Seq Scan` can remain optimal even with perfect statistics and an index. If a query asks for 25 rows at `OFFSET 1000000`, an index still has to step past huge numbers of entries. Do not blindly raise statistics targets or tweak planner cost parameters before examining the query shape itself.

## 13. Testing a Broad `SELECT` to See Why Indexes Aren't a Silver Bullet

Switch the use case to a report scanning most of the table:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, tenant_id, status, created_at, total_cents
FROM lab_orders
WHERE status = 'PAID';
```

In our lab dataset, `PAID` accounts for most rows. `Seq Scan` is reasonable: reading heap pages sequentially is usually far cheaper than traversing an index and performing massive random heap fetches. Moreover, a composite index starting with `tenant_id` is not tailored for queries **filtering solely by `status`**.

Questions to ask:

- What percentage of the table matches `status = 'PAID'`?
- Are you pulling hundreds of thousands of rows into Java unnecessarily?
- Can you paginate or aggregate in the DB rather than hydrating all entities on the JVM?
- Does sorting/aggregation dominate cost over scanning?

**Never declare an index broken just because an unrelated query didn't use it.** Evaluate each index against the workload it serves and the write overhead it imposes.

## 14. Testing Different Column Orders to Observe Leftmost Prefixes and `ORDER BY`

Current composite index:

```sql
CREATE INDEX lab_orders_tenant_status_recent_idx
ON lab_orders(tenant_id, status, created_at DESC, id DESC);
```

Comparison:

| Query | How Might the Index Help? | What to Check in `EXPLAIN` |
| --- | --- | --- |
| `tenant_id=? AND status=? ORDER BY created_at DESC, id DESC` | Matches predicates and ordering closely. | `Index Cond`, `Sort`, `Limit`. |
| `tenant_id=? ORDER BY created_at DESC` | Index leads with `tenant_id`, yet `status` sits in between, breaking tenant-wide `created_at` ordering. | Extra `Sort` node or alternate plan? |
| `status=?` | Missing the leading column; often inefficient with this index. | `Seq Scan` vs. index; DB versions vary in optimizations. |
| `tenant_id=? AND status=? ORDER BY created_at ASC, id ASC` | B-tree can scan backward when all directions flip uniformly. | Is a `Sort` avoided? |
| `tenant_id=? AND created_at>=?` | Intervening `status` column weakens range matching on timestamp. | Rows scanned and where filtering occurs? |
| `tenant_id=? AND status=? AND id=?` | Composite index or primary key may compete. | Which path did the planner estimate cheaper? |

Do not apply a mechanical leftmost-prefix rule blindly across every version and scan mode. Modern PostgreSQL versions have specialized optimizations, yet **well-designed queries intentionally align predicates and sort order with leading index columns**.

### Additional Experiment for a Different Requirement

If the actual feature is “25 recent orders for this tenant regardless of status,” `(tenant_id, created_at DESC, id DESC)` fits better. Yet adding a second index pays off only if that workload justifies extra write cost and storage.

In practice exercises, **change one variable at a time** and compare plans rather than adding a pile of indexes before knowing which queries need them.

## 15. How Index Scan, Bitmap Scan, and Index-Only Scan Differ

Once an index exists, PostgreSQL has more choices than simply “use index” vs. “scan table”:

**Index Scan:** PostgreSQL uses index keys to locate matching tuples and visits the heap when extra non-indexed columns or visibility checks are needed. For tenant/status queries with `LIMIT 25`, this can be very fast when index order matches the desired output order.

**Bitmap Index Scan + Bitmap Heap Scan:** PostgreSQL builds a bitmap of matching row locations from one or more indexes, then reads heap pages in page-number order to reduce random I/O. Useful for medium-selectivity queries or combining multiple conditions/indexes. Bitmaps **do not preserve `ORDER BY` order**, so a `Sort` node may still be needed.

**Index Only Scan:** possible when **every selected column** is present in the index and the visibility map permits skipping heap checks. Since our query selects `total_cents` which is absent from the index, index-only scan cannot satisfy the projection.

An alternative variant to test after recording the initial index baseline is a **covering index**:

```sql
-- Test ONLY as an ALTERNATIVE in the lab.
-- Do not keep two redundant indexes unless proven necessary.
CREATE INDEX lab_orders_covering_idx
ON lab_orders (
    tenant_id, status, created_at DESC, id DESC
)
INCLUDE (total_cents);
```

Here `total_cents` is an **`INCLUDE` column**: stored in leaf entries for projection without participating in search ordering. Since `SELECT` also returns `tenant_id` and `status` (already in the key), all projected columns live in the index.

However:

- Having a covering index **does not guarantee** the planner picks `Index Only Scan`.
- PostgreSQL MVCC requires visibility checks; whenever pages are not marked all-visible in the visibility map, `Index Only Scan` still performs **Heap Fetches**.
- Every extra `INCLUDE` column enlarges the index, reducing cache density and raising write overhead.
- For a query returning only 25 rows, avoiding 25 heap visits may barely matter relative to index bloat.

Measure sizes in the lab:

```sql
SELECT
    pg_size_pretty(
        pg_relation_size('lab_orders_tenant_status_recent_idx'::regclass)
    ) AS key_only_index_size,
    pg_size_pretty(
        pg_relation_size('lab_orders_covering_idx'::regclass)
    ) AS covering_index_size;
```

**Never create a covering index just because “Index Only” sounds impressive.** Compare durations, buffers, heap fetches, write workloads, and index sizes.

## 16. Partial Indexes for Frequently Queried Subsets

If most critical requests query only `PENDING` orders, a **partial index** can be smaller than an index covering all statuses:

```sql
CREATE INDEX lab_orders_pending_recent_idx
ON lab_orders (tenant_id, created_at DESC, id DESC)
WHERE status = 'PENDING';
```

This index stores only rows satisfying `status = 'PENDING'` when maintained. With our synthetic 10% `PENDING` share, it can be substantially smaller than a full-table composite index, though exact savings depend on overhead, key width, and distribution.

Trade-offs:

1. Helps only queries whose `WHERE` clause the planner **can prove implies** the index predicate.
2. Does not help `PAID` or `CANCELLED` queries in the same way.
3. Transitioning `status` from `PENDING` to `PAID` forces index maintenance; write cost depends on transition frequency.
4. Queries binding `status = ?` may fall back to a **generic prepared plan** that cannot assume the parameter is `PENDING`, skipping the partial index.
5. Keeping many overlapping indexes increases maintenance cost and bloat.

Compare three options **in isolated trials**: no secondary index, full-status composite index, and `PENDING` partial index. Document exactly which indexes exist during each trial.

### Watch Out for Partial Indexes and Prepared Statements

Example:

```sql
PREPARE find_pending_or_other(integer, text) AS
SELECT id, tenant_id, status, created_at, total_cents
FROM lab_orders
WHERE tenant_id = $1
  AND status = $2
ORDER BY created_at DESC, id DESC
LIMIT 25;

EXPLAIN (ANALYZE, BUFFERS)
EXECUTE find_pending_or_other(42, 'PENDING');
```

The planner may use a **custom plan** tailored to a run's parameters or switch to a **generic plan** per plan-cache heuristics. A generic plan must work even if `$2` is `'PAID'`, so it cannot deduce `status = 'PENDING'` from an unknown parameter.

To diagnose in the **lab**, you can test temporarily:

```sql
SET plan_cache_mode = force_generic_plan;
EXPLAIN (ANALYZE, BUFFERS)
EXECUTE find_pending_or_other(42, 'PENDING');

SET plan_cache_mode = force_custom_plan;
EXPLAIN (ANALYZE, BUFFERS)
EXECUTE find_pending_or_other(42, 'PENDING');

RESET plan_cache_mode;
DEALLOCATE find_pending_or_other;
```

This is a **diagnostic technique**, not advice to force `force_custom_plan` in production. Query/index decisions must consider real JDBC drivers, parameter diversity, and planning overhead.

## 17. Paginated Queries: A Good Index Alone Cannot Rescue Deep `OFFSET`

For the first page:

```sql
SELECT id, created_at, status, total_cents
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 25 OFFSET 0;
```

A matching index jumps right to the top rows. Yet when an application asks for `OFFSET 100000`, the database still walks past large numbers of index entries/rows before emitting the target page. Cost scales with offset depth.

When **keyset pagination** fits the product, use the last row's key from the previous page as a cursor:

```sql
-- Cursor comes from (created_at, id) of the previous page's final row.
SELECT id, created_at, status, total_cents
FROM lab_orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT 25;
```

When **both** `created_at` and `id` sort descending, tuple comparison `<` selects rows after the cursor. Use this only when column types match and `NULL`s are handled; in our lab table both are `NOT NULL`. Mixed sort directions require rewritten predicates.

Composite indexes support deep keyset pages far better. Still:

- It shifts UX from “Page 100” to a cursor/continuation token.
- You must define behavior when new/updated rows arrive between pages.
- Cursors must bind to filters, tenant, and sort order, and be tamper-protected if carrying sensitive state.
- Arbitrary page jumping or exact total page counts may require another strategy.

The lesson's goal is understanding **plans and query behavior**, not blindly slapping on an index while ignoring pagination algorithms.

## 18. Measuring the Write Cost of Adding an Index

Every index speeds up matching reads at the expense of extra work for:

- `INSERT`: creating entries in the new index.
- `UPDATE` modifying indexed/predicate/`INCLUDE` columns: updating indexes and potentially preventing HOT updates.
- `DELETE`: managing old versions under MVCC and vacuuming.
- WAL generation, replication, backups, and checkpoints.
- Storage, cache footprint, vacuum/reindex, and migration duration.

Never judge solely by a `SELECT` dropping from 100 ms to 5 ms if the system ingests tens of thousands of writes per second and the extra index spikes lock waits or WAL.

### Lab Write-Overhead Experiment

Record a write baseline **before adding the index** with the DB in a clean state. After adding the index, test on an equivalent fresh dataset and re-measure. You can use a **separate table with identical schema** for the unindexed baseline or reset cleanly between runs to avoid size skew.

Example update workload:

```sql
-- Run ONLY on lab_orders in the test DB.
-- Match real filter columns and realistic update ratios.
UPDATE lab_orders
SET status = 'PAID'
WHERE tenant_id = 42
  AND status = 'PENDING';
```

This write statement **mutates data and distribution statistics**, so never run it before finishing `SELECT` comparisons—or reseed afterward. Under `EXPLAIN ANALYZE`, writes **really execute**; never treat them as harmless plan previews.

If your application updates `status` heavily, an index including `status` in its key or predicate can noticeably add update overhead. If ingestion rates are high, weigh WAL throughput and total index count.

### Recording Before–After Storage Footprint

```sql
SELECT
    pg_size_pretty(pg_table_size('lab_orders'::regclass)) AS table_size,
    pg_size_pretty(pg_indexes_size('lab_orders'::regclass)) AS all_indexes,
    pg_size_pretty(pg_total_relation_size('lab_orders'::regclass))
        AS total_size;
```

Capture sizes **before and after index creation** to observe storage growth, keeping in mind vacuuming, TOAST, and concurrent writes can shift totals. Total relation delta reflects more than just the index if backfills or table rewrites occurred simultaneously.

## 19. Privileges and Transactions When Creating Indexes

Runtime Java applications should not own schemas or hold DDL privileges just to apply optimizations. In practice:

1. **Developers** propose indexes based on traces, plans, and workloads.
2. **Reviewed migrations** run under an appropriately privileged migration role.
3. **Runtime applications** keep least-privilege roles for normal queries/transactions.
4. **Monitoring** watches build duration, write latency, WAL, replication lag, and disk headroom.
5. **Rollback** plans are ready if an index degrades performance.

Never embed `CREATE INDEX` inside request-handling code or let ORMs auto-generate unexpected indexes on production startup.

### `CREATE INDEX CONCURRENTLY` in PostgreSQL

On live production tables with concurrent writes, `CREATE INDEX CONCURRENTLY` is commonly considered because it avoids blocking normal writes during the main build phase. However:

- It can run longer, perform multiple table scans, and wait on concurrent transactions.
- It generates extra WAL, I/O, and storage load during creation.
- It still takes brief locks and waits; never call it completely “lock-free.”
- **It cannot execute inside a normal transaction block**.
- If it fails, it can leave an **invalid index** requiring inspection and cleanup per runbook.
- It does not replace checking DBMS versions, index types, and deployment governance.

Example **only after review and confirming sufficient headroom**, using the lab index name:

```sql
-- Never wrap inside BEGIN/COMMIT or an auto-transactional migration.
CREATE INDEX CONCURRENTLY lab_orders_tenant_status_recent_idx
ON lab_orders (tenant_id, status, created_at DESC, id DESC);
```

If the lab index already exists from step 8, this command fails with a duplicate name. **Do not run both creations together**; treat them as **two alternative deployment forms**—standard for an empty/isolated lab, concurrent for live tables with traffic. Migration tools like Flyway or Liquibase must be configured for non-transactional execution for such statements per tool version.

Check index validity:

```sql
SELECT
    ns.nspname AS schema_name,
    cls.relname AS index_name,
    idx.indisvalid,
    idx.indisready,
    pg_size_pretty(pg_relation_size(cls.oid)) AS index_size
FROM pg_index AS idx
JOIN pg_class AS cls ON cls.oid = idx.indexrelid
JOIN pg_namespace AS ns ON ns.oid = cls.relnamespace
WHERE cls.relname LIKE 'lab_orders_%_idx'
ORDER BY cls.relname;
```

During long builds, monitor progress where supported:

```sql
SELECT pid, datname, relid::regclass AS table_name,
       index_relid::regclass AS index_name,
       phase, lockers_total, lockers_done
FROM pg_stat_progress_create_index;
```

**Never drop an invalid index in production without checking dependent features/constraints and active concurrent builds.** Unique indexes in particular have distinct build semantics requiring runbook guidance.

## 20. When the Index Is Not Used: Investigation Sequence

Suppose `EXPLAIN` still shows `Seq Scan` after adding the index. Rather than forcing planner settings globally, walk through these checks in order:

1. **Right database/schema/query?** Are you connected to the lab DB containing the index?
2. **Is the index valid?** Check `pg_index.indisvalid`, key/predicate definitions, and build status.
3. **Is the dataset large enough?** On tiny tables, sequential scan can legitimately be cheaper.
4. **Selectivity?** What fraction of rows match? Is one tenant huge?
5. **Does the query match the index?** Inspect `WHERE`, `ORDER BY`, type casts, and functions.
6. **Fresh statistics?** Run `ANALYZE` in the lab and compare estimated vs. actual rows.
7. **Prepared plan?** Did a generic plan hide parameters needed for a partial index?
8. **Projection?** Are wide rows or huge result counts making heap fetches costly?
9. **Alternative path?** Is a bitmap scan or primary-key scan cheaper?
10. **Version/cost settings?** Record and experiment only in a lab session to analyze—never force production settings just to see `Index Scan`.

A diagnostic trick:

```sql
-- Run ONLY in a test session, never as a production default.
SET enable_seqscan = off;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, tenant_id, status, created_at, total_cents
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 25;

RESET enable_seqscan;
```

This nudges the planner to consider index paths for inspection, yet **does not prove the index path is actually better**. It can even pick far worse plans when predicates do not fit. Always reset the session and evaluate the default plan.

### Watch Out for Data Types and Type Casts

A query filtering an `INTEGER tenant_id` that accidentally casts the column to text:

```sql
-- This form is not equivalent to a predicate searchable
-- directly via a standard B-tree integer index.
WHERE tenant_id::text = '42'
```

That snippet is just a **predicate fragment**, not a full SQL statement. Casting or applying functions to an indexed column often prevents using a plain index key; the better fix is **binding the proper `INTEGER` type** in Java. If the business genuinely needs a computed expression, consider an expression index justified by measured workload and cost.

## 21. Moving the Optimized Query into Java JDBC/Spring

Testing literal SQL is step one; real applications use prepared statements. Spring JDBC example:

```java
import java.time.OffsetDateTime;
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class LabOrderQueryRepository {
    public record OrderRow(
            long id,
            int tenantId,
            String status,
            OffsetDateTime createdAt,
            long totalCents
    ) {}

    private final JdbcTemplate jdbc;

    public LabOrderQueryRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<OrderRow> newestOrders(
            int authenticatedTenantId, String status, int limit) {
        if (authenticatedTenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenant");
        }
        if (!List.of("PAID", "PENDING", "CANCELLED").contains(status)) {
            throw new IllegalArgumentException("Invalid status");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Limit out of range");
        }

        return jdbc.query("""
            SELECT id, tenant_id, status, created_at, total_cents
            FROM lab_orders
            WHERE tenant_id = ?
              AND status = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (rs, rowNum) -> new OrderRow(
                rs.getLong("id"),
                rs.getInt("tenant_id"),
                rs.getString("status"),
                rs.getObject("created_at", OffsetDateTime.class),
                rs.getLong("total_cents")
            ),
            authenticatedTenantId, status, limit
        );
    }
}
```

This example targets `lab_orders` and requires Spring JDBC, a driver, and a `DataSource` pointed at the lab DB; it is **not integrated production code**. In production, resolve the tenant from trusted authentication/authorization context rather than trusting URL parameters. Grant only needed DB role privileges; if RLS is enabled, test under the exact tenant session/transaction setup.

Items to verify against `EXPLAIN`:

- JDBC binds exact parameter types (`INTEGER`, `TEXT`, integer `LIMIT`).
- Query shape, `ORDER BY`, projection, and `LIMIT` match what was benchmarked.
- Prepared statements may use custom or generic plans depending on driver/server thresholds and call history.
- DTO mapping and JSON serialization add latency outside DB Execution Time.
- If using JPA instead of JDBC, inspect the **actual SQL generated by the ORM**, fetch graphs, and N+1 queries; tuning a handwritten SQL query proves nothing if the ORM emits different SQL.

### Measuring at the Application Boundary

An endpoint might drop DB time from 80 ms to 8 ms (hypothetical) while HTTP p95 barely moves if time is spent in external services, heavy DTO mapping, or pool contention. Track metrics across layers:

| Layer | Measurements to Consider |
| --- | --- |
| DB statement | Plan, actual rows, buffers, Execution Time, lock wait. |
| JDBC/pool | Prepared execution duration, connection acquire wait, timeouts. |
| Application service | Use-case duration, queries per request, mapping/serialization. |
| HTTP | p50/p95/p99 latency, error rate, throughput. |
| Host/volume | CPU, RAM, IOPS, WAL throughput, remaining disk space. |

**Never log raw SQL literals containing sensitive user values** just to collect metrics. Use normalized query IDs, operation names, spans, and bounded-cardinality tags.

## 22. Reproducing in Integration Tests with Real PostgreSQL

Good practice tests verify that **query results remain identical** after adding an index, rather than merely asserting `EXPLAIN` contains `"Index Scan"`.

Test workflow:

```text
Fresh PostgreSQL test instance
        |
        v
Create schema / apply migrations
        |
        v
Seed deterministic synthetic fixture
        |
        v
Run SELECT, record ordered IDs + other fields
        |
        v
Run EXPLAIN baseline
        |
        v
Create one candidate index
        |
        v
Run EXPLAIN again + SELECT
        |
        v
Assert equivalent results
        |
        v
Record plan differences / performance measurements
```

In Java, Testcontainers provides a matching PostgreSQL version. With JUnit 5/Spring Boot, a typical harness looks like:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
@SpringBootTest
class OrderQueryIndexIntegrationTest {
    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:17");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    LabOrderQueryRepository repository;

    @Test
    void orderResultIsStable() {
        // Migrations and fixtures run in project test setup.
        var result = repository.newestOrders(42, "PENDING", 25);
        assertEquals(25, result.size());
        // Verify IDs, tenant, status, and ordering once deterministic fixtures
        // are seeded; never assert size alone.
    }
}
```

This is an **illustrative skeleton**, not a standalone runnable suite: it needs compatible Testcontainers/Spring dependencies, schema/migrations, seed data, and lifecycle management. If seed data does not guarantee at least 25 `PENDING` rows for tenant 42, adjust assertions to match your deterministic fixture.

Never write unit tests with mocked repositories and claim you proved an index works. Mocks lack PostgreSQL's planner, MVCC, heap/index pages, and cost model.

### Should Tests Assert `Index Scan` Always Runs?

**Be cautious.** The planner can switch node types across PostgreSQL versions, row counts, statistics, or machine configs while the query stays correct and fast. Hard-asserting that output must contain `"Index Scan"` can be flaky or obscure the real business requirement.

Better alternatives:

- **Contract tests:** given identical data, results, filtering, and ordering stay exact.
- **Isolated performance regression tests:** assert query counts and bounded buffer touches/latency under controlled datasets.
- **Plan reviews:** archive `EXPLAIN` JSON, diff plans, and inspect via manual review or tooling.
- **Migration tests:** verify indexes exist, are valid, and match schema post-migration.

When strict plan shapes are required, assert them in a dedicated pipeline with pinned versions/configs and clear guidelines on handling equivalent optimizer choices.

## 23. Using `EXPLAIN FORMAT JSON` for Structured Comparisons

Text output is easy for humans to read. For automated evidence collection, JSON format exposes fields without fragile whitespace-sensitive regex parsing:

```sql
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT id, tenant_id, status, created_at, total_cents
FROM lab_orders
WHERE tenant_id = 42
  AND status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 25;
```

JSON includes a `Plan` tree with fields like `Node Type`, `Plan Rows`, `Actual Rows`, `Actual Loops`, timings, and buffers when enabled; exact keys vary by PostgreSQL version and options.

To compare **meaningfully**, do not diff raw JSON text and fail on every cost or millisecond fluctuation caused by data or cache state. Instead:

1. Record Postgres version, table size, row count, index definitions, and query parameters.
2. Extract node types, index names, `Index Cond`/`Filter`, actual row counts, buffers, and timings.
3. Compare access paths and which predicates pushed down into the index.
4. Note timing jitter, especially on shared CI machines.
5. Verify business query results independently of plan details.

In multi-tenant systems, an `EXPLAIN` containing literal tenant/customer IDs can expose sensitive information in logs. Never publish query text or private literals on unrestricted dashboards.

## 24. Observing Real Workloads with `pg_stat_statements`

A single query's `EXPLAIN` is valuable, yet **does not tell you how often it runs per day** or whether it dominates total DB CPU. Where `pg_stat_statements` is installed and enabled by policy, inspect aggregated statistics:

```sql
SELECT queryid,
       calls,
       total_exec_time,
       mean_exec_time,
       rows,
       shared_blks_hit,
       shared_blks_read,
       LEFT(query, 160) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Notes:

- High `calls` with small `mean_exec_time` can still account for huge cumulative load.
- `total_exec_time` tracks execution statistics, **excluding Java connection-pool waits and network latency**.
- `rows` and buffer counters are cumulative; note collection windows and reset times.
- One normalized query runs with varying parameters and selectivities. Never treat tenant 42's test plan as representative of every tenant.
- Extensions, privileges, and settings require admin approval; **never alter production config spontaneously** for a lab exercise.

Combine Java traces with DB stats:

```text
Use case: listPendingOrders
  |-- 50,000 calls/day
  |-- Skewed tenant distribution
  |-- High cumulative DB time on normalized query
  |-- JDBC p95 climbs during peak hours
  v
Pick representative parameters (small and large tenants)
  v
EXPLAIN before/after index in staging/lab
  v
Roll out carefully and re-measure p95, buffers, WAL, writes
```

This creates an optimization loop driven by **overall workload impact**, rather than tuning a rarely executed query just because its plan looks ugly.

## 25. Changing Indexes in Live Applications: A Controlled Process

Moving lab findings into production demands a clear plan:

**Before deployment**

- Confirm Java's actual SQL matches the analyzed query; sample across diverse tenants and statuses.
- Record production baselines: query p95/p99, call volume, CPU, I/O, WAL, pool waits, and table size.
- Estimate new index size plus headroom for building, migration, replication, and backups.
- Review owner/migration permissions, locks, change windows, and concurrent build support.
- Confirm backups and recovery plans; define how to detect invalid indexes.

**During deployment**

- Execute the migration in the proper transaction mode, avoiding duplicate index builds.
- Watch `pg_stat_progress_create_index` if supported, disk usage, WAL, replica lag, write latency, and lock waits.
- If the build fails or crosses operational thresholds, follow stop/recovery runbooks; never delete files from the data directory to free space.

**After deployment**

- Verify index validity, query plans on representative parameters, and API correctness.
- Re-measure read latency, overall DB load, write latency, storage, and peak-hour stability.
- Check for redundant older indexes to propose dropping **after dependency analysis**, never dropping prematurely.
- Keep a controlled rollback plan ready if the index proves harmful.

### Cleaning Up Lab Indexes After Practice

Once your experiment has recorded full evidence, clean up **indexes created solely for the lab**:

```sql
DROP INDEX IF EXISTS lab_orders_covering_idx;
DROP INDEX IF EXISTS lab_orders_pending_recent_idx;
DROP INDEX IF EXISTS lab_orders_tenant_status_recent_idx;
DROP STATISTICS IF EXISTS lab_orders_tenant_status_stats;
```

If lab data is no longer needed and you confirmed the isolated lab database:

```sql
DROP TABLE IF EXISTS lab_orders;
```

**Never copy these `DROP` commands to run in production.** Real indexes may serve multiple queries or back constraints, and online removal may require `DROP INDEX CONCURRENTLY` outside a transaction block; every change must be reviewed against deployment specifics.

## 26. Decision Table: When Should You Keep an Index?

| Observation | Likely Explanation | Suggested Decision |
| --- | --- | --- |
| Index scan removes sort; buffers and p95 drop on key use case | Index matches filter + order + limit. | Consider keeping after measuring write overhead. |
| Planner keeps `Seq Scan`; query reads 80% of table | Sequential scan is genuinely cheaper. | Do not keep an unused index “just in case.” |
| Small-tenant queries fast, huge-tenant queries slow | Data skew / parameter selectivity. | Test varied parameters, stats, custom vs. generic plans. |
| Index-only scan with high heap fetches | Visibility map lacks all-visible pages under heavy updates. | Measure MVCC/vacuum behavior and net benefit. |
| Reads 5% faster while write throughput drops sharply | Index maintenance is expensive. | Re-evaluate business priorities and alternatives. |
| Tiny partial index unused by Java query | Generic plan cannot deduce predicate or query mismatches. | Inspect prepared plans and query contracts. |
| Speedup appears only on first run | Cache/noise effects. | Repeat runs; compare buffers and workload. |
| Better DB plan yet HTTP latency unchanged | Bottleneck sits outside DB or in pool. | Profile application or downstream services. |
| Index build stalls or spikes WAL/replica lag | Insufficient headroom or wrong schedule. | Adjust build timing/strategy and monitoring. |

Base decisions on **meeting business requirements at acceptable resource cost**, not on making `EXPLAIN` match a pretty template.

## 27. Extended Exercises to Check Understanding

**Exercise A — Skewed tenants.** Seed many extra rows for one tenant, run `ANALYZE`, and compare plans between a small tenant and a huge tenant. Question: did the planner estimate both accurately? Does the index still help if one tenant owns most of the table?

**Exercise B — Common status.** Switch the filter from `PENDING` to `PAID`. While both tenant and status remain filtered with a small `LIMIT`, does the full-status index still perform well? Never reason solely from table-wide status frequency; inspect row counts for a **specific tenant**.

**Exercise C — Partial index.** Compare size and plans of the `PENDING` partial index versus the full-table composite index. Then measure via custom/generic prepared statements. Question: why isn't a smaller index guaranteed to be picked?

**Exercise D — Covering index.** Test an index with `INCLUDE(total_cents)`. Observe `Index Only Scan` and `Heap Fetches` alongside increased index size. Question: does a `LIMIT 25` query truly need a covering index?

**Exercise E — Deep pages.** Compare `LIMIT 25 OFFSET 0`, `OFFSET 500`, and a keyset cursor on a tenant with plenty of rows. Question: how do rows scanned and buffers grow with depth?

**Exercise F — Write overhead.** Measure an `INSERT` and `PENDING → PAID` update workload on a fresh fixture before and after adding the index. Question: do read gains outweigh write costs?

**Exercise G — Actual vs. estimated.** Change data significantly without `ANALYZE` and observe bad row estimates. Then run `ANALYZE` and re-measure. Question: when do statistics alter plans even without changing indexes?

Run all exercises in a repeatable test environment. For each variant, record **which indexes existed, what data changed, and all measurements**.

## 28. Reusable Practice Report Template

An index review report should follow a clear structure:

```text
Use case:
  listPendingOrders(tenantId, limit=25)

Business contract:
  filter tenant + status, created_at/id DESC, 5-column DTO

Environment:
  PostgreSQL version, host/container resources, JDBC driver
  table rows, table size, data distribution, stats timestamp

Baseline:
  SQL text + representative parameters
  EXPLAIN before: node types, estimated/actual rows, buffers
  repeated execution durations and HTTP/JDBC latency if measured

Proposed change:
  CREATE INDEX ... ON (tenant_id, status, created_at DESC, id DESC)
  index size, expected write impact, migration approach

After:
  EXPLAIN after + same SQL/params/data
  buffers, rows, timing, result hash/equality

Trade-offs:
  storage, index maintenance, WAL, pool, replica, other queries

Decision:
  KEEP / REVISE / REJECT, with reasons
  rollback plan and post-deploy monitoring
```

Separate **hypotheses**, **observed measurements**, **evaluations**, and **decisions**. If the test environment does not mirror production traffic, document that limitation rather than presenting lab timings as production SLOs.

## 29. Common Thinking Traps

| Misconception | Why It Is Wrong |
| --- | --- |
| “Query is slow, so index every `WHERE` column.” | Creates redundant indexes, hurts writes, and ignores `ORDER BY`. |
| “If an index exists, PostgreSQL will always use it.” | Planner decides by cost, statistics, and parameters. |
| “`Seq Scan` is a bug.” | Often optimal on small tables or queries reading most rows. |
| “`EXPLAIN cost=100` means 100 ms.” | Cost is a unitless optimizer estimate, not elapsed time. |
| “`EXPLAIN ANALYZE` only simulates without running.” | It executes the statement; DML produces real side effects. |
| “Faster once after adding an index proves victory.” | Caches and background noise deceive; repeat runs and check buffers. |
| “`Index Only Scan` never touches the heap.” | MVCC visibility maps can still force heap fetches. |
| “Covering indexes always beat key-only indexes.” | `INCLUDE` adds size/write cost that may outweigh gains on small `LIMIT`s. |
| “Partial index `PENDING` always activates when Java binds `status=PENDING`.” | Generic plans cannot assume predicates from bind parameters. |
| “Composite B-tree on `(tenant, status)` sorts the whole tenant by time.” | `status` in the middle fragments chronological ordering across statuses. |
| “`LIMIT 25` means the DB only read 25 rows.” | Underlying scans/filters/sorts may read hundreds of thousands of rows. |
| “Deleting 1 million rows shrinks DB file size immediately.” | MVCC/vacuum typically reuses space instead of truncating files. |
| “Indexes only affect reads, not writes.” | Index maintenance, WAL, storage, vacuum, and migration costs all rise. |
| “`CREATE INDEX CONCURRENTLY` has zero operational impact.” | Still consumes resources, waits on transactions, takes brief locks, and can go invalid. |
| “A clean plan on tenant 42 suffices for every tenant.” | Skew and prepared plans can behave very differently across tenants. |
| “Tests passing on H2 prove PostgreSQL planner behavior.” | Cost models, index types, MVCC, and dialects differ completely. |

## 30. Verification Checklist Before Concluding

1. Confirm **lab database** and test role—no production URLs or credentials in mutating steps.
2. Define the exact use case: filters, projection, ordering, `LIMIT`, tenant scope, and correctness.
3. Seed representative synthetic data and run `ANALYZE` before capturing the baseline.
4. Record PostgreSQL version, table size, SQL text, and parameters.
5. Save `EXPLAIN (ANALYZE, BUFFERS)` **before the index**.
6. Pick one candidate index justified by filter + sort requirements.
7. Create the index in the lab, record its size, and verify it is valid.
8. Measure **the exact same query and data** after adding the index across repeated runs.
9. Compare plan nodes, actual vs. estimated rows, buffers, sorting, and timings.
10. Verify **results and ordered IDs did not change**.
11. Test alternative parameters, data skew, and custom/generic plans if real queries bind parameters.
12. Inspect index size, write overhead, WAL, and other affected queries.
13. Do not treat a specific node name as the end goal; optimize **business value + resource cost**.
14. Plan migrations with proper privileges, headroom, monitoring, and rollback.
15. Schedule post-deployment monitoring against real workloads to confirm SLOs.

## 31. Self-Check Questions

**Q1.** Before adding an index, `EXPLAIN` shows `Seq Scan`. Can you immediately conclude the query is poorly designed?

**No.** `Seq Scan` can be optimal for small tables or broad filters. Inspect actual rows, buffers, selectivity, and measured execution time.

**Q2.** Why does the lesson use `ORDER BY created_at DESC, id DESC` instead of `created_at DESC` alone?

Because `id` establishes a deterministic order when multiple orders share the same timestamp, stabilizing pagination and matching index order.

**Q3.** Does `cost=5000` in `EXPLAIN` mean the query takes 5 seconds?

**No.** `cost` is a relative optimizer unit used to compare candidate plans, not milliseconds or seconds.

**Q4.** After adding an index, `Execution Time` dropped and `shared hit` also dropped. How should you interpret that?

The new plan likely touched fewer shared buffer pages. Verify actual rows, cache state, system load, and multiple runs; never equate `shared read` with physical disk I/O.

**Q5.** Does composite index `(tenant_id, status, created_at DESC, id DESC)` automatically satisfy `ORDER BY created_at DESC` when filtering only by `tenant_id`?

**Not reliably.** Because `status` precedes `created_at` in the index, different statuses are grouped separately; rows across the entire tenant are not ordered globally by `created_at`. The planner may still need a `Sort`.

**Q6.** With `INCLUDE(total_cents)`, is PostgreSQL guaranteed never to read the heap?

**No.** It provides all columns needed to consider an index-only scan, yet the MVCC visibility map may still force heap fetches, or the planner may pick another plan.

**Q7.** Why might partial index `WHERE status='PENDING'` be skipped when JDBC queries `status=?`?

Because a generic prepared plan does not know the runtime parameter at planning time, so it cannot assume the partial index predicate holds for all values.

**Q8.** Should you set `enable_seqscan=off` in production to force PostgreSQL to use indexes?

**No.** That is strictly a lab diagnostic toggle; forcing planner settings can severely slow other queries. Fix root causes and measure.

**Q9.** Does `EXPLAIN (ANALYZE, BUFFERS) UPDATE ...` modify rows?

**Yes.** `EXPLAIN ANALYZE` executes the `UPDATE`. Run it only in isolated environments or carefully controlled transactions, never as a dry run.

**Q10.** Why can adding an index slow down writes?

Because every insert/update/delete may have to update the extra index structure, generating more WAL, I/O, storage usage, and vacuum/maintenance work.

**Q11.** Can `CREATE INDEX CONCURRENTLY` run inside a standard transaction-wrapped migration?

**No.** PostgreSQL forbids running it inside an ordinary transaction block; configure migration tools accordingly and monitor for invalid indexes on failure.

**Q12.** After optimizing the PostgreSQL query, the Java API still has high p95 latency. What should you check?

Measure the full request path: connection pool wait, query counts/N+1, DTO mapping/serialization, external calls, network, caches, and CPU. DB Execution Time is only one piece.

**Q13.** Can an `EXPLAIN` result on a small tenant prove an index helps a large tenant?

**No.** Data skew, row counts, and prepared plans can differ drastically. Sample representative parameters and check total workload impact.

**Q14.** When should you keep a new index?

When evidence proves key use cases improve substantially, SQL output stays identical, and write, storage, migration, and operational costs stay within acceptable budgets.

## Conclusion

**Observing query execution plans before and after adding an index** is an exercise in **data-driven decision-making**. Writing a correct SQL query is only the starting point; you must understand which access path the planner picks, how many rows and buffers it touches, where time goes, and whether the new index truly improves the target workload.

In Java persistence, measure the SQL of **real use cases**, test on isolated PostgreSQL with representative data, capture `EXPLAIN (ANALYZE, BUFFERS)` before and after, inspect selectivity/sorting/estimated vs. actual rows, and verify business outputs match. Finally, weigh write, WAL, disk, migration, backup, and operational costs before shipping. **A good index is not one that is always used—it is one that helps the system meet business goals at reasonable total cost while preserving consistency, security, and recoverability.**
