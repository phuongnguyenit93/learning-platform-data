# Distinguishing Application Timeouts from Server-Side Transaction Termination

When an API, job, or application reports a timeout, it only indicates that one component stopped waiting within its configured limit. It does not prove that the SQL statement stopped on the database, that the transaction rolled back, or that a `COMMIT` failed.

A request can traverse multiple layers: client, API gateway, application server, connection pool, JDBC driver, network, and database. Each layer has its own timeout and may cancel waiting only at that layer. Propagating a cancellation signal down to lower layers is a separate operation; the signal may arrive late, fail to arrive, or cancel only the current statement while leaving the transaction open.

The key distinctions are:

- **Application timeout:** the application exhausts its wait budget and decides to return an error, stop waiting, or cancel the work.
- **Cancel statement:** the database receives a request to cancel the running SQL statement and stops it according to the DBMS's capabilities.
- **Rollback transaction:** the database undoes uncommitted changes inside the transaction.
- **Indeterminate `COMMIT` outcome at the client:** the server may have committed, yet the response was lost before reaching the application.

These events can happen close together in time, yet they are not synonymous. When integrating an application with a database, design timeouts, cancellation, transaction boundaries, and retries as distinct parts of the same workflow.

## 1. Timeouts Exist at Multiple Layers

A request can have many independent time limits.

| Layer | Example Timeout | What Can Terminate? |
|---|---|---|
| Client/browser/mobile | Request deadline | Client stops waiting for a response |
| API gateway/load balancer | Upstream timeout | Gateway stops waiting for backend or closes connection |
| Application server | Request/async timeout | Server stops processing request or marks request expired |
| Application code | Future/task timeout | Calling thread stops waiting for the result |
| Connection pool | Connection acquisition timeout | Application fails to obtain a connection within the limit |
| JDBC/DB driver | Query/command timeout | Driver requests statement cancellation or stops waiting |
| Socket/network | Read/write timeout | A single I/O operation times out |
| Database | Statement/query timeout | Server cancels the statement per configuration |
| Database | Lock wait timeout | Server terminates a request waiting on a lock |
| Database | Idle transaction/session timeout | Server terminates an idle session or transaction per policy |

A timeout at an upper layer does not automatically reset or alter a timeout at a lower layer. For example, a gateway returning 504 after 30 seconds does not mean the database received a cancel command at second 30.

### 1.1. Connection acquisition timeout is not query timeout

Suppose a pool has only 20 connections and all 20 are in use. The 21st request waits to borrow a connection.

If the pool has `connectionTimeout = 2` seconds, the request may fail after two seconds without ever sending any SQL statement to the database.

This is a failure waiting for a connection in the pool. There is no database statement to cancel for that timeout.

Conversely, if the request has already borrowed a connection and sent an `UPDATE` that runs for 20 seconds, the pool acquisition timeout is no longer relevant. A query/statement timeout or another cancellation mechanism is required.

### 1.2. Query timeout is not the same as socket timeout

Query timeout is typically a policy in the driver or database library that can send a cancel request to the server. Socket read timeout is a limit for a single read of data from the socket.

If a socket timeout occurs, the client may lose the ability to receive the response. The server may still be executing the SQL statement or may have already finished while the response has not yet arrived.

A socket timeout does not necessarily send a valid cancel command. Some drivers attempt to close the connection or send cancellation upon detecting a timeout; behavior depends on the driver and configuration.

### 1.3. Request timeout does not necessarily stop background work

An HTTP request may launch an asynchronous task. The client stops waiting after 10 seconds, yet the worker keeps running because the task was already placed on an executor or queue.

Similarly, a thread calling `Future.get` with a timeout may stop waiting on the `Future` without cancelling the task. Even when calling `Future.cancel(true)`, interruption only takes effect if the task and underlying libraries respond to interrupts.

Therefore, clarify whether a timeout only ends the caller's wait or actually requests work cancellation.

## 2. A Typical Timeline: Application Times Out While Database Keeps Running

Suppose an application submits an aggregation query that takes 40 seconds. The request deadline is 15 seconds.

~~~text
Time          Application               Database
---------------------------------------------------------------
t0            Send SELECT ------------> Receive and execute SELECT
t1            Wait for response         Reading and computing
...
t15           Request timeout expires   Still running
t16           Return timeout error      Still running
...
t40                                     Finish SQL statement
t41                                     Send response (client may no
                                        longer be listening)
~~~

At time t15, only the application's deadline has expired. Unless cancellation reaches and is processed by the server, the database can continue consuming CPU, I/O, and holding resources.

If the statement is inside an open transaction, the transaction can also keep holding locks until it is `COMMIT`ted, `ROLLBACK`ed, the session is terminated, or the server applies another timeout.

### 2.1. Consequences of merely stopping waiting

If an application simply returns a timeout to the user and abandons the connection/task, the following can happen:

- The database keeps running an SQL statement whose result nobody needs anymore.
- The transaction keeps holding locks and blocking other requests.
- The connection is held out of the pool longer than expected.
- The pool runs out of connections even though clients already received errors.
- Retries from the client launch a second query while the first is still running.
- Two executions of the same business operation contend and can produce duplicate side effects.

This is why timeouts must be designed alongside cancellation and resource bounds.

### 2.2. Cancelling a statement does not equal rolling back the entire transaction

A cancel request may terminate only the currently executing SQL statement. The transaction may remain open, depending on the DBMS and error state.

~~~sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE id = 10;

-- A long SELECT times out/is cancelled.

-- The transaction may still hold prior changes and locks
-- until the application issues a valid ROLLBACK or COMMIT.
~~~

If the application catches the timeout error and returns the connection to the pool without ending the transaction, the connection may be reused in an unintended state.

Treat cancellation, rollback, and connection release as separate steps in the handling flow.

## 3. Types of Cancellation and What They Mean

### 3.1. Caller stops waiting

Example:

~~~java
Future<Result> future = executor.submit(task);

try {
    return future.get(5, TimeUnit.SECONDS);
} catch (TimeoutException ex) {
    // Caller timed out waiting.
}
~~~

`TimeoutException` indicates that `get` did not receive a result within five seconds. It does not automatically cancel the task.

To request cancellation:

~~~java
future.cancel(true);
~~~

This attempts to cancel the task and may interrupt the running thread. The task must cooperate with interrupts; JDBC drivers and socket I/O have their own behavior. You cannot infer that the database has definitely stopped.

### 3.2. Cancelling an SQL statement through the driver

Some driver APIs provide a cancel method, such as JDBC `Statement.cancel()`. The driver can send a cancel signal to the database via a channel or protocol supported by the product.

Cancel is an asynchronous request in many implementations. When `cancel()` returns, it does not necessarily prove the server has finished rolling back or released all resources.

The application must handle the statement outcome, transaction state, and connection after cancellation completes.

Do not call cancel on a `Statement` being used by another thread without an explicit lifecycle management mechanism. Coordinate across the thread owning the statement, the connection, and the transaction.

### 3.3. Closing the connection

Closing the connection may cause the server to notice the lost session and stop work associated with that session. However:

- Detecting a lost connection can take time.
- The connection may be managed differently by a proxy or pool.
- The driver may have to close the socket without sending a separate cancel command.
- If `COMMIT` has already been processed by the server, closing the connection cannot undo a completed commit.
- Some DBMSs only roll back the transaction when the session actually terminates.

Closing the connection is a way to release a session when necessary, not an instantaneous confirmation that the transaction did not commit.

### 3.4. Rolling back the transaction

`ROLLBACK` is the command instructing the database to undo uncommitted changes of the current transaction.

~~~sql
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE sku = 'BOOK-01';

ROLLBACK;
~~~

After rollback succeeds, unconfirmed transaction changes are undone per DBMS semantics. If the connection is lost or transaction state is unknown, the application may not receive rollback confirmation even if the server eventually rolls back on session termination.

### 3.5. Commit

`COMMIT` is the point where the transaction becomes confirmed according to the database's durability/transaction semantics.

~~~sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE id = 10;

COMMIT;
~~~

If the client receives a successful `COMMIT` response, the application can treat the transaction as committed per the database contract.

If the client times out or loses connection during `COMMIT`, the outcome may be indeterminate from the client's perspective. The server may have committed while the response was lost; or the transaction may not have committed and rolled back when the session ended.

This case requires special handling; never assume a timeout automatically means rollback.

## 4. Three Time Zones Around COMMIT

A useful way to analyze timeouts is to identify when the timeout occurs.

### 4.1. Timeout before sending COMMIT

~~~text
BEGIN
  |
  v
UPDATE / INSERT
  |
  v
Application times out before sending COMMIT
  |
  v
ROLLBACK or session terminated
~~~

If the application still has the connection and knows the transaction is open, it can `ROLLBACK`. If the connection was lost, the server will typically roll back the uncommitted transaction when it detects session termination.

However, the application must verify state and must never reuse a connection in an unknown state.

### 4.2. Timeout while COMMIT is being sent/processed

~~~text
Application sends COMMIT
       |
       v
Database processes COMMIT
       |
       +---- Server commits successfully
       |        |
       |        v
       |     Response lost
       |
       +---- Commit incomplete / failed
                |
                v
             Client timeout
~~~

The client does not know which branch occurred. This is an **ambiguous commit** (an indeterminate commit outcome on the client side).

Sending `ROLLBACK` after losing the connection cannot reverse an already-committed transaction. Resending the entire operation as a new request can trigger duplicate side effects.

The solution is to use a business identifier or idempotency key to query the outcome before deciding whether to re-execute.

### 4.3. Timeout after COMMIT succeeds

~~~text
Database COMMIT succeeds
       |
       v
Response sent back
       |
       v
Gateway/client timeout or connection drop
~~~

The database has finalized the transaction. The user may see a timeout error even though the data was saved.

When the client retries, the server must recognize it as the same business intent and return the saved result instead of creating a second order or payment.

## 5. JDBC: Query Timeout, Cancel, and Transactions

### 5.1. Statement.setQueryTimeout

JDBC lets you set a timeout on a `Statement`:

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id, status FROM orders WHERE customer_id = ?")) {
    ps.setLong(1, customerId);
    ps.setQueryTimeout(10); // seconds

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read results.
        }
    }
}
~~~

`setQueryTimeout(10)` sets a time limit for statement execution per the JDBC contract and driver capabilities. Upon expiration, the driver typically attempts to cancel the statement and throws `SQLTimeoutException`.

Keep in mind:

- The unit of this API is seconds.
- Actual behavior depends on the driver and DBMS.
- Timeouts can occur while waiting on locks or during execution.
- Do not treat the exception as proof that the transaction rolled back.
- Check connection/transaction state after the error.

### 5.2. Statement.cancel

Another thread can request cancelling a statement:

~~~java
statement.cancel();
~~~

Applications can use this when a request is cancelled or an external deadline expires. However, cancel is a request sent to the driver/database; when the server stops and what state the transaction is in must be determined afterward.

Do not call cancel on a `Statement` actively used by another thread without clear lifecycle management. Coordinate the statement-owning thread, connection, and transaction.

### 5.3. Distinguishing SQLTimeoutException from network errors

Some cases:

- **`SQLTimeoutException`:** driver reports statement execution timeout.
- **`SQLTransientConnectionException`** or network exceptions: the connection cannot continue.
- **`SQLRecoverableException`:** may need to obtain a new connection.
- **`SQLException`** with DBMS `SQLSTATE`/vendor code: specific server error.

Do not catch `SQLException` and treat all occurrences as timeouts. Inspect `SQLSTATE`, vendor code, exception cause, and connection state.

### 5.4. Manual transactions

Example handling a transaction with multiple statements:

~~~java
connection.setAutoCommit(false);

try {
    try (PreparedStatement update = connection.prepareStatement(
            "UPDATE inventory " +
            "SET available = available - 1 " +
            "WHERE sku = ? AND available > 0")) {
        update.setString(1, sku);
        update.setQueryTimeout(5);

        int changed = update.executeUpdate();
        if (changed != 1) {
            throw new IllegalStateException("Insufficient stock or SKU does not exist");
        }
    }

    // Other database operations in the same transaction.

    connection.commit();
} catch (Exception ex) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        ex.addSuppressed(rollbackError);
        // Connection may no longer be safe for reuse.
    }
    throw ex;
} finally {
    // Return connection to pool per pool/framework rules.
}
~~~

This is an illustrative structure. In real applications, handle separately the case where commit was sent but the response was lost. If it is unknown whether `COMMIT` succeeded, rolling back over the old connection cannot resolve the ambiguity; query business state via an idempotency key on a new connection.

### 5.5. Pool timeouts differ from statement timeouts

Pools like HikariCP have `connectionTimeout` to limit how long to wait for a connection from the pool. It does not replace `Statement.setQueryTimeout`.

Also distinguish:

- Connection acquisition timeout.
- Connection validation timeout.
- Idle timeout.
- Maximum lifetime.
- Leak detection threshold.

These settings govern connection lifecycles inside the pool. Not all of them cancel running SQL statements.

## 6. Spring Transactions and Timeouts

### 6.1. @Transactional(timeout = ...)

Spring allows configuring a timeout for a transaction:

~~~java
@Transactional(timeout = 10)
public void processOrder(long orderId) {
    // Read and update data.
}
~~~

This timeout is used by the transaction manager and resource integration within their capabilities. It is not a universal timer that can forcibly halt every SQL statement, HTTP call, or Java code block inside the method.

Depending on the transaction manager, JDBC driver, and how statements are obtained, the timeout may be applied as a query timeout or resource timeout. Verify against your actual stack.

### 6.2. Transaction timeout is not request timeout

An HTTP request may have a 5-second deadline while the transaction is configured for 10 seconds. When the client/gateway expires at second 5, the transaction may keep running if the application does not propagate cancellation or lacks a tighter database timeout.

Conversely, a 5-second transaction timeout may expire while the HTTP request is still waiting. The application must map the transaction error to an appropriate response.

Define an overall request deadline and propagate remaining budget across layers, rather than letting each layer start a fresh full timeout on its own.

### 6.3. Spring rollback rules

Spring by default rolls back transactions on unchecked exceptions (`RuntimeException` and `Error`), whereas checked exceptions normally do not trigger rollback automatically unless `rollbackFor` is configured.

Example:

~~~java
@Transactional(rollbackFor = Exception.class)
public void updateOrder(...) throws Exception {
    // ...
}
~~~

If a timeout is wrapped in a checked exception and omitted from rollback rules, the transaction may fail to roll back as the author expected.

Identify the actual exception thrown by the driver, how Spring translates exceptions, and the method's rollback rules. Do not rely solely on the name `TimeoutException`.

### 6.4. Errors occurring at commit time

The transaction interceptor may only execute `COMMIT` after the method body finishes. Thus, commit errors can surface after the last line of code in the method has run.

If a method returns a result and the interceptor commits afterward, the client can still receive a commit error instead of the result. Across async boundaries or message handling, clarify which point actually confirms the transaction.

Do not send emails, call payment providers, or publish messages before the transaction commits unless those side effects have idempotency/outbox mechanisms.

## 7. PostgreSQL: Server-Side Timeouts and Cancellation

PostgreSQL offers several server-side timeouts with distinct meanings.

### 7.1. statement_timeout

`statement_timeout` limits the total duration a single statement is allowed to run. When exceeded, the server cancels the statement and returns a timeout error.

It can be set per session or per transaction:

~~~sql
SET statement_timeout = '8s';
~~~

Or inside a transaction:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '8s';

SELECT *
FROM orders
WHERE customer_id = 42;

COMMIT;
~~~

`SET LOCAL` only applies to the current transaction. Reset/verify session settings when using a connection pool to prevent leaking settings into another request.

If a statement timeout occurs inside a PostgreSQL transaction, the transaction usually enters an `aborted` state. The application must `ROLLBACK` the transaction or `ROLLBACK TO SAVEPOINT` appropriately before executing any subsequent statement.

### 7.2. lock_timeout

`lock_timeout` limits how long to wait to acquire a lock:

~~~sql
SET lock_timeout = '2s';
~~~

It lets statements fail fast when blocked. It does not limit the total CPU execution time of a query that is not waiting for locks.

If both `statement_timeout` and `lock_timeout` are set, `lock_timeout` should be shorter if you want to cap lock wait time separately. When a statement waits on a lock too long, the error will trigger from `lock_timeout` before `statement_timeout` expires.

### 7.3. idle_in_transaction_session_timeout

This timeout terminates a session that is inside a transaction yet inactive for the specified duration:

~~~sql
SET idle_in_transaction_session_timeout = '30s';
~~~

It helps curb abandoned idle transactions holding locks or snapshots for too long. When the server terminates the session, uncommitted transactions are rolled back.

This is an idle session/transaction timeout, distinct from a running statement timeout.

### 7.4. Cancelling backends with SQL

PostgreSQL provides administrative functions:

~~~sql
SELECT pg_cancel_backend(pid);
~~~

This requests cancelling the backend's current query.

~~~sql
SELECT pg_terminate_backend(pid);
~~~

This requests terminating the backend session. When the session terminates, uncommitted transactions are rolled back.

Both require appropriate privileges. `pg_cancel_backend` does not mean the transaction has ended; after the query is cancelled, the transaction may sit in an `aborted` state and require a rollback.

### 7.5. Cancellation from the client

The PostgreSQL protocol supports `CancelRequest`. The driver can send a cancel request over a separate control connection. If the server receives and processes the request, the current statement is cancelled.

If the client lost network connectivity, the driver cannot send cancel, or the request arrives after the statement finishes, the outcome can still differ from expectations. Applications must handle errors and transaction state rather than inferring them solely from client timeout.

## 8. MySQL InnoDB: Timeouts, Lock Waits, and Sessions

### 8.1. innodb_lock_wait_timeout

This variable limits how long InnoDB waits for a lock:

~~~sql
SET SESSION innodb_lock_wait_timeout = 5;
~~~

Upon expiration, InnoDB reports a lock wait timeout. Under the common default, InnoDB rolls back only the timed-out statement; the entire transaction is not necessarily rolled back. The `innodb_rollback_on_timeout` setting can change behavior to roll back the entire transaction.

Therefore, the application must know the server configuration and must not assume a lock wait timeout always leaves the transaction in the same state as a deadlock.

InnoDB deadlocks are normally detected separately, and a chosen victim transaction is rolled back completely.

### 8.2. max_execution_time

MySQL provides `max_execution_time` to limit execution duration for certain read-only `SELECT` statements, usually in milliseconds and subject to version/statement support.

Hint example:

~~~sql
SELECT /*+ MAX_EXECUTION_TIME(3000) */
       *
FROM orders
WHERE customer_id = 42;
~~~

This is not a general timeout for all `UPDATE`/`INSERT`/`DELETE` statements. Check your MySQL version and applicability rules.

### 8.3. Network timeouts

Relevant variables:

- `net_read_timeout`: how long the server waits for additional data from the client.
- `net_write_timeout`: how long the server waits to write a data block to the client.
- `wait_timeout`: how long the server waits on a non-interactive connection in idle state.
- `interactive_timeout`: timeout for interactive connections depending on how the client connects.

These variables govern network I/O or idle sessions. They are not equivalent to an SQL execution time limit.

### 8.4. KILL QUERY and KILL CONNECTION

MySQL supports:

~~~sql
KILL QUERY <processlist_id>;
~~~

This requests cancelling the connection's currently running statement.

~~~sql
KILL CONNECTION <processlist_id>;
~~~

This terminates the connection/session. Open transactions are rolled back when the session ends.

`KILL QUERY` does not close the connection and does not by default roll back the entire transaction. After a statement is cancelled, the application must check transaction state and issue `ROLLBACK` if business logic cannot proceed.

## 9. SQL Server: Command Timeout and Attention

### 9.1. Client-side command timeout

Drivers such as SqlClient expose `CommandTimeout`. When the limit is exceeded, the client sends an Attention signal asking SQL Server to stop processing the request.

This differs from the client merely stopping socket reads. Yet the application still needs to verify whether the server received and processed the Attention signal, and what state the current transaction is in.

### 9.2. The transaction may still be open

After a statement is cancelled, the transaction is not necessarily rolled back completely. Behavior depends on transaction state, error severity, driver, and settings like `XACT_ABORT`.

In T-SQL, you can inspect:

~~~sql
SELECT XACT_STATE();
~~~

Commonly interpreted values:

- `1`: transaction is active and committable.
- `-1`: transaction is uncommittable and can only be rolled back completely.
- `0`: no active user transaction.

Do not continue business processing after a timeout without checking transaction state.

### 9.3. SET LOCK_TIMEOUT

SQL Server can limit lock wait duration:

~~~sql
SET LOCK_TIMEOUT 3000;
~~~

The unit is milliseconds. Upon expiration, the statement receives a lock timeout error. This is a lock wait limit, not a total execution time limit.

### 9.4. SET XACT_ABORT

For some applications, `SET XACT_ABORT ON` makes a transaction automatically roll back when certain runtime errors occur:

~~~sql
SET XACT_ABORT ON;

BEGIN TRANSACTION;

UPDATE account
SET balance = balance - 100
WHERE id = 10;

COMMIT TRANSACTION;
~~~

Do not treat it as a cure-all for every type of timeout or client error. Test with your actual driver and failure modes; compile errors, cancellations, or connection drops have distinct semantics.

### 9.5. Observing cancelled requests

SQL Server can record Attention events via Extended Events. When investigating command timeouts, correlate client timeout timestamps with Attention events, request status, transaction state, and deadlock/lock wait diagnostics.

## 10. Oracle: Call Timeouts and Cancellation

Oracle JDBC provides specific timeout/cancel mechanisms, for example:

- `Statement.setQueryTimeout` per JDBC.
- `OracleConnection.setCallTimeout` in the Oracle driver, applying a timeout to round-trip database calls depending on driver API/version.
- `Statement.cancel()` to request statement cancellation.
- Resource Manager and server-side policies to govern resources in appropriate configurations.

A call timeout or cancel must not be interpreted as full transaction rollback. If a transaction contains multiple statements, the application must end the transaction according to an explicit policy.

When connection drops during `COMMIT`, the commit outcome may still be indeterminate at the client. Use business keys/idempotency to reconcile.

## 11. Designing Deadlines Across the Entire Request

### 11.1. Do not set independent timeouts without an overall budget

Suppose a request has a 12-second deadline. It must:

- Acquire a connection.
- Run two SQL statements.
- Call an internal service.
- Commit.
- Serialize the response.

If every layer sets its own 12-second timeout, total elapsed time can far exceed the deadline.

Allocate an overall time budget. Illustrative example:

| Stage | Budget |
|---|---:|
| Acquire connection | 500 ms |
| Read SQL | 2 s |
| Write SQL / lock wait | 3 s |
| Application processing | 2 s |
| Commit and finalize | 1 s |
| Reserve / response | 1.5 s |
| Total | 10 s |

The remainder of the deadline is reserved for scheduling, network variance, and slack. Actual numbers must be grounded in SLAs and real latency distributions.

### 11.2. Place server-side timeouts inside the client deadline

A helpful rule of thumb is that the database statement timeout should be shorter than the application deadline by enough margin to allow:

1. The database to detect the timeout and cancel the statement.
2. The driver to receive the error.
3. The application to roll back the transaction.
4. The connection to be returned to the pool or evicted.
5. The application to send a response before the upstream deadline expires.

For example, if the request deadline is 10 seconds, the statement timeout might be 7 seconds and the client command timeout 8 seconds, depending on driver and overhead. This is illustrative only; validate with real tests.

If the client timeout is shorter than the server timeout, the application may return an error while the database keeps running.

### 11.3. Propagate remaining deadline

Instead of each service restarting a full timeout, propagate the deadline or remaining time:

~~~text
Request deadline: 12 seconds from t0

Service A receives at t0:
    12 seconds remaining

Service B receives at t0 + 4 seconds:
    8 seconds remaining

Database call starts at t0 + 7 seconds:
    5 seconds remaining
~~~

Each layer subtracts elapsed time and leaves budget for rollback/response. In distributed tracing, recording the deadline or remaining budget helps explain why a downstream call was cancelled.

### 11.4. Do not use overly short timeouts to mask bottlenecks

Lowering timeouts can make requests fail faster, yet does not increase system throughput. If the pool is exhausted, the database is overloaded, or indexes are poor, short timeouts merely convert long waits into early errors and can amplify retries.

Find the root cause: throughput, connection pool sizing, execution plans, lock contention, query shape, and retry counts.

## 12. Handling Connections After a Timeout

### 12.1. The connection may still have an open transaction

After a query timeout, determine:

- Was the statement actually cancelled?
- Is the transaction in an aborted state?
- Are earlier changes prior to the statement still inside the transaction?
- Is the connection still protocol-synchronized and safe to reuse?
- Has the driver marked the connection invalid?

Never return a connection to the pool while a transaction remains open or protocol state has not been recovered.

### 12.2. Roll back before returning to the pool

With an active connection and known transaction state, rollback ends uncommitted changes:

~~~java
try {
    connection.rollback();
} catch (SQLException ex) {
    // Cannot confirm rollback over this connection.
    // Mark connection invalid/let pool evict it per pool API.
}
~~~

If rollback fails due to a lost connection, evict the connection rather than reusing it as a clean connection. When the server detects a lost session, uncommitted transactions are usually rolled back, yet the application must still handle indeterminate `COMMIT` outcomes if `COMMIT` had already been sent.

### 12.3. Do not automatically return broken connections to the pool

Pools may provide ways to mark a connection broken/evict/abort depending on the library. Do not catch an exception and simply close the wrapper if closing the wrapper returns the underlying physical connection to the pool in a dirty state.

Use the pool/framework's connection management API and verify how it handles fatal `SQLSTATE`s, socket exceptions, cancellations, and rollback failures.

### 12.4. Check for connection leaks and transaction leaks

A request timeout may end the request thread while a connection remains held by a background task or unclosed resource. Monitor:

- Active/idle connections.
- Connection acquisition latency.
- Connection usage duration.
- Leak detection.
- Transaction age.
- Sessions idle in transaction.
- Queries still running after the request ended.

If active connection counts rise while active request counts drop, work or transactions are likely not being released properly.

## 13. Retrying on Timeout: When Is It Safe?

### 13.1. Timeout before the request reaches the database

If the application times out before borrowing a connection or before sending SQL, you can be confident database work has not started in that request. Retrying may be safer, though you still must ensure another worker has not already executed the same business operation.

### 13.2. Timeout while a statement is running, before COMMIT

If the application knows the transaction never sent `COMMIT` and rollback succeeded, the entire transaction can be re-run. Avoid retrying only the final SQL statement if earlier decisions relied on an old snapshot.

### 13.3. Timeout during COMMIT

This is the case where success or failure cannot be inferred solely from the client-side exception.

The workflow should be:

1. Use a stable idempotency key or business operation ID.
2. Reconnect to the database.
3. Look up the outcome record by that key.
4. If already completed, return the saved result.
5. If absent, determine processing state and re-run only according to a safe protocol.
6. If state is still ambiguous because another worker is processing, wait/reconcile rather than starting a fresh operation immediately.

### 13.4. Timeout after COMMIT but before response

This is a common API scenario. Data has committed, yet the client retries because it never received the response.

The idempotency record should be committed together with the business change:

~~~sql
BEGIN;

INSERT INTO idempotency_record (
    tenant_id,
    operation,
    idempotency_key,
    request_hash,
    status
)
VALUES (
    :tenant_id,
    'CREATE_ORDER',
    :key,
    :request_hash,
    'PROCESSING'
);

INSERT INTO orders (...);

UPDATE idempotency_record
SET status = 'COMPLETED',
    response_body = :response
WHERE tenant_id = :tenant_id
  AND operation = 'CREATE_ORDER'
  AND idempotency_key = :key;

COMMIT;
~~~

This example illustrates a case where the business operation completes within a single database transaction. If external services or long-running processing are involved, a separate outbox/workflow and lease/recovery mechanism are needed.

### 13.5. Retry with backoff and limits

Never retry indefinitely. Use:

- Maximum attempt count.
- Increasing backoff.
- Jitter to prevent many requests retrying simultaneously.
- Classification of retryable vs. non-retryable errors.
- Stable idempotency keys.
- Logging of each attempt and outcome.

Timeouts due to lock contention can recur if all requests retry immediately. A retry storm can further overload the pool and database.

## 14. Idempotency and Indeterminate Commit Outcomes

### 14.1. Why is an idempotency key necessary?

Suppose an order-creation API receives:

~~~http
POST /orders
Idempotency-Key: order-request-abc123
~~~

The server creates the order and commits, yet the response is lost. The client resends the same key.

If the server persisted the key and outcome in the same transaction as the order, the retry can recognize the request already completed and return the existing order ID.

If the client generates a new key on retry, the server may treat it as a fresh intent and create a second order.

### 14.2. Verify the payload

Same key with a different payload must be handled explicitly:

- First attempt: `amount = 100`.
- Next attempt: `amount = 500`.

The server must not silently return the old result or execute the new content under the same key. Store a normalized request hash and return a conflict if the payload differs.

### 14.3. Recording state and response

An idempotency record can store:

- Scope (tenant/client/operation).
- Key.
- Request hash.
- Status `PROCESSING`/`COMPLETED`/`FAILED`.
- Resource ID.
- Response status/body.
- Creation and completion timestamps.
- Lease/owner if processed asynchronously.

With short transactions, the record and result can commit atomically. For long tasks, crash handling and takeover are needed so two workers do not execute simultaneously.

### 14.4. Do not use "check first, then insert" for deduplication

The following pattern still has a race condition:

~~~sql
SELECT id
FROM idempotency_record
WHERE idempotency_key = :key;

-- If not present yet, INSERT
~~~

Two requests can both see no record. Use a `UNIQUE` constraint scoped to the exact key so the database arbitrates. After a conflict, read the existing record's state.

## 15. Cancelling HTTP Requests and Asynchronous Tasks

### 15.1. Client disconnect

When a browser or mobile app closes a connection, the server may detect the client disconnect, yet not every framework automatically cancels running tasks.

A handler may continue:

- Waiting on the database.
- Calling external services.
- Writing data.
- Publishing messages.

If work must stop when the caller leaves, the application must implement explicit cancellation. If work was accepted as a durable job, client disconnect should not cancel the job; the client can query status via the job ID.

### 15.2. Request-response and durable jobs are two different models

With synchronous requests, the deadline usually limits how long the caller waits for a result.

With asynchronous jobs:

~~~text
POST /reports
   |
   v
Server creates job and returns 202 + job_id
   |
   v
Worker processes independently
   |
   v
Client GET /jobs/{job_id}
~~~

The client may time out while polling, yet the job continues. This is desired behavior once the API has accepted the job.

Document this clearly: polling timeouts do not cancel jobs. To cancel a job, call a dedicated cancellation endpoint, and the worker must support a cancelled state.

### 15.3. Cancellation tokens must be propagated end-to-end

In multi-layered systems, a cancellation token or deadline must flow through:

- Controller/request handler.
- Service.
- Executor/task.
- Repository/DAO.
- Driver/database statement.
- Downstream HTTP client.

If any layer ignores the signal, work underneath may keep running. Never assume thread interruption automatically stops all I/O or rolls back the database.

### 15.4. Cancelling work after commit

If the database has already committed, cancelling the request cannot reverse the commit. If business rules require "cancelling an order" after commit, that is a separate compensating action—such as updating status to `CANCELLED` or issuing a refund—and must have its own consistency rules.

Do not use request cancellation as a substitute for business-level compensation.

## 16. Timeouts and Transaction Locks

### 16.1. Lock wait timeout

An `UPDATE` may wait for a lock held by another transaction. If the DBMS has a lock wait timeout, the statement may fail after an interval.

This is a lock acquisition timeout inside the database. It can fire before the application query timeout.

### 16.2. Statement timeout

A statement timeout may include both lock wait time and execution time, depending on the DBMS. It does not necessarily measure CPU time alone.

For example, PostgreSQL `statement_timeout` counts from when the statement arrives at the server until completion; lock wait time is included. `lock_timeout` limits only lock wait duration.

### 16.3. Transaction idle timeout

A transaction that finished its statements while the application keeps the connection open waiting for a user or external service can keep holding locks/snapshots.

PostgreSQL's `idle_in_transaction_session_timeout` is an example of a timeout terminating sessions idle inside a transaction. Other DBMSs have different mechanisms and configuration names.

### 16.4. Timeouts do not replace lock ordering design

If two transactions acquire locks in opposite orders, lowering the lock timeout only makes one transaction fail sooner. It does not eliminate the cycle.

Combine:

- Consistent resource access order.
- Short transactions.
- Appropriate indexes to narrow scans.
- Bounded retries.
- Layer-appropriate timeouts.
- Deadlock diagnostics.

## 17. Designing Timeout Ordering

A system can layer timeouts such as:

~~~text
Client deadline
    > Gateway upstream timeout
        > Application request budget
            > JDBC command timeout
                > Database statement timeout
                    > Lock wait timeout
~~~

This is an example ordering, not a mandatory rule. Consider your architecture: the gateway may sit outside the application deadline, the client may set a larger deadline than the gateway, and the database statement timeout should be short enough that the application still has time to roll back.

An illustrative configuration for a 15-second request:

| Component | Example Timeout |
|---|---:|
| Database lock wait | 2 s |
| Database statement | 8 s |
| JDBC command | 9 s |
| Application deadline | 11 s |
| Gateway upstream | 13 s |
| Client deadline | 15 s |

The goal is for the lower layer to finish and return an error before the upper layer gives up. Verify the actual semantics of each timeout and leave headroom for connection acquisition, commit, rollback, and response serialization.

### 17.1. Avoid tightly equal timeouts across adjacent layers

If JDBC command timeout and server statement timeout are both 8 seconds, timing races can make the driver time out before the server returns its own error. Server logs might then not reflect the reason the application saw.

Leave a wide enough margin so the server-side timeout fires first, the driver receives the error, and the application handles it. Size the margin according to network latency and cancellation delay.

### 17.2. Timeout for COMMIT

Do not set commit timeouts so low that many transactions finish their write work yet clients frequently lose the response at the commit step. Committing may require flushing logs/WAL/redo, synchronizing replication, or waiting on resources.

If a commit timeout occurs, handle the ambiguous outcome with idempotency/reconciliation. Never treat every commit timeout as a rollback.

## 18. Observability and Diagnostics

### 18.1. Record timestamps across multiple layers

A request should carry a correlation ID end-to-end. Record:

- When the request arrived.
- When connection acquisition started/ended.
- When the statement was sent.
- When the driver reported timeout/cancel.
- When rollback started/ended.
- When `COMMIT` started/ended.
- When server logs recorded query cancellation or session termination.
- When the gateway/client timed out.

Logging only "request timed out after 10s" cannot tell you whether time was lost in the pool, network, lock wait, query execution, or commit.

### 18.2. Classify timeouts

Maintain separate metrics for:

- Pool acquisition timeouts.
- Application deadline exceeded.
- HTTP upstream timeouts.
- JDBC query timeouts.
- Socket read/write timeouts.
- Database statement timeouts.
- Lock wait timeouts.
- Transaction idle timeouts.
- Commit outcome unknown.
- Cancellation failures.
- Rollback failures.

A single aggregate "timeout" metric is insufficient for root-cause investigation.

### 18.3. Track queries still running after the request ended

Correlate application logs with DB activity:

- PostgreSQL: `pg_stat_activity`, `wait_event`, `xact_start`, `query_start`, `pg_blocking_pids`.
- MySQL: Performance Schema, `data_locks`, `data_lock_waits`, process list, and InnoDB status.
- SQL Server: `sys.dm_exec_requests`, `sys.dm_tran_locks`, Extended Events, and Attention events.
- Oracle: `V$SESSION`, `V$SQL`, wait events, and trace.

If the database keeps running queries after the application times out, inspect cancellation propagation and connection lifecycles.

### 18.4. Measure transaction age and connection hold time

Useful indicators:

| Indicator | Signal Requiring Investigation |
|---|---|
| Active connections | Continuously rising after request timeouts |
| Connection acquisition latency | Pool exhausted or connections held too long |
| Transaction age | Unusually long open transactions |
| Idle-in-transaction sessions | Application failing to end transactions |
| Query duration after client timeout | Cancellation not reaching server or delayed |
| Rollback duration/failures | Connection/server not recovering properly |
| Commit unknown count | Connection drops during commit phase |
| Retry count | Retry storms or contention |
| Lock wait/deadlock rate | Rising resource contention |

### 18.5. Do not mislog "timeout" as "transaction rolled back"

Logs should state what is actually known:

- `request_deadline_exceeded`
- `statement_cancel_requested`
- `statement_timeout_from_db`
- `rollback_confirmed`
- `connection_invalidated`
- `commit_outcome_unknown`
- `idempotency_replay`

Log `rollback_confirmed` only when the application actually received rollback confirmation or has reliable evidence per the system's mechanism.

## 19. Practical Failure Scenarios Analyzed

### Scenario A: Pool timeout before obtaining a connection

The application reports a connection acquisition timeout after 2 seconds.

- No SQL was sent.
- The database has no corresponding statement from this request.
- Check active connection counts, leaks, slow queries, and pool sizing.
- Immediate retries can worsen the pool queue.

This is not a transaction timeout.

### Scenario B: Statement timeout inside a PostgreSQL transaction

The application ran an `UPDATE`, then a long `SELECT` hit `statement_timeout`.

- PostgreSQL cancels the statement.
- The transaction enters an `aborted` state.
- Prior uncommitted changes in the transaction cannot be committed.
- The application must `ROLLBACK` the transaction.
- Return the connection to the pool only after the transaction ends, or evict the connection if unrecoverable.

### Scenario C: JDBC socket timeout while the database keeps running

The driver receives no response within the socket read limit.

- The client sees an I/O error.
- The server may still be executing the query.
- The connection may be broken or the driver may no longer know protocol state.
- Evict the connection if state cannot be verified.
- Correlate DB activity and use idempotency if the operation may have committed.

### Scenario D: Timeout right at COMMIT

The application executed an `INSERT` and sent `COMMIT`, then the socket closed before the response.

- The server may have committed.
- The server may not have committed and rolled back after session loss.
- The client cannot tell from the socket exception.
- Reconnect and look up by idempotency/business key.
- Do not recreate the operation with a new key.

### Scenario E: Gateway 504 while the worker continues

An API initiates a report and waits synchronously for a worker. The gateway times out after 30 seconds.

- The gateway returns 504.
- The worker keeps running and may write results.
- A client retry can trigger a second report.
- Model long work as a job with an ID, idempotency key, and status query endpoint.
- Polling timeouts do not cancel an accepted job.

### Scenario F: Lock wait timeout in InnoDB

A transaction waits on a row lock past `innodb_lock_wait_timeout`.

- InnoDB returns a lock wait timeout error.
- Under the common default, the statement is rolled back; the transaction may remain open.
- If `innodb_rollback_on_timeout` is enabled, transaction rollback behavior differs.
- The application must handle this per configuration and roll back if it cannot safely proceed.
- Distinguish this from deadlock, which InnoDB detects separately and resolves by picking a victim.

## 20. Common Implementation Mistakes

**Assuming HTTP 504 means the database rolled back.**

The gateway only knows the upstream failed to respond in time. Inspect backend cancellation and transaction state.

**Using `Future.get(timeout)` and assuming the task stopped.**

Timeout only ends waiting. To cancel, request cancellation and ensure the task/driver reacts.

**Configuring only the connection pool timeout.**

Pool timeout limits waiting to borrow a connection, not how long a running SQL statement executes.

**Configuring only JDBC query timeout and ignoring server-side timeouts.**

The driver may fail to send cancel or the connection may drop. Server-side timeouts bound work on the database.

**Catching a timeout and immediately returning the connection to the pool.**

The connection may still have an open transaction or dirty protocol state. Roll back or evict based on actual state.

**Treating `Statement.cancel()` as rollback confirmation.**

Cancel targets the statement. The transaction may still be open or aborted; end the transaction separately.

**Retrying immediately on a `COMMIT` timeout.**

The transaction may have committed. Retrying with a new request can create duplicate orders or payments. Use an idempotency key and reconcile.

**Retrying all timeouts infinitely.**

Retry storms amplify load and contention. Use limits, backoff, jitter, and error classification.

**Sending emails or calling external services before `COMMIT`.**

If the transaction rolls back or retries, side effects can be duplicated or orphaned. Use an outbox/idempotency and dispatch only after commit.

**Setting identical timeouts at every layer.**

Layers can time out simultaneously, leaving the application no time to roll back. Allocate deadlines by budget and reserve time for cleanup.

**Assuming all DBMSs roll back identically when a statement is cancelled.**

PostgreSQL, InnoDB, SQL Server, and Oracle have different semantics. Check documentation for your version and inspect actual transaction state.

## 21. Process for Designing and Handling Timeouts

When building or investigating a database workflow with timeouts, follow these steps:

1. **List all timeout layers.** Client, gateway, application, pool, driver, socket, and database.
2. **Define the overall deadline.** Compute remaining time rather than resetting timeouts at every layer.
3. **Configure server-side timeouts.** Bound statement/lock wait appropriately so the database can stop work before the request deadline.
4. **Configure driver timeouts.** Use query/command timeouts and cancellation APIs per driver.
5. **Define transaction boundaries.** Know exactly which statements belong to the transaction and where `COMMIT` sits.
6. **Design cleanup.** Roll back transactions when possible; evict connections when state is no longer trustworthy.
7. **Handle ambiguous commits.** Use idempotency keys or business operation IDs to reconcile.
8. **Classify errors.** Distinguish pool timeout, query timeout, lock timeout, socket failure, deadlock, serialization failure, and commit unknown.
9. **Test cancellation.** Simulate timeouts while a query runs, while waiting on a lock, before `COMMIT`, during `COMMIT`, and after `COMMIT`.
10. **Monitor across layers.** Use correlation IDs, DB activity, and transaction/connection metrics to verify the server actually stopped.

## 22. Post-Timeout Decision Matrix

| Observed Situation | What Can Be Concluded | Appropriate Action |
|---|---|---|
| Pool fails to grant a connection | Request has not run SQL over that connection | Investigate pool; controlled retry |
| App deadline expires while DB query still runs | Caller stopped waiting; server has not stopped | Send cancel if possible, enforce server timeout, monitor query |
| DB reports statement timeout | Server cancelled statement per timeout | Handle transaction state; roll back if needed |
| Lock wait timeout | Lock request exceeded time limit | Analyze blocker; handle transaction per DBMS |
| Deadlock victim | DBMS aborted chosen transaction | Retry entire transaction if safe |
| Cancel succeeded yet transaction remains open | Statement stopped, transaction not ended | `ROLLBACK`, or continue only if business logic permits |
| Rollback confirmed | Uncommitted changes were undone | Can re-run entire transaction if safe |
| Socket lost during `COMMIT` | Client does not know commit outcome | Look up by idempotency/business key |
| Timeout after commit succeeded | Data confirmed, response lost | Replay result; do not create a new request |
| Async job hit client timeout | Client stopped waiting for job status | Query by job ID; cancel only via dedicated cancellation mechanism |

## 23. Questions to Answer Before Concluding a Transaction Has Ended

- At which layer did the timeout occur?
- Was the SQL statement actually sent to the database?
- Did the driver only stop waiting, or did it send a cancellation?
- Did the database log statement cancellation/timeout?
- Had the transaction already sent `COMMIT`?
- If `COMMIT` was sent, was a success confirmation received?
- Is the connection still usable and is transaction state known?
- Is a `ROLLBACK` needed or must the connection be evicted?
- Does a retried request reuse the same idempotency key?
- Can the committed business outcome be looked up by business key?
- Is the work a synchronous request or an accepted background job?
- Is the server-side timeout lower than the application deadline with enough headroom for cleanup?
- Are there metrics proving the query stopped and the connection was released?

An application timeout describes the wait limit of one component; it is not proof that the database stopped a statement or rolled back a transaction. For proper control, a system must propagate cancellation down to the execution layer, enforce server-side timeouts, end transactions explicitly, manage connections after errors, and handle unconfirmed `COMMIT` responses separately. In particular, when the `COMMIT` outcome is indeterminate at the client, idempotency and business-state reconciliation are the only safe way to decide whether to re-execute.
