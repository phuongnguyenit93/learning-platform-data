# Using `free()` to Release LOB Resources Appropriately in JDBC

## 1. What Are LOBs and Why Do Resources Need to Be Released?

In **JDBC**, a Java application can store and read large data in a relational database: images, attachments, PDF documents, long text, or XML documents. Such data is commonly called a **LOB** (*Large Object*). JDBC provides the `Blob` (*Binary Large Object*), `Clob` (*Character Large Object*), and `NClob` (*National Character Large Object*) interfaces to work with the respective contents; `SQLXML` is a related API for XML documents.

When obtaining a `Blob` or `Clob` object from a `ResultSet`, never assume Java has copied all the data into RAM. Depending on the driver and DBMS, the object may retain data in memory, buffers, a **locator** pointing to a server-side LOB, or other temporary resources. Those resources can remain alive while the JDBC object is still in use.

Therefore, the question is not just "have `ResultSet` and `Connection` been closed?" but also: **are we done using the LOB, and does calling `free()` release resources earlier and within the right scope?**

| JDBC type | Common data | Streaming read | Release resources |
| --- | --- | --- | --- |
| `java.sql.Blob` | Images, binary data, attachments | `getBinaryStream()` | `blob.free()` |
| `java.sql.Clob` | Long text, document content | `getCharacterStream()` | `clob.free()` |
| `java.sql.NClob` | Unicode text in the DBMS's national type | `getCharacterStream()` | `nclob.free()` (inherits `Clob`) |
| `java.sql.SQLXML` | XML documents in SQL XML type | `getBinaryStream()`, `getCharacterStream()`, or `getSource()` per support | `sqlxml.free()` |

`free()` means **releasing resources associated with the JDBC object**, not deleting data from the table. Nor is it equivalent to `Connection.rollback()` or `Connection.commit()`.

## 2. Distinguishing Three Lifecycle Levels: Stream, LOB, and Connection

Code reading a LOB can simultaneously manage three types of resources:

1. **Stream/reader** to read content (`InputStream` or `Reader`). Closed via `close()` or `try-with-resources`.
2. **LOB object** (`Blob`, `Clob`, `NClob`). Released when no longer needed via `free()`.
3. **Surrounding JDBC resources** (`ResultSet`, `PreparedStatement`, `Connection`). Closed via `try-with-resources`; with pools, `Connection.close()` normally returns the connection to the pool.

```mermaid
flowchart TD
    A[DataSource provides Connection] --> B[PreparedStatement executeQuery]
    B --> C[ResultSet.getBlob / getClob]
    C --> D[LOB.getBinaryStream / getCharacterStream]
    D --> E[Read all data to destination in chunks]
    E --> F[Close stream or Reader]
    F --> G[Call LOB.free]
    G --> H[Close ResultSet and Statement]
    H --> I[Close or return Connection]
```

The typical order is **finish reading and close the stream first, call `free()` next, and only then close `ResultSet` and `Connection`**. Never call `free()` while you still need to read from the stream or use the LOB content. After calling `free()`, the LOB object **is no longer valid for accessing content**; per the JDBC contract, subsequent access methods may throw `SQLException`.

`try-with-resources` applies directly to `InputStream`, `Reader`, `ResultSet`, `Statement`, and `Connection` because those types implement `AutoCloseable`. **`Blob` and `Clob` do not implement `AutoCloseable` in the standard JDBC API**, so you cannot write `try (Blob b = rs.getBlob(1))` as with a stream. Typically you use `try/finally` to guarantee `free()` is called even if copying data throws an error.

## 3. What Does `free()` Do and What Does It Not Guarantee?

`Blob.free()`, `Clob.free()`, and `SQLXML.free()` instruct the driver to release resources it holds for the corresponding object. `NClob` inherits `free()` from `Clob`. During execution, `free()` can throw `SQLException` if releasing fails.

**What you may expect:**

- After finishing reading/writing a LOB, the application can instruct the driver to release resources **earlier** rather than waiting until the object becomes unreachable or the connection closes.
- If the driver uses locators, temporary LOBs, or buffers, timely freeing can reduce pressure on associated resources; exact effectiveness depends on the DBMS/driver.
- In a loop processing many LOBs, each object should be finished and freed before moving to the next object if there is no need to retain it.

**What you must not infer:**

- Calling `blob.free()` **does not execute `DELETE` or `UPDATE`** to erase the BLOB column from a persisted row.
- `free()` **does not commit or rollback a transaction**.
- `free()` **does not necessarily shrink the Java heap immediately**; memory reclamation still involves the garbage collector and how the driver allocates buffers.
- Not all DBMSs **must** use the same LOB mechanism. For binary data stored as regular columns, direct stream-reading APIs may fit better than creating a `Blob`.
- You cannot replace `InputStream.close()` with `Blob.free()` and assume an open stream was handled properly. Both resource types must be managed.

## 4. Complete Example: Streaming BLOB and CLOB, Then Calling `free()`

Assume a logical table `documents` with columns `document_id`, `binary_payload`, and `text_body`. Suitable column types might be `BLOB`/`CLOB` or DBMS equivalents. In PostgreSQL, for instance, `bytea` and the *large object* mechanism using `oid` have different driver contracts; never assume `getBlob()` behaves identically across all column types. The Java example below **requires the driver to support `getBlob()`/`getClob()` on the selected columns**.

The service reads **one** row, transferring data to two caller-supplied destinations without loading the entire LOB into a large `byte[]` or `String`. Read streams and LOB resources are managed explicitly:

```java
import javax.sql.DataSource;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.Reader;
import java.io.Writer;
import java.sql.Blob;
import java.sql.Clob;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;

public final class DocumentExportService {
    private final DataSource dataSource;

    public DocumentExportService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void exportDocument(
            long documentId, OutputStream binaryTarget, Writer textTarget)
            throws SQLException, IOException {
        Objects.requireNonNull(binaryTarget, "binaryTarget");
        Objects.requireNonNull(textTarget, "textTarget");

        String sql =
            "SELECT binary_payload, text_body " +
            "FROM documents WHERE document_id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, documentId);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new SQLException(
                        "Document not found id=" + documentId);
                }

                // Retrieve and free each LOB immediately after finishing with it.
                Blob blob = rows.getBlob("binary_payload");
                if (blob != null) {
                    copyBlobAndFree(blob, binaryTarget);
                }

                Clob clob = rows.getClob("text_body");
                if (clob != null) {
                    copyClobAndFree(clob, textTarget);
                }
            }
        }

        // binaryTarget and textTarget are owned by the caller,
        // so the service DOES NOT close them.
    }

    private static void copyBlobAndFree(Blob blob, OutputStream target)
            throws SQLException, IOException {
        Throwable primary = null;

        try (InputStream source = blob.getBinaryStream()) {
            source.transferTo(target); // Java 9+, copy via stream.
        } catch (SQLException | IOException | RuntimeException | Error failure) {
            primary = failure;
            throw failure;
        } finally {
            try {
                blob.free();
            } catch (SQLException freeFailure) {
                if (primary != null) {
                    primary.addSuppressed(freeFailure);
                } else {
                    throw freeFailure;
                }
            }
        }
    }

    private static void copyClobAndFree(Clob clob, Writer target)
            throws SQLException, IOException {
        Throwable primary = null;

        try (Reader source = clob.getCharacterStream()) {
            source.transferTo(target); // Java 10+, copy characters via stream.
        } catch (SQLException | IOException | RuntimeException | Error failure) {
            primary = failure;
            throw failure;
        } finally {
            try {
                clob.free();
            } catch (SQLException freeFailure) {
                if (primary != null) {
                    primary.addSuppressed(freeFailure);
                } else {
                    throw freeFailure;
                }
            }
        }
    }
}
```

Usage example with two caller-managed file streams:

```java
DocumentExportService service = new DocumentExportService(dataSource);

try (OutputStream binaryFile = java.nio.file.Files.newOutputStream(binaryPath);
     Writer textFile = java.nio.file.Files.newBufferedWriter(
         textPath, java.nio.charset.StandardCharsets.UTF_8)) {
    service.exportDocument(1001L, binaryFile, textFile);
}
```

`binaryPath` and `textPath` in the example are `java.nio.file.Path` objects chosen by the caller. When using user-supplied paths, verify permissions and output directory boundaries to avoid writing outside permitted directories. `exportDocument()` does not close the output destinations because the caller may need to keep writing or check errors upon closing.

### Why does the code call `free()` inside `finally`?

Errors can occur in many places: `getBinaryStream()`, `Reader.read()`, `transferTo()`, `InputStream.close()`, or the destination `Writer`. If `free()` is called only after a successful copy, the LOB object can be left behind when an earlier step throws `IOException` or `SQLException`.

In the example, if copying fails, `primary` holds the **original exception**. If `free()` also fails, the code attaches the cleanup error via `primary.addSuppressed(freeFailure)` and rethrows the original failure. If copying succeeds but `free()` fails, the `SQLException` from `free()` propagates to the caller; that is a resource-release failure that needs to be reported.

The code frees `Blob` before calling `rows.getClob(...)`, avoiding holding both locators concurrently when unnecessary. If multiple LOBs must be acquired together, wrap **each** object in its own `finally` so a failure in one does not skip freeing the others.

## 5. Handling `NULL` and Empty LOBs

There is a business distinction between **SQL `NULL`** and a **0-length LOB**. For nullable columns, `rows.getBlob(...)` or `rows.getClob(...)` can return `null`. In that case **there is no object on which to call `free()`**:

```java
Blob avatar = rows.getBlob("avatar_data");
if (avatar == null) {
    // Column is SQL NULL; no Blob object to release.
} else {
    try {
        long length = avatar.length(); // May be 0 if the LOB is empty.
        System.out.println("BLOB size: " + length);
    } finally {
        avatar.free();
    }
}
```

`length()` returns `long`: do not immediately cast to `int` and allocate an array equal to the LOB size when the file can be huge. `Blob.getBytes(1, (int) blob.length())` can allocate a huge array and even break when data exceeds integer limits. If you simply need to stream data to a file or network, use **`getBinaryStream()`**; for CLOBs, use **`getCharacterStream()`**.

Getters on `ResultSet` have their own `wasNull()` rules. For getters returning **objects**, checking `getBlob(...) == null` or `getClob(...) == null` is usually enough to branch; if implementing a generic mapping protocol, you can check `rows.wasNull()` immediately after the corresponding getter.

## 6. When Should You Call `free()` on Application-Created LOBs?

Besides LOBs read through `ResultSet`, JDBC lets you create temporary LOBs via `Connection.createBlob()` or `Connection.createClob()` when supported by the driver. These may hold memory or database-side resources even before being saved into a table.

Example logic for writing an application-created BLOB:

```java
// connection and input were created prior to this snippet.
Blob temporaryBlob = connection.createBlob();
Throwable primary = null;

try {
    try (OutputStream lobOutput = temporaryBlob.setBinaryStream(1)) {
        input.transferTo(lobOutput);
    }

    try (PreparedStatement statement = connection.prepareStatement(
            "UPDATE documents SET binary_payload = ? WHERE document_id = ?")) {
        statement.setBlob(1, temporaryBlob);
        statement.setLong(2, documentId);
        statement.executeUpdate();
    }
} catch (SQLException | IOException | RuntimeException | Error failure) {
    primary = failure;
    throw failure;
} finally {
    try {
        temporaryBlob.free();
    } catch (SQLException freeFailure) {
        if (primary != null) {
            primary.addSuppressed(freeFailure);
        } else {
            throw freeFailure;
        }
    }
}
```

This snippet is **part** of a business flow where `Connection connection`, `InputStream input`, and `long documentId` were supplied beforehand; add appropriate JDBC/IO imports. `commit()`/`rollback()` responsibility belongs to the transaction-owning layer. Most importantly: call `free()` **only after the statement finishes using `temporaryBlob`**, never before `executeUpdate()`. `free()` does not determine transaction success.

`Connection.createBlob()`, `Blob.setBinaryStream()`, and passing a Blob object as a parameter may be subject to driver limitations. For many large-file upload cases, you **do not need to create a `Blob`** and can pass the stream directly to the statement:

```java
// Alternative: pass the stream directly; no Blob object to call free() on.
try (InputStream input = java.nio.file.Files.newInputStream(sourcePath);
     PreparedStatement statement = connection.prepareStatement(
         "UPDATE documents SET binary_payload = ? WHERE document_id = ?")) {
    statement.setBinaryStream(1, input); // Depends on driver support.
    statement.setLong(2, documentId);
    statement.executeUpdate();          // Keep input open until statement finishes.
}
```

With direct stream passing, **closing the stream** is the main duty; **no `Blob` object is created** to call `free()` on. Never add `createBlob()` merely for the sake of calling `free()` afterward.

## 7. Cases Where Calling `free()` Too Early Causes Errors

### 7.1. Freeing before finishing reading the stream

```java
Blob blob = rows.getBlob("binary_payload");
InputStream stream = blob.getBinaryStream();
blob.free(); // WRONG: content and stream may no longer be usable.
stream.transferTo(target);
stream.close();
```

This is an **intentionally wrong** example. The driver may destroy the locator/buffer upon `free()`, causing `transferTo()` to fail or read incomplete data. The fix is closing the stream **after reading completes**, and then calling `free()`.

### 7.2. Freeing before the statement finishes using the LOB

```java
Blob blob = connection.createBlob();
// ... write content into blob ...
statement.setBlob(1, blob);
blob.free();            // WRONG: statement has not executed yet.
statement.executeUpdate();
```

Binding a `Blob` onto `PreparedStatement` does not guarantee the driver has already read and sent all content to the database. Never free the object while the statement may still need it. Free the temporary LOB only after `executeUpdate()` and once you are done using the statement.

### 7.3. Returning a LOB object outside the connection-ownership scope

```java
Blob loadBlob(DataSource source) throws SQLException {
    try (Connection connection = source.getConnection();
         PreparedStatement ps = connection.prepareStatement(
             "SELECT binary_payload FROM documents WHERE document_id = 1");
         ResultSet rs = ps.executeQuery()) {
        if (!rs.next()) {
            return null;
        }
        return rs.getBlob(1); // Dangerous: connection/ResultSet are about to close.
    }
}
```

This is also a **pattern to avoid**: `Blob` may be a locator tied to the connection or transaction, so using it outside `try-with-resources` can fail. The solution is **reading/transferring content while the connection remains open**, or defining a streaming API accepting a callback to process immediately within that scope.

## 8. LOBs, Transactions, and Connection Pools

Some DBMSs tie a LOB locator's validity to the transaction or connection that allocated it. Therefore, when `commit()`, `rollback()`, and `Connection.close()` are called can affect whether a `Blob`/`Clob` remains readable even though Java still holds a reference to the object.

| Timing | Recommended handling |
| --- | --- |
| Right after receiving LOB from `ResultSet` | Read data while `ResultSet` and `Connection` remain valid. |
| While reading the stream | Keep LOB alive; do not call `free()` before reading completes. |
| After reading and closing the stream | Call `free()` if a LOB object exists and is no longer needed. |
| Before `commit`/`rollback` | If the LOB is no longer needed, finish and free it; avoid leaving active locators around. |
| After connection is returned to pool | Do not retain and reuse a locator from a prior request. |
| On LOB read/write error | Preserve the primary error, clean up stream and `free()` in `finally`; roll back if business transaction requires. |

**Clearly distinguish two operations:** `free()` releases resources of the **LOB object**; `rollback()` undoes changes in the **transaction**. A BLOB read error does not automatically make the DBMS roll back the whole transaction, and calling `free()` cannot repair a failed transaction. If business logic uses manual transactions (`connection.setAutoCommit(false)`), transaction boundaries still require explicit `commit()`/`rollback()`.

With pooled connections, `connection.close()` usually only returns the connection to the pool. Thus, when processing thousands of LOB objects in one request, freeing each LOB right after use can reduce resource retention time compared to holding all objects until the end of the request. Still, measurable impact depends on the driver: some implementations do not allocate independent locators/resources and `free()` may make little memory difference.

## 9. `NClob` and `SQLXML`: Applying the Same Lifecycle Thinking

`NClob` extends `Clob`, so it also has `free()`. If supported by the driver/DBMS for the target column, applications can use `ResultSet.getNClob()` and `NClob.getCharacterStream()`:

```java
NClob localizedText = rows.getNClob("localized_text");
if (localizedText != null) {
    try (Reader reader = localizedText.getCharacterStream()) {
        reader.transferTo(targetWriter);
    } finally {
        localizedText.free();
    }
}
```

`SQLXML` is a separate interface, **not a subtype of `Blob` or `Clob`**, yet it also defines `free()`. When reading XML, ensure the `Stream`/`Source` has been completely consumed before freeing the `SQLXML` object. In applications parsing XML, also configure the parser securely—for example, restricting external entities to prevent XXE; `SQLXML.free()` does not solve XML parsing security issues.

```java
SQLXML sqlxml = rows.getSQLXML("xml_body");
if (sqlxml != null) {
    try (Reader reader = sqlxml.getCharacterStream()) {
        reader.transferTo(targetWriter);
    } finally {
        sqlxml.free();
    }
}
```

Both snippets above illustrate the normal lifecycle. When preserving the original cause if **reading fails and `free()` fails** simultaneously is required, use the `primary` + `addSuppressed()` pattern from Section 4 instead of a plain `finally` where a cleanup exception masks the original error. `SQLXML`, `NClob`, and getter/setter overloads may not be supported on every driver; verify actual capabilities and handle `SQLException` appropriately.

## 10. Common Pitfalls and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Failing to call `free()` after finishing with a large LOB | Locators/buffers may stay retained depending on driver. | Call `free()` in `finally` after closing the stream. |
| Calling `free()` before reading or before `executeUpdate()` finishes | Stream/LOB may become invalid or statement fails to read data. | Release only after the last use. |
| Calling only `free()` without closing `InputStream` or `Reader` | Stream holds resources and may not finish reading cleanly. | Use `try-with-resources` for the stream before `free()`. |
| Trying to write `try (Blob blob = ...)` | Does not compile because `Blob` is not `AutoCloseable`. | Use `try/finally`, or an application-designed `AutoCloseable` adapter. |
| Ignoring SQL `NULL` and always calling `free()` | Throws `NullPointerException` when the column has no LOB. | Check whether the getter returned `null` before use. |
| Calling `getBytes()` with the full size of a large BLOB | Heap pressure; may overflow `int` bounds. | Read incrementally via `getBinaryStream()`. |
| `free()` throws and masks the main read exception | Hard to diagnose the real cause. | Keep the primary error and attach cleanup failures via `addSuppressed()`. |
| Returning `Blob` after closing connection | Locator may no longer be valid. | Process/stream within the scope of an open connection. |
| Thinking `free()` means `DELETE` or rollback | Data can still exist in the database. | Use dedicated SQL DML/transactions per business requirements. |
| Assuming BLOB/CLOB work identically on every DBMS | Getter errors or unexpected resource semantics. | Test the actual driver, column types, and transactions. |

## 11. Testing and Measuring the Effect of Freeing LOBs

To evaluate whether `free()` helps, test with the **exact driver/DBMS and expected data sizes**. Sample test matrix:

| Scenario | Expected verification |
| --- | --- |
| Non-empty `Blob` and `Clob` | Copy exact bytes/characters; close stream then call `free()`. |
| LOB column is SQL `NULL` | Do not open a stream or call `free()` on `null`. |
| Empty LOB | May observe `length() == 0`; do not automatically treat as SQL `NULL`. |
| Stream throws `IOException` midway | Attempted to free LOB; caller receives original exception. |
| `Blob.free()` throws `SQLException` while read also failed | Read failure is primary, cleanup failure is in `getSuppressed()`. |
| `Blob.free()` throws after successful read | Caller sees release failure via `SQLException`. |
| Reading many LOBs sequentially | No retained references to old LOBs/streams; monitor heap and server resources if DBMS provides tools. |
| Switching from LOB objects to direct streams from `ResultSet` | Compare correctness and resource usage on target driver. |
| `commit()` or closing `ResultSet` while locator is in use | Test in a staging/test environment to understand DBMS-enforced lifecycle limits. |

Measure **memory usage**, latency, active connections, locator/temp-LOB counts, or server-side resources (if exposed by the DBMS) before and after repeated reads. Do not rely on a single heap snapshot to conclude `free()` helps or does nothing: GC, driver buffering, and pools all affect measurements. Verify correctness first, then evaluate performance.

For very large data, pay special attention to **backpressure** when streaming over the network, allowed size limits, timeouts, and aborting work if the client disconnects. An `IOException` writing to a destination does not mean the DBMS deleted the LOB; stream/LOB cleanup must still run, while transaction handling belongs to the business-management layer.

## 12. Practical Rules to Remember

In JDBC, `Blob`, `Clob`, and `NClob` can represent large resources residing in Java or on the DBMS. **Calling `free()` when a LOB object is no longer needed** explicitly asks the driver to release resources; this is especially helpful when processing many LOBs or while a connection stays open. Always finish reading/writing, **close the stream first**, then call `free()`, and finally close surrounding JDBC resources. On failure, preserve the primary cause and attach release errors to `getSuppressed()`. Never confuse `free()` with deleting data or rolling back, and never call `free()` for direct streams where no LOB object exists. Actual effectiveness must be verified against your application's driver, DBMS, column types, and transaction scope.
