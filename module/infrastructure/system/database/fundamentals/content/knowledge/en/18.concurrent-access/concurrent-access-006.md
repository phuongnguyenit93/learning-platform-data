# Multi-Version Concurrency Control (MVCC) and Snapshots: Visual Model

## Learning Objectives

After this lesson, learners can:

1. Explain **MVCC (Multi-Version Concurrency Control)** and why a DBMS maintains multiple logical versions of a row.
2. Describe a **snapshot** as a boundary determining which row versions a query is permitted to see.
3. Read row-version diagrams when `INSERT`, `UPDATE`, and `DELETE` transactions interleave.
4. Distinguish how PostgreSQL creates snapshots at `READ COMMITTED` and `REPEATABLE READ`.
5. Understand the conceptual roles of `xmin`, `xmax`, transaction state, and the `VACUUM` process that reclaims old versions.
6. Recognize MVCC's limits: it reduces read–write contention yet **does not eliminate all locks, write conflicts, or concurrency anomalies**.

This lesson belongs to the **Concurrent Access** chapter of the `DATABASE_FUNDAMENTALS` module. When multiple users read and update data simultaneously, the database system must manage versions so each query receives a consistent view without forcing every read to wait on every write.

Concrete examples in this lesson use **PostgreSQL**. MVCC is a family of techniques used by many DBMSs, though how versions are stored, snapshots determined, old versions reclaimed, and isolation levels implemented varies across engines.

## 1. Problem: Multiple Transactions Accessing One Row

Suppose an accounts table has one row:

| ma_tk | chu_tai_khoan | so_du |
| --- | --- | ---: |
| TK01 | Nguyen An | 1,000,000 |

During the same time window:

- Transaction **T1** is reading the balance to generate a report.
- Transaction **T2** updates the balance from 1,000,000 to 900,000.
- Transaction **T3** also needs to read the balance to verify another workflow.

If T1 reads right while T2 is modifying the row, the DBMS must decide:

- Does T1 see the old balance 1,000,000 or the new balance 900,000?
- Must T1 wait for T2 to finish?
- If T1 reads multiple rows or re-reads the same row, can the data change between reads?

One approach is locking the row to prevent others from reading or writing during the update. However, if every read query had to wait for writes and every write had to wait for reads, the system's ability to serve many concurrent transactions would drop.

**MVCC** solves part of this problem by maintaining multiple versions of data. A reading transaction can see a version matching its snapshot while another transaction creates a new version.

## 2. What Is MVCC?

**MVCC (Multi-Version Concurrency Control)** is a concurrency control mechanism in which the DBMS retains or manages **multiple logical versions of the same row** so read and write transactions can proceed concurrently under version visibility rules.

Instead of imagining a row as having only a single value always overwritten in place, picture that row as having a chain of versions:

```text
TK01:
  V1: so_du = 1,000,000
  V2: so_du =   900,000
  V3: so_du =   850,000
```

Each version is tagged with information about the transaction that created it and, depending on the DBMS, the transaction that ended its validity. A query's snapshot determines which version is considered valid from that viewpoint.

### 2.1. MVCC Does Not Mean Every Version Is Returned

If a row has three versions, a plain `SELECT` does not return all three versions. It returns **the version visible under the query's snapshot**.

For example:

- An older snapshot may see V1.
- A newer snapshot may see V2.
- After a subsequent update, an even newer snapshot may see V3.

Old versions may still need to stay around for some time so transactions reading via older snapshots do not lose the data they need to observe.

### 2.2. Key Benefits

- **Reads do not necessarily block writes:** a plain read query can read an older version while another transaction creates a new version.
- **Writes do not necessarily block reads:** a query with an appropriate snapshot can still read data committed before the snapshot.
- **Consistent view:** a query sees only versions matching snapshot rules, avoiding partial uncommitted changes.
- **Supports isolation levels:** the DBMS can use snapshots scoped to a single statement or an entire transaction to govern visible data.

MVCC is an important implementation mechanism, not a promise that all reads and writes are lock-free or never wait.

## 3. What Is a Snapshot?

A **snapshot** is a view of transaction state that the DBMS uses to decide **which transactions have finished, which are still running, and which row versions are visible**.

Imagine a camera capturing the logical state of the database at a defined moment. A query using that snapshot does not simply grab the latest value sitting in memory; it picks the version matching the snapshot's timing and visibility rules.

A snapshot is not necessarily a physical copy of the entire database. In PostgreSQL, it consists primarily of metadata about transaction IDs and transaction states used to evaluate row-version visibility.

### 3.1. Visual Model

Suppose the initial version V1 is committed:

```mermaid
flowchart LR
    A["V1<br/>so_du = 1,000,000<br/>committed"] --> B["T2 UPDATE<br/>creates V2"]
    B --> C["V2<br/>so_du = 900,000<br/>T2 uncommitted"]
    C --> D["T2 COMMIT"]
    D --> E["New snapshot<br/>sees V2"]
    A -.-> F["Old snapshot<br/>still sees V1"]
```

While T2 has not committed, another snapshot is not allowed to see T2's unconfirmed change. If T2 commits after T1's snapshot was created, the old snapshot can continue seeing V1.

### 3.2. At the Same Wall-Clock Time, Two Transactions Can See Different Values

| Transaction | Snapshot | Visible Version |
| --- | --- | --- |
| T1 starts reading before T2 commits | Old snapshot | V1 — 1,000,000 |
| T2 updates and commits | New snapshot after commit | V2 — 900,000 |
| T3 starts reading after T2 commits | New snapshot | V2 — 900,000 |

This is not inconsistent data. Two transactions are using **two valid viewpoints at two different snapshot boundaries**.

## 4. How Is a Row Version Created and Invalidated?

MVCC can be implemented in several ways. To understand intuitively, use this model:

- A version has a **creating transaction**.
- A version may have an **invalidating transaction**, such as an updating or deleting transaction.
- A snapshot checks the states of those transactions to decide whether the version is visible.

### 4.1. INSERT

When transaction T1 inserts a new row:

```text
T1: INSERT TK02, so_du = 500,000

Version V1 is created by T1.
```

- Transaction T1 sees its own change.
- Other transactions do not see T1's uncommitted row in ordinary snapshots.
- After T1 commits, snapshots taken afterward can see V1.
- If T1 rolls back, the new row never becomes committed data.

### 4.2. UPDATE

In PostgreSQL, an `UPDATE` typically creates a **new tuple version**. You can picture it as:

```text
Before UPDATE:
  V1: so_du = 1,000,000

T2 UPDATE so_du = 900,000:
  V1: marked invalidated by T2
  V2: new version created by T2, so_du = 900,000
```

After T2 commits:

- Older snapshots can still see V1.
- Newer snapshots can see V2.
- V1 is reclaimed only when no active snapshot still needs to see it and other cleanup conditions are met.

This is a logical model. Tuple storage details, HOT updates, transaction IDs, and complex locking cases are managed internally by the DBMS.

### 4.3. DELETE

In PostgreSQL, `DELETE` generally marks a row version as deleted by a transaction. The row is not necessarily removed physically right away:

```text
Before DELETE:
  V1: TK02, so_du = 500,000

T3 DELETE TK02:
  V1: marked invalidated by T3
```

- Older snapshots created before T3 commits can still see V1.
- Newer snapshots created after T3 commits will no longer treat V1 as an existing row.
- Later, cleanup mechanisms can reclaim the deleted version once no snapshot needs it.

### 4.4. Summary Table

| Operation | Logical Change | What Can an Old Snapshot See? | What Does a New Snapshot After Commit See? |
| --- | --- | --- | --- |
| `INSERT` | Creates a new version. | Does not see the new row. | Sees the new row. |
| `UPDATE` | Ends validity of old version, creates new version. | Sees the old version. | Sees the new version. |
| `DELETE` | Marks current version as deleted. | Can see the pre-delete version. | Does not see the deleted row. |

## 5. PostgreSQL: xmin and xmax Conceptually

PostgreSQL stores MVCC metadata inside tuples. Two fields are commonly mentioned:

- **`xmin`**: transaction ID of the transaction that created the tuple version.
- **`xmax`**: transaction ID associated with the transaction that deleted or superseded that version; this field can also be used for locking info and MultiXacts, so it cannot always be read as a simple deletion flag.

Snapshots use transaction states and transaction IDs to determine whether a tuple is visible.

### 5.1. Simplified Diagram

```text
Version V1:
  xmin = T1       -- transaction creating V1
  xmax = T2       -- transaction replacing/deleting V1 (if any)
  so_du = 1,000,000

Version V2:
  xmin = T2       -- transaction creating V2
  xmax = 0/no invalidating transaction
  so_du = 900,000
```

The diagram above is only an **introductory model**. PostgreSQL's `xmax` has multiple interpretations depending on tuple status and locking mechanisms; never conclude a row is definitely deleted merely because `xmax` is non-zero.

### 5.2. Observing Metadata in a Practice Environment

PostgreSQL lets you query system columns for observation:

```sql
SELECT
    ma_tk,
    so_du,
    xmin::text AS transaction_tao_phien_ban,
    xmax::text AS transaction_ket_thuc_hoac_khoa
FROM tai_khoan_mvcc
ORDER BY ma_tk;
```

These system columns are for diagnostics and learning. **Never use `xmin` or `xmax` as business keys**, application transaction IDs, or cross-system sync data. Transaction IDs have internal lifecycles and rules; they are not stable record identifiers.

## 6. READ COMMITTED and REPEATABLE READ: Different Snapshots

A key aspect of MVCC is **the scope at which snapshots are created**. In PostgreSQL, two common isolation levels behave differently:

| PostgreSQL Isolation Level | Snapshot Used | Effect When Re-Reading the Same Row |
| --- | --- | --- |
| `READ COMMITTED` (default) | Each ordinary statement gets a fresh snapshot at statement start. | A later statement can see changes committed since the previous statement. |
| `REPEATABLE READ` | One snapshot is kept stable for the transaction, established at the first non-transaction-control statement. | Subsequent reads continue seeing the same view, not new commits from other transactions after that snapshot. |

Isolation level names may match across DBMSs while implementation details differ. This section describes PostgreSQL behavior.

### 6.1. Preparing the Test Table

Run once in a test database:

```sql
CREATE TABLE tai_khoan_mvcc (
    ma_tk VARCHAR(20) PRIMARY KEY,
    so_du NUMERIC(14, 2) NOT NULL
        CHECK (so_du >= 0)
);

INSERT INTO tai_khoan_mvcc (ma_tk, so_du)
VALUES ('TK01', 1000000.00);
```

Open **two independent SQL windows**, called Session A and Session B. Both windows must connect to the same database and same table.

### 6.2. READ COMMITTED: Each Statement Gets a New Snapshot

**Session A**

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01';
-- Result: 1000000.00
```

Keep Session A's transaction open and switch to Session B:

**Session B**

```sql
BEGIN;

UPDATE tai_khoan_mvcc
SET so_du = 900000.00
WHERE ma_tk = 'TK01';

COMMIT;
```

Return to Session A and run **a new SELECT statement**:

**Session A**

```sql
SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01';
-- Result: 900000.00

COMMIT;
```

Because Session A uses `READ COMMITTED`, the second `SELECT` gets a fresh snapshot and sees Session B's committed update.

### 6.3. REPEATABLE READ: Keeping One Snapshot Across the Transaction

Continue with the current value 900000.00.

**Session A**

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01';
-- Result: 900000.00
```

After the first SELECT establishes Session A's snapshot, run in Session B:

**Session B**

```sql
BEGIN;

UPDATE tai_khoan_mvcc
SET so_du = 800000.00
WHERE ma_tk = 'TK01';

COMMIT;
```

Return to Session A and read again:

**Session A**

```sql
SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01';
-- Still sees 900000.00 in transaction A's snapshot.

COMMIT;
```

After Session A finishes, a new statement outside the transaction sees 800000.00.

**Key observation:** Session B committed 800000.00, yet Session A under `REPEATABLE READ` still reads version 900000.00 because A's snapshot stays stable. A neither reads B's uncommitted data nor switches to a new snapshot mid-transaction.

### 6.4. Two-Session Sequence Diagram

```mermaid
sequenceDiagram
    participant A as Session A (REPEATABLE READ)
    participant DB as PostgreSQL / MVCC
    participant B as Session B
    A->>DB: BEGIN REPEATABLE READ
    A->>DB: SELECT so_du
    DB-->>A: 900000 (snapshot A)
    B->>DB: UPDATE so_du = 800000
    B->>DB: COMMIT
    Note over DB: Version 900000 is retained for snapshot A
    A->>DB: Second SELECT so_du
    DB-->>A: 900000 (same snapshot)
    A->>DB: COMMIT
    A->>DB: SELECT in new transaction
    DB-->>A: 800000 (new snapshot)
```

## 7. UPDATE and DELETE Do Not Cause Old Snapshots to Lose Data

### 7.1. An Old Snapshot Reads the Pre-UPDATE Version

Scenario:

1. Session A starts `REPEATABLE READ`, reads balance 900000.
2. Session B updates balance to 800000 and commits.
3. Session A reads again within the same transaction.

Session A still sees version 900000. Version 800000 exists and is committed, yet **does not belong to A's snapshot view**.

### 7.2. An Old Snapshot Reads a Deleted Row

Similar scenario:

1. Session A creates a snapshot and reads row TK01.
2. Session B deletes TK01 and commits.
3. Session A reads again under the same snapshot.

Session A can still see the old version of TK01. A new transaction after B commits will not see that row.

### 7.3. Old Versions Are Not Kept Forever

The DBMS only needs to retain old versions **long enough for active snapshots that might need them**. Afterward, unneeded versions can be cleaned up to reclaim space.

Therefore, MVCC does not mean the database stores all versions indefinitely. It creates a requirement for version lifecycle management and cleanup of old data.

## 8. VACUUM and Dead Tuples in PostgreSQL

In PostgreSQL, `UPDATE` and `DELETE` typically leave behind older tuple versions no longer visible to newer snapshots. These versions are commonly called **dead tuples** when they are no longer needed for ordinary logical reads.

**VACUUM** helps reclaim or mark dead-tuple space for reuse while maintaining MVCC metadata.

### 8.1. Why Not Delete Old Versions Immediately When UPDATE Commits?

Suppose:

- Transaction A opened an old snapshot and needs to read V1.
- Transaction B updates V1 to V2 and commits.
- Transaction A is still active.

If the DBMS deleted V1 the moment B committed, A would lose the version its snapshot must see. Therefore, cleanup must wait until no active snapshot can possibly need V1.

### 8.2. Long-Running Transactions Can Delay Cleanup

A transaction left open too long—even without continuously running queries—can hold an old snapshot. When that happens:

- Some old versions must still be retained.
- `VACUUM` may not yet reclaim those tuples.
- Tables can accumulate more dead tuples, increasing disk usage and scan cost.
- Prolonged accumulation can degrade database performance and maintenance.

This is why you must avoid leaving transactions open unnecessarily, especially when applications open a transaction and wait for user interaction or external service calls.

### 8.3. Basic Observation and Maintenance

You can view estimated dead-tuple statistics:

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum
FROM pg_stat_user_tables
WHERE relname = 'tai_khoan_mvcc';
```

In a test environment, you can invoke:

```sql
VACUUM (ANALYZE) tai_khoan_mvcc;
```

`VACUUM (ANALYZE)` both helps reclaim eligible dead-tuple space and updates optimizer statistics. It does not automatically shrink the table file down to its minimum physical size.

`VACUUM FULL` is a different operation: it rewrites the table and requires a strong lock, so it should not be treated as a routine replacement for regular `VACUUM`.

## 9. Does MVCC Eliminate Locks?

**No.** MVCC lets many plain read queries proceed without waiting on uncommitted updates, yet the DBMS still needs locks to coordinate write conflicts and operations requiring row protection.

For example:

- Two transactions updating the same row may wait on each other.
- `SELECT ... FOR UPDATE` explicitly locks rows to protect a subsequent update decision.
- Unique constraints and foreign keys can cause waits when multiple transactions modify related data.
- DDL and certain maintenance operations can acquire table-level locks.
- Deadlocks can still happen when transactions hold different locks and wait on each other.

### 9.1. Plain SELECT vs. SELECT FOR UPDATE

Plain `SELECT`:

```sql
SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01';
```

In PostgreSQL, this query typically reads the version visible under its snapshot without taking row locks that block ordinary updates.

In contrast:

```sql
BEGIN;

SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01'
FOR UPDATE;

-- Execute business operation based on locked row.
COMMIT;
```

`FOR UPDATE` acquires an appropriate row lock. Other transactions attempting to update or take conflicting locks on the same row may wait. Use it when business logic must guard a row against concurrent changes; do not attach it indiscriminately to every read query.

### 9.2. MVCC Does Not Automatically Prevent Every Lost Update

If an application reads a value, computes externally outside the database, and writes back based on the old value, two users can still overwrite each other without proper control.

A safer way to update a balance deduction is expressing the condition directly in the statement:

```sql
UPDATE tai_khoan_mvcc
SET so_du = so_du - 100000.00
WHERE ma_tk = 'TK01'
  AND so_du >= 100000.00;
```

The application must check the number of updated rows. For more complex workflows, pick an appropriate isolation level, row lock, conditional update, or conflict detection mechanism. MVCC provides versioning and snapshots; it does not replace transaction design.

## 10. REPEATABLE READ Is Not SERIALIZABLE

In PostgreSQL, `REPEATABLE READ` provides a transaction-stable snapshot and prevents many read anomalies between statements. However, it can still allow **serialization anomalies** when multiple rows or mutually dependent conditions are involved.

`SERIALIZABLE` adds detection for interactions that would not produce an outcome equivalent to any serial execution order. PostgreSQL uses Serializable Snapshot Isolation (SSI); a transaction can be aborted with a serialization error and the application must retry the entire transaction when appropriate.

| PostgreSQL Isolation Level | Data View | Notes |
| --- | --- | --- |
| `READ COMMITTED` | Fresh snapshot per statement. | Can see data committed between two statements. |
| `REPEATABLE READ` | Stable snapshot for the transaction. | Can fail when updating a row already modified by another transaction after the snapshot. |
| `SERIALIZABLE` | Snapshot plus serializability conflict checking. | Can abort a transaction to prevent outcomes inconsistent with serial order. |

Names and guarantees can vary in other DBMSs. When porting applications across database systems, read the target DBMS documentation and re-test concurrent transactions.

### 10.1. Updating a Row Already Modified by Another Transaction

In PostgreSQL under `REPEATABLE READ`, if transaction A has established its snapshot and then transaction B updates and commits a row that A also tries to update, A can receive:

```text
ERROR: could not serialize access due to concurrent update
```

This protects snapshot consistency. The application must `ROLLBACK` and, when business logic allows, **retry the entire transaction** on a fresh snapshot; never merely re-run the `UPDATE` statement alone inside the errored transaction.

## 11. Hands-On Lab: Observing Snapshots with Two Sessions

The lab below brings together the core operations. Each part requires two independent connections to the same PostgreSQL database.

### Step 1 — Initialize Data

Run once:

```sql
DROP TABLE IF EXISTS mvcc_demo;

CREATE TABLE mvcc_demo (
    id INTEGER PRIMARY KEY,
    gia_tri TEXT NOT NULL
);

INSERT INTO mvcc_demo (id, gia_tri)
VALUES (1, 'phien-ban-V1');
```

### Step 2 — Old Snapshot Kept in Session A

**Session A**

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT id, gia_tri
FROM mvcc_demo
WHERE id = 1;
-- Sees: phien-ban-V1
```

### Step 3 — Session B Creates a New Version

**Session B**

```sql
BEGIN;

UPDATE mvcc_demo
SET gia_tri = 'phien-ban-V2'
WHERE id = 1;

COMMIT;
```

### Step 4 — Session A Reads Again

**Session A**

```sql
SELECT id, gia_tri
FROM mvcc_demo
WHERE id = 1;
-- Still sees: phien-ban-V1

COMMIT;
```

### Step 5 — A New Snapshot Sees Version V2

After A commits:

```sql
SELECT id, gia_tri
FROM mvcc_demo
WHERE id = 1;
-- Sees: phien-ban-V2
```

### Step 6 — Test with READ COMMITTED

Repeat the exercise with Session A:

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT gia_tri FROM mvcc_demo WHERE id = 1;
```

Then Session B updates and commits to `phien-ban-V3`. Return to Session A and run a new `SELECT`:

```sql
SELECT gia_tri FROM mvcc_demo WHERE id = 1;
-- Sees phien-ban-V3 because the new statement gets a new snapshot.

COMMIT;
```

Record your observed results. If Session B had not committed when the `SELECT` started, Session A would not see that unconfirmed version.

## 12. Common Misconceptions

**Misconception 1 — "MVCC means the database keeps every version forever."**  
No. Old versions only need to stay around while active snapshots or internal mechanisms still need them; VACUUM can clean up eligible versions.

**Misconception 2 — "A transaction always sees the latest value."**  
No. It sees the version matching its snapshot. In PostgreSQL `REPEATABLE READ`, the snapshot remains stable throughout the transaction.

**Misconception 3 — "READ COMMITTED creates a snapshot only once at BEGIN."**  
Not in PostgreSQL. Each ordinary statement gets a new snapshot.

**Misconception 4 — "REPEATABLE READ and SERIALIZABLE are identical."**  
No. `SERIALIZABLE` adds checks to prevent non-serializable outcomes; transactions can be aborted and need retries.

**Misconception 5 — "MVCC eliminates all locks."**  
No. Write conflicts, `FOR UPDATE`, constraints, and DDL still require locks or coordination mechanisms.

**Misconception 6 — "UPDATE edits the single version directly in place."**  
In PostgreSQL, `UPDATE` typically creates a new tuple version; the old version may be kept for active snapshots.

**Misconception 7 — "Non-zero xmax definitely means the row was deleted."**  
No. In PostgreSQL `xmax` can also relate to lock info or MultiXacts. Inspect tuple and transaction state rather than interpreting a single raw value alone.

**Misconception 8 — "VACUUM deletes all old data immediately."**  
No. Tuples can only be reclaimed when no snapshot still needs to see them; long-open transactions can delay cleanup.

**Misconception 9 — "Plain SELECT and SELECT FOR UPDATE are the same."**  
No. `FOR UPDATE` acquires row locks and can cause other transactions to wait.

**Misconception 10 — "With MVCC, lost updates are impossible."**  
No. Applications still must use appropriate update conditions, locks, isolation levels, and conflict handling.

## 13. Self-Check Exercises

**Question 1.** What is MVCC? Why does a DBMS need multiple versions of the same row?

*Suggested answer:* MVCC stands for Multi-Version Concurrency Control. Multiple versions allow reading transactions to pick versions matching their snapshots while other transactions create new versions, reducing certain read–write conflicts.

**Question 2.** Is a snapshot a physical copy of the entire database?

*Suggested answer:* No. In PostgreSQL, a snapshot is mainly transaction metadata used to determine which row versions are visible.

**Question 3.** T1 opened `REPEATABLE READ` and read balance 1,000,000. T2 updated it to 900,000 and committed. What does T1 see when reading again in the same transaction?

*Suggested answer:* T1 still sees 1,000,000 per its stable snapshot.

**Question 4.** Under PostgreSQL `READ COMMITTED`, can two SELECT statements in the same transaction see two different values?

*Suggested answer:* Yes. Each ordinary statement gets a fresh snapshot and can see commits that occurred between the two statements.

**Question 5.** In PostgreSQL, what does UPDATE typically do with the old version?

*Suggested answer:* It creates a new tuple version and marks the old version invalidated by the updating transaction; older snapshots may still need the old version.

**Question 6.** Should `xmin` and `xmax` be used as business primary keys?

*Suggested answer:* No. They are system metadata for MVCC, not stable record identifiers for applications.

**Question 7.** Why can a long-open transaction cause a table to accumulate dead tuples?

*Suggested answer:* Active old snapshots may still need old versions, preventing VACUUM from reclaiming them yet.

**Question 8.** Does MVCC make `SELECT ... FOR UPDATE` avoid row locks?

*Suggested answer:* No. `FOR UPDATE` actively acquires row locks and can make other transactions wait.

**Question 9.** If a `REPEATABLE READ` transaction tries to update a row that another transaction updated after its snapshot, what can happen in PostgreSQL?

*Suggested answer:* It can raise a serialization error due to concurrent update; the application must roll back and retry the entire transaction when appropriate.

**Question 10.** Does MVCC replace backups and disaster recovery?

*Suggested answer:* No. MVCC manages versions and visibility during concurrent transactions; backup/replication/recovery are separate operational mechanisms.

## Summary

**MVCC** lets a DBMS manage multiple logical versions of a row so reading and writing transactions can operate concurrently under visibility rules. A **snapshot** determines which version a query sees; hence two transactions at different snapshots can observe two different valid values for the same row.

In PostgreSQL, `READ COMMITTED` typically creates a fresh snapshot per statement, while `REPEATABLE READ` keeps a stable snapshot for the transaction. `xmin` and `xmax` are metadata illustrating tuple lifecycle; `VACUUM` reclaims old versions when no longer needed. MVCC reduces many read–write conflicts yet **does not eliminate locks, deadlocks, write conflicts, or the need to select the right isolation level**. Understanding the versioning and snapshot model helps developers predict query outcomes accurately when many transactions run concurrently.
