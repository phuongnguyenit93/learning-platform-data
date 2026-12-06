# Role of `RowSet` and `RowSetProvider` in JDBC

In the **Offline Row Sets** chapter, the practical question is: *How can we read data from a database using JDBC, close the connection early, and still traverse and process the results in the application layer?* A standard `ResultSet` is tied to an open `Statement` and `Connection`. If the connection stays held while the UI renders, a user edits a form, or the system generates a long-running report, the number of connections borrowed from the pool can grow unnecessarily.

JDBC provides the **`RowSet`** API family, in which `CachedRowSet` supports **disconnected** operation: copying query rows into an object that can move a cursor, read, and edit data in memory after the original `ResultSet`, `Statement`, and `Connection` are closed. To create RowSet instances without depending directly on JDK-internal or vendor-specific implementation classes, Java provides **`RowSetProvider`** and **`RowSetFactory`**.

This lesson introduces the roles, relationships between interfaces, RowSet variants, creation via factory, an example using `DataSource` + `PreparedStatement` + `CachedRowSet.populate(...)`, as well as limitations around memory, stale data, change synchronization, transactions, and driver portability.

## 1. What Is `RowSet`, and How Does It Differ from `ResultSet`?

`javax.sql.RowSet` is an interface that **extends `java.sql.ResultSet`** and the JavaBeans component model. Beyond accessing rows and columns like `ResultSet`, a RowSet can configure properties such as the SQL statement, parameters, URL, or data source name; it also supports registering `RowSetListener` instances to observe events.

However, **not every RowSet operates offline**. `RowSet` is an umbrella concept, while whether it maintains a connection or stores detached data depends on the implementation:

| Characteristic | Standard `ResultSet` | `JdbcRowSet` | `CachedRowSet` |
| --- | --- | --- | --- |
| Creation | `Statement.executeQuery()` | Via `RowSetFactory.createJdbcRowSet()` | Via `RowSetFactory.createCachedRowSet()` |
| DB connection | Usually attached to statement/connection | **Connected**: keeps DB access capability while active | **Disconnected** after data is loaded |
| Self-configure and execute query | Through `Statement` | Has `setCommand(...)`, `execute()` | Can `populate(ResultSet)` or `execute()` once configured |
| Traverse data after closing source connection | Cannot rely on a closed `ResultSet` | Not suitable for disconnection goals | Yes, over the data loaded in memory |
| Local edits do not immediately update DB | Not its primary purpose | Operates over DB connection | Yes, but requires separate synchronization to write back to DB |

Some drivers support bi-directional scrollable or directly updatable `ResultSet` instances, but that **does not turn `ResultSet` into an offline copy**. When `Connection` closes, a `ResultSet` depending on it is no longer a safe place to access data.

### Basic Processing Flow

```text
                  JDBC with an open connection
 DataSource -> Connection -> PreparedStatement -> ResultSet
                                                   |
                                                   | populate(...)
                                                   v
                                              CachedRowSet
                                                   |
                    close ResultSet / Statement / Connection
                                                   |
                                                   v
                                traverse or edit data offline
                                                   |
                                 sync back to DB only when requested
```

`CachedRowSet` is a **data snapshot** at load time, not a mechanism that automatically receives new updates from the DB. Re-reading the snapshot minutes later will not show a record just inserted by someone else unless the application reloads the data through an appropriate method.

## 2. Common Standard RowSet Types

Key interfaces reside in the `javax.sql.rowset` package; the root `RowSet` interface is in `javax.sql`.

| Type | Primary Role | When to Consider |
| --- | --- | --- |
| `JdbcRowSet` | Wraps **connected** `ResultSet` usage, adding JavaBeans interface and RowSet events | Applications needing the RowSet API while operating directly over a connection |
| `CachedRowSet` | Holds rows and metadata in memory, allowing use **after disconnecting** | Forms, lookup data, or moderate result sets needed outside the connection scope |
| `WebRowSet` | Extends CachedRowSet to read/write data and metadata in standard RowSet XML format | Exchanging a snapshot via XML or integrating legacy systems |
| `FilteredRowSet` | Provides filtering of visible rows via a `Predicate` | Need a conditional view over a RowSet without necessarily re-querying the DB |
| `JoinRowSet` | Supports combining data from multiple RowSets based on *match columns* | Handling small result sets from multiple sources under supported join rules |

`FilteredRowSet`, `JoinRowSet`, and `WebRowSet` **do not replace** the SQL query engine. Filtering or joining on the Java side can use more memory and cannot leverage DB indexes/optimizers. If you simply need rows matching a condition or joining large datasets, it is usually best to do it in SQL with `WHERE`/`JOIN`.

`JdbcRowSet` is also not an offline variant. Do not pick it merely because of the word `RowSet` when the goal is to close the connection as early as possible.

## 3. What Are the Roles of `RowSetProvider` and `RowSetFactory`?

**`RowSetProvider`** is the standard entry point to locate and create a `RowSetFactory`. **`RowSetFactory`** is the factory interface providing methods to create each RowSet type. As a result, code depends only on public APIs instead of instantiating internal implementation classes with `new`.

```java
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.FilteredRowSet;
import javax.sql.rowset.JdbcRowSet;
import javax.sql.rowset.JoinRowSet;
import javax.sql.rowset.RowSetFactory;
import javax.sql.rowset.RowSetProvider;
import javax.sql.rowset.WebRowSet;

RowSetFactory factory = RowSetProvider.newFactory();

CachedRowSet cached = factory.createCachedRowSet();
JdbcRowSet connected = factory.createJdbcRowSet();
FilteredRowSet filtered = factory.createFilteredRowSet();
JoinRowSet joined = factory.createJoinRowSet();
WebRowSet web = factory.createWebRowSet();

// Close objects when no longer needed.
cached.close();
connected.close();
filtered.close();
joined.close();
web.close();
```

This is an API-recognition example; in real applications, **create only the type needed** and prefer `try-with-resources`. Factory methods may throw `SQLException` when the corresponding implementation cannot be created.

A better example when a CachedRowSet is needed:

```java
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.RowSetProvider;

try (CachedRowSet rows = RowSetProvider.newFactory()
        .createCachedRowSet()) {
    // Populate or configure rows, then use.
}
```

`RowSetProvider.newFactory()` uses a mechanism to select an implementation from service-provider configuration or the Java environment's default. Java also provides the overload `newFactory(String factoryClassName, ClassLoader cl)` to specify a factory class explicitly when controlling the implementation. Provider discovery order and support scope should be verified against the JDK version in use.

**Do not depend directly on an internal class**, such as classes under `com.sun.rowset`. These classes are not API abstractions applications should rely on; availability and access rules may change across runtimes or module packaging.

### When Using the Java Platform Module System

In applications with `module-info.java`, you must declare the modules corresponding to the RowSet API:

```java
module example.jdbc.rowset {
    requires java.sql;
    requires java.sql.rowset;
}
```

The module name `java.sql.rowset` differs from the package name `javax.sql.rowset`. Projects running on the standard classpath may not need to declare `module-info.java`.

## 4. Populating `CachedRowSet` from `ResultSet` and Closing the Connection

Consider a books table:

```sql
CREATE TABLE book (
    id             BIGINT PRIMARY KEY,
    title          VARCHAR(200) NOT NULL,
    published_year INTEGER NOT NULL
);
```

The application needs to retrieve books published from a certain year onward and return the results to the UI-rendering layer **without holding a connection**.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.RowSetProvider;

public final class BookRepository {
    private final DataSource dataSource;

    public BookRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public CachedRowSet findSince(int year) throws SQLException {
        String sql = """
                SELECT id, title, published_year
                FROM book
                WHERE published_year >= ?
                ORDER BY id
                """;

        CachedRowSet snapshot = RowSetProvider.newFactory()
                .createCachedRowSet();
        try {
            try (Connection connection = dataSource.getConnection();
                 PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setInt(1, year);
                try (ResultSet rs = ps.executeQuery()) {
                    snapshot.populate(rs);
                }
            }
            return snapshot; // Connection is closed; snapshot stays open.
        } catch (SQLException | RuntimeException failure) {
            try {
                snapshot.close();
            } catch (SQLException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }
}
```

In this pattern, ownership of the `CachedRowSet` **is transferred to the caller** on success; if loading fails, the repository closes the snapshot and attaches any close failure as a *suppressed exception*. Do not place `snapshot` itself in a `try-with-resources` inside the method returning it, because doing so closes the object before the caller receives it. Even though the query reads data from JDBC, `snapshot` keeps the rows in memory and remains usable after the connection is returned to the pool.

### Caller Using Results Completely Offline

```java
BookRepository repository = new BookRepository(dataSource);

try (CachedRowSet books = repository.findSince(2020)) {
    books.beforeFirst();
    while (books.next()) {
        long id = books.getLong("id");
        String title = books.getString("title");
        int year = books.getInt("published_year");

        System.out.printf("%d - %s (%d)%n", id, title, year);
    }
}
```

Here `Connection`, `PreparedStatement`, and `ResultSet` were closed **before** the caller began iterating through the data. The caller closes `CachedRowSet` when finished. If the query returns many rows, `CachedRowSet` can hold a large amount of data on the heap: prefer `WHERE`, result limits, or pagination in SQL instead of loading an entire table.

## 5. Why Not Use `JdbcRowSet` When Offline Behavior Is Needed?

`JdbcRowSet` fits a **live connection** model better, even though it implements the RowSet interface and supports JavaBeans. An example:

```java
import java.sql.SQLException;
import javax.sql.rowset.JdbcRowSet;
import javax.sql.rowset.RowSetProvider;

public static void printOneBook(
        String jdbcUrl, String username, String password, long bookId)
        throws SQLException {
    try (JdbcRowSet rows = RowSetProvider.newFactory()
            .createJdbcRowSet()) {
        rows.setUrl(jdbcUrl);
        rows.setUsername(username);
        rows.setPassword(password);
        rows.setCommand("SELECT id, title FROM book WHERE id = ?");
        rows.setLong(1, bookId);
        rows.execute();

        while (rows.next()) {
            System.out.println(rows.getString("title"));
        }
    }
}
```

Credentials and passwords in the example are **parameters supplied by a secure configuration layer**, never hard-coded in source code or written to logs. `JdbcRowSet` requires a connection source configuration compatible with the driver; centralized `DataSource` management and connection pooling are often more convenient in typical web architectures.

After `rows.execute()`, the RowSet can use the DB connection for traversal and updates; it must not be treated as an offline snapshot. `close()` must be called to release resources. If the application merely wants to read a small dataset and close the connection, `PreparedStatement` + `CachedRowSet.populate(...)` as shown in the previous section is usually clearer.

## 6. Properties, Events, and JavaBeans Characteristics of `RowSet`

`RowSet` is designed not only as a row collection but also as a JavaBeans component: it has configurable properties and an event mechanism for other classes to observe.

Some related methods:

- `setCommand(sql)`, `setInt(index, value)`, `execute()`: support configuring and executing SQL in RowSet types implementing that mechanism.
- `setUrl(...)`, `setDataSourceName(...)`, `setUsername(...)`, and `setPassword(...)`: used when the RowSet needs to open connections itself; calling setters does not mean a connection is opened immediately.
- `addRowSetListener(...)` and `removeRowSetListener(...)`: manage listeners.
- `getMetaData()`: returns metadata for the result-set columns, similar to how `ResultSetMetaData` provides column types and labels.

A `RowSetListener` has three callbacks:

```java
import javax.sql.RowSetEvent;
import javax.sql.RowSetListener;

RowSetListener listener = new RowSetListener() {
    @Override
    public void cursorMoved(RowSetEvent event) {
        System.out.println("RowSet cursor changed");
    }

    @Override
    public void rowChanged(RowSetEvent event) {
        System.out.println("A row was changed");
    }

    @Override
    public void rowSetChanged(RowSetEvent event) {
        System.out.println("RowSet contents changed");
    }
};

cached.addRowSetListener(listener);
// When no longer needed:
cached.removeRowSetListener(listener);
```

This snippet assumes `cached` is an open `CachedRowSet`. Listeners receive events driven by RowSet operations; this is not a subscription mechanism to receive **live DB changes written by other transactions**. Do not use listeners in place of polling, CDC, or database notification mechanisms.

`RowSet` and implementations such as `CachedRowSet` have mutable cursor state and mutable data. The same instance should not be shared across requests/threads without a synchronization strategy. It is usually simpler to create a separate snapshot per unit of work.

## 7. Offline Editing and Synchronizing Back to the Database

A `CachedRowSet` can be used to **edit data locally** through methods closely resembling an updatable `ResultSet`:

```java
// cached is populated from table book and the cursor can move.
cached.beforeFirst();
if (cached.next()) {
    cached.updateString("title", "Updated book title");
    cached.updateRow(); // Edits inside the CachedRowSet copy.
}
```

**`updateRow()` on CachedRowSet does not mean the DB has been updated.** Edits remain in the offline object; to write back to the DB, the implementation must have an appropriate synchronization mechanism. For standard `CachedRowSet`, `acceptChanges()` or `acceptChanges(Connection)` are the methods that attempt to synchronize changes through a `SyncProvider`.

Information typically required for this process:

| Information | Purpose |
| --- | --- |
| `setTableName("book")` | Identifies the target table when the implementation needs to generate sync statements |
| `setKeyColumns(new int[]{1})` | Identifies key columns to locate the right row; 1-based column positions in the RowSet |
| Original values and modified data | Detects changes/conflicts according to the synchronization provider's strategy |
| `Connection` or data source configuration | Allows the writer to access the DB during synchronization |
| `SyncProvider` | Determines sync behavior, locking level, and conflict detection provided by the implementation |

Conceptual example:

```java
cached.setTableName("book");
cached.setKeyColumns(new int[] {1});

// After editing data in cached, sync if a suitable SyncProvider is available.
// This should be placed within the application's transaction control flow.
cached.acceptChanges(connection);
```

Do not call this as an "offline writes are automatically safe" solution. `acceptChanges(...)` can throw `javax.sql.rowset.spi.SyncProviderException` when conflicts occur; some implementations provide `SyncResolver` to inspect conflicting rows/columns. How conflicts are detected and resolved, how transactions are managed, and what SQL is generated **depend on the implementation and DB**. Before production use, test updates, inserts, deletes, primary keys, triggers, and cases where data has been modified by someone else.

In particular, a snapshot from a few minutes ago may contain **stale values**. If another transaction updated the same row while the user was editing offline, pushing changes to the DB requires conflict-detection rules (such as optimistic locking with `version` or comparing original values), never silently overwriting someone else's changes.

For critical CRUD business flows, a more transparent alternative is often: pass a snapshot or DTO to the UI layer, and on save execute `UPDATE ... WHERE id = ? AND version = ?` with `PreparedStatement` inside a designed transaction, then check the update count. You are not forced to use `acceptChanges()` just because you used `CachedRowSet`.

## 8. When to Use `WebRowSet`, `FilteredRowSet`, and `JoinRowSet`?

### `WebRowSet`: Representing a Snapshot as XML

`WebRowSet` can write data/metadata to XML and read it back, useful for legacy system integration:

```java
import java.io.StringWriter;
import javax.sql.rowset.WebRowSet;
import javax.sql.rowset.RowSetProvider;

try (WebRowSet web = RowSetProvider.newFactory().createWebRowSet()) {
    // Valid data must be populated beforehand, e.g., populate(ResultSet).
    try (StringWriter xml = new StringWriter()) {
        web.writeXml(xml);
        System.out.println(xml.toString());
    }
}
```

This is an API illustration, not a program that produces meaningful XML without populating the RowSet first. **Do not serialize and expose an unfiltered RowSet**: the XML may contain row data, metadata, and connection properties that must not be exposed. For untrusted XML input, apply secure XML parsing policies and size limits.

### `FilteredRowSet`: Filtering a Result Set on the Java Side

`FilteredRowSet` lets you attach a `javax.sql.rowset.Predicate` via `setFilter(...)` to expose only rows matching the condition. This is useful when data is already in memory and you want to vary the view, but it does not replace a DB `WHERE` clause for large or sensitive datasets.

### `JoinRowSet`: Combining RowSets

`JoinRowSet` lets you add RowSets that have declared *match columns* and query the joined result according to implementation capabilities. It is not a full SQL engine: supported join types, ordering, and memory cost may vary. If you need to join multiple large tables, still use SQL `JOIN` and `PreparedStatement`.

## 9. Performance, Memory, Consistency, and Security

`CachedRowSet` releases the connection early, trading that for **creating a data copy on the Java heap**. The table below helps choose the right tool:

| Need | Usually Suitable Option | Caveat |
| --- | --- | --- |
| Iterate over a very large result set once | `ResultSet` with a verified fetch/streaming strategy | Connection must remain open until reading finishes |
| Load tens/hundreds of rows for processing after closing DB | `CachedRowSet` or DTO/list | Quantify memory and individual column sizes |
| Quick, single-use query inside a repository method | `PreparedStatement` + `ResultSet` | No need to add a RowSet layer without concrete benefit |
| Need JavaBeans and cursor/row events | `RowSet`/`RowSetListener` | Events are not live updates from the DB |
| Edit offline then save back | `CachedRowSet` + conflict-aware sync flow | Do not ignore transactions and lost-update risks |
| Transfer snapshot in XML format | `WebRowSet` | Data, connection properties, and XML size must be controlled |

Checklist before production use:

1. **Limit results:** use `WHERE`, pagination, and row limits; do not `populate` an entire large table.
2. **Row size:** `BLOB`/`CLOB` columns can make a snapshot unexpectedly huge. Avoid selecting large payloads when only metadata or display fields are needed.
3. **Stale snapshots:** define data expiration, reload behavior, and policy when the DB has changed.
4. **Authorization:** RowSet holds a copy of the data; closing the connection **does not remove sensitive data from memory**. Do not pass full snapshots across trust boundaries.
5. **Resources:** close RowSets after use even though they hold no DB connection; avoid keeping unbounded snapshots in HTTP sessions.
6. **Driver and implementation:** verify support for `populate`, SQL types, special columns, scrollability, synchronization provider, and error handling on the exact JDK/driver.
7. **Transactions:** a snapshot does not retain isolation beyond query execution time. For subsequent writes to remain consistent, use transactions and version checks on write.

If the business logic only needs an immutable list of `id` and `title`, converting `ResultSet` to `List<BookDto>` inside the repository is also a valid solution, often making type control easier and reducing RowSet API coupling in upper layers.

## 10. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Assuming every `RowSet` is offline | `JdbcRowSet` remains bound to a connection | Choose `CachedRowSet` for disconnected snapshots |
| Returning `ResultSet` from a method and closing `Connection` | ResultSet is no longer safe to use | Copy to CachedRowSet/DTO before closing |
| Returning a `CachedRowSet` managed by `try-with-resources` in that method | Snapshot is closed before caller receives it | Transfer close responsibility to caller; close on error branch |
| Using `new com.sun.rowset...` | Depends on internal/implementation class | Use `RowSetProvider.newFactory()` |
| Using `populate` for millions of records | Consumes heap, triggers GC, increases latency | Filter/paginate or process streaming ResultSet |
| Treating `updateRow()` as a committed SQL `UPDATE` | DB has not received offline changes | Synchronize explicitly or run PreparedStatement UPDATE |
| Calling `acceptChanges()` and ignoring conflicts | Can lose updates or leave unclear state | Handle `SyncProviderException` and transactions |
| Treating RowSetListener as DB CDC | Does not receive updates from external transactions | Use another DB sync/notification mechanism |
| Serializing an entire WebRowSet into logs or public APIs | Leaks row data and metadata | Classify data; export only authorized info |
| Sharing one CachedRowSet across multiple requests | Cursor/data can be mutated concurrently | Create separate snapshots or strictly synchronize access |

## 11. Practice: Creating an Offline Snapshot via Factory

To practice the APIs covered in this lesson:

1. **Prepare the table:** create `book(id, title, published_year)` and insert a few test rows.
2. **Create factory:** call `RowSetProvider.newFactory()` then `createCachedRowSet()`. Do not use internal implementations directly.
3. **Parameterized query:** create a `PreparedStatement` for `WHERE published_year >= ?` and bind the value with `setInt(...)`.
4. **Populate snapshot:** call `snapshot.populate(rs)` while `ResultSet` is open, then close `ResultSet`/`PreparedStatement`/`Connection`.
5. **Traverse offline:** `beforeFirst()`, `next()`, `getLong("id")`, `getString("title")`. Verify no additional connection needs to be borrowed to iterate.
6. **Compare with connected type:** create a `JdbcRowSet`, configure and run an equivalent query against a test DB; observe lifecycle differences.
7. **Test stale data:** populate the snapshot, then use another connection to update `title`. Verify the old snapshot does not change automatically; reload if you want new data.
8. **Test offline editing:** use `updateString(...)` + `updateRow()` on CachedRowSet. Verify the DB has not changed, then design an `UPDATE` statement with `version` or an appropriate sync mechanism.
9. **Measure memory:** increase row count and column size to observe limits of an in-memory snapshot; compare against mapping to DTOs or reading directly via ResultSet.

**Self-check questions:**

- Why can `CachedRowSet` be used after closing `Connection`, while `ResultSet` normally cannot?
- How do the roles of `RowSetProvider` and `RowSetFactory` differ?
- Is `JdbcRowSet` an "offline RowSet" just because it resides in the same API package?
- Why is returning a `CachedRowSet` that was closed at the end of `try-with-resources` a lifecycle bug?
- Does `updateRow()` on CachedRowSet already save changes to the DB?
- When should `CachedRowSet` be used, and when is `List<DTO>` or streaming `ResultSet` more appropriate?
- How should you handle the case where DB data changed before a user synchronizes offline edits?

**Remember:** `RowSet` is a JDBC interface family extending `ResultSet`; **`CachedRowSet`** is the typical choice for **offline** data, whereas `JdbcRowSet` still requires a connection. **`RowSetProvider`** locates `RowSetFactory` so applications can create RowSet variants without depending on internal classes. Populate the snapshot while JDBC resources remain open, assign RowSet closing ownership clearly, limit in-memory data, and design conflict detection if offline edits are to be written back to the DB.
