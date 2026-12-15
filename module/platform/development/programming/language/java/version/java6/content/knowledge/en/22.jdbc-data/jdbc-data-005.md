# JDBC Data: Reading and Writing LOBs via Streams and Releasing with free

## Learning objectives

**LOB (Large Object)** in JDBC is how applications work with large data stored in database columns, primarily **BLOB** (binary large object), **CLOB** (character large object), and **NCLOB** (national character large object). Instead of loading an entire image, document, or multi-MB/GB text block into a **`byte[]`** or **`String`**, JDBC provides **`InputStream`, `OutputStream`, `Reader`, and `Writer`** to transfer data incrementally. When an API returns a **`Blob`/`Clob`/`NClob`** object, the application must also manage **driver-side locator/memory resources** with **`free()`** when no longer needed.

The topic of this lesson is **"Reading and writing LOBs via streams and releasing with free"**, part of the **JDBC data** group. After this lesson, you will be able to:

1. Distinguish **`Blob`**, **`Clob`**, **`NClob`**, byte streams, character streams, and the related JDBC methods.
2. Read a BLOB using **`Blob.getBinaryStream()`** or **`ResultSet.getBinaryStream(...)`**; read a CLOB using **`Clob.getCharacterStream()`** or **`ResultSet.getCharacterStream(...)`** without calling `getBytes`/`getSubString` on huge data.
3. Write into LOB columns using **`PreparedStatement.setBlob(..., InputStream)`**, **`setClob(..., Reader)`**, overloads taking **`length`**, and stream variants if supported by the driver.
4. Use **`Connection.createBlob/createClob`** with **`Blob.setBinaryStream(1)`** and **`Clob.setCharacterStream(1)`** when client/driver-side LOB objects are needed, and recognize when that approach is unnecessary.
5. Manage the proper order: **open stream → read/write → close stream → call `free()` → close ResultSet/Statement/Connection**.
6. Understand that **`free()` does not delete data already saved in the database**, and after `free` the LOB object is no longer valid.
7. Distinguish **byte count** from **character count**, and handle Vietnamese Unicode with the right stream type and encoding.
8. Spot production failures: locators becoming invalid after transactions, resource leaks, OOM from materialization, wrong length, drivers not supporting stream overloads, or cleanup masking the original error.
9. Run a complete **Java 17+** program using `SerialBlob`/`SerialClob` to verify sequential reads, checksums, Unicode, and `free()` without needing a real database; understand the test's limitations.
10. Design integration tests on a real JDBC driver/server to validate streaming, transactions, memory, performance, and cleanup.

**Scope:** Uses only currently supported JDBC APIs and knowledge. The main example was compiled on **OpenJDK 24.0.2** with **`javac --release 17`** and ran successfully. Snippets describing database drivers are clearly marked as **snippets requiring a real Connection**, without fabricating specific DB results.

## 1. What is a LOB?

A documents table might have an illustrative SQL structure:

~~~sql
CREATE TABLE documents (
    id BIGINT PRIMARY KEY,
    payload BLOB,
    body CLOB
);
~~~

DDL syntax, BLOB/CLOB support, and size limits differ across DBMSs; the snippet above only describes a data model to explain the examples and **is not SQL guaranteed to run on every database**.

- **BLOB**: **binary** data. Suitable for images, PDFs, ZIPs, encrypted blobs, or binary payloads with defined semantics.
- **CLOB**: **character** data, such as long Unicode text content. JDBC uses **`Reader`/`Writer`** so applications work with characters.
- **NCLOB**: character large object data belonging to the **national character set** on DBMSs that make this distinction. The Java interface **`NClob`** extends **`Clob`**; support depends on the driver/database.

Comparison:

| Characteristic | BLOB | CLOB | NCLOB |
| --- | --- | --- | --- |
| SQL type | BLOB | CLOB | NCLOB |
| Java interface | java.sql.Blob | java.sql.Clob | java.sql.NClob |
| Stream reading | **InputStream** | **Reader** | **Reader** |
| Writing via PreparedStatement | setBlob | setClob | setNClob |
| Reading via ResultSet | getBlob | getClob | getNClob |
| Primary data | Bytes | Characters | Characters in national charset |
| Resource to release | Blob.free() | Clob.free() | NClob.free() via Clob |
| Logical length | **Bytes** | **Characters** | **Characters** |

**Do not use Blob for every piece of content just because it is "large".** For Vietnamese text, if the schema has an appropriate CLOB, the `Reader` API avoids guessing the encoding of SQL character data. Conversely, when needing to preserve **byte-for-byte** a file or signed document, BLOB is the clearer choice.

### 1.1. A LOB can be a locator rather than all data

According to JDBC Javadoc, drivers can often represent `Blob`/`Clob` via a **locator**: a logical pointer to the LOB in the database instead of downloading the entire content onto the Java heap immediately.

~~~text
ResultSet.getBlob("payload")
            │
            ▼
     Blob object / locator
            │
      getBinaryStream()
            │
            ▼
    [chunks of bytes] ──> OutputStream
            │
           free()
            │
            ▼
      driver/server resources released
~~~

A locator may require a live connection/transaction to read data. **Do not keep Blob/Clob/streams after the transaction ends or the connection/result set closes and assume they remain accessible.** JDBC documentation specifies that locator-based LOB objects are valid within the transaction in which they were created; exact implementation, buffering, and post-commit readability depend on the driver.

### 1.2. A stream API does not guarantee true server streaming

Using **`getBinaryStream`** or **`setBlob(InputStream)`** in the application does not automatically guarantee the driver will keep constant RAM usage and stream small chunks directly over the network. A driver may buffer part/all of the value, create a temporary LOB, or use a proprietary protocol.

What the application controls:

- Do not proactively call **`readAllBytes()`** or put everything into a **`byte[]`** unnecessarily.
- Keep the stream open long enough for the driver to consume it.
- Use a finite buffer when copying manually.
- Close the stream and free the LOB.
- Benchmark/integration-test with the **real driver + DBMS + server config** to verify memory/throughput/cancellation behavior.

## 2. APIs for reading LOBs via streams

### 2.1. BLOB from ResultSet

When a SQL query returns a BLOB **`payload`** column:

~~~java
// Illustrative code snippet when ResultSet rs is positioned on a valid row.
Blob blob = rs.getBlob("payload");
if (blob != null) {
    try {
        try (InputStream in = blob.getBinaryStream()) {
            // Read binary data in chunks into a sink.
        }
    } finally {
        blob.free();
    }
}
~~~

**`getBlob`** may return **`null`** if the SQL value is NULL. Check before opening a stream or calling `free`.

**`Blob.getBinaryStream()`** returns a **`java.io.InputStream`** containing bytes. Read using **`InputStream.read(byte[])`** or **`transferTo(...)`** in Java 17+, avoiding pulling the entire value onto the heap if it is very large.

### 2.2. CLOB from ResultSet

~~~java
// Illustrative code snippet when ResultSet rs is positioned on a valid row.
Clob clob = rs.getClob("body");
if (clob != null) {
    try {
        try (Reader reader = clob.getCharacterStream()) {
            // Read Unicode characters incrementally.
        }
    } finally {
        clob.free();
    }
}
~~~

**`Clob.getCharacterStream()`** returns a **`Reader`**, not an `InputStream`. The JDBC driver is responsible for converting the SQL character representation into characters provided by the Java `Reader`; the caller should not insert bytes/UTF-8 in between if only text processing is needed.

### 2.3. Getting streams directly from ResultSet

Besides `Blob`/`Clob` objects, JDBC also has:

~~~java
// Illustrative snippet, not a standalone file.
try (InputStream bytes = rs.getBinaryStream("payload")) {
    if (bytes != null) {
        bytes.transferTo(binaryOutput);
    }
}

try (Reader chars = rs.getCharacterStream("body")) {
    if (chars != null) {
        chars.transferTo(characterWriter);
    }
}
~~~

This approach **does not create a `Blob`/`Clob` object in code**, so there is no `Blob`/`Clob` variable on which to call `free()`. You **still must close the `InputStream`/`Reader`** and keep the `ResultSet`/`Connection` valid while reading. Check the driver's contract on column types and `ResultSet` streaming; some drivers manage streams per current row and may close the stream when moving the cursor or reading another column.

**Do not call `ResultSet.next()` before finishing reading the current row's stream.** When two LOB columns are needed, completely read each stream while the `ResultSet` is on that row. Do not call `getBytes`/`getString` on an entire LOB just to check whether it has data.

### 2.4. Reading part of a LOB

JDBC provides the overloads:

~~~java
InputStream partOfBlob = blob.getBinaryStream(longPosition, longLength);
Reader partOfClob = clob.getCharacterStream(longPosition, longLength);
~~~

**Position starts at 1**, not 0, and **length** is non-negative. For BLOB, length is measured in **bytes**; for CLOB, in **characters**. Do not manually treat a UTF-8 file byte offset as a CLOB character offset and expect it to match.

Partial methods may throw **`SQLFeatureNotSupportedException`** on drivers that do not support them. Always validate parts and bounds, and do not cast a large LOB length down to `int` unnecessarily.

## 3. Writing to LOBs via PreparedStatement

### 3.1. Writing a BLOB with InputStream

Assume a `documents(id, payload, body)` table exists matching the database schema:

~~~java
// Illustrative snippet with existing Connection conn, Path file, and long id.
try (InputStream input = Files.newInputStream(file);
     PreparedStatement ps = conn.prepareStatement(
             "INSERT INTO documents(id, payload) VALUES (?, ?)")) {
    ps.setLong(1, id);
    ps.setBlob(2, input, Files.size(file));
    ps.executeUpdate();
}
~~~

**`setBlob(parameterIndex, InputStream, long length)`** explicitly indicates the parameter should be sent as SQL **BLOB**, with **`length` in bytes**. The `InputStream` may be read by the driver during **`executeUpdate()`**, not necessarily when `setBlob` is called. Therefore, **keep `input` open until execution finishes**.

Do not place `InputStream` inside a `try-with-resources` block that ends **before** `ps.executeUpdate()`. If the driver reads lazily, binding earlier only saves the stream reference; closing the stream too early causes missing data or errors.

### 3.2. Writing a CLOB with Reader

For a UTF-8 text file:

~~~java
// Illustrative snippet with Connection conn, Path textFile, and long id.
try (Reader reader =
             Files.newBufferedReader(textFile, StandardCharsets.UTF_8);
     PreparedStatement ps = conn.prepareStatement(
             "INSERT INTO documents(id, body) VALUES (?, ?)")) {
    ps.setLong(1, id);
    ps.setClob(2, reader);
    ps.executeUpdate();
}
~~~

**`setClob(parameterIndex, Reader)`** informs the driver that the parameter is SQL **CLOB**. The lengthless overload avoids having to count all characters beforehand; actual efficiency depends on the driver. **The input file is opened as UTF-8** because that is the external file's encoding; once inside the `Reader`, data consists of characters and the driver handles conversion to SQL CLOB.

If the driver supports/prefers the length overload, use **`setClob(index, reader, longCharacterLength)`** with the number of **characters**, not **`Files.size(textFile)`** (bytes). UTF-8 files with Vietnamese diacritics usually have a byte size different from the character count.

### 3.3. Length and lengthless overloads

| API | Content transmitted | Length required? |
| --- | --- | --- |
| **setBlob(i, InputStream, long)** | BLOB bytes | Yes, length in bytes |
| **setBlob(i, InputStream)** | BLOB bytes | No |
| **setClob(i, Reader, long)** | CLOB characters | Yes, length in characters |
| **setClob(i, Reader)** | CLOB characters | No |
| **setNClob(i, Reader, long)** | NCLOB characters | Yes |
| **setNClob(i, Reader)** | NCLOB characters | No |
| **setBinaryStream(i, InputStream, long)** | Binary stream param | Yes; driver decides/converts per SQL parameter type |
| **setCharacterStream(i, Reader, long)** | Character stream param | Yes; driver decides/converts per SQL parameter type |

JDBC docs note that **`setBlob`/`setClob`** can reduce ambiguity compared to `setBinaryStream`/`setCharacterStream` when the driver needs to know to send **BLOB/CLOB** instead of **LONGVARBINARY/LONGVARCHAR**. When the schema is BLOB/CLOB, the correspondingly named overload usually expresses intent more clearly.

Length overloads have a contract on the byte/character count. With **`setBlob(i, input, length)`**, if the stream does not supply the exact number of bytes, the driver may throw `SQLException` at execution. With **`setClob(i, reader, length)`**, if the `Reader` does not have the exact number of declared characters, execution may also error. **Do not pass -1 as "unknown length"** to an overload requiring a non-negative length; use the lengthless overload if appropriate.

### 3.4. Do not close the stream before executeBatch

If you bind a stream, call **`addBatch()`**, and only later call **`executeBatch()`**, the driver may wait until `executeBatch` to read the data. Do not reuse a closed/consumed stream across multiple batch entries without verifying driver behavior. If a batch is very large, explicitly manage resources/throughput and test with a real driver.

### 3.5. Writing SQL NULL

A LOB column can be **NULL**, which differs from a 0-byte BLOB or 0-character CLOB. When needing to write NULL per schema:

~~~java
ps.setNull(2, java.sql.Types.BLOB);
ps.setNull(3, java.sql.Types.CLOB);
~~~

This is an illustrative snippet on a `PreparedStatement` with valid parameter indices. Do not pass a null `InputStream` without understanding overload/driver semantics; explicit `setNull` makes intent clear.

## 4. When to use createBlob/createClob and object write streams?

Besides binding `InputStream`/`Reader` directly, JDBC can create LOB objects via `Connection`:

~~~java
Blob blob = conn.createBlob();
Clob clob = conn.createClob();
~~~

Then:

~~~java
try {
    try (OutputStream out = blob.setBinaryStream(1L);
         InputStream in = Files.newInputStream(binaryFile)) {
        in.transferTo(out);
    }

    try (Writer out = clob.setCharacterStream(1L);
         Reader in = Files.newBufferedReader(
                 textFile, StandardCharsets.UTF_8)) {
        in.transferTo(out);
    }

    try (PreparedStatement ps = conn.prepareStatement(
            "INSERT INTO documents(id, payload, body) VALUES (?, ?, ?)")) {
        ps.setLong(1, id);
        ps.setBlob(2, blob);
        ps.setClob(3, clob);
        ps.executeUpdate();
    }
} finally {
    try {
        blob.free();
    } finally {
        clob.free();
    }
}
~~~

**This is a snippet requiring a real `Connection`, `id`, `binaryFile`, and `textFile`**, not a standalone runnable program. Declarations/imports must exist in the calling scope.

**Why position=1L?** Methods such as `Blob.setBinaryStream(pos)` and `Clob.setCharacterStream(pos)` use **1-based starting positions**. On a newly created empty LOB, writing from position 1 is the simplest approach.

**Important order:**

1. Create the LOB objects.
2. Open the write stream on the LOB and copy the data.
3. Close the `OutputStream`/`Writer` to finish writing.
4. Bind `Blob`/`Clob` to `PreparedStatement` and **execute** while the objects are still valid.
5. Close the statement.
6. **`free()`** both `Blob` and `Clob` even if an error occurs.

This approach fits when the driver requires LOB objects or your API needs to edit via `Blob`/`Clob`. However, **there is no guarantee `createBlob`/`createClob` will stream directly**; the driver may allocate a temporary LOB, buffer content, or only support partial functionality. For simple file/reader writes, **`setBlob(InputStream)`/`setClob(Reader)`** usually involves fewer steps and is easier to manage.

**Watch out for cleanup when a LOB creation call fails.** The illustrative snippet initializes both outside the `try`; production code should ensure an already created `Blob` is still freed if `createClob` fails, and preserve the primary exception if a `free()` also fails. See the error handling section.

### 4.1. Do not modify a LOB after free

~~~java
blob.free();
// blob.length(), blob.getBytes(...), blob.getBinaryStream() are no longer valid.
~~~

After **`free()`**, JDBC specifies that other methods on the `Blob`/`Clob` object will throw `SQLException`. Calling **`free()`** a second time does nothing; `free` is idempotent per contract.

**`free()` does not run DELETE and does not erase values already INSERTed/UPDATEd in the database column.** It releases the resources held by the Java/driver object; database data only changes according to executed SQL and transactions.

### 4.2. JDK versions and AutoCloseable

An API difference worth stating explicitly when writing code with **`--release 17`**:

- In **Java SE 17**, the **`Blob`** and **`Clob`** interfaces have **`free()`**, but **do not yet extend `AutoCloseable`**. Thus code like **`try (Blob b = ...)`** **will not compile with `--release 17`**. Call **`free()` in `finally`** as in the main example.
- In **Java SE 26**, the **`Blob`** and **`Clob`** documentation declares **`extends AutoCloseable`** with a default **`close()`** that frees the LOB. When targeting a compatible newer runtime/API, direct try-with-resources for LOBs is a supported option.
- Even in the new API, **`free()` still exists and remains valid**. Code using explicit `free()` can preserve Java 17+ compatibility and clearly express resource lifecycles.

Do not copy a try-with-resources `Blob`/`Clob` example from newer JDK docs and compile with `--release 17`, thinking the compiler error is a driver issue.

## 5. Reading LOBs to disk with a real Connection

With the `documents` table and a proper driver, the following two methods are provided in the complete Java code in section 6:

~~~java
// Snippet: Connection conn opened by application; output Paths provided by caller.
try (PreparedStatement ps = conn.prepareStatement(
        "SELECT payload, body FROM documents WHERE id = ?")) {
    ps.setLong(1, id);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            Blob blob = rs.getBlob("payload");
            if (blob != null) {
                try {
                    try (InputStream in = blob.getBinaryStream();
                         OutputStream out = Files.newOutputStream(binaryOut)) {
                        in.transferTo(out);
                    }
                } finally {
                    blob.free();
                }
            }

            Clob clob = rs.getClob("body");
            if (clob != null) {
                try {
                    try (Reader in = clob.getCharacterStream();
                         Writer out = Files.newBufferedWriter(
                                 textOut, StandardCharsets.UTF_8)) {
                        in.transferTo(out);
                    }
                } finally {
                    clob.free();
                }
            }
        }
    }
}
~~~

**The code above keeps `ResultSet` and `Connection` valid throughout the use of `Blob`/`Clob` streams.** The binary output file is created via `OutputStream`; the text output is created via a UTF-8 `Writer`. **`Reader.transferTo(Writer)`** and **`InputStream.transferTo(OutputStream)`** exist in Java 17, so the example compiles with `--release 17`.

In production systems, control **output paths, write permissions, file atomicity**, and clean up partial files if streaming fails mid-way. Do not let users pass arbitrary paths to the server and overwrite files outside permitted scopes.

### 5.1. SQL NULL and output files

If a column's value is SQL NULL, **`getBlob`/`getClob`** returns null. The example above will **not create the corresponding file**. This is an illustrative policy; a product must define whether NULL means "no file", "empty file", or a data error case. **Do not automatically equate NULL with an empty BLOB/CLOB.**

### 5.2. Ending the transaction at the right time

If the `Connection` is inside a transaction, avoid calling **`commit`/`rollback`** or closing the `Connection` before completing all reads from the locator, unless explicitly documented as supported by the driver. JDBC specifies that LOB locators are normally valid within the transaction in which they were created.

To be safe and easy to verify:

~~~text
open Connection / transaction
      │
      ▼
execute SELECT → ResultSet row
      │
      ▼
get Blob / Clob
      │
      ▼
read all needed stream bytes/chars
      │
      ▼
close stream
      │
      ▼
free Blob / Clob
      │
      ▼
close ResultSet / Statement
      │
      ▼
commit/rollback/close Connection per transaction ownership
~~~

If the caller owns the transaction, a LOB-reading helper **does not commit automatically**; it simply returns after finishing its work. Do not close the `Connection` inside a helper if the `Connection` is managed by the caller/pool.

### 5.3. Throughput and memory

**`InputStream.transferTo`** copies as a stream without needing to load the entire content into an array in caller code; however, it does not limit data size, has no built-in quota for the target file, and gives no guarantee about driver network buffering.

For large file uploads/downloads, you should:

- Limit size at the API layer.
- Track bytes/chars read and detect quota overruns.
- Handle cancellation, timeouts, network failures, and client disconnects.
- Have a dedicated retry policy; do not blindly retry an already consumed stream.
- Store checksums/lengths when business rules require integrity.
- Benchmark the memory of the JDBC driver and DBMS themselves, not just the Java loop.

## 6. Complete Java 17+ example: reading streams, checksum, and free()

To demonstrate a **genuinely runnable** example without spinning up a server/database, the program uses **`javax.sql.rowset.serial.SerialBlob`/`SerialClob`**. These are standard implementations in the **`java.sql.rowset`** module, created from **`byte[]`/`char[]`** and holding data in RAM. They are suitable for testing **reading APIs and `free`**, though **they are not a backend RAM-saving example for huge LOBs**.

At the same time, the class declares two helpers **`insert(...)`** and **`export(...)`** requiring a real `Connection`. The compiler checks their JDBC signatures, while **`main()` does not call them** since there is no driver/SQL server in the test. Only the `SerialBlob`/`SerialClob` portion is executed.

### 6.1. Single file: LobStreamDemo.java

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.Reader;
import java.io.StringWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Blob;
import java.sql.Clob;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HexFormat;
import javax.sql.rowset.serial.SerialBlob;
import javax.sql.rowset.serial.SerialClob;

public final class LobStreamDemo {
    // A real JDBC driver and a documents(id, payload, body) table
    // are required to execute these two methods.
    static void insert(Connection conn, long id, Path binary, Path utf8Text)
            throws SQLException, IOException {
        try (InputStream bytes = Files.newInputStream(binary);
             Reader chars = Files.newBufferedReader(
                     utf8Text, StandardCharsets.UTF_8);
             PreparedStatement ps = conn.prepareStatement(
                     "INSERT INTO documents(id, payload, body) VALUES (?, ?, ?)")) {
            ps.setLong(1, id);
            ps.setBlob(2, bytes, Files.size(binary));
            ps.setClob(3, chars);
            ps.executeUpdate(); // The streams stay open through execution.
        }
    }

    static boolean export(Connection conn, long id, Path binaryOut,
                          Path textOut) throws SQLException, IOException {
        try (PreparedStatement ps = conn.prepareStatement(
                "SELECT payload, body FROM documents WHERE id = ?")) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return false;
                }
                Blob blob = rs.getBlob("payload");
                if (blob != null) {
                    try {
                        try (InputStream in = blob.getBinaryStream();
                             OutputStream out = Files.newOutputStream(binaryOut)) {
                            in.transferTo(out);
                        }
                    } finally {
                        blob.free();
                    }
                }
                Clob clob = rs.getClob("body");
                if (clob != null) {
                    try {
                        try (Reader in = clob.getCharacterStream();
                             Writer out = Files.newBufferedWriter(
                                     textOut, StandardCharsets.UTF_8)) {
                            in.transferTo(out);
                        }
                    } finally {
                        clob.free();
                    }
                }
                return true;
            }
        }
    }

    // Self-contained test: real JDK SerialBlob/SerialClob objects in RAM.
    // They are not DB-backed or proof that a vendor driver will stream.
    public static void main(String[] args)
            throws SQLException, IOException, NoSuchAlgorithmException {
        byte[] source = new byte[100_003];
        for (int i = 0; i < source.length; i++) {
            source[i] = (byte) (i * 31 + 7);
        }

        Blob blob = new SerialBlob(source);
        long blobLength = blob.length();
        MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
        long bytesRead = 0;
        try {
            try (InputStream in = blob.getBinaryStream()) {
                byte[] buffer = new byte[8192];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    sha256.update(buffer, 0, n);
                    bytesRead += n;
                }
            }
        } finally {
            blob.free();
        }
        System.out.println("blobLength=" + blobLength);
        System.out.println("blobBytesRead=" + bytesRead);
        System.out.println("blobSHA256=" +
                HexFormat.of().formatHex(sha256.digest()));
        boolean blobInvalid = false;
        try {
            blob.length();
        } catch (SQLException expected) {
            blobInvalid = true;
        }
        System.out.println("blobInvalidAfterFree=" + blobInvalid);

        String vietnamese = "Tiếng Việt: ắ, Đặng; emoji 😀";
        Clob clob = new SerialClob(vietnamese.toCharArray());
        long clobLength = clob.length();
        StringWriter sink = new StringWriter();
        long charsRead = 0;
        try {
            try (Reader in = clob.getCharacterStream()) {
                char[] buffer = new char[7];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    sink.write(buffer, 0, n);
                    charsRead += n;
                }
            }
        } finally {
            clob.free();
        }
        System.out.println("clobLength=" + clobLength);
        System.out.println("clobCharsRead=" + charsRead);
        System.out.println("clobRoundTrip=" + vietnamese.equals(sink.toString()));
        boolean clobInvalid = false;
        try {
            clob.length();
        } catch (SQLException expected) {
            clobInvalid = true;
        }
        System.out.println("clobInvalidAfterFree=" + clobInvalid);
    }
}
~~~

### 6.2. Compiling and running

In the directory containing **`LobStreamDemo.java`**, using **JDK 17+**:

~~~bash
javac -encoding UTF-8 --release 17 LobStreamDemo.java
java LobStreamDemo
~~~

On PowerShell, the two commands are the same as above:

~~~powershell
javac -encoding UTF-8 --release 17 LobStreamDemo.java
java LobStreamDemo
~~~

Because **`java.sql.rowset`** is a standard module in the JDK, the example needs no vendor JDBC library dependency. The Java launcher from a full JDK can use this module via classpath code as shown above.

### 6.3. Exact verified stdout

~~~text
blobLength=100003
blobBytesRead=100003
blobSHA256=2a1683cff214df29e77df156a515258190a1bc11526d41cd2b34e72a23b6b7d6
blobInvalidAfterFree=true
clobLength=29
clobCharsRead=29
clobRoundTrip=true
clobInvalidAfterFree=true
~~~

**All 8 output lines verified on OpenJDK 24.0.2** after compiling with **`--release 17`**.

### 6.4. Output explanation

- **`blobLength=100003`**: the test BLOB has 100,003 bytes; the size is intentionally larger than several 8192-byte buffers so the loop reads multiple times.
- **`blobBytesRead=100003`**: the `InputStream.read(...)` loop received all bytes without truncation.
- **`blobSHA256=...`**: verifies a deterministic checksum of the test data. The code uses standard Java 17 **`HexFormat`** and **`MessageDigest`**.
- **`blobInvalidAfterFree=true`**: calling `Blob.length()` after `free()` throws `SQLException` per contract.
- **`clobLength=29`**: the test `SerialClob` was created from a `char[]` of length 29 (containing Vietnamese and an emoji).
- **`clobCharsRead=29`**: the `Reader.read(...)` loop read all characters according to the representation used by the test.
- **`clobRoundTrip=true`**: the read content matches the source **`String`** exactly, including Vietnamese diacritics and emoji.
- **`clobInvalidAfterFree=true`**: `Clob.length()` after `free()` throws `SQLException`.

**Do not infer from this example that DBMS drivers always return the exact same char unit count for the same text, or that `SerialBlob` is how to store large file contents.** Serial classes use RAM and cannot represent driver locators, network streaming, transaction validity, or database charset behavior.

### 6.5. Why use buffers and checksums?

For large BLOBs, create a **moderately sized `byte[]`** (8192 bytes in the demo) to read repeatedly; feed each chunk into **`MessageDigest`**. That way you do not need to allocate a single array equal to the entire file just to verify a checksum.

In the CLOB example, **`StringWriter`** intentionally materializes a **short passage** for easy comparison after reading. **Do not copy this pattern for multi-GB CLOBs**: transfer data to a file `Writer` or a quota-enforced streaming pipeline.

### 6.6. Executing the helpers with a real database

When you have a valid `Connection` and matching schema, the app can call:

~~~java
// Illustrative snippet. Connection conn was opened by the caller.
LobStreamDemo.insert(conn, 42L,
        Path.of("input.dat"), Path.of("article.txt"));

boolean found = LobStreamDemo.export(conn, 42L,
        Path.of("download.dat"), Path.of("article-out.txt"));
~~~

This is an API usage guide, **not an executed result**. The helpers **do not commit or close the `Connection`**, because transaction ownership belongs to the caller. If a row does not exist, `export` returns `false`; if a column is NULL, the helper does not output the corresponding file.

In a real product, validate input files, output paths, transactional commit/rollback rules, and cleanup on I/O/SQL errors.

## 7. Resource closing order and free()

A very common bug is finishing reading and only closing `ResultSet`/`Connection`, while the `Blob`/`Clob` locator is not explicitly freed.

### 7.1. For LOBs from getBlob/getClob

~~~text
Open Connection + transaction
   │
   ├── Open PreparedStatement
   │      └── ResultSet on a row
   │             ├── Blob/Clob object retrieved
   │             │      └── stream opened
   │             │           └── fully consumed
   │             │      └── stream closed
   │             └── call free() on Blob/Clob
   │
   └── close ResultSet and Statement
   │
   └── commit/rollback/close Connection per owner
~~~

**Do not call `free()` before finishing reading.** If holding an `InputStream`/`Reader` backed by the locator, freeing `Blob`/`Clob` too early can invalidate the stream. Also do not pull the locator outside the transaction and access it later.

### 7.2. try-with-resources applies directly to streams

In Java 17:

~~~java
Blob blob = rs.getBlob("payload");
if (blob != null) {
    try {
        try (InputStream in = blob.getBinaryStream()) {
            in.transferTo(out);
        }
    } finally {
        blob.free();
    }
}
~~~

**`InputStream`** implements `AutoCloseable`, so `try-with-resources` releases the stream even if reading fails. **`Blob`** in Java 17 needs an explicit `free()`, unlike Java SE 26 where `Blob`/`Clob` also extend `AutoCloseable`.

### 7.3. What if free() also throws SQLException?

**`free()` can throw `SQLException`** when the driver encounters a resource release error. A `free()` call inside **`finally`** can mask a prior `IOException`/`SQLException` in simple error-handling structures.

In critical production environments, preserve the **primary exception** (usually the first SQL/I/O error) and record cleanup errors as **suppressed exceptions** or report them separately. With multiple LOBs, if freeing `Blob` fails, freeing `Clob` must not be skipped.

One approach is declaring an explicit cleanup helper and managing failures in a scope where the app can decide whether to invalidate a pooled connection. Educational examples favor simple nested `finally` blocks, while production requires full cleanup/observability policies.

### 7.4. free() does not replace stream close()

Do not write:

~~~java
// WRONG example if the app relies on free automatically closing all streams.
// Do not use as a standard pattern.
InputStream in = blob.getBinaryStream();
consume(in);
blob.free();
~~~

Explicitly close **`in`** after consuming it, and only then free the `Blob`. **At the same time**, `InputStream.close()` does not replace **`Blob.free()`**; they are two distinct resource objects.

### 7.5. Do not use objects after free

Per the contract, after `free`, other `Blob`/`Clob` methods throw `SQLException`. Therefore:

- Do not return a `Blob`/`Clob` object out of a helper that already freed it.
- Do not cache a locator to access after the `Connection` has been returned to the pool.
- Do not hold onto a reference for later use and assume it remains valid.
- Do not call `getBinaryStream`/`getCharacterStream` after `free`.
- Do not treat `free()` as deleting a SQL row or acting as a rollback.
- Calling `free` a second time is a no-op per contract, but you should not abuse it to cover up loose ownership.

## 8. Byte length, character length, and Unicode

### 8.1. Blob.length() returns bytes

**`Blob.length()`** returns the **`long` byte count** of the BLOB. For binary files, this is the unit typically needed for `setBlob(InputStream, long)` and verifying checksums/transfer sizes.

**`Files.size(path)`** also returns the file's byte count on the filesystem, so it fits **`setBlob(index, Files.newInputStream(path), size)`** when the file does not change during bind/execute.

**Do not use `InputStream.available()` as the total LOB size**: `available()` estimates how many bytes can be read without blocking, not the total length of the stream.

### 8.2. Clob.length() returns characters

**`Clob.length()`** returns a `long` in CLOB character units. With Java `Reader`, you read **characters**, not UTF-8 bytes. In the example, the `Clob` contains Vietnamese characters and an emoji; **`SerialClob`** is backed by `char[]`, so its length equals the number of Java `char` code units in the test.

**Do not assume every notion of a "visible character" corresponds to one character or one byte.** Unicode has combining marks and supplementary code points; measuring length per business/DBMS rules requires understanding the backend's encoding/character semantics.

If the **`setClob(index, reader, length)`** API requires a length, **`Files.size(utf8TextFile)`** is wrong when text has Vietnamese diacritics because that is a byte count. Measure the character units defined by the driver, or use the **lengthless** overload when supported by the driver.

### 8.3. Why is getAsciiStream unsuitable for Vietnamese?

**`Clob.getAsciiStream()`** exposes the CLOB as an ASCII stream. For accented Unicode text, that approach may fail to represent non-ASCII characters accurately or depend on conversion behavior.

**Use `Clob.getCharacterStream()`** to preserve Unicode at the Java `Reader` layer. When writing text to a UTF-8 file, use **`Files.newBufferedWriter(path, UTF_8)`** for explicit encoding.

Similarly, do not fetch a BLOB of bytes and call **`new String(bytes)`** with the machine's default charset when there is no data contract. If a BLOB actually contains UTF-8 text and you want to decode it, use the protocol-defined charset, handle invalid byte sequences properly, and consider whether a CLOB schema is more appropriate.

### 8.4. NClob and national character sets

**`NClob`** extends `Clob` and uses **`Reader`/`Writer`**. JDBC provides **`ResultSet.getNClob`**, **`PreparedStatement.setNClob`**, and **`Connection.createNClob`**.

Support for **`NCLOB`/`NCHAR`/`NVARCHAR`** depends on the DBMS, JDBC driver, and schema. If unsupported, the driver may throw **`SQLFeatureNotSupportedException`**. Do not default all Vietnamese text to `NCLOB`: base the decision on the database's collation/charset capabilities and data standards.

## 9. Do not materialize the entire LOB unnecessarily

Other JDBC APIs include:

| API | Result | Risk if LOB is very large |
| --- | --- | --- |
| **Blob.getBytes(pos, int length)** | byte[] | Materializes data onto the heap |
| **Clob.getSubString(pos, int length)** | String | Materializes data onto the heap |
| **ResultSet.getBytes(...)** | byte[] | May allocate a large array |
| **ResultSet.getString(...)** | String | May allocate a large String |
| **InputStream.readAllBytes()** | byte[] | Grows memory proportional to data size |
| **Blob.getBinaryStream()** | InputStream | Caller can process in chunks |
| **Clob.getCharacterStream()** | Reader | Caller can process chars in chunks |

With a 2 GB file, a **`byte[]`** is dangerous not only because of its memory footprint, but also because of array index limits and JVM heap limits. The **`Blob.length()`** API uses **`long`** specifically to represent sizes beyond `int` range.

**Do not cast length down to `int` without bounds checks.** For genuinely huge LOBs, design chunked processing or external object storage per system requirements; JDBC LOB streaming is not always the optimal choice for every kind of blob storage.

### 9.1. Buffer size and backpressure

An 8 KiB or 64 KiB buffer is merely a starting point for measurement, not an optimal standard for every driver/network. Too small a buffer generates many calls; too large increases memory/latency. If multiple requests run concurrently, total memory across buffers and driver internals must be accounted for alongside connection counts.

An upload/download pipeline must track bytes processed and have appropriate cancellation/backpressure or quota mechanisms. When a downstream file write fails or a user disconnects, do not keep pulling unbounded data from the database once the output is no longer needed.

### 9.2. Checksums and integrity

For binary BLOBs, **SHA-256** or other checksums can help detect data corruption during upload/download. However, the checksum must be compared against a trusted source and properly versioned, not merely printed to logs.

If file data is used to generate signatures or hashes, keep it **byte-for-byte**; do not turn a BLOB into a `String` and re-encode it. For CLOBs, explicitly define the encoding before computing byte hashes if the hash is part of a protocol contract.

## 10. Transactions, driver support, and portability

### 10.1. A LOB may rely on a transaction's locator

Reading `Blob`/`Clob` after commit or rollback may not be supported. If the object is valid only within its originating transaction, the stream must also be consumed within that scope. Do not design an API that returns a **`Blob`** from a method that already closed the `Connection`.

When an app needs to serve content to an HTTP client, it usually must copy the stream while the connection is still held, or proactively transfer the content to intermediate storage with an independent lifecycle. Watch database connection hold times if downloads are very slow.

### 10.2. Not every driver supports the same API overloads

**`SQLFeatureNotSupportedException`** can occur with streaming methods, partial reads, `createBlob`/`createClob`, or other LOB methods if unsupported by the driver. Driver-specific limits may also depend on:

- DBMS version and maximum BLOB/CLOB sizes.
- Statement type, transaction mode, or auto-commit.
- Server-side LOB locator implementation.
- How the driver handles streaming/buffering.
- Network packet size and batch execution.
- Binding with or without length.
- Charset, national character set, and text conversion.
- Resource cleanup when statements/result sets close.

**Do not claim that code compiling against the JDK is guaranteed to run on every JDBC driver.** The compiler verifies Java API signatures, not backend support for specific semantics or performance.

### 10.3. Auto-commit and stream scope

Many JDBC Connections default to **`autoCommit=true`**. Depending on the driver, LOB locator validity may be tied to a transaction that ends as soon as the statement completes/commits. If you need to process a large LOB via streams, check how the driver manages transactions and stream lifetimes when auto-commit is enabled.

Do not unconditionally call **`setAutoCommit(false)`** inside a helper if the `Connection` is managed by the caller/pool; transaction policy must have a clear owner. When needed, design a service with a transaction scope spanning the entire LOB read/write and commit/roll back at the orchestrating layer.

### 10.4. Externally written files do not roll back with SQL

If the app reads a CLOB/BLOB from the DB and writes it to a file, **a database rollback does not delete the written file**. If the app uploads a file to the DB alongside other side effects, define transaction boundaries and compensation logic to prevent file/DB divergence.

When exporting files for users, you can write to a **temporary file** in an allowed directory and perform an atomic move after the stream finishes and checksum is verified; this depends on the filesystem and app policy. Do not automatically overwrite target files without validating paths/quotas.

## 11. A variant: setBlob(Blob) and setClob(Clob)

Besides stream overloads, `PreparedStatement` supports:

~~~java
// Illustrative snippet, when ps/blob/clob variables exist and are still valid.
ps.setBlob(2, blob);
ps.setClob(3, clob);
ps.executeUpdate();
~~~

Advantage: the caller already has a LOB object created or fetched elsewhere. Risk: if you call **`free()` before `executeUpdate()`**, the driver may no longer be able to read the value. Conversely, if you never free it, the driver retains resources for too long.

Do not confuse **`setBlob(index, InputStream)`** with **`setBlob(index, Blob)`**. The first overload takes a source stream; the latter takes a JDBC LOB object with its own lifecycle.

### 11.1. Writing into an existing LOB object

`Blob` has **`setBinaryStream(long pos)`** and `Clob` has **`setCharacterStream(long pos)`**; you can write from a 1-based position, update content, and then use the LOB per the driver contract.

However, **whether modifying a LOB via a locator automatically updates the DB column, requires a separate UPDATE, or only creates a temporary value** depends on the driver/DBMS. Do not assume any mutation of a `Blob`/`Clob` object automatically commits content back to the SELECTed row. Test against the exact database and choose a clear update strategy.

### 11.2. Reading partial streams when needed

**`getBinaryStream(pos, length)`** or **`getCharacterStream(pos, length)`** can save I/O if you only need a slice. However, position starts at 1 and length uses different units; verify bounds, driver support, and transaction validity.

Do not assume a partial read is always cheap: the driver may have to seek/scan inside the locator or materialize a larger portion. Benchmark with representative data.

## 12. Error handling and resource cleanup in production

### 12.1. Commonly seen errors

| Symptom | Possible cause | Recommended action |
| --- | --- | --- |
| **`SQLException`** when opening stream | Invalid LOB locator / transaction ended | Read within the proper Connection/transaction scope |
| **`SQLException`** after `free()` | Object already freed | Do not reuse `Blob`/`Clob`; recreate/re-read in a new scope |
| **`SQLFeatureNotSupportedException`** | Driver does not support overload/method | Check driver docs, choose a verified fallback API |
| **`IOException`** mid-copy | File/network error, client disconnect | Close stream, free LOB, clean up partial file |
| **`OutOfMemoryError`** with `getBytes`/`getSubString` | Materializing a huge LOB | Switch to chunk/stream processing |
| **Truncated binary data** | Wrong length or source closed too early | Keep stream open until execute and verify byte count |
| **Corrupted Vietnamese accents** | Using ASCII stream or wrong charset | Use `Clob.getCharacterStream` and UTF-8 `Writer` |
| **Different behavior after commit** | Driver locator lifetime bounded by transaction | Access before transaction end, test per driver |
| **Connection pool held too long** | Very slow client download | Consider temp/object storage, timeouts, quotas |
| **Partial file left on disk** | Copy failed after file was opened/partially written | Clean up temp output and apply atomic publish policy |
| **`free()` throws during cleanup** | Driver/server error or broken connection | Preserve primary failure and track cleanup error |
| **NULL BLOB causes NPE** | Not checking `rs.getBlob(...)` | Handle SQL NULL explicitly |
| **CLOB length differs from `Files.size`** | UTF-8 bytes differ from characters | Use the right unit and `Reader` |
| **Stream readable only once** | Forward-only/non-resettable source | Do not retry/rebind the same consumed source |
| **Unexpected slowness with streaming** | Driver still buffers or makes many network trips | Benchmark driver/memory, control batch/size |

### 12.2. Principle for handling cleanup failures

If reading the stream already threw `IOException`, and **`blob.free()`** also throws `SQLException`, production code should keep `IOException` as the primary error and record `SQLException` as suppressed or report it through a separate pipeline. With multiple resources, attempt to clean up all of them rather than aborting on the first `free` failure.

`try-with-resources` automatically manages suppressed exceptions for resources it directly owns (`InputStream`/`Writer`/`ResultSet`/`Statement`), yet **in Java 17 `Blob`/`Clob` are not `AutoCloseable`**, so **`finally` + `free()`** requires an explicit policy to preserve proper exception causality.

### 12.3. Do not arbitrarily share one LOB across multiple threads

BLOB/CLOB locators may be tied to a `Connection`/`ResultSet`, and drivers do not guarantee thread safety for every operation. Do not share one `Blob` object/stream across multiple threads and let one thread call `free` while another is reading.

If you want to process parts in parallel, establish a clear concurrency/partial-stream contract and resource ownership; most simple applications should stream sequentially within a single scope.

## 13. Security and access control

LOBs often contain documents, images, records, or potentially sensitive content. Key principles:

1. **Do not log LOB contents** or print entire `byte[]`/`String` values to stdout in production.
2. Use **`PreparedStatement` parameters**, never concatenating binary/text user input into SQL strings.
3. Verify **authorization** before allowing LOB upload/download by ID; a client knowing an ID does not imply permission to read.
4. Limit upload/download size and MIME/type per policy, and inspect content when business rules require; a file extension is not trustworthy proof.
5. Verify checksums and validation on documents requiring integrity guarantees.
6. Avoid arbitrary file paths; for exports, allow writing only into application-authorized areas.
7. Ensure temp files are cleaned up even on error; set appropriate permissions and retention.
8. If LOBs contain PII/secrets, apply encryption/access control and data lifetime rules per product regulations.
9. Avoid accidentally converting a BLOB containing signed bytes into a `String` and re-encoding it; that can break hashes/signatures.
10. Distinguish **`free()` releasing a JDBC object** from **deleting/securely wiping data**: `free` does not securely wipe bytes in the DB, files on disk, or copies on the heap.

**Protect resource pools:** Do not run unbounded `transferTo` into a sink that could exhaust quotas without application-level limits. `InputStream`/`Reader` may be pulled on demand by the driver; request cancellation must close streams and execute cleanup per policy.

## 14. Designing integration tests with a real JDBC driver

A good test must verify both **data correctness** and **lifecycle correctness**:

| Test | What to verify |
| --- | --- |
| Small BLOB | Write then read, bytes match completely |
| BLOB larger than multiple buffers | No lost bytes, checksum/length correct |
| Vietnamese CLOB | Vietnamese accents/emoji/Unicode preserved across round-trip |
| CLOB length and UTF-8 size | Do not confuse char length with byte count |
| SQL NULL column | `getBlob`/`getClob` returns null, policy handled properly |
| Empty BLOB/CLOB | Distinct from NULL, no error when streaming 0 bytes/chars |
| Lengthless `setBlob`/`setClob` | Driver support and how resources are used |
| Length-based `setBlob`/`setClob` | Exact length match; wrong length throws per contract |
| Streaming memory | Use heap profiler/metrics under real load; do not rely on assumptions |
| `createBlob`/`createClob` | Support, temporary LOB behavior, and proper `free` |
| Partial stream | 1-based position, bounds, driver support |
| SQL transaction/`autoCommit` | Locator remains valid for the needed duration |
| `free()` before reading finishes | Verify error and cleanup, no leaks |
| Driver error mid-stream | Statement/ResultSet/stream/LOB are cleaned up |
| Connection pool reuse | No stream/locator retained across borrow/return |
| Concurrency/load | Does not hold too many connections or buffers |
| File output failure | Partial temp file cleaned up, DB transaction policy upheld |

### 14.1. Using generated data in test environments

Generate deterministic binary payloads, e.g., a byte sequence from a formula or recorded random seed. For CLOBs, test strings such as:

~~~text
Xin chào Việt Nam
Đặng, ắ, ơ, ư, ộ
Emoji 😀 và dấu tổ hợp
Nhiều dòng
~~~

Do not test only ASCII text like "hello": it will not catch encoding/national charset conversion bugs. Without a driver test server, using `SerialBlob`/`SerialClob` only checks Java-level handling as in the demo and does not replace driver integration.

### 14.2. Testing with transactions and pools

When the driver uses transaction-scoped locators:

1. Open a connection and transaction as managed by the app.
2. INSERT BLOB/CLOB via streams.
3. Query back in the same or a new transaction matching the schema.
4. Read the entire stream before committing/closing the transaction using the locator.
5. `free` each `Blob`/`Clob` in `finally`.
6. Verify no active resources/connections remain held.
7. Repeat with mid-stream failures, rollbacks, or cancellations.
8. Run multiple concurrent requests to measure throughput, memory, and pool utilization.

**Do not run very large size tests directly against a production database.** Use a test database and apply quotas to artifacts/test data.

## 15. Self-practice exercises

1. In `LobStreamDemo`, change the BLOB size from `100003` to `1_000_003` bytes and verify `blobBytesRead` matches `blobLength`; the checksum will change.
2. Try buffer sizes of 1, 1024, 8192, and 65536 bytes; the checksum result must remain identical for the same binary input.
3. Replace `StringWriter` with `Files.newBufferedWriter` to export the CLOB to a UTF-8 file without materializing the full text on the heap; inspect the file with a `Reader`.
4. Create an empty `SerialBlob` and an empty `SerialClob`, checking `length=0` and stream reading behavior.
5. Read partial `Blob.getBinaryStream(2,3)` from a `Blob` containing ASCII bytes `"ABCDE"`; expect `"BCD"` (1-based starting position).
6. Use `Clob.getCharacterStream(1, length)` to read part of a text; avoid confusing offsets with UTF-8 bytes.
7. Write a helper **`copyBlob(Blob, OutputStream)`** using `try-with-resources` for the stream and `finally` `free`; handle null `Blob`.
8. Write a similar helper **`copyClob(Clob, Writer)`**; test Vietnamese with combining diacritics and emoji.
9. Use a real test JDBC driver and matching schema to try `PreparedStatement.setBlob(InputStream,long)` and `setClob(Reader)` and compare round-trips.
10. Pass an incorrect length to length-based `setBlob`/`setClob` (in a test environment) and inspect the exception thrown by the driver at execution.
11. Compare `Blob.setBinaryStream(1)` with `PreparedStatement.setBlob(InputStream)`; measure whether the driver buffers or creates a temporary LOB.
12. Write a transaction test to observe when a locator expires after commit/rollback/close.
13. Simulate an `IOException` after partially writing a file; design cleanup and atomic publish policies.
14. Upgrade the toolchain to Java SE 26 and try `Blob`/`Clob` directly with `try-with-resources`; explain why it fails to compile with `--release 17`.
15. Add a maximum byte/char limit accepted by the application, ensuring the stream stops and cleans up when the quota is exceeded.

## 16. Production checklist

- [ ] Choose the right BLOB/CLOB/NCLOB based on data, schema, and database capabilities.
- [ ] Avoid `getBytes`/`getSubString`/`readAllBytes` for large LOBs unless necessary.
- [ ] Use `InputStream` for bytes, `Reader`/`Writer` for Unicode text.
- [ ] Use `PreparedStatement` parameter binding; never concatenate LOBs into SQL text.
- [ ] For `setBlob(InputStream,long)`, length is accurately in **bytes**.
- [ ] For `setClob(Reader,long)`, length is accurately in **characters**, not UTF-8 `Files.size`.
- [ ] Keep input streams/readers open until execution finishes.
- [ ] If using `createBlob`/`createClob`, manage temporary LOBs and `free()`.
- [ ] Close streams in `try-with-resources`, then free `Blob`/`Clob` before ending the transaction/connection.
- [ ] Do not use `Blob`/`Clob` after `free`; do not return locators past closed scopes.
- [ ] Finish reading/transferring before advancing the `ResultSet` row or closing the cursor.
- [ ] Handle SQL NULL distinctly from empty LOBs.
- [ ] Have a policy for `free`/`close` errors, preserving primary errors and tracking cleanup failures.
- [ ] Have tests on the real driver/DBMS for support, locator lifetime, and buffering.
- [ ] Test Vietnamese/emoji Unicode if storing CLOBs.
- [ ] Enforce upload/download limits and verify checksums when needed.
- [ ] Do not write files outside permitted paths or leave temp files containing PII lying around indefinitely.
- [ ] Maintain clear ownership across helpers, transaction managers, and connection pools.
- [ ] Do not treat `free()` as `DELETE` or secure data erasure.
- [ ] Remember that in Java 17 `Blob`/`Clob` require explicit `free()`; newer JDKs may support `AutoCloseable`.
- [ ] Measure memory/latency under real load rather than assuming JDBC streams always use minimal buffering.

## Conclusion

**Reading and writing LOBs via streams** enables applications to process bytes/characters incrementally instead of proactively materializing everything in memory. For **`Blob`**, read with `InputStream` and write with `setBlob(InputStream)` or `Blob.setBinaryStream`; for **`Clob`**, read with `Reader` and write with `setClob(Reader)` or `Clob.setCharacterStream`. **`NClob`** extends the text approach to the national character set if supported by the driver.

**`free()` is a mandatory lifecycle management step when using `Blob`/`Clob` objects**, separate from closing `InputStream`/`Reader` and from deleting a SQL row. After `free`, the object is no longer valid. In Java 17, use **`finally` + `free()`**; in the Java SE 26 API, **`AutoCloseable`/`close()`** is also available, yet `free` remains compatible and explicit.

Finally, **JDBC streams are not a guarantee that the driver always streams directly from the server**. Measure on the real DBMS/driver, keep transactions/`ResultSet`/`Connection` valid while reading, control bytes/chars/encoding, and design cleanup/limits/checksums for each upload/download pipeline.

**Official, current references:**

- [Blob — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Blob.html)
- [Clob — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Clob.html)
- [Blob — Java SE 26 (free and AutoCloseable)](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Blob.html)
- [Clob — Java SE 26 (free and AutoCloseable)](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Clob.html)
- [NClob — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/NClob.html)
- [PreparedStatement — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html)
- [ResultSet — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html)
- [Connection — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html)
- [SerialBlob — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql.rowset/javax/sql/rowset/serial/SerialBlob.html)
- [SerialClob — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql.rowset/javax/sql/rowset/serial/SerialClob.html)
