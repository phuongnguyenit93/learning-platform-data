# Simulating Mid-Transaction Failures and Two Sessions Updating Data Concurrently

An online store receives two purchase requests almost simultaneously. Both requests read that one item remains in stock. If each request computes the new quantity in application code and overwrites the row, the system can oversell inventory or lose an update.

Another situation occurs when the application deducts inventory and creates an order header, then encounters an error before inserting order line items. If each statement commits individually, the database retains an incomplete order while inventory counts no longer match. When changes sit inside a single transaction, a rollback returns the database to its pre-operation state.

This practical exercise combines relational schemas, keys and constraints, SQL, ACID transactions, error handling, concurrency control, indexes, and data verification. You will simulate a mid-transaction failure, observe two sessions modifying the same account simultaneously, and compare blind overwrites against atomic updates, pessimistic locking, and optimistic version checks.

This lesson belongs to the **Integrated Exercises** chapter of the `DATABASE_FUNDAMENTALS` module. The illustrative environment uses PostgreSQL and two independent SQL sessions. Monitoring syntax or certain transaction details may differ across DBMSs; the goal is to understand the behavior and verify it on your target engine.

## 1. Practice Objectives

After this lesson, you will be able to:

- Create a small schema with primary keys, foreign keys, unique keys, check constraints, and indexes.
- Explain why changes belonging to a single business operation must share one transaction.
- Trigger a constraint error intentionally and observe transaction abortion.
- Use `ROLLBACK` to guarantee no partial changes remain.
- Distinguish pre-`COMMIT` errors from scenarios where the client disconnects after sending `COMMIT`.
- Reproduce a lost update using two independent sessions.
- Fix lost updates via atomic `UPDATE`, `SELECT ... FOR UPDATE`, or optimistic version checks.
- Verify invariants with validation queries after every experiment.
- Use an idempotency key to look up requests with ambiguous commit outcomes.
- Explain the roles of transaction snapshots, inventory logs, and read models in the overall architecture.

## 2. Scenario and Invariants to Uphold

We simulate a store with customers, products, orders, order items, inventory movement history, and accounts.

Business rules:

1. Inventory stock quantity must never be negative.
2. Every order must belong to an existing customer.
3. Every order item must belong to an existing order and an existing product.
4. Ordered quantity must be greater than 0.
5. Price at purchase time must be preserved in the order item so history does not change on catalog updates.
6. Each checkout attempt has a unique idempotency key.
7. Deducting stock, creating the order, creating line items, and recording stock movements must succeed together or abort together.
8. A balance deduction must never overwrite changes committed by another session.
9. After every experiment, balances and inventory must satisfy all invariants.

### 2.1. Component Diagram

```mermaid
flowchart TD
    A["Checkout application"] --> B["Transaction"]
    B --> C["Products / stock"]
    B --> D["Orders"]
    B --> E["Order items"]
    B --> F["Inventory movements"]
    G["Session A"] --> H["Accounts"]
    I["Session B"] --> H
    J["Constraints / locks / version"] -.-> B
    J -.-> H
    K["Read model / reports"] -.-> D
    K -.-> E
```

### 2.2. Distinguishing Source Data and Snapshots

- `products` holds current name, price, and stock quantity.
- `orders` holds transaction status and total amount.
- `order_items` stores snapshot product name and unit price at purchase time.
- `inventory_movements` records stock increase/decrease history.
- `accounts` is used specifically for concurrency experiments.

Name/price snapshots inside an order item are not a current-state copy to keep in sync. They record the terms accepted for that specific transaction.

## 3. Setting Up the PostgreSQL Environment

Use a dedicated test database or authorized practice schema. Never run scripts on a production database or a schema holding real data. The script creates a new schema named `db_lab`; if that name already exists and does not belong to your lab, pick a fresh schema name of your own.

Open two independent SQL windows or tabs, named **Session A** and **Session B**. Both windows must connect to the exact same test database. Keep both windows open to observe locks and waits.

You need privileges to create schemas, tables, and indexes in the test database. Superuser privileges are not required.

## 4. Creating the Schema, Tables, and Constraints

Run the structure creation script once in one session:

```sql
CREATE SCHEMA db_lab;

CREATE TABLE db_lab.customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(160) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE db_lab.products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(160) NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    currency_code CHAR(3) NOT NULL,
    stock_qty INTEGER NOT NULL
        CHECK (stock_qty >= 0),
    version INTEGER NOT NULL DEFAULT 1
        CHECK (version > 0)
);

CREATE TABLE db_lab.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES db_lab.customers(customer_id),
    status VARCHAR(20) NOT NULL
        CHECK (status IN (
            'PENDING', 'CONFIRMED', 'CANCELLED'
        )),
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    idempotency_key VARCHAR(100) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE db_lab.order_items (
    order_item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES db_lab.orders(order_id),
    product_id BIGINT NOT NULL
        REFERENCES db_lab.products(product_id),
    product_name_snapshot VARCHAR(160) NOT NULL,
    unit_price_snapshot NUMERIC(14, 2) NOT NULL
        CHECK (unit_price_snapshot >= 0),
    currency_code CHAR(3) NOT NULL,
    quantity INTEGER NOT NULL
        CHECK (quantity > 0),
    line_total NUMERIC(14, 2) NOT NULL
        CHECK (line_total >= 0)
);

CREATE TABLE db_lab.inventory_movements (
    movement_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES db_lab.orders(order_id),
    product_id BIGINT NOT NULL
        REFERENCES db_lab.products(product_id),
    quantity_delta INTEGER NOT NULL
        CHECK (quantity_delta <> 0),
    reason VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE db_lab.accounts (
    account_id BIGINT PRIMARY KEY,
    owner_name VARCHAR(120) NOT NULL,
    balance NUMERIC(14, 2) NOT NULL
        CHECK (balance >= 0),
    version INTEGER NOT NULL DEFAULT 1
        CHECK (version > 0)
);
```

### 4.1. Why Are These Constraints Here?

| Component | Constraint | Role |
|---|---|---|
| `customers` | `PRIMARY KEY` | Customer identifier |
| `products` | `PRIMARY KEY`, `UNIQUE(sku)` | Product identifier and prevents duplicate SKUs |
| `products` | `CHECK` price/stock/version | Blocks negative prices, negative stock, and invalid versions |
| `orders` | `FOREIGN KEY`, `CHECK` status | Protects relationships and valid status domain |
| `orders` | `UNIQUE(idempotency_key)` | Prevents the same operation key from creating multiple orders |
| `order_items` | `FOREIGN KEY`, `CHECK` quantity/amount | Protects relationships and line item amounts |
| `inventory_movements` | `FOREIGN KEY`, `CHECK` quantity_delta | Ties movement history to orders and products |
| `accounts` | `CHECK(balance >= 0)` | Prevents negative balances |

Row-level `CHECK` constraints cannot automatically compare the sum of all order items against `orders.total_amount`. That cross-row rule must be guarded inside the transaction and verified via reconciliation queries, or enforced with triggers/constraint triggers per design.

### 4.2. Creating Indexes for Common Access Paths

Primary keys and unique constraints automatically create supporting indexes in PostgreSQL. Foreign keys on the referencing table do not automatically generate indexes. Add indexes for looking up orders by customer, lines by order, and movement history by product:

```sql
CREATE INDEX idx_orders_customer_created
    ON db_lab.orders(customer_id, created_at DESC);

CREATE INDEX idx_order_items_order
    ON db_lab.order_items(order_id);

CREATE INDEX idx_order_items_product
    ON db_lab.order_items(product_id);

CREATE INDEX idx_inventory_movements_product_created
    ON db_lab.inventory_movements(product_id, created_at DESC);
```

Indexes speed up reads and referential checks while adding write and storage overhead. Do not create indexes on every column mechanically.

## 5. Loading Sample Data and Initial Verification

```sql
INSERT INTO db_lab.customers (customer_id, full_name)
VALUES
    (1, 'Nguyen An'),
    (2, 'Tran Binh');

INSERT INTO db_lab.products (
    product_id, sku, product_name, unit_price,
    currency_code, stock_qty
)
VALUES
    (101, 'KB-101', 'Ban phim co', 100000.00, 'VND', 5),
    (102, 'MS-102', 'Chuot khong day', 250000.00, 'VND', 8);

INSERT INTO db_lab.accounts (
    account_id, owner_name, balance, version
)
VALUES
    (201, 'Tai khoan A', 1000.00, 1);
```

Verify:

```sql
SELECT * FROM db_lab.customers ORDER BY customer_id;
SELECT product_id, sku, stock_qty, version
FROM db_lab.products
ORDER BY product_id;
SELECT * FROM db_lab.accounts;
```

Initial state must show product `101` with `stock_qty = 5` and account `201` with balance `1,000`.

If re-running on the same schema, `INSERT` statements may report duplicate key errors. That indicates sample data is already loaded; avoid dropping the schema or resetting data unexpectedly just to make the script rerun.

## 6. Experiment 1: Mid-Transaction Failure and Rollback

The goal is to prove multiple related changes must succeed together or cancel together.

### 6.1. Start Transaction and Deduct Stock

In Session A, run:

```sql
BEGIN;

UPDATE db_lab.products
SET stock_qty = stock_qty - 2,
    version = version + 1
WHERE product_id = 101
  AND stock_qty >= 2
RETURNING product_id, stock_qty, version;
```

Expected output: one row with `stock_qty = 3` and `version = 2`. The condition `stock_qty >= 2` ensures no deduction happens if stock is insufficient.

If `UPDATE` returns 0 rows, halt the business flow and run `ROLLBACK`; do not proceed to create the order.

### 6.2. Create the Order in the Same Transaction

Continue in Session A:

```sql
INSERT INTO db_lab.orders (
    order_id, customer_id, status, total_amount, idempotency_key
)
VALUES (
    9001, 1, 'CONFIRMED', 200000.00, 'checkout-fail-9001'
);
```

At this point, both the inventory update and the new order exist only within the uncommitted transaction.

### 6.3. Intentionally Violate a Foreign Key

Run the following statement. `product_id = 999` does not exist:

```sql
INSERT INTO db_lab.order_items (
    order_item_id, order_id, product_id,
    product_name_snapshot, unit_price_snapshot,
    currency_code, quantity, line_total
)
VALUES (
    9101, 9001, 999,
    'San pham khong ton tai', 100000.00,
    'VND', 2, 200000.00
);
```

PostgreSQL returns a foreign key error. The current transaction enters an aborted state; further statements inside this transaction will fail until rolled back.

### 6.4. Roll Back Everything

In Session A, run:

```sql
ROLLBACK;
```

Then verify in Session A or Session B:

```sql
SELECT product_id, stock_qty, version
FROM db_lab.products
WHERE product_id = 101;

SELECT *
FROM db_lab.orders
WHERE order_id = 9001;

SELECT *
FROM db_lab.order_items
WHERE order_id = 9001;
```

Expected results:

- Product `101` still has `stock_qty = 5` and `version = 1`.
- Order `9001` does not exist.
- Order item `9101` does not exist.

The error occurred after executing `UPDATE` and `INSERT` into `orders`, yet `ROLLBACK` undid all changes within the transaction. This demonstrates atomicity.

### 6.5. Why Not Commit Each Statement Separately?

If stock deduction committed first and order creation committed separately, a failure at the order item step would leave reduced stock with no complete transaction. The application would have to write compensating logic, which itself could fail mid-way.

Placing all changes that must hold together inside one transaction lets the DBMS handle rollback consistently. However, a transaction only covers participants managed by that transaction manager; it cannot automatically roll back emails, payment API calls, or already published external messages.

## 7. Experiment 2: Executing a Successful Checkout

Now perform a valid transaction using a different ID and a new idempotency key.

```sql
BEGIN;

UPDATE db_lab.products
SET stock_qty = stock_qty - 2,
    version = version + 1
WHERE product_id = 101
  AND stock_qty >= 2
RETURNING product_id, stock_qty, version;

INSERT INTO db_lab.orders (
    order_id, customer_id, status, total_amount, idempotency_key
)
VALUES (
    9002, 1, 'CONFIRMED', 200000.00, 'checkout-success-9002'
);

INSERT INTO db_lab.order_items (
    order_item_id, order_id, product_id,
    product_name_snapshot, unit_price_snapshot,
    currency_code, quantity, line_total
)
VALUES (
    9102, 9002, 101,
    'Ban phim co', 100000.00,
    'VND', 2, 200000.00
);

INSERT INTO db_lab.inventory_movements (
    movement_id, order_id, product_id, quantity_delta, reason
)
VALUES (
    9202, 9002, 101, -2, 'ORDER_CONFIRMED'
);

COMMIT;
```

Before `COMMIT`, verify `UPDATE` returned exactly one row. In application code, if zero rows were updated, roll back and return an out-of-stock or conflict error; never proceed to insert the order.

Verify the outcome:

```sql
SELECT product_id, stock_qty, version
FROM db_lab.products
WHERE product_id = 101;

SELECT
    o.order_id,
    o.status,
    o.total_amount,
    o.idempotency_key,
    i.product_name_snapshot,
    i.unit_price_snapshot,
    i.quantity,
    i.line_total
FROM db_lab.orders AS o
JOIN db_lab.order_items AS i
    ON i.order_id = o.order_id
WHERE o.order_id = 9002;

SELECT *
FROM db_lab.inventory_movements
WHERE order_id = 9002;
```

Expected outcome: stock remaining is `3`, with one order, one order item, and one inventory movement. The snapshot price remains `100,000` VND even if the catalog price changes later.

## 8. Checking Invariants After Transactions

A successful transaction does not mean cross-table rules are automatically verified. Run the following reconciliation queries.

### 8.1. Order Total vs. Sum of Lines

```sql
SELECT
    o.order_id,
    o.total_amount,
    COALESCE(SUM(i.line_total), 0) AS calculated_total
FROM db_lab.orders AS o
LEFT JOIN db_lab.order_items AS i
    ON i.order_id = o.order_id
GROUP BY o.order_id, o.total_amount
HAVING o.total_amount <> COALESCE(SUM(i.line_total), 0);
```

An empty result means no order total disagrees with its lines under this lab's simplified formula. Real systems must also account for taxes, fees, discounts, and rounding rules.

### 8.2. Reconciling Inventory Against Movements

```sql
SELECT
    p.product_id,
    p.stock_qty,
    5 + COALESCE(SUM(m.quantity_delta), 0) AS expected_stock_from_lab
FROM db_lab.products AS p
LEFT JOIN db_lab.inventory_movements AS m
    ON m.product_id = p.product_id
WHERE p.product_id = 101
GROUP BY p.product_id, p.stock_qty;
```

With the lab seed data, initial stock was `5` and order `9002` moved `-2`, so expected stock is `3`. In production systems, use full opening balances/ledgers, adjustments, restocks, cancellations, and all movement types rather than hardcoding `5`.

### 8.3. Checking for Constraint-Violating Data

```sql
SELECT product_id, stock_qty
FROM db_lab.products
WHERE stock_qty < 0;

SELECT account_id, balance
FROM db_lab.accounts
WHERE balance < 0;
```

Both queries must return 0 rows. Constraints remain the database safeguard; profiling queries provide operational evidence and help inspect legacy data imported from external sources.

## 9. Experiment 3: Lost Update with Two Sessions

Now switch to account `201`. Two users both read balance `1,000`. Session A wants to subtract `100`; Session B wants to subtract `200`. If each session computes the new balance from the value it read and writes it back, one update can be lost.

Reset the account to test state before starting:

```sql
UPDATE db_lab.accounts
SET balance = 1000.00, version = 1
WHERE account_id = 201;
```

### 9.1. Two-Session Execution Schedule

Follow the exact order below; do not run everything in a single window.

| Step | Session A | Session B |
|---|---|---|
| 1 | `BEGIN;` | |
| 2 | `SELECT balance ... → 1.000` | |
| 3 | | `BEGIN;` |
| 4 | | `SELECT balance ... → 1.000` |
| 5 | `UPDATE balance = 900 WHERE account_id = 201;` | |
| 6 | `COMMIT;` | |
| 7 | | `UPDATE balance = 800 WHERE account_id = 201;` |
| 8 | | `COMMIT;` |

At step 7, Session B uses the new value `800` calculated from its stale read `1,000`. It overwrites Session A's `900`.

### 9.2. Observing the Outcome

```sql
SELECT account_id, balance
FROM db_lab.accounts
WHERE account_id = 201;
```

The result is `800`. If both withdrawals succeeded, the correct balance must be `1,000 - 100 - 200 = 700`. Seeing `800` proves A's deduction of `100` was overwritten.

This is a lost update caused by application read-modify-write without version protection or proper locking. Each `UPDATE` individually was atomic; the bug occurred because B computed its write value from a stale read.

## 10. Fixing Lost Updates with Atomic `UPDATE`

Instead of reading a balance, computing the new value in application code, and writing an absolute number, let the database apply arithmetic directly against the current stored value.

Reset:

```sql
UPDATE db_lab.accounts
SET balance = 1000.00, version = 1
WHERE account_id = 201;
```

Session A:

```sql
BEGIN;

UPDATE db_lab.accounts
SET balance = balance - 100.00,
    version = version + 1
WHERE account_id = 201
  AND balance >= 100.00
RETURNING balance, version;

COMMIT;
```

Session B does the same with `200`:

```sql
BEGIN;

UPDATE db_lab.accounts
SET balance = balance - 200.00,
    version = version + 1
WHERE account_id = 201
  AND balance >= 200.00
RETURNING balance, version;

COMMIT;
```

You can run both blocks nearly simultaneously in the two sessions. PostgreSQL locks the row being updated; one `UPDATE` waits for the other. Under Read Committed, after waiting, the `WHERE` predicate is re-evaluated against the latest committed row version. Both deductions apply sequentially rather than overwriting from a stale balance.

Verify:

```sql
SELECT balance, version
FROM db_lab.accounts
WHERE account_id = 201;
```

If both transactions qualify, expected balance is `700`. If balance is insufficient for one transaction, its `UPDATE` returns 0 rows; the application must detect this and return a business error rather than treating 0 rows as success.

## 11. Fixing Lost Updates with Pessimistic Locking

Another approach is locking the row before reading and calculating. The session holds the lock until `COMMIT` or `ROLLBACK`.

Reset the account to `1,000` before testing:

```sql
UPDATE db_lab.accounts
SET balance = 1000.00, version = 1
WHERE account_id = 201;
```

Session A:

```sql
BEGIN;

SELECT balance
FROM db_lab.accounts
WHERE account_id = 201
FOR UPDATE;
```

Keep transaction A open. In Session B, run:

```sql
BEGIN;

SELECT balance
FROM db_lab.accounts
WHERE account_id = 201
FOR UPDATE;
```

Session B waits because Session A holds the row lock. Return to Session A and update:

```sql
UPDATE db_lab.accounts
SET balance = balance - 100.00,
    version = version + 1
WHERE account_id = 201
  AND balance >= 100.00;

COMMIT;
```

Once A commits, B's `SELECT ... FOR UPDATE` unblocks. In PostgreSQL Read Committed, B locks and receives the newly committed row version after waiting; inspect the returned balance and decide whether subtracting `200` is still allowed.

If B qualifies:

```sql
UPDATE db_lab.accounts
SET balance = balance - 200.00,
    version = version + 1
WHERE account_id = 201
  AND balance >= 200.00;

COMMIT;
```

Pessimistic locking fits when you must read and decide on the same row while blocking other sessions from modifying it. In return, other sessions must wait; longer transactions cause greater blocking. Always keep transactions short and configure sensible timeouts.

## 12. Fixing Lost Updates with Optimistic Locking / Version

When contention is low and holding locks while the application processes logic is undesirable, use a `version` column. Every update verifies that `version` still matches what was read.

Reset:

```sql
UPDATE db_lab.accounts
SET balance = 1000.00, version = 1
WHERE account_id = 201;
```

Both Session A and Session B read:

```sql
SELECT balance, version
FROM db_lab.accounts
WHERE account_id = 201;
```

Suppose both receive balance `1,000` and version `1`.

Session A updates:

```sql
UPDATE db_lab.accounts
SET balance = 900.00,
    version = version + 1
WHERE account_id = 201
  AND version = 1
RETURNING balance, version;
```

A receives one row with balance `900`, version `2`, and commits if inside a transaction.

Session B tries updating from the stale version:

```sql
UPDATE db_lab.accounts
SET balance = 800.00,
    version = version + 1
WHERE account_id = 201
  AND version = 1
RETURNING balance, version;
```

B gets 0 rows because the current version is no longer `1`. This is a conflict to handle, not a successful update. B must reload the data, recompute per business rules, and either retry with a cap or return a conflict to the user.

Optimistic locking prevents silent overwrites; it does not decide how to resolve business conflicts by itself.

## 13. Comparing the Three Concurrency Approaches

| Approach | Protection Mechanism | Best Suited When | Cost / Risk |
|---|---|---|---|
| Atomic `UPDATE` | Computes directly on current value inside DBMS | Simple updates like incrementing/decrementing quantities | Needs `WHERE` predicates and row-count checks |
| Pessimistic lock | Locks row before reading/computing | High contention or read-then-decide flows | Blocking, deadlocks if locking multiple rows inconsistently |
| Optimistic version | Updates only if `version` is unchanged | Low contention, avoiding long-held locks | Conflicts/retries; app must handle 0-row updates |

No single method is optimal for every scenario. Choose based on invariants, contention frequency, transaction duration, and retry capability.

## 14. Additional Experiment: Two Sessions Competing for the Last Item

Reset stock of product `102` to `1`:

```sql
UPDATE db_lab.products
SET stock_qty = 1, version = version + 1
WHERE product_id = 102;
```

Both sessions execute the operation to reserve one unit:

```sql
UPDATE db_lab.products
SET stock_qty = stock_qty - 1,
    version = version + 1
WHERE product_id = 102
  AND stock_qty >= 1
RETURNING stock_qty, version;
```

Each session may proceed to create the reservation/order only if `UPDATE` returns exactly one row. One session succeeds; the other waits and then gets 0 rows because stock is exhausted.

This conditional update pattern enforces the "never oversell inventory" invariant right at the database. If you merely `SELECT` stock first and then run an unconditional `UPDATE`, two requests could both see `1` and both confirm the sale.

After testing, if no actual order was created, restore lab data:

```sql
UPDATE db_lab.products
SET stock_qty = 1, version = version + 1
WHERE product_id = 102;
```

Reset only once you are certain no lab transaction is still active.

## 15. Handling Timeouts and Ambiguous `COMMIT` Outcomes

Distinguish two cases:

- **Error occurs before `COMMIT` while connected:** the application can `ROLLBACK`; the DBMS discards uncommitted changes when the transaction ends.
- **Client loses connection right after sending `COMMIT`:** the client does not know whether the DBMS processed `COMMIT`. Never assume the transaction rolled back.

In the lab schema, `orders.idempotency_key` is unique. If a checkout request times out after sending `COMMIT`, query using the same key:

```sql
SELECT order_id, status, total_amount, created_at
FROM db_lab.orders
WHERE idempotency_key = 'checkout-success-9002';
```

If found, return the recorded result. If not found, check processing state and retry with the exact same operation key per the idempotency contract. Never generate a new key for the same intent solely because the client missed a response.

The unique constraint is the final safeguard preventing two orders from sharing one key. The application must handle duplicate-key conflicts by looking up the existing outcome.

## 16. Inspecting Blocked Transactions and Sessions

In a session, inspect open transactions and current queries via:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query_start,
    now() - xact_start AS transaction_age,
    left(query, 120) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
```

To see direct blockers:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocker.pid AS blocker_pid,
    blocked.wait_event_type,
    blocked.wait_event,
    now() - blocked.query_start AS blocked_age
FROM pg_stat_activity AS blocked
JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
    ON true
JOIN pg_stat_activity AS blocker
    ON blocker.pid = p.blocker_pid;
```

When Session B waits on a row lock during the pessimistic locking experiment, these views reveal the waiting and blocking sessions. Visibility into other sessions' query text depends on monitoring privileges. Never terminate sessions just to advance the lab; return to the session holding the transaction and `COMMIT` or `ROLLBACK` properly.

## 17. Checking Indexes and Query Paths

After creating order `9002`, inspect query plans:

```sql
EXPLAIN
SELECT order_id, created_at, status
FROM db_lab.orders
WHERE customer_id = 1
ORDER BY created_at DESC;
```

Inspect the order items query:

```sql
EXPLAIN
SELECT order_item_id, product_name_snapshot, quantity, line_total
FROM db_lab.order_items
WHERE order_id = 9002;
```

`EXPLAIN` shows how the planner expects to access data. On tiny lab tables, PostgreSQL may pick a sequential scan even when indexes exist; that alone does not prove an index useless. In real environments, evaluate using realistic statistics and workloads while weighing index overhead on `INSERT`/`UPDATE`.

Only use `EXPLAIN ANALYZE` when you understand the statement actually executes. For `SELECT` reads in a lab it is appropriate; never run `EXPLAIN ANALYZE` on data-modifying statements unless you prepared a transaction rollback and understand side effects.

## 18. Extension: Transactions, Events, and Data Warehouses

In real applications, the checkout transaction can also write an outbox event in the same transaction:

- Order is confirmed.
- Order items and inventory movements are recorded.
- An `OrderConfirmed` outbox event is inserted.
- A relay reads the outbox and dispatches messages to other services.

Consumers may receive duplicate or delayed events, requiring event IDs, idempotency, and versioning. Avoid calling external message brokers while holding database transactions open whenever possible.

Warehouses/read models can ingest events asynchronously for reporting. Reporting data may lag per SLA; it never replaces the authoritative source tables when reserving inventory or confirming transactions.

If using NoSQL, look for equivalent primitives such as conditional writes, compare-and-set, version checks, or transactions supported by that engine. Never assume every NoSQL store shares PostgreSQL semantics; read its guarantees and test on the target engine.

## 19. Integrated Exercises and Review Questions

### Exercise 1 — Predicting Rollback

Inside a transaction, the application deducted stock, inserted the order header, and hit a foreign key error on the order item. What should remain after `ROLLBACK`?

**Expected answer:** Zero changes from the transaction remain; stock returns to its original count, and the order header, order item, and inventory movement do not exist.

### Exercise 2 — Insufficient Stock Failure

Conditional `UPDATE` with `stock_qty >= quantity` returns 0 rows. What should the application do?

**Expected answer:** Do not create a confirmed order; roll back any changes already made in the transaction and return an appropriate out-of-stock/conflict error.

### Exercise 3 — Lost Update

Two sessions both read `1,000`. A writes `900`; B writes `800` based on the stale read. Why is `800` wrong if both operations are withdrawals?

**Expected answer:** A's update was overwritten. The correct balance if both withdrawals succeed must be `700`.

### Exercise 4 — Choosing Concurrency Control

An inventory row is frequently updated via simple deductions. Which approach fits best?

**Expected answer:** Atomic conditional `UPDATE` is usually the cleanest choice; check the affected row count and keep the non-negative constraint.

### Exercise 5 — Rare Conflicts

A profile is rarely edited, yet multiple users may open it concurrently for editing. Which approach fits?

**Expected answer:** Optimistic locking with `version`; when `UPDATE` returns 0 rows, reload and prompt conflict resolution.

### Exercise 6 — Multi-Step Transactions

A workflow updates 3 tables in the same database. One step fails mid-way. Why use a transaction?

**Expected answer:** To guarantee atomicity across related changes sharing a boundary; no partial state can commit.

### Exercise 7 — External APIs

A transaction updates an order and then calls a payment gateway taking 10 seconds. What is the risk?

**Expected answer:** Holding connections/locks open for too long increases blocking and timeouts; separate into status workflows, idempotency, and outbox/Saga patterns where needed.

### Exercise 8 — Ambiguous Commit

A client times out immediately after sending `COMMIT`. Should it retry with a brand-new idempotency key?

**Expected answer:** No. Query using the same key to inspect the outcome; retain the operation ID for retries sharing the same intent.

### Exercise 9 — Snapshots

The catalog renames a product after purchase. Why does `order_item` retain `product_name_snapshot`?

**Expected answer:** To accurately reproduce the transaction that occurred, not as a synchronized copy of current state.

### Exercise 10 — Indexes

Why shouldn't you create indexes on every column?

**Expected answer:** Indexes consume storage and slow down `INSERT`/`UPDATE`/`DELETE`; choose them based on queries, joins, sorts, and workload.

## 20. Lab Completion Checklist

- [ ] Schema created in a test database.
- [ ] Primary keys, foreign keys, unique constraints, and check constraints work.
- [ ] Indexes created for identified query paths.
- [ ] Sample data loaded and verified.
- [ ] Mid-transaction foreign key error reproduced.
- [ ] `ROLLBACK` restores inventory and removes partial changes.
- [ ] Valid checkout commits order, item, and inventory movement completely.
- [ ] Reconciliation queries for order totals and inventory run cleanly.
- [ ] Lost update reproduced across two sessions.
- [ ] Atomic `UPDATE` produces correct results when two sessions deduct concurrently.
- [ ] Pessimistic locking demonstrates the second session waiting.
- [ ] Optimistic version check detects conflicting updates.
- [ ] Post-`COMMIT` timeout handled via idempotency key lookup.
- [ ] `EXPLAIN` used to inspect query plans.
- [ ] Zero commands executed against production data.

## 21. Cleaning Up the Lab Environment

Clean up only if `db_lab` was created strictly for this exercise, contains no other data, and has no active lab sessions/transactions. You may keep the schema to review results; if deleting, verify the exact environment and target objects first.

Dropping a schema removes all tables and data inside it, so it is omitted from the default command sequence. In classroom or shared environments, confirm cleanup procedures with an administrator.

## Summary

This exercise simulated two common failure classes in data systems. Mid-transaction failures showed why changes belonging to one business operation must be atomic and protected by constraints. Lost updates showed how two individually valid `UPDATE` statements still produce wrong read-modify-write results under concurrent sessions.

Atomic conditional `UPDATE`, pessimistic locking, and optimistic version checks are three concurrency control strategies with differing trade-offs. Transactions do not manage external side effects; idempotency keys handle retries and ambiguous `COMMIT` states. Snapshots preserve transaction semantics, inventory movements enable reconciliation, and indexes accelerate queries when tailored to workload.

**A reliable data design enforces invariants at the write path, keeps related changes inside transactions, handles concurrency intentionally, and verifies outcomes via queries after every failure scenario.**
