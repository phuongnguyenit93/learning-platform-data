# Autocommit Mode and Explicit Transactions

> **Chapter:** Transactions  
> **Module:** DATABASE_FUNDAMENTALS

A customer transfers 100,000 VND from account A to account B. The system must debit A and credit B. If debiting succeeds while crediting fails, the total amount in the system becomes wrong. Therefore, both changes must be treated as **one unit of work**: either both succeed together, or both are cancelled together.

This is why relational databases have **transactions**. When working with SQL, you commonly encounter two ways of managing transaction boundaries:

- **Autocommit:** each statement executes as its own transaction and automatically commits on success, according to the client/driver or connection tool mode.
- **Explicit transaction:** the application or user explicitly opens a transaction, executes one or more statements, and confirms with `COMMIT` or cancels with `ROLLBACK`.

Both approaches are useful. Autocommit is convenient for independent operations; explicit transactions are essential when multiple operations must maintain consistency together. Choosing the wrong boundary can cause data loss, partial updates, prolonged lock holding, or applications reporting success when the business operation has not actually completed.

This lesson belongs to the **DATABASE_FUNDAMENTALS** module, connecting SQL, locks and integrity constraints, ACID transactions, concurrent access, database management systems, and data operations.

## Learning Objectives

After this lesson, you can:

1. Explain how autocommit and explicit transactions differ.
2. Distinguish **a single auto-committed statement** from **multiple statements belonging to the same transaction**.
3. Use `BEGIN`, `COMMIT`, `ROLLBACK`, and `SAVEPOINT` in PostgreSQL.
4. Explain how to handle errors when a statement fails inside an open transaction.
5. Choose transaction boundaries for multi-step operations such as money transfers, reservations, or order creation.
6. Understand the effects of locks, isolation levels, transaction duration, and retry requirements.
7. Recognize differences in autocommit and DDL behavior across DBMSs, drivers, and tools.
8. Establish procedures to verify outcomes, roll back, and recover when connections are interrupted.

## 1. What Is a Transaction?

A **transaction** is a group of database operations managed as a single logical unit. Depending on the outcome, the DBMS confirms the changes or undoes them.

For example, a money transfer includes:

1. Checking that the sender account exists and has sufficient balance.
2. Debiting the sender account.
3. Crediting the receiver account.
4. Recording the transfer transaction if the system has a history table.
5. Confirming all changes.

If step 3 or step 4 fails, the system must not leave behind a result where only the sender account was debited. An explicit transaction groups the operations within the same commit/rollback boundary.

### 1.1. Four ACID Properties

| Property | Name | Meaning |
|---|---|---|
| **A** | Atomicity | Changes in the transaction are confirmed together or cancelled per transaction mechanics |
| **C** | Consistency | The transaction must preserve defined data constraints and invariants |
| **I** | Isolation | Concurrent transactions are coordinated per isolation level; observed results depend on this level |
| **D** | Durability | Committed changes persist according to the DBMS's storage and recovery mechanisms |

ACID does not mean the DBMS automatically understands every business rule. For instance, the DBMS can check `balance >= 0` if an appropriate `CHECK` constraint exists, but it does not automatically know "each customer may transfer at most 5 times per day" unless that rule is modeled and enforced.

### 1.2. Transaction Boundaries Matter More Than Statement Count

A transaction may contain only **one statement**, or it may contain many statements. A multi-row `INSERT` statement is still a single statement; if it fails, the DBMS handles statement-level atomicity per DBMS rules.

Distinguish clearly:

- **A statement:** a single SQL execution unit.
- **A transaction:** a commit/rollback boundary enclosing one or more operations.
- **A business request:** may span multiple transactions and external non-DBMS operations; it does not always correspond 1:1 to a single SQL transaction.

If a business request sends an email after commit, SQL `ROLLBACK` cannot recall the sent email. Separate integration design is needed in that case.

## 2. Autocommit: Each Statement Commits Itself

**Autocommit** is a mode in which each statement runs as an independent transaction and is automatically confirmed upon success, provided no explicit transaction is open.

Example:

```sql
UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 1;

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 2;
```

If the connection runs in autocommit mode without opening an explicit transaction, these two `UPDATE` statements are typically committed **separately**:

- First statement succeeds → change to account 1 is committed.
- Second statement fails → change to account 1 remains committed.

The result can be money deducted from the sender without being added to the receiver. This is an **improper transaction boundary** bug.

### 2.1. Autocommit Does Not Mean "No Transaction"

In PostgreSQL, every SQL statement run outside a transaction block still executes within an implicit transaction. When the statement finishes, that implicit transaction commits or rolls back.

The term **autocommit** usually describes client, driver, or tool behavior: the client automatically confirms each statement upon successful execution. Therefore:

- Autocommit **does not eliminate** the DBMS transaction mechanism.
- It determines the **default commit boundary** when the application does not open an explicit transaction.
- The setting may belong to the connection/driver, not necessarily a uniform SQL option across every DBMS.

### 2.2. When Autocommit Is Appropriate

Autocommit is often suitable for independent operations:

- Reading a list of orders with a single `SELECT`.
- Inserting a configuration record unrelated to other write operations.
- Updating a single field without coordinating across multiple tables.
- Running a conditional DML statement with clear constraints and postconditions.
- Running exploratory data queries in an appropriate environment.

Example of updating a single order's status in one statement:

```sql
UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 1001
  AND status = 'DRAFT'
RETURNING order_id, status;
```

This statement performs a conditional update on its own. If only one row's status needs changing and no other operations must commit together, autocommit may suffice. The application must still check the returned row count: **0 rows** can mean the order was not found or its current status is no longer `DRAFT`.

### 2.3. A Single Multi-Row Statement Can Still Be Atomic

Example:

```sql
INSERT INTO students (full_name, email)
VALUES
    ('An', 'an@example.test'),
    ('Bình', 'binh@example.test');
```

This is a single multi-row `INSERT`. In PostgreSQL, the statement is processed atomically: if a constraint violation causes the statement to fail, it does not leave a subset of inserted rows behind as if half-succeeded.

However, if split into two separate `INSERT` statements with autocommit enabled, the first can commit before the second fails. When both rows must appear together or neither should appear, use a single appropriate statement or an explicit transaction.

## 3. Explicit Transactions: Proactively Opening and Closing

Explicit transactions allow grouping multiple statements into one unit. In PostgreSQL, the basic commands are:

| Command | Function |
|---|---|
| `BEGIN` or `START TRANSACTION` | Opens a transaction block |
| `COMMIT` | Confirms changes inside the transaction |
| `ROLLBACK` | Discards uncommitted changes |
| `SAVEPOINT` | Sets a rollback point inside the transaction |
| `ROLLBACK TO SAVEPOINT` | Undoes work after the savepoint |
| `RELEASE SAVEPOINT` | Discards the savepoint without committing the whole transaction |

Basic structure:

```sql
BEGIN;

-- One or more SQL statements
UPDATE ...;
INSERT ...;

COMMIT;
```

If an error requires discarding uncommitted changes:

```sql
BEGIN;

UPDATE ...;
INSERT ...;

ROLLBACK;
```

**Merely writing `BEGIN` does not confirm data.** Changes become official only when the transaction commits successfully.

### 3.1. Example Transaction Updating Two Tables

Suppose an order is confirmed and the system writes a history log row. Both order status and history must succeed together:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 1001
  AND status = 'DRAFT';

INSERT INTO order_status_history
    (order_id, old_status, new_status, changed_at)
VALUES
    (1001, 'DRAFT', 'CONFIRMED', CURRENT_TIMESTAMP);

COMMIT;
```

This is a **structural template**. A real system must verify `UPDATE` affected exactly one row before inserting history. Otherwise, it must not record a confirmation event when the status never changed. The application can read the affected row count and roll back if the postcondition fails.

### 3.2. COMMIT and ROLLBACK

`COMMIT` confirms changes in the transaction if all conditions and commit-time checks pass. After committing, the transaction ends.

`ROLLBACK` discards uncommitted changes in the transaction. After rolling back, the transaction ends; continuing requires opening a new transaction.

Example:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 50000
WHERE account_id = 1;

-- Check reveals the request is invalid:
ROLLBACK;
```

After rollback, the balance reverts to its pre-transaction value, assuming this is a transactional table and the operation occurred inside the same transaction.

**Note:** if the client already committed, a subsequent rollback cannot "undo" committed changes. Fixing mistakes after commit requires a compensating transaction or a new business operation.

## 4. Running Example: Safe Money Transfer

Let's create an accounts table in PostgreSQL for illustration:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    owner_name VARCHAR(120) NOT NULL,
    balance NUMERIC(18,2) NOT NULL
        CHECK (balance >= 0)
);

INSERT INTO accounts (account_id, owner_name, balance)
VALUES
    (1, 'An', 500000),
    (2, 'Bình', 200000);
```

Suppose we need to transfer **100,000 VND** from account 1 to account 2. On success, expected balances:

| Account | Before | Change | After |
|---|---:|---:|---:|
| An | 500,000 | −100,000 | 400,000 |
| Bình | 200,000 | +100,000 | 300,000 |
| **Total** | **700,000** | **0** | **700,000** |

### 4.1. What Goes Wrong Using Autocommit for Two Separate Statements?

```sql
-- Illustrates a risky situation if autocommit is enabled:
UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 1
  AND balance >= 100000;

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 999;
```

The first statement can succeed and commit; the second does not find the receiver account and affects 0 rows. Money was deducted without being added anywhere.

This is not a bug in autocommit. Autocommit is doing exactly what it promises: **each statement is an independent unit**. The mistake is that transferring money requires both changes to succeed or fail together, yet the application split them into two transactions.

### 4.2. Grouping Both Updates in One Transaction

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 1
  AND balance >= 100000
RETURNING account_id, balance;

-- The application must verify exactly 1 row was returned.
-- If not: ROLLBACK and stop the workflow.

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 2
RETURNING account_id, balance;

-- The application must verify exactly 1 row was returned.
-- If not: ROLLBACK and stop the workflow.

COMMIT;
```

How to read this:

1. `BEGIN` opens the transaction.
2. Update the sender account only when balance is sufficient.
3. Application checks that the sender update affected exactly one row.
4. Update the receiver account.
5. Application checks that the receiver update affected exactly one row.
6. Only when both steps pass does it `COMMIT`.

If the first step affects 0 rows, the sender account may not exist or lacks sufficient balance. If the second step affects 0 rows, the receiver account may not exist. The application must `ROLLBACK` instead of committing an incomplete transaction.

**The checks in the comments represent application logic**, not self-executing SQL. Never send all statements and unconditionally commit regardless of results. Another implementation option is encapsulating the workflow in a DBMS procedure or function with validation and error handling.

### 4.3. Verifying Results After Commit

```sql
SELECT account_id, owner_name, balance
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id;
```

After a successful commit, balances must be **400,000 VND** and **300,000 VND**. On rollback, balances must remain **500,000 VND** and **200,000 VND**.

In real environments, also record a transfer history row with a unique transaction ID, sender/receiver accounts, amount, timestamp, and status. The history table must be updated in the **same transaction** if business rules require every successful transfer to have a corresponding internal ledger entry.

## 5. Error Handling Inside an Open Transaction

Post-error behavior depends on the DBMS. In PostgreSQL, when a statement inside a transaction block fails, the transaction usually transitions to an **aborted state**. Subsequent statements cannot proceed normally until a full rollback or rolling back to a valid savepoint.

Example:

```sql
BEGIN;

INSERT INTO students (full_name, email)
VALUES ('An', 'an@example.test');

-- If the email already exists, this INSERT violates UNIQUE.
INSERT INTO students (full_name, email)
VALUES ('Another An', 'an@example.test');

-- In PostgreSQL, the transaction is now in an error state.
-- Subsequent normal statements will not run as intended.
SELECT COUNT(*) FROM students;

ROLLBACK;
```

After the second statement violates `UNIQUE`, the transaction block is marked failed. `ROLLBACK` also cancels the first statement executed inside that transaction.

If the same two `INSERT` statements ran independently with autocommit enabled, the first could have committed before the second failed. This is a crucial difference in rollback scope.

### 5.1. Errors Under Autocommit

When each statement is its own transaction:

- A failed statement is rolled back by DBMS mechanics.
- Earlier committed statements are not automatically undone.
- The application can keep sending other statements on the connection, depending on the driver and session state.

Autocommit reduces the risk of forgetting to close an explicit transaction, yet it does not protect a multi-step process from partial updates.

### 5.2. Errors Inside Explicit Transactions

In PostgreSQL:

- If a statement fails, the transaction moves into an error state.
- You need an appropriate `ROLLBACK` or `ROLLBACK TO SAVEPOINT`.
- Never ignore the error and send `COMMIT` expecting earlier operations to stay automatically.
- Applications must ensure every code branch terminates with commit or rollback.

Some DBMSs handle errors differently—rolling back just the statement, rolling back the transaction, or allowing continuation depending on error type and settings. Always check your actual DBMS documentation.

## 6. SAVEPOINT: Partial Rollback Inside a Transaction

`SAVEPOINT` creates a rollback point inside an open transaction. It is useful when part of the work may fail while prior operations can still be kept if business rules permit.

Example:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 50000
WHERE account_id = 1;

SAVEPOINT after_debit;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 2;
-- CHECK (balance >= 0) fails; PostgreSQL marks the transaction failed.

-- Return to the savepoint to recover the transaction state.
ROLLBACK TO SAVEPOINT after_debit;

-- The 50,000 deduction on account 1 remains inside the transaction.
-- An alternative branch can be executed if business rules allow.

ROLLBACK;
```

In this example, the second statement violates `CHECK (balance >= 0)`. `ROLLBACK TO SAVEPOINT` brings the transaction out of the error state and discards work after the savepoint; the 50,000 deduction on account 1 stays inside the transaction. The final `ROLLBACK` cancels everything, so that deduction is not committed either. In another workflow, the application could roll back to the savepoint, run a fallback path, and commit if business rules allow.

### 6.1. SAVEPOINT Is Not an Independent Nested Transaction

A savepoint **does not create an independent transaction**. `COMMIT` still confirms the entire outer transaction; a full `ROLLBACK` still discards work both before and after the savepoint.

Some DBMSs or frameworks provide an abstract concept of nested transactions, yet in PostgreSQL, savepoints are the standard mechanism used to emulate partial rollback capability.

### 6.2. When to Use Savepoints?

- An optional sub-operation may fail while the primary transaction continues.
- Batch imports that need controlled per-item error handling.
- Workflows with multiple branches where each branch can fall back to a checkpoint.
- Procedures needing local error catching while keeping prior work.

Do not mechanically place a savepoint before every statement. Every savepoint adds complexity; clearly distinguish **what can be skipped** from **what must succeed together**.

## 7. Autocommit, Explicit Transactions, and Connection State

Autocommit is usually configured on the **client or driver**. An application may hold multiple connections to the same database, each having its own transaction state.

### 7.1. Same Statement, Different Boundaries

| Execution Style | Boundary |
|---|---|
| Autocommit on, one `UPDATE` | Statement is an independent transaction |
| Autocommit on, two consecutive `UPDATE`s | Two separate transactions unless a transaction block is opened |
| `BEGIN`, two `UPDATE`s, `COMMIT` | Both updates share one transaction |
| Autocommit off in driver | Driver may require explicit commit/rollback; exact transaction start details depend on driver/DBMS |

**Disabling autocommit does not mean transactions end safely on their own.** If the application fails to commit or roll back, the connection can hold open transactions, locks, and snapshots longer than intended.

### 7.2. Example in PostgreSQL and psql

In PostgreSQL, you can inspect session context using standard SQL commands:

```sql
SELECT
    current_database() AS database_name,
    current_user AS database_user,
    transaction_timestamp() AS transaction_started_at;
```

In the `psql` tool, autocommit is on by default. `psql` also has its own control variable:

```text
\echo :AUTOCOMMIT
\set AUTOCOMMIT off
\set AUTOCOMMIT on
```

These are **`psql` meta-commands**, not standard SQL to send via JDBC, web apps, or arbitrary SQL clients. When disabling autocommit in `psql`, the tool manages transaction blocks under its own rules; read the `psql` manual before using it in scripts.

### 7.3. Drivers and Connection Pools

Web applications typically borrow connections from a **connection pool**. Pay attention to:

- Autocommit mode may be configured on the connection object.
- Every transaction must finish before returning the connection to the pool.
- On error, the application must roll back and restore connection state.
- Do not leave a transaction open while waiting for user input or making slow network calls.
- Never assume a borrowed connection retains prior session settings if the pool resets or reconfigures state.
- Set isolation levels and session options deliberately; return connections to the pool in a clean state.

A common bug occurs when the success branch calls `COMMIT` while the exception branch forgets `ROLLBACK`. The connection returns to the pool in a failed or open transaction state, causing unpredictable errors for the next request.

### 7.4. Transaction Lifetime

Transactions should be **short with clear boundaries**. Long transactions can:

- Hold locks, forcing other transactions to wait.
- Hold old snapshots, increasing pressure on MVCC stale-version cleanup.
- Increase deadlock or timeout risk.
- Tie up connections in the pool.
- Delay certain maintenance operations longer.

Do not open a transaction before displaying a form to a user and hold it open until the user clicks submit. Collect inputs first, then open the transaction right before the operations needing atomicity.

## 8. Isolation Levels and Data Visibility Inside a Transaction

Explicit transactions define **boundaries**, whereas **isolation levels** define how much concurrent transactions can observe each other's effects.

### 8.1. READ COMMITTED in PostgreSQL

`READ COMMITTED` is PostgreSQL's default isolation level. At this level, each statement generally reads a snapshot containing changes committed before that statement began, plus changes made by the current transaction itself.

Therefore, two `SELECT` statements in the same explicit transaction can see different results if another transaction commits between them.

Example:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM accounts
WHERE account_id = 1;

-- Another transaction may commit a balance change here.

SELECT balance
FROM accounts
WHERE account_id = 1;

COMMIT;
```

This is why **opening an explicit transaction does not mean every query sees the exact same snapshot**.

### 8.2. REPEATABLE READ

In PostgreSQL, `REPEATABLE READ` provides a stable snapshot for ordinary queries within the same transaction (excluding the transaction's own changes). This is useful when reading multiple tables or querying multiple times based on one consistent point-in-time view.

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT COUNT(*) FROM students;
SELECT COUNT(*) FROM enrollments;

COMMIT;
```

This is a read-only transaction. Higher isolation levels may increase conflict rates or retry requirements depending on the DBMS and access pattern.

### 8.3. SERIALIZABLE

`SERIALIZABLE` aims for results equivalent to a serial execution order of successful transactions. PostgreSQL can abort a transaction with a serialization error if it detects an execution schedule that cannot be serialized.

Applications must be ready to **retry the entire transaction** on such errors, with bounded attempts and wait times. Do not retry only the final statement, as previously read values may no longer be valid.

### 8.4. Isolation Does Not Replace Constraints

If the rule is unique student emails, declare `UNIQUE(email)`. Do not merely run `SELECT` to check if the email is absent and then `INSERT`, because two concurrent transactions can both observe no matching email.

Unique constraints enforced by the DBMS protect the invariant across every write path. Transactions and isolation levels address broader read/write coordination issues.

## 9. Locks, Deadlocks, and Retries

### 9.1. Transactions Hold Locks Until They End

In PostgreSQL, an `UPDATE` operation typically acquires appropriate row locks. Locks are held until the transaction commits or rolls back. If a transaction stays open long, other operations on affected rows may wait.

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 10000
WHERE account_id = 1;

-- Suppose the application waits 30 seconds before committing.
-- Related locks may remain held during the wait.

COMMIT;
```

Avoid waiting for network calls, user input, or heavy computation while holding locks if they can be moved outside the transaction.

### 9.2. What Is a Deadlock?

A deadlock occurs when transactions hold locks that each other needs, creating a wait cycle.

Example:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant X as Account 1
    participant Y as Account 2
    A->>X: Lock / update account 1
    B->>Y: Lock / update account 2
    A->>Y: Wait for lock on account 2
    B->>X: Wait for lock on account 1
    Note over A,B: Wait cycle formed (deadlock)
```

The DBMS can detect deadlocks and abort one transaction to break the cycle. Applications must handle the error and may retry the aborted transaction.

### 9.3. Reducing Deadlock Risk

- Access rows in a **consistent order**, such as locking the smaller account ID first.
- Keep transactions short.
- Lock only the rows actually needed.
- Never hold locks while calling external APIs.
- Use reasonable timeouts and log details for investigation.
- Design bounded retries with backoff and ensure idempotency when required.

Consistent lock ordering reduces deadlock probability, though it does not eliminate every cause; DBMS errors must still be handled.

## 10. Autocommit and Explicit Transactions Across DBMSs

The general concepts are shared, yet defaults, syntax, and DDL behavior differ. Never copy an example from one DBMS to another without checking.

| DBMS | Autocommit and Transactions | Points to Note |
|---|---|---|
| **PostgreSQL** | Statements outside a transaction block run in implicit transactions; clients like psql enable autocommit by default. Use `BEGIN`/`COMMIT`/`ROLLBACK` for explicit transactions. | Many DDL statements can run inside transactions; commands like `CREATE DATABASE`, `VACUUM`, and `CREATE INDEX CONCURRENTLY` cannot run inside normal transaction blocks. |
| **MySQL** | `autocommit` is typically on by default; use `START TRANSACTION` or `BEGIN` to group DML. | Use a transactional storage engine like InnoDB; many DDL statements cause implicit commits. |
| **SQL Server** | Autocommit mode is typically the default; `BEGIN TRANSACTION`, `COMMIT TRANSACTION`, `ROLLBACK TRANSACTION`, or implicit transactions mode can be used. | Error behavior, nested transactions, and DDL depend on commands/settings; `@@TRANCOUNT` helps manage transaction nesting levels. |
| **Oracle Database** | DML is managed inside transactions and typically requires `COMMIT`/`ROLLBACK`; clients may offer auto-commit options. | DDL typically performs implicit commits before and after execution; do not assume DDL rolls back like PostgreSQL. |
| **SQLite** | Operates in autocommit mode at the engine level without explicit transactions; use `BEGIN`/`COMMIT`/`ROLLBACK` or savepoints. | Drivers may alter transaction start behavior; SQLite has `DEFERRED`, `IMMEDIATE`, and `EXCLUSIVE` modes with distinct locking semantics. |

### 10.1. PostgreSQL: Notes on DDL

Many PostgreSQL DDL operations can be placed inside transactions:

```sql
BEGIN;

CREATE TABLE demo_transactional_ddl (
    id BIGINT PRIMARY KEY
);

ROLLBACK;
```

After rollback, the newly created table no longer exists. However, **not every administrative command can run inside a transaction block**. For example, `CREATE DATABASE` and `CREATE INDEX CONCURRENTLY` have specific restrictions.

### 10.2. MySQL: Storage Engines and Implicit Commit

In MySQL, DML rollback capability depends on the storage engine. With InnoDB tables, DML supports transactions; with non-transactional engines, do not expect `ROLLBACK` to restore changes like InnoDB does.

Many DDL commands like `CREATE TABLE` or `ALTER TABLE` trigger an implicit commit. Therefore, migration scripts must check statement ordering and actual rollback capabilities.

### 10.3. Oracle: DDL and Implicit Commits

Oracle typically executes implicit commits before and after many DDL statements. Thus, placing `CREATE TABLE` amid DML operations does not mean the whole sequence can roll back like in PostgreSQL.

If a migration must modify both data and schema, split steps and plan appropriate recovery procedures for Oracle rather than assuming one transaction covers everything.

### 10.4. Drivers Can Decide Autocommit

A DBMS may support transactions, yet drivers and frameworks configure different default autocommit modes. When reading code, check:

- Connection/driver configuration.
- Whether the framework opens transactions automatically via annotations or middleware.
- Whether the pool resets state upon returning connections.
- On exception, whether the framework commits, rolls back, or marks the transaction rollback-only.
- Whether CLI scripts share the same behavior as the application.

**Do not deduce autocommit behavior from the DBMS alone**; examine the driver, client, and session settings too.

## 11. DDL in Transactions and Migrations

Structural changes like adding a column or constraint can affect multiple applications. Using transactions for migrations depends on the DBMS's transactional DDL support.

PostgreSQL example:

```sql
BEGIN;

ALTER TABLE students
ADD COLUMN preferred_language VARCHAR(10);

UPDATE students
SET preferred_language = 'vi'
WHERE preferred_language IS NULL;

ALTER TABLE students
ALTER COLUMN preferred_language SET DEFAULT 'vi';

COMMIT;
```

Steps are grouped to minimize exposing intermediate states during migration, though table locks, runtime duration, and application impact must be weighed. Adding a column, backfilling millions of rows, and altering constraints may require multi-phase rollouts instead of one long transaction.

### 11.1. Migrations Are Not Always Easy to Roll Back

- DDL may trigger implicit commits on some DBMSs.
- Large modifications can hold locks long or generate heavy write load.
- Older application versions may be incompatible with the new schema.
- Some data transformations cannot be reversed without backups or reference data.
- Administrative commands may not be supported inside transaction blocks.

Before deploying, define **rollback procedures**, **application version compatibility**, **backups**, **lock durations**, and **recovery plans**.

## 12. Common Application Bugs

### 12.1. Forgetting to Commit or Rollback

When autocommit is off, the application performs DML without committing. Changes may remain invisible to other transactions; the connection holds transactions and locks indefinitely.

Solution: use automatic transaction management constructs (transaction context / try-finally) ensuring success paths commit and error paths roll back.

### 12.2. Committing Too Early

The application commits after debiting money, and only then credits the receiver account. If the latter step fails, rollback cannot cancel the committed debit.

Solution: identify all changes belonging to the same business invariant and place them inside a single suitable transaction.

### 12.3. Keeping Transactions Open Too Long

The application starts a transaction before calling an external service or waiting for the user. Locks and snapshots stay held unnecessarily.

Solution: gather inputs and run non-DBMS work first; open the transaction right before data updates, keep it short, and commit/roll back early.

### 12.4. Unsafe Retries

The client loses connection right after sending `COMMIT`. It does not know whether commit succeeded. Resending the transfer without duplicate detection could debit the customer twice.

Solutions may include:

- Unique request/transaction IDs.
- A `UNIQUE` constraint on idempotency keys.
- Recording the request outcome inside the same transaction.
- On retry, looking up the prior outcome instead of blindly re-executing the business action.

### 12.5. Ignoring Affected Row Counts

An `UPDATE` raises no error yet affects 0 rows. The application still returns a success message.

Solution: check `RETURNING` or affected row count; commit only when postconditions hold.

### 12.6. Assuming Every Error Rolls Back Everything

In PostgreSQL, an error inside an explicit transaction leaves the transaction aborted until rollback. In other DBMSs, rollback scope can differ. Applications must rely on the actual DBMS's behavior rather than generic assumptions.

## 13. Testing Transaction Boundaries

A solid test strategy covers success, failure, and concurrency.

| Scenario | Expected Outcome |
|---|---|
| Valid single `INSERT` in autocommit | Row is committed |
| Single `INSERT` violating `UNIQUE` in autocommit | Statement fails, no duplicate row created |
| Two independent `UPDATE`s in autocommit; first succeeds, second fails | First may remain committed |
| Two `UPDATE`s in one explicit transaction; second fails then rolls back | First step is not retained |
| Transaction commits successfully | Changes become durable per DBMS guarantees |
| Transaction rolls back | Uncommitted changes are discarded |
| Rollback to savepoint | Only work after the savepoint is undone |
| Two transactions updating the same row | Check locking, waiting, isolation, and outcome |
| Two transactions locking two rows in opposite orders | Deadlock may arise; application must handle it |
| Connection lost when uncertain if commit succeeded | Need idempotency/result lookup for safe retry |

### Testing With Two Connections

To test concurrency, open two truly separate sessions/connections:

```sql
-- SESSION A
BEGIN;
UPDATE accounts
SET balance = balance - 10000
WHERE account_id = 1;

-- Not COMMITted yet; lock may remain held.
```

```sql
-- SESSION B
UPDATE accounts
SET balance = balance + 5000
WHERE account_id = 1;

-- May wait for SESSION A to finish depending on operation/lock.
```

Then return to SESSION A and run `COMMIT` or `ROLLBACK`; observe SESSION B's result. A sequential script on a single connection cannot properly simulate contention between two sessions.

## 14. Process for Choosing Autocommit vs. Explicit Transactions

Before writing SQL, answer:

1. **How many data changes are needed?** One statement or multiple statements?
2. **Are there invariants that must hold together?** E.g., decrementing stock and creating an order.
3. **If one step fails, must earlier steps be undone?**
4. **Must data be read before writing?** If so, are isolation levels or locks appropriate?
5. **Can other transactions update the same data concurrently?** What constraints, locks, or retries are needed?
6. **Who owns the transaction boundary?** Driver, framework, stored procedure, or raw SQL block?
7. **Do all branches commit or roll back?** Including timeouts, exceptions, and cancellations?
8. **If connection drops right at commit, can you determine the outcome?** Is there an idempotency key or transaction table?

### Quick Selection Matrix

| Situation | Usually Suitable Approach | Reason |
|---|---|---|
| Single independent `SELECT` | Autocommit | No need to hold multiple steps in a transaction |
| Single independent conditional `UPDATE` with constraints | Autocommit may suffice | One statement is one unit |
| Transferring money between two accounts | Explicit transaction | Debit and credit must succeed/fail together |
| Creating an order and reserving inventory | Explicit transaction | Multiple changes preserve shared invariant |
| Reading multiple tables from the same snapshot | Read-only transaction with suitable isolation | Queries need a consistent view |
| Running a batch with optional steps | Explicit transaction and savepoints if suitable | Controlled partial rollback per policy |
| Sending emails or calling external APIs | Avoid holding SQL transaction across them if avoidable | DB transactions cannot roll back external side effects |
| DDL migrations | Follow DBMS transactional DDL capabilities | DDL and implicit commits differ by product |

## 15. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Autocommit means the DBMS does not use transactions." | Each statement still executes in an implicit transaction; autocommit refers to client/driver auto-committing. |
| "Two consecutive `UPDATE`s in autocommit automatically share one transaction." | Usually each statement is a separate transaction unless a transaction block is opened. |
| "Explicit transactions always use the same snapshot at every isolation level." | Snapshots depend on isolation level; PostgreSQL `READ COMMITTED` takes a new snapshot per statement. |
| "`BEGIN` makes data changes durable." | Only `COMMIT` confirms a transaction; `ROLLBACK` cancels uncommitted changes. |
| "If the second statement errors, the first automatically rolls back in autocommit." | The first statement may have already committed individually. |
| "`COMMIT` can be undone by a later `ROLLBACK`." | No; a compensating transaction or new data correction is needed. |
| "`SAVEPOINT` is an independent nested transaction." | Savepoints are partial rollback markers inside the outer transaction. |
| "Longer explicit transactions are safer." | Long transactions hold locks/snapshots and can cause blocking, deadlocks, and timeouts. |
| "Having `CHECK balance >= 0` makes money transfers safe." | `CHECK` protects one row condition; you still need a transaction across updates and result checks. |
| "Losing connection during `COMMIT` guarantees rollback." | Outcome may be unknown to the client; lookup/idempotency is needed before retrying. |
| "All DDL can always roll back." | PostgreSQL, MySQL, Oracle, and other DBMSs have different DDL/implicit commit rules. |
| "With autocommit off, the driver auto-commits on close." | Never rely on such behavior; explicitly commit/rollback and return clean connections. |
| "Retrying only the final statement suffices after serialization failure." | You may have to retry the entire transaction since prior read data is no longer valid. |

## 16. Self-Check Exercises

**Question 1.** What is autocommit? Does it mean the DBMS does not use transactions?

**Question 2.** In PostgreSQL, if two `UPDATE` statements run separately with autocommit enabled, do they necessarily roll back together if the second errors?

**Question 3.** Name one situation where autocommit suffices and one where an explicit transaction should be used.

**Question 4.** In a money transfer transaction, why must you not commit after debiting before crediting the receiver account?

**Question 5.** What are the roles of `BEGIN`, `COMMIT`, and `ROLLBACK`?

**Question 6.** If an `UPDATE` statement affects 0 rows without raising an SQL error, should the application report business success?

**Question 7.** In PostgreSQL, a statement inside a transaction block violates `UNIQUE`. What is the transaction's state after the error?

**Question 8.** What is `SAVEPOINT` used for? Does it create an independent transaction?

**Question 9.** Why doesn't an explicit transaction mean all `SELECT` queries inside it read the same snapshot under PostgreSQL's default settings?

**Question 10.** State two ways to reduce deadlock risk when multiple transactions update multiple accounts.

**Question 11.** Why shouldn't you open a transaction before calling a slow network service?

**Question 12.** A client loses connection right when sending `COMMIT`. Why shouldn't it unconditionally resend the transfer operation?

**Question 13.** Can autocommit enabled be suitable for a multi-row `INSERT`? Why?

**Question 14.** How do PostgreSQL and Oracle differ regarding rolling back certain DDL changes?

**Question 15.** When returning a connection to a connection pool, why must you ensure the transaction has committed or rolled back?

**Question 16.** When a `SERIALIZABLE` transaction suffers a serialization failure, should the application retry the last statement or the whole transaction? Why?

### Suggested Answers

1. Autocommit is a mode that automatically commits each successful statement when no explicit transaction is open. The DBMS still uses an implicit transaction per statement.
2. **No.** The first statement may have committed independently; an error in the second does not undo an already-committed change.
3. An independent `SELECT` or updating a single independent field can use autocommit; transferring money or creating an order with stock reservation should use an explicit transaction.
4. Because if crediting fails, the committed debit cannot be rolled back by a later transaction; balances become mismatched.
5. `BEGIN` opens a transaction; `COMMIT` confirms; `ROLLBACK` discards uncommitted changes.
6. Not by default. Postconditions must be verified; 0 rows can mean the target record was missing or its status condition was no longer valid.
7. The transaction block moves into an error (aborted) state; `ROLLBACK` or an appropriate `ROLLBACK TO SAVEPOINT` is required before continuing.
8. Sets a partial rollback marker; it does **not** create an independent transaction.
9. Because PostgreSQL `READ COMMITTED` takes a fresh snapshot for each statement; other transactions can commit between queries.
10. Lock/update rows in a consistent order; keep transactions short; lock only necessary rows; handle and retry deadlock errors.
11. Because the transaction can hold locks and snapshots while waiting on the network, increasing wait times and blocking risk.
12. Because the client does not know whether commit succeeded; an unconditional retry could execute the operation twice. Idempotency or result lookup is needed.
13. **Yes.** A multi-row `INSERT` is processed as one statement; in PostgreSQL, a single statement is atomic.
14. Many PostgreSQL DDL commands can participate in transactions; Oracle generally performs implicit commits before and after many DDL commands, so you cannot assume PostgreSQL-like rollback.
15. To avoid carrying open transactions, locks, and failed transaction states onto subsequent requests; pools expect clean connections.
16. Usually you must retry **the entire transaction**, because earlier read data and decisions may no longer be valid.

## Takeaways

- **Autocommit** is convenient for independent operations; each successful statement is auto-committed per client/driver mode.
- **Explicit transactions** group multiple statements into one unit; use `BEGIN`, `COMMIT`, and `ROLLBACK` on the appropriate paths.
- Transfers, reservations, or multi-table updates need proper transaction boundaries to prevent partial completion states.
- In PostgreSQL, an error inside an explicit transaction usually puts the transaction in an aborted state; roll back or revert to a savepoint.
- **Isolation, locks, deadlocks, and retries** affect outcomes under concurrency; long transactions can bottleneck the system.
- Autocommit, DDL, and driver behaviors vary across DBMSs; always verify actual behavior, manage connections cleanly, and design idempotency for retries.
