# Binding Large Data Using Input Streams in JDBC

In the **Large Data** chapter, Java applications using JDBC may need to store images, PDF documents, attachments, or long text in a relational database. If the entire content is read into a `byte[]` or `String` before calling `PreparedStatement`, memory consumption can spike sharply when multiple file upload requests run concurrently. JDBC allows **binding SQL parameters from streams**: `InputStream` for binary data and `Reader` for character data.

For example, a 200 MB file does not have to exist simultaneously as a 200 MB byte array on the Java heap just to execute an `INSERT`. The application can open an `InputStream`, pass it to `PreparedStatement.setBinaryStream(...)` or `setBlob(...)`, and let the driver read it during execution. However, **stream APIs do not guarantee that every driver transfers data in chunks using constant memory**: a driver may buffer data due to protocol, configuration, batching, or BLOB/CLOB support characteristics.

This lesson guides you through choosing the right JDBC methods, using `DataSource` and `PreparedStatement` to send large content as parameters, managing stream lifecycles, handling data length, transactions, and verifying driver portability. The examples apply to CRUD operations involving large data while using standard JDBC APIs.

## 1. Distinguishing Binary Data from Character Data

The first step is classifying the **nature** of the data being stored:

| Input data | Appropriate Java type | Common SQL column type | JDBC method |
| --- | --- | --- | --- |
| Images, PDF, ZIP, or arbitrary bytes | `InputStream` | `BLOB`, `VARBINARY`, `LONGVARBINARY`, or equivalent | `setBinaryStream(...)` or `setBlob(...)` |
| Long Unicode text | `Reader` | `CLOB` or equivalent large text type | `setCharacterStream(...)` or `setClob(...)` |
| National text with NCHAR/NCLOB types | `Reader` | `NCLOB`, `NVARCHAR`, `LONGNVARCHAR` | `setNCharacterStream(...)` or `setNClob(...)` |
| Text strictly using US-ASCII | `InputStream` | Appropriate character type | `setAsciiStream(...)` |

**`InputStream` reads bytes; `Reader` reads characters.** Do not use `setAsciiStream` for Vietnamese text with diacritics or multi-byte UTF-8 data and assume the driver will interpret Unicode properly. For text, choose the charset when turning bytes into characters; with `Reader`, the driver receives character data and converts it to the storage representation supported by the DB.

For a PDF file, the data must be preserved **byte-for-byte**: use `InputStream`. For a Vietnamese article, if business logic needs searching, sorting, or SQL text processing, you can use `Reader` and a character column type.

### Data transfer diagram

```text
File/network source
    |
    | InputStream (bytes) / Reader (characters)
    v
PreparedStatement.setBinaryStream / setCharacterStream / setBlob / setClob
    |
    | Value bound to ? parameter
    v
PreparedStatement.executeUpdate()
    |
    | JDBC driver transfers data using DB protocol
    v
BLOB / CLOB / corresponding SQL column
```

The stream **may be read by the driver when `executeUpdate()` runs**, not necessarily immediately at the `setBinaryStream(...)` call. Therefore, the data source must stay open and readable until execution completes.

## 2. Overloads to Know When Binding Streams

`PreparedStatement` provides several overloads so applications can choose based on column type and length information:

| API | Source type | Meaning |
| --- | --- | --- |
| `setBinaryStream(index, inputStream)` | `InputStream` | Sends bytes without declaring length upfront |
| `setBinaryStream(index, inputStream, longLength)` | `InputStream` | Sends bytes with expected byte count |
| `setBlob(index, inputStream)` | `InputStream` | Binds SQL `BLOB` data from a byte source |
| `setBlob(index, inputStream, longLength)` | `InputStream` | Binds `BLOB` with byte length |
| `setCharacterStream(index, reader)` | `Reader` | Sends character data when character count is unknown |
| `setCharacterStream(index, reader, longLength)` | `Reader` | Sends character data with expected character count |
| `setClob(index, reader)` | `Reader` | Binds SQL `CLOB` type from a character source |
| `setClob(index, reader, longLength)` | `Reader` | Binds `CLOB` with expected character count |

In the table, `longLength` indicates a value of type `long`, not the literal parameter name in Java. Overloads without length and overloads taking `long` belong to modern JDBC versions, widely available since JDBC 4.0. Older drivers may support only certain overloads or throw `SQLFeatureNotSupportedException`.

**Choose by column type:** For a `BLOB` column, `setBlob(...)` expresses intent clearly. `setBinaryStream(...)` is also commonly supported by drivers for binary data, though type-conversion constraints may differ. Similarly, `setClob(...)` is explicit for `CLOB`, while `setCharacterStream(...)` is useful for large text types accepted by the driver.

`setBytes(index, byte[])` and `setString(index, String)` remain suitable for small content already residing in memory. For very large files, avoid creating giant byte arrays or `String`s just to use those two methods.

## 3. Creating an Illustrative Table and Defining the Data Contract

Suppose the application has two kinds of data:

```sql
-- Illustrative SQL syntax: adjust for the database management system in use.
CREATE TABLE attachment (
    id          BIGINT PRIMARY KEY,
    file_name   VARCHAR(255) NOT NULL,
    media_type  VARCHAR(100) NOT NULL,
    content     BLOB NOT NULL
);

CREATE TABLE article_document (
    id          BIGINT PRIMARY KEY,
    body        CLOB NOT NULL
);
```

Some DBs use `BYTEA`, `VARBINARY(MAX)`, `TEXT`, or specific LOB types instead of `BLOB`/`CLOB`. Do not assume this DDL runs verbatim on every product. Check size limits of the column, driver, and DB protocol before accepting large files.

The application contract should specify clearly:

- `attachment.content` stores **raw bytes**; downloading must restore the exact uploaded content.
- `article_document.body` stores **characters**; bytes in the source file are decoded using a specified charset, such as UTF-8.
- `file_name` and `media_type` are metadata, not proof that the byte content actually belongs to a given format.
- Size limits, allowed formats, and where input validation occurs must be clearly designed before executing SQL.

## 4. Writing a BLOB from a File Using `setBinaryStream` with Length

The following example takes a `Path`, opens a stream from the file, sets the length via `Files.size(...)`, and writes the data using `PreparedStatement`.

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

public final class AttachmentRepository {
    private final DataSource dataSource;

    public AttachmentRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void insert(long id, String fileName, String mediaType, Path file)
            throws IOException, SQLException {
        Objects.requireNonNull(file);
        Objects.requireNonNull(fileName);
        Objects.requireNonNull(mediaType);

        long byteCount = Files.size(file);
        String sql = """
                INSERT INTO attachment (id, file_name, media_type, content)
                VALUES (?, ?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             InputStream input = Files.newInputStream(file);
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, id);
            ps.setString(2, fileName);
            ps.setString(3, mediaType);
            ps.setBinaryStream(4, input, byteCount);

            int updated = ps.executeUpdate();
            if (updated != 1) {
                throw new SQLException(
                        "INSERT must affect exactly one row: " + updated);
            }
        }
    }
}
```

The example uses a SQL *text block* (Java 15+); you can substitute a regular string on older Java versions. The `?` parameters separate data values from the SQL statement, avoiding concatenating bytes or filenames into SQL. `try-with-resources` closes `PreparedStatement` before `InputStream`, then closes or returns `Connection` to the pool.

`Files.size(file)` has type `long` and represents the file's **byte count** at the time of inspection. With `setBinaryStream`, the passed length is the number of bytes, not characters. On older drivers that only support overloads taking `int`, do not cast `long` to `int` if the file can exceed `Integer.MAX_VALUE`.

**Practical caveat:** Between `Files.size` and when the driver reads, the file may have changed. If the actual byte count does not match the declared length, the driver may throw an error, read incomplete data, or behave differently depending on the database. For critical uploads, use a source immutable during the write window, verify size and checksum, and control mutations to the source file.

## 5. When Length Is Unknown Upfront: Overloads Without `length`

Data sources from HTTP, object storage, or streams generated on the fly may not provide a reliable total byte count. When supported by the driver, use the lengthless overload:

```java
import java.io.InputStream;
import java.io.IOException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public void saveFromStream(
        DataSource dataSource, long id, String fileName,
        String mediaType, InputStream source)
        throws IOException, SQLException {
    String sql = """
            INSERT INTO attachment (id, file_name, media_type, content)
            VALUES (?, ?, ?, ?)
            """;

    // This method takes ownership of source and closes it after executeUpdate().
    try (InputStream input = source;
         Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, id);
        ps.setString(2, fileName);
        ps.setString(3, mediaType);
        ps.setBinaryStream(4, input);
        ps.executeUpdate();
    }
}
```

This snippet illustrates passing an `InputStream` directly. In real APIs, decide clearly **who owns the responsibility for closing `source`**: the method receiving the stream may close it as in the example, or let the caller manage it, but avoid double-closing when the stream is tied to a resource with its own lifecycle.

**Do not use `input.available()` to measure total length.** `available()` only estimates how many bytes can be read without blocking at the time of the call, not the total size of the stream. For sources of unknown size, if the driver does not support the lengthless overload, write the source into bounded temporary storage to determine the total length and open a fresh stream, or choose another large-data write method supported by the driver.

Do not assume `setBinaryStream(index, input)` automatically streams data in protocol-level chunks. The driver may need to buffer content to compute length or optimize the statement; **omitting `length`** does not mean **zero memory usage**.

## 6. Writing Long Text Using `Reader` and `setClob`

For Vietnamese text, the goal is storing **characters**, not a byte sequence from a file. `Reader` allows decoding content according to a charset at the data-source boundary.

```java
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public void insertArticle(
        DataSource dataSource, long id, Path utf8File)
        throws IOException, SQLException {
    String sql =
            "INSERT INTO article_document (id, body) VALUES (?, ?)";

    try (Connection connection = dataSource.getConnection();
         Reader reader = Files.newBufferedReader(
                 utf8File, StandardCharsets.UTF_8);
         PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, id);
        ps.setClob(2, reader);
        ps.executeUpdate();
    }
}
```

`Files.newBufferedReader(..., UTF_8)` decodes file bytes as UTF-8 into Java characters. Next, `setClob(...)` instructs the driver to store the character data into the `CLOB` column. When using a large text column other than `CLOB`, `setCharacterStream(2, reader)` may be appropriate if the driver supports the target type.

**Do not pass `Files.size(utf8File)` as the `length` of `setClob` or `setCharacterStream`.** `Files.size` counts bytes, whereas overloads accepting `Reader` expect character count. A Vietnamese letter with diacritics or a non-ASCII character can take multiple bytes in UTF-8. Accurate character counting must also follow the convention used by the API/driver; if you do not have a verified character count, use the overload without length.

For SQL national character columns like `NCLOB`, you can use `setNClob(index, reader)` or `setNCharacterStream(index, reader)` when supported by the DB/driver. Not every DB has a separate `NCLOB` type; do not select a method solely because text contains Unicode while ignoring the actual column type.

## 7. Managing the Lifecycle of `InputStream` and `Reader`

A common mistake is closing the source immediately after calling `setBinaryStream`:

```java
// WRONG: the driver may not have read the data yet at setBinaryStream time.
InputStream input = Files.newInputStream(file);
ps.setBinaryStream(1, input);
input.close();
ps.executeUpdate(); // May fail because the stream is already closed.
```

The proper sequence:

```text
Open source and PreparedStatement
         |
         v
Bind InputStream/Reader to ? parameter
         |
         v
executeUpdate()/execute() or executeBatch()
         |
         v
Wait for JDBC execution to finish, check errors/update count
         |
         v
Close ResultSet (if any), Statement, InputStream/Reader
         |
         v
Finish transaction and return Connection within proper ownership scope
```

Rules to remember:

1. **Keep the stream open until the statement finishes executing.** Some drivers begin reading only during `execute...()`.
2. **An input stream maintains read-position state.** Once read to the end, you cannot assume calling `executeUpdate()` again with the same stream will read the same data. Open a fresh stream when re-executing.
3. **Do not share a single stream across concurrent requests.** Use an independent source per operation so each stream has a clear lifecycle.
4. **Close even on errors.** `try-with-resources` handles exception paths better than closing only on the success path.
5. **Avoid pre-loading the entire file.** `Files.readAllBytes(file)` or `Files.readString(file)` wrapped in `ByteArrayInputStream`/`StringReader` still puts all the data in memory; it defeats the goal of reducing heap usage.

If the source is an HTTP request or a stream from another service, decide clearly whether the caller or the repository is responsible for closing it. Do not let a statement continue using a stream after the web layer has closed the request.

## 8. Streams, Transactions, and Mid-Stream Failures

Writing a LOB is a DB data operation subject to the same transaction rules as other `INSERT`/`UPDATE` statements. If a business operation writes both metadata records and LOB data or spans multiple tables, place the related statements **within the same transaction** when supported by the DB:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (InputStream input = Files.newInputStream(file);
         PreparedStatement ps = connection.prepareStatement(
                 "UPDATE attachment SET content = ? WHERE id = ?")) {
        ps.setBinaryStream(1, input, Files.size(file));
        ps.setLong(2, attachmentId);

        if (ps.executeUpdate() != 1) {
            throw new SQLException("Failed to update exactly one attachment");
        }
        connection.commit();
    } catch (SQLException | IOException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This snippet illustrates a transaction owned by the method, assuming `dataSource` supplies a fresh connection in an appropriate auto-commit mode; with connection pools or frameworks, follow the transaction management contract and restore connection state before reuse. Production implementations should also handle `commit()` failures and indeterminate transaction states; do not automatically retry a large data creation operation without deduplication mechanisms.

If reading the stream fails midway during `executeUpdate()`, the driver may throw `SQLException` (possibly wrapping the source exception). The statement may have already sent partial data to the DB; rolling back the transaction is essential if the overall operation must be atomic. **Do not infer that JDBC automatically aborts the entire transaction merely because an exception occurred**, and do not assume all engines share identical transaction behavior for LOBs.

With DB-created `BLOB`/`CLOB` locators, resource and transaction lifecycles can differ from passing `InputStream`/`Reader` directly. This lesson favors passing streams into statements; if you use locators, read driver documentation carefully and manage `free()` as needed.

## 9. Batching with Large Data: Be Careful Retaining Streams

`PreparedStatement.addBatch()` allows sending multiple parameter sets, but when parameters are large data streams, never assume the driver has already consumed them at `addBatch()`.

```java
// WRONG: the stream may be closed before executeBatch() reads the data.
for (Path file : files) {
    try (InputStream input = Files.newInputStream(file)) {
        ps.setBinaryStream(1, input);
        ps.addBatch();
    }
}
ps.executeBatch();
```

For batching to be truly safe, each entry needs its own source kept open until `executeBatch()` finishes, or a driver mechanism **verified** to consume the data immediately when added to the batch. Example of organizing batch resources:

```java
List<InputStream> opened = new ArrayList<>();
try {
    for (Path file : files) {
        InputStream input = Files.newInputStream(file);
        opened.add(input);
        ps.setBinaryStream(1, input, Files.size(file));
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();
    // Inspect counts/BatchUpdateException; commit/rollback in the owning layer.
} finally {
    // Close in reverse order after executeBatch() finishes or fails.
    for (int i = opened.size() - 1; i >= 0; i--) {
        try {
            opened.get(i).close();
        } catch (IOException closeFailure) {
            // Integrate with the application's error logging/cleanup mechanism.
        }
    }
}
```

This illustration assumes `ps` is already prepared, and `files` plus `List`/`ArrayList`/`Path`/`InputStream`/`Files`/`IOException` are imported. In production code, retain or attach *suppressed exceptions* for stream-closing errors if closing fails, avoiding masking the primary exception. Do not build batches that are too large: many simultaneously open streams consume file descriptors, and the driver may buffer all batch data in RAM.

For very large LOBs, **executing row by row within a transaction or splitting into small chunks** can make resource usage easier to control than large batches. Benchmark against the actual DB/driver and measure heap, connection count, file descriptors, and throughput before settling on an approach.

## 10. Common Pitfalls and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `Files.readAllBytes` for very large files | Heap spikes, likely `OutOfMemoryError` | Use `InputStream` directly or a bounded streaming source |
| Closing the stream before `executeUpdate` | Driver reads from a closed stream | Keep the source open until execution completes |
| Calling `setBinaryStream` and re-executing with the same consumed stream | Missing data or EOF error | Open a new stream for each attempt |
| Using `setAsciiStream` for Unicode text | Garbled characters or data loss | Use `Reader`, `setCharacterStream`/`setClob` with an explicit charset |
| Using `Files.size` as the length of a `Reader` | Confuses byte count with character count | Use the lengthless overload or compute exact character count |
| Casting a `long` length to `int` | Integer overflow, wrong length bound | Use the `long` overload if supported and check DB limits |
| Using `InputStream.available()` to estimate file length | May report a shorter length than actual | Use `Files.size` for stable files; if unknown, pick an appropriate overload |
| Assuming `setBinaryStream` never buffers the entire file | High RAM usage even without `byte[]` in app code | Measure memory and test with the real DB/driver |
| Reusing the same stream across batch items | Stream may be exhausted or retained by the driver | Create separate streams and keep them open until after `executeBatch` |
| Forgetting rollback on mid-write failure | Metadata/LOB data may become inconsistent | Use transactions, inspect exceptions, and roll back |
| Not capping upload source size | Exhausts DB space, disk, or file descriptors | Enforce quotas, timeouts, and upload size limits |
| Writing large files to an unsuitable column type | Type conversion errors, truncation, or unsupported operations | Verify BLOB/CLOB column types and driver capabilities |

## 11. Verifying Portability and Performance

JDBC provides standard APIs but does not guarantee identical optimizations or limits across all drivers. Before deploying, verify:

1. **Column and data types:** Does the DB support the desired BLOB/CLOB size? Does `BLOB`/`CLOB` require dialect-specific syntax?
2. **Overloads:** Does the driver support `setBinaryStream`/`setClob` both with `length` and without `length`? Does it throw `SQLFeatureNotSupportedException` for specific columns?
3. **Round-trip:** Write a binary file and read it back with `ResultSet.getBinaryStream(...)` or `getBlob(...)`, computing hashes to compare bytes; write Unicode text and compare characters after reading back.
4. **Abnormal sources:** Stream terminating early, dropped connection, read error, file resizing during write; how does the application handle exceptions and roll back?
5. **Sizes:** Test small files, files of several hundred MB, and sizes near environment limits; measure heap, native memory, network, and execution time.
6. **Concurrency:** Do multiple concurrent uploads exhaust the connection pool, increase GC, hold transactions too long, or overload the DB?
7. **Batching:** If using `addBatch()` with streams, test multiple items, mid-batch failures, update counts, and memory usage before relying on it.
8. **Security:** Enforce size limits, access permissions, content format checks, malware handling per project requirements, and avoid logging file contents.

### Reading back stored files to verify bytes

An example illustrating how to download a BLOB from `ResultSet` to a file without calling `getBytes()` for the entire content:

```java
import java.io.InputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public void download(
        DataSource dataSource, long id, Path output)
        throws IOException, SQLException {
    String sql = "SELECT content FROM attachment WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, id);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new IllegalArgumentException("Attachment not found");
            }

            try (InputStream content = rs.getBinaryStream("content")) {
                if (content == null) {
                    throw new IllegalStateException("content column is NULL");
                }
                Files.copy(content, output);
            }
            // Do not call rs.next() or close ResultSet before finishing reading the stream.
        }
    }
}
```

In this example, `Files.copy(...)` fails by default if `output` already exists; choose a controlled output path. For verification, compute a checksum (such as SHA-256) of the source file and the downloaded file and compare them. Reading back must respect proper authorization and transactions; do not compare only `Files.size`, because two files of the same size can still have different contents.

## 12. Hands-On Exercise: Storing Large Binary and Text Files

Build a document storage feature through JDBC with two input types:

1. A binary file `report.pdf` containing arbitrary bytes.
2. A UTF-8 file `article.txt` containing Vietnamese text and non-ASCII characters.

Follow these steps:

- Create the two tables `attachment` and `article_document` adapted to the DB you are using; check LOB type limits.
- Write `report.pdf` using `setBinaryStream(..., Files.size(file))`, then try `setBlob(..., InputStream)` on the same driver. Compare results and performance.
- Write `article.txt` using `Reader` and `setClob(...)`; try `setCharacterStream(...)` if supported by the column/driver.
- Read both back using `getBinaryStream`/`getCharacterStream` and compare bytes or characters. Note the difference between UTF-8 byte count and character count.
- Intentionally close a stream before `executeUpdate()` once in a test environment to observe the error and how JDBC reports it; do not extrapolate that exact error behavior to every driver.
- Create a source larger than the application's small buffer and measure heap under multiple concurrent requests. Verify whether the driver buffers the entire payload.
- Test a transaction containing both metadata updates and LOB content; simulate an error before commit and verify rollback.

**Self-check:** Why does `setBinaryStream` take `InputStream` while `setClob` takes `Reader`? Why cannot `Files.size` be passed directly as the character count of UTF-8 text? What happens if a stream is closed before `executeBatch()`? Does avoiding `readAllBytes` guarantee constant memory usage? When an upload fails midway, who is responsible for rolling back and closing the stream?

**Remember:** In JDBC, use `InputStream` with `setBinaryStream`/`setBlob` for large binary data, and `Reader` with `setCharacterStream`/`setClob` for large text. Keep streams open until statement execution finishes, select length overloads matching the exact byte/character unit, manage connections and transactions explicitly, and **measure and verify on the real driver/DB**, because streaming APIs do not automatically guarantee identical memory costs or support across all systems.
