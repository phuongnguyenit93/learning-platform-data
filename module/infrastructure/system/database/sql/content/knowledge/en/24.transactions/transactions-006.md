# DDL, TRUNCATE, and Implicit Commit Differences in SQL Transactions

A developer may feel confident with the familiar rule: **`BEGIN` opens a transaction, `COMMIT` saves changes, `ROLLBACK` discards changes**. This holds true for many `INSERT`, `UPDATE`, and `DELETE` operations on transaction-capable tables. Yet as soon as **DDL** statements such as `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, or **`TRUNCATE`** enter the picture, the outcome can be completely different depending on the DBMS.

For instance, consider this snippet:

```sql
BEGIN;
INSERT INTO audit_log (message) VALUES ('Preparing cleanup');
TRUNCATE TABLE staging_data;
ROLLBACK;
```

The author might expect `ROLLBACK` to undo both the new log row and the emptying of `staging_data`. However:

- **PostgreSQL:** `TRUNCATE` inside a transaction can be rolled back along with ordinary data changes in that transaction.
- **SQL Server Database Engine:** `TRUNCATE TABLE` can also roll back inside an explicit transaction, subject to table-level restrictions.
- **MySQL/MariaDB:** `TRUNCATE TABLE` is a DDL operation that triggers an **implicit commit**, ending the open transaction; a subsequent `ROLLBACK` will not restore the truncated table.
- **Oracle Database:** `TRUNCATE TABLE` performs an implicit commit before and after the successful DDL operation; `ROLLBACK` cannot recover the truncated rows.
- **SQLite:** lacks a `TRUNCATE TABLE` statement in standard SQL syntax; `DELETE FROM table` is used instead, which can roll back inside an explicit transaction.

Therefore, the real question is not "how much faster is `TRUNCATE` than `DELETE`?", but **which operations truly belong to which transaction, when a transaction is implicitly committed, and whether schema or data changes can actually be rolled back**.

This lesson belongs to the **SQL Transactions** chapter of the **Database SQL** module, focusing on four concepts: DDL, `TRUNCATE`, implicit commit, and cross-DBMS differences. Examples are separated by dialect and designed for a **test database**; never run `DROP` or `TRUNCATE` on data you need to keep.

## 1. Distinguishing DDL, DML, and Transaction Control Statements

SQL statements are commonly grouped for learning:

| Group | Examples | Role |
|---|---|---|
| **DDL** (*Data Definition Language*) | `CREATE`, `ALTER`, `DROP`, `RENAME` | Create, modify, or drop database structures/objects |
| **DML** (*Data Manipulation Language*) | `INSERT`, `UPDATE`, `DELETE` | Insert, update, or delete row data |
| **TCL** (*Transaction Control Language*) | `BEGIN`/`START TRANSACTION`, `COMMIT`, `ROLLBACK`, `SAVEPOINT` | Establish or control transaction boundaries |
| **DQL** (common teaching category) | `SELECT` | Read data |
| **DCL** (*Data Control Language*) | `GRANT`, `REVOKE` | Access privileges, with engine-specific transaction behavior |

These labels help organize knowledge, yet **they are not transactional contracts**. In particular, `TRUNCATE` is generally classified as a **DDL or DDL-like** operation, even though its purpose is emptying row data.

You cannot assume:

- "DDL can never be rolled back" — false for many DDL commands in PostgreSQL and SQL Server.
- "Having `BEGIN` means everything inside rolls back" — false in MySQL/Oracle when encountering implicitly committing DDL.
- "`TRUNCATE` touches data so it has `DELETE` transaction semantics" — false on many engines.
- "`TRUNCATE` is DDL so every engine implicitly commits it" — also false, because PostgreSQL and SQL Server support rolling it back.

**You must check the exact DBMS, version, and command type**, not just the DDL/DML label.

## 2. Explicit Transactions, Autocommit, and Implicit Commit

Three terms are easily mixed up:

### 2.1. Explicit Transaction

The author explicitly opens and closes the transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 1;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 2;

COMMIT;
```

This is an illustrative example; real transfers require balance guards, locking, row-count checks, duplicate protection, and appropriate isolation levels.

If the DBMS supports transactions on these tables, `ROLLBACK` before `COMMIT` discards both updates.

### 2.2. Autocommit

In **autocommit** mode, each successful statement normally executes in its own transaction and commits when the statement finishes. Example:

```sql
INSERT INTO logs (message) VALUES ('A');
INSERT INTO logs (message) VALUES ('B');
```

If both commands are sent in autocommit mode, the first commits before the second even runs. Thus a `ROLLBACK` sent afterward cannot undo the already-completed transaction.

**Autocommit is a connection/driver/session transaction policy**, not a commit caused specifically by a DDL keyword itself.

### 2.3. Implicit Commit Caused by a Statement

**Implicit commit** in this lesson refers to when the DBMS **automatically ends an open transaction**, as if `COMMIT` were issued, upon executing a specific kind of statement.

MySQL/Oracle conceptual model:

```text
START TRANSACTION
    |
    +-- INSERT A           (uncommitted)
    |
    +-- UPDATE B           (uncommitted)
    |
    +-- DDL / TRUNCATE
          |
          +-- IMPLICIT COMMIT of changes A, B
          |
          +-- Execute DDL via its own mechanism
          |
          +-- DDL completes/commits per engine rules
    |
    +-- ROLLBACK           (cannot undo committed A, B)
```

The danger is not only that `TRUNCATE` **cannot roll back**, but also that **DML changes before `TRUNCATE` can be committed unintentionally**.

### 2.4. How Do Autocommit and Implicit Commit Differ?

| Scenario | Cause of Commit | Meaning |
|---|---|---|
| Standalone `INSERT` when autocommit is on | Connection mode treats each statement as one transaction | No long-lived transaction held |
| `COMMIT` | Author explicitly requests commit | Saves current transaction |
| `ALTER TABLE` in MySQL inside an open transaction | DDL command forces implicit commit | Prior DMLs may be saved even without calling COMMIT |
| `TRUNCATE TABLE` in Oracle | DDL performs implicit commit | Truncate cannot be undone via ROLLBACK |
| `TRUNCATE` in PostgreSQL inside `BEGIN` | Does not end the transaction by command type | Related changes can roll back |
| `TRUNCATE TABLE` in SQL Server inside `BEGIN TRAN` | Participates in explicit transaction | Can roll back |

Once a transaction has **committed**, you cannot "roll back in time" with another command. Post-commit recovery requires backups/PITR, historical audit trails, or compensating actions with their own limits.

## 3. Transactional DDL vs. Atomic DDL

A common confusion is reading **atomic DDL** in docs and assuming DDL joins an application transaction and rolls back like `UPDATE`.

These are two distinct concepts:

**Transactional DDL:** schema changes can participate in a user-controlled transaction; if the transaction rolls back, the schema change itself is undone. PostgreSQL supports many forms of transactional DDL. SQL Server Database Engine also supports transactions for many DDL operations, with exceptions.

**Atomic DDL:** a single DDL operation is engineered to **succeed completely or leave no half-applied metadata/storage state**, even if the server crashes mid-operation, within the scope supported by the engine. That **does not mean** users can bundle DDL with multiple DMLs in a transaction and `ROLLBACK` all of them.

| Scenario | Transactional DDL | Atomic DDL |
|---|---|---|
| User runs `BEGIN` → `ALTER TABLE` → `ROLLBACK` | Can restore schema to prior state if supported | Does not guarantee user-initiated rollback |
| Server crashes mid-`ALTER TABLE` | Requires appropriate crash recovery | Aims not to leave half-published changes |
| Is pre-DDL DML implicitly committed? | Not an inherent requirement | Can still be implicitly committed |
| MySQL 8.x/InnoDB | Many DDLs trigger implicit commit | Supports atomic DDL for eligible operations |
| MariaDB 10.6+ | Many DDLs still trigger implicit commit | Improved atomic/crash-safe DDL depending on version |

**Key takeaway:** *"Atomic DDL is not synonymous with transactional DDL."* Never cite **crash-safe** guarantees as proof that `ROLLBACK` will undo `CREATE`, `ALTER`, or `TRUNCATE` in MySQL/MariaDB.

## 4. Which DDLs Typically Need Checking?

Structural change examples:

```sql
CREATE TABLE demo_items (
    item_id INTEGER PRIMARY KEY,
    item_name VARCHAR(100)
);

ALTER TABLE demo_items
ADD COLUMN category VARCHAR(50);

CREATE INDEX idx_demo_items_name
ON demo_items (item_name);

DROP TABLE demo_items;
```

These operations affect metadata, indexes, locks, data storage, or concurrent session access.

Categories requiring attention:

- `CREATE TABLE`, `DROP TABLE`.
- `ALTER TABLE`: adding/dropping columns, changing types, altering constraints.
- `CREATE INDEX`, `DROP INDEX`.
- `RENAME TABLE` or object renames.
- `TRUNCATE TABLE`.
- `CREATE VIEW`, `DROP VIEW`, and certain privilege/schema changes.

Not **every** DDL in a given DBMS shares identical rules. For example, PostgreSQL rolls back many common DDLs, yet **`CREATE DATABASE`**, `VACUUM`, and `CREATE INDEX CONCURRENTLY` cannot run inside a transaction block per their rules. SQL Server likewise disallows certain database-level or maintenance commands inside user transactions.

**Never generalize from one `CREATE TABLE` working inside a transaction to a rule for all DDL commands.**

## 5. TRUNCATE, DELETE, and DROP: Similarities and Differences

These three statements may all look like "deleting":

```sql
DELETE FROM demo_items;

TRUNCATE TABLE demo_items;

DROP TABLE demo_items;
```

Yet they differ in scope and behavior.

| Criterion | `DELETE FROM t` | `TRUNCATE TABLE t` | `DROP TABLE t` |
|---|---|---|---|
| Target | Delete rows matching condition | Empty entire specified table/object | Remove table definition and data |
| Supports `WHERE` | Yes | No | No |
| Keeps table for further `INSERT` | Yes | Yes | No |
| Fires DELETE row triggers | Yes, per DBMS/schema | Usually no | Not in the row-by-row DELETE sense |
| Processing mechanism | Row-level deletion | Usually deallocates/resets storage without scanning rows | Destroys object |
| Returned row count | Typically actual deleted rows | May not reflect old row count | Not a deleted-row count |
| Reset identity/auto-increment | Usually does not auto-reset | Depends on DBMS/options; many reset | Object itself is removed |
| Rollback | Usually yes on transactional tables | **Varies widely by DBMS** | **Varies widely by DBMS** |
| FK impact | Row-by-row checks/cascades | Many restrictions on referenced tables | Dependency constraints/rules |

`DELETE FROM t` without `WHERE` also deletes every row, yet **does not turn into `TRUNCATE`** regarding triggers, identity, logging, or transactions. Some DBMSs apply internal physical optimizations, while SQL semantics remain `DELETE`.

`TRUNCATE` does not support "delete rows before date X." If you must filter by time, status, or tenant, use `DELETE ... WHERE ...` or an appropriate partition policy—never write:

```sql
-- INVALID: standard TRUNCATE has no WHERE clause.
TRUNCATE TABLE demo_items WHERE created_at < '2026-01-01';
```

## 6. PostgreSQL: DDL and TRUNCATE Can Roll Back

PostgreSQL stands out because many standard DDLs **participate in user-opened transactions**. Specifically, PostgreSQL documentation confirms `TRUNCATE` is **transaction-safe with respect to the data in the tables**.

### 6.1. Create Test Data Before the Transaction

```sql
-- PostgreSQL: run in a test session, assuming default autocommit.
CREATE TEMP TABLE demo_pg_items (
    item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    item_name TEXT NOT NULL
);

INSERT INTO demo_pg_items (item_name)
VALUES ('A'), ('B'), ('C');

SELECT COUNT(*) AS before_count
FROM demo_pg_items;
-- 3
```

Using a `TEMP` table avoids affecting real data. These three rows exist before the rollback test.

### 6.2. ROLLBACK Restores Both Data and TRUNCATE

```sql
BEGIN;

INSERT INTO demo_pg_items (item_name)
VALUES ('D');

SELECT COUNT(*) AS count_before_truncate
FROM demo_pg_items;
-- 4

TRUNCATE TABLE demo_pg_items;

SELECT COUNT(*) AS count_after_truncate
FROM demo_pg_items;
-- 0 inside the current transaction

ROLLBACK;

SELECT item_id, item_name
FROM demo_pg_items
ORDER BY item_id;
-- A, B, C are back. D is gone.
```

How to read this:

1. Outside the test transaction, the table has **3 rows**.
2. Inside the transaction, inserting `D` temporarily makes **4 rows**.
3. `TRUNCATE` empties the table in the transaction, showing **0 rows** in the current session.
4. `ROLLBACK` cancels both adding `D` and `TRUNCATE`.
5. The table has its original three rows again.

Hence the claim "`TRUNCATE` can never be rolled back" is **false for PostgreSQL**.

### 6.3. Common DDL Can Also Roll Back

Another example on the same `demo_pg_items` table:

```sql
BEGIN;

ALTER TABLE demo_pg_items
ADD COLUMN category TEXT DEFAULT 'general';

UPDATE demo_pg_items
SET category = 'test';

ROLLBACK;

-- After rollback:
-- 1) Rows A, B, C still exist.
-- 2) The newly added category column is gone from the schema.
SELECT item_id, item_name
FROM demo_pg_items
ORDER BY item_id;
```

In PostgreSQL, the supported DDL in this example ran inside the transaction, so rollback cancels both **ALTER** and **UPDATE**.

Do not query `SELECT category` after rollback expecting the column to still exist; PostgreSQL reports the column does not exist, which is the expected outcome of schema rollback.

### 6.4. Not Every PostgreSQL DDL Runs Inside BEGIN

Some commands are disallowed inside a transaction block, such as:

```sql
-- PostgreSQL: CANNOT run inside a BEGIN ... COMMIT block.
CREATE DATABASE demo_new_database;
```

Other examples to watch include `CREATE INDEX CONCURRENTLY`, `VACUUM`, and `ALTER SYSTEM`. Each has specific reasons. The accurate statement is **"many PostgreSQL DDLs are transactional, not all PostgreSQL DDLs."**

### 6.5. TRUNCATE Does Not Reset Identity by Default in PostgreSQL

PostgreSQL provides options:

```sql
TRUNCATE TABLE demo_pg_items CONTINUE IDENTITY;
```

and:

```sql
TRUNCATE TABLE demo_pg_items RESTART IDENTITY;
```

- `CONTINUE IDENTITY` is the **default**: does not reset sequences attached to table columns.
- `RESTART IDENTITY` restarts sequences **owned by columns of the truncated table**.
- In modern PostgreSQL, sequence restarts triggered by `TRUNCATE ... RESTART IDENTITY` **can also roll back** with the transaction.

Example:

```sql
BEGIN;

TRUNCATE TABLE demo_pg_items RESTART IDENTITY;

INSERT INTO demo_pg_items (item_name)
VALUES ('Temp after restart');

-- Inside the transaction, the sequence may have restarted from the beginning.
ROLLBACK;

-- Table has A, B, C again.
-- Sequence restart performed by TRUNCATE is undone.
```

**Do not equate this with all sequence operations:** ordinary `nextval()` calls do not roll back per invocation; session `currval()` also has specific post-rollback rules. Never build a rule that "every ID will remain perfectly contiguous as if nothing ever ran" from this example.

### 6.6. ON TRUNCATE Triggers Differ from ON DELETE Triggers

In PostgreSQL:

- `TRUNCATE` **does not fire `ON DELETE` triggers**.
- PostgreSQL can fire **`ON TRUNCATE` triggers** if defined.
- `DELETE FROM t` uses DELETE triggers as declared.

If your audit trail lives solely in an `AFTER DELETE` trigger, switching from `DELETE` to `TRUNCATE` can **silently bypass auditing**. Inspect all triggers, FKs, and privileges before optimizing.

### 6.7. TRUNCATE and FKs: Be Careful with CASCADE

Suppose `orders` references `customers` via FK. PostgreSQL rejects `TRUNCATE customers` if another table references it and is not truncated alongside it.

```sql
-- PostgreSQL: syntax illustration only; do not run on real data.
TRUNCATE TABLE customers RESTRICT;
```

`RESTRICT` is the default: rejects if FK-dependent tables must also be included.

```sql
-- WARNING: CASCADE can empty entire dependent tables as well.
TRUNCATE TABLE customers CASCADE;
```

`CASCADE` here does not mean "delete only orders belonging to deleted customers," because `TRUNCATE` is a **whole-table** operation. It truncates **all referencing tables** and transitive dependents. Check the full dependency graph before running in real environments.

### 6.8. Transactional Does Not Mean MVCC-Safe

PostgreSQL explicitly documents that `TRUNCATE` is **not MVCC-safe** in the same sense as ordinary `DELETE`. After a truncate commits, a concurrent transaction using an older snapshot can still see an empty table under certain conditions even if its snapshot was taken before the truncate, depending on whether that transaction had already accessed/locked the table before DDL started.

At the same time, `TRUNCATE` acquires an `ACCESS EXCLUSIVE` table lock, blocking concurrent activity on the table while running.

Therefore:

- `TRUNCATE` can **ROLLBACK** in PostgreSQL.
- Yet you cannot assume it has the **same concurrency/MVCC behavior and lock footprint** as `DELETE`.
- A long transaction holding `TRUNCATE` can block other reads and writes.

**Being rollbackable does not mean an operation is safe under live production traffic.**

## 7. MySQL: DDL Triggers Implicit Commit; TRUNCATE Does Not Roll Back

In MySQL on common transactional engines like **InnoDB**, normal DML participates in transactions. However, **many DDLs** such as `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, and `TRUNCATE TABLE` cause an implicit commit.

MySQL documentation specifies that these statements normally **commit any active open transaction before executing**, and most also commit per engine rules upon completion. Never mix DDL into a transaction containing DMLs that must stay all-or-nothing.

### 7.1. Example Showing Unintended Commit of Earlier DML

To separate the effect of `TRUNCATE` from changes in another table, use **two separate tables** in a test database:

```sql
-- MySQL/InnoDB: run outside a test transaction first.
CREATE TABLE demo_mysql_items (
    item_id INT PRIMARY KEY,
    item_name VARCHAR(50) NOT NULL
) ENGINE = InnoDB;

CREATE TABLE demo_mysql_audit (
    audit_id INT PRIMARY KEY,
    message VARCHAR(100) NOT NULL
) ENGINE = InnoDB;

INSERT INTO demo_mysql_items (item_id, item_name)
VALUES (1, 'baseline');

START TRANSACTION;

INSERT INTO demo_mysql_audit (audit_id, message)
VALUES (1, 'Uncommitted audit');

INSERT INTO demo_mysql_items (item_id, item_name)
VALUES (2, 'pending');

-- DDL: causes implicit commit and empties items table.
TRUNCATE TABLE demo_mysql_items;

-- Does not undo the DDL or DML committed before it.
ROLLBACK;

SELECT COUNT(*) AS audit_rows
FROM demo_mysql_audit;
-- 1

SELECT COUNT(*) AS item_rows
FROM demo_mysql_items;
-- 0
```

Explanation:

1. `START TRANSACTION` opens a transaction.
2. Two `INSERT`s create pending changes.
3. `TRUNCATE TABLE` triggers an **implicit commit first**, saving the audit row too.
4. `TRUNCATE` empties `items` per MySQL's DDL rules.
5. `ROLLBACK` afterward **cannot undo already-committed work**.
6. `audit` keeps one row; `items` is empty.

This example is critical because it shows **implicit commit affects earlier statements too**, not just the data-clearing statement itself.

### 7.2. ALTER TABLE Can Also Commit Preceding INSERTs

```sql
-- MySQL/InnoDB; assumes demo_mysql_audit already exists.
START TRANSACTION;

INSERT INTO demo_mysql_audit (audit_id, message)
VALUES (2, 'Before ALTER');

ALTER TABLE demo_mysql_items
ADD COLUMN note VARCHAR(100) NULL;

ROLLBACK;

-- Row audit_id=2 was still committed by ALTER.
-- Added note column is not removed by ROLLBACK either.
```

A "roll back if migration fails" plan **does not work like PostgreSQL** when MySQL executes implicitly committing DDL.

### 7.3. MySQL 8.x Atomic DDL Does Not Solve This

MySQL 8.0/8.4 with InnoDB supports **atomic DDL** for eligible statements, aiming for metadata/storage/binlog consistency on failure or crash. Yet MySQL docs clarify **atomic DDL is not user-controlled transactional DDL**.

Do not write:

```sql
START TRANSACTION;
ALTER TABLE demo_mysql_items ADD COLUMN temporary_note VARCHAR(20);
ROLLBACK;
```

and assume the schema reverts. Standard `ALTER TABLE` already implicitly committed.

### 7.4. Exception for CREATE TEMPORARY TABLE: Does Not Commit, Yet Cannot Roll Back

MySQL has an important exception:

```sql
-- MySQL: CREATE TEMPORARY TABLE does not cause an implicit commit itself.
START TRANSACTION;

INSERT INTO demo_mysql_audit (audit_id, message)
VALUES (3, 'Will roll back');

CREATE TEMPORARY TABLE demo_mysql_stage (
    id INT PRIMARY KEY
);

ROLLBACK;

-- Row audit_id=3 rolls back (assuming no other commit).
-- Temporary table demo_mysql_stage still exists in the session.
```

Two distinct properties:

- `CREATE TEMPORARY TABLE` and `DROP TEMPORARY TABLE` **do not trigger an implicit commit** in the documented MySQL cases.
- Yet creating or dropping that **temporary object** itself **is not rolled back** like ordinary DML.

This shows **"no implicit commit" does not automatically mean "transactional DDL."**

Note: **`ALTER TABLE` and `CREATE INDEX` on a temporary table** can still cause implicit commits per MySQL rules; do not extend `CREATE TEMPORARY TABLE`'s exception to all temp-table DDLs.

### 7.5. TRUNCATE on a Temporary Table Still Implicitly Commits

Do not write:

```sql
START TRANSACTION;
TRUNCATE TABLE demo_mysql_stage;
ROLLBACK;
```

expecting `TRUNCATE` to roll back just because the table is `TEMPORARY`. MySQL/MariaDB still treats `TRUNCATE TABLE` as an implicitly committing operation, **even for temporary tables** per documented rules.

### 7.6. Constraints of TRUNCATE in MySQL

Common MySQL/InnoDB characteristics:

- `TRUNCATE TABLE` empties the **entire** table with no `WHERE`.
- Normally resets the `AUTO_INCREMENT` counter.
- Does not fire row-level `DELETE` triggers like `DELETE`.
- Restricted when referenced by FKs from other tables; self-referencing FKs have specific rules.
- Never treat `TRUNCATE` as "unlogged" or "lock-free."
- Transactional handling varies by storage engine; e.g., MyISAM lacks InnoDB-style DML rollback.

When data matters, swapping `DELETE FROM t` for `TRUNCATE t` changes far more than speed: it changes **rollback capability, implicit commits, and identity/trigger behavior**.

## 8. MariaDB: Similar Implicit Commits, Version-Specific Details

MariaDB shares much with MySQL, yet develops independently. MariaDB documentation lists `TRUNCATE TABLE`, many `CREATE`/`ALTER`/`DROP` statements, and administrative commands as causing an **implicit commit before execution**.

Conceptual example:

```sql
-- MariaDB/InnoDB; assumes tables already exist.
START TRANSACTION;

UPDATE demo_orders
SET status = 'ARCHIVED'
WHERE order_id = 10;

TRUNCATE TABLE demo_import_stage;

ROLLBACK;
```

**Never assume** `ROLLBACK` will cancel the update on `demo_orders` or restore `demo_import_stage`. Because `TRUNCATE` triggered an implicit commit, the earlier update was already committed.

Also:

- MariaDB has similar exceptions for `CREATE TEMPORARY TABLE`/`DROP TEMPORARY TABLE`.
- `TRUNCATE TABLE` still implicitly commits even on temporary tables.
- MariaDB 10.6+ adds **atomic/crash-safe DDL** improvements, which still does not make all DDL part of a user-rollbackable transaction.
- Storage-engine and version behavior can diverge from MySQL; always verify against the target engine.

Some `ANALYZE`, `OPTIMIZE`, or privilege/lock commands can also interact with transactions per engine rules. Never limit implicit-commit checks solely to `CREATE`, `ALTER`, and `DROP`.

## 9. Oracle Database: COMMIT Before and After DDL

Oracle Database follows a clear DDL rule: **perform an implicit commit before DDL**, and then commit when DDL succeeds—or roll back just the DDL's own internal changes if it fails during execution. **DML committed before the DDL is never rolled back.**

### 9.1. TRUNCATE Example in Oracle

Prepare in a **test schema**, never on important tables:

```sql
-- Oracle Database
CREATE TABLE demo_oracle_items (
    item_id NUMBER PRIMARY KEY,
    item_name VARCHAR2(50) NOT NULL
);

CREATE TABLE demo_oracle_audit (
    audit_id NUMBER PRIMARY KEY,
    message VARCHAR2(100) NOT NULL
);

INSERT INTO demo_oracle_items (item_id, item_name)
VALUES (1, 'baseline');

COMMIT;
```

Execute:

```sql
INSERT INTO demo_oracle_audit (audit_id, message)
VALUES (1, 'Pending DML');

INSERT INTO demo_oracle_items (item_id, item_name)
VALUES (2, 'temporary');

-- Oracle: DDL causes implicit commit and cannot roll back.
TRUNCATE TABLE demo_oracle_items;

ROLLBACK;

SELECT COUNT(*) FROM demo_oracle_audit;
-- 1: audit row already committed before TRUNCATE.

SELECT COUNT(*) FROM demo_oracle_items;
-- 0: table was truncated.
```

The contrast with PostgreSQL is stark: **`ROLLBACK` after `TRUNCATE` does not restore the two rows**, nor is the `INSERT` into the audit table undone because it was committed before Oracle ran the DDL.

### 9.2. What If the DDL Statement Fails?

Suppose an `INSERT` is uncommitted, and then `ALTER TABLE` runs and fails due to a duplicate column name or invalid constraint.

In Oracle, once a DDL statement is recognized and enters execution, **the pre-DDL implicit commit may already have occurred**. If the DDL fails during execution, Oracle rolls back **changes of that DDL command itself**, yet **does not roll back DML committed right before the DDL**.

Do not generalize that **every malformed SQL string** commits—syntax errors rejected during parsing behave differently. The practical lesson is: **never rely on a failing DDL statement to protect an open DML transaction**.

### 9.3. Oracle TRUNCATE Cannot Simply Be Rolled Back or Flashed Back

Oracle docs for `TRUNCATE TABLE` state clearly that it cannot be rolled back, nor can `FLASHBACK TABLE` normally rewind a table to pre-truncate contents via standard mechanisms.

Thus recovery requires backups, point-in-time recovery, data copies, or specialized recovery mechanisms configured **before** an incident—not opening SQL Developer and typing `ROLLBACK`.

### 9.4. Do Not Confuse DELETE with TRUNCATE

```sql
-- Oracle: DELETE is DML; can roll back before COMMIT.
DELETE FROM demo_oracle_items
WHERE item_id = 1;

ROLLBACK;
```

If `DELETE` is in an uncommitted transaction, it can be undone. By contrast:

```sql
-- Oracle: TRUNCATE is DDL; cannot roll back.
TRUNCATE TABLE demo_oracle_items;
ROLLBACK;
```

does not restore data to its pre-`TRUNCATE` state.

Oracle also enforces restrictions on parent tables referenced by FKs, privileges, and dependencies. `TRUNCATE` is not a magic "bypass all constraints" shortcut.

## 10. SQL Server Database Engine: TRUNCATE Can Roll Back

A major point of confusion: **SQL Server can roll back `TRUNCATE TABLE` when executed inside a transaction**, even though it does not delete row-by-row like `DELETE`.

### 10.1. Example Using BEGIN TRANSACTION

```sql
-- SQL Server Database Engine: run in a test database.
CREATE TABLE dbo.demo_sqlserver_items (
    item_id INT PRIMARY KEY,
    item_name NVARCHAR(50) NOT NULL
);

INSERT INTO dbo.demo_sqlserver_items (item_id, item_name)
VALUES (1, N'A'), (2, N'B');

BEGIN TRANSACTION;

INSERT INTO dbo.demo_sqlserver_items (item_id, item_name)
VALUES (3, N'C');

TRUNCATE TABLE dbo.demo_sqlserver_items;

SELECT COUNT(*) AS during_transaction
FROM dbo.demo_sqlserver_items;
-- 0

ROLLBACK TRANSACTION;

SELECT item_id, item_name
FROM dbo.demo_sqlserver_items
ORDER BY item_id;
-- 1/A and 2/B; row 3/C is gone.
```

Inside the transaction:

1. Insert row 3.
2. Truncate the entire table.
3. `ROLLBACK TRANSACTION` undoes both the insert and the truncate.

Therefore, it is **incorrect** to claim "TRUNCATE in SQL Server always commits implicitly like Oracle."

### 10.2. Many SQL Server DDLs Are Transactional Too, with Exceptions

SQL Server allows many common DDLs like `CREATE TABLE`/`ALTER TABLE` inside transactions depending on command and environment. However, not every DDL or Microsoft SQL product supports the same scope:

- Certain database-level or maintenance commands restrict explicit transactions.
- `TRUNCATE TABLE` is disallowed on certain tables with foreign keys, indexed views, replication, or temporal tables.
- **Azure Synapse Analytics** has different `TRUNCATE` rules from SQL Server Database Engine, where documentation notes `TRUNCATE` cannot run inside a transaction in that environment.
- Never extrapolate an example working on SQL Server Database Engine to all SQL/cloud offerings.

### 10.3. TRUNCATE in SQL Server Is Still Not Identical to DELETE

Common traits in SQL Server Database Engine:

- `TRUNCATE TABLE` does not support `WHERE`.
- Typically logs **page/extent deallocations**, generating less log volume than row-by-row deletes; that does not mean zero logging.
- Does not fire `DELETE` triggers because it does not emit row-by-row delete operations.
- Typically resets **IDENTITY** back to the column seed.
- Can roll back inside a transaction.
- Acquires schema/table locks such as `SCH-M`, which can block concurrent sessions.
- Restricted when referenced by FKs from other tables, with self-referencing FK rules per docs.

For very large tables, deallocation can occur in phases, so not all freed space returns instantaneously when the SQL statement finishes.

### 10.4. Autocommit Still Applies Without an Open Transaction

If you simply run:

```sql
TRUNCATE TABLE dbo.demo_sqlserver_items;
```

outside an explicit transaction under normal autocommit, the completed statement commits immediately when finished. A subsequent `ROLLBACK` cannot undo an already finished transaction.

The fact that **TRUNCATE supports rollback inside a transaction** does not mean every executed `TRUNCATE` can be rolled back indefinitely.

## 11. SQLite: No TRUNCATE TABLE Command

SQLite does not support `TRUNCATE TABLE table_name` syntax as in PostgreSQL/MySQL/SQL Server/Oracle. To empty a table, use:

```sql
DELETE FROM demo_sqlite_items;
```

Inside an SQLite transaction, this deletion can roll back:

```sql
-- SQLite: test database.
CREATE TABLE demo_sqlite_items (
    item_id INTEGER PRIMARY KEY,
    item_name TEXT NOT NULL
);

INSERT INTO demo_sqlite_items (item_id, item_name)
VALUES (1, 'A'), (2, 'B');

BEGIN;

DELETE FROM demo_sqlite_items;

SELECT COUNT(*) AS during_transaction
FROM demo_sqlite_items;
-- 0

ROLLBACK;

SELECT item_id, item_name
FROM demo_sqlite_items
ORDER BY item_id;
-- 1/A and 2/B.
```

### 11.1. SQLite DDL Can Run Inside a Transaction

SQLite also allows many schema changes inside transactions with rollback:

```sql
BEGIN;

ALTER TABLE demo_sqlite_items
ADD COLUMN note TEXT;

DELETE FROM demo_sqlite_items;

ROLLBACK;

-- After rollback, rows A/B remain
-- and the added note column is no longer in the schema.
PRAGMA table_info(demo_sqlite_items);
```

Do not infer from SQLite supporting DDL rollback in explicit transactions that `CREATE` outside a transaction waits forever for a manual `COMMIT`. SQLite uses **auto-created transactions** when running SQL; a statement starts and finishes its own transaction unless the application holds an explicit transaction open.

### 11.2. SQLite Has a "Truncate Optimization," Yet It Is Still DELETE

SQLite includes an internal optimization called the **truncate optimization**. Per SQLite docs, when a `DELETE` has no `WHERE`, no `RETURNING`, and the table has no triggers, the engine can erase table contents efficiently without visiting every row individually.

```sql
-- SQLite: syntax is still DELETE, not TRUNCATE TABLE.
DELETE FROM demo_sqlite_items;
```

**An optimization name does not alter transaction semantics:** the statement remains `DELETE`, rolls back inside a transaction, and carries none of MySQL/Oracle `TRUNCATE`'s implicit-commit rules.

Adding triggers, `RETURNING`, or filters changes optimization eligibility. Never rely on the "truncate optimization" to assert every `DELETE FROM t` in SQLite uses one single physical plan.

### 11.3. Do Not Expect Full-Table DELETE to Reset AUTOINCREMENT

SQLite supports `INTEGER PRIMARY KEY` and an `AUTOINCREMENT` mode tracking highest used IDs. `DELETE FROM t` is not equivalent to a "reset all sequences/identities" command from other engines. If using `AUTOINCREMENT`, understand `sqlite_sequence` and rowid allocation rules before deciding to reuse IDs.

In real systems, it is far better **not to require contiguous IDs or resets to 1** as part of cleanup; primary keys are identities, not display sequence numbers.

## 12. DBMS Comparison Table

| DBMS | Typical `CREATE/ALTER/DROP` DDL | `TRUNCATE` | ROLLBACK `TRUNCATE` in Explicit Transaction? |
|---|---|---|---|
| **PostgreSQL** | Many operations transactional, with command exceptions | Yes; supports `CONTINUE/RESTART IDENTITY`, `CASCADE/RESTRICT` | **Yes** |
| **MySQL/InnoDB** | Many DDLs implicitly commit; atomic DDL ≠ user rollback | Yes; DDL, typically resets AUTO_INCREMENT | **No** |
| **MariaDB/InnoDB** | Many DDLs implicitly commit; crash-safe details vary by version | Yes; implicitly commits | **No** |
| **Oracle Database** | Implicit commit before and after DDL per rules | Yes; DDL, no `WHERE` | **No** |
| **SQL Server Database Engine** | Many DDLs join transactions, with exceptions | Yes; specific logging/locks, resets IDENTITY | **Yes** |
| **SQLite** | DDL can roll back in explicit transactions | **No TRUNCATE TABLE syntax** | N/A; `DELETE FROM t` can roll back |

Read this table with these caveats:

1. Not "all DDLs in PostgreSQL/SQL Server are transactional."
2. SQL Server Database Engine is not identical to every Azure/Synapse/Fabric service.
3. MySQL/MariaDB depend on storage engine, version, and temporary-table rules.
4. Rollback behavior also depends on **whether the statement truly ran inside an uncommitted transaction**.
5. "Can roll back" says nothing about lock footprint, log cost, trigger behavior, FKs, or operational safety.

## 13. Easy-to-Remember Comparison Timelines

Suppose table `items` has 2 rows and table `audit` is empty. Consider the conceptual sequence:

```sql
BEGIN;
INSERT INTO audit VALUES (...);
TRUNCATE TABLE items;
ROLLBACK;
```

Same intent, yet different results across engines:

| DBMS | After ROLLBACK, does `audit` keep the new row? | After ROLLBACK, does `items` keep its 2 old rows? |
|---|---|---|
| PostgreSQL | **No** | **Yes** |
| SQL Server Database Engine | **No** | **Yes** |
| MySQL/InnoDB | **Yes** due to implicit commit before TRUNCATE | **No** |
| MariaDB/InnoDB | **Yes** due to implicit commit | **No** |
| Oracle Database | **Yes** due to implicit commit before DDL | **No** |
| SQLite | Using `DELETE FROM items` instead of TRUNCATE → **No** | With `DELETE` in transaction → **Yes** |

**Assumptions:** test tables have matching types/constraints, statements succeed, no extra trigger effects, no concurrent interference, and normal commit handling. Never use this table to predict every other DDL command beyond this example.

### 13.1. Even "BEGIN" Differs Slightly Across Systems

| DBMS | Common Way to Start a Transaction |
|---|---|
| PostgreSQL | `BEGIN;` or `START TRANSACTION;` |
| MySQL/MariaDB | `START TRANSACTION;` or `BEGIN;` in SQL statement context |
| SQL Server | `BEGIN TRANSACTION;` / `BEGIN TRAN;` |
| Oracle | DML transactions normally start implicitly; `SET TRANSACTION` sets properties; no PostgreSQL-style bare `BEGIN;` SQL |
| SQLite | `BEGIN;`, `BEGIN IMMEDIATE;`, `BEGIN EXCLUSIVE;` |

When porting examples, adjust **transaction-start syntax** and driver settings rather than copying one script verbatim across engines.

## 14. Can SAVEPOINT Rescue a Transaction After Implicit Commit?

`SAVEPOINT` lets you mark a position inside a transaction on supporting DBMSs:

```sql
BEGIN;

INSERT INTO demo_items (item_id, item_name)
VALUES (10, 'A');

SAVEPOINT before_change;

UPDATE demo_items
SET item_name = 'B'
WHERE item_id = 10;

ROLLBACK TO SAVEPOINT before_change;

COMMIT;
```

On systems supporting the syntax/transaction, this keeps row 10 as `A` because only the post-savepoint update was undone.

Yet if a DDL statement in MySQL/Oracle triggered an **implicit commit**, the prior transaction and all its savepoints have already ended. At that point, `ROLLBACK TO SAVEPOINT ...` cannot revert past the DDL.

**A savepoint works only while it still belongs to a live transaction and the changes to undo are transactional.** Savepoints cannot bypass DDL implicit-commit rules.

### 14.1. PostgreSQL: Savepoints with Standard DDL

In PostgreSQL, transactional DDLs can be undone back to a savepoint:

```sql
-- PostgreSQL; assumes demo_pg_items exists.
BEGIN;

SAVEPOINT before_alter;

ALTER TABLE demo_pg_items
ADD COLUMN note TEXT;

ROLLBACK TO SAVEPOINT before_alter;

-- Column note has been undone in the current transaction.
COMMIT;
```

This demonstrates schema rollback inside a supporting transaction, not just DML rollback.

### 14.2. MySQL: Implicit Commit Erases Prior Savepoint Boundaries

```sql
-- MySQL: DO NOT expect rollback to savepoint after DDL.
START TRANSACTION;

SAVEPOINT before_ddl;

ALTER TABLE demo_mysql_items
ADD COLUMN extra_note VARCHAR(40);

-- The transaction before ALTER was already ended by implicit commit.
-- ROLLBACK TO SAVEPOINT before_ddl will not undo that change.
```

Never apply the same schema-rollback strategy across these two DBMSs.

## 15. Special Warning: A Failing DDL Can Still Commit Prior DML

This is a business-safety hazard:

```text
Application:
1) UPDATE 100 orders in PENDING status.
2) ALTER TABLE to add a column.
3) ALTER TABLE fails because the column already exists.
4) ROLLBACK and report "everything canceled."
```

In **MySQL/MariaDB/Oracle**, step 2 may have **committed step 1's DML before detecting the DDL execution error**. `ROLLBACK` in step 4 will not undo those 100 updates.

Do not solve this merely with `TRY/CATCH` / `catch(SQLException)`:

- Catching the error tells you the statement failed, **not that the prior transaction stayed uncommitted**.
- Migration scripts must understand **the commit boundary of every statement**.
- A migration tool's "run in transaction" option cannot force a server to roll back DDL if the engine forbids it.
- Plan independent recovery when DDL/`TRUNCATE` cannot roll back.

Likewise, **syntax errors rejected during early parsing** do not necessarily commit at the same instant as execution-phase DDL errors. Avoid generalizing from one failed experiment to all error classes.

## 16. JDBC and Java Applications: `setAutoCommit(false)` Does Not Override Implicit Commit

Suppose Java uses JDBC:

```java
Connection connection = dataSource.getConnection();
connection.setAutoCommit(false);

try {
    // Data-modifying DML.
    try (PreparedStatement update = connection.prepareStatement(
            "UPDATE orders SET status = 'ARCHIVED' WHERE created_at < ?")) {
        update.setDate(1, java.sql.Date.valueOf("2026-01-01"));
        update.executeUpdate();
    }

    // Schema/cleanup operation.
    try (Statement ddl = connection.createStatement()) {
        ddl.executeUpdate("TRUNCATE TABLE import_stage");
    }

    // If an error occurs afterward:
    connection.rollback();
} finally {
    connection.close();
}
```

This snippet **illustrates a hazard**, not a production-safe template. It lacks full exception/rollback handling and assumes tables exist.

- On **PostgreSQL** or **SQL Server Database Engine** (with appropriate driver/transaction setup), `TRUNCATE` can join the app-opened transaction and roll back.
- On **MySQL/MariaDB** or **Oracle**, the server itself performs an **implicit commit** upon hitting `TRUNCATE`; `setAutoCommit(false)` does not make DDL rollbackable.
- On **SQLite**, `TRUNCATE TABLE` is invalid syntax; use `DELETE FROM import_stage` and manage the transaction accordingly.

**Never treat a successful `rollback()` API call as proof that all earlier changes were undone.** The server may already have finalized a transaction before the driver sent `rollback()`.

### 16.1. Why Migration Tools Still Require Understanding the DBMS

Tools such as Flyway or Liquibase organize migrations, record schema history, and wrap transactions when the DBMS permits. Yet tools **cannot rewrite MySQL/Oracle commit rules**.

A multi-step migration:

```text
1. UPDATE data ...
2. ALTER TABLE ...
3. INSERT metadata ...
```

can behave cleanly as one rollbackable unit in PostgreSQL if all statements are transaction-safe. On MySQL/Oracle, `ALTER TABLE` can commit step 1; if step 3 fails, rollback will not automatically restore steps 1 or 2.

On systems without transactional DDL for your needs, design **safely rerunnable (idempotent) migrations**, backups, restore snapshots, or **compensating migrations** tested independently. Never assume "reverse SQL" can always recover truncated data.

### 16.2. Separate Business Transactions from Schema Changes

A safer design is:

- Complete or roll back **business transactions** before running schema migrations.
- Run DDL as a separate deployment phase with approval and recovery plans.
- Never mix `TRUNCATE` on staging with uncommitted critical DML on systems that implicitly commit.
- When data clearing must be rollbackable, consider **`DELETE` on transactional tables** after measuring cost, or partition/table swaps per DBMS capabilities.
- Use **expand → migrate data → contract** migrations rather than dropping columns still used by live code.

## 17. How Else Can TRUNCATE Lose Data Beyond Implicit Commit?

Understanding commit rules is only part of the picture. `TRUNCATE` carries other risks too.

### 17.1. No WHERE Support

You cannot filter rows by date, status, or tenant as with `DELETE`. In multi-tenant tables sharing rows across tenants, `TRUNCATE TABLE orders` wipes **every tenant**.

To clean up tenant 42:

```sql
-- DML pattern suited for filtered cleanup.
DELETE FROM orders
WHERE tenant_id = 42
  AND created_at < DATE '2026-01-01';
```

Date literal follows PostgreSQL/ANSI-supporting dialects; MySQL/SQL Server/SQLite may need adjustments. Having `WHERE` also does not ensure safety if `tenant_id` comes from an untrusted client; enforce authorization.

### 17.2. Trigger Behavior Differs from DELETE

An audit system built on `AFTER DELETE FOR EACH ROW` will **fail to log row-level deletions** when `TRUNCATE` runs. PostgreSQL has separate `ON TRUNCATE` triggers. SQL Server and MySQL likewise distinguish truncate from row-level DELETE triggers. Oracle `TRUNCATE` does not delete row-by-row to fire DML DELETE triggers.

If auditing or legal retention depends on triggers, never swap `DELETE` for `TRUNCATE` purely for speed.

### 17.3. ID Resets Can Affect External Relationships

MySQL, MariaDB, and SQL Server normally reset auto-increment/identity counters per TRUNCATE rules; PostgreSQL lets you choose `CONTINUE IDENTITY` or `RESTART IDENTITY`. External systems holding old IDs may mistake reused IDs for the same entities, causing confusion.

Primary keys are identities; never use `TRUNCATE` to "reset ID counters neatly" when external data references those keys.

### 17.4. Foreign Keys and Dependencies

DBMSs commonly reject truncating a table referenced by another table. PostgreSQL offers `CASCADE` with a very broad blast radius. SQL Server, Oracle, and MySQL have different rules; never assume disabling FKs makes restoration safe.

### 17.5. Locking and Blocking Concurrent Activity

TRUNCATE typically acquires strong table or metadata locks. An operation that finishes fast in CPU time can still stall active queries or pile up write queues.

For example, PostgreSQL takes `ACCESS EXCLUSIVE`; SQL Server acquires table/schema locks. MySQL/MariaDB also involve metadata locks and engine-specific locking. Monitor lock waits and schedule maintenance windows for large cleanups.

### 17.6. "Minimal Logging" Is Not "Zero Logging"

`TRUNCATE` is fast because it avoids deleting and logging every individual row like `DELETE`, yet engines still record necessary metadata/recovery logs. Saying `TRUNCATE` "writes no logs" is an oversimplification and can be wrong.

## 18. Safe Table-Cleanup Workflow When the DBMS Is Unknown

A practical deployment workflow can follow these steps.

### Step 1: Identify Exact Product and Version

Questions to answer:

- PostgreSQL 14/15/16/17/18 or a compatible service?
- MySQL 8.x/InnoDB or another storage engine?
- Which MariaDB version?
- SQL Server Database Engine, Azure SQL Database, or Synapse?
- Which Oracle Database version?
- Which SQLite version and via which driver?

Never deduce transaction semantics merely from an `.sql` file extension.

### Step 2: Identify the Exact Commands Being Executed

Classify clearly:

```sql
DELETE FROM t WHERE condition;
DELETE FROM t;
TRUNCATE TABLE t;
ALTER TABLE t ...;
DROP TABLE t;
```

They **do not share the same blast radius**, even when grouped inside a "cleanup" script.

### Step 3: Inspect Dependencies and Data Policies

Check:

- Incoming and outgoing FKs.
- Triggers and auditing.
- Keys/identities/sequences.
- Other tenants' data.
- Applications or jobs reading/writing the table.
- Backup, recovery, and retention policies.

### Step 4: Verify Actual Rollback Capability

Do not ask just "is there a `BEGIN`?"; ask:

- Does the DDL trigger an **implicit commit**?
- Are there **DDL exceptions** disallowed inside transactions?
- Can `TRUNCATE` roll back?
- Does `CREATE TEMPORARY TABLE` participate in rollback?
- Could pre-DDL DML be committed unintentionally?
- If a statement fails, does the transaction/savepoint survive?

### Step 5: Use a Test Environment and Identifiable Data

Instead of testing on real tables, create a small test table with three rows:

```sql
-- Use CREATE TABLE syntax for your target DBMS.
CREATE TABLE demo_cleanup (
    id INTEGER PRIMARY KEY,
    note VARCHAR(50)
);
```

Insert a few test rows, check counts before/after, and test rollback. **Never test TRUNCATE on a table holding real data just to verify theory.**

### Step 6: Rely on ROLLBACK for Recovery Only When Guaranteed by the DBMS

When running in a supported PostgreSQL/SQL Server transaction, rollback provides one layer of protection—yet still inspect locks, triggers, and side effects.

If MySQL/MariaDB/Oracle triggers an implicit commit, prepare backups, staging/reloads, snapshots, or another recovery plan **before** execution.

### Step 7: Reconcile After Execution

Verify row counts, dependent objects, identity state where relevant, lock duration, and audit logs. When ensuring "only the right partition was cleaned" or "only expired rows were removed," verify exact predicates and scope rather than trusting generic `TRUNCATE` row counts.

## 19. Common Mistakes

| Mistake | Potential Consequence | How to Understand / Fix |
|---|---|---|
| "With BEGIN, ROLLBACK undoes everything" | Pre-DDL DML implicitly committed in MySQL/Oracle | Check implicit-commit rules per DBMS |
| "DDL can never roll back" | Misunderstands PostgreSQL/SQL Server | Many DDLs are transactional |
| "TRUNCATE can never roll back" | False for PostgreSQL, SQL Server | Distinguish engines |
| "TRUNCATE is transactional because it deletes data" | False for MySQL/MariaDB/Oracle | TRUNCATE commonly acts as DDL |
| "MySQL Atomic DDL means ALTER can ROLLBACK" | Cannot undo via user transaction | Separate crash safety from transactional DDL |
| "MySQL CREATE TEMPORARY TABLE didn't commit so rollback drops it" | Temp table remains in session | No commit ≠ rollbackable |
| "Truncating a MySQL temp table won't commit" | Can commit preceding DML | TRUNCATE still implicitly commits |
| "Failed DDL leaves preceding INSERT uncommitted" | DDL may fail after pre-commit while DML persists | Never rely on DDL failure for rollback |
| "TRUNCATE and WHERE-less DELETE are identical" | Differs in triggers, identity, FK, logging, transactions | Choose by exact semantics |
| "TRUNCATE fires DELETE triggers for audit" | Loses row-level audit logs | Check dedicated trigger behavior |
| "CASCADE deletes only related child rows" | PostgreSQL truncates entire dependent tables | Inspect dependencies first |
| "TRUNCATE has zero logs / zero locks" | Can block production and writes WAL/redo/metadata logs | Study execution and lock behavior |
| "SQLite has TRUNCATE TABLE" | Syntax error | Use DELETE FROM |
| "SQLite truncate optimization is an implicit commit" | Confuses optimization name with DDL | SQLite still executes DELETE |
| "ROLLBACK after COMMIT still recovers" | Transaction already finished | Use backup/PITR or controlled compensation |
| "TRUNCATE in SQL Server is always in a transaction" | Autocommits if no explicit transaction exists | Open/verify explicit transaction |
| "All SQL Server environments behave alike" | Synapse and others have restrictions | Check exact product |
| "Migration tools guarantee rollback on all DBs" | Tools cannot override server commit rules | Design migrations per dialect |
| "Resetting IDs to 1 is harmless" | External references may confuse entity identity | Never use PKs as business sequence numbers |

## 20. Hands-On Exercises with Answers

### Exercise 1. Predict PostgreSQL Result

Suppose table `t` has two committed rows:

```sql
BEGIN;
INSERT INTO t VALUES (3);
TRUNCATE TABLE t;
ROLLBACK;
```

**Question:** what remains after rollback?

**Answer:** assuming commands are supported and succeed, the table has the **original two rows**, and row 3 is rolled back. `TRUNCATE` in PostgreSQL rolls back with the transaction.

### Exercise 2. Predict MySQL/InnoDB Result

Suppose table `items` has two rows and `audit` is empty:

```sql
START TRANSACTION;
INSERT INTO audit VALUES (1);
TRUNCATE TABLE items;
ROLLBACK;
```

**Answer:** `audit` retains row 1 because `TRUNCATE` implicitly committed prior DML; `items` is emptied and not restored by `ROLLBACK`.

### Exercise 3. Predict Oracle Result

```sql
INSERT INTO audit_log (id) VALUES (10);
ALTER TABLE products ADD extra_note VARCHAR2(30);
ROLLBACK;
```

**Question:** if `ALTER TABLE` succeeds, is the INSERT rolled back?

**Answer:** **No**. Oracle implicitly commits before executing DDL. The subsequent `ROLLBACK` does not undo the committed INSERT or the added column.

### Exercise 4. Does SQL Server Roll Back TRUNCATE?

```sql
BEGIN TRANSACTION;
TRUNCATE TABLE dbo.test_items;
ROLLBACK TRANSACTION;
```

**Answer:** on **SQL Server Database Engine** with a table meeting TRUNCATE rules, the operation rolls back. Do not assume the same command works inside a transaction in every SQL Server/Azure Synapse service.

### Exercise 5. DELETE or TRUNCATE When Filtering by Date?

**Requirement:** delete rows for tenant 10 older than a cutoff date while keeping other tenants.

**Answer:** choose `DELETE ... WHERE tenant_id = 10 AND created_at < ...`; do not use `TRUNCATE` because `TRUNCATE` has no row-level `WHERE` clause.

### Exercise 6. MySQL CREATE TEMPORARY TABLE

```sql
START TRANSACTION;
CREATE TEMPORARY TABLE tmp_demo (id INT);
ROLLBACK;
```

**Question:** can you conclude the temp table was dropped?

**Answer:** **No**. `CREATE TEMPORARY TABLE` usually does not trigger an implicit commit in MySQL, yet creating the temp table itself is not rollbackable. The temp table remains in the session after rollback.

### Exercise 7. MySQL TRUNCATE TEMPORARY

```sql
START TRANSACTION;
INSERT INTO audit_log VALUES (20);
TRUNCATE TABLE tmp_demo;
ROLLBACK;
```

**Answer:** do not expect `ROLLBACK` to undo the `INSERT` into `audit_log`. `TRUNCATE` triggers an implicit commit even for temporary tables in MySQL/MariaDB.

### Exercise 8. How Do Atomic DDL and Transactions Differ?

**Question:** MySQL docs say "atomic DDL." Can a user `ROLLBACK` a completed `ALTER TABLE` like an `UPDATE`?

**Answer:** normally **No**. Atomic DDL protects the integrity of the DDL change itself across crashes/errors per engine scope; it does not put DDL inside a user-rollbackable transaction.

### Exercise 9. PostgreSQL RESTART IDENTITY

```sql
BEGIN;
TRUNCATE TABLE demo_pg_items RESTART IDENTITY;
ROLLBACK;
```

**Question:** can the sequence restart requested by TRUNCATE roll back?

**Answer:** in modern PostgreSQL, **Yes** for sequences within `RESTART IDENTITY`'s scope. However, do not infer that all sequence calls roll back or that session `currval()` always reflects pre-transaction state identically.

### Exercise 10. PostgreSQL TRUNCATE CASCADE

**Scenario:** `orders` references `customers` via FK. You want to empty customers and write:

```sql
TRUNCATE TABLE customers CASCADE;
```

**Question:** will only customer rows be lost?

**Answer:** never assume so. PostgreSQL can **truncate all referencing tables** in the dependency chain; inspect the schema and plan before running, especially when orders must be kept.

### Exercise 11. Does SQLite Have TRUNCATE?

**Answer:** there is no standard `TRUNCATE TABLE` syntax. To delete all rows, use `DELETE FROM table_name`. Inside an explicit transaction, `ROLLBACK` restores the rows. SQLite has an internal "truncate optimization" for eligible `WHERE`-less `DELETE`s, yet it remains `DELETE`.

### Exercise 12. Can SAVEPOINT Rescue MySQL DDL?

**Scenario:** create `SAVEPOINT before_alter`, run an implicitly committing `ALTER TABLE`, then run `ROLLBACK TO SAVEPOINT before_alter`.

**Answer:** No. The transaction containing the savepoint was ended by the implicit commit; you cannot rewind to that boundary via the old savepoint.

### Exercise 13. Failing DDL and Commit

**Scenario:** MySQL has uncommitted DML; a syntactically valid `ALTER TABLE` fails during execution.

**Question:** can you be certain the earlier DML remained uncommitted?

**Answer:** **No**. Under implicit-commit rules, DML before DDL may have committed before ALTER executed. Understand the exact error and SQL parsing stage; never rely on ALTER failure as an automatic full-transaction rollback.

### Exercise 14. Mental Mistake in JDBC

**Scenario:** a program calls `connection.setAutoCommit(false)`, runs `UPDATE`, then `TRUNCATE` on MySQL, then `connection.rollback()`.

**Answer:** `setAutoCommit(false)` does not disable server-side implicit commit. The `UPDATE` may already be committed and TRUNCATE cannot roll back; separate DDL from business transactions and design separate recovery.

### Exercise 15. Choosing a Staging Cleanup Strategy

**Requirement:** a MySQL system wants to wipe staging after loading data, while the target-table load transaction is not yet committed. Should `TRUNCATE staging` sit inside the transaction so they "roll back together"?

**Answer:** **No**. TRUNCATE causes an implicit commit, potentially saving target-table inserts before the app decides to commit. Safer options are committing the load transaction first and cleaning staging in a separate controlled phase, or using `DELETE` inside the transaction while accounting for logging and performance.

### Exercise 16. Comparing TRUNCATE and DELETE Regarding Triggers

**Question:** why can't `TRUNCATE` replace `DELETE` if auditing relies on an `AFTER DELETE` row trigger?

**Answer:** `TRUNCATE` does not perform row-by-row deletions with the same trigger semantics; PostgreSQL has separate `ON TRUNCATE` triggers, and other systems likewise should not be assumed to fire row-level DELETE triggers. Audit records can be silently lost if replaced without redesigning.

## 21. Official Documentation by DBMS

To verify version-specific details, consult official documentation for your exact engine:

- **PostgreSQL — TRUNCATE:** https://www.postgresql.org/docs/current/sql-truncate.html — covers `RESTART IDENTITY`, `CASCADE`, locking, MVCC, and rollback notes.
- **MySQL — Statements That Cause an Implicit Commit:** https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html — lists DDLs, temporary table exceptions, and `TRUNCATE`.
- **MySQL — Atomic DDL:** https://dev.mysql.com/doc/refman/8.4/en/atomic-ddl.html — explains why atomic DDL is not transactional DDL.
- **MariaDB — Implicit Commit:** https://mariadb.com/docs/server/reference/sql-statements/transactions/sql-statements-that-cause-an-implicit-commit — behavior and exceptions.
- **MariaDB — Atomic DDL:** https://mariadb.com/docs/server/reference/sql-statements/data-definition/atomic-ddl — crash-safe/atomic details by version.
- **Oracle Database — Transactions:** https://docs.oracle.com/en/database/oracle/oracle-database/19/cncpt/transactions.html — implicit commit before/after DDL.
- **Oracle Database — TRUNCATE TABLE:** https://docs.oracle.com/en/database/oracle/oracle-database/23/sqlrf/TRUNCATE-TABLE.html — rollback and flashback restrictions.
- **Microsoft SQL Server — TRUNCATE TABLE:** https://learn.microsoft.com/en-us/sql/t-sql/statements/truncate-table-transact-sql — rollback example, identity, and limitations.
- **SQLite — Transactions:** https://www.sqlite.org/lang_transaction.html — explicit and auto-created transactions.
- **SQLite — DELETE:** https://www.sqlite.org/lang_delete.html — the `DELETE` "truncate optimization."

Match documentation versions to your live server; never infer behavior from decade-old docs or similarly named engines.

## Conclusion

**DDL has no single universal commit rule across all DBMSs.** Some engines—notably **PostgreSQL and SQL Server Database Engine**—allow many standard DDLs and `TRUNCATE` to join rollbackable transactions. Conversely, **MySQL/MariaDB and Oracle** enforce **implicit commit** rules for many DDLs including `TRUNCATE`: such commands can commit preceding DML and cannot be undone solely with `ROLLBACK`. **SQLite** has no `TRUNCATE TABLE` statement; `DELETE FROM t` operates within SQLite transactions, including internal optimizations for full-table deletes.

To prevent incidents, always separate four questions:

1. **Is the statement actually inside an uncommitted transaction?**
2. **Does the statement trigger an implicit commit?**
3. **If it does not implicitly commit, is the DDL/TRUNCATE change itself rollbackable?**
4. **If rollbackable, is it safe with respect to FKs, triggers, identities, locks, and concurrency?**

Specifically, **atomic DDL does not mean transactional DDL**, **no implicit commit does not guarantee rollbackability**, and **being rollbackable does not mean zero side effects or light locks**. Choosing `DELETE`, `TRUNCATE`, or DDL must rest on **business semantics, recoverability, and exact DBMS documentation**—not purely speed or a blanket assumption that "we wrapped it in BEGIN."
