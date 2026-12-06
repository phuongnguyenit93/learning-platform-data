# Designing APIs That Do Not Return Expired JDBC Resources

## 1. Why Is This an API Design Issue?

In **JDBC (Java Database Connectivity)**, a Java application accesses a relational database through interfaces such as `Connection`, `Statement`, `PreparedStatement`, and `ResultSet`. They are not simply data-holder objects: each object typically represents a **managed resource** backed by the JDBC driver, a network connection, a database server, or a connection pool.

A repository method can write valid SQL, execute the query successfully, and still return an **unusable** result if it returns a `ResultSet` after `Statement` or `Connection` has already closed.

~~~java
// WRONG: method returns a ResultSet dependent on an already-closed Statement.
public ResultSet findUsersBad(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
                 "SELECT id, name FROM app_user")) {
        return statement.executeQuery();
    }
}

// Caller receives ResultSet, yet Statement and Connection are already closed.
// rs.next() may throw SQLException: ResultSet is closed.
~~~

The problem is not the SQL statement. **The result's lifetime has exceeded the lifetime of the resources it depends on.** Removing `try-with-resources` to keep `ResultSet` alive longer instead creates a risk of leaking database connections and cursors because it becomes unclear who must close them.

The goal of this lesson in the **Resource Lifecycle** chapter is to design APIs so that:

1. The party **creating/borrowing** a resource clearly knows its closing responsibility.
2. Returned objects remain valid after JDBC resources have been released.
3. Large datasets can be streamed **right inside the open resource scope**.
4. Errors, transactions, connection pools, and asynchronous processing do not violate the lifecycle contract.

## 2. Resource Dependency Map in JDBC

~~~mermaid
flowchart TD
    A[DataSource / Connection pool] -->|getConnection| B[Connection]
    B -->|prepareStatement| C[PreparedStatement]
    C -->|executeQuery| D[ResultSet]
    D -->|getXXX| E[Java values decoupled from JDBC]
    E --> F[DTO / record / immutable List]
    D -. do not return outside scope .-> G[Repository boundary]
    F --> G
    G --> H[Service / Controller / API caller]
~~~

For ordinary queries, the dependency structure is:

- **`Connection`** opens a communication session or represents a connection currently borrowed from a pool.
- **`Statement`/`PreparedStatement`** is tied to a connection and executes SQL statements.
- **`ResultSet`** is tied to the statement that created it; advancing the cursor or reading columns may require the driver, buffers, or communication with the server.
- **Materialized Java data** such as `String`, `long`, `BigDecimal`, or a `record` built from column values can normally be used after JDBC resources close.

The table below summarizes lifecycle endpoints:

| Resource | Who usually creates it? | When must it end? | Should it be returned directly from a repository? |
| --- | --- | --- | --- |
| `Connection` | `DataSource.getConnection()` | After completing the caller-owned SQL/transaction scope. | Usually **no**, unless an infrastructure API is explicitly designed to transfer ownership. |
| `PreparedStatement` | `Connection.prepareStatement()` | When no longer executing or reading results belonging to the statement. | No in ordinary business repository APIs. |
| `ResultSet` | `executeQuery()` / metadata | When finished processing rows, before closing the statement. | No if resources will be closed inside the method. |
| `InputStream`/`Reader` from a LOB column | `ResultSet.getBinaryStream()`/`getCharacterStream()` | When finished reading the stream and before releasing resources it depends on. | No if the stream still reads from JDBC. |
| `Blob`/`Clob`/`SQLXML` | `ResultSet.getBlob()`, `getClob()`, `getSQLXML()`... | Within valid resource scope; release appropriately. | Not by default; these may be locators or connection-bound resources. |
| DTO/record containing copied values | Mapper creates from results | Follows normal Java object lifecycle. | **Yes**, this is usually the safest API contract. |

**Key point:** A Java object can still exist on the heap yet **no longer be valid to use**. `ResultSet` is a clear example: a reference not yet reclaimed by the garbage collector does not mean the cursor or connection is still alive.

### 2.1. Closing operations with cascading effects

Under the standard JDBC model:

- Closing `Statement` closes the current `ResultSet` managed by that statement.
- A `Statement` normally has only one current `ResultSet`; executing another command on the same statement can close the old result, except for supported multi-result mechanisms.
- Closing `Connection` ends usability of dependent statements and result sets.
- With a connection pool, `Connection.close()` usually returns the **logical connection** to the pool rather than closing the physical socket. **The caller still must not continue using the proxy connection or result set after the borrow lease has ended.**

Do not design APIs assuming a cursor will keep working after its parent resource closes, even if a particular driver happens to retain enough buffered data in one specific scenario.

## 3. Common Anti-Pattern: Returning `ResultSet` Outside the Resource Scope

Consider a seemingly reasonable method:

~~~java
public ResultSet listOrders(DataSource dataSource) throws SQLException {
    Connection connection = dataSource.getConnection();
    PreparedStatement statement = connection.prepareStatement(
            "SELECT id, total_amount FROM orders ORDER BY id");
    return statement.executeQuery();
}
~~~

This pattern avoids closing too early, yet **implicitly** shifts resource-cleanup responsibility onto the caller. The caller may only see a `ResultSet` return type without realizing it must close **both** the statement and connection held by the repository. This creates several risks:

1. **Connection leaks:** No clear place to return the connection to the pool.
2. **Statement/cursor leaks:** The driver or DBMS keeps holding query resources.
3. **Hard-to-clean error paths:** If `prepareStatement()` or `executeQuery()` throws an exception, the connection can be left behind.
4. **Misaligned layer communication:** Controllers/services must understand JDBC lifecycle details just to get a list of orders.
5. **Transaction coupling:** Results may remain valid only inside a transaction created by the repository or controlled by the caller.

Another variant is also wrong:

~~~java
public Stream<String> namesBad(DataSource dataSource)
        throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
                 "SELECT name FROM app_user");
         ResultSet rs = statement.executeQuery()) {
        // Stream is lazily evaluated and holds a reference to ResultSet.
        return Stream.generate(() -> readNextName(rs));
    }
}
~~~

`readNextName(rs)` in the example is an illustrative row-reading function; implementation details do not make this pattern any safer. By the time the caller starts iterating the `Stream`, the `try-with-resources` block has already ended, invalidating results backed by `ResultSet`. Switching to `Iterator`, `Spliterator`, or `Supplier` does not solve the issue either if they still read closed resources.

**Rule:** Do not return a **lazy view** that still requires JDBC resources once the resource scope has ended.

## 4. Good APIs Must Have a Clear Ownership Contract

A repository should clarify three things:

- **Who borrows/opens the connection?** Does the repository fetch from `DataSource` itself, or does a transaction manager/caller provide the connection?
- **Who closes?** The opener is responsible for resources it owns; other layers only consume returned data per the contract.
- **Do results still depend on resources?** If yes, they must be processed inside a callback/consumer while resources remain open, or use a dedicated abstraction with explicit ownership and `close()`.

Two design approaches are usually suitable:

| API style | What does the caller receive? | Who owns resources? | When to use? |
| --- | --- | --- | --- |
| **Materialize and return** | `Optional<User>`, `List<Order>`, DTO, summary record... | Repository/transaction mechanism | Small or medium datasets, widely used across services/APIs. |
| **Synchronous callback inside resource scope** | Returns aggregated result or processed row count | Repository/transaction mechanism | Large result sets, row-by-row processing, avoiding holding all data in RAM. |

An API returning raw resources can still be designed at the **infrastructure** layer with explicit ownership transfer, such as a dedicated type implementing `AutoCloseable`. However, most business repositories can avoid that complexity using the two approaches above.

## 5. Approach 1: Map Completely and Return an Independent DTO

Example repository finding a user by ID, returning a Java `record` decoupled from the connection:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class UserRepository {
    private final DataSource dataSource;

    public UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record User(long id, String name, String email) {}

    public Optional<User> findById(long userId) throws SQLException {
        final String sql = """
                SELECT id, name, email
                FROM app_user
                WHERE id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, userId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                User user = new User(
                        rs.getLong("id"),
                        rs.getString("name"),
                        rs.getString("email"));

                return Optional.of(user);
            }
        }
    }
}
~~~

Key points in the execution sequence:

1. `DataSource.getConnection()` supplies a connection to the method.
2. `PreparedStatement` receives the parameter via `setLong()`; this avoids concatenating the ID value directly into SQL.
3. `rs.next()` and `rs.getXXX()` are called **while the result set and statement are open**.
4. `User` is fully constructed from Java values. `Optional<User>` holds no `ResultSet` reference.
5. When the method executes `return`, Java still runs `try-with-resources` resource closing in reverse order before handing the result to the caller.

The caller can use `user.name()`, send the DTO to the HTTP layer, or pass it to another task after the repository returns. The strings and numeric values in the example have already been read, no longer needing the connection.

**Do not call `rs.getString(...)` in the controller** and do not put `ResultSet` inside a DTO as a hidden field. Changing the external return type to `Object` or `Supplier<String>` does not make the data independent either.

### 5.1. Returning a list after reading all results

~~~java
public List<UserRepository.User> findByEmailDomain(
        DataSource dataSource, String domain) throws SQLException {

    String sql = """
            SELECT id, name, email
            FROM app_user
            WHERE email LIKE ?
            ORDER BY id
            """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, "%@" + domain);

        try (ResultSet rs = statement.executeQuery()) {
            List<UserRepository.User> users = new ArrayList<>();

            while (rs.next()) {
                users.add(new UserRepository.User(
                        rs.getLong("id"),
                        rs.getString("name"),
                        rs.getString("email")));
            }

            return List.copyOf(users);
        }
    }
}
~~~

This snippet uses `java.util.List` and `java.util.ArrayList`. `List.copyOf(users)` creates a list that disallows adding or removing elements; each `User` itself is a record with materialized fields. For large queries, the list still consumes memory proportional to the row count; limit/paginate instead of always loading the entire database into memory.

**Distinguish shallow vs. deep immutability:** `List.copyOf` does not automatically deep-copy elements inside. If a DTO contains a `byte[]`, mutable `Date`, or other reference objects, defensive copies may be needed when constructing the DTO and when exposing values externally.

## 6. Designing Mapper APIs: Hiding `ResultSet` Iteration

If there are multiple repositories, an abstraction can consistently enforce the rule **"read JDBC inside the open scope, return only Java data"**.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class JdbcQueries {
    private JdbcQueries() {}

    @FunctionalInterface
    public interface Binder {
        void bind(PreparedStatement statement) throws SQLException;
    }

    @FunctionalInterface
    public interface RowMapper<T> {
        T map(ResultSet rs) throws SQLException;
    }

    public static <T> List<T> queryAll(
            DataSource dataSource,
            String sql,
            Binder binder,
            RowMapper<T> mapper) throws SQLException {

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            binder.bind(statement);

            try (ResultSet rs = statement.executeQuery()) {
                List<T> results = new ArrayList<>();

                while (rs.next()) {
                    results.add(mapper.map(rs));
                }

                return List.copyOf(results);
            }
        }
    }
}
~~~

Usage:

~~~java
List<UserRepository.User> users = JdbcQueries.queryAll(
        dataSource,
        "SELECT id, name, email FROM app_user WHERE id >= ? ORDER BY id",
        statement -> statement.setLong(1, 100L),
        rs -> new UserRepository.User(
                rs.getLong("id"),
                rs.getString("name"),
                rs.getString("email")));
~~~

**Contract of `RowMapper<T>`:** The `map` method must return a **resource-decoupled** value, not a `ResultSet`, `Blob`, `InputStream`, or a lazy function that keeps reading `rs`. Generic type `T` does not automatically prevent mapper authors from violating the contract; API conventions, code review, and tests are needed.

In real libraries such as Spring JDBC, `RowMapper`/`ResultSetExtractor` are likewise based on a callback principle executed while the framework manages the result set. To use the framework properly, read the framework's own contract rather than manually closing connections owned by its transaction manager.

### 6.1. Who owns the transaction?

The `JdbcQueries.queryAll` abstraction above borrows and closes a connection itself; it suits standalone queries where the repository owns connection scope. If a service must execute **multiple queries within the same transaction**, the transaction layer needs to own the connection and pass it to helpers **that must not close that connection**.

Example responsibility split:

~~~text
Service / Transaction manager: owns Connection and commit/rollback
  |
  +-- Repository A: creates + closes its own PreparedStatement/ResultSet
  |
  +-- Repository B: creates + closes its own PreparedStatement/ResultSet
  |
  +-- Transaction manager: commit or rollback, ends Connection
~~~

Do not use a helper that always calls a fresh `getConnection()` for every SQL statement and assume all statements will automatically belong to an upper layer's transaction. Behavior depends on the framework and how connections are bound to transactions.

## 7. Approach 2: Processing Large Datasets with a Synchronous Callback

If a query returns hundreds of thousands of rows, building a full `List` can increase heap and garbage-collection pressure. An alternative is for **the repository to keep resources open and invoke a callback per row right inside the loop**.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;
import java.util.function.Consumer;

public final class UserExporter {
    public record UserRow(long id, String name) {}

    public static long forEachUser(
            DataSource dataSource,
            Consumer<UserRow> consumer) throws SQLException {

        String sql = "SELECT id, name FROM app_user ORDER BY id";
        long rows = 0;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            // This is a hint; the driver decides whether to fetch in batches.
            statement.setFetchSize(100);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    UserRow row = new UserRow(
                            rs.getLong("id"),
                            rs.getString("name"));

                    // Callback runs synchronously while resources remain open.
                    consumer.accept(row);
                    rows++;
                }
            }
        }

        return rows;
    }
}
~~~

Invocation:

~~~java
long count = UserExporter.forEachUser(
        dataSource,
        row -> System.out.println(row.id() + " " + row.name()));
~~~

The caller receives a materialized `UserRow`, **not a `ResultSet`**. When the callback finishes or throws a runtime exception, `try-with-resources` still closes the opened resources. If the callback throws an exception after already sending data to another system, **partial output** must be handled: closing JDBC resources does not undo files, network messages, or queue entries already written.

### 7.1. Conditions when using callbacks

- **Synchronous within the same call stack:** do not store `ResultSet` or an `InputStream` depending on it for use after the callback.
- **Per-row cost:** a slow callback keeps the connection and potentially the transaction held open for a long time.
- **Backpressure:** if pushing data to a queue, bound the pending queue depth; enqueueing DTOs does not mean downstream consumers process them immediately.
- **Fetch size and transactions:** `setFetchSize(...)` is only a hint; some drivers require specific configuration or transaction modes to genuinely stream data. Check driver documentation and benchmark.
- **Mid-stream cancellation:** when a callback throws an exception or the caller cancels work, define transaction rollback and partial-output handling.
- **Do not move `Connection`/`ResultSet` onto another thread.** Threads receiving callbacks must not continue using JDBC resources after the processing method finishes.

If an API must **return a `Stream<T>` for lazy consumption by the caller**, you must design an abstraction with an explicit closing lifecycle and ensure the caller closes it after consumption. That is a different contract, more complex than returning `List<T>`; use it only when every consumption and closing path is strictly controlled.

## 8. Special Traps: `Blob`, `Clob`, and Large Data Streams

Not every value obtained from `ResultSet` is decoupled from JDBC by a single getter call. Some getters may return a **locator** or a stream reading data on demand:

~~~java
// Dangerous: stream may depend on ResultSet and Connection.
public InputStream openDocumentBad(DataSource dataSource, long id)
        throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(
                 "SELECT content FROM document_store WHERE id = ?")) {
        ps.setLong(1, id);
        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return InputStream.nullInputStream();
            }
            return rs.getBinaryStream("content");
        }
    }
}
~~~

The `InputStream.nullInputStream()` value on the not-found branch is completely independent, whereas the stream returned by `rs.getBinaryStream("content")` may no longer be usable because the statement, result set, and connection have already closed.

### 8.1. Safe approach for small content: materialize

If data size is small and bounded:

~~~java
public byte[] findDocumentBytes(
        DataSource dataSource, long id) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(
                 "SELECT content FROM document_store WHERE id = ?")) {

        ps.setLong(1, id);
        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return null; // Or design an unambiguous return type.
            }

            return rs.getBytes("content");
        }
    }
}
~~~

The read byte array can be used after the connection closes; however, a large BLOB field can exhaust heap memory. Moreover, `null` here does not distinguish "no row" from "SQL NULL column"; in production APIs you can use a result type with explicit states.

If exposing a byte array inside a DTO, make a **defensive copy** to prevent calling code from mutating data unintentionally. `byte[]` itself is mutable even after being decoupled from JDBC.

### 8.2. Safe approach for large content: copy inside the resource scope

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public static boolean copyDocument(
        DataSource dataSource,
        long id,
        OutputStream destination) throws SQLException, IOException {

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(
                 "SELECT content FROM document_store WHERE id = ?")) {

        ps.setLong(1, id);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return false;
            }

            try (InputStream input = rs.getBinaryStream("content")) {
                if (input != null) {
                    input.transferTo(destination);
                }
            }
        }
    }

    return true;
}
~~~

`destination` is owned by the caller; the repository **does not close** it because it is not a resource created by the repository. Only `input`, result set, statement, and connection are closed inside the method. If column `content` is SQL NULL, the example leaves the output stream untouched and returns `true` to indicate the row exists; the application can distinguish this case via a dedicated result type.

**When streaming data over HTTP:** if `destination` is a network response stream and a DB/connection error occurs mid-transfer, part of the body may already have been sent. Already-sent bytes cannot be recalled; the API layer must have an error-reporting strategy, size limits, timeouts, and appropriate retry behavior. Holding a connection open throughout a slow client download also has a cost, so consider transfer/buffering designs according to scale.

### 8.3. Other data types

`Blob`, `Clob`, `NClob`, `SQLXML`, `Array`, and `Ref` have driver-dependent resource management details. Some types expose a `free()` method; for objects whose ownership code has acquired, release them per contract. Do not assume holding a Java locator automatically keeps the connection valid.

Conversely, `String` and fully read Java values are usually safe to return. For XML/JSON or driver-specific objects, verify whether the returned object is a **data copy** or a **lazy view** backed by JDBC.

## 9. Using `try-with-resources` to Close in the Right Order

Common pattern:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            // Read data and create DTOs within this scope.
        }
    }
}
~~~

Java closes resources in **reverse order of declaration**:

~~~text
Opening: Connection -> PreparedStatement -> ResultSet
Closing: ResultSet -> PreparedStatement -> Connection
~~~

Even if the code contains an internal `return`, or `rs.next()`/mapper throws an exception, Java still executes the corresponding close calls. If an operation inside `try` fails and `close()` also fails, Java preserves the primary exception and attaches the close error as a **suppressed exception**.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet rs = statement.executeQuery()) {
    // ...
} catch (SQLException primary) {
    System.err.println("SQLState: " + primary.getSQLState());
    for (Throwable suppressed : primary.getSuppressed()) {
        System.err.println("Error closing resource: "
                + suppressed.getClass().getSimpleName());
    }
    throw primary;
}
~~~

There is no need to manually call `close()` again inside `finally` when resources are already managed by `try-with-resources`. Conversely, **do not ignore critical close/rollback errors** by catching every exception and returning a fake success result.

### 9.1. If you do not own the connection, do not close that connection

In a transaction managed at the service or framework layer, a repository helper may receive a `Connection` supplied by the caller:

~~~java
public static long countUsers(Connection connection)
        throws SQLException {
    try (PreparedStatement ps = connection.prepareStatement(
            "SELECT COUNT(*) FROM app_user");
         ResultSet rs = ps.executeQuery()) {

        if (!rs.next()) {
            throw new SQLException("COUNT(*) returned no results");
        }

        return rs.getLong(1);
    }
}
~~~

The helper owns and closes the `PreparedStatement`/`ResultSet` it creates; **it does not close `connection`** because the caller or transaction manager owns the connection. This convention should be stated clearly in method names, API contracts, or documentation so two layers never both assume they must close the same resource.

## 10. Connection Pools Do Not Extend JDBC Object Usability

With a pool, the following code is still wrong:

~~~java
Connection connection = dataSource.getConnection();
PreparedStatement ps =
        connection.prepareStatement("SELECT id FROM app_user");
ResultSet rs = ps.executeQuery();

connection.close(); // Returns logical connection to the pool.
rs.next();          // No longer valid to rely on.
~~~

Even though the physical connection is retained by the pool, **the borrow lease has ended**. Moreover, the pool may hand that connection to another request; keeping statements/result sets alive can cause unexpected interactions and break isolation between requests.

A well-designed repository API typically:

- Borrows a connection only when ready to run SQL.
- Reads and fully maps data while the connection remains valid.
- Closes statements/result sets in place and returns the connection to the pool promptly.
- Returns DTOs, counts, or result reports independent of the JDBC session.
- If the transaction is owned by a framework, uses the framework's connection management mechanism and does not cut the transaction lifecycle short itself.

**Do not store `Connection`, `Statement`, or `ResultSet` in static fields, singletons, HTTP sessions, or application caches** to reuse past request/transaction scope. Connection reuse is the pool's responsibility, not the repository's job via retaining proxy connections.

## 11. Transactions Impose Tighter Validity Boundaries

Closing a statement is not the only thing that invalidates resources; transaction operations can affect cursors:

- `commit()` can close or hold cursors depending on **result set holdability** and the DBMS.
- `rollback()`, severe SQL errors, or connection loss can render cursors inoperable.
- Some databases require an open transaction to stream/fetch rows; ending the transaction early leaves client-side data incomplete.
- `ResultSet.HOLD_CURSORS_OVER_COMMIT` means the driver declares support for keeping cursors across commit under its conditions; **it does not mean cursors survive closing the statement or connection**.

Example of how to check:

~~~java
DatabaseMetaData metadata = connection.getMetaData();

boolean supported = metadata.supportsResultSetHoldability(
        ResultSet.HOLD_CURSORS_OVER_COMMIT);

int actual = connection.getHoldability();
System.out.println("Can hold over commit: " + supported);
System.out.println("Current holdability: " + actual);
~~~

Checking metadata helps understand driver capabilities, yet repository APIs should still return materialized data if calling layers need to use it after the transaction.

### 11.1. Do not decouple lazy results from transactions

In a service:

~~~text
begin transaction
  repository: query and return lazy cursor/stream
end transaction
controller: iterate cursor/stream  <-- lifecycle has already ended
~~~

Even if the transaction manager does not physically close the connection immediately, the controller layer has stepped outside the transaction contract. A safe design **iterates and maps inside the transaction** or redesigns around pagination or independent batch reads.

## 12. Asynchronous Execution and Multithreading

Another mistake is passing a `ResultSet` to a `CompletableFuture` or callback that runs **after** the repository closes resources:

~~~java
// WRONG: task may run after connection has already closed.
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {

    CompletableFuture.runAsync(() -> processLater(rs));
}
~~~

`processLater(rs)` is a hypothetical helper; the main problem is handing another thread a resource dependent on a connection about to close. Beyond lifecycle issues, most JDBC operations on the same connection/result set are not safe by default for concurrent use across threads either.

**Proper approach:** The async task opens and closes its own connection **within the task's own scope**, then returns materialized DTOs.

~~~java
import java.sql.SQLException;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;

public CompletableFuture<List<UserRepository.User>> findAsync(
        Executor executor,
        UserQueryService service) {

    return CompletableFuture.supplyAsync(() -> {
        try {
            // Service manages JDBC resources itself on the worker thread.
            return service.loadUsers();
        } catch (SQLException ex) {
            throw new CompletionException(ex);
        }
    }, executor);
}
~~~

`UserQueryService.loadUsers()` in the example is an application-provided API returning materialized data. In real usage, ensure the connection is borrowed/closed **inside** `loadUsers()` or a valid transaction on that thread. Do not pass a `Connection` borrowed on a request thread into a task without a proper synchronization and lifecycle contract.

If implementing reactive APIs or server-sent events, choose libraries and transaction/resource management compatible with the reactive model; a blocking JDBC `Stream` does not naturally become a safe reactive stream merely by renaming the return type.

## 13. What Should an API Return? Comparing Options

| Return type from repository | Safety after JDBC closes | When appropriate? |
| --- | --- | --- |
| Materialized `Optional<User>` or `User` | High, if data fields no longer depend on JDBC. | Single-row queries. |
| Materialized `List<User>` | High, must bound row count and memory. | Small/medium lists, pagination. |
| `long`/`BigDecimal`/summary report | High, value already read. | COUNT, SUM, aggregation. |
| Fully read `byte[]`/`String` | Valid after JDBC closes, though may consume RAM; `byte[]` is mutable. | Small bounded LOBs. |
| Raw `ResultSet` | Low if repository closes connection; if transferring ownership, very easy to misuse. | Only infrastructure APIs with explicit resource ownership, rarely for service/controller. |
| Lazy `Stream<User>` reading `ResultSet` | Dangerous without explicit stream closing and transaction-holding contract. | Only inside specialized lifecycle-managed abstractions. |
| `InputStream` from `getBinaryStream()` | Not guaranteed usable after JDBC closes. | Prefer copying via callback/`OutputStream` inside valid scope. |
| Synchronous callback receiving per-row DTO | High if callback does not retain JDBC resources. | Exports, batch processing, large datasets. |

**The deciding factor is not the return type's name, but whether live dependencies remain.** A DTO containing a `Supplier<String>` that continues reading from `ResultSet` is also unsafe, even though the DTO class looks like a business object. Conversely, a callback processing a copied `UserRow` can be very safe when JDBC resources are managed entirely inside the repository.

## 14. Error Handling and Ensuring Correctness

A JDBC method has many points that can fail: acquiring a connection, creating a statement, binding parameters, executing SQL, `rs.next()`, mapping each column, closing resources. A good API must:

1. **Close all opened resources** when an exception occurs, preferring `try-with-resources`.
2. **Never return half-baked results as success**, unless the API contract supports partial data with explicit status.
3. **Preserve root causes**: keep `SQLException` or wrap it with cause, including `SQLState`/vendor code when needed for investigation.
4. **Never blindly retry** after write or network errors: the operation may have been partially applied.
5. **Preserve close/rollback exceptions** as supplementary info without masking the main business SQL error.
6. **Define ownership when accepting input resources**: e.g., the repository does not close an `OutputStream` or connection owned by the caller unless the contract explicitly specifies transfer.

If an API needs to distinguish "data not found" from "query failed," `Optional.empty()` should only represent **no rows**. Do not catch `SQLException` and turn it into `Optional.empty()`, as that makes a database failure look like a valid empty result.

## 15. Testing That Expired Resources Are Never Returned

Reading data only while resources are open is not enough to prove API design. Tests should cover these angles:

| Test scenario | What to verify |
| --- | --- |
| Query returning one row | DTO remains readable after repository returns and connection is closed/returned to pool. |
| No rows found | API returns `Optional.empty()` / specified result, with no resource leaks. |
| Mapper throws exception mid-way | `ResultSet`, statement, and connection are still closed; original error is preserved. |
| Fetching multiple rows | List contains complete data, without lazy `ResultSet`/suppliers. |
| Reading small BLOB | Bytes/String were copied; test size bounds and mutability if exposed via DTO. |
| Copying large BLOB | Source stream closes even if copy fails; caller owns output stream. |
| Callback fails at row N | JDBC resources close and callback-side effects are handled as partial output. |
| Transaction commit/rollback | Cursor is not accessed after transaction ends; mapped results remain valid. |
| Pool connection reuse | No JDBC resource retained from previous borrow; active connection count returns to baseline. |

You can use integration tests with a test database, a pool tracking active/idle counts, and statement/connection wrappers with counters. When testing large workloads, observe memory, connection hold time, and mid-run cancellation; an implementation that always materializes may be lifetime-safe yet lack RAM bounds.

### 15.1. Example test of behavior outside connection scope

~~~java
// Pseudocode in an integration test:
Optional<UserRepository.User> result = repository.findById(101L);

// By this point, the method has returned and resources inside the
// repository's try-with-resources block have been closed.
assertTrue(result.isPresent());
assertEquals("Lan", result.orElseThrow().name());

// Use wrapper/pool metrics to verify the connection was returned.
// There is no need—and it should not be possible—to access ResultSet from the test caller.
~~~

Tests that verify data **after the resource scope ends**, while also verifying driver/pool-side cleanup, provide real proof of the API contract—rather than merely checking that SQL ran inside the method body.

## 16. Case Study Exercise

A `GET /orders` API currently operates as follows:

~~~java
public ResultSet findOrders() throws SQLException {
    Connection connection = dataSource.getConnection();
    PreparedStatement ps = connection.prepareStatement(
            "SELECT id, total_amount FROM orders");
    return ps.executeQuery();
}
~~~

The controller iterates over `ResultSet` to convert it into JSON and forgets to close the statement. As request volume grows, the pool reports timeouts.

**Fix requirements:**

- Change the repository to `List<OrderDto> findOrders(limit, offset)`, using `PreparedStatement` with pagination in the target DBMS syntax.
- Read `ResultSet` and construct `OrderDto` inside `try-with-resources`; close the connection in the right place.
- The controller only serializes DTOs and knows nothing about `ResultSet`/`Connection`.
- For large exports, use a synchronous callback API or bounded pagination rather than returning `ResultSet` to the controller.
- Test the same endpoint when the query succeeds, returns 0 rows, fails mid-way, and runs under concurrent load; verify pool active/idle counts return to expected baselines.

~~~mermaid
flowchart LR
    A[Controller] -->|calls API| B[OrderRepository]
    B -->|borrows| C[Connection]
    C --> D[PreparedStatement]
    D --> E[ResultSet]
    E -->|maps each row| F[OrderDto List]
    F -->|returns after close| A
    E -->|close| D
    D -->|close| C
    C -->|close / return pool| G[DataSource]
~~~

The proper output of a repository is **a list of independent objects**, while the JDBC resource lifetime stays completely inside the owning layer.

## 17. Checklist for Designing JDBC Lifecycle-Safe APIs

- [ ] Identify who owns `Connection`, `Statement`, and `ResultSet`; ownership is explicitly stated in the API contract.
- [ ] Do not return `ResultSet`, `Statement`, `Connection`, or streams depending on them from a method that will close those resources.
- [ ] Read and materialize DTOs/records or Java values before the resource scope ends.
- [ ] For large queries, choose pagination or a row-by-row callback; evaluate connection hold time and memory usage.
- [ ] Do not let lazy `Stream`/`Iterator`/`Supplier` keep references to a closed result set.
- [ ] Inspect `Blob`/`Clob`/`SQLXML`/streams and release resources per the driver contract.
- [ ] Close resources with `try-with-resources`, preserving original exceptions and suppressed exceptions as needed.
- [ ] Do not unilaterally close connections owned by a transaction manager or caller.
- [ ] Do not continue using a JDBC connection/proxy after `close()` returns it to the pool.
- [ ] Do not pass JDBC resources into async work finishing after the resource scope.
- [ ] Include tests for success, empty results, exceptions, transactions, and pool reuse.
- [ ] Do not mask SQL errors with an empty list or fake-success `Optional.empty()`.

**Takeaway:** When designing JDBC APIs, make **the lifetime of returned values independent of the lifetime of connection resources**. The repository or transaction manager owns closing; outer layers work with already-read data. If streaming processing is required, place data consumption inside the open JDBC scope with explicit ownership so you neither return expired resources nor leak connections.
