# Isolation and Allowing Multiple Transactions to Run Concurrently

A store has only **one item left in stock**. Two customers place orders for the item almost simultaneously. If both transactions read stock as 1 and both confirm their orders, the system could sell two items when only one physically exists. A bank can encounter a similar bug when two transactions read the same balance, compute concurrently, and overwrite each other's result.

Database management systems allow multiple transactions to run concurrently to serve many users and utilize hardware resources. Yet when transactions read or modify related data simultaneously, **execution order can affect the outcome**. **Concurrency control** mechanisms and **isolation levels** govern which interactions are allowed, when a transaction must wait, and when the system must abort a transaction to preserve correctness.

This lesson belongs to the **Transactions** chapter of the **DATABASE_FUNDAMENTALS** course. It connects transactions with data modeling, locks and integrity constraints, SQL, concurrent access, indexes, and database operations. Practice examples use **PostgreSQL**; behaviors and syntax in other DBMSs may differ.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why concurrent transactions need isolation mechanisms and distinguish **serial execution** from **interleaved execution**.
2. Describe common anomalies: **dirty read**, **non-repeatable read**, **phantom read**, **lost update**, **read skew**, and **write skew**.
3. State the four common SQL isolation levels and understand how PostgreSQL implements them.
4. Explain **MVCC**, snapshots, locks, and their roles in concurrent reads and writes.
5. Select an isolation level and data-protection technique suited to business rules.
6. Use `BEGIN`, `COMMIT`, `ROLLBACK`, `SET TRANSACTION`, `SELECT ... FOR UPDATE`, and atomic update statements.
7. Recognize **deadlocks**, serialization failures, and how to design safe retries.
8. Practice with two SQL sessions to observe transaction waiting, visible data, and conflicts.
9. Distinguish the responsibilities of isolation from `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, and business rules.

## 2. Why Is Isolation Needed?

### 2.1. Transactions and Concurrent Operations

A **transaction** is a unit of work consisting of one or more data read/write operations. A transaction typically starts with `BEGIN` and ends with `COMMIT` or `ROLLBACK`.

Money transfer example between two accounts:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 101;

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 202;

COMMIT;
~~~

Both `UPDATE` statements belong to the same transaction. If the second operation fails and the application rolls back, the debit is also undone. However, a transaction that is correct when running alone may not remain correct when **multiple transactions run interleaved**.

Suppose there are two transactions:

- **T1:** Customer A places an order and decrements inventory.
- **T2:** Customer B orders the same product and also decrements inventory.

Both transactions can execute concurrently over separate connections. The DBMS must decide which transaction is allowed to see the other's changes, which must wait, and whether one must be aborted.

### 2.2. Serial Execution vs. Interleaved Execution

A **serial schedule** runs T1 completely before running T2, or vice versa:

~~~text
T1: R(A)  W(A)  COMMIT
T2:                    R(A)  W(A)  COMMIT
~~~

An **interleaved schedule** mixes operations:

~~~text
T1: R(A)       W(A)              COMMIT
T2:       R(A)       W(A)        COMMIT
~~~

Interleaved execution can yield a result equivalent to a valid serial order, but not every interleaving is safe. A schedule is called **serializable** if its outcome and observable effects are equivalent to at least one serial execution order of the transactions.

**Isolation** describes the degree to which a transaction is separated from concurrent changes. Higher levels eliminate more execution schedules that could produce inconsistent results, in exchange for potentially more waiting or requiring transactions to re-run.

### 2.3. Isolation Does Not Mean All Transactions Must Run One at a Time

The DBMS aims to let independent transactions proceed concurrently, coordinating only when they contend over data or risk violating shared rules. Practical mechanisms may combine:

- **MVCC (Multi-Version Concurrency Control):** maintains multiple row versions so transactions read appropriate snapshots.
- **Locks:** coordinate or block conflicting write/lock operations.
- **Conflict checking:** detects execution schedules that risk being non-serializable.
- **Abort and retry:** rejects a transaction to preserve correctness.

Isolation is part of the **ACID** properties, yet it does not replace business rules or data constraints.

## 3. Reviewing ACID and Where Isolation Fits

| Property | Meaning | Example |
|---|---|---|
| **Atomicity** | Operations in a transaction succeed together or roll back together. | Debiting and crediting in a transfer. |
| **Consistency** | A valid transaction transitions data from one constraint-satisfying state to another. | Non-negative balance if business rules and constraints require it. |
| **Isolation** | Concurrent transactions do not observe interleaved effects in ways violating the chosen isolation level. | Two transactions do not oversell inventory together. |
| **Durability** | After commit succeeds, results are durably stored per DBMS guarantees. | System restart does not lose committed transactions under guaranteed operating conditions. |

**Consistency does not appear automatically just by using transactions.** Designers must define rules and enforce them with locks, `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, transaction logic, or other suitable mechanisms.

For example, if business rules require each order code to be unique, a single transaction does not stop two connections from generating duplicate codes. A `UNIQUE` constraint in the DBMS is needed to handle both concurrent writes.

## 4. Anomalies When Transactions Run Concurrently

To read the examples, use the notation:

- `R1(x)`: transaction T1 reads data item x.
- `W1(x)`: transaction T1 writes data item x.
- `C1`: T1 commits.
- `A1`: T1 rolls back / aborts.

### 4.1. Dirty Read — Reading Uncommitted Data

A dirty read happens when a transaction reads a value written by another transaction that **has not yet committed**. If the writing transaction later rolls back, the reading transaction acted on a value that never became committed data.

Example:

~~~text
T1: UPDATE accounts SET balance = 0 WHERE id = 1
T2: SELECT balance FROM accounts WHERE id = 1  -- sees 0
T1: ROLLBACK
T2: continues processing based on 0
~~~

T2 read a cancelled change. That is a dirty read.

**PostgreSQL does not allow dirty reads**, even when `READ UNCOMMITTED` is declared; that level is treated identically to `READ COMMITTED`. Other DBMSs may behave differently.

### 4.2. Non-Repeatable Read — Reading the Same Row Again Yields a Changed Value

T1 reads a row, T2 updates and commits that row, and then T1 reads the same row again and sees the new value:

~~~text
T1: SELECT balance FROM accounts WHERE id = 1  -- 1000
T2: UPDATE accounts SET balance = 1200 WHERE id = 1
T2: COMMIT
T1: SELECT balance FROM accounts WHERE id = 1  -- 1200
~~~

Inside one transaction, the same key-based query can return different values at two points in time. This is a **non-repeatable read**.

### 4.3. Phantom Read — The Set of Rows Matching a Filter Changes

Phantom read involves **a filter predicate**. T1 reads all orders with status `PENDING`; T2 inserts a new matching order and commits; T1 re-runs the query and sees an additional row:

~~~text
T1: SELECT * FROM orders WHERE status = 'PENDING' -- 5 rows
T2: INSERT INTO orders(order_id, status) VALUES (99, 'PENDING')
T2: COMMIT
T1: SELECT * FROM orders WHERE status = 'PENDING' -- 6 rows
~~~

The newly appearing row in the second read is called a **phantom**. Unlike non-repeatable read, which focuses on a single already-read row, phantom read concerns changes to the **set of rows matching a condition**.

### 4.4. Lost Update — One Transaction's Update Is Overwritten

Suppose initial stock is 10. Two transactions read the quantity and the application computes the new value itself:

~~~text
T1 reads stock = 10
T2 reads stock = 10
T1 computes 10 - 2 = 8
T2 computes 10 - 3 = 7
T1 writes stock = 8 and COMMIT
T2 writes stock = 7 and COMMIT
~~~

The final result is 7, whereas if both sales were valid, stock should be 5. T2's result overwrote T1's change: **lost update**.

In PostgreSQL `READ COMMITTED`, `UPDATE inventory SET stock = stock - 2 ...` performs the subtraction on the updated row version after waiting on the appropriate lock; this is safer than reading into the application and writing back a constant computed from stale data. However, business conditions and all related operations must still be designed properly.

### 4.5. Read Skew — Reading an Inconsistent Combined State

A transaction reads two related rows at two different times while another transaction updates both rows in one transaction. T1 can see part of the state before the update and part after the update.

Example with two accounts totaling 1000:

~~~text
Initial: A = 600, B = 400

T1 reads A = 600
T2 transfers 100 from A to B and COMMIT
    A = 500, B = 500
T1 reads B = 500

T1 sees a sum of 1100, even though the actual total before and after transfer is 1000.
~~~

If T1's two reads occur in separate statements under `READ COMMITTED`, each statement can get a different snapshot. A stable transaction-wide snapshot like PostgreSQL's `REPEATABLE READ` avoids this kind of read skew.

### 4.6. Write Skew — Two Transactions Update Different Rows Yet Break a Shared Rule

Write skew is a subtler anomaly. Each transaction reads the same valid state and then updates **different rows**. Because they do not overwrite the same row, normal row locks do not necessarily prevent the violation.

On-call shift rule example:

> Every shift must have at least one doctor on call.

Initially both doctors A and B are on call. T1 checks and sees B is still on call, so it sets A off call; T2 also sees A is still on call, so it sets B off call:

~~~text
T1: reads A=ON, B=ON
T2: reads A=ON, B=ON
T1: writes A=OFF
T2: writes B=OFF
T1: COMMIT
T2: COMMIT

Result: A=OFF, B=OFF (nobody on call)
~~~

Both transactions write different rows, so some snapshot-based isolation levels still allow both to commit. `SERIALIZABLE` can detect that this schedule cannot match a serial order and abort one transaction. Another design is storing the on-call count in a locked row or enforcing the rule with a suitable data structure or constraint.

### 4.7. Anomaly Summary Table

| Anomaly | What Changes? | Example |
|---|---|---|
| Dirty read | Reading an uncommitted value. | Reading balance 0 before the writer rolls back. |
| Non-repeatable read | Same row re-read with a different value. | Balance changes from 1000 to 1200. |
| Phantom read | Set of rows matching a predicate changes. | Query for PENDING orders grows from 5 to 6. |
| Lost update | One update overwrites another update. | Final stock is 7 instead of 5. |
| Read skew | One transaction sees rows from inconsistent points in time. | Sum of two accounts temporarily appears as 1100. |
| Write skew | Transactions modify different rows yet break a shared invariant. | Both doctors go off call. |

These anomalies are **scenario patterns**; not every DBMS or every isolation level allows all of them.

## 5. Four Isolation Levels in SQL

SQL defines four standard levels. Each makes different promises about read phenomena. DBMSs may implement them using locks, MVCC, or other mechanisms; therefore always check **the documentation of your specific DBMS**, not just the level name.

### 5.1. READ UNCOMMITTED

The lowest isolation level in the SQL standard. By standard definition, it may permit reading uncommitted data and other read anomalies.

Characteristics:

- Can read uncommitted changes from other transactions in DBMSs that support dirty reads.
- Unsuitable when read results drive important business decisions without additional controls.
- PostgreSQL accepts the syntax but executes identically to `READ COMMITTED`, disallowing dirty reads.

### 5.2. READ COMMITTED

Reads only committed data. In PostgreSQL, **each statement** receives its own snapshot at the moment the statement starts.

Characteristics in PostgreSQL:

- No dirty reads.
- Non-repeatable reads can occur: re-reading the same row in a later statement may see newly committed values.
- Phantoms can occur: a predicate query in a later statement may see newly committed rows.
- Concurrent updates on the same row coordinate via row locks; an `UPDATE` may wait for another transaction.

This is PostgreSQL's default level. It works well for many transactional applications when operations are written as atomic statements and backed by constraints protecting rules.

### 5.3. REPEATABLE READ

Under the SQL standard, this level prevents dirty reads and non-repeatable reads, while **still allowing phantom reads**. PostgreSQL implements `REPEATABLE READ` via snapshot isolation that is stronger than that minimum requirement and prevents phantom reads within the same transaction.

In PostgreSQL:

- The snapshot stays fixed throughout the transaction (after the first relevant statement).
- No dirty reads, no non-repeatable reads, and no phantom reads under PostgreSQL's snapshot model.
- **Serialization anomalies can still occur**, notably write skew; hence it is not synonymous with `SERIALIZABLE`.
- If a transaction attempts to update a row already modified by another transaction since its snapshot, PostgreSQL may raise a serialization error and require re-running.

### 5.4. SERIALIZABLE

The strongest of the four levels. The outcome of committed transactions must be equivalent to a valid serial execution order.

In PostgreSQL, `SERIALIZABLE` uses **Serializable Snapshot Isolation (SSI)** to track read/write dependencies that could form serialization cycles. The DBMS can abort a transaction to prevent non-serializable outcomes.

Characteristics:

- Avoids anomalies that PostgreSQL's `REPEATABLE READ` can still permit, including write skew.
- Can encounter serialization errors even without traditional lock deadlocks.
- Applications must be prepared to **retry the entire transaction** upon serialization errors.
- Carries conflict-tracking overhead and may reduce commit rates under high contention.

### 5.5. Standard vs. PostgreSQL Comparison

| Isolation Level | Dirty Read per SQL Standard | Non-Repeatable Read per Standard | Phantom Read per Standard | PostgreSQL Notes |
|---|---|---|---|---|
| `READ UNCOMMITTED` | Possible | Possible | Possible | Executes as `READ COMMITTED`; no dirty reads. |
| `READ COMMITTED` | Not possible | Possible | Possible | Fresh snapshot per statement. |
| `REPEATABLE READ` | Not possible | Not possible | Possible | PostgreSQL uses a fixed snapshot and prevents phantom reads; serialization anomalies / write skew can still happen. |
| `SERIALIZABLE` | Not possible | Not possible | Not possible | Guarantees serial equivalence; transactions may be aborted for retry. |

**Note:** This table describes phenomena per the SQL standard; it is not an exhaustive matrix for every concurrency bug. For instance, lost update, read skew, and write skew also depend on how the application reads/writes, data modeling, and DBMS internals. Identical isolation level names across two DBMSs do not guarantee identical implementations.

## 6. MVCC: Multiple Data Versions

### 6.1. Idea Behind Multi-Version Concurrency Control

**MVCC** is a mechanism that manages multiple versions of data. Rather than forcing every read to wait on every write, the DBMS can let queries read a version matching the transaction's snapshot.

Simple example:

~~~text
Initial value: balance = 1000

T1 begins and reads old snapshot: balance = 1000
T2 updates balance = 1200 and COMMIT
T1 reads again:
  - With a stable snapshot: still sees version 1000
  - With a fresh snapshot in a later statement: may see 1200
~~~

MVCC lets many readers keep reading while writers modify data. However, **MVCC does not automatically make all transactions serializable**; snapshot isolation can still suffer from write skew.

### 6.2. What Is a Snapshot?

A snapshot determines which versions of data a statement or transaction is allowed to see. In PostgreSQL:

- `READ COMMITTED`: each statement takes a new snapshot reflecting transactions committed before that statement's snapshot time.
- `REPEATABLE READ` and `SERIALIZABLE`: the transaction uses a stable snapshot established at the start of its first applicable data operation.

Consequently, two `SELECT` statements inside the same `READ COMMITTED` transaction can see two different committed states. Two `SELECT` statements inside a `REPEATABLE READ` transaction usually read from the same snapshot, even if another transaction commits changes between the two reads.

### 6.3. MVCC Does Not Mean Locks Are Unneeded

In PostgreSQL, `UPDATE`/`DELETE` still must coordinate locks with other write operations. `SELECT ... FOR UPDATE` also acquires row locks. MVCC mainly enables **snapshot reads** without waiting on every uncommitted change.

Operational consequences:

- A transaction left open too long holds an old snapshot, preventing old versions from being cleaned up.
- Updated/deleted tuples must be processed by vacuum according to PostgreSQL mechanics.
- Long transactions can increase storage pressure and impact vacuum.
- MVCC does not replace indexes, constraints, transaction design, or lock monitoring.

Avoid keeping transactions open while waiting for users to fill out forms or calling external services unless truly necessary; doing so prolongs snapshot/lock lifetimes and increases contention.

## 7. PostgreSQL Practice: Choosing Isolation Levels for Transactions

### 7.1. Statement Structure

~~~sql
BEGIN;

SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;

-- SELECT / INSERT / UPDATE / DELETE statements

COMMIT;
~~~

In PostgreSQL, `SET TRANSACTION` must be called **before the first query or data-modification statement** in the transaction. You can also write:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;
-- ...
COMMIT;
~~~

Or set a session default:

~~~sql
SET SESSION CHARACTERISTICS AS TRANSACTION
ISOLATION LEVEL SERIALIZABLE;
~~~

Session settings affect subsequent transactions in that session; be careful with connection pools because connections may be reused. Do not change system-wide defaults just to patch an unanalyzed issue.

### 7.2. Checking the Current Isolation Level

In PostgreSQL:

~~~sql
SHOW transaction_isolation;
~~~

The output is typically `read committed` when using the default. To inspect the session configuration, you can run `SHOW default_transaction_isolation;`.

### 7.3. Commit and Rollback

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 101;

-- Inspect result within the transaction if needed.
SELECT balance
FROM accounts
WHERE account_id = 101;

ROLLBACK;
~~~

After `ROLLBACK`, the change is cancelled. In practice labs, use rollback to test statements without keeping updated data. In applications, handle errors and terminate transactions properly; an errored PostgreSQL transaction generally requires rollback before proceeding.

## 8. Safe Updates: Prefer Atomic Operations and Constraints

### 8.1. Avoid Read–Calculate–Write Using Stale Values

A risky pattern:

~~~text
1. SELECT stock FROM inventory WHERE product_id = 201;
2. Application computes stock - quantity.
3. UPDATE inventory SET stock = <value computed by app>.
~~~

If two requests read the same value and write back results computed from stale data, a lost update can occur.

### 8.2. Using Conditional UPDATE

Create an illustrative table:

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

INSERT INTO inventory(product_id, stock)
VALUES (201, 1);
~~~

An operation selling one item:

~~~sql
UPDATE inventory
SET stock = stock - 1
WHERE product_id = 201
  AND stock >= 1
RETURNING product_id, stock;
~~~

If stock is available, `UPDATE` deducts one unit. If two transactions compete for the last item:

- One transaction updates the row first.
- The other transaction may have to wait.
- In PostgreSQL `READ COMMITTED`, after waiting, `stock >= 1` is evaluated against the updated row version; if stock has dropped to 0, the row no longer matches and `UPDATE` returns **no rows**.

The application must inspect the returned row count:

- One row: reserved/sold successfully per the illustrative rule.
- Zero rows: product does not exist or insufficient stock; distinguish the two cases if business rules require it.

`CHECK(stock >= 0)` is an extra protective layer. It does not replace conditional stock deduction and does not automatically validate the entire order workflow.

### 8.3. Money Transfer: Conditional Updates in the Same Transaction

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500
WHERE account_id = 101
  AND balance >= 500;

-- Application must check exactly one row was updated.
-- If insufficient balance, ROLLBACK and return business error.

UPDATE accounts
SET balance = balance + 500
WHERE account_id = 202;

COMMIT;
~~~

This illustrative SQL must be controlled by the application: **only run the credit statement if the debit statement updated exactly one row**. If the destination account does not exist, roll back so the debit is not retained. Real systems also must check source/destination accounts, currency, status, transaction permissions, unique transaction IDs, and retry handling.

### 8.4. Using UNIQUE for No-Duplicate Rules

Suppose each payment request has a unique idempotency key:

~~~sql
CREATE TABLE payment_requests (
    request_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    idempotency_key TEXT NOT NULL UNIQUE,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    status TEXT NOT NULL
);
~~~

The `UNIQUE(idempotency_key)` constraint is checked by the DBMS even when multiple connections write concurrently. Application-side checks like "`SELECT` first, and if absent then `INSERT`" **are not enough**, because two transactions can both see nothing and both insert. Rely on the constraint and handle conflicts.

## 9. Explicit Locking and Optimistic Locking

### 9.1. SELECT ... FOR UPDATE

When you must read a row and decide based on its current value before updating, you can lock the row:

~~~sql
BEGIN;

SELECT stock
FROM inventory
WHERE product_id = 201
FOR UPDATE;

-- Application checks stock while the lock remains active.
UPDATE inventory
SET stock = stock - 1
WHERE product_id = 201;

COMMIT;
~~~

`FOR UPDATE` requests row locks on matching rows, forcing conflicting write/lock transactions to wait until the transaction finishes. Locks are typically held until `COMMIT` or `ROLLBACK`.

**Note:** normal MVCC `SELECT` queries can still read a snapshot without waiting on `FOR UPDATE` row locks. This lock mainly coordinates with conflicting writes and explicit locks, rather than locking the entire table against all readers.

If no row is found, no row is locked; the application must handle that case.

### 9.2. NOWAIT and SKIP LOCKED

PostgreSQL supports these options:

~~~sql
-- Fail immediately if the row is currently locked with a conflict.
SELECT *
FROM inventory
WHERE product_id = 201
FOR UPDATE NOWAIT;

-- Skip currently locked rows instead of waiting.
SELECT *
FROM jobs
WHERE status = 'READY'
ORDER BY job_id
LIMIT 10
FOR UPDATE SKIP LOCKED;
~~~

`NOWAIT` fits when the application wants immediate feedback rather than waiting. `SKIP LOCKED` is useful for multiple workers pulling jobs from a queue: one worker locks the jobs it claims while others skip locked rows and take different jobs.

`SKIP LOCKED` **is not** a general-purpose consistent read: results can omit rows currently being processed. It suits job queues/work claiming where business semantics accept that behavior, not reports requiring complete row visibility.

### 9.3. Optimistic Locking With a Version Column

If conflicts are rare and you do not want to hold locks while users edit, use **optimistic concurrency control**. Each row carries a version column:

~~~sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);
~~~

The application reads `body` along with `version`. When saving, it supplies the version it originally read:

~~~sql
UPDATE documents
SET body = 'New content',
    version = version + 1
WHERE document_id = 10
  AND version = 7
RETURNING version;
~~~

If another transaction already bumped the version to 8, the `UPDATE` finds no row matching `version = 7`. The application detects the conflict and prompts to reload or merge changes.

This is version-based update detection, not a separate isolation level. Ensure **every write path** increments `version`; if any update path forgets to increment it, the mechanism breaks down.

## 10. Deadlocks and Handling Them

### 10.1. What Is a Deadlock?

A deadlock occurs when transactions wait on each other in a cycle, so none can proceed without intervention.

Example:

~~~text
T1 locks row A
T2 locks row B
T1 needs lock on row B -> waits on T2
T2 needs lock on row A -> waits on T1

T1 waits on T2 and T2 waits on T1: deadlock.
~~~

PostgreSQL detects the deadlock and **aborts one transaction as a victim** to break the wait cycle. The application must handle the error and decide whether to retry the entire transaction if the operation remains valid.

### 10.2. Two-Session Example

Suppose account rows `101` and `202` exist. Open two SQL sessions.

**Session 1**

~~~sql
BEGIN;
UPDATE accounts SET balance = balance - 10 WHERE account_id = 101;
-- Not committed yet; holds lock on row 101.
~~~

**Session 2**

~~~sql
BEGIN;
UPDATE accounts SET balance = balance - 10 WHERE account_id = 202;
-- Not committed yet; holds lock on row 202.
~~~

Continue:

**Session 1**

~~~sql
UPDATE accounts SET balance = balance + 10 WHERE account_id = 202;
-- May wait for Session 2.
~~~

**Session 2**

~~~sql
UPDATE accounts SET balance = balance + 10 WHERE account_id = 101;
-- Forms wait cycle; PostgreSQL will detect deadlock.
~~~

One session receives a deadlock error. The other session can proceed once locks are released. After the error, the aborted transaction's session must roll back before running new commands.

### 10.3. Reducing Deadlock Risk

1. **Lock in a consistent order**: if multiple transactions need rows 101 and 202, always lock 101 first then 202.
2. **Keep transactions short**: never wait on users, call external APIs, or run slow tasks while holding locks.
3. **Update minimal scope**: avoid locking more rows than needed.
4. **Create appropriate indexes** so `UPDATE`/`DELETE` locate rows quickly, reducing lock duration caused by overly broad scans.
5. **Bounded retries** for deadlock errors after rolling back the entire transaction.
6. **Monitor logs and statistics** to identify which two code paths lock in opposite orders.

Locking in the same order reduces risk but does not guarantee zero deadlocks, because triggers, foreign keys, and other tables can also join lock chains.

## 11. SERIALIZABLE and Transaction Retries

### 11.1. Why Can Serializable Abort a Transaction?

`SERIALIZABLE` does not promise every transaction will commit. It promises that **committed transactions** produce results equivalent to a valid serial order. If the DBMS detects a conflict preventing that guarantee, one transaction may be aborted.

In the two on-call doctors example, both T1 and T2 read the same snapshot showing two doctors on call and update different rows. PostgreSQL `SERIALIZABLE` can detect the dangerous read/write dependency and return a serialization error to one transaction. The application must re-run the aborted transaction; when retried, it observes the new state and cannot set both doctors OFF based on the stale decision.

### 11.2. Application-Layer Retry Pattern

Logic pattern:

~~~text
Repeat up to N times:
    BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE
    Execute all business operations
    COMMIT
    If succeeded: finish
    If serialization error:
        ROLLBACK
        wait briefly with backoff/jitter
        restart from beginning
    If other error:
        handle by error type; do not retry blindly
~~~

In PostgreSQL, serialization failures typically carry SQLSTATE `40001`; deadlocks typically carry SQLSTATE `40P01`. Applications should classify errors by SQLSTATE code rather than parsing error message strings.

### 11.3. Never Retry Only Part of a Transaction

If a transaction is aborted by a serialization failure, earlier read-based decisions are no longer a safe foundation. You must **re-read and re-execute the entire business unit**, not just repeat the last `UPDATE`.

Actions outside the DBMS such as sending emails, calling payment gateways, or emitting notifications should not run unconditionally on every retry. Use a **transactional outbox**, idempotency keys, or defer side effects until after commit succeeds.

### 11.4. Retries Must Be Bounded

A practical retry design needs:

- Limits on retry attempts and total elapsed time.
- Backoff with jitter so competing transactions do not collide repeatedly in lockstep.
- Retrying only errors identified as transient and safe to re-run.
- Ensuring operations are idempotent or protected against duplicate execution.
- Logging retry counts, error types, and wait times to spot sustained contention.

Do not retry every error: invalid data, authorization failures, wrong business codes, or missing accounts usually require a business error response rather than repeating.

## 12. Two-Session Practice: Observing READ COMMITTED and REPEATABLE READ

The following labs use PostgreSQL. Open two independent connections to the same database and dataset. Run each scenario in a test schema, never on production data.

### 12.1. Preparing Data

~~~sql
CREATE TABLE isolation_demo (
    id INTEGER PRIMARY KEY,
    value INTEGER NOT NULL
);

INSERT INTO isolation_demo(id, value)
VALUES (1, 100);
~~~

### 12.2. Scenario A — READ COMMITTED Can Re-Read and See New Values

**Session 1**

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT value
FROM isolation_demo
WHERE id = 1;
-- Result: 100
~~~

**Session 2**

~~~sql
BEGIN;

UPDATE isolation_demo
SET value = 200
WHERE id = 1;

COMMIT;
~~~

**Session 1 continues**

~~~sql
SELECT value
FROM isolation_demo
WHERE id = 1;
-- Result: 200 in PostgreSQL READ COMMITTED.

COMMIT;
~~~

Session 1's two `SELECT` statements use two different snapshots, so reading the same row can return two different values.

### 12.3. Scenario B — REPEATABLE READ Preserves the Snapshot

Reset data to 100 before starting:

~~~sql
UPDATE isolation_demo
SET value = 100
WHERE id = 1;
~~~

**Session 1**

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT value
FROM isolation_demo
WHERE id = 1;
-- Result: 100
~~~

**Session 2**

~~~sql
BEGIN;
UPDATE isolation_demo SET value = 200 WHERE id = 1;
COMMIT;
~~~

**Session 1 continues**

~~~sql
SELECT value
FROM isolation_demo
WHERE id = 1;
-- Still sees 100 within the transaction's snapshot.

COMMIT;
~~~

Once Session 1 ends, a new transaction will see 200.

### 12.4. Scenario C — Updating a Row Already Modified Under REPEATABLE READ

Reset data to 100, then:

**Session 1**

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT value FROM isolation_demo WHERE id = 1;
-- 100
~~~

**Session 2**

~~~sql
BEGIN;
UPDATE isolation_demo SET value = 200 WHERE id = 1;
COMMIT;
~~~

**Session 1**

~~~sql
UPDATE isolation_demo
SET value = 150
WHERE id = 1;
~~~

In PostgreSQL, Session 1 can receive a serialization error because the row was updated by another transaction after Session 1's snapshot was established. You must then roll back the transaction.

### 12.5. Scenario D — SERIALIZABLE and Write Skew

This is a conceptual scenario runnable on PostgreSQL to observe serialization errors. Setup:

~~~sql
CREATE TABLE on_call (
    doctor_id INTEGER PRIMARY KEY,
    is_on_call BOOLEAN NOT NULL
);

INSERT INTO on_call(doctor_id, is_on_call)
VALUES (1, TRUE), (2, TRUE);
~~~

**Session 1**

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM on_call WHERE is_on_call;
-- 2
~~~

**Session 2**

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM on_call WHERE is_on_call;
-- 2
~~~

**Session 1**

~~~sql
UPDATE on_call
SET is_on_call = FALSE
WHERE doctor_id = 1;
COMMIT;
~~~

**Session 2**

~~~sql
UPDATE on_call
SET is_on_call = FALSE
WHERE doctor_id = 2;
COMMIT;
~~~

Under PostgreSQL `SERIALIZABLE`, one transaction can be rejected with a serialization failure to prevent both from committing and breaking the rule. This scenario illustrates the SSI idea; exact detection timing and which transaction is aborted depend on the execution schedule.

If you re-run the same scenario under `REPEATABLE READ`, PostgreSQL can allow both transactions to commit because each modifies a different row and both read a snapshot with two doctors on call. That is a write skew example.

## 13. Choosing Isolation Levels by Business Need

No single isolation level is optimal for all operations. Examine which rules must hold and whether they can be enforced by constraints or atomic updates.

| Scenario | Potentially Suitable Approach | Notes |
|---|---|---|
| Reading a list and updating an independent row | `READ COMMITTED` + atomic `UPDATE` | Fits many standard CRUD flows. |
| Reading multiple times from one snapshot for in-transaction reporting | `REPEATABLE READ` | Understand fixed snapshots and transaction duration. |
| Checking multi-row rules with write skew risk | `SERIALIZABLE` or dedicated locking/constraint design | Requires retrying serialization failures. |
| Preventing two requests from creating the same code | `UNIQUE` + `ON CONFLICT` handling | Constraints are the final line of defense. |
| Deducting inventory without going negative | `UPDATE ... WHERE stock >= quantity` + `CHECK` | Verify updated row count. |
| Workers pulling jobs from a queue | `FOR UPDATE SKIP LOCKED` | Suitable when skipping rows held by other workers is acceptable. |
| Users editing documents over a long period | `version` column and optimistic concurrency | Avoids holding locks across user think time. |
| Multi-account or multi-row transfers | Transaction + consistent lock order | Check row counts and handle rollbacks/deadlocks. |

### 13.1. Prefer Constraints Before Raising Isolation

If the rule is simply "no duplicate order numbers," using `UNIQUE(order_number)` is usually clearer and more efficient than raising the whole application to `SERIALIZABLE` and checking before inserting.

If the rule is "non-negative inventory," `CHECK(stock >= 0)` combined with conditional `UPDATE` can be a direct solution.

If the rule spans multiple rows or a query result set, simple constraints may not suffice; evaluate data structures, locks, transactions, and `SERIALIZABLE`.

### 13.2. Distinguishing Business Consistency From Isolation

Isolation controls **how transactions observe and interact with each other**. It does not inherently understand that a customer may place at most three orders, a shift must have at least one person on call, or a balance cannot go negative.

Those rules must be expressed via:

- DBMS constraints wherever possible.
- Atomic update statements with clear conditions.
- Properly scoped transactions.
- Appropriate locks or isolation when rules span multiple rows.
- Retries and reconciliation if the system includes asynchronous steps.

## 14. Common Design and Operational Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Thinking `BEGIN/COMMIT` prevents all conflicts automatically | Transactions can still suffer lost updates or write skew. | Identify invariants and choose constraints/atomic updates/isolation. |
| Using `READ UNCOMMITTED` expecting PostgreSQL to dirty read | PostgreSQL executes it as `READ COMMITTED`. | Read docs for your exact DBMS and version. |
| Using `REPEATABLE READ` and assuming zero serialization anomalies | PostgreSQL can still encounter write skew. | Use `SERIALIZABLE` or design rule-specific protection. |
| Reading values into app and writing back results computed from stale snapshot | Can cause lost updates. | Atomic updates, row locks, or version checks. |
| Checking `SELECT` then `INSERT` without `UNIQUE` | Both transactions can pass the check simultaneously. | Use `UNIQUE` constraints and handle conflicts. |
| Locking rows but holding transactions open too long | Increases waits, deadlocks, and reduces throughput. | Short transactions, consistent lock ordering. |
| Using `SKIP LOCKED` for reports requiring completeness | Omits rows currently locked. | Use only for suitable job-queue / work-claiming flows. |
| Retrying only the last statement after serialization failure | Decisions based on stale snapshot remain. | Roll back and re-run the entire transaction. |
| Unbounded retries | Creates contention loops and amplifies load. | Bounds, backoff, jitter, and monitoring. |
| Sending emails/payments inside a transaction that retries | Side effects can happen multiple times. | Outbox, idempotency keys, and post-commit processing. |
| Ignoring deadlocks because "we use MVCC" | Write/lock operations can still deadlock. | Lock ordering, short transactions, logging, and retries. |
| Not monitoring long-running transactions | Old snapshots, locks, and old row versions linger. | Time limits, session monitoring, and vacuum tracking. |

## 15. Concurrent Transaction Design Checklist

Before deploying a concurrent multi-user business flow, answer:

1. **Which invariants must always hold?** E.g., non-negative stock, unique order codes, at least one person on call per shift.
2. **Does the invariant span one row, one table, or multiple rows/tables?**
3. Can it be enforced via **PRIMARY KEY, UNIQUE, FOREIGN KEY, CHECK**?
4. Can **conditional `UPDATE`** replace read–calculate–write in the application?
5. Do you need to read a consistent snapshot across multiple statements?
6. Is there a **write skew** risk where multiple transactions read the same condition and modify different rows?
7. Should you use `READ COMMITTED`, `REPEATABLE READ`, or `SERIALIZABLE`? Are the rationale and DBMS behavior verified?
8. Do you need `SELECT ... FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`, or version checks?
9. Is lock ordering consistent across all execution paths?
10. How does the application handle `40001`, `40P01`, `UNIQUE` violations, and other errors?
11. Do retries re-run the whole transaction, stay bounded, and remain safe for side effects?
12. Have you tested with **two concurrent sessions**, not just sequentially?
13. Do you monitor long transactions, lock waits, deadlocks, serialization failures, and retry rates?

A design is only verified when you can explain **what happens if two users execute it simultaneously**, and the outcome still obeys business rules.

## 16. Self-Check Exercises

### Question 1. Dirty Read

T1 updates a balance without committing. T2 reads the new balance. Then T1 rolls back. What phenomenon did T2 encounter?

**Answer:** Dirty read. In PostgreSQL, this phenomenon is disallowed even when requesting `READ UNCOMMITTED`.

### Question 2. Non-Repeatable Read

T1 reads `status = 'PENDING'`. T2 changes it to `PAID` and commits. T1 reads the same row again and sees `PAID` under `READ COMMITTED`. What phenomenon is this?

**Answer:** Non-repeatable read; the same row was read in two statements and returned different values.

### Question 3. Phantom Read

T1 counts `PENDING` orders. T2 inserts a new `PENDING` order and commits. T1 re-runs the query and the row count increases. What is this?

**Answer:** Phantom read; the set of rows matching the query predicate changed.

### Question 4. Lost Update

Stock is 10. T1 and T2 both read 10; T1 sells 2, T2 sells 3; both write back values computed from 10. The final result can be 7 instead of 5. Name one way to prevent this.

**Answer:** Use `UPDATE inventory SET stock = stock - quantity WHERE stock >= quantity` and check the updated row count; or use suitable row locks or version checks.

### Question 5. Read Skew

Two accounts total 1000. One transaction transfers 100 between them. Another transaction reads account A before and B after the transfer, observing a sum of 1100. Why?

**Answer:** The two statements can use different snapshots under `READ COMMITTED`; PostgreSQL's stable snapshot in `REPEATABLE READ` avoids this read skew.

### Question 6. Write Skew

Two doctors are on call. T1 reads both on call and turns off A; T2 also reads both on call and turns off B. Why can both transactions commit under PostgreSQL `REPEATABLE READ`?

**Answer:** They modify different rows based on the same snapshot showing two on call; snapshot isolation does not prevent all serialization anomalies. `SERIALIZABLE` can abort one transaction.

### Question 7. How Isolation Differs From Constraints

Two transactions both check that order code `SO-001` does not exist and both insert it. Should you raise isolation or add `UNIQUE`?

**Answer:** Add `UNIQUE(order_number)` so the DBMS enforces uniqueness even under concurrent transactions; isolation and error handling remain necessary for the rest of the operations.

### Question 8. PostgreSQL READ UNCOMMITTED

If you run `SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED` on PostgreSQL, can you read uncommitted changes?

**Answer:** No. PostgreSQL handles this level equivalently to `READ COMMITTED`.

### Question 9. Retries

A `SERIALIZABLE` transaction receives SQLSTATE `40001`. Should the application retry the last statement or the whole transaction?

**Answer:** Roll back and re-run **the entire transaction**, because earlier decisions relied on the snapshot and execution schedule that were rejected.

### Question 10. Deadlock

T1 locks A then waits for B; T2 locks B then waits for A. What is this situation called? State two ways to reduce its risk.

**Answer:** Deadlock. You can lock in the same order across all transactions and keep transactions short; additionally, perform bounded retries when the DBMS aborts a transaction.

### Question 11. SKIP LOCKED

Why is `FOR UPDATE SKIP LOCKED` suitable for workers claiming jobs but unsuitable for a report listing all `READY` jobs?

**Answer:** The query skips currently locked rows, so it may not return the complete `READY` set. For a job queue, skipping jobs currently handled by another worker is intentional; for a report, that means missing data.

### Question 12. Choosing an Isolation Level

An operation must preserve the rule "at least one doctor remains on call," while transactions may update different rows. Propose an approach and explain why.

**Suggested Answer:** Use `SERIALIZABLE` with full-transaction retries, or design a locked representative parent row / atomically updated counter or suitable constraint mechanism. Using `REPEATABLE READ` with individual row locks alone can still suffer from write skew.

## 17. Key Takeaways

1. **Isolation** controls how concurrent transactions see and affect one another; it does not mean every transaction must run serially.
2. Distinguish **dirty read, non-repeatable read, phantom read, lost update, read skew, and write skew** because they have different causes and remedies.
3. The four common levels are `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`; exact behavior depends on the DBMS. PostgreSQL's `READ UNCOMMITTED` behaves like `READ COMMITTED`, and `REPEATABLE READ` can still exhibit serialization anomalies.
4. **MVCC** uses snapshots and multiple versions to support concurrent reads and writes; it does not replace locks, constraints, or transaction design.
5. Use **atomic `UPDATE`s, `WHERE` conditions, primary/unique keys, and row locks** when they directly enforce business rules; do not raise isolation to compensate for a missing constraint.
6. `SERIALIZABLE` guarantees serial equivalence for committed transactions, though it can abort transactions. Applications must safely roll back and retry **the entire** transaction.
7. **Deadlocks** can still occur; reduce risk through consistent lock ordering, short transactions, monitoring, and bounded retries.
8. Concurrency testing requires **multiple interleaved sessions** and representative data. An SQL statement running correctly alone does not prove the business flow is safe under concurrent users.
