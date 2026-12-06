# Choosing Connection Ownership and Lifespan

In **JDBC (Java Database Connectivity)**, `java.sql.Connection` is the object representing a logical session between Java code and a relational database. Through this object, the program creates SQL statements, reads results, adjusts transaction mode, calls `commit()` or `rollback()`, and finally releases resources. Therefore, when designing the data-access layer, two critical decisions are **who is responsible for closing the `Connection`** and **how long the connection is allowed to live**.

A common design mistake is letting multiple layers assume they own the connection: a repository closes the `Connection` passed in by a service, and the service keeps using it and hits a *connection is closed* error. The opposite mistake is equally dangerous: every layer assumes another layer will close it, leaving the connection unreturned to the pool. Both mistakes stem from lacking a clear ownership contract.

The goal of this lesson in the **Connection Management** chapter is to define boundaries for acquiring, using, transacting on, and returning connections so JDBC code works properly with a plain `DataSource`, a connection pool, or a transaction manager.

## 1. What Does "`Connection` Ownership" Mean?

Here, the **owner** is the component responsible for ending the use of the connection object given to application code. The owner must ensure `close()` is called at the right time, even when a query throws an error. A method that only **borrows** a `Connection` passed from outside may create and close its own `PreparedStatement`/`ResultSet`, but **must not close** that connection itself.

This differs from **physical connection ownership** and **transaction ownership**:

| Responsibility | Meaning | Who Usually Handles It? |
|---|---|---|
| **Logical connection allocation/reclamation** | Grants a `Connection` for a unit of work and reclaims it when done | Code calling `DataSource#getConnection()`, or managed by a framework/container |
| **Physical connection management** | Opens DBMS socket/session, checks broken connections, closes or reuses | JDBC driver, `DataSource`, or connection pool |
| **Transaction management** | Decides when to `commit()`/`rollback()` and the scope of SQL statements | Self-orchestrating Java code, framework transaction manager, or JTA coordinator |
| **Statement/result set management** | Closes resources created during SQL execution | The method that creates them, unless an API contract explicitly transfers ownership |

**Foundational rule:** *The component taking ownership must close the connection; a component receiving a connection for temporary use must not decide its lifecycle.* The term "ownership" here is an **application design convention**, not a property that the `Connection` type itself expresses in Java's type system.

### Example of Two Different API Contracts

```java
// Method acquires its own Connection: this method must close the Connection it acquired.
List<String> findActiveNames(DataSource dataSource) throws SQLException;

// Method is passed a Connection: the caller decides when to close the Connection.
List<String> findActiveNames(Connection connection) throws SQLException;
```

Both signatures are valid. The first contract is convenient for a standalone operation. The second contract suits cases where a service needs to coordinate **multiple repositories on the same connection and in the same transaction**. Problems arise when mixing both contracts without clearly specifying who closes.

## 2. Distinguishing Logical and Physical Lifespan

When an application uses a connection pool, two lifecycles must be separated:

```mermaid
sequenceDiagram
    participant Service as Java service
    participant Pool as JDBC connection pool
    participant DB as DBMS
    Note over Pool,DB: Physical connection may already be open beforehand
    Service->>Pool: dataSource.getConnection()
    Pool-->>Service: Borrowed logical Connection
    Service->>DB: Execute SQL via driver
    Service->>Pool: connection.close()
    Note over Service,Pool: End of logical usage lifecycle
    Pool-->>Pool: Return to pool / validate / reset state
    Note over Pool,DB: Physical session can continue living for reuse
```

- **Logical lifecycle:** begins when the application borrows a `Connection` and ends when the application closes/returns it; this scope should be short, covering strictly the operations that need to share the connection.
- **Physical lifecycle:** begins when the driver/pool establishes a session with the DBMS and can span multiple borrow–return cycles; the pool decides when to close the real session.

With an unpooled `DataSource`, `close()` typically closes the physical connection directly. With a pool, `close()` typically returns the logical connection to the pool. Therefore, **with or without a pool, code that borrowed a connection must still close it promptly**. Skipping `close()` out of fear of losing the physical connection misunderstands pooling and will exhaust the pool.

A `Connection` can also become invalid before closing due to timeouts, network issues, or server errors. A short-lived connection may still need to handle `SQLException`; even a large pool does not guarantee connections are always healthy.

## 3. Choosing the Owner Based on Work Boundaries

There is no single fixed lifespan that works for every method. The decision should start from **which unit of work needs to share the connection and transaction**.

| Situation | Reasonable Component to Manage Logical Connection | Recommended Lifespan |
|---|---|---|
| A standalone query in plain JDBC | Repository method borrows and closes itself | From query start until all results are read |
| A business operation with multiple SQL statements in one transaction | Service or transaction boundary above repositories | Across the SQL operations that must commit/rollback together |
| Framework-managed transactions, e.g., `@Transactional` with properly integrated JDBC | Transaction manager and corresponding JDBC infrastructure | Transaction scope defined by the framework |
| Processing a large batch of many independent transactions | One connection/transaction per unit or per appropriate batch | Do not hold the connection for the entire job if used only per batch |
| HTTP request handling | The layer actually working with the DB or transaction manager | Only the DB-interacting portion, usually not spanning external network/HTTP waits |
| Asynchronous worker or background task | Each task/batch borrows its own connection or receives one from framework | Scoped to the task/batch lifecycle; do not share a connection object from another thread |

A scope that is **too short** splits a business unit into multiple independent transactions. A scope that is **too long** keeps a connection busy while the application performs CPU work, waits on other APIs, or waits on users, increasing acquisition latency and risk of pool exhaustion.

## 4. Pattern A — Repository Owns the Connection for a Standalone Query

A repository executes a query, reads all needed data into Java values, and returns the result to the caller. It borrows and closes the connection right inside the method:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<String> findCustomerNames() throws SQLException {
        String sql = "SELECT full_name FROM customers ORDER BY id";
        List<String> names = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet rows = statement.executeQuery()) {

            while (rows.next()) {
                names.add(rows.getString("full_name"));
            }
        }
        return names;
    }
}
```

The example assumes `dataSource` is configured and the `customers` table exists. `try-with-resources` closes `ResultSet`, then `PreparedStatement`, and finally `Connection` in reverse order upon exiting the block. The `String` values have been copied into the `List`, so the result can be used after the JDBC resources close.

**Why not return `ResultSet` directly?** If the repository returns `ResultSet` after closing the connection, the caller has no basis to read from it. If the repository leaves the connection open for the caller to iterate, the ownership contract must be redesigned: the caller must receive an auto-closeable resource and clearly know to release the `ResultSet`, statement, and connection. When only a moderate list of data is needed, materializing data before returning is simpler and safer.

**Limitation of Pattern A:** if a service calls two repositories and each repository opens a new `Connection`, the two calls do not automatically belong to the same transaction. Pattern A fits standalone queries or cases where connections/transactions are already managed by another coordination mechanism.

## 5. Pattern B — Service Owns the Connection to Coordinate Multiple Repositories

Suppose you need to decrement inventory and insert an order record, both operations within the **same database** and required to succeed or abort together. The service layer is the natural place to hold the transaction boundary; repositories receive the `Connection` from the service and close only their own statements.

```mermaid
flowchart TB
    S[OrderService\ngetConnection + transaction owner] --> R1[InventoryRepository\nborrow Connection]
    S --> R2[OrderRepository\nborrow Connection]
    R1 --> C[(Same JDBC Connection)]
    R2 --> C
    S --> T[commit / rollback / close]
```

The illustrative code is split into two parts to clarify **who owns which object**.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class InventoryRepository {
    // Connection passed in by service: DO NOT close connection here.
    public void reserve(Connection connection, long productId, int quantity)
            throws SQLException {
        String sql = "UPDATE inventory SET available = available - ? "
                   + "WHERE product_id = ? AND available >= ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setInt(1, quantity);
            statement.setLong(2, productId);
            statement.setInt(3, quantity);
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Product not found or insufficient inventory");
            }
        }
    }
}

public final class OrderRepository {
    // Only closes the PreparedStatement created by this method.
    public void insert(Connection connection, long orderId, long productId,
                       int quantity) throws SQLException {
        String sql = "INSERT INTO orders(id, product_id, quantity) VALUES (?, ?, ?)";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);
            statement.setLong(2, productId);
            statement.setInt(3, quantity);
            statement.executeUpdate();
        }
    }
}
```

In the service, a single `Connection` is used for both repositories. The `placeOrder` method below illustrates local transaction management in JDBC; the code assumes tables and constraints are designed appropriately:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderService {
    private final DataSource dataSource;
    private final InventoryRepository inventory = new InventoryRepository();
    private final OrderRepository orders = new OrderRepository();

    public OrderService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void placeOrder(long orderId, long productId, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean previousAutoCommit = connection.getAutoCommit();
            connection.setAutoCommit(false);

            try {
                inventory.reserve(connection, productId, quantity);
                orders.insert(connection, orderId, productId, quantity);
                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                connection.setAutoCommit(previousAutoCommit);
            }
        }
    }
}
```

Responsibilities in the example are clearly divided:

1. **`OrderService`** borrows and owns the logical lifecycle of the `Connection`. It sets `autoCommit=false`, decides `commit()`/`rollback()`, and finally closes the connection.
2. **`InventoryRepository` and `OrderRepository`** only borrow the `Connection` and close each `PreparedStatement` they create. They do not open other connections, do not call `commit()`, and do not call `close()` on the connection received from the service.
3. **DBMS** executes the SQL statements within the same local transaction on one connection. When a statement fails before commit, the service requests a rollback so half of the changes are not confirmed.

The example focuses on **ownership and transaction boundaries**. For production applications, you must also reliably handle errors when restoring connection state: an exception in `finally` can mask the initial error, so a transaction helper should preserve the primary exception and record restoration failures as *suppressed exceptions*. You must also evaluate concurrent updates, deadlocks, safe retries, and cases where the network drops while the outcome of `commit()` is unknown. In systems that already have a framework transaction manager, it is usually better to delegate this to the transaction manager rather than writing it manually.

### Why Would `close()` in the Repository Break the Example?

If `InventoryRepository.reserve(...)` used:

```java
// WRONG: repository does not own the Connection provided by the service.
try (Connection borrowed = connection;
     PreparedStatement statement = borrowed.prepareStatement(sql)) {
    // ...
}
```

exiting the `try` block would close the connection that the service still needs to insert the order and commit. Even though the variable is named `borrowed`, `try-with-resources` still calls `close()`. The rule is **only place resources into `try-with-resources` that the current scope must close**.

## 6. When a Framework or Container Owns the Transaction

In Spring JDBC, Jakarta EE, or JTA environments, transaction boundaries are usually coordinated by a **transaction manager**. The application/service layer declares the transaction, while the framework binds the `Connection` to the current transaction context and manages allocation/release timing. With such configuration, responsibilities differ from plain JDBC:

| Deployment Style | Who Starts/Ends the Transaction? | What Should Repository Code Do? |
|---|---|---|
| Plain JDBC, standalone repository | Per method, usually auto-commit | Borrow/return connection itself; close its statements/result sets |
| Plain JDBC, service owns transaction | Service | Accept `Connection` passed by service; do not close the connection |
| Spring JDBC with `JdbcTemplate` and properly configured transaction manager | Transaction manager | Call `JdbcTemplate`; framework coordinates acquiring/returning the connection per transaction |
| JTA/container-managed transaction | Container/transaction manager | Acquire connection via properly configured managed source; let transaction infrastructure manage commit/rollback |

Conceptual Spring example (requiring the transaction manager and `JdbcTemplate` to participate in **the same properly configured DataSource**):

```java
@Transactional
public void placeOrder(long orderId, long productId, int quantity) {
    inventoryRepository.reserve(productId, quantity);
    orderRepository.insert(orderId, productId, quantity);
}
```

In this conceptual example, repositories use a transaction-aware connection-acquisition mechanism provided by the framework, such as `JdbcTemplate`. `@Transactional` **does not create transactions on its own without appropriate transaction infrastructure**, and two calls will not automatically share a transaction if each repository directly calls `DriverManager.getConnection(...)` or an unmanaged connection source.

Specifically, when using Spring transaction management, calling `dataSource.getConnection()` directly on a `DataSource` does **not necessarily** obtain the connection bound to the current transaction. With plain JDBC integrated into Spring, use `JdbcTemplate`, `DataSourceUtils`, or a transaction-aware wrapper per framework design. Never manually call `commit()` or `rollback()` on a connection controlled by a transaction manager.

With XA/JTA, the transaction manager coordinates resources participating in a global transaction. Even if the application calls `close()` on a logical handle from a managed source, it has no authority to terminate the global transaction itself. Exact rules on who closes the handle and when belong to the datasource/container contract; the key is **never mixing manual transaction management with container-managed mechanisms**.

## 7. Do Not Tie Connection Lifespan to Object Lifespan

A `Repository` can be reused across many requests, but **a `Connection` should not be held as a field living alongside the repository**:

```java
// Anti-pattern: a Connection living as long as the repository object.
public final class BadRepository {
    private final Connection connection;

    public BadRepository(DataSource dataSource) throws SQLException {
        this.connection = dataSource.getConnection();
    }

    // When the object lives long, the Connection is also held long and easily shared improperly.
}
```

Consequences can include: the pool losing a slot for the entire lifetime of the object, the connection becoming stale after inactivity, and multiple requests/threads accidentally sharing state such as auto-commit, transaction isolation, or active statements. For long-lived repositories, store **`DataSource`** as the dependency and acquire connections strictly within the scope of work.

```java
public final class BetterRepository {
    private final DataSource dataSource;

    public BetterRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // Each method or transaction boundary acquires a Connection when needed.
}
```

### Do Not Pass a Connection Across Asynchronous Boundaries

For instance, a service acquires a `Connection`, passes it to `CompletableFuture`, and exits `try-with-resources`; the background thread might try to use an already-closed connection. Keeping the connection alive until the async task finishes lets concurrent requests occupy the entire pool while waiting. Each independent task should acquire/release its own connection within its execution scope, or rely on a transaction manager properly supporting that execution model. **Do not assume framework transaction contexts automatically propagate across new threads.**

A `Connection` also carries session and transaction state, so it generally **should not be used concurrently across multiple threads**. Drivers vary in thread-safety guarantees; the safe and controllable approach is one unit of work using one connection at a time.

## 8. Ending a Query Differs from Ending a Transaction

Three milestones are easily confused:

```text
Acquire Connection ------- Run SQL 1 -- SQL 2 ------ close()
                               |          |
                            execute    execute
                     [BEGIN TRANSACTION ---- COMMIT]
```

- **Ending an SQL statement:** close the corresponding `Statement`/`ResultSet` after reading results; the connection may continue to be used.
- **Ending a transaction:** commit or rollback according to business boundaries; the same connection may still be used for another transaction if the contract/configuration permits.
- **Ending connection borrowing:** call `close()` or let the framework return the connection once the scope completes; do not wait until the repository/service instance is destroyed.

In normal `autoCommit=true` mode, each statement is committed per JDBC semantics upon completion; for streaming results, "completion" may relate to consuming/closing the result set. When `autoCommit=false`, the application/transaction manager must explicitly decide commit/rollback. **Do not rely on `close()` to implicitly commit or rollback**: behavior with an open transaction can depend on the driver/DBMS/pool, and in some cases is specified as implementation-defined. Always finish the transaction explicitly before returning the connection.

The longer a connection remains inside an open transaction, the longer it can hold locks and snapshots, affecting other transactions. Avoid leaving transactions open while calling external APIs, waiting on queues, performing UI operations, or running heavy CPU logic that does not need the DB.

## 9. Common Scenarios Causing Leaks and Improper Closing

| Code Pattern/Behavior | Problem | Fix |
|---|---|---|
| `Connection c = ds.getConnection()` followed by multiple `return` branches without closing | Pool loses connection; errors can cause leaks | Wrap `Connection` in `try-with-resources` immediately upon acquisition |
| Repository passed a `Connection` but calls `close()` | Closes a resource owned by the service's scope | Repository only closes statements/result sets it creates |
| Repository returns `ResultSet` after closing statement/connection | Caller accesses an invalidated result set | Materialize data fully before returning or design a stream API with clear ownership |
| Method returns a lazy `Stream<T>` from JDBC, but nobody closes the stream | Statement and connection can remain open | Use a synchronous in-scope callback or a stream with `onClose` that callers must close |
| Storing `Connection` in a singleton field | Long-lived connection, prone to concurrency/stale connection errors | Store `DataSource`, borrow connection per unit of work |
| Misunderstanding `close()` on a pool as closing the DB and intentionally skipping it | Exhausts the pool | Always close the logical connection after use |
| Opening two connections for two steps of one local transaction | Lacks a shared atomicity boundary | Pass the same connection or use a unified transaction manager |
| Calling `commit()` in a repository when the service needs to group multiple commands | Repository ends the transaction prematurely | Let the transaction-owning layer decide commit/rollback |
| Holding a connection while waiting on HTTP or slow tasks | Consumes pool slots, increases locks and timeouts | Move waiting outside the connection scope when business logic allows |

### Should You Return a Stream for Reading Large Data?

A streaming API can be useful when datasets are very large, but it demands a stricter lifecycle contract than `List<T>`. A repository can use a **synchronous callback running while the connection is open**, or return an `AutoCloseable` object wrapping the JDBC resources. If returning a stream, the caller must know to **close the stream even if processing terminates early or throws an exception**, and must verify whether streaming is actually supported by the driver under the configured fetch size and transaction mode. Never assume a `ResultSet` closes automatically when a Java Stream reaches its last element.

## 10. Error Control and Resource Preservation

`try-with-resources` is the default choice when the current code owns the `Connection`:

```java
try (Connection connection = dataSource.getConnection()) {
    // Perform work using connection.
} // Automatically calls connection.close() even if the block throws an exception.
```

`close()` itself can still throw `SQLException`. If the `try` body throws an exception and closing also throws an exception, Java preserves the body's exception as the primary error and attaches the closing error to the **suppressed exceptions** list, rather than silently dropping the closing error.

When transactions are managed manually, two more points apply:

1. **Rollback belongs in the error branch:** if `rollback()` also fails, record it as a suppressed error without losing the original cause.
2. **Session state must be handled before returning to the pool:** changes to `autoCommit`, isolation, `readOnly`, or schema/catalog can affect the next borrower if the implementation does not reset them completely. Do not assume every pool has the exact same reset policy; prefer standard framework connection/transaction management and verify specific pool behavior.

When a transaction manager owns the transaction, business code must let the transaction manager perform these finalization steps. Attempting to modify `autoCommit` or manually rollback on an enlisted connection can break the framework/container transaction contract.

### Observing Connection Leaks in Operations

Notable warning signs include steadily rising borrowed connection counts, lengthening wait queues for connections, timeouts occurring while the DBMS is still healthy, and increasing transaction durations. Key metrics to monitor include **active/idle/waiting connections**, connection acquisition wait time, connection hold time, physical open/close counts, and connection errors. Some pools also support leak detection with time thresholds; this is an investigative tool, **not a substitute for closing resources properly**.

## 11. Quick Decision Rules

Before adding a `getConnection()` or `close()` call in JDBC code, answer these questions:

1. **Who provides the `Connection`?** If this method borrows it from `DataSource`, it is usually responsible for returning it in `finally` or `try-with-resources`, unless ownership is transferred via an explicit contract.
2. **How many SQL statements belong to one transaction?** If multiple statements must commit/rollback together, place the transaction boundary at a layer encompassing all of them and ensure they share the same managed connection/transaction.
3. **Was the `Connection` passed in from outside?** If yes, treat it as borrowed; do not close it or call commit/rollback unless the caller granted that authority.
4. **Does a framework/transaction manager own the transaction?** If yes, use the framework's transaction-aware JDBC mechanism and avoid manually terminating the transaction.
5. **Has all data been read?** Close `ResultSet` and statements when finished; do not return live resources outward without documenting how the caller closes them.
6. **Is a connection being held when not using the DB?** Shorten the scope if waiting on network calls, file I/O, user input, or long tasks.
7. **If an exception occurs at any step, is the connection still returned?** Use `try-with-resources` for owned resources and verify rollback/state restoration.

### Case Exercises

**Scenario A — Two repositories, one business operation:** `createInvoice()` calls `invoiceRepository.insert()` and `accountingRepository.insert()`. Each repository acquires its own connection and auto-commits. If step two fails, step one is already saved. **Adjustment:** move the transaction boundary to the service, share one connection when on the same DBMS or use an appropriate transaction manager; confirm both operations commit/rollback together.

**Scenario B — Pool constantly reports connection exhaustion:** A singleton repository holds a `Connection` in its constructor to avoid calling `getConnection()` repeatedly. **Adjustment:** store `DataSource` as a dependency, borrow and return connections per method/transaction. If connections are held during long processing waits, shorten their lifespan.

**Scenario C — Returning a `ResultSet`:** `findAll()` returns a `ResultSet` from a `try-with-resources` block, and the caller encounters an error upon calling `next()`. **Adjustment:** map results inside the block and return a list of DTOs/records; if streaming is needed, design an `AutoCloseable` or callback that owns the entire resource set.

**Scenario D — `@Transactional` present but statements still commit individually:** Repository calls `DriverManager.getConnection()` directly and runs SQL itself. **Adjustment:** verify transaction manager configuration and have the repository use a transaction-aware mechanism like `JdbcTemplate`/`DataSourceUtils`; an annotation alone cannot coordinate a connection outside the framework context.

**Scenario E — Asynchronous task:** Service borrows a connection, hands it to `CompletableFuture.runAsync(...)`, and exits the `try` block. **Adjustment:** do not pass borrowed connections across async boundaries. Let the async task acquire/return its own connection and manage its own transaction, or use a mechanism explicitly designed for async contexts.

## Key Takeaways

In JDBC, **the `Connection` owner is the component responsible for ending its usage**, not necessarily where the physical connection is created. A repository may own a connection for a standalone query; a service may own a connection for a multi-operation transaction; a framework or transaction manager may manage both transaction boundaries and logical connections. A component receiving a connection only for temporary use **must not close the caller's connection**. Keep lifespans just long enough to complete DBMS work, close statements/result sets promptly, finish transactions explicitly, and always return connections to their allocation source.
