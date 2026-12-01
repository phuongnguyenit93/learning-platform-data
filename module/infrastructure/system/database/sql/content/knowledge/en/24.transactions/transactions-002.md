# BEGIN or START TRANSACTION, COMMIT, and ROLLBACK

In an application, a business operation may require **multiple SQL statements** yet only be considered successful when **all related changes succeed**. For example, transferring 150,000 VND from account A to account B involves at least two changes: debiting A and crediting B. If the first statement succeeds and the second fails without transaction management, the total balance across the two accounts can become wrong.

An **SQL transaction** is a unit of work that the database processes according to consistency rules. The key commands:

- **`BEGIN` or `START TRANSACTION`**: begins an explicit transaction scope in DBMSs that support that syntax.
- **`COMMIT`**: requests confirmation of the transaction's changes; once committed successfully, they can no longer be undone by a normal `ROLLBACK` of that transaction.
- **`ROLLBACK`**: cancels uncommitted changes belonging to the transaction, returning data within the database's scope to its pre-transaction state.

Conceptual example:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 150
WHERE account_id = 1;

UPDATE accounts
SET balance = balance + 150
WHERE account_id = 2;

COMMIT;
```

In a real system, **the snippet above cannot yet be considered sufficiently safe**: you must check that the accounts exist, balance is sufficient, currency matches, tenant matches, updated row count, concurrency locking, and a transaction code to prevent duplicate processing. This lesson will add those elements step by step.

This content belongs to **Database SQL → SQL Transactions**, using **PostgreSQL** as the primary practice DBMS. Later sections distinguish the syntax and transaction behavior of MySQL, SQL Server, SQLite, Oracle, and application access environments. Do not assume every system uses `BEGIN` with the same meaning or that every DDL command can be rolled back identically.

> **First rule:** a transaction defines **the boundary for confirming or discarding changes**. It does not verify that business calculations are correct on its own, nor does it protect effects outside the database such as emails, HTTP APIs, or payments via another system.

## 1. Why Do Multiple SQL Statements Need One Shared Transaction?

Suppose two accounts have balances:

| Account | Balance Before Transfer |
| --- | ---: |
| A | 1,000,000 |
| B | 500,000 |
| **Total** | **1,500,000** |

When transferring 150,000 from A to B, the desired state is:

| Account | Balance After Transfer |
| --- | ---: |
| A | 850,000 |
| B | 650,000 |
| **Total** | **1,500,000** |

Without a shared transaction:

```text
UPDATE A -= 150,000   -> already committed
Connection lost or error
UPDATE B += 150,000   -> not executed
```

then A has 850,000, B still has 500,000, and the total drops to 1,350,000. Conversely, if B is credited and then failure occurs before debiting A, the total can increase erroneously.

A transaction defines the **unit of confirmation**:

```text
BEGIN
  Debit account A
  Credit account B
  Write transfer log
COMMIT if all conditions are met

ROLLBACK if an error occurs or conditions are unmet
```

Key point: **two UPDATE statements placed between BEGIN and COMMIT can still both succeed yet compute wrong numbers**, e.g., deducting 150 and adding 160. Transactions protect atomicity, while the application/database must enforce rules protecting the "total does not arbitrarily increase/decrease" invariant.

### 1.1. A Transaction Can Also Include SELECTs

Transactions are not only for `INSERT`, `UPDATE`, and `DELETE`. They can contain:

```sql
BEGIN;

SELECT ...;      -- read data to decide
UPDATE ...;      -- write changes
INSERT ...;      -- write related records

COMMIT;
```

The read and write statements share the same **connection/session** and transaction scope. Whether they see concurrent changes from other sessions depends on the **isolation level** and locking behavior.

### 1.2. A Transaction Is Not Synonymous with One SQL Statement

An individual SQL statement may be treated by the database as an implicit transaction when autocommit is on. Conversely, an explicit transaction can contain many SQL statements. You must distinguish:

- **Statement**: a single SQL command such as one `UPDATE`.
- **Transaction**: a commit/rollback unit, potentially spanning multiple statements.
- **Session/connection**: the connection context to which the transaction belongs.

You cannot run `BEGIN` on connection 1, `UPDATE` on connection 2, and expect `COMMIT` on connection 1 to confirm connection 2's update.

## 2. The Three Most Important Commands

### 2.1. BEGIN: Open a Transaction

PostgreSQL:

```sql
BEGIN;
```

or:

```sql
BEGIN TRANSACTION;
```

or:

```sql
START TRANSACTION;
```

In PostgreSQL, all three forms start an explicit transaction in normal contexts. `START TRANSACTION` follows the standard full SQL syntax; concise `BEGIN` is common in PostgreSQL scripts.

After `BEGIN`, changes made inside the transaction **do not become committed** until a successful `COMMIT`. Within the same transaction, a SELECT after an UPDATE usually sees the changes just made by that transaction.

### 2.2. COMMIT: Confirm a Transaction

```sql
COMMIT;
```

COMMIT ends the transaction by **confirming** the transaction's changes if all required conditions permit. Once it succeeds, the transaction is over. A subsequent `ROLLBACK` cannot go back and erase those **committed** changes.

Do not say "COMMIT flushes all data from RAM to disk in the exact same way on every system": durability, WAL logging, replication, synchronous commit, and infrastructure settings differ. What an application should rely on is the **durability contract of the DBMS and its active configuration**, not a single implementation story.

### 2.3. ROLLBACK: Cancel an Uncommitted Transaction

```sql
ROLLBACK;
```

ROLLBACK ends the current transaction and discards **uncommitted** changes within that transaction's scope, per database semantics. It does not cancel other already committed transactions.

Example:

```sql
BEGIN;
UPDATE accounts SET balance = balance - 150 WHERE account_id = 1;
UPDATE accounts SET balance = balance + 150 WHERE account_id = 2;

-- Operator notices the wrong account was chosen.
ROLLBACK;
```

The two uncommitted UPDATEs are canceled. This is not an operation to "restore the database to yesterday"; it only cancels the **currently open transaction**.

### 2.4. Quick Reference Table

| Command | What It Does | What You Must Not Infer |
| --- | --- | --- |
| `BEGIN` / `START TRANSACTION` | Begins an explicit transaction scope | Subsequent operations are guaranteed business-valid |
| `COMMIT` | Confirms and ends the transaction | Committed changes can be rolled back later |
| `ROLLBACK` | Cancels and ends an uncommitted transaction | Undoes emails/APIs/sequences/other commits |
| `SAVEPOINT` | Marks a position for partial rollback | Opens an independent transaction |
| `ROLLBACK TO SAVEPOINT` | Reverts to savepoint while keeping transaction open | Aborts the entire transaction like bare ROLLBACK |

## 3. Autocommit and Explicit Transactions

Many tools or drivers operate in **autocommit** mode by default: every data-modifying SQL statement, if not inside an explicit transaction, is handled as its own transaction and automatically committed upon successful completion.

Illustrative example:

```sql
UPDATE accounts SET balance = balance - 150 WHERE account_id = 1;
UPDATE accounts SET balance = balance + 150 WHERE account_id = 2;
```

If both statements are sent as **two separately autocommitted statements**:

```text
Statement 1 -> separate transaction -> COMMIT
Statement 2 -> separate transaction -> COMMIT or error
```

It is no longer possible to roll back **both as one unit** once statement 1 has committed.

With an explicit transaction:

```sql
BEGIN;
UPDATE ...;
UPDATE ...;
COMMIT;
```

both statements belong to the same transaction on the same connection.

### 3.1. Autocommit Is Not Universal SQL Syntax

Distinctions:

- PostgreSQL `psql`: typically each command outside `BEGIN` commits individually; **psql**'s AUTOCOMMIT setting has its own options.
- JDBC: a `Connection` typically starts with `autoCommit` enabled; call `setAutoCommit(false)` to manage transactions via the API.
- MySQL: has session variable `autocommit` and `START TRANSACTION`.
- SQL Server: defaults to implicit statement-level autocommit; also has `IMPLICIT_TRANSACTIONS` mode.
- SQLite: the `sqlite3` CLI/driver and DB engine have their own auto-begin/commit behavior depending on the API.

**Do not infer transaction mode solely from whether the application code contains the SQL word BEGIN.** A framework might start a transaction via the driver. Conversely, a shell might use autocommit even if there is no COMMIT in the script.

### 3.2. Running Multiple Statements in One Request Does Not Guarantee One Transaction

An HTTP request might call:

```text
DAO.updateSource()  -> connection A, autocommits
DAO.updateTarget()  -> connection B, autocommits
```

Without a mechanism passing the same connection/transaction, the two methods **do not share a transaction**. You must understand how your framework manages connections and transaction boundaries at the application layer.

## 4. PostgreSQL Dataset for Practice

Run in a single PostgreSQL session to create two temporary tables: accounts and transfer log. Temporary tables exist within the **current session**, so practice queries must run on the same session.

```sql
CREATE TEMP TABLE demo_tx_accounts (
    tenant_id INTEGER NOT NULL,
    account_id INTEGER NOT NULL,
    owner_name TEXT NOT NULL,
    balance NUMERIC(14, 2) NOT NULL CHECK (balance >= 0),
    PRIMARY KEY (tenant_id, account_id)
);

CREATE TEMP TABLE demo_tx_transfers (
    transfer_ref TEXT PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    from_account_id INTEGER NOT NULL,
    to_account_id INTEGER NOT NULL,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account_id <> to_account_id),
    FOREIGN KEY (tenant_id, from_account_id)
        REFERENCES demo_tx_accounts (tenant_id, account_id),
    FOREIGN KEY (tenant_id, to_account_id)
        REFERENCES demo_tx_accounts (tenant_id, account_id)
);

INSERT INTO demo_tx_accounts (
    tenant_id, account_id, owner_name, balance
)
VALUES
    (10, 101, 'Lan',  1000.00),
    (10, 102, 'Minh',  500.00),
    (10, 103, 'Huy',   200.00),
    (20, 101, 'Lan from another tenant', 900.00);
```

Check the initial state:

```sql
SELECT tenant_id, account_id, owner_name, balance
FROM demo_tx_accounts
ORDER BY tenant_id, account_id;
```

| tenant_id | account_id | owner_name | balance |
| ---: | ---: | --- | ---: |
| 10 | 101 | Lan | 1000.00 |
| 10 | 102 | Minh | 500.00 |
| 10 | 103 | Huy | 200.00 |
| 20 | 101 | Lan from another tenant | 900.00 |

The initial total balance of **tenant 10** is **1700.00**:

```sql
SELECT SUM(balance) AS tenant_balance_total
FROM demo_tx_accounts
WHERE tenant_id = 10;
-- 1700.00
```

### 4.1. Why Does the Primary Key Include Both tenant_id and account_id?

Tenant 10 and tenant 20 both have `account_id` 101, yet they are two distinct accounts. If an operation executes:

```sql
UPDATE demo_tx_accounts
SET balance = balance - 100
WHERE account_id = 101;
```

then **both tenants** can be affected, and the transaction can still COMMIT successfully if no constraint is violated. That is a business/authorization bug, not an SQL transaction error.

In the examples, use:

```sql
WHERE tenant_id = 10 AND account_id = 101
```

and check the **affected row count** to ensure the exact target account was selected.

### 4.2. Observing Results Without Mutating Baseline Data

The `BEGIN ... ROLLBACK` practice examples preserve the original dataset. One `COMMIT` example is explicitly noted as **actually mutating data**: if you run it, results in later sections may differ from the initial baseline. You can recreate the temp tables in a new session or wrap exploratory operations in a transaction ending with ROLLBACK.

## 5. Practice BEGIN → UPDATE → ROLLBACK

This is a safe example to observe changes **inside a transaction** without **keeping them**:

```sql
BEGIN;

UPDATE demo_tx_accounts
SET balance = balance - 100
WHERE tenant_id = 10
  AND account_id = 101;

UPDATE demo_tx_accounts
SET balance = balance + 100
WHERE tenant_id = 10
  AND account_id = 102;

SELECT account_id, balance
FROM demo_tx_accounts
WHERE tenant_id = 10
ORDER BY account_id;

ROLLBACK;

SELECT account_id, balance
FROM demo_tx_accounts
WHERE tenant_id = 10
ORDER BY account_id;
```

Before ROLLBACK, **the same transaction** sees:

| account_id | balance inside transaction |
| ---: | ---: |
| 101 | 900.00 |
| 102 | 600.00 |
| 103 | 200.00 |

After ROLLBACK:

| account_id | balance after rollback |
| ---: | ---: |
| 101 | 1000.00 |
| 102 | 500.00 |
| 103 | 200.00 |

The UPDATEs were executed yet **not committed**. ROLLBACK restores transaction-scoped data to the state before that transaction began.

### 5.1. Why Does SELECT Inside the Transaction See Uncommitted Values?

A normal transaction can **read its own writes**. This does not mean other transactions can also see those uncommitted changes. In PostgreSQL, other transactions cannot read uncommitted values from this transaction under PostgreSQL's supported isolation levels.

### 5.2. ROLLBACK Does Not Erase Every "Trace" of Activity

Rollback cancels transactional changes to data within the transaction scope, yet:

- A **sequence** value fetched via `nextval()` in PostgreSQL may still stay incremented after rollback.
- System logs may record statements or errors that occurred.
- Locks held during the transaction are released when the transaction ends.
- Emails/HTTP requests already sent externally are not automatically recalled.

**Do not use continuity of ID numbers to infer whether a transaction committed.** Gaps in sequences/auto-increment columns are valid and expected.

## 6. Practice BEGIN → UPDATE → COMMIT

Simple example (run only once if you want to keep the baseline results):

```sql
BEGIN;

UPDATE demo_tx_accounts
SET balance = balance - 150
WHERE tenant_id = 10
  AND account_id = 101
  AND balance >= 150
RETURNING account_id, balance;

UPDATE demo_tx_accounts
SET balance = balance + 150
WHERE tenant_id = 10
  AND account_id = 102
RETURNING account_id, balance;

INSERT INTO demo_tx_transfers (
    transfer_ref, tenant_id,
    from_account_id, to_account_id, amount
)
VALUES ('demo-transfer-001', 10, 101, 102, 150.00);

COMMIT;
```

If all conditions are satisfied and run once from the initial dataset:

| account_id | balance after commit |
| ---: | ---: |
| 101 | 850.00 |
| 102 | 650.00 |
| 103 | 200.00 |

Table `demo_tx_transfers` has one row recording 150.00. Tenant 10's total balance remains **1700.00**.

**Important warning:** this is an example of a **COMMIT boundary**, not a complete production transfer function. If the first UPDATE **affects 0 rows** due to insufficient funds or a missing account, subsequent statements in the script can still run and COMMIT, crediting the receiver without debiting the sender. In an application, **you must check debit/credit row counts and only COMMIT when all conditions succeed**; the next section shows a controlled pattern.

If you re-run the whole block after committing, the duplicate `transfer_ref` will trigger a unique error and roll back the transaction in PostgreSQL, yet that **does not replace idempotency design** and client handling for ambiguous COMMIT outcomes.

## 7. Check Affected Row Counts Before COMMIT

Case where the sender account does not exist:

```sql
UPDATE demo_tx_accounts
SET balance = balance - 150
WHERE tenant_id = 10
  AND account_id = 999
  AND balance >= 150;
```

The SQL statement **has no syntax error**. It updates **0 rows**. If the program still credits account 102 and COMMITs, the database persists a business-invalid state.

Even with `CHECK(balance >= 0)`, the `balance >= 150` predicate can cause the sender UPDATE to update 0 rows without raising an error. The transaction cannot know by itself that the program requires **exactly one debit and one credit**.

### 7.1. A PostgreSQL Pattern with Explicit Error Checking

To practice a transfer transaction with key checks, use a PL/pgSQL block inside a transaction. The example below **rolls back at the end** so it does not alter the dataset:

```sql
BEGIN;

DO $$
DECLARE
    v_rows INTEGER;
BEGIN
    UPDATE demo_tx_accounts
    SET balance = balance - 150
    WHERE tenant_id = 10
      AND account_id = 101
      AND balance >= 150;

    GET DIAGNOSTICS v_rows = ROW_COUNT;
    IF v_rows <> 1 THEN
        RAISE EXCEPTION 'Debit failed: expected 1 row, got %', v_rows;
    END IF;

    UPDATE demo_tx_accounts
    SET balance = balance + 150
    WHERE tenant_id = 10
      AND account_id = 102;

    GET DIAGNOSTICS v_rows = ROW_COUNT;
    IF v_rows <> 1 THEN
        RAISE EXCEPTION 'Credit failed: expected 1 row, got %', v_rows;
    END IF;

    INSERT INTO demo_tx_transfers (
        transfer_ref, tenant_id,
        from_account_id, to_account_id, amount
    )
    VALUES ('demo-transfer-sandbox', 10, 101, 102, 150.00);
END
$$;

-- You can SELECT the state inside the transaction to observe it.
SELECT account_id, balance
FROM demo_tx_accounts
WHERE tenant_id = 10
ORDER BY account_id;

ROLLBACK;
```

`GET DIAGNOSTICS ... ROW_COUNT` is PostgreSQL PL/pgSQL syntax to retrieve the number of rows affected by the previous statement. If the count is wrong, `RAISE EXCEPTION` raises an error, and the outer transaction must be **ROLLBACK**ed. In real applications, the driver typically provides the row count and manages rollback upon exception.

**Note when running this example:** if the DO block raises an exception, the PostgreSQL transaction enters an error (*aborted*) state. At that point you cannot continue running SELECT normally: issue `ROLLBACK` and fix the cause. This pattern does not cover user authentication, replay protection, or all real-world ledger/financial concerns.

### 7.2. Why Put `balance >= 150` Directly in the UPDATE?

An unsafe pattern under concurrency:

```text
SELECT balance;  -- sees 100
Application thinks it is enough to deduct 80
Meanwhile, another request also reads balance = 100
Both deduct ...
```

Atomic condition:

```sql
UPDATE demo_tx_accounts
SET balance = balance - 80
WHERE tenant_id = 10
  AND account_id = 101
  AND balance >= 80;
```

lets the database evaluate the condition during the UPDATE and acquire the appropriate lock, reducing the risk of reading an old balance and over-deducting. **You still must check the row count** and understand the DBMS's isolation/transaction level; a single atomic condition does not replace all controls when business rules span multiple rows/tables.

### 7.3. Checking the Total-Balance Invariant

A simple arithmetic check in the example:

```sql
SELECT SUM(balance) AS tenant_total
FROM demo_tx_accounts
WHERE tenant_id = 10;
```

The total before and after an internal transfer must equal **1700.00** in a model without fees, interest, or other entries. However, an unchanged total alone does not prove the right recipient account, right amount, right tenant, or valid transfer record. Both **atomicity and business semantics** must be verified.

## 8. ACID: Four Properties Used to Describe Transactions

Relational database transactions are commonly described by **ACID**:

| Property | Meaning | Connection to Example |
| --- | --- | --- |
| **Atomicity** | Changes in the transaction commit as one unit, or are rolled back | Debiting A, crediting B, and recording the transfer must succeed together |
| **Consistency** | A valid transaction moves the database from one invariant-satisfying state to another | Non-negative balances, valid FKs, internal transfer total preserved |
| **Isolation** | Concurrent transactions interact according to the configured isolation level | Two requests must not mis-deduct from reading a stale balance |
| **Durability** | After a successful commit, changes persist per the DBMS guarantees and configuration | Confirmed data does not vanish merely because the user session ends |

### 8.1. ACID Does Not Mean Every Business Bug Is Caught

If a program deducts 150 from A yet adds **170** to B, the transaction can still commit if the database schema and checks do not forbid it. **Consistency** relies on invariants being declared or checked properly. The DBMS enforces constraints it knows about, not all business rules automatically.

### 8.2. Atomicity Does Not Cover External Systems

A PostgreSQL transaction does not automatically roll back:

- Emails already sent via SMTP.
- Money transferred via an external payment provider.
- Files written to object storage.
- HTTP requests made to another service that already committed on its side.

When a business flow involves multiple systems, design **outbox, idempotency, saga, or appropriate coordination mechanisms**. Writing BEGIN/COMMIT around SQL alone does not create an atomic cross-service transaction.

### 8.3. Durability Depends on Configuration

Databases use write-ahead logs, replication, disk sync mechanisms, and varying guarantee levels. For example, a configuration that acknowledges commit before replicas have written has a different risk profile than synchronous replication. When strict durability is required, inspect the **actual durability configuration and backup/recovery architecture**, not just the COMMIT keyword.

## 9. How Do Transactions See Data?

Suppose there are two independent PostgreSQL sessions:

```text
SESSION A                             SESSION B
---------                             ---------
BEGIN;
UPDATE accounts SET balance=900
WHERE account_id=101;

SELECT balance; -- A sees 900       SELECT balance; -- B typically still
                                    -- sees previously committed value

COMMIT;

                                    SELECT balance; -- B may see 900
```

This is a theoretical illustration, not complete SQL with tenant and demo tables. The word **"may"** matters: after COMMIT, whether session B sees the new value on its next SELECT depends on isolation level, snapshot timing, and execution.

### 9.1. Dirty Read

A *dirty read* occurs when transaction B reads a value that transaction A **has not committed**. If A rolls back, B has read data that never became a confirmed state.

PostgreSQL does not allow dirty reads in its supported isolation levels; the `READ UNCOMMITTED` level name behaves like `READ COMMITTED` in PostgreSQL. Some other DBMSs allow read uncommitted with specific behaviors/caveats.

### 9.2. Non-Repeatable Read

Session A reads a row, session B updates and commits it, and session A re-reads **the same row** within A's transaction and receives a different value. That is a non-repeatable read.

In PostgreSQL `READ COMMITTED`, each statement generally gets its own snapshot, so this phenomenon can occur.

### 9.3. Phantom Read

Session A runs a conditional query, e.g.:

```sql
SELECT COUNT(*) FROM bookings
WHERE room_id = 10
  AND booking_day = DATE '2026-10-15';
```

Session B inserts a matching booking and commits. If A re-runs the COUNT query and sees one extra row, that is a form of **phantom** under isolation levels that permit it.

Do not confuse phantoms with SQL parser errors or reading a single modified row. Phantoms concern **the set of rows matching a predicate** changing between reads.

### 9.4. Lost Update and Write Skew

- **Lost update**: one transaction's write is overwritten because both sides computed updates from the same stale value without proper protection.
- **Write skew**: two transactions read a shared set of conditions and modify different rows; each looks valid individually, yet their combined final state violates an invariant.

Wrapping multiple SQL statements in a transaction **does not automatically eliminate all anomalies**. Isolation levels, locks, conditional UPDATEs, constraints, and retries are crucial components.

## 10. Transaction Isolation Levels

Common SQL isolation level names:

| Isolation level | Core Intent | Key Caveats |
| --- | --- | --- |
| `READ UNCOMMITTED` | May allow reading uncommitted data in some DBMSs | PostgreSQL treats it as READ COMMITTED |
| `READ COMMITTED` | No reading uncommitted changes; a statement reads an appropriate snapshot | Two statements in the same transaction can see different commits |
| `REPEATABLE READ` | Protects repeatability of reads per engine mechanism | Phantom protection and conflict handling differ across DBMSs |
| `SERIALIZABLE` | Outcomes equivalent to some serial execution schedule when committed | Can abort transactions via serialization failure; application must retry |

Do not assume identical isolation level names mean **identical implementation details** across PostgreSQL, MySQL/InnoDB, SQL Server, Oracle, and SQLite. Engines use MVCC, locks, snapshots, or combinations differently.

### 10.1. PostgreSQL Sets Isolation at Transaction Start

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) FROM demo_tx_accounts;

COMMIT;
```

Or:

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT SUM(balance)
FROM demo_tx_accounts
WHERE tenant_id = 10;

COMMIT;
```

`SET TRANSACTION ...` should be executed **before relevant queries** in the transaction per PostgreSQL's restrictions. Do not change isolation mid-transaction expecting it to retroactively fix earlier operations.

### 10.2. Serializable Does Not Mean No Retries Needed

In PostgreSQL, SERIALIZABLE uses conflict detection that can terminate a transaction with a **serialization failure**. This is part of the isolation guarantee: the database chooses to abort one transaction to prevent a non-serializable execution schedule.

The application must **roll back and retry the entire business logic** (provided the operation is safe to retry), typically with bounded attempts and backoff. Retrying only the final UPDATE without repeating prior checks can be wrong.

### 10.3. Isolation Does Not Replace Access Control

A serializable transaction can still UPDATE the wrong tenant if the WHERE clause only checks `account_id`. Isolation addresses concurrent interactions; **it does not replace authorization, tenant scoping, or business validation**.

## 11. Row Locking with SELECT ... FOR UPDATE in PostgreSQL

When you need to read state to decide a modification, you sometimes must **lock rows** before acting.

```sql
BEGIN;

SELECT account_id, balance
FROM demo_tx_accounts
WHERE tenant_id = 10
  AND account_id IN (101, 102)
ORDER BY account_id
FOR UPDATE;

-- Application verifies exactly 2 accounts,
-- sufficient balance, permissions, and valid statuses.

UPDATE demo_tx_accounts
SET balance = balance - 50
WHERE tenant_id = 10
  AND account_id = 101
  AND balance >= 50;

UPDATE demo_tx_accounts
SET balance = balance + 50
WHERE tenant_id = 10
  AND account_id = 102;

ROLLBACK;
```

`FOR UPDATE` requests locks on the selected rows for the duration of the transaction. Other transactions trying to update conflicting rows may have to **wait** or receive an error depending on NOWAIT/timeout/isolation behavior. `ROLLBACK` at the end releases locks and undoes the UPDATEs.

### 11.1. Do Not Hold Locks for Long

Do not start a transaction, lock accounts, and wait several minutes for the user to confirm in the UI. Keeping a transaction open can:

- Block other requests needing to modify the same rows.
- Increase deadlock or timeout risks.
- Retain old snapshots/row versions longer than necessary.
- Put pressure on resources and slow down the system.

Typically, fetch data for display **first**, and start the actual write transaction **only when the decision is made**, re-checking conditions and committing/rolling back quickly.

### 11.2. A Lock Does Not Replace Every Check

`FOR UPDATE` locks rows that **actually exist and are selected**. If a row does not exist, there is no row to lock. For invariants over **not-yet-existing rows** or complex predicates, you may need unique/exclusion constraints, SERIALIZABLE isolation, advisory/other locks, or an adapted domain model.

### 11.3. Consistent Lock Direction Reduces Deadlock Risk

In a transfer between two accounts, transaction A might lock 101 first and then want 102; transaction B locks 102 first and wants 101. Both can wait on each other in a **deadlock**.

One strategy is acquiring locks on multiple accounts in a **consistent identifier order** across all code paths. `ORDER BY account_id FOR UPDATE` is one way to express ordering in PostgreSQL, though robust lock design still requires examining execution plans, isolation levels, and other update paths; do not treat ORDER BY alone as an absolute guarantee against deadlocks.

## 12. SAVEPOINT: Partial Rollback While Keeping the Transaction Open

**`SAVEPOINT`** marks a point inside a transaction so you can undo **a portion** of later changes without necessarily undoing all earlier steps.

PostgreSQL example:

```sql
BEGIN;

UPDATE demo_tx_accounts
SET balance = balance - 10
WHERE tenant_id = 10
  AND account_id = 101;

SAVEPOINT after_debit;

UPDATE demo_tx_accounts
SET balance = balance + 20
WHERE tenant_id = 10
  AND account_id = 102;

-- Noticed 20 was mistakenly added instead of 10:
ROLLBACK TO SAVEPOINT after_debit;

UPDATE demo_tx_accounts
SET balance = balance + 10
WHERE tenant_id = 10
  AND account_id = 102;

RELEASE SAVEPOINT after_debit;

-- This is a learning example; do not keep changes:
ROLLBACK;
```

Progression:

1. The first UPDATE deducts 10 from account 101.
2. Savepoint is created.
3. The next UPDATE mistakenly adds 20 to 102.
4. `ROLLBACK TO` cancels the erroneous addition **after the savepoint**, while preserving the -10 deduction before the savepoint inside the transaction.
5. Another UPDATE adds the correct 10.
6. `RELEASE SAVEPOINT` removes the intermediate recovery point.
7. The final `ROLLBACK` cancels the **entire transaction**, including both -10 and +10.

### 12.1. ROLLBACK vs. ROLLBACK TO

| Statement | Ends Transaction? | Scope Rolled Back |
| --- | --- | --- |
| `ROLLBACK;` | Yes | All uncommitted changes of the transaction |
| `ROLLBACK TO SAVEPOINT name;` | No | Changes made after the specified savepoint |
| `RELEASE SAVEPOINT name;` | No | No rollback; releases the marker |

`SAVEPOINT` **does not create an independent transaction**, and `RELEASE SAVEPOINT` **does not mean a partial COMMIT**. If the outer transaction executes ROLLBACK after RELEASE, earlier changes are still discarded.

### 12.2. Using Savepoints When a Statement Might Fail

A PostgreSQL pattern:

```sql
BEGIN;

SAVEPOINT before_risky_step;

-- Suppose the next statement may violate UNIQUE/CHECK.
-- If it errors, the transaction is in an error state:
-- ROLLBACK TO SAVEPOINT before_risky_step;

-- After handling, valid statements can continue.
ROLLBACK;
```

Crucially, **the `ROLLBACK TO SAVEPOINT` command must actually be sent by the application when the statement fails**, rather than treating an SQL comment as an exception handler. Frameworks often expose a savepoint API or emulate nested transactions via savepoints, though exact usage depends on the driver.

### 12.3. SAVEPOINT Is Not Supported Identically Across DBMSs

PostgreSQL/MySQL/SQLite share similar savepoint syntax. SQL Server uses `SAVE TRANSACTION` and `ROLLBACK TRANSACTION savepoint_name`, with its own nested-transaction rules and error states. Do not copy every PostgreSQL command verbatim into T-SQL.

## 13. PostgreSQL: Handling Errors That Mark a Transaction Aborted

Suppose a transaction runs a statement violating `CHECK(balance >= 0)`:

```sql
BEGIN;

UPDATE demo_tx_accounts
SET balance = -1
WHERE tenant_id = 10
  AND account_id = 101;

-- PostgreSQL raises a CHECK constraint error.
```

After the error, PostgreSQL typically marks the transaction as **aborted**. Subsequent ordinary statements are rejected with a message like "current transaction is aborted..." until the transaction is rolled back or rolled back to an appropriate savepoint.

### 13.1. Proper Handling Without a Savepoint

```sql
ROLLBACK;
```

Then open a new transaction if needed. Do not blindly issue COMMIT on failed changes; in PostgreSQL, issuing COMMIT on an already failed transaction results in a rollback rather than confirming changes as the application might wish.

### 13.2. Isolating a Risky Segment

Conceptual flow:

```text
BEGIN
  safe update
  SAVEPOINT s1
  attempt potentially failing statement
     if error -> ROLLBACK TO SAVEPOINT s1
     if ok    -> RELEASE SAVEPOINT s1
  continue valid steps
COMMIT
```

Do not use savepoints to **swallow** every error. If an error indicates a violated business invariant (insufficient funds, wrong tenant, duplicate transaction), you usually must **abort the entire business transaction** rather than skipping the failing statement and committing the rest.

## 14. Can You ROLLBACK After a Successful COMMIT?

No. Consider:

```sql
BEGIN;
UPDATE demo_tx_accounts
SET balance = balance + 10
WHERE tenant_id = 10
  AND account_id = 103;
COMMIT;
```

After COMMIT succeeds, the change is **confirmed**. Running:

```sql
ROLLBACK;
```

outside an active transaction cannot undo that COMMIT.

To "undo a business action" after commit, you need **a new transaction** executing a **compensating transaction** per designed rules—such as posting an audited adjustment entry. Simply running `UPDATE balance = balance - 10` is not always valid because other transactions, balance limits, or accounting rules may have intervened since then.

### 14.1. Technical Undo vs. Business Undo

```text
Before COMMIT:  ROLLBACK -> DB discards uncommitted changes.
After COMMIT:   New transaction -> record compensation/adjustment if business allows.
```

Restoring from a backup or point-in-time recovery is a **separate data administration procedure** affecting many transactions, not a standard way to undo one committed application command.

### 14.2. Transactions Cannot Reverse External Side Effects

If the application sends a "money transferred" email **before COMMIT**, and then the transaction rolls back, the user still received the email. That is why important side effects should be tied to **committed state**, via reliable outbox/queue patterns, instead of executing mid-transaction and expecting ROLLBACK to clean them up.

## 15. Deadlocks and Timeouts: Two Outcomes to Handle

Two concurrent transactions can lock resources in opposite order:

```text
Session A: locks account 101
Session B: locks account 102
Session A: waits for lock on account 102
Session B: waits for lock on account 101
           -> DEADLOCK cycle
```

DBMSs typically include deadlock detection and pick one transaction as the **victim** to abort so the other can proceed. The application must handle the error and decide whether to retry safely.

### 15.1. Deadlock vs. Ordinary Lock Wait

- **Lock wait:** one transaction waits for another to release a lock; if the holder commits quickly, the waiter proceeds.
- **Deadlock:** transactions wait on each other in a cycle that cannot resolve by waiting; the DBMS can abort one side.
- **Lock timeout:** configured lock wait limit exceeded; the statement/transaction may be canceled depending on the DBMS.
- **Statement timeout:** an SQL statement runs longer than its configured limit, not necessarily related to deadlocks.

Do not lump all of these together as "slow SQL." Log error codes, wait durations, queries, and involved transactions to diagnose root causes.

### 15.2. Ways to Reduce Risk

- Keep transactions **short** and do not wait on UI or external APIs while holding locks.
- Access entities in a **consistent order** across business flows.
- Use appropriate indexes to reduce unnecessary row scans and locks.
- Avoid locking overly broad ranges.
- Ensure retries **do not create duplicate writes**.
- Monitor "idle in transaction" sessions and lock waits.

You cannot promise zero deadlocks in a concurrent system. The goal is to **reduce probability and handle errors properly**.

## 16. Retrying a Transaction Safely

In PostgreSQL, two error codes to know:

- **`40001`**: serialization failure.
- **`40P01`**: deadlock detected.

These errors are typical candidates for retrying **the entire transaction**, if the business operation can safely run again. Never retry infinitely; use bounded attempts and backoff/jitter as appropriate.

Conceptual application pattern:

```text
for attempt in 1..max_attempts:
    begin transaction
    try:
        verify permissions + current data
        modify related tables
        record unique transaction key
        commit
        return success
    catch serialization_failure or deadlock:
        rollback if transaction still open
        backoff
        retry entire business operation
    catch other_error:
        rollback if transaction still open
        return error
```

### 16.1. Do Not Retry Every Error

Insufficient funds, invalid FKs, unauthorized tenants, or unique conflicts may require a **business error response**, not repeated retries. Connection errors must also distinguish before vs. after COMMIT; if COMMIT outcome is unknown, blind retries can transfer money twice.

### 16.2. If Connection Drops Right After Sending COMMIT

```text
Client sends COMMIT
DB may have committed
Network drops before client receives response
```

The client enters a state where **the commit outcome is unknown**. You cannot always infer "no OK received" means the database rolled back.

For operations like transfers, use a unique **idempotent business key** (`transfer_ref`, `request_id`). Once connectivity recovers, query that key from a trusted source of truth to see whether the transaction was recorded before deciding to retry or reconcile. This is just as important as BEGIN/COMMIT.

## 17. Unique Transaction Keys and Preventing Double Execution

The demo table has:

```sql
transfer_ref TEXT PRIMARY KEY
```

A transfer request can carry a **stable transfer_ref**. When the client retries the same request, the system must return **the recorded result** or handle conflict safely, rather than debiting again simply because the HTTP request arrived twice.

### 17.1. A Conceptual Design

```text
Request: transfer_ref = T-2026-0001
          tenant 10, source 101, target 102, amount 150

Transaction:
  verify permissions
  reserve / write claim for transfer_ref T-2026-0001
  if already exists:
      reconcile original payload
      return processed status, do not transfer again
  if new:
      debit + credit + ledger atomically
  COMMIT
```

Within one transaction, an `INSERT ... ON CONFLICT` or UNIQUE constraint can serve as a **linearization point** preventing two requests with the same key from executing twice. However, the ordering of claiming, transferring, and handling duplicate/in-flight requests must be designed carefully, especially while the first request has not yet committed.

### 17.2. Do Not Just Check Existence Before Transferring

An unsafe pattern:

```text
SELECT transfer_ref -> not found
another request also SELECTs -> not found
both transfer money
then both INSERT transfer_ref
```

Both requests could alter balances before one INSERT hits a unique conflict, unless everything is inside a properly rolled-back transaction with proper concurrency protection. **UNIQUE on the log table in the same transaction** and conflict handling are core design parts, not just a pre-check SELECT.

## 18. Transactions and Multi-Row INSERT Outcomes

A statement like:

```sql
INSERT INTO demo_tx_accounts (
    tenant_id, account_id, owner_name, balance
)
VALUES
    (10, 201, 'New Customer A', 100.00),
    (10, 202, 'New Customer B', 200.00);
```

is processed as one statement. In a transactional DBMS like PostgreSQL, if part of the statement violates a constraint and causes the statement to fail, rows from that statement should not be considered partially committed as a normal outcome.

However, **multiple separate INSERT statements** outside BEGIN can autocommit individually:

```sql
INSERT INTO ...;  -- succeeds and commits individually
INSERT INTO ...;  -- fails
```

The first committed statement is not canceled by a ROLLBACK after the second fails. If you need **all-or-nothing across a multi-statement batch**, place them in one transaction or use a bulk import mechanism with appropriate commit boundaries.

### 18.1. Batches May Contain Bad Records

When loading many rows, choose:

- **All-or-nothing batch:** one row failing causes ROLLBACK of the whole batch.
- **Partial acceptance:** use staging tables, reject tables, savepoints, or chunking per policy; explicitly track committed rows and failed rows.

Do not claim "bulk import is atomic" if the tool actually commits chunk by chunk.

## 19. DELETE and ROLLBACK: Testing Dangerous Operations Safely

PostgreSQL example:

```sql
BEGIN;

DELETE FROM demo_tx_transfers
WHERE tenant_id = 10;

SELECT COUNT(*) AS transfer_rows_left
FROM demo_tx_transfers
WHERE tenant_id = 10;

ROLLBACK;
```

Inside the transaction, the transfers are removed from the view seen by the transaction. After ROLLBACK, those rows **return** to their pre-transaction committed state.

### 19.1. Watch Conditions and FKs Carefully

If a DELETE omits WHERE:

```sql
DELETE FROM demo_tx_transfers;
```

it can delete **every row** in the table unless blocked by other constraints. BEGIN is not an automatic safety confirmation: if an operator types COMMIT after an accidental delete, the deletion is confirmed.

A cautious workflow for large modifications:

```sql
BEGIN;

SELECT COUNT(*) FROM ... WHERE ...;
DELETE FROM ... WHERE ... RETURNING ...;

-- Reconcile affected rows and business conditions.
-- COMMIT if certain; ROLLBACK if wrong.
```

In production, only use RETURNING for bounded volumes to avoid dumping millions of sensitive rows into a console/log.

### 19.2. `TRUNCATE` Is Not Identical to DELETE Everywhere

PostgreSQL allows TRUNCATE inside a transaction and can roll back its data changes under PostgreSQL semantics, whereas MySQL has DDL implicit commits so you cannot assume the same. `TRUNCATE` also differs from DELETE regarding locking, triggers, and identity/sequence behavior. Never swap DELETE for TRUNCATE purely for speed without verifying target-engine rollback behavior.

## 20. DDL Inside Transactions: Significant Differences Across DBMSs

**DDL** consists of object-definition statements such as `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, and `TRUNCATE TABLE`. Transactional behavior of DDL is **not uniform across engines**.

### 20.1. PostgreSQL

Many common DDL commands can run inside a transaction:

```sql
BEGIN;

CREATE TABLE demo_tx_created_in_transaction (
    id INTEGER PRIMARY KEY
);

ROLLBACK;
```

After ROLLBACK, the newly created table **no longer exists** if it was created only inside that transaction. Yet some commands have restrictions—for example, `CREATE DATABASE` cannot execute inside a standard PostgreSQL transaction block; other special operations also have limits.

Do not extrapolate "PostgreSQL has transactional DDL" to mean **every administrative command is allowed inside BEGIN**.

### 20.2. MySQL

Many DDL statements such as `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, and `TRUNCATE TABLE` trigger an **implicit commit** in MySQL per engine rules. Assuming that:

```sql
START TRANSACTION;
ALTER TABLE orders ADD COLUMN note TEXT;
ROLLBACK;
```

reverts everything like PostgreSQL **can be false**. Modern MySQL versions have **atomic DDL** for certain operations, yet atomic DDL does not mean DDL rolls back alongside the user's outer transaction.

### 20.3. Oracle

Oracle also has DDL statements that issue implicit commits per system rules. In particular, `BEGIN` in PL/SQL opens a **procedural block**, **not a `BEGIN TRANSACTION` statement** equivalent to PostgreSQL.

### 20.4. SQL Server and SQLite

SQL Server supports transactions for many DDL operations, though certain operations are restricted or behave differently. SQLite supports DDL in transactions in many cases, though special commands and API/driver nuances still apply. The safe path is to **check the documentation for your exact DBMS version** before designing rollback-dependent migrations.

## 21. PostgreSQL: READ ONLY and Transaction Duration

If you need a read-only transaction:

```sql
BEGIN TRANSACTION READ ONLY;

SELECT SUM(balance) AS total_balance
FROM demo_tx_accounts
WHERE tenant_id = 10;

COMMIT;
```

READ ONLY blocks data modifications incompatible with read-only transaction mode under PostgreSQL rules. However, it does not grant access to sensitive data: the user still needs proper **SELECT privileges** and tenant scoping.

### 21.1. Does a Single SELECT Need BEGIN?

Not always. A standalone SELECT in autocommit mode already has a statement-level transaction scope managed by the DBMS. BEGIN is useful when you need **multiple SELECTs sharing a snapshot/isolation context** or coordinating reads and writes.

### 21.2. Never Leave a Transaction Open Across User Interaction

```text
BEGIN
SELECT lots of data
  [user goes to lunch, session stays open]
COMMIT
```

holds snapshots and resources unnecessarily. PostgreSQL may report the session state as **idle in transaction**. On MVCC databases, long transactions can block cleanup of old row versions and create performance pressure.

Manage transactions inside a code block with a clear lifetime, always having commit/rollback paths and returning connections to the pool cleanly.

## 22. Transactions in Java/JDBC Applications

In JDBC, transactions are typically controlled through the **Connection API**, not necessarily by manually sending `"BEGIN"` strings.

Illustrative example:

```java
Connection conn = dataSource.getConnection();
boolean oldAutoCommit = conn.getAutoCommit();

try {
    conn.setAutoCommit(false);

    try (PreparedStatement debit = conn.prepareStatement(
            "UPDATE accounts " +
            "SET balance = balance - ? " +
            "WHERE tenant_id = ? AND account_id = ? AND balance >= ?");
         PreparedStatement credit = conn.prepareStatement(
            "UPDATE accounts " +
            "SET balance = balance + ? " +
            "WHERE tenant_id = ? AND account_id = ?")) {

        BigDecimal amount = new BigDecimal("150.00");

        debit.setBigDecimal(1, amount);
        debit.setInt(2, 10);
        debit.setInt(3, 101);
        debit.setBigDecimal(4, amount);
        if (debit.executeUpdate() != 1) {
            throw new SQLException("Source does not exist or insufficient funds");
        }

        credit.setBigDecimal(1, amount);
        credit.setInt(2, 10);
        credit.setInt(3, 102);
        if (credit.executeUpdate() != 1) {
            throw new SQLException("Destination does not exist");
        }

        // Add ledger / idempotency key writes on the same connection
        // per business policy before committing.
        conn.commit();
    }
} catch (Exception ex) {
    try {
        conn.rollback();
    } catch (SQLException rollbackError) {
        ex.addSuppressed(rollbackError);
    }
    throw ex;
} finally {
    try {
        conn.setAutoCommit(oldAutoCommit);
    } finally {
        conn.close();
    }
}
```

The example highlights the core points:

- Use **the same Connection** for debit and credit.
- Disable autocommit when multiple statements must share a transaction.
- Use `PreparedStatement` parameters instead of concatenating user values into SQL.
- **Verify exactly one row** was updated at each step.
- COMMIT only after all required operations succeed.
- ROLLBACK on exception and restore the connection cleanly.
- Use `BigDecimal` for monetary amounts when the model requires exact decimals.

This is a **teaching pattern**, not a production transfer system: you still need idempotency protection, lock ordering, validation, audit, ledger entries, and handling ambiguous commit outcomes on connection loss. In frameworks with a transaction manager, BEGIN/COMMIT/ROLLBACK can be managed via annotations or transaction APIs instead of raw JDBC; understand proxy behavior and method boundaries.

### 22.1. Do Not Use Two Connections for One Single Transaction

```java
Connection c1 = dataSource.getConnection();
Connection c2 = dataSource.getConnection();
```

If debit uses c1 and credit uses c2, `c1.rollback()` **does not roll back** the credit committed on c2. Each connection's transaction is typically separate. Distributed transactions require a dedicated coordination mechanism; they do not appear automatically just from sharing a `DataSource`.

### 22.2. Connection Pools and Leaked Transaction State

If code opens a transaction and fails to commit/rollback before returning the connection to the pool, subsequent requests can inherit locks, isolation settings, or dirty state. Connection pools/drivers may have reset hooks, yet applications **must not blindly rely** on the pool rescuing an abandoned transaction.

### 22.3. Framework Transactions and Self-Invocation

Some frameworks implement transactions via proxies/annotations. If a method internally calls another method on the same object, the call can **bypass the proxy** and the transaction annotation may not apply as expected, depending on framework setup. Verify the actual transaction mechanics; seeing an annotation does not guarantee every call joins the transaction.

## 23. The Outbox Pattern When Emitting Events After COMMIT

A money transfer transaction might require:

```text
1. Debit source account.
2. Credit destination account.
3. Write ledger entry.
4. Emit TransferCompleted event to a notification service.
```

If you emit the event before commit and the transaction rolls back, downstream receives a false notification. If you emit after commit and the process crashes right before sending, downstream may **never receive the event**.

**Transactional outbox** bridges that gap:

```text
BEGIN
  UPDATE account A
  UPDATE account B
  INSERT transfer_ledger
  INSERT outbox_event(status = 'PENDING')
COMMIT

Independent worker:
  reads committed outbox rows
  publishes event
  marks sent with retry/idempotency handling
```

Key points:

- The ledger and outbox row are written **in the same database transaction**.
- If ROLLBACK occurs, account changes, ledger, and pending event are all canceled.
- If COMMIT succeeds, the pending event is persisted and the worker can still send it after an application restart.
- The worker may publish duplicates on retry, so consumers need **idempotency/deduplication**.

Outbox does not magically create end-to-end exactly-once delivery or replace full distributed-systems design. Yet it bridges the common gap between **DB COMMIT** and **message publishing**.

## 24. Transactions and Operations Across Multiple Databases

If A lives in database X and B lives in database Y, a `BEGIN` on connection X **does not automatically manage** changes in Y.

Some environments support distributed transactions / two-phase commit with specific mechanisms and limits, yet they introduce coordination infrastructure and complex failure handling. In microservice architectures, many flows choose sagas/compensating actions or alternative design models.

### 24.1. Do Not Assume Transactions "Propagate" Over HTTP

```text
BEGIN at Service A
  UPDATE database A
  POST /pay at Service B
COMMIT at A
```

If the POST succeeds and A's COMMIT fails, the operation at B **does not automatically roll back**. If B has its own transaction, it has its own COMMIT/ROLLBACK scope. You need idempotency, intermediate states, retries, or business compensation.

### 24.2. Keep DB Transactions Short When Calling Other Systems

Do not hold account row locks open for seconds while calling a third-party service when you can design a multi-phase workflow. Doing so increases lock waits, deadlocks, and timeout risks. When a business process needs multi-step atomicity, define proper **consistency boundaries** rather than arbitrarily stretching a single DB transaction.

## 25. Syntax Differences for BEGIN/START TRANSACTION Across DBMSs

| DBMS | Explicit Transaction Start | Confirm/Cancel End | Key Notes |
| --- | --- | --- | --- |
| **PostgreSQL** | `BEGIN` or `START TRANSACTION` | `COMMIT` / `ROLLBACK` | Many DDLs transactional; statement errors often mark transaction aborted |
| **MySQL/InnoDB** | `START TRANSACTION` or `BEGIN` in SQL statement context | `COMMIT` / `ROLLBACK` | `autocommit`, implicit commit on many DDLs; table engine must support transactions |
| **SQL Server** | `BEGIN TRANSACTION` / `BEGIN TRAN` | `COMMIT TRANSACTION` / `ROLLBACK TRANSACTION` | `BEGIN ... END` is a T-SQL block, **does not start a transaction** |
| **SQLite** | `BEGIN [DEFERRED/IMMEDIATE/EXCLUSIVE] TRANSACTION` | `COMMIT` / `ROLLBACK` | Single writer at a time per locking model; API/driver has specific autocommit behavior |
| **Oracle Database** | Transactions usually start implicitly on DML; `SET TRANSACTION` configures options | `COMMIT` / `ROLLBACK` | PL/SQL `BEGIN ... END` **is not BEGIN TRANSACTION** |

For other systems (MariaDB, Firebird, DuckDB, data warehouses), check version-specific documentation. Some analytical warehouses impose specific limits on multi-statement transactions or load/DDL operations.

### 25.1. PostgreSQL

```sql
BEGIN;
UPDATE ...;
COMMIT;
```

and:

```sql
START TRANSACTION;
UPDATE ...;
ROLLBACK;
```

are two common explicit patterns.

### 25.2. MySQL/InnoDB

```sql
START TRANSACTION;
UPDATE accounts SET ...;
UPDATE accounts SET ...;
COMMIT;
```

Or use `BEGIN` in an appropriate SQL statement context. In MySQL, `BEGIN ... END` inside stored programs defines a **compound statement**, not necessarily starting a transaction; inside stored programs use `START TRANSACTION` to be unambiguous.

`ROLLBACK` applies to storage engines that support transactions, typically **InnoDB**. If a table uses a non-transactional engine, do not assume its data will roll back as expected.

### 25.3. SQL Server

```sql
BEGIN TRANSACTION;

UPDATE dbo.accounts SET ...;
UPDATE dbo.accounts SET ...;

COMMIT TRANSACTION;
```

A T-SQL exception-handling pattern:

```sql
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    -- Validation/UPDATE/INSERT here.
    -- If business condition fails, THROW appropriately.

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
```

`XACT_STATE()` indicates whether an active transaction exists and whether it is committable under SQL Server semantics. `XACT_ABORT ON` affects how certain errors abort transactions; understand its interaction with TRY/CATCH and error types rather than assuming every SQL statement becomes automatically safe.

In T-SQL:

```sql
BEGIN
    SELECT 1;
END
```

is merely a **statement block**, not equivalent to `BEGIN TRANSACTION;`. This is a very frequent point of confusion when porting SQL from PostgreSQL to SQL Server.

### 25.4. SQLite

```sql
BEGIN IMMEDIATE TRANSACTION;

UPDATE accounts SET ...;

COMMIT;
```

Common start modes:

- `BEGIN DEFERRED`: default; does not necessarily acquire a write lock immediately.
- `BEGIN IMMEDIATE`: begins a transaction and attempts to reserve write access per SQLite locking; may receive `SQLITE_BUSY` if unavailable.
- `BEGIN EXCLUSIVE`: stronger lock mode in certain journal modes; interacts differently with WAL.

SQLite supports transactions and rollbacks, but its writer concurrency and lock model differ from client–server systems like PostgreSQL. Handle busy timeouts/retries per SQLite semantics rather than copying PostgreSQL's `SELECT ... FOR UPDATE` row locking.

### 25.5. Oracle Database

A typical Oracle DML sequence:

```sql
UPDATE accounts SET ...;
UPDATE accounts SET ...;
COMMIT;
```

Transactions start implicitly upon an eligible statement, without needing PostgreSQL-style `BEGIN TRANSACTION`. When configuration is needed:

```sql
SET TRANSACTION READ ONLY;
```

must follow Oracle's placement rules and session context. In PL/SQL:

```sql
BEGIN
    UPDATE accounts SET ...;
    COMMIT;
END;
```

`BEGIN ... END` marks a **PL/SQL block**, while `COMMIT` is the transaction command inside it. Do not confuse the two roles. Oracle also performs implicit COMMITs on DDL as noted, requiring extra care when mixing migrations with DML.

## 26. Nested Transactions: Not Two Independent COMMIT Layers

A developer might expect:

```text
BEGIN transaction A
    BEGIN transaction B
    COMMIT B
ROLLBACK A
```

to keep B's changes because B executed COMMIT. In many common relational databases, **truly independent nested transactions in that sense are not available** on a single connection:

- PostgreSQL does not support `BEGIN` opening an independent nested top-level transaction; use **SAVEPOINT** for partial rollback.
- SQL Server tracks `@@TRANCOUNT`, yet an inner COMMIT does not necessarily make changes durable while the outer transaction remains open; rolling back the outer transaction can discard everything.
- Some frameworks provide "nested" via SAVEPOINT or by opening a **separate** connection/transaction, and the two mechanisms have very different semantics.

### 26.1. RELEASE SAVEPOINT Is Not COMMIT

```sql
BEGIN;
SAVEPOINT inner_step;
UPDATE ...;
RELEASE SAVEPOINT inner_step;
ROLLBACK;
```

All uncommitted changes in the outer transaction are still rolled back even though the savepoint was released. When designing application abstractions, never describe RELEASE as "committing an independent child transaction."

### 26.2. Independent Transactions on Another Connection

If a service intentionally writes an audit record on a second connection and commits first, the audit record can persist even if the business transaction on the first connection rolls back. That can be a deliberate design choice, though it is **no longer part of the same atomic unit**. Decide explicitly which audit records must commit with the business action and which should persist independently to record failures too.

## 27. Controlling Transaction Errors in the Application

A practical flow should distinguish at least three outcome categories:

1. **Business success:** all statements and validations pass → COMMIT.
2. **Business rejection:** insufficient funds, missing account, wrong tenant, duplicate request → ROLLBACK or return existing state per design.
3. **Technical failure:** deadlock, timeout, connection drop, constraint violation → ROLLBACK when possible, log error codes, consider safe retry.

Pseudocode example:

```text
begin transaction

try:
    assert source_account and destination_account belong to tenant
    assert actor authorized
    assert amount > 0 and currency matches
    debit source with balance guard
    if affected_rows != 1:
        raise InsufficientFundsOrMissingSource
    credit destination
    if affected_rows != 1:
        raise MissingDestination
    insert ledger with unique transfer_ref
    commit
    return success
catch business_rejection:
    rollback
    return controlled error
catch transient_db_error:
    rollback if possible
    retry safely with same transfer_ref
catch unexpected_error:
    rollback if possible
    report/log and investigate
```

**Never commit inside a `finally` block.** `finally` executes even when an exception occurs; use it to clean up connection/state, not to automatically confirm changes after a business condition fails.

### 27.1. COMMIT Errors Must Also Be Handled

COMMIT does not always succeed. Unique/deferred constraints, serialization conflicts, I/O, and connectivity failures can cause COMMIT to fail or leave an uncertain outcome. The application must return success to the client only after obtaining an **appropriately confirmed commit result**, or use idempotent status lookup when uncertain.

## 28. Isolation and Locking in a Seat-Booking Scenario

Suppose a theater has one unsold seat. Two users buy it almost simultaneously:

```text
Session A: SELECT seat WHERE status = 'AVAILABLE'
Session B: SELECT seat WHERE status = 'AVAILABLE'
```

If both see AVAILABLE and each executes `INSERT booking` without locks or constraints, the system can double-sell the seat.

A possible design:

```sql
BEGIN;

UPDATE seats
SET status = 'SOLD'
WHERE seat_id = :seat_id
  AND status = 'AVAILABLE';

-- Only if affected_rows = 1:
INSERT INTO bookings (...);

COMMIT;
```

And/or a unique constraint on `(show_id, seat_id)` for active bookings according to the domain model. If the UPDATE affects 0 rows, roll back and report the seat is no longer available. **BEGIN alone is not enough to prevent double-booking**, because the problem also depends on conditional updates and constraints.

### 28.1. Avoid Relying Only on a Status Flag for Historical Data

When bookings can be canceled or seats changed, a table-wide UNIQUE constraint may be too strict. You may need a partial/filtered unique index for active statuses or a reservation model with versions and expirations. That is a business-constraint problem working alongside transactions, not just BEGIN/COMMIT.

## 29. Read Transactions in Dashboards and Reports

A dashboard might execute:

```text
SELECT COUNT(*) FROM orders;
SELECT SUM(amount) FROM orders WHERE status='PAID';
```

If another transaction adds an order and commits between the two SELECTs, the count and total amount can reflect **two different points in time** under an isolation level where each statement gets a fresh snapshot.

If a report needs a **consistent snapshot** across multiple reads, you can use a read-only transaction with an appropriate isolation level, e.g. in PostgreSQL:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT COUNT(*) FROM demo_tx_accounts WHERE tenant_id = 10;
SELECT SUM(balance) FROM demo_tx_accounts WHERE tenant_id = 10;

COMMIT;
```

In PostgreSQL, REPEATABLE READ provides a stable snapshot across read queries per engine rules. **Do not keep snapshot transactions open needlessly long**: an hour-long export report can impede MVCC cleanup of old row versions.

### 29.1. Read-Only Does Not Mean No Isolation Needed

Two SELECTs reading changing data may still require the same snapshot to reconcile. On the other hand, a single SELECT under READ COMMITTED is often enough for near-real-time dashboards. Choose based on consistency needs rather than defaulting every web page to SERIALIZABLE.

## 30. Serious Mistakes to Avoid

| Mistake | Consequence | Proper Practice |
| --- | --- | --- |
| Assuming two UPDATEs in one request share a transaction | If autocommit is on, each may commit separately | BEGIN/driver transaction on the same connection |
| Committing when source UPDATE affects 0 rows | Credits target without debiting source | Check affected rows and roll back if insufficient |
| Forgetting WHERE in UPDATE/DELETE | Modifies/deletes whole table if unconstrained | Key + tenant + condition, check row count |
| Assuming `BEGIN` guarantees business validity | COMMIT can still confirm wrong amounts/targets | Proper constraints and validation |
| Assuming ROLLBACK undoes an earlier COMMIT | Impossible | Compensating transactions or proper restore |
| Assuming ROLLBACK recalls sent emails | Side effects outside DB are not in the transaction | Outbox/idempotency |
| Running multiple connections and committing one | Transactions are not shared across connections | Share connection or use distributed coordination |
| Continuing after an SQL error in PostgreSQL | Transaction may already be aborted | ROLLBACK or ROLLBACK TO SAVEPOINT |
| Treating `RELEASE SAVEPOINT` as child COMMIT | Outer transaction can still roll everything back | Treat savepoints only as intermediate markers |
| Assuming SERIALIZABLE never needs retries | Serialization failures can still happen | Bounded retries of the whole transaction |
| SELECT then UPDATE without concurrency protection | Races and lost updates | Conditional UPDATE, locks, versions, unique keys |
| Thinking all deadlocks come from missing indexes | Many causes create wait cycles | Lock ordering, short transactions, lock analysis |
| Retrying every database error | Business/constraint errors persist | Classify error codes |
| Assuming missing COMMIT ACK means rollback | COMMIT may have succeeded before network drop | Idempotency keys and reconciliation |
| Treating SQL Server `BEGIN` like `BEGIN TRAN` | `BEGIN ... END` is just a T-SQL block | Use `BEGIN TRANSACTION` |
| Thinking PL/SQL `BEGIN` opens a transaction like PostgreSQL | `BEGIN ... END` marks a procedural block | DML opens implicit transaction; COMMIT/ROLLBACK |
| Assuming all DDLs roll back | MySQL/Oracle have implicit commits; exceptions exist | Check DBMS/version and command type |
| Assuming MySQL ROLLBACK covers all storage engines | Non-transactional tables may not roll back | Use transactional engines like InnoDB |
| Holding locks while waiting on HTTP responses | Blocks requests, increases timeouts/deadlocks | Short transactions, multi-phase workflows |
| Expecting sequential IDs with no gaps on rollback | Sequences/identities can leave gaps | Never use ID gaps as commit proof |
| Assuming DB COMMIT means downstream is updated | Caches/queues/search are outside the transaction | Outbox and synchronization mechanisms |
| Closing connections without transaction cleanup | Can leak state/locks depending on driver/pool | `finally` cleanup, proper rollback |

## 31. Hands-On Exercises

The first exercises use `demo_tx_accounts` and `demo_tx_transfers` from Section 4. If an exercise ends with `COMMIT`, changes remain in the session and affect later exercises; when merely testing logic, use `ROLLBACK` or create a new session/demo tables.

### Exercise 1 — Transfer ROLLBACK

Write:

```text
BEGIN
  A(101) -= 100
  B(102) += 100
  SELECT balances inside transaction
ROLLBACK
SELECT balances after rollback
```

Why do the balances in tenant 10 return to 1000, 500, and 200 after ROLLBACK?

### Exercise 2 — COMMIT Two UPDATEs

Starting from baseline data, transfer 150 from 101 to 102 with BEGIN/COMMIT. Expected balances are 850, 650, 200. What is tenant 10's total? If you want a transfer log, where must the INSERT into the transfers table live to be atomic with them?

### Exercise 3 — UPDATE Affecting Zero Rows

Deduct 5000 from account 101 with condition `balance >= 5000`. Does SQL raise an error? How many rows are updated? If the program still adds 5000 to account 102 and COMMITs, which invariant is violated?

### Exercise 4 — Why Filter by Tenant?

In the sample data, `account_id` 101 exists in both tenant 10 and tenant 20. What happens if an UPDATE only specifies `WHERE account_id=101`? Does the transaction automatically detect the authorization bug?

### Exercise 5 — SAVEPOINT

Inside a transaction, deduct 10 from 101, set a SAVEPOINT, mistakenly add 20 to 102, ROLLBACK TO SAVEPOINT, then add the correct 10. End with ROLLBACK to keep demo data unchanged. Explain the difference between ROLLBACK TO and a full ROLLBACK.

### Exercise 6 — Constraint Error

In a PostgreSQL transaction, try updating `balance` to `-1` to trigger a CHECK error. How does a subsequent SELECT behave inside the failed transaction? Why is ROLLBACK—or placing a savepoint **before** the potentially failing statement—needed?

### Exercise 7 — Autocommit

Write two UPDATE statements on two accounts **without BEGIN** in a client with autocommit enabled. If the second statement fails, could the first statement already be committed? Contrast this with putting both statements inside an explicit transaction.

### Exercise 8 — SQL Server and PostgreSQL

Write the T-SQL equivalent of:

```sql
BEGIN;
UPDATE ...;
COMMIT;
```

Why does bare `BEGIN ... END` not open a transaction in SQL Server? State the role of `XACT_STATE()` in exception handling.

### Exercise 9 — MySQL and DDL

A MySQL/InnoDB script:

```sql
START TRANSACTION;
UPDATE orders SET ...;
ALTER TABLE orders ADD COLUMN note TEXT;
ROLLBACK;
```

Can you guarantee both ALTER TABLE and the preceding UPDATE are rolled back? Why must you understand MySQL DDL implicit commits?

### Exercise 10 — Oracle PL/SQL

Distinguish PL/SQL `BEGIN ... END` from PostgreSQL `BEGIN TRANSACTION`. If you execute two UPDATEs in Oracle and then ROLLBACK before COMMIT, what is the expected outcome for transactional DML?

### Exercise 11 — Isolation and Two Sessions

Describe a PostgreSQL READ COMMITTED scenario where Session A SELECTs balance, Session B UPDATEs + COMMITs, and A SELECTs again seeing the new value. What anomaly is that? How does REPEATABLE READ change the read behavior?

### Exercise 12 — SELECT FOR UPDATE

In Session A, run BEGIN, SELECT account 101 FOR UPDATE, and do not COMMIT yet. Session B tries to UPDATE the same row; what can happen? Why should you avoid holding a transaction open when a user navigates away from a web page?

### Exercise 13 — Deadlock

Two transactions lock two accounts in opposite order. Diagram the wait cycle and explain how the DBMS resolves it. Propose a consistent lock order and a bounded retry strategy.

### Exercise 14 — Serialization Failure

In PostgreSQL, a SERIALIZABLE transaction fails with SQLSTATE 40001. Should you retry only the last statement or **the entire transaction**? What condition is needed so retries do not create duplicate payments?

### Exercise 15 — Commit Outcome Unknown

A client sends COMMIT and the network drops before receiving OK. Can it safely conclude "the transfer didn't happen"? Design `transfer_ref` and a status-lookup step to decide the next action.

### Exercise 16 — Outbox

A transaction updates an order and must send a confirmation email. Why are sending the email **before COMMIT** and **after COMMIT without a reliable mechanism** both risky? Describe an outbox saving the event inside the same transaction.

### Exercise 17 — Two Databases

One UPDATE writes to database X, another writes to database Y. Can `BEGIN` on connection X roll back Y as well? Name patterns that can be used: distributed transactions if supported, sagas, or compensating actions.

### Exercise 18 — DELETE Inside a Transaction

Create a separate demo table and run `BEGIN; DELETE FROM ... WHERE ... RETURNING ...; ROLLBACK;`. Verify the rows return. If you had already run COMMIT, would a subsequent ROLLBACK restore them?

### Exercise 19 — READ ONLY Report

A dashboard needs two SELECTs to see the same snapshot despite continuous data changes. In PostgreSQL, write a `REPEATABLE READ READ ONLY` transaction. Why should you avoid keeping this transaction open for hours?

### Exercise 20 — Reconciling Invariants

For an internal transfer in tenant 10, the initial total is 1700. If A is debited 150 yet B is credited only 140 and the transaction COMMITs successfully, did the transaction guarantee business consistency? Propose checks for ledger amounts, debit/credit row counts, and invariants.

### Exercise 21 — JDBC

Write Java/JDBC pseudocode using `setAutoCommit(false)`, `PreparedStatement`, `commit`, `rollback`, `finally`/close, and affected row checks. What bugs occur if one statement runs on a different connection or if rollback is forgotten on exception?

### Exercise 22 — Nested Transactions

Inside an outer transaction, create a SAVEPOINT, UPDATE, RELEASE SAVEPOINT, then ROLLBACK the outer transaction. Are changes after RELEASE retained? Explain why savepoints are not equivalent to an independent COMMIT.

### Exercise 23 — Complete Design Exercise

Sketch a money-transfer API including:

1. Idempotent request key.
2. Tenant access and source/destination account checks.
3. Amount/currency and balance checks.
4. Short transaction with locks or conditional UPDATEs.
5. Debit/credit/ledger/outbox in the same transaction.
6. Affected row count verification.
7. COMMIT, ROLLBACK, deadlock/serialization handling, and retries.
8. Handling uncertain COMMIT outcomes on connection loss.

Explain which boundaries are guaranteed by the **database** and which still must be solved by the **application/distributed system**.

## 32. Mental Model When Writing Transactions

```text
                   BUSINESS REQUEST
                           |
                           v
             Verify auth + tenant scope
                           |
                           v
                   BEGIN TRANSACTION
                           |
                           v
              Read / lock needed data
                           |
                           v
                UPDATE/INSERT/DELETE
                           |
                           v
             Check row counts + constraints
                           |
                  +--------+--------+
                  |                 |
                Valid          Error / missing
                  |                 |
                  v                 v
          Write ledger/outbox    ROLLBACK
                  |
                  v
                COMMIT
                  |
          +-------+--------+
          |                |
      Confirmed       Unknown outcome
          |                |
          v                v
    Return success   Query idempotency key,
      to request     reconcile then decide
```

### 32.1. Questions to Ask Before COMMIT

1. **Were the exact right rows updated?** Did each UPDATE affect the expected row count?
2. **Is the data state valid?** Are constraints, permissions, tenant, amounts, statuses, and invariants all satisfied?
3. **Are all mandatory steps in one transaction?** Same connection, same commit scope?
4. **Did any external side effect already occur?** If so, is compensation or idempotency handled?
5. **Could duplicate requests or concurrent modifications occur?** Are appropriate locks/unique keys/versions/retries in place?
6. **If COMMIT fails or the client disconnects, is there a way to determine the true outcome?**

If any mandatory condition is unmet, the right action is normally **ROLLBACK** and returning an appropriate result, rather than committing "the part that managed to run."

## 33. Summary

`BEGIN` or `START TRANSACTION` opens an explicit transaction scope in supporting DBMSs; `COMMIT` confirms changes; `ROLLBACK` cancels uncommitted changes. **Same connection, clear transaction boundaries, step-by-step result verification, and proper error handling** are the foundation for multiple SQL statements to form a reliable business unit.

`SAVEPOINT` provides partial rollback inside a transaction, not an independent COMMIT. Isolation levels, row locks, constraints, and optimistic concurrency address distinct concurrency concerns; no single `BEGIN` keyword automatically prevents all race conditions, deadlocks, or business bugs. When the database returns a serialization or deadlock failure, the application must typically roll back and retry **the entire transaction** in a bounded, idempotent manner.

Finally, **transaction syntax and scope depend on the DBMS**: PostgreSQL uses `BEGIN`/`START TRANSACTION`, SQL Server uses `BEGIN TRANSACTION`, MySQL uses `START TRANSACTION` and implicitly commits many DDLs, SQLite has distinct BEGIN modes, and Oracle typically starts transactions implicitly on DML. Solid SQL design requires understanding exactly when COMMIT happens, what ROLLBACK can actually undo, which connection owns a transaction, and how to safeguard operations occurring **outside the database**.
