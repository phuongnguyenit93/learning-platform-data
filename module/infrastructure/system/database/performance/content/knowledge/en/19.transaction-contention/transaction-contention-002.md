# Row Locks, Table Locks, and Identifying Contention Hotspots

## Lesson Objectives

When multiple transactions access data concurrently, the DBMS must coordinate access to protect consistency. A transaction may have to wait because another transaction is holding a lock on a row, a table, or a shared resource. Without identifying the exact lock scope and the session holding the lock, optimizing SQL or adding hardware resources may fail to address the root cause of the slowdown.

In the **Transactions and Contention** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains how row locks and table locks work, how to identify contention hotspots, and how to investigate blocking relationships between sessions. The **DATABASE_PERFORMANCE** module develops a methodology for database performance optimization grounded in workload measurement, execution plans, statistics, and data access mechanisms; topics include index design, SQL tuning, identifying transaction contention, I/O bottlenecks, memory, and verifying results after tuning. Accordingly, resolving lock contention requires combining session telemetry, lock modes, transaction duration, execution plans, and before/after load measurements.

After this lesson, you will be able to:

- Distinguish row locks, table locks, and non-lock waits.
- Explain why an ordinary read statement may not block an update in an MVCC-based DBMS.
- Recognize contention hotspots such as a continuously updated row, a frequently contended key group, or DDL holding a table lock.
- Reconstruct waiter/blocker relationships and locate the root blocker session.
- Use PostgreSQL system views to inspect waiting sessions, lock modes, transaction age, and related SQL statements.
- Select contention reduction strategies by shortening transactions, standardizing lock acquisition order, partitioning load, or using bounded waits.
- Verify outcomes using lock wait time, p95/p99 latency, throughput, deadlock count, and system resource usage.

## 1. What Is Lock Contention?

**Lock contention** occurs when a transaction needs to acquire a lock that is currently held by another transaction in a conflicting mode. The requesting transaction must wait until the lock is released, the request times out, or the DBMS detects a deadlock and aborts one transaction to break the wait cycle.

For example, two customers simultaneously buy the last item in stock. Both transactions attempt to decrement `available` from 1 to 0. Without coordination, the system could oversell inventory. Locks serialize conflicting changes to uphold business rules.

Lock contention is a necessary cost when transactions genuinely conflict. Optimization aims to reduce lock hold duration, reduce the number of transactions competing for the same resource, and narrow the scope of work inside a transaction while preserving correctness.

### 1.1. Distinguishing Three Concepts

| Concept | Meaning | Common symptoms |
|---|---|---|
| Lock | Mechanism coordinating resource access permissions | One session holds a lock; another requests a conflicting lock |
| Blocking | One session must wait for another to release a resource | Waiter and blocker relationship exists; wait event belongs to Lock category |
| Deadlock | Sessions form a wait cycle that cannot progress on its own | DBMS detects a dependency cycle and usually aborts one transaction |

A blocking chain can resolve when the blocking session completes. A deadlock is a special case involving a cycle. Not every prolonged lock wait is a deadlock, and not every slow query is caused by locks.

### 1.2. Lock Waits Differ from Other Wait Types

A session can be slow because it is waiting on I/O, log writes, memory allocation, internal synchronization, network, or the client application receiving results. In PostgreSQL, `pg_stat_activity.wait_event_type` helps classify waits. A value of `Lock` indicates the backend is waiting for a lock managed by the lock manager; categories such as `IO`, `LWLock`, `BufferPin`, `Client`, or `IPC` reflect different wait mechanisms.

Do not conclude lock contention solely from long query duration. Confirm session state, `wait_event_type`, `wait_event`, and blocker relationships. If the session is consuming CPU or waiting on I/O, the remediation will be different.

## 2. Row-Level Locks

Row locks protect specific data rows when a transaction performs a locking read or modifies data. They allow non-conflicting transactions touching different rows to proceed concurrently, rather than locking the entire table for every operation.

For example, two transactions updating two different accounts can usually proceed in parallel:

```sql
-- Transaction A
BEGIN;
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 101;
COMMIT;

-- Transaction B
BEGIN;
UPDATE accounts
SET balance = balance + 50
WHERE account_id = 202;
COMMIT;
```

If the two transactions do not touch the same row or another conflicting resource, they usually do not wait on each other's row locks. However, both still acquire an appropriate table-level lock for the `UPDATE` statement, and they may contend on other resources such as index pages, buffers, WAL, or CPU.

### 2.1. Row Locks in PostgreSQL and MVCC

PostgreSQL uses MVCC so transactions read data versions consistent with their snapshot. An ordinary `SELECT` acquires no row lock and is generally not blocked by an `UPDATE` modifying a row; conversely, an `UPDATE` does not have to wait for ordinary `SELECT` statements to finish.

This does not mean PostgreSQL uses no locks during reads. An ordinary `SELECT` acquires a table-level `ACCESS SHARE` lock to protect the relation from certain conflicting DDL operations. This lock is compatible with regular DML operations, but conflicts with `ACCESS EXCLUSIVE` locks such as many forms of `ALTER TABLE` or `TRUNCATE`.

Operations such as `UPDATE`, `DELETE`, `SELECT FOR UPDATE`, and `SELECT FOR SHARE` can create row-level locks. Row locks are typically held until the transaction ends via `COMMIT` or `ROLLBACK`, not merely until the SQL statement completes. Therefore, a very fast `UPDATE` inside a transaction that remains open can continue holding locks and blocking other sessions.

### 2.2. Row Lock Modes in PostgreSQL

PostgreSQL provides four common row lock modes:

| Clause | Purpose | General conflict behavior |
|---|---|---|
| `FOR KEY SHARE` | Prevents other transactions from deleting the row or changing referenced key values in a conflicting way | Lightest; can remain compatible with updates that do not modify key columns |
| `FOR SHARE` | Protects the row from conflicting updates or deletes for the duration of the transaction | Conflicts with stronger update modes such as `NO KEY UPDATE` and `UPDATE` |
| `FOR NO KEY UPDATE` | Locks the row for updates that do not change keys referenced by foreign keys | Conflicts with `SHARE`, `NO KEY UPDATE`, and `UPDATE` |
| `FOR UPDATE` | Strong lock for updating or deleting the row | Conflicts with all four row lock modes |

Example of locking a row for update:

```sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id = 101
FOR UPDATE;

-- Validate and perform related changes.

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 101;

COMMIT;
```

Another session requesting a conflicting row lock on the same row must wait for this transaction to finish. Use `FOR UPDATE` only when you need to protect rows from concurrent modification; locking more rows upfront than necessary reduces concurrency.

### 2.3. Atomic Updates to Reduce the Contention Window

A pattern prone to race conditions is reading a value, computing in the application, and writing it back:

```sql
SELECT available
FROM inventory
WHERE sku = 'SKU-01';

-- Application computes available - 1 and sends a separate UPDATE.
```

Between `SELECT` and `UPDATE`, another transaction may modify inventory. You can combine the condition and update into one atomic statement:

```sql
UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-01'
  AND available >= 1
RETURNING available;
```

The application checks the number of returned rows. If no row is returned, stock is insufficient or the SKU does not exist. This reduces round trips and eliminates the application-tier read-then-write window. Requests updating the same SKU still serialize on that row; if a SKU becomes a hotspot, consider inventory partitioning or a reservation model.

### 2.4. Hot Rows

A hot row is a row updated or locked simultaneously by many transactions within a short period. Examples:

- A view counter record for a popular page.
- An account balance row receiving high transaction volume.
- An inventory row for a best-selling product.
- A daily regional revenue summary record.
- A queue using a single row as a counter or coordination point.

If many sessions wait on the same row, adding connections or CPU will not increase throughput for the serialized operation. You need to shorten lock hold time, distribute updates, batch writes, or redesign the data model.

## 3. Table-Level Locks

Table locks protect a relation at the entire-table level. They can be acquired automatically by DML/DDL or requested explicitly via `LOCK TABLE`. A table lock does not necessarily lock every row in the same way; its purpose is to control which categories of operations can run concurrently on the relation.

In PostgreSQL, common table lock modes include:

| Lock mode | Example usage | Key notes |
|---|---|---|
| `ACCESS SHARE` | Ordinary `SELECT` | Compatible with most table locks; conflicts with `ACCESS EXCLUSIVE` |
| `ROW SHARE` | `SELECT ... FOR UPDATE/SHARE` | Name includes ROW, yet it is still a table-level lock |
| `ROW EXCLUSIVE` | `INSERT`, `UPDATE`, `DELETE`, `MERGE` | Normal DML can run concurrently with each other; conflicts with certain DDL/maintenance locks |
| `SHARE UPDATE EXCLUSIVE` | Many regular `VACUUM` operations, `ANALYZE`, some concurrent index operations | Can conflict with another maintenance process of the same kind and stronger locks |
| `SHARE` | Certain non-concurrent index creation operations | Can block DML that acquires `ROW EXCLUSIVE` |
| `SHARE ROW EXCLUSIVE` | Certain DDL or explicit locking operations | Broader conflicts than `SHARE` |
| `EXCLUSIVE` | Certain explicit locking operations | Additionally blocks operations acquiring `ROW SHARE` |
| `ACCESS EXCLUSIVE` | `TRUNCATE`, many forms of `ALTER TABLE`, `DROP TABLE` | Strongest mode; conflicts with every other table lock, including ordinary `SELECT` |

Exact lock names and modes depend on the statement, DDL variant, and version. The table above outlines common patterns to guide investigation; during incidents, inspect `pg_locks` and the documentation for your running version.

### 3.1. Why Can SELECT Be Blocked by DDL?

An ordinary `SELECT` query acquires `ACCESS SHARE`. An operation requiring `ACCESS EXCLUSIVE` must wait for existing `ACCESS SHARE` locks to finish; once `ACCESS EXCLUSIVE` is granted, new queries requiring `ACCESS SHARE` must also wait.

For example, `TRUNCATE` acquires a strong lock on the table:

```sql
BEGIN;
TRUNCATE TABLE staging_events;
-- Transaction remains open; ACCESS EXCLUSIVE is still held.
```

If the transaction has not committed, read queries on the table can be blocked. DDL or maintenance run inside a long transaction can build up a large queue even after the DDL command itself has finished executing.

### 3.2. A Table Lock Does Not Mean Locking All Data in Every Sense

`ROW EXCLUSIVE` is the name of a table-level lock commonly acquired by DML; it does not mean an `UPDATE` exclusively locks the entire table. Row locks protect specific tuples, whereas table locks protect the relation against operations with conflicting lock modes.

When investigating, record both scopes clearly. An `UPDATE` session may hold `ROW EXCLUSIVE` on the table and a row lock on one row; another session may be waiting on that row's row lock or waiting on a stronger table lock from DDL.

## 4. Differences Across Database Management Systems

Lock names, lock storage representations, and lock management policies differ among PostgreSQL, MySQL InnoDB, and SQL Server. Do not extrapolate one DBMS's rules directly to another.

| DBMS | Common management approach | Investigation notes |
|---|---|---|
| PostgreSQL | MVCC combined with row-level locks and table-level locks; row locks are typically stored with tuple metadata | `pg_locks` does not show every granted row lock as a separate entry; sessions waiting on a row lock usually wait on the blocker's transaction ID |
| MySQL InnoDB | Record locks, gap locks, and next-key locks on indexes; metadata locks for objects | Isolation level, indexes, and predicates affect lock scope; inspect `performance_schema` and `data_locks`/`data_lock_waits` by version |
| SQL Server | Key, row, page, and table locks with lock escalation | Can automatically escalate many low-level locks into a coarser-grained lock; check lock escalation and DMVs/Extended Events |

PostgreSQL does not automatically escalate large numbers of row locks into a table lock via a lock escalation mechanism like SQL Server. Even so, a transaction locking very many rows can still consume resources and cause other sessions to wait. InnoDB can lock index ranges (gap/next-key locks) to protect predicates depending on isolation level and access path; thus, a statement can block operations across an index range rather than only on an existing row.

## 5. Common Contention Hotspots

### 5.1. A Continuously Updated Row

Multiple transactions concurrently increment/decrement a counter or balance. Symptoms include many waiters sharing the same blocker or resource, with wait time concentrated in one group of SQL statements.

Remediation directions:

- Shorten transaction work after acquiring the lock.
- Batch multiple increments/decrements when business logic permits.
- Split a counter into multiple buckets and sum on read.
- Use an append-only event table and aggregate in batches.
- Re-evaluate partition keys or reservation models.

### 5.2. Transactions Holding Locks Too Long

An application may open a transaction, update a row, and then call an HTTP service, wait for user input, or perform heavy computation before committing. Throughout that time, locks remain held.

Example of avoiding keeping a transaction open across a network call:

```text
BEGIN
  UPDATE inventory ...
  call shipping service (waits several seconds)
  INSERT shipment ...
COMMIT
```

Evaluate whether you can redesign transaction boundaries, record business intent in an outbox, or use an asynchronous workflow. Do not sacrifice atomicity for changes that must remain consistent; clearly define intermediate states and error handling.

### 5.3. Transactions Acquiring Locks in Different Orders

Suppose a fund transfer transaction must lock two accounts:

```text
Transaction A: lock account 101 -> wait for account 202
Transaction B: lock account 202 -> wait for account 101
```

The two transactions form a wait cycle. If every business flow locks accounts in ascending ID order, deadlock risk drops:

```text
Transaction A: lock 101 -> lock 202
Transaction B: lock 101 -> lock 202
```

Consistent lock ordering does not eliminate all deadlocks, but it removes a common source of wait cycles. Apply the same rule across all code paths and check other tables/resources accessed concurrently by transactions.

### 5.4. DDL, Migrations, and Maintenance

`ALTER TABLE`, `TRUNCATE`, `DROP`, some index creation operations, or migrations can require strong table locks. If run during peak hours or alongside long transactions, they can block reads/writes or get stuck behind old transactions.

Before running a migration:

- Determine the required lock mode and expected duration.
- Check open transactions and table access workloads.
- Choose less-blocking alternatives if supported by the DBMS, such as creating indexes concurrently in PostgreSQL.
- Set appropriate lock wait limits and have an abort/retry plan.
- Monitor the lock queue throughout execution.

### 5.5. Locks from Foreign Keys, Unique Constraints, and Indexes

Integrity constraints can trigger additional accesses and locks. For instance, when inserting a child row with a foreign key, the engine must verify that the parent row exists; when updating a unique key, the engine must ensure no duplicate value exists. Contention can appear on parent rows, index entries, or related locks—not only on the SQL table visible in the application.

If multiple transactions insert child rows referencing one parent row or write the same unique key simultaneously, examine the waited resource type, constraints, and execution plan. Never disable foreign keys or unique constraints solely to reduce waits; preserve data integrity rules and look for ways to distribute workload or shorten transactions.

## 6. Identifying Contention Hotspots in PostgreSQL

PostgreSQL provides `pg_stat_activity`, `pg_locks`, and the `pg_blocking_pids()` function to investigate waiting and blocking sessions.

### 6.1. Finding Waiting Sessions and Immediate Blockers

The following query lists immediate blocking relationships at the moment of execution:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocker.pid AS blocker_pid,
    blocked.usename AS blocked_user,
    blocker.usename AS blocker_user,
    blocked.application_name AS blocked_application,
    blocker.application_name AS blocker_application,
    blocked.wait_event_type,
    blocked.wait_event,
    blocked.state AS blocked_state,
    blocker.state AS blocker_state,
    blocked.xact_start AS blocked_xact_start,
    blocker.xact_start AS blocker_xact_start,
    clock_timestamp() - blocked.query_start AS blocked_query_age,
    clock_timestamp() - blocker.xact_start AS blocker_xact_age,
    blocked.query AS blocked_sql,
    blocker.query AS blocker_current_or_last_sql
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocker_pid
WHERE blocked.wait_event_type = 'Lock'
  AND blocked.pid <> pg_backend_pid()
ORDER BY blocker.xact_start NULLS LAST, blocked.query_start;
```

How to interpret:

- `blocked_pid` is the waiting session; `blocker_pid` is the immediate blocking session.
- `wait_event` indicates the lock resource category being waited on as classified by PostgreSQL.
- `blocked_query_age` is the query age since `query_start`, **not** the exact lock wait duration.
- `blocker_xact_age` is the blocker's transaction age if `xact_start` is present; a long transaction is a signal to investigate when it holds locks.
- `blocker_current_or_last_sql` may be the most recent statement if the blocker is `idle in transaction`, not necessarily an actively running SQL query.

This is a point-in-time snapshot. Sessions may finish or change state immediately afterward. To see trends over time, sample repeatedly or use a monitoring system with historical storage.

### 6.2. Inspecting Waiting Locks and Table Locks

`pg_locks` shows lock requests and whether they have been granted. Example:

```sql
SELECT
    l.pid,
    a.usename,
    a.application_name,
    a.state,
    l.locktype,
    CASE
        WHEN l.relation IS NOT NULL THEN l.relation::regclass::text
        ELSE NULL
    END AS relation_name,
    l.mode,
    l.granted,
    l.transactionid,
    l.virtualtransaction,
    a.wait_event_type,
    a.wait_event,
    a.query
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a
  ON a.pid = l.pid
WHERE l.granted = false
   OR (l.locktype = 'relation' AND l.granted = true)
ORDER BY l.granted, l.pid;
```

Key columns:

- `locktype`: type of locked resource, e.g. `relation`, `transactionid`, `tuple`, or `advisory`.
- `relation_name`: the associated relation if the lock is attached to a relation.
- `mode`: requested or held lock mode.
- `granted`: `true` if granted, `false` if waiting.
- `transactionid`: may appear when a session waits for another transaction to finish.

**Special note on row locks in PostgreSQL:** granted row locks are typically stored in tuple headers on the heap and do not appear as separate per-row entries in `pg_locks`. When a session waits for a row lock, it usually appears as waiting for a transaction ID lock of the session holding the row. Use `pg_blocking_pids()` to identify the immediate blocker; do not conclude there are no row locks just because `locktype = 'tuple'` is absent.

### 6.3. Finding Long-Running Open Transactions

```sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    xact_start,
    clock_timestamp() - xact_start AS transaction_age,
    wait_event_type,
    wait_event,
    left(query, 500) AS current_or_last_query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
  AND pid <> pg_backend_pid()
ORDER BY xact_start;
```

A long-open transaction is not automatically an error. However, if that session is blocking many waiters, sitting `idle in transaction`, or holding an old snapshot that impedes vacuum, it warrants investigation. Identify the owning application, host, request, or job before intervening.

### 6.4. Reconstructing the Blocking Chain and Finding the Root Blocker

The `pg_blocking_pids()` query above shows immediate blockers. To find the root of the chain:

1. Take a waiting `blocked_pid`.
2. Inspect its `blocker_pid`.
3. Check whether that PID also appears as a `blocked_pid` in another wait relationship.
4. If so, trace further back to that session's blocker.
5. Continue until reaching a session that is not blocked within the observed chain.

This final session is usually the **root blocker** of the current chain. A single root blocker can block multiple branches of waiters. It does not necessarily use high CPU; it may sit idle with an uncommitted transaction.

Do not confuse the root blocker with the deepest business root cause. For instance, session A is the immediate root blocker, yet its transaction is prolonged because the application is waiting on an external service. A lasting fix requires tracing both the application flow and transaction boundaries.

## 7. Investigation Workflow for a Lock Contention Incident

### Step 1 — Define Scope and Timing

Record the incident timestamp, affected endpoints or jobs, user cohorts, load level, and recent deployment changes. Correlate p50/p95/p99 latency, throughput, timeouts, connection counts, and error rates.

### Step 2 — Confirm Sessions Waiting on Locks

Sample `pg_stat_activity`, filter `wait_event_type = 'Lock'`, and record PID, user, application, state, query, `xact_start`, and `wait_event`. Distinguish from sessions waiting on I/O or running on CPU.

### Step 3 — Find Immediate Blockers

Use `pg_blocking_pids()` and `pg_locks` to identify blocking PIDs, resource types, relations, and lock modes. Save periodic snapshots if the incident persists.

### Step 4 — Build the Chain and Assess Impact Scope

Follow waiter/blocker links to find the root blocker. Count direct and indirect waiters and identify the involved tables or lock groups. If many sessions wait on one row or resource group, prioritize investigating the hotspot.

### Step 5 — Inspect the Blocker's Transaction

Examine transaction age, `active` vs. `idle in transaction` state, current/last SQL, application, and host. Look for network calls, user interactions, batches, or long processing steps inside the transaction.

### Step 6 — Inspect SQL Statements and Access Paths

If the blocker is executing SQL, inspect `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate environment. An `UPDATE` may scan many rows due to a missing index or non-selective predicate, holding locks on more tuples longer than expected. Check estimated vs. actual rows, index conditions, filters, and buffer counts.

### Step 7 — Distinguish Blocking from Deadlocks

Check deadlock logs and error messages. Unidirectional blocking resolves when the blocker commits or rolls back. A deadlock has a dependency cycle and the DBMS usually aborts one transaction. For deadlocks, gather lock and access-order details for all involved transactions.

### Step 8 — Choose Remediation by Root Cause

Shorten transactions, fix lock acquisition order, narrow updated row scope, add indexes after verifying plans, batch writes, partition hot rows, or reschedule DDL. Do not automatically kill a session solely because its transaction age is high.

### Step 9 — Re-measure and Verify

Compare lock wait counts/times, waiter counts, blocking chain depth, deadlocks, p95/p99, throughput, CPU, I/O, and errors after tuning. Run representative load at the same concurrency to confirm the change resolves the cause without creating a new bottleneck.

## 8. Measures to Reduce Lock Contention

### 8.1. Shorten Transactions

Keep transactions open only for the window required to guarantee atomicity. Avoid waiting for users, calling external services, or doing heavy computation while holding locks whenever redesign is possible.

### 8.2. Lock in a Consistent Order

When a transaction must update multiple rows or tables, access them in the same order across all flows. For example, lock accounts in ascending `account_id` order to reduce deadlock risk. If multiple rows must be locked, acquire them in a deterministic order and keep transactions brief.

### 8.3. Lock Only Necessary Rows

The `WHERE` clause must be sufficiently selective with an appropriate access path. An update accidentally touching many rows widens lock scope and increases processing time. Before adding an index, inspect the execution plan and index maintenance cost on the write path.

### 8.4. Use NOWAIT or SKIP LOCKED Appropriately

PostgreSQL supports locking options:

```sql
-- Fail immediately if the target row is held by another transaction.
SELECT job_id, payload
FROM jobs
WHERE job_id = 1001
FOR UPDATE NOWAIT;
```

`NOWAIT` fits when the application prefers returning an error or retrying rather than waiting. It does not eliminate locks; the application must handle lock-not-available errors in a controlled way.

For job queues, multiple workers can use `SKIP LOCKED` to claim jobs not locked by other workers:

```sql
BEGIN;

SELECT job_id, payload
FROM jobs
WHERE status = 'READY'
ORDER BY job_id
FOR UPDATE SKIP LOCKED
LIMIT 10;

-- Mark claimed jobs within the same transaction.

COMMIT;
```

`SKIP LOCKED` avoids waiting on locked rows, but intentionally returns an incomplete view: locked rows are skipped even if they match the predicate. It fits multi-worker queues, not queries requiring complete lists or strict global ordering.

### 8.5. Partition Load at Hotspots

If a view counter or revenue summary row is updated continuously, split it into multiple buckets by shard key, worker, or time slice and aggregate on read. This reduces write contention at the expense of a more complex read path. Measure both sides.

### 8.6. Manage DDL and Maintenance

Schedule migrations at appropriate times, choose less-blocking methods when available, bound lock wait durations, and monitor long transactions. In PostgreSQL, `CREATE INDEX CONCURRENTLY` reduces certain DML blocking compared to regular `CREATE INDEX`, yet still carries overhead and wait phases; it cannot run inside a transaction block.

## 9. Timeouts and Controlled Waiting in PostgreSQL

Timeout settings serve different purposes:

| Setting | Effect |
|---|---|
| `lock_timeout` | Limits how long a statement waits to acquire a lock; cancels the statement if exceeded |
| `statement_timeout` | Limits total statement execution time, including lock wait time |
| `deadlock_timeout` | Wait time before PostgreSQL runs deadlock detection; not a timeout to abort blocked transactions |

You can set `lock_timeout` locally for a transaction:

```sql
BEGIN;
SET LOCAL lock_timeout = '2s';

UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-01'
  AND available >= 1;

COMMIT;
```

If the lock cannot be acquired within the allowed time, the statement is aborted and the transaction must be handled properly according to error state (typically rolled back before continuing). Timeouts bound wait durations and protect the system from runaway queues; they do not replace finding the root cause of contention.

Setting timeouts too low can cause spurious failures during peak load and trigger aggressive retries, increasing load further. Retries must be bounded, use backoff, and be idempotent. `deadlock_timeout` only controls when deadlock detection runs; raising it is not a fix for deadlocks.

## 10. Practical Example: Transferring Funds Between Two Accounts

A transfer operation must debit a source account and credit a destination account. If two concurrent requests acquire locks in opposite orders, a deadlock can occur.

### 10.1. Inconsistent Order

```text
Transaction A: BEGIN
  lock account 101
  wait to lock account 202

Transaction B: BEGIN
  lock account 202
  wait to lock account 101
```

The two transactions form a wait cycle. The DBMS detects the deadlock and aborts one transaction. The application must recognize deadlock errors and may retry the entire transaction under a bounded retry policy.

### 10.2. Deterministic Lock Order

One way to reduce risk is to always lock both accounts in ascending ID order, regardless of which account is source or destination:

```sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id IN (101, 202)
ORDER BY account_id
FOR UPDATE;

-- Application checks balance and determines transfer amount.

UPDATE accounts
SET balance = CASE account_id
    WHEN 101 THEN balance - 100
    WHEN 202 THEN balance + 100
END
WHERE account_id IN (101, 202);

COMMIT;
```

The illustrative example assumes account 101 is the source and 202 is the destination. The application must verify that both rows exist and the source balance is sufficient before updating. In production implementations, handle identical IDs, currency rules, balance constraints, double-entry ledgering, and result verification. Consistent lock ordering eliminates one class of deadlocks but does not eliminate wait cycles across other resources.

## 11. Common Mistakes When Handling Lock Contention

- **Looking only at the waiting SQL statement:** that session is usually the victim; locate the session holding the lock.
- **Assuming query age equals lock wait duration:** `query_start` only shows when the query began; sample wait events or historical metrics to estimate wait time.
- **Assuming SELECT can never be blocked:** ordinary SELECTs in PostgreSQL can be blocked by an `ACCESS EXCLUSIVE` table lock.
- **Confusing `ROW EXCLUSIVE` with locking all rows:** this is a table-level lock mode commonly taken by DML; row locks are a separate mechanism on tuples.
- **Searching for row locks by filtering only `locktype = 'tuple'`:** granted row locks in PostgreSQL generally do not appear as separate entries in `pg_locks`; waiters may be waiting on `transactionid`.
- **Adding connections to solve a lock queue:** extra sessions allow more transactions to contend on the same row and increase load.
- **Increasing timeouts to mask the issue:** longer queues hold connections and transactions open even longer.
- **Killing a blocker without checking rollback impact:** rollback can take a long time, generate heavy I/O, and disrupt business workflows; identify the owner and impact first.
- **Adding indexes without checking the plan:** indexes can reduce scanned rows but also increase write cost; verify which SQL statement is holding locks long.
- **Using SKIP LOCKED for queries requiring complete data:** this option intentionally skips locked rows.
- **Assuming PostgreSQL escalates row locks to table locks like SQL Server:** the two DBMSs have different mechanisms; consult the specific engine documentation.

## 12. Investigation and Contention Reduction Checklist

- [ ] Identified incident timing, workload, and affected users.
- [ ] Confirmed sessions are truly waiting on `Lock`, not confused with I/O, CPU, or client waits.
- [ ] Collected PID, application, query, wait event, and transaction age.
- [ ] Identified immediate blockers using DBMS tools.
- [ ] Traced the blocking chain to locate the root blocker and scope of impact.
- [ ] Distinguished row locks, table locks, metadata locks, and other resources.
- [ ] Checked for `idle in transaction` sessions, external calls, and long work inside transactions.
- [ ] Inspected execution plans, indexes, and actual row counts of lock-holding SQL statements.
- [ ] Checked resource access order and deadlock logs.
- [ ] Selected appropriate remediation: shorten transactions, consistent lock ordering, load partitioning, batching, or timeouts.
- [ ] Evaluated rollback impact before terminating a blocker session.
- [ ] Re-measured lock waits, deadlocks, p95/p99, throughput, CPU, and I/O after tuning.

## Conclusion

Row locks allow non-conflicting transactions to proceed concurrently, while table locks coordinate relation-wide operations. In PostgreSQL, MVCC reduces blocking between ordinary `SELECT`s and DML, yet row locks are still held until transaction end and strong table locks can still block reads and writes. Lock visibility also differs across PostgreSQL, InnoDB, and SQL Server.

When contention occurs, verify the wait event, identify waiters and blockers, trace the chain to the root blocker, and examine transaction age, SQL statements, and access paths. Sustainable fixes usually involve shortening transactions, acquiring locks in a consistent order, narrowing affected row counts, or partitioning hot rows. Conclude only after re-measuring wait times, deadlocks, latency, and throughput under representative load.
