# Relationship Between MVCC Reads and Locking Reads

A database can allow one transaction to read data while another transaction is updating the same data. To do so, many DBMSs use **MVCC (Multi-Version Concurrency Control)**: instead of forcing every reader to wait for a writer, the engine retains multiple versions of a row and selects the version matching the transaction's snapshot.

Alongside snapshot-based reads, databases also support **locking reads**. When an application needs to read a row and then rely on that value to perform an update or protect a business condition, it can instruct the database to acquire a lock on the relevant resource. Another transaction attempting a conflicting operation will have to wait or receive an error according to the engine's rules.

These two read approaches coexist in many DBMSs. They address two different needs:

- MVCC reads prioritize observing a consistent version of data without requiring readers to hold shared row locks in typical cases.
- Locking reads prioritize coordinating access rights among transactions to protect subsequent operations, usually by holding locks within the transaction.

Understanding the relationship between them helps you choose the right read approach for reporting queries, display screens, inventory updates, reservations, or workflows that need to check and then modify data.

## 1. MVCC Creates Multiple Versions So Readers Can Read

MVCC is a concurrency control mechanism using multiple versions of data. When a transaction updates a row, the engine creates or records a new version according to its implementation. Old versions can continue to be retained for other transactions to read if those versions belong to snapshots those readers are permitted to observe.

For example, account A has a balance of 1,000,000 VND. Transaction T1 updates the balance to 800,000 VND without committing yet. Meanwhile, T2 runs a read query:

~~~text
T1                                  T2
|                                   |
|--- UPDATE balance = 800,000       |
|                                   |
|                              SELECT balance
|                              |
|                              Reads committed version:
|                              1,000,000
|                                   |
|--- COMMIT ------------------------|
                                    |
                               Subsequent queries
                               depend on snapshot and
                               isolation level
~~~

In a typical MVCC system, T2 can read the previously committed version rather than waiting for T1 to release its write lock. T2 does not see T1's uncommitted data, thus avoiding dirty reads.

A snapshot determines which changes are permitted to be seen. Snapshots may be created per statement or retained throughout the transaction, depending on the isolation level and database engine. Therefore, two `SELECT` statements in the same transaction may see two different sets of versions in some modes, whereas in transaction-level snapshot mode, they normally see the same logical state.

An MVCC read query typically does not acquire shared row locks merely to read row contents. This reduces readers blocking writers and writers blocking readers. However, you should not assume an MVCC query uses no synchronization mechanisms at all: the engine may still need metadata locks, structural locks, or internal latches to protect the buffer pool, indexes, and memory structures.

## 2. Locking Reads Request the Database to Coordinate Access Rights

A locking read is a read query that actively requests a lock on the selected data. Applications use it when the read result will determine an operation that must be coordinated with other transactions.

Common forms include:

- **Shared locking read:** acquires a shared lock so conflicting write operations cannot modify the resource while the lock remains in effect. Some engines allow multiple readers to hold shared locks concurrently.
- **Exclusive locking read:** acquires an exclusive lock on the selected rows, typically so the transaction prepares to update them.
- **Update lock:** some engines have an intermediate mode aimed at reducing the risk of multiple transactions reading concurrently and then trying to escalate to exclusive locks simultaneously.

Syntax names and compatibility rules differ by product. Some common examples:

~~~sql
-- PostgreSQL and MySQL/InnoDB
BEGIN;

SELECT balance
FROM accounts
WHERE account_id = 42
FOR UPDATE;

-- Check condition and update within the same transaction.
UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 42;

COMMIT;
~~~

In PostgreSQL, `FOR SHARE` can be used when a shared lock is needed on selected rows. MySQL/InnoDB supports `FOR SHARE` in modern versions; older versions have the `LOCK IN SHARE MODE` syntax.

SQL Server uses table hints instead of `FOR UPDATE` syntax:

~~~sql
BEGIN TRANSACTION;

SELECT balance
FROM dbo.accounts WITH (UPDLOCK, HOLDLOCK)
WHERE account_id = 42;

-- Check condition and update within the same transaction.
UPDATE dbo.accounts
SET balance = balance - 100000
WHERE account_id = 42;

COMMIT TRANSACTION;
~~~

The SQL Server example above illustrates requesting an update lock and holding locks with serializable semantics over the query range. Hints must be chosen based on actual goals and indexes; they should not be copied mechanically into every query.

When a locking read encounters an incompatible lock held by another transaction, it normally has to wait. Once able to acquire the lock, the query proceeds according to the engine's current-read rules. Locks are usually held until the end of the transaction or until the point the engine permits release based on lock type and isolation level.

## 3. Core Differences Between the Two Read Approaches

| Aspect | MVCC Read (consistent/snapshot read) | Locking Read |
|---|---|---|
| Purpose | Read a version visible under a snapshot | Read while coordinating access rights via locks |
| Data version | Can read an older committed version matching the snapshot | Typically reads the current state per engine rules; details vary across products |
| Shared row lock | Typically not needed in standard MVCC reads | Can acquire a shared lock or requested lock type |
| Waiting for writers | Typically does not wait for writers solely because a writer holds a row write lock | May wait on incompatible locks |
| Blocking writers | Typically does not block writers with shared row locks | Can prevent writers from modifying rows while the lock remains active |
| Protection duration | Preserves snapshot consistency per isolation level | Protects locked resources for the lock's scope and duration |
| Use cases | Reports, display queries, reading data without needing locks for updates | Read-then-update, reservations, checking competitive conditions |
| Costs/risks | Can retain old versions longer, increasing version/undo storage costs | Can increase lock waits, deadlocks, and reduce concurrency |

The important point is that MVCC and locks are not mutually exclusive. Databases use MVCC to serve many consistent reads while still using locks for updates and read queries that require coordination. A transaction can run a normal `SELECT` via snapshot, then perform a locking read or `UPDATE` to protect a write operation.

## 4. MVCC Reads and Locking Reads Can See Different Versions

In some engines, the two read modes within the same transaction can observe different data states.

MySQL/InnoDB is an obvious example: a standard `SELECT` in a transaction is usually a snapshot-based consistent read; whereas `SELECT ... FOR UPDATE` and `SELECT ... FOR SHARE` are locking reads, commonly referred to as current reads. A current read operates on the current version and acquires locks as requested, rather than simply reading a version from an older snapshot.

Suppose T1 and T2 both run under `REPEATABLE READ` in InnoDB:

~~~text
Time            Transaction T1             Transaction T2
----------------------------------------------------------------
t1                                         BEGIN
t2                                         SELECT balance
                                           -> snapshot: 1,000
t3              UPDATE balance = 800
t4              COMMIT
t5                                         SELECT balance
                                           -> consistent read: 1,000
t6                                         SELECT balance
                                           FOR UPDATE
                                           -> current read: 800
t7                                         COMMIT
~~~

This illustrates InnoDB `REPEATABLE READ` behavior: consistent reads continue using the established snapshot, while locking reads are current reads. You must not generalize this exact behavior to every database or every isolation level.

In PostgreSQL, a standard `SELECT` uses an MVCC snapshot; `SELECT ... FOR UPDATE` locks the selected rows. If the transaction is at `REPEATABLE READ` and a row was modified by another transaction after its snapshot was taken, a locking read can end with a serialization failure instead of silently continuing on the new version. At `READ COMMITTED`, PostgreSQL can wait for the updating transaction to finish, then lock and return the row version matching that isolation level's rules.

Therefore, when mixing snapshot reads with locking reads in the same transaction, you must clearly understand the engine in use and the isolation level. You cannot assume every `SELECT` statement in a transaction always reads the same version just because they are inside the same `BEGIN`/`COMMIT` block.

## 5. When Should You Use an MVCC Read?

MVCC reads are usually appropriate when an application needs to observe data without preventing other transactions from updating it during the read.

Examples:

- An order list page needing to display committed statuses.
- A revenue summary report based on a snapshot.
- Querying customer profiles for display.
- Readers needing to keep reading even while writers update the same rows.
- A transaction that only computes or returns data, without using that result as the basis for an update that requires protection.

Example reporting query:

~~~sql
SELECT status, COUNT(*) AS order_count
FROM orders
GROUP BY status;
~~~

If the database uses MVCC for consistent reads, the query can read versions matching its snapshot without acquiring shared row locks on every order. Writers can still update data concurrently; the reporting query sees a state consistent with the transaction's snapshot rules.

This does not mean the result always reflects the very latest state at the exact moment the response is returned. A snapshot can be older than commits that just occurred. For reports, that is usually acceptable when the application needs a consistent view. For decision-making workflows requiring the latest data, you must evaluate the isolation level and how operations are protected.

An overly long snapshot-reading transaction also carries a cost. The engine must keep old versions long enough for the transaction to still see them. Depending on the product, long transactions can increase the volume of undo/versions stored, hinder cleanup of old versions, or increase storage pressure. Thus, MVCC reduces blocking between readers and writers, but does not make long-running read transactions free.

## 6. When Should You Use a Locking Read?

Locking reads are appropriate when an application needs to read a resource and, based on that result, perform a change that other transactions must not interleave with in a way that breaks business logic.

### Example: Transferring Money Between Two Accounts

Suppose an application needs to transfer 100,000 VND from account A to B. It must confirm A has sufficient funds and ensure the balance is not modified by another transaction in a way that invalidates the transfer decision.

One approach is to lock both account rows within the same transaction:

~~~sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id IN (10, 20)
ORDER BY account_id
FOR UPDATE;

-- Application checks the source account balance.
-- If sufficient, update both accounts.

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 10;

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 20;

COMMIT;
~~~

The example uses conceptually compatible PostgreSQL/MySQL syntax; adjust for your specific dialect. Locking rows in a consistent order helps reduce the chance of two opposite-direction transfer transactions acquiring locks in different orders and causing a deadlock.

Without locking or using an appropriately conditioned atomic update, two transactions could both read the initial balance and both decide sufficient funds remain. The final result could violate business rules.

### Example: Reserving the Last Unit of a Product

You can use a locking read to read quantity and then update:

~~~sql
BEGIN;

SELECT available_quantity
FROM inventory
WHERE product_id = 42
FOR UPDATE;

-- If quantity is greater than 0, decrement by one unit and create reservation.

UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42;

COMMIT;
~~~

An alternative that is often cleaner is a conditional update:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42
  AND available_quantity > 0;
~~~

The application checks the affected row count. If one row was updated, one unit was reserved; if zero rows were updated, the product is out of stock or does not exist. The database coordinates competing updates on that row.

For simple operations like decrementing inventory, a conditional `UPDATE` is often a great choice because checking and modifying occur in a single atomic statement. Locking reads are more useful when you need to read multiple values, check multiple conditions, or perform a sequence of updates dependent on read results.

## 7. Locking Reads Do Not Automatically Lock All Data Related to a Condition

A `FOR UPDATE` query typically locks the selected rows according to the engine's rules. That does not mean it always locks every row that might appear in the future or locks the entire `WHERE` condition.

For example, an application checks that no room booking overlaps the time range from 10:00 to 11:00 before inserting a new booking. If the query finds zero rows, there may be no rows to lock. Another transaction can still concurrently check the same empty range and insert a conflicting booking.

Distinguish between:

- **Row lock:** locks existing rows selected by the query.
- **Range/gap/next-key lock:** some engines can lock an index key range or index gaps to prevent concurrent inserts.
- **Predicate locking or Serializable isolation:** the engine protects a logical condition to the extent needed to prevent non-serializable execution schedules; implementation may use locks or detect conflicts and abort transactions.

For example, InnoDB can use next-key locks in certain locking queries under `REPEATABLE READ` when indexes and query conditions qualify. PostgreSQL uses Serializable Snapshot Isolation to track read/write dependencies and can abort a transaction when a serialization anomaly risk is detected; predicate locks in this mechanism do not necessarily act like row locks that block writers. SQL Server can use `HOLDLOCK`/`SERIALIZABLE` and key-range locks depending on the query plan.

Therefore, if business logic needs to protect a condition over a set of rows or a range where no rows currently exist, check your engine's semantics, indexes, isolation level, and constraints. A locking read on existing rows may not be enough.

## 8. MVCC Snapshots Can Still Encounter Write Skew

MVCC snapshots let transactions read a consistent state, but snapshot isolation is not equivalent to serializable isolation.

Consider an on-call policy: at least one doctor must always be on duty. Currently two doctors A and B are both on duty. Two transactions run concurrently:

~~~text
T1:                                  T2:
Read snapshot: A and B on duty       Read snapshot: A and B on duty
Check: B is still on duty            Check: A is still on duty
Update A = OFF                       Update B = OFF
COMMIT                               COMMIT
~~~

Each transaction updates a different row so they may not have a direct write conflict. Both rely on a snapshot showing someone else is still on duty. If the isolation level provides only snapshot isolation and the engine does not detect this dependency, both can commit, leaving nobody on duty.

This phenomenon is called **write skew**. It demonstrates that a consistent snapshot does not automatically protect every business invariant involving multiple rows.

It can be addressed in several ways, depending on business requirements:

- Use `SERIALIZABLE` so the engine ensures results are equivalent to a serial order; transactions may be aborted and require retries.
- Lock a shared coordinating resource, such as a row representing the on-call schedule, before checking and updating.
- Design constraints or data models so the database can enforce the invariant directly.
- Use a reservation mechanism or update ownership suited to the business workflow.

Do not assume that adding `FOR UPDATE` to an arbitrary `SELECT` is sufficient. You must lock the exact set of resources protecting the invariant, or use an isolation level with the right guarantees.

## 9. Relationship with Isolation Levels

Isolation levels determine which versions a transaction is permitted to see and which conflicts must be prevented or detected. MVCC and locking reads are the mechanisms the engine coordinates to implement that isolation level.

| Isolation Level or Mode | Common Read Behavior | Key Points to Note |
|---|---|---|
| `READ COMMITTED` | Each statement may read a snapshot of data committed as of statement start; some engines use shared locks instead of versioning unless the corresponding MVCC mode is enabled | Two `SELECT`s in the same transaction can see different data |
| `REPEATABLE READ` | Some engines hold a snapshot for consistent reads throughout the transaction; other engines have different rules | You cannot infer identical behavior across all products; check whether locking reads use the current version |
| `SNAPSHOT` | Read queries typically rely on a transaction snapshot | Reduces reader-writer blocking, but write skew may still occur depending on engine and isolation definition |
| `SERIALIZABLE` | Engine must guarantee outcomes equivalent to some serial execution order | May use range/predicate locks or conflict detection; transactions may wait or be aborted for retry |

Identical isolation level names do not guarantee identical implementation details. For example:

- PostgreSQL uses MVCC for standard `SELECT`s; `READ COMMITTED` takes per-statement snapshots, whereas `REPEATABLE READ` retains a per-transaction snapshot and can raise a serialization failure when a locking read encounters a modified row.
- MySQL/InnoDB uses consistent reads for standard `SELECT`s; under `REPEATABLE READ`, consistent reads can use a stable transaction-wide snapshot while locking reads are current reads.
- SQL Server uses lock-based `READ COMMITTED` by default traditionally, though `READ_COMMITTED_SNAPSHOT` switches `READ COMMITTED` read queries to row versioning. `SNAPSHOT` is a separate mode, and locking hints can alter access behavior.

When reading documentation or analyzing waits, accurately identify the product, version, database configuration, and session isolation level.

## 10. Common Misconceptions

**"MVCC means there are no locks."**

No. MVCC allows readers to read appropriate versions typically without needing shared row locks. Writers still need locks or corresponding coordination mechanisms; engines also have metadata locks, structural locks, and internal latches.

**"A normal SELECT always reads the latest data."**

No. A query can read a version belonging to an earlier snapshot. Whether a new snapshot is taken per statement or per transaction depends on the isolation level and engine.

**"SELECT FOR UPDATE is just a slower SELECT."**

No. It is a synchronization request that affects other transactions. It can wait on locks, block writers, and hold locks until the transaction ends.

**"With MVCC, SERIALIZABLE is unnecessary."**

No. Snapshots can be consistent yet still allow write skew or other anomalies depending on the engine. If business logic has invariants spanning multiple rows, you must choose an appropriate isolation level or locking mechanism.

**"FOR UPDATE locks rows that do not exist yet."**

Not always. Range, gap, or predicate locking depends on the engine, isolation level, indexes, and execution plan. If you need to protect a condition over an empty range, verify the specific mechanism.

**"Locking reads are always better than MVCC reads because the data is fresher."**

No. Locking reads increase coordination and can reduce concurrency. For reports or display queries, snapshot reads are usually sufficient and cause less blocking. Use locking reads only when business logic requires protecting specific resources or conditions.

## 11. How to Choose in an Application

You can choose the read approach by looking at how the query result will be used:

| Need | Typically Appropriate Approach |
|---|---|
| Display committed data | Standard `SELECT` under MVCC if supported by the engine |
| Run a report needing a consistent snapshot | Choose an appropriate isolation level; mind snapshot lifetime |
| Read a row then update that same row | Locking read or conditional `UPDATE` |
| Decrement inventory, conditionally increment counters | Atomic `UPDATE` with condition in `WHERE` and check row count |
| Protect multiple rows during fund transfers | Lock related rows in a consistent order or use appropriate atomic update operations |
| Protect a condition over a set of rows / empty gap | Consider `SERIALIZABLE`, range/predicate locking, constraints, or a coordinating resource |
| Multiple transactions checking a business invariant concurrently | Choose conflict detection or a shared lock to protect the invariant |

A read-then-write workflow should be designed as a clear business unit:

1. Identify which data needs to be read and which invariants must hold.
2. If you only need to observe data, use consistent reads appropriate for the isolation level.
3. If you need to prevent other transactions from modifying a resource while making a decision, use locking reads or atomic update statements.
4. If the condition spans multiple rows or a data range, clearly identify the scope to protect; do not assume a row lock is enough.
5. Keep transactions short, and handle lock timeout/deadlock or serialization failure errors with an appropriate retry strategy.
6. Re-verify behavior on the exact database engine and deployment version.

## Conclusion

MVCC reads and locking reads are complementary read approaches. MVCC lets transactions observe a data version matching a snapshot, usually reducing readers blocking writers. Locking reads ask the database to coordinate access rights on selected resources, which is useful when read results drive an update operation or a business condition that must be protected.

MVCC does not eliminate locks, and locking reads do not automatically protect every logical condition. Choose the read approach based on intent, understand your engine's snapshots and isolation levels, and determine the exact data scope that must be locked. When complex invariants spanning multiple rows must be protected, you may need `SERIALIZABLE`, range/predicate protection, constraints, or a shared coordinating resource.
