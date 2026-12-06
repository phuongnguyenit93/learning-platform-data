# Distinguishing String, Character Streams, CLOB, and NCLOB

## 1. Four Concepts at Four Different Layers

In **JDBC** applications, text data can be just a note of a few dozen characters, or document content tens of MB long. As data grows in size, clearly understanding **Java data types**, **how data is transferred through JDBC**, and **database column types** matters more than simply picking a read method that returns a string.

These four commonly encountered names do not belong to the same category of concept:

| Name | Nature | Used when |
| --- | --- | --- |
| `String` | Object holding a Java character string in memory | Titles, short descriptions, or text with a bounded size |
| `Reader` / character stream | Java API that **reads characters sequentially** from a source | Transferring or processing large text in chunks without holding the entire string yourself |
| `CLOB` | SQL **Character Large Object** data type; in Java, the `java.sql.Clob` interface | Storing large text content using the character set defined by the DBMS |
| `NCLOB` | SQL **National Character Large Object** data type; Java has `java.sql.NClob` | Storing large text in the DBMS's **national character set** when supported by the DBMS |

For example: a `content.txt` file containing UTF-8 text can be opened by Java as a `Reader`, and then JDBC writes that content into a `CLOB` or `NCLOB` column. `Reader` is the **transfer medium**, whereas `CLOB/NCLOB` is the **data type/representation of the value on the database side**.

```mermaid
flowchart LR
    A["UTF-8 text file"] --> B["Java Reader"]
    B --> C["PreparedStatement.setClob / setNClob"]
    C --> D["SQL CLOB / NCLOB column"]
    D --> E["ResultSet.getCharacterStream"]
    E --> F["Java Reader: chunk-by-chunk processing"]
```

**A large `String` does not automatically become a CLOB**, and **a `CLOB` does not necessarily get loaded entirely into a `String`**. The read/write method, driver characteristics, and column type determine resource consumption.

## 2. `String`: Simple but Carries Memory Cost

`String` is an immutable object containing Java text content. Each of the following operations causes the application to hold or create the entire content in memory:

```java
String note = "Short document";

try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO notes (note_id, content) VALUES (?, ?)")) {
    ps.setLong(1, 101L);
    ps.setString(2, note);
    ps.executeUpdate();
}
```

This is the right approach for small or size-bounded text. For data tens of MB in size or many concurrent documents:

- A large `String` must be retained on the Java heap for its entire usage lifetime.
- `getString(...)` materializes a `String` on the application side; reading batches of documents into a `List<String>` can consume significant memory.
- Converting bytes to characters, making copies, concatenating strings, or logging full contents can increase allocations further.
- The driver may need its own buffers while converting `String` into the network or storage format of the DBMS.

There is no single size threshold where `String` becomes "wrong." Evaluate based on maximum data size, concurrent request count, heap budget, driver streaming support, and SQL column limits.

## 3. `Reader` Is Neither `InputStream` Nor a SQL Type

Java has two common families of streams:

| Java API | Data unit | Examples |
| --- | --- | --- |
| `Reader` / `Writer` | Java characters | `FileReader`, `BufferedReader`, `InputStreamReader` |
| `InputStream` / `OutputStream` | Bytes | `FileInputStream`, `BufferedInputStream` |

For UTF-8 text on disk, **encoded bytes** can be converted into **Java characters** using:

```java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("article-utf8.txt");

try (Reader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    char[] buffer = new char[8192];
    int count;

    while ((count = reader.read(buffer)) != -1) {
        // Process buffer[0 .. count-1], no need for a String of the whole file.
    }
}
```

`Reader` is a **character stream**, so `8192` in the snippet above is the number of `char` elements, **not 8192 UTF-8 bytes**. If the source is binary data whose exact bytes must be preserved, use `InputStream` and an appropriate binary SQL type, typically `BLOB`.

A `Reader` can obtain data from a file, network, `StringReader`, a `Clob` object, or a `ResultSet`. It describes **how content is consumed**, not whether the DBMS will store it as `VARCHAR`, `CLOB`, or `NCLOB`.

## 4. Unicode: `NCLOB` Does Not Mean "CLOB Does Not Support Vietnamese"

The *national character set* concept belongs to the SQL type model and how a DBMS organizes character sets; it is **not** a claim that every `CLOB` only holds ASCII.

- Java represents text in `String`/`char` using **UTF-16 code units**; a Unicode character outside the BMP may require **two `char`s** (a surrogate pair).
- `Reader` passes `char`s to JDBC; the driver and DBMS are responsible for encoding/converting appropriately for the target column.
- `CLOB` stores character data according to the **database character set** or the rules the DBMS applies to that type.
- `NCLOB` stores character data according to the **national character set** in DBMSs that actually distinguish this type group, such as Oracle.
- If the database is already configured with an appropriate Unicode character set (for example, Oracle database character set `AL32UTF8`), a `CLOB` column can store Vietnamese, emoji, and supported Unicode characters. You do not need to pick `NCLOB` just because the content contains Vietnamese.

For example:

```java
String text = "Việt Nam 🌏";

int utf16Units = text.length();
int unicodeCodePoints =
        text.codePointCount(0, text.length());
int utf8Bytes = text.getBytes(
        java.nio.charset.StandardCharsets.UTF_8).length;
```

These three numbers can **differ**. `length()` on `String` counts UTF-16 code units, not storage bytes or "user-perceived characters." Length measurements of SQL `CLOB/NCLOB` must also be checked against the specific character set and DBMS rules; do not infer byte limits directly from Java `char` counts.

For multilingual applications, the right question is: **do the column type, character set, driver conversion rules, and actual query requirements satisfy the content?** Do not judge solely by the name `CLOB` or `NCLOB`.

## 5. JDBC APIs for Reading and Writing Text: Choosing the Right Pair

The following methods are commonly used with `PreparedStatement`, `CallableStatement`, and `ResultSet`:

| Scenario | Writing from Java to SQL | Reading from SQL to Java |
| --- | --- | --- |
| Short string `CHAR/VARCHAR` | `setString(index, value)` | `getString(column)` |
| National character types `NCHAR/NVARCHAR` | `setNString(index, value)` | `getNString(column)` |
| Streaming characters into a text column | `setCharacterStream(index, reader)` or length overloads | `getCharacterStream(column)` |
| Streaming national characters sequentially | `setNCharacterStream(index, reader)` | `getNCharacterStream(column)` |
| SQL `CLOB` value | `setClob(index, reader)` or `setClob(index, clob)` | `getClob(column)` → `Clob.getCharacterStream()` |
| SQL `NCLOB` value | `setNClob(index, reader)` or `setNClob(index, nclob)` | `getNClob(column)` → `NClob.getCharacterStream()` |

Some drivers also allow calling `ResultSet.getCharacterStream(...)` directly on a `CLOB` column and `getNCharacterStream(...)` on an `NCLOB` column, avoiding the need to hold a `Clob/NClob` object. This is the approach used in the read example in Section 7.

When choosing:

1. **Follow the SQL column type first:** if the column is genuinely `CLOB`, `setClob` and `getClob` are the APIs that express intent directly. For `NCLOB`, consider `setNClob`/`getNClob`.
2. **Follow memory requirements:** use `Reader` to process in chunks rather than intentionally creating a huge `String`.
3. **Follow the driver contract:** not all overloads or national types are supported by every driver. `SQLFeatureNotSupportedException` is a signal to check the driver, DBMS, and actual mapping.
4. **Follow the source data:** choose the correct charset when reading a file as a `Reader`. Reading a UTF-8 file with a mismatched charset can corrupt data **before it even reaches JDBC**.

Overloads taking `long length` such as `setCharacterStream(index, reader, long length)` or `setClob(index, reader, long length)` are useful when the driver needs to know the length. **Length in character stream APIs is interpreted in character units per the JDBC contract**, so do not pass `Files.size(path)` (the byte count of a UTF-8 file) directly as the length. If the length is not known beforehand, prefer the overload without `length` when supported by the driver.

## 6. Example Schema Using Both `CLOB` and `NCLOB`

To illustrate clearly, the following sections use **Oracle Database** because Oracle distinguishes `CLOB` from `NCLOB` in its schema:

```sql
CREATE TABLE article_documents (
    document_id NUMBER(19) PRIMARY KEY,
    title VARCHAR2(200 CHAR) NOT NULL,
    body CLOB,
    localized_body NCLOB
);
```

Here:

- `title` is a short string, read/written with `String`.
- `body` is a large document stored in `CLOB`.
- `localized_body` is a large document in the *national character set* stored in `NCLOB`.
- Both large columns allow `NULL`; the application must decide how `NULL` differs from an empty document.

This is a **technical illustration schema**, not a recommendation that production applications must store translations in `NCLOB`. In an Oracle database using an appropriate Unicode character set, multiple translations can be designed in `CLOB`. Choose `NCLOB` when the data contract and DBMS configuration require it, not because "foreign text requires NCLOB."

## 7. Complete JDBC Example: Loading from Files and Exporting to Files

The following Java 17+ example takes two **UTF-8** files, writes them into an Oracle row using `PreparedStatement`, and provides a method to export the large columns into UTF-8 files. `DataSource` is pre-configured with the Oracle JDBC driver; the caller is responsible for choosing authorized file paths.

```java
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ArticleDocumentRepository {
    private final DataSource dataSource;

    public ArticleDocumentRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(
            long documentId,
            String title,
            Path bodyUtf8,
            Path localizedUtf8)
            throws SQLException, IOException {
        String sql = """
                INSERT INTO article_documents
                    (document_id, title, body, localized_body)
                VALUES (?, ?, ?, ?)
                """;

        // Readers must remain open until executeUpdate() finishes.
        try (Reader body = Files.newBufferedReader(
                     bodyUtf8, StandardCharsets.UTF_8);
             Reader localized = Files.newBufferedReader(
                     localizedUtf8, StandardCharsets.UTF_8);
             Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, documentId);
            statement.setString(2, title);
            statement.setClob(3, body);
            statement.setNClob(4, localized);

            if (statement.executeUpdate() != 1) {
                throw new SQLException(
                        "Failed to insert exactly one document");
            }
        }
    }

    public void export(
            long documentId,
            Path bodyOutput,
            Path localizedOutput)
            throws SQLException, IOException {
        String sql = """
                SELECT body, localized_body
                FROM article_documents
                WHERE document_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, documentId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalArgumentException(
                            "documentId not found: " + documentId);
                }

                // Exhaust the first stream before calling the second getter:
                // some drivers close the previous stream when reading the next column.
                try (Reader body = rs.getCharacterStream("body")) {
                    if (body != null) {
                        try (Writer output = Files.newBufferedWriter(
                                bodyOutput, StandardCharsets.UTF_8)) {
                            copyCharacters(body, output);
                        }
                    }
                }

                try (Reader localized =
                             rs.getNCharacterStream("localized_body")) {
                    if (localized != null) {
                        try (Writer output = Files.newBufferedWriter(
                                localizedOutput, StandardCharsets.UTF_8)) {
                            copyCharacters(localized, output);
                        }
                    }
                }
            }
        }
    }

    private static void copyCharacters(
            Reader source, Writer destination) throws IOException {
        char[] chunk = new char[8192];
        int length;

        while ((length = source.read(chunk)) != -1) {
            destination.write(chunk, 0, length);
        }
    }
}
```

Usage example:

```java
ArticleDocumentRepository repository =
        new ArticleDocumentRepository(dataSource);

repository.insert(
        42L,
        "User Guide",
        Path.of("content-vi-utf8.txt"),
        Path.of("content-international-utf8.txt"));

repository.export(
        42L,
        Path.of("exported-body.txt"),
        Path.of("exported-localized.txt"));
```

**What to observe:**

- `setString` takes `title` already in memory as a `String`, suitable for short strings.
- `Files.newBufferedReader(..., UTF_8)` converts file content from UTF-8 bytes to Java characters. `setClob`/`setNClob` accept a `Reader`; the application **does not need** to call `Files.readString` or construct the entire document as a single `String`.
- `executeUpdate` runs **while both `Reader`s are still open**. Some drivers only begin reading the `Reader` when executing the statement; closing the source beforehand causes the operation to fail or write incomplete data.
- `getCharacterStream("body")` and `getNCharacterStream("localized_body")` allow chunked reading. Within the same row, the code finishes reading one stream before requesting the stream of the remaining column to avoid side effects if the driver closes an open stream when moving to another column.
- `copyCharacters` uses a fixed `char[8192]` buffer and avoids actively holding the entire content on the Java heap.
- `try-with-resources` closes `Reader`, `Writer`, `ResultSet`, `PreparedStatement`, and `Connection` within their proper scopes. When using a connection pool, closing `Connection` typically means **returning the connection to the pool**.

The example intentionally allows both large columns to be `NULL`. If a column is SQL `NULL`, the stream getter returns `null` and the method above **does not create the corresponding output file**. Production applications may choose another policy (create an empty file, return a "no data" status, or require a value), but must choose explicitly.

**Note on destination file consistency:** `Files.newBufferedWriter` by default creates the file if it does not exist and overwrites/truncates existing content. If reading the LOB fails midway, the destination file may contain only **partial data**. When exporting important files, write to a temporary file in the destination directory, verify completion, and rename it using an appropriate mechanism; also check path permissions and size limits. The sample above focuses on JDBC APIs and does not implement atomic file export.

## 8. `Clob` and `NClob`: JDBC Objects Representing LOBs

Besides obtaining a `Reader` directly from `ResultSet`, JDBC can return a `Clob` or `NClob` object:

```java
import java.io.Reader;
import java.sql.Clob;
import java.sql.NClob;

// Assumes rs is positioned on the right row and Connection is still open.
Clob body = rs.getClob("body");
NClob localized = rs.getNClob("localized_body");

try {
    if (body != null) {
        try (Reader reader = body.getCharacterStream()) {
            // Read in chunks from reader; do not call getSubString for the entire LOB.
        }
    }
    if (localized != null) {
        try (Reader reader = localized.getCharacterStream()) {
            // Read national data according to the driver contract.
        }
    }
} finally {
    if (body != null) {
        body.free();
    }
    if (localized != null) {
        localized.free();
    }
}
```

`java.sql.NClob` extends the `Clob` interface; many operations such as `length()`, `getCharacterStream()`, `getSubString(...)`, and `free()` share the same usage. The distinction lies primarily in **the target SQL type and the character conversion path required by the driver/DBMS**.

Meaning of these APIs:

| API | Meaning and caveat |
| --- | --- |
| `Clob.getCharacterStream()` | Obtains a `Reader` to read content incrementally |
| `Clob.length()` | Gets character length per the `Clob` contract; returns `long`, not UTF-8 byte size |
| `Clob.getSubString(long pos, int length)` | Fetches a slice as a `String`; position `pos` **starts at 1** |
| `Clob.free()` | Instructs the driver to release resources of the LOB object; do not continue using the object afterward |
| `Connection.createClob()` / `createNClob()` | Can create an empty LOB object to write into and pass to SQL; requires driver support |

**`Clob` is not always data already residing on the heap.** Some drivers return a locator or proxy to data in the DBMS; others may use client-side buffering. Therefore, a `Clob` object may depend on the connection and transaction lifecycle. **Finish reading the LOB before committing/closing the connection**, unless driver documentation guarantees different behavior.

The `free()` snippet above illustrates the intent of releasing resources. In production code, if multiple LOBs are involved, structure cleanup so that an error freeing one LOB does not prevent freeing the remaining LOB, and does not mask the initial read exception. `Clob`/`NClob` are not standard `AutoCloseable` resources, so they cannot be placed directly in `try-with-resources`.

Do not use `getSubString(1, (int) clob.length())` for large content: doing so can materialize the entire LOB into a `String` and also risks casting `long` to `int`, causing overflow or length truncation.

## 9. JDBC Streaming Does Not Guarantee the Driver Always Uses Little Memory

The pattern in Section 7 keeps **memory consumption in application Java code** nearly constant regardless of content size because it only reads/writes in chunks. However, total memory consumption and duration also depend on:

1. **Whether the driver truly supports streaming.** Some drivers need to know the length upfront, buffer the entire content, or map LOBs through a custom locator mechanism.
2. **How the DBMS stores and transmits LOBs.** Some DBMSs use separate storage, chunking, compression, or multiple network round trips; not every CLOB query reads data the same way.
3. **Transaction and connection lifetime.** Keeping a `ResultSet`/LOB open for a long time can hold DBMS resources or transactions while reading a large file.
4. **Network buffers, charset conversion, validation, and compression.** Additional data copies or CPU costs can arise outside the `Reader.read` loop.
5. **Concurrent operations.** One 20 MB query may succeed, whereas hundreds of concurrent queries may exceed heap, connection, or bandwidth limits.

If the application must process hundreds of MB, measure **heap, read speed, connection hold time, round-trip count, and throughput** on the actual driver/DBMS. Do not claim "system-wide O(1) memory" simply because `Reader` is used.

### Do not just increase `fetchSize` to solve LOBs

`Statement.setFetchSize(...)` is typically a hint to the driver for the number of **rows** to fetch per round trip from a `ResultSet`, not the character chunk size of a single CLOB. For queries returning many rows containing LOBs, `fetchSize` can affect how the driver batches rows, but it **does not** replace choosing streaming APIs.

When exporting batches of large documents, avoid `SELECT *` and read only the required columns. If the UI only needs a name, creation date, and a 100-character preview, it is usually better to maintain a summary column or query a substring using appropriate DBMS syntax rather than fetching the whole LOB just to truncate it yourself.

## 10. Compatibility Across Database Management Systems

SQL type names and mapping capabilities to `Clob`/`NClob` are **not uniform** across DBMSs:

| DBMS | Common large text storage | What to verify when using JDBC |
| --- | --- | --- |
| **Oracle Database** | `CLOB`, `NCLOB` | Database character set vs national character set; LOB locators and `setNClob/getNClob` methods |
| **PostgreSQL** | `text`, `varchar`; separate `oid`-based large object mechanism | `text` is **not** a standard `CLOB` column; do not assume `getClob` reads `text` like an Oracle CLOB |
| **MySQL** | `TINYTEXT`, `TEXT`, `MEDIUMTEXT`, `LONGTEXT` | Size limits and column charset/collation; do not assume a standalone SQL `NCLOB` exists |
| **SQL Server** | `varchar(max)`, `nvarchar(max)` | `nvarchar(max)` serves Unicode data, but is not simply equivalent to having an `NCLOB` SQL type; check driver getters/setters |
| **SQLite** | Values with storage class `TEXT` | No `CLOB`/`NCLOB` type separation like Oracle; check size limits and driver mapping |

In a multi-DBMS system, repository design may need different access paths:

- In PostgreSQL, `TEXT` is often conveniently read/written with `setString/getString` or stream APIs supported by the driver. The `oid`-based large object mechanism has its own transaction rules and APIs; do not swap it mechanically with `text`.
- In SQL Server, `nvarchar(max)` is a common large Unicode option; use national character APIs when supported by the driver rather than assuming a SQL `NCLOB` type exists.
- In Oracle, distinguishing `CLOB` and `NCLOB` reflects a real difference in schema and character sets; avoid changing column types merely to work around **reading a file with the wrong charset**.

**Rule:** base decisions on the **specific schema + specific driver**, not just JDBC method names. The fact that `setNClob` compiles on the current JDK does not mean every DBMS handles the target column as expected.

## 11. `NULL`, Empty Documents, and Corrupt Data

Three scenarios are commonly confused:

| Case | Meaning | How JDBC typically handles it |
| --- | --- | --- |
| SQL `NULL` | No value in the column | `getString`/`getCharacterStream`/`getClob` returns `null`; write using `setNull` with the appropriate SQL type |
| Empty string `""` or zero-length LOB | Has a value, but content contains no characters | `Reader` may immediately return `-1`; support for distinguishing them depends on the DBMS |
| Valid large text | Has content | Use streams, check end-of-data and I/O errors |

For **Oracle** specifically, an empty character string in certain types can be treated as `NULL`. For an empty `CLOB`, Oracle can use an actual empty LOB value per the DBMS mechanism; do not assume `VARCHAR2` and `CLOB` represent empty values identically. Test against the exact schema in use.

When writing `NULL` with `PreparedStatement`:

```java
import java.sql.Types;

// Match the SQL type of the target column.
statement.setNull(3, Types.CLOB);
statement.setNull(4, Types.NCLOB);
```

If the goal is a **non-NULL** empty LOB, use the empty-value creation method supported by the driver/DBMS or pass an empty `Reader` and verify the result; do not assume all column types/drivers treat the two cases as identical.

### Unicode integrity and input encoding

For UTF-8 files, read using a `Reader` configured with the proper charset. When the source contains invalid UTF-8 bytes, whether an error is thrown or replacement characters are used depends on the decoder and configuration; applications requiring verbatim preservation must configure an explicit encoding error policy.

With Java text, a `char` can contain an unpaired surrogate. If input has invalid UTF-16 sequences or a chunk boundary slices across a surrogate pair, the driver may replace or reject characters. When processing chunks via `char[]`, **do not treat every `char` element as a complete Unicode code point**.

If exact preservation of every byte is required—such as digital signatures, compressed data, or non-text files—**`BLOB`/`InputStream`** is usually better suited than `CLOB`/`Reader`, because character transcoding does not guarantee preserving the original byte sequence.

## 12. Transaction Overhead and Mid-Stream Failures

Streaming does not eliminate transaction management requirements:

- If uploading a large document and updating multiple metadata rows, SQL statements belonging to a single business operation must share the **same `Connection` and a single transaction**; `commit` after all steps succeed, and `rollback` on error.
- If `Reader` throws an `IOException` while the driver is reading data, the statement can fail; evaluate the transaction state and explicitly roll back when managing transactions manually.
- If the connection drops right during `commit`, the outcome may be indeterminate. For upload operations that might be retried multiple times, use an **idempotency key** or appropriate data constraints for reconciliation rather than retrying blindly.
- If the driver uses a locator to read `Clob`, do not return the `Clob` object out of the repository and then close the `Connection`; subsequent read operations may fail because the resource the locator depends on is gone.
- For large data transfers, pay attention to statement timeouts, network timeouts, buffers, packet sizes, and DBMS storage thresholds.

The `insert` example in Section 7 uses a single `INSERT` in `autoCommit` mode per connection configuration and only illustrates streaming. If a business flow must create a record, update a document index, and write history as one atomic unit, **do not open a separate Connection for each step**; instead, wrap all steps in a single consistent transaction.

## 13. API Selection Decision Table

| Need | Prefer starting with | Avoid |
| --- | --- | --- |
| Store a 100-character title | `String` + `setString` into `VARCHAR` | Using a LOB just to store a few characters |
| Read short text for display | `getString` | Writing unnecessary streaming complexity |
| Write a large document already in a UTF-8 file | `Files.newBufferedReader` + `setClob` if column is `CLOB` | `Files.readString` for the entire large document |
| Export a large CLOB to a file | `getCharacterStream` or `getClob().getCharacterStream()` | `getString` if heap budget is insufficient |
| Write/read an actual `NCLOB` column | `setNClob`/`getNClob` or national character streams | Assuming every DBMS has `NCLOB` |
| Store Unicode data on Oracle `AL32UTF8` | Consider `CLOB` and actual schema requirements | Automatically assuming Vietnamese requires `NCLOB` |
| Preserve all bytes of a file verbatim | `InputStream` + appropriate `BLOB` type | Converting bytes to `Reader` and expecting identical bytes on export |
| Fetch a list of rows with metadata + LOB | SELECT only needed columns, stream requested LOBs | Loading all LOBs into `List<String>` |

## 14. Testing with Real Data and the Real Driver

An integration test suite against the exact DBMS/driver used in production should include these cases:

1. **Vietnamese with diacritics, emoji, and multiple scripts:** store and read back, comparing content after applying the application's Unicode normalization rules (if any).
2. **Content exceeding short-string thresholds:** write/read files larger than the `VARCHAR` limit, verifying `CLOB/NCLOB` is not truncated and does not trigger `OutOfMemoryError`.
3. **Empty content and SQL `NULL`:** verify how the driver distinguishes them and verify export rules.
4. **Buffer boundaries:** test content many times longer than `8192` characters, with emoji or combining marks straddling read chunk boundaries to catch character-splitting bugs.
5. **Failing data sources:** unreadable files, connection loss while streaming, out-of-disk-space during export; verify resources are closed.
6. **Concurrent documents:** inspect heap, active connection counts, bandwidth, and throughput as request concurrency rises.
7. **Driver differences:** verify `setClob(Reader)`, `setNClob(Reader)`, `getNCharacterStream`, `getNClob`, and overloads taking `long length` on the deployed version.
8. **Locator lifecycle:** test reading `Clob` before/after `commit` or closing the connection **in a test environment** to understand limits rather than relying on assumptions.
9. **DBMS limits:** test column size limits, storage quotas, and processing times for the largest supported sizes.

To verify **text content**, you can hash the content after normalizing and encoding with a consistent charset (e.g., UTF-8) at both ends. If the test objective is preserving **original bytes**, use BLOB instead of expecting CLOB to retain the original byte encoding.

## 15. Checklist to Remember

Before using `String`, `Reader`, `CLOB`, or `NCLOB` in JDBC:

1. **Identify practical size limits** and concurrent operation counts.
2. **Distinguish Java from SQL:** `String` is a heap value; `Reader` is a read mechanism; `CLOB/NCLOB` are SQL types/JDBC objects.
3. **Choose the SQL type per DBMS:** is it truly `CLOB`, `NCLOB`, `TEXT`, or `nvarchar(max)`?
4. **Determine character sets and conversion rules:** UTF-8 file, Java UTF-16, database charset, national character set.
5. **Pick the right API:** `setString/getString` for small text; `setClob/getCharacterStream` for large CLOB; `setNClob/getNCharacterStream` when schema and driver require it.
6. **Keep streams and connections alive long enough** until LOB reading/writing completes; close resources and `free()` LOB objects when appropriate.
7. **Do not confuse bytes with characters** when passing character stream lengths.
8. **Plan for I/O and transaction errors**, as well as partially written export files upon failure.
9. **Measure and test on the real driver**, because `Reader` in code does not guarantee the driver avoids buffering content.

**Remember:** `String`, character streams, `CLOB`, and `NCLOB` are not four interchangeable names for the same type. `String` represents a text value in Java, `Reader` transfers data incrementally, `CLOB` stores large text in the DBMS's character set, and `NCLOB` is the *national character* variant where supported. With JDBC, combining **the right column type, the right stream method, the right charset, and the right transaction/connection lifecycle** enables accurate, memory-controlled, and maintainable processing of large text.
