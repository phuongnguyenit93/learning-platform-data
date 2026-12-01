# PostgreSQL: Row Locks, Advisory Locks, and SERIALIZABLE with SSI

PostgreSQL provides several transaction coordination mechanisms, each addressing a different class of conflict. Row locks protect specific records when a transaction reads and then updates them. Advisory locks let applications coordinate resources identified by custom conventions. At the `SERIALIZABLE` level, PostgreSQL uses Serializable Snapshot Isolation (SSI) to detect read-write dependencies that could produce a non-serializable schedule.

These three mechanisms are not interchangeable. Row locks fit when specific rows must be protected; advisory locks fit when multiple execution paths must follow a shared logical lock; SSI fits when correctness depends on all read-write relationships and predicates observed by a transaction. Sound design starts from business invariants, picks the right mechanism, and handles the contention errors that may occur.

## 1. The Landscape of Lock Types in PostgreSQL

PostgreSQL has locks at multiple levels:

- **Table-level locks:** coordinate operations on relations (tables, indexes, and certain related objects). For example, `INSERT`, `UPDATE`, and `DELETE` acquire `ROW EXCLUSIVE` on the table; locking reads such as `SELECT ... FOR UPDATE` acquire `ROW SHARE` on the table.
- **Row-level locks:** protect specific rows from conflicting updates or deletes. Row lock modes have differing conflict levels.
- **Predicate locks in Serializable:** represented internally by PostgreSQL using `SIReadLock` to track read data and detect dependencies. This is a tracking mechanism, not a conventional blocking lock.
- **Advisory locks:** locks explicitly requested by the application using a single 64-bit integer or a pair of 32-bit integers as an identifier key. PostgreSQL has no built-in knowledge of the business resource behind those numbers.

Do not assume that `SELECT ... FOR UPDATE` acquires only a single row lock and nothing else. A single statement can simultaneously acquire table locks, row locks, index locks, or locks supporting constraint checks. Distinguish the lock types and the resources each protects.

## 2. Row Lock Modes

PostgreSQL provides four common row lock modes:

| Mode | Primary Meaning | Other Operations That Can Be Blocked |
|---|---|---|
| `FOR KEY SHARE` | Protects referenced keys from being deleted or modified. | `DELETE` and `UPDATE` that alter referenced key columns. |
| `FOR SHARE` | Allows shared reading and prevents updating/deleting the row while held. | Updating modes `FOR NO KEY UPDATE` and `FOR UPDATE`. |
| `FOR NO KEY UPDATE` | Locks the row for updating without requiring the strongest key-protection lock. | Another conflicting update/delete; compatible with `FOR KEY SHARE`. |
| `FOR UPDATE` | Strongest mode, protecting the row from all conflicting row-lock operations. | All other row lock modes. |

Compatibility summary among row lock modes:

| Held Lock \ Requested | KEY SHARE | SHARE | NO KEY UPDATE | UPDATE |
|---|---:|---:|---:|---:|
| KEY SHARE | Yes | Yes | Yes | No |
| SHARE | Yes | Yes | No | No |
| NO KEY UPDATE | Yes | No | No | No |
| UPDATE | No | No | No | No |

`FOR UPDATE` is often the strongest choice, but it is not always necessary. If you only need to prevent a row from being deleted or having its key changed while still allowing updates to non-key columns, `FOR KEY SHARE` may be more appropriate. Choosing the weakest mode that still preserves the invariant improves concurrency.

PostgreSQL automatically selects the row lock mode for `UPDATE` based on which columns are modified. Updates that modify key columns may acquire a stronger lock than updates to non-key columns. Foreign key checks also use corresponding parent-row protection to prevent a referenced key from disappearing mid-check.

## 3. Using SELECT FOR UPDATE to Protect Rows Before Writing

For example, two requests may simultaneously attempt to debit an account. The transaction must lock the account row before reading the balance and making a decision:

```sql
BEGIN;

SELECT account_id, balance
FROM account
WHERE account_id = 42
FOR UPDATE;

-- Application verifies balance >= :amount.

UPDATE account
SET balance = balance - :amount
WHERE account_id = 42;

COMMIT;
```

`FOR UPDATE` locks the selected row until the transaction ends. Another transaction wanting to update or acquire a conflicting lock on the same row must wait. Once the first transaction commits, the waiting transaction proceeds according to its isolation level rules and can see the new version.

If you only need a conditional subtraction, an atomic statement can be more concise:

```sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = 42
  AND balance >= :amount;
```

Check the affected row count to determine whether the deduction succeeded. Use explicit row locking when the application must read multiple values, perform multi-step decisions, and then write to the same resource. Use conditional updates when the invariant can be enforced directly within a single statement.

### 3.1. NOWAIT

`NOWAIT` instructs PostgreSQL to raise an error immediately if the required row lock cannot be acquired, rather than waiting:

```sql
SELECT order_id, status
FROM orders
WHERE order_id = :order_id
FOR UPDATE NOWAIT;
```

This is useful when business logic wants to return a "currently being processed" message or let the user retry later. Note that `NOWAIT` applies to row locks; table-level locks are still requested normally and may wait.

### 3.2. SKIP LOCKED

`SKIP LOCKED` skips rows currently locked by another transaction:

```sql
SELECT job_id
FROM job_queue
WHERE status = 'PENDING'
ORDER BY job_id
LIMIT 20
FOR UPDATE SKIP LOCKED;
```

This is a strong fit for multi-worker queues: each worker can claim different rows without waiting on rows currently claimed by another worker. However, the result is not a complete snapshot of all matching rows. It skips locked rows and does not guarantee strict FIFO order.

Like `NOWAIT`, `SKIP LOCKED` only changes row-lock waiting behavior; table locks are still acquired normally. Update the claim status and commit within the same transaction, then process the job outside the claim transaction.

## 4. Row Locks Do Not Automatically Protect Predicates

Suppose a class has limited capacity and a transaction checks enrollment count:

```sql
SELECT COUNT(*)
FROM enrollment
WHERE class_id = :class_id;
```

If another transaction inserts a new enrollment row, a repeated query can return a different result. Locking the rows already found does not necessarily prevent new rows from appearing. This is the phantom problem or predicate dependency.

`SELECT ... FOR UPDATE` locks the selected rows, not a general guarantee that every future row matching the condition is blocked. If an invariant depends on a set of rows or an aggregate result, you can use:

- A coordinator row representing the class and lock that row before counting/updating.
- An atomic update on a counter row with a capacity condition.
- An appropriate data constraint.
- `SERIALIZABLE` so PostgreSQL tracks read-write dependencies.

Do not use row locks as an automatic substitute for predicate locking. Explicitly verify whether another transaction can insert new rows that alter the decision.

## 5. What Are Advisory Locks?

An advisory lock is a lock requested by an application using a logical key. PostgreSQL provides advisory lock functions accepting either a single 64-bit key or a pair of 32-bit integers. The database does not automatically bind that lock to any row or table; the lock's meaning is established by application convention.

For example, allowing only one process at a time to recompute a report for customer 123:

```sql
SELECT pg_advisory_xact_lock(7001, 123);

-- Only one transaction can hold logical lock (7001, 123).
-- Perform report recomputation here.
```

Two integers can be used to partition namespaces: `7001` represents the resource type "rebuild report", while `123` is the customer ID. This reduces the risk of two different modules accidentally using the same key for unrelated purposes.

Other transactions coordinating on the same resource must request the exact same key. If a code path bypasses the advisory lock, the advisory lock does not prevent that path from modifying data.

## 6. Transaction-Level vs. Session-Level Advisory Locks

PostgreSQL provides two primary lifetimes:

| Type | Example Functions | When Released |
|---|---|---|
| Transaction-level | `pg_advisory_xact_lock`, `pg_try_advisory_xact_lock` | Automatically released when the transaction commits or rolls back. |
| Session-level | `pg_advisory_lock`, `pg_try_advisory_lock` | When the corresponding unlock function is called or the session ends. Not automatically released on transaction rollback. |

### 6.1. Transaction-level advisory lock

```sql
BEGIN;

SELECT pg_advisory_xact_lock(7001, 123);

UPDATE report_state
SET status = 'BUILDING'
WHERE customer_id = 123;

COMMIT;
```

The lock is automatically released at the end of the transaction. This is typically the safer choice when the coordination scope aligns with a single transaction unit and prevents forgetting to unlock.

### 6.2. Session-level advisory lock

```sql
SELECT pg_advisory_lock(7001, 123);

-- Execute multiple transactions or a multi-step workflow.

SELECT pg_advisory_unlock(7001, 123);
```

Session locks survive commits and rollbacks. This is useful when a logical resource must stay locked across multiple transactions, but it must be explicitly released. If a connection is returned to a pool while a session lock is still held, another request may receive a session still holding that lock and cause confusing behavior. With connection pools, session locks require very careful management; transaction-level locks are usually easier to control.

### 6.3. Try-lock

The `pg_try_advisory_xact_lock` and `pg_try_advisory_lock` functions return a boolean instead of waiting indefinitely:

```sql
SELECT pg_try_advisory_xact_lock(7001, 123);
```

If it returns `true`, the transaction acquired the lock; if `false`, another session holds a conflicting lock. The application can skip the work, return a busy status, or schedule a retry.

## 7. Designing Logical Locks and Avoiding Deadlocks

Advisory locks can be requested in varying orders just like row locks. If transaction T1 holds logical lock A and waits for B, while T2 holds B and waits for A, a deadlock still occurs.

Define a global ordering for logical locks, for example:

```text
1. Tenant lock
2. Customer locks in ascending ID order
3. Report lock by type and ID
```

Every code path requesting multiple advisory locks must acquire them in the same order. Also consider transactions that combine advisory locks with row or table locks. If one path acquires an advisory lock then a row lock, while another acquires the row lock then the advisory lock, the two lock classes can form a combined wait cycle.

Several principles:

- Use distinct namespaces per module or resource type.
- Standardize how business IDs map to advisory keys.
- Never derive keys from a hash prone to collisions without weighing the consequences; two unrelated resources could be serialized unnecessarily.
- Acquire multiple locks in a consistent order.
- Use transaction-level locks when protection is only needed within one transaction.
- Never hold session-level locks across a connection pool without a reliable cleanup mechanism.
- Still handle deadlocks and timeouts because advisory locks do not inherently prevent wait cycles.

## 8. How Do Row Locks, Advisory Locks, and SSI Differ?

| Mechanism | Resource Protected | Blocks Other Transactions? | Who Must Comply? | When to Use? |
|---|---|---|---|---|
| Row-level lock | Specific row in a table. | Yes, if a conflicting lock is requested. | Corresponding database operations are coordinated automatically by the engine. | Updating rows, protecting record state. |
| Advisory lock | Logical resource named by the application using numeric keys. | Yes, if requesting the same key. | All relevant application code paths must follow the same convention. | Logical work not mapped directly to a single row, singleton jobs, resource rebuilds. |
| SSI in SERIALIZABLE | Read-write relationships and predicates observed by transactions. | SIREAD predicates do not block writers like ordinary locks; the engine may abort a transaction when detecting non-serializability risk. | All participating transactions must run under Serializable to be fully governed by this mechanism. | Invariants spanning multiple rows or predicates requiring serializability guarantees. |

Do not use advisory locks to replace foreign keys, unique constraints, or rules the database can enforce directly. Constraints protect data even when a client bypasses the advisory lock protocol.

## 9. SERIALIZABLE in PostgreSQL Uses SSI

PostgreSQL supports the `SERIALIZABLE` isolation level using Serializable Snapshot Isolation (SSI). Transactions still read from a consistent snapshot like snapshot isolation, while PostgreSQL tracks read-write dependencies to detect schedules that could form a serialization cycle.

Key points:

- Ordinary reads do not block writers like traditional row locks.
- PostgreSQL records read regions using internal predicate locks called `SIReadLock`.
- When another transaction writes data that could alter what was read, PostgreSQL records a read-write anti-dependency.
- If dependencies form a dangerous structure that could lead to a cycle, PostgreSQL aborts one transaction to preserve the Serializable guarantee.
- The application receives a serialization error and must retry the entire transaction if business rules allow.

Predicate locks in SSI are dependency-tracking mechanisms, not conventional blocking locks. A writer does not necessarily wait for an `SIReadLock`; instead, the DBMS can let transactions proceed and abort one if an unsafe schedule is detected.

## 10. Example of Write Skew Prevented by SSI

Suppose an on-call shift must always have at least one doctor on call:

```text
on_call(A) + on_call(B) >= 1
```

Initially both A and B are on call. Two transactions run concurrently at Serializable:

```sql
-- Transaction T1
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM doctor
WHERE on_call = TRUE;

UPDATE doctor
SET on_call = FALSE
WHERE doctor_id = 'A';

COMMIT;
```

```sql
-- Transaction T2
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM doctor
WHERE on_call = TRUE;

UPDATE doctor
SET on_call = FALSE
WHERE doctor_id = 'B';

COMMIT;
```

Each transaction reads the same snapshot and updates a separate row. Under plain Snapshot Isolation, both could commit and violate the invariant. Under PostgreSQL Serializable, SSI tracks opposing read-write dependencies. PostgreSQL rejects at least one transaction when it detects a schedule at risk of non-serializability.

The error typically received by the application is SQLSTATE `40001` (`serialization_failure`). The rejected transaction must not be treated as partially committed; the application must restart the entire transaction unit on a fresh snapshot.

## 11. Retrying Serialization Failures Properly

Do not merely re-run the final statement. Earlier reads drove the business decision, and the old snapshot may no longer be valid. Roll back the failed transaction, start a new transaction, re-read the data, and re-execute the full logic.

Pseudocode:

```text
for attempt in 1..MAX_RETRIES:
    try:
        BEGIN ISOLATION LEVEL SERIALIZABLE

        read business state
        validate invariant
        write changes

        COMMIT
        return SUCCESS

    catch SQLSTATE 40001:
        ROLLBACK if transaction is still open
        wait with bounded backoff and jitter

return RETRYABLE_FAILURE
```

Points to remember:

- Cap retry attempts; do not loop forever under a persistently conflicting workload.
- Use backoff and jitter so aborted transactions do not immediately collide again at the same instant.
- Retry the entire transaction, including reads and invariant checks.
- Do not perform emails, payments, or external side effects before commit unless the operation is idempotent.
- Use idempotency keys or a transactional outbox to execute post-commit side effects safely.
- Distinguish `40001` from data, permission, or business validation errors that should not be retried.

SSI can abort a transaction even when no transaction is waiting on a row lock. Therefore, monitoring lock waits alone will not reveal the issue; track serialization errors at the application layer.

## 12. Read-Only Deferrable Transactions

PostgreSQL provides the `DEFERRABLE` option for `SERIALIZABLE READ ONLY` transactions:

```sql
BEGIN TRANSACTION
ISOLATION LEVEL SERIALIZABLE
READ ONLY
DEFERRABLE;

SELECT ...;

COMMIT;
```

The transaction may wait at startup to receive a safe snapshot. Once it obtains a safe snapshot, the read-only transaction can execute without risk of being aborted by SSI for a serialization anomaly. In exchange, startup may incur a wait.

This is useful for long reports or analytical tasks that require a Serializable result and do not write data. `DEFERRABLE` does not apply as a safety boost for write transactions; it is designed for read-only Serializable transactions.

## 13. Predicate Locks and Query Plan Impact

SSI must track the data regions read by a transaction. PostgreSQL can record predicate locks at tuple, page, or relation granularity depending on access path and resource pressure. `SIReadLock` entries do not block writers like regular row locks; they help determine whether read-write dependencies exist.

Query plans can affect tracking granularity:

- Index scans allow finer-grained tracking of read ranges.
- Sequential scans can lead to relation-level predicate locks, causing more table modifications to be considered relevant.
- When the number of predicate locks exceeds configured thresholds, PostgreSQL can promote multiple fine-grained locks into a broader-scope lock.

Broader tracking locks can increase conservative (false-positive) serialization failures because the system cannot distinguish two smaller data regions. That does not compromise the Serializable guarantee; it may cause more transactions to be aborted.

Appropriate indexes can improve performance and enable finer-grained read-range tracking, though you should not add indexes solely on the assumption that SSI will always produce fewer conflicts. Inspect execution plans, `SIReadLock`, and serialization failure rates under a realistic workload.

## 14. SSI Does Not Eliminate All Deadlocks

SSI detects non-serializability risks, yet PostgreSQL can still experience deadlocks caused by explicit locks or locks acquired automatically by writes. For example:

- Two transactions acquire `FOR UPDATE` on two rows in opposite orders.
- One transaction acquires an advisory lock then a row lock; another does the reverse.
- Triggers or foreign keys acquire additional locks on other tables.
- Multiple transactions update related indexes or rows in different orders.

Therefore, Serializable and SSI do not replace lock-ordering design. The application must still handle SQLSTATE `40P01` (`deadlock_detected`) separately from `40001` (`serialization_failure`). Both can retry the whole transaction when safe to retry, but their causes and troubleshooting steps differ.

## 15. Observing Locks and Dependencies in PostgreSQL

System views help investigate lock waits and dependencies:

### 15.1. Active Sessions and Queries

```sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       query,
       pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE state <> 'idle';
```

`pg_blocking_pids(pid)` reports the processes currently blocking that process. `wait_event_type = 'Lock'` helps identify sessions waiting on a lock.

### 15.2. Inspecting Locks in pg_locks

```sql
SELECT locktype,
       relation::regclass AS relation,
       page,
       tuple,
       virtualtransaction,
       transactionid,
       mode,
       granted,
       pid
FROM pg_locks
ORDER BY granted, pid;
```

`pg_locks` displays relation, transaction ID, advisory, and `SIReadLock` locks along with other resource types. Ordinary row locks normally do not appear as held lock rows in this view because row lock state is stored in tuple metadata; a process waiting on a row lock typically appears as waiting on the transaction ID of the row-holding transaction. Therefore, combine `pg_locks`, `pg_stat_activity`, and `pg_blocking_pids()` to trace the wait chain.

### 15.3. Logging Lock Waits and Deadlocks

Settings such as `log_lock_waits` and `deadlock_timeout` record waits exceeding a threshold and aid deadlock diagnosis. Tuning them requires weighing log volume and system load. When a deadlock occurs, PostgreSQL logs typically provide details about the processes, statements, and resources forming the wait cycle.

For SSI, monitor transaction failures with SQLSTATE `40001` at the application layer. `pg_locks` can show `SIReadLock` entries, but serialization errors are the direct signal for measuring the retry rate generated by your workload.

## 16. Which Mechanism Fits Each Requirement?

| Requirement | Suggested Mechanism | Rationale |
|---|---|---|
| Update a specific account or order | `SELECT ... FOR UPDATE` or conditional `UPDATE` | Protects the specific row and lets other transactions wait. |
| Avoid waiting on a busy row | `FOR UPDATE NOWAIT` | Fails fast so the application can report busy or retry. |
| Multiple workers claiming distinct jobs | `FOR UPDATE SKIP LOCKED` | Skips rows already locked by other workers. |
| Only one process rebuilding a logical resource | Advisory transaction lock | Locks an application-identified resource without needing a representative row. |
| Coordinate a workflow spanning multiple transactions | Advisory session lock, with strict unlock management | Lock persists across commit/rollback. |
| Invariant spanning multiple rows or predicates | `SERIALIZABLE` with SSI | Tracks read-write dependencies and prevents non-serializable schedules. |
| Read-only report needing a stable Serializable snapshot | `SERIALIZABLE READ ONLY DEFERRABLE` | Waits for a safe snapshot and then runs without SSI aborts. |

You do not always have to pick just one mechanism. A Serializable transaction can still use row locks to protect specific resources; a workflow using advisory locks still needs foreign keys and unique constraints to protect data integrity. However, combining lock types increases deadlock risk if no global lock ordering is maintained.

## 17. Common Pitfalls

- Using `FOR UPDATE` on every query even when only reading, reducing concurrency.
- Assuming row locks protect non-existent rows matching a predicate.
- Using advisory locks while another service modifies data without acquiring the same lock.
- Holding a session-level advisory lock and returning the connection to a pool without unlocking.
- Assuming `SKIP LOCKED` guarantees FIFO order or complete results.
- Assuming `SERIALIZABLE` never returns errors; SSI can abort transactions to preserve correctness.
- Retrying only the last statement instead of the entire transaction after `40001`.
- Monitoring only lock waits while ignoring serialization failures.
- Triggering external side effects inside a transaction that may be retried.
- Assuming `pg_locks` directly displays every held row lock.

## 18. Design and Verification Workflow

When choosing a coordination mechanism for a PostgreSQL feature:

1. Write down the business invariant and determine whether it depends on a single row, multiple rows, or a predicate.
2. If protecting only specific rows, pick the weakest sufficient row lock mode or an atomic conditional update.
3. If the logical resource has no representative row, consider an advisory lock with a defined namespace convention.
4. If the decision depends on multiple reads or a set of rows, consider Serializable/SSI.
5. Define lock acquisition ordering across row locks, advisory locks, foreign keys, and triggers to reduce deadlocks.
6. Handle `40001`, `40P01`, timeouts, and business errors distinctly.
7. Test using multiple connections with controlled interleaved read-write schedules.
8. Observe `pg_stat_activity`, `pg_locks`, blocking PIDs, deadlock logs, and serialization retry rates.
9. Measure throughput, latency, wait time, and abort rates under representative load.

An essential SSI test is reproducing write skew: two transactions read an invariant together and then update different rows. Run it under `REPEATABLE READ` to see snapshot isolation permit an invalid outcome, then run it under `SERIALIZABLE` and confirm one transaction is rejected with a serialization error. An advisory lock test should have two sessions request the same lock, verify the second session waits or receives `false` with try-lock, and verify the lock is released at the expected point.

## 19. Implementation Checklist

- [ ] Identified the exact resource to protect: row, predicate, or logical resource.
- [ ] Selected the weakest row lock mode that still satisfies the requirement.
- [ ] Understood that `NOWAIT` and `SKIP LOCKED` only alter row-lock waiting, while table locks are still acquired.
- [ ] Designed namespaces and ordering for advisory locks.
- [ ] Preferred transaction-level advisory locks when lock lifetime matches the transaction.
- [ ] Put unlock and cleanup mechanisms in place if using session-level advisory locks.
- [ ] Understood that `SIReadLock` is a dependency-tracking mechanism, not a normal blocking lock.
- [ ] Implemented full-transaction retries on SQLSTATE `40001`.
- [ ] Handled deadlock `40P01` and timeouts separately.
- [ ] Protected external side effects with idempotency or an outbox.
- [ ] Tested write skew, row locks, advisory locks, and combined lock acquisition orders.
- [ ] Monitored `pg_stat_activity`, `pg_locks`, blocking PIDs, and serialization failure rates.

PostgreSQL offers three complementary coordination tools: row locks protect specific rows, advisory locks protect logical resources by application convention, and SSI under Serializable detects read-write dependencies that could produce non-serializable schedules. Choosing the right mechanism requires understanding its protection scope and lock release behavior, along with designing retries for serialization and deadlock errors. Combined with constraints, atomic updates, and runtime observability, applications can preserve invariants under concurrent load while keeping wait times under control.
