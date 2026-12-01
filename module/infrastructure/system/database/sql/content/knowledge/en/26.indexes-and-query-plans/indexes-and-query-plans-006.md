# Distinguishing Estimated Plans from Executed Plans in SQL

When a query runs slowly, we usually want to know **how the database management system intends to execute it**: reading the whole table or using an index, filtering first or joining first, where sorting happens, how many rows are estimated, and how much work is involved.

In PostgreSQL, the two primary inspection commands are:

- **`EXPLAIN`**: asks the query planner/optimizer to generate and display the **estimated plan**, **without executing the main query**.
- **`EXPLAIN ANALYZE`**: **executes the query**, collects runtime metrics, and displays **the plan alongside actual statistics**.

The difference is not merely the amount of output. It directly affects how you interpret `cost`, `rows`, `actual time`, `loops`, how you evaluate index effectiveness, and **the safety of the measurement**.

> **`EXPLAIN` answers "what does the optimizer plan to do?"; `EXPLAIN ANALYZE` answers "how did the query actually run in this execution?"**

This lesson belongs to the **Database SQL** module, chapter **Indexes and Query Plans**, using PostgreSQL as the primary DBMS. Examples focus on comparing **estimates against execution**, rather than treating every plan difference as a bug or assuming **Index Scan is always better than Sequential Scan**.

## 1. What Is an Execution Plan?

A SQL statement declares **the desired result**, usually without specifying every internal operation step-by-step. For example:

```sql
SELECT
    order_id,
    order_date,
    total_amount
FROM orders
WHERE customer_id = 42
ORDER BY order_date DESC
LIMIT 5;
```

To produce the result, PostgreSQL must decide several things:

- Read `orders` via **Sequential Scan** or **Index Scan**?
- Can a suitable index locate `customer_id = 42`?
- Does the result need a `Sort`, or does the index already supply the right order?
- Since only the final 5 rows are returned, can execution stop early via `LIMIT`?
- How many rows will match the condition?
- What is the estimated page I/O and CPU processing cost?

A **query plan** is the tree of operations chosen by the optimizer. In PostgreSQL it is typically displayed as a **tree of plan nodes**.

Illustrative example:

```text
Limit
  └─ Index Scan using idx_orders_customer_date on orders
       Index Cond: (customer_id = 42)
```

Reading bottom-up:

1. `Index Scan` locates rows matching the index key condition.
2. `Limit` requests only the required number of rows.
3. Results are emitted in order if the index and query conditions permit.

Another possible plan could be:

```text
Limit
  └─ Sort
       Sort Key: order_date DESC
       └─ Seq Scan on orders
            Filter: (customer_id = 42)
```

Both plans return the **exact same SQL result**, yet cost and execution time differ depending on table size, data distribution, indexes, memory, and cache state.

**Note:** node names and plan shapes in these examples are illustrative only. PostgreSQL may pick a different plan depending on version, configuration, and statistics.

## 2. Two Levels of Observation: Estimated vs. Executed

| Characteristic | `EXPLAIN` | `EXPLAIN ANALYZE` |
|---|---|---|
| Executes the main query? | **No** | **Yes** |
| Shows plan structure? | Yes | Yes |
| Shows estimated `cost`? | Yes | Yes |
| Shows estimated `rows`? | Yes | Yes |
| Shows estimated `width`? | Yes | Yes |
| Shows `actual time`? | No | Yes, if node timing is enabled |
| Shows `actual rows` and `loops`? | No | Yes |
| Can show `BUFFERS`? | Commonly used in `ANALYZE` measurements | Yes |
| Can modify data when used with DML? | Does not execute the main DML | **Yes, executes real DML** |
| Suitable for previewing `UPDATE`/`DELETE`? | Yes, to see the estimated plan | Only when accepting the impact or controlling rollback |
| Usable as observed performance measurement? | No | Yes, though measurement variance must be understood |

**Foundational conclusion:** an estimated plan is not a record of what happened. Conversely, an executed plan is only an observation of **one or several runs** under specific conditions, not a promise for all future runs.

### 2.1. Basic Syntax

Inspect the estimated plan:

```sql
EXPLAIN
SELECT *
FROM orders
WHERE customer_id = 42;
```

Execute and measure simultaneously:

```sql
EXPLAIN ANALYZE
SELECT *
FROM orders
WHERE customer_id = 42;
```

Explicit options form:

```sql
EXPLAIN (ANALYZE, BUFFERS, TIMING OFF)
SELECT *
FROM orders
WHERE customer_id = 42;
```

With `TIMING OFF`, PostgreSQL skips collecting per-node timings as normally done, reducing per-node timing overhead; **overall execution time can still be displayed**.

## 3. Reading Estimate Fields: cost, rows, and width

An estimated PostgreSQL plan line might look like:

```text
Index Scan using idx_orders_customer on orders
    (cost=0.29..15.71 rows=20 width=24)
```

Explanation:

| Field | Meaning | Should Not Be Misread As |
|---|---|---|
| `cost=0.29..15.71` | **Estimated** cost from startup to node completion | 0.29 to 15.71 milliseconds |
| `rows=20` | **Estimated** rows the node will emit per execution | Guaranteed to be exactly 20 rows |
| `width=24` | **Estimated** average width of one output row, in bytes | File/table size or column count |
| `Index Scan` | Access method using an index | Guaranteed faster than every `Seq Scan` |
| `Index Cond` | Condition usable at the index access step | The query's entire filter predicate |

### 3.1. Cost Is a Relative Planner Unit

`cost` is expressed in PostgreSQL's internal cost units, modeled from page reads, tuple/operator CPU processing, and configuration parameters.

For example:

```text
cost=0.29..15.71
```

is read as:

- **Startup cost ~0.29:** estimated cost before the first output row can be produced.
- **Total cost ~15.71:** estimated cost if the node runs to completion under that plan.

Never write:

> "The query is estimated to take 15.71 ms."

Because **cost is not milliseconds**. Two plans are ranked relatively by the planner's cost model and cost parameters. They are not real-time wall clocks.

### 3.2. Rows Is Estimated Cardinality

`rows=20` may stem from:

- Estimated table row count.
- Value distributions in statistics.
- Filter condition selectivity.
- Correlations across conditions.
- Uniqueness / index metadata.
- Estimates after `JOIN`, `GROUP BY`, `LIMIT`.

If PostgreSQL estimates **20 rows** when only **1 row** actually matches, the SQL is not necessarily wrong. It simply means the optimizer held an assumption about distribution/row count that did not match that run.

### 3.3. Width Is Estimated Row Size

`width=24` means PostgreSQL estimates each output row of the node averages around 24 bytes based on column types and statistics. Do not conclude the table occupies only `24 × rows` bytes on disk, because page headers, tuple headers, indexes, TOAST, and overhead also exist.

`width` affects cost estimates for sorting, hashing, data movement, and memory usage.

## 4. Reading Actual Fields: time, rows, and loops

With `EXPLAIN ANALYZE`, a line might look like:

```text
Index Scan using idx_orders_customer on orders
  (cost=0.29..15.71 rows=20 width=24)
  (actual time=0.026..0.101 rows=20 loops=1)
```

**This is an illustrative format, not a measured run from your environment.**

Now there are two groups of information:

1. **Estimated:** `cost`, `rows`, `width` produced by the planner.
2. **Actual:** `actual time`, `rows`, `loops` collected while the query ran.

### 4.1. Actual Time Is in Milliseconds

`actual time=0.026..0.101` typically indicates:

- Measured time until the node emits its first row.
- Measured time until the node finishes.
- Units are **milliseconds**.
- Values are reported **per node invocation**, averaged when multiple loops occur.

Unlike `cost`, this is real measured time from the `ANALYZE` execution. Still, it includes instrumentation overhead and reflects current cache/server state.

### 4.2. Actual Rows and Loops

`actual rows=20 loops=1` means the node emitted about 20 rows in one invocation.

If:

```text
actual rows=3 loops=100
```

then `rows=3` is the **average per node invocation**, while `loops=100` shows the node ran 100 times. Total rows emitted across all invocations are approximately:

\[
3 \times 100 = 300.
\]

Do not compare `estimated rows=3` directly against `actual rows=300` if 300 is actually **the sum across 100 loops** while the actual label reports the per-loop average.

### 4.3. Actual Rows Is Not the Initial Table Row Count

If an `Aggregate` node computes `COUNT(*)`:

```sql
SELECT COUNT(*)
FROM orders;
```

the Aggregate node emits **one row** (the count value), even though the scan node underneath read hundreds of thousands of rows.

Always check **which specific node** a number belongs to. `actual rows=1` on `Aggregate` does not mean the query only read one row from the table.

### 4.4. Overall Execution Time

At the bottom of `EXPLAIN ANALYZE`, you usually see:

```text
Planning Time: 0.185 ms
Execution Time: 0.463 ms
```

- `Planning Time`: reported query planning duration.
- `Execution Time`: reported query execution duration.
- This is **not** total end-user perceived latency from clicking a button until the UI finishes rendering.

When `EXPLAIN ANALYZE` runs a SELECT, the DBMS gathers results to measure them without streaming the full result set to a client like a normal SELECT. Network transfer, client serialization, UI rendering, and application logic are not fully captured as in a real request.

## 5. Self-Contained PostgreSQL Practice Dataset

Let's create a **100,000-row** orders table to observe varied plan shapes. Do not run in production; `generate_series` populates synthetic practice data.

### 5.1. Creating the Table

```sql
CREATE TABLE lesson327_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    order_date DATE NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('PAID', 'PENDING', 'CANCELLED')),
    region_code VARCHAR(12) NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0)
);
```

### 5.2. Generating 100,000 Orders

```sql
INSERT INTO lesson327_orders (
    customer_id,
    order_date,
    status,
    region_code,
    total_amount
)
SELECT
    ((g.n - 1) % 5000) + 1,
    DATE '2024-01-01' + ((g.n - 1) % 730),
    CASE
        WHEN g.n % 10 = 0 THEN 'CANCELLED'
        WHEN g.n % 5 = 0 THEN 'PENDING'
        ELSE 'PAID'
    END,
    CASE
        WHEN g.n % 20 = 0 THEN 'SOUTH'
        ELSE 'NORTH'
    END,
    (100 + (g.n % 5000))::NUMERIC(12, 2)
FROM generate_series(1, 100000) AS g(n);
```

Dataset properties:

- **100,000 orders** total.
- **5,000 customer IDs** (1 to 5000), each appearing **20 times**.
- `PAID` status: **80,000 rows**.
- `PENDING`: **10,000 rows**.
- `CANCELLED`: **10,000 rows**.
- `SOUTH` region: **5,000 rows**.
- `NORTH` region: **95,000 rows**.
- Notably: since `n % 20 = 0` implies `n % 10 = 0`, **every SOUTH order has status CANCELLED**.

This distribution is deliberate to demonstrate why **selectivity estimates across two correlated columns** can err.

### 5.3. Gathering Planner Statistics

```sql
ANALYZE lesson327_orders;
```

Here `ANALYZE` collects/updates **statistics** so the planner can estimate row counts and selectivity.

**Do not confuse:**

- `ANALYZE lesson327_orders;`: updates table statistics.
- `EXPLAIN ANALYZE SELECT ...;`: **executes the explained query** and measures runtime metrics.

Both commands contain the word **ANALYZE**, yet their purposes are completely different.

### 5.4. Verifying Dataset Characteristics

```sql
SELECT
    COUNT(*) AS total_orders,
    COUNT(DISTINCT customer_id) AS customers,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders,
    COUNT(*) FILTER (WHERE status = 'PENDING') AS pending_orders,
    COUNT(*) FILTER (WHERE status = 'CANCELLED') AS cancelled_orders,
    COUNT(*) FILTER (WHERE region_code = 'SOUTH') AS south_orders
FROM lesson327_orders;
```

The source data is generated deterministically so the counts above are known in advance, whereas **exact plans and timings** still depend on PostgreSQL and the environment.

## 6. First Use of EXPLAIN: Viewing Estimates Only

Run:

```sql
EXPLAIN
SELECT
    order_id,
    order_date,
    total_amount
FROM lesson327_orders
WHERE customer_id = 42;
```

Without an index on `customer_id`, PostgreSQL will likely choose `Seq Scan`.

An **illustrative** plan snippet:

```text
Seq Scan on lesson327_orders
  (cost=0.00..2167.00 rows=20 width=22)
  Filter: (customer_id = 42)
```

`cost` and `width` values here are **reading examples**, not guaranteed measurements on every machine.

Meaning:

- `Seq Scan`: PostgreSQL plans to scan the table sequentially.
- `Filter`: checks `customer_id = 42` on scanned rows.
- `rows=20`: planner expects roughly 20 matching rows.
- `cost=...`: cost model units, **not ms**.

Crucially: you **do not yet know how many rows are actually emitted, how many pages are read, or how long it takes**. `EXPLAIN` gives only the estimated plan.

### 6.1. No actual time with Plain EXPLAIN

If the output lacks `actual time`, `actual rows`, or `loops`, that is normal. You did not ask for execution or measurement.

Never write a comment like:

> "The query actually ran a Seq Scan in 2 ms" based solely on `cost=...`.

### 6.2. EXPLAIN Can Run on UPDATE Without Modifying Data

```sql
EXPLAIN
UPDATE lesson327_orders
SET status = 'PAID'
WHERE customer_id = 42;
```

PostgreSQL plans the UPDATE, **without executing the main UPDATE statement**.

Still, do not treat every planning-phase operation as guaranteed side-effect-free in all edge cases (such as unusual user-defined functions). For normal practice workflows, the rule to remember is **without `ANALYZE`, PostgreSQL does not execute the explained DML command**.

## 7. Using EXPLAIN ANALYZE: Observing Real Execution

Try:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id,
    order_date,
    total_amount
FROM lesson327_orders
WHERE customer_id = 42;
```

On the sample dataset, customer 42 has exactly **20 rows**.

An output snippet **strictly for illustrating how to read**:

```text
Seq Scan on lesson327_orders
  (cost=0.00..2167.00 rows=20 width=22)
  (actual time=0.015..5.834 rows=20 loops=1)
  Filter: (customer_id = 42)
  Rows Removed by Filter: 99980
  Buffers: shared hit=900
Planning Time: 0.167 ms
Execution Time: 5.862 ms
```

Never copy these timings, costs, or buffer counts as real benchmark results: they depend on **version, hardware, data, cache, and configuration**.

Key details:

- Planner estimated `rows=20`.
- Actual node emitted `rows=20`.
- `loops=1`: node executed once.
- `Rows Removed by Filter: 99980`: rows failing the filter predicate in this single-loop example.
- `Buffers: shared hit=900`: recorded buffer cache accesses, **not milliseconds**.
- `Execution Time`: measured runtime for this run.

### 7.1. Why Is `Rows Removed by Filter` Not Deleted Rows?

It is strictly **the number of rows discarded from the node's output by the filter**, not a `DELETE` of table data.

### 7.2. Where Can You Compare Estimated vs. Actual?

Compare:

```text
rows=20             -- planner estimate
actual rows=20      -- observed result per loop
loops=1             -- loop count
```

If `estimated rows=500` while `actual rows=20`, the planner **overestimated by 25x** at that node. Such errors can distort `JOIN`, `Sort`, or index choices.

## 8. Creating an Index and Comparing Plans

Create an index supporting customer lookup and descending date order:

```sql
CREATE INDEX lesson327_orders_customer_date_idx
    ON lesson327_orders (
        customer_id,
        order_date DESC
    );
```

Inspect again:

```sql
EXPLAIN
SELECT
    order_id,
    order_date,
    total_amount
FROM lesson327_orders
WHERE customer_id = 42
ORDER BY order_date DESC
LIMIT 5;
```

A likely plan shape:

```text
Limit
  └─ Index Scan using lesson327_orders_customer_date_idx
       on lesson327_orders
       Index Cond: (customer_id = 42)
```

Because the index is ordered by `customer_id` then `order_date DESC`, with an equality filter on `customer_id`, PostgreSQL can retrieve rows in date order **without a separate Sort node**.

### 8.1. EXPLAIN Does Not Prove the Index Made It Faster

`EXPLAIN` tells you **the planner picked** the index, not the actual speed when executed.

To observe execution:

```sql
EXPLAIN (ANALYZE, BUFFERS, TIMING OFF)
SELECT
    order_id,
    order_date,
    total_amount
FROM lesson327_orders
WHERE customer_id = 42
ORDER BY order_date DESC
LIMIT 5;
```

Check:

- Does `Index Scan` or `Bitmap Heap Scan` appear?
- Is `Sort` absent?
- What is `actual rows` at `Limit`?
- Which page types appear in `Buffers`?
- What is `Execution Time` in this run?

### 8.2. Compare the Exact Same Query—Do Not Change the Problem Mid-Test

When comparing before/after an index, keep identical:

- SQL text.
- Filter predicates.
- Dataset.
- Parameters.
- Isolation and environment as closely matched as possible.

Never compare `SELECT *` before an index against `SELECT order_id` after an index and conclude the index made it faster: **the returned payload changed**.

### 8.3. There Is No Guarantee the Planner Always Picks Index Scan

Even when an index exists, PostgreSQL may choose `Seq Scan` if scanning the table is estimated cheaper—for example when most rows match or the table is small. That **does not by itself prove the index was built wrong**.

## 9. Why Is Seq Scan Sometimes the Better Plan?

Consider:

```sql
EXPLAIN (ANALYZE, BUFFERS, TIMING OFF)
SELECT
    COUNT(*)
FROM lesson327_orders
WHERE status = 'PAID';
```

**80,000 out of 100,000 rows** match the condition—roughly 80%.

When examining most of a table, sequential reading can outperform traversing an index and jumping across scattered heap pages. The planner may pick `Seq Scan` (or a parallel scan depending on configuration/table size).

Conversely:

```sql
SELECT *
FROM lesson327_orders
WHERE customer_id = 42;
```

needs only **20/100,000 rows** (0.02%), where a suitable index is usually very beneficial.

### 9.1. Plan Selection Is a Cost Problem

Avoid applying slogans like:

- "Index Scan is always better."
- "Seq Scan means an index is missing."
- "Index Scan fetches fewer rows so it's definitely faster."

The planner weighs row counts, distribution, ordering, random I/O cost, cache state, row width, and other factors. **An index is not the answer to every query**.

## 10. Explaining Index Scan, Index Only Scan, and Bitmap Scan

### 10.1. Index Scan

`Index Scan` uses an index to find matching rows, then may visit the heap table to retrieve columns absent from the index.

Example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id,
    total_amount
FROM lesson327_orders
WHERE customer_id = 42;
```

Index `(customer_id, order_date DESC)` locates customer 42, yet `total_amount` and `order_id` are not in that index key, so table access is still needed in many cases.

### 10.2. Index Only Scan

An index can include all columns needed by the query:

```sql
CREATE INDEX lesson327_orders_customer_cover_idx
    ON lesson327_orders (customer_id)
    INCLUDE (order_date, total_amount);
```

Then:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_date,
    total_amount
FROM lesson327_orders
WHERE customer_id = 42;
```

PostgreSQL **may** use `Index Only Scan`, though that **does not guarantee zero heap reads** in every situation: checking MVCC tuple visibility may still require heap fetches if the visibility map cannot confirm all-visible pages.

Output may show:

```text
Heap Fetches: 0
```

or a number greater than 0.

**Do not call a plan "truly heap-free index-only" solely from the node name**; check `Heap Fetches` in actual metrics.

### 10.3. Bitmap Index Scan + Bitmap Heap Scan

For conditions returning a moderate number of rows scattered across the table, PostgreSQL may use:

```text
Bitmap Heap Scan on lesson327_orders
  Recheck Cond: (...)
  └─ Bitmap Index Scan on ...
       Index Cond: (...)
```

Key things to read:

- `Bitmap Index Scan` collects matching row/page locations from the index.
- `Bitmap Heap Scan` reads the corresponding data pages.
- `Recheck Cond` and `Rows Removed by Index Recheck` (if present) describe re-verification needed in certain bitmap cases, especially lossy bitmaps.

Do not compare `Bitmap Index Scan.actual rows` directly to final result rows without understanding **what parent and child nodes do**.

## 11. actual rows and loops in a JOIN

A `JOIN` query may use `Nested Loop`:

```text
Nested Loop
  (actual rows=300 loops=1)
  -> Seq Scan on customers
       (actual rows=100 loops=1)
  -> Index Scan on orders
       (actual rows=3 loops=100)
```

This is an **illustrative plan**.

Read it as follows:

- The outer table emits 100 rows.
- For each outer row, the inner index node executes once.
- The inner node averages 3 rows per loop across 100 loops.
- Total rows emitted by the inner node are roughly `3 × 100 = 300`.

### 11.1. Do Not Misread or Mis-Multiply actual rows

Many readers see `actual rows=3 loops=100` and conclude the query read only 3 rows, or think the planner misestimated by 100x when seeing `rows=3`. That is a misreading if you ignore **per-loop** semantics.

Estimated `rows` is the expected row count per invocation of the node. In PostgreSQL, `actual rows` when `loops > 1` is also reported as a per-loop average. To find total rows passing through the node, account for loop count.

### 11.2. A Small Cardinality Error Can Flip JOIN Strategy

If the planner thinks the outer side has 100 rows when 100,000 rows actually appear, the inner Index Scan gets called far more often than expected. Cumulative cost skyrockets.

This is why **an estimation error at a lower node** can cause a terrible JOIN plan for the entire query, even though a single Index Scan probe is super fast.

### 11.3. Hash Join and Merge Join

PostgreSQL can also choose:

- `Hash Join`: builds a hash table from one side and probes with the other.
- `Merge Join`: joins two streams sorted on compatible keys.
- `Nested Loop`: for each row on one side, probes matching rows on the other.

No strategy is universally best at all times. What matters is that the planner **accurately estimates scale and distribution** to pick the right join method.

## 12. Rows Removed by Filter vs. Output Rows

Example:

```text
Seq Scan on lesson327_orders
  (actual rows=20 loops=1)
  Filter: (customer_id = 42)
  Rows Removed by Filter: 99980
```

If the dataset has exactly 100,000 rows and scans once, the simple reading is:

- 20 rows passed the node's filter.
- 99,980 rows were rejected by the filter.
- Roughly 100,000 rows were examined at this node.

However, do not apply this addition mechanically everywhere when you have:

- `loops > 1`.
- `LIMIT` causing early termination.
- Bitmap rechecks.
- Join filters or multi-level filters.
- Parallel scans reporting multi-worker averages.
- Rows filtered out across multiple tree levels.

**Each plan line describes one specific node**, not the entire query automatically.

## 13. Large Gaps Between Estimated Rows and Actual Rows

Suppose a node shows:

```text
(cost=... rows=5000 width=...)
(actual time=... rows=50 loops=1)
```

The planner expected 5,000 rows when only 50 existed—a **100x overestimate**.

Or:

```text
(cost=... rows=10 width=...)
(actual time=... rows=10000 loops=1)
```

The planner expected 10 rows when 10,000 existed—a **1,000x underestimate**.

These are clues to investigate, not standalone proof that the entire query is definitely slow.

### 13.1. Common Causes

- Stale statistics after heavy data changes.
- Severe **data skew** on a specific value.
- Correlated filter conditions unknown to the planner.
- Expressions or functions hindering selectivity estimation.
- Skewed data across tenants.
- Query parameters with vastly differing selectivities.
- Statistical model missing multi-column/multi-table relationships.
- Multi-level JOINs compounding estimation errors.

### 13.2. One Comparison Alone Does Not Prove Root Cause

A gap between estimated and actual **can** push the planner into a bad plan, yet you must examine how it affects parent nodes, buffer counts, actual timings, and business context.

The goal is not making every estimate match actuals to the exact digit, but helping the planner choose a fast, stable execution strategy.

## 14. Practice Example on Correlated Data

The `lesson327_orders` dataset has a deliberate correlation:

- `region_code = 'SOUTH'` appears only when `n % 20 = 0`.
- Those exact rows also have `status = 'CANCELLED'`.

Therefore:

```sql
SELECT COUNT(*)
FROM lesson327_orders
WHERE region_code = 'SOUTH'
  AND status = 'PAID';
```

returns **0 matching rows**.

Yet if an optimizer relies solely on single-column probabilities assuming independence:

\[
P(\text{SOUTH}) \approx 0.05,\quad
P(\text{PAID}) \approx 0.80.
\]

A naive independence estimate yields:

\[
100000 \times 0.05 \times 0.80 = 4000.
\]

**4,000 is a hypothetical figure from a naive independence model, not a claim that PostgreSQL definitely outputs `rows=4000`.** PostgreSQL may use additional statistics, internal clamping, and version-specific heuristics.

### 14.1. Comparing Both Plan Types

```sql
EXPLAIN
SELECT
    order_id
FROM lesson327_orders
WHERE region_code = 'SOUTH'
  AND status = 'PAID';
```

Then:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id
FROM lesson327_orders
WHERE region_code = 'SOUTH'
  AND status = 'PAID';
```

On the sample dataset, actual rows equal **0**, whereas estimated rows may be non-zero.

This directly illustrates:

> Statistics-based estimates do not automatically capture tight dependencies between columns.

### 14.2. Extended Statistics in PostgreSQL

PostgreSQL supports **extended statistics** for certain multi-column relationships:

```sql
CREATE STATISTICS lesson327_region_status_stats (
    dependencies,
    mcv
)
ON region_code, status
FROM lesson327_orders;

ANALYZE lesson327_orders;
```

Then re-run `EXPLAIN` and `EXPLAIN ANALYZE` for the same query.

- `dependencies` describes functional dependencies between columns.
- `mcv` records frequent multi-column value combinations.

These statistics **can improve** certain multi-column selectivity estimates. There is no guarantee every plan changes or every estimate becomes exact. Support and effectiveness depend on query predicates and PostgreSQL version.

### 14.3. Statistics Cannot Fix Every Correlation

Complex correlations across multiple tables, JOINs, expressions, rapidly mutating data, or unusual predicates remain hard to estimate. Sometimes the right fix is:

- Redesigning the SQL query.
- Adding a targeted index.
- Defining appropriate constraints.
- Restructuring data/tables if business logic permits.
- Refining statistics.
- Changing how queries are prepared/parameterized.

Do not just crank up statistics targets at all costs.

## 15. Updating Statistics: ANALYZE vs. EXPLAIN ANALYZE

### 15.1. ANALYZE Collects Statistics

```sql
ANALYZE lesson327_orders;
```

PostgreSQL updates statistics for the planner. It uses sampling; not every statistic is a 100% exact count.

### 15.2. EXPLAIN ANALYZE Executes a Query

```sql
EXPLAIN ANALYZE
SELECT COUNT(*)
FROM lesson327_orders;
```

This **executes SELECT COUNT(*)** and measures the plan. It does not update the table's optimizer statistics the way `ANALYZE lesson327_orders` does.

### 15.3. AUTOVACUUM, AUTOANALYZE, and Stale Statistics

PostgreSQL has automated maintenance and statistics collection. Even so, right after bulk or unusual data modifications, statistics may lag behind the latest distribution when you measure.

If `EXPLAIN ANALYZE` reveals massive cardinality errors, check statistics freshness before concluding the planner "doesn't know how to use an index".

### 15.4. VACUUM Is Not ANALYZE

`VACUUM` handles MVCC maintenance and space reclamation, whereas `ANALYZE` collects planner statistics. PostgreSQL offers `VACUUM ANALYZE` to combine both when appropriate.

Do not confuse `VACUUM` updating the visibility map with `ANALYZE` updating selectivity estimates; they have distinct effects.

## 16. What Does BUFFERS Tell You?

Run:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id,
    order_date,
    total_amount
FROM lesson327_orders
WHERE customer_id = 42;
```

A node might display:

```text
Buffers: shared hit=12 read=3
```

How to read it:

- `shared hit=12`: page requests satisfied from PostgreSQL's shared buffer cache.
- `shared read=3`: page requests that had to be read into shared buffers per instrumentation.
- Counts represent **block accesses**, not milliseconds.
- Parent nodes **accumulate child node buffer activity**, so never sum buffer lines across all nodes in the tree—that double-counts.

### 16.1. Shared Hit Does Not Mean "Free CPU"

A buffer hit avoids reading a page into shared buffers at that moment, yet CPU work, memory access, MVCC visibility checks, and tuple processing still occur. Reading from shared buffers does not mean a query takes zero time.

### 16.2. Shared Read Does Not Always Mean Slow Physical Disk

A page missing from PostgreSQL shared buffers can still be served from the **operating system page cache** rather than physical storage hardware. Thus, never equate `shared read` 1-to-1 with physical disk I/O operations.

### 16.3. Temp and Local Buffers

Some operations may report:

- `temp read`/`temp written`: temporary blocks from operations like sorts/hashes spilling past memory limits.
- `local hit/read`: local buffers for session temporary tables.
- `shared dirtied/written`: pages dirtied or written during execution.

Their presence and meaning depend on operators, data, configuration, and version.

### 16.4. I/O Timing Requires Suitable Instrumentation

When PostgreSQL is configured to track I/O timings, plans can also show metrics such as `I/O Timings`. Availability depends on settings like `track_io_timing` and version.

Never assume a plan without `I/O Timings` performed zero I/O.

## 17. Timing ON vs. TIMING OFF

Both commands:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*)
FROM lesson327_orders;
```

and:

```sql
EXPLAIN (ANALYZE, BUFFERS, TIMING OFF)
SELECT COUNT(*)
FROM lesson327_orders;
```

execute the SELECT and collect row counts. However, with `TIMING OFF`:

- PostgreSQL skips per-node fine-grained timing measurement.
- `actual time=...` is no longer displayed on individual nodes.
- `actual rows`, `loops`, and buffer statistics still appear.
- Overall `Execution Time` can still be reported in appropriate configurations.

### 17.1. Why Is Turning Timing Off Sometimes Helpful?

Measuring per-node timing adds overhead. If a query runs millions of loops, clock-reading and instrumentation overhead can distort timing measurements.

When focusing strictly on **cardinality, loop counts, and buffers**, `TIMING OFF` removes that timing overhead.

### 17.2. TIMING OFF Still Does Not Equal "Application Time"

Even with per-node timing disabled, `EXPLAIN ANALYZE` still omits full network round-trips, client row serialization, Java/app processing, and UI rendering.

To evaluate end-to-end performance, combine **database measurements** with **application-level timing**.

## 18. Parallel Plans Make Reading Loops Trickier

PostgreSQL can execute some queries in parallel. A plan may include:

```text
Gather
  Workers Planned: 2
  Workers Launched: 2
  └─ Parallel Seq Scan on lesson327_orders
       (actual rows=... loops=3)
```

Numbers here illustrate tree structure only.

### 18.1. Workers Planned vs. Workers Launched

- `Workers Planned`: number of workers the planner expected to spawn.
- `Workers Launched`: number of workers actually started at runtime.

They can differ depending on server load and configuration limits.

### 18.2. Actual Rows and Loops in Parallel Execution

`actual rows`/`loops` may aggregate across leader and worker executions. Inspect `VERBOSE` output or per-worker breakdowns to understand exact work distribution.

Never assume a query read only a tiny slice just by glancing at a single worker's `actual rows` without reading the whole plan.

### 18.3. Parallel Does Not Automatically Mean Faster

Spawning workers, splitting work, and gathering tuples incurs overhead. For small queries, single-threaded execution can beat parallel plans. The planner picks based on cost, and `EXPLAIN ANALYZE` lets you observe real execution.

## 19. LIMIT, Sort, and Early Stopping

Consider:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id,
    customer_id,
    order_date
FROM lesson327_orders
WHERE customer_id = 42
ORDER BY order_date DESC
LIMIT 5;
```

An index `(customer_id, order_date DESC)` can let PostgreSQL **read in the required order and stop early** after the needed rows.

Without a suitable index, the plan may have to:

1. Read many rows.
2. Filter customer 42.
3. Sort.
4. Take the top 5 rows.

### 19.1. `LIMIT 5` Does Not Mean Reading Only 5 Table Rows

Without an ordered access path, the database may read and compare huge numbers of rows before knowing which 5 come first.

Always inspect **the child nodes beneath Limit** in `EXPLAIN ANALYZE`.

### 19.2. Top-N Sort

Some plans use `top-N heapsort` instead of a full sort. Actual output may show:

```text
Sort Method: top-N heapsort  Memory: ...
```

This tells you **which sorting algorithm actually ran inside the Sort node**, unlike plain `EXPLAIN` which only shows `Sort`.

### 19.3. LIMIT Does Not Stabilize Results If ORDER BY Lacks a Unique Tie-Breaker

If two orders share the same `order_date`, `LIMIT 5` with `ORDER BY order_date DESC` can pick different tied rows across runs or plans. If business logic demands deterministic results, add a tie-breaker key:

```sql
ORDER BY order_date DESC, order_id DESC
LIMIT 5
```

To fully back this order with an index, design the index accordingly. Never chase speed while forgetting **business ordering correctness**.

## 20. Sorts or Hashes Exceeding Memory

When PostgreSQL executes a `Sort`, an actual plan may report:

```text
Sort Method: quicksort  Memory: 2048kB
```

or:

```text
Sort Method: external merge  Disk: 16384kB
```

These lines are **formatting examples**, not measurements from this dataset.

The difference:

- In-memory `quicksort`: data fits within the memory budget allotted to the sort.
- `external merge`: sorting spilled to temporary disk space.
- `Hash`/`Hash Join` operators similarly report memory usage and batch counts.

`EXPLAIN` estimates sort/hash cost, yet **only an executed plan** reveals the actual sort method and runtime spill metrics.

**Do not blindly raise `work_mem` whenever you see a disk sort**. Depending on query structure and concurrent connections, raising per-operation memory can cause severe RAM pressure. Evaluate the whole workload.

## 21. Critical Warning: EXPLAIN ANALYZE Executes UPDATE, DELETE, INSERT

This is the highest-risk difference between the two plan modes.

### 21.1. EXPLAIN UPDATE Plans Only

```sql
EXPLAIN
UPDATE lesson327_orders
SET status = 'PAID'
WHERE customer_id = 42;
```

The UPDATE **is not executed** in this standard plan preview.

### 21.2. EXPLAIN ANALYZE UPDATE Actually Modifies Rows

```sql
EXPLAIN ANALYZE
UPDATE lesson327_orders
SET status = 'PAID'
WHERE customer_id = 42;
```

**This actually runs the UPDATE.** Without wrapping it in a rolled-back transaction, rows are modified and committed.

Similarly:

- `EXPLAIN ANALYZE DELETE FROM ...` actually deletes rows.
- `EXPLAIN ANALYZE INSERT INTO ...` actually inserts rows.
- `EXPLAIN ANALYZE MERGE ...` actually executes DML operations where supported by the DBMS.

Never run these directly as a "preview tool" in production.

### 21.3. Pattern for Testing DML Inside a Rolled-Back Transaction

In a practice database, a controlled pattern is:

```sql
BEGIN;

EXPLAIN (ANALYZE, BUFFERS, WAL)
UPDATE lesson327_orders
SET total_amount = total_amount + 1
WHERE customer_id = 42;

ROLLBACK;
```

PostgreSQL still **executes the UPDATE** to gather metrics. `ROLLBACK` reverts transactional database changes.

**However, understand the limitations**:

- Consumed sequence/identity values are usually **not rolled back**.
- Triggers can fire external side effects that cannot roll back.
- User-defined functions can call external systems.
- The transaction still generates load, locks, and WAL while running.
- The measured DML can block concurrent users.
- On critical data, rollback does not turn execution into "zero risk".

For production, use a replica/staging environment or an approved test workflow rather than assuming `BEGIN`/`ROLLBACK` is always harmless.

### 21.4. WAL as an Extra Measurement Option

The `WAL` option displays Write-Ahead Log metrics in supporting PostgreSQL versions. It helps gauge write volume for DML, and should only be used when you fully control **executing the statement**.

## 22. EXPLAIN ANALYZE on SELECT Still Requires Caution

Most read-only SELECTs are appropriate targets for `EXPLAIN ANALYZE`. Still:

- A SELECT can invoke a **VOLATILE** function with side effects.
- Some functions can write data or call external systems.
- A SELECT can acquire row locks if using `FOR UPDATE`.
- A very heavy query can consume CPU, RAM, and I/O, impacting concurrent users.

Therefore **`EXPLAIN ANALYZE SELECT`** should not be treated as unconditionally safe in every environment and for every expression. Understand the query, permissions, data volume, and resource impact.

## 23. FORMAT TEXT and FORMAT JSON

By default PostgreSQL outputs a human-readable text plan:

```sql
EXPLAIN (FORMAT TEXT)
SELECT *
FROM lesson327_orders
WHERE customer_id = 42;
```

You can request JSON structure:

```sql
EXPLAIN (FORMAT JSON)
SELECT *
FROM lesson327_orders
WHERE customer_id = 42;
```

Or an executed plan in JSON:

```sql
EXPLAIN (
    ANALYZE,
    BUFFERS,
    TIMING OFF,
    FORMAT JSON
)
SELECT *
FROM lesson327_orders
WHERE customer_id = 42;
```

### 23.1. When to Use JSON?

JSON format helps automated analysis tools, storing metric history, or comparing structured fields programmatically.

Example properties include:

- `Node Type`.
- `Plan Rows`.
- `Plan Width`.
- `Actual Rows`.
- `Actual Loops`.
- `Startup Cost` / `Total Cost`.
- Buffer and timing fields when collected.

Do not diff entire JSON strings as frozen text across PostgreSQL versions: field names and presentation can evolve. When building tooling, parse structured attributes and handle optional fields gracefully.

### 23.2. VERBOSE, SETTINGS, and SUMMARY

Additional options:

```sql
EXPLAIN (
    ANALYZE,
    VERBOSE,
    BUFFERS,
    SETTINGS,
    SUMMARY,
    TIMING OFF
)
SELECT *
FROM lesson327_orders
WHERE customer_id = 42;
```

- `VERBOSE`: adds detail on output columns, expressions, and aliases.
- `SETTINGS`: lists planner-relevant settings differing from defaults.
- `SUMMARY`: controls summary timing/planning metadata.
- `BUFFERS`: includes buffer access counts.
- `TIMING OFF`: disables per-node timing while retaining other key metrics.

You do not need every flag on every run. Start with **the question you need answered** and pick appropriate options.

## 24. Why Can Two EXPLAIN ANALYZE Runs Report Different Times?

Same SQL, same table, and same index do not guarantee identical millisecond timings across runs.

Causes:

- Data pages are already in PostgreSQL cache vs. needing reads.
- OS page cache state differs.
- Competing CPU/disk workloads.
- Autovacuum or background tasks interfering.
- Concurrent sessions and lock contention.
- Parallel plans launching different worker counts.
- Differing memory, session, or parameter settings.
- JIT compilation kicking in when applicable.
- Clock measurement and instrumentation overhead.

### 24.1. Warm Cache vs. Cold Cache

The first run may read many blocks into memory; the second hits warm cache.

If the first run takes 100 ms and the second takes 10 ms, **do not conclude your index made it 10x faster** if cache state or workload changed between runs.

### 24.2. Measure Repeatedly Without "Cherry-Picking"

For grounded comparisons:

1. Keep data and configuration comparable.
2. Record exact SQL and parameters.
3. Run multiple trials.
4. Compare medians/distributions rather than a single lowest timing.
5. Inspect plan shape, rows, buffers, and timing together.
6. Monitor application p95/p99 if end-user latency is the goal.

**No need for production-scale benchmarking in this lesson**; these are principles for interpreting execution results accurately.

## 25. An Estimated Plan Does Not Guarantee Future Actual Plans Stay Identical

`EXPLAIN` displays the plan chosen **for the current query, statistics, parameters, and environment**.

Plans can change due to:

- Table growth or shifting distributions.
- `ANALYZE` refreshing statistics.
- Adding or dropping indexes.
- Planner and cost configuration changes.
- PostgreSQL version upgrades.
- `WHERE` parameters with different selectivities.
- Statement preparation / plan caching changes.
- Changes in partitioned or related tables.

### 25.1. Same SQL, Different Parameters

```sql
SELECT *
FROM lesson327_orders
WHERE status = 'PAID';
```

matches 80% of rows.

```sql
SELECT *
FROM lesson327_orders
WHERE region_code = 'SOUTH';
```

matches only 5% of rows.

These predicates have vastly different selectivities, so the planner may pick different access paths when suitable indexes exist.

### 25.2. Prepared Statements: Generic Plan vs. Custom Plan

In PostgreSQL, a prepared query can use a **custom plan** tailored to specific parameter values or a **generic plan** reused across many values, depending on planner heuristics and execution history.

This means a measurement with a rare parameter value does not necessarily represent common parameters.

When investigating JDBC or framework queries, verify:

- Is the query prepared?
- What are the actual bound parameter values?
- Is the plan customized per value or reused generically?
- Do session settings differ?

Do not blame every gap between manual EXPLAIN and application execution solely on indexes.

### 25.3. Manual Literal EXPLAIN Differs from Parameterized App Execution

If the app executes with parameters:

```sql
WHERE customer_id = ?
```

while you test with a literal:

```sql
WHERE customer_id = 42
```

plans may differ due to prepare/plan caching or parameter differences.

For accurate comparisons, reproduce **how the application actually executes the statement**, not merely a look-alike query.

## 26. How to Read a Plan Tree in a Logical Order

Read from leaf nodes upward and check **the right metrics**.

### Step 1. Identify the Query and Expected Row Count

First clarify:

- Should the query return 1 row, a few rows, or millions of rows?
- Is `WHERE` selective?
- Can `JOIN` multiply rows?
- At what grain does `GROUP BY` emit one row?
- Can `LIMIT` stop execution early?

### Step 2. Locate Scan Nodes

Check:

- `Seq Scan`.
- `Index Scan`.
- `Index Only Scan`.
- `Bitmap Heap Scan`.
- `Parallel Seq Scan`.

Read `Index Cond` and `Filter` carefully; never assume every `WHERE` predicate becomes an index condition.

### Step 3. Compare Estimated Rows vs. Actual Rows

Compare **on the exact same node** and factor in `loops`.

If a node estimates 10 yet actually emits 10,000, trace how that error ripples into parent nodes and joins.

### Step 4. Spot Heavy-Work Nodes

Especially look for:

- `Nested Loop` invoking an inner node thousands of times.
- `Sort` spilling to disk.
- `Hash` splitting into multiple batches.
- `Aggregate` processing huge row counts.
- Nodes reading huge input only to discard nearly all of it in `Filter`.

### Step 5. Check BUFFERS and Timing

If the query is slow, determine whether it comes from:

- Heavy block hits/reads.
- Resource-intensive sorts or hashes.
- Repeated table lookups.
- Bad cardinality estimates driving poor join choices.
- Lock waits or external contention outside the plan.

### Step 6. Propose an Evidence-Based Change

Depending on root cause:

- `ANALYZE` if statistics are stale.
- An index aligned with filters/order/joins.
- Query restructuring to prune rows earlier.
- Extended statistics for correlated columns.
- Narrowing row width/output columns.
- Controlled configuration tuning.
- Reducing concurrency or lock contention.

### Step 7. Re-Measure Under Identical Conditions

Do not treat "the plan now shows Index Scan" as the final goal. The goal is **appropriate runtime and resource usage** with exact SQL correctness.

## 27. Comparing Two Plans: Which Metrics Matter Most?

No single metric tells the whole story. A structured comparison:

| Aspect | Before Change | After Change | Question to Ask |
|---|---|---|---|
| Plan shape | Seq Scan + Sort | Index Scan + Limit | Was total work reduced? |
| Estimated rows | 20 | 20 | Did the planner predict row counts accurately? |
| Actual rows | 20 | 5 at Limit | Compare matching node types and semantics |
| Rows Removed by Filter | High | Lower | Which node discards rows, and did execution stop early? |
| Buffer accesses | High | Low | Were cache conditions comparable? |
| Execution Time | Measured | Measured | Run multiple trials, never rely on one sample |
| Planning Time | Measured | Measured | Is it significant compared to execution? |
| DML side effects | None for pure SELECT | None for pure SELECT | For UPDATE/DELETE, ensure transaction safety |

**Never compare two `actual rows` values from different node levels to compute a speedup ratio.** For instance, `actual rows=5` at `Limit` after indexing vs. `actual rows=20` at `Seq Scan` before indexing describe two different positions in the plan tree.

## 28. Common Misconceptions

### Misconception 1. Cost Equals Real Time

Wrong. `cost=0.29..15.71` is an internal cost unit; `actual time=...` is measured duration in ms.

### Misconception 2. EXPLAIN Executes the Query

No. Plain `EXPLAIN` only plans. To measure real execution, use `EXPLAIN ANALYZE`.

### Misconception 3. EXPLAIN ANALYZE Only "Previews" UPDATE

Dangerously wrong. `EXPLAIN ANALYZE UPDATE` **runs a real UPDATE**; it can modify data, acquire locks, and generate WAL.

### Misconception 4. ROLLBACK Makes DML Measurement Completely Side-Effect-Free

Not completely. Sequences/identities and external triggers may not roll back; resource consumption and lock contention still occur during execution.

### Misconception 5. Index Scan Is Always Better Than Seq Scan

No. When filtering returns most of the table, sequential scanning can beat massive random index lookups.

### Misconception 6. Index Only Scan Guarantees Zero Heap Reads

No. Check `Heap Fetches` in the executed plan; MVCC and visibility map state govern whether heap checks occur.

### Misconception 7. Rows=10 Means the Query Definitely Returns 10 Rows

No. Estimated `rows` is a prediction. For actuals, also check which node, filters, LIMIT, and loops apply.

### Misconception 8. Actual rows=3 loops=100 Means Only 3 Rows Total

Wrong. PostgreSQL reports `actual rows` as a per-loop average; total rows here are roughly 300.

### Misconception 9. Aggregate rows=1 Means Only One Row Was Read

Wrong. `COUNT(*)` emits one summary row after scanning potentially huge numbers of input rows.

### Misconception 10. Rows Removed by Filter Means Deleted Rows

No. It counts rows excluded from **that node's output** by the filter predicate.

### Misconception 11. Buffers shared hit Means Disk Accesses

No. Hits come from shared buffer cache; even `shared read` does not prove physical disk I/O due to OS cache.

### Misconception 12. Summing Buffers Across All Nodes Gives the Total

Parent node buffer counts include child work; summing across all nodes double-counts.

### Misconception 13. One EXPLAIN ANALYZE Run Is a Reliable Benchmark

No. Runtime varies with cache state, concurrent load, workers, instrumentation overhead, and environment.

### Misconception 14. ANALYZE Table and EXPLAIN ANALYZE Are the Same

Wrong. `ANALYZE table` gathers statistics; `EXPLAIN ANALYZE query` executes and measures a query.

### Misconception 15. Planner Misestimation Means PostgreSQL Has a Bug

It can stem from stale stats, skew, correlations, parameters, or model limits. Diagnose instead of immediately declaring the optimizer broken.

### Misconception 16. `SELECT *` and Selecting a Few Columns Produce Identical Plans

Not necessarily. Row width and index-only eligibility can change the chosen plan.

### Misconception 17. LIMIT 5 Means Scanning Only 5 Rows

No. If sorting or filtering lacks a matching index, the engine may inspect many rows to find the top 5.

### Misconception 18. Creating a New Index Forces the Planner to Use It

No. The planner picks plans by estimated cost. An unbeneficial index for that condition will be skipped.

### Misconception 19. Manual EXPLAIN Always Matches App Prepared Queries

Not necessarily, due to generic/custom plans, parameter values, and session settings.

### Misconception 20. EXPLAIN ANALYZE Measures Total User Experience

No. It measures database-side execution per instrumentation, omitting full network, app logic, ORM overhead, and UI rendering.

## 29. Practice Exercises with Solutions

Exercises use `lesson327_orders` created in Section 5. Exact `cost`, `actual time`, and `Buffers` vary by environment so they have no fixed numeric answers. Only row counts determined by `generate_series` have exact answers.

### Exercise 1. Distinguishing Two Statements

```sql
EXPLAIN SELECT COUNT(*) FROM lesson327_orders;

EXPLAIN ANALYZE SELECT COUNT(*) FROM lesson327_orders;
```

**Question:** which one actually runs the SELECT?

**Answer:** the second one, `EXPLAIN ANALYZE`. The first outputs only the estimated plan.

### Exercise 2. Reading Cost

A plan shows `cost=0.00..1500.00`. Can you conclude the query takes 1,500 ms?

**Answer:** no. Cost is not milliseconds; it is the planner's estimated cost unit.

### Exercise 3. Reading rows and width

```text
Seq Scan on lesson327_orders
  (cost=0.00..2200.00 rows=20 width=24)
```

**Answer:** the planner estimates the scan will output 20 rows averaging about 24 bytes per row. No actual row counts or execution timings are present.

### Exercise 4. Reading actual time

```text
(actual time=0.020..2.400 rows=20 loops=1)
```

**Answer:** in this run, the node emitted 20 rows over one loop; the two timestamps in ms show measured time to first row and completion.

### Exercise 5. Actual rows and loops

```text
(actual rows=4 loops=250)
```

**Question:** roughly how many total rows were emitted across those loops?

**Answer:** `4 × 250 = 1000`. Remember `actual rows` is reported as a per-loop average—never conclude only 4 rows total.

### Exercise 6. Cardinality Error

Estimated `rows=1000`, actual `rows=10 loops=1`.

**Answer:** the planner overestimated by roughly **100x** at that node. Check statistics, filter predicates, and downstream impact on parent nodes.

### Exercise 7. Counting Orders for Customer 42

```sql
SELECT COUNT(*)
FROM lesson327_orders
WHERE customer_id = 42;
```

**Answer:** **20**, because `((n-1)%5000)+1` repeats exactly 20 times across 100,000 rows. Estimated plan rows should be close to 20 after `ANALYZE`, though never guaranteed exact.

### Exercise 8. Using EXPLAIN vs. ANALYZE for Customer 42

```sql
EXPLAIN
SELECT *
FROM lesson327_orders
WHERE customer_id = 42;

EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM lesson327_orders
WHERE customer_id = 42;
```

**Answer:** the first shows the estimated plan and rows/cost; the second executes the SELECT and reports actual rows/loops/buffers and timing (per selected options).

### Exercise 9. Why Can the Plan Change After Adding an Index?

```sql
CREATE INDEX lesson327_orders_customer_date_idx
    ON lesson327_orders(customer_id, order_date DESC);
```

**Answer:** PostgreSQL gains a new access path ordered by customer and date. For selective conditions, the index can avoid a sequential scan or sort, though planner usage is not guaranteed.

**Note:** if you already created this index in Section 8, do not re-run `CREATE INDEX` with the same name. This exercise explains the effect of having the index.

### Exercise 10. Is a Sort Needed?

Query:

```sql
SELECT *
FROM lesson327_orders
WHERE customer_id = 42
ORDER BY order_date DESC
LIMIT 5;
```

**Answer:** `(customer_id, order_date DESC)` can allow ordered retrieval without a separate `Sort` node. Verify with `EXPLAIN` and `EXPLAIN ANALYZE`; never assume one fixed plan across all configurations.

### Exercise 11. Does `LIMIT 5` Mean Reading Only Five Table Rows?

**Answer:** no. Many rows may still be read to filter and sort if no suitable ordered access path exists. Check nodes beneath `Limit`.

### Exercise 12. Why Might Finding PAID Use Seq Scan?

**Answer:** 80,000 out of 100,000 rows are PAID. When most of the table must be examined, sequential scanning can be cheaper than random index lookups.

### Exercise 13. How Many Rows Match SOUTH and PAID?

```sql
SELECT COUNT(*)
FROM lesson327_orders
WHERE region_code = 'SOUTH'
  AND status = 'PAID';
```

**Answer:** **0**, because every SOUTH row comes from `n % 20 = 0`, which also satisfies `n % 10 = 0` (CANCELLED).

### Exercise 14. Why Might the Planner Estimate Non-Zero?

**Answer:** if statistics do not capture the correlation between `region_code` and `status`, the selectivity model may predict rows even when zero exist. Extended statistics can help in some cases.

### Exercise 15. How Do the Two ANALYZEs Differ?

```sql
ANALYZE lesson327_orders;

EXPLAIN ANALYZE
SELECT COUNT(*) FROM lesson327_orders;
```

**Answer:** the first gathers planner statistics on the table. The second executes and measures the SELECT, rather than updating optimizer statistics.

### Exercise 16. Meaning of `Buffers: shared hit=20 read=4`

**Answer:** shared buffer access counts; hits came from pages already in shared buffers, reads brought pages into shared buffers. Do not equate this directly to 24 physical disk reads or 24 ms.

### Exercise 17. Why Not Sum Buffers Across All Nodes?

**Answer:** parent node statistics include child node activity. Summing every line double-counts.

### Exercise 18. Index Only Scan Still Has Heap Fetches

**Answer:** MVCC visibility checks still hit the heap when the visibility map does not allow skipping heap checks. Always check actual `Heap Fetches`, not just the node name.

### Exercise 19. How to Measure DML Cost More Safely?

```sql
BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
UPDATE lesson327_orders
SET total_amount = total_amount + 1
WHERE customer_id = 42;

ROLLBACK;
```

**Answer:** `EXPLAIN ANALYZE` genuinely updates rows inside the transaction, and rollback reverts transactional changes. However, the run still consumes resources/locks, and sequences or external triggers may not roll back; run only in an appropriate environment.

### Exercise 20. Does EXPLAIN UPDATE Modify Data?

```sql
EXPLAIN
UPDATE lesson327_orders
SET status = 'PAID'
WHERE customer_id = 42;
```

**Answer:** PostgreSQL plans the statement without executing the main UPDATE. This is the right option to inspect the estimated plan when you do not want to execute DML.

### Exercise 21. Is Actual Time Equal to HTTP Request Time?

**Answer:** no. `EXPLAIN ANALYZE` timings exclude full network transit, ORM work, application processing, and UI rendering.

### Exercise 22. When to Use TIMING OFF?

```sql
EXPLAIN (ANALYZE, BUFFERS, TIMING OFF)
SELECT COUNT(*)
FROM lesson327_orders;
```

**Answer:** when you want actual rows/loops and buffer counts while minimizing per-node timing overhead. Overall `Execution Time` can still be reported.

### Exercise 23. Parallel Scan with Workers Launched Differing from Workers Planned

**Answer:** actual runtime worker availability can differ from the planner's target. Inspect worker counts and loops to understand work distribution, not just a single row count on the parallel node.

### Exercise 24. Evaluating a Disk-Spilling Sort

A plan shows `Sort Method: external merge Disk: ...`.

**Answer:** the Sort node used temporary disk files/space; check the volume being sorted, ordering indexes, query structure, and memory settings. Never raise `work_mem` system-wide without considering concurrent queries.

### Exercise 25. Manual Plan Differs from App Plan Despite Identical SQL

**Answer:** differences can stem from parameters, generic vs. custom prepared plans, session settings, statistics, or parameter data types. Reproduce how the app actually executes, rather than running `EXPLAIN` with a different literal.

### Exercise 26. Choosing the Right Tool for Three Goals

| Goal | Recommended Tool |
|---|---|
| Preview what the optimizer plans to do | `EXPLAIN` |
| Know actual rows/loops and executed timing | `EXPLAIN ANALYZE` |
| Update planner statistics after large data loads | `ANALYZE table_name` |

**Answer:** matches the tool column above. Never confuse the roles of these three commands.

## 30. Practical Workflow for Slow Queries

When facing a slow query, a sound workflow is:

1. **Read the SQL and verify expected correctness**: which keys, how many rows, what ordering.
2. **Run `EXPLAIN` first** to inspect the estimated plan without executing data modifications, especially with DML.
3. **Choose safe measurements**: for pure SELECTs in an appropriate environment, use `EXPLAIN (ANALYZE, BUFFERS)`; for DML, consider staging or rolled-back transactions with full awareness of their limits.
4. **Read the tree bottom-up**; inspect `Seq Scan`, `Index Scan`, `Join`, `Sort`, and `Limit`.
5. **Compare estimated rows vs. actual rows** on **the same node**, factoring in `loops` and parallel workers.
6. **Check buffers, Sort Method, Heap Fetches, and overall timing** instead of comparing `cost` alone.
7. **Diagnose discrepancies**: stale statistics, skew, correlated columns, missing indexes, row-multiplying joins, or parameter differences.
8. **Make controlled changes**: update statistics, add a fitting index, or rewrite the query when truly warranted.
9. **Re-measure multiple times** under comparable conditions—never declare improvement from a single warm-cache run.
10. **Verify end-to-end impact** in the application if reducing user latency is the goal.

## 31. Quick Reference Table

| Item | Key Takeaway |
|---|---|
| `EXPLAIN` | **Estimated** plan; does not execute the main SQL |
| `EXPLAIN ANALYZE` | Executes the SQL and measures **actual** execution |
| `cost=startup..total` | Planner's relative cost units, **not ms** |
| Estimated `rows` | Predicted row count for that node |
| `width` | Estimated average byte width of an output row |
| `actual time` | Measured node timing, in ms |
| `actual rows` | Reported actual rows for the node, normally per-loop average |
| `loops` | Number of times the node executed |
| `Rows Removed by Filter` | Rows discarded by filter, **not DELETE** |
| `BUFFERS` | Block access statistics, not duration |
| `shared hit` | Pages found in shared buffers |
| `shared read` | Pages read into shared buffers; does not prove physical disk I/O |
| `Seq Scan` | Can be optimal when reading most of a table |
| `Index Scan` | Often fits selective lookups |
| `Index Only Scan` | Check `Heap Fetches`, not just the node name |
| `Sort Method` | Shows actual algorithm/memory/disk usage at runtime |
| `Parallel` | Check worker counts and loops; do not treat as a single execution |
| `ANALYZE table` | Collects optimizer statistics |
| `Extended statistics` | Can improve estimates for correlated multi-column filters |
| `TIMING OFF` | Reduces per-node timing measurement overhead |
| DML + `EXPLAIN ANALYZE` | **Executes real DML**; can modify data |
| `ROLLBACK` on DML test | Reverts transactional rows, not all side effects |
| Prepared statements | Plans can vary by custom/generic mode and parameters |
| Benchmarks | Multiple runs, consistent conditions, mindful of cache and load |
| Ultimate goal | Correct query, reasonable resource usage, and target latency |

## 32. Conclusion

An **estimated plan** is the decision the optimizer makes from available metadata: table schemas, indexes, statistics, and its cost model. An **executed plan** adds the ground truth of a real run: which nodes actually executed, how many rows flowed through, loop counts, buffer pages, and measured durations.

Comparing both lets you answer critical questions:

- How many rows did PostgreSQL expect the condition to return, and how many actually matched?
- Did the planner choose `Seq Scan` because the table is small, because nearly everything matched, or because a helpful index is missing?
- Did a `Nested Loop` execute its inner node far more times than expected?
- Did a `Sort` spill to temporary disk?
- Did an `Index Only Scan` still incur heavy heap fetches?
- Is the query slow due to access path, cardinality misestimation, memory, cache, or external factors?

And always preserve the safety boundary: **`EXPLAIN ANALYZE` executes the query**. With `UPDATE`, `DELETE`, `INSERT`, or `MERGE`, measuring can alter real data. Start with `EXPLAIN` when you only want estimates; measure live execution only when you fully understand its impact in an appropriate test environment.

## References

- [PostgreSQL — EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html): `ANALYZE`, `BUFFERS`, `TIMING`, `FORMAT` options and warnings for DML execution.
- [PostgreSQL — Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html): reading cost, rows, width, plan nodes, and runtime statistics.
- [PostgreSQL — Planner Statistics](https://www.postgresql.org/docs/current/planner-stats.html): selectivity estimation statistics and extended statistics.
- [PostgreSQL — ANALYZE](https://www.postgresql.org/docs/current/sql-analyze.html): gathering statistics for the query planner.
- [PostgreSQL — Indexes](https://www.postgresql.org/docs/current/indexes.html): indexes, index access methods, and usage strategies.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): buffers, I/O, and observability statistics.
- [MySQL — EXPLAIN](https://dev.mysql.com/doc/refman/8.4/en/explain.html): MySQL explain syntax and plan fields, with version-dependent runtime capabilities.
- [SQLite — EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html): displaying SQLite access strategies, not directly equivalent to PostgreSQL `EXPLAIN ANALYZE`.
