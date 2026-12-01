# Data Refresh, Latency, and DBMS-Specific Requirements

A SQL report can compute total revenue in a few milliseconds even when the raw transactions table contains tens of millions of rows. Instead of scanning and aggregating all transactions every time a user opens a dashboard, systems precompute results into a **materialized view**, **summary table**, or **intermediate/staging table**.

Once data is pre-stored, however, a new problem appears: **how fresh is that result?** If a user just placed an order and the dashboard does not show it yet, the query may not be wrong—the source data changed while the precomputed summary has not yet refreshed.

This lesson belongs to **Database SQL → Views and Intermediate Tables → Data Refresh, Latency, and DBMS-Specific Requirements**. It helps distinguish ordinary views from materialized outputs, design refresh cadences, measure lag, choose between full and incremental refresh, handle concurrent transactions, and understand differences across **PostgreSQL, Oracle, SQL Server, MySQL, SQLite**, and analytical data platforms.

The goal goes beyond writing a `REFRESH` command. You need to answer **which data is read, when it is computed, when it is published, who is allowed to refresh, how stale results can get, and what happens when a refresh fails**.

## 1. How Do Ordinary Views, Materialized Views, and Intermediate Tables Differ?

Suppose `orders` stores individual orders, while a dashboard needs daily paid order counts and revenue by region.

There are at least three ways to organize this:

| Organization | Results stored separately? | When sources change | Who is responsible for refreshing? |
| --- | --- | --- | --- |
| **Ordinary view** | Normally **no** separate query results stored | Next read evaluates the view definition over visible data | The DBMS executes the query on read; no separate data refresh schedule |
| **Materialized view** | **Yes**, stores materialized results | Results can grow **stale** until maintained or refreshed | Depends on DBMS: manual, scheduled, on-commit, or other maintenance |
| **Intermediate / summary table** | **Yes**, created by an app or pipeline | Does not auto-update unless triggers/jobs/SQL update this table | Application, ETL/ELT, scheduler, or custom pipeline |

### 1.1. An ordinary view is a query definition

PostgreSQL example:

```sql
CREATE VIEW v_daily_sales AS
SELECT
    region,
    order_day,
    COUNT(*) AS paid_orders,
    SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY region, order_day;
```

This view gives an object name to a query. When running `SELECT ... FROM v_daily_sales`, the DBMS executes logic reading base tables under the running statement's semantics and snapshot. Its results **have no separate refresh cycle**.

Never claim "ordinary views are always strictly real-time": a view might read from a **lagging replica**, a delayed-sync base table, or an older open transaction snapshot. It simply does not create **a materialized result copy needing refresh** under standard view semantics.

### 1.2. A materialized view stores results

Conceptual flow:

```text
orders (transaction rows)
        │
        │ Aggregated by region, order_day
        ▼
mv_daily_sales (stored results)
        │
        ▼
Dashboard reads fast
```

If a paid order is inserted after the last refresh, the materialized view will **not yet reflect that order**.

### 1.3. Self-managed intermediate table

A table such as:

```sql
CREATE TABLE daily_sales_snapshot (
    region       TEXT NOT NULL,
    order_day    DATE NOT NULL,
    paid_orders  BIGINT NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (region, order_day)
);
```

does not know how to update itself when `orders` changes. The system needs a job running `INSERT`, `UPDATE`, `DELETE`, `MERGE`, or upserts to maintain it.

**Key takeaway:** *Ordinary views are a query layer; materialized views and summary tables are stored data governed by a freshness contract.*

## 2. "Freshness" and "Latency" Are Not a Single Timestamp

An order can pass through multiple timestamps:

```text
10:00:00  Customer places order in application
10:00:02  Order-creation transaction COMMITs in source database
10:00:07  Pipeline receives source change
10:01:00  Refresh job starts reading source snapshot
10:01:25  Job finishes computing
10:01:30  New summary is published
10:01:34  Dashboard runs SELECT and displays result
```

These timestamps are not interchangeable.

| Timestamp | Meaning |
| --- | --- |
| `event_time` | When the business event occurred |
| `source_commit_time` | When the change committed in the source database |
| `ingested_at` | When the pipeline received the event |
| `refresh_started_at` | When the refresh run started |
| `source_cutoff` / `source_watermark` | The source timestamp or change offset **actually covered** |
| `published_at` | When the new result set became visible to readers |
| `query_time` | When the user/application queried the result |

In the timeline above, elapsed time from **source commit to publication** is about **88 seconds**; from source commit to dashboard read is about **92 seconds**. Neither equals the refresh job's execution time alone (30 seconds).

### Freshness lag (*visibility latency*)

A useful measurement is:

```text
visibility_latency(event)
  = time event becomes reflected in read results
    − time event committed at source
```

Measuring from **source commit** matches promises like "confirmed orders appear on the dashboard within at most N minutes."

In practice, many systems do not store exact commit timestamps on every event. You may need **commit LSN**, sequences, source offsets, CDC cursors, or another well-defined proxy.

### Age since last refresh is not exact data lag

```text
now − last_successful_refresh_at
```

only tells you how long ago a refresh succeeded—**it does not prove every source change prior to that timestamp was included**.

A job can succeed while reading a replica lagging 10 minutes behind, or while processing only one partition. Conversely, if the source had zero new data, the dashboard can be 100% accurate even if the last refresh happened hours ago.

Therefore, track **both refresh cadence and source progress covered**.

## 3. Report Freshness Is a Business Requirement

Define acceptable lag before picking a technology:

| Need | Illustrative freshness target | Design suggestion |
| --- | --- | --- |
| Balance for transaction authorization | Nearly immediate at decision time | Read/write source directly with proper consistency; never rely on stale snapshots |
| Operational sales dashboard | A few minutes | Periodic refresh or incremental pipeline |
| Daily summary report | After period close or several hours | Periodic snapshot with explicit `as_of` |
| Model training dataset | Versioned or fixed schedule | Versioned snapshot for reproducibility |
| Reference product catalog | Several minutes acceptable | Cache/materialized view with invalidation policy |

These intervals are **examples only**, not universal defaults.

Write requirements as an explicit contract:

> "95% of committed source orders must appear in the sales report within 3 minutes; at most 10 minutes during incidents, and the dashboard must display the published data cutoff timestamp."

This is an example **SLO** (*Service Level Objective*) for freshness. If the business strictly forbids ever exceeding 10 minutes, design and verification must be tighter than a p95 target.

## 4. How Refresh Cadence Creates Latency

Suppose a job starts every **5 minutes**, runs for **2 minutes**, and reads a snapshot pinned when the job starts:

```text
00:00 Job #1 starts (snapshot t=00)
00:02 Job #1 publishes
00:05 Job #2 starts (snapshot t=05)
00:07 Job #2 publishes
00:10 Job #3 starts (snapshot t=10)
00:12 Job #3 publishes
```

If a transaction commits **right after snapshot t=00**, Job #1 misses it; Job #2 picks it up and publishes around t=07. Latency in this example reaches roughly **7 minutes**, even though the job runs every 5 minutes.

### Estimation formula, not a guarantee

With regular start intervals `S`, snapshot-to-publish duration `R`, no failures, no source lag, and no overlapping runs:

```text
Approximate worst-case lag ≈ S + R
```

For `S = 5 minutes` and `R = 2 minutes` → nearly **7 minutes**.

In production, also add source-to-reader replication lag, scheduler queueing, lock contention, retries, long-running source transactions, metadata publishing, and external caches.

If job runtime exceeds the interval `S`, runs overlap or get skipped. At that point, the simple formula no longer holds for SLO claims.

### Queries reading while a refresh runs

For batch-refreshed materialized views, new data typically becomes visible to readers **only after publication completes**. Starting a `REFRESH` does not mean dashboards see partial new data mid-flight.

Whether readers **get blocked** and how old snapshots are preserved depends on the DBMS and refresh mode.

---

## 5. Preparing the PostgreSQL Hands-On Dataset

The main lab uses PostgreSQL, which provides `CREATE MATERIALIZED VIEW` and `REFRESH MATERIALIZED VIEW`.

**Use a dedicated test database/schema:** regular tables and materialized views are visible across sessions. Never run the `DROP` or `UPDATE` commands below on production objects.

Create the source table:

```sql
CREATE TABLE lab_orders_318 (
    order_id    INTEGER PRIMARY KEY,
    region      TEXT NOT NULL,
    paid_at     TIMESTAMPTZ NOT NULL,
    amount      NUMERIC(12, 2) NOT NULL,
    status      TEXT NOT NULL
);

INSERT INTO lab_orders_318 (
    order_id, region, paid_at, amount, status
)
VALUES
    (1, 'North', TIMESTAMPTZ '2026-08-01 09:00:00+00', 100.00, 'PAID'),
    (2, 'North', TIMESTAMPTZ '2026-08-01 10:00:00+00',  50.00, 'PAID'),
    (3, 'North', TIMESTAMPTZ '2026-08-02 11:00:00+00',  80.00, 'PAID'),
    (4, 'South', TIMESTAMPTZ '2026-08-01 12:00:00+00',  60.00, 'PAID'),
    (5, 'South', TIMESTAMPTZ '2026-08-02 13:00:00+00',  30.00, 'DRAFT');

SELECT order_id, region, paid_at, amount, status
FROM lab_orders_318
ORDER BY order_id;
```

The table has five orders: four `PAID` and one `DRAFT`. `DRAFT` orders are excluded from paid revenue.

### Why pin the reporting time zone?

`paid_at` is `TIMESTAMPTZ`. Business dates vary by time zone. Here we choose **UTC dates**, independent of connection time zone settings:

```sql
(paid_at AT TIME ZONE 'UTC')::DATE
```

In real applications, standardize the reporting time zone: UTC, store local time, or customer local time. Changing the time zone after materializing shifts rows to different days even though source timestamps did not change.

## 6. Ordinary Views in PostgreSQL: No REFRESH Command Needed

Create the view:

```sql
CREATE VIEW lab_daily_sales_view_318 AS
SELECT
    region,
    (paid_at AT TIME ZONE 'UTC')::DATE AS business_day,
    COUNT(*) AS paid_orders,
    SUM(amount) AS total_amount
FROM lab_orders_318
WHERE status = 'PAID'
GROUP BY region, (paid_at AT TIME ZONE 'UTC')::DATE;
```

Query results:

```sql
SELECT region, business_day, paid_orders, total_amount
FROM lab_daily_sales_view_318
ORDER BY region, business_day;
```

Initially:

| region | business_day | paid_orders | total_amount |
| --- | --- | ---: | ---: |
| North | 2026-08-01 | 2 | 150.00 |
| North | 2026-08-02 | 1 | 80.00 |
| South | 2026-08-01 | 1 | 60.00 |

`DRAFT` is excluded.

### From base table to view

When another transaction commits a new `PAID` order, the next query against the ordinary view evaluates over source data visible in the reader's snapshot. No `REFRESH VIEW` is needed; PostgreSQL has no such command for ordinary views.

This does not promise fast queries: if aggregation must scan massive tables, each read of the view still incurs CPU, I/O, and grouping work.

## 7. PostgreSQL Materialized Views: Storing Results at Creation or Refresh

Create a materialized view with the same aggregation definition:

```sql
CREATE MATERIALIZED VIEW lab_daily_sales_mv_318 AS
SELECT
    region,
    (paid_at AT TIME ZONE 'UTC')::DATE AS business_day,
    COUNT(*) AS paid_orders,
    SUM(amount) AS total_amount
FROM lab_orders_318
WHERE status = 'PAID'
GROUP BY region, (paid_at AT TIME ZONE 'UTC')::DATE
WITH DATA;
```

`WITH DATA` tells PostgreSQL to run the query at creation time to populate initial rows into the materialized view.

```sql
SELECT region, business_day, paid_orders, total_amount
FROM lab_daily_sales_mv_318
ORDER BY region, business_day;
```

At initialization, results match the ordinary view.

### Nature of a PostgreSQL materialized view

- Defined by a source query.
- Stores **result rows** as a materialized relation.
- Can have indexes on materialized outputs.
- **Does not auto-update** when `lab_orders_318` changes.
- Updating stored results requires `REFRESH MATERIALIZED VIEW` (or an explicit orchestration job).

**This does not mean materialized views are faster for every operation.** Reads can be fast, yet refreshing consumes compute, maintains indexes, and uses disk space; measure total cost.

## 8. Observing Divergence When Sources Change

Now add a paid North order. This modifies the **practice table**; never run on unrelated data.

```sql
INSERT INTO lab_orders_318 (
    order_id, region, paid_at, amount, status
)
VALUES (
    6, 'North', TIMESTAMPTZ '2026-08-01 14:00:00+00',
    25.00, 'PAID'
);
```

Compare:

```sql
SELECT 'ordinary_view' AS source_type,
       region, business_day, paid_orders, total_amount
FROM lab_daily_sales_view_318
WHERE region = 'North'
  AND business_day = DATE '2026-08-01'

UNION ALL

SELECT 'materialized_view' AS source_type,
       region, business_day, paid_orders, total_amount
FROM lab_daily_sales_mv_318
WHERE region = 'North'
  AND business_day = DATE '2026-08-01'
ORDER BY source_type;
```

Expected:

| source_type | region | business_day | paid_orders | total_amount |
| --- | --- | --- | ---: | ---: |
| materialized_view | North | 2026-08-01 | 2 | 150.00 |
| ordinary_view | North | 2026-08-01 | 3 | 175.00 |

Both objects use **the exact same aggregation formula**. The difference comes solely from **when the data was computed and stored**.

### Refreshing the materialized view

```sql
REFRESH MATERIALIZED VIEW lab_daily_sales_mv_318;
```

After refresh succeeds, query again:

```sql
SELECT region, business_day, paid_orders, total_amount
FROM lab_daily_sales_mv_318
WHERE region = 'North'
  AND business_day = DATE '2026-08-01';
```

The result becomes **3 orders / 175.00**.

### Refresh does more than append new orders

When the source undergoes:

- `INSERT` of new orders,
- `UPDATE` transitioning `DRAFT` to `PAID`,
- `UPDATE` editing amounts,
- `DELETE` of a paid order,

a full refresh **recomputes results from the current source state**, rather than merely adding new transaction amounts.

This avoids many bugs common in hand-rolled incremental pipelines, at the cost of reading and re-aggregating full source data.

## 9. PostgreSQL REFRESH and Concurrent Read Access

PostgreSQL offers two notable forms:

```sql
REFRESH MATERIALIZED VIEW lab_daily_sales_mv_318;
```

and:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY lab_daily_sales_mv_318;
```

### 9.1. Standard REFRESH

During a non-`CONCURRENTLY` refresh, PostgreSQL acquires locks on the materialized view that **block concurrent `SELECT` queries** reading that materialized view until the refresh finishes.

The advantage is a simpler refresh execution path; the downside is reader blocking that may violate availability on live dashboards.

### 9.2. REFRESH CONCURRENTLY

`CONCURRENTLY` allows concurrent `SELECT` queries to continue reading the materialized view while a refresh runs, preserving consistency and swapping in changes upon completion.

However, it enforces strict prerequisites. Simply adding the keyword is not enough.

### 9.3. Creating a qualifying UNIQUE index

Our practice materialized view has **at most one row per `(region, business_day)`** because of `GROUP BY`. Create a unique index on those two output columns:

```sql
CREATE UNIQUE INDEX lab_daily_sales_mv_318_uq
ON lab_daily_sales_mv_318 (region, business_day);
```

Then:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY lab_daily_sales_mv_318;
```

In PostgreSQL, `CONCURRENTLY` requires at least **one `UNIQUE` index over plain column names**, covering **all rows**, with **no** expressions and **no** partial `WHERE` predicate.

Examples of indexes **not eligible** for concurrent refresh:

```sql
-- Partial unique index: does not cover all rows
-- CREATE UNIQUE INDEX ... ON mv(region, business_day)
-- WHERE region = 'North';

-- Expression unique index: not bare column names
-- CREATE UNIQUE INDEX ... ON mv(lower(region), business_day);
```

A primary key on the base table **does not substitute** for a `UNIQUE` index on the **materialized view** itself.

### 9.4. Why CONCURRENTLY does not mean incremental

In core PostgreSQL, `REFRESH MATERIALIZED VIEW CONCURRENTLY` still re-computes the defining query and diffs against old contents to apply updates. It is **not** a mechanism that processes only new transactions since a business watermark.

Concurrent refresh can consume more resources than standard refresh in some workloads. Measure runtime and I/O rather than assuming `CONCURRENTLY` is always faster.

## 10. PostgreSQL WITH NO DATA and Initial Population

You can create a materialized view unpopulated:

```sql
-- Structural example; do not recreate with the same name if it already exists.
CREATE MATERIALIZED VIEW some_unpopulated_mv AS
SELECT ...
WITH NO DATA;
```

When using `WITH NO DATA`:

- The materialized view is created but **is not yet queryable as a populated relation**.
- An initial `REFRESH MATERIALIZED VIEW ... WITH DATA` is required to load rows.
- `REFRESH MATERIALIZED VIEW CONCURRENTLY` **cannot** run while the materialized view is **unpopulated**.

Example in your lab schema if practicing a second object:

```sql
CREATE MATERIALIZED VIEW lab_empty_mv_318 AS
SELECT
    region,
    COUNT(*) AS order_count
FROM lab_orders_318
GROUP BY region
WITH NO DATA;

REFRESH MATERIALIZED VIEW lab_empty_mv_318 WITH DATA;

SELECT region, order_count
FROM lab_empty_mv_318
ORDER BY region;
```

Creating unpopulated views is helpful for separating schema setup from heavy initial queries. Never treat an unpopulated MV as a valid empty table for dashboards.

### Avoid overlapping refreshes on the same materialized view

PostgreSQL permits **only one refresh at a time per materialized view**. If a scheduler launches a new run while the prior run is still executing, lock waiting or job pileups occur.

Design **single-flight execution**: skip or serialize overlapping runs targeting the same MV, and alert on queued or slow jobs.

---

## 11. Modifying/Deleting Source Data and Verifying Full Refresh

Suppose South's `order_id = 5` changes from `DRAFT` to `PAID`:

```sql
UPDATE lab_orders_318
SET status = 'PAID'
WHERE order_id = 5;
```

The source now has a `PAID` order for `South / 2026-08-02` totaling 30.

Before refresh, the materialized view **lacks `South / 2026-08-02`**. After:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY lab_daily_sales_mv_318;
```

querying:

```sql
SELECT region, business_day, paid_orders, total_amount
FROM lab_daily_sales_mv_318
WHERE region = 'South'
ORDER BY business_day;
```

now includes `2026-08-02 / 1 order / 30`.

Next, delete a `PAID` order from the source:

```sql
DELETE FROM lab_orders_318
WHERE order_id = 4;
```

and run a full refresh: the `South / 2026-08-01` group **disappears** because no `PAID` orders remain for that group.

Key lesson: full refresh does not only insert/update summary rows—it must also **remove summary rows that are no longer valid**.

Self-managed summary tables must implement matching deletion rules. Pipelines that only upsert incoming batches without deleting emptied groups leave "ghost rows" from the past.

## 12. Full Refresh vs. Incremental Refresh

There are two main families of strategies.

### Full refresh

Concept:

```text
Read current source state
     ↓
Re-run entire aggregation query
     ↓
Replace/publish new result set
```

Pros:

- Easy to understand and reconcile against base tables.
- Handles `INSERT`, `UPDATE`, and `DELETE` accurately whenever the source query reflects truth.
- Less vulnerable to delta-compensation bugs.
- Well suited for small/medium sources or infrequent refreshes.

Cons:

- High CPU/I/O cost over entire datasets.
- Runtime scales with total source volume.
- Can cause resource contention or block readers depending on DBMS.
- Long runs may publish data that already missed commits occurring after the job's start snapshot.

### Incremental refresh

Concept:

```text
Source from prior checkpoint to new checkpoint
                 ↓
          Select changes
                 ↓
          Compute delta impact
                 ↓
        Update affected groups
                 ↓
      Save checkpoint with results
```

Pros:

- Avoids re-scanning full history when few rows changed.
- Achieves lower latency and lower recompute cost.
- Ideal for huge tables or continuous event streams.

Cons:

- Hard to handle `UPDATE`, `DELETE`, late-arriving data, out-of-order events, and backdated edits.
- Requires reliable watermarks/checkpoints.
- Must prevent double-applying or dropping events.
- Needs reconciliation and a **full rebuild** path when drift is detected.

**Incremental refresh is not an automatic optimization for every query.** Aggregates like `MIN`, `MAX`, `COUNT(DISTINCT)`, or complex joins are difficult to maintain purely via simple deltas when rows are updated or deleted.

---

## 13. Intermediate Table Full Refresh Using Transactions

When a DBMS lacks native materialized views or an app needs tight publication control, store results in a regular table.

Create a separate table in PostgreSQL lab:

```sql
CREATE TABLE lab_daily_sales_table_318 (
    region       TEXT NOT NULL,
    business_day DATE NOT NULL,
    paid_orders  BIGINT NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (region, business_day)
);
```

A simple transactional refresh:

```sql
BEGIN;

DELETE FROM lab_daily_sales_table_318;

INSERT INTO lab_daily_sales_table_318 (
    region, business_day, paid_orders, total_amount
)
SELECT
    region,
    (paid_at AT TIME ZONE 'UTC')::DATE,
    COUNT(*),
    SUM(amount)
FROM lab_orders_318
WHERE status = 'PAID'
GROUP BY region, (paid_at AT TIME ZONE 'UTC')::DATE;

COMMIT;
```

Under PostgreSQL MVCC, uncommitted changes from this transaction are hidden from other `READ COMMITTED` readers. Readers see either the committed state before the transaction or the complete committed state after, never an intermediate state where `DELETE` cleared the table before `INSERT` finished.

### Limits of DELETE + INSERT

- Rewriting the whole table generates heavy write load and dead tuples.
- Causes table bloat and `VACUUM` work.
- Requires lock/contention monitoring against concurrent jobs.
- Not ideal for huge tables or high-frequency refreshes.
- DBMSs vary on transactional DDL, `TRUNCATE`, and reader locking.

**Specifically in PostgreSQL, `TRUNCATE` is not MVCC-safe identically to `DELETE` for older concurrent snapshots.** Never swap `DELETE` for `TRUNCATE` assuming existing reader snapshots remain untouched. Always design refreshes around your DBMS's transaction/locking semantics.

### Why keep DELETE and INSERT in the same transaction?

If a job runs:

```sql
DELETE FROM lab_daily_sales_table_318;
COMMIT;

-- Connection drops or error happens here.

INSERT INTO lab_daily_sales_table_318 ...
COMMIT;
```

readers can observe a **committed empty table** in between or after failure. That is an integrity failure exposing an incomplete publication, not merely "slightly stale data."

---

## 14. Publishing via Snapshot Versions: Avoiding Disrupting Active Reads

A safer pattern for intermediate tables is **writing new rows under a new `snapshot_id`**, validating completeness, and flipping an "active pointer" inside a transaction.

Model:

```text
report_rows
  snapshot_id=41  ← old version, still served to readers
  snapshot_id=42  ← new version being built, not yet published

report_active
  report_name='daily_sales', active_snapshot_id=41

After validation and COMMIT:
  report_active.active_snapshot_id=42
```

### Illustrative PostgreSQL schema

```sql
CREATE TABLE lab_report_rows_318 (
    snapshot_id  BIGINT NOT NULL,
    region       TEXT NOT NULL,
    business_day DATE NOT NULL,
    paid_orders  BIGINT NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (snapshot_id, region, business_day)
);

CREATE TABLE lab_report_active_318 (
    report_name        TEXT PRIMARY KEY,
    active_snapshot_id BIGINT NOT NULL,
    published_at       TIMESTAMPTZ NOT NULL
);
```

Assuming snapshot 41 is live and we build snapshot 42:

```sql
-- In the lab DB, snapshot_id must be allocated uniquely
-- and one job should coordinate publication.
INSERT INTO lab_report_rows_318 (
    snapshot_id, region, business_day, paid_orders, total_amount
)
SELECT
    42,
    region,
    (paid_at AT TIME ZONE 'UTC')::DATE,
    COUNT(*),
    SUM(amount)
FROM lab_orders_318
WHERE status = 'PAID'
GROUP BY region, (paid_at AT TIME ZONE 'UTC')::DATE;
```

Once snapshot 42 is complete and validated, flip the pointer in one transaction:

```sql
BEGIN;

INSERT INTO lab_report_active_318 (
    report_name, active_snapshot_id, published_at
)
VALUES ('daily_sales', 42, CURRENT_TIMESTAMP)
ON CONFLICT (report_name) DO UPDATE
SET active_snapshot_id = EXCLUDED.active_snapshot_id,
    published_at = EXCLUDED.published_at;

COMMIT;
```

Reading the active version:

```sql
SELECT
    r.region, r.business_day, r.paid_orders, r.total_amount,
    a.active_snapshot_id, a.published_at
FROM lab_report_active_318 AS a
JOIN lab_report_rows_318 AS r
  ON r.snapshot_id = a.active_snapshot_id
WHERE a.report_name = 'daily_sales'
ORDER BY r.region, r.business_day;
```

Benefit: publishing a new version is mostly **flipping a pointer**, without touching rows currently being read.

### Design details still required

- Allocate unique `snapshot_id`s with job locking and strict publication ordering.
- Never flip the pointer to an **incomplete** snapshot.
- Prevent a slow older job from overwriting the pointer of a newer job.
- Clean up old snapshots while respecting active readers and retention policies.
- Store metadata like `source_watermark` alongside each snapshot so coverage is clear.
- Multi-statement read transactions can see the pointer flip mid-run depending on isolation; if an entire multi-query report needs one version, read and **pin `snapshot_id`** for that report session.

Never treat `UPDATE active_snapshot_id = 42` as sufficient without version allocation and backward-publish protection.

---

## 15. Incremental Refresh Using Delta Events

A clean incremental case is an **append-only additive stream**. Each new event adds a delta to a group.

Example event stream:

```text
event_id | region | day        | amount_delta
---------+--------+------------+-------------
1        | North  | 2026-08-01 | 100
2        | North  | 2026-08-01 |  50
3        | South  | 2026-08-01 |  60
4        | North  | 2026-08-02 |  80
```

The summary table simply adds **unprocessed** deltas:

```sql
-- PostgreSQL: delta upsert pattern; the batch must contain only
-- previously unapplied events, grouped to at most one row per key.
INSERT INTO daily_totals (region, business_day, total_amount)
SELECT
    region,
    event_day,
    SUM(amount_delta)
FROM new_events
GROUP BY region, event_day
ON CONFLICT (region, business_day) DO UPDATE
SET total_amount =
    daily_totals.total_amount + EXCLUDED.total_amount;
```

This is an **illustrative pattern**; `daily_totals` and `new_events` are hypothetical incremental-pipeline names, not tables created in Section 5's lab.

### Why retries easily cause double-counting

If a batch with delta +100 is applied **twice**, the total jumps by +200. `ON CONFLICT DO UPDATE` resolves duplicate **summary keys**, not duplicate **event identities**.

For safety, track processed `event_id`s or checkpoints and update totals inside **the same transaction** as appropriate.

### Why GROUP BY before ON CONFLICT?

In PostgreSQL, if a single `INSERT ... ON CONFLICT DO UPDATE` feeds **multiple input rows sharing the same `(region, business_day)` key**, it cannot update the same target row twice in one command and throws a cardinality error. Pre-aggregating inputs by target key guarantees **one delta row per group**.

### Delta events differ from order-state tables

`lab_orders_318` stores **current** order state. When `DRAFT` becomes `PAID`, or a paid order is cancelled, you must compute the net delta between **old and new state**. Simply querying "recently updated orders" and taking `SUM(amount)` would re-add revenue already counted earlier.

**Defining accurate delta events** is usually harder than writing the `UPSERT`.

---

## 16. Watermarks and Checkpoints: Knowing How Far You Processed

An incremental pipeline must store how far it has processed:

```text
last_processed_event_id = 5000
new events = 5001..5050
after successful processing:
last_processed_event_id = 5050
```

If the checkpoint advances to 5050 **before** writing the summary updates and the job crashes, the next run skips those events: **lost updates**.

If summary updates commit while the checkpoint fails to advance, a retry re-applies those deltas: **double counting**.

### Updating summaries and checkpoints in one transaction

Principle pattern:

```sql
BEGIN;

-- 1. Lock or claim exclusive ownership of the pipeline slice.
-- 2. Select a deterministic batch of events.
-- 3. Apply deltas to the summary table.
-- 4. Update checkpoint for the exact processed events.

COMMIT;
```

When all steps live in the same database/transaction, they commit or roll back atomically.

Systems spanning **message broker + database + external API** need stronger patterns, as a database transaction cannot span brokers or HTTP calls. Use **inbox/outbox** tables, CDC offsets, and idempotent handlers.

### Trap: Increasing IDs do not equal COMMIT order

Suppose Transaction A allocates `event_id = 5001` without committing yet. Transaction B allocates `event_id = 5002` and commits first. The job sees 5002 and advances its watermark to 5002. Later Transaction A commits 5001; subsequent runs querying `event_id > 5002` **miss 5001 forever**.

Never assume `BIGSERIAL`, `AUTO_INCREMENT`, or creation timestamps strictly reflect **commit** order under concurrent transactions.

Sequence-based checkpoints need mechanisms ensuring commit-ordered visibility, CDC/WAL commit logs, or gap-detection designs.

---

## 17. Late-Arriving Data and Retroactive Edits

A store submits an August 1 order, but network downtime delays delivery until August 3. If a job only refreshes "today," that order **never appears** in August 1 totals.

Distinguish:

- **Event time:** business timestamp on the order.
- **Ingestion time:** when the pipeline received the order.
- **Update/commit time:** when the row was modified/committed in the source.

### Lookback window

A practical pattern is recomputing the **last N days** on every run instead of only today:

```sql
-- PostgreSQL: example period filter for recomputing a window,
-- not a full materialized view refresh with WHERE.
SELECT
    region,
    (paid_at AT TIME ZONE 'UTC')::DATE AS business_day,
    COUNT(*) AS paid_orders,
    SUM(amount) AS total_amount
FROM lab_orders_318
WHERE status = 'PAID'
  AND paid_at >= TIMESTAMPTZ '2026-07-26 00:00:00+00'
  AND paid_at <  TIMESTAMPTZ '2026-08-03 00:00:00+00'
GROUP BY region, (paid_at AT TIME ZONE 'UTC')::DATE;
```

An intermediate-table pipeline can **atomically replace results for dates in the lookback window** from current source data.

### Lookback is not a complete solution

If an order is edited after **30 days**, a 7-day lookback misses it. Know your source contract:

- How long after placement can orders be refunded or cancelled?
- Is there detection for historical changes?
- Should CDC capture both old and new values?
- Is there a periodic full rebuild for reconciliation?
- When closed periods are adjusted, are reports allowed to restate history?

Base lookback length on **empirical late-arrival distributions and business policies**, not guesswork.

---

## 18. Why UPDATE and DELETE Complicate Incremental Refresh

Consider a `PAID` order of 100 already included in monthly totals.

### Updating amount 100 → 130

If a job sees the updated row and adds **130**, the total inflates wrongly. You must apply **+30** (`new − old`), or recompute the affected time bucket.

### Cancelling PAID → CANCELLED

If business rules exclude cancelled orders from revenue, totals must **subtract 100**, rather than ignoring the row just because its current status is no longer `PAID`.

### Changing date or region

If an order moves from `North/08-01` to `South/08-02`, you must:

- Subtract its contribution from the old bucket.
- Add it to the new bucket.

Updating only the new bucket leaves ghost revenue in the old bucket.

### DELETE

If a record is physically deleted, a job scanning only **currently existing** rows sees no trace of what vanished. You need **CDC delete events, tombstones**, audit/change logs, or bucket recomputation.

### Comparison table

| Source change | Full refresh | Incremental refresh |
| --- | --- | --- |
| `INSERT` a new `PAID` order | Recomputes, includes new order | Adds new contribution |
| `UPDATE` amount 100 → 130 | Recomputes to new amount | Applies +30 delta or recomputes bucket |
| `PAID` → `CANCELLED` | Recomputes, excludes order | Subtracts old contribution |
| Date or region change | Recomputes both buckets accurately | Updates both old and new buckets |
| `DELETE` order | Order absent from new results | Must explicitly detect deletion |
| Formula change | Recomputes using new query | Often requires full historical rebuild |

Thus, whenever **source data can be updated or deleted arbitrarily**, incremental refresh requires far more design than "fetch rows with `created_at` newer than last run."

## 19. Is MAX(updated_at) Alone Enough?

A pipeline might try:

```sql
SELECT *
FROM source_table
WHERE updated_at > :last_watermark
ORDER BY updated_at;
```

This pattern carries serious risks:

1. **Timestamp ties:** two rows share the exact same `updated_at`; checkpointing at that timestamp can skip a sibling row.
2. **Clock skew:** application timestamps do not always match commit order.
3. **`DELETE`s:** deleted rows disappear from queries.
4. **Missed timestamp updates:** some write paths mutate columns without updating `updated_at`.
5. **Late-committing transactions:** a row with an older timestamp may become visible only after the checkpoint passed it.
6. **Group key mutations:** you need both old and new group keys.

### Composite cursors help but do not solve all concurrency

Using `(updated_at, id)` with total ordering avoids ties:

```sql
WHERE (updated_at, id) > (:last_updated_at, :last_id)
ORDER BY updated_at, id
```

Still, if a transaction with an earlier timestamp **commits late**, a timestamp-based composite cursor can still miss it. You still need commit-ordered guarantees or reliable CDC.

### Practical recommendations

- Use **commit logs / CDC offsets** when completeness across commits is required.
- When timestamp polling is unavoidable, combine overlap/lookback windows, idempotent upserts, and reconciliation—and document its limits.
- Advance checkpoints only after corresponding outputs are safely published.
- Schedule periodic **full reconciliations** to catch drift.
- Monitor the age of the oldest unprocessed event, not solely `MAX(updated_at)` processed.

---

## 20. Failed Refreshes: Keep Old Data or Publish Broken Data?

Suppose a dashboard reads materialized data for 1,000 regions; a refresh processes 700 regions and crashes.

Two publishing behaviors carry very different risks:

### Partial non-transactional publish

```text
Delete old data
  → write 700 regions
  → crash
  → dashboard is missing 300 regions
```

This is a **data-integrity failure**, not merely stale data.

### Atomic publish after new build completes

```text
Keep serving old version
  → build new version separately
  → run minimum sanity checks
  → publish atomically in transaction
  → on error, keep previous version and flag stale
```

The second approach suits reporting: **older complete data** beats **newer randomly incomplete data**, provided the dashboard displays the data timestamp and raises alerts.

### Never mark a failed refresh as successful

Metadata should record:

- `last_successful_refresh_at`.
- `last_attempt_at`.
- `last_error` / error code.
- Published `source_watermark`.
- `refresh_duration`.
- SQL/schema version used.
- `row_count` or checksums for reconciliation if needed.

If a job fails, **never advance the published watermark** and never display a "recently refreshed" timestamp as if the build succeeded.

---

## 21. Monitoring Freshness: Multi-Layer Checks

An operations dashboard should monitor at least four signal groups:

| Group | Example metrics | Purpose |
| --- | --- | --- |
| **Scheduler/job** | Time since last successful refresh, runtime, consecutive failures | Are jobs running reliably? |
| **Source → pipeline** | CDC lag, queue backlog, latest source offset vs. processed offset | Are changes waiting to be processed? |
| **Pipeline → published** | Snapshot `source_watermark`, `published_at`, snapshot version | How far does live data reach? |
| **Data quality** | Row counts, daily revenue, duplicate keys, source reconciliation | Even when refresh succeeded, are numbers right? |

### Distinct alert scenarios

**Case A:** refresh runs on schedule yet `source_watermark` stalls despite new source orders → suspect dropped pipeline events, lagging replica, or bad cursor.

**Case B:** watermark advances yet publishing fails → do not mark visible data as updated.

**Case C:** new version publishes and job succeeds, yet reconciliation totals drop unexpectedly → suspect aggregation logic, multiplying joins, schema drift, or unexpected source deletes.

**Case D:** zero new orders for two days, making refresh age look old → data may still be accurate; check **source activity** before alerting on "refresh age" as broken lag.

### Example job-tracking metadata table

```sql
-- PostgreSQL: reference schema for a run-tracking table;
-- REFRESH MATERIALIZED VIEW does not populate this automatically.
CREATE TABLE lab_refresh_runs_318 (
    run_id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pipeline_name    TEXT NOT NULL,
    started_at       TIMESTAMPTZ NOT NULL,
    finished_at      TIMESTAMPTZ,
    published_at     TIMESTAMPTZ,
    source_watermark TEXT,
    status           TEXT NOT NULL,
    error_message    TEXT
);
```

Application jobs must explicitly log start/success/failure and truthful metadata. Never update `published_at` when a refresh fails.

---

## 22. Scheduling: Databases Do Not Automatically Schedule Refreshes

Having a `REFRESH` command does not mean the DBMS runs it every 5 minutes automatically.

### PostgreSQL

Core PostgreSQL provides `REFRESH MATERIALIZED VIEW`, without built-in syntax like:

```sql
-- Not core PostgreSQL syntax:
-- CREATE MATERIALIZED VIEW ... REFRESH EVERY 5 MINUTES;
```

Scheduling is typically handled by:

- External schedulers (cron, Airflow, Dagster, orchestration services).
- A PostgreSQL scheduling extension like `pg_cron` where supported.
- An application background worker/job.

The scheduler must govern **cadence**, **overlap prevention**, **retries**, **timeouts**, **alerts**, and **publication milestones**.

### Preventing two jobs from refreshing simultaneously

If scheduled every 5 minutes while a refresh takes 8 minutes, the next tick must not launch a second competing refresh.

Strategies:

- Allow only one running instance per materialized view.
- Skip new triggers while a run is active, and flag elevated lag.
- Use a bounded queue rather than an unbounded backlog.
- Use job leases or advisory locks to guard against duplicate schedulers.
- Track queue wait times and refresh lag.

**A working schedule does not guarantee accurate data:** monitor both covered source state and publication timestamps.

---

## 23. Oracle Database: Materialized Views with Multiple Refresh Modes

Oracle Database supports materialized views with maintenance modes distinct from PostgreSQL.

Common concepts:

| Option | Meaning |
| --- | --- |
| `REFRESH COMPLETE` | Recomputes entire result set |
| `REFRESH FAST` | Incremental refresh **when definition and metadata qualify** |
| `REFRESH FORCE` | Attempts `FAST` when eligible, otherwise falls back to `COMPLETE` |
| `ON DEMAND` | Refreshes on explicit call or external schedule |
| `ON COMMIT` | Refreshes upon source transaction commit in supported cases |
| Materialized view log | Captures source change info required by certain `FAST` refreshes |

### Oracle example: creating an on-demand materialized view

```sql
-- Oracle Database: conceptual example assuming orders table exists.
CREATE MATERIALIZED VIEW mv_daily_sales
BUILD IMMEDIATE
REFRESH COMPLETE ON DEMAND
AS
SELECT
    region,
    order_day,
    COUNT(*) AS paid_orders,
    SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY region, order_day;
```

Refresh using Oracle's package:

```sql
-- Oracle Database
BEGIN
    DBMS_MVIEW.REFRESH(
        list   => 'MV_DAILY_SALES',
        method => 'C'
    );
END;
/
```

`method => 'C'` requests a complete refresh per Oracle parameters.

### FAST refresh has strict prerequisites, not an arbitrary toggle

`REFRESH FAST` requires eligible query shapes and source logs—typically a materialized view log recording appropriate columns on base tables, alongside rules on aggregates, joins, functions, and metadata.

Log example, **purely conceptual**:

```sql
-- Oracle: illustrative structure; actual FAST requirements
-- depend on MV type, keys, and query shape.
CREATE MATERIALIZED VIEW LOG ON orders
WITH ROWID, SEQUENCE (region, order_day, amount, status)
INCLUDING NEW VALUES;
```

Creating a log like this **does not guarantee** every materialized view on `orders` is eligible for `FAST` refresh. Check specific prerequisites, eligibility analyzers, and Oracle version docs.

### ON COMMIT trades freshness for write overhead

An eligible `REFRESH ... ON COMMIT` materialized view updates when source-modifying transactions commit. This shrinks lag between committed source data and materialized data, while adding **overhead to write transactions**—and not all MV queries support `ON COMMIT`.

**Do not treat `ON COMMIT` as a background scheduler decoupled from writes:** latency and lock contention move directly into application commit time.

### Query rewrite and stale data

Oracle supports query rewrite so the optimizer can substitute materialized views automatically when safe. Whether stale views may be used depends on configuration and freshness/rewrite settings.

Manage **freshness and staleness tolerance** explicitly whenever query rewrite is enabled, rather than judging solely from user SQL.

---

## 24. SQL Server: Indexed Views Instead of PostgreSQL Manual REFRESH

SQL Server provides **indexed views**: a view meeting strict criteria with a **unique clustered index** that materializes and maintains results.

This is **not** the same workflow as PostgreSQL `REFRESH MATERIALIZED VIEW`.

### Conceptual SQL Server example

Assuming `dbo.Sales` has matching `customer_id` and `amount` columns:

```sql
-- SQL Server: syntax example; requires strict compliance
-- with schema, data types, SET options, and determinism rules.
CREATE VIEW dbo.v_SalesTotals
WITH SCHEMABINDING
AS
SELECT
    customer_id,
    COUNT_BIG(*) AS sale_count,
    SUM(amount) AS total_amount
FROM dbo.Sales
GROUP BY customer_id;
GO

CREATE UNIQUE CLUSTERED INDEX IX_v_SalesTotals
ON dbo.v_SalesTotals (customer_id);
GO
```

Key requirements:

- `SCHEMABINDING` binds the view to underlying object schemas per SQL Server rules.
- Tables must use two-part names like `dbo.Sales`.
- Views with `GROUP BY` typically require `COUNT_BIG(*)` per indexed-view rules.
- The unique clustered index needs a unique key on view rows.
- Strict limits apply to functions, determinism, operators, expressions, and required `SET` options.

### Automatic maintenance on source writes

Once an indexed view is properly built, base-table writes trigger index/view maintenance automatically under SQL Server's engine rules. You do not call a PostgreSQL-style `REFRESH MATERIALIZED VIEW` after every update.

**Cost does not disappear:** it shifts into base-table write overhead, index storage, and potential lock contention.

### Across SQL Server editions and configurations

Whether the optimizer automatically uses an indexed view or requires a hint like `NOEXPAND` depends on SQL Server version, edition, settings, and query shape. Never assume indexing a view guarantees every query uses it.

**Choose indexed views based on write workload, read latency, and schema constraints**, not as a word-for-word translation of PostgreSQL `REFRESH`.

---

## 25. MySQL: No Native PostgreSQL-Style Materialized View

In standard MySQL, `CREATE VIEW` defines a query without creating a materialized result table with a `REFRESH MATERIALIZED VIEW` command like PostgreSQL.

Common ways to precompute results in MySQL include:

1. **Summary tables** refreshed by scheduled jobs.
2. **Snapshot tables** rebuilt and published by version.
3. **Triggers** updating summary tables on base DML where suitable.
4. **ETL/CDC pipelines** with checkpoints and upserts.
5. Application caches, reporting services, or external analytics stores.

### MySQL summary table pattern

```sql
-- MySQL: self-managed materialized target table example
CREATE TABLE daily_sales_summary (
    region       VARCHAR(60) NOT NULL,
    business_day DATE NOT NULL,
    paid_orders  BIGINT NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL,
    PRIMARY KEY (region, business_day)
);
```

Once a pipeline computes **one row per key**, upsert it:

```sql
-- MySQL 8.0.19+ (VALUES row alias pattern).
INSERT INTO daily_sales_summary (
    region, business_day, paid_orders, total_amount
)
VALUES (
    'North', '2026-08-01', 3, 175.00
) AS incoming
ON DUPLICATE KEY UPDATE
    paid_orders  = incoming.paid_orders,
    total_amount = incoming.total_amount;
```

This **replaces the group's aggregate values** with recomputed values, rather than adding 175 onto old totals. Incremental deltas require different assignments and retry/dedup guards.

### Scheduling in MySQL

MySQL provides the **Event Scheduler** in supported configurations, or apps can use external schedulers.

An event job can run refresh logic on a fixed schedule, provided you verify privileges, scheduler status, transactions, runtime, and overlap guards. Never assume creating an event gives you exactly-once semantics, atomic publishing, and full monitoring.

### Are triggers always suitable?

Triggers can update totals on each `INSERT`/`UPDATE`/`DELETE`, minimizing post-commit lag. However:

- Write overhead increases.
- Must handle amount, status, and date/region changes cleanly.
- Not all aggregate queries are easily maintained via deltas.
- Trigger errors can fail business transactions.
- High write concurrency causes contention on hot summary rows.

Reserve triggers for simple aggregations with compatible write patterns, rather than defaulting to them for every complex report.

---

## 26. SQLite: Ordinary Views and Self-Managed Snapshot Tables

SQLite supports `CREATE VIEW`, without core PostgreSQL-style `CREATE MATERIALIZED VIEW`/`REFRESH MATERIALIZED VIEW` syntax.

A SQLite application can store a summary table:

```sql
-- SQLite: self-managed summary table
CREATE TABLE daily_sales_summary (
    region       TEXT NOT NULL,
    business_day TEXT NOT NULL,
    paid_orders  INTEGER NOT NULL,
    total_amount NUMERIC NOT NULL,
    PRIMARY KEY (region, business_day)
);
```

This table is updated via application SQL or triggers. Using `CREATE TABLE ... AS SELECT ...` produces **a one-time copy at creation time**; it does not re-run when sources change.

Because SQLite commonly runs embedded inside local apps, refresh scheduling is typically managed by **the host application** rather than a persistent database server scheduler.

### Transactions and concurrency

SQLite has its own locking, journal modes, and WAL behavior. Heavy snapshot rebuilds can affect writers/readers depending on mode; never port PostgreSQL `REFRESH CONCURRENTLY` assumptions to SQLite.

With multiple connections and WAL mode, test snapshot behavior and `SQLITE_BUSY`/`SQLITE_BUSY_SNAPSHOT` under concurrent writes.

---

## 27. Analytical Data Platforms: Managed Automatic Refreshes

Analytical platforms such as **BigQuery** and several cloud data warehouses provide materialization mechanisms distinct from traditional OLTP engines. BigQuery, for example, offers **materialized views** managed and refreshed by the platform under product-specific rules, with limits on supported query shapes and how fresh vs. materialized data is combined.

Key cautions when switching platforms:

- Never assume PostgreSQL's `REFRESH MATERIALIZED VIEW CONCURRENTLY` exists in BigQuery.
- Never assume every join/aggregate expression qualifies for a materialized view.
- Caching, query optimization, max-staleness settings, and maintenance schedules affect what data is actually read.
- Pricing, bytes scanned, refresh compute, and quotas heavily shape design.

**Identical feature names do not guarantee identical refresh mechanics.** Check documentation for your exact service and edition when defining freshness SLOs.

## 28. Comparison Table Across DBMSs

| DBMS | Common stored-result object | Refreshing data | Lag / prerequisite notes |
| --- | --- | --- | --- |
| **PostgreSQL** | `MATERIALIZED VIEW` or summary table | `REFRESH MATERIALIZED VIEW` via job; `CONCURRENTLY` if indexed & populated | Core has no auto-schedule or general built-in incremental `FAST` refresh |
| **Oracle Database** | Materialized view | `COMPLETE`, `FAST`, `FORCE`; `ON DEMAND`/`ON COMMIT` per eligibility | `FAST` usually needs MV logs; `ON COMMIT` adds write overhead |
| **SQL Server** | Indexed view or summary table | Indexed views auto-maintain on source writes; summary tables need pipelines | Requires `SCHEMABINDING`, unique clustered index, `SET` options, and strict query rules |
| **MySQL/InnoDB** | Summary/snapshot table or ordinary view | Jobs/triggers/CDC/Event Scheduler by design | No PostgreSQL-style `REFRESH MATERIALIZED VIEW`; manage transactions and locks |
| **SQLite** | Snapshot/aggregate table or ordinary view | App code/triggers/manual SQL | WAL/locking differs from server DBs; no native PostgreSQL-style MV |
| **BigQuery** | Cloud-managed materialized view | Platform-managed maintenance/refresh per rules | Billing, query shapes, and freshness controls differ from OLTP DBMSs |

This table shows **common patterns**, not an exhaustive feature matrix across all versions.

---

## 29. Indexes on Source Data and Materialized Data

A materialized view or summary table needs optimization on **both sides**.

### Reading/aggregating sources

For:

```sql
SELECT region, business_day, SUM(amount)
FROM orders
WHERE status='PAID'
GROUP BY region, business_day;
```

whether an index helps depends on table size, selectivity, date range, and planner choice. If a full refresh reads most of the table, a sequential scan plus aggregation often beats row-by-row index lookups.

### Reading materialized results

Dashboards commonly filter by region and date range:

```sql
SELECT *
FROM lab_daily_sales_mv_318
WHERE region = 'North'
  AND business_day BETWEEN DATE '2026-08-01'
                       AND DATE '2026-08-31';
```

An index on `(region, business_day)` accelerates that pattern and satisfies PostgreSQL's `CONCURRENTLY` prerequisite in our example.

### Cost of indexes

Every index on materialized results adds disk usage, index build time during refresh/writes, and maintenance overhead. Too many indexes slow refreshes down.

**Note:** the `UNIQUE` index required for `REFRESH CONCURRENTLY` plays a **mandatory correctness role**, not just an optional speedup.

---

## 30. Schema Changes and Aggregation Formula Changes

Reports do not go stale only because source data changes. They also go stale when **calculation definitions change**.

Suppose revenue previously counted only `PAID`, and business adds status `SETTLED`. If the materialized view still says:

```sql
WHERE status = 'PAID'
```

refreshing a hundred times will **never include `SETTLED`**. The problem is not refresh cadence—it is an **outdated query definition**.

### Managing logic versions

Track:

- Version of the aggregation query.
- Source/target schema versions.
- Publication date of the new definition.
- Historical periods needing rebuilds.
- Reconciliation diffs between old and new versions.
- Retention/retirement policy for old materialized data.

In PostgreSQL, altering a materialized view's definition is not always an in-place text edit like an ordinary view; it often requires creating a new object, rebuilding indexes, migrating dependencies, and cutting callers over.

Never carelessly **`DROP` and recreate a production materialized view** when dashboards, permissions, and object dependencies point to it.

### Backfills

If a revenue formula changes retroactively from last month, refreshing only "the last 7 days" is insufficient. You must **backfill** affected historical partitions or perform a full rebuild per data contract.

---

## 31. Data Retention and Partitioned Tables

A multi-year base table may be partitioned by month, while a reporting snapshot sometimes keeps only the last 12 months.

Options:

- **Full refresh across the entire reporting window** if data volume permits.
- **Partition-level refresh** when summary tables are actively managed and architecture supports it.
- **Freezing closed periods** and refreshing only active windows, while handling retroactive adjustments explicitly.
- Saving **versioned snapshots** for periods requiring exact reproducibility.

### Watch source retention

If base tables purge old transactions under a retention policy, a full refresh of a materialized view **destroys historical totals** unless preserved elsewhere or backed by historical storage.

Conversely, if a materialized table retains history longer than base tables, check whether security and data-deletion policies govern it too.

Never treat materialization as "permanent archival storage" if data-governance policies forbid retaining it.

---

## 32. Authorization and Security of Materialized Data

Pre-stored results can alter data-access boundaries:

- Ordinary views rely on DBMS view permissions, ownership, and RLS rules.
- A materialized view is a **separate stored-result object** with its own owner, read grants, and indexes.
- Summary tables can contain sensitive aggregates derived from base tables; aggregation does not automatically anonymize data.
- Refresh privileges normally require sufficient access to read sources and write targets under DBMS rules.

### A common risk

Someone forbidden from reading detailed transaction tables gets `SELECT` on a company-wide materialized summary view. That may be intentional for public totals, or it may leak other tenants' data if isolation was overlooked.

For multi-tenant data:

- Include `tenant_id` in the summary table's grain.
- Audit filter predicates and access grants on materialized objects.
- Never assume base-table RLS automatically enforces identically across downstream materialized copies.
- Restrict privileges of refresh jobs and temporary snapshots.

**Materialized data is still real data requiring protection**, never a "harmless cache."

---

## 33. Running Refreshes Concurrently with Source Writes

An important scenario:

```text
10:00:00 Refresh starts and pins source snapshot
10:00:05 Writer INSERTs new order, uncommitted
10:00:10 Writer COMMITs
10:00:30 Refresh finishes and publishes
```

If the refresh evaluated the 10:00:00 snapshot, the order committed at 10:00:10 is **absent** from the version published at 10:00:30. This is completely expected under snapshot semantics.

### A newly published snapshot does not contain commits made right before publication

Saying:

> "This report was refreshed at 10:00:30"

can mislead users into assuming it includes **every transaction committed before 10:00:30**, when the source snapshot actually ended at **10:00:00**.

Better metadata:

```text
refresh_started_at = 10:00:00
source_snapshot_as_of ≈ 10:00:00
published_at = 10:00:30
```

For CDC pipelines, record exact log/offset watermarks to know precisely which changes are covered. For snapshot-based full refreshes, understand actual snapshot semantics rather than labeling an arbitrary timestamp as `"source cutoff."`

### What about readers already reading the old version?

Database mechanics govern reader snapshots and refresh/write interaction:

- Standard PostgreSQL `REFRESH` can block readers.
- `REFRESH ... CONCURRENTLY` lets readers keep querying during refresh.
- Readers inside snapshot transactions continue seeing a consistent snapshot.
- Intermediate-table `snapshot_id` pointers let apps **actively pin one version** across multiple queries.

"Zero-downtime dashboard during refresh" must be engineered and measured, not assumed from object names.

---

## 34. Test Scenarios for Refresh Workflows

After building a refresh pipeline, verify these scenarios in a test environment:

| Scenario | What to observe |
| --- | --- |
| Insert a new qualifying row | Result changes only per the designed refresh mechanism |
| Insert a non-qualifying row | Summary buckets do not change unexpectedly |
| Edit amount on an already-counted row | Total shifts by the delta, not double-counting the new amount |
| Transition `PAID` → `CANCELLED` | Contribution is subtracted if business rules exclude cancelled orders |
| Delete a source row | Old summary disappears or adjusts accurately |
| Late-arriving data | Past date buckets update within policy |
| Mid-run job failure | Live served data never turns partial/incomplete |
| Concurrent/overlapping job runs | No backward version publish or corrupted checkpoints |
| Zero new source events | Lag alerts do not false-fire solely on old event times |
| New category/region | New summary row appears with proper indexes and grants |
| Formula change | Affected partitions/history rebuild properly |
| Readers active during refresh | Blocking, snapshots, and lag behave as designed |

This table outlines **business test scenarios**. This lesson provides concepts and examples, not a requirement to run live QA on a production system.

---

## 35. Common Mistakes

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| Newly created order missing from dashboard | Materialized view not yet refreshed | Define SLOs, refresh schedules, and display `as_of` |
| Ordinary view blamed as "stale cache" | Confusing views with materialized views | Check whether the object stores results; check replicas/caches |
| Refresh job succeeded yet numbers stay stale | Lagging read replica, bad checkpoint, or wrong query | Monitor `source_watermark` and reconcile against source |
| Report turns empty when refresh fails | Committed `DELETE` followed by failed `INSERT` | Wrap in one transaction or use versioned snapshot pointers |
| PostgreSQL `CONCURRENTLY` errors | Missing qualifying `UNIQUE` index or unpopulated MV | Create full-row simple-column unique index; populate first |
| `CONCURRENTLY` still consumes heavy resources | It is not automatic incremental `FAST` refresh | Benchmark and consider a delta pipeline if needed |
| Refreshes grow slower over time | Full scans grow with source or index/IO/lock contention | Analyze plans and bound data scope |
| Two refreshes contend on locks | Scheduler allowed overlapping runs | Enforce single-flight, bounded queues/retries |
| Summary table double-counts sales | Retries re-applied the same delta twice | Deduplicate events and update checkpoints atomically |
| Editing order 100 → 130 increases summary by 130 | Treated new total as a new delta | Apply +30 delta or recompute the bucket |
| Deleted source row leaves stale summary bucket | Pipeline only upserts, ignores `DELETE` | Handle CDC tombstones or replace whole buckets |
| Late order missing from past date | Job refreshes only today | Add lookback/backfill/CDC per contract |
| `MAX(updated_at)` misses late commits | Timestamps do not match commit order | Use CDC commit offsets or overlap/reconciliation |
| Refresh timestamp is fresh while source lags | `published_at` confused with `source_watermark` | Track and display both |
| Closed periods change unexpectedly | Unclear restatement policy | Version snapshots and govern adjustments |
| MySQL rejects `REFRESH MATERIALIZED VIEW` | No PostgreSQL-style command in MySQL | Build summary tables with managed jobs |
| SQL Server fails to index a view | Missing `SCHEMABINDING`/`COUNT_BIG`/`SET` options or ineligible query | Follow SQL Server indexed-view rules strictly |
| Oracle `FAST` refresh fails | Missing MV logs or ineligible query | Check eligibility; use `COMPLETE` where appropriate |
| Reader sees another tenant's data | Materialization lacked isolation/grants | Include tenant in grain and enforce grants |
| Fast reads on MV, very slow writes | Maintenance shifted cost to refresh/index/commit | Measure combined read + write cost |

## 36. Practice Exercises

Exercises 1 through 12 use PostgreSQL with `lab_orders_318`, `lab_daily_sales_view_318`, and `lab_daily_sales_mv_318` from the hands-on lab. Remaining exercises are DBMS design questions.

### Exercise 1. Classifying objects

One object stores only a query definition and evaluates against base tables on read. Another stores aggregated rows and updates only after a refresh job. Name both types and describe their effect on fresh data.

### Exercise 2. Comparing ordinary views vs. materialized views

Initially `North / 2026-08-01` has 2 `PAID` orders totaling 150. Insert a new `PAID` order of 25 on the same date. Before refreshing, what do `SELECT` queries return on the ordinary view and the materialized view?

### Exercise 3. Full refresh

Write the PostgreSQL statement to refresh the materialized view and a `SELECT` checking `North / 2026-08-01`.

### Exercise 4. Concurrent refresh

Write the `UNIQUE` index required for `REFRESH MATERIALIZED VIEW CONCURRENTLY` on a materialized view with columns `region, business_day, paid_orders, total_amount` where each `(region, business_day)` pair is unique. Why doesn't an index with `WHERE region = 'North'` qualify?

### Exercise 5. WITH NO DATA

If an MV is created with `WITH NO DATA`, can you immediately run `REFRESH ... CONCURRENTLY`? What must happen first?

### Exercise 6. DRAFT becomes PAID

Order 5 is `South / 2026-08-02 / 30` in `DRAFT`. After `UPDATE` sets `status = 'PAID'` and a full refresh runs, how must the MV output change?

### Exercise 7. Deleting a paid order

If the sole `PAID` order for `South / 2026-08-01` is deleted, should a full refresh keep the old summary row for that date? Why or why not?

### Exercise 8. Calculating scheduled latency

A refresh job starts every 5 minutes, each run takes 2 minutes, and the snapshot is pinned at job start. An order commits right after the first run's snapshot. Assuming no source lag or errors, roughly how long until it is published?

### Exercise 9. Refresh metadata

A pipeline reports `last_successful_refresh_at = 10:30` while `source_watermark` is only at `10:05` because it read from a lagging replica. Can the dashboard be claimed fresh up to 10:30? Which metadata should you display?

### Exercise 10. Full-refresh intermediate table

Write a PostgreSQL transaction using `DELETE` then `INSERT ... SELECT ... GROUP BY` to rebuild `lab_daily_sales_table_318`. Why must both statements commit together?

### Exercise 11. Snapshot versioning

Suppose active snapshot is 41. A job finished building snapshot 42 in `lab_report_rows_318`. Write the upsert flipping `lab_report_active_318` to 42 and explain why this beats deleting the live table.

### Exercise 12. Incremental revenue adjustments

A transaction contributed 100 to totals and is later updated to 130. Without a full refresh, how should totals be adjusted? What if the transaction is cancelled completely?

### Exercise 13. Watermark skipping late commits

Transaction A gets event ID 5001 without committing yet; B gets ID 5002 and commits first; the pipeline saves checkpoint 5002; then A commits. Why does polling `WHERE id > 5002` lose data?

### Exercise 14. Multiple UNIQUE keys in pipelines

A summary table tracks `(tenant_id, region, day)` yet someone creates `UNIQUE(region, day)`. What happens when two tenants operate in the same region and day?

### Exercise 15. Comparing PostgreSQL and Oracle

Contrast PostgreSQL `REFRESH MATERIALIZED VIEW` with Oracle `REFRESH FAST / COMPLETE / ON COMMIT`. Why can't you just add a `FAST` keyword in PostgreSQL expecting built-in incremental maintenance?

### Exercise 16. SQL Server indexed views

List at least three requirements/traits of SQL Server indexed views and explain why they differ from running a cron `REFRESH` every 5 minutes.

### Exercise 17. MySQL and SQLite

When a DBMS lacks PostgreSQL-style native materialized views, propose a way to pre-store daily revenue totals. What triggers the refresh? How do you avoid exposing an empty table if the job fails?

### Exercise 18. Late-arriving data

An August 1 order commits or arrives on August 15. The pipeline processes only the last 7 days. What happens? Propose two ways to mitigate the risk.

### Exercise 19. Monitoring

Pick at least four metrics to diagnose dashboard data lag: one for job scheduling, one for source progress, one for published state, and one for reconciliation quality.

### Exercise 20. SLO design

A dashboard requires p95 source-to-visible latency under 3 minutes. Current refresh runs every 5 minutes, takes 2 minutes, and pins its snapshot at start. Can you commit to that SLO on this schedule alone? Propose improvements.

---

## 37. Solution Hints

### Exercise 1

The object storing only the query is an **ordinary view**; on read, it evaluates against live source data per snapshot. The object storing result rows is a **materialized view** or snapshot table; data can be stale until maintained/refreshed.

### Exercise 2

Before refresh: ordinary view returns **3 orders / 175**, materialized view still returns **2 orders / 150**. Long-running reader snapshots or lagging replicas could alter exact behavior; this assumes a fresh `SELECT` on the same PostgreSQL database after commit.

### Exercise 3

```sql
REFRESH MATERIALIZED VIEW lab_daily_sales_mv_318;

SELECT region, business_day, paid_orders, total_amount
FROM lab_daily_sales_mv_318
WHERE region = 'North'
  AND business_day = DATE '2026-08-01';
```

After refresh, paid orders is 3 and total is 175 assuming source state right after inserting order 6.

### Exercise 4

```sql
CREATE UNIQUE INDEX lab_daily_sales_mv_318_uq
ON lab_daily_sales_mv_318 (region, business_day);

REFRESH MATERIALIZED VIEW CONCURRENTLY lab_daily_sales_mv_318;
```

A partial index covering only North rows does not cover **all rows** of the MV; PostgreSQL cannot use it to satisfy `CONCURRENTLY`.

### Exercise 5

No. An MV created `WITH NO DATA` is unpopulated, so it must first be populated using a **non-concurrent** refresh:

```sql
REFRESH MATERIALIZED VIEW lab_empty_mv_318 WITH DATA;
```

Only once populated and equipped with a valid `UNIQUE` index does the MV qualify for `CONCURRENTLY`.

### Exercise 6

Once order 5 becomes `PAID` and refresh runs, the MV gains **a new row `South / 2026-08-02 / 1 order / 30`**, assuming no other `PAID` orders existed in that bucket.

### Exercise 7

No. A full refresh must reflect the current source query. If zero qualifying rows remain in `South / 2026-08-01`, that group must disappear from the summary.

### Exercise 8

Roughly **7 minutes**: an event that just missed the first snapshot waits about 5 minutes for the next snapshot, plus about 2 minutes until publication. This is an approximation excluding scheduler lag, source lag, job overlap, or failures.

### Exercise 9

You cannot claim data is fresh up to 10:30. Display at least **`published_at` and `source_watermark`**, along with job status and replica/CDC lag.

### Exercise 10

```sql
BEGIN;

DELETE FROM lab_daily_sales_table_318;

INSERT INTO lab_daily_sales_table_318 (
    region, business_day, paid_orders, total_amount
)
SELECT
    region,
    (paid_at AT TIME ZONE 'UTC')::DATE,
    COUNT(*),
    SUM(amount)
FROM lab_orders_318
WHERE status = 'PAID'
GROUP BY region, (paid_at AT TIME ZONE 'UTC')::DATE;

COMMIT;
```

Keeping both inside one transaction ensures readers never observe a committed empty or half-populated table.

### Exercise 11

```sql
BEGIN;

INSERT INTO lab_report_active_318 (
    report_name, active_snapshot_id, published_at
)
VALUES ('daily_sales', 42, CURRENT_TIMESTAMP)
ON CONFLICT (report_name) DO UPDATE
SET active_snapshot_id = EXCLUDED.active_snapshot_id,
    published_at = EXCLUDED.published_at;

COMMIT;
```

Snapshot 41 remains intact as long as readers need it. The job builds 42 without deleting or overwriting live snapshot 41; publishing is simply flipping the pointer once 42 is complete.

### Exercise 12

Updating 100 → 130 requires a **+30** adjustment if 100 was already counted. On cancellation, **subtract the currently counted contribution** or recompute the bucket. If the order changes date or region, update both old and new buckets.

### Exercise 13

Sequence IDs **do not guarantee commit order**. 5002 can become visible before 5001; checkpointing 5002 and polling `id > 5002` misses 5001 forever even after A commits. Use commit-ordered cursors or gap-safe designs.

### Exercise 14

`UNIQUE(region, day)` merges/collides tenants sharing the same region and day, rejecting valid rows or overwriting another tenant's totals. The key must include `tenant_id` when data is tenant-scoped.

### Exercise 15

Core PostgreSQL evaluates `REFRESH MATERIALIZED VIEW` by re-running the defining query, offering `CONCURRENTLY` when indexed and populated, without general automatic incremental `FAST` refresh. Oracle offers `FAST`, `COMPLETE`, `FORCE`, `ON DEMAND`, and `ON COMMIT` with strict eligibility, MV logs, and write-overhead rules. Syntax and mechanics are not equivalent.

### Exercise 16

SQL Server indexed views require `SCHEMABINDING`, a **unique clustered index**, deterministic expressions/compliant syntax, and strict `SET` options; grouped views require `COUNT_BIG(*)`. Results are maintained synchronously during base-table writes rather than via periodic cron refreshes.

### Exercise 17

Create a summary table keyed by `(region, day)` with a primary/unique key, updated by an app/scheduler job or triggers. For safe full refreshes, wrap rebuilds in a transaction or use `snapshot_id` + pointer flipping rather than committing a blank table before new rows are ready.

### Exercise 18

A 7-day lookback misses the August 1 change arriving on August 15. Mitigate using **commit-based CDC** to identify affected historical partitions to recompute and/or **periodic backfills / full reconciliations**, while defining late-arrival limits in the source contract.

### Exercise 19

Example metrics across the four groups:

- `now - last_successful_refresh_at` or job runtime.
- CDC offset backlog or age of the oldest unprocessed event.
- `source_watermark` and `published_at` of the active snapshot.
- `SUM(amount)`/`COUNT(*)` discrepancy between source and summary across check buckets.

### Exercise 20

You cannot commit to p95 under 3 minutes with a 5-minute interval + 2-minute runtime: any event right after a snapshot waits nearly 7 minutes. Shorten the interval and refresh runtime, switch to incremental/CDC updates, or use an ordinary view / direct source query for metrics needing tight freshness. Measure **actual source-to-visible latency**, not merely job success rates.

---

## 38. Cleaning Up Practice Objects

Drop **only objects created by this lesson** inside your dedicated test database/schema when no other sessions are using them.

```sql
-- PostgreSQL: drop in reverse dependency order for the lab.
DROP MATERIALIZED VIEW IF EXISTS lab_daily_sales_mv_318;
DROP MATERIALIZED VIEW IF EXISTS lab_empty_mv_318;
DROP VIEW IF EXISTS lab_daily_sales_view_318;

DROP TABLE IF EXISTS lab_report_active_318;
DROP TABLE IF EXISTS lab_report_rows_318;
DROP TABLE IF EXISTS lab_refresh_runs_318;
DROP TABLE IF EXISTS lab_daily_sales_table_318;
DROP TABLE IF EXISTS lab_orders_318;
```

Never use `CASCADE` carelessly on shared schemas—it can wipe out unexpected dependent objects.

## 39. Summary

**Data refreshing** is more than re-running a query; it is an end-to-end process governing **which source state is covered**, **computing results**, **atomically publishing complete versions**, and **measuring time until readers see updates**.

Key principles:

1. **Ordinary views** execute queries against sources on read, storing no separate materialized result needing refresh.
2. **Materialized views** store results; in PostgreSQL they require `REFRESH MATERIALIZED VIEW`, and `CONCURRENTLY` works only with qualifying unique indexes and populated state.
3. **Intermediate tables** work well as snapshots or summaries, provided you design updates, transactions, versioning, and schedules explicitly.
4. **Freshness is not job completion time.** Separate source commit, source watermark, snapshot time, and published time.
5. **Full refreshes** are easy to reconcile but compute-heavy; **incremental refreshes** save work on small deltas yet must handle retries, `UPDATE`, `DELETE`, late data, checkpoints, and formula changes.
6. **Never publish half-finished outputs.** Use transactions or versioned snapshot pointers so live readers keep complete data when jobs fail.
7. **Never force one syntax across all DBMSs.** Oracle provides `FAST`/`COMPLETE`/`ON COMMIT` when eligible, SQL Server maintains indexed views on writes, and MySQL/SQLite rely on self-managed summary tables.
8. **Set SLOs and measure real end-to-end lag.** Combine source progress, publication status, refresh runtime, and data-quality reconciliation.

Understanding how **views, materialized data, refresh strategies, source watermarks, and lag tolerances** fit together lets you pick the right SQL architecture for each DBMS's scale, cost, and freshness needs without silently sacrificing report accuracy.
