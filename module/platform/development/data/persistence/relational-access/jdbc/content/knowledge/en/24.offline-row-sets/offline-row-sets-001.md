# Distinguishing Connected `ResultSet` from Disconnected Data in JDBC

## 1. Why Is It Necessary to Distinguish These Two Ways of Using Data?

In **JDBC (Java Database Connectivity)** — the Java API for accessing relational databases — a program typically executes an SQL statement and then reads rows through `java.sql.ResultSet`. With this approach, `ResultSet` is tied to the JDBC statement and resource lifecycle that created it. Processing code must read the results while the associated resources remain valid.

However, an application does not always want to keep a database connection open for the entire duration of data processing. For example:

- An admin screen needs to fetch a list of records and then let the user view, filter, or paginate directly on the loaded data.
- A component needs to receive data from a repository for processing after the repository has already returned the connection to the pool.
- A task needs to copy a moderate set of records to iterate over multiple times without keeping a database cursor open.
- A desktop application may view already-loaded data while temporarily disconnected from the network.

JDBC provides two different approaches: **working directly with a `ResultSet` still attached to JDBC resources**, or **copying the data into an independent structure that can be used after closing the connection**, typically `javax.sql.rowset.CachedRowSet`.

The key point: `ResultSet` does not automatically turn into offline data just because you have read a few rows; the data must be copied or mapped **before** closing the source resources.

## 2. How Does a Connected `ResultSet` Work?

### 2.1. Relationship with `Statement` and `Connection`

A typical JDBC query flow looks like this:

~~~mermaid
flowchart LR
    A["Application"] --> B["DataSource / DriverManager"]
    B --> C["Connection"]
    C --> D["PreparedStatement"]
    D --> E["ResultSet"]
    D --> F[("Database")]
    F --> D
    E --> G["Read row by row while<br/>resources remain valid"]
~~~

After calling `PreparedStatement.executeQuery()`, the application receives a `ResultSet` to use methods such as:

- `next()` advances the cursor to the next row, returning `false` when no rows remain.
- `getLong(...)`, `getString(...)`, `getBigDecimal(...)`, and other getters read column values at the current row.
- `getMetaData()` reads metadata about the result columns.
- `close()` releases resources associated with the `ResultSet`.

`ResultSet` is usually created with type `TYPE_FORWARD_ONLY`, meaning it can only iterate forward through rows in order; `TYPE_SCROLL_INSENSITIVE` and `TYPE_SCROLL_SENSITIVE` may allow moving the cursor in other ways if supported by the driver. **Being scrollable does not mean being disconnected**: a scrollable `ResultSet` is still bound by the JDBC lifecycle.

A driver may transfer data in batches of rows, or prefetch part or all of the result set. Therefore, "connected" describes **the resource-management relationship**, not a guarantee that every `next()` call must perform a network round-trip.

### 2.2. Lifecycle and Resource Closing Rules

A `ResultSet` depends on the `Statement` that created it. When the `Statement` closes, its current `ResultSet` also closes; re-executing the same `Statement` can also close the current result. Closing the `Connection` releases associated JDBC resources, so a `ResultSet` should not be used after leaving the connection scope.

Example of direct querying and processing:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ConnectedResultExample {
    public static void printActiveCustomers(DataSource dataSource)
            throws SQLException {

        String sql = "SELECT id, email FROM customers WHERE active = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setBoolean(1, true);

            try (ResultSet resultSet = statement.executeQuery()) {
                while (resultSet.next()) {
                    long id = resultSet.getLong("id");
                    String email = resultSet.getString("email");
                    System.out.printf("%d: %s%n", id, email);
                }
            }
        }
    }
}
~~~

**Why is this correct?** Every `next()` and `getString()` call happens inside the `try-with-resources` scope while the connection, statement, and result set are open. Resources are automatically closed in reverse order of creation; when using a connection pool, `Connection.close()` typically returns the logical connection to the pool.

**Common design mistake:** creating a `ResultSet` inside a DAO and returning that object directly to the caller while the DAO has already closed the `Statement` or `Connection`. The caller may fail because the result set is already closed. Keeping the connection open just so another layer can consume the `ResultSet` also easily exhausts the pool or holds transactions open for too long.

### 2.3. When Should `ResultSet` Be Used?

When data has many rows and can be processed sequentially within the connection scope, `ResultSet` is usually appropriate. It lets the application avoid holding the entire result set in a separate collection. Actual memory usage still depends on the driver, cursor mode, `fetchSize`, transaction, and database streaming capabilities.

Calling `Statement.setFetchSize(int)` can provide a **hint** for the number of rows the driver should fetch per batch; it is not a guarantee that every driver will stream in the same way. A `ResultSet` should not be shared arbitrarily across threads, and it is not suitable for use after closing the source connection.

## 3. What Is Disconnected Data?

**Disconnected data** is data that has been copied out of a query result into a structure with an independent lifecycle. After the loading step, `ResultSet`, `Statement`, and `Connection` can be closed while that copy remains readable.

Two common options are:

1. **Mapping to a DTO or Java collection** such as `List<CustomerDto>`. This is common in repositories and web APIs; the application controls the exact fields retained.
2. **Using `CachedRowSet`** from the `javax.sql.rowset` package, a `RowSet` type that stores row/column data along with metadata in memory, supporting cursor navigation and some offline update operations.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant JDBC as Connection / ResultSet
    participant DB as Database
    participant Cache as CachedRowSet
    App->>JDBC: Open connection and run SQL
    JDBC->>DB: Execute query
    DB-->>JDBC: Result rows
    App->>Cache: populate(ResultSet)
    JDBC-->>App: Data copied
    App->>JDBC: Close ResultSet / Statement / Connection
    Note over Cache: Still holds loaded data in memory
    App->>Cache: next(), getString(), absolute()...
    Cache-->>App: Copied data
~~~

Closing the source connection **does not cause the copy to disappear**, nor does it **cause the copy to automatically update** when data in the database changes. Consistency at read time also depends on the isolation level and how the database executes the query; storing a `CachedRowSet` does not by itself create an additional transaction snapshot guarantee.

## 4. Comparison Table: `ResultSet` vs. Disconnected Data

| Criterion | JDBC-Attached `ResultSet` | Disconnected Data / `CachedRowSet` |
|---|---|---|
| Relationship with database | Used within the scope of valid JDBC resources | After full copying, the source connection can be closed |
| Where data is stored | Driver-dependent: cursor, driver buffer, or server-side | Copied dataset in application memory |
| Traversal method | Usually forward row-by-row; scrollable if type and driver support it | Can traverse forward/backward and seek rows by position on the copy |
| Application memory cost | Can be small when reading sequentially/streaming, depending on driver | Increases with row count, column count, and loaded data size |
| Connection hold duration | Throughout the entire period of using the `ResultSet` | Only needed during data loading and when synchronizing back (if any) |
| Data freshness | Depends on transaction and database during reading | Reflects data as of the last load; can quickly become stale |
| Data updates | `ResultSet` can be updatable if concurrency type/driver allows | Copy can be edited; writing back to the database is a separate step |
| Typical use cases | Large exports, sequential processing, quick reads inside DAO | Small/medium lists, offline viewing, repeated traversal |
| Resource management | Must close result, statement, and connection promptly | Must still close source resources and release the copy when done |

**Note:** `TYPE_SCROLL_INSENSITIVE` does not turn a `ResultSet` into a `CachedRowSet`. The two concepts solve different problems: *cursor navigation* versus *connection lifecycle dependency*.

## 5. How Does `CachedRowSet` Work?

### 5.1. Position in the API Hierarchy

In Java SE:

- `java.sql.ResultSet` describes result data from a JDBC query.
- `javax.sql.RowSet` extends `ResultSet` and adds JavaBeans characteristics and an event mechanism.
- `javax.sql.rowset.CachedRowSet` extends `RowSet` and supports cached data that can be used while disconnected.
- `javax.sql.rowset.RowSetProvider` provides a way to create `RowSet` implementations via a factory.

Not every `RowSet` is offline. For example, `javax.sql.rowset.JdbcRowSet` is a **connected** type that wraps a `ResultSet`, whereas `CachedRowSet` is designed for the disconnected model. Types such as `WebRowSet`, `FilteredRowSet`, and `JoinRowSet` support specialized ways of representing, filtering, or combining data.

Since Java 9, `ResultSet` and `RowSet` belong to module `java.sql`, while `javax.sql.rowset.CachedRowSet` and `RowSetProvider` belong to module `java.sql.rowset`. If using Java named modules, the corresponding module dependencies must be declared.

### 5.2. Example: Load into `CachedRowSet`, Close Connection, Then Read

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.RowSetProvider;

public final class DisconnectedRowSetExample {
    public static void printSnapshot(DataSource dataSource)
            throws SQLException {

        String sql = "SELECT id, email FROM customers WHERE active = ?";

        try (CachedRowSet cached =
                     RowSetProvider.newFactory().createCachedRowSet()) {

            // Phase 1: load a copy while Connection and ResultSet are open.
            try (Connection connection = dataSource.getConnection();
                 PreparedStatement statement = connection.prepareStatement(sql)) {

                statement.setBoolean(1, true);
                statement.setMaxRows(100); // Limit loaded data for this example.

                try (ResultSet resultSet = statement.executeQuery()) {
                    cached.populate(resultSet);
                }
            } // ResultSet, PreparedStatement, Connection are all closed.

            // Phase 2: read the copy without needing the source Connection.
            cached.beforeFirst();
            while (cached.next()) {
                System.out.printf("%d: %s%n",
                        cached.getLong("id"),
                        cached.getString("email"));
            }
        }
    }
}
~~~

Key points to note:

1. `CachedRowSet` is created first; `populate(resultSet)` **copies** the data while `ResultSet` is open.
2. After the inner `try` block finishes, the source JDBC resources are already closed.
3. `cached.beforeFirst()` and `cached.next()` still operate on internal data without re-querying the database.
4. `cached.close()` is also important to release resources of the copy; `try-with-resources` invokes it automatically at the end.

The example assumes there is a `customers` table with columns `id`, `email`, `active` and a configured `DataSource`. `setMaxRows(100)` is used to reduce the amount of retrieved data; real applications should still design **filtering and pagination in SQL** to manage volume, because caching an entire large table can cause memory pressure.

### 5.3. Creating a RowSet and Executing the Query Directly

In addition to `populate(ResultSet)`, `CachedRowSet` also supports configuring the SQL statement, parameters, and connection source to call `execute()` and then operate disconnected. This approach depends on the `RowSet` implementation and configuration.

Processing flow idea:

~~~text
CachedRowSet + command/parameters + connection info
    -> execute() loads data from database
    -> stores rows and metadata in cache
    -> navigate/edit cache after disconnecting
~~~

For applications using `DataSource`/DI that want exact control over the query, the `populate(ResultSet)` example is usually more transparent because obtaining the connection, executing SQL, and closing resources are all explicit.

## 6. Offline Data Does Not Mean Automatic Write-Back to the Database

After loading a `CachedRowSet`, you can update the copy using `ResultSet`-equivalent methods such as `updateString(...)` followed by `updateRow()`. However:

- `updateRow()` on `CachedRowSet` primarily updates **the row state in the copy**; it must not be interpreted as having successfully written to the database.
- To synchronize back, `CachedRowSet` provides `acceptChanges()` or `acceptChanges(Connection)`. Synchronization depends on the `SyncProvider`, row-identifying metadata, access permissions, and data source configuration.
- Between loading and synchronizing, someone else may have modified or deleted the same record. Synchronization can fail and throw `SyncProviderException`, requiring a conflict resolution strategy.
- Synchronizing multiple changes back to the database is a real operation that can raise errors or require a transaction; it should not be assumed to always be atomic or equivalent to a single simple SQL statement.

Example state flow:

~~~mermaid
flowchart TD
    A["Load data into CachedRowSet"] --> B["Read / edit rows on copy"]
    B --> C{"Need to write back?"}
    C -- "No" --> D["Use snapshot data then close RowSet"]
    C -- "Yes" --> E["acceptChanges() via SyncProvider"]
    E --> F{"Sync succeeded?"}
    F -- "Yes" --> G["Database receives changes"]
    F -- "Error / conflict" --> H["Verify state, resolve conflict, reload if needed"]
~~~

If the goal is only to return data for display, you **do not need** to synchronize `CachedRowSet` back. For normal business updates, executing `INSERT`/`UPDATE`/`DELETE` directly with `PreparedStatement` inside an explicitly managed transaction is usually easier to control and test.

## 7. Alternative: Mapping `ResultSet` to a DTO or `List`

**Disconnected data** is a *way of managing data lifecycle*, not a requirement to use `CachedRowSet`. In web applications or services, mapping results to appropriate Java types is often the clearer choice:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class CustomerEmailRepository {
    private final DataSource dataSource;

    public CustomerEmailRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<String> findActiveEmails() throws SQLException {
        List<String> emails = new ArrayList<>();
        String sql = "SELECT email FROM customers WHERE active = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBoolean(1, true);

            try (ResultSet resultSet = statement.executeQuery()) {
                while (resultSet.next()) {
                    emails.add(resultSet.getString("email"));
                }
            }
        }
        return emails; // Data remains usable after Connection is closed.
    }
}
~~~

`List<String>` is a copy holding the read values, carrying no cursor or `Connection`. Once the repository returns, the data remains usable. If you need to prevent caller modification of the collection, you can return an unmodifiable copy such as `List.copyOf(emails)` when guaranteed not to contain `null` elements; alternatively, you can design immutable DTOs.

Quick comparison of the two offline data forms:

| | `CachedRowSet` | DTO / collection |
|---|---|---|
| Data shape | Tabular/row/column structure and SQL metadata | Meaningful domain/business types |
| Processing API | Cursor navigation, column getters, cache update capability | Collections/streams and domain type methods |
| JDBC sync capability | Has `acceptChanges` API with conditions and limitations | Updates via explicit repository/service methods |
| Best suited for | Data tools, result-set browsing/editing UIs, JDBC RowSet needs | APIs, services, domain models, general application code |

## 8. Trade-Offs of Disconnecting

### 8.1. Memory and Record Count

Copying rows into a `CachedRowSet` or `List` consumes memory proportional to row count and column sizes. `BLOB`/`CLOB` columns, long text data, or results with hundreds of thousands of records can cause significant heap pressure. If you need to export large datasets, consider reading sequentially and writing straight to the destination within the connection scope, or splitting queries with explicit limits.

### 8.2. Freshness and Consistency

Once a cache is created, any external changes are **not automatically reflected** in the cache. For example: an application loads inventory at 10:00; someone else sells items at 10:01; the stale copy must not be treated as authoritative stock to confirm an order at 10:05.

Disconnecting does not replace isolation, optimistic locking, version checks, transactions, or database constraints. Any business decision requiring the latest data must be re-verified at update time.

### 8.3. Connection Lifetime and Load Latency

`CachedRowSet` helps **shorten the period a connection is held** when many subsequent reads happen in the application. In return, the application pays the cost of copying the entire target result set before offline processing. A sequentially processed `ResultSet` may be better suited for very large datasets or when repeated traversal is unnecessary.

### 8.4. Sensitive Data

When data is copied out of the database, sensitive information remains in application memory even after the connection closes. Fetch only required columns, limit cache size and lifetime, and control logging and serialization. "Disconnected" does not mean the data has been erased or is safe to share.

## 9. Scenarios for Choosing an Approach

| Scenario | Typically Suitable Option | Reason |
|---|---|---|
| Read and compute per row over a very large result set | Sequential `ResultSet` traversal | May avoid duplicating every row into application memory |
| Repository returns data to service/API after closing connection | DTO / collection | Clear data contract, does not leak JDBC resources |
| Java tool needs to load a small result set, traverse repeatedly, and inspect columns flexibly | `CachedRowSet` | Provides tabular data and an independent cursor |
| Tool with temporary offline viewing capability when disconnected | `CachedRowSet` or dedicated cache/DTO | Can continue viewing the already-loaded copy |
| Need to guarantee latest balance/inventory when writing | Database query and transaction | Offline data may already be stale |
| Need to update loaded rows and synchronize later | `CachedRowSet` if appropriate sync is supported, or DTO + explicit command | Must handle row identity, versions, and conflicts |

## 10. Common Misconceptions

**"If I use `TYPE_SCROLL_INSENSITIVE`, can I close the connection and keep reading?"** No. Cursor scrollability does not remove JDBC lifecycle constraints.

**"If the driver already fetched the whole result into RAM, will `ResultSet` still be readable after closing `Statement`?"** No. Even if the driver buffers data internally, the `ResultSet` contract remains bound to its source resources; closing `Statement` closes its `ResultSet`.

**"Is every `RowSet` offline?"** No. `JdbcRowSet` is an example of a connected RowSet, while `CachedRowSet` serves the disconnected model.

**"Does `CachedRowSet.updateRow()` already update the database?"** No. A separate synchronization step is required to write back, and conflicts can still occur.

**"With `CachedRowSet`, do I no longer need to close resources?"** No. You must close `ResultSet`/`Statement`/`Connection` after copying and release `CachedRowSet` when finished.

**"Is disconnected data always faster?"** No. It trades connection hold time for copying overhead, memory consumption, stale-data risk, and potentially complex synchronization.

## 11. Self-Check Questions

1. A DAO method uses `try-with-resources` to close `Connection` before returning. Why is returning `ResultSet` from that method error-prone? What type should be returned instead?
2. Both objects allow calling `absolute(10)`. One is a scrollable `ResultSet` and the other is a `CachedRowSet`. What is the biggest difference regarding connection lifecycle?
3. Once a `CachedRowSet` has been populated with data, the database modifies a record. Does `CachedRowSet.next()` automatically see the new data?
4. When iterating over 1 million rows to export CSV, would you choose `ResultSet` or `CachedRowSet`? Which driver and database details should you verify?
5. When editing data in `CachedRowSet`, which operation only modifies the copy, and which step actually attempts to synchronize back to the database?

**Key takeaway:** `ResultSet` is a JDBC query cursor whose lifecycle is tied to the resources that created it. To make data usable after the connection closes, **copy the data first** into a DTO/collection or `CachedRowSet`. The copy is allowed to outlive the connection, but you must manage memory, data freshness, and synchronization if edits occur.

### Official References

- [Java SE 21 — `java.sql.ResultSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/ResultSet.html)
- [Java SE 21 — `javax.sql.RowSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/RowSet.html)
- [Java SE 21 — `javax.sql.rowset.CachedRowSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql.rowset/javax/sql/rowset/CachedRowSet.html)
- [Java SE 21 — `javax.sql.rowset.RowSetProvider`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql.rowset/javax/sql/rowset/RowSetProvider.html)
- [Java SE 21 — `javax.sql.rowset.JdbcRowSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql.rowset/javax/sql/rowset/JdbcRowSet.html)
