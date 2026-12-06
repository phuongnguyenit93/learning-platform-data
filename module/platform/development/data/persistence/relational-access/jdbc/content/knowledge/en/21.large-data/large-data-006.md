# Managing LOB Locator Lifecycles and Related Connections in JDBC

## Learning Objectives

In **JDBC**, Java applications access relational databases via drivers, `DataSource`, and `Connection`; execute parameterized SQL with `PreparedStatement`; and read data via `ResultSet`. For large-data columns such as documents, images, audio, or long text content, JDBC also provides `Blob`, `Clob`, and `NClob`. Some drivers represent these values using a **LOB locator**: an object or reference handle pointing to data residing on the database server, rather than always loading all bytes or characters into the Java heap.

Locators facilitate working with large data, yet carry strict lifecycle requirements. The fact that a `Blob` variable still exists in Java **does not mean** its data remains readable after the associated `ResultSet`, transaction, or `Connection` has ended. Exact behavior depends on the DBMS, driver, locator type, and how the driver materializes data. Mismanagement can lead to "LOB locator invalid" errors, prematurely closed streams, overly long connection holds, resource leaks, or sudden memory spikes.

This lesson in the **Large Data** chapter helps you:

- Distinguish LOB data from locators, as well as `Blob`, `Clob`, `NClob`, and related streams.
- Determine ownership and lifecycles of `ResultSet`, `Statement`, `Connection`, transactions, locators, and streams.
- Read LOBs incrementally via `InputStream` or `Reader` without converting the entire LOB into a `byte[]` or `String`.
- Call `free()` at the right time, close streams before freeing locators, and preserve the primary exception if cleanup fails.
- Handle uploads with `PreparedStatement.setBinaryStream(...)` and understand how it differs from creating a `Blob` via `Connection.createBlob()`.
- Design data transfers between the database and files/APIs with proper connection pooling, transactions, and error handling.

## 1. What Is a LOB Locator?

**LOB** (*Large Object*) is a data category for large content. JDBC defines these primary interfaces:

| JDBC API | Content type | Incremental reading | Release |
| --- | --- | --- | --- |
| `java.sql.Blob` | Binary data, e.g., PDF files or images | `getBinaryStream()` returns `InputStream` | `free()` |
| `java.sql.Clob` | Character data | `getCharacterStream()` returns `Reader` | `free()` |
| `java.sql.NClob` | National character data per DBMS support | Inherits `Clob.getCharacterStream()` | Inherits `free()` |
| `java.sql.SQLXML` | XML data with dedicated API | `getBinaryStream()`, `getCharacterStream()`, or other representations | `free()` |

`SQLXML` has its own rules and states, mentioned here to avoid confusion; this lesson focuses on `Blob`/`Clob`/`NClob` locators.

Example table:

```sql
-- LOB data type syntax may vary across DBMSs.
CREATE TABLE stored_documents (
    document_id BIGINT PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    binary_content BLOB,
    text_content CLOB
);
```

When running `ResultSet.getBlob("binary_content")`, the driver may:

1. Return an object holding a **locator** referencing content on the server.
2. Return an object that has already **materialized** the content into memory or a local buffer.
3. Combine storage/reading strategies depending on value size and configuration.

Therefore, the `Blob` interface **neither guarantees** a locator is always a "remote pointer" **nor guarantees** the data has already been downloaded in full. Applications should program to the **JDBC contract**, while checking documentation for the exact driver/DBMS regarding locator validity windows and streaming behavior.

### Locators are not independent copies

A `Blob` obtained from a `ResultSet` may depend on the open session, transaction, or JDBC resources. Storing that reference in a DTO and returning it to a controller after the repository closes `Connection` can cause subsequent reads to fail.

```java
// Error-prone design when the caller reads after the connection is closed:
Blob findBlob(long documentId) throws SQLException {
    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(
             "SELECT binary_content FROM stored_documents WHERE document_id = ?")) {
        ps.setLong(1, documentId);
        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return null;
            }
            return rs.getBlob(1); // Caller receives Blob after ResultSet/Connection close.
        }
    }
}
```

Do not rely on this example "happening to work" on a driver that materialized the data. **The more portable solution is consuming the LOB while the connection and transaction scope remain valid**, then returning only data copied into resources truly owned by the application.

## 2. Lifecycle Diagram and Release Order

A typical LOB read workflow:

```mermaid
flowchart TD
    A["DataSource provides Connection"] --> B["Start/configure transaction if needed"]
    B --> C["PreparedStatement.executeQuery()"]
    C --> D["ResultSet.getBlob()/getClob()"]
    D --> E["Open InputStream/Reader from locator"]
    E --> F["Read in chunks into application destination"]
    F --> G["Close InputStream/Reader"]
    G --> H["Blob.free()/Clob.free()"]
    H --> I["Close ResultSet and Statement"]
    I --> J["End transaction properly"]
    J --> K["Close/return Connection to pool"]
```

The order **close stream → `free()` locator → close `ResultSet`/`Statement` → end transaction → return connection** is a conservative management pattern. A specific driver might allow another order, yet applications should not depend on such behavior if they want portability across DBMSs.

| Resource | Who creates/acquires it? | How long to retain | How to terminate |
| --- | --- | --- | --- |
| `Connection` | `DataSource.getConnection()` | Throughout SQL operations and locator reads | `close()`; usually returns connection to pool |
| Transaction | Layer owning `Connection` | When driver/DBMS requires the locator to remain inside a transaction | Meaningful `commit()` or `rollback()` |
| `PreparedStatement` | `Connection.prepareStatement()` | At least until reading results completes | `close()`, typically via try-with-resources |
| `ResultSet` | `executeQuery()` | Until LOB is retrieved and consumed per driver rules | `close()` |
| `Blob`/`Clob`/`NClob` | `ResultSet.getBlob/getClob/getNClob` or `Connection.createBlob/createClob/createNClob` | Until reading/writing content completes | `free()` if supported and an object was obtained |
| `InputStream`/`Reader` | `getBinaryStream()/getCharacterStream()` | Until copying completes or is aborted | `close()`, before calling `free()` on the locator |
| Target `OutputStream`/`Writer` | Usually supplied by caller | Per caller API contract | Caller decides closing; repository methods normally do not close caller resources |

**Note:** `Blob` and `Clob` do not implement `AutoCloseable` in the standard JDBC API; you cannot write `try (Blob blob = ...)` directly. They expose `free()`. The next section uses an `AutoCloseable` wrapper to ensure release and preserve exception details.

### When the transaction expires can matter

Some DBMSs/drivers tie locator validity to the transaction: after `commit()` or `rollback()`, the locator may become unusable even if the connection is still open. Others may keep locators valid under specific conditions.

Therefore, **do not commit midway through reading** just because you obtained the `Blob` object; finish reading, close the stream, free the locator, and only then end the transaction per system contract. If a query runs under `autoCommit=true`, verify with the driver whether the locator remains usable after the statement finishes. With drivers requiring an open transaction to stream LOBs, you may need `setAutoCommit(false)` before querying and end the transaction **after reading completes**.

## 3. Reading a BLOB in Chunks While `Connection` Remains Open

Here is a Java 11+ example using `DataSource` and `PreparedStatement`. The `copyBinaryContent(...)` method copies BLOB data into a caller-owned `OutputStream`. It **does not** allocate a `byte[]` as large as the entire LOB.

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
    private static final int BUFFER_SIZE = 64 * 1024;
    private final DataSource dataSource;

    public DocumentRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    // OutputStream is owned by caller: repository does not close output.
    public long copyBinaryContent(long documentId, OutputStream output)
            throws SQLException, IOException {
        Objects.requireNonNull(output, "output");

        String sql = """
            SELECT binary_content
              FROM stored_documents
             WHERE document_id = ?
            """;

        try (Connection connection = dataSource.getConnection()) {
            // Start a manual transaction to support drivers requiring
            // locators to live inside a transaction. Verify against actual DBMS.
            connection.setAutoCommit(false);

            long copiedBytes;
            try {
                try (PreparedStatement ps = connection.prepareStatement(sql)) {
                    ps.setLong(1, documentId);

                    try (ResultSet rs = ps.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                "Document not found: " + documentId
                            );
                        }

                        Blob blob = rs.getBlob("binary_content");
                        if (blob == null) {
                            throw new SQLException(
                                "binary_content is SQL NULL"
                            );
                        }

                        // BlobHandle is closed AFTER InputStream because
                        // try-with-resources closes in reverse order.
                        try (BlobHandle handle = new BlobHandle(blob);
                             InputStream input = blob.getBinaryStream()) {
                            byte[] buffer = new byte[BUFFER_SIZE];
                            long total = 0;
                            int count;

                            while ((count = input.read(buffer)) != -1) {
                                output.write(buffer, 0, count);
                                total += count;
                            }
                            copiedBytes = total;
                        }
                    }
                }
            } catch (SQLException | IOException | RuntimeException error) {
                // Roll back the read transaction if an error occurred before finishing.
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }

            // Read-only transaction: rollback also closes out
            // the read scope without confirming any DML.
            connection.rollback();
            return copiedBytes;
        }
    }

    private static final class BlobHandle implements AutoCloseable {
        private final Blob blob;

        private BlobHandle(Blob blob) {
            this.blob = Objects.requireNonNull(blob);
        }

        @Override
        public void close() throws SQLException {
            blob.free();
        }
    }
}
```

In Java 8 projects, replace the text block with a regular SQL string. `Blob`, `ResultSet`, and `PreparedStatement` are standard JDBC APIs.

### 3.1. Why use `BlobHandle`?

`Blob.free()` releases resources the driver/DBMS may hold for the LOB. If reading the stream throws an `IOException` and then `free()` also throws a `SQLException`, the wrapper's `try-with-resources` construct **preserves the primary exception**; Java attaches the cleanup exception via `getSuppressed()`.

Because resources are declared with `BlobHandle` **before** `InputStream`, they close in reverse order: **InputStream first, BlobHandle second**. This avoids calling `free()` while the stream is still in use.

Even if `blob.getBinaryStream()` fails while initializing the second resource, Java still closes the successfully initialized `BlobHandle`. The code also keeps `ResultSet`, `PreparedStatement`, and `Connection` open until copying completes.

### 3.2. Read transactions and connection pools

The example intentionally uses `setAutoCommit(false)` to reduce dependence on whether a driver lets a locator survive after an auto-commit `SELECT` completes. Because this transaction is **read-only**, calling `rollback()` after consuming the LOB is a valid way to end the transaction. It is not a mandatory rule for all read queries: on other drivers/DBMSs, you may use `autoCommit=true` once locator lifecycles are verified.

If a service **already has an outer transaction**, the repository should accept `Connection` from the caller and avoid calling `commit()`, `rollback()`, or `close()` itself. In that case, the caller must keep the transaction and connection valid until copying finishes.

The example holds a connection throughout writing to `output`. If `output` is a slow HTTP network connection, the JDBC stream and connection can remain tied up for a long time. Under high concurrency, consider **spooling to a temporary file or application-owned storage**, closing the connection early, and then serving the client. Streaming saves heap, yet **does not automatically free the connection early**.

### 3.3. `OutputStream` is outside the JDBC transaction

If `output.write(...)` throws `IOException` after writing half the content, JDBC cannot recall bytes already sent to the client or written to a file. Even though the read transaction rolls back, the external output may still be partial.

For files requiring integrity, write to a **temporary file** and rename/publish only after copying, closing the stream, verifying checksums, and finishing required checks. Atomic rename support depends on the filesystem/storage layer. For HTTP responses, design how the application signals failures or aborts the connection mid-transfer rather than assuming a partially sent response can be replaced with a clean JSON error response.

## 4. Reading `CLOB`, `NCLOB`, and Large Text Content

`Clob` returns a `Reader` instead of an `InputStream`. Using a character buffer avoids allocating a huge `String` on the heap.

The example below illustrates processing **while `ResultSet` is open** and a non-null `Clob` has been retrieved:

```java
Clob clob = rs.getClob("text_content");
if (clob != null) {
    try (ClobHandle handle = new ClobHandle(clob);
         java.io.Reader reader = clob.getCharacterStream()) {

        char[] buffer = new char[16 * 1024];
        int n;
        while ((n = reader.read(buffer)) != -1) {
            writer.write(buffer, 0, n);
        }
    }
}

// Helper class placed inside the owning class:
private static final class ClobHandle implements AutoCloseable {
    private final java.sql.Clob clob;

    ClobHandle(java.sql.Clob clob) {
        this.clob = java.util.Objects.requireNonNull(clob);
    }

    @Override
    public void close() throws java.sql.SQLException {
        clob.free();
    }
}
```

This snippet is an **illustrative fragment**: `rs` and `writer` must already be created, valid, and lifecycle-managed by the caller. `Writer` is owned by the caller, so the helper does not close `writer`. Like `BlobHandle`, `ClobHandle` ensures `free()` is called after closing `Reader`.

For `NClob`, you can similarly use `ResultSet.getNClob(...)` and `getCharacterStream()`, if supported by the driver/DBMS. Do not guess Unicode encoding rules merely from the interface name `NClob`; database storage and conversion to Java `char` depend on system capabilities.

### Do not use `getSubString()` for an entire large CLOB

`Clob.getSubString(long pos, int length)` requests a count of characters and returns a `String`. For very large data, reading everything at once can consume considerable heap; the API also uses `int` for the requested length. Similarly, `Blob.getBytes(long pos, int length)` returns a `byte[]` and is unsuitable when the goal is streaming a multi-gigabyte LOB through a small buffer.

In JDBC, the `pos` parameter of many LOB access APIs is **1-based**, unlike Java array indices which start at 0. If reading a slice, verify `length()` bounds and driver support; avoid calling `length()` unnecessarily when you simply need to stream all data, because some drivers must make an extra database round trip to determine the length.

## 5. Reading via `ResultSet.getBinaryStream()`: No Explicit `Blob`

You can read a binary column directly via `ResultSet.getBinaryStream(...)`:

```java
try (ResultSet rs = ps.executeQuery()) {
    if (rs.next()) {
        try (java.io.InputStream input =
                 rs.getBinaryStream("binary_content")) {
            if (input != null) {
                byte[] buffer = new byte[64 * 1024];
                int n;
                while ((n = input.read(buffer)) != -1) {
                    output.write(buffer, 0, n);
                }
            }
        }
    }
}
```

Here, no `Blob` object is handed to the application, so there is no corresponding `blob.free()`. Yet **the stream is still tied to ResultSet/Statement/Connection** depending on the driver. Never return the stream outside and immediately close `ResultSet`.

With streams obtained directly from `ResultSet`, JDBC also carries an important rule: **finish reading the stream before calling another column getter on the same ResultSet**, because a subsequent getter call may close the currently open stream. Likewise, calling `rs.next()` or closing `ResultSet` while streaming content can invalidate the stream. If other metadata is needed, read the required metadata **before** opening the LOB column stream and process each row in a clear sequence.

Comparing the two approaches:

| Read approach | Advantage | What must be managed |
| --- | --- | --- |
| `rs.getBlob(...)` then `blob.getBinaryStream()` | Exposes LOB APIs such as `length()`, `getBytes()`, `free()` when needed | Locator, stream, JDBC resources, and transaction |
| `rs.getBinaryStream(...)` | Reads directly from column, fewer API objects | Stream and `ResultSet` lifecycle, getter call order |
| `rs.getBytes(...)` | Convenient for small payloads | Can allocate a large byte array matching the entire value |

Neither approach is always optimal for every driver. For large data, check actual memory usage, read speed, round trips, and streaming capabilities of the exact driver in use.

## 6. Writing a BLOB: Keep the `InputStream` Source Open Until Statement Completion

When uploading a file into a table with a LOB column, `PreparedStatement.setBinaryStream(...)` transfers content without reading it all into a `byte[]` first.

Example updating the `binary_content` column of an existing row. The source file is assumed to keep a stable size during upload:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class DocumentUploader {
    private final DataSource dataSource;

    public DocumentUploader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void replaceContent(long documentId, Path source)
            throws SQLException, IOException {
        Objects.requireNonNull(source, "source");

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                // Ensure the file does not change between Files.size and reading.
                long length = Files.size(source);

                try (InputStream input = Files.newInputStream(source);
                     PreparedStatement ps = connection.prepareStatement(
                         "UPDATE stored_documents "
                       + "SET binary_content = ? WHERE document_id = ?")) {

                    ps.setBinaryStream(1, input, length);
                    ps.setLong(2, documentId);

                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                            "Did not find exactly one document to update"
                        );
                    }
                }
            } catch (SQLException | IOException | RuntimeException error) {
                // Handle errors BEFORE calling commit.
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }

            // Failure right at commit() can leave an indeterminate result.
            connection.commit();
        }
    }
}
```

### Key points when writing streams

- `InputStream` must **remain open until `executeUpdate()` completes**. Never close the stream right after `setBinaryStream(...)`, as the driver may start reading only during statement execution.
- The `length` parameter is the byte count declared by the application for the source. If the source changes while being read, the driver may receive too few/too many bytes or fail; use a stable file or a source protocol with consistent length.
- `setBinaryStream(...)` does not guarantee the driver always transfers data in chunks without buffering. The driver may buffer partially or completely; measure and check driver documentation.
- `connection.commit()` is called after `PreparedStatement` and the source stream have closed cleanly. When `commit()` itself throws an error, do not assume the database did not persist the change.
- For CLOBs, corresponding APIs include `setCharacterStream(...)`, `setClob(...)`, or `setNClob(...)`, depending on column type and driver capabilities.
- When `source` is an HTTP upload or network stream, slow reads can prolong transactions and connection holds; consider spooling before opening a write transaction if operational requirements allow.

### When should you use `Connection.createBlob()`?

`Connection.createBlob()` creates an application-owned `Blob` object per JDBC. One approach is calling `blob.setBinaryStream(1)` to write content into the temporary blob, then passing it to `PreparedStatement.setBlob(...)`. However, this introduces an extra LOB object requiring `free()` and may consume more memory or driver resources. Not all drivers support all locator creation/modification operations equally.

If you simply want to bind a large data source to a SQL parameter, **`setBinaryStream(...)` is usually simpler in object lifecycle**. Use `createBlob()` only for specific needs verified against your driver; if used, make sure to close the `OutputStream` from `setBinaryStream(1)`, call `execute...()` while the Blob remains valid, and call `free()` once finished.

## 7. What Happens When a Locator Is Used After Resources Are Closed?

Several failure-prone situations:

| Scenario | Why it is risky | How to handle it |
| --- | --- | --- |
| Returning `Blob` from repository and closing connection | Locator may depend on closed session/transaction | Copy data inside repository or transfer connection ownership under a clear contract |
| Calling `commit()` before reading `Blob` | Locator may become invalid when transaction ends | Read and `free()` before commit/rollback |
| Calling `blob.free()` before finishing stream read | May invalidate the stream | Finish/close stream first, then call `free()` |
| Never calling `free()` on an acquired locator | May retain client/server memory or resources | Use `finally` or an `AutoCloseable` wrapper |
| Closing `ResultSet` while keeping `getBinaryStream()` | Stream may become invalid | Consume while `ResultSet` remains open |
| Calling another getter while a direct `ResultSet` stream is open | JDBC may close the active stream | Read metadata columns first, then stream the LOB |
| Using `getBytes()`/`getSubString()` for huge LOBs | Allocates giant arrays or strings on heap | Read via stream/reader with a fixed buffer |
| Caching `byte[]` across concurrent requests | Heap usage grows with request concurrency | Cap concurrency, avoid unnecessary retained copies |
| Waiting long for slow HTTP clients while holding connection | Pool can run out of connections for other requests | Spool and close connection early; apply rate/concurrency limits |
| Swallowing `IOException` during file transfer | May report success with incomplete content | Propagate errors, handle partial output, and reconcile |
| Closing connection before calling `free()` on locator | Cleanup may no longer work | Prefer calling `free()` while connection is still valid |

`Blob.free()` and `Clob.free()` mark the LOB object as released per the JDBC contract; **do not continue using the object after `free()`**. On drivers managing remote resources, freeing may perform extra work, yet it should still be called when appropriate. Never rely on garbage collection as a LOB lifecycle management mechanism.

## 8. Connection Ownership Across Multiple Application Layers

When separating service, repository, and controller layers, explicitly define **which layer holds and closes the connection**.

### 8.1. Repository copies content and returns an independent result

This is the pattern in `copyBinaryContent(...)`:

- The repository acquires the connection and owns calling `close()`.
- The repository writes to the caller-provided `OutputStream` but **does not close output**.
- The repository consumes the stream and frees the locator before closing the connection.
- The return value is the number of copied bytes, not a locator or JDBC-dependent stream.

This pattern simplifies resource management, though connection hold time matches the duration of copying to output.

### 8.2. Service owns the transaction and passes `Connection` down to repository

When a business operation spans multiple DML statements, the service can open a transaction and call the repository:

```java
void processDocument(Connection connection, long documentId)
        throws SQLException, IOException {
    // Use the exact connection managed by the service.
    // Repository must not commit, rollback, or close connection.
    // Ensure all LOB streams and locators are freed
    // before the service layer ends the transaction.
}
```

Never let the repository close a connection the service still needs. Conversely, if a repository returns an object holding a `Blob` or `InputStream` for the service to use later, establish crystal-clear **ownership**: the service must know when to close the stream, call `free()`, end the transaction, and return the connection. For public APIs or asynchronous multi-layer flows, that design leaks more easily than copying data into independent resources.

### 8.3. Asynchronous streams require extra care

Suppose an HTTP framework takes an `InputStream` and streams data **after the controller method returns**. If the connection lives inside a `try-with-resources` block of the already-exited method, the stream may be closed before the framework reads it.

Solutions include:

- Performing the copy **synchronously while JDBC resources remain open** with clear backpressure management.
- Spooling the LOB to a temporary file or other storage first, then streaming independently of the database.
- If the framework supports resource streams with close callbacks, designing a scope owning the connection, result set, locator, and stream with reliable cancellation/abort handling.

Never treat a `Blob` object as a "storable token" to access a LOB from another thread unless the driver and concurrency design explicitly guarantee it.

## 9. Controlling Memory, Connection Pools, and Concurrent Load

Using a 64 KiB buffer does not mean the application uses only 64 KiB per request: driver memory, output buffers, HTTP framework buffers, metadata, row caches, and potentially full LOB copies allocated by the driver also apply.

A rough estimate:

\[
M_{\text{buffer}} \approx N_{\text{concurrent}} \times B_{\text{per stream}}
\]

For example, 80 concurrent transfers × a 64 KiB application-allocated buffer = roughly 5 MiB for **application buffers alone**, excluding driver memory and other components. If each request also holds a database connection for the entire transfer duration, the pool must sustain 80 concurrent connections or enforce an appropriate concurrency cap.

Metrics to monitor:

| Metric | What to watch for |
| --- | --- |
| Borrowed connections / connection hold time | Spikes during slow LOB transfers or stalled requests |
| Heap and GC | Driver materializing LOBs, oversized input/output buffers |
| Open stream/locator count | Leaks from forgetting `close()` or `free()` |
| Query latency vs LOB read latency | Distinguishing SQL time from copy time |
| Network throughput and timeouts | Incomplete streams, mid-transfer failures |
| Transaction duration and lock waits | Read/write transactions staying open unexpectedly long |

Do not extrapolate a benchmark on a few-kilobyte LOB to hundreds-of-megabyte LOBs. Test representative sizes, concurrent request volumes, and the exact production driver/DBMS.

## 10. Locator Lifecycle Tests on a Test Database

Integration tests aim to answer how long **your driver** allows using a locator and whether the application cleans up resources properly on errors. Run on a test database/schema, never production business tables.

### 10.1. Baseline scenario

1. Create a row with a small known BLOB, a row with a large BLOB, and a row with SQL `NULL`.
2. Use a `Connection` and `PreparedStatement` to query.
3. Retrieve `Blob`, open the stream, and read completely while `ResultSet`/connection are open; verify size or checksum.
4. Close the stream, call `free()`, close `ResultSet` and `Statement`, then end the transaction and connection.
5. Repeat with `Clob` and `Reader`; verify Unicode fidelity and output character counts.

**Expected result:** read data is accurate; resources are released even when no rows match or exceptions occur. Never turn calling a method on a locator **after `free()`** into production behavior; under JDBC, reusing a freed object is invalid.

### 10.2. Lifecycle boundary tests

| Scenario | What to record |
| --- | --- |
| Retrieve `Blob` then close `ResultSet` before reading | Does the driver fail or keep the locator usable? Never rely on success for non-portable design |
| Retrieve `Blob` then `commit()` before streaming | Does the locator remain valid under this driver/DBMS? |
| Use `autoCommit=true` instead of false | Does locator allocation and retention behave differently? |
| Read half the stream, abort task | Do `close()`, `free()`, `rollback()`, and connection return all execute? |
| `OutputStream` fails during write | Is the original exception preserved and are DB resources freed? |
| `Blob.free()` fails during cleanup | Is the cleanup exception attached via `getSuppressed()`? |
| Write LOB via `setBinaryStream(...)` | Does the driver buffer the full payload? How do heap/p95 change? |
| Concurrent reads | Does the pool exhaust or do transactions stay open abnormally long? |

These DBMS-dependent tests are not meant to find "shortcuts" for using locators after closing resources, but to verify **boundaries to respect** and choose an operationally safe design.

### 10.3. Verifying content accuracy

Do not check byte counts alone. For BLOBs, compute a checksum/hash on the source and output streams in tests. For CLOBs, test multi-byte characters, non-BMP characters, Vietnamese diacritics, and empty values.

Note that `Clob.length()` returns character length per the LOB/JDBC representation, not necessarily the byte count of a UTF-8 encoding. When exporting a CLOB to HTTP or a UTF-8 file, `Writer` encodes characters into bytes using the specified charset; measure actual transferred bytes separately.

## 11. Design Rules to Prevent Long-Term Bugs

- **Never keep a locator longer than the JDBC resources required to read it.** To use data later, copy it to a file, object storage, or an independent application structure.
- **Explicitly call `free()`** on acquired `Blob`/`Clob`/`NClob` objects, closing streams first.
- **Never close the connection while a stream is still reading.** Close resources in proper sequence, especially around asynchronous callbacks.
- **Never assume the driver always streams.** Verify memory and behavior with realistic large payloads.
- **Never confuse `rollback()` with recalling output.** Bytes already sent to a client cannot be undone by the DB.
- **Maintain consistent resource ownership.** Functions accepting a caller's `OutputStream` usually should not close it; functions acquiring a connection must guarantee returning it.
- **Distinguish read/write errors from commit errors.** On LOB uploads, a failure at `commit()` leaves transaction state indeterminate; reconcile instead of retrying blindly.
- **Enforce operational limits.** Cap request size, concurrency, timeouts, and borrowed connections; monitor heap, GC, transaction duration, and transfer error rates.

## 12. Practice Exercises

**Exercise 1 — Locator returned outward.** A repository calls `rs.getBlob(...)`, returns `Blob`, and closes `Connection` in `finally`. Why can the code fail in the controller?

*Answer:* `Blob` may be a locator depending on the closed connection/session/transaction; the controller uses an invalidated resource. Consume the LOB before closing or transfer ownership explicitly.

**Exercise 2 — Closing order.** In `try-with-resources`, if you want to close `InputStream` first and then call `Blob.free()`, should `BlobHandle` or `InputStream` be declared first?

*Answer:* Declare `BlobHandle` before `InputStream`; Java closes resources in the reverse order of declaration.

**Exercise 3 — SQL NULL.** Column `binary_content` is `NULL`. What does `rs.getBlob(...)` return and what should the application do?

*Answer:* It returns `null`. Decide per business contract: report missing content, skip, or return an appropriate status; never call `getBinaryStream()` on `null`.

**Exercise 4 — Streams and ResultSet.** You obtain `rs.getBinaryStream("binary_content")` and then call `rs.getString("filename")` while reading. What might happen?

*Answer:* The subsequent getter may close the current stream. Read metadata before opening the stream and finish consuming the stream before moving columns/rows.

**Exercise 5 — Transferring large files.** An API streams 200 MB to very slow clients, each request holding one connection. Why can using a 64 KiB buffer still exhaust the pool?

*Answer:* Buffer memory is small, yet the connection remains occupied for the entire transfer duration. Cap concurrency or spool data to independent storage and return the connection early.

**Exercise 6 — Committing an upload.** `setBinaryStream(...)` and `executeUpdate()` succeed, then `connection.commit()` throws a network error. Should you assume the upload failed and retry with a new ID?

*Answer:* No. The database may have committed; use a stable request ID/identifier, reconcile state, and retry safely.

## Conclusion

In JDBC, **the LOB locator lifecycle must be managed alongside the lifecycles of streams, `ResultSet`, `PreparedStatement`, transactions, and `Connection`**. A `Blob` or `Clob` object is not an independent copy usable indefinitely. Read data while the JDBC scope remains valid, use `InputStream`/`Reader` in chunks, close streams before calling `free()`, and only then end the transaction and return the connection to the pool. When passing data externally or handling asynchronous flows, clearly define resource ownership and release timing. Verify driver/DBMS behavior with real large payloads—especially transaction-scoped locators, buffering, mid-stream failures, and concurrent load—so the application stays both data-accurate and well-behaved in memory and connections.
