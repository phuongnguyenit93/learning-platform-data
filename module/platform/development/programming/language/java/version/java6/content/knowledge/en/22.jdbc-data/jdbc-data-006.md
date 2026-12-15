# Stream Overloads Without Mandatory Length in JDBC

## 1. Why does JDBC need lengthless stream overloads?

In a Java application, a SQL value is sometimes a short string or a `byte[]` already sitting in memory. However, with images, PDF files, log records, long text, data from a pipeline, or incrementally generated content, **reading everything to count bytes or characters before saving** can consume excessive RAM, be slow, or be infeasible.

JDBC can accept data via:

- `java.io.InputStream` — **byte** source: images, PDFs, binary files; also specialized ASCII byte streams.
- `java.io.Reader` — **decoded Unicode character** source: text data, CLOB/NCLOB.
- `java.sql.PreparedStatement` — bind data to `?` placeholders in SQL.
- `java.sql.CallableStatement` — bind parameters of stored procedures/functions if supported by the driver and DB.
- `java.sql.ResultSet` — update column values in an **updatable result set**.

**JDBC 4.0 (Java SE 6)** added overloads allowing streams/readers to be passed **without pre-declaring the number of bytes/characters**. These APIs **remain supported in Java SE 26** and work from Java 17+.

~~~java
// When the source length is known:
ps.setBinaryStream(2, input, knownByteCount);

// When length is unknown or you do not want to pre-calculate it:
ps.setBinaryStream(2, input);
~~~

This is an **excerpt**; variables `ps` (`PreparedStatement`), `input` (`InputStream`), and `knownByteCount` (`long`) must be provided by the calling code.

The second form is a **two-parameter overload**, not a special option for `length=-1`. The driver can consume data until **EOF**. However, **omitting length does not mean there are no limits, no buffering, or that it is always faster**. The driver may buffer the entire stream depending on protocol and implementation.

### Learning outcomes

After this lesson, you will:

1. Correctly recognize the lengthless overloads in `PreparedStatement`, `CallableStatement`, and `ResultSet`.
2. Choose `InputStream` or `Reader` based on data type, SQL column type, and encoding.
3. Use `setBinaryStream`/`setBlob` or `setCharacterStream`/`setClob`/`setNClob` in the right situations.
4. Keep streams open until the driver finishes executing, close resources properly, and handle errors.
5. Understand risks regarding EOF, timeouts, unbounded sources, batching, incomplete driver support, and transactions.
6. Run a **Java 17+** mock JDBC test and compile an example using a real `DataSource`.

## 2. Still-applicable API history

The lengthless overloads in `PreparedStatement` such as `setAsciiStream(int, InputStream)`, `setBinaryStream(int, InputStream)`, `setCharacterStream(int, Reader)`, `setNCharacterStream(int, Reader)`, `setBlob(int, InputStream)`, `setClob(int, Reader)`, and `setNClob(int, Reader)` are marked **Since: 1.6** in Oracle Javadoc, i.e., **Java 6 / JDBC 4.0**.

| Contract | Era | Modern usage |
| --- | --- | --- |
| Stream setters taking `int length` | Present in JDBC versions prior to 4.0 | Still exist |
| Many stream setters taking `long length` and **no length** | **JDBC 4.0 / Java 6** | Continue to be used in modern Java |
| JDBC `Connection/Statement/ResultSet` as `AutoCloseable` for try-with-resources | **JDBC 4.1 / Java 7** | Recommended in Java 17+ |
| `InputStream.readAllBytes`, `transferTo` | **Java 9+** | Useful for testing/downloads, not a JDBC requirement |
| `Reader.transferTo` | **Java 10+** | Useful for mock tests |
| Current JDBC in Java SE 26 | JDBC 4.5 | Includes valid APIs from JDBC 4.0 |

**Do not use `PreparedStatement.setUnicodeStream` in new code.** It is deprecated; to pass Unicode text into SQL, use a `Reader` decoded with the proper charset and `setCharacterStream`/`setClob` matching the schema.

**Distinguish the timeline:** the Java 17+ example in this lesson uses try-with-resources, without claiming that is a Java 6 feature. Using newer APIs for resource management does not change the JDBC 4.0 origin of the lengthless overloads.

## 3. Key PreparedStatement overloads

| Lengthless signature | Source | SQL meaning |
| --- | --- | --- |
| `setAsciiStream(int, InputStream)` | ASCII bytes | Send ASCII characters, typically for long text types |
| `setBinaryStream(int, InputStream)` | Binary bytes | Generic binary stream; driver maps by SQL type |
| `setCharacterStream(int, Reader)` | Java characters | Unicode text stream |
| `setNCharacterStream(int, Reader)` | Java characters | SQL national-character data |
| `setBlob(int, InputStream)` | Binary bytes | Explicitly specifies SQL `BLOB` |
| `setClob(int, Reader)` | Java characters | Explicitly specifies SQL `CLOB` |
| `setNClob(int, Reader)` | Java characters | Explicitly specifies SQL `NCLOB` |

The first `int` argument is the **1-based parameter index**, corresponding to the order of `?` placeholders in `PreparedStatement`. It is not a 0-based Java array index.

Illustrative example of three forms:

~~~java
ps.setBlob(2, blobInput);                   // No length needed.
ps.setBlob(2, blobInput, exactByteCount);   // Known length (long).
ps.setCharacterStream(3, textReader);       // No character length needed.
~~~

**This is an excerpt** with variables declared outside. Do not call two `setBlob` calls on the same parameter 2 as two parts of one insert; they are **different overload choices**.

### 3.1. setBinaryStream or setBlob?

Both accept `InputStream`, but their intent differs:

- `setBinaryStream` sends a generic binary stream for binary/long binary types.
- `setBlob` explicitly informs the driver that the parameter belongs to SQL type **BLOB**. The driver can avoid guessing the type and pick a BLOB-appropriate transfer strategy.
- For BLOB columns, usually choose `setBlob` if supported by the driver. For binary/VARBINARY columns, `setBinaryStream` may be chosen.
- There is no guarantee of identical performance/compatibility across every database. One driver might support one method while not supporting the other.

To find the right mapping, consult the **SQL column type and driver documentation**, rather than inferring solely from Java `InputStream`.

### 3.2. setCharacterStream, setClob, and setNClob

Three overloads accept `Reader` yet differ in SQL semantics:

- `setCharacterStream` is the general way to pass text via `Reader`; the driver chooses the mapping based on schema.
- `setClob` explicitly indicates SQL `CLOB`.
- `setNClob` explicitly indicates SQL `NCLOB`; `setNCharacterStream` is for corresponding national-character data.

**Vietnamese/emoji does not force using NClob.** Many DBMSs provide text/CLOB columns with Unicode encoding. Choose based on schema, driver, and real data testing, not by which language the characters belong to.

### 3.3. setAsciiStream is only for ASCII

Do not pass accented UTF-8 or emoji through an ASCII setter just because it also takes bytes. Suppose the string `Tiếng Việt` is UTF-8 encoded: the data contains multiple bytes above 0x7F, so it is no longer pure ASCII.

Appropriate handling of Unicode text:

~~~java
try (Reader reader = new java.io.StringReader("Tiếng Việt 🎯")) {
    ps.setCharacterStream(1, reader);
    ps.executeUpdate();  // Driver processes Reader before the source closes.
}
~~~

This is an **excerpt**. `ps` must remain open and be closed in an outer scope. For UTF-8 files, use `Files.newBufferedReader(file, StandardCharsets.UTF_8)` instead of manually converting to ASCII.

### 3.4. setNull differs from an empty stream

- SQL NULL: `ps.setNull(2, java.sql.Types.BLOB)` (or corresponding SQL type).
- Empty stream: `ps.setBlob(2, new ByteArrayInputStream(new byte[0]))`.

These **are not the same value**. Behavior regarding zero-length BLOB/CLOB acceptance must also be tested per DBMS. With a Java `null` literal, the overloads `setBlob(index, Blob)` and `setBlob(index, InputStream)` can cause overload resolution ambiguity; use `setNull` for SQL NULL.

## 4. No-length means reading data from the current position to EOF

Stream data **has positional state**. Once you read some bytes/chars, they do not magically reappear when bound to JDBC.

~~~text
InputStream / Reader (current position)
              |
       ps.setBlob(2, source)
              |
       ps.executeUpdate()
              |
       Driver may read/chunk/buffer
              |
              v
           Stream EOF
              |
              v
        SQL parameter value
~~~

JDBC **does not guarantee the driver starts reading at the exact same moment** across all implementations: some read immediately in the setter, while others read during `execute/executeUpdate/executeBatch`. Therefore, portable code must **keep the source open until execution finishes**.

### Lifetime rules

1. Open the source before binding, and keep it open until execution succeeds/fails and the driver no longer needs it.
2. Do not call `close` immediately after `setBlob` before calling `executeUpdate`.
3. Do not count bytes by reading through once and then passing a source sitting at EOF.
4. Do not reuse the same stream for two parameters or multiple batch entries without creating a new source or valid reset.
5. The application is responsible for closing `InputStream`/`Reader` with try-with-resources; do not assume the driver closes them automatically.
6. When reading data from `ResultSet.getBinaryStream/getCharacterStream`, process while `ResultSet`/`Connection` are still open.
7. A mid-stream error must lead to explicit error/transaction handling, never silently writing partial data while reporting success.

**Counterexample:**

~~~java
InputStream in = java.nio.file.Files.newInputStream(path);
ps.setBlob(2, in);
in.close();             // Wrong: may close before driver reads.
ps.executeUpdate();
~~~

This is an **intentionally wrong** snippet. `path`/`ps` are supplied by the caller. The fact that it might work with an eager-buffering driver does not make it a portable contract.

**Correct approach:**

~~~java
try (InputStream in = java.nio.file.Files.newInputStream(path)) {
    ps.setBlob(2, in);
    ps.executeUpdate();       // Source remains open during execution.
}
~~~

This is an excerpt with `ps` already open and closed outside. In the complete repository code in section 7, connection, statement, and stream are all properly closed.

## 5. Runnable Java 17+: testing all seven lengthless overloads

To focus on API signatures, we use a **dynamic proxy simulating `PreparedStatement`**. The mock records bound sources and reads them only at `executeUpdate()`. It **does not connect to a database**, has no real SQL, and **does not prove** any vendor driver supports BLOB/CLOB/NCLOB.

Save as `LengthlessStreamsDemo.java`:

~~~java
import java.io.*;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.sql.*;
import java.util.*;

public final class LengthlessStreamsDemo {
    static final class Binding {
        final String method;
        final Object source;

        Binding(String method, Object source) {
            this.method = method;
            this.source = source;
        }
    }

    static final class FakeStatement implements InvocationHandler {
        final Map<Integer, Binding> inputs = new LinkedHashMap<>();
        final Map<Integer, Object> saved = new LinkedHashMap<>();
        boolean closed;

        PreparedStatement proxy() {
            return (PreparedStatement) Proxy.newProxyInstance(
                    PreparedStatement.class.getClassLoader(),
                    new Class<?>[]{PreparedStatement.class}, this);
        }

        @Override public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            String name = method.getName();
            switch (name) {
                case "setAsciiStream":
                case "setBinaryStream":
                case "setCharacterStream":
                case "setNCharacterStream":
                case "setBlob":
                case "setClob":
                case "setNClob":
                    require(!closed, "statement closed");
                    require(args != null && args.length == 2,
                            name + " must be the no-length overload");
                    inputs.put((Integer) args[0], new Binding(name, args[1]));
                    return null;
                case "executeUpdate":
                    require(!closed, "statement closed");
                    for (Map.Entry<Integer, Binding> entry : inputs.entrySet()) {
                        Object source = entry.getValue().source;
                        Object value;
                        if (source instanceof InputStream stream) {
                            value = stream.readAllBytes();
                        } else if (source instanceof Reader reader) {
                            StringWriter writer = new StringWriter();
                            reader.transferTo(writer);
                            value = writer.toString();
                        } else {
                            throw new SQLFeatureNotSupportedException("Unknown source");
                        }
                        saved.put(entry.getKey(), value);
                    }
                    return 1;
                case "close": closed = true; return null;
                case "isClosed": return closed;
                default:
                    throw new SQLFeatureNotSupportedException("Fixture: " + name);
            }
        }
    }

    static void require(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        byte[] binary = {0, 1, (byte) 255, 10};
        String unicode = "Tiếng Việt 🎯";
        FakeStatement fake = new FakeStatement();

        try (PreparedStatement ps = fake.proxy();
             InputStream raw = new ByteArrayInputStream(binary);
             InputStream blob = new ByteArrayInputStream(binary);
             Reader text = new StringReader(unicode);
             Reader clob = new StringReader(unicode);
             InputStream ascii = new ByteArrayInputStream(
                     "ASCII only".getBytes(StandardCharsets.US_ASCII));
             Reader national = new StringReader(unicode);
             Reader nclob = new StringReader(unicode)) {
            ps.setBinaryStream(1, raw);
            ps.setBlob(2, blob);
            ps.setCharacterStream(3, text);
            ps.setClob(4, clob);
            ps.setAsciiStream(5, ascii);
            ps.setNCharacterStream(6, national);
            ps.setNClob(7, nclob);
            require(ps.executeUpdate() == 1, "executeUpdate");
        }

        require(fake.inputs.size() == 7, "wrong number of overloads");
        require(Arrays.equals(binary, (byte[]) fake.saved.get(1)), "binary");
        require(Arrays.equals(binary, (byte[]) fake.saved.get(2)), "blob");
        require(unicode.equals(fake.saved.get(3)), "character");
        require(unicode.equals(fake.saved.get(4)), "clob");
        require("ASCII only".equals(new String((byte[]) fake.saved.get(5),
                StandardCharsets.US_ASCII)), "ascii");
        require(unicode.equals(fake.saved.get(6)), "ncharacter");
        require(unicode.equals(fake.saved.get(7)), "nclob");
        require(fake.closed, "PreparedStatement not closed");

        System.out.println("no-length-setters=" + fake.inputs.size());
        System.out.println("binary-bytes=" + ((byte[]) fake.saved.get(1)).length);
        System.out.println("blob-bytes=" + ((byte[]) fake.saved.get(2)).length);
        System.out.println("character-utf16-units=" + unicode.length());
        System.out.println("clob-text=" + fake.saved.get(4));
        System.out.println("ascii-text=" + new String(
                (byte[]) fake.saved.get(5), StandardCharsets.US_ASCII));
        System.out.println("national-text=" + fake.saved.get(6));
        System.out.println("nclob-text=" + fake.saved.get(7));
        System.out.println("statement-closed=" + fake.closed);
        System.out.println("tests=PASS");
    }
}
~~~

### 5.1. Running the example

~~~bash
javac -encoding UTF-8 --release 17 LengthlessStreamsDemo.java
java LengthlessStreamsDemo
~~~

**Exact stdout** run on OpenJDK 24 with `--release 17`:

~~~text
no-length-setters=7
binary-bytes=4
blob-bytes=4
character-utf16-units=13
clob-text=Tiếng Việt 🎯
ascii-text=ASCII only
national-text=Tiếng Việt 🎯
nclob-text=Tiếng Việt 🎯
statement-closed=true
tests=PASS
~~~

### 5.2. Why is a mock still valuable?

- The line `no-length-setters=7` plus assertions verify **seven setters accept exactly two arguments** (`parameterIndex` + source).
- `binary` preserves exact 4 bytes, including 0 and 255; no text conversion occurs.
- The Unicode value `Tiếng Việt 🎯` is checked with `String.equals`. `unicode.length()==13` is **UTF-16 code units**, not UTF-8 bytes or grapheme count.
- ASCII is read using `StandardCharsets.US_ASCII`.
- The mock reads sources only at `executeUpdate`, clearly illustrating why streams must not be closed early.
- `statement-closed=true` confirms try-with-resources invokes `close()`.

**Mandatory limitation to remember:** the mock intentionally uses `InputStream.readAllBytes` and `Reader.transferTo` for easy assertions, **not as a suggestion to read entire production BLOBs into RAM**. Real drivers may send chunks or buffer with different strategies. There is no database, transaction, SQL schema, network, or vendor-specific error in this test.

## 6. InputStream, Reader, and byte count vs. character count

For a UTF-8 file:

~~~text
File bytes (UTF-8)  -- Files.newBufferedReader(file, UTF_8) --> Reader
                                      |
                                      v
                             setCharacterStream / setClob
                                      |
                                      v
                           SQL text column (driver mapping)
~~~

Concepts to distinguish:

| Measurement | What does it count? | Valid as length for InputStream? |
| --- | --- | --- |
| `Files.size(path)` | File **bytes** | Possibly, if the file is stable and the length contract is in bytes |
| `String.length()` | **UTF-16 code units** | No |
| `String.codePointCount(...)` | Unicode code points | No |
| `Reader` reading Java characters | Characters/chars from Reader | Not equivalent to byte count |
| `InputStream.available()` | Estimate of bytes readable immediately without blocking | **Not the total byte count** |
| Grapheme clusters | User-perceived characters | Not a JDBC length |

For example, `Tiếng Việt 🎯` has an emoji outside the BMP, so `String.length()` can differ from the code point count; UTF-8 byte count differs even further. **Do not use `Files.size(path)` as `length` for `setCharacterStream(..., Reader, long)`** on UTF-8 text.

The lengthless overload avoids miscounting or pre-reading the source just to compute length. However, if a driver optimizes using length and the exact length is known, you may still choose the length-based overload with `InputStream` byte count or `Reader` character count per contract.

### 6.1. Do not use available() to pass length

~~~java
int wrongLength = input.available(); // Not the total number of bytes in the stream.
ps.setBinaryStream(1, input, wrongLength);
~~~

This is a **counterexample snippet**. `available()` does not return total length and can be 0 even for a stream with remaining data. For sources of unknown length, use the lengthless overload when supported by the driver.

### 6.2. ASCII does not replace UTF-8

An `InputStream` containing UTF-8 bytes of Vietnamese text is **not** an ASCII stream. If you want to store text:

~~~java
try (Reader reader = java.nio.file.Files.newBufferedReader(
        file, java.nio.charset.StandardCharsets.UTF_8)) {
    ps.setCharacterStream(1, reader);
    ps.executeUpdate();
}
~~~

This is an **excerpt**; `ps` must be declared/closed outside. If you want to store **exact original UTF-8 bytes** without text conversion, use a binary column and `setBinaryStream/setBlob`, with the difference that the column will not carry SQL text semantics.

### 6.3. National character types are not required by default

`setNCharacterStream` and `setNClob` fit national-type columns when supported by the DB/driver. Many modern DBs use UTF-8 or native Unicode for regular text/CLOBs. Inspect the schema, driver documentation, and test. **Do not turn "supports Vietnamese" into "must use setNClob".**

## 7. Repository example using DataSource and real files

`RealStreamRepository` is production-oriented code using currently supported JDBC APIs. It:

- Uploads a binary file via lengthless `setBlob(index, InputStream)`.
- Uploads a decoded UTF-8 file via lengthless `setClob(index, Reader)`.
- Downloads a BLOB via `ResultSet.getBinaryStream` while the cursor is open.

**Note:** the example only **compiles**; it cannot execute SQL without a vendor `DataSource` and matching schema. `documents(id, payload)` must have a compatible BLOB column; `notes(id, body)` must have a compatible CLOB/text column. Exact DDL depends on the DBMS.

File `RealStreamRepository.java`:

~~~java
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.sql.*;
import java.util.Objects;
import javax.sql.DataSource;

public final class RealStreamRepository {
    private final DataSource source;

    public RealStreamRepository(DataSource source) {
        this.source = Objects.requireNonNull(source);
    }

    public int uploadBlob(long id, Path path) throws SQLException, IOException {
        try (Connection c = source.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "INSERT INTO documents(id, payload) VALUES (?, ?)");
             InputStream in = Files.newInputStream(path)) {
            ps.setLong(1, id);
            ps.setBlob(2, in);       // JDBC 4.0, no declared length
            return ps.executeUpdate();
        }
    }

    public int uploadClob(long id, Path path) throws SQLException, IOException {
        try (Connection c = source.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "INSERT INTO notes(id, body) VALUES (?, ?)");
             Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            ps.setLong(1, id);
            ps.setClob(2, reader);   // JDBC 4.0, no character length
            return ps.executeUpdate();
        }
    }

    public void downloadBlob(long id, Path destination)
            throws SQLException, IOException {
        try (Connection c = source.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT payload FROM documents WHERE id = ?")) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) throw new SQLException("Document not found");
                try (InputStream in = rs.getBinaryStream("payload")) {
                    if (in == null) throw new SQLException("Payload is SQL NULL");
                    try (OutputStream out = Files.newOutputStream(destination)) {
                        in.transferTo(out);
                    }
                }
            }
        }
    }
}
~~~

Compile:

~~~bash
javac -encoding UTF-8 --release 17 RealStreamRepository.java
~~~

**Compiled successfully on OpenJDK 24 with `--release 17`.** The file has no `main`; **there is no fixed stdout** and no claim of testing against a real database.

### 7.1. Resource closing order

With:

~~~java
try (Connection c = source.getConnection();
     PreparedStatement ps = c.prepareStatement(sql);
     InputStream in = Files.newInputStream(path)) {
    ps.setBlob(2, in);
    ps.executeUpdate();
}
~~~

Java closes in reverse order **in → ps → c** after the block finishes. Thus the source remains open during execution. If `source` is a pooled `DataSource`, `c.close()` may return the logical connection to the pool rather than closing the physical socket; do not retain it beyond the scope.

This is an excerpt with `source`/`sql`/`path` supplied by the caller. In production, restrict file read permissions and payload sizes, and manage exceptions/transactions and timeouts.

### 7.2. Downloads must be processed while ResultSet is open

`ResultSet.getBinaryStream("payload")` returns an `InputStream` tied to the `ResultSet`/`Connection`. Never return that stream from the repository after closing the cursor. Finish reading while the `ResultSet` is open; that is why `downloadBlob` uses nested try-with-resources.

When `getBinaryStream` returns `null`, the column may be SQL NULL. When `rs.next()==false`, there is no row. Those two states are distinct.

**Target file safety:** `Files.newOutputStream(destination)` by default may create or truncate the file. Production code must validate paths, write permissions, non-overwrite policies, and use a temp file/atomic publish when large downloads might abort mid-way.

### 7.3. Use the same transaction if performing multiple inserts

The two upload methods in the example each obtain their own `Connection` and use default transaction behavior; **they are not a shared transaction**. If business logic needs to write a document, metadata, and log together in one transaction, pass a shared `Connection`/transaction context per design or use a transaction manager. Handle commit/rollback before closing and ensure idempotency on retry.

## 8. CallableStatement and ResultSet also have lengthless overloads

### 8.1. CallableStatement by parameter name

`CallableStatement` extends `PreparedStatement`. Besides index-based setters, it provides overloads taking **`String parameterName`**, for example:

| CallableStatement | Meaning |
| --- | --- |
| `setAsciiStream(String, InputStream)` | ASCII |
| `setBinaryStream(String, InputStream)` | Binary |
| `setCharacterStream(String, Reader)` | Text |
| `setNCharacterStream(String, Reader)` | National character text |
| `setBlob(String, InputStream)` | BLOB |
| `setClob(String, Reader)` | CLOB |
| `setNClob(String, Reader)` | NCLOB |

Whether named parameters are supported depends on the driver/stored procedure. Do not assume every DB supports parameter names or that all overloads share identical semantics.

### 8.2. ResultSet.update... with index or column label

With an **updatable ResultSet**, you can use `updateAsciiStream`, `updateBinaryStream`, `updateCharacterStream`, `updateNCharacterStream`, `updateBlob`, `updateClob`, and `updateNClob` **without passing length**. The first argument is a column index (`int`) or column label (`String`).

Unlike `PreparedStatement` binding, cursor updates require a `ResultSet` created with **`CONCUR_UPDATABLE`**, positioned on a valid row, and calling `updateRow()` (or `insertRow()` when adding a row) to write changes. `DatabaseMetaData.supportsResultSetConcurrency(type, mode)` can guide feature gating, yet a specific SQL query/driver may still disallow updates.

Do not call `rs.updateBlob("payload", stream)`, close the `ResultSet` without `updateRow()`, and assume the data was saved. When updatable cursors are hard to make portable, SQL `UPDATE ... WHERE id = ?` via `PreparedStatement` with parameterized SQL is usually easier to manage.

### 8.3. Compile-only file checking both API families

File `MoreStreamOverloads.java`:

~~~java
import java.io.InputStream;
import java.io.Reader;
import java.sql.*;

public final class MoreStreamOverloads {
    public static void bindNamed(CallableStatement cs, InputStream bytes,
                                 Reader text) throws SQLException {
        cs.setAsciiStream("ascii_param", bytes);
        cs.setBinaryStream("binary_param", bytes);
        cs.setCharacterStream("text_param", text);
        cs.setNCharacterStream("national_param", text);
        cs.setBlob("blob_param", bytes);
        cs.setClob("clob_param", text);
        cs.setNClob("nclob_param", text);
    }

    public static void updateCursor(ResultSet rs, InputStream bytes,
                                    Reader text) throws SQLException {
        rs.updateAsciiStream("ascii_column", bytes);
        rs.updateBinaryStream("binary_column", bytes);
        rs.updateCharacterStream("text_column", text);
        rs.updateNCharacterStream("national_column", text);
        rs.updateBlob("blob_column", bytes);
        rs.updateClob("clob_column", text);
        rs.updateNClob("nclob_column", text);
    }
}
~~~

Compile:

~~~bash
javac -encoding UTF-8 --release 17 MoreStreamOverloads.java
~~~

**PASS** when compiled with OpenJDK 24 using `--release 17`. **There is no `main()`, no stored procedure call, and no real database.**

**Especially important:** this file **intentionally reuses the same stream/reader across multiple setters purely so the compiler verifies signatures**; it is not a valid execution workflow. In production, pass **independent, still-open, properly positioned sources** for each parameter/column. Do not invoke `executeBatch()/updateRow()` on the fixture above since the same stream would be consumed multiple times.

### 8.4. Reading from ResultSet differs from updating via ResultSet

~~~text
Writing with PreparedStatement:
InputStream/Reader -> set... -> executeUpdate() -> Database

Writing with updatable ResultSet:
InputStream/Reader -> update... -> updateRow() -> Database

Reading data:
Database -> ResultSet.getBinaryStream()/getCharacterStream()
         -> InputStream/Reader -> application / file
~~~

`ResultSet.getBinaryStream` and `getCharacterStream` are already **getters that require no length**; do not confuse them with the lengthless setter overloads added in JDBC 4.0.

## 9. Length or no length: choose by driver capability and workload

Oracle Javadoc notes that **drivers sometimes operate more efficiently when the length is known**. For example, with a stable binary file:

~~~java
long byteCount = java.nio.file.Files.size(path);
try (InputStream in = java.nio.file.Files.newInputStream(path)) {
    ps.setBinaryStream(2, in, byteCount);
    ps.executeUpdate();
}
~~~

This is an excerpt with an open `PreparedStatement ps`. Passing a reliable length can help the driver pre-allocate or choose a favorable protocol, though **the file might change** between `Files.size` and reading, so an immutable source or integrity check is needed.

### 9.1. When length is unknown

Use the lengthless overload if supported by the driver:

~~~java
ps.setBlob(2, input);
ps.executeUpdate();
~~~

The source may come from a producer/pipe or a `Reader` after UTF-8 decoding; do not read everything into a `byte[]`, `String`, or unnecessary temp file just to obtain a length.

### 9.2. Yet lengthless does not guarantee memory savings

The driver might:

- Buffer the entire source to calculate length.
- Send chunks if the database protocol allows.
- Use temporary files in the JVM/driver/server.
- Convert encodings between `Reader` and the SQL text column.
- Not support the overload and throw `SQLFeatureNotSupportedException`.
- Exhibit different performance between `setBlob` and `setBinaryStream`.

**Do not claim "no-length = zero-copy" or "always faster".** Benchmark the real driver with large payloads, measuring heap, native memory, temp disk, network throughput, latency, and DB LOB limits.

### 9.3. Small data can use setString/setBytes

For small data already in RAM, `setString` or `setBytes` is usually simpler. You do not have to wrap a few characters in `StringReader`/`ByteArrayInputStream` just to use stream overloads. Choose based on schema/driver and memory constraints.

## 10. Security, size limits, and stream errors

### 10.1. Unknown length must not become unlimited upload

For untrusted sources, you need:

1. Business-enforced size limits right at HTTP/file ingestion, with abort/cutoff mechanisms if the stream exceeds the cap.
2. Per-tenant upload quotas and concurrency limits.
3. Layered timeouts (source I/O, DB statement, connection, network); do not assume JDBC query timeout interrupts every `InputStream`.
4. Validation of data types, content, schema, and file read permissions; do not trust filenames/Content-Types alone.
5. Storing checksums/hashes or counting actual bytes sent when integrity must be guaranteed.
6. Atomic publish/transactions/rollbacks and idempotency handling if an upload is interrupted.
7. Avoiding logging BLOB contents, PII, secrets, or JDBC credentials.
8. Limits on temp files if the driver or application must spool data.

### 10.2. IOException and SQLException

- `Files.newInputStream/newBufferedReader` can throw `IOException` upon opening.
- A stream can throw `IOException` mid-transfer. The driver may wrap source errors into a `SQLException` with cause.
- The driver/DB may throw `SQLException` due to data type, length, quota, connection, SQL, or transaction issues.
- Unsupported overloads can throw `SQLFeatureNotSupportedException`.

**Do not swallow errors:**

~~~java
try {
    ps.setNClob(1, reader);
} catch (java.sql.SQLFeatureNotSupportedException ignored) {
    // WRONG: ignoring the error and still executing can write wrong/missing data.
}
ps.executeUpdate();
~~~

This is a counterexample, not a standalone source file. If national CLOB support is needed and the driver lacks it, choose a **specified fallback tested against the exact schema**, or return a clear error.

### 10.3. Premature EOF or already consumed stream

A lengthless setter reads until EOF. If a file is truncated or the stream already lost its prefix, JDBC cannot tell "there should have been 20 MB more" unless the application enforces another contract. For critical uploads, compare expected size/checksum and verify data **read back** from the database.

If the upload succeeds yet downstream detects a hash mismatch, do not just trust `executeUpdate()==1`; inspect the real data and clean up/roll back per transaction.

### 10.4. Do not reuse streams for executeBatch

`PreparedStatement` may hold multiple batch entries until `executeBatch`. A single stream may already be at EOF when the driver reads the second entry. Create **a fresh source** for each record, keep its lifetime valid until consumed by the driver, or organize batches around small data. Do not assume `mark/reset` is always supported.

### 10.5. Output files on download

`Files.newOutputStream(destination)` by default can **create or truncate** a file, and if the download fails the file may be incomplete. For important content, download into a **temporary file**, verify the checksum, and then publish/rename once complete. Prevent path traversal and enforce file permissions.

## 11. Test plan with a vendor database

The mock in section 5 checks Java signatures; verifying real behavior requires an official/supported database and JDBC driver.

| Test | Purpose |
| --- | --- |
| **Binary round-trip** | Upload bytes 0, 255, random; download and compare SHA-256 |
| **Unicode round-trip** | Vietnamese, emoji, combining marks via Reader/CLOB |
| **Empty vs SQL NULL** | 0-length stream differs from `setNull` |
| **Driver support** | `setBlob/setClob/setNClob` and `SQLFeatureNotSupportedException` |
| **Known vs unknown length** | Same payload; measure latency/memory and verify data |
| **Source I/O failure** | Stream throws IOException mid-way: error, rollback, cleanup |
| **Very large payload** | Measure heap, temp files, disk quota, statement/network timeouts |
| **Updatable ResultSet** | `update...` + `updateRow()` + SELECT readback |
| **Batch** | Independent source per entry, exception/partial update handling |
| **Transactions** | Commit/rollback multiple related uploads, idempotent retry |
| **Download** | `getBinaryStream`/`getCharacterStream` within ResultSet lifetime |
| **Security** | Max size, path read/write permissions, concurrent upload quotas |

### 11.1. Distinguishing mock tests from integration

- `LengthlessStreamsDemo`: **executed**, asserting seven overloads and mock data.
- `RealStreamRepository`: **compiled**, code requiring a vendor database and schema to run SQL.
- `MoreStreamOverloads`: **compiled**, only verifying `CallableStatement` and `ResultSet` signatures.
- **No database round-trip results were produced in this lesson**; do not use the mock to claim a driver supports zero-copy streaming or SQL NCLOB.

### 11.2. Do not assert only affected row counts

`executeUpdate()==1` does not prove the payload suffered no charset corruption, truncation, or conversion bug. `SELECT` back, use `ResultSet.getBinaryStream()/getCharacterStream()`, check content/hash, and verify SQL NULL vs. empty stream.

## 12. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `SQLFeatureNotSupportedException` | Driver lacks lengthless/national type support | Check driver docs, match schema, use tested fallback |
| Corrupted Vietnamese text | Using ASCII setter or wrong Reader decoding | `Reader` with UTF-8 and Unicode-compatible column |
| Empty upload | Stream already read to EOF before binding | Open fresh source / preserve position |
| "Stream closed" error on execute | Source closed after setter | Close after execute using try-with-resources |
| Large upload spikes RAM | Driver buffers unknown-length value | Measure in practice, set limits, consider length-known overload |
| Wrong length | Using `available()` or byte size for Reader | Use the right metric or lengthless overload |
| Corrupted BLOB | Converting bytes through String | Keep binary InputStream / SQL type |
| Wrong Vietnamese CLOB | Unsuitable charset / DB conversion | `Files.newBufferedReader(..., UTF_8)` and test DB |
| ResultSet update does not alter DB | Forgot `updateRow`, read-only cursor | Use updatable cursor or SQL UPDATE |
| Batch writes duplicate/empty data | Reusing one stream | Separate source per batch entry |
| ResultSet stream closed early | Closing ResultSet/connection before finishing reads | Consume within open scope |
| SQL NULL confused with empty | Using empty stream for null value | `setNull` per column type |
| Incomplete upload reported as success | Premature EOF, no hash check | Check size, hash, readback |
| Calling `setNClob` for Vietnamese text | Confusing Unicode with national SQL type | Choose by schema/driver; CLOB/text often suffices |
| Mock PASS treated as DB proof | Mock sends no SQL | Vendor integration tests |
| Claiming try-with-resources is Java 6 | Added in JDBC 4.1 / Java 7 | Explain timeline accurately |
| Code uses `setUnicodeStream` | Deprecated API | Replace with Reader-based methods |

## 13. Self-assessment questions

**1.** How does `setBlob(index, InputStream)` differ from `setBlob(index, InputStream, long)`? — One does not require the caller to supply length, while the other takes a byte count. Drivers may optimize better when length is known.

**2.** Can `Files.size(file)` be used as the length of a UTF-8 `Reader`? — No: that is bytes, not characters. Use the lengthless Reader overload or count characters accurately.

**3.** Can `setAsciiStream` replace every `setCharacterStream`? — No: ASCII is not general Unicode/UTF-8. Text with accents/emoji should use a `Reader` and appropriate SQL text column.

**4.** Why must the stream stay open until `executeUpdate`? — The driver may consume the source at execution time; closing after the setter can cause read failures or missing data.

**5.** Are `setBlob` and `setBinaryStream` completely identical? — No. `setBlob` specifies SQL BLOB, while `setBinaryStream` is generic binary; mapping/performance can differ by driver.

**6.** Is `setNClob` always required for Vietnamese? — No. Depending on SQL column type/driver, many DBs store Unicode properly in regular CLOB/text columns.

**7.** Does `ResultSet.updateBinaryStream` save the row immediately? — No; it requires an updatable ResultSet, valid cursor, and `updateRow`/`insertRow` per mode, with proper transaction handling.

**8.** Does unknown length mean unlimited uploads are allowed? — No. The application must enforce byte limits, timeouts/quotas, and integrity checks.

**9.** Is an empty stream the same as SQL NULL? — No. SQL NULL requires `setNull` or the corresponding null API.

**10.** Can one `InputStream` be reused across two executions? — Not portably. After consumption it may be at EOF; reopen or create independent sources.

**11.** Why doesn't `LengthlessStreamsDemo` passing prove PostgreSQL/MySQL supports `NCLOB`? — Because it is just a dynamic proxy mock reading the source itself, with no driver or database.

**12.** Why does Javadoc still mention length-based overloads? — Because drivers can sometimes operate more efficiently when length is known; compare per real driver/schema/workload.

### Exercises

1. Feed 1 MiB of binary data into the mock, asserting all bytes intact with no character encoding applied.
2. With `"Cộng hòa Việt Nam 🌏"`, compare UTF-8 bytes, UTF-16 units, and code points; test a lengthless Reader.
3. Pre-read n bytes from a stream before binding, observing the mock receives only the remaining portion.
4. Design an `InputStream` wrapper enforcing byte limits/timeouts to protect uploads from untrusted sources.
5. Against a sandbox database, upload a BLOB, download it, and compare SHA-256 digests.
6. Upload a CLOB with Vietnamese + emoji and verify text round-trip.
7. Benchmark lengthless vs. length-known overloads on an unchanged file.
8. Test a DB that does not support `NCLOB` and handle the unsupported feature cleanly.
9. Use an updatable ResultSet if supported by your vendor, update stream + `updateRow`, and `SELECT` back.
10. Test SQL NULL distinct from an empty BLOB, checking with `ResultSet.wasNull()`.

## 14. Authoritative current references

- [Java SE 26 — PreparedStatement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): all lengthless, length-known, BLOB/CLOB overloads and driver performance notes.
- [Java SE 26 — CallableStatement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/CallableStatement.html): overloads by parameter name.
- [Java SE 26 — ResultSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): lengthless `update...` and `getBinaryStream/getCharacterStream`.
- [Java SE 26 — Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): lifecycle, transactions, and statement creation.
- [Java SE 26 — DatabaseMetaData](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DatabaseMetaData.html): updatable ResultSet capabilities.
- [Java SE 26 — SQLFeatureNotSupportedException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): unsupported contract.
- [Java SE 26 — SQLException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): SQLState, exception chaining.
- [Java SE 26 — javax.sql.DataSource](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): common connection factory.
- [Java SE 26 — java.sql package summary](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/package-summary.html): history across JDBC versions.
- [Java SE 17 — PreparedStatement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html): source reference for `javac --release 17`.
- [Java SE 26 — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): `newInputStream`, `newBufferedReader`, `size`.
- [Java SE 26 — InputStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html): `available`, `transferTo`, and stream lifecycle.
- [Java SE 26 — Reader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Reader.html): Java characters, `transferTo`.

**Key takeaway:** JDBC **lengthless** stream overloads are a tool for binding `InputStream`/`Reader` into SQL when byte/character counts are unknown. Choose methods based on **data type/SQL column**, keep sources open through execution, close resources properly, limit uploads, and handle errors. Do not treat "no length passed" as a promise of zero buffering or universal database support; perform **round-trip integration tests** on your specific driver and DBMS.
