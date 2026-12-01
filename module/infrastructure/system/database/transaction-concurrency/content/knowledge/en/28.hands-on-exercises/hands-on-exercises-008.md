# Reproducing, Diagnosing, and Fixing a Deadlock

A deadlock occurs when transactions wait for one another in a cycle. One transaction holds a resource that another transaction needs while simultaneously waiting for a resource held by that other transaction. Neither transaction in the cycle can make progress on its own unless one transaction is aborted or releases its locks.

This exercise constructs a reproducible deadlock using two database sessions, traces the wait-for relationship, reads diagnostic output across common DBMSs, and fixes the root cause by acquiring locks in a consistent order. The focus is practicing the full workflow: **create controlled contention, observe evidence, identify the cycle, fix lock acquisition, and re-run to verify**.

## 1. Goal and Test Model

We simulate two money transfers between two accounts:

- Account `1` has an initial balance of 1,000.
- Account `2` has an initial balance of 1,000.
- Transaction `T1` transfers 100 from account 1 to account 2.
- Transaction `T2` transfers 100 from account 2 to account 1.

Each transfer needs to update both rows. If the two transfers lock in opposite orders, they can deadlock:

```text
T1 holds lock on account 1, then needs account 2
T2 holds lock on account 2, then needs account 1

Wait-for graph:

T1 ─────────▶ T2
 ▲             │
 └─────────────┘
```

`T1` waits for a lock held by `T2`; `T2` waits for a lock held by `T1`. The graph has a cycle `T1 → T2 → T1`, so the DBMS can detect the deadlock and pick one transaction as victim.

This lab uses PostgreSQL for two-session reproduction. Afterward, the diagnostics section introduces corresponding tools in PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle.

## 2. Preparing the Test Table in PostgreSQL

Run the setup once in a test database dedicated to this lab. `DROP TABLE IF EXISTS` removes the table along with any existing data; run it only if `deadlock_lab_accounts` is a disposable lab table. Never run this setup on a database containing production/business data.

```sql
DROP TABLE IF EXISTS deadlock_lab_accounts;

CREATE TABLE deadlock_lab_accounts (
    account_id INTEGER PRIMARY KEY,
    balance NUMERIC(12, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO deadlock_lab_accounts (account_id, balance)
VALUES
    (1, 1000.00),
    (2, 1000.00);
```

Check the data:

```sql
SELECT account_id, balance
FROM deadlock_lab_accounts
ORDER BY account_id;
```

Initial result:

| account_id | balance |
|---:|---:|
| 1 | 1000.00 |
| 2 | 1000.00 |

Open two separate SQL windows or two independent `psql` connections. Call them **Session A** and **Session B**. Do not run both flows on the same connection because the goal is to create two genuinely independent transactions.

## 3. Reproducing the Deadlock with Two Sessions

Execute each step in exact order. After each step, wait for the designated session to finish its statement before moving to the next step.

### Step 1 — Session A Locks Account 1

In Session A:

```sql
BEGIN;

UPDATE deadlock_lab_accounts
SET balance = balance - 100
WHERE account_id = 1;
```

The `UPDATE` completes and Session A holds a write lock on account row 1 until the transaction ends.

### Step 2 — Session B Locks Account 2

In Session B:

```sql
BEGIN;

UPDATE deadlock_lab_accounts
SET balance = balance - 100
WHERE account_id = 2;
```

Session B holds a write lock on account row 2. At this point:

| Session | Currently holds lock on |
|---|---|
| A / T1 | Account row 1 |
| B / T2 | Account row 2 |

Neither session is waiting on the other yet, so no deadlock has formed.

### Step 3 — Session A Requests Account 2

Return to Session A:

```sql
UPDATE deadlock_lab_accounts
SET balance = balance + 100
WHERE account_id = 2;
```

This statement blocks because Session B holds the lock on account row 2. Leave Session A waiting. Do not commit or roll back Session B yet.

The current wait relationship is one-directional only:

```text
T1 ─────▶ T2
```

This is ordinary blocking, not yet a deadlock. If T2 committed right now, T1 would proceed.

### Step 4 — Session B Requests Account 1

While Session A is still waiting, run in Session B:

```sql
UPDATE deadlock_lab_accounts
SET balance = balance + 100
WHERE account_id = 1;
```

Session B must wait for account row 1 held by Session A. A cycle has now formed:

```text
T1 holds row 1, waits for row 2 held by T2
T2 holds row 2, waits for row 1 held by T1
```

PostgreSQL detects the deadlock after the configured check timeout and aborts one of the two transactions. One session receives a message similar to:

```text
ERROR: deadlock detected
DETAIL: Process ... waits for ...; blocked by process ...
        Process ... waits for ...; blocked by process ...
HINT: See server log for query details.
```

Exact process IDs, transaction IDs, and SQL text vary per run. Never assume Session A or Session B is always the victim; the DBMS decides which transaction is aborted.

### Step 5 — Ending the Transactions After Deadlock

In PostgreSQL, a transaction that errored due to a deadlock enters an aborted state. Run in the session that received the error:

```sql
ROLLBACK;
```

The surviving transaction is usually unblocked from waiting, completes its pending `UPDATE`, and can commit:

```sql
COMMIT;
```

If the surviving session does not proceed as expected, inspect connection and transaction status before running further commands. Never leave an experimental transaction open after finishing the lab.

### Step 6 — Inspecting the Outcome

Run from a third session or after both transactions have finished:

```sql
SELECT account_id, balance
FROM deadlock_lab_accounts
ORDER BY account_id;
```

Only one transfer completed; the victim transaction rolled back all of its uncommitted changes. Therefore, the result is typically one of two outcomes:

| Succeeding transaction | Account 1 | Account 2 |
|---|---:|---:|
| T1 transfers 1 → 2 | 900.00 | 1100.00 |
| T2 transfers 2 → 1 | 1100.00 | 900.00 |

The total balance remains 2,000. This confirms the victim transaction rolled back even the first modification it performed before the deadlock.

If the outcome does not match, check whether any session has not rolled back/committed, whether extra statements ran, or whether stale data remained from a previous lab run.

After both transactions have finished, you can reset balances to re-run the scenario:

```sql
UPDATE deadlock_lab_accounts
SET balance = 1000.00
WHERE account_id IN (1, 2);
```

Reset only after verifying no lab session still holds an open transaction on the table.

## 4. Observing Blocking Before Forming a Cycle

At Step 3, Session A is waiting for Session B without a deadlock yet. This is a convenient moment to use a third session to observe the blocker.

In PostgreSQL, run:

```sql
SELECT a.pid,
       a.application_name,
       a.state,
       a.wait_event_type,
       a.wait_event,
       pg_blocking_pids(a.pid) AS blocking_pids,
       now() - a.query_start AS query_age,
       now() - a.xact_start AS transaction_age,
       left(a.query, 250) AS query_text
FROM pg_stat_activity AS a
WHERE cardinality(pg_blocking_pids(a.pid)) > 0;
```

The output shows the blocked PID and the PIDs blocking it. When Session A waits on row 2, `pg_blocking_pids()` for A typically contains Session B's PID.

Columns to inspect:

- `pid`: backend process ID.
- `state`: whether the session is `active`, `idle`, or `idle in transaction`.
- `wait_event_type`: wait category, typically `Lock` in this example.
- `wait_event`: specific wait event reported by PostgreSQL.
- `blocking_pids`: backends currently blocking this session.
- `transaction_age`: transaction age; a long-open transaction can hold locks for a long time.
- `query_text`: current statement, truncated for readability.

A blocker may be in the `idle in transaction` state: its last SQL statement finished, yet the application has not committed or rolled back. That session can still hold locks.

## 5. Observing Cycles and Locks in PostgreSQL

When running Step 4, the deadlock detector usually resolves the cycle fairly quickly. To inspect the wait queue before the detector fires, you need a lab environment where `deadlock_timeout` can be adjusted, or capture snapshots during the brief window before the error appears. Never alter production system parameters solely for observation.

Query waiting locks:

```sql
SELECT a.pid,
       a.state,
       l.locktype,
       l.mode,
       l.granted,
       CASE
           WHEN l.relation IS NOT NULL
           THEN l.relation::regclass::text
       END AS relation_name,
       a.wait_event_type,
       a.wait_event,
       left(a.query, 200) AS query_text
FROM pg_locks AS l
JOIN pg_stat_activity AS a
  ON a.pid = l.pid
WHERE NOT l.granted
   OR a.pid IN (
       SELECT unnest(pg_blocking_pids(pid))
       FROM pg_stat_activity
   )
ORDER BY a.pid;
```

`pg_locks` represents many lock types and resources. Not every held row lock appears as a simple row lock record; PostgreSQL commonly coordinates tuple locks with transaction ID locks. `pg_blocking_pids()` is a convenient way to trace blockers directly.

### Logging Deadlocks

In a test environment, a DBA can enable `log_lock_waits` and check `deadlock_timeout` to log long waits and deadlocks. Example system-level settings check:

```sql
SHOW deadlock_timeout;
SHOW log_lock_waits;
```

Changing logging parameters requires appropriate privileges and a reload/restart depending on configuration. Once enabled, inspect the PostgreSQL server log for details on waiting processes, blocking processes, lock types, and involved SQL statements.

Deadlock logs let you reconstruct the cycle even after the deadlock has been resolved and wait relationships no longer appear in live views.

## 6. How to Read a Wait-For Graph

When you have a deadlock report, convert the information into directed edges between transactions:

```text
T1 holds lock L1
T1 requests lock L2, held by T2
          ⇒ T1 → T2

T2 holds lock L2
T2 requests lock L1, held by T1
          ⇒ T2 → T1

Cycle: T1 → T2 → T1
```

With more transactions, cycles can be longer:

```text
T1 → T2 → T3 → T4 → T1
```

Do not just note which session was aborted. Identify all transactions in the cycle, which resource each transaction holds, and which resource each requests. That reveals which lock acquisition order created the wait loop.

### Direct Blockers vs. Root Blockers

In ordinary blocking, there can be a chain:

```text
T3 waits for T2
T2 waits for T1
T1 waits for nobody
```

`T1` is the root blocker. In a deadlock, there is no single root blocker in that sense; transactions in the cycle block each other. You must break the cycle by aborting a transaction or changing lock ordering so the cycle cannot form.

## 7. Diagnostics in MySQL/InnoDB

MySQL InnoDB detects deadlocks automatically and typically rolls back the entire transaction chosen as victim. You can begin investigating with:

```sql
SHOW ENGINE INNODB STATUS\G
```

Look for the `LATEST DETECTED DEADLOCK` section. It normally shows:

- Participating transactions.
- Statements currently executing.
- Locked indexes and records.
- Lock modes held and requested.
- The transaction chosen as victim.

In MySQL 8.0, Performance Schema provides lock wait tables:

```sql
SELECT *
FROM performance_schema.data_lock_waits;
```

You can join `data_lock_waits` with `data_locks` to inspect the object, index, lock mode, and requesting/holding transaction IDs. Access to Performance Schema depends on configuration and account privileges.

If you need every deadlock logged to the error log, a DBA can consider `innodb_print_all_deadlocks`. `SHOW ENGINE INNODB STATUS` mainly shows the most recent deadlock; full logging helps when incidents happen repeatedly.

Note: InnoDB can use record locks, gap locks, or next-key locks depending on isolation level, indexes, and query predicates. Deadlocks do not occur only when two `UPDATE` statements edit the same row; inserts, foreign keys, unique indexes, and range locks can also participate in cycles.

## 8. Diagnostics in SQL Server

SQL Server typically chooses one transaction as the deadlock victim and returns error 1205. The `system_health` Extended Events session generally collects `xml_deadlock_report` events.

You can query the `system_health` ring buffer target with:

```sql
WITH system_health AS (
    SELECT CAST(t.target_data AS XML) AS target_data
    FROM sys.dm_xe_session_targets AS t
    JOIN sys.dm_xe_sessions AS s
      ON s.address = t.event_session_address
    WHERE s.name = N'system_health'
      AND t.target_name = N'ring_buffer'
)
SELECT event_node.query('.') AS deadlock_report
FROM system_health
CROSS APPLY target_data.nodes(
    '//event[@name="xml_deadlock_report"]'
) AS x(event_node);
```

If the ring buffer has already overwritten older events or returns nothing, configure an Extended Events session writing to an event file in an appropriate environment. You can use SSMS to open the deadlock graph and inspect visually:

- Process list: participating sessions/transactions.
- Resource list: contended keys, pages, objects, or resources.
- Victim process: the transaction chosen as victim.
- Execution stack/input buffer: involved SQL statements and call stacks.

DMVs help observe current blocking:

```sql
SELECT r.session_id,
       r.status,
       r.wait_type,
       r.wait_time,
       r.wait_resource,
       r.blocking_session_id,
       r.cpu_time,
       r.total_elapsed_time,
       s.open_transaction_count
FROM sys.dm_exec_requests AS r
JOIN sys.dm_exec_sessions AS s
  ON s.session_id = r.session_id
WHERE r.blocking_session_id <> 0;
```

DMVs are a snapshot of current state; deadlock graphs from Extended Events are far more useful for analyzing a cycle that already occurred and which transaction was chosen as victim.

## 9. Diagnostics in Oracle

Oracle typically reports:

```text
ORA-00060: deadlock detected while waiting for resource
```

Oracle writes deadlock graph information to a trace file and usually logs a reference in the alert log. DBAs use the trace to identify:

- Participating sessions.
- Contended enqueue/resource types.
- Lock modes held and requested.
- Involved SQL statements.
- Involved objects and rows/indexes if provided in the trace.

You can view currently blocking sessions via `V$SESSION`:

```sql
SELECT sid,
       serial#,
       username,
       status,
       event,
       wait_class,
       blocking_session,
       sql_id,
       prev_sql_id,
       seconds_in_wait
FROM v$session
WHERE blocking_session IS NOT NULL
   OR event = 'enq: TX - row lock contention';
```

To view waiting or held enqueue locks:

```sql
SELECT s.sid,
       s.serial#,
       s.username,
       s.event,
       s.blocking_session,
       l.type,
       l.id1,
       l.id2,
       l.lmode,
       l.request,
       l.block
FROM v$lock l
JOIN v$session s
  ON s.sid = l.sid
WHERE l.request > 0
   OR l.block = 1;
```

`V$SESSION` and `V$LOCK` help inspect live blocking; the deadlock trace is key evidence once Oracle has detected and broken a cycle. Accessing dynamic performance views usually requires DBA privileges or corresponding read grants.

Oracle may roll back only the statement that caused the deadlock and return `ORA-00060`; the application must handle the remaining transaction according to Oracle's state and rules, generally rolling back to a safe boundary and retrying the entire business unit. Do not assume PostgreSQL, InnoDB, or SQL Server rollback scopes apply identically.

## 10. Identifying the Root Cause from a Deadlock Graph

Once you have a graph or trace, do not stop at "two UPDATE statements deadlocked". Answer these questions:

1. Which lock did each transaction acquire first?
2. Which lock did each transaction request next?
3. Which objects do those rows or index keys belong to?
4. Why did two code paths acquire resources in different orders?
5. Do triggers, foreign keys, cascades, or unique indexes acquire extra locks beyond the visible SQL?
6. Did a transaction hold locks while calling APIs, processing files, or waiting for user input?
7. Did a query lack an index, causing a wider scan/lock scope than necessary?
8. Were there lock upgrades from shared to exclusive or multiple read-then-write passes?

Example of two code paths:

```text
Transfer A → B:
  lock A
  lock B
  update

Transfer B → A:
  lock B
  lock A
  update
```

This is a clear root cause: lock ordering depends on transfer direction. Fix it by standardizing lock order, not merely increasing timeouts.

## 11. Fix 1: Acquire Locks in a Consistent Order

The single most important rule for avoiding deadlocks when multiple transactions need the same set of resources is **every transaction must acquire locks in the same global order**.

With numeric account IDs, you can always lock the smaller ID first, then the larger ID, regardless of transfer direction.

### PostgreSQL: Lock Each Row in a Fixed Order

```sql
BEGIN;

-- Application determines first_id = LEAST(from_id, to_id)
-- and second_id = GREATEST(from_id, to_id).

SELECT account_id, balance
FROM deadlock_lab_accounts
WHERE account_id = 1
FOR UPDATE;

SELECT account_id, balance
FROM deadlock_lab_accounts
WHERE account_id = 2
FOR UPDATE;

-- After locking both rows, check balance and update.
UPDATE deadlock_lab_accounts
SET balance = balance - 100
WHERE account_id = 1;

UPDATE deadlock_lab_accounts
SET balance = balance + 100
WHERE account_id = 2;

COMMIT;
```

The example above illustrates a transfer from account 1 to 2. For the reverse direction, the application still locks row 1 first and row 2 second; only which row is debited and which is credited changes.

In a general application, build a list of the two IDs, deduplicate if needed, sort ascending, and lock sequentially. Never rely on the client's input order.

### Java/Spring: Sort IDs Before Locking

```java
@Transactional
public void transfer(long fromId, long toId, BigDecimal amount) {
    List<Long> lockOrder = Stream.of(fromId, toId)
        .distinct()
        .sorted()
        .toList();

    Map<Long, Account> locked = new HashMap<>();
    for (Long id : lockOrder) {
        Account account = accountRepository.findByIdForUpdate(id)
            .orElseThrow(() -> new AccountNotFoundException(id));
        locked.put(id, account);
    }

    Account source = locked.get(fromId);
    Account destination = locked.get(toId);

    if (source.getBalance().compareTo(amount) < 0) {
        throw new InsufficientFundsException();
    }

    source.debit(amount);
    destination.credit(amount);
}
```

`findByIdForUpdate` should be implemented with the locking mechanism appropriate for your DBMS, such as `SELECT ... FOR UPDATE`. The entire operation must run within the same transaction. If both IDs are identical, business logic must handle that separately before debiting/crediting.

### Why Does Fixed Ordering Break the Cycle?

When every transaction always locks account 1 before account 2:

1. T1 acquires the lock on account 1.
2. T2 requests account 1 and waits, without holding the lock on account 2.
3. T1 acquires the lock on account 2, updates, and commits.
4. T2 acquires the lock on account 1, then locks account 2.
5. T2 updates and commits.

T2 waits only for T1; T1 never waits for T2. There is no reverse edge to form a cycle.

## 12. Fix 2: Shorten Transactions and Lock Hold Times

The longer a transaction runs, the more time locks have to block other sessions. Follow these rules:

- Never wait for user input after acquiring locks.
- Never call HTTP APIs, email providers, or shipping services while holding locks if they can be decoupled.
- Never perform long CPU-bound work or large file reads inside transactions.
- Acquire connections and begin transactions close to the moment writes are needed.
- Commit/roll back as soon as the atomic data portion completes.
- Avoid keeping a transaction open while a worker polls a queue or retries.

For example, instead of:

```text
BEGIN
  lock order
  call shipping API (3 seconds)
  write status
COMMIT
```

you can do:

```text
BEGIN
  update order
  insert outbox event
COMMIT

Post-commit worker:
  read outbox
  call shipping API with idempotency key
  write result in a separate transaction
```

An outbox avoids holding database locks while waiting on the network; idempotency lets the worker retry safely when call outcomes are uncertain.

## 13. Fix 3: Narrow Lock Scope with Appropriate Queries and Indexes

A SQL statement can lock or inspect a broader range than expected if it lacks an index or has non-selective filters. Exact lock scope depends on the DBMS, isolation level, and execution plan.

For instance, a query filtering orders by `customer_id` without a suitable index may scan extensive data. In InnoDB, access paths and isolation levels also affect gap/next-key locks. In SQL Server, lock escalation can widen lock granularity. In PostgreSQL, row-level locks and relation locks behave differently.

Do the following:

- Inspect execution plans and actual rows examined.
- Add indexes for relevant predicates/joins where beneficial.
- Avoid updating more rows than necessary.
- Choose an isolation level matching your business invariants.
- Check triggers and foreign keys because they can touch extra tables/rows.

Do not add indexes mechanically. New indexes increase write overhead and can introduce additional unique-key contention; verify against realistic workloads.

## 14. Fix 4: Reduce Lock Upgrades and Design Atomic Operations

Some deadlocks form when multiple transactions read with shared locks and then all attempt to upgrade to exclusive locks. When you know a row will be updated, consider acquiring the appropriate write lock upfront.

PostgreSQL example:

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE account_id = 1
FOR UPDATE;

-- Check and update within the same transaction.
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 1;

COMMIT;
```

If a rule can be expressed in one statement, a conditional update can also eliminate the gap between reading and writing:

```sql
UPDATE inventory
SET available = available - 1
WHERE product_id = 42
  AND available >= 1;
```

The application checks the updated row count. One row means successful deduction; zero rows means insufficient stock or product not found. Atomic statements do not solve all multi-row invariants, but they eliminate unnecessary read–check–write sequences.

## 15. Fix 5: Safely Retry Victim Transactions

Even after standardizing lock ordering, deadlocks can still happen due to triggers, foreign keys, other tables, or remaining write paths not yet updated. Applications must handle deadlock errors as retryable within appropriate boundaries.

Safe procedure:

1. Identify deadlock errors accurately by DBMS error code/SQLSTATE.
2. Roll back the current transaction or return it to a valid state per DBMS requirements.
3. Wait briefly using exponential backoff and jitter.
4. Start a fresh transaction.
5. Re-read data and re-run the entire business logic.
6. Bound total retry attempts and overall retry duration.
7. If retries are exhausted, return a handleable error or move the work to an appropriate queue.

Never re-run only the final SQL statement. Earlier read/check steps may have relied on state that is no longer true.

### Common Error Codes

| DBMS | Common deadlock indicator | Notes |
|---|---|---|
| PostgreSQL | SQLSTATE `40P01` | Transaction is aborted; must roll back before retrying |
| MySQL/InnoDB | Error `1213`, SQLSTATE `40001` | InnoDB typically rolls back the entire victim transaction |
| SQL Server | Error `1205` | Victim transaction is rolled back |
| Oracle | `ORA-00060` | Inspect trace; handle transaction per Oracle rollback scope and state |

Drivers may wrap errors inside other exceptions. Check vendor error codes or specific SQLSTATEs rather than matching message strings.

### Retry Pseudocode

```java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return transactionTemplate.execute(status -> {
            // Re-read data, validate conditions,
            // lock in fixed order, and update.
            return transferOnce(command);
        });
    } catch (RuntimeException ex) {
        if (!isDeadlock(ex) || attempt == maxAttempts) {
            throw ex;
        }

        sleepWithExponentialBackoffAndJitter(attempt);
    }
}
```

This snippet shows how to structure retries outside the transaction boundary. `transactionTemplate.execute` must start a fresh transaction on each attempt; never catch an exception and keep using a transaction already marked rollback-only.

### Never Blindly Retry External Side Effects

If a transaction both writes to the database and sends an email or calls a payment provider, retrying the whole method could send duplicate emails or double-charge. Move side effects outside the transaction using an outbox, use idempotency keys at providers, and deduplicate at consumers.

## 16. Verifying After the Fix

After fixing lock ordering and transaction boundaries, re-run the same two-session scenario.

### Fixed Scenario

Both Session A and Session B lock accounts in ascending order:

```sql
BEGIN;

SELECT account_id, balance
FROM deadlock_lab_accounts
WHERE account_id = 1
FOR UPDATE;

SELECT account_id, balance
FROM deadlock_lab_accounts
WHERE account_id = 2
FOR UPDATE;

-- Perform debit/credit according to transfer direction.

COMMIT;
```

In both sessions, row 1 is always locked first, then row 2. If A acquires row 1 first, B waits right at the row-1 step without holding row 2. Once A commits, B acquires both locks sequentially and completes. There is no wait cycle.

### Assertions to Verify

- Both transactions complete serially without deadlocking in this scenario.
- Balances are non-negative and total balance is conserved.
- No partial changes exist from failed transactions.
- No open transactions or idle-in-transaction sessions remain after the lab.
- If a transaction still deadlocks against another flow, new logs and graphs pinpoint where the remaining cycle lives.

For deeper verification, run many concurrent transfers across reversed account pairs using the same locking rule. After each batch, verify total balance is unchanged and no account went negative. Stress testing complements deterministic scenarios, though it does not replace inspecting deadlock graphs.

## 17. Did the Deadlock Truly Disappear?

Do not conclude a fix works just because one test run saw no errors. Compare before and after under the same workload and observe over a sufficiently long window.

| Metric | Before fix | Expected after fix |
|---|---|---|
| Deadlock count | Climbs with workload | Drops to 0 in fixed scenario or drops sharply in real workload |
| Lock wait duration | Waiters blocked in cycles | One-way waits may remain, but reversed-order cycles disappear |
| Transaction duration | Long lock-holding transactions | Decreases if transactions were shortened |
| Retry count | May rise due to deadlocks | Drops; remaining retries stay within limits |
| Throughput | Work lost to rollbacks/retries | More stable at the same load |
| p95/p99 latency | Spikes during deadlocks | Deadlock-induced spikes drop, though keep watching other causes |

If deadlocks still occur, capture the new graph and look for other objects/transactions. A fix for account pairs does not automatically resolve deadlocks caused by triggers, metadata locks, other tables, or inconsistent lock ordering in another write flow.

## 18. Investigation Checklist for Production Deadlocks

When a deadlock alert fires:

1. Record timestamp, request ID, session ID, and DBMS error code.
2. Save the deadlock graph/trace before diagnostic logs rotate.
3. Identify the victim transaction and all other transactions in the cycle.
4. Record the resource and lock mode for each edge.
5. Correlate SQL statements with endpoints, workers, batches, or triggers.
6. Compare lock acquisition orders across code paths.
7. Check whether indexes, predicates, foreign keys, or triggers acquire extra locks.
8. Choose the right fix: lock ordering, shorter transactions, indexing, or a different write model.
9. Ensure the application retries the entire transaction with bounded attempts and idempotency.
10. Re-run integration/load tests and monitor deadlock count, wait times, throughput, and tail latency.

Never kill sessions randomly or increase timeouts just to silence alerts. The deadlock detector chose a victim to break an existing cycle; what needs fixing is the reason transactions acquire resources in an order that forms wait loops.

## 19. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| A session waiting on a lock is a deadlock | One-way waiting is blocking; a deadlock requires a wait cycle |
| The aborted session is always the buggy transaction | The victim is chosen to break the cycle; other transactions also contributed to forming it |
| Increasing `lock_timeout` or `deadlock_timeout` fixes deadlocks | Timeouts only adjust wait/detection timing; they do not fix the lock order causing the cycle |
| Two UPDATE statements on the same table always deadlock | They deadlock only when hold/request relationships form a cycle |
| Locking only the child row being updated is enough | When transactions need multiple rows, locks must be acquired in a consistent order |
| One deadlock-free test proves the fix is complete | Test multiple orderings and workloads, and inspect deadlock graphs/logs |
| Retrying only the failed SQL statement is enough | Usually you must roll back and re-run the entire business unit |
| Retrying the entire method is always safe | External side effects can repeat; use an outbox and idempotency |
| Increasing the connection pool makes deadlocks disappear | More connections can increase contention; fix lock ordering and transactions instead |

## 20. Self-Check

**Scenario 1:** T1 holds a lock on row A and waits for row B held by T2. T2 is not waiting for any other lock. Is this a deadlock yet?

**Answer:** No. There is only the edge `T1 → T2`; once T2 commits and releases B, T1 proceeds. A reverse edge from T2 is required to form a cycle.

**Scenario 2:** T1 locks A then B; T2 locks B then A. What does the wait-for graph look like?

**Answer:** `T1 → T2 → T1`. T1 waits for B held by T2, and T2 waits for A held by T1. This is a deadlock.

**Scenario 3:** Why can we not assert Session A will always be the victim in the lab?

**Answer:** The DBMS selects the victim based on internal algorithms and cost estimates. The session sending the last statement that completes the cycle is not always aborted; outcomes can vary across runs and DBMSs.

**Scenario 4:** Two transfers move money in opposite directions. Which locking rule avoids reverse-order cycles?

**Answer:** Lock both accounts in ascending ID order regardless of which is source or destination. Every code path must follow the same order.

**Scenario 5:** PostgreSQL reports SQLSTATE `40P01`. What should the application retry?

**Answer:** Roll back the aborted transaction, start a new transaction, re-read data, re-check conditions, and re-run the entire business unit. Do not merely re-run the final statement.

**Scenario 6:** After fixing, T2 still waits for T1 on account row 1, yet deadlocks no longer occur. Can that be right?

**Answer:** Yes. T2 waits in one direction because T1 acquired the lock first; since T1 does not wait back on T2 and commits, T2 proceeds. That is normal blocking, not a deadlock.

**Scenario 7:** A deadlock graph shows the blocked statement updating `orders`, while the blocker's current SQL is `SELECT`. Can we conclude that `SELECT` acquired the blocking lock?

**Answer:** Not from the current SQL alone. The blocker may have executed a prior DML statement and then become idle or run another query within the same transaction. Inspect the transaction, prior SQL, and lock graph.

**Scenario 8:** A transaction deadlocks after already calling a payment provider. Is retrying the entire transaction safe?

**Answer:** Not if the provider may have already executed the charge and does not deduplicate retries. Use a stable idempotency key at the provider, persist intent, and decouple side effects via outbox/saga; reconcile state before retrying.

When handling deadlocks, reproduce them with two independent sessions, confirm wait relationships form a cycle, save the graph/trace, and trace lock acquisition order. Fix the root cause using consistent lock ordering, short transactions, and tight query scopes; then re-run the scenario and measure deadlocks, blocking, retries, and latency. A deadlock resolved by the detector is merely a recovered failure; the goal of this exercise is eliminating reproducible cycles and ensuring the application recovers safely when conflicts still occur.

## References

- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html)
- [MySQL 8.0 — InnoDB Deadlocks](https://dev.mysql.com/doc/refman/8.0/en/innodb-deadlocks.html)
- [MySQL 8.0 — Performance Schema Data Lock Waits](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-data-lock-waits-table.html)
- [SQL Server — Deadlocks Guide](https://learn.microsoft.com/en-us/sql/relational-databases/sql-server-deadlocks-guide)
- [SQL Server — system_health Extended Events Session](https://learn.microsoft.com/en-us/sql/relational-databases/extended-events/use-the-system-health-session)
- [Oracle Database — ORA-00060](https://docs.oracle.com/en/error-help/db/ora-00060/)
