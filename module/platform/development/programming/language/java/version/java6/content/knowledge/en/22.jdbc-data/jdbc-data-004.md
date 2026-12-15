# JDBC Data: Creating Blob, Clob, and NClob from Connection

## Learning objectives

In a Java application connected to a database, a field may store images, PDF files, long text, or character data in a national character set. JDBC provides **LOB (Large Object)** objects and three factory methods on `java.sql.Connection` to create them:

- `Connection.createBlob()` → an empty `java.sql.Blob` for a **binary large object**.
- `Connection.createClob()` → an empty `java.sql.Clob` for a **character large object**.
- `Connection.createNClob()` → an empty `java.sql.NClob` for a **national character large object**.

After this lesson, you will be able to:

1. Distinguish **BLOB**, **CLOB**, and **NCLOB** and decide when each SQL/JDBC type is needed.
2. Understand the factory mechanism: newly created objects **do not yet contain data**; you must write data and bind them to an appropriate SQL statement; merely calling `create...` **does not automatically create a row in the database**.
3. Write data using `Blob.setBytes(...)`/`setBinaryStream(...)`, `Clob.setString(...)`/`setCharacterStream(...)`, and the corresponding methods inherited by `NClob`.
4. Read data using `getBytes(...)`, `getBinaryStream()`, `getSubString(...)`, and `getCharacterStream()`; note that **SQL LOB positions start at 1**.
5. Use `PreparedStatement.setBlob`, `setClob`, and `setNClob` when supported by the driver and SQL schema, instead of concatenating large content into SQL statements.
6. Manage **transactions, LOB lifecycles, stream resources, `free()`, and `SQLException`**, distinguishing driver behaviors.
7. Recognize an important current difference: starting in **JDK 26**, `Blob`, `Clob`, and `NClob` participate in `AutoCloseable` with `close()`; Java 17–25 compatible code still uses `free()`.
8. Compile and run a **self-contained Java 17+** program simulating `Connection` with a dynamic proxy to test all three factory methods, Vietnamese data, streams, and LOB freeing, without requiring a database installation.

**Scope:** *JDBC data* group. Presents only currently supported APIs; obsolete workarounds or outdated knowledge are not recommended. Examples are verified against Java SE 26 Javadoc and maintain Java 17 compatibility where stated as runnable Java 17+.

## 1. What is a LOB and what forms exist?

LOB is a mechanism for representing **large data** in a database. On the Java side, `java.sql.Blob`, `Clob`, and `NClob` are **interfaces**, not classes whose constructors you normally invoke directly.

| Java interface | Corresponding SQL type | Content | Examples |
| --- | --- | --- | --- |
| `Blob` | `BLOB` | **Byte sequence**; applies no charset to content | Image files, byte digital signatures, compressed files, binary data |
| `Clob` | `CLOB` | Long **character string** | Article content, large text, XML/text stored in a CLOB column |
| `NClob` | `NCLOB` | Long **character string** using the database's **national character set** | NCLOB fields supported by schema/driver, e.g., some DBs separating national character types |

`NClob` **extends `Clob`**, so it has character operations like `setString`, `setCharacterStream`, and `getCharacterStream`. It is not a new type exclusively for Vietnamese; **whether NCLOB is needed depends on the schema, database, and driver**.

### 1.1. BLOB does not assume UTF-8

`Blob` is a sequence of bytes; JDBC does not automatically assume those bytes are UTF-8 text. If the content is an image or PDF, keep the bytes intact and do not blindly convert them through `String`.

```java
byte[] bytes = {0x00, (byte) 0xFE, 0x41};
// Binary byte sequence, not text.
```

This is a sample declaration snippet inside a method; `(byte) 0xFE` represents a byte with bit pattern FE regardless of Java displaying a negative numeric value for signed bytes.

### 1.2. CLOB stores characters, not a "long byte[]"

`Clob` holds character content. From Java's perspective, you interact via `String` or `Reader`/`Writer`. The driver handles converting to the database's encoding/collation when needed.

**Do not use `Clob.setAsciiStream` for accented Vietnamese text** when preserving Unicode. Use `setString` or `setCharacterStream`. `setAsciiStream` is contracted only for ASCII content.

### 1.3. NCLOB is a schema choice

`NClob` represents **SQL NCLOB**. Many DB systems have their own ways of storing Unicode, and some do not need the NCLOB type to store ordinary Unicode strings in CLOB. Therefore:

- If the column is `NCLOB` and the driver supports it, using `createNClob`/`setNClob` is appropriate.
- If the column is `CLOB` and the database/driver stores Unicode properly, `Clob` can be completely sufficient.
- **Do not claim:** "To store Vietnamese you must choose NClob"; this is a false rule on many platforms.
- Column type compatibility, encoding, and capability must be tested against a real database. `java.sql.NClob` is a standard Java interface, which does not imply every driver implements every method.

## 2. The three current factory methods on `Connection`

According to Java SE 26, signatures:

```java
Blob createBlob() throws SQLException;
Clob createClob() throws SQLException;
NClob createNClob() throws SQLException;
```

**These are API signatures**, not methods you need to implement yourself in a project. `Connection` and the LOB interfaces reside in package `java.sql` within Java SE's `java.sql` module.

### 2.1. Common characteristics of the three methods

1. Called on **an open Connection** provided by a JDBC driver/pool.
2. Return an object implementing the corresponding interface, **initially containing no data**.
3. Allow writing into the LOB via dedicated methods: bytes for Blob, character data for Clob/NClob.
4. May throw `SQLException` due to a closed connection, database error, or inability to initialize the LOB.
5. May throw `SQLFeatureNotSupportedException` if the driver does not support that data type/method.
6. Creation **does not mean INSERT/UPDATE has run**. To save to a column, bind the LOB to a `PreparedStatement` or perform an appropriate driver operation.
7. A LOB may use a **locator** tied to the database rather than copying the whole payload onto the heap, so it has its own lifecycle and resources.

### 2.2. Illustrating creating empty and then writing

```java
Blob blob = connection.createBlob();
blob.setBytes(1, fileBytes);

Clob clob = connection.createClob();
clob.setString(1, longText);

NClob nclob = connection.createNClob();
nclob.setString(1, nationalText);
```

This snippet is **not standalone**: `connection` must be an active `Connection`, `fileBytes` is `byte[]`, `longText` and `nationalText` are `String`, and resources must be freed after use. Do not copy three lines and ignore `free()`/close or transaction lifecycles.

### 2.3. Correct order in the data write flow

```text
Connection (open)
    |
    +--> createBlob()  --> empty Blob  --> setBytes / setBinaryStream
    +--> createClob()  --> empty Clob  --> setString / setCharacterStream
    +--> createNClob() --> empty NClob --> setString / setCharacterStream
                                      |
                                      v
                       PreparedStatement.setBlob / setClob / setNClob
                                      |
                                      v
                              executeUpdate()
                                      |
                                      v
                             release LOB (free)
                                      |
                                      v
                       end transaction / close Connection
```

This is a typical flow; **details of resource lifetime and feature support are determined by the driver/database**. Do not `free` the LOB **before** the JDBC driver has consumed the data in the execute step.

## 3. BLOB: writing/reading binary data

### 3.1. `Blob.setBytes(long pos, byte[] bytes)`

```java
byte[] data = {0x00, (byte) 0xFE, 0x41};

Blob blob = connection.createBlob();
try {
    int written = blob.setBytes(1, data); // Write starting at the first byte.
    byte[] copied = blob.getBytes(1, written);
    // copied contains content matching data if the driver succeeds.
} finally {
    blob.free();
}
```

This is an integration snippet, requiring a real `connection` and `throws SQLException` or proper catch. `setBytes` returns **the number of bytes written**, not `Blob`. Writing starts at position **1**, not 0 like Java array indices.

- `pos = 1`: first byte of the LOB.
- `getBytes(1, length)`: retrieves `length` bytes from the first SQL LOB position.
- `Blob.length()`: byte count of the BLOB, returning `long`.
- `setBytes(pos, bytes, offset, len)`: has an overload writing part of an array, where `offset` in the Java array is **0-based**, while `pos` in the LOB is **1-based**.

### 3.2. `Blob.setBinaryStream(long pos)`

For large content or streamed data generation, you can use:

```java
Blob blob = connection.createBlob();
try {
    try (OutputStream out = blob.setBinaryStream(1)) {
        out.write(binaryPayload);
    }
    // The blob can be bound to PreparedStatement after the writer/stream is closed.
} finally {
    blob.free();
}
```

This is an illustrative snippet requiring `import java.io.OutputStream` and `binaryPayload` of type `byte[]`. For genuinely large payloads, code typically reads buffer by buffer from a source stream and transfers to the output stream; **do not load the whole file into an array** and call `out.write(binaryPayload)` if the goal is streaming to save memory.

`Blob.setBinaryStream` returns an `OutputStream` that writes into the BLOB starting at position 1; the data source should be copied and the stream **flushed/closed properly** before executing SQL. Drivers may apply different buffering/chunking mechanisms.

### 3.3. `Blob.getBinaryStream()`

To read:

```java
try (InputStream in = blob.getBinaryStream()) {
    byte[] smallSample = in.readNBytes(1024);
    // For large data: process via buffer or transfer to an output stream.
}
```

This is a snippet inside a method, requiring a populated `blob`, `import java.io.InputStream`, and exception handling (`IOException`, `SQLException`).

**Do not assume `Blob.getBytes(1, (int)blob.length())` fits every BLOB.** `length()` is a `long`, which can exceed `Integer.MAX_VALUE` or overflow memory. Use streams for large payloads and enforce business size limits.

### 3.4. Saving binary via prepared statement

```java
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO files (file_bytes) VALUES (?)")) {
    ps.setBlob(1, blob);
    ps.executeUpdate();
}
```

This is an **integration snippet**, requiring a `files` table with a compatible column, and a valid connection and Blob. `?` is a parameter marker; use `setBlob` instead of concatenating bytes/data into a SQL string.

## 4. CLOB: writing/reading long text

### 4.1. `Clob.setString`

```java
Clob clob = connection.createClob();
try {
    String text = "Tài liệu tiếng Việt: Xin chào.";
    int written = clob.setString(1, text);
    String returned = clob.getSubString(1, written);
} finally {
    clob.free();
}
```

`setString(1,text)` writes at the start of the CLOB; `getSubString(1, written)` reads characters from the first position. `Clob.length()` returns a `long` measuring character data length per JDBC, **not UTF-8 byte count**.

For a Java `String` containing code points outside the BMP, `String.length()` counts **UTF-16 code units**, not grapheme clusters. The driver/database may have its own character counting unit; when data is large or accuracy with supplementary characters is needed, prefer Reader/Writer and test per schema/driver.

### 4.2. `Clob.setCharacterStream`

```java
Clob clob = connection.createClob();
try {
    try (Writer writer = clob.setCharacterStream(1)) {
        writer.write("Nội dung bài viết có dấu tiếng Việt.");
    }
    // Bind clob after closing writer.
} finally {
    clob.free();
}
```

This is an integration snippet requiring `import java.io.Writer`; it is not standalone code. `setCharacterStream(1)` accepts Unicode characters via `Writer`. Do not confuse with `setAsciiStream` if the payload contains non-ASCII characters.

### 4.3. `Clob.getCharacterStream`

```java
try (Reader reader = clob.getCharacterStream()) {
    // Read character buffers from reader.
    char[] buffer = new char[4096];
    int n;
    while ((n = reader.read(buffer)) != -1) {
        // Process buffer[0..n).
    }
}
```

This is a reading snippet requiring `import java.io.Reader` and actual processing code inside the loop. With large CLOBs, Reader avoids loading the entire content into a `String` if the pipeline truly processes as a stream.

### 4.4. Saving text with `setClob`

```java
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO articles (body_text) VALUES (?)")) {
    ps.setClob(1, clob);
    ps.executeUpdate();
}
```

This is an integration snippet; the SQL table/column must exist. Do not call `clob.free()` before `ps.executeUpdate()`.

## 5. NCLOB: character LOB in the national character set

`NClob` extends `Clob`, so the write syntax matches CLOB:

```java
NClob nclob = connection.createNClob();
try {
    nclob.setString(1, "Tài liệu đa ngôn ngữ: Việt Nam, 日本語.");
    try (Reader reader = nclob.getCharacterStream()) {
        // Read content after writing.
    }
} finally {
    nclob.free();
}
```

And when saving:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO translations (national_text) VALUES (?)")) {
    ps.setNClob(1, nclob);
    ps.executeUpdate();
}
```

Both snippets above are **integration snippets**, requiring an open Connection and a SQL schema supporting `NCLOB`. `NClob` does not provide a completely separate set of character-reading methods; methods such as `getCharacterStream`, `setString`, and `free` **are inherited from `Clob`**.

### 5.1. How does it differ from `Clob`?

- `Clob` maps to SQL `CLOB`.
- `NClob` maps to SQL `NCLOB` using the national character set.
- Both are manipulated from Java via character strings/streams.
- The database/driver determines encoding, conversion, and actual column type.
- **Do not claim** that passing Vietnamese into `Clob` will fail or lose accents; many databases use Unicode for `CLOB` as well.
- **Do not claim** `createNClob` must succeed: the driver may not support NCLOB, throwing `SQLFeatureNotSupportedException`.

### 5.2. `setNCharacterStream` and `setNClob` are not the same

`PreparedStatement` also has `setNCharacterStream(index, reader[, length])` to pass text via Reader for national character types without separately creating an `NClob` object in some workflows. This is useful when data is read as a stream.

Comparison:

| Approach | Input | When to choose |
| --- | --- | --- |
| `ps.setNClob(1, nclob)` | `NClob` created via `createNClob` or fetched from DB | When an NCLOB object is needed for manipulation/binding |
| `ps.setNClob(1, reader)` | `Reader`, if overload/driver supports it | Transmitting character data via reader |
| `ps.setNCharacterStream(1, reader)` | `Reader` | Transmitting a national character stream per contract |
| `ps.setClob(1, clob)` | `Clob` | CLOB column per schema |
| `ps.setCharacterStream(1, reader)` | `Reader` | Transmitting character data as a stream for suitable types |

**Compatibility note:** Whether to use `setNClob`/`setNCharacterStream` or `setClob`/`setCharacterStream` must be based on the JDBC driver and SQL column. Overloads taking a Reader may require keeping the stream open until the driver actually consumes the data during `executeUpdate`/`execute`.

## 6. Complete Java 17+ example, without installing a database

The following example creates a `Connection` using a **dynamic proxy** and simulates the three methods `createBlob`, `createClob`, and `createNClob`. Each LOB is a proxy storing data **in memory**. The code lets you test using JDBC interfaces, `setBytes`, `setBinaryStream`, `setString`, `setCharacterStream`, `getBinaryStream`, `getCharacterStream`, and `free`.

**Transparent limitation:** This is a **test double**. It is **not a JDBC driver**, connects to no DB, executes no SQL, and proves no database supports `NClob`. Methods outside the illustrated scope throw `SQLFeatureNotSupportedException`. Real LOB locator, transaction, SQL binding, and buffering behavior must be verified against a real JDBC driver.

### 6.1. Create file `LobCreationDemo.java`

The entire code below was compiled with `javac --release 17` and run on OpenJDK 24. It has no external JAR dependencies.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.io.Writer;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.sql.Blob;
import java.sql.Clob;
import java.sql.Connection;
import java.sql.NClob;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Arrays;

public final class LobCreationDemo {
    private static final class MemoryLob implements InvocationHandler {
        private final boolean binary;
        private byte[] bytes = new byte[0];
        private String text = "";
        private boolean freed;

        MemoryLob(boolean binary) { this.binary = binary; }

        private void ensureOpen() throws SQLException {
            if (freed) throw new SQLException("LOB was freed");
        }

        private void ensurePos(Object[] args) throws SQLException {
            if ((Long) args[0] != 1L) {
                throw new SQLException("Mock only supports position 1");
            }
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Exception {
            String name = method.getName();
            if (name.equals("toString")) return "MemoryLob(" + (binary ? "binary" : "text") + ")";
            if (name.equals("free")) {
                freed = true;
                bytes = null;
                text = null;
                return null;
            }
            ensureOpen();
            if (name.equals("length")) return binary ? (long) bytes.length : (long) text.length();
            if (binary) {
                if (name.equals("setBytes") && args.length == 2) {
                    ensurePos(args);
                    bytes = ((byte[]) args[1]).clone();
                    return bytes.length;
                }
                if (name.equals("getBytes")) {
                    ensurePos(args);
                    int length = (Integer) args[1];
                    return Arrays.copyOf(bytes, Math.min(length, bytes.length));
                }
                if (name.equals("getBinaryStream") && args == null) {
                    return new ByteArrayInputStream(bytes);
                }
                if (name.equals("setBinaryStream")) {
                    ensurePos(args);
                    return new ByteArrayOutputStream() {
                        @Override public void close() throws IOException {
                            super.close();
                            bytes = toByteArray();
                        }
                    };
                }
            } else {
                if (name.equals("setString") && args.length == 2) {
                    ensurePos(args);
                    text = (String) args[1];
                    return text.length();
                }
                if (name.equals("getSubString")) {
                    ensurePos(args);
                    int len = (Integer) args[1];
                    return text.substring(0, Math.min(len, text.length()));
                }
                if (name.equals("getCharacterStream") && args == null) {
                    return new StringReader(text);
                }
                if (name.equals("setCharacterStream")) {
                    ensurePos(args);
                    return new StringWriter() {
                        @Override public void close() {
                            text = toString();
                        }
                    };
                }
            }
            throw new SQLFeatureNotSupportedException("Mock does not implement " + name);
        }
    }

    private static final class MemoryConnection implements InvocationHandler {
        private boolean closed;

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws SQLException {
            String name = method.getName();
            if (name.equals("close")) {
                closed = true;
                return null;
            }
            if (name.equals("isClosed")) return closed;
            if (closed) throw new SQLException("Connection was closed");
            if (name.equals("createBlob")) {
                return lob(Blob.class, true);
            }
            if (name.equals("createClob")) {
                return lob(Clob.class, false);
            }
            if (name.equals("createNClob")) {
                return lob(NClob.class, false);
            }
            throw new SQLFeatureNotSupportedException("Mock does not implement " + name);
        }
    }

    private static <T> T lob(Class<T> type, boolean binary) {
        return type.cast(Proxy.newProxyInstance(
                LobCreationDemo.class.getClassLoader(),
                new Class<?>[] {type},
                new MemoryLob(binary)));
    }

    private static Connection connection() {
        return (Connection) Proxy.newProxyInstance(
                LobCreationDemo.class.getClassLoader(),
                new Class<?>[] {Connection.class},
                new MemoryConnection());
    }

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        Connection c = connection();
        try (c) {
            Blob blob = c.createBlob();
            try {
                check("blobInitiallyEmpty", blob.length() == 0);
                byte[] payload = {0, (byte) 0xFE, 65};
                check("blobSetBytes", blob.setBytes(1, payload) == payload.length);
                check("blobExact", Arrays.equals(blob.getBytes(1, 3), payload));
                try (InputStream in = blob.getBinaryStream()) {
                    check("blobInputStream", Arrays.equals(in.readAllBytes(), payload));
                }
                try (OutputStream out = blob.setBinaryStream(1)) {
                    out.write("XYZ".getBytes(StandardCharsets.UTF_8));
                }
                check("blobOutputStream", Arrays.equals(
                        blob.getBytes(1, 3), "XYZ".getBytes(StandardCharsets.UTF_8)));
            } finally {
                blob.free();
            }
            boolean freedThrows = false;
            try {
                blob.length();
            } catch (SQLException expected) {
                freedThrows = true;
            }
            check("blobFree", freedThrows);

            Clob clob = c.createClob();
            try {
                check("clobInitiallyEmpty", clob.length() == 0);
                String value = "Xin chào";
                check("clobSetString", clob.setString(1, value) == value.length());
                check("clobExact", clob.getSubString(1, value.length()).equals(value));
                try (Reader reader = clob.getCharacterStream()) {
                    StringWriter out = new StringWriter();
                    reader.transferTo(out);
                    check("clobReader", out.toString().equals(value));
                }
            } finally {
                clob.free();
            }

            NClob nclob = c.createNClob();
            try {
                check("nclobInitiallyEmpty", nclob.length() == 0);
                check("nclobIsClob", nclob instanceof Clob);
                String value = "Tiếng Việt 🌏";
                try (Writer writer = nclob.setCharacterStream(1)) {
                    writer.write(value);
                }
                check("nclobWriter", nclob.getSubString(1, value.length()).equals(value));
                try (Reader reader = nclob.getCharacterStream()) {
                    StringWriter out = new StringWriter();
                    reader.transferTo(out);
                    check("nclobReader", out.toString().equals(value));
                }
            } finally {
                nclob.free();
            }
        }
        check("connectionClosed", c.isClosed());
    }
}
```

### 6.2. Compiling and running

From the directory containing `LobCreationDemo.java`:

```bash
javac --release 17 LobCreationDemo.java
java LobCreationDemo
```

No libraries outside the JDK are needed. `java.sql` belongs to Java SE and will be located by javac/java via the default module graph on the app classpath. When running on Java 17–25, managing LOBs with `free()` as in the program remains valid.

### 6.3. Exact stdout verified on OpenJDK 24

```text
blobInitiallyEmpty=true
blobSetBytes=true
blobExact=true
blobInputStream=true
blobOutputStream=true
blobFree=true
clobInitiallyEmpty=true
clobSetString=true
clobExact=true
clobReader=true
nclobInitiallyEmpty=true
nclobIsClob=true
nclobWriter=true
nclobReader=true
connectionClosed=true
```

**All 15 lines are verified by assertions.** The `check` helper throws `AssertionError` if a condition fails, so each `=true` genuinely comes from a passing check. `Blob` data includes byte `0xFE` outside the ASCII range; `NClob` contains Vietnamese characters and an emoji (non-BMP code point). The example compiled and executed cleanly on JDK 24 with `--release 17`.

### 6.4. Takeaways from the program

| Output | What it demonstrates |
| --- | --- |
| `blobInitiallyEmpty` | Factory `createBlob` returns an object initially containing no data in the mock. |
| `blobSetBytes` | `setBytes(1, payload)` writes from position 1, returning the byte count written. |
| `blobExact` | `getBytes` reads exact bytes, including non-text bytes. |
| `blobInputStream` | `getBinaryStream` returns an `InputStream` to read binary data. |
| `blobOutputStream` | `setBinaryStream` accepts bytes; after closing the stream, the mock holds the written data. |
| `blobFree` | After `free`, the mock rejects further access to the data. |
| `clobInitiallyEmpty` | Factory `createClob` returns an empty text LOB. |
| `clobSetString` | `setString(1, value)` writes Unicode content starting at the first position. |
| `clobExact` | `getSubString` returns exact Vietnamese text. |
| `clobReader` | `getCharacterStream` returns a `Reader` for streaming reads. |
| `nclobInitiallyEmpty` | Factory `createNClob` returns an empty NClob. |
| `nclobIsClob` | `NClob` extends `Clob`. |
| `nclobWriter` | `setCharacterStream` accepts Vietnamese and emoji content. |
| `nclobReader` | Reading `NClob` via `Reader`, not via a byte stream. |
| `connectionClosed` | `Connection` is automatically closed by `try-with-resources`. |

**Do not generalize mock behavior to real drivers.** `MemoryLob` in the program only permits `pos=1`, a small subset of methods, and holds all data on the heap. It does not model transactions, locators, memory allocation, or byte encoding of an RDBMS.

### 6.5. Why use a dynamic proxy?

A JDBC `Connection` has many methods. Implementing it manually just to return fake LOBs would produce hundreds of lines of unrelated methods. `Proxy.newProxyInstance` creates an object implementing the interface with an `InvocationHandler`; unsupported methods intentionally throw `SQLFeatureNotSupportedException`.

A mock helps **learn and test API usage**, but does not replace a real driver. When deploying an application to production, use driver/database integration tests rather than building a "JDBC driver" out of this handler.

## 7. Writing all three LOB types to SQL with PreparedStatement

This section illustrates **integration**, and cannot run standalone because it needs a real driver, `DataSource`, and database table.

Assume the schema has:

```sql
-- Conceptual illustration; NCLOB declaration syntax varies by DBMS.
CREATE TABLE documents (
    file_content BLOB,
    body_text CLOB,
    national_text NCLOB
);
```

**Do not assume this SQL is compatible with every DBMS.** Some DBMSs use `BLOB`/`CLOB`/`NCLOB` differently or lack a separate national type. In deployment, use the exact DDL of the database and driver in use.

A method using an existing `Connection`:

```java
static int insertDocument(Connection connection,
                          byte[] file, String body, String national)
        throws SQLException {
    Blob b = connection.createBlob();
    Clob c = null;
    NClob n = null;
    try {
        c = connection.createClob();
        n = connection.createNClob();

        b.setBytes(1, file);
        c.setString(1, body);
        n.setString(1, national);

        try (PreparedStatement ps = connection.prepareStatement(
                "INSERT INTO documents " +
                "(file_content, body_text, national_text) " +
                "VALUES (?, ?, ?)")) {
            ps.setBlob(1, b);
            ps.setClob(2, c);
            ps.setNClob(3, n);
            return ps.executeUpdate();
        }
    } finally {
        try {
            if (n != null) n.free();
        } finally {
            try {
                if (c != null) c.free();
            } finally {
                b.free();
            }
        }
    }
}
```

This is a **method snippet**, requiring imports `java.sql.Blob`, `Clob`, `NClob`, `Connection`, `PreparedStatement`, `SQLException`. It has no `main`; it runs only with a real connection and matching DB schema. The nested `finally` blocks ensure every `free()` is **attempted**, even if a previous release fails.

**Important regarding exceptions:** This example prioritizes resource cleanup. In production code with concurrent errors, a `SQLException` from `free` can mask the primary exception from `executeUpdate`. You can use a utility managing suppressed exceptions, or with JDK 26+ use `AutoCloseable`/try-with-resources per runtime version; test with the real driver. Do not ignore release errors, yet do not lose the primary cause either.

### 7.1. Why bind before executing?

`ps.setBlob(1, b)`, `ps.setClob(2, c)`, and `ps.setNClob(3, n)` **assign parameters**. The SQL statement actually executes at `ps.executeUpdate()`. When the driver reads data from the LOB may depend on the driver; therefore, do not call `free` on objects still needed **before execution**.

### 7.2. Is a LOB saved simply by calling create?

**No.** `connection.createBlob()` or `createNClob()` creates a JDBC object that may hold temporary resources, but does not perform an `INSERT` into your business table. A SQL operation and successful transaction are required per contract.

### 7.3. Transactions and closing Connection

`Connection` has auto-commit and transaction modes as usual in JDBC. A LOB may use a locator valid within the transaction in which it was created. Hence:

- Keep the Connection valid while writing, binding, executing, and performing operations requiring the locator.
- If using `setAutoCommit(false)`, perform explicit `commit`/`rollback` per business policy.
- Do not retain a `Blob` or `Clob` to read after the Connection/transaction has ended unless guaranteed by the driver.
- With a connection pool, close the **logical handle** according to lifecycle; do not detach a LOB locator from its transaction or store it in a global cache.
- `free()` releases LOB resources; **it is not `commit()` or `rollback()`**.

## 8. An important change in Java SE 26: LOBs support AutoCloseable

**This is current knowledge easily missed if reading only Java 17 or older tutorials.** In **JDK 26 / JDBC 4.5 MR**, the `Blob`, `Clob`, and `NClob` interfaces (along with some other JDBC SQL types) were updated to support `AutoCloseable`. Default `close()` methods call `free()`.

| JDK target | Are `Blob/Clob/NClob` AutoCloseable? | Appropriate resource management |
| --- | --- | --- |
| **Java 17–25** | **No** (cannot compile try-with-resources directly on `Blob`/`Clob` variables) | Call `free()` explicitly in `finally` |
| **Java 26+** | **Yes**; `close()` calls `free()` via default implementation | Can use `try-with-resources` directly; or still use `free()` |

### 8.1. Correct code for Java 17+

```java
Blob blob = connection.createBlob();
try {
    blob.setBytes(1, data);
    // Use blob per JDBC contract.
} finally {
    blob.free();
}
```

The snippet above is compatible with Java 17 and JDK 26. It does not assume `Blob` already implements `AutoCloseable` in Java 17.

### 8.2. Code that only compiles when targeting JDK 26+

```java
// Use only when compiling with --release 26 / Java 26+ target.
try (Blob blob = connection.createBlob();
     Clob clob = connection.createClob();
     NClob nclob = connection.createNClob()) {
    blob.setBytes(1, bytes);
    clob.setString(1, text);
    nclob.setString(1, nationalText);
    // Bind and execute SQL before exiting this scope.
}
```

This is a **Java 26+ snippet**, not included in the tested Java 17+ program. `blob`, `clob`, and `nclob` automatically have `close()` called in reverse order upon exiting the scope; JDK 26 `close` delegates to `free` by default. Using `--release 17` will **fail to compile** this snippet for the LOB interfaces; that version difference is intentional.

**Warning:** `try-with-resources` handles cleanup, but does not automatically INSERT, COMMIT, or handle NCLOB database compatibility. Only use it when the runtime/driver and compilation target genuinely support it.

### 8.3. Why does the lesson still use `free()` in the main example?

The standalone program targets running on **Java 17 and above**. `free()` is a valid API compatible across many JDBC versions. Thus using `free` in the practice exercise is not teaching an obsolete technique: it is the valid LOB management approach on Java 17–25, and remains valid on Java 26+.

See **[Oracle JDK 26 Release Notes — Add JDBC 4.5 MR Support](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)** and Java SE 26 Javadoc for `Blob.close`/`Clob.close`.

## 9. Streaming or buffering the entire LOB?

The choice of write API directly impacts **memory, execution time, and performance**.

| Need | Direct approach | Streaming approach |
| --- | --- | --- |
| Small binary already in `byte[]` | `blob.setBytes(1, bytes)` | `blob.setBinaryStream(1)` |
| Small text already in `String` | `clob.setString(1, text)` | `clob.setCharacterStream(1)` |
| Small national text | `nclob.setString(1, text)` | `nclob.setCharacterStream(1)` |
| Insert very large binary source | Avoid `Files.readAllBytes` if RAM is constrained | `PreparedStatement.setBinaryStream(...)` or stream write into Blob |
| Insert large text source | Avoid loading everything into one `String` | `setCharacterStream`, `setClob(index,Reader)`, or `setNCharacterStream` per DB |
| Read large BLOB data | Avoid casting `(int) blob.length()` and allocating huge arrays | `getBinaryStream()` and process via buffer |
| Read large CLOB/NCLOB | Avoid `getSubString(1,(int)clob.length())` | `getCharacterStream()` and process incrementally |

### 9.1. Example writing a file via OutputStream

```java
try (InputStream source = Files.newInputStream(file);
     OutputStream target = blob.setBinaryStream(1)) {
    source.transferTo(target);
}
```

This is an **integration snippet** requiring a `Path` variable `file`, an open `blob`, and imports `java.io.*`, `java.nio.file.Files`. `InputStream.transferTo` (Java 9+) transfers data as a stream. Internal memory, number of database round-trips, and speed depend on the driver.

### 9.2. Do you need to call createBlob first if you only have an InputStream?

Not necessarily. JDBC `PreparedStatement` has overloads accepting streams directly:

```java
try (InputStream in = Files.newInputStream(file);
     PreparedStatement ps = connection.prepareStatement(
             "INSERT INTO files(file_bytes) VALUES (?)")) {
    ps.setBinaryStream(1, in);
    ps.executeUpdate();
}
```

This is an **integration snippet**; it requires a driver/database and imports. When the source is already a stream, this approach can take fewer steps than creating an intermediate Blob. The driver may support/require the length overload, may buffer internally, and typically reads the stream only upon execution.

**Do not assume a "streaming API" always performs unbuffered data transmission.** Measure/observe with the specific driver for very large data.

### 9.3. Vietnamese characters and encoding

`Writer`/`Reader` work with **characters** on the Java side. The JDBC driver layer handles converting to the database's encoding/national charset. With `Blob`'s `InputStream`/`OutputStream`, you work with **raw bytes**, with no language conversion.

Therefore, when saving text from a UTF-8 file, a suitable pipeline is `Files.newBufferedReader(file, StandardCharsets.UTF_8)` followed by `setCharacterStream`/`setNCharacterStream`. Do not read a UTF-8 file as bytes and put it into a CLOB as binary data expecting the database to decode it properly.

## 10. 1-based positions and data sizes

### 10.1. Easily confused parameter pairs

```java
blob.setBytes(1, bytes);           // 1-based LOB position
blob.getBytes(1, numberOfBytes);   // 1-based LOB position

clob.setString(1, text);           // 1-based LOB position
clob.getSubString(1, count);       // 1-based LOB position

nclob.setString(1, unicodeText);   // 1-based LOB position
nclob.getSubString(1, count);      // 1-based LOB position
```

Conversely, `byte[]`/`char[]` have `0-based` indices. `Blob.setBytes(pos, bytes, offset, len)` mixes **LOB position** and **array offset**, requiring checking each unit.

### 10.2. When `length()` is larger than int

`Blob.length()` and `Clob.length()` return `long`. `Blob.getBytes`/`Clob.getSubString` take an `int` length parameter. For very large LOBs:

```java
long lobLength = blob.length();
// Do not cast without checking: int bytes = (int) lobLength;
```

You should stream using a buffer instead of reading everything into RAM. If business logic genuinely needs an array, verify the data fits within memory limits and `int` length bounds before allocating.

### 10.3. Strings with emoji and Vietnamese diacritics

A Java `String` can contain supplementary code points (emoji) represented as **two UTF-16 code units**. `String.length()` is not the user-visible character count. In the mock, `String.length()` is used to measure internal length per the mock's implementation. With a real database, test the driver's length/substring rules and avoid arbitrarily substituting code point counts for JDBC character offsets.

## 11. LOB lifecycle and ownership

### 11.1. LOBs are typically tied to Connection and transaction

Javadoc states that locator-based LOBs (logical pointers to DB data) are generally valid only within the transaction in which they were created. Some drivers may materialize data in memory, but **that must not be treated as a general guarantee**.

Example of what not to do:

```java
static Blob getBlobAndCloseConnection(DataSource ds) throws SQLException {
    try (Connection connection = ds.getConnection()) {
        return connection.createBlob();
    }
}
```

This is an **illustrative anti-pattern**: the function returns a LOB created from a closed Connection. The object may become invalid immediately upon use by the caller. The code only demonstrates the flaw and should not be applied.

### 11.2. `free()` is not the same as Connection `close()`

- `Blob.free()`: releases resources held by the **Blob**.
- `Clob.free()`/`NClob.free()`: releases **character LOB** resources.
- `Connection.close()`: ends the logical JDBC connection handle; with a pool, it may return the connection to the pool.
- `PreparedStatement.close()`: releases statement resources.
- `InputStream.close()`/`Writer.close()`: releases I/O streams.

**Do not lump** these resource types into one object and assume closing one immediately cleans up all others. Clean up LOBs per contract, then close statements/connections according to their lifecycles.

### 11.3. When should you release?

Once operations needing the LOB are finished, after related streams and the SQL statement have been consumed by the driver:

```text
create LOB
  -> write data
  -> close output stream/writer
  -> bind parameter
  -> execute statement
  -> LOB no longer needed
  -> free LOB
  -> commit/rollback transaction per application
  -> return connection to pool
```

Details between free/commit depend on the driver and usage pattern; test when the LOB uses a locator or data is read/written after execution.

### 11.4. Do not share LOBs across multiple requests

Do not hold a `Blob`/`Clob` created in request A inside a singleton and pass it to request B using another Connection. A LOB may carry state, locators, and resources tied to the original session/transaction. Likewise, do not expose a `Blob` object directly to an API client after the system has closed the Connection.

Across service boundaries, transfer data via a stream with a defined lifetime, store in file/object storage if appropriate, or extract the payload per contract before releasing JDBC resources.

## 12. Handling SQLException and unsupported driver cases

All three `Connection.create...` methods may throw `SQLException`. According to Javadoc, if the JDBC driver **does not support** the corresponding LOB type, it may throw `SQLFeatureNotSupportedException`.

```java
try {
    NClob nclob = connection.createNClob();
    try {
        nclob.setString(1, text);
        // Bind to an appropriate NCLOB column.
    } finally {
        nclob.free();
    }
} catch (SQLFeatureNotSupportedException unsupported) {
    // Driver/schema does not support the requested behavior.
    // Choose a solution per contract and actual column type.
}
```

This is an integration snippet requiring `connection`, `text`, and corresponding imports. Do not catch the exception and silently convert Unicode content to ASCII bytes: that can lose data.

### 12.1. Missing driver is a separate failure

`DriverManager.getConnection(...)` or `dataSource.getConnection()` may fail due to URL/credentials/network or a missing driver. That is **not** the same error as `createNClob()` not supporting a data type. Debugging checklist:

1. Was a real Connection obtained?
2. Is the Connection still open?
3. Which driver version is in use?
4. Does the DB have the corresponding `BLOB`, `CLOB`, or `NCLOB` column/data type?
5. Is `createBlob/Clob/NClob` implemented by the driver?
6. Does `setBlob/Clob/NClob` support the current binding approach?
7. Was the stream written/closed at the right time before execution?
8. Have the transaction/locator lifetimes not yet expired?
9. Are DB/column size limits and storage quotas appropriate?

### 12.2. Conditional fallback

If the driver does not support `createBlob` but provides `PreparedStatement.setBinaryStream`, the application **may** switch to stream binding if the data type and driver support it. If `createNClob` is unsupported while the schema uses a normal Unicode CLOB, you **may** use `Clob` or `setCharacterStream` depending on the contract.

**Do not replace `NCLOB` with `BLOB` or arbitrarily convert text to some encoding** just to eliminate an exception. Changing data types requires clearly understanding schema, encoding, and business requirements.

### 12.3. Cleanup when exceptions occur

In Java 17–25, `Blob`/`Clob`/`NClob` are not directly `AutoCloseable`. Therefore, using `finally` to `free` is necessary. If a `free` method can throw, production code should preserve the primary exception and attach release errors as **suppressed exceptions** or use a tested cleanup utility. A "best effort" `free` block that swallows all errors can also hide leaks in sensitive environments.

## 13. Comparing `createBlob` with `ResultSet.getBlob`

| API | When to use | Meaning |
| --- | --- | --- |
| `connection.createBlob()` | Create an empty LOB to write new data | Creates a new BLOB object, not yet containing data |
| `resultSet.getBlob(index)` | Read a BLOB from a column in a result row | Retrieves an already stored BLOB value |
| `connection.createClob()` | Create an empty character LOB | Prepares text data for writing |
| `resultSet.getClob(index)` | Read a CLOB from a query result | Retrieves a stored text LOB |
| `connection.createNClob()` | Create an empty national character LOB | Prepares an NCLOB if supported |
| `resultSet.getNClob(index)` | Read an NCLOB from a query result | Retrieves a national text LOB |

The two directions—**creating** and **reading from the DB**—are not interchangeable. For example:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT file_content FROM documents WHERE id = ?")) {
    ps.setLong(1, documentId);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            Blob saved = rs.getBlob(1);
            if (saved != null) {
                try {
                    try (InputStream in = saved.getBinaryStream()) {
                        // Read/stream content to an appropriate destination.
                    }
                } finally {
                    saved.free();
                }
            }
        }
    }
}
```

This is an **integration** snippet with a `documents` table having a BLOB column. It will not run without a DB, and it checks `saved != null` because the SQL column may be `NULL`. Do not call `getBlob` on a NULL result and then access the stream.

## 14. Practice with images, documents, and Vietnamese data

### 14.1. Storing images/files

If the file is already a small `byte[]`, `createBlob`/`setBytes` is convenient. If the file is large, use `Files.newInputStream` and `setBinaryStream`, or bind the stream directly. Do not convert images to `String` just to store them in a CLOB.

### 14.2. Storing article content

If text is already in a `String` of reasonable size, use `createClob`/`setString` directly. If text can be very large or comes from a Reader, consider `setCharacterStream` or `PreparedStatement.setClob(index, Reader)`.

### 14.3. Storing multilingual names/documents

For Vietnamese, Japanese, or other Unicode data, choose CLOB or NCLOB based on **column type, driver encoding, and database**. In many modern systems, CLOB handles Unicode properly. In others, national character types are required by the schema. `NClob` supports character streams and inherits the Clob API, without needing to manually convert strings to bytes.

### 14.4. When should you avoid LOBs?

For short titles or small descriptions, a `VARCHAR`/`NVARCHAR` matching DB capabilities may be more suitable than a LOB, depending on the DBMS and indexing/query requirements. Do not create Blob/Clob just because any string type can fit there. For large files with CDN/object storage requirements, consider storing metadata in the DB and payloads in object storage instead of LOBs.

**This lesson covers the JDBC LOB API**, rather than prescribing a single storage architecture for every system.

## 15. Production readiness checklist

1. **Verify SQL column:** confirm `BLOB`, `CLOB`, or `NCLOB` actually exists and is supported by the DB.
2. **Check driver:** verify `Connection.createBlob/Clob/NClob` and `PreparedStatement.setBlob/Clob/NClob` work on the deployed version.
3. **Data format:** keep binary as raw bytes; use characters/proper encoding for text.
4. **Do not assume NCLOB is mandatory for all Unicode.**
5. **Newly created LOBs start empty:** write data before binding/executing.
6. **SQL must be parameterized:** never concatenate large bytes/text directly into SQL literals.
7. **JDBC LOB positions start at 1:** distinguish from 0-based Java array offsets.
8. **Close writer/output stream before execute** so data is finalized before the driver consumes it.
9. **Read large LOBs via streams** rather than allocating arrays/strings based on `(int)length()`.
10. **Limit upload size and validate sizes:** prevent unbounded files or quota-exceeding payloads.
11. **Free LOBs:** `free()` for Java 17–25 and Java 26+; `close()` via `AutoCloseable` only when targeting Java 26+.
12. **Connection/statement/result set have their own lifecycles:** close their resources properly.
13. **Do not keep locators across closed transactions/connections** unless the driver explicitly contracts this.
14. **Handle SQLException:** distinguish driver capability errors from DB access/transaction errors.
15. **Check NULL columns:** `ResultSet.getBlob/Clob/NClob` can return `null`.
16. **Test real Unicode data:** Vietnamese, supplementary characters, and long text.
17. **Test non-text binary:** data containing `0x00`, `0xFF`, and high-bit bytes.
18. **Measure performance/memory:** internal buffering may exist even when using streaming APIs.
19. **Test with a real connection pool:** do not detach LOB resources from the borrowed logical connection.
20. **Assess JDK migration:** JDK 26 introduces AutoCloseable LOBs; do not copy try-with-resources LOB code into projects targeting Java 17.

## 16. Common programming mistakes

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Calling `createBlob()` and thinking data is saved in the table | Only creates an empty LOB | Write data, bind `setBlob`, and execute SQL |
| `blob.setBytes(0, bytes)` | LOB positions are 1-based | Use `setBytes(1,bytes)` |
| Using `clob.setAsciiStream` for accented text | ASCII streams do not represent full Unicode | Use `setString`/`setCharacterStream` |
| Using `NClob` solely because text is Vietnamese | Depends on database national charset and schema | Pick column type per DB/driver |
| Forgetting `free()` on Java 17 | LOB may hold temporary resources/locators | `finally { lob.free(); }` |
| Using `try(Blob b=...)` with `--release 17` | Blob does not implement AutoCloseable in Java 17 | Use `free`; try-with-resources for LOBs only on JDK 26+ |
| Calling `free` on LOB before `ps.executeUpdate()` | Driver may still need to read the LOB | Keep LOB valid until execute finishes |
| Calling `connection.close()` before reading `ResultSet.getClob` | Locator may become invalid | Read within connection/transaction scope |
| `(int)blob.length()` then large allocation | Int overflow or OutOfMemoryError | Use `getBinaryStream` and a buffer |
| Saving files via `new String(bytes)` without charset | Alters bytes, corrupts binary data | Use BLOB and raw bytes |
| Ignoring `SQLFeatureNotSupportedException` | Driver does not support the LOB type/method | Check schema/driver, pick valid fallback |
| Converting NCLOB to ASCII when unsupported | May lose characters and information | Use Unicode-capable column/driver or raise error |
| Not closing InputStream/Writer | Resources and buffers are not released | Use try-with-resources for streams |
| Holding LOB in a singleton across requests | Locator's transaction ends, different connection | Do not retain LOB objects across requests |
| Assuming SQL types are identical across all DBMSs | DDL/charsets differ | Test specific schema and driver |
| Not distinguishing bytes/characters | Wrong encoding/length | Use BLOB byte streams, CLOB/NCLOB Reader/Writer |

## 17. Self-check questions

**1. What does `Connection.createBlob()` return and does it automatically INSERT data?**

It returns an **empty** `Blob`. To save it, write data, bind to `PreparedStatement`, and execute a valid SQL statement.

**2. How do BLOB and CLOB differ?**

`Blob` stores **binary bytes**; `Clob` stores **text characters**. Do not coerce a binary file into a String to store in a CLOB.

**3. Does `NClob` have its own `getNCharacterStream()` method?**

No. `NClob extends Clob` and uses character methods like `getCharacterStream()`/`setCharacterStream()`. `PreparedStatement` has `setNClob`/`setNCharacterStream` methods appropriate at the binding layer.

**4. Why is `clob.setString(0,text)` wrong?**

Because JDBC LOB positions are **1-based**; the first character is at `pos=1`.

**5. With a 1 GB file, should you call `Files.readAllBytes` and then `setBytes`?**

Usually not: loading the entire file into an array creates memory pressure. Consider streaming with size limits and testing whether the driver truly streams.

**6. Does `Blob.free()` roll back the transaction?**

No. `free` releases LOB resources and does not replace Connection `commit/rollback`.

**7. Can Java 17 write `try (Blob b = connection.createBlob())`?**

No, `Blob` is not AutoCloseable in Java 17. Java 26 adds this support; Java 17 code uses `free()`.

**8. Can CLOB store Unicode?**

Yes, if the database/driver uses a character encoding that supports that data. There is no universal rule that "Unicode must be NCLOB". Consider the specific schema and driver.

**9. When does `createNClob()` throw `SQLFeatureNotSupportedException`?**

When the JDBC driver does not support the corresponding data type/method per contract; verify DB/driver/SQL column rather than forcing a lossy fallback.

**10. Why does the example allow testing method calls without connecting to a database?**

Because it uses a **dynamic proxy mock** of the JDBC interfaces, illustrating calls, data, and lifecycle. It does not verify whether a real driver or DB supports NCLOB.

**11. Why should reading large data use streams instead of `getSubString(1,(int)length())`?**

Because `length` is a long, payloads can be huge, and a single array/String causes memory pressure or exceeds `int` range. Reader/InputStream supports incremental processing.

**12. Should you close the stream writing into a LOB before or after `ps.executeUpdate()`?**

Normally finish and close the output stream/writer before executing so the data is completely written; then bind/execute, and release the LOB once the driver no longer needs it. Verify details per driver.

## Current official documentation

- [Oracle Java SE 26 — `Connection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `createBlob`, `createClob`, `createNClob`, conditions, and exceptions.
- [Oracle Java SE 26 — `Blob`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Blob.html): binary LOB, `setBytes`, binary streams, `free`, and `close`.
- [Oracle Java SE 26 — `Clob`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Clob.html): text LOB, `setString`, character streams, `free`, and `close`.
- [Oracle Java SE 26 — `NClob`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/NClob.html): national character set SQL type, inherited Clob methods, and resource lifetime.
- [Oracle Java SE 26 — `PreparedStatement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): `setBlob`, `setClob`, `setNClob`, and stream bindings.
- [Oracle Java SE 26 — `ResultSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): `getBlob`, `getClob`, `getNClob`, and SQL NULL.
- [Oracle Java SE 26 — `SQLException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): JDBC error handling.
- [Oracle Java SE 26 — `SQLFeatureNotSupportedException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): driver unsupported feature.
- [Oracle JDK 26 Release Notes — JDBC 4.5 MR](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): `Blob/Clob/NClob` support `AutoCloseable` starting in Java 26.
- [Oracle Java SE 17 — `Blob`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Blob.html): reference for why Java 17-compatible code still uses `free()`.

**Key takeaway:** `Connection.createBlob()`, `createClob()`, and `createNClob()` create **three empty LOB types** for applications to write bytes or characters, then bind to SQL when supported by the driver and schema. **BLOB ≠ CLOB ≠ NCLOB** in data type; JDBC LOB positions start at **1**; merely creating a LOB does not INSERT; manage streams, `free()`, transactions, and connection lifetimes. With **JDK 26+**, LOBs add `AutoCloseable.close()`; when targeting **Java 17+** compatibility, `free()` remains the accurate and current choice.
