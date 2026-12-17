# Evaluating Design Using Consistency Requirements and Measured Metrics

> **Chapter:** Denormalization · **Module:** `DATABASE_FUNDAMENTALS`  
> **Scope:** Deciding whether to denormalize data based on business requirements, data integrity, consistency models, measured performance, and operational costs. SQL examples use **PostgreSQL**.  
> **End-to-end problem:** A sales system has `orders` and `order_items` tables. The order list screen needs to quickly show line counts and total amounts, while payment/reconciliation operations must read sufficiently trustworthy values.

A common argument goes: "The `JOIN` query is slow, so copy the total amount, customer name, and payment status into one wide table for fast reads." Sounds reasonable, yet if source values change before the copy updates, the screen can display the wrong total. For an internal analytics page, a few seconds of lag may be fine; for confirming collectible amounts or reserving inventory, similar lag can cause business errors.

**Denormalization** is intentionally storing extra redundant data, aggregated data, or a read-optimized representation compared to a normalized source model. It is not advice to drop keys, drop constraints, or duplicate data indiscriminately. A sound decision must answer simultaneously:

1. **Correctness:** Which values must be consistent, within what transaction scope or time window?
2. **Performance:** What evidence from realistic workloads shows current reads miss targets?
3. **Trade-offs:** Do write latency, storage, sync lag, recoverability, testing, and operations stay within acceptable budgets?

A design that is **merely faster** yet **lacks a consistency contract, measured metrics, and a reconciliation plan** is not yet a reliable option to deploy.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **authoritative data sources** from **read copies, summary tables, materialized views, and caches**.
2. Write **consistency contracts** per operation: immediate updates, historical snapshots, lag-tolerant reads, reconciliation, and reporting.
3. Identify **before/after metrics**: p50/p95/p99 latency, throughput, CPU, I/O, rows scanned, write cost, storage, and copy age.
4. Use `EXPLAIN (ANALYZE, BUFFERS)` and query statistics to diagnose slowness before changing models.
5. Evaluate at least three options: **query/index optimization**, **in-transaction synchronous aggregation**, and **asynchronous copies/events/CDC**.
6. Understand risks of **dual writes**, duplicate or out-of-order events, stale data, lost events, and backfills.
7. Write sample PostgreSQL SQL with source tables, aggregate queries, materialized views, and versioned projection tables.
8. Define **acceptance and rollback criteria** based on correctness, measured performance, and operability.

## 2. Denormalization Is an Intentional Trade-Off, Not Erasing Normalization

A normalized model may consist of:

- `customers` holding current customer details.
- `orders` holding order-level info.
- `order_items` holding individual product lines, quantities, and finalized prices.
- `payments` holding payment attempts and transaction statuses.

To display an order's line count and total amount, queries can compute from `order_items`. **Denormalization** can pre-store `line_count` and `items_subtotal_vnd` in a read table `order_summary`; instead of computing every time, we read precomputed values.

```mermaid
flowchart LR
    A[("Orders + OrderItems<br/>authoritative source")] --> B{"How to serve the screen"}
    B --> C["JOIN / GROUP BY<br/>compute on read"]
    B --> D[("OrderSummary<br/>projection table")]
    B --> E[("Materialized view<br/>scheduled refresh")]
    B --> F[("Cache / Search index<br/>specialized copy")]
    D --> G["Order list"]
    E --> G
    F --> G
    C --> G
```

Options optimize different problems:

| Option | Characteristics | Notable consequences |
|---|---|---|
| Query on normalized source | Computes from authoritative data on read | Fewer copies to sync; may incur `JOIN`/`GROUP BY` costs |
| Regular SQL view | Stores **query definition**, not results | Usually still computes at runtime; not automatically faster |
| In-transaction summary table | Pre-stores results and syncs in transaction | Fast reads, more complex and costlier writes |
| Materialized view | Stores query results as of refresh time | Fast reads, lags until refresh cycle; refresh cost |
| Async projection | Read data updated via events/CDC | Decouples read/write load, yet adds lag, replay, and sync ops |
| Cache | Temporarily holds hot results/resources | Needs TTL, invalidation, cache-stampede protection |
| Read replica | Replicates source data via DB replication | Does not necessarily denormalize schema; still has replica lag |

**Key distinction:** Read replicas, caches, and materialized views can all serve read goals, yet do not share the same mechanism or consistency contract. Adding an index on a column is also **not denormalizing** business data—it is a physical access structure that should usually be considered first.

### 2.1. Which Redundancy Is Business Data vs. Read Optimization?

Suppose `products.current_price_vnd = 300000` while a historical order line stores `order_items.unit_price_vnd = 250000`. Differing values **are not bad redundancy to eliminate**, because:

- Current price belongs to the product.
- Purchase-time price belongs to a transaction event and must preserve history.

Conversely, `orders.cached_subtotal_vnd` computed **from current order lines** is derived data. If a line is edited, this copy must update per the defined contract.

Do not mix **historical snapshots with their own meaning** with **derived copies of current state**. The two have different mutation policies.

## 3. Start with a Consistency Contract, Not "We Want It Faster"

**Consistency** carries multiple layers of meaning. In this lesson, distinguish:

1. **In-database constraint integrity:** PK, FK, UNIQUE, CHECK, and transaction-protected invariants.
2. **Transactional atomicity:** related changes either all commit together or all roll back together.
3. **Copy freshness:** how far behind the source projection/cached data can lag.
4. **Observed consistency:** whether a writer needs to see their own edit immediately (**read-your-writes**).
5. **Business metric semantics:** whether a total means *estimated*, *finalized*, *collected*, or *net of refunds*.

The first four layers can be technically sound while the fifth fails if the author confuses line-item totals with amounts actually confirmed by a payment gateway.

### 3.1. Requirement Classification Table by Use Case

| Use case | Minimum requirement to clarify | Typically reasonable option |
|---|---|---|
| Confirm collectible amount before calling payment gateway | Never use stale totals relative to finalized lines/prices; preserve invariants in transaction | Read sufficiently consistent source or verified atomic projection |
| Reserve inventory | Must not oversell available stock across concurrent transactions | Transaction/locking/conditional updates on inventory source |
| Staff order list screen | May tolerate line counts/estimated totals lagging within a disclosed window | Projection or cache with measured lag |
| Customer adds item to cart and immediately views cart | Needs **read-your-writes** or syncing indicator | Read source for that session, synchronous update, or version check |
| Yesterday's daily sales report | Lock time zone, revenue definition, and data completeness cutoff | Periodic aggregation job, watermarks, reconciliation |
| Financial settlement / reconciliation | Traceable to source figures, handling refunds and late events | Authoritative data + reconciliation workflow; do not rely on convenience caches |

**There is no global answer** like "the system needs strong consistency" or "eventual consistency is enough." Evaluate **each business flow, each read, and each write path**.

### 3.2. Example of Writing a Clear Contract

Instead of:

> "Order summary must be near real-time."

Write:

> "The order list screen may display `items_subtotal_vnd` at most **5 seconds stale** under normal operating conditions; p99 time from source transaction commit to projection application must not exceed **5 seconds** under agreed operational targets. When lag exceeds the threshold, the UI shows 'Updating' or falls back to source reads. Payment confirmation **must not read** async projections as the basis for locking amounts."

The **5-second** figure is an **illustrative example**, not a universal standard. Real contracts require discussion with product owners, payments, and operators, including **behavior during outages**.

### 3.3. Distinguishing Atomicity and Lag

An asynchronous pipeline can process events **in exact order with zero duplicates** yet still lag by 20 seconds. Conversely, a system that usually updates in 10 ms yet drops one write still fails correctness.

When evaluating copies, ask both:

- **Can values be dropped, duplicated, misordered, or miscalculated?**
- **If the value is right, which point in time does it reflect?**

A low lag metric does not prove the pipeline never loses data; a clean reconciliation today does not prove past reads were always fresh enough.

## 4. Designating Authoritative Sources and Decision Authority

In a sales system, `orders` and `order_items` can be the **authoritative source** for computing an order's line total. `payment_transactions` is the source for amounts processed and confirmed by the payment gateway per reconciliation rules.

`order_summary` can be a **read model** for quick viewing:

```text
Transaction source:
    Orders + OrderItems  --->  accurate line total per snapshot
               |
               v
    OrderSummary (projection) --->  fast lists/charts
               |
               v
    Internal dashboard
```

**Do not let copies implicitly become the source defining transaction amounts.** When disputes arise, the system must reconcile back to authoritative tables/events.

### 4.1. One-Way Write Authority Rule

For a projection:

- Write business mutations to the **authoritative source**.
- Projections are generated/updated **from the source or reliable source-change events**.
- Do not let multiple services concurrently and independently mutate the same derived total without an explicit protocol.
- If calculation rules change versions, rebuild projections and reconcile.
- Every field in a projection has a defined **data source, formula, unit, and freshness**.

Copies should be treated as reference or cached data unless the design explicitly makes them part of transactions protecting the same invariants.

## 5. Measuring Workload Before Proposing Denormalization

"Query is slow" is far too vague. Know **which query**, **under what load**, **how big the data is**, and **how users are affected**.

### 5.1. Surveying Read and Write Paths

An application might have:

- Order list screen running `50,000` times/hour.
- Order details running `8,000` times/hour.
- Cart/order edits running `2,000` times/hour.
- Revenue reports running `40` times/hour.
- Payment callbacks, status updates, and refunds running event-driven.

These numbers **only illustrate building a load table**, not measurements from a real app.

| Query / operation | Calls/hour (example) | Read/write | Relevant target |
|---|---:|---|---|
| Order list | 50,000 | Read | p95 under 100 ms |
| Order details | 8,000 | Read | p95 under 150 ms |
| Insert/edit line | 2,000 | Write | Transactional accuracy, p95 under 100 ms |
| End-of-day report | 40 | Aggregate read | Complete before cutoff, reconciled figures |
| Payment callback | Event-driven | Write | Idempotent, no duplicate payment recording |

Do not look solely at **system-wide** read/write ratios: a low-frequency yet very heavy query can cause bottlenecks; a high-frequency yet well-indexed query may not need a projection.

### 5.2. Metrics to Collect

| Group | Metric | Question |
|---|---|---|
| Latency | p50, p95, p99 per endpoint/query | How slow are tail-distribution users experiencing? |
| Throughput | requests/s, queries/s, transactions/s | Is load sustained at target levels? |
| Database | CPU, IOPS, buffer cache hit, memory, temp disk, locks | Where are resource bottlenecks? |
| Query plan | actual rows, estimated rows, `Buffers`, per-node time | Are there wide scans, sort spills, or multiplying JOINs? |
| Writes | transaction p95, WAL, contention, indexes updated | How much more expensive do read models make writes? |
| Storage | table/index sizes, growth rate | How much resources do copies consume? |
| Freshness | p95/p99 lag, max lag, backlog, offset/watermark | How far behind commit is read data? |
| Correctness | mismatched rows, mismatched money, unprocessed events | How trustworthy is the projection? |
| Operations | backfill/recovery duration, job errors, retry counts | Is it maintainable during failures? |

**p95/p99 are not averages.** p99 = 400 ms means roughly 99% of observations in the defined sample were no slower than that level, not that every single request stays under 400 ms.

### 5.3. Setting SLOs Alongside Measurement Conditions

Example engineering targets:

- Order list: p95 no more than **100 ms** at **300 requests/s**.
- Line insert/edit transaction: p95 no more than **100 ms** at **30 transactions/s**.
- Displayed data: p99 lag no more than **5 seconds**.
- Reconciliation: zero unexplained discrepancies between projection totals and source across checked sets once queues drain to watermark.
- System can recover projections after failures without halting order creation.

This is a **hypothetical SLO set** to compare options. Any metric needs **units, measurement window, load conditions, and outage handling**.

## 6. Finding Root Causes of Slowness Before Adding Redundant Data

Denormalization is just one among many optimization options. Before changing schemas, check:

1. **Missing indexes or wrong column ordering.**
2. **Non-selective filters**, scanning too many orders or line items.
3. **N+1 queries**: application issuing one line query per order instead of one grouped query.
4. **Queries selecting too many columns** or lacking pagination.
5. **`JOIN`ing multiple 1:N child tables causing row multiplication**, followed by expensive `DISTINCT`/`GROUP BY`.
6. **Stale planner statistics**, skewed per-tenant selectivity, or predicates unable to use suitable indexes.
7. **Lock contention, slow I/O, exhausted connection pools**: these may have nothing to do with normalization.
8. **Unclear reporting formulas**, computing unnecessary extra data.

### 6.1. PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)`

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.order_id,
    o.order_code,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0)
        AS items_subtotal_vnd
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.customer_id = 1001
GROUP BY o.order_id, o.order_code
ORDER BY o.order_id DESC
LIMIT 20;
```

This is a **sample diagnostic query**, assuming source tables from Section 8 exist. `EXPLAIN ANALYZE` executes the query, measures the actual plan, and reports empirical latency. In production, weigh load and side effects, especially with data-modifying statements.

When reading plans, inspect:

- `actual rows` vs. `estimated rows` on major nodes.
- Whether `Seq Scan` makes sense given size/selectivity.
- Whether repeated `Nested Loop` iterations inflate total time.
- Whether `HashAggregate` or `Sort` spills from memory to disk.
- `shared hit/read` in `BUFFERS`, real I/O, and scanned data volume.
- Planning time, execution time, and whether warm caches made a single run overly optimistic.

**Do not assume `Seq Scan` is always bad or `Index Scan` is always good.** On small tables or queries needing most rows, sequential scans can be the planner's optimal choice.

### 6.2. Optimize the Normalized Design First

An index can help when frequently searching orders by customer and time:

```sql
CREATE INDEX idx_orders_customer_placed
ON orders (customer_id, placed_at DESC, order_id DESC);
```

For `order_items` with `PRIMARY KEY(order_id, line_no)`, the primary key index already starts with `order_id`, supporting line lookups by order. Do not create duplicate-purpose indexes without evaluation.

Other low-risk changes: fetch the 20 latest orders **before** aggregating lines, batch queries at the right grain, fix multiplying `JOIN`s, adjust pagination, sharpen filters, and refresh statistics when needed.

**Only when simple options fail to meet SLOs should you evaluate derived copies**, or when clear specialized read needs exist such as full-text search or massive multidimensional aggregations.

## 7. Normalized Source Example for Measurement and Reconciliation

In a fresh learning database, create a minimal schema to compute **order line item subtotals**:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code TEXT NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    order_status TEXT NOT NULL
        CHECK (order_status IN ('draft', 'confirmed', 'cancelled')),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_version BIGINT NOT NULL DEFAULT 1
        CHECK (source_version >= 1)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_code TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

The **authoritative source** for `items_subtotal_vnd` is the formula:

\[
\text{items\_subtotal\_vnd}(o)
=\sum_{\text{item belongs to }o}
\text{quantity}\times\text{unit\_price\_vnd}
\]

This subtotal **does not equal collected payments**: it excludes shipping fees, order-level discounts, taxes, refunds, and payment statuses. Define separate metrics when building financial dashboards.

### 7.1. Sample Data

```sql
INSERT INTO customers(customer_code, display_name)
VALUES ('C001', 'Lan'), ('C002', 'Minh');

INSERT INTO orders(order_code, customer_id, order_status)
SELECT v.order_code, c.customer_id, v.order_status
FROM (VALUES
    ('O101', 'C001', 'confirmed'),
    ('O102', 'C001', 'draft'),
    ('O103', 'C002', 'confirmed')
) AS v(order_code, customer_code, order_status)
JOIN customers AS c ON c.customer_code = v.customer_code;

INSERT INTO order_items
    (order_id, line_no, product_code, quantity, unit_price_vnd)
SELECT
    o.order_id,
    v.line_no,
    v.product_code,
    v.quantity,
    v.unit_price_vnd
FROM (VALUES
    ('O101', 1, 'P001', 1, 450000::NUMERIC),
    ('O101', 2, 'P002', 2, 250000::NUMERIC),
    ('O102', 1, 'P003', 1, 150000::NUMERIC)
) AS v(order_code, line_no, product_code, quantity, unit_price_vnd)
JOIN orders AS o ON o.order_code = v.order_code;
```

Source results:

| Order | Status | Line count | Line subtotal |
|---|---|---:|---:|
| O101 | confirmed | 2 | 950000 VND |
| O102 | draft | 1 | 150000 VND |
| O103 | confirmed | 0 | 0 VND |

`O103` is an illustrative case testing **an order with zero lines**. In real businesses, if `confirmed` orders require at least one line, that row would be invalid and other workflows/constraints must reject it. This lesson focuses on **measuring aggregation correctness**, without claiming the order state model here is complete.

### 7.2. Querying the Normalized Source

```sql
SELECT
    o.order_id,
    o.order_code,
    o.source_version,
    COUNT(oi.line_no) AS line_count,
    COALESCE(
        SUM(oi.quantity * oi.unit_price_vnd), 0
    ) AS items_subtotal_vnd
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id, o.order_code, o.source_version
ORDER BY o.order_code;
```

Note two things:

- `COUNT(oi.line_no)` returns **0** for an order with no lines; `COUNT(*)` after `LEFT JOIN` would return **1** due to the row padded with `NULL` child columns.
- `COALESCE(SUM(...), 0)` is the formula for **the sum of known lines** in this lesson, not a license to blindly turn any unknown monetary value into 0.

`source_version` manages updates. **The schema does not auto-increment the version when `order_items` is edited.** Every write path that can affect the projection must increment the version properly in the same transaction, or use another reliable change-detection mechanism. This is a critical prerequisite if deploying the asynchronous model later.

## 8. Option A: Reading the Source Directly and Optimizing SQL

The first option needs no summary table:

```sql
SELECT
    o.order_id,
    o.order_code,
    o.order_status,
    o.placed_at,
    COUNT(oi.line_no) AS line_count,
    COALESCE(
        SUM(oi.quantity * oi.unit_price_vnd), 0
    ) AS items_subtotal_vnd
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.customer_id = $1
GROUP BY
    o.order_id, o.order_code,
    o.order_status, o.placed_at
ORDER BY o.placed_at DESC, o.order_id DESC
LIMIT 20;
```

`$1` is a driver bind parameter. This query is illustrative and not automatically optimal at all scales. If a customer has millions of orders, `GROUP BY` across all orders of that customer before `LIMIT` may compute far too many groups before picking the final 20.

Another option **fetches 20 orders first**, then computes totals for those 20 orders:

```sql
WITH recent_orders AS MATERIALIZED (
    SELECT
        order_id, order_code, order_status, placed_at
    FROM orders
    WHERE customer_id = $1
    ORDER BY placed_at DESC, order_id DESC
    LIMIT 20
)
SELECT
    o.order_id, o.order_code, o.order_status, o.placed_at,
    COUNT(oi.line_no) AS line_count,
    COALESCE(
        SUM(oi.quantity * oi.unit_price_vnd), 0
    ) AS items_subtotal_vnd
FROM recent_orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY
    o.order_id, o.order_code,
    o.order_status, o.placed_at
ORDER BY o.placed_at DESC, o.order_id DESC;
```

The `MATERIALIZED` keyword in this CTE is a **PostgreSQL CTE execution hint**, not a permanently stored materialized view. This syntax works in modern PostgreSQL and requires checking actual plans to confirm gains.

**Measurement lesson:** Never compare a new summary table against **an unoptimized original SQL query** and conclude denormalization won. Your baseline must be a reasonably tuned normalized option.

## 9. Option B: Scheduled-Refresh Materialized View

If dashboards permit lag, PostgreSQL can store query results in a **materialized view**.

### 9.1. Creating the Materialized View

```sql
CREATE MATERIALIZED VIEW order_summary_mv AS
SELECT
    o.order_id,
    o.order_code,
    o.customer_id,
    o.order_status,
    o.source_version,
    COUNT(oi.line_no) AS line_count,
    COALESCE(
        SUM(oi.quantity * oi.unit_price_vnd), 0
    ) AS items_subtotal_vnd
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY
    o.order_id, o.order_code,
    o.customer_id, o.order_status, o.source_version;

CREATE UNIQUE INDEX uq_order_summary_mv_order
ON order_summary_mv(order_id);

CREATE INDEX idx_order_summary_mv_customer
ON order_summary_mv(customer_id, order_id DESC);
```

Reading:

```sql
SELECT
    order_code, line_count, items_subtotal_vnd
FROM order_summary_mv
WHERE customer_id = $1
ORDER BY order_id DESC
LIMIT 20;
```

Results reflect the **last refresh**, not changing automatically right after `order_items` is edited.

### 9.2. Refreshing and Version Requirements

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY order_summary_mv;
```

In PostgreSQL, `CONCURRENTLY` requires the materialized view to be populated and have **at least one qualifying unique index using ordinary columns covering all rows**; unique indexes with expressions or partial conditions do not qualify. In the example, `uq_order_summary_mv_order` satisfies that requirement.

Remember:

- A materialized view **is not an incrementally auto-updating per-row cache** across `INSERT/UPDATE/DELETE`s. `REFRESH` recomputes data from the defining query at a cost proportional to dataset size.
- `CONCURRENTLY` avoids blocking read queries the way regular refreshes do, yet **does not mean refreshes are free of CPU/I/O, locking, or limits**.
- Only one concurrent refresh can run at a time on the same materialized view; plan schedules, error handling, resources, and lag.
- Refreshing every few seconds over massive row counts may cost too much; an incrementally updated projection may fit better.
- Do not place `REFRESH MATERIALIZED VIEW CONCURRENTLY` inside an application transaction holding locks on business data without understanding DBMS version execution restrictions and operational effects.

### 9.3. When Are Materialized Views Useful?

- Periodic reports, grouped statistics tables, or dashboards without real-time requirements.
- Stable aggregation formulas, modest source size, or sufficient resources for refreshes.
- Lag between refreshes aligns with the contract.
- Ability to schedule, track refresh durations, and alert on job failures.

If the SLO is "every order line edit must appear within 100 ms," scheduled full refreshes are usually **not** the preferred option.

## 10. Option C: In-Transaction Updated Projection Table

If a screen needs derived totals synchronized with every source change **immediately on commit**, a summary table can be maintained in **the same transaction**.

```sql
CREATE TABLE order_summary_sync (
    order_id BIGINT PRIMARY KEY
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_count INTEGER NOT NULL DEFAULT 0
        CHECK (line_count >= 0),
    items_subtotal_vnd NUMERIC(18,0) NOT NULL DEFAULT 0
        CHECK (items_subtotal_vnd >= 0),
    source_version BIGINT NOT NULL CHECK (source_version >= 1),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

**This is only the projection schema**; it does not auto-sync. Ensure **every operation changing order lines** updates the projection in the same transaction, or use controlled triggers/procedures.

### 10.1. Atomic Line Addition and Projection Update

Assume the app already created an `order_summary_sync` row for the order with `line_count=0` and `items_subtotal_vnd=0`, plus source version. When adding a new line:

```sql
BEGIN;

-- Ensure transactions updating the same order follow lock ordering.
UPDATE orders
SET source_version = source_version + 1
WHERE order_id = $1;

INSERT INTO order_items
    (order_id, line_no, product_code, quantity, unit_price_vnd)
VALUES ($1, $2, $3, $4, $5);

UPDATE order_summary_sync
SET line_count = line_count + 1,
    items_subtotal_vnd =
        items_subtotal_vnd + $4 * $5,
    source_version = (
        SELECT source_version FROM orders WHERE order_id = $1
    ),
    updated_at = now()
WHERE order_id = $1;

-- Verify projection UPDATE affected exactly one row.
-- If projection is missing or any statement errors, ROLLBACK.
COMMIT;
```

The example uses driver bind parameters `$1..$5`, not an unbound standalone SQL script. Real systems need a **synchronous projection initialization flow on order creation** and full write-path encapsulation in APIs/procedures so nothing is skipped.

**Why be careful?**

- `INSERT` line succeeds yet `UPDATE` total fails: the transaction must roll back both.
- Anyone writing `order_items` directly without updating the summary causes source and copy to diverge.
- Editing `quantity`, changing `unit_price`, deleting lines, or moving order statuses require matching recomputation or delta logic.
- Concurrent transactions editing the same order need explicit locking; e.g., updating the `orders` row first serializes mutations **when all writers follow the same convention**.
- Retrying the same request after a timeout without idempotency can double-add totals even when each transaction is atomic.
- If lines can be refunded/discounted, never assume subtotals only increase.

**Synchronous writes buy freshness at the cost of write latency and tighter coupling across update paths.** If many lines update one hot order's summary concurrently, the summary row can become a contention point.

### 10.2. Triggers or Service Code?

| Maintenance approach | Advantages | Risks |
|---|---|---|
| Service using unified transaction | Clear business logic in one place, pairs easily with events/outbox | Any writer bypassing the service can cause total drift |
| Stored procedure | Can restrict direct table writes and bundle operations | Requires SQL deployment/versioning workflows |
| Trigger on `order_items` | Covers multiple DB write paths atomically in transaction | Hidden write cost; harder batch/UPDATE/DELETE handling, recursion, locking, and testing |
| Full-table recompute job | Simple to check/repair drift | Does not provide immediate consistency if run only periodically |

Do not add only an `AFTER INSERT` trigger and declare synchronization complete: **`UPDATE quantity`, `UPDATE order_id`, `DELETE`, unit price edits, bulk imports, and rollbacks** all require full policy and testing.

## 11. Option D: Asynchronous Projection, Outbox, and CDC

High-read systems can decouple the **transactional path** from the **read path**. After `orders/order_items` changes commit, a mechanism ships changes to a worker updating `order_summary_async`.

```mermaid
flowchart LR
    A["Order write API"] --> B[("Source PostgreSQL<br/>Orders + Items")]
    B --> C[("Same-tx Outbox<br/>or CDC from WAL")]
    C --> D["Message broker / worker"]
    D --> E[("OrderSummaryAsync<br/>projection")]
    E --> F["List / dashboard API"]
    D --> G["Retry / dead-letter<br/>monitoring"]
    B --> H["Source reconciliation"]
    E --> H
```

This flow lets the projection adopt schemas/indexes tailored to specific queries. In return, copies have **lag**, and the entire synchronization pipeline becomes part of the product you operate.

### 11.1. The Dual-Write Trap

Do not assume this design is safe:

```text
1. COMMIT order update to database A.
2. Send message to broker B.
```

If the process crashes after step 1 and before step 2, the DB changed while **the message can be lost**. Reversing the order—sending before commit—is also risky: consumers can act on events from transactions that ultimately roll back.

**Transactional outbox** is one approach: write the business mutation and an `outbox` row **in the same transaction** on one database, with a worker publishing outbox rows to the broker. Another approach is CDC from transaction logs/WAL with offset tracking and error handling. Neither removes the need for idempotency, ordering, retries, and reconciliation.

### 11.2. Outbox Table Example

```sql
CREATE TABLE order_outbox (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    source_version BIGINT NOT NULL CHECK (source_version >= 1),
    event_type TEXT NOT NULL
        CHECK (event_type IN ('order_changed')),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    UNIQUE (order_id, source_version)
);
```

A source change increments `source_version` and inserts an event:

```sql
BEGIN;

-- Mutations to order_items/orders execute
-- inside the same transaction, before or after the next command
-- according to the designed locking protocol.

UPDATE orders
SET source_version = source_version + 1
WHERE order_id = $1
RETURNING order_id, source_version;

-- Service grabs the RETURNING version and writes outbox,
-- still inside the same transaction.
INSERT INTO order_outbox (order_id, source_version, event_type)
VALUES ($1, $2, 'order_changed');

COMMIT;
```

`$2` here is the version returned from `UPDATE ... RETURNING`, not a pre-guessed number. The example illustrates coordinating statements via a driver, not an unparameterized standalone script.

**Operational condition:** every path mutating subtotal must increment version and create an outbox record in the same transaction; the worker must reliably publish events and save progress after broker acknowledgment. Marking `published_at` reflects only a publishing step; **it does not prove consumers have updated projections**.

### 11.3. Events Can Arrive Repeatedly or Out of Order

Brokers/workers may apply **at-least-once** delivery: events redeliver if acknowledgments are uncertain. One event may be processed multiple times. Blindly executing `subtotal = subtotal + delta` without deduplication corrupts copies.

Similarly, source events version 3 and version 4 may arrive in order **4 then 3** if ordering guarantees are lacking. Re-applying a version 3 snapshot after version 4 regresses the projection.

One strategy is having **the projection store processed versions** and accepting only newer source snapshots:

```sql
CREATE TABLE order_summary_async (
    order_id BIGINT PRIMARY KEY,
    line_count INTEGER NOT NULL CHECK (line_count >= 0),
    items_subtotal_vnd NUMERIC(18,0) NOT NULL
        CHECK (items_subtotal_vnd >= 0),
    source_version BIGINT NOT NULL CHECK (source_version >= 1),
    refreshed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

If the worker builds a **consistent snapshot** of `order_id`, `line_count`, `items_subtotal_vnd`, and `source_version`, it can upsert:

```sql
INSERT INTO order_summary_async (
    order_id, line_count, items_subtotal_vnd, source_version, refreshed_at
)
VALUES ($1, $2, $3, $4, now())
ON CONFLICT (order_id) DO UPDATE
SET line_count = EXCLUDED.line_count,
    items_subtotal_vnd = EXCLUDED.items_subtotal_vnd,
    source_version = EXCLUDED.source_version,
    refreshed_at = EXCLUDED.refreshed_at
WHERE order_summary_async.source_version < EXCLUDED.source_version;
```

Because older-version records **cannot overwrite** newer versions, this helps against out-of-order events or replays. However:

- **Do not apply this blindly to individual increment/decrement deltas** lacking dedup/ordering controls. In the example, events trigger workers to **recompute a full snapshot** or carry a version-accurate snapshot.
- `source_version` must increment on **every mutation affecting projection values**, skipping no update paths.
- Reading `version=5` and line items from different snapshots yields wrong version 5 figures. Compute inside a consistent SQL snapshot/transaction and understand your isolation level.
- A newer version does not prove the calculation formula is bug-free. Reconcile periodically.
- If a worker recomputes from source after receiving event version 3 while the source already moved to version 5, the worker must write **the version of the snapshot it actually read**, never labeling version 5 data with version 3.

### 11.4. Read Paths Need Stale-Data Policies

Options include:

- Allowing approximate displays with an "updated at ..." label.
- After an edit, reading directly from the source for that user until the projection catches up.
- If projection lag exceeds thresholds, temporarily falling back to the primary source for critical queries.
- For dashboards, showing a watermark "Data through 10:05:00" and noting reports may see late-arriving data.
- For locking money/inventory, **never use** async projections without equivalent strong guarantees.

**Reading from a projection is a product with its own consistency contract**, not an invisible drop-in replacement for the source.

## 12. Measuring Freshness: Commit Time, Application Time, Watermarks

Do not measure only "worker speed." A useful measure is:

\[
\text{lag of a change}
= t_{\text{projection applied}}
- t_{\text{source commit}}
\]

In practice, account for **clocks, how commit times are recorded, and clock skew across machines**; logs across two services may use different clocks. With reliable **watermarks/offsets**, you can measure progress distance or the age of the last applied change.

### 12.1. Different Lag Metrics

- **Delivery lag:** from source commit until broker receives event.
- **Processing lag:** from broker until worker completes processing.
- **End-to-end visibility lag:** from source commit until copy is written and visible to readers.
- **Backlog:** count of unprocessed events or offset lag.
- **Max observed lag:** peak value in a window; outlier-sensitive yet important for alerting.
- **Stale-read ratio:** proportion of projection reads lagging behind source per defined criteria.

**p99 lag ≤ 5 s** does not guarantee **100% of records** update within 5 seconds. If business rules impose a hard cap, define fallback behavior and track breaches.

### 12.2. Monitor Correctness Independently of Freshness

A copy can **catch up on version** yet still be wrong due to a calculation bug or incomplete event payload. Reconciliation must compare source-derived values against the projection on matching versions or at a consistent checkpoint.

For money, small rounding variances are not automatically acceptable. When totals are exact `NUMERIC` in VND, the target is typically **exact match** per defined formula and scope. For floating-point telemetry, error tolerances may differ.

## 13. Reconciling to Know Whether Projections Are Accurate

Suppose `order_summary_async` has been populated with rows. Source data can be recomputed to catch discrepancies:

```sql
WITH canonical AS (
    SELECT
        o.order_id,
        o.source_version,
        COUNT(oi.line_no)::INTEGER AS line_count,
        COALESCE(
            SUM(oi.quantity * oi.unit_price_vnd), 0
        ) AS items_subtotal_vnd
    FROM orders AS o
    LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
    GROUP BY o.order_id, o.source_version
)
SELECT
    c.order_id,
    c.source_version AS source_version_now,
    p.source_version AS projection_version,
    c.line_count AS source_lines,
    p.line_count AS projected_lines,
    c.items_subtotal_vnd AS source_subtotal,
    p.items_subtotal_vnd AS projected_subtotal
FROM canonical AS c
LEFT JOIN order_summary_async AS p
    ON p.order_id = c.order_id
WHERE p.order_id IS NULL
   OR c.source_version IS DISTINCT FROM p.source_version
   OR c.line_count IS DISTINCT FROM p.line_count
   OR c.items_subtotal_vnd IS DISTINCT FROM p.items_subtotal_vnd
ORDER BY c.order_id;
```

This is an **illustrative audit query**:

- Missing projection rows are surfaced.
- Version differences may reflect **valid lag**, not necessarily bugs.
- Value mismatches when versions match strongly indicate miscalculation or lost sync.
- If other transactions mutate data during the scan, consider snapshot/isolation levels and watermarks to prevent false alerts.
- On tens of millions of orders, do not continuously run heavy full scans on production; reconcile by partition, ID range, representative sampling, or run against an appropriate replica.

### 13.1. "Normal Lag" vs. "Persistent Drift"

If the source is at version 8 and the projection sits at version 7 for 300 ms post-commit, that can align with a 5-second contract. If it remains at version 7 after 10 minutes, that **violates the contract**, even if monetary totals happen to match by coincidence.

A reconciliation report should classify at minimum:

1. **Missing:** no projection row exists.
2. **Stale:** projection version lags source, within or beyond threshold.
3. **Value mismatch at same version:** values disagree despite matching versions.
4. **Orphan/unexpected:** projection has a row missing from source (if deletions exist).
5. **Unverifiable:** insufficient old data/versions for automated verification.

### 13.2. Backfill and Drift Repair

A projection should support **deletion and rebuild from source** or safe backfill repairs, depending on operational needs. While a backfill runs, new events keep arriving; versions/offsets prevent old backfill data from **overwriting** newer updates.

Never run `TRUNCATE projection; INSERT SELECT ...` directly on live serving tables without a plan: users experience missing data during the gap. Use staging tables, versioned switching, or regional backfills followed by controlled read cutovers.

## 14. Designing Fair Experiments: Baseline, Candidate, Workload

To conclude denormalization helps, compare under **identical workloads, data, and conditions**.

### 14.1. Three Configurations to Measure

- **A — Normalized baseline:** current SQL, current indexes.
- **B — Optimized normalized:** fixed pagination, removed excess `JOIN`s, proper indexes, batched queries, updated statistics.
- **C — Denormalized:** selected projection/materialized view/cache; including **creation and maintenance costs**.

Comparing only A against C very likely overlooks the **lower-risk** option B.

### 14.2. Keep Test Conditions Consistent

| Control variable | Why |
|---|---|
| Data volume | Queries over 1,000 orders behave completely differently from 10 million orders |
| Line-count distribution per order | A few huge orders can dominate p99 |
| Per-customer/tenant query skew | Large tenants have different selectivity and cardinality |
| Read/write ratio and bursts | Projections can slow writes under heavy mutation bursts |
| Hardware, CPU, RAM, storage, connection pools | Avoid comparing measurements from different environments |
| Warm/cold cache state | Warm caches easily mask I/O bottlenecks |
| Update/delete/refund scenarios | Measuring reads alone ignores consistency costs |
| Measurement window and sample size | p99 over a few dozen requests is unreliable |
| Query plans and actual rows | Verify what drove the observed improvement |
| Lag/drift metrics | A "fast" option serving stale data is not equivalent |

Never push machines to complete saturation and use saturated p99 figures to pick winners for normal hours. Measure **both normal and peak loads**, noting where degradation begins.

### 14.3. Where to Pull Metrics From?

In PostgreSQL, use:

- `EXPLAIN (ANALYZE, BUFFERS)` to inspect individual representative queries.
- `pg_stat_statements` (when configured/enabled) for frequency, total time, and behavior of common SQL statements.
- PostgreSQL stats views and monitoring for CPU, I/O, checkpoints, locks, caches, and WAL.
- API tracing/metrics to measure **end-to-end latency**, including network, app, pools, and serialization.
- Broker/worker metrics for backlogs and commit-to-projection latency.
- Reconciliation queries to measure data quality.

A quick `EXPLAIN ANALYZE` does not replace measuring **endpoint p95/p99** under load; a quick API test does not explain the query planner. Both perspectives complement each other.

## 15. Example Metric Set: Should You Pick a Summary Table?

Suppose a team tests a workload on **12 million orders**, **45 million order lines**, and target load of **300 list views/s** and **30 line edits/s**. They set targets:

- List reads: p95 ≤ **100 ms**.
- Line insert/edit writes: p95 ≤ **100 ms**.
- If async projection: p99 lag ≤ **5 s**.
- Zero unexplained value discrepancies on same-version reconciliation.

**The table below contains HYPOTHETICAL lesson numbers, not real benchmark results.**

| Metric | A: Initial SQL | B: SQL + index + pagination | C: Async projection |
|---|---:|---:|---:|
| List p50 | 90 ms | 42 ms | 24 ms |
| List p95 | 230 ms | 112 ms | 58 ms |
| List p99 | 510 ms | 260 ms | 145 ms |
| Line edit p95 | 38 ms | 43 ms | 48 ms |
| Source DB CPU at peak | 77% | 65% | 55% |
| Extra projection storage | 0 | 0* | +18 GB |
| p99 visibility lag | 0† | 0† | 3.2 s |
| Extra operational cost | Low | Low–medium | Worker, broker, reconciliation |
| Read p95 meets 100 ms? | No | No | Yes |
| Write p95 meets 100 ms? | Yes | Yes | Yes |
| p99 lag meets 5 s? | N/A | N/A | Yes in test |

*Note:* Option B may require **extra index storage**; "0" here only means no separate projection table, not zero storage growth. Symbol † indicates direct source reads inside the same database have no **projection sync lag**; still account for transaction isolation, observation point, and replicas if present.

### 15.1. How to Read the Numbers

- A misses the read target.
- B improves substantially without adding an async pipeline, yet p95 = 112 ms **still exceeds** 100 ms.
- C hits p95 = 58 ms, writes stay under 100 ms, and test p99 lag stays under 5 s.
- C adds 18 GB storage, workers, outbox/CDC, lag dashboards, replay capabilities, and recovery cost.

If **the screen is strictly for quick browsing and accepts lagging copies**, C is a viable candidate. If **totals decide payment gateway calls**, C being faster **is insufficient**, because that operation's consistency contract may prohibit lagging data. You can use **C for list screens** and **B/source** for payment steps.

### 15.2. Never Turn One Benchmark into Eternal Truth

Remaining checks needed:

- Trial counts, run-to-run variance, and p99 under high load.
- Lag behavior when consumers slow down or brokers pause.
- How long backfilling 12 million orders takes.
- Testing a tenant with far more lines than average.
- Testing concurrent writes, order edits/deletions, and refund events.
- Testing operational overhead of +18 GB, retry counts, and recovery times.
- Tracking post-deployment metrics to spot workload shifts.

**An optimization built on today's data needs a plan for re-evaluation when data and workloads shift.**

## 16. Two-Gate Decision Making: Correctness First, Performance Second

Rather than subjective scoring, split the decision process into **two mandatory gates**.

### Gate 1 — Correctness and Operability

An option advances only if:

1. Authoritative sources and formulas are defined.
2. All write paths capable of mutating the copy are mapped.
3. Consistency contracts exist per data-usage scenario.
4. Handling exists for lag, disconnects, and duplicate/out-of-order events.
5. Reconciliation and rebuild/rollback paths exist.
6. Tests cover transactions, deletes/edits, late data, and edge states.
7. Security, access control, and data retention mandates are satisfied.
8. Added operational costs have clear ownership.

**If Gate 1 fails, never choose an option merely for low read p95.**

### Gate 2 — Measured Benefit

Once correctness is guaranteed by contract, evaluate:

- Does the optimized normalized option already meet SLOs?
- How much does the projection improve p95/p99 and peak load?
- How much do writes, WAL, storage, backups, and backfills increase?
- How many users/operations genuinely benefit?
- Can query counts be reduced via pagination/indexes without copies?
- Does the change increase incident resolution time or complicate rollbacks?

A reasonable conclusion may be:

- **Stay normalized:** when queries meet SLOs or reads require live accuracy.
- **Add indexes / optimize SQL:** when gains suffice with minimal risk.
- **Add synchronous table:** when fast reads are needed and in-transaction updates are viable at acceptable write cost.
- **Add async projection / materialized view:** when reads tolerate controlled lag and workloads justify sync costs.

## 17. Pitfalls in Real Systems

### 17.1. Non-Atomic Dual Writes

The app updates `orders` then sends to cache/search; if step two fails, data diverges. Use outbox/CDC or reliable consistency mechanisms rather than assuming two calls succeeding "most of the time" is safe.

### 17.2. One Source Change Affecting Many Projections

Renaming a customer can affect every order if `order_summary` holds the **current** name. One rename can force updating thousands/millions of projections. If orders need the **recipient name at purchase time**, that is a historical snapshot and should not change with new names.

Separate `customer_name_current` (current copy needing invalidation) from `recipient_name_at_purchase` (time-stamped historical data). Avoid overloading one column with both meanings.

### 17.3. Write Costs Exceeding Read Benefits

A daily summary table can see many transactions concurrently updating one "today's revenue" row, causing lock contention. Trying to speed up reads can end up slowing all sales transactions. Consider sharded/partitioned/batched aggregations or async updates, while reviewing consistency contracts.

### 17.4. Event Published Yet Projection Unapplied

Outbox `published_at` differs from consumer-applied status. Monitor **publish**, **receive**, **process**, and **reconcile** stages rather than taking a published timestamp as end-to-end proof.

### 17.5. Formula Drift Rather Than Lag Drift

If one service sums `quantity × unit_price`, another adds shipping fees, and another subtracts discounts, tables update quickly yet disagree because of **conflicting formulas**. Clarify metric names, units, rounding, and formula versions.

### 17.6. Ignoring Refunds, Adjustments, and Late-Arriving Data

A delta addition running only on line `INSERT` while skipping `UPDATE/DELETE`, refunds, or cancellations causes permanent drift. Every event type affecting a metric needs an explicit impact map.

### 17.7. Caches Without Miss/Fallback Paths

When caches expire or workers go down, APIs may not know whether to read the source or return "updating." Every copy needs clear **cache miss, stale value, timeout, retry, and circuit-breaker** policies.

### 17.8. Confusing Real Data with Synthetic Test Numbers

When building dashboards, never feed hypothetical tutorial numbers as production benchmarks. Record timestamps, environments, code/schema versions, hardware specs, and measurement methodology before deciding.

## 18. Safe Phased Rollout Plan

An async projection rollout path can look like:

```mermaid
flowchart TD
    A["Measure baseline & lock SLOs"] --> B["Design source + data contract"]
    B --> C["Create projection & reconciliation"]
    C --> D["Checkpointed backfill"]
    D --> E["Dual read / shadow comparison<br/>not used for business decisions"]
    E --> F{"Accurate + fast enough + lag within target?"}
    F -->|No| G["Fix formula/sync, or rollback"]
    G --> E
    F -->|Yes| H["Canary reads for small group"]
    H --> I["Gradual expansion & monitoring"]
```

### 18.1. Pre-Deployment

- Lock authoritative sources, column meanings, and metric definitions.
- Set read/write SLOs and lag limits per business flow.
- Build baseline and reconciliation queries on scaled datasets.
- Map all `INSERT/UPDATE/DELETE` paths, refunds, order statuses, and late events.
- Set alerts for consumer backlogs, failed events, and mismatches.
- Prepare read-path rollback back to source.

### 18.2. Shadow Reads

Have the application **read both source and projection while returning only source results** during a phase. Compare taking versions/watermarks into account:

- If the projection lags acceptably per contract, mark as **valid stale**, not a bug.
- If both share the same version yet values differ, investigate.
- Measure dual-read overhead so shadow reads do not overload the source.

### 18.3. Canary and Expansion

- Shift only a small percentage of users/tenants to read projections.
- Monitor p95/p99, error rates, lag, CPU/I/O, fallbacks, and drift.
- If metrics exceed limits, **switch the read path back to source** per plan.
- Expand scope only once metrics stabilize; do not immediately delete old read paths needed for verification.

### 18.4. Rollback Must Be a Real Operational Action

A "disable projection" feature flag works only if the source can absorb traffic once re-enabled. Test **fallback load capacity**, because everyone snapping back to source simultaneously can create spikes.

Rollback does not necessarily mean **dropping projection tables**, especially when needed for forensics or reconciliation data. Separate **reverting to the right read path** from **cleaning up resources** on a schedule.

## 19. Decision Examples by Scenario

### Scenario A — Slow Order List, Payment Must Be Live-Accurate

- Order list displays 20 most recent orders with estimated totals.
- Payment requires exact values matching transaction-finalized data.
- Optimized normalized SQL still exceeds p95 target.

**Approach:** Build an async projection for the **list**, while **payment** reads authoritative data or transaction-protected totals. Two read paths hold different contracts.

### Scenario B — Yesterday's Report Runs Once Daily

- Report needs complete numbers by 07:00.
- Late data or post-cutoff refunds may arrive.
- Data volume is large, yet read only post-batch.

**Approach:** Use a daily summary table or scheduled materialized view with **watermarks, data versions, time zones, revenue definitions, and prior-period adjustment workflows**. No need to update dashboards within milliseconds on every event when business does not require it.

### Scenario C — Small System, One Thousand Orders

- Order list p95 is 18 ms.
- Order write p95 is 14 ms.
- No load issues; indexes suffice.

**Approach:** Keep the normalized source. Adding workers, cache tables, and event pipelines now introduces risk and cost without measurable gain.

### Scenario D — App Needs Full-Text Search

- Must search product names, notes, and freeform attributes with ranking.
- Transactional DB is not optimized for that query style.
- Search results allow disclosed update lag.

**Approach:** Use a dedicated search index. This is a specialized copy for a **different query goal**, not a claim that all transactional data should be denormalized into search documents.

### Scenario E — Showing "Ready-to-Sell" Inventory Counts

- Must prevent overselling during stock reservations.
- Stock cache is fast yet updates slowly.

**Approach:** Never use lagging cache figures as the final gate for reserving/selling stock. Use appropriate transactional sources/workflows for allocation, while caches can display estimates clearly labeled if product allows.

## 20. Applied Exercises with Answers

### Exercise 1 — Should We Add a Summary Table?

A store has 20,000 orders; after adding indexes, the list query hits p95 = 30 ms against a 100 ms SLO. Should we build an async projection pipeline now to have a "more modern architecture"?

**Answer:** No measured justification. Keep the normalized model, monitor workload, and build projections only when specific consistency/performance needs outweigh costs.

### Exercise 2 — Per-Flow Consistency

Two features use `items_subtotal_vnd`: staff order lists tolerate 5-second lag, while confirming payable amounts does not. Is sharing one async projection safe for both?

**Answer:** No. Async projections can suit list displays, whereas amount confirmation must read source data or transaction-protected mechanisms.

### Exercise 3 — Historical Snapshots vs. Current Copies

`order_items.unit_price_vnd` is purchase price; `products.current_price_vnd` is current selling price. Are two monetary columns "bad redundancy" so one should be deleted?

**Answer:** No. The two columns express **two different timestamps/semantics**. Historical orders must retain finalized prices.

### Exercise 4 — Picking Measurement Metrics

The dev team says: "Query dropped from 200 ms to 80 ms." What follow-up questions should be asked before approving denormalization?

**Answer:** p95/p99 or a single run? Same dataset and load? Were indexes already tuned? What about write cost, storage, lag, drift, and recoverability? Does it meet business SLOs?

### Exercise 5 — Counting Children After `LEFT JOIN`

An order has zero lines. Why might `COUNT(*)` after `LEFT JOIN order_items` equal 1, while `COUNT(oi.line_no)` equals 0?

**Answer:** `LEFT JOIN` keeps one row representing the order with `NULL` child columns. `COUNT(*)` counts that row, while `COUNT(oi.line_no)` counts only non-`NULL` line values.

### Exercise 6 — Dual-Write Trap

A service commits an `orders` mutation and crashes before sending the message. What is the consequence and one fix?

**Answer:** The projection misses the change and stays stale indefinitely. Use transactional outbox in the same transaction, or reliable CDC with offset management, retries, and reconciliation.

### Exercise 7 — Out-of-Order Events

A projection is at version 9, then receives a version 8 snapshot. May it overwrite?

**Answer:** No. When using monotonically increasing versioned snapshots, `UPSERT` should apply only newer versions. Ensure versions bind to consistent source snapshots.

### Exercise 8 — Idempotency

A worker receives the same "subtotal +100000" event twice. If it adds twice, what happens?

**Answer:** Total is inflated by 100000. Deduplicate by event ID in the same transaction, or design conditional versioned snapshot updates instead of arbitrary delta additions.

### Exercise 9 — What Counts as Acceptable?

A projection achieves 40 ms read p95 yet 12-second p99 lag, against a 5-second lag SLO. Does it pass hypothetical deployment gates?

**Answer:** No. Read latency passes, yet the freshness contract fails. Tune the pipeline, add fallbacks, or formally adjust architecture/SLOs via business sign-off.

### Exercise 10 — Fair Baseline Comparison

Option A is unindexed SQL at 300 ms p95; C is a summary table at 50 ms p95. Can we conclude denormalization is optimal?

**Answer:** Not yet. Measure B — reasonably tuned normalized SQL with indexes, pagination, and N+1 fixes; also measure C's write cost and freshness.

### Exercise 11 — Drift at Matching Version

Canonical has version 12, subtotal 950000; projection also has version 12, yet subtotal 900000. Is this merely valid lag?

**Answer:** Cannot be explained by **version lag** since versions match. This indicates a formula/sync/backfill bug or a write path that forgot to increment version. Inspect on a consistent snapshot and fix the faulty source.

### Exercise 12 — Aggregating Two 1:N Relations

An order has 3 order lines and 2 payment attempts. Joining both child tables before summing line amounts poses what risk?

**Answer:** Produces 3 × 2 = 6 rows; line amounts get doubled. Aggregate `order_items` by `order_id` first before joining payments, or write queries avoiding row multiplication.

### Exercise 13 — Materialized View

A materialized view refreshed at 10:00; a new order arrives at 10:01. Does querying the view at 10:02 automatically show the new order?

**Answer:** No. Materialized views reflect only the most recent refresh until successfully refreshed again.

### Exercise 14 — During Rollback

Canary enables a projection for 5% of views, then consumer lag spikes and rows disagree at matching versions. What is the first read-path action?

**Answer:** Per runbook, shift affected traffic to a safe source/fallback read path, mark data stale, or pause features depending on the projection; simultaneously investigate and reconcile. Do not arbitrarily delete diagnostic data.

### Exercise 15 — Large Data and Cost

Reads are 40 ms faster, yet the derived table adds 500 GB, write p95 breaches SLO, and backfills take days. Should you decide solely on read speed?

**Answer:** No. Weigh user goals, write capacity, storage, backup/rebuild, operational costs, and consistency contracts. A read gain may not justify the trade-off.

## 21. Pre-Decision Design Review Checklist

Before approving denormalization, verify:

1. **Which fields are source data, and which are derived?** Who owns the formula?
2. **Which operations does the copy serve?** Lists, details, search, dashboards, or transactional decisions?
3. **How much lag can that operation tolerate?** Does it need read-your-writes or immediate post-commit consistency?
4. **Is there a source-read fallback if the projection fails/lags?**
5. **Have normalized baselines and tuned normalized options been measured?**
6. **Are specific SLOs set with p95/p99, throughput, load, and measurement windows?**
7. **Have write costs, CPU, I/O, storage, locks, and WAL been measured?**
8. **Are updates planned for every INSERT, UPDATE, DELETE, and edge state?**
9. **Does the copy update synchronously or asynchronously?** What are failure and rollback models?
10. **If async, can events duplicate or arrive out of order?** How do dedup, versions, checkpoints, and retries work?
11. **Are there reconciliation queries by source version/watermark?** Who handles mismatches?
12. **Can the projection be rebuilt from source?** How do backfills handle concurrent new events?
13. **Do reports properly define units, timestamps, statuses, refunds, and exchange rates?**
14. **Have shadow reads, canaries, and rollbacks been tested under realistic load?**
15. **Do dashboards/alerts, runbooks, and long-term operational ownership exist?**
16. **Have permissions, personal data, retention, and copy deletion been audited?**
17. **If workloads change, what criteria trigger re-evaluating the decision?**

## 22. Core Takeaways

**Denormalization is an intentional optimization choice, not a reflex upon seeing `JOIN`.** A summary table, materialized view, cache, or projection can lower read costs, yet introduces new questions: which data is authoritative, how fresh is the copy, who updates it, how is drift caught, and how are errors handled?

When evaluating a design, follow this order:

1. **Define correctness and consistency** for every business operation.
2. **Measure** timing, load, queries, and costs of the normalized model first.
3. **Optimize existing reads** via SQL, indexes, pagination, and sound query structure.
4. **Add redundant data only** when measured gains exceed risks/costs and reliable sync mechanisms exist.
5. **Re-verify** via reconciliation, fair benchmarks, canaries, and post-deployment monitoring.

In **DATABASE_FUNDAMENTALS**, this connects knowledge of **normalization, keys/constraints, SQL, transactions, concurrency, indexes, relational/non-relational DBMSs, and data warehouse operations** into an explainable, verifiable architectural decision: **correctness first, empirical speed second, and operable when incidents happen**.
