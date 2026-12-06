# Role of `DataSource` and Connection Allocation Mechanisms in JDBC

## 1. Why Does a JDBC Application Need a Connection Source?

A Java e-commerce application may receive hundreds of product-view and order-placement requests in the same time window. Each request needs to interact with a relational database to read products, check inventory, or save orders. To do that with **JDBC (Java Database Connectivity)**, the application needs a `java.sql.Connection` object.

If every querying location knew the URL, username, password, how to open connections, and timeout settings on its own, the codebase would become hard to maintain. Moreover, creating a new physical connection is usually expensive: establishing a network connection, authenticating, and initializing a session at the database management system. In high-request applications, repeatedly creating and destroying connections can cause bottlenecks and increase load on the database server.

**`javax.sql.DataSource` is the standard JDBC interface representing a connection provider.** Business code only needs to call `dataSource.getConnection()` to obtain a `Connection` and use standard JDBC APIs. Connection configuration, authentication, and allocation mechanics are encapsulated behind a `DataSource` implementation.

A point to remember from the start: **`DataSource` is not synonymous with a connection pool.** One `DataSource` implementation may create a new connection on every call; another may manage and reuse multiple connections through a pool.

## 2. Where Does `DataSource` Sit in JDBC Architecture?

```mermaid
flowchart LR
    A[Java Service or Repository] -->|getConnection| B[DataSource]
    B --> C[JDBC driver]
    C --> D[(Database Management System)]
    A -->|SQL via Connection| E[Connection]
    B -->|allocates| E
    E -.-> C
```

From the perspective of someone writing a service/repository, querying the database still revolves around `Connection`, `PreparedStatement`, `ResultSet`, and `SQLException`. The difference is **who provides the `Connection`**: code calling `DriverManager` directly, or a configured `DataSource` passed into the consuming component.

| Component | Function | What Not to Confuse |
| --- | --- | --- |
| `DriverManager` (`java.sql`) | Selects a matching JDBC driver by JDBC URL and creates a connection via `getConnection(...)`. | Does not provide a connection pool on its own. |
| `DataSource` (`javax.sql`) | Interface providing `Connection` to application code. | The interface itself does not mandate retaining or reusing connections. |
| JDBC driver | Implements actual communication with PostgreSQL, MySQL, SQL Server, or another DBMS. | A driver does not replace business logic or SQL that the application must write. |
| `Connection` (`java.sql`) | Represents a JDBC communication session for preparing SQL and controlling transactions. | Should not be treated as a global object shared across all threads. |
| Connection pool | Limits, manages, and reuses physical connections. | A feature of a pool manager/implementation, not a default guarantee of every `DataSource`. |

The package name `javax.sql` remains the standard JDBC API name even in modern Java versions; do not change it to `jakarta.sql` just because the application uses another Jakarta framework.

## 3. Common Types of `DataSource` Implementations

### 3.1. `DataSource` Creating Connections Directly

A simple implementation stores server, database, and credential settings. Each time `getConnection()` is called, it may ask the JDBC driver to open **a new physical connection**. When the application calls `close()`, that connection is normally closed for real.

For example, some JDBC drivers provide their own `DataSource` class for configuring connections. This approach can suit tests, command-line tools, or very small applications. However, merely replacing `DriverManager` with such a `DataSource` is **not enough** to eliminate connection-opening overhead in high-request systems.

### 3.2. `DataSource` Backed by a Connection Pool

A pool manages a set of open physical connections to the database. `getConnection()` gives application code a **logical connection handle** backed by an existing or newly created physical connection. When application code calls `close()`, the connection handle is closed and the physical connection is **usually returned to the pool** to be leased to another request, depending on the implementation's contract.

Libraries like HikariCP or pool managers inside application servers can provide this `DataSource` implementation. Through reuse, the application avoids repeating handshakes and authentication on every query.

```mermaid
flowchart TD
    R1[Request A] --> S[Pooled DataSource]
    R2[Request B] --> S
    R3[Request C] --> S
    S --> P{Connection pool}
    P --> K1[Physical connection 1]
    P --> K2[Physical connection 2]
    P --> K3[Physical connection 3]
    K1 --> DB[(Database)]
    K2 --> DB
    K3 --> DB
```

The diagram illustrates three connections, **not** a mandatory count. A pool may have fewer or more connections depending on configuration and actual load.

### 3.3. `DataSource` Managed by a Container or Framework

In enterprise applications, an application server or framework may initialize `DataSource` once at application startup, then pass that same provider to services/repositories. The application depends only on the `DataSource` interface, making it easy to change configuration and pool implementations.

In Java EE/Jakarta EE environments, you may encounter looking up a registered `DataSource` via JNDI, such as `java:comp/env/jdbc/AppDb`. JNDI names and lookup capabilities depend on container configuration; this is not a required initialization approach for standalone Java applications.

## 4. How Does a Pool Allocate Connections?

A typical pool allocation mechanism can be described by the following steps. **The exact algorithm depends on the pool library**, as the JDBC interface does not prescribe minimum connection counts, queuing policies, or wait timeouts.

1. A business component calls `dataSource.getConnection()`.
2. The pool looks for an idle, valid connection; if one exists, the pool **leases** that connection to the request.
3. If no idle connection is available and the configured limit has not been reached, the pool **may** open a new physical connection, complete authentication, and lease it.
4. If the limit has been reached and all connections are busy, the request typically **waits** for a connection to be returned within the allowed timeout.
5. If the wait times out or a connection cannot be created due to database/network/authentication errors, `getConnection()` may throw `SQLException` or an implementation-specific exception.
6. After use, business code calls `Connection.close()`. The pool reclaims the handle, performs any necessary checks or state resets, and returns the physical connection to the available list.

```mermaid
flowchart TD
    A[Call DataSource.getConnection] --> B{Valid idle connection available?}
    B -->|Yes| C[Lease Connection]
    B -->|No| D{Can open more?}
    D -->|Yes| E[Open physical connection]
    E --> C
    D -->|No| F[Wait for returned connection]
    F --> G{Connection available before timeout?}
    G -->|Yes| C
    G -->|No| H[Error or timeout]
    C --> I[Execute JDBC statements]
    I --> J[Close handle via close]
    J --> K[Return physical connection to pool]
```

The following concepts frequently appear in pool configuration:

| Property | Meaning |
| --- | --- |
| **Maximum pool size** | Maximum number of physical connections the pool is allowed to manage concurrently; limited by library configuration. |
| **Minimum idle** | Number of idle connections some pools try to maintain; not a universal JDBC parameter. |
| **Connection acquisition timeout** | Maximum time a request waits to borrow a connection from the pool. |
| **Idle timeout** | Condition/duration after which the pool may close idle physical connections to reduce resource usage. |
| **Maximum lifetime** | Maximum configured lifetime of a physical connection before the pool safely replaces it. |
| **Validation/health check** | Checks whether a connection is still usable, usually via driver/JDBC validation or a suitable query. |

Names and enforcement differ across pools. A pool may also pre-create connections, grow gradually with load, or shrink idle connections. Do not assume a pool with max size 20 always keeps exactly 20 open physical connections.

## 5. Why Is `close()` Essential?

When receiving a `Connection` from `DataSource`, calling code must clearly understand **ownership and lifecycle**: whichever component borrows the connection must ensure it is returned when finished, unless a transaction manager/framework owns the lifecycle on its behalf.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findProductName(long productId) throws SQLException {
        String sql = "SELECT name FROM products WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, productId);

            try (ResultSet result = statement.executeQuery()) {
                if (result.next()) {
                    return Optional.ofNullable(result.getString("name"));
                }
                return Optional.empty();
            }
        }
    }
}
```

The snippet assumes the `products` table has `id` and `name` columns and `dataSource` is preconfigured. `PreparedStatement` binds `productId` safely; `ResultSet` iterates SQL results. The **try-with-resources** blocks close the result set, statement, and connection even if `SQLException` occurs.

In particular, a `return` inside `try` still causes resources to be closed before the method exits. With a pooled `DataSource`, this usually means **returning the connection for another request to use**, preventing pool exhaustion from forgotten handles.

Never write a method that repeatedly calls `dataSource.getConnection()` without closing the connection. Even though the program has no syntax or SQL errors, the number of borrowed connections will grow; eventually new requests wait and time out. This phenomenon is commonly called a **connection leak**.

## 6. Configuring a Concrete Connection Pool

The example below uses **HikariCP** to illustrate a pooled `DataSource` implementation. HikariCP is an add-on library, **not built into the JDBC API**. To run it, the project needs the HikariCP dependency and the JDBC driver matching the database, such as the PostgreSQL driver. URL, user, and password are read from environment variables to avoid placing real passwords in source code.

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class PoolBootstrap {
    public static void main(String[] args) throws SQLException {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(requiredEnv("DB_URL"));
        config.setUsername(requiredEnv("DB_USER"));
        config.setPassword(requiredEnv("DB_PASSWORD"));

        config.setMaximumPoolSize(10);
        config.setMinimumIdle(2);
        config.setConnectionTimeout(5_000); // milliseconds
        config.setPoolName("shop-pool");

        // Command-line app illustration: close pool when program finishes.
        try (HikariDataSource dataSource = new HikariDataSource(config)) {
            ProductRepository repository = new ProductRepository(dataSource);
            System.out.println(repository.findProductName(1L)
                    .orElse("Product not found"));
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable " + key);
        }
        return value;
    }
}
```

With PostgreSQL running locally, `DB_URL` might look like `jdbc:postgresql://localhost:5432/shop_db`. Adjust the example to match your actual database name, schema, and connection settings. The values `10`, `2`, and `5_000` only demonstrate configuration syntax, **not default recommendations** for every system.

In long-running server applications, the pool is normally created **once at startup** and used across many requests; the framework/container manages closing the pool at shutdown. Creating `new HikariDataSource(...)` inside *each* request and closing it immediately throws away most benefits of reuse.

The `ProductRepository` class in the example only knows the `DataSource` type, not whether it is provided by HikariCP or another implementation. That is an architectural advantage: changing how connections are supplied without rewriting query code.

## 7. Distinguishing Logical and Physical Connections

Suppose a pool has at most three physical connections to the database:

| Time | Request A | Request B | Pool State |
| --- | --- | --- | --- |
| `t1` | `getConnection()` | | Borrows physical connection #1. |
| `t2` | Querying | `getConnection()` | B borrows physical connection #2. |
| `t3` | `close()` | Querying | Connection #1 is returned to pool. |
| `t4` | | `close()` | Connection #2 is returned to pool. |
| `t5` | Request C calls `getConnection()` | | C may be issued connection #1 or #2. |

In the pool model, each `getConnection()` call may return **a different logical wrapper/handle**, even though the underlying physical connection was used by a previous request. Do not rely on `==` between two `Connection` objects to infer whether they share a database session.

When returning a connection to the pool, the pool implementation usually handles certain states like `autoCommit`, read-only, or transaction isolation according to its policy. However, **do not hand back an open transaction to the pool or rely on the pool automatically rolling back every change**. Business code must explicitly `commit()` or `rollback()` and close the connection on time.

Certain DBMS-specific session states, temporary tables, or session configuration variables may have their own lifetime rules. If the application alters such state, have a strategy to reset it before the connection serves another request or use pool/framework features that guarantee cleanup.

## 8. `DataSource` and Transaction Boundaries

A pool **issues and reclaims connections**; it does not decide which steps form a business transaction. With direct JDBC, `Connection` manages transactions using `setAutoCommit`, `commit`, and `rollback`.

The example below updates inventory and writes an order line in a single transaction. Assume tables `products(id, stock)` and `order_lines(order_id, product_id, quantity)` exist with valid constraints:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderService {
    private final DataSource dataSource;

    public OrderService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void reserve(long orderId, long productId, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        String decrease = "UPDATE products SET stock = stock - ? "
                        + "WHERE id = ? AND stock >= ?";
        String addLine = "INSERT INTO order_lines "
                       + "(order_id, product_id, quantity) VALUES (?, ?, ?)";

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try (PreparedStatement stock = connection.prepareStatement(decrease);
                 PreparedStatement line = connection.prepareStatement(addLine)) {

                stock.setInt(1, quantity);
                stock.setLong(2, productId);
                stock.setInt(3, quantity);
                if (stock.executeUpdate() != 1) {
                    throw new SQLException("Product not found or out of stock");
                }

                line.setLong(1, orderId);
                line.setLong(2, productId);
                line.setInt(3, quantity);
                if (line.executeUpdate() != 1) {
                    throw new SQLException("Failed to insert order line");
                }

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
}
```

All statements use **the same `Connection`**. If reducing stock succeeds but saving the order line fails, `rollback()` cancels the uncommitted stock reduction. On success, `commit()` confirms both changes. Then `close()` returns the connection to the pool.

If each statement called `dataSource.getConnection()` separately and ran on two different connections, you cannot assume `commit()` on the first connection covers the statement on the second connection. That is why steps belonging to the same direct JDBC transaction must share a connection, unless a framework/transaction manager coordinates them separately.

With a framework managing transactions (such as a transaction-managed service method), obtaining and returning connections may be handled by the framework. In that case, use the data access mechanism integrated with the framework's transaction manager; **do not open an independent connection on your own and expect it to join the managed transaction**.

## 9. Share `DataSource`, Do Not Arbitrarily Share `Connection`

A useful architectural rule:

> A properly configured `DataSource` is shared across components; each unit of work borrows a `Connection` when needed and returns it as soon as possible.

A `DataSource` implementation meant for concurrent environments is normally designed so multiple threads can call `getConnection()` simultaneously. This does **not** make a `Connection` object a resource to share across multiple requests/threads. `Connection` holds transaction state, `autoCommit`, isolation, and related statements. Sharing one connection across requests can cause one request's transactions and results to interfere with another's.

```java
// Appropriate: each call acquires and closes Connection within the scope of work.
public void handleRequest(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        // Query / update within the scope of this request or transaction.
    }
}

// Avoid: a shared Connection field used by all threads/requests.
// private static Connection sharedConnection;
```

The longer a connection is held, the less capacity the pool has to serve other requests. Avoid borrowing a connection before waiting for user input, calling a slow unnecessary API, or performing lengthy CPU processing that does not use the database.

## 10. When Does a Pool Run Out of Connections, and How Should You Handle It?

Suppose a pool lends at most 10 connections, and all 10 are currently in use. The 11th request must wait for another request to call `close()`. If no one returns a connection before the configured timeout, the 11th request receives an allocation error or timeout.

Common causes include:

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Borrowed connection count keeps climbing | Code forgot `close()` on error branches or rare flows. | Check `try-with-resources`, telemetry, and pool leak detection. |
| Connection wait time spikes at peak hours | Concurrency exceeds pool/database capacity or queries hold connections too long. | Measure connection hold time, slow queries, request rate, pool active/idle/waiting counts. |
| Many connections available but DB is still slow | Database overloaded on CPU, I/O, locks, or too many concurrent connections. | Check query plans, lock waits, DB connection limits, and server metrics. |
| `getConnection()` fails right away | Misconfigured URL, permissions, driver, or database down. | Check exception chain, network, certificates, and credentials; do not log passwords. |
| Random errors after idle periods | Physical connection severed by DB, middleware, or network while idle. | Verify infrastructure timeouts, validation, and pool lifetime policies. |

A larger pool **does not always make the application faster**. Each database connection consumes memory and session resources; many queries running concurrently can increase CPU, I/O, and lock contention. Size the pool based on concurrent requests **actively using the database**, transaction length, DBMS capacity, and total number of application instances.

For example, if you have 5 application instances, each configured with up to 20 connections, that application alone **could** demand up to 100 physical connections. You must also account for admin tools, other services, maintenance needs, and the database's `max_connections` or equivalent limit.

Useful operational metrics include **active** (currently lent), **idle** (free), and **pending/waiting** connection counts, acquisition time, connection hold time, and timeout rate. Specific metric names depend on the library. When hitting timeout errors, raising `maximumPoolSize` without understanding why connections are held too long may merely shift the bottleneck to the database.

## 11. Easily Confused Related JDBC APIs

The interface family in `javax.sql` has similar-looking names:

| API | Role |
| --- | --- |
| `DataSource` | The common API that **applications** call to obtain a `Connection`. |
| `ConnectionPoolDataSource` | Interface for a **pool manager**, capable of creating `PooledConnection`; ordinary applications do not need to call it directly. |
| `PooledConnection` | Represents a physical connection capable of firing events to a pool manager and providing logical connection handles. |
| `XADataSource` | Source supporting obtaining `XAConnection` in distributed transaction models when supported by environment/driver. |

Do not assume that implementing `DataSource` automatically supports XA transactions, or that developers must manipulate `PooledConnection` themselves to use a pool. In ordinary JDBC applications, business code only needs to depend on `DataSource` and `Connection`; pool management is the responsibility of the pool library/host container.

`DataSource` is not an ORM tool either. It provides access to connections; converting `ResultSet` into domain objects, building SQL, optimizing queries, controlling transactions, and safeguarding data still belong to the application's data access and business layers.

## 12. Design Scenario: From Prototype to High-Request Server

Consider two systems using the same `products` table:

- **One-off data import tool:** Can use `DriverManager` or a simple `DataSource` to open one connection, do the work, and close when finished. A connection pool may bring no meaningful benefit.
- **Concurrent e-commerce API:** Configure one pooled `DataSource` per application instance, inject it into repositories/services, borrow connections scoped tightly to SQL/transactions, and close immediately upon completion. Monitor connection wait rates and overall DBMS load.

Lifecycle diagram of a request using a pooled `DataSource`:

```mermaid
sequenceDiagram
    participant HTTP as HTTP Request
    participant REPO as Repository
    participant DS as DataSource/Pool
    participant DB as Database
    HTTP->>REPO: Request data
    REPO->>DS: getConnection()
    DS-->>REPO: Logical Connection
    REPO->>DB: PreparedStatement / SQL
    DB-->>REPO: ResultSet / update count
    REPO->>DS: Connection.close()
    Note over DS: Return physical connection to pool
    REPO-->>HTTP: Business result
```

In an application with a transaction manager, starting/ending transactions and closing connections may be coordinated by the framework outside the repository. The diagram above depicts a self-managed JDBC resource flow to highlight the principle clearly.

## 13. Practice and Self-Check Questions

### Practice Exercise

Suppose you need to write `CustomerRepository.findById(long id)` on a `customers(id, name, email)` table. Write a class receiving `DataSource` via constructor, using `PreparedStatement` with `WHERE id = ?`, returning `Optional<Customer>`, and properly closing `ResultSet`, `PreparedStatement`, and `Connection`. Next, try calling the method from multiple concurrent requests with a pooled `DataSource`: observe active/idle connection counts, wait times, and compare what happens in a test environment when one code branch intentionally forgets to close the connection.

Next, suppose the pool allows at most 5 connections and 8 requests simultaneously run slow queries. Predict which requests may have to wait, when timeouts occur, and why increasing the pool to 100 connections will not necessarily make the whole system faster.

### Self-Check Questions

1. **Are `DataSource` and a connection pool the same concept?** No. `DataSource` is an interface supplying `Connection`; a pool is a connection management/reuse mechanism that a `DataSource` implementation may provide.
2. **When does `Connection.close()` close the physical connection?** With a direct connection, usually when releasing the physical session. With a pool, usually it only ends the logical handle and returns the physical connection to the pool; details depend on the implementation.
3. **Why shouldn't a `Connection` be stored in a `static` field for multiple requests?** Because `Connection` carries transaction and session state; sharing it arbitrarily across threads/requests can cause conflicts and corrupt data.
4. **What happens if the pool reaches its limit and has no idle connections?** Callers may have to wait; if the allowed wait time expires, the allocation may fail with an exception.
5. **In a transaction with two SQL statements, should you call `dataSource.getConnection()` separately for each statement?** With direct JDBC transactions, no; you must use the same `Connection` so the two statements commit/rollback together.
6. **When a pool frequently times out, should you immediately raise the maximum connection count?** Not without evidence. First measure active/idle/waiting counts, slow queries, long-running transactions, leaks, and actual DBMS limits.

In JDBC architecture, `DataSource` clarifies **the connection allocation point**, while a connection pool clarifies **how physical connections are managed and reused**. Writing proper code means acquiring a `Connection` when needed, using it within appropriate transaction boundaries, closing resources reliably, and monitoring allocation capacity under concurrency.
