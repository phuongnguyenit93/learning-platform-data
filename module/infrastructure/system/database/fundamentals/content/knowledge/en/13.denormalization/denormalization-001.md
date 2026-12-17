# What Is Denormalization and When Should It Be Considered

An e-commerce system initially stores **customers**, **orders**, and **order line items** in separate tables. This structure gives each piece of information a clear place to be managed, but an analytics page might have to `JOIN` multiple tables, compute `SUM` over millions of rows, and return results every time a user opens the page. If an aggregate table already stores revenue per customer, read operations can be simpler — in return, the system must ensure that the aggregate table does not become incorrect when new orders arrive, orders are canceled, quantities are edited, or refunds occur.

That is why **denormalization** is considered in data design. Denormalization is not ignoring schema quality; it is **deliberately introducing redundant data or precomputed data to serve a specific access pattern**, while accepting and managing the synchronization cost.

This lesson belongs to the **Denormalization** chapter of the **DATABASE_FUNDAMENTALS** module. The content connects directly to relational and non-relational models, normalization, SQL, keys, constraints, transactions, concurrency, indexes, and data warehouse operations.

## 1. Learning Objectives

After this lesson, learners can:

1. Define denormalization and distinguish it from normalized relational design.
2. State common techniques: **attribute duplication**, **storing computed results**, **summary tables**, **materialized views**, and **dedicated read models**.
3. Analyze trade-offs between read speed, write cost, storage capacity, consistency level, and operations.
4. Identify the difference between a **copy of current information** and a **historical value with its own semantics**.
5. Build a PostgreSQL example from normalized tables to summary tables and pre-stored values.
6. Propose update mechanisms, reconciliation testing, and data lag monitoring.
7. Decide **when to** and **when not yet to** denormalize based on queries and actual metrics.

## 2. What Is Denormalization?

**Normalization** is the process of organizing data based on keys, relations, and functional dependencies to reduce unnecessary redundancy and limit anomalies when inserting, updating, or deleting. For example, department names are stored in the `departments` table; the `employees` table only keeps `department_id` as a foreign key.

**Denormalization** is **intentionally maintaining a data representation that has been duplicated, combined, or precomputed from other information**, usually so that certain queries do not have to combine or recompute the entire data source.

For example, with normalized tables:

```text
CUSTOMERS(customer_id, full_name)
ORDERS(order_id, customer_id, status)
ORDER_ITEMS(order_id, line_no, quantity, unit_price)
```

We can also create:

```text
CUSTOMER_PAID_METRICS(
    customer_id,
    paid_order_count,
    paid_amount,
    refreshed_at
)
```

The data in `CUSTOMER_PAID_METRICS` **can be computed** from `ORDERS` and `ORDER_ITEMS`. Therefore, it creates a **derived copy** that needs refreshing. Without managing the update process, the summary table might report that a customer paid for 2 orders while the source tables only have 1 valid order left.

> **Key takeaway:** Denormalization is a **deliberate trade-off** to optimize access; it does not automatically make data more accurate, nor does it guarantee faster queries in every situation.

### Denormalization Does Not Mean "Dropping Foreign Keys"

Creating a precomputed column or a summary table **does not require** deleting `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, or the constraints protecting the source data. In many systems, transaction write tables remain normalized and retain full constraints; only the **read model** is denormalized.

Conversely, a schema with many columns and missing foreign keys does not automatically become a "good denormalized design." Missing constraints may simply be a **loose design**.

## 3. Three Easily Confused Concepts

| Concept | Example | Must be synchronized when the source value changes? |
|---|---|---|
| **Source of truth** | `customers.full_name` is the current profile name | This is the authoritative place for updates |
| **Maintained current copy (*derived copy*)** | `orders.cached_customer_name` must always reflect the current name | **Yes**, if committed to always reflecting the new name |
| **Historical/snapshot value with its own semantics** | `orders.recipient_name_at_purchase` is the recipient name at order placement | **Do not auto-update** when the customer changes their profile name |

Both duplicated columns and snapshots may look identical in initial data, but their **update rules are completely different**.

For example: customer An changes their profile name to An Nguyễn.

- If the legacy order UI must display the **current profile name**, the copy `cached_customer_name` needs to be updated accordingly.
- If the legacy order must preserve the **recipient name recorded at the time of ordering** for delivery or legal reconciliation, `recipient_name_at_purchase` **should not be updated** just because the customer profile changed.

Therefore, one cannot assume every column with identical content across tables is "bad redundant data." You must determine the **semantics and effective point in time** before deciding to normalize or denormalize.

## 4. Why Can Denormalization Improve Queries?

In a normalized schema, a query may need to:

- Join multiple tables with `JOIN` to fetch attributes from related entities.
- Aggregate large numbers of rows using `COUNT`, `SUM`, `AVG`, or `GROUP BY`.
- Perform repeated calculations on the same infrequently changing dataset.
- Read across multiple partitions, systems, or services before returning results.
- Query the same reporting structure repeatedly with low-latency requirements.

Denormalization can turn a complex query into **looking up a single row or a small set of precomputed rows**. However, to create and maintain those rows, the system must **do extra work when data changes**, or accept a window of stale results.

### Data Path Illustration

```mermaid
flowchart TD
    W["Order write command"] --> S["Normalized transaction tables"]
    S --> Q["Direct query: JOIN + GROUP BY"]
    S --> U["Update/sync read representation"]
    U --> D["Aggregate table or materialized view"]
    D --> R["Short and targeted read query"]
    Q --> C["User result"]
    R --> C
```

Both query paths can coexist. For example, financial transaction reports requiring exact numbers at cutoff time will read from the source data or an aggregate guaranteed consistent by design; a dashboard updated every minute can accept a small, clearly disclosed lag.

## 5. Common Types of Denormalization

### 5.1. Duplicating Attributes to Avoid Reading Additional Tables

For example, the `orders` table adds `customer_display_name_cached` so the order list does not have to join `customers` solely to fetch the display name.

**Potential benefit:** reduces some lookups or join queries under a specific access pattern.

**Cost:** when a customer changes their name, the copy must be updated across many orders or accept delayed display-name updates. If a customer has millions of orders, bulk updates can be very expensive.

Do not assume a simple primary-key `JOIN` is a bottleneck. Check indexes, execution plans, and metrics first.

### 5.2. Storing Computed Results in the Same Row

For example, an order stores `cached_total` alongside `quantity * unit_price` line items. The order list page can read the total amount without recomputing from `order_items`.

**Risk:** adding, editing, or deleting lines, changing prices, applying discounts, or issuing refunds can all affect the total; you must clearly define the **total formula** and the events that require the cache to be updated.

### 5.3. Summary / Aggregate Table

Example:

```text
DAILY_SALES(sale_date, store_id, order_count, paid_amount)
```

Each row is an aggregate for one day and one store. Useful for dashboards, but you must define:

- Which time zone defines the day?
- Is it counted by order time, payment time, or delivery time?
- How are canceled orders, refunds, and partial payments counted?
- Does late-arriving data revise totals for past days?

A summary table is only trustworthy when **metric definitions and update logic** are clearly documented, not just because a column is named `paid_amount`.

### 5.4. Materialized View

A **materialized view** stores query results rather than recomputing them on each read. It is a form of derived representation.

Unlike a **regular view**, a materialized view holds physical data and requires an appropriate **refresh** strategy. One cannot assume every RDBMS automatically updates materialized views after every write operation. Some products support incremental updates or automatic mechanisms under specific conditions, which must be verified per product and version.

### 5.5. Dedicated Read Models, Search Indexes, and Caches

A system may maintain:

- **Read model/CQRS projection:** a separate representation for read queries, receiving changes from the transactional source.
- **Search index:** data indexed for full-text search from source records.
- **Cache:** copies that can be invalidated or expire, helping reduce repeated query load.
- **Document embedding:** documents containing related data parts frequently read together.

Not all of these solutions are "a denormalized SQL table" in the narrow sense, but they share the fundamental issue: **derived data can drift from the source and requires an update strategy**.

### 5.6. Analytical Model: Star Schema

In a data warehouse, a **star schema** consists of a *fact* table and *dimension* tables serving aggregations by product, time, region, or customer. Some attributes within a dimension are kept together to simplify queries and reduce the number of `JOIN`s, even though that model does not necessarily meet the same normalization level as an OLTP system.

Do not confuse a **star schema** with merging all transactional data into one ultra-wide table. A data warehouse also needs to manage history, metric definitions, late-arriving data, and synchronization quality.

## 6. End-to-End Example: Sales with Normalized Tables

Start with a schema used for order transactions. The statements below use **PostgreSQL**, run in an empty practice database to avoid table name collisions.

### 6.1. Creating Source Tables

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_on DATE NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

In this model:

- `customers` stores the customer profile name once.
- `orders` stores order details and payment status.
- `order_items` stores line items and the **unit price at transaction time**.
- Line totals are derived via `quantity * unit_price`; no copy of the total is stored on the order row yet.

In real systems, business rules may add taxes, discounts, shipping fees, refunds, and multi-currency pricing. The example chooses a simple formula to focus on **denormalization**, not treating `SUM(quantity * unit_price)` as the right formula for every product.

### 6.2. Sample Data

```sql
INSERT INTO customers (customer_id, full_name)
VALUES
    (101, 'An'),
    (102, 'Bình'),
    (103, 'Chi');

INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES
    (1001, 101, DATE '2026-12-01', 'PAID'),
    (1002, 101, DATE '2026-12-02', 'NEW'),
    (1003, 102, DATE '2026-12-03', 'PAID');

INSERT INTO order_items
    (order_id, line_no, quantity, unit_price)
VALUES
    (1001, 1, 2, 100),
    (1001, 2, 1,  50),
    (1002, 1, 1,  80),
    (1003, 1, 1, 120);
```

Line-by-line totals:

| order_id | Calculation | Line total |
|---:|---|---:|
| 1001 | `2 × 100 + 1 × 50` | 250 |
| 1002 | `1 × 80` | 80 |
| 1003 | `1 × 120` | 120 |

Because `1002` has status `NEW`, An's **paid** revenue total is currently **250**, not 330.

### 6.3. Direct Aggregation Query from Source Tables

Goal: count paid orders and total line value per customer, **including customers with no paid orders yet**.

```sql
WITH paid_order_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(i.quantity * i.unit_price) AS order_amount
    FROM orders AS o
    JOIN order_items AS i
      ON i.order_id = o.order_id
    WHERE o.status = 'PAID'
    GROUP BY o.order_id, o.customer_id
)
SELECT
    c.customer_id,
    c.full_name,
    COUNT(p.order_id) AS paid_order_count,
    COALESCE(SUM(p.order_amount), 0)::NUMERIC(14, 2)
        AS paid_amount
FROM customers AS c
LEFT JOIN paid_order_totals AS p
  ON p.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Results:

| customer_id | full_name | paid_order_count | paid_amount |
|---:|---|---:|---:|
| 101 | An | 1 | 250.00 |
| 102 | Bình | 1 | 120.00 |
| 103 | Chi | 0 | 0.00 |

**Why aggregate per order first?** If you directly `JOIN` `orders` with `order_items` and then `COUNT(o.order_id)`, an order with multiple lines appears multiple times and is easily **double-counted**. In the example, order 1001 has two lines, yet it is still **one order**.

The illustrative query assumes `PAID` orders have at least one line item. If business rules allow `PAID` orders without lines, you must adjust how the order aggregate set is built, such as using a `LEFT JOIN` at the order level to count empty orders accurately.

### 6.4. Before Denormalizing, Try Optimizing the Source

A normalized schema is not necessarily slow. Measure with realistic data, inspect queries, and check relevant indexes. For example:

```sql
CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
```

This index **may** be useful for query patterns filtering by customer and status, but it does not guarantee improved aggregation across **all customers**; the optimizer might choose a different scan method. In a benchmark environment, `EXPLAIN (ANALYZE, BUFFERS)` can be used to inspect execution plans and costs, but do not run heavy queries arbitrarily on production systems.

Approaches to consider **before duplicating data** include: fixing SQL that double-counts, reducing rows scanned, adding appropriate indexes, pagination, limiting time ranges, caching read results, and tuning query structure. Only denormalize when you know the **specific bottleneck** to solve.

## 7. Denormalizing with a Materialized View in PostgreSQL

Suppose a dashboard needs to read total paid revenue per customer repeatedly, but does not require numbers to change immediately after **every** update. The aggregation query result can be stored in a **materialized view**.

### 7.1. Creating the Precomputed Read Representation

```sql
CREATE MATERIALIZED VIEW customer_paid_metrics AS
WITH paid_order_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(i.quantity * i.unit_price) AS order_amount
    FROM orders AS o
    JOIN order_items AS i
      ON i.order_id = o.order_id
    WHERE o.status = 'PAID'
    GROUP BY o.order_id, o.customer_id
)
SELECT
    c.customer_id,
    c.full_name,
    COUNT(p.order_id) AS paid_order_count,
    COALESCE(SUM(p.order_amount), 0)::NUMERIC(14, 2)
        AS paid_amount
FROM customers AS c
LEFT JOIN paid_order_totals AS p
  ON p.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name;
```

Once created, the data is physically stored in `customer_paid_metrics`. You can look up by customer quickly:

```sql
CREATE UNIQUE INDEX customer_paid_metrics_customer_pk
ON customer_paid_metrics (customer_id);

SELECT customer_id, full_name, paid_order_count, paid_amount
FROM customer_paid_metrics
WHERE customer_id = 101;
```

An's current result is `paid_order_count = 1` and `paid_amount = 250.00`.

**Note:** this representation also duplicates `full_name` from the customers table. Renaming a customer after the most recent refresh can also leave the name in the view **unupdated**.

### 7.2. Observing Stale Data

Execute:

```sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = 1002;
```

From the source tables, An now has two paid orders, totaling `250 + 80 = 330`. However, a **PostgreSQL materialized view does not automatically refresh after an UPDATE statement**. Reading immediately:

```sql
SELECT customer_id, paid_order_count, paid_amount
FROM customer_paid_metrics
WHERE customer_id = 101;
```

may still show **1 order and 250.00** — the values from the previous refresh.

### 7.3. Refreshing Data

```sql
REFRESH MATERIALIZED VIEW customer_paid_metrics;
```

After the refresh finishes, reading again will show **2 orders and 330.00** for customer 101.

PostgreSQL also offers the option:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY customer_paid_metrics;
```

The `CONCURRENTLY` option has its own prerequisites, including requiring **a qualifying `UNIQUE` index** on an already-populated materialized view. The example created a unique index on `customer_id` in the previous step. This mechanism helps avoid blocking certain read operations compared to a standard refresh, but it is **not free** and does not mean unlimited concurrent refreshes are possible.

### 7.4. Designing the Refresh Workflow

To operate reliably, you must determine:

- **Refresh frequency:** event-driven, every few minutes, hourly, or on a reporting cycle?
- **Acceptable staleness threshold:** how late can the dashboard be at most?
- **Refresh cost:** is a full recomputation query suitable for the data scale?
- **Monitoring:** did the latest refresh succeed or fail? Has report data drifted too far from the source?
- **Reliability:** if a refresh fails or is delayed, how does the UI display the last refresh time and handle stale numbers?

The example above uses a **full refresh** for illustration. For large datasets, incremental updates via a custom summary table or appropriate tooling can be evaluated, at the cost of more complex maintenance logic.

## 8. Denormalizing with a Pre-Stored Total Column

A materialized view fits when batch-updated data is acceptable. Another need is an **order list** that frequently displays the total amount, where that total must be updated **in the same transaction** that modifies line items.

We can add `cached_total` to `orders`. This is a **derived value** from `order_items`, not a replacement for transaction line items as the primary source.

### 8.1. Adding the Column and Backfilling Initial Values

Continuing with the source tables from Section 6:

```sql
ALTER TABLE orders
ADD COLUMN cached_total NUMERIC(14, 2) NOT NULL DEFAULT 0
    CHECK (cached_total >= 0);

UPDATE orders AS o
SET cached_total = COALESCE(
    (
        SELECT SUM(i.quantity * i.unit_price)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    0
);
```

`COALESCE` ensures orders without line items receive a total of 0. Orders 1001, 1002, and 1003 have `cached_total` values of **250, 80, and 120**, respectively.

In a live system, the **backfill** process must be designed not to miss concurrent changes. One should not assume a large update command running concurrently with production traffic will always leave consistent data; deployment timing, locks, update volume, and how write paths transition to the new mechanism must be considered.

### 8.2. Modifying Line Items and Updating the Copy in One Transaction

For example, increasing the quantity of line 1 of order 1001 from 2 to 3. If **all line-item modification flows follow the same order-level locking convention**, you can execute:

```sql
BEGIN;

-- Serialize operations modifying lines of the same order.
SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

-- Modify source data.
UPDATE order_items
SET quantity = 3
WHERE order_id = 1001
  AND line_no = 1;

-- Recompute derived value in the same transaction.
UPDATE orders AS o
SET cached_total = COALESCE(
    (
        SELECT SUM(i.quantity * i.unit_price)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    0
)
WHERE o.order_id = 1001;

COMMIT;
```

The new total for order 1001 is **350**: `3 × 100 + 1 × 50`.

**Why lock the order row first?** If two transactions edit different lines concurrently and both recompute the total, failing to see the other session's uncommitted changes can result in the **copy being overwritten with an incomplete total**. Locking the `orders` row under a **unified protocol** serializes operations on the same order when all write flows comply with it.

This is an **illustrative pattern**, not an automatic safeguard against every write path:

- All related `INSERT`, `UPDATE`, and `DELETE` operations on line items must be required to follow the convention.
- Flows updating unit prices, changing monetary structures, or processing taxes/discounts must also update the total under the new definition.
- If transactions run under different isolation levels or access comes from another system, lock behavior and operation ordering must be checked.
- Commit errors, rollbacks, and retries must be handled.

When correctness requirements are high, operations can be encapsulated in a **single write service**, controlled stored procedure, or triggers designed and tested for concurrency. Whichever approach is chosen, you must prove there is no "bypass" write path that corrupts the cache.

### 8.3. Incremental Updates and Reprocessing Risk

Another approach is updating the total directly:

```sql
-- Conceptual example adding 100 to an order's total.
UPDATE orders
SET cached_total = cached_total + 100
WHERE order_id = 1001;
```

Addition inside an `UPDATE` statement can execute atomically on the corresponding row in an RDBMS. However, if an "add 100" event is delivered **twice** due to a retry, the total can increase by **200**. When editing or deleting an existing line, the system must compute the exact **delta**, rather than always adding a positive amount.

Therefore, when processing events or queues, you need an **idempotency** strategy (reprocessing does not cause unintended side effects), tracking processed events, and reconciling against the source.

## 9. Trade-Offs Between Reads, Writes, and Storage

Denormalization typically **shifts work** from the read path to the write path or refresh tasks.

| Aspect | Keep source normalized, compute on read | Have denormalized copy/aggregate |
|---|---|---|
| **Targeted read queries** | May require `JOIN`, grouping, aggregation | Can read fewer rows, perform less computation |
| **Source data writes** | Usually updates tables with clear responsibilities | May require extra copy updates or event emission |
| **Storage** | Fewer duplicated or derived values | Consumes extra storage, indexes, logs, and backups |
| **Consistency** | Single source of values can be easier to verify | Requires defining when copies synchronize with source |
| **Application complexity** | Read queries may be complex | Write, refresh, retry, and recovery logic may be complex |
| **Schema/rule changes** | Update source structure and related queries | Must also update and backfill read representations |
| **Recoverability** | Recoverable from original data and logs | Needs copy rebuild/reconciliation after incidents |
| **Security and privacy** | Fewer copies of sensitive data | Must govern permissions, retention, and deletion across places |

### Quantitative Example for Illustration Only

Suppose a report is read **2,000 times/minute**, while source data affecting the report changes only **5 times/minute**. If the report is heavy and has low-latency requirements, precomputing can significantly reduce repeated work.

However, if data changes **thousands of times/second** and few read the aggregate, the cost of updating copies may outweigh read benefits. **There is no universal read/write ratio** that mandates denormalization; conclusions must be based on actual load, query types, consistency requirements, and maintenance mechanisms.

A simple mental framework:

```text
Expected benefit
≈ avoided read query cost
  - additional write/refresh cost
  - storage and operational cost
  - data drift control cost
```

The formula above is a **mental framework**, not an exact performance measurement. When conducting an evaluation, plug in specific measurements from the system.

## 10. Data Consistency: Define Commitments First

The same denormalized table can be maintained in multiple ways.

### 10.1. Synchronous Update in One Transaction

If the source table and the copy reside in the same RDBMS and within the same transaction scope, both can be modified and `COMMIT`ted together.

**Advantages:** when properly designed, changes can commit or rollback as a unit under the DBMS's guarantees.

**Disadvantages:** transactions write more data, which can increase latency, locking, and contention risk; every write path must update all locations. Multi-row invariants may also require appropriate locks and isolation levels.

The `cached_total` example in Section 8 illustrates this approach.

### 10.2. Asynchronous Update via Events

The application writes to the source first, then the read system receives events and updates the copy.

```mermaid
sequenceDiagram
    participant A as Write Application
    participant DB as Transactional DB
    participant E as Queue / CDC
    participant P as Projection Updater
    participant R as Read Model
    A->>DB: Write order
    DB-->>A: Confirm transaction
    DB->>E: Emit committed change
    E->>P: Deliver event
    P->>R: Create / update read data
```

This model can decouple write response times from the read system, but **the read model will have lag** and event delivery failures must be managed.

Operational risks include:

- **Lost events:** the source changed, but the projection does not know.
- **Duplicate events:** an event arrives multiple times due to retries; counts/increments may be doubled.
- **Out-of-order events:** an older event arrives after a newer one, overwriting the valid state.
- **Processing errors:** a poison or malformed record halts the updater.
- **Full rebuilds:** when aggregation rules change, you must be able to rebuild derived data from the source.

**Transactional outbox** is a pattern that writes outgoing events to an outbox table **in the same transaction** as the business update, followed by a separate event publisher. It handles the "wrote DB but failed to emit event" risk better than trying to write DB and publish to a queue as two independent steps, though it **does not automatically guarantee exactly-once processing** on the receiving side. Consumers still need idempotency, ordering/version checks, and retry mechanisms.

**CDC (Change Data Capture)** can track changes from database logs; this mechanism also requires proper operations, schema checks, lag monitoring, and mapping logic.

### 10.3. Periodic Refresh

Materialized views or reporting tables updated on a schedule are appropriate when reports **are allowed to be stale**.

Clearly state in the UI or data contract: "Metrics updated as of 10:00" rather than presenting them as real-time state. A report refreshed every 15 minutes can still lag behind 15 minutes if a refresh job fails; therefore, measure the **timestamp of the latest reflected source data**, not just the interval between job runs.

### 10.4. Consistency for Money and Critical Data

Metrics such as **account balances**, **credit limits**, **sellable inventory quantities**, or **settled payment status** may require stronger guarantees than a dashboard. Do not use a lagging copy to make irreversible decisions if business rules demand current data.

Even when `cached_total` exists, define the **authoritative value** and the settlement process that computes the exact total. For ledgers and accounting, a design recording immutable transactions, reconciliation, and settlement controls may be more suitable than arbitrarily mutating a total field.

## 11. How Can Data Drift Appear?

### 11.1. Duplicating Customer Names

Suppose the `orders` table keeps `customer_name_cached` to reduce `JOIN`s. A customer changes their name in `customers`; if only the source table is edited, old orders still display the previous name. This is **only a bug** if the copy is defined to reflect the **current name**. If it is the recipient name at the time of ordering, history should be preserved.

### 11.2. Order Total Missing an Update

Order 1001 has two lines, initial total 250. The application deletes a line worth 50 but forgets to update `cached_total`. From that point on:

```text
Total computed from order_items = 200
orders.cached_total             = 250
Discrepancy                     = 50
```

Primary keys and foreign keys may still be valid; `CHECK (cached_total >= 0)` also still passes. **Per-row constraints do not automatically verify aggregate equalities across multiple rows.**

### 11.3. Refresh After Status Change

`customer_paid_metrics` counts `PAID` orders. If order 1002 transitions from `NEW` to `PAID` but the view has not refreshed, the dashboard still displays **1 order** while the source has **2 orders** for An.

This is **intentional lag** if the system advertised "periodic refresh"; it is a **data contract violation** if users were promised real-time figures.

### 11.4. Duplicate or Out-of-Order Events

The system receives two copies of `OrderPaid(1002)`. If each delivery increments `paid_order_count` by 1 without recognizing the already-processed event, the count increases erroneously. If `OrderCancelled` arrives before an older `OrderPaid`, the copy might revert the displayed status back to `PAID`.

Therefore, "event-driven synchronization" must define **idempotency units, state versions, per-entity ordering, and rebuild capability**.

## 12. Reconciliation, Verification, and Monitoring

A reliable denormalized model should have **drift detection mechanisms** rather than merely hoping every update succeeds.

### 12.1. Reconciling Totals per Order

Using the `orders.cached_total` column created in Section 8, the following PostgreSQL query finds orders whose stored total **differs** from the total computed from source lines:

```sql
WITH computed AS (
    SELECT
        o.order_id,
        COALESCE(SUM(i.quantity * i.unit_price), 0)::NUMERIC(14, 2)
            AS computed_total
    FROM orders AS o
    LEFT JOIN order_items AS i
      ON i.order_id = o.order_id
    GROUP BY o.order_id
)
SELECT
    o.order_id,
    o.cached_total,
    c.computed_total,
    o.cached_total - c.computed_total AS difference
FROM orders AS o
JOIN computed AS c ON c.order_id = o.order_id
WHERE o.cached_total IS DISTINCT FROM c.computed_total
ORDER BY o.order_id;
```

`IS DISTINCT FROM` in PostgreSQL compares safely even with `NULL`s; in the example both totals are `NOT NULL`, yet this syntax remains clear. Returning zero rows means **at the query's consistent snapshot**, no drift was detected under the current formula. It does not prove every other business invariant holds.

### 12.2. Metrics to Monitor

| Metric | What to understand |
|---|---|
| **Read query latency p95/p99** | Does denormalization improve key latency targets? |
| **Write duration and throughput** | How much overhead does each source modification add? |
| **Projection lag / refresh age** | How far behind the source is the copy? |
| **Mismatched record count** | How many keys have derived values differing from the source? |
| **Sync error and retry rate** | Is the pipeline over-retrying or stuck? |
| **Storage/backup cost** | How much extra space do copies, indexes, and logs consume? |
| **Backfill/rebuild duration** | Can the copy be recovered after an incident or rule change? |

Set alerts matching business tolerance. For example, a dashboard may tolerate a few minutes of lag, whereas a balance checker serving transactions may not be allowed to rely on a lagging copy.

### 12.3. Recovering When Drift Occurs

A good strategy answers:

1. Which table or log is the **source of truth**?
2. Can the copy be **rebuilt completely** from the source?
3. During a rebuild, does the application read **marked stale data**, read from the source, or pause the feature?
4. How do you avoid missing changes occurring during the rebuild?
5. Is there a mechanism to verify results and only shift read traffic once confidence is sufficient?

If you cannot rebuild a copy from the source or assert that post-rebuild data is correct, that denormalization solution may have become **an independent primary data source**, requiring its own protection and backup policies.

## 13. When Should Denormalization Be Considered?

Denormalization is usually worth evaluating when these signs appear **together**:

1. **Critical read queries are clearly identified:** for example, a revenue-by-customer dashboard called frequently with specific latency requirements.
2. **Metrics show an actual bottleneck:** measure query plans, rows scanned, `JOIN`/`GROUP BY` duration, CPU, I/O, and wait times.
3. **Simpler optimizations do not meet targets:** such as improving indexes, rewriting queries, pagination, caching, or changing access patterns.
4. **Read workloads benefit from precomputed results:** the same aggregation is called repeatedly, while the source changes infrequently or can be updated incrementally efficiently.
5. **Consistency level is defined:** how stale results can be for users, or whether reliable synchronous updates are viable.
6. **Copies can be protected and rebuilt:** knowing the authoritative source, refresh method, retries, reconciliation, backfill, and incident handling.
7. **Operational cost is proportionate to benefits:** adequate monitoring tools and team capacity exist to manage an additional data representation.

Some specific scenarios:

| Scenario | Denormalization direction to evaluate | What to verify |
|---|---|---|
| Order list page continually shows line totals | `cached_total` maintained on order edits | Concurrent updates, refunds, line adjustments |
| Revenue dashboard every few minutes | Materialized view or summary table | Refresh lag, late-arriving orders, refunds/cancellations |
| High-read, low-change product catalog | Cache or merged read representation | Invalidation, TTL, stale copies |
| Text search across multiple entities | Dedicated search index | Index sync, record updates/deletions |
| Document store reading profile and small components together | Intentional embedding | Document size, partial updates, unbounded growth |
| Analysis by time, geography, category | Fact/dimension, pre-aggregation, warehouse | Dimension history, ETL lag, metric accuracy |

The table above is an **evaluation guide**, not proof that denormalization is definitely the optimal choice.

## 14. When Not Yet to Denormalize?

**Do not rush** to denormalize in these cases:

- The system is still small, current queries meet targets, and there is no evidence of a bottleneck.
- Concluding "must remove JOINs" merely upon seeing one `JOIN` in a SQL statement.
- Data changes frequently across many write paths without a reliable synchronization mechanism.
- Business rules involving money, inventory, or access permissions require strong consistency that copies cannot satisfy.
- The team has not defined the source of truth, lacks a rebuild/reconciliation plan, and has no lag monitoring tools.
- Duplicating sensitive information across locations increases security risks, violates retention limits, or complicates data deletion/correction requests.
- Metric formulas are unstable; every rule change requires backfilling large amounts of derived data.

In many applications, a properly indexed 3NF schema and well-written queries are already sufficient. Denormalization should only be added when there are **specific, measurable benefits that outweigh maintenance costs**.

## 15. Alternative or Complementary Approaches

Before creating redundant tables, consider other ways to reduce latency:

| Solution | Always denormalizing relational data? | When useful |
|---|---|---|
| **Appropriate indexes** | No | Filtering, joining, or sorting queries are poorly supported |
| **Fixing SQL queries** | No | Double-counting from `JOIN`, N+1 loops, scanning excessive data |
| **Pagination and data limits** | No | Lists returning too many rows |
| **Read replica** | Not necessarily | Offloading read load from write servers; must account for replication lag |
| **Result caching** | A form of read copy, distinct from altering source schema | Same results accessed repeatedly |
| **Materialized view** | Contains stored derived data | Frequent repeated aggregations, refresh acceptable |
| **Self-maintained summary table** | Yes | Need a set of frequently queried metrics with controllable updates |
| **Data warehouse / OLAP** | May be organized for analytical modeling | Large historical aggregations, separated from OLTP |

These approaches can be combined. For example: OLTP data stays normalized, dashboards read from a warehouse or materialized view, and order lists use indexes and direct queries.

## 16. Practical Decision Process

### Step 1. Lock Down Target Queries and Commitments

For example: "The customer report page needs p95 under a measurable threshold at target load; metrics may lag by at most 5 minutes." Thresholds here must be **defined by product and operations**, not picked arbitrarily from a tutorial.

### Step 2. Measure Current State and Inspect Source Queries

Collect p50/p95/p99 latency, queries/second, CPU, I/O, data volume, indexes, and execution plans. Identify when slowdowns occur and reproducible conditions. Distinguish between **poor SQL**, **missing indexes**, and **aggregations inherently too expensive to recompute repeatedly**.

### Step 3. Try the Least Complex Option

For example, add indexes, fix `JOIN`s, use keyset pagination, short-term caching, or limit report time ranges. Re-measure to see if denormalization is still needed.

### Step 4. Design the Derived Copy Clearly

Document in the design specification:

- Authoritative source data.
- Formula/logic producing each derived column.
- Copy identifier keys, uniqueness scope, and appropriate constraints.
- Every **event that changes results**: inserts, edits, deletes, status transitions, refunds, late corrections.
- Commitments on **data freshness** and cases where lag is permitted.
- Rebuild/recovery procedures and duplicate event handling.

### Step 5. Choose a Consistency Strategy

- **Synchronous in one transaction** if items must commit together and all write paths can be controlled.
- **Asynchronous via events/CDC/outbox** if lag is acceptable and load separation is needed.
- **Periodic refresh** if used primarily for reporting.

Do not place `REFRESH MATERIALIZED VIEW` inside every write operation if it creates a new bottleneck; likewise, do not accept asynchronous updates if business decisions require real-time information.

### Step 6. Test Edge Cases

At minimum, test: concurrent inserts of two events, editing old lines, deletions/cancellations, retries, duplicate or out-of-order events, failure recovery, source-vs-copy drift, and aggregation formula changes.

### Step 7. Deploy and Re-Measure

Deploy with a backfill plan, verify via reconciliation, and gradually shift read queries. Monitor latency improvements **alongside** write costs, sync lag, storage, and operational incidents. If no measurable benefit is achieved, consider **removing the copy** to reduce complexity.

## 17. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Denormalization is flawed schema design." | Intentional denormalization is an architectural choice when trade-offs are understood and managed. |
| "Normalization is always slow; denormalization is always fast." | Performance depends on query patterns, indexes, volume, updates, and infrastructure. |
| "Having a JOIN means columns should be duplicated." | PK/FK `JOIN`s are well-optimized by RDBMSs in many cases; you must measure. |
| "Denormalization is only for NoSQL." | RDBMSs can use derived columns, summary tables, and materialized views; NoSQL systems also have varied models. |
| "Copies update automatically as soon as the source changes." | This only holds if a specific maintenance mechanism satisfies the commitment. |
| "Adding `UNIQUE` or `CHECK` automatically guarantees valid aggregates." | Per-row constraints do not compare totals against all other rows. |
| "Using events means never losing sync." | You must handle lost/duplicate/out-of-order events, retries, idempotency, and reconciliation. |
| "All duplicate values must be removed from the schema." | Historical snapshots can carry their own semantics; not all identical values are bad redundancy. |
| "Materialized views in PostgreSQL always auto-refresh." | Must invoke refresh or have an appropriate refresh workflow; they do not update by default. |
| "Once denormalized, source tables are no longer needed." | Derived copies usually need an authoritative source for verification, correction, and rebuilding. |

## 18. Self-Check Exercises

### Exercise 1. Identifying Source Data and Derived Data

An order stores `customer_id`, `recipient_name_at_purchase`, and `customer_name_cached`; the `customers` table stores the current `full_name`.

**Question:** When a customer changes their profile name, which columns need to change?

**Suggested answer:** `customers.full_name` is the current source. If `customer_name_cached` is defined as a copy of the **current** name, it must be updated via the synchronization workflow. `recipient_name_at_purchase` is a historical snapshot and **should not auto-change**.

### Exercise 2. Observing a Stale Materialized View

Using the data in Sections 6 and 7, An initially has paid order `1001` worth 250 and `NEW` order `1002` worth 80. After creating `customer_paid_metrics`, order `1002` changes to `PAID` without refreshing.

**Question:** (a) What is the current source total? (b) What might the view currently display? (c) What operation is needed?

**Suggested answer:** (a) **330**, across two orders. (b) Likely still **250**, one order. (c) Run `REFRESH MATERIALIZED VIEW customer_paid_metrics` under the designed operational workflow and verify the result.

### Exercise 3. Choosing Options Before Denormalizing

A page listing 20 orders per customer responds slowly. The query currently lacks an index on the filter column, and the application runs an extra SQL statement per order to fetch the customer name.

**Question:** Should we immediately add `customer_name_cached` to every order?

**Suggested answer:** **Not yet.** First check indexes, fix the N+1 query pattern with a `JOIN`/batch, and re-measure. Only duplicate the name if a bottleneck remains and a sync mechanism for name changes is defined.

### Exercise 4. Detecting Total Drift

`orders.cached_total` for order 2001 is **700**. The `order_items` table has two lines: `(quantity = 2, unit_price = 200)` and `(quantity = 1, unit_price = 250)`.

**Question:** What is the correct value under `SUM(quantity * unit_price)`? What should be done?

**Suggested answer:** **650**. Drift is **50**. Determine why the derived value drifted, reconcile source data, fix the cache through a safe workflow, and fix the faulty write/sync path.

### Exercise 5. Avoiding Double-Counting Due to JOIN

An order has three line items. Joining `orders` with `order_items` and computing `COUNT(orders.order_id)` could return what result if there is only one order?

**Answer:** It could count **3** because the order appears three times after `JOIN`. Use `COUNT(DISTINCT o.order_id)` if semantically appropriate, or aggregate per order first before counting per customer as in Section 6.

### Exercise 6. Handling Duplicate Events

A summary table system increments `paid_order_count` upon receiving an `OrderPaid` event. The queue redelivers the same event twice because an acknowledgment was lost.

**Question:** Why can the count become wrong, and what mechanism is needed?

**Suggested answer:** Incrementing directly on each delivery counts the same order twice. **Idempotency** is required, such as recording processed event/order IDs in the same transaction updating the summary table, or recomputing from source state under an appropriate design.

### Exercise 7. Self-Evaluating a Decision

A dashboard is read continuously and allows 10-minute lag. A financial closing report runs only nightly and requires exact data as of a controlled cutoff point.

**Question:** Should both use the same lazily updated summary table?

**Suggested answer:** Not automatically. The dashboard can fit periodically refreshed aggregate data. The closing report needs a source and workflow defining **authoritative dataset, cutoff time, transactions, reconciliation, and completeness**, rather than relying solely on a scheduled cache.

### Exercise 8. Multiple Choice

Which statement is most accurate?

A. Denormalization always speeds up data writes.

B. A 3NF-normalized table cannot have an accompanying denormalized read representation.

C. Denormalization can reduce read query cost but creates additional responsibility for maintaining derived data.

D. Using a materialized view eliminates the need to check data freshness.

**Answer:** **C**. Denormalization often shifts part of the cost to writes/refreshes; normalized sources and read representations can coexist; freshness must be defined and monitored.

## 19. Summary

**Denormalization** is **intentionally storing extra copies, precomputed values, or aggregate models** to serve a specific set of queries. It can reduce `JOIN`s, `GROUP BY`s, repeated computations, and read costs, at the expense of **more complex writes, increased storage, drift risks, and operational overhead**.

**Consider denormalization when a query bottleneck has been measured, simpler optimizations are insufficient, benefits are clear, and data maintenance can be defined.** Do not duplicate data simply upon seeing a `JOIN` or assuming less-normalized data is always faster.

Sustainable design usually starts with **an authoritative data source and clear constraints**, adding targeted read representations when needed. For long-term use, you must control **transactions or sync mechanisms, lag, idempotency, reconciliation, rebuildability, and business changes**. Only when both performance and correctness are verified is denormalization a worthwhile optimization.
