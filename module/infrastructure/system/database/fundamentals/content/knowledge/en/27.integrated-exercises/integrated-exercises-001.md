# Requirement Analysis and Invariants of an Order Management System

> **Chapter:** Integrated Exercises  
> **Module:** DATABASE_FUNDAMENTALS

An order management system may appear to need only a few tables: customers, products, orders, and order items. However, when the system receives concurrent requests, processes payments through an external service, reserves inventory, and allows order cancellations, critical questions arise: can two customers buy the last unit of an item at the same time? Does a duplicate payment webhook confirm an order twice? Does cancelling an order twice release inventory twice? Will the total amount remain accurate if a product's price changes after the order is placed?

To answer these questions, the development team must translate business requirements into a data model, rules, and testable **invariants**. An invariant is a condition that must always hold true in every committed state of the system. Some invariants can be enforced with primary keys, foreign keys, unique constraints, and CHECK constraints; others require transactions, locks, conditional updates, or business logic; and some require periodic reconciliation checks.

This lesson uses a hypothetical online store to practice the complete workflow: defining scope, analyzing requirements, modeling entities, writing invariants, designing a relational schema, organizing transactions, handling concurrency, creating indexes, writing queries, and building tests. The goal is to learn how to reason from business requirements to the database rather than just writing isolated SQL statements.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between functional requirements, non-functional requirements, business rules, and data invariants.
2. Identify actors, use cases, entities, relationships, and the order lifecycle.
3. Write invariants as clear, verifiable conditions.
4. Choose enforcement mechanisms for invariants at the schema, transaction, application, or reconciliation level.
5. Design a relational schema for customers, products, inventory, orders, order items, and payments.
6. Store price snapshots at order placement time and calculate totals consistently.
7. Use transactions and conditional updates to reserve inventory when multiple orders are created concurrently.
8. Design idempotent operations for duplicate requests, order cancellations, and payment webhooks.
9. Choose indexes based on actual queries and read execution plans at a basic level.
10. Build a test suite covering functionality, constraints, concurrency, failures, and reconciliation.

## 1. Context and Problem Scope

### 1.1. Hypothetical System

A store sells courses and learning equipment. A customer can order multiple products in a single order. Each product has a selling price and a quantity in stock. When a customer places an order, the system reserves inventory to prevent overselling. An external payment service handles collecting funds. Warehouse staff only ship items after the order has been paid and confirmed.

To keep the lesson focused on database principles, we establish the following assumptions:

- The system uses a single warehouse.
- Each order uses only one currency.
- A product appears at most once as a line item in a given order; the quantity is recorded in that line item.
- Product price and name are captured as snapshots at the time the order is placed.
- An order is created in a pending payment status.
- Inventory is reserved when the order is successfully created.
- Payments are processed via an external service that may send duplicate notifications.
- Order cancellation is only permitted before the order transitions to the fulfilled status.
- This lesson does not cover taxes, shipping fees, partial refunds, multiple warehouses, or split shipments.

These assumptions are part of the model. If business requirements change—for example, supporting multiple warehouses or delivering an order in multiple shipments—the schema and invariants must be revisited.

### 1.2. Actors

| Actor | Goal | Primary Actions |
|---|---|---|
| Customer | Purchase products and track orders | Create order, view order, request cancellation |
| Order Service | Orchestrate business logic | Validate requests, create orders, reserve inventory |
| Payment Service | Collect funds and report results | Create payment intent, send webhooks |
| Warehouse Staff | Deliver products | Confirm shipment dispatch, complete fulfillment |
| Support Staff | Handle customer inquiries | Look up orders, assist with authorized cancellations |
| Administrator | Manage catalog and operations | Update products, audit stock, reconcile records |

A single super-privileged database account should not be used for all actors. Each service and role needs permissions scoped appropriately to its responsibilities.

### 1.3. In-Scope Use Cases

1. A customer submits a request to create an order with one or more products.
2. The system verifies the customer, confirms products are active, and validates quantities.
3. The system checks and reserves sufficient inventory for the entire order.
4. The system records the order and its line items within the same transaction.
5. The system initiates the payment flow.
6. The system receives the payment result and confirms the order.
7. Warehouse staff complete delivery.
8. The customer cancels the order before delivery; the system releases the reserved inventory.
9. Support staff look up order history and status.

### 1.4. Out of Scope

Features such as product search, complex promotions, regional taxes, returns, partial refunds, multi-warehouse order splitting, and general ledger accounting can be added later. Do not silently introduce these rules into the schema without explicit business requirements and decisions.

## 2. Requirements Analysis

### 2.1. Functional Requirements

| ID | Requirement | Observable Outcome |
|---|---|---|
| FR-01 | Customer creates an order with at least one product | Order and line items are persisted in the same transaction |
| FR-02 | Quantity per line item must be a positive integer | Invalid requests are rejected |
| FR-03 | Only active products can be sold | Discontinued products cannot be added to new orders |
| FR-04 | Cannot reserve more inventory than available to sell | Inventory never goes negative or gets over-reserved |
| FR-05 | Order price is the price at placement time | Subsequent catalog price changes do not alter historical orders |
| FR-06 | Customers can look up their own orders | Results belong strictly to the authenticated customer |
| FR-07 | Order is confirmed after successful payment | Status transitions only along permitted paths |
| FR-08 | Order can be cancelled before fulfillment | Reserved inventory is released exactly once |
| FR-09 | Duplicate webhooks do not cause duplicate effects | The same payment event is applied only once |
| FR-10 | System can reconcile orders, payments, and inventory | Queries and logs exist to support investigation |

### 2.2. Non-Functional Requirements

- **Integrity:** Keys and data rules must prevent invalid states.
- **Consistency:** An order must never be half-written; reserving stock and writing line items must succeed together.
- **Availability:** Payment service failures must not lose already recorded orders.
- **Performance:** Looking up orders by customer and time must have latency suitable for the expected load.
- **Security:** Customers may only view their own orders; sensitive payment details must not be stored arbitrarily.
- **Auditability:** It must be possible to trace who created, cancelled, or confirmed an order.
- **Recoverability:** Backups must be restorable and data must be reconcilable after incidents.
- **Scalability:** Increase concurrent requests without overselling inventory.

### 2.3. How Do Business Rules Differ from Invariants?

Business rules describe how the system must behave. Invariants are conditions that must always hold true in committed data states.

For example:

- Rule: A customer may cancel an order if it has not been shipped yet.
- Invariant: An order in the `FULFILLED` state cannot transition back to `CANCELLED`.
- Rule: The system reserves stock when creating an order.
- Invariant: `0 <= reserved_qty <= on_hand_qty` for every product.
- Rule: The price at order placement is preserved.
- Invariant: Prices in order line items do not change automatically when catalog prices change.

A single rule may require multiple invariants to protect it. Conversely, a single invariant may be relied upon by multiple use cases.

## 3. Modeling Entities and Relationships

### 3.1. Core Entities

| Entity | Role | Typical Attributes |
|---|---|---|
| Customer | Order owner | customer_id, email |
| Product | Product catalog | product_id, sku, name, price, currency, is_active |
| Inventory | Warehouse stock quantities | product_id, on_hand_qty, reserved_qty |
| Order | Customer order | order_id, customer_id, status, currency, created_at |
| OrderItem | Product and quantity in an order | order_id, product_id, quantity, unit_price |
| Payment | Payment processing attempt | payment_id, order_id, provider, status, amount |
| OutboxEvent | Event to be sent to external systems | event_id, aggregate_id, event_type, payload |

`OrderItem` is an associative entity between `Order` and `Product`. It additionally stores quantity, snapshot price at purchase time, and snapshot product name at purchase time.

### 3.2. Relationships

- One `Customer` has many `Order`s; each `Order` belongs to one `Customer`.
- One `Order` has one or more `OrderItem`s.
- One `Product` can appear in many `OrderItem`s.
- One `Product` has one `Inventory` record in the single-warehouse model.
- One `Order` can have many `Payment` attempts.
- One `Order` can emit many `OutboxEvent`s.

```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : appears_in
    PRODUCT ||--|| INVENTORY : has
    ORDER ||--o{ PAYMENT : attempts
    PAYMENT ||--o{ PAYMENT_WEBHOOK_EVENT : receives
    ORDER ||--o{ OUTBOX_EVENT : emits

    CUSTOMER {
        bigint customer_id PK
        text email UK
    }
    PRODUCT {
        bigint product_id PK
        text sku UK
        text product_name
        numeric unit_price
        char currency
        boolean is_active
    }
    INVENTORY {
        bigint product_id PK,FK
        integer on_hand_qty
        integer reserved_qty
    }
    ORDER {
        bigint order_id PK
        bigint customer_id FK
        text status
        char currency
        text idempotency_key
    }
    ORDER_ITEM {
        bigint order_id PK,FK
        bigint product_id PK,FK
        integer quantity
        numeric unit_price
    }
    PAYMENT {
        bigint payment_id PK
        bigint order_id FK
        text provider
        text status
        numeric amount
    }
    PAYMENT_WEBHOOK_EVENT {
        text provider PK
        text provider_event_id PK
        bigint payment_id FK
        text event_type
    }
    OUTBOX_EVENT {
        bigint event_id PK
        bigint aggregate_id
        text event_type
    }
```

The diagram illustrates logical relationships. Certain conditions, such as "an order must have at least one line item," cannot be guaranteed solely by relationship lines in an ERD or a simple `CHECK` constraint; they require proper transaction design and validation at the appropriate level.

### 3.3. Order Lifecycle

In the basic model:

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> CONFIRMED: payment captured
    PENDING_PAYMENT --> CANCELLED: cancel or payment failed
    CONFIRMED --> FULFILLED: shipment completed
    CONFIRMED --> CANCELLED: approved cancellation before shipment
    CANCELLED --> [*]
    FULFILLED --> [*]
```

Payment status has its own separate lifecycle. For example, a payment can be `PENDING`, `AUTHORIZED`, `CAPTURED`, `FAILED`, or `REFUNDED`. Do not merge all payment states into the order status column because a single order can have multiple payment attempts.

## 4. Writing Invariants Before Writing the Schema

Invariants should be written as verifiable statements. Avoid vague statements like "the order must be valid" or "inventory must be correct."

### 4.1. Invariant List

| ID | Invariant | Invalid Example to Prevent |
|---|---|---|
| INV-01 | Every order references an existing customer | Order pointing to a non-existent customer |
| INV-02 | Every committed order has at least one line item | Empty order |
| INV-03 | Order item quantity is an integer greater than 0 | Quantity equal to 0 or negative |
| INV-04 | Snapshot price at purchase time is non-negative and unchanged by catalog price | Historical price altered to match catalog |
| INV-05 | Order total equals the sum of line totals per rounding rules | Order total differs from item sum |
| INV-06 | Reserved inventory is non-negative and does not exceed on-hand quantity | Reserved greater than on-hand |
| INV-07 | Never sell more than available inventory | Two orders both taking the last unit |
| INV-08 | Each customer and idempotency key creates at most one order for the same request | Retries creating duplicate orders |
| INV-09 | Order is confirmed only after payment is verified as successful | Fake webhook or wrong amount confirming order |
| INV-10 | A payment provider reference is recorded at most once | Duplicate webhook creating duplicate payments |
| INV-11 | Order cancellation releases reserved inventory at most once | Repeated cancellation making reserved negative |
| INV-12 | Fulfilled orders cannot revert to pending or cancelled | Backward status history |
| INV-13 | Currencies of line items, order, and payment must be compatible | Adding USD with VND |
| INV-14 | Committed orders retain a history of critical actions | Unable to investigate who cancelled an order |

### 4.2. Translating Invariants into Protection Mechanisms

Not every invariant can be placed inside a single `CHECK` constraint.

| Invariant | Preferred Mechanism | Reason |
|---|---|---|
| Valid order/customer key | `FOREIGN KEY` | Referential check directly in DBMS |
| Positive quantity | `CHECK` | Condition on a single row |
| Unique SKU/email | `UNIQUE` | DBMS handles contention accurately |
| Reserved within bounds | `CHECK` | Condition on the same inventory row |
| Order has at least one item | Transaction/service or deferred constraint trigger | Must check row existence in another table at commit |
| Total equals sum of lines | Computed in transaction and reconciled | Aggregate condition across multiple rows |
| No over-reserve | Conditional `UPDATE` in transaction | Requires synchronization under concurrent requests |
| Request does not create duplicate order | `UNIQUE` idempotency key | Protects even when concurrent requests arrive simultaneously |
| Status follows only valid transitions | Conditional `UPDATE` or transition table | Must validate both prior and target state |
| Webhook not applied twice | `UNIQUE` event/provider reference and idempotent handling | Provider may retry |
| Actor and history | Audit/outbox and append-only privileges | Requires context and audit trail |

Principle: use database constraints for data conditions expressible inside the DBMS; use transactions and conditional updates for multi-step rules; use reconciliation for aggregate invariants or cross-system checks.

## 5. Designing the Relational Schema

The examples below use PostgreSQL. This is an intentionally simplified educational schema; real production systems need shipping addresses, taxes, fees, refunds, multiple warehouses, and retention policies if required by the business.

### 5.1. Customers and Products Tables

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    currency CHAR(3) NOT NULL
        CHECK (currency ~ '^[A-Z]{3}$'),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (product_id, currency)
);
```

`NUMERIC` is appropriate for monetary prices because it represents exact decimals according to precision and scale. Do not use `FLOAT` for financial calculations requiring decimal precision.

### 5.2. Inventory Table

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY
        REFERENCES products(product_id) ON DELETE RESTRICT,
    on_hand_qty INTEGER NOT NULL CHECK (on_hand_qty >= 0),
    reserved_qty INTEGER NOT NULL DEFAULT 0
        CHECK (reserved_qty >= 0),
    CHECK (reserved_qty <= on_hand_qty)
);
```

The sellable quantity is:

```text
available_qty = on_hand_qty - reserved_qty
```

`CHECK` enforces the condition within the same row. It does not by itself resolve race conditions if the application reads available quantity and then updates it in a separate statement. The transaction section handles that.

### 5.3. Orders Table

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    status TEXT NOT NULL
        CHECK (status IN (
            'PENDING_PAYMENT',
            'CONFIRMED',
            'CANCELLED',
            'FULFILLED'
        )),
    currency CHAR(3) NOT NULL
        CHECK (currency ~ '^[A-Z]{3}$'),
    idempotency_key TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (customer_id, idempotency_key),
    UNIQUE (order_id, currency)
);
```

The unique constraint on customer and idempotency key helps identify retry requests. The application should store or compute a request fingerprint to detect cases where the same key is sent with a different payload; it must not return the old order for a request with different content without checking.

### 5.4. Order Items Table

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    product_name_at_order TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(14, 2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED,
    PRIMARY KEY (order_id, product_id),
    FOREIGN KEY (order_id, currency)
        REFERENCES orders(order_id, currency) ON DELETE RESTRICT,
    FOREIGN KEY (product_id, currency)
        REFERENCES products(product_id, currency) ON DELETE RESTRICT
);
```

The two composite foreign keys guarantee that the line item's currency matches both the order and the product. The `(product_id, currency)` pair has a `UNIQUE` constraint on `products` to serve as the target of the composite foreign key; `product_id` remains the primary key. `product_name_at_order` and `unit_price` are historical snapshots; if the catalog name or price changes later, existing order lines retain what was sold.

The `(order_id, product_id)` primary key reflects the assumption that a product appears only once per order. If the business allows multiple lines for the same product with different prices or promotions, a dedicated `order_item_id` and corresponding aggregation rules are required.

### 5.5. Payments Table

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    provider TEXT NOT NULL,
    provider_reference TEXT,
    idempotency_key TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN (
            'PENDING',
            'AUTHORIZED',
            'CAPTURED',
            'FAILED',
            'REFUNDED'
        )),
    amount NUMERIC(14, 2) NOT NULL CHECK (amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id, currency)
        REFERENCES orders(order_id, currency) ON DELETE RESTRICT,
    UNIQUE (provider, provider_reference),
    UNIQUE (provider, idempotency_key)
);
```

Do not store full card numbers, CVVs, or sensitive payment credentials in this table. Typically, only the reference returned by the payment provider, amount, currency, and status needed for reconciliation are stored.

`UNIQUE(provider, provider_reference)` prevents a single provider payment reference from being attached to multiple rows. If `provider_reference` is still `NULL` before the provider responds, PostgreSQL allows multiple `NULL` values under a standard unique constraint; once populated, the reference must be unique.

### 5.6. Payment Webhook Events Table

Each verified webhook must be uniquely identified by provider and event ID. A dedicated table handles retries without applying the same event multiple times:

```sql
CREATE TABLE payment_webhook_events (
    provider TEXT NOT NULL,
    provider_event_id TEXT NOT NULL,
    payment_id BIGINT NOT NULL
        REFERENCES payments(payment_id) ON DELETE RESTRICT,
    event_type TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMPTZ,
    PRIMARY KEY (provider, provider_event_id)
);
```

Only insert an event into this processing table after verifying the signature and mapping it to a valid payment. Unverified events should be logged to a security log or separate rejection pipeline, never treated as trusted payment events.

### 5.7. Outbox Table for Integration

```sql
CREATE TABLE outbox_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);
```

The outbox records events that must be sent to other services in the same transaction as the order. A worker reads unpublished events and sends them after commit. This mechanism prevents a state where the DB transaction commits but publishing the message fails before being recorded. The worker still needs retries and idempotency because publishing can succeed while updating `published_at` fails.

### 5.8. Why Not Store Everything in One Table?

Combining customers, orders, products, line items, payments, and inventory into a single wide table duplicates customer/product information, makes updates prone to inconsistency, and makes relationships hard to protect. Separating tables by entity enables clear normalization, keys, and constraints.

Snapshots such as product name and price at purchase time are kept intentionally because they describe a historical event, not an accidental copy of the current catalog.

## 6. Calculating Totals and Preserving Price Snapshots

### 6.1. Order Total Calculated from Line Items

With the schema above, the order total is the sum of `line_total`:

```sql
SELECT
    order_id,
    SUM(line_total) AS order_total,
    MIN(currency) AS currency
FROM order_items
WHERE order_id = $1
GROUP BY order_id;
```

Do not use the current price in `products` to recalculate old orders. If the catalog price changes from `100.00` to `120.00`, an order created at `100.00` must still display `100.00` from the snapshot.

### 6.2. If Order Total Must Be Stored

Some systems additionally store `orders.total_amount` for fast queries or to persist a locked total. When doing so, the total must be computed and written within the same transaction as the order items. Never allow clients to submit a total amount for the database to trust blindly.

If you choose to store the total, add the column before running reconciliation queries:

```sql
ALTER TABLE orders
ADD COLUMN total_amount NUMERIC(14, 2) NOT NULL DEFAULT 0
    CHECK (total_amount >= 0);
```

After inserting all `order_items`, update the total from the line items in that exact transaction:

```sql
UPDATE orders
SET total_amount = (
    SELECT COALESCE(SUM(line_total), 0)
    FROM order_items
    WHERE order_id = $1
)
WHERE order_id = $1;
```

Reconciliation is required:

```sql
SELECT
    o.order_id,
    o.total_amount,
    COALESCE(SUM(oi.line_total), 0) AS calculated_total
FROM orders o
LEFT JOIN order_items oi ON oi.order_id = o.order_id
GROUP BY o.order_id, o.total_amount
HAVING o.total_amount <> COALESCE(SUM(oi.line_total), 0);
```

This reconciliation query is only applicable when choosing the option to store `total_amount` and applying the `ALTER TABLE` and update logic above. If storing the total is unnecessary, omit this reconciliation query and compute the total from `order_items` on read.

### 6.3. Rounding and Currencies

Rounding rules must be defined at the business level. For instance, rounding per line and then summing may differ from summing exact numbers and rounding at the end. Across different currencies, the number of decimal places can vary. This lesson assumes a single currency and two-decimal precision for simplicity; real systems require explicit currency metadata and rounding rules.

## 7. Order Creation and Inventory Reservation Transactions

### 7.1. Why Must They Share the Same Transaction?

When creating an order, the system must perform multiple related changes:

1. Create the order.
2. Reserve inventory.
3. Create order items with price snapshots.
4. Write an outbox event to initiate payment.
5. Commit everything as a single unit.

If inventory reservation succeeds but inserting the order fails, reserved stock becomes stuck. If order creation succeeds but reserving stock fails, the customer holds an order without allocated stock. Transactions ensure all changes commit together or roll back together.

### 7.2. Atomic Conditional Inventory Update

Avoid doing this pattern:

1. `SELECT available_qty`.
2. Application sees `1` remaining.
3. Two requests both read `1`.
4. Both `UPDATE reserved` by `1`.

This pattern suffers from a race condition. Instead, use a single conditional `UPDATE`:

```sql
UPDATE inventory
SET reserved_qty = reserved_qty + $2
WHERE product_id = $1
  AND $2 > 0
  AND on_hand_qty - reserved_qty >= $2
RETURNING product_id, on_hand_qty, reserved_qty;
```

The DBMS locks the target row and evaluates the condition during execution. If no row is returned, either the product does not exist or available stock is insufficient; the application must handle this as a business failure and roll back the entire order.

### 7.3. Multi-Product Order Creation Sequence

An application-layer transaction can execute:

1. Authenticate `customer` from the logged-in identity.
2. Check the idempotency key and request fingerprint.
3. Create the order in `PENDING_PAYMENT` status.
4. Sort product IDs in ascending order to reduce deadlock likelihood.
5. For each product in sorted ID order, read the current name/price using `SELECT ... FOR SHARE` and verify the product is active; locking the product row keeps the price stable within the transaction.
6. Reserve stock via a conditional `UPDATE`.
7. Insert the order item with snapshot price and name.
8. Insert an outbox event requesting payment initiation.
9. Commit.

If any line item lacks stock or a product is no longer active, roll back the entire transaction. Never leave an order with only a subset of items reserved unless the business explicitly supports backorders or partial fulfillment.

### 7.4. Pseudo-code Example

```text
BEGIN;

INSERT INTO orders (
    customer_id, status, currency, idempotency_key, request_fingerprint
)
VALUES (
    authenticated_customer_id,
    'PENDING_PAYMENT',
    'VND',
    request_idempotency_key,
    server_calculated_request_fingerprint
)
RETURNING order_id;

FOR EACH requested line, ordered by product_id:
    Read active product name and price using SELECT ... FOR SHARE.
    If product is not active: ROLLBACK.

    Reserve requested quantity with conditional UPDATE.
    If no inventory row is returned: ROLLBACK.

    INSERT order_items with snapshot name, price and currency.

INSERT outbox_events for payment initiation.

COMMIT;
```

This is pseudo-code describing the sequence, not a verbatim runnable SQL procedure. In production code, use parameterized queries, handle unique violations/idempotency, and ensure rollback on every error branch.

### 7.5. Idempotency on Client Retries

Clients may resend requests due to timeouts even when the server already committed successfully. `UNIQUE (customer_id, idempotency_key)` prevents creating a second order.

Workflow:

- If the key does not exist yet, create the order and store the payload fingerprint per design.
- If the key already exists and the fingerprint matches, return the result of the original order.
- If the key already exists but the payload differs, return a conflict error.
- Never create a new order simply because the client missed the first response.

The unique constraint acts as the final safeguard when two requests with the same key arrive concurrently. The application must handle the conflict by reading back the already created order.

## 8. Handling Payments and External Events Outside the Database

### 8.1. Do Not Hold Transactions Open While Calling the Payment Provider

Calling a payment API can take seconds or time out. Never keep a DB transaction open, holding locks and connections while waiting on network I/O.

Appropriate flow:

1. Transaction creates the order, reserves inventory, and writes an outbox event.
2. Commit.
3. Worker reads the outbox and calls the payment provider.
4. Worker saves the payment reference/status using an idempotency key.
5. Webhooks are verified and processed in a separate transaction.
6. Once payment is captured for the correct amount/currency, transition the order to `CONFIRMED`.

### 8.2. Webhooks Can Arrive Duplicated or Out of Order

Providers may retry webhooks when they do not receive an acknowledgment. The same event may arrive multiple times, or an older event may arrive after a newer one.

The design requires:

- Verify webhook signatures according to provider documentation.
- Store the provider event ID with a unique constraint.
- Only apply valid state transitions.
- Verify payment reference, order, amount, and currency.
- Mark the event as processed in the same transaction as internal state changes.
- Maintain a reconciliation process in case events arrive out of order or go missing.

Within the transaction processing a verified webhook, attempt to insert the event via `INSERT ... ON CONFLICT DO NOTHING RETURNING`. If no row is returned, the event ID was already processed and the handler can acknowledge the duplicate without reapplying business effects. If a new row is inserted, continue verifying payment, amount, currency, and status; update the payment, order, and `processed_at` in that same transaction. If processing fails, roll back so the event is not marked completed when business changes have not committed.

Never trust a webhook solely because a request reached the endpoint. Never confirm an order based solely on a client-supplied `order_id`.

### 8.3. Protecting Payment Invariants

Before confirming an order, verify:

- The payment belongs to the right order.
- The payment is in a successfully captured state per the provider.
- The amount equals the order total according to currency rules.
- The currency matches.
- The event/provider reference has not been applied previously.
- The order is still in a state that allows confirmation.

If payment capture succeeds after the order was already cancelled, this situation requires an explicit handling/refund workflow rather than automatically reverting a cancelled order to a normal order.

## 9. Safe State Transitions and Order Cancellation

### 9.1. Conditional State Transitions

Do not allow clients to submit arbitrary `status` values directly. The application should request transitioning from a specific state to a target state, and the DB updates only if the current state permits it.

Example of confirming an order after verifying payment:

```sql
UPDATE orders
SET status = 'CONFIRMED',
    updated_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE order_id = $1
  AND status = 'PENDING_PAYMENT'
RETURNING order_id;
```

If no row is returned, the order does not exist or has already transitioned. The application must read the current status and handle it per policy rather than blindly overwriting.

### 9.2. Cancelling an Order and Releasing Stock Exactly Once

Cancelling an order must update its status and release the reserved quantity within the same transaction:

```sql
BEGIN;

WITH cancelled AS (
    UPDATE orders
    SET status = 'CANCELLED',
        updated_at = CURRENT_TIMESTAMP,
        version = version + 1
    WHERE order_id = $1
      AND status IN ('PENDING_PAYMENT', 'CONFIRMED')
    RETURNING order_id
)
UPDATE inventory i
SET reserved_qty = i.reserved_qty - oi.quantity
FROM order_items oi
JOIN cancelled c ON c.order_id = oi.order_id
WHERE i.product_id = oi.product_id;

COMMIT;
```

The `cancelled` CTE returns `order_id` only if the status actually transitioned to `CANCELLED`; therefore, the `UPDATE inventory` statement only runs for orders that just changed status. If no row is returned, the inventory update affects zero rows. If part of the operation fails, roll back the entire transaction.

The status condition prevents two concurrent cancellation requests from both releasing inventory: only one request succeeds in transitioning the status. Subsequent duplicate requests see the order is already `CANCELLED` and leave inventory untouched.

### 9.3. Completing Fulfillment

When the warehouse confirms delivery completion, a transaction can:

1. Conditionally transition the order from `CONFIRMED` to `FULFILLED` and increment `version`.
2. Decrement `on_hand_qty` and `reserved_qty` for each order item.
3. Write an audit/outbox event.
4. Commit.

Constraints on inventory rows ensure quantities remain non-negative. If updating any product fails, roll back the entire fulfillment step. For multiple warehouses or partial deliveries, separate shipment and reservation models are needed.

## 10. Concurrent Access and Race Conditions

### 10.1. Two Customers Buying the Last Unit

Suppose `on_hand_qty = 5`, `reserved_qty = 4`; only one unit is available. Two requests simultaneously attempt to reserve one unit.

With the conditional `UPDATE`, one transaction updates `reserved` from 4 to 5. After waiting on the lock, the second transaction evaluates `on_hand_qty - reserved_qty >= 1` against the new state and updates zero rows.

The invariant `reserved_qty <= on_hand_qty` is protected by both the update condition and the `CHECK` constraint.

### 10.2. Deadlocks on Multi-Product Orders

Two transactions can lock products in opposite orders:

- Transaction A locks product 10 and then waits for product 20.
- Transaction B locks product 20 and then waits for product 10.

Sorting product IDs and acquiring locks in the same order reduces the likelihood of deadlocks. Deadlocks can still occur due to other workflows; the application must retry the entire transaction when the DBMS selects it as a deadlock victim, using a retry limit and backoff.

### 10.3. Optimistic Concurrency for Data Edits

For edits to unpaid orders, `version` or `updated_at` can serve as a concurrency token:

```sql
UPDATE orders
SET updated_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE order_id = $1
  AND status = 'PENDING_PAYMENT'
  AND version = $2
RETURNING order_id, version;
```

The `orders` schema in Section 5 already includes the `version` column. If no row is returned, the data has changed or the status no longer allows edits; the application requires reloading and handling the conflict.

### 10.4. Do Not Use Cache as the Source of Truth for Inventory

Caching can help display approximate stock counts, but stock reservation decisions must rely on atomic database operations or a properly synchronized inventory system. Stale caches cannot guarantee against overselling.

## 11. Workload-Driven Indexes and Queries

Indexes should derive from the queries the system frequently executes. Every index increases storage usage and write overhead, so do not create indexes arbitrarily on every column.

### 11.1. Suggested Indexes

```sql
CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at DESC);

CREATE INDEX idx_orders_pending_created
    ON orders (created_at)
    WHERE status = 'PENDING_PAYMENT';

CREATE INDEX idx_order_items_product
    ON order_items (product_id);

CREATE INDEX idx_payments_order_created
    ON payments (order_id, created_at DESC);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events (created_at)
    WHERE published_at IS NULL;
```

Primary keys and unique constraints already create corresponding indexes in PostgreSQL; avoid creating duplicate indexes on the same columns simply because those columns seem important.

### 11.2. Querying Customer Order History

```sql
SELECT
    order_id,
    status,
    currency,
    created_at
FROM orders
WHERE customer_id = $1
ORDER BY created_at DESC
LIMIT 20;
```

The `(customer_id, created_at DESC)` index supports filtering by customer and then sorting by timestamp.

### 11.3. Viewing Order Details

```sql
SELECT
    o.order_id,
    o.status,
    o.currency,
    oi.product_id,
    oi.product_name_at_order,
    oi.quantity,
    oi.unit_price,
    oi.line_total
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.order_id = $1
  AND o.customer_id = $2
ORDER BY oi.product_id;
```

The `customer_id` filter must come from the server-verified authenticated identity. Never blindly trust a client-supplied customer ID, to prevent unauthorized access to another customer's orders.

### 11.4. Finding Long-Pending Orders

```sql
SELECT order_id, customer_id, created_at
FROM orders
WHERE status = 'PENDING_PAYMENT'
  AND created_at < CURRENT_TIMESTAMP - INTERVAL '15 minutes'
ORDER BY created_at;
```

This can serve as input for a timeout-checking job. Before auto-cancelling, the job must verify the payment state to avoid cancelling an order already captured by the provider whose webhook arrived late.

### 11.5. Reading Query Plans

Use `EXPLAIN` to inspect how the DBMS intends to execute a query; use `EXPLAIN ANALYZE` only when running the query against appropriate data and environments is acceptable. Inspect estimated row counts, scan types, join strategies, sorts, and timings. Indexes are not guaranteed to always be used; the optimizer selects a plan based on statistics and estimated costs.

## 12. Normalization, Snapshots, and Derived Data

### 12.1. Normalizing Reference Data

Customer information is stored once in `customers`; current product information is stored in `products`; the relationship between orders and products resides in `order_items`. This minimizes duplicate updates and simplifies data constraints.

### 12.2. Snapshots Are Intentional Business Design

Product names and prices in order items are snapshots, not denormalization mistakes. They answer the question: "Which item did the customer buy, under what name, and at what price when placing the order?"

If only `product_id` were stored and joined to current prices, invoice history could shift whenever the catalog updates. Snapshots must be protected against arbitrary modification once an order is confirmed.

### 12.3. Order Totals as Derived Data

Order totals can be computed via `SUM(line_total)`. If a stored total is added for read optimization, there must be a single canonical computation source, updated within the transaction and verified by a reconciliation job. Never let two places update it independently.

## 13. Security, Permissions, and Auditing

### 13.1. Role-Based Privileges

| Role | Business Permissions | Restrictions |
|---|---|---|
| Order service | Create orders, line items, reserve stock | No role or schema administration |
| Payment worker | Read outbox, record payment events/status per API | Cannot read unnecessary data |
| Warehouse service | Read confirmed orders, complete fulfillment | Cannot alter locked prices |
| Customer API | Read orders belonging to authenticated customer | Cannot access other customers' orders |
| Migration role | Modify schema through controlled process | Not used at runtime |
| Auditor | Read history within scope | Cannot modify or delete audit records |

### 13.2. Audit Events

Actions such as order creation, cancellation, payment confirmation, inventory adjustments, and fulfillment completion should emit audit events capturing actor, action, entity, timestamp, request ID, and reason where applicable.

Audits of critical database changes should be written in the same transaction when event and data atomicity is required. Events sent to external logging systems can be dispatched via the outbox. Normal runtime roles should not have `UPDATE`/`DELETE` permissions on audit records.

### 13.3. Payment Data and Personal Information

Store only the information necessary for business operations and reconciliation. Never store CVVs, payment passwords, secret tokens, or full card numbers in order tables. Use provider-issued payment references and protect credentials via a secret manager.

## 14. Testing Invariants and Failure Scenarios

### 14.1. Functional Test Suite

| Test | Input | Expected Outcome |
|---|---|---|
| Create valid order | Existing customer, active product, sufficient stock | Order and items commit |
| Empty order | No line items | Rejected |
| Quantity equals 0 | A line item with quantity 0 | Rejected by CHECK/service |
| Non-existent product | Invalid Product ID | Rejected by FK or business check |
| Out of stock | Requested quantity exceeds available | Transaction rolls back |
| Price change | Catalog price changes after order placement | Snapshot price remains unchanged |
| Request retry | Same customer/key/payload | Returns the same order |
| Idempotency conflict | Same key, different payload | Returns conflict |
| Wrong payment amount | Webhook amount differs from order total | Order is not confirmed |
| Duplicate webhook | Same provider event ID twice | Applied only once |
| Duplicate cancellation | Cancel the same order multiple times | Reserved decrements only once |
| Cancel fulfilled order | Order in FULFILLED state | Rejected |
| Cross-customer access | Customer A requests Customer B's order | Returns no data |

### 14.2. Concurrency Testing

Create a scenario with one available unit in inventory and send two concurrent transactions each reserving one unit. The valid outcome is one transaction succeeding and one failing; `reserved_qty` must never exceed `on_hand_qty`.

Additional tests:

- Two requests with the same idempotency key.
- Two multi-product orders with different input line orders.
- Cancellation and fulfillment happening concurrently.
- Capture webhook arriving simultaneously with a cancellation request.
- Retrying after a deadlock or serialization failure.

### 14.3. Fault Injection Testing

Simulate failures at specific points:

- After creating the order but before reserving inventory.
- After reserving one product when the next product is out of stock.
- After commit but before the client receives the response.
- After publishing an event but before marking the outbox event as published.
- Valid webhook arriving repeatedly.
- DB connection dropping mid-processing.

Verify transaction rollbacks, idempotency, retries, and reconcilability. Never assume a network error means the transaction did not commit.

## 15. Post-Deployment Reconciliation and Monitoring

### 15.1. Inventory Reconciliation

From `inventory`, calculate available stock:

```sql
SELECT
    product_id,
    on_hand_qty,
    reserved_qty,
    on_hand_qty - reserved_qty AS available_qty
FROM inventory
ORDER BY product_id;
```

Reserved counts should be reconciled against order items still in a stock-reserving status. If discrepancies arise, do not fix the numbers with an ad-hoc `UPDATE`; investigate the root cause via reservation history, cancellations, deliveries, and failure events.

### 15.2. Finding Orders Missing Line Items

If the system ever commits an empty order, invariant INV-02 is violated:

```sql
SELECT o.order_id
FROM orders o
LEFT JOIN order_items oi ON oi.order_id = o.order_id
GROUP BY o.order_id
HAVING COUNT(oi.product_id) = 0;
```

This query is a reconciliation check; it does not replace preventing empty orders inside the order creation transaction.

### 15.3. Operational Monitoring

Monitor:

- Successful/failed order creation counts.
- Out-of-stock rates and reservation failures.
- Number of payments pending too long.
- Duplicate webhooks, invalid signatures, and amount mismatches.
- Outbox backlog and publish latency.
- Deadlocks, lock waits, and transaction timeouts.
- p95/p99 query latency.
- Idempotency conflict counts.
- Inventory/order/payment discrepancies during reconciliation.

Metrics should include appropriate labels while avoiding high-cardinality labels containing emails, addresses, or personal data.

## 16. Integrated Practice Scenario

### 16.1. Problem Statement

The warehouse has 5 units of product `P-100`. 4 units are already reserved for unfulfilled orders. Two customers, A and B, place orders for one unit each almost simultaneously. Meanwhile, the catalog price increases from `100,000` to `120,000` VND. One customer retries the request due to a timeout. Afterward, the payment provider sends the same capture webhook twice. Customer A requests to cancel the order twice before shipment.

Analyze the requirements, define the invariants, propose the transaction, and describe the expected outcomes.

### 16.2. Questions to Resolve

1. How many available units exist before the two requests?
2. Can both A and B succeed in placing their orders?
3. Which price is saved in the order if the request is accepted before/after the catalog price change?
4. Does a retry request from the same customer create a second order?
5. Does a duplicate capture webhook confirm the order twice?
6. Does cancelling A's order twice release two units of inventory?
7. What queries or metrics help detect discrepancies?

### 16.3. Expected Outcomes

- Initially, `available = 5 - 4 = 1`.
- Only one of the two requests can successfully reserve the final unit; the other is rejected or prompted to retry per policy.
- The price is captured when the transaction reads/locks the product price per the defined rules; subsequent catalog price changes do not modify snapshots on already created orders.
- The same idempotency key with the same payload returns the same order.
- Webhooks are deduplicated via provider event ID/reference; the status transitions validly only once.
- Only the first cancellation transitions the status and releases the reservation; the second does not alter inventory.
- Reconcile inventory against orders holding active reservations and inspect audit/outbox logs.

### 16.4. Grading Rubric

| Criterion | Points |
|---|---|
| Correctly identify actors, requirements, and assumptions | 10 |
| Write clear, verifiable invariants | 20 |
| Sound entity and relationship model | 15 |
| Correct choice of constraints and data types | 15 |
| Correct reservation transaction and idempotency | 20 |
| Analysis of concurrency, webhooks, and cancellation | 10 |
| Proposed tests, indexes, and reconciliation | 10 |
| **Total** | **100** |

## 17. Self-Check Exercises

**Question 1.** Distinguish between functional requirements, non-functional requirements, business rules, and invariants.

**Question 2.** Why is it necessary to explicitly document the single-warehouse and single-currency assumptions in the model?

**Question 3.** Identify the core entities and relationships among `Order`, `OrderItem`, `Product`, and `Inventory`.

**Question 4.** Write one invariant enforceable via `CHECK` and one invariant requiring a transaction.

**Question 5.** Why can `CHECK` not simply ensure every order has at least one order item?

**Question 6.** Why should `OrderItem` store snapshots of the product name and price?

**Question 7.** Why use `NUMERIC` for prices instead of `FLOAT`?

**Question 8.** What problem does `UNIQUE (customer_id, idempotency_key)` solve? What else must be checked?

**Question 9.** Why shouldn't you `SELECT` available quantity and then `UPDATE` reserved in two separate steps?

**Question 10.** Which invariant does the conditional inventory `UPDATE` protect?

**Question 11.** Why should product IDs be locked in a consistent order when creating multi-product orders?

**Question 12.** Why shouldn't you call a payment provider while a DB transaction is open?

**Question 13.** What problem does the outbox pattern solve? Why does it still require idempotency?

**Question 14.** Why must webhooks verify signatures, check amount/currency, and deduplicate event IDs?

**Question 15.** How do you cancel an order twice without releasing inventory twice?

**Question 16.** Why should payment status be separated from order status?

**Question 17.** Which index would you choose to support querying a customer's order history chronologically?

**Question 18.** Are matching row counts sufficient to prove data is correct after a migration?

**Question 19.** List at least five concurrency or fault-injection scenarios that should be tested.

**Question 20.** With stock 5 and reserved 4, if two customers simultaneously request to reserve one unit, what must the correct outcome be? Explain.

### Suggested Answers

1. Functional requirements describe actions; non-functional requirements describe qualities/constraints; business rules describe processing behavior; invariants are conditions that always hold in committed states.
2. Because they constrain cardinality, currency, and reservation logic; if they change, multi-warehouse models or currency conversion rules must be added.
3. An `Order` has many `OrderItem`s; each `OrderItem` references a `Product`; a `Product` has an `Inventory` record in the single-warehouse model.
4. `CHECK`: `quantity > 0` or `reserved_qty <= on_hand_qty`. Transaction: reserving sufficient stock and creating all order items alongside the order.
5. `CHECK` only evaluates expressions on the current row; it cannot query another table to count child rows at commit time.
6. So order history retains the exact name and price at purchase time even when the catalog changes.
7. `NUMERIC` stores exact decimals by precision/scale; `FLOAT` uses approximate binary floating-point numbers that can cause monetary rounding errors.
8. Prevents creating multiple orders for the same retry request; must also compare request fingerprints so the same key with a different payload triggers a conflict.
9. Two transactions could both read the same available quantity and both over-reserve; an atomic conditional `UPDATE` or proper locking is required.
10. Prevents `reserved` from exceeding `available` at update time; `CHECK` additionally ensures `reserved` never exceeds `on_hand`.
11. To reduce the risk of two transactions locking the same set of rows in reverse order and deadlocking.
12. Because network calls can be slow or time out, holding connections/locks open, and provider side effects cannot be rolled back with a DB transaction.
13. The outbox records the intent to publish within the data transaction; workers retry post-commit. Publishing may succeed while marking the row as published fails, so events can be redelivered.
14. To confirm a legitimate sender, verify amount/currency belong to the right order, and prevent retried events from applying effects multiple times.
15. Only release stock if the conditional status `UPDATE` from an eligible state to `CANCELLED` returns a row; subsequent runs fail the condition and deduct nothing further.
16. An order can have multiple payment attempts, authorizations, captures, failures, or refunds; the two lifecycles are related but distinct.
17. `(customer_id, created_at DESC)` on `orders`.
18. No. Checksums, constraint/relationship checks, business invariants, sequences, queries, and performance must also be verified.
19. Two requests buying the last unit, duplicate idempotency keys, multi-product deadlocks, concurrent cancellation and delivery, duplicate webhooks, post-commit failure before response, and outbox publish followed by update failure.
20. Only one request succeeds in reserving the last unit; the other fails because the availability condition is no longer met. `reserved_qty` never exceeds `on_hand_qty`.

## Key Takeaways

- Start from actors, requirements, assumptions, and business lifecycles before designing tables.
- Write invariants as concrete conditions; classify which belong in PK/FK/UNIQUE/CHECK and which require transactions, concurrency control, or reconciliation.
- `OrderItem` stores price/name snapshots to preserve history; order totals must have a single canonical source of calculation.
- Reserve inventory via conditional `UPDATE` inside a transaction; never use separate `SELECT` then `UPDATE` statements to decide inventory availability.
- Idempotency keys, webhook deduplication, and conditional state transitions ensure repeated requests do not produce repeated effects.
- Do not hold transactions open while calling payment services; use an outbox to hand off post-commit work.
- Test race conditions, rollbacks, retries, repeated cancellations, duplicate webhooks, and reconciliation before trusting that invariants are protected.
