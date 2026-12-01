# Connection Leaks, Abandoned Transactions, and Idle-in-Transaction Sessions

## 1. Why can holding connections for too long slow the database down?

Applications typically use a connection pool to reuse connections to the database. A connection is borrowed when a query is needed, performs its work, and is returned to the pool. If application code fails to close connections, statements, or result sets properly, connections can be held indefinitely and the pool gradually drains. New requests must wait to acquire a connection, increasing latency or timing out even when the database has not exhausted CPU or I/O.

A more severe problem arises when a connection remains open with an unfinished transaction, or a connection is returned to the pool without resetting the transaction properly. An `idle in transaction` session is not executing any SQL at the moment of observation, yet its transaction remains open. It can hold locks, retain an old snapshot, block data-version cleanup mechanisms, grow logs or undo space, and obstruct other transactions. In other DBMSs, this state may appear as a `Sleep` session that still has an open transaction, or a `sleeping` session with `open_transaction_count` greater than 0.

In database performance optimization, connection leaks and abandoned transactions live at the boundary between application, pool, driver, network, and database. They can cause connection exhaustion, lock contention, transaction log growth, slow vacuum/purge, and rising tail latency. You must distinguish a normal idle connection in the pool from an abandoned idle transaction, while measuring connection borrow time, transaction age, and session state.

This lesson covers the connection lifecycle, common leak patterns, the impact of long-open transactions, resource management with JDBC and frameworks, timeout layering, observability in PostgreSQL/MySQL/SQL Server, and safe remediation workflows. States, administrative commands, and settings vary by engine and version; verify documentation for your exact environment before applying changes.

## 2. Distinguishing connection leaks, idle connections, and idle transactions

### 2.1. Connection leak — connection borrowed and never returned

A connection leak occurs when the application checks out a connection from the pool and fails to close the handle or return it to the pool after finishing work. Common causes include:

- Missing `close()` in an error branch or early `return`.
- An exception thrown before cleanup runs.
- An unclosed `ResultSet` or `Statement`, keeping the underlying connection pinned through the resource chain.
- A streaming pipeline holding the connection while the application consumes data slowly.
- A callback or asynchronous task holding the connection longer than the originating request.
- Code storing a connection in a shared field or context and forgetting to release it.
- A transaction starting without reaching a commit/rollback branch.

The immediate symptoms are rising active connections in the pool, shrinking idle connections, growing borrow queues, and timeouts on new requests. The pool may emit leak warnings when a connection stays borrowed longer than a threshold, though a warning does not always prove a leak: a legitimate query or large export can also hold a connection for a long time.

### 2.2. Idle connection — normal idle connection

An idle connection in the pool has been returned to the pool and is ready to be borrowed by another request. It typically has no open transaction and holds no transaction resources like an idle-in-transaction session. A pool retains some idle connections to avoid repeating TCP, TLS, authentication, and session setup costs on every request.

Too many idle connections can still cause issues: each session consumes server-side memory and resources, increases management overhead, and can approach `max_connections` or worker limits. However, do not conclude a connection leak solely because the database has many `idle`/`Sleep` sessions; check whether the pool holds them intentionally and whether any transaction is open.

### 2.3. Idle in transaction — idle session with an open transaction

An idle-in-transaction session has started a transaction, executed at least one statement, and sent no further commands without issuing `COMMIT` or `ROLLBACK`. The database still considers that transaction active in terms of lifecycle even though no query is running.

This state is more dangerous than normal idle because the transaction can:

- Hold row locks, table locks, or other resource locks depending on the engine and statements executed.
- Retain an old snapshot/transaction ID, preventing cleanup of obsolete data versions.
- Hold metadata locks or schema locks in certain scenarios.
- Prevent transaction log truncation/reuse or keep undo history alive longer.
- Cause DDL, vacuum, purge, or other transactions to wait.

Not every idle transaction holds the same locks. For instance, a read-only transaction may hold no row locks yet still pin an old snapshot in an MVCC system. Therefore, inspect transaction age, previously executed statements, locks, and waits rather than looking only at session state.

### 2.4. Quick comparison table

| State | Connection to database exists? | Open transaction? | Typical impact |
|---|---|---|---|
| Idle connection in pool | Yes | No | Occupies a slot/session; usually normal |
| Active connection running query | Yes | Usually yes or executing outside explicit tx | Uses CPU/I/O, may hold locks while running |
| Connection leak | May still exist on server | Maybe yes or no | Pool exhausts because app does not return connection |
| Idle in transaction | Yes | Yes | May hold locks/snapshots, block cleanup, cause contention |
| Dead/stale session from network drop | Entry may linger temporarily on server | Possibly until server detects disconnect | Resources freed late; commit outcome may be ambiguous |

## 3. Proper lifecycle of a connection

A connection should have a clear scope and the shortest possible lifetime:

```text
Request / job needs database access
              |
              v
      Borrow connection from pool
              |
              v
     Execute required statements
              |
              v
     Close ResultSet / Statement
              |
              v
        COMMIT or ROLLBACK
              |
              v
       Close Connection handle
              |
              v
  Pool resets session and reuses
```

Closing a `Connection` handle obtained from a pool usually returns the logical connection to the pool rather than closing the physical socket. The pool may reset state such as auto-commit, isolation, schema, read-only mode, or network timeout before another request uses it. Reset behavior varies by pool and driver; never assume all session state is cleaned automatically.

Principles:

1. Borrow a connection only when about to perform database work.
2. Never hold a connection while calling HTTP services, waiting on users, sleeping, or running long non-database CPU work.
3. Close result sets and statements after use.
4. End transactions on every path: commit on success, roll back on error.
5. Close connections in `finally` or via automatic resource management.
6. Never share a single JDBC connection across concurrent threads unless the specific driver/framework and usage explicitly support it; treat connections as non-thread-safe resources.
7. Never return a connection to the pool while a result stream, cursor, or async task still uses it.

## 4. Connection leaks in Java/JDBC

### 4.1. Leak-prone pattern

The following snippet can fail to return the connection to the pool if a statement throws an exception:

```java
Connection connection = dataSource.getConnection();
PreparedStatement statement = connection.prepareStatement(
    "SELECT id, email FROM customers WHERE active = ?"
);
statement.setBoolean(1, true);
ResultSet resultSet = statement.executeQuery();

while (resultSet.next()) {
    process(resultSet.getLong("id"), resultSet.getString("email"));
}

connection.close();
```

If `prepareStatement`, `executeQuery`, `next`, or `process` throws an exception, `connection.close()` may never run. The statement and result set are also not closed explicitly.

### 4.2. Using try-with-resources

JDBC implements `AutoCloseable`, so try-with-resources ensures resources close even when exceptions occur:

```java
String sql = "SELECT id, email FROM customers WHERE active = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setBoolean(1, true);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            process(
                resultSet.getLong("id"),
                resultSet.getString("email")
            );
        }
    }
}
```

When the block exits, `ResultSet`, `PreparedStatement`, and `Connection` are closed in reverse order. With a pooled connection, `close()` on the handle typically returns it to the pool for reuse. If `process` does slow work or calls an external service, the connection remains held throughout the loop; consider reading in batches, fetching the needed data, and processing outside the connection scope when business rules permit.

### 4.3. Transactions must handle both commit and rollback

When auto-commit is disabled, the application must guarantee the transaction terminates on both success and failure paths. The following example shows the body of a method declared `throws SQLException`, where the update helpers use the passed connection and do not commit themselves:

```java
public void createOrder(long orderId, long productId, int quantity)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            updateInventory(connection, productId, quantity);
            insertOrder(connection, orderId, productId, quantity);
            connection.commit();
        } catch (SQLException | RuntimeException error) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
            throw error;
        }
    }
}
```

This example assumes the update helpers use the passed connection and do not commit independently. When the block exits, the connection handle closes and the pool can reset the session. If `commit()` throws due to network loss, the commit outcome may be ambiguous: the server may have committed while the response never reached the application. Calling rollback afterward does not prove the transaction did not commit. For retryable business operations, use an idempotency key or transaction-state lookup to prevent duplicate execution.

Do not rely on `close()` automatically rolling back with identical semantics across all pools/drivers. Terminate transactions explicitly before closing and verify your pool's reset behavior.

### 4.4. Closing streams and cursors

An API returning `Stream<T>`, an iterator, or a cursor may execute lazily and keep the result set and connection pinned until the stream closes. Returning a Java Stream from a method while closing the connection on method return breaks the stream; conversely, leaving the stream open until the consumer finishes processing can hold the connection too long.

API design must make clear who owns and closes the stream. For large datasets, process in clearly bounded batches, close cursors after each batch, and avoid holding transactions while the consumer waits on the network or slow file writes.

## 5. Leaks in frameworks and asynchronous processing

### 5.1. Overly broad transaction scope

A framework may open a transaction around a method that calls external APIs, waits on a message broker, or performs long computations. Throughout that time, the transaction and connection may remain held.

Pattern to avoid:

```java
@Transactional
public void placeOrder(OrderRequest request) {
    orderRepository.save(request.toOrder());
    paymentClient.authorize(request.payment()); // external network call
    notificationClient.send(request.email());   // may wait long
}
```

If the two external calls take 2 seconds, the transaction may hold a connection and snapshot for that entire span even though the database only needed a few milliseconds to write the order. A better structure keeps the transaction strictly around the database operations requiring atomicity, writes an outbox record in the same transaction if events must be published, and handles payment/notification via stateful workflows with idempotent retries.

Not every business flow can be split across transactions without altering semantics. Define atomicity boundaries, intermediate states, compensation, and idempotency before splitting.

### 5.2. Transaction context across threads and async tasks

Some frameworks bind transactions to a thread or execution context. When handing off to an executor, callback, or coroutine, the transaction context may not propagate as expected. Two failure modes can occur:

- The async task does not join the intended transaction and opens a separate connection/transaction.
- The original thread holds the transaction open while waiting for the async task to finish, keeping the connection pinned.

Do not pass JDBC connections arbitrarily across threads. Use framework-supported transaction-aware mechanisms, or create separate transactions per unit of work with clear semantics. Do not wrap `Future.get()`, queue waits, or unbounded callbacks inside a transaction unless genuinely necessary.

### 5.3. Lazy loading and Open Session in View

Some ORMs keep the session/connection open for the entire request lifecycle to support lazy loading in the presentation layer. If response serialization touches a lazy association, database queries fire late, extending session hold time and causing N+1 queries. When responses stream slowly due to clients or the network, connections stay held longer than necessary.

Specify data-loading boundaries explicitly, use appropriate projections/fetch plans, map entities to DTOs before leaving the transaction, and consider disabling Open Session in View when it hides queries firing outside the service layer. Turning it off requires fixing lazy-loading access points so runtime errors do not occur.

## 6. Abandoned transactions and impact by DBMS

### 6.1. Holding locks and forming blocking chains

A transaction may update row A and then wait on application processing before committing. Another transaction trying to update A must wait for the lock. If that second transaction holds a lock on row B and a third transaction waits on B, a blocking chain spreads.

An idle-in-transaction session consumes no CPU yet can still be the head blocker. During investigation, inspect `xact_start` or transaction begin time, lock owners, blockers/waiters, and the most recent SQL statement. An empty current query does not mean the session is harmless.

### 6.2. PostgreSQL: old snapshots and vacuum

PostgreSQL uses MVCC. A transaction holding an old snapshot can prevent vacuum from removing dead tuple versions because that older transaction might still need to see them. A lingering idle-in-transaction session can pin an old `xmin`, accumulating dead tuples, growing table/index bloat, and increasing I/O for queries.

It can also hold row/table locks if it executed locking statements. The states `idle in transaction` and `idle in transaction (aborted)` in `pg_stat_activity` warrant inspection. A failed transaction can sit in the aborted state yet remain open until rolled back or the session ends.

### 6.3. MySQL/InnoDB: locks and undo purge

InnoDB uses MVCC and undo logs for consistent reads and rollback. An old transaction can hold a read view that prevents purge from cleaning up undo records; history list length can grow, inflating undo storage and the cost of reading older row versions. A write transaction can also hold row locks, metadata locks, or other locks until it completes.

A `Sleep` connection in the process list can still hold an open transaction. Cross-reference the process list with `information_schema.innodb_trx`; never conclude based on `COMMAND='Sleep'` alone. `wait_timeout` can close inactive sessions after a threshold; when disconnected, uncommitted transactions roll back, yet relying on server timeouts is improper transaction management and can trigger massive rollbacks.

### 6.4. SQL Server: open transactions, log, and version store

SQL Server can display a `sleeping` session while `open_transaction_count` remains greater than 0. A long-open transaction can hold locks, block transaction log truncation/reuse, and cause log file growth. With row versioning such as snapshot isolation or read committed snapshot, a long snapshot transaction forces the version store to retain needed versions longer.

Inspect transaction begin time, session state, whether a request is running, locks, log reuse wait, and version store usage. `sleeping` only means the session currently has no active request; it does not confirm the transaction has ended.

## 7. Why do pools exhaust and databases run out of connections?

### 7.1. Pool exhaustion

Pool exhaustion happens when every connection in the pool is borrowed or the pool cannot create more connections under its configured cap. New requests wait in the acquisition queue. If wait time exceeds `connectionTimeout` or acquisition timeout, the application fails before sending any SQL.

Causes may include:

- True leaks: connections are never returned.
- Slow queries: connections are used properly but held long.
- Idle transactions: connections stay pinned by open transactions.
- Pool too small for legitimate concurrency.
- Slow or resource-constrained database, causing every connection to be held longer.
- Slow connection creation/validation due to DNS, TLS, authentication, or network issues.
- Requests holding connections while doing non-database work.

### 7.2. Distinguishing an undersized pool from a leak

Observe simultaneously:

| Symptom | Leak likely | Small pool or slow DB likely |
|---|---|---|
| Active connections | Climbs steadily and rarely drops after load eases | Rises with load and drops when load eases |
| Idle connections | Sustained near 0 | Recovers as queries complete |
| Pending borrowers | Rises and does not self-recover | Rises during bursts or query latency spikes |
| Connection usage time | Certain connections held abnormally long | Most rise uniformly with query duration |
| Leak detection warning | Repeats at the same call site | May emit false positives on legitimate long queries |
| DB session state | Often shows lingering idle/idle in transaction | Often shows active queries, lock waits, or I/O waits |

If active connections creep upward over time without a matching rise in request rate, hunt for a leak. If query duration and DB waits rise together, the pool may simply reflect an overloaded database. Enlarging the pool when the database is already saturated can worsen contention.

### 7.3. Choosing pool size

An initial estimate for the average number of connections actively doing work can use Little's Law:

\[
\text{Average concurrency} \approx \text{Throughput} \times \text{Connection hold time}
\]

For example, an application runs 250 database operations per second and each operation holds a connection for an average of 40 ms (0.04 seconds):

\[
250 \times 0.04 = 10\text{ average concurrent connections}
\]

This is only an average estimate. Add appropriate headroom for bursts and variance, and verify CPU, I/O, locks, and database capacity. Do not use logged-in user counts as the required connection count.

If 8 application instances each allow up to 40 connections, total potential demand is 320 connections, excluding background workers, migrations, monitoring, and admin tools. Evaluate fleet-wide pool totals against database capacity. A larger pool does not always yield higher throughput; it can increase context switching, lock contention, memory usage, and database queuing.

## 8. Not all timeouts are the same

Timeouts must sit at the right layer with clear cleanup behavior:

| Timeout type | What does it bound? | Notes upon expiration |
|---|---|---|
| Pool acquisition timeout | Time waiting to borrow a connection | SQL may not have been sent yet; fail/shed load in app |
| Connect/login timeout | TCP/TLS/authentication setup | Session may not exist yet; check DNS, network, server capacity |
| Socket/network timeout | Time waiting to read/write on connection | Server may not know client gave up; transaction outcome may be ambiguous |
| Statement/query timeout | Time a SQL statement is allowed to run | Statement cancelled; transaction may stay open or aborted until rollback |
| Lock timeout | Time waiting for a lock | Usually aborts waiting operation; transaction scope still needs handling |
| Transaction timeout | Max transaction duration per framework/engine | Must ensure rollback and connection return; support varies by platform |
| Idle-in-transaction timeout | Time a session may sit idle inside a transaction | Engine may kill session/transaction; app must handle closed connection |
| Pool leak detection threshold | Warning threshold for long-borrowed connections | Usually warns only; does not auto-kill queries or return connections |

Order timeouts coherently: acquisition timeout is normally shorter than the request deadline; query/transaction deadlines must match the SLO; network timeouts must align with driver and server behavior; idle-transaction timeout is a last line of defense. If statement timeout cancels a command, the application must still roll back the transaction before returning the connection.

Timeouts do not replace cleanup. An HTTP-layer request timeout does not automatically guarantee the JDBC statement was cancelled, the transaction was rolled back, or the connection returned to the pool. Verify how cancellation propagates through framework, driver, and database.

## 9. Managing connection pool lifecycle

### 9.1. Pool limits and wait timeouts

A pool needs:

- Maximum pool size aligned with total instance count and database capacity.
- Reasonable minimum idle to reduce connection creation cost without holding excess sessions.
- Connection acquisition timeout so queues do not grow unbounded.
- Leak detection threshold to surface call sites holding connections long.
- Idle timeout and max lifetime to retire stale or unnecessary connections.
- Validation/keepalive aligned with network and database timeouts.

Configuration names differ across pools such as HikariCP, Apache DBCP, or application server pools. Do not copy sample numbers without measuring connection usage duration and concurrency.

### 9.2. Max lifetime and stale connections

Firewalls, load balancers, NATs, or databases can close connections after an idle window. The pool may still hold a seemingly valid handle whose underlying socket is stale. Configure max lifetime/keepalive in coordination with network and server idle limits so the pool proactively retires or checks connections before requests use them.

A validation query or `Connection.isValid()` can detect broken connections, though validating too frequently adds round trips. Use appropriate pool/driver mechanisms and monitor connection creation failures, validation failures, resets, and evictions.

TCP keepalive helps detect unresponsive peers in some scenarios, yet operates on its own timers and does not replace query timeouts, transaction timeouts, or pool validation. During network partitions, client and server may detect the failure at different times.

### 9.3. Resetting session state on connection return

Because a connection pool reuses sessions, state set by an earlier request can affect the next request if not reset. Watch out for:

- `autoCommit`, transaction isolation, and read-only mode.
- Schema, catalog, role/user, or search path.
- Session variables, timezone, collation, or statement timeout.
- Session-scoped temporary tables, cursors, and prepared statements.
- Advisory/session locks or application locks.
- Tracing settings, application name, or business context.

Never let a request mutate session state and assume subsequent borrows start with defaults. Use pool/driver reset hooks or restore state within safe scopes. Some artifacts like temporary tables or session-level locks can persist into the next borrow unless cleaned up.

## 10. Observing pool and database together

### 10.1. Application-side metrics

Collect at minimum:

- Total, active, and idle connections.
- Pending borrowers/waiters and acquisition latency p50/p95/p99.
- Connection usage duration from borrow to return.
- Connection creation, validation, eviction, and timeout counts.
- Leak detection warnings by call site.
- Query duration, transaction duration, and request deadlines.
- Connection counts by pool name, instance, tenant, or service.

Pool metrics show where the application is waiting. If pool active hits max and pending climbs while database sessions are mostly idle in transaction, investigate abandoned transactions. If the database is running long queries or lock waits, fix the queries/blockers instead of merely enlarging the pool.

### 10.2. Database-side metrics

Cross-reference:

- Total sessions/connections by user, application name, host, and database.
- Active, idle, idle-in-transaction, or sleeping sessions.
- Transaction age and statement age.
- Lock owners, waiters, blockers, and wait durations.
- Oldest open transaction.
- Deadlocks, lock timeouts, and statement cancellations.
- Vacuum/purge/version store health, dead tuples, or undo history.
- Transaction log/WAL growth and log reuse/truncation waits.

Pass `application_name`, client identifier, or trace ID into database sessions where the engine/driver supports it. This lets DBAs map sessions back to exact services and instances.

## 11. PostgreSQL: finding idle-in-transaction sessions

### 11.1. Inspecting session state and transaction age

`pg_stat_activity` exposes backend state, transaction start time, state change time, wait events, and the latest statement. Example:

```sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    now() - state_change AS state_age,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event,
    left(query, 200) AS last_query
FROM pg_stat_activity
WHERE state IN ('idle', 'idle in transaction',
                'idle in transaction (aborted)', 'active')
ORDER BY xact_start NULLS LAST;
```

A NULL `xact_start` normally indicates the session has no open transaction. `state_age` shows how long the session has remained in its current state; `transaction_age` shows how long the transaction has existed. Account for system sessions and role privileges governing query text visibility.

### 11.2. Identifying blockers

You can use `pg_blocking_pids(pid)` to see which sessions block a backend:

```sql
SELECT
    pid,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    pg_blocking_pids(pid) AS blocking_pids,
    left(query, 200) AS query
FROM pg_stat_activity
WHERE cardinality(pg_blocking_pids(pid)) > 0;
```

The results uncover blocking relationships, though you should still check `pg_locks`, query text, and application owners before terminating sessions.

### 11.3. Limiting idle transactions

PostgreSQL provides `idle_in_transaction_session_timeout` to terminate sessions that sit idle inside a transaction beyond an allowed threshold. This acts as a guardrail protecting the database from abandoned transactions. Choose a value based on legitimate application processing windows; setting it too low can kill valid transactions pausing before their next step.

`statement_timeout` bounds statement runtime, whereas `idle_in_transaction_session_timeout` targets idle gaps between statements while a transaction stays open. The two parameters address different issues. After the server terminates a session, the application must purge that broken connection from the pool and handle the failed request.

## 12. MySQL/InnoDB: Sleep sessions can still hold transactions

### 12.1. Inspecting open transactions

`information_schema.innodb_trx` lists active InnoDB transactions. Example:

```sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_age_seconds,
    trx_mysql_thread_id,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

To map threads to sessions, inspect the process list or Performance Schema:

```sql
SELECT
    ID,
    USER,
    HOST,
    DB,
    COMMAND,
    TIME,
    STATE,
    LEFT(INFO, 200) AS current_statement
FROM information_schema.processlist
WHERE COMMAND = 'Sleep' OR COMMAND = 'Query'
ORDER BY TIME DESC;
```

A `Sleep` thread can appear in `innodb_trx` if a transaction remains open. Join `trx_mysql_thread_id` with `ID` to inspect transaction age, lock waits, and the owning application. Commands and permissions vary by version; MySQL 8 can also use appropriate Performance Schema views or the `sys` schema.

### 12.2. wait_timeout does not replace transaction management

`wait_timeout` controls how long a non-interactive session sits idle before the server closes the connection under applicable conditions. When the connection closes, uncommitted transactions roll back. However, waiting for a server timeout to release a transaction wastes resources throughout the wait window, and rollback itself can generate heavy work.

Fix the application to commit/roll back explicitly, while keeping server timeouts as a safety net. Monitor transaction age and InnoDB history list length if purge is held back by old transactions.

## 13. SQL Server: sleeping sessions with open transactions

### 13.1. Finding sessions and transaction age

You can join `sys.dm_exec_sessions`, `sys.dm_tran_session_transactions`, `sys.dm_tran_active_transactions`, and `sys.dm_exec_requests`:

```sql
SELECT
    s.session_id,
    s.login_name,
    s.host_name,
    s.program_name,
    s.status AS session_status,
    s.open_transaction_count,
    at.transaction_begin_time,
    DATEDIFF(SECOND, at.transaction_begin_time, SYSDATETIME())
        AS transaction_age_seconds,
    r.status AS request_status,
    r.wait_type,
    r.wait_time,
    r.blocking_session_id
FROM sys.dm_exec_sessions AS s
LEFT JOIN sys.dm_tran_session_transactions AS st
    ON st.session_id = s.session_id
LEFT JOIN sys.dm_tran_active_transactions AS at
    ON at.transaction_id = st.transaction_id
LEFT JOIN sys.dm_exec_requests AS r
    ON r.session_id = s.session_id
WHERE s.is_user_process = 1
  AND (s.status = 'sleeping' OR s.open_transaction_count > 0)
ORDER BY at.transaction_begin_time;
```

A `sleeping` session with `open_transaction_count` greater than 0 requires investigation. There may be no row in `sys.dm_exec_requests` because the session is not actively running a request at query time. DMV permissions depend on version and role, such as `VIEW SERVER STATE` or the corresponding permission in newer versions.

### 13.2. Checking impact on transaction log and version store

Long-open transactions can block log truncation/reuse; check `log_reuse_wait_desc`, log usage, and the oldest active transaction. When using snapshot isolation or read committed snapshot, monitor the version store and snapshot transactions. Do not draw conclusions from a large log file alone: identify the log reuse wait reason and current write activity.

### 13.3. Handling abandoned sessions

Identify `session_id`, application, host, transaction begin time, most recent SQL, and blockers. Coordinate with the application owner to end the transaction cleanly. Issuing `KILL` on a session can trigger a long rollback; monitor rollback progress and do not assume resources are freed instantaneously.

## 14. Network failures, stale connections, and ambiguous COMMIT outcomes

### 14.1. Losing connectivity does not mean the server aborted immediately

When a client loses network connectivity, processes may not detect the broken socket immediately. The server may continue running a query, holding a transaction, or holding locks until it detects the disconnect, TCP timeout, keepalive, or a server limit. Conversely, the client may time out and abandon a request while the database is still processing it.

This is why timeouts must be coordinated across application, driver, pool, network, and database. TCP keepalive helps detect unresponsive peers, yet does not replace statement timeouts or transaction cleanup.

### 14.2. Lost commit responses

A tricky failure occurs when the server commits and flushes the log successfully, but the response is lost on the network. The application receives a timeout and does not know whether the transaction committed. Retrying blindly can create duplicate orders, payments, or ledger entries.

Mitigations:

- Use a unique idempotency key for business requests.
- Write the request ID/operation ID in the same transaction as the data.
- On retry, look up status by key before re-applying changes.
- Design retryable APIs with caps and backoff.
- Never treat a client-side rollback after network loss as proof that the transaction did not commit.

### 14.3. Pools must discard broken connections

Connections closed by the server or backed by stale sockets must not return to the pool as healthy connections. Use appropriate validation/eviction and handle connection-fatal exceptions per pool/driver guidance. Avoid retrying on the same broken connection; acquire a fresh connection and retry the operation only if business semantics allow.

## 15. Handling idle-in-transaction sessions safely

Never terminate a session solely because it has been idle for a while. It may belong to a legitimate batch job or an administrative workflow waiting on a step. Before intervening:

1. Identify the database, user, application name, host, and owner.
2. Check transaction age, state age, latest SQL statement, and current request.
3. Check whether the session holds locks or blocks other transactions.
4. Assess impact on vacuum/purge, transaction logs, version store, and replication.
5. Contact the service owner to roll back/commit or stop the job cleanly.
6. If the session is truly abandoned and causing an incident, terminate it following an approved DBA procedure.
7. Monitor rollback and verify locks/resources are released.
8. Document the session, timestamp, root cause, and call site to fix.

`pg_terminate_backend`, `KILL` in MySQL, or `KILL <session_id>` in SQL Server are last-resort tools, not routine connection management. Terminating a session can roll back a large transaction, generating I/O and holding locks during rollback. Identify the exact session and assess impact before executing.

## 16. Prevention at the application layer

### 16.1. Narrow transaction scope

Open a transaction only when needed to ensure atomicity across related database operations. Do not open a transaction before:

- Waiting for user input or confirmation.
- Calling external APIs or waiting on a message broker.
- Uploading files, streaming from object storage, or sending email.
- Waiting on another task in a thread pool.
- Running long CPU calculations that do not require holding a snapshot or locks.

When business processes span multiple systems, use a workflow/state machine, outbox, saga, or appropriate compensation mechanism instead of holding a database transaction open across network calls.

### 16.2. Cleanup on every path

Audit all branches:

- Normal success.
- SQL exceptions and runtime exceptions.
- Validation failures after the transaction has started.
- Early returns or cancellations.
- Request timeouts or client disconnects.
- Thread interrupts.
- Database restarts or network resets.
- Commit timeouts with unknown outcome.

Every branch must have explicit behavior: commit, roll back, close statements/result sets, close the connection handle, and discard broken connections. Never write a `catch` block that only logs and continues using a connection whose transaction is in an indeterminate state.

### 16.3. Bound duration and row counts

Set limits on queries, transactions, streaming, and batches. Paginated or keyset-based reads can reduce cursor hold time compared to unbounded streams. For large exports, consider dedicated snapshots/exports, key-range batches, or read replicas; do not hold an OLTP transaction open for minutes while a client slowly downloads rows.

### 16.4. Testing for connection leaks

In test environments, intentionally configure a small pool so leaks surface early; inject faults mid-flow; assert active/idle counts after every test; confirm connections return to the pool. Leak detection logs should capture the call site and borrow age without logging sensitive data or credentials.

## 17. Scenario example: pool exhaustion after a business-logic bug

An order-processing API has a max pool of 30 connections. After deploying a new release, active connections climb steadily to 30, idle drops to 0, and new requests time out acquiring connections. The database shows numerous `idle in transaction` sessions bearing the API's `application_name`.

### 17.1. Initial hypothesis

An error-handling path after updating inventory threw an exception before commit/rollback. Connections were borrowed from the pool without being returned, or transactions remained open. Other requests held connections while calling an external payment service.

### 17.2. Comparing metrics

| Metric | Before deployment | After deployment |
|---|---:|---:|
| Pool active | 8–14 | 30 continuously |
| Pool idle | 16–22 | 0 |
| Pending borrowers | 0 | 45 |
| Connection usage p95 | 120 ms | 18 s |
| DB idle in transaction | 0–1 | 17 |
| Max transaction age | 0.8 s | 95 s |

These numbers are hypothetical. They show connection usage duration rising alongside transaction age and idle-in-transaction session count—strong evidence to inspect transaction scope and cleanup.

### 17.3. Remediation

1. Locate the faulty call site via leak warnings and trace IDs.
2. Fix the code with try-with-resources and rollback on exceptions.
3. Move the payment call outside the transaction; write an outbox record or pending state if business rules permit.
4. Add an appropriate transaction deadline and idle-in-transaction timeout.
5. Terminate stale sessions per DBA procedure and monitor rollbacks.
6. Test exceptions, timeouts, and network disconnects.
7. Re-measure pool active/idle, acquisition latency, transaction age, and request p99.

Increasing the pool from 30 to 100 might temporarily mask symptoms without fixing the leak; it could also feed more idle-transaction sessions into the database and worsen contention.

## 18. Workflow for investigating connection leaks and abandoned transactions

1. **Identify the symptom:** pool acquisition timeouts, connection limits, request latency, lock waits, or log/undo growth.
2. **Read pool metrics:** active/idle/pending, acquisition latency, usage duration, leak warnings, and connection creation failures.
3. **Correlate database sessions:** group by user, application, host, and state; look for idle-in-transaction or sleeping sessions with open transactions.
4. **Inspect transaction age:** find transactions older than business thresholds; compare state age and query age.
5. **Check blockers and cleanup:** lock graph, vacuum/purge/version store, log reuse, and transaction rollbacks.
6. **Map back to code:** use application name, trace ID, leak stack traces, and transaction boundary logs.
7. **Mitigate the incident:** roll back/close sessions in a controlled manner; do not mass-kill based on a single state field.
8. **Fix the root cause:** resource management, transaction scope, cancellation, pool reset, timeouts, and idempotency.
9. **Test failure modes:** exceptions, timeouts, client disconnects, network partitions, DB restarts, and lost commit responses.
10. **Re-measure:** pool usage, DB session age, lock waits, p95/p99 latency, error rates, and data correctness.

## 19. Common mistakes

- **Closing connections only at the end of a method:** exceptions or early returns skip cleanup; use try-with-resources or `finally`.
- **Assuming `close` always closes the socket:** with a pool, `close` usually returns the handle to the pool; understand reset and eviction.
- **Confusing idle connections with idle transactions:** normal idle connections may be retained by the pool; idle transactions keep transactions open and can hold snapshots/locks.
- **Enlarging the pool immediately upon acquisition timeouts:** if the database is saturated or leaking, a larger pool makes things worse.
- **Using HTTP timeouts instead of query/transaction timeouts:** a client stopping its wait does not guarantee the server cancelled and rolled back.
- **Setting only a statement timeout:** transactions can stay open after a statement is cancelled; the application must roll back.
- **Holding transactions during external API calls:** connections and snapshots stay pinned across unpredictable network durations.
- **Returning connections while streams remain open:** consumers may keep reading the result set after the connection returns to the pool.
- **Sharing a JDBC connection across multiple threads:** causes unpredictable state and operation ordering bugs.
- **Relying on server idle timeouts for cleanup:** waiting for server disconnects leaves locks and snapshots held far too long.
- **Killing all `Sleep` sessions:** can sever healthy pooled connections and miss sessions holding transactions.
- **Blindly retrying commits:** a lost response does not prove the transaction failed to commit; can create duplicate business records.
- **Skipping session state resets:** later requests may inherit isolation level, schema, role, timezone, or session locks from earlier requests.
- **Not monitoring transaction age:** sessions running no queries can still pin resources and block cleanup.

## 20. Self-check exercises

**Exercise 1.** A pool has 40 connections; active is stuck at 40, idle is 0, and pending borrowers are climbing. The database shows 25 `idle in transaction` sessions. What should you inspect before enlarging the pool?

*Hint:* Transaction age, application/host, locks and blockers, call sites borrowing connections, exception/rollback branches, transaction scope, and network calls inside transactions.

**Exercise 2.** Why is an `idle` session in PostgreSQL different from `idle in transaction`?

*Hint:* An `idle` session normally has no open transaction; `idle in transaction` has started a transaction without sending further commands, and can pin snapshots/locks and block vacuum from reclaiming old tuple versions.

**Exercise 3.** A JDBC method returns `Stream<Customer>` for the caller to process later. What is the resource lifecycle risk?

*Hint:* The stream may be lazy and pin the `ResultSet`/`Statement`/`Connection` until consumption finishes. Ownership for closing the stream must be explicit, and holding connections during slow non-database processing must be avoided.

**Exercise 4.** The application times out while calling `commit()`. Why can you not assume the transaction rolled back?

*Hint:* The server may have already committed and flushed the log while the response was lost. You need an idempotency key or operation ID lookup before retrying.

**Exercise 5.** The MySQL process list shows a thread in `Sleep` for 120 seconds. Is that enough evidence to conclude it is harmless?

*Hint:* No. Cross-reference `innodb_trx` by thread ID, transaction age, lock waits, and undo/purge impact; a `Sleep` thread can still hold an open transaction.

**Exercise 6.** SQL Server shows a `sleeping` session with `open_transaction_count=1`. What details should you cross-check?

*Hint:* Transaction begin time, host/program/login, active requests and waits, locks, log reuse wait, and version store if using row versioning; coordinate with the owner before killing.

## 21. Optimization takeaways

Connection leaks are bugs where connections are not returned to the pool; idle connections are normal when intentionally retained by a pool; idle in transaction is a session that started a transaction without committing or rolling back. These three states behave differently and must be diagnosed using both pool metrics and database transaction state.

Manage connections with try-with-resources or equivalent constructs, close statements and result sets, terminate transactions on all paths, and keep transaction scopes short. Avoid calling external services inside transactions unless business requirements truly demand it; layer timeouts appropriately; monitor connection usage duration, pending borrowers, transaction age, lock waits, and MVCC/log cleanup. When handling abandoned sessions, verify ownership and impact before terminating. After fixes, test exceptions, timeouts, and network drops, then confirm pool capacity recovers, transactions no longer hang, and no duplicate writes occur.
