# Distinguishing Intentional Denormalization from Flawed Design

A sales system stores customers in `customers`, orders in `sales_orders`, and order lines in `sales_order_items`. Initially, every time the order list is displayed, the application must join multiple tables and sum totals from the line items. As data volume grows, the development team considers pre-storing `order_total_amount`, customer names, or line counts to reduce JOINs and aggregations.

**Storing a portion of information redundantly** can be a reasonable engineering choice. Yet it can also be a symptom of flawed design: the same business fact exists in multiple places without clarity on which is right, without a synchronization mechanism, and with no way to know whether the data is stale.

That is the boundary between:

- **Intentional denormalization:** adding **controlled** data redundancy to serve a specific, measured objective, with clear source of truth, update rules, and drift detection.
- **Poorly normalized or flawed design:** redundancy arising from an incorrect entity model, missing keys/constraints, muddled semantics, or failure to identify data dependencies.

This lesson belongs to the **Denormalization** chapter in the **DATABASE_FUNDAMENTALS** module. The content connects relational model normalization with index choices, SQL, transactions, concurrency, read/write models, and data warehouse operations. The goal is not to always normalize or always denormalize, but to **justify a trade-off using real requirements and empirical data**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish between **normalization**, **intentional denormalization**, and **redundancy caused by flawed design**.
2. Identify **insert, update, and delete anomalies** when the same fact is stored in multiple places.
3. Explain the roles of **functional dependencies, primary keys, foreign keys, UNIQUE**, and the **source of truth**.
4. Evaluate the benefits of denormalization for read queries, reports, and analytical data alongside write, storage, and synchronization costs.
5. Choose among **JOIN/indexes**, **summary tables**, **materialized views**, **caches**, **dedicated read models**, and **business fact snapshots**.
6. Design redundant data update strategies with **transactions**, consistency policies, **idempotency**, and reconciliation.
7. Analyze a PostgreSQL example: measuring queries, creating aggregates, and detecting drift between source values and pre-stored data.
8. Build criteria for deciding to denormalize and an operations/recovery plan when data goes out of sync.

## 2. Review: What Problems Does Normalization Solve?

### 2.1. Functional Dependencies and Storing One Fact in Multiple Places

Suppose we have a combined table:

~~~text
ORDER_EXPORT(
    order_id,
    line_no,
    customer_id,
    customer_name,
    product_id,
    product_name,
    quantity
)
~~~

Assumed business rules:

~~~text
order_id                   → customer_id
customer_id                → customer_name
product_id                 → product_name
(order_id, line_no)        → product_id, quantity
~~~

Each order has multiple lines. If `ORDER_EXPORT` repeats `customer_name` on every line of an order, renaming a customer could require updating hundreds of rows. If the system only updates some rows, the same customer appears with conflicting names.

With a relational schema scoped properly to the business domain, we can split it into:

~~~text
CUSTOMERS(customer_id, customer_name)
SALES_ORDERS(order_id, customer_id)
PRODUCTS(product_id, product_name)
SALES_ORDER_ITEMS(order_id, line_no, product_id, quantity)
~~~

Customer name depends on `customer_id`; product name depends on `product_id`; purchase quantity depends on the specific order line. Separate tables give each fact a clear **primary place of management**.

### 2.2. Common Anomalies

| Anomaly | In a combined table | Risk |
|---|---|---|
| **Update anomaly** | Changing a customer's name but updating only a subset of order lines. | The same customer has conflicting current names. |
| **Insert anomaly** | Without an order yet, nowhere to store a new customer in a line-item-only table. | Must create dummy rows or cannot store valid entities. |
| **Delete anomaly** | Deleting the last order line erases information about a product. | Deleting a relationship unintentionally deletes facts belonging to another entity. |

Normalization (e.g., decomposing appropriately to 3NF or BCNF) reduces anomalies caused by **functional dependencies and attribute placement**. It does not automatically solve everything, such as input validation, authorization, concurrency, historical data, or cross-table business constraints.

### 2.3. Source Data Differs from Computed Values

In an order line, `quantity` and `unit_price_at_order` are established business facts. The expression:

\[
\text{line\_amount}=\text{quantity}\times\text{unit\_price\_at\_order}
\]

is a **derivable value** if the pricing formula genuinely consists of only those two factors. Storing `line_amount` as well creates a **derived copy** that must obey the formula. With taxes, discounts, multiple currencies, or rounding rules, the actual formula may differ. Do not apply a simplified formula to real documents without a calculation contract.

**Observation:** "can be recomputed" is a sign to consider denormalization; it **does not automatically prove** a stored column is wrong. The question is whether that value is truly a **copy with identical semantics**, or **a fact finalized at a different point in time**.

## 3. What Is Denormalization and What Are Valid Goals?

**Denormalization** is deliberately organizing data to supplement or maintain information that a more normalized design could derive across tables or computations. It is typically used to serve a specific access pattern.

Common goals include:

- Reducing the number of JOINs or aggregations for frequently repeated read queries.
- Reducing response times on high-traffic screens.
- Quickly reading data aggregated from many tables or events.
- Pre-shaping data for reports, dashboards, or analytical warehouses.
- Reducing reliance on heavy computations at user request time.
- Creating a separate **read model** when the write model must preserve full relations and constraints.

However, denormalization **does not automatically make data more accurate**. A pre-stored total column can be read quickly, but if not updated when quantities change or lines are canceled, it becomes wrong.

### 3.1. Comparison Table of Three Scenarios

| Criterion | Normalized model | Intentional denormalization | Redundancy from flawed design |
|---|---|---|---|
| **Source of truth** | Facts are primarily managed at the proper entity/relation. | Explicitly names original data and derived copies. | Unclear which row/table is authoritative. |
| **Organizational rationale** | Keeps dependencies and constraints clear. | Verified query or performance requirements exist. | Out of habit, insert convenience, or ignoring domain modeling. |
| **Synchronization** | No need to sync multiple copies of the same fact. | Has update/refresh mechanisms and error handling. | Manual updates; write paths frequently missed. |
| **Data freshness** | Usually reflects committed data at read time and corresponding isolation level. | Has consistency policy and acceptable lag. | Impossible to know which copy is newer or right. |
| **Reconciliation** | Has foundational constraints. | Has drift-checking queries, alerts, and rebuild paths. | No drift checks. |
| **Schema changes** | Focused on the core model. | Additionally manages versions, backfills, and read model impact. | Changing one place easily breaks another. |
| **Effectiveness evaluation** | Measured on actual queries. | Proves benefits outweigh write/storage costs. | No comparative metrics. |

**Core distinction:** intentional denormalization is a **governed architectural decision**, not a post-hoc excuse for storing duplicate data.

### 3.2. Quick Sanity-Check Questions

If you find two places storing the product name, ask:

1. Do these two columns share the same meaning and effective timestamp?
2. Which column is the **authoritative record**, and which is the **copy**?
3. If the product name changes, **must** the other column change with it?
4. If yes, who is responsible and via what mechanism?
5. If no, does the second column store the **name at transaction time** (snapshot)?
6. Can drift between the two columns be detected and recovered?

If these cannot be answered, revisit the model before calling it "optimal denormalization."

## 4. Identifying Flawed Design Before Optimizing Performance

### 4.1. Repeating Information Without Synchronization Guarantees

An example not to use as a core model:

~~~text
ORDERS_BAD(
    order_id,
    customer_id,
    customer_name,  -- "current name" copied from CUSTOMERS
    customer_phone, -- also copied arbitrarily
    ...
)
~~~

If `customer_name` in `ORDERS_BAD` must always equal the current `CUSTOMERS.customer_name`, anyone writing orders must update both places upon a name change. If each order has dozens of lines and also duplicates information in the detail table, the risk grows further.

**This is typically flawed design** when there is no specific read goal, no synchronization guarantee, and no need for a historical snapshot. A simpler approach:

~~~text
CUSTOMERS(customer_id, customer_name, phone)
SALES_ORDERS(order_id, customer_id)
~~~

To display the current customer name, JOIN on `customer_id`. Only create a name copy once the **purpose and update policy** are defined.

### 4.2. Different Column Names Hiding the Same Concept

For example, the same customer identifier is stored as `customer_id`, `cust_no`, and `customer_code` across tables without documentation distinguishing the **technical ID** from the **business code**. Developers might JOIN a string code with a numeric ID or confuse uniqueness scopes.

This is primarily a **modeling and naming** issue, not a denormalization need. Identify candidate keys, primary keys, foreign keys, business code scopes, and standardize usage.

### 4.3. A Column Containing a Multi-Value List

~~~text
products
---------------------------------------
product_id | tag_ids
101        | "1,7,12"
~~~

If `tag_ids` is a comma-separated list of IDs and each tag is an entity with its own key, searching tags, checking existence, and removing or adding links become hard to control. This is **not automatically reasonable denormalization**; it often masks an M:N relationship needing a `product_tags(product_id, tag_id)` table.

However, a JSON/array column can be completely reasonable if it represents **a document, configuration, or aggregate value belonging to an entity** with different querying and control patterns. Do not judge wrongness purely on storage type; inspect semantics and query requirements.

### 4.4. Using Dummy Values to Avoid NULL

Storing `0` for an unknown price, `1970-01-01` for an unoccurred date, or `'N/A'` in a reference code column is not "intentional denormalization." Those values create **false data assertions** and hinder accurate statistics or constraints. Distinguish between non-existent, unknown, not applicable, and a known value of 0.

### 4.5. Missing Functional Dependencies and Candidate Keys

If the same `product_id` is allowed to appear on multiple "product info" rows where attributes dependent on the ID differ, first ask whether the table stores **products**, **product variants**, or **per-channel quotes**.

A table that looks "duplicated" may actually hold records at different **grains**. Choosing the wrong grain is a modeling bug; adding cache columns or indexes will not fix it.

## 5. When Is Denormalization Truly Useful?

### 5.1. Pre-Storing Aggregate or Derived Values

For instance, an order list screen needs to show **total amount, line count, and item count**. If every load has to aggregate millions of detail rows, values can be pre-stored:

~~~text
order_summary_cache(
    order_id,
    total_amount,
    item_count,
    calculated_at
)
~~~

**Benefit:** read queries by `order_id` are fast and concise. **Trade-off:** when adding, editing, or deleting order lines, the aggregate value must be updated or marked stale for recomputation.

### 5.2. Materialized Views or Summary Tables for Reporting

In daily revenue reports, queries may scan vast numbers of transaction records. A **materialized view** or daily summary table makes dashboard reads fast, though usually not instantaneously updated. You must define refresh cycles, late-arriving data, time zones, refund transactions, and reconciliation methods.

### 5.3. Separating the Read Model from the Write Model

A system can keep a normalized write model to protect relations and integrity, then build a **read model** containing customer name, shipping status, total amount, and aggregated metrics for a screen.

This is a common conceptual pattern in **CQRS**: read and write models can have different structures. You do not necessarily have to implement full CQRS or an event-driven architecture to create a read model; what matters is having an **authoritative data source, synchronization policy, and lag bounds**.

### 5.4. Data Warehouses and Analytical Models

In an analytical warehouse, a fact table may store keys to dimension tables along with **values finalized at occurrence time**. A **star schema** typically favors predictable JOINs and efficient aggregation queries.

A dimension may hold city, region, and country together for analysis, even if the transactional model splits those lookups into multiple tables. This can be **denormalization suited to analytical goals**, provided dimension changes, effective history, and ingestion rules are managed.

### 5.5. When There Is Evidence of a Read Bottleneck

Pay the price of redundant data only after trying lower-risk paths:

- Write proper JOINs, filter conditions, and pagination.
- Create suitable indexes for queries and foreign keys.
- Inspect `EXPLAIN (ANALYZE, BUFFERS)` when appropriate and safe for test environments.
- Avoid **N+1** ORM queries when data can be batched.
- Reduce returned columns, use appropriate application caching, or analyze precomputation needs.

An unoptimized JOIN query **is not proof** that the relational model needs to be denormalized.

## 6. Hands-On Example: Normalized Write Model in PostgreSQL

This section uses **PostgreSQL** and a small order example simplified to focus on data organization. All table creation commands in Sections 6 through 9 rely on the **same test table set**. If re-running from scratch, use a clean test schema to avoid name conflicts.

### 6.1. Original Schema

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    current_list_price NUMERIC(14, 2) NOT NULL
        CHECK (current_list_price >= 0)
);

CREATE TABLE sales_orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    status TEXT NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')),
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sales_order_items (
    order_id BIGINT NOT NULL REFERENCES sales_orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_order NUMERIC(14, 2) NOT NULL
        CHECK (unit_price_at_order >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

Key constraints:

- `customers.customer_id` and `products.product_id` identify entities.
- `sales_orders.customer_id` is a foreign key to customers.
- `sales_order_items(order_id, line_no)` identifies a line within an order.
- `quantity` and `unit_price_at_order` are **transactional** data, not attributes changing with the current list price.

### 6.2. Inserting Sample Data

~~~sql
INSERT INTO customers(customer_id, customer_name)
VALUES (101, 'Nguyễn An'),
       (102, 'Trần Bình');

INSERT INTO products(product_id, product_name, current_list_price)
VALUES (201, 'Keyboard', 150000.00),
       (202, 'Mouse', 85000.00);

INSERT INTO sales_orders(order_id, customer_id, status)
VALUES (1001, 101, 'DRAFT'),
       (1002, 102, 'DRAFT');

INSERT INTO sales_order_items
    (order_id, line_no, product_id, quantity, unit_price_at_order)
VALUES
    (1001, 1, 201, 2, 150000.00),
    (1001, 2, 202, 1, 85000.00);
~~~

Total for order 1001 under the **illustrative formula without tax/discount**:

\[
2\times150000+1\times85000=385000
\]

Order 1002 has no lines yet; the calculated total under the example reporting policy may display as 0, but the application must not treat this as a **finalized 0-value order** if item entry is incomplete.

### 6.3. Querying from Original Data

~~~sql
SELECT
    o.order_id,
    c.customer_name,
    COUNT(i.line_no) AS line_count,
    COALESCE(
        SUM(i.quantity * i.unit_price_at_order),
        0::NUMERIC
    ) AS calculated_total_amount
FROM sales_orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
LEFT JOIN sales_order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id, c.customer_id, c.customer_name
ORDER BY o.order_id;
~~~

Illustrative output:

| order_id | customer_name | line_count | calculated_total_amount |
|---:|---|---:|---:|
| 1001 | Nguyễn An | 2 | 385000.00 |
| 1002 | Trần Bình | 0 | 0 |

The **source of truth** for the calculation in this example is the `sales_order_items` lines. Only if frequent total-amount reads arise and this query becomes genuinely slow at production scale should we consider pre-storing it.

### 6.4. Evaluating Before Adding a Copy

~~~sql
-- Illustrating how to analyze a query plan.
-- ANALYZE executes the query; weigh the cost in production environments.
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.order_id,
    COALESCE(SUM(i.quantity * i.unit_price_at_order), 0::NUMERIC)
        AS calculated_total_amount
FROM sales_orders AS o
LEFT JOIN sales_order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id;
~~~

With tiny sample data, one cannot conclude whether denormalization helps. At large scale, evaluate **query duration, rows scanned, JOIN types, memory usage, I/O pages, read frequency, and write load**.

If most queries look up lines by order, the index supporting `sales_order_items(order_id, line_no)` is already created by the composite primary key in PostgreSQL. Creating an additional single-column `order_id` index **may not be necessary**.

## 7. Intentional Option 1: Materialized View for Totals

A **materialized view** physically stores query results, sparing subsequent reads from recomputing every row from scratch. However, in PostgreSQL, a materialized view **does not automatically update on every INSERT/UPDATE/DELETE** on source tables.

### 7.1. Creating and Reading the Materialized View

~~~sql
CREATE MATERIALIZED VIEW order_totals_mv AS
SELECT
    o.order_id,
    COUNT(i.line_no) AS line_count,
    COALESCE(
        SUM(i.quantity * i.unit_price_at_order),
        0::NUMERIC
    ) AS total_amount
FROM sales_orders AS o
LEFT JOIN sales_order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id
WITH DATA;

CREATE UNIQUE INDEX ux_order_totals_mv_order_id
    ON order_totals_mv(order_id);

SELECT order_id, line_count, total_amount
FROM order_totals_mv
ORDER BY order_id;
~~~

Results are stored as of the time the materialized view is created. For example, totals are `385000` for order 1001 and `0` for order 1002.

### 7.2. Source Data Changes Do Not Auto-Update Stored Results

~~~sql
INSERT INTO sales_order_items
    (order_id, line_no, product_id, quantity, unit_price_at_order)
VALUES (1001, 3, 202, 2, 85000.00);
~~~

After adding this line, the actual total per source data becomes:

\[
385000+2\times85000=555000
\]

Yet `order_totals_mv` can still display `385000` until refreshed:

~~~sql
REFRESH MATERIALIZED VIEW CONCURRENTLY order_totals_mv;

SELECT order_id, total_amount
FROM order_totals_mv
WHERE order_id = 1001;
~~~

After a successful refresh, the illustrative result is `555000`.

In PostgreSQL, `REFRESH MATERIALIZED VIEW CONCURRENTLY` has support requirements, including an already-populated materialized view and **a suitable UNIQUE index on regular columns covering all rows**; the example created `ux_order_totals_mv_order_id`. Depending on version and context, refresh operations carry specific operational requirements. If conditions are not met, use another refresh method or redesign.

### 7.3. When Is This Option Reasonable?

- Reports are read **much more than written**, allowing data to lag behind transactional data by a defined interval.
- The original aggregation query has significant cost and is repeated by many users.
- A refresh schedule, lag metrics, and failure-detection tooling exist.
- Ability to rebuild the materialized view from source tables when needed.

Do not use a lagging materialized view to **make financial decisions requiring immediate exact values** without explicitly defining consistency.

## 8. Intentional Option 2: Cache Table Updated Within the Transaction

If the application needs near-instantaneous totals per order alongside very high read frequency, another option is maintaining a **derived table** updated in the same transaction that modifies order lines.

### 8.1. Declaring the Cache Table

~~~sql
CREATE TABLE order_total_cache (
    order_id BIGINT PRIMARY KEY REFERENCES sales_orders(order_id),
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    recalculated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

In this model:

- `sales_order_items` is the **source data** for the summation.
- `order_total_cache` is a **computed copy**, not an independent user-entered amount.
- `PRIMARY KEY(order_id)` ensures at most one cache row per order.
- `CHECK(total_amount >= 0)` blocks negative totals under the simple formula in use; if real policy supports refunds or negative adjustments, define differently.

To initialize the cache from source data:

~~~sql
INSERT INTO order_total_cache
    (order_id, total_amount, recalculated_at)
SELECT
    o.order_id,
    COALESCE(SUM(i.quantity * i.unit_price_at_order), 0::NUMERIC),
    CURRENT_TIMESTAMP
FROM sales_orders AS o
LEFT JOIN sales_order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id;
~~~

At this point, the totals have been copied from source data. However, creating the cache table **does not yet establish synchronization for subsequent writes**.

### 8.2. Atomic Update Example When Adding a New Line

Suppose after the initialization in Section 8.1, we add another line to order 1002. The following commands illustrate two operations in one transaction:

~~~sql
BEGIN;

INSERT INTO sales_order_items
    (order_id, line_no, product_id, quantity, unit_price_at_order)
VALUES (1002, 1, 201, 1, 150000.00);

INSERT INTO order_total_cache
    (order_id, total_amount, recalculated_at)
VALUES (1002, 150000.00, CURRENT_TIMESTAMP)
ON CONFLICT (order_id)
DO UPDATE SET
    total_amount =
        order_total_cache.total_amount + EXCLUDED.total_amount,
    recalculated_at = CURRENT_TIMESTAMP;

COMMIT;
~~~

If both statements succeed, they commit together; if an error occurs and the transaction rolls back, neither the source change nor the cache change is saved. `ON CONFLICT ... DO UPDATE` in PostgreSQL performs conflict resolution on the target row, helping prevent certain overwrites when concurrent transactions add incremental amounts.

**This is only an illustrative line-addition example.** To maintain invariants in real production, the system must also:

1. Update the cache by the **exact difference** when editing `quantity` or `unit_price_at_order`.
2. **Subtract** the contribution when deleting or canceling a line that affects the total.
3. Prevent processing the same request twice on retries (idempotency); otherwise totals can be double-added.
4. Ensure **every write path**, including ingestion jobs and admin tools, goes through the synchronization mechanism.
5. Control concurrent writes, lock ordering, isolation levels, and order status validity.
6. Provide tooling to recompute the cache from the source when drift is detected.

A transaction **does not automatically keep two values consistent** if update logic is flawed or a write path updates only one table. In systems demanding strong integrity, consider **stored procedures/triggers, restricting write access through a single controlled path, transactions, and reconciliation checks**, depending on design.

### 8.3. Warning About Recompute-and-Overwrite

A seemingly simple approach is:

~~~text
1. INSERT order line.
2. SELECT SUM(...) from all order lines.
3. UPDATE cache SET total_amount = computed total.
~~~

If two concurrent transactions run this way, each might compute the sum while **not seeing the other's uncommitted row**, then overwrite with a deficient result. Under varying isolation levels and operation orders, an **appropriate concurrency design** is needed; merely "wrapping commands in BEGIN/COMMIT" is not a universal solution.

For critical data, prove correctness under concurrent load rather than only testing statements sequentially.

## 9. Checking Drift and Rebuilding Derived Data

A derived copy is only reliable when **drift can be measured** against the authoritative source.

### 9.1. Query to Find Incorrect or Missing Cache Rows

On the Section 6 tables and Section 8 cache table:

~~~sql
SELECT
    o.order_id,
    COALESCE(
        SUM(i.quantity * i.unit_price_at_order),
        0::NUMERIC
    ) AS calculated_total_amount,
    c.total_amount AS cached_total_amount
FROM sales_orders AS o
LEFT JOIN sales_order_items AS i
  ON i.order_id = o.order_id
LEFT JOIN order_total_cache AS c
  ON c.order_id = o.order_id
GROUP BY o.order_id, c.total_amount
HAVING c.total_amount IS DISTINCT FROM
       COALESCE(SUM(i.quantity * i.unit_price_at_order), 0::NUMERIC)
ORDER BY o.order_id;
~~~

`IS DISTINCT FROM` in PostgreSQL compares while handling `NULL`: if the cache **has no row**, `c.total_amount` is NULL and is recognized as differing from the computed total (even a total of 0). The query detects **both numerical errors and missing cache rows**.

If the system allows lagging cache updates, distinguish **temporary drift within SLA** from **overdue drift**. You can track `recalculated_at`, source write time, and data versions; do not flag every momentary discrepancy as an error if the design accepts eventual consistency.

### 9.2. Recovery Workflow When Cache Drifts

1. Identify the **source of truth**, the summation formula definition, and rounding rules.
2. Isolate affected records, impact scope, and when drift began.
3. Block or protect write paths that could cause further drift; handle concurrent changes properly.
4. **Recompute from original data** in a safe update workflow without treating the existing cache as authoritative.
5. Re-reconcile and log rows fixed, before/after discrepancies, reason, and timestamp.
6. Fix root cause: line edit missing cache update, job double-retry, failed refresh, late-arriving data, etc.

In production, backfill design must account for locks, isolation levels, versions, and potential data mutations during recomputation. An `UPDATE cache = SUM(...)` command run directly under heavy load can **reintroduce drift** if synchronization is not engineered properly.

### 9.3. Metrics to Monitor

| Metric | Meaning | Control suggestion |
|---|---|---|
| **Mismatched cache row rate** | How many orders have derived totals differing from the source. | Periodic or sampled reconciliation. |
| **Absolute discrepancy** | Total variance in money, quantities, or record count. | Alert based on data criticality. |
| **Update lag** | How far the cache/mart lags behind the source. | Tie to read SLA and intended usage. |
| **Refresh failure rate** | Number of times materialized view/read model failed to refresh. | Alerts, controlled retries, backlog handling. |
| **Rebuild duration** | Resource cost to recover from the authoritative source. | Test periodically on sufficiently large data. |
| **p95/p99 query time** | Did users actually see improvements after denormalization? | Compare before/after under similar load. |
| **Write and storage cost** | Extra I/O, WAL, indexes, and disk space from duplicate data. | Measure increase when enabling sync mechanisms. |

Measuring only faster read queries while ignoring drift rates and write costs makes a denormalization evaluation incomplete.

## 10. Business Snapshots Are Not Necessarily Flawed Design

### 10.1. Price at Sale Time vs. Current Price

Suppose product `product_id = 201` previously sold at `150000`. Today the store changes `products.current_list_price` to `170000`.

In `sales_order_items`, `unit_price_at_order` keeps `150000`. This is **not a copy to synchronize** with current pricing; it is the **finalized price of a historical transaction**.

~~~sql
UPDATE products
SET current_list_price = 170000.00
WHERE product_id = 201;

-- Prices on old order lines remain unupdated:
SELECT order_id, line_no, unit_price_at_order
FROM sales_order_items
WHERE product_id = 201
ORDER BY order_id, line_no;
~~~

Never "sync" all old order prices to the new list price. Doing so corrupts documents and reconciliation.

### 10.2. Name/Address Captured at Invoicing Time

An invoice may need to store `bill_to_name` and `bill_to_address` at issuance time. A customer may later change their display name or address, yet details on an issued invoice **must not necessarily change**.

In this case:

- `customers.current_address` describes the current address.
- `invoices.bill_to_address` describes the **address used on that specific document**.

The two columns may hold the exact same string at creation time, yet they **do not share the same time dependency and do not need to stay equal**. These are **two distinct business facts**, even if they resemble duplicate data.

### 10.3. Do Not Use Snapshots to Hide Flawed Data Sources

A snapshot requires:

1. A clear **capture timestamp or finalizing event**.
2. A named **distinct meaning**, e.g., `shipping_address_at_checkout` or `unit_price_at_order`.
3. Defined **immutability or document amendment rules**, not arbitrary edits.
4. Sufficient **source and history** to explain why it differs from current data.

If `orders.customer_name` is called a snapshot yet the application sometimes updates it when the customer changes and sometimes leaves it alone, that is a **contradictory data contract**, not healthy denormalization.

## 11. Consistency Levels Must Be Explicitly Stated

Not every copy needs to update in the same transaction. However, the **consistency policy** must match the decision the user or system makes.

| Policy | Interpretation | Suitable example | Risks to manage |
|---|---|---|---|
| **Same transaction** | Source and derived data update atomically per rules. | Order total needed immediately during checkout settlement. | Multiple write paths, contention, wrong delta, higher write latency. |
| **Post-commit via event/job** | Copy updates asynchronously; lag window exists. | Search pages, recommendation lists, read models. | Lost events, duplicate processing, out-of-order delivery, backlogs. |
| **Scheduled refresh** | Copy reflects data as of a recent point in time. | Daily dashboards, internal reports. | Stale data and failed refreshes. |
| **Business snapshot** | Value retained as a fact of the finalizing time. | Order line price, invoice address. | Must not accidentally sync with current values. |

### 11.1. Eventual Consistency Does Not Mean "Arbitrarily Slow"

If the design permits lag, explicitly document:

- **Expected lag and acceptable bounds**, e.g., dashboard updates on a published cycle.
- **Behavior when the copy is not ready:** hide figures, show last updated timestamp, fall back to authoritative source, or accept stale data.
- **Handling duplicate or out-of-order events:** event IDs/versions, idempotent operations, reconciliation.
- **Recovery methods** when queues fail and the read model must be re-ingested.

Do not promise "real-time" if the actual sync pipeline can lag or fail unobserved.

### 11.2. Source of Truth Specification

Each derived attribute needs a brief specification:

~~~text
Derived data name: order_total_cache.total_amount
Source of truth: sales_order_items.quantity,
                 sales_order_items.unit_price_at_order
Formula: SUM(quantity × unit_price_at_order)
Scope: one sales_orders.order_id
Update timing: within order-line modification transaction
On edit/delete: add/subtract corresponding delta, with concurrency control
On drift: reconcile and recompute from sales_order_items
Owner/team responsible: Order domain owner
~~~

For real systems, the specification must include taxes, promotions, shipping, foreign currencies, and rounding rules. Do not treat the article's simplified summation as a production billing formula.

## 12. Denormalization in Data Warehouses and Non-Relational Systems

### 12.1. OLTP and OLAP Have Different Goals

| Context | Typical priorities | Modeling approach |
|---|---|---|
| **OLTP** – placing orders, updating inventory, payments | Accurate transactions, consistent updates, clear constraints. | Typically starts from a sound relational model normalizing entities. |
| **OLAP** – revenue reporting, trend analysis | Scanning/aggregating large data volumes, filtering by analytical dimensions. | Star schemas, fact/dimension tables, periodic summary tables, or appropriate denormalization forms. |
| **Read model** – product/order screens | Fast reads matching fixed display shapes. | May combine derived fields; needs ingestion and refresh mechanisms. |

Do not judge a data warehouse schema **solely** by the criterion "every fact belongs in exactly one table," which fits transactional systems. Conversely, just because analytical warehouses allow redundancy does not mean ignoring grain definitions, sources, and numerical accuracy.

### 12.2. Nested Data in Document Stores

A document can hold an order together with its list of order lines:

~~~json
{
  "order_id": 1001,
  "customer_id": 101,
  "items": [
    {"product_id": 201, "quantity": 2, "unit_price_at_order": 150000},
    {"product_id": 202, "quantity": 1, "unit_price_at_order": 85000}
  ]
}
~~~

This can be a suitable model if **orders and lines are typically read/written together**, document size stays within DBMS limits, and transaction rules are met.

However, copying **current product details** into millions of order documents without change governance recreates synchronization issues similar to relational models. Choosing SQL or NoSQL does not eliminate the question: **which data is authoritative, and how is each copy updated?**

### 12.3. Distinguishing Cache, Replica, and Denormalization

- **Cache** holds copies of results or data for fast access. A cache can reside inside the DBMS, application, or a separate service.
- **Replica** is typically a copy of data for availability or read scaling without necessarily altering data structure.
- **Denormalization** is altering representation to store extra derived data or combine information for a purpose.

These three concepts may relate, but are **not synonymous**. For example, reading from a replica of a 3NF schema does not turn that schema into a denormalized one.

## 13. Intentional Denormalization Decision Process

### 13.1. Decision Flowchart

~~~mermaid
flowchart TD
    A["Query or report is slow"] --> B{"Measured on representative<br/>workload and data?"}
    B -->|No| M["Measure time, I/O,<br/>plans, and frequency"]
    M --> B
    B -->|Yes| C{"Tried optimizing JOINs,<br/>indexes, queries, N+1?"}
    C -->|No| O["Optimize access model first"]
    O --> C
    C -->|Yes| D{"Clear benefit from<br/>pre-storing data?"}
    D -->|No| K["Keep normalized model"]
    D -->|Yes| E{"Authoritative source, update<br/>method, and SLA defined?"}
    E -->|No| P["Not ready:<br/>design sync mechanism"]
    E -->|Yes| F{"Drift checks, backfill,<br/>and rollback ready?"}
    F -->|No| P
    F -->|Yes| G["Test denormalization<br/>on representative load"]
    G --> H{"Read gains outweigh<br/>write cost and risk?"}
    H -->|No| K
    H -->|Yes| I["Deploy with monitoring<br/>and clear data ownership"]
~~~

The diagram is a **mental framework**, not an automated pipeline. Some analytical systems are designed denormalized from the start because query patterns are known upfront. Even then, data definitions, sources, and update rules are still required.

### 13.2. Mandatory Pre-Implementation Checklist

1. **What is the specific problem?** Which query, on which screen/report, with how many reads and rows?
2. **Baseline measurements?** p50/p95/p99 latency, I/O, CPU, report runtime, wait times.
3. **Were lower-risk solutions tried?** Indexes, proper JOINs, pagination, avoiding N+1, query optimization.
4. **What is the extra data?** Same-semantics copy, computable aggregate, or independent business snapshot?
5. **Where is the source of truth?** Which table, event, or version?
6. **Required freshness?** Same transaction, after a few seconds, scheduled, or immutable once finalized?
7. **Who updates it and via which paths?** Regular write paths, imports, jobs, retries, edits/deletes, backfills.
8. **Is it concurrency-safe?** Conflict handling, event ordering, idempotency, isolation levels.
9. **Are reconciliation tools in place?** Drift-detection queries, dashboards, alerts, and responsible owner.
10. **Can it be rebuilt from the source?** If not, is that information truly just a copy?
11. **How much does cost increase?** Storage, WAL/logs, indexes, write latency, code paths, testing.
12. **Stop or rollback criteria?** When drift exceeds thresholds, queries do not improve, or operational costs grow too large.

Without a **source of truth**, **synchronization mechanism**, and **verification method**, there is a strong sign the design is creating data debt rather than a controlled optimization.

## 14. Mistakes and How to Handle Them

| Misconception or mistake | Consequence | Proper approach |
|---|---|---|
| "JOINs are slow, so copy everything into one table." | Excessive redundant data; complex updates. | Measure queries, indexes, and JOINs first; choose copies for specific needs. |
| "Denormalization means no foreign keys needed." | Orphan records and loss of source control. | Keep constraints in the write model and govern links in read models. |
| "Having a cache guarantees the total is always right." | Cache may be unupdated, double-retried, or miss deletions. | Design synchronization, idempotency, reconciliation, backfill. |
| "BEGIN/COMMIT automatically keeps the cache consistent." | Same commit with flawed logic still produces bad data. | Protect all write paths, control concurrency, and enforce business rules. |
| "Price at sale must sync with current price." | Corrupts transaction history. | Distinguish finalized snapshots from current prices. |
| "Materialized views auto-update when source tables change." | Reports can become stale. | Establish clear refresh schedules and SLAs. |
| "Duplicate columns in two places always indicate flawed design." | Risks deleting meaningful snapshots or historical values. | Check effective timestamps and semantics of each fact. |
| "Just adding an index to the cache solves it." | Does not solve data drift or write costs. | Evaluate the entire data lifecycle. |
| "Valid sample rows mean FDs always hold." | Misunderstood functional dependencies, wrong decomposition. | Verify business rules across all valid states. |
| "NoSQL has no redundancy issues." | Copies inside documents can still drift. | Design authoritative sources, updates, and reconciliation. |
| "Every dashboard must be instantaneously accurate." | Unnecessarily high sync costs. | Classify metrics by freshness requirements and risk. |
| "Denormalized data only needs to be created once." | Late data, historical revisions, and pipeline errors make reports stale. | Maintain refresh, correction, and rebuild processes. |

## 15. Self-Check Questions and Case Exercises

### Question 1. Accidental Copy or Intentional?

The `orders` table stores `customer_name` which is always expected to match `customers.customer_name`. There is no update path when customers rename themselves, and no metrics proving optimization is needed. Is this intentional denormalization or a flawed design?

**Answer:** this is **unmanaged redundancy**, very likely a flawed design. First JOIN from the customers table; if a copy is needed to optimize reads, define the authoritative source, sync rules, and effectiveness measurements.

### Question 2. How Does a Snapshot Differ from a Copy?

An order created last month has `unit_price_at_order = 150000`. Today the product is listed at `current_list_price = 170000`. Should the old order be updated to 170000 so there is "no data drift"?

**Answer:** no. The two columns have **different meanings and timestamps**; purchase-time prices must preserve history according to document rules.

### Question 3. Checking Derived Totals

An order has two lines: `2 × 100000` and `1 × 50000`. The cache records `total_amount = 240000`. What is the correct total under the simple formula, and what should be done?

**Answer:** the correct total is **250000**. Verify the formula, find why there is a 10000 discrepancy, reconcile, and recompute from source data via a safe workflow. Do not manually patch the cache and ignore the update bug.

### Question 4. Designing Lag Tolerance

An internal dashboard can refresh on a 15-minute cycle, while a payment feature must finalize the exact amount before charging. Should both use the same summary table refreshed every 15 minutes?

**Answer:** not by default. The dashboard can use lagging data per its SLA; the payment flow needs source/transactional accuracy matching requirements and must not use a stale total as a finalized amount.

### Question 5. Optimizing Before Denormalizing

A query listing a customer's orders is slow, and `sales_orders.customer_id` lacks a suitable index. Which step should be tried first?

**Answer:** inspect the `EXPLAIN` plan, row counts, filters, and consider an index on `customer_id` along with pagination techniques. There is no need to immediately copy all customer data onto orders.

### Question 6. Are Materialized Views Instantaneously Consistent?

After adding an order line, `order_totals_mv` still displays the old total. Is this always a severe data bug, or can it be intended behavior?

**Answer:** it can be intended if the materialized view is defined to be **refreshed on a schedule** and users understand the lag. If the screen promises real-time figures without refreshing, the design fails to meet requirements.

### Question 7. Does Having a Transaction Make It Safe?

Two transactions concurrently add order lines; each computes `SUM` over the rows it sees and overwrites the cache total. Even though each transaction uses `BEGIN/COMMIT`, can drift occur?

**Answer:** yes. Depending on isolation levels and execution order, transactions may not see each other's uncommitted data, resulting in overwriting with a deficient total. You must design locking, atomic delta updates, or appropriate coordination mechanisms.

### Question 8. Why Define the Source of Truth?

Two tables both store `current_stock`, yet warehouse staff edit table A while the storefront website edits table B. What is the main issue?

**Answer:** it is unclear which data is authoritative, risking overselling or bad decisions. A source data model, stock receipt/issue transactions, update policies, and stock derivation mechanisms are needed before considering stock caches.

### Question 9. Analytical Data

A data warehouse stores city, region, and country inside the same dimension for fast analytical reporting. Can that be deemed flawed design solely because geographic data is repeated?

**Answer:** no. In OLAP, dimension modeling can prioritize analytical queries; you must still define sources, grain, change history, ETL, and reconciliation capability.

### Question 10. Planning an Optimization

Propose at least five action items before adding `order_total_cache` to a live order system.

**Suggested answer:** measure query latency; optimize SQL/indexes; define formula and source of truth; choose consistency level; design updates for insert/update/delete; test concurrency and retries; build reconciliation queries; establish backfill workflow; evaluate write/storage cost; define rollback criteria.

## 16. Takeaways

1. **Intentional denormalization** stores extra data to solve a **measurable access goal**, rather than keeping multiple copies out of design convenience.
2. You must identify the **source of truth, semantics, and effective timestamp** before concluding two columns repeat information. **Historical snapshots** can be facts independent of current values.
3. Derived data such as **total amounts, line counts, and reporting metrics** must have mechanisms for **updating/refreshing, drift detection, and rebuilding**.
4. Before denormalizing OLTP, check **JOINs, indexes, execution plans, N+1 queries, and workload** to avoid trading integrity for nonexistent gains.
5. **Same transaction is insufficient if logic or concurrency is flawed**; accurate data demands controlling all write paths, idempotency, locking/isolation levels as needed, and reconciliation.
6. Choose models by purpose: **OLTP** typically prioritizes consistent updates, while **OLAP/read models** may prioritize fast aggregations with explicit freshness SLAs.
7. The ultimate criterion is neither "fewer tables" nor "more tables," but **accurately meeting business needs with provable and controllable read, write, and operational costs**.
