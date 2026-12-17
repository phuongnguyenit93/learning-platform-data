# Separating Connection Acquisition Timeout, Query Timeout, and Transaction Timeout

A JDBC operation can wait across multiple stages: waiting to acquire a connection from the pool, establishing a physical connection to the database, waiting for the database to execute SQL, waiting for the network to return data, and completing the transaction. These waits hold different resources. A request can time out waiting for a connection even when the database is healthy; a query can run long even when a connection was granted immediately; a transaction can exceed its deadline because it spans multiple queries, lock waits, and processing time between queries.

Therefore, never use a single timeout to substitute for all of them. Connection acquisition timeout protects the connection wait queue; connect timeout protects creating a new physical connection; query timeout bounds the execution time of a single statement according to the JDBC driver's capability; transaction timeout bounds the budget of a unit of transactional work per the transaction manager or database configuration. Network timeout and application deadline add further boundaries. They must work together to avoid holding connections, threads, and transactions too long.

## 1. Lifecycle of a JDBC operation

A request accessing the database typically passes through these steps:

~~~text
Application admission
       |
       v
Get connection from DataSource
       |
       +---- wait for pool lease
       |
       +---- create physical DB connection if needed
       |           |
       |           +---- DNS / TCP / TLS / authentication
       |
       v
Begin or join transaction
       |
       v
Create and execute Statement
       |
       +---- wait for DB execution / locks
       |
       +---- fetch ResultSet over network
       |
       v
Commit or rollback
       |
       v
Close ResultSet / Statement / Connection
       |
       v
Return connection lease to pool
~~~

Some steps may be combined or performed lazily by libraries. For example, a pool may only create a physical connection on demand; a transaction manager may begin the transaction when the connection is acquired or when the first SQL statement runs. Nevertheless, each timeout type still serves a distinct purpose.

## 2. Distinguishing the timeouts

| Timeout | Phase protected | Typically configured at | Does not replace |
| --- | --- | --- | --- |
| Connection acquisition timeout | Waiting for a connection lease from the pool | Connection pool | Query execution, transaction duration |
| Connect timeout | Creating a new physical connection to the DB | JDBC driver / DataSource | Waiting for a held connection in the pool |
| Query timeout | Executing a single Statement | JDBC Statement and driver | Total time of multiple queries or full transaction |
| Network timeout | Waiting for DB response over the network for a request | JDBC Connection / driver | Pool acquisition or end-to-end business logic |
| Lock wait timeout | Waiting for row/table/database locks | Database | Pool acquisition or general query time |
| Transaction timeout | Overall budget of the transaction | Transaction manager or DB | Guaranteeing cancellation of all in-flight client I/O |
| Application deadline | Entire business operation | Application | Automatically halting operations without cancellation |

Option names vary across pools, drivers, transaction managers, and databases. When configuring them, consult the exact API and version in use.

## 3. Connection acquisition timeout

Connection acquisition timeout is the maximum time a caller waits for an available connection from the DataSource or pool. In JDBC, applications typically obtain connections via `DataSource.getConnection()`. The standard `DataSource` API has no uniform `Duration` parameter per acquisition call; timeout configuration usually depends on the pool implementation.

### 3.1. Why must callers wait for a connection?

The pool may be unable to grant a connection immediately because:
- All connections are borrowed by other requests.
- A new connection is being created.
- Old connections are being validated or evicted.
- The pool has reached maximum size.
- Connections are held long due to unclosed transactions or `ResultSet`s.
- The database is refusing additional connections.
- The pool is recovering after a network failure.

If the pool has no idle connections and cannot create more, the caller waits until a connection is returned or the acquisition timeout expires.

### 3.2. Acquisition timeout vs. connect timeout

Suppose a pool has 20 connections:
- If all 20 connections are borrowed, the 21st request must wait for a lease to be returned. This is pool acquisition wait.
- If the pool has capacity and needs to open a new physical connection, but the DB does not respond to TCP connect, this is the connect phase.
- If the pool cannot create a new connection because it is at max size, raising connect timeout will not help the 21st request get a connection.

Depending on the implementation, creating a physical connection may fall within the time a caller waits to acquire a connection. Still, pool acquisition timeout and driver connect timeout remain two different limits: one bounds waiting on the pool, the other bounds establishing a new connection.

### 3.3. Pool-dependent configuration

Common configuration names:

| Pool | Connection wait setting |
| --- | --- |
| HikariCP | `connectionTimeout` |
| Apache Commons DBCP | `maxWaitMillis` or corresponding `Duration` setting by version |
| c3p0 | `checkoutTimeout` |
| Tomcat JDBC Pool | `maxWait` |

Names, units, and semantics can change across versions. Check the documentation for the pool in use. Do not take a HikariCP property name and apply it to another DataSource.

### 3.4. HikariCP example

~~~java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(username);
config.setPassword(password);

config.setMaximumPoolSize(20);
config.setConnectionTimeout(1_500);

HikariDataSource dataSource = new HikariDataSource(config);
~~~

In this example, `connectionTimeout` bounds how long a caller waits for the pool to grant a connection under HikariCP semantics. It is neither a query timeout nor the JDBC driver's TCP connect timeout.

Pool size must be based on database capacity, replica count, workload, and connection hold time. Raising `maximumPoolSize` may reduce pool waits in the short term while increasing the sessions and concurrency the DB must handle.

### 3.5. Holding connections long exhausts the pool

A connection lease should exist only for the duration needed to access the database. Do not hold a connection while:
- Calling another HTTP service.
- Waiting on user input.
- Sleeping or waiting on a queue.
- Performing long CPU work that does not need the DB.
- Sending slow data to a client.
- Waiting on a `Future` on the same executor.

Closing `Connection` in try-with-resources usually returns the lease to the pool rather than closing the physical connection. If `ResultSet` or `Statement` remain open, close them as well to release cursors, server-side resources, and driver state.

### 3.6. Pool acquisition timeout is an overload signal

If acquisition timeouts rise, investigate:
- Active/leased connections.
- Idle/available connections.
- Pending waiters.
- Connection hold time.
- Query duration.
- Transaction duration.
- Connection leak warnings.
- DB max connections and replica count.

Do not simply increase the timeout. Longer timeouts keep more requests queued longer, retaining request contexts and threads longer, driving up heap and latency.

## 4. Connect timeout when creating a physical connection

Connect timeout limits how long the JDBC driver waits to establish a new physical connection to the database. It may cover DNS, TCP handshake, proxy, TLS, or authentication depending on the driver and how it splits phases.

### 4.1. Connect timeout applies only when opening a new connection

If the pool hands out an existing idle connection, no new TCP connect occurs. In that case, connect timeout does not bound pool lease wait time.

If the pool must create a physical connection, the driver connect timeout may apply to that new connection phase. Whether the pool counts that time inside the acquisition budget depends on the implementation.

### 4.2. Configuration usually depends on the JDBC driver

The standard JDBC API has no unified connect timeout property across all drivers. Drivers may support:
- Properties in the JDBC URL.
- `Properties` passed to `DriverManager.getConnection`.
- DataSource-specific setters.
- Separate socket timeout or TLS settings.

For instance, property names and units differ across PostgreSQL, MySQL, SQL Server, Oracle, and other drivers. Do not copy settings across drivers without checking documentation for the exact version.

### 4.3. Connect timeout is not query timeout

A connection may be established in 50 ms, yet the subsequent query may wait 20 seconds on a lock. Raising connect timeout does not change how long the database takes to execute SQL.

Conversely, an overly long connect timeout can make the pool wait long when creating physical connections while the database or network is failing. Coordinate connect timeout with acquisition timeout and the overall deadline.

## 5. Query timeout in JDBC

JDBC provides `Statement.setQueryTimeout(int seconds)` to set the maximum number of seconds the driver waits for a `Statement` to execute, subject to driver support.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "select id, status from jobs where id = ?")) {

    statement.setQueryTimeout(3);
    statement.setLong(1, jobId);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processRow(resultSet);
        }
    }
}
~~~

`setQueryTimeout` accepts whole seconds. A value of `0` means no wait limit under this API. When the timeout expires, the driver must at least attempt to cancel the executing `Statement` and typically throws `SQLException`, possibly `SQLTimeoutException` depending on the driver.

### 5.1. Query timeout applies per Statement

A transaction may execute multiple SQL statements:

~~~text
BEGIN
  UPDATE account       2 seconds
  INSERT ledger        1 second
  SELECT summary       2 seconds
COMMIT
~~~

Even if each `Statement` has a 3-second query timeout, the total transaction can exceed 3 seconds. Query timeout is not transaction timeout.

Apply timeouts to every `Statement` created within the transaction, or use a framework/transaction manager that propagates query timeouts to appropriate statements. Do not assume a timeout set on one statement automatically carries over to the next.

### 5.2. Query timeout does not always bound full ResultSet retrieval

JDBC defines query timeout around `Statement` execution, but how drivers handle data fetching, cursors, and networking varies. With large `ResultSet`s or small fetch sizes, reading all rows can extend well after `executeQuery` returns.

If the application streams a `ResultSet` for a long time:
- Bound row count or processing duration.
- Configure network/socket timeouts if supported by the driver.
- Close `ResultSet` and `Statement` when stopping early.
- Do not hold transactions and connections longer than needed.
- Verify whether the driver fetches in batches or materializes the full result.

Do not rely on query timeout as the sole guarantee for the total duration of reading a large `ResultSet`.

### 5.3. Drivers may implement timeouts differently

JDBC requires the driver to attempt cancelling the `Statement` on timeout, but the degree and timing depend on the driver/database. Some drivers send a cancel request to the server; some require an active network path to send the cancel signal; some may detect timeout only after a network call returns.

Therefore, test on the exact driver and database:
- Long-running CPU-bound queries.
- Queries waiting on locks.
- Unresponsive servers.
- Slow `ResultSet` streaming.
- Connection resets mid-query.
- Cancel requests sent while the calling thread is waiting.

### 5.4. Do not use query timeout in place of lock timeout

A query may spend most of its time waiting on a lock. Query timeout limits total `Statement` execution per the driver, whereas lock wait timeout is a database-side limit on waiting for locks.

For example, PostgreSQL provides `statement_timeout` and `lock_timeout`; `idle_in_transaction_session_timeout` limits sessions sitting idle inside a transaction. These are server/database settings, not portable JDBC APIs. Names and semantics differ across DBMSs.

### 5.5. Framework-level query timeouts

Frameworks such as Spring JDBC may allow configuring query timeouts on `JdbcTemplate` or propagating transaction timeouts to `Statement`. Verify actual behavior:
- Is the timeout set on every `Statement`?
- Does it apply to batches, stored procedures, and streaming queries?
- Is it propagated via `DataSourceUtils`/transaction-bound connections?
- Is it overridden by per-statement timeouts?

Never assume from an annotation or config alone that the driver enforces the timeout as intended.

## 6. JDBC Connection network timeout

JDBC `Connection` provides `setNetworkTimeout(Executor, int milliseconds)`. It sets the maximum time the driver waits for the database to respond to a network request per JDBC semantics.

~~~java
connection.setNetworkTimeout(timeoutExecutor, 2_000);
~~~

Network timeout differs from query timeout:
- Query timeout targets a `Statement`.
- Network timeout applies to waiting for a DB response over the network on a `Connection`.
- Pool acquisition timeout occurs before the application receives a `Connection` lease.
- Connect timeout applies when creating a new physical connection.

When network timeout expires, the driver may throw `SQLException` and the `Connection` is marked closed per the JDBC contract. Do not continue using that connection as if it were healthy; the pool must discard the broken connection.

### 6.1. Choosing an Executor for network timeout

JDBC requires passing an `Executor` for the driver to use when handling timeout/abort. Use an executor with an appropriate lifecycle and never pass an already shut-down executor. Do not create a new thread arbitrarily per connection.

This executor must remain alive as long as connections using network timeout exist. If the application owns the executor, shut it down only after the associated connections have closed.

### 6.2. Network timeout does not replace connect timeout

`setNetworkTimeout` applies to requests over an existing `Connection`. It does not bound physical connection creation before the `Connection` is returned to the application.

Nor should it be treated as an application deadline. A transaction making multiple round trips can exceed the network timeout in total time as long as each individual request completes within the threshold.

### 6.3. Avoid setting network timeout too low

An overly aggressive network timeout can close healthy connections during high database load or network jitter. Closed connections must be recreated, increasing connection churn and pool pressure.

Choose a value based on high-percentile latency, network behavior, and SLOs, leaving reasonable headroom.

## 7. Transaction timeout

Transaction timeout limits how long a transaction may exist according to the transaction manager or database. A transaction can include multiple `Statement`s, lock waits, reads/writes, and application processing time.

Standard JDBC `Connection` has no portable `setTransactionTimeout` method. Configuration depends on your transaction management layer:
- JTA transaction manager.
- Spring transaction manager.
- Framework/container managing transactions.
- Database-side transaction/statement/session settings.

### 7.1. JDBC local transactions

JDBC enables transactions by disabling auto-commit:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        updateAccount(connection);
        insertLedger(connection);
        updateSummary(connection);
        connection.commit();
    } catch (SQLException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

This snippet illustrates commit/rollback; it does not enforce a transaction timeout. The application must bound time at the transaction manager, database, or application deadline level and apply query timeouts to individual `Statement`s as needed.

If `commit` throws due to a dropped network connection, commit state may be unknown from the client perspective. Do not assume rollback succeeded or that the transaction definitely did not commit; use idempotency/reconciliation for critical operations.

### 7.2. JTA transaction timeout

With JTA, the transaction manager may allow setting a timeout before starting a transaction, e.g. via `UserTransaction.setTransactionTimeout(seconds)`. This timeout applies per transaction manager contract to transactions started afterward.

How the transaction manager handles expiration may be marking rollback-only, requesting rollback, or cancelling per its implementation. Do not assume it immediately interrupts a blocking JDBC call inside the driver.

### 7.3. Spring transaction timeout

Spring allows setting a timeout on transaction definitions or annotations, e.g.:

~~~java
@Transactional(timeout = 5)
public void transferFunds(...) {
    debit();
    credit();
    writeAudit();
}
~~~

Timeout is in seconds in common Spring configurations. It applies when the method actually runs inside a transaction managed by the transaction manager; self-invocation or non-proxied calls may not trigger the annotation as expected.

The timeout declared on a transaction definition primarily applies when the transaction manager creates a new transaction. If the method joins an existing transaction, the active transaction's timeout usually continues governing; an inner method's annotation does not automatically shorten the parent transaction's deadline. Verify propagation and transaction manager configuration when nesting service calls.

Whether the timeout is propagated down to JDBC `Statement`s depends on the transaction manager, `DataSource`, and how the framework acquires connections. Verify the actual configuration and test with slow queries; an annotation does not guarantee that every blocking network operation is interrupted on time.

### 7.4. Transaction timeout is not idle-in-transaction timeout

A transaction may be executing queries, waiting on locks, or sitting idle because the application holds the connection while doing other work. Databases may provide separate settings:
- Statement execution timeout.
- Lock wait timeout.
- Idle-in-transaction timeout.
- Transaction lifetime or transaction age limit.

These settings are not interchangeable. Idle-in-transaction timeout handles sessions that opened a transaction without sending commands for a period; it does not replace an overall transaction deadline.

### 7.5. Long transactions hold many resources

Long transactions can:
- Hold connections out of the pool.
- Hold row/table locks.
- Hold snapshots/MVCC versions and slow down vacuum/cleanup in some DBs.
- Tie up threads or virtual threads.
- Retain objects and `ResultSet`s on the heap.
- Increase the probability of deadlocks and lock contention.
- Make rollbacks more expensive.

Keep transactions short and avoid HTTP calls or long CPU work inside transactions unless necessary. Read required data, close `ResultSet`/`Statement`, and finish the transaction before doing non-DB work when business semantics allow.

## 8. Coordinating timeouts with a single application deadline

A business request may have a 2-second total budget. Do not set 2-second acquisition, 2-second query, and 2-second transaction timeouts independently and expect the request to finish in 2 seconds.

Create a monotonic deadline once, then compute remaining time before each phase:

~~~java
long deadlineNanos =
        System.nanoTime() + TimeUnit.SECONDS.toNanos(2);

long remainingNanos() {
    return deadlineNanos - System.nanoTime();
}
~~~

Use `System.nanoTime` to measure elapsed time, not wall clock time. In production, validate input durations, cap maximum values, and prevent overflow when computing deadlines.

### 8.1. Illustrative budget allocation

| Phase | Illustrative budget |
| --- | ---: |
| Admission and connection wait | 150 ms |
| Creating physical connection if needed | 300 ms |
| Query and lock wait | 900 ms |
| Commit/rollback and network | 250 ms |
| Result processing | 200 ms |
| Safety margin | 200 ms |
| Total | 2,000 ms |

Phases may overlap or be combined by libraries; the table simply aids budget reasoning. In actual configuration, measure phase latencies and ensure individual timeouts do not exceed remaining deadline.

### 8.2. Query timeout has whole-second granularity

`Statement.setQueryTimeout` takes whole seconds, not `Duration`. If 300 ms remain in the deadline, setting a 1-second query timeout exceeds the overall budget. This JDBC API cannot accurately express sub-second budgets.

If a sub-second deadline is needed, you may need:
- Database-side statement timeout with finer resolution.
- Driver-specific timeouts.
- Controlled cancellation mechanisms.
- Application deadlines to stop starting subsequent steps.
- Appropriate network timeouts.

Do not round timeouts up and claim strict deadline enforcement.

### 8.3. Acquisition and transaction start at different times

If you acquire a connection first and start the transaction afterward, pool wait time may not count against the transaction manager's transaction timeout. If a framework manages both acquisition and transaction start, ordering may differ.

Therefore, the application deadline should start at the business boundary, before waiting on the pool. Transaction timeout is an additional safeguard for the transaction, not the sole overall clock.

## 9. Cancellation on timeout

Timeouts do not automatically guarantee the database stops work immediately. Understand cancellation mechanisms at every layer.

### 9.1. `Statement.cancel`

JDBC provides `Statement.cancel()` so a thread can request cancelling an executing `Statement`. The driver/database determines how cancellation is sent and when execution stops.

~~~java
statement.cancel();
~~~

Cancellation may require a network round trip and can fail if the connection is already lost. It does not replace query timeout or transaction rollback.

### 9.2. `Future.cancel(true)` is insufficient to stop a query

If a JDBC call runs on an executor wrapped in a `Future`, `cancel(true)` requests interrupting the worker thread. Many JDBC drivers do not stop a query simply because the thread was interrupted.

If the application needs to cancel a query:
- Keep a reference to the `Statement` to call `cancel()`.
- Set a query timeout.
- Use driver/database cancellation APIs if needed.
- Close or abort the connection per policy when the driver is stuck.
- Roll back the transaction if the connection is still usable.
- Wait until the operation actually finishes before returning the connection to the pool.

Do not release a semaphore or connection lease just because the `Future` transitioned to cancelled while the JDBC call is still running.

### 9.3. Check transaction state after query timeout

Some databases mark a transaction aborted after a statement timeout or query error. Subsequent statements continue failing until rollback.

On timeout:
1. Stop executing further statements.
2. Attempt rollback if the connection is still valid.
3. Close `ResultSet` and `Statement`.
4. If the connection is broken or a network timeout occurred, let the pool evict the connection.
5. Never return a connection with dirty transaction state to the pool.
6. Record SQLState, vendor code, and exception chain.

Pools typically reset certain state when connections are returned, but that does not substitute for proper rollback of the current transaction.

## 10. Retrying at the right boundary

Retrying a single `Statement` inside a failing transaction is usually unsafe. The transaction may already be marked rollback-only, or the database may have partially rolled back per its semantics.

A generally safer strategy:
1. Stop the failed transaction.
2. Roll back and close resources.
3. Acquire a new connection.
4. Start a new transaction.
5. Retry the entire unit of business work if the operation is idempotent.
6. Cap retry count and use backoff/jitter.
7. Stop when the application deadline expires.

### 10.1. Commit timeout has an uncertain outcome

If the client loses network connectivity during commit, the server may have committed while the acknowledgement was lost. Retrying the entire transaction can duplicate side effects.

For critical operations, use idempotency keys, unique business keys, a transactional outbox, or reconciliation mechanisms. Never treat a timeout as proof that the transaction did not commit.

### 10.2. Retries do not cure pool exhaustion

If pool acquisition timeouts occur because connections are held too long, retrying immediately just adds more waiters. Investigate connection hold time, leaks, transaction duration, and query latency first.

## 11. Managing connection and Statement lifecycles

The connection pool manages physical connections; the application borrows a connection lease and returns it via `close()`. Child resources like `Statement` and `ResultSet` must be closed in order.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(SQL)) {

    statement.setQueryTimeout(2);
    statement.setLong(1, accountId);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processRow(resultSet);
        }
    }
}
~~~

Try-with-resources closes `ResultSet` before `Statement` and then `Connection` in reverse order of declaration. With a pool, `Connection.close` normally returns the lease to the pool. Do not hold `Connection` in shared fields or pass it to parallel tasks without an explicit concurrency contract.

### 11.1. Do not share a Connection concurrently

A JDBC `Connection` should generally not be used concurrently by multiple threads. The driver may not support concurrent statements, or transaction semantics may interleave. Each unit of work should have clear ownership of its own connection lease or coordinate sequentially.

### 11.2. Do not hold connections across network calls

Bad pattern:
- Acquire connection.
- Read data.
- Call an HTTP API taking 5 seconds.
- Update DB.
- Commit.

If a transaction does not need to span the HTTP call, close the transaction/connection before calling the remote service. Holding a connection across network waits shrinks pool capacity and can create resource deadlocks between DB and HTTP pools.

### 11.3. Connection leak detection

Some pools provide a leak detection threshold to log stack traces when connections are held long. This is usually a diagnostic tool, not a safe auto-reclaim mechanism. Do not rely on a leak detector instead of try-with-resources or proper transaction cleanup.

## 12. Pool sizing and fleet-wide budgets

Pool size must match database capacity, not just application thread count.

~~~text
maximum DB connections from service
    = replica count × per-instance pool maximum
~~~

For example, 8 replicas with a max pool of 20 connections each can open 160 physical connections from the service. Subtract DB connections reserved for admin, migrations, monitoring, batches, and other services.

### 12.1. Enlarging the pool does not always raise throughput

If the DB is already saturated on CPU or I/O, adding connections can:
- Increase queries competing for locks.
- Increase context switching on the DB.
- Increase memory/session overhead.
- Worsen p95/p99 latency.
- Increase deadlocks and timeouts.

A smaller pool with appropriate concurrency can yield steadier throughput. Measure query latency, DB CPU, lock waits, and connection utilization before changing pool max.

### 12.2. Connection hold time is a key metric

Pool capacity depends on how long each connection is held. If requests hold connections longer due to non-DB processing, the pool can exhaust even when SQL execution is fast.

Track:
- Acquisition wait duration.
- Connection lease duration.
- Time spent executing SQL.
- Time spent fetching `ResultSet`.
- Time spent idle inside a transaction.
- Time between last statement and commit/rollback.

If lease duration is much larger than query time, look for code holding connections without using them.

## 13. Metrics and classifying timeouts

| Metric | Meaning | Signal to investigate |
| --- | --- | --- |
| Pool active/leased | Borrowed connections | Constantly hitting max |
| Pool idle/available | Ready connections | Sustained at 0 |
| Pool pending/waiters | Callers waiting for connections | Steadily rising |
| Acquisition latency | Time to acquire connection | p95/p99 rising |
| Physical connect duration | Creating new connections | Slow DNS/TCP/TLS/auth |
| Query duration | Execution time per Statement | Slow queries or lock waits |
| ResultSet fetch duration | Time reading full results | Slow fetch or oversized results |
| Transaction duration | From begin to commit/rollback | Transactions holding connections long |
| Rollback count | Rolled-back transactions | Spiking after timeouts or errors |
| Query timeout count | Expired statements | SQL or DB capacity issue |
| Network timeout count | DB response too slow/lost connection | Network or DB overload |
| Connection creation failure | Failed creating physical connection | DB unavailable or auth/network |
| Connection leak warning | Lease exceeded threshold | Broken resource lifecycle |
| DB lock wait/deadlock | Waiting on locks in database | Transaction ordering/contention |

Record timeouts by phase, not just a generic message. Logs should include operation name, query category, pool name, endpoint/service, attempt, remaining deadline, SQLState, and vendor error code. Do not log passwords, connection URLs with secrets, or sensitive bind values.

## 14. Production timeout investigation runbook

When the application encounters SQL timeouts or pool waits:

1. Identify exception type, SQLState, vendor code, and failing phase.
2. Check pool active, idle, pending, and acquisition latency.
3. Measure connection lease duration and locate long-held connections.
4. Check physical connect duration and DNS/TCP/TLS/authentication errors.
5. Identify which `Statement` timed out and its execution duration.
6. Inspect query plans, DB CPU, I/O, lock waits, and deadlocks.
7. Check whether `ResultSet` is huge or fetching slowly.
8. Measure transaction duration and idle-in-transaction time.
9. Verify rollback/cleanup ran before connections returned to the pool.
10. Check whether retries are amplifying load or duplicating side effects.
11. Compare total duration against the application deadline.
12. Adjust timeouts/pool size only after identifying the bottleneck.

## 15. Example coordinating acquisition, query, and transaction timeouts

Illustrative example using HikariCP, JDBC query timeout, and Spring transaction timeout. Settings belong to distinct layers:

~~~java
HikariConfig poolConfig = new HikariConfig();
poolConfig.setJdbcUrl(jdbcUrl);
poolConfig.setMaximumPoolSize(16);
poolConfig.setConnectionTimeout(800);

HikariDataSource dataSource = new HikariDataSource(poolConfig);
~~~

In the service:

~~~java
@Transactional(timeout = 4)
public Account loadAccount(long id) throws SQLException {
    Connection connection = DataSourceUtils.getConnection(dataSource);
    try {
        try (PreparedStatement statement =
                     connection.prepareStatement(
                             "select id, balance from account where id = ?")) {

            statement.setQueryTimeout(2);
            statement.setLong(1, id);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    return null;
                }
                return new Account(
                        resultSet.getLong("id"),
                        resultSet.getBigDecimal("balance"));
            }
        }
    } finally {
        DataSourceUtils.releaseConnection(connection, dataSource);
    }
}
~~~

This example illustrates the configuration layers, with important Spring caveats:
- When the transaction manager has bound a connection to the transaction, use `DataSourceUtils` to obtain the connection in the transaction context.
- Call `DataSourceUtils.releaseConnection` in `finally`; when the connection is transaction-bound, Spring retains it until the transaction finishes, whereas when unbound, it is returned/closed per lifecycle.
- Do not call `Connection.close` directly to manually terminate a transaction-bound connection; let the transaction manager manage lifecycle.
- Hikari `connectionTimeout` is pool wait time, query timeout is per `Statement`, and Spring transaction timeout is the transaction scope.
- Both driver and transaction manager must support timeouts with the desired semantics.

Using `JdbcTemplate` is usually safer because the framework manages connection/statement lifecycles:

~~~java
@Transactional(timeout = 4)
public Account loadAccount(long id) {
    return jdbcTemplate.queryForObject(
            "select id, balance from account where id = ?",
            (rs, rowNum) -> new Account(
                    rs.getLong("id"),
                    rs.getBigDecimal("balance")),
            id);
}
~~~

`JdbcTemplate` query timeout can be configured on the template or via `Statement` settings depending on the Spring version. Verify that transaction timeout is propagated down to `Statement` in your stack; do not assume it from the annotation alone.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using connect timeout as acquisition timeout | Requests still wait on exhausted pool | Set pool acquisition timeout |
| Using query timeout as transaction timeout | Multiple queries together exceed deadline | Set a separate transaction timeout |
| Using transaction timeout as network timeout | JDBC calls can still block in driver | Configure network/driver timeout and cancellation |
| Assuming JDBC has portable pool timeouts | Setting has no effect on other DataSources | Use pool-specific settings |
| Setting query timeout only on the first query | Later statements remain unbounded | Apply per Statement or via framework |
| Treating query timeout as ResultSet fetch timeout | Reading large bodies can drag on | Measure fetch and set network/application deadline |
| Retrying immediately on acquisition timeout | More waiters and pool pressure | Investigate hold time, throttle admission |
| Raising pool size when DB is saturated | DB contention rises | Measure DB capacity and concurrency |
| Holding connections across HTTP calls | Pool exhausts without querying | Close transaction before external calls |
| Not rolling back after statement timeout | Connection may be in an error transaction state | Roll back or evict connection |
| Assuming cancelling Future stops JDBC | Query may keep running on DB | `Statement.cancel` and driver-specific cancellation |
| Unconditionally retrying after commit timeout | Side effects may duplicate | Idempotency and reconciliation |

## 17. Design checklist

- [ ] Pool connection acquisition timeout is configured.
- [ ] JDBC driver connect timeout is configured for new physical connections.
- [ ] Pool wait is not confused with TCP connect.
- [ ] Query timeout is set on every critical Statement.
- [ ] Verified whether the driver supports cancellation on query timeout.
- [ ] Query execution is distinguished from `ResultSet` fetching.
- [ ] Network timeout is configured if workload needs DB response wait bounds.
- [ ] Transaction timeout is set at the transaction manager or database.
- [ ] Application deadline spans admission, pool, SQL, commit, and result processing.
- [ ] Remaining budget is propagated instead of granting full timeouts per phase.
- [ ] Rollback and cleanup run after errors before returning connections to the pool.
- [ ] Connections are not held while waiting on HTTP, queues, or long CPU work.
- [ ] `ResultSet`, `Statement`, and `Connection` are closed by the proper owner.
- [ ] Pool maximum is budgeted across all replicas and DB connection limits.
- [ ] Pool pending, lease duration, query, transaction, and rollback metrics are monitored.
- [ ] Retries happen at transaction boundaries with backoff, deadlines, and idempotency.
- [ ] Pool exhaustion, connect failure, slow query, lock wait, slow fetch, and commit failure are tested.

Connection acquisition timeout, query timeout, and transaction timeout protect different scopes. Pool timeout bounds waiting for a connection lease; query timeout bounds a single `Statement` per driver capabilities; transaction timeout bounds a transactional unit per the transaction manager or database. Connect and network timeouts protect distinct network segments, while the application deadline keeps the entire request within budget. When timeouts are configured alongside clear ownership, rollback, pool sizing, and retry policies, applications avoid holding connections too long and can pinpoint the exact bottleneck layer rather than blindly raising timeouts or pool sizes.
