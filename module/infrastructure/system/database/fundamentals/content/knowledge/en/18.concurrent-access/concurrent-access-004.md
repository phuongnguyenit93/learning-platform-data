# Isolation Levels and Differences Between Standard Guarantees and Implementations

Two applications querying the same database can execute identical SQL yet observe different data states. In one system, each SELECT statement may read its own snapshot; in another, reads within the same transaction may share one snapshot. One DBMS uses range locks to block new rows matching a condition, another uses row versioning, and another aborts a transaction when it detects a conflict.

Therefore, isolation level names such as **READ COMMITTED**, **REPEATABLE READ**, or **SERIALIZABLE** are a starting point for understanding a database engine's guarantees, not a full specification of its internal algorithms. **The SQL standard defines minimum guarantees; each DBMS implements them through its own mechanisms and may provide additional non-standard levels or options.**

This lesson belongs to the **Concurrent Access** chapter of the **DATABASE_FUNDAMENTALS** course. It builds understanding of database management systems, transactions, locks and integrity constraints, SQL, concurrent access, indexes, and operational choices. Comparative examples focus on PostgreSQL, MySQL/InnoDB, Microsoft SQL Server, and Oracle Database; always verify your actual version, storage engine, and configuration before applying them.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the difference between **SQL standard isolation guarantees** and **DBMS implementation mechanisms**.
2. Identify dirty reads, non-repeatable reads, and phantom reads in execution schedules.
3. Understand why those three phenomena do not describe every concurrency anomaly; distinguish **serialization anomalies**, **lost updates**, and **write skew**.
4. Compare the behavior of PostgreSQL, MySQL/InnoDB, Microsoft SQL Server, and Oracle Database across common isolation levels.
5. Distinguish **snapshot isolation**, **statement-level snapshots**, **transaction-level snapshots**, row locks, range locks, and predicate locking.
6. Explain additional options such as SQL Server RCSI/SNAPSHOT and PostgreSQL Serializable Snapshot Isolation.
7. Read configurations, write isolation-level statements, and design multi-session experiments to verify behavior.
8. Select isolation levels and protection mechanisms matching business rules rather than inferring solely from level names.

## 2. What Does the SQL Standard Specify?

### 2.1. Three Classic Read Phenomena

The SQL standard describes isolation levels through phenomena that may or may not occur. Three read phenomena are commonly used to explain them:

**Dirty read – reading uncommitted data**

A transaction reads a change that another transaction has not committed yet. If the writing transaction rolls back, the read data never became committed state.

~~~text
T1: UPDATE account SET balance = 0 WHERE id = 1
T2: SELECT balance FROM account WHERE id = 1  -- sees 0
T1: ROLLBACK
~~~

**Non-repeatable read – re-reading the same row yields a different value**

A transaction reads a row; another transaction updates and commits that row; the first transaction reads the same row again and sees the new value.

~~~text
T1: SELECT status FROM orders WHERE id = 10  -- PENDING
T2: UPDATE orders SET status = 'PAID' WHERE id = 10
T2: COMMIT
T1: SELECT status FROM orders WHERE id = 10  -- PAID
~~~

**Phantom read – the set of rows matching a condition changes**

A transaction runs a query with a condition; another transaction inserts or deletes rows, changing that query's result; the first transaction re-runs the query and sees a different set of rows.

~~~text
T1: SELECT * FROM orders WHERE status = 'PENDING'  -- 5 rows
T2: INSERT INTO orders(id, status) VALUES (99, 'PENDING')
T2: COMMIT
T1: SELECT * FROM orders WHERE status = 'PENDING'  -- 6 rows
~~~

A phantom does not have to be solely an inserted row; any concurrent change altering the result set satisfying a condition relates to this phenomenon.

### 2.2. Standard Guarantees Table

The four classic SQL isolation levels have the following minimum guarantees:

| Isolation Level | Dirty Read | Non-Repeatable Read | Phantom Read |
|---|---|---|---|
| **READ UNCOMMITTED** | Possible | Possible | Possible |
| **READ COMMITTED** | No | Possible | Possible |
| **REPEATABLE READ** | No | No | Possible |
| **SERIALIZABLE** | No | No | No |

Reading the table:

- **READ UNCOMMITTED** does not prevent the three read phenomena above.
- **READ COMMITTED** guarantees not reading uncommitted data, though subsequent reads may see newly committed changes.
- **REPEATABLE READ** guarantees read values do not change in the standard non-repeatable read sense, yet the standard still permits phantoms.
- **SERIALIZABLE** requires the outcome of committed transactions to be equivalent to some valid serial execution order.

This is a **standard guarantees table**, not a table describing the locking or snapshot algorithm of any concrete DBMS.

### 2.3. "Does Not Occur" Does Not Mean "The DBMS Must Use One Specific Algorithm"

For instance, the standard requires READ COMMITTED not to read uncommitted data. A DBMS may satisfy this by:

- Holding appropriate read locks until the read completes;
- Reading committed versions via MVCC;
- Combining multiple mechanisms depending on statement type.

Two implementations can have very different performance and lock-wait impacts while still meeting the same isolation level guarantee.

Likewise, SERIALIZABLE is a guarantee about transaction outcomes, not a requirement that every DBMS lock entire tables or run transactions one at a time. One engine may use range locks; another uses read/write dependency tracking and aborts conflicting transactions.

### 2.4. The Three Classic Phenomena Do Not Cover Every Anomaly

Do not use the dirty/non-repeatable/phantom table alone to conclude every write flow is safe. Other critical situations:

| Anomaly | Meaning | Why the Three-Phenomena Table Is Not Enough |
|---|---|---|
| **Lost update** | One update overwrites another update's result. | Depends on how the application reads-then-writes and row update rules. |
| **Read skew** | A transaction reads related rows at inconsistent points in time. | Can occur even when each individual read has no dirty read. |
| **Write skew** | Transactions read the same condition and modify different rows, together breaking a shared invariant. | Does not necessarily involve two transactions writing the same row. |
| **Serialization anomaly** | The outcome of committed transactions is not equivalent to any serial order. | Broader concept than the three read phenomena. |

A write skew example: an on-call rule requires at least one doctor on duty. Two transactions both see A and B on duty; T1 takes A off duty, T2 takes B off duty. If they update two different rows and both commit, the shared rule is violated. A stable snapshot does not automatically prevent all write skew.

## 3. Why Do Same-Named Levels Have Different Implementations?

### 3.1. Isolation Level and Concurrency Control Are Two Distinct Layers

**Isolation level** describes what a transaction is allowed to observe and which execution schedules the DBMS must prevent. **Concurrency control** is the concrete mechanism used to achieve that guarantee.

Common mechanisms:

- **Lock-based concurrency control:** transactions acquire read/write locks; other transactions may have to wait.
- **MVCC (Multi-Version Concurrency Control):** stores multiple row versions; queries read versions matching a snapshot.
- **Snapshot isolation:** reads in a transaction see a consistent snapshot at a point in time; this mechanism can still allow write skew without sufficient dependency checks.
- **Key-range/gap/next-key locks:** lock index key ranges, not only existing rows, to prevent inserts creating phantoms in locked ranges.
- **Predicate/SIREAD locks and conflict detection:** track read data and read/write dependencies to detect non-serializable schedules.
- **Optimistic conflict detection:** lets transactions proceed and rejects commit or update when a conflict is detected.

### 3.2. Statement-Level Snapshot vs. Transaction-Level Snapshot

Two ways of organizing snapshots produce noticeably different effects:

| Snapshot Type | When Taken | Effect on Re-Reads |
|---|---|---|
| **Statement-level snapshot** | Each query acquires a new snapshot. | Two SELECTs in the same transaction can see changes committed between them. |
| **Transaction-level snapshot** | The transaction keeps a snapshot established at its first read/write or start, per DBMS. | Subsequent SELECTs keep seeing the same snapshot state even if other transactions commit. |

A stable snapshot aids consistent reads, yet **is not automatically synonymous with serializable**. Two transactions can read the same snapshot and write different rows, creating write skew.

### 3.3. Row Locks and Range Locks

Row locks protect specific records. However, if a rule depends on **all rows within a range**, locking existing rows may not suffice: another transaction can still insert a new row matching the condition.

Example:

~~~sql
SELECT *
FROM reservations
WHERE room_id = 7
  AND start_time < TIMESTAMP '2026-12-20 12:00:00'
  AND end_time > TIMESTAMP '2026-12-20 10:00:00';
~~~

If the application must ensure no two room bookings overlap in time, locking only the currently found rows may not stop another transaction from inserting a new booking into an empty gap. Some DBMSs use index range locks or predicate mechanisms; other designs use exclusion constraints, a representative row to lock, or different data structures.

## 4. Comparing Four Popular DBMSs

### 4.1. Overview Table

The table below summarizes typical behaviors of **PostgreSQL**, **MySQL with InnoDB**, **Microsoft SQL Server**, and **Oracle Database**. These follow product documentation; configuration, version, and statement type can alter details.

| DBMS | Common Default | Typical Read Mechanism | Key Points to Note |
|---|---|---|---|
| **PostgreSQL** | READ COMMITTED | MVCC; new snapshot per statement in READ COMMITTED. | READ UNCOMMITTED is handled as READ COMMITTED; REPEATABLE READ prevents phantoms yet allows serialization anomalies; SERIALIZABLE uses SSI. |
| **MySQL / InnoDB** | REPEATABLE READ | MVCC consistent reads combined with write locks; plain SELECT snapshot in RR is set at the first consistent read. | Locking range reads use gap/next-key locks in RR; READ COMMITTED takes a fresh snapshot per consistent read and generally reduces gap locking. |
| **SQL Server** | READ COMMITTED | Defaults to shared locks; row versioning can be enabled via READ_COMMITTED_SNAPSHOT. | SNAPSHOT is an extra level requiring a database option; SERIALIZABLE uses key-range locks. |
| **Oracle Database** | READ COMMITTED | MVCC/read consistency; each query reads a snapshot as of statement start. | Does not provide READ UNCOMMITTED or REPEATABLE READ as separate levels; SERIALIZABLE uses transaction snapshots and may raise ORA-08177 on write conflicts. |

### 4.2. Never Treat a "Default" as an Immutable Product Property

Defaults can change depending on:

- Storage engine (e.g., MySQL InnoDB vs. other engines).
- Version or managed cloud service.
- Database-level, session-level, or transaction-level configuration.
- Connection pools and isolation commands issued by the application.
- Whether row versioning or snapshot options are enabled.

Therefore, before concluding which level your application runs at, inspect the configuration **on the actual connection and transaction**, rather than just reading config files or installation docs.

## 5. PostgreSQL: READ COMMITTED, Snapshot Isolation, and SSI

### 5.1. READ COMMITTED Is the Default

In PostgreSQL, READ COMMITTED gives each statement its own snapshot:

- A SELECT sees only changes committed before that SELECT begins.
- It does not see uncommitted changes from other transactions.
- Two consecutive SELECTs in the same transaction can see different committed data.

Example:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT status
FROM orders
WHERE order_id = 10;

-- Another session updates and COMMITs here.

SELECT status
FROM orders
WHERE order_id = 10;

COMMIT;
~~~

If another session committed between the two SELECTs, the second read can see the new status.

### 5.2. READ UNCOMMITTED Maps to READ COMMITTED

PostgreSQL accepts the statement:

~~~sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;
-- ...
COMMIT;
~~~

However, PostgreSQL **does not perform dirty reads**. READ UNCOMMITTED is handled identically to READ COMMITTED. Therefore, do not infer that changing the level name causes PostgreSQL to read uncommitted versions.

### 5.3. REPEATABLE READ Uses a Stable Snapshot

PostgreSQL REPEATABLE READ uses a stable snapshot for the transaction. Subsequent SELECT statements view the same snapshot, avoiding non-repeatable reads and phantom reads within the transaction.

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';

-- Another session inserts a PENDING order and COMMITs.

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';
-- Still sees the count per the initial snapshot.

COMMIT;
~~~

This is **stronger than SQL REPEATABLE READ's minimum**, which still allows phantom reads. Yet PostgreSQL REPEATABLE READ is snapshot isolation and **does not eliminate all serialization anomalies**. For example, write skew across two different rows can still occur.

If a transaction tries to update a row modified by another transaction after its snapshot was established, PostgreSQL may raise a serialization error; the application must roll back and re-run the entire transaction.

### 5.4. SERIALIZABLE Uses Serializable Snapshot Isolation

PostgreSQL implements SERIALIZABLE via **Serializable Snapshot Isolation (SSI)**:

- Transactions still read from snapshots instead of locking every read row.
- The system tracks read/write dependencies capable of producing non-serializable schedules.
- A transaction may be aborted with a serialization failure to prevent invalid outcomes.
- Predicate/SIREAD locks track conflicts; they do not behave like ordinary blocking write locks.

The common serialization failure SQLSTATE is 40001. The application must retry **the entire transaction**, with limits and control over side effects outside the database.

### 5.5. PostgreSQL Summary

| Level | Read Snapshot | Dirty Read | Phantoms Within Transaction | Serialization Anomaly |
|---|---|---|---|---|
| READ UNCOMMITTED | Per statement, like READ COMMITTED | No | Possible | Possible |
| READ COMMITTED | Per statement | No | Possible between statements | Possible |
| REPEATABLE READ | Stable per transaction | No | No in PostgreSQL | Possible |
| SERIALIZABLE | Stable per transaction + SSI checks | No | No | Prevented by potentially aborting a transaction |

## 6. MySQL InnoDB: Consistent Reads and Next-Key Locks

### 6.1. REPEATABLE READ Is InnoDB's Default

With InnoDB:

- Plain, nonlocking SELECT statements (consistent nonlocking reads) read from a snapshot.
- In REPEATABLE READ, the snapshot for consistent reads is established by the first consistent read in the transaction.
- Subsequent nonlocking SELECTs in the transaction share the same read view.
- Writes and locking reads follow separate locking rules.

Example:

~~~sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT status
FROM orders
WHERE order_id = 10;

-- Another session updates and COMMITs.

SELECT status
FROM orders
WHERE order_id = 10;
-- Plain consistent read continues seeing the old snapshot.

COMMIT;
~~~

### 6.2. READ COMMITTED Takes a Fresh Snapshot for Each Consistent Read

In InnoDB READ COMMITTED, each consistent read takes a fresh snapshot, even within the same transaction. Thus, later reads can see changes committed between statements.

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
START TRANSACTION;

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';

-- Another session INSERTs a PENDING order and COMMITs.

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';
-- Can see the new row.

COMMIT;
~~~

### 6.3. Gap Locks and Next-Key Locks

A crucial point in InnoDB is distinguishing **plain consistent reads** from **locking reads**:

- A `SELECT ... FOR UPDATE` or `FOR SHARE`, or an UPDATE/DELETE, can lock the scanned index range.
- In REPEATABLE READ, InnoDB uses **gap locks** or **next-key locks** for certain range queries, preventing other transactions from inserting into the locked gap.
- For unique-index searches with a unique condition, InnoDB may lock only the found index record without locking the gap before it.

Example:

~~~sql
START TRANSACTION;

SELECT *
FROM reservations
WHERE room_id = 7
  AND start_time >= '2026-12-20 10:00:00'
  AND start_time <  '2026-12-20 12:00:00'
FOR UPDATE;

-- The transaction holds locks until COMMIT/ROLLBACK.
COMMIT;
~~~

Actual locking depends on indexes and the range scanned by the execution plan. Without an appropriate index, the locked region can be wider than expected. Never assume adding FOR UPDATE always locks just one row; check indexes and query plans.

### 6.4. READ COMMITTED Changes Gap Lock Usage

In InnoDB READ COMMITTED, gap locking is disabled for most ordinary searches; exceptions include foreign-key checks and duplicate-key checks. Consequently, inserts into gaps can occur while another transaction locks matching records, and phantoms can appear.

This can reduce lock contention, yet alters range-query behavior. Selecting this level requires reviewing all assumptions about range locking and business uniqueness.

### 6.5. READ UNCOMMITTED and SERIALIZABLE

- In READ UNCOMMITTED, nonlocking SELECTs can read uncommitted versions; this is a dirty read.
- In SERIALIZABLE, if autocommit is disabled, InnoDB converts plain SELECTs into shared-lock locking reads. If autocommit is enabled, a standalone SELECT can run as a read-only transaction and be handled as a consistent read.

This illustrates why you cannot look only at an isolation level name while ignoring **autocommit, statement type, and engine**.

### 6.6. InnoDB Summary

| Level | Plain Consistent SELECT | Locking Read / Range DML | Key Points |
|---|---|---|---|
| READ UNCOMMITTED | Can read uncommitted versions. | DML still needs write locks. | Do not use when dirty reads are unacceptable. |
| READ COMMITTED | Fresh snapshot per read. | Less gap locking; exceptions for FK/duplicate checks. | Phantoms can occur. |
| REPEATABLE READ | Same snapshot from first consistent read. | Gap/next-key locks over scanned range. | InnoDB default; plain reads and locking reads can see different states. |
| SERIALIZABLE | With autocommit off, plain SELECT becomes shared locking read. | Stronger locking. | Watch autocommit and transaction boundaries. |

## 7. Microsoft SQL Server: Locking, RCSI, SNAPSHOT, and Key-Range Locks

### 7.1. Default READ COMMITTED Has Two Execution Modes

SQL Server uses READ COMMITTED as its default. Read behavior depends on the database option READ_COMMITTED_SNAPSHOT:

**When READ_COMMITTED_SNAPSHOT = OFF**

- Default reads rely on shared locks.
- Read locks are held according to level and resource rules; they can block writers or cause readers to wait for writers.
- This prevents dirty reads while still permitting non-repeatable reads and phantoms.

**When READ_COMMITTED_SNAPSHOT = ON (RCSI)**

- Each statement reads a consistent snapshot as of when the statement begins.
- Reads use row versioning instead of shared locks to protect against concurrent updates.
- RCSI is still **READ COMMITTED**, not transaction-level SNAPSHOT.

RCSI is enabled by default on Azure SQL Database; traditional on-premises SQL Server and Azure SQL Managed Instance often differ in defaults. Always check the configuration of your actual database.

### 7.2. SNAPSHOT Is an Additional Level

SQL Server provides a SNAPSHOT isolation level beyond the four classic levels. The database option ALLOW_SNAPSHOT_ISOLATION must be enabled before transactions can use it.

SNAPSHOT provides transaction-level read consistency:

- Reads in the transaction see data versions committed before the transaction started.
- Readers generally do not block writers and writers generally do not block readers merely for snapshot reads.
- If two transactions update the same row in a conflicting way, one transaction can receive a snapshot update conflict error.
- Snapshot isolation **does not equal SERIALIZABLE**; invariants spanning multiple different rows still require write-skew analysis.

Two easily confused options:

| Option | Effect |
|---|---|
| READ_COMMITTED_SNAPSHOT = ON | READ COMMITTED uses snapshots at **each statement**. |
| ALLOW_SNAPSHOT_ISOLATION = ON | Lets applications select the **transaction-level SNAPSHOT** level. |

### 7.3. REPEATABLE READ Holds Read Locks on Read Rows

In SQL Server REPEATABLE READ, shared locks on read rows are held until the transaction ends. This prevents other transactions from updating or deleting the read rows.

However, this level **does not lock the entire key range of the condition**. Another transaction can still insert a new row matching the search condition, creating a phantom.

### 7.4. SERIALIZABLE Uses Key-Range Locks

SQL Server SERIALIZABLE uses **key-range locks** to protect the key range matching search conditions, preventing other transactions from inserting new key values into that range until the transaction finishes.

Example:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT *
FROM reservations
WHERE room_id = 7
  AND start_time >= '2026-12-20T10:00:00'
  AND start_time <  '2026-12-20T12:00:00';

-- Another transaction cannot insert a key inside
-- the protected range until the transaction finishes.
COMMIT TRANSACTION;
~~~

Key-range locks can reduce concurrency and increase wait/deadlock probability. Lock coverage depends on conditions and indexes; missing proper indexes can make range protection much costlier.

### 7.5. SQL Server Summary

| Mode/Level | Read Behavior | Phantom Protection | Configuration / Characteristics |
|---|---|---|---|
| READ UNCOMMITTED | Can read uncommitted data; similar to NOLOCK in read effect. | No. | Allows dirty reads. |
| READ COMMITTED, RCSI OFF | Shared locks. | No full range protection across statements. | Traditional SQL Server default. |
| READ COMMITTED, RCSI ON | Row versioning, statement-level snapshot. | Does not retain one snapshot for whole transaction. | Requires database option enabled. |
| REPEATABLE READ | Holds shared locks on read rows. | No; new rows matching predicate can still appear. | Read locks persist until end of transaction. |
| SNAPSHOT | Row versioning, transaction-level snapshot. | Reads see a stable snapshot. | Extra level; requires ALLOW_SNAPSHOT_ISOLATION. |
| SERIALIZABLE | Lock-based with key-range locks. | Yes. | Range locks can reduce concurrency. |

## 8. Oracle Database: Statement Consistency and Transaction Consistency

### 8.1. Two Primary Transaction Isolation Levels

Oracle Database provides two transaction isolation levels:

- READ COMMITTED is the default.
- SERIALIZABLE provides transaction-level read consistency.

Oracle **does not offer READ UNCOMMITTED** because it does not allow dirty reads, and **does not offer REPEATABLE READ as a separate level**. For a transaction-stable snapshot, applications use SERIALIZABLE or READ ONLY transactions as needed.

### 8.2. READ COMMITTED: Query-Level Snapshot

Each query in an Oracle READ COMMITTED transaction sees only data committed before that query started. A query never sees changes committed mid-execution of that same query.

However, a second query in the same transaction can see changes committed after the first query. This is statement-level read consistency.

### 8.3. SERIALIZABLE: Transaction-Level Snapshot and ORA-08177

Oracle SERIALIZABLE lets queries in a transaction see a data snapshot as of when the transaction started. If a transaction attempts to update a row already modified and committed by another transaction after the current transaction began, Oracle can raise:

~~~text
ORA-08177: can't serialize access for this transaction
~~~

Applications must handle this error with a retry or conflict-reporting policy.

### 8.4. Nonlocking Reads Do Not Protect Every Business Invariant

Oracle does not hold read locks on every row simply because a transaction read them, even under SERIALIZABLE. Therefore, if an application checks a multi-table rule itself and then writes data based on read results, do not assume the read rows cannot change before the transaction ends.

For example, table `on_call(doctor_id, is_on_call)` has two doctors A and B on duty. T1 and T2 both read two doctors on duty; T1 updates A to `FALSE`, while T2 updates B to `FALSE`. Since the two transactions modify different rows, there is no direct write-lock conflict on the same row. The application must not assume that reading both rows locked them to protect the rule "always keep at least one doctor on duty."

To enforce cross-row rules, use appropriate constraints, lock a representative row, use `SELECT ... FOR UPDATE` on a shared control resource, or redesign the model. **Do not treat setting SERIALIZABLE as a replacement for all application-checked business constraints.**

### 8.5. Oracle Syntax Example

Setting the level for a transaction must happen at the start of the transaction:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';

-- Subsequent read/write operations

COMMIT;
~~~

Or use `ALTER SESSION SET ISOLATION_LEVEL = SERIALIZABLE` to configure transactions in the session as needed. Session syntax and state must be carefully managed in connection pools.

### 8.6. Oracle Summary

| Mode | Snapshot Scope | Characteristics |
|---|---|---|
| READ COMMITTED | Each query | Default; no dirty reads; later queries can see newer commits. |
| SERIALIZABLE | Whole transaction | Transaction snapshot; can hit ORA-08177 on conflicting row updates. |
| READ ONLY | Whole transaction | Read-only, useful for consistent reports; not a fifth level in the four standard SQL levels. |

## 9. Placing DBMSs Side-by-Side on the Same Scenarios

### 9.1. Two SELECTs in the Same Transaction

Scenario: T1 reads balance; T2 updates and commits; T1 reads again.

| DBMS and Mode | Can T1 See the New Value in the Second SELECT? |
|---|---|
| PostgreSQL READ COMMITTED | Yes; each statement has a fresh snapshot. |
| PostgreSQL REPEATABLE READ | No; the transaction retains a stable snapshot. |
| MySQL/InnoDB READ COMMITTED | Yes; each consistent read takes a new snapshot. |
| MySQL/InnoDB REPEATABLE READ | Plain consistent reads usually do not; uses snapshot from first consistent read. |
| SQL Server READ COMMITTED, RCSI OFF | Possible; each read uses locks and does not keep one snapshot for the whole transaction. |
| SQL Server READ COMMITTED, RCSI ON | Yes; fresh snapshot per statement. |
| SQL Server SNAPSHOT | No; snapshot is stable per transaction. |
| Oracle READ COMMITTED | Yes; each query gets its own snapshot. |
| Oracle SERIALIZABLE | No; transaction reads snapshot from start of transaction. |

### 9.2. A New Row Inserted Into the Read Range

T1 queries `status = 'PENDING'`; T2 inserts a PENDING order and commits; T1 re-runs the query.

| DBMS and Mode | Typical Read Behavior |
|---|---|
| PostgreSQL READ COMMITTED | Can see phantom in later SELECT. |
| PostgreSQL REPEATABLE READ | Does not see new row in transaction snapshot. |
| MySQL/InnoDB READ COMMITTED | New consistent read can see phantom. |
| MySQL/InnoDB REPEATABLE READ | Plain consistent read keeps snapshot; locking range read has gap/next-key locks over scanned range. |
| SQL Server READ COMMITTED | Can see phantom in later statement. |
| SQL Server REPEATABLE READ | Can see phantom because it locks read rows but not full ranges. |
| SQL Server SERIALIZABLE | Key-range locks prevent inserting rows into protected range. |
| Oracle READ COMMITTED | Later query can see committed row. |
| Oracle SERIALIZABLE | Transaction snapshot does not see new row. |

### 9.3. Two Transactions Modify Different Rows Yet Break a Shared Rule

T1 and T2 both read the condition "at least one staff member on call"; each turns off a different staff member's on-call status.

- PostgreSQL REPEATABLE READ can permit write skew; SERIALIZABLE SSI can abort one transaction.
- SQL Server SNAPSHOT can permit write skew when transactions modify different rows; SERIALIZABLE uses range locks to protect conditions.
- MySQL/InnoDB REPEATABLE READ depends on whether reads are consistent reads or locking reads; locking reads with suitable indexes/ranges can create range locks. You cannot infer from the level name alone.
- Oracle SERIALIZABLE provides a transaction snapshot yet does not lock every read-only row; cross-row rules need extra locking/constraints when checked in application logic.

**Conclusion:** when a business invariant spans multiple rows, test the exact read/write schedule and concrete DBMS mechanism. Never extrapolate PostgreSQL test results to assume MySQL, SQL Server, or Oracle behave identically.

## 10. Configuration and Syntax by DBMS

### 10.1. PostgreSQL

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT current_setting('transaction_isolation');

COMMIT;
~~~

You can set the level per transaction using `BEGIN ISOLATION LEVEL ...` or `SET TRANSACTION ISOLATION LEVEL ...` before the first query/write statement. PostgreSQL does not allow changing isolation level after the transaction has executed a query or data operation.

### 10.2. MySQL / InnoDB

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
START TRANSACTION;

SELECT @@transaction_isolation;

COMMIT;
~~~

Can be set per session or globally depending on scope. Verify the table's engine: snapshot and gap/next-key lock descriptions here apply to **InnoDB**.

### 10.3. SQL Server

~~~sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
BEGIN TRANSACTION;

SELECT *
FROM orders
WHERE status = 'PENDING';

COMMIT TRANSACTION;
~~~

Check database options:

~~~sql
SELECT
    name,
    is_read_committed_snapshot_on,
    snapshot_isolation_state_desc
FROM sys.databases
WHERE name = DB_NAME();
~~~

Enabling row-versioning options is a database-level operation requiring appropriate permissions; evaluate application and operational impact before changing them.

### 10.4. Oracle Database

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';

COMMIT;
~~~

`SET TRANSACTION` must be the first statement of the transaction. Oracle supports only the isolation options documented for the product; do not copy `SET TRANSACTION ISOLATION LEVEL REPEATABLE READ` verbatim from other DBMSs into Oracle.

### 10.5. Configuration Must Be Checked at the Right Scope

An application using a connection pool may receive a connection whose session was configured earlier. If a request changes session isolation level without resetting it, subsequent requests may unexpectedly run at a different level.

Configuration checklist:

1. What is the server/database default isolation level?
2. Does the application override it at session or transaction level?
3. Does the connection pool reset session state when returning connections?
4. Are database options like RCSI or ALLOW_SNAPSHOT_ISOLATION enabled?
5. Do tables use the exact storage engine supporting the described mechanism?
6. Do all transactions begin and end properly?

## 11. Designing Experiments to Understand the Implementation Correctly

### 11.1. Never Test with a Single Session

Isolation is the behavior of **multiple interacting transactions**. Running a SELECT by itself never proves a system prevents dirty reads, phantoms, or write skew.

Each experiment needs:

- Two or more independent sessions connected to the same database.
- Pre-populated data with clear keys.
- Recorded interleaved order of operations.
- Notes on which session waited, committed/rolled back, or received an error.
- Data restoration after the experiment.

### 11.2. Minimum Test Matrix

| Test | Session 1 | Session 2 | What to Observe |
|---|---|---|---|
| Dirty read | Update without committing. | SELECT same row. | Is the uncommitted value visible? |
| Non-repeatable read | SELECT a row twice. | UPDATE and COMMIT between reads. | Does the second read see the new value? |
| Phantom read | SELECT by predicate twice. | INSERT matching row and COMMIT. | Does the result set gain a row? |
| Lost update | Read value then update. | Also read and update row. | Is either update overwritten? |
| Write skew | Both read a multi-row invariant. | Modify different rows from the same decision. | Do both commit and break the invariant? |
| Lock wait | Lock a row. | Update/lock the same row. | Does it wait, time out, or error? |

### 11.3. Record Both Results and Plans

When results differ from expectations, do not rush to conclude the DBMS is "non-compliant." Check:

- The actual isolation level of each session.
- Whether RCSI/SNAPSHOT or engine options are enabled.
- Whether SELECT is a consistent read or a locking read.
- Whether autocommit is enabled or disabled.
- Whether statements belong to the same transaction.
- Whether indexes and execution plans alter lock scope.
- Whether a transaction actually committed or rolled back/aborted due to timeout, deadlock, or serialization failure.

## 12. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "With the same name REPEATABLE READ, all DBMSs behave identically." | The standard defines minimum guarantees; implementations can be stronger or use different mechanisms. |
| "Standard REPEATABLE READ prevents phantoms." | Under the SQL phenomena table, this level can still allow phantoms; PostgreSQL and some snapshot implementations are stronger. |
| "Having a transaction snapshot guarantees serializability." | Snapshot isolation can still allow write skew. |
| "No dirty reads means never reading old data." | A valid snapshot may intentionally show an older committed version. That is not a dirty read. |
| "SERIALIZABLE always locks every read row." | PostgreSQL SSI tracks dependencies; Oracle does not hold read locks on all rows; SQL Server and InnoDB have their own locking mechanisms. |
| "SELECT FOR UPDATE locks rows that do not exist yet." | Row locks do not automatically guard gaps; understand your DBMS's gap/next-key/key-range/predicate mechanisms. |
| "SQL Server READ COMMITTED always uses locks." | With RCSI enabled, READ COMMITTED uses row versioning for per-statement snapshots. |
| "SQL Server SNAPSHOT and SERIALIZABLE are the same." | SNAPSHOT is an extra transaction-level snapshot level; SERIALIZABLE uses key-range locking to prevent phantoms. |
| "MySQL always has REPEATABLE READ." | The referenced default is InnoDB; other engines and configurations may differ. |
| "Oracle supports all four SQL levels." | Oracle provides READ COMMITTED and SERIALIZABLE; there is no separate READ UNCOMMITTED or REPEATABLE READ level. |
| "Setting SERIALIZABLE means no retries needed." | Several DBMSs abort transactions when conflicts occur; applications must handle errors per product. |
| "Isolation replaces UNIQUE/CHECK/FOREIGN KEY." | Constraints protect data invariants; isolation coordinates concurrent transactions. Both layers complement each other. |

## 13. Choosing the Right Isolation Level and Mechanism

### 13.1. Decision Workflow

~~~mermaid
flowchart TD
    A["Identify business invariants"] --> B{"Rule confined to one row?"}
    B -->|Yes| C["Prefer constraints or atomic UPDATE"]
    B -->|No| D["Analyze involved rows and predicates"]
    C --> E{"Can multiple transactions conflict?"}
    D --> E
    E -->|Negligible| F["READ COMMITTED may suffice"]
    E -->|Yes| G{"Need stable snapshot or prevent phantom/write skew?"}
    G -->|Stable snapshot| H["Evaluate REPEATABLE READ / SNAPSHOT"]
    G -->|Serial equivalence| I["Evaluate SERIALIZABLE or range locking"]
    H --> J["Test against target DBMS and config"]
    I --> J
    F --> J
    J --> K["Design retries, observability, and load tests"]
~~~

### 13.2. Questions Before Choosing

1. Which invariants must always hold: uniqueness, non-negative stock, at least one person on call, or no overlapping time bookings?
2. Can the rule be expressed via PRIMARY KEY, UNIQUE, CHECK, FOREIGN KEY, or specialized constraints?
3. Does the application need a consistent snapshot within **one statement** or **the whole transaction**?
4. Are there predicate queries that must prevent phantoms or range inserts?
5. Is there write-skew risk from transactions updating different rows?
6. Does the target DBMS use snapshots, row locks, range locks, or SSI?
7. On conflict, does the DBMS wait, raise an error, or abort the transaction?
8. Does the application handle full-transaction retries, idempotency, and external side effects?
9. Has the isolation level been tested with multiple sessions and representative data?
10. Have lock wait times, deadlocks, serialization failures, throughput, and tail latency been measured?

### 13.3. Practical Guidelines

- Start with READ COMMITTED when it matches requirements and write atomic statements; it is the default in PostgreSQL, traditional SQL Server, and Oracle.
- For InnoDB, know that REPEATABLE READ is the default, and distinguish plain consistent reads from locking reads.
- Use snapshot transactions when stable reads within a transaction are required, yet check for write skew and cross-row rules.
- Use SERIALIZABLE when serial equivalence of committed transactions is required and the application handles retries.
- Use range locks or representative row locks when a specific range must be protected and lock ordering can be proven.
- Keep transactions short; do not wait on users or call external services while holding locks.
- Enforce constraints in the DBMS rather than running a prior SELECT and assuming data stayed unchanged.

## 14. Official References

The comparison tables in this lesson are based on the product documentation below. When deploying, consult the documentation matching your **exact running version and configuration**:

1. [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): describes READ COMMITTED, REPEATABLE READ, SERIALIZABLE, snapshots, and serialization failures.
2. [PostgreSQL – SET TRANSACTION](https://www.postgresql.org/docs/current/sql-set-transaction.html): syntax and scope for setting isolation levels.
3. [MySQL 8.4 – InnoDB Transaction Isolation Levels](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html): InnoDB defaults, consistent reads, gap/next-key locks, and autocommit.
4. [Microsoft SQL Server – SET TRANSACTION ISOLATION LEVEL](https://learn.microsoft.com/en-us/sql/t-sql/statements/set-transaction-isolation-level-transact-sql?view=sql-server-ver17): levels, READ_COMMITTED_SNAPSHOT, SNAPSHOT, and key-range locks.
5. [Microsoft SQL Server – Transaction Locking and Row Versioning Guide](https://learn.microsoft.com/en-us/sql/relational-databases/sql-server-transaction-locking-and-row-versioning-guide?view=sql-server-ver17): locking mechanisms and row versioning.
6. [Oracle – SQL Processing for Application Developers](https://docs.oracle.com/en/database/oracle/oracle-database/26/adfns/sql-processing-for-application-developers.html): Oracle-supported isolation levels, read consistency, and SERIALIZABLE.
7. [Oracle – SET TRANSACTION](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/SET-TRANSACTION.html): syntax for setting isolation levels and first-statement requirement.

## 15. Self-Check Exercises

### Question 1. Standard Guarantees

According to the SQL guarantee table, is REPEATABLE READ required to prevent phantom reads?

**Answer:** no. The SQL standard permits phantom reads at REPEATABLE READ. A DBMS may implement it more strongly—for instance, PostgreSQL keeps a transaction snapshot and prevents phantoms at this level.

### Question 2. PostgreSQL

Why does READ UNCOMMITTED in PostgreSQL not permit dirty reads?

**Answer:** PostgreSQL maps this level to READ COMMITTED; it does not provide dirty reads.

### Question 3. InnoDB

In InnoDB REPEATABLE READ, why should you not assume plain SELECT and `SELECT ... FOR UPDATE` always see the same state?

**Answer:** plain SELECT is a snapshot-based consistent read; locking reads and DML use current state/locks for updating. MySQL warns that mixing these two read modes can cause a transaction to observe different states.

### Question 4. SQL Server

Distinguish READ_COMMITTED_SNAPSHOT from ALLOW_SNAPSHOT_ISOLATION.

**Answer:** RCSI makes READ COMMITTED use statement-level snapshots; ALLOW_SNAPSHOT_ISOLATION enables choosing the SNAPSHOT level with transaction-level snapshots.

### Question 5. Oracle

Can Oracle set READ UNCOMMITTED or REPEATABLE READ as distinct levels?

**Answer:** no. Oracle provides READ COMMITTED and SERIALIZABLE; READ ONLY transactions are a read-only mode with a transaction snapshot, not a fifth level in the four-level SQL table.

### Question 6. Snapshot and Serializable

One transaction reads two rows and updates one row; another transaction reads the same two rows and updates the other row. Why can snapshot isolation let both commit?

**Answer:** the transactions write different rows, so there is not necessarily a direct write conflict; however, the combined outcome can break a shared invariant. This is write skew and needs serializable isolation or suitable locking/constraints.

### Question 7. Range Locking

Why might locking existing rows fail to prevent phantoms?

**Answer:** another transaction can insert a new row into the value range matching the predicate. Range protection is needed, such as gap/next-key locks, key-range locks, predicate mechanisms, or a different design.

### Question 8. Two Reads

T1 runs two SELECTs in the same transaction; T2 commits a change in between. Which DBMSs in this lesson can show T1 the new value on the second SELECT under their default settings?

**Answer:** PostgreSQL READ COMMITTED, MySQL/InnoDB READ COMMITTED, Oracle READ COMMITTED; SQL Server READ COMMITTED can as well, though read mechanics depend on whether RCSI is on or off. InnoDB defaults to REPEATABLE READ and PostgreSQL defaults to READ COMMITTED, so defaults must be distinguished per DBMS.

### Question 9. Serialization Error

PostgreSQL SERIALIZABLE returns SQLSTATE 40001. What should the application do?

**Answer:** roll back and retry the entire transaction with bounds and backoff/jitter; never merely repeat the last statement or unconditionally repeat external side effects.

### Question 10. Choosing an Approach

A room-booking system must prevent two overlapping bookings. Is it enough to use READ COMMITTED and run a SELECT to check whether the room is free before INSERTing?

**Answer:** insufficient. Two transactions can both see the time slot free and both insert. You need constraints or range/predicate/serializable mechanisms suited to the DBMS and data model; test with two concurrent sessions.

### Question 11. Versioned Documentation

A development team migrates an application from MySQL/InnoDB to PostgreSQL while keeping the assumption "default is REPEATABLE READ." What is the risk?

**Answer:** PostgreSQL defaults to READ COMMITTED, whereas InnoDB defaults to REPEATABLE READ. Snapshot and locking behaviors differ; the team must check isolation levels and re-test concurrency.

### Question 12. Test Plan

Propose at least five items to record when comparing isolation across two DBMSs.

**Suggested answer:** version and engine; actual isolation level; snapshot/row-versioning options; autocommit and transaction boundaries; two-session schedule; locks/waits/errors; read results; execution plan/indexes; execution duration; retries and deadlocks.

## 16. Takeaways

1. **The SQL standard defines guarantees**, while the DBMS chooses implementation mechanisms. Identical isolation level names do not guarantee identical detailed behavior, defaults, or performance.
2. The standard table uses three phenomena—dirty read, non-repeatable read, and phantom read; it **does not fully cover** lost update, read skew, write skew, and all serialization anomalies.
3. PostgreSQL defaults to READ COMMITTED; READ UNCOMMITTED maps to READ COMMITTED; REPEATABLE READ uses a stable snapshot, prevents phantoms, yet still allows write skew; SERIALIZABLE uses SSI and may abort transactions.
4. MySQL/InnoDB defaults to REPEATABLE READ; plain consistent reads use snapshots, while locking reads/DML apply gap or next-key locks per conditions and indexes. READ COMMITTED takes a fresh snapshot per consistent read and reduces gap locking.
5. SQL Server READ COMMITTED can use shared locks or RCSI depending on configuration; SNAPSHOT is an extra transaction-level level; SERIALIZABLE uses key-range locks.
6. Oracle provides READ COMMITTED and SERIALIZABLE; it does not support READ UNCOMMITTED/REPEATABLE READ as separate levels. SERIALIZABLE uses transaction snapshots and can raise ORA-08177 on write conflicts.
7. **Snapshot isolation does not automatically equal serializable**. For multi-row rules, examine write skew and protect invariants using constraints, locks, or serializable isolation.
8. Before deploying, verify version, engine, database/session/transaction settings, test with multiple sessions, and measure lock waits, deadlocks, serialization failures, and throughput.
