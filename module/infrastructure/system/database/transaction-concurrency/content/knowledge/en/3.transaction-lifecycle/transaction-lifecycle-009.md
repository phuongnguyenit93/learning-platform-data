# What to Verify When DDL or Administrative Commands Appear Inside a Transaction

A database transaction is commonly pictured as the sequence `BEGIN → read/write data → COMMIT` or `ROLLBACK`. For ordinary data manipulation commands, this mental model is useful. Yet when a table-structure change (DDL) or system administrative command appears mid-transaction, **the transaction boundary may shift, the command may be rejected inside the transaction, or it may produce non-rollbackable effects**.

There is no single rule applying uniformly across every database management system (DBMS). For example, many common DDL commands in PostgreSQL can roll back with the transaction; most DDL in MySQL and Oracle triggers an **implicit commit**; and certain maintenance or administrative commands may only run outside a transaction. Therefore, the right question when reading transactional code is: **how does this exact command, on this specific DBMS and version, affect the current transaction?**

This lesson presents the phenomena to distinguish, differences across popular DBMSs, and a method to verify behavior through controlled experiments.

## 1. How Do DDL and Administrative Commands Relate to the Transaction Lifecycle?

A typical transaction consists of these stages:

```text
Connection starts transaction
         |
         v
Read / validate / update data
         |
         v
      COMMIT --------------------> Changes confirmed
         |
         +--- or ROLLBACK -------> Rollbackable changes discarded
```

When other commands are inserted mid-sequence, classify them first:

| Command group | Examples | What to verify |
|---|---|---|
| **DML** (Data Manipulation) | `INSERT`, `UPDATE`, `DELETE`, `SELECT` | Which transaction owns the DML, and how long do locks and data versions persist? |
| **DDL** (Data Definition) | `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, `CREATE INDEX` | Does it auto-commit, can it roll back, and is it allowed inside a transaction? |
| **Structural data-removal commands** | `TRUNCATE TABLE` | Although its intent is deleting rows, many DBMSs treat `TRUNCATE` with DDL semantics; it may trigger an implicit commit. |
| **DCL / security** | `GRANT`, `REVOKE`, `CREATE USER` | At what scope do privileges change, does it implicitly commit, and can it roll back? |
| **Transaction control** | `BEGIN`, `START TRANSACTION`, `SAVEPOINT`, `COMMIT`, `ROLLBACK`, `SET TRANSACTION` | Does it end an existing transaction, and when do isolation changes take effect? |
| **Admin / maintenance** | `VACUUM`, `ALTER SYSTEM`, `ANALYZE`, `LOCK TABLES`, session config changes | Can it run inside a transaction, and does it have effects beyond the current transaction? |

Textbook SQL classifications are insufficient to predict real-world behavior. For instance, `TRUNCATE` can roll back in PostgreSQL and SQL Server when executed inside an appropriate transaction, yet triggers an implicit commit in MySQL and Oracle. Even within one DBMS, variants in the same command group can behave differently.

### Three very different outcomes

For a command appearing inside a transaction, usually distinguish at least three outcomes:

1. **Participates in the transaction:** the command executes and can roll back together with other changes. For example, many `CREATE TABLE` statements in PostgreSQL.
2. **Creates a new transaction boundary or implicit commit:** prior changes may be confirmed before the command runs; a later `ROLLBACK` cannot undo them. For example, most DDL in MySQL and Oracle.
3. **Rejected inside a transaction:** the DBMS requires running the command standalone, causing the workflow or migration to fail. For example, PostgreSQL `VACUUM` and `CREATE INDEX CONCURRENTLY` cannot run inside an explicit transaction block.

There is also the case where **a command does not commit the transaction, yet its own effect cannot be rolled back**. MySQL's `CREATE TEMPORARY TABLE` is an important example; see the dedicated section below.

## 2. Easily Confused Concepts

### 2.1. Implicit commit differs from autocommit

- **Autocommit:** a mode where a standalone statement is committed upon successful completion unless an explicit transaction is controlling it. Exact mechanics depend on the driver, DBMS, and application.
- **Explicit transaction:** the application starts or a framework manages a multi-statement transaction so it can explicitly `COMMIT` or `ROLLBACK` at the end.
- **Implicit commit:** **a specific command itself** causes the DBMS to confirm the active transaction, even though the application has not called `COMMIT`.

Thus, setting `autocommit = false` is not a guarantee that every DDL statement can roll back. A DDL statement with implicit-commit behavior can cut across the transaction even when the application manages transactions manually.

### 2.2. Commit before, commit after, and failed statements

In some DBMSs, a DDL command commits **before** executing and again **after** succeeding. Suppose:

```text
BEGIN
UPDATE account_balance ...     <- change A
ALTER TABLE accounts ...       <- DDL
UPDATE another_table ...       <- change B
ROLLBACK
```

If `ALTER TABLE` implicitly commits the transaction preceding it, **A is already confirmed**. The final `ROLLBACK` cannot recover A; B's fate depends on the connection session's new transaction/autocommit state. Even if the DDL fails, never assume A is still waiting to roll back: some mechanisms may already have committed A **before encountering the DDL error**.

Conversely, in a DBMS that supports transactional DDL, the same sequence can roll back both structural changes and DML, provided each command supports that behavior.

### 2.3. "Atomic DDL" is not synonymous with "Transactional DDL"

These two concepts are not interchangeable:

- **Atomic DDL** refers to executing **a single DDL operation** consistently, especially if the process or server crashes partway through. A DDL statement can be protected at the statement level using logs/metadata without allowing applications to roll it back.
- **Transactional DDL** refers to a DDL statement's ability to **participate in a user transaction** and be `COMMIT`ted or `ROLLBACK`ed together with other commands.

For example, MySQL 8.x supports atomic DDL for certain operations with InnoDB and compatible metadata components, yet that **does not make `CREATE TABLE` rollbackable inside an explicit transaction**.

## 3. PostgreSQL: Much DDL Can Roll Back, With Exceptions

PostgreSQL supports running many DDL operations inside a transaction, including standard forms of `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, and `CREATE INDEX`. In supported cases, the DDL is confirmed or discarded together with the transaction's DML.

### 3.1. Experiment: rolling back both DML and DDL

Suppose the test environment already has this table:

```sql
CREATE TABLE tx_lab_log (
    id INTEGER PRIMARY KEY,
    message TEXT NOT NULL
);
```

Then run:

```sql
BEGIN;

INSERT INTO tx_lab_log (id, message)
VALUES (101, 'temporary change');

CREATE TABLE tx_lab_created (
    id INTEGER PRIMARY KEY
);

ROLLBACK;
```

After `ROLLBACK`:

- Row `tx_lab_log.id = 101` does not exist if no row with that ID existed beforehand.
- Table `tx_lab_created` does not exist because `CREATE TABLE` was also rolled back.

This illustrates **transactional DDL**, not proof that every PostgreSQL administrative command runs inside a transaction.

### 3.2. Commands disallowed inside a transaction block

Common examples in PostgreSQL:

| Command | Point to remember |
|---|---|
| `CREATE DATABASE` / `DROP DATABASE` | Cannot execute inside a transaction block. |
| `VACUUM` | Cannot execute inside a transaction block; `VACUUM` performs maintenance under its own mechanism. |
| `CREATE INDEX CONCURRENTLY` | Cannot run inside an explicit transaction block; uses a separate concurrent index-building mechanism. |
| `REINDEX ... CONCURRENTLY` | Has its own transaction restrictions; does not run inside a transaction block. |
| `ALTER SYSTEM` | Cannot execute inside a transaction block; modifies server configuration. |

Example:

```sql
BEGIN;

CREATE INDEX CONCURRENTLY idx_tx_lab_log_message
ON tx_lab_log (message);
-- PostgreSQL rejects this because CREATE INDEX CONCURRENTLY
-- cannot execute inside a transaction block.

ROLLBACK;
```

In PostgreSQL, an SQL error inside a transaction puts the transaction into an **aborted** state; subsequent commands will not run normally until `ROLLBACK` (or savepoint recovery if appropriate). If a migration system wraps multiple steps in a single transaction by default, `CREATE INDEX CONCURRENTLY` must be separated out per the tool's specific support.

### 3.3. Being rollbackable does not mean low locking

DDL can require **metadata/schema locks** or strong table locks. For example, many `ALTER TABLE` variants take locks blocking concurrent reads or writes for some duration. If a transaction executes DDL successfully and then stays open for a long time, those locks can remain held until `COMMIT`/`ROLLBACK`, causing cascading waits.

In PostgreSQL, before a major schema change, consider:

- The scope and lock level required by **the specific `ALTER TABLE` variant**.
- Table size, rewrite/scan time, and impact on running queries.
- Appropriate `lock_timeout` and `statement_timeout` for the migration session, plus a retry plan.
- Impact on replication, concurrent migrations, and applications still running against the old schema.

Never lump all major schema changes into one long transaction simply because PostgreSQL supports DDL rollback.

## 4. MySQL/InnoDB: Much DDL Implicitly Commits, Even After START TRANSACTION

In MySQL, most structural commands such as `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, `TRUNCATE TABLE`, `RENAME TABLE`, and related index commands cause an **implicit commit**. This happens even if the application already started an explicit transaction.

### 4.1. Example: ROLLBACK does not undo data committed before DDL

Prepare in a **test environment**:

```sql
CREATE TABLE tx_lab_events (
    id INT PRIMARY KEY,
    note VARCHAR(100)
) ENGINE = InnoDB;
```

Execute:

```sql
START TRANSACTION;

INSERT INTO tx_lab_events(id, note)
VALUES (1, 'before DDL');

CREATE TABLE tx_lab_other (
    id INT PRIMARY KEY
) ENGINE = InnoDB;

ROLLBACK;
```

Typical result on MySQL/InnoDB:

- `tx_lab_events` **still contains** row `id = 1` because the transaction was implicitly committed when the DDL executed.
- Table `tx_lab_other` **still exists**; `ROLLBACK` cannot undo the executed DDL.
- The original transaction has already ended; never continue assuming the connection still holds the initial transaction.

What to check is not whether `ROLLBACK` itself returned without error, but **what data is observable from another connection** after the command sequence.

### 4.2. Subtle exception: temporary tables

In MySQL, `CREATE TEMPORARY TABLE` and `DROP TEMPORARY TABLE` do not trigger an implicit commit the way regular `CREATE TABLE` does. However, the effect of creating or dropping a temporary table **is not rolled back with the transaction**.

Example:

```sql
START TRANSACTION;

CREATE TEMPORARY TABLE tx_lab_temporary (
    id INT PRIMARY KEY
);

ROLLBACK;

-- The temporary table may still exist in the current session.
-- It is not a table shared with other connections.
```

This is an important case: **no implicit commit** is still not enough to conclude **atomicity of all effects**. Temporary tables have a session-bound lifecycle, unlike regular business data tables.

Beyond DDL, account/privilege administration commands, certain table-locking commands, and transaction-control statements in MySQL also have implicit-commit rules. For instance, changing `autocommit` from `0` to `1` can commit the active transaction; issuing a new `START TRANSACTION` while an old transaction is open can also confirm the old transaction per MySQL rules. Never issue a session-configuration command mid-workflow without checking its exact semantics.

### 4.3. MySQL atomic DDL does not replace boundary checks

When MySQL documentation describes "atomic DDL," ask precisely what it protects during a crash and how the metadata/data dictionary handles it. Never infer that:

```text
START TRANSACTION;
UPDATE business_table ...;
ALTER TABLE business_table ...;
ROLLBACK;
```

will automatically restore everything to its initial state. In most common MySQL DDL scenarios, the preceding `UPDATE` was already implicitly committed before `ALTER TABLE`.

## 5. Oracle Database: DDL Usually Ends the Current Transaction

In Oracle, DDL such as `CREATE`, `ALTER`, `DROP`, and `TRUNCATE` is normally tied to an **implicit commit**. Oracle commits the active transaction **before attempting to execute the DDL**, and then commits the DDL change upon success. Consequently, **even a failed DDL statement can leave earlier DML committed** because of the pre-statement commit boundary.

Illustrative example (assuming `tx_lab_events` already exists):

```sql
INSERT INTO tx_lab_events(id, note)
VALUES (1, 'pending business change');

ALTER TABLE tx_lab_events
ADD (created_at TIMESTAMP);

ROLLBACK;
```

A DML transaction before the DDL may already have been committed right before `ALTER TABLE`, and if the schema change succeeds, it is not undone by the subsequent `ROLLBACK` either.

Pay special attention to `TRUNCATE TABLE`: although it looks like a data-deletion command, in Oracle it is DDL and cannot be treated like a normally rollbackable `DELETE`. If an application requires rollbackable deletion, choosing between `DELETE` and `TRUNCATE` must be decided by semantics and operational requirements, not performance alone.

## 6. SQL Server and SQLite: Other Cases to Remember

### 6.1. SQL Server

SQL Server allows **many common DDL statements** to participate in explicit transactions, so operations such as `CREATE TABLE` or `ALTER TABLE` can be rolled back under proper conditions. For instance, `TRUNCATE TABLE` inside an SQL Server transaction can be rolled back. However, **not every administrative command or DDL variant is permitted** inside a user-initiated transaction; `CREATE DATABASE` is an example of a command disallowed in an explicit/user transaction per SQL Server rules.

SQL Server also has its own transaction modes, session-management statements, and restrictions on administrative commands, so verify the exact command being used. Never mechanically apply MySQL's implicit-commit assumption or PostgreSQL's broad DDL-rollback assumption to SQL Server.

### 6.2. SQLite

SQLite supports rolling back many schema changes when commands like `CREATE TABLE`/`DROP TABLE` sit inside an **explicit transaction**. Without an explicit transaction, SQLite can automatically open and close a transaction per statement.

Certain maintenance and special settings have other restrictions: `VACUUM` cannot run while a transaction is open; `PRAGMA foreign_keys` does not change effect normally in the middle of a transaction. `PRAGMA` directives do not share one uniform transaction rule across all settings.

When using SQLite through an ORM or connection library, verify that a transaction is genuinely open when DDL runs and which configuration commands apply to the whole connection/session.

## 7. Quick Comparison Table of Behaviors to Verify

The table below provides **guidance for common cases**, not a guarantee for every version, storage engine, or command form:

| DBMS | Normal `CREATE/ALTER TABLE` in explicit transaction | `TRUNCATE TABLE` | Example exceptions / limits |
|---|---|---|---|
| **PostgreSQL** | Mostly supports rollback inside transaction | Rollbackable when run inside transaction | `CREATE INDEX CONCURRENTLY`, `VACUUM`, `CREATE DATABASE` cannot run inside a transaction block. |
| **MySQL (InnoDB)** | Most DDL triggers implicit commit; not rollbackable via user transaction | Usually implicit commit; not rollbackable like `DELETE` | `CREATE TEMPORARY TABLE` does not implicitly commit, yet temp table creation itself cannot roll back. |
| **Oracle Database** | DDL usually implicitly commits before and after command success | DDL; not rollbackable | Failed DDL can still leave prior DML committed because commit happens before attempting the command. |
| **SQL Server** | Many DDL statements can join explicit transactions and roll back | Rollbackable inside explicit transaction | `CREATE DATABASE` and some admin operations cannot run inside a user transaction. |
| **SQLite** | Many DDL statements support rollback inside an explicit transaction | No standard `TRUNCATE TABLE` syntax like the DBMSs above | `VACUUM` and certain `PRAGMA`s have specific rules. |

**Identical keywords do not imply identical transaction contracts.** Look up **full command syntax + DBMS + version + engine/relevant mode**, especially when `CONCURRENTLY`, `ONLINE`, `TEMPORARY`, `IF EXISTS`, or other administrative options are present.

## 8. Administrative Commands Can Alter Session, Locks, or System State

Not every risk comes from schema DDL. Some administrative commands alter **how subsequent commands are processed** or produce effects outside the transaction under consideration.

### 8.1. SET, autocommit, and isolation level

Examples of distinct configuration intents:

- Changing a session's default isolation level.
- Changing isolation only for the next or current transaction, if the DBMS allows it.
- Toggling autocommit on or off.
- Changing session SQL mode, search path, default schema, timezone, or timeout parameters.

Determine **when the setting takes effect**. For example, some DBMSs require setting isolation level **before the transaction starts**; a command issued mid-transaction may be rejected or affect only the next transaction. A `SET` command does not necessarily commit, yet you cannot assume every form of `SET` is scoped solely to the current transaction.

In applications using a **connection pool**, session-level changes can affect later requests if state is not properly reset. Conversely, transaction-local settings normally end at commit/rollback per DBMS mechanics. Read documentation for both the DBMS and the pool/driver before modifying session state from business code.

### 8.2. LOCK, metadata locks, and wait times

DDL may require schema/metadata-level locks or stronger locks than normal DML. Table-locking admin statements have their own semantics—for instance, `LOCK TABLES` in MySQL interacts with transactions and implicit commits; it cannot be equated with `SELECT ... FOR UPDATE`.

When a migration runs on a heavily accessed table:

```text
Request A: Long transaction, currently reading/writing orders table
                      |
                      v
Migration B: ALTER TABLE orders ... waiting for metadata/schema lock
                      |
                      v
Requests C, D, E ...: may queue behind it waiting
```

Even a rollbackable DDL statement can cause severe latency spikes before being rolled back. Evaluate both **reversibility of the change** and **impact on live traffic**.

### 8.3. GRANT, REVOKE, and privilege operations

Changing privileges, roles, or users is an administrative operation affecting access across other sessions. Commit and rollback behavior depends on the DBMS: never assume `GRANT` is implicit-commit DDL everywhere, or rollbackable DML everywhere. For migrations, verify object-creation and grant ordering, scope of changes, open sessions, and recovery if the process fails midway.

### 8.4. VACUUM, INDEX, and background maintenance

Some maintenance tasks require standalone execution, while others accept transactions yet incur heavy locks or I/O. For example, in PostgreSQL:

- `VACUUM` cannot run inside a transaction block.
- Standard `CREATE INDEX` can be transactional yet blocks writes to a certain degree.
- `CREATE INDEX CONCURRENTLY` is designed to reduce write blocking on the table, yet must run outside an explicit transaction block and has distinct failure states requiring separate cleanup.

Therefore, never generalize "all CREATE statements behave alike" or "all maintenance commands implicitly commit."

## 9. Why `@Transactional` or `BEGIN` Alone Does Not Prove Safety

A Java/Spring application might use `@Transactional` to declare a transaction boundary:

```java
@Transactional
public void changeBusinessDataAndSchema() {
    jdbcTemplate.update(
        "UPDATE application_config SET flag = ? WHERE id = ?",
        true, 1
    );
    jdbcTemplate.execute(
        "ALTER TABLE application_config ADD COLUMN extra_info VARCHAR(50)"
    );
    throw new IllegalStateException("Something failed");
}
```

The developer's intent might be: "since the method throws an exception, Spring rolls everything back." In reality, verify:

1. Did Spring actually open a transaction for this call, and do the statements use **the same connection/DataSource**?
2. On the target DBMS, does `ALTER TABLE` trigger an **implicit commit** or participate in the transaction?
3. Does the exception cause the transaction manager to attempt a rollback, and at that moment which changes were **already committed** by the DBMS?
4. If operations happen on another connection, a separate migration executor, or an async task, which transaction owns them?

For instance, running on MySQL, `ALTER TABLE` implicitly committing can confirm the preceding update before the exception is even thrown; Spring calling rollback afterward **cannot undo already-committed changes**. On PostgreSQL, many standard DDL commands can roll back with the transaction in the right context.

`@Transactional` is an application-layer transaction management mechanism; it **does not alter SQL command semantics governed by the DBMS**. Whether the call went through the transaction proxy, which propagation applies, and whether the driver routes all commands into the intended transaction must still be verified.

## 10. Verification Process Before Putting DDL or Admin Commands in a Transactional Flow

### Step 1: List every exact command and its purpose

Do not write vaguely "modifies schema." Specify:

- Exact full SQL and variant, e.g., `CREATE INDEX` vs. `CREATE INDEX CONCURRENTLY`.
- DBMS, version, storage engine, and relevant configuration.
- Whether the command runs from application code, SQL script, migration tool, admin job, or DBA.
- Desired outcome if the command **succeeds**, **fails**, **times out**, or loses its connection midway.

### Step 2: Trace the real transaction boundaries

Mark the start, possible commit points, which connection each statement runs on, and which steps have effects outside the DB:

```text
Connection 1:
  BEGIN
  UPDATE ...          [A: expected uncommitted]
  DDL / ADMIN ...     [B: implicit commit? rejected? rollbackable?]
  INSERT ...          [C: which transaction?]
  ROLLBACK            [D: how much of A, B, C is actually undone?]

Connection 2:
  SELECT ...          [At what moment is A observable?]
```

Do not rely solely on `BEGIN` at the top of the snippet or `ROLLBACK` at the bottom. If the DDL already caused an implicit commit, the "original transaction" may no longer exist at that point.

### Step 3: Check official product-specific documentation

Look up topics in the DBMS's official manual such as **implicit commit statements**, **transactional DDL**, **statements disallowed in transaction blocks**, **autocommit**, **lock behavior**, and **DDL recovery**.

Specific questions include:

| Question to ask | Why does it matter? |
|---|---|
| Does this command implicitly commit **before** running? | Prior DML may lose rollback capability. |
| Does the command implicitly commit **after** running? | The DDL may be confirmed as its own unit. |
| If the command fails, can prior DML still be committed? | Cannot infer solely from an exception catch branch. |
| When run inside a transaction, does the DBMS reject or allow it? | Migrations can fail right at deployment. |
| Can the DDL effect itself roll back? | Absence of implicit commit can still leave non-rollbackable effects. |
| Which locks does the command acquire, and for how long? | Can block traffic even if the change is eventually rolled back. |
| Does the operation affect only the current session or the whole system? | Changes can outlive the transaction or affect the connection pool. |
| What happens after a crash, restart, or failover? | DDL crash recovery differs from application-level rollback. |

### Step 4: Test in an isolated environment using two connections

Set up a schema/table **solely for testing**—never use business tables holding important data. A transparent experiment consists of:

1. On **connection A**, create baseline data for comparison.
2. Start a new transaction on A and write an uncommitted **marker row**.
3. Run the exact DDL or administrative command to verify.
4. On **connection B**, read the marker row under appropriate isolation to see whether it **already committed**.
5. On A, execute `ROLLBACK` or trigger a controlled error.
6. On B, re-read the marker row and inspect the schema; record whether the outcome depends on the error type.
7. If the command acquires locks, add another test transaction to observe **lock waits/timeouts** without impacting production services.

You must **read from another connection** because a transaction can see its own uncommitted changes. Reading back only on A before rollback does not prove whether an implicit commit occurred.

Sample observation template:

```text
A: BEGIN
A: INSERT marker(42)
A: <command to verify>
B: SELECT marker(42)  -> visible / not visible?
A: ROLLBACK
B: SELECT marker(42)  -> still there / gone?
B: inspect DDL object -> exists / does not exist?
```

Experiment results are valid only for the **exact DBMS, version, connection mode, command, and configuration tested**. When upgrading the DBMS or changing migration tools, re-verify any assumptions that could be affected.

### Step 5: Inspect the migration framework's execution path

Migration tools such as Flyway or Liquibase can group multiple statements into one transaction **when the DBMS and operations allow it**, and also offer non-transactional execution options. Behavior depends on tool version, database support, migration contents, and configuration.

Therefore confirm:

- Does the tool wrap an entire migration in a transaction by default?
- Does any DDL inside the migration cause an implicit commit?
- Does the migration mix transactional and non-transactional commands, and does the tool permit that?
- On a mid-migration failure, what does the migration history table record and what is the **actual schema/data state**?
- How will a partially applied migration be repaired: restore, controlled continuation, or follow-up migration?

A history row saying "migration failed" is not enough to conclude all earlier operations rolled back.

### Step 6: Design recoverability

Before running DDL/admin commands that may commit independently, prepare:

- A **backup and restore** plan matching the risk level; application rollback does not replace data recovery.
- A deployment order tolerant of old and new application versions coexisting during schema transitions.
- DML steps that are idempotent on re-run or track progress markers.
- Handling for partial success, timeouts, or client disconnects before receiving a result.
- Monitoring for lock waits, deadlocks, timeouts, migration duration, error logs, and DB object states.

Never test destructive table commands, server configuration changes, or privilege grants using a production account just to "see if it rolls back."

## 11. Combined Scenario: Modifying Both Data and Schema

Suppose a team deploys a new feature in two steps:

1. Update existing rows to populate a default state.
2. Add a `status` column to the table.

A script might be written as:

```sql
BEGIN;

UPDATE orders
SET note = 'migration-started'
WHERE note IS NULL;

ALTER TABLE orders
ADD COLUMN status VARCHAR(20);

ROLLBACK;
```

The author might expect `ROLLBACK` to act as an "abort entire migration if unsatisfied" switch. Yet outcomes differ across engines:

- **PostgreSQL:** for supported standard DDL, both the `note` update and adding `status` can roll back with the transaction.
- **MySQL:** `ALTER TABLE` usually triggers an implicit commit; the earlier `note` update may already be confirmed and the schema change is not undone by `ROLLBACK`.
- **Oracle:** DDL usually implicitly commits before executing; even if the DDL fails, prior DML changes may already be committed.
- **SQL Server:** many DDL commands are allowed in explicit transactions and can roll back, though the specific command and conditions must be verified.

This is why **one SQL script cannot be assumed to carry the same "rollback guarantee" across all databases**.

A safer deployment pattern typically **separates schema changes from request-serving business transactions**, using clear phases:

1. **Expand:** add schema elements in a backward-compatible way, minimizing service blocking.
2. **Backfill:** update data in controlled batches, where each batch is safely retryable on failure.
3. **Switch:** transition the application to the new schema once data meets preconditions.
4. **Contract:** remove old columns/constraints only after confirming no consumers depend on them.

This pattern does not make DDL transactional. It reduces lock duration, clarifies commit boundaries, and establishes a recovery plan when steps must commit separately.

## 12. Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| "Because `BEGIN` was issued, all SQL inside can roll back." | Verify for each command whether it implicitly commits, supports transactions, or has non-rollbackable effects. |
| "DDL always implicitly commits." | PostgreSQL, SQL Server, and SQLite support many transactional DDL forms; exceptions still exist. |
| "All PostgreSQL DDL runs inside a transaction." | `VACUUM`, `CREATE INDEX CONCURRENTLY`, `CREATE DATABASE`, and certain other commands have restrictions. |
| "MySQL 8 has atomic DDL, so `ROLLBACK` will undo `ALTER TABLE`." | Statement/crash-recovery atomic DDL does not mean transactional DDL inside a user transaction. |
| "If DDL throws an error, prior DML is guaranteed to roll back." | The DBMS may have implicitly committed **before attempting to run the DDL**. |
| "No implicit commit means everything rolls back." | `CREATE TEMPORARY TABLE` in MySQL is a counterexample. |
| "`TRUNCATE` is just a faster `DELETE`." | Transaction semantics, triggers, locks, storage deallocation, and other effects vary by DBMS. |
| "Spring's `@Transactional` guarantees rolling back all SQL and admin commands." | The framework manages transactions within supported limits; DBMS and connection semantics still govern the outcome. |
| "The command runs fast, so it won't affect other transactions." | DDL can wait on or hold schema/metadata locks, queuing up queries. |
| "Migration failed means the database remained untouched." | Inspect actual data, schema, transaction state, and migration history. |

## 13. Takeaways to Apply

When DDL or an administrative command appears mid-lifecycle, determine three boundaries:

**Commit boundary:** does any command automatically confirm the open transaction, and if an error occurs, what state is prior DML left in?

**Rollback boundary:** which structural, data, privilege, session-config, or administrative changes can genuinely be undone with the transaction?

**Impact boundary:** does the command affect only data inside the transaction, or also table locks, metadata, other sessions, replication, server config, or external systems?

**Practical rule:** verify the semantics of **the exact command on the exact DBMS and version**, test with two connections in an isolated environment, and record actual commit/rollback points. Only then can you decide whether to place DDL in a transaction, run standalone migrations, or split the workflow into safely recoverable steps.
