# When to Choose Explicit Locking or SERIALIZABLE Instead of Snapshots

Snapshot isolation lets a transaction read data from a consistent snapshot while other transactions continue writing new versions. This approach eliminates many situations where readers must wait for writers and fits read-heavy workloads well. However, a consistent snapshot is not synonymous with every execution schedule being equivalent to a serial execution order.

When a business rule depends on multiple rows or a set of rows, two transactions can both read a valid state and then update different rows in a way that causes the final state to violate the rule. This is the **write skew** pattern common under snapshot isolation. In such cases, you may need explicit locking so transactions coordinate on a shared resource, or the `SERIALIZABLE` isolation level so the DBMS guarantees outcomes equivalent to a serial order.

The choice should start from the data invariant to protect. If a declarative constraint such as `UNIQUE`, `FOREIGN KEY`, or `CHECK` can express the rule, prefer letting the DBMS enforce that constraint. If you need to coordinate around a specific resource with a well-known lock scope, explicit locking may fit. If correctness depends on multiple reads, query predicates, or relationships across many rows that are hard to lock manually in full, `SERIALIZABLE` is usually the safer choice.

## 1. What Does Snapshot Isolation Guarantee?

Under snapshot isolation, a transaction reads data according to a snapshot fixed at a point in time. Changes committed before the snapshot can be seen; changes committed afterward generally do not appear in the active snapshot. Writing transactions create new versions, while the DBMS retains old versions long enough for active snapshots to keep reading consistently.

This delivers several benefits:

- Read statements can avoid waiting on many ongoing write operations.
- A transaction can read multiple rows from the same consistent state.
- Old versions allow readers and writers to operate concurrently in many scenarios.
- For read-heavy workloads, snapshots can improve throughput and reduce blocking.

However, snapshot isolation typically detects or prevents only certain direct write conflicts. If two transactions update the same row, the DBMS may make one transaction wait or raise a conflict error. If each transaction updates a different row, both can commit even though earlier reads produced decisions that become invalid when combined.

That is why we must distinguish:

- **Snapshot consistency:** a transaction sees a set of versions matching its snapshot.
- **Conflict serializability:** a schedule can be transformed into a serial order by swapping non-conflicting operations.
- **Serializability:** the outcome of a schedule is equivalent to some serial execution order of the transactions.

Snapshot isolation does not guarantee serializability in all cases. Different DBMSs name isolation levels differently, so verify the actual behavior of your DBMS. For instance, PostgreSQL `REPEATABLE READ` uses snapshot isolation and can allow serialization anomalies; PostgreSQL `SERIALIZABLE` adds mechanisms to detect dangerous dependencies. Never infer that identical names like `REPEATABLE READ` share the same implementation across all products.

## 2. Write Skew: Two Individually Valid Snapshots Produce an Invalid Combined Result

Suppose a shift must always have at least one doctor on call. The `doctor_on_call` table stores each doctor's on-call status:

| shift_id | doctor_id | on_call |
|---|---|---|
| 10 | A | true |
| 10 | B | true |

T1 and T2 both start under snapshot isolation. T1 checks and sees two doctors on call, so it decides to let A go off call. T2 also checks and sees two doctors on call, so it decides to let B go off call.

```text
T1                                      T2
-----------------------------------     -----------------------------------
Reads doctors on call = 2               Reads doctors on call = 2
Sets A.on_call = false                  Sets B.on_call = false
COMMIT                                  COMMIT
```

The two transactions write to two different rows, so there is no direct write conflict on the same row. Both can commit. The final state leaves zero doctors on call, violating the business rule.

This is write skew: each transaction makes a decision based on its own valid snapshot, yet the independent updates combine to break a shared invariant. A consistent snapshot does not automatically lock the entire set of rows read by a query predicate.

Illustrative SQL example under PostgreSQL `REPEATABLE READ`:

```sql
-- T1
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT count(*)
FROM doctor_on_call
WHERE shift_id = 10 AND on_call;
-- Result: 2

UPDATE doctor_on_call
SET on_call = false
WHERE shift_id = 10 AND doctor_id = 'A';

COMMIT;
```

```sql
-- T2 running concurrently with T1
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT count(*)
FROM doctor_on_call
WHERE shift_id = 10 AND on_call;
-- Can also see result: 2

UPDATE doctor_on_call
SET on_call = false
WHERE shift_id = 10 AND doctor_id = 'B';

COMMIT;
```

The two `UPDATE` statements target two different rows. PostgreSQL Repeatable Read can allow both to commit in this schedule. Exact behavior in other DBMSs may differ; what matters is recognizing that `count(*) >= 1` depends on multiple rows, whereas the transactions do not write the same row to trigger a direct conflict.

## 3. First Check Whether a Constraint Can Be Used

Declarative constraints are usually the simplest and most reliable way to protect data invariants.

- `PRIMARY KEY` and `UNIQUE` enforce uniqueness of one or more key values.
- `FOREIGN KEY` enforces references to valid rows.
- `CHECK` enforces conditions on values within the row being checked.
- `NOT NULL` prevents missing values in required columns.

For example, if the rule is that each user may have only one registration record for an event, use a unique constraint:

```sql
ALTER TABLE registration
ADD CONSTRAINT uq_registration_event_user
UNIQUE (event_id, user_id);
```

Two transactions concurrently registering the same user for the same event are coordinated by the DBMS via the unique constraint. The application handles the unique constraint violation error according to business rules.

A `CHECK` constraint generally only inspects data of that individual row. You cannot rely on an ordinary `CHECK` to count rows across the table and ensure total doctors on call never drops below one. Multi-row invariants require an appropriate data model or synchronization mechanism.

If a rule can be modeled as a DBMS-supported constraint, constraints typically prevent bugs caused by an application write path forgetting to acquire a lock. If not, consider explicit locking or `SERIALIZABLE`.

## 4. When Should You Choose Explicit Locking?

Explicit locking fits when the application clearly knows the resource to protect and can define a stable lock scope. Instead of merely reading a snapshot and hoping other transactions do not alter the condition, the transaction actively requests a lock on the row or representative resource before checking and updating.

Commonly suitable cases:

- Updating a single inventory row, wallet, or account balance operated on by many transactions.
- Claiming a job from a queue so only one worker processes it at a time.
- Coordinating operations on a predetermined group of resources.
- Protecting a multi-row invariant with a guard row or application lock following a clear convention.
- Needing to lock a specific row to read its latest value and make a write decision within the same transaction.

Explicit locking is a pessimistic choice: the transaction requests access before executing work that might conflict. If another transaction holds an incompatible lock, it waits instead of letting both execute and resolving conflicts later.

### 4.1. Lock the Inventory Row Before Checking

Suppose a product has 5 units remaining and multiple orders can be placed simultaneously. Each transaction needs to read quantity, check sufficient stock, and deduct quantity.

In PostgreSQL, the inventory row can be locked with `SELECT ... FOR UPDATE`:

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 42
FOR UPDATE;

-- Application checks quantity >= requested amount.

UPDATE inventory
SET quantity = quantity - 3
WHERE product_id = 42;

COMMIT;
```

`FOR UPDATE` requests the appropriate row lock and holds it until the transaction ends. Another transaction wanting to lock the same row for update must wait. After the first transaction commits, the next transaction proceeds and can inspect the updated quantity.

For a single inventory row, you can place the condition directly in the update statement so the DBMS performs the check and change atomically:

```sql
UPDATE inventory
SET quantity = quantity - 3
WHERE product_id = 42
  AND quantity >= 3;
```

The application checks the updated row count. If it is 0, the product does not exist or insufficient quantity remains. This approach is often cleaner when the entire invariant depends on a single row. Explicit locking is more useful when the workflow must read multiple values or coordinate multiple operations before updating.

### 4.2. Use a Guard Row to Protect a Multi-Row Invariant

For the on-call doctor example, you can create a row representing the shift:

```sql
CREATE TABLE shift_guard (
    shift_id bigint PRIMARY KEY
);
```

Every transaction changing on-call status must lock the same guard row before counting and updating:

```sql
BEGIN;

SELECT shift_id
FROM shift_guard
WHERE shift_id = 10
FOR UPDATE;

SELECT count(*)
FROM doctor_on_call
WHERE shift_id = 10 AND on_call;

-- Allow a doctor to go off call only if the post-update count remains >= 1.

UPDATE doctor_on_call
SET on_call = false
WHERE shift_id = 10 AND doctor_id = 'A';

COMMIT;
```

If T1 holds the guard lock for shift 10, T2 must wait before reading and deciding to change the same shift's status. Once T1 commits, T2 acquires the lock and reads the newer committed state, observing that the condition has changed.

This strategy works only if **every write path capable of affecting the invariant follows the same guard-locking protocol**. Another background job or API updating `doctor_on_call` while bypassing the guard row can still break the rule.

The guard row must also exist before locking. `SELECT ... FOR UPDATE` cannot lock a non-existent row. If the representative resource might not yet exist, create it or ensure its existence through a safe mechanism before starting the dependent work.

### 4.3. Locking Existing Rows Does Not Protect Non-Existent Rows

A common mistake is querying for rows matching a condition and locking them, only for the result set to be empty. For example:

```sql
SELECT *
FROM reservation
WHERE room_id = 8
  AND starts_at = TIMESTAMP '2026-12-01 09:00:00'
FOR UPDATE;
```

If no reservation exists yet, the statement locks zero rows. Two transactions can both see an empty result and both insert a new reservation, unless a unique/exclusion constraint or suitable range-locking mechanism is present.

DBMSs handle range and predicate locking differently. PostgreSQL `SELECT FOR UPDATE` locks rows found; it is not a general gap lock like some InnoDB next-key locking mechanisms. If you need to protect conditions over non-existent rows, consider constraints, guard rows, advisory locks, or `SERIALIZABLE` depending on the DBMS.

### 4.4. Explicit Locking Requires Clear Scope and Ordering

When a transaction locks multiple rows, other transactions may wait. If T1 locks A then B while T2 locks B then A, the two can deadlock. Always lock resources in a consistent order, such as ascending ID order.

Keep transactions short and lock only the resources truly needed. Never make network calls, wait on users, or process large files while holding locks. Design retries for deadlocks and lock timeouts if the DBMS can raise those errors.

## 5. When Should You Choose SERIALIZABLE?

`SERIALIZABLE` is the highest isolation level in standard SQL. Its goal is to ensure committed results are equivalent to some serial execution order of transactions, as if each transaction ran sequentially without overlap.

This level fits when correctness depends on relationships between multiple reads and writes, especially when the data scope is defined by query predicates that change over time.

Consider `SERIALIZABLE` when:

- A transaction checks a sum, count, or existence over a set of rows and then updates part of that set.
- A business invariant depends on multiple rows with no stable representative row to lock.
- Multiple queries read conditions before deciding to write, and concurrent transactions could invalidate those conditions.
- Accurately enumerating all rows or data ranges to lock is difficult and prone to missed write paths.
- Correctness outweighs avoiding retries or maximizing raw concurrency.

`SERIALIZABLE` lets the application express requirements at the transaction level: the DBMS is responsible for detecting or preventing non-serializable schedules using its product-specific mechanisms.

### 5.1. Solving Write Skew with SERIALIZABLE

In the on-call doctor example, if T1 and T2 run at Serializable, the DBMS must prevent both from committing in a schedule that creates a state not equivalent to any serial order.

In PostgreSQL, `SERIALIZABLE` uses Serializable Snapshot Isolation (SSI). Transactions can still read from snapshots and do not necessarily lock every read row pessimistically. PostgreSQL tracks read/write dependencies that could produce a serialization anomaly. If a dangerous dependency structure is detected, the system can abort one transaction with a serialization error so the application can rerun it.

```sql
-- T1
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT count(*)
FROM doctor_on_call
WHERE shift_id = 10 AND on_call;

UPDATE doctor_on_call
SET on_call = false
WHERE shift_id = 10 AND doctor_id = 'A';

COMMIT;
```

```sql
-- T2 running concurrently
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT count(*)
FROM doctor_on_call
WHERE shift_id = 10 AND on_call;

UPDATE doctor_on_call
SET on_call = false
WHERE shift_id = 10 AND doctor_id = 'B';

COMMIT;
```

One of the two transactions can be aborted with a serialization failure instead of both committing. The application must catch the corresponding error and retry the **entire transaction**, starting from the first read so decisions are recomputed on a fresh snapshot.

Never rerun only the final `UPDATE` statement. Rerunning only the write could still use a decision computed from the stale snapshot and defeat the goal of Serializable.

### 5.2. SERIALIZABLE Does Not Necessarily Mean Every Operation Locks and Waits

An isolation level name describes a guarantee about outcomes, not a requirement that every DBMS use the same implementation technique.

- Some systems use range locks or predicate/range locking to block conflicting schedules.
- PostgreSQL uses SSI over snapshots to detect dependencies that could form non-serializable schedules, then aborts a transaction when necessary.
- Other DBMSs may combine locks, conflict checks, and custom detection mechanisms.

Therefore, when enabling `SERIALIZABLE`, an application may encounter blocking, deadlocks, or serialization failures depending on the DBMS and schedule. Do not assume every transaction will simply wait until it can run serially; some systems proactively abort transactions to preserve correctness.

## 6. Comparing Snapshot Isolation, Explicit Locking, and SERIALIZABLE

| Criterion | Snapshot isolation | Explicit locking | SERIALIZABLE |
|---|---|---|---|
| Goal | Consistent snapshot reads, allowing concurrent readers/writers | Coordinate access to designated resources | Guarantee outcomes equivalent to a serial execution order |
| Conflict handling | Usually detects direct write conflicts; can allow write skew | Conflicting transactions must wait or fail per DBMS rules | DBMS prevents or detects non-serializable schedules; may wait or abort transactions |
| Protection scope | Snapshots and DBMS conflict rules | Rows, ranges, or resources properly locked by the application | Read/write dependencies within transactions per DBMS model |
| Typical overhead | Retaining old versions, version store/undo, write conflict handling | Blocking, deadlocks, and lock management overhead | Conflict tracking, blocking, or retries from serialization failures |
| Best suited for | Read-heavy workloads, consistent reporting, few cross-row invariants | Hot resources, narrow lock scope, clear coordination protocol | Complex invariants across multiple rows or predicates hard to lock manually |

No option is always fastest. Explicit locking can cost less than Serializable when only one row or a small resource group needs protection. Serializable can reduce design bugs from missed write paths, yet retry or blocking overhead can rise under high contention. Snapshot isolation can yield great throughput, but requires constraints or extra mechanisms for cross-row invariants.

## 7. SERIALIZABLE and Explicit Locking Can Be Used Together

The two mechanisms are not mutually exclusive. An application can run under `SERIALIZABLE` and still explicitly lock a hot resource to control ordering or reduce conflict rates. Conversely, an application using snapshot isolation can lock a guard row to protect a specific invariant.

However, do not add locks arbitrarily. Incorrectly scoped locks can increase blocking without protecting the invariant. When combining mechanisms, clearly define:

- Which resource represents the invariant?
- Do all transactions capable of altering the invariant acquire the same lock?
- Is the lock acquired before reading conditions or after deciding?
- Are locks acquired in a consistent order?
- If a Serializable abort or deadlock occurs, how does the application retry the entire unit of work?

In PostgreSQL SSI, `SELECT FOR UPDATE` can lock a specific row when coordination with other transactions is needed. However, it is no substitute for understanding predicate dependencies tracked by Serializable. An explicit lock protects only the locked resource; it does not automatically lock every row that might match a query condition.

## 8. Implementation Differences Across DBMSs

Isolation level names can match while snapshot and Serializable implementations differ. When designing, consult the documentation for the exact DBMS and version you run.

### 8.1. PostgreSQL

- `READ COMMITTED` typically creates a snapshot per statement.
- `REPEATABLE READ` uses a stable transaction-level snapshot and can allow serialization anomalies.
- `SERIALIZABLE` adds Serializable Snapshot Isolation (SSI), tracking dependencies and potentially aborting transactions with SQLSTATE `40001`.
- `SELECT ... FOR UPDATE` locks rows found; it does not automatically create general gap locks for non-existent rows.

### 8.2. MySQL InnoDB

InnoDB uses MVCC/read views for consistent reads and combines row locks, gap locks, or next-key locks depending on isolation level, statement, and access path. Under `REPEATABLE READ`, locking reads and write operations can lock index ranges broader than existing rows. `SELECT ... FOR UPDATE` is a locking read, distinct from a regular consistent read.

InnoDB's `SERIALIZABLE` changes read handling to strengthen protection against concurrent access, typically increasing locking and blocking. Inspect query execution plans and indexes because lock scope depends on how the DBMS locates rows.

### 8.3. SQL Server

SQL Server offers traditional lock-based isolation levels as well as row-versioning options like Read Committed Snapshot Isolation (RCSI) or Snapshot Isolation. Snapshot Isolation can experience write skew if transactions update different rows based on a shared condition.

SQL Server `SERIALIZABLE` can use key-range locks to protect query ranges. Hints such as `UPDLOCK` or `HOLDLOCK` alter how locks are acquired and held; use them with accurate semantics and indexing, as lock scope can be broader than expected.

### 8.4. Oracle

Oracle provides undo-based consistent reads and row-locking mechanisms. `SERIALIZABLE` uses a transaction-level snapshot and can raise an error when a transaction attempts to modify data changed by another transaction after its snapshot. Explicit locking can be used when an application needs to serialize update rights on a specific row or resource.

Syntax examples in this lesson primarily use PostgreSQL. Never copy `FOR UPDATE` syntax, isolation levels, or error handling verbatim to another DBMS without checking its documentation.

## 9. Proper Error Handling and Retries

When using `SERIALIZABLE`, applications must treat serialization failures as a normal possible outcome under contention. Roll back the failed transaction and rerun the entire unit of work inside a new transaction.

Pseudocode:

```text
for attempt in 1..MAX_RETRIES:
    begin transaction at SERIALIZABLE
    try:
        read all values used for the decision
        validate business invariant
        perform writes
        commit
        return success
    catch serialization_failure:
        rollback
        if attempt == MAX_RETRIES:
            return retryable_error
        wait briefly with bounded backoff
```

In PostgreSQL, serialization failure typically has SQLSTATE `40001`. Deadlock detected typically has SQLSTATE `40P01`. The two errors have different causes, yet both can require rolling back and retrying the entire transaction if the operation is safe to rerun.

Each retry must recompute all read data and business decisions. Never reuse values computed in a previous attempt. If a transaction performs external side effects such as sending emails, calling payments, or emitting events, prevent repeating those effects on retry. Use a transactional outbox, idempotency keys, or execute effects only after commit under a suitable protocol.

When using explicit locks, applications must also handle deadlock victims and lock timeouts. Retrying does not replace fixing lock ordering that causes deadlocks; if the same schedule repeats, retries can keep failing.

## 10. Choosing by Business Scenario

### Scenario A: Updating a Single Balance or Inventory Row

If all decisions depend on a single row, a conditional update statement or `SELECT FOR UPDATE` may suffice. Narrow lock scope lets transactions on independent products/accounts proceed concurrently.

### Scenario B: Ensuring Total Rows Matching a Condition Do Not Exceed a Threshold

Examples include capping room bookings, attendees, or minimum on-call doctors. If a constraint or atomically updated counter/guard row works, consider that approach. If the condition relies on a dynamic row set hard to lock completely, `SERIALIZABLE` can protect the rule better.

### Scenario C: Claiming a Job from a Queue

Explicit locking is usually suitable because the application wants one worker to claim one specific row. PostgreSQL supports `FOR UPDATE SKIP LOCKED` for job picking that skips rows already locked by other workers:

```sql
BEGIN;

SELECT job_id
FROM job_queue
WHERE status = 'READY'
ORDER BY priority DESC, job_id
FOR UPDATE SKIP LOCKED
LIMIT 1;

-- Mark the job as claimed in the same transaction.
UPDATE job_queue
SET status = 'RUNNING'
WHERE job_id = :job_id;

COMMIT;
```

`SKIP LOCKED` fits queues because a worker can take another row instead of waiting on a row currently being processed. It is not suitable for general business queries: the result intentionally omits locked rows and therefore does not represent a complete snapshot of the entire dataset.

### Scenario D: Checking Multiple Conditions Then Updating Multiple Tables

If conditions are interdependent and hard to enumerate completely for locking, Serializable usually expresses correctness requirements more cleanly. In return, the application must implement retries and monitor serialization failure rates.

### Scenario E: Exclusive Access to a Logical Resource Not Mapped to a Single Row

You can use a guard row or an advisory lock if supported by the DBMS. An advisory lock is an application-defined lock keyed by a logical identifier; the DBMS does not inherently know which business invariant is being protected. Every participating component must obey the same advisory lock acquisition and release convention.

## 11. Decision Workflow

Use the following sequence when designing a read-then-write transaction:

1. **State the invariant precisely.** Example: a shift always has at least one doctor on call; inventory quantity is non-negative; a room has no two overlapping bookings.
2. **Check constraints.** If `UNIQUE`, `CHECK`, foreign keys, exclusion constraints, or schema modeling can protect it directly, use constraints.
3. **Identify the conflict scope.** Does the rule depend on one row, a guard row, an index range, or a dynamic set of rows?
4. **If the scope is narrow and stable, consider explicit locking.** Acquire locks before reading conditions, lock all relevant resources, and keep transactions short.
5. **If the scope depends on predicates or is hard to enumerate fully, consider SERIALIZABLE.** Ensure the application retries the entire transaction when the DBMS reports a serialization failure.
6. **Measure behavior under concurrent load.** Monitor blocking, deadlocks, serialization failures, wait times, and throughput.
7. **Audit all write paths.** A locking protocol is only correct if every write path capable of breaking the invariant follows it.

## 12. Common Mistakes

- **Assuming consistent snapshots mean serializable.** Snapshots can still allow write skew when transactions update different rows.
- **Locking existing rows and assuming new rows are also protected.** `FOR UPDATE` on an empty result does not lock a non-existent row; you need constraints, suitable range locks, guards, or Serializable.
- **Acquiring locks after reading and deciding.** Another transaction can alter the condition between your read and lock acquisition.
- **Only part of the application uses the guard lock.** A single write path bypassing the protocol can break the invariant.
- **Rerunning only the final statement after a serialization failure.** You must rerun the entire transaction to re-read state and recompute decisions.
- **Assuming SERIALIZABLE always blocks instead of aborting.** Implementations vary; PostgreSQL SSI can abort transactions to prevent non-serializable schedules.
- **Enabling SERIALIZABLE for all transactions without monitoring.** Higher isolation can increase blocking, retries, or conflict-detection overhead. Measure on realistic workloads.
- **Holding locks while waiting on networks or users.** This prolongs blocking and raises deadlock risk.

## 13. Key Takeaways

- Snapshot isolation enables consistent reads and higher concurrency, yet does not guarantee serializability; write skew can occur when transactions read the same condition and write different rows.
- Prefer constraints whenever the invariant can be expressed as a DBMS constraint.
- Choose explicit locking when coordination resources are clearly known, locks can be acquired before reading conditions, and every write path follows the same protocol.
- A guard row or advisory lock can represent a multi-row invariant, but must be used by all involved transactions.
- Choose `SERIALIZABLE` when correctness depends on multiple rows or predicates hard to lock manually; prepare to handle serialization failures by retrying the entire transaction.
- `SERIALIZABLE` is not implemented identically across DBMSs. PostgreSQL uses SSI; InnoDB and SQL Server use range-locking mechanisms; Oracle has its own snapshot and conflict rules.
- Explicit locking and Serializable can be combined, provided lock scope, lock order, lock hold time, and retry strategy are well defined.

When choosing a concurrency mechanism, start from the business invariant and the transactions that can modify it concurrently. Snapshots fit when consistent reads suffice; explicit locking fits when a clear coordination resource exists; Serializable fits when the DBMS must guard complex read-and-write relationships. The goal is ensuring committed state always satisfies business rules while maintaining concurrency suited to real-world load.
