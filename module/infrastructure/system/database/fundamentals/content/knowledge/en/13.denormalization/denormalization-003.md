# Controlled Duplication of Descriptive Data to Reduce Read Work

> **Chapter:** Denormalization  
> **Module:** DATABASE_FUNDAMENTALS

An employee opens the order list screen and needs to see the order code, customer name, number of order lines, total amount, and product names. In a normalized relational model, this information typically resides across multiple tables: `orders`, `customers`, `order_lines`, and `products`. Queries must join tables, aggregate order lines, and potentially perform multiple processing steps.

When data grows large or a screen is read very frequently, the development team may consider **controlled duplication of some descriptive data** at the read location to reduce joins or aggregations. This design approach falls under **denormalization**. It can make read queries simpler and faster in certain situations, while introducing the responsibility of keeping data consistent.

The crucial point is identifying **why data is duplicated**. A product name captured on an invoice to preserve the exact wording at the time of sale carries a different meaning from a product name copied into a read table for speed. Both contain duplicated data, yet their **sources of truth, update policies, and staleness tolerances differ**.

This lesson belongs to the **DATABASE_FUNDAMENTALS** module, connecting with relational modeling, keys and integrity constraints, normalization, SQL, transactions, indexes, and how data is organized to serve applications or data warehouses.

## Learning Objectives

After this lesson, you can:

1. Explain denormalization and distinguish it from normalized design.
2. Recognize types of descriptive data commonly duplicated to reduce JOINs, aggregations, or multi-source access.
3. Distinguish between **business historical snapshots** and **read-optimized copies**.
4. Choose authoritative data sources and determine whether copies are updated synchronously or asynchronously.
5. Design SQL examples with intentional duplicated descriptive data, foreign keys, and appropriate constraints.
6. Evaluate read benefits alongside write costs, storage, update lag, and recoverability.
7. Determine when to use JOINs, views, materialized views, summary tables, or copies in a read model.

## 1. Normalization and Denormalization Solve Different Problems

### 1.1. A Normalized Model Stores Each Fact in Its Proper Place

Suppose a sales system has:

- `customers`: customer profiles and current names.
- `products`: product codes and current names.
- `orders`: orders and the customers who placed them.
- `order_lines`: product, quantity, and selling price per line.

A condensed relational model:

```text
customers(
  customer_id PK,
  customer_code UNIQUE,
  display_name
)

products(
  product_id PK,
  product_code UNIQUE,
  product_name
)

orders(
  order_id PK,
  order_code UNIQUE,
  customer_id FK,
  created_at
)

order_lines(
  order_line_id PK,
  order_id FK,
  product_id FK,
  quantity,
  unit_price
)
```

Customer names are managed in `customers`; product names are managed in `products`. A product appearing in thousands of order lines still has only **one current name** in the products table. When the name changes, the system updates it in one place.

This is a benefit of normalization: reducing unnecessary redundancy and limiting update anomalies. Tables with primary keys, foreign keys, and constraints help express data relationships clearly.

### 1.2. Read Queries May Require Multiple JOINs

To display an order list with customer names and total amounts, we can query:

```sql
SELECT
    o.order_id,
    o.order_code,
    c.customer_code,
    c.display_name AS customer_name,
    COUNT(ol.order_line_id) AS line_count,
    COALESCE(SUM(ol.quantity * ol.unit_price), 0) AS total_amount
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN order_lines AS ol
    ON ol.order_id = o.order_id
GROUP BY
    o.order_id,
    o.order_code,
    c.customer_code,
    c.display_name
ORDER BY o.created_at DESC;
```

This query may be completely suitable. However, on continuously loaded screens, with large order and detail tables, or when many reports require similar aggregations, JOIN and summation overhead can become a significant portion of read load.

**Having JOINs does not mean a query is slow.** Appropriate indexes, the optimizer, table sizes, buffer caches, and data distribution all affect performance. Measure before deciding to denormalize.

### 1.3. Denormalization Is Intentional Data Duplication

For instance, one can store `customer_name_for_list` in an order read model, or store `product_name_at_sale` directly on an order line to preserve the name printed on the document.

Duplicated data can help:

- Reduce the number of tables that must be joined on reads.
- Avoid recomputing totals or counts on every request.
- Return data shaped closely to the screen/API.
- Preserve descriptive content at the time the business event occurred.
- Serve analytical queries with summary tables or periodic snapshots.

However, it raises a new question: **if the source data changes, should the copy change with it, stay unchanged, or create a new version?**

Good denormalization is not copying as much as possible. It is a purposeful decision with a data owner and consistency checks.

## 2. Before Duplicating Data, Determine the Copy's Meaning

Two designs that look alike on a diagram can carry completely different meanings.

### 2.1. Business Historical Snapshot

When a customer buys a product, the invoice usually needs to store the **name, code, unit price, and description applied at the time of sale**. If the product is renamed next month, old invoices must still display the details used when the transaction was finalized.

For example, an order line has:

```text
product_id           = 7
product_code_at_sale = "GAO-001"
product_name_at_sale = "Fragrant Rice 5 kg"
unit_price_at_sale   = 95000
```

`product_name_at_sale` is a historically meaningful snapshot. It is **not a stale copy needing synchronization to the current name**. Updating old names on every invoice whenever the catalog changes would corrupt historical records.

The source of truth for "what is the product's current name?" is `products.product_name`. The source of truth for "what name did the invoice line record at sale?" is `order_lines.product_name_at_sale`.

### 2.2. Read-Optimized Copy

An order list screen may need the current customer name. To reduce JOINs, the system can store `customer_name_cache` in a read table or projection record.

In this case, the source of truth remains `customers.display_name`. The copy solely accelerates reads and must have a synchronization policy:

- Update in the same transaction when the source changes; or
- Update asynchronously via events, background tasks, or refresh workflows; or
- Rebuild from authoritative data when needed.

A read-optimized copy can be **temporarily stale** if the design tolerates lag. It should not be mistaken for a finalized historical name.

### 2.3. Comparison Table of Both Purposes

| Criterion | Historical snapshot | Read-optimized copy |
|---|---|---|
| **Purpose** | Preserve truth at transaction time | Reduce read work |
| **Source of truth** | The finalized value within the transaction itself | Authoritative source table/service |
| **When current source changes** | Usually stays unchanged | Needs updating or accepted lag |
| **Allowed to be old?** | Old is historically accurate | Old may be a bug or accepted lag |
| **Verification method** | Reconcile against documents/policies at occurrence | Compare against source and sync lag |
| **Example name** | `product_name_at_sale` | `customer_name_cache` |

**Meaningful column naming is part of the design.** Suffixes like `_at_sale`, `_at_issue`, `_snapshot`, or `_cache` help readers understand why duplicated data exists. Even so, column names do not replace documentation and update rules.

## 3. Hands-On Example: Storing Product Descriptions at Time of Sale

Let us build a condensed model in PostgreSQL. Products retain current names and codes; orders reference customers; order lines retain foreign keys to products plus snapshots of applied descriptions and prices.

### 3.1. Creating Source Tables

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code VARCHAR(24) NOT NULL UNIQUE,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_code VARCHAR(32) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    current_price_vnd NUMERIC(18,2) NOT NULL
                      CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(30) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

These are master and basic transaction data. `products.current_price_vnd` is the current catalog price; it is not necessarily the price used for a finalized transaction.

### 3.2. Creating Order Lines Table with Descriptive Snapshots

```sql
CREATE TABLE order_lines (
    order_line_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),

    product_code_at_sale VARCHAR(32) NOT NULL,
    product_name_at_sale VARCHAR(200) NOT NULL,

    quantity NUMERIC(18,3) NOT NULL CHECK (quantity > 0),
    unit_price_at_sale_vnd NUMERIC(18,2) NOT NULL
                            CHECK (unit_price_at_sale_vnd >= 0),
    line_total_vnd NUMERIC(18,0) NOT NULL
                   CHECK (line_total_vnd >= 0),

    CONSTRAINT ck_line_total_matches_price
        CHECK (
            line_total_vnd =
            ROUND(quantity * unit_price_at_sale_vnd, 0)
        )
);
```

Key design decisions:

- `product_id` remains a foreign key to trace back to the canonical product when needed.
- `product_code_at_sale` and `product_name_at_sale` are snapshots of descriptive data at the time of sale.
- `unit_price_at_sale_vnd` is the applied price for the transaction line, not the current catalog price that can change.
- `line_total_vnd` is finalized using whole-VND rounding in this example.
- `CHECK` confirms the line total matches the stored quantity and unit price. If business rules include taxes, discounts, surcharges, or multi-step rounding, the formula must be extended per the actual billing contract.

**Why still keep `product_id`?** Name/code snapshots serve documents, while foreign keys serve linking and analytics. Storing only the product name makes it hard to reliably identify which canonical product an order line relates to, especially when two products share similar names.

### 3.3. Capturing Product Info When Creating an Order Line

Suppose order `DH-DEMO-001` already exists and product `GAO-001` currently costs `20000 VND/kg`. We pull info from the source table to record the order line:

```sql
WITH requested_line AS (
    SELECT
        1::BIGINT AS order_id,
        'GAO-001'::VARCHAR(32) AS product_code,
        1.250::NUMERIC AS quantity,
        20000.00::NUMERIC AS agreed_unit_price_vnd
)
INSERT INTO order_lines (
    order_id,
    product_id,
    product_code_at_sale,
    product_name_at_sale,
    quantity,
    unit_price_at_sale_vnd,
    line_total_vnd
)
SELECT
    r.order_id,
    p.product_id,
    p.product_code,
    p.product_name,
    r.quantity,
    r.agreed_unit_price_vnd,
    ROUND(r.quantity * r.agreed_unit_price_vnd, 0)
FROM requested_line AS r
JOIN products AS p
    ON p.product_code = r.product_code
RETURNING
    order_line_id,
    product_code_at_sale,
    product_name_at_sale,
    line_total_vnd;
```

In this example:

- Code and name are read from the current product.
- Unit price comes from `agreed_unit_price_vnd` to emphasize that the agreed price may differ from the current catalog price.
- Line total is calculated and rounded per the stated rule.
- If the product code does not exist, the JOIN inserts zero rows; the application must check the inserted row count and return an appropriate business error.

In real systems, ensure reading prices and creating order lines obey pricing policies, permissions, promotions, and transactions. This example illustrates capturing descriptive data, not a complete order settlement workflow.

### 3.4. Reading an Invoice Without Joining the Products Table

```sql
SELECT
    order_id,
    product_code_at_sale,
    product_name_at_sale,
    quantity,
    unit_price_at_sale_vnd,
    line_total_vnd
FROM order_lines
WHERE order_id = 1
ORDER BY order_line_id;
```

The query reads only `order_lines` yet displays the finalized name and code. This is a clear benefit of storing descriptive snapshots on transaction lines.

When viewing **current** product info is needed, we still JOIN:

```sql
SELECT
    ol.product_name_at_sale,
    p.product_name AS current_product_name,
    ol.product_code_at_sale,
    p.product_code AS current_product_code
FROM order_lines AS ol
JOIN products AS p
    ON p.product_id = ol.product_id
WHERE ol.order_id = 1;
```

If the product was renamed, the two name columns can differ, and that is right: one describes the **historical transaction**, while the other describes the **current catalog**.

### 3.5. When a Product Is Renamed

```sql
UPDATE products
SET product_name = 'Specialty Fragrant Rice 5 kg'
WHERE product_code = 'GAO-001';
```

After the update:

- `products.product_name` holds the new name.
- `order_lines.product_name_at_sale` retains the old name.
- `order_lines.product_id` still references the corresponding product.
- Historical invoices are not rewritten merely because the current catalog changed its name.

This is not an update anomaly to fix; it is the **intentional preservation of truth at the time of sale**. If a product is discontinued, you usually still keep the record or apply an appropriate archival policy for historical references. Do not delete products solely to tidy up the catalog if foreign keys and retention requirements depend on them.

## 4. Read-Optimized Copies: Reducing JOINs with a Read Model

Historical snapshots answer "what was sold back then?" Another need is "which customer does this order currently belong to, and how many lines does it have?" If the order list screen reads data continuously, we can build a **read model** containing information aggregated across tables.

### 4.1. Using a View Before Storing a Copy

A `VIEW` combines tables into the data shape the application needs:

```sql
CREATE VIEW order_list_view AS
SELECT
    o.order_id,
    o.order_code,
    o.created_at,
    c.customer_code,
    c.display_name AS customer_name,
    COUNT(ol.order_line_id) AS line_count,
    COALESCE(SUM(ol.line_total_vnd), 0) AS total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN order_lines AS ol
    ON ol.order_id = o.order_id
GROUP BY
    o.order_id,
    o.order_code,
    o.created_at,
    c.customer_code,
    c.display_name;
```

Views help reuse query logic and simplify reading in application code. However, **regular views do not pre-store results** in PostgreSQL; querying a view still executes joins and aggregations according to the DBMS plan.

Therefore, views mainly reduce **complexity in calling code**, not necessarily computation work in the DBMS.

### 4.2. Using a Materialized View to Store Read Results

If data refreshed on a schedule or workflow is acceptable, PostgreSQL can store results as a **materialized view**:

```sql
CREATE MATERIALIZED VIEW order_list_snapshot AS
SELECT
    o.order_id,
    o.order_code,
    o.created_at,
    c.customer_code,
    c.display_name AS customer_name,
    COUNT(ol.order_line_id) AS line_count,
    COALESCE(SUM(ol.line_total_vnd), 0) AS total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN order_lines AS ol
    ON ol.order_id = o.order_id
GROUP BY
    o.order_id,
    o.order_code,
    o.created_at,
    c.customer_code,
    c.display_name;
```

Create a unique index to support concurrent refreshes:

```sql
CREATE UNIQUE INDEX uq_order_list_snapshot_order
ON order_list_snapshot(order_id);
```

When needing to refresh while reducing read lock times, PostgreSQL supports:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY order_list_snapshot;
```

The `CONCURRENTLY` command requires the materialized view to already be populated and have at least one qualifying `UNIQUE` index using only column names and covering all rows; the example index above meets this requirement if `order_id` is unique in the result.

**Materialized views can be stale** between refreshes. If a customer changes their name or a new order is created after a refresh, results may not reflect the latest change. You must define:

- Refresh frequency.
- Maximum acceptable lag.
- Who is responsible for running refreshes.
- How failed refreshes are detected.
- How to recover and re-refresh when needed.

Do not use materialized views for screens demanding immediate fresh data if refresh lag does not meet requirements.

### 4.3. Comparing JOIN, View, and Materialized View

| Read method | Stores a copy of results? | Work on read | Freshness |
|---|---|---|---|
| Direct JOIN | No | Performs joins/aggregations per query | Reads state visible to the transaction |
| Regular VIEW | No | Still executes the view's defining query | Reflects source tables per query snapshot |
| MATERIALIZED VIEW | Yes | Reads stored results, usually less computation | Can lag until the next refresh |

A materialized view is a form of storing derived results for reading. It **does not continuously auto-sync** with source tables.

## 5. Application-Managed Denormalized Read Table

If more flexible updates than materialized views or custom API shapes are needed, a system can create a **read table / projection table**.

Simple table example:

```sql
CREATE TABLE order_list_read (
    order_id BIGINT PRIMARY KEY,
    order_code VARCHAR(30) NOT NULL,
    customer_name VARCHAR(150) NOT NULL,
    line_count INTEGER NOT NULL CHECK (line_count >= 0),
    total_vnd NUMERIC(18,0) NOT NULL CHECK (total_vnd >= 0),
    refreshed_at TIMESTAMPTZ NOT NULL
);
```

This table duplicates `customer_name`, `line_count`, and `total_vnd` so the screen reads one row per order. It is a **derived read model**, not an independent source of truth for customers or order details.

### 5.1. Synchronous Update in the Same Database

If the source change and copy reside in the same DBMS, both can be updated in **one transaction**. For example, renaming a customer's display name and refreshing the read row for one related order:

```sql
BEGIN;

UPDATE customers
SET display_name = 'An Nguyễn'
WHERE customer_id = 1;

INSERT INTO order_list_read (
    order_id,
    order_code,
    customer_name,
    line_count,
    total_vnd,
    refreshed_at
)
SELECT
    o.order_id,
    o.order_code,
    c.display_name,
    COUNT(ol.order_line_id),
    COALESCE(SUM(ol.line_total_vnd), 0),
    CURRENT_TIMESTAMP
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
LEFT JOIN order_lines AS ol ON ol.order_id = o.order_id
WHERE o.order_id = 1
GROUP BY o.order_id, o.order_code, c.display_name
ON CONFLICT (order_id) DO UPDATE
SET
    order_code = EXCLUDED.order_code,
    customer_name = EXCLUDED.customer_name,
    line_count = EXCLUDED.line_count,
    total_vnd = EXCLUDED.total_vnd,
    refreshed_at = EXCLUDED.refreshed_at;

COMMIT;
```

This is a **structural illustration** that only refreshes the read row for `order_id = 1`. In real systems, if a customer has many orders, renaming a customer can affect many read rows; all dependent rows must be refreshed or another read model chosen so orders do not retain old cached names. If processing asynchronously, use an actual source version to detect stale events rather than assigning a shared constant to all updates.

The benefit of synchronous updates is that the copy and source can commit or roll back together. In return, transactions last longer, add locks and write work; if updating multiple source tables, lock ordering must be controlled to prevent deadlocks.

### 5.2. Asynchronous Update via Events

In distributed systems, a source service can emit events such as:

```json
{
  "event_id": "evt-1001",
  "event_type": "OrderConfirmed",
  "order_id": 1,
  "source_version": 7,
  "occurred_at": "2026-12-15T09:30:00Z"
}
```

The read service consumes the event and updates `order_list_read` afterward. This decouples read/write loads, but introduces **consistency lag**: an order is confirmed in the source while the read screen may not update immediately.

Safeguards needed:

- **Outbox pattern:** write source changes and outgoing events in the same transaction to avoid committing data while losing events.
- **Idempotency:** reprocessing an event must not duplicate records or double-add totals.
- **Source versioning:** reject or purposefully handle late-arriving events with older versions.
- **Retries and dead-letter:** have ways to handle failing events rather than silently dropping them.
- **Rebuild/reconciliation:** ability to rebuild the read model from source data or event history.
- **Lag monitoring:** measure the time from source commit to when the copy is updated.

Do not merely send a message from the application **after** commit and hope sending always succeeds. If the process crashes between commit and send, the copy will miss the change. Outbox is one way to close that gap.

## 6. Copy Update Rules and Source of Truth

A denormalized table must clearly answer three questions:

1. **Where is the source of truth?** Which table or service has authority over the right value?
2. **When does the copy change?** Same transaction, right after an event, or on a schedule?
3. **How is drift detected and fixed?** Are there versions, timestamps, reconciliation, or rebuild processes?

### 6.1. Update Policy Matrix

| Duplicated data | Purpose | Appropriate policy |
|---|---|---|
| `product_name_at_sale` | Preserve historical invoice content | Do not sync when current product name changes |
| `unit_price_at_sale` | Preserve price applied at transaction | Do not replace with current list price |
| `customer_name_cache` in read table | Quickly display current name | Update with source or accept monitored lag |
| `line_count`, `total_vnd` in read model | Avoid re-aggregating on reads | Update per transaction/event or scheduled refresh |
| `daily_sales_total` | Daily reporting | Define cutoff time, late data, and closed-period adjustments |

There is no single policy for every column. If `customer_name_cache` is treated like historical data, it will fail to reflect current names. If `product_name_at_sale` is updated to match the current catalog, it corrupts history.

### 6.2. Naming and Source Documentation

Names should reflect intent:

- `product_name_at_sale`: snapshot of name at time of sale.
- `customer_name_cache`: copy of current name for read serving.
- `total_vnd_cached`: derived total maintained for fast reads.
- `daily_sales_snapshot`: finalized periodic aggregate.

Names should be paired with brief design documentation or metadata specifying **source**, **update rules**, **lag**, and **rebuild procedure**. Do not leave future developers guessing whether a duplicated column is historical or cached.

## 7. Anomalies and Risks from Data Duplication

Denormalization can reduce read work while increasing the cost of maintaining correctness.

### 7.1. Update Anomalies

If `customer_name` is copied into 100,000 orders and the system wants to display the current name, renaming a customer may require updating many rows. Updating only partially leaves the same customer appearing with multiple cached names.

If the column is named `customer_name_at_order` meaning the name at placement time, differing values **can be completely valid**. Problems arise only when the copy's meaning is undefined.

### 7.2. Insert and Delete Anomalies

- **Insert:** trying to create a read order record before a source order exists can introduce orphan data.
- **Delete:** deleting a customer from the source table may leave the copy holding the old name; this might be a historical retention requirement or a bug depending on semantics.
- **Update:** a write path forgetting to update the copy causes source and read data to diverge.

A copy must not be treated as an independent source if created solely for speed.

### 7.3. Stale Data and Lag

In asynchronous models, an older event can arrive after a newer one. Without version checks, the copy can be **rolled back** to an older state.

For example:

| Event | Version | Content |
|---|---:|---|
| First `CustomerRenamed` | 8 | Name = An Nguyễn |
| Newer `CustomerRenamed` | 9 | Name = An Trần |
| Late version 8 event | 8 | Risk of overwriting version 9 name |

The fix is keeping `source_version` or a reliable version sequence and applying only qualifying changes. Timestamps alone may be insufficient if clocks drift across systems or two events share the same timestamp.

### 7.4. Storage and Write Costs

Duplicating names, codes, and aggregates increases storage. Copying a long attribute into millions of rows can substantially enlarge storage and indexes. Each source update can generate many update operations, WAL, locks, and backup load.

Also consider:

- Number of records affected per update.
- Size of duplicated values and number of indexes containing the column.
- Read frequency versus write frequency.
- Data growth rate and retention period.
- Cost of rebuild or refresh.

## 8. Denormalization Does Not Replace Keys and Integrity Constraints

Suppose `order_list_read` duplicates `customer_name`. A foreign key from `order_list_read.order_id` to `orders.order_id` protects that the source order exists. However, it **does not prove `customer_name` matches `customers.display_name`**.

Similarly, `product_name_at_sale` can validly differ from `products.product_name`. Do not add a constraint equating those two values if the intent is preserving a historical snapshot.

Protection layers must be distinguished:

| Mechanism | What does it protect? | What does it not automatically protect? |
|---|---|---|
| `PRIMARY KEY` | Row identity within a table | Whether copies accurately reflect the source |
| `FOREIGN KEY` | Reference to an existing source row | Whether duplicated descriptions share meaning/version |
| `UNIQUE` | No duplicate keys within declared scope | Freshness of cached data |
| `CHECK` | Conditions on values within a row | Aggregations across multiple rows or tables |
| **Transaction** | Operations in transaction scope commit/rollback together | Automatic sync with external systems |
| **Versioning/events** | Can detect stale or duplicate events by design | Correctness if source emits wrong events |
| **Reconciliation** | Detects drift between copies and source | Preventing drift at the moment it occurs |

If duplicating data between two tables in the same DBMS, it can be maintained within one transaction. If the copy lives in another service or warehouse, distributed consistency must be designed with agreed intermediate states.

## 9. When Should You Denormalize?

### Signs to Consider It

- A common read query must join many tables or aggregate many rows.
- The same computation is repeated across many screens/APIs.
- Read latency has been measured and is an actual issue.
- Data is read far more often than updated, or bounded update lag is acceptable.
- There is a clear source of truth and copy rebuild process.
- The read model has a significantly different shape from the write model.

### When Not Yet to Do It

- Performance has not been measured and the slow query is unknown.
- Only a few small tables exist, and JOIN queries already meet requirements.
- Descriptive data changes very frequently and immediate reads are required.
- Source of truth or update authority cannot be identified.
- No way to handle failed events, stale copies, or rebuilds.
- Duplicated values are sensitive or create security/compliance risks outweighing benefits.
- Copies would blur historical and current meanings.

### Decision Process

1. Measure current queries: duration, call volume, rows read, execution plan, and latency under representative load.
2. Identify work to reduce: JOINs, GROUP BYs, aggregations, cross-service calls, or data transfer.
3. Choose the **duplication type**: historical snapshot, materialized view, read model, or cache column.
4. Define source of truth, update policy, maximum lag, and write authority.
5. Build drift detection, retries, rebuilds, and reconciliation.
6. Test with realistic data; compare reads, writes, storage, and operability.
7. Deploy only when measured benefits exceed added costs and risks.

## 10. Measuring Effectiveness Before and After Denormalization

Do not conclude "fewer JOINs must be faster." A DBMS can optimize JOINs well; copies can increase write and index costs.

At minimum, measure:

| Measurement group | Metrics or questions |
|---|---|
| **Reads** | p50/p95/p99 latency, throughput, rows/blocks read, CPU |
| **Writes** | INSERT/UPDATE duration, lock waits, WAL, deadlocks, throughput |
| **Freshness** | lag from source to copy, event backlog count |
| **Consistency** | mismatched records in reconciliation, recovery time |
| **Storage** | table, index, copy, and backup sizes |
| **Operations** | refresh/rebuild time, failure rate, recoverability |

In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` helps evaluate execution plans and buffer/disk access for real queries. `EXPLAIN ANALYZE` **executes the query**; exercise caution with write queries and production load. Test on a data replica or suitable staging environment.

If the initial query is slow due to a missing index or non-selective filter, adding an appropriate index can solve the issue with less risk than maintaining a copy. Denormalization is **an architectural choice**, not a default optimization step.

## 11. Data Duplication in APIs and Data Warehouses

### 11.1. APIs Can Return Aggregated Read Structures

An order list API can return:

```json
{
  "order_code": "DH-DEMO-001",
  "customer": {
    "customer_code": "KH-001",
    "display_name": "An Nguyễn"
  },
  "line_count": 2,
  "total_vnd": 145000
}
```

The JSON object above is a **returned payload shape**, not necessarily reflecting storage table structure. An API can aggregate across tables, read from a materialized view, or use a read model. Repeating `display_name` in JSON responses does not mean storing it redundantly in every transactional table.

### 11.2. Data Warehouses Often Store Intentional Derived Data

In a data warehouse, daily or per-product summary tables may contain:

- `sales_date`.
- `product_key` or product code at time of sale.
- `quantity_base` in standardized units.
- `sales_amount_vnd`.
- `order_count`.

These aggregates repeat results computable from detailed fact tables. They make reports fast, but you must specify **metric definitions, cutoff times, conversion rules, and late-arriving data handling**.

For example, total rice weight in kg can sum `1.250 kg` and `500 g` after normalizing to `1.750 kg`. Do not add `2 L` into the same mass metric. Similarly, USD and VND revenue must be grouped by currency code or converted using exchange rates with clear sources and timestamps.

### 11.3. Do Not Lose Traceability

A summary table should allow answering:

- Which source and time period was it built from?
- Which calculation rules were applied?
- Has late-updated data been processed?
- Can it be rebuilt from detailed data?
- If metric definitions change, is old data kept, recomputed, or versioned?

Denormalization in a data warehouse can be a normal part of analytical design. Yet **every copy still requires clear semantics, lineage, and refresh workflows**.

## 12. Common Misconceptions

| Misconception | More accurate understanding |
|---|---|
| "Denormalization is broken normalization design." | It is an intentional choice when backed by clear rationale and controls; not automatically a bug. |
| "Fewer JOINs are always faster." | Must measure; indexes, query plans, and buffer caches can make JOINs very efficient. |
| "Views already store data for fast reads." | Regular views do not store results; materialized views store refreshed results. |
| "All duplicated descriptive data must sync with the current source." | Historical snapshots must remain fixed in time; caches need sync policies. |
| "Keeping product names on invoices is a cache." | That is historical data if the name must reflect the document at sale time. |
| "Having a foreign key means descriptive copies are always right." | FKs protect links, not whether duplicated descriptions are fresh/accurate to the source. |
| "Updating the source and then emitting an event is enough." | The process can crash between steps; an outbox or equivalent reliable mechanism is needed. |
| "Events arriving later are always newer." | Events can arrive out of order; reliable versioning or ordering rules are needed. |
| "Summary tables can completely replace detailed data." | Summaries are usually insufficient for traceability or recomputation under new definitions. |
| "Storing both raw and standardized quantities has no risk." | Two copies can drift; rules/versions must be stored with reconciliation checks. |
| "Refreshing materialized views hourly is always fine." | Frequency must match freshness requirements and staleness tolerance. |
| "Denormalization only increases storage." | It also increases write costs, locks, WAL, backups, synchronization, testing, and incident work. |

## 13. Self-Check Exercises

**Question 1.** In a normalized model, the current customer name is stored in `customers`. Why is there no need to copy the name into every order if the screen can JOIN?

**Question 2.** An invoice must preserve the exact product name on the sale date. If the product is renamed afterward, should `product_name_at_sale` be updated? Why?

**Question 3.** Distinguish `product_name_at_sale` from `customer_name_cache` in a read table.

**Question 4.** Does a PostgreSQL `VIEW` automatically store JOIN and GROUP BY results? Which mechanism can store results?

**Question 5.** Why can a materialized view return stale data? What prerequisites should be reviewed when using `REFRESH MATERIALIZED VIEW CONCURRENTLY`?

**Question 6.** An `order_list_read` table duplicates customer names for fast reads. The source of truth remains `customers`. Name two ways to maintain the copy and one risk of each.

**Question 7.** Why should you avoid emitting a read-model update event after committing the source without an outbox or other reliable mechanism?

**Question 8.** Event version 8 arrives after event version 9. What information must be used to avoid rolling back the copy?

**Question 9.** An order-line table keeps both `product_id` and `product_name_at_sale`. Why can keeping both be reasonable?

**Question 10.** Denormalization reduces JOINs, but increases work in which stages? Name at least three costs.

**Question 11.** The current query is slow due to a missing index. Should you create a data copy immediately? What should be done first?

**Question 12.** When aggregating quantities `1.250 kg`, `500 g`, and `2 L`, which values can be summed together and what must be done first?

### Suggested Answers

1. Because the current name has a single management source in `customers`; copying it into every order creates redundancy and forces multi-place updates when the name changes.
2. **No**, if it is a historical snapshot. The name on the invoice must reflect data at the time of sale.
3. `product_name_at_sale` is a finalized historical fact; `customer_name_cache` is a derived copy for fast reads and must be synchronized or tolerate lag.
4. **No.** Regular views store query definitions; `MATERIALIZED VIEW` stores results as of refresh time.
5. Because source tables changed after the refresh. `CONCURRENTLY` requires the materialized view to be populated and have a suitable `UNIQUE` index over all rows, not an expression/partial index.
6. Synchronous update in the same transaction: keeps source and copy committing together, but increases write/lock work. Asynchronous update via events: reduces synchronous coupling, but introduces lag, retries, and out-of-order event risks.
7. The process can crash after commit and before sending, leaving the source changed while the read model misses the event. Outbox writes the event in the same source transaction.
8. Use `source_version` or a reliable version sequence; apply only newer events per policy.
9. `product_id` links to the canonical product entity; `product_name_at_sale` preserves the historical description of the transaction line.
10. Higher INSERT/UPDATE cost, storage and indexes, synchronization, locks/transactions, reconciliation, rebuilds, and handling failed events.
11. Not yet. Measure and inspect `EXPLAIN`/`EXPLAIN ANALYZE`, indexes, filter conditions, and data first; denormalize only if reads remain a significant bottleneck.
12. You can convert `500 g = 0.5 kg` and add it to `1.250 kg` for `1.750 kg`. `2 L` is volume and must be aggregated separately.

## Takeaways

- **Denormalization** is intentional data duplication to reduce read work, traded against write costs, storage, and consistency responsibilities.
- Distinguish **historical snapshots** from **read-optimized copies**: one preserves facts at transaction time, while the other needs clear update policies or lag tolerances.
- **Regular views** do not store results; **materialized views** and **read models** can store derived data but require refreshes, syncing, or rebuilds.
- Keep **foreign key references to source entities** when traceability is needed; duplicated descriptive data needs names and semantics clearly showing intent.
- If updating asynchronously, versioning, idempotency, retries, outbox, and reconciliation are needed to handle failed or out-of-order events.
- Denormalize only after measuring queries, identifying the source of truth, freshness requirements, and operability; read optimizations must be evaluated across the entire data lifecycle.
