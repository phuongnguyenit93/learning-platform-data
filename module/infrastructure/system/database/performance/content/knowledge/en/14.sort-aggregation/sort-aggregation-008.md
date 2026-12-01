# Pre-Aggregation and Summary Tables for Repeated Reports

In the **Sorting and Aggregation** chapter of the **DATABASE_PERFORMANCE** module, *pre-aggregation* means precomputing frequently used metrics and storing results at an appropriate granularity so reports read far less data. Instead of scanning millions of transactions, joining multiple tables, and re-grouping and sorting from scratch every time a dashboard opens, the system maintains summary tables by day, store, product, or business group. Reports then query the much smaller result set and perform only the remaining aggregation.

This technique pays off when the same aggregation runs repeatedly, source data is large, and report latency is an important target. In return, the system pays compute, write, storage, and synchronization costs for the aggregated results. A sound design must pin down the right granularity, metric types, update rules, data freshness, and reconciliation against the source of truth.

## 1. Why Pre-Aggregate?

Suppose a retail system has a `sales` transaction table with tens of millions of rows. Dashboards frequently show revenue and order counts by day, store, and region. A direct query against detail data might look like:

```sql
SELECT CAST(s.sold_at AS date) AS sales_day,
       st.region,
       SUM(s.net_amount) AS revenue,
       COUNT(DISTINCT s.order_id) AS order_count
FROM sales AS s
JOIN stores AS st
  ON st.store_id = s.store_id
WHERE s.sold_at >= :from_time
  AND s.sold_at <  :to_time
  AND s.status = 'COMPLETED'
GROUP BY CAST(s.sold_at AS date), st.region
ORDER BY sales_day, st.region;
```

Every time this runs, the database may have to read massive transaction rows, filter status and time, join the stores table, sum, count, and sort results. When a dashboard serves many users or auto-refreshes continuously, the exact same work is repeated over and over.

You can pre-aggregate data once at the `day + store` level, store the result, and join the stores table to report by region. Report queries then read per-day/per-store rows instead of all transactions. To aggregate by region, the database merely sums much smaller precomputed totals.

### 1.1. Benefits

- **Reduced data read:** reports query summary rows instead of scanning the full detail table.
- **Reduced CPU for grouping and sorting:** heavy calculations are already done during summary loading or updates.
- **Reduced load on transactional workloads:** repeated reporting can move to summary tables or a dedicated analytics store.
- **More predictable response times:** summary table sizes grow much more slowly than raw transaction tables.
- **Reusable results:** multiple dashboards and reports can share a single standardized metric set.

### 1.2. Costs and Limitations

- Additional storage and indexes required for summary data.
- Extra CPU, I/O, and transaction logs generated when building or updating summaries.
- Potential latency lag between source data and reports.
- Need to handle late-arriving transactions, updates, cancellations, and historical deletions.
- Flawed aggregation logic can corrupt reports across the board.
- Too many summary levels and metrics can make ETL/ELT pipelines hard to manage.

Pre-aggregation only pays off when saved repeated read costs outweigh creation and maintenance costs. Measure the total workload rather than comparing a single report execution.

## 2. Choosing the Granularity (Grain) of a Summary Table

Grain is what one row in the summary table represents. This is the single most important design decision because it dictates which information is preserved and which reports can be built from the table.

For example, one row in `daily_store_sales` might represent:

> Aggregated sales for one store on one calendar day, in one currency, under a defined transaction status rule.

The table's logical key might be `(sales_day, store_id, currency_code)`. Measure columns include `gross_amount`, `net_amount`, `order_count`, and `item_quantity`.

| Grain | Relative Row Count | Supported Reports |
|---|---:|---|
| Day + store | Low | Daily, monthly, quarterly revenue by store or region |
| Day + store + product | Higher | Revenue by product, store, and time |
| Hour + store + product | Much higher | Hourly analysis by product and store |
| Day + store + sales channel + currency | Depends on dimensions | Multi-dimensional analysis by channel and currency |

Finer grain yields greater reporting flexibility, at the expense of higher row counts, storage, and update cost. Overly coarse grain strips away needed analytical capabilities. For instance, storing revenue solely by region and day makes it impossible to derive exact per-store revenue once the store dimension is gone.

### 2.1. Define Grain Before Picking Metrics

Describe the grain in one clear business sentence, then determine the corresponding unique key. Examples:

- One row per day, store, product, and currency.
- One row per hour, tenant, and event type.
- One row per month, account, and balance type.

Never start with a list of columns and guess what a row means afterward. If grain is ambiguous, teams risk double-counting data, storing non-combinable metrics, or failing to handle late-arriving records.

### 2.2. Choosing Dimensions to Retain

Common dimensions include time, store, customer, product, region, sales channel, and status. Not every dimension belongs in every summary table. Base the choice on real reporting questions and joinability.

If region assignments change occasionally, you can keep `store_id` in the summary table and join the store dimension to retrieve the current region. If historical reporting requires the region as of transaction time, you must store or link to the dimension version effective at that time. Joining only to current region causes store reassignments to rewrite historical reports.

## 3. Distinguishing Types of Aggregate Metrics

Not every metric can be summed from smaller sub-totals. Before creating a table, classify each metric as additive, semi-additive, or non-additive.

### 3.1. Additive Metrics

Additive metrics can be summed across all relevant dimensions. Examples:

- Total revenue (`SUM(net_amount)`).
- Total units sold (`SUM(quantity)`).
- Transaction count (`COUNT(*)`), provided grain and transaction definitions are clear.
- Total cost or total tax.

If a summary table stores daily revenue per store, a monthly regional revenue report can safely sum daily store revenues across days and stores within that region.

### 3.2. Semi-Additive Metrics

Semi-additive metrics can be summed across some dimensions, but not all. Account balances are a classic example: you can sum balances across multiple accounts at the same point in time, yet summing balances of the same account across multiple days rarely yields a meaningful balance.

For end-of-day balances, monthly reports usually need the period-end balance or an average balance per business definition—never the sum of all daily balances. Record snapshot timestamps and selection rules explicitly.

### 3.3. Non-Additive Metrics

Certain metrics cannot be computed accurately by summing group-level results:

- **Averages:** you cannot average group averages when group sizes differ. Store `SUM` and `COUNT`, then recompute `SUM / COUNT`.
- **Ratios:** store numerator and denominator separately and compute the ratio after combining. Never sum or simply average group ratios.
- **Distinct counts:** daily `COUNT(DISTINCT customer_id)` values cannot be summed if the same customer shops on multiple days.
- **Medians and percentiles:** you cannot average group medians/percentiles to obtain an accurate period-wide figure. Retain sufficiently granular data, mergeable statistical sketches, or accept controlled approximations.

Example storing inputs for average order value:

```sql
SELECT sales_day,
       SUM(order_amount) AS amount_sum,
       COUNT(*) AS order_count
FROM orders
GROUP BY sales_day;
```

When computing the monthly average, use:

```sql
SELECT DATE_TRUNC('month', sales_day) AS sales_month,
       SUM(amount_sum) / NULLIF(SUM(order_count), 0) AS avg_order_amount
FROM daily_order_summary
GROUP BY DATE_TRUNC('month', sales_day);
```

The example uses PostgreSQL `DATE_TRUNC` syntax; adjust the date function for your DBMS. The core principle is storing sums and counts rather than storing only daily averages.

### 3.4. Distinct Counts and Approximate Structures

If a report needs unique monthly customers, summing daily unique customers double-counts repeat visitors across days. There are three options:

1. Recompute `COUNT(DISTINCT ...)` from detail data when exact results are mandatory.
2. Store customer key sets at fine enough granularity to deduplicate across broader rollups, accepting the storage cost.
3. Use mergeable statistical structures like HyperLogLog if business stakeholders accept quantified approximation error.

Never swap exact metrics for approximations without documenting error bounds, applicability, and validation methods.

## 4. Designing Summary Tables

A summary table should clearly express its grain, keys, and each metric's definition. PostgreSQL example:

```sql
CREATE TABLE daily_store_sales (
    sales_day       date           NOT NULL,
    store_id        bigint         NOT NULL,
    currency_code   char(3)        NOT NULL,
    order_count     bigint         NOT NULL DEFAULT 0,
    item_quantity   numeric(18, 3) NOT NULL DEFAULT 0,
    gross_amount    numeric(20, 2) NOT NULL DEFAULT 0,
    net_amount      numeric(20, 2) NOT NULL DEFAULT 0,
    refreshed_at    timestamptz    NOT NULL,
    PRIMARY KEY (sales_day, store_id, currency_code)
);
```

The primary key enforces one row per grain combination. If a store transacts in multiple currencies, `currency_code` belongs in the grain to prevent mixing currencies. Never add VND and USD directly into a single number without converting at a defined exchange rate and timestamp.

### 4.1. Choosing Data Types and Rounding Rules

- Use integer or exact decimal types for currency; avoid `FLOAT`/`REAL` when exact monetary figures are required.
- Pick precision/scale large enough to hold aggregated sums far exceeding a single transaction.
- Specify whether rounding occurs at line-item, invoice, or report-total level; differing rounding points create discrepancies.
- Define time zone or business-day boundary rules. A UTC `DATE` may differ from the store's local calendar date.
- Track calculation rule status or version if revenue definitions can evolve over time.

### 4.2. Indexing Summary Tables

The primary key `(sales_day, store_id, currency_code)` serves queries filtering first by date range and then store well. If dashboards typically filter by store first and then date range, key ordering may need adjustment or a supplemental index:

```sql
CREATE INDEX ix_daily_store_sales_store_day
ON daily_store_sales (store_id, sales_day);
```

Do not index every possible dimension combination. Every extra index adds storage and insert/upsert overhead, and can reduce cache efficiency. Use actual query workloads to choose column order, covering indexes, and partitioning.

### 4.3. Partitioning and Retention

Daily summary tables can be partitioned by month or year once size warrants it or lifecycle management requires it. Partition pruning limits scans to relevant date windows; aged partitions can be archived or dropped cleanly per retention policy.

Partitioning does not automatically speed up queries if predicates omit the partition key or if individual partitions remain huge. For small summary tables, partitioning can add operational complexity with negligible benefit.

## 5. Populating Summary Data from Source

There are two common ways to build summary tables:

- **Full rebuild:** read source data and recompute all results from scratch. Straightforward and reliable when data size is manageable or runs infrequently.
- **Incremental aggregation:** process only new or changed data since the previous run. Reduces reads and compute, but requires careful control of watermarks, deduplication, updates, deletes, and late-arriving transactions.

### 5.1. Full Rebuild

Example rebuilding summary data from the transaction table:

```sql
INSERT INTO daily_store_sales (
    sales_day,
    store_id,
    currency_code,
    order_count,
    item_quantity,
    gross_amount,
    net_amount,
    refreshed_at
)
SELECT sold_at::date,
       store_id,
       currency_code,
       COUNT(DISTINCT order_id),
       SUM(quantity),
       SUM(gross_amount),
       SUM(net_amount),
       clock_timestamp()
FROM sales
WHERE status = 'COMPLETED'
GROUP BY sold_at::date, store_id, currency_code
ON CONFLICT (sales_day, store_id, currency_code)
DO UPDATE SET
    order_count   = EXCLUDED.order_count,
    item_quantity = EXCLUDED.item_quantity,
    gross_amount  = EXCLUDED.gross_amount,
    net_amount    = EXCLUDED.net_amount,
    refreshed_at  = EXCLUDED.refreshed_at;
```

This is a PostgreSQL upsert example. It updates groups present in the source, but does not automatically delete stale groups that no longer have qualifying rows. A complete rebuild process must handle disappearing groups—typically by loading into a staging table and swapping data for the recomputed scope, or deleting and reloading the target partition/date range within a controlled process.

Truncating the whole table and reloading can expose empty or partial states to reports depending on commit boundaries and reader behavior. You can populate a staging table, validate it, and perform a partition swap or transactional replacement suited to your DBMS.

### 5.2. Incremental Aggregation for Append-Only Data

If the source consists of immutable events—each written once and tagged with a `batch_id`—you can aggregate batch deltas and add them to the summary table. PostgreSQL example:

```sql
CREATE TABLE processed_summary_batches (
    batch_id     bigint PRIMARY KEY,
    processed_at timestamptz NOT NULL
);
```

Each batch must be uniquely identified. A CTE can compute deltas only when the batch has not yet been recorded:

```sql
BEGIN;

WITH claimed AS (
    INSERT INTO processed_summary_batches (batch_id, processed_at)
    VALUES (:batch_id, clock_timestamp())
    ON CONFLICT (batch_id) DO NOTHING
    RETURNING batch_id
), delta AS (
    SELECT e.sold_at::date AS sales_day,
           e.store_id,
           e.currency_code,
           COUNT(DISTINCT e.order_id) AS order_count,
           SUM(e.quantity) AS item_quantity,
           SUM(e.gross_amount) AS gross_amount,
           SUM(e.net_amount) AS net_amount
    FROM sales_events AS e
    JOIN claimed AS c
      ON c.batch_id = e.batch_id
    WHERE e.status = 'COMPLETED'
    GROUP BY e.sold_at::date, e.store_id, e.currency_code
)
INSERT INTO daily_store_sales (
    sales_day, store_id, currency_code,
    order_count, item_quantity, gross_amount, net_amount, refreshed_at
)
SELECT sales_day, store_id, currency_code,
       order_count, item_quantity, gross_amount, net_amount,
       clock_timestamp()
FROM delta
ON CONFLICT (sales_day, store_id, currency_code)
DO UPDATE SET
    order_count = daily_store_sales.order_count + EXCLUDED.order_count,
    item_quantity = daily_store_sales.item_quantity + EXCLUDED.item_quantity,
    gross_amount = daily_store_sales.gross_amount + EXCLUDED.gross_amount,
    net_amount = daily_store_sales.net_amount + EXCLUDED.net_amount,
    refreshed_at = EXCLUDED.refreshed_at;

COMMIT;
```

This example assumes `sales_events` contains immutable completed events, batches are sealed before processing, and `batch_id` identifies an unchanging set of events. Recording the processed batch and updating the summary occur in the same transaction: on rollback, both revert; on replay, the unique constraint prevents applying the delta twice. Ensure two different batches never contain the same event and that `order_id` is not double-counted across batches. If a single order has multiple line items split across batches, per-batch `COUNT(DISTINCT order_id)` would overcount orders; pre-aggregate at order grain first before summing.

### 5.3. Watermarks and Late-Arriving Data

For sources with `created_at` or `updated_at`, watermarks can select rows to process. However, reading `created_at > last_watermark` is only safe if the source is strictly append-only with no updates or deletes to older rows. If transactions can be modified after creation, creation-time watermarks miss those changes.

Common strategies include:

- CDC or transaction log capture to detect inserts, updates, and deletes.
- A reliable `updated_at` column paired with overlapping lookback windows and deduplication.
- Immutable event streams using adjustment or reversal events rather than mutating historical records.
- Recomputing a rolling window of recent days to absorb late-arriving data.

When using overlapping windows, enforce idempotency keys or replace results across the window scope. Simply re-adding the last three days without backing out prior deltas multiplies totals.

### 5.4. Handling Updates and Deletes

When a transaction transitions from `COMPLETED` to `CANCELLED`, or changes date/store, aggregation must subtract the old contribution from the old group and add the new contribution to the new group. This can be done by:

1. Reading before-images and after-images from CDC.
2. Emitting negative deltas for the old group and positive deltas for the new group.
3. Merging deltas by grain key.
4. Updating the summary and CDC checkpoint atomically or via a recoverable delivery protocol.

If an order changes from 100 to 120, the revenue delta is `-100` on the old version and `+120` on the new version, yielding a net `+20`. Adding the new value without reversing the old corrupts the summary.

For deletes, you need the group and values prior to deletion. If the source keeps only current state without change history, you may need to recompute the affected group or date range.

## 6. Ensuring Correctness and Re-Runnability

Summary tables often power multiple reports, so a small bug can propagate widely. Pipelines must guarantee idempotency, recoverability, and reconciliation.

### 6.1. Idempotency

Replaying a batch after a timeout or network glitch must never double-count metrics. Assign unique batch/event identifiers and persist checkpoints alongside summary updates in a single transaction or consistent protocol. Never advance a watermark before summary writes have committed.

If summary tables and checkpoints live in separate systems, use an outbox/inbox pattern, processing states, or a recovery protocol to prevent one side committing while the other fails to record it.

### 6.2. Atomicity and Read Visibility

Reports should never observe half of a new batch while other groups remain stale. Load into staging, validate, and publish via transaction, partition swap, or snapshot version flags. Atomic swap capabilities and locking levels depend on the DBMS.

If refreshes take a long time, decide whether readers see the previous snapshot during refresh or block waiting. MVCC, locks, and isolation levels govern reader visibility. Never assume all DBMSs share identical refresh semantics.

### 6.3. Data Reconciliation

Periodic reconciliation between source and summary catches dropped batches, double-counting, or inconsistent filter rules. Compare per day and store:

```sql
SELECT sold_at::date AS sales_day,
       store_id,
       currency_code,
       SUM(net_amount) AS source_net_amount
FROM sales
WHERE status = 'COMPLETED'
  AND sold_at >= :from_time
  AND sold_at <  :to_time
GROUP BY sold_at::date, store_id, currency_code;
```

Compare against `daily_store_sales` over the exact same window with identical status, time zone, currency, and rounding rules. Never compare only global grand totals; grain-level reconciliation pinpoints mismatched groups.

Operational metrics should include:

- Batches received, processed, failed, and pending.
- Source watermark and timestamp of the latest published summary data.
- Source vs. summary row counts and monetary totals per window.
- Count of missing grain keys or unexpected negative values.
- Refresh duration, rows read/written, and transaction log generated.
- Report query success rates and response times against the summary.

## 7. Materialized Views vs. Self-Managed Summary Tables

Pre-aggregation can be implemented via DBMS-managed materialized views or application/ETL-managed summary tables. Both serve similar goals but differ in refresh mechanics and operational control.

| Criterion | Materialized View | Self-Managed Summary Table |
|---|---|---|
| Query definition | Stored inside the view object | Lives in ETL, stored procedures, or application code |
| Updates | Full refresh or fast/incremental refresh depending on engine and query | Controlled by pipeline: batch, CDC, or event-driven |
| Data freshness | Based on schedule or supported refresh mechanism | Tuned per batch and business SLA |
| Update/delete handling | Limited by engine fast-refresh capabilities and metadata | Can implement positive/negative deltas or targeted recomputes |
| Observability | Relies on DBMS refresh status and metadata | Requires custom checkpoints, logging, and reconciliation |
| Flexibility | Constrained by product materialized view rules | Higher flexibility with higher operational responsibility |

### 7.1. PostgreSQL Materialized Views

PostgreSQL supports materialized views that persist query results. Example:

```sql
CREATE MATERIALIZED VIEW mv_daily_store_sales AS
SELECT sold_at::date AS sales_day,
       store_id,
       currency_code,
       COUNT(DISTINCT order_id) AS order_count,
       SUM(quantity) AS item_quantity,
       SUM(net_amount) AS net_amount
FROM sales
WHERE status = 'COMPLETED'
GROUP BY sold_at::date, store_id, currency_code;

CREATE UNIQUE INDEX ux_mv_daily_store_sales
ON mv_daily_store_sales (sales_day, store_id, currency_code);
```

Full refresh:

```sql
REFRESH MATERIALIZED VIEW mv_daily_store_sales;
```

To allow concurrent reads during refresh under supported conditions:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY mv_daily_store_sales;
```

`CONCURRENTLY` requires the materialized view to already be populated and have a matching unique index covering all rows (not a partial or expression index). Only one refresh can run at a time per materialized view. Refresh still recomputes the underlying query per PostgreSQL mechanics rather than performing automatic incremental refresh. If frequent delta updates are needed, design a custom summary table and pipeline or evaluate suitable extensions.

### 7.2. SQL Server Indexed Views

SQL Server offers indexed views: after creating a view with `SCHEMABINDING` and building a unique clustered index on it, results are materialized and maintained automatically as base tables change. This accelerates certain aggregate queries, though it imposes strict rules on expressions, joins, aggregates, data types, and `SET` options.

Simple example:

```sql
CREATE VIEW dbo.v_daily_store_sales
WITH SCHEMABINDING
AS
SELECT sales_day,
       store_id,
       COUNT_BIG(*) AS sale_count,
       SUM(net_amount) AS net_amount
FROM dbo.Sales
GROUP BY sales_day, store_id;
GO

CREATE UNIQUE CLUSTERED INDEX CIX_v_daily_store_sales
ON dbo.v_daily_store_sales (sales_day, store_id);
```

This is a conceptual example; base tables, data types, schema binding, and `SET` options must satisfy SQL Server's indexed view requirements. Indexed views are maintained synchronously with base-table DML, adding overhead to inserts, updates, and deletes. Measure both read and write workloads, check edition/version support, and verify whether the optimizer actually matches the indexed view. For complex reports or batch-oriented refreshes, a self-managed summary table may fit better.

### 7.3. Oracle Materialized Views

Oracle supports materialized views with refresh modes such as `COMPLETE`, `FAST`, or `FORCE`. Fast refresh applies when the query and metadata qualify, typically requiring materialized view logs on source tables in eligible scenarios. Not all joins, aggregates, or expressions qualify for fast refresh.

Simple declaration example:

```sql
CREATE MATERIALIZED VIEW mv_daily_store_sales
BUILD IMMEDIATE
REFRESH COMPLETE ON DEMAND
AS
SELECT TRUNC(sold_at) AS sales_day,
       store_id,
       currency_code,
       SUM(net_amount) AS net_amount
FROM sales
WHERE status = 'COMPLETED'
GROUP BY TRUNC(sold_at), store_id, currency_code;
```

On-demand refresh:

```sql
BEGIN
  DBMS_MVIEW.REFRESH('MV_DAILY_STORE_SALES', 'C');
END;
/
```

The `'C'` argument requests a complete refresh. For fast refresh, set up materialized view logs, choose appropriate refresh options, and validate eligibility using Oracle metadata/advisor tools. Measure refresh duration, redo/undo volume, locking, and impact on source workloads.

### 7.4. MySQL and Self-Managed Summary Tables

MySQL Server does not provide general materialized views equivalent to the `CREATE MATERIALIZED VIEW` syntax of other DBMSs. A common pattern is creating a summary table and updating it via scheduled events, stored procedures, ETL jobs, or application workers.

Example table schema:

```sql
CREATE TABLE daily_store_sales (
    sales_day DATE NOT NULL,
    store_id BIGINT NOT NULL,
    currency_code CHAR(3) NOT NULL,
    order_count BIGINT NOT NULL DEFAULT 0,
    net_amount DECIMAL(20, 2) NOT NULL DEFAULT 0,
    refreshed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (sales_day, store_id, currency_code)
);
```

MySQL supports `INSERT ... ON DUPLICATE KEY UPDATE` for upserts. However, the pipeline itself must still guarantee batches are never double-applied, updates/deletes are reflected, and checkpoints are durably persisted. Verify storage engine behavior, isolation levels, and DDL behavior for your MySQL version.

## 8. Choosing Full Refresh vs. Incremental Refresh

| Criterion | Full Refresh Fits When | Incremental Fits When |
|---|---|---|
| Source volume | Small or fast to scan | Very large, only a fraction changes per cycle |
| Update frequency | Daily/weekly or infrequent | Continuous or frequent short batches |
| Freshness SLA | Waiting for full refresh is acceptable | Near real-time or short refresh intervals needed |
| Data logic | Simple, rare historical edits/deletes | CDC, event streams, or clear delta rules exist |
| Operational complexity | Prefer simple, auditable workflows | Team can manage watermarks, idempotency, and reconciliation |

Full refresh is simpler and carries lower risk of delta bugs, but can generate heavy read/write load. Incremental refresh cuts processing volume yet requires handling every mutation accurately. When old data rarely changes and only recent days receive late updates, a hybrid strategy rebuilds a recent rolling window while leaving closed periods untouched.

### 8.1. Recent Modification Window

Some systems allow intra-day or recent-day adjustments for a few days after transactions occur. Each run can recompute the most recent 3–7 days and replace results for just those days. Older days are treated as closed and reopened only via an explicit adjustment process.

This strategy is simpler than full CDC when business rules bound late arrivals. Still, implement detection for mutations outside the window, a period-reopening procedure, and periodic reconciliation so adjustments are never missed.

### 8.2. Commit and Checkpoint Ordering

Process each batch in order:

1. Select the source range or batch ID.
2. Read and normalize input data.
3. Compute deltas at the target grain.
4. Apply idempotent updates to the summary table.
5. Persist the batch/checkpoint in the same transaction or recoverable protocol.
6. Commit and publish the new watermark.

If the checkpoint advances before the summary commits, an intermediate failure permanently drops data because the next run skips that range. If the summary commits without persisting the checkpoint, a retry double-counts the batch. Atomic transactions or robust deduplication are mandatory.

## 9. Optimizing Report Queries on Summary Tables

Once a summary table exists, reports still require proper indexes and SQL. Example query by date range and store:

```sql
SELECT sales_day,
       SUM(net_amount) AS revenue,
       SUM(order_count) AS order_count
FROM daily_store_sales
WHERE store_id = :store_id
  AND sales_day >= :from_day
  AND sales_day <  :to_day
  AND currency_code = :currency
GROUP BY sales_day
ORDER BY sales_day;
```

Check:

- Whether the index aligns equality predicates first and range predicates afterward in the right order.
- Summary rows scanned vs. rows returned.
- Whether unnecessary sorts occur because index order fails to satisfy `ORDER BY`.
- Whether a covering index helps without making the index overly wide.
- Whether partition pruning fires if the summary table is date-partitioned.
- Whether joining dimensions after shrinking row counts is better than baking dimension attributes into the grain.

Avoid pre-storing every dimension combination just to eliminate joins. Every additional summary table multiplies refresh work and inconsistency risk. Favor a sufficiently flexible grain first, adding specialized summaries only when workload evidence justifies them.

## 10. Monitoring and Verifying Performance

To evaluate pre-aggregation, measure both report queries and maintenance pipelines.

| Metric Category | Indicators |
|---|---|
| Report latency | p50, p95, p99, timeouts, and error rates |
| Query efficiency | Elapsed time, CPU, logical/physical reads, rows scanned, sorts, and spills |
| Update cost | Batch duration, rows/second, CPU, I/O, log/redo/undo |
| Data freshness | Lag between source commit and summary publication |
| Accuracy | Source-to-summary discrepancies by grain, missing/duplicate batches |
| Storage | Summary table, indexes, staging tables, logs, and history footprint |
| Workload impact | OLTP transaction p95/p99 latency while refreshes or ETL run |

### 10.1. Before-and-After Benchmarking

Select representative report queries and run them on identical datasets under comparable load. Record execution plans and baseline metrics before introducing the summary table. After deployment, re-run queries against the summary table and also measure ETL/refresh overhead.

Never compare a single query's runtime in isolation. For instance, if a report drops from 8 seconds to 300 ms while peak-hour refresh CPU and I/O double OLTP p99 latency, the trade-off may not be acceptable. You may need smaller batches, replica offloading, schedule shifts, or ingestion tuning.

### 10.2. Reconciliation and Alerting

Set up alerts when:

- Watermarks stall or summary lag breaches SLOs.
- Batches fail repeatedly or batches are skipped.
- Source vs. summary revenue or counts diverge past thresholds.
- Summaries show unexpected negative numbers or duplicate grain keys.
- Refreshes exceed expected duration or consume excessive I/O/CPU.
- Table or index size grows faster than projected.

For financial metrics, reconciliation must apply identical rounding, exchange rates, time zones, transaction statuses, and refund rules. Discrepancies often stem from differing business definitions rather than purely technical bugs.

## 11. Example: Choosing a Strategy for a Revenue Dashboard

A dashboard displays revenue by day, store, and region. The source table has 200 million rows with continuous ingestion; transactions can be refunded or adjusted within 48 hours of completion. The dashboard refreshes every minute and requires data freshness within 3 minutes.

A sound design might combine:

1. The rowstore transaction table continues serving writes and detail lookups.
2. A CDC or event stream captures inserts, updates, and refund transitions.
3. An aggregation pipeline computes `day + store + currency` deltas in short micro-batches.
4. Each mutation uses before-image/after-image pairs to emit negative/positive deltas, or rebuilds a rolling two-day window if volume permits.
5. The summary updates atomically with its checkpoint; batch IDs carry a unique constraint against replay.
6. The dashboard queries the summary, joins the store dimension for region, and filters by date range.
7. A daily reconciliation job compares source and summary per day, store, and currency.

Measurements to confirm:

- Dashboard meets p95/p99 latency SLOs.
- CDC and refresh lag stay within the 3-minute budget.
- Batch throughput keeps up with peak transaction rates.
- Updates and refunds decrement old groups and increment new groups accurately.
- Refreshes do not push OLTP write transactions past SLOs.
- Reconciliation detects missing batches, duplicates, and late arrivals.

If the dashboard also needs unique customers by region, never sum per-store unique customer counts because one customer may shop at multiple stores. Compute distinct counts at report grain, retain fine-grained customer identifiers, or use an approved approximate sketch.

## 12. Common Mistakes

- **Choosing overly coarse grain:** loses required analytical dimensions that cannot be reconstructed from stored totals.
- **Choosing overly fine grain:** summary nears source table size, barely reducing I/O while adding maintenance overhead.
- **Summing non-additive metrics:** adding averages, ratios, or distinct counts yields wrong numbers.
- **Ignoring currency and time zones:** mixing monetary units or misaligning business calendar days.
- **Processing only new inserts:** missing updates, deletes, refunds, and late-arriving records.
- **Lacking batch idempotency:** retries apply deltas multiple times.
- **Updating checkpoints out of order:** risks dropping batches or double-counting.
- **Full refreshes ignoring vanished groups:** stale summary rows linger even after source rows disappear.
- **Measuring only report speed:** ignoring refresh time, write load, freshness lag, and OLTP impact.
- **Spawning too many summary tables and indexes:** rapidly inflates update cost, storage, and reconciliation burden.
- **Skipping grain-level reconciliation:** global totals can match by coincidence while individual groups diverge.

## 13. Checklist for Designing and Operating Summary Tables

- [ ] Identified repeated reporting queries and workloads genuinely needing acceleration.
- [ ] Described grain in business terms and defined the unique key.
- [ ] Classified metrics as additive, semi-additive, and non-additive.
- [ ] Defined currency, time zone, transaction status, and rounding rules.
- [ ] Selected full refresh, incremental refresh, or recent rebuild window.
- [ ] Defined how inserts, updates, deletes, and late-arriving data are captured.
- [ ] Designed idempotency, batch IDs, watermarks, and failure recovery.
- [ ] Guaranteed summary updates and checkpoints commit consistently.
- [ ] Chose indexes, partitioning, and retention aligned with actual report queries.
- [ ] Implemented grain-level reconciliation between source and summary.
- [ ] Measured report latency, refresh duration, CPU, I/O, logs, and data freshness.
- [ ] Tested mixed workloads and impact on OLTP transactions.
- [ ] Configured alerts for failed batches, lagging watermarks, and data mismatches.
- [ ] Saved baseline and before/after results proving net system-wide benefit.

Pre-aggregation enables repeated reports to read less data and offload heavy query-time computation. Its effectiveness depends on choosing the right grain, handling metric additivity properly, selecting an appropriate refresh strategy, and accurately processing every source mutation. With idempotency, atomic checkpoints, reconciliation, and read/write benchmarks in place, summary tables dramatically cut report latency while preserving business accuracy and freshness SLAs.
