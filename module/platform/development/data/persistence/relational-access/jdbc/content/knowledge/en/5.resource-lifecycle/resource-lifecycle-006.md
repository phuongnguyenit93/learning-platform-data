# Closing Data Streams and Freeing LOB Resources in JDBC

In **JDBC (Java Database Connectivity API for relational database access)**, querying a large text or binary column often requires more resources than reading an integer. Beyond `Connection`, `PreparedStatement`, and `ResultSet`, an application may create additional **data streams** (`InputStream`, `OutputStream`, `Reader`, `Writer`) and **LOB** objects (`Blob`, `Clob`, `NClob`). Without clearly identifying who is responsible for closing each resource, the application can hold connections too long, leak driver resources, or corrupt data transfer.

In the *Resource Lifecycle* chapter, this lesson focuses on two skills: **closing streams at the proper time** and **calling `free()` to release LOBs** when using JDBC's LOB interfaces. These two actions are related, but one does not substitute for the other.

## 1. What Is a LOB and Why Does Its Lifecycle Need Management?

A **LOB (Large Object)** is large data stored in a column or storage mechanism provided by a database management system (DBMS). JDBC has the basic interfaces:

| Interface / resource | Data typically handled | How to release |
| --- | --- | --- |
| `java.sql.Blob` | Large binary data: images, attachments | `blob.free()` |
| `java.sql.Clob` | Large text: document contents | `clob.free()` |
| `java.sql.NClob` | Large text in national character type (if supported by DBMS) | `nclob.free()` |
| `java.io.InputStream` | Sequential byte reading | `input.close()` |
| `java.io.OutputStream` | Sequential byte writing | `output.close()` |
| `java.io.Reader` | Sequential character reading | `reader.close()` |
| `java.io.Writer` | Sequential character writing | `writer.close()` |

`Blob`/`Clob` are **JDBC objects representing a LOB value**, which the driver may implement using buffered data, a reference to data in the DBMS, or another specific mechanism. A LOB object may hold client-side and/or database-side resources. `InputStream`/`Reader` are **reading channels** for the data; a LOB can produce a reading stream via `getBinaryStream()` or `getCharacterStream()`.

For example, SQL illustrating a table with two large columns:

```sql
CREATE TABLE stored_document (
    id BIGINT PRIMARY KEY,
    binary_data BLOB,
    text_data CLOB
);
```

**Compatibility note:** `BLOB` and `CLOB` are used here to explain the model. DBMSs have their own column types and LOB mechanisms: PostgreSQL commonly uses `BYTEA`/`TEXT` or an OID-based large object system; MySQL has `BLOB`/`LONGTEXT`; Oracle provides `BLOB`/`CLOB`. Do not assume one DDL snippet or one LOB getter behaves identically across all drivers.

## 2. Three Lifecycles That Must Be Managed Separately

A JDBC application often has to coordinate at least three resource groups:

1. **Connection and statement:** `Connection` -> `PreparedStatement` -> `ResultSet`. An open connection lets the driver communicate with the DBMS; the result set lives within the appropriate statement scope.
2. **LOB value:** `Blob`/`Clob` obtained from `ResultSet` or created via `Connection.createBlob()`/`createClob()`. When no longer needed, call `free()` to release resources held by the LOB object.
3. **Data streams:** `InputStream`/`Reader` reading LOB content and `OutputStream`/`Writer` writing data to a file or destination. Each stream must be closed according to application ownership.

Processing order diagram for a BLOB:

```text
Connection
  └── PreparedStatement
       └── ResultSet
            └── Blob
                 └── InputStream ──> OutputStream ──> file

Upon completion:
1. Finish reading data.
2. Close InputStream and OutputStream.
3. Call Blob.free().
4. Close ResultSet.
5. Close PreparedStatement.
6. Close/return Connection per ownership scope.
```

The order above is a **safe rule for designing code**, not an assertion that every driver must retain resources via one exact mechanism. To avoid depending on specific behavior, **consume streams while the result set, statement, and connection are still open**. With locator-based LOBs, reading after closing the transaction or connection can fail.

## 3. How Does `close()` Differ from `free()`?

| Operation | Object | Primary effect | What not to infer |
| --- | --- | --- | --- |
| `InputStream.close()`, `Reader.close()` | Read stream | Ends and releases stream resources | That `Blob.free()`/`Clob.free()` was automatically called |
| `OutputStream.close()`, `Writer.close()` | Write stream | Ends stream, flushes/closes data per destination | That the SQL transaction was committed |
| `Blob.free()`, `Clob.free()`, `NClob.free()` | JDBC LOB object | Releases resources held by the LOB; LOB is no longer usable | That stored data in the table was deleted |
| `ResultSet.close()` | JDBC result | Closes result set and releases associated resources | That all streams/LOBs can still be read afterward |
| `Statement.close()` | JDBC statement | Closes statement and usually current result set | That Connection was closed along with it |
| `Connection.close()` | JDBC connection | Releases connection or returns it to pool | That earlier LOBs/streams remain valid |

**`Blob` and `Clob` are not `AutoCloseable`**, so they cannot be placed directly in a `try-with-resources` header like `InputStream`. They have their own `free()` method (JDBC 4.0 and later). The common practice is to keep them inside a `try` block and call `free()` in `finally`.

After calling `free()`, do not continue using the LOB to call `length()`, `getBinaryStream()`, `getCharacterStream()`, or other read/write operations. The driver may reject them with a `SQLException`. `free()` only releases the **JDBC-layer LOB object**; it is not equivalent to `DELETE`, `UPDATE`, or DBMS-side data cleanup.

## 4. Reading a Large BLOB to a File: Close Streams First, `free()` After

This example assumes an existing JDBC connection, a `stored_document` table with a `binary_data` column compatible with `Blob`, and a driver supporting `ResultSet.getBlob()`. The method exports binary content to a file without **holding the entire file in a `byte[]` array**:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Blob;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class BlobExporter {
    private BlobExporter() {}

    public static void export(
            Connection connection, long documentId, Path destination)
            throws SQLException, IOException {

        String sql =
                "SELECT binary_data FROM stored_document WHERE id = ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, documentId);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    throw new SQLException("Document not found");
                }

                Blob blob = result.getBlob("binary_data");
                if (blob == null) {
                    throw new SQLException("Document has NULL binary_data");
                }

                try {
                    try (InputStream input = blob.getBinaryStream();
                         OutputStream output =
                                 Files.newOutputStream(destination)) {

                        byte[] buffer = new byte[64 * 1024];
                        int count;
                        while ((count = input.read(buffer)) != -1) {
                            output.write(buffer, 0, count);
                        }
                    } // Close read and write streams before freeing LOB.
                } finally {
                    blob.free(); // Attempt to free even if read/write fails.
                }
            }
        }
    }
}
```

Lifecycle analysis:

- **`PreparedStatement` and `ResultSet`** remain open throughout the read duration.
- **`Blob.getBinaryStream()`** returns a stream for reading the BLOB content; the example only allocates a 64 KiB buffer, so the application code's buffer size does not grow with file size. The driver may use its own internal buffer, so do not deduce that total system RAM usage is always strictly 64 KiB.
- **`try-with-resources`** ensures both read and write streams are closed if `read()` or `write()` throws `IOException`. Check disk capacity and directory write permissions before deploying code to production.
- **`finally`** calls `blob.free()` after the streams finish, even while propagating an error. `free()` can throw `SQLException`; in systems that must preserve both the data-transfer error and the release error, add logic to record secondary errors via `addSuppressed()`.
- **`Connection` is provided by the caller**, so the method does not close the connection itself. The caller must manage it in `try-with-resources` or via a transaction manager.

Do not store `Blob` and `InputStream` in fields to read after the method returns. Streams tied to a result set, driver, or transaction may no longer be valid at that point.

## 5. When Is `ResultSet.getBinaryStream()` Sufficient?

For some binary columns, an application can read a stream **directly from `ResultSet`** without creating a `Blob` object:

```java
String sql = "SELECT binary_data FROM stored_document WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, documentId);

    try (ResultSet result = statement.executeQuery()) {
        if (!result.next()) {
            throw new SQLException("Document not found");
        }

        InputStream stream = result.getBinaryStream("binary_data");
        if (stream == null) {
            throw new SQLException("binary_data is SQL NULL");
        }

        try (InputStream input = stream;
             OutputStream output = Files.newOutputStream(destination)) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                output.write(buffer, 0, count);
            }
        }
    }
}
```

This example snippet is placed **inside a method** that has variables `connection`, `documentId`, `destination` and declares/handles `SQLException`, `IOException`; the corresponding types from `java.sql`, `java.io`, and `java.nio.file` must be imported.

In this case, there is **no `Blob` object in code on which to call `free()`**. The application must still close the returned stream, result set, statement, and connection in their proper scopes. Reading the stream directly is often simpler when the goal is solely sequential data copying.

**Note on reading timing:** With stream-based getters on `ResultSet`, calling another getter or advancing the row via `next()` can cause the driver to close the open stream; per the JDBC contract, a stream returned from one column may be implicitly closed when reading another column's value. **Finish reading and close the current row's stream before accessing another column or moving to the next row** if you want to avoid driver-dependent behavior.

## 6. Writing a Large File to a BLOB Column Using `setBinaryStream()`

There is no need to create a `byte[]` via `Files.readAllBytes()` when a file may be very large. `PreparedStatement.setBinaryStream()` lets the driver read data from a stream while executing the statement:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class BlobImporter {
    private BlobImporter() {}

    public static int insert(
            Connection connection, long documentId, Path source)
            throws SQLException, IOException {

        String sql =
                "INSERT INTO stored_document (id, binary_data) VALUES (?, ?)";
        long length = Files.size(source);

        try (InputStream input = Files.newInputStream(source);
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, documentId);
            statement.setBinaryStream(2, input, length);
            return statement.executeUpdate();
        }
    }
}
```

**It is critical to keep `input` open until after `executeUpdate()`.** Some drivers only consume the stream during execution. If you close the stream immediately after `setBinaryStream()` but before `executeUpdate()`, data transfer can fail.

In the example, `Files.size(source)` returns the file's **byte count** at metadata-read time. The file must remain stable while sending so the length value matches the actual data. There is an overload `setBinaryStream(index, input)` without passing length; whether it works and how large sizes are handled can depend on the driver. Do not assume the driver automatically closes streams created by the application; use `try-with-resources`.

Closing the stream **does not mean commit**: with `autoCommit=false`, the caller must still `commit()` or `rollback()` the transaction. If the write fails, handle the transaction per application policy; do not merely close the stream and treat the data as saved successfully.

## 7. Handling CLOBs: `Reader` and `Writer` Instead of Byte Streams

For large text data, `Clob.getCharacterStream()` returns a `Reader` to read **characters**. Use a `Writer` to write text to a file in the desired encoding. Avoid converting bytes into strings using the machine's default charset.

Example exporting a `CLOB` to a UTF-8 file:

```java
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Clob;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ClobExporter {
    private ClobExporter() {}

    public static void exportText(
            Connection connection, long documentId, Path destination)
            throws SQLException, IOException {

        String sql = "SELECT text_data FROM stored_document WHERE id = ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, documentId);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    throw new SQLException("Document not found");
                }

                Clob clob = result.getClob("text_data");
                if (clob == null) {
                    throw new SQLException("text_data is SQL NULL");
                }

                try {
                    try (Reader input = clob.getCharacterStream();
                         Writer output = Files.newBufferedWriter(
                                 destination, StandardCharsets.UTF_8)) {

                        char[] buffer = new char[8192];
                        int count;
                        while ((count = input.read(buffer)) != -1) {
                            output.write(buffer, 0, count);
                        }
                    }
                } finally {
                    clob.free();
                }
            }
        }
    }
}
```

The streams are closed **before** `clob.free()`. `StandardCharsets.UTF_8` determines how the **destination file** is encoded; the DBMS/driver is responsible for mapping the character type from CLOB to Java characters.

For supported character columns, you can also use `ResultSet.getCharacterStream("text_data")` directly and close only `Reader`, `Writer`, `ResultSet`, and `Statement`. When using `NClob`, you can use `getNClob()` and `free()` by the same principle, provided the DBMS and driver support that data type.

### Writing large text with `setCharacterStream()`

```java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.PreparedStatement;

try (Reader input = Files.newBufferedReader(source, StandardCharsets.UTF_8);
     PreparedStatement statement = connection.prepareStatement(
             "UPDATE stored_document SET text_data = ? WHERE id = ?")) {

    statement.setCharacterStream(1, input);
    statement.setLong(2, documentId);
    statement.executeUpdate();
}
```

In the snippet above, `source` is a `Path` to a UTF-8 file, `documentId` is a `long`, and `connection` is an existing `Connection`; the code sits inside a method handling `IOException` and `SQLException`. The stream stays open until `executeUpdate()` completes.

**Do not take `Files.size(source)` and assume it is the character count to pass to the `setCharacterStream(index, reader, length)` overload.** `Files.size()` counts **bytes**, whereas `Reader` and the `length` parameter of `setCharacterStream` operate in **Java characters**. In UTF-8, many Vietnamese characters take more than one byte. If you do not know the exact character count and driver support, the overload without length is more appropriate.

## 8. Application-Created LOBs: `createBlob()` and `createClob()`

Sometimes an application wants to create a LOB object before binding it to a `PreparedStatement`:

```java
import java.sql.Blob;
import java.sql.PreparedStatement;

Blob blob = connection.createBlob();
try {
    blob.setBytes(1, "small example".getBytes(
            java.nio.charset.StandardCharsets.UTF_8));

    try (PreparedStatement statement = connection.prepareStatement(
            "UPDATE stored_document SET binary_data = ? WHERE id = ?")) {
        statement.setBlob(1, blob);
        statement.setLong(2, documentId);
        statement.executeUpdate();
    }
} finally {
    blob.free();
}
```

`connection.createBlob()` and `connection.createClob()` are standard JDBC methods, but drivers may restrict or not support them. The example uses a small string to illustrate `setBytes()`; for large files, `setBinaryStream()` typically avoids creating a copy of the data in the application heap.

If using `blob.setBinaryStream(1)` to write to a created LOB, you must close the write stream after sending all data and before calling `free()`. Similarly, `clob.setCharacterStream(1)` returns a `Writer` that must be closed. Driver documentation explains storage details, data synchronization, and limits of created LOBs.

**Common point:** whether a LOB comes from `ResultSet.getBlob()` or `Connection.createBlob()`, if the application owns the object and is done using it, call `free()`. Do not rely on the garbage collector to decide when database resources are released.

## 9. Transactions, Connection Pools, and LOB Locators

Some drivers return a **LOB locator**: a Java object representing the LOB's location/value on the database side, rather than keeping all bytes/characters in memory. Locators may depend on the **connection**, **transaction**, and statement/result set lifecycle.

Important practical rules:

- **Do not return a connection to the pool while a LOB stream is still being read.** `Connection.close()` on a pooled connection typically returns the connection to the pool, which can invalidate streams attached to that connection or disrupt connection reuse.
- **Do not commit or roll back mid-read of a locator without knowing DBMS behavior.** Some DBMSs bind locator validity to the transaction. Finish reading within the appropriate transaction scope.
- **Do not read a LOB after `ResultSet`/`Statement` has closed** unless driver documentation guarantees that usage. The safe approach is to process the LOB completely inside the result set scope.
- **Do not share the same `Blob`, `Clob`, or stream across requests/threads.** Manage one stream per specific unit of work and release immediately when finished.
- **Freeing a LOB does not delete data in the DBMS.** If you need to remove a file stored in a table, execute appropriate SQL within a business transaction.

With PostgreSQL, specifically distinguish **`BYTEA`** (binary value stored directly in the column) from **OID-based large objects**. PostgreSQL JDBC has specific behavior for `getBlob()`/large-object APIs; do not assume a `BYTEA` column can be read via `getBlob()` in all cases. Similarly, how CLOBs are read from `TEXT` or DBMS-specific types must be verified per driver. When you only want the contents of a binary/character column, direct stream getters may be more suitable if supported by the driver.

## 10. Handling Exceptions While Closing Resources

A helpful principle of `try-with-resources` is that Java still tries to close opened resources when the body throws an exception. If both processing and resource closing fail, the closing exception is typically recorded as a **suppressed exception** on the primary error.

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(destination)) {

    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
}
```

This snippet is inside a method handling `IOException`; `source` and `destination` are `Path`s. There is no need to call `input.close()`/`output.close()` manually on both success and error paths.

Because `Blob`/`Clob` are not `AutoCloseable`, calling `free()` in `finally` can still throw a **`SQLException`** separate from read/write errors. In systems requiring full diagnostics, catch the release error separately and attach it to the primary error via `addSuppressed()` or log it appropriately, while ensuring the original error is not swallowed.

Do not place LOB release **only after a successful processing call**:

```java
// Unsafe: if copy() throws IOException, blob.free() is skipped.
copy(blob.getBinaryStream(), destination);
blob.free();
```

Replace it with `try-with-resources` for streams and `finally` for `free()`, as shown in the BLOB export example above.

## 11. Common Mistakes and How to Fix Them

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Closing only `ResultSet`, not closing streams held by application | Streams may hold buffers, descriptors, or driver resources | Close `InputStream`/`Reader` with `try-with-resources` |
| Closing only streams, not calling `Blob.free()`/`Clob.free()` | LOB object may hold unreleased resources | Call `free()` in `finally` |
| Calling `free()` while still reading the stream | Stream may become invalid | Finish reading, close stream, then `free()` |
| Reading LOB after closing connection or returning to pool | Locator/stream may no longer be valid | Read within open connection, transaction, and result set scope |
| Using `getBytes()` or `Files.readAllBytes()` for very large files | Large array allocation, increased memory pressure | Use `getBinaryStream()`/`setBinaryStream()` with a bounded buffer |
| Closing input stream before `executeUpdate()` | Driver may not have consumed data yet, causing write errors or truncation | Keep stream open until statement completes |
| Using byte length as CLOB character length | Character count may be wrong, especially with Unicode | Use the appropriate overload; distinguish bytes/characters |
| Calling another `ResultSet` getter before finishing reading the stream | Stream may be closed or remainder discarded | Read the full stream before accessing another column/row |
| Assuming `free()` deletes the file in the database | Data remains in the table | Execute separate `DELETE`/`UPDATE` when required |
| Ignoring exceptions during release | Hard to detect resource errors; may mask primary error | Track `close()`/`free()` errors and preserve diagnostic info |

## 12. Self-Check

**Question 1.** You read data with `Blob.getBinaryStream()` and already closed `InputStream`. Do you need to call `Blob.free()`?

*Hint:* Yes, if the application owns the `Blob` object and is done using it. Closing the stream and freeing the LOB are two separate operations.

**Question 2.** A 3 GB file is passed into `PreparedStatement.setBinaryStream()`. Can you close `InputStream` right after the `setBinaryStream()` call?

*Hint:* No. The driver may not read the data until `executeUpdate()`/`execute()` finishes running. Keep the stream open for the entire execution.

**Question 3.** Why should you not read a `Blob` after returning `Connection` to the connection pool?

*Hint:* A LOB locator may depend on the connection and transaction. The connection may already be leased to other work by the pool; reading further may fail or be unsafe.

**Question 4.** If using `ResultSet.getBinaryStream()` directly, do you need to call `Blob.free()`?

*Hint:* There is no `Blob` object on which to call `free()`. However, you still must close the stream, result set, statement, and connection in their proper scopes.

**Question 5.** Can you use `Files.size(textFile)` as `length` for `setCharacterStream()`?

*Hint:* Do not assume that. `Files.size()` returns bytes, whereas `Reader` reads characters; in UTF-8 many characters take multiple bytes.

## Key Takeaways

In JDBC, LOB resource lifecycles must be handled **in order and by ownership**: obtain `ResultSet` -> read `Blob`/`Clob` or stream -> process all data -> close stream -> `free()` LOB object (if present) -> close result set/statement -> close or return connection. Use `try-with-resources` for streams and `AutoCloseable` JDBC resources; use `finally` for `Blob.free()`/`Clob.free()`. For large data, prefer sequential streaming instead of loading everything into memory; for LOB locators, always verify specific connection, transaction, and driver requirements.
