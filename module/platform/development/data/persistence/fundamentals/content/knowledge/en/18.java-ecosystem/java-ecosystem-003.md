# Responsibilities of the Driver, DataSource, and Connection Pool

When a Java application accesses PostgreSQL, three components usually appear side by side: the **JDBC driver**, **DataSource**, and **connection pool**. They are related, but they are not three names for the same thing. Misunderstanding them can cause an application to open hundreds of unnecessary network connections, accidentally close a connection belonging to a transaction, configure timeouts at the wrong layer, or let state from a previous request leak into the next.

This lesson belongs to the **Java Ecosystem** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module scope includes choosing data models, schemas, queries, indexes, transactions, concurrency control, connection error handling, security, backups, and performance tuning. This content explains how the three components cooperate to implement the **persistence boundary** in Java, illustrated via **JDBC, PostgreSQL, HikariCP, and Spring**. Configuration values shown are examples, not default recommendations for every environment or version.

## 1. Learning Objectives

After this lesson, learners can:

- Clearly explain the duties of a **JDBC driver**, the **javax.sql.DataSource** interface, and a **connection pool**.
- Trace the path from a repository call to a physical connection, the database protocol, and the returned result.
- Distinguish a **physical connection**, a **logical connection** borrowed from a pool, and a **transaction**.
- Use **try-with-resources** properly with JDBC and understand what **Connection.close()** means when pooling is active.
- Place commit/rollback boundaries at the application layer and avoid opening independent connections outside a Spring transaction.
- Identify where connection timeouts, connection acquisition waits, SQL timeouts, TLS security, and broken connection handling live.
- Size a pool based on workload and database limits, and use metrics to diagnose pool exhaustion.

## 2. The Big Picture: Three Layers, Three Responsibilities

~~~text
Application service / Repository
              |
              | DataSource.getConnection()
              v
     +-----------------------+
     | DataSource            |  Connection provisioning contract
     | (may use a pool)      |
     +-----------------------+
              |
              | Pool issues a logical connection if pooled
              v
     +-----------------------+
     | JDBC Connection       |  JDBC API: prepare, execute,
     | PreparedStatement     |  transaction, ResultSet
     +-----------------------+
              |
              v
     +-----------------------+
     | JDBC driver           |  Speaks DBMS protocol, converts
     | (e.g. pgJDBC)         |  types, receives results/errors
     +-----------------------+
              |
              | TCP/TLS + PostgreSQL protocol
              v
     +-----------------------+
     | Database server       |  SQL, locks, MVCC, WAL,
     | PostgreSQL            |  transactions, and data
     +-----------------------+
~~~

The diagram depicts **logical roles**, not a requirement that every box be a separate process or library. A pool may implement the DataSource interface itself while using a driver underneath. Without a pool, a DataSource can still open a new physical connection on each call.

| Component | Key Question | Duty |
| --- | --- | --- |
| **JDBC driver** | How does Java talk to the DBMS? | Implements connection protocol, executes commands via JDBC, translates data and errors |
| **DataSource** | Where does the app get a Connection? | Provides the interface to create/supply Connections and configure the connection source |
| **Connection pool** | How are Connections reused efficiently? | Manages a set of physical connections, lends/reclaims them, validates, and bounds resources |
| **Transaction manager** | Which changes commit/roll back together? | Coordinates transactions across participating resources; this is a separate role |
| **Database server** | Where are SQL and ACID enforced? | Manages data, locks, isolation, WAL, commits, and recovery |

Key takeaway: **DataSource is an interface; pooling is a capability of certain DataSource implementations; the driver is the DBMS communication layer**.

## 3. What Is the JDBC Driver Responsible For?

**JDBC (Java Database Connectivity)** defines standard APIs in **java.sql** and **javax.sql**. A **JDBC driver** for a specific DBMS implements the bridge between those APIs and the storage engine's protocol and semantics.

With PostgreSQL, the **pgJDBC** library lets Java code use objects such as **Connection**, **PreparedStatement**, **ResultSet**, and **DatabaseMetaData**. Typical driver responsibilities include:

1. **Establishing connections:** connecting to the server, performing handshake and authentication as configured; whether TLS is used depends on the driver, URL/properties, and server.
2. **Sending statements and parameters:** translating **prepareStatement(...)**, **setLong(...)**, and **executeQuery()** into PostgreSQL wire interactions.
3. **Data type mapping:** converting SQL types to Java types and back, such as **BIGINT → long**, **NUMERIC → BigDecimal**, and **TIMESTAMP** to corresponding temporal types.
4. **Returning results:** supplying a ResultSet and metadata for application code to read rows and columns.
5. **Surfacing errors:** turning server error responses and communication failures into **SQLException**s, possibly carrying **SQLSTATE**, vendor error codes, and exception chains.
6. **Connection control support:** forwarding **setAutoCommit**, **commit**, **rollback**, isolation, cancel, and JDBC properties as supported by the driver/DBMS.

Example using JDBC with a driver on the classpath:

~~~java
String sql = """
    SELECT id, total_amount
    FROM orders
    WHERE tenant_id = ? AND id = ?
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, tenantId);
    statement.setLong(2, orderId);

    try (ResultSet rs = statement.executeQuery()) {
        if (rs.next()) {
            long id = rs.getLong("id");
            java.math.BigDecimal amount =
                    rs.getBigDecimal("total_amount");
            // Use id and amount per business logic.
        }
    }
}
~~~

This code assumes **dataSource**, **tenantId**, and **orderId** are supplied by the application layer and the caller is authorized for that tenant. The driver sends SQL; the **database server** evaluates the WHERE clause, uses indexes, and handles locks and isolation.

### What the Driver Does Not Do

- The driver **does not decide** that a three-SQL use case must belong to one transaction. The application or transaction manager sets the boundary.
- The driver **does not guarantee** connections are reused across requests. That is the pool's job if one is used.
- The driver **does not fix** a query missing an index, SQL with a race condition, or a data model lacking a unique constraint.
- The driver **does not provide exactly-once** semantics if a client retries after a timeout.
- Nor does the driver make all DBMSs behave identically regarding SQL semantics or isolation levels; JDBC standardizes the interface, not all DBMS differences.

## 4. DataSource Is the Connection-Provisioning Contract

**javax.sql.DataSource** is a JDBC interface allowing code to request a **Connection** without knowing the URL, credentials, or creation mechanics directly:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

public final class CustomerDao {
    private final DataSource dataSource;

    public CustomerDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean connectionAvailable() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            return connection.isValid(2);
        }
    }
}
~~~

This demonstrates using the interface, **not a health check to call before every query**. Calling **isValid** proactively on each request adds extra round trips; pools and application health checks should be configured properly to avoid redundant probes.

Design benefits:

- **Decouples dependencies:** DAOs depend on DataSource instead of hardcoding **DriverManager.getConnection(...)**.
- **Swappable implementations:** the same DAO can use a simple DataSource in tests and a pooled one in production.
- **Centralized configuration:** URLs, credentials, TLS, pool policies, and metrics are managed at the application startup boundary.
- **Container/framework integration:** Spring injects DataSource via dependency injection; application servers can supply it via JNDI.
- **Testability:** a DataSource pointing to a test database can be injected without modifying business logic.

**DataSource does not imply pooling.** A basic DataSource may open a new physical connection on every call; one like **HikariDataSource** embeds a pool and returns managed connections. The interface name alone reveals nothing about **getConnection()** cost; verify the actual implementation.

### Where Does DriverManager Fit?

**java.sql.DriverManager** obtains a connection directly from a URL and registered driver:

~~~java
try (Connection connection = java.sql.DriverManager.getConnection(
        jdbcUrl, username, password)) {
    // Work with a JDBC connection.
}
~~~

This can be useful for short examples or small CLI utilities, but **every getConnection call typically establishes a fresh connection** without a management layer. For multi-request web services, use a **DataSource with centralized lifecycle management**, typically backed by a connection pool.

## 5. What Problem Does a Connection Pool Solve?

Opening a physical connection to PostgreSQL has real overhead: opening a socket, authenticating, initializing a session, and consuming server memory/resources. If hundreds of sequential requests each open and close their own physical connection, the application pays latency penalties and the database spends effort managing short-lived sessions.

A **connection pool** manages a set of reusable physical connections:

~~~text
                    HikariDataSource
                           |
           +---------------+---------------+
           |               |               |
   physical conn A  physical conn B  physical conn C
           |               |               |
           +---------------+---------------+
                           |
                  Borrow / release
                           |
                    Java request
                           |
                logical connection
~~~

In a pool like HikariCP, the application receives a **logical connection** (a wrapper/delegate around a managed connection). Calling **close()** on the logical connection:

1. Ends the application's lease on that connection.
2. Allows the pool to clean/reset modified state and verify reusability per the pool's design.
3. Typically **returns the physical connection to the pool** without closing the database socket.
4. If the connection is broken, expired, or the pool is shutting down, the pool may discard the physical connection and replace it when appropriate.

A typical pool also enforces a **maximum connection limit**, a waiting borrow queue, connection validation, lifecycle policies, metrics, and leak detection for long-held connections.

**Do not treat a pool as a SQL result cache.** A connection pool reuses connections; it does not cache SELECT results or turn a slow query into a fast one. Some drivers cache prepared statements per connection, which is a separate responsibility and configuration.

## 6. Lifecycle of a Connection: Physical vs. Logical

Two object layers must be distinguished:

| Concept | Lifecycle | Owner |
| --- | --- | --- |
| **Physical connection** | Can span many requests; tied to DB session/socket | Pool or connection-creating DataSource |
| **Logical/borrowed Connection** | Should live only for one unit of access/transaction | Borrowing code or transaction manager |
| **Statement/ResultSet** | Within the scope of query execution and result consumption | Code or framework creating them |
| **Transaction** | Starts, executes a group of operations, commits/rolls back | Service/transaction manager or manual JDBC code |

Flow of a request using a pool:

~~~text
Pool holds physical connection A
          |
Request #1 borrows A ----> runs SQL ----> closes logical connection
          |                                       |
          +---------------------------------------+
                    A returns to pool

Request #2 can borrow A later
~~~

The Java Connection object returned on the second borrow need not be the same Java instance as the first. **Never retain a logical connection after close()**, never reuse a PreparedStatement from a prior borrow, and never share one Connection across multiple threads executing concurrent transactions.

### Does the Pool Auto-Rollback If Code Forgets?

A quality pool tries to prevent unfinished transactions from being reused, yet **the application must still explicitly commit or roll back when managing transactions manually**. Never build business logic assuming **Connection.close()** will always choose the right rollback or know whether a use case succeeded or failed. When rollback fails due to a dropped connection, the connection may no longer be safe to reuse.

## 7. HikariCP Example: Configuring a Pooled DataSource

Assume the application has **HikariCP** and **PostgreSQL JDBC driver** dependencies compatible with its Java version. The snippet below initializes a pool for a small app, executes a SELECT, and closes the pool on exit:

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public final class DataSourceExample {
    public static void main(String[] args) throws Exception {
        HikariConfig config = new HikariConfig();

        // Example: DB_URL = jdbc:postgresql://db.example.internal:5432/app
        config.setJdbcUrl(System.getenv("DB_URL"));
        config.setUsername(System.getenv("DB_USER"));
        config.setPassword(System.getenv("DB_PASSWORD"));
        config.setMaximumPoolSize(10);
        config.setConnectionTimeout(2_000); // milliseconds: borrow wait.
        config.setPoolName("orders-db");

        // Here main owns the pool lifecycle.
        try (HikariDataSource dataSource = new HikariDataSource(config)) {
            String sql = "SELECT count(*) FROM orders";
            try (Connection connection = dataSource.getConnection();
                 PreparedStatement statement =
                         connection.prepareStatement(sql);
                 ResultSet rs = statement.executeQuery()) {
                rs.next();
                System.out.println("orders = " + rs.getLong(1));
            }
        }
    }
}
~~~

Key points in this example:

- Create **one HikariDataSource** for the application/data-source lifecycle; **never create a new pool per request**.
- HikariCP manages physical connections; the PostgreSQL JDBC driver handles connectivity and SQL wire protocol to PostgreSQL.
- **Connection.close()** inside try-with-resources returns the borrowed connection to the pool per HikariCP's mechanics.
- **HikariDataSource.close()** on shutdown closes the **pool itself**, unlike closing a borrowed connection.
- **connectionTimeout=2000** only bounds the wait time to borrow from the pool in HikariCP; it does not set a two-second timeout on each SELECT query.
- Reading credentials from environment variables illustrates not hardcoding passwords in source. In production, use proper secret management and TLS/authorization configuration; environment variables alone do not guarantee secrecy in every operating environment.

If any of the three environment variables is missing, initialization can fail; real applications should **validate configuration and fail startup safely** rather than proceeding with incomplete settings. In Spring Boot, typically let the framework manage the DataSource bean and close the pool at application shutdown rather than creating another manual pool.

## 8. Repositories Depend on DataSource Rather Than a Specific Pool

A DAO can accept DataSource via constructor injection:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderLookupDao {
    private final DataSource dataSource;

    public OrderLookupDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long tenantId, long orderId)
            throws SQLException {
        String sql = """
            SELECT 1 FROM orders
            WHERE tenant_id = ? AND id = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setLong(1, tenantId);
            statement.setLong(2, orderId);

            try (ResultSet rs = statement.executeQuery()) {
                return rs.next();
            }
        }
    }
}
~~~

The DAO does not need to import **HikariDataSource** or know how many connections the pool holds. That is the benefit of **depending on an abstraction**. Nor should it print credentials, spin up extra DataSources, or override application-wide retry policies.

However, **calling dataSource.getConnection() directly** inside each DAO fits standalone operations **not inside a framework-owned Spring transaction**. If multiple DAOs must join one Spring transaction, prefer **JdbcTemplate**, **DataSourceUtils**, or framework-aware transaction participation instead of each DAO grabbing its own connection and assuming they share a transaction.

## 9. Driver, DataSource, and Pool Do Not Decide Transaction Boundaries

An independent SQL statement may use auto-commit; a multi-step business workflow must use a transaction so all changes confirm together. This is decided by the **use-case designer**.

~~~text
Application service: PlaceOrder
       |
       +-- UPDATE inventory
       +-- INSERT orders
       +-- INSERT order_events
       |
       +-- COMMIT if all steps valid
       +-- ROLLBACK on error
~~~

### 9.1. Plain JDBC: One Connection per Transaction

Example using one connection to deduct stock and create an order:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderCommandDao {
    private final DataSource dataSource;

    public OrderCommandDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void placeOrder(
            long tenantId, long productId, long quantity
    ) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                String decrease = """
                    UPDATE inventory
                    SET available = available - ?
                    WHERE tenant_id = ? AND product_id = ?
                      AND available >= ?
                    """;
                try (PreparedStatement st =
                             connection.prepareStatement(decrease)) {
                    st.setLong(1, quantity);
                    st.setLong(2, tenantId);
                    st.setLong(3, productId);
                    st.setLong(4, quantity);
                    if (st.executeUpdate() != 1) {
                        throw new IllegalStateException("Insufficient stock");
                    }
                }

                String insert = """
                    INSERT INTO orders(tenant_id, product_id, quantity)
                    VALUES (?, ?, ?)
                    """;
                try (PreparedStatement st =
                             connection.prepareStatement(insert)) {
                    st.setLong(1, tenantId);
                    st.setLong(2, productId);
                    st.setLong(3, quantity);
                    st.executeUpdate();
                }

                connection.commit();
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

In this snippet:

1. The pool merely **lends a connection**; it has no idea what "placing an order" means.
2. Code explicitly calls **setAutoCommit(false)**, runs two SQL statements, and checks business conditions.
3. **commit()** confirms both steps together; on error, code attempts **rollback()**.
4. Once finished and closed, the pool may reuse the physical connection for another request.

This illustrates a transaction boundary rather than a complete order design. Real systems need tenant authorization, duplicate-request protection via a request ID, concurrency control, and proper business audit logging. **Two calls to placeOrder** can still create two orders if a caller retries after an uncertain commit outcome.

### 9.2. Why Not Blindly Re-enable Auto-Commit in finally?

Under the JDBC contract, changing auto-commit mode while a transaction is active can **commit that transaction**. Thus, if rollback fails and code immediately calls **setAutoCommit(true)**, it risks committing partial changes on a live connection. For a method-owned connection, end the transaction cleanly and **close** it; the pool/driver must handle discarding untrusted connections. For a connection owned by a transaction manager, **never change auto-commit or call commit/rollback** inside a DAO.

## 10. How Does Spring Manage Transactions?

In a typical Spring JDBC application:

~~~text
HTTP request
   |
Application service @Transactional
   |
Transaction manager starts transaction
   |
JdbcTemplate / Repository A ------+
JdbcTemplate / Repository B ------+--> Connection participates
JdbcTemplate / Repository C ------+    in the same transaction
   |
Transaction manager COMMIT / ROLLBACK
   |
Connection returned to pool
~~~

Service example:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryOrderService {
    private final JdbcTemplate jdbc;

    public InventoryOrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void reserve(long tenantId, long productId, long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        int changed = jdbc.update(
            """
            UPDATE inventory
            SET available = available - ?
            WHERE tenant_id = ? AND product_id = ?
              AND available >= ?
            """,
            quantity, tenantId, productId, quantity
        );
        if (changed != 1) {
            throw new IllegalStateException("Insufficient stock");
        }

        jdbc.update(
            """
            INSERT INTO orders(tenant_id, product_id, quantity)
            VALUES (?, ?, ?)
            """,
            tenantId, productId, quantity
        );
    }
}
~~~

Assuming **DataSourceTransactionManager/JdbcTransactionManager** or a compatible transaction manager is properly configured with the DataSource, **JdbcTemplate** joins the active transaction. Spring defaults to rolling back on **RuntimeException** and **Error**; rules for checked exceptions should be inspected and configured if required by business logic.

Distinguish clearly:

- **DataSource** supplies connections.
- **Connection pool** manages reuse and DB session limits.
- **JdbcTemplate** manages JDBC operations, parameter binding, and resource release within the Spring context.
- **Transaction manager** controls starting, binding resources to the transaction, committing, and rolling back.
- **@Transactional** takes effect only when calls pass through Spring's transaction interception. With standard proxies, internal calls via **this.reserve(...)** may bypass the interceptor.

If a DAO inside **@Transactional** directly calls **DriverManager.getConnection(...)** or grabs an uncoordinated connection from the pool, that work may run **outside the Spring transaction** and commit independently. That is a boundary error, not a driver bug.

### JPA/Hibernate and DataSource

JPA/Hibernate manages the EntityManager, persistence context, and dirty checking, yet still talks to the DB through the configured driver/connection. **JpaTransactionManager** or an equivalent transaction manager coordinates JPA resources. Never assume direct JDBC calls and EntityManagers from different DataSources automatically share one connection merely because they run inside an annotated method.

## 11. Which Layer Owns Each Timeout?

When a request times out, first identify whether it was waiting on **connection acquisition**, **socket connect**, **SQL execution**, or **transaction completion**.

| Limit | Typical Layer | Scope / Unit |
| --- | --- | --- |
| **HikariCP connectionTimeout** | Pool | Max wait time to borrow a connection from pool, **milliseconds** |
| **pgJDBC connectTimeout** | Driver | Socket connect operation limit per driver, usually **seconds** |
| **pgJDBC socketTimeout** | Driver/network | Socket read timeout, **seconds**; may impact connection usability |
| **Statement.setQueryTimeout(...)** | JDBC statement/driver | Statement execution timeout per JDBC contract, **seconds** |
| **PostgreSQL statement_timeout** | Database | Server-side statement time limit; duration config like **'2s'** |
| **PostgreSQL lock_timeout** | Database | Wait limit per lock acquisition attempt; not total query time |
| **Spring @Transactional(timeout = ...)** | Transaction manager | Timeout for new transactions per manager mechanism, **seconds** |

Examples:

~~~properties
# HikariCP: 1.5 seconds waiting to borrow a connection from the pool.
spring.datasource.hikari.connection-timeout=1500
spring.datasource.hikari.maximum-pool-size=10
~~~

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement st = c.prepareStatement(
             "SELECT count(*) FROM orders")) {
    st.setQueryTimeout(3); // Seconds; distinct from pool connectionTimeout.
    try (ResultSet rs = st.executeQuery()) {
        rs.next();
    }
}
~~~

In PostgreSQL:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '3s';
SET LOCAL lock_timeout = '500ms';

-- SQL statement may be canceled if corresponding limits are exceeded.
SELECT count(*) FROM orders;
COMMIT;
~~~

**SET LOCAL** applies only within the current transaction. This is usually safer than session-level **SET** when connections return to a pool; session-level settings made via SQL can persist for subsequent requests.

No single timeout parameter guarantees an entire HTTP request finishes on time: pool wait, SQL, Java logic, external API calls, and commit each take their own time. Design an end-to-end time budget and handle cancellation cleanup.

## 12. Pool Sizing: More Connections Is Not Always Faster

Suppose an application runs **8 instances**, each configured with **maximumPoolSize = 30**:

~~~text
Max from this application: 8 * 30 = 240 DB connections
~~~

If the database only allows 200 connections and other apps or admin processes also need access, this configuration risks exceeding the limit or increasing contention. Pool size must consider the **total across all instances**, not just one JVM.

A rough budget formula:

~~~text
Potential maximum total connections
  = sum(maximumPoolSize across all instances and services)
  + connections from batch/workers/BI/other

Goal: stay within the DB budget after reserving operational headroom.
~~~

This represents **potential capacity ceiling**, not that every pool always opens maximumPoolSize immediately. Actual open connections depend on pool settings, minimumIdle, load demand, and management policies.

### 12.1. Pool Too Small

- Requests wait to borrow connections, increasing **pending threads** and **acquisition latency**.
- **connection is not available** errors may occur when **connectionTimeout** is exceeded.
- If the database actually has spare capacity and queries are short, tuning the pool upward appropriately may improve throughput.

### 12.2. Pool Too Large

- The database must maintain extra sessions, memory, and concurrency structures.
- Many simultaneous transactions can heighten lock contention, I/O, and wait times.
- Slow queries do not speed up; they can overload the database and worsen p95/p99 latency.

### 12.3. Virtual Threads Do Not Create Physical Connections

Java virtual threads reduce the cost of managing many waiting tasks, yet **each blocking JDBC operation using a connection still needs an actual connection**. Having tens of thousands of virtual threads does not mean you can safely open tens of thousands of database sessions. The pool remains a critical resource boundary requiring backpressure.

**There is no single optimal pool size for every system.** Measure connection hold times, concurrent requests, throughput, lock waits, DB CPU/I/O, multi-instance counts, and operational headroom.

## 13. Distinguishing Connection Leaks from Legitimately Long-Held Connections

A borrowed connection that is **never returned** gradually drains the pool. Common bug:

~~~java
Connection c = dataSource.getConnection();
PreparedStatement st = c.prepareStatement("SELECT * FROM orders");
ResultSet rs = st.executeQuery();
// If code throws before closing c, the connection may stay held.
~~~

The fix is try-with-resources or letting the framework own resources within the proper scope.

However, a leak-detection warning **does not always prove code forgot close()**. A transaction can hold a connection legitimately yet for too long because of:

- Waiting on another transaction's lock.
- Calling an HTTP API inside the transaction.
- Streaming/reading a massive ResultSet with slow per-row processing.
- Waiting for user input or running lengthy CPU tasks between SQL statements.
- Opening a transaction and leaving it **idle in transaction**.

In HikariCP, **leakDetectionThreshold** logs warnings when a connection stays borrowed beyond the threshold; it is a **diagnostic tool**, does not fix logic, does not confirm a business bug, and can fire on valid long transactions.

### Large Streaming ResultSets Also Hold Resources

Even after the initial SQL completes, consuming a **streaming ResultSet** can hold the connection and transaction until fully read or the cursor/statement closes. With PostgreSQL JDBC, fetch size and auto-commit interact with server-side cursors. Do not assume setting **fetchSize** guarantees streaming in all situations; understand the driver, cursor, transaction, and timely resource closure.

## 14. Resetting Connection State Between Requests

Reusing physical connections is a major benefit of pooling, but requires ensuring **previous request state does not leak into new requests**. Attributes involved can include:

- **autoCommit**.
- **transaction isolation** and **readOnly**.
- **schema/catalog** and certain other JDBC properties.
- Session variables, database-side **SET** SQL, temporary tables, session-level advisory locks, or DBMS-specific settings.

Pools usually track and restore properties modified through **standard Connection APIs**. However, pools **do not necessarily detect every session change made via arbitrary SQL**, such as:

~~~sql
-- Can persist at session scope if not reset.
SET statement_timeout = '500ms';
SET search_path = some_schema;
~~~

If the connection is later borrowed by another request, these settings can cause unexpected behavior or, worse, break data access boundaries. Remedies:

1. Set default session policies in controlled configuration.
2. Prefer **SET LOCAL** inside a transaction for parameters needed only in one use case.
3. Let the transaction manager/pool manage the JDBC properties they understand.
4. If session state is unavoidable, implement a reliable reset mechanism before reuse.
5. Never rely on a session variable as a substitute for authentication/authorization; tenant policies must be designed and tested against state leakage.

In PostgreSQL, **SET LOCAL** is transaction-scoped; after commit/rollback, the local value expires. Do not set **SET LOCAL** expecting it to survive across a new transaction.

## 15. Broken Connections, SQLException, and Retries

Physical connections can break due to server restarts, proxy/network drops, socket timeouts, TLS changes, or DB session termination. The driver reports errors per JDBC; the pool needs to detect and replace unusable connections. The application must still decide **whether the business operation may retry**.

| Situation | Role of Each Layer |
| --- | --- |
| Pool fails to supply a connection before deadline | Pool reports acquisition timeout; application handles overload/backpressure |
| Driver fails to open socket | Driver reports connect failure; pool may retry creation per config |
| SQL canceled by statement timeout | DB/driver throws SQLException; transaction may need rollback |
| Connection drops mid-transaction | Driver reports connection failure; pool should not reuse broken connection |
| Connection drops right at COMMIT | Client **may not know** whether the server committed |
| Deadlock or serialization failure | DB aborts one transaction per rules; app may retry the entire transaction |

In PostgreSQL, common SQLSTATEs include **08xxx** (connection exception class), **40001** (serialization failure), **40P01** (deadlock detected), and **57014** (query canceled). Relying solely on SQLSTATE is insufficient to declare an error retryable; consider idempotency, transaction state, deadlines, and root cause.

### 15.1. Unknown Commit Outcome

A critical scenario:

~~~text
Java sends COMMIT --> DB commits successfully
                         |
                   response lost
                         |
Java sees SQLException / timeout
~~~

**Neither the driver nor the pool can guarantee this COMMIT did not happen.** If a service creates an order, deducts funds, or grants points and retries the full logic with a new request ID, it can apply the effect twice. Systems need **idempotency keys, unique constraints, and state reconciliation** on a new connection before safely retrying.

### 15.2. Never Treat a Dropped Connection as a "Guaranteed Rollback"

When a SQL statement errors inside a PostgreSQL transaction, the transaction normally must **ROLLBACK** before continuing. However, when the connection drops right at commit, the client may not know the outcome; a subsequent rollback attempt may fail or cannot undo an already completed commit. Record an **UNKNOWN** state if necessary and query business state rather than guessing.

## 16. Security: Driver and Pool Do Not Replace Data Policies

Security boundaries must be evaluated at every layer:

**Connections and authentication.** The driver uses supported credentials, auth methods, and TLS settings. When encryption and server verification are required, configure TLS with appropriate certificate/hostname verification; never assume an ordinary JDBC URL automatically validates DB server identity.

**Secret management.** Never hardcode passwords in source or logs. Use secret managers, access controls, and planned credential rotation. Connection pools may continue holding authenticated sessions after credentials rotate; have a strategy to refresh valid connections rather than just updating the config value.

**Least-privilege DB permissions.** Application accounts should hold only necessary permissions. A successful connection followed by querying an unauthorized table is an authorization failure to handle, not a pool bug.

**PreparedStatement.** Pass data values via bind variables; avoid concatenating user input into SQL strings. PreparedStatement does not sanitize dynamic SQL parts like arbitrarily interpolated table names, column names, or ORDER BY clauses; allowlist valid identifiers.

**Tenant boundaries.** Enforce tenant scoping in queries and verify caller authorization. When using Row Level Security or session variables, design against session state leaks when connections return to the pool.

**Logs and metrics.** Log exception types, SQLSTATE, connection borrow duration, and correlation IDs, while avoiding printing raw credentials, tokens, or sensitive data in SQL parameters.

## 17. Monitoring Pool and DB to Locate Bottlenecks

When an API slows down or runs out of connections, metrics tell far more than the final exception alone:

| Location | Metrics to Watch | Initial Interpretation |
| --- | --- | --- |
| **Pool** | Active connections | How many connections are currently borrowed |
| **Pool** | Idle connections | How many connections are ready to lend |
| **Pool** | Pending/waiting requests | How many requests are waiting for a connection |
| **Pool** | Acquisition timeout / wait duration | Whether there is overload or long-held connections |
| **Application** | Transaction duration | Whether use cases hold connections/locks too long |
| **JDBC/DB** | SQL latency, lock waits, cancellations | Slow queries from plans, locks, or I/O |
| **Database** | Session counts, states | Too many connections, idle-in-transaction, or lock waits |

### 17.1. PostgreSQL Diagnostic Query

Diagnostic example where monitoring privileges are available:

~~~sql
SELECT pid,
       application_name,
       state,
       wait_event_type,
       wait_event,
       now() - xact_start AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

Seeing many **idle** connections in PostgreSQL **does not prove a connection leak**: pools are built to keep idle physical sessions warm. Conversely, **idle in transaction** warrants investigation because the session holds an open transaction and potentially resources/locks. Visibility into other sessions' details depends on connection role privileges.

Important: **pg_stat_activity cannot see Java threads waiting inside the pool without a connection**. Metrics on both the app and DB sides are needed to pinpoint where the bottleneck lies.

### 17.2. Practical Diagnostic Workflow

1. Identify whether requests are stuck in **getConnection**, executing SQL, processing in Java, or committing.
2. Compare pool **active/idle/pending** counts against DB connections and configured limits.
3. Measure transaction duration; find use cases holding connections too long.
4. Check slow SQL, lock waits, idle transactions, and timeout spikes.
5. Check application instance counts, workers/batch jobs, and total connection budget.
6. Only then decide whether to tune SQL, shorten transactions, shed load, or adjust pool size.

Increasing the pool can help when the DB has spare capacity and request queuing stems from an undersized pool; however, if all connections are waiting on the same locked row, enlarging the pool can worsen contention.

## 18. Combining with Other Java Technologies

### 18.1. JdbcTemplate

**JdbcTemplate** still uses a JDBC driver and DataSource underneath. It cuts PreparedStatement/ResultSet boilerplate and coordinates resources with Spring's transaction manager. It **does not replace** a pool; applications should still configure an appropriate DataSource.

### 18.2. JPA/Hibernate

JPA/Hibernate adds entity abstractions, a persistence context, dirty checking, and ORM SQL generation. Yet talking to a relational DB still relies on the configured driver and connection provider. **The pool does not know which entities are dirty**; the ORM/transaction manager coordinates flush and commit. Closing a persistence context does not imply every transaction or physical connection shares the exact same lifecycle in all configurations.

### 18.3. JNDI / Managed DataSource

In an application server, a DataSource may be created and managed by the container, then obtained via JNDI or dependency injection. In that case the application does not close the global pool itself; it only releases resources within its own scope.

### 18.4. R2DBC

**R2DBC** is a **reactive/non-blocking** database access API/driver family, distinct from blocking JDBC. Applications using R2DBC have their own ConnectionFactory and pooling mechanisms. Never copy rules for **javax.sql.DataSource**, **java.sql.Connection**, or Spring JDBC thread-bound transactions directly onto R2DBC.

### 18.5. Read Replicas and Multiple Data Sources

An application may have a DataSource for primary and a DataSource for a read replica. Each source has its own connection policy, pool, and consistency characteristics. A transaction on the primary does not guarantee queries immediately see the latest commit on a replica; replication lag and routing policies must be handled intentionally.

## 19. Common Design Mistakes

| Mistake / Misconception | Consequence | Fix |
| --- | --- | --- |
| Assuming **DataSource = pool** everywhere | Using unpooled DataSource unaware of connect overhead | Check the actual DataSource implementation |
| Creating **HikariDataSource** per HTTP request | Creates many pools and physical connections, exhausting DB | Manage one pool per app/data-source lifecycle |
| Failing to close borrowed Connections | Pool runs dry, new requests time out | try-with-resources or transaction manager |
| Closing a framework-owned Connection manually | Interferes with transaction and resource lifecycle | Use JdbcTemplate/DataSourceUtils/repositories properly |
| Calling **DriverManager.getConnection** inside @Transactional | SQL runs on an independent connection and transaction | Participate in the transaction via Spring infrastructure |
| Thinking **Connection.close()** always closes the DB socket | Confusion over idle DB sessions remaining open | Distinguish logical close from physical close |
| Raising pool size to cure slow SQL or lock waits | Overloads DB, worsens contention | Measure wait events, SQL, and transaction duration |
| Confusing pool connectionTimeout with query timeout | Misconfigured layer; timeouts persist | Separate pool wait, connect, statement, and transaction timeouts |
| Running session-level SQL **SET** without resetting | Subsequent requests inherit prior session state | Use SET LOCAL or a reliable reset strategy |
| Sharing a JDBC Connection across multiple threads | Interleaved transactions/ResultSets unsafely | Scope each connection to one unit of work |
| Using auto-commit for two steps that must be atomic | First step commits even if second fails | Wrap the use case in a transaction |
| Treating COMMIT timeout as guaranteed rollback | Retries create duplicate orders/payments | Use idempotency keys and state reconciliation |
| Hardcoding credentials and disabling TLS verification | Risk of leaked secrets or connecting to rogue servers | Secret management, TLS, and proper privileges |
| Treating connection pool as a query cache | Ignores indexes, N+1, SQL plans, and data size | Optimize queries/ORM independently of the pool |

## 20. Applied Exercises

### Exercise 1. What Do the Three Layers Do?

An application uses **HikariDataSource** and the PostgreSQL JDBC driver. When code calls **dataSource.getConnection()**, which component is primarily responsible for lending an available connection, and which speaks the PostgreSQL protocol?

**Hint:** HikariCP manages the pool and issues logical connections; pgJDBC implements JDBC communication with PostgreSQL. DataSource is the contract HikariDataSource implements.

### Exercise 2. Why Do DB Sessions Remain After close()?

After an API calls **Connection.close()**, ops still sees **idle** sessions in **pg_stat_activity**. Did the code forget to close connections?

**Hint:** Not necessarily. With pooling, closing a logical connection returns the physical connection to the pool; physical sessions stay idle for reuse.

### Exercise 3. Two DAOs in One Transaction

A service uses **@Transactional**; DAO A uses **JdbcTemplate**, while DAO B calls **DriverManager.getConnection(...)** and executes an UPDATE. Are both UPDATEs guaranteed to commit/roll back together?

**Hint:** No. DAO B opens an independent connection and transaction outside Spring's context. Use resources participating in the same transaction manager or design boundaries intentionally.

### Exercise 4. Calculating a Pool Budget

A system runs 12 application instances, each allowing up to 25 connections. Additionally, batch workers may open 40 connections. What is the total potential connection count, and why shouldn't the DB max limit be set to that exact number?

**Hint:** **12 × 25 + 40 = 340** potential connections. Leave headroom for admin, monitoring, maintenance, other apps, and scaling; also verify the DB has enough resources to handle that concurrency.

### Exercise 5. Hikari connectionTimeout

A pool has 10 connections, all 10 currently borrowed. A new request waits on **getConnection()** and times out after 2 seconds. Will raising **Statement.setQueryTimeout** from 3 to 30 seconds directly help?

**Hint:** No. The request hasn't even received a connection to execute a statement. Raising query timeout may let other requests hold connections even longer. Investigate why the pool has no available connections.

### Exercise 6. Session State

One request runs **SET search_path = tenant_a** in SQL and returns the connection to the pool. The next request borrows the same physical connection. What is the risk?

**Hint:** Session state may persist if not reset; the next request's queries could run against an unexpected schema, risking wrong results or data leaks. Enforce tenant policies and reset session state properly; prefer transaction scope where appropriate.

### Exercise 7. Connection Dropped at COMMIT

Java sends COMMIT and catches a SQLException due to a closed socket. Can you assume the transaction rolled back and retry with a new order ID?

**Hint:** No. The DB may have committed and only the response was lost. Query status using the request ID/idempotency key to prevent double execution.

### Exercise 8. Virtual Threads

A service adopts virtual threads and concurrent requests grow, while the pool keeps maximumPoolSize=20. Should you automatically raise it to 2,000 connections to match the virtual threads?

**Hint:** No. Virtual threads lower thread overhead but do not add DB capacity. Measure connection hold times, throughput, and server capacity; apply backpressure and tune the pool empirically.

## 21. Java Persistence Layer Design Checklist

Before deploying a service to production, check:

1. **Driver:** right DBMS match, compatible Java/DB versions, clear URL, TLS, and connect timeout settings.
2. **DataSource:** created and lifecycle-managed in one place; DAOs depend on the interface rather than opening connections directly.
3. **Pool:** bounded, never instantiated per request, instrumented with active/idle/pending metrics, proper wait time and lifecycle policies.
4. **Resources:** Connection, Statement, ResultSet closed with clear ownership; streaming does not hold pool connections too long.
5. **Transactions:** multi-step use cases commit/roll back in the same context; never accidentally grab connections outside the transaction manager.
6. **Session state:** auto-commit/isolation/readOnly/schema and session SQL settings do not leak across requests.
7. **Security:** credentials protected, TLS verified as required, least DB privilege, tenant boundaries never relying on pool assumptions.
8. **Errors:** classify pool acquisition, connect, query, lock, transaction, and commit-unknown failures; retry only when safe.
9. **Capacity:** combined pools across all instances fit DB limits and capacity; measure before increasing connection counts.
10. **Observability:** correlate app metrics with database sessions, locks, and I/O.

## 22. Takeaways

The **driver** handles how Java talks to a DBMS. **DataSource** is the interface providing Connections to application code. The **connection pool** manages and reuses physical connections, typically exposed via a DataSource implementation. The **transaction manager** is a separate component coordinating which changes commit or roll back together. All four play clear roles, yet no layer substitutes for properly designed queries, data models, and business boundaries.

In Java applications, have repositories work through DataSource/appropriate abstractions, let the pool manage physical connection lifecycles, and let the service/transaction manager own transactions. Distinguish **logical close** from **physical close**, set timeouts at the proper layer, prevent session state leaks, and inspect DB capacity before enlarging a pool. When facing connection failures or ambiguous commit outcomes, rely on **idempotency and reconciliation** instead of expecting a driver or pool to guarantee safe retries automatically.
