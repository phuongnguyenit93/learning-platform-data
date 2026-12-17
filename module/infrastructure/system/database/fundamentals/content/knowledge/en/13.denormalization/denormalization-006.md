# Determining the Authoritative Data Source When Multiple Representations Exist

## 1. Why Does Denormalization Raise the Question "Which Copy Is Right?"

An e-commerce system needs to display an order list quickly. In the database, each purchased line is stored in `order_items`, yet the list screen immediately needs **each order's total item amount**. To avoid summing dozens of product lines on every read, the development team adds `orders.items_total_vnd`.

Now the same number can be represented in two ways:

- **Detail data:** `SUM(order_items.quantity * order_items.unit_price_vnd)`.
- **Stored total value:** `orders.items_total_vnd`.

If someone edits a line quantity and forgets to update the total, a single order can simultaneously show **285,000 VND** on the list page and **405,000 VND** on the detail page. Both queries execute successfully; the problem is that **the two representations have diverged**.

Similar cases occur when:

- Product names are stored in the products table, caches, search indexes, and analytical data warehouses.
- Order statuses reside in transactional tables and reporting tables.
- Inventory quantities are computed from receipt/issue transactions yet also stored as current balances.
- Customer info is synced across sales systems, CRM, and email services.
- Current product prices and finalized invoice prices **intentionally differ**.

In the **Denormalization** chapter of the **DATABASE_FUNDAMENTALS** module, this lesson answers:

> When the same information appears in multiple places, how do you determine the **source of truth**, distinguish valid copies from distinct historical facts, and keep representations consistent?

**After this lesson, learners can:**

1. Distinguish authoritative data, derived values, replicas, caches, snapshots, and aggregates.
2. Identify the authoritative source **per business fact**, rather than picking one table as authoritative for every scenario.
3. Document update, recomputation, lag, and data ownership rules.
4. Choose between compute-on-read, in-transaction sync, and asynchronous sync.
5. Explain failures such as *dual writes*, duplicate event processing, out-of-order events, and stale reads.
6. Design SQL queries checking total discrepancies, handling concurrency, reconciling, and rebuilding derived representations.
7. Evaluate denormalization costs against query speed and scalability benefits.

Examples use **PostgreSQL**, connecting with relational modeling, keys, integrity constraints, transactions, indexes, and data warehouse operations in DATABASE_FUNDAMENTALS.

---

## 2. Core Concept: One Truth, Multiple Representations

### 2.1. What Is the Authoritative Data Source?

The **source of truth** (or *authoritative source*) is the location or mechanism recognized as having **authority to determine a specific business fact**.

Examples:

- Product profiles maintained by catalog management may be the authoritative source for **current product names**.
- Finalized line items in an order are the authoritative source for **the unit price sold on that line**.
- Confirmed warehouse receipt/issue transactions can be the authoritative source for **inventory reconciliation**, while a current balance table holds transaction-controlled state.
- In another architecture, a current inventory table is the authoritative record for stock reservations, while events serve auditing. This must be **explicitly specified by design**, not assumed universally across systems.

**The authoritative source is NOT synonymous with:**

- The table with the most columns.
- The database on the "main" server.
- The source updated most recently by system clock.
- The fastest-returning data.
- The copy users see most often.
- A table named `master` or `source_of_truth`.

A source is truly authoritative only when **business rules, write paths, constraints, and operational responsibilities** mutually recognize that role.

### 2.2. Four Common Representation Types

| Type | Nature | Example | Updated independently? |
| --- | --- | --- | --- |
| **Authoritative source** | Record/mechanism recognized to decide a fact | `products.current_price_vnd` for current list price | Yes, through valid write workflows of its owner |
| **Derived value** | Computed from other data by formula | Item total equals sum of finalized lines | Should not be manually edited if lines are the source |
| **Copy / read-optimized** (*replica, cache, read model*) | Serves fast reads, search, or distribution | Redis cache, search index, materialized view | Usually follows updates from source; must not invent facts contradicting source |
| **Historical snapshot** | Records the exact value at an event milestone | `order_items.unit_price_vnd` at placement | Must not be overwritten when current data changes |

The table above classifies roles **by purpose**, not claiming every piece of data belongs strictly to one of four boxes. A transactionally updated state table can be the authoritative source for an online decision while simultaneously being rebuilt/reconciled from an event log.

### 2.3. One Fact vs. Two Similar-Looking Facts

Suppose on 01/12, a product's list price is 120,000 VND and a customer buys at that unit price. On 05/12, the store changes the list price to 130,000 VND.

We have:

```text
products.current_price_vnd              = 130000
order_items.unit_price_vnd (01/12 order) = 120000
```

**There is no contradiction.** The two columns answer two different questions:

- "What is the current price in the catalog?"
- "What unit price did the customer accept in that past transaction?"

If the application updates `order_items.unit_price_vnd` to 130,000 just to "sync" with the catalog, the system has **corrupted history**.

Most important principle:

> Reconcile or synchronize two values only after confirming they share **the same definition, the same subject, the same point in time, and the same unit of measurement**.

## 3. Why Do Multiple Representations Exist?

### 3.1. Optimizing Read Queries

In a normalized schema, customer, order, and line-item data typically live in separate tables. To display an order list, an application may have to `JOIN`, `GROUP BY`, and sum amounts.

If this is a high-traffic repeated query, a total column or read-model table can reduce recomputation costs. That is **intentional denormalization**, not a reason to delete keys and constraints from the base model.

### 3.2. Search and Distribution

A search index may hold copies of product names, descriptions, and tags for fast text search. A Redis cache may hold popular product info. A CDN may hold copies of images or static content.

These copies may **differ structurally** from data in the DBMS, yet still require rules identifying which record is the update source and when the cache/index must be rebuilt.

### 3.3. Reporting and Analytics

An analytical data warehouse may have a `daily_sales` table holding daily revenue, while the transactional system retains detailed orders, payments, and refunds.

The summary table exists for **fast daily reads** and should not become an independent place where users edit revenue without source data.

### 3.4. Historical Data and Compliance

An invoice may store buyer name, address, and unit price at **time of issuance**. These values intentionally **do not change** with current customer profiles. They are typically **snapshots of historical facts**, not caches needing refreshes.

### 3.5. Multi-Service Systems

An application may have a product service, order service, payment service, and analytics system. Each service may own one type of data and provide events/APIs for other services to build read copies.

**You do not need microservices to need an authoritative source**; even inside a single DBMS, two columns representing the same calculation can develop drift.

## 4. Selecting the Authoritative Source per Business Fact

Instead of asking "which database is canonical?", start with a **catalog of business facts**.

### 4.1. Fact Authority Matrix

| Fact to know | Suggested authoritative source in example | Other representations | Rule |
| --- | --- | --- | --- |
| **Current** product name | `products.display_name` | Cache, search index, list page | Edit at product; propagate updates to copies |
| **Current** list price | `products.current_price_vnd` | Catalog cache, search | Never derive from prices on old orders |
| **Finalized** unit price | `order_items.unit_price_vnd` | Invoice, line reports | Do not auto-edit when price list changes |
| Product name **at placement** | `order_items.product_name_at_order` | Printed invoice | Historical snapshot, not a cache of current name |
| Quantity ordered per line | `order_items.quantity` | Order total, dashboard | If edits are permitted, update transactionally |
| Order goods total, excluding tax/shipping/discount | Formula from finalized `order_items` | `orders.items_total_vnd` and read model | Total column is derived; must recompute/reconcile |
| Current order status | `orders.status` in **example design** | Cache, dashboard | All status transitions must go through authoritative write path |
| Actual payment collection date | Confirmed and reconciled payment transactions | Cash-flow reports | Never infer solely from an order status column |
| Yesterday's product views | Telemetry events received per definition | `daily_product_views` | Aggregate with deduplication, timezone, and late-data rules |

This table reflects **architectural choices for the example**, not universal truth about payments, inventory, or accounting. With external payment gateways, authority over whether a transaction truly happened may belong to the provider; internal DB records must rely on verified, reconciled results. In an event-sourced system, events may be the authoritative source of state rather than a current-state column.

### 4.2. Checklist of Questions for Every Field

Before adding a duplicated column, document:

1. **Definition:** What does the field represent? E.g., "current price" or "price at placement"?
2. **Unit and timestamp:** VND or USD; date in UTC or Vietnam time; before or after refunds?
3. **Subject and grain:** One product, one line item, one order, or one day?
4. **Owner:** Which service/workflow is authorized to change the fact?
5. **Authoritative source:** Which row/table/event/API decides the value?
6. **Formula or sync rule:** If derived, from which fields is it computed?
7. **Freshness commitment:** Must it be consistent immediately on commit, or can it lag by seconds/minutes?
8. **Recovery:** If the copy is wrong/lost, from where can it be rebuilt?
9. **Controls and reconciliation:** How is drift detected and repaired?

If these questions cannot be answered, a new copy easily becomes an **unintended second source of truth**.

## 5. Illustrative Architecture: Orders with Pre-Stored Item Totals

Let us design a relational model with:

- `customers`: current customer profiles.
- `products`: current product catalog.
- `orders`: orders and item totals **stored for fast reading**.
- `order_items`: finalized line items, the authoritative source for computing item totals.

Diagram:

```mermaid
flowchart TB
    A["customers<br/>current customer info"] --> O["orders<br/>status + cached total"]
    P["products<br/>current name & list price"] --> I["order_items<br/>quantity + finalized price"]
    O --> I
    I --> S["SUM(quantity × unit_price_vnd)<br/>source for total calculation"]
    S -. "update / reconcile" .-> O
    P -. "snapshot at order" .-> I
    O -. "sync" .-> R["read model / analytics<br/>read copy"]
```

In the diagram, the "snapshot at order" arrow **does not mean auto-syncing prices** after placement. It depicts reading info at transaction creation time and storing it as a separate historical fact.

### 5.1. Self-Contained PostgreSQL DDL

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL
);

CREATE TABLE products (
    product_id        BIGINT PRIMARY KEY,
    sku               TEXT NOT NULL UNIQUE,
    display_name      TEXT NOT NULL,
    current_price_vnd NUMERIC(18, 0) NOT NULL
                      CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id        BIGINT PRIMARY KEY,
    customer_id     BIGINT NOT NULL
                    REFERENCES customers(customer_id),
    status          TEXT NOT NULL DEFAULT 'OPEN'
                    CHECK (status IN ('OPEN', 'CONFIRMED', 'CANCELLED')),
    items_total_vnd NUMERIC(20, 0) NOT NULL DEFAULT 0
                    CHECK (items_total_vnd >= 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE order_items (
    order_id               BIGINT NOT NULL
                           REFERENCES orders(order_id),
    line_no                INTEGER NOT NULL
                           CHECK (line_no > 0),
    product_id             BIGINT NOT NULL
                           REFERENCES products(product_id),
    product_name_at_order  TEXT NOT NULL,
    quantity               INTEGER NOT NULL
                           CHECK (quantity > 0),
    unit_price_vnd         NUMERIC(18, 0) NOT NULL
                           CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**Three characteristics to distinguish:**

1. `products.current_price_vnd` and `order_items.unit_price_vnd` are not two copies that must stay equal: one is current price and one is finalized price.
2. `order_items.quantity` and `order_items.unit_price_vnd` are inputs to the item-total formula.
3. `orders.items_total_vnd` is a **derived representation** stored for query purposes. `CHECK (items_total_vnd >= 0)` only enforces non-negativity, **not** equality with the sum of order lines.

By the example's definition:

\[
\operatorname{items\_total\_vnd}(o)
=
\sum_{i\in\operatorname{items}(o)}
\operatorname{quantity}(i)\times\operatorname{unit\_price\_vnd}(i)
\]

An order with no lines conventionally has an item total of 0. This is **not** the final payable amount formula if taxes, shipping, discounts, refunds, or rounding rules apply.

### 5.2. Inserting Data and Capturing Snapshots

```sql
INSERT INTO customers(customer_id, full_name)
VALUES (1, 'An');

INSERT INTO products(
    product_id, sku, display_name, current_price_vnd
) VALUES
    (10, 'BINH-01', 'Insulated Bottle', 120000),
    (20, 'SO-01', 'Notebook', 45000);

BEGIN;

INSERT INTO orders(
    order_id, customer_id, status, items_total_vnd
) VALUES (1001, 1, 'OPEN', 0);

-- Convention: any operation editing lines locks the orders row
-- beforehand, serializing mutations on the same order.
SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

-- Price and name are captured when adding order lines.
INSERT INTO order_items(
    order_id, line_no, product_id,
    product_name_at_order, quantity, unit_price_vnd
)
SELECT 1001, 1, product_id, display_name, 2, current_price_vnd
FROM products
WHERE product_id = 10;

INSERT INTO order_items(
    order_id, line_no, product_id,
    product_name_at_order, quantity, unit_price_vnd
)
SELECT 1001, 2, product_id, display_name, 1, current_price_vnd
FROM products
WHERE product_id = 20;

-- Compute derived value in the same transaction.
UPDATE orders AS o
SET items_total_vnd = (
    SELECT COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
    FROM order_items AS i
    WHERE i.order_id = o.order_id
)
WHERE o.order_id = 1001;

COMMIT;
```

After commit:

| order_id | line_no | product_id | quantity | unit_price_vnd | Line total |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1001 | 1 | 10 | 2 | 120000 | 240000 |
| 1001 | 2 | 20 | 1 | 45000 | 45000 |

`orders.items_total_vnd = 285000`.

**Limitation to understand:** `BEGIN ... COMMIT` groups these statements into one transaction, but keeping the total accurate afterward also depends on **every write path** into `order_items` following a similar protocol. If a script edits line items directly without recomputing, the total column can still drift.

Because the example uses explicit IDs, there is no IDENTITY/sequence to sync. In real applications, auto-generated IDs can be retrieved via `INSERT ... RETURNING`.

### 5.3. Catalog Price Changes Must Not Rewrite History

Suppose the next day product 10's list price increases:

```sql
UPDATE products
SET current_price_vnd = 130000,
    display_name = 'Premium Insulated Bottle'
WHERE product_id = 10;
```

When reading the catalog, product 10 has **current price 130000**. Yet line 1001/1 still has:

```text
product_name_at_order = "Insulated Bottle"
unit_price_vnd        = 120000
quantity              = 2
```

Leaving it unchanged is right: this is a **snapshot at order placement time**. Do not run a job to "sync all `unit_price_vnd` from `products.current_price_vnd`," as that corrupts historical transaction prices.

If time-effective price tables are needed, model price versions or validity intervals, locking prices only upon business confirmation.

### 5.4. Total Reconciliation Query

This checks the stored total against the source formula:

```sql
SELECT
    o.order_id,
    o.items_total_vnd AS stored_total_vnd,
    COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
        AS computed_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i
    ON i.order_id = o.order_id
GROUP BY o.order_id, o.items_total_vnd
HAVING o.items_total_vnd
    <> COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
ORDER BY o.order_id;
```

- **No rows returned**: within the data snapshot seen by the query, no mismatched orders were found.
- **Rows returned**: the derived value and the line-item formula differ; investigate the root cause before fixing.
- `COALESCE` handles orders with no lines: `SUM` on an empty set is `NULL`, whereas the defined total is 0.

This query is a **reconciliation tool**, not a replacement for write-time controls. For large databases, scanning everything every time consumes resources; design incremental or batched reconciliation.

## 6. Defining Which Copy Is Writable and Which Is Read-Only

A frequent cause of drift is **allowing multiple places to mutate the same fact**.

### 6.1. Rule: "One Decides, Many Read"

For a specific fact, define:

- **Owner:** the service/domain responsible for accepting changes.
- **Write API / transaction boundary:** the official path for mutations.
- **Authoritative fields:** the columns, tables, or event stream recognized as canonical.
- **Read models:** caches, indexes, aggregates, UI-serving tables.
- **Propagation:** how derived copies update and maximum allowed lag.
- **Repair:** where values can be recomputed or recopied from.

Examples:

```text
Changing list price:
    Product Admin API -> products.current_price_vnd
    products -> event/outbox -> search index, catalog cache

Changing order line quantity:
    Order API -> order_items.quantity
    in same transaction -> orders.items_total_vnd
    post-commit -> analytics/read model

Reprinting an old invoice:
    order_items.unit_price_vnd + product_name_at_order
    DO NOT read current price/name from products to overwrite history
```

If the search service, admin UI, and order service all independently update `products.current_price_vnd` from separate feeds without precedence rules, conflicts easily arise.

### 6.2. Authoritative Sources Can Belong to Different Systems

An enterprise may use:

- CRM as the authoritative system for **verified contact info**.
- ERP as the authoritative system for **material codes and accounting status**.
- Sales platform as the authoritative system for **accepted order lines**.
- Payment processor as the authority confirming **payment collection transactions**, after which internal systems store evidence and reconcile.

There is no requirement that all truths reside in **one physical database**. "Single source of truth" means **every fact has a clearly designated authoritative source**, not one table holding the entire company's data.

### 6.3. The Master Copy Is Not Always the Most Viewed One

A dashboard accessed a million times a day may still only be a **derived representation**. An event table rarely read may still be the **authoritative source** for auditing.

Read popularity, query speed, and convenience do not confer authority over truth.

## 7. Three Strategies for Maintaining Derived Representations

### 7.1. Strategy A — Store No Copy: Compute on Read

```sql
SELECT
    o.order_id,
    COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
        AS items_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

This query **does not depend** on `orders.items_total_vnd`; it computes from line sources.

It can be wrapped in a `VIEW`:

```sql
CREATE VIEW order_item_totals_live AS
SELECT
    o.order_id,
    COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
        AS items_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id;
```

A regular `VIEW` in PostgreSQL stores a **query definition**, not fixed materialized expression results. It reduces duplicating query logic, yet **does not automatically make queries faster**; cost still depends on execution plans and data volume.

**Advantages:** avoids introducing a separately stored total that can go stale.

**Limitations:** heavy if recomputed frequently over large sets; requires inspecting `EXPLAIN`, indexes, and caching options. Queries still follow the reading transaction's snapshot semantics.

### 7.2. Strategy B — Synchronous Within the Same DBMS Transaction

Steps:

1. Lock or coordinate the order record per concurrency rules.
2. Mutate `order_items`.
3. Recompute `orders.items_total_vnd`.
4. `COMMIT` both changes.

Example updating quantity from 2 to 3:

```sql
BEGIN;

SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

UPDATE order_items
SET quantity = 3
WHERE order_id = 1001
  AND line_no = 1;

UPDATE orders AS o
SET items_total_vnd = (
    SELECT COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
    FROM order_items AS i
    WHERE i.order_id = o.order_id
)
WHERE o.order_id = 1001;

COMMIT;
```

Applied to Section 5's data, the new total is:

\[
3\times 120000 + 1\times 45000 = 405000\ \text{VND}.
\]

**Advantage:** when all write paths obey the protocol and transactions succeed, the derived copy updates **at the same commit moment** as the detail source.

**Risks and conditions:**

- If one write path skips recomputing the total, the total still drifts.
- If multiple requests edit the same order concurrently, locking or concurrency control is needed; `SELECT ... FOR UPDATE` on **the same order row before editing lines** serializes writers obeying the convention.
- Business checks are required to prevent negative totals, post-confirmation edits, or policy violations.
- In long transactions, holding row locks increases wait times and can cause deadlocks if transactions lock multiple objects in inconsistent orders.

**Do not confuse:** Wrapping statements in `BEGIN` and `COMMIT` without update conditions/concurrency locking **does not automatically preserve all invariants**. Reading stale values and computing totals from old data can still produce lost updates or races; design ordering and computation appropriately.

### 7.3. Strategy C — Asynchronous Sync Post-Commit

Used when read representations may lag by a defined interval.

```mermaid
flowchart LR
    A["Business API"] --> T["DBMS Transaction<br/>source + outbox"]
    T --> B["Read committed events"]
    B --> Q["Queue / CDC"]
    Q --> R["Read model builder worker"]
    R --> C["Cache"]
    R --> I["Search index"]
    R --> D["Data warehouse / dashboard"]
    C -. "may lag" .-> A
```

For example, catalog price changes at 10:00, while cache updates at 10:00:02. During those two seconds:

- The authoritative DBMS holds the new price.
- The cache may still return the old price.
- A two-second lag is **acceptable** or **unacceptable**, depending on requirements.

For **displayed prices**, a minor lag may be acceptable if order settlement always verifies valid prices at acceptance time. For **inventory deduction, authorization, and payments**, making decisions solely on a lagging copy can cause severe consequences.

Do not describe asynchronous data as "always instantaneously consistent." The target is **eventual consistency** under assumptions that updates are successfully delivered, processed, and recovered.

### 7.4. Comparison Table

| Criterion | Compute on read | In-transaction sync | Asynchronous sync |
| --- | --- | --- | --- |
| Separate derived copy stored? | Not required | Yes | Yes |
| Risk of stale derived copy | Lower if reading source directly | Low post-commit if all writers comply | Has a lag window |
| Read query load | Higher when recomputing | Usually low when reading just total | Low on read store |
| Write load | Less total-maintenance work | Adds operations and locks in transaction | Write source + emit event; worker processes extra work |
| Recovery when derived copy is wrong | Re-run query | Reconcile and fix/recompute | Replay or rebuild from source |
| Complexity | Usually lowest | Medium; requires concurrency management | Higher; queues, idempotency, ordering, monitoring |
| Best suited for | Moderate data and live accuracy needs | Metrics needing source match right after commit | Search, analytics, caches, lag-tolerant read models |

**Choose based on business invariants**, not simply because Redis or a message broker is already deployed.

## 8. Avoiding "Dual-Write" Bugs When Source and Copy Live in Two Systems

### 8.1. What Is a Dual Write?

Suppose an API does:

```text
1. UPDATE products in PostgreSQL.
2. Send UPDATE to search index.
3. Return success to the user.
```

If step 1 succeeds and step 2 fails, the index retains the old product name. If reversed and the DBMS fails, the index may display an uncommitted change.

When two systems **do not participate in one atomic transaction**, never assume two calls will always succeed or fail together.

### 8.2. Transactional Outbox

A common approach is writing **source data** and an **event emission request record** inside **the same DBMS transaction**.

Example table:

```sql
CREATE TABLE outbox_events (
    event_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type    TEXT NOT NULL,
    aggregate_id  BIGINT NOT NULL,
    payload       JSONB NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at  TIMESTAMPTZ
);
```

Illustrating a product name update:

```sql
BEGIN;

UPDATE products
SET display_name = 'Premium Insulated Bottle'
WHERE product_id = 10;

INSERT INTO outbox_events(event_type, aggregate_id, payload)
VALUES (
    'ProductNameChanged',
    10,
    jsonb_build_object(
        'product_id', 10,
        'display_name', 'Premium Insulated Bottle'
    )
);

COMMIT;
```

If the transaction does not commit, both the product update and the outbox row roll back together. Once committed, a worker can read the outbox to publish events and update caches/search.

**Important limitation:** an outbox does not automatically create end-to-end "exactly once" delivery. A worker might publish an event and crash before marking `published_at`; upon restarting, it may publish a **duplicate**. Receivers must handle idempotency and safe redelivery.

A stricter implementation can use **business/idempotency keys**, versioned event records, and per-consumer processed tracking. The payload above only illustrates structure, not full operational mechanics.

### 8.3. CDC (Change Data Capture) and Business Domain Events

**CDC** reads committed database changes (e.g., from appropriate change logs) and forwards them downstream.

Distinguish:

- **Technical change:** "column `display_name` on row 10 changed value."
- **Business event:** "product name has been approved and published."

Not every column edit should be emitted as a business event. If a system requires clear business semantics, an outbox/event tied to approval workflows can be cleaner than re-emitting every raw technical mutation.

CDC transfers data efficiently yet still requires handling **lag, ordering, schema evolution, deletions, replays, checkpoints, and recovery**.

## 9. Copies Must Guard Against Duplicate and Out-of-Order Events

### 9.1. Handling Duplicates (Idempotency)

Suppose a worker receives the same event twice:

```text
event_id = evt-900
product_id = 10
display_name = "Premium Insulated Bottle"
```

If the copy operation simply **sets the name to the new value**, applying it twice yields the same state, yet side effects like incrementing counters or sending notifications might repeat. Therefore, distinguish:

- **Idempotent update:** repeating the same request does not alter the achieved state.
- **Deduplication:** recording processed event IDs to avoid re-executing unsafe side effects.
- **Delivery semantics:** queues may deliver at-least-once; do not assume every event arrives strictly once.

In event-driven total tracking, never execute `total = total + amount` unconditionally on every event delivery; it will double-count.

### 9.2. Newer Events Arriving Before Older Events

Example:

```text
version 11: name = "Premium Bottle"
version 12: name = "Premium Insulated Bottle"

Worker receives version 12 first, then version 11 afterward.
```

If the copy blindly applies "whichever event arrives last" by receipt time, it will **revert to the old name**.

One defense is storing an **object version** and applying changes only when the incoming version is newer:

```sql
CREATE TABLE product_read_models (
    product_id BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    source_version BIGINT NOT NULL CHECK (source_version >= 0)
);
```

Example when the worker has verified event `version = 12`:

```sql
INSERT INTO product_read_models(
    product_id, display_name, source_version
)
VALUES (10, 'Premium Insulated Bottle', 12)
ON CONFLICT (product_id) DO UPDATE
SET display_name = EXCLUDED.display_name,
    source_version = EXCLUDED.source_version
WHERE product_read_models.source_version
      < EXCLUDED.source_version;
```

When version 11 arrives later, the `WHERE` condition blocks overwriting version 12.

**Condition:** `source_version` must be assigned by the authoritative source **in meaningful per-product order**, and the payload must match that version. Auto-incrementing IDs or timestamps alone are insufficient to prove commit/business order under concurrency. This read model only illustrates "keep highest version"; if processing **every event strictly in order without gaps** is required, add version-gap checks, buffering/replay, or a different sync flow.

### 9.3. Late-Arriving Data and Daily Aggregations

An order occurs at 23:50 on Dec 1, yet analytics receives it at 00:05 on Dec 2. A "daily orders" report should rely on the defined **business timestamp**, not default to receipt time.

Late-arriving data can change metrics for **past days**. If a dashboard simply increments today's counter based on receipt time, historical figures will be wrong.

Define:

- Business time zone (e.g., `Asia/Ho_Chi_Minh`).
- Event occurrence time vs. recorded time.
- Deduplication key.
- Report cutoff and retroactive adjustment policies.
- Rebuild process when classification logic changes.

## 10. Caches, Read Replicas, Materialized Views, and Data Warehouses Differ

### 10.1. Application Cache

A cache such as Redis can hold:

```text
key:   product:10
value: {display_name: "...", current_price_vnd: 130000}
TTL:   300 seconds
```

Caches refresh on expiry, event receipt, or active invalidation after source updates.

**Do not treat TTL as an absolute freshness guarantee.** A 300-second TTL is merely an expiration mechanism; during the TTL window, data can be stale. For business operations requiring exact finalized prices, verify/fetch data through authoritative workflows rather than trusting a potentially stale cache.

### 10.2. DBMS Read Replica

A read replica holds a physical/logical copy of business tables. With asynchronous replication, a replica can **lag behind the write primary**.

- An app that just updated an email and immediately queries a replica may receive the old email.
- **Read-your-writes** consistency may require reading from primary or mechanisms ensuring the replica has caught up.
- Replicas should not accept independent writes that diverge from the source if the primary is designated for writes.

Replicas differ from caches in that they replicate **DBMS data and operations** via replication, not just select objects by key. Still, both can be **non-current read copies**.

### 10.3. Materialized View

PostgreSQL supports `MATERIALIZED VIEW`, storing query results as of creation/refresh:

```sql
CREATE MATERIALIZED VIEW daily_order_items AS
SELECT
    DATE(o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS business_date,
    SUM(i.quantity * i.unit_price_vnd) AS goods_total_vnd,
    COUNT(DISTINCT o.order_id) AS order_count
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
GROUP BY DATE(o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh');
```

This example counts **orders with at least one line item**, because it uses `JOIN` with `order_items`. To include empty orders, adjust the query and metric definition. It also does not filter canceled orders; hence **never call this accounting revenue** without defining payment/refund rules.

Values in a materialized view can go stale until refreshed:

```sql
REFRESH MATERIALIZED VIEW daily_order_items;
```

In PostgreSQL, `REFRESH MATERIALIZED VIEW CONCURRENTLY` has specific requirements, including a qualifying `UNIQUE` index and applicability limits; this example uses a regular refresh so prerequisites are not silently assumed.

**Regular `VIEW`** computes from base tables at query time; **`MATERIALIZED VIEW`** stores results and needs refreshing. Both can express the exact same formula while having different freshness properties.

### 10.4. Data Warehouses and Analytical Models

A `daily_sales` table in an analytical warehouse may already:

- Filter out canceled orders.
- Subtract refunds.
- Convert currencies.
- Use accounting dates rather than order placement dates.
- Aggregate by store and region.

If its definition differs from "goods total" from `order_items`, the two figures need not match. An analytical model must document its **metric contract**: formula, grain, timezone, filters, and source.

Crucially, maintain **lineage**: from a dashboard metric, trace back to datasets, transformations, and authoritative systems.

## 11. Detecting Divergent Representations

Some denormalization bugs can persist silently for weeks without reconciliation.

### 11.1. Three Types of Divergence

1. **Value divergence:** Total stored in `orders` differs from line-item sum.
2. **Freshness divergence:** Search index lags catalog by a few seconds, though it eventually catches up.
3. **Definition divergence:** One report counts "revenue" from placed orders while another uses collected payments. This is a **metric definition** error, unfixable by copying a value from one place to another.

Distinguish **anomalies needing immediate repair**, **acceptable lag windows**, and **two genuinely different facts/definitions**.

### 11.2. Comparing on the Same Snapshot

The reconciliation example comparing `orders.items_total_vnd` and `order_items` sum uses a single SQL query in Section 5.4. The query views tables under PostgreSQL's single-statement consistent snapshot semantics.

Comparing a value computed at 09:00 against a cache at 09:05 while source data changed in between does not prove a bug. Track **corresponding versions or watermarks**.

### 11.3. Useful Monitoring Metrics

| Metric | Interpretation |
| --- | --- |
| `mismatch_count` | Number of objects whose derived copy diverges from source formula |
| `mismatch_amount_vnd` | Total absolute discrepancy across checked monetary values |
| `replication_lag_seconds` | Lag between source and copy (per defined measurement) |
| `last_applied_version` | Latest version applied by consumer |
| `consumer_backlog` | Number of events awaiting processing |
| `dead_letter_count` | Failed events routed to dead-letter queue for inspection |
| `rebuild_duration` | Time to rebuild derived representation |
| `reconciliation_coverage` | Share of data reconciled within the period |
| `source_updated_at / read_model_updated_at` | Helps observe freshness; understand each field's meaning and clock |

Never measure only "job succeeded": a job can succeed while skipping records, double-processing, or applying a flawed formula.

### 11.4. Periodic Reconciliation and Discrepancy Handling

A workflow may be:

1. Select scope: orders confirmed today, recently updated products, or full batch.
2. Pull authoritative and derived data at a consistent milestone or matching version.
3. Recompute under **the exact same definition**.
4. Classify discrepancies: valid lag, missing event, duplicate processing, out-of-order, formula bug, or bad source data.
5. Once the authoritative source is confirmed and derived data is rebuildable, update/rebuild derived data through a controlled process.
6. Log results, rows fixed, repair duration, and root cause.

**Never auto-correct the authoritative source to match a cache** just because users are viewing the cache. Verify authority and freshness first.

## 12. When Is a Full Rebuild Needed?

One of the greatest benefits of designating an authoritative source is knowing **which copies can be deleted and rebuilt** without losing truth.

### 12.1. Rebuildable Derived Representations

Examples:

- `orders.items_total_vnd` can be recomputed from `order_items` **if** line details remain complete, time-accurate, and free of unmodeled adjustments.
- A search index can be rebuilt from the current products table and designated fields.
- Daily revenue reports can be rebuilt from transactions and aggregation rules if original data, rule versions, and needed history are retained.

If a copy contains manually added info **missing from the source**, it is no longer purely derived: an unmanaged second source of truth has emerged.

### 12.2. Safe Rebuild Workflow

Suppose you need to rebuild a search index:

1. Confirm schema version and transformation logic.
2. Take a source snapshot at a trackable point (e.g., log position/offset or version).
3. Build the **new** index alongside the live index serving queries.
4. Catch up on mutations occurring after the snapshot with proper idempotency and ordering.
5. Verify counts, checksums/reconciliation on key records, and sample query outputs.
6. Switch queries to the new index safely.
7. Retain rollback capability and clean up the old index after verification.

Merely "deleting the index and reloading" while source data mutates drops changes in the gap. Use **snapshot + catch-up** or appropriate write locks.

### 12.3. Incident Recovery

In a design where only the authoritative source is core data, derived copies can be rebuilt. However, rebuildability depends on:

- Source still intact with working backups/restores.
- Required historical events not deleted.
- Formulas and data model versions still reproducible.
- Sufficient system resources and time to run.
- Allowed by RPO/RTO, security, and retention limits.

A read copy must never serve as the **sole backup** for the authoritative source just because it holds many similar rows. Accidental deletions or sync bugs can propagate to copies.

## 13. Authoritative Source, Integrity Constraints, and Concurrency

### 13.1. What Do PK/FK/CHECK Protect?

In the example:

- `PRIMARY KEY(order_id,line_no)` blocks duplicate line IDs within an order.
- FKs from `order_items` to `orders` and `products` prevent dangling references.
- `CHECK(quantity > 0)` and `CHECK(unit_price_vnd >= 0)` protect value domains.

Those constraints **do not automatically guarantee**:

\[
\text{orders.items\_total\_vnd}
=
\sum \text{order\_items.quantity}\times\text{unit\_price\_vnd}
\]

because this is a **cross-row, cross-table** rule. PostgreSQL `CHECK` is designed for single-row conditions; do not put a cross-table subquery inside `CHECK` expecting it to track all mutations.

Possible approaches include:

- Do not store a separate total; compute via `VIEW`.
- Recompute inside the transaction of every write path.
- Use thoroughly designed/tested triggers.
- Use asynchronous derived representations with lag commitments, reconciliation, and rebuilds.

### 13.2. Concurrency Issues

Suppose two requests edit the same order concurrently:

- Request A increases quantity on line 1.
- Request B adds line 3.

If both compute totals from stale data snapshots, results may **overwrite** or miss the other request's changes depending on ordering and isolation.

A convention using `SELECT ... FOR UPDATE` on the `orders` row **before** mutating lines within the same transaction serializes writers **if all writers obey it**. Another option is atomic balance updates or suitable constraints/triggers, verifying invariants under your isolation levels.

Do not infer that **READ COMMITTED solves all races**, nor that `SERIALIZABLE` picks the right business rule when source data/formulas are undefined.

### 13.3. Changing Aggregation Rules

If today's goods total is simply quantity × unit price, yet tomorrow per-line discounts are introduced, the formula must be redefined:

```text
goods_total = SUM(quantity * unit_price)
discount_total = SUM(line_discount)
payable_total = goods_total - discount_total + shipping_fee + tax
```

Each metric needs a clear name and authoritative source for its components. Do not abruptly change `items_total_vnd` from "goods total" to "payable total" without updating data contracts and migration workflows.

When formulas change, derived representations may need **versioned backfill/recomputation**; historical data should preserve rules effective at the relevant time if reports require it.

## 14. Access Control and Sensitive Data When Replicating

Every copy is a place where data can **leak, over-persist, or be read with looser permissions**. Examples:

- Customer names and phone numbers from CRM synced to a search cache.
- Orders with delivery addresses ingested into an analytical warehouse.
- Data deleted or anonymized at the source still lingering in indexes or export files.

When designating an authoritative source, also govern the **data lifecycle across copies**:

| Topic | Control question |
| --- | --- |
| Write permissions | Which systems exclusively may mutate authoritative data? |
| Read permissions | Does a copy grant looser permissions than the source? |
| Personal data | Do caches/indexes/analytics genuinely need these fields? |
| Deletion or anonymization | When the source updates/deletes, how do copies keep pace? |
| Backups | Does old data persist in backups, exports, or snapshots beyond retention policy? |
| Audit | Can we trace who mutated the source, ran rebuilds, or granted access? |
| Encryption | Are transit and storage protections applied as needed? |
| Retention | Are retention periods defined per representation type? |

**Deleting at the source does not automatically delete across all copies.** Delete events can lag or be missed; track propagation, reconcile, and fulfill retention/deletion policies accordingly.

A historical snapshot kept for legal reasons and a query cache have **different retention policies**; do not apply one deletion rule blindly without checking purpose and obligations.

## 15. Decision Process: Should You Denormalize?

Before introducing redundant fields or read models, walk through six steps.

### Step 1 — Define Measurable Needs

For example, "the order list screen needs p95 under 200 ms" is a verifiable goal. "Splitting tables slows things down so we must denormalize" is an unmeasured assumption.

Collect query frequency, table sizes, `JOIN`/`GROUP BY` latency, I/O costs, and write frequency.

### Step 2 — Document Fact Definitions and Authoritative Sources

Example:

```text
Metric name: items_total_vnd
Unit: VND, integer
Grain: 1 order
Formula: SUM(quantity * unit_price_vnd)
Source: order_items lines of the order
Empty order convention: 0
Excludes: taxes, shipping fees, discounts, refunds
```

If even the formula is not agreed upon, do not replicate the metric to three places yet.

### Step 3 — Check Non-Duplicating Optimizations

Before storing separate totals, test:

- Proper indexes on join keys and filters.
- Reducing columns read.
- Aggregating at the right grain.
- Pagination instead of loading excessive rows.
- TTL caching if lag is permitted.
- Materialized views or read replicas when suitable.

The aim is fixing the **exact bottleneck** with minimum cost and complexity.

### Step 4 — Choose Consistency Policy

A field used to **finalize payment amounts** may need in-transaction source checks; a field serving **daily dashboards** can lag by a few minutes.

Explicitly decide:

- Synchronous or asynchronous update?
- Acceptable lag?
- Is read-your-writes required?
- Allowed to return stale data if source temporarily fails?
- Must wrong copies be hidden or shown with warnings?

### Step 5 — Design Sync and Recovery Mechanisms

Document:

- Where must all valid write paths route?
- Transactions, triggers, outbox, or CDC?
- How must consumers handle duplicates/out-of-order events?
- Which event ID/version provides idempotency?
- Can it rebuild from the authoritative source and history?
- How will schema migrations update derived representations?

### Step 6 — Add Verification and Operations

Create reconciliation queries, lag dashboards, backlog/mismatch alerts, concurrency tests, and rebuild drills.

**An added total column without sync/reconciliation processes is not a finished optimization.** It is unmanaged data integrity debt.

## 16. Extended Example: Three Screens Viewing the Same Order

Suppose order 1001 is created with:

```text
Line 1: 2 × 120,000 = 240,000 VND
Line 2: 1 ×  45,000 =  45,000 VND
Goods total         = 285,000 VND
```

Later the customer is permitted to edit line 1's quantity to 3, making the total 405,000 VND.

### 16.1. Order Detail Page

The detail page reads `order_items` and computes the total via source query. It returns **405,000 VND** after commit.

### 16.2. Order List Page

The list page uses `orders.items_total_vnd`. If all writers obey the total-updating transaction, this page also reads **405,000 VND** from the write primary right after commit. Yet if the page reads from an **asynchronous read replica**, it may still see **285,000 VND** during the lag window.

### 16.3. Sales Dashboard

The analytical warehouse syncs in 5-minute batches, so it may not reflect the latest change yet. Moreover, if the dashboard counts only **confirmed orders** while order 1001 is `OPEN`, the dashboard will **exclude** this order from sales.

Here we must distinguish three different scenarios:

1. **Same definition, different freshness:** 285,000 vs. 405,000 across two copies measuring goods total.
2. **Same timestamp, different definition:** order goods total vs. confirmed-order revenue.
3. **Same product, different truth milestone:** current catalog price vs. sold unit price on the order.

All three cannot be fixed by a single "sync them to match" job.

## 17. Common Errors

| Error | Consequence | Remedy |
| --- | --- | --- |
| Treating the fastest-read table as authoritative | Caches become write sources violating business rules | Assign owner and write path per fact |
| Picking one database as "canonical for all" | Differing business authorities get conflated | Identify authoritative source per field/concept |
| Copying columns without documenting formulas/timestamps | Two screens disagree with no explanation | Data contract: formula, grain, time, unit |
| "Syncing" old order prices with current product prices | Alters historical truth | Separate snapshots from current prices |
| Editing `orders.items_total_vnd` directly without editing details | Totals and lines diverge | Mutate detail sources only, or via controlled transactions |
| Believing `CHECK(total >= 0)` ensures total equals SUM | Row constraints do not check across rows | Transactions, triggers, or reconciliation |
| Writing PostgreSQL then search index with no recovery | Can diverge between the two calls | Outbox/CDC, retries, and rebuilds |
| Assuming queues deliver strictly once | Double-counts/duplicates effects on retries | Idempotency and event deduplication |
| Using receipt time for "last write wins" | Late older events overwrite newer state | Object versioning, valid ordering |
| Using `SUM` over the same period across different time zones | Daily dashboards mismatch | Standardize time zones and timestamp definitions |
| Using order totals as "collected revenue" | Ignores payments/refunds/taxes | Define metrics and sources per business rules |
| Checking only job status "SUCCESS" | Jobs can skip records or miscalculate | Data-level reconciliation and lag monitoring |
| Rebuilding cache/index without catching concurrent writes | Drops changes between snapshot and cutover | Snapshot + change catch-up, verify, and safe cutover |
| Letting personal data linger in caches after source deletion | Leaks or retention violations | Cross-copy deletion mechanisms and reconciliation |
| Creating total columns before measuring `JOIN`s and indexes | Adds unnecessary complexity | Measure load first, optimize queries, then denormalize |

## 18. Practice Exercises

### Exercise 1 — Distinguishing Authoritative Source and Snapshot

On 01/12, a customer buys product 10 for 120,000 VND. On 05/12, the list price is 130,000 VND.

**Question:** Do the two prices conflict? Which field should be read when reprinting the old invoice?

**Hint:** No. They are two facts at two points in time. The invoice needs `order_items.unit_price_vnd` or a valid transaction snapshot, never replacing it with `products.current_price_vnd`.

### Exercise 2 — Finding the Source of the Total Amount

An order has two lines:

```text
quantity=2, unit_price=100000
quantity=1, unit_price=50000
```

`orders.items_total_vnd` records 200,000.

**Question:** What is the correct total under the example definition? If finalized lines are authoritative, which side should be repaired?

**Hint:** Correct total is **250,000 VND**. Find why the stored total drifted; after confirming details are right, recompute derived `orders.items_total_vnd`. Never alter line items to match a total column just because the total column exists.

### Exercise 3 — Choosing a Sync Strategy

A system has two metrics:

1. Available inventory quantity used to confirm sellability.
2. Hourly orders placed displayed on a dashboard.

**Question:** Which metric requires tighter consistency controls during decision-making? Which can update asynchronously if SLA is met?

**Hint:** Available stock directly affects order acceptance and needs appropriate transactional/reservation controls. Dashboards can usually lag under published commitments. Neither implies blindly making a stock column or event log authoritative; define per architecture.

### Exercise 4 — Dual Write Failure

An API updates a product name in PostgreSQL successfully, then fails sending the update to the search index.

**Question:** Should the search index name be returned as the latest truth? Propose a self-healing mechanism.

**Hint:** The search index may be stale. Authoritative truth remains the committed update. Use transactional outbox or CDC, idempotent retries, lag monitoring, and index rebuilds as needed.

### Exercise 5 — Handling Out-of-Order Events

A read model currently has `source_version = 12`. A worker receives `version = 11` with an old product name.

**Question:** Should it overwrite the current record? What condition is needed?

**Hint:** No, if versions are assigned in authoritative order. Apply only newer versions, and also define version-gap handling if every single event must be processed without skipping.

### Exercise 6 — Cache with TTL

Catalog cache has a 300-second TTL. The DBMS price changes at 10:00.

**Question:** Until when might users see the old price? Can the cached price be trusted to finalize charges?

**Hint:** Relying solely on TTL before expiry allows old prices to be read for part of the TTL window (depending on when the cache entry was populated). TTL does not guarantee valid transactional pricing. Checkout must verify/lock prices via authoritative sources and rules.

### Exercise 7 — Writing a Reconciliation Query

Based on `orders` and `order_items` in this lesson, write SQL to find orders whose `items_total_vnd` differs from `SUM(quantity * unit_price_vnd)`, including orders without line items.

**Hint:** Use `LEFT JOIN`, `GROUP BY o.order_id, o.items_total_vnd`, `COALESCE(SUM(...),0)`, and `HAVING` comparing the two totals. Refer to the query in Section 5.4.

### Exercise 8 — Defining Daily Metrics

Two teams both report "revenue on 01/12," yet team A counts orders placed that day while team B counts cash collected that day minus refunds.

**Question:** Should the two figures be synced to match? What must happen first?

**Hint:** No. The two metrics have **different definitions**. Align metric names, business timestamps, time zones, status filters, cash flows, taxes/fees, and authoritative sources first. Only then reconcile copies sharing the same definition.

### Exercise 9 — Assessing Rebuildability

Both the search index and `daily_product_views` table lose data; product sources remain, yet view logs are kept for only 7 days.

**Question:** Can both be fully recovered?

**Hint:** The current catalog index can be rebuilt if all source fields exist. The full historical views table **cannot** be completely rebuilt from 7-day logs without backups or another historical source. Rebuildability depends on retention and retained data.

### Exercise 10 — Setting Rules for a New Denormalized Column

An application proposes `customers.last_order_at` to quickly filter recent buyers.

**Task:** Specify authoritative source, update method, handling deleted/canceled orders, no-order cases, consistency checks, and indexes to consider.

**Hint:** First define "last order" by **placed** vs. **confirmed** time, and whether canceled orders count. Source can be `orders` post-business-filters; the summary column is derived. Use update/reconciliation logic and handle deleting/canceling the latest order by recomputing—not merely running `GREATEST` on new orders.

## 19. Pre-Production Checklist for New Representations

| Check question | Target state |
| --- | --- |
| Is the business fact **precisely** defined? | Subject, grain, unit, and timestamp defined |
| Is an **owner/source of truth** designated? | Single authoritative write path per rules |
| Are **snapshots** distinguished from **caches**? | Sync never overwrites historical facts |
| Are derived **formulas and versions** documented? | Results explainable and recomputable |
| Is **sync vs. async** consistency chosen? | Matches risk and SLA |
| Are **idempotency and ordering** in place for events? | Retries/delays do not corrupt read models |
| Are **read-your-writes** rules set if needed? | Users do not see unexpected stale data |
| Are indexes/load measurements justifying denormalization? | Proven benefits outweigh complexity |
| Are **drift reconciliation** queries ready? | Detects mismatches, lag, and missing data |
| Is a **rebuild/restore** process ready? | Source and recovery milestones known |
| Are copy **deletion and access controls** in place? | Sensitive data does not outlive policies |
| Is a **schema evolution and backfill** plan ready? | Formula changes do not mix old/new figures |

## 20. Takeaways

**Denormalization does not mean freedom to have multiple "truths" for the same fact.** Whenever data has multiple representations, establish:

1. **Which fact** is in question, including timestamp, unit, and grain.
2. **Who/where has write authority** over that fact.
3. **Which places are purely derived or copies** bound to synchronization rules.
4. **What lag is permitted**, and which invariants must hold inside transactions.
5. **How to detect, reconcile, and rebuild** when copies diverge.

Historical data such as finalized unit prices **need not match current data**; those can be two valid independent facts. Conversely, an extra stored total column and the line-item summation of the same order **must obey the exact same definition**, or reports will contradict one another.

Thinking in terms of **an authoritative data source per business fact** combines the strengths of normalization (less redundancy, clear integrity constraints) with denormalization (fast reads, search, analytics, and scaling). It connects directly to **DATABASE_FUNDAMENTALS** topics: relational and non-relational models, SQL, transactions, concurrency, indexes, replication, and reliable data warehouse operations.
