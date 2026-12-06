# Borrowing, Using, and Returning Connections Within Proper Scope

A database connection is a finite resource. A Java request may need to read an order, update inventory, or record a transaction, but it should not hold a connection for the entire time a user views a page, waits on an external HTTP API, or processes a large file. Nor should a connection be returned too early while a transaction still needs to execute multiple atomic SQL statements.

In the **Connections and Resources** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, this lesson focuses on the connection lifecycle at the Java persistence boundary: **borrow at the right moment, use within the scope of work, commit or rollback the transaction, close dependent resources, and return the handle to the pool**. When managed properly, the application avoids connection leaks, pool exhaustion, prolonged lock holding, and incorrect handling after network or transaction failures.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish a physical connection from a connection handle borrowed from a pool.
- Identify the proper lifecycle owner of `Connection`, `PreparedStatement`, and `ResultSet`.
- Write JDBC with `try-with-resources`, handling both success and failure paths without leaking resources.
- Define transaction boundaries so related SQL statements share the same connection and commit/rollback properly.
- Understand when the Spring transaction manager is responsible for borrowing and returning connections.
- Avoid passing an open `ResultSet`, `Stream`, or `Connection` outside its ownership scope.
- Distinguish waiting to acquire a connection, waiting for SQL execution, waiting on locks, and waiting on the network; observe pool exhaustion symptoms.
- Make decisions on timeouts, connection counts, and fault testing appropriate for real workloads.

## 2. Connection Lifecycle: From Borrow to Return

When using JDBC through a pooled `DataSource`, there are generally two things to distinguish:

1. **Physical connection:** the session between the application and the DB server, involving a socket, authentication, and session state. Creating a new one is relatively expensive.
2. **Logical handle:** the `Connection` object the application receives from `DataSource.getConnection()`. It represents the right to use a connection for a period of time.

With a properly configured pool, calling `Connection.close()` on the logical handle **usually returns the connection to the pool** for other requests to use; it does not necessarily close the physical socket. With `DriverManager` or a non-pooling `DataSource`, `close()` may actually close the physical connection.

~~~mermaid
flowchart LR
    A["HTTP request / service"] -->|getConnection| B["Connection pool"]
    B -->|borrow handle| C["JDBC code"]
    C -->|SQL + ResultSet| D["Database"]
    C -->|close handle| B
    B -->|reuse or discard| E["Physical connection"]
~~~

The diagram illustrates the general flow; the pool or framework itself decides when to create, keep, validate, or destroy physical connections.

### 2.1. What Is the Right Scope?

**Ownership scope** is the span of code that needs the handle and is responsible for cleaning it up. A simple read operation can borrow a connection right before the query and return it immediately after mapping the `ResultSet` to application data. A transaction requiring multiple writes must hold the same connection from `BEGIN` until `COMMIT` or `ROLLBACK` has been handled.

| Need | Reasonable borrow scope | What to avoid |
|---|---|---|
| SELECT one order | Borrow, query, map result, return | Returning an unread `ResultSet` for another layer to iterate |
| INSERT one record (autocommit) | Borrow, execute SQL, return | Holding connection after completion |
| Transfer funds via two UPDATEs | Same connection across the entire transaction | Each repository borrowing its own connection and assuming one transaction |
| Multi-SELECT report on same snapshot | One clearly scoped read transaction | Holding transaction open while rendering PDF or making network calls |
| Batch import | Split into bounded batches and transactions | Holding one huge transaction, filling memory, occupying connection indefinitely |
| HTTP call to another service | Normally outside the DB connection scope | Holding DB connections and locks while waiting on HTTP timeouts |

**There is no rule saying "one HTTP request always equals one connection."** A request that does not touch the DB may need no connection; a multi-step request may span multiple transactions; a single DB transaction must be coordinated so its queries belong to the exact same context.

## 3. Standard JDBC Pattern: try-with-resources

Example querying an order scoped by tenant to protect multi-tenant data boundaries:

~~~java
public Optional<OrderSummary> findOrder(
        DataSource dataSource, long tenantId, long orderId
) throws SQLException {
    String sql = """
        SELECT id, status, total_amount
        FROM orders
        WHERE tenant_id = ? AND id = ?
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setLong(1, tenantId);
        statement.setLong(2, orderId);

        try (ResultSet rs = statement.executeQuery()) {
            if (!rs.next()) {
                return Optional.empty();
            }

            OrderSummary order = new OrderSummary(
                rs.getLong("id"),
                rs.getString("status"),
                rs.getBigDecimal("total_amount")
            );

            return Optional.of(order);
        }
    }
}
~~~

Characteristics of this pattern:

- `DataSource.getConnection()` borrows the connection only when the method actually needs the DB.
- `PreparedStatement` holds resources for SQL execution and binds parameters safely; never concatenate raw input strings.
- `ResultSet` is read and mapped while `Connection` and `PreparedStatement` are still alive.
- `try-with-resources` automatically closes resources in **reverse order of opening**: `ResultSet`, `PreparedStatement`, `Connection`. This applies even on early return or exception.
- The method returns a standalone application value (`OrderSummary`), not an open JDBC resource.

### 3.1. Who Closes What?

| Resource | Who creates/borrows in example? | Who closes/returns? |
|---|---|---|
| Connection | Method calling `DataSource.getConnection()` | The method's `try-with-resources` |
| PreparedStatement | Method calling `connection.prepareStatement()` | `try-with-resources` |
| ResultSet | Method calling `statement.executeQuery()` | Inner `try-with-resources` |
| OrderSummary | Method mapping from `ResultSet` | Regular Java object, holds no JDBC resources |

Establish **one clear owner** for closing the connection. If a method receives a `Connection` passed by its caller, that method should treat the `Connection` as a resource **borrowed from the caller**, and must not close it unless the contract specifies ownership transfer.

### 3.2. Methods Receiving a Connection from an External Transaction

~~~java
public void addAuditRecord(
        Connection connection, UUID orderId, String action
) throws SQLException {
    String sql = """
        INSERT INTO order_audit(order_id, action)
        VALUES (?, ?)
        """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setObject(1, orderId);
        statement.setString(2, action);
        statement.executeUpdate();
    }
    // DO NOT close connection: caller owns the transaction.
}
~~~

This allows the caller to coordinate inserting an order and inserting an audit record within the **same transaction**. The repository manages the resources it creates (the statement) while preserving the transaction coordinator's ownership of the connection.

### 3.3. Error Paths Must Clean Up Resources Just Like Success Paths

If `executeQuery()`, `rs.next()`, or data mapping code throws an exception, `try-with-resources` still attempts to close the resources. When both the main operation and `close()` throw errors, Java retains the primary exception and attaches the close error to its **suppressed exceptions** list. That is valuable during incident investigation.

Never write code that only closes on the success path. A rare data-parsing error can leak resources right when load is highest.

## 4. Common Connection Leak and Misuse Patterns

### 4.1. Failing to Close When a Query Throws

~~~java
// Bad pattern: if executeQuery throws, close never runs.
Connection connection = dataSource.getConnection();
PreparedStatement ps = connection.prepareStatement(sql);
ResultSet rs = ps.executeQuery();
process(rs);
connection.close();
~~~

Fix this with `try-with-resources`, clarifying ownership and eliminating repeated `close()` calls across multiple return branches.

### 4.2. Returning a Live ResultSet Outside the Repository

~~~java
// Broken lifecycle pattern.
public ResultSet search(DataSource dataSource) throws SQLException {
    try (Connection c = dataSource.getConnection();
         PreparedStatement p = c.prepareStatement("SELECT id FROM orders")) {
        return p.executeQuery();
    }
}
~~~

When the method returns, `PreparedStatement` and `Connection` have already closed. The `ResultSet` depending on them may no longer be readable. Keeping the connection alive so the `ResultSet` can be read later blurs ownership and increases leak risk.

**Solution:** map results into DTOs inside the scope, or design a callback/stream with explicit ownership whose lifecycle is strictly managed by the calling layer.

### 4.3. Storing a Connection in a Singleton or Service Field

~~~java
// Bad pattern: a single service instance can serve multiple threads.
@Service
public class BrokenOrderService {
    private Connection sharedConnection;

    public void init(DataSource dataSource) throws SQLException {
        sharedConnection = dataSource.getConnection();
    }
}
~~~

A JDBC `Connection` carries session and transaction state and should not be shared arbitrarily across multiple requests/threads. A singleton service holding a connection indefinitely defeats pooling, risks idle-timeout disconnects, mixes up state, and breaks transaction isolation.

**Keep `DataSource` or `JdbcTemplate` in service fields; acquire connections per operation/transaction.**

### 4.4. Closing Too Early

~~~java
// Bad pattern if the business operation requires a single atomic transaction.
public void createOrder(...) {
    insertOrderUsingOwnConnection(...);
    insertAuditUsingAnotherConnection(...);
}
~~~

If each method borrows its own connection with `autocommit=true`, the first INSERT may commit while the second INSERT fails. Even though every connection was properly closed, the **transaction boundary is still wrong**.

A coordinator must create the transaction and pass the same connection to both steps, or use a Spring transaction manager so the operations participate in the same transaction via supported mechanisms.

### 4.5. Holding a Connection Too Long

~~~text
Borrow connection
  -> SELECT check inventory
  -> call payment HTTP API for 30 seconds
  -> update database
  -> commit
  -> return connection
~~~

The connection is occupied for the entire network wait, potentially holding snapshots/locks from prior SQL statements. When multiple requests do this concurrently, the pool quickly exhausts even though the DB has not run out of SQL processing capacity.

Design explicit business states, short transactions, and idempotency/outbox mechanisms when multiple external resources are involved. You cannot fix this simply by increasing `maximumPoolSize`.

## 5. Transactions and Connection Ownership

A JDBC transaction needs clear boundaries: `BEGIN` or disable autocommit, execute SQL statements, `COMMIT` or `ROLLBACK`, and release the handle.

~~~java
public void transfer(
        DataSource dataSource, long fromId, long toId, BigDecimal amount
) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            try (PreparedStatement debit = connection.prepareStatement(
                    """
                    UPDATE accounts
                    SET balance = balance - ?
                    WHERE id = ? AND balance >= ?
                    """)) {
                debit.setBigDecimal(1, amount);
                debit.setLong(2, fromId);
                debit.setBigDecimal(3, amount);

                if (debit.executeUpdate() != 1) {
                    throw new IllegalStateException("Insufficient balance");
                }
            }

            try (PreparedStatement credit = connection.prepareStatement(
                    """
                    UPDATE accounts
                    SET balance = balance + ?
                    WHERE id = ?
                    """)) {
                credit.setBigDecimal(1, amount);
                credit.setLong(2, toId);

                if (credit.executeUpdate() != 1) {
                    throw new IllegalStateException("Receiver not found");
                }
            }

            connection.commit();
        } catch (SQLException | RuntimeException ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                ex.addSuppressed(rollbackFailure);
            }
            throw ex;
        }
    }
}
~~~

The example assumes a positive amount, `fromId` different from `toId`, a `DataSource` providing suitable connections, and tables with necessary business constraints. In production systems, you must validate `amount`, handle concurrency control, record audits/idempotency, guard against duplicate transfers, and explicitly handle **uncertain COMMIT outcomes** if the connection drops.

In this example, closing the `Connection` when leaving `try-with-resources` runs regardless of success or error. With a standard pool, the handle is returned or a broken connection is discarded per pool policy. **Do not equate `close` with `commit`.** When a transaction might have committed but the ACK was lost, calling `rollback` in the `catch` block does not prove money was not transferred; you must verify via an appropriate business key or transaction ID.

### 5.1. Ending Branches to Distinguish

| Outcome | Action | Consequence |
|---|---|---|
| Write steps complete | COMMIT | Transaction is confirmed by DB per durability settings |
| Business error before commit | ROLLBACK | Discards uncommitted changes, returns connection |
| SQL error before commit | ROLLBACK if connection is still usable | May need to handle a broken connection |
| Connection lost during COMMIT | Outcome may be unknown | Do not retry non-idempotent operations with a new ID |
| Client cancels request | Ensure transaction ends and handle is returned | Canceling request does not mean DB immediately rolls back on its own |
| Pool decides to discard connection | Closes physical connection or cleans up per policy | Avoids handing a faulty connection to the next borrower |

### 5.2. Autocommit State and Reused Connections

JDBC typically defaults new connections to autocommit unless configured otherwise. When an application disables autocommit, it alters session state; subsequent borrowers must not accidentally receive a connection with an unfinished transaction or the wrong autocommit setting.

A mature pool usually detects and restores **the JDBC properties it tracks** when a handle is returned, and attempts to handle unfinished transactions. Do not rely on that to assume every session state change is automatically reset: arbitrary SQL commands like `SET ROLE`, `SET search_path`, session variables, temporary tables, or advisory locks may require custom cleanup rules depending on the DB and pool.

With self-managed non-pooled JDBC, the caller is responsible for the state of the connection it owns. If resetting autocommit manually, ensure the transaction has already committed or rolled back beforehand; switching autocommit back to `true` while a transaction is open can cause the transaction to **implicitly commit** per the JDBC contract. When rollback or the connection encounters an unclear error, it is safer to discard an untrusted connection rather than continuing to share it with other requests.

## 6. Spring Managing Connections via Transaction Manager

In Spring, `JdbcTemplate` uses integrated resource management, and `DataSourceTransactionManager` or `JdbcTransactionManager` can bind a connection to the transaction on the executing thread.

~~~java
@Service
public class TransferService {
    private final JdbcTemplate jdbc;

    public TransferService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        int debited = jdbc.update(
            """
            UPDATE accounts
            SET balance = balance - ?
            WHERE id = ? AND balance >= ?
            """,
            amount, fromId, amount
        );
        if (debited != 1) {
            throw new IllegalStateException("Debit failed");
        }

        int credited = jdbc.update(
            "UPDATE accounts SET balance = balance + ? WHERE id = ?",
            amount, toId
        );
        if (credited != 1) {
            throw new IllegalStateException("Credit failed");
        }
    }
}
~~~

With the same `DataSource` and an appropriate transaction manager, `JdbcTemplate` operations participate in the same transaction. The framework is responsible for committing/rolling back and returning the connection when the transaction finishes. JDBC and `DataSource` configuration must be consistent; annotations on a service do not automatically combine two different `DataSource` instances into a single transaction.

**Inside a method using `@Transactional` and `JdbcTemplate`, do not manually call `DataSource.getConnection()` and close the handle.** Use `JdbcTemplate` or `DataSourceUtils` following Spring's mechanisms to join the managed transaction. Opening a raw connection directly from `DataSource` outside the transaction-aware mechanism easily causes SQL to run outside the intended transaction.

### 6.1. Key Points on Spring Transaction Boundaries

- A `@Transactional` method invoked through a proxy that starts a new transaction may borrow a connection when the framework starts the transaction or on the first actual SQL need, depending on the transaction manager and configuration. Do not infer borrow timing solely from annotation placement.
- Calling a method via `this.someMethod()` within the same bean can bypass the proxy, preventing declarative transactions from activating as intended.
- A method with `REQUIRED` propagation joining an existing transaction adopts the outer transaction's boundary; it does not commit or return the connection upon returning.
- `REQUIRES_NEW` may request another connection while the outer transaction still holds its connection. Under high concurrency, too small a pool can cause transactions to wait on each other.
- With JPA, `EntityManager` and the transaction manager also govern resources; entities lazy-loaded after the scope closes may fail or keep connection usage open longer if configured to keep sessions open.
- A transaction does not automatically share connections across thread/async boundaries; never pass a borrowed `Connection` to an `Executor` or `@Async`.

### 6.2. Distinguishing Transaction Scope from HTTP Request Scope

Example:

~~~text
POST /orders
  -> parse and validate input
  -> call @Transactional service
       -> borrow connection / transaction
       -> INSERT order + outbox
       -> COMMIT / ROLLBACK
       -> return connection
  -> build JSON response
  -> HTTP response
~~~

DB boundaries should be narrow enough not to hold connections while building responses, rendering pages, or calling external APIs. Yet they must be wide enough for changes that must succeed together to commit atomically.

Do not place `@Transactional` on a large controller containing file uploads, HTTP requests, and SQL statements without a specific business reason.

## 7. ResultSet, Streams, and Lazy Processing: Resources Live Longer Than You Think

A common bug is not forgetting an explicit `close`, but processing data **after** the scope holding the connection has ended.

### 7.1. Do Not Return JDBC-Dependent Streams Outside Scope

~~~java
// Bad idea: keeping ResultSet alive for caller to iterate later.
public Stream<Order> streamOrders() {
    // Returns a Stream whose reading depends on an open ResultSet/Connection.
    // Caller forgets to close Stream -> Connection may never be returned.
    // Repository scope closed -> Stream may fail during iteration.
}
~~~

A lazy `Stream` may only actually query/read data when the caller invokes `forEach()`, `collect()`, or `iterator()`. If a method opens a connection first and returns a stream, who closes it when the caller does not consume it completely, hits an exception, or aborts halfway?

The safest approach for moderately sized result sets is to materialize a list of DTOs inside the query scope:

~~~java
public List<OrderSummary> findRecentOrders(
        DataSource dataSource, long tenantId, int limit
) throws SQLException {
    String sql = """
        SELECT id, status, total_amount
        FROM orders
        WHERE tenant_id = ?
        ORDER BY created_at DESC, id DESC
        LIMIT ?
        """;

    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(sql)) {
        ps.setLong(1, tenantId);
        ps.setInt(2, limit);

        try (ResultSet rs = ps.executeQuery()) {
            List<OrderSummary> result = new ArrayList<>();
            while (rs.next()) {
                result.add(new OrderSummary(
                    rs.getLong("id"),
                    rs.getString("status"),
                    rs.getBigDecimal("total_amount")
                ));
            }
            return result;
        }
    }
}
~~~

For large result sets, do not load everything into memory. Instead, use **pagination/keyset pagination** or a callback API that runs the entire consumption loop **within the resource scope**. If a framework supports streaming, the contract must require the caller to close the `Stream` within an active transaction scope and never pass that `Stream` to another thread/request.

### 7.2. Server-Side Cursors, Fetch Size, and Transactions

Cursors and batched fetching reduce client memory usage, but they can **hold connections, transactions, or server-side resources** throughout reading. A program exporting millions of rows to CSV and writing directly over a slow network can hold a connection for minutes or hours.

With PostgreSQL JDBC, cursor/batch fetching capabilities depend on settings such as `fetchSize` and appropriate autocommit mode. Do not claim that merely calling `setFetchSize` guarantees the driver creates a server-side cursor in every scenario.

Instead of leaving a connection hanging during a CSV upload, you can process in bounded batches, persist checkpoints, and decouple reading the DB from streaming data over the network. Evaluate consistent snapshot requirements if a report must see all data at a single point in time.

### 7.3. Async, CompletableFuture, and Other Threads

Never pass a borrowed `Connection` or `ResultSet` to a `CompletableFuture` running on another thread and immediately return from the original thread. When the original scope ends, the handle may already be returned to the pool while the other thread is still using it, creating a dangerous race condition.

~~~java
// Wrong: async callback holds handle outside borrow scope.
try (Connection c = dataSource.getConnection()) {
    executor.submit(() -> queryUsing(c));
}
// This scope closes c while the task may still be running.
~~~

Background tasks should have their **own borrow scope** on their executing thread or receive already-materialized DTOs; if a transaction is needed, start it inside that task via a supported mechanism. Do not assume Spring thread-bound transactions automatically follow `@Async`.

## 8. Timeouts: Know What You Are Waiting For

The same "timeout" message can originate from many places. Misdiagnosing it leads to needlessly enlarging the pool or retrying when a transaction outcome is uncertain.

| Timeout type | What is waiting | Direction to handle |
|---|---|---|
| Pool acquisition timeout | Waiting for an idle connection from the pool | Check active, idle, pending, hold time, leaks, pool size |
| Connect timeout | Opening socket or handshake to DB | Check network, DNS, DB endpoint, authentication, connection limits |
| Query/statement timeout | A SQL statement running past deadline | Check plan, locks, data, indexes, and query duration |
| Lock timeout | Statement waiting too long for a lock | Look at long transactions, lock ordering, and contention |
| Transaction timeout | Entire transaction exceeding deadline | Shorten scope, decouple long tasks, handle rollback |
| Socket/read timeout | Waiting too long for a network response | Distinguish network error from DB having executed request |
| Request deadline | HTTP client stops waiting | Do not infer the JDBC transaction rolled back |
| Idle connection timeout | Connection unused for a period of time | Check pool configuration and network devices |

**Align deadlines across layers.** If an HTTP request expires in 2 seconds while a SQL statement is allowed to run for 60 seconds, the DB may continue processing after the client has given up. When an operation can write, the outcome from the client's perspective may be unclear; retries must ensure idempotency.

### 8.1. Query Timeout in JDBC

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(
         "SELECT id FROM orders WHERE tenant_id = ?")) {
    ps.setLong(1, tenantId);
    ps.setQueryTimeout(3); // Unit is seconds per JDBC API.

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            consumeId(rs.getLong(1));
        }
    }
}
~~~

`setQueryTimeout` asks the driver to enforce an execution limit on the statement where supported. It is **not a timeout for borrowing a connection from the pool**, does not guarantee the DB stops immediately the moment the client stops waiting, and does not determine the commit outcome of another transaction.

### 8.2. HikariCP: Illustrative Configuration Parameters

~~~java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(dbUser);
config.setPassword(dbPassword);

config.setMaximumPoolSize(20);
config.setConnectionTimeout(2_000); // Wait up to 2 seconds to borrow.
config.setPoolName("orders-pool");

HikariDataSource dataSource = new HikariDataSource(config);
~~~

This is a syntax example, **not a recommendation that every application should have 20 connections and a 2-second timeout**. Choose based on instance count, DB limits, work per transaction, and load levels. In real applications, manage the `HikariDataSource` lifecycle at the application/framework level; close the pool on shutdown per contract rather than creating a new pool per request.

Also understand `maxLifetime`, `keepaliveTime`, and `idleTimeout` per version/configuration; align `maxLifetime` with limits imposed by the DB or network devices instead of copying arbitrary values. Protect credentials via secret management systems rather than hard-coding in source.

## 9. Pool Size, Throughput, and Connection Hold Time

Pool size limits how many connections can be **borrowed concurrently** from one pool. It is not the number of HTTP requests allowed into the system, nor is it a target to keep fully utilized at all times.

If a request holds a connection long due to network waits, increasing pool size may just let more transactions hold resources simultaneously, increasing lock contention and pushing the DB toward its connection limit.

### 9.1. Factors Determining Pool Size

- Number of requests actually performing concurrent DB work.
- Duration each request holds a connection, including lock waits or running multiple queries.
- Number of application instances/workers, pools per instance, background jobs, and admin tool connections.
- DB `max_connections` limit, memory/CPU, and workloads across applications sharing the DB.
- Target latency and throughput, acceptable borrow wait time, and backpressure policies.

**Potential total connections** must be calculated across all instances along with other pools and other clients. Configuring 30 connections per instance does not mean the same thing when running 2 versus 50 instances.

### 9.2. Metrics to Monitor Together

| Metric | Question |
|---|---|
| Active / in-use connections | How many handles are currently borrowed? |
| Idle connections | Are connections available to serve requests? |
| Pending threads / waiters | How many requests are waiting to borrow? |
| Acquisition wait time p50/p95/p99 | How long is the wait before obtaining a connection? |
| Usage / hold time | How long is a handle held on average and at p95? |
| Connection creation / validation failures | Are there network, credential, or endpoint errors? |
| Timeout count | How often did the pool fail to respond within deadline? |
| DB active queries / lock waits | Are borrowed connections running SQL or just sitting idle/waiting? |
| DB transaction age | Are there forgotten or very long transactions? |
| Request latency and throughput | How is the real user experience affected? |

The same `active = maximumPoolSize` reading can have two different causes: the database is processing many necessary queries, or code is holding connections while idle. Cross-check running DB queries, lock waits, and hold times before changing configuration.

### 9.3. Signs of Pool Exhaustion

~~~text
08:12:01 API latency p95 increases
08:12:02 Pool active hits maximum, idle = 0
08:12:02 Pending threads increase
08:12:04 Many getConnection() timeouts
08:12:05 DB CPU remains low
~~~

This is a sign to investigate **connection hold time**, lock-waiting queries, non-DB work inside transactions, unclosed streaming operations, or resource leaks. Low DB CPU does not prove the database is healthy; sessions may be waiting on locks or network I/O.

A pool at high active counts is not necessarily a leak: slow transactions or load genuinely exceeding capacity can produce the same symptoms.

## 10. Session State and Returning Connections Safely

A `Connection` is not a stateless container. It can carry:

- `autocommit`, `readOnly`, and isolation level;
- current catalog/schema, network timeout, holdability;
- open or failed transaction state;
- DB session variables, user roles, `search_path`;
- temporary tables, server-side prepared statements, or advisory locks;
- cursors and dependent resources.

### 10.1. Avoiding State Leakage Between Borrowers

If tenant A's request alters `search_path` or session role to access another schema, a tenant B request borrowing the same physical connection later could face data and authorization risks if the state is not reset.

Design solutions should use explicit tenant predicates and clear DB permissions where appropriate. If an application uses session variables or role-based row security, it needs a reliable **per-transaction** state-setting and reset policy. Do not rely solely on `close()` automatically clearing every arbitrary `SET`.

In PostgreSQL, statements like `SET LOCAL` scoped to the current transaction can help narrow some settings, but you must clearly understand when the transaction starts and the parameter's semantics. Setting outside a transaction or on an indeterminate connection may not behave as intended.

### 10.2. Should a Connection Be Reused After a Severe Error?

Routine SQL errors do not always break the physical connection. However, lost sockets, protocol errors, DB restarts, or connections marked broken can render the handle invalid. Drivers and pools usually detect errors serious enough to discard the physical connection.

Applications should not keep a broken `Connection` in a field and retry indefinitely. Close the scope, let the pool validate/discard the handle, borrow a new connection in a new transaction, and retry only when business rules allow. Especially after a timeout during `COMMIT`, distinguish an **unknown transaction outcome** from an error that definitely rolled back.

### 10.3. Do Not Swallow Close, Rollback, or Reset Errors

~~~java
// Bad pattern that loses all root causes.
try {
    doSql();
} catch (Exception ignored) {
    // No logging or error propagation.
}
~~~

Cleanup errors can signal that the DB has lost connectivity or the session is no longer safe. Use suppressed exceptions, log with correlation IDs, and ensure credentials or SQL containing sensitive data are not leaked. Avoid logging passwords, connection strings with secrets, or full user payloads.

## 11. Diagnosing Leaks and Testing Lifecycle

A leak means a resource was borrowed and not returned per contract when work finished. However, a connection held long due to a slow query is not necessarily a leak. Distinguish them using borrow timestamps, return timestamps, and hold intent.

### 11.1. Testing Execution Paths

Using a real `DataSource`/pool in a test environment, test:

1. Query succeeds and reads the entire `ResultSet`.
2. Query returns zero rows and exits early.
3. SQL throws `SQLException`.
4. Row mapper throws `RuntimeException` midway through iterating `ResultSet`.
5. Second transaction step fails after the first write and must rollback.
6. A consumer/task is canceled mid-execution.
7. DB loses connection during query or commit.
8. Concurrent requests exceed pool size and must wait or time out.
9. Nested repository methods with Spring transactions; confirm transaction joining scope and return when the outer transaction ends.
10. A path using lazy streams or cursors cleans up properly even on early termination.

At quiescent points after tasks finish, verify pool active counts return to expected levels, no dangling transactions remain, and session state does not leak across borrowers. Avoid asserting the pool count is always `0` if frameworks or background workloads are still running; pick conditions appropriate for the test environment.

### 11.2. Leak Detection Is an Investigation Tool

Some pools feature warnings when a handle is held longer than a threshold. For example, HikariCP has `leakDetectionThreshold` to log diagnostic warnings. A legitimate slow request can also trigger a warning; **a leak warning alone does not prove `close` was forgotten**.

Setting the threshold too low floods logs with alerts from normal transactions. Analyze connection borrow stack traces, hold time metrics, and request/transaction timelines to pinpoint the cause.

### 11.3. Querying the Database to Find Long Transactions

In PostgreSQL, with appropriate read privileges, you can inspect active sessions:

~~~sql
SELECT pid,
       state,
       now() - xact_start AS transaction_age,
       wait_event_type,
       wait_event
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

Fields such as `state`, `xact_start`, and `wait_event` help locate sessions that are `idle in transaction` or waiting on locks. Do not assume the DB session count equals the active handles of a single pool, as other pools, workers, admin tools, and system connections also exist.

When inspecting query text in `pg_stat_activity` or SQL logs, enforce access control and mask sensitive data.

## 12. Case Study: Pool Exhaustion Despite Queries Averaging a Few Milliseconds

An order service has a pool of 15 connections. Each request does:

~~~text
getConnection()
  -> SELECT inventory (fast)
  -> call HTTP quoting service (sometimes waits several seconds)
  -> UPDATE order (fast)
  -> COMMIT
  -> close()
~~~

When the quoting provider slows down, multiple requests hold connections simultaneously, `active` hits 15, `pending` rises, and `getConnection()` on other requests times out. Looking solely at the "average SELECT duration" metric will not uncover the root cause.

**Analysis:** the entire HTTP call duration sits inside the connection ownership scope; if a transaction has started, it may also hold DB locks or snapshots. The pool is exhausted due to **hold time**, not necessarily slow SQL.

**Redesign:** fetch the quote before opening the transaction if business logic allows; verify version/price at commit time if needed to prevent stale data; keep the transaction strictly around SQL statements requiring atomicity. If external operations require asynchronous coordination, persist a `PENDING` state alongside an outbox and continue processing with idempotency and retry/reconciliation.

**Verification:** compare active/pending counts, p95 handle borrow and hold times, lock wait counts, throughput, and error rates after shortening the transaction. Do not treat raising the pool to 100 as a root-cause fix.

## 13. Review Questions

### A. try-with-resources and early return

A method opens `Connection`, `PreparedStatement`, and `ResultSet` using `try-with-resources`; after reading the first row, it returns a DTO.

**Question:** Is the connection returned? What if reading the first row throws a `RuntimeException`?

**Hint:** When exiting the `try` scope, Java closes resources in the reverse order of opening, regardless of return or exception. With a pool, closing the handle returns the connection or triggers pool eviction if invalid per policy.

### B. Repository closes connection passed by caller

A transaction service borrows a `Connection` and passes it to repositories A and B. A calls `connection.close()` before B runs.

**Question:** Where is the ownership bug?

**Hint:** The transaction service owns the connection; A should only close the `Statement`/`ResultSet` that A created. Closing a caller-passed connection can return the handle prematurely and break the transaction.

### C. Spring @Transactional and two DataSources

A service has `@Transactional`; repository A uses DataSource X via `JdbcTemplate`, while repository B manually opens a raw `Connection` from DataSource Y.

**Question:** Are both INSERTs guaranteed to commit/rollback together?

**Hint:** No. The annotation does not automatically create a shared transaction across two DataSources. You must understand the transaction manager and actual coordination mechanism; if consistency across two DBs is required, an appropriate distributed strategy is needed.

### D. Pool active always at max

DB CPU is low, pool active is at max, pending is rising, and SQL query logs are mostly fast.

**Question:** What should be checked before increasing the pool?

**Hint:** Connection hold time, network calls inside transactions, unclosed streams/cursors, lock waits, idle transactions, and hung requests; use metrics and traces instead of blindly increasing configuration limits.

### E. ResultSet returned outside method

A repository returns a `ResultSet` from `try-with-resources`, and the controller iterates over it to build JSON.

**Question:** Why does it fail even though the SQL executed successfully?

**Hint:** `ResultSet` depends on the already-closed statement and connection. Map to DTOs inside the scope or use a streaming API where the caller properly owns the lifecycle.

### F. Timeout during COMMIT

The app receives no response from `commit()` and catches a `SQLException`. Code re-invokes the entire transfer command with a new request ID.

**Question:** What is the risk?

**Hint:** Commit may have already completed on the DB while the ACK was lost. Retrying with a new ID can transfer funds twice. You need a stable idempotency key, DB constraints, and status reconciliation before retrying.

### G. Session state

Request A runs SQL `SET search_path`, then closes the handle. Request B borrows that same physical connection.

**Question:** Can B be guaranteed to receive the default `search_path`?

**Hint:** No. Pools usually reset tracked JDBC properties, but arbitrary SQL session changes are not always reset automatically. A clear policy for session/tenant state is required.

## 14. Checklist When Writing Data Access Code

- [ ] `DataSource`/pool has application-level lifecycle, not created per request.
- [ ] Connections are borrowed close to where needed and have a clear owner responsible for closing.
- [ ] `PreparedStatement` and `ResultSet` are closed on all success, error, and early-return paths.
- [ ] A repository receiving a `Connection` from a caller does not close the connection it does not own.
- [ ] JDBC-dependent `ResultSet`/`Stream` objects are not returned outside their live scope.
- [ ] `Connection` is not stored in singletons or shared arbitrarily across threads.
- [ ] SQL statements requiring atomicity run within the same transaction/connection or via an appropriate transaction manager.
- [ ] Transaction commit or rollback is handled before returning the handle to the pool.
- [ ] Uncertain COMMIT outcomes are reconciled; non-idempotent operations are not retried with a new ID.
- [ ] Connections are not held while waiting on HTTP, email, uploads, or prolonged non-transactional processing.
- [ ] Spring `@Transactional`, propagation, and `DataSource` truly match business boundaries.
- [ ] Session state and autocommit/isolation/role do not leak to the next borrower.
- [ ] Pool wait, query timeout, lock wait, and network timeout are clearly distinguished.
- [ ] Active, idle, pending, acquisition time, hold time, DB waits, and request p95 are monitored.
- [ ] Error paths, canceled streams, transaction rollbacks, and pool saturation are tested.

**Remember:** borrowing a connection means receiving the right to use a finite resource within **a specific scope**. Correct code closes the resources it creates, finishes transactions before returning the handle, and never relies on a connection after its scope closes. When using Spring or a pool, understand who owns the transaction and connection at each moment; proper lifecycle management ensures both data correctness and stability of the Java application.
