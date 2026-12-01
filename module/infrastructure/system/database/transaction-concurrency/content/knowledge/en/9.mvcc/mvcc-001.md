# What Problem Does Multi-Version Concurrency Control (MVCC) Solve?

A database management system often has to serve many transactions at the same time. During the same period, one transaction may be reading an account balance while another updates that balance; a report may read thousands of records while the application continues writing data. If every read and write operation had to wait for one another, the system would suffer reduced concurrency and long-running read transactions could slow down update transactions.

**Multi-Version Concurrency Control (MVCC)** is a technique that manages multiple versions of the same data so that read transactions can see a version appropriate for their read point in time. Instead of forcing every read operation to wait for a write transaction to finish, the DBMS can let the read transaction use a committed version while the write transaction creates a new version.

MVCC primarily resolves **read-write** conflicts: reducing readers blocking writers and writers blocking readers, while providing a consistent view of data according to a transaction's or statement's snapshot. MVCC does not eliminate all locks, nor does it automatically resolve all conflicts between write transactions.

## 1. The Problem When Reads and Writes Must Wait for Each Other

In a heavily lock-based concurrency control model, a read transaction may acquire a shared lock (`S`), while an update transaction needs an exclusive lock (`X`). These two modes conflict on the same resource. If read locks are held for the duration of a transaction, a long-running read transaction can force update transactions to wait. Conversely, a transaction holding a write lock can force locking read transactions to wait.

For example, T1 runs a report and reads an account balance. While T1 still holds the read lock, T2 needs to deduct money from the same account:

```text
Time          Transaction T1 (read)           Transaction T2 (write)
---------------------------------------------------------------------
1             BEGIN
2             Read account(10), acquire S
3                                             BEGIN
4                                             UPDATE account(10), needs X
5                                             Wait for T1 to release S
6             Continue processing report
7             COMMIT, release S
8                                             Acquire X, update, and COMMIT
```

T2 cannot complete the update at time 4 because lock `X` is incompatible with T1's lock `S`. If T1 reads a lot of data or performs additional work before committing, T2's wait time can become prolonged.

Having readers and writers wait for each other causes several problems:

- **Reduced throughput:** many transactions must queue up even though read and write operations could use different versions of the data.
- **Increased latency:** a reporting query or long-running read transaction can slow down application update operations.
- **Difficulty sustaining heavy read loads:** a system that both serves read queries and accepts updates can experience heavy lock contention.
- **Difficulty maintaining a stable view across multi-row reads:** if each read sees a different state, a report may combine values from different points in time, depending on the isolation level and implementation.

Locks are still necessary to protect data correctness. The issue is that an operation that only needs to read data may have to wait for a write operation, or a write operation may have to wait for a read transaction holding locks for a long time.

## 2. How Does MVCC Change the Way Data Is Read?

MVCC retains multiple versions of a data row for a period of time. When a transaction updates a row, the DBMS creates or records a new version rather than forcing all read transactions to wait until the update finishes. A read transaction selects the version it is permitted to see based on its snapshot and the DBMS's visibility rules.

General workflow:

1. A transaction begins reading and has a snapshot that determines which committed changes it is allowed to see.
2. Another transaction updates a row. The DBMS creates a new version and performs the write according to its mechanism.
3. While the update is uncommitted, the read transaction continues to see the old version matching its snapshot; it does not read the write transaction's uncommitted data.
4. When the write transaction commits, the new version becomes visible to appropriate snapshots.
5. The old version is retained as long as transactions still need to read it. Once no snapshot needs that version anymore, the DBMS can reclaim or clean it up.

```text
                  Same row account(10)

Version V1: balance = 1,000,000  (committed)
       |
       | T2 updates, creating a new version
       v
Version V2: balance =   900,000  (being written by T2)

T1 has an older snapshot ----------------> reads V1
T2 is updating --------------------------> creates V2
After T2 COMMITs:
  - T1's older snapshot can still see V1
  - a suitable newer snapshot can see V2
```

The diagram illustrates the general idea. How versions are stored, how the creating transaction is identified, how snapshots are created, and when cleanup occurs vary across DBMSs. Some systems store old versions within the row structure itself; other systems may use undo storage or an equivalent mechanism.

## 3. MVCC Resolves Read-Write Conflicts

The most important aspect of MVCC is that **reads can proceed on an appropriate version while another transaction is writing a new version**. Therefore, a standard read query usually does not need to acquire a shared row lock that could block updates.

Consider again the scenario where T1 reads and T2 updates the same account:

```text
Time          Transaction T1 (read)           Transaction T2 (write)
---------------------------------------------------------------------
1             BEGIN, take snapshot
2             Read balance = 1,000,000
3                                             BEGIN
4                                             Create version balance = 900,000
5             Continue reading valid version
6                                             COMMIT
7             Continue reading own snapshot
8             COMMIT
```

T1 can continue reading the old version while T2 creates and commits the new version. T1 does not see T2's uncommitted data. Depending on the isolation level, T1's snapshot is fixed at the start of the transaction or recreated at the start of each statement; this determines whether T1 sees the newly committed change on its next read.

This is useful for:

- **Read-heavy applications:** list screens, lookups, searches, and read APIs can continue serving requests while data is being updated.
- **Reporting and analytics:** a long query can read data against a snapshot without holding read locks that block write operations throughout processing.
- **Systems with interleaved reads and updates:** reduces contention between readers and writers, thereby improving concurrency in suitable workloads.
- **Consistent reads:** multiple reads within the same snapshot can see the same logical data state, depending on the chosen isolation level.

MVCC does not mean every read query never waits. Read queries requesting explicit locks, queries waiting on other resources, or operations involving metadata may still have to wait according to the DBMS's rules.

## 4. MVCC Helps Avoid Reading Uncommitted Data

Another goal of MVCC is to allow read transactions to select an appropriate committed version instead of reading data that another transaction is in the middle of modifying. This helps prevent **dirty reads** in isolation levels that disallow dirty reads.

For example:

1. T1 begins updating a balance from 1,000,000 to 500,000 but has not committed yet.
2. T2 runs a query to read the balance.
3. T2 sees the previously committed version of 1,000,000, rather than reading the uncommitted value of 500,000.
4. If T1 rolls back, the value 500,000 never becomes committed data; T2 is unaffected by that incomplete change.

```text
Previously committed value: 1,000,000
T1 writes new value:          500,000 (uncommitted)

T2 reads via snapshot:      1,000,000

If T1 COMMITs: the new version can become visible to new snapshots.
If T1 ROLLBACKs: the uncommitted version is discarded per the DBMS's mechanism.
```

This is a benefit of the versioning mechanism, but it must be stated accurately: **MVCC does not automatically place every transaction at the highest isolation level**. Isolation levels and snapshot rules still determine which anomalies a transaction can observe. A DBMS may support `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` with its own specific behaviors; at levels that allow dirty reads, behavior also depends on how the DBMS implements that level.

## 5. How Do Snapshots Enable Consistent Reads?

A snapshot is the view of data that a transaction or statement is permitted to observe. It helps the DBMS determine which version of each row can be read.

Suppose the initial balance is 1,000,000. T1 begins a transaction and reads the balance. Then T2 deducts 100,000 and commits. T1 reads the balance again:

```text
Time          T1                                  T2
----------------------------------------------------------------
1             BEGIN
2             SELECT balance -> 1,000,000
3                                                 BEGIN
4                                                 UPDATE balance = 900,000
5                                                 COMMIT
6             SELECT balance -> depends on snapshot
7             COMMIT
```

The result at step 6 depends on the isolation level and the DBMS:

- With a snapshot held at the transaction level, T1 continues to see 1,000,000 on the second read.
- With a new snapshot per statement, T1 can see 900,000 on the second read because T2 committed before that statement started.

This example shows that MVCC is not just about keeping multiple copies of data. It also needs a rule to determine **which transaction can see which version**. That rule is tied to the isolation level and the timing of snapshot creation.

### Read Committed and Repeatable Read

Isolation level names and implementation details can differ across DBMSs, but two common ways of creating snapshots can be illustrated as follows:

| Read Mode | When is the snapshot typically determined? | Effect on the T1/T2 example |
|---|---|---|
| `READ COMMITTED` | Typically at the start of each read statement | T1's subsequent statement can see changes T2 has committed |
| Snapshot-based `REPEATABLE READ` | Typically at the start of the transaction | T1 continues to see the same snapshot across reads in the transaction |

This is a general description. For instance, PostgreSQL and MySQL's InnoDB have different details regarding snapshots, locks, and conflict handling at each isolation level. When you need to predict exact results, you must check the documentation for the specific product and version in use.

## 6. MVCC Works Alongside Locking Mechanisms

A common misconception is that MVCC completely replaces locks. In reality, many DBMSs combine MVCC with locks and other conflict-checking mechanisms.

- Standard `SELECT` queries can read an appropriate version without needing shared row locks that block writers.
- `UPDATE` or `DELETE` statements must still coordinate the right to modify the same row. Two transactions updating the same row may have to wait for each other, or one transaction may receive a conflict error.
- Queries such as `SELECT ... FOR UPDATE` or `SELECT ... FOR SHARE` request explicit locks to coordinate with other transactions.
- Table locks, metadata locks, foreign key locks, range locks, and mechanisms protecting data structures may still be used.

Therefore, the proper understanding is: **MVCC reduces the need for standard read operations to contend for locks with write operations; locks still protect operations that require exclusive access or need to coordinate updates.**

## 7. MVCC Does Not Solve All Transaction Conflicts

MVCC improves read concurrency, but there are still situations that require locks, conflict checks, or higher isolation levels.

### Write-Write Conflicts

If T1 and T2 update the same row concurrently, they cannot arbitrarily overwrite each other's versions. The DBMS must serialize write operations on that row, make one transaction wait, reject an update, or resolve the conflict according to its rules.

For example, two transactions both read a balance of 1,000,000 and each computes a new value. If the application writes back the entire computed value based on the stale read, there is a risk of a *lost update* without proper protection. Depending on business requirements, you can use atomic update statements, locking reads for updates, or a version column and optimistic locking.

```sql
-- Atomic update: the database performs the subtraction on the current value
UPDATE account
SET balance = balance - 100000
WHERE id = 10;
```

This example avoids the pattern where the application reads the balance, computes the new number externally, and overwrites the entire old value. Business rules such as a non-negative balance still need to be protected by constraints, `WHERE` conditions, or appropriate mechanisms.

### Deadlocks Can Still Occur

Write operations can still acquire locks on multiple rows in different orders. If T1 holds a lock on row A and waits for row B, while T2 holds B and waits for A, the DBMS can detect a deadlock and abort one transaction. MVCC does not eliminate wait cycles among write locks.

### Write Skew and Cross-Row Invariants

Under snapshot isolation, two transactions can read the same snapshot and then update different rows. Each transaction individually does not necessarily conflict at the row level, yet the combined result can violate a business rule spanning multiple rows. This anomaly is commonly called *write skew*.

For example, an on-call schedule requires at least one doctor to always be on duty. T1 reads that both doctors A and B are on duty and turns off A's on-duty status. Concurrently, T2 reads the same snapshot and turns off B's on-duty status. If both transactions only update two separate rows without additional checks, the final result may leave no one on duty.

To protect cross-row invariants, you may need appropriate constraints, locking a shared coordinating resource, designing atomic updates, or using the `SERIALIZABLE` level with a mechanism that detects and rejects non-serializable execution schedules. MVCC by itself does not guarantee that every transaction schedule is equivalent to a serial order.

## 8. Costs and Limitations of Retaining Multiple Versions

Retaining multiple versions reduces waiting between reads and writes, but it also introduces management overhead:

- **Storage capacity:** old versions require space until no transactions need to read them anymore.
- **Version cleanup:** the DBMS must determine which versions are obsolete and can be safely reclaimed.
- **Long-running transactions:** a long-lived snapshot can force old versions to be retained longer, increasing storage usage or slowing down cleanup.
- **Version lookup overhead:** when a row has multiple versions, the DBMS must locate the right version visible to the current snapshot.
- **Write contention:** MVCC does not eliminate waiting between transactions modifying the same data.

Cleanup names and mechanisms depend on the product. PostgreSQL has the VACUUM process to reclaim space from versions that are no longer needed; MySQL's InnoDB uses undo logs and purge threads to manage old versions. Operators need to monitor long-running transactions, the volume of old versions, and cleanup status according to the DBMS's guidelines.

## 9. SQL Example Illustrating Read and Write Behavior

The example below describes two sessions. `FOR UPDATE` syntax and snapshot read behavior must be checked against the specific DBMS; the first part uses a standard read query to illustrate the common benefit of MVCC.

```sql
-- Session T1: read transaction
BEGIN;

SELECT balance
FROM account
WHERE id = 10;

-- T1 continues processing while another transaction updates.
-- At a transaction-level snapshot, the next read uses that same snapshot.

SELECT balance
FROM account
WHERE id = 10;

COMMIT;
```

```sql
-- Session T2: write transaction running interleaved with T1
BEGIN;

UPDATE account
SET balance = balance - 100000
WHERE id = 10;

COMMIT;
```

In an MVCC DBMS, T1's standard read query can usually read the appropriate version while T2 writes. If T1 uses `READ COMMITTED`, the two `SELECT` statements may see two different snapshots. If T1 uses a transaction-level snapshot, both statements can see the same old version. Exact behavior must be based on the isolation level and the DBMS.

If T1 needs to read a row and ensure no other transaction updates that row before T1 decides to write, T1 may need an explicit locking query, such as `SELECT ... FOR UPDATE` in DBMSs that support this syntax. At that point, the goal has shifted from non-blocking snapshot reads to actively coordinating update rights using locks.

## 10. When Is MVCC Especially Useful?

MVCC is typically beneficial when workloads have many read queries interleaved with updates, especially when read queries may last longer than write operations. Typical examples include:

- Websites where many users view order lists, details, and statuses while orders are still being updated.
- Administrative systems with statistical and reporting queries running alongside operational transactions.
- Services with many read APIs, where query latency is critical and read-write blocking reduces throughput.
- Tasks that need to read a consistent dataset while other transactions continue updating data.

MVCC does not automatically make every query faster. Queries still need appropriate indexes and execution plans; retaining old versions can increase storage usage; heavy write loads on the same set of rows can still contend. Actual benefits depend on the read/write ratio, transaction duration, isolation level, data structure, and how the DBMS implements MVCC.

## 11. How to Analyze an MVCC Scenario

When two transactions access data concurrently and you need to understand why they can run in parallel or must wait for each other, determine the following in order:

1. **Is the operation a read or a write?** A standard `SELECT` can behave differently from `SELECT ... FOR UPDATE`.
2. **When is the snapshot created?** At the start of the statement or at the start of the transaction? Is the snapshot retained across multiple reads?
3. **Which versions are committed and which are still uncommitted?** A read transaction can only see versions that satisfy the visibility rules.
4. **Are two transactions writing to the same row?** If so, you must consider locking mechanisms and write-conflict handling.
5. **Are there invariants spanning multiple rows?** Snapshot isolation may not be sufficient to protect these rules.
6. **Are old versions still needed by any transaction?** Long-running transactions can delay the reclamation of old versions.

## 12. Key Takeaways

- MVCC retains multiple versions of data so read transactions can select the version matching their snapshot.
- It primarily reduces read-write conflicts: readers do not have to wait for every update, and writers do not always have to wait for standard read queries.
- Snapshots help transactions read consistent data according to the rules of the isolation level.
- Read transactions do not see uncommitted changes in isolation levels that disallow dirty reads.
- MVCC still combines with locks or conflict-checking mechanisms to coordinate writes, explicit locks, and special operations.
- Write-write conflicts, deadlocks, and write skew still need to be handled through proper transaction design, constraints, locks, or isolation levels.
- Retaining old versions incurs storage and cleanup costs; long-running transactions can increase these costs.

When a system has many concurrent read and write operations, MVCC helps reduce wait times by letting readers use an appropriate data version instead of forcing them to contend directly with writers. Choosing the isolation level and update protection mechanisms still determines the correctness of the entire transaction.
