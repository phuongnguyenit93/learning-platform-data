# End-to-End Case Study: Managing Customers, Products, Orders, and Payments

> **Scope:** This lesson belongs to **The Big Picture** chapter of the **DATABASE_FUNDAMENTALS** module. We use a hypothetical online store as an end-to-end scenario to see why we need Database Management Systems, relational modeling, keys, constraints, normalization, SQL, transactions, concurrency control, and indexes. The same scenario also helps clarify when to consider non-relational databases, data connectivity, and analytical data warehouses.

## 1. Context and Questions to Solve

A computer hardware store needs a system supporting four main activities:

1. **Customer management:** store contact information, identify who placed an order, and look up purchase history.
2. **Product management:** manage SKUs, names, current selling prices, active status, and stock quantities.
3. **Order management:** a customer can place multiple orders; an order contains multiple items with quantities and unit prices at purchase time.
4. **Payment management:** record payment requests, results from the payment gateway, and actual amounts collected.

Seemingly simple questions lead directly to fundamental data decisions: How do we know which customer an order belongs to? Does changing a product's price corrupt order history? When two people buy the last item simultaneously, who gets it? If a payment gateway sends the same success notification twice, does money get recorded twice? Should revenue reports include pending transactions?

### Learning Objectives

After this lesson, learners can:

- Translate business requirements into **entities, relationships, keys, and integrity constraints**.
- Explain why data must be split into well-structured tables and when to intentionally store a **snapshot**.
- Read and practice foundational SQL queries to join tables, filter, group, and aggregate data.
- Recognize the need for **transactions**, **concurrency control**, **indexes**, and **idempotent payment handling**.
- Distinguish operational store data from reporting data or non-relational representations.

## 2. Scoping and Business Rules

To keep every example verifiable, the store is assumed to use **VND**, without shipping fees, taxes, promo codes, or refunds in the first version. Those capabilities can be added once the core structure is stable.

| Concept | Rule in the example | Impact on data |
|---|---|---|
| Customer | A customer has 0 or more orders; each order belongs to exactly 1 customer. | `orders.customer_id` references `customers.customer_id`. |
| Product | A product has a unique SKU; it can appear in multiple orders. | Separate `products` table; do not use product name as a key. |
| Order line items | An order can contain multiple products; each product appears at most once per order. | `order_items` table with composite key `(order_id, product_id)`. |
| Price at purchase time | Locked-in unit price does not change with new list prices. | Store `order_items.unit_price_vnd` separately from `products.current_price_vnd`. |
| Quantity | Purchase quantity must be positive; stock must be non-negative. | `CHECK` constraints and conditional stock update operations. |
| Payment | An order can have multiple payment attempts; only **succeeded** transactions count as collected. | Independent `payments` table with status and duplicate-prevention key. |
| History | Do not arbitrarily delete orders and payments once created. | Use cancellation statuses and retention policies, not record deletion to represent canceled orders. |

Distinguish two critical statuses: **order status** (`created`, `confirmed`, `cancelled`) describes order processing progress; **payment status** (`pending`, `succeeded`, `failed`) describes the outcome of a payment attempt. A confirmed order is not necessarily fully paid, and a failed transaction does not automatically mean the order is canceled.

In the example, the merchandise total of an order is:

\[
\text{Order Total} = \sum_{\text{line items}}(\text{quantity} \times \text{unit price at purchase})
\]

An order is considered **fully paid** when it has at least one valid line item and the sum of `succeeded` transactions equals the amount due. Production systems must prevent over-collection; partial payments, refunds, and fees make reconciliation rules more detailed.

## 3. Sample Dataset Used Throughout

Suppose the system currently has two customers and three products:

| Customer ID | Full name | Email |
|---|---|---|
| `C001` | Nguyễn An | `an@example.test` |
| `C002` | Trần Bình | `binh@example.test` |

| Product ID | SKU | Product name | Current price |
|---|---|---|---:|
| `P001` | `KEY-01` | Mechanical keyboard | 450.000 VND |
| `P002` | `MOU-01` | Wireless mouse | 250.000 VND |
| `P003` | `HUB-01` | USB hub | 700.000 VND |

There are two orders:

| Order | Customer | Items | Total | Payment |
|---|---|---|---:|---|
| `O1001` | `C001` | 1 keyboard + 2 mice | 450.000 + 2 × 250.000 = **950.000 VND** | `PAY001`: succeeded 950.000 VND |
| `O1002` | `C002` | 1 USB hub | **700.000 VND** | `PAY002`: pending 700.000 VND |

Therefore, at this moment **`O1001` is fully paid**, while **`O1002` has not collected funds yet**, even though both have records in the payments table. Stock quantities in the SQL examples below represent available stock when the sample data was recorded, not a warehouse stock-movement ledger.

## 4. From a Flat Spreadsheet to a Relational Model

Initially we might record everything in a single table:

| Order | Customer | Email | Product | Quantity | Unit price | Payment outcome |
|---|---|---|---|---:|---:|---|
| `O1001` | Nguyễn An | `an@example.test` | Mechanical keyboard | 1 | 450.000 | Succeeded |
| `O1001` | Nguyễn An | `an@example.test` | Wireless mouse | 2 | 250.000 | Succeeded |
| `O1002` | Trần Bình | `binh@example.test` | USB hub | 1 | 700.000 | Pending |

A flat table presents three common problems:

- **Data duplication:** Nguyễn An's name and email are copied on every row; updating one row while forgetting another causes contradictions.
- **Structural ambiguity:** an order with multiple products and multiple payment attempts multiplies rows via Cartesian expansion; summing totals easily double-counts.
- **Operation anomalies:** without an order, it is hard to store a new product; deleting the last line item can accidentally erase order details.

We separate data by entity, then link them with keys:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "purchased_in"
    ORDERS ||--o{ PAYMENTS : "paid_via"

    CUSTOMERS {
        text customer_id PK
        text full_name
        text email UK
    }
    PRODUCTS {
        text product_id PK
        text sku UK
        numeric current_price_vnd
        int stock_on_hand
    }
    ORDERS {
        text order_id PK
        text customer_id FK
        text status
    }
    ORDER_ITEMS {
        text order_id PK,FK
        text product_id PK,FK
        int quantity
        numeric unit_price_vnd
    }
    PAYMENTS {
        text payment_id PK
        text order_id FK
        numeric amount_vnd
        text status
        text idempotency_key UK
    }
```

Here, `PK` is a **primary key** uniquely identifying a record; `FK` is a **foreign key** referencing a record in another table; `UK` is a **unique key** enforced by a `UNIQUE` constraint. Codes like `C001`, `P001`, and `O1001` are stable internal identifiers assigned by the application for ease of learning; production systems may use numeric IDs or UUIDs. Email and name should not serve as immutable customer identifiers.

The customer–order relationship is **one-to-many**. The order–product relationship is **many-to-many**, resolved into two one-to-many relationships via `order_items`. An order can have multiple payment attempts; each attempt must have its own ID.

## 5. Implementing the Schema with SQL

The code below uses **PostgreSQL**, storing whole VND amounts with `NUMERIC(14,0)` to avoid floating-point (`FLOAT`) precision errors in financial calculations. This is a minimal learning model, not a complete production e-commerce schema.

```sql
CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE products (
    product_id TEXT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price_vnd NUMERIC(14, 0) NOT NULL
        CHECK (current_price_vnd >= 0),
    stock_on_hand INTEGER NOT NULL DEFAULT 0
        CHECK (stock_on_hand >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL DEFAULT 'created'
        CHECK (status IN ('created', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id TEXT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    product_id TEXT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14, 0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, product_id)
);

CREATE TABLE payments (
    payment_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    amount_vnd NUMERIC(14, 0) NOT NULL CHECK (amount_vnd > 0),
    status TEXT NOT NULL
        CHECK (status IN ('pending', 'succeeded', 'failed')),
    idempotency_key TEXT NOT NULL UNIQUE,
    provider_transaction_id TEXT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Constraints directly protected by the database:

| Constraint | Violation example | Expected reaction |
|---|---|---|
| `PRIMARY KEY` | Inserting two customers with `customer_id = 'C001'` | Reject duplicate key record. |
| `FOREIGN KEY` | Inserting an order for non-existent customer `C999` | Reject invalid reference. |
| `UNIQUE` | Two products sharing the same SKU | Reject duplicate SKU. |
| `NOT NULL` | Missing `order_id` | Reject missing data. |
| `CHECK` | `quantity = -2` or `stock_on_hand = -1` | Reject out-of-domain value. |

Not every rule can be expressed via `CHECK`. For instance, **an order must have at least one line item**, **total successful payments must not exceed the order total**, and **cannot accept payments for a canceled order** require additional business logic, consistent transactions, and sometimes triggers or advanced constraints. `UNIQUE(email)` in PostgreSQL is case-sensitive by default; for case-insensitive email uniqueness, normalize emails or design an appropriate index.

### Loading Sample Data

```sql
INSERT INTO customers (customer_id, full_name, email) VALUES
    ('C001', 'Nguyễn An', 'an@example.test'),
    ('C002', 'Trần Bình', 'binh@example.test');

INSERT INTO products
    (product_id, sku, product_name, current_price_vnd, stock_on_hand)
VALUES
    ('P001', 'KEY-01', 'Bàn phím cơ', 450000, 10),
    ('P002', 'MOU-01', 'Chuột không dây', 250000, 20),
    ('P003', 'HUB-01', 'Bộ chia USB', 700000, 5);

INSERT INTO orders (order_id, customer_id, placed_at, status) VALUES
    ('O1001', 'C001', '2026-12-14 09:00:00+07', 'confirmed'),
    ('O1002', 'C002', '2026-12-14 10:00:00+07', 'created');

INSERT INTO order_items
    (order_id, product_id, quantity, unit_price_vnd)
VALUES
    ('O1001', 'P001', 1, 450000),
    ('O1001', 'P002', 2, 250000),
    ('O1002', 'P003', 1, 700000);

INSERT INTO payments
    (payment_id, order_id, amount_vnd, status,
     idempotency_key, provider_transaction_id)
VALUES
    ('PAY001', 'O1001', 950000, 'succeeded', 'req-o1001-1', 'GW-001'),
    ('PAY002', 'O1002', 700000, 'pending', 'req-o1002-1', NULL);
```

**Note:** `stock_on_hand` represents current stock; the sample seed SQL does not simulate full warehouse receiving and shipping history. In a real system, stock levels and order creation must both follow a reservation/fulfillment workflow. If inventory audit trails are needed, add a movement-history table (`inventory_movements`).

## 6. Answering Business Questions with SQL

### 6.1. Which Orders Did Customer `C001` Place?

```sql
SELECT o.order_id, o.placed_at, o.status
FROM orders AS o
WHERE o.customer_id = 'C001'
ORDER BY o.placed_at DESC;
```

Result with sample data: `O1001`. This statement illustrates `SELECT`, `FROM`, `WHERE`, and `ORDER BY`.

### 6.2. What Are the Line Details of Order `O1001`?

```sql
SELECT
    oi.order_id,
    p.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price_vnd,
    oi.quantity * oi.unit_price_vnd AS line_total_vnd
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
WHERE oi.order_id = 'O1001'
ORDER BY p.sku;
```

`JOIN` pulls the product name from the products table, while the **line total** is calculated from the locked `unit_price_vnd` on the order line. If tomorrow the mouse price changes from 250.000 VND to 300.000 VND, order `O1001` still totals **950.000 VND**.

### 6.3. What Is the Total Amount of Each Order?

```sql
SELECT
    o.order_id,
    c.full_name,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0) AS total_vnd
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id, c.full_name
ORDER BY o.order_id;
```

| Order | Customer | `total_vnd` |
|---|---|---:|
| `O1001` | Nguyễn An | 950000 |
| `O1002` | Trần Bình | 700000 |

`LEFT JOIN` preserves orders with no line items yet; `SUM` totals the lines; `GROUP BY` aggregates per order. `COALESCE` turns a missing sum (`NULL`) into `0` for readability, though **an order without line items is not yet a valid payable order**.

### 6.4. Which Orders Have Actually Collected Full Payment?

Do not join **both** `order_items` and `payments` directly and run `SUM` on the combined result: an order with two line items and two payment records will multiply rows and produce wrong totals. Aggregate **each side separately** before joining:

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS total_vnd
    FROM order_items
    GROUP BY order_id
), successful_payments AS (
    SELECT
        order_id,
        SUM(amount_vnd) AS received_vnd
    FROM payments
    WHERE status = 'succeeded'
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(t.total_vnd, 0) AS total_vnd,
    COALESCE(p.received_vnd, 0) AS received_vnd,
    CASE
        WHEN COALESCE(t.total_vnd, 0) = 0 THEN 'invalid_no_items'
        WHEN COALESCE(p.received_vnd, 0) >= t.total_vnd THEN 'paid'
        WHEN COALESCE(p.received_vnd, 0) > 0 THEN 'partially_paid'
        ELSE 'unpaid'
    END AS payment_state
FROM orders AS o
LEFT JOIN order_totals AS t ON t.order_id = o.order_id
LEFT JOIN successful_payments AS p ON p.order_id = o.order_id
ORDER BY o.order_id;
```

| `order_id` | `total_vnd` | `received_vnd` | `payment_state` |
|---|---:|---:|---|
| `O1001` | 950000 | 950000 | `paid` |
| `O1002` | 700000 | 0 | `unpaid` |

Note: `PAY002` is `pending`, so it does **not** contribute to collected funds. The `paid` label is derived from lesson data; in production systems, status is persisted or derived via a reliable reconciliation workflow that verifies provider notifications.

## 7. Why Normalize Data, and When to Keep a Snapshot?

**Normalization** reduces unnecessary duplication and avoids insertion, update, and deletion anomalies:

| Normal form | Connection to the store |
|---|---|
| **1NF**: each cell holds a single value; do not pack product lists into a text column. | Replace `product_ids = 'P001,P002'` with multiple `order_items` rows. |
| **2NF**: for composite keys, non-key attributes must depend on the entire key. | `quantity` depends on all of `(order_id, product_id)`; the canonical product name belongs in `products`. |
| **3NF**: avoid transitive dependencies among non-key attributes. | `customers.full_name` is not copied into `orders` just to look up the customer name. |

`order_items.unit_price_vnd` **intentionally** duplicates the catalog price at order time. This is a business-meaningful snapshot: current price and price accepted by the customer are **two facts at two points in time**, not a normalization bug. If future needs require preserving exact invoice names, taxes, or promotions, appropriate snapshots can be stored directly on order lines or invoices.

Rule of thumb: normalize data that has **a single current source of truth**, while preserving **locked historical values** when the business must prove transaction terms at occurrence time.

## 8. Transactions: Orders and Inventory Must Stay Consistent

Suppose exactly **one** unit of `P002` remains, and two people order it at the same time. The wrong way is:

1. Both requests run `SELECT stock_on_hand` and see `1`.
2. Both create an order.
3. Both deduct stock, causing the system to accept orders beyond sellable inventory.

This is a **race condition**. Checking stock with a read query prior to writing is insufficient. In PostgreSQL, stock can be updated **conditionally and atomically**:

```sql
BEGIN;

UPDATE products
SET stock_on_hand = stock_on_hand - 2
WHERE product_id = 'P002'
  AND is_active = TRUE
  AND stock_on_hand >= 2
RETURNING current_price_vnd;

-- Application must verify UPDATE returns exactly 1 row.
-- If 0 rows (out of stock / inactive): ROLLBACK.
-- On success, use the RETURNING price as the locked-in unit price.

INSERT INTO orders (order_id, customer_id, status)
VALUES ('O1003', 'C001', 'created');

INSERT INTO order_items
    (order_id, product_id, quantity, unit_price_vnd)
VALUES ('O1003', 'P002', 2, 250000);

COMMIT;
```

In the sample data, `P002` costs 250.000 VND, so the final line writes 250000. In a real application, **always use the exact price returned by `RETURNING`**, never hardcode this figure; all operations must execute in **the same transaction**, committing only if reserving stock, creating the order, and creating line items all succeed. On error, `ROLLBACK` undoes the stock deduction too. For multi-product orders, verify reservation of **every** item and lock/update in a consistent order to reduce deadlocks.

Through this we can recognize the **ACID** properties:

- **Atomicity:** either all required operations succeed, or all are aborted.
- **Consistency:** state before and after the transaction obeys data and business constraints.
- **Isolation:** concurrent transactions cannot produce invalid outcomes such as overselling; isolation levels and locking strategies must match the scenario.
- **Durability:** once a transaction executes `COMMIT`, the DBMS guarantees durable persistence per its mechanisms.

`CHECK (stock_on_hand >= 0)` acts as an extra safeguard; the `WHERE stock_on_hand >= 2` predicate paired with checking the updated row count is what decides whether stock is sufficient. In larger systems, **inventory reservation** and **physical stock deduction** may be separated, with reservation expiration and restocking on cancellation.

### Handling Payments Without Duplicate Recording

A payment gateway may send the same callback multiple times due to flaky networks. `idempotency_key` identifies whether a payment request has already been recorded. For instance, on initial receipt:

```sql
INSERT INTO payments
    (payment_id, order_id, amount_vnd, status, idempotency_key)
VALUES ('PAY003', 'O1003', 500000, 'pending', 'req-o1003-1')
ON CONFLICT (idempotency_key) DO NOTHING;
```

If a request with the same key is resent, the `UNIQUE` constraint prevents inserting an extra payment record for the same request. Once the gateway outcome is **verified** and the amount, order ID, and transaction ID match, the application can transition the status:

```sql
UPDATE payments
SET status = 'succeeded',
    provider_transaction_id = 'GW-003'
WHERE payment_id = 'PAY003'
  AND status = 'pending'
RETURNING payment_id;
```

Duplicate callbacks will not transition an already `succeeded` payment a second time. The unique constraint on `provider_transaction_id` prevents one provider transaction ID from being bound to multiple payments. **Database idempotency does not replace callback signature verification, amount validation, and securing the overall payment flow.** When an order allows multiple successful payments, business logic must also lock/reconcile remaining balance inside a transaction to prevent over-collection. Never hold a database transaction open while waiting on an HTTP call to a payment gateway; record a pending state and process the outcome afterward.

## 9. Concurrent Access, Indexes, and Performance

Beyond inventory, multiple sessions may concurrently update order statuses, process payments, cancel orders, or run reports. Understand:

- **Row locks** and conditional updates coordinate conflicting writes to the same data.
- **Isolation levels** (`READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE` in PostgreSQL) govern which concurrency anomalies are prevented. Raising isolation levels may require retrying conflicting transactions.
- **Deadlocks** can still occur when multiple transactions lock resources in different orders; order operations consistently and implement safe retry logic.

As data grows, the system frequently filters orders by customer sorted by time, or reconciles payments for an order. We can add indexes:

```sql
CREATE INDEX idx_orders_customer_placed
    ON orders (customer_id, placed_at DESC);

CREATE INDEX idx_payments_order_status
    ON payments (order_id, status);
```

Indexes act like a table of contents to locate matching data quickly, yet consume space and incur maintenance overhead on writes. PostgreSQL automatically creates indexes backing `PRIMARY KEY` and `UNIQUE`, so do not add redundant indexes with the same structure on those columns. On large tables, inspect real execution plans with `EXPLAIN (ANALYZE, BUFFERS)` in a suitable environment and benchmark representative queries before creating indexes.

## 10. Where Do Relational, Non-Relational, and Data Warehouses Fit?

A **relational database** fits as the primary transactional store for this scenario thanks to foreign keys, constraints, SQL, and transactions. Still, the same domain can maintain additional **representations serving other goals**:

| Need | Approach to consider | Notes |
|---|---|---|
| Ordering, stock reservation, payment recording | PostgreSQL or equivalent relational DBMS | Prioritizes data consistency and transactions. |
| Fast order-detail page loads | Relational query or JSON document generated from the order | If a copy exists, it must sync whenever the order changes. |
| Keyword product search | DB search index or dedicated search engine | Search index data may lag behind catalog updates. |
| Multi-month/year revenue analytics | Analytical data warehouse receiving data from operational systems | Requires metric definitions, cancellation/refund handling, and duplicate prevention. |

Example **document** (JSON) representation of an order for rendering a detail screen:

```json
{
  "order_id": "O1001",
  "customer": { "customer_id": "C001", "full_name": "Nguyễn An" },
  "items": [
    { "product_id": "P001", "quantity": 1, "unit_price_vnd": 450000 },
    { "product_id": "P002", "quantity": 2, "unit_price_vnd": 250000 }
  ],
  "total_vnd": 950000,
  "received_vnd": 950000,
  "payment_state": "paid"
}
```

This document is easy to read for one screen, yet contains aggregated totals and duplicated customer information. If source data changes, a synchronization policy is required. A document/NoSQL database can also serve as the primary store in certain systems; selection depends on query patterns, transaction needs, data constraints, scale, and operational teams. Do not infer that simply having JSON means replacing all relational data with NoSQL.

For analytics, the question **"what was revenue on 14/12?"** requires clear definitions: order date or payment collection date, which time zone, whether pending transactions count, and how canceled orders or refunds are treated. A data warehouse may contain payment event fact tables alongside customer/product/time dimensions; ETL/ELT pipelines must preserve lineage, prevent duplicate loads, and reconcile against operational data. Selecting a storage tool starts from **business rules and data access patterns**.

## 11. Operations and Data Protection

Even a correct schema requires minimum operational principles:

1. **Access permissions:** reporting accounts only need appropriate read permissions; payment-handling apps should only access required tables and columns.
2. **Personal data protection:** minimize collected customer data and restrict access to emails/addresses; never store card numbers, CVVs, or payment secrets in the `payments` table.
3. **Query safety:** use parameterized queries; never concatenate user strings directly into SQL.
4. **Recovery:** take periodic backups and test restores; define acceptable recovery point and downtime targets.
5. **Observability:** track slow queries, lock contention, transaction failures, sync lag, payment discrepancies, and stuck pending orders.
6. **Data lifecycle:** prioritize audit trails for status changes and reconciliation; retain, anonymize, or delete personal data in accordance with regulations and legitimate requirements.

This learning model omits user accounts, shipping addresses, SKU variants, taxes, discounts, shipping fees, inventory reservations, refunds, financial ledgers, and multiple currencies. When extending it, first write down explicit **business invariants** before altering the schema.

## 12. Practice Exercises with Suggested Answers

**Exercise 1 — Distinguishing keys.** If two customers are both named Nguyễn An, is using `full_name` to link orders safe?

**Hint:** No. Names can collide and change. Join via `customers.customer_id` and `orders.customer_id`; email is a contact attribute and should not be used as the primary foreign key.

**Exercise 2 — Historical price.** If the current price of `P002` changes to 300.000 VND, what will the total of order `O1001` be?

**Answer:** Still **950.000 VND**, because order line `O1001` stores the purchase unit price of 250.000 VND rather than pulling the current price from `products`.

**Exercise 3 — Pending payment.** Why does `O1002` have a `PAY002` record of 700.000 VND yet remain `unpaid`?

**Answer:** `PAY002.status = 'pending'`; only `succeeded` transactions count toward collected funds.

**Exercise 4 — Multiple tables.** Where can a query that both `JOIN`s `order_items` and `JOIN`s `payments` on the same order and runs `SUM` go wrong?

**Hint:** Multiple line items multiplied by multiple payment rows create extra intermediate rows; aggregate each table separately via `GROUP BY`/CTEs before joining.

**Exercise 5 — Concurrent writes.** One unit remains in stock while two buy requests arrive concurrently. Why is `UPDATE products SET stock_on_hand = stock_on_hand - 1 WHERE product_id = ... AND stock_on_hand >= 1` safer than `SELECT`ing stock followed by an unconditional `UPDATE`?

**Hint:** The condition and mutation are evaluated in the same atomic update operation; only the request that actually updates one row proceeds to create the order, within the same transaction.

**Exercise 6 — Extension.** To support an order with two successful payments of 300.000 VND each against a total due of 700.000 VND, what should the status be?

**Answer:** `partially_paid`, with 600.000 VND received and 100.000 VND remaining. Over-collection must be guarded against when multiple payment requests arrive concurrently.

## 13. Connecting the Case Study to Module Topics

| Foundational topic | Practical question raised by the store |
|---|---|
| Database Management System | Which system stores data durably, supports multiple users, and controls access permissions? |
| Relational / non-relational models | Should customers, products, orders, and payments be organized as tables or documents, and for what queries? |
| Keys and integrity constraints | How to block orders referencing non-existent customers or negative quantities? |
| Normalization | How to avoid duplicating names/emails while preserving historical purchase prices? |
| SQL | How to query purchase history, compute order totals, and verify collected amounts? |
| Transactions and concurrency | How to deduct stock and create orders consistently when many customers buy simultaneously? |
| Indexes | How to quickly look up a customer's orders across millions of rows? |
| Data connectivity & operations | How to handle payment callbacks, prevent duplicate writes, back up, and reconcile reports? |
| Data warehouse | How to aggregate revenue by day, product, and customer while preserving accounting definitions? |

**Takeaway:** Database design begins by identifying **business facts**, **relationships**, **inviolable rules**, and **questions to query**. Only from there do you select storage models, SQL syntax, transactions, indexes, and pipelines to analytical systems. This five-table set — `customers`, `products`, `orders`, `order_items`, `payments` — will serve as a consistent reference point for the concepts ahead.
