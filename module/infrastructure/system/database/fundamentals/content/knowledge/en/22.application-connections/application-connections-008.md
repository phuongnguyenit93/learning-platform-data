# Connection, Query, and Lock Wait Timeouts: Distinguishing Purpose

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between pool connection acquisition wait time, network/database connection establishment time, query execution time, and lock wait time.
2. Explain the roles and scopes of `connect_timeout`, `statement_timeout`, and `lock_timeout` in PostgreSQL.
3. Select appropriate timeouts for interactive APIs, background jobs, and multi-step transactions.
4. Configure timeouts per connection, transaction, or role without leaking settings across pool checkouts.
5. Recognize timeout errors, handle transactions after statement cancellation, and safely return connections to the pool.
6. Use two SQL sessions to reproduce lock waits, observe blocked sessions, and diagnose root causes.

This lesson belongs to the **Application Connections** chapter of module `DATABASE_FUNDAMENTALS`. When an application connects to a DBMS, multiple kinds of wait times can arise at different stages. Misconfiguring timeouts or relying on a single limit can leave systems hanging, cancel valid transactions prematurely, or produce hard-to-diagnose errors.

Examples focus on PostgreSQL. Exact parameter names for connection pools and drivers in Java, Node.js, Python, or .NET vary; consult the documentation of your exact library before deploying settings to production.

## 1. What Stages Does a Database Request Go Through?

An application request typically passes through these steps:

1. Acquire an idle connection from the connection pool, or request the pool to open a new connection.
2. Establish a TCP connection, negotiate TLS, and authenticate with the database.
3. Send a SQL statement to PostgreSQL.
4. Wait for the database to execute, read/write data, or wait on resources such as locks.
5. Receive results and complete the transaction.
6. Return the connection to the pool for another request.

Each stage has distinct causes of delay and distinct remedies:

```mermaid
flowchart TD
    A["Application needs database"] --> B["Acquire connection from pool"]
    B -->|"Pool wait expired"| X1["Pool acquisition timeout"]
    B -->|"Connection obtained / opening new"| C["TCP, TLS, authentication"]
    C -->|"Failed to connect in time"| X2["Connection timeout"]
    C --> D["Send SQL"]
    D --> E["Execute statement"]
    E -->|"Lock wait too long"| X3["Lock timeout"]
    E -->|"Total statement time too long"| X4["Statement / query timeout"]
    E --> F["Receive results"]
    F --> G["Commit / rollback and return connection"]
```

Do not label all of these scenarios a generic "database timeout." An error waiting on the pool has a completely different root cause from failing to establish TCP; a query canceled while waiting for a lock differs from a query consuming excessive CPU or I/O.

## 2. Four Concepts to Separate

| Timeout type | What is it waiting for? | Typical scope | Example cause |
| --- | --- | --- | --- |
| **Pool acquisition timeout** | An idle connection in the pool. | Application-side pool library. | Pool exhausted by high concurrency or connections held too long. |
| **Connection timeout** | Establishing a connection to the database. | Driver/client, e.g., libpq `connect_timeout`. | Unreachable host, firewall block, stalled TLS handshake, or auth delay. |
| **Statement/query timeout** | A SQL statement to finish executing. | Server or driver/client. | Query scanning too much data, poor plan, I/O wait, or lock wait. |
| **Lock timeout** | A lock request to be granted. | PostgreSQL server. | Another transaction holds the required lock. |

A single request can hit multiple wait intervals. For example, an app might wait 2 seconds for a pool slot, 1 second to open a connection, and 4 seconds to run a query. Total user wait time is roughly 7 seconds, even though no individual timeout was set to 7 seconds.

**Key rule:** configure each timeout for the exact resource being waited on. Raising `statement_timeout` will not give the pool more connections; raising `connect_timeout` will not resolve a transaction holding a lock too long.

## 3. Pool Acquisition Timeout: Waiting for an Idle Connection

A connection pool maintains open database connections so multiple requests can reuse them. When every connection is borrowed, new requests must wait until one returns.

Example:

```text
Pool max 10 connections

Request 1  ── borrows connection 1 ── running
Request 2  ── borrows connection 2 ── running
...
Request 10 ── borrows connection 10 ─ running

Request 11 ── waits for idle connection
             └─ exceeds pool wait limit → pool acquisition timeout
```

Pool acquisition timeout is controlled by the pool library, not a PostgreSQL GUC. Libraries name it differently—such as `connectionTimeoutMillis`, `connectionTimeout`, `acquireTimeout`, or `maxWait`; check exact semantics and units in your library docs.

### 3.1. Causes of pool exhaustion

- Slow queries keeping connections borrowed too long.
- Open transactions held too long or missing commit/rollback.
- Applications holding connections while calling external APIs or waiting on users.
- Pool sized too small for actual load.
- Connection leaks: requests finishing without returning connections to the pool.
- Database connection limits preventing the pool from expanding as expected.

### 3.2. How to address it

1. Measure pool acquisition wait time separately from SQL execution time.
2. Monitor active, idle, and pending connection counts in the pool.
3. Find requests holding connections or keeping transactions open too long.
4. Ensure every code path returns connections in `finally` blocks or equivalent resource managers.
5. Only raise pool size after assessing DBMS capacity and connection budgets.

Do not blindly enlarge pool size to mask pool timeouts. Too many concurrent connections increase context switching, memory usage, contention, and DBMS load.

## 4. Connection Timeout: Waiting to Establish a Connection

Connection timeout caps how long the client spends establishing a new connection. This covers DNS resolution, TCP socket setup, TLS handshake, and database authentication.

### 4.1. PostgreSQL connect_timeout

With libpq and compatible clients, you can set:

```text
host=db.example.internal
port=5432
dbname=appdb
user=app_runtime
connect_timeout=5
sslmode=verify-full
```

Or in a URI:

```text
postgresql://app_runtime@db.example.internal:5432/appdb?connect_timeout=5&sslmode=verify-full
```

`connect_timeout` is measured in **seconds** in libpq. A value of `0` or omitting the parameter typically disables this timeout. Check your exact driver because not all libraries share the same syntax or units.

When multiple hosts are configured, per-host/per-address timeout application can multiply total connection setup time; do not assume `connect_timeout=5` strictly bounds a multi-host failover sequence to 5 seconds total.

### 4.2. Connection timeout is not query timeout

If the connection succeeds and a subsequent `SELECT` runs too long, `connect_timeout` will not cancel that SQL statement. It only governs new connection establishment.

Likewise, if an application borrows an already-open connection from a pool, the request skips TCP/TLS handshakes; pool acquisition timeout is the meaningful boundary for that initial wait.

### 4.3. Diagnosing connection timeouts

Check in order:

- Does the hostname resolve properly via DNS?
- Can the application host reach the database host and port?
- Are firewalls, security groups, or network policies blocking traffic?
- Is PostgreSQL listening on the expected address/port?
- Is the TLS certificate valid, hostname matching, and CA trusted?
- Is the server out of connection slots or overloaded during authentication?

Never raise timeouts indefinitely to paper over DNS, firewall, or TLS issues. If the server is unreachable, waiting longer only ties up request resources longer.

## 5. Statement Timeout: Limiting Statement Execution Time

In PostgreSQL, `statement_timeout` bounds the total duration a single SQL statement is allowed to run. When exceeded, the server cancels the statement.

PostgreSQL units default to milliseconds if given an unadorned integer; readable duration strings like `'10s'` or `'2min'` are supported.

Example:

```sql
-- Applies to the current session.
SET statement_timeout = '10s';

SELECT *
FROM don_hang
WHERE ngay_dat >= DATE '2026-01-01';
```

If the statement does not finish within 10 seconds, PostgreSQL raises a cancellation error. Default `statement_timeout` is commonly `0` (disabled); actual active values can be configured at the server, database, role, or session level.

### 5.1. Statement timeout includes lock wait time

A common pitfall: `statement_timeout` measures the entire statement duration, so time spent waiting on locks counts toward that limit.

Example:

- The query needs 2 seconds to read and process data.
- The query waits 4 seconds for a lock.
- Total statement duration is roughly 6 seconds.

With `statement_timeout = '5s'`, the statement gets canceled even though pure execution would only have taken 2 seconds.

### 5.2. Driver-side query timeouts

Some drivers expose an application-side query timeout API for a statement execution. Upon expiration, the driver may send a cancel request to the server, though behavior depends on driver implementation and connection state.

Never assume a client-side query timeout replaces `statement_timeout`:

- Server-side timeouts protect the database even when clients misbehave.
- Client-side timeouts bound application request latency.
- Cancellation signals take extra time to reach and be processed by the server.
- If a client drops the connection without sending cancel, a server-side query can keep running until hit by a server limit or disconnect detection.

In production, set appropriate limits on both sides and test driver cancellation behavior.

## 6. Lock Timeout: Limiting Lock Wait Time

Databases use locks to protect consistency when multiple transactions read or modify data concurrently. A statement may wait for another transaction to release a lock before proceeding.

In PostgreSQL, `lock_timeout` bounds **how long a statement waits each time it attempts to acquire a lock**. If a lock wait exceeds the limit, the operation aborts with an error.

Example:

```sql
SET lock_timeout = '2s';

UPDATE tai_khoan
SET trang_thai = 'ACTIVE'
WHERE id = 101;
```

If waiting for the lock exceeds 2 seconds, PostgreSQL cancels the blocked operation. Units are also milliseconds or duration strings like `'2s'`.

### 6.1. Lock timeout does not cap total query duration

Suppose a SQL statement:

1. Waits 1 second for lock A.
2. Acquires lock A and executes for 8 seconds.
3. Then waits 1 second for lock B.

With `lock_timeout = '2s'`, both individual lock waits stay within limit, yet total statement execution still exceeds 10 seconds. To bound total duration, pair it with `statement_timeout`.

Conversely, a query running long without lock waits will never trigger `lock_timeout`.

### 6.2. Set lock timeout lower than statement timeout

If the goal is failing fast on lock contention, `lock_timeout` is normally set lower than `statement_timeout`. Example:

```sql
SET lock_timeout = '2s';
SET statement_timeout = '15s';
```

With this setup:

- Waiting over 2 seconds for any lock cancels early.
- Without lock timeouts, any statement running past 15 seconds total is canceled by `statement_timeout`.

Setting `lock_timeout` equal to or higher than `statement_timeout` is rarely useful because the overall statement limit fires first.

## 7. Idle-in-Transaction Timeout: Related, Yet Different

A session can open a transaction and stop sending commands while still holding locks or snapshots. For example, the app runs `BEGIN`, reads rows, and calls a 30-second HTTP service before committing.

Such an idle transaction can:

- Hold locks that block other transactions.
- Retain old snapshots, increasing uncollected dead tuples.
- Occupy a connection in the pool.
- Complicate maintenance and database diagnostics.

PostgreSQL offers `idle_in_transaction_session_timeout` to terminate sessions sitting idle inside an open transaction past the threshold:

```sql
SET idle_in_transaction_session_timeout = '60s';
```

This parameter is **neither** a lock timeout nor a statement timeout:

| Parameter | Scenario bounded |
| --- | --- |
| `statement_timeout` | A single statement running too long. |
| `lock_timeout` | A single lock acquisition waiting too long. |
| `idle_in_transaction_session_timeout` | A session sending no commands while a transaction stays open. |

This serves as an additional safety net; applications must still manage transactions cleanly and avoid holding connections while waiting on external work.

## 8. Configuring Timeouts in the Right Scope

PostgreSQL allows setting timeouts at multiple scopes. Choose the scope so policies match workloads without leaking across connection pools.

### 8.1. Session: SET

```sql
SET statement_timeout = '15s';
SET lock_timeout = '2s';
```

These settings persist in the current session until changed, reset, or closed. If the session returns to a pool and is reused, the settings can affect subsequent requests.

### 8.2. Transaction: SET LOCAL

When only one transaction needs specific limits:

```sql
BEGIN;

SET LOCAL lock_timeout = '1s';
SET LOCAL statement_timeout = '8s';

UPDATE don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE ma_don = 1001;

COMMIT;
```

`SET LOCAL` remains active only until the current transaction ends. On commit or rollback, prior session values are restored. This works cleanly with pooled connections when each request runs its own transaction.

Note: `SET LOCAL` must run inside a transaction. Sending it standalone under autocommit ends the implicit transaction immediately, leaving no effect on the next SQL statement.

### 8.3. Setting defaults per role or database

Default policies can be set for an application role:

```sql
ALTER ROLE app_runtime
IN DATABASE appdb
SET statement_timeout = '15s';

ALTER ROLE app_runtime
IN DATABASE appdb
SET lock_timeout = '2s';
```

These defaults apply whenever that role opens a new session to the target database. Existing sessions already sitting in pools do not pick up changes automatically; reconnect or adjust sessions as part of rollout.

Role/database defaults establish a consistent baseline, though legitimate long-running workloads like reports, ETL, or migrations must be considered. Use dedicated roles for those workloads with tailored policies.

### 8.4. Preventing configuration leaks in connection pools

Dangerous scenario:

1. Request A borrows a connection.
2. A executes `SET statement_timeout = '1s'`.
3. A returns the connection to the pool without resetting the session.
4. Request B borrows the same connection and unexpectedly inherits a 1-second limit.

Preventions:

- Use `SET LOCAL` inside transactions for transaction-specific timeouts.
- Configure the pool to reset session state on return if supported.
- Avoid session-wide `SET` in request paths without explicit restoration.
- Set baselines at the role/database level and override locally only when necessary.
- Test connection reuse between two requests with differing settings.

## 9. Practice: Reproducing Lock Timeout Using Two Sessions

Create a test table:

```sql
CREATE TABLE timeout_demo (
    id INTEGER PRIMARY KEY,
    gia_tri TEXT NOT NULL
);

INSERT INTO timeout_demo (id, gia_tri)
VALUES (1, 'ban_dau');
```

Open two independent SQL windows, called **Session A** and **Session B**.

### 9.1. Session A holds a lock

Run in Session A:

```sql
BEGIN;

UPDATE timeout_demo
SET gia_tri = 'session_a'
WHERE id = 1;

-- Do not COMMIT or ROLLBACK yet.
-- The transaction keeps holding the row lock.
```

Session A updated the row without ending its transaction, so the row lock remains held.

### 9.2. Session B waits on the lock with a limit

Run in Session B:

```sql
SET lock_timeout = '2s';
SET statement_timeout = '10s';

UPDATE timeout_demo
SET gia_tri = 'session_b'
WHERE id = 1;
```

Session B needs a lock conflicting with Session A's lock. If Session A does not finish within 2 seconds, Session B fails with a lock timeout error—long before hitting the 10-second overall statement timeout.

### 9.3. End the transaction and retry

Return to Session A:

```sql
COMMIT;
```

Then rerun the `UPDATE` in Session B. Assuming no other transaction holds the lock, the statement succeeds.

If Session B hit an error inside an explicit transaction, its transaction is now in an aborted state and requires:

```sql
ROLLBACK;
```

before issuing subsequent statements or starting a new transaction.

## 10. Observing Waiting Sessions and Finding Blockers

PostgreSQL provides `pg_stat_activity` and `pg_blocking_pids()` to inspect sessions and blocking chains.

Diagnostic query example:

```sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.query_start AS query_duration,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 160) AS query_sample
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.pid <> pg_backend_pid()
ORDER BY a.query_start NULLS LAST;
```

Notable columns:

- `state`: whether the session is `active`, `idle`, or `idle in transaction`.
- `wait_event_type` and `wait_event`: what the session is waiting for; `Lock` indicates a lock wait.
- `query_duration`: elapsed time since the current query started; interpret carefully if `state` is not `active`.
- `blocking_pids`: PIDs blocking this session.
- `application_name`: identifies the service or worker if configured by the application.

This query is an initial diagnostic tool, not a complete real-time profiler for every situation. Verify stats viewing privileges and consider masking `query` text since SQL literals can contain sensitive data.

### 10.1. Distinguishing slow queries from blocked queries

| Symptom | Investigation path |
| --- | --- |
| `wait_event_type = 'Lock'` | Find blocking PIDs, long open transactions, lock acquisition ordering, and contended rows. |
| Not waiting on Lock, high CPU | Inspect query plans, estimated vs. actual rows, and CPU-heavy operations. |
| Waiting on I/O | Inspect data reads, cache hit rates, storage performance, and scan sizes. |
| Pool waiting for connections while DB has few active sessions | Check for connection leaks or app code holding connections outside SQL. |
| Many `idle in transaction` sessions | Look for missing commits/rollbacks and code waiting on external calls inside transactions. |

Do not assume every `statement_timeout` is caused by a missing index. Statements can time out due to lock waits, system load, I/O bottlenecks, network issues, or legitimately huge data volumes.

## 11. NOWAIT and SKIP LOCKED: Alternatives to Waiting

Some workflows prefer not to wait up to a timeout for locks. PostgreSQL supports:

- `NOWAIT`: fails immediately with an error if any target row is already locked.
- `SKIP LOCKED`: skips locked rows and returns only unlocked matching rows.

Example worker claiming jobs from a queue table:

```sql
BEGIN;

WITH jobs AS (
    SELECT id
    FROM job_queue
    WHERE trang_thai = 'PENDING'
    ORDER BY tao_luc
    FOR UPDATE SKIP LOCKED
    LIMIT 10
)
UPDATE job_queue AS j
SET trang_thai = 'PROCESSING'
FROM jobs
WHERE j.id = jobs.id
RETURNING j.id;

COMMIT;
```

`SKIP LOCKED` works well when multiple workers pull work from a queue table: each worker claims unlocked rows without blocking behind another worker. Because locked rows are skipped, it is unsuitable when business logic requires reading a complete, consistent result set.

`NOWAIT` and `SKIP LOCKED` apply to row-level locks; statements still acquire table-level locks normally and can wait on table locks. They do not replace overall statement timeouts, serving instead as row-locking controls for specific queries.

## 12. Choosing Timeouts by Workload

No single value fits every system. Start from the latency budget allowed for the user or job.

| Workload | Considerations |
| --- | --- |
| Interactive read/write API | Short pool wait; bounded connect timeout; statement timeout matching SLA; lock timeout typically shorter than statement timeout. |
| Queue-processing worker | May use `SKIP LOCKED`; statement timeout sized to batch work; monitor transaction hold times. |
| Large reporting | May need longer statement timeout or dedicated role; limit concurrency and resources. |
| Migration / schema change | Plan explicitly; low `lock_timeout` helps migrations fail fast instead of blocking live traffic. |
| ETL / batch | Timeout sized per batch; split into smaller chunks with resumable checkpoints. |
| Remote database connections | Connection timeout must account for network latency, DNS/TLS, and failover needs. |

### 12.1. Time budget example

Suppose an API must respond within 3 seconds. An illustrative budget:

| Stage | Illustrative limit |
| --- | ---: |
| Pool acquisition wait | 300 ms |
| Opening a new connection if needed | 1 s |
| Executing a statement | 1.5 s |
| Remaining buffer for app logic and response transfer | ~200 ms |

This is purely a design illustration. When a request reuses an existing pooled connection, no new handshake time is spent. If a transaction executes multiple statements, the overall budget must cover the entire sequence rather than a single statement.

### 12.2. Timeouts and retries

Retries can help with transient failures, yet blind retries can amplify load:

- A slow query times out.
- Many requests retry immediately in unison.
- The database receives extra queries while already overloaded.
- Wait times and connection usage climb further.

When retrying:

- Retry only errors confirmed to be transient and operations safe to repeat.
- Use exponential backoff and jitter.
- Cap maximum retry attempts and total time budgets.
- Never repeatedly retry SQL errors caused by bad data, syntax, or missing permissions.
- For writes, enforce idempotency keys or transaction checks to avoid duplicate mutations.

A timeout never proves a write operation did not occur. If the client loses connectivity after the server committed but before receiving the response, the outcome is ambiguous. Rely on idempotency and status checks rather than blindly re-sending writes.

## 13. Handling Timeout Errors in Applications

When PostgreSQL cancels a statement due to a timeout, the application must:

1. Identify the error category and log it safely.
2. If inside an explicit transaction, roll back the transaction or roll back to an appropriate savepoint.
3. Never keep using an aborted transaction as if no error happened.
4. Return the connection to the pool per driver rules; if connection state is untrustworthy, evict/discard it instead of reusing.
5. Return an appropriate application error without exposing SQL text or internal details to end users.
6. Record metrics per timeout type to pinpoint the bottlenecked layer.

Common PostgreSQL SQLSTATE codes:

| SQLSTATE | Meaning |
| --- | --- |
| `57014` | `query_canceled`; can result from `statement_timeout`, client cancel requests, or other cancellations. |
| `55P03` | `lock_not_available`; typically occurs when `lock_timeout` expires or `NOWAIT` encounters a lock. |
| Client-side connection errors | Happen before a PostgreSQL session exists; usually have no server-generated SQLSTATE for that failed attempt. |

Do not classify every `57014` as `statement_timeout` without context; users or drivers can also actively cancel queries.

## 14. Common Misconceptions

**Misconception 1 — "Connection timeout and pool timeout are the same."**  
False. Pool timeout is waiting for an idle pooled connection; connection timeout is establishing a new connection to the database.

**Misconception 2 — "connect_timeout cancels long-running queries."**  
False. It bounds connection establishment, not SQL execution once connected.

**Misconception 3 — "statement_timeout only measures CPU time."**  
False. It measures total statement wall-clock time, including time spent waiting on locks.

**Misconception 4 — "lock_timeout caps the entire SQL statement."**  
False. It caps each individual lock wait; the query can still run long after acquiring locks.

**Misconception 5 — "Setting lock_timeout higher than statement_timeout adds extra safety."**  
Usually false. The total statement limit expires before `lock_timeout` gets a chance to trigger.

**Misconception 6 — "SET LOCAL can run standalone and apply to the next statement."**  
False. `SET LOCAL` must sit inside a transaction and applies only until that transaction ends.

**Misconception 7 — "Changing ALTER ROLE SET updates every connection already in a pool."**  
False. Role defaults apply when new sessions log in; existing pooled connections must be cycled or updated separately.

**Misconception 8 — "After a timeout, you can keep using the transaction."**  
False. After an error in a PostgreSQL transaction, the transaction enters an aborted state and requires rollback or rollback to savepoint.

**Misconception 9 — "Raising pool size always solves pool timeouts."**  
False. Larger pools can overload the database when the real culprit is slow queries, long transactions, or resource limits.

**Misconception 10 — "Client timeouts guarantee the server stops the query instantly."**  
False. That depends on the driver sending cancel and the server processing it; pair with server-side limits.

**Misconception 11 — "Retrying immediately after any timeout is safe."**  
False. It can worsen overload or repeat a write that actually committed before the client lost the response.

## 15. Self-Check Exercises

**Q1.** A request cannot borrow an idle connection from the pool in time. Which timeout is this?

*Suggested answer:* Pool acquisition timeout, managed by the application-side pool library.

**Q2.** In libpq, what phase does `connect_timeout=5` bound, and in what units?

*Suggested answer:* It bounds connection establishment time, in seconds; it does not limit SQL execution time.

**Q3.** Does `statement_timeout = '10s'` include lock wait time?

*Suggested answer:* Yes. It bounds total statement execution time, including any time spent waiting for locks.

**Q4.** Does `lock_timeout = '2s'` guarantee a SQL statement cannot run longer than 2 seconds?

*Suggested answer:* No. It only caps each lock wait; execution time after acquiring locks is not bounded by `lock_timeout`.

**Q5.** Why is `lock_timeout` usually set lower than `statement_timeout`?

*Suggested answer:* To fail fast when blocked on a lock while retaining an overall upper limit for the full statement.

**Q6.** What problem does `idle_in_transaction_session_timeout` address?

*Suggested answer:* Terminating sessions that leave transactions open and inactive too long, preventing them from holding locks and snapshots unnecessarily.

**Q7.** When should you use `SET LOCAL` instead of `SET`?

*Suggested answer:* When timeouts should apply only to a single transaction, especially with connection pools to prevent session settings from leaking to other requests.

**Q8.** After a statement times out inside an explicit transaction, what must the application do?

*Suggested answer:* Roll back the transaction or roll back to an appropriate savepoint before continuing; never treat the transaction as normal.

**Q9.** Which PostgreSQL function helps identify which PID is blocking a session?

*Suggested answer:* `pg_blocking_pids(pid)` combined with `pg_stat_activity`.

**Q10.** Why can immediately retrying a payment command after a timeout be dangerous?

*Suggested answer:* The server may have committed while the response was lost; retrying can create duplicate charges if the operation is not idempotent.

## Summary

`connect_timeout`, `statement_timeout`, and `lock_timeout` protect three distinct stages: **connection establishment, statement execution, and lock waiting**. Pool acquisition timeout belongs to the application-side connection pool layer, while `idle_in_transaction_session_timeout` cleans up sessions leaving transactions open and idle.

Set limits according to time budgets and workload types, configure them at the proper session/transaction/role scope to prevent pool leakage, and handle rollbacks and retries safely. When investigating timeouts, measure pool wait, connect time, execution time, and lock wait separately to pinpoint the true cause instead of blindly raising every limit.
