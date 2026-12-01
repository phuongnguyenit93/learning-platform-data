# SELECT FOR UPDATE and Row Locking Across Dialects

Two employees open the order-processing screen at the same time. Both see **5 units** of a product remaining and each intends to reserve **4 units** for a different order. If the application reads inventory using a normal `SELECT`, calculates in code, and writes afterward, both can act on stale data. The outcome can be **overselling**, **overwriting each other's update**, or executing an operation that should have waited for the other user to finish.

In many relational DBMSs, one coordination technique is **reading and simultaneously requesting a lock on the rows to be modified**. PostgreSQL and several SQL dialects support the syntax:

~~~sql
SELECT ...
FROM ...
WHERE ...
FOR UPDATE;
~~~

The important point is not "turning SELECT into UPDATE." `SELECT FOR UPDATE` still **reads data**; it places a **lock on the selected rows** so other transactions cannot freely modify or acquire conflicting locks on those same rows until the current transaction ends.

This **Database SQL → SQL Transactions** lesson covers in detail:

- What row locking is and how it differs from an ordinary `SELECT`.
- **How long** locks are held and why `BEGIN`, `COMMIT`, and `ROLLBACK` are required.
- Whether two sessions contending on the same row **wait**, **fail immediately** with `NOWAIT`, or **skip locked rows** with `SKIP LOCKED`.
- How PostgreSQL's lock modes `FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR SHARE`, and `FOR KEY SHARE` differ.
- What alternatives to choose on **MySQL, Oracle, SQL Server, and SQLite**, where syntax or locking mechanisms differ from PostgreSQL.

Primary hands-on examples use **PostgreSQL**. To observe contention, you need **two independent connections/SQL Editors** pointing to **the same database**. Each example states clearly when to keep a transaction open and how to end it so locks are not left dangling.

## 1. Why Is an Ordinary SELECT Not Enough?

Suppose a product has `stock_qty = 5`:

~~~text
  Time            Transaction A                Transaction B
  ----------      ------------------------     ------------------------
  t1              SELECT stock_qty -> 5
  t2                                           SELECT stock_qty -> 5
  t3              computes 5 - 4 = 1
  t4                                           computes 5 - 4 = 1
  t5              UPDATE stock_qty = 1
  t6                                           UPDATE stock_qty = 1
  t7              COMMIT                       COMMIT
~~~

If both orders are accepted, the system promised to sell **8 units** when only **5 units** existed initially. The database even ends up showing stock 1 because the later write **overwrote** the earlier write. This involves **read–modify–write on stale state** (*lost update / stale read–modify–write*, depending on implementation).

What must be protected is a **multi-step decision**:

1. Read current inventory.
2. Check if enough stock remains.
3. Create the reservation/order record if appropriate.
4. Deduct inventory and finish the transaction.

When those steps must reflect **the same protected state**, row locking inside a transaction can be used.

### 1.1. Differences Between SELECT and SELECT FOR UPDATE

| Read Form | Primary Goal | Effect on Other Transactions in PostgreSQL |
| --- | --- | --- |
| `SELECT ...` | Read data per transaction snapshot rules | Normally **acquires no row locks blocking UPDATE**, thanks to MVCC |
| `SELECT ... FOR UPDATE` | Read **and lock selected rows** with a strong lock | `UPDATE`/`DELETE` and conflicting row lock requests on those rows must wait or handle per policy |
| `UPDATE ... WHERE ...` | Modify rows | `UPDATE` itself acquires appropriate locks on updated rows |

**Not every `SELECT` should add `FOR UPDATE`.** This clause is meant for cases where you are **about to make a data-modifying decision** and need to coordinate multiple statements in one transaction. Overly broad or long-held locks increase lock waits, reduce concurrency, and raise deadlock risk.

## 2. Preparing PostgreSQL Practice Data

Run initialization only in a **test database** where you have write permissions and `lab_lock304_*` tables do not yet exist. Never use production customer or account data to practice locking.

### 2.1. Inventory Table

~~~sql
CREATE TABLE lab_lock304_inventory (
    item_id INTEGER PRIMARY KEY,
    sku VARCHAR(20) NOT NULL UNIQUE,
    product_name VARCHAR(80) NOT NULL,
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0),
    reserved_qty INTEGER NOT NULL DEFAULT 0 CHECK (reserved_qty >= 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO lab_lock304_inventory
    (item_id, sku, product_name, stock_qty, reserved_qty, unit_price)
VALUES
    (101, 'PEN',   'Ballpoint pen', 12, 0, 12000.00),
    (102, 'NOTE',  'Notebook',       7, 0, 35000.00),
    (103, 'MOUSE', 'Wired mouse',    5, 0, 180000.00),
    (104, 'USB',   'USB 32 GB',      0, 0, 90000.00),
    (105, 'BAG',   'Backpack',       3, 0, 260000.00);
~~~

Check initial state:

~~~sql
SELECT item_id, sku, stock_qty, reserved_qty, unit_price
FROM lab_lock304_inventory
ORDER BY item_id;
~~~

| item_id | sku | stock_qty | reserved_qty | unit_price |
| ---: | --- | ---: | ---: | ---: |
| 101 | PEN | 12 | 0 | 12000.00 |
| 102 | NOTE | 7 | 0 | 35000.00 |
| 103 | MOUSE | 5 | 0 | 180000.00 |
| 104 | USB | 0 | 0 | 90000.00 |
| 105 | BAG | 3 | 0 | 260000.00 |

`item_id` is the primary key and non-NULL. We will use `WHERE item_id = 101` to know **precisely which row** is locked in the first examples.

### 2.2. Jobs Table for Testing SKIP LOCKED

~~~sql
CREATE TABLE lab_lock304_jobs (
    job_id INTEGER PRIMARY KEY,
    job_type VARCHAR(30) NOT NULL,
    job_status VARCHAR(12) NOT NULL
        CHECK (job_status IN ('PENDING', 'RUNNING', 'DONE')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    claimed_at TIMESTAMPTZ
);

INSERT INTO lab_lock304_jobs
    (job_id, job_type, job_status)
VALUES
    (1, 'SEND_EMAIL',    'PENDING'),
    (2, 'BUILD_REPORT',  'PENDING'),
    (3, 'SYNC_STOCK',    'PENDING'),
    (4, 'CLEANUP',       'DONE'),
    (5, 'EXPORT_FILE',   'PENDING');
~~~

This table models a **work queue**, where multiple workers pull unprocessed jobs while avoiding claiming the same job.

## 3. Row Locks Live Within a Transaction

In PostgreSQL, the simplest example:

~~~sql
BEGIN;

SELECT item_id, sku, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;

-- From here until the transaction ends,
-- this transaction holds the lock on row 101.

ROLLBACK;
~~~

`BEGIN` starts the transaction. `FOR UPDATE` acquires a lock on row `101`; conflicting locks are not granted to other transactions until this transaction finishes. `ROLLBACK` ends the transaction, undoes any changes made in it (if any), and releases locks held by the transaction.

The example only runs `SELECT`, modifying no column values. Nevertheless, **locking is still an effect of the transaction**. Certain PostgreSQL operations write row-locking metadata even without modifying business values.

### 3.1. When Is a Lock Released?

| Scenario | What Happens to Transaction Row Locks |
| --- | --- |
| Transaction stays open after `SELECT FOR UPDATE` | Lock remains held |
| Successful `COMMIT` | Transaction ends; lock is released |
| `ROLLBACK` | Transaction ends; lock is released |
| Connection drops and server aborts transaction | Lock is released when transaction aborts |
| Running `SELECT FOR UPDATE` in single-statement autocommit | Lock lives only until **that statement finishes**, failing to protect later app steps |

Hence, when an application follows **read → decide → update**, all steps must share **one transaction**. You cannot run `SELECT FOR UPDATE`, let the SQL tool autocommit, and run `UPDATE` seconds later assuming the row is still locked.

### 3.2. FOR UPDATE Does Not Update Rows Automatically

~~~sql
SELECT stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;
~~~

After this query, `stock_qty` remains 12 unless someone explicitly modifies it. `FOR UPDATE` does not mean "auto-deduct stock," "auto-update price," "auto-commit," or "lock the entire table permanently."

A separate `UPDATE` statement and proper transaction handling are still required to actually modify data.

## 4. Two-Session Lab: One Session Holds the Lock, the Other Waits

To verify, open **two SQL windows or two independent connections** to the same test database:

- **Session A:** holds the lock on `item_id = 101`.
- **Session B:** attempts to lock the same row.

Never interleave both sessions' commands in **one single connection**: a transaction does not conflict with its own held locks the way two independent transactions contend.

### 4.1. Session A: Acquire Lock and Keep Transaction Open

In **Session A**:

~~~sql
BEGIN;

SELECT item_id, sku, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;

-- Keep transaction open to observe Session B.
-- DO NOT COMMIT OR ROLLBACK YET.
~~~

Session A now holds the `FOR UPDATE` lock on row `101`.

### 4.2. Session B: Request the Same Lock

In **Session B**, running:

~~~sql
BEGIN;

SELECT item_id, sku, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;
~~~

causes the query to **wait** because row 101 is held by Session A with a conflicting lock. Normally, only when Session A executes:

~~~sql
ROLLBACK;
~~~

can Session B acquire the lock and return results, assuming no errors or other conditions intervene.

Once Session B receives the lock and finishes viewing results, remember to close its transaction:

~~~sql
ROLLBACK;
~~~

While Session B's `SELECT FOR UPDATE` is **waiting**, you cannot run another SQL statement on **that same Connection B** until the query completes or is canceled. To release the lock, act on **Connection A**.

### 4.3. Timeline

~~~text
Time          Session A                        Session B
----------    ------------------------------   ------------------------------
t1            BEGIN
t2            SELECT ... id=101 FOR UPDATE
              -> acquires lock on row 101
t3                                             BEGIN
t4                                             SELECT ... id=101 FOR UPDATE
                                               -> WAITS for lock
t5            ROLLBACK
              -> releases lock
t6                                             SELECT resumes, acquires lock
t7                                             ROLLBACK, releases lock
~~~

The key takeaway is that **lock lifetime matches transaction lifetime**, not how long a user stares at a UI screen. If an SQL Editor holds a transaction open while the user walks away, other connections can block indefinitely.

## 5. Is an Ordinary SELECT Blocked by FOR UPDATE?

In PostgreSQL using MVCC (*multi-version concurrency control*), an **ordinary `SELECT`** normally **does not wait on a `FOR UPDATE` row lock** simply to read snapshot-consistent data.

Test again:

**Session A:**

~~~sql
BEGIN;

SELECT item_id, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;

-- Hold lock.
~~~

**Session B:**

~~~sql
SELECT item_id, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101;
~~~

Session B reads row 101 from its query snapshot without **requesting a `FOR UPDATE` lock**. Even if A performs an uncommitted `UPDATE`, B reads the **previously committed version**, never A's uncommitted value.

**Never infer that reading successfully means permission to modify immediately.** An `UPDATE` or `SELECT ... FOR UPDATE` from B on that same row still waits for A.

### 5.1. Example Where A Modifies Without Committing

**Session A**:

~~~sql
BEGIN;

SELECT stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;

UPDATE lab_lock304_inventory
SET stock_qty = 10
WHERE item_id = 101;

-- UNCOMMITTED.
~~~

**Session B**, running an ordinary `SELECT` under `READ COMMITTED`:

~~~sql
SELECT stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101;
~~~

Assuming initial value 12 and no other changes, B still sees **12**, not uncommitted **10**. If B needs to modify that row, B must coordinate with transaction A.

End **A** with `ROLLBACK` to restore 12 and release the lock. This illustrates **PostgreSQL/MVCC** behavior, not a promise that all DBMSs allow ordinary `SELECT`s without blocking across all lock and isolation modes.

## 6. NOWAIT: Do Not Wait on Locked Rows

Sometimes an operation needs an immediate response—for example, a "Claim now" button in a UI: if another user holds the item, report "currently being processed" rather than making the request stall.

PostgreSQL supports:

~~~sql
SELECT item_id, sku, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE NOWAIT;
~~~

`NOWAIT` means **do not wait to acquire conflicting row locks**. If another transaction holds an incompatible lock, PostgreSQL immediately throws a lock error instead of waiting until the lock is released.

### 6.1. Two-Session Test with NOWAIT

**Session A:**

~~~sql
BEGIN;

SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;

-- Keep transaction open.
~~~

**Session B:**

~~~sql
BEGIN;

SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE NOWAIT;

-- Expected error because A holds the lock on row 101.
~~~

In PostgreSQL, after this error, B's transaction enters an **aborted** state: subsequent SQL statements will not execute normally until rollback. End **Session B**:

~~~sql
ROLLBACK;
~~~

Then end **Session A**:

~~~sql
ROLLBACK;
~~~

**NOWAIT is not SKIP.** With NOWAIT, hitting a locked row **raises an error** for the application to handle; it does not automatically move on to another row.

### 6.2. NOWAIT and Table-Level Locks

In PostgreSQL, `NOWAIT`/`SKIP LOCKED` in a locking clause applies directly to **row locks**. A `SELECT FOR UPDATE` still acquires relevant **table-level locks**. If table-level contention exists (e.g., DDL holding a strong lock), the query can still block on the table lock.

Therefore, "`NOWAIT` always finishes instantaneously under all conditions" is too strong. When bounding overall wait time, consider transaction-level `lock_timeout` alongside application timeouts.

## 7. `lock_timeout`: Bounding Lock Wait Time in PostgreSQL

Unlike `NOWAIT` (no waiting on row locks), PostgreSQL provides `lock_timeout` to abort a statement if it **waits longer than a configured limit to acquire a lock**.

Test on **Session B** while **Session A** holds the lock on row 101:

~~~sql
BEGIN;

SET LOCAL lock_timeout = '1500ms';

SELECT item_id, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;

-- If lock wait exceeds 1.5 seconds, PostgreSQL throws a timeout error.
-- After the error, ROLLBACK the transaction.
~~~

After receiving the error, run:

~~~sql
ROLLBACK;
~~~

`SET LOCAL` applies only to the current transaction. On transaction A, remember to `ROLLBACK` or `COMMIT` to release the lock.

| Mechanism | On Conflicting Row Lock | Typical App Handling |
| --- | --- | --- |
| `FOR UPDATE` | **Waits** until lock is acquired or error/timeout occurs | Proceed once lock is acquired |
| `FOR UPDATE NOWAIT` | **Errors immediately** on row contention | Report busy, retry later, or pick another item |
| `FOR UPDATE SKIP LOCKED` | **Excludes rows with conflicting locks** | Process other available rows |
| `FOR UPDATE` + `lock_timeout` | Waits up to a **time limit** | Catch timeout error, controlled rollback/retry |

`lock_timeout` is a PostgreSQL setting, not universal syntax across all DBMSs.

## 8. SKIP LOCKED: Skip Rows Currently Locked

This fits workloads with **multiple interchangeable rows**, such as a job queue:

> "Pick an unprocessed job not currently claimed by another worker. If the first job is locked, try the next one."

PostgreSQL syntax:

~~~sql
SELECT job_id, job_type
FROM lab_lock304_jobs
WHERE job_status = 'PENDING'
ORDER BY job_id
FOR UPDATE SKIP LOCKED;
~~~

Rows currently locked with conflicting locks by another transaction **do not appear in the result set**, even if they still match `job_status = 'PENDING'` in committed data.

### 8.1. Two-Session Test with Job 1

**Session A:**

~~~sql
BEGIN;

SELECT job_id, job_status
FROM lab_lock304_jobs
WHERE job_id = 1
FOR UPDATE;

-- Hold lock on job 1; do not end transaction.
~~~

**Session B:**

~~~sql
BEGIN;

SELECT job_id, job_type
FROM lab_lock304_jobs
WHERE job_status = 'PENDING'
ORDER BY job_id
LIMIT 2
FOR UPDATE SKIP LOCKED;

ROLLBACK;
~~~

From the initial dataset, if A locked job 1 and nobody else holds locks, B gets **job 2 and job 3**. Job 1 is skipped; job 4 is already DONE so it fails `WHERE`; job 5 remains available if more are requested.

End **Session A**:

~~~sql
ROLLBACK;
~~~

Comparison:

- `NOWAIT` **throws an error** upon encountering a locked row.
- `SKIP LOCKED` **skips that row** and continues with other rows.
- Neither option automatically marks a job `RUNNING`; they solely coordinate **row lock acquisition**.

### 8.2. Why Is SKIP LOCKED Unsuitable for All Reports?

PostgreSQL notes that `SKIP LOCKED` returns an **inconsistent view of the full dataset** because locked rows are omitted. While intentional for queues, it is **unsuitable** for exact revenue totals or full inventory counts.

For example:

~~~sql
SELECT SUM(stock_qty)
FROM lab_lock304_inventory
FOR UPDATE SKIP LOCKED;
~~~

is **invalid** in PostgreSQL because `FOR UPDATE` cannot be combined directly with aggregate queries like that. Even if restructured to lock/select rows first and sum afterward, skipping locked rows means the sum **no longer represents total inventory**. Never use `SKIP LOCKED` for reports requiring complete data.

### 8.3. SKIP LOCKED Does Not Guarantee Fairness

If job 1 stays locked or repeatedly fails, workers continuously skip it and handle newer jobs. `ORDER BY job_id` expresses **priority among lockable candidates**, not strict global ordering or freedom from starvation.

Production queues also require claim statuses, lease durations, retries, dead-worker recovery, dead-letter monitoring, and duplicate-execution guards. `SKIP LOCKED` is one building block of that design, not the whole queue system.

## 9. Claiming a Job Atomically with CTE + UPDATE

Merely running `SELECT FOR UPDATE SKIP LOCKED`, **returning the row to the app, committing, and then updating later** defeats the lock: upon commit, the lock releases and another worker can pick the same job before status changes.

A common PostgreSQL idiom **selects a locked job and updates its status in one statement inside one transaction**:

~~~sql
BEGIN;

WITH picked AS (
    SELECT job_id
    FROM lab_lock304_jobs
    WHERE job_status = 'PENDING'
    ORDER BY job_id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE lab_lock304_jobs AS j
SET
    job_status = 'RUNNING',
    attempts = j.attempts + 1,
    claimed_at = CURRENT_TIMESTAMP
FROM picked AS p
WHERE j.job_id = p.job_id
RETURNING
    j.job_id,
    j.job_type,
    j.job_status,
    j.attempts,
    j.claimed_at;

ROLLBACK;
~~~

With baseline data and no competing workers, `RETURNING` returns **job 1**, status RUNNING, and `attempts = 1` inside the transaction. `ROLLBACK` restores the table for the next exercise.

### 9.1. Step-by-Step Explanation

1. CTE `picked` considers only `PENDING` jobs.
2. `ORDER BY job_id LIMIT 1` selects the highest-priority candidate.
3. `FOR UPDATE SKIP LOCKED` locks an available candidate while skipping locked rows.
4. `UPDATE ... FROM picked` modifies **the exact locked job**.
5. `RETURNING` yields the claimed job details for application processing.
6. `COMMIT` (in production) persists `RUNNING` status; `ROLLBACK` (in this lab) cancels the edit.

This is **one atomic statement** claiming and marking the job inside the transaction, rather than two disconnected steps.

### 9.2. Do Not Hold Transactions Open Across Long External Work

Suppose sending an email takes seconds or a job runs for minutes. Holding a transaction and row locks open throughout external processing causes prolonged lock contention.

A typical queue design is:

1. In a short transaction: **claim the job** and record `RUNNING` plus claim metadata.
2. Commit.
3. Perform the external work.
4. In another transaction: mark `DONE`, or record failure/retry.

To avoid double-processing if a worker crashes after commit before completion, use **leases/heartbeats/acknowledgements, job IDs, and idempotency**. You cannot rely on `FOR UPDATE` remaining held after commit, since commit releases locks.

## 10. SELECT FOR UPDATE in a Safe Order-Placement Flow

Returning to inventory. When checking stock, creating an order, and updating multiple tables in one decision, a transaction flow can look like:

~~~sql
BEGIN;

-- 1. Read and lock the exact product needed.
SELECT item_id, sku, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 103
FOR UPDATE;

-- 2. Application checks whether available quantity suffices.
-- For example, reserving 3 units when initial stock_qty is 5.

-- 3. Conditional update right at the database.
UPDATE lab_lock304_inventory
SET
    stock_qty = stock_qty - 3,
    reserved_qty = reserved_qty + 3,
    updated_at = CURRENT_TIMESTAMP
WHERE item_id = 103
  AND stock_qty >= 3
RETURNING
    item_id, stock_qty, reserved_qty;

-- In a real transaction, also insert reservation / order rows.
-- Verify success and business relations before COMMIT.

ROLLBACK;
~~~

On baseline data, row 103 temporarily moves from **5 to 2**, and `reserved_qty` from **0 to 3**. After `ROLLBACK`, both revert to 5 and 0.

### 10.1. Why Still Keep `stock_qty >= 3` in the UPDATE?

`SELECT FOR UPDATE` protects state once locked, yet `WHERE stock_qty >= 3` inside the `UPDATE` acts as an extra **database-level guardrail**:

- Refuses deduction if stock is insufficient.
- Reduces risk if application checks contain a bug or change later.
- Produces a clear signal when `UPDATE` affects 0 rows.

If `UPDATE ... RETURNING` **returns no rows** due to insufficient stock, the application must treat the reservation as **failed** and roll back related steps.

### 10.2. Does Every Stock Deduction Require SELECT FOR UPDATE First?

**No.** If the operation is purely "deduct N units if enough remain," a single conditional `UPDATE` can suffice and avoid an extra read round trip:

~~~sql
BEGIN;

UPDATE lab_lock304_inventory
SET stock_qty = stock_qty - 3
WHERE item_id = 103
  AND stock_qty >= 3
RETURNING item_id, stock_qty;

ROLLBACK;
~~~

`UPDATE` acquires appropriate locks on the modified row itself. Under PostgreSQL `READ COMMITTED`, when encountering a concurrent update on that row, the statement waits and **re-evaluates the `WHERE` clause against the updated committed row version** before applying the change, preventing stale-check deductions in this pattern.

`SELECT FOR UPDATE` shines when a decision spans **multiple steps or multiple tables**, or when the application must inspect attributes and run protected business logic within one transaction. Do not add it mechanically to every `SELECT`.

### 10.3. When the Row Does Not Exist

If you run:

~~~sql
SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 999
FOR UPDATE;
~~~

the query returns 0 rows, so there is no **existing row 999** to lock. `FOR UPDATE` in PostgreSQL **does not "reserve" a nonexistent key ID** to stop someone else from INSERTing that ID afterward.

If the rule is "only one session may create a new record with this key," rely on `PRIMARY KEY`/`UNIQUE` constraints paired with atomic insertion like `INSERT ... ON CONFLICT` or an appropriate transaction strategy—never just `SELECT FOR UPDATE` on an empty set.

Gap/next-key locking in MySQL InnoDB can behave differently under certain isolation levels and predicates; never treat PostgreSQL's handling of nonexistent rows as a universal rule across all dialects.

## 11. Four Row-Locking Modes in PostgreSQL

PostgreSQL provides four *row-level locking clauses*:

~~~sql
FOR UPDATE
FOR NO KEY UPDATE
FOR SHARE
FOR KEY SHARE
~~~

They differ in **conflict compatibility** with other transactions' operations:

| Lock Mode | Core Idea |
| --- | --- |
| `FOR UPDATE` | Strong lock; blocks conflicting row locks, including shared locks |
| `FOR NO KEY UPDATE` | Locks to modify a row without altering key columns referenced by FKs; weaker than `FOR UPDATE` |
| `FOR SHARE` | Shared read lock: multiple transactions can hold it together, while blocking conflicting row updates |
| `FOR KEY SHARE` | Lighter shared lock protecting rows against conflicting key changes/deletes; allows non-key updates |

A concise conflict matrix between **two row-lock requests** on the same row in PostgreSQL:

| Held Lock \ Requested Lock | FOR KEY SHARE | FOR SHARE | FOR NO KEY UPDATE | FOR UPDATE |
| --- | :---: | :---: | :---: | :---: |
| **FOR KEY SHARE** | No | No | No | **Yes** |
| **FOR SHARE** | No | No | **Yes** | **Yes** |
| **FOR NO KEY UPDATE** | No | **Yes** | **Yes** | **Yes** |
| **FOR UPDATE** | **Yes** | **Yes** | **Yes** | **Yes** |

"**Yes**" means the two modes **conflict**: if one transaction holds the lock, another requesting the conflicting lock must wait or fail. "No" means these row-lock modes are **row-lock compatible**, though other conditions like table locks, constraints, or transaction rules can still apply.

### 11.1. FOR NO KEY UPDATE

Example:

~~~sql
BEGIN;

SELECT item_id, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101
FOR NO KEY UPDATE;

ROLLBACK;
~~~

In PostgreSQL, an `UPDATE` that does not alter key columns protected for foreign-key references normally acquires a row lock equivalent to **FOR NO KEY UPDATE**; updates affecting relevant key columns require the stronger **FOR UPDATE**.

Do not interpret `FOR NO KEY UPDATE` as "forbids updating any key anywhere in the database"; the name refers specifically to PostgreSQL's foreign-key-referenced key columns.

### 11.2. FOR SHARE

~~~sql
BEGIN;

SELECT item_id, unit_price
FROM lab_lock304_inventory
WHERE item_id = 101
FOR SHARE;

ROLLBACK;
~~~

Two sessions holding `FOR SHARE` on the same row are compatible, whereas a session attempting `UPDATE`/`DELETE` on that row waits until shared locks release.

Do not use `FOR SHARE` to protect a **read-then-modify** flow without considering lock upgrades: multiple transactions holding shared locks and then requesting write locks on the same row can cause a **deadlock**.

### 11.3. FOR KEY SHARE

~~~sql
BEGIN;

SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 101
FOR KEY SHARE;

ROLLBACK;
~~~

This mode suits cases needing to protect a row's **existence / referenced key** without blocking non-key updates. PostgreSQL also uses this mechanism internally when checking foreign keys.

### 11.4. Stronger Is Not Always Better

Using `FOR UPDATE` everywhere forces unrelated transactions to wait unnecessarily. Pick the lock mode matching the **business invariant**, expected mutations, and concurrent access patterns.

For learners, `FOR UPDATE` is the intuitive example for "read before modifying," yet in large systems choose exact lock modes and rely on constraints/transactions rather than blindly maximizing lock strength.

## 12. `FOR UPDATE OF`: Locking Only Specified Tables in a JOIN

Real queries often use `JOIN`. Suppose we display products alongside restock plans. Without qualification, `SELECT ... FOR UPDATE` on a join requests locks on rows from **all lockable tables in the query**.

Suppose a plan table exists (this table is **not created** in the sample setup):

~~~sql
-- Illustrative JOIN structure; requires lab_lock304_plan to exist first.
SELECT
    i.item_id,
    i.stock_qty,
    p.target_qty
FROM lab_lock304_inventory AS i
JOIN lab_lock304_plan AS p
    ON p.item_id = i.item_id
WHERE i.item_id = 101
FOR UPDATE OF i;
~~~

`FOR UPDATE OF i` in PostgreSQL means **lock only rows from table alias `i`** (inventory) in the result, without forcing `FOR UPDATE` locks on plan table `p`.

To lock both tables when appropriate:

~~~sql
-- Illustrative when both tables exist and are lockable.
SELECT i.item_id, p.target_qty
FROM lab_lock304_inventory AS i
JOIN lab_lock304_plan AS p
    ON p.item_id = i.item_id
WHERE i.item_id = 101
FOR UPDATE OF i, p;
~~~

**Note**: locking inside a JOIN has restrictions when a locked table lies on the **nullable side** of an outer join; PostgreSQL rejects `FOR UPDATE` applied directly to the nullable side. Never assume you can lock "a nonexistent row" by adding `FOR UPDATE` to a `LEFT JOIN`.

### 12.1. Runnable JOIN Example Using the Sample Table

We can self-join inventory to demonstrate `OF` syntax with two aliases:

~~~sql
BEGIN;

SELECT
    i.item_id,
    i.sku,
    peer.item_id AS peer_id,
    peer.sku AS peer_sku
FROM lab_lock304_inventory AS i
JOIN lab_lock304_inventory AS peer
    ON peer.item_id = 102
WHERE i.item_id = 101
FOR UPDATE OF i;

ROLLBACK;
~~~

`FOR UPDATE OF i` targets the row under alias `i` (ID 101). Never assume rows from alias `peer` (here ID 102) are also locked by `FOR UPDATE` simply because the physical table is the same; the `OF` list explicitly specifies which table aliases to lock.

In production code, use `OF` with the `FROM` aliases whenever you need precise control over which tables are locked.

## 13. How WHERE, ORDER BY, and LIMIT Affect Locked Rows

### 13.1. Targeting Specific Rows with WHERE

~~~sql
BEGIN;

SELECT item_id, stock_qty
FROM lab_lock304_inventory
WHERE item_id IN (101, 102)
ORDER BY item_id
FOR UPDATE;

ROLLBACK;
~~~

This query requests locks on matching rows `101` and `102`. Row locks **do not** automatically spread to products 103–105 merely for sharing a table.

Still, `SELECT FOR UPDATE` also acquires relevant **table-level locks**, and access/locking plans depend on implementation details. "Locks only two rows" describes the **row-level locks requested by the query**, not the absence of all table-level locks.

### 13.2. LIMIT Does Not Mean Locking All Rows Matching WHERE

~~~sql
BEGIN;

SELECT job_id
FROM lab_lock304_jobs
WHERE job_status = 'PENDING'
ORDER BY job_id
LIMIT 2
FOR UPDATE SKIP LOCKED;

ROLLBACK;
~~~

In a direct query like this in PostgreSQL, `LIMIT 2` selects and locks **at most two output rows** under `SKIP LOCKED`. Complex queries with subqueries, joins, or misplaced locking clauses can alter actual lock scope, so never generalize blindly to arbitrary SQL structures.

### 13.3. ORDER BY Does Not Promise Fairness or Immunity to Concurrency Reordering

`ORDER BY job_id` expresses preference in the query. Under lock contention:

- `SKIP LOCKED` skips the lowest-ID job if already locked.
- Under PostgreSQL `READ COMMITTED`, if a locking query with `ORDER BY` waits while the sort column changes concurrently, returned order can reflect stale pre-wait sort order in certain cases.

Therefore, **requested output order** and **strict global fairness under concurrency** are different things.

### 13.4. FOR UPDATE Cannot Be Used Directly on Every SELECT Form

PostgreSQL forbids row-locking clauses on queries whose output rows do not map cleanly back to base-table rows, such as aggregate queries, `GROUP BY`, `DISTINCT`, or incompatible set operations.

Invalid example:

~~~sql
-- DO NOT RUN: SUM returns an aggregated row, not source rows to lock.
SELECT SUM(stock_qty)
FROM lab_lock304_inventory
FOR UPDATE;
~~~

When you need to lock source rows and then compute a controlled sum, separate **the locking step and calculation step** appropriately inside the transaction rather than slapping `FOR UPDATE` onto any `SELECT`.

## 14. Isolation Levels: Row Locks and Snapshots Are Related Mechanisms

Row locks coordinate **who can modify or hold conflicting locks on rows**. Isolation levels coordinate **which data is visible and which concurrency anomalies are permitted**.

### 14.1. PostgreSQL READ COMMITTED

Under the common default `READ COMMITTED`:

- Ordinary `SELECT`s see committed data as of statement start.
- `SELECT FOR UPDATE` waits if another transaction is currently updating the same row.
- After waiting for a concurrent update to commit, PostgreSQL fetches the updated row version and **re-evaluates the `WHERE` condition** before returning/locking it.

For example, if B wants to lock a row with `stock_qty > 0`, while A decrements stock from 1 to 0 and commits, B will no longer see that row match after waiting.

### 14.2. REPEATABLE READ and SERIALIZABLE

At stronger isolation levels, concurrent updates touching rows a transaction read or tries to lock can raise **serialization errors** instead of silently waiting and re-fetching newer versions like `READ COMMITTED`. Applications must be ready to **roll back and retry the entire transaction** on retryable errors.

Never assume raising the isolation level simply makes `SELECT FOR UPDATE` behave identically to `READ COMMITTED`, just "safer."

### 14.3. SELECT FOR UPDATE Does Not Lock Logical Preconditions on Missing Rows

If the rule is "at most one ACTIVE order per customer" and none exists yet, `SELECT ... FOR UPDATE` on an empty result **creates no row to lock**. Beyond row locks, you may need:

- A `UNIQUE` constraint or partial unique index where suitable.
- An atomic `INSERT` and conflict-handling logic.
- `SERIALIZABLE` isolation or another locking/transaction design, with retries.

**Enforcing business invariants matters more than adding locks to every query.**

## 15. Deadlocks: Two Transactions Waiting on Each Other's Locks

A wait cycle occurs when two transactions need multiple rows and lock them in opposite order:

~~~text
                    Row 101                   Row 102
Transaction A      HOLDS lock                 wants lock
Transaction B      wants lock                 HOLDS lock

A waits for B to release row 102
B waits for A to release row 101
=> deadlock
~~~

Logical example:

**Session A:**

~~~sql
BEGIN;

SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;

-- After B has locked 102:
SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 102
FOR UPDATE;
~~~

**Session B:**

~~~sql
BEGIN;

SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 102
FOR UPDATE;

-- After A has locked 101:
SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;
~~~

Both sessions stall waiting on each other. PostgreSQL runs **deadlock detection** and aborts one transaction/command to break the cycle. That side must handle the error, roll back, and typically retry the entire operation per policy.

### 15.1. Reducing Deadlock Risk

- **Lock in a consistent order** (e.g., always ascending `item_id`) across all application paths.
- Keep transactions **short**; never wait for user input while holding locks.
- Lock only rows **actually needed**.
- Use atomic conditional `UPDATE`s for simple single-step changes.
- Implement **transaction retries** for deadlock/serialization errors on idempotent/safe-to-retry workflows.

`NOWAIT` avoids waiting in specific cases, yet **never replaces proper lock-ordering design**. `SKIP LOCKED` suits specific queues, not eliminating deadlocks in arbitrary multi-row operations.

## 16. Lock Scope and Operational Cost

Row locks are not "free." When many transactions touch data concurrently:

1. Longer **lock hold times** mean longer waits for competing sessions.
2. More **locked rows** mean wider contention footprints.
3. Unrelated tasks—calling APIs, sending emails, writing files—inside an open transaction prolong lock retention.
4. Lock modes have different **compatibilities**; choosing the strongest lock everywhere hurts concurrency needlessly.
5. Adding locks never replaces `CHECK`, `UNIQUE`, `FOREIGN KEY` constraints, or business validation.

### 16.1. Indexes and Row-Lookup Cost

In the sample table, `item_id` is `PRIMARY KEY`, so an index finds rows quickly:

~~~sql
SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;
~~~

If predicates lack index support and scan many rows, query cost rises. Still, **lacking an index does not mean PostgreSQL row-locks every scanned row**; distinguish rows scanned, rows matching the filter, and rows actually locked.

### 16.2. Inspecting the Plan Without Executing Locks

~~~sql
EXPLAIN
SELECT item_id, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;
~~~

In PostgreSQL, `EXPLAIN` **without `ANALYZE`** shows only the estimated plan (which may include a `LockRows` node). By contrast, `EXPLAIN ANALYZE` **actually executes the SELECT** and acquires real locks. Never run `EXPLAIN ANALYZE SELECT ... FOR UPDATE` on production data thinking it is passive inspection.

### 16.3. Observing Transactions Waiting on Locks

In PostgreSQL, administrative views/functions such as `pg_stat_activity`, `pg_locks`, and `pg_blocking_pids(...)` help diagnose waiting or blocking sessions. Visibility depends on privileges and version.

Read-only diagnostic query—**never terminate sessions arbitrarily**:

~~~sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY pid;
~~~

A blocked query typically shows `wait_event_type = 'Lock'`. Remember that an **idle in transaction** session can still hold locks even while running no active SQL command. Never terminate backends or interfere with other sessions in production just to resolve a lab exercise.

## 17. Differences Across SQL Dialects

**Syntax and lock behavior are not identical across PostgreSQL, MySQL, Oracle, SQL Server, and SQLite.** When porting examples, check docs for the **exact DBMS and version**, especially for `NOWAIT`, `SKIP LOCKED`, isolation levels, range locks, transactions, and lock hints.

### 17.1. PostgreSQL

Primary forms:

~~~sql
SELECT ... FOR UPDATE;
SELECT ... FOR UPDATE NOWAIT;
SELECT ... FOR UPDATE SKIP LOCKED;
SELECT ... FOR NO KEY UPDATE;
SELECT ... FOR SHARE;
SELECT ... FOR KEY SHARE;
SELECT ... FOR UPDATE OF alias_bang;
~~~

PostgreSQL uses MVCC; ordinary `SELECT`s do not acquire `FOR UPDATE` row locks. `FOR UPDATE` row locks stay held until the transaction ends; `NOWAIT`/`SKIP LOCKED` govern contention handling when selecting rows.

### 17.2. MySQL (InnoDB)

MySQL with InnoDB supports **locking reads**:

~~~sql
-- MySQL 8.0+ illustration; assumes inventory table already exists.
START TRANSACTION;

SELECT item_id, stock_qty
FROM inventory
WHERE item_id = 101
FOR UPDATE;

-- Perform updates inside the same transaction if needed.
ROLLBACK;
~~~

In supporting MySQL 8.0 versions, you can use:

~~~sql
SELECT item_id
FROM inventory
WHERE item_id = 101
FOR UPDATE NOWAIT;

SELECT item_id
FROM inventory
WHERE stock_qty > 0
FOR UPDATE SKIP LOCKED;
~~~

However, **do not assume InnoDB locks only the returned rows in every scenario**. Depending on **isolation level, query predicate, indexes, and access path**, InnoDB uses **record locks, gap locks, or next-key locks**, affecting inserts into locked ranges too. This matters especially under `REPEATABLE READ` and range predicates.

Locking reads must run inside an **active transaction**; if a statement autocommits immediately, the lock cannot protect subsequent app steps. `NOWAIT`/`SKIP LOCKED` support also varies by MySQL version and engine—never assume every "MySQL-compatible" engine supports them identically.

### 17.3. Oracle Database

Oracle provides `SELECT ... FOR UPDATE` and options:

~~~sql
-- Oracle SQL illustration; assumes INVENTORY table.
SELECT item_id, stock_qty
FROM inventory
WHERE item_id = 101
FOR UPDATE;
~~~

~~~sql
SELECT item_id
FROM inventory
WHERE item_id = 101
FOR UPDATE NOWAIT;
~~~

~~~sql
SELECT item_id
FROM inventory
WHERE item_id = 101
FOR UPDATE WAIT 5;
~~~

~~~sql
SELECT item_id
FROM inventory
WHERE stock_qty > 0
FOR UPDATE SKIP LOCKED;
~~~

`WAIT 5` requests a bounded lock wait in Oracle syntax, **not PostgreSQL syntax** (PostgreSQL uses `lock_timeout`). Oracle also supports `FOR UPDATE OF ...` in eligible queries; rules on which tables/rows are locked and limits with views/joins must be checked per version.

Never assume "because PostgreSQL `SKIP LOCKED` returned 2 rows, Oracle will always return the same 2 rows," since query plans, access order, and lock handling vary by engine.

### 17.4. SQL Server: Lock Hints Instead of SELECT FOR UPDATE

SQL Server (T-SQL) does not use PostgreSQL's `SELECT ... FOR UPDATE` syntax. Instead it uses **table hints** to control locking, such as `UPDLOCK`, `ROWLOCK`, `READPAST`, and `NOWAIT`:

~~~sql
-- T-SQL illustration; assumes dbo.Inventory exists.
BEGIN TRANSACTION;

SELECT item_id, stock_qty
FROM dbo.Inventory WITH (UPDLOCK, ROWLOCK)
WHERE item_id = 101;

-- Perform UPDATE if appropriate.
ROLLBACK TRANSACTION;
~~~

`UPDLOCK` acquires update locks while reading per SQL Server rules, typically held until transaction end. `ROWLOCK` is a granularity **hint**, **not a guarantee** that the server will never escalate locks or use coarser granularity.

A queue-oriented pattern:

~~~sql
-- T-SQL illustration; verify database isolation level
-- and READ_COMMITTED_SNAPSHOT settings.
BEGIN TRANSACTION;

SELECT TOP (1) job_id
FROM dbo.Jobs WITH (UPDLOCK, READPAST, ROWLOCK)
WHERE job_status = 'PENDING'
ORDER BY job_id;

-- Update the selected job in the same transaction.
ROLLBACK TRANSACTION;
~~~

`READPAST` skips **locked rows** in eligible cases, yet carries **isolation-level restrictions** and is not identical to PostgreSQL `SKIP LOCKED`—for instance, regarding page locks and `READ_COMMITTED_SNAPSHOT`. The `NOWAIT` hint tells SQL Server not to wait on lock conflicts. Never translate `NOWAIT`/`SKIP LOCKED` mechanically into T-SQL hints without checking T-SQL conditions.

### 17.5. SQLite: No Row-Level SELECT FOR UPDATE

SQLite **does not support**:

~~~sql
-- INVALID in SQLite:
SELECT *
FROM inventory
WHERE item_id = 101
FOR UPDATE;
~~~

SQLite uses a different concurrency model: a standard SQLite database permits **only one writer at a time**, with transaction locking governed by journal mode (notably rollback journal vs. WAL).

When you need to reserve write access before read–decide–modify, use `BEGIN IMMEDIATE`:

~~~sql
-- SQLite illustration; inventory table already exists.
BEGIN IMMEDIATE;

SELECT stock_qty
FROM inventory
WHERE item_id = 101;

UPDATE inventory
SET stock_qty = stock_qty - 2
WHERE item_id = 101
  AND stock_qty >= 2;

COMMIT;
~~~

`BEGIN IMMEDIATE` starts a transaction with write intent and fails/blocks if another writer already holds write access; **it is not a row-level lock on row 101 alone**. In WAL mode, readers still proceed concurrently with a writer per snapshot rules. SQLite also has busy timeouts, and apps must handle `SQLITE_BUSY` appropriately.

Never attempt a literal "syntax translation" of `FOR UPDATE` into SQLite; **design transaction flows around SQLite's actual locking model**.

### 17.6. Quick Comparison Table

| DBMS | Lock When Reading to Modify | Do Not Wait | Skip Locked Rows | Watch Out For |
| --- | --- | --- | --- | --- |
| **PostgreSQL** | `FOR UPDATE`, `FOR NO KEY UPDATE` | `NOWAIT` | `SKIP LOCKED` | MVCC, row-lock modes, transactions, accompanying table locks |
| **MySQL InnoDB** | `FOR UPDATE` | `NOWAIT` (supported versions) | `SKIP LOCKED` (supported versions) | Record/gap/next-key locks and isolation levels |
| **Oracle** | `FOR UPDATE` | `NOWAIT`, `WAIT n` | `SKIP LOCKED` | Oracle `NOWAIT`/`WAIT` rules and syntax limits |
| **SQL Server** | Hints like `UPDLOCK` | `NOWAIT` hint (conditional) | `READPAST` (conditional) | Hints, lock escalation, RCSI/isolation, row/page locks |
| **SQLite** | No `FOR UPDATE`; write transaction | Busy handling, transaction modes | No row-level equivalent | Single writer; `BEGIN IMMEDIATE` and journal mode |

**There is no single `SELECT FOR UPDATE` SQL statement that behaves identically across all DBMSs.**

## 18. Common Mistakes

| Mistake or Misconception | Why It Is Wrong | Proper Approach |
| --- | --- | --- |
| Running `SELECT FOR UPDATE`, autocommitting, then running `UPDATE` | Lock released between steps | Keep one transaction until decision and write complete |
| Treating `FOR UPDATE` as a data-modifying query | It only reads and requests row locks | Run a separate `UPDATE` when modifying data |
| Thinking all ordinary `SELECT`s wait on `FOR UPDATE` | PostgreSQL MVCC lets ordinary reads see committed snapshots | Distinguish snapshot reads from locking reads/UPDATEs |
| Opening two editor tabs that share one connection | No two independent transactions to observe contention | Use two genuinely separate connections |
| Forgetting `ROLLBACK` or `COMMIT` in Session A | Holds locks too long, stalling other sessions | End transactions promptly upon completion |
| Continuing SQL after `FOR UPDATE NOWAIT` errors in PostgreSQL | Transaction enters aborted state | `ROLLBACK`, then start a new transaction |
| Assuming `NOWAIT` guarantees never waiting on any lock | PostgreSQL still acquires table-level locks | Combine with `lock_timeout` and app timeouts |
| Using `SKIP LOCKED` to sum total inventory | Locked rows are skipped, skewing totals | Use consistent snapshots/reports; never skip arbitrarily |
| Thinking `SKIP LOCKED` always picks the lowest job ID | Lowest ID may currently be locked | Accept non-strict ordering or design fairness rules |
| Selecting a job and committing before marking RUNNING | Another worker can pick the same job | Claim and UPDATE status in the same transaction |
| Holding a job lock while sending email for minutes | Causes contention and long transactions | Short claim + commit, external work, update in new transaction |
| Using `SELECT ... FOR UPDATE` on a missing row to block INSERTs in PG | No row exists to lock | `UNIQUE` + `INSERT ... ON CONFLICT` or other mechanisms |
| A and B locking two rows in opposite orders | Can deadlock | Enforce consistent lock ordering and retries |
| Taking `FOR SHARE` and both sessions upgrading to UPDATE | Can contend or deadlock | Take the right write lock upfront |
| Omitting `OF` in JOINs and locking extra tables | Locking clause targets multiple joined tables | Use `FOR UPDATE OF alias` |
| Copying `FOR UPDATE` into SQL Server/SQLite | Syntax and lock models differ | Use dialect-appropriate hints or transaction modes |
| Assuming MySQL InnoDB locks only displayed rows | Gap/next-key locks depend on index/isolation | Check execution plans, lock types, and isolation |
| Running `EXPLAIN ANALYZE ... FOR UPDATE` thinking it's passive | `ANALYZE` executes the query and takes locks | Use plain `EXPLAIN` when you only want the plan |
| Adding `FOR UPDATE` to `SELECT SUM(...)` | PostgreSQL cannot row-lock aggregated output directly | Lock source rows in an earlier step; aggregate separately |

## 19. Hands-On Exercises with Answers

Exercises use `lab_lock304_inventory` and `lab_lock304_jobs` from Section 2 unless another dialect is noted. For two-session exercises, open **two independent connections**. Always use `ROLLBACK` on test mutations so later exercises keep clean data.

### Exercise 1 — Locking One Product

**Requirement:** in PostgreSQL, read stock of product ID 103 and hold the row lock until the transaction ends.

**Answer:**

~~~sql
BEGIN;

SELECT item_id, sku, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 103
FOR UPDATE;

ROLLBACK;
~~~

The query returns **MOUSE** with stock **5** on unmodified initial data. The lock stays held between `SELECT` and `ROLLBACK`. `FOR UPDATE` itself does not modify stock.

### Exercise 2 — Two Sessions Requesting the Same Row Lock

**Requirement:** A holds `FOR UPDATE` on row 101; B also runs `FOR UPDATE` on row 101. What happens to B?

**Answer:** B **waits** until A releases the lock or an error/timeout occurs. Practice:

**A:**

~~~sql
BEGIN;
SELECT item_id FROM lab_lock304_inventory
WHERE item_id = 101 FOR UPDATE;
-- Keep transaction open.
~~~

**B:**

~~~sql
BEGIN;
SELECT item_id FROM lab_lock304_inventory
WHERE item_id = 101 FOR UPDATE;
~~~

Then A runs `ROLLBACK`, B acquires the lock and proceeds; end B with `ROLLBACK`.

### Exercise 3 — NOWAIT When Row Is Held

**Requirement:** while A holds row 101, B must fail immediately if it cannot acquire the lock instead of waiting.

**Answer (Session B):**

~~~sql
BEGIN;
SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE NOWAIT;
-- Expected error because A holds the lock.
ROLLBACK;
~~~

If your SQL client stops executing the batch when `SELECT` errors, send `ROLLBACK` separately afterward. Finally release A's lock. `NOWAIT` does not automatically pick another row.

### Exercise 4 — Which Rows Does SKIP LOCKED Return?

**Scenario:** A holds `FOR UPDATE` on `item_id = 101`; B runs:

~~~sql
SELECT item_id
FROM lab_lock304_inventory
WHERE item_id IN (101, 102, 103)
ORDER BY item_id
FOR UPDATE SKIP LOCKED;
~~~

**Answer:** assuming no other conflicting locks, B receives **102 and 103**, skipping 101. That is **not** proof 101 was deleted. B must stay in a managed transaction if it plans to update those rows.

### Exercise 5 — Does an Ordinary SELECT Wait?

**Question:** A holds `FOR UPDATE` on row 101 without modifying it. B runs:

~~~sql
SELECT stock_qty
FROM lab_lock304_inventory
WHERE item_id = 101;
~~~

**Answer:** in PostgreSQL/MVCC under normal test conditions, this `SELECT` **does not wait on the `FOR UPDATE` row lock** to read the committed value. Even if A modifies without committing, B cannot read A's uncommitted value and sees the old committed version. This **does not allow B to update without lock contention**.

### Exercise 6 — Locking Before Reserving Inventory

**Requirement:** check and reserve 2 units of product 105, incrementing `reserved_qty` accordingly. Ensure stock is not deducted if insufficient.

**Answer:**

~~~sql
BEGIN;

SELECT item_id, stock_qty
FROM lab_lock304_inventory
WHERE item_id = 105
FOR UPDATE;

UPDATE lab_lock304_inventory
SET
    stock_qty = stock_qty - 2,
    reserved_qty = reserved_qty + 2
WHERE item_id = 105
  AND stock_qty >= 2
RETURNING item_id, stock_qty, reserved_qty;

ROLLBACK;
~~~

Inside the transaction, stock goes from **3 to 1** and reserved from **0 to 2**. After `ROLLBACK`, data reverts to baseline.

### Exercise 7 — When Is SELECT FOR UPDATE Unnecessary?

**Requirement:** you only want to deduct 2 units of product ID 105 if enough remain, with no extra app-side decision reads.

**Answer:**

~~~sql
BEGIN;

UPDATE lab_lock304_inventory
SET stock_qty = stock_qty - 2
WHERE item_id = 105
  AND stock_qty >= 2
RETURNING item_id, stock_qty;

ROLLBACK;
~~~

`UPDATE` acquires row locks and evaluates the predicate itself. For a single simple update, a separate `SELECT FOR UPDATE` is often unnecessary.

### Exercise 8 — Claiming a Job with SKIP LOCKED

**Requirement:** in one SQL statement, pick an available lockable `PENDING` job and mark it `RUNNING`.

**Answer:**

~~~sql
BEGIN;

WITH picked AS (
    SELECT job_id
    FROM lab_lock304_jobs
    WHERE job_status = 'PENDING'
    ORDER BY job_id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE lab_lock304_jobs AS j
SET
    job_status = 'RUNNING',
    attempts = j.attempts + 1,
    claimed_at = CURRENT_TIMESTAMP
FROM picked AS p
WHERE j.job_id = p.job_id
RETURNING j.job_id, j.job_status, j.attempts;

ROLLBACK;
~~~

When no other worker holds a lock, **job 1** is picked. If job 1 is locked, another `PENDING` job is picked. `ROLLBACK` restores the sample table.

### Exercise 9 — Lock Contention: Wait or Skip?

**Requirement:** pick the right mechanism for each scenario:

1. Must process **specifically order 101** and willing to wait.
2. Must process specifically row 101 yet **must report busy immediately**.
3. Need to claim **any unheld PENDING job**.

**Answer:**

| Scenario | PostgreSQL Choice |
| --- | --- |
| 1 | `FOR UPDATE`, optionally with an appropriate timeout |
| 2 | `FOR UPDATE NOWAIT`, catch error and roll back as needed |
| 3 | `FOR UPDATE SKIP LOCKED`, combined with job status update in the same transaction |

Specifically, never use `SKIP LOCKED` in scenario 1 and treat row 101's absence from the output as "order does not exist."

### Exercise 10 — Locking Two Rows and Avoiding Deadlocks

**Requirement:** two transactions both need to modify rows 101 and 102. What locking order should you enforce?

**Answer:** enforce **the same consistent lock order across all workflows**, e.g. `item_id ASC`:

~~~sql
BEGIN;

SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 101
FOR UPDATE;

SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 102
FOR UPDATE;

-- UPDATE rows if business rules require.
ROLLBACK;
~~~

Consistent ordering (101 before 102 everywhere) reduces cycle risk in this scenario. Do not claim merely adding `ORDER BY` to any complex query prevents all deadlocks.

### Exercise 11 — FOR SHARE vs. FOR UPDATE

**Question:** do two transactions running `SELECT ... FOR SHARE` on row 101 conflict with each other? What if A holds `FOR SHARE` and B wants `FOR UPDATE`?

**Answer:** two `FOR SHARE` locks on the same row are **compatible** in PostgreSQL. However, `FOR UPDATE` **conflicts with `FOR SHARE`**, so B waits until A releases or handles `NOWAIT`/timeout. Pick the lock mode matching read-protection vs. upcoming modification.

### Exercise 12 — FOR UPDATE OF in a JOIN

**Question:** a query joining `orders AS o` and `customers AS c` needs to lock **the order row** without locking the customer row with `FOR UPDATE`. Write the PostgreSQL locking clause.

**Illustrative answer:**

~~~sql
-- Run only if orders and customers tables exist.
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_id = 1001
FOR UPDATE OF o;
~~~

`FOR UPDATE OF o` targets rows from alias `o`. Table `customers` is still read for the join without acquiring `FOR UPDATE` locks merely for participating in the JOIN.

### Exercise 13 — Porting Syntax to SQL Server

**Requirement:** in T-SQL, how do you write a read preparing to update a row when `SELECT ... FOR UPDATE` does not exist?

**Illustrative answer:**

~~~sql
BEGIN TRANSACTION;

SELECT item_id, stock_qty
FROM dbo.Inventory WITH (UPDLOCK, ROWLOCK)
WHERE item_id = 101;

ROLLBACK TRANSACTION;
~~~

`UPDLOCK` is an update-lock hint; `ROWLOCK` is a granularity hint. Do not treat it as an exact clone of PostgreSQL `FOR UPDATE`; verify isolation levels, indexes, database settings, and contention behavior.

### Exercise 14 — Does SQLite Have FOR UPDATE?

**Question:** in an SQLite application, can you run `SELECT ... FOR UPDATE NOWAIT`? If you need to reserve write access before updating, what should you consider?

**Answer:** SQLite **does not support `FOR UPDATE` syntax**. Use an appropriate transaction such as:

~~~sql
BEGIN IMMEDIATE;
SELECT stock_qty FROM inventory WHERE item_id = 101;
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE item_id = 101 AND stock_qty >= 1;
COMMIT;
~~~

`BEGIN IMMEDIATE` reserves write access to the SQLite database, **not** a row-level lock on ID 101 alone. Applications must handle `SQLITE_BUSY`, transactions, and WAL/journal modes.

### Exercise 15 — Why Can't SELECT FOR UPDATE Lock a Nonexistent Row?

**Scenario:** two PostgreSQL sessions both run:

~~~sql
SELECT item_id
FROM lab_lock304_inventory
WHERE item_id = 999
FOR UPDATE;
~~~

and both see no rows. Can you conclude "neither session can possibly INSERT 999"?

**Answer:** **No**. Because row 999 does not exist yet to be locked, this query does not exclusively guard the absence of that key in PostgreSQL. To ensure only one row with `item_id = 999` can exist, use `PRIMARY KEY`/`UNIQUE` with atomic insert/conflict handling or another suitable transaction strategy.

## 20. Summary Reference

| Need | Representative Approach |
| --- | --- |
| Read a row to decide edits in the same transaction | PostgreSQL: `SELECT ... FOR UPDATE` |
| Do not wait on an already-locked row | `FOR UPDATE NOWAIT`; app catches error and rolls back properly |
| Claim a job not held by another worker | `FOR UPDATE SKIP LOCKED`, paired with status UPDATE in same transaction |
| Wait for lock with a time limit | PostgreSQL: `SET LOCAL lock_timeout = '...'` inside transaction |
| Lighter lock for edits not changing keys | `FOR NO KEY UPDATE` |
| Shared read lock | `FOR SHARE` or `FOR KEY SHARE` depending on invariant |
| Lock only one table in a JOIN | `FOR UPDATE OF alias` |
| Hold locks across multiple statements | `BEGIN`, related statements, `COMMIT`/`ROLLBACK` |
| Simple conditional stock deduction without extra read logic | `UPDATE ... SET stock_qty = stock_qty - n WHERE stock_qty >= n RETURNING ...` |
| Reduce deadlocks | Consistent lock order, short transactions, retries where needed |
| MySQL InnoDB | `FOR UPDATE` with attention to indexes, gap/next-key locks, and isolation |
| Oracle | `FOR UPDATE`, `NOWAIT`, `WAIT n`, `SKIP LOCKED` per Oracle syntax |
| SQL Server | Lock hints like `UPDLOCK`, `READPAST`, `NOWAIT` under proper conditions |
| SQLite | No row-level `FOR UPDATE`; use transactions like `BEGIN IMMEDIATE` under single-writer model |

**Core takeaway:** `SELECT FOR UPDATE` is not "a stronger SELECT for all occasions." It is a tool to **read and hold modification rights over relevant rows inside a transaction**, preventing write decisions based on concurrently modified state. Use `NOWAIT` when fast busy-reporting is needed, `SKIP LOCKED` when rows are interchangeable (such as queues), and match lock strength to actual operations. When moving across DBMSs, translate **the concurrency rule to achieve**, not just SQL keywords.
