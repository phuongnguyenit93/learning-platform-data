# Indexing Every Column or Optimizing Without Metrics

An orders table has 30 columns. The development team creates indexes on all 30 columns assuming every query will run faster. Afterward, the search page is still slow, order creation becomes slower than before, database storage grows sharply, and every import has to update numerous indexes.

Another team notices a query taking several seconds and immediately adds an index by guesswork. The query might run faster on small test data, yet on production data the optimizer still chooses a scan or write workloads degrade.

Both scenarios share one root flaw: **index design and performance tuning without grounding in workloads, execution plans, and measured metrics**. An index is an auxiliary structure helping the DBMS locate rows faster for specific access patterns. Every index also requires disk space, cache memory, write work, and maintenance. Adding indexes in the wrong places can slow a system down.

This lesson belongs to the **Common Design Mistakes** chapter of the **DATABASE_FUNDAMENTALS** module. The module builds foundations in database management systems, data models, table structures, keys and integrity constraints, normalization, SQL, transactions, concurrent access, indexing, and data warehouse operations.

After this lesson, learners can:

1. Explain how indexes speed up queries and what costs they introduce.
2. Recognize why indexing every column is an unjustified decision.
3. Choose indexes based on filter predicates, sort orders, joins, and read/write workloads.
4. Read execution plans and distinguish estimates from actual execution metrics.
5. Establish baselines, test hypotheses, and verify net benefits before rollout.
6. Detect duplicate, rarely used, or write-amplifying indexes.

Primary SQL examples use PostgreSQL; comparison sections include notes on MySQL/InnoDB, SQL Server, and SQLite. Syntax and optimizer capabilities vary by DBMS, version, configuration, and data.

## 1. What Problem Do Indexes Solve?

When a query needs to locate a subset of rows, the DBMS must find rows satisfying the conditions. Without a suitable access path, the engine may sequentially read many or all pages of the table and check each row. This is called a **sequential scan / table scan**.

An index is an auxiliary data structure storing keys sorted or organized in a way that allows locating matching rows without scanning the entire table in many cases.

Example table:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);
```

Query:

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001;
```

If the table holds millions of orders without a suitable index, the DBMS may have to read a large number of pages. An index on `customer_id` can help locate rows for customer `2001` faster.

```sql
CREATE INDEX idx_orders_customer
ON orders (customer_id);
```

However, having an index does not guarantee a query will use it. The optimizer weighs estimated costs across multiple plans, including rows to read, pages, selectivity, statistics, query order, and table access cost.

### 1.1. An Index Is Not a Full Copy of the Table

An index typically stores index keys along with row locators or necessary data depending on structure and engine. When a query needs columns absent from the index, the DBMS may have to visit the base table to fetch the remaining columns.

Thus, an index can reduce rows/pages searched while still requiring many table lookups. Conversely, a covering index can supply all required columns for a query, reducing table reads in certain cases.

### 1.2. Indexes Fit Specific Access Patterns

Indexes should be designed to support real queries, such as:

- Filtering by `customer_id`.
- Filtering by `tenant_id` and `status`.
- Filtering by a time range and sorting newest first.
- Joining two tables on keys.
- Searching by normalized prefixes or expressions.

There is no "one index good for all queries". An index helpful for query A may do nothing for query B.

## 2. Why Indexing Every Column Is a Mistake

Indexes assist reads in certain scenarios, yet add work to every related data modification.

### 2.1. Increased `INSERT` Cost

When inserting a row, the DBMS must not only write the row to the table, but also update every index containing corresponding keys. With 20 indexes, a single insert can trigger numerous index structure updates, log writes, and page modifications.

### 2.2. Increased `UPDATE` Cost

Updating an indexed column may force the DBMS to modify index entries. In certain engines and update patterns, changing an index key can force rows/index entries to be rewritten or versioned.

Indexes on rarely modified columns can help reads. Indexes across many frequently updated columns can substantially increase write amplification.

### 2.3. Increased `DELETE` Cost

When deleting a row, the DBMS must update or mark corresponding entries across all indexes. Physical cleanup mechanics vary by engine, yet more indexes always mean more maintenance work.

### 2.4. Disk Space and Cache Consumption

Indexes consume disk space. Frequently accessed index pages also compete for buffer/cache memory against data pages and other indexes.

Creating many rarely used indexes causes:

- Larger backups that can take longer.
- More resources spent on restores, rebuilds, and migrations.
- Cache memory polluted by low-value structures.
- Higher storage and cloud costs.

### 2.5. Increased Maintenance and Recovery Overhead

Indexes may require vacuuming, analyzing, reorganizing, or rebuilding depending on the DBMS. Certain index DDL operations consume CPU, I/O, and transaction logs and can impact write availability.

Unused indexes still slow down writes and raise operational costs. That is why indexes must be reviewed periodically using metrics.

### 2.6. Potential Increase in Write Contention

When concurrent transactions update the same index page or adjacent keys, the engine can experience contention. Certain workloads appending monotonically to the right edge of a B-tree can also create hot spots depending on engine and design.

Adding an index does not automatically cause deadlocks, yet indexes alter access paths and the set of locks queries acquire. Measure contention and check execution plans whenever write workloads degrade.

## 3. Choose Indexes Based on Queries, Not Column Count

Before creating indexes, gather important queries:

| Question | Example |
| --- | --- |
| Which columns appear in filter conditions? | `WHERE customer_id = ?` |
| Which columns are used for joins? | `orders.customer_id = customers.customer_id` |
| Which columns are used for sorting? | `ORDER BY ordered_at DESC` |
| Are there range filters? | `ordered_at >= ? AND ordered_at < ?` |
| How many rows does the query fetch? | 1 row, dozens, or 70% of the table? |
| Do the columns change frequently? | `status`, `updated_at`, `balance`. |
| How often does the query run? | 10 times/day or 5,000 times/second? |
| Where is the current bottleneck? | CPU, I/O, lock waits, network, or application? |

A 1-second query running once a month may matter less than a 30-ms query running thousands of times per second. Prioritize by total impact, not solely by single-execution duration.

### 3.1. Frequency and Total Cost

An initial ranking approach:

```text
Total query time in measurement window
    = execution count × average execution time
```

Example:

| Query | Calls/sec | Avg per call | Approx. DB time/sec |
| --- | ---: | ---: | ---: |
| A | 100 | 20 ms | 2 seconds |
| B | 1 | 800 ms | 0.8 seconds |
| C | 20 | 5 ms | 0.1 seconds |

Query A has the highest cumulative time even though each individual call is fairly quick. When prioritizing optimizations, also examine concurrency, p95/p99, CPU/I/O, and business impact.

## 4. Selectivity, Cardinality, and Data Distribution

**Cardinality** usually refers to the number of distinct values in a column or the number of rows in a result set, depending on context. **Selectivity** of a filter predicate usually expresses the fraction of rows matching the condition out of total rows.

Example table with 1,000,000 rows:

| Column | Distinct values (example) | Condition | Matching rows | Selectivity |
| --- | ---: | --- | ---: | ---: |
| `email` | ~1,000,000 | specific email | 1 | 0.0001% |
| `customer_id` | 100,000 | one customer | 10 | 0.001% |
| `status` | 4 | `status = 'PAID'` | 700,000 | 70% |
| `is_active` | 2 | `is_active = true` | 950,000 | 95% |

A condition matching very few rows has a low selectivity fraction, which many sources also describe as *highly selective*. Check how tools/documentation define the term, as usage sometimes flips between matching ratio and degree of selectivity.

### 4.1. Low-Cardinality Columns Are Not Automatically Useless

A single-column index on `status` may offer little help if queries typically retrieve 70% of rows. Reading the index followed by scattered heap lookups can cost more than a sequential scan.

However, low-cardinality columns can still be useful when:

- One value is rare, e.g., only 0.1% of rows have `status = 'FAILED'`.
- A partial/filtered index targets only rows needing tracking.
- Paired with a highly selective column in a composite index.
- An index covers the query or data is organized suitably.

### 4.2. Skewed Distributions Matter

Two tables with identical cardinality can have vastly different distributions. For instance, 99% of orders are `COMPLETED` and 1% are `PENDING`. An index on `status` can help queries seeking pending orders while offering no help for queries fetching completed orders.

Optimizers rely on statistics/histograms to estimate row counts. Stale statistics or statistics failing to capture skew can cause the optimizer to pick poor plans.

### 4.3. Small Tables May Need No Secondary Indexes

On a table of a few dozen rows, a sequential scan can be cheaper than an index lookup plus table access. Never create an index solely because a column appears in `WHERE`.

## 5. Composite Indexes: Column Order Matters

A composite index stores multiple columns in one index structure. It can support queries combining multiple conditions.

Suppose the query is:

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
  AND status = 'PAID'
ORDER BY ordered_at DESC
LIMIT 20;
```

An index to consider:

```sql
CREATE INDEX idx_orders_customer_status_date
ON orders (customer_id, status, ordered_at DESC);
```

Column order should reflect the workload:

- Equality columns are commonly placed before range/sort columns in many B-tree workloads.
- Ordering among equality columns depends on other queries, cardinality, distribution, and prefix reuse.
- Range columns generally affect usability of subsequent columns in search predicates.
- If sorting is required, matching `ASC`/`DESC` direction and index order can avoid a separate sort step in some cases.

### 5.1. Leftmost Prefix

With a B-tree index `(customer_id, status, ordered_at)`, queries filtering by:

- `customer_id`.
- `customer_id` and `status`.
- `customer_id`, `status`, and a range on `ordered_at`.

generally stand a good chance of leveraging the index well. A query filtering only by `status` without `customer_id` usually cannot exploit this index's prefix efficiently (some engines/versions support skip scans under specific conditions; do not assume it).

If another workload frequently queries `status` independently, a separate index or an overall index redesign for the full workload may be needed. Do not add one immediately before checking plans and write costs.

### 5.2. Do Not Reorder Columns by a Mechanical Rule

The rule "highest-cardinality column always goes first" does not hold for all cases. Evaluate:

- Actual equality and range predicates.
- Whether queries leverage prefixes.
- `ORDER BY`/`GROUP BY` ordering.
- Value distribution and frequency.
- Index size and update cost.
- Other queries sharing the index.

### 5.3. Example of Two Non-Equivalent Indexes

```sql
CREATE INDEX idx_a ON orders (customer_id, status);
CREATE INDEX idx_b ON orders (status, customer_id);
```

These two indexes are not freely interchangeable. `idx_a` fits queries filtering by customer or customer+status; `idx_b` may better fit queries filtering `status` first. Examine the full workload and measure on real data.

## 6. Covering Indexes and `INCLUDE`

A covering index contains enough information for the DBMS to return query results without reading the base table under certain conditions.

Example query:

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
ORDER BY ordered_at DESC
LIMIT 20;
```

In PostgreSQL:

```sql
CREATE INDEX idx_orders_customer_date_cover
ON orders (customer_id, ordered_at DESC)
INCLUDE (total_amount);
```

`customer_id` and `ordered_at` are key columns used for searching/ordering; `total_amount` is stored as payload to support index-only scans when visibility map conditions allow. `INCLUDE` does not make payload columns part of the search/sort key.

### 6.1. Covering Indexes Also Have Costs

Adding more columns makes the index larger, increasing cache pressure and write cost. If payload columns change frequently, the index also takes more updates. Only include columns that genuinely help key queries, and measure the gains.

### 6.2. DBMS Support Varies

- PostgreSQL supports `INCLUDE` on certain index types like B-tree; index-only scans also depend on the visibility map.
- SQL Server supports `INCLUDE` on nonclustered indexes.
- InnoDB/MySQL can form covering indexes by putting needed columns into secondary indexes; storing the primary key inside secondary indexes also impacts size.
- SQLite can use a covering index when the index holds all required columns.

## 7. Partial, Filtered, and Functional Indexes

You do not always need to index all rows or store raw column values.

### 7.1. Partial Indexes

PostgreSQL supports partial indexes, indexing only rows matching a predicate:

```sql
CREATE INDEX idx_orders_pending_recent
ON orders (ordered_at DESC)
WHERE status = 'PENDING';
```

This index is smaller than a full-table index if pending rows are a small fraction. It can support queries like:

```sql
SELECT order_id, ordered_at
FROM orders
WHERE status = 'PENDING'
ORDER BY ordered_at DESC
LIMIT 50;
```

The optimizer uses a partial index only when it can prove the query condition matches the index predicate. Predicates and query phrasing must align.

### 7.2. Filtered Indexes

SQL Server offers filtered indexes for a similar purpose:

```sql
CREATE INDEX IX_Orders_Pending
ON dbo.Orders (OrderedAt DESC)
WHERE Status = 'PENDING';
```

Predicate capabilities and limits depend on SQL Server. MySQL lacks general partial index syntax like PostgreSQL; generated columns or composite indexes may be considered depending on design and version.

### 7.3. Functional / Expression Indexes

If queries frequently normalize email using `lower(email)`:

```sql
SELECT customer_id
FROM customers
WHERE lower(email) = lower('User@example.test');
```

PostgreSQL can create an expression index:

```sql
CREATE INDEX idx_customers_lower_email
ON customers (lower(email));
```

This index supports the matching expression. If a query uses a different expression, cast, or collation, the optimizer may not use the index as expected.

Another approach is storing a separate normalized column, though you must keep it synchronized and apply matching constraints.

## 8. Keys, Constraints, and Indexes Are Not the Same

`PRIMARY KEY` and `UNIQUE` are typically enforced by the DBMS using indexes or equivalent structures. Yet not every index is a constraint, and indexes do not replace all integrity rules.

### 8.1. Primary Key and Unique

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);
```

A primary key uniquely identifies each row and disallows `NULL`. `UNIQUE` prevents duplicate values per DBMS semantics (`NULL` handling may vary). DBMSs usually create unique indexes to enforce these constraints.

There is no need to create an identical redundant index on `customer_id` if the primary key already has a suitable index.

### 8.2. Foreign Keys and Child-Side Indexes

Foreign keys guarantee referenced values point to valid parent rows. An index on the child FK column can speed up joins and help the DBMS locate child rows when deleting/updating parent rows.

However, automatic FK index creation differs across DBMSs:

- PostgreSQL does not automatically create an index on referencing columns in child tables.
- SQL Server does not automatically create indexes for foreign keys.
- InnoDB generally requires a matching index and may automatically create one on the FK column if absent.

Inspect existing indexes and workloads. Do not create a separate FK index redundant with a composite index that already has a matching leading prefix.

## 9. When Does the Optimizer Skip an Index?

Seeing that an index exists does not guarantee a query uses it. Common reasons:

1. The table is small, making a scan cheaper.
2. The predicate matches a large percentage of rows.
3. The index does not match column order or predicate.
4. The query applies functions/casts to the column, preventing standard index matching.
5. Data types or collations trigger implicit conversions.
6. Statistics are stale or fail to reflect distribution.
7. The query fetches many columns and random heap lookups cost more than a scan.
8. Skewed parameter values interact poorly with a cached plan.
9. The index cannot be used due to `OR` conditions, search patterns, or operators lacking a matching operator class.

### 9.1. Sargable Predicates

A predicate capable of leveraging an index is often called **sargable** (*search argument able*). Example:

```sql
-- Easier for a standard B-tree index on ordered_at to leverage:
WHERE ordered_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND ordered_at <  TIMESTAMPTZ '2027-01-01 00:00:00+00'
```

Compared with:

```sql
-- May fail to use a standard B-tree index on ordered_at:
WHERE DATE(ordered_at) = DATE '2026-12-15'
```

For the second expression, an appropriate expression index or rewriting into a time range may be required. Pay close attention to time zone and business-day semantics when rewriting.

### 9.2. Index Scans Are Not Always Better Than Sequential Scans

If a query returns most of the table, an index scan can incur heavy random heap I/O. A sequential scan reading pages sequentially can be cheaper.

The optimizer picks plans by estimated cost. The goal is not forcing every query onto an index, but achieving an appropriate overall cost.

## 10. Read Execution Plans Before Adding Indexes

An execution plan describes how the DBMS intends to execute or actually executed a query: scans, joins, sorts, aggregates, filters, and other operations.

### 10.1. PostgreSQL `EXPLAIN`

```sql
EXPLAIN
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
ORDER BY ordered_at DESC
LIMIT 20;
```

`EXPLAIN` shows the estimated plan without running the `SELECT` normally. Inspect:

- Scan nodes: `Seq Scan`, `Index Scan`, `Index Only Scan`, `Bitmap Heap/Index Scan`.
- Estimated rows and cost.
- `Filter` and `Index Cond`.
- Sorts, join methods, and aggregates.
- Whether the expected index is used.

### 10.2. `EXPLAIN ANALYZE`

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
ORDER BY ordered_at DESC
LIMIT 20;
```

`ANALYZE` executes the statement to collect actual timings and row counts. `BUFFERS` reveals buffer reads/writes. For `SELECT`, the query actually executes and consumes resources; for `INSERT`/`UPDATE`/`DELETE`, `EXPLAIN ANALYZE` modifies data.

When testing DML with side effects, use a rollback-able transaction and suitable test data:

```sql
BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
UPDATE orders
SET status = 'REVIEW'
WHERE order_id = -999999;

ROLLBACK;
```

Rollback does not undo every side effect outside the transaction, such as sequence advancement or external impacts via triggers/extensions. Test only in safe environments while understanding statement behavior.

### 10.3. MySQL and SQL Server

- MySQL provides `EXPLAIN`; supported versions offer `EXPLAIN ANALYZE`, which executes the statement to report actual metrics. Verify version and syntax; never run it on production DML just to inspect a plan.
- SQL Server provides estimated execution plans and actual execution plans; actual plans capture runtime metrics when queries run. Query Store can track plan history and workload performance.
- SQLite supports `EXPLAIN QUERY PLAN` to inspect access strategies.

Node names and cost estimation models differ. Never apply PostgreSQL plan interpretation verbatim to another DBMS.

### 10.4. Update Statistics After Major Data Changes

The optimizer needs statistics to estimate row counts, value distributions, and choose joins/scans. After bulk loads, mass deletes, or distribution shifts, statistics may become stale.

PostgreSQL example:

```sql
ANALYZE orders;
```

`ANALYZE` gathers planner statistics; it creates no indexes and does not guarantee plans will shift to faster ones. For workloads with correlated columns, PostgreSQL also supports extended statistics in certain cases. Let DBMS automatic statistics maintenance handle updates and intervene manually only with measurable justification.

## 11. Optimizing Without Metrics: Why Is It Dangerous?

Guesswork tuning usually starts from an untested assumption:

- "Large tables definitely need more indexes."
- "Queries with `WHERE` must have an index."
- "More indexes mean faster reads."
- "High CPU definitely means a missing index."
- "`EXPLAIN` showing `Index Scan` means the query is already optimal."
- "One fast run on a dev machine proves production performance."

These assumptions fail when the true bottleneck lies in network, locks, connection pools, sorts, joins, I/O, insufficient memory, plan caching, or application code.

### 11.1. Measure Before Changing

Collect a baseline:

- Query text / normalized queries and execution frequencies.
- p50, p95, p99 latencies.
- Throughput and error rates.
- CPU, I/O, buffer hits/reads, temp spills, and memory.
- Estimated rows vs. actual rows.
- Lock waits, deadlocks, connection waits, and replication lag.
- Write latency and transaction log / redo volume.

An index change might speed up `SELECT` yet slow down `INSERT`/`UPDATE`. Baselines must cover both read and write workloads.

### 11.2. Use Representative Data

Testing on a 1,000-row table does not predict behavior on a 100-million-row table. Test data should resemble production in:

- Row counts and record sizes.
- Cardinality, skew, and `NULL` ratios.
- Time/tenant distribution.
- Number of rows matching query conditions.
- Read/write ratios and concurrency.

Copying real sensitive data is unnecessary. Synthetic data preserving distributions and relationships can be generated instead.

## 12. Evidence-Based Optimization Process

A repeatable process:

1. **Identify symptoms:** where do users see slowness? Which queries? Since when?
2. **Measure baseline:** timing, frequency, p95/p99, CPU/I/O, locks, and write latency.
3. **Prioritize queries:** by total impact and business criticality.
4. **Capture execution plans:** estimated and actual on representative data.
5. **Find expensive nodes:** overly broad scans, huge sorts, misestimated joins, spills, or row-estimate mismatches.
6. **Form a hypothesis:** which index helps a specific predicate/order/join? Can the query be rewritten or statistics updated?
7. **Test one small change:** create the minimal index or revise the query in a test environment.
8. **Compare under identical conditions:** same dataset, concurrency, cache state, and measurement window.
9. **Evaluate side effects:** `INSERT`/`UPDATE`/`DELETE`, storage, backups, replication, maintenance.
10. **Roll out with control:** monitor metrics and keep a rollback/drop-index plan ready.
11. **Post-deployment review:** confirm the query actually uses the index and overall workload improves.

When creating indexes on live production tables, check how DDL impacts locks and availability. PostgreSQL supports `CREATE INDEX CONCURRENTLY` under appropriate conditions to reduce write blocking, though it runs longer, carries restrictions, and can leave an `INVALID` index if it fails; verify state before using or dropping. Online/in-place options in MySQL and SQL Server depend on engine, edition, version, and index type.

```mermaid
flowchart TD
    A["Performance symptom"] --> B["Measure workload baseline"]
    B --> C["Select high-impact queries"]
    C --> D["Inspect estimated/actual plans"]
    D --> E["Hypothesize root cause"]
    E --> F["Test small change in test env"]
    F --> G["Compare reads, writes, and resources"]
    G --> H{"Net benefit proven?"}
    H -->|No| I["Discard change / test next hypothesis"]
    H -->|Yes| J["Controlled deployment"]
    J --> K["Monitor production and review"]
```

### 12.1. Do Not Change Multiple Things at Once

If you simultaneously add 5 indexes, rewrite queries, increase memory, and adjust pool settings, it becomes nearly impossible to tell which change helped or caused a regression.

Change one small, well-reasoned piece at a time, save before/after plans, and record metrics. This keeps decisions explainable and reversible.

### 12.2. Measure Net Benefit

Do not compare `SELECT` latency alone. Consider:

```text
Net benefit =
    value of faster reads
    - added write cost
    - storage/cache/backup cost
    - maintenance and operational overhead
```

This is a qualitative mental model, not a literal monetary formula. Evaluate using workloads and service objectives.

## 13. Auditing Duplicate and Rarely Used Indexes

A database accumulates indexes over years: indexes from old migrations, indexes added during incidents, overlapping-prefix indexes, or indexes no longer serving current queries.

### 13.1. Duplicate or Overlapping Indexes

Example:

```sql
CREATE INDEX idx_orders_customer
ON orders (customer_id);

CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
```

The second index can support queries filtering only `customer_id` in many cases because `customer_id` is its prefix. Thus the first index might be redundant, yet do not conclude solely from names/columns:

- The single-column index may be smaller and faster for certain workloads.
- Unique constraints or differing operators/collations can make two indexes non-equivalent.
- Composite indexes may differ in `INCLUDE`, predicates, or sort direction.
- The engine may favor one index over another due to cache and cost.

Inspect full definitions, dependent constraints, usage statistics, and plans before dropping.

### 13.2. PostgreSQL: Inspecting Indexes and Usage Statistics

```sql
SELECT
    schemaname,
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
ORDER BY idx_scan ASC;
```

`idx_scan = 0` does not automatically prove an index is useless:

- Statistics may have been reset recently.
- The index may back a constraint or serve rare yet critical queries.
- Certain index types or access paths are not fully reflected in a single metric.
- The index may be used during unmonitored periods.

Check time since last statistics reset, cover a full workload cycle, verify dependencies, and review constraint definitions. Above all, never drop indexes backing `PK`/`UNIQUE` or business-critical indexes merely due to low scan counts.

### 13.3. Do Not Drop an Index After One Brief Observation

Before dropping:

1. Check whether the index backs a constraint.
2. Inspect query logs/plans across a full workload cycle.
3. Check batch jobs, reports, periodic jobs, and peak seasons.
4. Check if the index aids FK checks, sorts, uniqueness, or maintenance.
5. Prepare a rollback plan in case workloads degrade.

In PostgreSQL, `DROP INDEX CONCURRENTLY` can be used under supported conditions to reduce write blocking, though it has limitations (e.g., cannot run inside a transaction block). Syntax and equivalent options vary across DBMSs.

## 14. Differences Across DBMSs

| DBMS | Index Characteristics to Remember | Common Observability Tools |
| --- | --- | --- |
| PostgreSQL | B-tree default for many workloads; offers GIN, GiST, BRIN, hash, and expression/partial indexes as needed. | `EXPLAIN (ANALYZE, BUFFERS)`, `pg_stat_user_indexes`, `pg_stat_statements` if enabled. |
| MySQL/InnoDB | B-tree for many indexes; secondary indexes embed primary key; composite indexes rely on leftmost prefix; optimizer relies on statistics. | `EXPLAIN`, `EXPLAIN ANALYZE` in supported versions, Performance Schema, optimizer trace. |
| SQL Server | Clustered/nonclustered indexes, included columns, filtered indexes, and statistics. | Estimated/actual execution plans, Query Store, DMVs. |
| SQLite | B-tree indexes, composite/covering/partial indexes per version; simpler planner than large server DBMSs. | `EXPLAIN QUERY PLAN`, `ANALYZE`/statistics per version. |

### 14.1. PostgreSQL

Not every index is a B-tree. Examples:

- B-tree: common equality, range, and ordering predicates.
- GIN: multi-component data such as arrays, full-text search, or matching `JSONB` operators.
- GiST: certain spatial types, ranges, and operator-class queries.
- BRIN: very large tables with physical correlation to column values, such as time-ordered data.

Choose index types based on operators/queries and data types. GIN/GiST indexes carry write costs and characteristics different from B-tree; never choose one merely because its name sounds fitting.

### 14.2. MySQL/InnoDB

InnoDB uses a clustered index, usually the primary key, to organize table rows. Secondary indexes store the secondary key alongside the primary key to locate rows. An overly wide primary key bloats every secondary index.

Composite indexes typically follow leftmost-prefix usage. Inspect `EXPLAIN` and `EXPLAIN ANALYZE` (if supported), verify statistics, and check real workloads.

### 14.3. SQL Server

SQL Server features clustered and nonclustered indexes. A table normally has at most one clustered index because it dictates physical row organization by key; nonclustered indexes are separate structures.

Included columns build covering nonclustered indexes without making those columns keys. Filtered indexes help when only a row subset is needed. Weigh fragmentation, statistics, rebuild/reorganize overhead, and write costs.

### 14.4. SQLite

SQLite generally fits embedded apps or file databases. `EXPLAIN QUERY PLAN` shows scans/searches and index choices. Still avoid indexing every column; indexes enlarge the database file and increase write cost.

## 15. Practical Walkthrough: From Slow Query to Justified Index

Suppose `orders` has 20 million rows. An API regularly displays a customer's 20 most recent paid orders.

### 15.1. Initial Query

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
  AND status = 'PAID'
ORDER BY ordered_at DESC
LIMIT 20;
```

Before creating an index, capture the plan and metrics:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 2001
  AND status = 'PAID'
ORDER BY ordered_at DESC
LIMIT 20;
```

Suppose the plan shows the DBMS scanning many pages, filtering many rows, and sorting a large intermediate set. This yields the hypothesis that an index on customer/status/date will cut scanned pages and support ordering.

### 15.2. Test a Composite Index

```sql
CREATE INDEX idx_orders_customer_status_date
ON orders (customer_id, status, ordered_at DESC);
```

Re-run the same query against the same data and equivalent load. Inspect:

- Actual rows and loops.
- Shared/local buffer hits/reads.
- Whether the sort disappeared or shrank.
- p50/p95/p99 latency.
- CPU and I/O.
- `INSERT`/`UPDATE` status timing.
- Index size.

If reads speed up yet frequent status updates slow down significantly, evaluate net benefit.

### 15.3. Test a Partial Index if `PAID` Is Small or Queries Are Fixed

```sql
CREATE INDEX idx_orders_paid_customer_date
ON orders (customer_id, ordered_at DESC)
INCLUDE (total_amount)
WHERE status = 'PAID';
```

A partial index can be smaller by containing only `PAID` rows. However, it fits only if query predicates match the index condition and workloads benefit. If rows transition frequently from `PENDING` to `PAID`, moving entries into/out of the partial index also incurs write costs.

Do not leave both experimental indexes behind if one suffices and the other serves no separate workload. After testing, keep only the structure with proven net benefit.

### 15.4. Check Write Queries Too

```sql
EXPLAIN (ANALYZE, BUFFERS)
UPDATE orders
SET status = 'PAID'
WHERE order_id = 9001001;
```

This example executes an `UPDATE`. Run only in test environments or inside a safe rolled-back transaction after assessing side effects. Updating `status` may have to update every index containing `status` or partial indexes matching the row.

## 16. Common Mistakes

| Mistake | Consequence | Proper Approach |
| --- | --- | --- |
| Indexing every column | Raises write cost, storage, cache pressure, and maintenance. | Pick indexes by key queries and measure gains. |
| Indexing solely because a column is in `WHERE` | May not help if query returns most rows or index does not fit. | Read plans, selectivity, and actual rows. |
| Looking only at cardinality | Ignores skew and matching row ratio. | Check histograms, distribution, and real query values. |
| Ordering composite index columns arbitrarily | Queries cannot use prefix as expected. | Design by equality/range/sort and full workload. |
| Creating indexes duplicating `PK`/`UNIQUE` | Wastes storage and write effort. | Inspect constraint-backing indexes before creating. |
| Indexing status/boolean columns without checking distribution | May end up reading most of the table. | Consider composite or partial/filtered indexes. |
| Ignoring write queries | `SELECT` speeds up while inserts/updates/deletes slow down. | Measure reads and writes together. |
| Tuning on tiny dev data | Plans differ drastically from production. | Use synthetic data representative in scale and skew. |
| Running `EXPLAIN` without checking actuals | Only sees estimates, misses estimation gaps. | Safely capture actual plans/`ANALYZE` and compare estimated vs. actual. |
| Running `EXPLAIN ANALYZE` on production DML | Statement actually mutates data. | Test in safe environments and understand rollbacks/side effects. |
| Dropping indexes just because `idx_scan = 0` | May remove rare-use or constraint-backing indexes. | Check stats age, dependencies, and periodic workloads. |
| Adding many indexes at once | Cannot tell which change helped or hurt. | Test hypotheses one by one and save before/after plans. |
| Forcing the optimizer to use an index | Can slow queries as data/distributions evolve. | Fix statistics, predicates, indexes, or queries based on plans. |
| Failing to review indexes after migrations | Obsolete indexes remain and drag down writes. | Audit periodically with a safe drop process. |

## 17. Applied Exercises with Solutions

### Exercise 1 — Index Cost

A table has 12 indexes. `INSERT`s slow down after adding indexes even though `SELECT`s got faster. Why?

**Answer:** Every `INSERT` may have to update multiple index structures, generating extra I/O, log writes, and page splits/maintenance. Measure read gains against write costs and drop indexes not serving important workloads.

### Exercise 2 — Boolean Columns

A table has 1 million rows, 98% with `is_active = true`. Should you create a single-column index on `is_active` by default?

**Answer:** No. Queries fetching 98% of rows are usually cheaper via sequential scan. If queries frequently search for the 2% inactive rows, evaluate a partial/filtered index on `is_active = false`.

### Exercise 3 — Selectivity

An email lookup returns one row out of a 5-million-row table. Why can an index on `email` help?

**Answer:** The condition matches tiny numbers of rows relative to the whole table, letting the index pinpoint the target row quickly. Ensure email has proper uniqueness/case-normalization rules.

### Exercise 4 — Composite Index

A query filters `tenant_id = ?`, `status = ?`, filters a range on `created_at`, and sorts by `created_at DESC`. Propose an initial B-tree index to test.

**Answer:** Try `(tenant_id, status, created_at DESC)`. Verify with execution plans, data distribution, and other queries; this is not universally optimal for every workload.

### Exercise 5 — Leftmost Prefix

Index `(customer_id, status, ordered_at)` exists. Is a query filtering only `status = 'PAID'` guaranteed to use this index effectively?

**Answer:** Not guaranteed. `status` is not the leading column, so a B-tree generally cannot use the prefix directly the way queries starting with `customer_id` do. Some engines/versions have skip scans in certain cases, so always inspect the plan.

### Exercise 6 — Covering Index

A query filters by `customer_id` and selects `ordered_at` and `total_amount`. Why might `total_amount` be added to `INCLUDE` in PostgreSQL?

**Answer:** That column can be served directly from the index without visiting the heap when visibility conditions allow, enabling an index-only scan. The trade-off is a larger index and extra update cost.

### Exercise 7 — Partial Index

Only 0.5% of orders have `status = 'FAILED'`, and operations frequently query failed orders. Propose an indexing direction.

**Answer:** Test a partial index on timestamp or lookup key with predicate `WHERE status = 'FAILED'`. Verify query predicates align and check whether status transitions increase write cost.

### Exercise 8 — Indexes and Foreign Keys

Does PostgreSQL automatically create an index on child-table FK columns?

**Answer:** No. Inspect join queries and parent deletes/updates and add an index if beneficial. Do not duplicate an existing composite index that already starts with that column.

### Exercise 9 — Optimizer Chooses Scan

An index exists yet PostgreSQL picks `Seq Scan`. Is this necessarily an optimizer bug?

**Answer:** No. The table might be small, the query might return many rows, index lookups might cost more than a scan, or statistics indicate a scan is cheaper. Check the actual plan and data.

### Exercise 10 — `EXPLAIN ANALYZE`

Does `EXPLAIN ANALYZE UPDATE ...` actually execute the `UPDATE`?

**Answer:** Yes. It runs the statement to measure actual metrics. Use a test environment or a safe rolled-back transaction after assessing side effects; do not assume rollback undoes all out-of-transaction effects.

### Exercise 11 — Estimation Mismatch

Estimated rows is 10, while actual rows is 500,000. What should be inspected?

**Answer:** Statistics, skew, histograms, parameter values, predicates, and column correlations. Bad estimates can lead the optimizer to choose inappropriate joins or scans.

### Exercise 12 — Unused Index

An index shows `idx_scan = 0` in PostgreSQL one hour after statistics were reset. Should it be dropped immediately?

**Answer:** No. The observation window is too short and stats were just reset. Monitor across a full workload cycle and check constraints/dependencies and rare critical queries.

### Exercise 13 — Optimizing Without Metrics

Users report a slow query. List four pieces of information to gather before adding an index.

**Suggested answer:** (1) Query text and frequency; (2) p50/p95/p99 latency; (3) estimated/actual plans and rows; (4) CPU/I/O/buffer/lock waits; optionally also data distribution, concurrency, and write workload impact.

### Exercise 14 — Evaluating a New Index

A new index cuts `SELECT` from 200 ms to 20 ms, yet slows `INSERT` from 3 ms to 15 ms. Can we conclude the index is good?

**Answer:** Not yet. Check read vs. write frequency, concurrency, p95/p99, and overall impact. If reads dominate heavily and writes are rare, gains may be huge; if writes are continuous, overall throughput may drop.

### Exercise 15 — Identifying Redundant Indexes

Two indexes exist: `(customer_id)` and `(customer_id, status)`. Can the first be dropped immediately?

**Answer:** No. The composite index leads with `customer_id` so it can serve many queries, yet the single-column index is smaller and may serve other workloads; verify uniqueness, predicates, usage, execution plans, and constraints before dropping.

## Takeaways

**An index is a targeted investment for specific access patterns, not something to slap onto every column.** Indexes reduce searched data, yet every index raises `INSERT`/`UPDATE`/`DELETE` costs, storage, cache pressure, backup size, and maintenance. Cardinality, selectivity, skew, column ordering, and covering capability all shape effectiveness.

Never optimize by guesswork or a single run on tiny data. Measure workloads, pick high-impact queries, read execution plans, form hypotheses, test small changes, and compare both reads and writes on representative data. Check dependencies and statistics before dropping legacy indexes.

**A good index measurably improves the overall workload while keeping operational costs within acceptable bounds.** Performance tuning is a continuous cycle of measuring, testing, verifying, and monitoring.
