# Lock Waits, Timeouts, and Deadlocks

In a Java application with persistent data storage, multiple HTTP requests, background jobs, and transactions can read or update the same dataset concurrently. The database must coordinate these activities to preserve correctness: a transaction may experience a **lock wait** due to a lock held by another transaction; waiting too long can trigger a **timeout**; and transactions waiting on one another in a cycle can create a **deadlock**.

All three phenomena can make a repository call slow or fail, yet their causes and remedies differ. A lock wait may finish normally once the lock holder commits. A timeout is a time limit enforced at a specific layer. A deadlock is a dependency cycle leaving transactions unable to progress without intervention to break the cycle.

This lesson sits in the **Concurrency Control** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, the module helping learners design Java persistence boundaries—from queries and indexes to transactions, isolation, connection failures, and performance tuning. Hands-on examples use PostgreSQL and compare with MySQL/InnoDB, SQL Server, and Oracle to clarify DBMS-specific boundaries.

## 1. Learning Objectives

After this lesson, you can:

1. Explain locking mechanisms, lock duration, and why a transaction must wait.
2. Distinguish normal lock waits, lock timeouts, statement timeouts, transaction timeouts, connection timeouts, and deadlocks.
3. Draw a *wait-for graph* to spot deadlock cycles.
4. Build two-session experiments for lock waits and deadlocks, and understand how the engine selects a transaction to abort.
5. Use PostgreSQL session views to identify who is waiting on whom and why.
6. Write Java/JDBC operations that keep transactions short, lock in a consistent order, and retry at the right boundary.
7. Choose contention-reduction measures aligned with consistency requirements and real workload.

## 2. Lock Mechanisms and Why Waits Happen

A *lock* is a synchronization mechanism a DBMS uses to coordinate access to a resource. Resources can be rows, index keys, value ranges, pages, tables, schema objects, or metadata. Not every DBMS shares the exact same lock types or compatibility tables.

Suppose the database has a test accounts table:

~~~sql
CREATE TABLE accounts (
    id      BIGINT PRIMARY KEY,
    balance NUMERIC(14, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (id, balance)
VALUES (1, 500.00), (2, 700.00);
~~~

**Session A:**

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 1;

-- A has not executed COMMIT/ROLLBACK yet; the write lock on row 1 stays held.
~~~

**Session B:**

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance + 100
WHERE id = 1;

-- B normally must wait on the conflicting lock held by A.
~~~

Once A runs `COMMIT` or `ROLLBACK`, B can proceed after the lock is released. B waiting **is not an error itself**; it is the mechanism preventing two transactions from mutating the same data unchecked.

### 2.1. Regular Reads Do Not Always Wait on Writes

Many DBMSs support **MVCC** (*multiversion concurrency control*), retaining data versions so read queries can observe committed data appropriate to their isolation level.

In PostgreSQL under `READ COMMITTED`, a regular `SELECT` can read the older committed version while A is updating the row. However, `UPDATE`, `DELETE`, and `SELECT ... FOR UPDATE` on the same row may need to wait. Read queries can also be affected by table locks or conflicting DDL.

In engines using different locking strategies, behavior may differ. **There is no universal rule that `SELECT` always blocks or never blocks `UPDATE`.** You must check the engine, isolation level, SQL statement type, and lock mode.

### 2.2. Compatible and Conflicting Locks

DBMSs define multiple lock modes. Some can coexist, while others conflict:

- Multiple compatible reads can run concurrently.
- Two writes on the same row normally coordinate via locks or equivalent concurrency control.
- A write lock can block conflicting write requests or protective locking reads.
- DDL operations can require table/metadata locks and affect even plain queries.
- In certain DBMSs and conditions, range or gap locks can block inserting new rows.

For example, names such as `ACCESS EXCLUSIVE` (PostgreSQL), *next-key lock* (InnoDB), and *key-range lock* (SQL Server) describe distinct mechanisms and should not be treated as identical lock types.

### 2.3. Locks Can Outlive the `UPDATE` Statement Itself

In explicit transactions, write locks are normally held until `COMMIT` or `ROLLBACK`. Consequently, code structured like this is hazardous for performance:

~~~text
BEGIN
  UPDATE balance                        -> acquires lock
  HTTP call to external service         -> transaction stays open
  slow processing in Java               -> lock may stay held
  waiting for external response         -> other requests keep queuing
COMMIT                                  -> transaction ends
~~~

Leaving a transaction open with no SQL executing makes the session appear as **`idle in transaction`**. A session that appears to be "doing nothing" can still hold vital locks and build a queue behind it.

## 3. Distinguishing Lock Wait, Timeout, and Deadlock

### 3.1. One-Way Lock Wait: Can Resume

~~~text
Transaction A: holds lock on row X
Transaction B: wants lock on X -> WAIT

Relation: B -> A  (B waits on A)

A COMMIT / ROLLBACK
        |
        v
B can acquire the lock and proceed.
~~~

If A can still progress and finish, this is just a **normal lock wait**, even if wait duration is long. Behind B, requests C, D, and E can queue up too, creating a *lock convoy*.

### 3.2. Deadlock: Circular Waiting

~~~mermaid
flowchart LR
    A["Transaction A: holds X, needs Y"]
    B["Transaction B: holds Y, needs X"]
    A -->|"A waits on B"| B
    B -->|"B waits on A"| A
~~~

The graph has two edges: `A → B` and `B → A`. A cannot finish because it needs the lock held by B, while B cannot finish because it needs the lock held by A. Left waiting on each other, neither can break the cycle.

A DBMS with a **deadlock detector** picks one transaction as a *victim*, canceling or rolling it back per engine rules so the other can proceed. Cycles can involve more than two transactions and do not exclusively involve row locks.

### 3.3. A Timeout Does Not Prove a Deadlock Happened

A **timeout** occurs when a configured duration limit is exceeded. Transaction B can time out waiting on A during long processing **with no cycle present**. Conversely, the detector can spot a deadlock and abort one party before any lock timeout is reached.

| Situation | Wait Cycle Exists? | Outcome |
|---|---|---|
| B waits on A, A can finish | No | A releases lock, B proceeds |
| B waits on A past configured threshold | Not necessarily | B may hit a lock timeout |
| A waits on B, B waits on A | Yes | Detector may abort a victim |
| Query runs long due to I/O/CPU | Not necessarily lock-related | May hit statement/query timeout |
| Pool out of idle connections | Not a DB lock graph | App hits connection acquisition timeout |

**Starvation** is another distinct concept: a request is repeatedly denied service due to scheduling policies or newer requests jumping ahead, even without a fixed wait cycle.

## 4. Lock-Wait Experiments in PostgreSQL

Run using **two independent SQL connections** in a test environment. Never use production data to deliberately trigger blocking/deadlocks. If reusing the `accounts` table above, verify no stale test transactions remain open first.

### 4.1. Observing a Wait Followed by Continuation

**Session A:**

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance + 10
WHERE id = 1;

-- Keep transaction open, do not COMMIT yet.
~~~

**Session B:**

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance + 20
WHERE id = 1;

-- This UPDATE pauses waiting on A.
~~~

Then run in **Session A**:

~~~sql
COMMIT;
~~~

B resumes and returns its update count. End B explicitly with `COMMIT` or `ROLLBACK`. When observing across sessions, you can open a third Session C to query `pg_stat_activity` and `pg_blocking_pids` as shown in the diagnostics section.

### 4.2. Lock Timeout Bounding Wait Time

In PostgreSQL:

~~~sql
-- Session A holds the lock on row 1.

-- Session B:
BEGIN;
SET LOCAL lock_timeout = '2s';

UPDATE accounts
SET balance = balance + 20
WHERE id = 1;

-- If the lock is not granted before timeout:
-- ERROR: canceling statement due to lock timeout
-- SQLSTATE: 55P03

ROLLBACK;
~~~

`SET LOCAL` applies to the current transaction. `lock_timeout` bounds **time spent waiting to acquire a lock**, not total query execution time. After a SQL error inside a PostgreSQL transaction, the transaction normally enters an **aborted** state and needs `ROLLBACK`; never assume the transaction remains usable.

### 4.3. Two-Session Deadlock with Opposite Lock Order

Start from `accounts` containing rows `id = 1` and `id = 2`. Run in the exact interleaved order.

**Session A locks row 1:**

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance + 10
WHERE id = 1;
~~~

**Session B locks row 2:**

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance + 20
WHERE id = 2;
~~~

**Session A tries updating row 2, blocking on B:**

~~~sql
UPDATE accounts
SET balance = balance + 10
WHERE id = 2;
~~~

**While A is still waiting, Session B tries updating row 1:**

~~~sql
UPDATE accounts
SET balance = balance + 20
WHERE id = 1;
~~~

~~~text
A: UPDATE id=1  -> holds X
B: UPDATE id=2  -> holds Y
A: UPDATE id=2  -> waits on B
B: UPDATE id=1  -> waits on A
                  -> A <-> B, deadlock cycle
~~~

PostgreSQL detects this and reports to one session:

~~~text
ERROR: deadlock detected
SQLSTATE: 40P01
~~~

**You cannot predict in advance whether A or B becomes the victim.** Once one transaction is aborted and rolled back, the other can proceed. After the experiment, close or cleanly rollback/commit both transactions. Never mistake one side succeeding after the other failed for both business operations having succeeded.

PostgreSQL's `deadlock_timeout` parameter controls how long to wait before checking for deadlocks. It is an operational detection threshold, **not** a request processing time limit. If `lock_timeout` is very short, a query may cancel before the deadlock detector fires.

## 5. Types of Timeouts in Java Systems

In incident reports, saying "timeout" alone is too vague to diagnose the cause. Know which layer timed out:

| Timeout Type | What Does It Limit? | Example | Meaning |
|---|---|---|---|
| **Connection acquisition** | Waiting for a free connection from the pool | Pool exhausted | Query may never have been sent |
| **Connection establishment** | Opening network/DB connection | DB unreachable | Not a lock wait |
| **Lock wait** | Waiting to be granted a lock | PostgreSQL `lock_timeout` | Query may run fast once lock is granted |
| **Statement / query** | Executing a SQL statement | PostgreSQL `statement_timeout`, JDBC `setQueryTimeout` | Usually includes lock wait time |
| **Transaction** | Duration of the entire transaction per engine/framework policy | Spring transaction timeout | Enforcement varies by transaction manager |
| **Socket / read** | Waiting for network bytes | Driver socket timeout | May not know whether `COMMIT` happened |

PostgreSQL example:

~~~sql
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';

UPDATE accounts
SET balance = balance + 1
WHERE id = 1;

COMMIT;
~~~

Here, if `UPDATE` waits on a conflicting lock longer than two seconds, the lock limit trips. If the lock is acquired quickly yet data processing drags on, the statement limit trips. If `statement_timeout` is shorter than `lock_timeout`, the statement timeout triggers first, masking the distinct lock limit.

These limits **do not automatically constitute an end-to-end SLA for an HTTP request**, since requests also include pool waits, authentication, networking, Java processing, and other steps.

### 5.1. Timeout Errors Can Trigger Different Rollback Scopes

In PostgreSQL, a statement error inside a transaction normally marks the transaction aborted until rolled back (barring suitable savepoint handling). In InnoDB, a **row lock wait timeout** under common default settings rolls back only **the current statement**, whereas a deadlock typically rolls back **the entire transaction**. Policies vary by engine and configuration.

If a business action requires all three write statements to succeed together, never catch a timeout on the third statement and accidentally commit the first two. The service layer must decide the fate of **the entire atomic unit of work**, aligned with the DBMS's actual transaction state.

## 6. Diagnosing Waiting Sessions and Blockers in PostgreSQL

### 6.1. Querying `pg_stat_activity`

Inspecting sessions in the current database:

~~~sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.xact_start,
    a.query_start,
    pg_blocking_pids(a.pid) AS blocking_pids,
    a.query
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
ORDER BY a.xact_start NULLS LAST, a.query_start NULLS LAST;
~~~

Interpret the output with these questions:

- Are any sessions showing `wait_event_type = 'Lock'`? What is the exact `wait_event`?
- Which PIDs does `pg_blocking_pids(pid)` report as blocking?
- Is the blocker executing SQL or `idle in transaction`?
- How long has the transaction been open since `xact_start`?
- Does `query` show running SQL or the most recent statement? For idle sessions, it is normally the last query executed.
- Is there a correlation between `application_name`, request IDs, and failing endpoints?

An empty `blocking_pids` result does not prove the system is healthy; a session might wait on a different resource, have finished waiting by the time of measurement, or involve dependencies needing other tools. Role permissions can also restrict visible details.

### 6.2. Listing Waiter–Blocker Pairs

~~~sql
SELECT
    waiting.pid AS waiting_pid,
    waiting.wait_event_type,
    waiting.wait_event,
    waiting.query AS waiting_query,
    blocking.pid AS blocking_pid,
    blocking.state AS blocking_state,
    blocking.xact_start AS blocking_xact_start,
    blocking.query AS blocking_last_query
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL unnest(pg_blocking_pids(waiting.pid))
    AS blocker(pid)
JOIN pg_stat_activity AS blocking
  ON blocking.pid = blocker.pid
WHERE waiting.datname = current_database();
~~~

This query gives a **point-in-time** view. Sessions can commit, roll back, or switch queries immediately afterward. Special blockers (such as prepared transactions) may not appear as regular PID joins; use additional investigation tools if details look incomplete.

You can check `pg_locks` for resources and lock modes, yet **do not infer blockers solely by naively self-joining `pg_locks`**: lock compatibility, wait queues, and internal locks complicate manual deduction. In PostgreSQL, `pg_blocking_pids` is the proper starting point for identifying who blocks whom.

### 6.3. Finding the Root Cause

~~~text
Payment update API is slow
       |
       v
PID 3810 is in WAIT state of type Lock
       |
       v
pg_blocking_pids(3810) -> [3790]
       |
       v
PID 3790 is idle in transaction, very old xact_start
       |
       v
Locate request/job holding transaction open without finishing
       |
       v
Fix transaction boundary / code path / blocking query
~~~

Raising timeouts can mask temporary failures yet **never cures** unreasonably held locks. Force-terminating a lock-holding session is an operational action that rolls back active work; assess impact and follow incident response procedures.

### 6.4. Metrics to Combine

- Lock wait time per query and endpoint; counts of `40P01` and `55P03`.
- Transaction age, `idle in transaction` session count, and query duration.
- p95/p99 request latency, active connection counts, and pool wait times.
- Retry counts, rollback counts, and consecutive failed transactions.
- SQLSTATE, vendor error code, transaction name, and request/trace ID.
- Engine deadlock logs and relevant query plans, where permissions allow.

Avoid logging sensitive parameters or full customer payloads in diagnostic logs.

## 7. Key Differences Across DBMSs

| DBMS | Common Lock-Wait / Timeout Controls | Deadlock Signal | Important Caveats |
|---|---|---|---|
| **PostgreSQL** | `lock_timeout`, `statement_timeout` | SQLSTATE `40P01` | A statement error in a transaction normally aborts the transaction until rollback |
| **MySQL/InnoDB** | `innodb_lock_wait_timeout` for many row-lock waits; `NOWAIT` and `SKIP LOCKED` in supporting versions | Usually error `1213`, SQLSTATE `40001` | Deadlocks normally roll back the whole transaction; row lock wait timeout usually rolls back only the statement by default |
| **SQL Server** | `SET LOCK_TIMEOUT` sets lock wait limit in milliseconds | Deadlock victim usually error `1205` | Post-error transaction state depends on error type/settings; handle explicitly |
| **Oracle Database** | Some locking clauses support `NOWAIT` and `WAIT n` | Deadlock usually `ORA-00060` | Rollback scope and transaction state depend on error type; never assume PostgreSQL semantics |

These are common signals, not an exhaustive catalog. Verify against your exact **engine version, driver, isolation level, and statement type**.

PostgreSQL and InnoDB use MVCC for many reads. SQL Server offers lock-based isolation as well as row-versioning options depending on configuration. Thus whether a `SELECT` blocks a writer can differ markedly across engines.

## 8. Causes of Deadlocks and How to Reduce Them

### 8.1. Standardizing Lock Acquisition Order

Suppose two transfer requests run in opposite directions:

~~~text
Request R1: lock account 1 -> lock account 2
Request R2: lock account 2 -> lock account 1
~~~

If both requests always lock accounts in **ascending ID order**, cycles from this pair can be avoided:

~~~text
Request R1: lock account 1 -> lock account 2
Request R2: lock account 1 -> lock account 2
~~~

PostgreSQL example:

~~~sql
BEGIN;

-- All code paths follow ascending order:
SELECT id FROM accounts WHERE id = 1 FOR UPDATE;
SELECT id FROM accounts WHERE id = 2 FOR UPDATE;

-- Verify conditions and update data in the same transaction.
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;

COMMIT;
~~~

This illustrates lock ordering, **not a complete money-transfer service**. All related write paths must agree on ordering, including table ordering when touching multiple tables. Ordering one pair of rows does not prove deadlocks cannot arise from foreign keys, triggers, metadata, or other resources.

### 8.2. Shortening Transaction Hold Times

Common causes of bloated transactions include:

- Making HTTP calls, sending emails, or waiting on third parties after acquiring locks.
- Heavy CPU processing while a transaction remains open.
- Starting a transaction and waiting for user confirmation.
- Packing too many writes or scanning excessive unneeded data in one transaction.
- Catching exceptions without promptly rolling back and closing connections.

Prefer preparing inputs before starting the transaction, opening the transaction close to the atomic DB work, and committing or rolling back promptly. When events must publish after commit, consider a **transactional outbox** rather than calling external systems while holding locks.

### 8.3. Optimizing Filter Predicates and Indexes

An unselective `UPDATE` or `SELECT ... FOR UPDATE` can read, lock, or contend on far more resources than intended. In InnoDB, index type and access path govern which records/gaps get locked; in PostgreSQL, updated row scope and execution duration still affect contention.

~~~sql
UPDATE jobs
SET state = 'RUNNING'
WHERE tenant_id = 10
  AND state = 'READY';
~~~

If this updates tens of thousands of jobs, it holds many locks. Consider suitable indexes, smaller batches, or a job-claiming protocol—noting that splitting one operation across multiple transactions **changes atomicity**, so business rules must allow it.

### 8.4. Hot Data Causing Real Contention

A global counter row, central balance, or shared status record may be written concurrently by thousands of transactions. In such cases, lock ordering alone cannot remove contention on that hot row.

Consider batching updates, sharding counters if delayed aggregation is acceptable, atomic `UPDATE counter = counter + 1`, job partitioning, or redesigning the data model. Any optimization must still preserve business, audit, and consistency requirements.

## 9. `NOWAIT` and `SKIP LOCKED`

### 9.1. `NOWAIT`: Refusing to Wait on a Lock

PostgreSQL:

~~~sql
BEGIN;

SELECT id, balance
FROM accounts
WHERE id = 1
FOR UPDATE NOWAIT;

-- If a conflicting lock exists, fails immediately instead of waiting long.
ROLLBACK;
~~~

`NOWAIT` fits when a caller can handle "busy, please retry later." Never treat a lock-acquisition failure as proof that the row does not exist. After a SQL error inside a PostgreSQL transaction, handle the aborted transaction state cleanly.

### 9.2. `SKIP LOCKED`: Skipping Busy Work Items

A queue worker might use:

~~~sql
BEGIN;

SELECT id
FROM jobs
WHERE state = 'READY'
ORDER BY created_at, id
LIMIT 1
FOR UPDATE SKIP LOCKED;

-- If a row is returned: UPDATE state = 'RUNNING' for the same id
-- right inside this transaction.

COMMIT;
~~~

Rows with conflicting locks are skipped, letting other workers grab the next job. This works well for independent **job claiming**, yet gives an **incomplete view** and does not guarantee strict global ordering. Never use `SKIP LOCKED` for financial checks, exact totals, or conclusions relying on skipped rows.

You still need claim protocols, leases/timeouts, and dead-worker recovery; running `SELECT` then `COMMIT` without updating the job state allows another worker to pick up the same job.

## 10. Java/JDBC: Short Transactions, Consistent Locks, and Retries

Transaction boundaries belong to connections and transaction managers. When a business action needs multiple SQL statements to act atomically, run them on one transaction with explicit `commit` and `rollback`.

### 10.1. JDBC Pattern Locking Two Accounts in ID Order

This snippet illustrates PostgreSQL, not a complete financial service. Business checks are enforced via a conditional `UPDATE` in the same transaction:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transferOnce(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (fromId == toId || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean oldAutoCommit = connection.getAutoCommit();
            try {
                connection.setAutoCommit(false);

                // PostgreSQL: bound lock waits for this transaction.
                try (Statement s = connection.createStatement()) {
                    s.execute("SET LOCAL lock_timeout = '2s'");
                }

                lockAccount(connection, Math.min(fromId, toId));
                lockAccount(connection, Math.max(fromId, toId));

                try (PreparedStatement debit = connection.prepareStatement(
                        "UPDATE accounts SET balance = balance - ? "
                      + "WHERE id = ? AND balance >= ?")) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);
                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException("Insufficient balance");
                    }
                }

                try (PreparedStatement credit = connection.prepareStatement(
                        "UPDATE accounts SET balance = balance + ? "
                      + "WHERE id = ?")) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);
                    if (credit.executeUpdate() != 1) {
                        throw new IllegalStateException("Account not found");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                // Depending on driver/pool, cleanup may need its own error handling
                // so it does not mask the original exception.
                connection.setAutoCommit(oldAutoCommit);
            }
        }
    }

    private static void lockAccount(Connection connection, long id)
            throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(
                "SELECT id FROM accounts WHERE id = ? FOR UPDATE")) {
            statement.setLong(1, id);
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new IllegalStateException("Account not found: " + id);
                }
            }
        }
    }
}
~~~

This locks the lower ID first, updates inside one transaction, and rolls back if any required step fails. Production systems still need idempotency, unique transaction IDs, auditing, currency rules, authorization, a transaction manager, and handling for indeterminate `COMMIT` outcomes. Do not copy `SET LOCAL` verbatim to other DBMSs.

With connection pools, restoring `autoCommit`/session properties must obey pool contracts. If cleanup throws, preserve the original exception; broken connections must not be returned to the pool as healthy.

### 10.2. Retrying the Entire Transaction

PostgreSQL can report `40P01` (deadlock detected) or `40001` (serialization failure). When business rules allow, retry **the entire transaction** in a fresh execution. A sound retry structure:

~~~text
for attempt = 1 .. MAX_ATTEMPTS:
    try:
        BEGIN new transaction
        read fresh business state
        validate invariants
        acquire locks in defined order
        write changes
        COMMIT
        return success
    catch recognized transient concurrency failure:
        ROLLBACK if transaction is still active
        if last attempt: return meaningful failure
        bounded backoff + jitter
        retry all steps on a new transaction
~~~

Never retry only the last `UPDATE` inside a broken transaction. Avoid unbounded retries, which worsen contention pressure.

`55P03` (lock not available or lock timeout) is not automatically retryable in all scenarios: UI calls using `NOWAIT` may prefer returning "busy," whereas background jobs may retry on a later cycle.

### 10.3. Classifying Errors Before Acting

| PostgreSQL SQLSTATE | Common Meaning | Handling Direction |
|---|---|---|
| `40P01` | Deadlock detected | Roll back, retry entire transaction when appropriate |
| `40001` | Serialization failure | Retry entire transaction under bounded policy |
| `55P03` | Lock unavailable or lock timeout | Return "busy" or retry depending on SLA and business rules |
| `57014` | Query canceled, e.g., statement timeout or external cancel | Determine root cause before retrying |
| Other data/constraint codes | Invalid data or invariant violation | Usually requires business handling, never blind retries |

In JDBC, retrieve SQLSTATE via `SQLException.getSQLState()`; vendor error codes for MySQL/SQL Server/Oracle must be handled per driver. Do not catch every `SQLException` and loop: syntax errors, permission errors, constraint violations, and dropped connections each need distinct handling.

**Ambiguous commit:** if the connection drops after sending `COMMIT` and before receiving the reply, the app cannot always tell whether the DB committed. Blindly retrying a payment can double-charge. Use stable operation IDs, unique constraints, idempotency, and reconciliation.

### 10.4. Spring Transactions and Retry Frameworks

Example:

~~~java
@Transactional(timeout = 5)
public void postTransfer(TransferCommand command) {
    // Repositories participate in the same Spring-managed transaction.
    // Avoid slow network I/O and non-DB side effects while holding locks.
}
~~~

`timeout = 5` is interpreted by the transaction manager; it does not equate automatically to PostgreSQL `lock_timeout` or pool acquisition timeout. When using a retry framework, ensure **each retry opens a fresh transaction**. Retrying inside an already-failed transaction does not restore transaction validity.

With standard Spring AOP proxies, internal calls within the same bean may bypass the proxy so the annotation is not applied as expected. Test actual transaction boundaries before relying on them to guard invariants.

## 11. Practical Troubleshooting Playbook

| Symptom | First Check | Remediation |
|---|---|---|
| Slow API, `wait_event_type = 'Lock'` | Blocker PID, state, and transaction age | Fix long transactions and lock-holding code paths |
| Frequent `40P01` on bidirectional transfers | Lock order across code paths | Standardize lock acquisition order |
| Frequent `55P03` errors | Is `lock_timeout` too short? Who is the query waiting on? | Reduce contention, tune timeout per SLA |
| Job queue workers colliding on one row | Can they validly claim other jobs? | Consider `SKIP LOCKED` and lease protocols |
| `UPDATE` affects many rows | Are suitable indexes and selective predicates present? | Narrow lock scope where business rules allow |
| Pool timeout before query is sent | Are pool connections held by long transactions? | Check leaks, connection hold times, load |
| Retries duplicate side effects | Are emails/payments inside the retry loop? | Use idempotency and outbox |
| Connection lost right at commit | Do you know if commit succeeded? | Reconcile by operation ID before resending |

Systematic troubleshooting steps:

1. Identify the request/job, SQL statement, transaction, and timeout/error type.
2. Measure waiting session count, lock-holding PIDs, transaction age, and wait duration.
3. Locate the contending code paths, lock ordering, and query predicates.
4. Fix the root cause: shorten transactions, standardize ordering, relieve hot rows, or tune SQL/indexes.
5. Verify with controlled concurrent schedules, not just sequential single-request runs.
6. Monitor p95/p99, deadlock count, lock wait time, pool usage, and retry count after deploying.

## 12. Practice Questions and Exercises

**Exercise 1 — Deadlock or normal wait?** T1 locks row X and then makes a 30-second HTTP call. T2 needs lock X and blocks. Is this definitely a deadlock?

*Hint:* No. There may only be edge `T2 → T1`, while T1 is not waiting on any lock from T2. Release transactions promptly and avoid HTTP calls while holding locks.

**Exercise 2 — Two-row cycle.** T1 locks X then waits on Y; T2 locks Y then waits on X. Does raising `lock_timeout` to one minute help?

*Hint:* It does not break the cycle; the detector can still pick a victim. Standardize lock ordering for X/Y and still prepare retries for conflicts.

**Exercise 3 — InnoDB error.** The first two SQL statements in a transaction succeed; the third hits a row lock wait timeout. Can you be sure the first two rolled back?

*Hint:* No. Under common InnoDB defaults, lock wait timeout rolls back only the current statement. Atomic business operations must roll back the entire transaction when a mandatory step fails.

**Exercise 4 — Pool timeout.** An API times out waiting to borrow a connection before its SQL ever runs. Is DB `lock_timeout` the direct cause of that error?

*Hint:* No. That is a pool timeout. Other connections might be tied up by DB lock waits, so identify the exact error site and trace the indirect cause.

**Exercise 5 — Reading blockers.** PostgreSQL shows PID 123 waiting on `Lock`, `pg_blocking_pids(123)` returns `[456]`, and PID 456 has been `idle in transaction` for two minutes. What is the next step?

*Hint:* Identify PID 456's request/job, which statement acquired the lock, and why the transaction did not finish. Fix the code path keeping the transaction open; raising timeouts only masks symptoms.

**Exercise 6 — `SKIP LOCKED`.** A worker skips the oldest locked job and grabs the next one. Can this technique be used to sum financial transactions at a point in time?

*Hint:* No. `SKIP LOCKED` skips rows and yields an incomplete view; it is meant for dispatching independent work items.

**Exercise 7 — Retries and side effects.** T1 sends a confirmation email, then the DB transaction hits `40P01`, and the service retries the whole flow. What is the design bug?

*Hint:* The sent email is a non-DB side effect that can be sent repeatedly. Decouple publishing from the transaction using an outbox/idempotency, retrying only reversible/controlled steps.

## 13. Key Takeaways

- **Lock wait** means waiting for a conflicting lock; the transaction can resume once the holder finishes.
- **Timeouts** bound duration at specific layers: pool, network connect, SQL statement, lock wait, or transaction. Fixing properly requires classifying properly.
- **Deadlock** is a wait cycle among transactions; the detector may abort a victim. Do not equate every slow query with a deadlock.
- **Prevent** via short transactions, consistent lock ordering, selective queries, and managing hot rows; still design error handling since contention cannot be eliminated entirely.
- **Java persistence layers** must roll back the right scope, retry **entire transactions** when appropriate, bound attempts, and guard external side effects with idempotency.

Effective concurrency control does not mean every transaction runs with zero waits. The goal is to **uphold data invariants, detect and handle contention within bounds, release resources promptly**, and sustain stable latency and throughput as application load grows.
