# Binding and Reading Binary Data

In **JDBC (Java Database Connectivity)**, binary data is a sequence of bytes stored and exchanged between a Java application and a relational database. Unlike character strings, a byte sequence does not necessarily have a character encoding or text structure: it may be a PNG image, a PDF file, compressed content, a digital signature, a public key, or a proprietary binary format.

JDBC provides three common approaches:

1. **`byte[]`** with `PreparedStatement#setBytes(...)` and `ResultSet#getBytes(...)`: simple for small or medium-sized data that can reside in memory.
2. **`InputStream`** with `setBinaryStream(...)` and `getBinaryStream(...)`: suitable when reading or writing incrementally, avoiding proactively allocating a large byte array in Java code.
3. **`java.sql.Blob`** with `setBlob(...)`, `getBlob(...)`, and `Blob` methods: represents a binary large object under the JDBC contract, usable when the driver/DBMS provides LOB handling.

These APIs share the same core goal of **storing and retrieving an exact byte sequence**. How data is stored inside the DBMS, size limits, and actual streaming capability depend on **the column type, JDBC driver, and query configuration**.

## 1. Distinguishing binary types in Java and SQL

In Java, a `byte` is 8 bits; `byte[]` holds a contiguous sequence of bytes. When storing byte sequences in a SQL column, the following types are commonly encountered:

| SQL/JDBC type | Common meaning | Practical notes |
|---|---|---|
| `BINARY(n)` | Fixed-length binary | May be byte-padded when the value is shorter than the declared length; check DBMS behavior. |
| `VARBINARY(n)` | Variable-length binary, up to `n` units per DBMS | Suits data with a clear upper bound. |
| `LONGVARBINARY` | Long binary in the JDBC type system | Whether a physical column type of the same name exists depends on the DBMS. |
| `BLOB` | Binary Large Object | Suitable for large data on DBMSs implementing BLOB; may provide a locator/stream. |

Corresponding JDBC type codes such as `Types.BINARY`, `Types.VARBINARY`, `Types.LONGVARBINARY`, and `Types.BLOB` are in `java.sql.Types`. They are **type codes at the JDBC interface**, not a guarantee that physical SQL type names are identical across all DBMSs.

Examples across several DBMSs:

| DBMS | Common column types | Characteristics to note |
|---|---|---|
| PostgreSQL | `bytea`; large objects are referenced by OID and a separate API | `bytea` is an inline binary type; the large-object API has a different mechanism and lifecycle. Do not equate `bytea` with PostgreSQL large objects. |
| MySQL | `BINARY`, `VARBINARY`, `TINYBLOB`, `BLOB`, `MEDIUMBLOB`, `LONGBLOB` | Each type has size limits; packet size limits and server configuration also matter. |
| SQL Server | `BINARY`, `VARBINARY`, `VARBINARY(MAX)` | `VARBINARY(MAX)` is used for large binary values; the driver has its own streaming/buffering mechanisms. |
| Oracle Database | `RAW`, `BLOB` | `RAW` suits bounded binary data; `BLOB` is for large data and provides a LOB API. |

A Java application can use `byte[]` with many of the column types above if the driver supports the conversion. However, **conversions are not one-to-one mappings**, and actual size limits must be verified on the target DBMS.

### Binary data is not a character string

Images, compressed archives, or PDF files contain arbitrary bytes. Do not use:

```java
// Wrong when applied to arbitrary binary data:
String text = new String(fileBytes);
byte[] reconstructed = text.getBytes();
```

Both calls involve *character encoding*. Interpreting bytes as characters can replace invalid byte sequences, corrupting the original data. If you truly need to represent a byte sequence as text, use **Base64** or **hex** with explicit encoding/decoding; however, when a SQL column supports storing bytes directly, prefer a binary type to avoid the size overhead of text encoding.

## 2. Choosing an API by size and processing style

| Need | Writing data | Reading data | Memory usage in Java code |
|---|---|---|---|
| Thumbnails, short binary tokens, content already in RAM | `setBytes(index, byte[])` | `getBytes(index/name)` | Must hold a `byte[]` containing the entire value. |
| File on disk to transmit to DBMS | `setBinaryStream(index, InputStream, length)` | — | Can feed data gradually from `InputStream`; driver may still buffer internally. |
| Exporting a file from DBMS to disk or network | — | `getBinaryStream(index/name)` | Application can copy in chunks instead of allocating a large `byte[]`. |
| Need LOB API operations, knowing size or reading a range | `setBlob(...)` | `getBlob(...)` | Depends on whether `Blob` is a locator or preloaded data; reading all via `getBytes()` still consumes memory. |

**There is no universal guarantee that calling a stream API will always use constant memory.** Depending on the driver and column type, the driver may read the entire payload before sending, or buffer the full result before returning an `InputStream`. For very large files, benchmark with the actual driver, SQL type, and DBMS version in use.

## 3. Writing `byte[]` with `PreparedStatement#setBytes`

Suppose the `binary_documents` table has `id` as `BIGINT` and `payload` as a binary column large enough to hold the data. Concrete DDL example on PostgreSQL:

```sql
CREATE TABLE binary_documents (
    id BIGINT PRIMARY KEY,
    payload BYTEA NOT NULL
);
```

For other DBMSs, replace `BYTEA` with the corresponding binary type and check size limits. When a byte array is already in memory, it can be written as follows:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void insertBytes(DataSource dataSource, long id, byte[] content)
        throws SQLException {
    if (content == null) {
        throw new IllegalArgumentException("content cannot be null");
    }

    String sql = "INSERT INTO binary_documents (id, payload) VALUES (?, ?)";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);
        statement.setBytes(2, content);
        statement.executeUpdate();
    }
}
```

In this example:

- `setLong(1, id)` binds the record key, while **`setBytes(2, content)` binds the binary data to the second parameter**. Parameter indices in JDBC start at 1.
- `PreparedStatement` passes the data as a typed parameter; the program does not have to concatenate a string representation of bytes into SQL.
- The method only works if the data fits the column type/length, the DBMS accepts it, and the connection is appropriately configured.
- `byte[]` already resides in RAM; if the file is very large, reading the entire file into a `byte[]` can create memory pressure.

Preserving exact byte order is critical. `setBytes()` does not inspect PNG, PDF, or ZIP formats, nor does it repair or validate file contents; the DBMS stores bytes according to the column type's capabilities.

### Why use parameters instead of string concatenation?

Do not convert bytes to a hex string and concatenate directly into a SQL statement:

```java
// Avoid ad-hoc SQL construction from data:
String sql = "INSERT INTO binary_documents (id, payload) VALUES ("
           + id + ", '" + someEncodedValue + "')";
```

The example above both depends on DBMS literal syntax and creates risk if content originates from untrusted input. `PreparedStatement` separates **the SQL statement** from **the binary value**; the driver can encode parameters using the DBMS's proper protocol.

## 4. Reading a full `byte[]` with `ResultSet#getBytes`

When data fits comfortably in memory, `getBytes(...)` returns the byte sequence corresponding to the column:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public static byte[] loadBytes(DataSource dataSource, long id)
        throws SQLException {
    String sql = "SELECT payload FROM binary_documents WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);

        try (ResultSet rows = statement.executeQuery()) {
            if (!rows.next()) {
                return null; // Record not found.
            }
            return rows.getBytes("payload");
        }
    }
}
```

`getBytes("payload")` reads by **column label**. If only one column is queried, `getBytes(1)` is equivalent. `ResultSet` must be positioned on a valid row after `next()`; do not read before `next()` succeeds.

**Three states must be distinguished** when designing APIs:

1. No record exists with the requested `id`.
2. A record exists, but the column's SQL value is `NULL`, if allowed by the schema.
3. A record exists and the binary value has length 0 or greater than 0.

The example above returns `null` for not-found because the example schema specifies `payload NOT NULL`. If the column can be `NULL`, `getBytes(...)` also returns `null` in that case; the application needs a different return type or an existence check to distinguish them. An **empty array `new byte[0]` differs from SQL `NULL`**.

Do not use `getBytes()` to download multi-gigabyte files just because the API call is short: it requires a byte array holding the entire value, and the driver may allocate additional buffers.

## 5. Binding data directly from an `InputStream`

When data resides in a file, `setBinaryStream` lets you pass an `InputStream` to a SQL parameter without explicitly calling `Files.readAllBytes(...)`.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void insertFile(DataSource dataSource, long id, Path path)
        throws SQLException, IOException {
    long length = Files.size(path);

    String sql = "INSERT INTO binary_documents (id, payload) VALUES (?, ?)";
    try (InputStream input = Files.newInputStream(path);
         Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setLong(1, id);
        statement.setBinaryStream(2, input, length);
        statement.executeUpdate();
    }
}
```

`setBinaryStream(int, InputStream, long)` supplies the **expected byte count**. There is also a `setBinaryStream(index, input)` overload without length; support and efficiency of each overload depend on the driver. For stable file data, knowing the size gives the driver extra information for transmitting the parameter.

Notes when working with streams:

- **Do not close `InputStream` before `executeUpdate()` completes.** The driver may consume the stream during execution, or even read part of it when binding the parameter.
- If declaring a length, ensure the stream supplies the matching number of bytes. If the file is modified while being read, the size obtained from `Files.size(path)` may no longer match; the driver may report an error or exhibit vendor-specific behavior.
- Close `InputStream` using `try-with-resources`, and close `PreparedStatement`/`Connection` in their proper ownership scope.
- **Streaming at the API level does not guarantee streaming over the network or in driver memory.** Verify actual behavior with large files.
- The DBMS column may have a lower size limit than the file; check data limits, permissions, quotas, and timeouts.

### When you only have an `InputStream` without knowing the length beforehand

If content comes from a live stream, `InputStream` cannot necessarily measure its byte count without reading to the end. One option is the overload:

```java
statement.setBinaryStream(2, inputStream);
```

However, some drivers or column types require knowing the length upfront or do not optimize this approach well. For high compatibility, you can spool to a size-bounded temporary file and measure its length, or apply an appropriate LOB API supported by the driver. Do not use `InputStream.available()` as the total data size: per the `InputStream` contract, it only reports bytes readable without blocking.

## 6. Reading data with `getBinaryStream` and writing to a file

To export a large binary value, read the stream while `ResultSet`, `PreparedStatement`, and `Connection` remain open. The example below uses Java 9+ with `InputStream#transferTo(OutputStream)`:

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

public static boolean exportFile(
        DataSource dataSource, long id, Path destination)
        throws SQLException, IOException {
    String sql = "SELECT payload FROM binary_documents WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setLong(1, id);
        try (ResultSet rows = statement.executeQuery()) {
            if (!rows.next()) {
                return false; // Document not found.
            }

            try (InputStream input = rows.getBinaryStream("payload")) {
                if (input == null) {
                    throw new SQLException("payload column is SQL NULL");
                }
                try (OutputStream output = Files.newOutputStream(destination)) {
                    input.transferTo(output);
                }
            }
            return true;
        }
    }
}
```

The function returns `false` if no record is found; with `payload NOT NULL`, `input == null` is abnormal and reported explicitly. **Overwriting the destination file can begin before the entire stream has been read successfully.** In applications that must preserve the old file on failure, write to a temporary file first and rename/move it into place only after completion and verification; clean up temporary files on error.

Key lifecycle points:

1. `ResultSet#getBinaryStream(...)` is called while the cursor is positioned on the row to be read.
2. The stream is consumed completely **before calling `rows.next()` again** or closing the result set. Per the JDBC contract, certain cursor movements or reading subsequent columns can cause open streams to close.
3. If you also need `id`, `file_name`, or metadata from the same row, read those columns **before opening and consuming the binary stream**.
4. `try-with-resources` closes `OutputStream`, `InputStream`, and JDBC resources in their respective scopes, even if copying throws an exception.

Reading with `getBinaryStream()` avoids proactively allocating a large byte array in code, though the driver might still have buffered data from the DBMS. Measure and pick the right driver/column type for high-volume workloads.

### Manual chunked copying when not using `transferTo`

```java
byte[] buffer = new byte[8192];
int count;
while ((count = input.read(buffer)) != -1) {
    output.write(buffer, 0, count);
}
```

`8192` is an illustrative application-side buffer size, **not the JDBC fetch size**. Do not use `while (input.available() > 0)` to read a stream to completion: `available()` does not reliably indicate whether the stream has reached EOF. Under the `InputStream` contract, end-of-stream is determined when `read()` returns `-1`.

## 7. Working with `Blob`

`java.sql.Blob` represents a **Binary Large Object** value in the JDBC API. Depending on the DBMS/driver, it can be an in-RAM wrapper or a **locator** pointing to data stored on the database side. Therefore, do not assume `Blob` is always lightweight or usable after the transaction/connection has ended.

Key methods:

| Method | Meaning |
|---|---|
| `ResultSet#getBlob(...)` | Retrieves the value as a `Blob`; may be `null` if SQL `NULL`. |
| `Blob#length()` | Gets the binary value's length in bytes as a `long`. |
| `Blob#getBytes(long pos, int length)` | Reads a slice of bytes; `pos` is **1-based** per JDBC. |
| `Blob#getBinaryStream()` | Obtains a stream to read the binary data. |
| `Blob#position(...)` | Finds the position of a byte sequence or another Blob within the object if supported. |
| `Blob#free()` | Releases resources associated with the `Blob` per the JDBC contract. |
| `Connection#createBlob()` | Requests creating an empty `Blob` object for writing; support depends on the driver. |

Example reading a `Blob` for streaming processing:

```java
Blob blob = rows.getBlob("payload");
if (blob != null) {
    try {
        System.out.println("Size: " + blob.length());
        try (InputStream input = blob.getBinaryStream()) {
            processBinaryStream(input); // Application-defined helper.
        }
    } finally {
        blob.free();
    }
}
```

This snippet requires `import java.sql.Blob;` and `import java.io.InputStream;`. `Blob` **is not `AutoCloseable`**, so it cannot be placed directly in `try-with-resources`; `free()` is a separate release operation that can throw `SQLException`. The illustrative pattern prioritizes readability; in production logic, handle cases where both main work and `free()` fail so the primary error is not masked.

Do not call `blob.getBytes(1, (int) blob.length())` on very large data: casting `long` length to `int` can overflow, and `getBytes` still allocates an array holding the entire requested slice. When reading a portion via `getBytes(pos, length)`, remember that **positions in `Blob` are 1-based**.

### Writing with `setBlob`

JDBC provides overloads such as:

```java
statement.setBlob(2, blob);               // Using a Blob object.
statement.setBlob(2, inputStream, length); // Using a stream and length.
```

When an application receives a `Blob` from the driver or creates one via `Connection#createBlob()`, `setBlob` may be suitable. How drivers represent BLOBs and which overloads are supported vary in practice. **There is no need to turn every `byte[]` into a `Blob`**: for small data, `setBytes` is usually simpler.

## 8. SQL `NULL`, empty arrays, and fixed-length binary data

SQL `NULL` expresses **the absence of a value**; it is not a zero byte and not the same as a zero-length byte array. When writing:

```java
import java.sql.Types;

if (content == null) {
    statement.setNull(2, Types.BLOB); // If the parameter belongs to a BLOB column.
} else {
    statement.setBytes(2, content);
}
```

For a `VARBINARY` column, the appropriate type code is usually `Types.VARBINARY`. For vendor-specific types such as PostgreSQL `bytea`, binding NULL can sometimes require specifying the column type/cast per driver capabilities. **Choose the SQL type code that actually matches the column**, rather than using `Types.BLOB` for every binary type out of habit.

When reading:

```java
byte[] payload = rows.getBytes("payload");
if (payload == null) {
    // Column is SQL NULL, if schema permits.
} else if (payload.length == 0) {
    // Binary value exists, and it is an empty array.
}
```

Likewise, `getBinaryStream(...)` and `getBlob(...)` can return `null` when the column is SQL `NULL`. You can call `rows.wasNull()` **immediately after the getter being checked** to confirm NULL state. Do not call another getter before `wasNull()`, as it reflects the most recent column read.

With fixed-length `BINARY(n)`, the DBMS may **pad bytes** onto shorter values; thus, data read back does not necessarily have the same length as the input array. If you need to preserve variable lengths and recover exact bytes, choose an appropriate `VARBINARY` or `BLOB` type and run round-trip tests with the specific DBMS.

## 9. Preserving data and integrity during file transfers

Storing exact bytes is not just calling the right getter/setter. Applications must also decide on related metadata and safeguards:

- **Length:** validate size limits before writing; for uploads of unknown length, cap the number of bytes allowed to be read.
- **Content type:** store the MIME type if needed by business logic, such as `application/pdf` or `image/png`. MIME type is application metadata and does not guarantee actual content validity.
- **Filename:** store separately in a text column; never treat a user-supplied filename as a safe path for writing directly on the server.
- **Checksum:** to detect corruption, compute SHA-256 over the original byte sequence on write and on read; compare using the same byte representation.
- **Data consistency:** if a record has metadata and a payload, write both within an appropriate transaction to avoid metadata existing without content.
- **Access control:** binary data may contain private documents; enforce upload/download authorization and avoid logging full payloads.

Example verifying a small byte sequence after write/read:

```java
byte[] original = new byte[] {0, 1, 2, (byte) 0xFF, 0, 10};
insertBytes(dataSource, 1001L, original);
byte[] restored = loadBytes(dataSource, 1001L);

if (!java.util.Arrays.equals(original, restored)) {
    throw new IllegalStateException("Binary data mismatch");
}
```

This example assumes ID `1001` does not yet exist and uses the two helper methods shown above. Note that the test includes both `0x00` and `0xFF` bytes: they are ordinary data in a binary array and must never be treated as string terminators.

## 10. Resource management when reading/writing large binary payloads

Streaming reads and writes require several resources to remain alive concurrently:

```mermaid
flowchart LR
    F[File or data source] --> I[InputStream]
    I --> P[PreparedStatement\nsetBinaryStream]
    P --> D[(DBMS)]
    D --> R[ResultSet\ngetBinaryStream]
    R --> O[OutputStream]
    O --> T[Destination file]
```

On the write path, the source `InputStream` must stay open until the driver finishes consuming it and executing the statement. On the read path, `ResultSet`, `Statement`, and `Connection` must remain valid until all data has been read. If a stream must be owned by the caller, the repository API must clearly specify who closes the stream and associated JDBC resources. More simply, process the stream **directly inside the repository method** and return the completed result.

**Important limits to remember:**

1. **Do not call `getBinaryStream()` and then close `ResultSet` before consuming the stream.** The stream typically depends on open JDBC resources.
2. **Do not assume `setFetchSize` controls binary stream chunk size.** Fetch size governs how the driver fetches `ResultSet` rows, not how many LOB bytes are read per call.
3. **Do not hold a connection indefinitely** while waiting on a slow network upload or writing to a slow client. Consider timeouts, decoupled storage, or batching strategies if required.
4. **Do not share a `Connection` across multiple threads concurrently** without an explicit thread-safety contract.
5. **Do not swallow I/O or SQL exceptions.** Streams can throw `IOException`, JDBC can throw `SQLException`, and closing resources can also fail.
6. **Do not treat a stream API as guaranteeing unlimited payload capacity.** DBMSs have column/LOB limits, drivers may buffer, and the Java heap is finite.

### Store in database or object storage?

JDBC allows storing binary data in tables, which is convenient when managing access control, metadata, and transactions inside one DBMS. However, for large files or heavy download traffic, many systems use **object storage** and keep only the URL/object key in the database. That approach has different transaction, backup, security, and operational properties: updating the DB record and the object in storage does not naturally sit inside a single JDBC transaction. Choose based on file size, access frequency, consistency requirements, and operational capability.

## 11. Common errors

| Symptom / pattern | Cause | Fix |
|---|---|---|
| Reading an image with `getString()` then `getBytes()` on the string | Binary data interpreted as characters | Use `getBytes()`, `getBinaryStream()`, or `Blob`. |
| Downloading a very large file with `getBytes()` | Allocates an array holding the entire payload | Use streams if driver/DBMS support them and measure memory. |
| `setBinaryStream(...)` with stream closed before `executeUpdate()` | Driver has no remaining source to read | Keep the stream open throughout execution and close afterward. |
| Using `available()` as total file size | `available()` does not indicate total length | Use known file size, or the lengthless overload if supported. |
| Using `BINARY(32)` for variable-length binary keys | Fixed type may pad bytes | Use appropriate `VARBINARY`/BLOB and test boundary values. |
| Using `setNull(index, Types.VARCHAR)` for a BLOB column | Wrong target SQL type declaration | Pick the type code/cast properly recognized by the driver. |
| Confusing `NULL` with `byte[0]` | Not distinguishing missing data from empty data | Check `getBytes() == null` or `wasNull()`. |
| Closing `Connection` before finishing reading `InputStream` from ResultSet | Read stream invalidated | Consume/close stream within the ResultSet/Connection scope. |
| Using `Blob#getBytes(1, (int) blob.length())` for large files | `int` overflow or out-of-memory | Use `Blob#getBinaryStream()` and read in chunks. |
| Assuming streams guarantee zero buffering | Driver may buffer internally | Check driver documentation and measure real heap/throughput. |

## 12. Applied scenarios

**Scenario A — Storing a 30 KB avatar image:** The image is already in a `byte[]`. Which API should be used? → You can usually use `PreparedStatement#setBytes()` and `ResultSet#getBytes()` for a straightforward path; still enforce size limits and validate content.

**Scenario B — Exporting a 500 MB report file:** Should you use `getBytes()` then `Files.write(...)`? → That can require substantial memory. Prefer `getBinaryStream()` and chunked copying after verifying the driver/DBMS handles large payloads cleanly.

**Scenario C — Column is `BINARY(16)`:** Writing a 12-byte `byte[]`, are you guaranteed to read back 12 bytes? → No. The DBMS may pad it to 16 bytes. Choose the column type based on length-preservation requirements and run round-trip tests.

**Scenario D — A field holds SQL `NULL`:** What does `getBinaryStream("payload")` return? → It can return `null`; do not create an `InputStream` from an empty array and treat it as missing data. Distinguish record non-existence from a column with NULL.

**Scenario E — The driver supports `setBinaryStream()`:** Is a 1 GB upload guaranteed to use very little heap? → No. The driver may buffer part or all of it. Measure and verify column type, protocol, connection, and driver limits.

**Scenario F — Reading a BLOB:** `Blob#length()` returns `long`. Why not cast to `int` and call `getBytes()` for the whole content? → The value may exceed `int` range; moreover, allocating a huge array may be unsuitable. Use a stream or read in chunks as needed.

**Scenario G — Upload validation:** A user uploads a file claiming `image/png`, but its content is invalid. Does JDBC automatically validate PNGs? → No. JDBC transfers bytes; the application must validate format, size, and security policies before storing or serving it.

## Key takeaways

In JDBC, **`setBytes`/`getBytes`** suits small or medium `byte[]` payloads, **`setBinaryStream`/`getBinaryStream`** lets applications read and write data as streams, and **`Blob`** provides a contract for managing binary large objects when supported by the driver. Choose SQL types such as `VARBINARY`, `BLOB`, or vendor-specific types according to size and data semantics; distinguish SQL `NULL` from empty arrays; keep JDBC resources and streams alive long enough; run round-trip tests; and verify actual streaming behavior. The goal is **storing exact bytes and managing resources safely** throughout database exchanges.
