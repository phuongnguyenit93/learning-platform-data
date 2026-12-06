# Managing the Lifetime of Data Streamed from a ResultSet

In the **ResultSet Reading** chapter, an important concern in **JDBC (Java Database Connectivity API for relational database access)** is managing the **lifetime of streamed data** (*streaming*). Rather than materializing an entire BLOB or CLOB into a Java byte array or string, an application can obtain an `InputStream` or `Reader` from `ResultSet` and consume data in chunks.

This reading style suits attachments, images, long text documents, large logs, or columns storing binary and character data. However, **streams obtained from a `ResultSet` typically depend on the current row, `ResultSet`, `Statement`, `Connection`, and sometimes the transaction**. If the application closes a parent resource, moves to another row, or calls a getter at the wrong time, the stream may become unusable.

The goal of this lesson is to know **when a stream remains valid**, how to consume and close it safely, how to avoid returning a stream whose data source is gone, and how to combine streaming with connection management, performance, and I/O errors.

## 1. What Does "Streaming" Mean in JDBC?

A typical JDBC query can retrieve a column's value using:

```java
String title = resultSet.getString("title");
byte[] payload = resultSet.getBytes("payload");
```

`getString()` creates a Java `String`, while `getBytes()` returns a `byte[]` array. For large payloads, bringing the entire value into application memory may be unsuitable.

JDBC provides streaming read methods:

| JDBC method | Java return type | Typical usage |
| --- | --- | --- |
| `ResultSet.getBinaryStream(...)` | `InputStream` | Binary data such as images, PDFs, BLOBs. |
| `ResultSet.getAsciiStream(...)` | `InputStream` | ASCII character data; poorly suited when content includes Unicode. |
| `ResultSet.getCharacterStream(...)` | `Reader` | Text/CLOB data as Java characters. |
| `ResultSet.getNCharacterStream(...)` | `Reader` | National/Unicode character data as supported by the driver. |
| `ResultSet.getBlob(...)` | `Blob` | Object representing a BLOB value, from which an `InputStream` can be opened. |
| `ResultSet.getClob(...)` | `Clob` | Object representing a CLOB value, from which a `Reader` can be opened. |

These methods accept either a **column index** (starting at 1) or a **column label**. For columns holding SQL `NULL`, object-returning getters such as `getBinaryStream()` and `getCharacterStream()` normally return `null`. Handle that case before reading.

**Streaming does not guarantee the data is not already in memory.** A JDBC driver may prefetch all or part of the value; whether true chunked transfer/buffering occurs depends on the driver, fetch configuration, and data type. Even so, reading from an `InputStream` or `Reader` avoids **requiring** application code to construct a huge `byte[]` or `String`.

## 2. Why Is a Stream's Lifetime Tied to `ResultSet`?

Suppose the database has a table:

```sql
CREATE TABLE attachments (
    id BIGINT PRIMARY KEY,
    file_name VARCHAR(255) NOT NULL,
    content_type VARCHAR(100),
    payload BLOB
);
```

`BLOB` here is an illustrative data type; binary storage syntax varies across DBMSs—for example, PostgreSQL may use `BYTEA`. When adapting the example, adjust DDL to match your running database.

With a query:

```sql
SELECT file_name, content_type, payload
FROM attachments
WHERE id = ?;
```

the application can call:

```java
InputStream input = resultSet.getBinaryStream("payload");
```

`input` is not necessarily a complete, standalone copy of the database value. It may be a **stream reading directly or indirectly through the driver** from the current row's result.

Visualize the relationship:

```mermaid
flowchart TD
    A[Open Connection] --> B[Open PreparedStatement]
    B --> C[ResultSet on current row]
    C --> D[InputStream / Reader from a column]
    D --> E[Read completely or process needed data]
    E --> F[Close stream]
    F --> G[Move to next row or close ResultSet]
    G --> H[Close Statement]
    H --> I[Close / return Connection]
```

Safe conditions for consuming a stream are:

1. The `ResultSet` and `Statement` that created it are still open.
2. The `Connection` still belongs to the reading code's scope.
3. The `ResultSet` cursor is still positioned on **the row containing the data**.
4. No JDBC method is called that invalidates or closes the active stream.
5. For server-side locator/cursor data, the transaction and database session remain valid.

Therefore, **do not treat an `InputStream`/`Reader` obtained from a `ResultSet` as an object allowed to outlive** its parent JDBC resources.

## 3. Actions That Can Invalidate a Stream

### 3.1. Moving to the Next Row with `next()`

A stream obtained from the current row must not continue to be read **after calling `ResultSet.next()`**. Per the JDBC contract, moving rows can close open streams from the previous row.

Wrong example:

```java
if (rs.next()) {
    InputStream stream = rs.getBinaryStream("payload");

    rs.next(); // Moves cursor before finishing reading payload.

    // WRONG: stream may already be closed / no longer valid.
    byte[] data = stream.readAllBytes();
}
```

`InputStream.readAllBytes()` was introduced in Java 9 and also risks pulling an entire BLOB into memory. This snippet intentionally illustrates a **lifetime bug**, not a recommended read pattern.

The right approach is to **read and close the stream before moving to the next row**:

```java
while (rs.next()) {
    try (InputStream stream = rs.getBinaryStream("payload")) {
        if (stream != null) {
            byte[] buffer = new byte[8192];
            while (stream.read(buffer) != -1) {
                // Process each byte chunk of the CURRENT ROW.
            }
        }
    }
    // By here the stream has been consumed and closed.
    // Only on the next iteration is rs.next() called.
}
```

This snippet illustrates lifecycle only; in an actual application, process the bytes read—using the byte count returned by `read()`—rather than discarding them.

### 3.2. Calling Another Getter on the Same `ResultSet`

For streaming getters such as `getBinaryStream()` or `getCharacterStream()`, the JDBC contract warns that **the next getter call can automatically close an open stream**. Therefore, fully read one column's stream **before reading another column with a getter**.

Unsafe example:

```java
InputStream payload = rs.getBinaryStream("payload");

// May cause the payload stream to close before being fully read.
String fileName = rs.getString("file_name");

copyPayload(payload);
```

`copyPayload(...)` is an illustrative method, not a built-in JDBC API. In addition, a stream may be invalidated if the statement is re-executed or the result set is closed.

Safer approach:

```java
// Read small columns with getters first.
String fileName = rs.getString("file_name");
String contentType = rs.getString("content_type");

// Open the stream last and consume it completely before the next getter/next().
try (InputStream payload = rs.getBinaryStream("payload")) {
    if (payload != null) {
        byte[] buffer = new byte[8192];
        int count;
        while ((count = payload.read(buffer)) != -1) {
            consumeBytes(buffer, count);
        }
    }
}
```

`consumeBytes(...)` is an application-defined method, such as writing the first `count` bytes of the buffer to a file or sending them to an appropriate destination.

**Practical rule:** fetch small metadata columns first, then open the stream and read it completely before calling `next()` or another getter. Do not rely on one specific JDBC driver "still allowing reads afterward" when building code meant to be portable across drivers.

### 3.3. Closing `ResultSet`, `Statement`, or `Connection`

If the application calls `resultSet.close()`, `statement.close()`, or `connection.close()` before finishing reading, the stream tied to `ResultSet` data no longer has a guaranteed lifetime.

Example:

```java
InputStream input;

try (PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT payload FROM attachments WHERE id = ?")) {
    statement.setLong(1, id);

    try (ResultSet rs = statement.executeQuery()) {
        if (!rs.next()) {
            return;
        }

        input = rs.getBinaryStream(1);
    }
}

// WRONG: rs and statement are already closed before reading input.
input.transferTo(output);
```

`input.transferTo(output)` (Java 9+) and `output` in the snippet above illustrate only the buggy pattern; the code assumes `connection`, `id`, and `output` exist. Even if one driver prefetches data and happens to allow reads after closing `ResultSet`, **never treat that as a portable contract**.

### 3.4. Re-Executing the Same `Statement`

In JDBC, a `Statement` normally manages only one current `ResultSet`; executing a new SQL query on the same statement can close the current result. Any stream depending on the previous result should also no longer be used:

```java
ResultSet first = statement.executeQuery(
        "SELECT payload FROM attachments WHERE id = 1");

first.next();
InputStream input = first.getBinaryStream(1);

// The new query may close the old ResultSet.
ResultSet second = statement.executeQuery(
        "SELECT payload FROM attachments WHERE id = 2");

// Do not continue reading input from ResultSet first here.
```

Read and close the first result before re-executing. If concurrent results are genuinely needed, consider separate statements and verify driver/database capabilities.

### 3.5. Committing or Rolling Back While Still Reading Results

Some databases use **server-side cursors** to fetch a `ResultSet` in batches of rows. Committing, rolling back, or changing transaction state can invalidate the cursor depending on *holdability* and the driver.

JDBC defines modes such as `ResultSet.CLOSE_CURSORS_AT_COMMIT` and `ResultSet.HOLD_CURSORS_OVER_COMMIT`, though support and actual behavior vary. Those modes are not a license to hold an `InputStream`/`Reader` and read from it arbitrarily after the transaction ends.

**Safe principle:** finish consuming streams and close the `ResultSet` before ending the associated transaction, unless you have a specific contract and thorough tests for the driver/database in use.

## 4. Complete Example: Copying Binary Data to a File

This is a common scenario: reading a `payload` column containing binary content and writing it to disk **in chunks**, without creating a `byte[]` holding the entire file.

The example uses the `attachments` table above, a configured JDBC `DataSource`, and Java 15+ (since it uses text blocks):

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class AttachmentDownloader {
    private final DataSource dataSource;

    public AttachmentDownloader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean download(long attachmentId, Path target)
            throws SQLException, IOException {

        String sql = """
                SELECT file_name, content_type, payload
                FROM attachments
                WHERE id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, attachmentId);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return false;
                }

                // Read metadata BEFORE opening the stream.
                String fileName = rows.getString("file_name");
                String contentType = rows.getString("content_type");

                try (InputStream input =
                             rows.getBinaryStream("payload")) {

                    if (input == null) {
                        return false; // payload column contains SQL NULL.
                    }

                    // Files.copy streams data; it does not close input for us.
                    // target must be an application-controlled path.
                    Files.copy(input, target);
                }

                System.out.println(
                        "Downloaded: " + fileName + ", type=" + contentType);
                return true;
            }
        }
    }
}
```

Note: `"""` text blocks require Java 15+; replace with a regular string if the project uses Java 11. This example illustrates reading only, not a complete HTTP API or file-storage system.

**Lifetime guaranteed by block structure:**

1. `Connection` is borrowed first, then `PreparedStatement` is created.
2. `ResultSet` is open and the cursor stands on the row to read.
3. `file_name` and `content_type` columns are read **before** `payload`.
4. `InputStream` is opened, `Files.copy` reads until EOF, and then `InputStream.close()` is called.
5. `ResultSet`, `PreparedStatement`, and `Connection` close in turn upon exiting their blocks.
6. If `DataSource` uses a connection pool, `Connection.close()` typically returns the borrowed handle to the pool.

`Files.copy(input, target)` throws `FileAlreadyExistsException` if the target already exists (unless replace options are passed). That is sensible behavior when preventing accidental overwrites. Never use a user-supplied `file_name` directly to build a path: filenames can contain `../` or special characters. Save into an application-controlled directory and construct the target name from an ID or strict validation rules.

### When Does the Problem Need a Temporary File?

If a network or read error occurs partway through, `Files.copy` may leave **a destination file with only partial content**. For important data, write to a temporary file, publish the final file only after copying succeeds, and clean up the temporary file on failure.

Pattern:

```text
ResultSet still open
    -> getBinaryStream
    -> write to temporary file
    -> close InputStream
    -> close ResultSet/Statement
    -> if data is complete and verified:
       rename/move temporary file to target file
    -> on error:
       delete temporary file, report error
```

If atomic file replacement is needed, consider `Files.move` with `StandardCopyOption.ATOMIC_MOVE` on the same filesystem **when the filesystem supports it**. Do not assume every filesystem supports atomic moves; also account for file permissions, disk space, checksums, and overwrite policies.

## 5. Reading Multiple Rows with BLOBs: Advance Rows Only After Finishing the Stream

For queries returning multiple records, place the stream's `try-with-resources` block **inside each `rs.next()` iteration**.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class AttachmentBatchExport {
    public static void export(
            Connection connection, Path outputDirectory)
            throws SQLException, IOException {

        String sql =
                "SELECT id, payload FROM attachments ORDER BY id";

        try (PreparedStatement statement =
                     connection.prepareStatement(sql);
             ResultSet rows = statement.executeQuery()) {

            while (rows.next()) {
                long id = rows.getLong("id"); // Read metadata first.
                Path target = outputDirectory.resolve(
                        "attachment-" + id + ".bin");

                try (InputStream input =
                             rows.getBinaryStream("payload")) {
                    if (input == null) {
                        continue;
                    }

                    try (OutputStream output =
                                 Files.newOutputStream(target)) {
                        byte[] buffer = new byte[8192];
                        int count;

                        while ((count = input.read(buffer)) != -1) {
                            output.write(buffer, 0, count);
                        }
                    }
                }
                // Current row's stream is closed before the next rs.next().
            }
        }
    }
}
```

In this example:

- `Connection` is passed in by the caller, so **the caller owns closing** the connection.
- `PreparedStatement` and `ResultSet` are created inside the method, so the method closes them.
- `InputStream` and `OutputStream` are closed before the cursor moves to the next row.
- When using `newOutputStream`, the application needs policies for existing files, write permissions, per-record errors, and cleaning up files on failed exports.

The code uses numeric IDs to build filenames, avoiding untrusted filenames from the database. It does not create `outputDirectory` itself: the directory must already exist and be writable by the application.

### Why Must You Use the Actual Byte Count?

In the read loop:

```java
int count = input.read(buffer);
```

`count` can be smaller than the buffer size. When writing data, you must call `output.write(buffer, 0, count)`, not always write the entire `buffer`. Writing the whole buffer when the final read returned only a few valid bytes introduces trailing garbage bytes and can corrupt the file.

Read until `read()` returns `-1` (EOF); **do not use `available()` as the total data size**. `InputStream.available()` only estimates how many bytes can be read immediately without blocking, not the BLOB's length.

## 6. Reading Large Character Data with `getCharacterStream()`

Long text columns can be read as a `Reader` instead of allocating a large `String`:

```java
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class DocumentExporter {
    public static boolean exportText(
            Connection connection, long documentId, Path target)
            throws SQLException, IOException {

        String sql =
                "SELECT title, body FROM documents WHERE id = ?";

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setLong(1, documentId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return false;
                }

                String title = rs.getString("title");

                try (Reader reader =
                             rs.getCharacterStream("body")) {
                    if (reader == null) {
                        return false;
                    }

                    try (Writer writer = Files.newBufferedWriter(
                            target, StandardCharsets.UTF_8)) {

                        char[] buffer = new char[8192];
                        int count;

                        while ((count = reader.read(buffer)) != -1) {
                            if (count > 0) {
                                writer.write(buffer, 0, count);
                            }
                        }
                    }
                }

                System.out.println("Exported document: " + title);
                return true;
            }
        }
    }
}
```

Assume a `documents(id, title, body)` table where `body` is a long text column supporting `getCharacterStream()` in the driver.

`Reader` returns **characters**, not raw bytes. `Files.newBufferedWriter(..., UTF_8)` encodes characters into UTF-8 bytes in the destination file, preserving Vietnamese text and Unicode characters without guessing the source column's byte encoding.

Do not pick `getAsciiStream()` for accented or Unicode content unless encoding requirements and driver support have been explicitly verified. For binary content, use `getBinaryStream()` and `OutputStream` rather than treating it as text.

### SQL `NULL` and Empty Content

- If `body` contains SQL `NULL`, `getCharacterStream("body")` may return `null`.
- If the column is a valid empty string, a `Reader` may be returned whose very first `read()` returns `-1`.
- If the query returns no rows, `rs.next()` returns `false`.

These three cases differ in business meaning; the application should clearly decide whether to create an empty file, skip it, or report missing data.

## 7. Comparing `getBinaryStream()`, `getBlob()`, and `getBytes()`

These are three common ways to read binary data:

| Read method | Data received | Consequences to consider |
| --- | --- | --- |
| `rs.getBytes("payload")` | `byte[]` independent of ResultSet once received. | Can consume large memory; unsuitable for unbounded large BLOBs. |
| `rs.getBinaryStream("payload")` | `InputStream`. | Must be consumed while row/result set/connection are valid; close stream promptly. |
| `rs.getBlob("payload")` | `Blob`. | May be a locator or materialized data; manage `InputStream` and `Blob.free()`. |

`Blob` is a JDBC interface offering methods like `length()`, `getBinaryStream()`, `getBytes(position, length)`, and `free()`. Some drivers use server-side BLOB locators, so data still requires an active session or transaction; others may materialize the payload into memory.

### Example Using `Blob` with Proper Lifecycle

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Blob;
import java.sql.ResultSet;

Blob blob = rs.getBlob("payload");

if (blob != null) {
    try {
        try (InputStream input = blob.getBinaryStream()) {
            Files.copy(input, target);
        }
    } finally {
        blob.free();
    }
}
```

This is **a snippet inside an open `ResultSet` scope**; it assumes `rs` and `target` exist, and the enclosing method declares or handles `SQLException` and `IOException`. `Blob` **does not participate in `try-with-resources` automatically** like an `InputStream`; you must call `free()` when done, as supported by the JDBC driver. For `Clob`, the analogous mechanism is `getCharacterStream()` and `Clob.free()`.

After `free()`, do not continue using that `Blob`/`Clob`. Never store a `Blob` locator in a DTO to read after the connection closes and assume it will always work.

### When Should You Materialize into Independent Data?

If you need to pass data across a JDBC boundary and the payload is **small with a clearly bounded size**, you can read it fully into a `byte[]` or `String` **before closing `ResultSet`**. The DTO or Java value then no longer depends on driver streams.

Conversely, for files of hundreds of MB or several GB, materializing everything can exhaust application memory. When data must outlive the `ResultSet`, **copy the stream to an application-owned destination**, such as a temporary file or object storage, and pass the path or identifier of that copy to other layers.

## 8. Anti-Pattern: Returning a Stream Whose Data Source Is Gone

A common mistake is opening a connection in `try-with-resources` inside a repository and **returning the stream directly** to the caller:

```java
// DO NOT USE: the stream depends on already-closed resources.
public InputStream findPayload(DataSource dataSource, long id)
        throws SQLException {

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(
                 "SELECT payload FROM attachments WHERE id = ?")) {

        ps.setLong(1, id);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return null;
            }

            return rs.getBinaryStream("payload");
        }
    } // ResultSet/Statement/Connection are closed here.
}
```

The method may return an `InputStream` object, but **the caller receives it after the JDBC resources have closed**. If the driver needs to continue reading from the database, subsequent reads may fail.

### Fix 1: Consume the Stream Inside the Repository

Design the API around the business goal:

```java
public boolean savePayload(
        DataSource dataSource, long id, Path target)
        throws SQLException, IOException {

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(
                 "SELECT payload FROM attachments WHERE id = ?")) {

        ps.setLong(1, id);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return false;
            }

            try (InputStream input = rs.getBinaryStream(1)) {
                if (input == null) {
                    return false;
                }

                Files.copy(input, target);
                return true;
            }
        }
    }
}
```

The method completes writing before closing `Connection`. Callers simply receive whether the save succeeded, not a stream with an indeterminate lifetime.

### Fix 2: Synchronous Callback with Explicit Ownership Boundaries

An API can let the caller **process the stream while the repository keeps the connection open**, such as a callback invoked synchronously inside the `try` block. Once the callback finishes, the repository closes the resources.

The contract must state clearly:

- The callback **must not retain** the `InputStream`/`Reader` to read later.
- The callback must not hand the stream off to a background thread or async future and return early.
- Exceptions from the callback must be handled/propagated, and resources must always be closed.
- Reading needs timeouts, size limits, and a cancellation policy if the caller stops consuming.

If a framework API requires an asynchronous streaming response, **do not close the JDBC connection before transfer actually completes**. That requires a different ownership design following the framework's streaming model; you cannot simply wrap it in a `try-with-resources` block that exits as soon as a response wrapper is returned.

## 9. Relationship Between Fetch Size, Cursors, and Connection Hold Time

Streaming from a BLOB/CLOB column and **fetching multiple `ResultSet` rows in batches** are related concepts, yet **not the same**:

- `getBinaryStream()`/`getCharacterStream()` is an API for reading **a single column's value** as a stream.
- `setFetchSize(n)` is a **hint** to the driver on how many rows to fetch per round-trip while iterating `ResultSet`; it does not guarantee the database or driver keeps only n rows in RAM.
- Server-side cursors can help avoid loading the entire `ResultSet` into memory, but enabling them depends on the driver, result set type, connection settings, and transaction.

Example structure for row-by-row processing:

```java
String sql = "SELECT id, payload FROM attachments ORDER BY id";

try (PreparedStatement ps = connection.prepareStatement(
        sql,
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {

    ps.setFetchSize(100);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");

            try (InputStream stream = rs.getBinaryStream("payload")) {
                if (stream != null) {
                    // Consume all data for id before the next rs.next().
                }
            }
        }
    }
}
```

The example needs `import java.sql.ResultSet;` and `import java.io.InputStream;`. Calling `setFetchSize(100)` **does not mean** each file is split into 100-byte chunks or only 100 rows exist in memory; it is a hint for fetching **rows**.

With PostgreSQL JDBC, cursor-based batched fetching depends on conditions such as auto-commit mode and a compatible result set type. Those conditions must be verified for the actual driver version; you cannot apply one universal configuration pattern across PostgreSQL, MySQL, Oracle, and SQL Server.

### Long Streams Can Exhaust the Connection Pool

When a request borrows a `Connection` and reads a large BLOB over several seconds or minutes, that connection may remain held until the stream is consumed and the JDBC resources close. A pool of 10 connections cannot simultaneously serve arbitrarily many slow streaming requests.

Avoid keeping a connection open while doing unrelated work like CPU-heavy image processing or calling external HTTP APIs if those steps can be separated from data access. However, **never close the connection prematurely while the stream still needs it**.

If file download traffic is high, consider offloading BLOBs to object storage or a suitable staging/caching design while keeping metadata in the database via JDBC. This is an architectural decision driven by consistency, security, and throughput requirements.

## 10. Transactions and Holdability During Streaming

For a `ResultSet` traversed via a cursor, the cursor's lifetime may be tied to the transaction. Java defines two constants:

- `ResultSet.CLOSE_CURSORS_AT_COMMIT`: closes cursors on commit.
- `ResultSet.HOLD_CURSORS_OVER_COMMIT`: may keep cursors open across commit when supported by the driver/database.

Support can be checked via `DatabaseMetaData.supportsResultSetHoldability(...)` and configured when an explicit contract exists. However, holding a cursor across commit **does not necessarily guarantee every column stream already obtained remains readable after commit**.

### Safe Pattern When a Transaction Is Required for Cursor Iteration

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        try (PreparedStatement ps = connection.prepareStatement(
                "SELECT id, payload FROM attachments ORDER BY id")) {

            ps.setFetchSize(100);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    long id = rs.getLong(1);

                    try (InputStream input = rs.getBinaryStream(2)) {
                        if (input != null) {
                            byte[] buffer = new byte[8192];
                            int count;
                            long totalBytes = 0;

                            while ((count = input.read(buffer)) != -1) {
                                totalBytes += count;
                            }

                            System.out.println("id=" + id
                                    + ", bytes=" + totalBytes);
                        }
                    }
                }
            }
        }

        // Commit after reading and closing streams and the result set.
        connection.commit();
    } catch (SQLException | IOException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

The snippet reads the entire stream to **count bytes** without storing content; in a real application, write the read data to an appropriate target when business logic requires it. Calling `input.read(buffer)` can throw `IOException`, so `catch (SQLException | IOException)` makes sense and both error types trigger a rollback attempt.

The key point is finishing all reads **before** `commit()` and not assuming `close()` automatically handles the transaction as intended. If rollback or commit fails due to a network error, transaction state may be uncertain and must be evaluated per business rules.

## 11. Handling `IOException`, `SQLException`, and Partial Exports

Streaming spans **two failure domains**:

1. **JDBC:** opening a connection, executing SQL, moving the cursor, and obtaining the stream can throw `SQLException`.
2. **I/O:** `InputStream.read()`, `Reader.read()`, `OutputStream.write()`, and `Files.copy()` can throw `IOException`.

An export method should declare or handle **both** exceptions:

```java
public boolean exportOne(long id, Path target)
        throws SQLException, IOException {
    // Query, open stream, and write file inside try-with-resources blocks.
    return true;
}
```

`try-with-resources` calls `close()` even when an error occurs during processing. If the body throws an exception and `close()` also throws, Java records the closing error in the primary exception's **suppressed exceptions** list.

Logging example:

```java
try {
    downloader.download(id, target);
} catch (SQLException | IOException error) {
    System.err.println("Failed to export data: "
            + error.getClass().getSimpleName());

    for (Throwable suppressed : error.getSuppressed()) {
        System.err.println("Additional error while closing: "
                + suppressed.getClass().getSimpleName());
    }
}
```

Do not write passwords, JDBC URLs with secrets, or sensitive data into public logs. For `SQLException`, inspect `getSQLState()`, `getErrorCode()`, and `getNextException()` for database diagnostics.

### A Partial Read Does Not Mean "Export Succeeded"

If a stream cuts off mid-transfer, the application may already have written several megabytes before failing. Never treat that file or HTTP response as complete data.

Depending on business logic, you should:

- Write to a staging file first, publishing only after reading and validation finish.
- Check byte counts, chunk counts, or checksums when reliable metadata exists.
- Delete temporary files or mark the export as failed on error.
- Never automatically retry a partial download without a defined resume protocol, as doing so easily duplicates bytes or mixes data versions.
- When streaming over HTTP, headers and part of the body may already have been sent: how to signal errors then depends on the protocol and framework.

If there is a write transaction or related side effect, completing I/O does not automatically prove the transaction committed.

## 12. Common Misconceptions

| Misconception | Correct fact to remember |
| --- | --- |
| "Once I have an `InputStream`, it is independent of JDBC." | The stream may depend on the current row and still-open JDBC resources. |
| "I can call `rs.next()` and finish reading the previous row's stream." | Unsafe; moving rows can close the previous row's stream. |
| "Calling `rs.getString()` after `getBinaryStream()` has no effect." | A subsequent getter can automatically close the active stream per the JDBC contract. |
| "Closing `ResultSet` and returning the stream from the repository is fine." | Avoid this; callers may receive a stream whose source is closed. |
| "`getBytes()` and `getBinaryStream()` have identical memory profiles." | `getBytes()` allocates a byte array; streaming allows chunked consumption, though driver behavior varies. |
| "`setFetchSize(100)` reads BLOBs in 100-byte chunks." | Fetch size hints the number of **rows**, not BLOB byte chunk sizes. |
| "I only need to close `InputStream`, not JDBC objects." | Close stream, `ResultSet`, statement, and connection according to ownership. |
| "Once the stream hits EOF, the connection pool immediately reclaims the connection." | Only once the application calls `close()` / releases the handle per pool contract. |
| "`getAsciiStream()` can always be used for Vietnamese text." | ASCII cannot represent full Unicode characters; use `getCharacterStream()` for character data. |
| "`Files.copy()` guarantees complete output even on error." | Mid-stream errors can leave partial files; use staging and cleanup. |
| "Enabling `HOLD_CURSORS_OVER_COMMIT` lets every BLOB stream survive commit." | Not guaranteed across all drivers, locators, and streams; test actual support. |

## 13. Checklist for Designing Large-Data Reading APIs

Before putting a streaming feature into production, check these questions:

1. **How large is the data?** Are there length, disk space, network, and memory limits?
2. **Who owns the connection?** Request, repository, service, or framework? Who closes and returns it to the pool?
3. **Where is the stream read?** Does all consumption happen **before closing `ResultSet`**?
4. **Is any getter called after opening the stream?** If so, reorder to read metadata first.
5. **Do you advance rows or re-execute the statement before finishing the stream?** If so, redesign.
6. **Are required transactions/cursors kept alive throughout reading?** What are the commit, holdability, and driver rules?
7. **Are `NULL` and empty-result cases handled?** Distinguish them from empty content.
8. **Are both JDBC and I/O resources closed?** Use `try-with-resources` in the proper order.
9. **If reading fails mid-way, is the target file left corrupted/incomplete?** Is there a cleanup and error-reporting strategy?
10. **If streams are very slow, can the connection pool run dry?** Monitor active/idle/pending counts, timeouts, and concurrent traffic.
11. **Are paths/filenames controlled?** Prevent path traversal, writes outside allowed areas, and overwriting critical files.
12. **Was it tested on the real database/driver?** Streaming and fetch size can differ dramatically across implementations.

## 14. Practice Exercises

### Exercise 1: Identify the Lifetime Bug

Given the snippet:

```java
InputStream input;

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "SELECT payload FROM attachments WHERE id = ?")) {
    ps.setLong(1, 7);

    try (ResultSet rs = ps.executeQuery()) {
        rs.next();
        input = rs.getBinaryStream(1);
    }
}

byte[] allBytes = input.readAllBytes();
```

Explain why `input` is no longer guaranteed valid on the last line. Rewrite it to read or copy while `ResultSet` is still open; also handle `rs.next() == false`.

### Exercise 2: Getter Ordering

With two columns `file_name` and `payload`, explain why you should call `rs.getString("file_name")` **before** `rs.getBinaryStream("payload")`, then read the stream to EOF before moving rows.

### Exercise 3: Chunked BLOB Copy

Write an `exportAttachment(Connection, long, Path)` method using `PreparedStatement`, `ResultSet`, `InputStream`, and `OutputStream` with an 8192-byte buffer. Ensure:

- `next()` is not called before the stream finishes reading.
- Exactly `count` bytes from each `read()` are written.
- All resources owned by the method are properly closed.

### Exercise 4: CLOB and Vietnamese Text

Create a text record containing Vietnamese characters; read it with `getCharacterStream()` and write UTF-8 with a `Writer`. Compare this with reading a `String` via `getString()` when payloads are large.

### Exercise 5: SQL `NULL`

Test three cases: no rows, a row with `payload IS NULL`, and a row with empty binary data. Write down the expected application outcome for each case.

### Exercise 6: Interrupted Stream

Simulate an `IOException` after writing part of a file. Design a staging-file and cleanup approach so the application never publishes an incomplete download.

### Exercise 7: Fetch Size and Connection Pool

Measure active connection counts while downloading multiple large BLOBs concurrently from a test database. Compare with quickly copying to a temporary file and releasing the connection before performing other work. Explain the latency and disk-space trade-offs.

### Exercise 8: Holdability

Inspect `supportsResultSetHoldability()` on your driver and test committing/opening transactions while iterating a `ResultSet` in a test environment. Do not generalize behavior observed on one driver to all JDBC drivers.

## 15. Self-Check Knowledge

**Q:** Should a repository return an `InputStream` if the repository closes `ResultSet` before returning?

**A:** No. The stream may depend on the closed `ResultSet`/connection; read or copy it within the valid JDBC scope.

**Q:** When should `ResultSet.next()` be called if reading data from `getBinaryStream()`?

**A:** After the current row's stream has been consumed and closed.

**Q:** Does `getBinaryStream()` always cap the memory held by the driver to an 8 KB buffer?

**A:** No. Application code may read with an 8 KB buffer, while the driver and database may buffer data internally in their own ways.

**Q:** Why is `getCharacterStream()` better suited than `getAsciiStream()` for Unicode text?

**A:** Because it provides a `Reader` for working with Java characters, rather than restricting content to the ASCII encoding.

**Q:** If `Files.copy()` throws `IOException` mid-way, can the destination file be treated as a complete download?

**A:** No. Flag the error and handle the incomplete file; use a staging file to avoid publishing partial exports.

**Q:** Does `setFetchSize(100)` mean reading 100 bytes at a time from a BLOB?

**A:** No. It is a hint for the number of rows to fetch for the `ResultSet`, not the byte chunk size of a stream.

## Key Takeaways

- **`InputStream`/`Reader` from `ResultSet` have a JDBC-dependent lifetime**; do not treat them as independent data after closing `ResultSet` or `Connection`.
- **Read small metadata first**, then open and **consume the entire stream before the next getter or `next()`**.
- Use **nested `try-with-resources`** to close stream, `ResultSet`, statement, and connection in the proper order.
- Read BLOBs with `getBinaryStream()`/`InputStream` and long text with `getCharacterStream()`/`Reader`; check for SQL `NULL`.
- Never return an unread stream outside a closed JDBC scope; if it must live longer, **copy it to an application-owned resource** or design a callback/streaming response with explicit ownership.
- **Fetch size, cursors, transactions, and connection pools** affect resource hold times, with details depending on the driver and database.
- Streaming can fail mid-transfer: handle both **`SQLException` and `IOException`**, clean up partial outputs, and validate results when needed.
