# Savepoints and Partial Rollback

An order placement flow has mandatory steps: create the order, deduct inventory, and insert line items. Afterward, the system tries to add **an optional gift item**. If the gift is out of stock or adding the gift fails, the business still wants to keep the main order as long as all mandatory steps succeeded. How can you cancel just the gift part without cancelling the entire order?

Inside an SQL transaction, a **savepoint** marks an intermediate position. When needed, you can **undo changes made after the savepoint**, retain changes before it, and continue working inside the current transaction. The three core commands are:

- `SAVEPOINT`: creates a savepoint.
- `ROLLBACK TO SAVEPOINT`: returns to the savepoint, undoing work performed after it.
- `RELEASE SAVEPOINT`: discards a savepoint when it is no longer needed.

This lesson belongs to the **Transactions** chapter of the **DATABASE_FUNDAMENTALS** module. It links transactions with SQL, integrity constraints, multi-table updates, concurrent access, and database operations. The goal is to know **when partial rollback makes sense, what remains inside the transaction, and why a savepoint is neither an independent transaction nor a mini-commit**.

## 1. Reviewing Transactions Before Using Savepoints

A **transaction** is a unit of work consisting of one or more data statements managed by the DBMS under consistency and atomicity rules. Two common terminating commands are:

```sql
COMMIT;
ROLLBACK;
```

- `COMMIT` confirms the current transaction's changes per DBMS mechanics.
- `ROLLBACK` cancels uncommitted changes of the current transaction.

### 1.1. Example: Money Transfer Must Succeed on Both Sides

Suppose a minimal accounts table exists and account A transfers 500,000 VND to account B:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(14, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (account_id, balance)
VALUES (1, 1000000), (2, 200000);
```

We must debit A and credit B as a single unit of work:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 1
  AND balance >= 500000;

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 2;

COMMIT;
```

This is only an **illustrative skeleton**, not a complete money transfer workflow: the application must also verify the updated row counts on both statements, confirm the destination account exists, handle concurrency, and roll back the entire transaction if a mandatory step fails. If A was debited yet B could not be credited, the partial state must never be committed.

### 1.2. ACID Is the Foundation; Savepoint Is an In-Transaction Tool

| Property | Brief Meaning | Relation to Savepoints |
| --- | --- | --- |
| **Atomicity** | A transaction is confirmed or cancelled as a transactional unit. | Savepoints let you discard a segment of work and continue the transaction; ultimately the outer transaction still commits or rolls back. |
| **Consistency** | A valid transaction moves data from a valid state to another valid state under enforced constraints. | Savepoints do not exempt statements from PK, FK, CHECK, or business rules. |
| **Isolation** | Concurrent transactions observe/coordinate per DBMS isolation level. | Savepoints do not create a new isolation level and do not replace locks or concurrency control. |
| **Durability** | Committed changes are protected per system durability guarantees. | Creating or releasing a savepoint does not make any change durable like commit does. |

**Key point:** a savepoint is a marker *inside* a transaction. It does not alter the principle that the final result still belongs to one outer transaction that either commits or rolls back as a whole.

## 2. How SAVEPOINT, ROLLBACK TO, and RELEASE Work

Common syntax pattern in PostgreSQL:

```sql
BEGIN;

-- Mandatory operations before the savepoint
SAVEPOINT optional_step;

-- Optional operations after the savepoint
ROLLBACK TO SAVEPOINT optional_step;

-- Or if keeping the optional part:
RELEASE SAVEPOINT optional_step;

COMMIT;
```

The three commands have distinct meanings:

| Command | Effect | What It Does Not Mean |
| --- | --- | --- |
| `SAVEPOINT name` | Marks the current position inside the transaction. | Does not commit preceding changes. |
| `ROLLBACK TO SAVEPOINT name` | Undoes changes made after the savepoint, keeping the transaction open. | Does not roll back the entire transaction and does not commit work before the savepoint. |
| `RELEASE SAVEPOINT name` | Removes the savepoint and any savepoints created after it per DBMS rules; changes stay in the outer transaction. | Does not commit and does not undo changes. |

### 2.1. Timeline Diagram

```mermaid
flowchart TD
    A["BEGIN"] --> B["Mandatory change A"]
    B --> C["SAVEPOINT s1"]
    C --> D["Optional change B"]
    D --> E{"Keep B?"}
    E -->|Yes| F["RELEASE s1 or continue"]
    E -->|No| G["ROLLBACK TO s1"]
    F --> H["Remaining steps"]
    G --> H
    H --> I{"Overall transaction outcome"}
    I -->|Valid| J["COMMIT"]
    I -->|Cannot continue| K["Full ROLLBACK"]
```

If taking the `ROLLBACK TO s1` branch, part A before the savepoint remains inside the transaction while part B after the savepoint is cancelled. Afterward, the application must still decide whether to proceed and `COMMIT` or cancel everything via `ROLLBACK`.

### 2.2. Savepoints Are Not Independent Nested Transactions

A transaction may have multiple savepoints, yet they **are not sub-transactions that can commit independently**:

- You cannot commit just the part before or after a savepoint.
- `RELEASE SAVEPOINT` does not turn changes into committed data.
- If the outer transaction executes `ROLLBACK`, all uncommitted changes—including retained work before and after savepoints—are discarded.
- Savepoints do not persist after the transaction ends.

Example:

```sql
BEGIN;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 7 AND stock_qty >= 1;
SAVEPOINT s1;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 8 AND stock_qty >= 1;
RELEASE SAVEPOINT s1;
ROLLBACK;
```

The final outcome of the transaction is **both updates are discarded**. `RELEASE` only removes marker `s1`; it does not shield the inventory updates from the final `ROLLBACK`.

## 3. Running Example: Placing an Order With an Optional Gift

Let's build a simple example showing when savepoints help in a flow consisting of:

1. Create the order.
2. Deduct stock of the purchased product.
3. Insert the mandatory order line item.
4. Attempt to allocate an additional gift item.
5. If the gift step fails, discard only the gift part and still confirm the main order.

**Crucial business assumption:** the gift is merely an optional perk. The main order remains valid without the gift. If the gift is a mandatory condition of the order, the entire transaction must roll back instead of keeping an order missing the gift.

### 3.1. Practice Schema

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0)
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_status VARCHAR(20) NOT NULL
        CHECK (order_status IN ('draft', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES inventory(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Constraints:

- `inventory.stock_qty` cannot be negative.
- Each order has primary key `order_id`.
- `order_items` has composite primary key `(order_id, line_no)`.
- Every line must reference a real order and product.
- Quantity must be positive, unit price non-negative.

### 3.2. Initial Data

```sql
INSERT INTO inventory (product_id, product_name, stock_qty)
VALUES
    (7, 'Keyboard', 10),
    (8, 'Mouse', 5),
    (99, 'Gift Bag', 0);
```

| product_id | product_name | stock_qty |
| ---: | --- | ---: |
| 7 | Keyboard | 10 |
| 8 | Mouse | 5 |
| 99 | Gift Bag | 0 |

We will create `order_id = 5001` purchasing two keyboards. Product 99 is an optional gift currently out of stock.

## 4. Creating a Savepoint After Mandatory Steps

First, create the order, reserve the main item, and insert the main line item. Only after mandatory steps succeed do we create the savepoint for the optional part:

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, order_status)
VALUES (5001, 42, 'draft');

UPDATE inventory
SET stock_qty = stock_qty - 2
WHERE product_id = 7
  AND stock_qty >= 2;

-- Application must confirm the UPDATE affected exactly 1 row.

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price
)
VALUES (5001, 1, 7, 2, 450000.00);

SAVEPOINT optional_gift;
```

At this point:

- Order 5001 has been created, still in `draft` status.
- Keyboard stock dropped from 10 to 8.
- The main line item has been written.
- Savepoint `optional_gift` marks where the gift portion begins.

**If two keyboards could not be allocated or the stock update affected 0 rows**, that is a failure in a mandatory step. The application must `ROLLBACK` the entire transaction; it must never continue creating the order as if stock were reserved.

### 4.1. Checking State After Mandatory Steps

In PostgreSQL, you can inspect the rows inside the current transaction:

```sql
SELECT order_id, customer_id, order_status
FROM orders
WHERE order_id = 5001;

SELECT product_id, stock_qty
FROM inventory
WHERE product_id = 7;

SELECT order_id, line_no, product_id, quantity
FROM order_items
WHERE order_id = 5001;
```

Uncommitted changes are visible within the current transaction per DBMS rules. Other transactions do not necessarily see them before commit.

## 5. Undoing Only the Optional Part

Now attempt to allocate one gift bag. Stock for `product_id = 99` is currently 0:

```sql
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 99
  AND stock_qty >= 1;
```

On the sample data, this statement affects **0 rows** due to insufficient stock. This is not necessarily an SQL error; it is the outcome of a conditional check.

If the gift section involved multiple optional operations, an earlier optional operation might have already modified data. We execute:

```sql
ROLLBACK TO SAVEPOINT optional_gift;
```

This returns the transaction to the savepoint, discarding any changes made after it. Creating the order, deducting keyboard stock, and inserting the main line item **remain in the transaction**.

After deciding to omit the gift, discard the savepoint:

```sql
RELEASE SAVEPOINT optional_gift;
```

Then confirm the main order:

```sql
UPDATE orders
SET order_status = 'confirmed'
WHERE order_id = 5001
  AND order_status = 'draft';

COMMIT;
```

### 5.1. Expected Final State

After the transaction commits successfully:

| Object | Outcome |
| --- | --- |
| `orders` | Order 5001 exists, status `confirmed`. |
| `inventory` product 7 | 8 keyboards remaining. |
| `inventory` product 99 | Still 0 gift bags. |
| `order_items` | Main line item for product 7, quantity 2. |
| Gift line item | None. |

**Core point:** undoing the gift step does not discard the main order. However, all retained changes still become durable only after the final `COMMIT`.

## 6. Savepoints Are Useful When a Statement Raises an Error

A major reason to set a savepoint before a risky operation is **recovering transaction state after an error**.

### 6.1. PostgreSQL: Errors Can Put a Transaction Into an Aborted State

In PostgreSQL, if a statement inside a transaction raises an error, the transaction usually transitions to an error (*aborted*) state. Subsequent SQL statements cannot run normally until the transaction is rolled back completely or rolled back to a savepoint created **before the failing statement**.

Example:

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, order_status)
VALUES (5002, 42, 'draft');

UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 7
  AND stock_qty >= 1;

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price
)
VALUES (5002, 1, 7, 1, 450000.00);

SAVEPOINT before_optional_insert;

-- Suppose the following statement violates a constraint and errors.
INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price
)
VALUES (5002, 2, 999999, 1, 0);

-- After the PostgreSQL error, recover to the savepoint:
ROLLBACK TO SAVEPOINT before_optional_insert;

-- Transaction can continue if other conditions remain valid.
RELEASE SAVEPOINT before_optional_insert;
UPDATE orders
SET order_status = 'confirmed'
WHERE order_id = 5002 AND order_status = 'draft';
COMMIT;
```

In this example, order 5002 and the main line item were created before the savepoint. `product_id = 999999` does not exist in `inventory`, so the `FOREIGN KEY` causes the optional `INSERT` to fail. After the error, PostgreSQL refuses to run `COMMIT` as if everything were fine; you must roll back to the marker created before the error or roll back everything. If rolling back to the marker succeeds, the remaining main order can be confirmed and committed per the business assumption.

**Warning:** this SQL snippet demonstrates error recovery in PostgreSQL. In a real application, error-handling code must catch the exception and send `ROLLBACK TO SAVEPOINT` on the **same connection/transaction**. Never let a script blindly keep executing after an error.

### 6.2. Why Must the Savepoint Be Created Before the Risky Operation?

If the `INSERT` above fails and `before_optional_insert` had not been created beforehand, there is no rollback point inside the transaction. In PostgreSQL, once a transaction is aborted, you cannot create a new savepoint with a subsequent statement; a full `ROLLBACK` is required.

Practical rule:

1. Identify a segment of work that may fail without necessarily cancelling the whole transaction.
2. Create the savepoint **right before** that segment.
3. Execute the operations in that segment.
4. If successful, `RELEASE SAVEPOINT` when the marker is no longer needed.
5. If failed, catch the error and `ROLLBACK TO SAVEPOINT`.
6. Continue only if the remaining state still satisfies business logic.

### 6.3. Errors Do Not Behave Identically Across Every DBMS

PostgreSQL typically marks a transaction failed after an SQL error; MySQL/InnoDB rolls back only the statement for some errors and the transaction for others; SQL Server and Oracle have different error-handling semantics. **Never copy error-handling logic from one DBMS to another without verifying post-error transaction state.**

## 7. Multiple Savepoints: Nested Markers

A transaction can mark multiple stages:

```sql
BEGIN;

-- Stage A: create order and main lines
SAVEPOINT after_order;

-- Stage B: add gift
SAVEPOINT after_gift;

-- Stage C: try applying gift wrapping service
SAVEPOINT before_wrapping;

-- If the gift wrapping part fails:
ROLLBACK TO SAVEPOINT after_gift;

-- Continue from the state right after adding the gift.
COMMIT;
```

When rolling back to `after_gift`:

- Changes after `after_gift` are undone.
- `before_wrapping` was created afterward, so it is no longer valid.
- `after_gift` remains usable per PostgreSQL behavior.
- `after_order` precedes the target marker, so it remains intact.

### 7.1. Order Illustration

```mermaid
flowchart TD
    A["BEGIN"] --> B["Change A"]
    B --> C["SAVEPOINT after_order"]
    C --> D["Change B"]
    D --> E["SAVEPOINT after_gift"]
    E --> F["Change C"]
    F --> G["SAVEPOINT before_wrapping"]
    G --> H["Change D"]
    H --> I["ROLLBACK TO after_gift"]
    I --> J["B remains; C and D cancelled"]
    J --> K["after_order and after_gift remain valid"]
```

### 7.2. Which Marker to Roll Back To Depends on What Must Stay

| Rollback Target | Retained Work | Cancelled Work |
| --- | --- | --- |
| `after_order` | Change A | B, C, D |
| `after_gift` | A, B | C, D |
| `before_wrapping` | A, B, C | D |
| Full `ROLLBACK` | Keeps no uncommitted changes | A, B, C, D |

Never pick a savepoint simply because its name sounds right. Identify **exactly which changes must remain** and where the marker was placed.

## 8. RELEASE SAVEPOINT Is Not COMMIT

This is a common misconception.

```sql
BEGIN;
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 7;

SAVEPOINT s1;
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 8;

RELEASE SAVEPOINT s1;

ROLLBACK;
```

Final result: both uncommitted inventory changes are discarded. `RELEASE` only deletes marker `s1`; it does not commit product 8's update.

### 8.1. Comparing Commands

| Command | Discards Changes After Marker? | Deletes Marker? | Ends Transaction? |
| --- | --- | --- | --- |
| `ROLLBACK TO SAVEPOINT s1` | Yes, after s1 | In PostgreSQL, s1 stays; markers after it are destroyed. | No |
| `RELEASE SAVEPOINT s1` | No | Yes; in PostgreSQL, markers after s1 are also destroyed. | No |
| `COMMIT` | No; remaining changes are committed | All savepoints leave scope | Yes |
| `ROLLBACK` | Discards all uncommitted changes | All savepoints leave scope | Yes |

A released savepoint **cannot be reused** by that name in the current transaction unless a new savepoint with that name is created. Details on duplicate names and stacked markers vary across DBMSs; use distinct, descriptive names and avoid unnecessary reuse.

## 9. Savepoints, Locks, and Concurrency

Savepoints do not isolate a transaction into an independent concurrency zone. They do not block another transaction from reading/writing under the active isolation level, and they do not automatically solve lost updates, deadlocks, or business rule violations.

### 9.1. Not a Data Locking Mechanism

Example:

```sql
BEGIN;
SAVEPOINT before_stock_change;
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 7 AND stock_qty >= 1;
ROLLBACK TO SAVEPOINT before_stock_change;
COMMIT;
```

The savepoint cancels the uncommitted stock update after the marker. It is not a command to lock the product; row-locking and read visibility remain governed by SQL statements, isolation levels, and the DBMS.

### 9.2. Partial Rollback Does Not Undo External Side Effects

Suppose after a savepoint, the application:

1. Writes a change to the DB.
2. Sends a confirmation email.
3. Calls a shipping carrier API.
4. Then executes `ROLLBACK TO SAVEPOINT`.

Rollback can only undo **changes belonging to the database transaction**. It cannot recall sent emails or already-executed external API requests.

Coordinating with external systems generally requires patterns like **transactional outbox**, recording events to dispatch inside the same DB transaction so a separate worker sends them post-commit with idempotency and retries. Savepoints do not replace distributed consistency design.

### 9.3. Sequences and IDs May Have Gaps

In PostgreSQL, values fetched from a sequence via `nextval` are not rolled back normally when a transaction rolls back. Therefore, a transaction that consumes an auto-generated ID and rolls back to a savepoint can leave **gaps in the ID sequence**.

Never rely on auto-incrementing IDs as proof of committed row counts or as gapless sequential numbering. In MySQL/InnoDB and other systems, auto-increment values should likewise not be assumed to be reclaimed after rollback.

## 10. Savepoints Can Handle Row-by-Row Data Import Errors

A batch import scenario: most rows are valid, while a few rows fail. You can place a savepoint before each row to skip failing rows individually and keep processing subsequent rows, **if business rules permit accepting a partial batch**.

Example importing products using a standalone table with unique SKU:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(100) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL CHECK (current_price >= 0)
);
```

Once the table exists, you can use this PostgreSQL pattern:

```sql
BEGIN;

SAVEPOINT row_1;
INSERT INTO products (product_id, sku, product_name, current_price)
VALUES (201, 'P201', 'Product 201', 100000);
RELEASE SAVEPOINT row_1;

SAVEPOINT row_2;
-- Suppose SKU is duplicated and INSERT raises an error.
INSERT INTO products (product_id, sku, product_name, current_price)
VALUES (202, 'P201', 'Other Product', 90000);
-- Application catches error:
ROLLBACK TO SAVEPOINT row_2;
RELEASE SAVEPOINT row_2;

SAVEPOINT row_3;
INSERT INTO products (product_id, sku, product_name, current_price)
VALUES (203, 'P203', 'Product 203', 120000);
RELEASE SAVEPOINT row_3;

COMMIT;
```

In PostgreSQL, if `row_2` fails due to `UNIQUE(sku)`, the transaction enters an error state; `ROLLBACK TO SAVEPOINT row_2` discards only the failing row and continues. Expected result: products 201 and 203 commit, while 202 is not added.

**This is a row-by-row handling pattern, not always the best choice.** Thousands of savepoints complicate workflows and add overhead; for large imports, consider staging tables, pre-validation, bulk loading, error tables, and reconciliation processes.

### 10.1. When Should Failing Rows Not Be Skipped?

If an import batch represents a **record required to be complete**, skipping a row can commit corrupt or incomplete data. In that case, an error on any row must roll back the entire batch. Savepoints only supply the technical capability; **business requirements determine whether partial batch results are acceptable**.

## 11. Savepoints Across Different DBMSs

The savepoint concept is widespread, though command names, marker management, and error behavior differ slightly.

| DBMS | Create Marker | Roll Back to Marker | Remove Marker |
| --- | --- | --- | --- |
| PostgreSQL | `SAVEPOINT s1` | `ROLLBACK TO SAVEPOINT s1` | `RELEASE SAVEPOINT s1` |
| MySQL/InnoDB | `SAVEPOINT s1` | `ROLLBACK TO SAVEPOINT s1` | `RELEASE SAVEPOINT s1` |
| SQL Server | `SAVE TRANSACTION s1` | `ROLLBACK TRANSACTION s1` | No direct `RELEASE SAVEPOINT` equivalent. |
| Oracle | `SAVEPOINT s1` | `ROLLBACK TO s1` | No `RELEASE SAVEPOINT` with PostgreSQL syntax. |
| SQLite | `SAVEPOINT s1` | `ROLLBACK TO s1` | `RELEASE s1` |

### 11.1. PostgreSQL

Complete example:

```sql
BEGIN;
SAVEPOINT before_optional;
-- Optional changes
ROLLBACK TO SAVEPOINT before_optional;
RELEASE SAVEPOINT before_optional;
COMMIT;
```

A statement error puts the transaction in an aborted state; a savepoint created before the error enables local recovery. `ROLLBACK TO` does not end the transaction and keeps the target marker per PostgreSQL semantics.

### 11.2. MySQL With InnoDB

Example:

```sql
START TRANSACTION;
SAVEPOINT before_optional;
-- Optional changes
ROLLBACK TO SAVEPOINT before_optional;
RELEASE SAVEPOINT before_optional;
COMMIT;
```

Only changes on **transactional storage engines** roll back under this mechanism. In MySQL, InnoDB is the standard transactional engine; do not assume tables using non-transactional engines will roll back.

Certain DDL or administrative statements can cause an **implicit commit**, so never place them arbitrarily inside a savepoint flow if expecting DML rollback. Check the documentation for your MySQL version.

### 11.3. SQL Server

SQL Server uses different syntax names:

```sql
BEGIN TRANSACTION;

SAVE TRANSACTION before_optional;

-- Optional changes

ROLLBACK TRANSACTION before_optional;

COMMIT TRANSACTION;
```

`ROLLBACK TRANSACTION before_optional` rolls back to the savepoint inside the transaction; it differs from an unnamed `ROLLBACK TRANSACTION`, which cancels the entire transaction. SQL Server has no direct equivalent to PostgreSQL's `RELEASE SAVEPOINT`.

### 11.4. Oracle

Oracle uses:

```sql
SAVEPOINT before_optional;
-- Optional changes
ROLLBACK TO before_optional;
```

Transactions are session-managed; you can commit or roll back the entire transaction afterward. Do not use PostgreSQL's `RELEASE SAVEPOINT` syntax in Oracle.

### 11.5. SQLite

SQLite supports savepoints and can use them to build marker-nested transactions:

```sql
SAVEPOINT before_optional;
-- Changes
ROLLBACK TO before_optional;
RELEASE before_optional;
```

In SQLite, `RELEASE` removes the marker and can commit the outermost transaction if it was the outermost savepoint opened when no prior transaction existed. Therefore, **read SQLite's exact nesting semantics** before assuming `RELEASE` merely removes a label.

**Safe rule:** verify the DBMS/version, storage engine, and transaction state before writing error-recovery logic relying on savepoints.

## 12. Common Limitations and Mistakes

| Mistake / Misconception | Consequence or Correct Understanding |
| --- | --- |
| Using `SAVEPOINT` outside a transaction | DBMS may raise an error or handle per session rules; open a transaction first. |
| Thinking `SAVEPOINT` auto-commits preceding work | No; preceding work remains inside the outer transaction. |
| Thinking `RELEASE` equals `COMMIT` | Wrong; release removes the marker, changes remain uncommitted. |
| Using `ROLLBACK TO` and forgetting final commit/rollback | Transaction stays open and can hold resources/locks longer than expected. |
| Creating a savepoint after a PostgreSQL transaction aborted | Cannot recover; must revert to a marker created before the error or roll back everything. |
| Rolling back to an overly early marker | Can discard mandatory changes that needed to stay. |
| Rolling back to an overly late marker | Unwanted partial changes remain. |
| Confusing savepoints with independent nested transactions | Cannot commit a savepoint independently of the outer transaction. |
| Calling `RELEASE` and then expecting to roll back to it | Marker was deleted and can no longer be targeted. |
| Arbitrarily reusing identical savepoint names | References the newest marker and causes confusion; use unique names. |
| Assuming rollback cancels emails or HTTP requests | Side effects outside the DB are not undone automatically. |
| Assuming auto-increment IDs will have no gaps | Sequences/auto-increment may consume values even if transactions roll back. |
| Thinking savepoints solve deadlocks or lost updates | Proper isolation levels, locks, version conditions, and retries are required. |
| Using savepoints to skip errors yet commit a batch requiring completeness | Commits incomplete data; decide according to business rules. |
| Using DDL inside a MySQL transaction expecting savepoint rollback | DDL can trigger implicit commits; verify exact behavior. |

## 13. Process for Designing Savepoints in an Application

Before adding a savepoint, answer:

1. **What is the mandatory part?** If it fails, the whole business operation must abort.
2. **What is the optional part?** Can it be omitted while leaving a valid state?
3. **Where should the marker be placed?** After mandatory work finishes and before skippable work begins.
4. **Which errors can recover locally?** Distinguish business check failures (0 rows) from SQL errors that abort the transaction.
5. **Is the same connection used?** Savepoints belong to the transaction/session; rolling back on a different connection cannot return to this marker.
6. **After rollback, is the transaction still valid?** Check constraints, retained data, and subsequent steps.
7. **Should it be released?** Discard markers no longer needed to reduce confusion.
8. **How does it end?** Commit only when all mandatory parts and retained outcomes are valid; otherwise roll back everything.
9. **Are there external side effects?** Emails, APIs, files, and message brokers need separate coordination mechanisms.
10. **Is concurrency handled?** Check row counts, versions, locks, isolation, and retries.

### 13.1. Pseudocode Handling Pattern

```text
BEGIN TRANSACTION

execute mandatory steps
if a mandatory step fails:
    full ROLLBACK
    return error

SAVEPOINT before_optional

attempt optional steps
if optional step fails:
    ROLLBACK TO before_optional
    record that optional part was skipped (per policy)
else:
    RELEASE before_optional

validate final state
if state is valid:
    COMMIT
else:
    full ROLLBACK
```

This is **pseudocode**, not executable SQL syntax. In application code, handle exceptions, timeouts, dropped connections, deadlocks, and commit errors. In particular, errors during `COMMIT` need careful handling because the application may not immediately know the final outcome if the connection breaks right at confirmation time.

## 14. Applied Exercises With Solutions

The exercises below test both syntax and understanding of change scope. Examples use PostgreSQL syntax unless another DBMS is specified.

### Exercise 1 — Creating and Returning to a Savepoint

Write a command sequence to open a transaction, update one row, create a savepoint, update a second row, then undo work after the savepoint and commit.

**Answer:**

```sql
BEGIN;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 7 AND stock_qty >= 1;
SAVEPOINT s1;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 8 AND stock_qty >= 1;
ROLLBACK TO SAVEPOINT s1;
COMMIT;
```

Outcome: product 7 stock decreases by one and commits; product 8 stock update is undone. This is purely a savepoint exercise, not a complete order workflow.

### Exercise 2 — Does RELEASE Commit?

After `RELEASE SAVEPOINT s1`, can a full `ROLLBACK` still discard uncommitted changes made before and after `s1`?

**Answer:** Yes. Release does not commit; all remaining uncommitted changes are still rolled back.

### Exercise 3 — Full or Partial Rollback?

An order was created and mandatory inventory was deducted successfully. Only the optional gift step failed. Under the lesson's assumption, which command preserves the mandatory work?

**Answer:** `ROLLBACK TO SAVEPOINT optional_gift`, provided the savepoint was created **after the mandatory steps and before the gift step**. Afterward, you can proceed to confirm the order and commit.

### Exercise 4 — Savepoints Are Not Sub-Transactions

Why is `RELEASE SAVEPOINT s1; COMMIT;` not two independent commits?

**Answer:** `RELEASE` only removes marker `s1`. Only `COMMIT` ends the outer transaction and confirms the remaining changes.

### Exercise 5 — Marker Ordering

In the sequence `SAVEPOINT a; SAVEPOINT b; SAVEPOINT c; ROLLBACK TO b`, according to PostgreSQL behavior, which markers remain?

**Answer:** `a` and `b` remain; `c` was created after `b` so it is discarded. Marker `b` remains active after `ROLLBACK TO b`.

### Exercise 6 — Recovering From a PostgreSQL Error

An `INSERT` violates an FK inside a PostgreSQL transaction. Can you immediately run `SAVEPOINT retry` after the error?

**Answer:** No. The transaction is in an aborted state; you must `ROLLBACK TO SAVEPOINT` created before the error or roll back everything. Only after recovering to the savepoint can the transaction continue.

### Exercise 7 — Savepoint Placed Too Late

You create a savepoint **after** updating gift inventory, then roll back to that marker. Is the gift inventory change undone?

**Answer:** No. The change occurred before the savepoint, so it stays. To undo it, place the savepoint before the inventory operation or roll back to an earlier marker.

### Exercise 8 — Optional Error or Mandatory Error?

The main product the customer wants to buy is out of stock, while the gift is in stock. Should you roll back to the pre-gift savepoint and still commit the order?

**Answer:** No. Being out of stock on the main product fails a **mandatory** step. Per the lesson's assumption, the entire order must roll back; you cannot keep an order missing the main item just because the gift can still be fulfilled.

### Exercise 9 — External Side Effects

An application sends an email before `ROLLBACK TO SAVEPOINT`. Is the email recalled?

**Answer:** No. Database rollback does not recall sent emails; an outbox/worker or coordination mechanism outside the transaction is required.

### Exercise 10 — ID Gaps

A PostgreSQL transaction calls `nextval` to get an ID and then rolls back completely. Can you guarantee that ID will be reused?

**Answer:** No. Sequence values are typically not rolled back; gaps in ID sequences are normal and sequences must not be used as gapless counters.

### Exercise 11 — Which Syntax Does SQL Server Use?

Write the syntax to create a savepoint named `s1` and roll back to it in SQL Server.

**Answer:**

```sql
BEGIN TRANSACTION;
SAVE TRANSACTION s1;
-- Changes
ROLLBACK TRANSACTION s1;
COMMIT TRANSACTION;
```

SQL Server does not directly use `SAVEPOINT s1`/`RELEASE SAVEPOINT s1` with PostgreSQL syntax.

### Exercise 12 — What Must MySQL Watch Out For?

A MySQL table uses a non-transactional storage engine. Can you guarantee changes to that table will roll back to a savepoint?

**Answer:** No. Only changes on transactional engines roll back under transaction mechanics. Check the table engine and DDL/implicit commit behavior.

### Exercise 13 — Release Then Rollback

In PostgreSQL:

```sql
BEGIN;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 7 AND stock_qty >= 1;
SAVEPOINT s1;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 8 AND stock_qty >= 1;
RELEASE SAVEPOINT s1;
ROLLBACK;
```

How do the final inventories of products 7 and 8 change?

**Answer:** Unchanged compared to before the transaction. The full rollback cancels both updates; `RELEASE` did not commit product 8's update.

### Exercise 14 — Choosing a Batch Import Strategy

A batch has 1,000 rows; business rules require **all rows valid or none imported**. Should you place a per-row savepoint, skip invalid rows, and commit the rest?

**Answer:** Not under the stated requirement. One error must cause the entire batch to roll back. You can use staging/pre-validation or a whole-batch transaction; per-row savepoints only fit when business rules accept partial batches.

### Exercise 15 — Savepoints and Concurrency

Two transactions both update a product. One transaction rolls back to a savepoint. Can you conclude the other transaction saw no changes and was unaffected?

**Answer:** No. Read/write visibility depends on isolation, locks, and execution schedule. Savepoints only control changes **within the current transaction**, not isolation across other transactions.

## Takeaways

**SAVEPOINT** marks a position inside a transaction; **ROLLBACK TO SAVEPOINT** cancels changes after the marker while keeping the transaction open; **RELEASE SAVEPOINT** discards the marker without committing. Afterward, the application must still decide whether to **COMMIT** the remaining work or **ROLLBACK** the entire transaction.

Place savepoints **after mandatory steps and before optional steps that may fail**. When an error occurs, undo work partially only if the remaining state still obeys business logic. Savepoints are not independent nested transactions, do not replace locks/isolation, do not undo external side effects, and do not guarantee gapless IDs after rollback.

Before implementing, verify your **DBMS, version, storage engine, transaction state, and error handling behavior**. Syntax differs across PostgreSQL, MySQL/InnoDB, SQL Server, Oracle, and SQLite; a valid SQL pattern on one system may behave differently on another. Most importantly, clearly define **what must stay, what may be discarded, and when the transaction is finally allowed to commit**.
