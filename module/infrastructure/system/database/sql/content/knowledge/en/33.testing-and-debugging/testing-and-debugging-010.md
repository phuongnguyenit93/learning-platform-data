# Testing Transactions with Multiple Connections and Execution Schedules

In **Database SQL**, a transaction can pass when tested alone yet still produce wrong results when multiple users or processes operate concurrently. Bugs often surface only when statements from separate connections interleave in a specific order: two clerks debiting funds simultaneously, two workers claiming the same job, one transaction reading while another updates, or two transactions locking resources in opposite order.

To test these scenarios, you must simulate **multiple independent database connections** and control the execution order of individual statements. A test running two SQL commands sequentially on the same connection cannot test concurrency. Spawning multiple threads without controlling synchronization points creates flaky tests where bugs appear sporadically.

This lesson explains how to craft intentional execution schedules, observe locks and snapshots, reproduce lost updates, non-repeatable reads, phantoms, write skew, and deadlocks, and verify fixes. PostgreSQL is the primary lab environment; later sections compare SQL Server, Oracle, MySQL/MariaDB, and SQLite.

## 1. Why Are Multiple Independent Connections Needed?

A connection owns independent session state: an active transaction, isolation level, held locks, temporary tables, settings, and currently running or waiting statements.

If two operations share one connection, they do not represent two independent transactions. A minimal concurrency test requires:

1. Connection A and Connection B opened independently to the same database.
2. Each connection starting its own transaction.
3. The test controlling which statement runs first and which waits.
4. The test observing intermediate visibility between steps.
5. Each transaction committing or rolling back according to schedule.
6. The test verifying final state, `SQLSTATE`/vendor codes, and lock waits where relevant.

```text
Test runner
  |
  +---- Connection A ---- Transaction A ---- SQL steps A
  |
  +---- Connection B ---- Transaction B ---- SQL steps B
  |
  +---- Assertions: visibility, waits, errors, final state
```

**Multiple threads do not automatically mean multiple database connections.** Verify that the driver or pool genuinely issues two distinct physical connections rather than reusing a single connection or transaction context.

## 2. What Is an Execution Schedule?

A schedule specifies the exact interleaving of operations across multiple transactions. Example:

```text
A1: BEGIN
A2: SELECT balance
B1: BEGIN
B2: SELECT balance
A3: UPDATE balance
A4: COMMIT
B3: UPDATE balance
B4: COMMIT
```

Common notation:

- `rA(x)`: transaction A reads data item `x`.
- `wA(x)`: transaction A writes data item `x`.
- `cA`: A commits.
- `aA`: A aborts/rolls back.

Schedules answer: did B read before or after A committed? Which snapshot does B hold? When B updates, does it wait on a lock? Which outcomes are permitted by the isolation level?

A serial schedule executes A completely before starting B. An interleaved schedule lets A and B interleave progress. A DBMS can allow interleaved schedules while still preserving isolation. **Not every interleaved schedule is wrong.**

## 3. Preparing the PostgreSQL Lab Environment

Examples use a dedicated schema `sql423`. Run only in a learning or test database you control.

```sql
CREATE SCHEMA sql423;

CREATE TABLE sql423.accounts (
    account_id INTEGER PRIMARY KEY,
    balance NUMERIC(12,2) NOT NULL CHECK (balance >= 0),
    version INTEGER NOT NULL DEFAULT 0
);

INSERT INTO sql423.accounts(account_id, balance)
VALUES (1, 100.00), (2, 100.00);

CREATE TABLE sql423.doctors (
    doctor_id INTEGER PRIMARY KEY,
    doctor_name TEXT NOT NULL,
    on_call BOOLEAN NOT NULL
);

INSERT INTO sql423.doctors(doctor_id, doctor_name, on_call)
VALUES
    (1, 'An', TRUE),
    (2, 'Binh', TRUE);

CREATE TABLE sql423.jobs (
    job_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'READY'
        CHECK (status IN ('READY', 'RUNNING', 'DONE')),
    claimed_by TEXT,
    claimed_at TIMESTAMPTZ
);

INSERT INTO sql423.jobs(payload)
VALUES ('job-A'), ('job-B'), ('job-C');

CREATE TABLE sql423.orders (
    order_id BIGINT PRIMARY KEY,
    status TEXT NOT NULL,
    amount NUMERIC(12,2) NOT NULL
);

INSERT INTO sql423.orders(order_id, status, amount)
VALUES (1, 'PENDING', 50), (2, 'PAID', 80);
```

Purpose:

- `accounts`: lost updates, atomic updates, optimistic locking, and deadlocks.
- `doctors`: write skew with multi-row invariants.
- `jobs`: queue workers, `FOR UPDATE`, and `SKIP LOCKED`.
- `orders`: phantom reads.

Reset data between test runs:

```sql
UPDATE sql423.accounts
SET balance = 100.00, version = 0;

UPDATE sql423.doctors
SET on_call = TRUE;

UPDATE sql423.jobs
SET status = 'READY',
    claimed_by = NULL,
    claimed_at = NULL;

DELETE FROM sql423.orders WHERE order_id = 3;
```

Never reset fixtures while an earlier scenario still holds open transactions. Commit or roll back all sessions first, then prepare data for the next test.

## 4. Opening Two Truly Independent Sessions

Open two terminal/SQL client windows, each holding its own connection to the same database:

- Session A: Connection A.
- Session B: Connection B.

In each session, verify identity:

```sql
SELECT
    pg_backend_pid() AS backend_pid,
    current_database() AS database_name,
    current_user AS database_user,
    current_setting('transaction_isolation') AS isolation_level;
```

Both `backend_pid` values must differ. If they match, you are not testing two independent backends.

In automated tests, open two connections via two separate connect calls. Never share one connection object across two threads. If using a connection pool, verify the pool does not hand out a connection still held by another worker.

### 4.1. Autocommit and Explicit Transactions

Autocommit commits each standalone statement immediately upon completion. That breaks multi-step schedules inside a single transaction.

```sql
BEGIN;
-- Transaction operations
COMMIT;
```

Or end with `ROLLBACK`. Check driver defaults: some libraries enable autocommit by default, while others implicitly start a transaction on the first `SELECT`. Tests must know exactly when transactions begin and end.

## 5. Controlling Execution Order

Three common techniques exist.

**Manual control:** open two sessions, run numbered statements, and wait for the other session to finish or block on a lock. Easy to observe and ideal for learning or debugging.

**Barriers, latches, or events in a test runner:** every worker waits at a synchronization point before advancing; or one worker signals step completion so a controller unblocks the next worker. Ideal for automating schedules.

Logic example:

```text
Worker A: read balance -> signal A_READ -> wait ALLOW_A_WRITE
Worker B: read balance -> signal B_READ -> wait ALLOW_B_WRITE
Controller: wait for A_READ and B_READ
Controller: allow A to write and commit
Controller: confirm A_COMMITTED
Controller: allow B to write and commit
Controller: read final result
```

**Using locks as synchronization points:** one session intentionally blocks on a row lock held by the other session; after observing the wait state, the runner lets the lock holder commit or roll back. This tests real DBMS locking, though timeouts are essential to avoid hangs.

### 5.1. Why Not Use Sleep as a Barrier?

```sql
SELECT pg_sleep(2);
```

Helpful for demonstrating lock waits interactively, yet unreliable as a synchronization barrier. CI runners, OS schedulers, and DB load vary; sleeping never proves the other worker finished its step. Use barriers/events to synchronize steps accurately. Only use `sleep` when specifically testing wait durations or timeouts.

## 6. Reading and Setting Isolation Levels

PostgreSQL:

```sql
SHOW transaction_isolation;
SELECT current_setting('transaction_isolation');
```

Set isolation at transaction start:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;
-- Or:
BEGIN ISOLATION LEVEL REPEATABLE READ;
-- Or:
BEGIN ISOLATION LEVEL SERIALIZABLE;
```

Set isolation at the right moment, before the transaction runs operations that forbid switching isolation levels.

Common standard levels:

| Level | General Meaning |
| --- | --- |
| `READ UNCOMMITTED` | May read uncommitted data on DBMSs supporting dirty reads |
| `READ COMMITTED` | Reads only committed data at appropriate snapshot/statement boundaries |
| `REPEATABLE READ` | Repeated reads stay stable per DBMS semantics |
| `SERIALIZABLE` | Outcome equivalent to some valid serial execution; may abort/retry |

Identical isolation level names do not guarantee identical implementations. PostgreSQL, SQL Server, Oracle, and InnoDB use different snapshot and locking mechanisms.

## 7. Example — Lost Update from Writing Stale Values

Suppose an account balance is 100. Two requests want to withdraw 10 and 20. A naive app reads `balance`, computes the new balance in app code, and writes back an absolute number. Both can read 100 before either writes.

Reset:

```sql
UPDATE sql423.accounts
SET balance = 100.00
WHERE account_id = 1;
```

**Session A:**

```sql
BEGIN;
SELECT balance
FROM sql423.accounts
WHERE account_id = 1;
-- 100.00
```

**Session B:**

```sql
BEGIN;
SELECT balance
FROM sql423.accounts
WHERE account_id = 1;
-- 100.00
```

Let A write first:

```sql
UPDATE sql423.accounts
SET balance = 90.00
WHERE account_id = 1;
COMMIT;
```

Then B writes the value computed from its stale read:

```sql
UPDATE sql423.accounts
SET balance = 80.00
WHERE account_id = 1;
COMMIT;
```

Inspect:

```sql
SELECT balance
FROM sql423.accounts
WHERE account_id = 1;
```

The result is `80.00`. Since both withdrawals were valid, the right balance should be `70.00`. A's update was overwritten by B's stale value. This is an application-level lost update: B sent an absolute figure after A committed.

### 7.1. Fix: Atomic Update

Move the calculation into the `UPDATE` itself:

```sql
UPDATE sql423.accounts
SET balance = balance - 10.00
WHERE account_id = 1
  AND balance >= 10.00;
```

The other session:

```sql
UPDATE sql423.accounts
SET balance = balance - 20.00
WHERE account_id = 1
  AND balance >= 20.00;
```

PostgreSQL locks the row during update. When two updates contend, one waits; afterward the predicate is re-evaluated under `READ COMMITTED` semantics. Both subtractions apply sequentially on current values, yielding `70.00`.

Check affected rows or use `RETURNING`:

```sql
UPDATE sql423.accounts
SET balance = balance - 20.00
WHERE account_id = 1
  AND balance >= 20.00
RETURNING balance;
```

Zero returned rows means either the account does not exist or the business condition no longer holds; distinguish both cases per product requirements.

### 7.2. Fix: SELECT FOR UPDATE

When logic must read multiple fields before deciding, lock the row on read:

```sql
BEGIN;

SELECT balance
FROM sql423.accounts
WHERE account_id = 1
FOR UPDATE;

-- Compute and update within the same transaction.

COMMIT;
```

A second transaction running `SELECT FOR UPDATE` on the same row waits. Once A finishes, B proceeds and reads the updated row version per DBMS/isolation semantics.

### 7.3. Fix: Optimistic Locking with Version

```sql
UPDATE sql423.accounts
SET balance = 80.00,
    version = version + 1
WHERE account_id = 1
  AND version = 0
RETURNING balance, version;
```

If another transaction already incremented `version` from 0 to 1, the stale command updates zero rows. The application detects a conflict, re-reads, and retries or returns a conflict error. Optimistic locking fits low-contention workloads; keep transactions short and handle retries cleanly.

## 8. Example — Dirty Read

A dirty read happens when a transaction reads uncommitted changes written by another transaction. If the writer rolls back, the reader acted on values that never existed in committed data.

Conceptual schedule:

```text
A: BEGIN
A: UPDATE balance = 50
B: BEGIN
B: SELECT balance -> 50 (uncommitted)
A: ROLLBACK
B: acted on value 50 that never committed
```

In PostgreSQL, setting `READ UNCOMMITTED` behaves identically to `READ COMMITTED`; dirty reads do not happen.

**Session A:**

```sql
BEGIN;
UPDATE sql423.accounts
SET balance = 50
WHERE account_id = 1;
-- Not committed yet
```

**Session B:**

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;
SELECT balance
FROM sql423.accounts
WHERE account_id = 1;
-- Reads prior committed value, does not see uncommitted 50
COMMIT;
```

**Session A:**

```sql
ROLLBACK;
```

This test confirms PostgreSQL prevents dirty reads. SQL Server `READ UNCOMMITTED`/`NOLOCK` and certain MySQL configurations behave differently. Oracle does not provide `READ UNCOMMITTED` as a standard isolation level.

## 9. Example — Non-Repeatable Read

A non-repeatable read happens when the same transaction reads the same row twice and sees different committed values.

**Session A — READ COMMITTED:**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM sql423.accounts
WHERE account_id = 1;
-- Suppose 100
```

**Session B:**

```sql
BEGIN;
UPDATE sql423.accounts
SET balance = 125
WHERE account_id = 1;
COMMIT;
```

**Session A:**

```sql
SELECT balance
FROM sql423.accounts
WHERE account_id = 1;
-- Can see 125 in PostgreSQL READ COMMITTED
COMMIT;
```

In PostgreSQL `READ COMMITTED`, each statement takes a fresh snapshot. Therefore the second `SELECT` observes B's committed update.

### 9.1. Try REPEATABLE READ

Reset `balance`, repeat the schedule with A starting:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM sql423.accounts
WHERE account_id = 1;
```

B updates and commits as above. On A's second read, PostgreSQL `REPEATABLE READ` still sees the value from A's transaction snapshot. This does not make `REPEATABLE READ` immune to all anomalies; write skew is demonstrated below.

## 10. Example — Phantom Read

A phantom occurs when re-running a predicate query yields a changing set of matching rows due to another transaction's inserts, deletes, or updates.

**Session A — READ COMMITTED:**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT count(*)
FROM sql423.orders
WHERE status = 'PENDING';
-- 1
```

**Session B:**

```sql
BEGIN;
INSERT INTO sql423.orders(order_id, status, amount)
VALUES (3, 'PENDING', 75);
COMMIT;
```

**Session A:**

```sql
SELECT count(*)
FROM sql423.orders
WHERE status = 'PENDING';
-- 2 in PostgreSQL READ COMMITTED
COMMIT;
```

The newly committed matching row appears in the second query. PostgreSQL `REPEATABLE READ` holds a consistent transaction snapshot; `SERIALIZABLE` adds anomaly detection to guarantee serializable execution. DBMSs using range locks, gap locks, or snapshots exhibit phantom behavior differently.

## 11. Example — Write Skew: Each Transaction Modifies a Different Row

Business rule: **at least one doctor must always remain on call**. Initially both doctors are on call. Both transactions read `count = 2`; A takes doctor 1 off call, B takes doctor 2 off call. Because each updates a different row, there is no direct write-write conflict.

Reset:

```sql
UPDATE sql423.doctors SET on_call = TRUE;
```

**Session A:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT count(*) FROM sql423.doctors WHERE on_call = TRUE;
-- 2
```

**Session B:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT count(*) FROM sql423.doctors WHERE on_call = TRUE;
-- 2
```

After both have read:

**Session A:**

```sql
UPDATE sql423.doctors
SET on_call = FALSE
WHERE doctor_id = 1;
COMMIT;
```

**Session B:**

```sql
UPDATE sql423.doctors
SET on_call = FALSE
WHERE doctor_id = 2;
COMMIT;
```

In PostgreSQL `REPEATABLE READ` (snapshot isolation), both transactions commit because they modify disjoint rows. The result leaves nobody on call:

```sql
SELECT count(*) FROM sql423.doctors WHERE on_call = TRUE;
-- 0: invariant violated
```

### 11.1. Try SERIALIZABLE

Reset both doctors on call and re-run the schedule with both A and B at `SERIALIZABLE`. PostgreSQL Serializable Snapshot Isolation (SSI) detects the non-serializable dependency cycle and aborts one transaction, typically with `SQLSTATE` `40001` (serialization failure).

Never assume which transaction will be aborted. Applications must retry the entire transaction from the beginning upon serialization failures, with bounded retries and appropriate backoff.

## 12. Protecting Multi-Row Invariants

When a business rule spans multiple rows, locking only the row being edited may not suffice. Options:

1. **`SERIALIZABLE` + retry:** fits when transactions can retry cleanly and the DBMS provides true serializable semantics.
2. **Parent/guard row lock:** all participating transactions lock a shared representative row before reading the invariant.
3. **Advisory locks:** application-defined logical locks, provided all write paths obey the protocol.
4. **Data model redesign:** reduce the invariant to a single row/column enforceable via `CHECK`/`UNIQUE`/`FK`.
5. **Specialized constraints:** use exclusion/unique constraints when the rule is expressible that way.

Guard-row locking example:

```sql
BEGIN;

SELECT 1
FROM sql423.schedule_guard
WHERE guard_id = 1
FOR UPDATE;

-- Once lock is acquired, check on-call count
-- and only then update status.

COMMIT;
```

## 13. Example — Deadlock

A deadlock happens when two transactions each hold a lock needed by the other, forming a wait cycle. Use account rows 1 and 2.

**Session A:**

```sql
BEGIN;
UPDATE sql423.accounts
SET balance = balance - 1
WHERE account_id = 1;
-- A holds lock on row 1
```

**Session B:**

```sql
BEGIN;
UPDATE sql423.accounts
SET balance = balance - 1
WHERE account_id = 2;
-- B holds lock on row 2
```

**Session A:**

```sql
UPDATE sql423.accounts
SET balance = balance - 1
WHERE account_id = 2;
-- A waits on B's lock
```

While A is waiting, run in Session B:

```sql
UPDATE sql423.accounts
SET balance = balance - 1
WHERE account_id = 1;
-- B needs lock held by A: deadlock cycle created
```

PostgreSQL detects the deadlock and aborts one transaction as the victim, typically reporting `SQLSTATE` `40P01` (`deadlock_detected`). The surviving transaction proceeds once locks release.

**Never assume A or B is always the victim.** Victim selection depends on detection timing and system state. Tests should accept either transaction aborting, while asserting that the survivor finishes accurately and final data remains valid.

## 14. Reducing Deadlocks with Consistent Lock Ordering

A common deadlock prevention rule is locking rows in a consistent global order—such as ascending `account_id`.

When transferring between two accounts:

```sql
BEGIN;

SELECT account_id, balance
FROM sql423.accounts
WHERE account_id IN (1, 2)
ORDER BY account_id
FOR UPDATE;

-- Check balances and update both accounts inside the transaction.

COMMIT;
```

Both `1 → 2` and `2 → 1` transfers lock account 1 before account 2. This prevents cyclic waits caused by reversed lock order.

Additional practices:

- Keep transactions short.
- Never wait for user input or make network calls while holding locks.
- Update only the necessary row scope.
- Catch deadlocks and retry the full transaction when safe.
- Configure sensible timeouts.
- Maintain consistent table/row access order across all code paths.

You cannot eliminate deadlocks simply by adding timeouts. Timeouts cap wait duration; consistent lock ordering removes the root cause.

## 15. Lock Waits, NOWAIT, and SKIP LOCKED

One session locks a row:

**Session A:**

```sql
BEGIN;

SELECT *
FROM sql423.jobs
WHERE job_id = 1
FOR UPDATE;
```

**Session B:**

```sql
BEGIN;

SELECT *
FROM sql423.jobs
WHERE job_id = 1
FOR UPDATE NOWAIT;
```

In PostgreSQL, B does not wait; if the row has an incompatible lock, the command fails immediately with `SQLSTATE` `55P03` (`lock_not_available`). Roll back/finish B per error handling and continue.

With `SKIP LOCKED`:

```sql
SELECT *
FROM sql423.jobs
WHERE status = 'READY'
ORDER BY job_id
FOR UPDATE SKIP LOCKED
LIMIT 1;
```

If the first job is locked by another worker, the current session skips it and picks the next `READY` job.

`SKIP LOCKED` fits job queues, yet its output is **not a complete, consistent snapshot of all rows**. It deliberately skips locked rows; never use it for reports requiring every matching record.

## 16. Testing Queue Workers with Multiple Connections

A job-claiming pattern in PostgreSQL:

```sql
BEGIN;

WITH next_job AS (
    SELECT job_id
    FROM sql423.jobs
    WHERE status = 'READY'
    ORDER BY job_id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE sql423.jobs AS j
SET status = 'RUNNING',
    claimed_by = 'worker-A',
    claimed_at = clock_timestamp()
FROM next_job AS n
WHERE j.job_id = n.job_id
RETURNING j.*;

COMMIT;
```

Two workers run this statement over two separate connections:

- Worker A locks and claims one job.
- Worker B skips the job locked by A and claims another.
- After commit, each job is claimed by at most one active worker under this protocol.

To test, verify both connections have different backend PIDs; both workers run claim simultaneously in a synchronized schedule; the same `job_id` is never returned to both; status becomes `RUNNING` with accurate `claimed_by`; and leases/recovery handle workers crashing after claiming.

`SKIP LOCKED` alone does not solve job retries, lease expiration, or exactly-once side effects. It only prevents workers from blocking on already-locked rows.

## 17. Testing Optimistic Locking with Versions

Use a `version` column on `accounts`. Two clients both read:

```sql
SELECT balance, version
FROM sql423.accounts
WHERE account_id = 1;
-- Example: 100.00, version 0
```

Both compute new balances, yet only one updates the old version:

```sql
UPDATE sql423.accounts
SET balance = 90.00,
    version = version + 1
WHERE account_id = 1
  AND version = 0
RETURNING balance, version;
```

The second transaction attempts to update with `version = 0`:

```sql
UPDATE sql423.accounts
SET balance = 80.00,
    version = version + 1
WHERE account_id = 1
  AND version = 0
RETURNING balance, version;
```

The second returns 0 rows because the current version has already changed. The application must treat this as a conflict, re-read, and either retry or return a conflict error.

Do not treat "the `UPDATE` threw no error" as success; inspect row count / `RETURNING`.

## 18. Testing Lock Timeouts

Set lock wait limits so tests never hang indefinitely:

```sql
SET lock_timeout = '2s';
SET statement_timeout = '5s';
```

`lock_timeout` caps how long a statement waits for a lock; `statement_timeout` caps total statement duration. They serve distinct purposes.

In PostgreSQL, a lock timeout raises `SQLSTATE` `55P03`; a statement timeout raises `57014` (`query_canceled`). Tests should distinguish expected timeouts from unexpected errors.

Apply timeouts in isolated test sessions. Never copy timeout settings blindly into production pools without understanding workload impact.

## 19. Observing Waiting Sessions in PostgreSQL

Inspect backend activity:

```sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids,
    query
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY pid;
```

Useful fields:

- `pid`: backend process ID.
- `state`: `active`, `idle`, `idle in transaction`, etc.
- `wait_event_type`: wait category, such as `Lock`.
- `wait_event`: specific wait detail.
- `pg_blocking_pids(pid)`: PIDs currently blocking that backend.
- `query`: current or most recent query depending on state.

To inspect locks:

```sql
SELECT
    pid,
    locktype,
    relation::regclass AS relation_name,
    mode,
    granted
FROM pg_locks
WHERE pid IN (
    SELECT pid
    FROM pg_stat_activity
    WHERE datname = current_database()
)
ORDER BY pid, granted, locktype;
```

`granted = false` indicates a waiting lock request. `pg_locks` includes non-relation locks where `relation` can be NULL.

Do not assume every lock indicates a problem. PostgreSQL uses many routine internal locks. Correlate PID, query, wait event, and blocking PIDs to identify the true blocking chain.

## 20. Logging Order and Timestamps

When debugging concurrency, application-only timestamps are often insufficient. Log at minimum:

- Test case ID / run ID.
- Connection label (`A`/`B`/`worker-1`).
- Backend PID or session ID.
- Transaction begin / commit / rollback.
- Schedule step name.
- Statement start/end timestamps.
- `SQLSTATE` / vendor error code.
- Rows read/written and version if applicable.

Never dump sensitive values or full customer account data into debug logs. Logging synthetic test account IDs, transaction IDs, and state is sufficient.

In PostgreSQL, `application_name` helps identify sessions:

```sql
SET application_name = 'sql423-session-A';
SHOW application_name;
```

Give Session B a distinct name. When querying `pg_stat_activity`, the test runner easily identifies each backend.

## 21. Testing with Two Terminals: A Repeatable Runbook

Document manual scenarios as repeatable steps:

1. Reset data with zero leftover open transactions.
2. Open Sessions A and B; record PIDs and isolation levels.
3. Set lock and statement timeouts.
4. Run step A1.
5. Run step B1.
6. Run step A2 and note whether it blocks.
7. Run step B2 to trigger blocking or release.
8. Commit/roll back according to schedule.
9. Query final state from a third connection or after all transactions end.
10. Record expected outcome, actual outcome, and errors.

Never try to simulate two transactions using one sequential script unless the script keeps two sessions open concurrently.

## 22. Automating with Two Connections and a Barrier

A test runner can open two separate connections and synchronize them with a barrier/event. Python example with `psycopg` 3:

```python
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import psycopg

DSN = "dbname=testdb user=test_user host=localhost"
both_have_read = Barrier(2)

def stale_withdraw(amount):
    # Each call creates an independent physical connection.
    with psycopg.connect(DSN) as conn:
        with conn.transaction():
            old_balance = conn.execute(
                """
                SELECT balance
                FROM sql423.accounts
                WHERE account_id = 1
                """
            ).fetchone()[0]

            # Allow writing only after both have read.
            both_have_read.wait(timeout=5)

            conn.execute(
                """
                UPDATE sql423.accounts
                SET balance = %s
                WHERE account_id = 1
                """,
                (old_balance - amount,)
            )

with ThreadPoolExecutor(max_workers=2) as pool:
    f1 = pool.submit(stale_withdraw, 10)
    f2 = pool.submit(stale_withdraw, 20)
    f1.result(timeout=10)
    f2.result(timeout=10)
```

After resetting balance to 100, both workers read the same old balance before either writes. The final balance becomes one of the stale values (90 or 80) depending on update order, rather than the cumulative 70.

This illustrates barrier usage. Production test suites must handle timeouts, broken barriers, worker exceptions, and explicit rollbacks. Isolate fixtures per test so concurrent test suites do not collide on the same rows.

### 22.1. Testing Atomic Updates

Replace the `SELECT`/compute/write sequence with a single statement:

```python
conn.execute(
    """
    UPDATE sql423.accounts
    SET balance = balance - %s
    WHERE account_id = 1
      AND balance >= %s
    """,
    (amount, amount)
)
```

When both transactions execute concurrently, the database serializes row updates. Tests verify total deducted amount, affected row counts, and the `CHECK` constraint. If a withdrawal lacks sufficient balance, zero rows are updated.

## 23. What Must the Test Runner Assert?

A strong concurrency test asserts more than just the final row value:

| Assertion Type | Example |
| --- | --- |
| Connection identity | PID A differs from PID B |
| Isolation | Session is running `READ COMMITTED` vs. `SERIALIZABLE` |
| Visibility | Does A see B's uncommitted writes? |
| Lock wait | Did B block on A? |
| Ordering | Did B proceed only after A signaled its step? |
| Row count | Did `UPDATE` modify exactly one row? |
| Error code | Did `40001`, `40P01`, or lock timeout fire as expected? |
| Final invariant | Balance non-negative, at least one doctor on call |
| Idempotency | Job was not claimed twice |
| Retry | Retrying the full transaction caused no duplicate side effects? |

Document which assertions are mandatory and which vary by DBMS/version. Never assert a single fixed deadlock victim when victim choice is non-deterministic.

## 24. Retrying Transactions: Which Errors Should Retry?

Common PostgreSQL concurrency errors:

| `SQLSTATE` | Meaning | Typical Handling |
| --- | --- | --- |
| `40001` | Serialization failure | Roll back and retry entire transaction |
| `40P01` | Deadlock detected | Roll back; may retry transaction |
| `55P03` | Lock not available | Handle `NOWAIT`/lock timeout per policy |
| `57014` | Query canceled / statement timeout | Investigate cause; do not retry blindly |

Retries must re-run **the entire transaction from the start**, because earlier reads and decisions may no longer be valid. Never retry only the final statement.

Retries need bounded attempt limits, jittered backoff where appropriate, filtering to transient retryable errors only, no unconditional repetition of external side effects, and idempotency keys / outbox tables when transactions send messages, process payments, or call external APIs.

## 25. External Side Effects and Transaction Retries

Suppose a transaction updates an order and sends an email right before committing. If the commit fails with a serialization error, retrying the transaction could send the email twice.

Never place non-idempotent external side effects inside a retryable transaction carelessly. Use the **transactional outbox** pattern:

1. Inside the transaction, update business state and insert an outbox event.
2. Commit.
3. A separate worker reads the outbox and dispatches the message.
4. The worker tracks completion using keys/idempotency.
5. Message delivery retries must be handled idempotently by the consumer or provider.
## 26. Creating a Guard Row to Serialize Invariants

The example in Section 12 uses `schedule_guard` as a representative lock row. Create the table and guard row before running the scenario:

```sql
CREATE TABLE sql423.schedule_guard (
    guard_id INTEGER PRIMARY KEY,
    description TEXT NOT NULL
);

INSERT INTO sql423.schedule_guard(guard_id, description)
VALUES (1, 'On-call roster invariant');
```

Every transaction that can change the on-call roster must lock that same guard row before counting and updating:

```sql
BEGIN;

SELECT guard_id
FROM sql423.schedule_guard
WHERE guard_id = 1
FOR UPDATE;

SELECT count(*)
FROM sql423.doctors
WHERE on_call = TRUE;

-- Only update if the invariant still holds.

COMMIT;
```

The second transaction blocks on the guard lock; only after the first commits does it inspect the invariant on fresh data. This works only if every write path obeys the exact same protocol. Consider `SERIALIZABLE` or schema constraints if better suited to your model.

## 27. SQL Server: Locking, RCSI, and SNAPSHOT

SQL Server has notable differences:

- Default `READ COMMITTED` uses locking reads or row-versioning depending on database options.
- `READ_COMMITTED_SNAPSHOT` (RCSI) makes `READ COMMITTED` read statement-level versions instead of holding shared locks traditionally.
- `SNAPSHOT` isolation requires `ALLOW_SNAPSHOT_ISOLATION` enabled.
- `SERIALIZABLE` uses key-range locks to protect query ranges where appropriate.
- `READ UNCOMMITTED`/`NOLOCK` can read uncommitted data and observe inconsistent state.

Inspect database options:

```sql
SELECT
    name,
    is_read_committed_snapshot_on,
    snapshot_isolation_state_desc
FROM sys.databases
WHERE name = DB_NAME();
```

Set isolation:

```sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
BEGIN TRANSACTION;

SELECT *
FROM dbo.Orders
WHERE Status = 'PENDING';

COMMIT TRANSACTION;
```

Never assume SQL Server `READ COMMITTED` shares identical lock/snapshot behavior with PostgreSQL `READ COMMITTED`. Record actual database options and isolation levels in test reports.

## 28. SQL Server: Inspecting Locks and Deadlocks

Useful DMVs:

```sql
SELECT
    session_id,
    status,
    command,
    wait_type,
    wait_time,
    blocking_session_id
FROM sys.dm_exec_requests
WHERE database_id = DB_ID();
```

Inspect locks:

```sql
SELECT
    request_session_id,
    resource_type,
    request_mode,
    request_status
FROM sys.dm_tran_locks;
```

Deadlock victims typically receive error `1205`. SQL Server captures deadlock graphs via Extended Events/`system_health` depending on configuration. Save the graph to identify contended resources and lock order rather than merely raising timeouts and ignoring the root cause.

When using RCSI/`SNAPSHOT`, monitor version store usage and workload overhead—snapshots are not free in storage or cleanup.

## 29. Oracle: Read Consistency and Transaction Isolation

Oracle defaults to `READ COMMITTED` with statement-level read consistency: a `SELECT` sees data consistent as of the instant the statement began. Later `SELECT`s in the same transaction can see newer commits.

Oracle `SERIALIZABLE` provides transaction-level consistency; transactions can fail with `ORA-08177` when concurrent changes prevent serialization.

Oracle does not provide `READ UNCOMMITTED` as a standard isolation level. Ordinary non-locking reads do not block writers the way lock-based systems do; Oracle uses undo segments to reconstruct consistent versions.

Example:

```sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT balance
FROM accounts
WHERE account_id = 1;

-- Subsequent transaction operations

COMMIT;
```

Locking a row:

```sql
SELECT *
FROM accounts
WHERE account_id = 1
FOR UPDATE;
```

Tests should log ORA codes, isolation levels, snapshot timing, and `SELECT FOR UPDATE` behavior. Never transfer conclusions verbatim from PostgreSQL to Oracle just because isolation level names match.

## 30. MySQL/MariaDB InnoDB: Consistent Reads and Locking Reads

InnoDB typically defaults to `REPEATABLE READ` in MySQL. Distinguish:

- **Consistent nonlocking read:** MVCC snapshot read.
- **Locking read:** `SELECT ... FOR UPDATE` or `FOR SHARE`, reading under lock/current-read semantics.
- **Gap/next-key locks:** can lock index ranges to block matching inserts under certain isolation levels and plans.
- **`READ COMMITTED`:** fresh snapshot per consistent read, with different gap-locking behavior than `REPEATABLE READ`.

Example:

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT *
FROM orders
WHERE status = 'PENDING';

COMMIT;
```

Locking read:

```sql
START TRANSACTION;

SELECT *
FROM orders
WHERE order_id = 10
FOR UPDATE;

COMMIT;
```

Never assume plain `SELECT` and `SELECT FOR UPDATE` read the same snapshot or follow identical semantics in every scenario. Phantom tests must specify isolation level, indexes, predicates, and read type.

MySQL InnoDB deadlocks typically return error `1213`; lock wait timeouts typically return `1205`. Applications must roll back cleanly and retry per policy. MariaDB shares much of this behavior, though version, storage engine, and configuration must be verified.

## 31. SQLite: Concurrency Differs from Server DBMSs

SQLite typically operates on a database file with a single-writer model: multiple readers can run concurrently, while only one writer runs at a time. WAL mode lets readers keep reading while a writer writes to the WAL, yet does not turn SQLite into a parallel multi-writer engine like PostgreSQL.

```sql
PRAGMA journal_mode = WAL;
```

Start a write transaction upfront:

```sql
BEGIN IMMEDIATE;

UPDATE accounts
SET balance = balance - 10
WHERE account_id = 1;

COMMIT;
```

`BEGIN IMMEDIATE` acquires the write lock immediately, surfacing writer contention at the start of the transaction. If the lock cannot be acquired, the app receives `SQLITE_BUSY` or a related error depending on busy timeouts.

When testing SQLite, open multiple connections to the same file database—do not open two independent `:memory:` databases and expect them to share data. With `:memory:`, each connection gets its own private database unless configured specifically via URI/shared-cache. That is a common test setup mistake.

SQLite excels for many embedded workloads, yet never extrapolate SQLite concurrency results to predict how PostgreSQL or SQL Server handles locks.

## 32. Cross-DBMS Difference Matrix

| Topic | PostgreSQL | SQL Server | Oracle | MySQL/MariaDB InnoDB | SQLite |
| --- | --- | --- | --- | --- | --- |
| Read snapshot | Statement-level in `READ COMMITTED` | Locking or RCSI per DB option | Statement-level consistency | MVCC consistent read | Per transaction/journal mode |
| Dirty read | No; `READ UNCOMMITTED` acts as `READ COMMITTED` | Possible with `READ UNCOMMITTED`/`NOLOCK` | Not supported normally | Possible with `READ UNCOMMITTED` per engine | Not a supported mode |
| Serializable | SSI, can abort with `40001` | Range locks / locking | Serializable, can raise `ORA-08177` | Locking / gap / next-key per engine | Writer serialization and file locking |
| Deadlock code | `40P01` | `1205` | `ORA-00060` | `1213` (InnoDB) | Typically `SQLITE_BUSY`/locked |
| Skip locked | `FOR UPDATE SKIP LOCKED` | `READPAST` in certain queue patterns | `FOR UPDATE SKIP LOCKED` | `SKIP LOCKED` in supporting versions | No general equivalent |
| Lock observation | `pg_locks`, `pg_stat_activity` | DMVs, Extended Events | `V$` views / ASH per privileges | `performance_schema` | Busy timeout / app logs |

This is a conceptual map. Versions, storage engines, database options, and transaction settings alter behavior. When migrating, port both test scenarios and expected behaviors—not merely SQL syntax.

## 33. Designing a Repeatable Concurrency Test Suite

Each test case should specify:

- Initial fixture.
- Number of connections.
- Isolation level of each transaction.
- Step-by-step schedule.
- Barriers/events at synchronization points.
- Maximum timeout.
- Expected intermediate visibility.
- Expected errors / `SQLSTATE`.
- Final state and invariants.
- Fixture reset procedure.

Example lost-update test spec:

```text
Fixture: account 1 balance = 100
Connections: A, B
Isolation: READ COMMITTED
Schedule:
  1. A reads 100
  2. B reads 100
  3. A writes 90 and commits
  4. B writes stale 80 and commits
Assertion:
  final balance = 80 (reproduces bug)
Corrected implementation:
  atomic decrement by 10 and 20
Assertion:
  final balance = 70
```

Asserting the wrong value in a bug-reproduction test makes sense when proving the bug exists. After fixing, the regression test must assert the valid invariant.

## 34. Isolating Data Between Tests

Concurrency tests become noisy if parallel tests touch the same rows. Options:

1. Dedicated database/schema per test worker.
2. Unique `test_id` to isolate accounts/orders per test.
3. Reset fixtures only after confirming all prior transactions finished.
4. Transaction rollback for simple tests, keeping in mind two independent connections do not share a parent connection's rollback.
5. Run tests sequentially when they intentionally contend on the same fixture.
6. Clean up in `finally`/teardown so zero dangling locks remain.

Never let a test exit early leaving a connection `idle in transaction`. That is a prime cause of lock waits and flaky tests.

## 35. Distinguishing Real Race Conditions from Broken Tests

When a concurrency test fails, verify:

- Are there genuinely two separate backend connections?
- Were both transactions genuinely active simultaneously?
- Did autocommit silently commit too early?
- Did a connection pool reuse a connection?
- Was the barrier placed right after the read/write step?
- Did the test wait on the right signal?
- Did a timeout cancel a statement before the schedule finished?
- Did another test mutate the fixture?
- Does the expected behavior match the actual isolation level and DBMS/version?

A test without schedule control can fail from a real race condition or simply because the runner scheduled steps differently than assumed. Logging PIDs, steps, and barriers separates the two.

## 36. Deterministic Tests vs. Stress Tests

**Deterministic tests** deliberately construct a specific schedule to reproduce an anomaly or lock conflict. They are easy to debug and ideal for regressions.

**Stress tests** run many workers, iterations, and varying schedules to uncover rare bugs, deadlocks, throughput limits, or contention. They complement deterministic tests yet are hard to reproduce without logging seeds, schedules, and traces.

Sound workflow:

1. Use a deterministic test to prove the bug.
2. Fix the logic and add a deterministic regression test.
3. Run stress tests under representative workloads.
4. Capture seeds and schedules on failure.
5. Minimize the failing schedule into a new deterministic test.

Never replace deterministic schedule tests with thousands of unrepeatable random loops.

## 37. Timeouts and Cleanup When Tests Hang

Set timeouts at multiple layers:

- Barrier wait timeout in the test runner.
- Query/statement timeout.
- Lock timeout where supported by the DBMS.
- Overall test-case timeout.
- Pool connection acquisition timeout.

When a test times out:

1. Stop issuing new commands.
2. Cancel running statements where appropriate.
3. Roll back transactions.
4. Close connections.
5. Confirm backends are no longer active or `idle in transaction`.
6. Collect logs/lock snapshots before resetting fixtures if needed.

Never kill sessions blindly as a first step without verifying ownership. In shared environments, killing someone else's session causes data loss.

## 38. Testing Invariants and Edge Cases

Beyond classic anomalies, test:

- Two requests creating the same unique key simultaneously.
- Two workers claiming the same job simultaneously.
- Two transactions transferring funds in opposite directions.
- One transaction deleting a row while another updates it.
- Updating a row so it enters or leaves another transaction's scan predicate.
- Aggregate quota exceeded when two transactions read the same stale sum.
- Whether retrying after a deadlock creates duplicate transactions.
- Rolling back a transaction after writing to an outbox table.
- A transaction timing out mid-flight.
- Client disconnecting right after commit and retrying the request.

Every scenario must state its invariant: total balance conserved, non-negative balance, at most one active claimant per job, at least one doctor on call, or no duplicate business keys.

## 39. Practice Exercises

Exercises use the `sql423` schema. Run each scenario in a learning database, open two independent sessions, and reset data before starting.

### Exercise 1 — Verify Connections

Open two PostgreSQL sessions and query `pg_backend_pid()`. Why must the two PIDs differ? What goes wrong if two threads share a single connection object?

### Exercise 2 — Reproduce Lost Update

Execute the schedule: A reads 100, B reads 100, A writes 90 and commits, B writes 80 and commits. What is the final balance? With withdrawals of 10 and 20, what should the right balance be?

### Exercise 3 — Atomic Update

Write two SQL `UPDATE` statements deducting 10 and 20 directly in SQL, each checking sufficient balance. Why does this avoid using stale application-computed values?

### Exercise 4 — SELECT FOR UPDATE

Have A lock account 1 with `SELECT FOR UPDATE`. Have B also run `SELECT FOR UPDATE` on that row. What does B do while A's transaction remains open? What should you inspect to confirm?

### Exercise 5 — Dirty Read

In PostgreSQL, set B to `READ UNCOMMITTED`, have A update without committing. Does B see the uncommitted value? Why or why not?

### Exercise 6 — Non-Repeatable Read

A (`READ COMMITTED`) reads balance, B updates and commits, A reads again. Can the result change? Repeat with `REPEATABLE READ`.

### Exercise 7 — Phantom

A counts `PENDING` orders, B inserts a `PENDING` order and commits, A counts again. What is the expected behavior in PostgreSQL `READ COMMITTED`?

### Exercise 8 — Write Skew

Both doctors are on call. A and B both read `count = 2` under `REPEATABLE READ`, then each sets a different doctor off call. Why can both commit? What changes under `SERIALIZABLE`?

### Exercise 9 — Deadlock

Create a schedule where A locks account 1, B locks account 2, A requests account 2, and B requests account 1. Which `SQLSTATE` typically reports deadlocks in PostgreSQL? Can you predict which transaction gets aborted?

### Exercise 10 — NOWAIT and SKIP LOCKED

A locks the first job. B runs `SELECT FOR UPDATE NOWAIT`, then tries `SKIP LOCKED`. How do the two modes differ?

### Exercise 11 — Queue Worker

Write a statement claiming one `READY` job using a CTE, `FOR UPDATE SKIP LOCKED`, `UPDATE` status to `RUNNING`, and `RETURNING` the job. Can two concurrent workers claim the same job under this protocol?

### Exercise 12 — Optimistic Locking

Two clients both read `version = 0`. Write an `UPDATE` requiring `version = 0` and incrementing `version`. How does the second client detect the conflict?

### Exercise 13 — Barriers

Explain how a barrier ensures both workers finish reading before either writes. Why can't `sleep(1)` replace a barrier?

### Exercise 14 — Retries

When catching `SQLSTATE` `40001` or `40P01`, why must you retry the entire transaction rather than just the last statement? How should email side effects be handled?

### Exercise 15 — Observing Locks

Write a query using `pg_stat_activity` and `pg_blocking_pids` to identify waiting backends and the backends blocking them.

### Exercise 16 — Switching DBMSs

List differences to review when running phantom or snapshot tests across PostgreSQL, SQL Server RCSI/`SNAPSHOT`, Oracle `READ COMMITTED`, MySQL InnoDB `REPEATABLE READ`, and SQLite.

### Exercise 17 — Testing Idempotency

A client submits a funds transfer, the database commits, yet the connection drops before the client gets the response. If the client retries, what design prevents transferring money twice?

### Exercise 18 — Test Fixtures

Why must you never reset `accounts` while a test transaction is still open? State how to isolate fixtures so multiple tests do not contend on shared data.

## 40. Solution Hints

**Exercise 1.** Two independent sessions must have distinct backend PIDs. Sharing a connection mixes transaction/session state; drivers may serialize calls or forbid concurrent use.

**Exercise 2.** Final balance is `80.00` because B overwrote with a stale value; the right balance for two valid withdrawals is `70.00`.

**Exercise 3.**

```sql
UPDATE sql423.accounts
SET balance = balance - 10
WHERE account_id = 1 AND balance >= 10;

UPDATE sql423.accounts
SET balance = balance - 20
WHERE account_id = 1 AND balance >= 20;
```

The database applies the subtraction to the current row value and serializes conflicting updates.

**Exercise 4.** B blocks on the row lock until A commits, rolls back, or times out. Inspect PID, `wait_event_type`, `pg_blocking_pids`, and `granted` in `pg_locks`.

**Exercise 5.** No. PostgreSQL treats `READ UNCOMMITTED` identically to `READ COMMITTED`, so B never sees uncommitted data.

**Exercise 6.** `READ COMMITTED` sees B's committed value on the second `SELECT`. `REPEATABLE READ` holds the transaction snapshot and still sees the old value.

**Exercise 7.** A's second `SELECT` can count the newly inserted row because each `READ COMMITTED` statement uses a fresh snapshot.

**Exercise 8.** Snapshot isolation sees no write-write conflict because A and B modify different rows. `SERIALIZABLE` detects the non-serializable dependency cycle and can abort one transaction with `40001`.

**Exercise 9.** PostgreSQL typically raises `40P01`. You cannot predict whether A or B will be the victim; handle both outcomes.

**Exercise 10.** `NOWAIT` errors immediately if the row is locked; `SKIP LOCKED` skips locked rows and moves on to other available rows.

**Exercise 11.**

```sql
WITH next_job AS (
    SELECT job_id
    FROM sql423.jobs
    WHERE status = 'READY'
    ORDER BY job_id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE sql423.jobs AS j
SET status = 'RUNNING',
    claimed_by = 'worker-A',
    claimed_at = clock_timestamp()
FROM next_job AS n
WHERE j.job_id = n.job_id
RETURNING j.*;
```

Under proper transactions and claiming protocol, two workers will not claim the same locked row. Add leases/recovery in case a worker crashes after claiming.

**Exercise 12.** `UPDATE` with `WHERE version = 0` and `version = version + 1`. If `RETURNING` returns zero rows or affected row count is 0, `version` changed and the client hit a conflict.

**Exercise 13.** A barrier lets workers proceed only once both reach the sync point. `sleep` only delays for an estimated duration without confirming the other worker completed its step.

**Exercise 14.** Prior reads and predicates may no longer hold; re-run from the beginning. Emails and external side effects should go through a transactional outbox and idempotent consumers.

**Exercise 15.**

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids,
    query
FROM pg_stat_activity
WHERE datname = current_database();
```

**Exercise 16.** PostgreSQL `READ COMMITTED` snapshots per statement, RR per transaction, SSI for `SERIALIZABLE`; SQL Server depends on RCSI/`SNAPSHOT` options and range locks; Oracle uses statement consistency and `ORA-08177`; InnoDB RR has consistent reads and next-key/gap locks; SQLite uses single-writer file/WAL locking.

**Exercise 17.** Use a unique idempotency key / transaction ID, store the request outcome inside the same transaction, and return the cached outcome on retries with the same key. Never rely solely on client timeouts.

**Exercise 18.** Resetting can block on locks, alter data another transaction is reading, or corrupt test outcomes. Use isolated schemas/databases, key fixtures by test ID, or serialize contending tests intentionally; tear down only after all connections commit/roll back and close.

## 41. Cleaning Up Lab Data

Once finished, verify schema `sql423` contains only objects created for this lesson. In a test database, clean up with:

```sql
DROP SCHEMA sql423 CASCADE;
```

This deletes tables and dependent objects inside the schema. Never run it on a shared or production schema without checking dependencies.

## 42. Conclusion

Testing concurrent transactions requires **multiple independent physical connections**, each maintaining its own transaction and session state. Controlled schedules using barriers, latches, or manual steps reproduce exact sequences of reads, writes, lock waits, commits, and rollbacks. Always confirm PIDs, isolation levels, autocommit settings, and timeouts before drawing conclusions about DBMS behavior.

Key scenarios include lost updates, dirty reads, non-repeatable reads, phantoms, write skew, deadlocks, and lock waits. Every DBMS has distinct semantics: PostgreSQL uses statement/transaction snapshots and SSI; SQL Server relies on locking, RCSI, and `SNAPSHOT`; Oracle uses read consistency; InnoDB pairs MVCC with gap/next-key locks; SQLite uses a single-writer model. Therefore expected results must always be tied to the exact engine, version, isolation level, and configuration.

A reliable test asserts **execution order, visibility, lock waits, error codes, row counts, and final invariants**. Use constraints to guard data, atomic updates or row locks for contention, versions for stale writes, `SERIALIZABLE` when invariants require serializability, and full-transaction retries on retryable database errors. For external side effects, use idempotency and a transactional outbox. **Concurrency cannot be verified from a single incidental final result; you must control and record the exact execution schedule that produced it.**
