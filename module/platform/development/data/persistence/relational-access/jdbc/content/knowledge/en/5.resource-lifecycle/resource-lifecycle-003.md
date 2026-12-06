# Choosing Resource Scope Based on a Business Operation in JDBC

## 1. The Problem: How Long Should JDBC Resources Live?

**JDBC (Java Database Connectivity)** is Java's standard API for accessing relational databases. In JDBC, each query or update involves resources with their own lifecycles: `Connection` represents the connection session, `Statement` or `PreparedStatement` executes SQL, `ResultSet` holds iterable results, and sometimes `Blob`, `Clob`, `InputStream`, or `Reader` depend on the open result.

A business operation might only need to read one customer, or it might need to deduct inventory and create an order within **the same transaction**. If every SQL statement opens and closes its own connection, a multi-step operation is no longer protected by a local transaction. Conversely, if a connection is held from the start of an HTTP request until everything finishes, the application may hold pool connections and database locks longer than necessary.

Therefore, the goals when choosing resource scope are:

- Every resource has a **clear owner**, knowing who creates it and who closes it.
- `ResultSet` and `Statement` exist only while reading or executing the corresponding SQL statement.
- `Connection` lives long enough to encompass **all database access that needs to share a transaction**, and is then released promptly.
- Business steps that do not require the database—especially network operations or waiting on users—do not needlessly hold a connection.

This lesson belongs to the **Resource Lifecycle** chapter and focuses on scoping decisions around **a single business operation**: an action meaningful to the user or system, such as "view product details," "transfer money," "place an order," or "export a report." Resource scope does not always coincide with the scope of an HTTP request, a Java method, or a single SQL statement.

## 2. Three Resource Tiers and Ownership Relationships

~~~mermaid
flowchart TD
    DS["DataSource<br/>Connection provider"] --> C["Connection<br/>database usage scope"]
    C --> S["PreparedStatement<br/>single SQL statement scope"]
    S --> R["ResultSet<br/>result reading scope"]
    R --> B["Extracted values / DTO"]
    B --> M["Business result<br/>usable after JDBC closes"]
~~~

| Resource | Role | Typical reasonable scope | Party responsible for closing |
|---|---|---|---|
| `DataSource` | Factory providing `Connection`, possibly backed by a pool | Configured and reused across the entire application | Framework/container/pool lifecycle; not closed after each query |
| `Connection` | Database access; stores auto-commit, isolation, and local transaction state | A unit of work needing database access, or a local transaction | The code that borrowed/opened the connection, or the transaction manager |
| `PreparedStatement` | Holds SQL statement, parameters, and related data | One SQL execution or a logical group of executions on the same connection | The code that created the statement |
| `ResultSet` | Cursor over result rows | Duration of iterating and mapping data | The code that receives the result from the statement |
| JDBC-bound Stream/LOB | Streams large data for reading/writing | While the source JDBC object remains valid | The code that opened the stream/LOB, per API/driver contract |
| Mapped DTO/collection | Java data independent of cursor | Can span across business and API layers | Managed like ordinary Java objects |

**Ownership relationships matter:** a method that borrows a connection from a `DataSource` must normally close that handle; a method that is *passed* a `Connection` from outside **should not normally close the caller's connection**. The child method must still close the `PreparedStatement` and `ResultSet` it creates itself.

### What happens when `close()` is called?

- `ResultSet.close()` releases cursor/result resources. Closing a `Statement` also closes the current `ResultSet` created by that statement.
- `Statement.close()` releases statement resources; it does not mean the entire `Connection` must close immediately.
- `Connection.close()` releases connection resources per the JDBC contract. With a connection pool, calling `close()` on a logical connection **typically returns the handle to the pool** to reuse the physical connection.
- `DataSource` has no `close()` method in the standard interface; if an implementation has its own pool shutdown feature, that lifecycle belongs to the application management layer.

Do not rely entirely on closing the connection to clean up child resources: explicitly closing `ResultSet` and `Statement` makes resource scopes easier to control and avoids depending on implementation behavior.

## 3. Principles for Choosing Scope by Business Operation

Before writing data access code, ask three questions:

1. **Which SQL steps does the business operation include?** Do these steps need to succeed/fail together or independently?
2. **Is there any processing that does not need to hold a connection?** For example, in-memory input validation, HTTP calls, sending emails, waiting for responses, or long computations.
3. **Does the returned data still need an open `ResultSet`?** If only a DTO is needed, finish mapping and close resources before leaving the data access layer.

Decision table:

| Operation | Appropriate connection/transaction boundary | Reason |
|---|---|---|
| Find one product by ID | Borrow connection -> run SELECT -> read DTO -> close | Only one query and no need to keep a cursor outside |
| Update an order status | Borrow connection -> run UPDATE -> close | A single DML statement can auto-commit if auto-commit is appropriate |
| Deduct stock **and** create order must succeed together | One connection, auto-commit disabled, multiple statements, shared commit/rollback | Ensures atomicity of the database updates |
| Read bulk data to export a large file | Connection and cursor live during the sequential read phase; close right after | Avoids loading all data into memory while controlling connection hold time |
| Validate input, call external service, then write data | Open connection only when reaching the SQL part, if consistency requirements allow | Reduces connection holding while waiting on non-database I/O |
| Process background task in multiple independent batches | Each batch has its own connection/transaction and checkpoint when appropriate | Avoids giant transactions and prolonged locks |

**Pragmatic rule:** one *database unit of work* should have an owner for the connection boundary. When atomicity across multiple SQL statements is required, the transaction boundary matters more than how many methods or classes the code is split into.

## 4. Simple Case: One Query, One Read Scope

Suppose a "view product" feature returns an ID, name, and price. The repository only needs to borrow a connection during the query and map the `ResultSet` to a `Product`:

~~~java
import java.math.BigDecimal;

public record Product(long id, String name, BigDecimal price) {}
~~~

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class ProductReader {
    private final DataSource dataSource;

    public ProductReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<Product> findById(long id) throws SQLException {
        String sql = """
                SELECT id, name, price
                FROM products
                WHERE id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                Product product = new Product(
                        rs.getLong("id"),
                        rs.getString("name"),
                        rs.getBigDecimal("price"));
                return Optional.of(product);
            }
        }
    }
}
~~~

This example uses Java 17+ (record and text block), an illustrative table `products(id, name, price)`, an appropriate driver, and a configured `DataSource`.

Scope breakdown:

1. **The repository borrows a `Connection`** when database work begins.
2. **The statement** exists to execute the `SELECT` query; parameter `id` is bound via `setLong(1, id)` to avoid SQL string concatenation.
3. **The `ResultSet`** exists only for the scope of `executeQuery()` and reading the columns.
4. **`Product`** is a Java data copy; it contains no JDBC cursor.
5. `try-with-resources` closes resources in reverse order on block exit, including early returns or thrown exceptions.

After calling `findById`, the service layer receives `Optional<Product>` and can continue processing **without holding a connection**. A method that only needs to return a DTO should not push the responsibility of closing `ResultSet` onto the controller.

### Avoid returning `ResultSet` beyond the connection's lifetime

Incorrect example:

~~~java
// WRONG: ResultSet will no longer be safe to use after closing Statement/Connection.
ResultSet findAll(DataSource source) throws SQLException {
    try (Connection connection = source.getConnection();
         PreparedStatement statement =
                 connection.prepareStatement("SELECT * FROM products")) {
        return statement.executeQuery();
    }
}
~~~

By the time the caller receives the result, the `try-with-resources` block has already closed the statement and connection. Another option is to let the caller hold the connection, statement, and result set, but the API becomes hard to manage and prone to resource leaks. For normal queries, mapping to a DTO/collection before closing resources is simpler and safer.

## 5. Multi-SQL Case: One Business Operation, One Transaction

Suppose a **"place order"** feature must perform two steps:

1. Decrease the product's available stock quantity.
2. Create an order record.

Business requirement: if there is not enough stock or the order cannot be created, the stock change **must not be saved**. The two steps must be a single local transaction on the same database and the same connection.

~~~mermaid
sequenceDiagram
    participant Service as OrderService
    participant DS as DataSource
    participant DB as Database
    Service->>DS: getConnection()
    DS-->>Service: Connection
    Service->>Service: setAutoCommit(false)
    Service->>DB: UPDATE products decrease stock
    DB-->>Service: Affected row count
    alt Enough stock and UPDATE succeeded
        Service->>DB: INSERT orders
        DB-->>Service: INSERT result
        Service->>DB: commit()
    else Error / out of stock
        Service->>DB: rollback()
    end
    Service->>DS: Connection.close()
    Note over DS: Pool can reuse<br/>physical connection
~~~

### Example: service layer owns transaction, helpers own statements

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderService {
    private final DataSource dataSource;

    public OrderService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void placeOrder(long orderId, long productId, int quantity)
            throws SQLException {
        if (orderId <= 0 || productId <= 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order information");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int updated = decreaseAvailableStock(
                        connection, productId, quantity);
                if (updated != 1) {
                    throw new SQLException(
                            "Product does not exist or insufficient stock");
                }

                insertOrder(connection, orderId, productId, quantity);
                connection.commit();
            } catch (SQLException | RuntimeException problem) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackProblem) {
                    problem.addSuppressed(rollbackProblem);
                }
                throw problem;
            }
        }
    }

    private static int decreaseAvailableStock(
            Connection connection, long productId, int quantity)
            throws SQLException {
        String sql = """
                UPDATE products
                SET available = available - ?
                WHERE id = ? AND available >= ?
                """;

        // Helper closes the Statement it creates, not the Connection.
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setInt(1, quantity);
            statement.setLong(2, productId);
            statement.setInt(3, quantity);
            return statement.executeUpdate();
        }
    }

    private static void insertOrder(
            Connection connection, long orderId, long productId, int quantity)
            throws SQLException {
        String sql = """
                INSERT INTO orders (id, product_id, quantity)
                VALUES (?, ?, ?)
                """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);
            statement.setLong(2, productId);
            statement.setInt(3, quantity);
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Unable to create order");
            }
        }
    }
}
~~~

This assumes the database supports transactions, tables `products(id, available)` and `orders(id, product_id, quantity)` exist, along with appropriate keys/constraints. The example simplifies business logic: the order ID is supplied before calling, prices are not calculated, and no external services are coordinated. The `available >= ?` condition in `UPDATE` is one way to check stock quantity directly in the database; isolation, locking, and data constraints still need to be evaluated for the actual DBMS.

### Why is this a reasonable boundary?

- The service borrows **a single `Connection`** and is the owner of the transaction.
- `setAutoCommit(false)` starts manual transaction management mode; both DML statements are confirmed together with `commit()`, or undone with `rollback()`.
- Helpers receive the `Connection` to join the transaction; each helper closes only the `PreparedStatement` it created.
- The connection is closed only after the transaction has committed or rolled back. When using a pool, closing the handle frees the connection slot for another operation.
- If rollback also fails, the rollback exception is attached as a **suppressed exception** on the original error to aid diagnostics.

If `commit()` fails due to a dropped connection, the commit status at the database side may be ambiguous to the application. Do not automatically replay the order creation operation without an appropriate idempotency/status-checking mechanism.

**Note:** this example manages a local transaction manually. In applications using a transaction manager (Spring, Jakarta EE, etc.), transactions should normally be managed by the framework; repository code uses APIs provided by the framework to participate in the transaction. Do not arbitrarily call `setAutoCommit`, `commit`, or `rollback` on a connection owned by a transaction manager.

## 6. Common Pitfall: Each Helper Fetches Its Own Connection

Look at the following design flow:

~~~text
placeOrder()
  ├── productRepository.decreaseStock()
  │     ├── DataSource.getConnection()  -> Connection A
  │     ├── UPDATE products
  │     └── close() / auto-commit
  └── orderRepository.insertOrder()
        ├── DataSource.getConnection()  -> Connection B
        ├── INSERT orders
        └── close() / auto-commit
~~~

If each repository fetches its own connection and commits independently, updating stock on **Connection A** may succeed while creating the order on **Connection B** fails. Then there is a risk that stock has been deducted without a corresponding order existing.

The appropriate way to organize plain JDBC when a local transaction is needed is to have the **business orchestration layer own `Connection`** and pass it into the corresponding data access functions. Another architecture can use a transaction manager so repositories join the same transaction without passing `Connection` manually.

**Distinction:** just because two SQL commands are called inside the same Java method does not mean they automatically belong to the same transaction; nor does using the same `DataSource` mean two `getConnection()` calls share a transaction. Transaction boundaries depend on how connections are obtained/coordinated and the actual transaction mechanism.

## 7. Resource Scope Differs from Method and Request Scope

An HTTP request may go through multiple stages:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Validate input<br/>no Connection needed"]
    B --> C["Compute / check permissions<br/>no Connection needed if data is already available"]
    C --> D["Borrow Connection"]
    D --> E["SQL + transaction if needed"]
    E --> F["commit / rollback<br/>and close Connection"]
    F --> G["Transform DTO to response"]
    G --> H["HTTP response"]
~~~

The part of the work that needs to hold a connection may be only a middle segment of the request. For example, validating phone number formats or input values in memory does not need a connection opened from the start. Once data has been read and JDBC resources are closed, formatting JSON does not need to hold a connection.

A pooled connection is a finite, costly resource; extending its scope increases pool slot occupancy time and may prolong **locks**, transactions, or server state. However, optimizing connection hold time must not break consistency: if steps need a shared transaction, do not close the connection in between merely to shorten borrow time.

### Do not hold a connection while waiting on external services

For example, an order may need to call a payment gateway or send an email. These calls can be slow, time out, or retry; placing them between `setAutoCommit(false)` and `commit()` typically prolongs the transaction:

~~~text
Avoid by default:
BEGIN -> UPDATE/INSERT -> 15-second HTTP call -> COMMIT
                       (holds connection and potentially locks)
~~~

In practice, choose appropriate business boundaries and coordination mechanisms: validate preconditions first, persist state in a short database transaction, then perform external I/O after commit or via a queue/outbox when reliable delivery is needed. **A database rollback cannot automatically undo a sent email or an executed payment.** If consistency across multiple systems is required, design idempotency, intermediate states, retries, or an appropriate orchestration mechanism.

## 8. When Processing Large Results: Resources May Need to Live Longer

For queries returning several million rows, building a `List` containing every object can consume significant memory. One approach is to process row by row while the `ResultSet` remains open:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.function.Consumer;
import javax.sql.DataSource;

public final class CustomerScanner {
    private final DataSource dataSource;

    public CustomerScanner(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void scanCustomers(Consumer<CustomerRow> consumer)
            throws SQLException {
        String sql = "SELECT id, email FROM customers ORDER BY id";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setFetchSize(500); // Hint to driver, does not guarantee streaming.

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    consumer.accept(new CustomerRow(
                            rs.getLong("id"),
                            rs.getString("email")));
                }
            }
        }
    }

    public record CustomerRow(long id, String email) {}
}
~~~

In the example, the callback runs **synchronously** inside the `ResultSet` scope. Only pass already-read Java values to the callback; do not pass the `ResultSet` cursor to be stored for later use. If `consumer.accept(...)` throws a runtime exception, `try-with-resources` still closes the resources.

Several limitations must be understood:

- `setFetchSize(500)` is a hint. Actual streaming/cursor behavior depends on the driver, configuration, and sometimes transaction/auto-commit or statement type.
- A slow callback can hold the `Connection` and server cursor for a long time. Do not call slow external APIs or push long-running work directly from the callback while holding the cursor.
- If independent processing is needed after the connection closes, map to DTOs, paginate/batch, or copy data into a bounded offline structure.
- Iterating over many rows does not imply needing a long-lived write transaction. Isolation level and consistent snapshot requirements must be decided according to business needs and database capabilities.

## 9. Resources Dependent on `ResultSet`

Sometimes SQL results contain large data such as `BLOB`, `CLOB`, or `SQLXML`. The API may return objects/streams that depend on the connection, statement, or source result. For example:

~~~java
try (ResultSet rs = statement.executeQuery()) {
    if (rs.next()) {
        try (java.io.InputStream input = rs.getBinaryStream("file_data")) {
            if (input != null) {
                // Read content while ResultSet and Statement are still valid.
                byte[] buffer = new byte[8192];
                while (input.read(buffer) != -1) {
                    // Process chunk by chunk; illustrative example does not store the whole file.
                }
            }
        }
    }
}
~~~

This is an illustrative snippet inside a context where `statement` already exists; in practice, `IOException` must be handled or declared alongside `SQLException`. LOB/stream objects have their own driver/API-specific lifecycle details and sometimes require additional release calls (e.g., `Blob.free()`, `Clob.free()`).

Do not return an `InputStream` directly from `ResultSet` after the connection has closed, because subsequent stream reads may fail. For file download responses, you can design streaming with managed lifecycle until transfer completes, or copy data to a file or bounded memory before closing JDBC.

## 10. Resource Closing Responsibilities Across Application Layers

A simple convention makes code easier to verify:

| Who creates or receives the resource? | Responsibility |
|---|---|
| Configuration component creating `DataSource`/pool | Manage pool lifecycle on application startup and shutdown |
| Service actively borrowing `Connection` to manage a transaction | `commit`/`rollback` at the right time; close connection after finishing |
| Repository passed an existing `Connection` | Use that connection; **do not close the caller's connection** |
| Repository actively borrowing `Connection` for a standalone query | Close its own connection after reading/mapping |
| Function creating `PreparedStatement`/`ResultSet` | Close them within the usage scope, usually with `try-with-resources` |
| Transaction manager/framework owning the transaction/connection | Framework manages commit/rollback/close per its corresponding mechanism |

Do not make `Connection`, `PreparedStatement`, or `ResultSet` a **shared field across requests** in a singleton service/repository:

~~~java
// DO NOT DO THIS: a Connection shared across multiple requests/threads.
class UnsafeRepository {
    private Connection sharedConnection;
}
~~~

A `DataSource` or pool is typically designed for safe sharing; **a `Connection` carrying transaction state** must not be arbitrarily used across concurrent threads. Each business operation obtains its own logical connection (or uses the transaction context managed by the framework).

### How does `try-with-resources` help?

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement("SELECT COUNT(*) FROM customers");
     ResultSet rs = statement.executeQuery()) {

    if (rs.next()) {
        System.out.println(rs.getLong(1));
    }
}
~~~

Resources are closed in the reverse order of declaration: `ResultSet`, `PreparedStatement`, then `Connection`. If the body throws an exception and `close()` also fails, Java keeps the body error as the primary exception and attaches the closing error to the **suppressed exceptions** list. Therefore, `try-with-resources` is usually more reliable and readable than long `finally` blocks.

**Important caveat:** `try-with-resources` does not replace **`commit()`/`rollback()`** for multi-step operations when auto-commit is disabled. If a connection is closed while a transaction is open, the outcome may depend on the driver/database; finish the transaction explicitly before closing.

## 11. Lifecycle and Transactions When Using a Framework

With Spring JDBC, a transaction-managed service method (such as `@Transactional` under proper configuration) can wrap multiple repository calls. In that case, the data access layer uses transaction-participating APIs such as `JdbcTemplate`/`DataSourceUtils` per Spring's mechanism, rather than arbitrarily creating and committing a connection via `DriverManager`.

With Jakarta EE or other transaction managers, the container can manage connections and transaction boundaries under its own contract. The business idea remains the same: **SQL steps requiring atomicity must participate in the same transaction**, and the transaction owner must manage termination/resource release.

It is important to distinguish:

- **Local transaction:** managed by a single `java.sql.Connection` via auto-commit, commit, and rollback.
- **Transaction framework:** a transaction manager coordinates data access within a business scope; application code must use the right APIs to participate.
- **Distributed transaction (XA):** coordinates multiple resources when genuinely required; has its own costs and limitations and does not automatically arise simply because an application calls two repositories.

Do not call `Connection.close()` directly on a connection managed by a transaction framework if the framework API requires a separate release method. For instance, in Spring, obtaining a connection directly from a raw `DataSource` may not adhere to the intended transaction context; use the mechanism provided by Spring or repositories based on `JdbcTemplate`.

## 12. Real-World Scenarios and Trade-Offs

| Scenario | Common design mistake | How to choose scope |
|---|---|---|
| API reading order details | Returning `ResultSet` to controller; closing connection before JSON is built | Map DTO right in repository, close JDBC, then return DTO |
| Placing an order | Each update grabs an independent connection and auto-commits | One transaction covering all SQL steps that must succeed together |
| Browsing many products | Keeping a `ResultSet` in the user session | Paginate, cache bounded data, or re-query on demand |
| Exporting large data | Loading everything into a giant `List` | Iterate sequentially and explicitly manage connection/cursor lifetime |
| Calling external payment | Calling HTTP between `UPDATE` and `COMMIT` | Design business state and coordinate outside DB, shortening transaction hold time |
| Long batch processing | One massive transaction holding locks for minutes | Chunk into batches if business allows and use checkpoints/idempotency |
| Singleton repository | Storing `Connection` in a shared field | Share `DataSource`; bind connection to operation/transaction |
| Application using a pool | Not calling `close()` assuming the pool reclaims it | Call `close()` at the right time to return the logical connection |
| Failure mid-way through multiple DML statements | Expecting connection `close()` to always roll back | Actively `rollback()` on error, explicitly `commit()` on success |

### Why does an overly long scope create pressure?

Suppose a pool has 10 connections and 10 requests each hold a connection while waiting on an external API for several seconds. The 11th request may have to wait even though the database is executing no SQL during that time. If the transaction has locked rows, other requests may also be blocked at the database. You must measure **connection borrow duration**, transaction duration, active connection count, pool queue, and SQL time to understand bottlenecks.

### Why is an overly short scope also dangerous?

If a money transfer operation consisting of debiting then crediting is split across two connections with two independent auto-commits, partial success can corrupt data. In this case, the connection/transaction scope must cover **both UPDATE statements**, even if we separate the logic into two Java methods.

## 13. How to Recognize and Diagnose Resource Leaks

A leak here is typically a **connection or cursor not closed in a timely manner**, not necessarily a Java heap "memory leak." Some signs:

- The pool runs out of connections; new requests wait or time out even though the database is still running.
- The number of "active/in use" connections does not drop after business load ends.
- The database has many sessions holding open transactions or holding locks too long.
- The application reports errors such as "too many connections," "connection not available," or "too many open cursors" depending on the environment.

Verification measures:

1. Read code paths containing exceptions or early `return`s to verify all resources are closed.
2. Use `try-with-resources` or framework APIs that properly manage resources.
3. Check every helper for accidentally closing a caller-owned connection or opening extra connections that split transactions.
4. Inspect borrowed connection counts and borrow durations in the pool; correlate with long transactions and slow SQL queries.
5. If the pool has a connection leak warning feature, use it as a diagnostic signal; a valid but overly long operation can also trigger the warning.

Do not fix a connection leak merely by increasing pool size. That can temporarily mask the problem and increase load on the database.

## 14. Pre-Implementation Scope Selection Checklist

- [ ] I clearly identify the **business unit of work** and the related SQL statements.
- [ ] If multiple SQL statements must succeed/fail together, they join **the same transaction** via the mechanism in use.
- [ ] I know which layer owns `Connection` and which layers only receive the connection to use it.
- [ ] `PreparedStatement` and `ResultSet` are closed where they are created/used via `try-with-resources`.
- [ ] I do not return a `ResultSet` or connection-dependent stream after the connection closes.
- [ ] I do not hold a connection across long waits, external I/O, or non-database work unless consistency requirements mandate it.
- [ ] For large data, I have considered streaming, pagination, memory footprint, and connection occupancy duration.
- [ ] With manual transactions, the success path calls `commit()` and the error path calls `rollback()`, even when exceptions are thrown.
- [ ] If using a connection pool or transaction framework, I follow the lifecycle and API they prescribe.

## 15. Self-Check Questions

1. A service consists of `UPDATE products` and `INSERT orders` that must succeed together. Why is having each repository call `getConnection()` and commit independently a dangerous design?
2. A repository opens a `Connection`, returns a `ResultSet`, and has already exited its `try-with-resources` block. Where is the problem? What type should be returned instead?
3. Should `decreaseAvailableStock(Connection connection, ...)` call `connection.close()`? Why?
4. A request takes two seconds to call a payment API and 30 ms to run SQL. If there is no requirement to hold a transaction across those two seconds, at which stage should the connection be opened?
5. Does `setFetchSize(500)` guarantee the driver only keeps 500 rows in memory? Why is reading the driver documentation necessary?
6. Why cannot `try-with-resources` replace `commit()`/`rollback()` in manual transactions?
7. With a connection pool, what does `Connection.close()` usually do, and why must it still be called?

**Key takeaway:** **bind JDBC resource scope to the work that genuinely needs the database**, and **bind transactions to business atomicity**. A simple read query typically borrows a connection, maps a DTO, and closes immediately. An operation consisting of multiple interdependent changes needs the same connection/transaction, while statements and result sets should be created and closed in the narrowest possible scope.

### References

- [Java SE 21 — `java.sql.Connection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html)
- [Java SE 21 — `java.sql.Statement`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Statement.html)
- [Java SE 21 — `java.sql.ResultSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/ResultSet.html)
- [Java SE 21 — `java.sql.PreparedStatement`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/PreparedStatement.html)
- [Java SE 21 — `javax.sql.DataSource`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/DataSource.html)
- [Java Language Specification — try-with-resources](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20.3)
