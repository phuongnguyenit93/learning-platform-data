# Checking Size Limits and Character Encoding Conversion in JDBC

In the **Large Data** chapter, a text string "100 characters" long can occupy more than 100 bytes, a file read with the exact byte count can still decode Vietnamese incorrectly, and a column declared `VARCHAR(100)` is not guaranteed to store everything the application considers valid. When data scales to tens of megabytes or gigabytes, mismatches between **character count, byte count, character encoding, column limits, and transfer mechanisms** can cause data truncation, transcoding errors, or excessive memory consumption.

With **JDBC**, Java applications access relational databases through drivers and `DataSource`, using `PreparedStatement` for parameterized SQL, `ResultSet` to read results, and transactions to ensure consistency. This lesson focuses on **measuring size accurately**, **controlling encoding/decoding**, and **choosing the right JDBC methods when data is large**.

After this lesson, you will be able to:

- Distinguish `String.length()`, Unicode code points, user-perceived characters, and encoded byte counts.
- Read `COLUMN_SIZE`, `CHAR_OCTET_LENGTH`, and driver-reported limits; identify which metadata values are only advisory.
- Detect data that cannot be encoded in the chosen character set, avoiding silent character substitution.
- Use `setString()`/`getString()` for text, `setBytes()`/`getBytes()` for binary data, and stream APIs for large content.
- Check size errors, encoding errors, memory limits, and scenarios requiring rollback or retry.

## 1. "Size" Has Several Different Units

A piece of text data can be measured in multiple ways:

| Measurement | Meaning | API example |
| --- | --- | --- |
| **UTF-16 code units** | Number of 16-bit code units in a Java string | `String.length()` |
| **Unicode code points** | Number of Unicode code points | `String.codePointCount(0, s.length())` |
| **Grapheme clusters** | User-perceived character clusters, possibly spanning multiple code points | Requires proper Unicode segmentation handling |
| **Encoded bytes / octets** | Number of bytes after encoding with a specific charset | `CharsetEncoder` or `getBytes(charset)` |
| **SQL column limit** | Characters or bytes allowed by the DBMS per declaration and type semantics | `DatabaseMetaData.getColumns(...)`, DBMS documentation |
| **Transfer/buffer limit** | Driver, protocol, packet, heap, and timeout limits | Driver configuration/docs and real measurements |

These numbers **do not necessarily match**.

For example:

| String | `String.length()` | Code points | UTF-8 bytes | Notes |
| --- | ---: | ---: | ---: | --- |
| `ABC` | 3 | 3 | 3 | ASCII |
| `é` (precomposed Unicode, U+00E9) | 1 | 1 | 2 | One code point |
| `e◌́` (letter e + combining acute accent U+0301) | 2 | 2 | 3 | Usually rendered as one grapheme cluster |
| `😀` | 2 | 1 | 4 | One non-BMP code point, two UTF-16 code units |
| `A😀` | 3 | 2 | 5 | Three UTF-16 units, two code points |

The `e◌́` example in the table represents a string with **two code points** `U+0065` and `U+0301`; the dotted circle is shown only to make the combining mark visible. In code, this string can be written as `"e\u0301"`.

### Measuring in Java

~~~java
import java.nio.charset.StandardCharsets;

String text = "A😀";

int utf16Units = text.length(); // 3
int codePoints = text.codePointCount(0, text.length()); // 2
int utf8Bytes = text.getBytes(StandardCharsets.UTF_8).length; // 5

System.out.printf(
    "UTF-16 units=%d, code points=%d, UTF-8 bytes=%d%n",
    utf16Units, codePoints, utf8Bytes
);
~~~

`String.length()` **does not return byte count** and is not always the count of user-perceived characters. Java exposes `String` as a sequence of UTF-16 units, regardless of how the JVM optimizes internal representation.

`getBytes(StandardCharsets.UTF_8)` is suitable for measuring strings **already validated as well-formed**. If a string contains unpaired surrogates or must be encoded into a charset that cannot represent a character, convenience encoding APIs may **silently substitute invalid characters**. For paths requiring strict data preservation, use `CharsetEncoder` with `CodingErrorAction.REPORT` as in Section 4.

## 2. Data Path and Where Character Encoding Conversions Happen

When receiving a file or API call and storing it into a text column, data typically traverses these steps:

~~~mermaid
flowchart LR
    A["Input bytes<br/>UTF-8 / source charset"] --> B["Explicit charset decoding<br/>into Java String"]
    B --> C["PreparedStatement<br/>setString / setCharacterStream"]
    C --> D["JDBC driver<br/>and wire encoding"]
    D --> E["DBMS<br/>column charset/encoding"]
    E --> F["ResultSet<br/>getString/getCharacterStream"]
    F --> G["Java String<br/>and output encoding if needed"]
~~~

Each stage carries distinct risks:

1. **Wrong input decoding:** Bytes of a UTF-8 file get read as Windows-1252, producing `CafÃ©` instead of `Café` (*mojibake*). Once a corrupted string is constructed, saving via JDBC `setString()` can still succeed while the stored data is already wrong.
2. **Incompatible connection/DBMS encoding:** The column or connection uses an encoding unable to represent emoji or special characters; the driver/DBMS may reject, replace characters, or convert per configuration policy.
3. **Column limits:** Text data is valid Unicode yet exceeds the character or byte limit enforced by the DBMS.
4. **Resource limits:** Payload is valid yet too large for the Java heap, packets, driver buffers, transaction logs, or server memory.

**Note:** JDBC **has no single universal standard API** to force every DBMS to use UTF-8 server-side. Client/server encoding can depend on the driver, connection properties, and DBMS. Always inspect driver documentation and charset/collation settings on the target database.

### Charset differs from collation

- **Charset/encoding** determines how characters are represented as or converted into bytes.
- **Collation** determines string comparison/sorting rules, which can affect case sensitivity, diacritic sensitivity, or Unicode equivalence.
- **Normalization** (`NFC`, `NFD`, etc.) is the Unicode representation normalization rule. Two visually identical strings can differ in code point counts, byte counts, and comparison outcomes.

Do not treat collation settings as proof that input/output encoding is accurate. If business logic requires Unicode normalization, define when normalization occurs and measure/check sizes **after normalization**.

## 3. Discovering Published Limits with JDBC Metadata

Existing column limits are commonly queried via `DatabaseMetaData.getColumns(...)`, obtained from `Connection.getMetaData()`.

Notable fields:

| Metadata field | Meaning |
| --- | --- |
| `DATA_TYPE` | SQL type code per `java.sql.Types`, e.g., `VARCHAR`, `NVARCHAR`, `CLOB`, `BLOB` |
| `TYPE_NAME` | Type name advertised by the DBMS/driver |
| `COLUMN_SIZE` | Length or precision, **must be interpreted according to data type** |
| `CHAR_OCTET_LENGTH` | Maximum length in **bytes** for character types, when reported |
| `DECIMAL_DIGITS` | Scale/fractional digits for applicable numeric types, not bytes |
| `NULLABLE`, `IS_NULLABLE` | Whether the column permits `NULL` |
| `COLUMN_DEF` | Default value when reported |

For instance, a `title VARCHAR(100)` column might report `COLUMN_SIZE = 100`. For character types, this usually relates to character count, while `CHAR_OCTET_LENGTH` gives a published byte limit. However, **not every DBMS uses the same length semantics**: some distinguish `BYTE` vs `CHAR` in declarations, enforce total row byte limits, or support per-column charsets.

### Example reading column metadata

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ColumnSizeInspector {
    private ColumnSizeInspector() {}

    public record ColumnLimit(
        String typeName,
        int jdbcType,
        Integer declaredSize,
        Integer maxCharBytes
    ) {}

    public static ColumnLimit findTitle(Connection conn)
            throws SQLException {
        DatabaseMetaData meta = conn.getMetaData();

        // Example: documents table, title column; substitute catalog/schema
        // for your actual environment.
        try (ResultSet rs = meta.getColumns(
                conn.getCatalog(), null, "documents", "title")) {
            if (!rs.next()) {
                throw new SQLException(
                    "Metadata not found for documents.title"
                );
            }

            String typeName = rs.getString("TYPE_NAME");
            int jdbcType = rs.getInt("DATA_TYPE");

            int size = rs.getInt("COLUMN_SIZE");
            Integer declaredSize = rs.wasNull() ? null : size;

            int bytes = rs.getInt("CHAR_OCTET_LENGTH");
            Integer charBytes = rs.wasNull() ? null : bytes;

            return new ColumnLimit(
                typeName, jdbcType, declaredSize, charBytes
            );
        }
    }
}
~~~

In real deployments:

- The third and fourth parameters of `getColumns()` are **patterns**, where `%` and `_` act as wildcards. To match literal names containing wildcards, escape them with `getSearchStringEscape()` and verify returned names.
- Values can be SQL `NULL`, so call `wasNull()` immediately after `getInt()`. An unreported value **differs from an actual 0**.
- Catalog, schema, table-name case folding, and metadata permissions depend on the DBMS. An empty result does not necessarily prove the table does not exist.
- For `CHAR_OCTET_LENGTH`, metadata shows the published limit; computing byte counts for concrete data still depends on the actual charset.
- For `BLOB` and `CLOB`, `COLUMN_SIZE` may not carry the same meaning as for `VARCHAR`; consult the DBMS's storage/LOB specifications.

### Other limits from `DatabaseMetaData`

~~~java
DatabaseMetaData meta = connection.getMetaData();

int maxCharLiteral = meta.getMaxCharLiteralLength();
int maxBinaryLiteral = meta.getMaxBinaryLiteralLength();
int maxSqlLength = meta.getMaxStatementLength();
int maxRowBytes = meta.getMaxRowSize();

System.out.println("SQL character literal: " + maxCharLiteral);
System.out.println("SQL binary literal: " + maxBinaryLiteral);
System.out.println("SQL statement length: " + maxSqlLength);
System.out.println("Maximum row size: " + maxRowBytes);
~~~

For many `getMax...()` methods in JDBC, `0` means **no limit or limit unknown**, not an actual limit of zero.

**Crucial distinction:** SQL literal limits (`getMaxCharLiteralLength()`) relate to writing literals directly inside SQL text. They are **not equivalent** to size limits for values bound via `PreparedStatement` `?` placeholders, nor do they determine individual `VARCHAR`/`CLOB` column limits. `getMaxStatementLength()` also does not directly state the maximum file size transferable via `setBinaryStream()`.

## 4. Strict Character Encoding Conversion to Avoid Losing Characters

When reading data from files or external systems, **you must know or reliably determine the source charset**. Never assume all bytes are UTF-8.

### 4.1. Encoding `String` in error-reporting mode

`String.getBytes(charset)` may replace unencodable characters or invalid surrogate sequences. To preserve data fidelity, use `CharsetEncoder` with `CodingErrorAction.REPORT`:

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.Charset;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;

public final class StrictEncoding {
    private StrictEncoding() {}

    public static byte[] encode(String value, Charset charset)
            throws CharacterCodingException {
        ByteBuffer encoded = charset.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(value));

        byte[] bytes = new byte[encoded.remaining()];
        encoded.get(bytes);
        return bytes;
    }
}
~~~

Example:

~~~java
import java.nio.charset.StandardCharsets;

String message = "Cà phê ☕";

byte[] utf8 = StrictEncoding.encode(
    message, StandardCharsets.UTF_8
);

System.out.println("Code points: "
    + message.codePointCount(0, message.length()));
System.out.println("UTF-8 bytes: " + utf8.length);
~~~

`CharsetEncoder` can throw `MalformedInputException` when encountering invalid UTF-16 sequences, or `UnmappableCharacterException` when a character cannot be represented in the chosen charset.

**Limitation of this example:** This method allocates a `byte[]` holding all encoded data, suitable for validating **short or medium strings**. For multi-gigabyte documents, never call it just to measure size; use streaming APIs.

### 4.2. Decoding bytes with a confirmed charset

If input bytes are UTF-8, decode strictly as follows:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] source)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(source))
        .toString();
}
~~~

Do not pick a charset merely because data "looks right when displayed." Invalid bytes may have been replaced with `�` without users noticing; re-exporting the text file will fail to recover the original content.

For multi-gigabyte files, use `InputStreamReader` with a `CharsetDecoder` in `REPORT` mode to decode via streaming (see Section 6).

### 4.3. When should you not transcode?

For images, PDF documents, videos, ZIP archives, encryption keys, or any **non-text** binary payload, never apply `new String(bytes, charset)` or `getBytes(charset)` for storage. Decoding/encoding can alter bytes and corrupt the payload.

Instead:

- Use `setBytes()` or `setBinaryStream()` to write into an appropriate binary type.
- Use `getBytes()` or `getBinaryStream()` when reading back.
- Compare byte sizes and checksums when verifying integrity.

A `BLOB` column holds bytes with no inherent "Unicode charset"; only when business logic explicitly decides to decode it as text do you need a charset.

## 5. Checking Limits Before `setString()`

Suppose a table has a character column `documents.title` declared with size 100. A sound validation flow:

1. Inspect type and `COLUMN_SIZE`/`CHAR_OCTET_LENGTH` via metadata.
2. Verify the DBMS/column **character length** rule (characters, bytes, or another unit) and actual encoding.
3. If the application normalizes Unicode, normalize **before measuring**.
4. Measure character and byte counts using the verified rules; do not treat Java `String.length()` as bytes or code points.
5. Reject payloads clearly exceeding known limits; send valid data through `PreparedStatement` so the DBMS performs final enforcement.
6. Handle `SQLException`s that may occur due to charsets, byte/row limits, constraints, or resource limits.

### Pre-check pattern for a UTF-8 column counting length by characters

The snippet below applies when it is **verified** that the text column enforces a Unicode code point limit and the encoding evaluated for bytes is UTF-8. This is an early check; it **does not replace** DBMS constraints and is not a universal rule across all DBMSs.

~~~java
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;

public final class TitleValidator {
    private TitleValidator() {}

    public static void validate(
            String title,
            Integer maxCodePoints,
            Integer maxEncodedBytes
    ) throws CharacterCodingException {
        if (title == null) {
            throw new IllegalArgumentException("title must not be null");
        }

        int codePoints =
            title.codePointCount(0, title.length());

        if (maxCodePoints != null && maxCodePoints > 0
                && codePoints > maxCodePoints) {
            throw new IllegalArgumentException(
                "title exceeds allowed character count"
            );
        }

        byte[] utf8 = StrictEncoding.encode(
            title, StandardCharsets.UTF_8
        );

        if (maxEncodedBytes != null && maxEncodedBytes > 0
                && utf8.length > maxEncodedBytes) {
            throw new IllegalArgumentException(
                "title exceeds byte limit"
            );
        }
    }
}
~~~

`ColumnSizeInspector.findTitle(...)` can supply published limits **after** verifying they match the column's semantics. Never blindly assign every `COLUMN_SIZE` to `maxCodePoints`: for instance, some DBMSs support `VARCHAR2(100 BYTE)` declarations or have specialized semantics.

In Java, `codePointCount` is also not always equal to **grapheme cluster** count; this matters when UIs enforce limits on "user-visible characters." If UI validation uses grapheme clusters, use an appropriate Unicode segmentation algorithm; the database may measure by different rules. Document both limit layers separately in product contracts.

### Measuring with SQL on specific DBMSs

In PostgreSQL, when a string is represented as `text` and the server uses UTF-8, you can compare:

~~~sql
SELECT
    char_length(?::text) AS characters,
    octet_length(?::text) AS bytes;
~~~

Bind the **same value** to both placeholders via `PreparedStatement.setString()`. `char_length` returns the character count as understood by the DBMS; `octet_length` returns the byte count of the text representation used by the DBMS.

On MySQL, the typical equivalent is:

~~~sql
SELECT CHAR_LENGTH(?) AS characters,
       LENGTH(?) AS bytes;
~~~

`LENGTH` in MySQL returns byte count, whereas in another DBMS it may mean something else. **Do not treat these functions as universally portable SQL.** Use syntax matching the actual database management system, factoring in connection/server charsets and collations.

## 6. Streaming Large Text Using `Reader` and `setCharacterStream()`

For megabytes or gigabytes of text, the following puts heavy pressure on the heap:

~~~java
String wholeFile = Files.readString(path, StandardCharsets.UTF_8);
preparedStatement.setString(2, wholeFile);
~~~

`Files.readString` allocates a string containing the entire content. Holding input bytes, constructing the `String`, and re-encoding to bytes in the driver can push peak memory to several times the original file size.

When supported by the column/driver, prefer `setCharacterStream()`:

~~~java
import javax.sql.DataSource;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class LargeTextWriter {
    public static void save(
            DataSource source, long documentId, Path utf8File
    ) throws Exception {
        // Strict UTF-8 decoding; malformed bytes fail reading.
        var decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

        try (Connection conn = source.getConnection();
             Reader text = new InputStreamReader(
                 Files.newInputStream(utf8File), decoder);
             PreparedStatement ps = conn.prepareStatement(
                 "INSERT INTO documents (id, body) VALUES (?, ?)")) {

            ps.setLong(1, documentId);
            ps.setCharacterStream(2, text); // JDBC 4+, length omitted.
            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                    "Failed to insert exactly one document"
                );
            }
        }
    }
}
~~~

In this example, column `documents.body` must be a text type large enough and suited to the DBMS in use (such as CLOB or a large text type). DDL syntax for this type is not uniform across DBMSs.

**Understand the limits of streaming:**

- `setCharacterStream(index, Reader)` is the JDBC overload for unknown length, yet **some drivers or DBMS versions may restrict support** and buffer content client-side. Test actual behavior and memory usage.
- The `setCharacterStream(index, Reader, long length)` overload takes **length in characters provided by `Reader`**, not file byte count. Never pass `Files.size(path)` as `length` when text contains multi-byte UTF-8 characters; data can be truncated or fail.
- If the driver requires a length, determine the exact character count per the API/driver contract, or pre-count via a read pass; never pass byte estimates.
- `Reader` must remain open throughout the time the driver needs to consume the stream. Do not close `Reader` right after `setCharacterStream()` before calling `executeUpdate()`.
- If the driver/DBMS does not support lengthless streams or imposes LOB limits, choose compatible APIs/features per driver documentation.

### Reading large text via `getCharacterStream()`

~~~java
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

static void exportText(
        Connection conn, long documentId, Path output
) throws Exception {
    String sql = "SELECT body FROM documents WHERE id = ?";

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setLong(1, documentId);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new IllegalArgumentException(
                    "Document not found"
                );
            }

            try (Reader in = rs.getCharacterStream("body");
                 Writer out = Files.newBufferedWriter(
                     output, StandardCharsets.UTF_8)) {
                if (in == null) {
                    throw new IllegalStateException("body is SQL NULL");
                }
                in.transferTo(out);
            }
        }
    }
}
~~~

`getCharacterStream()` returns a `Reader` for text, enabling stream processing when supported by the driver. Finish reading before closing `ResultSet`, `PreparedStatement`, and `Connection`. With some drivers, transactions must stay open while reading a LOB; this depends on the DBMS and LOB locator implementation.

**Never equate streaming APIs with a guarantee of "never using much memory":** drivers may still buffer. Verify memory, duration, driver limits, and realistic payload sizes. When exporting to files, if a mid-stream error occurs, the target file may contain partial output: write to a temporary file and rename upon completion when business rules require atomic outputs.

## 7. Large Binary Data: Use `InputStream`, Never Convert to `String`

For PDFs, images, ZIPs, or media files:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void saveBinary(
        Connection conn, long fileId, Path file
) throws Exception {
    long sizeInBytes = Files.size(file);

    try (InputStream in = Files.newInputStream(file);
         PreparedStatement ps = conn.prepareStatement(
             "INSERT INTO binary_files (id, payload) VALUES (?, ?)")) {

        ps.setLong(1, fileId);
        ps.setBinaryStream(2, in, sizeInBytes);

        if (ps.executeUpdate() != 1) {
            throw new SQLException("Failed to store file");
        }
    }
}
~~~

`setBinaryStream(index, stream, long length)` accepts **byte count**, unlike `setCharacterStream` which takes length in characters. For a source file unmodified during transfer, `Files.size` works well as byte length; if the file changes while being read, the driver may fail or stored data may become inconsistent. Ensure a stable source snapshot when needed.

Querying back:

~~~java
try (ResultSet rs = ps.executeQuery()) {
    if (rs.next()) {
        try (InputStream in = rs.getBinaryStream("payload")) {
            if (in != null) {
                Files.copy(in, outputPath);
            }
        }
    }
}
~~~

This export snippet assumes `ps` was created and executed beforehand, and `outputPath` is an application-controlled path. `Files.copy` can fail if the target file already exists; handle replacement or temp-file writing per application policy.

**When to use what?**

| Content type | JDBC write | JDBC read | Charset conversion? |
| --- | --- | --- | --- |
| Short `VARCHAR` | `setString` | `getString` | Handled by driver/DBMS per text type |
| `CLOB` or very large text | `setCharacterStream`, `setClob` when supported | `getCharacterStream`, `getClob` | Yes, if source/destination is text |
| `BLOB` or binary file | `setBinaryStream`, `setBlob` when supported | `getBinaryStream`, `getBlob` | **No** |
| Small byte array | `setBytes` | `getBytes` | No, unless business logic intentionally decodes |
| `NVARCHAR`/`NCLOB` | `setNString`/`setNCharacterStream` when driver supports | `getNString`/`getNCharacterStream` | Per national type semantics and DBMS |

Some DBMSs use large text types instead of `CLOB` and do not support all National Character Set (`N*`) APIs. Avoid assuming `Types.NVARCHAR` or `setNString` is available on every driver.

## 8. Detecting Size Errors, Encoding Errors, and Truncation

Common failures include:

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| `SQLException` writing a long string | Exceeds column, row, packet, parameter, or resource limit | Compare size vs metadata; inspect SQLState and vendor code |
| String is truncated | Driver/DBMS truncation policy or API result limits | Inspect update count, warnings, read-back data, and configuration |
| Text becomes `�` or `?` | Wrong charset, unrepresentable character, replacement transcoding policy | Inspect source bytes, decoding path, and connection/DBMS charset |
| Emoji fails to save | Charset cannot represent it or byte limit exceeded | Verify column/connection charset and byte length |
| `OutOfMemoryError` | Loading large LOB into `byte[]`/`String`, excessive driver buffering | Use streaming/chunking, profile heap and driver behavior |
| Binary data differs on read-back | Converted to `String` or confused text/binary paths | Use binary streams, compare checksums and sizes |
| Mid-stream read error | Timeout, network error, decoder error, or early connection/transaction close | Manage stream/connection lifecycles and retry safely |

### SQLState and warnings

SQLState class `22` typically denotes **data exceptions**, with examples from SQL conventions:

- `22001`: string data right truncation / length exceeded on write.
- `22021`: character not in repertoire.
- `22003`: numeric value out of range (not an encoding error, though common during data type conversion).

Drivers do not necessarily return identical codes for every failure. Some DBMSs report vendor-specific codes or silently substitute data depending on configuration mode. Therefore, inspect `getSQLState()`, `getErrorCode()`, and the exception chain rather than matching a single error message string.

~~~java
import java.sql.SQLException;
import java.sql.SQLWarning;
import java.sql.PreparedStatement;

static void reportWriteIssues(
        PreparedStatement ps, SQLException error
) throws SQLException {
    if (error != null) {
        for (SQLException current = error;
             current != null;
             current = current.getNextException()) {
            System.err.println(
                "SQLState=" + current.getSQLState()
                + ", vendorCode=" + current.getErrorCode()
            );
        }
    }

    for (SQLWarning warning = ps.getWarnings();
         warning != null;
         warning = warning.getNextWarning()) {
        System.err.println(
            "JDBC warning: " + warning.getSQLState()
        );
    }
}
~~~

This example illustrates reading warnings while the statement remains open; if the statement is unusable after a severe failure, calling `getWarnings()` can also throw an exception. Never ignore the primary error or try to continue an already-failed transaction.

**Never treat `executeUpdate() == 1` as a guarantee that every byte was preserved.** If the DBMS/driver runs with replacement transcoding or permissive truncation, the statement may affect one row while altering the content. For high-integrity data, verify round-trips and checksums in the appropriate unit (bytes for binary; normalized text under an explicit policy for text).

## 9. Batching, Transactions, and Memory Limits When Writing Large Data

Batching improves throughput across multiple `INSERT`/`UPDATE` statements, yet can retain many parameter sets in memory. If each parameter holds a 20 MB LOB and you add 500 entries to a batch, the driver may have to buffer huge amounts of data despite parameterized SQL.

Helpful principles:

1. **Do not accumulate large payloads into `List<byte[]>` or `List<String>`** before writing when they can be read via streams.
2. Size batches by **total bytes and driver characteristics**, not just record count.
3. Never assume `addBatch()` immediately reads streams; stream lifecycles, read order, and replay/re-execution depend on the driver. Verify compatibility or write LOBs individually if needed.
4. If a group of records must **all succeed or all fail**, run inside an appropriate transaction with `autoCommit = false`, verify results, and roll back on error.
5. **Chunk size** (statements per send) and **transaction size** (statements between commits/rollbacks) are two distinct concepts.
6. For massive imports where partial persistence is acceptable, commit per chunk and persist checkpoints/idempotency records. Already-committed chunks **cannot** be rolled back by a later transaction.
7. Do not hold connections/transactions open while waiting for users or slow external services.

For large `ResultSet`s, `Statement.setFetchSize()` is a **hint for rows per fetch**, not a byte cap on individual values. `setMaxRows()` caps total rows, not a single row containing a giant BLOB. `setMaxFieldSize()` is a separate API that can cap returned bytes for certain field types, risking content truncation: **never use it as an "optimization" when full LOB preservation is required**.

### Transaction note when streaming LOBs

Some drivers/DBMSs use transaction-bound LOB locators. Calling `commit()` or closing the connection before finishing reading the stream can cause reads to fail. Keep `ResultSet` and related resources open while consuming the stream, per driver documentation and transaction policy.

If `commit` throws `SQLException` due to connection loss, the application may **not know whether the server committed or not**. For large file writes, maintain idempotency keys, upload IDs, and state reconciliation before retrying to prevent duplicate data or orphaned references.

## 10. End-to-End Example: Ingesting a Vietnamese Title and Document

Problem: store a document title in a `title` column and its content in a large text column `body`. The input file is declared to be UTF-8.

~~~mermaid
flowchart TD
    A["Receive request + UTF-8 file"] --> B["Verify request/file size limits"]
    B --> C["Decode title and text using confirmed charset"]
    C --> D["Normalize Unicode per business rules (if any)"]
    D --> E["Read metadata and check title limits"]
    E --> F{"Data valid?"}
    F -- "No" --> G["Report size or charset error"]
    F -- "Yes" --> H["PreparedStatement setString(title)"]
    H --> I["setCharacterStream(body)"]
    I --> J["Execute within appropriate transaction"]
    J --> K{"SQL and commit succeeded?"}
    K -- "Yes" --> L["Return success"]
    K -- "No" --> M["Roll back when possible; reconcile if commit is uncertain"]
~~~

An implementation can be divided into steps:

**Step 1 — Check application-layer limits.** Do not load multi-gigabyte files into memory to check size. Use file size or a streaming byte counter bounded to product requirements; reject early when exceeding acceptable limits.

**Step 2 — Read with source charset.** Choose UTF-8 as specified by the request/file contract. Use a `REPORT` decoder to fail immediately on invalid bytes, avoiding storing replaced characters.

**Step 3 — Validate title.** Fetch `title` column metadata, validate length per verified DBMS semantics, and check encodability if converting to a non-Unicode target charset. If normalizing to `NFC`, perform normalization before measuring and saving.

**Step 4 — Write to DB.** `setString()` for the short title; `setCharacterStream()` for the large body. The driver/DBMS enforces final constraints. Use a transaction if related steps require atomicity, such as writing file metadata and linking to an upload record.

**Step 5 — Verify and handle errors.** Inspect SQLState/vendor code, updated row count, rollback failures, and uncertain commit outcomes. For binary content, compare byte checksums to guarantee nothing changed on round-trip.

Optimize performance by measuring memory, byte counts, throughput, SQL duration, and timeouts on realistic datasets. Never assume using a stream API means the driver avoids buffering entirely.

## 11. Common Implementation Pitfalls

| Mistake | Consequence | How to handle it |
| --- | --- | --- |
| Using `String.length()` as UTF-8 byte count | Misses multi-byte Unicode characters | Measure bytes in the actual charset |
| Using `String.length()` as display character count | Miscounts emoji/surrogates/combining marks | Choose code point or grapheme rules per business requirements |
| Treating `COLUMN_SIZE` as always bytes | Wrong for character-length columns | Distinguish character/byte metadata and DBMS rules |
| Treating `CHAR_OCTET_LENGTH` as packet limit | Column metadata does not describe full wire protocol | Read driver/server configuration, measure payloads |
| Treating `getMax...() = 0` as prohibiting data | Rejects all valid inputs | Interpret as unlimited or unknown |
| Calling `new String(bytes)` without specifying charset | Depends on default charset and risks mojibake | Use a decoder with a verified charset |
| Converting a `BLOB` to `String` for storage | Corrupts arbitrary bytes | Use `setBinaryStream()`/`getBinaryStream()` |
| Using convenience `getBytes()` for unrepresentable text | Can silently substitute characters | Use `CharsetEncoder` with `REPORT` |
| Passing `Files.size()` as length to `setCharacterStream()` | UTF-8 bytes differ from character count | Use lengthless overload or count characters accurately |
| Using `setString()` for multi-GB files | Risks heap/driver buffering | Use `Reader` and streams; verify support |
| Closing `Reader` before `executeUpdate()` | Driver loses data source when consuming | Keep stream open through execution |
| Using `setFetchSize()` to cap BLOB size | It hints row count, not bytes/LOB size | Use streams and dedicated payload limits |
| Retrying infinitely on SQLState `22001` | Data still exceeds limits | Fix data or schema; never retry blindly |
| Assuming columns/drivers always use UTF-8 | Transcoding failures or character substitution | Verify connection, server, and column charsets |
| Skipping reconciliation after `commit()` failure | May write duplicate data on retry | Use idempotency and state checks |

## 12. Self-Check Scenarios

**Scenario A.** `String s = "A😀";`. Can `s.length() == 3` be used to assert the string has three Unicode code points?

**Answer:** No. `length()` returns three UTF-16 code units. This string has **two code points** and **five UTF-8 bytes**.

**Scenario B.** A document title has 100 code points, yet takes 280 bytes in UTF-8. The column is declared with a limit of 100 characters. Is the `INSERT` guaranteed to succeed?

**Answer:** Not guaranteed. You must verify whether the column actually uses character or byte semantics, its charset, column/row byte limits, and other constraints. Code point count is only one check layer.

**Scenario C.** `DatabaseMetaData.getMaxCharLiteralLength()` returns `0`. Does that mean `setString()` cannot be used?

**Answer:** No. `0` usually means unlimited or unknown; moreover, SQL literal limits do not equal `PreparedStatement` `?` parameter limits.

**Scenario D.** A 1,000,000-byte UTF-8 file is passed to `setCharacterStream(index, reader, 1_000_000L)`. Is this valid?

**Answer:** Unlikely, and usually wrong when multi-byte characters exist. `length` on a character stream counts characters supplied by `Reader`, not file bytes. Use the lengthless overload if supported by the driver, or count accurately per the API contract.

**Scenario E.** A PNG image was read into `byte[]`. You decoded it as UTF-8 before writing to a BLOB, and after reading back it can no longer be opened. Why?

**Answer:** Images are binary data; text decoding and re-encoding can alter bytes. Use binary APIs to preserve exact bytes.

**Scenario F.** A file declared as UTF-8 contains invalid bytes. `new String(bytes, UTF_8)` still returns a string with replacement characters. How do you detect that the source data was corrupt?

**Answer:** Use `CharsetDecoder` with `CodingErrorAction.REPORT` or `InputStreamReader` configured with a strict decoder; decoding errors will then be reported instead of substituting characters.

**Scenario G.** After writing a document via stream, the driver reports success, yet reading back shows the trailing part missing. What causes should you inspect?

**Answer:** Inspect the length passed to the API, stream lifecycle, column sizes/limits, truncation warnings, driver buffering behavior, and charset conversions; verify read-back data in the proper unit.

**Scenario H.** A JDBC batch has 100 rows, each containing a 30 MB BLOB. Does `setFetchSize(100)` solve the batch's memory issue?

**Answer:** No. `setFetchSize()` hints how many **result rows** to fetch, not how input BLOBs are buffered. Reduce batch size, stream binary data, and verify driver execution.

**Scenario I.** Two strings `é` and `e\u0301` look identical yet have different UTF-8 bytes. Is this necessarily a JDBC bug?

**Answer:** No. They can be two different Unicode normalization forms. If business logic treats them as equivalent, define a normalization policy and apply it consistently before comparing/storing.

## Remember

- **Count in the right unit:** Java `String.length()` is UTF-16 code units; code points, grapheme clusters, and charset-encoded byte counts are distinct quantities.
- **Combine metadata with DBMS rules:** `COLUMN_SIZE`, `CHAR_OCTET_LENGTH`, and `getMax...()` help inspect limits, yet do not replace verifying actual charset, row size, packets, and columns.
- **Always specify source/target charsets when transcoding.** Use `CharsetEncoder`/`CharsetDecoder` with `REPORT` when silent character loss is unacceptable.
- **Text and binary must follow their respective API paths:** `setString`/`setCharacterStream` for text; `setBytes`/`setBinaryStream` for binary bytes.
- **For large LOBs, prefer stream-based processing**, manage `Reader`/`InputStream`, `ResultSet`, and connection lifecycles; check whether the driver buffers data.
- **Column limits differ from transfer/heap/transaction limits.** Monitor SQLState, vendor code, warnings, and reconcile content; never retry blindly when commit outcomes are uncertain.
