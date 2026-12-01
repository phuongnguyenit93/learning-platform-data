# Assuming REPEATABLE READ Behaves the Same Across All DBMSs

A common design mistake is seeing an application set its isolation level to `REPEATABLE READ` and assuming transactions will have the same read behavior, row locking, and phantom prevention across every database. Having the same isolation level name does not mean having the same implementation. MySQL InnoDB, PostgreSQL, SQL Server, and Oracle use different mechanisms to achieve read consistency and coordinate concurrent writes.

The most important distinction is that **snapshot isolation and locking-based repeatable read are not the same mechanism**. One DBMS may maintain an MVCC snapshot for regular reads; another may hold shared locks on read rows until the end of the transaction. Some protect ranges with next-key or predicate locks; others allow phantoms at `REPEATABLE READ` and prevent them only at `SERIALIZABLE`.

Therefore, you cannot rely solely on the name `REPEATABLE READ` to conclude that:

- Two reads of the same predicate are guaranteed to see the same set of rows.
- A transaction reading a row will block another transaction from updating that row.
- Phantom inserts are always prevented.
- Write skew or serialization anomalies cannot occur.
- Every statement in the transaction reads from the exact same snapshot.

This article compares MySQL InnoDB, PostgreSQL, SQL Server, and Oracle, explains confusing scenarios, and shows how to verify behavior on the actual engine you are running. An isolation level must be understood from the specific DBMS's documentation and behavior, not merely from its SQL standard name.

## 1. An isolation level name is not a complete implementation contract

SQL defines isolation levels in terms of read phenomena such as dirty reads, non-repeatable reads, and phantom reads. The high-level summary is typically presented as follows:

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| `READ UNCOMMITTED` | Possible | Possible | Possible |
| `READ COMMITTED` | No | Possible | Possible |
| `REPEATABLE READ` | No | No | Possible under minimum standard specification |
| `SERIALIZABLE` | No | No | No |

This table describes minimum guarantees under the standard's classification of phenomena. It does not fully describe all possible anomalies, how a database acquires locks, when snapshots are taken, or how concurrent writes to the same rows are handled.

Two DBMSs can both advertise `REPEATABLE READ`, yet:

- One uses a transaction-level MVCC snapshot for consistent reads.
- One uses shared row locks held until the end of the transaction.
- One prevents phantoms via next-key locks in locking range reads.
- One prevents phantoms in snapshot reads while still permitting write skew.
- One does not provide an isolation level named `REPEATABLE READ`.

Thus, when migrating an application between databases, compare **the semantics of specific operations**: plain `SELECT`, `SELECT ... FOR UPDATE`, `UPDATE`, range predicates, aggregate reads, concurrent writes, and commit conflicts.

## 2. Distinguishing concepts commonly lumped together as repeatable read

### Consistent read

A consistent read reads a consistent version of data according to a snapshot or read view. In an MVCC database, a reader can see committed versions matching its snapshot without blocking writers via shared row locks.

### Locking read

A locking read such as `SELECT ... FOR UPDATE` or `SELECT ... FOR SHARE` requests locks to coordinate with writing transactions. How rows and ranges are locked depends on the database, indexes, predicates, and isolation level.

### Snapshot isolation

Snapshot isolation gives a transaction a consistent snapshot of the data to read. It prevents certain read phenomena but does not automatically guarantee serializability. Two transactions can read the same state and then update disjoint rows based on the same assumption; both commit and violate an aggregate invariant. This phenomenon is commonly known as write skew.

### Locking-based repeatable read

An implementation that holds shared locks on read rows can prevent other transactions from modifying those rows until the reader finishes. However, without locking the key range, another transaction can still insert new rows matching the read predicate. This is why lock-based `REPEATABLE READ` can still allow phantoms.

## 3. High-level comparison across DBMSs

| DBMS | `REPEATABLE READ` level | Notable read/lock behavior | Phantoms and anomalies to watch |
|---|---|---|---|
| MySQL InnoDB | Common default level | Consistent read uses an MVCC read view; locking reads/DML use current reads and record/next-key locking depending on access path | Plain consistent reads repeat the snapshot; range locking reads at `REPEATABLE READ` can use next-key locks; write skew must still be evaluated |
| PostgreSQL | Snapshot isolation | Plain reads use a single transaction snapshot; plain `SELECT` does not lock rows | PostgreSQL docs state `REPEATABLE READ` prevents phantoms, yet serialization anomalies such as write skew remain possible |
| SQL Server | Locking-based repeatable read | Shared locks on read rows are held until transaction end; writers may be blocked | Phantoms can still occur because the full key range is not locked; `SERIALIZABLE` uses key-range locks |
| Oracle Database | No level named `REPEATABLE READ` | `READ COMMITTED` uses statement-level read consistency; `SERIALIZABLE` uses a transaction-level snapshot | Do not map the name `REPEATABLE READ` directly; serializable transactions can hit `ORA-08177` on conflicting writes |

This is an orientation map. Exact details depend on version, row-versioning configuration, query structure, and transaction boundaries. Do not use a summary table as a substitute for testing on the target environment.

## 4. MySQL InnoDB: REPEATABLE READ combines MVCC and next-key locking

MySQL InnoDB typically uses `REPEATABLE READ` as its default isolation level. However, two types of read operations must be distinguished.

### Plain SELECT: consistent read via read view

Within a `REPEATABLE READ` transaction, consistent reads generally use a read view created at the first consistent read. Subsequent consistent reads in the same transaction reuse that snapshot.

```sql
-- Session A
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT balance
FROM accounts
WHERE id = 10;
-- Suppose it sees 500.
```

```sql
-- Session B
UPDATE accounts
SET balance = 700
WHERE id = 10;
COMMIT;
```

```sql
-- Session A, still in the same transaction
SELECT balance
FROM accounts
WHERE id = 10;
-- Consistent read typically still sees 500.
COMMIT;
```

A plain `SELECT` does not acquire a shared row lock merely because the transaction is at `REPEATABLE READ`. MVCC allows readers to read the older version while writers update to a newer version.

### Locking read: current read

`SELECT ... FOR UPDATE` and `SELECT ... FOR SHARE` do not simply re-read the same read view. They are locking/current reads that operate on the current state and acquire appropriate locks.

```sql
-- Session A
START TRANSACTION;

SELECT balance
FROM accounts
WHERE id = 10
FOR UPDATE;
```

If Session B previously updated and committed the row, A's locking read may see a current version different from what A's earlier plain consistent read saw. Mixing consistent reads and current reads within the same transaction can cause surprises if the application assumes every `SELECT` reads from the same snapshot.

### Range locking reads and next-key locks

InnoDB can use next-key locks for range scans at `REPEATABLE READ`. A next-key lock combines a record lock with a gap lock on the gap before the index record. This helps prevent inserting new keys into the protected range.

```sql
START TRANSACTION;

SELECT id, amount
FROM orders
WHERE amount >= 100
  AND amount < 200
FOR UPDATE;
```

The lock scope depends on the index used and the scanned region. A unique equality lookup on a full unique key may need only a record lock when a row is found; range or non-unique lookups may lock wider intervals. Do not infer lock scope solely from the number of rows returned.

### Write skew can still happen

Suppose the business rule is that at least one doctor is always on call. Two rows represent two doctors, both with `on_call = TRUE`. Two transactions both read the on-call count as 2, and then each turns off a different doctor:

```sql
-- T1: plain consistent read
SELECT COUNT(*)
FROM doctors
WHERE on_call = TRUE;

-- T2: plain consistent read
SELECT COUNT(*)
FROM doctors
WHERE on_call = TRUE;

-- T1 turns off doctor 1
UPDATE doctors SET on_call = FALSE WHERE id = 1;

-- T2 turns off doctor 2
UPDATE doctors SET on_call = FALSE WHERE id = 2;
```

If both transactions rely on the same snapshot and only write to two different rows, certain execution schedules can allow both to commit, leaving zero doctors on call. Using `REPEATABLE READ` does not automatically turn every aggregate rule into a single lock.

To protect the invariant, you can lock a coordinating guard row, use an appropriate constraint, choose a different data model, or use `SERIALIZABLE` isolation with retry handling. Simply adding `FOR UPDATE` to an aggregate read query does not always lock all future rows matching the predicate.

## 5. PostgreSQL: REPEATABLE READ is snapshot isolation

PostgreSQL implements `REPEATABLE READ` using snapshot isolation. The transaction's snapshot is established at the first non-transaction-control statement; subsequent reads use that same snapshot.

```sql
-- Session A
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM accounts
WHERE id = 10;
-- Suppose it sees 500.
```

```sql
-- Session B
UPDATE accounts
SET balance = 700
WHERE id = 10;
COMMIT;
```

```sql
-- Session A
SELECT balance
FROM accounts
WHERE id = 10;
-- Still sees the version in A's snapshot.
COMMIT;
```

A plain `SELECT` acquires no row locks. Readers and writers normally do not block each other simply because a reader is reading rows; MVCC allows reading the version matching the snapshot.

### PostgreSQL REPEATABLE READ prevents phantom reads but is not SERIALIZABLE

Under PostgreSQL semantics, a single transaction snapshot prevents a transaction from seeing rows committed by other transactions after the snapshot was established, including new rows matching a predicate. Thus PostgreSQL `REPEATABLE READ` prevents phantom reads as defined by the standard phenomenon.

Nevertheless, snapshot isolation can still allow write skew or other anomalies not captured solely by dirty/non-repeatable/phantom reads. Therefore, do not conclude that PostgreSQL `REPEATABLE READ` is equivalent to `SERIALIZABLE`.

### Concurrent updates to the same row

If a transaction at `REPEATABLE READ` attempts to update a row that was modified by another transaction since its snapshot began, PostgreSQL generally aborts the transaction with a serialization error (`SQLSTATE 40001`) instead of silently updating based on the old version.

The application must roll back and retry the entire transaction in a new transaction. Retrying only the `UPDATE` statement inside a transaction already marked as failed has no effect.

### SERIALIZABLE uses SSI

PostgreSQL `SERIALIZABLE` uses Serializable Snapshot Isolation (SSI). This mechanism tracks dangerous dependencies among transactions and can abort a transaction to guarantee outcomes equivalent to a serial order. It does not simply lock all read rows with shared locks.

SSI's predicate/SIREAD locks serve to detect dependencies; they do not behave like normal row locks and do not necessarily block writers at read time. A transaction can hit a serialization failure either at statement time or at commit time, so the application must implement full-transaction retries.

## 6. SQL Server: REPEATABLE READ holds shared locks on read rows

SQL Server `REPEATABLE READ` is primarily locking-based. When a transaction reads a row, a shared lock is held until the transaction ends. This prevents other transactions from updating or deleting that row before the reader commits or rolls back.

```sql
-- Session A
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
BEGIN TRANSACTION;

SELECT balance
FROM dbo.accounts
WHERE id = 10;
-- Shared lock on the read row is held until transaction end.
```

```sql
-- Session B
UPDATE dbo.accounts
SET balance = 700
WHERE id = 10;
-- May have to wait on A's shared lock.
```

Unlike MVCC consistent reads in MySQL/PostgreSQL, plain reads in SQL Server `REPEATABLE READ` can directly block writers on the read rows. This affects blocking and lock duration.

### Phantoms can still appear

`REPEATABLE READ` holds locks on the rows that were read, but does not lock the entire key range. Another transaction can insert a new row matching the predicate between two reads.

```sql
-- Session A
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
BEGIN TRANSACTION;

SELECT id
FROM dbo.orders
WHERE status = 'PENDING';

-- Session B inserts a new PENDING order and commits.

-- Session A re-reading may see the new row.
SELECT id
FROM dbo.orders
WHERE status = 'PENDING';

COMMIT;
```

To protect the key range against phantoms, SQL Server uses `SERIALIZABLE`, typically via key-range locks when the access path and indexes permit. Indexes and execution plans still matter because they determine which ranges are locked.

### Do not confuse REPEATABLE READ with SNAPSHOT or RCSI

SQL Server has separate row-versioning options:

- `READ_COMMITTED_SNAPSHOT` (RCSI) changes `READ COMMITTED` behavior so each statement reads a consistent snapshot instead of using regular shared locks for row-versioned data.
- `SNAPSHOT` provides a transaction-level snapshot; `ALLOW_SNAPSHOT_ISOLATION` must be enabled on the database.
- `REPEATABLE READ` remains a locking-based level; shared locks on read rows are held until transaction end.

For example, enabling snapshot isolation on a database is an administrative operation that must be evaluated and executed per operational procedures:

```sql
ALTER DATABASE YourDatabase
SET ALLOW_SNAPSHOT_ISOLATION ON;
```

Then a session can use:

```sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;
-- transaction-level consistent snapshot
COMMIT;
```

Do not treat `REPEATABLE READ` as a substitute name for `SNAPSHOT`. They have different blocking and conflict behaviors.

## 7. Oracle: no isolation level named REPEATABLE READ

Oracle Database does not provide an isolation level named `REPEATABLE READ` from the familiar MySQL/PostgreSQL/SQL Server naming set. The two commonly used levels are:

- `READ COMMITTED`: each SQL statement reads a consistent snapshot as of the moment the statement begins.
- `SERIALIZABLE`: the transaction reads from a snapshot established at the start of the transaction and must satisfy serializability; write conflicts can result in `ORA-08177: cannot serialize access for this transaction`.

Oracle also supports read-only transactions where appropriate. Do not map Oracle's `READ COMMITTED` to another system's `REPEATABLE READ` simply because the application wants to repeatedly read the same snapshot.

### READ COMMITTED: statement-level consistency

```sql
-- Transaction A
SELECT balance
FROM accounts
WHERE id = 10;

-- Transaction B updates and commits.

-- Transaction A runs a new SELECT and can see the new value.
SELECT balance
FROM accounts
WHERE id = 10;
```

Each statement gets its own read-consistent view. Readers normally do not block writers merely by executing a plain `SELECT`, thanks to multi-version read consistency.

### SERIALIZABLE: transaction-level consistency

```sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT balance
FROM accounts
WHERE id = 10;

-- Subsequent reads use the transaction snapshot.
-- Write conflicts can cause the transaction to receive ORA-08177.

COMMIT;
```

Upon receiving `ORA-08177`, the application must roll back and decide whether to retry the entire transaction per policy. Do not handle it as an ordinary lock wait timeout.

## 8. Phantom example showing the same name behaves differently

Suppose there is an index on `orders(status)`, and Session A opens a transaction and reads all `PENDING` orders. Session B inserts a new `PENDING` order and commits. Session A re-reads the same predicate.

| DBMS/level | Typical plain read behavior |
|---|---|
| MySQL InnoDB `REPEATABLE READ` | Consistent read normally uses the same read view, so it does not see rows committed after the snapshot. A locking range read may use next-key locks to block inserts in the locked range. |
| PostgreSQL `REPEATABLE READ` | Same transaction snapshot; does not see rows committed after the snapshot was established. |
| SQL Server `REPEATABLE READ` | Shared locks are held on read rows, yet phantom inserts can occur because the key range is not locked. |
| Oracle `READ COMMITTED` | This is not RR; each statement gets a new snapshot so the second SELECT can see the new row. Oracle `SERIALIZABLE` uses a transaction snapshot. |

This difference can make a test pass on one engine while failing or blocking differently on another. When migrating databases, tests must verify the exact semantics the business requires, not merely the configuration name.

## 9. Write skew example: repeatable snapshot does not mean serializable

Consider the rule: each shift must have at least one doctor on call. Two doctors, A and B, are both on call. Two concurrent transactions:

1. Read the number of doctors on call and see 2.
2. T1 decides to turn off A because B is still on call.
3. T2 decides to turn off B because A is still on call.
4. Both update different rows.

```text
T1                                      T2
--                                      --
SELECT COUNT(on_call) = 2               SELECT COUNT(on_call) = 2
UPDATE doctor A -> off                  UPDATE doctor B -> off
COMMIT                                  COMMIT

Result: A=off, B=off
Violation: no doctor remaining on call
```

Snapshot isolation can allow both transactions to commit because they do not overwrite the same row. PostgreSQL `REPEATABLE READ` is a prominent example of snapshot isolation that still allows write skew. InnoDB `REPEATABLE READ` must also be evaluated with its consistent read behavior and actual write statements; do not rely on a repeatable snapshot to protect an aggregate predicate.

In SQL Server lock-based `REPEATABLE READ`, shared locks on read rows can cause transactions to block each other or deadlock during lock conversion; yet phantoms remain an issue if the predicate range is not locked. The final behavior depends on access paths, locks, and update order.

Ways to protect the invariant:

- Use a guard/counter row representing the rule and lock it before deciding.
- Use constraints or a schema that directly expresses the invariant if possible.
- Explicitly lock the entire relevant set of rows using an appropriate access path.
- Use `SERIALIZABLE` and handle serialization/deadlock retries.
- Design atomic operations so the database checks the condition within the same statement.

Do not choose a solution solely from the isolation level name; re-verify on the actual engine.

## 10. Detailed behavior comparison table

| Behavior | MySQL InnoDB RR | PostgreSQL RR | SQL Server RR | Oracle |
|---|---|---|---|---|
| Plain read mechanism | MVCC consistent read | MVCC snapshot | Shared locks on read rows | MVCC statement snapshot in RC; transaction snapshot in Serializable |
| Two plain SELECTs in same transaction | Usually same read view | Same transaction snapshot | Re-reads locked rows; no general transaction snapshot | RC may see newer state between statements; Serializable keeps snapshot |
| Does plain SELECT block writers on read rows? | Usually no | Usually no | Can block, shared lock is held | Usually no |
| Phantoms in plain repeatable read | Consistent snapshot does not see post-snapshot commits | Does not see post-snapshot commits | Can occur | No RR level; RC statement snapshot can see them in later statements |
| Range locking | Next-key/gap locks per access path in RR | Plain reads do not lock ranges; SSI tracks predicates in Serializable | Full key-range locks in Serializable, not RR | Uses its own MVCC/locking mechanisms; no RR name |
| Concurrent updates to same row | Current read/lock conflict; outcome depends on schedule and statement | Serialization failure possible if row changed after snapshot | Usually blocks on locks; can deadlock/timeout | May block or hit serialization conflict in Serializable |
| Write skew | Possible when relying on snapshot reads and writing different rows | Possible in RR; Serializable SSI detects it | Requires lock/predicate analysis; RR does not lock full ranges | Serializable aims to ensure serial order, may raise `ORA-08177` |
| Retries required | Deadlocks/timeouts and operation-specific conflicts | `40001`, `40P01` | Deadlock victim `1205`, timeouts per policy | `ORA-08177` and appropriate transient errors |

This table is a comparative guide, not a replacement for version-specific documentation. In particular, "does plain read block writers?" must account for SQL Server's row-versioning configuration and the exact statement type.

## 11. Isolation level alone does not determine everything

Even within the same database, outcomes can vary with:

- **Autocommit:** whether each statement has its own transaction or multiple statements share a transaction.
- **Read type:** consistent read vs. locking/current read.
- **Indexes:** equality lookup on a unique key vs. range scan on a non-unique index.
- **Execution plan:** index scan, table scan, join order, predicate pushdown, and sort.
- **Constraints/triggers:** foreign keys, unique checks, triggers, or cascades may acquire additional locks.
- **Session settings:** row versioning, timeouts, lock hints, and read-only mode.
- **Transaction boundaries:** when the snapshot is taken and when commit/rollback occurs.

For instance, in InnoDB, a plain `SELECT` at `REPEATABLE READ` uses a read view, whereas `SELECT ... FOR UPDATE` is a current read. In SQL Server, enabling RCSI gives `READ COMMITTED` row-versioning semantics, but does not turn `REPEATABLE READ` into `SNAPSHOT`. In PostgreSQL, `SERIALIZABLE` uses SSI rather than simply holding shared row locks for every plain read.

## 12. Checking the actual session isolation level

Do not rely on defaults or application config files alone. Connection pools, transaction managers, and session statements can alter the isolation level.

### MySQL

```sql
SELECT
    @@version AS server_version,
    @@session.transaction_isolation AS isolation_level,
    @@session.autocommit AS autocommit_mode,
    CONNECTION_ID() AS connection_id;
```

### PostgreSQL

```sql
SELECT
    version(),
    current_setting('transaction_isolation') AS isolation_level,
    current_setting('transaction_read_only') AS read_only,
    pg_backend_pid() AS backend_pid;
```

### SQL Server

```sql
SELECT
    @@VERSION AS server_version,
    SESSIONPROPERTY('TRANSACTION ISOLATION LEVEL') AS isolation_level_code,
    @@SPID AS session_id;
```

You can cross-check the isolation level with version-appropriate DMVs and session state. If the database enables `READ_COMMITTED_SNAPSHOT`, also check the database-level setting since it changes `READ COMMITTED` behavior.

### Oracle

Oracle has no session isolation setting named `REPEATABLE READ`. Inspect the transaction level used in code and `SET TRANSACTION` statements; inspect session/database parameters related to read consistency if needed. Do not translate a JDBC `TRANSACTION_REPEATABLE_READ` configuration into an assumption that Oracle supports the same semantics; the driver/provider may reject or map it according to database capabilities.

## 13. Testing the same scenario across multiple DBMSs

A portable test must define the **desired business outcome**, then implement engine-specific execution schedules and observation queries.

### Scenario A: non-repeatable read

1. T1 starts a transaction and reads `balance`.
2. T2 updates the same row and commits.
3. T1 re-reads the same row.
4. Record the two values T1 observed.

Expectations must be stated per engine and isolation level. PostgreSQL RR and InnoDB RR consistent reads typically preserve the snapshot; SQL Server RR holds a shared lock so T2 may wait until T1 finishes; Oracle READ COMMITTED can see the new value in the second statement.

### Scenario B: phantom insert

1. T1 reads `WHERE status = 'PENDING'`.
2. T2 inserts a new row with `status = 'PENDING'` and commits.
3. T1 re-reads the predicate.

Record whether the new row appears, whether T2 blocks, and which index/range was used. SQL Server RR can allow phantoms; SQL Server SERIALIZABLE uses key-range locking. PostgreSQL RR and InnoDB RR plain consistent reads use snapshots; InnoDB locking range reads may use next-key locks.

### Scenario C: write skew

1. T1 and T2 both read the aggregate condition.
2. Each transaction updates a different row.
3. Both commit if the database allows it.
4. Check the aggregate invariant after commit.

Do not check only for exceptions. If both commit and the invariant is broken, the test has caught the anomaly even without a deadlock.

## 14. Notes for writing two-session tests

For a fair comparison:

1. Use the same logical schema and equivalent fixtures.
2. Record the exact version of each database.
3. Explicitly set the isolation level on each connection.
4. Log autocommit and transaction boundaries.
5. Use barriers instead of `sleep()` to coordinate ordering.
6. Capture the query plan and chosen indexes on each engine.
7. Record start/end timestamps and connection ID/PID.
8. Collect lock/wait telemetry using each DBMS's native tools.
9. Verify both returned results and final data state.
10. Reset fixtures between runs.

Do not force every database to use the exact same index or hints if their physical structures differ. The goal is to compare business semantics while documenting how each engine achieves them.

## 15. Mistakes when porting applications between databases

### Assuming plain SELECT never blocks writers

This is generally true for InnoDB/PostgreSQL MVCC consistent reads and Oracle read consistency, but SQL Server's locking-based `REPEATABLE READ` can hold shared locks on read rows. A long-running read can make writers wait.

### Assuming REPEATABLE READ always locks ranges

SQL Server `REPEATABLE READ` is not equivalent to `SERIALIZABLE`; phantom inserts can still happen. InnoDB next-key locking depends on locking reads/DML and access paths; plain consistent reads do not acquire next-key locks just by being at RR.

### Assuming snapshot isolation is serializable

PostgreSQL RR preserves a snapshot and prevents phantoms, yet write skew can still occur. A repeatable snapshot is not sufficient to protect all aggregate invariants.

### Mapping isolation names through JDBC without checking the driver

JDBC defines the constant `TRANSACTION_REPEATABLE_READ`, but the database/driver determines actual support and semantics. A framework may issue the corresponding isolation command, reject it, or map it differently by dialect. Verify the session setting after the transaction starts and run integration tests on the target database.

### Testing only one engine in CI

If the product supports multiple databases, a test passing on MySQL does not prove PostgreSQL or SQL Server shares the same behavior. Run a test matrix against the exact engines/versions and record results separately.

## 16. Choosing an isolation level by business invariant

Do not pick an isolation level simply because you want "stable reads." Identify the invariant you need to protect:

- If you only need a consistent snapshot for reporting, a snapshot transaction or read-only transaction may be suitable.
- If updating a single row based on its current value, use an atomic `UPDATE` with a SQL condition, an optimistic version, or an appropriate locking read.
- If you need to prevent inserts into a range, identify the predicate/index and the engine's range-locking mechanism; `REPEATABLE READ` does not have the same semantics everywhere.
- If protecting an aggregate rule across multiple rows, use constraints/guard rows or serializable semantics with retries instead of relying solely on repeatable reads.
- If eventual consistency is acceptable, consider an event/version-based business design instead of holding long transactions.

Higher isolation levels come with different contention, retry, or rollback costs. `SERIALIZABLE` is not free; measure throughput, abort rate, and latency under representative load.

## 17. Table for choosing protection by scenario

| Need | Mechanism to evaluate | What must be verified |
|---|---|---|
| Read the same snapshot across multiple statements | Appropriate transaction-level snapshot/MVCC | When the snapshot starts; whether the transaction holds the snapshot too long |
| Prevent others from modifying a row being processed | `SELECT ... FOR UPDATE` or equivalent locking mechanism | Lock scope, wait, timeout, and autocommit |
| Prevent updates based on an old version | Optimistic locking with `WHERE version = ?` | Affected rows and retry/reload |
| Prevent phantoms in a range | Serializable/key-range/next-key/predicate protection per engine | Index/access path and read type |
| Protect an aggregate invariant | Serializable or guard/constraint/schema design | Write skew, serialization failures, and full-transaction retry |
| Increase read throughput without blocking writers | Appropriate MVCC/RCSI/snapshot | Version store/undo retention and snapshot semantics |

There is no single portable SQL statement for every scenario. Choose per engine and verify with concurrency tests.

## 18. Review checklist before trusting REPEATABLE READ

1. Identify the exact database engine and version.
2. Read the engine's isolation level documentation rather than relying on JDBC names.
3. Verify the actual isolation level and autocommit mode on application connections.
4. Classify each operation as plain consistent read, locking read, or DML.
5. Determine when snapshots are created and how long they live.
6. Inspect indexes/access paths for predicates and ranges.
7. Determine whether phantoms can occur in the read mode being used.
8. Check for write skew and multi-row aggregate invariants.
9. Identify potential errors: deadlocks, lock timeouts, serialization failures, or `ORA-08177`.
10. Design full-transaction retries if the engine can abort transactions on conflict.
11. Run two-session barrier tests and verify the final data.
12. Re-run tests across all supported databases/versions.

## 19. Self-check

**Do two DBMSs that both advertise `REPEATABLE READ` definitely prevent phantoms the same way?**

No. PostgreSQL uses a transaction snapshot and prevents phantoms in RR; SQL Server RR holds shared locks on read rows but can allow phantom inserts because it does not lock the full key range. InnoDB has consistent read snapshots and next-key locking for certain locking range reads. You must inspect both the read type and the engine.

**Do MySQL InnoDB plain SELECT and SELECT FOR UPDATE at RR have the same snapshot behavior?**

No. Plain SELECT is typically a consistent read via a read view; `FOR UPDATE` is a locking/current read that operates on current data with appropriate locks.

**Does PostgreSQL REPEATABLE READ mean SERIALIZABLE?**

No. PostgreSQL RR is snapshot isolation, which prevents phantoms but still permits write skew/serialization anomalies. SERIALIZABLE uses SSI to detect dangerous dependencies and may abort transactions.

**Does SQL Server REPEATABLE READ prevent phantoms?**

It is not guaranteed. It holds shared locks on read rows, but phantom inserts can occur. SERIALIZABLE uses key-range locks to protect predicate ranges.

**Does Oracle have a REPEATABLE READ level?**

There is no isolation level with that name. Oracle provides READ COMMITTED with statement-level consistency and SERIALIZABLE with transaction-level snapshots, along with read-only transactions where appropriate.

**Why can write skew occur even when two reads repeat the same snapshot?**

Because two transactions can read the same aggregate condition and then write to different rows. There is no direct write conflict on the same row, yet combining both changes can violate the invariant.

**When JDBC sets `TRANSACTION_REPEATABLE_READ`, can you skip testing on the target database?**

No. The JDBC constant only requests the corresponding level supported by the driver/database; exact semantics and session settings still depend on the engine. Verify actual settings and run integration tests.

`REPEATABLE READ` is the name of an isolation level, not a promise that every database uses the same algorithm. Determine **snapshot vs. lock, plain read vs. locking read, row vs. range, and which anomalies can still happen** on your specific engine. Whenever you switch databases or change drivers, isolation levels, indexes, or transaction boundaries, re-verify with two-session schedules and business invariants; only then does the application rely on real semantics rather than an assumption from a configuration name.
