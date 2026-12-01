# Deadlocks Caused by Lock Upgrades or Index Interactions

A deadlock occurs when a group of transactions forms a wait cycle: each transaction holds a resource needed by another transaction while simultaneously waiting for a resource held by the other. The database management system typically detects the cycle and aborts one transaction as a victim to release its locks.

Not every lock wait is a deadlock. If `T2` is merely waiting for a lock held by `T1` and `T1` can proceed and commit, the system is only experiencing blocking. A deadlock arises when wait relationships form a cycle that cannot resolve on its own.

Two surprising sources of deadlocks are **lock upgrades** and **interactions across multiple indexes**. A lock upgrade can create a cycle when multiple transactions simultaneously read using shared locks and then both attempt to upgrade to exclusive locks. Indexes can introduce additional lock resources beyond the row the statement appears to touch: locks on the primary key, locks on secondary indexes, lock ranges, uniqueness check locks, or locks serving foreign keys.

To handle this properly, inspect the deadlock graph or wait information from the database engine to see which resources each transaction is holding and waiting on. Looking only at two SQL statements at the application layer is usually insufficient to identify the cause.

## 1. Deadlocks and the Wait-For Graph

A transaction can hold multiple locks at the same time. When it needs an incompatible lock held by another transaction, it must wait. The database engine represents this relationship using a **wait-for graph**:

- Each transaction is a vertex.
- There is an edge `Ti → Tj` if `Ti` is waiting for a resource held by `Tj`.
- If the graph contains a cycle, the transactions in the cycle are deadlocked.

Example:

```text
T1 holds lock A, waits for lock B
T2 holds lock B, waits for lock A

T1 ───── waits for B ─────> T2
 ^                           |
 |                           |
 +────── waits for A ────────+
```

`T1` cannot acquire `B` before `T2` releases its lock; `T2` cannot acquire `A` before `T1` releases its lock either. Neither transaction can make progress on its own to release resources. The database must detect the cycle and pick one transaction to roll back.

The transaction chosen as the victim may receive a deadlock or serialization error depending on the database engine. The remaining transaction continues once locks are released. The application needs to roll back the failed work and decide whether to retry the entire transaction or return an error to the caller.

## 2. Deadlocks from Upgrading a Shared Lock to an Exclusive Lock

### The Read-First, Write-Later Scenario

A transaction may acquire a shared lock `S(A)` to read row `A`. After inspecting the data, it decides to update and needs an exclusive lock `X(A)`. Transitioning from `S` to `X` is called a **lock upgrade** (or lock conversion).

If only one transaction holds `S(A)`, it can upgrade once no other incompatible locks remain. However, if two transactions both hold shared locks on `A`, both may end up waiting on each other:

```text
T1: acquire S(A)
T2: acquire S(A)             -- S is compatible with S

T1: request upgrade X(A)     -- must wait for T2 to release S(A)
T2: request upgrade X(A)     -- must wait for T1 to release S(A)
```

Lock state:

| Transaction | Holding | Waiting For |
|---|---|---|
| `T1` | `S(A)` | Upgrade to `X(A)` |
| `T2` | `S(A)` | Upgrade to `X(A)` |

Both upgrade requests cannot be granted together. `T1` does not release `S(A)` because it is waiting for `T2`; `T2` does not release `S(A)` because it is waiting for `T1`. This is a **conversion deadlock**.

A lock manager may handle upgrade requests using a conversion queue and its own priority rules. Details of who gets blocked first or who becomes the deadlock victim depend on the engine. However, the logical root cause remains two transactions simultaneously holding read locks and both needing exclusive write permission on one resource.

### Conceptual SQL Example

Suppose two transactions need to read a balance and then update the same account:

```sql
-- T1
BEGIN;
SELECT balance
FROM accounts
WHERE id = 10
FOR SHARE;

-- After checking, T1 wants to update the row.
UPDATE accounts
SET balance = balance - 10
WHERE id = 10;
```

```sql
-- T2 running nearly concurrently
BEGIN;
SELECT balance
FROM accounts
WHERE id = 10
FOR SHARE;

UPDATE accounts
SET balance = balance - 20
WHERE id = 10;
```

If both locking reads hold shared locks until transaction end and writing requires upgrading to an exclusive lock, the two transactions can form a deadlock. This is an example of the locking model; `FOR SHARE` syntax, acquired lock types, and how the engine handles conversion differ across PostgreSQL, MySQL/InnoDB, Oracle, and other database engines.

### Distinguishing Upgrade Deadlocks from Normal Blocking

If only `T1` holds `S(A)` and `T2` requests `X(A)`, `T2` must wait. Once `T1` finishes and releases `S(A)`, `T2` can acquire `X(A)`. Because there is no wait cycle, this is blocking, not a deadlock.

A deadlock arises when `T1` also holds or needs a lock involved in `T2`, or when two transactions both hold `S(A)` and both wait to upgrade. Therefore, inspect the entire set of held locks, not only the lock the current statement is requesting.

## 3. How to Reduce Lock Upgrade Deadlocks

### Request Write Permission Upfront When Updates Are Known

If the business operation will definitely modify the row, use a write-locking operation upfront instead of reading with a shared lock and upgrading later. For example, use an update-oriented locking read such as `SELECT ... FOR UPDATE` on database engines that support it, and only then validate and update.

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE id = 10
FOR UPDATE;

-- Check conditions on the locked row.
UPDATE accounts
SET balance = balance - 10
WHERE id = 10;

COMMIT;
```

The second transaction must wait right at the write-lock acquisition step. It does not share a read lock on the row and later attempt to upgrade simultaneously. This reduces conversion deadlocks, though it can increase wait times because exclusive locks are acquired earlier. Lock only the rows that genuinely need updating and keep transactions short.

### Use an Update Lock If the Database Engine Supports It

Some database engines provide an **update lock** (`U`) mode to support the read-then-update pattern. In SQL Server, a `U` lock is compatible with shared locks but incompatible with another `U` lock on the same resource. When a transaction converts from `U` to `X`, the system avoids the situation where two transactions both hold `S` and both try to convert to `X` in the usual pattern.

SQL Server example:

```sql
BEGIN TRANSACTION;

SELECT balance
FROM dbo.accounts WITH (UPDLOCK)
WHERE id = 10;

UPDATE dbo.accounts
SET balance = balance - 10
WHERE id = 10;

COMMIT TRANSACTION;
```

`UPDLOCK` is a SQL Server-specific hint, not portable SQL syntax. Nor does it eliminate all deadlocks: transactions can still hold other locks in different orders, or contend on indexes and other resources. Verify hints, isolation levels, and actual execution plans before applying.

### Use Atomic Conditional Updates When a Separate Prior Read Is Unnecessary

If the operation can be expressed as a single conditional statement, let the database check and modify data in the same statement:

```sql
UPDATE accounts
SET balance = balance - 10
WHERE id = 10
  AND balance >= 10;
```

The application checks the affected row count. If one row was updated, the debit satisfied the condition at update time. If no row was updated, either the account does not exist or the balance was insufficient.

This pattern removes the shared-lock read followed by an upgrade, though it can still wait on write locks and can still deadlock with other transactions updating multiple rows in different orders. If the business logic needs to read substantial data before deciding, do not force all logic into an obscure single statement; design appropriate transactions and lock ordering instead.

### Do Not Hold Read Locks Long Before Deciding to Write

Avoid opening a transaction, acquiring a shared lock, performing heavy computation or external service calls, and only then upgrading the lock. During that interval, another transaction can acquire compatible locks and later want to write as well.

Prepare non-transactional data first; open the transaction right before the region needing protection; acquire appropriate locks; validate and update; commit early.

## 4. Deadlocks Caused by Row and Index Access Order

An `UPDATE` statement can modify multiple internal structures. In addition to the table row, the database may have to update the primary index, secondary indexes, check unique keys, check foreign keys, or lock index entries related to query predicates.

Consequently, two statements updating two rows that appear independent at the application layer can still wait on index resources in different orders.

### Two Transactions Updating Multiple Rows in Opposite Orders

Suppose the `accounts` table has a primary index on `id` and a secondary index on `customer_group`. Two transactions need to update accounts `10` and `20`:

```text
T1: updates account 10
    holds locks on row/index entries related to 10
T2: updates account 20
    holds locks on row/index entries related to 20

T1: proceeds to update account 20 -> waits for T2
T2: proceeds to update account 10 -> waits for T1
```

The wait-for graph has a cycle. A deadlock can occur even though each transaction executes valid statements.

If both transactions always access the same set of accounts in a deterministic order, such as ascending `id`, both contend on the same first resource. One transaction waits before holding the next resource, avoiding cycles caused by reverse ordering.

```sql
SELECT id, balance
FROM accounts
WHERE id IN (10, 20)
ORDER BY id
FOR UPDATE;
```

This expresses the intent to lock in order. However, do not assume `ORDER BY` always completely determines internal lock order: the optimizer, query plan, index type, and engine can influence it. When lock order is critical, inspect the execution plan and deadlock graph on the actual database engine; in some cases, the application may need to lock rows individually in explicit order.

### Secondary Indexes Introduce Additional Lock Resources

A table may have:

- A clustered index or primary row storage structure.
- Secondary indexes on email, status, created timestamp, or foreign keys.
- Unique indexes enforcing uniqueness.
- Composite indexes supporting multi-column queries.

When `UPDATE` changes an indexed column, the database may have to delete the old entry and insert a new entry. When `INSERT` runs, the database must add entries to relevant indexes and check unique keys. When `DELETE` runs, the engine must remove corresponding entries. Those operations can require locks on multiple index entries and rows.

One transaction may hold a row lock and wait for an entry in a secondary index; another transaction may hold a lock on another entry and wait for the row or entry held by the first transaction. The deadlock graph may display resources like `KEY`, `RECORD`, `INDEX`, or internal identifiers rather than just row names.

Do not conclude that indexes themselves are a bug. Indexes help queries locate fewer rows, though they also increase write work and the number of structures to maintain. Inspect both execution plans and actual locked resources.

## 5. Gap Locks, Next-Key Locks, and Insert Intention in InnoDB

MySQL InnoDB has lock types related to index ranges. They can cause a transaction to wait or deadlock even when two transactions do not update the same existing row.

### Record Lock

A record lock locks a specific index record. For a query finding a row by primary key, InnoDB may lock the corresponding record depending on the statement and isolation level.

### Gap Lock

A gap lock protects the gap between index values, preventing other transactions from inserting a new key into that gap in scenarios the engine needs to protect. This is a lock on an index interval, not a specific data row.

### Next-Key Lock

A next-key lock combines a record lock with the gap lock immediately preceding that record. In InnoDB, locking reads, `UPDATE`, or `DELETE` scanning an index range under `REPEATABLE READ` can acquire next-key locks to protect relevant records and gaps.

### Insert Intention Lock

When inserting a new value, InnoDB may use an insert intention lock on the gap where the new value will reside. Two inserts into different positions within the same gap may not block each other solely for sharing the gap, yet they can still be blocked by a gap lock or conflict with other checks.

### Why Can Two Inserts Deadlock?

Certain concurrent insert schedules can create complex wait dependencies around gaps, unique indexes, or verification locks. For example, two transactions both perform locking reads over an empty range or both hold compatible gap locks in a specific scenario, and then both insert into that gap. InnoDB's insert intention and compatibility rules can lead to mutual waiting.

Do not assume every pair of inserts into the same gap deadlocks. The outcome depends on indexes, inserted values, acquired lock types, isolation level, and operation order. When encountering an InnoDB deadlock, read the `LATEST DETECTED DEADLOCK` section in `SHOW ENGINE INNODB STATUS` or Performance Schema data to identify the exact index and record/gap under contention.

### Role of Indexes and Isolation Level

In InnoDB, which index a range query uses affects which records and gaps are locked. Without a suitable index, the engine may scan and lock a wider range, increasing contention. Under `READ COMMITTED`, InnoDB reduces or omits many gap locks for standard locking reads compared to `REPEATABLE READ`, though exceptions remain, such as foreign key and duplicate key checks. Do not treat changing the isolation level as a default fix before understanding consistency requirements.

## 6. Interactions Between Indexes and Data Constraints

Some operations create locks that are not obvious from the SQL statement:

### Unique Index

When inserting or updating a value with a unique index, the database must verify no other row uses the same unique key. A transaction may have to wait for another transaction currently creating or deleting a duplicate entry. These checks can participate in deadlocks with locks on rows or other indexes.

For example, transactions update the email of user A and user B in different orders while each user's new email is currently being freed by the other transaction. The unique index must ensure no two rows share the same email; if concurrent transactions swap values, the check and lock order can cause waits or unique errors. A safer approach is usually designing the swap as a workflow with a valid intermediate state or using deferrable constraints if the engine supports them, rather than assuming two separate `UPDATE` statements can always swap directly.

### Foreign Key

When inserting or updating a foreign key, the database must confirm the referenced parent row exists. When deleting or updating a parent row, the database must inspect child rows and execute `RESTRICT`, `CASCADE`, or the corresponding rule.

Those checks can require locks on rows/index entries of both parent and child tables. If two transactions access tables in different orders—for example, one updates parent then child while the other updates child then parent—a deadlock can appear.

To reduce risk, define a consistent table and row access order across business flows. Also ensure foreign key columns have appropriate indexes per engine requirements; missing indexes can force relationship checks to scan many rows and lengthen lock duration.

### Indexes on Filter Columns

A conditional update query:

```sql
UPDATE orders
SET status = 'PROCESSING'
WHERE customer_id = 42
  AND status = 'READY';
```

can scan a large region of data if no suitable index exists. Depending on the engine and isolation level, the lock scope may be much wider than the rows ultimately updated. An index such as `(customer_id, status)` can locate target rows faster and narrow the locked resources.

However, adding an index also forces every insert/update/delete to maintain an extra structure. The new index can reduce the lock footprint of predicate-based read/write queries while increasing write cost and the number of index entries involved in a transaction. Measure against the real workload.

## 7. Index Deadlocks Differ from Latch Contention

Database engines use both transaction-level **locks** and **latches/lightweight locks** to protect internal structures during in-memory access.

- Transaction locks protect data access between transactions and may be held until commit or rollback.
- Latches typically protect an in-memory structure for a very brief duration, such as when reading or modifying a B-tree page, updating a buffer, or performing a page split.

A B-tree page split may require a latch and cause brief waits. However, not every latch wait should be called a transaction deadlock. Latch contention is usually diagnosed using latch statistics, wait events, or engine-specific tools. Transaction deadlocks are analyzed via wait cycles over lock resources.

Some engines can detect deadlocks involving various internal resource types, though the models and diagnostic tools differ. When a deadlock report points to `KEY` or an index record, it is usually a transaction lock on an index resource; when a report points to a latch/page latch, inspect the corresponding internal synchronization mechanism.

## 8. How to Read a Deadlock Graph and Wait Information

The most useful information is not merely the names of two SQL statements. Identify:

1. **Victim:** which transaction was chosen as the victim and what error was returned to the application.
2. **Resource:** whether the contended lock is a row, index key, page, table, gap, or another resource.
3. **Owner:** which transaction holds that lock and in what mode.
4. **Waiter:** which transaction requests the lock and what lock mode is requested.
5. **Statement:** the SQL statement holding the lock and the SQL statement waiting for the lock.
6. **Transaction scope:** where the transaction started, which statements it has executed, and how long it held locks.
7. **Execution plan/index:** which index the query used, how many rows it scanned, and whether tables were accessed in different orders.

A deadlock graph can show different statements participating in the same cycle. For example, an `UPDATE` in one transaction may hold a row lock while an `INSERT` in the other transaction waits on a unique index; the continuation of the first transaction then needs the index entry held by the other transaction.

### SQL Server

SQL Server can capture deadlock graph XML via Extended Events, typically using the `system_health` session or a dedicated session tracking the `xml_deadlock_report` event. The graph shows the process list, resource list, owners/waiters, and involved statements. For index resources, the report may show `KEY`, `PAGE`, `OBJECT`, and HoBT/index metadata.

### MySQL InnoDB

You can view the most recent deadlock using:

```sql
SHOW ENGINE INNODB STATUS;
```

Find the `LATEST DETECTED DEADLOCK` section, and read the two transactions, statements, indexes, records/gaps, and rolled-back transaction. For systems requiring ongoing observation, inspect Performance Schema tables such as `data_locks` and `data_lock_waits` according to your MySQL version.

### PostgreSQL

PostgreSQL writes deadlock errors to the server log when a cycle is detected. Logging settings such as `log_lock_waits` and `deadlock_timeout` help observe lock waits; process, transaction, and statement details in the log support tracing back. You can inspect `pg_locks` combined with `pg_stat_activity` to investigate waiting sessions.

The examples above are product-specific tools. Do not use resource names or lock codes from one engine to directly interpret reports from another engine.

## 9. Workflow for Resolving Lock-Upgrade or Index Deadlocks

When a deadlock appears, follow an evidence-based sequence:

### Step 1: Collect the Deadlock Report

Save the graph or log including the victim transaction, statements, resources, owners, and waiters. Record the timestamp, isolation level, schema/indexes, and database engine version.

### Step 2: Identify the Actual Cycle

Reconstruct the relationships:

```text
T1 holds resource R1 -> waits for R2
T2 holds resource R2 -> waits for R1
```

If the same row appears with `S` and `X`, examine conversion deadlock. If the resources are key/index/gap, look at insert/update/delete operations and involved indexes. If the cycle spans multiple tables, inspect table access order and foreign keys.

### Step 3: Inspect the Query Plan

Check which index is used, rows scanned, join order, predicate range, and rows locked. A change in execution plan can alter access order or lock scope even when the SQL statement has not changed.

### Step 4: Choose the Smallest Change Preserving Required Invariants

Common directions:

- Acquire write locks upfront if the transaction is certain to update.
- Use update locks if the engine supports them and the access pattern fits.
- Standardize lock acquisition order across multiple rows and tables.
- Narrow predicates and create appropriate indexes to reduce scanned rows.
- Remove unnecessary indexes, but only after measuring query and write impact.
- Use conditional atomic updates if the business logic can be safely expressed that way.
- Shorten transactions and do not call external services while holding locks.

Do not merely increase timeouts to "fix" deadlocks. Timeouts bound wait time but do not eliminate cycles. Likewise, do not disable deadlock detection or lower the isolation level without identifying the invariants that must be protected.

### Step 5: Re-Test Under Contention

Create a test with two connections or multiple workers, controlling ordering via barriers/latches to reproduce the exact schedule that triggered the deadlock. Confirm:

- The cycle no longer appears in the fixed scenario.
- Business invariants remain protected.
- Unrelated transactions are not blocked too broadly.
- Any remaining deadlocks (if any) are retried or errored in a controlled manner.
- Performance does not degrade excessively due to earlier locking or extra indexes.

## 10. Retrying After a Deadlock

The deadlock victim is rolled back by the database to free resources. This is usually a transient retryable error, but the application must retry at the right scope.

### Retry the Entire Transaction

A transaction may have read data, computed values, and performed multiple updates before the deadlock was detected. After rollback, never re-run only the final SQL statement using values computed from an old snapshot. Start a new transaction, re-read the data, re-verify invariants, and re-execute the entire workflow.

```text
for attempt in bounded attempts:
    BEGIN new transaction
        read current data
        check business conditions
        perform all updates
    COMMIT
    if succeeded: finish
    if deadlock victim: roll back if needed, wait briefly, try a new transaction
    if business/constraint error: return error, do not blindly retry
```

Limit retry attempts and use backoff with jitter so multiple transactions do not immediately contend again simultaneously. Backoff levels must suit application latency and SLAs.

### Engine-Dependent Error Codes

Some examples:

- PostgreSQL typically uses SQLSTATE `40P01` for `deadlock detected`.
- MySQL/InnoDB typically returns error `1213` with SQLSTATE `40001` for deadlock.
- SQL Server typically returns error `1205` when a transaction is chosen as the deadlock victim.

These are product-specific codes; check your specific driver and version. Do not catch every `40001` error or every database error and retry unconditionally, as the error group may include serialization failures or situations requiring different handling.

### Protect External Side Effects Outside the Database

If a transaction sends emails, makes HTTP calls, or publishes messages before commit, a deadlock rollback cannot automatically undo external side effects. Retrying can send duplicates or trigger side effects twice.

Place side effects after commit when possible, or use a transactional outbox, idempotency keys, and deduplication mechanisms. The goal is that a transaction can re-run without duplicating business effects.

## 11. General Prevention Principles

### Standardize Resource Access Order

If multiple business flows lock the same set of rows, use the same locking order. You can define order by table type, ascending primary key, or an explicit business order. Do not let flow A lock `account` then `ledger` while flow B locks `ledger` then `account` if both can run concurrently.

### Lock in the Right Mode Upfront

When you know for sure you will write, acquire an update-oriented lock upfront rather than holding shared locks together and upgrading. Do not acquire exclusive locks too early if unnecessary, as that increases blocking.

### Keep Transactions Short

Do not hold a transaction open while waiting for users, calling external services, or running long computations. Prepare data beforehand, open the transaction for the protected region, execute operations, and commit early.

### Create Indexes Matched to Real Queries

Appropriate indexes reduce the number of rows scanned and can narrow lock scope. Yet every index also adds maintenance cost on writes. Evaluate using execution plans, query statistics, deadlock graphs, and real workloads.

### Account for Both Foreign Keys and Unique Indexes

Constraints protect correctness but can create additional locks and access orders across parent tables, child tables, or indexes. Design consistent update flows and test concurrent insert/delete/update operations.

### Distinguish Deadlocks from Serialization Failures

A database engine using Serializable Snapshot Isolation may abort a transaction upon detecting a serialization dependency cycle, even when no traditional lock-wait deadlock occurred. That is a serialization failure, not necessarily a lock deadlock. The application may need to retry the entire transaction in both cases, but diagnosis and error codes differ.

## 12. Conclusion

Deadlocks from lock upgrades commonly occur when multiple transactions simultaneously hold shared locks on a resource and then both try to convert to exclusive locks. When a transaction knows it will update, acquiring a write lock upfront or using an update lock when supported by the database engine can avoid that conversion deadlock pattern.

Index-related deadlocks occur because write operations can lock multiple resources: rows, primary keys, secondary index entries, index ranges, unique keys, or rows checked via foreign keys. Inconsistent access order, wide-range scans, and constraint checks can form wait cycles. Read the deadlock graph to identify the exact resource, owner, and waiter, then adjust lock order, query scope, indexes, or transaction boundaries.

Retries can help a transaction recover after being chosen as the victim, but you must start a new transaction and recompute from fresh data. Good design combines protected invariants, stable access order, short transactions, appropriate indexes, and bounded error handling. That way, the system preserves correctness while minimizing deadlocks and lock-wait overhead.
