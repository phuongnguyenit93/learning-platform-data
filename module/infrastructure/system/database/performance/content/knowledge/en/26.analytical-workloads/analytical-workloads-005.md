# Materialized Views, Summary Tables, and Refresh Costs

Analytical queries typically scan many rows, join multiple tables, and compute aggregated metrics such as daily revenue, orders by region, or monthly active users. If the exact same computation runs repeatedly, the DBMS must repeat the work of reading, joining, grouping, and sorting source data. Materialized views or summary tables store precomputed results so subsequent queries can read a much smaller dataset.

Storing precomputed results cuts read latency, yet shifts part of the cost to the refresh process. The system must recompute or update changed data, write results, maintain indexes, generate logs, replicate changes to replicas, and manage data staleness. A summary is worthwhile only when its refresh and storage costs are lower than the read savings it delivers, and data freshness meets business requirements.

In database performance tuning, materialized views, summary tables, and incremental maintenance should be evaluated as distinct options. This lesson covers choosing grain and dimensions, refresh modes, refresh costs, incremental update conditions, consistency, implementation across PostgreSQL, Oracle, SQL Server, and MySQL, and a measurement workflow before deploying to analytical workloads.

## 1. Views, Materialized Views, and Summary Tables

### 1.1. Standard views

A view stores a query definition, not necessarily query results. When an application queries a view, the DBMS typically expands the view definition into the query and executes it against the base tables.

Example:

~~~sql
CREATE VIEW daily_sales AS
SELECT
    CAST(created_at AS DATE) AS sales_date,
    region_id,
    SUM(total_amount) AS revenue
FROM orders
GROUP BY CAST(created_at AS DATE), region_id;
~~~

Querying the view may still read and aggregate all matching rows in orders. Views promote logic reuse and access control, but do not by themselves eliminate computation costs.

### 1.2. Materialized views

A materialized view stores query results physically as data managed by the DBMS. When a query reads a materialized view, the DBMS can read the precomputed rows directly. Data reflects the source state only as of the most recent refresh or update.

Conceptual example:

~~~sql
CREATE MATERIALIZED VIEW daily_sales AS
SELECT
    CAST(created_at AS DATE) AS sales_date,
    region_id,
    SUM(total_amount) AS revenue
FROM orders
GROUP BY CAST(created_at AS DATE), region_id;
~~~

Materialized view syntax and capabilities vary by DBMS. This example illustrates the concept, not universal DDL across all DBMSs.

### 1.3. Summary tables

A summary table is a physical table managed by the application, an ETL job, or a data pipeline. It stores metrics grouped at a chosen grain. The system may rebuild it completely, update it in batches, or accumulate deltas per event.

Example:

~~~sql
CREATE TABLE sales_daily_summary (
    sales_date DATE NOT NULL,
    region_id BIGINT NOT NULL,
    order_count BIGINT NOT NULL,
    revenue DECIMAL(20, 2) NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (sales_date, region_id)
);
~~~

An application can update this table on a schedule or from an event stream. Summary tables allow finer control over logic and refresh strategies, though engineering teams must handle correctness, idempotency, checkpoints, and late-arriving data themselves.

## 2. When Should You Precompute Results?

A materialized view or summary table fits when:

- The same expensive aggregation is queried repeatedly.
- Source data is large while aggregated results are significantly smaller.
- Users tolerate bounded data staleness.
- Query patterns are relatively stable with a clear aggregation grain.
- Scheduled or event-driven refreshes are feasible at acceptable cost.
- Reports need more predictable response times than querying raw detail directly.

For example, a daily/regional revenue dashboard is opened continuously by many users. Instead of each request scanning hundreds of millions of orders, the system reads a few thousand precomputed summary rows.

Do not create a materialized view merely because one query is slow. First inspect the execution plan, indexes, predicates, join cardinality, partition pruning, and statistics. If a query runs only once a day, a refresh taking many minutes may not pay off compared to running the base query.

### 2.1. Comparing read savings vs. refresh costs

| Factor | Direct query | Materialized view / summary |
|---|---|---|
| Data freshness | Can read current state per isolation level | Depends on refresh or update timing |
| Read cost | Recomputed from source data | Reads precomputed results |
| Write cost | Mainly maintaining source tables and indexes | Adds refreshes/updates and summary indexes |
| Storage | Mainly detail data | Adds summary data and indexes |
| Complexity | Fewer operational components | Needs refresh schedules, freshness checks, and recovery |
| Flexibility | Easy to change filters/grouping | Serves only the stored grain and logic |

Decisions must consider the overall workload. A materialized view may cut read CPU while raising write I/O, WAL/redo volume, replication traffic, and resource contention during refresh windows.

## 3. Choosing Grain and Dimensions for Summary Tables

Grain is the level of detail represented by each summary row. For instance, one row might represent one day and one region, or one hour, region, and product category.

Example day-region grain:

~~~text
One row = one sales_date + one region_id
Measures = order_count, revenue, refunded_amount
~~~

Grain must be fine enough to answer required questions, yet not so fine that the summary approaches the size of the source table.

### 3.1. Dimensions

Dimensions are attributes used for grouping or filtering data, such as:

- Time: day, week, month, hour.
- Geography: country, province, business region.
- Product: product, category, brand.
- Customer: segment, tenant, cohort.
- Channel: web, mobile, partner.

Each extra dimension can multiply group counts rapidly. With 365 days, 100 regions, and 50 product categories, the theoretical maximum is 1,825,000 groups, even if many combinations never occur.

Do not add dimensions just because they “might be needed later.” Base choices on real queries and estimate combination cardinality.

### 3.2. Measures

Measures are stored metrics, for example:

- COUNT(*) or order count.
- SUM(amount) or total revenue.
- SUM(quantity).
- Cancelled row count.
- Unique customer count.
- Min/max values.

Some measures can be combined across summaries. For example, AVG should be stored as SUM and COUNT so weighted averages can be recomputed accurately when merging groups:

\[
AVG=\frac{SUM(value)}{COUNT(value)}
\]

Never average per-partition averages when partitions have unequal row counts. Sum the totals and counts first, then divide.

### 3.3. Grain and correctness

If an order has multiple order_items, joining orders with order_items before SUM(order.total_amount) can multiply the order amount by line-item count. A summary table must clearly define the unit of counting and join relationships to avoid double counting.

For instance, counting orders by region should use one row per order at the order grain or COUNT(DISTINCT order_id) when appropriate. However, COUNT DISTINCT is costlier and harder to update incrementally than a simple COUNT. Design the grain before picking the calculation method.

## 4. Refresh Types

### 4.1. Complete refresh

Complete refresh recomputes the entire source query and replaces the materialized view or summary contents. It is straightforward to reason about and usually easy to verify.

Advantages:

- Simple refresh logic.
- Automatically reflects inserts, updates, and deletes in source data at the read snapshot.
- Minimal intermediate state required to apply deltas.
- Easy to reconcile against the base query.

Disadvantages:

- Must read and recompute large data ranges even when only a small fraction changed.
- Can consume heavy CPU, memory, and I/O.
- Sorts/hashes may spill to temporary storage.
- Rewriting full results can generate heavy logs and replication traffic.
- Long refreshes may leave data stale longer or affect readers depending on replacement mechanism.

Complete refresh works well when data size is moderate, refreshes are infrequent, or recomputation fits comfortably within operational windows.

### 4.2. Incremental refresh

Incremental refresh processes only data added or changed since the last update. Rather than recomputing the entire summary, the pipeline identifies deltas and applies them to existing results.

For example, if 10,000 new orders arrive today, a day-region summary can add the order_count and revenue from those 10,000 rows.

Advantages:

- Reduces data read and recomputed.
- Allows more frequent refreshes.
- Cuts refresh duration when deltas are small relative to full history.

Disadvantages:

- Must capture all inserts, updates, and deletes reliably.
- Must handle duplicate, late-arriving, and out-of-order events.
- Updating metrics like MIN/MAX, DISTINCT, and percentiles is harder.
- Requires checkpoints, retries, and reconciliation to prevent lost or double-applied deltas.
- Operational logic and testing are more complex than complete refresh.

### 4.3. Sliding-window refresh

A practical strategy is recomputing only a recent window, such as the last 3 days or 2 weeks, while leaving older stabilized summary partitions untouched.

This strategy fits when:

- Late-arriving data stays within a bounded delay window.
- Older dates are rarely modified.
- A watermark can be defined after which data is considered stable.

If historical data can be adjusted at any time, refreshing only a recent window misses older edits. A correction/rebuild mechanism is needed for affected periods.

## 5. Incremental Maintenance by Aggregate Type

Not every aggregate can be updated simply by adding a delta.

| Aggregate | Incremental update on insert | Difficulty on update/delete |
|---|---|---|
| COUNT(*) | Add new row count | Must subtract deleted or group-changed rows |
| SUM(x) | Add sum of new x | Must subtract old value and add new value |
| AVG(x) | Store SUM and COUNT then recompute | Must adjust both sum and count |
| MIN(x), MAX(x) | New values can update the extreme | Deleting the extreme requires finding the next extreme |
| COUNT(DISTINCT x) | May require set structures or specialized algorithms | Deleting a value requires knowing whether other rows still hold it |
| Median/percentile | Requires complex statistical structures | Usually cannot update exactly with simple sums |

### 5.1. SUM and COUNT

Suppose the summary stores:

- order_count.
- revenue_sum.

When a new batch arrives:

~~~sql
INSERT INTO sales_daily_summary (
    sales_date, region_id, order_count, revenue
)
SELECT
    CAST(created_at AS DATE),
    region_id,
    COUNT(*),
    SUM(total_amount)
FROM orders_delta
GROUP BY CAST(created_at AS DATE), region_id;
~~~

The delta results must be added into the existing summary. UPSERT syntax varies by DBMS; key conflicts must follow exact merge rules.

### 5.2. Updates require subtracting old values and adding new values

If an order changes region or amount, the old summary must decrement the old group and increment the new group. Processing only the new state leaves stale numbers in the old group.

A CDC feed with before-images and after-images identifies:

- The old group and old measure to subtract.
- The new group and new measure to add.

If the source provides only current state, an audit/change table or recomputing affected groups may be necessary.

### 5.3. MIN/MAX and DISTINCT

If the row holding the current MIN value is deleted, you cannot find the new MIN simply by subtracting the old value from the summary. You must re-query the group or maintain auxiliary structures to locate the next extreme.

COUNT(DISTINCT customer_id) likewise cannot always be updated by adding new customer counts per batch, since a customer may have appeared in an earlier batch. A keyed membership table, probabilistic sketch (if approximation is acceptable), or group recomputation may be needed.

Choose aggregates according to report accuracy requirements. Never design an incremental pipeline assuming every aggregate supports simple addition/subtraction.

## 6. Cost of a Refresh

A refresh can span multiple stages:

1. Reading source data or deltas.
2. Filtering, joining, and aggregating.
3. Sorting, hashing, or materializing intermediate results.
4. Writing new data to the materialized view/summary.
5. Maintaining indexes on the result.
6. Committing and generating WAL/redo/transaction logs.
7. Shipping logs to replicas and applying changes.
8. Updating statistics or metadata if needed.

Refresh cost is not just the duration of the source SELECT. On summaries with multiple indexes, writing and maintaining indexes can take a substantial share of time.

### 6.1. CPU

Joins, group by, sorts, distincts, and expressions can consume heavy CPU. If refreshes run concurrently with OLTP workloads, they can increase CPU run queues and interactive p95/p99 latency.

### 6.2. Memory

Hash aggregates, hash joins, and sorts need memory. If grants are insufficient, operators spill to disk. Parallel refreshes can consume even more memory when multiple workers or operators run simultaneously.

### 6.3. I/O and logs

Full refreshes can read massive source data and rewrite results. Maintaining summary indexes generates extra page writes. Increased log generation can impact checkpoints, log backups, replication lag, and WAL/redo storage.

### 6.4. Locks and concurrency

Refreshes can lock or contend with reads/writes depending on DBMS and refresh method. Some methods let read queries proceed at higher resource cost or require special indexes. Verify the exact semantics of your DBMS.

## 7. Quantifying Materialized View Benefit

One way to evaluate benefit is comparing total read cost saved against refresh and operational costs over the same period.

Let:

- \(Q\): number of read queries in one cycle.
- \(C_{base}\): average cost of the base query.
- \(C_{mv}\): cost of reading the materialized view.
- \(C_{refresh}\): refresh cost during the cycle.
- \(C_{ops}\): additional operational cost converted to equivalent units over the same cycle.

Approximate net benefit:

\[
Benefit=Q(C_{base}-C_{mv})-C_{refresh}-C_{ops}
\]

This is a conceptual comparison model. Costs may be measured in CPU-seconds, I/O bytes, storage cost, or normalized resource units; do not add incompatible units directly without normalizing.

Example:

- Base query consumes 4 CPU-seconds and 2 GB read.
- Summary query consumes 0.1 CPU-seconds and 20 MB read.
- 500 reads occur per hour.
- Hourly refresh consumes 80 CPU-seconds and 30 GB I/O.

Read CPU saved is roughly 500 × (4 − 0.1) = 1,950 seconds per hour, exceeding the 80 CPU-seconds of refresh cost. Still, account for I/O, logs, replica lag, storage, concurrency, and refresh impact on other workloads. A CPU-positive design may still be unsuitable if refreshes cause write bursts or excessive staleness.

### 7.1. Refresh frequency is a trade-off

Frequent refreshes:

- Fresher data.
- Smaller deltas per run.
- More job runs, commits, logs, and scheduling overhead.

Infrequent refreshes:

- Fewer job runs.
- Can create large batches and write bursts.
- Staler data.
- When a job fails, staleness stretches even longer.

Choose frequency from freshness SLOs, source change rate, refresh duration, and resource capacity.

## 8. Freshness and Consistency of Aggregated Data

A materialized view does not necessarily reflect the latest committed data. Clarify:

- When did the refresh finish?
- At which snapshot was source data read?
- Are in-flight write transactions included?
- If a refresh fails, do applications read stale data or empty results?
- May one report read summaries refreshed at different times?

### 8.1. Freshness SLAs

Freshness can be defined as the lag between source commit time and when aggregated metrics reflect that change.

Examples:

- Operational dashboard: max 1 minute lag.
- Management report: max 1 hour lag.
- Period-close financial report: updated only after reconciliation and sign-off.

Do not apply one refresh cadence to every data product when freshness requirements differ.

### 8.2. Recording watermarks

Summaries should store metadata showing up to which source timestamp or position data has been computed:

- last_successful_refresh_at.
- source_watermark or CDC position.
- refresh_run_id.
- row_count or checksum for reconciliation.
- refresh status and latest error.

Watermarks tell applications and operators whether a summary is stale. A job's start timestamp is not necessarily the processed data watermark; use the actual snapshot timestamp or CDC position covered.

### 8.3. Late-arriving data and corrections

An event with last month's event_time ingested today can alter an earlier period's summary. If refreshes cover only the current day, metrics will be wrong.

Options:

- Recompute a recent window wide enough for late-arrival characteristics.
- Use CDC to update the exact older groups.
- Record separate correction events.
- Rebuild affected periods on schedule or upon detection.

Measure the actual late-arrival delay distribution rather than guessing a window.

## 9. Safe Refreshes and Concurrent Readability

A refresh can replace old data in several ways:

- Delete and reload inside a single transaction.
- Build a new table and rename/switch to the active table.
- Update individual partitions or groups.
- Use DBMS-provided concurrent refresh mechanisms.

The goal is preventing readers from observing an empty table or half-old/half-new data unexpectedly.

### 9.1. Atomic replacement

When the DBMS and refresh method support proper transactional semantics, replacing contents in a single transaction lets readers see either the old or new version per isolation rules. However, locks and commit duration can still affect workloads.

### 9.2. Build a shadow table and publish

A common pattern for summary tables:

1. Create a staging table or new version.
2. Load and validate all data.
3. Build required indexes and statistics.
4. Publish via a DBMS-supported metadata swap/partition switch/pointer swap.
5. Retain the old version long enough for rollback, then clean up later.

Renaming two tables is not always atomic across all consumers, views, permissions, and foreign keys. Verify DDL and dependency semantics in your specific DBMS.

### 9.3. Concurrent refresh

Some DBMSs allow queries to keep reading a materialized view during refresh via concurrent or online modes. These modes typically need extra indexes, resources, and diffing work. “Concurrent” does not mean free or lockless.

## 10. PostgreSQL Materialized Views

PostgreSQL supports physically stored materialized views and the REFRESH MATERIALIZED VIEW command.

Create view:

~~~sql
CREATE MATERIALIZED VIEW daily_sales AS
SELECT
    created_at::date AS sales_date,
    region_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
GROUP BY created_at::date, region_id;
~~~

Refresh:

~~~sql
REFRESH MATERIALIZED VIEW daily_sales;
~~~

A standard refresh recomputes the entire defining query and replaces the materialized view contents. PostgreSQL does not automatically turn this into an incremental refresh merely because only part of the source table changed.

### 10.1. REFRESH CONCURRENTLY

~~~sql
CREATE UNIQUE INDEX daily_sales_key
ON daily_sales (sales_date, region_id);

REFRESH MATERIALIZED VIEW CONCURRENTLY daily_sales;
~~~

REFRESH CONCURRENTLY allows other queries to keep reading the materialized view during refresh per PostgreSQL semantics, yet still recomputes results and diffs/replaces contents. It is not an incremental refresh.

Key requirements:

- The materialized view must already be populated.
- At least one UNIQUE index on plain column names covering all rows must exist; the index cannot be partial or use expressions.
- Multiple concurrent refreshes cannot run simultaneously on the same materialized view.

Concurrent refresh can demand extra I/O, CPU, and temporary space. Compare duration and read impact against standard refresh.

### 10.2. Incremental maintenance in PostgreSQL

Core PostgreSQL does not provide general incremental refresh via REFRESH MATERIALIZED VIEW. You can build application/ETL-maintained summary tables fed by CDC or batch deltas, or use specialized extensions if approved for your environment.

When building custom incremental updates, handle updates/deletes, duplicates, late arrivals, checkpoints, and reconciliation. Never call REFRESH CONCURRENTLY incremental.

## 11. Oracle Materialized Views

Oracle supports multiple materialized view forms and refresh methods such as COMPLETE, FAST, and FORCE, along with ON DEMAND or ON COMMIT options where supported.

- **COMPLETE:** recomputes the entire result.
- **FAST:** applies incremental changes when the query and configuration meet fast-refresh rules.
- **FORCE:** attempts fast refresh if possible, otherwise falls back to complete per Oracle semantics.
- **ON DEMAND:** refreshes on command or schedule.
- **ON COMMIT:** refreshes tied to source-table commits in supported configurations; can increase commit cost.

Conceptual example:

~~~sql
BEGIN
  DBMS_MVIEW.REFRESH(
    list   => 'DAILY_SALES',
    method => 'F'
  );
END;
/
~~~

Method codes and refresh eligibility must be verified against your Oracle version and materialized view definition.

### 11.1. Materialized view logs

Fast refresh typically requires a materialized view log on source tables to record needed changes. Certain queries also require sequence, rowid, primary key, or referenced columns. Exact prerequisites depend on query shape and materialized view type.

Materialized view logs add cost on the write path:

- Every insert/update/delete may write extra log records.
- Increases storage and I/O.
- Can add work to source transaction commits.
- Requires managing log lifecycle and refresh consumers.

Before choosing FAST, run diagnostic tools such as DBMS_MVIEW.EXPLAIN_MVIEW where appropriate to verify fast-refresh eligibility and reasons for ineligibility.

### 11.2. ON COMMIT

ON COMMIT keeps materialized views closer to source data, yet refresh work can execute on the source transaction's commit path. This increases write latency and can cause contention under concurrent updates.

Use only when required by freshness and supported by the query; benchmark commit latency under representative write load.

## 12. SQL Server Indexed Views

SQL Server offers indexed views: schema-bound views with a unique clustered index that materializes results physically. Unlike scheduled materialized views, indexed views are maintained synchronously as underlying base tables change, subject to SQL Server requirements and limits.

Abbreviated illustrative example:

~~~sql
CREATE VIEW dbo.RegionSales
WITH SCHEMABINDING
AS
SELECT
    region_id,
    COUNT_BIG(*) AS order_count,
    SUM(total_amount) AS revenue
FROM dbo.Orders
GROUP BY region_id;
GO

CREATE UNIQUE CLUSTERED INDEX IX_RegionSales
ON dbo.RegionSales(region_id);
~~~

This is a conceptual example; indexed views enforce strict requirements around SET options, schema binding, allowed functions, ownership, expressions, and aggregates. Check SQL Server documentation for your exact version before implementing.

### 12.1. Cost shifted to the write path

Because indexed views are maintained whenever base tables change, INSERT/UPDATE/DELETE operations on Orders must also update the indexed view structure. This can reduce read cost while increasing:

- DML CPU and I/O.
- Locking and contention.
- Transaction log generation.
- Commit duration.
- Maintenance overhead across multiple indexed views.

Indexed views fit when repeated read savings outweigh maintenance overhead across all source modifications. Benchmark both read queries and write transactions.

## 13. MySQL and Application-Managed Summary Tables

MySQL lacks a general native materialized view equivalent to PostgreSQL/Oracle CREATE MATERIALIZED VIEW syntax. A common pattern is creating a summary table and updating it via:

- Scheduled ETL or event-driven workers.
- Windowed INSERT ... SELECT jobs.
- CDC from binlogs.
- Triggers, if workload and operational requirements allow.
- Periodic jobs recomputing selected partitions/periods.

Example table creation:

~~~sql
CREATE TABLE daily_sales_summary (
    sales_date DATE NOT NULL,
    region_id BIGINT NOT NULL,
    order_count BIGINT NOT NULL,
    revenue DECIMAL(20, 2) NOT NULL,
    PRIMARY KEY (sales_date, region_id)
);
~~~

A job can recompute one day:

~~~sql
INSERT INTO daily_sales_summary (
    sales_date, region_id, order_count, revenue
)
SELECT
    DATE(created_at),
    region_id,
    COUNT(*),
    SUM(total_amount)
FROM orders
WHERE created_at >= :day_start
  AND created_at < :next_day
GROUP BY DATE(created_at), region_id
ON DUPLICATE KEY UPDATE
    order_count = VALUES(order_count),
    revenue = VALUES(revenue);
~~~

Syntax for VALUES in ON DUPLICATE KEY UPDATE has changed/been deprecated depending on MySQL version; use syntax supported by your target version. More importantly, the job above replaces the total for the entire selected day rather than adding deltas. If multiple jobs refresh the same day concurrently, coordinate them so an older run cannot overwrite a newer result.

Avoid triggers for heavy summary updates if they lengthen OLTP transactions, cause deadlocks, or increase write amplification. Triggers run synchronously on the write path and force every insert to pay aggregation overhead.

## 14. Designing Incremental Summary Tables

For self-managed summary tables, define an explicit update protocol.

### 14.1. Identifying delta sources

Deltas can come from:

- CDC logs.
- Event streams.
- Audit/change log tables.
- An updated_at column and watermark, if completeness can be guaranteed.
- Batch IDs provided by the source system.

Use updated_at only if every change updates it, timestamp precision is sufficient, and jobs handle late-committing transactions. Queries like updated_at > last_time can miss rows when multiple rows share a timestamp or a transaction commits after the watermark advances.

### 14.2. Checkpoints and idempotency

Each batch needs an ID or processed CDC position. Update the summary and checkpoint in the same transaction when within the same DBMS and database. If checkpoints reside externally, guard against duplicate or lost delta application.

Example:

~~~text
Read source changes after checkpoint
    |
    v
Group delta by summary key
    |
    v
BEGIN
    Apply delta to summary
    Record processed batch/offset
COMMIT
    |
    v
Advance consumer position
~~~

If the consumer crashes after commit yet before acknowledging its offset, the batch may be redelivered. A processed_batch table or idempotency key prevents double-counting.

### 14.3. Handling updates and deletes

To update SUM/COUNT accurately, you need a before-image or prior state:

- Subtract the old measure from the old group.
- Add the new measure to the new group.
- If the group key is unchanged, apply the difference.
- When a group's count reaches 0, decide whether to delete the summary row or keep it with 0 values.

For deletes, knowing only the deleted row's key without the old measure prevents accurate SUM subtraction. CDC must supply before-images or the summary must be rebuilt from source.

### 14.4. Handling late-arriving events

Events with an old event_time but a recent ingest_time must update the older period. Summaries can be partitioned by period so the corresponding partition is updated. Track correction frequency and event_time-to-ingest_time lag to size rebuild windows.

## 15. Partition-Based or Windowed Refreshes

For daily/monthly summaries, instead of rebuilding full history, recompute recent periods.

Example workflow:

1. Identify dates with source changes.
2. Recompute full summaries for those dates into staging.
3. Reconcile row counts and measure totals.
4. Replace data for affected dates in the main summary.
5. Update per-period watermarks.

Partitioned refreshes bound read and write scope. However, they are accurate only if all affected periods are identified. If updating an order can move created_at from an old month to a new month, both periods must be recomputed or delta-updated.

Some DBMSs support partition exchange/switch to publish period data with minimal row-level operations. Verify table structure, index, constraint, and lock prerequisites per product.

## 16. Indexes for Materialized Views and Summary Tables

Aggregated results are usually smaller than source tables yet still need indexes aligned with real read queries.

Example daily-regional summary:

~~~sql
CREATE INDEX sales_summary_region_date_idx
ON sales_daily_summary (region_id, sales_date);
~~~

If primary queries filter one region and a date range, this key order may fit. If queries usually fetch all regions for a date range, an index leading with sales_date may perform better. Inspect predicates, sorting, and cardinality.

### 16.1. Avoid redundant indexes

Every additional index increases:

- Storage footprint.
- INSERT/UPDATE/DELETE or refresh cost.
- WAL/redo/transaction log volume.
- Buffer cache footprint.
- Rebuild and backup times.

A summary with a few thousand rows may need very few indexes. Use execution plans and workload data to identify indexes that genuinely lower cost.

### 16.2. Unique key for grain

The summary's unique key must reflect its grain. For day-region grain, use (sales_date, region_id). A unique key enables upserts and guarantees one row per group.

If the grain also includes tenant_id, currency, or channel, include those dimensions in the key. Omitting a dimension can accidentally merge distinct groups.

## 17. Query Rewrite and Using Materialized Views

Some DBMSs can automatically rewrite queries to read a materialized view or indexed view if the optimizer proves equivalence and configuration permits. Others require applications to query the view/table name directly.

Never assume creating a materialized view makes existing queries use it automatically. Instead:

- Inspect the execution plan of the original query.
- Verify whether operators read the materialized/indexed view or base tables.
- Confirm predicates and aggregates match the view definition.
- Check freshness and query rewrite settings.
- Compare outputs against the original query.

If applications query summary tables directly, version selection and freshness logic should be explicit in APIs or queries.

## 18. Concurrent Refreshes and Avoiding Overwriting Newer Results with Older Ones

A common bug occurs when two refresh jobs overlap:

1. Job A starts reading an older snapshot.
2. Job B starts later, reads fresher data, and finishes first.
3. Job A finishes late and publishes stale results over the newer results.

Prevent multiple refreshes from updating the same summary key or publishing out of order:

- Use locks/leases per materialized view or partition.
- Record refresh_run_id and watermark.
- Publish only if the run's watermark is newer than the current version.
- Use staging tables with conditional swaps.
- Coordinate scheduler runs to avoid overlap.

If refreshes run per partition, independent periods may run in parallel provided no two jobs update the same period or summary keys.

## 19. Reconciling Summary Correctness

A summary can be wrong while queries still run fast. Schedule periodic checks via independent source queries or trusted samples.

Reconciliation checks:

- Compare COUNT(*) by period and dimension.
- Compare SUM(amount), SUM(quantity).
- Check group counts and duplicate keys.
- Reconcile periods with corrections/late arrivals.
- Spot-check selected groups against base queries.
- Check watermarks and refresh run statuses.
- Verify global totals equal the sum of group totals where logic allows.

Example:

~~~sql
SELECT
    sales_date,
    SUM(order_count) AS total_orders,
    SUM(revenue) AS total_revenue
FROM sales_daily_summary
GROUP BY sales_date
ORDER BY sales_date;
~~~

Compare against an independently written source query with identical filters, timezone, currency, and status rules. Never use the summary's own logic to verify itself.

For financial data, define rounding rules, currency handling, and period-close cutoffs. DECIMAL aggregations may require precision distinct from floating-point math.

## 20. Monitoring Refreshes and Freshness

A summary pipeline should emit metrics:

| Group | Metric |
|---|---|
| Freshness | Last successful refresh time, source watermark, oldest data age |
| Runtime | Refresh duration, queue time, per-phase duration |
| Throughput | Rows/bytes read, groups produced, rows written |
| Resource | CPU, memory, temp spills, I/O, log bytes |
| Contention | Lock waits, blocking, query latency during refresh |
| Reliability | Success/failure, retries, overlapping refresh counts |
| Correctness | Row counts, checksums, SUM/COUNT reconciliations, correction counts |
| Replication | WAL/redo/binlog generation, send/apply lag, and queues |

Alert on failed refreshes, freshness SLO breaches, abnormally long runs, stalled watermarks, rising out-of-order corrections, or excessive replication lag.

Do not alert only on job failure. A job can report success while processing only partial data due to a bad watermark or filter. Combine freshness checks with correctness checks.

## 21. Revenue Dashboard Design Example

Suppose a dashboard requires:

- Daily revenue and order counts by region.
- Date-range filtering up to 90 days.
- Maximum data staleness of 15 minutes.
- Orders may be cancelled or refunded within 48 hours of creation.

A viable design:

1. Summary grain is day-region.
2. Store order_count, gross_revenue, refund_amount, and net_revenue.
3. Use CDC or batch deltas to receive changes.
4. Refresh dates with changes within a 48-hour window plus a safety buffer derived from late-arrival distribution.
5. Update summaries via idempotent batches.
6. Index by sales_date and region_id per query patterns.
7. Store watermarks and refresh timestamps.
8. Reconcile daily totals against source data.
9. If older periods receive corrections outside the window, enqueue those periods for rebuild.

If the dashboard also needs product, channel, and currency filtering, weigh adding dimensions carefully. Adding all dimensions can inflate summary size; consider separate summaries for major report groups or an appropriate analytical cube/warehouse.

Never sum revenue across multiple currencies without converting at consistent exchange rates and conversion timestamps. Grain may need currency_code to avoid invalid aggregation.

## 22. Common Pitfalls

- **Confusing views with materialized views.** Standard views do not necessarily store results.
- **Creating a materialized view and assuming queries use it automatically.** Verify query rewrite or query it directly.
- **Calling complete refresh incremental.** Concurrent refresh does not mean incremental refresh.
- **Choosing overly fine grain.** Summaries approach source size, saving little read cost while adding storage cost.
- **Choosing overly coarse grain.** Cannot answer queries requiring collapsed dimensions.
- **Summing or averaging group AVGs.** Store SUM and COUNT to compute proper weighted averages.
- **Updating SUM without subtracting before-images.** Updates/deletes corrupt summary totals.
- **Adding batch COUNT DISTINCT values.** The same value may have appeared in an earlier batch.
- **Ignoring late-arriving data.** Historical periods drift even when current jobs succeed.
- **Running overlapping refreshes.** Late-finishing older jobs overwrite newer data.
- **Over-indexing summaries.** Increases refresh cost and storage footprint.
- **Ignoring logs and replicas.** Refreshes can trigger write bursts and replication lag.
- **Monitoring only job success.** Track freshness and correctness reconciliations too.
- **Using triggers for heavy OLTP-path aggregation.** Lengthens source transactions and increases locks/latency.

## 23. Selection and Implementation Workflow

1. **Measure the base query.** Capture execution plan, CPU, I/O, runtime, frequency, and p95/p99.
2. **Define freshness needs.** Specify acceptable staleness and correction handling.
3. **Design the grain.** Choose dimensions and measures from real queries; estimate group counts.
4. **Choose storage mechanism.** View, native materialized view, indexed view, or pipeline-managed summary table.
5. **Choose refresh mode.** Complete, incremental, windowed, on demand, or on commit per DBMS and requirements.
6. **Estimate write cost.** Project CPU, memory, temp I/O, index maintenance, logs, and replication.
7. **Design correctness.** Handle updates/deletes, before-images, duplicates, late arrivals, checkpoints, and idempotency.
8. **Design publishing.** Ensure readers never see half-built states; block refreshes from overwriting newer versions.
9. **Add selective indexes.** Match filters, joins, and ordering of summary queries.
10. **Benchmark end-to-end.** Measure read savings alongside refresh runtime, write amplification, and background load impact.
11. **Reconcile results.** Compare COUNT, SUM, and sample groups against source.
12. **Monitor production.** Track freshness, watermarks, failures, resource usage, and replica lag.

## 24. Verification Checklist

- [ ] Measured base query cost and usage frequency.
- [ ] Defined freshness SLA and snapshot/watermark rules.
- [ ] Summary grain reflects the true business unit.
- [ ] Dimensions and measures have appropriate cardinality, data types, and precision.
- [ ] AVG is stored as SUM/COUNT when merging is needed.
- [ ] Evaluated incremental feasibility for each aggregate.
- [ ] Updates/deletes have before-images or proper rebuild workflows.
- [ ] Handled late arrivals, corrections, and duplicate events.
- [ ] Distinguished complete refresh from incremental refresh.
- [ ] Verified DBMS concurrent/online refresh semantics.
- [ ] Guarded against overlapping refreshes and stale publishes.
- [ ] Selected summary indexes based on real read queries.
- [ ] Measured CPU, memory, temp I/O, logs, and replication during refresh.
- [ ] Verified readers see old/new versions per consistency requirements.
- [ ] Implemented watermarks, refresh run IDs, retries, and checkpoints.
- [ ] Reconciled COUNT/SUM and representative groups against source data.
- [ ] Benchmarked read benefit against refresh and operational costs.
- [ ] Configured alerts for freshness SLO breaches, failed refreshes, and rising backlogs.

Materialized views and summary tables avoid recomputing repeated analytics, shifting costs to refreshes, storage, index maintenance, and logging. Complete refreshes are simple yet may re-read and rewrite everything; incremental refreshes save work on small deltas yet require accurate handling of inserts, updates, deletes, duplicates, and late arrivals. Choose grain from queries, define freshness SLAs, verify DBMS capabilities, and measure both read and write paths. A summary is truly valuable only when it answers business questions accurately, stays fresh enough, reconciles cleanly, and reduces overall workload cost.
