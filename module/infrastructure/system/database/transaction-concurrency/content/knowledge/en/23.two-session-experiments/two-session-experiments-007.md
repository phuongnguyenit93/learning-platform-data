# Comparing Plain SELECT vs. Locking SELECT

When two transactions access the same row concurrently, a plain `SELECT` and a locking `SELECT` observe data and affect other transactions in very different ways. A plain `SELECT` generally serves to read a consistent version; `SELECT ... FOR UPDATE` or an equivalent locking read both reads and requests a lock on the row to protect a subsequent update decision.

This difference is especially pronounced in MVCC-based databases. A plain snapshot query can read a committed version without waiting on a transaction holding a write lock. Conversely, a locking read typically waits for incompatible locks and then reads according to the locking-read semantics provided by the DBMS. Some DBMSs use shared locks by default for `SELECT` at `READ COMMITTED`; other configurations use row versioning. Therefore, you cannot conclude that every `SELECT` is lock-free or that every `SELECT` blocks writers.

This lesson uses two independent connection sessions for direct comparison: one reading, one updating; then reversing roles to observe blocking. Results must be interpreted alongside the specific DBMS, isolation level, autocommit setting, and statement type in use.

## 1. Two Types of SELECT Differ in Intent

### Plain SELECT: Reading Data Under Isolation Semantics

A statement such as:

```sql
SELECT balance
FROM accounts
WHERE id = 10;
```

only requests to read data. In an MVCC system, the database can return the version matching the transaction's snapshot. If another transaction is updating the row without having committed yet, the query can normally read the previously committed version rather than waiting for the writing transaction to finish.

In locking-based `READ COMMITTED` modes, the database may acquire a shared lock while reading to avoid uncommitted data, then release the lock when the statement finishes. In that case, a plain `SELECT` can briefly block writers. On SQL Server with `READ_COMMITTED_SNAPSHOT` enabled, that same `READ COMMITTED` isolation level switches plain reads to row versioning.

Thus, a plain `SELECT` does not have one uniform locking behavior across all engines or configurations.

### Locking SELECT: Reading and Requesting Row Protection

A locking read typically uses syntax such as:

```sql
SELECT balance
FROM accounts
WHERE id = 10
FOR UPDATE;
```

The intent is to acquire an update/exclusive lock on the selected row so the transaction can inspect and then modify the row without letting another transaction concurrently apply incompatible changes.

Some DBMSs also support shared locks:

```sql
SELECT balance
FROM accounts
WHERE id = 10
FOR SHARE;
```

A shared lock allows compatible locking readers to read concurrently, while typically making writers wait. `FOR UPDATE` typically conflicts with both other locking readers and writers on the same row. Exact clause names and compatibility matrices depend on the DBMS.

### Conceptual Comparison

| Characteristic | Plain `SELECT` | Locking `SELECT` |
|---|---|---|
| Goal | Read a version of data per isolation level | Read and acquire a lock on the selected resource |
| Can read an older committed version? | Yes in snapshot/MVCC models | Locking reads typically follow current-read semantics or fail on conflict; details depend on engine |
| Can block writers? | Yes or no, depending on engine/configuration | Typically can block writers on the locked resource |
| Can be blocked by writers? | Yes in locking-based reads or when needing other resources | Yes if an incompatible lock is already held |
| How long are locks typically held? | Possibly statement-only or no long-lived row lock needed | Usually until commit/rollback of the transaction; exceptions exist by engine |
| Suitable for | Reporting, normal reads, queries not reserving update rights | Read-then-update, claiming resources, checking conditions that must stay protected |

## 2. Preparing Data for Two-Session Experiments

Use a small table for easy observation. Adjust data types as needed for your DBMS:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(12, 2) NOT NULL
);

INSERT INTO accounts (id, balance)
VALUES (10, 1000.00);
```

Open two independent connections, called **Session A** and **Session B**. Do not run two query windows over the same connection if your SQL client reuses sessions.

Before testing, record:

- Database name and version.
- Isolation level of each session.
- Whether `autocommit` is enabled or disabled.
- Whether the engine/table type supports MVCC or row versioning.
- Whether statements use locking reads or special hints.

Ensure initial data is `balance = 1000.00`. After each experiment, end open transactions and restore the data so subsequent tests are unaffected.

## 3. Experiment A: Plain SELECT While Another Transaction Holds an Uncommitted UPDATE

This experiment answers: **must a plain read query wait for a transaction currently modifying the row?**

### Session A: Update Without Committing

```sql
BEGIN;

UPDATE accounts
SET balance = 900.00
WHERE id = 10;

-- Do not COMMIT or ROLLBACK yet.
```

Session A holds write ownership on row `id = 10`. The new value `900.00` is uncommitted.

### Session B: Run a Plain SELECT

```sql
SELECT balance
FROM accounts
WHERE id = 10;
```

Observed results may differ:

| Configuration/engine | Typical behavior of Session B |
|---|---|
| PostgreSQL at `READ COMMITTED` | Reads the previously committed version (`1000.00`) without waiting for A's write lock. |
| MySQL InnoDB consistent read at `READ COMMITTED` or `REPEATABLE READ` | Reads the snapshot-appropriate version (`1000.00` here), normally without waiting for A's write lock. |
| SQL Server traditional locking `READ COMMITTED` | May wait for a shared lock because A holds an exclusive lock; after A commits, B reads the new value. |
| SQL Server `READ_COMMITTED_SNAPSHOT ON` | Plain query reads the committed row version, normally returning `1000.00` without waiting on A. |

No single result applies to every database. What matters is observing whether B blocks and which version B receives.

### Session A Ends the Transaction

If B is waiting, run in Session A:

```sql
COMMIT;
```

or to test the rollback case:

```sql
ROLLBACK;
```

If A commits, the new value becomes `900.00`. If A rolls back, the change is discarded and the value remains `1000.00`. A snapshot query executed earlier may retain the old result inside the current transaction, depending on isolation level.

### Interpretation

If B returns `1000.00` while A is uncommitted, B read the prior committed version. That is not a dirty read: B did not see the uncommitted `900.00`.

If B waits until A finishes and then returns `900.00`, that behavior matches a normal read under locking-based `READ COMMITTED`. B did not read uncommitted data; it waited to obtain an allowed committed value once the lock was released.

## 4. Experiment B: Does a Plain SELECT Hold a Lock That Blocks UPDATE?

Experiment A showed how a writer holding a lock affects a reader. Experiment B reverses the order: the reader goes first, then the writer attempts an update.

### Session B: Open a Transaction and Perform a Plain Read

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE id = 10;

-- Keep transaction open, do not COMMIT yet.
```

### Session A: Attempt to Update the Same Row

```sql
UPDATE accounts
SET balance = balance - 50.00
WHERE id = 10;
```

The outcome depends on configuration:

- With PostgreSQL MVCC or plain MySQL InnoDB consistent reads, the `SELECT` does not hold a row lock blocking writers the way `FOR UPDATE` does; the `UPDATE` can normally proceed and acquire the write lock.
- With SQL Server locking-based `READ COMMITTED`, shared locks from a plain read are usually released when the statement completes. Thus, B keeping its transaction open does not necessarily make A wait.
- With SQL Server locking `REPEATABLE READ`, shared locks can be held until transaction end and block A from updating that row.
- With SQL Server `SNAPSHOT` or `READ_COMMITTED_SNAPSHOT`, plain reads use row versioning; writers are normally not blocked by shared row locks from that read query.

If the `UPDATE` succeeds while transaction B remains open, that shows the `SELECT` did not hold a writer-excluding lock in that configuration. If A waits, inspect the isolation level and read mode in use.

### End Session B

```sql
COMMIT;
```

If A was waiting on a shared lock, A can proceed after B commits. Do not take one result from SQL Server locking `REPEATABLE READ` and assume PostgreSQL or MySQL InnoDB also holds read locks until commit.

## 5. Experiment C: SELECT FOR UPDATE Followed by UPDATE in Another Session

This experiment clearly illustrates the purpose of a locking read: the reader proactively acquires a lock to protect the row while making a decision.

### Session A: Acquire an Update Lock

In PostgreSQL or MySQL InnoDB, you can use:

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE id = 10
FOR UPDATE;

-- Keep transaction open.
```

Session A has requested the corresponding write lock on the selected row. The lock is normally held until the transaction ends.

### Session B: Attempt to Update the Same Row

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 50.00
WHERE id = 10;
```

Session B typically must wait because A holds an incompatible lock. While B is waiting, switch back to Session A and finish:

```sql
COMMIT;
```

Once A commits and releases the lock, B can proceed with its update and commit. If A rolls back, B proceeds against the prior committed state.

### What to Observe?

- Blocking occurs at B's `UPDATE`, not at A's `SELECT`.
- B only resumes after A commits/rolls back or after a timeout/deadlock is resolved.
- If A holds its transaction open for a long time, B and other transactions must wait too.

This experiment shows that locking reads incur blocking cost. Use them when an update decision needs protection; do not put them on every query just to "read the latest data".

## 6. Experiment D: Does SELECT FOR UPDATE Read the Latest Version?

In many MVCC engines, a locking read is handled as a **current read** rather than a consistent snapshot read. It may have to wait for an in-progress writer and then lock the latest version allowed by the engine at the current isolation level.

Example in PostgreSQL at `READ COMMITTED`:

1. Session A updates the row without committing.
2. Session B runs `SELECT ... FOR UPDATE` on the same row and waits.
3. Session A commits.
4. Session B resumes, locks the updated row version, and returns the matching value after re-evaluating the query predicate.

Under `REPEATABLE READ` or `SERIALIZABLE`, if the row changed after Session B's snapshot, the DBMS may return a serialization error instead of silently moving to the newer version. You must roll back and start a new transaction upon receiving that error.

In MySQL InnoDB, locking reads such as `FOR UPDATE`/`FOR SHARE` are current reads; plain consistent reads use snapshots. This distinction is vital when a transaction runs at `REPEATABLE READ`: a plain `SELECT` may still see an old snapshot, whereas a locking read can see current data according to InnoDB locking rules.

Do not mechanically apply one engine's conclusions to another engine. Check documentation on current reads, snapshot reads, locking reads, and post-wait behavior for your exact database version.

## 7. Plain SELECT and Locking SELECT in PostgreSQL

PostgreSQL uses MVCC for plain read queries. At `READ COMMITTED`, each statement reads a snapshot established when the statement starts. A plain query does not need to acquire row-level locks just to read.

Common locking clauses:

| Clause | General meaning |
|---|---|
| `FOR UPDATE` | Acquires strong locks on selected rows, conflicting with updates/deletes and incompatible locking reads. |
| `FOR NO KEY UPDATE` | Weaker update lock than `FOR UPDATE` when referenced key columns are unchanged; still blocks incompatible updates/deletes. |
| `FOR SHARE` | Acquires shared locks on rows, permitting compatible locking readers while blocking some updates/deletes. |
| `FOR KEY SHARE` | Lighter lock primarily protecting referenced key values from modification/deletion per PostgreSQL lock compatibility rules. |

Example:

```sql
BEGIN;

SELECT id, balance
FROM accounts
WHERE id = 10
FOR UPDATE;

UPDATE accounts
SET balance = balance - 50
WHERE id = 10;

COMMIT;
```

`SELECT FOR UPDATE` does not block a plain snapshot `SELECT` the way it blocks a writer. A plain reader can still read the committed version matching its snapshot while transaction A holds the row lock.

At `READ COMMITTED`, if a locking statement has to wait on an updater, PostgreSQL can lock the newer version after the updater commits and re-evaluate the `WHERE` condition against that version. At `REPEATABLE READ`/`SERIALIZABLE`, a change after the snapshot can cause the statement to fail with a serialization error.

`NOWAIT` makes the locking read error immediately if the lock cannot be acquired right away; `SKIP LOCKED` skips currently locked rows. Example:

```sql
SELECT id
FROM jobs
WHERE status = 'READY'
ORDER BY id
FOR UPDATE SKIP LOCKED
LIMIT 1;
```

This is a useful pattern for multiple workers claiming distinct jobs. `SKIP LOCKED` intentionally omits locked rows, so it is unsuitable for computing totals or validating an entire dataset.

## 8. Plain SELECT and Locking Read in MySQL InnoDB

InnoDB combines MVCC with row-level locking. A plain `SELECT` is a consistent nonlocking read at isolation levels that support snapshots. At `REPEATABLE READ`, consistent reads in a transaction typically reuse the snapshot established at the first read; at `READ COMMITTED`, each consistent read takes a fresh statement-level snapshot.

Locking reads:

```sql
SELECT *
FROM accounts
WHERE id = 10
FOR UPDATE;
```

```sql
SELECT *
FROM accounts
WHERE id = 10
FOR SHARE;
```

`FOR UPDATE` acquires exclusive locks on the index records scanned by the query; `FOR SHARE` acquires shared locks. The lock scope can include record locks, gap locks, or next-key locks depending on the predicate, index, and isolation level. Consequently, a range locking read can block inserts into an index range even when the new row does not exist yet.

Example of a range query:

```sql
START TRANSACTION;

SELECT id, balance
FROM accounts
WHERE id BETWEEN 10 AND 20
FOR UPDATE;
```

Under InnoDB `REPEATABLE READ`, next-key locks can protect records and gaps within the scanned index range. When the query uses an appropriate index, the locked range is typically narrower; if an index is missing or the optimizer chooses a broader scan, the locked range may be larger than expected.

In autocommit mode, a locking read does not hold locks across a multi-step flow if the statement ends its transaction immediately upon completion. To read and then update under the same protection, open an explicit transaction, run the locking read, check, update, and then commit.

## 9. Plain SELECT and Locking in SQL Server

SQL Server does not use `SELECT ... FOR UPDATE` syntax. Read behavior depends on the isolation level and database row-versioning options.

### READ COMMITTED with Locking

When `READ_COMMITTED_SNAPSHOT` is off, traditional `READ COMMITTED` uses shared locks to prevent dirty reads. Shared locks for a plain read are usually held only for the duration of the statement and released when the statement finishes. Thus, an open transaction does not necessarily keep shared row locks after a `SELECT` completes.

### READ_COMMITTED_SNAPSHOT

When enabled:

```sql
ALTER DATABASE YourDatabase
SET READ_COMMITTED_SNAPSHOT ON;
```

Plain `READ COMMITTED` queries use row versioning to read statement-level consistent versions instead of acquiring shared row locks to read. Writers still require write locks; readers normally do not block writers via shared-lock blocking.

Changing database options requires appropriate privileges and operational evaluation before enabling. This is not a command to run casually in production.

### UPDLOCK and HOLDLOCK

To read a row with intent to update, SQL Server can use table hints:

```sql
BEGIN TRANSACTION;

SELECT balance
FROM dbo.accounts WITH (UPDLOCK)
WHERE id = 10;

UPDATE dbo.accounts
SET balance = balance - 50
WHERE id = 10;

COMMIT TRANSACTION;
```

`UPDLOCK` requests an update lock during the read and normally holds it until transaction end. It helps reduce conversion deadlocks when multiple transactions read and then seek to update the same row.

`HOLDLOCK` requests `SERIALIZABLE`-equivalent semantics for that table reference within the statement, holding necessary range locks until transaction end. Combining hints must match the invariant being protected; do not add `HOLDLOCK` to every query because it can widen blocking scopes.

`ROWLOCK` is only a hint requesting preference for row locks; it does not strictly guarantee the engine will use only row locks. SQL Server may choose page/table locks or escalate locks based on internal conditions.

## 10. Lock Scope: Returned Rows vs. Non-Existent Rows

A locking read usually protects the rows or index ranges accessed by the execution plan. It does not automatically protect every business condition expressed in the query.

For example:

```sql
SELECT id
FROM reservations
WHERE event_id = 100
  AND seat_no = 'A10'
FOR UPDATE;
```

If row `A10` does not exist yet, a plain row lock cannot lock a non-existent row. Another transaction can still insert that row unless the engine/isolation level uses appropriate range/gap/predicate locks or a unique constraint enforces exclusivity.

If the invariant is "each seat can only be booked once", you should have:

```sql
ALTER TABLE reservations
ADD CONSTRAINT uq_reservation_seat
UNIQUE (event_id, seat_no);
```

A unique constraint is the final line of defense for uniqueness under concurrent inserts. Locking reads help coordinate operations on existing rows, but they do not replace constraints.

For range or predicate conditions, verify:

- Does the engine have gap locks, next-key locks, or predicate locks?
- Which isolation levels activate those locks?
- Which index does the query use and which range is locked?
- Can the invariant be expressed with a unique/exclusion constraint?
- Is `SERIALIZABLE` or a shared guard row required?

## 11. Snapshot Reads and Locking Reads Can Return Different Results

One transaction can perform both consistent reads and locking reads. In some engines, these two read modes do not necessarily observe the same version.

Conceptual example in MySQL InnoDB `REPEATABLE READ`:

```text
T1: BEGIN
T1: Plain SELECT balance -> 1000 (snapshot S)

T2: UPDATE balance = 900
T2: COMMIT

T1: Plain SELECT balance -> still 1000 under snapshot S
T1: SELECT balance FOR UPDATE -> current read can see 900
```

This is important to understand when one transaction mixes consistent reads and locking reads. Do not compute an invariant by taking part of the data from an old snapshot and another part from a new current read without clear rules. Mixing time points can produce an inconsistent business view.

PostgreSQL and SQL Server have different semantics depending on isolation level. In PostgreSQL, `READ COMMITTED` creates a fresh snapshot per statement; locking reads have wait-and-recheck rules. At fixed snapshot levels, changes after the snapshot can trigger serialization errors. SQL Server has `SNAPSHOT` and `READ_COMMITTED_SNAPSHOT` with its own row-versioning rules.

## 12. When Should You Use a Locking SELECT?

Locking reads are useful when the application must read a state and make a decision that must not be invalidated by another transaction before completion.

Typical use cases:

- Claiming a job from a queue table so only one worker claims that row.
- Reading a balance or limit before updating when the row must be held across the transaction.
- Transitioning an order's status after verifying its source state.
- Updating a scarce resource subject to contention across many transactions.
- Reading a configuration row that must stay stable while writing dependent data.

Job-claiming example:

```sql
BEGIN;

SELECT id
FROM jobs
WHERE status = 'READY'
ORDER BY created_at
FOR UPDATE SKIP LOCKED
LIMIT 1;

UPDATE jobs
SET status = 'RUNNING',
    claimed_at = CURRENT_TIMESTAMP
WHERE id = :jobId
  AND status = 'READY';

COMMIT;
```

In production code, check the `UPDATE` row count and handle the case where no job is available. `SKIP LOCKED` syntax and `LIMIT` placement vary by engine.

You do not need a locking read if you are only displaying data, generating reports, or reading a consistent snapshot with no write action requiring protection. Unnecessary locks increase blocking, deadlocks, and connection hold times.

## 13. Plain SELECTs Can Still Be Blocked by Other Resources

Do not assume MVCC makes every read query wait-free. A plain `SELECT` can still wait on:

- Metadata/schema locks during DDL or structural changes.
- Table or resource locks acquired via hints or locking clauses.
- Internal engine latches or resources.
- I/O, buffer pool, CPU, connection pool, or execution queues.
- Another transaction holding required locks under locking-based isolation.

Conversely, a locking read does not necessarily block all readers. A plain snapshot reader can still read an older committed version while a locking reader holds a row lock, depending on the engine.

When observing a slow `SELECT`, determine whether it is waiting on a lock, I/O, CPU, connection pool, or another resource. Long runtime alone does not prove lock contention.

## 14. Observing Blocking Across Two Sessions

For experiments to be rigorous, record exact timings and which session is waiting. Do not rely solely on seeing a query window "appear frozen".

### Information to Record

| Field | Meaning |
|---|---|
| Session/connection ID | Identify Session A and Session B in the database. |
| Running SQL | Which `SELECT`, `UPDATE`, or locking read is waiting. |
| Isolation level | Determines read and locking semantics. |
| Lock mode | Shared, update, exclusive, key/range, or engine-specific mode. |
| Resource | Row, index key, page, table, or predicate/range. |
| Blocking session | Which session holds the resource causing the other to wait. |
| Wait duration | Elapsed wait time and timeout if any. |

### PostgreSQL

You can combine `pg_stat_activity` and `pg_locks`:

```sql
SELECT pid, state, wait_event_type, wait_event,
       pg_blocking_pids(pid) AS blocking_pids,
       query
FROM pg_stat_activity
WHERE datname = current_database();
```

`wait_event_type = 'Lock'` and `blocking_pids` identify blocked sessions. Not every lock in `pg_locks` is a direct row lock; PostgreSQL MVCC often uses tuple metadata and transaction ID waits, so interpret them against system documentation.

### MySQL InnoDB

On versions supporting Performance Schema, inspect:

```sql
SELECT * FROM performance_schema.data_locks;
SELECT * FROM performance_schema.data_lock_waits;
```

These tables show lock details and the relationship between waiting requests and held locks. `SHOW ENGINE INNODB STATUS` is also useful when investigating the most recent deadlock.

### SQL Server

Check `sys.dm_exec_requests` for `blocking_session_id`, `wait_type`, `wait_time`, and running SQL; combine with `sys.dm_tran_locks` for lock resource and mode. Appropriate DMV permissions are required.

Views and columns can change across versions. Experiments should use a test database; never toggle isolation or row-versioning options casually on production systems.

## 15. Structuring Experiments for Reproducible Results

A good concurrency test must control step ordering between the two sessions. Use two independent connection windows and follow these steps precisely:

1. Reset `accounts.balance` to its initial value.
2. Record the isolation level and autocommit setting of both sessions.
3. Run the statement in Session A and pause before committing.
4. Run the corresponding statement in Session B.
5. Record whether B returns immediately, waits, or raises an error.
6. Inspect wait/blocking state using engine diagnostic tools.
7. End A's transaction via commit or rollback.
8. Record how B resumes and the final value.
9. Finish B and reset data before the next experiment.

Do not run another `SELECT` inside Session B itself to "check" while its first statement is blocked, because that connection may execute only one statement at a time sequentially. Use a third connection to observe if needed.

Avoid using only `sleep` in automated tests to guess ordering. In integration tests, use application-level barriers/latches or explicit synchronization signals to ensure Session A acquires its lock before Session B executes. Then verify blocking via wait metadata or a controlled timeout.

## 16. Common Misconceptions

- **"Plain SELECTs never take locks."** Incorrect. Some engines use shared locks for `READ COMMITTED`; schema/metadata locks can also occur.
- **"Plain SELECTs always block UPDATEs."** Incorrect. MVCC or row versioning can allow readers to read committed versions without blocking writers.
- **"SELECT FOR UPDATE locks the entire table."** Typically it locks only the rows/index resources selected or scanned according to engine semantics; it does not lock the whole table by default.
- **"FOR UPDATE always reads the latest version at every isolation level."** Incorrect. Fixed snapshots can lead to serialization errors or different post-wait rules.
- **"Opening a transaction is enough to hold read locks."** Incorrect. A plain `SELECT` may release shared locks immediately when the statement ends; a locking read or appropriate isolation semantics is needed.
- **"Locking existing rows protects rows not yet inserted."** Generally incorrect. Protecting a range/predicate requires range/gap/predicate locks, unique/exclusion constraints, or `SERIALIZABLE`.
- **"Adding FOR UPDATE to every SELECT is safer."** Incorrect. Unnecessary locking reduces throughput and increases deadlocks.
- **"If SELECT is not blocked, the database is not using locks."** Incorrect. The query may be reading a row version while writers still use write locks.
- **"Two engines with the same READ COMMITTED name behave identically."** Incorrect. SQL Server may use locking or RCSI; PostgreSQL and InnoDB each have their own semantics.

## 17. Workflow for Choosing Plain SELECT vs. Locking SELECT

When writing a read query, clarify its purpose first:

1. Only need to display or analyze consistent data? Use a plain `SELECT` at an appropriate isolation level.
2. Going to update that exact row after reading and need to prevent other writers from changing it before commit? Consider a locking read.
3. Multiple transactions reading and then updating? If you know you will write, consider requesting an update lock up front to avoid conversion deadlocks.
4. Need to protect a range or "no row exists yet" condition? Check range/predicate locking, unique/exclusion constraints, or `SERIALIZABLE`; locking a non-existent row is insufficient.
5. Need workers to claim distinct rows? Consider `SKIP LOCKED` if supported by the engine and skipping locked rows fits the business logic.
6. Want to fail fast when a resource is busy? Consider `NOWAIT` or a lock timeout as supported by the engine.
7. Are the read and write steps inside the same transaction? If autocommit ends immediately after a locking read, the lock is released before the application updates.
8. Have you verified behavior on the exact engine, isolation level, and execution plan? Never deduce behavior solely from SQL syntax.

## 18. Conclusion

A plain `SELECT` reads data according to the isolation level and can use MVCC/row versioning to avoid waiting on writers; in locking-based configurations, it can also acquire shared locks for the duration of the statement. A locking `SELECT` actively requests protection over accessed rows or ranges, usually to read and then update within the same transaction. It can wait on other transactions and force other writers or locking readers to wait until commit or rollback.

Two-session experiments make the difference directly observable: when A performs an uncommitted update, B can read the old version with a plain `SELECT` or wait depending on the engine; when A holds `FOR UPDATE`, B typically must wait if it tries to update the same row. Exact behavior depends on PostgreSQL, MySQL InnoDB, SQL Server, isolation level, row-versioning options, indexes, and autocommit. Choose locking reads when update decisions need protection, use constraints or `SERIALIZABLE` for broader invariants, keep transactions short, and verify behavior using your running DBMS's blocking diagnostics.
