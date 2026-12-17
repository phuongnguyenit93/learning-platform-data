# Reducing Connection Hold Time in Transactions

## 1. Why does connection hold time matter?

Database connections are a finite resource. Each connection borrowed by an application from a pool typically corresponds to a database session or socket and occupies a pool slot. If a request holds a connection longer than necessary, other requests must wait even when the database still has processing capacity.

A long transaction can hold a connection while the application makes HTTP calls, performs CPU work, waits on users, writes files, or waits on another lock. During that time, the connection cannot serve other transactions. When many requests behave this way, the pool exhausts, connection wait times climb, and the entire service can stall.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, connection pools must be managed alongside sockets, file descriptors, threads, heap, timeouts, and load limits. This lesson focuses on reducing connection hold time inside transactions while preserving data correctness:

- Distinguishing connection acquisition wait, connection hold time, and transaction duration.
- Keeping transactions wrapped strictly around database operations needing atomicity.
- Moving CPU work, network calls, and user interaction outside transactions where possible.
- Optimizing queries, batches, fetches, and lock contention.
- Using an outbox or appropriate workflow for external side effects.
- Setting timeouts, cancellation, and proper lifecycle cleanup.
- Measuring pool waits, connection hold time, and transaction duration to locate bottlenecks.

The goal is not to shorten transactions at all costs. A transaction must still encompass all data changes that need to commit or roll back together. We eliminate unnecessary time spent holding connections while preserving business invariants.

## 2. Connections in a pool have their own lifecycle

Applications generally do not open a new TCP connection for every SQL statement. A `DataSource` obtains a connection from a pool managing physical connections to the database.

Typical lifecycle:

1. Code calls `DataSource.getConnection()`.
2. Pool issues a logical connection proxy to the caller.
3. Caller creates statements, executes SQL, and reads `ResultSet`s.
4. Caller commits or rolls back the transaction.
5. Caller calls `Connection.close()`.
6. Pool resets required state and returns the physical connection to the pool for reuse, or evicts it if no longer valid.

With a pooled `DataSource`, `close()` normally returns the logical connection to the pool without necessarily closing the physical socket. However, the connection remains occupied until `close()` is called. Forgetting `close()` exhausts the pool just like a socket leak.

### 2.1. Distinguishing logical close and physical close

The connection proxy may intercept `close()`, roll back an unfinished transaction, and reset auto-commit, isolation, read-only, schema, catalog, network timeout, or session state depending on the pool and driver.

Do not retain references to a `Connection` after closing and returning it to the pool. The pool may hand the same physical connection to another request; using an old proxy after close is an ownership bug that can corrupt another caller's transaction.

### 2.2. Do not store connections in shared fields

A connection normally belongs to a single unit of work or transaction. Never store a `Connection` in a singleton service, static field, or long-lived object to reuse across requests. Sharing connections across threads obscures transaction boundaries and ownership, and many drivers do not support safe concurrent access on the same connection.

Acquire the connection where database work starts, pass it explicitly to methods within the transaction, and close it at the owning boundary.

## 3. Four durations to measure separately

Do not lump all latency together as "slow database." Measure at least:

| Duration | Definition | What it reflects |
|---|---|---|
| Acquire wait | From calling `getConnection()` to receiving a connection | Whether the pool has enough slots |
| Connection hold time | From receiving a connection to `close()` returning it to the pool | How long the connection is occupied |
| Transaction duration | From transaction start to commit/rollback | How long the DB must maintain the transaction |
| SQL execution time | Execution time per statement | Queries, lock waits, network, and database work |

High acquire wait usually indicates a busy pool, long-held connections, or an undersized pool for the load. High SQL execution time can stem from query plans, indexes, lock contention, or database capacity. High hold time alongside low SQL time usually suggests the application is doing non-database work while holding the connection.

### 3.1. Metric reading example

Suppose a request measures:

- Acquire wait: 5 ms.
- Total SQL execution: 18 ms.
- Transaction duration: 25 ms.
- Connection hold time: 450 ms.

The large gap between 25 ms transaction duration and 450 ms hold time shows the connection remained held for ~425 ms outside the measured transaction. Code may be serializing responses, calling another service, or processing data after commit before closing the connection.

If acquire wait rises while hold time stays flat, inspect available connections, pool size, and burst concurrency. If hold time rises alongside transaction duration, examine queries, locks, and logic inside the transaction.

## 4. Set short yet business-correct transaction boundaries

A transaction should encompass database changes that must commit or roll back together. Work that does not belong in the atomic unit should be prepared beforehand or executed after the transaction.

Often feasible before borrowing a connection:

- Parsing and validating requests.
- Checking formats, payload sizes, and basic permissions independent of latest DB state.
- Pure CPU calculations.
- Preparing payloads to write.
- Reading files or downloading objects from storage if a DB snapshot is not needed throughout.

Often better executed after commit and after returning the connection:

- Calling another HTTP service.
- Sending emails or direct messages.
- Rendering templates or serializing large payloads.
- Writing report files.
- Compressing, encrypting, or processing images.
- Waiting on users or queues.

If an external step must coordinate tightly with DB changes, do not simply split it out and accept broken consistency. Use an outbox, saga, idempotency, or an appropriate protocol covered later.

## 5. Identifying transactions that hold connections too long

A pattern prone to causing pool exhaustion:

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        Order order = loadOrder(connection, orderId);
        reserveInventory(connection, order);

        // Network call while transaction and connection remain open.
        PaymentResult payment = paymentClient.charge(order);

        savePaymentResult(connection, order, payment);
        connection.commit();
    }

If the payment service takes 2 seconds, the connection and transaction may be held for the entire time. If the payment service times out or retries, hold time grows even longer. The transaction may also hold row locks during the network wait.

Do not simply move `commit` ahead of payment and ignore consistency. If payment fails after inventory has been reserved, the application needs a clear business state and compensation flow.

### 5.1. Splitting work into phases

An often better design:

1. Validate request and prepare data outside the transaction.
2. Open a short transaction, verify current state, reserve inventory, and write a payment intent/outbox record.
3. Commit and return the connection to the pool.
4. Worker processes the payment intent outside the transaction.
5. Open a new transaction to record the payment result and transition order status.
6. On failure, record a retryable status or run compensation per workflow.

Example:

    validateRequest(command);
    PaymentIntent intent;

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            Order order = lockAndLoadOrder(connection, command.orderId());
            validateOrderState(order);
            reserveInventory(connection, order);
            intent = insertPaymentIntent(connection, order);
            connection.commit();
        } catch (SQLException | RuntimeException | Error failure) {
            rollbackPreservingFailure(connection, failure);
            throw failure;
        }
    }

    paymentDispatcher.wakeUp(intent.id());

The payment step runs after the connection is returned. The first transaction holds only the database changes that must commit together.

## 6. JDBC transactions and proper cleanup

In JDBC, auto-commit defaults to `true`. When multiple statements belong to one transaction, set `autoCommit(false)`, then explicitly commit or roll back.

Skeleton example:

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            debitAccount(connection, sourceId, amount);
            creditAccount(connection, targetId, amount);
            insertAuditRecord(connection, sourceId, targetId, amount);

            connection.commit();
        } catch (SQLException | RuntimeException | Error failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }

Rollback helper preserving the original failure and attaching rollback error as a suppressed exception:

    static void rollbackPreservingFailure(
            Connection connection,
            Throwable originalFailure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            originalFailure.addSuppressed(rollbackFailure);
        }
    }

try-with-resources ensures `Connection.close()` runs on block exit, even if `commit()`, `rollback()`, or a statement throws. With a pooled `DataSource`, `close()` normally returns the connection to the pool.

### 6.1. Never forget rollback

If a transaction is open and code exits with an exception without rolling back or closing, the connection may be returned to the pool with an unfinished transaction or be evicted by the pool. Use a tested transaction manager/framework or helper to guarantee rollback on all error paths.

Rollback can fail if the connection dropped or the database is unresponsive. Preserve rollback failures as suppressed exceptions and emit metrics for investigation.

### 6.2. Connection state must be reset

Pools typically reset common JDBC properties when a logical connection closes. Understand your pool's contract. Never assume custom session variables, temporary tables, advisory locks, or database-specific settings are automatically reset.

If code modifies isolation, schema, read-only, catalog, or session state, ensure state is restored before connection reuse or configure the pool to reset properly. Leaked session state can cause the next request to run with wrong transaction semantics.

### 6.3. Commit may have an uncertain outcome to the caller

If the network drops right during `commit()`, the client may not know whether the database committed. Never automatically retry a mutating transaction as though commit definitely failed. Use transaction identifiers, idempotency keys, or status queries to determine the business outcome before retrying.

## 7. Prepare data before acquiring a connection

Every millisecond spent before `getConnection()` avoids occupying a pool slot if it does not require a transaction.

Example:

    ValidatedCommand command = validateAndNormalize(request);
    byte[] digest = calculateDigest(command.payload());
    PreparedRecord record = buildRecord(command, digest);

    try (Connection connection = dataSource.getConnection()) {
        insertRecord(connection, record);
    }

Parsing large JSON, verifying signatures, transcoding, or hashing can consume CPU without needing a connection. Running them beforehand keeps the connection borrowed strictly for the SQL portion.

However, never move a database-consistency check outside a transaction without revalidating. For example, checking a balance before acquiring a connection can become stale; the debit must still use a SQL predicate or lock/version check to protect the invariant at write time.

## 8. Optimize queries so transactions finish sooner

Slow queries prolong transactions and hold connections. Helpful techniques:

- Select only needed columns instead of `SELECT *`.
- Index according to actual predicates, joins, and sorts.
- Inspect execution plans and rows scanned.
- Eliminate N+1 queries via appropriate joins or batching.
- Bind parameters with matching types to prevent implicit conversions.
- Use `PreparedStatement` and reuse statements within appropriate scopes.
- Reduce round trips between application and database.
- Paginate large datasets rather than fetching everything.
- Avoid large sorts or aggregations when indexes/summaries can serve them.

Do not add indexes blindly: proper indexes speed up reads but add write, storage, and maintenance cost. Verify with execution plans and realistic workloads.

### 8.1. Avoid redundant queries inside transactions

Some code runs a query to check existence, inserts, and then queries again for the same data. Use constraints, `INSERT ... ON CONFLICT`, or `RETURNING` depending on the database, or combine operations into one statement to reduce round trips.

Even when optimizing queries, preserve transaction and concurrency correctness. Never drop validation or constraints just to shave a few milliseconds.

## 9. Batch to reduce round trips, while bounding batch size

Writing rows one statement at a time causes many network round trips and stretches transactions. JDBC batching can reduce overhead:

    try (PreparedStatement statement =
             connection.prepareStatement(
                 "INSERT INTO event_log(event_id, payload) VALUES (?, ?)")) {
        for (Event event : events) {
            statement.setString(1, event.id());
            statement.setBytes(2, event.payload());
            statement.addBatch();
        }
        statement.executeBatch();
    }

Oversized batches retain many objects, parameters, and transaction state. Split into bounded batches—say hundreds or a few thousand rows depending on row size, driver, database, and latency. Choose batch size via benchmarking rather than hardcoding one number for all workloads.

If the entire batch must be atomic, the transaction may still be long. If business semantics allow independent chunks, committing per chunk bounds connection and lock hold times, though semantics change: earlier chunks may have committed when a later chunk fails. Design checkpoint/resume and idempotency accordingly.

## 10. ResultSet streaming and connection hold time

Reading millions of rows via `ResultSet` can avoid materializing all results onto the heap, yet the cursor usually stays tied to the `Statement` and `Connection`. When a consumer reads slowly or writes each row to HTTP/file, the connection stays held throughout streaming.

Streaming reduces heap usage at the cost of potentially increasing connection hold time.

Ways to mitigate:
- Select only required columns.
- Use a fetch size appropriate for the driver.
- Keep processing per page brief.
- Write to files in chunks without holding long transactions if snapshot consistency is not needed.
- Use keyset pagination to read pages with short transactions/connections.
- Offload large exports to background jobs if interactive requests cannot hold connections long.

### 10.1. Fetch size does not mean every driver behaves identically

`setFetchSize()` is a hint to the driver. Some drivers require `autoCommit=false` or specific cursor modes to stream; others may still buffer results. Check driver documentation and measure both heap and hold time on your deployed version.

### 10.2. Pagination and consistency

Keyset pagination using a stable key, such as monotonically increasing `id`, avoids costly large `OFFSET` scans and allows closing connections between pages.

However, each page may observe a different snapshot if the transaction ends between pages. If an export needs a consistent snapshot, choose an appropriate isolation/snapshot strategy or create a snapshot/materialized dataset. Never sacrifice consistency without stating business requirements clearly.

## 11. Reduce lock contention and wait time in transactions

A transaction may hold a connection long not because the query is CPU-intensive, but because it waits on locks held by another transaction.

Mitigations:
- Update as few rows as possible.
- Index predicates to avoid unnecessarily wide lock ranges.
- Maintain a consistent lock acquisition order across transactions.
- Avoid calling remote services while holding row locks.
- Never wait on users or queues inside a transaction.
- Set lock timeouts and statement timeouts per SLA.
- Use optimistic locking/versioning where appropriate.
- Split large work into chunks if business rules allow.

### 11.1. Optimistic locking

An update can use a version column to detect concurrent modification:

    UPDATE inventory
       SET quantity = ?, version = version + 1
     WHERE item_id = ?
       AND version = ?;

If update count is 0, the record changed or no longer matches the condition. The application handles the conflict per business rules instead of holding locks across external steps.

### 11.2. Deadlocks and retries

A deadlock causes the database to pick one transaction as victim. Rollback and retry may be needed, but retries must be bounded, use backoff, and only rerun safely idempotent/repeatable transactions.

Never retry an individual statement mid-way if the database already partially rolled back the prior transaction per its semantics. Typically you must rerun the entire unit of work from the start with controlled data and idempotency.

## 12. Do not call remote services in transactions: use outbox when needed

When database changes must trigger a message or HTTP side effect, calling the remote service directly inside the transaction creates two problems:

1. Holding connections and locks across network latency.
2. Lacking an atomic commit spanning both database and remote service.

The transactional outbox solves this by writing business data and the outgoing event in the same database transaction:

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            updateOrder(connection, orderId, "PAYMENT_PENDING");
            insertOutboxEvent(connection, eventId, orderId, "PAYMENT_REQUESTED");
            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            rollbackPreservingFailure(connection, failure);
            throw failure;
        }
    }

A worker reads the outbox in a short transaction, claims the event, commits, and sends the message/HTTP call outside the transaction. Afterward, the worker updates the event status in another transaction.

Claims should use a lease or time-bounded state so another worker can reclaim the event if the process crashes after claiming. Claim and lease updates must be atomic in the database; exact syntax depends on the database.

Outbox generally provides at-least-once delivery. Consumers need idempotency/deduplication because events may be redelivered if the worker crashes after sending but before marking delivered.

### 12.1. Do not hold transactions while waiting on a broker

A poor variant opens a transaction, inserts an event, sends a synchronous message, and then commits. If the broker is slow, the connection remains held; if commit fails after the message was sent, the system emits an event even though the business transaction rolled back.

Writing the outbox in the same transaction preserves atomicity between business data and intent to publish without holding connections across network calls.

## 13. Connection pool sizing does not replace reducing hold time

An undersized pool causes connection waits; an oversized pool can overload the database with too many concurrent queries, raising context switching, lock contention, and database memory usage.

An initial estimate via Little's Law:

    Average active connections
      ≈ transaction throughput × average connection hold time

For example, if a service handles 300 transactions/sec and each holds a connection for 40 ms on average:

    300 × 0.040 = 12 average active connections

This is a steady-state average, not pool max. Account for bursts, p95/p99 hold times, transaction concurrency, replica count, and database capacity. Reducing hold time from 200 ms to 50 ms at the same 300 transactions/sec drops modeled average active connections from ~60 to 15.

Enlarging pool size to mask long hold times shifts pressure onto the database. Optimize transactions and queries first, then choose pool size based on benchmarks and database capacity.

### 13.1. Summing pools across replicas

If each replica has `maximumPoolSize` of 30 and autoscaling can run 10 replicas, the database can receive up to 300 connections from that service. Add workers, migrations, admin tools, and other services.

Pool max must be budgeted at the database level, not per JVM. Reserve connections for administration and background jobs; never let replicas consume the entire database limit.

### 13.2. Pool size and throughput do not scale linearly

Once the pool is large enough to utilize CPU, I/O, and database capacity, adding connections can plateau or reduce throughput. Concurrent transactions competing for locks, buffers, and CPU can lengthen queries and hold times.

Use load tests to find where throughput stabilizes and latency starts rising. Set max pool near that effective region rather than mechanically matching application thread counts.

### 13.3. Pool settings to review together

Property names depend on the pool. For instance, HikariCP typically exposes `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `idleTimeout`, `maxLifetime`, and `leakDetectionThreshold`. They govern max/min connections, acquisition wait time, idle connection lifecycle, and warnings for over-borrowed connections.

Leak detection threshold is a diagnostic signal for long holds, not a safe auto-close mechanism. Set `maxLifetime` aligned with database/proxy/network timeouts so the pool proactively replaces aging connections; avoid having all connections expire simultaneously and cause a reconnect burst. Check your specific pool's documentation before applying property names or units.

## 14. Timeouts for acquire, query, and transaction

Different timeouts protect different phases:

| Timeout | Scope |
|---|---|
| Connection acquisition timeout | Waiting for the pool to grant a connection |
| Statement/query timeout | Time a statement may run per driver/database semantics |
| Lock timeout | Time waiting on locks |
| Network/socket timeout | Waiting on database network communication |
| Transaction timeout | Total transaction duration per transaction manager/database |
| Request deadline | End-to-end request duration |

Connection pools typically expose `connectionTimeout` or equivalent. JDBC `Statement.setQueryTimeout()` accepts seconds per the JDBC API and sets a statement execution limit per driver contract. `Connection.setNetworkTimeout(executor, milliseconds)` bounds waiting on network responses per driver support; upon expiration, the connection may be marked unusable. Some databases have dedicated `lock_timeout` or `statement_timeout`.

Timeouts do not automatically guarantee queries stop immediately. After cancellation or timeout, verify whether the driver/database halted the statement and whether the connection remains valid. If broken, the pool must evict it instead of handing it to another request.

### 14.1. Do not hold connections while waiting to retry

If a query fails transiently, roll back and close the connection before backing off. Never sleep between retries while holding a connection or transaction. Acquire a fresh connection when starting the next attempt if policy permits.

### 14.2. Overall deadline must stay consistent

The request deadline must cover acquire wait, queries, processing, and remote calls. Do not grant 30 seconds to each step when the overall SLA is 10 seconds. Pass remaining time down the layers and do not start a transaction if remaining time is too short to finish safely.

## 15. Cancellation and returning connections on time

When a request is cancelled, the JDBC operation may still be running. `Future.cancel(true)` only sends a thread interrupt in some execution models; JDBC drivers do not necessarily halt queries immediately on interrupt.

You may need:
- `Statement.cancel()` per API/driver.
- Query timeout or database-side statement timeout.
- Connection network timeout.
- Transaction rollback once the operation has stopped safely.
- Closing the connection if the driver is no longer trustworthy so the pool evicts the physical connection.
- Monitoring queries still running on the database after caller timeout.

Never return a connection to the pool while another thread is still using a `Statement` or `ResultSet`. Doing so can hand the same physical connection to another request while the old query is still active.

### 15.1. Caller timeout is not query completion

The caller may stop waiting while the query continues executing on the database. Release permits and return connections only after the operation genuinely finishes or the connection is marked broken and safely evicted from the pool.

### 15.2. Cleaning up ResultSet and Statement

Use nested or multi-resource try-with-resources:

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, customerId);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                processRow(resultSet);
            }
        }
    }

Close `ResultSet`, `Statement`, and `Connection` according to ownership. With pooled connections, the final `close()` returns the logical connection to the pool after statement/result set closure.

## 16. Measuring and alerting on connection hold time

Key metrics to track:

- Connection acquisition wait time: p50/p95/p99.
- Connection hold time: p50/p95/p99.
- Transaction duration.
- SQL execution duration by query class.
- Active, idle, pending, and maximum pool connections.
- Connection timeouts and pool exhaustion count.
- Transaction rollback/commit counts.
- Lock waits, deadlocks, and statement timeouts.
- Connection leak detection count.
- Connections evicted due to errors.
- Transactions open longer than threshold.
- Requests holding connections without executing SQL.

Some pools support a leak detection threshold. It helps warn on long-borrowed connections, though a low threshold can emit false positives for valid transactions/reports. Leak detection does not replace measuring hold times and inspecting code paths.

### 16.1. Distinguishing connection leaks from long hold times

- Leak: connection borrowed and never returned, typically missing a corresponding `close()`.
- Long hold: connection is eventually returned, but held long within an operation.
- Pool saturation: many connections active/pending and rising acquire wait.
- Database saturation: query/lock durations rising, even if the pool still has idle connections.

Symptoms can overlap. Cross-reference active connections, hold durations, thread dumps, query activity, and acquire/close logs.

### 16.2. Correlating traces with transactions

Record traces/spans for acquire, transaction, individual queries, and close. Attach correlation IDs or trace IDs to logs; avoid high-cardinality metric labels like user IDs or sensitive SQL parameters.

A trace showing the transaction committed at 30 ms while the connection was only returned at 800 ms pinpoints post-commit code still holding the connection.

## 17. Testing to verify reduced connection hold time

Do not verify merely that the pool does not exhaust in a unit test. Test timing and behavior under concurrency.

### 17.1. Testing prompt connection return after transaction

Use a `DataSource` test double or proxy to record timestamps of `getConnection()`, `commit()`/`rollback()`, and `close()`. Verify `close()` occurs right after the transaction boundary, before external HTTP/CPU work begins.

### 17.2. Testing slow remote calls

Simulate a slow payment/HTTP service with a latch. Verify:
- DB transaction committed or ended before the remote call starts if workflow allows.
- Connection is not held while waiting on the remote call.
- Outbox events are written in the same business transaction.
- Worker retries do not hold connections during backoff.

### 17.3. Testing pool saturation

Use a small bounded pool, run concurrent requests, and measure:
- Acquire wait p95/p99.
- Connection hold p95/p99.
- Active/pending counts.
- Timeout count.
- Throughput and request latency.

After shortening transactions, acquire wait and pending queues should drop under the same workload if hold time was the bottleneck. Do not expect every metric to fall if the true bottleneck is the database itself.

### 17.4. Testing failures and cancellation

Test SQL exceptions, commit failures, rollback failures, query timeouts, cancellation while reading `ResultSet`, and executor shutdown. Verify statements/result sets close, transactions roll back per contract, and connections return or evict safely.

## 18. Common mistakes

1. Calling HTTP or message brokers while holding a transaction.
2. Holding connections while serializing responses, writing files, or doing CPU work.
3. Waiting on users or sleeping inside a transaction.
4. Splitting transactions to cut hold time while breaking business atomicity.
5. Checking data outside a transaction and writing without revalidating concurrency.
6. Not rolling back on exceptions.
7. Not closing `ResultSet`, `Statement`, or `Connection`.
8. Assuming `Connection.close()` always closes the physical socket instead of returning to the pool.
9. Using a connection already returned to the pool or sharing connections across threads.
10. Streaming `ResultSet` slowly over the network while holding a long transaction.
11. Using oversized batches that hold transactions unboundedly.
12. Raising pool size to mask slow queries or long connection hold times.
13. Not summing pool maximums across replica counts.
14. Backing off/retrying while still holding a connection.
15. Assuming `Future.cancel(true)` always stops a JDBC query.
16. Returning a connection to the pool while an old statement is still running.
17. Using leak detection threshold as the sole metric.
18. Failing to separate acquire wait, hold time, transaction duration, and SQL time.

## 19. Design and operations checklist

Before deploying transaction/JDBC code to production, confirm:

- Transactions wrap only DB changes needing atomic commit/rollback.
- Parsing, validation, CPU work, and unnecessary network calls run outside transactions.
- Remote side effects coordinate via outbox/saga/idempotency where needed.
- Query plans, indexes, N+1 patterns, and round trips are optimized.
- Batch sizes and fetch sizes are bounded and benchmarked.
- `ResultSet` streaming does not hold connections beyond acceptable limits.
- Lock ordering, isolation, and optimistic concurrency are explicitly chosen.
- All exception paths roll back or properly handle transaction state.
- `Statement`, `ResultSet`, and `Connection` are closed by their owning scope.
- Connection/session state resets according to the pool contract.
- Acquire, query, lock, transaction, and request deadlines have distinct timeouts.
- Cancellation does not return a connection while a query is still using it.
- Pool size is budgeted against DB capacity and total replicas.
- Acquire wait, hold time, transaction duration, and SQL duration have separate metrics.
- Load tests cover pool saturation, remote delays, lock contention, and cancellation.
- Retries use backoff, budgets, and idempotency without holding connections while waiting.
- Leak detection and long-hold alerts use appropriate thresholds.

Reducing connection hold time means reducing how long a request occupies a pool slot, not cutting necessary transactional steps. Keep transactions tight around atomic data changes, move unrelated work outside, optimize queries and locks, and measure acquire wait, transaction duration, and connection hold time separately. With clear ownership, timeouts, and pool budgets, database connections are used more efficiently while preserving data correctness.
