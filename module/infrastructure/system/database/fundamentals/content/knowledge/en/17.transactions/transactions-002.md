# Transaction Boundaries, Starting, Committing, and Rolling Back

> **Chapter:** Transactions  
> **Module:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, tables, keys, integrity constraints, SQL, transactions, concurrent access, indexes, connectivity, and data operations.  
> **Illustrative DBMS:** PostgreSQL. Application examples use Python `psycopg 3`, Node.js `pg`, and Java JDBC.

A business operation often consists of multiple SQL statements, yet the user expects to see **one complete outcome**. Transferring money requires debiting the sender account balance, crediting the receiver account balance, and recording the transaction history. If debiting succeeds but crediting fails, the data becomes wrong. If history is recorded while the balance update fails, the system no longer reflects a single coherent truth.

A **transaction** groups a set of database operations into a single unit of work with a clear boundary. The application starts the transaction, executes the related statements, and either **confirms (`COMMIT`)** to persist all changes or **undoes (`ROLLBACK`)** to discard uncommitted changes. All operations within a transaction must execute on the **same database session/connection**.

This lesson focuses on defining proper transaction boundaries, starting and ending transactions, handling errors, using savepoints, and understanding transaction limits under concurrent access or side effects outside the database.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what a transaction is and why a business operation may require multiple SQL statements in the same transaction.
2. Identify **start/end boundaries** and choose the right timing for `BEGIN`, `COMMIT`, or `ROLLBACK`.
3. Distinguish **autocommit** from explicit transactions.
4. Explain the four ACID properties and the limits of each property.
5. Perform multi-step atomic operations using PostgreSQL.
6. Handle errors inside transactions, understand failed transaction states, and use `SAVEPOINT` when partial rollback is needed.
7. Use a single connection/client across the entire transaction in Python, Node.js, and JDBC.
8. Distinguish **atomicity** from **isolation**, understanding why transactions do not automatically resolve all concurrency contention.
9. Recognize deadlocks, serialization failures, and cases requiring full-transaction retries.
10. Understand that rollback does not undo sent emails, HTTP requests, published messages, or any side effects outside the database.
11. Apply idempotency and the transactional outbox pattern for retryable operations or event publishing.
12. Design short, testable transactions with handling procedures when the `COMMIT` outcome is unknown.

## 2. What Is a Transaction and Where Does Its Boundary Lie?

A **transaction** is a sequence of database operations processed by the DBMS as one logical unit. An explicit boundary typically looks like:

```sql
BEGIN;

-- One or more SQL statements belonging to the same business operation.

COMMIT;
```

If a step fails and the application decides it cannot proceed:

```sql
BEGIN;

-- Operations already executed that should not be kept.

ROLLBACK;
```

Three critical points in time:

- **BEGIN:** starts an explicit transaction.
- **COMMIT:** confirms all changes belonging to the transaction.
- **ROLLBACK:** discards uncommitted changes in the current transaction.

Transaction boundaries should correspond to **a business unit requiring consistency**. For example, creating an order might involve creating the order header, creating order lines, writing audit/outbox records, and updating related status. If those steps must succeed or fail together, they belong in the same transaction.

### 2.1. A Transaction Does Not Have to Contain Only One SQL Statement

A single `UPDATE` statement is already executed by the database as a statement-level unit. When multiple statements must be coordinated, define an appropriate transaction boundary.

Money transfer example:

1. Check and lock the relevant accounts.
2. Debit the sender account.
3. Credit the receiver account.
4. Record the transfer history.
5. Confirm everything.

If step 4 fails, steps 2 and 3 must also be undone. That is why a transaction is needed.

### 2.2. A Transaction Must Use the Same Session/Connection

`BEGIN` opens a transaction on **one session/connection**. Subsequent statements must run on that same session until `COMMIT` or `ROLLBACK`.

If `BEGIN` runs on connection A while `UPDATE` runs on connection B, the update **is not inside transaction A**. This commonly happens when using a connection pool and calling an API that checks out a separate connection per SQL statement.

### 2.3. Boundaries Should Not Span User Think Time

Do not open a transaction when a user begins filling out a form and keep it open for several minutes waiting for them to click "Save." During that time, connections and locks can be held, causing contention and interfering with database maintenance.

Start the transaction **right before the group of database operations needing atomicity**, execute them quickly, commit or roll back, and then return the response.

```mermaid
flowchart TD
    A["BEGIN: open transaction boundary"] --> B["Execute DB operations"]
    B --> C{"All business conditions met?"}
    C -->|Yes| D["COMMIT: confirm all changes"]
    C -->|No| E["ROLLBACK: discard uncommitted changes"]
    D --> F["Return confirmed result"]
    E --> G["Return error / allow retry"]
```

## 3. Autocommit and Explicit Transactions

Many database clients default to **autocommit**: each statement is treated as its own transaction if the application does not open an explicit transaction.

Example when autocommit is enabled:

```sql
UPDATE accounts
SET balance_vnd = balance_vnd - 300000
WHERE account_id = 101;

UPDATE accounts
SET balance_vnd = balance_vnd + 300000
WHERE account_id = 202;
```

The two statements can be committed separately. If the first succeeds and the second errors, funds are deducted without being credited. These are **two separate transactions**, not a single atomic transfer operation.

To combine them:

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 300000
WHERE account_id = 101;

UPDATE accounts
SET balance_vnd = balance_vnd + 300000
WHERE account_id = 202;

COMMIT;
```

### 3.1. Autocommit Defaults Depend on Client/Driver

Do not assume every library shares the same default mode:

| Environment | Common Behavior |
|---|---|
| PostgreSQL outside a transaction block | Each statement runs in an implicit transaction |
| psql | `AUTOCOMMIT` is enabled by default |
| Node.js `pg` | Individual queries run in implicit transactions if `BEGIN` is not sent |
| Java JDBC | `autoCommit` typically defaults to `true` |
| Python `psycopg 3` | Connection defaults to `autocommit=False`; the first statement may implicitly open a transaction |

In `psycopg`, even a `SELECT` can open a transaction when autocommit is off. If you hold a connection open without committing or rolling back, the application can leave the transaction in the **idle in transaction** state. Always check the transaction management semantics of the specific driver you are using.

### 3.2. Autocommit Does Not Mean "No Transaction"

Even when an application does not send `BEGIN`, the database still executes a statement within an implicit transaction unit to preserve statement-level atomicity. The difference is that the application **is not grouping multiple statements into a boundary it controls**.

### 3.3. When to Use Autocommit?

It is suitable for independent operations that do not require coordinating multiple statements, such as a simple read query or a single conditional update statement. When a business operation consists of multiple interdependent steps, use an explicit transaction.

## 4. The Four ACID Properties

ACID refers to four foundational properties commonly used to describe transactions:

| Property | Meaning | Money Transfer Example |
|---|---|---|
| **Atomicity** | Changes in a transaction commit together or roll back together | Never leave funds debited without being credited |
| **Consistency** | A transaction preserves defined invariants and constraints | Balance is non-negative; accounts must exist |
| **Isolation** | Concurrent transactions do not observe or overwrite each other in ways that violate the chosen isolation level | Two concurrent withdrawals do not spend the same balance |
| **Durability** | Upon successful commit, changes are durably stored according to the DBMS/config guarantee | After confirmation, balances and history persist per the durability policy |

### 4.1. Atomicity Does Not Define Validity by Itself

A database can successfully commit a transaction where the application allowed a negative balance if there is no `CHECK` constraint or proper update logic. **Consistency depends on modeling and enforcing invariants** through constraints, transaction logic, and business rules.

### 4.2. Isolation Has Specific Levels and Mechanisms

A transaction can be atomic yet still read/write data under an isolation level insufficient for the business logic. `BEGIN`/`COMMIT` does not automatically mean all transactions run strictly serially.

PostgreSQL defaults to `READ COMMITTED`. `REPEATABLE READ` and `SERIALIZABLE` behave differently and may require row locks or retries. Section 14 covers these distinctions in more detail.

### 4.3. Durability Does Not Mean Every External System Is Updated

A successful `COMMIT` confirms the transaction in the database under the DBMS/configuration's durability policy. It does not automatically send emails, update external caches, or publish messages to a broker.

## 5. Starting, Committing, and Rolling Back in PostgreSQL

Basic commands:

```sql
BEGIN;

-- Read/write data inside the transaction.

COMMIT;
```

Or:

```sql
BEGIN;

-- Operations executed that should not be kept.

ROLLBACK;
```

In PostgreSQL, `START TRANSACTION` can be used instead of `BEGIN`. `END` is a synonym for `COMMIT`. Common practice is using `BEGIN`, `COMMIT`, and `ROLLBACK` for clarity.

### 5.1. COMMIT

`COMMIT` confirms the changes within the transaction. After a successful commit, calling `ROLLBACK` afterward **cannot undo the committed transaction**.

```sql
BEGIN;

UPDATE customers
SET status = 'inactive'
WHERE tenant_id = 10
  AND customer_code = 'C003';

COMMIT;
```

After committing, the new state is confirmed in the database. To change it back, you must execute **a new transaction** with an appropriate compensating operation rather than rolling back the old transaction.

### 5.2. ROLLBACK

`ROLLBACK` discards uncommitted changes in the current transaction:

```sql
BEGIN;

UPDATE customers
SET status = 'inactive'
WHERE tenant_id = 10
  AND customer_code = 'C001';

ROLLBACK;
```

After rollback, customer C001 retains their pre-transaction status. Rollback does not erase previously committed history; it discards pending uncommitted changes.

### 5.3. Errors Mid-Transaction in PostgreSQL

If a statement causes an error inside a transaction, PostgreSQL marks the transaction as **failed/aborted**. Subsequent statements typically return a message such as `current transaction is aborted` until the application rolls back the entire transaction or rolls back to a valid savepoint.

```sql
BEGIN;

INSERT INTO customers (
    tenant_id, customer_code, full_name, city, status
)
VALUES (10, 'C001', 'Duplicate Code', 'Hanoi', 'active');
-- UNIQUE error: transaction is in aborted state.

SELECT * FROM customers;
-- Does not run normally inside an aborted transaction.

ROLLBACK;
```

`UNIQUE(tenant_id, customer_code)` prevents duplicate records. After an error, the application must roll back before reusing the transaction or connection.

## 6. Practice Schema: Transferring Money Between Two Accounts

The running example transfers VND from account A to account B. A valid operation must:

1. Verify the two accounts are distinct and exist.
2. Ensure the sender account has sufficient funds.
3. Debit the sender account.
4. Credit the receiver account.
5. Record the transfer history.
6. Commit all three data changes; if any step fails, roll back.

### 6.1. Creating the Accounts and Transfers Tables

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    owner_name TEXT NOT NULL,
    balance_vnd NUMERIC(18,0) NOT NULL
        CHECK (balance_vnd >= 0)
);

CREATE TABLE transfers (
    transfer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    from_account_id BIGINT NOT NULL
        REFERENCES accounts(account_id),
    to_account_id BIGINT NOT NULL
        REFERENCES accounts(account_id),
    amount_vnd NUMERIC(18,0) NOT NULL
        CHECK (amount_vnd > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (from_account_id <> to_account_id)
);
```

`accounts.balance_vnd` cannot be negative. `transfers.request_id` serves as an illustrative idempotency key: the same transfer request must not be recorded repeatedly. The final `CHECK` prevents the sender and receiver accounts from being identical.

This lab models integer VND units only; multi-currency systems must store and validate **currency code**, scale rules, exchange rates, and fees separately. Never add two balances of different currencies directly.

### 6.2. Loading Sample Data

```sql
INSERT INTO accounts(account_id, owner_name, balance_vnd)
VALUES
    (101, 'Lan', 2000000),
    (202, 'Minh', 500000),
    (303, 'Hoa', 0);
```

Initial state:

| account_id | Account Owner | balance_vnd |
|---:|---|---:|
| 101 | Lan | 2,000,000 |
| 202 | Minh | 500,000 |
| 303 | Hoa | 0 |
| **Total** | | **2,500,000** |

Transferring 300,000 VND from 101 to 202 must produce:

| account_id | Account Owner | Balance After |
|---:|---|---:|
| 101 | Lan | 1,700,000 |
| 202 | Minh | 800,000 |
| 303 | Hoa | 0 |
| **Total** | | **2,500,000** |

The total amount in the example is conserved because there are no fees or money creation/destruction. This is a **business invariant** to verify; a non-negative balance constraint alone does not prove total money conservation.

## 7. Executing a Transfer Within a Transaction

An explicit transaction in PostgreSQL:

```sql
BEGIN;

-- 1. Lock both accounts in a consistent ID order.
SELECT account_id
FROM accounts
WHERE account_id IN (101, 202)
ORDER BY account_id
FOR UPDATE;

-- Application verifies exactly two accounts were returned.
-- If an account is missing, ROLLBACK and return an error.

-- 2. Debit the sender account while checking sufficient balance.
UPDATE accounts
SET balance_vnd = balance_vnd - 300000
WHERE account_id = 101
  AND balance_vnd >= 300000
RETURNING balance_vnd;

-- Application must confirm exactly one row was updated.
-- If not, ROLLBACK.

-- 3. Credit the receiver account.
UPDATE accounts
SET balance_vnd = balance_vnd + 300000
WHERE account_id = 202
RETURNING balance_vnd;

-- Application must confirm exactly one row was updated.
-- If not, ROLLBACK.

-- 4. Record transfer history.
INSERT INTO transfers (
    request_id, from_account_id, to_account_id, amount_vnd
)
VALUES (
    '11111111-1111-4111-8111-111111111111',
    101, 202, 300000
);

-- 5. Only confirm when all steps succeed.
COMMIT;
```

These commands must execute in the **same session**. In an interactive script, the operator can observe the returned row counts; in an application, code must check the updated row count and decide to roll back when conditions are not met.

### 7.1. Why Lock Rows First?

`SELECT ... FOR UPDATE` acquires row locks on both accounts and holds them until the transaction ends. Other transactions trying to lock or modify the same rows must wait according to PostgreSQL locking rules.

Sorting by `account_id` before locking ensures transfers follow **a consistent lock order**, reducing deadlock risk when A→B occurs concurrently with B→A. This convention must be followed by all related write paths; it does not eliminate all deadlock possibilities in large systems.

### 7.2. Why Check Sufficient Funds Directly Inside UPDATE?

`WHERE balance_vnd >= 300000` causes the check condition and the update to be evaluated by the database in the same statement. If the account lacks sufficient funds, the statement updates 0 rows.

The application must inspect the **row count/RETURNING result**. If there is no row, it must not proceed to credit funds and record history.

### 7.3. Why Record History Inside the Transaction Too?

If debiting/crediting succeeds but `INSERT transfers` fails due to a duplicate `request_id` or constraint error, the transaction must roll back both balance changes. That prevents a transfer from appearing in balances without a corresponding history record.

### 7.4. Conditions That Must Be Checked

- `from_account_id != to_account_id`.
- The amount is a positive integer within limits.
- Both accounts exist and are permitted to transact.
- Both accounts share the same currency or have explicit conversion rules.
- The source account has sufficient balance.
- Both account updates succeed for exactly one row each.
- Recording history does not conflict on idempotency.
- Commit only after all conditions are met.

## 8. When Must You ROLLBACK?

A transaction should roll back when the entire business operation cannot complete or a mandatory invariant is not satisfied.

| Situation | Action |
|---|---|
| Sender account does not exist | Rollback |
| Receiver account does not exist | Rollback |
| Both accounts are identical | Reject beforehand or rollback |
| Amount is 0 or negative | Reject via validation before transaction |
| Insufficient balance | Rollback |
| UPDATE affects 0 or unexpectedly many rows | Rollback and investigate |
| FK/CHECK/UNIQUE fails | Rollback, or handle with savepoint if designed for it |
| Connection error before commit | Determine status; do not assume committed |
| COMMIT succeeded | Cannot roll back that transaction anymore |

### 8.1. Illustrating Insufficient Funds

Starting with account 101 holding 2,000,000 VND, attempt to transfer 3,000,000:

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 3000000
WHERE account_id = 101
  AND balance_vnd >= 3000000
RETURNING balance_vnd;

-- No rows returned: account has insufficient balance.
ROLLBACK;
```

No balance changes are persisted. `CHECK(balance_vnd >= 0)` also acts as a final safeguard if another update path tries to write a negative value.

### 8.2. Do Not Continue a Transaction After an Unhandled Error

In PostgreSQL, after a constraint or statement error in a transaction, you need an appropriate `ROLLBACK` or `ROLLBACK TO SAVEPOINT`. Catching an exception in code and continuing to send other SQL statements without recovering the transaction state causes the error `current transaction is aborted`.

### 8.3. Rollback Does Not Reverse Committed Transactions

If money has been transferred and committed successfully, returning it requires creating **a compensating transaction** (such as transferring the funds back) with its own history according to business rules. You cannot call `ROLLBACK` later to erase an already-committed transaction.

## 9. SAVEPOINT: Partial Rollback Inside a Large Transaction

Sometimes a business operation has mandatory main steps and an optional secondary step that can be skipped. `SAVEPOINT` marks a position inside a transaction so you can return there without discarding all prior operations.

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 101
  AND balance_vnd >= 100000;

SAVEPOINT optional_step;

-- Suppose the secondary step might fail.
INSERT INTO transfer_notes(transfer_id, note)
VALUES (999, 'Additional note');

-- If the secondary step errors and the application decides to skip it:
ROLLBACK TO SAVEPOINT optional_step;
RELEASE SAVEPOINT optional_step;

-- Changes before the savepoint remain inside the transaction.
COMMIT;
```

The `transfer_notes` table only illustrates a hypothetical secondary table; you must create the table and ensure valid foreign keys before running the example.

### 9.1. SAVEPOINT Is Not an Independent Transaction

- `SAVEPOINT` creates a marker inside the current transaction.
- `ROLLBACK TO SAVEPOINT` undoes changes made after that marker.
- `RELEASE SAVEPOINT` removes the marker; it does not commit the outer transaction.
- The final `COMMIT` still decides whether the remaining changes are saved.

If the outer transaction rolls back, changes both before and after the savepoint are discarded.

### 9.2. PostgreSQL Does Not Have Nested BEGINs as Nested Transactions

Calling `BEGIN` when already inside a transaction does not create an independent transaction that can commit separately. Use `SAVEPOINT` for partial rollback. Libraries exposing a "nested transaction" API typically implement it using savepoints when an outer transaction already exists.

### 9.3. When Should Savepoints Be Used?

Use them when a secondary step is allowed to fail while the main business operation can still continue according to clear rules. Do not abuse them to swallow all errors: if the secondary step is actually mandatory (such as writing to a ledger), rolling back the entire transaction is the right behavior.

## 10. Python `psycopg 3`: Managing Transactions With Context Managers

In `psycopg 3`, connections default to `autocommit=False`. The connection context manager commits if the block exits normally, rolls back if an exception escapes, and closes the connection when exiting the context.

```python
import psycopg

def transfer_money(dsn, from_id, to_id, amount, request_id):
    if from_id == to_id:
        raise ValueError("Sender and receiver accounts must differ")
    if amount <= 0:
        raise ValueError("Amount must be greater than 0")

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT account_id
                FROM accounts
                WHERE account_id = ANY(%s::BIGINT[])
                ORDER BY account_id
                FOR UPDATE
                """,
                ([from_id, to_id],)
            )
            locked = cur.fetchall()
            if len(locked) != 2:
                raise ValueError("Could not find both accounts")

            cur.execute(
                """
                UPDATE accounts
                SET balance_vnd = balance_vnd - %s
                WHERE account_id = %s
                  AND balance_vnd >= %s
                RETURNING balance_vnd
                """,
                (amount, from_id, amount)
            )
            if cur.fetchone() is None:
                raise ValueError("Insufficient balance or invalid account")

            cur.execute(
                """
                UPDATE accounts
                SET balance_vnd = balance_vnd + %s
                WHERE account_id = %s
                RETURNING balance_vnd
                """,
                (amount, to_id)
            )
            if cur.fetchone() is None:
                raise ValueError("Could not update receiver account")

            cur.execute(
                """
                INSERT INTO transfers (
                    request_id, from_account_id,
                    to_account_id, amount_vnd
                )
                VALUES (%s, %s, %s, %s)
                """,
                (request_id, from_id, to_id, amount)
            )

    # Reached only after the connection context commits successfully.
```

If any statement or validation inside the block raises an exception, the exception escapes the connection context and the transaction is rolled back. The illustrative function does not return a specific value; an application can return a receipt after commit succeeds.

**Note:** `psycopg` may automatically open a transaction on the first executed statement because autocommit is off by default. If you want to manage autocommit or nested transactions explicitly, read the API documentation for your exact version; do not mix automatic context commits with manual commits unless you understand the lifecycle.

## 11. Node.js `pg`: All Statements in a Transaction Use the Same Client

With `pg`'s connection pool, acquire one client and use that client for `BEGIN`, all operations, and `COMMIT` or `ROLLBACK`.

```javascript
async function transferMoney(pool, fromId, toId, amount, requestId) {
  if (fromId === toId) {
    throw new Error("Sender and receiver accounts must differ");
  }
  if (!Number.isSafeInteger(amount) || amount <= 0) {
    throw new Error("Invalid amount");
  }

  const client = await pool.connect();
  let released = false;

  try {
    await client.query("BEGIN");

    const locked = await client.query(
      "SELECT account_id FROM accounts " +
      "WHERE account_id = ANY($1::BIGINT[]) " +
      "ORDER BY account_id FOR UPDATE",
      [[fromId, toId]]
    );

    if (locked.rowCount !== 2) {
      throw new Error("Could not find both accounts");
    }

    const debit = await client.query(
      "UPDATE accounts " +
      "SET balance_vnd = balance_vnd - $1 " +
      "WHERE account_id = $2 AND balance_vnd >= $1 " +
      "RETURNING balance_vnd",
      [amount, fromId]
    );

    if (debit.rowCount !== 1) {
      throw new Error("Insufficient balance");
    }

    const credit = await client.query(
      "UPDATE accounts " +
      "SET balance_vnd = balance_vnd + $1 " +
      "WHERE account_id = $2 RETURNING balance_vnd",
      [amount, toId]
    );

    if (credit.rowCount !== 1) {
      throw new Error("Could not update receiver account");
    }

    await client.query(
      "INSERT INTO transfers " +
      "(request_id, from_account_id, to_account_id, amount_vnd) " +
      "VALUES ($1, $2, $3, $4)",
      [requestId, fromId, toId, amount]
    );

    await client.query("COMMIT");
    return { committed: true };
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch (rollbackError) {
      // Do not reuse the connection if rollback also fails.
      client.release(rollbackError);
      released = true;
    }
    throw error;
  } finally {
    if (!released) {
      client.release();
    }
  }
}
```

This code demonstrates using the same client and avoiding double-releasing if rollback fails. Production applications still need to handle broken connections, errors during `COMMIT`, and unknown outcomes; never assume a lost connection guarantees the transaction rolled back.

### 11.1. Common Mistake With Pools

```javascript
// WRONG: BEGIN may run on one connection...
await pool.query("BEGIN");

// ...while UPDATE acquires a different connection.
await pool.query(
  "UPDATE accounts SET balance_vnd = balance_vnd - $1 WHERE account_id = $2",
  [100000, 101]
);

await pool.query("COMMIT");
```

`pool.query` may check out a different client on each call. Statements are not guaranteed to run inside the same transaction. Acquire one `client` from the pool and use it for the entire sequence.

## 12. Java JDBC: Disable AutoCommit and Manually Commit/Rollback

JDBC typically enables `autoCommit` by default. To include multiple statements in the same transaction, call `setAutoCommit(false)`.

```java
Connection conn = dataSource.getConnection();

try {
    conn.setAutoCommit(false);

    try (PreparedStatement debit = conn.prepareStatement(
            "UPDATE accounts " +
            "SET balance_vnd = balance_vnd - ? " +
            "WHERE account_id = ? AND balance_vnd >= ?")) {

        debit.setBigDecimal(1, amount);
        debit.setLong(2, fromId);
        debit.setBigDecimal(3, amount);

        int changed = debit.executeUpdate();
        if (changed != 1) {
            throw new IllegalStateException("Insufficient balance");
        }
    }

    try (PreparedStatement credit = conn.prepareStatement(
            "UPDATE accounts " +
            "SET balance_vnd = balance_vnd + ? " +
            "WHERE account_id = ?")) {

        credit.setBigDecimal(1, amount);
        credit.setLong(2, toId);

        int changed = credit.executeUpdate();
        if (changed != 1) {
            throw new IllegalStateException("Could not update receiver account");
        }
    }

    conn.commit();
} catch (Exception e) {
    try {
        conn.rollback();
    } catch (SQLException rollbackError) {
        e.addSuppressed(rollbackError);
    }
    throw e;
} finally {
    conn.close();
}
```

This example omits row locking and writing to `transfers` to focus on the JDBC API; in a real application, include them in the same transaction and perform the data and identity checks shown in Section 7.

After the transaction, if the connection is reused rather than closed, restore `autoCommit` according to your pool/connection manager's contract. Never mutate the state of a pooled connection without understanding its lifecycle.

## 13. Transactions and Concurrency: Atomicity Is Not Isolation

Transactions guarantee that a group of operations commits or rolls back together. However, multiple transactions can run concurrently and read/write the same row. **Atomicity alone does not resolve all contention.**

For example, two customers simultaneously order the last item in stock:

1. T1 reads stock = 1.
2. T2 reads stock = 1.
3. T1 decides to buy 1.
4. T2 also decides to buy 1.
5. If both update using the value computed in the application without locking or rechecking, the system can oversell or overwrite results.

### 13.1. Using Conditional Updates

```sql
UPDATE inventory
SET available_qty = available_qty - $1
WHERE product_id = $2
  AND available_qty >= $1
RETURNING available_qty;
```

If `row count` equals 1, the update is accepted; if 0, stock is insufficient or the product does not exist. When this operation is inside an order creation transaction, a failure in a subsequent step rolls back the stock deduction together with the order.

### 13.2. Using `SELECT ... FOR UPDATE` When You Need to Read Before Deciding

```sql
BEGIN;

SELECT available_qty
FROM inventory
WHERE product_id = 10
FOR UPDATE;

-- Application checks stock and updates while the row is locked.

UPDATE inventory
SET available_qty = available_qty - 1
WHERE product_id = 10;

COMMIT;
```

The row lock is held until commit or rollback. Other transactions trying to lock or modify the same row must wait. However, ensure all write paths follow this logic, verify the row exists, and handle timeouts.

### 13.3. PostgreSQL Isolation Levels

| Level | General Meaning |
|---|---|
| `READ COMMITTED` | Each statement sees an appropriate snapshot as of statement start; PostgreSQL's default |
| `REPEATABLE READ` | Reads within a transaction use a stable snapshot; PostgreSQL uses snapshot isolation and may still encounter certain serialization anomalies |
| `SERIALIZABLE` | Aims to ensure outcomes equivalent to a serial order; PostgreSQL may abort a transaction when detecting conflicts requiring retry |

Example of starting a transaction with an isolation level:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

-- Operations needing protection according to business logic.

COMMIT;
```

If PostgreSQL returns `serialization_failure` (SQLSTATE `40001`), the application may need to **retry the entire transaction** using a bounded retry count and backoff policy. Do not re-run just the final statement because earlier decisions were based on a snapshot that is no longer valid.

### 13.4. Transactions Do Not Automatically Lock All Data

At the default isolation level, a transaction does not lock every row it reads. Use explicit locking or an isolation level suited to the business invariant. Broader and longer-held locks increase contention risk.

## 14. Deadlocks and Transaction Retries

A **deadlock** occurs when transactions hold locks that each other needs, forming a wait cycle. For example:

- T1 locks account 101 and waits for 202.
- T2 locks account 202 and waits for 101.

The database detects the wait cycle and aborts one transaction to unblock the system. PostgreSQL typically returns SQLSTATE `40P01`.

### 14.1. Reducing Deadlocks With Consistent Lock Ordering

If all transfer operations lock accounts in ascending `account_id` order, T1 and T2 attempt to acquire locks in the same order. This reduces a common source of deadlocks.

However, deadlocks can still arise when transactions lock additional tables, triggers, or resources in different orders. Inspect logs and establish locking conventions across the entire flow.

### 14.2. Retrying the Right Unit

For `40001` or certain `40P01` cases, retrying usually requires re-running **the entire transaction from the beginning**, because all data read and decisions made within the aborted transaction are discarded.

Procedure:

1. Roll back the failed transaction (or verify the driver rolled it back).
2. Wait briefly with backoff and jitter.
3. Start a new transaction.
4. Re-read the latest data.
5. Recompute decisions and re-execute the entire flow.
6. Bound the retry attempts and return an error if it still fails.

Do not retry indefinitely; do not retry non-transient errors such as invalid data, missing permissions, or `CHECK` violations.

### 14.3. Retries Require Idempotency

If a transaction produces side effects outside the database, re-running the entire transaction could send duplicate emails, double-charge, or publish duplicate messages. Design an **idempotency key** or outbox, and never call external services inside a transaction assuming rollback will undo them.

## 15. Unknown COMMIT Outcomes: Network Errors and Idempotency

A subtle situation: the application sends `COMMIT`, but the connection drops before receiving a response. What happened?

- The database may have committed, and the response was lost.
- Or the database did not commit.
- The client cannot conclude which occurred simply from not receiving a response.

This is an **unknown outcome from the client's perspective**; do not assume "error means rollback."

### 15.1. Idempotency Keys in the Transfer Example

The `transfers` table has `request_id UUID UNIQUE`. The application generates a unique ID for **one business request** and preserves that ID across retries of the same request.

If the client loses the connection during commit:

1. Client reconnects.
2. Looks up `request_id`.
3. If a transfer matching the request details already exists, returns the completed result.
4. If not found, may retry according to the designed protocol.
5. If the same request ID appears with a different payload, reject and investigate.

The `UNIQUE` constraint is the database-level safeguard; checking in code before inserting is insufficient against two concurrent requests.

### 15.2. A Request ID Must Bind to an Immutable Payload

Never reuse a `request_id` for a different amount or different pair of accounts. You can also store a hash or normalized payload to verify a retried request matches the original content. Otherwise, an old request could be mistaken for a new one.

### 15.3. Idempotency Does Not Mean Every Operation Runs Only Once

Distributed systems often require retries. The practical goal is that **the same request may be sent again while producing only one valid business effect** enforced by an idempotency key and lookup procedure.

## 16. Rollback Does Not Undo Side Effects Outside the Database

Suppose a transaction:

1. Debits an account.
2. Calls an email-sending API.
3. Records transfer history.
4. Errors before commit and rolls back.

The already-sent email **is not recalled** by `ROLLBACK`. Likewise, HTTP requests to other services, files written to the filesystem, or messages published to a broker do not vanish automatically.

### 16.1. Transactional Outbox

One design pattern records **events to be published** in an outbox table in the same transaction as the business changes:

```sql
CREATE TABLE outbox_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_key UUID NOT NULL UNIQUE,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
```

Inside the transfer transaction, after updating balances and inserting the transfer:

```sql
INSERT INTO outbox_events (
    event_key, aggregate_type, aggregate_id, event_type, payload
)
VALUES (
    '22222222-2222-4222-8222-222222222222',
    'transfer',
    1,
    'transfer.completed',
    '{"from_account_id":101,"to_account_id":202,"amount_vnd":300000}'::JSONB
);
```

If the transaction rolls back, the outbox row also rolls back. An external worker only publishes events after observing committed rows. The worker must support retries and idempotency because the same event can be published again if a failure occurs between publishing and marking completion.

**An outbox does not send messages by itself**; it creates a durable record so a worker can dispatch them later. Delivery and duplicate handling still require careful design.

### 16.2. Keep Transactions Short

Do not hold row locks while waiting on a payment gateway or sending emails over the network. Perform the database changes requiring atomicity quickly, write the outbox row in the same transaction, commit, and handle external integration asynchronously in a separate flow.

## 17. Long Transactions and Operational Limits

A transaction left open too long can:

- Hold row/table locks, forcing other transactions to wait.
- Hold old snapshots, preventing cleanup of obsolete row versions.
- Hold connections from the pool, exhausting application connections.
- Increase rollback work if a failure occurs late.
- Make monitoring and incident recovery harder.

### 17.1. What to Avoid Inside a Transaction

- Waiting for user input.
- Calling external APIs with unbounded response times.
- Uploading or processing large files.
- Running long loops that do not need to hold a transaction.
- Keeping a connection open while doing non-database work.

### 17.2. PostgreSQL Timeouts

You can set local timeouts per transaction or session:

```sql
BEGIN;

SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';

-- Bounded SQL statements.

COMMIT;
```

`SET LOCAL` applies only to the current transaction. Values like 2 seconds and 10 seconds are examples; production systems must choose based on SLOs and workload type. Timeouts cause the statement to error, and in a PostgreSQL transaction you must roll back or handle via a savepoint.

### 17.3. Read-Only Transactions

PostgreSQL supports:

```sql
BEGIN READ ONLY;

SELECT customer_id, customer_code
FROM customers
WHERE tenant_id = 10;

COMMIT;
```

`READ ONLY` is useful for query groups that must guarantee no writes occur inside the transaction. It does not replace database permissions and does not automatically make queries faster.

## 18. DDL, Sequences, and Counter-Intuitive Rollback Behavior

Many PostgreSQL DDL commands can participate in transactions—for instance, `CREATE TABLE` inside a transaction is normally rolled back along with other changes. However, **not every command is allowed inside a transaction block**. For example, `CREATE INDEX CONCURRENTLY` cannot run inside a normal transaction block.

PostgreSQL sequences also have special behavior: values obtained via `nextval` **are not returned when a transaction rolls back**. Thus IDs can have gaps; this is normal and does not prove data committed.

```sql
CREATE SEQUENCE demo_seq;

BEGIN;
SELECT nextval('demo_seq'); -- e.g. returns 1
ROLLBACK;

SELECT nextval('demo_seq'); -- usually returns 2, does not revert to 1
```

**Do not use sequence continuity as proof that a transaction did not roll back.** Identifier keys usually require uniqueness, not gapless continuity.

## 19. Testing Transactions: Test Both Success and Failure

| Scenario | Result to Verify |
|---|---|
| Valid transfer | Source balance decreases, destination increases, history recorded |
| Insufficient balance | No accounts changed; no new transfer row |
| Destination account does not exist | Source deduction is not retained |
| Identical source and destination accounts | Rejected; no history recorded |
| `INSERT transfer` hits `UNIQUE` error | Balance updates are rolled back |
| Same request resent | Only one valid business outcome takes effect |
| Two concurrent requests on same source | Cannot spend beyond balance |
| Two reverse-direction transfers | May wait or deadlock; handled with retry |
| Connection error before commit | Does not report success when status is unknown |
| Lost response at commit | Looked up via idempotency key |
| Secondary step fails after savepoint | Only work after savepoint rolled back if business allows |
| Full transaction rollback | All uncommitted database changes are gone |

### 19.1. Test Invariants, Not Just One Row

After each test case, check:

- Every account balance is non-negative.
- Total balance changes according to fees/business rules.
- The number of `transfers` rows matches committed requests.
- No duplicate `request_id` transfers exist.
- No outbox record exists if the main transaction rolled back.
- Transaction status and balances do not contradict each other.

### 19.2. Testing Mid-Transaction Failures

A straightforward test in a test environment is intentionally triggering a constraint error after the debit step and verifying the source balance remains unchanged. Never deliberately trigger errors on real production accounts.

### 19.3. Testing Concurrency

Run two transactions on two separate connections, both attempting to withdraw from the same account. Verify the final result against invariants; do not just check whether each request received HTTP 200. Observe lock waits, SQLSTATE codes, retries, and idempotency states.

## 20. Common Mistakes When Managing Transaction Boundaries

| Mistake | Consequence | Fix |
|---|---|---|
| Each statement autocommits separately in a multi-step operation | Part of the operation commits while the rest fails | Use an explicit transaction |
| `BEGIN` on connection A, `UPDATE` on B | Statements are not in the same transaction | Use a single connection/client throughout |
| Forgetting `COMMIT`/`ROLLBACK` | Hanging transaction holds connections/locks | Use context managers or try/catch/finally |
| Catching exception and continuing queries in an aborted transaction | Receives "current transaction is aborted" | Rollback or rollback to savepoint |
| Calling `ROLLBACK` after `COMMIT` expecting to undo data | Cannot undo a committed transaction | Create a compensating transaction per business rules |
| Using nested `BEGIN` as nested transactions | No independent commit boundary as expected | Use `SAVEPOINT` |
| Holding a transaction while calling HTTP/email | Locks and connections held too long; rollback cannot undo side effects | Commit/outbox and process externally |
| Reading balance and computing in app without locks/conditions | Race conditions, lost updates | Atomic `UPDATE`, row locks, or suitable isolation |
| Retrying only the last statement after serialization failure | Earlier decisions relied on an invalid snapshot | Retry the entire transaction |
| No idempotency on client retries | Duplicate transactions recorded | `UNIQUE` request ID and payload verification |
| Treating lost `COMMIT` response as guaranteed rollback | May re-execute an already-committed transaction | Look up by idempotency key |
| Using gapless sequences as a success criterion | Misinterprets gaps caused by rollbacks | Require uniqueness only |
| Overly long or unbounded timeouts | Pool exhaustion, prolonged lock waits | Bound statement/lock/transaction timeouts |
| Emitting external events before commit | Events can publish even if the transaction rolls back | Outbox or reliable coordination mechanism |

## 21. Practice Exercises With Solutions

### Exercise 1 — Defining Boundaries

An order creation operation inserts a header, inserts three line items, and updates inventory. If all four steps must succeed together, where does the transaction start and end?

**Answer:** Start before the first write step; execute header, line items, and inventory updates on the same connection; `COMMIT` only after all steps are valid. If any step fails, `ROLLBACK` everything.

### Exercise 2 — Autocommit

Two `UPDATE` statements run separately with autocommit enabled. The first succeeds, and the second errors. Can you assume the first rolls back?

**Answer:** No. The two statements may have committed as two separate transactions. To make them atomic together, open an explicit transaction before both.

### Exercise 3 — COMMIT and ROLLBACK

After a successful `COMMIT`, does calling `ROLLBACK` undo the committed data?

**Answer:** No. To revert it, you must create a new transaction or compensating operation according to business rules.

### Exercise 4 — Mid-Transaction Constraint Error

In PostgreSQL, an `INSERT` violates `UNIQUE` inside a transaction. Can the application immediately run the next `SELECT` without rolling back?

**Answer:** Not normally; the transaction is in an aborted state. You must `ROLLBACK` the entire transaction or `ROLLBACK TO SAVEPOINT` created before the error.

### Exercise 5 — Transfer With Insufficient Balance

Source has 100,000; the application requests transferring 150,000. The conditional `UPDATE` with `balance >= amount` returns 0 rows. What must happen?

**Answer:** Do not credit the receiver account and do not insert a transfer row. Roll back the transaction and return an "insufficient balance" business error.

### Exercise 6 — Savepoints

A transaction has three mandatory steps and one optional note step. The note step fails, while the three main steps are valid. Which mechanism can undo only the optional step?

**Answer:** Place a `SAVEPOINT` before the optional step; on error, run `ROLLBACK TO SAVEPOINT`, `RELEASE SAVEPOINT`, and continue if business rules permit. Finally, still `COMMIT` the outer transaction.

### Exercise 7 — Nested BEGIN

Does PostgreSQL allow two nested `BEGIN` commands to create two independent transactions that each commit separately?

**Answer:** No. Use `SAVEPOINT` to mark and undo partial work inside the outer transaction.

### Exercise 8 — Connection Pool

An application sends `BEGIN` via `pool.query`, `UPDATE` via `pool.query`, and `COMMIT` via `pool.query`. What is wrong?

**Answer:** Each call may use a different connection. The statements are not guaranteed to share the same transaction. Acquire one client and use it for the entire sequence.

### Exercise 9 — Atomicity and Isolation

A transfer transaction has proper `BEGIN`/`COMMIT`. Does that guarantee two concurrent withdrawal requests cannot spend the same balance?

**Answer:** Not automatically. Concurrency protection is needed, such as conditional `UPDATE`, row locks, or an appropriate isolation level.

### Exercise 10 — Deadlock

T1 locks account 101 then 202; T2 locks 202 then 101. Why can a deadlock happen and how do you reduce the risk?

**Answer:** Each transaction holds a lock the other needs, forming a wait cycle. Enforcing a convention across all paths to lock in ascending `account_id` order reduces this type of deadlock; retries must still be handled.

### Exercise 11 — Serialization Failure

A `SERIALIZABLE` transaction gets SQLSTATE `40001`. Should you retry only the last `UPDATE` statement?

**Answer:** No. The entire transaction and all decisions based on the prior snapshot must be re-executed from the beginning in a new transaction.

### Exercise 12 — Rollback and Email

A transaction inserts an order, sends an email, and then rolls back. Is the email recalled?

**Answer:** No. Email is a side effect outside the database. Write an outbox event inside the transaction, commit, and have a worker send the email; the worker must support retries/idempotency.

### Exercise 13 — Sequences

A transaction calls `nextval` and then rolls back. Can the next call receive a higher ID?

**Answer:** Yes. PostgreSQL sequences do not roll back `nextval` values already allocated. Gaps are normal; sequences primarily provide unique identifiers, not gapless continuity.

### Exercise 14 — Connection Lost During COMMIT

An application receives no response after sending `COMMIT`. Can it be sure the transaction failed?

**Answer:** No. The database may have committed while the response was lost. Look up status by `request_id`/idempotency key before deciding to retry.

### Exercise 15 — Long Transactions

An application opens a transaction and calls an external payment service taking 30 seconds before committing. What are the risks?

**Answer:** Holds connections, locks, and snapshots for a long time, causing contention and timeouts. Rollback does not undo operations already executed on the external service. Design proper business states, outbox/Saga, or coordination workflows.

### Exercise 16 — Same Account ID

If `from_account_id` equals `to_account_id`, what should be done?

**Answer:** Reject before updating and enforce a `CHECK` constraint on the transfer table. Do not treat debiting and re-crediting the same account as a valid money transfer.

### Exercise 17 — Why Record History Inside the Transaction?

If balance updates commit, and recording history in a subsequent autocommit statement fails, what is the problem?

**Answer:** Balances and transfer history become inconsistent. If history is a mandatory part of the operation, it must be written in the same transaction.

### Exercise 18 — Idempotency and UNIQUE

Two requests with the same `request_id` arrive concurrently. Is checking "does it already exist" in application code sufficient?

**Answer:** No, because both can check and see it does not exist before either inserts. A database `UNIQUE` constraint is the final synchronization safeguard; the application handles the conflict and compares payloads.

## 22. Transaction Design and Review Checklist

1. **Which business unit must succeed or fail together?**
2. Does the transaction start right before the group of database operations needing atomicity?
3. Do all SQL statements run on the **same connection/client/session**?
4. Could any path accidentally autocommit a step in the middle of a multi-step operation?
5. Do all success paths `COMMIT` and all error paths `ROLLBACK`?
6. Does the code catch an exception and continue querying while a PostgreSQL transaction is aborted?
7. Are PK/FK/UNIQUE/CHECK constraints protecting invariants?
8. Do `UPDATE` statements verify affected row counts and business conditions?
9. Is data read and then written under concurrency without appropriate locks, conditions, or isolation?
10. Is there a lock ordering convention to reduce deadlocks?
11. Are SQLSTATE `40001`/`40P01` handled with bounded full-transaction retries?
12. Is there an idempotency key when clients or workers can resend requests?
13. If `COMMIT` loses its response, how can the application verify the outcome?
14. Are HTTP calls, emails, filesystem writes, or broker publishes happening inside a transaction?
15. If events must be published, have outbox and duplicate handling been considered?
16. Does the transaction hold connections or locks for long? Are appropriate timeouts set?
17. Are savepoints truly needed and used only for skippable business steps?
18. Is it clear whether the driver enables autocommit?
19. Are success, mid-way failures, constraints, concurrency, and rollbacks tested?
20. Do logs capture enough detail to investigate without exposing sensitive information?

## 23. Core Takeaways

**A transaction defines the boundary of a database unit of work.** Start with `BEGIN` or your driver's transaction API, perform related operations on the **same connection**, and `COMMIT` when all conditions are satisfied or `ROLLBACK` when it cannot complete. If controlled partial rollback is needed, use `SAVEPOINT`; it is not an independent transaction.

Remember these key limits:

- **Autocommit** usually turns each statement into a separate transaction; multi-step operations need explicit boundaries.
- **Atomicity** does not automatically solve **isolation**; concurrent access requires locks, update conditions, or suitable isolation levels.
- After an error in PostgreSQL, a transaction may be marked aborted; roll back or roll back to a savepoint.
- **Rollback does not undo** emails, HTTP requests, files, or messages dispatched outside the database.
- Network errors during `COMMIT` can leave the outcome unknown to the client; idempotency keys and status lookups enable safe retries.
- Transactions should be short, use the right connection, enforce data constraints, and be tested on both success and failure paths.

In **DATABASE_FUNDAMENTALS**, understanding transaction boundaries is the foundation for deeper study of ACID, isolation levels, locking, deadlocks, concurrency, SQL, application connectivity, and DBMS operations. A good transaction must be **correct at every step, yield a deterministic outcome, and recover cleanly when errors occur**.
