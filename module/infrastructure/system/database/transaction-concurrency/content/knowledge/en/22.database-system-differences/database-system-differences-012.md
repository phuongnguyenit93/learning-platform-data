# Comparing DDL, SAVEPOINT, and Post-Error Transaction State

## Why Compare Behavior Across DBMSs?

SQL has much standardized syntax, yet transaction boundaries and error handling still differ across MySQL InnoDB, PostgreSQL, Oracle, SQL Server, and SQLite. A SQL snippet that works properly on one DBMS does not automatically behave identically when ported to another.

Three questions must be distinguished:

1. **DDL inside transactions:** do statements like `CREATE TABLE`, `ALTER TABLE`, and `DROP TABLE` participate in the current transaction or trigger an implicit commit?
2. **SAVEPOINT:** how can you mark a point inside a transaction and roll back partial work? Can savepoints be released?
3. **Post-error state:** after a statement fails, does the transaction remain active, get rolled back, or become marked uncommittable?

These differences directly impact schema migrations, service-layer error handling, multi-step import pipelines, and whether a transaction can continue after a failed operation.

A crucial rule is **never infer transaction state solely from the fact that a SQL statement returned an error**. You must know the DBMS, storage engine, isolation level, error type, session settings, and prior statements.

## DDL and DML Differ at Transaction Boundaries

DDL (Data Definition Language) alters database structure or schema objects, for example:

```sql
CREATE TABLE audit_events (
    id BIGINT PRIMARY KEY,
    event_type VARCHAR(100) NOT NULL
);

ALTER TABLE audit_events
ADD COLUMN created_at TIMESTAMP;

CREATE INDEX ix_audit_events_type
ON audit_events (event_type);

DROP TABLE audit_events;
```

DML (Data Manipulation Language) alters data within existing objects, for example:

```sql
INSERT INTO audit_events (id, event_type)
VALUES (1, 'USER_CREATED');

UPDATE audit_events
SET event_type = 'USER_UPDATED'
WHERE id = 1;

DELETE FROM audit_events
WHERE id = 1;
```

In a normal transaction, DML on transactional tables can be committed or rolled back. DDL behavior depends on the DBMS: some allow rolling back schema changes, while others automatically commit the current transaction before running DDL.

### General Comparison Table

| DBMS | Typical DDL Behavior | Impact on Current Transaction |
| --- | --- | --- |
| MySQL InnoDB | Many DDL statements such as `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, `CREATE INDEX`, and `TRUNCATE TABLE` cause an implicit commit. | DML before DDL may be committed; DDL cannot be rolled back as part of a user transaction. |
| PostgreSQL | Most ordinary DDL can run inside a transaction block. | Schema changes can be rolled back together with DML; a few special commands cannot run inside a transaction block. |
| Oracle | Ordinary DDL triggers an implicit commit before and after successful execution. | DML prior to DDL is committed before DDL runs; successful DDL is also committed separately. |
| SQL Server | Many DDL statements support explicit transactions. | Many schema changes can be rolled back, though certain administrative commands cannot run inside transactions. |
| SQLite | Many schema changes can run inside a transaction. | DDL can roll back alongside DML if the statement and transaction mode support it; commands like `VACUUM` cannot run inside a transaction. |

This table describes common behavior, not an exhaustive list for every command or version. When writing migrations, verify the exact DDL command, server version, and configuration in use.

## MySQL InnoDB: Implicit Commit and Atomic DDL

### DDL Typically Commits the Current Transaction

MySQL has many DDL statements that cause an implicit commit. Example:

```sql
START TRANSACTION;

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

ALTER TABLE accounts
ADD COLUMN note VARCHAR(100);

ROLLBACK;
```

Do not expect the final `ROLLBACK` to undo both the balance deduction and the schema change. `ALTER TABLE` belongs to the set of statements causing an implicit commit: the preceding transaction is committed before DDL executes. After DDL, `ROLLBACK` cannot undo that already-committed DML.

Statements that commonly cause an implicit commit include `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, `CREATE INDEX`, `DROP INDEX`, `TRUNCATE TABLE`, and many administrative commands. Exact lists also have exceptions and statement-specific differences.

### Atomic DDL Does Not Mean Transactional DDL

MySQL 8.0 introduced atomic DDL for many supported schema operations. Atomic DDL ensures a single DDL statement completes entirely or recovers cleanly if the server crashes mid-execution. This guarantees atomicity and crash recovery of **a single DDL statement**.

Atomic DDL does not turn `ALTER TABLE` into an operation that can be rolled back via a user transaction's `ROLLBACK`. These are two different concepts:

- **Atomic DDL:** if DDL is interrupted by a crash, the server recovers a consistent schema state using MySQL's recovery mechanisms.
- **Transactional DDL:** DDL participates in the user transaction and can be rolled back alongside other operations.

Never use the term atomic DDL to conclude that MySQL supports rolling back arbitrary schema changes inside a transaction.

### Exception for Temporary Tables

`CREATE TEMPORARY TABLE` and `DROP TEMPORARY TABLE` do not cause an implicit commit the way regular tables do. However, temporary table changes are also not rolled back like ordinary transactional changes. This is a surprising exception: the statement does not commit the transaction, yet creating or dropping the temporary table persists after rollback.

### DDL and SAVEPOINT

Because DDL triggers an implicit commit, savepoints created before DDL are cleared when the implicit commit occurs. Example:

```sql
START TRANSACTION;
SAVEPOINT before_schema_change;

INSERT INTO audit_log(id, message)
VALUES (1, 'before ddl');

ALTER TABLE audit_log ADD COLUMN source VARCHAR(30);

ROLLBACK TO SAVEPOINT before_schema_change;
```

You cannot use a savepoint to recover a transaction across an implicit commit. The transaction already ended at the commit boundary caused by DDL; rolling back to the old savepoint fails with a nonexistent-savepoint error or equivalent.

## PostgreSQL: Most DDL Can Roll Back

### DDL Inside a Transaction Block

PostgreSQL allows most ordinary DDL statements to run inside a transaction:

```sql
BEGIN;

CREATE TABLE migration_example (
    id BIGINT PRIMARY KEY,
    description TEXT
);

INSERT INTO migration_example(id, description)
VALUES (1, 'created in migration');

ROLLBACK;
```

After `ROLLBACK`, neither the newly created table nor the inserted row exists. This is a major difference compared to MySQL and Oracle.

A migration can group multiple schema and data changes into one transaction so all succeed or roll back together, provided every statement used is permitted inside a transaction block.

### Commands Not Permitted Inside a Transaction Block

PostgreSQL has certain commands forbidden inside a transaction block. Common examples:

- `CREATE DATABASE` and `DROP DATABASE`.
- `CREATE INDEX CONCURRENTLY` and `DROP INDEX CONCURRENTLY`.
- `VACUUM`.
- `REINDEX CONCURRENTLY`.
- `ALTER SYSTEM`.

The exact list can vary by version and command. Running any command from this group inside a transaction block raises an error in PostgreSQL. For migrations needing concurrent index creation to minimize write impact, structure the migration around this limitation; you cannot blindly wrap every step inside one single transaction.

### Errors Put the Transaction into an Aborted State

In PostgreSQL, when a statement raises an error inside a transaction block, the transaction enters an aborted state. Subsequent statements normally receive `current transaction is aborted` until the application rolls back the transaction or rolls back to a savepoint created before the error.

Example:

```sql
BEGIN;

INSERT INTO users(id, email)
VALUES (1, 'a@example.com');

-- Suppose email already exists, so this triggers a unique violation.
INSERT INTO users(id, email)
VALUES (2, 'a@example.com');

-- This statement cannot proceed normally because the transaction is aborted.
UPDATE users
SET email = 'new@example.com'
WHERE id = 1;

ROLLBACK;
```

A unique violation does not merely fail that `INSERT`; it renders the current transaction unable to proceed until rolled back. This differs from typical InnoDB behavior, where a duplicate-key error usually rolls back only the statement.

You can place a savepoint before a potentially failing operation to roll back only that portion of work. Later sections explain this in detail.

## Oracle: DDL Implicitly Commits Before and After

Oracle performs an implicit commit before running a DDL statement and commits after DDL succeeds. This means DML prior to DDL may already be committed even if the subsequent DDL fails.

Example:

```sql
UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

-- DDL triggers an implicit commit before executing.
ALTER TABLE accounts ADD (note VARCHAR2(100));

ROLLBACK;
```

If DDL succeeds, the balance change was committed beforehand and the DDL is committed upon completion. The final `ROLLBACK` does not undo either change.

If DDL fails, the pre-DDL implicit commit has still occurred. Therefore, DML preceding the DDL statement is no longer inside a rollbackable transaction. Pay close attention to this when running migrations mixing DML and DDL.

Oracle still supports savepoints for DML operations within a transaction. However, an implicit commit from DDL ends the transaction and wipes out previously created savepoints.

## SQL Server: Transactional DDL and XACT_STATE

### Many DDL Statements Support Explicit Transactions

SQL Server permits many ordinary DDL commands inside explicit transactions:

```sql
BEGIN TRANSACTION;

CREATE TABLE dbo.migration_example (
    id BIGINT PRIMARY KEY,
    description NVARCHAR(200)
);

INSERT INTO dbo.migration_example(id, description)
VALUES (1, N'created in migration');

ROLLBACK TRANSACTION;
```

After rollback, both the schema change and data belonging to the transaction are undone. However, not all administrative commands are allowed inside explicit or implicit transactions. `CREATE DATABASE` is an example of a command forbidden inside a user transaction. Verify documentation per statement rather than assuming all DDL is transactional.

### XACT_STATE Indicates Whether the Transaction Is Still Committable

SQL Server distinguishes between an active transaction and a committable transaction. `XACT_STATE()` returns:

| Value | Meaning | Action |
| ---: | --- | --- |
| `1` | An active transaction exists and can be committed or rolled back. | Can continue if business logic permits. |
| `-1` | An active transaction exists but is in an uncommittable/doomed state. | Can only read or roll back; cannot commit or perform further writes. |
| `0` | No active user transaction exists. | No transaction left to commit or roll back. |

`@@TRANCOUNT` only counts the nesting depth of `BEGIN TRANSACTION` not yet matched by `COMMIT` or `ROLLBACK`; it does not indicate whether the transaction is committable. Thus, inside `TRY...CATCH`, `XACT_STATE()` is typically the crucial signal for deciding how to handle recovery.

### Effect of SET XACT_ABORT

With `SET XACT_ABORT OFF`, the default in many T-SQL contexts, certain runtime errors roll back only the statement and let the transaction continue. Other errors turn the transaction uncommittable or terminate it.

With `SET XACT_ABORT ON`, many runtime errors cause the entire current transaction to roll back. This option is commonly enabled to avoid accidentally committing half a workflow after an error. It does not apply identically to compile-time errors; specific error classes must still be considered.

Error-handling pattern example:

```sql
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE accounts
    SET balance = balance - 100
    WHERE id = 10;

    INSERT INTO audit_events(id, event_type)
    VALUES (1, 'ACCOUNT_DEBITED');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
```

`THROW` re-raises the error so the caller knows the operation failed. Without `XACT_ABORT ON`, the `CATCH` block must still check `XACT_STATE()` because the transaction may be in state `-1` or already terminated.

## SQLite: Transactional DDL and Conflict Algorithms

SQLite allows many ordinary DDL operations inside a transaction:

```sql
BEGIN;

CREATE TABLE migration_example (
    id INTEGER PRIMARY KEY,
    description TEXT
);

INSERT INTO migration_example(id, description)
VALUES (1, 'created in migration');

ROLLBACK;
```

Schema changes and data can roll back together. However, certain commands like `VACUUM` cannot run inside a transaction. Some `PRAGMA` changes also have specific restrictions. SQLite uses database/file-level locking according to its journal and transaction modes, so write contention behaves differently from multi-writer database servers.

### Conflict Resolution Affects Rollback Scope

SQLite has conflict algorithms for constraint violations. For `INSERT` or `UPDATE`, the default `ABORT` behavior rolls back changes made by the failing statement while keeping the transaction active. Other options vary in scope:

| Algorithm | General Behavior |
| --- | --- |
| `ROLLBACK` | Aborts the statement and rolls back the entire current transaction. |
| `ABORT` | Aborts the statement, undoing the statement's changes; the transaction stays active. This is the default. |
| `FAIL` | Stops the statement at the failing row but can retain changes already applied to prior rows within the same statement. |
| `IGNORE` | Skips the violating row and continues processing remaining rows. |
| `REPLACE` | For certain constraints, deletes conflicting rows and proceeds with insert/update; delete side effects must be understood carefully. |

Example:

```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    email TEXT UNIQUE
);

BEGIN;

INSERT INTO users(id, email)
VALUES (1, 'a@example.com');

-- ABORT: statement fails, transaction stays active.
INSERT OR ABORT INTO users(id, email)
VALUES (2, 'a@example.com');

-- Can continue with other operations in the transaction.
INSERT INTO users(id, email)
VALUES (3, 'b@example.com');

COMMIT;
```

With `INSERT OR ROLLBACK`, a conflict rolls back the entire transaction. Thus, you cannot assume from seeing a constraint error alone that a SQLite transaction is always still open or always rolled back.

Certain errors such as `SQLITE_FULL`, `SQLITE_IOERR`, `SQLITE_NOMEM`, `SQLITE_BUSY`, or `SQLITE_INTERRUPT` can cause SQLite to automatically roll back a transaction in some situations. Applications using the SQLite API should inspect actual transaction state, such as `sqlite3_get_autocommit()`, rather than guessing from generic error codes.

## What Is a SAVEPOINT?

`SAVEPOINT` creates a recovery point inside the current transaction. When part of the work fails, the application can roll back to that point to undo operations performed after the savepoint and continue the rest if the transaction remains valid.

Example:

```sql
START TRANSACTION;

INSERT INTO orders(id, status)
VALUES (100, 'CREATED');

SAVEPOINT optional_step;

-- An optional operation that may fail.
INSERT INTO order_notes(order_id, note)
VALUES (100, 'optional note');

-- If the optional step fails, the application can roll back to the savepoint.
ROLLBACK TO SAVEPOINT optional_step;

-- Continue the remainder of the transaction.
UPDATE orders
SET status = 'CONFIRMED'
WHERE id = 100;

COMMIT;
```

When rolling back to `optional_step`, the order row inserted before the savepoint stays in the transaction. Operations after the savepoint are undone per DBMS rules. Afterward, the outer transaction still requires `COMMIT` or `ROLLBACK`.

### SAVEPOINT Is Not an Independent Nested Transaction

A savepoint does not create a subtransaction that can commit independently. It merely marks a position within the parent transaction:

- `COMMIT` of the outer transaction confirms all remaining changes, including changes before and after the savepoint that were not rolled back.
- `ROLLBACK` of the outer transaction undoes every change in the transaction.
- `ROLLBACK TO SAVEPOINT` performs a partial rollback and keeps the outer transaction active if the DBMS allows continuing.
- `RELEASE SAVEPOINT` removes the savepoint marker; it does not commit changes.

DBMSs are not fully uniform regarding syntax, whether a release command exists, or how duplicate savepoint names behave. Always use syntax tailored to the database dialect.

## SAVEPOINT Syntax by DBMS

| DBMS | Create Savepoint | Roll Back to Savepoint | Release Savepoint |
| --- | --- | --- | --- |
| MySQL InnoDB | `SAVEPOINT sp1` | `ROLLBACK TO SAVEPOINT sp1` | `RELEASE SAVEPOINT sp1` |
| PostgreSQL | `SAVEPOINT sp1` | `ROLLBACK TO SAVEPOINT sp1` | `RELEASE SAVEPOINT sp1` |
| Oracle | `SAVEPOINT sp1` | `ROLLBACK TO sp1` | No corresponding `RELEASE SAVEPOINT` command. |
| SQL Server | `SAVE TRANSACTION sp1` | `ROLLBACK TRANSACTION sp1` | No separate release-savepoint command. |
| SQLite | `SAVEPOINT sp1` | `ROLLBACK TO SAVEPOINT sp1` | `RELEASE SAVEPOINT sp1` |

### MySQL InnoDB

```sql
START TRANSACTION;

INSERT INTO orders(id, status)
VALUES (200, 'CREATED');

SAVEPOINT before_optional_note;

INSERT INTO order_notes(order_id, note)
VALUES (200, 'optional');

ROLLBACK TO SAVEPOINT before_optional_note;
RELEASE SAVEPOINT before_optional_note;

COMMIT;
```

`ROLLBACK TO SAVEPOINT` does not end the transaction. The target savepoint still exists after rollback and can be reused; savepoints created after it are destroyed. `RELEASE SAVEPOINT` removes the marker without committing. An implicit commit from DDL ends the transaction and clears savepoints.

### PostgreSQL

```sql
BEGIN;

INSERT INTO orders(id, status)
VALUES (201, 'CREATED');

SAVEPOINT optional_step;

-- If the following statement fails, the transaction enters aborted state.
INSERT INTO order_notes(order_id, note)
VALUES (201, 'optional');

-- Must roll back to the savepoint to restore transaction state.
ROLLBACK TO SAVEPOINT optional_step;

UPDATE orders
SET status = 'CONFIRMED'
WHERE id = 201;

RELEASE SAVEPOINT optional_step;
COMMIT;
```

In PostgreSQL, rolling back to a savepoint also clears the error state of the sub-work after the savepoint. The parent transaction can proceed. The target savepoint remains valid after `ROLLBACK TO` until released or the transaction ends.

### Oracle

```sql
INSERT INTO orders(id, status)
VALUES (202, 'CREATED');

SAVEPOINT optional_step;

INSERT INTO order_notes(order_id, note)
VALUES (202, 'optional');

ROLLBACK TO optional_step;

UPDATE orders
SET status = 'CONFIRMED'
WHERE id = 202;

COMMIT;
```

Oracle uses `SAVEPOINT` and `ROLLBACK TO` but has no release-savepoint statement like PostgreSQL or MySQL. Creating a savepoint with an existing name moves that savepoint to the new position. An implicit commit from DDL ends the transaction and erases existing savepoints.

### SQL Server

```sql
BEGIN TRANSACTION;

INSERT INTO dbo.orders(id, status)
VALUES (203, 'CREATED');

SAVE TRANSACTION optional_step;

INSERT INTO dbo.order_notes(order_id, note)
VALUES (203, 'optional');

ROLLBACK TRANSACTION optional_step;

UPDATE dbo.orders
SET status = 'CONFIRMED'
WHERE id = 203;

COMMIT TRANSACTION;
```

SQL Server uses `SAVE TRANSACTION` to create a savepoint and `ROLLBACK TRANSACTION savepoint_name` to roll back to it. There is no `RELEASE SAVEPOINT`. Rolling back to a savepoint does not decrement `@@TRANCOUNT`; the outer transaction still needs commit or rollback.

If the transaction is in an uncommittable state (`XACT_STATE() = -1`), SQL Server does not permit rolling back to a savepoint as a way to continue; the entire transaction must be rolled back.

### SQLite

```sql
BEGIN;

INSERT INTO orders(id, status)
VALUES (204, 'CREATED');

SAVEPOINT optional_step;

INSERT INTO order_notes(order_id, note)
VALUES (204, 'optional');

ROLLBACK TO SAVEPOINT optional_step;
RELEASE SAVEPOINT optional_step;

COMMIT;
```

SQLite supports savepoints including when emulating nested transactions. `ROLLBACK TO` keeps the target savepoint active; `RELEASE` removes the savepoint and any savepoints nested inside it. Releasing the outermost savepoint can commit a transaction implicitly started by that savepoint, so know which savepoint is outermost.

## Savepoints and Post-Error Transaction State

The ability to continue after an error differs substantially across DBMSs. The table below summarizes typical behaviors:

| DBMS | Common Statement Errors | Typical Recovery |
| --- | --- | --- |
| MySQL InnoDB | Many errors like duplicate key roll back only the statement; deadlocks normally roll back the whole transaction. Default lock wait timeout normally rolls back only the statement. | Can continue after a statement error if the transaction remains active; handle deadlock/timeout errors and config separately. |
| PostgreSQL | Errors inside a transaction block mark the transaction aborted. | `ROLLBACK` the whole transaction or `ROLLBACK TO SAVEPOINT` created before the error. |
| Oracle | Failing statements roll back at the statement level; the transaction usually remains active. | Handle the exception, continue if appropriate, or roll back to a savepoint. |
| SQL Server | Depends on error type, `XACT_ABORT`, and transaction state. May fail only the statement or make the transaction uncommittable. | Use `TRY...CATCH`, inspect `XACT_STATE()`, and roll back completely if state is `-1`. |
| SQLite | Depends on conflict algorithm and error type. Default `ABORT` cancels only the statement; `ROLLBACK` cancels the transaction. | Verify the transaction is still active and use `ROLLBACK TO` if a valid savepoint exists. |

Do not treat this table as a guarantee for every error. Connection drops, I/O errors, deadlocks, constraint violations, compile errors, and extension errors can have different rollback scopes.

## MySQL: Statement Rollback, Deadlock, and Lock Wait Timeout

In InnoDB, many SQL errors roll back only the current statement. For example, an `INSERT` violating a unique constraint normally rolls back while the transaction continues:

```sql
START TRANSACTION;

INSERT INTO users(id, email)
VALUES (1, 'a@example.com');

-- Duplicate key error: this statement is rolled back.
INSERT INTO users(id, email)
VALUES (2, 'a@example.com');

-- The transaction can normally continue.
INSERT INTO audit_log(id, message)
VALUES (10, 'handled duplicate');

COMMIT;
```

However, deadlocks are a different case. When InnoDB detects a deadlock, it picks one victim transaction and rolls back that entire transaction. The application must re-run the entire transaction logic if business rules permit, not just the last SQL statement.

A default lock wait timeout normally rolls back only the statement waiting on the lock, not automatically the whole transaction. The `innodb_rollback_on_timeout` variable can change this to roll back the entire transaction. Verify actual configuration and never let a transaction proceed if data state in application logic is no longer trustworthy.

Another point is that an implicit commit from DDL can end the transaction even when the application intended to use a savepoint to isolate errors. You cannot recover a pre-DDL transaction with `ROLLBACK TO SAVEPOINT`.

## PostgreSQL: Transaction Aborted After Error

PostgreSQL requires an explicit transaction to recover from an error before executing any further statement. Without a savepoint, the safe path is usually rolling back the entire transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 50
WHERE id = 10;

-- Suppose this statement triggers a constraint error.
INSERT INTO users(id, email)
VALUES (1, 'duplicate@example.com');

-- Transaction is aborted; further writes cannot execute.
ROLLBACK;
```

If you want to preserve prior work before a potential error, create a savepoint ahead of the risky operation:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 50
WHERE id = 10;

SAVEPOINT optional_operation;

-- Application attempts an operation that may violate a constraint.
INSERT INTO users(id, email)
VALUES (1, 'duplicate@example.com');

-- On error, roll back to the savepoint.
ROLLBACK TO SAVEPOINT optional_operation;

-- Parent transaction can continue.
INSERT INTO audit_log(id, message)
VALUES (20, 'optional operation skipped');

COMMIT;
```

The application must catch the error at the statement execution layer and then issue `ROLLBACK TO SAVEPOINT` on the same connection and transaction. If a framework already marked the transaction rollback-only or closed it, the savepoint may no longer be usable as intended.

## SQL Server: TRY/CATCH and Uncommittable Transactions

In SQL Server, catching an exception in `CATCH` does not mean the transaction is still committable. Check `XACT_STATE()`:

```sql
BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE accounts
    SET balance = balance - 50
    WHERE id = 10;

    -- A later operation may raise an error.
    INSERT INTO users(id, email)
    VALUES (1, 'duplicate@example.com');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    SELECT
        ERROR_NUMBER() AS error_number,
        ERROR_MESSAGE() AS error_message,
        XACT_STATE() AS transaction_state,
        @@TRANCOUNT AS transaction_count;

    IF XACT_STATE() = -1
    BEGIN
        ROLLBACK TRANSACTION;
    END
    ELSE IF XACT_STATE() = 1
    BEGIN
        -- Can roll back the whole transaction or to a savepoint
        -- if a valid savepoint exists and business logic allows continuing.
        ROLLBACK TRANSACTION;
    END;

    THROW;
END CATCH;
```

If `XACT_STATE() = -1`, the transaction cannot commit and cannot roll back to a savepoint to continue. It must be rolled back completely. If state equals `1`, the transaction remains committable; the application can roll back completely or roll back to a previously created savepoint. Consider `SET XACT_ABORT` since it determines whether runtime errors force transaction rollback.

## Oracle: Statement-Level Atomicity

Oracle guarantees statement-level atomicity: if a DML statement fails, changes made by that individual statement are undone while the preceding transaction normally remains active. Example:

```sql
UPDATE accounts
SET balance = balance - 50
WHERE id = 10;

-- If this statement fails, only this statement's changes are rolled back.
INSERT INTO users(id, email)
VALUES (1, 'duplicate@example.com');

-- The transaction can continue if the session and transaction remain valid.
INSERT INTO audit_log(id, message)
VALUES (20, 'duplicate handled');

COMMIT;
```

If the application needs to roll back multiple statements as a group, place a savepoint before that group. Oracle can also roll back the statement causing a deadlock while keeping the rest of the transaction open; the application must handle the error and decide whether to continue or roll back.

DDL is the major exception: the pre-DDL implicit commit renders earlier DML non-rollbackable. Therefore, never insert DDL into the middle of a business transaction expecting a savepoint to preserve a rollback boundary.

## SQLite: ABORT, FAIL, and ROLLBACK

In SQLite, distinguish ordinary SQL errors from the conflict algorithm chosen on constraints. For instance, `ABORT` undoes changes of the failing statement and keeps the outer transaction alive; `FAIL` retains changes for rows processed before the failing row within the same statement; `ROLLBACK` aborts the transaction.

When an application executes multi-row batch inserts or updates, choosing `OR FAIL` instead of the default `OR ABORT` can leave partial state from a single statement. That may be undesirable if business rules require the whole batch to succeed or fail atomically.

When using savepoints to handle part of a batch, check for errors, roll back to the savepoint, and release only once you decide to keep the remaining changes. Never assume a rollback ended the transaction before calling `COMMIT`: `ROLLBACK TO` does not end the outer transaction.

## Impact of DDL on Savepoints and Error Handling

A savepoint is valid only while its enclosing transaction remains alive. Therefore, an implicit commit from DDL can destroy savepoints before the application ever rolls back.

| DBMS | Ordinary DDL and Previously Created Savepoints |
| --- | --- |
| MySQL InnoDB | Implicit-commit DDL ends the transaction and clears savepoints. Temporary table DDL is an exception regarding implicit commit, yet temporary table changes cannot be rolled back. |
| PostgreSQL | Supported transactional DDL can roll back to a savepoint. Commands forbidden inside a transaction block raise an error; handle transaction post-error state accordingly. |
| Oracle | DDL commits before executing, terminating prior savepoints and the prior transaction. |
| SQL Server | Transactional DDL can roll back to a savepoint; commands not supporting transactions must run outside transactions. |
| SQLite | Ordinary transactional DDL can roll back to a savepoint; commands with transaction restrictions such as `VACUUM` must run separately as required. |

For migrations, a safe practice is separating schema changes from business transactions processing data. Especially on MySQL and Oracle, never place DDL inside a DML sequence if the application expects to roll back the entire sequence when a later step fails.

## Building Recoverable Migrations

Migrations must be designed around each database dialect's transactional capabilities. A straightforward migration might consist of:

1. Checking current schema state and migration version.
2. Executing DDL in groups that the database allows to run transactionally.
3. Performing data backfills in retryable batches.
4. Validating constraints and data after transformation.
5. Marking the migration complete via the migration tool's tracking mechanism.

With PostgreSQL, you can wrap multiple ordinary DDL statements in a transaction, while separating commands forbidden inside transaction blocks such as `CREATE INDEX CONCURRENTLY`.

With MySQL and Oracle, assume many DDL statements trigger implicit commits. Migrations must be able to resume after partial DDL has already succeeded. Never rely on transaction rollback to undo schema changes or pre-DDL DML. Break migrations into small steps, check existing object state, and use forward-fix procedures when rollback is impossible.

With SQL Server, many DDL statements can run in transactions, though disallowed commands must still be excluded and `XACT_STATE()` handled on error. With SQLite, transactions can wrap ordinary DDL, keeping in mind restrictions around `VACUUM`, locking, and journal mode.

### Idempotent Migrations and Pre-Flight Checks

A migration may be re-run if a process stops after altering the database but before the tool records completion. Understand how your migration tool records history and recovers from partial runs.

Do not simply slap `IF NOT EXISTS` onto every DDL statement without verifying object definitions. A table that already exists with the wrong column type or a missing index is not equivalent to a completed migration. Compare required metadata or let the migration tool manage versions and checksums.

When DDL cannot be rolled back, prepare forward-compatible steps: add a compatible column, backfill, switch the application to the new column, and only then drop the old column in a separate migration. Multi-phase rollouts reduce the risk of needing to revert a non-rollbackable schema change.

## Handling Savepoints in Java Applications

JDBC provides savepoint APIs via `Connection`:

```java
Connection connection = dataSource.getConnection();
connection.setAutoCommit(false);

try {
    insertOrder(connection, order);

    Savepoint optionalStep = connection.setSavepoint("optional_step");
    try {
        insertOptionalNote(connection, order);
        connection.releaseSavepoint(optionalStep);
    } catch (SQLException optionalFailure) {
        connection.rollback(optionalStep);
        // Can record that the optional step was skipped,
        // provided the transaction remains valid on the target database.
    }

    connection.commit();
} catch (SQLException failure) {
    connection.rollback();
    throw failure;
} finally {
    connection.close();
}
```

This is an illustrative structure. Verify behavior against your specific driver and database:

- On PostgreSQL, rolling back to a savepoint recovers the transaction after a statement error.
- On MySQL InnoDB, many statement errors do not abort the transaction, yet a deadlock may have already rolled back the whole transaction; never continue relying on a lost savepoint.
- On Oracle, statement-level rollback typically keeps the transaction active, yet DDL can trigger an implicit commit and break savepoint boundaries.
- On SQL Server, if the transaction is in `XACT_STATE() = -1`, rolling back a savepoint cannot make the transaction committable again.

In Spring applications, `@Transactional` normally manages connections and rollbacks according to framework exception rules. Catching a `DataAccessException` and continuing execution does not guarantee the database transaction can continue. PostgreSQL may have marked the transaction aborted; SQL Server may be in an uncommittable state; Spring itself may have marked the transaction rollback-only.

If localized error handling via savepoints is needed, use a transaction manager and savepoint API compatible with your database and driver. `PROPAGATION_NESTED` is often implemented using savepoints when supported by the transaction manager, though not every transaction manager or JPA provider enables or supports nested propagation identically. Verify configuration before relying on it.

Never catch an error and ignore it without rolling back to a savepoint or verifying transaction state. If the database has marked the transaction unable to continue, subsequent statements will fail or the final commit will not succeed.

## Rules for Choosing Error-Handling Strategy

When a statement fails, follow this sequence:

```mermaid
flowchart TD
    A[Statement raises error] --> B{DBMS and transaction state?}
    B --> C[Transaction active and committable]
    B --> D[Transaction aborted or uncommittable]
    B --> E[Transaction rolled back or implicitly committed]
    C --> F{Savepoint before error?}
    F -- Yes --> G[Roll back to savepoint if dialect supports it]
    F -- No --> H[Decide to continue or roll back completely]
    G --> I[Continue remaining work if business logic permits]
    H --> J[Commit or roll back per state]
    D --> K[Roll back whole transaction or to valid savepoint]
    E --> L[Start new transaction and reconcile committed state]
```

Before continuing, determine:

1. Did the failing statement roll back only itself or the entire transaction?
2. Does the transaction still exist? If so, is it still committable?
3. Does a savepoint created before the error still exist?
4. Did an implicit commit occur due to DDL or an administrative command?
5. Were any operations already committed or executed outside the database?
6. If retrying, should you re-run only a statement or the entire transaction?

Specifically, if a transaction partially committed due to an implicit commit, retrying the entire workflow could duplicate DML or collide on schema objects. Re-read database state before deciding to retry.

## Quick Decision Table

| Situation | Recommended Handling |
| --- | --- |
| DDL needs to roll back alongside DML on PostgreSQL | Use a transaction block if the DDL command supports transactional execution. |
| DDL on MySQL or Oracle | Separate from business transactions; assume implicit commit for ordinary DDL. |
| PostgreSQL statement error while keeping prior DML | Create a savepoint before the statement and roll back to it after the error. |
| MySQL InnoDB duplicate key | Normally rolls back only the statement; handle deadlock/timeout errors separately. |
| MySQL deadlock | Retry the entire transaction after InnoDB rolls back the victim transaction. |
| SQL Server catching error in `CATCH` | Check `XACT_STATE()` before committing or rolling back to a savepoint. |
| SQLite constraint conflict | Check whether `ABORT`, `FAIL`, `IGNORE`, `REPLACE`, or `ROLLBACK` is in effect. |
| DDL forbidden inside a transaction block | Move to a separate migration and prepare forward-fix recovery steps. |
| Skipping an optional step while keeping the main transaction | Use a savepoint if the database and transaction state permit it. |

## Common Design Mistakes

| Practice | Consequence | Fix |
| --- | --- | --- |
| Assuming all DDL is rollbackable | Pre-DDL DML may already be implicitly committed on MySQL or Oracle. | Check per-database behavior and separate migrations. |
| Confusing MySQL atomic DDL with transactional DDL | Cannot roll back DDL alongside user transaction work. | Distinguish statement crash atomicity from transaction rollback. |
| PostgreSQL catching exceptions and continuing without rolling back savepoint | Transaction remains in aborted state. | Roll back the entire transaction or to a savepoint created before the error. |
| SQL Server checking only `@@TRANCOUNT` | Transaction may have non-zero count yet be uncommittable. | Check `XACT_STATE()`. |
| Treating a savepoint like an independent nested transaction | Outer commit/rollback affects all changes. | Understand savepoints as markers within the parent transaction. |
| Calling `RELEASE SAVEPOINT` and assuming data is committed | Release only removes the marker; it does not commit. | Commit the outer transaction only once all business conditions are met. |
| Catching all errors and ignoring them | Transaction may already be rolled back or uncommittable. | Classify errors and verify transaction state. |
| Retrying only the last statement after a deadlock | InnoDB victim transaction already rolled back completely. | Retry the entire transactional unit of work. |
| Placing DDL between DML and rolling back to a savepoint afterward | Implicit commit may have ended the transaction and destroyed the savepoint. | Separate DDL from DML transactions on dialects with implicit commit. |

## Practice Exercise

A migration performs three steps: debit a balance in the `accounts` table, create an `audit_archive` table, and then insert an audit record. Compare outcomes when running on MySQL InnoDB, PostgreSQL, Oracle, and SQL Server if the audit insert fails.

1. Which DBMSs allow rolling back both DML and ordinary DDL within the same transaction?
2. On MySQL and Oracle, why might a final rollback fail to undo the debited balance?
3. On PostgreSQL, why can no statement execute after the error until the transaction or savepoint is rolled back?
4. If you want to keep changes before the audit step while discarding only the failing audit step, where should you place a savepoint and what syntax does each database use?
5. On SQL Server, why must you check `XACT_STATE()` inside `CATCH` before deciding to roll back to a savepoint?

A safe implementation verifies which DDL is transactional on the target database before writing migrations. On PostgreSQL or SQL Server, supported commands can be grouped in a transaction with savepoints for optional parts. On MySQL and Oracle, separate DDL from DML sequences that must roll back together, because implicit commits can persist earlier DML before DDL runs. After an error, the application must verify transaction state and committed data/schema state before retrying.
