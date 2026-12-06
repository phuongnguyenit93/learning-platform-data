# Handling Mid-Stream Failures During Data Transfer

> **Chapter:** Large Data  
> **Context:** A Java application using **JDBC** with `DataSource`, `PreparedStatement`, `ResultSet`, and transactions to write or read files or large result sets from a relational database.

A user uploads a 200 MB file to a Java application. Around megabyte 130, the network link to the database drops; or the data is stored in the database, yet the connection breaks right at `commit()`. In the opposite direction, Java is reading a `BLOB` via `ResultSet.getBinaryStream()` and has written 40 MB to the HTTP response when the client disconnects. These scenarios differ: failures can occur in the **input source, JDBC driver, database, or output destination**, and each location leads to different rollback, retry, and resource cleanup decisions.

This lesson focuses on **detecting, isolating, and handling mid-stream errors during large data transfers**. The goal is preserving data consistency in the database, distinguishing committed data from partially transferred data, preventing connection/stream leaks, and avoiding accidental duplicate operations on retry. Primary examples use **MySQL 8.0.16+ with InnoDB** and Java 17+; JDBC APIs are standard Java, whereas actual streaming degree, packet sizes, timeouts, and driver options must be verified in the deployment environment.

## 1. A Data Transfer Stream Has Multiple Failure Points

For file uploads:

```mermaid
flowchart LR
    A["Source: file / HTTP request"] --> B["Java InputStream"]
    B --> C["PreparedStatement.setBinaryStream"]
    C --> D["JDBC driver / network"]
    D --> E["DBMS: BLOB column / transaction"]
    E --> F["Connection.commit()"]
    F --> G["Application returns result"]
```

For downloads:

```mermaid
flowchart LR
    A["DBMS: BLOB column / result row"] --> B["JDBC driver"]
    B --> C["ResultSet.getBinaryStream()"]
    C --> D["Java reads in chunks"]
    D --> E["OutputStream: file / HTTP response"]
    E --> F["Did client receive all data?"]
```

Failure points to distinguish:

| Failure location | Common symptoms | Questions to answer |
|---|---|---|
| Source `InputStream` fails | `IOException`, or `SQLException` wrapping source read failure | How much did the database receive? Is the transaction still active? |
| Java ↔ DBMS connection drops | `SQLException`, connection-class SQLState if provided by driver | Did the statement finish running? Can we roll back on this connection? |
| Database rejects data | Constraint violation, payload too large, out of space, or timeout | Was the statement rejected or is the transaction now in an error state? |
| `ResultSet` / BLOB stream fails while reading | `SQLException` fetching data, `IOException` reading stream | How many bytes were written to output before failing? |
| Destination `OutputStream` fails | `IOException`, e.g., client closed connection or disk full | Does the destination hold an incomplete copy that must be deleted or marked failed? |
| `commit()` fails | `SQLException` right at the commit boundary | Did the database commit and lose the reply, or did the transaction truly fail to commit? |
| `close()` / `rollback()` also fails | Suppressed exception or separate cleanup failure | Is it masking the initial transfer error? |

**Three states must not be conflated:**

1. Java finished reading the source.
2. The driver/database executed the statement and returned a result.
3. The transaction was **committed** and the recipient received **all** data.

A successful `executeUpdate()` does not mean a manual transaction has committed. On the download path, `OutputStream.write()` returning successfully also does not prove the remote client received, saved, and verified the entire file.

## 2. JDBC APIs for Large Data

| Direction | Typical API | Conditions to watch |
|---|---|---|
| Write binary | `PreparedStatement.setBinaryStream(index, InputStream, longLength)` | Keep stream open until driver finishes using it; length must be exact |
| Write binary of unknown length | `setBinaryStream(index, InputStream)` | Support and memory behavior depend on driver |
| Write large text | `setCharacterStream(index, Reader, longLength)` | Length is interpreted in **characters** per API, not automatically UTF-8 bytes |
| Read binary | `ResultSet.getBinaryStream(column)` | Read while `ResultSet`/`Statement`/`Connection` remain valid |
| Read text | `ResultSet.getCharacterStream(column)` | Avoid turning an entire CLOB into a huge `String` |
| BLOB locator | `ResultSet.getBlob(column)` then `Blob.getBinaryStream()` | Must manage `Blob` lifecycle and call `free()` appropriately |
| Multi-row result sets | `setFetchSize(n)`, `TYPE_FORWARD_ONLY` | Fetch size is usually a **hint**; cursor/streaming support depends on driver and transaction |

**APIs returning streams do not automatically guarantee O(1) memory.** A driver may buffer data before returning `InputStream` or while transmitting data to the server. `setFetchSize(200)` relates only to the hinted number of rows the driver fetches at a time; it does not mean a 200 MB BLOB column is split into 200-byte application packets. When committing to memory budgets, test the exact driver, configuration, and column type.

### 2.1. Declared length must be the true length

```java
long byteLength = Files.size(path);

try (InputStream source = Files.newInputStream(path);
     PreparedStatement ps = connection.prepareStatement(sql)) {

    ps.setBinaryStream(1, source, byteLength);
    ps.executeUpdate();
}
```

For binary streams, `byteLength` is the **byte count**, not character count or megabytes. If declared smaller than the source, trailing data may be omitted; if declared larger than the bytes actually readable, the driver may raise an error or react differently depending on implementation. **Do not assume the driver will always validate length the way your application expects.**

If the source can change between `Files.size(path)` and when the driver reads the stream, the measured length may become stale. For upload systems, treat having the data placed in a stable, size-bounded staging area unmodified throughout saving as a precondition.

### 2.2. `InputStream` and `Reader` are not equivalent

The text "Tổng số: 42" has a different character count than its UTF-8 byte count because Vietnamese uses multiple bytes for several characters. Never pass `byte[].length` as the length to `setCharacterStream(...)`. For content whose raw bytes matter (images, PDFs, ZIPs, encrypted data), use **binary**. For CLOBs that must preserve text semantics, use `Reader`/`getCharacterStream()`, specifying charset and normalization explicitly at conversion points.

## 3. Ownership Rules for Streams, Statements, and Connections

Every resource needs a clear owner:

| Resource | Who opens in the examples | Who closes |
|---|---|---|
| File `InputStream` reading upload data | Upload DAO or staging service | The component that opened that file |
| `Connection` | Service/use case acquiring from `DataSource` | Service when transaction ends |
| `PreparedStatement` | DAO executing SQL | DAO via `try-with-resources` |
| `ResultSet` | DAO executing `SELECT` | DAO via `try-with-resources` |
| `InputStream` from `ResultSet.getBinaryStream()` | Download DAO | Closed while result set remains open, per driver contract |
| HTTP `OutputStream` supplied by framework | HTTP framework | Framework or response owner; DAO writes only and **does not close** |
| File `OutputStream` to temp file | File download layer | The layer that opened the file |

**Never close the source stream before `executeUpdate()`.** Most drivers may read the stream during statement execution; some delay consumption until execution time. The following is wrong:

```java
InputStream source;
try (InputStream file = Files.newInputStream(path)) {
    source = file;
}
ps.setBinaryStream(1, source, length);
ps.executeUpdate(); // Source already closed before the driver needs to read it.
```

Also never retain an `InputStream` returned from `ResultSet` after closing `ResultSet` or advancing the cursor to another row unless the driver guarantees the stream exists independently. Safe practice: **finish reading the current row's stream before calling `rs.next()`**, and close result set/statement/connection only after reading completes.

`try-with-resources` closes resources in **reverse order** of declaration and preserves `close()` failures as *suppressed exceptions* when the `try` body has already thrown. This prevents masking the initial transfer error with a resource-cleanup failure.

## 4. Preparing MySQL Test Data

Use an `InnoDB` table so transactions can roll back upload SQL changes:

```sql
CREATE TABLE stored_documents (
    document_id CHAR(36) PRIMARY KEY,
    file_name VARCHAR(255) NOT NULL,
    content_length BIGINT NOT NULL CHECK (content_length >= 0),
    sha256_hex CHAR(64) NOT NULL,
    content LONGBLOB NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE = InnoDB;
```

Each row stores:

- `document_id`: application-generated identifier kept **stable across retries**.
- `file_name`: display information, never used directly as a server file-write path.
- `content_length`: byte length expected by the application.
- `sha256_hex`: SHA-256 digest of source bytes for integrity reconciliation.
- `content`: actual binary data.

MySQL `LONGBLOB` has a very large type limit, yet **practical limits** are also governed by `max_allowed_packet`, driver, RAM, disk, timeouts, row/result sizes, and server settings. Do not infer you can upload gigabytes via a single statement merely because the column type is `LONGBLOB`.

Examples use MySQL **8.0.16+** because `CHECK` constraints are enforced in those versions. When testing another database, replace `LONGBLOB`, `SHA2`, and SQL accordingly per DBMS dialect.

### Measuring bytes directly in the database

```sql
SELECT document_id,
       content_length,
       OCTET_LENGTH(content) AS stored_bytes,
       SHA2(content, 256) AS stored_sha256
FROM stored_documents
WHERE document_id = ?;
```

In MySQL, `OCTET_LENGTH(content)` returns the BLOB's byte count; `SHA2(content, 256)` computes SHA-256 over stored content. These two checks can detect **stored content differing from the source**. They also force the database to read the BLOB data and can cost I/O/CPU for large files; choose verification strategies according to data criticality rather than running them unconditionally on every production request without measuring cost.

## 5. Safe Upload via JDBC: Write, Verify, Then Commit

The next example treats `Path file` as a **stable staged file** stored on an application-trusted filesystem. This allows replay upon mid-stream failure. If you only have a non-replayable HTTP request body, retrying requires designing staging or a chunked upload protocol (Section 9).

Steps:

1. Obtain size and compute SHA-256 on the staged file before opening a transaction.
2. Acquire a `Connection`; set `autoCommit=false`.
3. Open `InputStream`, bind via `setBinaryStream()`, and call `executeUpdate()`.
4. Close the stream and statement, then (in the same transaction) verify byte length and hash stored by the database.
5. Call `commit()` only after all steps succeed; if any step throws, roll back and preserve cleanup details.

### 5.1. Java code handling mid-stream errors

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HexFormat;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class LargePayloadDao {
    private final DataSource dataSource;

    public LargePayloadDao(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void uploadFile(UUID documentId, Path file, String fileName)
            throws SQLException, IOException {
        Objects.requireNonNull(documentId);
        Objects.requireNonNull(file);
        Objects.requireNonNull(fileName);

        // File must be a stable snapshot; service validates path
        // and upload limits before calling this method.
        long size = Files.size(file);
        String expectedSha = sha256File(file);

        String insertSql = """
            INSERT INTO stored_documents (
                document_id, file_name, content_length, sha256_hex, content
            ) VALUES (?, ?, ?, ?, ?)
            """;

        String verifySql = """
            SELECT OCTET_LENGTH(content) AS byte_count,
                   SHA2(content, 256) AS sha256
            FROM stored_documents
            WHERE document_id = ?
            """;

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected an idle connection");
            }

            connection.setAutoCommit(false);
            Throwable primaryFailure = null;
            boolean transactionEnded = false;

            try {
                // Stream remains open throughout executeUpdate().
                try (InputStream input = Files.newInputStream(file);
                     PreparedStatement insert =
                         connection.prepareStatement(insertSql)) {

                    insert.setString(1, documentId.toString());
                    insert.setString(2, fileName);
                    insert.setLong(3, size);
                    insert.setString(4, expectedSha);
                    insert.setBinaryStream(5, input, size);

                    if (insert.executeUpdate() != 1) {
                        throw new SQLException("Insert affected != 1 row");
                    }
                }

                // Read within the same transaction, before commit.
                try (PreparedStatement verify =
                         connection.prepareStatement(verifySql)) {
                    verify.setString(1, documentId.toString());

                    try (ResultSet rs = verify.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException("Inserted row not found");
                        }

                        long storedSize = rs.getLong("byte_count");
                        String storedSha = rs.getString("sha256");

                        if (storedSize != size ||
                            !expectedSha.equalsIgnoreCase(storedSha)) {
                            throw new SQLException(
                                "Uploaded bytes differ from staging file"
                            );
                        }
                    }
                }

                connection.commit();
                transactionEnded = true;

            } catch (SQLException | IOException | RuntimeException failure) {
                primaryFailure = failure;

                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;

            } finally {
                // Do not set autoCommit=true if rollback outcome is unclear:
                // toggling the mode may commit an open transaction.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
            // try-with-resources closes/returns connection to pool.
        }
    }

    private static String sha256File(Path file) throws IOException {
        MessageDigest digest = newSha256();
        byte[] buffer = new byte[64 * 1024];

        try (InputStream input = Files.newInputStream(file)) {
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }

    private static MessageDigest newSha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
```

How to call it:

```java
UUID id = UUID.randomUUID();
Path stagingFile = Path.of("/staging/upload-123.bin");

// Preserve id when needing reconciliation or retry of the same request.
LargePayloadDao dao = new LargePayloadDao(dataSource);
dao.uploadFile(id, stagingFile, "report.bin");
```

The path above is only an example; in real systems, staging files are created and managed by the application without accepting unvalidated user-supplied paths. Ensure the file **does not change during hashing and uploading**: for instance, move fully received files to a separate staging directory, restrict write permissions, or use an appropriate snapshot. If the file changes, post-`INSERT` verification can catch the mismatch and roll back, yet immutable staging remains a better design.

**Purpose of verification:** the code explicitly checks `OCTET_LENGTH` and `SHA2` to avoid treating a successful `executeUpdate()` as proof that the database persisted every byte intact. In return, the server must read the content to compute the hash. For high-frequency large streams, weigh computing hashes at ingestion, source/destination verification mechanisms, and database re-read costs; the choice depends on integrity and throughput requirements.

### 5.2. When the source stream fails while the driver is reading

Two exception paths can occur:

- `Files.newInputStream()`/`InputStream.close()` throws **`IOException`** from the Java side.
- `PreparedStatement.executeUpdate()` throws **`SQLException`** because the driver encountered an error while reading the stream or writing to the database. This exception may hold the underlying I/O cause via `getCause()` or the driver exception chain.

Therefore the code catches **both `SQLException` and `IOException`**. Never assume every stream read error surfaces directly as an `IOException` at `executeUpdate()`. When investigating, inspect `SQLException.getSQLState()`, `getNextException()`, `getCause()`, and `getSuppressed()`.

If the connection is still usable, roll back to discard uncommitted changes. If rollback also fails, retain the rollback failure as suppressed and treat the transaction as **indeterminate**. Never conclude "the database has nothing" solely because Java saw an exception.

### 5.3. Limitations of the example

- The illustrative snippet uses **a single statement** inserting a BLOB into an InnoDB table, with the transaction owned by the DAO itself. In use cases spanning multiple DAOs, move connection/commit/rollback ownership up to the **service**, and have DAOs merely accept a supplied connection.
- Files can exceed packet/driver/server limits; splitting `InputStream` into 64 KB Java buffers does not by itself resolve `max_allowed_packet` limits or driver blob-transfer mechanics.
- If `connection.commit()` fails due to network loss, the server may have committed. Retries must use the **same `documentId`**, check whether the row already exists, and compare checksum/size before deciding to resend.
- If `commit()` succeeded yet `Connection.close()` fails, data may already be saved properly; a cleanup error **does not prove the upload failed**.
- Driver APIs may buffer part or all of the BLOB; to verify actual memory usage, measure heap and I/O in a representative environment.

## 6. Download: Data Already Sent Cannot Be Rolled Back via JDBC

When reading from the database and forwarding to a file or HTTP response, separate **database rollback** from **external output**. `Connection.rollback()` does not erase bytes already written to `OutputStream`.

For example:

```text
DB BLOB (100 MB)
    │
    ├── 40 MB read successfully
    │
    ├── 40 MB written to HTTP response
    │
    └── client drops connection / OutputStream.write() throws IOException
           ↓
      HTTP response already contains partial data.
      JDBC rollback DOES NOT take back those 40 MB.
```

The read pattern should use a bounded-size buffer, never allocating a `byte[]` sized to the BLOB or calling `getBytes()` for large content.

### 6.1. Reading in chunks, verifying byte length and SHA-256

Add the following method to `LargePayloadDao` from Section 5; reuse the `newSha256()` helper already defined:

```java
public void writeTo(UUID documentId, OutputStream destination)
        throws SQLException, IOException {
    Objects.requireNonNull(documentId);
    Objects.requireNonNull(destination);

    String sql = """
        SELECT content, content_length, sha256_hex
        FROM stored_documents
        WHERE document_id = ?
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {

        ps.setString(1, documentId.toString());

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new java.io.FileNotFoundException(
                    "Document not found: " + documentId
                );
            }

            long expectedLength = rs.getLong("content_length");
            String expectedSha = rs.getString("sha256_hex");
            MessageDigest digest = newSha256();

            long written = 0;
            byte[] buffer = new byte[64 * 1024];

            // Close InputStream while ResultSet remains open.
            try (InputStream source = rs.getBinaryStream("content")) {
                if (source == null) {
                    throw new IOException("Unexpected SQL NULL content");
                }

                int count;
                while ((count = source.read(buffer)) != -1) {
                    destination.write(buffer, 0, count);
                    digest.update(buffer, 0, count);
                    written += count;
                }
            }

            String actualSha =
                HexFormat.of().formatHex(digest.digest());

            if (written != expectedLength ||
                !actualSha.equalsIgnoreCase(expectedSha)) {
                throw new IOException(
                    "Downloaded content failed integrity check"
                );
            }
        }
    }
    // Do not close destination: caller/framework owns it.
}
```

Additional import needed for this method: `java.io.OutputStream` (the others are already in the class from Section 5). The method reads data while `ResultSet` and `Connection` remain open, closes the stream after reading completes, yet **does not close `destination`** because the target may be an HTTP framework response.

Point to understand: verifying the hash at the **end of the stream** only confirms completeness afterward. If bytes have already been flushed onto a socket before a mismatch is detected, those bytes may have reached the client; the server cannot recall them. An HTTP endpoint must weigh different strategies:

- **Direct streaming:** less temporary storage, lower time-to-first-byte; on mid-transfer failure, the connection can be dropped and the client must treat the download as failed.
- **Stage before serving:** read fully and verify content into a temporary file or staging object, then begin sending to the client. Costs storage space, extra I/O, and temporary file lifecycle management.
- **Client-side checksum protocol:** send trusted checksum/length via metadata and require the client to accept the file as complete only after verification. The server must still handle transfer failures and retries per protocol.

**`writeTo()` streams to `destination`; it does not guarantee atomic output.** It fits callers that know how to handle partially written destinations; e.g., when saving downloaded files for internal use, prefer writing to a temp file and publishing only after verification.

### 6.2. Writing to a temporary file and publishing upon success

Example using `writeTo()` to prevent users from seeing an **incomplete target file**:

```java
import java.io.OutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.sql.SQLException;
import java.util.UUID;

void downloadToFile(
        LargePayloadDao dao,
        UUID documentId,
        Path target
) throws SQLException, IOException {

    Path finalPath = target.toAbsolutePath();
    Path directory = finalPath.getParent();

    // Create temp file in the same directory to support atomic rename.
    Path temp = Files.createTempFile(
        directory, ".download-", ".part"
    );

    try {
        try (OutputStream output = Files.newOutputStream(temp)) {
            dao.writeTo(documentId, output);
        }

        // Publish only after stream and checksum succeed.
        Files.move(
            temp, finalPath,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    } finally {
        // On transfer/rename failure, do not leave a .part file behind.
        Files.deleteIfExists(temp);
    }
}
```

`ATOMIC_MOVE` may not be supported by the filesystem; in that case `Files.move()` throws `AtomicMoveNotSupportedException`. The application must decide whether non-atomic publishing is acceptable or whether to fail and preserve the existing file; **do not silently skip checks**. The destination directory needs permission and space controls; never use client-supplied paths directly without validation.

**Distinguish two resources:** `try-with-resources` closes the `OutputStream` of the temp file created by this function. `LargePayloadDao.writeTo()` only writes to the borrowed output without closing it. This order ensures the temp file is closed before renaming.

## 7. Mid-Stream Failures When Reading Large Result Sets

Large data transfer is not just single BLOB columns. A query returning millions of rows can fail mid-iteration on `ResultSet.next()` or when CSV/JSON serialization hits an `IOException`.

Example reading many rows:

```java
String sql = """
    SELECT document_id, file_name, content_length
    FROM stored_documents
    ORDER BY document_id
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
         sql,
         ResultSet.TYPE_FORWARD_ONLY,
         ResultSet.CONCUR_READ_ONLY
     )) {

    ps.setFetchSize(200);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            String id = rs.getString("document_id");
            long length = rs.getLong("content_length");

            // Write one CSV/JSON row via a controlled writer.
            // writer.write(...) can throw IOException.
        }
    }
}
```

`setFetchSize(200)` is a JDBC hint for the number of **rows**; it does not guarantee the driver avoids buffering the whole result set. For example, with **PostgreSQL JDBC**, cursor-based fetching typically requires `autoCommit=false`, `TYPE_FORWARD_ONLY`, and a positive fetch size so the driver pulls groups of rows; driver/server versions and SQL must also qualify. MySQL Connector/J has different configuration mechanisms, such as driver-specific cursor fetching, so do not copy PostgreSQL conditions verbatim to MySQL.

**If a multi-row stream breaks midway:**

1. Record the last row or ID **successfully processed** at the destination, not merely the last row read from the database.
2. Close `ResultSet`/`PreparedStatement`/`Connection` according to ownership.
3. Mark the exported output as incomplete; never treat partial output as a complete snapshot.
4. If resumption is needed, use a protocol supporting checkpoints and stable ordering, such as **keyset pagination** with a unique key.
5. For data mutating during export, choose an appropriate isolation/snapshot or watermark; simply resuming with `WHERE id > lastId` can miss newly inserted rows or rows whose sort keys changed under business rules.

Keeping a server-side cursor open for minutes or hours can strain the connection pool and pin snapshots/locks depending on the DBMS. For very large exports, consider splitting reads into checkpointed chunks with required data consistency and decoupling delivery to clients.

## 8. Distinguishing Primary Failures from Resource-Cleanup Failures

When failing mid-stream, cleanup itself may also fail:

```text
executeUpdate() -> SQLException: connection reset
   ├─ rollback() -> SQLException: transaction status unavailable
   └─ close()    -> SQLException: failed to return connection
```

If `rollback()` is called directly inside `catch` without handling its own error, it can **mask the initial exception**:

```java
// WRONG: rollback() throwing an error masks original.
catch (SQLException original) {
    connection.rollback();
    throw original;
}
```

Preserve the primary error and attach cleanup failures:

```java
catch (SQLException | IOException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
```

`try-with-resources` handles `close()` errors as suppressed exceptions when the `try` block has already thrown a primary exception. With `SQLException`, preserve `SQLState`, vendor error code, `getNextException()`, `getCause()`, and `getSuppressed()` when logging. Never log only `ex.getMessage()` or wrap into a new exception discarding the cause.

Example printing error details:

```java
static void reportFailure(Throwable failure) {
    System.err.println("Primary: " + failure);

    if (failure instanceof SQLException sql) {
        System.err.printf(
            "SQLState=%s vendorCode=%d%n",
            sql.getSQLState(), sql.getErrorCode()
        );
        for (SQLException next = sql.getNextException();
             next != null;
             next = next.getNextException()) {
            System.err.println("Linked SQL error: " + next);
        }
    }

    for (Throwable suppressed : failure.getSuppressed()) {
        System.err.println("Cleanup failure: " + suppressed);
    }

    if (failure.getCause() != null) {
        System.err.println("Cause: " + failure.getCause());
    }
}
```

This is an illustrative helper; production code should bound log/exception-tree length and avoid logging tokens, user data, or file bytes.

**Never automatically conclude a `close()` failure means the upload did not commit.** If `commit()` returned successfully beforehand, a failure during close is a separate issue. If the failure occurred at `commit()` or connection drop right around it, the database state may be unknown and requires reconciliation.

## 9. Retry and Resuming Uploads: Distinguish Replayable vs. Non-Replayable Operations

There are three common upload data sources:

| Source | Can be re-read from the start? | Strategy on failure |
|---|---|---|
| Immutable staging file on disk | Yes, if the file still exists and is unchanged | Open a fresh `InputStream`, use the same request ID, reconcile state before resending |
| `ByteArrayInputStream` over an in-memory `byte[]` | Yes | Suitable only for bounded data; avoid keeping oversized payloads on the heap |
| Live streaming HTTP request body | Usually no | Cannot arbitrarily "rewind"; require client resend or a staged/chunked upload protocol |
| Stream from external source | Depends on source API | Needs offset/resume token, integrity check, or quota-bounded temp staging |

### 9.1. Do not reuse a partially read stream

An `InputStream` typically holds read-position state. After the driver reads 130 MB and throws an error, **you cannot call `executeUpdate()` again with the same stream object and expect it to rewind to byte 0**. Even `mark/reset` is not supported by every stream; `markSupported()` may return `false`, and `readlimit` bounds may not fit large files.

To retry from the start, you need a **replayable source**: reopen an immutable staging file, ask the client to resend completely, or use a chunked upload protocol.

### 9.2. Retrying after an indeterminate `commit()`

Suppose the database received the full BLOB and committed, yet the reply back to Java was lost. The client sees only a timeout. If the retry **generates a new `document_id`**, the database may end up with two copies even though the user sent one request.

Controlled workflow:

1. Assign a **stable request ID / document ID** as soon as the upload arrives; record it along with the verified source checksum and size.
2. When a failure occurs after or near `commit()`, query `document_id` over a fresh connection.
3. If the row exists and checksum/length match, treat it as the persisted result of the same request per the idempotency contract.
4. If the row exists with differing content/metadata, report a conflict; **never silently overwrite**.
5. If no row is visible yet, decide whether to retry from the start using a replayable source and the **same ID**. "Not visible yet" must be evaluated with respect to isolation and the possibility that the prior transaction is still executing; apply appropriate timeouts/reconciliation.

`PRIMARY KEY (document_id)` prevents two rows with the same ID, yet **is insufficient** to detect duplicate requests when a client generates a new ID. Production systems should maintain a request idempotency key or dedicated mapping mechanism.

### 9.3. Resumable chunked uploads require a dedicated protocol

A single JDBC `setBinaryStream()` does not provide offset/resume capability when the link between client and server drops. To receive multi-gigabyte files incrementally, an application can design:

```text
upload_id
  ├─ part 0 (offset 0, length, checksum)
  ├─ part 1 (offset N, length, checksum)
  ├─ part 2 (...)
  └─ finalize (verify all parts + whole-file checksum)
```

Chunks can be staged on the filesystem/object storage or in a dedicated table. Each part needs a unique ID and offset, size bounds, checksum, and completion state. Once all parts arrive, run **finalize** to publish one complete document. If chunks are committed individually, rolling back the final transaction **does not remove previously committed chunks**; you need `UPLOADING`/`COMPLETE` states, cleanup jobs for abandoned uploads, and idempotency rules.

Do not assume appending to a BLOB in a loop via `UPDATE content = CONCAT(content, ?)` is optimal: it can force the DBMS to rewrite the large value repeatedly, straining transaction logs and increasing latency. Compare storing LOBs in the database against object storage based on scalability and integrity requirements.

## 10. Controlling Timeouts, Memory, and Backpressure

Mid-stream failures often stem from operational limits rather than code alone:

- **`PreparedStatement.setQueryTimeout(seconds)`:** asks the driver to cap SQL execution time. Statement cancellation mechanics and transaction state on timeout depend on the driver/DBMS; timeouts do not replace rollback and reconciliation.
- **Network/socket timeouts:** prevent connections from hanging indefinitely. On network timeout, statement/commit outcomes may be indeterminate; handle conservatively.
- **Packet/server size limits:** in MySQL, inspect `max_allowed_packet` and column/statement limits; avoid cranking packet sizes huge without considering RAM usage.
- **Java heap:** avoid `Files.readAllBytes()` or `ResultSet.getBytes()` on hundreds-of-megabyte payloads without strict limits and justification.
- **Connection pool:** a large stream holds a connection long; size concurrent stream caps, timeouts, queues, and throughput to avoid exhausting the pool.
- **Backpressure:** if the write destination is slow, reading from the database can hold the connection long. For HTTP downloads, implement cancellation and resource cleanup on client disconnect.
- **Input limits:** inspect `Content-Length` if present, yet **never trust** client headers blindly; count received bytes directly, enforce quotas, and prevent unbounded uploads.
- **Concurrency:** multiple concurrent large uploads strain disk, redo logs, replication, and bandwidth; measure under representative load rather than a single upload.

A `64 KiB` buffer in Java bounds **memory controlled by the Java loop**, but does not prove the driver/database or HTTP framework avoids extra buffering. Measurements should include heap, native memory if applicable, disk spill, latency, connection occupancy, and hashing CPU.

## 11. Failure Handling Matrix

| Where did the failure occur? | Which source/data remains reliable? | Priority action |
|---|---|---|
| Client disconnects mid-upload before SQL runs | Staging file is incomplete | Delete/mark upload abandoned; do not insert into completed documents table |
| `InputStream` fails while driver sends BLOB | Bytes reaching database are unknown | Catch `IOException`/`SQLException`; roll back if connection still alive; do not commit |
| DBMS rejects due to packet/constraint/space | Statement failed requirements | Roll back transaction; log SQLState/vendor code; check quotas and settings |
| Driver reports `executeUpdate()` succeeded, DB checksum mismatches | Row exists in uncommitted transaction but fails integrity | Throw error, roll back, and inspect staging source |
| `commit()` times out or loses connection | DB persistence outcome may be unknown | Use stable ID to reconcile over a new connection before retrying |
| `ResultSet.getBinaryStream()`/`read()` fails | Destination may hold partial data | Close JDBC resources; mark download failed; delete temp file if used |
| HTTP `OutputStream.write()` fails | Earlier bytes may have left the server | Stop reading, close resources, do not attempt to write a JSON error into an already-started response |
| Output file disk full or `close()` fails | Temp file must not be published | Keep existing target untouched, delete temp file per policy, and report error |
| Rollback/close fails after primary failure | Connection state is suspect | Keep original error, attach suppressed; let pool evict/reset bad connection |

**No single `rollback()` call atomically reverts the database, temporary filesystem, sent HTTP response, and external systems.** Resources outside the database require separate cleanup/reconciliation, or state-based designs that publish data only once complete.

## 12. Testing Mid-Stream Failures Layer by Layer

Tests must verify both **data outcomes** and **resource ownership**. A mock `PreparedStatement` can check exception-handling logic, yet does not prove the driver streams BLOBs incrementally or that the database rolls back properly.

| Scenario | How to inject failure in test environment | What to verify |
|---|---|---|
| Normal upload | Immutable small and large files | Byte length/hash match, only one row committed |
| Source fails after N bytes | Test `InputStream` throws `IOException` after N bytes | Service/DAO does not commit; error preserved, resources closed |
| Stream shorter than declared length | Stream terminates early | Driver/verification catches mismatch; corrupt document not published |
| Server rejects large payload | Controlled packet limit / test config | `SQLException` logged, rolled back, no infinite retry |
| Constraint violation after reading stream | Attempt duplicate `document_id` insert | No duplicate copy; verify existing content on retry |
| Database disconnects mid-statement | Test network / chaos control | Catch `SQLException`, close resources, reconcile state |
| Lost reply around commit | Network fault injection or controlled wrapper | No two documents created; stable ID/idempotency holds |
| HTTP client disconnects during download | Test `OutputStream` throws `IOException` after N bytes | DAO closes ResultSet/statement/connection; file not reported complete |
| Output file disk full | Test `OutputStream` fails inside `write()` | Target file not overwritten, temp file cleaned up properly |
| Error during `close()` | Test `AutoCloseable` throws on close | Body error preserved as primary, close error in `getSuppressed()` |
| Many large rows | Query with cursor/fetch size on real driver | Memory, connection hold time, and checkpoints meet targets |

### Simulating an `InputStream` failing after N bytes

Below is a small, database-independent Java helper to build a source that throws `IOException` mid-stream:

```java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

final class FailAfterInputStream extends FilterInputStream {
    private long remaining;

    FailAfterInputStream(InputStream delegate, long goodBytes) {
        super(delegate);
        this.remaining = goodBytes;
    }

    @Override
    public int read() throws IOException {
        if (remaining <= 0) {
            throw new IOException("Injected source failure");
        }

        int value = super.read();
        if (value != -1) {
            remaining--;
        }
        return value;
    }

    @Override
    public int read(byte[] buffer, int offset, int length)
            throws IOException {
        if (length == 0) {
            return 0;
        }
        if (remaining <= 0) {
            throw new IOException("Injected source failure");
        }

        int allowed = (int) Math.min((long) length, remaining);
        int count = super.read(buffer, offset, allowed);

        if (count > 0) {
            remaining -= count;
        }
        return count;
    }
}
```

Example usage to test logic:

```java
try (InputStream source = new FailAfterInputStream(
        Files.newInputStream(stagingFile), 1024 * 1024L)) {

    // Pass source into setBinaryStream(...).
    // Reading past 1 MiB triggers an intentional failure.
}
```

This is a *test double* for testing, never for normal uploads. The driver may translate the stream read error into `SQLException`; tests should accommodate actual reporting mechanics while verifying **the transaction is never committed on incomplete transfers** and resources are closed.

To test downloads, build a test `OutputStream` that rejects `write()` after N bytes. After failure, confirm the read loop stops, `ResultSet` and `Connection` are closed/returned to the pool, and the file/response is not marked complete.

## 13. Hands-On Exercise

1. **Setup:** create `stored_documents` on MySQL 8.0.16+/InnoDB. Run `uploadFile()` with a small staging file and query `OCTET_LENGTH(content)`/`SHA2(content,256)` to cross-check against Java.
2. **Isolate mid-stream failures:** use `FailAfterInputStream` to fail after a set byte count while the driver reads. Record the primary exception, SQLState/cause if any, suppressed exceptions, and table state after rollback.
3. **Test non-replayable streams:** retry on the same partially read `InputStream` and explain why it cannot serve as a retry from the start. Design opening a fresh source from staging.
4. **Simulate failing output:** call `writeTo()` with an `OutputStream` failing after 1 MiB. Identify which bytes may have been written and why `Connection.rollback()` cannot undo them.
5. **Safe file writing:** implement `downloadToFile()` with a temp file, checksum, length verification, and atomic rename. Inject a failure before rename to prove the target file is not replaced by a partial file.
6. **Handle indeterminate commit:** create a stable document ID, simulate a lost reply at the end of upload; describe querying by ID and hash/size before retrying.
7. **Large-data testing:** upload/download a file of several hundred MB in a test environment; measure heap, connection hold time, throughput, hashing CPU, and database/driver memory. Compare against `Files.readAllBytes()`.
8. **Chunk/resume design:** sketch a schema with `upload_id`, `part_no`, `offset`, `checksum`, `UPLOADING`/`COMPLETE` states, and abandoned-chunk cleanup. Point out which operations fall under database transactions and which data can persist after rollback.
9. **Compare CLOB/BLOB:** explain why `setCharacterStream(..., length)` must use character length while `setBinaryStream(..., length)` uses bytes; test UTF-8 Vietnamese data to observe the difference.

**Completion criteria:** the learner can locate whether a mid-stream failure occurred at the source, JDBC/DBMS, or destination during large transfers; properly manage stream, statement, result set, and connection lifecycles; proactively roll back before commit and reconcile when commit is indeterminate; verify sizes/checksums; handle partially written files/HTTP outputs; and design retries or resumption preventing duplicate, missing, or prematurely published incomplete data.
