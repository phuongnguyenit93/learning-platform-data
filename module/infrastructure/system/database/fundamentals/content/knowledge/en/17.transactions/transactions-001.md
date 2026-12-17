# Why a Business Operation May Require Multiple Data Statements

A customer clicks the **"Place Order"** button. On the UI, that is a single action. On the database side, however, the system may have to create an order, add multiple line items, reserve inventory, record a payment, and store an event for other systems to process. If the order creation statement succeeds but the inventory reservation operation fails, the system could leave behind an incomplete order. If inventory has already been decremented but adding the line items fails, stock could decrease without a corresponding valid order.

A business operation often involves multiple interrelated data changes. To protect those changes, the database management system provides a **transaction**: a group of operations managed within the same commit or rollback boundary.

Another example is transferring money between two accounts. The system needs to debit the source account, credit the destination account, and record the transfer history. If only a portion is saved, the balances and history will contradict each other. A transaction ensures that changes within the same database are confirmed together or rolled back when they cannot be completed.

This lesson belongs to the **Transactions** chapter of **DATABASE_FUNDAMENTALS**. Learners will understand why a business operation requires multiple statements, how to define transaction boundaries, how to use `BEGIN`, `COMMIT`, `ROLLBACK`, and `SAVEPOINT`, and how to coordinate transactions with locks, constraints, concurrent access, retries, and system synchronization. SQL examples use **PostgreSQL**; the transaction concept exists in many relational DBMSs, though syntax and isolation level details may differ.

## 1. Distinguishing Business Operations, SQL Statements, and Transactions

These three concepts are related but not identical.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Business operation** | A task a user or system wants to complete according to application rules | Placing an order; transferring money; enrolling in a course |
| **SQL statement** | A specific request sent to the DBMS | `INSERT`, `UPDATE`, `DELETE`, `SELECT` |
| **Transaction** | A group of operations managed by the DBMS within a transactional boundary | Create order + add line items + reserve inventory + confirm order |

A business operation can be implemented with a single SQL statement, multiple SQL statements in the same transaction, multiple separate transactions if the process has multiple stages, or a workflow spanning multiple services with their own databases.

**Having multiple statements does not automatically mean grouping everything into one very long transaction.** Transaction boundaries should reflect which changes must succeed or fail together. A long process may have multiple short transactions, with intermediate states modeled explicitly.

### 1.1. Money Transfer Example

Suppose a customer transfers 100,000 VND from account A to account B. The business logic requires:

1. Account A must exist and have sufficient balance.
2. Account B must exist and receive the funds.
3. Account A's balance decreases by 100,000.
4. Account B's balance increases by 100,000.
5. The transfer history is recorded.
6. If an essential step fails, a half-completed transfer must not be saved.

This is **one business operation**, yet it typically requires at least two `UPDATE` statements and one `INSERT` statement. A transaction creates a boundary so that changes in the database are committed together.

### 1.2. Order Placement Example

An order may contain three products. The process may require:

1. Creating a row in `orders`.
2. Checking and reserving inventory for each product.
3. Creating rows in `order_items`.
4. Calculating the total amount or saving a price snapshot.
5. Transitioning the order status to `confirmed`.
6. Recording an event to send an email or update the warehouse system.

If the inventory reservation step for the third product fails, the system must have a consistent way to handle the two products reserved earlier. A transaction is a key tool for performing the internal data changes atomically.

## 2. What Happens Without a Transaction?

Many DBMS connections run in **autocommit** mode: each successful statement is committed individually if the application does not open an explicit transaction. Exact behavior depends on the driver and connection configuration; PostgreSQL in normal interactive mode also executes each statement independently when there is no `BEGIN`.

Suppose the money transfer is implemented as three independent statements:

```sql
-- Illustrates a design bug if each statement commits individually.
UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1;

UPDATE accounts
SET balance_vnd = balance_vnd + 100000
WHERE account_id = 2;

INSERT INTO transfers (
    from_account_id, to_account_id, amount_vnd
)
VALUES (1, 2, 100000);
```

If the first statement succeeds and the second statement fails because the destination account does not exist, the source account may already have been debited. If the third statement fails, both balances may have changed without any transfer history.

This is **partial completion**: part of the business operation is persisted while the rest is not.

### 2.1. Situations That Cause Partial Completion

- The application stops or loses connection between two statements.
- A statement violates `FOREIGN KEY`, `CHECK`, `NOT NULL`, or `UNIQUE`.
- An update statement does not find the target row to modify.
- A deadlock or serialization failure causes the DBMS to abort an operation.
- A timeout or resource exhaustion occurs.
- The application catches an error but continues as if preceding and subsequent steps all succeeded.
- The user resends the request because they received no response, causing the operation to execute twice.

**Key distinction:** an error in the second statement does not automatically undo the first statement if both statements were committed separately. Conversely, if they are in the same transaction, the application can roll back all uncommitted changes.

### 2.2. State Diagram Without a Transaction

```mermaid
flowchart TD
    A["Start money transfer"] --> B["Debit 100,000 from A"]
    B --> C{"Credit to B succeeded?"}
    C -->|Yes| D["Record transfer history"]
    C -->|No| E["A debited, B not credited"]
    D --> F{"History recorded?"}
    F -->|Yes| G["Completed"]
    F -->|No| H["Balances changed but history missing"]
```

The diagram shows that a business operation can end in states disallowed by business rules. A mechanism is needed to manage related changes together.

## 3. Transactions Group Statements Into a Single Commit Unit

A transaction starts with a command that opens the transaction, executes the necessary statements, and ends with `COMMIT` or `ROLLBACK`.

In PostgreSQL:

- `BEGIN` starts an explicit transaction.
- `COMMIT` confirms the transaction's changes.
- `ROLLBACK` cancels uncommitted changes in the transaction.
- `SAVEPOINT` creates a point inside the transaction to return to.
- `ROLLBACK TO SAVEPOINT` undoes partial work done after the savepoint.
- `RELEASE SAVEPOINT` discards a savepoint when it is no longer needed.

Money transfer example:

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1;

UPDATE accounts
SET balance_vnd = balance_vnd + 100000
WHERE account_id = 2;

INSERT INTO transfers (
    from_account_id, to_account_id, amount_vnd
)
VALUES (1, 2, 100000);

COMMIT;
```

If an essential operation fails, the application must roll back the transaction rather than commit the remaining work.

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1;

-- Suppose a subsequent step detects the destination account is invalid.
ROLLBACK;
```

After `ROLLBACK`, the uncommitted debit change is undone. The DBMS restores the data state according to its transaction mechanism.

### 3.1. Transaction Boundary Illustration

```mermaid
flowchart TD
    A["BEGIN"] --> B["Debit source account"]
    B --> C["Credit destination account"]
    C --> D["Record transfer history"]
    D --> E{"All steps and checks pass?"}
    E -->|Yes| F["COMMIT"]
    E -->|No| G["ROLLBACK"]
    F --> H["Changes confirmed"]
    G --> I["Changes in transaction undone"]
```

Within a relational DBMS, a transaction establishes a consistent boundary for the operations placed inside it. **Only operations that actually belong to that transaction are protected by this boundary.** An HTTP call to an external service, an already-sent email, or an operation on another system is not automatically undone when the DBMS rolls back.

### 3.2. Single SQL Statement vs. Multiple SQL Statements

In PostgreSQL, a single statement is atomic: if the statement fails, the changes of that statement itself are not partially committed. For example, an `UPDATE` modifying multiple rows is still a single statement with its own execution boundary.

Explicit transactions become necessary when **a business invariant spans multiple statements**:

- Debiting one account and crediting another.
- Creating an order and adding multiple order lines.
- Reserving inventory and confirming an order.
- Writing business data and writing an outbox record.
- Updating multiple tables that must reflect the same state together.

You should not open a transaction merely because "there are multiple SQL statements" if the statements do not need to succeed or fail together. Conversely, you should not split changes that require atomicity into multiple independent transactions.

## 4. ACID: Four Foundational Properties of Transactions

Relational transactions are commonly explained through the four **ACID** properties.

| Property | Name | Meaning | Money Transfer Example |
| --- | --- | --- | --- |
| **A** | Atomicity | Changes in a transaction are committed together or rolled back within the transaction boundary | Never debit A while forgetting to credit B |
| **C** | Consistency | A valid transaction must preserve system-defined invariants and constraints | Non-negative balance if that is an enforced rule |
| **I** | Isolation | Concurrent transactions must not observe or affect one another beyond what the isolation level allows | Two concurrent withdrawals do not produce an incorrect balance |
| **D** | Durability | After a successful commit, changes are protected according to the DBMS durability guarantee | Losing the application process does not lose committed transactions under durable settings |

### 4.1. Atomicity

Atomicity focuses on the question: **can a group of changes be persisted halfway?**

For example, if a transfer requires three operations:

1. Debit A's balance.
2. Credit B's balance.
3. Record history.

If step 3 fails before commit, the transaction can roll back all three changes. Users will not observe a state of "money transferred but no history" in the committed state of that transaction.

Atomicity does not automatically verify whether the amount is valid. If the application mistakenly deducts 1,000,000 VND instead of 100,000 VND and commits, the transaction can still be atomic while being wrong in business terms.

### 4.2. Consistency

Consistency means a transaction transitions the database from **one valid state to another valid state** according to the invariants defined and enforced by the system.

Enforcement tools include:

- `PRIMARY KEY` to identify rows and prevent duplicate keys.
- `FOREIGN KEY` to protect references between tables.
- `NOT NULL` to require a value.
- `CHECK` to restrict value domains.
- `UNIQUE` to enforce uniqueness.
- Update conditions, locks, and business logic to protect more complex rules.

For example, `CHECK (balance_vnd >= 0)` can enforce non-negative balances at the row level. However, a simple constraint does not automatically guarantee that the sum of two account balances remains constant across all transactions; the transfer business logic must write appropriately.

**The DBMS does not inherently know every business rule.** If a rule is not declared or checked in the right place, ACID does not automatically turn a flawed design into a correct one.

### 4.3. Isolation

Multiple users can read and write data concurrently. Isolation defines how much a transaction sees changes made by other transactions and how the DBMS handles conflicts.

For example, two customers buy the last item in stock at the same time. If both read stock as 1 and both confirm buying 1, the system could oversell if checking and decrementing stock are not coordinated safely.

Isolation does not mean all transactions always run strictly sequentially one after another. The DBMS can execute them concurrently and use locks, snapshots, conflict detection, or abort a transaction to preserve the chosen guarantees.

### 4.4. Durability

Durability concerns **committed** changes. When the DBMS confirms a successful commit, it uses mechanisms to protect the data against failures according to the system's configuration and guarantees.

Do not confuse durability with backups always being available, replication always being synchronous, data already being replicated to every external service, or every commit configuration offering the same physical guarantees. Actual durability also depends on WAL configuration, storage, replication, backups, and synchronous/asynchronous commit choices.

## 5. Data Design for the Money Transfer Example

Let's create two minimal tables to illustrate accounts and transfer history. The following SQL is for PostgreSQL on an empty practice schema.

```sql
CREATE TABLE accounts (
    account_id    BIGINT PRIMARY KEY,
    owner_name    TEXT NOT NULL,
    currency_code CHAR(3) NOT NULL,
    balance_vnd   NUMERIC(18, 2) NOT NULL
                  CHECK (balance_vnd >= 0)
);

CREATE TABLE transfers (
    transfer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES accounts(account_id),
    to_account_id   BIGINT NOT NULL REFERENCES accounts(account_id),
    amount_vnd      NUMERIC(18, 2) NOT NULL CHECK (amount_vnd > 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account_id <> to_account_id)
);
```

Load sample data:

```sql
INSERT INTO accounts (
    account_id, owner_name, currency_code, balance_vnd
) VALUES
    (1, 'An',   'VND', 500000.00),
    (2, 'Bình', 'VND', 200000.00),
    (3, 'Chi',  'VND',  50000.00);
```

Initial balances:

| Account | Account Owner | Balance |
| ---: | --- | ---: |
| 1 | An | 500,000 |
| 2 | Bình | 200,000 |
| 3 | Chi | 50,000 |
| | **Total** | **750,000** |

This model has intentional limitations: only one currency (VND), no frozen accounts, fees, limits, or full double-entry bookkeeping. Real financial systems require stricter ledger designs and controls; this example is solely for understanding multi-statement transactions.

### 5.1. Why Check the Number of Updated Rows?

The statement:

```sql
UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1
  AND currency_code = 'VND'
  AND balance_vnd >= 100000
RETURNING account_id, balance_vnd;
```

only debits the account if it exists and has sufficient balance. PostgreSQL's `RETURNING` returns the updated row. If no row is returned, either the account does not exist or the balance is insufficient; the application must treat the transfer as failed and roll back the transaction.

You should not merely read the balance in the application, compute the new value yourself, and write an absolute value without checking a version or lock. Two concurrent requests could read the same old balance. A conditional `UPDATE` in the DBMS couples the check and the change into the same write operation.

## 6. Executing a Money Transfer in a Transaction

Suppose we transfer 100,000 VND from account 1 to account 2. An application workflow might do:

1. Verify the amount is positive and the two accounts are different.
2. Open a transaction.
3. Debit the source account conditional on sufficient balance; require exactly one row updated.
4. Credit the destination account; require exactly one row updated.
5. Record the transfer history.
6. Commit.
7. If any mandatory step fails, roll back.

Illustrative SQL example:

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1
  AND currency_code = 'VND'
  AND balance_vnd >= 100000
RETURNING account_id, balance_vnd;

-- The application must verify exactly 1 row was returned.
-- If not, ROLLBACK and stop the workflow.

UPDATE accounts
SET balance_vnd = balance_vnd + 100000
WHERE account_id = 2
  AND currency_code = 'VND'
RETURNING account_id, balance_vnd;

-- The application must verify exactly 1 row was returned.
-- If not, ROLLBACK and stop the workflow.

INSERT INTO transfers (
    from_account_id, to_account_id, amount_vnd
) VALUES (1, 2, 100000);

COMMIT;
```

The snippet above illustrates the **happy path**. In a real application, checking the row count from `RETURNING` is part of transaction control. If the destination account does not exist or an error occurs when recording history, the application must execute `ROLLBACK` instead of proceeding to `COMMIT`.

### 6.1. Verifying the Result After Commit

```sql
SELECT account_id, owner_name, balance_vnd
FROM accounts
ORDER BY account_id;

SELECT
    from_account_id,
    to_account_id,
    amount_vnd,
    created_at
FROM transfers
ORDER BY transfer_id;
```

If the transfer succeeds, the new balances are:

| Account | New Balance |
| ---: | ---: |
| 1 — An | 400,000 |
| 2 — Bình | 300,000 |
| 3 — Chi | 50,000 |
| **Total** | **750,000** |

The total balance is preserved in this fee-free, single-currency example. The `transfers` table has one history row for the transaction.

### 6.2. Testing Rollback to Observe Atomicity

To practice safely, run a simulated transaction and then roll back:

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1
  AND balance_vnd >= 100000;

UPDATE accounts
SET balance_vnd = balance_vnd + 100000
WHERE account_id = 2;

INSERT INTO transfers (
    from_account_id, to_account_id, amount_vnd
) VALUES (1, 2, 100000);

SELECT account_id, balance_vnd
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id;

ROLLBACK;
```

Inside the transaction, the query sees temporary balances of 400,000 and 300,000. After `ROLLBACK`, the data reverts to the pre-transaction balances and the newly inserted history row no longer exists.

**Note:** data outside the DBMS, such as an already-sent email or a called payment API, is not automatically revoked by this rollback command.

## 7. Transaction Boundaries Must Cover the Right Business Invariant

A transaction that is too small can leave behind a partial state. A transaction that is too large can hold locks for a long time, causing contention and reducing concurrency.

### 7.1. Transaction Too Small

For example, creating an order and adding line items in two separate transactions:

```text
Transaction A:
    INSERT orders
    COMMIT

Transaction B:
    INSERT order_items
    COMMIT
```

If transaction B fails, the order exists without line items. If this state is disallowed by business rules, the transaction boundary was set too small, or an explicit intermediate state model is required.

### 7.2. Transaction Too Large

For example, opening a transaction, creating an order, then waiting for the user to confirm in the UI, calling an external payment service, waiting for a shipping system response, sending an email, and committing several minutes later.

This approach can hold locks and transaction sessions for far too long, increasing the risk of timeouts, deadlocks, transaction log bloat, and obstructing database maintenance.

DBMS transactions should be kept **short and focused on data changes requiring atomicity**. User interactions and long network calls should usually stay outside the transaction; interactions with external services require appropriate workflows, outbox, or Saga designs.

### 7.3. A Long Process Can Have Multiple Transactions

For example, an order placement process:

1. Create the order in `pending` status in a short transaction.
2. Reserve inventory in another transaction according to reservation rules.
3. Send a payment request outside the DBMS.
4. Upon receiving the result, open a new transaction to update order status and record an event.
5. If payment fails, open another transaction to release the reservation.

This is a **multi-stage workflow**. Intermediate states must be explicitly modeled (`pending`, `reserved`, `paid`, `cancelled`, ...), along with compensation mechanisms if a later stage fails.

Not every multi-service workflow can sit inside a single ACID transaction.

## 8. Transactions and Integrity Constraints

Transactions group changes together, yet **data constraints remain vital**. Constraints protect rules that the DBMS can verify at write time.

### 8.1. Using Constraints for Simple Rules

In the `accounts` table:

```sql
balance_vnd NUMERIC(18, 2) NOT NULL
            CHECK (balance_vnd >= 0)
```

This constraint prevents a negative balance from being stored in an account row. If the application forgets to check one write path, the DBMS still rejects the violating value.

In the `transfers` table:

```sql
amount_vnd NUMERIC(18, 2) NOT NULL CHECK (amount_vnd > 0),
CHECK (from_account_id <> to_account_id)
```

These constraints prevent non-positive amounts and transferring from an account to itself.

### 8.2. Constraints Do Not Replace Multi-Table Transactions

Suppose the DBMS guarantees `balance_vnd >= 0`. That **does not automatically guarantee**:

- When the source account is debited, the destination account is also credited.
- The total balance is conserved during a transfer.
- Transfer history is recorded exactly once.
- When an order has line items, the corresponding inventory has been reserved.
- An email or external payment system has processed the request.

These are invariants involving multiple operations or multiple systems. Transactions, locks, constraints, and business logic must work together.

### 8.3. Deferred Constraints and End-of-Transaction Checks

Some DBMSs, including PostgreSQL, allow certain constraints to defer validation until the end of the transaction if declared appropriately (for example, `DEFERRABLE`). This is useful when a group of operations temporarily creates a state that does not satisfy the constraint yet, while the end of the transaction must be valid.

Not all constraints can be deferred, and you should not defer them unnecessarily. By default, design write ordering so that each operation satisfies constraints as early as possible.

## 9. SAVEPOINT: Undoing Partial Work

Sometimes part of a transaction is optional. For instance, the system creates an order and tries to apply a promotional code. If the discount code is invalid, the application can skip applying the promotion while keeping the order in a business-appropriate state.

`SAVEPOINT` creates a rollback point inside a transaction:

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES (2001, 1, DATE '2026-12-01', 'draft');

SAVEPOINT before_coupon;

-- Illustrates an optional operation that may fail.
-- Suppose the coupon application statement violates a constraint.

ROLLBACK TO SAVEPOINT before_coupon;

-- Continue valid operations after handling the error.
UPDATE orders
SET status = 'draft'
WHERE order_id = 2001;

COMMIT;
```

After `ROLLBACK TO SAVEPOINT`, changes made after the savepoint are undone, while changes before the savepoint can continue and be committed.

### 9.1. When Should SAVEPOINT Be Used?

- Part of the operation is optional and can be skipped.
- You need to try an operation and revert if it is unsuitable.
- A batch has partial error-handling rules, if business logic allows.
- A migration process needs logical recovery points inside a transaction.

### 9.2. SAVEPOINT Is Not an Independent Transaction

`SAVEPOINT` does not commit data and does not create an independent transaction. `COMMIT` still decides the entire outer transaction; rolling back the entire transaction still cancels changes both before and after the savepoint.

In PostgreSQL, after an SQL error inside a transaction, the transaction usually enters an aborted state; you cannot arbitrarily continue to the next statement. If a savepoint was created before the potentially failing operation, the application can run `ROLLBACK TO SAVEPOINT` to return to a usable state. Without an appropriate savepoint, you usually have to roll back the entire transaction.

## 10. Creating an Order and Reserving Inventory in the Same Transaction

Let's build a second example to clearly show why one business operation needs multiple data statements.

Requirement: a customer orders two products. The system needs to:

1. Create the order.
2. Reserve sufficient inventory for each product.
3. Add line items with the prices at order time.
4. Transition the order to `confirmed`.
5. Record an event so other systems know the order is confirmed.

If one product lacks sufficient stock, the entire order creation and reservation must be undone in this simple model.

### 10.1. Creating the Practice Schema

```sql
CREATE TABLE inventory (
    product_id    BIGINT PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE shop_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    status TEXT NOT NULL
           CHECK (status IN ('pending', 'confirmed', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE shop_order_items (
    order_id BIGINT NOT NULL REFERENCES shop_orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14, 2) NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

In this example, assume the `customers` and `products` tables have already been created in the practice schema. Load inventory:

```sql
INSERT INTO inventory (product_id, available_qty)
VALUES
    (101, 5),
    (102, 10),
    (103, 2);
```

### 10.2. A Business Operation Comprising Multiple SQL Statements

Suppose customer 1 orders:

- Two of product 101 at an applied price of 120,000 VND each.
- One of product 102 at an applied price of 30,000 VND.

Illustrative flow:

```sql
BEGIN;

INSERT INTO shop_orders (customer_id, status)
VALUES (1, 'pending')
RETURNING order_id;

-- Suppose the application receives order_id = 1.
-- Deduct stock for product 101 if at least 2 remain.
UPDATE inventory
SET available_qty = available_qty - 2
WHERE product_id = 101
  AND available_qty >= 2
RETURNING product_id, available_qty;

-- The application requires exactly 1 row returned.
-- If not: ROLLBACK and stop.

-- Deduct stock for product 102 if at least 1 remains.
UPDATE inventory
SET available_qty = available_qty - 1
WHERE product_id = 102
  AND available_qty >= 1
RETURNING product_id, available_qty;

-- The application requires exactly 1 row returned.
-- If not: ROLLBACK and stop.

INSERT INTO shop_order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES
    (1, 1, 101, 2, 120000.00),
    (1, 2, 102, 1,  30000.00);

UPDATE shop_orders
SET status = 'confirmed'
WHERE order_id = 1
  AND status = 'pending';

-- The application checks that exactly 1 row was updated.
COMMIT;
```

This SQL snippet **illustrates the happy path**; `order_id = 1` is assumed for readability. In a real application, you must retrieve the ID from `RETURNING` and pass parameters safely rather than hardcoding. If an `UPDATE inventory` returns 0 rows, the application must roll back; it must not ignore the error and proceed to confirm the order.

### 10.3. What Happens If the Second Product Is Out of Stock?

Suppose product 101 has enough stock, but product 102 has `available_qty = 0`.

1. The `shop_orders` row has been inserted inside the transaction.
2. Product 101's inventory has been decremented inside the transaction.
3. The `UPDATE` for product 102 returns no rows.
4. The application detects insufficient stock and calls `ROLLBACK`.
5. Both the new order row and the stock deduction for product 101 are undone.

Result: there is no incomplete `confirmed` order, and product 101's inventory returns to its pre-transaction value.

### 10.4. Why Is Conditional Update Better Than Checking First in the Application?

Error-prone approach:

```text
Application reads available_qty = 1
Application sees 1 >= 1
Application decides to sell
Application writes available_qty = 0
```

Two requests can both read inventory as 1 before either writes. Both think stock is available.

Conditional update approach:

```sql
UPDATE inventory
SET available_qty = available_qty - 1
WHERE product_id = 101
  AND available_qty >= 1
RETURNING available_qty;
```

The DBMS coordinates checking the condition and writing on the updated row. If two transactions compete, one transaction can update successfully; the other must re-evaluate the condition against the updated row version and may find no stock left to update. The application must inspect the number of returned rows.

### 10.5. Orders With Multiple Products and Lock Ordering

If an order needs to reserve multiple products, transactions should acquire locks in a stable order, such as ascending `product_id`. This reduces the risk of two transactions holding locks in opposite orders and waiting on each other.

This is a deadlock-reduction measure, not an absolute guarantee. The DBMS can still detect deadlocks in complex write flows; the application must have a policy to retry the entire transaction when appropriate.

## 11. Concurrent Access: Multiple Transactions Can Run Simultaneously

Transactions do not mean only one user can work at a time. DBMSs are designed so multiple transactions can read and write concurrently while enforcing locking and isolation rules.

### 11.1. Lost Update Example

An inventory row has `available_qty = 10`. Two transactions want to decrement it by 3 and 4 respectively.

If the application reads the old value 10 and computes the absolute value itself:

```text
T1 reads 10
T2 reads 10

T1 computes 10 - 3 = 7
T2 computes 10 - 4 = 6

T1 writes 7
T2 writes 6

Result is 6, whereas it should be 3.
```

This is a form of **lost update**: one change is overwritten by another change based on the same stale value.

Using a relative update in SQL:

```sql
UPDATE inventory
SET available_qty = available_qty - 3
WHERE product_id = 101
  AND available_qty >= 3;
```

and similarly for the other transaction, combined with appropriate transactions and locks, lets the DBMS coordinate updates instead of the application writing a stale value.

### 11.2. Locking Rows With `SELECT ... FOR UPDATE`

PostgreSQL supports locking rows when a transaction intends to read and then modify those rows:

```sql
BEGIN;

SELECT account_id, balance_vnd
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id
FOR UPDATE;

-- Perform checks and updates while the rows are locked.
UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1
  AND balance_vnd >= 100000;

UPDATE accounts
SET balance_vnd = balance_vnd + 100000
WHERE account_id = 2;

COMMIT;
```

`FOR UPDATE` locks the matching rows so competing transactions must wait according to PostgreSQL locking rules. A consistent lock order reduces certain deadlock scenarios.

However, a production implementation must still check row counts, confirm accounts exist, verify sufficient balance and matching currency, and handle all errors. Do not hold locks while waiting for users or calling external services.

### 11.3. Not Every Operation Needs Explicit Locking

A conditional `UPDATE` can be enough for a simple rule on a single row. Explicit locking is useful when you need to read multiple values and then decide on updates according to a shared invariant.

Choosing the mechanism depends on:

- Does the invariant span one row or multiple rows?
- Can it be expressed as a single atomic conditional statement?
- Can multiple transactions update the same key?
- Does the current isolation level provide the required guarantees?
- On conflict, can the application retry or must it reject?

## 12. Isolation Levels: How Transactions See Each Other's Data

Commonly referenced isolation levels in SQL:

- `READ UNCOMMITTED`
- `READ COMMITTED`
- `REPEATABLE READ`
- `SERIALIZABLE`

The names are standard, but **actual behavior and implementation details differ across DBMSs**.

### 12.1. Common Concurrency Anomalies

| Anomaly | Description |
| --- | --- |
| **Dirty read** | A transaction reads data written by another transaction that has not committed yet |
| **Non-repeatable read** | The same row is read twice and returns different values because another transaction committed an update |
| **Phantom read** | A query with a filter re-runs and sees rows added or removed because another transaction committed |
| **Lost update** | One update overwrites another transaction's change |
| **Write skew** | Transactions read the same state and then update different rows, jointly violating a shared invariant |

Not every DBMS permits every anomaly at the same isolation level; prevention mechanisms also differ.

### 12.2. Behavior of Isolation Levels in PostgreSQL

PostgreSQL uses MVCC to support concurrent access. Summary of common levels:

| Level in PostgreSQL | General Characteristics |
| --- | --- |
| `READ COMMITTED` | Default; each statement generally gets its own snapshot at statement start. No dirty reads; non-repeatable reads and phantoms can occur in multi-statement transactions |
| `REPEATABLE READ` | Reads within a transaction use a more stable snapshot; PostgreSQL prevents non-repeatable reads and phantoms under standard classification, though serialization anomalies can still occur |
| `SERIALIZABLE` | Tracks dependencies to ensure results correspond to a serial order; may abort a transaction and require the application to retry |
| `READ UNCOMMITTED` | PostgreSQL treats this as `READ COMMITTED`; does not allow dirty reads |

### 12.3. Example of Two Reads Under READ COMMITTED

Transaction A:

```sql
BEGIN;
SELECT balance_vnd FROM accounts WHERE account_id = 1;
-- Suppose it reads 500000.
-- Transaction not yet finished.
```

Transaction B:

```sql
BEGIN;
UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1;
COMMIT;
```

Transaction A reads again:

```sql
SELECT balance_vnd FROM accounts WHERE account_id = 1;
COMMIT;
```

Under PostgreSQL's `READ COMMITTED`, A's second `SELECT` can see 400,000 because each statement obtains a fresh snapshot. This is not a dirty read: B's change has committed.

If A needs consistent reads from the same snapshot across multiple statements, consider `REPEATABLE READ` or another model, depending on business requirements and conflict impact.

### 12.4. SERIALIZABLE May Require Retries

At the `SERIALIZABLE` level, PostgreSQL may abort a transaction with a serialization failure if it detects a dependency pattern that risks a non-serializable outcome. The application must be ready to **retry the entire transaction** when this error occurs.

You should not merely re-run the last statement: earlier decisions may have been based on a snapshot that is no longer valid. Retries must restart from the beginning of the transaction, with bounded attempts and appropriate backoff handling.

## 13. Deadlock: When Transactions Wait on Each Other

A deadlock can occur when:

- Transaction A locks row 1 and waits for row 2.
- Transaction B locks row 2 and waits for row 1.

```mermaid
flowchart TD
    A["Transaction A locks row 1"] --> B["A waits for row 2"]
    C["Transaction B locks row 2"] --> D["B waits for row 1"]
    B --> E["Deadlock: A and B wait on each other"]
    D --> E
    E --> F["DBMS detects and aborts one transaction"]
    F --> G["Application handles error / retries appropriately"]
```

The DBMS has a deadlock detection mechanism and typically aborts one transaction as the victim to unblock the system. The application needs to recognize the error and have a policy to retry the entire transaction when appropriate.

### 13.1. Ways to Reduce Deadlock Risk

- Lock multiple rows in a consistent order, e.g., ascending ID.
- Keep transactions short.
- Avoid waiting for user interaction while holding locks.
- Update only the necessary scope of rows.
- Design indexes for filter predicates to reduce row-search time and unnecessary lock holding.
- Perform bounded retries when the DBMS returns a deadlock error.

No design guarantees zero deadlocks across every complex workload; proper monitoring and error handling are necessary.

## 14. Retries, Timeouts, and Idempotency

A real-world problem: the application sends a transaction, the DBMS commits successfully, but the connection drops before the application receives the response. The application does not know whether the transaction committed or not.

If the user clicks the button again and the system creates a new transfer, it could **execute twice**.

### 14.1. Idempotency Key

A common approach is for the client to send a unique request key, such as `request_id`. The DBMS puts a `UNIQUE` constraint on it so a business request is recorded only once within the defined scope.

```sql
CREATE TABLE transfer_requests (
    request_id TEXT PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES accounts(account_id),
    to_account_id BIGINT NOT NULL REFERENCES accounts(account_id),
    amount_vnd NUMERIC(18, 2) NOT NULL CHECK (amount_vnd > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Inside the transfer transaction, the application can:

1. Attempt to insert `request_id`.
2. If it already exists, look up the previous result and do not create a new transaction.
3. If it is new, update balances and record history in the same transaction.
4. Commit everything.

The unique constraint prevents creating multiple records for the same request key. The application must still verify whether an existing `request_id` carries the same business payload; a key must never be reused for a different amount or different accounts.

### 14.2. Idempotency Is Not Blind Retrying

Retrying means resending an operation after an error or timeout. Idempotency ensures that resending the same request **does not repeat the business effect**.

- Retrying without idempotency can create duplicate transactions.
- Idempotency does not replace transactions: recording the request key and updating balances still need the same commit boundary.
- A new request with a new `request_id` is still a new operation.
- An idempotency key retention policy long enough to cover retry windows and business rules is required.

## 15. Transactions Do Not Cover External Systems

Suppose during a money transfer, the application wants to:

1. Debit account A.
2. Credit account B.
3. Record history.
4. Send a confirmation email.
5. Update a notification system.

A PostgreSQL transaction only covers data written within **that PostgreSQL transaction**. It does not automatically roll back an already-sent email or changes committed in another service.

### 15.1. Avoiding Dual Writes With a Transactional Outbox

A common solution is writing an **outbox event** in the same transaction as the business changes. A worker reads the outbox after commit and dispatches messages externally.

```mermaid
flowchart TD
    A["Transfer request"] --> T["PostgreSQL transaction"]
    T --> B["Update balances"]
    T --> C["Write transfer history"]
    T --> D["Write outbox event"]
    B --> E{"COMMIT"}
    C --> E
    D --> E
    E -->|Success| W["Outbox publisher"]
    E -->|Rollback| X["No committed changes"]
    W --> Q["Queue / message broker"]
    Q --> R["Consumer sends email / updates read model"]
```

If the transaction rolls back, the outbox record also rolls back. If it commits, the worker can proceed to publish the event. Consumers must still handle duplicate messages, retries, and ordering; an outbox does not turn the entire system into a single ACID transaction.

### 15.2. Distributed Workflows and Sagas

When a workflow spans multiple services with their own databases, each service typically executes local transactions. A **Saga** organizes a sequence of steps and compensating actions when a subsequent step fails.

Order placement example:

1. Order service creates a `pending` order.
2. Inventory service reserves stock.
3. Payment service charges funds.
4. Order service confirms the order.

If payment fails after reserving stock, the system can invoke a compensating action to release inventory and transition the order to an appropriate status.

A compensating action **is not a physical rollback of the previous transaction**. It is a new business operation that can itself fail and require retries and reconciliation. Therefore, Sagas need persistent state, idempotency, timeouts, monitoring, and incident handling procedures.

## 16. Operations You Should Not Keep Inside a Long Transaction

A long-running transaction can:

- Hold row or table locks longer than necessary.
- Force other transactions to wait or increase deadlock rates.
- Hold old snapshots and hinder cleanup of obsolete row versions in MVCC DBMSs.
- Increase WAL volume or data needed for recovery in certain situations.
- Tie up DBMS connections and resources for extended periods.
- Make rollbacks expensive if many changes accumulated.

Avoid:

```text
BEGIN;
UPDATE orders ...;

-- Wait 30 seconds for user confirmation on the UI.
-- Call a payment API over the network.
-- Send an email.
-- Wait for another service to respond.

COMMIT;
```

Split this into short transactions, store meaningful intermediate states, and use an outbox/workflow to interact with external systems.

### 16.1. Do Not Leave Transactions Hanging by Forgetting Commit/Rollback

A connection can be left in an open transaction state. In PostgreSQL, this can hold resources and snapshots, impacting other operations.

Applications should:

- Use automatic transaction management constructs (transaction context / try-finally) provided by the driver or framework.
- Always commit or roll back on every code path.
- Configure appropriate timeouts for statements and transactions.
- Monitor long-running open transactions.
- Never reuse a connection that is in an errored state without rolling back.

## 17. Testing Failure Cases to Understand Transactions

A good way to learn is to identify **which step fails** and predict the final data state after commit or rollback.

### 17.1. Constraint Error Mid-Transaction

```sql
BEGIN;

INSERT INTO accounts (
    account_id, owner_name, currency_code, balance_vnd
) VALUES (10, 'Dũng', 'VND', 100000);

-- Error: negative balance violates CHECK.
UPDATE accounts
SET balance_vnd = -1
WHERE account_id = 10;

-- In PostgreSQL, the transaction is in an aborted state.
-- Must roll back; cannot simply proceed to COMMIT as usual.
ROLLBACK;
```

After rollback, account row 10 also does not exist. This illustrates atomicity.

### 17.2. An UPDATE Finding No Rows Is Not Automatically an SQL Error

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd + 1000
WHERE account_id = 999;

COMMIT;
```

The statement can succeed syntactically and update **0 rows**. If business logic requires account 999 to exist, the application must check the number of updated rows. The DBMS cannot infer on its own that "0 rows" is a business failure.

### 17.3. Rollback Does Not Undo Previously Committed Transactions

```sql
BEGIN;
UPDATE accounts
SET balance_vnd = balance_vnd - 1000
WHERE account_id = 1;
COMMIT;

BEGIN;
UPDATE accounts
SET balance_vnd = balance_vnd + 1000
WHERE account_id = 2;
ROLLBACK;
```

The first transaction has committed, so it is unaffected by the second transaction's rollback. Transaction boundaries are critical: **rollback only undoes uncommitted work belonging to the current transaction**.

## 18. Practice Exercises: From Business Operation to Transaction

These exercises use the concepts and schemas `accounts`, `transfers`, `inventory`, `shop_orders`, and `shop_order_items` from above. When testing write statements, use a practice environment and `ROLLBACK` if you want to preserve sample data.

### Exercise 1 — Identify Statement Count and Invariants

A request to transfer 200,000 VND from A to B needs to debit the source, credit the destination, and record history.

**Question:** How many data changes are involved? Which changes must succeed together?

**Answer:** At least three logical changes: updating the source balance, updating the destination balance, and inserting history. If business rules require consistent balances and history, they must reside in the same local transaction.

### Exercise 2 — Predict Failure Without a Transaction

Three money transfer statements commit individually. The second statement fails.

**Answer:** The first statement may have committed and debited the source; the second statement did not credit the destination; the third did not run or did not write. A partial state can persist.

### Exercise 3 — Write a Transfer Transaction

Write `BEGIN`, debit 100,000 from account 1 if sufficient funds exist, credit 100,000 to account 2, insert a row into `transfers`, then `COMMIT`.

**Criteria:** Must verify exactly one source row and one destination row were updated; if any mandatory step fails, roll back.

### Exercise 4 — Explain ACID

Given an order placement example involving order creation, stock deduction, and adding line items, explain:

- What does Atomicity protect?
- What constraints support Consistency?
- When is Isolation needed?
- When does Durability apply?

**Suggested Answer:** Atomicity prevents the order and inventory from being half-persisted; Consistency is supported by FK, CHECK, NOT NULL, and business rules; Isolation handles two customers buying the last unit concurrently; Durability applies after a successful commit.

### Exercise 5 — UPDATE Returning 0 Rows

```sql
UPDATE inventory
SET available_qty = available_qty - 1
WHERE product_id = 101
  AND available_qty >= 1
RETURNING product_id;
```

**Question:** If no row is returned, did the SQL statement necessarily fail with an error? What should the application do?

**Answer:** No. The statement can be valid while updating 0 rows because the product does not exist or stock is insufficient. If reserving stock is mandatory, the application rolls back the transaction and reports insufficient stock or product not found according to business rules.

### Exercise 6 — Using SAVEPOINT

An order may apply an optional coupon. If the coupon is invalid, the draft order can still be created.

**Question:** Where should `SAVEPOINT` be placed, and what gets rolled back?

**Answer:** Create the order before the savepoint; set the savepoint before the coupon operation; if the coupon fails, roll back to the savepoint, handle the error, and continue with the valid parts. Do not use savepoints to mask errors in mandatory steps.

### Exercise 7 — Lost Update

Two transactions both read a balance of 500,000. One deducts 100,000, and the other deducts 200,000 by writing absolute values computed from the stale balance.

**Answer:** One update can overwrite the other. Use `UPDATE ... SET balance = balance - amount WHERE balance >= amount`, locking, or optimistic versioning with conflict handling.

### Exercise 8 — Deadlock

Transaction A locks account 1 then 2; transaction B locks account 2 then 1.

**Question:** Why does a deadlock occur? How do you reduce the risk?

**Answer:** Each transaction holds one lock and waits for the other lock. Lock accounts in a consistent ID order, keep transactions short, and retry the entire transaction if the DBMS aborts it due to deadlock.

### Exercise 9 — READ COMMITTED

Transaction A reads a balance of 500,000. Transaction B updates and commits 400,000. Transaction A reads again inside the same transaction under PostgreSQL `READ COMMITTED`.

**Answer:** The second read can see 400,000 because each statement uses a fresh snapshot. This is not a dirty read.

### Exercise 10 — SERIALIZABLE

A transaction under `SERIALIZABLE` hits a serialization failure.

**Question:** Is re-running just the last UPDATE statement enough?

**Answer:** Usually no. You must retry the entire transaction because earlier decisions may have relied on the snapshot or conflict that caused the transaction to be aborted.

### Exercise 11 — Retrying After Timeout

A client sends a transfer request and loses the connection before receiving the result. It does not know whether commit occurred.

**Question:** How do you prevent transferring money twice when the client resends?

**Answer:** Use a unique `request_id`/idempotency key, store the key with the business change inside the transaction, and look up the prior result when receiving the same request again.

### Exercise 12 — Transactions and Email

The system saves an order successfully and then sends an email; the email fails.

**Question:** Can a DB rollback revoke an email or guarantee re-sending?

**Answer:** No. Record an outbox event in the same transaction as the order; a worker sends after commit, with retries and idempotent consumers.

### Exercise 13 — Distinguishing Transactions from Sagas

Orders, inventory, and payments reside in three services with three separate databases.

**Question:** Does a `BEGIN ... COMMIT` in the order database cover all three?

**Answer:** No. Each DBMS has local transactions. A Saga with workflow state and compensating actions can be used; compensation is a new business operation, not a rollback of the old transaction.

### Exercise 14 — Defining Transaction Boundaries

An order process creates an order, reserves stock, waits 2 minutes for the user to choose a shipping method, pays via API, and then confirms the order.

**Question:** Should one DBMS transaction remain open for those two minutes and during the API call?

**Answer:** Usually no. Split into short transactions, store intermediate states, use outbox/Saga patterns, and handle timeouts/retries.

### Exercise 15 — Checking After Rollback

Run a transaction that inserts a new account and then executes `ROLLBACK`. Afterward, query the inserted ID.

**Answer:** No row is saved after rollback. If an earlier transaction already committed, a subsequent transaction's rollback does not affect it.

## 19. Design Checklist for Multi-Statement Business Operations

Before implementing a transaction, answer:

- [ ] What final outcome does the business operation need to achieve?
- [ ] Which tables/rows need to be read and modified?
- [ ] Which changes **must succeed or fail together**?
- [ ] Does the transaction boundary cover exactly those changes?
- [ ] Which constraints protect PK, FK, value domains, and uniqueness?
- [ ] Do mandatory `UPDATE`/`DELETE` statements check the affected row count?
- [ ] Are there atomic write conditions like `WHERE balance >= amount` or `WHERE stock >= quantity`?
- [ ] Are there concurrent conflicts, lost updates, write skew, or deadlocks to consider?
- [ ] Is the isolation level appropriate, and does the application retry the entire transaction when needed?
- [ ] Do multi-row locks follow a consistent order?
- [ ] Is the transaction ever held open while waiting for users or calling external services?
- [ ] Is there an idempotency key to handle resent requests after timeouts?
- [ ] Is an outbox record written if events need to be published after commit?
- [ ] Is there a compensation/Saga flow if the workflow spans multiple services?
- [ ] Are all error paths, rollbacks, savepoints, and aborted transactions handled properly?
- [ ] Have you tested success, out-of-stock, insufficient funds, constraint errors, timeouts, retries, and two concurrent requests?
- [ ] Have you measured transaction duration, lock waits, deadlocks, and retry counts under realistic runs?

## 20. Summary

A **business operation** may require multiple data statements because a single user-visible result often involves multiple rows, tables, and invariants. If each statement commits individually, an error midway can leave a partial state behind. A **transaction** establishes a boundary so related data changes are committed together or rolled back when they cannot complete.

Five principles to remember:

1. **Define boundaries from the business domain.** Group changes that must succeed or fail together; do not cram an entire long network workflow into one transaction.
2. **Use ACID accurately.** Atomicity groups changes; Consistency relies on constraints and business rules; Isolation handles concurrency; Durability protects committed data.
3. **Combine transactions with constraints and row-count checks.** An SQL statement that executes without error but updates 0 rows can still be a business failure.
4. **Design for concurrency and retries.** Conditional updates, consistent lock ordering, suitable isolation, full-transaction retries, and idempotency keys help prevent common bugs.
5. **Decouple external systems from local transactions.** Use an outbox, idempotent consumers, or Sagas when coordinating multiple services.

The critical question before writing `BEGIN` is not simply **"how many SQL statements are there?"**, but **"which changes together form a single business outcome, and if a step fails, what state must the system return to?"**. Answering that clearly helps set proper transaction boundaries, keep data consistent, and build applications that recover gracefully when errors occur or multiple users operate concurrently.
