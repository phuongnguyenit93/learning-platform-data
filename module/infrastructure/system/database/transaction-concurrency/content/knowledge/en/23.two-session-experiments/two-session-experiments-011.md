# Verifying Post-Error Behavior, SAVEPOINT, and ROLLBACK

When a SQL statement fails inside a transaction, can the application keep working or must it abort the entire transaction? The answer depends on the database engine, error type, and transaction configuration.

An error such as a `UNIQUE` or `CHECK` violation may fail only the current statement in some DBMSs. In others, the transaction enters an error state and rejects further statements until rolled back. Concurrency errors such as deadlocks or serialization failures typically require aborting and retrying the entire transaction.

Three commands to understand clearly:

- **SAVEPOINT:** marks a position inside a transaction to which you can roll back.
- **ROLLBACK TO SAVEPOINT:** undoes changes after the savepoint and allows the transaction to continue if the engine permits.
- **ROLLBACK:** discards all uncommitted changes in the transaction and ends it.

This lab helps you observe:

1. What happens when a statement violates a constraint.
2. Why MySQL, PostgreSQL, and SQL Server can react differently after the same error.
3. How to use a savepoint to roll back part of the work.
4. How locks and other transactions are affected after rollback.
5. When a full rollback and retry from the beginning is required.

## 1. Distinguishing Statement Errors from Transaction Errors

A SQL statement can fail due to invalid data, constraint violations, lock wait timeouts, or deadlocks. Not every error has the same rollback scope.

Distinguish two concepts:

- **Statement failure:** the current SQL statement does not complete. The database may undo changes made by that statement.
- **Transaction failure/abort:** the transaction cannot continue to commit in its current state. The application must roll back the entire transaction or recover to a savepoint if permitted by the engine and error type.

For example, a transaction executes:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 10;

INSERT INTO payments (payment_id, account_id, amount)
VALUES (1001, 10, -100);

COMMIT;
~~~

If the `amount` column has a `CHECK` constraint requiring non-negative values, the `INSERT` fails. What happens next depends on the engine:

- Some engines roll back the `INSERT` statement while keeping the transaction active. The balance `UPDATE` remains an uncommitted change.
- Some engines mark the transaction as aborted. Every subsequent statement fails until you roll back to a savepoint or roll back the transaction.
- Some configurations cause statement errors to make the transaction uncommittable, leaving full rollback as the only option.

Therefore, never see a SQL error and assume all preceding changes were automatically undone.

## 2. Preparing Data for Two-Session Experiments

Open two independent SQL connections to the same database. Label them:

- **Session A:** runs the transaction, creates savepoints, and triggers errors.
- **Session B:** observes data visibility or attempts to update the same row to inspect locks.

The examples below use MySQL InnoDB as the primary environment. The table has both a `CHECK` constraint and a `UNIQUE` constraint:

~~~sql
DROP TABLE IF EXISTS tx_recovery_lab;

CREATE TABLE tx_recovery_lab (
    id INT NOT NULL PRIMARY KEY,
    balance INT NOT NULL,
    reference_code VARCHAR(30) NOT NULL,
    CONSTRAINT ck_balance_non_negative
        CHECK (balance >= 0),
    CONSTRAINT uq_reference_code
        UNIQUE (reference_code)
) ENGINE = InnoDB;

INSERT INTO tx_recovery_lab (id, balance, reference_code)
VALUES
    (1, 1000, 'REF-A'),
    (2, 2000, 'REF-B');
~~~

Check the initial data:

~~~sql
SELECT *
FROM tx_recovery_lab
ORDER BY id;
~~~

Result:

| id | balance | reference_code |
|---:|---:|---|
| 1 | 1000 | REF-A |
| 2 | 2000 | REF-B |

These examples assume MySQL 8.0.16 or later so that `CHECK` constraints are enforced. Older MySQL versions may parse `CHECK` clauses without enforcing them as expected.

If using PostgreSQL or SQL Server, create the equivalent table with that engine's data types and syntax. Never run `DROP TABLE` or recreate tables while another session still has an open transaction.

## 3. Experiment 1: Statement Error Due to a CHECK Constraint

The goal is to verify whether an `UPDATE` violating a `CHECK` constraint discards the entire transaction.

### Step 1: Session A Starts a Transaction

~~~sql
START TRANSACTION;

UPDATE tx_recovery_lab
SET balance = balance - 100
WHERE id = 1;
~~~

The change is uncommitted. Inside transaction A, row 1's `balance` is 900.

### Step 2: Session A Runs a Failing Statement

~~~sql
UPDATE tx_recovery_lab
SET balance = -1
WHERE id = 1;
~~~

The database returns a `CHECK` constraint error because `balance` cannot be negative.

### Step 3: Observe Session A

Try running:

~~~sql
SELECT balance
FROM tx_recovery_lab
WHERE id = 1;
~~~

In MySQL InnoDB, a normal constraint error fails the current statement and rolls back that statement's changes. The transaction normally remains active; the subsequent `SELECT` sees `balance = 900` inside transaction A.

However, this behavior does not apply to every error type. Deadlocks, lock wait timeouts, and certain other errors follow separate rollback rules.

### Step 4: Session B Checks Committed Data

In Session B:

~~~sql
SELECT balance
FROM tx_recovery_lab
WHERE id = 1;
~~~

Session B still sees 1000 because A's `UPDATE` is uncommitted.

The difference:

| Session | Observed value |
|---|---:|
| A, inside uncommitted transaction | 900 |
| B, another transaction | 1000 |

Session A sees its own transaction's uncommitted modification. Session B sees only committed data.

### Step 5: Decide to Commit or Roll Back

If business rules allow keeping the first change, A can run:

~~~sql
COMMIT;
~~~

After commit, Session B re-reading sees 900.

If the entire operation must be canceled when a step fails, A must run:

~~~sql
ROLLBACK;
~~~

Then `balance` returns to 1000.

Key takeaway: MySQL InnoDB typically does not automatically roll back an entire transaction solely for a single statement's `CHECK` violation. The application must decide whether the transaction remains valid under business rules.

## 4. Experiment 2: Using SAVEPOINT to Roll Back Partial Work

A savepoint marks a location inside a transaction. If a later step fails or is no longer needed, the application can revert to the marked point.

Reset initial data to a known state:

~~~sql
UPDATE tx_recovery_lab
SET balance = 1000
WHERE id = 1;
~~~

In Session A:

~~~sql
START TRANSACTION;

-- Required business step.
UPDATE tx_recovery_lab
SET balance = balance - 100
WHERE id = 1;

-- Mark state after the required step.
SAVEPOINT after_debit;

-- Optional step.
UPDATE tx_recovery_lab
SET balance = balance - 500
WHERE id = 1;

-- Undo only the optional step.
ROLLBACK TO SAVEPOINT after_debit;

-- Check inside the transaction.
SELECT balance
FROM tx_recovery_lab
WHERE id = 1;
~~~

The result in Session A is 900:

| Operation | Balance value |
|---|---:|
| Initial | 1000 |
| Subtract 100 | 900 |
| Subtract another 500 | 400 |
| Roll back to `after_debit` | 900 |

The subtraction of 500 is undone, while the subtraction of 100 before the savepoint remains.

If the business rule accepts this state, A can run:

~~~sql
COMMIT;
~~~

Session B will then see `balance = 900`.

If A runs `ROLLBACK` instead of `COMMIT`, even the subtraction of 100 before the savepoint is undone and `balance` returns to 1000.

### Savepoint Is Not an Independent Transaction

`SAVEPOINT` does not commit data preceding it. Changes prior to the savepoint still belong to the outer transaction and are not yet visible to other transactions as committed data.

Visualize it as:

```text
BEGIN
  |
  +-- Required UPDATE
  |
  +-- SAVEPOINT S1
  |
  +-- Optional UPDATE
  |
  +-- ROLLBACK TO S1
  |       |
  |       +-- Discards changes after S1
  |       +-- Preserves changes before S1
  |
  +-- Continue transaction
  |
  +-- COMMIT or full ROLLBACK
```

A savepoint does not create an independent transaction and cannot commit work prior to it separately. Only the outer transaction decides the final commit or rollback.

## 5. Experiment 3: Error Occurring After a SAVEPOINT

Savepoints are especially valuable when a failing statement prevents a transaction from continuing normally.

You can reuse the test table. Make sure Session A has no prior transaction open.

### MySQL InnoDB

~~~sql
START TRANSACTION;

UPDATE tx_recovery_lab
SET balance = balance - 100
WHERE id = 1;

SAVEPOINT before_optional_step;

-- Trigger CHECK error.
UPDATE tx_recovery_lab
SET balance = -1
WHERE id = 1;
~~~

After the error, MySQL InnoDB normally rolls back only the constraint-violating statement. The transaction can continue:

~~~sql
SELECT balance
FROM tx_recovery_lab
WHERE id = 1;
~~~

The result inside transaction A is 900.

A valid operation can still proceed:

~~~sql
UPDATE tx_recovery_lab
SET reference_code = 'REF-A-UPDATED'
WHERE id = 1;

COMMIT;
~~~

A savepoint is not strictly required after every statement error in InnoDB. It is useful when you want to proactively undo a sequence of optional changes or revert to an earlier checkpoint.

### PostgreSQL

PostgreSQL handles statement errors differently. If a statement fails inside a transaction block without a recoverable subtransaction, the transaction enters an aborted state. Subsequent statements fail with an error like:

~~~text
current transaction is aborted,
commands ignored until end of transaction block
~~~

You can place a savepoint before a step that might fail:

~~~sql
BEGIN;

UPDATE tx_recovery_lab
SET balance = balance - 100
WHERE id = 1;

SAVEPOINT before_optional_step;

-- Trigger CHECK error.
UPDATE tx_recovery_lab
SET balance = -1
WHERE id = 1;
~~~

After the error, roll back to the savepoint:

~~~sql
ROLLBACK TO SAVEPOINT before_optional_step;

SELECT balance
FROM tx_recovery_lab
WHERE id = 1;

COMMIT;
~~~

After `ROLLBACK TO SAVEPOINT`, the transaction can continue. Changes before the savepoint remain; the failing statement and any changes after the savepoint are undone.

Without a savepoint, the application must roll back the entire transaction before starting a new one.

### Comparison

| Behavior after CHECK violation | MySQL InnoDB | PostgreSQL |
|---|---|---|
| Failing statement is rolled back | Yes | Yes |
| Transaction normally remains immediately usable | Yes, for normal constraint errors | No, transaction block enters aborted state |
| Can use `ROLLBACK TO SAVEPOINT` to recover | Yes | Yes |
| Can continue after recovery | Typically yes | Yes |
| Without a savepoint | Can continue per application policy | Must roll back the transaction |

This is an important difference when writing code targeting multiple databases. A pattern that catches an exception and continues running SQL may work in MySQL yet fail in PostgreSQL unless the transaction is rolled back to a savepoint.

## 6. SAVEPOINT, ROLLBACK TO SAVEPOINT, and RELEASE SAVEPOINT

These three operations are commonly used together:

~~~sql
SAVEPOINT optional_work;

-- Execute SQL statements.

ROLLBACK TO SAVEPOINT optional_work;

-- Or if keeping changes after the savepoint:
RELEASE SAVEPOINT optional_work;
~~~

### SAVEPOINT

Creates a named marker inside the transaction:

~~~sql
SAVEPOINT before_shipping;
~~~

From this point forward, the application can roll back changes made after that marker.

### ROLLBACK TO SAVEPOINT

Reverts to the created marker:

~~~sql
ROLLBACK TO SAVEPOINT before_shipping;
~~~

Changes after the savepoint are undone. The outer transaction remains active if the engine permits continuing.

In PostgreSQL, the savepoint itself still exists after `ROLLBACK TO SAVEPOINT` and can be reused for subsequent operations. To remove it, use `RELEASE SAVEPOINT`.

### RELEASE SAVEPOINT

Destroys a savepoint without rolling back changes:

~~~sql
RELEASE SAVEPOINT before_shipping;
~~~

Releasing does not commit the transaction. Changes before and after the savepoint remain part of the outer transaction.

### COMMIT or Full Transaction ROLLBACK

~~~sql
COMMIT;
~~~

Commits all remaining changes in the transaction.

~~~sql
ROLLBACK;
~~~

Discards all uncommitted changes and ends the transaction.

Summary table:

| Command | Effect | Ends transaction? |
|---|---|---|
| `SAVEPOINT S` | Creates recovery marker | No |
| `ROLLBACK TO S` | Undoes changes after S | No |
| `RELEASE S` | Removes marker S, keeps changes | No |
| `COMMIT` | Commits all remaining changes | Yes |
| `ROLLBACK` | Discards all uncommitted changes | Yes |

Savepoint syntax varies slightly across DBMSs. MySQL, PostgreSQL, and SQL Server all support savepoints, though naming, nesting, and error handling must follow engine rules.

## 7. Two-Session Experiment: Observing Locks After SAVEPOINT and ROLLBACK TO

Rolling back part of the data changes does not mean the transaction has ended. Because the transaction remains open, Session B may continue waiting on resources held by Session A.

The experiment below uses two distinct rows.

Reset data:

~~~sql
UPDATE tx_recovery_lab
SET balance = 1000
WHERE id = 1;

UPDATE tx_recovery_lab
SET balance = 2000
WHERE id = 2;
~~~

### Step 1: Session A Locks Row 1 Before the Savepoint

~~~sql
START TRANSACTION;

UPDATE tx_recovery_lab
SET balance = balance - 100
WHERE id = 1;

SAVEPOINT after_row_1;
~~~

A has updated row 1 and holds a write lock in its transaction.

### Step 2: Session A Updates Row 2 After the Savepoint

~~~sql
UPDATE tx_recovery_lab
SET balance = balance - 200
WHERE id = 2;
~~~

A now holds uncommitted changes on both row 1 and row 2.

### Step 3: Session B Attempts to Update Row 2

In Session B:

~~~sql
UPDATE tx_recovery_lab
SET balance = balance + 50
WHERE id = 2;
~~~

B may have to wait because A holds a conflicting lock on row 2.

### Step 4: Session A Rolls Back to the Savepoint

In Session A:

~~~sql
ROLLBACK TO SAVEPOINT after_row_1;
~~~

The balance change on row 2 is undone. Row 1 retains the subtraction of 100 inside transaction A.

Now observe Session B:

- If B proceeds, the lock associated with the post-savepoint change was released per engine behavior.
- If B keeps waiting, the engine may continue holding certain locks until transaction end or release them under specific rules.
- Never deduce that rolling back to a savepoint always releases every lock acquired after that marker.

Lock release details after partial rollback vary by engine and lock type. Check the documentation for your running database version and confirm with lock monitoring.

### Step 5: End Transaction A

In Session A:

~~~sql
COMMIT;
~~~

Once A commits, all remaining transaction locks are released. Session B can proceed if it was waiting on A's lock.

You can repeat the test with a full transaction `ROLLBACK`:

~~~sql
ROLLBACK;
~~~

A full rollback guarantees A's uncommitted changes are discarded and ends the transaction. Held transaction locks are released according to the engine's mechanism.

### What to Observe

| Point in time | Session A | Session B |
|---|---|---|
| A updates row 1 | Holds lock on row 1 | Can read old committed data |
| A creates savepoint | Transaction stays open | Unchanged |
| A updates row 2 | Holds locks on row 1 and row 2 | `UPDATE` on row 2 may wait |
| A rolls back to savepoint | Row 2 change is undone | Wait state depends on engine lock-release rules |
| A `COMMIT` or `ROLLBACK` | Transaction ends, remaining locks released | Can proceed |

This experiment separates **rolling back data to a savepoint** from **ending a transaction and releasing all locks**.

## 8. What Does a Full Transaction ROLLBACK Release?

When a transaction rolls back completely, the database discards all uncommitted changes in that transaction. Those changes never become visible to other transactions as committed data.

Example:

~~~sql
START TRANSACTION;

UPDATE tx_recovery_lab
SET balance = balance - 100
WHERE id = 1;

UPDATE tx_recovery_lab
SET balance = balance + 100
WHERE id = 2;

ROLLBACK;
~~~

After rollback:

- Row 1's balance returns to its pre-transaction value.
- Row 2's balance returns to its pre-transaction value.
- Associated row locks or transaction locks are released per engine rules.
- The transaction terminates.
- The application must open a new transaction if it wants to do further work.

In InnoDB, undo logs are used to revert changes. In PostgreSQL, new tuples or changes from an aborted transaction never become visible committed data; physical cleanup occurs via MVCC and `VACUUM`. SQL Server uses the transaction log to undo changes.

Rollback does not necessarily erase all physical traces or internal records instantaneously. It ensures the transaction's logical state is undone per ACID.

## 9. Does SAVEPOINT Release Locks?

This is a critical question when using savepoints in multi-transaction systems.

Never assume `ROLLBACK TO SAVEPOINT` has identical lock-releasing effects across all databases.

- **PostgreSQL:** PostgreSQL documentation specifies that locks acquired after a savepoint are released upon rolling back to that savepoint, according to PostgreSQL's subtransaction lock management.
- **SQL Server:** rolling back to a savepoint can release certain locks acquired after the savepoint, though lock escalation and lock conversion are not necessarily undone the same way.
- **MySQL InnoDB:** rolling back to a savepoint undoes data changes after the marker. Lock release depends on lock type and internal mechanisms; do not infer lock release solely from data values reverting. Observe actual locks on your target version.

Safe design rules in common:

1. `SAVEPOINT` does not end a transaction.
2. `ROLLBACK TO SAVEPOINT` does not commit data prior to the marker.
3. The transaction can still hold locks from operations prior to the savepoint.
4. Only full `ROLLBACK` or `COMMIT` ends the transaction.
5. If Session B is waiting, check the specific lock rather than assuming Session A's rollback to savepoint cleared it.

A transaction can roll back one step and still keep holding locks on rows modified before the savepoint. Therefore, using savepoints is no substitute for keeping transactions short.

## 10. Deadlocks and Lock Timeouts Have Different Rollback Scopes

Not every lock error is recoverable via `ROLLBACK TO SAVEPOINT`.

### Deadlock

A deadlock occurs when transactions wait for resources in a cycle. The database detects the cycle and chooses one transaction as the victim.

- MySQL InnoDB typically rolls back the entire victim transaction.
- PostgreSQL aborts the selected transaction; the transaction is in aborted state and the application normally must roll back and retry the transaction.
- SQL Server rolls back the deadlock victim transaction, typically returning error `1205`.

Once the engine has rolled back the entire transaction, an earlier savepoint is no longer a valid recovery point to continue that transaction.

### Lock Wait Timeout in MySQL InnoDB

In InnoDB, a lock wait timeout by default usually rolls back only the timed-out statement, not necessarily the entire transaction. However, the configuration variable `innodb_rollback_on_timeout` can change that behavior to roll back the whole transaction.

Check configuration example:

~~~sql
SHOW VARIABLES LIKE 'innodb_lock_wait_timeout';
SHOW VARIABLES LIKE 'innodb_rollback_on_timeout';
~~~

Never assume timeouts and deadlocks share the same rollback scope.

### PostgreSQL

PostgreSQL typically places the transaction block into an aborted state after a lock timeout or statement error. If the error happened within a savepoint's scope and the transaction can recover to that savepoint, the application can use `ROLLBACK TO SAVEPOINT`. For deadlocks or serialization failures, the standard safe handling is rolling back the transaction and retrying the whole unit of work.

### SQL Server

SQL Server can keep a transaction committable or transition it to uncommittable depending on the error type and settings such as `SET XACT_ABORT`.

Use `XACT_STATE()` to inspect:

- `1`: an active transaction exists and is committable.
- `-1`: an active transaction exists but is uncommittable; only a full rollback is possible.
- `0`: no active transaction.

Never assume a savepoint always allows recovery after every SQL Server error.

## 11. Inspecting Transaction State in SQL Server

SQL Server provides `XACT_STATE()` and `@@TRANCOUNT` to inspect transaction state.

Example:

~~~sql
SET XACT_ABORT OFF;

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE dbo.Accounts
    SET Balance = Balance - 100
    WHERE AccountId = 10;

    SAVE TRANSACTION BeforeOptionalStep;

    -- Perform an operation that might raise an error.

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    SELECT
        XACT_STATE() AS transaction_state,
        @@TRANCOUNT AS transaction_count,
        ERROR_NUMBER() AS error_number,
        ERROR_MESSAGE() AS error_message;

    IF XACT_STATE() = 1
    BEGIN
        -- Transaction is still committable.
        ROLLBACK TRANSACTION BeforeOptionalStep;

        -- Can proceed if business logic permits.
        COMMIT TRANSACTION;
    END
    ELSE IF XACT_STATE() = -1
    BEGIN
        -- Transaction cannot commit or roll back to a savepoint.
        ROLLBACK TRANSACTION;
    END
    ELSE
    BEGIN
        -- No active transaction remains.
    END;
END CATCH;
~~~

This is an illustrative error-handling skeleton. In real code, ensure the savepoint was actually created before referencing it and tailor branches to the error type.

If enabled:

~~~sql
SET XACT_ABORT ON;
~~~

certain runtime errors cause the transaction to abort or enter an uncommittable state. `XACT_STATE()` remains the authoritative way to check current state rather than guessing from application exception types.

`@@TRANCOUNT` reports the number of unbalanced `BEGIN TRANSACTION` levels, but does not indicate whether the transaction is still committable. Use both functions together during error handling.

## 12. Deadlocks and Serialization Failures Typically Require Full Retries

Savepoints are helpful when an optional portion of work can be skipped while the main transaction remains valid. They do not replace full-transaction retries for concurrency errors that invalidate prior reads.

For example, two transactions both read inventory quantity:

~~~text
T1 reads quantity = 10
T2 reads quantity = 10

T1 updates quantity = 8
T2 updates quantity = 7

One transaction may be aborted or the updates may conflict.
~~~

If the database reports a serialization failure or deadlock victim, earlier reads may no longer match current state. Re-running just the final `UPDATE` is not enough.

Retry workflow:

1. End the old transaction with rollback if the driver did not already do so.
2. Start a new transaction.
3. Re-read required data.
4. Re-validate business rules.
5. Recompute changes.
6. Write data and commit.
7. Cap retry attempts and use backoff with jitter.

Pseudocode:

~~~text
for attempt in 1..MAX_ATTEMPTS:
    BEGIN NEW TRANSACTION

    read current state
    validate business rules
    calculate changes
    write changes

    COMMIT
    return SUCCESS

catch deadlock_or_serialization_failure:
    ROLLBACK
    if attempt == MAX_ATTEMPTS:
        return TEMPORARY_CONFLICT
    wait with bounded backoff and jitter
~~~

Never retry infinitely. If the same resource suffers continuous contention, retries amplify load and latency. Investigate lock ordering, transaction duration, indexes, and contention levels.

## 13. Using SAVEPOINT in Multi-Step Business Workflows

Savepoints fit when a transaction has optional or independently recoverable work, yet earlier steps remain valid if the optional step fails.

Order-processing example:

~~~sql
BEGIN;

-- Required step: create order.
INSERT INTO orders (order_id, status, total_amount)
VALUES (1001, 'PENDING', 500000);

SAVEPOINT optional_discount;

-- Optional step: apply discount code.
UPDATE orders
SET total_amount = total_amount - 50000
WHERE order_id = 1001;

-- If the discount code is invalid:
ROLLBACK TO SAVEPOINT optional_discount;

-- Order is still created in PENDING status.
COMMIT;
~~~

This example illustrates rollback scope only. Real discount validation and price recalculation logic must follow business rules.

Suitable use cases:

- Trying a secondary option and discarding only that option if it fails.
- Performing a group of optional updates inside a larger transaction.
- Recovering a transaction after a constraint error if the engine allows savepoint recovery.
- Importing multiple batches where you want to roll back one batch while keeping earlier valid batches in the same transaction.

Unsuitable use cases:

- A workflow where all steps must succeed or fail atomically together.
- A concurrency error that aborted the entire transaction.
- An external action outside the database that already happened and cannot be rolled back with SQL.
- An overly long transaction holding locks while waiting on external services or users.

Never use savepoints to mask business errors. If a required step fails, committing the remainder can produce invalid state.

## 14. SAVEPOINT in Java JDBC

JDBC exposes savepoint APIs via `Connection`.

Example:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        debitRequiredStep(connection);

        Savepoint optionalStep =
            connection.setSavepoint("optional_step");

        try {
            applyOptionalChange(connection);
            connection.releaseSavepoint(optionalStep);
        } catch (SQLException optionalFailure) {
            connection.rollback(optionalStep);

            // Continue only if the optional error is allowed to be skipped.
            // You can record the error to return an appropriate status.
        }

        connection.commit();
    } catch (Exception failure) {
        connection.rollback();
        throw failure;
    }
}
~~~

Key methods:

- `setSavepoint()` or `setSavepoint(name)`: creates a savepoint.
- `rollback(savepoint)`: rolls back to the savepoint.
- `releaseSavepoint(savepoint)`: releases the savepoint.
- `rollback()`: rolls back the entire transaction.
- `commit()`: commits the remaining transaction.

Important notes:

- Auto-commit must be disabled to manage multi-statement transactions.
- Both the driver and database must support savepoints.
- After a SQL error, transaction state depends on the engine. JDBC does not automatically turn an aborted transaction into a resumable one.
- If `rollback(savepoint)` fails, do not keep using the connection as if the transaction recovered.
- Perform a full `rollback()` in unrecoverable error paths.
- Always return connections to the pool in a clean state; an unfinished transaction can corrupt the next request.

When using connection pools, a transaction manager usually manages commit/rollback. Do not mix manual JDBC calls with framework-managed transactions without understanding how to obtain the connection bound to the active transaction.

## 15. SAVEPOINT in JPA and Spring

JPA does not provide a standalone, standardized savepoint API equivalent to JDBC `Connection.setSavepoint()`. Savepoints are typically managed at the JDBC or transaction-manager layer.

Spring provides `Propagation.NESTED` in some transaction managers. With JDBC-based transaction managers, nested transactions can be implemented via savepoints if the driver and transaction manager support them.

Conceptual example:

~~~java
@Transactional
public void processOrder() {
    createRequiredOrderData();

    try {
        optionalStepService.applyOptionalChange();
    } catch (OptionalStepException ex) {
        recordOptionalFailure(ex);
    }
}
~~~

If `optionalStepService` uses `NESTED` propagation and the transaction manager supports savepoints, the nested work can roll back independently. However, simply catching an exception in code does not create a savepoint automatically.

Distinguish clearly:

- **REQUIRED:** joins the existing transaction if one exists.
- **REQUIRES_NEW:** suspends the current transaction and starts a new independent transaction.
- **NESTED:** can use a savepoint inside the current transaction if supported by the transaction manager.

`REQUIRES_NEW` is not equivalent to a savepoint. The inner transaction can commit independently even if the outer transaction later rolls back. That may fit audit logging in some designs, or create inconsistent state if misused.

With Hibernate/JPA, a flush exception can mark the persistence context or transaction as rollback-only. Even if the database could roll back to a savepoint at the JDBC layer, the ORM does not necessarily let you continue using managed entities as if no error occurred. Follow your transaction manager and provider rules; after a serious error, rolling back the transaction and creating a fresh persistence context is usually safer.

## 16. DDL Statements and Implicit Commits

One common reason savepoints disappear is SQL statements that trigger implicit commits.

MySQL has many DDL and administrative statements that cause an implicit commit, such as forms of:

- `CREATE TABLE`.
- `ALTER TABLE`.
- `DROP TABLE`.
- `CREATE INDEX` or equivalent schema changes.
- Certain transaction-management or configuration commands.

When a statement triggers an implicit commit, the active transaction may be committed before or after the statement executes per MySQL rules. Previously created savepoints may no longer exist.

For example, do not assume the following can roll back a schema change with a savepoint:

~~~sql
START TRANSACTION;

SAVEPOINT before_ddl;

ALTER TABLE tx_recovery_lab
ADD COLUMN note VARCHAR(100);

ROLLBACK TO SAVEPOINT before_ddl;
~~~

DDL in MySQL generally causes an implicit commit; `ROLLBACK TO SAVEPOINT` may report that the savepoint does not exist or fail to revert the schema change as expected.

PostgreSQL supports transactional execution for more DDL types, though some commands still cannot run inside a transaction block or have specific restrictions. SQL Server has different transactional DDL rules depending on the statement.

Do not use savepoints assuming any kind of change can be rolled back. Always check the specific command and engine.

## 17. Transaction Rollback Does Not Undo External Side Effects

`ROLLBACK` only undoes changes inside the database transaction managed by the engine. It does not automatically undo:

- Emails already sent.
- HTTP requests already processed by an external service.
- Funds already captured by a payment provider.
- Messages already published to an external broker.
- Files already written to a filesystem.
- Tasks already dispatched to another system.

Example:

~~~text
BEGIN DATABASE TRANSACTION
    |
    +-- UPDATE orders
    |
    +-- Call Payment API -> payment succeeds
    |
    +-- INSERT payment record -> fails
    |
    +-- ROLLBACK
~~~

The database rolls back the order, yet the charge at the payment provider may still exist. Nor can a savepoint undo that external payment.

For multi-system workflows, use:

- Transactional Outbox to record event-publishing intent inside the same transaction.
- Idempotency keys to retry external service calls safely.
- Sagas and compensating actions when an already-executed side effect must be offset.
- `PENDING`/`UNKNOWN` states for reconciliation when HTTP outcomes are indeterminate.

Never hold row locks or savepoints while waiting on HTTP APIs. Long transactions increase lock contention and timeout risk.

## 18. Comparison Table of Post-Error Behavior by Database

The same statement error can leave transactions in different states:

| Scenario | MySQL InnoDB | PostgreSQL | SQL Server |
|---|---|---|---|
| Routine CHECK/UNIQUE violation | Usually rolls back statement; transaction can continue | Transaction block is marked aborted unless recovered to a savepoint | Depends on error type and `XACT_ABORT`; may stay committable or become uncommittable |
| ROLLBACK TO SAVEPOINT | Discards changes after marker, transaction continues | Restores transaction to savepoint | `ROLLBACK TRANSACTION savepoint` if transaction remains eligible |
| Deadlock victim | Usually rolls back full transaction | Transaction is aborted | Victim transaction is rolled back |
| Lock timeout | Usually rolls back statement by default; config can roll back full transaction | Failing statement aborts transaction block unless recovered | Depends on statement, timeout, and `XACT_ABORT` |
| Full ROLLBACK | Discards all uncommitted changes | Aborts transaction | Aborts transaction |
| DDL | Many DDLs trigger implicit commit | Many DDLs are transactional, with exceptions | Many DDLs can be transactional, depending on statement |

This table is a general guide. Versions, storage engines, session settings, drivers, and specific error types can alter outcomes. When code relies on post-error behavior, verify it in an environment matching production.

## 19. How to Inspect Transaction State and Locks

### MySQL InnoDB

Inspect active transactions:

~~~sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    trx_mysql_thread_id,
    trx_query
FROM information_schema.innodb_trx;
~~~

Inspect held or waiting locks in MySQL 8:

~~~sql
SELECT
    ENGINE_TRANSACTION_ID,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_TYPE,
    LOCK_MODE,
    LOCK_STATUS,
    LOCK_DATA
FROM performance_schema.data_locks;
~~~

Inspect relationships between waiting and blocking transactions:

~~~sql
SELECT *
FROM performance_schema.data_lock_waits;
~~~

Check lock timeout settings:

~~~sql
SHOW VARIABLES LIKE 'innodb_lock_wait_timeout';
SHOW VARIABLES LIKE 'innodb_rollback_on_timeout';
~~~

### PostgreSQL

Inspect session and transaction states:

~~~sql
SELECT
    pid,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE datname = current_database();
~~~

Inspect locks:

~~~sql
SELECT
    pid,
    locktype,
    mode,
    granted,
    relation::regclass AS relation_name
FROM pg_locks
WHERE pid IS NOT NULL;
~~~

After a statement error, try running a subsequent `SELECT` in the same transaction to observe the aborted-transaction error. Then run `ROLLBACK TO SAVEPOINT` if a savepoint was created before the failing statement.

### SQL Server

Check transaction state in the same session:

~~~sql
SELECT
    XACT_STATE() AS transaction_state,
    @@TRANCOUNT AS transaction_count;
~~~

Check waiting requests and blockers:

~~~sql
SELECT
    session_id,
    blocking_session_id,
    status,
    wait_type,
    wait_time,
    command
FROM sys.dm_exec_requests
WHERE blocking_session_id <> 0;
~~~

Appropriate permissions are required to query some DMVs. Use Extended Events or equivalent tools when analyzing deadlocks.

## 20. Common Misconceptions

**"When a statement fails, the database always rolls back the entire transaction."**

Incorrect. MySQL InnoDB normally rolls back only the statement for routine constraint errors. PostgreSQL normally marks the transaction block aborted. SQL Server depends on the error and configuration.

**"When a statement fails, the transaction can always keep running."**

Incorrect. PostgreSQL requires rolling back the transaction or rolling back to a savepoint after an error. SQL Server can transition the transaction to uncommittable. Deadlocks can cause engines to roll back the entire transaction.

**"SAVEPOINT is a subtransaction that can commit independently."**

No. A savepoint is only a recovery marker inside a transaction. `COMMIT` always applies to the entire outer transaction.

**"ROLLBACK TO SAVEPOINT releases all locks acquired after the savepoint."**

This cannot be claimed across every engine and lock type. Check engine-specific semantics and observe actual locks.

**"Rolling back to a savepoint means the transaction has ended."**

No. The transaction remains open and can still hold locks from operations performed before the savepoint.

**"Catching an exception in Java means the transaction recovers automatically."**

No. An exception is just how the application receives the error. The database transaction may already be aborted or marked rollback-only. Use proper transaction manager and recovery APIs.

**"SQL ROLLBACK can undo emails or payments."**

No. External side effects require idempotency, Outbox, Sagas, or reconciliation.

**"Deadlocks can be resolved by rolling back to a savepoint."**

Do not rely on that. Deadlock victims are usually rolled back in full. Catch the error, start a new transaction, and retry the entire business operation if still valid.

## 21. Application Transaction Error-Handling Workflow

When a SQL statement fails, the application should classify the error scope before deciding how to proceed:

1. Capture SQLSTATE, vendor error code, and constraint metadata if present.
2. Classify the error as constraint, deadlock, lock timeout, serialization failure, connection failure, or other.
3. Check whether the transaction is still active and committable per engine rules.
4. If the error occurred in an optional step and the transaction can recover, roll back to the savepoint created before that step.
5. If the transaction is aborted or uncommittable, roll back completely.
6. If it is a retryable concurrency error, open a new transaction, re-read data, and re-run the entire logic.
7. Commit only when all business invariants still hold.
8. Never trigger external side effects before commit without idempotency or compensation mechanisms.
9. Log error codes, transaction attempt count, wait durations, and correlation IDs for investigation.

Decision table:

| Error type | Typically appropriate action |
|---|---|
| `UNIQUE`/`CHECK` violation in an optional step | Roll back statement or to savepoint per engine; handle business rules |
| `UNIQUE`/`CHECK` violation in a required step | Roll back transaction or return business error |
| Deadlock victim | Full rollback and bounded retry if safe |
| Serialization failure | Full rollback, re-read snapshot, and retry |
| Lock timeout | Check transaction state; decide whether to retry or report busy resource |
| Connection lost during `COMMIT` | Outcome may be indeterminate; look up via stable idempotency/reference key |
| External API timeout | Do not guess success/failure; query status or retry with idempotency key |

## 22. Experiment Checklist

When running the two-session experiments, record:

- Database engine and version.
- Isolation levels of Session A and Session B.
- Whether autocommit is enabled or disabled.
- Type of statement causing the error.
- SQLSTATE or vendor error code.
- Can Session A still run `SELECT` after the error?
- Can Session A still `COMMIT`?
- Is `ROLLBACK TO SAVEPOINT` required to recover?
- What data does Session B see before A commits?
- Is Session B blocked while A holds locks?
- After `ROLLBACK TO SAVEPOINT`, is Session B still waiting?
- After full `ROLLBACK`, how are locks released?
- Do pre-savepoint changes survive a partial rollback?
- Did any external side effects occur?

Run each experiment cleanly in isolation. Before re-running, end open transactions in both sessions and restore data to its initial state. If a statement is waiting on a lock, switch back to the lock-holding session to commit or roll back; do not open extra unnecessary transactions.

## Conclusion

A failing statement does not automatically fail the whole transaction. MySQL InnoDB, PostgreSQL, and SQL Server differ in how transaction state behaves after an error. Applications must therefore know which errors roll back only a statement, which mark the transaction aborted, and which force a full rollback.

`SAVEPOINT` marks a position to undo partial work inside a transaction. `ROLLBACK TO SAVEPOINT` neither commits prior data nor ends the transaction. Only a full `ROLLBACK` discards all uncommitted changes and releases remaining transaction locks per engine rules.

When handling errors, classify by SQLSTATE or vendor code, inspect transaction state, recover to a savepoint only where the engine allows it, and retry the entire transaction for deadlocks or serialization failures. In Java/JDBC/JPA, coordinate properly with transaction managers and persistence contexts. External side effects outside the database must be protected independently via idempotency, Outbox, Sagas, or reconciliation.
