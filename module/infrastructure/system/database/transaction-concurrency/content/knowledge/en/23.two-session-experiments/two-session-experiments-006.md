# Observing Snapshot Reads While Another Session Updates

When two database sessions access the same row concurrently, must the reading session wait for the writing session? The answer depends on the concurrency control mechanism, isolation level, and type of read statement.

With **MVCC (Multi-Version Concurrency Control)**, the database retains multiple versions of data so a query can read the version matching its snapshot without waiting for writers to finish in many cases. Another transaction can still update and commit a new version while the reader reads an older version.

This lab uses two MySQL InnoDB connections to observe:

- A consistent read continuing to see the old version while another session updates and commits.
- `READ COMMITTED` and `REPEATABLE READ` establishing snapshots at different times.
- A locking read reading current data and potentially returning a different result from a snapshot read within the same transaction.
- A locking read blocking a writer, whereas a plain MVCC `SELECT` typically does not block a writer.
- A snapshot read not automatically protecting a write decision based on stale data.

The goal is to directly observe two-session behavior and then relate it to how PostgreSQL and SQL Server implement versioned reads.

## 1. What Is a Snapshot Read?

A snapshot read reads data according to a **read view (logical snapshot)**. The read view determines which committed changes are visible at a given point in time.

Suppose a row has quantity 100:

~~~text
Time ---------------------------------------------------------->

Database:
    Version V1: quantity = 100
    Version V2: quantity = 80

Session A                         Session B
---------                         ---------
Begin transaction
Snapshot read V1 = 100

                                  UPDATE quantity = 80
                                  COMMIT

Re-read under snapshot
Still sees V1 = 100
~~~

Session B has committed the value 80. However, if Session A is using an older snapshot, a subsequent consistent read can still return 100.

This does not mean the database ignored B's commit. The database is faithfully enforcing the visibility rules of A's snapshot. Version 80 exists and is visible to newer snapshots or to a different type of read.

In InnoDB, older versions are reconstructed via undo information. When a transaction needs to read an older snapshot, InnoDB can reconstruct the appropriate version from prior changes. Old versions can only be purged once no active read view still needs them.

Snapshot reads typically prevent readers from waiting on writers solely because writers hold write locks on the same row. In exchange, readers may observe data older than the latest committed state.

## 2. Preparing the Experiment Data

Open two independent SQL windows connected to the same MySQL server and the same database. Label them:

- **Session A:** the session observing snapshots.
- **Session B:** the session updating data.

Run the setup once before starting the experiments:

~~~sql
DROP TABLE IF EXISTS snapshot_lab;

CREATE TABLE snapshot_lab (
    id INT NOT NULL PRIMARY KEY,
    quantity INT NOT NULL,
    version_no INT NOT NULL DEFAULT 0
) ENGINE = InnoDB;

INSERT INTO snapshot_lab (id, quantity, version_no)
VALUES (1, 100, 0);
~~~

Check the initial data:

~~~sql
SELECT *
FROM snapshot_lab
WHERE id = 1;
~~~

Result:

| id | quantity | version_no |
|---:|---:|---:|
| 1 | 100 | 0 |

Ensure both sessions are connected to the right database. The examples below assume the table contains only the row `id = 1` and no other transaction is modifying it.

## 3. Experiment 1: REPEATABLE READ Retains the Snapshot Across the Transaction

InnoDB typically uses `REPEATABLE READ` as its default isolation level. At this level, consistent reads within the same transaction usually share the same read view.

### Step 1: Session A Starts a Transaction and Establishes a Snapshot

Run in Session A:

~~~sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;

START TRANSACTION;

SELECT quantity, version_no
FROM snapshot_lab
WHERE id = 1;
~~~

Result:

| quantity | version_no |
|---:|---:|
| 100 | 0 |

This is the transaction's first consistent read. Under InnoDB `REPEATABLE READ`, the read view for consistent reads is normally created at this first read. Subsequent consistent reads in the transaction continue using that snapshot.

Note: `START TRANSACTION` does not necessarily create the read view for consistent reads yet. If you need to establish the snapshot immediately upon starting the transaction, InnoDB supports `START TRANSACTION WITH CONSISTENT SNAPSHOT` under `REPEATABLE READ`.

### Step 2: Session B Updates and Commits

While Session A still has its transaction open, run in Session B:

~~~sql
START TRANSACTION;

UPDATE snapshot_lab
SET quantity = 80,
    version_no = version_no + 1
WHERE id = 1;

COMMIT;
~~~

Session B updates and commits successfully. Verify in Session B:

~~~sql
SELECT quantity, version_no
FROM snapshot_lab
WHERE id = 1;
~~~

Result:

| quantity | version_no |
|---:|---:|
| 80 | 1 |

The new value is committed. Session B did not have to wait for Session A to finish just because A executed a plain consistent-read `SELECT`.

### Step 3: Session A Re-Reads

Switch back to Session A and run the same `SELECT`:

~~~sql
SELECT quantity, version_no
FROM snapshot_lab
WHERE id = 1;
~~~

The result is still:

| quantity | version_no |
|---:|---:|
| 100 | 0 |

This is the central observation of the experiment: **Session A continues seeing the version from its old snapshot, even though Session B has committed a new version.**

Session A is not reading dirty data. It is reading version 100, which was committed and visible at the time its read view was created.

### Step 4: End Transaction A

~~~sql
COMMIT;
~~~

After A finishes, a new transaction creates a new consistent read view and can see `quantity = 80`.

~~~sql
START TRANSACTION;

SELECT quantity, version_no
FROM snapshot_lab
WHERE id = 1;

COMMIT;
~~~

Result:

| quantity | version_no |
|---:|---:|
| 80 | 1 |

The difference between the two results stems from when each snapshot was created.

## 4. Observing Concurrency: Readers Do Not Lock Writers During Consistent Reads

You can repeat the experiment above and observe wait times.

In Session A:

~~~sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;

START TRANSACTION;

SELECT quantity
FROM snapshot_lab
WHERE id = 1;
~~~

While A keeps its transaction open, Session B runs:

~~~sql
UPDATE snapshot_lab
SET quantity = quantity + 1
WHERE id = 1;
~~~

With a plain InnoDB consistent-read `SELECT`, B's `UPDATE` can normally complete without waiting for A to release a shared row lock, because A did not acquire a shared record lock just to read the row.

If B runs in autocommit mode, the `UPDATE` commits as soon as the statement finishes. If B is in an explicit transaction, run `COMMIT` to finish it.

Switch back to A:

~~~sql
SELECT quantity
FROM snapshot_lab
WHERE id = 1;
~~~

A still sees the value from its old snapshot. Only after A runs `COMMIT` and opens a new transaction does it read the newly updated value.

This is a primary benefit of MVCC: readers and writers can make progress concurrently in many scenarios. However, it does not mean every read is lock-free or unblockable. Metadata locks, locking reads, DDL, I/O, and other resources can still introduce waits.

## 5. Experiment 2: READ COMMITTED Creates a Fresh Snapshot per Statement

Under `READ COMMITTED`, each consistent read sees data committed before that statement began. Thus, two `SELECT`s in the same transaction can return different values if another transaction commits in between.

First, reset the data from a session with no open transaction:

~~~sql
UPDATE snapshot_lab
SET quantity = 100,
    version_no = 0
WHERE id = 1;
~~~

### Step 1: Session A's First Read

~~~sql
SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED;

START TRANSACTION;

SELECT quantity, version_no
FROM snapshot_lab
WHERE id = 1;
~~~

Result:

| quantity | version_no |
|---:|---:|
| 100 | 0 |

### Step 2: Session B Updates and Commits

~~~sql
START TRANSACTION;

UPDATE snapshot_lab
SET quantity = 80,
    version_no = version_no + 1
WHERE id = 1;

COMMIT;
~~~

### Step 3: Session A's Second Read

~~~sql
SELECT quantity, version_no
FROM snapshot_lab
WHERE id = 1;
~~~

Result:

| quantity | version_no |
|---:|---:|
| 80 | 1 |

Under `READ COMMITTED`, the second statement acquires a fresh read view and therefore sees Session B's commit. This differs from `REPEATABLE READ`, where consistent reads in the same transaction normally keep using the initial snapshot.

### Comparing the Two Isolation Levels in the Experiment

| Point in time | Session A at REPEATABLE READ | Session A at READ COMMITTED |
|---|---:|---:|
| First SELECT | 100 | 100 |
| Session B updates and commits | 80 in database | 80 in database |
| A's second SELECT | 100 | 80 |
| Transaction A ends, new transaction reads | 80 | 80 |

This table describes InnoDB consistent reads. Locking reads such as `FOR UPDATE` follow different rules and their behavior must not be inferred from this table.

## 6. When Is the Snapshot Created in InnoDB?

When the read view is created directly determines what data a transaction sees.

Under `REPEATABLE READ`, the read view for consistent reads is normally created at the first consistent read. `START TRANSACTION` and `SET TRANSACTION ISOLATION LEVEL` configure the transaction, but by themselves do not necessarily create a read view.

You can observe this with a variant of the experiment:

1. Session A begins a `REPEATABLE READ` transaction without running `SELECT` yet.
2. Session B updates `quantity` from 100 to 80 and commits.
3. Session A runs its first `SELECT`.
4. Session A sees 80 because its read view was created after B committed.

For example:

~~~sql
-- Session A
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

-- No consistent-read SELECT executed yet.
~~~

~~~sql
-- Session B
UPDATE snapshot_lab
SET quantity = 80
WHERE id = 1;
~~~

~~~sql
-- Session A
SELECT quantity
FROM snapshot_lab
WHERE id = 1;
~~~

The result is 80 if no other transaction modified the data.

You can request a consistent snapshot immediately at transaction start with:

~~~sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;

START TRANSACTION WITH CONSISTENT SNAPSHOT;

SELECT quantity
FROM snapshot_lab
WHERE id = 1;
~~~

When `WITH CONSISTENT SNAPSHOT` is used, the snapshot is established at transaction start time as supported by InnoDB. This option is meaningful for `REPEATABLE READ`; do not rely on it to alter the semantics of other isolation levels.

## 7. Consistent Reads and Locking Reads Can See Two Different Versions

InnoDB distinguishes two ways of reading:

- **Consistent read:** a plain `SELECT` using an MVCC snapshot.
- **Current read:** a locking read or write operation working on the latest version per engine rules and acquiring necessary locks.

Under `REPEATABLE READ`, a single transaction can perform both kinds of reads and observe two different versions.

### Experiment

Reset the data to its initial state:

~~~sql
UPDATE snapshot_lab
SET quantity = 100,
    version_no = 0
WHERE id = 1;
~~~

In Session A:

~~~sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;

START TRANSACTION;

-- Consistent read: establishes snapshot and reads 100.
SELECT quantity, version_no
FROM snapshot_lab
WHERE id = 1;
~~~

In Session B:

~~~sql
UPDATE snapshot_lab
SET quantity = 80,
    version_no = 1
WHERE id = 1;
~~~

Then Session B commits.

Switch back to Session A:

~~~sql
-- Consistent read continues using the old snapshot.
SELECT quantity, version_no
FROM snapshot_lab
WHERE id = 1;

-- Locking read reads the current version.
SELECT quantity, version_no
FROM snapshot_lab
WHERE id = 1
FOR UPDATE;
~~~

Under InnoDB `REPEATABLE READ`, the typical results are:

| Read statement in Session A | quantity | version_no | Read mode |
|---|---:|---:|---|
| Plain SELECT | 100 | 0 | Old snapshot |
| SELECT ... FOR UPDATE | 80 | 1 | Current read |

`FOR UPDATE` acquires locks on the selected data according to InnoDB rules. If another transaction holds a conflicting lock, the statement may have to wait.

Even after `FOR UPDATE` returns 80, a subsequent plain `SELECT` in the same transaction A can still see 100 because it continues using the previously created read view. This shows that snapshot reads and current reads are two separate visibility mechanisms.

End transaction A:

~~~sql
COMMIT;
~~~

Do not mix the two read modes without understanding engine semantics. If the application needs a write decision based on current data, use a locking read, a conditional `UPDATE`, or an appropriate concurrency strategy.

## 8. Experiment 3: Locking Reads Can Block Writers

The earlier experiment showed that a plain consistent read does not hold a shared row lock that makes writers wait. Now compare that with a locking read.

Reset data to `quantity = 100`.

In Session A:

~~~sql
START TRANSACTION;

SELECT quantity
FROM snapshot_lab
WHERE id = 1
FOR UPDATE;
~~~

A has requested an exclusive lock on the selected row.

In Session B:

~~~sql
START TRANSACTION;

UPDATE snapshot_lab
SET quantity = quantity - 10
WHERE id = 1;
~~~

B's `UPDATE` waits because A holds a conflicting lock on that row.

Switch back to Session A:

~~~sql
COMMIT;
~~~

After A commits and releases the lock, B's `UPDATE` can proceed and commit.

The final result is `quantity = 90` if no other operations intervened.

### Comparing the Two Experiments

| Session A | Session B updates same row | Typical InnoDB behavior |
|---|---|---|
| Plain MVCC SELECT | UPDATE | B can update and commit without waiting for a shared row lock from A |
| SELECT ... FOR UPDATE | UPDATE | B must wait for A's lock |
| UPDATE | UPDATE | Two writers can wait on each other for the same record |
| SELECT ... FOR SHARE | UPDATE | Writer may have to wait for A's shared lock |

This is why you should not add `FOR UPDATE` to every `SELECT`. Locking reads carry synchronization overhead and can reduce concurrency.

## 9. Snapshot Reads Do Not Mean Transactions Can Safely Write Based on Stale Data

A snapshot read protects the consistency of the data observed. It does not automatically guarantee that a business decision computed from an old snapshot remains valid at write time.

Suppose `quantity` starts at 10. Two requests both read 10:

- A wants to subtract 2, computing a new value of 8.
- B wants to subtract 3, computing a new value of 7.

If A and B write absolute values computed in the application, one update can overwrite the other.

~~~text
Session A                         Session B
---------                         ---------
Snapshot read: 10                 Snapshot read: 10
Compute new value: 8              Compute new value: 7
UPDATE quantity = 8
COMMIT
                                  UPDATE quantity = 7
                                  COMMIT
~~~

The final result can be 7 instead of 5. This is an application-level lost update.

A better approach for decrementing quantity is placing the calculation and guard into the same `UPDATE`:

~~~sql
UPDATE snapshot_lab
SET quantity = quantity - 2,
    version_no = version_no + 1
WHERE id = 1
  AND quantity >= 2;
~~~

The database performs the subtraction on the current value and checks the condition within the same statement. The application checks the affected row count to determine whether the operation succeeded.

If the application needs to protect an edit based on the exact version read, it can use optimistic locking:

~~~sql
UPDATE snapshot_lab
SET quantity = 8,
    version_no = version_no + 1
WHERE id = 1
  AND version_no = 0;
~~~

If another session has already incremented `version_no` to 1, the `UPDATE` matches nothing and affects 0 rows. The application must re-read, recompute, or report a conflict.

Snapshot reads and optimistic locking solve two different problems: snapshots determine which version is read; version conditions detect whether data changed before writing.

## 10. Phantom Reads Can Also Be Observed with Two Sessions

Snapshots do not apply only to a single row. They also apply to the result set of a range query.

Reset the table to a single row before running the experiment:

~~~sql
UPDATE snapshot_lab
SET quantity = 100,
    version_no = 0
WHERE id = 1;
~~~

Session A at `REPEATABLE READ`:

~~~sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT id, quantity
FROM snapshot_lab
WHERE id BETWEEN 1 AND 5;
~~~

Session B inserts a new row:

~~~sql
INSERT INTO snapshot_lab (id, quantity, version_no)
VALUES (2, 50, 0);
~~~

After B commits, Session A re-runs the query:

~~~sql
SELECT id, quantity
FROM snapshot_lab
WHERE id BETWEEN 1 AND 5;
~~~

With consistent reads under InnoDB `REPEATABLE READ`, A continues seeing the result from its initial snapshot and does not see row `id = 2` committed after the snapshot.

If A runs the same query in a new `READ COMMITTED` transaction, the statement can see the new row.

Seeing additional matching rows appear on a later read is called a phantom read. Gap locks and next-key locks play a role in locking reads and range writes; consistent reads using MVCC snapshots have different semantics.

Do not use this example to conclude that every `SELECT` under `REPEATABLE READ` locks gaps. A plain consistent-read `SELECT` and a `SELECT ... FOR UPDATE` have different locking behaviors.

## 11. Inspecting Versions and Locks in MySQL

During experiments, several diagnostic views can confirm active sessions and existing locks.

### 11.1. Inspecting Transactions and Sessions

~~~sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    trx_mysql_thread_id,
    trx_query
FROM information_schema.innodb_trx;
~~~

This query shows active InnoDB transactions, start times, and current SQL statements if any.

### 11.2. Viewing Held or Waiting Locks

MySQL 8 provides:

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

You can join this with `performance_schema.data_lock_waits` to see which transaction is blocking which.

In a plain consistent-read test, do not expect a shared row lock on the row merely because A ran `SELECT`. When using `FOR UPDATE`, you can observe locks granted on the relevant record or index.

Performance Schema table structure and access privileges depend on MySQL version and user permissions.

### 11.3. Viewing InnoDB Status

~~~sql
SHOW ENGINE INNODB STATUS;
~~~

The `TRANSACTIONS` section reports active transactions and certain lock details. The `LATEST DETECTED DEADLOCK` section is helpful when an experiment triggers a deadlock.

## 12. Snapshot Differences Across MySQL, PostgreSQL, and SQL Server

Identical isolation level names do not mean every database creates snapshots and handles locking reads the same way.

| Database/mode | Snapshot timing or read behavior | Important note |
|---|---|---|
| MySQL InnoDB REPEATABLE READ | Consistent read typically creates read view on first consistent read and reuses it across transaction | Locking read is a current read and can see the latest version |
| MySQL InnoDB READ COMMITTED | Each consistent read typically acquires a fresh statement-level snapshot | Two SELECTs in one transaction can observe different commits |
| PostgreSQL READ COMMITTED | Each statement sees a snapshot as of statement start | A later SELECT can see a just-committed transaction |
| PostgreSQL REPEATABLE READ | Transaction uses a stable snapshot taken at the first eligible statement | Locking read can fail with serialization failure if the row was modified by another transaction after the snapshot |
| SQL Server default READ COMMITTED | Typically uses shared locks during reads under traditional configuration | Not a snapshot read by default |
| SQL Server READ_COMMITTED_SNAPSHOT | Each statement reads row versions as of statement start | Reader–writer blocking is significantly reduced |
| SQL Server SNAPSHOT | Transaction reads row versions from a transaction-level snapshot | Requires `ALLOW_SNAPSHOT_ISOLATION` |

### PostgreSQL

Under `READ COMMITTED`, each statement has its own snapshot. If Session A reads 100 and Session B updates to 80 and commits, A's next `SELECT` can see 80.

Under `REPEATABLE READ`, PostgreSQL maintains a transaction-wide snapshot. However, locking reads like `SELECT FOR UPDATE` behave differently from InnoDB. If the target row was modified by another transaction after A's snapshot was taken, PostgreSQL can abort transaction A with a serialization failure instead of returning the newer version like InnoDB's current read.

### SQL Server

SQL Server does not default to MVCC snapshots for `READ COMMITTED` in all configurations. Under traditional configuration, shared locks are used during reads. If `READ_COMMITTED_SNAPSHOT` is enabled, `READ COMMITTED` switches to statement-level versioned reads.

`SNAPSHOT` is a separate isolation level requiring `ALLOW_SNAPSHOT_ISOLATION`. It provides transaction-level snapshots and enforces its own update-conflict rules.

When porting an experiment from MySQL to another database, check the actual database configuration and isolation semantics rather than merely translating SQL keywords.

## 13. Factors That Keep Old Snapshots Alive Too Long

Old snapshots must be supported by the database until the transaction ends. Long-running read transactions increase the cost of retaining old versions.

In InnoDB, undo records cannot be purged while a read view still needs older versions. Consequences can include:

- A longer history list.
- Increased purge work.
- Higher undo storage retention.
- Higher I/O pressure or version-reconstruction overhead under certain workloads.

In PostgreSQL, long-running snapshot transactions can prevent `VACUUM` from reclaiming old tuple versions that remain visible to those snapshots. This can contribute to table bloat and heavier vacuum work.

With SQL Server row versioning, long snapshot transactions force the version store to retain versions longer. Exact overhead depends on SQL Server configuration and version.

Therefore, while MVCC reduces blocking between readers and writers, it does not make long-lived read transactions free. Keep read transactions only as long as necessary and avoid leaving idle sessions with open transactions.

## 14. Common Mistakes When Running the Experiment

**Session B cannot update because it is blocked.**

Check whether Session A used `SELECT ... FOR UPDATE` or `FOR SHARE`. A plain consistent-read `SELECT` in InnoDB does not lock the row that way. Also check whether another transaction holds a lock or DDL/metadata lock.

**Session A reads the new value even under REPEATABLE READ.**

Verify whether A ran its first consistent read before B committed. If the snapshot was established after B's commit, A sees the new value. Also check whether the read statement was a plain `SELECT` or a locking/current read.

**Two SELECTs in the same transaction return different results.**

Check the isolation level, `SELECT` type, and storage engine. Under InnoDB `REPEATABLE READ`, two plain consistent reads normally use the same snapshot, whereas `SELECT ... FOR UPDATE` performs a current read. Under `READ COMMITTED`, each statement gets a new snapshot.

**Session A hangs when running FOR UPDATE.**

Another transaction may hold a conflicting lock. Inspect blocking transactions via Performance Schema and verify whether that transaction committed or rolled back.

**Unable to reproduce phantom insert behavior.**

Check whether you are using a consistent read or a locking read, the isolation level, indexes, and the query range. Snapshot reads may hide new rows without holding gap locks; InnoDB locking reads can use next-key/gap locks to protect ranges.

**Value is overwritten after reading an old snapshot.**

A snapshot only determines what data is visible. If the application writes an absolute value computed from stale data, it can overwrite newer commits. Use a conditional atomic `UPDATE`, optimistic version check, or locking read depending on business needs.

## 15. Complete Two-Session Experiment Workflow

Use the checklist below to repeat and record results:

### Test A — REPEATABLE READ

1. Set `quantity = 100`.
2. Session A sets isolation level `REPEATABLE READ`.
3. Session A runs `BEGIN` and first `SELECT`, recording 100.
4. Session B runs `UPDATE quantity = 80` and `COMMIT`.
5. Session B runs `SELECT`, confirming 80.
6. Session A re-runs `SELECT`, confirming it still sees 100.
7. Session A runs `COMMIT`.
8. Session A opens a new transaction and confirms 80.

### Test B — READ COMMITTED

1. Set `quantity = 100`.
2. Session A sets isolation level `READ COMMITTED`.
3. Session A runs `BEGIN` and `SELECT`, recording 100.
4. Session B runs `UPDATE quantity = 80` and `COMMIT`.
5. Session A re-runs `SELECT`, confirming 80.
6. Session A runs `COMMIT`.

### Test C — Locking Read

1. Set `quantity = 100`.
2. Session A runs `BEGIN` and `SELECT ... FOR UPDATE`.
3. Session B runs `UPDATE` on the same row and observes the wait state.
4. Session A runs `COMMIT`.
5. Session B resumes and commits.
6. Verify the final value.

### Test D — Snapshot Read vs. Current Read

1. Set `quantity = 100`.
2. Session A sets `REPEATABLE READ` and runs a plain `SELECT` to establish the snapshot.
3. Session B updates `quantity = 80` and commits.
4. Session A runs a plain `SELECT`, recording 100.
5. Session A runs `SELECT ... FOR UPDATE`, recording current value 80.
6. Session A runs a plain `SELECT` once more, observing the old snapshot.
7. Session A runs `COMMIT`.

Do not overlap multiple tests. Before each test, reset data to a known state and ensure transactions from the prior test have terminated in both sessions.

## 16. Extension Exercises

After completing the core experiments, vary one factor at a time and predict the outcome before running it.

### Exercise 1: Snapshot Created Before or After Commit?

Session A runs `BEGIN` without running `SELECT`. Session B updates and commits. Then A runs `SELECT`.

- Which version will A see under `REPEATABLE READ`?
- What changes if A uses `START TRANSACTION WITH CONSISTENT SNAPSHOT`?

### Exercise 2: Comparing Consistent Read with Current Read

A establishes a snapshot and reads 100. B updates to 80 and commits. A runs a plain `SELECT` and then `SELECT FOR UPDATE`.

- Why can the two `SELECT` statements return different results?
- After `FOR UPDATE`, does a subsequent plain `SELECT` change its snapshot?

### Exercise 3: Checking READ COMMITTED

A at `READ COMMITTED` reads twice; B commits between the two reads.

- Why do the two results differ?
- If A runs an aggregate `SELECT` instead of reading one row, how does the snapshot apply across the entire statement?

### Exercise 4: Testing an UPDATE Based on Stale Data

A reads `quantity = 100`. B updates `quantity = 80` and commits. A runs an `UPDATE` setting `quantity = 90` based on an application-side calculation.

- What is the final result?
- How does it differ if changed to `quantity = quantity - 10`?
- What does adding `version_no = 0` detect?

### Exercise 5: Comparing with PostgreSQL

Repeat the scenario where A reads a row under `REPEATABLE READ`, B updates and commits, and then A runs `SELECT FOR UPDATE`.

- Is the behavior identical to InnoDB?
- If SQLSTATE `40001` is returned, what must the application do?

## Conclusion

Snapshot reads allow a transaction to observe a consistent version of data while other transactions can still update and commit newer versions. Under InnoDB `REPEATABLE READ`, consistent reads within the same transaction typically use a single read view created at the first consistent read. Under `READ COMMITTED`, each consistent read takes a new snapshot, so a subsequent `SELECT` can see recently committed changes.

Always distinguish snapshot reads from locking/current reads. A plain MVCC `SELECT` typically does not block writers on the same row, whereas `SELECT FOR UPDATE` acquires locks and forces writers to wait. In InnoDB, those two read modes can even observe two different versions within the very same transaction.

Snapshots do not automatically protect write decisions derived from stale data. When safe updates are required, use conditional atomic `UPDATE`s, optimistic version checks, or locking reads matched to your business invariant. When running experiments on PostgreSQL or SQL Server, verify the engine's specific semantics and configuration because identical isolation level names do not guarantee identical behavior.
