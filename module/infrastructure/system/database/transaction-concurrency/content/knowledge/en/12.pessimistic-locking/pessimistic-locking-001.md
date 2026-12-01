# Pessimistic Concurrency Control and When to Use It

**Pessimistic concurrency control** is an approach to organizing transactions based on the assumption that conflicts can occur and must be prevented before transactions modify data concurrently. A transaction acquires a lock on the data or resource it is about to use. Another transaction that wants to perform an incompatible operation must wait, receive an error, or choose a different resource.

For example, two customers book the last seat on a trip at the same time. If both read the remaining seat count and only then update it, they might both believe the seat is still available. With pessimistic control, the first transaction locks the row representing the seat count before checking and decrementing the quantity. The second transaction must wait. Only after the first transaction finishes does the second transaction proceed and check the latest state according to the database engine's semantics.

This strategy fits well when conflicts are likely, data is scarce, or the cost of aborting and retrying a transaction is very high. In return, locks reduce concurrency, can introduce wait time, and can cause deadlocks. Therefore, it is important to choose the right lock scope and keep transactions short.

## 1. Pessimistic Mindset in Concurrency Control

When multiple transactions access the same data, the system must ensure that conflicting operations do not corrupt shared state. There are two common approaches:

- **Pessimistic:** assumes conflicts can happen. A transaction requests a lock before or as it enters the data region that needs protection. Conflicting transactions must wait or fail.
- **Optimistic:** allows multiple transactions to work without holding exclusive locks for most of the time. At write or commit time, the system checks whether the data was modified in a way that invalidates the transaction; if so, the transaction may have to roll back and retry.

Pessimistic control typically uses shared locks and exclusive locks. The lock manager tracks which transaction holds which lock, which transactions are waiting, and decides whether a new request can be granted.

An important principle is **to acquire the lock before relying on the protected data to make a decision**. If an application reads the inventory quantity without locking, computes the new quantity in memory, and only requests a lock when writing, the initial decision may still be based on a stale value.

## 2. Shared Locks and Exclusive Locks

Two fundamental lock types commonly found in relational databases:

- **Shared lock (`S`):** allows a transaction to read data. Multiple transactions can hold shared locks on the same item simultaneously if no exclusive lock is currently held on it.
- **Exclusive lock (`X`):** protects operations that modify data. When a transaction holds an exclusive lock, no other transaction can concurrently acquire an incompatible shared or exclusive lock on the same item.

Basic compatibility table:

| Lock currently held | Request `S` | Request `X` |
|---|---:|---:|
| `S` | Granted | Must wait |
| `X` | Must wait | Must wait |

For example, `T1` holds `S(A)` to read `A`. `T2` can also acquire `S(A)` to read. However, if `T3` requests `X(A)` to update, `T3` must wait until all incompatible shared locks are released. Conversely, when `T1` holds `X(A)`, both shared-lock read requests and exclusive-lock write requests from other transactions must wait.

Some database engines also have intermediate lock modes, update locks, intention locks, or dedicated lock modes for read operations. Exact names and detailed compatibility matrices depend on the engine. The table above is the foundational model for understanding shared and exclusive locks.

## 3. Explicit Locking with SQL

In relational databases, an application can request locks using a locking read statement. A common syntax is `SELECT ... FOR UPDATE` to lock selected rows in preparation for updating them.

For example, the `inventory` table stores product quantities:

| product_id | available |
|---:|---:|
| 501 | 3 |

An order-placement transaction can execute:

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = 501
FOR UPDATE;

-- The application checks that available >= the quantity to order.

UPDATE inventory
SET available = available - 2
WHERE product_id = 501;

COMMIT;
```

`FOR UPDATE` requests locks on matching rows so that other transactions attempting to update or acquire conflicting locks on those rows must wait. Once it holds the lock, the transaction checks the quantity and performs the update within the same transaction. Locks are typically held until the transaction commits or rolls back.

If `T1` has already locked the row for product `501`, `T2` trying to order the same product must wait. After `T1` commits, `T2` continues according to the engine's locking-read rules and checks the remaining quantity. If only one item remains, a request to order two items must be rejected.

The example above is a conceptual pattern. Syntax, snapshot creation timing, handling of rows modified by other transactions, and lock release timing can differ across PostgreSQL, MySQL/InnoDB, SQL Server, Oracle, and other engines. Always check the documentation for the specific engine and version in use.

### Shared Locks for Regions Needing Stable Reads

Some database engines support syntax such as `FOR SHARE` or an equivalent shared-lock form. It is useful when a transaction needs to read a row and ensure that the row is not updated or deleted by another transaction while the logic depends on that value.

For example, a transaction that reads an important configuration status and then executes multiple business steps can acquire a shared lock on the configuration row. Other transactions can still perform compatible reads, but updates to the configuration must wait.

Not every read requires an explicit shared lock. MVCC allows ordinary read queries not to block write transactions in many database engines. Only use a locking read when the application genuinely needs to protect a condition or state between the read point and the completion of its work.

## 4. Business Example: Placing Orders and Deducting Inventory

Suppose a product has only `3` units left. Two concurrent transactions each want to order `2` units. The business rule is that inventory must never become negative and confirmed orders must not exceed the available quantity.

### If Reading Without Locking

An unsafe implementation:

```text
T1: read available = 3
T2: read available = 3
T1: check 3 >= 2, valid
T2: check 3 >= 2, valid
T1: write available = 1
T2: write available = 1
T1: confirm order for 2 items
T2: confirm order for 2 items
```

Two orders are confirmed for a total of four items while the warehouse only had three. If both transactions write `available = 1`, one update overwrites the other; if the system subtracts quantities in another way, the stock count can become negative or the order state still exceeds available inventory. The problem stems from both decisions relying on a stale quantity.

### Using Pessimistic Locking

```text
T1: BEGIN
T1: acquire X lock on inventory(501) row
T1: read available = 3
T1: check 3 >= 2
T1: update available = 1

T2: BEGIN
T2: request X lock on inventory(501) -> must wait

T1: COMMIT -> release lock

T2: granted lock
T2: read latest state per locking-read semantics -> available = 1
T2: check 1 >= 2 -> invalid
T2: ROLLBACK
```

Only one order transaction succeeds. The second transaction reads the state after the first completes and rejects the insufficient-stock request.

The crucial point is that locking, reading, checking, and updating must all reside inside the same transaction. If the application reads before opening the transaction and only then opens a transaction to lock and write, it misses the exact window that needed protection.

### Conditional Update as an Atomic Guard

For some workflows, a single conditional update statement can be used:

```sql
UPDATE inventory
SET available = available - 2
WHERE product_id = 501
  AND available >= 2;
```

The application checks the number of affected rows:

- One row updated: the inventory deduction succeeded.
- Zero rows updated: the product does not exist or the quantity is insufficient, and the cause should be determined according to the data model.

This is an atomic operation enforced by the database and can be a simpler choice for a single-row update. It still relies on the engine's locking and condition evaluation; creating the order, writing order line items, and deducting stock should be placed inside an appropriate transaction to avoid partial states. When business logic must read multiple rows and make a decision based on all of them, explicit locking reads can be easier to control.

## 5. Locking When Transferring Money Between Two Accounts

Money transfer is a classic example because the transaction must check a balance and then update two rows. Suppose `A` transfers `100` to `B`.

```sql
BEGIN;

SELECT id, balance
FROM accounts
WHERE id IN (10, 20)
ORDER BY id
FOR UPDATE;

-- Check that both accounts exist and account 10 has sufficient balance.

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

UPDATE accounts
SET balance = balance + 100
WHERE id = 20;

COMMIT;
```

Both account rows are locked before the application checks and updates them. Any other transaction attempting to transfer money from or to either account must wait for the conflicting lock.

### Why Is Consistent Lock Ordering Needed?

If one transaction transfers from `A` to `B` and another transfers from `B` to `A`, differing lock acquisition orders can create a deadlock:

```text
T1 holds X(A), waits for X(B)
T2 holds X(B), waits for X(A)
```

Neither transaction can proceed unless one of them is aborted. To reduce this risk, all transfer flows should lock accounts in the same deterministic order, such as ascending by `account_id`, regardless of transfer direction.

Lock ordering reduces wait cycles created by transactions operating on the same set of resources. It does not eliminate every deadlock, because a transaction might also lock additional tables or other resources. Therefore, the system still needs deadlock handling and a retry policy.

## 6. Lock Scope and Granularity

Locks can be applied at multiple levels. The broader the lock scope, the easier it is to protect multiple pieces of data at once, but the higher the chance of blocking transactions that do not actually conflict.

| Scope | Description | When useful | Trade-offs |
|---|---|---|---|
| Row | Locks one or a few specific rows | Updating accounts, inventory, orders | Requires querying the right rows and understanding indexes/predicates. |
| Page | Locks a page containing multiple rows | Some engines use it for efficient lock management | Can block transactions on different rows on the same page. |
| Table | Locks the entire table or applies a table-level lock mode | DDL, maintenance operations, or bulk changes | Severely reduces concurrency. |
| Range/predicate | Protects a key range or query condition | Prevents certain race conditions involving ranges and new rows | Support depends on the engine and isolation level. |
| Advisory lock | Locks a logical identifier defined by application convention | Resources that do not map directly to a single row | Effective only if all participating parties follow the same protocol. |

### Row Locks

Row locks are generally well suited for business operations on a single entity. `SELECT ... FOR UPDATE` can lock the rows returned by a query. However, the actual number of rows locked and any auxiliary locks acquired depend on the execution plan, indexes, engine, and isolation level.

If a query lacks a suitable index, the engine may have to scan large amounts of data and lock hold times can increase. Use selective predicates, appropriate indexes, and lock only the rows needed.

### Table Locks and Range Locks

Table locks may be necessary for operations affecting schema structure or most of the data, but they should not be used merely for syntactic convenience. They can force unrelated transactions to wait on one another.

To protect conditions like "no row matches this condition" or "nothing may be inserted into this range", locking an existing row may not be enough. You need to verify the engine's support for range locks, gap locks, predicate locks, unique constraints, or Serializable isolation. A row that does not yet exist cannot be locked via ordinary row locking.

### Advisory Locks

An advisory lock protects a logical resource using an application-defined key, such as `customer:42` or `monthly-report:2026-11`. It is useful when no specific row represents the resource.

Advisory locks do not automatically prevent another program from writing data. If a code path does not acquire the same advisory lock, it can still modify the resource. Consequently, advisory locks only enforce rules when every relevant write path follows the same protocol. Syntax and session/transaction scope of advisory locks vary across database engines.

## 7. Pessimistic Locking in Relation to MVCC and 2PL

MVCC and pessimistic locking are not mutually exclusive. A database engine can use MVCC for ordinary read queries while acquiring locks for `UPDATE`, `DELETE`, or locking reads. In that setup:

- An ordinary snapshot read query can read an older version consistent with its snapshot without waiting on write locks.
- A `SELECT ... FOR UPDATE` query requests locks on the selected rows and may have to wait for a transaction holding an incompatible lock.
- A write transaction typically requires an exclusive lock or equivalent synchronization mechanism to prevent two conflicting modifications from being applied uncontrollably at the same time.

Therefore, one cannot conclude that "an MVCC database has no locks." MVCC manages versions to support consistent reads; locks are still needed for write operations, locking reads, and specific synchronization rules.

2PL (*Two-Phase Locking*) is a protocol governing how transactions acquire and release locks: the growing phase only acquires locks, and the shrinking phase only releases locks. Many pessimistic locking systems use variants of 2PL, especially holding locks until commit or rollback. However, the two concepts are not completely synonymous:

- **Pessimistic control** refers to the strategy of handling conflicts by locking before or during access.
- **2PL** is a specific protocol rule about the order of acquiring and releasing locks.

When reading a database engine's documentation, check which locking protocol and lock retention duration the engine uses. Do not assume all locking reads behave identically across all isolation levels.

## 8. Lock Waits, Timeouts, and Deadlocks

Pessimistic locking can cause a transaction to block. A waiting transaction cannot proceed with the operation requiring the lock until the conflicting lock is released or the request is canceled.

For example:

```text
T1: BEGIN
T1: SELECT ... FOR UPDATE on row A

T2: BEGIN
T2: SELECT ... FOR UPDATE on row A -> WAIT

T1: COMMIT
T2: proceeds or receives an error depending on the engine and row state
```

Lock waiting is normal behavior under contention. However, if a transaction holds locks for too long, many other transactions can queue up and degrade throughput.

### Deadlock

A deadlock occurs when transactions form a wait cycle. Each transaction holds a resource and waits for a resource held by another transaction.

```text
T1 holds A ──── waits for B
   ▲               │
   │               ▼
T2 waits for A ─ holds B
```

The database engine typically detects cycles in the wait-for graph and chooses one transaction as the victim to abort, releasing locks for the remaining transaction. The application must catch the deadlock error, roll back the failed transaction, and consider retrying the entire unit of work if the operation can be safely re-executed.

### Lock Timeout

A lock timeout occurs when a transaction waits longer than a configured limit. Timeout differs from deadlock: a deadlock involves a wait cycle, whereas a timeout simply indicates the request has waited too long. On timeout, the rollback scope depends on the engine and configuration; the application needs to determine whether the transaction is still active or has been aborted before continuing.

### NOWAIT and SKIP LOCKED

Some database engines support options such as:

- `NOWAIT`: if a row to be locked already has an incompatible lock, return an error immediately instead of waiting. Suitable when the application wants fast failure or chooses an alternative path itself.
- `SKIP LOCKED`: skips rows currently locked and returns only rows on which locks can be acquired. Can be used by multiple workers pulling tasks from a queue.

Conceptual example for a job-processing worker:

```sql
BEGIN;

SELECT id
FROM jobs
WHERE status = 'READY'
ORDER BY created_at
FOR UPDATE SKIP LOCKED
LIMIT 1;

-- Mark the job as claimed by this worker.
UPDATE jobs
SET status = 'RUNNING'
WHERE id = :job_id;

COMMIT;
```

Another worker can skip the job locked by the first worker and pick up a different job. Limiting syntax, `LIMIT` ordering, and lock clause placement vary across engines.

`SKIP LOCKED` does not produce a complete, consistent view of all matching rows. It intentionally skips a subset of locked rows, making it suitable for queues or work-distribution tasks, and unsuitable for computing totals, auditing a full dataset, or making business decisions that must inspect every row.

## 9. When Should You Use Pessimistic Concurrency Control?

There is no single contention threshold that fits every application. Consider pessimistic locking when you see the following signs:

### Frequent Conflicts

If many transactions continually update a small set of hot rows, most optimistic transactions may fail and have to rerun. Acquiring locks up front queues transactions directly at the contended resource and avoids doing substantial work only to discover a conflict at the end.

Examples: multiple agents handling the same account, a product with very low stock, or a record representing the state of a single workflow.

### High Rollback and Retry Cost

A transaction may involve multi-step calculations or multiple data operations depending on earlier reads. If a conflict is detected at the end, the entire sequence must be rerun. Locking early can reduce the amount of wasted work.

This is only beneficial if lock hold times remain short enough. A very long transaction can force a wave of other transactions to wait, making the wait cost greater than the retry cost.

### Scarce Resources or Hard Limits

Examples:

- The last seat on a flight or event.
- Limited inventory quantity.
- A budget or quota that can be consumed by multiple concurrent requests.
- A job that must be claimed by only one worker at a time.
- A workflow that permits only one state transition at a time.

In these scenarios, locks help serialize decisions on the shared resource before the application confirms the outcome.

### Decisions Dependent on Newly Read Data

If a transaction must read one or more rows, check a condition, and then update based on that condition, locking before reading protects the window between the check and the write. Locking only at the write step means the transaction could have decided based on stale state.

### Distributing Work Across Multiple Workers

A database-backed queue can use locking reads so workers claim one job without picking the same row. `SKIP LOCKED` is an option in engines that support it when the goal is to distribute rows not already locked by other workers.

## 10. When Should You Not Default to Pessimistic Locking?

Pessimistic locking is not the best solution for every case.

- **Rare conflicts:** if most transactions update different rows, acquiring locks upfront adds overhead while scarcely reducing rollbacks. Optimistic updates with a version column or conditional checks may be more suitable.
- **Read-heavy, write-light workloads:** ordinary MVCC snapshot reads run well in parallel without locking reads. Locking every row just to read it unnecessarily reduces concurrency.
- **Long-running transactions:** holding locks while making HTTP calls, sending emails, waiting on user input, or running heavy computations blocks other transactions. Narrow the locked section or redesign the workflow.
- **Extremely hot resources:** if every transaction must lock a single row, that row becomes a bottleneck. Consider partitioning, batching, atomic updates, or redesigning the data model.
- **Uncontrolled write paths:** advisory locks or application-level locks do not protect data if another service bypasses the protocol. Enforce constraints at the database level or ensure all write paths share the same mechanism.

If data sees low contention and conflicts can be detected via a version column, an optimistic approach can achieve higher throughput. If data sees high contention and decisions must be protected before writing, a pessimistic approach is usually more predictable.

## 11. Comparing Pessimistic and Optimistic Control

| Criterion | Pessimistic | Optimistic |
|---|---|---|
| Assumption | Conflicts are likely; lock upfront | Conflicts are rare enough to verify later |
| Mechanism | Acquire locks; conflicting transactions wait or fail | Read/work first; validate version or dependencies at write/commit |
| Primary cost | Lock waiting, lock management, deadlocks | Rollbacks, retries, and redone work |
| Best fit | Hot resources, high contention, decisions requiring serialization | Low contention, read-heavy workloads, independent updates |
| Risks | Blocking, deadlocks, lock contention | Repeated retries under high contention, mishandled version conflicts |
| Example | `SELECT ... FOR UPDATE` | `UPDATE ... WHERE version = :oldVersion` |

An optimistic update using a version column:

```sql
UPDATE documents
SET content = :newContent,
    version = version + 1
WHERE id = :id
  AND version = :oldVersion;
```

If the number of updated rows is `0`, the version has changed or the row no longer exists; the application must re-read and decide whether to retry or report a conflict. This detects conflicts at write time, unlike locking the row before reading.

The two approaches can also be combined. For example, an application can use MVCC for normal reads, optimistic versioning for most updates, and `FOR UPDATE` for specific flows that need to lock a resource before checking.

## 12. Safe Implementation Principles

### Keep Transactions Short

Acquire locks as early as needed within the protected region, but hold them only for as long as truly necessary. Never open a transaction and then wait for user confirmation, call external services, or process large files before committing.

A structure that is usually easy to manage:

```text
1. Prepare input data outside the transaction if possible.
2. BEGIN.
3. Acquire the necessary locks.
4. Read the protected state.
5. Verify business invariants.
6. Execute the related updates.
7. COMMIT.
8. Perform external side effects using an appropriate mechanism.
```

If messages must be sent in sync with a transaction, consider a transactional outbox rather than sending directly before commit and risking a rollback mismatch.

### Acquire Locks in a Consistent Order

If a transaction requires multiple rows, define a deterministic lock order—for instance, by resource type and then ascending primary key. Every business flow that might lock the same dataset should follow that order to reduce deadlocks.

### Lock Only the Data Needed

The broader the query, the larger the number of rows or lock range may be. Use suitable indexes, clear predicates, and avoid locking an entire table when only a few rows are needed. Inspect execution plans and the engine's actual locking behavior.

### Set Timeouts and Handle Errors

Configure wait timeouts aligned with SLAs. Distinguish between lock timeouts, deadlocks, serialization failures, and business errors. For errors requiring transaction abort, perform a full rollback before retrying with a new transaction. Retries should be bounded, use backoff where appropriate, and avoid repeating external side effects outside the database.

### Do Not Confuse Row Locks with Condition Locks

Locking an existing row does not necessarily prevent another transaction from inserting a new row matching the same query predicate. If you need to enforce a rule like "no duplicate record within this range", prefer a unique constraint when possible; otherwise, consider range/predicate locks or Serializable isolation depending on engine capabilities.

### Check ORM and Connection Pool Behavior

An ORM might issue an ordinary `SELECT` even when source code expresses update intent, or only acquire locks at flush time. Inspect the actual SQL emitted and transaction boundaries. Connection pools must also return connections in a clean transaction state; never leave open transactions or locks when a connection is reused.

## 13. How to Analyze a Scenario for Pessimistic Locking

When designing or reviewing a concurrent workflow, answer these questions in order:

1. **What invariant must be protected?** For example, non-negative stock, not exceeding capacity, or no two workers claiming the same job.
2. **Which rows or resources determine the invariant?** Identify specific rows, row sets, value ranges, or logical resources.
3. **Where can transactions conflict?** Identify read and write operations and when they run concurrently.
4. **Can locks be acquired before making the decision?** If locking only happens at write time, previously read data may already be stale.
5. **What is the smallest lock scope sufficient for protection?** Choose row, range, table, or advisory locks based on engine semantics.
6. **Is the lock acquisition order consistent?** If multiple resources are involved, define a shared order to reduce deadlocks.
7. **How does the application handle waiting and errors?** Are timeouts, rollbacks, retries, and diagnostic logs in place?
8. **Can constraints or atomic updates replace explicit locking?** Let the database enforce rules where it is best suited.
9. **What concurrency tests are needed?** Use two or more independent connections and barriers to reproduce exact read, lock, write, and commit timings.

A test that merely runs transactions sequentially does not prove that locking works properly under contention. You must control execution ordering and verify that the second transaction genuinely waits or receives the expected conflict outcome by design.

## 14. Conclusion

Pessimistic concurrency control uses locks to protect data before a transaction makes decisions or applies modifications. It is especially useful when many transactions contend for the same resource, when data is scarce, or when rollback and retry costs are high. `SELECT ... FOR UPDATE`, shared locks, range locks, and advisory locks are tools you can apply depending on the database engine and the invariant being protected.

Locks also introduce costs: transactions must wait, deadlocks can arise, and a hot row can become a performance bottleneck. Good design requires identifying the exact data to protect, locking before relying on that data, keeping transactions short, standardizing lock acquisition order, and handling timeouts/deadlocks with rollbacks and safe retries. When conflicts are rare, optimistic updates or atomic update statements may be a better fit. The final decision should rest on contention frequency, business invariants, the engine's locking semantics, and concurrency testing results.
