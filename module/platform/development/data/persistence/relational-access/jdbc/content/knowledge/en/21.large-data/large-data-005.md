# Handling Declared Length and Unknown Length in JDBC

## 1. Context: Large Data Size Is Not Always Known

In Java applications using **JDBC**, a column may store images, PDF files, audio, long documents, or large text content. Common SQL types include `BLOB`/`VARBINARY` for binary data and `CLOB`/`VARCHAR`/`TEXT` or national character types for text. Exact type names and practical limits depend on the database management system.

When passing data to a `PreparedStatement`, sometimes the application knows the exact size upfront: for a file on disk, the number of **bytes** can be retrieved with `Files.size(path)`. In other cases, the application only has an `InputStream` from the network, a data generator, or a `Reader` decoding text without knowing the total length.

JDBC provides overloads for both scenarios:

- **Known/declared length:** supply an extra `length`, e.g., `setBinaryStream(index, stream, longLength)` or `setCharacterStream(index, reader, longLength)`.
- **Unknown length upfront:** omit `length`, e.g., `setBinaryStream(index, stream)` or `setCharacterStream(index, reader)`.

This difference affects how the driver reads the stream, compatibility, memory limits, when missing or excess data is detected, and error-handling policies.

This lesson belongs to the **Large Data** chapter of the **JDBC** module, focusing on drivers, `DataSource`, `PreparedStatement`, `ResultSet`, large data handling, parameterized SQL, transactions, connection management, error handling, and performance through standard Java APIs.

After this lesson, you will be able to select the proper stream overload, distinguish **byte** from **char**, identify cases where the driver requires a length, read and write LOBs without retaining all data on the heap, and design a safe fallback for inputs of unknown size.

## 2. Two Models for Passing Data Through PreparedStatement

Suppose a logical table has the form:

```sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    file_name   VARCHAR(255) NOT NULL,
    payload     BLOB,
    note_text   CLOB
);
```

This is illustrative DDL using common SQL type names. PostgreSQL has `bytea` for binary data and `text` for text; MySQL, SQL Server, Oracle, and other DBs have different types and LOB handling mechanisms. You must choose SQL types, maximum sizes, and binding approaches compatible with the actual database management system and driver.

The SQL statement to write data might be:

```sql
INSERT INTO documents (document_id, file_name, payload)
VALUES (?, ?, ?)
```

Position 3 accepts large data. Instead of calling `setBytes(3, byte[])` with the whole file loaded into RAM, the application can pass an `InputStream`.

### 2.1. API Comparison Table

| Data type | With declared length | Without declared length | `length` unit |
|---|---|---|---|
| Binary | `setBinaryStream(int, InputStream, long)` | `setBinaryStream(int, InputStream)` | **Byte count** |
| Character | `setCharacterStream(int, Reader, long)` | `setCharacterStream(int, Reader)` | **Number of `char`s** supplied by the character stream |
| ASCII characters | `setAsciiStream(int, InputStream, long)` | `setAsciiStream(int, InputStream)` | **ASCII byte count** |
| BLOB data | `setBlob(int, InputStream, long)` | `setBlob(int, InputStream)` | **Byte count** |
| CLOB data | `setClob(int, Reader, long)` | `setClob(int, Reader)` | **Number of `char`s** |
| National character | `setNCharacterStream(int, Reader, long)` | `setNCharacterStream(int, Reader)` | **Number of `char`s** |
| NCLOB data | `setNClob(int, Reader, long)` | `setNClob(int, Reader)` | **Number of `char`s** |

These methods belong to `PreparedStatement`; in modern JDBC, many overloads without a declared length are standard APIs. However, actual support across drivers, column types, and database configurations is **not uniform**. Having an API in the JDK does not guarantee every driver can stream data without buffering or without knowing the length.

Some APIs also have older `int length` overloads. For large data, when passing an explicit length, use the `long length` overload so you are not restricted by 32-bit integers.

### 2.2. What does "declaring length" mean?

When calling:

```java
ps.setBinaryStream(3, input, 10_000L);
```

the application is establishing a contract that the parameter has **10,000 bytes** from `input`. This number must reflect **the actual data transferred**, not just an estimate.

If the declared length is smaller than the actual data, the excess may not be sent or the driver may react differently depending on its implementation. If the stream ends before reaching the declared length, execution may fail or the driver may exhibit specific behavior. Do not rely on how a driver handles this mismatch to truncate files or auto-fix data: ensure the length matches exactly and test against the target driver.

With overloads that do not pass `length`, the driver must handle detecting the end of the stream. This is convenient, yet **does not guarantee the driver streams chunks directly to the DB without buffering**.

## 3. Known Length: Getting the Actual Byte Count from an Immutable File

### 3.1. Complete JDBC example with `setBinaryStream` taking length

Example using Java 17+, `DataSource`, and a binary file on disk:

```java
import javax.sql.DataSource;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class DocumentWriter {
    private static final String INSERT_SQL = """
            INSERT INTO documents (document_id, file_name, payload)
            VALUES (?, ?, ?)
            """;

    private final DataSource dataSource;

    public DocumentWriter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void insertKnownLength(
            long documentId, String fileName, Path source
    ) throws SQLException, IOException {
        Objects.requireNonNull(source, "source");

        // Files.size() returns file size in bytes as a long.
        long byteLength = Files.size(source);

        try (InputStream input = Files.newInputStream(source);
             Connection connection = dataSource.getConnection();
             PreparedStatement ps =
                     connection.prepareStatement(INSERT_SQL)) {

            ps.setLong(1, documentId);
            ps.setString(2, fileName);
            ps.setBinaryStream(3, input, byteLength);

            int affected = ps.executeUpdate();
            if (affected != 1) {
                throw new SQLException(
                        "INSERT must affect exactly 1 row, actual: "
                                + affected);
            }
        }
    }
}
```

All resources created by the method are closed via `try-with-resources`. The `input` stream remains open throughout `executeUpdate()`, because the driver may begin reading content only when the statement executes. Size is passed as a `long`, avoiding `int` limits.

**Prerequisite:** the file must remain unchanged between measuring its size and when the driver reads it. If another process modifies, replaces, or truncates the file in that interval, `Files.size(source)` may no longer match the data. In production systems, use application-owned temporary storage that is not mutated during transfer, or verify consistency by design.

### 3.2. When `Files.size()` is not the number of bytes to be sent

`Files.size(path)` is only the **original file's** length. If the application creates a stream that is compressed, encrypted, decompressed, sliced, or concatenated from multiple sources, the byte count **after transformation** may differ from the original file's byte count.

For example:

```text
Original file:               1,000,000 bytes
       |
       v
Compress data
       |
       v
Output stream to send:         420,000 bytes (example only)

Declaring length = 1,000,000 for the compressed stream is wrong.
```

When the transformed output size is not known accurately, either choose the overload **without declaring length**, or write the transformed result to a temporary file to measure its exact size before calling JDBC.

A `Content-Length` supplied by an HTTP client is also only trustworthy if the pipeline verifies it matches the **exact number of bytes the application actually transfers** with no intermediate transformation.

### 3.3. Do not cast `size` to `int`

```java
long size = Files.size(path);

// Unsafe if the file is larger than Integer.MAX_VALUE.
int truncated = (int) size;

// Correct when supported by the API and driver:
ps.setBinaryStream(3, input, size);
```

Casting from `long` to `int` can overflow and cause the driver to read the wrong length. However, using `long` in Java **does not mean** the database, driver, packet size, or storage settings will accept arbitrary file sizes. SQL type limits and server configurations must still be checked.

## 4. Unknown Length: Overloads Without `length`

### 4.1. Example with a caller-supplied `InputStream`

A stream from an HTTP request, file generator, or external storage system may not know the exact remaining byte count. When the driver supports the corresponding overload, you can write:

```java
import javax.sql.DataSource;
import java.io.InputStream;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class StreamingDocumentWriter {
    private final DataSource dataSource;

    public StreamingDocumentWriter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void insertUnknownLength(
            long documentId,
            String fileName,
            InputStream source
    ) throws SQLException {
        Objects.requireNonNull(source, "source");

        String sql = """
                INSERT INTO documents (document_id, file_name, payload)
                VALUES (?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, documentId);
            ps.setString(2, fileName);

            // Length not declared.
            ps.setBinaryStream(3, source);

            if (ps.executeUpdate() != 1) {
                throw new SQLException("Unable to insert document");
            }
        }

        // Caller owns and closes source per the API contract.
    }
}
```

The difference from `insertKnownLength` lies only in the `setBinaryStream(3, source)` overload; binding parameters, running `PreparedStatement`, and checking results remain similar.

In this example, `source` is owned by the **caller**. The caller must keep the source open until `insertUnknownLength` finishes and close it afterward, for example:

```java
try (InputStream upload = openUploadStream()) {
    writer.insertUnknownLength(documentId, fileName, upload);
}
```

`openUploadStream()` is an application-provided function. Do not close the source immediately after `setBinaryStream(...)`, because the driver may not have read the data yet. Also do not share the same `InputStream` across multiple executions: streams are typically single-pass and exhausted after the first read.

### 4.2. "Unknown length" does not mean "unbounded size"

If accepting an untrusted external stream, reading until EOF could run abnormally long and exhaust bandwidth, time, disk, or DB resources. Limits must be enforced starting at the **ingestion layer**:

- Cap the maximum upload byte count per business rules.
- Set reasonable timeouts or deadlines at the HTTP/stream, JDBC, and database layers.
- Ensure the stream can terminate when the source stops providing data.
- Validate MIME types, checksums, or content formats per application policy; `setBinaryStream` only transfers bytes, it does not validate formats.
- Avoid holding a DB connection open during slow network waits if data can be read, validated, and staged first.

An `InputStream` provides no standard, reliable API to ask "how many bytes remain until EOF." `available()` only estimates bytes readable without blocking, **not** the total stream length. Therefore, never pass `available()` as the `length` argument.

### 4.3. What if the driver requires a length or buffers data internally?

Some JDBC drivers may not support lengthless overloads for a given data type or may buffer the entire stream internally before sending. Symptoms can include `SQLFeatureNotSupportedException`, another `SQLException`, or unexpected performance behavior.

If the driver requires knowing the size, do not "guess" a number to get past the error. Instead, **read the source and write it to a size-bounded temporary file**, measure the actual byte count, open a new `InputStream` from that file, and use the `long length` overload. This trades disk space and one extra pass for an exact length without holding the whole file on the heap.

> Do not automatically retry with another overload on the **same InputStream** after the first call fails: the driver may have already consumed part or all of the stream. To retry, you need a source that can be reopened from the beginning after verifying the write/transaction state.

## 5. Fallback Strategy: Stage to Temp File, Count Bytes, Reopen Stream

### 5.1. Safe byte-counting pattern

The following snippet uses only a small buffer and enforces a size limit. It writes bytes from an `InputStream` into a temporary file:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

public final class StreamStaging {
    private StreamStaging() {}

    public static long copyWithLimit(
            InputStream source, Path destination, long maxBytes
    ) throws IOException {
        Objects.requireNonNull(source, "source");
        if (maxBytes < 0) {
            throw new IllegalArgumentException("Invalid maxBytes");
        }

        byte[] buffer = new byte[64 * 1024];
        long total = 0;

        try (OutputStream out = Files.newOutputStream(destination)) {
            int n;
            while ((n = source.read(buffer)) != -1) {
                // Compare before adding to avoid long overflow.
                if (n > maxBytes - total) {
                    throw new IOException(
                            "Data exceeds limit of " + maxBytes + " bytes");
                }
                out.write(buffer, 0, n);
                total += n;
            }
        }

        return total;
    }
}
```

The condition `n > maxBytes - total` is evaluated after ensuring `total <= maxBytes`, avoiding overflow on very large streams. The method **does not close `source`**, because the source is owned by the caller; it closes the `OutputStream` it creates.

When used in an application, a sensible workflow is:

```java
Path staged = Files.createTempFile("jdbc-upload-", ".bin");

try {
    long exactBytes = StreamStaging.copyWithLimit(
            uploadStream, staged, maxUploadBytes);

    // Open the DB connection only after receiving/validating the stream.
    try (InputStream reOpened = Files.newInputStream(staged)) {
        // Use the exact length exactBytes:
        // ps.setBinaryStream(parameterIndex, reOpened, exactBytes);
        // ps.executeUpdate();
    }
} finally {
    Files.deleteIfExists(staged);
}
```

In this snippet, `uploadStream`, `maxUploadBytes`, and the SQL execution reside in caller code. Production code should call the repository or create `PreparedStatement` inside the `try` block that reopens the file; never close `reOpened` before `executeUpdate()` completes.

Allocate disk quotas, protect temp file permissions, clean up files on failure, and handle file deletion failures without masking the root cause. Using `finally` emphasizes cleanup, while a production system should also log cleanup failures separately and consider recovering orphaned temp files if the process crashes.

### 5.2. When is staging worth it?

| Context | Approach to consider | Trade-off |
|---|---|---|
| Static file on disk, unmodified | `Files.size` + `setBinaryStream(..., length)` | No data copying required |
| Network upload of unknown size, driver supports no-length | `setBinaryStream(..., stream)` | Fewer intermediate steps; connection may stay open longer and driver may buffer |
| Network upload, driver requires size | Bounded temp staging, count bytes, reopen | Costs disk I/O, but yields exact length and allows source retry |
| Data compressed/encrypted in transit | Count bytes **after transformation** or stage | Never use the pre-transformation source size |
| Data exceeds DB limits | Reject early or design external storage | SQL type and driver limits cannot be bypassed |

## 6. Text: Character Length Is Not UTF-8 Byte Count

### 6.1. `setCharacterStream` accepts `Reader` and character length

For text columns, applications can use `Reader`:

```java
try (Reader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8);
     Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "INSERT INTO documents (document_id, note_text) VALUES (?, ?)")) {

    ps.setLong(1, documentId);

    // No need to know char count before reading.
    ps.setCharacterStream(2, reader);

    if (ps.executeUpdate() != 1) {
        throw new SQLException("Unable to insert text");
    }
}
```

This snippet needs imports for `java.io.Reader`, `java.nio.file.Files`, `java.nio.file.Path`, `java.nio.charset.StandardCharsets`, and JDBC types. `Files.newBufferedReader(path, UTF_8)` converts UTF-8 bytes into `char` units for Java; `setCharacterStream` accepts **characters**, not raw UTF-8 bytes.

If you know the exact number of character units `Reader` will supply beforehand, you can write:

```java
long exactCharacterLength = ...; // measured from the exact Reader/data
ps.setCharacterStream(2, reader, exactCharacterLength);
```

Do not pass `Files.size(path)` as `exactCharacterLength`: `Files.size` returns the file's byte count, not the decoded character count.

### 6.2. Unicode example to avoid confusion

For the illustrative string **`"A😊"`**:

| Measurement | Result | Explanation |
|---|---:|---|
| Bytes when UTF-8 encoded | 5 | `A` uses 1 byte; the emoji uses 4 bytes |
| Java `String.length()` | 3 | Java `String` uses UTF-16 units: `A` is 1, emoji is 2 |
| Unicode code points | 2 | One letter `A` and one emoji code point |

The `setCharacterStream(..., Reader, long)` overloads define length as the number of **characters** delivered by `Reader`; Java's `Reader.read(...)` operates on `char` elements (UTF-16 units). Do not substitute code point counts, user-perceived character counts, or UTF-8 byte counts for stream length without verifying the exact conversion convention.

DBs can compute `VARCHAR` column lengths differently (by bytes, characters, code points, or engine/collation-specific rules). Therefore, length checks in Java do not replace DB constraints and testing.

### 6.3. Choosing the right API for text types

- `setCharacterStream` uses a `Reader` character stream; suitable for large text when supported by the SQL type and driver.
- `setNCharacterStream` serves national character types like `NCHAR`, `NVARCHAR`, and `NCLOB` if supported by the DB. Not all UTF-8 text requires `setNCharacterStream`.
- `setClob(index, Reader[, length])` or `setNClob(...)` fits when the driver/DB expects explicit LOB types.
- `setAsciiStream` takes **ASCII** bytes; never send Unicode text through an ASCII API expecting non-ASCII characters to survive.
- `setString` with an in-memory string is simple for small data, yet creating/retaining a giant `String` just to call `setString` negates the benefit of streaming.

A DB `TEXT` column is not automatically synonymous with JDBC's `CLOB` type. Check JDBC driver documentation before picking `setClob` over `setCharacterStream` or `setString`.

## 7. Reading Large Data from `ResultSet`: Also Use Streams

Length issues do not occur only when writing. When reading, getters like `getBytes()` or `getString()` can materialize the entire payload on the Java heap. Streaming getters let applications process incrementally:

| Data form | Read API | Purpose |
|---|---|---|
| Binary | `ResultSet.getBinaryStream(column)` | Obtain an `InputStream` for binary data |
| Text | `ResultSet.getCharacterStream(column)` | Obtain a `Reader` for text |
| BLOB object | `ResultSet.getBlob(column)` | Obtain `Blob`; provides `length()` and `getBinaryStream()` |
| CLOB object | `ResultSet.getClob(column)` | Obtain `Clob`; provides `length()` and `getCharacterStream()` |

**Note:** An API returning a stream does not guarantee the driver avoids buffering data behind the scenes. Some database systems store LOBs separately or drivers read in chunks; some drivers may load large amounts into memory. Measure with the real driver.

### 7.1. Example: downloading a BLOB to an `OutputStream`

This is a self-contained resource-lifecycle example. The method accepts a caller-managed `OutputStream` and returns `false` if the document is not found:

```java
import javax.sql.DataSource;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;

public final class DocumentReader {
    private final DataSource dataSource;

    public DocumentReader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public boolean copyPayload(
            long documentId, OutputStream destination
    ) throws SQLException, IOException {
        Objects.requireNonNull(destination, "destination");

        String sql = """
                SELECT payload
                FROM documents
                WHERE document_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, documentId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return false; // No document row found.
                }

                InputStream value = rs.getBinaryStream("payload");
                if (value == null) {
                    throw new SQLException("payload is SQL NULL");
                }

                try (InputStream input = value) {
                    byte[] buffer = new byte[64 * 1024];
                    int n;
                    while ((n = input.read(buffer)) != -1) {
                        destination.write(buffer, 0, n);
                    }
                }

                return true;
            }
        }

        // Caller owns destination and decides when to flush/close.
    }
}
```

The method **reads and consumes the stream while `ResultSet` is still open and positioned on the current row**. The `value` stream may become invalid upon moving to the next row, closing `ResultSet`, or closing the connection; do not store it in a field or return it after closing the connection.

If writing to a destination file that might be replaced, the caller should consider writing to a temporary file and renaming only after copying completes so a partial destination is not left behind on network or JDBC errors. If writing to an HTTP response, define how to signal errors once headers/bytes have partially streamed; DB rollback cannot "recall" bytes already sent to the client.

### 7.2. Can length be queried when reading a LOB?

`Blob.length()` returns the BLOB value's length in **bytes** (type `long`). `Clob.length()` returns the **character** length of the CLOB value. For example:

```java
Blob blob = rs.getBlob("payload");

if (blob != null) {
    try {
        long byteLength = blob.length();
        try (InputStream input = blob.getBinaryStream()) {
            // Process input in chunks.
        }
    } finally {
        blob.free();
    }
}
```

This snippet assumes `rs` is still open, `java.sql.Blob` and `java.io.InputStream` are imported, and calling code handles `SQLException`. `free()` releases LOB resources per the API contract, though how drivers manage and enforce release timing varies. Querying `length()` may incur an extra database call/cost or be unsupported in some situations; do not assume it is always an O(1) operation that fetches no data.

`getBinaryStream()` or `getCharacterStream()` may return `null` when the SQL column is `NULL`. An empty LOB value has length 0, which is **distinct** from SQL NULL. Mappers must distinguish these two states.

## 8. Connections, Transactions, and Stream Lifetime

### 8.1. Who owns what?

| Resource | Who should close? | When? |
|---|---|---|
| `InputStream`/`Reader` opened by repository from a file | The repository creating the source | After `executeUpdate()` or `executeBatch()` finishes consuming it and it is no longer needed |
| `InputStream`/`Reader` passed in by caller | Per the API ownership contract, usually the caller | After the JDBC call finishes |
| `PreparedStatement`/`CallableStatement` | Component creating the statement | After execution and reading needed results |
| `ResultSet` | Component creating/accessing the result set | After consuming streams on the current row |
| `Connection` | Layer opening the connection or transaction manager | After commit/rollback and finishing connection-dependent streams |

A common mistake:

```java
InputStream stream;

try (ResultSet rs = ps.executeQuery()) {
    rs.next();
    stream = rs.getBinaryStream("payload");
}

// Wrong: ResultSet is already closed; the stream may no longer be readable.
consume(stream);
```

Read content **inside** the `try` scope keeping `ResultSet` open. With explicit transactions, do not close the connection before the driver completes sending or receiving data.

### 8.2. Mid-stream data errors and transactions

If the driver encounters an I/O error while reading `InputStream`, `executeUpdate()` may throw `SQLException`, sometimes with `IOException` as its `cause`. Never assume an update was committed merely because part of the stream was read.

For business flows requiring **atomic writing of metadata and binary content**, share one connection and transaction:

```text
Acquire Connection from DataSource
       |
setAutoCommit(false)
       |
INSERT metadata + BLOB on the same Connection
       |
  +----+--------------------+
  |                         |
Success                   Error
  |                         |
commit()                 rollback()
  |                         |
close()                  close()
```

The transaction-owning layer handles `commit`/`rollback`; a repository receiving a connection merely borrows it without closing or committing on its own. If writing depends on a very slow network upload, consider **staging before opening the transaction** to avoid holding locks and connections for too long.

If a connection error occurs **right at commit**, the state may be indeterminate; use request IDs, idempotency, and reconciliation before retrying a file write automatically. Stream reading is typically forward-only: retries must reopen the source from the start and avoid duplicate writes.

### 8.3. Transactions and cursor/fetch-size mechanisms

`PreparedStatement.setFetchSize(int)` only provides a **row-count hint** for each fetch from the database, not a chunk size for a `BLOB`/`CLOB` column. Some drivers require `autoCommit=false` or specific cursor settings to actually fetch rows incrementally. This condition is **driver/DB-dependent**; do not copy PostgreSQL settings blindly to every DBMS.

For multiple rows each containing a large LOB, consume one row and close its stream before calling `rs.next()`. If multiple LOBs must be read concurrently, understand how the driver retains resources when multiple streams remain open.

## 9. Common Pitfalls: Length Mismatches, Memory, and Type Limits

| Symptom | Common cause | Remedy |
|---|---|---|
| Driver reports data shorter than declared length | `length` exceeds bytes/chars emitted by the stream | Measure length accurately or use a supported no-length overload |
| Data truncated or driver errors at end of stream | Declared `length` is smaller than actual content | Never use estimates; verify output/size |
| UTF-8 file is N bytes long, but `Reader` yields fewer chars | Confusing `Files.size` with char count | Use lengthless `setCharacterStream` or count exact `char` units |
| Using `available()` as size | `available()` is not total length | Use `Files.size` for stable files or stage to temp file |
| `SQLFeatureNotSupportedException` | Driver does not support the overload or data type | Check driver/SQL type; use a compatible overload or strategy |
| `OutOfMemoryError` reading/writing LOB | Using `getBytes`/`getString` or driver buffers everything | Stream/chunk data, choose suitable driver settings, and profile heap |
| File content differs after retry | Old stream was partially consumed or source changed | Reopen source from byte 0, verify checksum, idempotency, and transaction state |
| Write succeeded, yet user saw an error | Failure at `commit`/close occurred after write | Reconcile by request ID instead of blindly re-inserting |
| Empty content treated as SQL NULL | Passing `null` instead of a 0-byte stream | Distinguish 0 bytes, 0 chars, and SQL NULL |
| Sending Unicode text via `setAsciiStream` | API is strictly for ASCII bytes | Use `Reader`/`setCharacterStream` or appropriate national APIs |
| Reusing one stream across batch commands | Stream was exhausted in a prior item or restricted by driver | Create a separate source per item, test batch streaming, use small chunks |
| Reading a stream after closing `ResultSet` | Stream depends on closed JDBC resources | Consume completely within the open `ResultSet` scope |
| Timeout transferring large files | Network/driver/DB/pool timeout or very slow upload | Analyze each timeout layer, stage uploads, enforce size caps, optimize I/O |

### 9.1. Care when catching errors

With JDBC operations, failures can originate from multiple layers:

- `IOException` when reading files directly in Java, or I/O errors wrapped by the driver into `SQLException` during `executeUpdate()`.
- `SQLException` due to SQL types, data, transactions, driver, or connectivity.
- `SQLDataException` or SQLState class `22` for invalid data; `SQLFeatureNotSupportedException` if an API is unsupported.
- Application errors such as `IllegalArgumentException` for negative length, byte counts exceeding limits, or contract violations.

When logging, include the operation name, request ID, expected/actual size (when known), `SQLState`, DB error code, and safe diagnostic context. Never log full file contents, personal data, passwords, or URLs containing tokens. If cleanup also fails, preserve the original error and attach suppressed exceptions per resource-management best practices.

### 9.2. Length and security

Do not blindly trust length numbers sent by users or external systems:

1. Enforce size limits on the stream **actually received**.
2. Reject content exceeding business configuration before pushing to the DB.
3. Use checksums when ensuring final content matches expected data.
4. Validate read/write authorization, file types, and formats at the application layer.
5. When staging temporary files, configure appropriate access permissions, quotas, and cleanup policies.

Supplying `length` to JDBC is **I/O control metadata**, not an integrity check or sender verification mechanism.

## 10. Batching, Multiple Files, and Varying Lengths

In a batch of multiple documents, each item can have a different size. Never reuse the same `InputStream` and a single length across parameter sets unless the data source is intentionally designed to be reopened as a **fresh source for each execution**.

Conceptually:

```java
for (UploadItem item : items) {
    ps.setLong(1, item.id());
    ps.setBinaryStream(2, item.source(), item.exactBytes());
    ps.addBatch();
}
ps.executeBatch();
```

This is only an API illustration; `UploadItem` is defined by the application. Do not infer from this snippet that each `item.source()` can be closed immediately after `addBatch()`. The driver may not consume the content until `executeBatch()`. Keeping thousands of streams/files open simultaneously can exhaust file descriptors or memory.

For large LOBs, it is usually best to:

- Test the driver's batch-streaming capabilities before adopting them.
- Use small, bounded item/chunk counts, or execute file by file inside a transaction when atomicity is required.
- Close each source after the driver finishes consuming it.
- Inspect `BatchUpdateException.getUpdateCounts()` on failure; executed row counts **do not confirm commit**.
- When retrying, reopen the source and reconcile write state by a stable request ID.

Not every driver optimizes LOB batching the same way it optimizes small scalar batches. Measurements must reflect total duration, I/O, memory, and failure recovery.

## 11. Measuring and Verifying Large Data Handling

### 11.1. Designing measurements

Measure against the exact DBMS, driver, and column type intended for use. Compare scenarios across:

| Variable | Illustrative test values | What to measure |
|---|---|---|
| Binary size | 0 B, 1 B, 8 KB, 1 MB, hundreds of MB | Exact byte count, latency, heap |
| Known/unknown size | `setBinaryStream(..., length)` vs `setBinaryStream(..., stream)` | Driver behavior, throughput, buffering |
| Data source | File, network `InputStream`, transformed stream | Read time, long-held connections, timeout behavior |
| Unicode text | ASCII, Vietnamese, emoji | Character fidelity, char/byte counts, column limits |
| Reading data | `getBinaryStream` vs `getBytes` when size permits | Memory, response time, streaming behavior |
| Transaction | Auto-commit vs explicit transaction | Rollback on error, transaction hold time |
| Row count | One large file vs many medium files | Impact of row fetching and open resources |

**Do not conclude** that passing length is always faster or that omitting length always uses less memory. A driver may buffer, use protocol-specific chunking, or inspect metadata; behavior must be measured in the deployment environment.

To observe whether the driver actually reads incrementally, wrap `InputStream`/`Reader` to measure bytes/chars read over time, monitor heap and network traffic, and review driver docs. Still, Java-side read metrics alone do not prove the DB has received or committed data at that exact moment.

### 11.2. Correctness testing

Include at least these cases:

1. **Exact length:** Write a non-empty file using the `long length` overload, read back, and compare checksums or bytes.
2. **Unknown length:** Write the same content from a stream that does not support `mark/reset` and has unknown size, read back and compare.
3. **Under-supplied length:** Simulate a stream ending before the declared count; verify how the driver reacts rather than relying on a single fixed error code.
4. **Over-supplied length:** Send a stream longer than the declared length, inspect stored data and application policy; never treat silent truncation as valid.
5. **Empty data:** Distinguish a 0-byte stream, 0-char data, and SQL NULL.
6. **Unicode:** Test `"A😊"` and Vietnamese strings with diacritics via `Reader`; compare characters after reading back.
7. **Resource limits:** Source exceeding max size, mid-stream source failure, DB disconnect, destination disk full.
8. **Rollback:** Write metadata then fail sending content inside the same transaction; verify via a new connection that no partial record remains.
9. **Reading data:** Ensure `InputStream` is not used after closing `ResultSet`; test canceling reads midway.
10. **Driver portability:** Test lengthless overloads, `setBlob`/`setClob`, and SQL type limits on the target DB/driver.

These tests should use synthetic test fixtures and isolated environments. Never put real secrets into logs, public fixtures, or exception messages.

## 12. Choosing a Strategy by Data Source

| Need | Preferred candidate | Conditions |
|---|---|---|
| Stable binary file with known size | `setBinaryStream(index, input, Files.size(path))` | File unmodified during read; supported by DB/driver |
| Binary stream of unknown size | `setBinaryStream(index, input)` | Driver supports it; input size capped; caller manages source |
| Unknown-size stream, driver requires length | Stage to temp file + count bytes + length overload | Sufficient disk quota and cleanup policy |
| Text with `Reader`, char count unknown | `setCharacterStream(index, reader)` | Proper character decoding; supported by driver |
| Text with exact character count | `setCharacterStream(index, reader, charCount)` | Count measured on character stream, not file byte size |
| SQL BLOB/CLOB needing LOB APIs | `setBlob`, `setClob`, `setNClob` | Matches SQL type and driver capabilities |
| Downloading large documents | `getBinaryStream`/`getCharacterStream` | Consume while `ResultSet`/Connection remain open |
| Multi-file workloads | Chunked or per-file within appropriate transaction | Control stream count, batch errors, and commit boundaries |

### Practice exercise

Build a `DocumentStore` API with two methods:

```java
void insertBinary(
        long id, String name, InputStream source, long byteCount);

void insertBinaryUnknownLength(
        long id, String name, InputStream source);
```

Perform these steps:

1. Have the first method use `setBinaryStream(index, stream, byteCount)` and the second use the lengthless overload.
2. Write the same test file using both, read them back via `ResultSet.getBinaryStream`, and compare SHA-256 digests.
3. Create an `InputStream` that does not support `mark/reset`, try using `available()` as size to observe why it violates the length contract.
4. Make the stream fail midway or intentionally declare the wrong length; observe the exception and transaction state.
5. If the driver does not support the no-length overload, add bounded staging, reopen the file, and use the `length` overload.
6. Add UTF-8 text support via `Reader`, testing Vietnamese strings and emoji, comparing byte, `char`, and code point counts.
7. Measure peak heap, transfer time, and connections used across three file sizes; record observed numbers instead of inferring from overload names.

## 13. Remember

- **`setBinaryStream(..., length)` declares byte count; `setCharacterStream(..., length)` declares character length**—they are not interchangeable.
- **`Files.size(path)` returns bytes, not `Reader` character count; `InputStream.available()` is not total source length.**
- For unknown lengths, JDBC provides overloads without `length`, yet **support and buffering/streaming behavior depend on the driver**.
- Sources passed to `PreparedStatement` must remain open until the statement finishes consuming them; never reuse an already-read stream on retry.
- Read LOBs via `ResultSet.getBinaryStream`/`getCharacterStream` while the row and JDBC resources remain live; distinguish empty values from SQL NULL.
- Enforce size caps, verify content after reading back, measure performance on the real DB, and manage transaction/rollback on I/O failures.
