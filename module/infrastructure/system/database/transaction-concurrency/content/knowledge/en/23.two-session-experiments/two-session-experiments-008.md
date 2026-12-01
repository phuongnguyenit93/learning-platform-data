# Creating a Controlled Deadlock via Reverse Lock Ordering

A deadlock occurs when transactions wait on each other in a closed cycle. A straightforward way to observe this phenomenon uses two sessions and two rows: Session A locks row 1 and then requests row 2; Session B locks row 2 and then requests row 1. Each session holds a resource the other needs, so neither can proceed on its own.

This experiment helps explain how a DBMS detects deadlocks, selects a victim transaction, releases locks, and reports an error to the application. The same lab can be used to compare PostgreSQL, MySQL InnoDB, SQL Server, and Oracle. Run it on a test database with dedicated tables, as the goal is to intentionally create a wait cycle.

## 1. How Does a Deadlock Differ from a Normal Lock Wait?

A transaction waits on a lock when the resource it needs is currently held by another transaction. A single lock wait is not a deadlock: once the lock-holding transaction finishes, the lock is released and the waiting transaction proceeds.

A deadlock occurs when a wait cycle forms. With two transactions:

- T1 holds a lock on row A and waits for row B.
- T2 holds a lock on row B and waits for row A.
- T1 cannot proceed before T2 releases B; T2 cannot proceed before T1 releases A.

Wait-for graph:

```text
T1 holds A, waits for B  ───────>  T2 holds B
          ^                            |
          |                            |
          +─────── waits for A ────────+
```

A cycle in the graph indicates that no transaction in the cycle can release its locks by completing. The DBMS must detect the cycle and abort at least one transaction to break it.

## 2. Preparing the Test Data

Create a small table with two rows. Run the setup once before opening the two experiment sessions:

```sql
CREATE TABLE deadlock_lab (
    id INTEGER PRIMARY KEY,
    touch_count INTEGER NOT NULL
);

INSERT INTO deadlock_lab (id, touch_count)
VALUES (1, 0), (2, 0);
```

If the table already exists, use a separate table name for the experiment or clear old test data after ensuring no session still holds an open transaction. Do not use real account, order, or business tables.

Each `UPDATE` below modifies one row and holds a write lock until the transaction ends. Incrementing `touch_count` simply provides an observable write operation; both transactions will roll back so the initial values remain intact.

## 3. Two-Session Reverse-Order Scenario

Open two independent SQL windows connected to the same database and the same `deadlock_lab` table. Do not run both flows on the same connection: each session needs its own transaction and locks.

### Step 1: Session A Locks Row 1

In Session A, run:

```sql
BEGIN;

UPDATE deadlock_lab
SET touch_count = touch_count + 1
WHERE id = 1;
```

The statement completes. A now holds a write lock on row 1 because the transaction has not committed or rolled back.

### Step 2: Session B Locks Row 2

In Session B, run:

```sql
BEGIN;

UPDATE deadlock_lab
SET touch_count = touch_count + 1
WHERE id = 2;
```

This statement also completes. B holds a write lock on row 2. At this moment, the two transactions hold two different rows, so neither is waiting yet.

### Step 3: A Requests Row 2

Switch back to Session A and run:

```sql
UPDATE deadlock_lab
SET touch_count = touch_count + 1
WHERE id = 2;
```

The statement blocks because B holds the lock on row 2. Leave A waiting; do not cancel or commit Session B.

### Step 4: B Requests Row 1

In Session B, run:

```sql
UPDATE deadlock_lab
SET touch_count = touch_count + 1
WHERE id = 1;
```

This statement needs row 1 held by A. Now B waits on A while A is already waiting on B. The wait cycle is complete, and the DBMS deadlock detector selects a victim.

### Step 5: Observe the Victim and Clean Up

One of the two sessions receives a deadlock error. The surviving transaction is unblocked and its waiting statement can proceed. Do not assume A or B is always chosen as the victim; the choice depends on the DBMS and system state.

After observing:

- If the surviving transaction is still alive and its statement resumed, run `ROLLBACK` in that session.
- If a transaction was aborted automatically, check the session state and roll back if the DBMS still keeps the transaction open.
- Do not run `COMMIT` in this experiment. The goal is to release all locks and preserve `touch_count` at its initial value.

Verify the outcome in a third session or after both transactions have finished:

```sql
SELECT id, touch_count
FROM deadlock_lab
ORDER BY id;
```

Both rows must have `touch_count = 0` after both transactions roll back. If either row has a non-zero value, check whether a session committed or part of a previous run was left uncleaned.

## 4. Execution Schedule and When the Deadlock Forms

The complete schedule can be represented as follows:

| Order | Session A | Session B | Lock state |
|---:|---|---|---|
| 1 | `BEGIN` | | No row locks held yet. |
| 2 | Updates row 1 | | A holds row 1. |
| 3 | | `BEGIN` | A still holds row 1. |
| 4 | | Updates row 2 | A holds row 1, B holds row 2. |
| 5 | Requests row 2, blocked | | A waits on B. |
| 6 | | Requests row 1, blocked | A waits on B and B waits on A: cycle formed. |
| 7 | One transaction selected as victim | | DBMS rolls back per its rules and releases required locks. |
| 8 | Surviving transaction resumes or errors per DBMS | | Wait cycle is broken. |
| 9 | Roll back surviving transaction | | All lab locks are released. |

The key point is that lock acquisition order is reversed: A acquires 1 then 2; B acquires 2 then 1. If both acquire 1 then 2, one transaction waits at the very first lock without holding the second lock needed to form a cycle.

## 5. Why Are Two Sessions and Timing Coordination Needed?

Deadlock is a concurrency phenomenon. If you execute all of A's statements first and only then execute B, A finishes and releases its locks before B requests resources. No cycle can form.

In a manual lab, execution sequence serves as the coordination mechanism:

1. A acquires its first lock.
2. B acquires its own first lock.
3. A requests the lock held by B and enters a wait state.
4. B requests the lock held by A to close the cycle.

In automated tests, use two connections and a barrier/latch instead of fixed `sleep()` calls. Each worker signals after acquiring its first lock; the test harness lets both proceed only after both hold their first locks. Then each worker requests the remaining lock. Barriers make the schedule far more deterministic as machine speeds and database load vary.

Test harness pseudocode:

```text
connectionA = openConnection()
connectionB = openConnection()
barrier = Barrier(2)

workerA:
    begin(connectionA)
    update row 1 using connectionA
    barrier.await()                 // A now holds row 1
    update row 2 using connectionA  // waits on B

workerB:
    begin(connectionB)
    update row 2 using connectionB
    barrier.await()                 // B now holds row 2
    update row 1 using connectionB  // closes the wait cycle

assert one transaction is selected as victim
rollback or close both sessions safely
```

Tests must set timeouts so they do not hang indefinitely if the DBMS or environment fails to detect the deadlock as expected. In `finally`, end active transactions and close/discard connections according to driver state.

## 6. Recognizing Deadlock vs. Lock Timeout

Both errors can look similar because a statement pauses after waiting on a lock, yet their causes differ:

| Characteristic | Deadlock | Lock wait timeout |
|---|---|---|
| Condition | A wait cycle exists among transactions. | A single request waits past a configured time limit. |
| What must the DBMS do? | Must break the cycle by aborting at least one transaction/statement. | May abort the waiting statement or transaction per DBMS policy. |
| Timing | When the detector identifies a cycle. | When the wait timer expires. |
| Remediation | Fix the lock ordering causing the cycle, then retry if safe. | Reduce wait duration, optimize queries, or tune timeout to SLA. |

If only A waits on B and B is not waiting on any resource held by A, that is a normal lock wait. Only when B requests row 1 and creates the reverse wait edge does a deadlock arise.

## 7. Behavior Across Common DBMSs

The same reverse-lock schedule creates the same logical cycle, yet error reporting and post-victim transaction states differ.

| DBMS | Common error | Post-victim behavior to note |
|---|---|---|
| PostgreSQL | SQLSTATE `40P01` (`deadlock_detected`). | The victim transaction errors and enters an aborted state; `ROLLBACK` is required before reusing the transaction. |
| MySQL InnoDB | Error `1213` (`ER_LOCK_DEADLOCK`), typically SQLSTATE `40001`. | InnoDB typically rolls back the entire victim transaction and releases its locks. |
| SQL Server | Error `1205` (`deadlock victim`). | The victim transaction is rolled back; the application should retry the full unit of work if safe. |
| Oracle Database | `ORA-00060` (`deadlock detected while waiting for resource`). | Oracle typically rolls back the statement causing the deadlock; the transaction may remain open, so the application must roll back if the whole operation must be atomic. |

Exact details depend on version, driver, and locked resource type. Do not write generic logic assuming every DBMS automatically rolls back the entire transaction on deadlock. After an error, inspect connection/transaction state according to your driver and product documentation.

## 8. Observing Deadlocks in PostgreSQL

While Session A is waiting on Session B, you can open a third session to inspect active queries and blockers:

```sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids,
       query
FROM pg_stat_activity
WHERE datname = current_database()
  AND state <> 'idle';
```

`wait_event_type = 'Lock'` indicates the session is waiting on a lock. `pg_blocking_pids(pid)` shows the blocking processes. Once B requests row 1, the deadlock detector resolves the cycle; the observation window can be very brief.

To inspect relevant locks:

```sql
SELECT locktype,
       relation::regclass AS relation,
       page,
       tuple,
       transactionid,
       mode,
       granted,
       pid
FROM pg_locks
WHERE pid IN (
    SELECT pid
    FROM pg_stat_activity
    WHERE datname = current_database()
)
ORDER BY pid, granted;
```

Row-lock details are largely represented via tuples; a session waiting on a row lock may show as waiting on the transaction ID of the session holding that row. Therefore, combine `pg_locks`, `pg_stat_activity`, and `pg_blocking_pids()` rather than expecting a single `tuple` row to always represent every row lock directly.

PostgreSQL writes deadlock details to the server log upon detection. `deadlock_timeout` controls how long to wait before running deadlock detection; the default is typically 1 second. There is no need to change this setting for the basic lab.

## 9. Observing Deadlocks in MySQL InnoDB

After a deadlock occurs, you can inspect the latest report with:

```sql
SHOW ENGINE INNODB STATUS;
```

The `LATEST DETECTED DEADLOCK` section typically lists both transactions, their active statements, locks held, locks awaited, and the transaction rolled back as victim. Because it only keeps the most recent deadlock, collect it immediately after the experiment finishes.

In MySQL 8, `performance_schema` views such as `data_locks` and `data_lock_waits` help observe currently held locks and wait relationships. Because deadlocks are resolved quickly, live wait states may vanish before a query reads them; server logs or InnoDB status are usually more useful for event history.

## 10. Observing Deadlocks in SQL Server

SQL Server can capture deadlock graphs via Extended Events, typically enabled in the `system_health` session. The deadlock graph identifies the processes, resources, and selected victim. Dedicated Extended Events sessions can capture `xml_deadlock_report` events in test environments.

DMVs such as `sys.dm_tran_locks` and `sys.dm_os_waiting_tasks` help inspect held locks and waiting sessions. However, deadlocks are detected quickly so wait states may already be gone when you query DMVs. The deadlock graph is better evidence for analyzing the cycle after the event ends.

## 11. Observing Deadlocks in Oracle

Oracle raises `ORA-00060` and writes diagnostic information to a trace file in the Automatic Diagnostic Repository (ADR). The trace typically includes a deadlock graph with the involved resources and sessions. Use the appropriate administrative tools to locate the trace file; do not rely solely on the application error message, which usually omits the full cycle.

Because Oracle may roll back only the deadlocking statement, check whether the transaction remains open after receiving `ORA-00060`. If the multi-step operation must be atomic, roll back the entire transaction before retrying.

## 12. Preventing Deadlocks with Consistent Lock Ordering

The direct cause in this lab is that two transactions acquired the same set of locks in opposite order. A common rule is to impose a global ordering on resources and require every transaction to acquire locks in that order.

For example, every funds transfer always locks accounts in ascending `account_id` order:

```text
transfer(sourceId, targetId, amount):
    ids = unique([sourceId, targetId])
    ids.sortAscending()

    BEGIN
    lock account[ids[0]]
    lock account[ids[1]]

    validate source balance
    update source and target
    COMMIT
```

When T1 transfers from account 1 to 2 and T2 transfers from 2 to 1, both request row 1 first and then row 2. One transaction may wait at the first lock, but it never holds the second lock to create a reverse wait cycle.

The global ordering must be enforced across every code path, including background jobs, other services, triggers, foreign keys, and administrative scripts. `ORDER BY` in a query does not guarantee physical lock acquisition order on every DBMS; if ordering is required for correctness, verify with engine documentation and testing.

## 13. Other Ways to Reduce Deadlock Likelihood

Consistent lock ordering is essential, though not the only measure:

- **Keep transactions short:** avoid HTTP calls, user input waits, or file I/O while holding locks.
- **Lock the narrowest scope:** avoid table locks or broad range locks when only a small set of rows needs protection.
- **Create appropriate indexes:** reduce scanned rows and shorten lock acquisition/hold duration.
- **Use atomic updates:** use a single conditional statement when the invariant can be enforced directly, reducing read-then-write steps.
- **Avoid unnecessary lock upgrades:** determine up front whether an operation needs read or write locks and request the right mode.
- **Batch appropriately:** limit how many resources are locked simultaneously while keeping commit boundaries aligned with business rules.
- **Use a guard row when appropriate:** multiple transactions locking a single representative row can serialize operations on a logical resource.
- **Inspect deadlock graphs:** fix the root cause instead of merely raising timeouts.

Even with these precautions, deadlocks can still arise from implicit locks on indexes, constraints, triggers, cascades, or a code path violating the shared ordering. Applications should handle deadlocks as a normal possible concurrency outcome.

## 14. Retrying After a Deadlock

When the DBMS picks a transaction as the victim, the application should generally retry the entire unit of work if the operation is safe to repeat. Do not re-run only the final statement, because earlier reads and decisions may rest on stale data.

A standard retry flow:

1. Detect the driver/DBMS deadlock error code.
2. Roll back the transaction if still open; if the DBMS already rolled it back, confirm the connection is in a clean state.
3. Wait briefly with backoff and jitter.
4. Open a fresh transaction, re-read current data, and re-validate business rules.
5. Re-apply all database modifications and commit.
6. Cap retry attempts; if still failing, return a transient error for upper layers to handle.

Example pseudocode:

```text
for attempt in 1..MAX_RETRIES:
    begin transaction
    try:
        read current values
        validate business rules
        update all required rows in consistent order
        commit
        return SUCCESS
    catch deadlock:
        rollback if needed
        sleep(backoffWithJitter(attempt))

return RETRYABLE_FAILURE
```

Retries must never duplicate external side effects such as sending emails or calling payment APIs. Use idempotency keys or a transactional outbox to decouple side effects from retryable transactions.

## 15. Do Not Confuse Deadlocks with Serialization Failures

A deadlock is a lock wait cycle. A serialization failure occurs when the DBMS rejects a transaction because the read–write schedule cannot be guaranteed equivalent to any serial order, even without a lock wait cycle.

PostgreSQL example:

- `40P01`: deadlock detected.
- `40001`: serialization failure.

Both errors may require retrying the entire transaction, yet their diagnostics differ. Deadlocks call for checking lock ordering and deadlock graphs. Serialization failures call for examining read–write dependencies, predicates, and isolation levels. Do not lump all concurrency errors together when accurate diagnosis and tuning are needed.

## 16. Extension Variants of the Experiment

After reproducing the deadlock with two rows, vary one factor at a time to observe:

### 16.1. Same Lock Order

Have both A and B lock row 1 and then row 2. One transaction waits at row 1; when the first commits or rolls back, the second proceeds. No wait cycle forms if every transaction obeys the same order and no other locks create a cycle.

### 16.2. A Single Row

Have both transactions update the same row. One transaction waits on the other, but with only one resource and no other locks, no two-way cycle forms.

### 16.3. Adding a Third Row

Create three transactions holding rows A, B, and C, then requesting B, C, and A respectively. The graph forms a three-node cycle, showing that deadlocks are not limited to two transactions.

### 16.4. Replacing Row Locks with Advisory/Application Locks

If the DBMS provides advisory or application locks, requesting logical locks in reverse order can likewise produce a deadlock. The wait-for graph principle remains identical even when the resources are not table rows.

### 16.5. Adding a Read Query

Try changing isolation levels or using snapshot reads to see that non-locking reads may not block like locking reads. Nonetheless, a transaction can still deadlock when writes or explicit locks conflict. Snapshot isolation does not guarantee deadlocks cannot happen.

## 17. Checklist for the Two-Session Lab

- [ ] Used a test database and a dedicated table with two known rows.
- [ ] Opened two independent sessions/connections.
- [ ] A locked row 1 first; B locked row 2 first.
- [ ] A requested row 2 and was confirmed to be waiting.
- [ ] B requested row 1 to close the cycle.
- [ ] Recorded which session was chosen as victim and the exact error code.
- [ ] Observed blockers/wait graph or DBMS deadlock logs.
- [ ] Rolled back the surviving transaction and released all sessions.
- [ ] Verified test data returned to its initial state.
- [ ] Distinguished deadlock from lock wait timeout.
- [ ] Re-tested with consistent lock ordering and observed sequential waiting instead of deadlock.
- [ ] Tested full-transaction retry with bounded attempts and proper idempotency.

## 18. Practical Conclusion

Creating a controlled deadlock via reverse lock ordering turns an elusive concurrency bug into a clear experiment: A holds row 1 and waits for row 2; B holds row 2 and waits for row 1. The wait cycle forces the DBMS to choose a victim, release locks, and raise an error. Observing the outcome on each DBMS clarifies the difference between statement-level rollback and full-transaction rollback.

In applications, reduce deadlocks through global lock ordering, short transactions, proper indexes, and atomic updates. Still handle deadlocks as an expected concurrency outcome: roll back or verify clean transaction state, retry the full unit of work with backoff, and guard external side effects with idempotency. The experiment is complete only once both sessions have terminated and the test data is restored to its initial state.
