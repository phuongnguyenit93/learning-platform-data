# Cross-Checking Logical Design Against Expected Read and Write Operations

A relational design can reach an appropriate normal form with complete primary and foreign keys, yet when deployed into an application hit three issues: the order-list screen runs dozens of queries, reporting queries scan way too much data, and two customers ordering the last item in stock both receive success messages.

Those issues show that **a valid logical design alone is not enough for a system to behave correctly and efficiently**. You must cross-check the data model against the actual **read** and **write** operations the application performs: what is read, from which tables, filtered and sorted by which columns, which objects update together in one transaction, at what volume, and under what consistency requirements.

This lesson belongs to the **Relational Design** chapter of the foundational databases module. It connects entities, relationships, keys, and integrity constraints with SQL, indexes, transactions, concurrency, and operations. We will use a small sales system to learn **how to test a schema against concrete access needs**, rather than picking tables or indexes by guesswork.

## 1. Learning Objectives

After this lesson, you will be able to:

- Translate business requirements into a **catalog of read/write operations with inputs, outputs, frequencies, and correctness conditions**.
- Inspect a relational schema to see how an operation can leverage **keys, foreign keys, JOINs, filter conditions, and indexes**.
- Spot costly query patterns such as **N+1**, unstable pagination, over-fetching columns, row-multiplying JOINs, and incorrect aggregations.
- Describe **transaction boundaries** for creating orders, deducting inventory, cancelling orders, and updating statuses.
- Evaluate trade-offs between **normalization and controlled denormalization**, and between read speed and write cost.
- Build a **design – operation – constraint – test cross-check matrix**, then use metrics and execution plans to decide whether schema changes are needed.

## 2. Two Complementary Perspectives: Data Model and Workload

### 2.1. Logical Design States What Data "Is"

A **logical relational schema** specifies:

- Which **entities and tables** must be managed.
- Which **attributes** belong to each entity.
- **Primary keys, candidate keys, foreign keys**, and relationship boundaries.
- **Cardinalities**: one customer has many orders; one order has many order items; one product can appear in many order items.
- **Integrity constraints**: uniqueness, non-nullability, valid domains, existing references.
- Data dependencies and **normalization** level to curb redundancy and update anomalies.

A good logical diagram preserves data **semantics and integrity**. You do not yet need to lock down every storage-engine or index detail at this stage.

### 2.2. Workload States What the Application "Does with Data"

**Workload** is the set of operations the system executes along with their frequencies, scales, and conditions. Examples:

- Look up a product by SKU.
- Read a customer's 20 newest orders.
- View details of an order along with its line items.
- Reserve stock and create an order in the same transaction.
- Receive payment results from an external provider.
- Aggregate daily revenue and reconcile paid amounts.

Every operation should have an **access contract**:

| Question | Design Implication |
|---|---|
| **What objects are read or written?** | Determines tables, relationships, and transaction scope. |
| **What is the input key?** | Determines `WHERE` predicates—lookup by PK, business code, or time range. |
| **How many rows/columns are returned?** | Estimates JOINs, payload size, pagination, and indexes. |
| **Frequency, concurrency, scale?** | Evaluates hot spots, read/write costs, and capacity. |
| **How fresh must data be?** | Decides reading from primary writer vs. replicas, caches, or summaries. |
| **What must hold strictly true?** | Picks locks, constraints, transactions, and retry handling. |

**Principle:** do not optimize prematurely on assumptions like "JOINs are always slow," "fewer tables are always better," or "just adding indexes makes everything fast." Start from **concrete operations and required guarantees**.

## 3. Running Scenario: Online Ordering

A store follows these rules:

1. Each **customer** can place many orders.
2. Each **order** belongs to exactly one customer and has many **order items**.
3. Each order item references one **product** and stores **quantity and unit price at order time**.
4. Each product has an **available** sellable quantity managed in inventory.
5. New orders start in `PENDING_PAYMENT`; upon valid payment confirmation they transition to `PAID`; unpaid orders can be cancelled.
6. Selling beyond available quantity is forbidden. Order creation must guard against **duplicate writes from double-clicks or system retries**.
7. When a product's current price changes, **locked-in prices on existing orders do not change automatically**.

Here, `available` means quantity still allocatable to new orders. On order creation, the system deducts that quantity immediately; if cancelled validly before payment, it can be restored. These are **illustrative business assumptions**: real businesses might separate physical stock, reserved quantities, in-transit stock, and return workflows.

### 3.1. Initial Relationship Diagram

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "purchased_in"
    PRODUCTS ||--|| INVENTORY : "has_stock"

    CUSTOMERS {
        bigint customer_id PK
        string customer_code UK
        string display_name
    }
    PRODUCTS {
        bigint product_id PK
        string sku UK
        string product_name
        decimal current_price
        boolean is_active
    }
    INVENTORY {
        bigint product_id PK,FK
        int available
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        string request_key
        string status
        datetime created_at
        datetime paid_at
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price_at_order
    }
```

Diagrams help identify relationships. Yet a line `ORDERS–ORDER_ITEMS` **does not guarantee every order has at least one order item**; that needs write workflows or separate check mechanisms. Similarly, the diagram does not stop **two competing transactions from deducting inventory simultaneously**.

### 3.2. Illustrative SQL Implementation Schema

The hands-on examples below use **PostgreSQL** for consistent syntax. Design ideas apply to other relational DBMSs, though type names, identity syntax, timestamps, locking, and indexing options must adapt to the specific product.

```sql
-- PostgreSQL: example for a learning environment.
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(160) NOT NULL
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY
        REFERENCES products(product_id),
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    request_key VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('PENDING_PAYMENT', 'PAID', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    paid_at TIMESTAMPTZ,
    UNIQUE (customer_id, request_key),
    CHECK (status <> 'PAID' OR paid_at IS NOT NULL)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_order NUMERIC(12, 2) NOT NULL
        CHECK (unit_price_at_order >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**Logical decisions to explain:**

- `orders.customer_id` is a **foreign key**; customer names are not duplicated on every order unless a business snapshot is needed.
- `products.sku` is a **unique business key**; `product_id` is a stable identifier used in relationships, avoiding updating every foreign key if an SKU changes.
- `order_items` resolves the **many-to-many** relationship between orders and products, while carrying attributes `quantity`, `unit_price_at_order`.
- `inventory.product_id` is both PK and FK: in this model, each product has **at most one** inventory row; ensuring **every product always has an inventory row** must be handled in the product-creation workflow.
- `UNIQUE (customer_id, request_key)` identifies **the same order request** retried for the same customer. It does not automatically resolve every timeout outcome; the application must look up and interpret the existing order.
- `CHECK (status <> 'PAID' OR paid_at IS NOT NULL)` requires paid orders to have a payment timestamp. Forbidding `paid_at` when `CANCELLED` needs an extra rule if genuinely required by business rules.

All primary keys in the example are DBMS-generated. If distributed IDs are used, generation changes while **key semantics and relationships** remain.

## 4. Writing the Operation Catalog Before Choosing Indexes

### 4.1. Initial Workload Matrix

Numbers below are **assumptions for practicing analysis**, not measurements of a real system.

| ID | Operation | Type | Primary Inputs | Assumed Scale / Frequency | Correctness Requirements |
|---|---|---|---|---|---|
| R01 | Look up product by SKU | Read | `sku` | Very frequent; 1 product/call | Exact SKU match; only show active products. |
| R02 | View order details | Read | `order_id`, current user | Frequent; 1 order + 1..N lines | Never expose others' orders; prices are locked-in prices. |
| R03 | View customer's 20 most recent orders | Read | `customer_id`, page cursor | Frequent; paginated | Stable ordering, no row multiplication from JOINs. |
| R04 | Daily revenue report | Aggregate read | Payment timestamp range | Less frequent, scans much data | No double counting; transparent revenue formula. |
| R05 | View current sellable stock | Read | `product_id` | Very frequent | Suitable for display, **not a guarantee at order placement**. |
| W01 | Create order and reserve stock | Multi-table write | Customer, items, request key | Frequent; concurrent | No duplicate orders/reservations, no negative inventory. |
| W02 | Record payment | Write | Order, transaction ID/callback | Triggered by external events | Valid status, handle duplicate callbacks. |
| W03 | Cancel unpaid order | Multi-table write | `order_id` | Less frequent than W01 | Restore stock once, never cancel an already-paid order. |
| W04 | Update current price | Write | `product_id`, new price | Relatively infrequent | Prices in previously placed orders stay unchanged. |

The matrix sets priorities: **R03 may need an index on customer and timestamp; W01 needs a transaction protecting inventory**. Those are two distinct classes of problems, unsolvable by merely adding one column or index.

### 4.2. Asking About Data Size and Distribution

Example planning scenario:

| Object | Assumed Volume / Growth | Implication |
|---|---|---|
| `customers` | 300k customers, steady growth | Lookup by customer ID hits few rows; order counts per customer vary widely. |
| `products` | 50k products | SKU requires unique lookup; filtering by product name has different needs. |
| `orders` | 5M orders, daily growth | History page by customer and timestamp is a primary access path. |
| `order_items` | Average 3 lines/order | Joining all 5M orders with ~15M items can be expensive. |
| `inventory` | One row/product in example | Write contention can concentrate on hot promotional items. |

**Averages do not describe real load.** A business customer might have hundreds of thousands of orders while most customers have a few; a flash-sale item can draw thousands of concurrent requests. Measure **distributions**, peak hours, and p95/p99 latency—not just total row counts.

Without production metrics, generate synthetic test data matching projected size and skew. Never claim a schema is "fast enough" from a few dozen sample rows.

## 5. Cross-Checking Read Operations Against Logical Design

### 5.1. R01 — Looking Up a Product by Business Code

```sql
SELECT product_id, sku, product_name, current_price
FROM products
WHERE sku = :sku
  AND is_active = TRUE;
```

**Schema cross-check:**

- `sku` is `UNIQUE` and `NOT NULL`, returning at most one product under matching string comparison rules.
- The index backing `UNIQUE` generally supports SKU lookups efficiently; avoid adding an identical redundant index before measuring.
- `is_active` controls whether a product is actively sold. Active status **does not equal sellable stock**; check `inventory` if the screen displays stock availability.

If the business wants **substring name search** via `ILIKE '%sua%'` in PostgreSQL, the SKU B-tree index does not help directly. Appropriate search indexing/features (e.g., trigram or full-text search, per requirements) may be needed. **Never replace the primary key with product name** to solve search.

### 5.2. R02 — Reading Order Details and Avoiding N+1 Queries

A poor implementation:

```text
1 query SELECT orders WHERE order_id = ...
1 query SELECT order_items WHERE order_id = ...
N queries SELECT products WHERE product_id = ... for N order lines
```

If an order has 30 lines, the app makes dozens of DBMS round trips. This is the **N+1 pattern**: most time is lost in repeated round trips and orchestration, not in a single JOIN.

A query can fetch related data in one pass:

```sql
SELECT o.order_id,
       o.customer_id,
       o.status,
       oi.line_no,
       oi.product_id,
       p.sku,
       p.product_name,
       oi.quantity,
       oi.unit_price_at_order
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
JOIN products AS p
    ON p.product_id = oi.product_id
WHERE o.order_id = :order_id
  AND o.customer_id = :authenticated_customer_id
ORDER BY oi.line_no;
```

**Items to check:**

- `o.order_id` is PK; `order_items` has PK `(order_id, line_no)`, convenient for querying by `order_id`.
- `p.product_id` is PK; joining products displays **current** name/SKU. If name/SKU **at order time** is needed, store a snapshot or appropriate history.
- `oi.unit_price_at_order` is the **unit price at order time**, never `products.current_price`.
- `o.customer_id = :authenticated_customer_id` is a simple authorization check assuming each order belongs to one customer. Real systems need role-aware access policies for admins, staff, and owners.

**The result has one row per order line**, repeating header info across joined rows. The app can group them into one order with an item array; do not mistake "JOIN returned multiple rows" for duplicated order records in the base table.

If an order could exist without lines in an incomplete draft state, `INNER JOIN` drops that order. Decide whether empty orders are allowed; if incomplete orders must still display, query the header separately or use `LEFT JOIN` appropriately.

### 5.3. R03 — Recent Orders List and Stable Pagination

Common query:

```sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

A matching index for **filter and sort order** in PostgreSQL can be:

```sql
CREATE INDEX idx_orders_customer_time
ON orders (customer_id, created_at DESC, order_id DESC);
```

Why this column order?

1. `customer_id` uses an equality filter narrowing scope.
2. `created_at DESC` matches newest-first ordering.
3. `order_id DESC` breaks ties deterministically when multiple orders share the same `created_at`.

This exemplifies **index design driven by query operations**. If most queries instead filter globally by status and date, a different index may fit. No single index optimizes all `WHERE` and `ORDER BY` combinations.

**OFFSET pagination:**

```sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 20000;
```

Large `OFFSET` values force the DBMS to scan/process many skipped rows; if new orders arrive between page loads, pages can **duplicate or skip orders**.

**Keyset (cursor) pagination:**

```sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = :customer_id
  AND (
       created_at < :last_created_at
       OR (
           created_at = :last_created_at
           AND order_id < :last_order_id
       )
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

The cursor comes from **the last row of the previous page**, consisting of `created_at` and `order_id`. In PostgreSQL, row-value comparison expresses this compactly:

```sql
AND (created_at, order_id) < (:last_created_at, :last_order_id)
```

Keep cursor types consistent and tamper-proof if clients should not alter access scope. Keyset avoids deep-`OFFSET` costs, though **does not automatically provide an immutable snapshot across requests** if rows are deleted or timestamps edited. Deletion, timestamp changes, and pagination policies still need definition.

**Critical mistake:** never paginate directly over `JOIN orders–order_items` before grouping into orders. An order with 15 lines consumes 15 rows of `LIMIT 20`, leaving only a few orders per page or splitting an order across pages. **Fetch the page of order IDs first**, then load line items for those IDs.

### 5.4. R04 — Reports Must Not Double-Count Due to JOINs

Suppose an order has two line items:

| order_id | line_no | quantity | unit_price_at_order |
|---:|---:|---:|---:|
| 9001 | 1 | 1 | 120000 |
| 9001 | 2 | 2 | 50000 |

Line value is **120,000 + 2 × 50,000 = 220,000** in this example without discounts, shipping, or tax.

Correct query for item value per order:

```sql
SELECT oi.order_id,
       SUM(oi.quantity * oi.unit_price_at_order) AS item_total
FROM order_items AS oi
WHERE oi.order_id = :order_id
GROUP BY oi.order_id;
```

Never use current product price in the sum, as prices may have changed.

Suppose each order also has payment records in `payments` and we join `orders`, `order_items`, and `payments` **without accounting for multiplicity**; totals get multiplied. For example, an order with 3 items and 2 payment attempts yields 6 rows on a naive `order_id` join; summing payments or item totals without grouping at the right grain **double-counts**.

**Reconciliation principle:** before calling `SUM` or `COUNT`, verify **what one input row represents**. Pre-aggregate order items by `order_id` in a CTE before joining a one-row-per-order dataset, or compute from payment events with clearly defined relationships.

In this model, we can report **item value of PAID orders grouped by payment date**:

```sql
-- PostgreSQL; dates converted to UTC in this example.
SELECT (o.paid_at AT TIME ZONE 'UTC')::date AS paid_day_utc,
       SUM(oi.quantity * oi.unit_price_at_order) AS gross_item_value
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'PAID'
  AND o.paid_at >= :from_instant
  AND o.paid_at < :to_instant
GROUP BY (o.paid_at AT TIME ZONE 'UTC')::date
ORDER BY paid_day_utc;
```

This metric is named **`gross_item_value`**, not assumed to be **net accounting revenue**: refunds, discounts, VAT, shipping fees, failed payments, or recognition timing require separate business modeling and report formulas. **Naming metrics accurately is part of logical design.**

Reports scanning huge volumes may need indexes on `paid_at`, summary tables, or a data warehouse. Still, verify **the formula is right first**, then optimize performance.

### 5.5. R05 — Reading Inventory for Display vs. Confirming an Order

```sql
SELECT i.product_id, i.available
FROM inventory AS i
WHERE i.product_id = :product_id;
```

This query fits **indicative availability display**. Between reading and checkout confirmation, however, another buyer might purchase the stock. Thus **never treat a prior read as proof of sufficient stock at write time**.

For order placement, stock availability must be checked at **a concurrency-protected write point**, such as a conditional `UPDATE` inside a transaction.

## 6. Cross-Checking Write Operations Against Transaction Boundaries

### 6.1. W01 — Creating an Order Without Overselling

Order creation touches multiple objects together:

- `orders`: creates the order record.
- `order_items`: creates confirmed line items.
- `inventory`: decrements `available` for each product.
- Duplicate guard: same customer and `request_key` cannot create two orders.

If `inventory` updates succeed while `orders` insert fails, stock leaks. If `orders` succeeds while inventory deduction fails, an unfulfillable order is confirmed. Therefore, these updates require **one consistent transaction scope** on an ACID relational DBMS.

Illustrative SQL for **one product**:

```sql
BEGIN;

-- Checks and deducts stock atomically at write time.
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;

-- Application checks affected row count:
-- 1: sufficient stock and deducted.
-- 0: insufficient stock or missing product -> ROLLBACK.

INSERT INTO orders (customer_id, request_key, status)
VALUES (:customer_id, :request_key, 'PENDING_PAYMENT')
RETURNING order_id;

-- Application uses returned order_id and verified unit price.
INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_at_order
)
VALUES (:new_order_id, 1, :product_id, :quantity, :agreed_unit_price);

COMMIT;
```

This is a **control outline with illustrative SQL**, not self-sufficient production code. The application must verify `:quantity > 0`, valid parameter domains, active product status, accepted pricing, customer permissions, rollback handling on errors, and retry rules. `:agreed_unit_price` must come from **pricing/checkout policies**, never blindly accepted from client payloads.

`UPDATE ... WHERE available >= :quantity` combines **checking and deducting stock in a single conditional write**. In PostgreSQL and transactional DBMSs with row locking/concurrency control, two concurrent writes targeting the same stock row cannot both deduct based on a stale read bypassing the condition. Systems must still handle lock waits, deadlocks, timeouts, rollbacks, and other inventory mutations.

### 6.2. Multi-Item Orders: What Must Succeed Together?

Suppose an order has three products. The example rule is **all three must have enough stock to create the order**. The application must:

1. Validate and merge duplicate `product_id` lines per business rules; check positive quantities.
2. Verify active products and lock in unit prices per policy.
3. Open a transaction, execute conditional `UPDATE inventory` for **each product**, and verify affected row counts.
4. If **any product** lacks stock or errors: `ROLLBACK` the entire transaction.
5. If all succeed: insert `orders` and all `order_items`.
6. `COMMIT`; report order creation success only after commit succeeds.

In row-locking DBMSs, updating products in **a deterministic `product_id` order** reduces certain deadlocks when multiple transactions update overlapping product sets. Still, deadlocks cannot be ruled out entirely; detect deadlock errors and retry the full transaction safely.

**Historical unit prices:** `unit_price_at_order` stores a snapshot. If product price changes mid-checkout, the app must define "when price locks": at cart add, checkout confirmation, or inside the transaction? Price versions, quote expirations, or price-locking mechanisms may be needed; never assume FKs keep prices fixed.

### 6.3. Preventing Duplicate Submissions with Request Keys

On double-clicks or API timeouts, two requests may carry the same `request_key`. The constraint:

```sql
UNIQUE (customer_id, request_key)
```

prevents creating **two order rows** with the same request key per customer. Remaining application responsibilities:

- `request_key` must identify **one business intent** and be re-sent unchanged on retries.
- If the first attempt committed while the response was lost, the retry should **look up the existing order and return a consistent result**, without deducting stock again.
- If hitting `UNIQUE` after deducting inventory in **the same transaction**, roll back so stock is not deducted twice.
- If a client reuses a request key for **a different cart**, detect payload mismatch (e.g., via request fingerprint) and reject conflicting reuse.
- On network errors right around `COMMIT`, outcome may be **unknown to the client**; reconcile via request key before re-submitting.

**Order primary key** and **request key** serve different goals: the PK identifies an order; the request key identifies a potentially retried operation intent.

### 6.4. W02 — Recording Payment Is More Than One UPDATE

External payment gateways cannot typically be enrolled in the same ACID transaction as `orders`. Possible scenarios:

- Gateway confirms payment succeeded, then the app disconnects before writing `PAID`.
- Gateway delivers **duplicate** or delayed webhooks.
- A cancellation message arrives ahead of an old payment message.
- The app retries after a timeout unsure whether the earlier attempt finished.

Processing requires **verifying payment authenticity**, storing unique event/transaction IDs where appropriate, checking state transitions, and using DBMS transactions to protect local updates.

Illustrative conditional status transition:

```sql
UPDATE orders
SET status = 'PAID',
    paid_at = :verified_paid_at
WHERE order_id = :order_id
  AND status = 'PENDING_PAYMENT'
RETURNING order_id;
```

**One row updated** means the order cleanly moved from pending to paid. **Zero rows** means the order does not exist, was already paid, was cancelled, or sits in another state; re-read current status to handle accurately instead of assuming "payment failed."

Real systems handling money, refunds, taxes, and reconciliation usually need **independent payment/ledger tables**, unique constraints on event IDs, logs, and deduplication. This lesson focuses on **checking fit between relations and operations**, rather than building a full accounting system.

### 6.5. W03 — Cancelling an Order and Restoring Stock Exactly Once

A `PENDING_PAYMENT` order can be cancelled; if stock was deducted from `available` at creation, cancellation restores the reserved quantity. A common bug is **two concurrent cancel requests both adding stock back twice**.

Safe flow within one transaction:

1. Transition `orders.status` from `PENDING_PAYMENT` to `CANCELLED` using `UPDATE ... WHERE status = 'PENDING_PAYMENT' RETURNING ...`.
2. Only when **that transition succeeds**, add quantities from `order_items` of that order back to `inventory.available`.
3. `COMMIT` changes. If zero orders transitioned, do not restore stock.

Illustrative status transition step:

```sql
BEGIN;

UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = :order_id
  AND status = 'PENDING_PAYMENT'
RETURNING order_id;

-- If 1 row returned: restore stock per order_items,
-- then COMMIT when all succeed.
-- If 0 rows returned: do not restore stock automatically;
-- inspect status, roll back, or finish per design.

COMMIT;
```

This remains **SQL-backed pseudocode**, as branching and multi-line stock restoration must be executed with checks by the application. If post-payment cancellation is supported, handle refunds and separate states rather than "just flipping `PAID` to `CANCELLED`."

### 6.6. W04 — Updating Prices and Preserving Historical Immutability

Suppose product `501` changes price from `120000` to `150000`:

```sql
UPDATE products
SET current_price = 150000.00
WHERE product_id = 501;
```

If old order details computed totals using `current_price`, screens would unexpectedly show different totals than originally charged. In the current design, `order_items.unit_price_at_order` preserves locked-in prices. That is **intentional point-in-time copying**, not "meaningless duplicate columns."

However, if pricing at order time also involves discounts, exchange rates, taxes, or fee rules, you may need to store **all locked-in pricing components** to compute and reconcile accurately. One unit-price column alone does not cover every financial rule.

## 7. From Actual Queries to Indexing Strategy

### 7.1. Access Path Matrix

| Query / Operation | Key Filters & Sort Order | Candidate Index / Constraint | Trade-Off Notes |
|---|---|---|---|
| R01: lookup by SKU | `WHERE sku = ...` | `UNIQUE(products.sku)` already has backing index. | Avoid creating duplicate index. |
| R02: order details | `orders.order_id`, `order_items.order_id` | PK `orders(order_id)` and PK `order_items(order_id, line_no)`. | Joins products via PK; avoids full scans. |
| R03: 20 newest orders | `customer_id` + `created_at DESC` + `order_id DESC` | `(customer_id, created_at DESC, order_id DESC)`. | Extra index adds insert and storage cost. |
| R04: payment report | `paid_at` range, `status = 'PAID'` | Consider `paid_at` index or PostgreSQL partial index once measured. | Large aggregations may still scan many rows. |
| R05: current stock | `product_id` | PK `inventory(product_id)`. | Fast PK lookup does not prevent overselling. |
| W01: reserve stock | `WHERE product_id = ... AND available >= ...` | PK `inventory(product_id)`, plus transaction & conditional write. | Indexes do not replace concurrency control. |
| Orders of a customer | `orders.customer_id` | R03 index already has `customer_id` as leading prefix. | Unlikely to need a separate single-column index. |
| Orders containing a product | `order_items.product_id` | May need separate `product_id` index if required by business. | FKs do not guarantee auto-indexes on child side across DBMSs. |

**Indexes are designed around actual query sets.** Adding every conceivable index slows down writes (`INSERT`, `UPDATE`, `DELETE`) because every index must be maintained.

### 7.2. Why Does Index Column Order Matter?

In PostgreSQL B-tree:

```sql
CREATE INDEX idx_orders_customer_time
ON orders (customer_id, created_at DESC, order_id DESC);
```

This index targets queries **filtering by customer, then sorting by time**. If an admin screen runs:

```sql
SELECT order_id
FROM orders
WHERE status = 'PENDING_PAYMENT'
ORDER BY created_at DESC
LIMIT 50;
```

an index starting with `customer_id` will not match cleanly. No single index solves every filter and sort combination.

If pending-payment queries run constantly and pending orders are a small fraction, consider a PostgreSQL **partial index**:

```sql
CREATE INDEX idx_orders_pending_recent
ON orders (created_at DESC, order_id DESC)
WHERE status = 'PENDING_PAYMENT';
```

Advantage: stores only matching rows, though status transitions still update the index. Whether an index is chosen depends on query shape, predicate expressions, parameters, and PostgreSQL planner estimates.

### 7.3. Do Not Assume Every Foreign Key Has a Child-Side Index

In PostgreSQL, `FOREIGN KEY` declarations **do not automatically create indexes on child-table referencing columns**. The referenced side must have a valid unique key; child-side FK indexes should be designed per query patterns and referential check overhead.

For example, PK `order_items(order_id, line_no)` supports `order_id` lookups via its leading column. If admins frequently find all orders containing product `501`, consider:

```sql
CREATE INDEX idx_order_items_product
ON order_items (product_id, order_id);
```

Add this index only if product-to-order lookups are frequent or costly enough, since it adds write overhead to inserting order items—which sits directly on the critical W01 path.

### 7.4. Do Not Ask Only "Is There an Index?"

A query can be slow because:

- Too many rows match: even with an index, fetching and returning lots of rows takes time.
- Stale statistics or skewed data mislead the optimizer into a bad plan.
- Wrapping columns in functions or mismatched collations prevents using an existing index.
- Fetching unneeded wide columns inflates I/O and network traffic.
- Deep pagination or unstable `ORDER BY`.
- Lock contention across transactions, not missing indexes.
- Scanning and joining millions of rows for reports that could use daily summaries.

Always **measure execution plans and costs** before adding physical structures.

## 8. Verifying with Sample Data, EXPLAIN, and Benchmarks

### 8.1. Small Dataset for Correctness Checks

Before optimizing, test these cases:

| Sample Scenario | Expected Correctness |
|---|---|
| Customer 101 has no orders | R03 returns empty list; no JOIN errors. |
| Customer 102 has 2 orders at identical timestamp | R03 orders deterministically via `order_id`, independent of physical order. |
| Order 9001 has 2 lines totaling 220,000 | R02 returns 2 rows; SUM using order-time price yields 220,000. |
| SKU `SP-01` changed current price | Order 9001 keeps original `unit_price_at_order`. |
| Item 501 has `available = 1` | Two concurrent transactions each ordering 1 unit cannot both reserve the unit. |
| Same request key sent twice | At most one order for that customer & request key; stock deducted once. |
| `CANCELLED` order receives another cancel | Does not restore stock a second time. |
| Payment callback arrives after cancellation | Does not blindly flip to `PAID`; reconciliation handles status conflict. |

These check **query semantics, transactions, and constraints**, not performance at millions of rows. Keep the two test classes distinct.

### 8.2. Large Data for Scalability Checks

With synthetic load data, control:

- **Customer–order skew:** many small customers, a few massive customers.
- **Items-per-order skew:** 1-item orders vs. 50–100-item orders.
- **Status distribution:** mostly paid vs. pending? Affects partial index selectivity.
- **Stock contention:** ordinary items vs. one ultra-hot item.
- **Rate of change:** new orders arriving during pagination and reporting.
- **Read/write mix and reporting load:** OLTP screen traffic vs. scheduled analytical aggregations.

A practical test measures the same query for a customer with 3 orders vs. one with 300k orders. That variance matters far more than a generic "average row count."

### 8.3. Using EXPLAIN According to the DBMS

PostgreSQL displays execution plans and costs:

```sql
-- PostgreSQL: test on representative non-production data, not blindly in production.
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = 101
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Points to inspect:

- Does the DBMS scan the **table** or an **index**, and how?
- Are estimated row counts close to actual rows?
- Is there an extra `Sort` node, or does it exploit index order?
- Does it read huge numbers of rows only to keep 20?
- What do `BUFFERS` and execution timing show under test conditions?

**`EXPLAIN ANALYZE` actually executes the SQL statement.** For `UPDATE`, `DELETE`, or side-effecting statements, be careful—run in safe environments with rollbacks or appropriate tooling. Never run production write commands just to inspect a plan.

Do not mistake estimated planner cost for actual latency. Measure p50/p95/p99 latency, CPU/I/O, lock waits, and throughput under **representative loads**, not one warm-cache run.

### 8.4. Evidence-Based Optimization Loop

```mermaid
flowchart TD
    A["Define read/write operations and success criteria"] --> B["Write SQL and declare keys/constraints"]
    B --> C["Verify correctness with sample data"]
    C --> D["Benchmark on representative data and load"]
    D --> E{"Meets correctness and operational goals?"}
    E -->|"Yes"| F["Keep design; monitor and regression-test"]
    E -->|"No"| G["Read plan, diagnose JOIN/index/locks/load"]
    G --> H["Make smallest verified change"]
    H --> C
```

Measure before and after under comparable conditions. If adding an index speeds up R03 while significantly slowing W01, evaluate **the full workload**, not just one `SELECT`.

## 9. When to Keep Normalized vs. Controlled Denormalization?

### 9.1. Keep Normalized to Protect Sources of Truth

The baseline design keeps:

- Current product info in `products`.
- Order headers in `orders`.
- Order lines in `order_items`.
- Stock in `inventory`.

Advantages:

- Renaming a customer does not touch every order.
- Adding a product needs no dummy order rows.
- Foreign keys catch bad references.
- Line-level order values are verifiable with clear semantics.

If R02 needs product names, an indexed JOIN is usually better than **copying current product names into every order line just to avoid a JOIN**, unless the business requires **historical names**. When copying names for history, name them clearly like `product_name_at_order`.

### 9.2. Denormalization Can Make Sense for Measured Goals

Suppose screens constantly display an order's item total. We might consider storing `orders.item_total`.

Potential gain: fast read without summing lines every time. Trade-offs:

- On line insert/update/delete, **`orders.item_total` must update in the same transaction**.
- If one write path forgets to update it, totals drift despite valid PKs/FKs.
- When discounts, VAT, and shipping enter, define explicitly what `item_total` covers.

This is **intentional derived data**. Using it safely requires a **source of truth**, update timing, update mechanism, tests, and reconciliation queries:

```sql
-- Illustrative reconciliation when orders has an item_total column.
SELECT o.order_id, o.item_total, x.calculated_total
FROM orders AS o
JOIN (
    SELECT order_id,
           SUM(quantity * unit_price_at_order) AS calculated_total
    FROM order_items
    GROUP BY order_id
) AS x ON x.order_id = o.order_id
WHERE o.item_total <> x.calculated_total;
```

This SQL **illustrates a schema extended with `orders.item_total`**, and will not run on the initial DDL lacking that column. If `item_total` can be `NULL`, compare with `NULL`-safe operators; for empty orders, specify how zero totals are represented.

### 9.3. Summary Tables and Data Warehouses

For R04 scanning millions of rows daily, consider **daily summary tables**, materialized views, or a separate analytical warehouse. Before choosing:

- How much **data staleness** can reports tolerate?
- When adjustments or refunds occur, how are summary tables updated?
- Are figures needed immediately after payment or only in end-of-day reports?
- If streaming via events/ETL, how are lost or duplicate events detected?
- Is there a **reconciliation** check and rebuild mechanism against source data?

**Optimizing reads via copies increases synchronization responsibility.** It is a trade-off among query speed, freshness, and operability—never an excuse to drop integrity constraints on the transactional system of record.

## 10. Signs That Logical Design Mismatches Operations

| Symptom During Cross-Check | Common Model Cause | Direction to Examine |
|---|---|---|
| Changing SKU forces updating millions of order lines | Mutable business code used widely as FK. | Separate stable `product_id` and constrained `sku`. |
| Old order totals change with new product prices | Order-time price was not saved. | Store `unit_price_at_order` or proper price history. |
| Orders can exist with zero lines despite business ban | FKs do not enforce "at least one child." | Atomic order-creation transaction, draft status, or extra checks. |
| Viewing an order fires dozens of queries | N+1 reads or lazy ORM relation loading. | JOINs or bounded batch-fetching by IDs. |
| Customer sees duplicate rows across pages when orders arrive | Deep `OFFSET` pagination, missing tie-breaker key. | Keyset pagination, deterministic sort, snapshot policy. |
| Revenue summed twice | Joining relations of different multiplicities before `SUM`. | Identify grain, aggregate at matching granularity. |
| Two transactions reserve the last unit in stock | Read-then-write stock without atomic condition. | Transactions and conditional `UPDATE`/locking. |
| Double-click creates two orders | Missing request-key constraint and retry logic. | Idempotency, `UNIQUE`, status lookup after timeout. |
| Searching by product name is very slow | Only SKU indexed while searching free text. | Pick dedicated search strategy/index and measure. |
| Excessive indexes slowing writes | Optimizing individual `SELECT`s without checking write load. | Drop redundant indexes after verifying query dependencies. |
| Reporting degrades peak OLTP latency | Heavy analytical scans sharing OLTP resources without bounds. | Optimize queries, pre-aggregate, or offload analytical workload. |

**Not every symptom requires changing the logical schema.** Sometimes fixing a query, adding an index, adjusting ORM fetching, or fixing transaction scopes suffices. Conversely, if data cannot express required semantics accurately, adding indexes only masks symptoms.

## 11. Aligning Schema Changes with Access Contracts

Schemas evolve over time. Small changes can break queries or write flows:

- Changing `product_id` from a technical ID to SKU destabilizes FKs and integrations.
- Adding `orders.item_total` without updating all write paths creates drift.
- Changing `status` rules requires updating `CHECK`, APIs, filters, and reports.
- Moving from single-item orders to multi-item orders introduces `order_items`; APIs reading old `orders.product_id` require contract migration.
- Sharding data turns single-DBMS transactions into distributed operations, altering cost and consistency guarantees.

### 11.1. Operation-Aware Migration Process

1. **List dependent operations:** `SELECT`, `INSERT`, `UPDATE`, APIs, jobs, and reports.
2. **Expand schema safely:** add new columns/tables/indexes per DBMS capabilities without dropping old columns prematurely.
3. **Controlled backfill:** migrate legacy data by keys; run count and unmatched-row reconciliation.
4. **Keep consistency during transition:** choose dual-write or controlled cutover; never let two fields simultaneously claim to be independent sources of truth.
5. **Switch queries and APIs:** verify R01–R05 and W01–W04 pass normal, error, and concurrency cases.
6. **Optimize and clean up:** only after all dependents migrate and rollback paths exist, drop old columns/indexes/paths.

On large tables, assess table locks, index-build duration, backfill load, replication lag, and replica delay. A migration merely "succeeding" on a tiny table does not prove production safety.

### 11.2. Protecting Business Rules Under Load Growth

If order volume grows 20x, sharding is not necessarily the first move. Check:

- Do queries use proper keys and indexes?
- Are there N+1 queries or over-fetched payloads?
- Can results be paginated or batched?
- Can reporting aggregations move off the transactional critical path?
- Is write contention concentrated on **one hot product**?
- Do latency and availability targets call for replication or partitioning?

If distributed architectures become necessary, re-examine **transaction boundaries, write authority, replica freshness, and cross-shard queries**. The logical relational model and read/write workload remain the foundation for partitioning strategies.

## 12. Final Cross-Check Matrix

Summarize decisions into a concise table for design reviews:

| Operation | Related Model Parts | Correctness Protections | Speed Enablers | Required Tests |
|---|---|---|---|---|
| R01: SKU lookup | `products.sku` | `UNIQUE`, SKU rules | `UNIQUE` index | Valid/invalid SKU, inactive, duplicates. |
| R02: read order | `orders`, `order_items`, `products` | PK/FK, order auth, price snapshot | PK and JOIN/batch-fetch | Unauthorized order, 1 line, 50 lines, price changed. |
| R03: recent orders page | `orders.customer_id, created_at, order_id` | Customer FK, deterministic order | Customer/time index | 0 orders, same-timestamp orders, new order mid-pagination. |
| R04: daily report | `orders.paid_at`, `order_items` | Status definition & formula | Time index, summaries if needed | Multi-line orders, cancels, refunds, timezone boundaries. |
| R05: display stock | `inventory.product_id` | `CHECK (available >= 0)` | PK | Product missing stock row, 0 and large quantities. |
| W01: place order | `inventory`, `orders`, `order_items` | Transaction, row count checks, `UNIQUE` request key | PK on updates, lean indexes | Out of stock, multi-line, concurrent races, retries. |
| W02: payment | `orders.status, paid_at`; payment system | Event verification, conditional state, idempotency | Lookup by ID and event ID | Duplicate callbacks, late arrivals, timeouts. |
| W03: cancel order | `orders`, `order_items`, `inventory` | Restore stock only on valid state transition in tx | PK and FK access | Double-cancel, already PAID, mid-tx failures. |
| W04: change price | `products.current_price`, `order_items.unit_price_at_order` | Price snapshot & price-lock policy | Product PK | Old orders unchanged, price change during checkout. |

A **complete design review** identifies both **correctness mechanisms** and **performance mechanisms**. Those two columns differ: indexes do not prevent race conditions; valid transactions alone do not make every query fast.

## 13. Self-Check Exercises and Scenarios

**Scenario 1 — Normalized design that is slow.** The order history screen runs one query for 20 orders, then one query per order to fetch its line items. Should everything merge into one table?

**Hint:** not yet. This is an N+1 pattern. Fetch the order list first, then fetch `order_items` for that ID batch in one query, or use an appropriate JOIN; keep relational boundaries while data semantics still fit.

**Scenario 2 — Index misses the primary query.** `orders` has index `(status, created_at)`, while 90% of history queries filter by `customer_id` and sort `created_at DESC`. What should you check?

**Hint:** inspect `EXPLAIN` and index usage by workload; `(customer_id, created_at DESC, order_id DESC)` may be needed. Do not immediately declare the old index useless if admin queries rely on it.

**Scenario 3 — Pagination multiplies rows.** App JOINs `orders` with `order_items`, applies `LIMIT 20`, and gets only 5 orders with multiple lines each. Why?

**Hint:** `LIMIT` caps **joined rows**, not orders. Page `order_id`s first, then fetch matching line items.

**Scenario 4 — Selling two units when one remains.** Two customers read `available = 1` and submit orders for one product. Why is `CHECK (available >= 0)` insufficient if the app reads and updates unsafely?

**Hint:** pre-reading in the app does not guarantee the value holds at write time; use conditional updates or proper locks inside a transaction, check affected row counts, and roll back on insufficient stock.

**Scenario 5 — Product price changed.** A product rises from 120,000 to 150,000 after orders were created. A report computes `order_items.quantity * products.current_price`. What is wrong?

**Hint:** it uses **current price** for **locked-in** historical order values. Use `unit_price_at_order` and verify the total formula by business timing.

**Scenario 6 — Order retry.** A client sends the same request key twice; the first committed while the response dropped. What must the system do?

**Hint:** look up the order by `(customer_id, request_key)` and return the recorded state without deducting stock again. Handle `UNIQUE` conflicts and uncertain timeout outcomes safely.

**Scenario 7 — Report double-counting.** An order has 3 items and 2 payment attempts. A query JOINs both tables and sums `payments.amount`. What happens?

**Hint:** row counts multiply by relationship multiplicity, inflating sums. Identify aggregation grain and aggregate at the right level (e.g., completed payment transactions) before joining.

**Scenario 8 — Denormalized total.** A company adds `orders.item_total` to speed up reads, yet an item-editing path forgets to update the total. What should be done?

**Hint:** identify the source of truth, update atomically in the same transaction or via a consistent derivation mechanism; add tests and reconciliation queries. If sync cost exceeds read benefit, consider not storing the derived total.

**Scenario 9 — Reports running on the writer.** R04 runs every minute scanning millions of rows, visibly spiking W01 latency. Should we immediately add many redundant tables to the transactional DB?

**Hint:** measure and analyze queries, indexes, and freshness needs; consider incremental summaries, scheduled jobs, or a data warehouse/read replica if consistency permits. Do not alter the core model before weighing trade-offs.

**Scenario 10 — Stale read replica skew.** Order creation commits on the writer, yet the confirmation page reads from a lagging replica and shows "not found." Does that prove the order wasn't created?

**Hint:** no. Address replication lag and **read-your-writes** expectations—for example, read newly created orders from the authoritative writer or use session/version tokens per DBMS capabilities.

**Scenario 11 — Deleting a product.** A discontinued product appears in millions of past orders. Should we physically delete the product and cascade-delete all `order_items` to "clean up"?

**Hint:** generally no. Order history and financial records must be preserved per business rules. Set `is_active = FALSE` and retain records under approved retention policies.

**Scenario 12 — Changing tables without updating tests.** A team splits `orders.total_amount` into `order_items` lines, yet an old API still reads `total_amount`. New tests only check FK constraints, not computed totals. What is missing?

**Hint:** missing cross-checks against **read/write access contracts**. Migrations must update APIs, queries, reports, and regression tests for displayed/aggregated values—not merely confirm tables build cleanly.

## Summary

**Cross-checking logical design against expected read and write operations** means testing the schema against concrete questions: *what do users search for, which tables does the app JOIN, how many rows are read, which records update together, how fresh must data be, and which invariants must always hold?*

A good relational design keeps **keys, relationships, and constraints** aligned with business rules, paired with **access paths and indexes** serving critical queries. For writes, use **transactions, conditional updates, deduplication, and concurrency controls**. For large reads, watch **JOINs, relationship multiplicity, pagination, aggregations, and execution plans**.

Build an **operation – data – constraint – index – test matrix**, test with both edge cases and representative scale, and iterate with measurements. Performance optimization has lasting value only when it **never compromises the data semantics and integrity guarantees the system must uphold**.
