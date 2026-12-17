# Normalizing the Design and Explaining Historical Snapshots to Preserve

An online store wants to build a database for customers, products, orders, payments, and delivery history. The initial Excel spreadsheet lumped everything into one table: each row represented a product in an order, while customer name, email, address, product name, current price, and order status were repeated across multiple rows.

This design is easy to start with, yet quickly produces bugs: updating an email requires editing multiple rows, renaming a product alters historical order reports, deleting an address can wipe out records of completed deliveries, and it becomes impossible to explain which statuses an order passed through.

This practical exercise combines two goals:

1. **Normalize transactional data** to reduce duplication, prevent anomalies, and protect integrity.
2. **Preserve the exact historical snapshots required** to explain a past transaction even when master data changes.

The core principle is to normalize master data and business relationships while intentionally persisting values that became historical facts of a transaction at the moment it occurred. Not every repeated value is a design flaw; certain snapshots are essential evidence to keep.

This lesson belongs to the **Integrated Exercises** chapter of the **DATABASE_FUNDAMENTALS** module, connecting relational modeling, keys, integrity constraints, normalization, SQL, transactions, storage, and data lifecycle. Examples use PostgreSQL and a hypothetical online store.

## 1. Learning Objectives

After this exercise, learners will be able to:

1. Analyze flat tables and identify repeating attribute groups.
2. Identify primary keys, foreign keys, and basic functional dependencies.
3. Decompose a design through 1NF, 2NF, and 3NF.
4. Design master tables, transaction tables, line-item tables, and status history tables.
5. Distinguish current master data from point-in-time transaction snapshots.
6. Explain why snapshots of selling price, product name, tax, discount, and shipping address must be kept.
7. Choose constraints and indexes to guarantee consistency.
8. Use transactions to create orders and record status history atomically.
9. Write queries to reconstruct an order exactly as placed.
10. Propose retention policies for business snapshots, audits, and backups.

## 2. Scenario and Business Requirements

A store has the following operations:

- Customers register, update contact information, and save multiple addresses.
- Administrators create products and update SKUs, names, prices, and active statuses.
- Customers place orders containing multiple products.
- Orders are confirmed, paid, packed, shipped, or cancelled.
- Each order may have multiple payment attempts.
- Staff need to review the exact contents and monetary amounts of past orders.
- Customer support needs to know when an order changed status and who performed the change.

### 2.1. Rules to Preserve

1. A customer may have many orders.
2. An order has one or more line items.
3. A product may appear in many orders.
4. Each line item belongs to exactly one order and references one product.
5. An order uses a single currency for all monetary amounts in that order.
6. Renaming a product or changing its price must not alter invoices of already placed orders.
7. A customer changing their address must not alter the address of already shipped orders.
8. Deleting or discontinuing a product must not erase historical order records.
9. Current status must remain consistent with status transition history.
10. Personal data should only be captured and retained to the extent required by retention policy.

### 2.2. Scope Assumptions

To keep the exercise focused on data design:

- Each order uses a single currency.
- Each order has one shipping address.
- Current product prices are stored in the products table for this hypothetical store.
- Price, tax, discount, and total amounts are determined at order placement and saved on the order.
- Certain historical values must be kept even when master records are updated.

In multi-country or multi-price-list systems, separate price tables by currency, region, and effective date ranges may be needed.

## 3. Initial Unnormalized Design

Suppose the development team creates a flat table:

| order_id | order_date | customer_id | customer_name | customer_email | address | product_id | product_name | unit_price_at_order | quantity | status |
|---|---|---|---|---|---|---|---|---:|---:|---|
| 501 | 2026-06-10 | 21 | An | an@example.test | 12 Lê Lợi | 301 | Keyboard | 850000 | 1 | paid |
| 501 | 2026-06-10 | 21 | An | an@example.test | 12 Lê Lợi | 302 | Mouse | 250000 | 2 | paid |
| 502 | 2026-06-11 | 21 | An | an@example.test | 12 Lê Lợi | 301 | Keyboard | 900000 | 1 | shipped |

This table has one row per product in an order. Order and customer attributes repeat across rows. The product name and price on order 501 could also get overwritten if the team pulled current data from a product table when displaying old orders.

### 3.1. Data Anomalies

**Update anomaly:** When a customer changes their email, multiple rows must be updated. If one row is missed, the same `customer_id` ends up with two different emails.

**Insert anomaly:** A new product cannot be added before any order exists if product details exist only inside the orders table.

**Delete anomaly:** Deleting the last order line referencing a product can wipe out the only record of that product.

**Historical anomaly:** Current prices and names can replace the prices and names applied at order placement, corrupting historical invoices.

**Status anomaly:** `status` repeats on every row; one line item could say `paid` while another says `shipped` for the exact same `order_id`.

### 3.2. Distinguishing Master Data and Transactional Data

| Category | Examples | How to Manage |
|---|---|---|
| Customer master data | Current name, email, phone number | `customers` table |
| Address master data | Saved addresses in customer profile | `customer_addresses` table |
| Product master data | SKU, current name, current price | `products` table |
| Order header | Customer, placement time, currency, current status | `orders` table |
| Order line items | Product, quantity, applied price | `order_items` table |
| Status history | Status, timestamp, actor | `order_status_history` table |
| Payments | Payment attempts, amounts, provider transaction IDs | `payments` table |

Separating data by role clarifies which attributes represent current truth and which represent truth at the time of a transaction.

## 4. Normalizing the Design

### 4.1. First Normal Form (1NF)

A table is in 1NF when every cell contains a single value from its column's domain, without repeating groups or multi-value lists stuffed into a single cell to replace relationships.

The flat table above might technically satisfy 1NF if every cell holds a single scalar value; its main problems are partial/transitive dependencies and data duplication. The `product_ids` example below illustrates a variant that violates even 1NF.

Example of what not to store:

```text
order_id = 501
product_ids = "301,302"
quantities = "1,2"
```

Instead, each product in an order is a separate row in `order_items`. This enables keys, quantity checks, `JOIN`s, filtering, and independent line updates.

1NF does not mean every column must be the simplest primitive; PostgreSQL offers JSON/arrays for specific use cases. However, whenever elements must be referenced, validated, joined, or updated independently, model them as rows with explicit keys.

### 4.2. Second Normal Form (2NF)

2NF requires the table to be in 1NF and every non-key attribute to depend fully on the entire candidate key, not on just part of a composite key.

In an order line table, if the key is `(order_id, line_no)`:

- `quantity`, `unit_price`, and `product_id` depend on the full line `(order_id, line_no)`.
- `order_date`, `customer_id`, and `status` depend only on `order_id`, not `line_no`.
- `customer_name` depends on `customer_id`.
- Current product name depends on `product_id`.

Therefore, header attributes move to `orders`; customer details move to `customers`; current product attributes move to `products`.

### 4.3. Third Normal Form (3NF)

3NF requires the table to be in 2NF and no non-key attribute to depend transitively on a key through another non-key attribute.

For example, if `orders` stored `customer_id`, `customer_email`, and `customer_name`:

```text
order_id -> customer_id
customer_id -> customer_email, customer_name
```

Email and current customer name depend on `customer_id`, not directly on the order itself. Moving them to `customers` avoids having to update every order when a customer updates their profile.

Similarly, current product name and price live in `products`; status labels and metadata can live in `order_statuses`.

### 4.4. Decomposition Diagram

```mermaid
flowchart TD
    A["Flat table order_export"] --> B["customers"]
    A --> C["customer_addresses"]
    A --> D["products"]
    A --> E["orders"]
    A --> F["order_items"]
    A --> G["order_statuses"]
    E --> H["order_status_history"]
    E --> I["payments"]
    B --> E
    C --> E
    D --> F
    G --> E
    E --> F
```

The diagram shows data separated by entity and relationship. Intentional historical snapshots reside in `orders` and `order_items`, as explained next.

## 5. Relational Schema Design

### 5.1. `customers` Table

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone_number VARCHAR(32),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);
```

This table holds current customer info. Changing an email or phone updates a single row. If the organization needs profile edit history, add a `customer_profile_history` table or dedicated audit events; do not snapshot entire customer profiles on every transaction by default.

### 5.2. `customer_addresses` Table

```sql
CREATE TABLE customer_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    recipient_name TEXT NOT NULL,
    address_line1 TEXT NOT NULL,
    address_line2 TEXT,
    city TEXT NOT NULL,
    region TEXT,
    postal_code VARCHAR(16),
    country_code CHAR(2) NOT NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX customer_one_default_address_uq
ON customer_addresses(customer_id)
WHERE is_default;
```

A customer can save multiple addresses, though in this example at most one default address is permitted. The partial unique index enforces this rule in the DBMS. The application should swap default flags within a transaction to avoid windows with zero or two default addresses unexpectedly.

### 5.3. `products` Table

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_unit_price NUMERIC(19, 4) NOT NULL
        CHECK (current_unit_price >= 0),
    currency_code CHAR(3) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

`products` holds current catalog descriptions and prices for storefront display. Updating a name or price here must never mutate already created `order_items`.

### 5.4. `order_statuses` Table

```sql
CREATE TABLE order_statuses (
    status_code VARCHAR(24) PRIMARY KEY,
    display_name TEXT NOT NULL,
    is_terminal BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO order_statuses (status_code, display_name, is_terminal)
VALUES
    ('pending', 'Pending confirmation', FALSE),
    ('paid', 'Paid', FALSE),
    ('packing', 'Packing', FALSE),
    ('shipped', 'Shipped', FALSE),
    ('completed', 'Completed', TRUE),
    ('cancelled', 'Cancelled', TRUE);
```

A lookup table fits well when statuses carry display names, metadata, or administrative governance. This table defines valid status values; rules dictating which transitions are permitted must be enforced separately.

### 5.5. `orders` Table

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    status_code VARCHAR(24) NOT NULL
        REFERENCES order_statuses(status_code),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    currency_code CHAR(3) NOT NULL,
    shipping_address_id BIGINT
        REFERENCES customer_addresses(address_id) ON DELETE SET NULL,
    buyer_name_snapshot TEXT NOT NULL,
    buyer_email_snapshot TEXT NOT NULL,
    shipping_recipient_snapshot TEXT NOT NULL,
    shipping_line1_snapshot TEXT NOT NULL,
    shipping_line2_snapshot TEXT,
    shipping_city_snapshot TEXT NOT NULL,
    shipping_region_snapshot TEXT,
    shipping_postal_code_snapshot VARCHAR(16),
    shipping_country_code_snapshot CHAR(2) NOT NULL,
    subtotal_snapshot NUMERIC(19, 4) NOT NULL
        CHECK (subtotal_snapshot >= 0),
    discount_total_snapshot NUMERIC(19, 4) NOT NULL DEFAULT 0
        CHECK (discount_total_snapshot >= 0),
    tax_total_snapshot NUMERIC(19, 4) NOT NULL DEFAULT 0
        CHECK (tax_total_snapshot >= 0),
    grand_total_snapshot NUMERIC(19, 4) NOT NULL
        CHECK (grand_total_snapshot >= 0),
    pricing_rule_version VARCHAR(40) NOT NULL,
    CHECK (discount_total_snapshot <= subtotal_snapshot),
    CHECK (
        grand_total_snapshot =
        subtotal_snapshot - discount_total_snapshot + tax_total_snapshot
    )
);
```

`customer_id` links the order to the customer for current relationship lookup. Snapshot columns retain the information required to explain the placed order. `shipping_address_id` is an optional reference back to the source address; if that address is deleted, the FK sets the reference to `NULL` while all snapshot columns remain intact.

Do not cascade-delete customers or products referenced by orders. Normally you deactivate or hide master records, keep historical links, and apply separate retention policies.

### 5.6. `order_items` Table

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    sku_snapshot VARCHAR(40) NOT NULL,
    product_name_snapshot TEXT NOT NULL,
    quantity NUMERIC(12, 3) NOT NULL CHECK (quantity > 0),
    unit_price_snapshot NUMERIC(19, 4) NOT NULL
        CHECK (unit_price_snapshot >= 0),
    line_subtotal_snapshot NUMERIC(19, 4) NOT NULL
        CHECK (line_subtotal_snapshot >= 0),
    discount_amount_snapshot NUMERIC(19, 4) NOT NULL DEFAULT 0
        CHECK (discount_amount_snapshot >= 0),
    tax_rate_snapshot NUMERIC(9, 6) NOT NULL
        CHECK (tax_rate_snapshot >= 0),
    tax_amount_snapshot NUMERIC(19, 4) NOT NULL DEFAULT 0
        CHECK (tax_amount_snapshot >= 0),
    line_total_snapshot NUMERIC(19, 4) NOT NULL
        CHECK (line_total_snapshot >= 0),
    PRIMARY KEY (order_id, line_no),
    CHECK (discount_amount_snapshot <= line_subtotal_snapshot),
    CHECK (
        line_total_snapshot =
        line_subtotal_snapshot - discount_amount_snapshot + tax_amount_snapshot
    )
);

CREATE INDEX order_items_product_idx
ON order_items(product_id);
```

The composite primary key `(order_id, line_no)` uniquely identifies each line within an order. `product_id` links back to the master product; `sku_snapshot`, `product_name_snapshot`, and `unit_price_snapshot` capture values locked at placement time. `ON DELETE RESTRICT` prevents deleting products still referenced in history.

In this example, `line_subtotal_snapshot`, `discount_amount_snapshot`, `tax_rate_snapshot`, `tax_amount_snapshot`, and `line_total_snapshot` are computed per pricing/tax rules at placement time. Real-world formulas must conform to tax law, discount application order, and organizational rounding rules.

### 5.7. `order_status_history` Table

```sql
CREATE TABLE order_status_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    status_code VARCHAR(24) NOT NULL
        REFERENCES order_statuses(status_code),
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    changed_by TEXT NOT NULL,
    reason TEXT
);

CREATE INDEX order_status_history_order_time_idx
ON order_status_history(order_id, changed_at, history_id);
```

This table is an event log: every status change appends a row. Never overwrite prior history by merely updating `orders.status_code`. `orders.status_code` holds the current status for fast filtering; `order_status_history` explains the progression that occurred.

### 5.8. `payments` Table

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    provider_code VARCHAR(32) NOT NULL,
    provider_reference VARCHAR(100),
    idempotency_key VARCHAR(100) NOT NULL UNIQUE,
    amount NUMERIC(19, 4) NOT NULL CHECK (amount >= 0),
    currency_code CHAR(3) NOT NULL,
    payment_status VARCHAR(24) NOT NULL
        CHECK (payment_status IN ('initiated', 'authorized', 'captured', 'failed', 'refunded')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ
);

CREATE INDEX payments_order_idx ON payments(order_id);
```

Each payment attempt is a separate record so retries, failures, and successful transactions are preserved. `idempotency_key` identifies duplicate requests from clients/providers; processing logic must ensure repeated requests never apply business effects twice.

### 5.9. Overall Relationship Diagram

```mermaid
erDiagram
    CUSTOMERS ||--o{ CUSTOMER_ADDRESSES : has
    CUSTOMERS ||--o{ ORDERS : places
    CUSTOMER_ADDRESSES o|--o{ ORDERS : source_for
    ORDER_STATUSES ||--o{ ORDERS : current_status
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : referenced_by
    ORDERS ||--o{ ORDER_STATUS_HISTORY : records
    ORDER_STATUSES ||--o{ ORDER_STATUS_HISTORY : status_event
    ORDERS ||--o{ PAYMENTS : paid_by
```

The diagram focuses on primary relationships. Snapshot columns live directly on the order and order items rather than as FKs pointing to current master data.

## 6. Why Must Historical Snapshots Be Preserved?

Normalization resolves master data duplication; snapshots preserve the truth of a transaction at the moment it occurred. These two goals complement each other.

### 6.1. Product Price and Description at Purchase Time

Suppose product `P301` is named "Mechanical Keyboard" and priced at `850,000`. A customer orders one unit on June 10. On June 20, the store renames it to "Mechanical Keyboard Pro" and raises the price to `920,000`.

If old invoices joined `products` to retrieve the current name and price, the June 10 invoice would display the new name and price. That falsifies history.

Therefore, `order_items` keeps:

- `product_id`: link to the master product.
- `sku_snapshot`: SKU recorded on the order.
- `product_name_snapshot`: display name when sold.
- `unit_price_snapshot`: applied unit price.
- `tax_rate_snapshot`, `tax_amount_snapshot`: applied tax rate/amount.
- `discount_amount_snapshot`: applied discount.
- `line_total_snapshot`: finalized line total.

Master products can change name, price, or active status without altering historical transaction documents.

### 6.2. Shipping Address at Order Placement

Customers may move or edit addresses in their profile. If orders only stored `address_id` and always joined current addresses, old orders would display the new address.

`orders` therefore stores snapshots of recipient, address lines, city, postal code, and country at order placement. `shipping_address_id` is a source reference aiding lookup; the snapshot fields are what reconstruct the order's actual shipping destination.

### 6.3. Buyer Identity and Billing Information

Depending on business and legal requirements, documents may need to retain buyer name, billing email, legal entity name, tax ID, or billing address at issuance time. Capture only the fields strictly required for documents and retention periods.

Do not blindly copy a customer's entire profile onto every order without clear purpose. Every personal-data snapshot adds another copy that must be protected and governed by retention rules.

### 6.4. Totals and Calculation Rules

An invoice must explain how its total was derived. Thus, you may store:

- Pre-discount subtotal.
- Discounts.
- Tax rates and tax amounts.
- Grand total.
- Currency.
- Pricing/tax rule version or promotion code.

If only the grand total is stored, changing tax or promo rules later makes reconstructing the math difficult. If only current catalog prices are stored and recalculated, historical results can shift.

Not every aggregate needs a snapshot. Decide based on audit, invoicing, reconciliation, and exact recalculation requirements.

## 7. Do Snapshots Violate Normalization?

This is a critical question in this exercise.

Storing the current `product_name` in `products` while also copying it into `order_items` as `product_name_snapshot` might look like redundant data. Yet their semantics differ:

| Column | Meaning | Should It Change When the Product Is Renamed? |
|---|---|---|
| `products.product_name` | Current name in the catalog | Yes |
| `order_items.product_name_snapshot` | Name recorded on the order line at purchase time | No |

A snapshot is not a continuously synchronized copy of master data. It is an immutable attribute of the sale event.

For the key `(order_id, line_no)`, snapshot attributes describe that specific transaction line. They do not mean "the current name of `product_id`"; they mean "the name used on this line item." Consequently, snapshots must never be updated by triggers whenever `products` changes.

### 7.1. Guidelines for Selecting Snapshots

Keep a snapshot when:

- The value can change after the transaction.
- The value is needed to explain, reconstruct, or reconcile past events.
- The value was used to compute money, rights, or obligations.
- The source record could be deleted, hidden, or modified over time.

Reference master data directly when:

- Only current state is needed.
- Historical values carry no business meaning.
- Data can be reliably reconstructed from a versioned source.
- Copying increases personal data exposure or storage cost with no benefit.

### 7.2. Snapshots Do Not Replace Full History

If you need to know how catalog prices changed day by day, having only the current price in `products` and sold prices in `order_items` is insufficient. You need a dedicated price history table or event log.

Example:

```sql
CREATE TABLE product_price_history (
    price_history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    currency_code CHAR(3) NOT NULL,
    unit_price NUMERIC(19, 4) NOT NULL CHECK (unit_price >= 0),
    effective_at TIMESTAMPTZ NOT NULL,
    changed_by TEXT NOT NULL,
    change_reason TEXT
);

CREATE INDEX product_price_history_lookup_idx
ON product_price_history(product_id, currency_code, effective_at DESC);
```

This table records price changes. It answers "what catalog price was declared at a given time?" Meanwhile, `order_items` answers "what price did a specific order apply?" Because these are distinct questions, both forms of history may need to coexist.

Finding the latest price effective at a specific timestamp:

```sql
SELECT unit_price, effective_at
FROM product_price_history
WHERE product_id = 301
  AND currency_code = 'VND'
  AND effective_at <= TIMESTAMPTZ '2026-06-10 09:00:00+07'
ORDER BY effective_at DESC, price_history_id DESC
LIMIT 1;
```

This query assumes each price change is recorded as an event and `effective_at` marks when it took effect. If non-overlapping validity intervals must be managed, add appropriate constraints and version-writing workflows.

## 8. Status Snapshots and Change History

`orders.status_code` holds the current status so order lists filter quickly. `order_status_history` stores every status transition.

Example timeline for an order:

| Timestamp | Status | Actor |
|---|---|---|
| 06/10 09:00 | `pending` | `checkout-service` |
| 06/10 09:02 | `paid` | `payment-worker` |
| 06/10 10:15 | `packing` | `warehouse-user-17` |
| 06/10 15:40 | `shipped` | `fulfillment-service` |
| 06/12 11:20 | `completed` | `delivery-webhook` |

If only the final `completed` status were kept, you could not explain when payment, packing, and shipping occurred.

### 8.1. Writing Status and History in the Same Transaction

```sql
BEGIN;

WITH changed AS (
    UPDATE orders
    SET status_code = 'paid'
    WHERE order_id = 501
      AND status_code = 'pending'
    RETURNING order_id, status_code
)
INSERT INTO order_status_history (
    order_id, status_code, changed_by, reason
)
SELECT order_id, status_code, 'payment-worker', 'Payment confirmed'
FROM changed;

COMMIT;
```

If no order is in `pending` status, the CTE returns zero rows and writes no history event. In application code, check the affected row count to confirm whether the transition succeeded. Transition authorization can be expanded via a transition table or business logic.

Updating current status and appending the history event within the same transaction prevents states where status changes without a log entry, or history records a transition that never occurred.

### 8.2. Querying the Timeline

```sql
SELECT
    status_code,
    changed_at,
    changed_by,
    reason
FROM order_status_history
WHERE order_id = 501
ORDER BY changed_at, history_id;
```

Never edit old history rows when new events occur. If a manual entry error must be corrected, use an audited correction workflow or append an adjustment event rather than deleting audit trails unexplained.

## 9. Creating Orders and Capturing Snapshots in a Transaction

Snapshots must be captured when the transaction is confirmed. Do not create an order first and join master data hours later to populate snapshots, as names, addresses, or prices may have changed in the meantime.

### 9.1. Creating the Header from Master Data

Example creating an order from a chosen customer and address:

```sql
BEGIN;

INSERT INTO orders (
    customer_id,
    status_code,
    currency_code,
    shipping_address_id,
    buyer_name_snapshot,
    buyer_email_snapshot,
    shipping_recipient_snapshot,
    shipping_line1_snapshot,
    shipping_line2_snapshot,
    shipping_city_snapshot,
    shipping_region_snapshot,
    shipping_postal_code_snapshot,
    shipping_country_code_snapshot,
    subtotal_snapshot,
    discount_total_snapshot,
    tax_total_snapshot,
    grand_total_snapshot,
    pricing_rule_version
)
SELECT
    c.customer_id,
    'pending',
    'VND',
    a.address_id,
    c.full_name,
    c.email,
    a.recipient_name,
    a.address_line1,
    a.address_line2,
    a.city,
    a.region,
    a.postal_code,
    a.country_code,
    0, 0, 0, 0,
    'pricing-v1'
FROM customers AS c
JOIN customer_addresses AS a
  ON a.customer_id = c.customer_id
WHERE c.customer_id = 21
  AND a.address_id = 88
  AND c.is_active = TRUE
RETURNING order_id;
```

The application captures the returned `order_id` and proceeds to insert line items in the same transaction. If the customer is not found or the address does not belong to that customer, `INSERT` creates no order.

The examples below use `order_id = 9001` as an illustrative returned ID; the application must bind the actual ID returned by `RETURNING` rather than assuming a sequence always produces `9001`.

### 9.2. Snapshotting Product Data into Line Items

Within the same transaction, the application reads the product and inserts `order_items` from confirmed values:

```sql
INSERT INTO order_items (
    order_id,
    line_no,
    product_id,
    sku_snapshot,
    product_name_snapshot,
    quantity,
    unit_price_snapshot,
    line_subtotal_snapshot,
    discount_amount_snapshot,
    tax_rate_snapshot,
    tax_amount_snapshot,
    line_total_snapshot
)
SELECT
    9001,
    1,
    p.product_id,
    p.sku,
    p.product_name,
    2,
    p.current_unit_price,
    2 * p.current_unit_price,
    0,
    0.08,
    2 * p.current_unit_price * 0.08,
    2 * p.current_unit_price * 1.08
FROM products AS p
WHERE p.product_id = 301
  AND p.currency_code = 'VND'
  AND p.is_active = TRUE;
```

This illustrates a single line with an 8% tax rate, not a universal tax rule. Production systems must apply exact tax policies, discounts, rounding, and currencies. Verify the inserted row count; if the product does not exist or is inactive, abort the transaction.

The `currency_code` predicate ensures this example only picks a product priced in `VND`, matching the order currency. For multi-currency catalogs, source prices from a price table keyed by `product_id` and `currency_code` rather than a single price column on `products`.

When prices can be updated concurrently, the application must lock in a consistent price version: either read/lock the price record in the transaction, or read from a versioned/effective-dated price table and store the version alongside the snapshot. Never read price at one moment and tax/discount at another without clear rules.

### 9.3. Computing Order Totals from Captured Lines

After inserting all line items, update order totals from the line snapshots:

```sql
UPDATE orders AS o
SET subtotal_snapshot = x.subtotal,
    discount_total_snapshot = x.discount_total,
    tax_total_snapshot = x.tax_total,
    grand_total_snapshot =
        x.subtotal - x.discount_total + x.tax_total
FROM (
    SELECT
        order_id,
        SUM(line_subtotal_snapshot) AS subtotal,
        SUM(discount_amount_snapshot) AS discount_total,
        SUM(tax_amount_snapshot) AS tax_total
    FROM order_items
    WHERE order_id = 9001
    GROUP BY order_id
) AS x
WHERE o.order_id = x.order_id;
```

The application must verify line counts, totals, and rounding rules before `COMMIT`. Totals on `orders` are finalized transaction summary snapshots for lookup and reconciliation; they must update in the exact same transaction as the line items.

If no line items were added, abort the transaction rather than committing an empty order.

### 9.4. Recording Initial Status and Committing

```sql
INSERT INTO order_status_history (
    order_id, status_code, changed_by, reason
)
VALUES (9001, 'pending', 'checkout-service', 'Order created');

COMMIT;
```

If any step fails, `ROLLBACK` so no order is left missing lines, with wrong totals, or lacking initial status history.

## 10. Querying Historical Orders Properly

### 10.1. Displaying the Invoice as Placed

```sql
SELECT
    o.order_id,
    o.placed_at,
    o.buyer_name_snapshot,
    o.buyer_email_snapshot,
    o.shipping_recipient_snapshot,
    o.shipping_line1_snapshot,
    o.shipping_city_snapshot,
    o.shipping_country_code_snapshot,
    oi.line_no,
    oi.sku_snapshot,
    oi.product_name_snapshot,
    oi.quantity,
    oi.unit_price_snapshot,
    oi.discount_amount_snapshot,
    oi.tax_amount_snapshot,
    oi.line_total_snapshot,
    o.currency_code,
    o.grand_total_snapshot
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.order_id = 9001
ORDER BY oi.line_no;
```

This query reads snapshots from the order and order items. Do not `JOIN products` to fetch `product_name` or `current_unit_price` when reconstructing an old invoice.

### 10.2. Displaying Current Product Info

If a support screen wants to show staff how the product is currently listed, `JOIN products`:

```sql
SELECT
    oi.order_id,
    oi.product_name_snapshot AS product_name_at_order,
    p.product_name AS current_product_name,
    oi.unit_price_snapshot AS sold_unit_price,
    p.current_unit_price AS current_catalog_price
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
WHERE oi.order_id = 9001;
```

Use clear column aliases so readers never confuse historical sold prices with current catalog prices.

### 10.3. Reconstructing Status at a Point in Time

To find the last recorded status prior to a given timestamp:

```sql
SELECT status_code, changed_at, changed_by
FROM order_status_history
WHERE order_id = 9001
  AND changed_at <= TIMESTAMPTZ '2026-06-11 12:00:00+07'
ORDER BY changed_at DESC, history_id DESC
LIMIT 1;
```

This returns status according to event history. If events can arrive late or be backfilled, add explicit rules distinguishing effective time from ingestion time to avoid misinterpreting historical order.

## 11. What to Snapshot vs. What Not to Snapshot

Never snapshot the entire database every time an order is created. Identify which values carry historical meaning and where they belong.

| Data | Snapshot? | Rationale / Storage Location |
|---|---|---|
| SKU and product name on order line | Yes | What was sold; stored in `order_items` |
| Applied selling price, currency, discount, and tax | Yes | Basis for reconciliation; stored in `order_items`/`orders` |
| Shipping address and recipient | Yes | Source address can change; stored in `orders` |
| Buyer name/email on documents | Per requirements | Keeps documents accurate; minimize personal data |
| Order status across transitions | Yes | Stored as events in `order_status_history` |
| Catalog price across changes | If catalog/price audit is required | Stored in `product_price_history` |
| Current product name | No need to snapshot as catalog replacement | Read from `products` for current views |
| Marketing descriptions unrelated to transaction | Usually no | Avoid unnecessary duplication |
| Full customer profile on every order | Not by default | Keep only fields required for the document |
| Recalculable dashboard aggregates | Depends on SLA | Can be materialized/cached, not necessarily a document snapshot |

### 11.1. Snapshots Are Immutable Once Finalized

After an order is confirmed, snapshot fields must not be updated to match changes in master data. If a mistake is discovered, use an audited adjustment workflow:

- Cancel or issue an adjustment document per business rules.
- Record actor, timestamp, and reason.
- Keep the original value if audit requires full traceability.
- Never silently overwrite historical prices or addresses.

### 11.2. Direct Snapshot vs. Version Reference?

Two approaches exist for preserving history:

**Direct snapshot:** Copy important values directly onto transaction rows. Easy to reconstruct and minimally coupled to other history tables.

**Version reference:** The transaction references an immutable saved version of data, such as `product_price_version_id`. Avoids duplicating many fields when multiple transactions share the same version, but requires the version table to be immutable and retained longer than any referencing transaction.

Both can be combined: keep a version reference to trace price provenance alongside essential snapshot fields on the document for standalone rendering.

## 12. Business Snapshots vs. Database Backups

Both concepts share the word "snapshot" yet serve entirely different purposes:

| Criterion | Business Snapshot | Backup / Storage Snapshot / PITR |
|---|---|---|
| Goal | Explain past business events and states | Recover the database after failure or data loss |
| Scope | One order, line item, address, status, or price version | Entire database, cluster, volume, or point in time |
| Access method | Query directly via SQL in the live system | Restore into a recovery environment or replay logs |
| Retention | Per document, audit, and business retention rules | Per backup/DR policy |
| Examples | Sold price, shipping address, status history | Base backups, WAL archives, PITR |

A point-in-time backup can restore an entire cluster, yet it is impractical for querying individual historical sale prices inside the live system. Conversely, `order_items` snapshots preserve sold prices for orders, yet offer zero protection against storage failure.

**Both are required when business and operational needs demand them:** business snapshots to explain transactions; backups/PITR to recover systems.

## 13. Retention, Security, and Privacy

Historical snapshots can contain personal data such as names, emails, addresses, and phone numbers. Each additional copy introduces another location to secure and govern.

A retention policy must specify:

1. Which documents or events must be retained.
2. Retention duration per legal, accounting, contractual, and organizational rules.
3. Who may read snapshots and for what purpose.
4. Which fields can be masked, pseudonymized, or purged once their purpose expires.
5. How backups, replicas, exports, and data warehouses handle expired data.
6. How to prevent deleted data from being reintroduced from old copies.

Never invent a universal legal retention period for all systems. Retention durations must reflect operating jurisdictions and data categories. Store only the fields necessary to substantiate transactions; avoid copying full profiles or unnecessary sensitive data.

### 13.1. Illustrative Retention Table

| Data Category | Retention Rule to Define |
|---|---|
| Orders and line items | Per document retention and reconciliation obligations |
| Status history | Per audit and dispute resolution timelines |
| Delivery details | Per proof-of-delivery needs; evaluate masking/purging thereafter |
| Current customer profile | Per account lifecycle and usage purpose |
| Catalog price history | Per pricing audit and analytical needs |
| Backups and WAL | Per backup policy, RPO/RTO, and recovery requirements |
| Application logs | Per security, investigation, and log retention policies |

This is a framework for establishing policy, not a mandatory schedule.

## 14. Group Practical Exercise

### Part A — Analyzing a Flat Table

Given table `order_export` with columns:

```text
order_id, line_no, placed_at,
customer_id, customer_name, customer_email,
shipping_address,
product_id, sku, product_name, current_price,
quantity, discount, tax_rate, line_total,
order_status, status_changed_at
```

Multiple rows share the same `order_id`; each row represents one product in an order.

**Tasks:**

1. Identify candidate keys for a row.
2. Identify attributes dependent on `order_id`, `customer_id`, `product_id`, and `(order_id, line_no)`.
3. Identify update, insert, and delete anomalies.
4. Decompose the table into appropriate entities and relationships.

### Part B — Identifying Required Snapshots

A customer places an order, and afterward:

- Updates their email and display name.
- Changes their default shipping address.
- The product is renamed and increases in price.
- The tax rate is adjusted for new transactions.
- The order transitions from `pending` to `paid`, `packing`, `shipped`, and `completed`.

**Tasks:**

1. Identify which data is read from current master tables.
2. Identify which data must be snapshotted onto the order or order items.
3. Identify which history must be stored in a separate event table.
4. Explain why simply joining current master tables cannot reconstruct past invoices.

### Part C — Designing Keys and Constraints

Propose:

- Primary keys for each table.
- Foreign keys connecting customer, address, order, product, status, and payment.
- Unique constraints or indexes for SKU, email, idempotency key, and default address.
- `CHECK` constraints for quantity, price, discount, and total amounts.
- `ON DELETE` behaviors suitable for historical data.

### Part D — Queries and Transactions

Write SQL to:

1. Create an order from a customer and address, capturing snapshots.
2. Add a line item with the product's price and name at order placement.
3. Record the initial status.
4. Transition status to `paid` and append history in the same transaction.
5. Display an old invoice independently of current product names/prices.
6. Retrieve the latest status at a given timestamp.

### Part E — Data Retention Policy

Write a brief policy covering order snapshots, status history, price history, backups/PITR, and personal data. State who may read them, what retention periods must be defined, and how expired data is handled.

## 15. Reference Solutions and Explanations

### 15.1. Functional Dependency Analysis

For a row identified by `(order_id, line_no)`, typical dependencies:

```text
order_id -> placed_at, customer_id, order_status
customer_id -> customer_name, customer_email
product_id -> current_sku, current_product_name, current_price
(order_id, line_no) -> product_id, quantity, sold_price, discount, tax
```

This describes current master data. `sold_price`, `product_name_snapshot`, and `sku_snapshot` are locked per transaction line and thus depend on the line key rather than the current price of `product_id`.

### 15.2. Proper Decomposition

| Table | Primary Key | Representative Attributes |
|---|---|---|
| `customers` | `customer_id` | `full_name`, `email`, `phone_number` |
| `customer_addresses` | `address_id` | `customer_id`, `recipient`, address fields |
| `products` | `product_id` | `sku`, `product_name`, `current_unit_price` |
| `orders` | `order_id` | `customer_id`, `status_code`, `placed_at`, header snapshots, totals |
| `order_items` | `(order_id, line_no)` | `product_id`, product snapshots, `quantity`, applied amounts |
| `order_statuses` | `status_code` | `display_name`, `is_terminal` |
| `order_status_history` | `history_id` | `order_id`, `status_code`, `changed_at`, `changed_by` |
| `payments` | `payment_id` | `order_id`, `provider`, `idempotency_key`, `amount`, `status` |

### 15.3. Snapshots to Preserve

| Snapshot | Where Stored | Why |
|---|---|---|
| Buyer name/email on document | `orders` | Customer profile may change |
| Recipient and shipping address | `orders` | Source address may be edited or deleted |
| SKU and product name when sold | `order_items` | Catalog may rename or discontinue items |
| Unit price and quantity | `order_items` | Current price is not the price sold |
| Tax rate, tax amount, discount | `order_items`/`orders` | Explains transaction math |
| Currency and pricing rule version | `orders` | Reconstructs applied rules |
| Status transitions | `order_status_history` | Explains timeline |
| Catalog price changes | `product_price_history` if needed | Analyzes price history outside individual orders |

There is no need to snapshot full marketing descriptions, current stock counts, or all profile fields if they carry no meaning for documents or audits.

### 15.4. Historical Invoice Query

```sql
SELECT
    o.order_id,
    o.placed_at,
    o.buyer_name_snapshot,
    o.shipping_line1_snapshot,
    oi.sku_snapshot,
    oi.product_name_snapshot,
    oi.quantity,
    oi.unit_price_snapshot,
    oi.line_total_snapshot,
    o.grand_total_snapshot,
    o.currency_code
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.order_id = 9001
ORDER BY oi.line_no;
```

The query reads locked snapshots, so output remains unchanged when current product names or prices are updated.

### 15.5. Deletion and Retention Policy

- Never physically delete products or customers referenced by orders if deletion would break historical links; prefer deactivating or hiding.
- Retain transaction snapshots and status history per organization-defined document/audit timelines.
- Restrict read access to personal snapshot fields.
- Upon retention expiration, mask, anonymize, or purge using an audited workflow that checks replicas/exports.
- Maintain separate backups/PITR for DB recovery; never substitute business snapshots for backups.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing entire orders in one flat table | Repeats customer, product, and status data | Decompose by entity and relationship |
| Storing only `product_id` in line items | Cannot reconstruct sold name/price after catalog changes | Store SKU, name, and price snapshots |
| Storing only `address_id` | Past order addresses mutate with profile edits | Snapshot shipping address |
| Keeping only current `status` | Loses order processing timeline | Add `order_status_history` table |
| Updating snapshots when master data changes | Corrupts historical documents | Keep snapshots immutable once locked |
| Using `ON DELETE CASCADE` on orders and items | Deleting master records wipes transaction history | Use `RESTRICT` or deactivate per retention |
| Copying entire customer profile onto every order | Duplicates personal data and increases risk | Snapshot only required fields |
| Treating backups as business history | Cannot easily query individual events in live DB | Store business events/snapshots separately |
| Treating snapshots as backups | Cannot recover from cluster failures | Maintain independent backups, WAL, and PITR |
| Writing status and events in separate transactions | Current status and history can diverge | Write in the same transaction |

## 17. Practice Evaluation Rubric

| Criterion | Required Evidence |
|---|---|
| Normalization analysis | Explains 1NF, 2NF, 3NF, and functional dependencies |
| Relational design | ERD, PK, FK, cardinality, and delete behavior |
| Integrity | Appropriate `UNIQUE`, `CHECK`, `NOT NULL`, and indexes |
| Historical snapshots | Identifies fields to keep, capture timing, and rationale |
| Transactions | Atomic order creation and history recording |
| Historical queries | Invoices unaffected by current master data |
| Retention and security | Defines scope, timelines to establish, and access controls |
| Backup distinction | Clearly contrasts business snapshots with backups/PITR |

## 18. Summary

- Normalizing master data and transaction relationships reduces update, insert, and delete anomalies.
- 1NF eliminates repeating groups; 2NF eliminates partial dependencies on composite keys; 3NF eliminates improper transitive dependencies.
- Customers, addresses, products, orders, order items, statuses, and payments should be separated by role.
- Snapshots on orders and line items preserve truth at transaction time: buyer, shipping address, SKU, product name, price, tax, discount, currency, and applied rules.
- Status history and price history require dedicated event/version tables when the business must explain changes over time.
- Transaction snapshots are immutable attributes of an event; never re-sync them to current master data.
- Backups/storage snapshots/PITR serve database recovery, not queryable business history.
- Snapshots may hold personal data; minimize stored fields, enforce access controls, and define retention.
- Record current status and status history within the same transaction to prevent divergence.

A solid design answers both **"what is the current information?"** and **"when the transaction occurred, what values did the parties see and apply?"** Normalization protects current data; snapshots and event history protect the ability to explain the past.
