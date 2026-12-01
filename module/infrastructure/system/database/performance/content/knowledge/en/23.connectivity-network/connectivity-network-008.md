# Coordinating Timeouts, Query Cancellation, Retries, and Concurrency Limits

## Lesson objectives

A database query can be slow because it must wait to acquire a connection, wait on locks, read data, write WAL, or execute a resource-intensive plan. If the application sets only a single large timeout on the HTTP client, requests may expire while queries keep running on the database. If the application automatically retries every error, load can surge right when the database is already overloaded. If the connection pool permits too many concurrent requests, queues and active sessions can exceed the system's serving capacity.

In the **Connectivity and Network** chapter of the **DATABASE_PERFORMANCE** module, this lesson covers coordinating deadlines, timeouts, query cancellation, retries, and concurrency limits to control load from the application to the database. The **DATABASE_PERFORMANCE** module trains database performance optimization methods grounded in load measurement, execution plans, statistics, and data access mechanisms; its content teaches index design, SQL improvement, transaction contention identification, I/O bottlenecks, memory, and verifying results after tuning. Accordingly, connectivity policies must be evaluated alongside SQL execution time, lock waits, throughput, latency, and error recovery.

After this lesson, you will be able to:

- Distinguish a request deadline from connection wait timeout, statement timeout, lock timeout, and network timeout.
- Design a coherent timeout hierarchy across client, connection pool, and database.
- Understand statement cancellation, transaction state after cancellation, and returning connections safely to the pool.
- Classify errors that can be retried versus errors that should not be retried automatically.
- Design bounded retries with backoff, jitter, and idempotency.
- Limit concurrency using connection pools, semaphores, bounded queues, and backpressure.
- Monitor pool saturation, lock waits, query cancellation, retry storms, and p95/p99 latency.
- Validate policies under normal load, traffic spikes, and failure scenarios.

## 1. A request has multiple waiting periods

A request from the application to the database typically traverses several stages. Each stage can consume time and needs an appropriate bound.

```text
Client sends request
      |
      v
Wait in application queue / admission control
      |
      v
Wait to acquire connection from pool
      |
      v
Send statement to database
      |
      +--> Lock wait
      |
      +--> Reads/writes and SQL plan execution
      |
      +--> Wait on WAL, I/O, or other resources
      |
      v
Receive results and return connection to pool
      |
      v
Serialize response and send back to client
```

Measuring only total request duration makes it hard to tell which stage caused the slowdown. Measure pool wait time, database time, lock wait time, network time, and application processing time separately.

### 1.1. Timeout types

| Timeout | What does it bound? | Where is it typically enforced? |
|---|---|---|
| Request deadline | Total time a request is allowed to live | API gateway, framework, or application |
| Queue/admission timeout | Time waiting to be admitted for processing | Application queue or semaphore |
| Pool acquisition timeout | Time waiting for an idle connection | Connection pool |
| Connect timeout | Time to establish TCP/TLS/database connection | Driver or network client |
| Query/statement timeout | Time a statement is allowed to run | Driver and/or database |
| Lock timeout | Time waiting to acquire a lock | Database |
| Socket/read timeout | Time waiting for network data or reply | Driver/network client |
| Idle-in-transaction timeout | Time a session sits idle while holding an open transaction | Database |

These timeouts do not substitute for one another. For instance, `connect_timeout` does not bound query duration; `lock_timeout` bounds only lock waits, not the entire statement; pool acquisition timeout can trigger before the database receives any SQL.

### 1.2. Deadlines differ from per-hop timeouts

A **deadline** is the absolute timestamp by which a request must finish. Each layer uses the remaining time before that deadline to decide whether to keep processing.

Suppose an API has a 2.5-second deadline. If the application has already spent 400 ms authenticating and waiting on the pool, the database no longer has the full 2.5 seconds; it has only the remaining budget minus the time required to cancel, roll back, and return a response.

If every layer independently sets a 2-second timeout without propagating the deadline, a request can take many more seconds than intended due to sequential waits or retries. Therefore, propagate the deadline or remaining time budget across internal calls rather than resetting a fresh full timeout at every layer.

## 2. Building a coherent timeout hierarchy

Limits should form a hierarchy. Inner layers must stop early enough for outer layers to receive the error, clean up transactions, and return a response before the overall deadline expires.

A common ordering:

```text
Request deadline
  > pool wait + query time + cleanup/response time

Client query timeout
  > server statement_timeout by a small margin to receive error and clean up

Server statement_timeout
  > lock_timeout
```

This is a design relationship, not a rigid formula for every system. Actual timeouts must reflect SLAs, latency distributions, and query types.

### 2.1. Time budget example

Suppose an endpoint has a 2,500 ms deadline:

| Stage | Illustrative budget |
|---|---|
| Pool wait | Up to 200 ms |
| Database statement | Up to 1,700 ms |
| Cancel/rollback and return connection | 200 ms |
| Process results and send response | 300 ms |
| Reserve margin | 100 ms |
| Total | 2,500 ms |

In this example, server `statement_timeout` can sit below the client query timeout by enough margin for the driver to receive the error, roll back, and respond. `lock_timeout` could be 250 ms if business rules cannot tolerate long lock waits. These numbers are illustrative only; reporting queries may need longer budgets than interactive APIs.

### 2.2. Timeouts must account for remaining time

Suppose a request has already consumed 1.2 seconds before calling the database, and the total deadline is 2.5 seconds. The application should not grant the database another 2-second timeout. Remaining time is only 1.3 seconds, out of which cleanup and response transmission must still fit.

Pseudocode:

```text
remaining = request.deadline - now()

if remaining <= cleanup_margin:
    return deadline_exceeded

pool_timeout = min(configured_pool_timeout,
                   remaining - query_and_cleanup_budget)

connection = pool.acquire(timeout = pool_timeout)

remaining = request.deadline - now()
query_timeout = min(configured_query_timeout,
                    remaining - cleanup_margin)

if query_timeout <= 0:
    release connection
    return deadline_exceeded

execute query with query_timeout
```

Compute remaining time right before each stage. Do not calculate one timeout at the start of the request and reuse it after the request has already waited a long time.

### 2.3. Lock timeout shorter than statement timeout

A query can wait on locks for a long time before processing data. If lock wait exceeds what business rules tolerate, fail fast to avoid tying up connections in a lock queue.

In PostgreSQL:

```sql
BEGIN;
SET LOCAL lock_timeout = '250ms';
SET LOCAL statement_timeout = '1700ms';

SELECT order_id, status
FROM orders
WHERE order_id = 1001
FOR UPDATE;

COMMIT;
```

`lock_timeout` bounds each lock acquisition attempt. `statement_timeout` bounds statement duration. If `statement_timeout` is shorter than `lock_timeout`, the statement timeout expires first and the lock timeout adds little value. In PostgreSQL, set `lock_timeout` lower than `statement_timeout` when the goal is to bound lock wait specifically.

`SET LOCAL` applies only within the current transaction. This is helpful with connection pools because settings revert when the transaction ends. When using autocommit, note that a standalone `SET LOCAL` does not carry over to the next statement; keep it inside the same transaction as the statement being bounded.

## 3. Database-side and client-side timeouts

### 3.1. PostgreSQL statement_timeout

`statement_timeout` cancels statements exceeding the configured duration. It can be set per session, role, database, or transaction depending on administrative needs.

Per-transaction configuration example:

```sql
BEGIN;
SET LOCAL statement_timeout = '2s';

SELECT count(*)
FROM orders
WHERE created_at >= now() - interval '30 days';

COMMIT;
```

For APIs with tight SLAs, apply dedicated timeouts to interactive query groups. Long batch or reporting queries should have separate policies instead of setting an overly short global timeout that breaks legitimate work.

### 3.2. idle_in_transaction_session_timeout

A session can open a transaction and run no SQL while still holding the transaction and snapshot. This can hold locks, obstruct vacuum, and increase bloat.

PostgreSQL provides `idle_in_transaction_session_timeout` to terminate sessions sitting idle inside a transaction past an allowed threshold. It protects the system from abandoned transactions, though upon expiration the connection closes and the application must handle the error. This is not a timeout for an actively running SQL statement.

### 3.3. Client query timeout

Drivers can provide statement or socket timeouts. For example, JDBC offers `Statement.setQueryTimeout(...)` in seconds; some drivers also provide connection-level socket or network timeouts.

A client timeout can trigger sending a cancel request to the server, though exact behavior depends on driver and protocol. A socket/read timeout only indicates the client did not receive data in time; it does not always guarantee the server-side statement has stopped.

Therefore, critical queries should have both server-side and client-side bounds:

- Server timeout protects the database even if the client disconnects or fails to send a cancel.
- Client deadline protects the request and connection pool from waiting indefinitely.
- The driver must handle protocol state cleanly after a timeout or cancel.
- The application must roll back or evict the connection if transaction state cannot be determined.

### 3.4. Connect timeout and pool acquisition timeout

`connect_timeout` limits time to open a new connection. Pool acquisition timeout limits time waiting for an existing pool-managed connection to become available.

Two different cases:

- **Cannot connect:** DNS, TCP, TLS, firewalls, database restarts, or connection limits can trigger connect timeouts.
- **Pool exhausted:** existing connections are all busy or held long; requests wait for a free connection even though the database may still be running.

If pool acquisition timeouts occur frequently, raising pool size immediately can push more concurrent queries onto the database and overload it. First determine whether connections are held by long queries, long-open transactions, lock waits, or application leaks.

## 4. Cancelling queries properly

Query cancellation requests stopping an executing statement. Distinguish cancelling a statement from closing a session and from the client simply giving up on waiting.

### 4.1. Statement cancel vs. session terminate

In PostgreSQL:

- `pg_cancel_backend(pid)` requests cancelling the backend's current statement, given appropriate privileges.
- `pg_terminate_backend(pid)` terminates the backend session; any open transactions on that session roll back as the session exits.

Example:

```sql
-- Request cancelling the currently running statement
SELECT pg_cancel_backend(12345);

-- Use only when terminating the session is necessary after impact assessment
SELECT pg_terminate_backend(12345);
```

Cancelling a statement usually has lower impact than terminating the session. Do not automatically terminate every backend exceeding a query-age threshold; inspect ownership, transaction state, held locks, and rollback impact first.

### 4.2. Cancellation can arrive late

Client and server communicate over a network. When the client hits its deadline, the cancel request must still be sent and processed. Races can occur:

- The statement completes right before the cancel arrives.
- The cancel reaches the server, yet the backend has not checked for interrupts at that exact point.
- The network connection is already broken, so the cancel never reaches the server.
- The client has timed out, yet the backend continues running until it receives the cancel or hits server timeout.

Therefore, cancellation is a cooperative mechanism, not an instantaneous guarantee that resources are freed the moment the client times out. Server-side `statement_timeout` provides an essential backup layer.

### 4.3. Cancelling when the client disconnects

When a user closes a page or a gateway aborts a request, the application should propagate cancellation to the database task if framework and driver support it. Ignoring the signal lets queries keep burning CPU, I/O, and connections even when nobody is reading the result.

The handling flow should:

1. Receive the request-cancelled or deadline-expired signal.
2. Ask the driver to cancel the running statement.
3. Wait within a bounded cleanup window for the driver to handle the reply.
4. Roll back the transaction if inside an error-state or unfinished transaction.
5. Return the connection to the pool only when protocol and transaction states are safe.
6. If clean state cannot be confirmed, evict the connection from the pool via the pool/driver mechanism.

Never return a connection with an aborted transaction or unsynchronized protocol state back to the pool for another request to use.

### 4.4. Transaction state after cancel in PostgreSQL

If a statement is cancelled inside an explicit transaction, the transaction typically enters an aborted/error state. Subsequent statements fail until the application executes `ROLLBACK` or rolls back to an appropriate savepoint.

Example:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 101;

-- A subsequent statement hits statement_timeout or is cancelled.

ROLLBACK;
```

If the application skips rollback and returns the connection to the pool, the next request may receive a connection in an aborted transaction state. Use your framework's transaction manager and verify the pool's reset/rollback behavior.

## 5. Classifying errors before retrying

Retrying makes sense only when an error is likely transient, the operation can be safely re-executed, and the request still has sufficient deadline remaining. Retrying every error masks business bugs, multiplies load, or triggers side effects multiple times.

### 5.1. Errors that can often be retried conditionally

| Error category | PostgreSQL example | Handling guidance |
|---|---|---|
| Serialization failure | SQLSTATE `40001` | Retry the entire transaction with a fresh snapshot, bounded attempts |
| Deadlock victim | SQLSTATE `40P01` | Roll back and retry the entire transaction with backoff; also fix lock ordering |
| Intentional lock rejection | SQLSTATE `55P03` such as `NOWAIT` or lock timeout | Retry only if business logic permits waiting and deadline allows; avoid tight loops |
| Transient connection failure | SQLSTATE class `08` or equivalent driver error | Can open a new connection and retry idempotent operations; check commit status if ambiguous |
| Temporary failover/restart | Connection drop or server shutdown | Wait for endpoint stabilization, apply retry budget and idempotency |

SQLSTATE examples help classify errors in PostgreSQL; drivers or proxies may wrap errors into different exceptions. Classify by SQLSTATE and root cause, not message strings alone.

### 5.2. Errors that should not be blindly retried automatically

- Syntax errors or non-existent table/column names.
- `CHECK`, `FOREIGN KEY`, or business rule violations.
- Unique constraint violations (`23505`) when representing genuine data conflicts.
- Invalid data types or malformed input data.
- Queries cancelled by `statement_timeout` due to an expensive plan or heavy data volume; repeating the same query usually hits the same problem.
- Requests whose overall deadline has already expired.
- Permanent permission or configuration errors.

Some unique violations can come from a race when creating a resource with an idempotency key; in that case, read back the result by business key to determine whether the earlier request already completed. Do not turn every `23505` into a retry.

### 5.3. Timeouts do not equal transient errors

Timeouts can stem from:

- Temporary lock contention.
- Missing indexes or poor execution plans.
- Sustained database overload.
- Undersized pools or leaked connections.
- Slow or full storage.
- Network partitions.

If the cause is a query inherently exceeding its SLA, retrying merely repeats expensive work. If the cause is an exhausted pool, retrying lengthens the queue. Before retrying, classify timeouts by stage: pool wait, connect, lock, statement, or network.

## 6. Bounded retries and backoff

### 6.1. Exponential backoff

Immediate retries cause many failed requests to hammer the database simultaneously. Exponential backoff increases the wait between attempts:

\[
delay_n = min(maxDelay, baseDelay \times 2^n)
\]

For example, with `baseDelay = 50 ms`, the base wait can grow across 50, 100, 200, and 400 ms on subsequent attempts until hitting the cap. This is a basic illustration; production systems should add jitter.

### 6.2. Jitter to prevent synchronized retries

If thousands of requests all retry after exactly 200 ms, they create a new traffic wave. Jitter adds randomness to spread retry timestamps apart.

A common full-jitter formula:

```text
cap = min(max_delay, base_delay * 2^attempt)
delay = random(0, cap)
```

Equal jitter or decorrelated jitter can also be used depending on the library. The key requirements are a maximum cap, an overall deadline, and stopping retries once the request runs out of time.

### 6.3. Attempt limits and retry budgets

A retry policy should specify:

- Maximum attempts (be consistent on whether this counts the initial try or retries only).
- Maximum total time allotted for retries.
- Specific error codes eligible for retry.
- Backoff and jitter.
- Abort condition when the deadline expires.
- Retry-to-total-request ratio cap (retry budget) to prevent retry storms.

For example, a request might allow at most two retries and only when enough deadline remains. Never stack three retries at the gateway, three at the service, and three at the repository, as one request could multiply into dozens of database calls.

### 6.4. Retrying the entire transaction when required

For serialization failures or deadlocks, re-running only the last statement is usually insufficient because earlier decisions relied on a snapshot or state that has since changed. Roll back and replay the entire transaction logic from the start.

```text
for attempt in 0..max_attempts:
    begin transaction
    try:
        read required data
        validate business rules
        write changes
        commit
        return success
    catch retryable_transaction_error:
        rollback
        if attempts_exhausted or deadline_expired:
            return failure
        wait(backoff_with_jitter)
```

Never keep the transaction open during backoff. Roll back first, return the clean connection to the pool, wait outside the transaction, and only then start the next attempt.

### 6.5. Avoid nested retries

If driver, repository, service, and gateway each maintain their own retries, total executions can grow exponentially. Designate one layer to own the retry policy for a business operation, or cleanly separate connection retries from transaction retries without overlap.

Every layer must honor remaining deadlines and the request's retry budget. Emit an `attempt` metric to observe actual execution counts.

## 7. Idempotency and ambiguous commit outcomes

A dangerous scenario occurs when the client sends a transaction, the database commits successfully, yet the reply is lost on the network. The client sees only a timeout and does not know whether the transaction committed. Resending an order creation or debit operation can execute the business action twice.

This is an **ambiguous outcome** from the client's perspective. Safe retries require a mechanism to recognize already-processed operations.

### 7.1. Idempotency keys

The client supplies a unique key per business operation, such as `request_id`. The database stores this key alongside the result inside the same transaction. If the same request is resent, the application reads the stored result rather than running the business logic again.

Example structure:

```sql
CREATE TABLE idempotency_records (
    idempotency_key text PRIMARY KEY,
    operation_type text NOT NULL,
    request_hash text NOT NULL,
    response_payload jsonb,
    completed_at timestamptz
);
```

General flow:

1. Receive the idempotency key and a hash of the business payload.
2. Inside the transaction, insert a record for the key protected by a unique constraint.
3. If the key is new, perform the business changes and store the result.
4. Commit the business changes and idempotency record in the same transaction.
5. If the key already exists, verify the request hash matches and return the stored result.
6. If the same key arrives with a different payload, reject it because the client is misusing the key.

Exact SQL depends on how concurrent requests with the same key are handled. The unique constraint serves as the coordination point; the losing transaction reads back the committed record or follows a controlled retry flow.

### 7.2. Idempotency does not make every SQL statement safe automatically

`UPDATE counter SET value = value + 1` is not idempotent: running it twice increments twice. `SET status = 'PAID'` may be idempotent on final state, yet associated triggers, audit events, or notifications might still fire twice.

Identify all business side effects, including emails, external payments, message publishing, and auditing. A transactional outbox can record events in the same database transaction; consumers still need idempotency to handle duplicate deliveries.

### 7.3. Distinguishing pre-commit vs. post-commit retries

- If failure happens before the transaction starts or before the statement is sent, the operation can usually be retried after verifying preconditions.
- If the server returns an explicit transaction error and rolls back, retry according to error classification.
- If connectivity drops during commit or after sending commit without receiving a reply, the outcome may be ambiguous. Look up status by idempotency key or business transaction ID before deciding to resend.

Never infer that "client timeout means the database did not commit."

## 8. Concurrency limits

Timeouts and retries control how long a request occupies resources. Concurrency limits control how many requests may run simultaneously. Both mechanisms must work together: timeouts without concurrency limits still let too many requests wait at once; concurrency limits without deadlines can create unbounded queues.

### 8.1. Connection pools

A connection pool reuses database connections to avoid per-request connection setup cost. A pool typically configures:

- Maximum pool size: max connections managed by the pool.
- Minimum/idle connections: pre-warmed connections kept ready.
- Acquisition timeout: time waiting for an available connection.
- Idle timeout and max lifetime: idle retention duration or maximum connection age.
- Validation/health checks: verifying connection usability per driver policy.

Pool size must not be chosen solely from application request volume. Total connections across all replicas, workers, batch jobs, migrations, and admin tools must fit within database capacity.

### 8.2. Calculating total connections across the whole system

Suppose there are 8 application instances, each with a max pool of 20 connections:

\[
8 \times 20 = 160\text{ connections}
\]

This excludes workers, schedulers, dashboards, migrations, and admin sessions. If the database only budgets 180 connections for applications, that configuration leaves almost no reserve for anything else.

Build a budget:

```text
Database connection budget
  = application pools
  + background workers
  + batch/reporting clients
  + monitoring/admin reserve
  + replication/maintenance connections (if applicable)
```

In PostgreSQL, `max_connections` is a backend connection cap, not a target for all application pools to add up to. Each backend consumes memory and resources; raising `max_connections` can increase RAM and scheduling pressure.

### 8.3. Oversized and undersized pools

| Configuration | Possible consequences |
|---|---|
| Pool too large | Too many concurrent queries; CPU/I/O/lock contention; higher memory and context switching |
| Pool too small | Requests wait on the pool even when the DB has spare capacity; throughput capped by application |
| Unbounded pool queue | Requests pile up, wait times grow, deadlines expire before SQL executes |
| No acquisition timeout | Requests hold application resources while waiting too long for connections |
| Connections not returned properly | Pool drains due to leaks or long-open transactions |

An optimal pool yields concurrency matched to database and workload capacity, paired with a bounded queue and explicit timeouts.

### 8.4. Semaphores and per-query-group limits

An application can use semaphores to bound concurrency per query class. For example:

- Interactive APIs: higher concurrency, tight query timeouts.
- Heavy reports: low concurrency to avoid exhausting I/O and memory.
- Batch imports: rate- and size-controlled batches.
- Admin tasks: separate budget that does not consume application slots.

This is the bulkhead pattern: one workload class must not exhaust resources for another. Monitor both queue time and utilization; setting limits too low can create artificial application-layer bottlenecks.

## 9. Backpressure, load shedding, and circuit breakers

### 9.1. Backpressure

Backpressure slows down work intake when downstream layers cannot keep up. Instead of letting requests pile up indefinitely, the system can:

- Bound queue sizes.
- Slow down consumers.
- Shrink batch sizes or worker counts.
- Defer non-urgent work.
- Fail fast on requests exceeding serving capacity.

Queues need limits on both item count and wait duration. A request nearly out of deadline should not remain in a queue only to time out moments later.

### 9.2. Load shedding

When overloaded, load shedding intentionally rejects a portion of requests to protect the rest. APIs can return `429 Too Many Requests` when per-client/tenant limits are exceeded or `503 Service Unavailable` when the service lacks capacity. Include `Retry-After` when the system knows a sensible retry window.

Do not instruct clients to retry immediately after `429` or `503`. Clients must honor retry hints, backoff, and deadlines; servers must also cap client retries to prevent overload loops.

### 9.3. Circuit breakers

A circuit breaker tracks the error or timeout rate of a dependency. When thresholds are exceeded, it temporarily stops sending new requests for a cooldown period, then allows a few probe requests to test whether the dependency has recovered.

Circuit breakers help when a dependency suffers sustained outages. With databases, use caution: an overly sensitive breaker can trip during a brief spike and disrupt valid requests. Distinguish business errors, individual query timeouts, connection failures, and genuine database unavailability.

A circuit breaker does not replace pool limits, timeouts, or retry budgets. When the breaker closes again, prevent all waiting traffic from rushing in at once; concurrency limits and jitter remain necessary.

## 10. Example coordinating timeouts, cancel, and retries in Java

The example below outlines JDBC handling at a conceptual level. Exact transaction, timeout, and cancellation APIs depend on the driver, framework, and pool.

```java
Connection connection = null;
boolean transactionStarted = false;

try {
    long remainingMs = deadline.remainingMillis();
    if (remainingMs <= cleanupMarginMs) {
        throw new DeadlineExceededException();
    }

    connection = dataSource.getConnection(); // pool enforces acquisition timeout
    connection.setAutoCommit(false);
    transactionStarted = true;

    try (Statement setup = connection.createStatement()) {
        setup.execute("SET LOCAL lock_timeout = '250ms'");
        setup.execute("SET LOCAL statement_timeout = '1500ms'");
    }

    try (PreparedStatement statement = connection.prepareStatement(
            "UPDATE inventory " +
            "SET available = available - 1 " +
            "WHERE sku = ? AND available >= 1")) {
        statement.setString(1, sku);
        statement.setQueryTimeout(2); // seconds; align with server timeout

        int updated = statement.executeUpdate();
        if (updated == 0) {
            throw new InsufficientInventoryException();
        }
    }

    connection.commit();
    transactionStarted = false;
} catch (SQLException error) {
    if (connection != null && transactionStarted) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            // Mark connection unsafe so the pool evicts it.
        }
    }
    throw error;
} finally {
    if (connection != null) {
        connection.close(); // return to pool if connection is still valid
    }
}
```

This snippet illustrates the main steps, not a complete implementation for every driver:

- Configure acquisition timeout on the pool and check the deadline before borrowing a connection.
- `Statement.setQueryTimeout` uses seconds in JDBC; avoid setting it lower than server timeout if you want the server to error first with time for cleanup.
- `SET LOCAL` must run in the same transaction as the SQL being bounded.
- If rollback fails or the driver cannot confirm protocol state, mark the connection broken/evicted via the pool's API rather than returning it normally.
- When errors happen during or after `commit()`, you cannot always tell whether the transaction committed. Retryable business operations need an idempotency key and result lookup.
- Do not retry directly inside this `catch` block without classifying SQLSTATE, idempotency, and remaining deadline.

## 11. Observing timeouts, retries, and concurrency

A good policy needs metrics showing whether it is protecting the system or creating extra queues.

### 11.1. Application-layer metrics

- Request count, throughput, and error rate by endpoint/tenant.
- Deadline exceeded and client cancellation counts.
- Admission queue and connection pool wait times.
- Pool active, idle, pending, acquisition timeouts, and connection leaks.
- Query duration p50/p95/p99 by query fingerprint.
- Retry counts by reason, attempt count, and total backoff time.
- Circuit breaker open/close transitions and load-shed request counts.
- Connections evicted from the pool due to errors or dirty protocol state.

### 11.2. PostgreSQL-layer metrics

- `pg_stat_activity`: backend state, query age, `wait_event_type`, `wait_event`, and transaction age.
- `pg_blocking_pids(pid)`: backends blocking another backend.
- `pg_stat_database`: transaction commits/rollbacks, deadlocks, and temp usage per database.
- Logs for statement timeouts, lock timeouts, deadlocks, and connection failures.
- `EXPLAIN (ANALYZE, BUFFERS)` for selected slow queries under investigation.

Never run `EXPLAIN ANALYZE` on every production query because it executes the statement and can add load. Use query fingerprints, sampling, and test environments appropriately.

### 11.3. Avoiding misleading metrics

- Query age is not lock wait duration.
- High retry counts may let requests eventually succeed while hiding an overloaded database.
- High pool active count is not necessarily bad if throughput and latency are stable; rising pool pending alongside rising acquisition latency is the warning sign.
- Summed wait durations across many requests can exceed wall-clock elapsed time.
- Error `57014` in PostgreSQL indicates a cancelled query, yet log context is needed to distinguish statement timeout, user cancel, or another cause.

Never log passwords, tokens, personal data, or sensitive payloads in query logs. Use query fingerprints and correlation IDs to link application traces to the database without leaking sensitive data.

## 12. Policy design and verification workflow

**Step 1 — Define SLAs and deadlines.** Specify total request duration, p95/p99 targets, acceptable error rates, and cleanup time.

**Step 2 — Measure each stage.** Capture queue time, pool acquisition, connect, query, lock wait, network, and response times to see what consumes the budget.

**Step 3 — Layer timeouts.** Configure request deadline, pool acquisition timeout, connect timeout, server statement timeout, lock timeout, and driver timeout so inner layers stop early enough.

**Step 4 — Design cancellation.** Ensure cancelled requests send cancel signals where possible, roll back transactions, and return connections to the pool only in a safe state.

**Step 5 — Classify errors.** Inspect SQLSTATE or exception types to distinguish transient errors, business errors, timeouts from heavy queries, and ambiguous commit outcomes.

**Step 6 — Design retries.** Select retryable errors, cap attempts and total duration, apply exponential backoff with jitter, roll back before retrying, and never hold connections while waiting.

**Step 7 — Protect side effects.** Use idempotency keys, unique constraints, transactional outboxes, or status lookups to handle retries after network drops or ambiguous commits.

**Step 8 — Set concurrency limits.** Sum pool sizes across all instances, reserve capacity for background/admin work, bound queues, and isolate heavy workloads from interactive APIs.

**Step 9 — Add backpressure.** Bound queues, throttle consumers, shed load, or trip circuit breakers under explicit rules; avoid synchronized retries.

**Step 10 — Load and fault test.** Test pool exhaustion, lock contention, slow queries, database restarts, network interruptions, cancel races, deadlocks, ambiguous commits, and retry storms.

**Step 11 — Re-measure and tune.** Compare p50/p95/p99, throughput, pool pending, lock waits, cancellations, retries, CPU, I/O, and error rates. Change one policy at a time under control.

## 13. Common misconceptions

- **"When HTTP times out, the database query stops automatically."** Client timeouts do not always deliver a cancel; the server needs a statement timeout and the application must manage cancellation.
- **"Socket timeout is the same as query timeout."** Socket timeout bounds waiting for network data; query timeout bounds statement execution via driver or server mechanisms.
- **"Lock timeout bounds the whole query."** It bounds only lock waits; `statement_timeout` bounds the statement.
- **"Cancelling a query means closing the connection."** Cancelling normally stops the statement; terminating the session closes the backend and rolls back transactions.
- **"After cancelling a query, the transaction is ready to reuse."** Explicit transactions in PostgreSQL enter an error state until rolled back.
- **"Retrying every timeout improves success rate."** Retrying inherently heavy queries or hitting an overloaded database makes matters worse.
- **"You can retry just the last statement after a serialization failure."** Usually you must roll back and replay the entire transaction with a new snapshot.
- **"Client timeout means the transaction did not commit."** The reply may have been lost after commit; the outcome may be ambiguous.
- **"Retrying three times at every layer is safe."** Nested retries multiply call counts exponentially.
- **"Increasing pool size always raises throughput."** Excessive concurrency can saturate database CPU, I/O, memory, or locks.
- **"Raising `max_connections` fixes pool exhaustion."** You must diagnose pool leaks, long queries, contention, and serving capacity first.
- **"Larger queues absorb more load."** Unbounded queues turn overload into huge latency and cascading timeouts.
- **"Idempotency only needs an application-level check."** You need durable mechanisms like unique keys and storing results inside the transaction to handle concurrent requests.

## 14. Checklist for coordinating timeouts, retries, and concurrency

- [ ] Defined overall request deadlines and per-stage budgets.
- [ ] Kept pool acquisition timeouts and connect timeouts within remaining deadlines.
- [ ] Set server `statement_timeout` sufficiently below client deadlines to allow cleanup.
- [ ] Configured `lock_timeout` appropriately and shorter than `statement_timeout` when bounding lock waits separately.
- [ ] Propagated cancellation when requests expire or clients disconnect.
- [ ] Rolled back cancelled transactions before returning connections to the pool.
- [ ] Evicted connections with indeterminate protocol or transaction state from the pool.
- [ ] Classified errors by SQLSTATE or specific root cause before retrying.
- [ ] Bounded retries by attempt count, total time, backoff, jitter, and retry budget.
- [ ] Handled serialization failures/deadlocks with full-transaction retries where appropriate.
- [ ] Protected side-effecting operations with idempotency keys or durable deduplication.
- [ ] Implemented explicit handling for ambiguous commit outcomes after network failures.
- [ ] Kept total connections across all instances and workers within the database budget.
- [ ] Bounded queues and configured backpressure or load shedding under overload.
- [ ] Collected metrics for pool pending, timeouts, cancellations, retries, lock waits, p95/p99, and throughput.
- [ ] Tested overload, network loss, failover, deadlocks, and retry storm scenarios.

## Conclusion

Timeouts, cancellation, retries, and concurrency limits are tightly coupled layers of defense. Deadlines bound overall request lifetime; pool timeouts, connect timeouts, lock timeouts, and statement timeouts bound individual stages. When cancelling queries, the application must roll back transactions and return connections to the pool only in a clean state. Retries require error classification, caps, backoff, jitter, and idempotency to avoid duplicate business actions or retry storms.

Connection pools, semaphores, and bounded queues keep concurrency under control. Backpressure and load shedding protect the database once serving capacity is reached. Measure pool waits, locks, queries, and network times separately; monitor retries, cancellations, throughput, and p95/p99 latency; and validate policies against representative loads and failure scenarios. A sound design keeps requests within deadlines, protects database resources, and preserves transactional correctness even when connections fail.
