# How Transaction-Scoped Locks Differ from Session-Scoped Locks

When an application needs to coordinate multiple processes working on a logical resource, it can ask the database to grant an explicit lock, an application lock, or an advisory lock. Beyond lock modes such as shared or exclusive, a crucial decision is whether **the lock is transaction-scoped or session-scoped**.

The core difference lies in the lifecycle of lock ownership:

- A **transaction-scoped lock** is held for the duration of a single transaction and automatically released when that transaction commits or rolls back.
- A **session-scoped lock** belongs to the database connection session. It can remain held after a transaction commits or rolls back, until the application explicitly releases the lock or the connection session terminates.

Both lock scopes can protect the same logical resource and both can cause another session to wait on incompatible requests. They differ in when ownership starts and ends, so choose based on the work boundary the application needs to protect.

## 1. Distinguishing Transaction and Session

A **transaction** is a unit of data work with a commit or rollback boundary. A transaction may consist of one or more SQL statements. When the transaction commits, changes are confirmed; when it rolls back, uncommitted changes are undone according to DBMS rules.

A **session** is the connection context a client uses to communicate with the database. In many applications, one session corresponds to one physical connection to the database server. A single session can execute multiple consecutive transactions:

```text
Session S1 (one database connection)
  |
  +-- Transaction T1: BEGIN ... COMMIT
  |
  +-- Transaction T2: BEGIN ... ROLLBACK
  |
  +-- Transaction T3: BEGIN ... COMMIT
  |
  +-- continues receiving other statements or transactions
```

Consequently, a transaction's lifetime is normally shorter than or equal to the session's lifetime. Ending a transaction does not mean ending the session. A connection can stay alive and be reused across many application requests.

Note: "session" in this lesson refers to a database-side session, not an HTTP login session, browser user session, or application business session. An HTTP request may borrow a connection from a connection pool without owning that connection's entire lifetime.

## 2. Transaction-Scoped Locks

A transaction-scoped lock is bound to a specific transaction. When the transaction finishes via `COMMIT` or `ROLLBACK`, the DBMS automatically releases locks belonging to that transaction's scope.

```text
BEGIN TRANSACTION
       |
       v
  ACQUIRE LOCK
       |
       v
  Perform protected work
       |
       v
  COMMIT or ROLLBACK
       |
       v
  LOCK AUTOMATICALLY RELEASED
```

For example, a process needs to ensure only one transaction handles finalizing order `order_id = 42` at a time. It acquires a transaction-scoped exclusive lock, performs updates, and commits. When the transaction finishes, the lock is automatically released even if the application does not invoke a separate unlock command.

### 2.1. Characteristics

- Lock lifecycle follows the transaction that owns it.
- `COMMIT` releases transaction-scoped locks.
- `ROLLBACK` also releases transaction-scoped locks.
- If a transaction aborts due to an error or lost connection and the DBMS rolls back the transaction, the lock is released as the transaction/session terminates.
- To keep protecting a resource across multiple transactions, the application must acquire a fresh transaction-scoped lock in each transaction or choose session-level ownership if appropriate.

This lock scope fits when the critical section is an atomic unit of work inside the database. Short lifetimes and automatic release reduce the risk of forgetting to unlock.

### 2.2. Example with PostgreSQL Advisory Locks

PostgreSQL provides a set of transaction-scoped advisory lock functions. Example:

```sql
BEGIN;

-- Transaction-scoped exclusive lock for resource key 42.
SELECT pg_advisory_xact_lock(42);

UPDATE orders
SET processing_state = 'COMPLETED'
WHERE order_id = 42;

COMMIT; -- advisory lock is automatically released
```

If the transaction rolls back instead of committing, the `pg_advisory_xact_lock` lock is likewise released when the transaction ends. If this function is invoked in a statement running under autocommit without explicitly opening a transaction, the implicit transaction can end right after that statement; the lock will then not protect subsequent statements.

Advisory locks are a cooperative coordination protocol explicitly followed by the application. They do not automatically prevent another piece of code from updating `orders` if that code does not request the same advisory lock or lack other database protections.

## 3. Session-Scoped Locks

A session-scoped lock is tied to the database session rather than a single transaction. When a transaction commits or rolls back, the lock remains in effect. The application must explicitly unlock it or close the session to release it.

```text
Session S1 starts
       |
       v
  ACQUIRE SESSION LOCK
       |
       v
  Transaction T1: BEGIN ... COMMIT
       |
       v
  Lock remains held
       |
       v
  Transaction T2: BEGIN ... ROLLBACK
       |
       v
  Lock remains held
       |
       v
  EXPLICIT UNLOCK or close Session S1
       |
       v
  LOCK RELEASED
```

For example, a session needs to hold coordination rights for a data import task spanning several small transactions. The session acquires the lock before starting the job, commits each data batch, and releases the lock after the entire job completes. With a transaction-scoped lock, the lock would vanish automatically after the first batch's commit even though the overall job is unfinished.

### 3.1. Characteristics

- Lock lifecycle follows the owning session.
- `COMMIT` does not automatically release session-scoped locks.
- `ROLLBACK` also does not automatically release session-scoped locks.
- The lock stays held until a matching unlock command runs or the session ends.
- The session can execute multiple transactions while continuing to hold the lock.

This lock scope is useful when the critical section spans multiple transactions while staying within the same database session. In return, the application must manage lock release carefully and ensure the session is not reused while an old lock remains held.

### 3.2. Example with PostgreSQL Advisory Locks

PostgreSQL provides session-level advisory lock functions:

```sql
-- Acquire a session-scoped lock; statement returns once the lock is granted.
SELECT pg_advisory_lock(42);

BEGIN;
UPDATE import_job
SET status = 'BATCH_1_DONE'
WHERE job_id = 42;
COMMIT;

BEGIN;
UPDATE import_job
SET status = 'BATCH_2_DONE'
WHERE job_id = 42;
COMMIT;

-- The commits above do not release the session lock.
SELECT pg_advisory_unlock(42);
```

If a transaction rolls back, the session-level advisory lock remains held. PostgreSQL also provides `pg_advisory_unlock_all()` to release all session-level advisory locks held by the current connection; use this cautiously as it may release multiple locks owned by the session.

A session can acquire the same session-level advisory lock multiple times per PostgreSQL's ownership counting rules; the application must call unlock the corresponding number of times. Do not assume this counting or re-entrancy behavior is identical across all DBMSs.

## 4. Direct Comparison

| Criterion | Transaction-scoped lock | Session-scoped lock |
|---|---|---|
| Owner | One transaction | One database session |
| Start time | When the transaction acquires the lock | When the session acquires the lock |
| `COMMIT` | Automatically released | Remains held |
| `ROLLBACK` | Automatically released | Remains held |
| Normal release method | Ending the transaction | Calling unlock or ending the session |
| Suitable work scope | One atomic unit of work | A workflow spanning multiple transactions on the same session |
| Common risks | Transaction too short causes lock to expire early | Forgetting to unlock, holding locks too long, or returning a locked session to the pool |

Remember that "transaction-scoped" and "session-scoped" describe **lock ownership lifetime**, not the data granularity protected by the lock. A session lock can protect a logical resource representing a single order; a transaction lock can represent an entire large task.

## 5. Same Session, Multiple Transactions: Where Does the Difference Show?

Suppose session S1 needs to process three data batches. Each batch must commit separately to bound transaction duration and log volume.

### 5.1. Using a Transaction-Scoped Lock

```text
S1:
  T1: BEGIN -> acquire lock K -> process batch 1 -> COMMIT
                         |
                         +-- lock K automatically released

  T2: BEGIN -> process batch 2 -> COMMIT
       (no longer holds lock K protecting the overall task)

  T3: BEGIN -> process batch 3 -> COMMIT
```

After T1 commits, another session can acquire lock K and begin working on the same resource while S1 prepares batch 2. If the business requirement is to lock the entire three-batch workflow, a transaction-scoped lock cannot preserve ownership across commit boundaries.

### 5.2. Using a Session-Scoped Lock

```text
S1: acquire lock K
  |
  +-- T1: BEGIN -> process batch 1 -> COMMIT
  |
  +-- T2: BEGIN -> process batch 2 -> COMMIT
  |
  +-- T3: BEGIN -> process batch 3 -> COMMIT
  |
  +-- release lock K
```

Another session requesting the same lock K must wait throughout the entire workflow, even between S1's transactions. This is the right behavior if the application genuinely needs one actor to hold coordination rights across commit boundaries.

However, a session lock only maintains coordination ownership. It does not turn three transactions into a single atomic transaction. If batch 1 and batch 2 commit while batch 3 fails, the data from the first two batches remains committed. For the entire workflow to succeed or fail atomically, the application needs a single transaction or a business design with checkpoints, compensation, or step-by-step state tracking.

## 6. Example with SQL Server Application Locks

SQL Server provides `sp_getapplock` to request a lock on an application-named resource. The `@LockOwner` parameter specifies whether ownership is `Transaction` or `Session`.

### 6.1. Transaction-Owned Lock

```sql
BEGIN TRANSACTION;

DECLARE @result int;
EXEC @result = sys.sp_getapplock
    @Resource = N'order:42',
    @LockMode = 'Exclusive',
    @LockOwner = 'Transaction',
    @LockTimeout = 5000;

IF @result < 0
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50001, 'Cannot acquire transaction application lock', 1;
END;

UPDATE dbo.Orders
SET ProcessingState = 'Completed'
WHERE OrderId = 42;

COMMIT TRANSACTION; -- transaction lock is released
```

A `Transaction`-owned lock must be acquired inside an active transaction. When the transaction commits or rolls back, SQL Server releases that application lock. The application must inspect the return code of `sp_getapplock`; negative values indicate the lock request failed or errored per the procedure's contract.

### 6.2. Session-Owned Lock

```sql
DECLARE @result int;
EXEC @result = sys.sp_getapplock
    @Resource = N'daily-import',
    @LockMode = 'Exclusive',
    @LockOwner = 'Session',
    @LockTimeout = 5000;

IF @result < 0
    THROW 50002, 'Cannot acquire session application lock', 1;

BEGIN TRANSACTION;
-- process first data batch
COMMIT TRANSACTION;

BEGIN TRANSACTION;
-- process second data batch
COMMIT TRANSACTION;

EXEC sys.sp_releaseapplock
    @Resource = N'daily-import',
    @LockOwner = 'Session';
```

The session-owned application lock stays held across both commits. The application must invoke `sp_releaseapplock` with the matching resource and owner; ending the session also releases the lock. This is an application lock managed by the SQL Server lock manager, not an ordinary row-locking statement.

## 7. Example with MySQL Named Locks

MySQL provides named lock functions such as `GET_LOCK()` and `RELEASE_LOCK()`. Named locks are session-scoped; they are not automatically released when a transaction commits or rolls back.

```sql
-- Returns 1 if acquired, 0 if timed out,
-- or NULL if an error occurs.
SELECT GET_LOCK('daily-import', 5);

START TRANSACTION;
UPDATE import_job
SET status = 'BATCH_1_DONE'
WHERE job_id = 42;
COMMIT;

START TRANSACTION;
UPDATE import_job
SET status = 'BATCH_2_DONE'
WHERE job_id = 42;
COMMIT;

-- Commit does not automatically release the named lock.
SELECT RELEASE_LOCK('daily-import');
```

If the application rolls back a transaction, the named lock remains held by the session. When the connection closes, MySQL releases named locks held by that session. The application must verify the return value of `GET_LOCK()` before executing the protected work and ensure `RELEASE_LOCK()` is called on the exact connection that acquired the lock.

Do not generalize one DBMS's API to another DBMS. PostgreSQL advisory locks, SQL Server application locks, and MySQL named locks have distinct function names, resource naming conventions, re-entrancy rules, return values, and compatibility details. Read the documentation for your DBMS version before relying on an implementation detail.

## 8. Session-Scoped Locks and Connection Pools

Connection pools keep database connections open for reuse across many requests. This is where session-scoped locks easily cause bugs if the application treats a borrowed connection as a short-lived resource.

Suppose request A borrows connection C1, acquires session lock `job:42`, runs a transaction, and returns C1 to the pool while forgetting to unlock. Request B later borrows that exact same C1. Because the lock still belongs to session C1, request B inherits a session still holding a lock from the earlier task.

```text
Request A                  Connection Pool                 Request B
   |                             |                              |
   +-- borrow C1 --------------->|                              |
   +-- acquire session lock K    |                              |
   +-- COMMIT                    |                              |
   +-- return C1 still holding K>|                              |
                                 +--------- lend C1 ----------->|
                                 |                         starts work
                                 |                         session still holds K
```

As a result, request B receives a session still holding a lock from the prior task and may inadvertently execute under request A's coordination ownership. If B requests the same resource again, handling depends on the API: some mechanisms allow the same owner to re-acquire a lock repeatedly and track ownership counts. In all cases, other sessions remain blocked until the lock is released. A pooled session being reused can also force another request to wait on a lock forgotten by an earlier request.

When using session-scoped locks with a pool:

1. Retain exclusive use of the exact connection for the entire time the lock is active; do not return the connection to the pool mid-way.
2. Place the unlock command in a cleanup block that always runs, including during error handling or rollbacks.
3. If unlock fails or lock state is uncertain, evict/close the connection per pool policy instead of returning it as a clean connection.
4. Monitor lock hold times and alert on sessions holding locks too long.
5. Test behavior thoroughly under timeouts, request cancellations, network drops, and sudden application termination.

If the critical section only needs to guard one transaction, a transaction-scoped lock is usually better because ending the transaction automatically releases the lock before connection reuse.

## 9. Which Lock Scope Should You Choose?

Start from the boundary of the work requiring protection.

### Choose Transaction-Scoped Locks When

- The work to protect fits cleanly inside one transaction.
- You want the lock automatically released on commit or rollback.
- You want to avoid forgetting unlock calls across multiple branches.
- The connection can return to the pool right after the transaction ends.
- Data atomicity aligns directly with the critical section.

Examples: a transaction updating an order's status and recording its processing outcome; a transaction issuing a sequence code or modifying a resource coordinated with other transactions.

### Choose Session-Scoped Locks When

- The workflow must retain coordination rights across multiple separate transactions.
- Intermediate commit steps are intentional and do not end the logical critical section.
- The application can hold onto one database session for the entire lock duration.
- Reliable cleanup exists for success, failure, timeout, and connection loss.

Example: a worker holding exclusive rights to run a long maintenance job split into several small transactions, preventing other workers from running the same job throughout that duration.

If work must span multiple sessions or multiple machines without continuously holding a database connection, a session lock is usually not the right coordination mechanism. You may need a database lease record with an expiration time, owner ID, heartbeat, and fencing token, or a dedicated coordination service. Leases must handle an old worker resuming after its lease expired; fencing tokens let the target resource reject operations from stale owners.

## 10. Additional Distinctions to Note

### 10.1. Ownership Scope Is Not Data Scope

Transaction-scoped and session-scoped describe how long a lock persists and who is responsible for releasing it. They do not dictate whether the lock applies to a row, table, database, or application resource. Resource name and lock mode describe the logical target and compatibility rules.

### 10.2. Explicit Locks Do Not Automatically Guard Every Access Path

With advisory/application locks, application components must all follow the protocol. If worker A locks `order:42` while worker B updates `orders` without requesting that lock, the explicit lock does not stop B from updating. If integrity must be enforced across all write paths, use constraints, transactions, and appropriate DBMS data locking mechanisms.

### 10.3. Session Locks Do Not Make Transactions Longer

A session can hold a lock across multiple transactions, yet each transaction still commits or rolls back independently. If the second transaction fails, changes already committed by the first transaction are not automatically rolled back merely because the session still holds the lock.

### 10.4. Both Scopes Can Cause Waits and Deadlocks

Session locks last longer and can therefore increase wait times. Transaction locks are typically shorter, yet can still produce deadlocks when multiple transactions acquire resources in different orders. Timeouts, lock error handling, and consistent lock ordering are required.

### 10.5. Naming and APIs Depend on the DBMS

One product may call them advisory locks, named locks, or application locks. Another product may not offer both ownership scopes or may use a different API to achieve similar behavior. Do not assume every SQL `LOCK` provides identical `Transaction`/`Session` options.

## 11. Common Mistakes and How to Avoid Them

| Mistake | Why it happens | Prevention |
|---|---|---|
| Transaction lock disappears too early | Transaction auto-commits after one statement or batch | Open an explicit transaction wrapping the exact critical section |
| Session lock is never released | Error branch skips the unlock call | Use `finally`/cleanup and verify unlock return value |
| Holding locks while waiting on users | Session lock remains held even after transaction ends | Never hold database locks while awaiting external operations |
| Pool receives a session still holding a lock | Application returns connection before releasing session lock | Return connection only after unlock; discard connections in unknown state |
| Two components use different resource names | Inconsistent lock naming convention | Standardize resource names and identifier encoding |
| Assuming advisory locks block all writes | Other code paths ignore the locking protocol | Use constraints/data locks for mandatory integrity guarantees |
| Using session locks as long-lived distributed locks | One session/connection is not guaranteed to survive every failure | Use lease/fencing or an appropriate coordination mechanism |

A session-lock handling block should follow a structure similar to:

```text
connection = borrow_from_pool()
lock_acquired = false

try:
    acquire_session_lock(connection, resource)
    lock_acquired = true

    run_one_or_more_transactions(connection)
finally:
    if lock_acquired:
        release_session_lock(connection, resource)

    if connection_state_is_clean:
        return_to_pool(connection)
    else:
        discard_connection(connection)
```

This pseudocode illustrates lifecycle responsibility. Real code must handle timeouts, acquire results, release errors, and driver/connection pool rules.

## 12. How to Diagnose a Held Lock

When another session waits on a lock, answer the following questions:

1. Is the lock an ordinary row/table lock or an explicit/advisory/application lock?
2. What is the resource name or locked object?
3. Are the currently held lock mode and requested mode compatible?
4. Is the owner a transaction or a session?
5. Is the owning transaction still active, or is a session holding the lock with no open transaction?
6. If the transaction already committed/rolled back, was the lock truly transaction-scoped?
7. If the lock is session-scoped, did an unlock command run on the exact same connection?
8. Is the connection in a pool and already reused by another request?
9. Is the wait caused by a lock timeout, deadlock, or an abandoned session?
10. Do all code paths accessing the same resource obey a single locking protocol?

In SQL Server, application locks can be observed via DMVs and system lock information. PostgreSQL has advisory lock inspection views/functions alongside `pg_locks`. MySQL provides named lock functions and metadata lock views appropriate to the lock type. Specific diagnostic queries depend on version and lock type; do not infer ownership solely from whether a session has an open transaction.

## 13. Rule of Thumb

First define what marks the end of the critical section:

- If it ends when the transaction commits or rolls back, choose a transaction-scoped lock.
- If it ends after a workflow spanning multiple transactions within the same database session, a session-scoped lock may fit; ensure reliable unlocking and safe connection management.

Transaction-scoped locks bind lock lifetime to the atomicity of a single transaction. Session-scoped locks bind lock lifetime to the database connection and allow holding coordination ownership across multiple transactions. Understanding this boundary clearly prevents locks from expiring prematurely, lingering too long, or accidentally hitchhiking through a connection pool to the next request.
