# Connection Lifecycle from Application to Data Store

## Learning Objectives

After this lesson, learners can:

1. Describe the steps from when a Java application requests a connection until the SQL statement is sent to the data store and resources are released.
2. Distinguish between a **physical connection**, a database **session**, and a **`Connection` object borrowed from a pool**.
3. Properly use `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and `try-with-resources` to avoid leaks.
4. Define transaction boundaries and respond appropriately to network errors, timeouts, rollbacks, or connection loss during commit.
5. Explain the impact of connection pools, concurrent requests, connection hold time, and database connection limits on performance.
6. Plan monitoring, testing, and protection of connection resources in real-world Java services.

This lesson belongs to the **Connections and Resources** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. For durable data persistence, understanding data models, schemas, queries, indexes, and transactions is essential; however, an application must also manage how it **enters** the data store and how it **returns** resources when errors occur. Connection handling directly relates to persistence boundaries in Java, isolation, concurrency control, error handling, security, backups, and performance optimization.

## 1. Which Resources Does a Request Pass Through?

Suppose a user opens the recent orders screen. An HTTP request enters a Java service, the service calls a repository, and the repository queries PostgreSQL and returns a list of orders.

~~~text
HTTP Client
    |
    v
Controller / Service (Java)
    |
    v
Repository / DAO
    |
    v
DataSource / connection pool
    |                 |
    | borrow Connection| manage physical connections
    v                 v
JDBC Connection --> JDBC driver
                         |
                         | socket / TLS / DB protocol
                         v
                 Database server
                session + transaction
                         |
                         v
                    SQL engine
                    buffer / index
                    storage
                         |
                         v
            ResultSet -> Java objects
                         |
                         v
                 Return Connection to pool
~~~

Resources have different lifetimes:

| Resource | Where is it created or obtained? | Intended lifetime |
| --- | --- | --- |
| `DataSource` | Configured at application startup | Usually shared across the service lifecycle |
| Physical connection to DB | Created by driver/pool when needed, including network protocol and session | Can persist across multiple requests |
| Borrowed `Connection` | `dataSource.getConnection()` | Only within the scope of the operation needing the DB |
| `PreparedStatement` | From a `Connection` | Within the scope of a query or query batch |
| `ResultSet` | From executing a statement | Until reading finishes and it is closed |
| Transaction | Opened and ended according to business boundaries | Short enough to protect changes requiring atomicity |
| Java result objects | Created when mapping data from `ResultSet` | Depends on processing needs; no need to hold the connection |

**One HTTP request does not equate to one new physical connection.** With a connection pool, hundreds of requests can take turns using a pre-created group of connections. Conversely, a single request may create multiple transactions and multiple connection borrows, depending on the design.

## 2. Physical Connection, Session, and Logical Connection

### 2.1. When Creating a New Physical Connection

In a typical JDBC configuration, the driver needs to establish communication with the database. The process may include:

1. Resolving the server host address, port, and database name; performing DNS resolution if needed.
2. Establishing the transport channel, usually TCP; some environments support Unix-domain sockets or other transports.
3. Negotiating TLS if enabled, including verifying certificates and hostnames according to configuration.
4. Performing the protocol handshake and account authentication.
5. The DBMS allocates a session or processing resources for the connection, initializing parameters such as time zone, schema, privileges, and transaction mode.

The exact steps and order depend on PostgreSQL, MySQL, SQL Server, the driver, and network infrastructure. **Creating a connection is not free**: it incurs network latency, CPU, memory, and server-side resources. This is why applications with significant traffic typically use a pool.

An established physical connection can be used for multiple consecutive transactions, but this **does not mean** transactions, snapshots, and locks from a previous request are allowed to persist into the next request. The pool must reset the session state to an appropriate level according to its contract; application code must also close resources and complete transactions properly.

### 2.2. What Happens When `getConnection()` Runs?

With `DriverManager.getConnection(...)`, the application typically asks the driver to establish a new connection. With a `DataSource` managed by a connection pool, `getConnection()` is typically an operation to **borrow (checkout)** a logical connection representing a usable physical connection.

If the pool has an idle connection, it can return it immediately. If no idle connection is available and the pool is still below its limit, the pool may create an additional physical connection. If the limit has been reached, the call usually must **wait** until a connection is returned, times out, or is canceled. The exact contract depends on the pool.

~~~text
                     getConnection()
                           |
                           v
                  +----------------+
                  | Does pool have |
                  | valid idle     |
                  | connection?    |
                  +-------+--------+
                      Yes |  No
                      |   | 
                      v   v
                   Borrow Can create more?
                      |       |         |
                      |      Yes        No
                      |       |         |
                      |       v         v
                      | Open physical Wait for connection
                      |       |         |
                      +-------+---------+
                              |
                              v
                       JDBC Connection
                              |
                    SQL / COMMIT / ROLLBACK
                              |
                              v
                      connection.close()
                              |
                              v
                  Return to pool or discard
                  if connection is broken
~~~

This diagram presents the intuition. Real-world pools also have validity checks, lifetime/idle limits, connection creation policies, circuit breakers, or other implementation details.

### 2.3. Does `close()` Close the Socket Immediately?

- **Non-pooled connection:** `Connection.close()` usually releases the physical connection and associated protocol resources.
- **Pooled connection:** `Connection.close()` usually closes the **logical handle** and returns the physical connection to the pool for other requests to borrow.

Therefore, even when using a pool, **you must always call `close()`**, preferably via `try-with-resources`. Not calling `close()` because you think "the pool will manage it automatically" is a common cause of pool exhaustion.

After returning the handle, do not reuse it. A closed `Connection` is not an object to store in a singleton service field and share across multiple requests.

## 3. Typical Lifecycle of a Read Operation

Take the orders table as an example:

~~~sql
CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    customer_id  BIGINT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_amount NUMERIC(14, 2) NOT NULL
);
~~~

A JDBC repository reads up to 50 recent orders:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderQueries {
    public record OrderRow(long id, BigDecimal amount, Instant createdAt) {}

    private final DataSource dataSource;

    public OrderQueries(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderRow> recentOrders(long tenantId, int requestedLimit)
            throws SQLException {

        int limit = Math.max(1, Math.min(requestedLimit, 50));
        String sql = """
            SELECT id, total_amount, created_at
            FROM orders
            WHERE tenant_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

        List<OrderRow> result = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, tenantId);
            statement.setInt(2, limit);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    result.add(new OrderRow(
                        rs.getLong("id"),
                        rs.getBigDecimal("total_amount"),
                        rs.getTimestamp("created_at").toInstant()));
                }
            }
        }
        return result;
    }
}
~~~

The example uses Java 17 and an externally configured `DataSource`. The `SELECT` statement returns a list **already materialized into Java objects** before closing the connection; the method does not attempt to keep the `ResultSet` alive outside the `try` scope.

We can trace the steps sequentially:

1. `getConnection()`: borrows a handle, possibly waiting if the pool is busy.
2. `prepareStatement(sql)`: creates the statement and corresponding resources; the degree of server-side preparation may depend on the driver/configuration.
3. `setLong`, `setInt`: safely binds parameters, avoiding SQL string concatenation from untrusted input.
4. `executeQuery()`: the driver sends the request to the DB; the DB parses, plans or uses an appropriate plan, executes, and returns data.
5. `ResultSet.next()`: fetches rows sequentially, possibly using buffering/fetching depending on driver mechanisms.
6. Exiting `try`: closes `ResultSet`, then `PreparedStatement` and `Connection` in the reverse order of creation.
7. In the pool, the connection is returned to serve other requests.

Closing `ResultSet` is important when the driver uses a cursor or holds server-side resources. `try-with-resources` also closes resources when a `SQLException` or an exception during data mapping occurs.

### 3.1. Why Not Return `ResultSet` Directly to the Controller?

`ResultSet` is tied to its statement and connection. When the connection or statement is closed, the result set may no longer be valid. Conversely, keeping the connection open for the controller to iterate slowly can cause a request to occupy a pool slot for a very long time.

In most paginated APIs, data should be converted into DTOs/records or appropriate objects **right at the persistence boundary**, and the connection closed afterward. For high-volume streaming, stream lifecycle, backpressure, and explicit resource-closing policies must be designed; do not treat it like reading a small list.

### 3.2. How Does `autoCommit` Affect Boundaries?

According to JDBC, a connection has an `autoCommit` mode. Many drivers/connections default to `true`, where each statement is automatically committed according to JDBC rules; for queries returning a `ResultSet`, when the statement is considered complete also depends on how the results are consumed and closed.

In a read-only example, there is no need to open a multi-statement transaction. If an operation consists of multiple steps that must read or modify data consistently, you need to **intentionally manage the transaction** via `setAutoCommit(false)` or a transaction manager.

## 4. Connection Lifecycle in a Write Transaction

Consider an order placement operation consisting of **deducting inventory and inserting an order**. Both SQL statements must commit or rollback together.

Prepare illustrative tables in a test database:

~~~sql
CREATE TABLE products (
    id      BIGINT PRIMARY KEY,
    stock   INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE purchase_orders (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id   BIGINT NOT NULL,
    request_key TEXT NOT NULL,
    product_id  BIGINT NOT NULL REFERENCES products(id),
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    UNIQUE (tenant_id, request_key)
);
~~~

Assume row `products(id = 101)` exists and has remaining stock. A method uses the **same Connection** for both SQL statements:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class PurchaseRepository {
    private final DataSource dataSource;

    public PurchaseRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean buy(
            long tenantId, String requestKey, long productId, int quantity)
            throws SQLException {

        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (requestKey == null || requestKey.isBlank()) {
            throw new IllegalArgumentException("Missing request key");
        }

        String reserveSql = """
            UPDATE products
            SET stock = stock - ?
            WHERE id = ? AND stock >= ?
            """;
        String insertSql = """
            INSERT INTO purchase_orders
                (tenant_id, request_key, product_id, quantity)
            VALUES (?, ?, ?, ?)
            """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int reserved;
                try (PreparedStatement reserve =
                             connection.prepareStatement(reserveSql)) {
                    reserve.setInt(1, quantity);
                    reserve.setLong(2, productId);
                    reserve.setInt(3, quantity);
                    reserved = reserve.executeUpdate();
                }

                if (reserved != 1) {
                    connection.rollback();
                    return false;
                }

                try (PreparedStatement insert =
                             connection.prepareStatement(insertSql)) {
                    insert.setLong(1, tenantId);
                    insert.setString(2, requestKey);
                    insert.setLong(3, productId);
                    insert.setInt(4, quantity);
                    insert.executeUpdate();
                }

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

The code is a minimal JDBC example on Java 17. `false` indicates insufficient stock or missing product; SQL errors, including duplicate `request_key`, **are propagated** for the business layer to handle, rather than being treated as out-of-stock. In this example, `request_key` helps detect duplicate requests, though a full idempotency protocol is not yet implemented.

**Key milestones:**

- Both `UPDATE` and `INSERT` must go through the **same connection, same transaction**.
- Do not confirm the business operation succeeded just because `executeUpdate()` did not throw an error; confirm only after `commit()` returns successfully.
- If stock is insufficient, `rollback()` actively ends the transaction; the connection must still be closed.
- If the INSERT statement fails, rollback to undo the stock deduction.
- If `commit()` throws an error due to network loss, rollback is merely a cleanup effort. **The client may not know whether the DB committed or not**; use `request_key` and look up the status using a new connection before retrying.
- If a transaction manager layer (Spring/JTA) is present, avoid manually calling `commit()` on a framework-managed connection unless that is the chosen contract.

The example does not perform automatic retries. Retrying an operation that has external side effects or may have already committed must be designed around idempotency and specific error codes.

### 4.1. What Happens to Connection State After a Transaction?

A connection carries session state, for example:

- `autoCommit`, isolation level, read-only mode.
- Current schema, client session variables, or session parameters.
- Open transactions, held locks, and transaction error state.
- Cursor resources, statements, and temporary objects depending on the DBMS.

A typical pool attempts to restore JDBC properties to their configured state before handing the connection to the next request. However, **do not assume the pool automatically knows about and resets every session change made by the application via arbitrary SQL**, such as changing search path, role, configuration variables, or creating temporary tables.

In PostgreSQL, `SET LOCAL` takes effect for the duration of the transaction; this option may be more suitable than session-level `SET` when a configuration only needs to exist within the transaction. With multi-tenant access, authorization must be enforced reliably at the appropriate layer, avoiding leaking the previous request's tenant state to the next request.

## 5. How Does a Connection Pool Operate?

A connection pool manages a set of reusable physical connections, typically including:

- A limit on the number of simultaneously open physical connections.
- Lists of idle and borrowed connections.
- Wait timeout for borrowing a connection.
- Checks for broken or expired connections.
- Policies for maximum lifetime, idle time, and new connection creation.
- Metrics on active, idle, pending connections, and wait times.

For example, a service using HikariCP has an illustrative configuration:

~~~properties
# The parameter names below are HikariCP configurations.
maximumPoolSize=12
minimumIdle=4
connectionTimeout=2000
idleTimeout=600000
maxLifetime=1800000
~~~

The values above are **examples only**, not a universal optimal configuration. `connectionTimeout` is in milliseconds in HikariCP and limits the time spent waiting to borrow a connection from the pool; `maxLifetime` sets the maximum lifetime of a connection per pool policy, not the timeout of a SQL statement. You should consult the actual library version and datasource configuration.

### 5.1. States to Distinguish

~~~text
Not yet created
    |
    | physical connection created successfully
    v
IDLE (free in pool)
    |
    | borrow
    v
ACTIVE (in use by request)
    |
    | commit/rollback + close handle
    v
IDLE
    |
    | exceeded lifetime / broken / pool closed
    v
EVICTED / CLOSED
~~~

If an ACTIVE connection suffers a network disconnect, the subsequent SQL operation or check may report an error; the pool must discard the broken connection and issue another connection on the next borrow according to its policy. **The pool does not automatically guarantee an in-progress transaction will continue on a new connection.** An incomplete transaction usually has to be handled again at the business layer.

### 5.2. "The Bigger the Pool, the Faster It Is" Is a Flawed Assumption

Suppose there are 8 service replicas, each configured with a maximum of 30 connections. This group alone **can create up to 240 DB connections**, not counting background jobs, migrations, monitoring tools, admin tools, and other services. If the database only permits a lower number of sessions or lacks sufficient CPU/RAM/IO to concurrently process that many queries, expanding the pool will make matters worse.

An initial estimation model based on **Little's Law**:

`Average busy connections ≈ DB operation rate (ops/sec) × average connection hold time (seconds)`

Illustrative example: 200 DB ops/s and each operation holds a connection for an average of 60 ms gives an average of about `200 × 0.06 = 12` busy connections. This is a **steady-state average**; you must consider bursts, hold-time distribution, p95/p99, wait time, and DB targets. Do not just take 12 and conclude a pool of 12 is definitely enough.

Connection hold time differs from the execution time of a single SQL statement: it also includes waiting intervals in Java, reading the result set, other operations inside the transaction, and lock wait time.

### 5.3. Distinguishing Pool Load from Database Load

| Symptom | Possible interpretation | Next checks |
| --- | --- | --- |
| Pending increases, active always hits max | No idle connections remaining | Check for connection leaks, long transactions, slow SQL, or an undersized pool |
| Low active, but slow API | Bottleneck may lie in another layer | Check network, Java CPU, cache, external service calls |
| Connections constantly recreated | Lifetime, network, DB restart, or authentication | Check pool logs, reset connections, and churn |
| Many DB sessions, but low throughput | Too many concurrent queries, lock/IO contention | Inspect `pg_stat_activity`, lock waits, CPU/IO |
| Pool reports timeout, but DB is not overloaded | Requests hold connections too long, pool exhaustion, or application deadlock | Measure borrow/hold time, stack traces, and transactions |
| DB reports "too many connections" | Total connections across applications exceed limit | Check total pools across all instances and reserve capacity for admin |

A pool is most effective when connections are **borrowed right when the DB is needed and returned early**. Holding a connection while waiting for an HTTP call to a payment service or sending an email can exhaust the pool even when SQL executes very quickly.

## 6. Different Types of Timeouts

A "timeout" error alone does not tell you which layer had the problem. You must clearly distinguish:

| Timeout type | Phase | Main consequence |
| --- | --- | --- |
| **Pool acquisition timeout** | Waiting for `getConnection()` when the pool has no idle connections | May not have sent any SQL to the DB yet |
| **Connect timeout** | Establishing a new network connection | Failed to complete handshake within allowed time |
| **Login/authentication timeout** | Authenticating or creating a DB session | Failed to establish session in time |
| **Socket/network read timeout** | Waiting for response bytes from server | State of the SQL/transaction may be unknown on the client |
| **Statement/query timeout** | Waiting for or executing a SQL statement | Driver/DB may request statement cancellation; verify transaction state |
| **Transaction timeout** | Duration of the entire transaction | Depends on transaction manager/DB; may rollback or error |
| **Idle-in-transaction timeout** | Session keeps transaction open without making progress | DB may terminate transaction/session to release resources |
| **Pool idle/lifetime** | Keeping connections idle or past max age | Pool evicts/replaces connections when appropriate |

Some specific configuration capabilities:

- JDBC has `Statement.setQueryTimeout(seconds)`, though effectiveness and cancellation mechanics depend on the driver/DBMS.
- HikariCP has `connectionTimeout` to limit **borrow** wait time, not as a substitute for SQL timeout.
- PostgreSQL supports `statement_timeout`, `lock_timeout`, and `idle_in_transaction_session_timeout` with distinct meanings.
- The PostgreSQL driver has options related to socket connect and read; check units and scope in the documentation for the driver version in use.

**Do not use a single long timeout across all layers.** For instance, an API with a 2-second target response time while the pool allows waiting 30 seconds for a connection is inconsistent. Conversely, setting SQL timeout too short can cause queries/transactions to fail frequently, generating retries and increasing load.

### 6.1. A Timeout Does Not Mean the Operation Definitely Did Not Happen

If a pool acquisition timeout occurs, the request likely never borrowed a connection and thus did not send SQL in that branch. If a **socket timeout occurs after sending UPDATE or COMMIT**, the server-side state cannot be inferred solely from the client-side exception.

With COMMIT, the response may be lost after the database has already committed. You need a business request identifier, unique constraints, and a way to look up status using a new connection. Do not retry an entire order-creation command with a new request key simply because of a `SQLException` or HTTP timeout.

## 7. Closing Resources Properly in Java

### 7.1. The `try-with-resources` Rule

The JDBC API provides `AutoCloseable` for `Connection`, `Statement`, and `ResultSet`. Use the pattern:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    // Set parameters and execute.
    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            // Map data to DTO or process results.
        }
    }
}
~~~

When exiting the block, resources are closed in the reverse order of opening. If an exception occurs in the main body and `close()` also throws an error, Java can attach the closing error as a **suppressed exception**; do not inspect only the final error message and miss the root cause.

### 7.2. A Common Anti-Pattern

~~~java
// Bad example: method creates a connection without closing it after reading.
Connection connection = dataSource.getConnection();
PreparedStatement statement = connection.prepareStatement(sql);
ResultSet rs = statement.executeQuery();
return rs; // Resources remain open with an unclear lifecycle.
~~~

If many requests repeat this, the number of borrowed connections grows; eventually, the pool may run out of free slots. Some pools have leak detection based on connection hold time, but **leak detection is an observation tool**, not a replacement for closing resources.

Similarly, do not store `Connection`, `PreparedStatement`, or `ResultSet` as mutable fields in a singleton service and use them from multiple threads. In most designs, share the **`DataSource`**, while connections and statements have lifecycles scoped to a single task/transaction; do not assume JDBC objects are safe for concurrent multi-threaded use.

### 7.3. Reading Large Data Volumes and Cursors

Reading one million rows into a `List` can bloat the heap and hold the connection for a very long time. If using streaming or cursors:

- Configure a fetch size appropriate for the driver and workload.
- Ensure the stream/cursor can be closed if the client disconnects or processing throws an error.
- Limit transaction duration and avoid holding a pool slot when the consumer processes slowly.
- With PostgreSQL JDBC, streaming using a server-side cursor often has specific requirements, where autocommit mode and fetch size can matter; consult the driver version's documentation.

A paginated API typically benefits from querying in small pages and mapping to DTOs; streaming suits batch jobs specifically designed around resource management and backpressure.

## 8. Connections, Transactions, and Frameworks

In Spring, `@Transactional` usually delegates opening/closing transactions to a transaction manager, which can bind a JDBC connection to the executing thread for the scope of the transaction.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void placeOrder(CreateOrderCommand command) {
        repository.reserveStock(command);
        repository.insertOrder(command);
    }
}
~~~

`OrderRepository` and `CreateOrderCommand` in the example are application classes not defined here. The snippet illustrates **declarative boundaries**, not a standalone runnable program. Both repository calls must actually participate in the same transaction manager and datasource to share a single transaction.

Key points to understand:

- In proxy-based Spring configurations, self-invocation (`this.method()`) typically bypasses the `@Transactional` interceptor.
- An exception occurring after a SQL statement does not automatically trigger a rollback if the transaction manager is not configured to roll back for that exception type; by default, Spring usually rolls back for unchecked exceptions, while checked exceptions have separate rules.
- Code **inside** a `@Transactional` method executes before the transaction manager actually commits. Do not emit "committed" messages to external systems if the commit has not finished yet.
- An ORM may defer SQL until `flush()` or commit; an entity in the persistence context does not prove data is durably saved.
- With a connection pool, closing the logical handle after the transaction typically returns it to the pool. Framework lifecycle management may mean you do not see direct `close()` calls in the service layer, but the resource release mechanism must still exist.

A transaction involving **two independent databases** does not automatically become atomic simply by being placed inside a single `@Transactional` method. You must check transaction manager scope and design cross-system consistency, such as outbox/saga or distributed transactions when truly appropriate.

## 9. Connection Errors and Intentional Recovery

### 9.1. Common Incidents

- **DB unavailable at startup:** the pool fails to create initial connections; startup policy fails fast or waits depending on configuration.
- **Network loss or partition:** sockets may reset or hang; an active connection can die after SQL has been sent.
- **Database restart/failover:** old sessions are no longer valid; the pool must discard broken connections and create new sessions to the right endpoint.
- **Expired or rotated credentials/tokens:** new connections fail authentication if the pool uses stale credentials.
- **Session closed by DB due to idle timeout:** the pool may hold handles to closed physical connections; appropriate validation/eviction is needed.
- **Too many connections:** the DB runs out of slots or resources to accept sessions; adding Java threads will not help.
- **Resource leak:** the application fails to return connections or statements, gradually exhausting the pool.
- **Transaction holding locks too long:** the database is still reachable, but SQL statements wait on locks; this can look like a "frozen DB."

### 9.2. Handling Procedure by Failure Point

| Failure point | What to do | What cannot be inferred |
| --- | --- | --- |
| Unable to borrow connection | Check pool metrics, limits, and DB health; return retryable error at request layer | Cannot conclude a specific query is slow |
| New connection fails | Check DNS, network, TLS, authentication, DB limits, and failover | Do not assume it is caused by bad SQL |
| SQL error before COMMIT | Rollback transaction when possible, close resources; inspect error code and constraints | Do not assume every error is transient |
| COMMIT loses response | Look up idempotency key/status using a new connection, then decide whether to retry | Cannot be sure it rolled back |
| Broken pooled connection | Let pool discard and recreate connection per policy | Cannot "resume" the old transaction on a new socket |
| API client timeout | Distinguish request, pool, SQL, and network timeouts | Cannot be sure backend is no longer processing |

When retrying, you need **attempt limits, backoff, error classification, and idempotency**. A transaction failing due to deadlock or serialization conflict may be reasonable to retry in full, provided all side effects are designed to be safe when repeated. Unique constraint or permission errors are generally not fixed by infinite retries.

### 9.3. Failover and Database Endpoints

After failover, a DB hostname or proxy may point to a new primary. Pools still holding connections to the old primary must detect errors, discard broken connections, and establish new sessions. DNS TTL, proxies, drivers, replication status, and how to ensure **no writes hit a read-only node** must all be verified against the real architecture.

A new connection working after failover **does not mean** an open transaction prior to failover committed. If the client sent COMMIT and did not receive a response, the verification procedure on the new data must still be executed.

## 10. Security and Tenant Isolation from Connection Opening

Database connections often carry credentials and access privileges to critical data. Security must be handled right from `DataSource` configuration:

1. Retrieve passwords/tokens from a secret manager or secure configuration mechanism; avoid hard-coding in source code or exposing them in logs.
2. Enable transport encryption and appropriate **server certificate verification**; "having TLS" does not automatically mean the right endpoint was verified.
3. Grant least-privilege DB permissions per application role; separate migration privileges from normal runtime access where appropriate.
4. Enforce clear tenant authorization in the service/database. Sharing the same DB user across multiple tenants must never permit data leakage between them.
5. Exercise caution when changing `SET ROLE`, `search_path`, session variables, or tenant context on pooled connections; lifetime and complete resets must be managed.
6. When rotating credentials, design how new connections pick up credentials and how the pool drains old connections without excessive disruption.

Protect both SQL statements and telemetry data: logging full connection URLs with user/password, PII parameters, or statements containing sensitive data can become a security incident.

## 11. Observing Connection Lifecycle in a Running System

Measurements should be taken from both the application **and** DB sides to avoid one-sided conclusions:

| Location | Recommended metrics | Questions to answer |
| --- | --- | --- |
| Pool | Active, idle, pending, max | Are requests waiting to borrow connections? |
| Pool | Acquire time, hold time, timeouts | Is the bottleneck before SQL or inside transactions? |
| Driver/network | Connect/reset errors, TLS/auth errors, socket timeouts | Are physical connections stable? |
| Application | Request count, p95/p99 latency, exceptions by stage | Which APIs hold connections for a long time? |
| Database | Active/idle sessions, long-running transactions | Are transactions open without doing work? |
| Database | Lock waits, deadlocks, CPU, I/O, query duration | Are connections busy due to contention/slow SQL or resource shortage? |
| Database | Connections per application/user/host | Which instance is occupying an abnormal number of connections? |

In PostgreSQL, you can inspect session status:

~~~sql
SELECT application_name,
       state,
       COUNT(*) AS session_count
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state
ORDER BY application_name, state;
~~~

And detect transactions open for too long:

~~~sql
SELECT pid,
       application_name,
       state,
       now() - xact_start AS transaction_age,
       wait_event_type,
       wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Permission to view session details depends on DB roles and configuration. Use this data together with pool metrics to identify which requests hold connections, whether transactions are waiting on locks, and whether connection counts are growing abnormally.

Looking solely at PostgreSQL's `max_connections` is not enough to choose `maximumPoolSize`: you must reserve connections for administration, background jobs, migrations, and other services. You must also consider CPU, RAM, I/O capacity, query frequency, and query weight.

## 12. Testing Connection Lifecycle

A test environment with a real database and a small pool helps clearly reproduce common mistakes.

**Experiment A — connection leak:** configure a pool with a maximum of 2 connections. In a test run, hold two `Connection` instances without calling `close()`; the third request will wait or time out according to configuration. Then fix using `try-with-resources` and observe active counts return to normal. Do not run this experiment in production.

**Experiment B — failed transaction:** start a transaction, deduct stock, then attempt an INSERT violating a UNIQUE constraint to trigger an error. Verify rollback, initial stock restoration, and connection return to the pool. After a SQL error in PostgreSQL, a transaction may remain in an aborted state until rollback; the next request must not receive a session still in an error state.

**Experiment C — slow SQL with a small pool:** create slow DB work in a controlled test environment; measure active, pending, acquire timeout, and connection hold time. Distinguish "SQL keeping connections busy" from "pool lacking connections despite fast SQL."

**Experiment D — connection drop:** restart the test database or inject network errors using tools supported by the environment. Observe the pool discarding broken connections, recovery time, and errors returned to the application; do not assume incomplete transactions complete automatically.

**Experiment E — lost COMMIT response:** use a record with a unique `request_key` and simulate the client losing the response after sending commit. Verify how a new request queries status by key and avoids creating duplicate records; distinguish safe retries from resending a logical request with a different key.

A test running only multiple threads within one JVM is helpful, but it does not fully reflect multiple instances sharing the same database. When testing total pool limits, run multiple processes and measure session counts on the DB.

## 13. Pitfalls to Avoid

**"The pool automatically reclaims every connection, so closing isn't needed."** A pool generally cannot know precisely when an application has finished using an unclosed connection; it may log leak warnings, yet the risk of pool exhaustion remains.

**"`Connection.close()` means a new TCP connection must be opened on the next request."** With a pooled connection, close typically returns the handle to the pool; reusing physical connections is the core purpose.

**"Since it's `@Transactional`, two repositories definitely share the same connection."** You must verify they share the same transaction manager/datasource and that the call goes through the framework's transaction mechanism.

**"Increasing pool size will solve every timeout."** If the DB is bottlenecked on CPU, I/O, or locks, adding connections can increase contention and worsen p95/p99.

**"A timeout proves the write statement did not happen."** Especially when losing a COMMIT response, the client may not know the commit status; it must verify.

**"JDBC connections are safe to share in a singleton."** Do not assume `Connection`/`ResultSet` can be used concurrently by multiple threads; share `DataSource` and manage connections per operation.

**"Once finished reading from `ResultSet`, resources clean themselves up."** You must close the result set, statement, and connection per contract; do not rely on GC.

**"Idle connections consume no DB resources."** An idle session can still consume memory/slots; pool counts across all instances must be budgeted together.

## 14. Applied Exercises

**Exercise 1 — draw the lifecycle:** from an HTTP request to PostgreSQL, sketch the milestones: borrow connection, prepare/bind, execute, read `ResultSet`, close statement, close connection. Mark which step the pool might create a physical connection and which step only returns a logical connection.

**Exercise 2 — fix a leak:** a repository returns a `ResultSet` to a controller and does not close the `PreparedStatement`. Replace it with an API returning `List<OrderDto>` and use `try-with-resources`. Explain why this reduces connection hold time.

**Exercise 3 — choose pool size:** an application has 6 instances, each with a pool max of 20 connections; the same DB also reserves 30 connections for other work. Calculate the **projected maximum** usage (`6 × 20 + 30 = 150`), compare it with the DB budget, and propose acquire/hold measurements to decide the actual size. Do not pick the size based solely on HTTP thread count.

**Exercise 4 — handle timeouts:** request A fails before borrowing a connection, request B loses connection during COMMIT, and request C hits `statement_timeout`. For each case, state what can be known for certain and the next action; why shouldn't the exact same retry policy be used?

**Exercise 5 — multi-tenancy:** the first request runs `SET search_path` on a pooled connection and returns it to the pool; the next request comes from a different tenant. Analyze the risks if session state is not reset. Propose ways to scope session settings to the transaction or ensure pool reset mechanisms, combined with access authorization checks.

## Key Takeaways

**The connection lifecycle is not just opening a socket and sending SQL.** It includes DB session setup, borrowing and returning connections, creating and closing statements/result sets, transaction boundaries, timeouts, broken connection validation, access permissions, and resource observability. In Java, share `DataSource`, manage `Connection` per unit of work, use `try-with-resources`, and only confirm business outcomes after an appropriate commit boundary.

Connection pools reduce connection establishment overhead, but they also impose resource limits that must be measured and protected. A good pool does not replace correct SQL, short transactions, concurrency control, idempotency, or failover handling; together, those pieces form a persistence layer that is both correct and operationally stable.
