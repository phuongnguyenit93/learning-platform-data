# National Character Streams and Large Text Transfer in JDBC (Java 17+)

## 1. The problem: storing and reading large Unicode text from a database

In Java applications, a data column may store multilingual product descriptions, legal documents, article contents, subtitles, drafts, or long text logs. If every write reads the entire file via `Files.readString(...)` and passes it to `PreparedStatement.setString(...)`, the application has to keep a very large `String` in memory. When querying, `ResultSet.getString(...)` also creates a `String` object containing the entire content.

JDBC provides the **national character streams** API group based on `java.io.Reader`, allowing character data to be transferred from a source into the database and read back incrementally. Two central methods:

```java
preparedStatement.setNCharacterStream(2, reader);
Reader content = resultSet.getNCharacterStream("body");
```

This is a **snippet**: `preparedStatement` and `resultSet` must be open JDBC objects, and `reader` must be a valid `Reader`; parameter bind order and column names depend on the actual SQL statement.

**The letter N in national character** relates to SQL/JDBC data types such as `NCHAR`, `NVARCHAR`, `LONGNVARCHAR`, and `NCLOB`. The driver converts from Java's character representation to the database's **national character set** (or vice versa) if supported. Do not infer from the word "national" that every database has a separate N encoding or that VARCHAR cannot store Unicode. Many modern DBs already support Unicode directly in VARCHAR/TEXT with a suitable encoding, and some drivers **do not** support these JDBC N-methods.

### Learning objectives

After this lesson, you will know how to:
1. Decide when to use `setNCharacterStream`/`getNCharacterStream` instead of `setNString`/`getNString`.
2. Distinguish `NCHAR`, `NVARCHAR`, `LONGNVARCHAR`, `NCLOB`, and LOB APIs.
3. Transfer data from a UTF-8 file to a `Reader`, keep the stream open throughout `executeUpdate()`, and close in the right order.
4. Understand the lengthless overload versus the `long length` overload, and distinguish bytes, UTF-16 code units, Unicode code points, and visible characters.
5. Apply `ResultSet` streaming, handle SQL NULL, transactions, unsupported drivers, and test Vietnamese/emoji round-trips.
6. Compile and run a standalone Java 17+ program, then review a real JDBC program requiring a driver and database.

## 2. National SQL types and corresponding Java APIs

Four JDBC type codes are declared in `java.sql.Types`:

| JDBC type | General meaning | Related APIs | Notes |
| --- | --- | --- | --- |
| `Types.NCHAR` | Fixed-length national characters. | `setNString`, `getNString`, `getNCharacterStream`. | Fixed-length columns may incur padding/trailing spaces depending on the DB. |
| `Types.NVARCHAR` | Variable-length national string. | `setNString`, `getNString`, `setNCharacterStream`. | Has length limits per schema/driver. |
| `Types.LONGNVARCHAR` | Long national text. | `setNCharacterStream`, `getNCharacterStream`. | The specific data type in SQL DDL varies by vendor. |
| `Types.NCLOB` | National character large object. | `setNClob`, `getNClob`, `java.sql.NClob`. | Has its own LOB/transaction lifecycle; support varies by driver. |

`Types.NCHAR` and the remaining constants are **JDBC type codes**, not necessarily SQL DDL names you can copy verbatim for every DBMS. PostgreSQL, MySQL, Oracle, SQL Server, and other databases have their own column types, limits, and Unicode mechanisms. Using `NCHAR/NVARCHAR/LONGNVARCHAR/NCLOB` must be based on **schema, metadata, and driver vendor**, rather than assuming a universal SQL DDL.

### 2.1. Comparing the API groups

| Need | API to consider | Characteristics |
| --- | --- | --- |
| Write a short/in-RAM national string | `PreparedStatement.setNString(index, value)` | Accepts `String`; simple, but data must already be in memory. |
| Write national character data from a long text source | `setNCharacterStream(index, Reader)` | Accepts `Reader`, does not require materializing everything into a `String`. |
| Write with a precisely determined length | `setNCharacterStream(index, Reader, long length)` | Informs the driver of expected character count; driver may optimize better. |
| Read national character data as a stream | `ResultSet.getNCharacterStream(index/label)` | Returns `Reader`, may be `null` for SQL NULL. |
| Read moderately sized content into a `String` | `ResultSet.getNString(index/label)` | Materializes string, unsuitable for extremely large payloads. |
| Write an NCLOB column directly from a text stream | `PreparedStatement.setNClob(index, Reader)` | Instructs the driver to transmit data as SQL `NCLOB`. |
| Read an NCLOB column | `ResultSet.getNClob(index/label)` | Returns `NClob`, readable via `getCharacterStream()` and `free()`. |
| Write regular character types, non-N | `setCharacterStream` / `setClob` | Can also store Unicode if DB/driver encoding supports it. |

**Do not equate `setNCharacterStream` with "mandatory Unicode":** Java `Reader` always operates on character data; `setCharacterStream` also takes a `Reader` and can pass Unicode accurately if the column encoding is compatible. `N` is a **SQL national character types** contract, not a direct Java UTF-8 encoding mode.

## 3. setNCharacterStream: passing a Reader into PreparedStatement

JDBC provides two primary overloads:

```java
void setNCharacterStream(int parameterIndex, Reader value)
        throws SQLException;

void setNCharacterStream(int parameterIndex, Reader value, long length)
        throws SQLException;
```

These are **abbreviated API signatures**, not complete source code. With Java 17+, both overloads are supported at the JDBC interface level; a specific JDBC driver may throw `SQLFeatureNotSupportedException` or `SQLException`.

### 3.1. Lengthless overload

```java
try (Reader reader =
        Files.newBufferedReader(inputPath, StandardCharsets.UTF_8);
     PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO localized_docs(doc_id, body) VALUES (?, ?)")) {

    ps.setLong(1, docId);
    ps.setNCharacterStream(2, reader);
    ps.executeUpdate();
}
```

This is a **snippet** inside a method with `Path inputPath`, `long docId`, `Connection connection`, requiring imports `java.nio.file.Files`, `java.nio.charset.StandardCharsets`, `java.io.Reader`, `java.sql.PreparedStatement`. It is not a standalone program.

**How it works:**
1. `Files.newBufferedReader(..., UTF_8)` decodes the UTF-8 text file into `char` data for `Reader`.
2. `ps.setNCharacterStream(2, reader)` binds the reader to the **second** parameter, as JDBC parameter indices start at **1**.
3. `ps.executeUpdate()` runs the SQL statement; the driver may read the reader **at execution time**, not necessarily during binding.
4. `try-with-resources` keeps the reader and statement open throughout execution and closes both upon leaving the block, even if an exception occurs.

**Do not close `reader` immediately after `setNCharacterStream(...)` before calling `executeUpdate()`.** Many drivers read data during execution and will encounter a closed stream.

### 3.2. Overload with length

```java
long declaredLength = ...; // Actual number of characters the Reader will provide.
ps.setNCharacterStream(2, reader, declaredLength);
```

This is an illustrative snippet; `declaredLength` must be accurately determined from the source. **`length` counts stream characters, not UTF-8 file bytes.** Do not pass `Files.size(path)` as length for a UTF-8 file with Vietnamese diacritics or emoji, because `Files.size` returns **bytes**.

Key details to remember:
- `Reader.read(char[])` delivers Java `char` (UTF-16) units. A Unicode code point outside the BMP typically uses **two `char` values** (a surrogate pair).
- `String.length()` counts UTF-16 code units; `String.codePointCount(...)` counts Unicode code points; these are two different quantities.
- `Reader.transferTo(Writer)` returns the number of **Java `char` characters transferred** per the API contract, not UTF-8 bytes.
- According to Javadoc, the `length` of `setNCharacterStream` is the **number of characters** in the parameter data. If it cannot be reliably determined, use the **lengthless** overload; do not rely on byte counts or guess.
- With the length overload, the driver may check if the stream is shorter/longer than declared, throwing an error or truncating per its contract. Test with the real JDBC driver, especially when content contains surrogate pairs/combining marks.

For large file sources, scanning once just to count can cost extra I/O and negate streaming benefits. Check driver docs; some drivers optimize better when length is known, but you should never supply an inaccurate length in exchange for performance.

### 3.3. Reader vs. InputStream

| `Reader` | `InputStream` |
| --- | --- |
| Reads **characters** (`char`). | Reads **bytes**. |
| `Files.newBufferedReader(path, UTF_8)` decodes from bytes. | `Files.newInputStream(path)` supplies raw bytes. |
| Suitable for `setNCharacterStream`, `setNClob`. | Suitable for binary APIs like `setBinaryStream`, `setBlob`. |
| API length is in characters. | Binary API length is in bytes. |

Do not pass an undecoded `InputStream` to `setNCharacterStream`: the signature requires a `Reader`. Likewise, do not use `new String(bytes)` without specifying a charset when data comes from files/network.

## 4. getNCharacterStream: reading national strings incrementally

`ResultSet` provides:

```java
Reader getNCharacterStream(int columnIndex) throws SQLException;
Reader getNCharacterStream(String columnLabel) throws SQLException;
```

These are abbreviated API signatures. The method is designed for `NCHAR`, `NVARCHAR`, and `LONGNVARCHAR`. For SQL `NULL`, it returns **`null`**, not an empty `Reader`.

Proper reading pattern:

```java
try (ResultSet rs = ps.executeQuery()) {
    if (rs.next()) {
        try (Reader reader = rs.getNCharacterStream("body")) {
            if (reader != null) {
                try (Writer out = Files.newBufferedWriter(
                        outputPath, StandardCharsets.UTF_8)) {
                    reader.transferTo(out);
                }
            }
        }
    }
}
```

This is a **snippet**, requiring a configured `PreparedStatement ps`, `Path outputPath`, and imports `ResultSet`, `Reader`, `Writer`, `Files`, `StandardCharsets`. If you want to clearly distinguish "no row" from "SQL NULL", handle them in separate branches according to application policy.

**Lifecycle boundary:** a reader obtained from `ResultSet` is tied to the current row/statement/connection. **Finish reading and close the stream before calling `rs.next()`, calling another getter that might close the stream, or closing `ResultSet`/`Statement`.** Drivers may stream from a server cursor; attempting to retain the reader after returning the connection to the pool easily causes errors.

`Reader.transferTo(writer)` was introduced in Java 10 and works on Java 17+. It transfers characters incrementally without writing a manual `read`/`write` loop; it does not close input or output, so both must use `try-with-resources`.

### 4.1. When to use getNString?

`getNString("body")` is convenient for small-to-medium values that fit well within memory limits. However, with hundreds of MB or GB of text, it materializes the entire content into a large `String` and can increase heap usage/OOM risk. `getNCharacterStream` is generally more appropriate for exports, migrations, or stream processing.

**Do not claim that using streams guarantees O(1) memory across every JDBC driver.** The application may read with a fixed buffer, yet the driver/server sometimes buffers the data or has to materialize/retransmit it in its own way. Only verify memory behavior via benchmarking/heap profiling on the real driver.

## 5. Java Unicode: char, code point, UTF-8 bytes, and user-perceived characters

For multilingual text, four concepts differ:

1. **UTF-8 bytes:** number of bytes on disk/network, depending on characters. `Files.size(...)` for a UTF-8 file returns byte count (also including BOM/newlines if present).
2. **Java UTF-16 code units:** `String.length()` and `char[]` count `char` units.
3. **Unicode code points:** `String.codePoints()` or `codePointCount(...)` count code points, which can differ from `length()` when characters outside the BMP are present.
4. **Grapheme clusters:** user-perceived character clusters, which can consist of multiple code points (base letter + diacritics, emoji sequences); `length()` or code point count does not replace grapheme segmentation.

For example, the string `"Việt Nam 🌏"` has:
- 11 Java UTF-16 `char` units.
- 10 Unicode code points.
- 15 bytes when encoded as UTF-8.

Therefore, do not use `getBytes(UTF_8).length` as `length` when calling `setNCharacterStream(..., long length)`. Even counting code points does not automatically equal the number of `char` values a `Reader` returns. Unicode normalization (NFC/NFD/NFKC/NFKD) is a **separate** design decision from JDBC streaming; do not automatically convert or strip accents in the pipeline just because you are using a national character stream.

## 6. Standalone Java 17+ example: copying a Reader in chunks

To see the difference in units and verify the `Reader`/`Writer` mechanism before integrating JDBC, run the following program **without needing a database or any driver outside the JDK**.

Create the file **`ReaderChunkDemo.java`**:

```java
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;

public final class ReaderChunkDemo {

    public static void main(String[] args) throws Exception {
        String original = "Vi\u1EC7t Nam \uD83C\uDF0F";

        try (Reader source = new StringReader(original);
             StringWriter destination = new StringWriter()) {

            char[] buffer = new char[4];
            long transferred = 0;
            int n;

            while ((n = source.read(buffer)) != -1) {
                destination.write(buffer, 0, n);
                transferred += n;
            }

            String restored = destination.toString();

            System.out.println("text=" + restored);
            System.out.println("codePoints=" +
                    restored.codePointCount(0, restored.length()));
            System.out.println("utf16Units=" + restored.length());
            System.out.println("utf8Bytes=" +
                    restored.getBytes(StandardCharsets.UTF_8).length);
            System.out.println("streamedUnits=" + transferred);
            System.out.println("same=" + original.equals(restored));
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 ReaderChunkDemo.java
java ReaderChunkDemo
```

**Exact stdout**, tested on a modern JDK:

```text
text=Việt Nam 🌏
codePoints=10
utf16Units=11
utf8Bytes=15
streamedUnits=11
same=true
```

Explanation:
- Text with Vietnamese diacritics and emoji is copied **intact**.
- The buffer holds only four `char` values; multiple `read` calls are appended into `StringWriter`.
- `streamedUnits=11` is the number of `char` units read/written, not UTF-8 bytes or code points.
- `same=true` shows that reassembling all `char` values accurately restores the original string, including the emoji surrogate pair.
- `StringWriter` is used for a small demo and holds data in RAM; **do not use it as an export buffer for gigabytes of data**. In real applications, output directly to a controlled `BufferedWriter`/file/network target.

**With JDBC:** we will apply this `Reader` principle to bind parameters or transfer from `ResultSet` to a file, though actual results also depend on the schema and driver.

## 7. Complete Java 17+ JDBC program: writing and exporting national text

The next program **compiles with just the JDK**, but to **execute** it requires a real JDBC driver and database supporting `setNCharacterStream`/`getNCharacterStream`.

### 7.1. Schema prerequisite

Assume the database has the logical table:

```sql
CREATE TABLE localized_docs (
    doc_id BIGINT PRIMARY KEY,
    body LONGNVARCHAR
);
```

**This is illustrative DDL and is not guaranteed to run verbatim on every DBMS.** The `body` column must be a text/large national-character type compatible with the driver and JDBC N APIs; some systems use `NVARCHAR(MAX)`, `NCLOB`, or vendor-specific Unicode text types, each with its own recommended APIs. Do not arbitrarily change `LONGNVARCHAR` to another SQL type without checking the database manual.

If the schema uses **`NCLOB`**, consider `setNClob(..., Reader)` and `getNClob(...)` (covered in section 9) instead of the `LONGNVARCHAR` demo.

### 7.2. File JdbcNationalStreamExample.java

```java
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Properties;

public final class JdbcNationalStreamExample {

    private static void insert(
            Connection connection, long id, Path input)
            throws SQLException, IOException {

        String sql =
                "INSERT INTO localized_docs (doc_id, body) VALUES (?, ?)";

        try (PreparedStatement ps = connection.prepareStatement(sql);
             Reader reader = Files.newBufferedReader(
                     input, StandardCharsets.UTF_8)) {

            ps.setLong(1, id);
            ps.setNCharacterStream(2, reader);

            int rows = ps.executeUpdate();
            if (rows != 1) {
                throw new SQLException(
                        "Unexpected insert count: " + rows);
            }
        }
    }

    private static long export(
            Connection connection, long id, Path output)
            throws SQLException, IOException {

        String sql =
                "SELECT body FROM localized_docs WHERE doc_id = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Document not found: " + id);
                }

                try (Reader reader =
                             rs.getNCharacterStream("body")) {
                    if (reader == null) {
                        throw new SQLException(
                                "Document body is SQL NULL");
                    }

                    try (Writer writer = Files.newBufferedWriter(
                            output, StandardCharsets.UTF_8)) {
                        return reader.transferTo(writer);
                    }
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            System.err.println(
                    "Usage: java JdbcNationalStreamExample "
                    + "<jdbc-url> <id> <input.txt> <output.txt>");
            return;
        }

        long id = Long.parseLong(args[1]);
        Properties login = new Properties();

        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");
        if (user != null) {
            login.setProperty("user", user);
        }
        if (password != null) {
            login.setProperty("password", password);
        }

        try (Connection connection =
                     DriverManager.getConnection(args[0], login)) {

            insert(connection, id, Path.of(args[2]));
            long units =
                    export(connection, id, Path.of(args[3]));

            System.out.println("inserted=true");
            System.out.println("exportedUtf16Units=" + units);
        }
    }
}
```

### 7.3. Running with a suitable driver

Compile Java:

```bash
javac -encoding UTF-8 JdbcNationalStreamExample.java
```

Assuming you have a compatible JDBC driver named `driver.jar` in the same directory, have prepared the table, and set `JDBC_URL` (containing only the DB address, no password), for example on Linux/macOS:

```bash
java -cp ".:driver.jar" JdbcNationalStreamExample \
  "$JDBC_URL" 42 input.txt exported.txt
```

In Windows PowerShell, use the `;` classpath separator and PowerShell environment variables:

```powershell
java -cp '.;driver.jar' JdbcNationalStreamExample $env:JDBC_URL 42 input.txt exported.txt
```

`driver.jar` is a **vendor-dependent JAR placeholder name** that you must replace with the real JAR. Running via Maven/Gradle can use the runtime classpath managed by the build tool. If the DB requires login, the sample reads `DB_USER` and `DB_PASSWORD` from the environment; for production, prefer a secret manager/credential provider over hard-coded passwords or URLs containing secrets.

**Program meaning:**
1. Parameter `<jdbc-url>`: URL of the test database. `<id>` is a new, non-existent primary key; re-running with the same ID may cause a duplicate key error.
2. `input.txt` must be UTF-8 text and may contain Vietnamese/emoji content; the code uses `Files.newBufferedReader(..., UTF_8)`.
3. The input Reader stays open until **after** `ps.executeUpdate()`; the driver may read on demand during execution.
4. After INSERT, the code SELECTs the same ID; `rs.getNCharacterStream("body")` provides the Reader and `reader.transferTo(writer)` exports to `exported.txt`.
5. The output writer is opened via `Files.newBufferedWriter`, which under its default configuration may **create or overwrite/truncate the target file**; only use a safe output path when testing, not important files.
6. The program uses the connection's default auto-commit. In a real service, design transaction/rollback handling and coordinate file I/O errors with DB transactions consistently.
7. This is not a streaming benchmark. The app uses a Reader, but the driver may buffer the entire text; measure in practice for very large data.

**There is no fixed stdout for the real JDBC example:** failure or success depends on the driver, DB connection, column type, SQL permissions, existing keys, encoding, and data size. If everything aligns, the program prints `inserted=true` and `exportedUtf16Units=<number of Java characters transferred>`. Do not state a specific unit count without knowing the file contents.

### 7.4. Notes on transactions and error recovery

If the connection uses `autoCommit=true`, the `INSERT` may commit before the program begins exporting. If the export encounters an I/O error, the written DB row may remain while the file is incomplete. For production workflows needing all-or-nothing behavior:
- Consider an explicit DB transaction and `rollback` on SQL/IO failure.
- Write to a temporary file path, `fsync`, or perform a controlled rename when needed; the DB and filesystem **do not automatically share a distributed transaction** just by being in one Java try-block.
- Do not assume `Files.newBufferedWriter` is an atomic write.
- Use an idempotency key and rerun handling to avoid duplicate keys or unintended file overwrites.
- Close all JDBC resources/Readers before committing when the driver ties LOB streams to the transaction.

## 8. Null, NCHAR/NVARCHAR, and driver limitations

### 8.1. SQL NULL differs from an empty string

`getNCharacterStream(...)` returns **null** when the column is SQL NULL. `""` is a valid empty string value. You must distinguish them:

```java
Reader reader = rs.getNCharacterStream("body");
if (reader == null) {
    // Column has SQL NULL; choose an explicit policy.
} else {
    try (reader) {
        reader.transferTo(writer);
    }
}
```

This is a snippet inside a method with `ResultSet rs` and `Writer writer`; it is not a standalone program. If the application disallows NULL, raise a meaningful error; do not silently write an empty file and lose that information.

To **set SQL NULL** for a national parameter, you can use:

```java
ps.setNull(2, java.sql.Types.NVARCHAR);
```

This is a snippet when the column matches SQL `NVARCHAR`. For NCLOB, use `Types.NCLOB` and check the driver. `setNCharacterStream(index, null)` may have driver-specific behavior; `setNull` makes SQL NULL intent explicit.

### 8.2. Not every DB has a separate national character set

A UTF-8 database can store Vietnamese strings very well in `VARCHAR` or `TEXT`. Yet JDBC `NCHAR` methods might still be unsupported or perform unsuitable conversions. The driver may report:
- `SQLFeatureNotSupportedException`: the overload is not implemented by the driver.
- `SQLException`: DB does not support national character sets, conversion error, column error, or closed statement/connection.
- Maximum length/truncation errors when data exceeds the SQL column limit.
- Source encoding/IO errors before or while the driver reads the stream.

Do not treat `SQLFeatureNotSupportedException` as a sign that "the DB does not support Unicode". When the driver does not support `N` methods while UTF-8/Unicode text columns support `VARCHAR/TEXT`, you can use `setCharacterStream`/`getCharacterStream` according to driver docs, schema, and tests. **Do not automatically fall back to another API inside a catch block without knowing it stores data properly**, as you risk wrong encoding or data loss.

### 8.3. Inspecting JDBC metadata

In situations where mapping decisions must be made dynamically, you can read:
- `ResultSetMetaData.getColumnType(i)` for the JDBC type code of a SELECT column.
- `ResultSetMetaData.getColumnTypeName(i)` for the DB-specific type name.
- `DatabaseMetaData.getColumns(...)` for column info, length, and nullability.
- `DatabaseMetaData.getTypeInfo()` for SQL types advertised by the driver.

Example:

```java
ResultSetMetaData meta = rs.getMetaData();
int typeCode = meta.getColumnType(1);
String vendorType = meta.getColumnTypeName(1);
```

This is a snippet with `rs` being a ResultSet having the corresponding first column. Metadata helps guide mapping, **but is not enough to prove every N-stream overload actually runs correctly**. Integration testing is mandatory for a specific driver/version.

## 9. NCLOB: LOB for national characters

`java.sql.NClob` extends `java.sql.Clob` and represents SQL `NCLOB`. For columns implemented as **NCLOB**, consider the specialized LOB API:

### 9.1. Writing NCLOB from a Reader

```java
try (Reader source = Files.newBufferedReader(
        input, StandardCharsets.UTF_8);
     PreparedStatement ps = connection.prepareStatement(
        "UPDATE localized_docs SET body = ? WHERE doc_id = ?")) {

    ps.setNClob(1, source);
    ps.setLong(2, id);
    ps.executeUpdate();
}
```

This is a snippet when the schema's `body` is genuinely an NCLOB and the driver supports `setNClob(int, Reader)`. Unlike `setNCharacterStream`, `setNClob` **tells the driver that the parameter must be transmitted as NCLOB**. Drivers can optimize LOB uploads differently.

### 9.2. Reading NCLOB and then freeing

```java
NClob lob = rs.getNClob("body");

if (lob != null) {
    try {
        try (Reader reader = lob.getCharacterStream()) {
            reader.transferTo(outputWriter);
        }
    } finally {
        lob.free();
    }
}
```

This is a snippet with `ResultSet rs`, `Writer outputWriter`, and imports `java.sql.NClob`, `java.io.Reader`. `NClob` is an object tied to a SQL LOB; it is valid within the corresponding transaction and has the `free()` method from `Clob` to release resources. Do not retain an `NClob` after the transaction/connection has ended expecting the server to still allow reads.

**Do not confuse `getNCharacterStream` and `getNClob`:** `getNCharacterStream` is described by Javadoc mainly for `NCHAR/NVARCHAR/LONGNVARCHAR`; `getNClob` returns a SQL `NCLOB` object. Choose the method based on schema and driver. Some drivers allow reading NCLOB via another stream, but you must check vendor docs; do not assume all drivers behave identically.

### 9.3. setNClob with length and createNClob

JDBC also provides `setNClob(int, Reader, long length)` and `setNClob(int, NClob)`. `Connection.createNClob()` creates an empty `NClob` when supported by the driver; some drivers lack an implementation and may throw `SQLFeatureNotSupportedException`. With file data already available as a Reader, `setNClob(index, reader)` is usually simpler than creating an NClob in RAM and writing all data into it.

**Do not forget `free()`** for an NClob received or created by the application if the driver attaches resources to it; handle cleanup exceptions per policy while preserving the original error if present.

## 10. Updating via ResultSet.updateNCharacterStream

Besides `PreparedStatement`, some JDBC drivers support **updatable ResultSets**:

```java
rs.updateNCharacterStream("body", reader);
rs.updateRow();
```

This is a snippet with an **updatable** `ResultSet rs` (e.g., `CONCUR_UPDATABLE`); `Reader reader` must stay open until `updateRow()` runs, and the statement/driver must actually support updating national-type columns.

**Important:** `updateNCharacterStream` **only updates the ResultSet's row buffer**; the operation needs `rs.updateRow()` (or `insertRow()` when working on the insert row) to push changes to the database. You cannot rely on calling the updater method alone to assume the DB has committed. With `ResultSet.CONCUR_READ_ONLY`, update operations may be rejected; many drivers also do not support updatable cursors for LOBs. In typical backend systems, `PreparedStatement UPDATE ... SET body=? WHERE id=?` is usually simpler, more portable, and clearer regarding transactions.

If a length overload is needed, `ResultSet.updateNCharacterStream(label/index, Reader, long)` also exists, but you must ensure the length truly matches the source per the driver contract.

## 11. Stream lifecycle and resource closing order

A `Reader` obtained from the database is usually **not an independent copy** of all data. It may pull data via a cursor or driver protocol. Safe rules:

1. **On write:** open the Reader from the file, bind to PreparedStatement, execute `executeUpdate`/`execute` while the Reader is still open, and only then close it.
2. **On read:** after `rs.next()`, call the stream getter and **finish reading completely before** advancing the cursor, calling another getter that could affect the stream, closing the ResultSet/Statement, committing the transaction, or returning the connection to the pool.
3. Use `try-with-resources` for `PreparedStatement`, `ResultSet`, `Reader`, and `Writer`; close resources in reverse order of opening.
4. For LOBs, respect transaction validity; call `NClob.free()` when processing finishes.
5. Do not store a `Reader` as a field or return it from a method after closing `ResultSet`/`Connection`.
6. Do not reuse **the same Reader already read to EOF** across multiple `executeUpdate` calls or batch executions. If re-execution is needed, **open a new Reader** or have a reliable rewindable source.
7. For long downloads/exports, consider timeouts, cancellation, and application backpressure; do not let a connection be held indefinitely.

**Streams do not manage your connection pool for you.** If exporting gigabytes, a physical connection may be held for a very long time, starving other requests. Batch/offline export architectures require pool quotas, timeouts, concurrency limits, and resource usage monitoring.

## 12. Performance: real streaming or only API-level streaming?

### 12.1. Benefits on the application side

If you switch from `Files.readString(path)` to `Files.newBufferedReader(path, UTF_8)`, the application does not need to create a `String` holding the whole file just to bind it to a statement.

When reading, `rs.getNCharacterStream(...)` combined with `reader.transferTo(writer)` does not require creating a large `String` in the business layer. The memory needed for the **application buffer** can remain small and steady depending on your code.

### 12.2. Driver/server may buffer

This **does not guarantee** the driver streams data over the network in small chunks. Some drivers:
- Read and temporarily hold the data before sending.
- Require length to optimize transmission.
- Materialize the entire LOB even though the API returns a Reader.
- Use dedicated network packet buffers, server-side cursors, or temporary storage.

Check docs and benchmark with the exact JDK, driver, DBMS, column type, and data size. Observe **peak heap, GC, DB I/O, latency, throughput, result set size, and connection hold duration**. Do not conclude "O(1) RAM streaming" solely from the API name.

### 12.3. When to use known-length?

If you already have a character source with an accurately pre-computed unit count (e.g., a pre-counted text source), the length overload can help the driver plan reading. However, if the source is a large UTF-8 file, you would have to decode it to count characters per Reader rules—do not pass `Files.size()`.

If the driver supports the lengthless overload well, **the overload without length** avoids an extra read pass and avoids length mismatch errors. Weigh the trade-offs per the JDBC driver documentation.

### 12.4. Batching, transactions, and retries

- With many rows, limit batch size and concurrency. Batches containing multiple stream parameters may have special lifecycles that require driver testing.
- Do not reuse a Reader across batch items or retry attempts once consumed.
- When a transaction fails, the DB may roll back data, but the text source (file/network) does not automatically "rewind".
- For large uploads, design retries/idempotency around primary keys and transaction boundaries; avoid duplicate writes or half-written export files.

## 13. Encoding, international data, and integrity

### 13.1. UTF-8 File → Reader → JDBC N stream → SQL column

```text
File bytes (UTF-8)
        |
Files.newBufferedReader(path, UTF_8)
        |
Java Reader (UTF-16 char units)
        |
PreparedStatement.setNCharacterStream(...)
        |
JDBC driver converts characters per national charset
        |
SQL NCHAR / NVARCHAR / LONGNVARCHAR (if supported)
        |
ResultSet.getNCharacterStream(...)
        |
Reader.transferTo(Writer UTF-8)
        |
File bytes (UTF-8)
```

The diagram only illustrates the pipeline when the driver/schema are compatible; it does not guarantee every database has a separate national charset. `Reader` is not UTF-8 file bytes; it supplies decoded Unicode text.

### 13.2. BOM, malformed input, and normalization

- A file with a UTF-8 BOM, newline style, or mismatched encoding can cause data differences. Decide on an explicit decode/normalize policy.
- `Files.newBufferedReader(..., UTF_8)` may throw `MalformedInputException` when bytes are invalid for the charset. Do not silently decode with the default charset and ignore errors.
- JDBC national streams **do not automatically normalize Unicode NFC/NFD**, do not strip Vietnamese diacritics, and do not guarantee canonically equivalent strings become identical bytes.
- When checking round-trips, compare text/code points or hash **bytes in the same deliberate encoding**; do not merely compare visuals on screen.
- With emoji or characters outside the BMP, test surrogate pair policies, Unicode conversions, and whether the column/driver preserves data intact.
- If the schema/driver enforces limits in bytes or characters, verify the **database's** exact unit; do not extrapolate the `NVARCHAR(100)` limit of one DB to every other DB.

### 13.3. Read back before drawing conclusions

A single successful `executeUpdate()` does not prove multilingual text is preserved accurately in every configuration. Ideally test insert → select → export and compare original vs. export, including accented Vietnamese, CJK, and emoji.

For large files, you can compute hashes on byte streams **after ensuring identical encoding, newline, and normalization policies**. If the pipeline intentionally alters charset or normalization, do not use raw original byte hashes to demand exact matches; instead define equivalence criteria.

## 14. Safe error handling

| Error/incident | Possible cause | Resolution |
| --- | --- | --- |
| `SQLFeatureNotSupportedException` on `setNCharacterStream` | Driver does not support method or national types. | Check driver/version and mapping; consider `setCharacterStream` if Unicode schema fits. |
| Character conversion `SQLException` | DB national charset cannot represent data or driver detects conversion error. | Inspect encoding/schema/data; do not strip emoji/diacritics. |
| Truncation/column length error | Text exceeds column limit. | Use a column type with adequate capacity; test real sizes. |
| Stream closed/IO error on execute | Reader closed before driver finished reading or unreadable source. | Keep Reader open throughout execute; catch/inspect cause. |
| Length overload mismatch | Passing bytes as character count or miscounting surrogate pairs. | Use lengthless overload or measure Reader chars accurately. |
| `getNCharacterStream` returns null | SQL NULL column. | Handle null separately from empty text. |
| Reader error when moving cursor | Reading after `rs.next()`/close or driver allows only one stream. | Finish reading stream before other getters/advancing row. |
| OOM despite using stream | Driver materializes or app collects text into `StringWriter`/String. | Profile driver, use file Writer/buffer, change LOB strategy. |
| Lost Vietnamese accents / corrupted emoji | Charset mismatch, DB collation/type/driver conversion. | Test round-trip with code points and UTF-8. |
| Invalid `NClob` | Holding LOB past transaction or failing to `free()` timely. | Read within transaction, close Reader, and free LOB. |
| Export file truncated at end | Exception mid-transfer, writer flush/close incomplete. | Use temp file + controlled atomic rename when needed. |
| Query SQL injection | Building SQL from user strings. | Use `PreparedStatement` bound parameters, allowlist dynamic identifiers. |

**Do not automatically retry any stream error.** The Reader may already be consumed and the DB transaction state may have changed. Open a fresh source, verify DB state, and design idempotency/rollback before retrying.

### 14.1. Catch SQLFeatureNotSupportedException before SQLException

`SQLFeatureNotSupportedException` is a subclass of `SQLException`:

```java
try {
    ps.setNCharacterStream(2, reader);
    ps.executeUpdate();
} catch (SQLFeatureNotSupportedException e) {
    // Driver unsupported: choose a verified alternative.
} catch (SQLException e) {
    // Other JDBC error: connection, SQL, conversion, truncation...
}
```

This is a snippet inside a method that already has `PreparedStatement ps` and `Reader reader`, requiring imports for both exception classes. For IO errors while `Reader` is being read, the driver may wrap the error and throw `SQLException`; inspect the cause/nextException chain per diagnostic policy without logging sensitive contents.

## 15. Sensitive data and safety during large uploads/downloads

- **Do not use filenames/paths directly from user input** without validation/authorization. Block path traversal; place files in authorized directories and control overwrites.
- **Do not print column contents to logs** just to debug the driver: documents may contain PII, contracts, tokens, or private data.
- **Use `PreparedStatement` with bound params** instead of concatenating SQL with user input; dynamic column/table names must use an allowlist.
- **Limit size, timeouts, and concurrency** to prevent a single request from exhausting the connection pool/disk/heap. Check business max document size before loading.
- **Do not store secrets in JVM arguments/JDBC URLs** if better credential management is available; environment examples are purely illustrative. In production, use a secret manager and secure connection configuration.
- **Do not implicitly treat a stream as virus/data-policy scanning.** If accepting user files, additional application validation/inspection layers are needed.
- **Standardize encoding** at byte boundaries and verify round-trips; internationalization does not mean allowing arbitrary control characters.
- **Separate upload transactions and exports** in real designs; handle partially written output files on failure.

## 16. Driver-based integration testing

Cases to include before using national streams in production:

**Test 1 — API support:** Test `setNCharacterStream`, `getNCharacterStream`, `setNClob`, and `getNClob` with the real driver and column type. Catch `SQLFeatureNotSupportedException` and verify data is not written incorrectly.

**Test 2 — Basic Unicode:** Write/read accented Vietnamese, CJK, and emoji; compare code points before/after.

**Test 3 — NULL vs empty:** Verify `getNCharacterStream` returns null for SQL NULL, while returning a Reader at immediate EOF for an empty string; do not conflate the two states.

**Test 4 — length and no-length:** With a real source, compare the lengthless overload against the exact-length overload. Test wrong lengths in a test environment; observe how the driver reports errors rather than assuming silent truncation.

**Test 5 — Large file:** A few MB → hundreds of MB per SLA; measure peak heap, GC, network, connection hold time, and throughput; check whether the driver buffers.

**Test 6 — Reader lifetime:** Intentionally close the Reader before execute in a test to observe the failure, then fix with properly scoped try-with-resources.

**Test 7 — Cursor lifetime:** Read each row completely before `rs.next()`; verify the Reader is not retained after closing ResultSet.

**Test 8 — Driver-specific type mapping:** Compare national types with regular Unicode text types per vendor schema; do not extrapolate SQL DDL from database A to database B.

**Test 9 — Transaction rollback:** When an error occurs mid-upload/export, ensure row state and file state match policy. Do not assume rollback automatically deletes output files.

**Test 10 — Connection pool and concurrency:** Do not share `ResultSet`/`Reader` across threads; limit simultaneous long exports and test for pool starvation.

**Test 11 — File round-trip:** Read input/output as UTF-8 and compare code points/hashes per newline/normalization policy.

**Test 12 — NClob lifetime:** With drivers supporting NCLOB, read via `NClob.getCharacterStream()` inside the transaction and call `free()`; do not hold LOBs past commit.

## 17. Review questions

**Question 1.** Which Java data type does `setNCharacterStream` use?

**Answer:** `java.io.Reader`, because the target is Unicode character data. Do not pass an `InputStream` of bytes directly to this overload.

**Question 2.** `setNCharacterStream(2, reader, length)`: is `length` the number of bytes in a UTF-8 file?

**Answer:** No. Javadoc states `length` is the number of **characters** in the parameter data. With `Reader`, count character data read, not `Files.size` (bytes).

**Question 3.** Why is `reader.close()` before `ps.executeUpdate()` dangerous?

**Answer:** The driver may read the Reader during execution; at that point the source is already closed and the SQL statement fails or loses data.

**Question 4.** What does `getNCharacterStream` return if the SQL column is NULL?

**Answer:** `null`, which must be distinguished from a Reader containing an empty string.

**Question 5.** Is `getNCharacterStream` completely identical to `getNClob` for NCLOB?

**Answer:** They should not be treated as wholly equivalent. `getNCharacterStream` is intended for `NCHAR/NVARCHAR/LONGNVARCHAR`; `getNClob` returns an `NClob` object with its own LOB lifecycle.

**Question 6.** Why can an app still OOM even when using `Reader`?

**Answer:** The driver may buffer data, or the code itself might collect everything into a `StringWriter`/`String`. A streaming API does not guarantee constant memory at every layer.

**Question 7.** For the file `"Việt Nam 🌏"`, are the counts of UTF-8 bytes, UTF-16 units, and code points equal?

**Answer:** No. The executed example proved them to be **15 bytes**, **11 UTF-16 units**, and **10 code points** respectively.

**Question 8.** When using `ResultSet.updateNCharacterStream`, do you need to call `updateRow`?

**Answer:** Yes, for an updatable ResultSet, the update method only modifies the row buffer; `updateRow` pushes changes to the DB (and transaction commit still depends on the connection).

**Question 9.** If a driver does not support N APIs, does that mean the database cannot store Vietnamese?

**Answer:** No. Some DBs use UTF-8 in `VARCHAR/TEXT`; you can choose regular character stream APIs per vendor docs and testing.

**Question 10.** Why isn't an output file written after SELECT automatically rolled back when a DB transaction fails?

**Answer:** DB transactions do not manage the filesystem. You must design temp files, cleanup, and idempotency separately.

## 18. Implementation checklist

1. **Identify the actual column type** and whether the driver supports JDBC national-character APIs.
2. **Choose the right setter/getter**: `setNCharacterStream/getNCharacterStream` for national strings/long strings, `setNClob/getNClob` for NCLOB if supported.
3. **Use `Reader` with explicit encoding at byte boundaries**, typically `Files.newBufferedReader(path, UTF_8)`.
4. **Keep the Reader open until execution finishes**, and keep the reader from ResultSet open until fully read, before advancing rows/closing the cursor.
5. **Do not use byte size as character length**; prefer the lengthless overload if exact character length is unknown.
6. **Distinguish UTF-8 bytes, UTF-16 chars, Unicode code points, and grapheme clusters**.
7. **Use try-with-resources**, `NClob.free()`, and clear connection/statement lifecycles.
8. **Do not materialize all text into a String** when handling very large data; measure real driver buffering.
9. **Protect schemas and SQL parameters**, never concatenating SQL from untrusted input.
10. **Do not overwrite important output files** and provide cleanup mechanisms on exceptions.
11. **Establish a transaction/idempotency policy** when coordinating DB and filesystem.
12. **Test Unicode round-trips** and SQL NULL/empty cases with the real driver/version.
13. **Limit concurrency, size, and timeouts** to protect the connection pool and disk.
14. **Do not use legacy/obsolete APIs**; the `Reader`, `PreparedStatement`, `ResultSet`, `NClob`, and `Types` APIs in this lesson remain supported in Java 17+.

## 19. Official API documentation

- [Java SE 17 — PreparedStatement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html) — `setNCharacterStream`, `setNClob`, `setNString`, JDBC parameter binding.
- [Java SE 17 — ResultSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/ResultSet.html) — `getNCharacterStream`, `getNString`, `getNClob`, `updateNCharacterStream`.
- [Java SE 17 — NClob](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/NClob.html) — national CLOB contract and lifecycle.
- [Java SE 17 — Types](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Types.html) — `NCHAR`, `NVARCHAR`, `LONGNVARCHAR`, `NCLOB`.
- [Java SE 17 — Reader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Reader.html) — `read`, `close`, `transferTo`.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html) — `newBufferedReader`/`newBufferedWriter` with explicit charset.
- [Java SE 17 — SQLFeatureNotSupportedException](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html) — driver functionality unavailable.
- [Java SE 25 — PreparedStatement](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html) — verifying the API remains supported in modern JDKs.
