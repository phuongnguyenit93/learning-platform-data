# Executing an Order Creation, Line Item Recording, and Inventory Adjustment Transaction

> **Chapter:** Integrated Exercises  
> **Module:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, SQL, transactions, concurrent access, indexing, connectivity, and data warehouse operations.  
> **Illustrative DBMS:** PostgreSQL.

An order is not merely a single row inserted into an `orders` table. When a customer orders multiple products, the system must create the order, record each line item, lock in prices at placement time, deduct inventory, and record inventory movements. These operations depend on one another: if one product lacks sufficient stock, the system must never leave behind a confirmed order with insufficiently deducted inventory, nor deducted inventory without corresponding order details.

This practical exercise builds a complete order-placement workflow in PostgreSQL. You will design the schema, declare keys and constraints, load sample data, write a business function, invoke it inside a transaction, inspect results, test rollbacks, resend requests to test idempotency, and observe two transactions competing for stock.

Examples use a dedicated lab schema. Perform this inside your assigned practice database; never run sample commands against a production database.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Analyze order creation requirements and identify participating tables.
2. Design relationships across customers, products, inventory, orders, and order items.
3. Use `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`, and `NOT NULL` to protect data.
4. Preserve product prices at the time of order placement.
5. Group order creation, line item insertion, stock deduction, and movement logging inside one transaction.
6. Use `COMMIT` and `ROLLBACK` to control business outcomes.
7. Lock inventory rows in a consistent order to handle concurrent access.
8. Prevent negative stock quantities via validation and conditional `UPDATE`s.
9. Use a request key to handle retries without deducting inventory twice.
10. Test out-of-stock failures and prove transactions leave no partial data behind.
11. Reconcile orders, line items, inventory, and movement history.
12. Complete an integrated scenario from input data to verifiable output.

## 2. Business Problem Statement

An online store receives an order request containing a customer and a list of products. Each product has an SKU, name, current selling price, and stock quantity.

When receiving a request, the system must:

1. Verify the customer exists.
2. Validate that the product list is non-empty, SKUs are valid, and quantities are positive.
3. Disallow the same SKU from appearing multiple times in the same request in this lab.
4. Verify products exist and are active for sale.
5. Verify each SKU has an inventory record with sufficient stock.
6. Create an order with a unique request key.
7. Write one line item per product, recording quantity and price at placement time.
8. Calculate the total amount from the line items.
9. Deduct stock for all products.
10. Record one inventory movement per SKU.
11. Transition the order to confirmed status.
12. If any step fails, leave zero business changes behind for that order attempt.

**Crucial rule:** all write operations belonging to a single order attempt must succeed together or fail together.

### 2.1. Lab Assumptions

- One order belongs to one customer.
- Each SKU appears once per request; if a customer buys multiple units, send a quantity greater than 1.
- Inventory is tracked by SKU in a single warehouse.
- Product prices and stock counts are read from the database; client-supplied prices are never trusted.
- Orders are confirmed and stock is deducted immediately within the transaction.
- Examples use a single shared currency without taxes, shipping fees, or promotions.
- The system runs at PostgreSQL's default `READ COMMITTED` isolation level.

If business requirements include multiple warehouses, multiple currencies, holding stock pending payment, or lot allocation, extend the model before implementation.

## 3. Decomposing into Entities and Relationships

| Entity | Responsibility |
|---|---|
| `customers` | Stores customers placing orders |
| `products` | Stores SKU, name, and current price |
| `inventory` | Stores current on-hand quantity per SKU |
| `orders` | Stores general order header info |
| `order_items` | Stores individual product lines in an order |
| `inventory_movements` | Stores inventory increase/decrease history |

Relationships:

- A customer has many orders: `customers` 1:N `orders`.
- An order has many line items: `orders` 1:N `order_items`.
- A product can appear in many orders: `products` 1:N `order_items`.
- Each SKU has one inventory record in the single-warehouse model: `products` 1:1 `inventory`.
- An order causes many inventory movements; each movement references one SKU.

### 3.1. Relationship Diagram

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    PRODUCTS ||--o| INVENTORY : stocked_as
    ORDERS ||--o{ INVENTORY_MOVEMENTS : causes
    PRODUCTS ||--o{ INVENTORY_MOVEMENTS : changes

    CUSTOMERS {
        bigint customer_id PK
        text full_name
    }
    PRODUCTS {
        text sku PK
        text product_name
        numeric unit_price
        boolean is_active
    }
    INVENTORY {
        text sku PK, FK
        numeric quantity_on_hand
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        uuid request_key UK
        text status
        numeric total_amount
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        integer line_no PK
        text sku FK
        numeric quantity
        numeric unit_price
    }
    INVENTORY_MOVEMENTS {
        bigint movement_id PK
        bigint order_id FK
        text sku FK
        numeric quantity_change
    }
~~~

`order_items` answers "what did the customer buy?" `inventory_movements` answers "why did inventory change?" An order item table cannot replace an inventory movement ledger, because stock can also change via restocks, audits, damage, or transfers.

## 4. Transaction Boundaries and ACID

~~~mermaid
flowchart TD
    A["Receive order request"] --> B["Validate input and idempotency key"]
    B --> C["Create order"]
    C --> D["Lock inventory rows"]
    D --> E{"All SKUs valid and in stock?"}
    E -->|No| R["ROLLBACK everything"]
    E -->|Yes| F["Write order_items and snapshot prices"]
    F --> G["Deduct inventory"]
    G --> H["Write inventory_movements"]
    H --> I["Compute total and confirm order"]
    I --> J["COMMIT"]
~~~

| Property | Application in This Lesson |
|---|---|
| Atomicity | Order, line items, stock deduction, and movements commit or roll back together |
| Consistency | `CHECK`, `FK`, `UNIQUE`, and function logic preserve invariants |
| Isolation | Locking inventory rows prevents concurrent orders from overselling |
| Durability | After `COMMIT`, changes are durably persisted by PostgreSQL per configuration |

Transactions alone do not make application logic correct. Constraints, conditional updates, locks, and proper error handling are still required.

## 5. Preparing the Lab Schema

Use a dedicated `integrated_lab` schema. Run inside a practice database where you have privileges to create schemas, tables, and functions.

~~~sql
CREATE SCHEMA IF NOT EXISTS integrated_lab;
~~~

The table creation statements below are meant to run once in a clean lab schema. If already executed earlier, inspect the existing structures instead of dropping the schema indiscriminately.

## 6. Creating Customers and Products Tables

~~~sql
CREATE TABLE integrated_lab.customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE integrated_lab.products (
    sku TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

- `customer_id` identifies the customer.
- `sku` is the product primary key; each SKU is unique.
- `unit_price` cannot be negative.
- `is_active` indicates whether the product is eligible for sale in this flow.
- `TIMESTAMPTZ` stores an absolute instant; PostgreSQL displays it according to session timezone.

Current prices live in `products`. When creating an order, we copy the price into `order_items.unit_price` to preserve the agreed price.

## 7. Creating the Inventory Table

~~~sql
CREATE TABLE integrated_lab.inventory (
    sku TEXT PRIMARY KEY
        REFERENCES integrated_lab.products(sku)
        ON DELETE RESTRICT,
    quantity_on_hand NUMERIC(12, 3) NOT NULL
        CHECK (quantity_on_hand >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Each SKU has one inventory row. Its primary key doubles as a foreign key to `products`, ensuring no inventory row exists for a non-existent SKU.

`CHECK (quantity_on_hand >= 0)` is the final safeguard against negative inventory. Ordering logic still needs explicit stock checks and conditional updates rather than relying solely on `CHECK` errors at the end.

## 8. Creating the Orders Table

~~~sql
CREATE TABLE integrated_lab.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES integrated_lab.customers(customer_id)
        ON DELETE RESTRICT,
    request_key UUID NOT NULL UNIQUE,
    request_payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'confirmed', 'cancelled')),
    total_amount NUMERIC(14, 2) NOT NULL DEFAULT 0
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    confirmed_at TIMESTAMPTZ
);

CREATE INDEX idx_orders_customer_created
ON integrated_lab.orders(customer_id, created_at DESC);
~~~

### 8.1. Why Is `request_key` `UNIQUE`?

A client may send a request, the server finishes processing, and the response gets lost on the network. Unsure whether the order succeeded, the client retries. If the second request creates a new order and deducts inventory again, the customer gets duplicate orders.

`request_key` is an idempotency key: one logical placement intent has one stable request key. `UNIQUE` ensures the same key never creates multiple `orders` rows.

### 8.2. Why Store `request_payload`?

This lab stores the `JSONB` payload to compare on retries using the same key. If the key matches but the customer or product list differs, the system rejects it instead of silently returning an unrelated order.

Payload here contains only SKUs and quantities. Never store passwords, tokens, or secrets inside `request_payload`.

## 9. Creating the Order Items Table

~~~sql
CREATE TABLE integrated_lab.order_items (
    order_id BIGINT NOT NULL
        REFERENCES integrated_lab.orders(order_id)
        ON DELETE CASCADE,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    sku TEXT NOT NULL
        REFERENCES integrated_lab.products(sku)
        ON DELETE RESTRICT,
    quantity NUMERIC(12, 3) NOT NULL
        CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no),
    UNIQUE (order_id, sku)
);

CREATE INDEX idx_order_items_sku
ON integrated_lab.order_items(sku);
~~~

`PRIMARY KEY (order_id, line_no)` ensures each line occupies a unique position in the order. `UNIQUE (order_id, sku)` enforces the lab rule: one SKU appears at most once per order.

If business rules allow the same SKU on multiple lines due to different lots, prices, or fulfillment warehouses, remove this `UNIQUE` constraint and add line-differentiating attributes per business rules.

`unit_price` is a snapshot price. Never read current prices from `products` when displaying old orders, because catalog prices can change after purchase.

## 10. Creating the Inventory Movements Ledger

~~~sql
CREATE TABLE integrated_lab.inventory_movements (
    movement_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES integrated_lab.orders(order_id)
        ON DELETE RESTRICT,
    sku TEXT NOT NULL
        REFERENCES integrated_lab.products(sku)
        ON DELETE RESTRICT,
    quantity_change NUMERIC(12, 3) NOT NULL
        CHECK (quantity_change <> 0),
    movement_type TEXT NOT NULL
        CHECK (movement_type IN ('sale', 'restock', 'adjustment')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (order_id, sku, movement_type)
);

CREATE INDEX idx_inventory_movements_sku_created
ON integrated_lab.inventory_movements(sku, created_at DESC);
~~~

For sales, `quantity_change` is negative. For instance, selling 2 units records `-2`. This makes it possible to trace why inventory changed and reconcile against orders.

`UNIQUE (order_id, sku, movement_type)` prevents the same order from generating two `sale` movements for a single SKU. This serves as an extra safeguard; idempotency keys and transactions remain the primary control in the ordering flow.

## 11. Loading Sample Data

~~~sql
INSERT INTO integrated_lab.customers(customer_id, full_name)
VALUES (1, 'Nguyen An')
ON CONFLICT (customer_id) DO NOTHING;

INSERT INTO integrated_lab.products(sku, product_name, unit_price, is_active)
VALUES
    ('P-101', 'Mechanical Keyboard', 850000.00, TRUE),
    ('P-205', 'Wireless Mouse', 420000.00, TRUE),
    ('P-310', 'USB-C Hub', 690000.00, TRUE)
ON CONFLICT (sku) DO NOTHING;

INSERT INTO integrated_lab.inventory(sku, quantity_on_hand)
VALUES
    ('P-101', 10),
    ('P-205', 20),
    ('P-310', 5)
ON CONFLICT (sku) DO NOTHING;
~~~

Verify the data:

~~~sql
SELECT
    p.sku,
    p.product_name,
    p.unit_price,
    p.is_active,
    i.quantity_on_hand
FROM integrated_lab.products AS p
JOIN integrated_lab.inventory AS i USING (sku)
ORDER BY p.sku;
~~~

`ON CONFLICT DO NOTHING` avoids inserting duplicate rows if the seed script reruns, though it does not overwrite prices or stock counts on existing rows. Inspect the output before proceeding; this lab assumes initial seed values match expectations.

## 12. Building the Order Placement Function

To execute business steps consistently, this lab encapsulates them inside `integrated_lab.place_order`. The function accepts a customer, request key, and `JSONB` item list; normalized data is then stored into relational tables.

`JSONB` here is strictly an input transport format. Each item is still persisted as a row in `order_items`, and every SKU is validated against `products` and `inventory`.

~~~sql
CREATE OR REPLACE FUNCTION integrated_lab.place_order(
    p_customer_id BIGINT,
    p_request_key UUID,
    p_items JSONB
)
RETURNS BIGINT
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_id BIGINT;
    v_existing_order_id BIGINT;
    v_existing_customer_id BIGINT;
    v_existing_payload JSONB;
    v_problem_sku TEXT;
    v_total NUMERIC(14, 2);
    v_updated_count BIGINT;
    v_item_count BIGINT;
BEGIN
    IF p_customer_id IS NULL THEN
        RAISE EXCEPTION 'customer_id is required'
            USING ERRCODE = '22023';
    END IF;

    IF p_request_key IS NULL THEN
        RAISE EXCEPTION 'request_key is required'
            USING ERRCODE = '22023';
    END IF;

    IF p_items IS NULL THEN
        RAISE EXCEPTION 'items payload is required'
            USING ERRCODE = '22023';
    END IF;

    IF jsonb_typeof(p_items) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION 'items must be a JSON array'
            USING ERRCODE = '22023';
    END IF;

    IF jsonb_array_length(p_items) = 0 THEN
        RAISE EXCEPTION 'order must contain at least one item'
            USING ERRCODE = '22023';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM jsonb_array_elements(p_items) AS e(value)
        WHERE jsonb_typeof(e.value) IS DISTINCT FROM 'object'
           OR jsonb_typeof(e.value -> 'sku') IS DISTINCT FROM 'string'
           OR NULLIF(btrim(e.value ->> 'sku'), '') IS NULL
           OR btrim(e.value ->> 'sku') <> (e.value ->> 'sku')
           OR jsonb_typeof(e.value -> 'quantity') IS DISTINCT FROM 'number'
    ) THEN
        RAISE EXCEPTION 'each item needs a non-empty SKU and numeric quantity'
            USING ERRCODE = '22023';
    END IF;

    SELECT x.sku
    INTO v_problem_sku
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    WHERE x.quantity IS NULL
       OR x.quantity <= 0
       OR x.quantity <> round(x.quantity, 3)
       OR x.quantity >= 1000000000
    ORDER BY x.sku
    LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION 'invalid quantity for SKU %', v_problem_sku
            USING ERRCODE = '22023';
    END IF;

    SELECT x.sku
    INTO v_problem_sku
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    GROUP BY x.sku
    HAVING count(*) > 1
    ORDER BY x.sku
    LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION 'duplicate SKU in request: %', v_problem_sku
            USING ERRCODE = '22023';
    END IF;

    INSERT INTO integrated_lab.orders (
        customer_id,
        request_key,
        request_payload,
        status
    )
    VALUES (
        p_customer_id,
        p_request_key,
        p_items,
        'pending'
    )
    ON CONFLICT (request_key) DO NOTHING
    RETURNING order_id INTO v_order_id;

    IF v_order_id IS NULL THEN
        SELECT order_id, customer_id, request_payload
        INTO v_existing_order_id, v_existing_customer_id, v_existing_payload
        FROM integrated_lab.orders
        WHERE request_key = p_request_key;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'request key conflict; retry the transaction'
                USING ERRCODE = '40001';
        END IF;

        IF v_existing_customer_id <> p_customer_id
           OR v_existing_payload IS DISTINCT FROM p_items THEN
            RAISE EXCEPTION 'request key was already used with different input'
                USING ERRCODE = '22023';
        END IF;

        RETURN v_existing_order_id;
    END IF;

    PERFORM p.sku
    FROM integrated_lab.products AS p
    JOIN jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    ) ON x.sku = p.sku
    ORDER BY p.sku
    FOR SHARE OF p;

    SELECT x.sku
    INTO v_problem_sku
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    LEFT JOIN integrated_lab.products AS p USING (sku)
    WHERE p.sku IS NULL
       OR NOT p.is_active
    ORDER BY x.sku
    LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION 'unknown or inactive product: %', v_problem_sku
            USING ERRCODE = 'P0001';
    END IF;

    PERFORM i.sku
    FROM integrated_lab.inventory AS i
    JOIN jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    ) ON x.sku = i.sku
    ORDER BY i.sku
    FOR UPDATE OF i;

    SELECT x.sku
    INTO v_problem_sku
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    LEFT JOIN integrated_lab.inventory AS i USING (sku)
    WHERE i.sku IS NULL
       OR i.quantity_on_hand < x.quantity
    ORDER BY x.sku
    LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION 'missing or insufficient stock for SKU %', v_problem_sku
            USING ERRCODE = 'P0001';
    END IF;

    INSERT INTO integrated_lab.order_items (
        order_id,
        line_no,
        sku,
        quantity,
        unit_price
    )
    SELECT
        v_order_id,
        row_number() OVER (ORDER BY x.sku)::INTEGER,
        x.sku,
        x.quantity,
        p.unit_price
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    JOIN integrated_lab.products AS p USING (sku)
    ORDER BY x.sku;

    SELECT round(COALESCE(sum(quantity * unit_price), 0), 2)
    INTO v_total
    FROM integrated_lab.order_items
    WHERE order_id = v_order_id;

    UPDATE integrated_lab.inventory AS i
    SET quantity_on_hand = i.quantity_on_hand - x.quantity,
        updated_at = clock_timestamp()
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    WHERE i.sku = x.sku
      AND i.quantity_on_hand >= x.quantity;

    GET DIAGNOSTICS v_updated_count = ROW_COUNT;

    SELECT count(*)
    INTO v_item_count
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    );

    IF v_updated_count <> v_item_count THEN
        RAISE EXCEPTION 'stock changed while placing order; retry transaction'
            USING ERRCODE = '40001';
    END IF;

    INSERT INTO integrated_lab.inventory_movements (
        order_id,
        sku,
        quantity_change,
        movement_type
    )
    SELECT
        v_order_id,
        x.sku,
        -x.quantity,
        'sale'
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    );

    UPDATE integrated_lab.orders
    SET total_amount = v_total,
        status = 'confirmed',
        confirmed_at = clock_timestamp()
    WHERE order_id = v_order_id;

    RETURN v_order_id;
END;
$$;
~~~

### 12.1. Steps Inside the Function

| Step | Purpose |
|---|---|
| Validate request key and JSON | Reject malformed or empty payloads |
| Validate quantities and duplicate SKUs | Enforce input rules |
| `INSERT orders` with `ON CONFLICT` | Create new order or detect retry |
| Compare customer/payload on retry | Block reusing a key with different input |
| `FOR SHARE` on `products` | Keep product status and price stable during placement |
| `FOR UPDATE` on `inventory` | Lock inventory rows to deduct |
| Check sufficient stock | Reject missing SKUs or insufficient stock |
| `INSERT order_items` | Record lines and snapshot prices |
| `UPDATE inventory` | Conditionally deduct stock |
| `INSERT inventory_movements` | Record audit trail of each stock deduction |
| `UPDATE orders` | Compute total and confirm order |

### 12.2. Why Lock Products with `FOR SHARE`?

The function reads `is_active` and `unit_price`. A shared lock on `products` rows prevents another transaction from modifying or deleting those rows until the ordering transaction finishes. This keeps products from being deactivated or repriced between checking and recording snapshots.

### 12.3. Why Lock Inventory with `FOR UPDATE`?

Two orders can read the same stock count concurrently. Without locking, both could see sufficient stock and both deduct, overselling inventory. `FOR UPDATE` locks inventory rows until `COMMIT` or `ROLLBACK`.

SKUs are locked in ascending order to reduce deadlock risk when multiple orders share a set of SKUs submitted in differing input orders.

### 12.4. Why Does `UPDATE` Also Check `quantity_on_hand >= quantity`?

This provides an extra layer of protection right inside the update statement itself. Even after prior checks and locks, this condition catches cases where fewer rows are updated than requested items. The function checks `ROW_COUNT` and raises an exception to roll back the transaction if the invariant fails.

### 12.5. Idempotency and Transactions

If the request key already exists:

- Same customer and same payload: return the existing `order_id`, without deducting inventory again.
- Different customer or payload: raise an error.
- Two requests with the same key arriving simultaneously: `UNIQUE` on `request_key` serializes the conflict; the second request waits for the first transaction's outcome and then reads the created order.

The example uses the default `READ COMMITTED` level. On serialization failures or deadlocks, the application must retry the entire transaction with the exact same request key.

The function is `SECURITY INVOKER` by default: the calling role needs privileges on the lab tables. The function does not invoke `COMMIT` or `ROLLBACK` itself; transaction control belongs to the calling client. In production, if execute permission must be granted without direct table write privileges, carefully design `SECURITY DEFINER` with a least-privilege owner and a fixed safe `search_path` after security review.

`JSONB` payloads are compared structurally, where array element order is significant. This lab expects retries to resend the exact same payload in the same order. If item ordering carries no business meaning, normalize/sort the payload in the application before generating the request key and submitting the request.

## 13. Calling the Function in a Transaction

A sample request contains two items:

- `P-101`: quantity 2.
- `P-205`: quantity 1.

Current seeded prices are `850,000` and `420,000`. Expected total:

\[
2 \times 850.000 + 1 \times 420.000 = 2.120.000
\]

~~~sql
BEGIN;

SELECT integrated_lab.place_order(
    1,
    '11111111-1111-4111-8111-111111111111'::UUID,
    '[
        {"sku": "P-101", "quantity": 2},
        {"sku": "P-205", "quantity": 1}
    ]'::JSONB
) AS order_id;

COMMIT;
~~~

If the `SELECT` succeeds, note the returned `order_id`. If any error occurs inside the transaction, PostgreSQL marks the transaction as aborted; run `ROLLBACK` before issuing subsequent queries on that session.

### 13.1. Running Files with `psql`

You can save DDL, seed data, and function calls into separate SQL files in the lab and run:

~~~bash
psql -X -v ON_ERROR_STOP=1 -d database_lab -f place-order.sql
~~~

`-X` ignores personal `psqlrc` config; `ON_ERROR_STOP` stops execution on error. Replace `database_lab` with your assigned lab database. Never put passwords on the command line or inside script files.

## 14. Inspecting the Order and Line Items

~~~sql
SELECT
    order_id,
    customer_id,
    request_key,
    status,
    total_amount,
    created_at,
    confirmed_at
FROM integrated_lab.orders
WHERE request_key = '11111111-1111-4111-8111-111111111111';
~~~

View line items:

~~~sql
SELECT
    oi.order_id,
    oi.line_no,
    oi.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price,
    round(oi.quantity * oi.unit_price, 2) AS line_amount
FROM integrated_lab.order_items AS oi
JOIN integrated_lab.products AS p USING (sku)
WHERE oi.order_id = (
    SELECT order_id
    FROM integrated_lab.orders
    WHERE request_key = '11111111-1111-4111-8111-111111111111'
)
ORDER BY oi.line_no;
~~~

Reconcile total:

~~~sql
SELECT
    o.order_id,
    o.total_amount,
    round(sum(oi.quantity * oi.unit_price), 2) AS calculated_total
FROM integrated_lab.orders AS o
JOIN integrated_lab.order_items AS oi USING (order_id)
WHERE o.request_key = '11111111-1111-4111-8111-111111111111'
GROUP BY o.order_id, o.total_amount;
~~~

Both totals must match. If they do not, halt deployment and investigate calculation logic, rounding, or line data.

## 15. Inspecting Inventory and Movements

~~~sql
SELECT sku, quantity_on_hand, updated_at
FROM integrated_lab.inventory
ORDER BY sku;
~~~

Expected result after the first order:

| SKU | Initial Stock | Sold | Remaining Stock |
|---|---:|---:|---:|
| P-101 | 10 | 2 | 8 |
| P-205 | 20 | 1 | 19 |
| P-310 | 5 | 0 | 5 |

Movement history:

~~~sql
SELECT
    movement_id,
    order_id,
    sku,
    quantity_change,
    movement_type,
    created_at
FROM integrated_lab.inventory_movements
ORDER BY movement_id;
~~~

Each SKU in the order has exactly one `sale` movement with a negative `quantity_change`. If an order rolls back, its movements roll back too.

In a complete system, an opening balance or initial restock event is needed to reconstruct stock from movements alone. This lab seeds inventory directly, so movements record only changes occurring after initialization.

## 16. Testing Duplicate Requests: Verifying Idempotency

Call again with the exact same request key and payload:

~~~sql
BEGIN;

SELECT integrated_lab.place_order(
    1,
    '11111111-1111-4111-8111-111111111111'::UUID,
    '[
        {"sku": "P-101", "quantity": 2},
        {"sku": "P-205", "quantity": 1}
    ]'::JSONB
) AS order_id;

COMMIT;
~~~

The result must return the exact same `order_id` as the first call. Verify:

~~~sql
SELECT count(*) AS order_count
FROM integrated_lab.orders
WHERE request_key = '11111111-1111-4111-8111-111111111111';

SELECT count(*) AS movement_count
FROM integrated_lab.inventory_movements
WHERE order_id = (
    SELECT order_id
    FROM integrated_lab.orders
    WHERE request_key = '11111111-1111-4111-8111-111111111111'
);
~~~

`order_count` must be `1`; movement count must equal the number of SKUs in the order. Inventory does not decrease again.

### 16.1. Same Key with Different Payload

Try changing quantity or customer while keeping the old request key. The function must raise an error without creating a new order or deducting inventory.

An idempotency key represents a single logical request. Whenever business content changes, the client must generate a new key.

## 17. Testing Insufficient Stock and Proving Rollback

`P-310` has initial stock `5`. Try ordering quantity `99` with a new request key:

~~~sql
BEGIN;

SAVEPOINT before_insufficient_stock;

SELECT integrated_lab.place_order(
    1,
    '22222222-2222-4222-8222-222222222222'::UUID,
    '[
        {"sku": "P-310", "quantity": 99}
    ]'::JSONB
);

-- The function must raise an insufficient-stock error.
-- After the error, the transaction is in an aborted state:
ROLLBACK TO SAVEPOINT before_insufficient_stock;

COMMIT;
~~~

In `psql`, the expected error appears at `SELECT`. `ROLLBACK TO SAVEPOINT` restores the transaction to its state prior to the failed call; `COMMIT` afterward persists zero changes from the failed order attempt.

Verify:

~~~sql
SELECT count(*) AS failed_order_count
FROM integrated_lab.orders
WHERE request_key = '22222222-2222-4222-8222-222222222222';

SELECT sku, quantity_on_hand
FROM integrated_lab.inventory
WHERE sku = 'P-310';
~~~

Expected result: `failed_order_count = 0`, `P-310` stock remains `5`, and zero `sale` inventory movements exist for the failed request.

### 17.1. Why Wasn't a Partial Order Saved?

The function executed `INSERT` into `orders` before checking stock, yet all operations executed within the same function call and transaction. When the function executes `RAISE EXCEPTION`, the statement rolls back; the outer transaction is marked aborted until rolled back completely or rolled back to a savepoint.

No manual cleanup of partial `orders` rows is needed; the transaction guarantees they never commit.

## 18. Testing Input and Foreign Key Errors

### 18.1. Quantity Equals 0

~~~sql
SELECT integrated_lab.place_order(
    1,
    '33333333-3333-4333-8333-333333333333'::UUID,
    '[{"sku": "P-101", "quantity": 0}]'::JSONB
);
~~~

The function must reject this before creating any order.

### 18.2. Non-Existent SKU

~~~sql
SELECT integrated_lab.place_order(
    1,
    '44444444-4444-4444-8444-444444444444'::UUID,
    '[{"sku": "P-999", "quantity": 1}]'::JSONB
);
~~~

The function must report an unknown or inactive SKU; the transaction leaves no order behind.

### 18.3. Duplicate SKU in Payload

~~~sql
SELECT integrated_lab.place_order(
    1,
    '55555555-5555-4555-8555-555555555555'::UUID,
    '[
        {"sku": "P-101", "quantity": 1},
        {"sku": "P-101", "quantity": 2}
    ]'::JSONB
);
~~~

This lab rejects duplicate SKUs to keep rules explicit. If the business requires two lines for the same SKU with differing prices or promotions, update the model and validation instead of merging silently.

## 19. Simulating Two Concurrent Transactions Competing for Stock

Suppose `P-101` has `8` units remaining after the first order. Two customers simultaneously want to purchase `6` units each. Open two independent `psql` sessions connected to the same lab database.

### Session A

~~~sql
BEGIN;

SELECT integrated_lab.place_order(
    1,
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'::UUID,
    '[{"sku": "P-101", "quantity": 6}]'::JSONB
);

-- Do not COMMIT immediately; keep the transaction open to observe Session B.
~~~

### Session B

~~~sql
BEGIN;

SELECT integrated_lab.place_order(
    1,
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'::UUID,
    '[{"sku": "P-101", "quantity": 6}]'::JSONB
);
~~~

Session B will wait on the `inventory` row lock held by Session A.

Return to Session A:

~~~sql
COMMIT;
~~~

Session A confirms its order and reduces `P-101` stock from `8` to `2`.

Once A commits, Session B resumes. It reads the updated stock, sees only `2` remaining, and raises an insufficient-stock error. Transaction B is aborted; run:

~~~sql
ROLLBACK;
~~~

Final outcome: only one competing order confirms, inventory stands at `2`, and no negative stock occurs.

### 19.1. What Would Happen Without Locking Rows?

If both transactions concurrently read stock `8`, each would believe enough stock existed to sell `6`. Without conditional updates and proper locking, the system could record `12` units sold when only `8` existed.

`FOR UPDATE`, stock validation, and conditional `UPDATE` work together to preserve the invariant. `CHECK (quantity_on_hand >= 0)` provides an extra layer of defense.

### 19.2. Why Lock in SKU Order?

Suppose transaction A orders `P-101` then `P-205`, while B orders `P-205` then `P-101`. If each locks in input order, A could hold `P-101` waiting for `P-205` while B holds `P-205` waiting for `P-101`; that causes a deadlock.

The function sorts SKUs before locking so transactions acquire locks in the same order. Deadlocks can still arise from other flows or objects, so applications must still handle `SQLSTATE 40P01` by retrying the full transaction where appropriate.

## 20. Observing Transactions and Sessions

In a third session, inspect active backends:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query_start,
    left(query, 180) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

While Session B waits on the lock, a lock-related wait event appears. Specific wait event names vary by version and situation.

Never terminate someone else's backend just to push a lab forward. Finish transactions from the session that opened them using `COMMIT` or `ROLLBACK`.

## 21. Verifying Invariants After Every Experiment

### 21.1. No Negative Inventory

~~~sql
SELECT sku, quantity_on_hand
FROM integrated_lab.inventory
WHERE quantity_on_hand < 0;
~~~

Result must be empty.

### 21.2. No Confirmed Order Missing Line Items

~~~sql
SELECT o.order_id, o.status
FROM integrated_lab.orders AS o
LEFT JOIN integrated_lab.order_items AS oi USING (order_id)
WHERE o.status = 'confirmed'
GROUP BY o.order_id, o.status
HAVING count(oi.line_no) = 0;
~~~

Result must be empty.

### 21.3. Totals Match Line Items

~~~sql
SELECT
    o.order_id,
    o.total_amount,
    round(sum(oi.quantity * oi.unit_price), 2) AS detail_total
FROM integrated_lab.orders AS o
JOIN integrated_lab.order_items AS oi USING (order_id)
WHERE o.status = 'confirmed'
GROUP BY o.order_id, o.total_amount
HAVING o.total_amount <> round(sum(oi.quantity * oi.unit_price), 2);
~~~

Result must be empty.

### 21.4. Movements Match Order Line Items

~~~sql
SELECT
    oi.order_id,
    oi.sku,
    oi.quantity,
    im.quantity_change
FROM integrated_lab.order_items AS oi
LEFT JOIN integrated_lab.inventory_movements AS im
    ON im.order_id = oi.order_id
   AND im.sku = oi.sku
   AND im.movement_type = 'sale'
WHERE im.movement_id IS NULL
   OR im.quantity_change <> -oi.quantity;
~~~

Result must be empty for all orders processed by the lab function.

## 22. Indexes and Operational Queries

Primary keys and `UNIQUE` constraints already create corresponding indexes. The lab adds indexes for common query patterns:

| Index | Supports |
|---|---|
| `orders(customer_id, created_at DESC)` | Fetching a customer's order history |
| `order_items(sku)` | Finding orders containing a SKU |
| `inventory_movements(sku, created_at DESC)` | Viewing movement history for a SKU |
| `UNIQUE orders(request_key)` | Request lookup and preventing duplicate orders |
| `PRIMARY KEY inventory(sku)` | Inventory row locking and lookup |

Example finding orders containing a SKU:

~~~sql
SELECT DISTINCT o.order_id, o.created_at, o.status
FROM integrated_lab.orders AS o
JOIN integrated_lab.order_items AS oi USING (order_id)
WHERE oi.sku = 'P-101'
ORDER BY o.created_at DESC;
~~~

Inspecting the query plan:

~~~sql
EXPLAIN
SELECT order_id
FROM integrated_lab.order_items
WHERE sku = 'P-101';
~~~

On tiny lab tables, the planner may pick a sequential scan because its cost is lower. That does not mean the index is wrong; evaluate on realistic data volumes and workloads. Never index every column mechanically, as indexes add write overhead and storage usage.

## 23. Application-Layer Error Handling

| SQLSTATE / Error Type | Recommended Handling |
|---|---|
| `22023` — invalid input | Return validation error to client |
| `23503` — foreign key violation | Check references / data synchronization |
| `23505` — unique violation | Check duplicate or idempotency |
| `23514` — check violation | Check data invariants |
| `40001` — serialization failure | Retry full transaction with same request key |
| `40P01` — deadlock detected | Retry full transaction with limit and backoff |
| `P0001` — business error in example | Return out-of-stock / inactive product message |

In this lab, the function uses `P0001` for missing/inactive SKUs or insufficient stock. Production systems should define stable application-layer business error conventions or agreed custom error codes.

### 23.1. Retries Must Re-Execute the Entire Transaction

When catching `40001` or `40P01`, do not rerun only the final `UPDATE`. Roll back the failed transaction and re-execute the entire business operation using the same request key. The idempotency key guarantees retries do not create duplicate orders or deduct stock twice if the prior attempt committed before a lost response.

### 23.2. Never Retry Business Errors Indefinitely

Insufficient stock, inactive SKUs, or invalid payloads do not resolve themselves on immediate retries. Return an appropriate error so the user can adjust the order or wait for restocking.

## 24. Variant: Reserving Stock Before Payment

This lab confirms orders and deducts stock immediately. Asynchronous payment systems often require a `pending_payment` status and a reservation hold window.

In that case, the model typically expands to:

1. Create the order in pending-payment status.
2. Deduct sellable quantity or increment `reserved_quantity` in the same transaction.
3. Record a `reservation` movement.
4. When payment succeeds, convert the reservation into stock dispatch.
5. When payment fails or expires, release the reservation in a separate transaction.
6. Use idempotency keys for payment callbacks and expiration events.

Never overload a single `quantity_on_hand` column to mix physical stock, reserved stock, and sellable stock. A multi-state model requires clear invariants, such as:

\[
available = on\_hand - reserved
\]

Order cancellation must be an audited compensating operation, never deleting historical movement rows.

## 25. Common Mistakes in Order Creation and Stock Deduction Flows

| Mistake | Consequence | Prevention |
|---|---|---|
| Creating `orders` and committing before `order_items` | Orders missing line items | Single transaction for entire flow |
| Deducting stock first without writing order | Untraceable lost stock | Same transaction |
| Using `SELECT` alone to check stock without locking | Two orders sell the same units | `FOR UPDATE` and conditional `UPDATE` |
| Missing `CHECK` for non-negative stock | Inventory can go negative | `CHECK (quantity_on_hand >= 0)` |
| Client submitting selling price | Clients could alter request prices | Read prices from `products` and snapshot |
| Creating a new order on retry | Deducts inventory multiple times | `request_key UNIQUE` and idempotency |
| Same key with different payload | Returns wrong order | Compare customer and `request_payload` |
| Duplicate SKUs in request | Ambiguous lines/quantities | Define clear rules and validate |
| Not recording inventory movements | Difficult to audit stock changes | Movement ledger in the same transaction |
| Locking rows in raw input order | Increases deadlock risk | Lock in consistent SKU order |
| Validating only in application layer | Scripts/other workers can write bad data | Database-level constraints |
| Updating product prices mutating old orders | Old order totals change on `JOIN` | Store `unit_price` snapshot |
| Retrying only the `UPDATE` after error | Inconsistent transaction state | Roll back and retry full transaction |
| Deleting orders to cancel transactions | Loses audit trail | Cancelled status and compensating movements |

## 26. Extended Practice Exercises with Answers

### Exercise 1 — Defining Transaction Boundaries

Which operations must share the same transaction when placing an order in this lab?

**Answer:** Creating `orders`, creating `order_items`, deducting `inventory`, creating `inventory_movements`, and updating order status/total. All must commit together or roll back together.

### Exercise 2 — Price Snapshots

Why does `order_items` store `unit_price` instead of always joining `products` for current prices?

**Answer:** Product prices can change after purchase. Snapshots preserve the price agreed upon for historical transactions.

### Exercise 3 — Foreign Keys

If `customer_id` does not exist, which constraint blocks creating an invalid order?

**Answer:** `FOREIGN KEY` from `orders.customer_id` to `customers.customer_id`.

### Exercise 4 — Valid Quantities

Why does `quantity` need both `NOT NULL` and `CHECK (quantity > 0)`?

**Answer:** `NOT NULL` forbids missing quantities; `CHECK` forbids zero or negative quantities.

### Exercise 5 — Inventory

Why does `inventory.quantity_on_hand` still need a non-negative `CHECK` even when the function checks stock?

**Answer:** Constraints protect the database across every write path, including scripts or other applications bypassing the ordering function.

### Exercise 6 — `FOR UPDATE`

Two orders both try to buy 6 units when stock is 8. How does `FOR UPDATE` help?

**Answer:** One transaction locks the inventory row first; the second waits and reads the post-commit reduced stock, preventing both from overselling.

### Exercise 7 — Ordered Locking

Why does the function lock SKUs in ascending order?

**Answer:** Acquiring multiple locks in a consistent order reduces the risk of deadlocks caused by opposing lock acquisition orders.

### Exercise 8 — Idempotency

A client resends the same request key and payload after a timeout. What must the system do?

**Answer:** Return the previously created `order_id` without inserting a new order/items/movements or deducting stock again.

### Exercise 9 — Key Reuse

Same request key with a different quantity. Should the old order be returned?

**Answer:** No. Raise a conflict error because one idempotency key represents a single logical payload.

### Exercise 10 — Rollback

The function already executed `INSERT INTO orders` and then discovered insufficient stock. Why is the order absent after rollback?

**Answer:** `INSERT` and validation run inside the same transaction; the exception fails the statement and rolls back the transaction, discarding uncommitted rows.

### Exercise 11 — Inventory Movements

Why record negative `quantity_change` on a sale?

**Answer:** Movements express the direction of stock change. Negative values indicate stock deductions; restocks record positive values.

### Exercise 12 — Reconciliation

What should `orders.total_amount` be reconciled against?

**Answer:** The sum of `quantity * unit_price` across `order_items`, rounded according to the chosen currency rules.

### Exercise 13 — `SQLSTATE 40001`

When receiving a serialization failure, should you rerun only the inventory `UPDATE`?

**Answer:** No. Roll back and retry the entire transaction so all steps execute in one consistent attempt.

### Exercise 14 — Deadlocks

Two transactions lock SKUs in opposite orders. What error can occur?

**Answer:** A deadlock, causing PostgreSQL to abort one transaction. The application must catch the error and retry the full transaction.

### Exercise 15 — `JSONB` Requests

Why can `request_items` use `JSONB` while `order_items` remains a relational table?

**Answer:** `JSONB` works well as an input payload format and for idempotency comparison; relational tables enforce `FK`, `UNIQUE`, data types, and per-line querying.

### Exercise 16 — `ON DELETE`

Should you delete a product still referenced by `order_items`?

**Answer:** In this lab, `ON DELETE RESTRICT` blocks that to protect order history.

### Exercise 17 — Failed Transactions

After a statement errors inside an explicit transaction, why are `ROLLBACK` or `ROLLBACK TO SAVEPOINT` required?

**Answer:** PostgreSQL marks the transaction as aborted; subsequent statements cannot proceed normally until rolled back.

### Exercise 18 — Cancelling Orders

Should old `inventory_movements` be deleted when a customer cancels an order?

**Answer:** No. Record compensating movements and transition order status per business rules to preserve the audit trail.

### Exercise 19 — Reserving Stock

If payment happens asynchronously, what issue arises from deducting physical stock immediately?

**Answer:** Unpaid orders would already show deducted physical stock. A `reserved`/`available` model with a release workflow on payment failure or expiration may be needed.

### Exercise 20 — Final Verification

Name four invariants to check after completing the lab.

**Answer:** Non-negative inventory; every confirmed order has line items; order total matches line item sum; every order line has a corresponding negative `sale` inventory movement.

## 27. Practice Completion Checklist

1. Have the lab schema and properly related tables been created?
2. Are PK, FK, `UNIQUE`, `CHECK`, and `NOT NULL` working?
3. Have seeded customer, product, and inventory records been verified?
4. Does every request have a unique key and valid payload?
5. Are quantities positive and SKUs existing/active?
6. Does the function lock `products` and `inventory` in a stable order?
7. Are prices fetched from the database and snapshotted into `order_items`?
8. Are all `order_items` rows written inside the transaction?
9. Was inventory deducted by the exact right amount?
10. Does every sold line have a corresponding inventory movement?
11. Does `orders.total_amount` match the sum of line items?
12. Does the order transition to `confirmed` only after all steps succeed?
13. Does retrying with the same key return the existing order without deducting stock again?
14. Is the same key with a different payload rejected?
15. Does insufficient stock roll back every change?
16. Do two concurrent sessions prevent overselling inventory?
17. Is there a retry flow for deadlocks/serialization failures?
18. Do operational queries have suitable indexes checked with `EXPLAIN`?
19. Is movement history preserved on cancellations or adjustments?
20. Is immediate stock deduction clearly distinguished from pending-payment reservation?

## 28. Core Takeaways

**Creating an order, writing line items, and adjusting inventory form one unified business operation.** Design so all related changes commit together or roll back together.

In PostgreSQL, this exercise uses:

- `PK`/`FK`/`UNIQUE`/`CHECK` to protect structural and data invariants.
- `order_items` to store line items and snapshot prices.
- `inventory_movements` to audit inventory changes.
- `BEGIN`/`COMMIT`/`ROLLBACK` to manage business transaction boundaries.
- `FOR UPDATE` and conditional `UPDATE`s to handle inventory contention.
- Consistent lock ordering to reduce deadlocks.
- `UNIQUE` `request_key` and payload comparison for safe retries.
- Reconciliation queries to prove orders, line items, totals, and inventory are consistent.

Upon completing this lab, you will not only have created a sample order, but also understand how a database coordinates transactions, constraints, and row locks to protect data against failures and concurrent requests.
