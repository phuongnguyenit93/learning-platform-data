# Shared Locks and Exclusive Locks

In relational databases, multiple transactions can read and write the same data row during the same time window. If these operations are not coordinated, one transaction may read data that another transaction is halfway through modifying, two transactions may overwrite each other's results, or a transaction may update based on a value that has already changed. Locking mechanisms help the database management system (DBMS) coordinate such concurrent accesses.

The two fundamental lock modes are the **shared lock** (denoted `S`) and the **exclusive lock** (denoted `X`). A shared lock allows multiple transactions to read a resource simultaneously while preventing other transactions from modifying that resource under the corresponding locking mechanism. An exclusive lock reserves write access for a single transaction and conflicts with both shared locks and other exclusive locks on the same resource.

## 1. What Is the Locked Resource?

A database management system does not necessarily lock the entire table every time a statement reads or updates data. Depending on the DBMS, execution plan, and isolation level, the locked resource can be:

- **Row/record:** a specific record. Row-level locking allows transactions to continue working on other rows in the same table.
- **Page:** a storage unit containing multiple rows. Page-level locking has a broader scope than row-level locking.
- **Table:** the entire table. Table-level locking can affect many transactions accessing different rows within that table.
- **Key or key range:** an index key or a range of values. Some DBMSs use this type of lock to protect query predicates, such as when preventing another transaction from inserting new rows into the range being checked.

`S` and `X` describe the lock **mode**; row, page, table, and range describe the **granularity or type of resource** being locked. Therefore, you can have a shared lock on a row, an exclusive lock on a row, or a table-level lock in the corresponding mode. You should not equate an exclusive lock with locking the entire database.

## 2. Shared Lock (S)

A shared lock is used to protect a resource while a transaction reads data under a lock-based concurrency model. Multiple transactions can simultaneously hold `S` on the same resource because those transactions do not modify the data being read.

Suppose two transactions both read the account row with `id = 10`:

1. Transaction T1 requests an `S` lock on account row 10.
2. Transaction T2 also requests an `S` lock on that exact same row.
3. The DBMS can grant both locks because `S` is compatible with `S`.
4. A transaction that wants to update this row needs an `X`-mode lock; that request must wait until the conflicting `S` locks are released.

Therefore, shared locks allow **multiple concurrent readers**, while protecting data from write operations that require a conflicting lock for as long as the lock remains in effect.

An `S` lock does not turn a transaction into a read-only transaction. A transaction holding `S` can request conversion to `X` in order to update the data, if the DBMS allows it and no conflicting locks block it. This mode conversion is called *lock upgrade* or *lock conversion*.

## 3. Exclusive Lock (X)

An exclusive lock is used when a transaction needs to modify or delete a resource. On the same resource, `X` is incompatible with `S` or `X` locks held by other transactions.

For example, T1 updates the balance of account 10:

1. T1 requests an `X` lock on account row 10.
2. Once granted the lock, T1 can perform the update operation on that row.
3. If T2 wants to acquire `S` to perform a locking read on the same row, or wants to acquire `X` to update that row, T2's request must wait.
4. When T1 ends the transaction with `COMMIT` or `ROLLBACK`, the lock is released according to the DBMS rules; waiting requests can then be evaluated for granting.

`X` ensures that at any given time there is at most one exclusive lock holder on the same resource. This prevents two transactions from modifying the same resource in an uncoordinated manner.

Note: an `X` lock does not necessarily make every ordinary `SELECT` statement wait. In a DBMS using MVCC (*Multi-Version Concurrency Control*), a non-locking read query can read a previously committed version while another transaction holds a write lock. Exact behavior depends on the DBMS, the isolation level, and the type of read statement.

## 4. Compatibility Matrix Between S and X

The matrix below considers two different transactions requesting locks on **the same resource**. "Held" is the currently held lock mode; "Requested" is the new lock mode being requested.

| Held Lock | Request S | Request X |
|---|---:|---:|
| **S** | Can be granted | Must wait |
| **X** | Must wait | Must wait |

The matrix can be read case by case:

- **S with S — compatible:** multiple transactions read the resource concurrently.
- **S with X — incompatible:** the reading transaction holds a protective lock; the writing transaction must wait.
- **X with S — incompatible:** the writing transaction holds exclusive access; a transaction wanting to read with an `S` lock must wait.
- **X with X — incompatible:** two transactions cannot simultaneously hold exclusive write access on the same resource.

```text
             Requested Lock
             S             X
Held S       Compatible    Conflict
Held X       Conflict      Conflict
```

This matrix is the basic rule for the `S` and `X` modes, not the complete lock matrix of every DBMS. Some DBMSs also include other modes such as update locks, intention locks, or range locks. Furthermore, locks held by a transaction itself are generally not considered conflicting with another request from that same transaction; upgrade rules and internal lock management depend on the implementation.

## 5. Example: Multiple Transactions Reading the Same Row

Suppose the `account` table has row `id = 10`. Both T1 and T2 need to read that row and want to keep the data stable during processing.

```text
Time          Transaction T1                  Transaction T2
----------------------------------------------------------------
1             BEGIN
2             Acquire S lock on account(10)
3                                             BEGIN
4                                             Acquire S lock on account(10)
5             Read balance                    Read balance
6             COMMIT                          COMMIT
```

T2 does not have to wait for T1 at the `S` lock acquisition step, because the two locks are compatible. This is the primary benefit of shared locks: read transactions can proceed concurrently without contending for write access on the resource.

## 6. Example: A Locking Read Transaction and a Write Transaction

Suppose T1 needs to read the balance for a calculation and wants to prevent other transactions from modifying that row while it processes. T1 acquires a shared lock. T2 wants to update the same row and therefore needs an exclusive lock.

```sql
-- Session T1
BEGIN;

SELECT balance
FROM account
WHERE id = 10
FOR SHARE;

-- T1 continues processing based on the value just read.
-- The shared lock remains in effect according to the DBMS rules.
COMMIT;
```

```sql
-- Session T2
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE id = 10;

COMMIT;
```

In DBMSs that support the `FOR SHARE` syntax, T1's query requests a shared read lock on the selected row. T2's `UPDATE` statement requires write privileges corresponding to an exclusive lock. Because `S` and `X` are incompatible, T2 must wait for T1 to release its lock before proceeding on that resource.

The sequence can be visualized as follows:

```text
T1: BEGIN ── acquire S ── read/process ── COMMIT, release S
T2:             request X ── wait ────────────────── acquire X ── UPDATE
```

The SQL examples in this article use PostgreSQL/MySQL-style row-locking syntax to illustrate intent. Explicit lock-request syntax varies across DBMSs; check the documentation of the system you are using before applying it.

## 7. Example: An Exclusive Lock Blocking Other Lock Requests

T1 wants to update a row and requests an exclusive lock. While T1 holds `X`, T2 cannot acquire `S` or `X` on the same resource using a locking read or write operation.

```sql
-- Session T1
BEGIN;

SELECT balance
FROM account
WHERE id = 10
FOR UPDATE;

UPDATE account
SET balance = balance + 500
WHERE id = 10;

-- Suppose T1 has not COMMITted yet; the X lock is still held.
```

```sql
-- Session T2
BEGIN;

SELECT balance
FROM account
WHERE id = 10
FOR SHARE;

-- The S lock request must wait for T1's X lock to be released.
```

When T1 executes `COMMIT` or `ROLLBACK`, T2 can proceed depending on transaction state and DBMS rules. If T2 uses a non-locking MVCC read query, the outcome may differ: the query may read the most recently committed version instead of waiting for the `X` lock. Therefore, you must distinguish between a **locking read** and a **snapshot/versioned read**.

## 8. Lock Lifecycle and Mode Conversion

### Acquiring and Releasing Locks

When an operation needs to access a resource, the transaction sends a request to the *lock manager*. If the lock mode is compatible with existing locks, the DBMS grants the lock. If there is a conflict, the request is typically placed into a wait queue. When a conflicting lock is released, the DBMS evaluates waiting requests according to its scheduling policy.

When locks are released depends on the lock type, isolation level, and DBMS. In *Two-Phase Locking (2PL)* protocols, a transaction has a growing phase for acquiring locks and a shrinking phase for releasing locks; once it begins releasing locks, the transaction cannot acquire any new locks. With **strict 2PL**, exclusive locks are held until the transaction commits or rolls back. **Rigorous 2PL** holds both shared and exclusive locks until the end of the transaction. DBMSs may apply variants or other mechanisms, so you should not assume every `S` lock persists until the end of the transaction.

### Lock Upgrades and Downgrades

A transaction may start by reading with `S`, then realize it needs to update and request conversion to `X`. This is a lock upgrade (`S → X`). The DBMS can complete the upgrade only when no conflicting locks from other transactions remain.

Example of a situation that can cause a deadlock:

1. T1 acquires `S` on row A.
2. T2 also acquires `S` on row A.
3. T1 requests an upgrade to `X`, but must wait for T2 to release `S`.
4. T2 also requests an upgrade to `X`, but must wait for T1 to release `S`.

Both transactions are waiting on each other and cannot make progress on their own. The DBMS can detect the deadlock and abort one transaction as the victim to break the wait cycle. Applications must be prepared to retry the entire aborted transaction when a retryable deadlock error occurs.

A downgrade (`X → S`) converts exclusive access to shared read access when a transaction no longer needs to modify the resource. Downgrading can allow other transactions to read earlier, though timing and availability depend on the DBMS.

Some DBMSs provide an intermediate mode such as an **update lock (`U`)** to handle read-then-update patterns. This mode has its own compatibility rules and is outside the basic S/X matrix. When using it, you need to understand the behavior of the specific DBMS.

## 9. Lock Granularity, Intention Locks, and Lock Escalation

An `S` or `X` lock on one row does not necessarily prevent another transaction from accessing other rows. This is why row-level locking generally allows higher concurrency than table-level locking. However, fine-grained locking requires more lock entries and consumes more management resources.

To coordinate locks across multiple granularities, some DBMSs use **intention locks**. For example, before placing an `X` lock on a row, a transaction may place an intention lock at the table level to signal that there is a write lock request below the table. Intention locks allow the DBMS to check conflicts between table-level locks and row-level locks without scanning every row.

When a transaction holds too many fine-grained locks, the DBMS may perform **lock escalation**, converting many row-level or page-level locks into a single coarser-grained lock, such as a table lock. This reduces the number of lock entries to manage, but can reduce concurrency for other transactions. Escalation thresholds and policies vary by database product.

For range queries, locking individual existing rows may not be enough to protect the query predicate from another transaction inserting matching rows. Some DBMSs use key-range locks or other serializability control mechanisms to protect the entire value range. This is why lock granularity must be considered alongside the isolation level and query type.

## 10. Relationship to MVCC and Transaction Isolation Levels

Shared and exclusive locks are common lock modes for coordinating concurrent access, but not every read has to acquire an `S` lock.

In a DBMS using MVCC, each update can create a new version of a row. An ordinary read query typically reads the version matching its snapshot, so it can proceed while another transaction holds a write lock. Write transactions still need locking mechanisms or conflict checks to protect updates. A read statement with an explicit lock request, such as `SELECT ... FOR SHARE`, may wait for an existing write lock.

At the `READ COMMITTED` isolation level, some DBMSs hold shared locks only for the duration of statement execution; at higher levels, the DBMS may hold locks longer or use MVCC, range locks, or serializable conflict checks. Consequently, you cannot look solely at the names `S` or `X` to determine exactly how long a lock persists or which statements will be blocked. You need to combine three factors: **the DBMS**, **the isolation level**, and **the type of read/write operation**.

## 11. Reducing Lock Waits and Deadlocks in Applications

Locking is a necessary mechanism, but holding locks for a long time or requesting locks in inconsistent orders can reduce throughput. Several practices help mitigate these issues:

- Keep transactions short: complete database work and commit early; avoid waiting on user input, calling external services, or performing long-running processing while holding locks.
- Access multiple rows in a consistent order across different transactions. This reduces the likelihood of creating wait cycles.
- Use appropriate `WHERE` predicates and indexes to limit the number of rows that must be inspected or locked.
- Request explicit locks only when the business logic truly needs to protect data during a read. Snapshot reads may be more suitable if write transactions do not need to be blocked.
- Handle deadlocks and retryable conflict errors by retrying the entire transaction with an appropriate retry limit and backoff interval.
- Monitor lock wait times, long-running transactions holding locks, and high-contention queries to identify root causes at the application or database level.

You should not solve every situation by broadening lock granularity. Table locks can simplify data protection, but they also force many unrelated transactions to wait on one another. Choose the lock granularity and mode that match the data invariants your business logic needs to protect.

## 12. Key Takeaways When Reading or Designing Transactions

- `S` allows multiple transactions to simultaneously hold read locks on a resource; `S` conflicts with `X`.
- `X` reserves exclusive write access on a resource; it conflicts with both `S` and `X` held by other transactions.
- The compatibility matrix is meaningful only when considering the same resource and lock granularity; row-level and table-level locks can interact through intention lock modes.
- An ordinary `SELECT` statement does not always acquire an `S` lock; MVCC can allow snapshot reads while another transaction is writing.
- Lock retention duration depends on the protocol, isolation level, statement type, and DBMS.
- Upgrading `S` to `X` can cause a deadlock if multiple transactions hold `S` and then simultaneously try to write.

When analyzing a contention scenario, identify which transaction holds which lock, on which resource, which mode the other transaction is requesting, and what condition will release the lock. Those four pieces of information are usually enough to explain why an operation executes immediately, waits, or is chosen as a deadlock victim.
