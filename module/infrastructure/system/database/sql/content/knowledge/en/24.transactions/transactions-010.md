# NOWAIT, SKIP LOCKED, and Result-Set Semantics

In multi-user applications, two transactions sometimes try to process the same row at the same time. For example, two workers both look for "the highest-priority pending job" in a queue table; or two employees try to edit the same order. If both read and modify without coordination, the system can double-process jobs, overwrite changes, or wait excessively on locks.

Relational DBMSs provide **transaction locks** to coordinate concurrent access. For row-locking queries, two critical options are:

- **`NOWAIT`**: if the row lock cannot be acquired immediately because another transaction holds a conflicting lock, **throw an error instead of waiting**.
- **`SKIP LOCKED`**: upon encountering a row with a conflicting lock, **skip that row and keep looking for other lockable rows**.

These two options change both **how a query reacts under contention** and, crucially, **the meaning of its result set**. A `SKIP LOCKED` query returning 0 rows **does not prove** the table has no matching rows left; those rows may simply be locked by other workers. Conversely, a `NOWAIT` query **raises a lock error**, rather than returning "no data found."

This lesson places these techniques in the context of **SQL Transactions**, explaining them with PostgreSQL examples using two independent connections, and then comparing MySQL, Oracle, SQL Server, and SQLite. We also build the pattern for **atomically claiming a job from a queue**, analyzing fairness, timeouts, transactions, concurrency errors, and how to interpret returned row counts.

> Statements using `BEGIN`, `SELECT ... FOR UPDATE`, and `UPDATE` should be practiced in a test database. To observe lock contention, you need **two independent connections** to the same database. A single SQL window running statements sequentially cannot simulate two concurrent transactions holding locks against each other.

## 1. What Is Row Locking Inside a Transaction?

A transaction may need to protect a row from being modified or deleted by another transaction while it decides what action to take. In PostgreSQL, `SELECT ... FOR UPDATE` requests a **row lock on selected rows** to prevent incompatible concurrent operations until the transaction releases its locks.

Example:

```sql
BEGIN;

SELECT job_id, state, priority
FROM job_queue
WHERE job_id = 101
FOR UPDATE;

-- Transaction remains open: row 101's lock is not yet released.

COMMIT;
```

If another transaction also requests a conflicting lock on row 101 between `BEGIN` and `COMMIT`, it has to **wait**. Locks are normally released when the transaction **`COMMIT`s or `ROLLBACK`s**. In certain situations, rolling back to a savepoint can also release locks acquired after that savepoint, per DBMS rules.

### 1.1. Distinguishing Row Locking from Reading Data

In PostgreSQL under MVCC, an ordinary `SELECT` query normally **reads the committed version** of a row even while another transaction holds a lock to update it. However:

```sql
SELECT ...
FROM job_queue
WHERE job_id = 101
FOR UPDATE;
```

does more than read: it also tries to **acquire a lock on the row**, so it can block. Two `SELECT` queries returning the exact same columns have **different concurrency semantics**.

### 1.2. FOR UPDATE Is Not an Update Operation

`SELECT ... FOR UPDATE` **does not modify `state` or `quantity` by itself**. It acquires a lock so the transaction can decide what to do next. To change a job's status, you still need an `UPDATE`.

Never hold locks for a long time just to "mark a job as currently running." Row locks are **transient transaction state**; after `COMMIT` or `ROLLBACK`, locks are gone. To record **durable job ownership**, store a status column or lease in the table.

### 1.3. Three Choices When Encountering a Locked Row

Suppose transaction A holds an exclusive row lock on row 101, and transaction B tries to read and lock that row:

| Transaction B's Query | When Row 101 Holds a Conflicting Lock | Key Takeaway |
|---|---|---|
| `FOR UPDATE` | Typically **waits** until lock is acquired or canceled/timed out | Waiting does not automatically mean deadlock |
| `FOR UPDATE NOWAIT` | **Errors immediately** when row lock is unavailable | Contention error, not "row does not exist" |
| `FOR UPDATE SKIP LOCKED` | **Skips locked row**, finds other eligible rows if available | Result set may omit rows matching `WHERE` |

In PostgreSQL, `NOWAIT` and `SKIP LOCKED` are **mutually exclusive in the same locking clause**. Never write `FOR UPDATE NOWAIT SKIP LOCKED`.

## 2. Queue Dataset for Hands-On Practice

Primary examples use PostgreSQL. Create a new table in your practice database:

```sql
CREATE TABLE job_queue (
    job_id INTEGER PRIMARY KEY,
    job_type TEXT NOT NULL,
    payload TEXT NOT NULL,
    state TEXT NOT NULL
        CHECK (state IN ('PENDING', 'RUNNING', 'DONE', 'FAILED')),
    priority INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    worker_id TEXT,
    claimed_at TIMESTAMPTZ,
    lease_until TIMESTAMPTZ,
    finished_at TIMESTAMPTZ
);
```

Important columns:

- `job_id`: unique primary key of each job.
- `state`: `PENDING` waiting; `RUNNING` claimed; `DONE` completed; `FAILED` failed per application rules.
- `priority`: higher numbers take precedence.
- `created_at`: creation timestamp, used to prefer older jobs on equal priority.
- `attempts`: claim count; supports retries and fencing checks.
- `worker_id`, `claimed_at`, `lease_until`: claiming worker details and lease expiration.
- `payload`: job details. In real systems, this often holds record IDs rather than raw sensitive payloads.

### 2.1. Sample Data

```sql
INSERT INTO job_queue
    (job_id, job_type, payload, state, priority, created_at,
     attempts, worker_id, claimed_at, lease_until, finished_at)
VALUES
    (101, 'EMAIL',   'send welcome A',  'PENDING', 100,
     TIMESTAMPTZ '2025-10-01 08:00:00+00', 0, NULL, NULL, NULL, NULL),
    (102, 'EMAIL',   'send welcome B',  'PENDING', 90,
     TIMESTAMPTZ '2025-10-01 08:01:00+00', 0, NULL, NULL, NULL, NULL),
    (103, 'REPORT',  'daily report',    'PENDING', 90,
     TIMESTAMPTZ '2025-10-01 08:02:00+00', 0, NULL, NULL, NULL, NULL),
    (104, 'INVOICE', 'generate invoice','PENDING', 80,
     TIMESTAMPTZ '2025-10-01 08:03:00+00', 0, NULL, NULL, NULL, NULL),
    (105, 'EMAIL',   'send reminder',   'RUNNING', 70,
     TIMESTAMPTZ '2025-10-01 08:04:00+00', 1, 'worker-old',
     TIMESTAMPTZ '2025-10-01 08:05:00+00',
     TIMESTAMPTZ '2025-10-01 08:10:00+00', NULL),
    (106, 'REPORT',  'weekly report',   'DONE', 60,
     TIMESTAMPTZ '2025-10-01 08:05:00+00', 1, 'worker-old',
     TIMESTAMPTZ '2025-10-01 08:06:00+00', NULL,
     TIMESTAMPTZ '2025-10-01 08:07:00+00'),
    (107, 'EMAIL',   'send follow-up',  'PENDING', 50,
     TIMESTAMPTZ '2025-10-01 08:06:00+00', 0, NULL, NULL, NULL, NULL),
    (108, 'REPORT',  'retry old task',  'FAILED', 40,
     TIMESTAMPTZ '2025-10-01 08:07:00+00', 2, NULL, NULL, NULL, NULL);
```

Initial state:

| job_id | state | priority | created_at (UTC) | Role in Lesson |
|---:|---|---:|---|---|
| 101 | PENDING | 100 | 08:00 | Highest-priority row, will be locked by A |
| 102 | PENDING | 90 | 08:01 | Next row, B can claim |
| 103 | PENDING | 90 | 08:02 | Same priority as 102 but created later |
| 104 | PENDING | 80 | 08:03 | Lower-priority waiting row |
| 105 | RUNNING | 70 | 08:04 | Previously claimed |
| 106 | DONE | 60 | 08:05 | Completed |
| 107 | PENDING | 50 | 08:06 | Lowest-priority waiting row |
| 108 | FAILED | 40 | 08:07 | Failed, not re-queued |

The table has **8 rows**, including **5 `PENDING` rows**: 101, 102, 103, 104, 107.

```sql
SELECT job_id, state, priority
FROM job_queue
WHERE state = 'PENDING'
ORDER BY priority DESC, created_at ASC, job_id ASC;
```

Result: **101, 102, 103, 104, 107**. This is an **ordinary read query**. It does not mean any worker has claimed exclusive rights to these rows.

### 2.2. Deterministic Ordering Using a Tie-Breaker Key

The queue ordering is:

```sql
ORDER BY priority DESC, created_at ASC, job_id ASC
```

This means:

1. Higher priority first.
2. On equal priority, **older** job first.
3. On equal timestamp, smaller `job_id` first to break ties uniquely.

`job_id` is the primary key, so this order is deterministic on a static snapshot. **However, desired priority order does not turn `SKIP LOCKED` into strict FIFO:** a high-priority row may be locked and skipped, letting a lower-priority row get claimed first.

## 3. PostgreSQL FOR UPDATE: Waiting for Locks by Default

Suppose we open **two separate connections**, called **Session A** and **Session B**, to the same database.

### 3.1. Session A Holds Lock on Row 101

Run in **Session A**:

```sql
BEGIN;

SELECT job_id, state, priority
FROM job_queue
WHERE job_id = 101
FOR UPDATE;

-- Result: 101 | PENDING | 100
-- KEEP TRANSACTION OPEN; do not COMMIT or ROLLBACK yet.
```

Right after `SELECT ... FOR UPDATE`, A holds the lock on row 101 and has not released it.

### 3.2. Session B Tries to Lock the Same Row

Run in **Session B** while A still holds the lock:

```sql
BEGIN;

SELECT job_id, state, priority
FROM job_queue
WHERE job_id = 101
FOR UPDATE;
```

Normally B **waits** because A holds a conflicting lock. B does not immediately get "0 rows"; row 101 **still exists**. Once A `COMMIT`s or `ROLLBACK`s and releases the conflicting lock, B proceeds.

While B is waiting, switch back to **Session A**:

```sql
COMMIT;
```

When A releases the lock, B receives row 101. Then in **Session B**:

```sql
COMMIT;
```

When running this sequence, do not type the next command into a blocked window expecting it to execute before the waiting query finishes. Always use **two separate connections**.

### 3.3. Lock Wait Is Not Synonymous with Deadlock

One transaction waiting for another to release a lock is an ordinary **lock wait**. A **deadlock** occurs when there is a wait cycle, e.g.:

```text
Transaction A locked row 101, waiting for row 102.
Transaction B locked row 102, waiting for row 101.
```

The DBMS detects deadlocks and aborts one transaction. `NOWAIT` lets a statement **not wait** when a lock is unavailable, and `SKIP LOCKED` reduces contention in queue patterns; yet neither **eliminates all deadlock possibilities** across multi-step transactions.

## 4. NOWAIT: Error Immediately If Lock Is Unavailable

Reset to the baseline state, ensuring A and B finished earlier test transactions. Then lock row 101 in A:

**Session A:**

```sql
BEGIN;

SELECT job_id
FROM job_queue
WHERE job_id = 101
FOR UPDATE;

-- Keep transaction open.
```

**Session B:**

```sql
BEGIN;

SELECT job_id
FROM job_queue
WHERE job_id = 101
FOR UPDATE NOWAIT;
```

In PostgreSQL, B receives an error indicating **the lock could not be obtained immediately**, typically SQLSTATE **`55P03`** (`lock_not_available`).

The error message looks like:

```text
ERROR: could not obtain lock on row in relation "job_queue"
```

**This is not a 0-row result.** The `SELECT` **failed** because it could not acquire the lock. Applications must handle this error separately from a successful query returning no matching data.

### 4.1. After a NOWAIT Error in a PostgreSQL Transaction

In PostgreSQL, most SQL errors put the current transaction into an **aborted** state. If Session B ran `BEGIN` and `FOR UPDATE NOWAIT` failed, subsequent commands in that transaction receive:

```text
ERROR: current transaction is aborted,
commands ignored until end of transaction block
```

To clean up **Session B**, run:

```sql
ROLLBACK;
```

Then finish **Session A**:

```sql
COMMIT;
```

Never write code assuming `NOWAIT` returns `NULL` or an empty list on contention. In PostgreSQL, it is an **exception path**; you can retry per policy or return "item currently busy."

### 4.2. When Is NOWAIT Appropriate?

Reasonable use cases:

- User clicks "Edit order" and the UI wants to quickly report "order is currently being edited by another session" rather than hanging.
- A worker tries to claim one **specific** job and wants a busy error if someone else holds it.
- A maintenance operation cannot afford to stall waiting on row locks under strict latency budgets.

`NOWAIT` fits when **a specific target must be protected or promptly reported busy**. If the goal is "pick another job if the top one is busy," `SKIP LOCKED` expresses that intent directly.

## 5. SKIP LOCKED: Skip Rows Currently Locked

Start again from baseline data.

**Session A:** lock 101 and hold transaction:

```sql
BEGIN;

SELECT job_id
FROM job_queue
WHERE job_id = 101
FOR UPDATE;

-- Keep transaction A open.
```

**Session B:** find the highest-priority `PENDING` job without waiting on locked rows:

```sql
BEGIN;

SELECT job_id, priority, state
FROM job_queue
WHERE state = 'PENDING'
ORDER BY priority DESC, created_at ASC, job_id ASC
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

In the sample dataset, when only A locks 101 and no other contention exists, B receives:

```text
job_id | priority | state
-------+----------+--------
102    | 90       | PENDING
```

Why did B get **102** even though 101 has priority 100?

1. 101 matches `WHERE state = 'PENDING'` yet has a conflicting lock held by A.
2. `SKIP LOCKED` does not wait for 101; it **skips** it.
3. 102 is the highest-priority candidate among remaining lockable rows.
4. B locks 102 and returns it.

When done observing, in **Session B**:

```sql
ROLLBACK;
```

and in **Session A**:

```sql
COMMIT;
```

Because B only ran `SELECT ... FOR UPDATE` without `UPDATE`, row 102's `PENDING` state **did not change**; rollback simply releases B's lock and undoes any other transaction edits (if any).

### 5.1. A Locked Row Can "Vanish" from Results

Keep A locking 101, and in B run:

```sql
SELECT job_id
FROM job_queue
WHERE job_id = 101
FOR UPDATE SKIP LOCKED;
```

B gets **0 rows**, even though row 101 still exists.

At the same time, an ordinary `SELECT` in B:

```sql
SELECT job_id, state
FROM job_queue
WHERE job_id = 101;
```

still reads **101 | PENDING** via PostgreSQL MVCC and its snapshot, because it **does not request a `FOR UPDATE` row lock**.

There is no contradiction:

- The ordinary read asks: "Which visible rows in my snapshot match the predicate?"
- `FOR UPDATE SKIP LOCKED` asks additionally: "Which matching rows can also be **locked right now without waiting**?"

**The result sets of these two queries do not have to match.**

### 5.2. SKIP LOCKED Returning Fewer Rows Does Not Mean Data Was Deleted

Suppose 101 and 102 are both `PENDING` yet locked by two other transactions:

```sql
SELECT job_id
FROM job_queue
WHERE state = 'PENDING'
ORDER BY priority DESC, created_at, job_id
LIMIT 2
FOR UPDATE SKIP LOCKED;
```

This query returns **103 and 104**, the next unlocked candidates. If all five `PENDING` rows are locked, the query returns **0 rows**.

A 0-row result here means only:

> "During this read and under current lock rules, no candidate row was immediately lockable."

It **does not** prove:

> "The queue is out of work, all jobs are DONE, or no re-check is needed."

### 5.3. Comparing Three Outcomes in the Same Situation

With A holding row 101, B requests row 101 directly:

| Query in B | Observable Outcome |
|---|---|
| `SELECT ... WHERE job_id=101` | Returns 101 from read snapshot without locking the row |
| `SELECT ... WHERE job_id=101 FOR UPDATE` | Waits on A |
| `SELECT ... WHERE job_id=101 FOR UPDATE NOWAIT` | Lock error, e.g. SQLSTATE `55P03` |
| `SELECT ... WHERE job_id=101 FOR UPDATE SKIP LOCKED` | Succeeds with **0 rows** because 101 is skipped |

The difference lies in **concurrency access semantics**, not different ways of writing `WHERE`.

## 6. Result-Set Semantics: Why Does SKIP LOCKED Give an "Incomplete View"?

Normal SQL answers "which rows match the predicate?" Adding `SKIP LOCKED` appends an implicit filter **not written in WHERE**: **"and has no conflicting lock blocking immediate acquisition."**

### 6.1. Rows Matching Predicate vs. Lockable Rows

Let:

- `M`: rows visible and matching `WHERE` in the query context.
- `L`: rows lockable per the statement's locking strategy at processing time.
- `R`: rows actually returned after skipping locked rows, limiting, and sorting.

Intuitively:

```text
Rows matching WHERE (M)
       |
       v
Skip rows not immediately lockable (SKIP LOCKED)
       |
       v
Keep lockable candidates (L)
       |
       v
Apply limit / output rules
       |
       v
Result set R
```

`R` can be **smaller** than the number of rows matching `WHERE`. Under concurrent updates, when matching rows are identified and locked also depends on MVCC/isolation; the diagram above is a mental model, **not a guarantee of physical execution order across all DBMSs**.

### 6.2. NOWAIT and SKIP LOCKED Answer Different Business Questions

`NOWAIT` fits:

> "I want to process **this specific row**; if it is busy, **report busy immediately**."

`SKIP LOCKED` fits:

> "I want **any eligible row among those immediately claimable**; if one row is busy, move on to another."

In applications:

- A user editing a specific record needs **NOWAIT** so the UI does not freeze and never edits a different record by mistake.
- A system dispatching independent jobs uses **SKIP LOCKED** so workers avoid contention and keep processing other available items.

Never replace `NOWAIT` with `SKIP LOCKED` just to avoid exceptions when business logic **requires that exact ID**.

### 6.3. Never Use SKIP LOCKED for Full Audit Reports

Suppose a report asks "how many `PENDING` jobs exist at period close?" Use:

```sql
SELECT COUNT(*)
FROM job_queue
WHERE state = 'PENDING';
```

under an appropriate snapshot/isolation level, rather than counting rows returned by `FOR UPDATE SKIP LOCKED`. `SKIP LOCKED` omits locked rows, undercounting actual visible work.

Never use `SKIP LOCKED` for workflows requiring **a complete, consistent set**—such as financial close, transaction reconciliation, or verifying zero unprocessed records remain. It is meant for **queue-style work**, where temporarily skipping busy rows and revisiting later is acceptable.

## 7. ORDER BY, LIMIT, and Queue Fairness

A job-selection query commonly reads:

```sql
SELECT job_id
FROM job_queue
WHERE state = 'PENDING'
ORDER BY priority DESC, created_at ASC, job_id ASC
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

Each clause has a distinct role:

- `WHERE state = 'PENDING'`: consider only waiting jobs.
- `ORDER BY ...`: candidate preference order.
- `LIMIT 1`: need at most one job.
- `FOR UPDATE`: lock the candidate row.
- `SKIP LOCKED`: skip candidates with conflicting locks.

### 7.1. LIMIT 1 Does Not Guarantee Always Getting One Row

Even with five `PENDING` rows, `LIMIT 1 ... SKIP LOCKED` returns:

- **1 row** if an unlocked candidate exists.
- **0 rows** if none match, or all candidates are currently locked.

`LIMIT 1` sets a **maximum**, not a minimum.

### 7.2. ORDER BY Does Not Guarantee Strict FIFO Under Contention

If 101 stays locked by a transaction, other workers repeatedly claim 102, 103, 104, or 107 ahead of 101. This is the intended behavior of `SKIP LOCKED`: **keep other work moving** instead of stalling every worker behind one locked row.

Consequences:

- Completion order can differ from `priority` or `created_at` order.
- A frequently contended row risks **starvation** (being delayed indefinitely).
- Strictly ordered workflows must not freely use `SKIP LOCKED` without dedicated ordering/partitioning guards.

### 7.3. PostgreSQL and Sorting Under Locks

Under PostgreSQL `READ COMMITTED`, `ORDER BY` with a locking clause has nuances: while waiting for a lock, sort-column values can change, causing output order not to match the newest values as a reader might expect. `SKIP LOCKED` avoids waiting on conflicting locks, yet **does not turn ordering into strict FIFO**.

To minimize surprises:

- Treat `priority` and `created_at` as selection preferences at claim time, not an absolute execution-order promise.
- Include unique key `job_id` as a tie-breaker.
- Avoid mutating `priority` arbitrarily while multiple workers poll unless those semantics are acceptable.
- If strict ordering is mandatory, use a different coordination design (e.g., one consumer per partition key).

### 7.4. OFFSET Can Lock Skipped Rows

In PostgreSQL, a locking query with `OFFSET` can acquire locks on rows **skipped by OFFSET**; `LIMIT` caps returned rows yet does not mean locking touches only the displayed rows in every query shape. Therefore, never write:

```sql
SELECT job_id
FROM job_queue
WHERE state = 'PENDING'
ORDER BY priority DESC, created_at, job_id
OFFSET 100
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

as a "job pagination" scheme across concurrent workers. Offsets also shift as row statuses change. Queues must rely on **atomic selection/claiming**, never page offsets to divide work among workers.

## 8. Production Pattern: Claiming a Job with `UPDATE ... RETURNING`

Running `SELECT ... FOR UPDATE SKIP LOCKED` alone **is not enough** for durable ownership. If a worker reads 102 and `COMMIT`s without changing `state`, another worker can immediately claim 102 again.

A standard PostgreSQL idiom **selects and updates status in one DML statement**:

```sql
BEGIN;

WITH candidate AS (
    SELECT j.job_id
    FROM job_queue AS j
    WHERE j.state = 'PENDING'
    ORDER BY j.priority DESC, j.created_at ASC, j.job_id ASC
    LIMIT 1
    FOR UPDATE OF j SKIP LOCKED
)
UPDATE job_queue AS j
SET state = 'RUNNING',
    worker_id = 'worker-b',
    claimed_at = clock_timestamp(),
    lease_until = clock_timestamp() + INTERVAL '5 minutes',
    attempts = j.attempts + 1
FROM candidate AS c
WHERE j.job_id = c.job_id
RETURNING
    j.job_id,
    j.job_type,
    j.payload,
    j.state,
    j.worker_id,
    j.attempts,
    j.lease_until;

COMMIT;
```

### 8.1. Why Combine Selection and UPDATE Together?

Logical steps:

1. `candidate` considers only `PENDING` jobs.
2. The CTE finds the highest-priority job **lockable right now**.
3. The CTE's row lock protects the candidate from another worker claiming it simultaneously.
4. `UPDATE` flips `state` to `RUNNING`, increments `attempts`, and records the claiming worker.
5. `RETURNING` returns **the exact updated row**, telling the app which ID/payload it claimed.
6. `COMMIT` persists the claim; the transaction lock releases, while `state = 'RUNNING'` remains stored.

If no job is available, `candidate` is empty, `UPDATE` modifies **0 rows**, and `RETURNING` returns **0 rows**. Again, that **does not prove the queue is empty**: `PENDING` rows may currently be locked by other transactions.

### 8.2. Example Outcome Depends on Other Sessions

If **nobody holds a lock**, the claim query picks **101** because priority is 100.

If **Session A holds 101** without changing its state, worker B skips 101 and normally claims **102** (assuming no other contention).

With the baseline table, the claimed job gets:

```text
state       = RUNNING
worker_id   = worker-b
attempts    = 1 (if previously 0)
claimed_at  = claim timestamp
lease_until = claim timestamp + ~5 minutes
```

Using `ROLLBACK` instead of `COMMIT` cancels the claim and reverts state, provided no external side effects occurred outside the database.

### 8.3. Use RETURNING Instead of a Separate SELECT After UPDATE

If you only run:

```sql
UPDATE job_queue
SET state = 'RUNNING'
WHERE ...;
```

the worker still needs to know **exactly which job it claimed**. `RETURNING` returns the updated row directly inside the statement, avoiding guesswork from a later `SELECT` after data already changed.

In PostgreSQL, `RETURNING` is the natural way to fetch `job_id`, `payload`, and `attempts` from the `UPDATE` itself.

### 8.4. Never Call External APIs While Holding Transactions Open Long

A poor design:

```text
BEGIN
  -> SELECT FOR UPDATE SKIP LOCKED
  -> call email API taking 2 minutes
  -> UPDATE job to DONE
COMMIT
```

This holds locks for two full minutes, creating lock contention, blocking maintenance, and risking failures on dropped connections. Furthermore, **`ROLLBACK` cannot unsend an email already sent externally**.

Queue architectures typically split into:

```text
Short transaction:
  Pick and transition PENDING -> RUNNING -> COMMIT

Work outside database:
  Send email / build file / call API

Short transaction:
  Mark DONE or FAILED, or extend lease as needed
```

This is a **common pattern**, not a magic "exactly-once" guarantee. Applications must still handle retries, duplicate side effects, and crashes.

## 9. Leases, Crash Recovery, and Idempotency

`SKIP LOCKED` prevents multiple workers from **claiming a currently locked row**, yet once `COMMIT` finishes, the transaction lock is gone. Jobs remain distinguished by `RUNNING` status and worker ownership columns.

### 9.1. If a Worker Crashes Before COMMIT

If a worker locks/updates a job and crashes **before committing**, the connection drops and the transaction rolls back. The job stays `PENDING`, and another worker claims it once the lock releases.

### 9.2. If a Worker Crashes After COMMIT Before Finishing

The job is already `RUNNING`. Other workers filter for `state = 'PENDING'` and **will not pick up this job**, even though the original worker died.

Thus real systems need a recovery policy:

- Set `lease_until` when claiming.
- Renew the lease (heartbeat) if work takes longer than expected.
- Detect expired leases and return jobs to a retryable state when safe.
- Cap `attempts` and route exhausted jobs to a failed/dead-letter queue.
- Log failure reasons.

**The sample table includes `lease_until`, not an automatic recovery engine.** A separate reaper/monitor process enforces lease expiration; never treat an expired `RUNNING` row as automatically finished.

### 9.3. Old Workers Must Not Overwrite New Workers' Results

Suppose worker A claims job 102 at `attempts = 1`, loses network connectivity, and its lease expires. The system resets the job to `PENDING`, and worker B claims it at `attempts = 2`. Later A reconnects and tries to mark it `DONE`.

If A runs simply:

```sql
UPDATE job_queue
SET state = 'DONE'
WHERE job_id = 102;
```

A **overwrites the new worker's claim**. A completion guard must verify worker and claim attempt:

```sql
-- Example where worker-b claimed job 102 at attempt 2.
UPDATE job_queue
SET state = 'DONE',
    finished_at = clock_timestamp(),
    lease_until = NULL
WHERE job_id = 102
  AND state = 'RUNNING'
  AND worker_id = 'worker-b'
  AND attempts = 2
RETURNING job_id;
```

If worker/attempt no longer matches, `RETURNING` yields 0 rows. **Never treat 0 rows as DONE.** Real applications often use a unique **claim token / fencing token** per claim instead of relying solely on `attempts`, passing that token on every renewal and completion update.

### 9.4. Never Promise "Exactly Once" from Database Locks Alone

An email job might finish at the email provider right before the worker crashes **before writing `DONE`**. On retry, the email can be sent a second time.

Therefore **idempotency** is required:

- Unique event IDs to avoid re-applying already recorded effects.
- External API **idempotency keys** where supported.
- Tasks engineered to be safely re-runnable without duplicating state, or reconciled afterward.
- For financial transactions, dedicated ledger and accounting controls.

`NOWAIT`/`SKIP LOCKED` coordinate **lock contention**, not end-to-end exactly-once delivery.

## 10. Isolation Levels and Snapshots: "Visible" vs. "Claimable"

### 10.1. PostgreSQL READ COMMITTED

At `READ COMMITTED` (PostgreSQL's default), each statement gets a fresh **read snapshot** when it starts. Ordinary queries see committed data; another transaction's uncommitted edits are hidden.

However, `SELECT ... FOR UPDATE` must also **acquire row locks**. If a row is modified and locked by another transaction, the query waits—or acts per `NOWAIT`/`SKIP LOCKED`. When waiting under `READ COMMITTED`, once the other transaction finishes, PostgreSQL re-evaluates the `WHERE` predicate against the newly committed row version per execution rules.

Example:

**A:**

```sql
BEGIN;
UPDATE job_queue
SET state = 'DONE'
WHERE job_id = 101;
-- Uncommitted.
```

**B:** (a locking query that may wait)

```sql
SELECT job_id, state
FROM job_queue
WHERE job_id = 101
  AND state = 'PENDING'
FOR UPDATE;
```

If A runs `COMMIT`, B unblocks and **no longer returns 101**, because the updated row no longer satisfies `state = 'PENDING'`. If B used `SKIP LOCKED` while A held the lock, B skipped 101 immediately without waiting to see A's final version.

This explains why `SKIP LOCKED` cannot be viewed simply as a static extra `WHERE` predicate: it depends on **live lock state and transaction timing**.

### 10.2. REPEATABLE READ / SERIALIZABLE Do Not Turn SKIP LOCKED into a Full Snapshot

At higher isolation levels, the DBMS applies stricter snapshot, conflict, and retry rules. Yet `SKIP LOCKED` still instructs the query **not to wait on rows with conflicting locks**, so results still cannot be treated as "all matching rows in the table" merely because isolation is higher.

Certain combinations of high isolation and locking queries can trigger serialization failures requiring retries. Never carry a PostgreSQL conclusion over to MySQL, Oracle, or SQL Server without checking that engine's MVCC/locking rules.

### 10.3. An Ordinary SELECT Does Not Claim a Job

In a queue:

```sql
SELECT job_id
FROM job_queue
WHERE state = 'PENDING'
ORDER BY priority DESC, created_at, job_id
LIMIT 1;
```

two workers can easily read 101 simultaneously because it is just a plain read. If both then call an external API and mark `DONE`, job 101 gets processed **twice**.

Using `SELECT ... FOR UPDATE SKIP LOCKED` inside a short transaction and immediately updating status before `COMMIT` prevents races during **claiming**. It still does not replace idempotency for post-claim side effects.

## 11. Scope of NOWAIT and SKIP LOCKED: Row Locks vs. Table Locks

An easily missed detail in PostgreSQL: `NOWAIT` and `SKIP LOCKED` in `FOR UPDATE` adjust **row-lock acquisition**. The query must still acquire required **table-level locks** under standard SQL rules.

Example:

```sql
SELECT job_id
FROM job_queue
WHERE state = 'PENDING'
FOR UPDATE SKIP LOCKED;
```

This does not mean "this query can never block on any lock." It can still wait on an incompatible table-level lock, such as during DDL or heavy maintenance.

### 11.1. Table-Level Locks Have Separate Controls

In PostgreSQL, `SELECT ... FOR UPDATE` requests an appropriate table-level lock (such as `ROW SHARE`) per engine rules. If a DDL command holds a strong table lock, the query can **block before inspecting any rows**.

If table-level lock acquisition must also fail fast when unavailable, PostgreSQL offers:

```sql
BEGIN;

LOCK TABLE job_queue IN ROW SHARE MODE NOWAIT;

-- Continue querying once table lock is acquired.

ROLLBACK;
```

This is a table-level command, **not** a variant of `FOR UPDATE SKIP LOCKED`. Use it only when you fully understand its lock scope and impact on other sessions.

### 11.2. Lock Timeout and Statement Timeout

In PostgreSQL:

```sql
BEGIN;

SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';

SELECT job_id
FROM job_queue
WHERE job_id = 101
FOR UPDATE;

ROLLBACK;
```

- `lock_timeout` caps how long to wait for a lock per PostgreSQL rules.
- `statement_timeout` caps total execution time of the statement.
- `NOWAIT` specifies **zero wait on unavailable row locks** in the locking clause.
- `SKIP LOCKED` instructs **skipping locked rows** immediately, rather than waiting for a timeout first.

Both timeouts govern broader scopes than simple row-lock contention. They do not replace result-filtering semantics like `SKIP LOCKED`.

## 12. MySQL 8.0+: FOR UPDATE NOWAIT and SKIP LOCKED

With **MySQL 8.0+ and a row-locking engine like InnoDB**, syntax is:

```sql
START TRANSACTION;

SELECT job_id, state, priority
FROM job_queue
WHERE state = 'PENDING'
ORDER BY priority DESC, created_at ASC, job_id ASC
LIMIT 1
FOR UPDATE SKIP LOCKED;

COMMIT;
```

MySQL also supports:

```sql
START TRANSACTION;

SELECT job_id
FROM job_queue
WHERE job_id = 101
FOR UPDATE NOWAIT;

ROLLBACK;
```

The concepts are close to PostgreSQL: `NOWAIT` errors when immediate locking fails, and `SKIP LOCKED` skips rows with conflicting locks. Yet **never assume both engines share every detail**.

### 12.1. InnoDB Locking Reads Must Live Inside Meaningful Transactions

For queues:

```text
BEGIN / START TRANSACTION
  -> SELECT FOR UPDATE SKIP LOCKED
  -> UPDATE state = 'RUNNING'
COMMIT
```

If `SELECT ... FOR UPDATE` runs in autocommit mode, the lock releases immediately when the statement finishes, before the app runs the follow-up `UPDATE`. To **hold locks across statements**, use an explicit transaction.

### 12.2. Differences in Isolation and Lock Types

MySQL InnoDB normally defaults to `REPEATABLE READ`. **Locking reads** use different read/locking semantics than plain consistent reads; range queries can involve **next-key/gap locks** depending on isolation level, indexes, and plans.

Therefore, never assume `SKIP LOCKED` in MySQL guarantees "locks strictly one row with zero range-locking side effects" under all conditions. Verify index definitions and test with two real sessions.

### 12.3. MySQL SKIP LOCKED Results Are Incomplete for General Reporting

MySQL likewise emphasizes that skipping locked rows produces an **incomplete view** of the dataset. It fits queue-like workloads, not tasks needing a complete, consistent view.

Applications should distinguish:

- No lockable job currently available.
- `NOWAIT` error due to lock contention.
- Timeout / deadlock / serialization errors where applicable.
- Constraint or other transaction errors.

Never collapse all cases into "no work left."

## 13. Oracle Database: NOWAIT, WAIT, and SKIP LOCKED

Oracle supports locking reads via `SELECT ... FOR UPDATE` and variants:

```sql
-- Oracle: fails immediately if target row is held.
SELECT job_id, state
FROM job_queue
WHERE job_id = 101
FOR UPDATE NOWAIT;
```

```sql
-- Oracle: skips locked rows.
SELECT job_id, priority
FROM job_queue
WHERE state = 'PENDING'
ORDER BY priority DESC, created_at, job_id
FOR UPDATE SKIP LOCKED;
```

Oracle also supports:

```sql
SELECT job_id
FROM job_queue
WHERE job_id = 101
FOR UPDATE WAIT 5;
```

`WAIT 5` waits up to a specified number of seconds in Oracle syntax, distinct from `NOWAIT` and `SKIP LOCKED`. Which to choose depends on latency goals and contention handling.

### 13.1. Do Not Copy PostgreSQL LIMIT Verbatim

Oracle does not use `LIMIT 1` like PostgreSQL/MySQL. When building an ordered "pick one job" queue in Oracle, you may need a **cursor and fetch** with the locking clause, or a query structure supported in your Oracle version.

Never assume arbitrary combinations of `FETCH FIRST 1 ROW ONLY`, subqueries, and `FOR UPDATE SKIP LOCKED` work interchangeably: Oracle versions restrict **row-limiting clauses** combined with **FOR UPDATE**. Check your exact Oracle version syntax instead of merely replacing `LIMIT` with `FETCH FIRST`.

### 13.2. Oracle Reports Different Error Codes

In Oracle, `NOWAIT` contention typically raises Oracle error codes such as **ORA-00054** in common locking cases. Never check for PostgreSQL's `55P03` to detect lock contention on Oracle.

Multi-DBMS programs must classify errors using the **respective driver and DBMS** codes/exceptions.

## 14. SQL Server: READPAST, UPDLOCK, and NOWAIT

SQL Server does not use PostgreSQL's syntax:

```sql
-- Invalid SQL Server syntax:
SELECT ... FOR UPDATE SKIP LOCKED;
```

Instead, SQL Server uses **table hints** to achieve similar behavior in queue patterns.

### 14.1. READPAST to Skip Locked Rows

Example selecting one `PENDING` job in order:

```sql
-- SQL Server (assuming dbo.job_queue schema).
BEGIN TRANSACTION;

SELECT TOP (1)
    j.job_id,
    j.priority,
    j.state
FROM dbo.job_queue AS j WITH (UPDLOCK, READPAST, ROWLOCK)
WHERE j.state = 'PENDING'
ORDER BY j.priority DESC, j.created_at ASC, j.job_id ASC;

COMMIT TRANSACTION;
```

Meaning of the hints:

- `UPDLOCK` takes update locks suitable for impending modification, reducing the chance two transactions read the same candidate before updating.
- `READPAST` **skips rows locked** by another transaction, fitting certain job queues.
- `ROWLOCK` requests row-level lock granularity, **without an absolute guarantee** SQL Server will not escalate or use coarser locks.

**Critical limitation:** `READPAST` primarily skips **row-level locks**, not necessarily **page-level or table-level locks**. The query can still block on coarser locks. Validity and behavior also depend on isolation level, `READ_COMMITTED_SNAPSHOT`, and database configuration.

### 14.2. `READ_COMMITTED_SNAPSHOT` Changes Hint Usage

On SQL Server with `READ_COMMITTED_SNAPSHOT = ON`, some combinations of `READPAST` and isolation levels are invalid or behave differently. In eligible cases, SQL Server docs require combining with hints such as `READCOMMITTEDLOCK`.

**Never** paste `WITH (UPDLOCK, READPAST, ROWLOCK)` into any SQL Server app without checking transaction isolation, database options, and observed behavior. Hints apply to **the specified table**, not as a universal concurrency charm.

### 14.3. NOWAIT in SQL Server

SQL Server provides the `NOWAIT` table hint to avoid waiting on incompatible locks where applicable:

```sql
-- SQL Server: fail-fast illustration when lock is unavailable.
BEGIN TRANSACTION;

SELECT j.job_id
FROM dbo.job_queue AS j WITH (UPDLOCK, NOWAIT)
WHERE j.job_id = 101;

ROLLBACK TRANSACTION;
```

SQL Server also provides:

```sql
SET LOCK_TIMEOUT 0;
```

to set session-level lock wait timeout. These two mechanisms **differ from PostgreSQL's `FOR UPDATE NOWAIT` syntax**. Handle exceptions and transaction states according to SQL Server rules.

### 14.4. Atomic Job Claiming in SQL Server

A common pattern selects a row via a `TOP (1)` CTE with hints, then **UPDATEs the CTE directly** using `OUTPUT inserted.job_id` to retrieve the claimed ID:

```sql
-- SQL Server: pattern illustrating updating one selected row.
BEGIN TRANSACTION;

;WITH next_job AS (
    SELECT TOP (1)
        job_id,
        state,
        worker_id,
        attempts
    FROM dbo.job_queue WITH (UPDLOCK, READPAST, ROWLOCK)
    WHERE state = 'PENDING'
    ORDER BY priority DESC, created_at ASC, job_id ASC
)
UPDATE next_job
SET state = 'RUNNING',
    worker_id = 'worker-b',
    attempts = attempts + 1
OUTPUT inserted.job_id, inserted.state, inserted.attempts;

COMMIT TRANSACTION;
```

This requires appropriate schema and isolation in SQL Server. It demonstrates **returning the ID from the UPDATE itself**, akin to PostgreSQL `UPDATE ... RETURNING`—not a promise that every SQL Server plan locks strictly one row in every circumstance. For production, test with multiple sessions, deadlocks, RCSI, indexes, and retries.

## 15. SQLite: No Row-Level `FOR UPDATE SKIP LOCKED`

SQLite's concurrency model differs from PostgreSQL/MySQL/SQL Server. SQLite has no direct equivalent to:

```sql
SELECT ...
FOR UPDATE SKIP LOCKED;
```

SQLite coordinates **writes at the database/file level via locking and WAL**, rather than letting concurrent writers lock and skip **individual rows** like client-server DBMSs.

### 15.1. `BEGIN IMMEDIATE`

SQLite can use:

```sql
BEGIN IMMEDIATE;

-- SELECT/UPDATE one job per application rules.

COMMIT;
```

`BEGIN IMMEDIATE` starts a transaction with write intent per SQLite rules. If another writer holds incompatible write access, the call blocks or returns `SQLITE_BUSY` depending on busy settings.

You can configure wait duration:

```sql
PRAGMA busy_timeout = 0;
```

to request fail-fast `SQLITE_BUSY` behavior, yet that is **not row-level `NOWAIT`** and certainly not `SKIP LOCKED`. Never claim "SQLite skips locked job 101 and picks job 102" in the same sense, because SQLite has no such row-locking skip feature.

### 15.2. Designing Queues with SQLite

For small worker counts or embedded apps, use **a short transaction to find and update a job** using SQLite's write serialization, then run external work after committing.

If heavy multi-worker contention requires per-row skipping, consider a row-locking server DBMS or a dedicated queue broker. The choice depends on load, reliability needs, deployment, and architecture.

## 16. Dialect Comparison Table

| Aspect | PostgreSQL | MySQL 8.0+/InnoDB | Oracle | SQL Server | SQLite |
|---|---|---|---|---|---|
| Lock rows for update | `FOR UPDATE` | `FOR UPDATE` | `FOR UPDATE` | `UPDLOCK` / matching lock hints | No equivalent row-level `FOR UPDATE` |
| Do not wait on conflict | `FOR UPDATE NOWAIT` | `FOR UPDATE NOWAIT` | `FOR UPDATE NOWAIT` | `NOWAIT` hint or `LOCK_TIMEOUT 0` | `busy_timeout` / `SQLITE_BUSY`, not row-level |
| Skip locked rows | `FOR UPDATE SKIP LOCKED` | `FOR UPDATE SKIP LOCKED` | `FOR UPDATE SKIP LOCKED` | `READPAST` with proper hints/isolation | No direct equivalent |
| Claim job and return ID | `UPDATE ... RETURNING` | `UPDATE` + version-appropriate ID fetch | `RETURNING INTO`/PLSQL or cursor | `UPDATE ... OUTPUT inserted...` | `UPDATE ... RETURNING` since 3.35.0 |
| Completeness of result set | May omit rows matching WHERE | May omit rows matching WHERE | May omit rows matching WHERE | `READPAST` skips row locks per lock type | Row-skip concept N/A |
| Notable limitations | Table locks can still block | Isolation/next-key/gap locks | Row limiting + FOR UPDATE depends on version | READPAST does not skip all page/table locks; RCSI affects hints | Single-writer model |

**Takeaway from the table:** **"don't wait"** and **"skip busy rows"** exist across DBMSs, yet no single SQL query guarantees identical behavior everywhere. Always verify **version, storage engine, isolation level, and query plan**.

## 17. Performance and Stability Optimization

### 17.1. Index Supporting Candidate Lookup

In PostgreSQL, for selection rule:

```sql
WHERE state = 'PENDING'
ORDER BY priority DESC, created_at ASC, job_id ASC
```

consider an index:

```sql
CREATE INDEX idx_job_queue_pending_priority
ON job_queue (priority DESC, created_at ASC, job_id ASC)
WHERE state = 'PENDING';
```

This is a PostgreSQL **partial index** indexing only `PENDING` rows. It helps the query find candidates without scanning/sorting the whole table. Because each job transitions `PENDING → RUNNING`, maintaining the index has write overhead; verify with `EXPLAIN` and real data benchmarks.

A proper index also reduces rows examined when picking candidates, yet **does not eliminate lock contention** or table-level blocking.

### 17.2. Short Transactions

The biggest queue optimization is usually not shorter SQL, but:

- Keep transactions open only long enough to **pick and claim the job**.
- Never call slow network APIs before `COMMIT` inside a lock-holding transaction.
- Record `RUNNING` status and claim token so other workers do not reclaim it.
- Enforce timeouts, retry caps, and crash recovery.

### 17.3. Monitoring Latency and Starvation

A high-priority `PENDING` row that stays locked or repeatedly fails can get skipped over and over. Monitor:

- Count of `PENDING` jobs by age.
- Jobs stuck too long in `RUNNING` or past `lease_until`.
- Retry `attempts` counts and last errors.
- Worker claim-to-completion times.
- Frequency of empty claim queries when `PENDING` jobs still exist.
- Long-running transactions and lock waits.

If you measure only throughput of completed jobs, you can miss **starved** jobs.

### 17.4. Polling Backoff and Wakeups

When `SKIP LOCKED` returns 0 rows, workers must not assume the queue is permanently empty. Instead:

1. Sleep briefly or listen for wakeup signals.
2. Retry with scheduled polling/backoff.
3. Distinguish "no jobs exist" from "all jobs are locked or RUNNING."
4. Avoid hundreds of workers hot-spinning and flooding the DB with queries when idle.

When `NOWAIT` errors, retries need **caps and backoff**; tight-loop immediate retries amplify contention.

## 18. Common Mistakes

### Mistake 1 — Thinking `SKIP LOCKED` Returning 0 Rows Means the Table Is Empty

Row 101 may still be `PENDING` and visible to ordinary `SELECT`, yet omitted from `FOR UPDATE SKIP LOCKED` because A holds a lock. An empty result means only **no candidate was lockable on that attempt**.

### Mistake 2 — Thinking `NOWAIT` Returns an Empty Set

In PostgreSQL, failing to lock a row with `NOWAIT` raises an **error**, e.g. SQLSTATE `55P03`. Handle the exception and transaction state; never expect 0 rows instead.

### Mistake 3 — Forgetting a Transaction Around `SELECT FOR UPDATE`

If the locking query autocommits before the claim `UPDATE` runs, the lock does not protect the update. Selection and update must share **one transaction**—even better, one `UPDATE ... RETURNING` with a locking CTE.

### Mistake 4 — Only Locking with `SELECT` and Committing Without Updating Status

After commit, `PENDING` stays `PENDING`, so another worker claims it right away. Persist claim/lease state when long processing ownership is needed.

### Mistake 5 — Using `SKIP LOCKED` for Complete Audits

`SKIP LOCKED` deliberately returns an **incomplete view when conflicting locks exist**; never use it to verify all orders were reconciled, all ledger lines processed, or zero `PENDING` rows remain.

### Mistake 6 — Assuming `ORDER BY` Prevents Lower-Priority Jobs from Overtaking

High-priority rows that are locked get skipped, so workers pick lower-priority rows. Strict ordering requires a different coordination pattern, not just `ORDER BY`.

### Mistake 7 — Assuming `LIMIT 1` Always Returns Exactly One Row

`LIMIT 1` means **at most one row**, not at least one. When no unlocked candidate exists, the result is empty.

### Mistake 8 — Using `OFFSET` for Queue Pagination

`OFFSET` can lock skipped rows in PostgreSQL and drifts as concurrent workers update states. Never use offset pagination to partition concurrent queue claims.

### Mistake 9 — Thinking `NOWAIT`/`SKIP LOCKED` Eliminates All Lock Waits

In PostgreSQL, these clauses apply to **row locks**; the query can still wait on table-level locks or other mechanisms. Use timeouts and understand lock types.

### Mistake 10 — Using `FOR UPDATE SKIP LOCKED` on SQLite

SQLite lacks that row-locking syntax. `BEGIN IMMEDIATE` and `busy_timeout` belong to SQLite's writer-locking model, not row-by-row skipping.

### Mistake 11 — Treating SQL Server `READPAST` as Identical to PostgreSQL `SKIP LOCKED`

`READPAST` has boundaries around lock types, hints, isolation levels, and RCSI; it does not skip all page/table locks. Test on actual SQL Server setups.

### Mistake 12 — Holding a Transaction Across External API Calls

Holding locks while sending email or calling slow services prolongs transactions, increases contention, and fails to undo external side effects on rollback. Claim fast, commit, process externally, then update status.

### Mistake 13 — Thinking Row Locks Guarantee Exactly-Once Execution

If a worker performs an external side effect and crashes before writing `DONE`, a retry repeats the effect. Idempotency, retries, and proper status tracking are required.

### Mistake 14 — Stale Workers Overwriting Status After Lease Expiration

Without checking a claim token/worker/attempt when marking `DONE`, an old worker overwrites a new worker's progress. Completion `WHERE` clauses must verify the claim instance.

### Mistake 15 — Missing Indexes for Queue Selection

Full table scans and sorts slow down job lookup and widen lock contention. Consider indexes on `state`, `priority`, `created_at`, and `job_id`, verified via query plans.

### Mistake 16 — Thinking Higher Isolation Makes `SKIP LOCKED` Complete

`REPEATABLE READ` and `SERIALIZABLE` enforce snapshot/conflict rules without changing the core behavior of **skipping rows with conflicting locks**. They can also introduce serialization errors needing retries.

### Mistake 17 — Failing to Separate `PENDING` and `RUNNING`

A `RUNNING` job must not be claimed by a new worker just because the claim transaction's row lock released at commit. Filter `state = 'PENDING'`, enforce leases, and re-queue explicitly when appropriate.

### Mistake 18 — Treating an Ordinary `SELECT` as Claiming Ownership

Two workers can read 101 simultaneously via an unlocked `SELECT`. Safe claiming requires a transaction and an atomic conditional status update.

## 19. Hands-On Exercises with Answers

All exercises assume Section 2's `job_queue` data and, where needed, **two independent connections A/B**. Start each exercise from baseline state; wrap DML tests in transactions ending with `ROLLBACK` to preserve sample data.

### Exercise 1 — Count `PENDING` Rows

```sql
SELECT COUNT(*) AS pending_count
FROM job_queue
WHERE state = 'PENDING';
```

**Answer:** **5 rows**: 101, 102, 103, 104, 107. This counts data rows, not whether all five are currently lockable.

### Exercise 2 — Locking a Specific Row

Session A runs:

```sql
BEGIN;
SELECT job_id FROM job_queue WHERE job_id = 101 FOR UPDATE;
```

Session B runs the same `FOR UPDATE`. What happens?

**Answer:** B normally **waits** for A to release the lock. The result is not 0 rows by default. After A runs `COMMIT` or `ROLLBACK`, B proceeds per data/isolation state.

### Exercise 3 — `NOWAIT` Hits a Lock

Keep A locking 101; B runs:

```sql
BEGIN;
SELECT job_id
FROM job_queue
WHERE job_id = 101
FOR UPDATE NOWAIT;
```

**Answer:** PostgreSQL throws an error because the lock is unavailable immediately, typically SQLSTATE **`55P03`**. B must `ROLLBACK` to close the aborted transaction; never treat this as "job not found."

### Exercise 4 — `SKIP LOCKED` on a Specific Primary Key

Keep A locking 101; B runs:

```sql
SELECT job_id
FROM job_queue
WHERE job_id = 101
FOR UPDATE SKIP LOCKED;
```

**Answer:** returns **0 rows** because 101 is locked. An ordinary `SELECT` without `FOR UPDATE` can still see 101 in its snapshot.

### Exercise 5 — Picking Another Job When 101 Is Busy

Keep A locking 101; B runs:

```sql
BEGIN;
SELECT job_id
FROM job_queue
WHERE state = 'PENDING'
ORDER BY priority DESC, created_at ASC, job_id ASC
LIMIT 1
FOR UPDATE SKIP LOCKED;
ROLLBACK;
```

**Answer:** if only A locks 101, B receives **102**. After rollback, B releases the lock on 102 and `state` remains `PENDING` because no update ran.

### Exercise 6 — Why Was 101 Not Returned?

101 has priority 100 while 102 has priority 90. Is `ORDER BY` broken when B receives 102?

**Answer:** No. `SKIP LOCKED` **skips** busy row 101 and picks the next eligible candidate. Priority ordering does not mean strict FIFO under concurrent locks.

### Exercise 7 — Zero Rows Does Not Mean Out of Work

Suppose all 5 `PENDING` rows are currently locked by other transactions. A worker runs `FOR UPDATE SKIP LOCKED LIMIT 1` and gets 0 rows. Should the app mark "queue permanently empty"?

**Answer:** **No**. It only knows no row was **immediately lockable on that poll**. Use retry/backoff or wakeup signals when appropriate.

### Exercise 8 — Atomic Job Claim

Write a PostgreSQL statement picking the highest-priority lockable `PENDING` row, updating `state` to `RUNNING`, incrementing `attempts`, and returning `job_id`:

```sql
BEGIN;

WITH candidate AS (
    SELECT job_id
    FROM job_queue
    WHERE state = 'PENDING'
    ORDER BY priority DESC, created_at, job_id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE job_queue AS j
SET state = 'RUNNING',
    worker_id = 'worker-x',
    attempts = attempts + 1
FROM candidate AS c
WHERE j.job_id = c.job_id
RETURNING j.job_id, j.attempts;

ROLLBACK;
```

**Answer:** without competing locks, claims **101** with `attempts = 1`. While A holds 101, the worker claims **102**. `ROLLBACK` cancels the test update.

### Exercise 9 — Selecting and Committing Without Updating

A worker runs `SELECT ... FOR UPDATE SKIP LOCKED` getting 101, immediately calls `COMMIT` leaving `state = 'PENDING'`. Can another worker claim 101?

**Answer:** **Yes**. The lock released when the transaction ended while `state` stayed `PENDING`. Claims must be persisted inside the same transaction.

### Exercise 10 — Impact of Crash Before vs. After Commit

Compare:

1. Worker crashes **before committing** `PENDING → RUNNING`.
2. Worker crashes **after committing** yet before sending the email.

**Answer:** in case 1, the transaction rolls back and the job remains `PENDING`. In case 2, the job is `RUNNING`, requiring lease/recovery mechanisms to re-process safely; never auto-mark it `DONE`.

### Exercise 11 — Safe Completion Guarded by Claim Instance

Worker B claimed job 102 at `attempts = 2`. Write the conditional completion `UPDATE`:

```sql
UPDATE job_queue
SET state = 'DONE',
    finished_at = clock_timestamp()
WHERE job_id = 102
  AND state = 'RUNNING'
  AND worker_id = 'worker-b'
  AND attempts = 2
RETURNING job_id;
```

**Answer:** updates only if the claim instance is still valid. If 0 rows return, never treat it as completed; investigate whether the job changed owner/attempt.

### Exercise 12 — `NOWAIT` or `SKIP LOCKED`?

Choose the technique:

1. User asks to edit **specifically order #101**, reporting busy immediately if locked.
2. Worker picks **any available `PENDING` job**, highest priority possible.

**Answer:** scenario 1 fits **NOWAIT**; scenario 2 fits **SKIP LOCKED**. Never swap them because their result-set semantics differ.

### Exercise 13 — MySQL and Transactions

In MySQL InnoDB, why must `SELECT ... FOR UPDATE SKIP LOCKED` normally sit between `START TRANSACTION` and an `UPDATE` before `COMMIT`?

**Answer:** so the lock protects the claim across both read and update. If autocommit releases the lock right after `SELECT`, the subsequent update is unprotected.

### Exercise 14 — SQL Server `READPAST`

In SQL Server, explain this hint group:

```sql
WITH (UPDLOCK, READPAST, ROWLOCK)
```

What do these hints do and what are their limits?

**Answer:** `UPDLOCK` expresses update intent, `READPAST` skips rows with row-level locks, `ROWLOCK` requests row-level granularity. Yet there is no absolute guarantee of skipping page/table locks; RCSI/isolation can require different hints.

### Exercise 15 — Oracle `WAIT 5`

Distinguish `FOR UPDATE NOWAIT`, `FOR UPDATE WAIT 5`, and `FOR UPDATE SKIP LOCKED`.

**Answer:** `NOWAIT` errors immediately if locked; `WAIT 5` waits up to a bounded time in Oracle; `SKIP LOCKED` skips locked rows and picks other candidates. Never copy `WAIT 5` verbatim into PostgreSQL.

### Exercise 16 — Does SQLite Have `SKIP LOCKED`?

An SQLite app wants two workers to skip individually locked rows. Can it write `FOR UPDATE SKIP LOCKED`?

**Answer:** **No**. SQLite uses a database-level writer-locking model with `BEGIN IMMEDIATE`/`SQLITE_BUSY`, lacking equivalent per-row lock skipping.

### Exercise 17 — Table-Level Locks

Does PostgreSQL `FOR UPDATE NOWAIT` guarantee **never waiting on any lock**?

**Answer:** No. `NOWAIT` in a locking clause governs **row-lock acquisition**; the statement must still acquire table-level locks per standard rules. Consider `LOCK TABLE ... NOWAIT` or timeouts when fail-fast behavior is needed more broadly.

### Exercise 18 — Starving High-Priority Rows

Job 101 is repeatedly locked by a transaction. Other workers use `SKIP LOCKED` and keep picking newer/lower-priority jobs. What is the problem?

**Answer:** risk of **starvation** for 101. Monitor job age, long transactions, leases, retries, and priority policies; `ORDER BY` does not guarantee absolute fairness.

### Exercise 19 — Why Not Call APIs Before Commit?

A worker claims an email job and holds the transaction and lock open for 2 minutes while calling the email API. What is wrong?

**Answer:** long transactions cause contention, hold locks too long, and DB rollback **cannot unsend emails already sent**. Claim/commit fast, execute externally, and use idempotency/recovery when recording outcomes.

### Exercise 20 — Reporting "No More PENDING Jobs"

A system wants to certify that all jobs for the day are finished. Should it use `FOR UPDATE SKIP LOCKED` returning 0 rows as proof?

**Answer:** **No**. Inspect the full job set under a consistent snapshot/scope, covering `PENDING`, `RUNNING`, `FAILED`, expired leases, and unsynced jobs. `SKIP LOCKED` is not designed to verify completeness.

## 20. Quick Reference Table

| Goal | Approach | Key Meaning to Remember |
|---|---|---|
| Ordinary row read | `SELECT ... WHERE ...` | Does not reserve processing rights |
| Read and lock row | `SELECT ... FOR UPDATE` | May wait on locks |
| Do not wait on specific row | `FOR UPDATE NOWAIT` | Errors if busy; **not 0 rows** |
| Pick another available row | `FOR UPDATE SKIP LOCKED` | Skips busy rows; result set may omit rows |
| Pick at most one job | `ORDER BY ... LIMIT 1 FOR UPDATE SKIP LOCKED` | 0 or 1 row; no strict FIFO guarantee |
| Atomic job claim | Locking CTE + `UPDATE ... RETURNING` | Flip `PENDING` → `RUNNING` before commit |
| Hold ownership post-commit | `state`, `worker_id`, `lease_until`, claim token | Transaction locks alone are insufficient |
| Worker crash mid-flight | Retries/leases/idempotency | Locks alone do not give exactly-once |
| Count all `PENDING` reliably | Consistent snapshot query without `SKIP LOCKED` | Never confuse "unclaimable right now" with "nonexistent" |
| PostgreSQL/MySQL/Oracle | `FOR UPDATE NOWAIT/SKIP LOCKED` | Details vary by DBMS |
| SQL Server | `READPAST`, `UPDLOCK`, `NOWAIT` hints | Not exact equivalents; watch page locks/RCSI |
| SQLite | `BEGIN IMMEDIATE` and writer contention handling | No row-level `SKIP LOCKED` |
| Prevent long lock waits | `lock_timeout`/`statement_timeout` or DBMS equivalent | Does not replace `SKIP LOCKED` semantics |
| Speed up queue scans | Index on status/priority/timestamp | Verify via plans and real load |

## Conclusion

`NOWAIT` and `SKIP LOCKED` both control lock contention, yet **answer two different questions**:

- **`NOWAIT`** prioritizes **fast conflict feedback**. When the target row is busy, the query **fails with an error**; applications must handle the exception and transaction state cleanly.
- **`SKIP LOCKED`** prioritizes **forward progress on other rows**. When a row is busy, the query skips it and returns the next candidate—or **returns 0 rows even while matching rows still exist**.
- **`ORDER BY` and `LIMIT`** set preferred order and upper bounds, without guaranteeing strict fairness/FIFO when skipping occurs.
- **`SELECT ... FOR UPDATE`** holds locks only during the transaction; queue systems still require **updating claim state**, short commits, leases, retries, idempotency, and claim-instance verification.
- **Syntax differs by dialect**: PostgreSQL/MySQL/Oracle support `FOR UPDATE NOWAIT/SKIP LOCKED` variants; SQL Server uses `READPAST`/`UPDLOCK`/`NOWAIT` hints; SQLite lacks equivalent row locks.

The most important principle is **reading the result set accurately**. Under `SKIP LOCKED`, the result set means **"the rows I could claim immediately,"** not **"all rows existing that match WHERE."** Distinguishing those two sets enables choosing the right locking strategy, building safer workers, and avoiding false conclusions that confuse "locked" with "missing."
