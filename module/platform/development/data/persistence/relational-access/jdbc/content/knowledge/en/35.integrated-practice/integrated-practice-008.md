# Saving and Reading Large Documents with Streams in JDBC

A document management system may need to store PDF contracts, scanned pages, images, or multi-megabyte text files. If a Java application always calls `Files.readAllBytes(...)` and passes a `byte[]` to `PreparedStatement`, or calls `ResultSet.getBytes(...)` and holds the entire content in the heap before sending it to the user, just a few concurrent requests can strain memory and keep connection pool slots tied up too long.

**JDBC** provides **streaming** APIs for large data: `InputStream`/`OutputStream` for binary data and `Reader`/`Writer` for text. On `PreparedStatement`, we have `setBinaryStream(...)` and `setCharacterStream(...)`; on `ResultSet`, `getBinaryStream(...)` and `getCharacterStream(...)`. These APIs let our code process small chunks, though they **do not guarantee every JDBC driver streams LOBs between JVM and DBMS without buffering the whole value**.

This lesson belongs to the **Integrated Practice** chapter of the **JDBC** module. The goal is to build an end-to-end flow: **source file → JDBC → database BLOB → JDBC → target file**, plus a **CLOB/text** variant, covering `DataSource`, parameterized SQL, transactions, resources, timeouts, integrity checks, and DBMS-specific limits.

> **Practice objective:** Store and read back a large document without application code allocating a `byte[]` holding the entire document; close `InputStream`, `ResultSet`, `PreparedStatement`, and `Connection` properly; roll back on upload failure; and never expose a partially downloaded file as complete.

## 1. Problem statement and completion criteria

Suppose an internal application stores documents by ID. Each document has metadata and content:

| Field | Meaning | Minimum checks |
|---|---|---|
| `document_id` | Document identifier | Positive, unique |
| `file_name` | Original display filename | Non-blank; never used directly as a server storage path |
| `content_type` | Expected MIME type, e.g., `application/pdf` | Length-bounded; never trusted alone as proof of a safe file |
| `content_length` | Content length in **bytes** | Non-negative, within app/DBMS limits |
| `content_data` | Binary payload | Readable back byte-for-byte |

Expected workflow:

1. Validate inputs and file size before borrowing a DB connection.
2. Open the source stream and prepare a `PreparedStatement` with `?` placeholders.
3. Call `setBinaryStream(...)` to supply BLOB data to `INSERT`.
4. End the transaction with `commit()` on success or attempt `rollback()` on error.
5. Return the `Connection` to the pool via `close()`.
6. Query the BLOB by ID and read `ResultSet.getBinaryStream(...)` while the `ResultSet` remains open.
7. Write data to a temporary file in small chunks; verify total byte count, close resources, and then move to the target file.
8. Test that uploaded and downloaded contents **match byte-for-byte**, even for large documents.

These criteria focus on **memory management in application code**. To verify whether a driver truly streams end-to-end, measure heap, network traffic, DBMS behavior, and driver settings directly.

## 2. Distinguishing BLOB, CLOB, binary streams, and character streams

| Data | Common SQL type | JDBC write API | JDBC read API | Unit to understand |
|---|---|---|---|---|
| PDF, images, ZIP, arbitrary bytes | `BLOB` or equivalent binary large value | `setBinaryStream(index, InputStream, length)` | `getBinaryStream(column)` | **Bytes**, not characters |
| Unicode text documents | `CLOB`, `NCLOB`, `TEXT`, or equivalent | `setCharacterStream(index, Reader)` / `setNCharacterStream(...)` | `getCharacterStream(column)` / `getNCharacterStream(...)` | **Characters** yielded by `Reader`, not UTF-8 byte size on disk |
| Materialized BLOB value | `BLOB` | `setBlob(...)` or driver-provided `Blob` | `getBlob(column)` then `Blob.getBinaryStream()` | Has its own **LOB locator**/resource lifecycle |
| Small text | `VARCHAR` / `NVARCHAR` | `setString(...)` | `getString(...)` | Typically suitable when content is genuinely small |

**API selection rule:** If the document is a **byte stream** that must be preserved verbatim (PDF, PNG, DOCX, ZIP, etc.), use **BLOB and binary streams**. If the data is **text** needing text querying or character transcoding, consider **CLOB/NCLOB or TEXT and character streams** per DBMS. Never convert a PDF into a `String` and store it in a `CLOB`; invalid byte sequences may be corrupted during decode/encode.

### Why can `getBytes` be problematic?

```java
byte[] all = rs.getBytes("content_data"); // Entire payload in one byte[].
```

For a BLOB spanning hundreds of megabytes, that allocates a massive array. Under concurrent requests, heap and GC pressure surge. Similarly:

```java
byte[] all = java.nio.file.Files.readAllBytes(source);
ps.setBytes(1, all);
```

Switching to an `InputStream` and chunked processing keeps **our code** from allocating a full-document byte array. Still, a JDBC driver might internally buffer content before sending or receiving; **never infer actual heap usage merely from seeing `setBinaryStream`/`getBinaryStream`**.

## 3. Illustrative schema and DBMS differences

To focus on JDBC first, we use a general SQL schema compatible with **H2** and DBMSs offering `BLOB`:

```sql
CREATE TABLE stored_document (
    document_id BIGINT PRIMARY KEY,
    file_name VARCHAR(255) NOT NULL,
    content_type VARCHAR(127) NOT NULL,
    content_length BIGINT NOT NULL,
    content_data BLOB NOT NULL,
    CONSTRAINT ck_stored_document_size CHECK (content_length >= 0)
);
```

This is **illustrative lab DDL**, not a portable migration script for every engine. Binary large-value storage types vary:

| DBMS | Common binary large type | Notes |
|---|---|---|
| PostgreSQL | `BYTEA`, or dedicated Large Object API | `BYTEA` differs from Large Object OID/locators; very large sizes have specific limits |
| MySQL | `BLOB`, `MEDIUMBLOB`, `LONGBLOB` | Plain `BLOB` has a much smaller size cap than `LONGBLOB`; choose per requirements and server config |
| SQL Server | `VARBINARY(MAX)` | Avoid deprecated `IMAGE` in new designs |
| Oracle | `BLOB` | Locators, driver settings, and transactions have specific behaviors |
| H2 in tests | `BLOB` | Convenient for fast API tests; does not replace the target DBMS |

In real projects with migrations, write dialect-specific DDL, ensure `content_length` matches the actual written length, and verify DBMS/driver size limits. Do not write a 20 MB document into a plain MySQL `BLOB` expecting it to auto-expand to `LONGBLOB`.

### Should SHA-256 be stored in the table?

For systems needing integrity checks or tamper detection, you can add a `sha256` column as 32 binary bytes or 64 hex characters. However, the **hash must be computed from the exact bytes written** and stored atomically in the same transaction. The main example below compares hashes during **download testing** to keep the code focused; the extension exercises show how to add checksums to the data model.

**Never treat SHA-256 as encryption, a digital signature, or malware scanning.** Hashing verifies byte integrity, not origin authenticity or file safety.

## 4. Upload and download flow diagram

```mermaid
sequenceDiagram
    participant U as Java App
    participant FS as Filesystem
    participant DS as Pooled DataSource
    participant DB as DBMS
    U->>FS: Files.size(source), validate limit
    U->>FS: newInputStream(source)
    U->>DS: getConnection()
    DS-->>U: Logical Connection
    U->>DB: INSERT ... content_data = ? (setBinaryStream)
    FS-->>U: Byte chunks via InputStream
    U->>DB: Driver consumes stream during executeUpdate()
    DB-->>U: Update count or SQLException
    U->>DB: commit() or rollback()
    U->>DS: close() Connection
    Note over U,FS: Subsequent download
    U->>DS: getConnection()
    U->>DB: SELECT content_length, content_data
    DB-->>U: ResultSet
    U->>FS: Read InputStream from ResultSet, write temp file in chunks
    U->>DS: Close stream, ResultSet, Statement, Connection
    U->>FS: Verify byte count, then move temp file
```

**Critical lifecycle rule:** a stream obtained from a `ResultSet` can depend on an **open cursor, connection, or transaction**. You cannot grab the stream, return the `Connection` to the pool, and read the stream later on another thread. Likewise, when passing a file into `PreparedStatement`, the source stream must remain open until statement execution finishes.

## 5. Complete DAO pattern for binary documents

The example below uses standard Java/JDBC APIs with **no framework dependencies**. It assumes a configured `DataSource` connected to a database with a dialect-matching `stored_document` table. Java 11+ is used for convenience; no pooling-library-specific APIs are used.

### 5.1. Saving a BLOB via InputStream inside a transaction

```java
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class LargeDocumentRepository {

    // Illustrative limit: 512 MiB. Verify against actual limits
    // of DBMS, driver, proxies, requests, and app policy.
    private static final long MAX_UPLOAD_BYTES = 512L * 1024 * 1024;

    private static final String INSERT_SQL =
            "INSERT INTO stored_document "
            + "(document_id, file_name, content_type, "
            + "content_length, content_data) "
            + "VALUES (?, ?, ?, ?, ?)";

    private static final String READ_SQL =
            "SELECT content_length, content_data "
            + "FROM stored_document WHERE document_id = ?";

    private final DataSource dataSource;

    public LargeDocumentRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public void upload(
            long documentId,
            Path source,
            String contentType
    ) throws SQLException, IOException {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(contentType, "contentType");

        if (documentId <= 0) {
            throw new IllegalArgumentException("documentId must be positive");
        }
        if (contentType.isBlank() || contentType.length() > 127) {
            throw new IllegalArgumentException("Invalid contentType");
        }
        if (!Files.isRegularFile(source)) {
            throw new FileNotFoundException("Not a regular source file");
        }

        long length = Files.size(source);
        if (length > MAX_UPLOAD_BYTES) {
            throw new IllegalArgumentException("File exceeds application limit");
        }

        Path baseName = source.getFileName();
        if (baseName == null || baseName.toString().isBlank()
                || baseName.toString().length() > 255) {
            throw new IllegalArgumentException("Invalid file name");
        }

        // Open file after validation, before borrowing Connection.
        try (InputStream fileInput = Files.newInputStream(source);
             Connection connection = dataSource.getConnection()) {

            connection.setAutoCommit(false);
            try {
                try (PreparedStatement ps =
                             connection.prepareStatement(INSERT_SQL)) {

                    ps.setLong(1, documentId);
                    ps.setString(2, baseName.toString());
                    ps.setString(3, contentType);
                    ps.setLong(4, length);

                    // length unit is BYTES, not characters.
                    ps.setBinaryStream(5, fileInput, length);

                    if (ps.executeUpdate() != 1) {
                        throw new SQLException("INSERT did not create exactly one row");
                    }
                }

                // Commit after Statement has finished consuming InputStream.
                connection.commit();

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }

    public void download(long documentId, Path target)
            throws SQLException, IOException {
        Objects.requireNonNull(target, "target");

        if (documentId <= 0) {
            throw new IllegalArgumentException("documentId must be positive");
        }

        Path destination = target.toAbsolutePath();
        Path parent = destination.getParent();

        if (parent == null || !Files.isDirectory(parent)) {
            throw new IOException("Target directory does not exist");
        }
        if (Files.exists(destination)) {
            throw new FileAlreadyExistsException(destination.toString());
        }

        // Temp file in same directory to avoid publishing partial downloads.
        Path temporary = Files.createTempFile(
                parent, "jdbc-document-", ".part");

        try {
            long copied;

            try (Connection connection = dataSource.getConnection();
                 PreparedStatement ps =
                         connection.prepareStatement(READ_SQL)) {

                ps.setLong(1, documentId);

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new FileNotFoundException(
                                "Document not found: " + documentId);
                    }

                    long expectedLength = rs.getLong("content_length");
                    if (expectedLength < 0) {
                        throw new SQLException("Invalid content_length");
                    }

                    InputStream content =
                            rs.getBinaryStream("content_data");
                    if (content == null) {
                        throw new SQLException("content_data must not be NULL");
                    }

                    try (InputStream input = content;
                         OutputStream output = Files.newOutputStream(
                                 temporary,
                                 StandardOpenOption.WRITE,
                                 StandardOpenOption.TRUNCATE_EXISTING)) {

                        byte[] buffer = new byte[64 * 1024];
                        copied = 0;
                        int n;

                        while ((n = input.read(buffer)) != -1) {
                            output.write(buffer, 0, n);
                            copied += n;
                        }
                    }

                    if (copied != expectedLength) {
                        throw new SQLException(
                                "Bytes read differ from content_length: "
                                + copied + " != " + expectedLength);
                    }
                }
            }

            // Do not pass REPLACE_EXISTING: never overwrite existing files.
            // Files.move is not guaranteed atomic on every filesystem.
            Files.move(temporary, destination);

        } finally {
            // If SELECT/stream/move failed, remove partial file.
            Files.deleteIfExists(temporary);
        }
    }
}
```

**Why this pattern works well:**

- `Files.size(source)` measures bytes to pass an accurate `long length` to `setBinaryStream`.
- `PreparedStatement` uses `?` for all values; metadata is never concatenated into SQL.
- Source file and connection lifetimes are well-scoped; `InputStream` never closes before `executeUpdate()`.
- Writes run in a transaction; if `executeUpdate()` or any inner JDBC call throws `SQLException`, the code attempts `rollback()` before returning the connection.
- Downloads read **64 KiB per iteration**, avoiding an allocation equal to the whole BLOB.
- Downloaded bytes go into a temp file. Only after copying finishes, byte counts match, and resources close does the code move the file to the destination path.
- Missing IDs throw `FileNotFoundException` (an `IOException`). That is this example's policy; applications may define a custom domain exception.
- `Files.move(...)` without `REPLACE_EXISTING` normally fails if the destination already exists. **It provides no absolute atomicity guarantee** on its own. If atomic file publication is required on a specific filesystem, support `ATOMIC_MOVE`/fallbacks and handle concurrent targets explicitly.

### 5.2. Calling from the application layer

```java
LargeDocumentRepository repository =
        new LargeDocumentRepository(dataSource);

Path source = Path.of("test-data", "contract.pdf");
repository.upload(101L, source, "application/pdf");

Path output = Path.of("test-output", "contract-copy.pdf");
repository.download(101L, output);
```

This illustrative call assumes `test-data` and `test-output` already exist, `dataSource` is configured, and the table matches the schema. Calling `upload` twice with `documentId=101` fails on the primary key; “overwriting existing content” must be designed as a **separate update operation**, never assumed from `INSERT`.

### 5.3. Limitations to address before production use

This pattern is a practice foundation, **not a complete public upload system**:

1. **The source file can change while being read.** `Files.size` and `Files.newInputStream` do not lock the file or share a snapshot. The driver may reject a length mismatch, or content could change mid-upload. For untrusted inputs, use a locked-down staging file with frozen content and checksum verification.
2. **`contentType` is not verified against file bytes.** `application/pdf` is just metadata. Validate file signatures/MIME types and scan for malware per policy when files come from users.
3. **No HTTP path-sanitization layer is shown.** The service layer must pick allowed paths; never append client-supplied filenames directly onto target directories.
4. **No deadline cancellation or mid-file resumability.** Interrupted transfers require separate retry/idempotency designs.
5. **The JDBC driver might still buffer the whole BLOB.** Measure heap, execution time, and DBMS resources.
6. **Application limits do not replace DB limits.** A column or driver might not accept BLOBs up to 512 MiB.
7. **`commit()` can fail with an unknown outcome.** Never infinitely retry `INSERT` on commit-time network errors.

## 6. Why must the stream live alongside ResultSet and Connection?

Anti-pattern:

```java
InputStream content;

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "SELECT content_data FROM stored_document WHERE document_id = ?")) {

    ps.setLong(1, 101L);

    try (ResultSet rs = ps.executeQuery()) {
        rs.next();
        content = rs.getBinaryStream(1);
    }
}

// Wrong: ResultSet/Statement/Connection are already closed.
// Reading content here may fail or touch expired resources.
content.transferTo(output);
```

For drivers backed by server-side cursors or LOB locators, the stream stays valid only while its result set and transaction/connection remain open. Even if one driver happened to pre-buffer the payload into RAM so this accidentally ran, your application **must not depend on that behavior**.

**Correct pattern:** read the stream and write to the destination **inside** the open `ResultSet` scope, then close in reverse order:

```text
Open Connection
  Open PreparedStatement
    executeQuery()
      Open ResultSet
        getBinaryStream()
          Read InputStream and write OutputStream until EOF
          Close InputStream, OutputStream
      Close ResultSet
  Close PreparedStatement
Close Connection (returns to pool if pooled DataSource)
```

Note that `InputStream.read(buffer)` may return any byte count up to the buffer length, including fewer bytes than 64 KiB. Never assume every `read(buffer)` fills the entire buffer; use the returned `n` to write `buffer[0..n)`.

### Using a BLOB locator

An alternative:

```java
java.sql.Blob blob = rs.getBlob("content_data");

if (blob != null) {
    try {
        try (InputStream input = blob.getBinaryStream()) {
            // Read in chunks while ResultSet/Connection are valid.
        }
    } finally {
        blob.free(); // Release locator/resources when driver supports it.
    }
}
```

`Blob` can be a locator referencing DB-side storage rather than an in-memory byte array. `Blob.free()` explicitly frees locator resources; **never call `free()` before finishing stream reads**. Whether a locator survives commit, rollback, or close depends on the driver and DBMS; do not detach it blindly from the JDBC lifecycle.

## 7. Transactions, auto-commit, and rollback for large documents

An `INSERT BLOB` can take noticeably longer than normal DML, especially for hundreds of megabytes. If metadata and content must persist atomically, define a clear transaction contract.

In `upload` from Section 5:

```java
connection.setAutoCommit(false);

try {
    // PreparedStatement.setBinaryStream(...), executeUpdate().
    connection.commit();
} catch (SQLException | RuntimeException ex) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        ex.addSuppressed(rollbackError);
    }
    throw ex;
}
```

On ordinary transaction failures, `rollback()` discards uncommitted changes. On **network/connection failures**, rollback may fail too, and the DBMS may have performed unconfirmed work. In particular, **if `commit()` was sent but the reply dropped**, the app cannot tell whether the document was saved.

Sound business strategies include:

- Use a unique `document_id` or idempotency key; never generate a new ID when retrying the same request.
- After an ambiguous commit failure, **reconcile the record and checksum** before re-sending.
- When overwriting existing content, enforce version/checksum optimistic locking to prevent silent concurrent overwrites.
- Avoid holding an open transaction while receiving a slow network upload from a user if you can **stage the file** first and start the DB transaction afterward.

### Why not borrow the Connection as soon as an HTTP upload begins?

Suppose a client uploads 300 MB over a slow link. If the service borrows a `Connection` and waits for the entire HTTP body, a pool slot sits occupied for the whole upload before SQL even runs. A better flow:

```text
Client --HTTP upload--> controlled staging area
                          │
                          ├─ validate size, MIME, checksum, authz
                          │
                          ▼
                   Borrow JDBC Connection
                          │
                          ▼
                   setBinaryStream from staging
                          │
                          ▼
                   commit/rollback and return Connection
                          │
                          ▼
                   Clean up staging per policy
```

Even with staging, **the time the DB driver spends streaming the BLOB** still counts toward connection hold time. You cannot eliminate that cost by closing the connection before `executeUpdate()` completes.

### Should auto-commit be turned off when only SELECTing a BLOB?

There is no universal portable rule. Reading a BLOB via `SELECT` often works under default auto-commit, yet some **driver cursor or large-object mechanisms** require an active transaction. For example, PostgreSQL's Large Object API differs from `BYTEA` and has specific transaction requirements. Check your driver's documentation and test on the real DBMS rather than toggling auto-commit based solely on payload size.

## 8. Large text: CLOB, Reader, and Writer

For documents that are genuinely text—such as contract clauses, meeting transcripts, or long UTF-8 logs—you can use character streams.

### 8.1. Illustrative schema

```sql
CREATE TABLE stored_text (
    text_id BIGINT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    body CLOB NOT NULL
);
```

Like `BLOB`, `CLOB` lacks identical syntax and semantics across DBMSs:

- PostgreSQL commonly uses `TEXT`.
- MySQL uses `TEXT`/`LONGTEXT` with a charset such as `utf8mb4`.
- SQL Server commonly uses `NVARCHAR(MAX)` for long Unicode text.
- Oracle uses `CLOB` or `NCLOB` depending on database character set and requirements.

**Never assume `CLOB` and `NVARCHAR(MAX)` share identical limits or streaming behavior** simply because both hold text. Verify driver behavior, encoding, Unicode handling, collation, and exact SQL types.

### 8.2. Saving UTF-8 file contents with `setCharacterStream`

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

public static void saveText(
        DataSource dataSource,
        long id,
        String title,
        Path textFile
) throws IOException, SQLException {

    String sql = "INSERT INTO stored_text "
            + "(text_id, title, body) VALUES (?, ?, ?)";

    try (Reader reader = Files.newBufferedReader(
                 textFile, StandardCharsets.UTF_8);
         Connection connection = dataSource.getConnection()) {

        connection.setAutoCommit(false);

        try {
            try (PreparedStatement ps =
                         connection.prepareStatement(sql)) {

                ps.setLong(1, id);
                ps.setString(2, title);

                // Do NOT pass Files.size(textFile) as character count.
                // This overload does not require knowing length upfront.
                ps.setCharacterStream(3, reader);

                if (ps.executeUpdate() != 1) {
                    throw new SQLException("Failed to save stored_text");
                }
            }

            connection.commit();

        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
            throw failure;
        }
    }
}
```

This snippet uses the JDBC 4.x `setCharacterStream(int, Reader)` overload. **Drivers may vary in how well they support lengthless overloads** or how they buffer internally. When using the `long length` overload, the length is the **number of characters produced by `Reader`**, not the UTF-8 byte count on disk.

Example:

```java
String text = "Tiếng Việt và emoji 📄";
long bytes = text.getBytes(StandardCharsets.UTF_8).length;
int utf16Units = text.length();

// bytes and utf16Units are not necessarily equal.
```

If you must pass a character length to the driver, compute it per the `Reader` and driver contract (e.g., via a counting pass or fixed staging). Never pass `Files.size(textFile)` into `setCharacterStream(..., long)`; with Vietnamese diacritics or emoji, byte length differs from character stream length.

### 8.3. Reading a CLOB out to UTF-8 with `getCharacterStream`

```java
import java.io.Reader;
import java.io.Writer;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void exportText(
        DataSource dataSource,
        long id,
        Path target
) throws SQLException, IOException {
    String sql = "SELECT body FROM stored_text WHERE text_id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {

        ps.setLong(1, id);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new java.io.FileNotFoundException(
                        "stored_text not found: " + id);
            }

            Reader body = rs.getCharacterStream("body");
            if (body == null) {
                throw new SQLException("body must not be NULL");
            }

            try (Reader reader = body;
                 Writer writer = Files.newBufferedWriter(
                         target,
                         StandardCharsets.UTF_8,
                         StandardOpenOption.CREATE_NEW,
                         StandardOpenOption.WRITE)) {

                char[] buffer = new char[8192];
                int n;

                while ((n = reader.read(buffer)) != -1) {
                    writer.write(buffer, 0, n);
                }
            }
        }
    }
}
```

This method demonstrates **character streaming** and protects against overwriting with `CREATE_NEW`, yet if an error occurs mid-transfer, the target file may be left half-written. In production, apply the **temp file + delete on error + publish after verification** pattern used in binary `download` in Section 5.

### 8.4. Unicode and NCLOB

Some DBMSs distinguish `CLOB` from `NCLOB`/national character types. JDBC provides `setNCharacterStream(...)`, `getNCharacterStream(...)`, and `NClob`. This **does not** mean Vietnamese text must always use `NCLOB`: many DBMSs support full Unicode directly in `TEXT`/`CLOB` with an appropriate charset. Check actual encoding, driver support, and column types before deciding.

**Practical rule:** PDFs, images, and raw byte files → binary streams. Text with a defined encoding needing character-level handling → character streams. If you only want to preserve an “exact original `.txt` file” including BOM and exact byte sequence, **BLOB remains the safer choice** for byte-for-byte round-trips.

## 9. Buffered streams, buffer sizes, and performance

In `download`, the read loop uses:

```java
byte[] buffer = new byte[64 * 1024];

int n;
while ((n = input.read(buffer)) != -1) {
    output.write(buffer, 0, n);
}
```

A **64 KiB** buffer is just a practical starting point, not universally optimal for every DBMS. When choosing a buffer size:

| Buffer size | Potential upside | Trade-off |
|---|---|---|
| Very small, e.g., 1 KiB | Tiny per-buffer allocation | Many more `read/write` calls, higher Java/I/O overhead |
| Medium, e.g., 32–128 KiB | Usually a sensible starting point for benchmarks | Measure driver throughput and concurrent tasks |
| Very large, several MiB | Can reduce loop iterations in some environments | Memory scales per concurrent upload/download without guaranteed speedup |

**Do not confuse Java buffers with network packets or JDBC `fetchSize`.** Drivers fragment or batch payloads according to DBMS protocol. `Statement.setFetchSize(...)` hints at **row** batching for `ResultSet`, not byte chunk size for a BLOB. If querying one row containing a 500 MB BLOB, `setFetchSize(1)` does not guarantee only 1 KB or 64 KB enters memory.

### Why not read everything and process at the end?

Counterproductive snippet:

```java
java.io.ByteArrayOutputStream all =
        new java.io.ByteArrayOutputStream();

input.transferTo(all);
byte[] bytes = all.toByteArray();
```

This still **buffers the entire payload in memory**, even though `InputStream` looks like streaming. For large files, write to a bounded `OutputStream` or consume chunk by chunk—never accumulate into an unbounded `ByteArrayOutputStream` or `StringBuilder`.

### Bottlenecks aren't only inside the JVM

BLOB performance also depends on:

- Column type size caps and DBMS configuration.
- Disk throughput on database storage and target filesystem.
- Network bandwidth/RTT between app and DBMS.
- Transaction log, redo/undo, and replication overhead from LOB writes.
- Concurrent large transfers and connection pool size.
- Whether the driver truly streams or buffers internally.
- `commit()`/`rollback()` overhead after large writes.
- Antivirus, encryption, checksums, caches, or proxies in the app tier.

Never raise connection pool size arbitrarily when BLOB transfers saturate disk or network; instead, enforce a dedicated **concurrency limit** for large uploads/downloads.

## 10. Query timeouts, cancellation, and controlling long transactions

You can configure a query timeout:

```java
try (PreparedStatement ps = connection.prepareStatement(INSERT_SQL)) {
    ps.setQueryTimeout(30); // Seconds.
    // setBinaryStream(...), executeUpdate()...
}
```

However, **`setQueryTimeout(30)` does not guarantee that reading the InputStream, transferring data, `ResultSet.next()`, writing the output file, and `commit()` all finish within 30 seconds**. Scope and cancellation behavior depend on the driver and DBMS.

When a large transfer needs a deadline:

1. Enforce a **file size limit** before starting.
2. Set appropriate timeouts across HTTP upload/request, pool acquisition, network sockets, and queries.
3. Support cancellation only if `Statement.cancel()` can be safely coordinated and is supported by the driver.
4. When a statement is cancelled or fails in a write transaction, **never commit on the success path**; attempt rollback.
5. Never assume `Thread.interrupt()` guarantees the DB-side SQL stopped.
6. Handle indeterminate commit outcomes and avoid blindly retrying side-effecting writes.

**Copying a large document can hold a connection for a long time even when the SQL is trivial.** Measure **connection hold time** separately from temp-file creation, SQL execution, LOB reads, and target writes.

## 11. Streaming checksum calculation for data verification

To verify round-trips, compute **SHA-256** without loading the whole file into the heap:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public static byte[] sha256(Path file)
        throws IOException, NoSuchAlgorithmException {

    MessageDigest digest = MessageDigest.getInstance("SHA-256");

    try (InputStream input = new DigestInputStream(
            Files.newInputStream(file), digest)) {

        byte[] buffer = new byte[64 * 1024];
        while (input.read(buffer) != -1) {
            // DigestInputStream updates digest as bytes are read.
        }
    }
    return digest.digest();
}
```

Comparison:

```java
import java.util.Arrays;

if (!Arrays.equals(sha256(source), sha256(downloaded))) {
    throw new IllegalStateException("Content SHA-256 mismatch");
}
```

For tests with deterministic inputs and outputs, this performs real integrity verification **without allocating a full-file array**. Keep in mind:

- `Files.size(source) == Files.size(target)` proves only **equal length**, not identical contents.
- Matching SHA-256 digests give strong evidence that two files contain identical bytes in normal testing, yet **it is still not a digital signature**.
- If storing checksums in the database, hash the **frozen staging file** matching the bytes actually written, avoiding TOCTOU races if the source file changes.
- If tamper-proofing or origin authentication is required, implement signatures/MACs, access controls, and secure storage separately.

## 12. Integration testing on H2 with reasonably large files

A JDBC practice lab should verify against real data, not just mocked `InputStream`s. With Java, JUnit 5, and H2, an in-memory database lets you exercise the code quickly. H2 enables fast feedback, yet **never replaces testing against the target production DBMS and driver**.

The JUnit 5 example below generates an ~8 MiB file **in chunks** and verifies byte length and SHA-256 round-trip. Declare JUnit Jupiter and H2 in test scope in your build config.

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.Statement;
import java.util.Random;
import java.util.UUID;

import org.h2.jdbcx.JdbcDataSource;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class LargeDocumentRepositoryTest {

    @Test
    void uploadThenDownloadPreservesBytes(@TempDir Path directory)
            throws Exception {

        String name = "jdbc_blob_"
                + UUID.randomUUID().toString().replace("-", "");

        JdbcDataSource dataSource = new JdbcDataSource();
        dataSource.setURL("jdbc:h2:mem:" + name);
        dataSource.setUser("sa");
        dataSource.setPassword("");

        // Keep named H2 in-memory database alive for test duration.
        try (Connection anchor = dataSource.getConnection();
             Statement schema = anchor.createStatement()) {

            schema.executeUpdate(
                    "CREATE TABLE stored_document ("
                    + "document_id BIGINT PRIMARY KEY, "
                    + "file_name VARCHAR(255) NOT NULL, "
                    + "content_type VARCHAR(127) NOT NULL, "
                    + "content_length BIGINT NOT NULL, "
                    + "content_data BLOB NOT NULL, "
                    + "CONSTRAINT ck_size CHECK (content_length >= 0))");

            Path source = directory.resolve("source.bin");
            Path copied = directory.resolve("copied.bin");

            // Generate 8 MiB using small buffers; never allocate 8 MiB at once.
            Random random = new Random(2026L);
            byte[] block = new byte[64 * 1024];

            try (OutputStream output = Files.newOutputStream(source)) {
                for (int i = 0; i < 128; i++) {
                    random.nextBytes(block);
                    output.write(block);
                }
            }

            LargeDocumentRepository repository =
                    new LargeDocumentRepository(dataSource);

            repository.upload(
                    101L, source, "application/octet-stream");
            repository.download(101L, copied);

            assertEquals(Files.size(source), Files.size(copied));
            assertArrayEquals(sha256(source), sha256(copied));
        }
    }
}
```

This test calls `sha256(Path)` from Section 11; when splitting into Java files, place the helper in an appropriate utility class and reference it properly. Random bytes use a **fixed seed** for reproducibility. A named H2 in-memory database remains alive while `anchor` is open; once `anchor` and DAO connections close, the database can be garbage-collected.

**What this test verifies:** the repository stores/retrieves a full BLOB via H2; bytes match verbatim; reading code does not allocate a single full-payload `byte[]`.

**What this test does not verify:** whether PostgreSQL/MySQL/SQL Server/Oracle drivers truly stream; real JVM peak heap; multi-GB transfers; network timeouts on DB disconnects; or LOB storage, replication, and transaction log costs.

### Additional negative test cases

| Test | How to construct | Expected outcome |
|---|---|---|
| Missing document ID | Call `download` with non-existent ID | Reports “not found”; no complete target file published |
| Missing source file | Call `upload` with invalid `Path` | `IOException` before DB write begins |
| Exceeds limit | Source file larger than `MAX_UPLOAD_BYTES` | Fails fast; no `INSERT` executed |
| Duplicate ID | Call `upload` twice with same ID | Second fails primary key; first record unmodified |
| Target already exists | Call `download` to existing path | `FileAlreadyExistsException` or equivalent; no overwrite |
| Mid-stream read error | Controlled failing stream or truncated staging file in test | Never commits success; logs exception, rolls back if needed |
| Empty document | File with `Files.size=0` | If DB/driver permits 0-byte BLOB, uploads/downloads 0-byte file |
| Wrong length metadata | In test DB only, alter `content_length` to differ from payload | `download` detects mismatch and removes temp file |
| Concurrent downloads | Independent IDs and target paths | No shared `Connection`/`ResultSet` across threads; pool stays healthy |
| Unicode CLOB | Write/read text with Vietnamese and emoji | Characters match; UTF-8 output bytes accurate |

### Measure memory and timing, not just assertions

In performance tests, try sizes like **1 MiB, 16 MiB, and 128 MiB** within environment limits and measure:

- Peak heap and GC pauses during upload/download.
- `getConnection()`, `executeUpdate()`, `executeQuery()`, and `InputStream` read times.
- Actual bytes read and written.
- Connection hold time and waiting threads in the pool.
- Concurrency impact (1, 4, 8 tasks), not just single-threaded runs.
- `commit()/rollback()` durations and transaction log growth if reported by the DBMS.
- Network round trips or driver buffering using appropriate profiling tools.

**Never run large-file load tests or deliberate disconnect tests on a production database.** Use test DBs/containers and clean up afterward.

## 13. Security when storing and serving documents

Storing large documents with JDBC is I/O work, yet user-supplied files introduce serious security risks.

### Filenames and paths

Metadata filenames are **display names**, never trusted paths for server disk reads/writes. If a client supplies `../../secret.txt`, never append it to a storage directory or allow files to escape allowed directories.

An HTTP layer should:

1. Pick a **managed staging directory** and server-generated random filenames.
2. Never trust client-supplied paths or extensions.
3. Canonicalize and verify target paths stay within allowed boundaries, accounting for symlinks and races against untrusted actors.
4. Enforce access controls, size quotas, file types, and staging retention limits.
5. Serve content only to users authenticated and authorized for that specific document ID.

`LargeDocumentRepository` should only accept `Path`s **validated by the caller**, never acting directly as an endpoint accepting arbitrary user paths.

### MIME types, malicious content, and file delivery

- Request `content_type` can be spoofed. Check file signatures/magic bytes, format rules, security policies, and scan for malware as required.
- When serving HTTP downloads, set `Content-Type` and `Content-Disposition` carefully. Never interpolate raw DB filenames into headers without proper sanitization/escaping.
- Do not allow browsers to render untrusted HTML/SVG documents on the same origin as your app unless permitted by security policy.
- Cap upload sizes, concurrent uploads, and transfer rates when exposed to many clients.
- Encrypt in transit and at rest per requirements; enforce DB least privilege and minimize sensitive log output.

**Never log raw BLOB/CLOB contents** or dump large byte/string payloads for diagnostics. Log document ID, size, duration, SQLState, driver error codes, and trace IDs if needed.

## 14. When to store BLOBs in a database vs. object storage?

JDBC supporting LOBs does not mean **every large file belongs inside the database**.

| Criterion | BLOB in DB | Object storage / file service + metadata DB |
|---|---|---|
| Atomicity with metadata | Local transactions cover both metadata and BLOB in one DB | DB and object store lack a shared JDBC transaction; requires coordination |
| Backup and recovery | Files sit inside DB backups/replication, inflating backup size | Independent lifecycle, versioning, and backup policies for objects |
| I/O and log cost | Increases WAL/redo, replica lag, and DB storage | Built for large objects; cost/latency depend on service |
| Metadata SQL queries | Convenient in one DB | Metadata stays in DB; payload fetched via managed object key/URI |
| Huge files / heavy downloads | Strains DB connections and bandwidth | Better suited for high-volume downloads, CDNs, range requests |
| Access control and security | Relies on DB privileges and app tier | Must manage bucket/object permissions and access URLs |
| Failure consistency | Single-DB transactions are simpler to reason about | Needs “pending/committed” states, orphan cleanup, and idempotency |

**There is no one-size-fits-all answer:** moderate files needing tight transactional consistency with relational rows can fit BLOBs well. Systems with huge files, frequent downloads, or CDN needs often fit object storage better. Base the choice on measured DB/backup costs, SLAs, security, and real infrastructure.

### Even with object storage, JDBC still plays a role

A design might store only metadata in the DB:

```sql
CREATE TABLE document_metadata (
    document_id BIGINT PRIMARY KEY,
    object_key VARCHAR(255) NOT NULL UNIQUE,
    content_type VARCHAR(127) NOT NULL,
    content_length BIGINT NOT NULL,
    sha256_hex CHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

File bytes live in object storage while the DB holds the object key, checksum, and status. When uploads fail between the two systems, the app needs **outbox/saga/cleanup** logic rather than assuming `Connection.rollback()` deletes already-uploaded objects. That is a different architecture from the BLOB practice in this lesson.

## 15. Common mistakes when working with LOBs

| Mistake | Consequence | Fix |
|---|---|---|
| `Files.readAllBytes` before JDBC | Loads entire file onto heap | Use `InputStream` + `setBinaryStream` |
| `rs.getBytes("content_data")` for huge files | Huge byte arrays, GC/OOM pressure | Use `getBinaryStream` when driver supports it |
| Closing `InputStream` before `executeUpdate()` | Driver has no data left to read | Keep input open until execution finishes |
| Returning `ResultSet`'s `InputStream` past closed connection | Stream breaks or depends on expired resources | Consume stream while ResultSet/Connection are open |
| Using `setCharacterStream` for a PDF | Corrupts bytes via character decode/encode | Use binary streams and BLOBs for PDFs |
| Passing `Files.size` as character stream length | UTF-8 byte count != char count; truncates or errors | Use lengthless overload or exact Reader length |
| Calling `setBinaryStream` assuming zero driver buffering | Heap may still spike in driver | Benchmark and verify real driver/DBMS |
| Forgetting `Blob.free()` with locators | LOB resources linger longer than needed | Stream within locator scope and free afterward |
| Using identical `BLOB` DDL on every DBMS | Non-portable DDL; differing size limits | Write dialect migrations, test on target DBMS |
| Using MySQL `BLOB` for tens of MB | Exceeds column max length | Choose `MEDIUMBLOB/LONGBLOB` and test |
| Not rolling back failed uploads | Leaves half-finished transactions or inconsistent state | Explicit `commit/rollback`, handle rollback errors |
| Assuming lost `commit()` reply means DB didn't save | Retries duplicate or overwrite data | Idempotency + checksum/reconciliation |
| Downloading straight to target file and failing mid-way | Leaves corrupt partial file looking complete | Write temp file, verify, then publish |
| Comparing only `content_length` to verify files | Two files of equal size can differ in bytes | Stream checksums and verify |
| Borrowing Connection at start of slow HTTP upload | Holds pool slot before SQL is needed | Stage file first, borrow connection for DB phase |
| Relying on `setQueryTimeout` to cap whole upload/download | Timeout may not cover all I/O and commit phases | Layered deadlines, measure actual durations |
| Using client `fileName` as filesystem path | Path traversal, overwrites, data leaks | Server generates paths/names, checks permissions |
| Running LOB benchmarks on production DB | Bloats logs/storage/bandwidth and hurts users | Use test DBs and bounded loads |

## 16. Advanced practice exercises

### Exercise 1 — Upload and download a PDF

1. Create `stored_document` on a BLOB-compatible test DB.
2. Pick a test PDF file you are permitted to use.
3. Call `upload` with `InputStream`, then `download` to another path.
4. Compare `Files.size` and SHA-256 of both files.
5. Observe heap and active pool connections as file size grows.

**Pass criterion:** both files match identically with zero leftover temp files or open JDBC resources after the methods finish.

### Exercise 2 — Throw an error mid-stream

Build a test `InputStream` that throws `IOException` after emitting some bytes; adapt the DAO to accept a stream under an explicit contract or use a controlled failing staging source. Verify:

- The statement never reports false success.
- Transaction rollback is attempted.
- All resources close.
- No new document commits when rollback succeeds.

Note: JDBC drivers may wrap stream read failures inside `SQLException`; tests should inspect causes and SQLState rather than asserting one rigid exception class across every driver.

### Exercise 3 — Disconnect mid-download

On a test DB, simulate a driver disconnect while reading a BLOB if your test tooling supports it. Observe the failure and verify the `.part` temp file gets cleaned up. **Never** intentionally drop connections on production DBs or shared networks.

### Exercise 4 — Unicode CLOB

1. Create a UTF-8 file containing Vietnamese text, newlines, emoji, and long paragraphs.
2. Run `saveText(...)` and `exportText(...)`.
3. Compare the exported text against the original.
4. Compare `Files.size` with character count and explain why the two numbers differ.

### Exercise 5 — Source modified mid-upload

In an isolated test, modify the staging file while another thread is reading it. Record length mismatches, checksum errors, or driver exceptions. Propose an immutable staging design with locked hash/size and permissions preventing edits during upload.

### Exercise 6 — Store checksum alongside BLOB

1. Add a checksum column in your test migration.
2. Compute SHA-256 of the finalized staging file.
3. Store checksum and BLOB in the **same transaction**.
4. Download the BLOB, compute a streaming checksum, and compare against the stored value.
5. On an ambiguous commit failure, use `document_id`/hash to reconcile before retrying.

### Exercise 7 — Concurrency and pool saturation

Run several independent downloads on a test DB, each with its own connection, statement, result set, and output path. Measure connection hold times, DB network throughput, and heap. Bound concurrency and compare against merely increasing pool size.

### Exercise 8 — Comparing BLOB vs. object storage

Design two architectures for storing 100,000 files. Compare backups, transactions, encryption, metadata query cost, concurrency, storing object keys/checksums, and handling “orphan” files when a DB insert fails. You do not need a real object store to answer, yet you must explain why JDBC rollback cannot delete files already uploaded to an external store.

## 17. Self-check questions

**1. Why is `setBinaryStream` generally better than `setBytes` for large documents?**

Because the application can feed data from an `InputStream` in chunks without allocating a single `byte[]` for the whole document. Still, the driver may buffer internally; measure in practice.

**2. How do BLOB and CLOB differ in meaning?**

BLOB stores **raw binary bytes**, whereas CLOB stores **character data** per DBMS rules. PDFs, images, and ZIPs needing byte-level preservation use BLOB; text requiring Unicode handling can use CLOB/TEXT.

**3. Why shouldn't you read a `ResultSet`'s `InputStream` after closing the `Connection`?**

Because the stream can rely on open cursors, locators, transactions, and connections. Read the stream within the `ResultSet`'s lifetime and close before returning the connection.

**4. Does `setCharacterStream(index, reader, length)` take UTF-8 byte count or character count?**

It takes **character** count per the `Reader` stream contract, not disk byte size. Never pass `Files.size(textFile)` as character length.

**5. Why store `content_length` and verify downloaded byte count?**

To detect truncated transfers or wrong metadata. Yet equal length does not prove identical bytes; checksums provide stronger verification.

**6. Does a 30-second query timeout guarantee a full download finishes within 30 seconds?**

No. Iterating `ResultSet`, streaming BLOB bytes, writing files, and committing may fall outside the same timeout scope depending on the driver.

**7. Why do uploads need idempotency if connection drops at commit?**

Because the DBMS may have committed while the client lost the reply. Blind retries can trigger duplicate side effects; reconcile document ID/checksum before retrying.

**8. If an empty file has length 0, is it SQL NULL?**

No. A 0-byte BLOB and SQL `NULL` are distinct states. The sample schema enforces `NOT NULL`, and driver support for 0-byte BLOBs should be tested.

**9. Why write downloaded data to a temp file first?**

If the network or disk write fails partway through, writing directly to the target path leaves a corrupt partial file looking finished. Temp files allow verification before publication.

**10. Does calling `setFetchSize(1)` guarantee only a tiny chunk of a BLOB is fetched?**

No. `fetchSize` hints at the number of **rows** fetched per round trip for a `ResultSet`; it does not govern chunk sizing inside a large BLOB column.

**11. Why can't `Connection.rollback()` delete an object already uploaded to object storage?**

Because JDBC transactions manage only participating database resources—they cannot roll back external object-storage systems.

## 18. Implementation checklist

- Have you separated binary documents needing byte-exact storage from text needing transcoding?
- Does BLOB/CLOB DDL match your DBMS and actual size limits, without assuming `BLOB` is universally portable?
- Are file size caps, source validation, MIME checks, permissions, and safe paths enforced before JDBC calls?
- Does `PreparedStatement` use `?` placeholders and `setBinaryStream`/`setCharacterStream` in the right parameter order and length units?
- Does the source stream stay open until `executeUpdate()` finishes, then close on both success and error paths?
- During reads, do `ResultSet` and `Connection` stay open throughout `getBinaryStream`/`getCharacterStream` consumption?
- Have you avoided `Files.readAllBytes`, `ResultSet.getBytes`, and unbounded `ByteArrayOutputStream` for large files?
- Are `InputStream/Reader/OutputStream/Writer`, `ResultSet`, statement, and connection all wrapped in `try-with-resources`?
- For multi-step writes, are `commit/rollback`, rollback failures, and indeterminate commit outcomes handled cleanly?
- Do downloads write to a temp file, verify size/checksum, and clean up on failure?
- Are request concurrency capped and heap, GC, connection hold time, pool active/pending counts, and DBMS I/O monitored?
- Do tests cover small, empty, large, Unicode, duplicate-ID, wrong-length, stream-error, and network-error cases?
- Have you verified whether your real driver actually streams or silently buffers entire LOBs?
- Have you evaluated object storage if files are too large or downloaded too frequently for the DBMS?
- Is sensitive data protected via authorization, encryption, and keeping payloads out of logs?

**Remember:** To **store and read large documents in JDBC**, use `PreparedStatement.setBinaryStream(...)` or `setCharacterStream(...)` to stream from `InputStream`/`Reader`, and `ResultSet.getBinaryStream(...)` or `getCharacterStream(...)` to consume chunks while the connection remains open. Close resources in proper lifecycle order, use explicit transactions and rollbacks, verify byte counts/checksums, publish safely via temp files, and measure real driver behavior. **Streaming is a controlled way to process data—never a guarantee that every JDBC driver uses constant memory.**
