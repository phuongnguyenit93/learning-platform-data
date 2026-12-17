# Table Relationships and How to Represent Business Events

## 1. From Data About Objects to Data About Events

A sales system needs to know **who the customers are**, **which products are sold**, **which order belongs to whom**, and **what happened to an order over time**. These four questions lead to two major categories of data:

- **Entity data:** customers, products, orders. Each entity has an identity and attributes.
- **Business event data:** placing an order, confirming payment, refunding, shipping. An event records something **that happened** at a point in time, linked to the relevant entities.

In the **Relational Model** chapter of **DATABASE_FUNDAMENTALS**, learners connect these two categories using **tables, primary keys, foreign keys, integrity constraints, and transactions**. This is the foundation for writing accurate SQL, handling concurrency, designing indexes, and feeding data to analytical systems.

Objectives after this lesson:

1. Interpret table relationships in terms of **cardinality/multiplicity** (1–1, 1–N, N–N) and **optionality/mandatory participation**.
2. Choose primary keys, foreign keys, and junction tables matching business rules.
3. Distinguish **current state**, **transaction records**, and **events occurring over time**.
4. Design an event table with identity, timestamps, linking info, and duplicate-write protection.
5. Write queries combining tables, aggregating events, and understand the limits that FKs or SQL cannot solve alone.

The running example is a store with customers, products, orders, and payment/refund events. Statements use **PostgreSQL** syntax; other DBMSs may differ in data types, auto-generated ID columns, and conflict-handling features.

## 2. What Is a Relationship in the Relational Model?

In theory, **relation** has the mathematical meaning of a set of tuples over attributes. In SQL applications, a **table** is the practical implementation close to that concept; a **row** represents a record, and a **column** represents an attribute. Below, the phrase "relationship between tables" refers to how **records in one table link to records in another table**.

Example:

**Table `customers`**

| customer_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |

**Table `orders`**

| order_id | customer_id | status |
| ---: | ---: | --- |
| 1001 | 1 | PAID |
| 1002 | 1 | PAID |
| 1003 | 2 | PENDING |

The column `orders.customer_id` indicates which customer owns each order. There is no need to repeat the customer's name on every order: from `customer_id = 1`, the system can look up An's information in `customers`.

### 2.1. Primary Keys and Foreign Keys

- **Primary Key (PK):** uniquely identifies each row in a table, cannot be `NULL`. Examples: `customers.customer_id` and `orders.order_id`.
- **Foreign Key (FK):** a column or group of columns constrained to reference a valid key in another table (usually a PK or an appropriate unique key). Example: `orders.customer_id` references `customers.customer_id`.
- **Composite Key:** a key consisting of multiple columns; often useful in junction tables or detail line items.
- **Natural key:** carries inherent business meaning, such as an SKU code if governed stably.
- **Surrogate key:** a technical identifier, such as an auto-generated number. It is often more stable when business codes need to change.

An FK does not require two tables to use the exact same **column name**; what is required is declaring a reference to a valid target column with a compatible data type.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE
);

CREATE TABLE orders (
    order_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    placed_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status      TEXT NOT NULL DEFAULT 'PENDING'
                CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
);
```

With the schema above, the DBMS rejects creating an order with a nonexistent `customer_id`; the `NOT NULL` constraint requires every order to be linked to a customer. However, **a customer may not have placed any orders yet**: the FK on `orders` does not force every customer to have at least one order.

## 3. Three Basic Relationship Types and Participation Rules

When reading business requirements, ask two separate questions:

- **Cardinality/multiplicity:** At most how many records on the other side can one record link to?
- **Optionality:** Can a record have **0** links, or must it have **at least 1**?

These can be described with ranges like `0..1`, `1..1`, `0..N`, and `1..N`. Minimum and maximum counts are **business rules**; not every limit is automatically checked by an FK.

### 3.1. One-to-One (1–1)

For example, each customer has **at most one extended profile**, and each profile belongs to **exactly one customer**:

```sql
CREATE TABLE customer_profiles (
    customer_id BIGINT PRIMARY KEY
        REFERENCES customers(customer_id),
    birth_date  DATE,
    bio         TEXT
);
```

Because `customer_profiles.customer_id` is simultaneously **PK** and **FK**, there cannot be two profiles for the same customer. However, a customer may lack a profile: from the customer side it is `0..1` profile; from the profile side it is `1..1` customer.

If business rules mandate that **every customer must have a profile**, this structure alone does not enforce that minimum rule. You need a workflow creating customer and profile in one transaction or an appropriate additional constraint mechanism.

1–1 is useful for separating sensitive data, infrequently read data, or data with a separate lifecycle. Do not split every column group just because you can.

### 3.2. One-to-Many (1–N)

Customers and orders are a classic example:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    CUSTOMERS {
        bigint customer_id PK
        text full_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        text status
    }
```

One customer has `0..N` orders; each order has `1..1` customer. Represented by putting the FK on the **many side**, namely `orders.customer_id`.

If `orders.customer_id` is allowed to be `NULL`, the model permits orders without a customer, which should only be done if business logic includes guest orders or valid missing-data cases. Dropping `NOT NULL` merely to avoid handling input data usually degrades data quality.

### 3.3. Many-to-Many (N–N)

An order has many products; a product can appear in many orders. In the relational model, the standard representation is a **junction/associative table**:

```sql
CREATE TABLE products (
    product_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku               TEXT NOT NULL UNIQUE,
    product_name      TEXT NOT NULL,
    current_price_vnd BIGINT NOT NULL
                       CHECK (current_price_vnd >= 0)
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL REFERENCES orders(order_id),
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    product_id     BIGINT NOT NULL REFERENCES products(product_id),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "has"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "appears in"
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamptz placed_at
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        integer line_no PK
        bigint product_id FK
        integer quantity
        bigint unit_price_vnd
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
        bigint current_price_vnd
    }
```

The `order_items` table does not merely "join two tables." It carries **attributes of the purchase relationship itself**: quantity and **unit price at order time**. Those two pieces of information do not belong solely to `orders` or `products`.

Here the PK is `(order_id, line_no)`, because an order can have multiple lines. This design **allows** the same `product_id` to appear on multiple lines of one order (for instance, under two different discount promotions). If business rules dictate each product has at most one line per order, you can add `UNIQUE(order_id, product_id)`.

**Note:** the FK from `order_items` to `orders` enforces "an order line must belong to an existing order," **not** "every order must have at least one line." The `1..N` constraint on order lines must be enforced when confirming the order.

## 4. From Business Requirements to Table Design Decisions

Suppose the store provides these statements:

> "Customers place orders; each order has at least one line item; the same product can appear in multiple orders; when the payment gateway reports success or refund, the system must record the event even if the order status has changed."

Analyze each statement:

| Statement | Entity / event | Relationship to represent | Data to retain |
| --- | --- | --- | --- |
| Customer places order | `customers`, `orders` | 1 customer → many orders | `customer_id` on order; placement timestamp |
| Order has line items | `orders`, `order_items` | 1 order → many lines | Line number, product, quantity, locked-in price |
| A product is bought many times | `products`, `order_items` | 1 product → many lines | `product_id` on line |
| Payment succeeds | `payment_events` | 1 order → potentially many events | Event ID, type, amount, timestamp |
| Partial refund | `payment_events` | Refund event linked to order and original capture | Refund amount, refund time, original event |

A question that can reshape the design: **"Can an order be paid in multiple installments?"** If split payments or retries across gateways are allowed, a model where "each order has exactly one payment code" may be insufficient. A dedicated event table provides a more flexible foundation.

### 4.1. Distinguishing State and Events

- **State** answers **"What condition is the object in right now?"**. For instance, `orders.status = 'PAID'`.
- **Event** answers **"What happened, when, and to which object?"**. For instance, "Order O1001 captured 285,000 VND at 10:00."
- **Historical/snapshot data** answers **"What was the fact at that point in time?"**. For instance, the locked-in unit price was 120,000 VND, even though the current price became 130,000 VND.

Suppose order O1001 was paid and later refunded 45,000 VND. If we only store `status = 'PAID'` and `total = 285000`, the system does not know **how much was refunded**, **when it was refunded**, or **how many refunds occurred**. A refund event record supplies facts that the final state alone cannot deduce.

A system can keep **both**: entity tables with current state for fast reads, and event tables for traceability. Storing business events separately **does not mean** the entire system must adopt an *event sourcing* architecture; event sourcing is a broader architectural choice where state can be reconstructed from an event stream under explicit rules.

## 5. Designing a Business Event Table

In this example, one order can generate multiple payment or refund events. We create the `payment_events` table:

```sql
CREATE TABLE payment_events (
    payment_event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_event_key TEXT NOT NULL UNIQUE,
    order_id         BIGINT NOT NULL REFERENCES orders(order_id),
    event_type       TEXT NOT NULL
                     CHECK (event_type IN (
                         'PAYMENT_CAPTURED',
                         'PAYMENT_REFUNDED'
                     )),
    amount_vnd       BIGINT NOT NULL CHECK (amount_vnd > 0),
    occurred_at      TIMESTAMPTZ NOT NULL,
    recorded_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    original_payment_event_id BIGINT
        REFERENCES payment_events(payment_event_id),
    CONSTRAINT refund_requires_original_payment
        CHECK (
            (
                event_type = 'PAYMENT_CAPTURED'
                AND original_payment_event_id IS NULL
            )
            OR
            (
                event_type = 'PAYMENT_REFUNDED'
                AND original_payment_event_id IS NOT NULL
            )
        )
);
```

| Field | Meaning | Why is it needed? |
| --- | --- | --- |
| `payment_event_id` | Unique internal ID of the event | Distinguishes every occurrence, even of the same type |
| `source_event_key` | Unique event key from integration source | Prevents duplicate writes when the same webhook is retried |
| `order_id` | Affected order | Links the event to the entity |
| `event_type` | Type of what happened | Avoids confusing captures with refunds |
| `amount_vnd` | Positive value of the event | Stores exact monetary amount rather than just a status flag |
| `occurred_at` | Time the event occurred per business source | Reporting by event occurrence time |
| `recorded_at` | Time the system recorded it | Analyzing event ingestion latency |
| `original_payment_event_id` | Links refund event to original capture | Tracing original cause/cash flow |

**Distinguish the two timestamps:** a payment gateway issues a refund at 10:00, yet the system receives the notification at 10:05. Then `occurred_at` is 10:00, and `recorded_at` is 10:05. Choosing which field to use in a report must follow business definitions; never assume they are always identical.

**Limits of the sample constraints:** the self-referencing FK verifies that the original event **exists**; it does **not** yet guarantee that the original event belongs to the same order, has type `PAYMENT_CAPTURED`, or that total refunded amounts do not exceed captured amounts. Those are cross-row rules requiring business logic and appropriate transaction handling, or additional DBMS controls.

Furthermore, `source_event_key` needs a clearly defined uniqueness scope. If multiple providers can emit the same key, include the provider name in the key or use `UNIQUE(provider, external_event_id)` to avoid false collisions.

### 5.1. An Event Record Is a Historical Fact

For events such as "captured 285,000 VND" or "refunded 45,000 VND," a generally good approach is to **preserve the recorded history** and append adjustment events when mistakes occur, rather than overwriting published traces. This supports reconciliation, auditing, and root-cause investigation.

However, an "append-only event table" is a **design and authorization rule**, not an automatic property granted merely by the table's name. If an application account has arbitrary `UPDATE`/`DELETE` privileges, data can still be modified or deleted. Under strict audit requirements, apply proper permission policies, logging, retention, and regulatory handling for sensitive data.

## 6. Complete Data Example: From Order Placement to Refund

Assume the following records exist. IDs and timestamps are **illustrative data**, not fixed auto-generated values across every run.

**Customers and products:**

| customers.customer_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |

| products.product_id | product_name | current_price_vnd |
| ---: | --- | ---: |
| 10 | Bình giữ nhiệt | 130000 |
| 20 | Sổ tay | 45000 |

**Orders:**

| orders.order_id | customer_id | placed_at (Vietnam time) | status |
| ---: | ---: | --- | --- |
| 1001 | 1 | 01/12/2026 09:30 | PAID |
| 1002 | 1 | 01/12/2026 11:30 | PAID |
| 1003 | 2 | 01/12/2026 13:00 | PENDING |

**Line items:**

| order_id | line_no | product_id | quantity | unit_price_vnd | Line total |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1001 | 1 | 10 | 2 | 120000 | 240000 |
| 1001 | 2 | 20 | 1 | 45000 | 45000 |
| 1002 | 1 | 20 | 3 | 45000 | 135000 |
| 1003 | 1 | 10 | 1 | 130000 | 130000 |

**Payment/refund events:**

| Event ID | Order | event_type | amount_vnd | occurred_at (Vietnam time) | Original event |
| ---: | ---: | --- | ---: | --- | --- |
| 501 | 1001 | PAYMENT_CAPTURED | 285000 | 01/12/2026 10:00 | — |
| 502 | 1002 | PAYMENT_CAPTURED | 135000 | 01/12/2026 12:00 | — |
| 503 | 1001 | PAYMENT_REFUNDED | 45000 | 02/12/2026 11:00 | 501 |

This models the scenario of **one payment capture per order** to keep arithmetic easy to follow; the event schema can still represent multiple captures/refunds if business rules allow it and proper checks are in place.

From these tables we can observe:

1. **1–N relationship:** customer An has two orders, 1001 and 1002.
2. **N–N relationship:** product Notebook appears in two orders via `order_items`.
3. **Historical information:** order 1001 bought Thermos at 120,000 VND, even though `products.current_price_vnd` is now 130,000 VND.
4. **Events:** Dec 01 captured 420,000 VND total; Dec 02 refunded 45,000 VND. Do not delete the Dec 01 capture event to represent the subsequent refund.
5. **State:** order 1001 is still regarded as "paid" under the sample `PAID` status, though if partial vs. full refunds must be distinguished, a real model needs additional rules and display logic.

## 7. Querying Joined Tables to Answer Business Questions

### 7.1. Retrieving Order Details and Product Names

```sql
SELECT
    o.order_id,
    c.full_name AS customer_name,
    oi.line_no,
    p.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price_vnd,
    oi.quantity * oi.unit_price_vnd AS line_value_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
JOIN products AS p
    ON p.product_id = oi.product_id
WHERE o.order_id = 1001
ORDER BY oi.line_no;
```

Semantically, the result has **two rows** for order 1001, each carrying the customer and corresponding product info. Joining on declared keys keeps relationships accurate; however, **declaring FKs does not make SQL auto-generate `JOIN`s** — the query author must state them explicitly.

### 7.2. Counting Orders After `JOIN`: Avoid Double Counting

A common mistake:

```sql
-- Wrong for the goal "count orders": 1001 has two line items.
SELECT COUNT(o.order_id)
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.order_id = 1001;
-- Result 2 is the number of rows after JOIN, not 2 orders.
```

To count orders that have line items:

```sql
SELECT COUNT(DISTINCT o.order_id) AS order_count
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id;
```

Another option is querying directly from `orders` when no conditions on line items are needed. Understand the **grain** of each result row: one order row, one line item row, or one event; otherwise aggregations easily inflate metrics.

### 7.3. Goods Total for Each Order

```sql
SELECT
    o.order_id,
    o.customer_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS goods_value_vnd
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.customer_id
ORDER BY o.order_id;
```

In the example, order 1001 has goods value 285,000 VND, order 1002 is 135,000 VND, and order 1003 is 130,000 VND. This is **line-item goods value**, not automatically the amount captured, since an order could be pending payment, discounted, or partially paid.

### 7.4. Aggregating Cash Flow by **Event Date**

```sql
SELECT
    DATE(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS event_date,
    SUM(
        CASE
            WHEN event_type = 'PAYMENT_CAPTURED'
                THEN amount_vnd
            WHEN event_type = 'PAYMENT_REFUNDED'
                THEN -amount_vnd
        END
    ) AS net_captured_flow_vnd
FROM payment_events
GROUP BY DATE(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
ORDER BY event_date;
```

On the sample dataset:

| event_date | net_captured_flow_vnd |
| --- | ---: |
| 2026-12-01 | 420000 |
| 2026-12-02 | -45000 |

Dec 02 has a negative number because it reflects **money refunded on that day**. This aggregates captured minus refunded cash flow by event occurrence time in a simple model; **it is not synonymous with net revenue under accounting standards**, as taxes, fees, discounts, revenue recognition timing, and other business rules are not modeled here.

### 7.5. How Many Orders and Customers Have Paid?

```sql
SELECT
    DATE(pe.occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS payment_date,
    COUNT(DISTINCT pe.order_id) AS paid_order_count,
    COUNT(DISTINCT o.customer_id) AS paying_customer_count,
    SUM(pe.amount_vnd) AS captured_amount_vnd
FROM payment_events AS pe
JOIN orders AS o
    ON o.order_id = pe.order_id
WHERE pe.event_type = 'PAYMENT_CAPTURED'
GROUP BY DATE(pe.occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
ORDER BY payment_date;
```

Dec 01 gives **2 orders, 1 customer, 420,000 VND** because the same customer An placed both orders. `COUNT(DISTINCT pe.order_id)` counts **distinct orders with at least one capture event on that day**, not the number of capture attempts. If installments are supported and an order is paid across multiple days, clarify what defines a "fully paid order"; having any single capture event is not enough to conclude full payment.

**Lesson:** choosing to count by **entity** or by **event** is a business decision. SQL simply executes the rules written into the query.

## 8. Writing a Group of Records in a Transaction

An order needs header information and at least one line item. If an application inserts into `orders` successfully yet fails when inserting into `order_items`, the leftover data may violate business rules. Therefore, treat the entire group of changes as **one transaction**:

```sql
BEGIN;

INSERT INTO orders (customer_id, status)
VALUES (1, 'PENDING')
RETURNING order_id;

-- Assume PostgreSQL returns order_id = 1004.
-- The application must use the actual value received from RETURNING.
INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
)
VALUES
    (1004, 1, 10, 2, 120000),
    (1004, 2, 20, 1, 45000);

COMMIT;
```

If inserting line items fails, the application must execute `ROLLBACK` instead of `COMMIT`. In real applications, use the **actual** ID returned by `RETURNING`, or use a variable/CTE accordingly; never hardcode or guess ID 1004. The example above assumes the customer and products already exist.

PK/FK/`CHECK` constraints let the DBMS block negative quantities, duplicate line keys, and nonexistent products. Yet "an order has **at least one** line" is a cross-table constraint the sample schema **does not check on its own**; the application must ensure it before commit, or design an extra constraint mechanism if needed.

### 8.1. Recording a Payment Event and Updating State

After creating order **1004** with total value 285,000 VND in `PENDING` status in the previous example, the system receives a "captured 285,000 VND for order 1004" event from the payment gateway. We need to:

- Authenticate the notification and verify transaction ID, order ID, amount, and status from an authoritative source.
- Prevent **duplicate recording of the same event** when webhooks are redelivered.
- Record the event and update the order status consistently.
- Report success to the processing step only once required writes have been committed.

Illustrative PostgreSQL syntax for a **verified** notification:

```sql
BEGIN;

WITH inserted_event AS (
    INSERT INTO payment_events (
        source_event_key,
        order_id,
        event_type,
        amount_vnd,
        occurred_at
    )
    VALUES (
        'provider-a/capture/txn-1004',
        1004,
        'PAYMENT_CAPTURED',
        285000,
        TIMESTAMPTZ '2026-12-03 03:00:00+00'
    )
    ON CONFLICT (source_event_key) DO NOTHING
    RETURNING order_id
)
UPDATE orders AS o
SET status = 'PAID'
FROM inserted_event AS e
WHERE o.order_id = e.order_id
  AND o.status = 'PENDING';

COMMIT;
```

`ON CONFLICT (source_event_key) DO NOTHING` avoids re-inserting an event with the same key. `UPDATE` runs only when the CTE actually inserted a new event and the order is currently `PENDING`. This example **illustrates the principle** and is not yet sufficient for production payment processing: the application must also inspect the update row count, verify whether an existing record with the same key has the **exact same payload**, check valid state transitions, handle installment captures, and handle out-of-order events. If validation fails, the transaction must be handled per policy rather than blindly committed.

**Why use a transaction?** If the event is recorded while the order remains pending payment due to a failure between two operations, reports and screens will contradict each other. Transaction atomicity coordinates multiple tables as one unit of work; logical validation remains the responsibility of the application or additional constraints.

### 8.2. Concurrency and Duplicate Event Delivery

Two worker processes may receive the same webhook at the exact same moment. The `UNIQUE(source_event_key)` constraint lets the DBMS arbitrate duplicate writes even if both workers previously checked "does not exist yet."

However, `UNIQUE` does not automatically solve everything:

- If two events with **different keys** both request refunds, total refunded money can exceed total captured money without concurrency control.
- If a refund event arrives **before** the capture event due to network reordering, the FK to the original event will block direct insertion; you need a retry queue or suitable pending-state storage.
- If a notification shares the same key yet differs in payload, `DO NOTHING` can silently mask a discrepancy; reconcile and raise an error.
- If updating limits or balances across multiple tables, pick appropriate locking, conditional updates, or transaction isolation levels.

This is the intersection of **relational modeling**, **data integrity**, and **transactions/concurrency**.

## 9. Designing Relations So History Is Not Rewritten

### 9.1. Current Price Differs from Transaction Price

The current price of product 10 is **130,000 VND**, yet order 1001's line item stores **120,000 VND**. Do not update `order_items.unit_price_vnd` when `products.current_price_vnd` changes.

At purchase time:

- `products.current_price_vnd` represents **currently effective** catalog pricing.
- `order_items.unit_price_vnd` represents a **historical transaction fact**.
- Both fields are necessary even when their values happen to match at times.

This is an example of **transactional snapshot storage**, quite different from accidental data duplication. Similarly, a shipping address may need to be stored per order rather than merely linking to the customer's current default address.

### 9.2. Updating State and Appending Events

Suppose order O1001 was paid, then refunded 45,000 VND. Merely changing `orders.status` from `PAID` to `REFUNDED` loses the ability to tell **partial vs. full refund**, refund count, and refund timestamps. Conversely, storing only an event table when current state is queried constantly may force the application to aggregate many rows on every read.

A common design:

- The `orders` table holds a current status field serving operational flows.
- The `payment_events` table holds timestamped capture/refund records.
- Business rules or reconciliation jobs ensure the two sources **do not contradict each other**.
- More granular states (such as `PARTIALLY_REFUNDED`) are added when business needs require them and definitions are clear.

State typically **mutates**; event history is typically **appended**. The two patterns answer different questions.

### 9.3. Late-Arriving Events and Reporting Accuracy

At 08:00 on Dec 03, the system receives a refund event that occurred on Dec 02. If a report groups by `occurred_at`, Dec 02 numbers will change once the late event is recorded.

Therefore, distinguish:

- **Business occurrence time:** when the event actually happened.
- **Ingestion/recording time:** when the system learned of the event.
- **Data cutoff time:** up to which processing watermark the report has been confirmed.

You cannot assume a daily report becomes immutable right after midnight. Large reporting systems also need late-data policies, reconciliation, and period close rules matching published definitions.

## 10. Keys, Constraints, and Enforcement Limits

### 10.1. What Do FKs Help With, and What Do They Not?

| Requirement | Can standard FKs/constraints enforce it? | Notes |
| --- | --- | --- |
| An order must reference an existing customer | **Yes**, via FK + `NOT NULL` | Enforced when constraints are active and data is valid |
| A line item must reference a product | **Yes**, via FK | Blocks nonexistent product IDs |
| A composite key pair must not repeat | **Yes**, via PK or `UNIQUE` | E.g., `(order_id, line_no)` |
| An order must have at least one line item | **Not by FK on line items alone** | Requires transactional workflow or extra constraints |
| Total refunds must not exceed total captures | **Not by single-row `CHECK` alone** | Requires cross-row logic/aggregation with concurrency control |
| External event keys must not be processed twice | **Can be assisted** by `UNIQUE` | Still must verify payload and source |
| A refund event always links to a capture on the same order | **Not by the sample self-FK alone** | Requires verifying event type and appropriate composite linkage |
| Customers only see their own orders | **Not an FK's job** | Requires authorization, permission checks, or RLS mechanisms |

In design, put simple, independent invariants into `NOT NULL`, `UNIQUE`, `CHECK`, and FKs; multi-row, multi-state, or workflow rules need additional mechanisms.

### 10.2. Behavior When Deleting a Parent Record

An FK can specify policies such as rejecting deletion while child records remain, cascading deletes, or setting the FK to `NULL` (when nullable). Example:

```sql
-- Illustrates policy, not a command to run again on already-created tables.
customer_id BIGINT NOT NULL
    REFERENCES customers(customer_id)
    ON DELETE RESTRICT
```

Do not casually use `ON DELETE CASCADE` from `customers` to `orders`: deleting a customer could wipe out order history and financial events. Depending on privacy and retention requirements, you may need to hide/deactivate the customer, separate or anonymize personal data, while retaining mandatory business records.

### 10.3. Indexes Must Accompany Relationships and Queries

PKs and `UNIQUE` constraints usually have supporting indexes. However, many DBMSs (including PostgreSQL) **do not automatically create indexes on FK columns on the referencing side**. For queries looking up a customer's orders or an order's events, consider:

```sql
CREATE INDEX idx_orders_customer_placed
    ON orders(customer_id, placed_at DESC);

CREATE INDEX idx_order_items_product
    ON order_items(product_id);

CREATE INDEX idx_payment_events_order_time
    ON payment_events(order_id, occurred_at);
```

Benefits depend on data volume, selectivity, and execution plans. Creating many indexes increases write overhead; choose indexes based on real queries and evaluate with `EXPLAIN`/`EXPLAIN ANALYZE` in an appropriate environment.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing `product_ids` as a comma-separated string in `orders` | Hard to filter, join, enforce FKs, and store per-line quantity/price | Use an `order_items` table with keys and line attributes |
| Creating an N–N table without a clear unique key | Unexpected duplicate rows | Pick a composite PK or surrogate ID plus suitable unique constraint |
| Assuming an FK forces an order to have at least one line | Empty orders can still be committed | Check in transaction or add constraints |
| Storing only `status` and overwriting it | Loses capture/refund history and timestamps | Record significant events with IDs and timestamps |
| Using current price to compute past order totals | Historical amounts change when catalog prices update | Store locked-in unit price in `order_items` |
| Counting `order_id` directly after a multi-line `JOIN` | Reports inflate order counts | Identify grain and use `DISTINCT` or pre-aggregate |
| Treating `source_event_key` alone as sufficient for webhooks | Payload mismatches, late/out-of-order arrivals still cause bugs | Verify source, payload, ordering, and transactions |
| Conflating `occurred_at` with `recorded_at` | Hard to reconcile real event time vs. system ingestion time | Store both when latency can exist |
| Cascading deletes across all customer data | Destroys business history, breaks reconciliation | Design delete/archive/retention policies per requirements |
| No concurrency control during refunds | Can refund more than captured | Use transactions and appropriate locking or conditional updates |

## 12. Practice Exercises

### Exercise 1 — Choosing Relations

A classroom system has students, courses, and enrollments. Each student can enroll in many courses; each course has many students. Each enrollment also has `registered_at`, `status`, and `final_grade`.

**Requirement:** Identify the tables, PKs, FKs, and which table should hold `final_grade`.

**Hint:** Create `students`, `courses`, `enrollments`; `enrollments` is the N–N junction table and holds attributes belonging to the **enrollment** itself. If a student can retake the same course across multiple semesters, a PK of just `(student_id, course_id)` is insufficient; add term/attempt or a separate ID with appropriate constraints.

### Exercise 2 — State or Event?

A delivery system must show current status `DELIVERED`, while also answering "which warehouses did the parcel pass through, at what times, and scanned by which staff?".

**Requirement:** If only `packages.status` is stored, what information is missing? What table should be created?

**Hint:** Add an event table for scans/movements such as `package_events` with `event_id`, `package_id`, `event_type`, `location_id`, `operator_id`, and timestamps. Current status answers only the present question, insufficient for movement history.

### Exercise 3 — Spotting a Counting Bug

An order has 3 line items. A query joins `orders` with `order_items` and uses `COUNT(orders.order_id)`, returning 3.

**Requirement:** Why? If you want the number of orders, how should it be fixed?

**Hint:** After `JOIN`, the grain is **line item**; the order repeats across three rows. Use `COUNT(DISTINCT orders.order_id)`, aggregate to one row per order, or read `orders` directly if appropriate.

### Exercise 4 — Designing Integrity

There is a capture event of 500,000 VND. The system receives two refund requests of 300,000 VND almost simultaneously.

**Requirement:** Do `CHECK(amount_vnd > 0)` and an FK to the original event alone prevent refunding 600,000 VND?

**Hint:** No. A single-row `CHECK` does not know the sum of other refund events. You must enforce that total refunds do not exceed the captured amount inside a transaction with proper concurrency control, or maintain an atomically updated remaining balance/limit.

### Exercise 5 — Late-Arriving Events

The payment gateway reports a refund event at 23:50 on Dec 31, yet the application records it at 00:10 on Jan 01 (in the same timezone).

**Requirement:** Which date does the event belong to in a "business occurrence date" report vs. a "system receipt date" report?

**Hint:** A report by `occurred_at` puts the event on Dec 31; a report by `recorded_at` puts it on Jan 01. Publish clear timezone conventions and late-event handling policies, especially for period-end close.

## 13. Key Takeaways

**Relationships between tables** allow separating information by entity and connecting them in a controlled manner. **Primary keys** identify individual records; **foreign keys** guarantee valid references; **junction tables** represent N–N associations and store attributes arising from the relationship itself.

When business state changes over time, storing only current state is often insufficient. **Event tables** record what happened, to whom, when, and for how much, supporting historical reporting, reconciliation, and auditing. A solid model distinguishes **entities – relationships – events – states**, while explicitly stating which rules FKs and `CHECK`s do not enforce on their own.

Before designing tables, ask yourself: **With what multiplicity do objects relate? Does the relationship have its own attributes? Does the business need current state only, or history too? Can events duplicate, arrive late, or occur concurrently?** Answering these questions is the basis for writing accurate SQL, designing safe transactions, and building reliable data systems.
