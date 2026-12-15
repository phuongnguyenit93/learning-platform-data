# Testing Unicode, Large Data, and DBMS Support in JDBC

In JDBC, successfully saving a Java string into a SQL column **does not mean** the data passed through the database accurately. When an application handles **accented Vietnamese, emoji, characters outside the Basic Multilingual Plane (BMP), long text, or LOBs**, you must test the entire path: **Java `String` → JDBC driver → DBMS character set/type/collation configuration → storage → JDBC ResultSet/Reader → Java `String`**.

Three primary risk groups:

1. **Unicode:** wrong charset, lost diacritics, emoji replaced with `?`, invalid surrogate pairs, unwanted normalization, comparisons/collations differing from byte-for-byte equality.
2. **Large data:** exceeding column limits, silent truncation or throwing `DataTruncation`, driver holding entire data in RAM despite streaming APIs, streams/LOBs closed too early, timeouts, or transaction/log pressure.
3. **DBMS/driver support:** having Java `setNString`/`setNClob` APIs does not mean every driver/server supports `NVARCHAR`/`NCLOB`; `DatabaseMetaData` reports **advertised** capabilities, yet **real integration tests** are still required.

This lesson sits in the **JDBC data** context, applying current APIs on **Java 17+ and modern JDKs**, including `java.sql.PreparedStatement`, `ResultSet`, `Types`, `Clob`, `NClob`, `DatabaseMetaData`, `ResultSetMetaData`, `SQLFeatureNotSupportedException`, `DataTruncation`, and text/binary data types.

The content includes **two Java 17+ examples**:

- `UnicodeFixturesCheck.java`: a **standalone JDK-only** program, compiled and executed with 8 PASS checks on JDK 24; illustrating Unicode fixtures, NFC/NFD, large data, and `Reader`.
- `JdbcUnicodeRoundTrip.java`: a **real JDBC integration** probe with rollback and assertions for both short and long text; **compiled** with `javac --release 17`, though it requires you to provide a database/driver/schema and **has not been executed against a real DBMS** in this verification. Do not assume any specific DBMS passed.

**Core note:** Unicode encoding, normalization, collation, and case folding are **four separate issues**; streaming APIs, LOB columns, and actual driver streaming mechanics are **not wholly uniform** either. Test each property individually rather than merely checking that "INSERT threw no error".

## 1. Learning objectives

After this lesson, you will be able to:

- Design a test dataset containing Vietnamese, other scripts, emoji, supplementary code points, combining marks, NFC/NFD forms, boundary characters, and long strings.
- Understand the differences among **UTF-16 code units**, **Unicode code points**, **grapheme clusters**, and **UTF-8 bytes**.
- Properly use `PreparedStatement.setString`, `setNString`, `setCharacterStream`, `setNCharacterStream`, `setClob`/`setNClob`, and `setBinaryStream`/`setBlob` when appropriate.
- Retrieve data via `ResultSet.getString`, `getNString`, `getCharacterStream`, `getNCharacterStream`, `getClob`/`getNClob`, or `getBinaryStream` and manage resource lifecycles.
- Know how to use `DatabaseMetaData.getTypeInfo`, `getColumns`, `supportsTransactions`, and `supportsBatchUpdates` to probe capabilities without **treating metadata as absolute proof**.
- Distinguish unsupported feature errors, encoding/conversion errors, truncation, DBMS collation, and column limits.
- Write round-trip tests checking **exact Java String** and **Unicode normalization** separately.
- Test large data with streams, observing memory/latency/log size without confusing char length with UTF-8 byte count.
- Preserve data integrity and roll back cleanly in integration tests without leaving unintended test data behind.

## 2. Java Unicode and database encoding are two separate layers

Java `String` is a sequence of **UTF-16 code units**. BMP characters typically occupy one `char`, whereas Unicode code points outside the BMP like many emoji usually occupy **one surrogate pair = two `char`s**. Some displayed characters are composed of **multiple code points**, such as `e` plus a combining acute mark.

```java
String s = "😀";
System.out.println(s.length());                       // 2 UTF-16 code units
System.out.println(s.codePointCount(0, s.length())); // 1 code point
```

This is a code snippet placed inside a Java method; not a standalone program. Therefore:

- `String.length()` is **neither** the number of visible characters **nor** the number of UTF-8 bytes.
- `codePointCount` counts Unicode code points, not user-perceived grapheme clusters.
- `str.getBytes(StandardCharsets.UTF_8).length` is the byte count of a UTF-8 representation encoded on the client, not necessarily the byte count the DBMS ultimately stores.
- DBMSs can have length semantics based on **bytes**, **code points**, **UTF-16 code units**, or a **specific character set**; the name `VARCHAR(500)` does not automatically resolve differences across vendors.
- SQL string comparisons may use a **collation**, where two strings with different code points are considered equal.
- Incorrect encoding conversion can cause errors, character replacement, or truncation; never assume getting HTTP 200 or `executeUpdate()==1` means the string stayed intact.

### 2.1. A Unicode matrix to include in test fixtures

| Group | Suggested fixture | What to check |
| --- | --- | --- |
| ASCII | `"Hello 123"` | Baseline without accents and with spaces. |
| Precomposed Vietnamese | `"Trường Đại học, Cộng hòa"` | No lost diacritics / broken code page. |
| Decomposed Vietnamese | `"e\u0301"` (e + acute mark) | Preserves exact code-unit sequence when exact round-trip is required. |
| NFC vs NFD | `"\u00E9"` vs `"e\u0301"` | Exact equality differs; NFC-normalized forms match. |
| Supplementary emoji | `"😀"` | Not replaced with `?`; surrogate pair not split. |
| Non-emoji outside BMP | `"𐐷"` | Detects DBs supporting only BMP or mishandling surrogates. |
| Multi-script characters | `"مرحبا 漢字 한글"` | Multi-script support. |
| Special whitespace | `"A\u00A0B"` (NBSP) | Checks trim/collation/normalization does not alter unexpectedly. |
| Line breaks | `"dòng 1\n dòng 2"` | Does not truncate or alter `\n` in text/LOB. |
| Quotes/apostrophes | `"O'Connor \u0022quoted\u0022"` | PreparedStatement preserves data without SQL string concatenation. |
| Empty string and SQL NULL | `""` vs `null` | Distinguishes null and empty per DBMS (some DBs are special). |
| Long string | Multiple MB, with emoji near chunk boundaries | No truncation, no split surrogate pairs while streaming. |

When putting fixtures with escapes like `"\u0301"` into Java source, they correspond to real combining characters. Verification should not rely solely on screen/console output, because fonts, terminal encodings, and copy/paste can mask differences between code points.

### 2.2. Exact equality differs from canonical equivalence

```java
String composed = "\u00E9";
String decomposed = "e\u0301";

boolean rawEqual = composed.equals(decomposed); // false
boolean nfcEqual = java.text.Normalizer.normalize(
        composed, java.text.Normalizer.Form.NFC).equals(
        java.text.Normalizer.normalize(
                decomposed, java.text.Normalizer.Form.NFC)); // true
```

If **preserving the exact input** is required, use `String.equals` on readback. If business rules allow treating canonically equivalent strings as equal, normalize under an explicit policy; keep in mind normalization can **alter code point representations**. Do not use `NFKC`/`NFKD` by default for all data: compatibility normalization can discard meaningful distinctions.

**DB collation differs from Java normalization.** For instance, a unique index with a case-insensitive/accent-insensitive collation may treat two values as duplicates even though raw bytes differ. Hence **test both raw round-trips and SQL comparison/ordering/uniqueness** per product requirements.

## 3. SQL column types and JDBC mappings

| SQL/JDBC data type | Commonly used Java APIs | Notes |
| --- | --- | --- |
| `CHAR`, `VARCHAR`, `LONGVARCHAR` | `setString`, `getString`, `setCharacterStream`, `getCharacterStream` | Charset/collation depends on DBMS and column. |
| `NCHAR`, `NVARCHAR`, `LONGNVARCHAR` | `setNString`, `getNString`, `setNCharacterStream`, `getNCharacterStream` | For national character sets on supporting DBMS/drivers. |
| `CLOB` | `setClob`, `setCharacterStream`, `getClob`, `getCharacterStream` | Large character storage; generally should not materialize whole value. |
| `NCLOB` | `setNClob`, `setNCharacterStream`, `getNClob`, `getNCharacterStream` | National character large object; may not be supported on every DB. |
| `BLOB` / `VARBINARY` / `LONGVARBINARY` | `setBlob`, `setBinaryStream`, `getBlob`, `getBinaryStream` | Byte stream; for images/files or binary data, no automatic Unicode interpretation. |
| `SQLXML` | `setSQLXML` / `getSQLXML` | XML type supported depending on DB/driver; not a default replacement for text CLOB. |

Constants `Types.NCHAR`, `Types.NVARCHAR`, `Types.LONGNVARCHAR`, and `Types.NCLOB` are **JDBC type codes**, which do not mean server SQL type names are always spelled identically. Different DBMSs use `TEXT`, `LONGTEXT`, `NVARCHAR2`, `NVARCHAR(MAX)`, or equivalents.

**Do not guess** that `NVARCHAR` is inherently "more Unicode" than `VARCHAR`. Some DBMSs use Unicode database encodings for `VARCHAR/TEXT`; others distinguish national/non-national charsets. Inspect **server encoding, collation, column type, and JDBC driver implementation** for each system.

### 3.1. setString and setNString differ

```java
// Code snippet inside a method with PreparedStatement ps and String text:
ps.setString(1, text);
ps.setNString(2, text);
```

- `setString` binds a Java `String` to a parameter, and the driver converts as appropriate for the target SQL type.
- `setNString` **explicitly indicates national character set semantics** for parameter data per JDBC 4.0; the driver may throw `SQLFeatureNotSupportedException` or `SQLException` if it does not support the type/national character set/conversion.
- Do not use `setNString` on every `VARCHAR/TEXT` column just because a string contains emoji. Correctness depends on DB column, charset, driver, and binding.
- Do not convert every `SQLException` from `setNString` into `setString` without evaluating the risk of corrupting data conversion.
- `getNString` on results has a matching contract and support matrix; if the DB has no national types, using `getString` on a Unicode-capable column may be the right choice.

### 3.2. setCharacterStream and setNCharacterStream

```java
// Code snippet with existing Reader source and valid PreparedStatement ps:
ps.setCharacterStream(1, source, lengthInChars);
ps.setNCharacterStream(2, source, lengthInChars);
```

- `Reader` provides **characters**, not raw bytes.
- Length `lengthInChars` per API is the **number of characters in the stream**; in practice, Java Readers serve **UTF-16 `char` units**; when passing a `StringReader` from a `String`, use `string.length()`, not `getBytes(UTF_8).length` or `codePointCount(...)` as the length hint. This is especially important with emoji.
- Overloads **without length** remain supported since JDBC 4.0, though streaming capability and performance can vary among drivers.
- With `setNCharacterStream`, the driver knows the target is a national character stream; do not assume every DBMS supports it.
- The Reader must **remain open until the driver finishes reading**. In many drivers, it is consumed during `executeUpdate()`/`execute()`, not necessarily when the setter is called.
- The driver may **buffer the entire stream** before sending. Streaming APIs do not promise O(chunk size) memory.

### 3.3. Binary streams are not character streams

`setBinaryStream(index, inputStream, bytesLength)` works on **bytes**, suitable for `BLOB` or binary payloads. If an application chooses to store UTF-8 text as bytes in a BLOB, the encoding must be explicitly defined on write/read. Do not use `getCharacterStream` to read a PNG or ZIP file, and do not use `getBinaryStream` and implicitly assume bytes are text without a decoder.

## 4. What is a LOB and how should it be managed?

`CLOB` = Character Large Object; `NCLOB` = National Character Large Object; `BLOB` = Binary Large Object. JDBC provides `Clob`, `NClob`, `Blob`, stream reading methods, and `free()` to release driver/server resources appropriately.

**Not every large text column has to be mapped via a `Clob` object.** Some DBMSs use `TEXT`/`LONGTEXT` and the driver supports `getCharacterStream` better than a dedicated CLOB API; this must be tested.

```java
// Integration code snippet: reading long text data via stream.
try (ResultSet rs = statement.executeQuery()) {
    if (rs.next()) {
        try (Reader reader = rs.getCharacterStream("long_text")) {
            if (reader == null) {
                // SQL NULL value; handle per application contract.
            } else {
                char[] buffer = new char[8192];
                int n;
                while ((n = reader.read(buffer)) != -1) {
                    // Process incrementally; do not accumulate everything into one StringBuilder.
                }
            }
        }
    }
}
```

This is a **non-standalone** snippet needing `statement` and a valid SQL/query. When using `ResultSet.getCharacterStream`, note:

- Keep `ResultSet`/`Statement`/`Connection` open until finished reading the stream; drivers may close the stream when moving columns/rows or closing the result set.
- Handle `null` if the column is SQL NULL; never call methods on a null Reader.
- Always close Readers/streams and free CLOB/BLOB locators when present.
- Do not retain a `Clob` locator across transaction/connection lifecycles beyond the driver's contract.
- `Clob.length()` returns `long`; `String.length()` returns `int`. For huge data, avoid materializing into a Java `String` due to memory/array limits.
- Read/send in chunks and check EOF/length/checksum; avoid `rs.getString("long_text")` for oversized payloads when streaming is possible.

### 4.1. setClob/setNClob and cleanup

```java
// Snippet for an NCLOB column supported by the driver:
try (Reader source = new StringReader(largeText)) {
    ps.setNClob(1, source, largeText.length());
    ps.executeUpdate();
}
```

For driver-created `NClob` objects, call `free()` when no longer needed to release resources. `NClob` extends `Clob`; do not treat it as an immutable Java String. Operations may be bound by the transaction in which the locator was created. When a driver does not support the national character set, `SQLFeatureNotSupportedException` or `SQLException` may be reported; check actual capability rather than trying to force-cast a `Clob` to an `NClob`.

## 5. Testing large data requires distinguishing five kinds of limits

| Limit | Example impact | Testing measure |
| --- | --- | --- |
| **Column width** | `VARCHAR(n)` may reject/truncate. | Test n−1, n, n+1 in the unit used by the DBMS. |
| **Charset/encoding** | Same number of Unicode code points has different UTF-8 byte counts. | Write both BMP and supplementary, compare exact. |
| **Protocol/driver binding** | Driver limits length or buffers payload. | Test `setCharacterStream`/`setNClob` across increasing sizes. |
| **Java memory** | `getString`/`getBytes` copies a massive object. | Stream in chunks, profile heap/GC. |
| **Server limits/transactions** | WAL/redo/log, LOB quota, timeouts, replication cost. | Test in isolated environment, monitor DB metrics and rollback. |

Do not just test a "1 MB" size and treat all data types as equivalent. One million **UTF-16 chars** do not equal one million **UTF-8 bytes**. ASCII, Vietnamese, and emoji have very different byte densities.

### 5.1. Boundary cases to test

1. Empty string, single character, single emoji, single combining mark.
2. Value right at the `VARCHAR(n)` limit per the DBMS's counting rule.
3. Value exceeding `VARCHAR(n)` by one unit: does the DB error, truncate, warn, or silently convert?
4. Long strings consisting of pure ASCII, pure Vietnamese, and many supplementary emoji.
5. Emoji straddling Reader 4096/8192 code-unit read buffer boundaries.
6. Strings containing newlines, apostrophes, NBSP, and NFD combinations.
7. NULL values distinct from empty strings.
8. Large multi-MB LOBs, serialization/deserialization capability, and memory usage.
9. Many rows/batches, a large transaction, rollback/commit, and recovery.
10. The same dataset across different DBMS/driver/JDK versions.

When testing a **large batch**, do not hold hundreds of thousands of `byte[]`/`String` values simultaneously if the goal is evaluating streaming; use an input data generator or file/Reader and measure real memory.

### 5.2. Truncation does not always manifest identically

`java.sql.DataTruncation` is a `SQLException`/`SQLWarning` related to data truncation during transfer/read/write; however, drivers/DBMSs **are not required to throw the same class and message in every situation**. It may surface as a SQLState/vendor code error, warning, or silent server conversion depending on configuration.

When testing:

- Compare **exact readback** after INSERT.
- Read `Statement.getWarnings()` and `Connection.getWarnings()` when available.
- Catch `SQLException` inspecting `SQLState`, `getErrorCode()`, `getNextException()`, and cause; do not match only English messages.
- Enable strict DBMS modes where available and appropriate; avoid configurations allowing silent truncation.
- Inspect *observed* column length/type via metadata and real schema rather than guessing from Java `String.length()`.
- If strict preservation is required, **any unintended alteration must fail the test**.

## 6. Self-running JDK-only example: building a large Unicode + Reader dataset

The first example **uses neither a JDBC driver nor a database**. It checks Java-side invariants before passing data through JDBC:

- Supplementary code points make `String.length()` greater than `codePointCount`.
- UTF-8 encode/decode must preserve valid strings intact.
- NFC/NFD forms of `é` and `e + combining acute` differ raw yet match when normalized.
- A long string over 1 million UTF-16 chars can be compared via `Reader`.
- Encoding an invalid surrogate pair is rejected if using `CharsetEncoder` with `CodingErrorAction.REPORT`.

### 6.1. Create file `UnicodeFixturesCheck.java`

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Arrays;

public final class UnicodeFixturesCheck {
    private static void check(String name, boolean success) {
        if (!success) throw new AssertionError(name);
        System.out.println(name + "=PASS");
    }

    private static boolean equalReaders(Reader left, Reader right) throws IOException {
        try (Reader a = new BufferedReader(left, 8192);
             Reader b = new BufferedReader(right, 8192)) {
            int ca, cb;
            do {
                ca = a.read();
                cb = b.read();
                if (ca != cb) return false;
            } while (ca != -1);
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        String sample = "Tiếng Việt: Hà Nội, 😀, 𐐷, e\u0301, \u00E9";
        check("supplementaryCodePoint",
                sample.length() > sample.codePointCount(0, sample.length()));
        check("utf8RoundTrip",
                sample.equals(new String(sample.getBytes(StandardCharsets.UTF_8),
                        StandardCharsets.UTF_8)));
        String decomposed = "e\u0301";
        String composed = "\u00E9";
        check("nfcEquivalent",
                !decomposed.equals(composed) &&
                Normalizer.normalize(decomposed, Normalizer.Form.NFC).equals(composed));
        check("nfdEquivalent",
                Normalizer.normalize(composed, Normalizer.Form.NFD).equals(decomposed));

        String large = ("Đường phố Hà Nội | 😀 | e\u0301\n").repeat(55_000);
        check("largeOverMillionUtf16", large.length() > 1_000_000);
        check("largeReaderRoundTrip",
                equalReaders(new StringReader(large), new StringReader(large)));
        byte[] encoded = large.getBytes(StandardCharsets.UTF_8);
        check("largeUtf8RoundTrip",
                Arrays.equals(encoded,
                        new String(encoded, StandardCharsets.UTF_8)
                                .getBytes(StandardCharsets.UTF_8)));

        boolean rejected = false;
        try {
            StandardCharsets.UTF_8.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap("\uD83D"));
        } catch (CharacterCodingException expected) {
            rejected = true;
        }
        check("loneSurrogateRejected", rejected);
        System.out.println("checks=8");
    }
}
```

### 6.2. Compiling and running

```bash
javac --release 17 -encoding UTF-8 UnicodeFixturesCheck.java
java UnicodeFixturesCheck
```

**Exact stdout verified on JDK 24:**

```text
supplementaryCodePoint=PASS
utf8RoundTrip=PASS
nfcEquivalent=PASS
nfdEquivalent=PASS
largeOverMillionUtf16=PASS
largeReaderRoundTrip=PASS
largeUtf8RoundTrip=PASS
loneSurrogateRejected=PASS
checks=8
```

This is **8 assertions with 9 stdout lines**, as the last line reports the total. These tests prove **data fixtures and Java APIs**, **not** that a DBMS supports them.

### 6.3. Explaining each group

**Supplementary characters:** `😀` and `𐐷` occupy two UTF-16 code units in `String`; slicing strings with `substring`/`char[]` at the wrong boundary can split a surrogate pair in half.

**UTF-8 round-trip:** when the source data is a valid Unicode string and encoder/decoder match, `new String(bytes, UTF_8)` restores the exact code units. This is a Java-side check and does not verify DB column charsets.

**NFC/NFD:** `"\u00E9"` and `"e\u0301"` differ raw yet match after normalization. Do not alter input before saving if exact preservation is required.

**Large data:** `repeat(55_000)` creates a fixture exceeding one million char units; `equalReaders` compares sequentially instead of reading a huge amount from a `Reader` into a `StringBuilder`. Note that constructing `large` and converting to UTF-8 `byte[]` in the test still consumes memory—this **does not prove a full pipeline has constant-memory streaming**.

**Malformed surrogate:** `CharsetEncoder` with `CodingErrorAction.REPORT` rejects a lone high surrogate. If you use default APIs with a replacement policy, an invalid character may turn into `?`/U+FFFD instead of being detected; tests should explicitly specify invalid-input handling.

## 7. Real JDBC integration testing: what to prepare?

The second program uses `java.sql.DriverManager` and `PreparedStatement` to **INSERT → SELECT → exact compare → rollback**. It requires:

1. A running DBMS you have access to in an **isolated test environment**.
2. A matching-version JDBC driver JAR on the runtime classpath, with proper service-provider registration.
3. A pre-created test table **containing no production data**, with 3 columns: `id` (integer BIGINT or equivalent), `short_text` (short text supporting Unicode/supplementary), and `long_text` (large text readable/writable via character streams).
4. DBMS/driver supporting transactions/rollback on the test table with INSERT/SELECT privileges.
5. `JDBC_URL` environment variable and credentials if needed. **There is no universal connection string**; use the vendor-published configuration.
6. Tests using the exact charset/collation/column type production aims to verify, without assuming DB defaults are always Unicode-safe.

### 7.1. Illustrative schema, not universal DDL

```sql
-- Illustrating data type semantics; runs only if DBMS supports syntax:
CREATE TABLE jdbc_unicode_probe (
    id BIGINT PRIMARY KEY,
    short_text NVARCHAR(500),
    long_text CLOB
);
```

**Not every DBMS directly supports `NVARCHAR(500)` or `CLOB`**, so create an equivalent schema per vendor documentation. Examples you may encounter:

| DBMS | Strategy to verify |
| --- | --- |
| PostgreSQL | Database encoding `UTF8`, `TEXT`/`VARCHAR` columns; `setString/getString` and real stream paths. |
| MySQL | **`utf8mb4`** for character columns needing emoji/supplementary, with suitable `VARCHAR/TEXT/LONGTEXT` types. Do not use `utf8mb3` in new designs: MySQL explicitly notes it supports only BMP and is deprecated. |
| SQL Server | `NVARCHAR`/`NVARCHAR(MAX)` or suitable UTF-8 type/collation; pay attention to supplementary-character-aware collations and length units. |
| Oracle Database | Pick `VARCHAR2`, `NVARCHAR2`, `CLOB`, `NCLOB` per database/national character set and driver binding behavior. |
| Other DBMSs | Check type system/charset/collation/driver docs; never copy syntax blindly from another vendor. |

These examples are **points to verify, not portability promises**. Testing on the specific DBMS and driver version determines which column types work.

### 7.2. Choosing JDBC binding mode

The program has the variable `JDBC_USE_NATIONAL`:

- `false` (default): `setString/getString` for `short_text`, convenient for DBMSs using Unicode columns with non-national text types.
- `true`: `setNString/getNString` for `short_text`, enabled only when the target column/driver actually supports national character semantics.

In both modes, `long_text` uses `setCharacterStream`/`getCharacterStream`. To genuinely test `NCLOB`, a separate test case using `setNClob/getNClob` or `setNCharacterStream/getNCharacterStream` with a matching column is needed; do not label a CLOB test as an NCLOB test.

## 8. Complete Java integration probe: `JdbcUnicodeRoundTrip.java`

The example uses a single test table. All data operations execute within a transaction and roll back at the end. If the DBMS does not support transactions, the program refuses to run the test to avoid leaving test data behind.

### 8.1. Source code

```java
import java.io.BufferedReader;
import java.io.Reader;
import java.io.StringReader;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.Types;
import java.text.Normalizer;
import java.util.Properties;
import java.util.concurrent.ThreadLocalRandom;

public final class JdbcUnicodeRoundTrip {
    private static String required(String name) {
        String v = System.getenv(name);
        if (v == null || v.isBlank()) {
            throw new IllegalArgumentException("Set environment variable " + name);
        }
        return v;
    }

    private static boolean hasJdbcType(DatabaseMetaData meta, int type)
            throws SQLException {
        try (ResultSet rs = meta.getTypeInfo()) {
            while (rs.next()) {
                if (rs.getInt("DATA_TYPE") == type) return true;
            }
        }
        return false;
    }

    private static long assertSameCharacters(String expected, Reader source)
            throws Exception {
        try (Reader a = new StringReader(expected);
             Reader b = new BufferedReader(source, 8192)) {
            long count = 0;
            while (true) {
                int ca = a.read();
                int cb = b.read();
                if (ca != cb) {
                    throw new AssertionError(
                            "Long-text mismatch at UTF-16 offset " + count);
                }
                if (ca < 0) return count;
                count++;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String url = required("JDBC_URL");
        String table = System.getenv().getOrDefault(
                "JDBC_TEST_TABLE", "jdbc_unicode_probe");
        if (!table.matches("[A-Za-z_][A-Za-z0-9_]*")) {
            throw new IllegalArgumentException(
                    "Unsafe test table identifier");
        }
        Properties props = new Properties();
        String user = System.getenv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");
        if (user != null) props.setProperty("user", user);
        if (password != null) props.setProperty("password", password);
        boolean national = Boolean.parseBoolean(
                System.getenv().getOrDefault("JDBC_USE_NATIONAL", "false"));

        String text = "Tiếng Việt Hà Nội; emoji 😀; 𐐷; e\u0301; \u00E9";
        String large = ("Lưu dữ liệu dài: 😀 | Cộng hòa | e\u0301\n")
                .repeat(55_000);
        long id = ThreadLocalRandom.current()
                .nextLong(1, Long.MAX_VALUE);

        try (Connection connection =
                     DriverManager.getConnection(url, props)) {
            DatabaseMetaData meta = connection.getMetaData();
            System.out.println("db=" + meta.getDatabaseProductName());
            System.out.println("driver=" + meta.getDriverName());
            System.out.println("advertisesNVARCHAR=" +
                    hasJdbcType(meta, Types.NVARCHAR));
            System.out.println("advertisesNCLOB=" +
                    hasJdbcType(meta, Types.NCLOB));

            if (!meta.supportsTransactions()) {
                throw new SQLException(
                        "This rollback-based probe requires transactions");
            }
            boolean previous = connection.getAutoCommit();
            connection.setAutoCommit(false);
            try {
                String insertSql = "INSERT INTO " + table +
                        " (id, short_text, long_text) VALUES (?, ?, ?)";
                try (PreparedStatement statement =
                             connection.prepareStatement(insertSql);
                     Reader content = new StringReader(large)) {
                    statement.setLong(1, id);
                    if (national) {
                        statement.setNString(2, text);
                    } else {
                        statement.setString(2, text);
                    }
                    statement.setCharacterStream(
                            3, content, large.length());
                    if (statement.executeUpdate() != 1) {
                        throw new AssertionError(
                                "Expected exactly one inserted row");
                    }
                }

                String selectSql = "SELECT short_text, long_text FROM " +
                        table + " WHERE id = ?";
                try (PreparedStatement statement =
                             connection.prepareStatement(selectSql)) {
                    statement.setLong(1, id);
                    try (ResultSet rows = statement.executeQuery()) {
                        if (!rows.next()) {
                            throw new AssertionError(
                                    "Inserted row not found");
                        }
                        String got = national
                                ? rows.getNString(1) : rows.getString(1);
                        if (!text.equals(got)) {
                            throw new AssertionError(
                                    "Unicode not preserved exactly");
                        }
                        if (!Normalizer.normalize(
                                    text, Normalizer.Form.NFC).equals(
                                Normalizer.normalize(
                                    got, Normalizer.Form.NFC))) {
                            throw new AssertionError("NFC values differ");
                        }
                        Reader longReader = rows.getCharacterStream(2);
                        if (longReader == null) {
                            throw new AssertionError(
                                    "Unexpected NULL long_text");
                        }
                        long length = assertSameCharacters(large, longReader);
                        if (length != large.length()) {
                            throw new AssertionError("Length differs");
                        }
                        System.out.println("shortExact=PASS");
                        System.out.println("longStreamExact=PASS");
                        System.out.println("largeUtf16Chars=" + length);
                        if (rows.next()) {
                            throw new AssertionError("Duplicate rows");
                        }
                    }
                }
            } finally {
                try {
                    connection.rollback();
                    System.out.println("rollback=REQUESTED");
                } finally {
                    connection.setAutoCommit(previous);
                }
            }
        }
    }
}
```

### 8.2. Explaining the example's design choices

**SQL identifier:** the program only allows `JDBC_TEST_TABLE` matching `[A-Za-z_][A-Za-z0-9_]*` before interpolating the table name into SQL. `PreparedStatement` cannot bind table/column names with `?`. In real products, table names should come from a trusted configuration allowlist, never raw user input. That pattern suffices for a demo, and **does not handle all schemas/quoted identifiers/case folding of every DBMS**.

**Test data:** `text` contains Vietnamese, non-BMP emoji, character `𐐷`, and both `e\u0301`/`\u00E9`. `large` exceeds one million UTF-16 code units, with newlines and supplementary characters.

**Metadata before writing:** `getTypeInfo()` returns SQL types advertised by the driver/DBMS, including the `DATA_TYPE` column (JDBC `Types` codes). The two flags `advertisesNVARCHAR` and `advertisesNCLOB` only indicate whether metadata lists those types, **not proving that real bind/read succeeds**.

**Transaction:** checks `supportsTransactions()` before changing `autoCommit`, then calls `rollback()` in `finally`. The table is created **before running**, avoiding CREATE/DROP inside the test since DDL auto-commits on some vendors. Still, use an **isolated test database**, because rollback behavior, triggers, or side effects vary across systems.

**PreparedStatement:** `id` is bound with `setLong`, the short string with `setString`/`setNString`, and the long string with `setCharacterStream(index, Reader, long)`. Uses `large.length()` because `Reader` reads UTF-16 `char` units, not UTF-8 byte counts.

**Reader lifecycle:** `content` stays open until after `executeUpdate`; the Reader read from `ResultSet` is compared and closed **while `ResultSet` is still open**.

**Exact readback:** `text.equals(got)` fails the test if the DB/driver alters code units, such as unintended normalization or replacing emoji. An additional NFC check helps diagnostics, yet **does not replace exact equality**.

**Long-text streaming:** `assertSameCharacters` reads each UTF-16 char via `Reader` and compares with expected, returning the actual char count received. It optimizes memory on the **ResultSet reading** side, though the `large` fixture is still built in RAM to hold the expected string. For huge data, replace with a verified streaming generator/digest contract.

**Cleanup:** `rollback` is invoked even if assertions fail. If the connection/DBMS drops mid-way, the program cannot guarantee cleanup of all external effects; run only in a safe test environment.

### 8.3. Compiling

```bash
javac --release 17 -encoding UTF-8 JdbcUnicodeRoundTrip.java
```

Compiling requires only the JDK; **running** requires the vendor JDBC driver/library on the runtime classpath and a real DB/test table.

### 8.4. Running against your database

On Linux/macOS, after confirming URL/driver/database/sandbox:

```bash
# Export variables with actual configuration values for your test environment.
# Never write credentials into source code or commit them to a repository.
export JDBC_URL
export JDBC_USER
export JDBC_PASSWORD
export JDBC_TEST_TABLE=jdbc_unicode_probe
export JDBC_USE_NATIONAL=false

# Set driver.jar to the path of the properly installed/supplied driver JAR.
java -cp "driver.jar:." JdbcUnicodeRoundTrip
```

The `export JDBC_URL` lines merely export variables **already supplied by your shell/secrets tool**; if missing, the program reports missing `JDBC_URL` instead of connecting. In CI pipelines, inject secrets securely. Never place real passwords in docs, sample repos, or command logs.

On Windows PowerShell:

```powershell
# JDBC_URL, JDBC_USER, and JDBC_PASSWORD must be pre-configured
# via your corresponding test environment/secrets system.
$env:JDBC_TEST_TABLE = "jdbc_unicode_probe"
$env:JDBC_USE_NATIONAL = "false"
java -cp 'driver.jar;.' JdbcUnicodeRoundTrip
```

**This is a conditional runnable example**, with no fixed stdout from a DBMS. The `db=...`/`driver=...` lines, metadata flags, and `largeUtf16Chars=...` depend on the database/driver/schemas. If assertions pass, you will see `shortExact=PASS`, `longStreamExact=PASS`, and `rollback=REQUESTED`. **The integration program was not run against a real DBMS during this verification**, so no PASS is claimed for any specific vendor.

## 9. What to inspect in DatabaseMetaData?

`DatabaseMetaData` helps inspect the actual environment:

| API | Information | Limitations |
| --- | --- | --- |
| `getDatabaseProductName()` / `getDatabaseProductVersion()` | DBMS and version. | Not an automatic compatibility lookup table for every feature. |
| `getDriverName()` / `getDriverVersion()` | JDBC driver/version. | Different drivers on the same DB version can behave differently. |
| `getTypeInfo()` | Advertised SQL types, JDBC `DATA_TYPE`, and `TYPE_NAME`. | An `NVARCHAR`/`NCLOB` entry does not guarantee every setter/column combination works. |
| `getColumns(...)` | Schema, column type, type name, column size, nullability, and other metadata. | Case sensitivity / schema / catalog wildcards vary by vendor; cross-check real DDL. |
| `supportsTransactions()` | DB/driver advertises transaction support. | Does not prove the table in use has proper rollback semantics. |
| `supportsBatchUpdates()` | Advertises JDBC batch update support. | Does not prove throughput/atomicity/LOB streaming in batches. |
| `getMaxCharLiteralLength()` | Character literal limit the DB can process. | Not directly the LOB bind parameter limit; 0 may mean unknown/unlimited. |
| `getMaxRowSize()` | Row size limit advertised by metadata. | Does not substitute for real LOB / out-of-row storage limits. |
| `getSQLStateType()` | SQLState flavor reported by driver. | Does not make every vendor use identical error codes. |
| `getDefaultTransactionIsolation()` | Default isolation level. | Does not prove all transaction/LOB features are supported. |

Example column probe snippet:

```java
// Place inside a method with Connection c and matching test table.
DatabaseMetaData meta = c.getMetaData();
try (ResultSet columns = meta.getColumns(
        null, null, "jdbc_unicode_probe", "%")) {
    while (columns.next()) {
        System.out.println(columns.getString("COLUMN_NAME")
                + " -> " + columns.getString("TYPE_NAME")
                + " / size=" + columns.getInt("COLUMN_SIZE"));
    }
}
```

**Note** that `getColumns` follows catalog/schema patterns and per-DBMS identifier-case rules; if it returns no rows, you may need to pass the exact schema/casing rather than **immediately concluding the table does not exist**.

Similarly, `ResultSetMetaData.getColumnType/getColumnTypeName` provides info on SELECT results, useful when mapping `CLOB`/`NCLOB`/`VARCHAR`. Both metadata sources must be cross-checked against the actual schema and integration tests.

### 9.1. Unsupported features must be verified operationally

A driver may throw:

```java
java.sql.SQLFeatureNotSupportedException
```

when `setNString`, `setNCharacterStream`, `setNClob`, or `getNClob` is unsupported. However, another `SQLException` may occur (conversion/unsupported type/driver-specific). Catch and clearly report **which method, which column SQL type, which DB/driver version, and which SQLState/vendor code**.

Do not silently fall back every unsupported national stream to binary or another type: that can alter semantics or corrupt Unicode. A fallback is only valid when **verified** that the column and driver truly preserve Unicode under the new binding.

## 10. What layers should a DBMS support test suite contain?

A reliable test suite can be separated into:

### 10.1. Java-side unit tests

- Unicode fixtures and `Normalizer`.
- Strict UTF-8 encode/decode; rejecting invalid surrogates.
- Large payload generation via generators.
- Comparing `Reader`s by chunks, independent of timing.
- Checking surrogate pair boundaries and string length units.

**Requires no DB**, fast and deterministic. Section 6's program is an example.

### 10.2. Driver discovery and environment checks

- Driver JAR present at runtime; `DriverManager.getConnection` accepts vendor URL.
- Driver version and DB product/version recorded.
- Database charset/column types/collations verified.
- Test credentials scoped strictly to test environments, never production.
- LOB/network timeouts/buffer settings recorded in test reports.

### 10.3. Integration round-trip tests

- `setString/getString` on Unicode-compatible text.
- `setNString/getNString` **only when** DB/driver support national types.
- `setCharacterStream/getCharacterStream` on large text.
- `setNClob/getNClob` or `setNCharacterStream/getNCharacterStream` on appropriate NCLOBs.
- `setBinaryStream/getBinaryStream` for BLOBs with well-defined bytes.
- NULL vs. empty, near-limit and over-limit payloads.
- Exact equality and optional Unicode normalization/collation tests.
- Transaction rollback/cleanup.
- Very large data with memory/latency instrumentation.

### 10.4. Compatibility matrix

For each combination of **DBMS version × JDBC driver version × Java runtime × charset/collation × column type**, record:

| Item | Result to record |
| --- | --- |
| `setString/getString` | PASS/FAIL, exact comparison, SQLState on error. |
| `setNString/getNString` | PASS/UNSUPPORTED/FAIL per national column type. |
| `setCharacterStream/getCharacterStream` | PASS/FAIL, size and read/write duration. |
| `setNClob/getNClob` | PASS/UNSUPPORTED/FAIL, LOB locator cleanup. |
| Unicode BMP + supplementary | Are code points/UTF-16 char units preserved? |
| NFC vs NFD | Does DB preserve raw representation or normalize? How does SQL equality/collation behave? |
| LOB 1 MB / 10 MB / multi-GB (if applicable) | Memory, time, errors, driver buffering behavior. |
| Truncation | Error/warning/readback mismatch, SQLState, and DB settings. |
| Transactions | Does rollback remove the test row? |
| Batch updates | Supported, and actually suitable for LOB streams? |
| Schema/index | Do unique/search/order/collation match business rules? |

**Do not turn "UNSUPPORTED" into "PASS"**; an API unsupported by a driver is a compatibility result that must be displayed clearly. And do not treat metadata advertising support as a passing round-trip result.

## 11. Unicode normalization, collation, search, and unique keys

Suppose two strings:

```text
café      (U+00E9: composed é)
café     (e + U+0301: decomposed)
```

In Java, two strings may fail `equals` even if they render similarly. In a DB, a collation may treat them as equal or distinct depending on vendor/collation/version. A `UNIQUE` index, `ORDER BY`, `LIKE`, and `=` do not share universal "byte-for-byte code point sequence" semantics across all systems.

Therefore, there are at least **three distinct requirements**:

1. **Storage fidelity:** read back exactly what was written.
2. **Search equivalence:** when searching, should users typing NFC/NFD or different accents match?
3. **Uniqueness/security:** should visually similar strings be merged or kept distinct per product policy?

If the product needs normalization for search, you can store the **raw value** and add a **canonical search key** generated under documented rules. Do not silently normalize/casefold all stored data if there are identity, legal, or digital-signature consequences.

**Important:** `Normalizer` is **not** equivalent to `String.toLowerCase`, Unicode case folding, or DB collation. And a SQL `WHERE text = ?` match does not prove the raw data was preserved intact. Always test `SELECT` and compare exact in Java to verify storage.

### 11.1. Collation and index behavior can change across upgrades

CLDR/Unicode tables, DBMS collations, and driver conversion logic can change between versions. Maintain regression tests for personal names, addresses, accented Vietnamese, emoji, and case-insensitive queries after upgrading DBMS/driver/JDK.

Do not write tests hardcoding the sort order of similar strings and assume it holds for every collation. Always record the DB version and collation (e.g., case/accent sensitivity) of the verified environment.

## 12. Bytes, chars, code points, and length limits

| Expression | What does it count? | Suitable as JDBC Reader length? |
| --- | --- | --- |
| `s.length()` | Java UTF-16 code units. | **Yes**, with `StringReader` over `s` in length-based overloads. |
| `s.codePointCount(0, s.length())` | Unicode code points. | **Not necessarily**, because supplementary chars occupy 2 UTF-16 units. |
| `s.getBytes(UTF_8).length` | UTF-8 bytes. | **No**, not character-stream length; use for binary byte payloads. |
| `Clob.length()` | Character count per JDBC CLOB abstraction. | `long`, driver/DBMS semantics dependent; do not automatically apply to bytes. |
| `ResultSetMetaData.getPrecision` | Precision metadata for column. | Not directly the UTF-8 payload size on wire. |

Example:

```java
String emoji = "😀";
int utf16 = emoji.length(); // 2
int points = emoji.codePointCount(0, emoji.length()); // 1
int utf8Bytes = emoji.getBytes(StandardCharsets.UTF_8).length; // 4
```

All these numbers are accurate **in their respective units**. Enforcing a UI limit like "100 characters" may require defining grapheme clusters, not `String.length()`. For the DBMS, you must know whether the column limits by bytes/code points/UTF-16 units and leave headroom for supplementary characters.

**Do not supply a wrong stream length:** passing `utf8Bytes` to `setCharacterStream` can make the driver wait for more characters or throw an error, depending on overload/implementation. Conversely, passing `String.length()` to `setBinaryStream` can truncate bytes.

## 13. JDBC features and large data: performance traps

- `getString` may materialize an entire large value into a Java `String`, causing heap pressure.
- `setCharacterStream` **allows** passing a `Reader`, yet the driver may buffer data before sending; measure in practice.
- A batch INSERT of many LOBs may hold Readers/buffers for a long time; test batch size, transactions, and driver memory.
- Per-row autocommit can increase log/round-trip overhead; group transactions sensibly without creating oversized transactions causing disk pressure.
- `ResultSet.setFetchSize`/`Statement.setFetchSize` is a **hint**, not a guarantee of server cursors/streaming on every driver.
- `PreparedStatement.setFetchSize` and JDBC fetch settings do not automatically turn a `CLOB` into a constant-memory stream.
- The driver may close input streams when the statement executes or when the statement/result set closes; keep stream scopes accurate and finish reading before advancing rows if needed.
- A driver may cap LOB streaming payloads via network packet/SSL/TLS buffers or row limits; test both failures and throughput.
- Large `SQLException`s or timeouts need classification; avoid infinite retries on a broken transaction/connection.

### 13.1. Stress tests must also measure the DB server

Useful metrics:

- Client heap/GC, resident memory, allocation, time-to-first-byte.
- Database CPU, WAL/redo/transaction log, temporary storage, LOB tablespace.
- Network throughput and reconnects.
- Average/p95/p99 insert/read latency by text size.
- Truncation/unsupported feature errors by driver/version.
- Connection pool active/idle/waiting counts, acquisition timeout, and max lifetime.
- Batch throughput, rollback cost, cleanup time.

Huge data tests should run in a **quota-limited sandbox** so they do not fill production storage or transaction logs. Never treat `rollback` as free: the DB may still burn log space, CPU, locks, and side effects before reverting.

## 14. DBMS-specific Unicode considerations

### 14.1. MySQL — prefer utf8mb4

In MySQL 8.4, official documentation confirms:

- `utf8mb4` supports both BMP **and supplementary** Unicode characters, up to 4 UTF-8 bytes per character.
- `utf8mb3` supports only the BMP and is **deprecated**; do not select it for new applications.
- The alias `utf8` has historical ties to `utf8mb3`, so when emoji/supplementary characters are needed, **explicitly configure `utf8mb4`** across DB/column/connection settings.

Test not only `SHOW CREATE TABLE` but also connection character set, column collation, JDBC driver version, and emoji round-trips. Do not rely on MySQL JDBC `getNString` behaving identically to Oracle/SQL Server; each driver has its own type mapping.

### 14.2. Microsoft SQL Server — NVARCHAR and collation

SQL Server provides `NCHAR`/`NVARCHAR` for Unicode text. Microsoft documentation distinguishes supplementary-character-aware collations (noted with `_SC` and newer collations) and UTF-8 collations for `VARCHAR` on supporting versions.

When testing supplementary emoji, pay attention to SQL string lengths/substrings and collation: the same string may be processed by SQL functions by code units or code points depending on collation. Do not assume SQL Server's `LEN` counts the same thing as `String.length()` or vice versa.

### 14.3. PostgreSQL and other Unicode DBMSs

PostgreSQL with a UTF8 database encoding can use `TEXT`/`VARCHAR` to store Unicode; calling `setNString` is not a universal requirement for all Unicode text. Choose the JDBC setter based on **actual column mapping**, not an assumption that "Unicode => N prefix".

With Oracle Database, distinguish the database character set from the national character set, `VARCHAR2`/`NVARCHAR2`/`CLOB`/`NCLOB` types, and the corresponding JDBC driver capabilities.

**Cross-DBMS lesson:** a Java API method name exists across every JDK, yet feature support, SQL types, length semantics, collation, and conversions depend on **server + driver + column schema**. No single metadata call substitutes for round-trip tests.

## 15. Safety, security, and correctness when testing JDBC

- Use `PreparedStatement` exclusively for data values; never concatenate user input directly into SQL.
- SQL table/column identifiers cannot be bound via `?`; only use controlled/allowlisted names.
- Never place database credentials in source code, sample READMEs, test output, or CI logs.
- Separate test accounts from production, granting least privilege.
- Do not put real user text/PII into test datasets unnecessarily.
- Use controlled synthetic test fixtures.
- Manage `Connection`/`Statement`/`ResultSet`/`Reader` lifecycles properly, closing with try-with-resources.
- When using `Clob`/`Blob`/`NClob` locators, review `free()`/`close()` contracts and transaction scope.
- Catch `SQLFeatureNotSupportedException` or `SQLException` and log DB/driver version, operation, and SQLState; never force a lossy fallback.
- Define upfront whether expected round-trip is **exact code units** or normalization-equivalent; do not change criteria after a test fails.
- Never run multi-GB LOB stress tests against a production database or an unquota'd network/cluster.
- Verify transaction cleanup and ensure test tables do not retain leftover data after assertion failures.
- Never store raw credentials or full connection URLs in public reports; URLs can contain secrets.

## 16. Common pitfalls

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Emoji becomes `?` | Charset/column/driver conversion lacks supplementary support. | Write `😀`/`𐐷`, read exact, check DB charset. |
| Vietnamese loses diacritics | Wrong encoding/collation/transcoding before or inside JDBC. | Test UTF-8 input, parameter binding, raw readback. |
| Strings look identical in UI yet `equals=false` | NFC vs NFD / combining marks. | Compare code points and `Normalizer`. |
| SQL equality differs from Java `equals` | DB collation case/accent normalization. | Test SQL `=`/unique separately from raw readback. |
| `VARCHAR(n)` truncates unexpectedly | Length unit/charset/DB mode differs from expectation. | Test n−1, n, n+1 and read back exact. |
| `setNString` unsupported | Driver/server/column lacks matching national character semantics. | `getTypeInfo` + bind/read tests on real schema. |
| Metadata lists `NCLOB` yet test fails | Type advertisement does not guarantee all overloads and driver behavior. | Call `setNClob/getNClob` on a real column. |
| Reader sent with wrong length | Confusing UTF-8 bytes/code points with UTF-16 Reader chars. | With `StringReader` use `String.length()`. |
| Large payload causes OOM | Calling `getString/getBytes` or driver buffering. | Stream and profile heap, check driver config. |
| Reader closed too early | Closed before `executeUpdate` finished reading. | Keep open within statement execution scope. |
| ResultSet stream read fails | Advancing row / closing statement before finishing read. | Read completely before `rs.next()`/close. |
| `Clob` locator invalid | Exceeded transaction/connection lifecycle. | Read/free within defined scope. |
| `SQLFeatureNotSupportedException` | JDBC feature/overload unimplemented by driver. | Check driver docs, record feature support matrix. |
| Unsupported conversion throws different `SQLException` | Not all drivers throw the same exception class. | SQLState/vendor code + observed readback. |
| DB rollback does not delete data | Table/engine/DDL/triggers violate transaction assumptions. | Test in sandbox, inspect storage/engine. |
| Test reports PASS yet SQL search fails | Tested storage only, not collation/index. | Test search/unique/order per requirements. |
| Data loss on driver/JDK upgrade | Changed mapping/encoding/driver buffering/collation. | Regression test version combinations. |
| Non-BMP char split across stream chunks | Parser/streaming code split surrogate pair. | Test emoji right on buffer boundaries. |
| Input with lone surrogate gets replaced | Default encoder uses replacement policy. | `CharsetEncoder` with `REPORT`. |
| Database stress test causes disk/lock pressure | Huge payloads and heavy transactions/logs. | Use quota-enforced test DB with monitoring. |

## 17. Pre-release QA checklist

1. Recorded DBMS/version, JDBC driver/version, JDK version, charset, and collation of the test environment?
2. Test table has exact column types/sizes matching the real schema?
3. Fixtures include both precomposed and decomposed Vietnamese?
4. Includes emoji and non-emoji supplementary code points?
5. Tested Unicode code units, code points, and UTF-8 bytes separately?
6. Tested empty text vs. SQL NULL?
7. Tested boundary strings at n−1, n, n+1 per column semantics?
8. `setString/getString` exact round-trip PASS on primary text columns?
9. `setNString/getNString` tested when DB supports national chars, never assumed PASS by default?
10. `setCharacterStream/getCharacterStream` tested with large payloads and properly scoped Readers?
11. `NCLOB` tested separately via `setNClob/getNClob` when needed?
12. Binary BLOB tested via byte streams separately, without confusing text encodings?
13. `DatabaseMetaData.getTypeInfo` saved alongside real API execution results?
14. Checked warnings/truncation/SQLState instead of just `executeUpdate()==1`?
15. Checked raw Java String equality **and** normalization/search/collation per product goals?
16. Streaming profiled for memory, latency, and resource lifecycle?
17. Tested transaction rollback/cleanup and ensured no leftover test rows?
18. Pool/connection limits and stress test quotas defined?
19. Real query use cases use `PreparedStatement` and prevent SQL injection?
20. Re-tested whenever upgrading JDK/driver/DBMS/charset/collation?

## 18. Practice exercises

**A — Unicode units.** For `"😀"` and `"e\u0301"`, print `length`, `codePointCount`, and UTF-8 byte length. Why can't one value replace all three units?

**B — NFC/NFD.** Create `"\u00E9"`/`"e\u0301"` pairs. Test raw equality, NFC equality, and NFD equality. Choose policies for storing user names vs. building search keys.

**C — Malformed characters.** Change the `"\uD83D"` sample in `UnicodeFixturesCheck` to a valid high-surrogate + low-surrogate pair; see if the encoder still throws. Explain the difference between reject and replace policies.

**D — Large Reader.** Increase `repeat` from 55,000 to 150,000 in a sandbox test and measure heap/time. Distinguish a program using a String fixture from one generating chars truly on the fly via stream.

**E — Database round-trip.** Set up a dedicated table on your DBMS, choose Unicode-safe columns, and run `JdbcUnicodeRoundTrip`. Record DB/driver versions, metadata, and exact assertions. Do not run on production tables.

**F — National character APIs.** If your driver has national types, run with `JDBC_USE_NATIONAL=true` and matching columns. If unsupported by the driver, record UNSUPPORTED rather than altering the test to hide the error.

**G — LOB.** Add a test for `setNClob/getNClob` or `setBinaryStream/getBinaryStream`, using a table with matching column types. Verify exact value/digest and cleanup.

**H — Truncation.** Test a string exceeding column width in a sandbox. Observe errors, warnings, or raw mismatches; do not assume every DB rejects identically.

**I — Collation.** Test SQL equality, uniqueness, and `ORDER BY` on two differently represented strings, checking both case and accent sensitivity. Compare against Java `String.equals`.

**J — Compatibility.** Re-run the same fixture suite across two JDBC driver versions or two supported DBMSs. Build a PASS/UNSUPPORTED/FAIL table per API and column type.

## 19. Self-check questions

**Question 1.** Does `String.length()` of `"😀"` return 1?

**Answer:** No, Java `String` uses UTF-16; this supplementary code point occupies 2 `char`s. `codePointCount` returns 1, and UTF-8 takes 4 bytes.

**Question 2.** If a SQL INSERT succeeds, can a Unicode round-trip be considered PASS?

**Answer:** Not yet. You must SELECT back and compare exact, test both BMP and supplementary characters, and check for truncation/conversion issues.

**Question 3.** Is `setNString` always more correct than `setString` when a string contains Vietnamese?

**Answer:** No. API choice depends on SQL column national-character semantics, the driver, and the DBMS. A `TEXT`/`VARCHAR` column with an appropriate Unicode charset can work accurately with `setString`.

**Question 4.** Does `getTypeInfo` advertising `NCLOB` guarantee `setNClob/getNClob` works on every column?

**Answer:** No. Metadata is information advertised by the driver; real testing is needed with the exact column type, driver/version, and overload.

**Question 5.** Why test emoji when Vietnamese has already been tested?

**Answer:** Many Vietnamese characters are in the BMP; emoji are often outside the BMP and need surrogate pairs / 4-byte UTF-8. A system supporting only BMP can PASS Vietnamese yet FAIL emoji.

**Question 6.** Why does `setCharacterStream` pass `large.length()` rather than `getBytes(UTF_8).length`?

**Answer:** A Reader supplies chars, not bytes. For a `StringReader`, the UTF-16 `char` count is `String.length()`; UTF-8 bytes can be larger.

**Question 7.** Does `getCharacterStream` guarantee the JVM always uses O(1) memory for a multi-GB LOB?

**Answer:** No. The API enables streaming reads; the driver, database protocol, and client layers may still buffer. Measure in practice.

**Question 8.** Why distinguish NFC equivalence from Java raw equality and DB collation?

**Answer:** Two strings can have different Unicode representations while being canonically equivalent, and collation can treat different strings as equal; the three criteria are not identical.

**Question 9.** Is `SQLFeatureNotSupportedException` a sign that the database corrupted Unicode data?

**Answer:** No. It indicates a JDBC method/feature is unsupported by the driver. Record UNSUPPORTED and test a suitable alternative rather than assuming data corruption.

**Question 10.** Which DBMS did the test prove PASS?

**Answer:** No DBMS was run in this lesson. The Java-only program ran and passed, and the JDBC integration program compiled; real DBMS results depend on the environment you configure and can only be recorded after execution.

## 20. Official, current documentation

- [PreparedStatement — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): `setString`/`setNString`, `setCharacterStream`/`setNCharacterStream`, `setNClob`, `setBinaryStream`, and `SQLFeatureNotSupportedException`.
- [ResultSet — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): `getString/getNString`, character streams, CLOB/NCLOB/BLOB, result lifecycle.
- [DatabaseMetaData — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DatabaseMetaData.html): `getTypeInfo`, `getColumns`, support flags, and product/driver metadata.
- [Types — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Types.html): `VARCHAR`, `NVARCHAR`, `CLOB`, `NCLOB`, `BLOB`, and type codes.
- [Clob — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Clob.html), [NClob](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/NClob.html), [Blob](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Blob.html): LOB streams, length, and cleanup.
- [SQLFeatureNotSupportedException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html), [DataTruncation](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DataTruncation.html): unsupported features and truncation diagnostics.
- [Normalizer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): NFC/NFD/NFKC/NFKD, Unicode normalization.
- [MySQL 8.4 Unicode support](https://dev.mysql.com/doc/refman/8.4/en/charset-unicode.html): `utf8mb4`, supplementary characters, and deprecated `utf8mb3`.
- [SQL Server Unicode and collations](https://learn.microsoft.com/en-us/sql/relational-databases/collations/collation-and-unicode-support): `NVARCHAR`, supplementary characters, and collation behavior.

**Key takeaway:** JDBC Unicode testing must **write → read back → compare accurately**, not merely verify INSERT success. Large data requires distinguishing **chars, code points, UTF-8 bytes, and column limits**, reading/writing streams with proper lifecycles, and measuring memory/driver buffering. DBMS feature support requires checking **schema + metadata + real operational tests**, since an API existing in the JDK does not guarantee the driver/server supports every national/LOB method. The Java-only suite only verifies fixtures; JDBC integration can only be considered PASS after running against the specific DBMS/driver/version and rolling back cleanly.
