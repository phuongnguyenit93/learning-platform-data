# Shared Locks, Exclusive Locks, and Lock Scope: Core Concepts

Two staff members process class enrollments at the same time. One is confirming class details; the other needs to update capacity. If both operate concurrently without a coordination mechanism, one may read stale data while the other modifies it, or two requests may both claim the final seat.

A database management system (DBMS) uses **locks** to coordinate concurrent operations that may conflict. Two foundational concepts are:

- **Shared lock (commonly denoted S):** allows multiple transactions to hold compatible locks simultaneously for reading or checking data; typically prevents other transactions from modifying or deleting the locked object.
- **Exclusive lock (commonly denoted X):** grants exclusive rights to operate on an object within the lock scope; typically prevents other conflicting locks from being granted to other transactions.

Locks also have **scope (granularity/scope)**: they can apply to a row, data page, table, or broader object. Broader scope is usually easier to coordinate but can restrict unrelated transactions; narrower scope usually allows more transactions to run in parallel but requires managing more locks.

This lesson belongs to the **Concurrent Access** chapter of the **DATABASE_FUNDAMENTALS** module. It uses PostgreSQL to illustrate row-lock and table-lock syntax; naming, lock compatibility, and wait behavior can vary across DBMSs.

After this lesson, you can:

- Explain the purpose of locks in concurrent access.
- Distinguish the basic meanings of shared locks and exclusive locks.
- Understand lock scope across rows, pages, tables, index key ranges, and application locks.
- Use PostgreSQL `SELECT ... FOR SHARE`, `SELECT ... FOR UPDATE`, and `LOCK TABLE`.
- Distinguish row locks from MVCC and plain read queries.
- Recognize lock contention, lock waits, deadlocks, and risks of holding locks too long.
- Choose a locking strategy suited to a transaction and recognize differences across DBMSs.

## 1. Why Does a Database Need Locks?

A system can receive many requests simultaneously:

- Students enrolling in a class.
- Staff updating capacity.
- A background job canceling expired enrollments.
- A report reading the student roster.
- An administrator editing course details.

If each transaction operated as if it were the only one using the data, operations could interleave in ways that produce incorrect results.

For example, a warehouse has 1 unit of a product left. Two staff members both read the quantity as 1 and then each processes an order. Without coordination, both may assume the product is still available and confirm two orders.

**Locks help coordinate access to data that may conflict.** When one transaction holds a lock, another transaction may have to wait, be granted a compatible lock, or be rejected depending on the lock mode and DBMS.

Locks do not automatically replace:

- Data constraints such as `CHECK`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`.
- `BEGIN`/`COMMIT`/`ROLLBACK` transactions.
- Transaction isolation levels.
- Business rules such as "a student can have only one active enrollment in a class."

These mechanisms work together to protect data correctness.

## 2. Illustrative Scenario: Two Transactions Updating Seat Count Together

Suppose class `SQL101` has a capacity of 30 seats and currently 29 people are enrolled. Two requests A and B both want to enroll a new learner.

If both transactions read `remaining_seats = 1` before updating, both can conclude "seats are available." If checking and decrementing seats are not coordinated atomically, the system risks confirming over capacity.

A simple interleaved schedule:

```text
Transaction A                       Transaction B
-------------                       -------------
Read remaining_seats = 1
                                    Read remaining_seats = 1
Decide: seat available
                                    Decide: seat available
Decrement seat count
                                    Decrement seat count
Commit
                                    Commit
```

This is an example of a **race condition**: the outcome depends on how operations interleave over time.

Locks can force two transactions updating the same row to serialize at the necessary point. When A holds an exclusive lock on the class row, B must wait before acquiring a conflicting lock. After A commits, B resumes and reads the updated state according to isolation level rules.

**Key point:** merely adding a `SELECT` to check remaining seats is not enough. You must ensure the check and update are coordinated within the same transaction using an appropriate lock or atomic update.

## 3. Shared Locks and Exclusive Locks

Two basic lock types are typically introduced as follows:

### 3.1. Shared Lock (S)

A shared lock represents read/check access that multiple transactions can hold simultaneously when compatible.

Conceptual example:

- Transaction A acquires a shared lock on a row.
- Transaction B also acquires a shared lock on that same row.
- Both transactions can hold shared locks together.
- Transaction C wanting an exclusive lock to modify the row must wait until conflicting shared locks are released.

Shared locks are useful when protecting referenced data from changing while a transaction executes a sequence of operations depending on the data it read.

### 3.2. Exclusive Lock (X)

An exclusive lock lets a transaction operate on an object exclusively. Other locks conflicting with X typically must wait.

Example:

- Transaction A acquires an exclusive lock on an inventory row.
- Transaction B wanting a conflicting shared or exclusive lock on the same row must wait.
- Once A commits or rolls back and the lock is released, B can proceed.

### 3.3. Conceptual Compatibility Matrix

The simplified matrix below describes S/X modes in the basic model:

| Currently Held Lock | Requesting S | Requesting X |
| --- | --- | --- |
| S | Compatible | Conflict |
| X | Conflict | Conflict |

Interpretation:

- Multiple transactions can hold S simultaneously on the same object.
- An X lock normally cannot coexist with another S or X lock on the same object.
- On conflict, the requesting transaction typically must **wait** or receive a timeout/deadlock error depending on the situation.

**This is an introductory model.** Real DBMSs have finer-grained lock modes, such as intention locks, update-share locks, key locks, and index range locks. Do not use the simple S/X matrix to deduce every scenario across all database systems.

## 4. How Long Is a Lock Held?

Lock scope answers "which object is locked"; **lock duration** answers "until when is the lock held."

In many explicit locking operations, a lock is held until:

- The transaction `COMMIT`s.
- The transaction `ROLLBACK`s.
- The transaction ends due to an error or is aborted by DBMS rules.

Example:

```sql
BEGIN;

SELECT course_id, title
FROM courses
WHERE course_id = 'SQL101'
FOR SHARE;

-- Operations depending on the course information
-- execute inside the same transaction.

COMMIT;
```

In PostgreSQL, a row lock acquired by `FOR SHARE` is held until the end of the transaction. If you run `SELECT ... FOR SHARE` in autocommit mode, the transaction typically ends right after the statement, releasing the lock immediately. When you need to protect a sequence of operations, open an explicit transaction.

### Statement-Level vs. Transaction-Level Locks

Some DBMSs have lock modes or lock hints with different retention durations; some locks last until the end of the statement, while others last until the end of the transaction. Exact behavior also depends on isolation level and lock type.

When reading DBMS documentation, determine:

1. When is the lock acquired?
2. Is it held until the end of the statement or the end of the transaction?
3. What releases the lock?
4. Can it be upgraded from S to X?
5. When waiting for a lock, can the transaction time out or be aborted?

Never assume every `SELECT` holds locks until `COMMIT`. In PostgreSQL, a plain `SELECT` relies on MVCC and does not acquire row-level shared locks the way `SELECT ... FOR SHARE` does.

## 5. Lock Granularity (Scope)

A DBMS can lock at different levels. Common concepts:

| Scope | Locked Object | Example Impact |
| --- | --- | --- |
| **Row** | A specific row. | Locking enrollment row 501 while updating status. |
| **Page/Block** | A block containing multiple rows or index entries. | Some DBMSs can lock an entire page, affecting other rows on that page. |
| **Table** | The entire table. | Prevents certain writes or DDL while held. |
| **Key range** | A range of key values in an index. | Prevents inserting/modifying records inside the protected range at certain isolation levels. |
| **Broader object** | Schema, database, or logical resource. | DDL or administrative operations protecting structure. |
| **Application (advisory)** | A logical identifier agreed upon by the application. | Ensures only one process runs an aggregation job for a given work key. |

Not every DBMS supports all levels in the same way. PostgreSQL has table locks, row locks, advisory locks, and predicate locks for Serializable Snapshot Isolation; internal page locks can appear in system internals but are not a typical locking interface manipulated directly by applications.

### 5.1. Broader Scope Affects More Operations

If you lock only row `enrollments.enrollment_id = 501`, another transaction can still update row 502 if no constraint or broader lock conflicts.

If you lock the entire `enrollments` table, operations on unrelated rows may also be blocked depending on the lock mode.

Hence, narrow locks usually increase parallelism, whereas broad locks can simplify certain consistency operations at the cost of reduced concurrency.

### 5.2. Lock Scope and Number of Locks

Row locks let many transactions work on different rows concurrently. In exchange, a statement updating millions of rows may have to manage a large number of locks or lock states.

Table locks reduce the number of lock objects to track, but have wider impact. Some DBMSs implement **lock escalation**: when the number of fine-grained locks exceeds a threshold, the system can promote the scope to a table or broader lock. Do not assume all DBMSs perform escalation identically.

## 6. Row Locks in PostgreSQL: FOR SHARE and FOR UPDATE

PostgreSQL supports explicit row locking via locking clauses at the end of a `SELECT` statement.

Two basic forms:

- `FOR SHARE`: acquires a shared lock on selected rows.
- `FOR UPDATE`: acquires a stronger lock, typically used when the transaction intends to modify or delete those rows.

Example table:

```sql
CREATE TABLE courses (
    course_id VARCHAR(20) PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    is_open BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO courses (course_id, title, is_open)
VALUES ('SQL101', 'Introduction to SQL', TRUE);
```

### 6.1. Acquiring a Shared Lock

```sql
BEGIN;

SELECT course_id, title, is_open
FROM courses
WHERE course_id = 'SQL101'
FOR SHARE;

-- Perform steps requiring assurance that the course row
-- is not modified/deleted by another transaction before completion.

COMMIT;
```

In PostgreSQL, `FOR SHARE` locks the returned rows in shared mode. Another transaction can also acquire a compatible shared lock on the same row. A transaction trying to update or delete that row typically must wait.

Shared locks are useful when a transaction needs to guarantee referenced data does not change while performing a sequence of dependent operations.

### 6.2. Acquiring an Exclusive Lock

```sql
BEGIN;

SELECT course_id, title, is_open
FROM courses
WHERE course_id = 'SQL101'
FOR UPDATE;

UPDATE courses
SET is_open = FALSE
WHERE course_id = 'SQL101';

COMMIT;
```

`FOR UPDATE` acquires a strong row lock, preventing other transactions from acquiring conflicting row locks or modifying/deleting that row until the transaction ends.

### 6.3. No Rows Means No Corresponding Row Lock

If the query finds no rows:

```sql
SELECT *
FROM courses
WHERE course_id = 'UNKNOWN'
FOR UPDATE;
```

there are no result rows on which to acquire a row lock. If business logic must also protect the case where **a row does not yet exist**, consider range locking, advisory locks, unique constraints, or another strategy. You cannot rely on `FOR UPDATE` on an empty result to lock a "gap" across all DBMSs.

## 7. PostgreSQL Row-Lock Modes Beyond S/X

PostgreSQL does not have only two row-lock modes S and X. It provides four modes commonly used via `SELECT ... FOR ...`:

| Syntax | General Purpose |
| --- | --- |
| `FOR KEY SHARE` | Protects referenced key values of a row; allows certain updates that do not change keys. |
| `FOR SHARE` | Shared lock stronger than `KEY SHARE`; prevents conflicting updates/deletes. |
| `FOR NO KEY UPDATE` | Update lock weaker than `FOR UPDATE` when referenced keys are not modified. |
| `FOR UPDATE` | Strongest row-lock mode in this group. |

Key compatibilities in PostgreSQL:

- Two transactions both acquiring `FOR SHARE` on a row are compatible.
- `FOR UPDATE` conflicts with all other row-lock modes on the same row.
- `FOR NO KEY UPDATE` conflicts with `FOR SHARE` and stronger update modes.
- `FOR KEY SHARE` can be compatible with certain updates that do not alter keys.

Exact compatibility depends on the exact modes; for deep analysis, consult the row-level lock conflict table in the PostgreSQL documentation for your deployed version.

**Do not equate `FOR SHARE` with `FOR KEY SHARE`.** `KEY SHARE` is narrower, designed to protect referenced keys, while `SHARE` blocks more kinds of updates.

## 8. Row Locks Are Not the Same as Blocking Every Read Query

PostgreSQL uses **MVCC (Multi-Version Concurrency Control)** to let multiple transactions read data versions matching their snapshots.

Therefore, if transaction A holds `FOR UPDATE` on a row, a plain `SELECT` in transaction B can generally still read the snapshot-appropriate version rather than waiting on the row lock as in traditional shared read locking.

Example:

```sql
-- Session A
BEGIN;
SELECT *
FROM courses
WHERE course_id = 'SQL101'
FOR UPDATE;

-- Keep transaction open without COMMIT.
```

```sql
-- Session B
SELECT *
FROM courses
WHERE course_id = 'SQL101';
```

In PostgreSQL, B's plain `SELECT` is generally not blocked by A's row lock. However, if B also requests a conflicting row lock:

```sql
-- Session B
SELECT *
FROM courses
WHERE course_id = 'SQL101'
FOR SHARE;
```

then B may have to wait for A to finish.

This is a key distinction between:

- **Plain read:** retrieves the data version per MVCC snapshot.
- **Locking read:** asks the DBMS to lock rows to coordinate with other writers/lockers.

Read and lock behavior in other DBMSs can differ, especially depending on isolation level and storage engine.

## 9. Table Locks in PostgreSQL

Beyond row locks, PostgreSQL provides table lock modes. For example:

```sql
BEGIN;

LOCK TABLE courses IN SHARE MODE;

-- Operations in the transaction

COMMIT;
```

`LOCK TABLE ... IN SHARE MODE` acquires a table lock in `SHARE` mode. This mode allows ordinary read queries, yet conflicts with write table locks such as `ROW EXCLUSIVE` acquired by normal `INSERT`, `UPDATE`, and `DELETE` statements.

Common PostgreSQL table lock modes:

| Mode | General Meaning |
| --- | --- |
| `ACCESS SHARE` | Lightweight table lock, normally acquired by `SELECT`. |
| `ROW SHARE` | Normally acquired on the table by `SELECT ... FOR UPDATE/SHARE`. |
| `ROW EXCLUSIVE` | Normally acquired by `INSERT`, `UPDATE`, `DELETE`. |
| `SHARE` | Allows concurrent reads while blocking many write operations. |
| `ACCESS EXCLUSIVE` | Strongest mode, conflicts with all other table lock modes; many DDL operations require it. |

The name `ROW EXCLUSIVE` is easy to misunderstand: it is **a table lock mode name** in PostgreSQL, not an indication that the statement only locks a single row exclusively.

### When Is a Table Lock Reasonable?

- A maintenance operation needs to prevent concurrent writes across the whole table.
- A workflow needs table-wide protection for structure or data.
- A bulk job has a clear reason to block other operations.

Before using a table lock, consider whether row locks or constraints can solve the problem with smaller scope. Overly broad table locks can bottleneck an entire application's write traffic.

## 10. Row Locks, Table Locks, and Index Locks: Comparison Examples

Suppose an `inventory` table has 10,000 products.

| Operation | Typical Lock Scope Involved | Expected Impact |
| --- | --- | --- |
| Updating inventory for product 1001 | The updated row, plus required table locks. | Another transaction can still update product 1002. |
| `SELECT ... FOR UPDATE` with condition returning 10 rows | The selected rows and related table locks. | Other transactions may block when locking those rows. |
| `LOCK TABLE inventory IN SHARE MODE` | Whole table in SHARE mode. | Can block write operations across many rows. |
| Index range query under a specific isolation level | May involve predicate/range locks depending on DBMS. | Prevents certain phantoms or range inserts. |
| Advisory lock by job ID | Logical resource defined by application convention. | Coordinates jobs even without locking a specific table row. |

**Do not deduce lock scope solely from the `WHERE` clause.** A DBMS can lock additional related objects; index type, isolation level, query execution plan, cascades, and storage engine implementation all play a role.

## 11. Range Locks and Phantoms: Why Locking Existing Rows Is Sometimes Not Enough

Suppose transaction A checks:

```sql
SELECT *
FROM enrollments
WHERE course_code = 'SQL101'
  AND status = 'active';
```

A sees 29 rows. Meanwhile, transaction B inserts a new enrollment for `SQL101`. If A locked only existing rows, the new row inserted by B was not part of the initial lock set.

A newly appearing row matching the query condition is called a **phantom row** in concurrency terminology.

Some DBMSs and isolation levels use **key-range locks**, predicate locks, or other mechanisms to protect the whole condition range rather than just existing rows. In PostgreSQL, Serializable Snapshot Isolation uses predicate locks to detect read/write conflicts that could cause anomalies; they do not behave like ordinary blocking row locks.

Never assume `SELECT ... FOR UPDATE` on current rows automatically locks all future rows that could match the condition. If you need to enforce a rule like "total enrollments for a class must not exceed capacity," choose an appropriate transaction and constraint strategy.

## 12. Transaction Example: Using FOR UPDATE to Protect Seat Count

A straightforward way to illustrate is maintaining remaining seats on the class row. Suppose:

```sql
CREATE TABLE class_offerings (
    offering_id BIGINT PRIMARY KEY,
    remaining_seats INTEGER NOT NULL CHECK (remaining_seats >= 0)
);

INSERT INTO class_offerings (offering_id, remaining_seats)
VALUES (100, 1);
```

Enrollment transaction:

```sql
BEGIN;

SELECT remaining_seats
FROM class_offerings
WHERE offering_id = 100
FOR UPDATE;

-- After acquiring the lock, the application checks the value.
-- If seats remain, perform the update:
UPDATE class_offerings
SET remaining_seats = remaining_seats - 1
WHERE offering_id = 100
  AND remaining_seats > 0;

-- The application must check the UPDATE row count.
-- If 0 rows, no seats left; roll back / do not create enrollment.

COMMIT;
```

`FOR UPDATE` makes other transactions wanting to lock/modify the same row wait. Once A commits, B resumes and checks the updated value.

However, this example only illustrates row locking. A real application must ensure:

- An `enrollments` row is created only if the seat update succeeds.
- Both operations belong to **the same transaction**.
- If inserting the enrollment fails, the seat update also rolls back.
- No other write path bypasses this workflow.
- Retries, timeouts, and lock errors are handled.

### An Alternative Atomic Update Approach

If you only need to decrement a counter when seats remain, you can use a conditional `UPDATE`:

```sql
UPDATE class_offerings
SET remaining_seats = remaining_seats - 1
WHERE offering_id = 100
  AND remaining_seats > 0
RETURNING remaining_seats;
```

In PostgreSQL, this statement updates the matching row under the DBMS's concurrency mechanism. The application checks whether a row is returned. If no row is returned, either no seats remain or the ID does not exist.

An atomic update can be simpler than reading and deciding in the application. Even so, if an enrollment record must also be inserted, both steps still belong in one transaction to maintain consistency.

## 13. Lock Waits and Timeouts

When a transaction requests a lock currently held by another transaction in a conflicting mode, it may have to **wait**.

Example:

```text
Session A:
  BEGIN
  SELECT ... FOR UPDATE  -- acquires row lock
  (not COMMITted yet)

Session B:
  BEGIN
  SELECT ... FOR UPDATE  -- waits for A
```

Lock waiting is not necessarily a bug. If A completes quickly, B proceeds normally. But if A hangs, keeps the transaction open long, or waits for user input, B can stay blocked for a long time.

### 13.1. Why Are Timeouts Needed?

Timeouts bound wait durations and protect the system from hung transactions.

PostgreSQL provides the setting:

```sql
SET lock_timeout = '3s';
```

If an operation must wait for a lock longer than the configured duration, PostgreSQL raises a lock timeout error. Scope can be session or transaction depending on `SET` vs. `SET LOCAL`.

Example scoped to one transaction:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';

SELECT *
FROM courses
WHERE course_id = 'SQL101'
FOR UPDATE;

COMMIT;
```

If a timeout occurs, the application must handle the error and decide whether to retry or return an appropriate message. Never retry infinitely, as that can worsen system load.

### 13.2. Timeout Differs from Deadlock

- **Lock timeout:** a transaction waited longer than allowed.
- **Deadlock:** transactions form a mutual wait cycle; the DBMS typically detects it and aborts one transaction to break the cycle.

Both must be handled at the application layer.

## 14. Deadlock: When Transactions Wait on Each Other

Example with two rows A and B:

```text
Transaction T1                  Transaction T2
--------------                  --------------
Lock row A
                                Lock row B
Request lock on row B
                                Request lock on row A
Wait for T2                     Wait for T1
```

T1 holds A and waits for B; T2 holds B and waits for A. Neither transaction can proceed. This is a **deadlock**.

The DBMS usually detects the wait cycle and aborts one transaction as a victim. The remaining transaction can proceed once locks are released.

### How to Reduce Deadlock Risk

1. **Lock in the same order:** every transaction updating multiple rows should acquire locks in a consistent ID order.
2. **Keep transactions short:** do not open a transaction and wait for user input or network calls.
3. **Lock the right scope:** do not lock the whole table when only a few rows are needed.
4. **Use suitable indexes:** avoid scanning and locking unintended rows during locking operations.
5. **Handle retries:** a deadlock victim can re-run the whole transaction when the operation is idempotent and business rules allow.
6. **Monitor queries:** locate workflows with differing update orders or overly long lock retention.

You cannot guarantee zero deadlocks forever in complex multi-transaction systems. The goal is minimizing frequency and handling errors cleanly when reported by the DBMS.

## 15. Lock Scope Depends on Indexes and Query Conditions

Locking depends not only on tables but also on how the DBMS locates data.

Example:

```sql
SELECT *
FROM enrollments
WHERE enrollment_id = 501
FOR UPDATE;
```

If `enrollment_id` is the primary key, the DBMS can quickly locate the target row through its index.

Conversely, if the condition lacks a suitable index, the DBMS may scan many rows to find matching ones. Actual locking impact depends on the DBMS and execution plan; some systems may lock many records or index ranges during the search.

### InnoDB and Next-Key Locks

MySQL InnoDB has record locks, gap locks, and next-key locks. At certain isolation levels and query types, locks can cover index gaps to prevent phantom inserts into the range.

This is why the same SQL statement can have different lock scopes between PostgreSQL and MySQL InnoDB. Never carry over one DBMS's locking mental model to another without checking documentation.

### PostgreSQL Does Not Automatically Escalate Row Locks to Table Locks

PostgreSQL maintains table locks and row locks separately. It does not perform automatic lock escalation from row to table locks the way some other DBMSs may. However, an operation can simultaneously hold a required table lock and many row locks; high lock volumes still incur management overhead and can cause bottlenecks.

## 16. Explicit Locks vs. Implicit Locks

Not every lock comes from writing `FOR SHARE` or `LOCK TABLE`.

### Implicit Locks

The DBMS acquires locks automatically when executing operations:

- `INSERT`.
- `UPDATE`.
- `DELETE`.
- DDL statements.
- Reads or writes requiring special locks.

For example, PostgreSQL acquires a `ROW EXCLUSIVE` table lock for normal write operations while locking affected rows on updates/deletes.

### Explicit Locks

The application or administrator explicitly requests:

- `SELECT ... FOR UPDATE`.
- `SELECT ... FOR SHARE`.
- `LOCK TABLE ...`.
- DBMS advisory locks.

Explicit locks help protect a read–check–write sequence. However, they increase the developer's responsibility: opening/closing transactions properly, choosing suitable scope, and handling waits.

## 17. Advisory Locks: Application-Defined Logical Resource Locks

Some tasks are not tied to a single specific row yet still require only one process running at a time, for instance:

- Only one worker runs monthly revenue aggregation.
- Only one process publishes reports for the same period.
- Only one process handles a logical job key.

PostgreSQL supports **advisory locks**. These are locks on numeric keys chosen by application convention, not automatically tied to table rows.

Example:

```sql
BEGIN;

-- Exclusive lock on an application-agreed resource key.
SELECT pg_advisory_xact_lock(202612, 1);

-- Perform aggregation task inside the transaction.

COMMIT;
```

`pg_advisory_xact_lock` holds the lock until the end of the transaction. PostgreSQL also offers session-level advisory lock functions, which must be explicitly released properly when used.

**Advisory locks are cooperative:** only application paths following the same locking convention are coordinated. They do not stop an arbitrary `UPDATE` from modifying related tables.

Design stable lock keys, avoid accidental key collisions across unrelated resources, and document the convention for all workers.

## 18. Locks and Transaction Isolation Levels

Locks are part of how a DBMS implements concurrency; **isolation levels** define which read/write phenomena are allowed to be observed between transactions.

Commonly referenced levels:

- `READ UNCOMMITTED`.
- `READ COMMITTED`.
- `REPEATABLE READ`.
- `SERIALIZABLE`.

Implementations vary by DBMS. PostgreSQL uses MVCC; `READ UNCOMMITTED` is handled as `READ COMMITTED`, while `SERIALIZABLE` uses conflict detection to guarantee outcomes equivalent to some serial order, potentially requiring applications to retry aborted transactions.

### More Locks Do Not Automatically Mean a Higher Isolation Level

A transaction can use explicit locks under `READ COMMITTED` to protect a specific row. Another transaction can use `SERIALIZABLE` without writing `FOR UPDATE`; the DBMS still tracks required conflicts.

Distinguish:

| Concept | Question Answered |
| --- | --- |
| **Lock mode** | Which lock type is the transaction holding/requesting? |
| **Lock scope** | Does the lock apply to a row, table, range, or logical resource? |
| **Lock duration** | How long is the lock held? |
| **Isolation level** | Which concurrency phenomena are permitted to be observed? |
| **Transaction boundary** | Which changes commit or roll back together? |

Do not use explicit locks as a substitute for understanding isolation levels, nor vice versa.

## 19. Pessimistic Locking vs. Optimistic Concurrency

Two common strategies when multiple users update concurrently:

### 19.1. Pessimistic Locking

Assumes conflicts are likely and acquires a lock before modifying.

Example:

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 1001
FOR UPDATE;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 1001;

COMMIT;
```

Other transactions trying to modify the same row must wait. This works well when conflicts are frequent or when you must read the latest state before deciding changes.

### 19.2. Optimistic Concurrency

Reads data alongside a version number or version column; when updating, writes only if the version has not changed.

Example for a table with `version`:

```sql
UPDATE inventory
SET quantity = quantity - 1,
    version = version + 1
WHERE product_id = 1001
  AND version = 7
  AND quantity > 0;
```

If no row is updated, another transaction may have modified the data or the business condition no longer holds. The application re-reads and decides how to proceed.

This strategy typically avoids holding explicit locks while users edit data. However, the `UPDATE` still uses the DBMS's internal write locking during the write; "optimistic" does not mean lock-free.

### Comparison

| Criterion | Pessimistic | Optimistic |
| --- | --- | --- |
| Assumption | Conflicts are likely; lock upfront. | Conflicts are rare; check version at write time. |
| Detection time | When acquiring the lock or during operation. | When the update condition no longer matches. |
| Pros | Read–modify flow is clearly protected. | Avoids holding locks long while users think. |
| Trade-offs | Possible lock waits, timeouts, or deadlocks. | May need to reload and ask users to retry. |
| Suitable for | Short tasks, high contention, locking specific resources. | Low-conflict editing, versioned records. |

## 20. Monitoring Locks and Waiting Sessions in PostgreSQL

When the system slows down unexpectedly, identify which session holds locks and which is waiting.

PostgreSQL provides the system views `pg_locks` and `pg_stat_activity`. Example:

```sql
SELECT
    a.pid,
    a.usename,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.query,
    l.locktype,
    l.mode,
    l.granted
FROM pg_stat_activity AS a
JOIN pg_locks AS l
  ON l.pid = a.pid
WHERE a.datname = current_database()
ORDER BY a.pid, l.locktype, l.mode;
```

Important columns:

- `pid`: backend process/session ID.
- `state`: session state.
- `wait_event_type` and `wait_event`: category and event currently waited on.
- `locktype`: type of locked resource.
- `mode`: lock mode.
- `granted`: whether the lock is granted or waiting.

To see which session blocks which, you can run:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.query AS blocked_query,
    blocker.pid AS blocker_pid,
    blocker.query AS blocker_query
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocker_pid;
```

Monitoring queries may require appropriate privileges to see full query text of other sessions. Be careful sharing `query` contents, as SQL text can contain sensitive data if applications fail to parameterize properly.

## 21. Common Design and Operational Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Opening a transaction then waiting on a user | Locks held long; many sessions wait. | Open transactions right before writing; never wait on external actions while holding locks. |
| Using a table lock when only one row is needed | Blocks unrelated operations too. | Use row locks or conditional updates where appropriate. |
| Reading then updating without locking/version check | Lost updates or decisions on stale data. | `FOR UPDATE`, version column, or atomic updates. |
| Assuming `FOR UPDATE` locks nonexistent rows | Other transactions can still insert new rows. | Use unique constraints, range/predicate locks, or business-aligned advisory locks. |
| Locking multiple rows in varying orders | Raises deadlock risk. | Acquire locks in a consistent order. |
| Not handling timeouts/deadlocks | Users see random errors or hanging requests. | Handle error codes, bounded retries, and idempotency. |
| Holding locks while calling external APIs | Long locks, system bottlenecks. | Use outbox/worker after commit. |
| Assuming plain SELECTs are always blocked by row locks | Misunderstands MVCC and wait causes. | Distinguish plain reads from locking reads and check DBMS docs. |
| Assuming every DBMS uses identical lock granularity | Behavior differs across deployment engines. | Test with the exact engine, version, and isolation level. |
| Missing indexes for locking conditions | Scans large amounts of data, long durations. | Design indexes for queries and inspect execution plans. |
| Using advisory locks without shared conventions | Some paths skip locks and still conflict. | Document and share common lock acquisition helpers/libraries. |
| Treating locks as data constraints | Invalid data can still enter via another path. | Combine PK, FK, UNIQUE, CHECK, and transactions. |

## 22. Process for Designing Locking Operations

When a business requirement needs locking, follow these steps:

1. **Identify invariants to protect:** e.g., never exceed capacity, prevent concurrent edits to the same record, allow only one worker per job.
2. **Determine data units:** single row, multiple rows, entire table, or logical resource.
3. **Choose strategy:** constraints, atomic updates, pessimistic locks, optimistic versioning, advisory locks, or isolation level.
4. **Pick the smallest sufficient scope:** avoid locking more broadly than necessary.
5. **Define lock hold duration:** keep only within the needed short transaction.
6. **Standardize lock acquisition order:** stay consistent when operating on multiple rows/resources.
7. **Handle waits, timeouts, and deadlocks:** bounded retries, logging, and clear responses.
8. **Test with multiple sessions:** simulate two or more concurrent transactions, not just sequential tests.
9. **Verify the target DBMS:** syntax, lock modes, MVCC, isolation, and escalation.
10. **Monitor production:** lock waits, long transactions, deadlocks, slow queries, and indexes.

### Pre-Deployment Checklist

- [ ] Clearly documented the business invariants to protect.
- [ ] Identified the exact rows/resources to lock.
- [ ] Distinguished shared locks from exclusive locks.
- [ ] Selected appropriate row/table/range/advisory scope.
- [ ] Confirmed whether locks are held until end of statement or transaction.
- [ ] Placed `BEGIN`/`COMMIT`/`ROLLBACK` boundaries properly.
- [ ] Checked the DBMS's MVCC and isolation level.
- [ ] Implemented handling for lock timeouts, deadlocks, and retries.
- [ ] Tested with multiple concurrent connections.
- [ ] Avoided network calls/user waits while holding locks.
- [ ] Checked indexes and query execution plans.
- [ ] Verified all write paths follow the same rules.

## 23. Differences Across Database Management Systems

Lock names and scopes are not identical across DBMSs.

| DBMS | Points to Note |
| --- | --- |
| **PostgreSQL** | MVCC; row locking via `FOR UPDATE`, `FOR SHARE`, `FOR NO KEY UPDATE`, `FOR KEY SHARE`; many table lock modes; does not automatically escalate row locks to table locks like some other DBMSs. |
| **MySQL InnoDB** | Index-record locks, gap locks, and next-key locks depending on isolation level/query; `FOR SHARE` and `FOR UPDATE` supported in modern versions. |
| **SQL Server** | Has S/X lock modes, intent locks, key/page/table locks, and lock escalation; supports hints that must be used cautiously. |
| **Oracle Database** | Has row locks and table locks; `SELECT ... FOR UPDATE` is commonly used to lock rows for update; many details depend on isolation and Oracle internals. |
| **SQLite** | Concurrent write model differs from client-server DBMSs; uses file/database locking and normally allows one writer at a time. |

Do not copy lock statements verbatim across DBMSs. Read official documentation for your exact version and test with your active storage engine and isolation level, especially if the application depends on range locks or row locks.

## 24. Self-Check Exercises

### Exercise 1 — S/X Compatibility

Two transactions both hold a shared lock S on a row. A third transaction wants an exclusive lock X on that same row. What typically happens in the basic S/X model?

**Hint:** X conflicts with S, so the third transaction must wait until conflicting shared locks are released or receive an error via timeout/deadlock mechanisms.

### Exercise 2 — Multiple Readers

Two transactions only need to read the same row and use shared locks. Must they block each other?

**Hint:** No. Shared locks are typically compatible with other shared locks, allowing multiple transactions to hold them concurrently.

### Exercise 3 — Exclusive Lock

Transaction A holds `FOR UPDATE` on a row in PostgreSQL. Transaction B also runs `SELECT ... FOR UPDATE` on that exact row. Can B proceed immediately?

**Hint:** Typically B must wait for A to finish its transaction because the two row-lock requests conflict.

### Exercise 4 — Plain Reads and MVCC

In PostgreSQL, A holds `FOR UPDATE` on a row. B runs a plain `SELECT` on that row. Must B wait?

**Hint:** Not necessarily. Plain reads use MVCC and can generally read a snapshot-appropriate version; B waits only if it requests a conflicting row lock.

### Exercise 5 — Lock Scope

One transaction updates only product ID 1001. Another transaction updates product ID 1002. With row locks and no broader conflicting constraints, can both run concurrently?

**Hint:** Yes. Two different rows generally do not conflict at row-lock scope.

### Exercise 6 — Locking a Nonexistent Row

`SELECT * FROM courses WHERE course_id = 'NEW' FOR UPDATE` returns no rows. Does it lock a nonexistent "NEW" row?

**Hint:** There are no result rows on which to take a row lock. Use a unique constraint, range/predicate lock, or suitable advisory lock if you must protect nonexistent cases.

### Exercise 7 — Lock Duration

In PostgreSQL, a transaction ran `SELECT ... FOR SHARE` and has not committed yet. Until when is the row lock held?

**Hint:** Until the transaction ends via `COMMIT` or `ROLLBACK` (or is aborted per DBMS rules).

### Exercise 8 — Deadlock

T1 locks A then waits for B; T2 locks B then waits for A. What scenario is this? State one way to reduce risk.

**Hint:** Deadlock. You can require all transactions to lock rows in the same order, such as ascending ID.

### Exercise 9 — Table Lock

In PostgreSQL, does `LOCK TABLE courses IN SHARE MODE` have a broader scope than `SELECT ... FOR SHARE` on one row?

**Hint:** Yes. A table lock applies to the entire table in SHARE mode, whereas `FOR SHARE` locks the returned rows along with necessary table-level locks.

### Exercise 10 — Atomic Update

For a `remaining_seats` counter, why can `UPDATE ... WHERE remaining_seats > 0 RETURNING ...` be safer than reading seat count in the application and updating afterward?

**Hint:** Condition checking and modification occur in the same write statement; the DBMS coordinates concurrent updates on the row. The application checks whether a row was returned.

### Exercise 11 — Advisory Lock

A worker acquires `pg_advisory_xact_lock(202612, 1)`. Does this lock automatically block every `UPDATE` on the `courses` table?

**Hint:** No. An advisory lock is a convention-based logical resource lock; only cooperative paths using the same convention are coordinated.

### Exercise 12 — DBMS Differences

Why should you not assume `SELECT ... FOR UPDATE` locks the exact same scope on PostgreSQL and MySQL InnoDB?

**Hint:** Storage engines, indexes, gap/next-key locks, isolation levels, and lock implementations differ. Check documentation and test on the target DBMS.

---

**Remember:** **Shared locks (S)** let multiple transactions hold compatible locks for reading/checking; **exclusive locks (X)** prevent conflicting locks over the same scope. Lock scope can be row, page, table, index range, or logical resource; broader scope tends to reduce parallelism, while narrower scope requires finer management. In PostgreSQL, `FOR SHARE` and `FOR UPDATE` lock selected rows until the end of the transaction, whereas plain `SELECT`s can still read versions via MVCC. For safe concurrent access, define invariants clearly, lock the right scope, keep transactions short, acquire locks in consistent order, handle timeouts/deadlocks, and verify differences in your target DBMS.
