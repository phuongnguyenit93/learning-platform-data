# Distinguishing Byte Arrays, Binary Streams, and BLOBs in JDBC

In JDBC (*Java Database Connectivity*, the Java API for accessing relational databases), applications often need to store or read binary data: avatars, PDF files, digital signatures, audio, or attachments. A few-kilobyte file and a multi-gigabyte file are both sequences of bytes, but how they are held and transferred in memory needs to differ.

The **Large Data** chapter focuses on three concepts that are often confused with one another: **`byte[]`**, **binary streams (`InputStream`/`OutputStream`)**, and **BLOBs**. Properly understanding where data resides, resource lifecycles, and the appropriate JDBC APIs helps avoid out-of-memory errors, connection leaks, and truncated files.

## 1. Three Concepts at Three Different Layers

### `byte[]`: data residing in Java memory

`byte[]` is a byte array on the JVM heap. Each element is accessed directly by index. Arrays are suitable when the entire payload is already small and needs repeated manipulation: inspecting headers, computing hashes for small payloads, encrypting, or sending a thumbnail image.

```java
byte[] content = new byte[] {0x01, 0x02, 0x03};
int length = content.length;
byte first = content[0];
```

When calling `Files.readAllBytes(path)` or `ResultSet.getBytes("payload")`, the program may allocate an array containing the **entire** dataset. Memory usage grows with file size; additional copies made by the JDBC driver, network layer, or application code can push heap usage even higher. Java arrays are indexed by `int`, so a `byte[]` should not be considered an appropriate structure for representing extremely large payloads.

### Binary streams: sequential reading or writing

`InputStream` provides bytes to be read incrementally; `OutputStream` receives bytes to be written incrementally. These are **data transfer interfaces**, not SQL column types, and they do not guarantee that the source resides on disk: a stream may read from a file, socket, memory, or data provided by the driver.

```java
try (InputStream input = Files.newInputStream(sourcePath);
     OutputStream output = Files.newOutputStream(targetPath)) {
    input.transferTo(output); // Java 9+: transfer bytes incrementally
}
```

In typical usage, the program only needs a small buffer instead of an array equal to the entire data size. In return, you must manage stream open duration, I/O errors, and resource closing. An `InputStream` may also not support re-reading or rewinding to the beginning; you cannot assume `mark/reset` works on every stream.

### BLOB: large binary values in the database

**BLOB** (*Binary Large Object*) describes large binary data stored on the database side, typically as a column or a database management system's large object mechanism. **`java.sql.Blob`**, on the other hand, is the JDBC interface for working with a BLOB value: depending on the driver, this object may act as a *locator* referencing data on the server or another representation managed by the driver.

Therefore, it is necessary to distinguish two uses of the term "BLOB":

- **BLOB column/equivalent type:** describes how the database stores the value.
- **`Blob` object in Java:** the JDBC representation of that value; provides `length()`, `getBinaryStream()`, `getBytes(...)`, and `free()`.

A large binary column is not required to be read via `getBlob()`. When supported by the driver and column type, an application can also read it via `getBytes()` or `getBinaryStream()`.

| Perspective | `byte[]` | `InputStream` / `OutputStream` | SQL BLOB and `java.sql.Blob` |
|---|---|---|---|
| Nature | Array on the Java heap | Sequential read/write stream | Value in the database and the JDBC interface to access it |
| Application-side footprint | Typically proportional to the entire payload | May require only a small buffer | Depends on the driver and retrieval method; a locator may not hold all bytes |
| Access | Random access by index | Typically sequential | `Blob` supports fetching ranges or opening a stream, depending on driver capabilities |
| Lifecycle | Managed by GC | Must close the stream | May depend on connection/transaction; call `free()` when done |
| Best suited for | Payloads known to be small | Transferring large files | Storing large binary values, requiring LOB APIs or database capabilities |

There is no rule stating "BLOB data must be read via `Blob`." Choosing an API depends on **size**, **processing intent**, and **actual driver capabilities**.

## 2. Comparing JDBC APIs

| Requirement | Writing to `PreparedStatement` | Reading from `ResultSet` | Characteristics |
|---|---|---|---|
| Write/read a small byte array | `setBytes(index, byte[])` | `getBytes(column)` | Convenient, but usually holds the entire content on the heap |
| Pass a stream into a binary column | `setBinaryStream(index, input, length)` | `getBinaryStream(column)` | Transfers via stream; actual buffering behavior depends on the driver |
| Work with a LOB object | `setBlob(index, blob)` or overloads accepting `InputStream` | `getBlob(column)` | Uses the `Blob` API; requires understanding resource lifecycle and driver support |
| Write a SQL `NULL` value | `setNull(index, Types.BLOB)` or appropriate SQL type | `getBytes()` / `getBinaryStream()` may return `null` | Must distinguish `NULL` from a zero-length payload |

For typical file transfer operations, a straightforward choice is:

```text
File on disk  → InputStream → PreparedStatement.setBinaryStream(...) → binary column
Binary column → ResultSet.getBinaryStream(...) → OutputStream         → file on disk
```

The `byte[]` path is shorter but moves the entire payload through the heap:

```text
byte[] → PreparedStatement.setBytes(...) → database
byte[] ← ResultSet.getBytes(...)         ← database
```

Note the differences across database management systems: PostgreSQL commonly uses `BYTEA` for inline binary data and also has a separate large object mechanism; MySQL has `BLOB`, `MEDIUMBLOB`, and `LONGBLOB` with different size limits; Oracle has `BLOB`; SQL Server commonly uses `VARBINARY(MAX)`. SQL type names and certain LOB operations are not completely compatible. In particular, `getBlob()` does not necessarily work on **every** binary column type of **every** driver.

## 3. Example: Storing Documents with JDBC

Suppose we have the following illustrative table; replace the `BLOB` column type with a type of appropriate capacity for the database management system in use:

```sql
CREATE TABLE documents (
    id         BIGINT PRIMARY KEY,
    file_name  VARCHAR(255) NOT NULL,
    payload    BLOB NOT NULL
);
```

The application has a pre-configured `DataSource`. The following examples use Java 17+ and assume the driver supports `setBinaryStream` and `getBinaryStream` on the chosen column type. They do not configure the JDBC driver, connection pool, or file access authorization themselves; those parts belong to the application architecture.

### 3.1. Small data: `setBytes()` and `getBytes()`

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class SmallDocumentDao {
    private final DataSource dataSource;

    public SmallDocumentDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(long id, String fileName, byte[] data)
            throws SQLException {
        String sql = "INSERT INTO documents (id, file_name, payload) VALUES (?, ?, ?)";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            statement.setString(2, fileName);
            statement.setBytes(3, data);
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Failed to insert exactly one record");
            }
        }
    }

    public Optional<byte[]> findPayload(long id) throws SQLException {
        String sql = "SELECT payload FROM documents WHERE id = ?";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }
                // Use only when the payload is guaranteed to be small enough to fit on the heap.
                return Optional.of(result.getBytes("payload"));
            }
        }
    }
}
```

In the illustrative table, `payload` is `NOT NULL`, so `Optional.of(...)` can be used once a row is found. If the column allows `NULL`, `getBytes()` may return `null`, so the return type must be designed to distinguish between "no record found," "SQL NULL value," and "empty byte sequence."

The example above intentionally uses `getBytes()` to show the convenience of byte arrays. **Do not use it to read large files of unbounded size**: HTTP upload limits at the API layer are not enough to guarantee that every existing row in the database is small. If you need to read large payloads, use the approach in the next section.

### 3.2. Large data: `setBinaryStream()` and `getBinaryStream()`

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
import javax.sql.DataSource;

public final class StreamingDocumentDao {
    private final DataSource dataSource;

    public StreamingDocumentDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void upload(long id, String fileName, Path source)
            throws SQLException, IOException {
        long length = Files.size(source);
        String sql = "INSERT INTO documents (id, file_name, payload) VALUES (?, ?, ?)";

        try (InputStream input = Files.newInputStream(source);
             Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            statement.setString(2, fileName);
            statement.setBinaryStream(3, input, length);

            // Keep input open until the driver finishes executing INSERT.
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Failed to insert exactly one record");
            }
        }
    }

    public void download(long id, Path destination)
            throws SQLException, IOException {
        String sql = "SELECT payload FROM documents WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    throw new IllegalArgumentException("Document not found: " + id);
                }

                InputStream source = result.getBinaryStream("payload");
                if (source == null) {
                    throw new SQLException("payload is SQL NULL");
                }

                // Read while ResultSet and Connection remain open.
                try (InputStream input = source;
                     OutputStream output = Files.newOutputStream(destination)) {
                    input.transferTo(output);
                }
            }
        }
    }
}
```

In `upload`, the `length` parameter uses type `long`, obtained from the file size. You should ensure the source file is not modified during transfer, because the bytes read and the declared length may no longer match. JDBC also provides the `setBinaryStream(index, input)` overload without a length parameter; support levels and how drivers transfer data vary, so test against the target database management system.

In `download`, the program **consumes the entire stream before closing `ResultSet` and `Connection`**. This is a critical point: do not return the `InputStream` directly from the method after `try-with-resources` has closed the connection. Some drivers tie the stream to the current row or transaction, so calling `result.next()` or another getter before exhausting the stream may also cause the stream to close or become invalid. If additional metadata is needed, read it before opening the stream.

`Files.newOutputStream(destination)` by default can create or overwrite the destination file. To avoid leaving a partially downloaded file after a network or database error, production applications should write to a temporary file on the same filesystem, verify the data, and then move the temporary file to the target name; delete the temporary file on failure. Choosing where to store files and handling user-supplied filenames must be validated at the application layer.

## 4. When Should You Use `java.sql.Blob` Directly?

`Blob` is useful when specialized LOB APIs are needed, such as querying the length or accessing a slice of the value where supported by the driver. `Blob`'s `getBytes(long pos, int length)` method uses a **1-based** starting position, unlike Java array indices which start at 0. However, `getBytes(...)` still allocates a byte array for the requested slice; calling it with a very large length still risks using too much heap.

The illustrative example below is scoped within a `ResultSet` already positioned at the row to read:

```java
import java.sql.Blob;

Blob blob = result.getBlob("payload");
if (blob != null) {
    try {
        long size = blob.length();
        System.out.println("BLOB size (bytes): " + size);

        try (InputStream input = blob.getBinaryStream();
             OutputStream output = Files.newOutputStream(destination)) {
            input.transferTo(output);
        }
    } finally {
        blob.free(); // Release resources held by Blob/driver.
    }
}
```

This snippet assumes the `result` and `destination` variables already exist, and that `InputStream`, `OutputStream`, `Files`, and `Path` are imported where used. It is not a standalone method. Some drivers use transaction-bound locators; therefore, you should read and free the BLOB **before closing the transaction/connection**, unless driver documentation guarantees otherwise.

`Connection.createBlob()` allows asking the driver to create a `Blob` object, then writing data into it via `setBinaryStream(...)` or `setBytes(...)` when supported. That is not a mandatory step for uploading: for transferring from a file to the database, `PreparedStatement.setBinaryStream(...)` is usually clearer and requires less resource management. When an application creates a `Blob` itself, it must still call `free()` when finished; do not keep that object in a long-lived cache.

With PostgreSQL, for example, a `BYTEA` column is typically suited to `setBytes()`/`getBytes()` or stream APIs supported by the driver; do not assume `getBlob()` always works with `BYTEA`. Specific LOB operations must be checked in the documentation and tested against the real driver.

## 5. "Streaming" Does Not Mean "Zero Memory Usage"

Using `InputStream`/`OutputStream` allows the application to process data sequentially, but **does not by itself guarantee that the JDBC driver reads and writes in small chunks over the wire or on the database side**. The driver may buffer data to know the length upfront, perform type conversions, or be constrained by server protocol limits. Some databases also retain internal copies when performing LOB operations.

Three sources of resource consumption must be distinguished:

| Source | What happens | How to control it |
|---|---|---|
| Application heap | Java code allocates a `byte[]` for the whole file or copies data | Choose stream APIs, avoid `readAllBytes()`/`getBytes()` for large payloads |
| Driver/server memory | The driver or database buffers or converts the content | Check driver documentation, test with large files, and measure heap/network |
| Connections and transactions | An open stream may hold onto `ResultSet`, connection, transaction, and LOB resources | Close resources promptly, set timeouts, and limit concurrent transfers |

`Statement.setFetchSize(n)` is only a **hint for the number of rows** to fetch per round trip of a query. It does not automatically turn a large BLOB column into a stream and does not guarantee resource usage corresponds strictly to `n` rows; some drivers require specific cursor or transaction configuration to take effect. Similarly, streaming uploads still require checking packet size limits, timeouts, and database management system settings.

When processing a result set with many rows containing BLOBs, read each row and release that row's stream before moving to the next row. Avoid collecting hundreds of `byte[]` values into a `List` before writing files: the memory cost will equal the **sum** of all retained payloads.

## 6. Distinguishing Binary Data from Large Text

Images, compressed archives, PDFs, or encrypted data are **binary**: the bytes must be preserved intact, typically via `BLOB` or an equivalent binary column type. Large text such as XML or multi-character reports may suit **CLOB** (*Character Large Object*) or the database management system's text type.

| Content type | Byte-oriented API | Character-oriented API |
|---|---|---|
| Images, PDF, ZIP | `setBinaryStream()` / `getBinaryStream()` | Do not use to interpret content as characters |
| Large Unicode text | Can be stored as bytes if the protocol requires it | `setCharacterStream()` / `getCharacterStream()`, or `Clob` API |

The difference lies in the **unit of processing**: binary streams work with bytes; `Reader`/`Writer` work with characters. When reading or writing text from a file, specify a character encoding such as UTF-8 to convert between bytes and characters consistently. Do not arbitrarily use `new String(bytes)` without specifying a charset to turn a binary file into text.

## 7. Choosing a Solution by Size and Business Requirements

There is no fixed size threshold mandated by JDBC for switching from `byte[]` to streams. The threshold depends on heap budget, concurrent request volume, upload limit policies, and how the driver processes data.

| Scenario | Reasonable choice | Reason |
|---|---|---|
| Thumbnail image of a few KB | `byte[]`, `setBytes()`, `getBytes()` | Concise, easy to verify, low heap cost |
| PDF file of tens of MB | `setBinaryStream()` and `getBinaryStream()` | Avoids reading the entire file into a byte array |
| Very large files or many concurrent downloads | Streams plus limits on size, duration, and connections; consider object storage depending on system architecture | Reduces heap pressure, avoids holding JDBC transactions/connections too long |
| Need to inspect size or use specific LOB APIs | `Blob.length()`, `Blob.getBinaryStream()` if supported by the driver | Accesses LOB metadata/object with controlled resources |
| Large text | CLOB/text and `Reader`/`Writer` | Preserves character semantics |

Storing BLOBs in the database has the advantage of leveraging the database's access control, transactions, and backups; in return, transferring many large files can increase storage footprint, backup time, and busy connections. In systems with high file-access frequency, storing files in object storage and keeping only metadata, paths, or object keys in the database is also an architectural option worth evaluating. JDBC APIs remain useful for managing metadata and business constraints.

## 8. Common Pitfalls and How to Verify

| Pitfall | Why it is dangerous | How to prevent it |
|---|---|---|
| `Files.readAllBytes()` for arbitrary files | Excessively large payloads can cause `OutOfMemoryError` | Enforce size limits and use streams |
| `getBytes()` on a LOB column of unknown size | The driver may allocate the entire value as a single array | Use `getBinaryStream()` / `Blob.getBinaryStream()` |
| Returning `InputStream` after closing `ResultSet` | The stream may no longer be valid | Consume the stream within the connection/result set lifecycle |
| Closing input before `executeUpdate()` | The driver has not finished reading the content | Keep input open until the statement finishes |
| Failing to call `Blob.free()` | Locators or driver resources may be retained | Use `try/finally` to call `free()` |
| Treating SQL `NULL` as an empty file | Wrong data semantics | Check `null` separately; an empty file has 0 bytes |
| Using `Blob.getBytes(1, (int) blob.length())` for very large files | Casting `long` to `int` can overflow and still allocates a large array | Read via stream or small bounded chunks |
| Assuming streams are always transferred in chunks by the driver | May buffer silently under the hood | Benchmark against the target driver and database |
| Writing directly to destination and failing midway | The target file may be partially written or overwritten | Write to a temporary file, verify, then rename/move to destination |

To verify the implementation, create at least three payloads: an empty file (0 bytes), a small file of a few kilobytes, and a file significantly larger than typical buffer memory. After upload/download, compare the size and **SHA-256** of the source file with the downloaded file; also test missing-ID scenarios and mid-transfer failures. Monitor heap, open connection counts, and processing time to detect driver buffering or resource-closing bugs. Tests must run against the **target driver and database**, because the same JDBC call does not always exhibit identical data transfer behavior across all database management systems.

## 9. Self-Check Questions

1. A 200 MB PDF file needs to be stored in the database. Why can `Files.readAllBytes()` followed by `setBytes()` be risky under dozens of concurrent uploads? Which pair of APIs is more suitable?
2. When `getBinaryStream()` returns an `InputStream`, can you close the `ResultSet` first and then read that stream in the HTTP controller layer? How would you structure the connection lifecycle?
3. Why is `java.sql.Blob` not necessarily an array holding the entire content? When must `free()` be called?
4. Are `BLOB NULL` and a zero-length BLOB the same? What happens if `getBytes()` is called in each case?
5. A program already uses `setBinaryStream()`, yet heap usage still spikes sharply. Which layers would you inspect before concluding the bug is in application code?

**Key takeaway:** `byte[]` is **content already residing on the heap**, `InputStream`/`OutputStream` are **sequential data transfer mechanisms**, while BLOB is **a binary value in the database** and `java.sql.Blob` is **the JDBC interface for working with that value**. For large files, prefer stream-based processing, keep JDBC resources open for the proper duration, and verify actual driver behavior.
