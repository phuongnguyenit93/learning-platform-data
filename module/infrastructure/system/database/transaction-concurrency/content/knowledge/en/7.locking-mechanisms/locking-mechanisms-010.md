# Distinguishing Transactional Locks from Advisory Locks

In concurrent processing, multiple transactions may simultaneously want to modify the same piece of data or perform work related to the same resource. The database needs coordination mechanisms to prevent conflicting operations from corrupting data or producing inconsistent results.

Two common mechanisms are **transactional locks** and **advisory locks**. Both can cause one transaction to wait for another, but they protect different things:

- **Transactional locks** are locks used by the DBMS to protect data and data structures being read or modified by a transaction.
- **Advisory locks** are locks on a logical identifier agreed upon by the application. The DBMS manages lock granting and waiting, while the meaning of the locked resource is defined by the application.

An easily confused point: an advisory lock can also be held for the duration of a transaction. Therefore, the phrase "transactional lock" in this article refers to data locks used by the DBMS to protect operations on data; it does not mean every lock held until the end of a transaction is a data lock.

## 1. Quick Comparison

| Criterion | Transactional Lock (transaction/data lock) | Advisory Lock |
|---|---|---|
| Purpose | Protects data or data structures against conflicting operations | Coordinates processing flows interested in the same logical resource |
| Locked object | Row, table, index key, data range, or object supported by the DBMS | An identifier key defined by application convention, such as **customer:1001** or **report:202611** |
| Who requests the lock? | The DBMS typically acquires it automatically during **INSERT**, **UPDATE**, **DELETE**; applications can also request it explicitly via locking statements | The application explicitly calls the advisory lock API |
| What does the DBMS understand is protected? | The DBMS knows which data or data structure the lock is bound to | The DBMS only knows which lock identifier is held; the business meaning of the identifier belongs to the application |
| Who must obey? | Conflicting data operations are coordinated by the DBMS according to locking rules and isolation level | Only processing flows using the same advisory lock convention coordinate with each other |
| Release timing | Typically when the transaction commits or rolls back; details depend on lock type and DBMS | Depends on API: may be transaction-scoped or session-scoped |
| Role in integrity | Part of the DBMS data protection mechanism, combined with constraints and isolation | Assists in coordinating work; by itself does not replace constraints or integrity checks |

The core difference lies in **the relationship between the lock and the data**. Transactional locks protect data managed by the DBMS. Advisory locks protect a processing convention that the application expects components to follow together.

## 2. Transactional Locks: How the DBMS Protects Data

When a transaction updates a row, the DBMS must control other transactions trying to modify that same row. Without this mechanism, two transactions could overwrite each other's results or drive the data into an invalid state.

For example, two customers simultaneously buy the last item in stock. The **UPDATE** statement must be coordinated by the DBMS so two transactions do not simultaneously deduct quantity from the same old value.

~~~sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101
  AND quantity > 0;

-- Application checks the number of affected rows:
-- 1 row: successfully reserved one item
-- 0 rows: insufficient product quantity remaining

COMMIT;
~~~

When running **UPDATE**, the DBMS automatically acquires the locks needed to protect the operation. If another transaction holds a conflicting lock on the same data, the operation may have to wait. The conditional clause **quantity > 0** also prevents reducing stock below 0; a **CHECK (quantity >= 0)** constraint can be added so the DBMS enforces this invariant at the data level.

An application can also explicitly request row locks before checking and updating:

~~~sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 101
FOR UPDATE;

-- Application inspects quantity while still holding the row lock.

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101
  AND quantity > 0;

COMMIT;
~~~

**SELECT ... FOR UPDATE** instructs the DBMS to lock the selected rows according to the DBMS's semantics. Other transactions wanting to update or acquire conflicting locks on those rows must wait until the lock is released. Ordinary **SELECT** statements can still read previously committed versions in DBMSs using MVCC; do not assume every type of row lock blocks all reads.

### Where Does the DBMS Acquire Locks?

Depending on the statement, isolation level, and DBMS, the DBMS may manage locks at multiple levels:

- **Row lock**: locks one or more rows.
- **Table lock**: table-level lock, typically with multiple modes having different compatibility levels.
- **Index/key/range lock**: locks index keys or key ranges in DBMSs and scenarios that support them.
- **Predicate lock**: records read ranges to support conflict detection in certain isolation mechanisms.

Not every DBMS uses the same names, granularities, or algorithms. Some DBMSs rely heavily on MVCC to allow readers to keep reading committed versions while another transaction writes. Therefore, when analyzing a specific scenario, inspect the statement type, isolation level, and documentation for the DBMS in use.

The key point is that the DBMS understands which data operations conflict and applies its locking rules automatically, even when the application does not invoke a dedicated locking function.

## 3. Advisory Locks: Application Locking of a Logical Resource

There are scenarios where an application wants to ensure only one worker executes a task at a time, yet that task does not map directly to an existing row.

Examples:

- Generating a monthly report for a customer only once at a time.
- Running only one sync job for the same account.
- Processing an order by only one business workflow at a time.
- Preventing two workers from simultaneously initializing a resource with the same business key.

The application can request an advisory lock with an identifier key. The DBMS grants the lock to a transaction or session; if another flow requests a conflicting lock with the same identifier, it must wait or receive a failure result indicating the lock could not be acquired, depending on the API called.

The example below uses PostgreSQL. Two integers are defined by application convention: **7001** is the namespace for monthly report generation, and **202611** is the reporting period.

~~~sql
BEGIN;

SELECT pg_advisory_xact_lock(7001, 202611);

-- Only one transaction using the same key pair
-- (7001, 202611) can pass through this critical section at a time.

INSERT INTO monthly_reports (period_code, generated_at)
VALUES (202611, CURRENT_TIMESTAMP)
ON CONFLICT (period_code) DO NOTHING;

COMMIT;
~~~

**pg_advisory_xact_lock** acquires a transaction-scoped advisory lock. If another transaction also calls the function with key pair **(7001, 202611)**, it will wait until the lock-holding transaction finishes. When the transaction commits or rolls back, the lock is automatically released.

The DBMS does not inherently know that **202611** is a reporting period, nor does it know that the **monthly_reports** table relates to that lock. The meaning of the two lock numbers comes purely from application convention. Another piece of code can update or delete rows in **monthly_reports** without calling the advisory lock; the DBMS still permits that operation if no other data lock prevents it.

Therefore, advisory locks coordinate only those processing flows that follow the same lock convention. In the example, the **UNIQUE** constraint on **period_code** is still needed to enforce the rule of at most one report per period, even if a write path forgets to acquire the advisory lock.

### Advisory Locks Do Not Require an Existing Data Row

This is a case where advisory locks shine. Suppose two workers both check whether the November report already exists. If no row exists yet, there is no existing row for **SELECT ... FOR UPDATE** to lock. Both workers could observe "does not exist yet" and both try to create it.

An advisory lock on the business key **report:202611** lets the application coordinate even before the report row has been created. Still, a unique constraint remains the final line of defense for data uniqueness.

## 4. Lifetime Scope of Advisory Locks

Advisory locks do not always persist until the end of a transaction. Scope depends on the API provided by the DBMS.

In PostgreSQL, there are two common families:

| API | Lock Scope | When Released |
|---|---|---|
| **pg_advisory_xact_lock(...)** | Transaction | Automatically when the transaction commits or rolls back |
| **pg_advisory_lock(...)** | Session/connection | When calling the corresponding unlock function or when the session ends |

You can use the **pg_try_advisory_xact_lock(...)** variant if you want to attempt acquiring the lock without waiting. The function returns **true** if the lock is acquired and **false** if a conflicting lock is currently held.

~~~sql
BEGIN;

SELECT pg_try_advisory_xact_lock(7001, 202611);

-- If result is true: proceed with processing.
-- If result is false: skip, retry later, or report that the job is already in progress.

COMMIT;
~~~

With session-level locks, **COMMIT** or **ROLLBACK** does not automatically release the lock. This requires special attention when applications use connection pools: a connection can be returned to the pool while the advisory lock remains held on that session, causing the next request receiving that connection to encounter unexpected lock state. If using this lock type, the application must explicitly manage unlocking and connection lifecycle.

Some DBMSs scope application locks differently. For example, SQL Server supports application locks via **sp_getapplock** with transaction or session ownership. MySQL provides **GET_LOCK** with connection-bound scope. Oracle provides user lock mechanisms via **DBMS_LOCK**. Do not assume function names or release behavior are identical across DBMSs.

## 5. When Should Each Type Be Used?

Choose based on what needs to be protected.

| Scenario | Appropriate Mechanism | Reason |
|---|---|---|
| Updating an account's balance | Transactional data locks, combined with constraints/conditional updates | The DBMS must coordinate write operations on actual data |
| Reserving an existing inventory row | Conditional **UPDATE** or explicit row locking | The state to protect lives inside the data row |
| Two workers creating a report for a period with no row yet | Advisory lock on business key, combined with unique constraint | Can lock a logical resource before a row exists |
| Allowing only one sync job to run per account | Advisory lock by account ID | The resource to coordinate is a logical job |
| Ensuring non-duplicate emails or unique order codes | Unique constraint | This is a data rule the DBMS must enforce across all write paths |

Both mechanisms can be used in the same workflow. Advisory locks coordinate work at the business level; transactional locks protect actual rows during reads and writes. Constraints protect data invariants that every write path must obey.

For example, when generating a report for a period:

1. Acquire an advisory lock on the period identifier to prevent multiple workers from running the workflow concurrently.
2. Read or write report rows inside a transaction.
3. Use a unique constraint to ensure two reports cannot be stored for the same period.
4. Commit to release the transaction-scoped advisory lock and the transaction's data locks.

## 6. Common Design Mistakes

### Processing Flows Not Using the Same Lock Key

Advisory locks only create conflicts when flows request the same lock identifier according to the DBMS's compatibility rules. If worker A locks **(7001, 202611)** while worker B locks **(7002, 202611)**, the DBMS treats them as two different locks. Both workers can still run concurrently.

Therefore, clearly define namespaces, key generation rules, and the meaning of each component. Every service or worker coordinating a resource must share the exact same convention.

### Hashing String Keys Without Accounting for Collisions

Applications often have string business keys such as **customer:1001** or **report:202611**, whereas advisory lock APIs may accept integers. If strings are converted to hashes, two different strings can produce the same hash value. Unrelated jobs may then block one another.

Such collisions reduce parallelism; worse, inconsistent mapping across services causes them not to lock the same resource as intended. Use a well-defined mapping convention, separate namespaces, and understand the DBMS's lock key size limits.

### Assuming Advisory Locks Automatically Protect Data Rows

An **UPDATE** statement does not automatically check whether the application acquired an advisory lock. If a flow bypasses the advisory lock protocol, it can still update data unless blocked by data locks, constraints, or other conditions.

If the requirement is "no two rows may share the same code," use a unique constraint. If the requirement is "quantity must not be negative," use conditional updates and/or check constraints. Advisory locks can supplement coordination, but do not replace these data rules.

### Holding Session Locks Too Long

Session-level advisory locks can outlive multiple transactions. If a connection is reused from a pool while the lock has not been released, subsequent requests can be affected. For work with clear transaction boundaries, transaction-scoped locks are usually much easier to manage in terms of lifecycle.

### Creating Deadlocks Through Lock Acquisition Order

Two transactions can deadlock if each holds one lock and waits for the other's lock. For example, transaction A acquires the lock for account 1 and waits for account 2, while transaction B acquires the lock for account 2 and waits for account 1.

If multiple advisory locks must be acquired, enforce a consistent lock ordering, such as always locking in ascending account ID order. Also design timeouts, deadlock error handling, and retries aligned with business requirements. Avoid infinite retries or keeping transactions open long while waiting on external operations.

## 7. How to Remember

- Need to protect a row or data being read/written? Use transactional data locking, appropriate update statements, and constraints.
- Need to coordinate a logical resource named by the application, even before a data row exists? An advisory lock may fit.
- Need to guarantee a rule always holds regardless of which service receives a request? Enforce that rule in the DBMS with constraints or conditional data operations.
- When using advisory locks, all involved flows must agree on identifiers, lock scope, and release rules.

Transactional locks and advisory locks solve two different layers of problems. Data locks help the DBMS manage conflicts when transactions operate on data. Advisory locks help applications coordinate tasks around a logical resource. Understanding clearly what is being locked, who is responsible for obeying the lock, and when it is released will guide you to the right mechanism for every concurrency scenario.
