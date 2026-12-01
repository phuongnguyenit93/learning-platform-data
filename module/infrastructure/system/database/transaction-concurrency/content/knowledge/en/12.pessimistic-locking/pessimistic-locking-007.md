# Advisory Locks by Business Key and Release Responsibility

In a multi-transaction system, certain business resources must be processed sequentially even when they do not correspond to a single specific data row. For example: only one process may generate invoices for a given billing period, only one job may aggregate a customer's monthly report, or only one transaction may hold a short-lived reservation right on a product code.

Row locks and table locks protect data resources managed by the DBMS. Sometimes, however, an application needs to synchronize around a **business key** such as `customer:42`, `inventory:SKU-100`, or `invoice:tenant-7:2026-11`. These keys may not exist as rows in the database, or a single task may span multiple tables and multiple statements. In such cases, the application can use an **advisory lock**.

An advisory lock is a synchronization mechanism used cooperatively by the application and the DBMS by convention: the application names a logical resource, requests the corresponding lock before performing work, and releases the lock when done. The DBMS manages lock ownership and waiting, but it does not inherently understand the business meaning of the lock name and does not automatically stop other SQL statements from modifying that data.

## 1. What Problem Do Advisory Locks Solve?

Suppose the system has an `Invoice` table, and a customer's invoice for a given month may only be issued once. Two concurrent workers might execute the following steps:

1. Check whether this month's invoice already exists.
2. Sum the customer's transactions.
3. Create the invoice.

If both workers check at the same time before either creates the invoice, both may see that none exists yet and proceed. An advisory lock lets the two workers agree that the task `invoice:customer-42:2026-11` is handled by only one worker at a time.

```text
Worker A                         Worker B
   |                                |
   | acquire(invoice:42:2026-11)    |
   |------------------------------->|
   |                                | requests same lock
   | granted lock                   | must wait
   | check and create invoice       |
   | commit                         |
   | release / end transaction      |
   |                                | granted lock
   |                                | re-checks state
   |                                | sees invoice already exists
   |                                | finishes without duplicating
```

Advisory locks are useful when the resource to synchronize is a **business concept** rather than a specific row. A lock can represent a customer, a product, an account, a closing period, or a named job.

Common scenarios:

- Preventing two workers from running the same scheduled job or the same idempotency key.
- Coordinating assignment of invoice numbers, document codes, or sequence numbers within a business scope.
- Serializing updates across multiple rows belonging to the same account or aggregate entity.
- Preventing multiple processes from concurrently creating or recreating a logical resource that has no row yet.
- Protecting a multi-statement operation where individual row locks do not capture the business boundary.

## 2. How Do Advisory Locks Differ from Ordinary Data Locks?

| Criterion | Data lock | Advisory lock |
|---|---|---|
| Target | Rows, index keys, pages, tables, or metadata managed by the DBMS | Logical resource named or mapped to a lock key by the application |
| Purpose | Protects data access and enforces DBMS concurrency rules | Synchronizes processes according to business convention |
| How DBMS understands resource | DBMS knows which data object a statement accesses | DBMS only knows the lock ID/name; understands no attached business semantics |
| Effect on ordinary SQL | Can block conflicting operations on data resources | Does not automatically block SQL statements that do not request the same advisory lock |
| Application responsibility | Primarily choosing appropriate transactions, isolation levels, and operations | Every path modifying the resource must follow the same locking convention |

The most important point: **advisory locks only coordinate participants that opt into the same protocol**. If worker A acquires `invoice:42:2026-11`, but another API creates invoices without acquiring that lock, the advisory lock does not block that API. Data constraints like `UNIQUE` remain essential to protect correctness against non-compliant write paths or programming bugs.

Advisory locks also do not replace transactions. If a job updates multiple tables, a transaction is still required to guarantee that data changes commit or roll back together. Advisory locks add inter-process coordination; transactions manage atomicity and consistency of data changes.

## 3. Designing Locks Around Business Keys

An advisory lock only works when all processes produce the exact same identifier for the same resource. Lock key design is part of the concurrency contract between application components.

### 3.1. Use Namespaced Names

Do not use a bare number or generic string like `42` if the system has multiple resource types. The value `42` could ambiguously represent customer 42, product 42, or order 42 at the same time.

Include resource type and scope in the lock name:

```text
customer:42
inventory:product:42
invoice:customer:42:period:2026-11
report:tenant:7:month:2026-11
```

Namespaces prevent collisions across business domains. In a multi-tenant system, the tenant ID usually belongs in the key so customers sharing the same ID across two tenants are not treated as the same resource.

### 3.2. Canonicalize Representation

All processes must construct keys following the exact same rules:

- Normalize upper/lower case according to business rules.
- Normalize whitespace and code formatting.
- Use consistent representations for dates, accounting periods, and time zones.
- Include tenant or namespace when business scope requires it.
- Avoid ambiguous string concatenation—for example, `12` + `345` and `123` + `45` produce the same string without a delimiter.

For instance, if SKUs are case-insensitive, `sku-100` and `SKU-100` must map to the same lock. If SKUs are case-sensitive by business rule, do not arbitrarily change letter casing.

### 3.3. When the DBMS Requires Numeric Keys

Some advisory lock APIs accept 32-bit or 64-bit integers instead of strings. The application must map business keys to stable numeric codes. Never use a randomized hash function that varies by process or run, as two workers would produce different keys for the same resource.

If using a hash, select a deterministic algorithm, consistent input encoding, and accept that hash collisions can cause two distinct resources to wait on each other. Collisions typically reduce concurrency, but a hash-based lock must never replace correctness constraints on the data. For resources with stable numeric IDs, combining a numeric namespace with the ID is usually easier to control.

## 4. Ownership Scope: Transaction or Session?

An important decision when using advisory locks is whether the lock belongs to a transaction or a session/connection. Ownership scope determines when the lock is released automatically.

### 4.1. Transaction-Scoped Locks

A transaction lock is held for the scope of a single database transaction. When the transaction commits or rolls back, the DBMS automatically releases the lock.

```text
BEGIN
  acquire advisory lock (transaction scope)
  read business state
  check conditions
  update related tables
COMMIT  --> lock released automatically
```

This is usually the right choice when the lock only needs to guard a unit of work executed completely inside one transaction. The advantage is that lock lifecycle binds directly to transaction lifecycle: success commits, failure rolls back, and both end lock ownership.

### 4.2. Session/Connection-Scoped Locks

A session lock lives on the database connection session and does not necessarily end when a transaction commits or rolls back. The application typically must call the matching release function; the lock is also released when the session actually closes or disconnects according to DBMS rules.

```text
Connection open
  acquire advisory lock (session scope)
  BEGIN / COMMIT one or more transactions
  perform subsequent work
  release advisory lock
Connection returned to pool
```

Session locks are useful when protecting a workflow spanning multiple transactions. However, they introduce extra lifecycle management responsibility. If the application forgets to release the lock, it can outlive the completed transaction and cause other workers to wait unnecessarily.

### 4.3. Selection Decision Table

| Need | Scope to consider | Reason |
|---|---|---|
| Lock only protects statements within one transaction | Transaction | Commit/rollback releases automatically; easy to align with data boundaries |
| Lock must persist across multiple transactions on the same connection | Session | Ownership survives across commit/rollback |
| Application uses a connection pool and only needs locking for one update | Transaction | Prevents locks from leaking when connections return to the pool |
| Task spans multiple steps and cannot keep a transaction open | Redesign boundaries; consider session lock or lease | Must clearly define timeout, owner, recovery, and release |

Do not keep a database transaction open for a long time just to retain an advisory lock if the work also calls APIs, waits on users, or processes files. Long transactions increase resource retention, raise timeout risks, and put pressure on the system. If work extends outside the database, consider a time-bounded job/lease ownership model with recovery instead of holding a DB lock indefinitely.

## 5. Lock Release Responsibility

Whoever or whatever acquires a lock must ensure it is released promptly. With transaction locks, the DBMS handles most of this via commit/rollback. With session locks, the application needs a reliable release path even during error handling.

A safe lifecycle should include these steps:

1. Build the lock key from the canonicalized business key.
2. Request the lock with a finite timeout or try-immediately mode.
3. Check the acquisition result; proceed only when ownership has been granted.
4. Execute work within the protected scope.
5. Commit or roll back the transaction.
6. If session-scoped, invoke the release operation inside a `finally` block or equivalent cleanup construct.
7. Return the connection to the pool only after confirming the session lock was released.

### Using Transactions for Automatic Release

With a transaction-scoped lock, the structure typically looks like:

```text
begin transaction
try:
    acquire transaction advisory lock
    read and validate business state
    update related rows
    commit
catch error:
    rollback
    propagate or classify error
```

If lock acquisition fails or times out, the transaction must not proceed as if it owns the lock. The application must handle the timeout outcome, roll back if needed, and return an error or retry per policy.

### Using `finally` for Session Locks

With a session lock, release even when an exception occurs:

```java
boolean acquired = false;
try {
    acquired = acquireSessionLock(connection, lockName, timeout);
    if (!acquired) {
        throw new LockUnavailableException(lockName);
    }

    performWork(connection);
} finally {
    if (acquired) {
        releaseSessionLock(connection, lockName);
    }
}
```

This pseudocode illustrates lifecycle responsibility. Real code must verify the DBMS return value and handle release failures. If the connection cannot be confirmed clean, the application should evict that connection from the pool according to driver/pool policy rather than returning a session still holding a lock for the next request.

### Do Not Release the Wrong Lock

The application must track accurately which locks were granted. Never call release unconditionally in `finally` if acquisition failed, because some DBMSs behave differently when the session does not own the lock. If a session can acquire the same lock multiple times or acquire several distinct locks, strictly follow the DBMS's re-entrancy counting and release ordering rules.

## 6. Examples Across Popular DBMSs

Advisory locking is a general concept, but function names, ownership scope, and return codes vary across database engines. You cannot take one DBMS's syntax and use it unchanged on another.

### 6.1. PostgreSQL: Transaction-Scoped Advisory Locks

PostgreSQL provides functions like `pg_advisory_xact_lock` and `pg_try_advisory_xact_lock` for transaction-scoped locks. Functions accept either one `bigint` key or two `integer` keys.

Example using two integers to represent namespace and customer ID:

```sql
BEGIN;

-- 100 is the namespace for invoice issuance;
-- 42 is customer_id.
SELECT pg_advisory_xact_lock(100, 42);

-- Read state after acquiring the lock.
SELECT invoice_id
FROM invoice
WHERE customer_id = 42
  AND invoice_period = DATE '2026-11-01';

-- If not present yet, perform calculations and INSERT.
-- Business statements reside inside the same transaction.

COMMIT;
```

When the transaction ends via `COMMIT` or `ROLLBACK`, the transaction-scoped lock is released automatically. If you do not want to wait, `pg_try_advisory_xact_lock(...)` returns a boolean indicating whether the lock was acquired.

PostgreSQL also provides `pg_advisory_lock(...)` and `pg_try_advisory_lock(...)` for session locks. Session locks must be released via the matching `pg_advisory_unlock(...)` function or when the session ends. Session locks persist across `COMMIT` and `ROLLBACK`; therefore, exercise extra care with connection pools. A session acquiring the same session lock multiple times must unlock it the exact same number of times per PostgreSQL rules.

### 6.2. MySQL: Named Locks via `GET_LOCK`

MySQL provides named locks with `GET_LOCK(name, timeout)` and `RELEASE_LOCK(name)`. Named locks are scoped to the session/connection, not the transaction. Therefore, `COMMIT` or `ROLLBACK` does not automatically release a named lock.

```sql
-- Wait at most 5 seconds to acquire the lock.
SELECT GET_LOCK('invoice:customer:42:period:2026-11', 5);

-- Proceed only if the result is 1.
-- Perform state check and create invoice inside a transaction.
START TRANSACTION;

-- Business statements...

COMMIT;

-- Release the session lock before returning the connection to the pool.
SELECT RELEASE_LOCK('invoice:customer:42:period:2026-11');
```

The application must check the return value of `GET_LOCK`: `1` means the lock was acquired, `0` means the timeout expired before acquisition, and `NULL` indicates an error or invalid argument per the function's rules. `RELEASE_LOCK` also has its own return code; do not ignore it when managing connection pools.

Because named locks live at the session level, release them on cleanup paths even if the transaction rolls back or the application hits an exception. If a connection returns to the pool while still holding a named lock, a subsequent request may reuse the same session and accidentally inherit lock ownership from the previous request.

### 6.3. SQL Server: `sp_getapplock`

SQL Server provides `sp_getapplock` to request a lock on an application resource. The resource name can hold a business key; scope also depends on the database and database principal.

Example using a transaction-scoped lock:

```sql
BEGIN TRANSACTION;

DECLARE @result int;

EXEC @result = sys.sp_getapplock
    @Resource = N'invoice:customer:42:period:2026-11',
    @LockMode = 'Exclusive',
    @LockOwner = 'Transaction',
    @LockTimeout = 5000;

IF @result < 0
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50001, 'Could not acquire invoice advisory lock.', 1;
END;

-- Read state and perform business modifications.

COMMIT TRANSACTION;
```

Non-negative return values indicate the lock request succeeded; negative values indicate timeout, cancellation, deadlock, or error. Applications should record the specific code to distinguish causes. With `@LockOwner = 'Transaction'`, a transaction must be active and the lock is automatically released when the transaction commits or rolls back.

SQL Server also supports `@LockOwner = 'Session'`. In that case, the application must call `sp_releaseapplock` with the matching resource and session owner. Session locks survive commit/rollback and must be released before connection reuse.

## 7. Timeouts, Try-Locking, and Handling Lock Acquisition Failures

Never let a worker wait indefinitely for a lock without a policy. The lock might be held by a hung transaction, a slow worker, or a cleanup bug.

Three common request modes:

- **Bounded wait:** wait until the lock is acquired or timeout expires. Fits when work can tolerate waiting for a defined duration.
- **Non-blocking try:** if the lock is busy, return failure immediately. Fits jobs that can skip a run or be rescheduled.
- **Wait then retry:** on timeout, record state and retry after a bounded pause.

On timeout, the application must decide explicitly: return an error to the caller, requeue the job, retry later, or skip because another worker is handling it. Never proceed with the protected work without holding the lock.

Choose timeouts matching business processing time and request deadlines. Too short a timeout generates false failures; too long ties up worker connections and resources while waiting. For background jobs, use increasing backoff with jitter to avoid many workers waking up together and contending for the lock at the same instant.

## 8. Deadlocks When Acquiring Multiple Advisory Locks

Advisory locks can still participate in deadlocks. Suppose transaction A needs to lock customer 1 and then customer 2, while transaction B needs customer 2 and then customer 1:

```text
Transaction A                  Transaction B
  holds customer:1               holds customer:2
  waits for customer:2           waits for customer:1
       |                              |
       +----------- deadlock ---------+
```

To reduce this risk, all paths should acquire multiple locks in a consistent global order—for example, sorting keys by namespace and ascending ID. If a transaction needs multiple customers, it locks `customer:1` before `customer:2` regardless of input order.

Consistent ordering does not eliminate every deadlock because transactions may also hold ordinary data locks or metadata locks. Keep transactions short, avoid calling external services while holding locks, and have a handling policy for DBMS deadlock errors.

If a transaction combines advisory locks and row locks, standardize the acquisition order between the two lock types across all flows. For example, if one flow acquires an advisory lock and then updates rows, another flow must not update rows first and then wait for an advisory lock on the same resource, because reversed orderings can form a wait cycle.

## 9. Common Mistakes in Managing Lock Lifecycles

### Forgetting to Release Session Locks

An exception path skipping the release call can cause subsequent requests to stall for a long time. Use `finally`, `defer`, `using`, or an equivalent scoping construct to place cleanup right next to acquisition. For transaction-scoped locks, always terminate the transaction properly.

### Returning a Connection to the Pool While Holding a Lock

Connection pools normally reuse physical sessions. Closing a connection at the application layer may only return it to the pool without closing the real DB session. Consequently, session locks can remain active. Release locks before returning the connection, or discard the session from the pool if state cannot be safely restored.

### Acquiring the Lock After Reading State

If the application reads data, decides the resource has not been processed yet, and only then acquires the lock, another worker could modify the state between the two steps. Normally, acquire the lock before reading and checking the state it is responsible for protecting.

### Non-Compliant Code Paths Bypassing the Protocol

If only part of the application acquires the lock, other code paths can still create duplicate data or conflicting updates. Place lock acquisition inside a shared service or repository, and clearly document the namespace and business contract. Also keep database constraints and data checks as the last line of defense.

### Treating Advisory Locks as a Fair Queue

DBMSs generally do not guarantee lock grant order matches worker arrival order. If business rules require FIFO, priority, or fair work distribution, use a queue with appropriate semantics instead of assuming advisory locks enforce that order.

### Holding Locks Too Long

Holding locks while waiting on users, calling slow APIs, or processing large files increases wait times for other processes. Hold locks only around the decision and update segment that requires serialization. If long-running work needs coordination, use time-bounded job/lease states, heartbeats, and ownership recovery when workers die.

## 10. Advisory Locks Do Not Replace Data Constraints

Suppose the rule is that each customer has at most one invoice per period. Advisory locks help workers cooperate to avoid duplicates, but the schema should still enforce the constraint:

```sql
ALTER TABLE invoice
ADD CONSTRAINT uq_invoice_customer_period
UNIQUE (customer_id, invoice_period);
```

The `UNIQUE` constraint enforces uniqueness even when:

- A code path forgets to acquire the advisory lock.
- An older application version has not deployed the locking protocol yet.
- Two separate systems write to the table concurrently.
- A configuration bug maps the same business key to two different lock names.

Advisory locks reduce duplicate work and clarify processing ownership. Constraints are data guardrails enforced by the DBMS. Even when both exist, the application must still handle unique constraint violation errors as a possible outcome.

For rules that cannot be expressed via simple constraints, choose an appropriate isolation level or protection mechanism. Advisory locks can only enforce such a rule if every party permitted to modify the data adheres to the locking protocol.

## 11. Observability and Operations

Advisory locks should be monitored as part of the concurrency system. Track:

- Canonicalized namespace and business key (avoid logging raw sensitive data unnecessarily).
- Request time, grant time, and lock hold duration.
- Logical owner such as worker ID, request ID, or job ID.
- Acquire outcomes: success, timeout, try-lock failure, or DBMS error.
- Release outcomes and cleanup errors.
- Number of workers waiting on the same namespace and frequently contended keys.

You do not need verbose logs for every poll or wait loop; use metrics and structured logs to detect long-held locks, rising timeouts, or a business key turning into a hotspot.

When investigating incidents, determine which session/transaction owns the lock, whether that work is still making progress, whether the transaction is waiting on other data locks, and whether the lock is transaction- or session-scoped. Seeing a busy lock name alone is insufficient to conclude the owning worker has hung.

## 12. Checklist for Designing an Advisory Lock

Before introducing an advisory lock into a business flow, verify:

1. **Logical resource:** what exactly must be processed sequentially?
2. **Business key:** which namespace, tenant, ID, and normalization rules form a unique identifier?
3. **Ownership scope:** transaction or session? What automatically releases the lock?
4. **Acquisition timing:** is the lock acquired before reading and checking the protected state?
5. **Timeout:** what is the maximum wait duration, or should try-lock mode be used?
6. **Cleanup:** how are success, exceptions, timeouts, rollbacks, and connection drops handled?
7. **Connection pool:** could a session be reused while still holding a lock?
8. **Deadlocks:** are multiple locks acquired in a unified order?
9. **Data protection:** are constraints or DBMS mechanisms in place to preserve correctness if a path skips locking?
10. **Observability:** are metrics collected for wait times, hold times, timeouts, and release errors?

Advisory locks by business key are a valuable tool for coordinating processes working on a logical resource. Their effectiveness relies on consistent key naming, acquiring locks at the right moment, and intentionally binding lock lifecycles to transactions or sessions. With session locks, release responsibility falls directly on the application; with transaction locks, commit or rollback forms a clear release boundary. Combining this protocol with data constraints, bounded timeouts, and observability helps prevent duplicate processing while remaining resilient when workers fail.
