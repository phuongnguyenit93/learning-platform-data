# Two-Session Lab for Observing Concurrent Data Behavior

> **Chapter:** Concurrent Access  
> **Module:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, tables, keys, integrity constraints, SQL, transactions, concurrent access, indexes, connections, and data operations.  
> **Practice Environment:** PostgreSQL with two independent connections (Session A and Session B).

When two users view and modify data simultaneously, the database must decide which point-in-time data each transaction sees, which operations must wait, and when a transaction must fail to preserve correctness. These phenomena are hard to grasp by reading single SQL statements alone. An intuitive way to learn is opening **two independent database sessions**, running statements interleaved step by step, and observing the outcome after each step.

This lesson is a **guided hands-on lab**. You will observe uncommitted data, read changes between two SELECTs, phantom rows, lost updates, row locks, deadlocks, and write skew. Every experiment specifies exact commands for Session A, Session B, when to switch sessions, and expected results.

**Important:** Follow each step in exact order and do not run all statements of one session at once. Pausing and switching between the two sessions is the core of this lab.

## 1. Learning Objectives

After completing this lab, you can:

1. Open two independent database sessions and identify which session holds a transaction/lock.
2. Observe why PostgreSQL prevents one session from reading another session's uncommitted data.
3. Compare read results under `READ COMMITTED` and `REPEATABLE READ`.
4. Recognize **non-repeatable reads**, **phantom reads**, **lost updates**, and **write skew**.
5. Observe row locking via `SELECT ... FOR UPDATE` and see why an UPDATE may wait.
6. Trigger a controlled deadlock, inspect SQLSTATE `40P01`, and recover the session.
7. Observe why `SERIALIZABLE` can abort a transaction with SQLSTATE `40001`.
8. Choose isolation levels and update strategies matching business invariants.
9. Know when to use atomic UPDATEs, row locks, versions, or full-transaction retries.
10. Read basic diagnostic info from `pg_stat_activity` and `pg_blocking_pids`.

## 2. Preparing Two Independent Working Sessions

You need a practice PostgreSQL database and **two separate connections**:

- **Session A:** first terminal/psql window, or a query tool tab with its own connection.
- **Session B:** second terminal/psql window, or a query tool tab with a second connection.

You can use two terminals:

```bash
psql "postgresql://user:password@localhost:5432/lab_database"
```

Run that command in two separate terminals to create two sessions. Replace connection details with your practice environment. If using a GUI tool, verify that each query tab actually uses **a separate connection**, not two tabs sharing a single session.

Every experiment involves three roles: Session A holds the observing transaction, Session B makes independent changes, and PostgreSQL governs snapshots/locks and what each session is allowed to see.

```mermaid
sequenceDiagram
    participant A as Session A
    participant B as Session B
    participant DB as PostgreSQL
    A->>DB: BEGIN READ COMMITTED
    A->>DB: SELECT balance
    DB-->>A: 1000
    B->>DB: UPDATE balance = 850
    B->>DB: COMMIT
    A->>DB: Second SELECT balance
    DB-->>A: 850
    A->>DB: COMMIT
```

### 2.1. Identifying Each Session's PID

Run in Session A:

```sql
SELECT pg_backend_pid() AS session_a_pid;
```

Run in Session B:

```sql
SELECT pg_backend_pid() AS session_b_pid;
```

The two PIDs must be different. Note them down so you can easily recognize sessions when inspecting locks or waiting queries.

### 2.2. Lab Safety Rules

- Run scripts only in a **dedicated practice database**. Setup scripts contain DROP table commands.
- Run the setup section once, then perform each experiment one by one.
- Whenever instructions say "pause here," keep the session open and switch to the other session.
- Do not re-run a statement described as **waiting** a second time.
- If a transaction errors, read the message and then `ROLLBACK` before reusing that session.
- If you accidentally close a tab, closing the connection may roll back uncommitted transactions; open a fresh session and verify state.
- Never run deadlock, write-skew, or DROP experiments against a production database.

## 3. Creating Practice Data

Run the setup section **once** in either session while neither Session A nor B has an open transaction.

### 3.1. Creating Lab Tables

```sql
DROP TABLE IF EXISTS lab_on_call;
DROP TABLE IF EXISTS lab_reservations;
DROP TABLE IF EXISTS lab_stock;
DROP TABLE IF EXISTS lab_accounts;

CREATE TABLE lab_accounts (
    account_id INTEGER PRIMARY KEY,
    owner_name TEXT NOT NULL,
    balance NUMERIC(12,0) NOT NULL
        CHECK (balance >= 0)
);

CREATE TABLE lab_stock (
    product_id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    version INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE lab_reservations (
    reservation_id INTEGER PRIMARY KEY,
    room_id INTEGER NOT NULL,
    reservation_date DATE NOT NULL,
    state TEXT NOT NULL
        CHECK (state IN ('confirmed', 'cancelled'))
);

CREATE TABLE lab_on_call (
    shift_id INTEGER NOT NULL,
    doctor_id INTEGER NOT NULL,
    on_call BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);
```

### 3.2. Loading Initial Data

```sql
INSERT INTO lab_accounts(account_id, owner_name, balance)
VALUES
    (1, 'Lan', 1000),
    (2, 'Minh', 1000);

INSERT INTO lab_stock(product_id, quantity, version)
VALUES (10, 10, 0);

INSERT INTO lab_reservations
    (reservation_id, room_id, reservation_date, state)
VALUES
    (1, 101, DATE '2026-12-20', 'confirmed');

INSERT INTO lab_on_call(shift_id, doctor_id, on_call)
VALUES
    (1, 101, TRUE),
    (1, 102, TRUE);
```

Verify data:

```sql
SELECT * FROM lab_accounts ORDER BY account_id;
SELECT * FROM lab_stock;
SELECT * FROM lab_reservations;
SELECT * FROM lab_on_call ORDER BY doctor_id;
```

Expected initial state:

| Table | Initial Data |
|---|---|
| `lab_accounts` | Account 1 = 1000; account 2 = 1000 |
| `lab_stock` | Product 10 has quantity 10, version 0 |
| `lab_reservations` | Room 101 on 2026-12-20 has 1 confirmed reservation |
| `lab_on_call` | Doctors 101 and 102 are both on call |

### 3.3. State-Checking Queries

In each experiment, use appropriate queries to verify final values. For example:

```sql
SELECT * FROM lab_accounts ORDER BY account_id;
SELECT * FROM lab_stock WHERE product_id = 10;
SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
SELECT * FROM lab_on_call
WHERE shift_id = 1
ORDER BY doctor_id;
```

Do not treat a pre-commit query result as proof of confirmed data. Each session can see different snapshots depending on isolation level.

## 4. Experiment 1 — Can Another Session See Uncommitted Data?

**Question:** Session A has executed UPDATE without COMMITting yet. Can Session B read the new value?

PostgreSQL does not allow dirty reads. `READ UNCOMMITTED` in PostgreSQL behaves as `READ COMMITTED`.

### Step 1 — Session A Opens a Transaction and Updates Balance

```sql
BEGIN;

UPDATE lab_accounts
SET balance = 900
WHERE account_id = 1;

SELECT account_id, balance
FROM lab_accounts
WHERE account_id = 1;
```

Session A sees **900** because its own transaction sees its own changes. **Do not commit yet. Keep transaction A open.**

### Step 2 — Session B Attempts to Read at READ UNCOMMITTED

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;

SELECT account_id, balance
FROM lab_accounts
WHERE account_id = 1;
```

Expected result in Session B: **1000**, not 900. PostgreSQL prevents B from seeing A's uncommitted change.

### Step 3 — Session A Rolls Back

```sql
ROLLBACK;
```

### Step 4 — Session B Reads Again

```sql
SELECT account_id, balance
FROM lab_accounts
WHERE account_id = 1;

COMMIT;
```

Result remains **1000**.

### Observation and Explanation

- A sees the data modified by A within A's own transaction.
- B sees only the previously committed version.
- After A rolls back, the value 900 disappears completely.
- PostgreSQL treats `READ UNCOMMITTED` as `READ COMMITTED`; hence you cannot observe dirty reads using this level in PostgreSQL.

**Conclusion:** Dirty reads cannot happen in PostgreSQL, even when `READ UNCOMMITTED` is declared.

## 5. Experiment 2 — READ COMMITTED and Non-Repeatable Read

**Question:** One transaction A reads the same row twice. If B commits a change between the two reads, does A see the new value?

### Step 1 — Session A Performs First Read

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM lab_accounts
WHERE account_id = 1;
```

Result: **1000**. Keep transaction A open.

### Step 2 — Session B Updates and Commits

```sql
BEGIN;

UPDATE lab_accounts
SET balance = 850
WHERE account_id = 1;

COMMIT;
```

Now the 850 change is committed.

### Step 3 — Session A Reads the Same Row Again

```sql
SELECT balance
FROM lab_accounts
WHERE account_id = 1;
```

Result in A: **850**.

### Step 4 — Finish Session A

```sql
COMMIT;
```

### Observation and Explanation

Under PostgreSQL `READ COMMITTED`, each ordinary statement sees a fresh snapshot established when the statement begins. Therefore:

- A's first SELECT sees 1000.
- B commits 850.
- A's second SELECT sees 850.

One transaction read the same row and received two different values. This phenomenon is called a **non-repeatable read**.

### 5.1. Check State

```sql
SELECT account_id, balance
FROM lab_accounts
WHERE account_id = 1;
```

Committed value is **850**. If you want to repeat the experiment, reset to 1000 first:

```sql
UPDATE lab_accounts SET balance = 1000 WHERE account_id = 1;
```

## 6. Experiment 3 — READ COMMITTED and Phantom Read

**Question:** A queries a set of rows matching a condition. B inserts a new row matching that condition and commits. When A re-runs the same query, does the row count change?

### Step 1 — Session A Counts Confirmed Reservations

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
```

Result: **1**. Keep A open.

### Step 2 — Session B Inserts Another Matching Reservation

```sql
BEGIN;

INSERT INTO lab_reservations (
    reservation_id, room_id, reservation_date, state
)
VALUES (
    2, 101, DATE '2026-12-20', 'confirmed'
);

COMMIT;
```

### Step 3 — Session A Re-Runs the Query

```sql
SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
```

Result: **2**.

### Step 4 — Finish A

```sql
COMMIT;
```

### Observation and Explanation

A new row matching the query condition appeared between the two reads. This new row is commonly called a **phantom row**; observing the result set change is called a **phantom read**.

Under PostgreSQL `READ COMMITTED`, each statement has its own snapshot, so A sees the new row after B commits.

### 6.1. Reset Data

```sql
DELETE FROM lab_reservations
WHERE reservation_id = 2;
```

Run resets only after both A and B have finished their transactions.

## 7. Experiment 4 — REPEATABLE READ Keeps a Stable Snapshot

Now repeat the non-repeatable read experiment using `REPEATABLE READ`.

### Step 1 — Reset Balance to 1000

```sql
UPDATE lab_accounts
SET balance = 1000
WHERE account_id = 1;
```

### Step 2 — Session A Starts REPEATABLE READ and Reads

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM lab_accounts
WHERE account_id = 1;
```

Result: **1000**. This read establishes transaction A's snapshot in PostgreSQL.

### Step 3 — Session B Updates and Commits

```sql
BEGIN;

UPDATE lab_accounts
SET balance = 850
WHERE account_id = 1;

COMMIT;
```

### Step 4 — Session A Reads Again

```sql
SELECT balance
FROM lab_accounts
WHERE account_id = 1;
```

Result in A remains **1000**, even though B committed 850.

### Step 5 — A Finishes

```sql
COMMIT;
```

A new query after the transaction sees the updated value:

```sql
SELECT balance
FROM lab_accounts
WHERE account_id = 1;
```

Result: **850**.

### Observation and Explanation

PostgreSQL `REPEATABLE READ` uses one stable snapshot for reads throughout the transaction. Changes committed after A's snapshot was taken do not appear in A's subsequent reads.

In PostgreSQL, `REPEATABLE READ` also prevents phantom reads via this snapshot mechanism: rows inserted after the snapshot do not appear in later queries within the transaction.

**Note:** Per the SQL standard, REPEATABLE READ behavior regarding phantoms can vary across DBMSs. In this lab, concrete conclusions apply to PostgreSQL behavior.

## 8. Experiment 5 — REPEATABLE READ and Phantom Rows

Repeat the reservation experiment under `REPEATABLE READ`.

### Step 1 — Ensure Only One Reservation Exists

```sql
DELETE FROM lab_reservations WHERE reservation_id = 2;
```

### Step 2 — Session A Takes Snapshot and Counts

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
```

Result: **1**.

### Step 3 — Session B Inserts Row and Commits

```sql
BEGIN;

INSERT INTO lab_reservations (
    reservation_id, room_id, reservation_date, state
)
VALUES (2, 101, DATE '2026-12-20', 'confirmed');

COMMIT;
```

### Step 4 — A Counts Again

```sql
SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
```

Result in A remains **1**.

### Step 5 — A Commits and Re-Checks

```sql
COMMIT;

SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
```

Result after transaction: **2**.

### Conclusion

Under PostgreSQL `REPEATABLE READ`, A does not see the new row committed by B after the snapshot. Yet this **does not mean every business invariant is automatically protected**. Section 12 observes write skew, an anomaly that can still happen at this level.

## 9. Experiment 6 — Lost Update When Applications Write Stale Values

**Question:** Two sessions both read quantity 10. Each session wants to sell one unit. If the application computes the new quantity itself and overwrites with the old calculation, what happens?

This is an error-prone implementation:

1. Read quantity from the database.
2. Compute in the application: `new_quantity = old_quantity - 1`.
3. Write the absolute `new_quantity` value back.

### Step 1 — Reset Stock

```sql
UPDATE lab_stock
SET quantity = 10, version = 0
WHERE product_id = 10;
```

### Step 2 — Session A Reads Quantity

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT quantity
FROM lab_stock
WHERE product_id = 10;
```

A reads **10** and computes in the app: new quantity = 9. Do not UPDATE yet.

### Step 3 — Session B Also Reads Quantity

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT quantity
FROM lab_stock
WHERE product_id = 10;
```

B also reads **10** and computes new quantity = 9. Do not UPDATE yet.

### Step 4 — A Writes 9 and Commits

```sql
UPDATE lab_stock
SET quantity = 9
WHERE product_id = 10;

COMMIT;
```

### Step 5 — B Writes Value Computed from Stale Snapshot

```sql
UPDATE lab_stock
SET quantity = 9
WHERE product_id = 10;

COMMIT;
```

### Step 6 — Check Result

```sql
SELECT quantity
FROM lab_stock
WHERE product_id = 10;
```

Result is **9**. Yet two units were sold across two independent requests; if both were accepted, the right quantity is **8**. B's write overwrote A's change. This is a **lost update** from writing an absolute value based on stale data.

### 9.1. Fix 1 — Atomic UPDATE

Reset:

```sql
UPDATE lab_stock
SET quantity = 10, version = 0
WHERE product_id = 10;
```

Both A and B execute an update relative to the database's current value:

```sql
UPDATE lab_stock
SET quantity = quantity - 1,
    version = version + 1
WHERE product_id = 10
  AND quantity >= 1
RETURNING quantity, version;
```

Execute both updates and commit each session's transaction. PostgreSQL locks the row during update; under `READ COMMITTED`, if one UPDATE waits for another transaction, the condition is re-evaluated against the appropriate row version after waiting.

Result after both updates succeed: **quantity = 8**, **version = 2**.

### 9.2. Fix 2 — Optimistic Concurrency with Version

If the application must read and compute outside the database, pass along the version read:

```sql
UPDATE lab_stock
SET quantity = $1,
    version = version + 1
WHERE product_id = $2
  AND version = $3
RETURNING quantity, version;
```

In PostgreSQL, `$1`, `$2`, `$3` are driver parameters. If version already changed, UPDATE affects **0 rows**. The application detects data changed and must re-read/re-compute or report a conflict.

**Never blindly retry** with the same old value; fetch the fresh state and recompute.

## 10. Experiment 7 — Observing Row Locks and a Waiting UPDATE

**Question:** While A holds a row lock, what happens when B updates the same row?

### Step 1 — Reset Stock

```sql
UPDATE lab_stock
SET quantity = 10, version = 0
WHERE product_id = 10;
```

### Step 2 — A Locks the Row

Session A:

```sql
BEGIN;

SELECT product_id, quantity
FROM lab_stock
WHERE product_id = 10
FOR UPDATE;
```

A holds the row lock until its transaction ends.

### Step 3 — B Attempts to Update

Session B:

```sql
BEGIN;

UPDATE lab_stock
SET quantity = quantity - 1,
    version = version + 1
WHERE product_id = 10
  AND quantity >= 1
RETURNING quantity, version;
```

B will **wait** because A holds the row lock. Do not send the UPDATE again; leave B waiting.

### Step 4 — A Updates and Commits

Session A:

```sql
UPDATE lab_stock
SET quantity = quantity - 1,
    version = version + 1
WHERE product_id = 10
RETURNING quantity, version;

COMMIT;
```

### Step 5 — Observe B Resume

After A commits, B resumes. PostgreSQL `READ COMMITTED` evaluates the UPDATE condition on the appropriate latest row version. Because B's statement is `quantity = quantity - 1`, B decrements further from 9 to 8.

Once B receives its returned row, commit:

```sql
COMMIT;
```

Verify:

```sql
SELECT quantity, version
FROM lab_stock
WHERE product_id = 10;
```

Result: quantity **8**, version **2**.

### 10.1. Monitoring Waiting Sessions

In a third session (or in A after finishing), you can inspect active status:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocked_by,
    LEFT(query, 120) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY pid;
```

With sufficient privileges to inspect relevant sessions, `blocked_by` identifies the PIDs blocking a backend. Visibility into other sessions' queries depends on PostgreSQL roles and configuration.

## 11. Experiment 8 — Deadlock When Locking in Reverse Order

**Question:** What happens if A locks row 1 then waits for row 2, while B locks row 2 then waits for row 1?

Make sure no open transaction holds locks on `lab_accounts`.

### Step 1 — A Locks Account 1

Session A:

```sql
BEGIN;

SELECT *
FROM lab_accounts
WHERE account_id = 1
FOR UPDATE;
```

### Step 2 — B Locks Account 2

Session B:

```sql
BEGIN;

SELECT *
FROM lab_accounts
WHERE account_id = 2
FOR UPDATE;
```

### Step 3 — A Requests Account 2

Session A:

```sql
SELECT *
FROM lab_accounts
WHERE account_id = 2
FOR UPDATE;
```

A waits because B holds the lock on row 2. Leave A waiting.

### Step 4 — B Requests Account 1

Session B:

```sql
SELECT *
FROM lab_accounts
WHERE account_id = 1
FOR UPDATE;
```

Now a wait cycle exists:

- A holds lock 1, waits for lock 2.
- B holds lock 2, waits for lock 1.

PostgreSQL detects the deadlock and aborts one transaction to break the cycle. The session chosen as victim receives error SQLSTATE **`40P01` (deadlock_detected)**. Its transaction enters an aborted state.

### Step 5 — Recovery

In the session that received the error:

```sql
ROLLBACK;
```

The other session is unblocked once the aborted transaction's locks are released. After the remaining session's SELECT finishes, end it:

```sql
COMMIT;
```

If a GUI client/driver marks the transaction errored automatically, roll back the proper session before reusing its connection.

### 11.1. Why Does Lock Order Matter?

If every transfer path always locks accounts in ascending account ID order, both A→B and B→A try to lock in the same order. This reduces the chance of forming wait cycles across the two accounts.

Deadlocks are not always data-logic bugs; they are a concurrency condition that applications must recognize, roll back, and **retry across the entire transaction** when business logic permits.

## 12. Experiment 9 — Write Skew Under REPEATABLE READ

Previous experiments focused on a single row. A subtler anomaly exists: two transactions read the same overall rule, then update **two different rows**, breaking the shared invariant.

**Problem:** Every shift must have at least one doctor on call. Initially two doctors are on call. A and B each read two doctors on call, then each takes a different doctor off call. If both commit, nobody remains on call.

### 12.1. Defining the Business Invariant

For each `shift_id`:

\[
\text{COUNT(doctors where on\_call = TRUE)} \geq 1
\]

Table `lab_on_call` has two independent rows:

| shift_id | doctor_id | on_call |
|---:|---:|---|
| 1 | 101 | TRUE |
| 1 | 102 | TRUE |

Per-row constraints cannot automatically ensure the total number of on-call doctors stays at least 1. This is an **inter-row invariant**.

### 12.2. Session A Reads Under REPEATABLE READ

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

Result: **2**.

### 12.3. Session B Also Reads Under REPEATABLE READ

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

Result: **2**.

### 12.4. A Takes Doctor 101 Off Call

```sql
UPDATE lab_on_call
SET on_call = FALSE
WHERE shift_id = 1
  AND doctor_id = 101;
```

Do not commit yet.

### 12.5. B Takes Doctor 102 Off Call

```sql
UPDATE lab_on_call
SET on_call = FALSE
WHERE shift_id = 1
  AND doctor_id = 102;
```

B updates a different row from A, so the two UPDATEs do not directly contend on the same row. Do not commit yet.

### 12.6. Both Commit

Session A:

```sql
COMMIT;
```

Session B:

```sql
COMMIT;
```

Under PostgreSQL `REPEATABLE READ`, both transactions can commit because each updated a distinct row while reading an old snapshot. Verify:

```sql
SELECT *
FROM lab_on_call
WHERE shift_id = 1
ORDER BY doctor_id;

SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

Result: **0 doctors on call**. The business invariant was broken. This is an example of **write skew**, a type of serialization anomaly.

## 13. Experiment 10 — SERIALIZABLE Detects Write Skew

Now reset both doctors to on call and repeat the exact same schedule using `SERIALIZABLE`.

### Step 1 — Reset Data

```sql
UPDATE lab_on_call
SET on_call = TRUE
WHERE shift_id = 1;
```

### Step 2 — A Starts SERIALIZABLE and Reads

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

A sees 2.

### Step 3 — B Starts SERIALIZABLE and Reads

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

B also sees 2.

### Step 4 — Update Two Different Rows

A:

```sql
UPDATE lab_on_call
SET on_call = FALSE
WHERE shift_id = 1 AND doctor_id = 101;
```

B:

```sql
UPDATE lab_on_call
SET on_call = FALSE
WHERE shift_id = 1 AND doctor_id = 102;
```

### Step 5 — Try Committing A Then B

A:

```sql
COMMIT;
```

B:

```sql
COMMIT;
```

One of the transactions will be rejected by PostgreSQL to prevent a non-serializable outcome. The error is typically **SQLSTATE `40001` (serialization_failure)**; it can appear during statement execution or at commit depending on schedule timing.

If B receives the error, B must run:

```sql
ROLLBACK;
```

If A was the rejected transaction, handle A similarly. **Do not assume one specific session is always the victim**.

### 13.1. Verify Invariant After Experiment

```sql
SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

The result must be **1**, not 0. One transaction committed; the other failed and must re-read data and re-decide.

### 13.2. Meaning of SERIALIZABLE

SERIALIZABLE strives to guarantee results equivalent to some serial order of transactions. To achieve that, PostgreSQL may **abort a transaction** when detecting a dangerous conflict. Applications must implement bounded full-transaction retries.

SERIALIZABLE does not mean every transaction runs sequentially from start to finish; the DBMS can execute concurrently and reject a transaction to preserve serial equivalence.

## 14. Summary of Observed Phenomena

| Phenomenon | Experiment | Observation in PostgreSQL |
|---|---|---|
| Dirty read | 1 | Does not happen; READ UNCOMMITTED is handled like READ COMMITTED |
| Non-repeatable read | 2 and 4 | Occurs in READ COMMITTED; not seen within REPEATABLE READ snapshot |
| Phantom read | 3 and 5 | Occurs in READ COMMITTED; REPEATABLE READ snapshot does not see new rows |
| Lost update | 6 | Can happen when application overwrites absolute values computed from stale reads |
| Row lock/wait | 7 | Another session's UPDATE/SELECT FOR UPDATE can wait for locks |
| Deadlock | 8 | PostgreSQL aborts one transaction, usually with SQLSTATE 40P01 |
| Write skew | 9 | Can occur in REPEATABLE READ when updating different rows |
| Serialization failure | 10 | SERIALIZABLE rejects a transaction, usually SQLSTATE 40001 |

**Do not lump all these phenomena together as one generic "race condition."** Each phenomenon has distinct conditions and remedies.

## 15. Choosing Protection Strategies by Business Need

| Need | Usually Suitable Strategy |
|---|---|
| Decrementing stock, forbidding negative values | Conditional atomic UPDATE and CHECK |
| Reading then modifying a specific row | SELECT FOR UPDATE or optimistic version |
| Preventing overwrites of stale data | Version column/compare-and-swap or atomic update logic |
| Protecting multi-row invariants | SERIALIZABLE, locking a representative row, or suitable constraint/model design |
| Multiple transactions locking the same group of rows | Consistent lock order, short transactions |
| Handling deadlocks | Catch SQLSTATE, roll back, and retry entire transaction with bounds |
| Handling serialization failures | Retry entire transaction, re-read fresh snapshot |
| Needing stable reads for a report | REPEATABLE READ depending on snapshot requirements |
| Needing fresh reads per statement | READ COMMITTED |

There is no single "best" isolation level for every workload. Identify **which invariants must hold**, then pick a sufficiently strong mechanism and measure overhead.

## 16. Reading Wait and Lock States in PostgreSQL

When a statement waits, inspect active sessions:

```sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocked_by,
    LEFT(query, 160) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST;
```

Useful columns:

- `pid`: backend/session ID.
- `state`: state, e.g., active or idle in transaction.
- `xact_start`: when the transaction started.
- `wait_event_type`/`wait_event`: category and name of wait event.
- `pg_blocking_pids(pid)`: backends blocking the queried PID.
- `query_text`: latest/active query depending on state.

Visibility into other sessions' queries may be restricted by role/permissions. Never grant broad administrative privileges just for dashboards; use a proper monitoring role.

### 16.1. Distinguishing Lock Waits from Long-Running Queries

A query taking 10 seconds is not necessarily waiting on locks. It may be scanning many rows, sorting, reading disk, or computing. Inspect `wait_event_type`, query plan, and system statistics to tell them apart.

### 16.2. Idle in Transaction

A session in `idle in transaction` state has an open transaction yet is not currently running a statement. It can keep holding locks or snapshots. If a lab exercise forgot to close a transaction, commit/roll back before continuing to the next experiment.

## 17. Reset Procedure Between Experiments

To prevent results from bleeding across runs, reset only when **all transactions in A and B have finished**.

```sql
UPDATE lab_accounts
SET balance = CASE account_id
    WHEN 1 THEN 1000
    WHEN 2 THEN 1000
    ELSE balance
END
WHERE account_id IN (1, 2);

UPDATE lab_stock
SET quantity = 10, version = 0
WHERE product_id = 10;

DELETE FROM lab_reservations
WHERE reservation_id <> 1;

UPDATE lab_on_call
SET on_call = TRUE
WHERE shift_id = 1;
```

Verify:

```sql
SELECT * FROM lab_accounts ORDER BY account_id;
SELECT * FROM lab_stock;
SELECT * FROM lab_reservations ORDER BY reservation_id;
SELECT * FROM lab_on_call ORDER BY doctor_id;
```

Output must match the initial state in section 3. If a session still holds an open transaction, reset commands may wait or fail to show expected state.

## 18. Common Mistakes During the Lab

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Using two tabs on the same connection | Does not create two independent sessions | Confirm different backend PIDs |
| Running all of A then all of B straight through | Leaves no interleaving point to observe | Pause at exact steps and switch sessions |
| Forgetting COMMIT/ROLLBACK | Transactions and locks stay open | Finish every experiment explicitly |
| Expecting PostgreSQL READ UNCOMMITTED to dirty read | PostgreSQL handles it like READ COMMITTED | Use the experiment to observe no dirty reads |
| Confusing READ COMMITTED with transaction-wide snapshots | Every statement gets a new snapshot | Compare two SELECTs within one transaction |
| Confusing PostgreSQL REPEATABLE READ with every DBMS | Concrete behavior depends on engine | Note results specifically for PostgreSQL |
| Writing absolute values computed from stale reads | Can lose updates | Atomic UPDATE or optimistic version |
| Thinking FOR UPDATE locks all predicate rows forever | Row locks and predicate ranges differ | Understand lock modes and isolation |
| Not rolling back errored session after deadlock | Transaction may be aborted | ROLLBACK before reusing connection |
| Retrying only the last statement after 40001 | Earlier decisions used an invalidated snapshot | Retry the entire transaction |
| Assuming SERIALIZABLE never errors | DB may abort transactions to preserve serializability | Handle bounded retries |
| Running reset while A/B still hold transactions | May block or leave unexpected state | Finish all transactions first |

## 19. Self-Practice Exercises with Answers

### Exercise 1 — Are Two Sessions Truly Independent?

Session A and B both run `SELECT pg_backend_pid()`. Both return the same number. Can concurrency be observed with these two windows?

**Answer:** No. Both windows share the same backend/session. Open two separate connections and verify differing PIDs.

### Exercise 2 — Dirty Read

A updates balance from 1000 to 900 without committing. B uses READ UNCOMMITTED in PostgreSQL. What value does B see?

**Answer:** 1000. PostgreSQL handles READ UNCOMMITTED as READ COMMITTED, preventing B from reading uncommitted values.

### Exercise 3 — Non-Repeatable Read

A under READ COMMITTED reads 1000. B updates and commits 850. A reads the same row again. Result?

**Answer:** 850, because each statement under READ COMMITTED gets a new snapshot.

### Exercise 4 — Stable Snapshot

Repeat Exercise 3 under PostgreSQL REPEATABLE READ. What does A see on the second read?

**Answer:** Still 1000 inside transaction A. After A commits, a fresh query sees 850.

### Exercise 5 — Phantom Row

A counts reservations matching a condition and gets 1. B inserts a new matching row and commits. What does A get when re-running under READ COMMITTED?

**Answer:** 2. The new row is a phantom relative to A's query.

### Exercise 6 — Phantoms Under PostgreSQL REPEATABLE READ

Same setup as Exercise 5, except A uses REPEATABLE READ. Does A see the new row?

**Answer:** Not within A's snapshot. PostgreSQL REPEATABLE READ uses a stable snapshot and prevents phantom reads in this scenario.

### Exercise 7 — Lost Update

A and B both read quantity=10 and both compute 9. A writes 9 and commits; B later writes the precomputed 9 and commits. Final result?

**Answer:** 9, even though two sales were accepted. One deduction was lost because B overwrote with an old absolute value.

### Exercise 8 — Atomic UPDATE

Why is `SET quantity = quantity - 1 WHERE quantity >= 1` better than reading quantity and computing an absolute value in the application?

**Answer:** The database subtracts against the current row version and checks the condition inside the same statement. Updates serialize on the row lock instead of overwriting a stale read value.

### Exercise 9 — Optimistic Version

An application reads version=3. Another transaction updates version to 4. How many rows will the application's `UPDATE ... WHERE version=3` affect?

**Answer:** 0 rows. The application detects the conflict and must re-read/re-compute.

### Exercise 10 — FOR UPDATE

A ran `SELECT FOR UPDATE` on product row 10. B runs `UPDATE` on the same row. What typically happens to B?

**Answer:** B waits for the lock until A commits/rolls back. Then B's statement proceeds per isolation rules.

### Exercise 11 — Deadlock

A holds lock on row 1 waiting for row 2; B holds lock on row 2 waiting for row 1. What does PostgreSQL do?

**Answer:** Detects the wait cycle and aborts one transaction, usually with SQLSTATE 40P01. The errored session must roll back; the remaining session is unblocked.

### Exercise 12 — Lock Order

Why should money transfer operations lock two accounts in ascending `account_id` order?

**Answer:** Opposite-direction transfers still request locks in the same order, reducing wait cycles caused by inconsistent lock ordering.

### Exercise 13 — Write Skew

Two REPEATABLE READ transactions both count two on-call doctors, each takes a different doctor off call, and both commit. Why can 0 doctors end up on call?

**Answer:** Both transactions read an old snapshot and updated two different rows, avoiding a direct write conflict. The multi-row aggregate invariant broke; this is write skew.

### Exercise 14 — SERIALIZABLE

Repeat Exercise 13 under SERIALIZABLE. What can happen?

**Answer:** PostgreSQL detects a non-serializable execution schedule and aborts one transaction, usually SQLSTATE 40001. The application must retry the entire transaction.

### Exercise 15 — Retry

After SQLSTATE 40001, why not just re-run the final UPDATE?

**Answer:** Earlier decisions relied on a snapshot and data invalidated by the conflict. You must open a new transaction, re-read, and recompute everything.

### Exercise 16 — Observing Locks

Which function helps show backends blocking another PID?

**Answer:** `pg_blocking_pids(pid)` combined with `pg_stat_activity` to list blocking backends.

### Exercise 17 — Forgotten Transaction

What problems can a session in `idle in transaction` state cause?

**Answer:** It can hold locks, snapshots, and pool connections for too long, blocking other transactions or old-version cleanup. Close the transaction and fix connection lifecycle handling.

### Exercise 18 — Choosing a Strategy

A workflow must keep inventory non-negative while updating a single product row. Which solution do you prioritize?

**Answer:** Conditional atomic UPDATE `quantity >= requested` paired with a non-negative CHECK constraint. If multi-step reading and decision-making are needed, add row locks or an appropriate isolation level.

## 20. Post-Experiment Checklist

1. Do A and B have **different PIDs**?
2. Which isolation level is each session using?
3. At what point was the snapshot established?
4. Which statements have committed and which remain uncommitted?
5. Did A see B's uncommitted changes?
6. Did repeated SELECT results change?
7. Did phantoms appear in the predicate row set?
8. Did both sessions read the same old value before updating?
9. Did the UPDATE use the row's current value or overwrite with an app-precomputed number?
10. Which session held locks and which waited?
11. Did a deadlock occur? Which SQLSTATE was returned?
12. On serialization failure, did you roll back and retry **the entire transaction**?
13. Does the final business invariant still hold?
14. Have all transactions committed/rolled back before resetting?
15. Do recorded results match your specific isolation level and DBMS?

## 21. Core Takeaways

**Concurrent access must be observed across multiple independent sessions.** A single SQL statement never reveals how transactions interact. By interleaving operations in Sessions A and B, you directly see snapshots, locks, waits, conflicts, and how the DBMS rejects unsafe schedules.

Key conclusions from the PostgreSQL lab:

- **READ COMMITTED:** does not read uncommitted data; each statement gets a fresh snapshot, allowing non-repeatable reads and phantom reads.
- **REPEATABLE READ:** keeps a stable transaction snapshot, preventing repeated-read/phantom phenomena in the examples; write skew can still occur.
- **SERIALIZABLE:** may abort a transaction with serialization failure to prevent non-serializable outcomes; applications must retry the whole thing.
- **Lost update:** avoid writing absolute values derived from old reads; use atomic UPDATEs or optimistic versioning.
- **Row locks and deadlocks:** row locks coordinate updates yet require consistent lock ordering and error handling.
- **Final verification:** always inspect committed state and business invariants rather than relying solely on what one session read mid-flight.

In **DATABASE_FUNDAMENTALS**, two-session hands-on labs bridge transactions, ACID, locks, isolation levels, SQL, and DBMS operations. Once you understand what happens between two concurrent transactions, you can select data protection mechanisms grounded in **observable evidence** rather than guessing that any `BEGIN` or isolation level magically solves everything.
