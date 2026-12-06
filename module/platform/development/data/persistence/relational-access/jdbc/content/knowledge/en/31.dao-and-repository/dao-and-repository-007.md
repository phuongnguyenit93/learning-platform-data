# Avoiding Returning Closed ResultSets or Disconnected Data Streams

## Learning objectives

In Java applications using **JDBC**, the **DAO (Data Access Object)** or **Repository** layer typically owns database access: acquiring a `Connection` from a `DataSource`, preparing a `PreparedStatement`, reading a `ResultSet`, mapping rows into business data, and closing resources. A very common design bug is **returning a raw `ResultSet`, `InputStream`, `Reader`, or lazy JDBC-backed `Stream<T>`** out of a method after the `Connection` or `Statement` that created it has already been closed.

The failure goes beyond a `"ResultSet closed"` `SQLException`. It can truncate reads mid-stream, pin connection pool handles for too long, break file downloads, leak cursors, stretch transactions, or produce driver-dependent behavior: an eager-buffering setup may appear to work by coincidence while another environment fails when switching to streaming fetches.

This lesson in the **DAO and Repository** chapter shows how to define **resource ownership contracts** so repository callers **need not manage** `ResultSet` lifecycles, while still handling large JDBC results across drivers, `DataSource`, `PreparedStatement`, `ResultSet`, transactions, and LOB data.

After this lesson, you can:

- Explain the lifecycle dependencies across `Connection`, `Statement`, `ResultSet`, and column streams.
- Spot anti-patterns that return closed or connection-bound JDBC objects.
- Return **DTOs/records, `Optional<T>`, or mapped lists** instead of raw `ResultSet` objects.
- Design **callback** APIs to process multi-row datasets while JDBC resources stay open.
- Copy `Blob`/`Clob` data via `InputStream`/`Reader` with proper cleanup ordering instead of returning expired locators.
- Decouple large payloads from connection hold times using pagination or spooling.
- Handle mid-read failures, cancellations, and resource lifecycle tests with a connection pool.

## 1. Lifecycle hierarchy in JDBC

When a repository executes a query:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
         "SELECT id, name FROM customers WHERE id = ?")) {

    ps.setLong(1, customerId);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            // Read and map data while resources remain open.
        }
    }
}
```

There are multiple resource tiers:

| Resource | Created From | Usually Depends On | Ends With |
| --- | --- | --- | --- |
| `Connection` | `DataSource.getConnection()` | Pool, session, and DBMS | `close()`, usually returning handle to pool |
| `Statement` / `PreparedStatement` | `Connection` | Connection and SQL state | `close()` |
| `ResultSet` | `executeQuery()` or other statement APIs | Statement, cursor, and sometimes transaction | `close()` |
| `InputStream`/`Reader` from `ResultSet` | `getBinaryStream()`/`getCharacterStream()` | ResultSet/driver/cursor | `close()` before ResultSet closes |
| `Blob`/`Clob`/`NClob` | `getBlob()`/`getClob()` | Driver, session, locator, and sometimes transaction | `free()` after reading finishes |
| `Array`/`SQLXML` | Corresponding JDBC getters | Driver and associated resources | `free()` when done |

**Lower-level resources cannot be assumed to outlive their parent resources.** Closing a `Statement` normally closes its active `ResultSet`. Closing a `Connection` invalidates statements and result sets derived from it under the JDBC contract. A result set may also close when its statement is re-executed or under other closing conditions.

With a connection pool, calling `connection.close()` on a **logical connection** returns ownership to the pool. It **does not** keep an old cursor alive for the caller to keep reading: the pool can reset the transaction and hand the physical session to another request.

```mermaid
flowchart TD
    A["DataSource / connection pool"] --> B["Connection"]
    B --> C["PreparedStatement"]
    C --> D["ResultSet"]
    D --> E["Column InputStream / Reader"]
    D --> F["Blob / Clob locator"]
    F --> G["Locator stream"]
    G --> H["Finish reading, close stream"]
    E --> H
    H --> I["Free locator if present"]
    I --> J["Close ResultSet"]
    J --> K["Close Statement"]
    K --> L["Commit / rollback per ownership"]
    L --> M["Close / return Connection"]
```

This illustrates a **conservative cleanup order**: when using an explicit transaction, finish reading and close cursors before ending the transaction, and close the connection last. For short auto-commit queries, transaction boundaries may be handled differently by the DBMS/driver.

### 1.1. Why might the bug not show up on a developer machine?

JDBC drivers employ different fetch strategies:

- **Full client buffering:** may pull most or all rows before returning control to Java.
- **Server-side cursors / chunked fetching:** reading subsequent rows requires an active connection, cursor, or transaction.
- **LOB streaming:** reading large contents may trigger ongoing round trips after the getter returns.
- **Proxy objects:** the Java variable holds a handle to internal driver state, not an independent copy.

If returning a `ResultSet` after closing the connection "happens to work" under one local setting, **that is not a portable contract**. Never build an API around that behavior.

## 2. Anti-pattern: returning a ResultSet and closing resources

A common broken pattern:

```java
// WRONG: method returns ResultSet while closing statement and connection.
public ResultSet findAll() throws SQLException {
    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(
             "SELECT id, name FROM customers ORDER BY id")) {
        return ps.executeQuery();
    } // c and ps close before caller ever calls rs.next().
}
```

The caller receives a `ResultSet` without owning the resources backing it.

```java
try (ResultSet rs = repository.findAll()) {
    while (rs.next()) { // May throw SQLException: ResultSet closed.
        System.out.println(rs.getString("name"));
    }
}
```

**Skipping cleanup inside the repository is also not a good fix:**

```java
// ALSO WRONG: unclear who is responsible for closing resources.
public ResultSet findAllUnsafe() throws SQLException {
    Connection c = dataSource.getConnection();
    PreparedStatement ps = c.prepareStatement(
        "SELECT id, name FROM customers");
    return ps.executeQuery();
}
```

This second version hides both `Connection` and `PreparedStatement` from the caller. The caller only knows to close `ResultSet`, so connections remain checked out of the pool. Under repeated requests, the service risks **pool exhaustion**.

### 2.1. The ownership rule

> **Whoever creates or borrows a resource must know who closes it, when it closes, and how exceptions are handled.**

In standard applications, the cleanest approach is **having the repository open and close JDBC resources, returning only detached business data**. If an architecture deliberately returns a live resource, it requires an explicit ownership contract, a wrapper managing all underlying resources, and mandatory `close()` discipline—an advanced choice to avoid in general-purpose APIs without bounded lifecycles.

## 3. Preferred design: map ResultSet into independent DTOs

For queries returning one row or a modest number of rows, the repository should convert rows into **records/DTOs** before closing the connection.

Assume this schema:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL,
    email VARCHAR(255),
    active BOOLEAN NOT NULL
);
```

This DDL is illustrative; boolean types and table syntax may need adjustment for your DBMS. The Java code below uses **Java 17+** for `record`.

### 3.1. Complete example: Repository.findById

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record Customer(
        long id, String displayName, String email, boolean active
    ) {}

    public Optional<Customer> findById(long id) throws SQLException {
        String sql = """
            SELECT id, display_name, email, active
              FROM customers
             WHERE id = ?
            """;

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                Customer customer = mapCustomer(rs);

                // Primary key id guarantees one row per schema.
                if (rs.next()) {
                    throw new SQLException(
                        "Multiple rows for same id, invalid data"
                    );
                }
                return Optional.of(customer);
            }
        }
    }

    private static Customer mapCustomer(ResultSet rs)
            throws SQLException {
        return new Customer(
            rs.getLong("id"),
            rs.getString("display_name"),
            rs.getString("email"), // May be null if SQL column is NULL.
            rs.getBoolean("active")
        );
    }
}
```

`Customer` here holds only `long`, `String`, and `boolean`; no `ResultSet`, `Blob`, `Array`, or driver objects. Once `findById()` returns, the caller can freely use the DTO even after the connection returns to the pool.

```java
CustomerRepository repo = new CustomerRepository(dataSource);

CustomerRepository.Customer customer =
    repo.findById(101L).orElseThrow();

System.out.println(customer.displayName());
// No need to keep Connection/ResultSet open.
```

A `record` can still hold **references to mutable objects** if a field is `byte[]`, `List`, or a driver object. To be genuinely detached, ensure every field is copied or converted properly; `record` **does not deep-copy automatically**.

### 3.2. Data mapping guidelines

| Database Type | Return to Service Layer | Watch Out For |
| --- | --- | --- |
| Small `VARCHAR`/`TEXT` | `String` | SQL `NULL` becomes Java `null`, per contract |
| Non-null `BIGINT` | `long` | Do not confuse key 0 with SQL NULL if schema allows nulls |
| Non-null `BOOLEAN` | `boolean` | For nullable columns, check `wasNull()` or use wrapper types |
| `DECIMAL` | `BigDecimal` | Scale/precision; returned value is cursor-independent |
| `DATE`/`TIMESTAMP` | `LocalDate`/`LocalDateTime`/`Instant` by semantics | Timezones and driver support for `getObject(..., Class)` |
| Small `BLOB` | Size-bounded `byte[]` | Do not load huge BLOBs into heap |
| Large `BLOB` | Independent target (file/object store) or copy API | Never store `Blob`/JDBC stream in a DTO |
| SQL `ARRAY`/`STRUCT` | Independent Java collection/value object | Never return driver locators/types without converting and freeing |

Especially with `ResultSet.getObject()`, **the returned object is not guaranteed to be a detached DTO**: a SQL `ARRAY` column may yield a `java.sql.Array` requiring `free()`, and a `BLOB` may yield a transaction-bound `Blob`. Never place an uninspected `Object` straight into a DTO and close the connection.

## 4. Reading multiple rows: bounded `List<T>`

When results are small and explicitly bounded, return a list of DTOs:

```java
public List<CustomerRepository.Customer> findRecent(
        DataSource ds, int limit) throws SQLException {
    if (limit < 1 || limit > 500) {
        throw new IllegalArgumentException("limit must be in [1, 500]");
    }

    String sql = """
        SELECT id, display_name, email, active
          FROM customers
         ORDER BY id DESC
         LIMIT ?
        """;

    List<CustomerRepository.Customer> result = new ArrayList<>();

    try (Connection c = ds.getConnection();
         PreparedStatement ps = c.prepareStatement(sql)) {
        ps.setInt(1, limit);

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                result.add(new CustomerRepository.Customer(
                    rs.getLong("id"),
                    rs.getString("display_name"),
                    rs.getString("email"),
                    rs.getBoolean("active")
                ));
            }
        }
    }

    return List.copyOf(result);
}
```

This snippet lives **inside a class importing `java.sql.*`, `java.util.List`, `java.util.ArrayList`, and `javax.sql.DataSource`**. The query uses `LIMIT`, supported by many DBMSs though **not universal across all engines**; you may need `FETCH FIRST` or vendor syntax. No connection remains open upon return.

`List.copyOf(result)` produces a structurally unmodifiable list; `Customer` elements are immutable records given their field types. Remember an unmodifiable list **does not** mean deep immutability if elements contain mutable fields.

**Never use this pattern for millions of rows:** every DTO stays on the heap until the method returns. Even a detached `List` causes OOM if row counts and field sizes are unbounded. For large datasets, use in-scope callbacks or pagination.

### 4.1. Contract of the returned list

When designing the API, document clearly:

- The list may be empty when no rows match.
- Every element is mapped data requiring no connection.
- Ordering is guaranteed only when SQL specifies a deterministic `ORDER BY`.
- Bounds on row counts and total data size.
- How `NULL` values are represented.
- Returned data is a point-in-time read per query/transaction semantics and does not auto-refresh when the DBMS changes.

## 5. Returning `Stream<T>` from a closing ResultSet: a subtler bug

Java's `Stream<T>` is typically **lazy**. It can look natural for a repository to adapt a `ResultSet` into an iterator and return a `Stream`:

```java
// Illustrative anti-pattern: lazy stream backed by ResultSet.
public Stream<Customer> streamCustomersUnsafe() throws SQLException {
    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(
             "SELECT id, display_name FROM customers");
         ResultSet rs = ps.executeQuery()) {

        return someLazyStreamOver(rs);
        // Resources close as soon as method returns.
    }
}
```

`someLazyStreamOver(rs)` is a **hypothetical helper** showing the lifecycle flaw, not a built-in JDBC API. The caller only starts reading rows upon calling a terminal operation:

```java
Stream<Customer> stream = repo.streamCustomersUnsafe();
List<Customer> all = stream.toList(); // JDBC resources already closed.
```

Conversely, if the repository **skips closing** resources and returns a lazy Stream, the caller must close the Stream to free connection/statement/result set. Yet:

- Terminal operations like `toList()` and `forEach()` **do not automatically call `Stream.close()`**.
- Callers may short-circuit, forget `close()`, or cache the stream.
- `stream.parallel()` can concurrently access a `ResultSet` that is not thread-safe.
- Mid-stream mapping errors still require guaranteed cleanup.
- Transactions and cursors stay held for as long as the stream remains unconsumed.

**Avoid returning a live JDBC-backed `Stream<T>` as your default repository API.** If you want the Stream API, stream over **bounded materialized data** like `findRecent(100).stream()`, or build an `AutoCloseable` wrapper with explicit ownership and thorough tests.

## 6. Alternative to lazy Streams: callbacks executed inside resource scope

For large datasets processed row by row, the Repository can accept a **consumer callback** and invoke it **while the `ResultSet` remains open**, instead of returning the `ResultSet`.

### 6.1. Complete example: iterating DTOs

```java
import java.io.IOException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class CustomerScanner {
    @FunctionalInterface
    public interface RowConsumer<T> {
        void accept(T row) throws SQLException, IOException;
    }

    public record CustomerRow(long id, String name, String email) {}

    private final DataSource dataSource;

    public CustomerScanner(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public long scanActive(RowConsumer<CustomerRow> consumer)
            throws SQLException, IOException {
        Objects.requireNonNull(consumer, "consumer");

        String sql = """
            SELECT id, display_name, email
              FROM customers
             WHERE active = ?
             ORDER BY id
            """;

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(
                 sql,
                 ResultSet.TYPE_FORWARD_ONLY,
                 ResultSet.CONCUR_READ_ONLY)) {
            ps.setBoolean(1, true);
            ps.setFetchSize(200); // Hint, not a hard heap limit.

            long count = 0;
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    CustomerRow row = new CustomerRow(
                        rs.getLong("id"),
                        rs.getString("display_name"),
                        rs.getString("email")
                    );

                    consumer.accept(row);
                    count++;
                }
            }
            return count;
        }
    }
}
```

Usage:

```java
CustomerScanner scanner = new CustomerScanner(dataSource);

long scanned = scanner.scanActive(row -> {
    System.out.println(row.id() + ": " + row.name());
});
```

Benefits:

1. `ResultSet` never leaves the repository's ownership scope.
2. Callback receives only a mapped `CustomerRow`, never driver resources.
3. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` immediately when scanning completes **or if the callback throws**.
4. The callback declares `IOException`/`SQLException`, avoiding wrapping every error into `RuntimeException`.
5. `setFetchSize(200)` can enable chunked fetching when supported by driver/config; verify with real measurements.

**Important caveat:** the callback runs **while the connection is checked out**. If the callback is slow (HTTP calls, object-storage writes, waiting on users, multi-second compression), the connection stays held just as long. Never use the callback to capture `ResultSet` references or spawn async tasks that outlive the JDBC resources.

### 6.2. Callback contract

| Rule | Meaning |
| --- | --- |
| Callback runs **synchronously** with `rs.next()` loop | Repository retains control over connection lifetime |
| Callback receives detached DTOs | No JDBC getters called after ResultSet closes |
| Exception from callback aborts scan | Resources close via `try-with-resources` |
| Callback must not leak connection outward | Transaction and pool ownership stay cleanly bounded |
| No automatic rollback/commit on external sinks | If callback pushes to a broker/file, handle completion status |
| Never run callbacks in parallel over one ResultSet | Prevents unsafe multi-threaded cursor access |

A callback can collect DTOs into a list, in which case **the caller** is responsible for ensuring total items stay within memory budgets. The repository prevents JDBC resource leaks, not unbounded caller buffering.

## 7. `ResultSet.getBinaryStream` and `getCharacterStream` are lifecycle-bound too

For large binary or character columns, `ResultSet` provides:

- `getBinaryStream(column)` → `InputStream`.
- `getCharacterStream(column)` → `Reader`.
- `getBlob(column)` / `getClob(column)` → LOB objects, potentially locators.

Anti-pattern:

```java
// WRONG: returns InputStream detached from ResultSet/Connection scope.
public InputStream openDocumentUnsafe(long id) throws SQLException {
    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(
             "SELECT content FROM documents WHERE id = ?")) {
        ps.setLong(1, id);
        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return null;
            }
            return rs.getBinaryStream("content");
        }
    }
}
```

With this stream, the caller begins `read()` after `ResultSet` and `Connection` are closed. If the driver needs to fetch subsequent bytes from the DBMS, reading fails. **An `InputStream` is not automatically an independent copy** just because it uses standard Java I/O types.

### 7.1. Getter ordering matters

Per the `ResultSet` contract, streams obtained directly via getters may be **implicitly closed when another getter is invoked on the same ResultSet** or when the cursor moves. Therefore:

```java
// Read metadata before opening the LOB column stream.
long documentId = rs.getLong("document_id");
String filename = rs.getString("filename");

try (InputStream content = rs.getBinaryStream("content")) {
    if (content != null) {
        byte[] buffer = new byte[64 * 1024];
        int size;
        while ((size = content.read(buffer)) != -1) {
            output.write(buffer, 0, size);
        }
    }
}

// Call rs.next() only after the stream is consumed and closed.
```

This snippet assumes **an active scope with `ResultSet rs` and `OutputStream output`**. Do not close `output` because the caller owns it. If `content IS NULL`, the getter returns `null`; handle it per business policy rather than equating `NULL` with an empty file.

## 8. Proper pattern: copy BLOBs while the Connection stays open

Instead of returning an `InputStream`, a Repository can expose:

```text
copyDocumentTo(documentId, OutputStream output) -> bytes copied
```

This method **never returns a JDBC stream**. It owns the connection and streams content into a caller-managed destination.

### 8.1. Complete Java code

Assume table `documents(document_id BIGINT PRIMARY KEY, filename VARCHAR(...), content BLOB)`; adjust `BLOB` type per DBMS. The example uses `Blob` and an `AutoCloseable` lease wrapper so `free()` runs **after the stream closes**.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.sql.Blob;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class DocumentRepository {
    private static final int BUFFER_BYTES = 64 * 1024;

    private final DataSource dataSource;

    public DocumentRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public long copyDocumentTo(long documentId, OutputStream destination)
            throws SQLException, IOException {
        Objects.requireNonNull(destination, "destination");

        String sql = """
            SELECT content
              FROM documents
             WHERE document_id = ?
            """;

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, documentId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException(
                        "Document not found documentId=" + documentId
                    );
                }

                Blob blob = rs.getBlob("content");
                if (blob == null) {
                    throw new SQLException(
                        "Document content is SQL NULL"
                    );
                }

                // Resources close in reverse declaration order:
                // InputStream first, BlobLease (free) second.
                try (BlobLease lease = new BlobLease(blob);
                     InputStream source = blob.getBinaryStream()) {

                    byte[] buffer = new byte[BUFFER_BYTES];
                    long copied = 0;
                    int n;

                    while ((n = source.read(buffer)) != -1) {
                        destination.write(buffer, 0, n);
                        copied += n;
                    }
                    return copied;
                }
            }
        }
    }

    private static final class BlobLease implements AutoCloseable {
        private final Blob blob;

        BlobLease(Blob blob) {
            this.blob = Objects.requireNonNull(blob);
        }

        @Override
        public void close() throws SQLException {
            blob.free();
        }
    }
}
```

If `destination.write(...)` throws `IOException`, `try-with-resources` still closes the stream, calls `blob.free()`, and closes `ResultSet`, statement, and connection. If cleanup also fails, Java preserves the primary exception and records cleanup errors in `getSuppressed()`.

**Never call `destination.close()` inside the repository** when the caller owns the output. The caller might write a checksum/trailer or publish the file afterward. Document clearly who closes the output and who handles partial writes.

**Note:** `Blob` can depend on transactions. Some DBMSs/drivers require an explicit open transaction while reading locators. This example uses the connection's configured auto-commit; for DBMSs with transaction-scoped locators, wrap the read in an appropriate transaction and call `commit()/rollback()` **only after both stream and locator are released**, respecting caller ownership.

### 8.2. CLOB and NClob

For `Clob`, the pattern is analogous:

```java
java.sql.Clob clob = rs.getClob("text_content");

if (clob != null) {
    try {
        try (java.io.Reader reader = clob.getCharacterStream()) {
            char[] chars = new char[16 * 1024];
            int n;

            while ((n = reader.read(chars)) != -1) {
                writer.write(chars, 0, n);
            }
        }
    } finally {
        clob.free();
    }
}
```

This assumes `rs` and `writer` exist in a valid scope; `writer` is caller-owned. For `NClob`, use `rs.getNClob()` when supported by driver/DBMS and free it similarly.

**Never call `getBytes()` or `getSubString()` to load a multi-gigabyte LOB** into a single array or string. Chunked reading bounds **application** buffer memory, though drivers may still buffer internally depending on implementation.

## 9. If data must be returned for later use: spool to an independent resource

Callers do not always have an `OutputStream` ready upfront. For instance, a controller may stream a large file inside an async callback; if the repository returns a JDBC stream and immediately closes the connection, the callback will read from an expired stream.

One option is **spooling to a temporary file** while the connection is open:

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.SQLException;

public Path exportToTemporaryFile(long documentId)
        throws SQLException, IOException {
    Path temporary = Files.createTempFile(
        "jdbc-document-", ".bin"
    );

    boolean completed = false;
    try {
        try (OutputStream out = Files.newOutputStream(temporary)) {
            documentRepository.copyDocumentTo(documentId, out);
        }
        completed = true;
        return temporary;
    } finally {
        if (!completed) {
            Files.deleteIfExists(temporary);
        }
    }
}
```

This snippet lives inside a class holding an initialized `DocumentRepository documentRepository`. Once the method returns `Path`, **the caller owns the file**; the caller must delete it when done and never expose temporary paths to unauthorized access.

This approach:

- Copies full content **before** closing the connection.
- Lets HTTP responses stream to clients afterward **without holding a JDBC connection**.
- Trades long DB session hold times for temporary disk/storage space.
- Requires quotas, crash cleanup, filesystem permissions, path-traversal protection, and sensitive-data controls.

Instead of local disk, you can spool to intermediate object storage with proper auth and lifecycle policies. Avoid `ByteArrayOutputStream` for arbitrarily large files: it materializes a `byte[]` on the heap and risks OOM.

### 9.1. Async HTTP streaming: who owns closing time?

A frequent mistake:

```java
// Bug illustration: request handler returns and closes connection,
// while framework consumes InputStream in a later async callback.
InputStream body = repository.openDocumentUnsafe(id);
return frameworkStreamResponse(body);
```

`frameworkStreamResponse` is a **hypothetical function**, not a JDBC API. If the framework uses lazy/async streaming, consumption can run on another thread or after the handler method exits.

Safer options:

1. Perform all JDBC reading inside a callback that **fully owns connection/statement/result set** and handles client cancellation cleanup; or
2. Copy data to an independent file/store first, then let the framework stream from that detached source.

Option (1) keeps the connection occupied for the client download duration. Option (2) uses extra storage but frees the connection sooner. Measure concurrent load and choose per business needs.

## 10. Paginate instead of returning a live ResultSet for millions of rows

When queries return huge row counts, direct callbacks still have a drawback: the connection stays held until the consumer processes every row. **Pagination** lets the repository return a detached page DTO and immediately close JDBC resources.

Keyset SQL example over a stable ascending key:

```sql
-- LIMIT syntax for certain DBMSs; adjust per target DBMS.
SELECT id, display_name, email, active
  FROM customers
 WHERE id > ?
 ORDER BY id
 LIMIT ?;
```

### 10.1. Java example: repository returning a page DTO

```java
public List<CustomerRepository.Customer> pageAfter(
        DataSource ds, long afterId, int pageSize)
        throws SQLException {

    if (pageSize < 1 || pageSize > 500) {
        throw new IllegalArgumentException(
            "pageSize must be in [1, 500]"
        );
    }

    String sql = """
        SELECT id, display_name, email, active
          FROM customers
         WHERE id > ?
         ORDER BY id
         LIMIT ?
        """;

    List<CustomerRepository.Customer> page =
        new ArrayList<>(pageSize);

    try (Connection c = ds.getConnection();
         PreparedStatement ps = c.prepareStatement(sql)) {
        ps.setLong(1, afterId);
        ps.setInt(2, pageSize);

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                page.add(new CustomerRepository.Customer(
                    rs.getLong("id"),
                    rs.getString("display_name"),
                    rs.getString("email"),
                    rs.getBoolean("active")
                ));
            }
        }
    }

    return List.copyOf(page);
}
```

This snippet assumes imports for `java.sql.*`, `java.util.List`, `java.util.ArrayList`, and `javax.sql.DataSource`. It returns a **detached** list; callers can process it as slowly as needed without holding any connection.

Consumer loop:

```java
long cursor = 0L;
while (true) {
    List<CustomerRepository.Customer> page =
        pageAfter(dataSource, cursor, 200);

    if (page.isEmpty()) {
        break;
    }

    processPage(page); // Slow processing holds no Connection.
    cursor = page.get(page.size() - 1).id();
}
```

`processPage` is an application business method. **Fetching the next page only after the consumer finishes the prior page** provides natural backpressure without unbounded queues.

Important conditions:

- `id` is assumed positive, unique, and immutable. Multi-column or nullable sort keys require tailored keyset predicates.
- SQL `ORDER BY` is mandatory for deterministic page progression.
- Pages queried at different times **do not automatically form a single consistent snapshot**; concurrent inserts/updates/deletes can happen between pages.
- `pageSize` bounds row count, **not byte size**; large LOB columns need separate limits.
- If the consumer just enqueues pages into an unbounded queue and returns immediately, end-to-end backpressure disappears.
- When crash-safe exactly-once processing is required, checkpoints must tie to **confirmed sink completion**, not merely the last read ID.

## 11. Connection ownership when the service coordinates transactions

Two sound patterns exist—never mix them arbitrarily.

### Pattern A — Repository acquires and closes its own Connection

```text
service -> repository.findById(id)
             -> dataSource.getConnection()
             -> SELECT + map DTO
             -> ResultSet.close()
             -> PreparedStatement.close()
             -> Connection.close()  [return to pool]
service <- Customer record
```

Fits standalone queries or single operations whose transaction boundary lives inside the repository.

### Pattern B — Service owns the transaction and passes Connection to the DAO

```java
public CustomerRepository.Customer loadInTransaction(
        Connection connection, long id) throws SQLException {

    String sql = """
        SELECT id, display_name, email, active
          FROM customers
         WHERE id = ?
        """;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, id);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException("Customer not found");
            }
            return new CustomerRepository.Customer(
                rs.getLong("id"),
                rs.getString("display_name"),
                rs.getString("email"),
                rs.getBoolean("active")
            );
        }
    }
    // DO NOT close connection: caller owns this connection.
}
```

In Pattern B, the DAO closes only the `PreparedStatement`/`ResultSet` it created. The Service handles `commit()`, `rollback()`, and `close()` on the connection. This works well when multiple DAOs participate in **one local transaction**.

### 11.1. Transaction skeleton

```java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    try {
        // DAOs share the same Connection c.
        updateAccount(c, accountId);
        insertAudit(c, accountId);
    } catch (SQLException | RuntimeException failure) {
        try {
            c.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
        throw failure;
    }

    // Errors right at commit may leave commit status unknown.
    c.commit();
}
```

This illustrative skeleton assumes `updateAccount` and `insertAudit` are application methods. If a DAO calls `connection.close()` or `commit()` while the service is using it, the transaction boundary breaks.

**Even when the service owns the connection, DAOs still shouldn't return `ResultSet`** if callers continue using it after the service closes the transaction. Resource cleanup must have an explicit lifecycle; mapping within scope remains safest.

### 11.2. Never treat Connection as long-lived session state

Harmful practices:

- Storing `Connection` in a singleton repository field shared across requests.
- Saving `Connection` in an HTTP session or DTO to reuse after a user clicks a button.
- Caching a `ResultSet` or passing it to another thread for gradual consumption.
- Sharing one `Connection` across concurrent virtual threads without a thread-safety contract.

These practices tangle transaction state, cursors, and ownership while tying up pool handles. A local transaction never spans automatically to another connection merely because they share a service or request.

## 12. When do you need an `AutoCloseable` cursor wrapper?

Special cases—like an internal library offering a closeable `Iterator`-style **resource scope**—genuinely require passing a live cursor across methods. Then you can return **a single wrapper jointly owning**:

- `Connection`,
- `PreparedStatement`,
- `ResultSet`,
- and a `close()` method closing all of them in order.

The contract forces callers to write:

```java
try (CloseableCursor<Customer> cursor = repository.openCursor()) {
    while (cursor.hasNext()) {
        process(cursor.next());
    }
}
```

`CloseableCursor` is a **hypothetical application/library type**, not a standard JDBC/JDK interface. Implementing it safely requires handling many edge cases:

1. If preparing succeeds but `executeQuery()` throws, immediately close statement and connection.
2. If mapping a row throws midway, still close every resource.
3. If the caller exits early, `close()` must be idempotent with clear semantics.
4. If multiple `close()` calls fail, preserve all suppressed exceptions.
5. Disallow concurrent access across threads unless driver/cursor supports it.
6. Prevent usage after `close()` with explicit closed state checks.
7. If the cursor runs inside a transaction, the scope must terminate the transaction properly.
8. Include timeouts, cancellation, and leak detection; never rely on GC to return handles to the pool.
9. When exposing a Stream facade, `Stream.onClose(...)` is **optional cleanup**, never a replacement for callers calling `close()`.

Therefore, **callbacks or pagination carry far less risk** than exposing a live cursor via an API. A wrapper is a deliberate specialized tool needing thorough lifecycle tests, not a default fix for premature connection closing.

## 13. Performance and backpressure: avoid trading one bug for another

**Not returning a live `ResultSet`** does not mean loading everything into RAM. Match the API to data volume and consumer speed:

| Scale & Requirement | API Choice | Connection Hold Scope | Main Cost |
| --- | --- | --- | --- |
| Single row | `Optional<DTO>` | A few SQL calls and mapping | Small, simple |
| Few hundred rows | Bounded `List<DTO>` | Query and materialization | RAM proportional to DTO count |
| Many rows, fast consumer | Callback `forEachRow(consumer)` | Throughout the loop | Long connection hold |
| Many rows, slow consumer | `pageAfter(cursor, n)` | One borrow per page | Cross-page consistency, more round trips |
| Large LOB | `copyTo(OutputStream)` or spool | During copy | I/O and connection hold duration |
| Async HTTP streaming | Detached file/store or owned callback | Design-dependent | Cleanup and client-abort handling |
| Cursor needing transaction control | Internal `AutoCloseable` wrapper | Caller-controlled, explicit close | High complexity and leak risk |

### 13.1. Fetch size does not change ownership

`ps.setFetchSize(200)` only gives the JDBC driver a **hint** on how many rows to fetch per trip; it does not remove `ResultSet`'s need for an active connection. Some drivers also require specific cursor or transaction settings to actually fetch in batches. Never cite `fetchSize` to justify returning a closed result set.

### 13.2. Slow consumers extend connection hold times

If `scanActive()` invokes a callback writing to HTTP and the client reads slowly, a pooled connection remains pinned until the callback completes. With 20 concurrent requests and a pool size of 10, other requests stall waiting for connections even when individual SQL queries are fast.

Context-dependent mitigations:

- Cap concurrent exports.
- Split reads into independent DTO pages.
- Spool to an intermediate file or store before serving the HTTP response.
- Set timeouts/cancellation policies ensuring resources close if callbacks fail.
- Monitor connection borrow wait times, hold times, active/idle counts, and DB cursor counts.

**Never introduce an unbounded queue** to "free" the repository faster: the producer can outpace the consumer and pile DTOs into RAM. If using producer–consumer queues, bound capacity/bytes and enforce genuine backpressure.

## 14. Errors and cancellation: resources must close even on partial reads

A read loop can fail at:

- `executeQuery()`,
- `rs.next()` after thousands of rows,
- reading a column getter,
- LOB `InputStream.read()`,
- `OutputStream.write()` to HTTP/file,
- callback forwarding DTOs to another system,
- `Connection.commit()/rollback()`,
- cleanup (`ResultSet.close()`/`blob.free()`/`Connection.close()`).

Using `try-with-resources` on `AutoCloseable` objects ensures the JVM closes resources **even when unwinding from an exception**. When both main work and cleanup fail, cleanup exceptions attach to `getSuppressed()` on the primary exception; preserve these safely for controlled diagnostics.

### 14.1. When a consumer stops early

A callback can intentionally throw to abort early, though avoid using exceptions for normal control flow when an API returning a continue/stop signal works cleanly. Either way, the repository must close the cursor and connection.

For long-running cancellations:

- Check deadlines and cancellation flags at safe points.
- Consider `Statement.setQueryTimeout(...)`, statement cancel, and driver network timeouts.
- Do not assume `Thread.interrupt()` halts JDBC immediately across every driver.
- Never report "transaction rolled back" merely because a request was canceled; terminate the transaction per contract and check rollback errors.
- If a data sink already received partial bytes, DB rollback **cannot recall** bytes already written externally.

### 14.2. Commit errors differ from query errors

If a service performs DML inside a transaction and `commit()` throws a network error, the database may have committed without Java receiving confirmation. Never automatically rerun the operation with a new request ID. Reconcile using business/idempotency keys and retry only under defined rules.

Resource-lifecycle failures must never cause the app to swallow `SQLException` and return an empty list: an empty list means **no data**, not **unable to read data**.

## 15. Testing to catch closed-ResultSet/stream bugs

Do not just verify that the repository works while connections happen to stay open locally. Test with real DBMSs/drivers or resource-tracking test doubles.

### 15.1. Basic test matrix

| Test | Action | Expected Result |
| --- | --- | --- |
| `findById` hit | Query and read DTO **after** method exits | DTO usable independently |
| `findById` miss | Query non-existent ID | `Optional.empty()`, no fake error |
| `findRecent` | Query and iterate List after connection closes | Zero JDBC dependencies |
| `scanActive` complete | Callback consumes every row | All resources closed cleanly |
| Callback throws `IOException` on row 2 | Scan aborts midway | ResultSet/Statement/Connection still close |
| Getter throws `SQLException` | Failure mid-row-mapping | Exception propagates, full cleanup runs |
| `copyDocumentTo` succeeds | Copy large BLOB to output | Bytes/checksum match, stream/Blob freed |
| `copyDocumentTo` output fails | `OutputStream.write()` throws | No leaked connections or locators |
| SQL NULL BLOB | `rs.getBlob()` returns `null` | Handled per contract, no `NullPointerException` |
| Client cancels HTTP response | Consumer stops early | No connection pinned indefinitely |
| Small pool test | Concurrent requests | No pool exhaustion from leaked resources |
| Service-owned transaction | DAO closes only statement/result set | Service retains connection to commit/roll back |

### 15.2. JUnit test: DTO remains independent outside repository scope

A simple integration test with fixture `customers(id=101, ...)` pre-created in a **test database**:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.sql.SQLException;
import org.junit.jupiter.api.Test;

final class CustomerRepositoryIT {
    private final CustomerRepository repo =
        new CustomerRepository(TestDataSources.integration());

    @Test
    void dtoRemainsUsableAfterRepositoryReturns() throws SQLException {
        CustomerRepository.Customer customer =
            repo.findById(101L).orElseThrow();

        assertEquals(101L, customer.id());
        assertNotNull(customer.displayName());

        // Repo finished query and closed JDBC resources.
        // Fields remain readable from the detached DTO.
        assertFalse(customer.displayName().isBlank());
    }
}
```

`TestDataSources.integration()` is a **project-supplied helper**, not a built-in JDBC or JUnit class. Real tests should seed isolated keys and clean up properly without touching production or shared user data. While this test validates the output contract, it alone does not prove zero connection leaks.

### 15.3. Checking leaks and callback failures

With a pool exposing metrics, measure active connections **before and after** repeated calls. Additionally, a proxy/spy `DataSource` can record:

- How many times `getConnection()` is called;
- Whether `Connection.close()` runs even when callbacks throw;
- Whether `ResultSet.close()`/`PreparedStatement.close()` run;
- That zero getters are invoked **after** resources close.

In another integration test, intentionally throw `IOException` from a callback midway through rows and verify the pool does not accumulate active connections. **An active count of 0 at a single instant does not prove every resource closed cleanly** if the pool resets asynchronously; combine metrics, tracking proxies, and bounded load tests.

### 15.4. Test with real drivers and real fetch modes

A driver buffering all rows can hide stream/lifecycle bugs. When production uses cursors or streaming LOBs, test with the exact driver settings, `autoCommit`/transaction mode, fetch size, and column types. Specifically test:

- Very large results exceeding default buffers.
- Aborting midway through reading a LOB stream.
- Reading other columns before/after opening a stream.
- Network errors or timeouts mid-read.
- Cases where a connection returns to the pool while an external callback still tries to use a stream.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning `ResultSet` from `try-with-resources` | Caller gets an already-closed result set | Map DTOs inside scope |
| Omitting `close()` so `ResultSet` stays alive | Leaks cursors, statements, connections | Use callback or explicit owner wrapper |
| Returning `InputStream` from `rs.getBinaryStream()` and closing connection | Mid-stream read failures | `copyTo(OutputStream)` or spool |
| Putting `Blob`/`Clob` inside DTO fields | Locator expires, `free()` skipped | Read and convert inside scope |
| Returning lazy `Stream<T>` and forgetting `close()` | Pins connections indefinitely | Callback, paging, or disciplined CloseableCursor |
| Calling `stream.toList()` expecting Stream auto-close | Terminal operations do not close streams | Callers must `close()` resource-backed Streams |
| Materializing millions of rows in a `List` | Huge heap spike | Paginate, use callbacks, or bounded queues |
| Calling slow network APIs inside `ResultSet` callbacks | Holds connections and transactions too long | Materialize DTO page and close connection first |
| Splitting one transaction across separate connections | Breaks local transaction atomicity | Service passes shared Connection into DAOs |
| Closing service-owned Connection inside DAO | Aborts caller's transaction | DAO closes only resources it created |
| Opening JDBC resources in singleton constructor | Persists across requests, not thread-safe | Borrow short-lived connections per call |
| Passing `ResultSet` to another virtual thread | Cursor ownership/concurrency bugs | Detached DTOs; never share ResultSet |
| Treating `setFetchSize` as a leak fix | Fetch hints do not alter lifecycles | Manage resources cleanly, measure pool |
| Swallowing errors and returning empty lists | Masks DB failures as absent data | Propagate exceptions or typed outcomes |
| Relying on GC to close JDBC resources | Unpredictable cleanup, pool exhaustion | Use `try-with-resources` and `free()` |
| Forgetting to delete spool files on error | Disk leaks, data exposure | `finally` cleanup, quotas, and retention |

## 17. Practice exercises

**Exercise 1 — Expired ResultSet.** Why is `return ps.executeQuery()` inside a method using `try (Connection c; PreparedStatement ps)` broken even though the compiler accepts it?

*Answer:* Java allows returning the reference, yet before the caller uses it, `try-with-resources` closes the statement and connection that back the result set; runtime calls fail as closed or lose cursor access.

**Exercise 2 — Skipping close to avoid errors.** A developer removes `try-with-resources` and returns `ResultSet` directly without returning Connection/Statement. What breaks?

*Answer:* The caller has no ownership handle or way to close the underlying resources; connections never return to the pool, causing leaks and timeouts.

**Exercise 3 — DTO or locator?** Is `record Photo(long id, Blob data)` guaranteed to be JDBC-detached simply because it is a `record`?

*Answer:* No. The `Blob` field can be a connection/transaction-bound locator needing `free()`. Copy data within scope or reference an independent store with clear ownership.

**Exercise 4 — Slow callbacks.** A repository invokes a consumer inside `while (rs.next())`, and the consumer makes a 1-second API call per row. Does this leak `ResultSet`, and what problem remains?

*Answer:* Resource lifecycles stay valid while inside the scope, yet the connection stays pinned for the entire duration. Consider detached DTO pages or spooling.

**Exercise 5 — `Stream<T>`.** If a Repository returns a lazy Stream tied to JDBC resources and the caller runs `stream.toList()`, is the connection automatically closed?

*Answer:* No. Terminal operations do not automatically invoke `Stream.close()`; resource-backed streams require explicit ownership and `try-with-resources`.

**Exercise 6 — ResultSet streams.** You call `rs.getBinaryStream("content")` and then `rs.getString("filename")` before reading the stream. What is the risk?

*Answer:* Calling another getter can implicitly close the active stream; read metadata before opening the stream and finish consuming the stream before `rs.next()`.

**Exercise 7 — Page DTOs.** Why does keyset pagination help slow HTTP consumers despite executing more queries?

*Answer:* The repository closes the connection after each page; the consumer works over detached DTOs without pinning connections during transmission. The trade-off is handling cross-page consistency and checkpoints.

**Exercise 8 — Transaction ownership.** A service passes a connection with `setAutoCommit(false)` into a DAO. Should the DAO call `close()` or `commit()` on it?

*Answer:* No, unless the contract explicitly transfers ownership to the DAO. The service managing the transaction decides commit/rollback/close; the DAO closes only statements/result sets it creates.

**Exercise 9 — Copy failure.** `DocumentRepository.copyDocumentTo(...)` hits an `IOException` after writing 70% of the output. Does JDBC rollback delete that 70% already sent to HTTP/disk?

*Answer:* No. External writes may be partial; use temp files, job states, checksums, or error-recovery protocols.

## Conclusion

**DAOs/Repositories should return detached business data, never `ResultSet` instances or JDBC streams with dead connections.** `ResultSet`, column `InputStream`/`Reader`s, and `Blob`/`Clob` locators tie directly to statements, connections, and sometimes transactions; a live Java reference does not mean the database resource remains valid. For small queries, map into `record`/DTOs or `Optional<T>` before closing resources. For large datasets, use synchronous in-scope callbacks, **pagination returning detached DTOs** to avoid pinning connections on slow consumers, or copy LOBs into caller-owned `OutputStream`s or temp files. When a live cursor truly must cross boundaries, wrap it in an `AutoCloseable` with strict cleanup contracts and lifecycle tests. These boundaries keep parameterized JDBC clean while protecting connection pools, transactions, and data correctness as applications scale.
