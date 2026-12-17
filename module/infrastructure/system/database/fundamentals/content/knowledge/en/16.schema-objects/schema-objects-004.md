# Materialized Views and Data Refresh Requirements

> **Chapter:** Schema Objects  
> **Module:** DATABASE_FUNDAMENTALS

A sales platform has millions of orders and needs to open a **daily revenue by customer** report many times per minute. If opening the screen joins `orders` with `customers`, filters paid orders, and computes `SUM` every single time, the database can end up repeating quite expensive work. One option is a **materialized view**: pre-storing the *result of a query* as an object with physical data so reporting queries read the already-computed result.

However, an important question arises: **If an order is paid after the materialized view is created, does the report update automatically?** With **PostgreSQL's built-in materialized views**, the answer is **no**. You must **refresh** it to bring source changes into the stored result. Therefore, designing a materialized view is not just writing `CREATE MATERIALIZED VIEW`; it also requires defining **target freshness, refresh schedule, permissions, locking, cost, and error handling**.

This lesson belongs to the `DATABASE_FUNDAMENTALS` module, connecting to relational modeling, schemas, SQL, keys and constraints, normalization/denormalization, transactions, concurrency, indexing, and data warehouse organization.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **ordinary view**, a **materialized view**, a **source data table**, and an **application-managed summary table**.
2. Explain the meaning of `CREATE MATERIALIZED VIEW ... WITH DATA` and `WITH NO DATA`.
3. Create, query, and refresh materialized views in PostgreSQL using `REFRESH MATERIALIZED VIEW`.
4. State the requirements and trade-offs of `REFRESH MATERIALIZED VIEW CONCURRENTLY`.
5. Define **data freshness**, refresh schedules, staleness tolerance criteria, and monitoring methods.
6. Analyze the impact of refreshes on consistency, concurrency, indexes, storage, and source load.
7. Know when to choose a materialized view versus direct queries, ordinary views, caches, or other derived data models.
8. Recognize feature differences between PostgreSQL and other database management systems.

## 1. What Is a Materialized View?

A **materialized view (MV)** is a schema object that stores **the result of a query** at the time it is populated or refreshed. This object can be read with `SELECT`, similar to a table or view, but its data is **derived** from source tables or objects according to its defining query.

For example, the query:

```sql
SELECT
    order_date,
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(total_vnd) AS total_vnd
FROM orders
WHERE status = 'PAID'
GROUP BY order_date, customer_id;
```

can be used to define a revenue materialized view. Instead of computing from raw orders every time a report opens, the application reads the pre-populated summary rows.

### 1.1. How it differs from an ordinary view

An **ordinary view** stores a *query definition*. When read, the DBMS uses that definition to retrieve matching data per the execution context and plan. In PostgreSQL, an ordinary view **does not pre-store result rows** like a materialized view.

A **materialized view** stores *both the definition and the materialized query result*. It can have its own indexes; in exchange, its results **do not automatically keep up with source changes** unless refreshed.

| Criterion | Source table | Ordinary VIEW | PostgreSQL MATERIALIZED VIEW |
|---|---|---|---|
| Data stored in object | Original business data | Does not store the view's result set | **Yes**, the query result at load/refresh time |
| Read queries | Reads actual data | Evaluates per definition and visible data | Reads stored results |
| Source changes | Source table changes via DML | Subsequent reads can reflect committed changes | **Retains old results** until refreshed |
| Dedicated indexes on object | Yes | No physical indexes specific to an ordinary view | **Can be created** |
| Maintenance work | Writes and enforcing business constraints | Managing query/dependencies | **Scheduling refreshes, monitoring lag, managing indexes/storage** |
| Reading latest data | Per transaction snapshot and isolation level | Per transaction snapshot and source data | Fresh only up to **the last completed refresh** |

Read latency of a materialized view *can* be lower than the original query, but it is **not guaranteed**. If the source query is simple, data volume is small, or indexes are already optimal, creating an MV may yield less benefit than the cost of refreshing it.

### 1.2. Data flow diagram

```mermaid
flowchart LR
    A["customers\nsource table"] --> Q["JOIN / GROUP BY query"]
    B["orders\nsource table"] --> Q
    Q -->|"CREATE WITH DATA\nor REFRESH"| M["Materialized view\nstored results"]
    M --> R["Reports / API\nSELECT"]
    B -.->|"New UPDATE/INSERT\ndoes not auto-update MV"| M
```

The dashed line emphasizes the key point: **writes to source tables do not automatically update a PostgreSQL MV**.

### 1.3. Is an MV a new operational table?

Usually, **no**. In the example, `orders` is the source of truth for orders, while the MV is only a way to **organize precomputed read results**. If a total in the MV is wrong, you should not fix it directly with `UPDATE` as if it were an operational table; inspect the source data and formula, then refresh the result.

In PostgreSQL, a materialized view **is not a standard DML write target** like a table. It is populated via `CREATE ... WITH DATA` or `REFRESH`, not treated as a place for manual row-by-row updates.

## 2. Scenarios Well-Suited for Materialized Views

Common scenarios where MVs are considered:

- Dashboards computing **daily revenue**, order counts, customer counts, or completion rates from millions of records.
- Periodic reports with multiple stable `JOIN` and `GROUP BY` clauses.
- Analytical queries whose definitions rarely change yet are read repeatedly and frequently.
- Applications that can tolerate data lagging behind source tables, e.g., by a few minutes.
- Wanting to build indexes on **aggregated result sets** rather than re-running aggregations every time.

Conversely, some scenarios are **unsuitable**:

- Checking **current inventory before selling**, **account balances for payment approval**, or decisions requiring immediate fresh data.
- Source queries that are already fast and rarely invoked.
- Data changing continuously while the MV must reflect near-real-time state; refresh cost can outweigh benefits.
- Results nearly as large as the entire source table, saving little read work.
- No clear owner responsible for refresh scheduling, monitoring, failure recovery, or rebuilding.

**Principle:** MVs fit when **repeatedly reading an expensive result** and having a **clear data latency budget**.

## 3. Self-Contained PostgreSQL Example: Daily Revenue by Customer

For easy verification, we use a test database and create objects under the `mv_demo` schema. Do not run these statements in production if objects with the same names already exist. In this example, primary keys are supplied explicitly for predictable results; in practice, auto-generated keys can be used.

### 3.1. Schema and source data

```sql
CREATE SCHEMA mv_demo;

CREATE TABLE mv_demo.customers (
    customer_id BIGINT PRIMARY KEY,
    customer_code VARCHAR(24) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE mv_demo.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES mv_demo.customers(customer_id),
    order_date DATE NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELLED')),
    total_vnd NUMERIC(18,0) NOT NULL
        CHECK (total_vnd >= 0)
);

INSERT INTO mv_demo.customers
    (customer_id, customer_code, display_name)
VALUES
    (101, 'KH001', 'An'),
    (102, 'KH002', 'Bình');

INSERT INTO mv_demo.orders
    (order_id, customer_id, order_date, status, total_vnd)
VALUES
    (1001, 101, DATE '2026-12-01', 'PAID', 270000),
    (1002, 101, DATE '2026-12-01', 'DRAFT', 50000),
    (1003, 102, DATE '2026-12-01', 'PAID', 90000);
```

Initial data table:

| order_id | customer_id | order_date | status | total_vnd |
|---:|---:|---|---|---:|
| 1001 | 101 | 2026-12-01 | PAID | 270.000 |
| 1002 | 101 | 2026-12-01 | DRAFT | 50.000 |
| 1003 | 102 | 2026-12-01 | PAID | 90.000 |

Only `PAID` orders count toward revenue under **this example's convention**. In real systems, you must explicitly decide how to handle refunds, post-payment cancellations, taxes, discounts, currencies, and revenue recognition timing. An MV computes strictly according to the **written formula**, without inferring undefined financial rules.

### 3.2. Direct aggregation query

```sql
SELECT
    o.order_date AS sales_date,
    o.customer_id,
    c.display_name AS customer_name,
    COUNT(*) AS paid_order_count,
    SUM(o.total_vnd) AS total_vnd
FROM mv_demo.orders AS o
JOIN mv_demo.customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
GROUP BY o.order_date, o.customer_id, c.display_name
ORDER BY o.order_date, o.customer_id;
```

With the sample data, the result is:

| sales_date | customer_id | customer_name | paid_order_count | total_vnd |
|---|---:|---|---:|---:|
| 2026-12-01 | 101 | An | 1 | 270.000 |
| 2026-12-01 | 102 | Bình | 1 | 90.000 |

`customers` is joined to retrieve current names. `GROUP BY` produces one row per **(date, customer)** pair and its corresponding name.

### 3.3. Create the materialized view and populate immediately

```sql
CREATE MATERIALIZED VIEW mv_demo.mv_paid_sales_daily AS
SELECT
    o.order_date AS sales_date,
    o.customer_id,
    c.display_name AS customer_name_at_refresh,
    COUNT(*)::BIGINT AS paid_order_count,
    SUM(o.total_vnd) AS total_vnd
FROM mv_demo.orders AS o
JOIN mv_demo.customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
GROUP BY o.order_date, o.customer_id, c.display_name
WITH DATA;
```

Explanation:

- `CREATE MATERIALIZED VIEW` creates the MV object in the `mv_demo` schema.
- `AS SELECT ...` is the **defining source query**.
- `WITH DATA` instructs PostgreSQL to **execute the query and populate initial results**.
- `customer_name_at_refresh` represents the name at the **most recent load/refresh**, **not the name at the time of sale**.
- Each row in the MV corresponds to one `(sales_date, customer_id)` pair because each customer has one current name and each order belongs to one customer.

Now we can read the stored data:

```sql
SELECT
    sales_date,
    customer_id,
    customer_name_at_refresh,
    paid_order_count,
    total_vnd
FROM mv_demo.mv_paid_sales_daily
ORDER BY sales_date, customer_id;
```

The initial result still has **two rows**, matching the table in section 3.2. The MV stores only rows satisfying `status = 'PAID'`, excluding order `1002` which is still `DRAFT`.

### 3.4. Key difference: source data changes, MV does not yet change

Move order `1002` from `DRAFT` to `PAID` and rename the customer:

```sql
UPDATE mv_demo.orders
SET status = 'PAID'
WHERE order_id = 1002;

UPDATE mv_demo.customers
SET display_name = 'An Nguyễn'
WHERE customer_id = 101;
```

If we re-run the **source query** from section 3.2, customer 101's result has changed:

| sales_date | customer_id | customer_name | paid_order_count | total_vnd |
|---|---:|---|---:|---:|
| 2026-12-01 | 101 | An Nguyễn | 2 | 320.000 |
| 2026-12-01 | 102 | Bình | 1 | 90.000 |

Because order `1002` is worth 50,000 VND:

\[
270{,}000 + 50{,}000 = 320{,}000\ \text{VND}.
\]

However, **before refreshing the MV**, the query:

```sql
SELECT *
FROM mv_demo.mv_paid_sales_daily
ORDER BY sales_date, customer_id;
```

still sees customer 101 named **An**, `paid_order_count = 1`, and `total_vnd = 270000`. This is **expected behavior by PostgreSQL's materialized view design**, not a bug in `UPDATE`.

## 4. REFRESH MATERIALIZED VIEW: Bringing Source Changes into Stored Results

On PostgreSQL, to update MV contents according to its current defining query, use:

```sql
REFRESH MATERIALIZED VIEW mv_demo.mv_paid_sales_daily;
```

This command **re-runs the defining query** and replaces the stored MV contents with results matching the snapshot used for that refresh.

After the refresh completes:

```sql
SELECT
    customer_id,
    customer_name_at_refresh,
    paid_order_count,
    total_vnd
FROM mv_demo.mv_paid_sales_daily
WHERE sales_date = DATE '2026-12-01'
ORDER BY customer_id;
```

Result:

| customer_id | customer_name_at_refresh | paid_order_count | total_vnd |
|---:|---|---:|---:|
| 101 | An Nguyễn | 2 | 320.000 |
| 102 | Bình | 1 | 90.000 |

### 4.1. Refresh is not a single-row source patch

A built-in PostgreSQL `REFRESH` **recomputes the query result set**; it does not automatically update only “the order that just changed.” Do not assume from having indexes or a `WHERE` clause that PostgreSQL performs row-by-row incremental refreshes.

Some DBMSs or extensions support **incremental materialized view maintenance** under specific conditions; that **is not the default behavior** of `REFRESH MATERIALIZED VIEW` in PostgreSQL.

### 4.2. Whose job is it to refresh?

Refreshes can be orchestrated by:

- **Fixed schedule:** every 5, 15, or 60 minutes per data SLA.
- **After a data ingestion batch:** refresh once ETL/ELT finishes loading source tables.
- **Upon major business events:** enqueue a refresh job when sufficient changes accumulate.
- **Controlled manual runs:** recovery after bug fixes, schema migrations, or reconciliation.

Core PostgreSQL provides the `REFRESH MATERIALIZED VIEW` command, but **does not automatically schedule runs** simply because the MV object exists. Scheduling and alerting must be implemented via an appropriate tool, such as an external job scheduler, data orchestrator, or a properly installed and managed extension.

### 4.3. Refresh does not guarantee data is “up to the current instant”

Even when a refresh has just finished, another transaction may commit a new order **while the refresh is running** or immediately afterward. MV contents reflect data visible at the **refresh query's snapshot**, not a guarantee that every change up to the exact moment the user opens the report is included.

Thus, the right question is not “has it been refreshed?” but “**is the actual lag acceptable relative to business requirements?**”

## 5. WITH DATA, WITH NO DATA, and Queryable State

You can create an MV **without populating results immediately**:

```sql
-- Standalone example: create another MV with the same aggregation definition.
CREATE MATERIALIZED VIEW mv_demo.mv_paid_sales_lazy AS
SELECT
    o.order_date AS sales_date,
    o.customer_id,
    COUNT(*)::BIGINT AS paid_order_count,
    SUM(o.total_vnd) AS total_vnd
FROM mv_demo.orders AS o
WHERE o.status = 'PAID'
GROUP BY o.order_date, o.customer_id
WITH NO DATA;
```

`WITH NO DATA` means:

- The MV object and query definition exist.
- **Data population has not been executed** for the MV.
- The MV is in an **unpopulated** state; in PostgreSQL, queries attempting to read this MV's contents **are disallowed** until it is populated.

To populate it:

```sql
REFRESH MATERIALIZED VIEW mv_demo.mv_paid_sales_lazy;
```

Afterward, you can `SELECT` from `mv_demo.mv_paid_sales_lazy`. For an already populated MV, `REFRESH MATERIALIZED VIEW ... WITH NO DATA` **discards the stored contents and marks it unpopulated**; do not use it to “clear cache” while reports still need to stay operational.

### Comparing the creation and refresh options

| Syntax | Behavior | When to use |
|---|---|---|
| `CREATE MATERIALIZED VIEW ... WITH DATA` | Creates and populates results immediately | When the MV should be queryable right after creation |
| `CREATE MATERIALIZED VIEW ... WITH NO DATA` | Creates structure, leaves unpopulated | When you want to explicitly control when initial load runs |
| `REFRESH MATERIALIZED VIEW mv_name` | Populates/refreshes results | To catch up with source data on schedule |
| `REFRESH MATERIALIZED VIEW mv_name WITH NO DATA` | Discards stored data, marks unpopulated | Special administrative workflows; not when MV must stay readable |

If created `WITH NO DATA`, **you cannot use `REFRESH ... CONCURRENTLY` for the initial population**; you must run a regular refresh first.

## 6. Standard Refresh vs. CONCURRENTLY

For PostgreSQL MVs, two common forms are:

```sql
REFRESH MATERIALIZED VIEW mv_demo.mv_paid_sales_daily;

REFRESH MATERIALIZED VIEW CONCURRENTLY
    mv_demo.mv_paid_sales_daily;
```

Both aim to rebuild MV contents from the source query. The key difference is **whether other sessions can continue reading the MV during the refresh**.

### 6.1. Standard refresh

Without `CONCURRENTLY`, the command can acquire locks that block read queries against the MV while the refresh runs. If a refresh takes a long time, reporting screens reading the MV may **have to wait**.

Advantage: simpler to use, with no unique index prerequisite for `CONCURRENTLY`. For small MVs or dedicated maintenance windows, it may be suitable.

### 6.2. CONCURRENTLY allows reads during refresh

`REFRESH MATERIALIZED VIEW CONCURRENTLY` minimizes blocking `SELECT` queries on the MV during refresh. Reader sessions continue seeing **the previously completed version of results** while the refresh builds the new results.

This fits dashboards requiring continuous read availability. However, remember:

- `CONCURRENTLY` **does not make the MV auto-update per source transaction**.
- It does not mean the refresh **uses no locks or resources**.
- It can incur extra work, I/O, CPU, and temporary storage.
- PostgreSQL **allows only one refresh at a time on the same MV**; you cannot speed it up by running competing refreshes on the same object.
- It **cannot be used** when the MV is unpopulated.
- It requires an **eligible unique index** on the MV.

### 6.3. Unique index requirement

For `mv_demo.mv_paid_sales_daily`, each row is identified by **date and customer**. We can create:

```sql
CREATE UNIQUE INDEX uq_mv_paid_sales_daily
ON mv_demo.mv_paid_sales_daily (sales_date, customer_id);
```

Once the MV is populated and the index exists:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY
    mv_demo.mv_paid_sales_daily;
```

In PostgreSQL, to use `CONCURRENTLY`, the MV needs at least one `UNIQUE` index **referencing only column names** and **covering all rows**. Therefore, a unique index on an **expression** or a **partial unique index** with a `WHERE` clause does not satisfy this requirement.

You must also ensure the chosen key columns **are genuinely unique in the result**. If the MV output contains multiple rows for the same `(sales_date, customer_id)` pair, `CREATE UNIQUE INDEX` or the corresponding refresh will fail with a duplicate key error.

**Design mistake example:** Creating a unique index solely on `sales_date` would be wrong because multiple customers have orders on 2026-12-01.

### 6.4. Comparison table of the two modes

| Criterion | Standard REFRESH | REFRESH CONCURRENTLY |
|---|---|---|
| Recomputes results from source | Yes | Yes |
| Requires populated MV beforehand | No; can perform initial population | **Yes** |
| Requires eligible unique index | No | **Yes** |
| Allows `SELECT` to continue during refresh | May be blocked | Designed to allow concurrent reads |
| Execution cost | Depends on data/query | Can be higher due to coordination overhead |
| Auto-updates MV when source changes | No | No |
| Automated refresh scheduling | Requires external scheduler | Also requires external scheduler |

In real systems, test against representative data; do not assume `CONCURRENTLY` is always faster than standard refresh. It primarily solves **read availability during refresh**.

## 7. How Often to Refresh? Defining Freshness and SLAs

One report may tolerate results lagging **15 minutes** behind the source, while a payment approval screen demands near-**real-time** data. Both read data, yet their **latency budgets** differ.

### 7.1. Three important timestamps

| Symbol | Meaning |
|---|---|
| `T_commit` | Time when the source change was committed |
| `T_snapshot` | Time/snapshot of source data used by the refresh run |
| `T_visible` | Time when refresh finishes and results become readable in the MV |

The lag before a change becomes visible in the MV can be expressed as:

\[
L_{\text{change}} = T_{\text{visible}} - T_{\text{commit}}.
\]

You cannot look solely at **when the refresh finished** to know whether all source changes are reflected: a change committed **after the refresh took its snapshot** may be missing even though the refresh finished later.

### 7.2. Example of a 15-minute schedule

Suppose a job runs every 15 minutes. A source change occurring right after the job takes its snapshot may have to wait for **the next run** to appear. If each refresh takes 2 minutes and the job gets delayed by system load, actual lag can **exceed 15 minutes**.

Therefore:

- **Refresh interval** does not equal **maximum lag bound**.
- You must account for **execution duration**, **lock waits**, **scheduler delay**, **retries**, and source changes occurring mid-refresh.
- If the SLA is “99% of changes visible within 10 minutes,” a 15-minute schedule **cannot meet** that goal on its own.
- Measure from actual data, not just whether the job reported success.

### 7.3. Sample design requirement

A clear requirement might state:

> “The revenue dashboard may lag by at most 10 minutes under normal operating conditions; alert if refresh fails or observed lag exceeds the threshold, and clearly display ‘data updated as of ...’.”

To implement this, the engineering team also needs to:

1. Define how **freshness** is measured—by source changes, snapshot timestamp, or refresh completion timestamp.
2. Pick an appropriate schedule and budget for realistic runtime.
3. Log refresh run outcomes and MV row counts.
4. Configure alerts and incident playbooks when SLAs are breached.
5. Decide whether the report **shows stale data with a warning**, temporarily hides data, or falls back to a source query.

### 7.4. Avoid confusing two display timestamps

- `last_refresh_finished_at`: when the refresh job **completed**.
- `data_as_of`: the source data cutoff point known to be covered by the MV under a specific measurement rule.

These two timestamps **are not automatically equal**. If late-arriving data enters the source or historical records are edited, the maximum sale date inside the MV **does not** prove the report includes all recent updates.

## 8. Refresh Schedules, Data Dependencies, and ETL/ELT Workflows

An MV often sits inside a processing pipeline:

```mermaid
flowchart TD
    I["Load / update source tables"]
    V{"Validate source data?"}
    F["REFRESH materialized view"]
    A["Record outcome / timestamp"]
    D["Reports read MV"]
    E["Alert error, retry, or halt publish"]
    I --> V
    V -->|"Pass"| F
    V -->|"Fail"| E
    F -->|"Success"| A
    F -->|"Failure"| E
    A --> D
```

**Ordering matters:** if refresh runs before source data loading finishes, the MV may capture an incomplete partial batch snapshot.

### 8.1. Refresh strategies

| Strategy | Example | Pros | Cons |
|---|---|---|---|
| **Periodic** | Every 10 minutes | Easy to schedule and measure | Data can go stale between runs |
| **Post-batch ingestion** | After daily pipeline finalizes data | Matches ETL cycle | Depends on pipeline completion signals |
| **Event-triggered** | Queue a refresh request when new orders arrive | Can reduce lag when changes are sparse | Needs debouncing/batching to avoid refresh storms |
| **Controlled manual** | After source data corrections | Intentional and easy to verify | Unsuitable if source changes continuously |
| **Specialized incremental maintenance** | Extension/DBMS-supported mechanisms | Can avoid full recomputation | Complex support prerequisites, ops, and correctness rules |

With thousands of writes per second, **do not trigger a full MV refresh after every `INSERT`**. Batch events, use scheduled windows, or consider a different read architecture.

### 8.2. Dependencies across multiple MVs

Suppose MV A aggregates order details, and MV B aggregates monthly totals from A. When source tables change:

```text
orders / order_lines
      ↓
MV_A: daily revenue
      ↓
MV_B: monthly revenue
```

You must refresh **A before B** if B depends on A. Refreshing B first causes B to compute from an **outdated A**.

Also consider read timing: if A is updated while B is not yet updated, two reports may temporarily disagree. When consistency across multiple reports is required, you may need **publication versioning** or synchronized swap workflows rather than relying merely on each MV refreshing independently.

## 9. Transactions, Consistency, and Concurrency

### 9.1. Refresh itself is a DBMS-managed operation

In PostgreSQL, a successful refresh produces a transactionally updated MV result version. Reader sessions should not see “half-updated partial rows” as a completed result.

Nevertheless, **the MV and source tables do not become a single transaction updated together on every source change**. Between refreshes, the MV can differ from the source, and that divergence is by design.

### 9.2. Why does CONCURRENTLY matter for reporting screens?

If a refresh takes 40 seconds and dashboards are queried continuously, blocking `SELECT` during that window increases read latency. `CONCURRENTLY` is designed to alleviate this, provided a valid unique index and populated MV exist.

However, refresh still competes for **CPU, I/O, memory, and storage resources** with other queries. “Does not block MV reads” does not mean “zero performance impact.”

### 9.3. Source changes while a refresh is running

Suppose transaction A updates order `1002` and commits, while refresh B has already started reading data using an earlier snapshot. B's resulting output may exclude A's update, which will only appear in the next refresh run.

This is why you need a **freshness SLA** rather than treating a “refresh succeeded” message as proof that every change up to that instant is synced.

### 9.4. Multiple refresh jobs targeting the same object

PostgreSQL does not allow two refreshes of the same MV to **execute concurrently**. If a scheduler launches a new job before the previous job completes, jobs may queue up or cause unnecessary contention.

Design safeguards:

- Avoid unbounded refresh queues during bursty source writes.
- Monitor execution duration and lock wait times.
- Coalesce multiple refresh requests into a single pending run when appropriate.
- Bound retries safely and alert when the MV persistently falls behind.

For systems requiring real-time guarantees, a summary table maintained inside the source transaction or a stream-processing architecture may fit better than full-refresh MVs.

## 10. Monitoring Refresh Status and Outcomes

An MV must be monitored as a derived data component. Checks go beyond “can `SELECT` run?” to “is the data fresh and accurate?”

### 10.1. Inspecting MV metadata in PostgreSQL

```sql
SELECT
    schemaname,
    matviewname,
    matviewowner,
    hasindexes,
    ispopulated
FROM pg_catalog.pg_matviews
WHERE schemaname = 'mv_demo'
ORDER BY matviewname;
```

Fields to note:

- `schemaname`, `matviewname`: which schema and name the MV has.
- `matviewowner`: owner of the MV.
- `hasindexes`: whether any index exists on the MV; **does not guarantee an eligible unique index for CONCURRENTLY**.
- `ispopulated`: whether the MV has been populated or remains unpopulated.

`pg_matviews` **does not tell you when the last successful refresh ran** or how many source changes are pending. For that, you must design dedicated **auditing/monitoring**.

### 10.2. Logging refresh runs

A minimal operational audit table might look like:

```sql
CREATE TABLE mv_demo.mv_refresh_audit (
    refresh_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mv_name TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    outcome VARCHAR(12) NOT NULL
        CHECK (outcome IN ('RUNNING', 'SUCCESS', 'FAILED')),
    row_count BIGINT,
    error_summary TEXT
);
```

A refresh job can:

1. Record the start timestamp.
2. Execute `REFRESH MATERIALIZED VIEW` in the chosen mode.
3. On success, record finish time, row count, and `SUCCESS` status.
4. On failure, persist error codes/summaries via a logging channel that **survives rollback**, update monitoring status, and trigger alerts.

**Trade-off to understand:** If you log audit records and run the refresh inside the same transaction and roll back on error, the audit row will also roll back. Thus, **refresh failure logging** usually needs to be handled by the scheduler, a separate logging connection, or external observability infrastructure outside the failed transaction. Simply adding an audit table does not guarantee every failure gets persisted.

### 10.3. Metrics to track

| Metric | Question |
|---|---|
| **last_successful_refresh** | When did the most recent refresh succeed? |
| **refresh_duration** | How long does each run take? Is it trending upward abnormally? |
| **refresh_failures** | How many failures occurred, and why? |
| **schedule_delay** | How late did the job actually start compared to schedule? |
| **source_to_mv_lag** | How long does it take for a source change to appear in the MV? |
| **row_count / row_delta** | Is the MV row count changing reasonably? |
| **reconciliation_difference** | Does the MV match the source query at a verification checkpoint? |
| **refresh resource usage** | Are CPU, I/O, temp space, or lock waits impacting other services? |

Never use `MAX(sales_date)` inside the MV as a proxy for `last_successful_refresh`: a report covering older dates could have just refreshed cleanly even if the maximum sale date did not advance.

## 11. Reconciliation: Do MV Results Match the Source?

A standard post-refresh check is **comparing against the source query computed with the exact same rules**.

With the sample dataset, total paid revenue from the source:

```sql
SELECT
    COUNT(*) AS paid_order_count,
    COALESCE(SUM(total_vnd), 0) AS total_vnd
FROM mv_demo.orders
WHERE status = 'PAID';
```

After the updates in section 3.4 and a successful refresh, the source returns:

| paid_order_count | total_vnd |
|---:|---:|
| 3 | 410.000 |

From the MV:

```sql
SELECT
    COALESCE(SUM(paid_order_count), 0) AS paid_order_count,
    COALESCE(SUM(total_vnd), 0) AS total_vnd
FROM mv_demo.mv_paid_sales_daily;
```

If the source and MV reflect **the same data state** and the definition has not changed, both results are expected to be **3** and **410.000**.

### 11.1. Pitfalls when reconciling a continuously written system

If you run the source query at 10:00:05 and the MV query at 10:00:10, source data may have changed in between. A discrepancy then **does not prove the MV computed incorrectly**; it may simply reflect refresh lag or two different snapshots.

For reliable reconciliation:

- Pick a stable source boundary or high-water mark.
- Track which version/batch was used for the refresh.
- Use identical formulas across source and MV.
- Verify **grouped buckets** too, not just grand totals (opposite-sign errors can cancel out).
- Account for late-arriving data, refunds, backdated edits, and status changes.
- Log discrepancies with timestamps and job status; never patch the MV manually via DML.

### 11.2. Late-arriving data alters past dates too

Suppose today the system receives a `PAID` transaction with an `order_date` from **last month**, or a paid order is refunded and changes status. The next full refresh can **change historical daily totals**.

Therefore, never assume “yesterday already refreshed, so yesterday's numbers can never change.” If the business closes accounting periods, you need explicit **period-closing, adjustment, and report-versioning rules**. An MV by itself does not enforce financial period locks.

## 12. Indexes, Performance, and Storage Costs

Because a materialized view holds physical data, you can build indexes for read queries:

```sql
CREATE INDEX idx_mv_paid_sales_customer_date
ON mv_demo.mv_paid_sales_daily (customer_id, sales_date DESC);
```

This secondary index helps when frequently querying a customer's revenue across multiple days. It serves **read performance**, distinct from the unique index in section 6.3 used to enable `CONCURRENTLY`.

### 12.1. Read benefits must be measurable

Suppose a dashboard only needs:

```sql
SELECT sales_date, total_vnd
FROM mv_demo.mv_paid_sales_daily
WHERE customer_id = 101
ORDER BY sales_date DESC
LIMIT 30;
```

This query can scan far fewer rows than aggregating millions of raw orders directly. Still, real gains depend on **MV row count, indexes, source size, and query plans**.

You can inspect and compare using:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT sales_date, total_vnd
FROM mv_demo.mv_paid_sales_daily
WHERE customer_id = 101
ORDER BY sales_date DESC
LIMIT 30;
```

`EXPLAIN ANALYZE` actually executes the query; for pure `SELECT` queries this is generally suitable in test environments, though caution is needed when applying it to SQL with side effects or on production load.

### 12.2. Refreshes also consume resources

Costs can include:

- Re-running the source query, including JOINs, filters, aggregations, and sorts.
- Writing the newly populated result data.
- Maintaining indexes on the MV.
- I/O, CPU, memory, and temporary disk space.
- Locking and waits against concurrent queries or other refreshes.
- Impact on backups, recovery, and maintenance routines.

An MV might speed up 1,000 dashboard reads yet be prohibitively expensive to refresh every few seconds. Balance **per-read savings** against **total refresh cost**.

### 12.3. Does a materialized view replace indexes on source tables?

No. The MV's defining query still reads **source tables** during refresh. Source indexes can remain essential; indexes on the MV serve queries against **stored results** and the refresh mechanism.

Sometimes optimizing the source query, improving selectivity, or adding a proper source index removes the need for an MV altogether. Add an MV only after clearly identifying the performance bottleneck.

### 12.4. Do not rely on implicit ordering when reading

Even if the MV's defining query contains `ORDER BY`, PostgreSQL **does not guarantee** that results remain in that order after refreshes. Whenever display order matters, always write `ORDER BY` in the `SELECT` reading the MV.

## 13. Permissions, Ownership, Dependencies, and Schema Changes

### 13.1. Read permissions on an MV differ from source tables

In PostgreSQL, an MV is an object with its own owner and access privileges. Depending on policy, a reporting role can be allowed to read **only the MV** without receiving direct `SELECT` on all underlying source tables.

Illustrative example (run by an administrative account with proper privileges):

```sql
CREATE ROLE sales_report_reader NOLOGIN;

GRANT USAGE ON SCHEMA mv_demo
TO sales_report_reader;

GRANT SELECT ON mv_demo.mv_paid_sales_daily
TO sales_report_reader;
```

Granting `SELECT` on an MV **does not mean** the role can refresh or alter the MV's definition. Refresh permissions depend on **ownership/maintenance privileges and PostgreSQL version**, which should be verified on your target system. Do not grant broad admin roles to a reporting account just so it can read an MV.

### 13.2. MVs depend on source objects

The MV's defining query references source tables and columns. When renaming, dropping, or altering source column types, dependencies can block or affect DDL operations. You may need to update or recreate the MV in the right sequence.

**Never use `DROP ... CASCADE` recklessly** just to bypass dependency errors; it can drop reporting objects actively used by other services.

### 13.3. Changing reporting formulas

For example, switching from “gross PAID orders” to “net revenue after refunds.” The new formula may require a refunds table and recognition-date rules. Do not silently alter the calculation while keeping an old metric name if consumers would misinterpret the numbers.

The process typically requires:

1. Finalizing the metric definition and historical data rules.
2. Testing the new source query on real/representative data.
3. Preparing migrations for the MV, indexes, permissions, and consuming apps.
4. Populating/refreshing during a maintenance window or building a new version side-by-side.
5. Reconciling, switching consumers to the new output, and cleanly retiring the old object.

In PostgreSQL, modifying a materialized view's defining query generally requires **recreating the object** or using a replacement migration workflow, rather than assuming every `SELECT` alteration available on ordinary views applies directly.

## 14. Differences Across DBMSs

**Materialized view** is a common concept, but **refresh mechanics** differ across products.

| DBMS | Common approach | Points to note |
|---|---|---|
| **PostgreSQL** | `CREATE MATERIALIZED VIEW` and `REFRESH MATERIALIZED VIEW`; `CONCURRENTLY` when eligible | Built-in refresh recomputes results; does not auto-refresh per source DML |
| **Oracle Database** | Materialized views with refresh modes such as COMPLETE or FAST where supported, configurable on-demand or on-commit in eligible cases | FAST refresh has strict prerequisites on queries, MV logs, and config; not every MV qualifies by default |
| **SQL Server** | Commonly uses **indexed views** requiring `SCHEMABINDING` and an eligible unique clustered index | Maintained synchronously per indexed view rules, differing from PostgreSQL's scheduled full `REFRESH` |
| **MySQL** | No general-purpose built-in materialized view with PostgreSQL syntax in common editions | Usually maintains custom summary tables or uses external engines/systems; check specific product/version |
| **SQLite** | No built-in PostgreSQL-style MV object | Can use derived tables, triggers, or application-managed refresh routines |

Do not copy `REFRESH MATERIALIZED VIEW CONCURRENTLY` verbatim to SQL Server or MySQL and expect it to work. When designing multi-DBMS systems, verify each platform's **refresh semantics, incremental support, transaction behavior, indexing, and cost**.

## 15. Decision Process Before Creating an MV

A practical workflow:

1. **Identify the query to optimize:** which report, how often does it run, and where are the expensive JOIN/GROUP BY operations?
2. **Measure on representative data:** source query latency, existing indexes, `EXPLAIN` plans, and peak load.
3. **Define the output grain:** what does one MV row represent? Which columns form the logical key?
4. **Define freshness:** once source data commits, how soon must it appear? To what percentile of requests does the SLA apply?
5. **Choose refresh mode:** standard vs. `CONCURRENTLY`; is a valid unique index possible?
6. **Choose schedule and dependencies:** refresh post-batch, on an interval, or event-driven; are there chained dependent MVs?
7. **Design operations:** who runs it, with what permissions, job timeouts, retries, failure alerts, lock tracking, and disk usage monitoring?
8. **Design reconciliation:** compare source and MV at the same cutoff, accounting for historical edits and late-arriving data.
9. **Test failure modes:** source unavailable, refresh failure, overlapping scheduled jobs, duplicate index keys, unpopulated MV.
10. **Re-evaluate:** if read gains are minor or freshness cannot be met, consider ordinary views, source indexes, alternative summary tables, or incremental architectures.

### Quick selection matrix

| Requirement | Reasonable direction | Why |
|---|---|---|
| Source query is already fast; fresh data per transaction needed | Direct `SELECT` / ordinary `VIEW` | Avoids storing and refreshing duplicate data |
| Heavy aggregate dashboard; a few minutes of lag acceptable | `MATERIALIZED VIEW` + refresh schedule | Reads precomputed results |
| Dashboard must stay readable during refresh | Populated MV + unique index + `CONCURRENTLY` | Minimizes read blocking during refresh |
| Reads must immediately reflect every new transaction | Source query or controlled synchronously maintained derived table | Scheduled full refresh may be too stale |
| High-rate continuous event stream | Appropriate incremental / stream processing design | Avoids overly frequent full refreshes |
| Period-end financial close and historical report reproduction | Versioned snapshot/period-lock tables or data warehouse modeling | An MV alone does not freeze reporting periods |

## 16. Common Pitfalls

| Misconception | Correct understanding |
|---|---|
| “An MV is a view that stays perpetually fresh automatically.” | A PostgreSQL MV stores results as of the last load/refresh; it does not auto-sync with source DML. |
| “Changing source tables updates the MV immediately.” | No; refreshes must run according to policy. |
| “`WITH NO DATA` creates an empty MV you can SELECT from normally.” | In PostgreSQL, an unpopulated MV cannot be read like a populated MV. |
| “`CONCURRENTLY` means row-by-row incremental updates.” | No; it prioritizes concurrent reads during refresh, not incremental refresh. |
| “Any index on the MV allows `CONCURRENTLY`.” | Requires an **eligible unique index** on columns only, covering all rows. |
| “A unique index on date alone is enough.” | If multiple customers exist on one date, date is not unique; key must match row grain. |
| “`REFRESH CONCURRENTLY` is always faster than standard `REFRESH`.” | Not guaranteed; measure duration, load, and read blocking. |
| “A 15-minute schedule guarantees data is never more than 15 minutes stale.” | No; factor in runtime, schedule lag, retries, and snapshot timing. |
| “A successful refresh proves every change up to completion time is included.” | No; transactions committed after the refresh snapshot started can be missed. |
| “`MAX(business_date)` equals the refresh timestamp.” | No; business event dates and refresh execution times are distinct concepts. |
| “Because the MV has indexes, source tables don't need indexes.” | Refreshes still read source tables; indexes on each side serve different purposes. |
| “Reading from an MV is always faster than reading directly.” | Not necessarily; source queries may already be well-indexed, and MVs add overhead. |
| “An MV is a source of truth to fix report errors with `UPDATE`.” | PostgreSQL MVs are derived outputs; fix the source or formula, then refresh. |
| “Since the name ‘materialized view’ is the same, every DBMS refreshes identically.” | Oracle, PostgreSQL, SQL Server, and others have distinct behaviors and limitations. |

## 17. Self-Check Exercises

**Question 1.** How do an ordinary view and a PostgreSQL materialized view differ regarding storing result data?

**Question 2.** With the sample data in section 3, why doesn't order `1002` appear in initial revenue?

**Question 3.** The MV initially shows customer 101 with a total of 270,000 VND. After order `1002` is paid and the customer is renamed to “An Nguyễn,” what does the unrefreshed MV show?

**Question 4.** After a successful refresh, how many PAID orders and what total revenue does customer 101 have?

**Question 5.** What does `CREATE MATERIALIZED VIEW ... WITH NO DATA` mean? Can `REFRESH ... CONCURRENTLY` be used immediately for the first population?

**Question 6.** What is the main difference between `REFRESH MATERIALIZED VIEW` and `REFRESH MATERIALIZED VIEW CONCURRENTLY`?

**Question 7.** Why is a unique index on `(sales_date, customer_id)` valid for the sample MV, whereas a unique index on `sales_date` alone is not?

**Question 8.** An MV has a regular non-unique index on `customer_id` and no unique index covering all rows. Is it eligible for `CONCURRENTLY`?

**Question 9.** Why doesn't a 15-minute refresh schedule by itself guarantee at most 15 minutes of report lag?

**Question 10.** `pg_catalog.pg_matviews` exposes `ispopulated`, but does it directly tell you when the last successful refresh occurred?

**Question 11.** Given two MVs where B depends on A, if source data changes, in what order should they be refreshed and why?

**Question 12.** A transactional workflow needs real-time data to authorize a payment. Should it read an MV refreshed every 30 minutes?

**Question 13.** Why can reconciling the source against an MV at two different moments produce a mismatch even when the formula is identical?

**Question 14.** Distinguish the maximum business date in an MV from the refresh completion timestamp.

**Question 15.** If full refreshes are too expensive and source data changes continuously, what alternatives exist?

**Question 16.** Why must a prior-period MV report not be treated as “closed books” merely because it holds historical data?

### Suggested Answers

1. An ordinary view stores a query definition and evaluates results on read; an MV stores **materialized results** for repeated reading.
2. `1002` has status `DRAFT`, while the query filters `status = 'PAID'`.
3. The MV still displays name **An**, order count **1**, total **270,000 VND** for customer 101.
4. **2 orders**, totaling **320,000 VND**.
5. It creates the object and definition **without populating data**; a standard refresh is required first to populate it—`CONCURRENTLY` cannot be used for initial population.
6. `CONCURRENTLY` allows concurrent reads of the MV during refresh and requires an eligible unique index; standard refresh can block reads while executing.
7. Multiple customers can appear on the same date, so `sales_date` is not unique; the `(date, customer)` pair uniquely identifies each result row.
8. **Not yet.** PostgreSQL requires a column-only unique index covering all rows.
9. Because execution duration, snapshot timing, scheduler delays, and retries affect when data actually becomes visible.
10. **No.** You need separate auditing/scheduling/monitoring for refresh runs and lag.
11. **A before B**, so B aggregates from the newly refreshed version of A.
12. **No**, if stale data can lead to incorrect financial decisions; query the source or use an update model meeting the freshness requirement.
13. Source data may change between the two queries; the two measurements do not share the same snapshot or batch.
14. Maximum business date describes **recorded domain data**, whereas refresh completion time describes **the refresh job**; they are not equivalent.
15. Optimize source queries/indexes, use ordinary views, maintain synchronous or asynchronous summary tables, or adopt suitable incremental maintenance / stream processing.
16. An MV can be refreshed again and alter past dates' numbers; period closing requires explicit closing rules, versioning, and adjustment controls.

## Key Takeaways

- **Materialized views** store **query results** to reduce repeated read computation; they hold derived data, not the original business source of truth.
- In **PostgreSQL**, MVs do not auto-update when source tables change; use `REFRESH MATERIALIZED VIEW` under a controlled schedule/workflow.
- `WITH DATA` populates immediately while `WITH NO DATA` defers population; `CONCURRENTLY` works only on populated MVs with an **eligible unique index**.
- **CONCURRENTLY** preserves read availability during refresh, but does not mean incremental refresh or real-time data.
- MV design must include a **freshness SLA**, refresh schedule, permissions, indexes, failure monitoring, and source reconciliation.
- Choose an MV only after measuring performance and weighing refresh cost, consistency, historical requirements, and the specific DBMS's capabilities.
