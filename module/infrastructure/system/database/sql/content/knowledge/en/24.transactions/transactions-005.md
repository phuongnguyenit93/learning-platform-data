# Post-Error Behavior and Transaction Continuation Across DBMSs

A transaction allows multiple SQL operations to be processed as one logical unit: either all required changes are confirmed together, or they are canceled. However, **not every SQL DBMS reacts the same way when a statement inside a transaction encounters an error**.

Imagine an application transferring 100,000 VND from wallet A to wallet B:

1. Deduct 100,000 VND from wallet A.
2. Write a transfer log row.
3. Credit 100,000 VND to wallet B.
4. **COMMIT** if every step is valid; otherwise, **ROLLBACK**.

If step 2 encounters a duplicate-key error, the question is not just "which SQL failed?" but also:

- **Was step 1 undone or is it still inside the transaction?**
- **Does the current transaction still exist?**
- **Can step 3 still run?**
- **Can the pre-error work be COMMITted, or is ROLLBACK mandatory?**
- **Can a SAVEPOINT rescue the work before the error?**
- **Does another error, such as a deadlock, wipe out the entire transaction?**

This is the topic of **"Post-Error Behavior and Transaction Continuation Across DBMSs"**, in the **SQL Transactions** chapter of the **Database SQL** module. Primary hands-on examples use **PostgreSQL 15 or newer**; dedicated comparison sections describe **MySQL 8.0/InnoDB, SQL Server, SQLite, and Oracle Database**.

> **Universal safety rule:** after any important operation fails, **do not automatically COMMIT the remainder**. Inspect the error, transaction state, and business policy; default to **ROLLBACK the entire transaction** unless a partial-recovery mechanism was explicitly designed.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **statement failure**, **a transaction marked failed**, **a completely rolled-back transaction**, and **a transaction that can still COMMIT**.
2. Explain why PostgreSQL typically requires **ROLLBACK** or **ROLLBACK TO SAVEPOINT** after an error inside an explicit transaction.
3. Recognize PostgreSQL's **25P02** error state and avoid confusing it with the root cause.
4. Use **SAVEPOINT**, **ROLLBACK TO SAVEPOINT**, and **RELEASE SAVEPOINT** at the right moment.
5. Understand how **MySQL InnoDB** commonly rolls back only the failing statement while keeping the transaction open, and why deadlocks can roll back the whole transaction.
6. Use **XACT_STATE()**, **TRY...CATCH**, and **XACT_ABORT** in SQL Server to decide COMMIT/ROLLBACK.
7. Distinguish **ABORT/FAIL/IGNORE/REPLACE/ROLLBACK** behaviors when SQLite hits constraint errors.
8. Understand Oracle's typical **statement-level rollback** rule and the risk of auto-committing DDL.
9. Design application/JDBC error handling: rollback, whole-transaction retries, idempotency, and connection management.
10. Avoid inferring that "subsequent SQL still executes" means the data is consistent and safe to COMMIT.

## 2. Four Post-Error States to Distinguish

Separate these four situations, even though all of them begin with an SQL error message on the surface.

| Actual State | Meaning | Typical Action |
| --- | --- | --- |
| **Only the failing statement was undone** | Prior uncommitted changes in the transaction remain; the transaction may still be usable | Check policy, fix error or ROLLBACK; continue only if business-valid |
| **Transaction exists but cannot COMMIT** | Transaction is marked failed/uncommittable; subsequent writes may be blocked | Full ROLLBACK or ROLLBACK TO SAVEPOINT if the engine allows |
| **Entire transaction was rolled back automatically** | Uncommitted changes in the transaction were discarded | Start a new transaction if retry is appropriate |
| **Connection/session was terminated** | Cannot continue on the same connection; uncommitted transaction is usually aborted per system rules | Reconnect and verify outcome before retrying |

Knowing just the **error category** is not enough. Behavior also depends on:

- DBMS and version.
- Whether inside an **explicit transaction** or running under **autocommit**.
- Constraint/error type: UNIQUE, FK, CHECK, syntax error, deadlock, timeout, disk full, connection loss.
- Options such as **SET XACT_ABORT** or **innodb_rollback_on_timeout**.
- Whether the transaction already has a **SAVEPOINT**.
- Whether the statement is DML, DDL, engine-specific, or inside a stored procedure/trigger.

**ACID/atomicity** does not require every DBMS to share one rule for "whether a transaction can keep running after a failing statement." Atomicity allows canceling the entire unit; **post-error continuation** is an execution-semantics choice per engine.

## 3. Explicit Transactions vs. Autocommit

### 3.1. Autocommit

In typical autocommit mode, **each standalone statement** is processed as its own transaction unless the application explicitly opens a multi-step transaction.

Conceptual example:

~~~sql
UPDATE wallets SET balance = balance - 100 WHERE wallet_id = 1;
UPDATE wallets SET balance = balance + 100 WHERE wallet_id = 2;
~~~

If both statements run **independently, each auto-committing**, an error in the second statement does not undo the already-committed first statement. Therefore, autocommit is **unsuitable** for a transfer requiring atomicity.

### 3.2. Explicit Transactions

~~~sql
BEGIN;

UPDATE wallets SET balance = balance - 100 WHERE wallet_id = 1;
UPDATE wallets SET balance = balance + 100 WHERE wallet_id = 2;

COMMIT;
~~~

This is a **conceptual skeleton** using a hypothetical `wallets` table. In engines supporting `BEGIN`, both UPDATEs share one transaction. If they must succeed together, the application must **ROLLBACK whenever any mandatory step fails**.

**Important note:** a client may have options to toggle autocommit, auto-rollback on error, or halt scripts. **Client state** and **server transaction state** must be kept distinct. For example, `psql` stopping script execution on error does not mean PostgreSQL automatically rolled back the whole transaction in every setup.

## 4. PostgreSQL Practice Dataset

Create two temporary tables in a single PostgreSQL session: wallets and receipts. The data is structured to trigger UNIQUE errors when needed.

~~~sql
CREATE TEMP TABLE tx_demo_wallets (
    wallet_id INTEGER PRIMARY KEY,
    balance_vnd NUMERIC(12, 2) NOT NULL
        CHECK (balance_vnd >= 0)
);

CREATE TEMP TABLE tx_demo_receipts (
    receipt_id INTEGER PRIMARY KEY,
    wallet_id INTEGER NOT NULL
        REFERENCES tx_demo_wallets(wallet_id),
    amount_vnd NUMERIC(12, 2) NOT NULL
        CHECK (amount_vnd > 0),
    description TEXT NOT NULL
);

INSERT INTO tx_demo_wallets(wallet_id, balance_vnd)
VALUES
    (1, 1000000),
    (2, 500000);

INSERT INTO tx_demo_receipts
    (receipt_id, wallet_id, amount_vnd, description)
VALUES
    (10, 1, 10000, 'Existing receipt');
~~~

Initial state:

| Table | Key | Value |
| --- | --- | --- |
| tx_demo_wallets | wallet_id = 1 | 1,000,000 VND |
| tx_demo_wallets | wallet_id = 2 | 500,000 VND |
| tx_demo_receipts | receipt_id = 10 | Existing receipt |

To keep experiments independent, most examples use **BEGIN ... ROLLBACK** instead of COMMIT. That keeps the sample data unchanged across sections.

> **Examples marked "intentional error" are experiments:** some SQL tools halt the entire script on the first error instead of executing subsequent lines. To observe post-error state, send statements one by one on **the same connection and transaction**, then send ROLLBACK to clean up. Never run them on production tables.

## 5. PostgreSQL: An Error Typically Puts the Transaction in an Aborted State

In PostgreSQL, when a statement raises an error inside an explicit transaction, the transaction usually enters an **aborted/failed** state. Subsequent ordinary SQL commands are rejected until a **full ROLLBACK** or a **valid ROLLBACK TO SAVEPOINT** restores it.

### 5.1. Demonstrating a Duplicate-Key Error

~~~sql
BEGIN;

-- Step 1: valid write, not yet committed.
UPDATE tx_demo_wallets
SET balance_vnd = balance_vnd - 100000
WHERE wallet_id = 1;

-- Step 2: intentionally duplicate PRIMARY KEY receipt_id = 10.
INSERT INTO tx_demo_receipts
    (receipt_id, wallet_id, amount_vnd, description)
VALUES
    (10, 1, 100000, 'Duplicate receipt');

-- Step 3: cannot continue normally after the error in step 2.
UPDATE tx_demo_wallets
SET balance_vnd = balance_vnd + 100000
WHERE wallet_id = 2;

ROLLBACK;
~~~

When running step by step in the same transaction:

1. The first UPDATE temporarily brings wallet 1 to **900,000**.
2. The INSERT with **receipt_id = 10** fails because the PRIMARY KEY already exists. PostgreSQL returns a UNIQUE error, typically SQLSTATE **23505**.
3. The next UPDATE cannot succeed; the server returns:

~~~text
ERROR: current transaction is aborted,
commands ignored until end of transaction block
SQLSTATE: 25P02
~~~

4. **ROLLBACK** cancels step 1's change; both wallets return to their initial balances.

**Key takeaway:** an error in step 2 prevents PostgreSQL from continuing the transaction normally. **25P02 is a consequence of the failed transaction state**, not the root error to diagnose. Always inspect the **first error message**—in this example, **23505**.

### 5.2. Sending COMMIT When a Transaction Is Aborted Is Not an Escape

If a user sends **COMMIT** while a PostgreSQL transaction is in an aborted state, PostgreSQL does not confirm pre-error operations as a successful transaction; it **ends by rolling back** per system behavior. Some clients even print **ROLLBACK** as the response.

Therefore, never write application logic like:

~~~text
try INSERT
if INSERT fails, ignore it
eventually just COMMIT
~~~

on PostgreSQL. Not only can it not proceed, it can mislead developers about data state if they only check whether COMMIT was sent.

**Proper practice:** when an unexpected error happens inside a transaction, explicitly call **ROLLBACK**, record the root error, and decide whether to start a fresh transaction.

### 5.3. Observing the Rollback

After running the experiment and ROLLBACK:

~~~sql
SELECT wallet_id, balance_vnd
FROM tx_demo_wallets
ORDER BY wallet_id;
~~~

The results remain 1,000,000 and 500,000. The original receipt_id = 10 record remains intact and was not overwritten.

**A rollback does not "undo" previously COMMITted transactions.** It only cancels unconfirmed changes in the active transaction.

## 6. PostgreSQL: SAVEPOINT Allows Partial Recovery After an Error

In many workflows, a non-mandatory step may be attempted inside a larger transaction. If it fails, business rules may allow canceling **only from the SAVEPOINT onward**, keeping valid changes made before the SAVEPOINT.

Syntax:

~~~sql
SAVEPOINT checkpoint_name;
ROLLBACK TO SAVEPOINT checkpoint_name;
RELEASE SAVEPOINT checkpoint_name;
~~~

**SAVEPOINT** creates a recovery point. **ROLLBACK TO SAVEPOINT** discards changes since that point and returns the transaction to a continuable state upon successful rollback. **RELEASE SAVEPOINT** drops the recovery point once it is no longer needed; it **does not COMMIT the outer transaction**.

### 6.1. Hands-On: Catching an Optional Step's Failure

~~~sql
BEGIN;

-- Mandatory step: simulated update in transaction.
UPDATE tx_demo_wallets
SET balance_vnd = balance_vnd - 10000
WHERE wallet_id = 1;

-- Set savepoint before an optional step that might fail.
SAVEPOINT before_optional_receipt;

-- Intentional error: receipt_id = 10 already exists.
INSERT INTO tx_demo_receipts
    (receipt_id, wallet_id, amount_vnd, description)
VALUES
    (10, 1, 10000, 'Duplicate insert attempt');

-- After receiving the error, the recovery command must be:
ROLLBACK TO SAVEPOINT before_optional_receipt;

-- A new operation can execute after recovery.
INSERT INTO tx_demo_receipts
    (receipt_id, wallet_id, amount_vnd, description)
VALUES
    (11, 1, 10000, 'Valid insert attempt');

-- Inspect surviving changes inside the transaction.
SELECT wallet_id, balance_vnd
FROM tx_demo_wallets
WHERE wallet_id = 1;

SELECT receipt_id, description
FROM tx_demo_receipts
WHERE receipt_id IN (10, 11)
ORDER BY receipt_id;

ROLLBACK;
~~~

**Prerequisite to test:** the client must keep sending **ROLLBACK TO SAVEPOINT** after the INSERT error. Some IDEs or script runners halt execution on the first SQL error; in that case, send the rollback-to-savepoint command manually on the same connection.

After ROLLBACK TO SAVEPOINT:

- The UPDATE before the savepoint still exists **temporarily** inside the transaction.
- The failed INSERT for receipt_id = 10 was not applied.
- The INSERT for receipt_id = 11 can execute.
- The full ROLLBACK at the end cancels both the first UPDATE and INSERT id 11, restoring sample data.

### 6.2. Do Not Call RELEASE Instead of ROLLBACK TO After an Error

In PostgreSQL, immediately after an error aborts the transaction, do not attempt:

~~~sql
RELEASE SAVEPOINT before_optional_receipt;
~~~

to "skip the error." The required step is **ROLLBACK TO SAVEPOINT before_optional_receipt**. If you want to remove the savepoint after the transaction has recovered, call RELEASE SAVEPOINT afterward.

**RELEASE does not mean COMMIT; ROLLBACK TO does not mean full ROLLBACK.**

### 6.3. Savepoints Do Not Make an Invalid Business Flow Valid

Suppose a money transfer requires all three steps to succeed. If logging fails in step 2 yet the system still commits step 1's debit, the transaction violates audit requirements. Partial rollback should only be used when **business rules permit that portion to fail while the whole remains valid**.

For real transfers, the safe choice is usually **full ROLLBACK and fix or retry from scratch**. Savepoints fit truly **optional** operations—such as supplemental non-mandatory metadata—and still require proper audit policies.

## 7. PostgreSQL: Why Is 25P02 Not the Root Cause?

Suppose logs contain multiple errors:

~~~text
ERROR 23505: duplicate key value violates unique constraint
ERROR 25P02: current transaction is aborted
ERROR 25P02: current transaction is aborted
ERROR 25P02: current transaction is aborted
~~~

Only the first error **23505** tells you a `receipt_id` collided. Subsequent **25P02** errors merely say the application kept sending SQL while the transaction was already aborted.

PostgreSQL SQLSTATE codes worth recognizing:

| SQLSTATE | Common PostgreSQL Name | Operational Meaning |
| --- | --- | --- |
| **23505** | unique_violation | Record violates UNIQUE/PRIMARY KEY |
| **23503** | foreign_key_violation | Referential integrity constraint violated |
| **23514** | check_violation | CHECK constraint violated |
| **23502** | not_null_violation | Required non-null value missing |
| **25P02** | in_failed_sql_transaction | Transaction already failed earlier; needs proper rollback |
| **40P01** | deadlock_detected | Transaction chosen as deadlock victim; retry whole unit where appropriate |
| **40001** | serialization_failure | Retry **the whole transaction**, not just one arbitrary statement |
| **57014** | query_canceled | Query canceled, e.g. by statement_timeout or user cancel |

Do not assume every SQLSTATE can be resolved by **retrying the exact same SQL command**. A UNIQUE violation from duplicate input data will not disappear on retry, whereas deadlock/serialization failures may be transient if retried properly.

### 7.1. Errors Outside an Explicit Transaction

If an invalid SQL statement is sent **outside an explicit transaction** in autocommit mode, PostgreSQL rolls back that single statement's implicit transaction and accepts the next statement normally. This **does not contradict** explicit-transaction abort behavior: the two cases have **different transaction boundaries**.

### 7.2. `psql` and `ON_ERROR_ROLLBACK`

**`psql`** has a client option **ON_ERROR_ROLLBACK**, which uses internal savepoints to let interactive users run multiple statements in a transaction without a typo ruining the whole session. Meta-command example:

~~~text
\set ON_ERROR_ROLLBACK on
~~~

This is a **`psql` client setting**, not a universal PostgreSQL transaction property, and does not apply automatically to JDBC drivers or applications.

`psql`'s **ON_ERROR_STOP** option controls whether the client stops script processing on error. Distinguish **stopping client command submission** from **server-side rollback/savepoints**.

## 8. MySQL InnoDB: Statement Errors Usually Do Not Abort the Whole Transaction

On **MySQL 8.0 with InnoDB**, many DML errors such as duplicate-key violations usually cause **only the failing statement to roll back**, while the explicit transaction remains active and earlier uncommitted changes stay intact.

This is a **major difference from PostgreSQL's default post-error aborted behavior**.

### 8.1. MySQL Example

The example below is for MySQL 8.0/InnoDB—do not run it verbatim against Section 4's PostgreSQL temp tables:

~~~sql
CREATE TABLE mysql_tx_demo (
    id INT PRIMARY KEY,
    note VARCHAR(100) NOT NULL
) ENGINE = InnoDB;

INSERT INTO mysql_tx_demo(id, note)
VALUES (10, 'Already exists');

START TRANSACTION;

INSERT INTO mysql_tx_demo(id, note)
VALUES (11, 'Before error');

-- Intentionally trigger duplicate key error, typically MySQL error 1062.
INSERT INTO mysql_tx_demo(id, note)
VALUES (10, 'Duplicate');

-- Usually still permitted to run in InnoDB.
INSERT INTO mysql_tx_demo(id, note)
VALUES (12, 'After error');

-- Use ROLLBACK in this experiment so 11 and 12 are not saved.
ROLLBACK;
~~~

Suppose the client keeps sending commands after the error:

1. Row `id = 11` is inserted in the transaction.
2. Inserting `id = 10` raises **Duplicate entry**.
3. Inserting `id = 12` can still succeed.
4. If **COMMIT** is sent instead of ROLLBACK, both `id = 11` and `id = 12` **can be persisted**, even though an intermediate statement failed.

**Therefore, MySQL allowing the next SQL statement to run does not mean you should COMMIT.** For an operation that must succeed completely, the application must mark the transaction failed and ROLLBACK prior commands itself.

### 8.2. This Is InnoDB Behavior, Not Every Storage Engine

MySQL supports storage engines with different transactional capabilities. **InnoDB** supports transactions; non-transactional engines behave differently on rollback. When a system mixes transactional and non-transactional tables, assuming "ROLLBACK undoes every change" can fail.

**Before relying on rollback**, verify that tables use a **transactional engine** such as InnoDB, and understand the effects of triggers, DDL, and non-transactional operations.

## 9. MySQL InnoDB: Deadlocks and Lock Wait Timeouts Are Different Cases

Do not mechanically apply "MySQL only rolls back the failing SQL statement" to every error.

### 9.1. Deadlocks Typically Cause InnoDB to Roll Back the Entire Transaction

A deadlock scenario:

~~~text
Transaction A                  Transaction B
-------------                  -------------
locks row X                    locks row Y
waits for row Y                waits for row X
            \                  /
                 DEADLOCK
~~~

InnoDB detects the wait cycle and chooses one transaction as the victim. For the victim, **the entire transaction is rolled back** to break the deadlock. The typical MySQL error code is **1213**.

When hitting a deadlock, do not try sending COMMIT on the "old transaction" as if only one INSERT failed. Treat the business unit as failed and, if appropriate, **start a new transaction and retry the whole operation**.

### 9.2. Lock Wait Timeouts May Roll Back Only the Statement

Waiting too long for a lock usually produces MySQL error **1205**. Under common InnoDB settings, a lock wait timeout may roll back **only the waiting statement**, leaving the transaction open.

However, the **`innodb_rollback_on_timeout`** setting causes MySQL to roll back **the entire transaction** on timeout. Thus, handling must rely on **actual configuration and state**, not just seeing the word "timeout."

In particular, a transaction that timed out on an essential write **must not be partially COMMITted** merely because the engine still lets another statement run.

### 9.3. DDL Can Implicitly COMMIT

In MySQL, many DDL commands such as **CREATE TABLE** and **ALTER TABLE** trigger an **implicit commit**. If an application runs a data-import transaction and injects a DDL statement mid-way, atomicity boundaries can shift unexpectedly.

Therefore, separate **schema migrations** from **business transactions**, and verify commit rules for each command in your MySQL version.

## 10. SQL Server: Transaction State Depends on Error Type and XACT_ABORT

In **SQL Server**, some errors fail only the statement, while others render the transaction **uncommittable** or roll it back completely. **SET XACT_ABORT ON/OFF** and **TRY...CATCH** handling play a major role.

Never make a blanket statement that SQL Server is "just like PostgreSQL" or "just like MySQL" for all errors.

### 10.1. `XACT_STATE()` Is the Decision Tool

SQL Server provides:

~~~sql
SELECT XACT_STATE() AS transaction_state;
~~~

Values:

| XACT_STATE() | Meaning | Committable? | Typical Action |
| ---: | --- | --- | --- |
| **1** | Active, **committable** transaction exists | **Yes**, technically | COMMIT only if business rules allow; otherwise ROLLBACK |
| **-1** | Transaction exists but is **uncommittable** | **No** | ROLLBACK entire transaction |
| **0** | No active user transaction | Nothing to COMMIT | Verify outcome; may start a new transaction |

**`@@TRANCOUNT`** reports the logical nesting depth of transactions, yet **does not tell you whether the transaction is still committable**. When `XACT_STATE() = -1`, `@@TRANCOUNT` can still be greater than 0.

**Never use `@@TRANCOUNT > 0` as the sole check before COMMIT.** Inspect `XACT_STATE()` and business rules.

### 10.2. `SET XACT_ABORT OFF`: Some Errors Allow Continuing

In many ad-hoc contexts, **SET XACT_ABORT OFF** lets certain errors such as constraint violations fail only the statement without aborting the transaction. Illustrative SQL Server example:

~~~sql
SET XACT_ABORT OFF;

CREATE TABLE #tx_demo (
    id INT PRIMARY KEY,
    note NVARCHAR(100) NOT NULL
);

INSERT INTO #tx_demo(id, note) VALUES (10, N'Already exists');

BEGIN TRY
    BEGIN TRANSACTION;

    INSERT INTO #tx_demo(id, note)
    VALUES (11, N'Before error');

    -- Intentionally duplicate key. Typically error 2627.
    INSERT INTO #tx_demo(id, note)
    VALUES (10, N'Duplicate');

    INSERT INTO #tx_demo(id, note)
    VALUES (12, N'After error');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    SELECT
        ERROR_NUMBER() AS error_number,
        ERROR_MESSAGE() AS error_message,
        XACT_STATE() AS xact_state;

    -- Safe policy in this example: roll back on any error.
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
END CATCH;
~~~

When the duplicate-key error jumps control into CATCH, **statements after the error inside TRY do not continue running**, even if the transaction remains committable. In common duplicate-key scenarios under `XACT_ABORT OFF`, `XACT_STATE()` can be **1**; that means **it is technically possible to COMMIT** pre-error changes, **not that business rules should do so**.

The example intentionally rolls back whenever an error is caught to prevent partial persistence.

### 10.3. `SET XACT_ABORT ON`: Many Errors Make the Transaction Uncommittable

~~~sql
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    -- Mandatory DML commands.
    -- Certain runtime errors can make the transaction uncommittable.
    -- ...

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    SELECT XACT_STATE() AS xact_state;

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
~~~

With **XACT_ABORT ON**, many runtime DML errors abort the entire transaction or put it into state **-1** inside `TRY...CATCH`. When `XACT_STATE() = -1`, you can only **read data** or **ROLLBACK the whole transaction**; writes and COMMIT are disallowed.

**Do not claim every error always yields -1.** Some errors already rolled back the transaction (`XACT_STATE() = 0`), some errors are not caught by `TRY...CATCH` at the same level, and severe errors can drop the connection. Handle all three values.

### 10.4. `RAISERROR` and `THROW` Behave Differently

In SQL Server, **THROW** honors **SET XACT_ABORT**; **RAISERROR** has differences and does not follow `XACT_ABORT` the way `THROW` does. When applications raise custom business errors, the choice of error-raising statement can affect transaction state.

Therefore, do not assume a `RAISERROR` inside a stored procedure has the exact same transactional effect as an engine UNIQUE error.

## 11. SQL Server: `SAVE TRANSACTION` and Limitations in State `-1`

SQL Server creates a savepoint via:

~~~sql
SAVE TRANSACTION before_optional_step;
~~~

And rolls back to a savepoint via:

~~~sql
ROLLBACK TRANSACTION before_optional_step;
~~~

Critical condition: if **`XACT_STATE() = -1`**, the transaction is **uncommittable**; you cannot use rollback-to-savepoint to write compensating changes inside a doomed transaction. You must **ROLLBACK everything**.

A structured handling skeleton:

~~~sql
-- SQL Server example, for transactions with an optional step.
SET XACT_ABORT OFF;

BEGIN TRANSACTION;
SAVE TRANSACTION before_optional_step;

BEGIN TRY
    -- Optional operation that may fail.
    -- ...
END TRY
BEGIN CATCH
    IF XACT_STATE() = 1
    BEGIN
        -- Can recover to savepoint when business rules allow.
        ROLLBACK TRANSACTION before_optional_step;
    END
    ELSE IF XACT_STATE() = -1
    BEGIN
        -- Cannot commit or roll back just a savepoint.
        ROLLBACK TRANSACTION;
    END
    -- If XACT_STATE() = 0, no active transaction remains to roll back.
END CATCH;

-- Must verify an active transaction and business policy
-- before making a final COMMIT decision.
IF XACT_STATE() = 1
    ROLLBACK TRANSACTION; -- Practice exercise discards changes.
~~~

This illustrates **branching by `XACT_STATE()`**, not a catch-all pattern to ignore every error. In real applications, specify which step is optional and **THROW/propagate the error** whenever policy requires canceling the entire workflow.

### 11.1. SQL Server Deadlock Error

SQL Server commonly returns error **1205** when a transaction is chosen as a deadlock victim. The victim transaction is already rolled back. Applications should **retry the whole transactional unit** from scratch when appropriate, rather than trying to continue the lost transaction with further SQL statements.

Retries need attempt limits, backoff, and awareness of whether external side effects already ran.

## 12. SQLite: Behavior by Conflict Resolution Algorithm

SQLite provides constraint conflict resolution algorithms: **ABORT**, **FAIL**, **IGNORE**, **REPLACE**, and **ROLLBACK**. These do not mean every SQLite error shares one rule, yet they are vital when working with UNIQUE/NOT NULL/CHECK/PRIMARY KEY in supported contexts.

### 12.1. Illustrative Table

~~~sql
CREATE TABLE sqlite_tx_demo (
    id INTEGER PRIMARY KEY,
    label TEXT NOT NULL UNIQUE
);

INSERT INTO sqlite_tx_demo(id, label)
VALUES (1, 'A');
~~~

SQLite transactions:

~~~sql
BEGIN;
-- ...
ROLLBACK;
~~~

### 12.2. ABORT: Common Default

~~~sql
BEGIN;

INSERT INTO sqlite_tx_demo(id, label)
VALUES (2, 'B');

-- Intentionally duplicate id = 1, default ABORT behavior:
INSERT INTO sqlite_tx_demo(id, label)
VALUES (1, 'C');

-- Transaction usually remains open after a constraint ABORT.
ROLLBACK;
~~~

Under the **ABORT** conflict algorithm, SQLite cancels changes from **the failing statement**, while **keeping changes from earlier statements in the transaction** and generally allowing the transaction to continue. This resembles statement-level rollback in many InnoDB/Oracle scenarios, **unlike PostgreSQL's default aborted state in explicit transactions**.

### 12.3. FAIL, IGNORE, REPLACE, and ROLLBACK

| SQLite Algorithm | General Behavior on Applicable Conflict | Watch Out For |
| --- | --- | --- |
| **ABORT** | Cancels changes of **the current statement**, keeps transaction open | Default for many constraints |
| **FAIL** | Stops on error yet **may retain** changes from earlier rows in **the same statement** | Not statement-atomic rollback |
| **IGNORE** | Skips rows violating supported constraints, continues remaining rows | Can silently hide rejected input rows |
| **REPLACE** | For UNIQUE/PRIMARY KEY, may **delete conflicting row then insert new row** | Not equivalent to UPDATE; affects foreign keys/triggers/row IDs |
| **ROLLBACK** | Cancels the **entire current transaction** on applicable conflict | Outside explicit transactions, behaves closely to ABORT |

Example:

~~~sql
-- SQLite, for experimenting on the sample table only:
INSERT OR IGNORE INTO sqlite_tx_demo(id, label)
VALUES (1, 'Duplicate id');
~~~

The conflicting row is skipped. Yet **IGNORE is not a universal business error filter**; in particular, FOREIGN KEY errors are not handled the same way as certain UNIQUE/NOT NULL/CHECK conflicts.

### 12.4. REPLACE Is Not UPDATE

~~~sql
-- SQLite:
INSERT OR REPLACE INTO sqlite_tx_demo(id, label)
VALUES (1, 'New A');
~~~

On applicable UNIQUE/PRIMARY KEY conflicts, SQLite may **delete the old row and insert a new row** instead of updating in place. This can affect foreign-key relationships, triggers, or omitted column defaults.

Do not use **INSERT OR REPLACE** as an automatic translation of PostgreSQL **ON CONFLICT DO UPDATE** if business logic requires **preserving the existing row's identity**.

### 12.5. SQLite UPSERT and Conflict Algorithms

Modern SQLite supports:

~~~sql
INSERT INTO sqlite_tx_demo(id, label)
VALUES (1, 'New A')
ON CONFLICT(id) DO UPDATE
SET label = excluded.label;
~~~

This expresses update-or-insert, distinct from **INSERT OR REPLACE**. However, if **DO UPDATE** violates another constraint, SQLite applies specific rules; the DO UPDATE action of UPSERT typically exhibits **ABORT** behavior on constraint failure regardless of outer conflict clauses.

**Never collapse all SQLite constraint violations into a single blanket rule.**

## 13. SQLite: Resource Errors Can Auto-Rollback Transactions

Beyond ordinary constraint errors, SQLite has errors such as:

- **SQLITE_BUSY**: unable to acquire required lock.
- **SQLITE_FULL**: database or device ran out of space under applicable limits.
- **SQLITE_IOERR**: I/O error.
- **SQLITE_NOMEM**: out of memory.
- Errors raised when attempting to **COMMIT** a transaction with unsatisfied deferred FOREIGN KEYs.

Depending on the error and context, SQLite may **roll back only the statement** or **automatically roll back the entire transaction**. Applications can check **`sqlite3_get_autocommit()`** to see whether the connection is still inside a transaction:

~~~text
sqlite3_get_autocommit(db) != 0
    → connection is in autocommit mode; no explicit
      transaction is currently active.

sqlite3_get_autocommit(db) == 0
    → transaction is still active.
~~~

This is an **SQLite C API**, not an SQL function callable via SELECT in every driver. Other drivers must use their corresponding API/metadata to inspect transaction state.

### 13.1. `SQLITE_BUSY` on COMMIT

In one scenario, SQLite may return **SQLITE_BUSY** when COMMIT cannot acquire a needed lock. Here, the transaction **may still remain active**, and COMMIT can be retried once lock conditions clear.

**Do not assume every failed COMMIT in SQLite already rolled back the transaction.** Inspect the error, connection, and state; apply retry logic suited to the situation.

### 13.2. Deferred Foreign Keys

With a FOREIGN KEY deferred until COMMIT, if a violation remains at COMMIT time, SQLite can **reject COMMIT while keeping the transaction open** so the application can fix the data or roll back.

This is another reason why "COMMIT failed" does not uniquely mean **everything was already undone**.

## 14. Oracle Database: Statement Errors Usually Do Not Abort the Transaction

Oracle uses **statement-level atomicity**: each DML statement rolls back to an **implicit savepoint** when it fails. Many errors such as UNIQUE violations cancel **only the current statement**, while earlier successful statements **remain inside the uncommitted transaction**.

### 14.1. Oracle Example

~~~sql
-- Oracle example, assuming oracle_tx_demo already exists:
-- CREATE TABLE oracle_tx_demo (
--     id NUMBER PRIMARY KEY,
--     note VARCHAR2(100)
-- );

INSERT INTO oracle_tx_demo(id, note)
VALUES (10, 'Already exists');
COMMIT;

INSERT INTO oracle_tx_demo(id, note)
VALUES (11, 'Before error');

-- Intentionally violate PRIMARY KEY, typically ORA-00001.
INSERT INTO oracle_tx_demo(id, note)
VALUES (10, 'Duplicate id');

-- The following statement can run on the still-open transaction.
INSERT INTO oracle_tx_demo(id, note)
VALUES (12, 'After error');

ROLLBACK;
~~~

After ROLLBACK, uncommitted rows `id = 11` and `12` are discarded; previously committed row `id = 10` remains.

Difference from PostgreSQL: on ordinary UNIQUE errors, Oracle **does not automatically block all subsequent SQL statements in the transaction merely because one DML failed**.

**Yet you must not COMMIT remaining steps if business rules demand all-or-nothing.** Technical permission from Oracle does not mean the application may persist a workflow missing mandatory steps.

### 14.2. SAVEPOINT in Oracle

~~~sql
SAVEPOINT before_optional_step;

-- Optional DML...

ROLLBACK TO SAVEPOINT before_optional_step;
~~~

Oracle supports explicit savepoints to undo changes after a marker, as well as full **ROLLBACK** of the transaction. Never confuse **implicit rollback of a single failed statement** with **rollback to an application-defined savepoint** and **full transaction rollback**.

### 14.3. DDL Typically Performs an Implicit COMMIT

In Oracle, many DDL statements execute an **implicit COMMIT** before and—when DDL succeeds—after the DDL operation. This can unintentionally confirm earlier DMLs if a developer mixes schema changes with business transactions.

For example, do not rely on:

~~~text
INSERT business data
CREATE TABLE new_table
ROLLBACK
~~~

assuming the initial INSERT is guaranteed to roll back. Oracle's DDL transaction boundaries differ from PostgreSQL. Keep **migrations** and **business DML** in separate workflows.

### 14.4. PL/SQL and Exception Handling

In PL/SQL, an exception can be caught with **EXCEPTION WHEN ... THEN ...**. Catching an exception lets the code continue, roll back to a savepoint, or re-raise, yet **does not guarantee the transaction is in a business-valid state**.

When a PL/SQL block is invoked as one client call and an unhandled error propagates out, **statement/call-level rollback** rules can affect changes made by the whole block. Distinguish carefully among:

- A DML error inside a block that is caught.
- The whole block failing and returning an error to the client.
- A larger client transaction already holding prior work before invoking the block.

**Never conclude that catching an exception means prior DMLs were committed or all rolled back.** Examine the actual transaction boundary and rollback point.

## 15. Core Comparison Table Across DBMSs

The table below summarizes **typical DML/constraint errors inside an explicit transaction**; it does not apply unconditionally to deadlocks, disconnects, or all error severities.

| DBMS | After Typical UNIQUE Error | Can Send Further DML in Same Transaction? | Typical Recovery |
| --- | --- | --- | --- |
| **PostgreSQL** | Transaction enters **failed/aborted** | **No**, prior to proper rollback | Full ROLLBACK or ROLLBACK TO SAVEPOINT set pre-error |
| **MySQL 8.0 / InnoDB** | Usually rolls back **failing statement** | **Usually yes**, unless error aborts whole transaction | Application decides ROLLBACK/continue; can use SAVEPOINT |
| **SQL Server XACT_ABORT OFF** | Some errors fail only the statement | **Possible**, when **XACT_STATE() = 1** | TRY...CATCH, check XACT_STATE, ROLLBACK per policy |
| **SQL Server XACT_ABORT ON** | Many runtime errors make transaction **uncommittable** or abort it | **No** if XACT_STATE = -1 | Full ROLLBACK; handle XACT_STATE = 0 case |
| **SQLite typical ABORT** | Cancels **current statement** | **Usually yes**, if transaction remains active | Controlled ROLLBACK/continue; check error type |
| **Oracle Database** | Usually rolls back **failing statement** | **Usually yes** | Application decides ROLLBACK/continue; SAVEPOINT |

Exceptions that must not be overlooked:

- **MySQL InnoDB deadlock**: typically rolls back **the entire transaction**.
- **SQL Server deadlock**: the victim transaction is typically rolled back.
- **PostgreSQL serialization failure/deadlock**: retry **the entire transaction** after rollback.
- **SQLite resource/COMMIT errors**: check whether the transaction is still active.
- **DDL with implicit COMMIT** on MySQL/Oracle can alter transaction boundaries.
- **Connection loss**: COMMIT outcome may be unknown on the client, requiring reconciliation.

## 16. An Error Inside a Multi-Row Statement

Not only does post-error transaction state matter: you must also ask **within a single multi-row SQL statement, are rows before the error kept?**

Conceptual example:

~~~sql
INSERT INTO target_table (id, amount)
VALUES
    (1, 100),
    (2, 200),
    (1, 300);
~~~

The third row duplicates `id = 1` on PRIMARY KEY. In most RDBMSs and standard configurations, a DML statement is atomic: an error prevents **applying any changes from the whole statement**, even though earlier rows were evaluated.

However, SQLite **INSERT OR FAIL** can retain changes made to rows processed before the error **inside the same statement**, differing from default ABORT. Furthermore, specialized bulk-load utilities, non-transactional tables, or error-handling clauses can produce different behaviors.

Hence distinguish:

1. **Atomicity of a single statement**.
2. **Atomicity of a multi-statement transaction**.
3. **Batch import policy** on whether per-row errors may be skipped.

An import tool reporting "accepted 100 rows, 3 rows failed" is insufficient to conclude **100 rows are in the main table** or **the transaction committed**, without knowing the tool's and engine's semantics.

## 17. SAVEPOINT: Comparing Recovery Operations

| DBMS | Create Savepoint | Roll Back to Savepoint | Key Reminder |
| --- | --- | --- | --- |
| PostgreSQL | SAVEPOINT s | ROLLBACK TO SAVEPOINT s | After an in-transaction error, roll back to a valid savepoint before continuing |
| MySQL/InnoDB | SAVEPOINT s | ROLLBACK TO SAVEPOINT s | Ordinary errors may allow continuing; deadlocks can abort the whole transaction and savepoints |
| SQL Server | SAVE TRANSACTION s | ROLLBACK TRANSACTION s | Do not roll back to savepoint when XACT_STATE() = -1 |
| SQLite | SAVEPOINT s | ROLLBACK TO s | Check whether transaction/savepoint still exists after the error encountered |
| Oracle | SAVEPOINT s | ROLLBACK TO SAVEPOINT s | Implicit statement rollback is common; savepoints serve app-chosen scopes |

**SAVEPOINT does not mean an independent nested transaction.** Across RDBMSs, releasing or rolling back to a savepoint cannot substitute for committing the outer transaction.

### 17.1. Markers Must Exist Before the Error

If an application only thinks of `SAVEPOINT` **after** a PostgreSQL transaction is already aborted, it cannot create a new savepoint in the failed state to rescue earlier work.

To recover past an optional step, create the `SAVEPOINT` **before running the risky step**.

### 17.2. ROLLBACK TO Does Not Restore External Resources

SAVEPOINT can roll back transactional SQL data per engine mechanics, yet **does not unsend an email**, **does not undo a completed HTTP request**, and cannot guarantee external systems reverse their actions.

For side effects outside the database, design **outboxes**, idempotency keys, queues, or compensating tasks; never treat DB rollback as real-world time travel.

## 18. Why "Can Continue" Does Not Mean "Should Continue"

Return to the money transfer example:

~~~text
BEGIN
Debit wallet A 100,000
Write transfer log → ERROR
Credit wallet B 100,000
COMMIT
~~~

Suppose MySQL/InnoDB or Oracle allows running steps after the error. If the application continues and COMMITs without the mandatory log entry, the transaction might look balanced between **the two balances** while violating **business/audit rules**.

An even worse case:

~~~text
Debit wallet A 100,000 → SUCCESS
Credit wallet B 100,000 → FAILURE
COMMIT previous step → MONEY DEDUCTED, RECIPIENT UNCREDITED
~~~

Therefore define clearly:

- **Mandatory step**: error at any step → ROLLBACK the whole transaction.
- **Optional step**: may roll back to savepoint and continue if failure is business-accepted.
- **Transient failure**: roll back then retry the whole transaction.
- **Permanent data error**: roll back, report, and require corrected input; never retry endlessly.

**Technical ability to continue is a necessary condition, never a business authorization to COMMIT.**

## 19. Deadlocks and Serialization Failures: Retry the Whole Transaction

A deadlock or serialization failure usually involves **multiple transactions competing over the same data**. Once a transaction is aborted, re-running **only the last INSERT** will not restore earlier rolled-back steps.

### 19.1. Opposite Lock-Order Example

~~~text
Transaction T1                   Transaction T2
----------------                 ----------------
UPDATE wallet 1                  UPDATE wallet 2
holds wallet 1 lock              holds wallet 2 lock
UPDATE wallet 2 → waits          UPDATE wallet 1 → waits
                  \             /
                       DEADLOCK
~~~

One way to reduce risk when locking two wallets is for transactions to **lock in a consistent order** (such as ascending `wallet_id`). Even with careful design, deadlocks can still occur in complex systems.

### 19.2. Where Should Retries Start?

For PostgreSQL **40001/40P01**, or MySQL InnoDB/SQL Server deadlocks where the transaction rolled back, the standard approach is:

~~~text
1. ROLLBACK/clean up failed transaction if needed.
2. Wait briefly with backoff.
3. Open a new transaction.
4. Re-read necessary data.
5. Re-run ALL business logic inside the transaction.
6. COMMIT if successful.
7. Stop after bounded attempts and return error if still failing.
~~~

Never merely re-run one UPDATE with parameters computed from an old snapshot, because underlying data may have changed while the earlier attempt failed.

### 19.3. Retries Are Not Suitable for Every Error

| Error | Auto-Retry Immediately? | Reason |
| --- | --- | --- |
| Deadlock | **Possible**, whole transaction, bounded attempts | Transient contention |
| Serialization failure | **Possible**, whole transaction | Snapshot/serial order must be recomputed |
| Duplicate key from duplicate import file | **Usually no** | Retrying will not make the key vanish |
| Missing parent foreign key | **Not by default** | Fix ordering/source data or wait via explicit design |
| `CHECK(amount > 0)` violation | **No** | Invalid business input value |
| Disconnect right after COMMIT | **Never retry blindly** | Must verify whether the previous attempt COMMITted |

Safe retries must also control emails, payment API calls, or external events; if already sent outside the transaction, re-running the flow can cause duplicate side effects.

## 20. Connection Loss and "Commit Outcome Unknown"

This differs sharply from a clearly returned UNIQUE error.

~~~text
Application               Database
   |                         |
   |--------- COMMIT ------->|
   |                         | COMMIT may have succeeded
   |<---- connection drops ---X
   |
   ? Unknown whether COMMIT was confirmed
~~~

When the client receives no response, possibilities include:

1. COMMIT succeeded, yet the response was lost.
2. COMMIT was never executed.
3. The database or connection failed mid-processing.

**Never conclude "the application saw an exception" means "the transaction definitely rolled back."**

### 20.1. Using Idempotency Keys to Reconcile

For example, every transfer request carries a unique **`transfer_request_id`**:

~~~sql
-- Example PostgreSQL schema for a payment processor:
CREATE TABLE transfer_requests (
    transfer_request_id TEXT PRIMARY KEY,
    from_wallet_id BIGINT NOT NULL,
    to_wallet_id BIGINT NOT NULL,
    amount_vnd NUMERIC(18, 2) NOT NULL CHECK (amount_vnd > 0),
    status TEXT NOT NULL
);
~~~

This is a **model example**—do not run it on `tx_demo_wallets` temp tables since production keys and full workflows are omitted.

If the transaction inserts/updates `transfer_request_id` **in the same transaction** as the transfer, after a connection failure the application can query **`transfer_request_id`** to see if the request was recorded. On retry, reuse the exact same idempotency key and existing-record handling rather than generating a brand-new ID.

**Idempotency does not solve all distributed issues alone**: external systems like banks or payment providers also require idempotency, reconciliation, and proper status tracking.

## 21. Error Handling in JDBC Applications

In Java, JDBC manages transactions via **`Connection`**:

~~~java
connection.setAutoCommit(false);
connection.commit();
connection.rollback();
~~~

Safe pattern when **every step is mandatory**:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public class WalletService {
    public void transfer(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                // Step 1: debit balance with sufficient-funds guard.
                // Step 2: insert transfer/log record.
                // Step 3: credit recipient balance.
                // Each step uses PreparedStatement and checks row count.

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

This is a **transaction-control skeleton**, not a complete transfer method since the business `PreparedStatement`s are omitted. The core rule is **commit only when all mandatory steps succeed**. On any exception, explicitly roll back before returning the connection to the pool.

### 21.1. Never Put Commit Inside `finally`

**Dangerous** pattern:

~~~java
try {
    // multiple SQL statements
} catch (SQLException e) {
    log(e);
} finally {
    connection.commit(); // Violates all-or-nothing policy.
}
~~~

On MySQL/Oracle, the connection may still permit COMMIT and save **pre-error steps**; on PostgreSQL, the transaction may be aborted and COMMIT results in rollback; on SQL Server, behavior depends on `XACT_STATE`. Thus the same Java code behaves drastically differently across databases.

**Calling commit must sit exclusively on the branch confirming every business condition passed.**

### 21.2. JDBC Savepoints

JDBC exposes:

~~~java
java.sql.Savepoint checkpoint = connection.setSavepoint();

try {
    // Optional operation that might throw SQLException.
} catch (SQLException ex) {
    connection.rollback(checkpoint);
    // Continue only if business rules allow and rollback succeeded.
}
~~~

Savepoint usability depends on the **driver, autocommit mode, and engine transaction state**. For example, if SQL Server is in `XACT_STATE = -1`, rolling back to a savepoint is not a valid recovery.

JDBC also provides **`DatabaseMetaData.supportsSavepoints()`** to report driver capability, though feature support does not mean **every error can be rescued by a savepoint**.

### 21.3. Never Reuse a Connection Left in an Errored Transaction

In PostgreSQL especially, if a connection remains in an aborted transaction state and returns to the pool without rollback, the next request can hit cascading **25P02** errors.

Operational rules:

- **Close/return connections per DataSource/pool contract**, never leaving transactions dangling.
- After an exception, roll back—or evict/invalidate the connection if rollback itself fails.
- Never blindly keep running SQL on a connection after connection loss.
- Set sensible timeouts, distinguishing **SQL statement timeout**, **connection acquisition timeout**, and **network timeout**.
- Never log sensitive data or raw SQL containing tokens/passwords.

### 21.4. Inspecting the Exception Alone Does Not Tell You Transaction State

`SQLException` exposes:

~~~java
String sqlState = exception.getSQLState();
int vendorCode = exception.getErrorCode();
~~~

Yet **SQLSTATE/vendor codes are only diagnostic info**. Deciding whether to continue requires knowing the database engine, transaction state, rollback capability, business policy, and whether the driver kept the connection usable.

**Never build a generic catch-all "if SQLException, ignore and continue" across multiple RDBMSs.**

## 22. Applications and Transaction-Management Frameworks

Java frameworks like Spring can manage transactions declaratively or programmatically. Keep several principles in mind:

1. **Frameworks roll back only according to failures they can observe.** If application code catches an exception without rethrowing or marking rollback-only, the framework may assume success and try to commit.
2. **Default rollback rules depend on exception types and configuration.** Never assume all checked exceptions trigger rollback identically.
3. **A PostgreSQL SQL error that aborted the transaction** is not "cured" merely by catching the exception in Java.
4. **Rollback-only** is a framework transaction-control flag, not automatically identical to an engine's uncommittable state.
5. An internal method call on the same object may bypass the framework's transaction interceptor depending on proxy setup.

Conceptual example:

~~~java
@Transactional
public void importBatch() {
    insertParent();
    insertChildren();
    updateImportStatus();
}
~~~

If `insertChildren` fails, batch correctness depends on whether the exception **propagates / marks rollback** per configuration and whether all operations actually share one real transaction.

**Never let an annotation excuse skipping an understanding of transaction boundaries, connections, isolation, and post-error DB behavior.**

## 23. Error Handling in Stored Procedures and Triggers

Every RDBMS has its own stored procedure/trigger mechanics that can **catch errors locally** or alter rollback behavior.

### PostgreSQL: PL/pgSQL EXCEPTION

In PL/pgSQL, a block with an **EXCEPTION** clause uses a subtransaction internally. Database writes inside the failing block roll back when caught, while the outer transaction can continue.

Example:

~~~sql
DO $$
BEGIN
    BEGIN
        INSERT INTO tx_demo_receipts
            (receipt_id, wallet_id, amount_vnd, description)
        VALUES (10, 1, 10000, 'Duplicate attempt');
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'Receipt 10 already exists; skipping optional step';
    END;
END;
$$;
~~~

The inner block catches **`unique_violation`**, handling the error locally rather than letting it abort the outer transaction like a top-level failing INSERT. However, catching `unique_violation` broadly can mask other UNIQUE constraints if the procedure does not check which constraint failed.

**Warning:** avoid **`EXCEPTION WHEN OTHERS`** that silently ignores all errors; it can hide severe data or operational failures.

### SQL Server: TRY...CATCH and Uncommittable State

`TRY...CATCH` catches many T-SQL errors, yet **cannot turn `XACT_STATE() = -1` back into `1`**. If the transaction is uncommittable, `CATCH` can only **roll back and report the error**.

### Oracle: EXCEPTION and Rollback Scope

PL/SQL has exception handlers; statement/call rollback and client-side transactions must be understood together. A caught exception does not auto-COMMIT data, whereas an unhandled exception escaping to the client can roll back the call's work.

### MySQL: HANDLER

MySQL offers **`DECLARE ... HANDLER`** in stored programs to handle SQL conditions. Handlers help record or react to errors, yet **cannot replace COMMIT/ROLLBACK decisions**, especially when a deadlock has already made InnoDB roll back the transaction.

**Common thread:** catching an exception at the procedural-language level does not automatically restore a transaction to a business-safe state.

## 24. Decision Flow After a Statement Fails

A practical handling flow:

~~~text
                  SQL statement fails
                         |
                         v
               Record FIRST error
              (SQLSTATE / vendor code)
                         |
                         v
              Is connection still alive?
               /               \
             NO                 YES
              |                  |
              v                  v
      Reconcile outcome    Does transaction still exist
      before any retry     and remain committable?
                                |
             +------------------+------------------+
             |                  |                  |
      Already rolled back  Uncommittable      Committable
             |                  |                  |
             v                  v                  v
        Retry whole       Full ROLLBACK?    Error in a valid
        transaction if                      optional step?
        appropriate                            /       \
                                             YES       NO
                                              |         |
                                              v         v
                                      roll back to   Full
                                      savepoint if   ROLLBACK
                                      valid
                                              |
                                              v
                                       COMMIT only if
                                       business rules hold
~~~

A cross-database application method should make **controlled decisions**, never simply deciding based on whether the very last SQL command happened to succeed.

### 24.1. Short Incident Checklist

1. **What was the first error?** PostgreSQL 25P02 may just be a cascading symptom.
2. **Explicit transaction or autocommit?** Did any earlier step already COMMIT?
3. **Which engine/configuration?** InnoDB, SQL Server `XACT_ABORT` ON/OFF, SQLite conflict algorithm?
4. **Current transaction state?** Committable, or already auto-rolled back?
5. **Was the failing step mandatory?** If yes, typically full rollback.
6. **Was a valid savepoint created beforehand?** If not, do not assume partial rollback is possible.
7. **Is the error transient?** Deadlocks/serialization failures can usually retry the whole unit.
8. **Are there external side effects?** Retries require idempotency/reconciliation.
9. **Do logs and audit records reflect the true state?** Never log "success" before COMMIT is confirmed.

## 25. Effects of Timeouts and Statement Cancellations

**Timeouts** occur at multiple layers:

- **Statement timeout:** database or client cancels a slow SQL command.
- **Lock wait timeout:** an SQL statement waits too long for a lock.
- **Query cancellation:** user or application explicitly cancels the query.
- **Network timeout:** client receives no response within configured duration.
- **Connection acquisition timeout:** application fails to borrow a connection from the pool.

They **do not necessarily share the same transactional consequence**.

### 25.1. PostgreSQL `statement_timeout`

~~~sql
BEGIN;

SET LOCAL statement_timeout = '100ms';

-- Experiment that will be canceled; do not run in production:
SELECT pg_sleep(1);

-- After query_canceled in an explicit transaction,
-- the transaction is typically aborted.

ROLLBACK;
~~~

If `pg_sleep` is canceled by `statement_timeout`, PostgreSQL typically returns **57014** and the current transaction must be rolled back properly. **`SET LOCAL`** applies only inside the transaction, and ROLLBACK reverts the setting to its pre-transaction value.

**If the client halts scripts on timeout**, send ROLLBACK on the same connection to clean up state. Never send another query in the transaction just to "see if it still works."

### 25.2. Network-Layer Timeouts Are Harder to Diagnose

If the client loses connectivity while COMMIT is in flight, the network error alone cannot tell whether the transaction committed. Use **request IDs**, **audit tables**, or reconciliation queries to determine the true result, as in Section 20.

## 26. Business Example: Saving Orders and Order Items

Suppose a transaction includes:

~~~text
BEGIN
INSERT orders
INSERT order_items row 1
INSERT order_items row 2  ← FK error on nonexistent SKU
UPDATE inventory
COMMIT
~~~

The standard business rule is: **never publish an order missing line items or with mismatched inventory deductions**.

### PostgreSQL

The FOREIGN KEY error aborts the transaction. The application must **ROLLBACK everything**. Even with a savepoint, never roll back only row 2 and COMMIT a partial order unless partial orders are an explicit business policy.

### MySQL/InnoDB

One statement's FK error may leave the transaction active, yet business policy must still **ROLLBACK everything** if the order must be complete. Technical continuation **is not** permission to save an incomplete order.

### SQL Server

Inside `TRY...CATCH`, inspect `XACT_STATE()`; if `-1`, full rollback is mandatory; even if `1`, **business rules still require full rollback**.

### Oracle/SQLite

Many statement-level errors do not abort the transaction, yet the application must **explicitly roll back** when order consistency requires all-or-nothing.

**Cross-engine lesson:** true atomicity must be designed around the **business unit**, not "whether SQL commands after an error still execute."

## 27. Common Mistakes

| Mistake | Why It Is Dangerous | Proper Practice |
| --- | --- | --- |
| Hitting 25P02 and retrying only the failing statement | 25P02 means PostgreSQL transaction is already aborted | Find root error, roll back, then decide on retry |
| Calling COMMIT in `finally` despite `SQLException` | MySQL/Oracle may partially commit | Commit only after all mandatory steps succeed |
| Seeing MySQL run SQL after an error and thinking it's safe | Statement failed while transaction stayed open | Classify error and roll back per business rules |
| Thinking deadlocks only roll back one statement | InnoDB/SQL Server deadlocks typically roll back whole transaction | Retry entire transaction from scratch |
| Using SQL Server `@@TRANCOUNT > 0` to always COMMIT | Misses uncommittable transactions | Check `XACT_STATE()` |
| Assuming `XACT_ABORT ON` always yields `-1` | Some errors already rolled back (`0`); behaviors vary | Handle `1`, `-1`, and `0` |
| Rolling back to savepoint in SQL Server when `XACT_STATE = -1` | Transaction is doomed | Full ROLLBACK |
| Creating PostgreSQL savepoint after transaction aborted | Cannot add savepoints in a failed transaction | Set savepoint before risky steps |
| Calling `RELEASE SAVEPOINT` after error to "recover" | RELEASE does not undo failing changes | `ROLLBACK TO SAVEPOINT` first |
| Treating SQLite `INSERT OR REPLACE` as `UPDATE` | Deletes then inserts; impacts FKs/triggers | Use UPSERT or genuine UPDATE |
| Assuming SQLite keeps transactions open after all errors | Some resource errors auto-rollback | Inspect connection state |
| Assuming failed SQLite COMMIT always rolled back | `SQLITE_BUSY` / deferred FK can keep transaction open | Check error and state before retry/rollback |
| Thinking Oracle DML errors auto-rollback all prior work | Usually only the failing statement rolls back | Explicitly ROLLBACK for all-or-nothing |
| Mixing DDL into MySQL/Oracle business transactions | DDL can implicitly COMMIT | Separate migrations from business transactions |
| `SELECT NOT EXISTS` then `INSERT` across two workers | Race condition | UNIQUE constraints and proper upserts/locks |
| Retrying only the last UPDATE after serialization failure | Old transaction was aborted; data must be re-read | Retry the entire unit |
| Retrying payment requests without idempotency key | Can trigger external calls twice | Use request identifiers and reconciliation |
| Writing "success" audit before COMMIT | Audit and business tables can diverge | Record final status after transaction confirms |
| Catching exception without rethrowing/marking rollback | Framework may still attempt COMMIT | Enforce explicit rollback policy |
| Returning aborted PostgreSQL connection to pool | Cascading 25P02 errors on future requests | Roll back/reset connection before returning |

## 28. Hands-On Exercises

Exercises use temporary tables **`tx_demo_wallets`** and **`tx_demo_receipts`** from Section 4 for PostgreSQL, unless another engine is specified. For intentional-error experiments, run statements one by one in one transaction on the same connection and finish with **ROLLBACK** to preserve the baseline data.

1. Create both temporary tables per Section 4. Note wallet 1 and wallet 2 balances before testing transactions.
2. Inside `BEGIN`, deduct 100,000 from wallet 1, then INSERT `receipt_id = 10`. Record the first error's SQLSTATE.
3. After the error in Exercise 2, try `SELECT COUNT(*)` from `tx_demo_wallets` in the same transaction. Which status code does PostgreSQL return?
4. Run `ROLLBACK` and re-read both balances. Why did the valid pre-error deduction disappear?
5. Place a `SAVEPOINT` before INSERT `receipt_id = 10`, trigger the error intentionally, then run **ROLLBACK TO SAVEPOINT**. Can you run `SELECT` afterward?
6. In the same transaction from Exercise 5, INSERT `receipt_id = 11` after rolling back to the savepoint. Why is this allowed?
7. Compare **ROLLBACK TO SAVEPOINT** vs. **full ROLLBACK** when a wallet was updated before the savepoint.
8. Explain why **RELEASE SAVEPOINT** does not substitute for rolling back to a savepoint after a PostgreSQL error.
9. In PostgreSQL, distinguish **23505** from **25P02**: which one should be logged as the root cause?
10. Test `statement_timeout` with `pg_sleep(1)` inside a transaction and `SET LOCAL statement_timeout = '100ms'`. State what must happen after `query_canceled`.
11. Explain why two transfer UPDATEs must not run as two separate autocommitted statements.
12. Describe MySQL/InnoDB behavior when an INSERT hits a duplicate key inside a transaction: can valid prior INSERTs still survive?
13. If MySQL lets another INSERT succeed after a duplicate-key error, should a money-transfer workflow COMMIT? Why or why not?
14. Compare MySQL errors **1062**, **1213**, and **1205** by cause and typical rollback scope.
15. Describe the effect of **`innodb_rollback_on_timeout`** and why not all lock wait timeouts behave identically.
16. In SQL Server, state the meaning of **`XACT_STATE() = 1, -1, 0`** and the corresponding handling.
17. Why is **`@@TRANCOUNT = 1`** insufficient to guarantee SQL Server can COMMIT?
18. Write a SQL Server `TRY...CATCH` skeleton using **`SET XACT_ABORT ON`**, rolling back when `XACT_STATE() <> 0`, and `THROW`.
19. Explain why SQL Server cannot roll back to `SAVE TRANSACTION` when `XACT_STATE() = -1`.
20. In SQLite, distinguish **INSERT OR ABORT**, **INSERT OR FAIL**, **INSERT OR IGNORE**, **INSERT OR REPLACE**, and **INSERT OR ROLLBACK**.
21. Why is **INSERT OR REPLACE** not a safe translation of PostgreSQL `ON CONFLICT DO UPDATE`?
22. If SQLite returns `SQLITE_BUSY` on COMMIT, can you assume the transaction rolled back? What must you check?
23. For Oracle, explain statement-level rollback and why one failing DML statement usually does not block subsequent DML statements.
24. Explain why DDL should be separated from data transactions in MySQL or Oracle.
25. Write JDBC pseudocode: catch `SQLException`, call `rollback`, attach any rollback failure as a suppressed exception, and rethrow the original error.
26. Propose a retry policy for deadlock/serialization failures with up to three attempts and backoff; why must the whole transaction re-run?
27. Suppose an application disconnects right after sending COMMIT for a transfer. Why must it not send a new request with a different `transfer_request_id`?
28. An email task succeeds mid-transaction, and then the transaction rolls back. Is the email rolled back? Design a way to avoid duplicate sends.
29. An order has 3 item rows, and the 3rd row violates an FK. Propose rollback policies in PostgreSQL, MySQL, SQL Server, SQLite, and Oracle.
30. Describe an error scenario that may safely be skipped using a savepoint and one that **must not be skipped** even though a savepoint could technically recover.

### Self-Check Questions

**Question 1.** Does PostgreSQL allow running a normal UPDATE after a UNIQUE error inside an unrolled-back explicit transaction?

**Answer:** **Usually no.** The transaction is aborted and subsequent statements receive **25P02**. Either full ROLLBACK or a valid ROLLBACK TO SAVEPOINT is required.

**Question 2.** Is 25P02 necessarily the root cause?

**Answer:** **No.** It normally indicates the transaction failed on an earlier command. Find the first error, such as 23505.

**Question 3.** If MySQL/InnoDB still allows an INSERT after a duplicate-key error, should you COMMIT a money transfer?

**Answer:** **No, if the failing step was mandatory.** Technical ability to continue does not make a business flow missing a required step valid.

**Question 4.** Can SQL Server `XACT_STATE() = -1` be COMMITted?

**Answer:** **No.** The transaction is uncommittable; full ROLLBACK is required.

**Question 5.** Does `XACT_STATE() = 1` mean the application must COMMIT?

**Answer:** **No.** It only means the transaction is technically committable; business rules may still require ROLLBACK.

**Question 6.** Does SQLite `INSERT OR FAIL` behave like ABORT for earlier rows inside the same statement?

**Answer:** **No.** FAIL may keep changes from rows processed before the error inside the same statement; ABORT usually cancels the entire statement's changes.

**Question 7.** Does a UNIQUE DML error in Oracle usually auto-rollback all earlier DML in the transaction?

**Answer:** **No.** Oracle normally rolls back only the failing statement, keeping the transaction and prior DML open until COMMIT/ROLLBACK.

**Question 8.** Does `SAVEPOINT` recall sent emails or external API calls on `ROLLBACK TO`?

**Answer:** **No.** Database rollback does not reverse side effects that already happened outside the DB.

**Question 9.** When a transaction rolls back due to deadlock, is retrying only the last SQL command enough?

**Answer:** **No.** You usually must open a new transaction, re-read data, and re-run the entire business logic if retry rules permit.

**Question 10.** Does a client receiving a network error after sending COMMIT prove the transaction did not COMMIT?

**Answer:** **No.** The COMMIT outcome is uncertain for the client; reconcile via request identifier or durable state.

## 29. Key Takeaways

**Post-error transaction behavior is not uniform across RDBMSs.** PostgreSQL normally puts explicit transactions into an **aborted** state on error and requires **ROLLBACK** or **ROLLBACK TO SAVEPOINT**. MySQL/InnoDB and Oracle frequently **roll back only the failing statement**, allowing the transaction to stay open. SQL Server depends on **XACT_ABORT, error type, and XACT_STATE()**. SQLite uses **conflict resolution algorithms** and has resource errors that can change transaction state.

Errors can act at **statement level, transaction level, or connection level**. Before continuing, always know **how far rollback reached, whether the transaction is still active, and whether it can still COMMIT**.

**Never equate "SQL can still run" with "safe to COMMIT."** When a mandatory business step fails, the safe rule is normally **full ROLLBACK**, even if the database still lets subsequent statements run. SAVEPOINT fits only when the discarded portion is **truly optional** and the transaction remains recoverable.

Finally, **retry the entire transaction** for transient contention errors like deadlocks or serialization failures when appropriate; never blindly retry permanent data errors, and never assume a lost COMMIT response means rollback. Establish clear transaction boundaries, logging, idempotency, and connection hygiene so the same business logic stays correct across different database engines.
