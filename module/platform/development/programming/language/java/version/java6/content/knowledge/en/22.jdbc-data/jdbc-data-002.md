# setNString, getNString, and Unicode Data in JDBC (Java 17+)

## 1. The problem to understand properly

Java uses `String` to represent text in UTF-16. When storing Vietnamese, Japanese, international proper names, emoji, or mathematical characters in a database, an application must ensure **characters are transmitted and read back accurately**, without turning into question marks, losing diacritics, splitting in the middle of a surrogate pair, or comparing incorrectly.

JDBC provides two similar-looking method groups:

- `PreparedStatement.setString(int, String)` and `ResultSet.getString(...)`: pass/read string values via JDBC's standard string type mapping.
- **`PreparedStatement.setNString(int, String)` and `ResultSet.getNString(...)`**: **national character** APIs for **`NCHAR`, `NVARCHAR`, or `LONGNVARCHAR`** columns/parameters.

The letter **N** here denotes a JDBC/SQL **national character type**, **not** an operation that adds Vietnamese accents, automatically changes the charset to UTF-8, or automatically normalizes Unicode. Both `setString` and `setNString` accept a Java `String`. The difference lies in the **requested SQL type and how the JDBC driver transmits data to the database**.

This lesson distinguishes three layers:

1. **Java layer:** `String` holds a sequence of UTF-16 code units; it may contain characters outside the BMP using surrogate pairs.
2. **JDBC/driver layer:** `setNString` requests binding using a national character SQL type; `getNString` requests reading an appropriate column into a Java String; this feature **may not be supported by the driver**.
3. **Database layer:** schema, encoding/character set, collation, column length, size limits, SQL dialect, and server version determine how data is actually stored and compared.

**Rule of thumb:** Choose the right Unicode column type for the **specific DBMS**, use the JDBC method matching the contract, and then **test the round-trip on the real driver and database**. Do not assume calling `setNString` fixes every Unicode bug, and do not conclude `setString` always loses Unicode.

The content follows Java SE 17+ APIs still supported in Java SE 25 documentation; do not use the deprecated `setUnicodeStream` as a new approach.

## 2. Distinguishing SQL types and JDBC mappings

JDBC defines type constants in `java.sql.Types` and an enum in `java.sql.JDBCType`. Typical national character types:

| JDBC type | SQL family | How to interpret |
| --- | --- | --- |
| `Types.NCHAR` / `JDBCType.NCHAR` | `NCHAR` | Fixed-length national character |
| `Types.NVARCHAR` / `JDBCType.NVARCHAR` | `NVARCHAR` | Variable-length national character |
| `Types.LONGNVARCHAR` / `JDBCType.LONGNVARCHAR` | `LONGNVARCHAR` | Large national character value, DBMS-dependent |
| `Types.NCLOB` / `JDBCType.NCLOB` | `NCLOB` | National character large object |
| `Types.CHAR` / `VARCHAR` / `LONGVARCHAR` | Non-national character types | **Can still fully support Unicode** when charset/collation/DBMS allow |
| `Types.CLOB` | Character large object | Unicode capability depends on schema/database/driver |

`setNString` is suitable for the three types **NCHAR/NVARCHAR/LONGNVARCHAR** and can adapt according to the driver's size limits. For `NCLOB`, the more specialized APIs are `setNClob`/`getNClob`, or `setNCharacterStream` if supported by the driver.

**Important:** there is no portable rule that every DBMS has these exact SQL keywords. Java/JDBC defines **mapping capabilities**, not a requirement that PostgreSQL, Oracle, SQL Server, and MySQL share the same column types or internal charsets. Even the column type name `NVARCHAR` can be vendor-specific. Read the driver documentation and run tests before deploying to production.

### The letter N does not mean Java String "starts as UTF-8"

- Java `String` holds Unicode text in **UTF-16 code units**.
- `setNString` takes a `String`, **not a byte array containing UTF-8**.
- The driver converts Java text to the required wire/database representation according to its contract.
- The database may store it as UTF-16, UTF-8, or another encoding depending on the product, column type, and collation.
- `getNString` returns a **Java String**, not bytes or charset metadata.
- These methods do not perform `NFC`/`NFD` normalization or general case folding.

Do not blindly use `new String(value.getBytes(...), ...)` to "fix Unicode" before `setNString`. When the Java input is already valid, converting to bytes and decoding with the wrong charset can corrupt the data **right inside the JVM**.

## 3. `PreparedStatement.setNString(...)`: binding Unicode data with the right type

Java SE 25 Javadoc:

~~~java
void setNString(int parameterIndex, String value) throws SQLException;
~~~

- `parameterIndex` is the **position of the `?` placeholder in SQL**, **1-based**, not 0-based.
- `value` is a `String`; the driver converts it to SQL `NCHAR`/`NVARCHAR`/`LONGNVARCHAR` depending on size and driver capabilities.
- If the index is wrong, the statement is closed, the driver does not support the national character set, the data cannot be converted, or a DB error occurs, a `SQLException` may be thrown; specifically, an unsupported method may throw **`SQLFeatureNotSupportedException`**.
- `setNString` **only binds the parameter**; it does not execute SQL on its own; you must call `executeUpdate`, `executeQuery`, or `execute` depending on the statement.

Example of a practical JDBC snippet with a national character column:

~~~java
String input = "Xin chào, 東京 😀";
String sql = "INSERT INTO note_text (id, body) VALUES (?, ?)";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, 42L);
    statement.setNString(2, input);
    int affected = statement.executeUpdate();
}
~~~

This is **illustrative code inside a method**, assuming a provided `dataSource` and a database containing a `note_text` table with an appropriate `body` column, such as `NVARCHAR` on a supporting DBMS. It requires importing `Connection`, `PreparedStatement`, and handling `SQLException`. **There is no fixed stdout** because the example depends on a real database/driver/schema.

### Why use PreparedStatement instead of SQL string concatenation?

Wrong:

~~~java
String sql = "INSERT INTO note_text (body) VALUES ('" + input + "')";
~~~

This is an **illustrative anti-pattern**. Concatenating input into SQL causes **SQL injection**, escaping bugs, and dialect-dependent Unicode string literal issues. With a JDBC parameter:

~~~java
PreparedStatement statement =
        connection.prepareStatement("INSERT INTO note_text (body) VALUES (?)");
statement.setNString(1, input);
~~~

This is an illustrative snippet inside a method with an existing connection/input; in real code, close the statement with try-with-resources. The driver is responsible for transmitting the **parameter value**, without pasting user text into the SQL command.

**`setString` also protects against SQL injection** when used via `PreparedStatement`. `setNString` is not a "more secure version" of `setString`; it is a **national character type mapping request**, and its correctness depends on the database schema and driver.

### SQL NULL differs from an empty string

~~~java
statement.setNString(1, "");            // An empty String.
statement.setNull(2, Types.NVARCHAR);    // SQL NULL of type NVARCHAR.
~~~

This is an **illustrative snippet** with two SQL parameters and importing `java.sql.Types`. How a column stores an empty string can depend on the DBMS (especially differing in Oracle), but at the binding API level you must clearly distinguish the intent of **empty text** vs **SQL NULL**.

You may encounter code like `statement.setNString(index, null)`; handling `null` in the setter depends on mapping and driver. When expressing a SQL NULL with a **defined type**, `setNull(index, Types.NVARCHAR)` is clearer and easier to test. `Types.NCHAR` or `Types.LONGNVARCHAR` may fit if the column requires that type.

### How are Vietnamese diacritics and emoji transmitted?

~~~java
String value = "Tiếng Việt 😀";
statement.setNString(1, value);
~~~

`value` contains Vietnamese characters in the BMP alongside **U+1F600 GRINNING FACE** outside the BMP. Java `String` holds U+1F600 as a surrogate pair of two `char`/code units. The method accepts the String as-is; you do not need to split the emoji into two SQL values, pass two parameters, or manually UTF-8 encode it.

If the column/DBMS does not support all code points, errors, data loss, or character replacement may occur depending on the driver/server/config. **Only an insert and read-back test on the real DB** confirms that your deployment satisfies the required Unicode contract.

## 4. `ResultSet.getNString(...)`: reading back into a Java String

Two standard overloads:

~~~java
String getNString(int columnIndex) throws SQLException;
String getNString(String columnLabel) throws SQLException;
~~~

- `columnIndex` is the **1-based position of the column in SELECT**, not the property order of an entity.
- `columnLabel` is the **column label**, specifically an alias created by `AS` in the query; if `AS` is not used, it is typically the column name.
- Both return a `String` for `NCHAR`/`NVARCHAR`/`LONGNVARCHAR` values.
- If the value is **SQL NULL**, the result is **Java `null`**.
- When the method is unsupported by the JDBC driver, it may throw **`SQLFeatureNotSupportedException`**; other errors use `SQLException`.
- You must call `rs.next()` and verify a row exists before reading `getNString`; when rows are exhausted, `next()` returns `false`.

Example:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement query = connection.prepareStatement(
             "SELECT body AS localized_body FROM note_text WHERE id = ?")) {
    query.setLong(1, 42L);

    try (ResultSet rows = query.executeQuery()) {
        if (rows.next()) {
            String text = rows.getNString("localized_body");
            if (text == null) {
                System.out.println("SQL NULL value");
            } else {
                System.out.println("Received " + text.codePointCount(0, text.length())
                        + " code points");
            }
        }
    }
}
~~~

This is **illustrative code inside a method** with a valid `dataSource` and schema; it is not a self-contained runnable file because it needs a real DB. `getNString("localized_body")` uses the alias in the SELECT, not necessarily the physical name `body`.

### When to use `wasNull()`?

JDBC `ResultSet.wasNull()` returns `true` if the value **of the most recent getter call** was SQL NULL. For `getNString` returning a `String` object, checking `text == null` is sufficient in many cases. `wasNull()` is useful when a uniform mechanism is needed for getters returning primitives, such as `getInt` returning 0 for both SQL NULL and the value 0.

~~~java
String value = rows.getNString("optional_text");
boolean sqlNull = rows.wasNull(); // Call immediately after the getter to check.

if (sqlNull) {
    // Database column is SQL NULL.
} else if (value.isEmpty()) {
    // Empty String present.
}
~~~

This is an illustrative snippet placed **after `rows.next() == true`**. **Do not call another getter between `getNString` and `wasNull()`**, because `wasNull()` will then describe **the most recently called getter**, no longer describing `optional_text`.

### Can `getString` read Unicode?

Possibly yes. **Do not claim that `getString` or `setString` is "ASCII-only".** On PostgreSQL using UTF-8 or MySQL using `utf8mb4` with an appropriate `VARCHAR`/`TEXT` column, a regular String can store/read full Unicode. SQL Server also offers `VARCHAR` with UTF-8 collation in modern versions.

`getNString` is designed for JDBC **national character** SQL types. If the DBMS/driver lacks a corresponding NCHAR/NVARCHAR mechanism, the driver may not support it or may handle it with specific rules. Choose based on the **schema**, not on a gut feeling that "Vietnamese characters require NString".

## 5. Data pipeline from Java to Database and back

~~~text
Java String (UTF-16 code units)
          │
          │ setNString(parameterIndex, value)
          ▼
PreparedStatement + JDBC Driver
          │  maps to SQL national character parameter
          │  per driver and DBMS capabilities
          ▼
Database column NCHAR/NVARCHAR/LONGNVARCHAR (if schema has it)
          │  stored internally depending on database/charset/collation
          │
          │ SELECT ...
          ▼
JDBC Driver + ResultSet
          │
          │ getNString(columnIndex/columnLabel)
          ▼
Java String  → compare values and code points
~~~

Both sides must be tested. If the input `String` is already corrupted before JDBC, no setter can restore the original characters. If the driver encodes accurately but the schema uses a column type whose character set cannot represent the characters, the system can still lose data. And if the database stores it properly while the terminal/font renders boxes, **that may just be a display issue**, not proof that the data in the DB is wrong.

Verify by **code points, values, and appropriate bytes/encoding**, not merely by inspecting glyph shapes on a console.

## 6. Runnable Java 17+ program without a database: testing the API contract

To verify how `setNString`, `setNull`, `getNString`, `wasNull` are called and how Unicode/SQL NULL/empty string are distinguished, the following program uses a **simulated dynamic proxy** for `PreparedStatement` and `ResultSet`. It opens no TCP connections, uses no PostgreSQL/SQL Server/Oracle/MySQL, and **does not verify encoding in a real database**.

This separation is intentional:

- **Unit-style contract test:** the API is called with the right parameter indices, handling Java String, SQL NULL, Unicode, and code points.
- **Integration test:** uses a real driver, DB server, schema, and collation; only this proves Unicode data round-trips accurately through the database.

Create a single file **`NStringContractDemo.java`** with the complete contents:

~~~java
import java.lang.reflect.Proxy;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.Types;
import java.text.Normalizer;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class NStringContractDemo {
    private static PreparedStatement prepared(Map<Integer, String> saved) {
        Map<Integer, String> parameters = new HashMap<>();
        return (PreparedStatement) Proxy.newProxyInstance(
                NStringContractDemo.class.getClassLoader(),
                new Class<?>[] {PreparedStatement.class},
                (proxy, method, arguments) -> switch (method.getName()) {
                    case "setNString" -> {
                        parameters.put((int) arguments[0], (String) arguments[1]);
                        yield null;
                    }
                    case "setNull" -> {
                        if ((int) arguments[1] != Types.NVARCHAR)
                            throw new SQLException("Expected NVARCHAR");
                        parameters.put((int) arguments[0], null);
                        yield null;
                    }
                    case "executeUpdate" -> {
                        saved.putAll(parameters);
                        yield 1;
                    }
                    case "close" -> null;
                    default -> throw new SQLFeatureNotSupportedException(
                            "Fake does not implement " + method.getName());
                });
    }

    private static ResultSet result(Map<Integer, String> saved) {
        AtomicBoolean advanced = new AtomicBoolean();
        AtomicBoolean lastWasNull = new AtomicBoolean();
        return (ResultSet) Proxy.newProxyInstance(
                NStringContractDemo.class.getClassLoader(),
                new Class<?>[] {ResultSet.class},
                (proxy, method, arguments) -> switch (method.getName()) {
                    case "next" -> !advanced.getAndSet(true);
                    case "getNString" -> {
                        Object key = arguments[0];
                        int index = key instanceof Integer
                                ? (Integer) key
                                : switch ((String) key) {
                                    case "body" -> 1;
                                    case "optional" -> 2;
                                    case "empty" -> 3;
                                    case "accent" -> 4;
                                    default -> throw new SQLException("Unknown column");
                                };
                        if (!saved.containsKey(index))
                            throw new SQLException("Missing column");
                        String value = saved.get(index);
                        lastWasNull.set(value == null);
                        yield value;
                    }
                    case "wasNull" -> lastWasNull.get();
                    case "close" -> null;
                    default -> throw new SQLFeatureNotSupportedException(
                            "Fake does not implement " + method.getName());
                });
    }

    public static void main(String[] args) throws SQLException {
        String input = "Tiếng Việt \uD83D\uDE00";
        String decomposed = "e\u0301";
        Map<Integer, String> saved = new HashMap<>();

        try (PreparedStatement ps = prepared(saved)) {
            ps.setNString(1, input);
            ps.setNull(2, Types.NVARCHAR);
            ps.setNString(3, "");
            ps.setNString(4, decomposed);
            System.out.println("affected rows: " + ps.executeUpdate());
        }

        try (ResultSet rs = result(saved)) {
            if (!rs.next()) throw new SQLException("No row");
            String value = rs.getNString("body");
            System.out.println("body exact: " + input.equals(value));
            System.out.println("contains supplementary: "
                    + value.codePoints().anyMatch(cp -> cp > 0xFFFF));
            System.out.println("UTF-16 units: " + value.length());
            System.out.println("code points: "
                    + value.codePointCount(0, value.length()));

            String optional = rs.getNString(2);
            System.out.println("optional SQL NULL: "
                    + (optional == null && rs.wasNull()));

            String empty = rs.getNString("empty");
            System.out.println("empty is not NULL: "
                    + (empty != null && empty.isEmpty() && !rs.wasNull()));

            String accent = rs.getNString("accent");
            System.out.println("decomposed preserved: "
                    + decomposed.equals(accent));
            System.out.println("NFC equivalent: "
                    + Normalizer.normalize(accent, Normalizer.Form.NFC)
                            .equals("\u00E9"));
        }
    }
}
~~~

Compile and run with JDK 17+ from the directory containing the file:

~~~bash
javac --release 17 NStringContractDemo.java
java NStringContractDemo
~~~

**Exact stdout**, run on OpenJDK **24.0.2** with `--release 17`:

~~~text
affected rows: 1
body exact: true
contains supplementary: true
UTF-16 units: 13
code points: 12
optional SQL NULL: true
empty is not NULL: true
decomposed preserved: true
NFC equivalent: true
~~~

### Meaning of the checks

1. `setNString(1, input)` and `getNString("body")` return the exact string **in the simulated layer**, so `body exact: true`.
2. The string `"Tiếng Việt 😀"` has **13 UTF-16 code units** but **12 Unicode code points**, because the emoji U+1F600 occupies **two** UTF-16 units. `String.length()` is not the code point count.
3. `setNull(2, Types.NVARCHAR)` makes the `optional` column SQL NULL in the simulation: `getNString(2) == null` and `wasNull()` is true.
4. `setNString(3, "")` is an empty string, not null. On some DBMSs, empty string storage semantics differ; a simulated test does not replace real integration.
5. `"e\u0301"` is **e + COMBINING ACUTE ACCENT**; it is preserved intact in the fake, proving the code does not automatically call Normalizer before storing in the map. `Normalizer.normalize(..., NFC)` yields `é`, meaning **canonically equivalent** while the raw Strings differ.
6. `executeUpdate() == 1` in the simulation is an intentional value illustrating statement execution; it does not prove a database actually modified a row.
7. The proxy only implements the methods needed for testing and throws `SQLFeatureNotSupportedException` elsewhere. **Do not put this fake into production**, and do not use it to test SQL syntax, networking, charsets, or database collation.

### Why should you still test with a real DB?

In the fake, there is no **wire encoding**, no database column length, no vendor JDBC driver, and no SQL server. Consequently, all assertions can pass even if a production driver later corrupts emoji or a DB schema truncates strings.

Unit tests verify **application code flow**; integration tests confirm the **end-to-end contract**.

## 7. CRUD example using a real database: maintaining data source boundaries

On **Microsoft SQL Server** (vendor-specific example), an illustrative schema:

~~~sql
CREATE TABLE dbo.note_text (
    id BIGINT NOT NULL PRIMARY KEY,
    body NVARCHAR(200) NOT NULL,
    optional_text NVARCHAR(200) NULL
);
~~~

This is **illustrative DDL for SQL Server**, not portable syntax for all DBMSs. The ability to store characters outside the BMP such as emoji depends on SQL Server version/collation; use a collation supporting supplementary characters per system policy. In SQL Server, the parameter `n` in `NVARCHAR(n)` is measured in **byte-pairs/storage units**, and cannot automatically be treated as "n Unicode code points" or "n graphemes". In particular, a supplementary character needs a surrogate pair, which can take **two** byte-pairs.

A method using an **injected `DataSource`** can illustrate both write and read paths:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

public final class NoteWriter {
    private final DataSource source;

    public NoteWriter(DataSource source) {
        this.source = source;
    }

    public boolean insertAndCheck(long id, String input) throws SQLException {
        try (Connection connection = source.getConnection()) {
            String insert = "INSERT INTO dbo.note_text "
                    + "(id, body, optional_text) VALUES (?, ?, ?)";
            try (PreparedStatement ps = connection.prepareStatement(insert)) {
                ps.setLong(1, id);
                ps.setNString(2, input);
                ps.setNull(3, Types.NVARCHAR);
                ps.executeUpdate();
            }

            String select = "SELECT body, optional_text "
                    + "FROM dbo.note_text WHERE id = ?";
            try (PreparedStatement ps = connection.prepareStatement(select)) {
                ps.setLong(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException("Inserted row not found");
                    }
                    String actual = rs.getNString("body");
                    String optional = rs.getNString("optional_text");
                    return input.equals(actual) && optional == null;
                }
            }
        }
    }
}
~~~

This is a **class that compiles with Java 17**, but requires a **real SQL Server JDBC driver, DataSource, credentials, schema, and DB permissions** to run successfully. There is no `main` and no fixed output. The method only illustrates a round-trip; a real test must also set up/clean up rows and not use a production database.

**Note:** production applications have a transaction manager, retry policy, and connection limits; this snippet does not replace those responsibilities. `input` must be non-null because the method calls `input.equals(actual)`. If the column has a normalization/collation policy or the DB/driver performs conversion, equality may be false—that is a sign to investigate rather than normalizing automatically and hiding bugs.

### SQL literal `N'...'` differs from JDBC binding

In SQL Server, Unicode literals typically use the syntax:

~~~sql
SELECT N'Tiếng Việt';
~~~

However, **do not assemble that literal using user input**:

~~~java
// Do not do this with untrusted data:
String unsafe = "SELECT N'" + userText + "'";
~~~

That is an anti-pattern due to SQL injection/escaping. With `PreparedStatement`, you use `?` and `setNString` for national character columns; the JDBC driver handles the parameter type, without you needing to manually prepend `N` to the input string.

## 8. Practical differences by database/driver

There is no single "universal NString usage for every RDBMS". Consider at least:

| DBMS | Unicode data types to consider | Implications for `setNString/getNString` |
| --- | --- | --- |
| **SQL Server** | `NCHAR`/`NVARCHAR`, or `VARCHAR` with UTF-8 collation in supported versions | Microsoft JDBC Driver supports national-character APIs; configure column type/collation, test supplementary characters |
| **Oracle Database** | `NCHAR`, `NVARCHAR2`, `NCLOB`, and other character types per DB character set | National character types have specific semantics; choose JDBC mapping per Oracle driver/version |
| **PostgreSQL** | `VARCHAR`/`TEXT` in UTF8 database encoding | Full Unicode usually uses `setString/getString`; do not assume the driver maps `NString` like SQL Server |
| **MySQL/MariaDB** | `VARCHAR`/`TEXT` with `utf8mb4` and suitable collation | `setString/getString` can store even emoji when the charset is truly `utf8mb4`; check specific driver for national API support |

### SQL Server: national types and supplementary characters

Microsoft SQL Server has `NVARCHAR`/`NCHAR`, and the Microsoft JDBC Driver documents support for `setNString`/`getNString`. However, to properly store emoji **outside the BMP**, you must also consider **supplementary-character-aware collations** and the SQL Server version. In modern SQL Server, `VARCHAR` with a UTF-8-enabled collation is also an option for storing full Unicode. Therefore:

- Do not say `NVARCHAR` is the only way to have Unicode on SQL Server.
- Do not say having `NVARCHAR` means every collation/version handles supplementary characters equivalently.
- Do not treat `NVARCHAR(10)` as holding exactly 10 grapheme clusters or 10 Unicode code points. Check byte-pair/storage semantics.
- Do not assume `getNString` fixes an already truncated string, or issues caused by an unsuitable DB collation.
- When using a SQL Server national parameter, `setNString` can help the driver pass the value with the appropriate national type identifier instead of relying on implicit `VARCHAR` conversion.

### PostgreSQL and MySQL: Unicode does not require the SQL NVARCHAR name

A PostgreSQL database with UTF8 encoding allows storing Unicode in regular `VARCHAR`/`TEXT` columns, and Java `String` can be read/written via `setString`/`getString` on the PostgreSQL JDBC driver. MySQL requires selecting true `utf8mb4` (not a 3-byte character set that cannot represent emoji outside the BMP). This is a matter of **schema/connection character set**, not a requirement that every piece of code with Vietnamese/emoji must call `setNString`.

Check the current driver: some drivers throw `SQLFeatureNotSupportedException` for national-character methods or have dedicated mappings. When the DB uses `VARCHAR/TEXT` columns storing full UTF-8, using `setString/getString` matching the driver/schema can be the **modern and accurate solution**.

### NCHAR may have padding

An `NCHAR(n)` column may be **space-padded** by the DBMS to a fixed length. Reading it back with `getNString` and comparing to the original string may reveal trailing spaces or different semantics depending on the driver. Do not blindly use `trim()`/`strip()` on all data: trailing spaces may be significant. If variable text is needed, `NVARCHAR`/`VARCHAR` is usually a clearer choice.

## 9. Unicode is more than Vietnamese diacritics

### UTF-16 code units, code points, and grapheme clusters

Consider:

~~~java
String s = "Tiếng Việt \uD83D\uDE00";
System.out.println(s.length());                           // 13 UTF-16 units
System.out.println(s.codePointCount(0, s.length()));       // 12 code points
~~~

This is an in-method snippet with fixed output for **Java String**, independent of any database. A code point outside the Basic Multilingual Plane like U+1F600 uses **two UTF-16 code units**. An emoji sequence with a zero-width joiner or a character with combining marks can consist of **multiple code points while rendering as a single grapheme cluster**.

Consequences:

- `String.length()` is not synonymous with the number of "visible characters" on screen.
- A DBMS's `NVARCHAR(n)` is not necessarily measured in code points or grapheme clusters.
- Before validating length, you must state whether you are limiting **storage bytes, code units, code points, or grapheme clusters**.
- Do not truncate a Java string with `substring(0, max)` at a code-unit boundary if there is a risk of splitting a surrogate pair.
- Unicode data may contain combining marks, variation selectors, right-to-left marks, and emoji sequences; test these scenarios as well.

### NFC/NFD and data fidelity

The following two Strings may look identical yet have **different UTF-16 sequences**:

~~~java
String composed = "\u00E9";  // é (one code point).
String decomposed = "e\u0301"; // e + acute accent (two code points).

System.out.println(composed.equals(decomposed)); // false
System.out.println(
        Normalizer.normalize(composed, Normalizer.Form.NFC)
                .equals(Normalizer.normalize(
                        decomposed, Normalizer.Form.NFC))); // true
~~~

This is an in-method snippet requiring `import java.text.Normalizer`. `setNString/getNString` has no contract to automatically run Unicode Normalization. Database collation may treat both forms as equivalent in **SQL comparisons**, but that does not prove the bytes/Java String after a round-trip must be identical.

**Do not silently normalize in the persistence layer** if data must remain verbatim, such as digital signatures, audits, identifiers, or scholarly documents. If business logic requires canonical matching, define a clear policy: store the original, create a normalized match key, and apply it consistently on input/query.

### The replacement character `` is not enough for diagnosis

The appearance of U+FFFD REPLACEMENT CHARACTER may indicate a decoding error at some stage, or it may be an **actual character entered by the user**. When investigating, inspect the input source, HTTP encoding, driver, DB schema, connection charset, and raw data at every boundary; do not just look for `?` or `` in screenshots.

## 10. Large data: `setNCharacterStream`, `getNCharacterStream`, and `NClob`

For large national character text, instead of materializing the whole value in RAM and calling `setNString`, JDBC provides:

~~~java
void setNCharacterStream(int parameterIndex, Reader reader, long length)
        throws SQLException;
void setNCharacterStream(int parameterIndex, Reader reader)
        throws SQLException;
~~~

These are **API signature illustrations**. Javadoc states `length` is the **number of characters** in the stream, **not the number of UTF-8 bytes**; `java.io.Reader` reads Java `char`/UTF-16 code units. With supplementary characters, count accurately according to the Reader/driver contract rather than mechanically substituting `codePointCount` for `String.length()`.

Example:

~~~java
String text = "Bản dài có Unicode 😀";
try (StringReader reader = new StringReader(text);
     PreparedStatement ps = connection.prepareStatement(
             "INSERT INTO note_text (body) VALUES (?)")) {
    ps.setNCharacterStream(1, reader, text.length());
    ps.executeUpdate();
}
~~~

This is an illustrative snippet inside a method: it requires `java.io.StringReader`, `PreparedStatement`, `connection`, and a suitable schema; this snippet is not a standalone runnable file. `StringReader` only illustrates the stream interface and **does not save memory** since `text` is already a String in RAM. For genuinely large data, use a reader backed by an appropriate source. Keep `Reader` open until the statement finishes executing, because the driver may **read lazily** during `executeUpdate`.

Reading a stream:

~~~java
try (Reader reader = rows.getNCharacterStream("body")) {
    if (reader == null) {
        // SQL NULL; handle before reading.
    } else {
        char[] buffer = new char[4096];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            // Process chars with logic capable of crossing buffer boundaries.
        }
    }
}
~~~

This is an illustrative snippet inside a method, requiring `Reader` and `IOException`/`SQLException` handling per environment. **Do not** assume a single `Reader.read` returns a complete grapheme or code point: surrogate pairs can be split across buffer boundaries. Additionally, with many drivers, calling another getter on the same ResultSet can close an open stream; read and close the stream before requesting the next column.

For `NCLOB`, JDBC has `NClob`, `setNClob`, and `getNClob`. Choose based on **actual column type and size**, not simply because a `String` contains Unicode. Data of a few KB does not necessarily require NCLOB.

## 11. Unicode correctness must be proven by integration tests

A unit test using a fake `PreparedStatement` like in section 6 only proves the code calls the API properly. An integration test requires the **official driver, a real database, and production-like schema and connection config**.

### Input data matrix

| Test group | Example input | What to detect |
| --- | --- | --- |
| ASCII | `"Hello"` | Baseline case |
| NFC Vietnamese | `"Tiếng Việt có dấu"` | Lost diacritics or wrong encoding |
| Decomposed form | `"e\u0301"` | Unwanted normalization |
| CJK | `"東京 中文 한국어"` | Character set/collation limits |
| Emoji outside BMP | `"😀"` | Surrogate pair and supplementary support |
| Emoji sequence | `"👩‍💻"` | ZWJ and multiple code points |
| RTL characters | An Arabic/Hebrew string | Text preservation, not confusing RTL UI with storage |
| Empty string | `""` | Distinction from SQL NULL per DBMS |
| SQL NULL | `setNull(i, Types.NVARCHAR)` | `getNString(...) == null` and `wasNull()` |
| Whitespace | `"  "`, tab/newline | No automatic trimming, proper column semantics |
| Multi-byte data | Long text with emoji/Vietnamese | Length, truncation, and resource behavior |
| Column boundary | Near and exceeding NVARCHAR limit | Driver/server errors instead of silent truncation |
| SQL special characters | `"O'Reilly 😀"` | Safe PreparedStatement binding |

### Real round-trip verification

1. Use an appropriate schema and a **dedicated test database**, not production.
2. Read `DatabaseMetaData.getColumns(...)` or schema metadata to see which SQL type the column uses; you can compare `DATA_TYPE` with `Types.NVARCHAR` and `TYPE_NAME` per vendor. **Do not** rely 100% on a single portable type-name mapping because drivers may present them differently.
3. Insert input using `setNString` if the national-character type and driver support it.
4. Read using `getNString`, compare `input.equals(output)` and inspect `codePoints()`, especially emoji/combining sequences.
5. Check null/empty and presence/absence of padding in fixed-length types.
6. Run against the exact DBMS version, collation, connection encoding, and JDBC driver version that production will use.
7. Test JDBC driver upgrades and DB migrations to catch conversion/collation changes.
8. Ensure tests clean up rows and close `ResultSet`, `Statement`, and `Connection` via try-with-resources.

**Do not verify round-trips merely by printing to stdout**: terminals or fonts can display glyphs incorrectly even when the text is valid. Use assertions on Java Strings/code points; for byte-perfect requirements, add format/encoding checks at the storage layer appropriate to the DBMS.

### If `SQLFeatureNotSupportedException` occurs

Do not catch it and **silently switch `setNString` to `setString`** in every case. Determine beforehand:

- Does the database actually have a national-character type?
- Does the driver support `setNString/getNString` for the version in use?
- Was the column designed as Unicode `VARCHAR/TEXT` per database encoding instead of `NVARCHAR`?
- If falling back to `setString/getString`, **does an integration test verify the Unicode round-trip?**

**Fallback is only safe when proven against a specific schema/driver**; it is not a universal JDBC rule.

## 12. Performance, batching, indexing, and collation

### Parameter type can affect execution plans

On some databases, comparing a parameter bound as `NVARCHAR` against a `VARCHAR` column can trigger **implicit conversion**. Depending on conversion direction, collation, and optimizer, this can affect index usage or the execution plan.

For example, if the schema uses `VARCHAR` with a UTF-8 collation and the driver already handles Unicode properly via `setString`, forcing `setNString` on every parameter does not necessarily improve correctness or performance. Conversely, if the column is actually `NVARCHAR` on SQL Server, national binding may provide a better type match.

**Choose methods based on the schema and measure with the real driver/DBMS**, rather than choosing a method because its name looks "newer".

### Multi-row batching

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO note_text (id, body) VALUES (?, ?)")) {
    for (int i = 0; i < texts.size(); i++) {
        ps.setLong(1, firstId + i);
        ps.setNString(2, texts.get(i));
        ps.addBatch();
    }
    ps.executeBatch();
}
~~~

This is **illustrative code inside a method** with valid `connection`, `texts`, and `firstId`; the schema and driver must support it. Batching does not eliminate the need to control transactions, rollbacks, batch size, parameter count, and failure semantics. For very large text, limit batch size to avoid memory pressure.

### Collation affects comparison, not `getNString` "translating" text

A collation may be case-insensitive or accent-insensitive, so SQL `WHERE name = ?` may treat two different strings as the same key. That **does not mean** `getNString` returns a lowercased, unaccented, or NFC-normalized string. Keep separate:

- **Storage / Unicode encoding:** what data is preserved verbatim.
- **Comparison/sort:** database collation defines equality/ordering.
- **Application normalization:** dedicated policy if normalization is desired for search, uniqueness, or authentication.

Especially when storing user identifiers, do not alter normalization/collation without analyzing collisions (e.g., previously distinct names becoming equal), index/unique constraints, and migration impact.

## 13. Common mistakes

| Wrong claim or code | Why it is wrong | Correct approach |
| --- | --- | --- |
| "Vietnamese requires `setNString`." | PostgreSQL UTF8 / MySQL utf8mb4 can store Unicode via `VARCHAR/TEXT` and `setString` | Choose based on schema and driver |
| "`setString` only supports ASCII." | Java String and drivers can transmit full Unicode | Test DB encoding and real mapping |
| "`setNString` guarantees emoji are never lost." | DB collation/charset/length may not support them | Test supplementary character round-trips |
| "JDBC NString = UTF-8." | Java String is UTF-16; N refers to SQL national character types | Distinguish Java/driver/database |
| "`getNString` returns a byte array." | Returns a Java `String` or null | Use `String` and code points |
| "Parameters start at 0." | JDBC parameter indices start at 1 | `setNString(1, value)` |
| "SELECT column indices start at 0." | JDBC column indices start at 1 | `getNString(1)` |
| "`getNString` null = empty." | SQL NULL returns null; empty string is distinct | `setNull` and check `wasNull` |
| "`wasNull()` after another getter still refers to the old column." | It reflects the most recent getter | Call immediately after the getter to inspect |
| "`setNString` executes the INSERT automatically." | It only binds the parameter | Call `executeUpdate` |
| "Accented input must call `getBytes("UTF-8")` before binding." | Prone to double-encoding / wrong type | Pass Java `String` directly |
| "Use `String.length()` to limit code points." | `length()` counts UTF-16 code units | Pick the measurement matching the schema |
| "`NVARCHAR(10)` holds 10 emoji on every DBMS." | Length units and supplementary handling vary by product | Check vendor semantics |
| "NString automatically NFC-normalizes." | No normalization contract exists | Implement dedicated normalization policy |
| "Every driver supports national character APIs." | May throw `SQLFeatureNotSupportedException` | Check driver version and integration |
| "Using `setNString` prevents SQL injection, `setString` does not." | Both bind values via PreparedStatement | Never concatenate input into SQL |
| "If proxy tests pass, production DB definitely works." | Proxy performs no transcoding/storage | Test on a real DB |
| "Switch to `setUnicodeStream` because it is a Unicode API." | That API is deprecated and no longer modern | `setNString`/`setNCharacterStream` per schema |
| "`NCHAR` never adds spaces." | Fixed-length types may pad | Use an appropriate type, test exactness |
| "A SQL comparison match proves the database altered the text." | Collation equality differs from raw String equality | Inspect output and code points |

## 14. Implementation checklist

1. **Design schema:** know whether the database uses `NCHAR/NVARCHAR` or `VARCHAR/TEXT` with a Unicode character set, plus length semantics.
2. **Choose API:** national character SQL types → consider `setNString/getNString`; non-national Unicode columns → `setString/getString` may be appropriate.
3. **Check driver:** verify the JDBC driver version supports the specific method and type, rather than relying on generic method names.
4. **Protect input:** use parameterized `PreparedStatement`, validate length before/inside the DB, do not encode/escape manually.
5. **Test emoji/CJK/Vietnamese:** compare input against output with `equals`/code points; verify surrogate pairs and grapheme sequences.
6. **Handle SQL NULL:** `setNull(i, Types.NVARCHAR)` and `getNString(...) == null` where appropriate; distinguish empty strings per DBMS.
7. **Check normalization:** determine whether the original NFC/NFD must be kept or a separate match key created; do not blindly NFKC all text.
8. **Check collation:** case/accent sensitivity, duplicate keys, and index behavior.
9. **Check performance:** implicit conversions, batch size, connection usage, and streaming large text.
10. **Error handling:** handle `SQLException`/`SQLFeatureNotSupportedException`, do not silently fall back in ways that could lose data.
11. **Resource management:** `Connection`, `PreparedStatement`, `ResultSet`, `Reader`/`NClob` all need proper lifecycles.
12. **Regression:** run with the same driver/DBMS/charset/collation as production when upgrading versions.

## 15. Self-check questions

1. **Does `setNString` accept Java bytes or a String?** It accepts a `String`; the JDBC driver performs conversion to the national character SQL type.
2. **What Java type does `getNString` return?** `String`, or null for SQL NULL.
3. **Which SQL types do the two NString methods target?** `NCHAR`, `NVARCHAR`, `LONGNVARCHAR` per the JDBC contract.
4. **Is `setNString(0, text)` valid?** No, parameter indices start at 1.
5. **Should `setNString` be used for every UTF8 `VARCHAR` column?** Not by default; it depends on the database schema and driver.
6. **How does SQL NULL differ from `""`?** SQL NULL indicates missing/absent value, whereas empty is a String of length 0 (DBMS semantics may vary).
7. **When is `wasNull()` needed?** When you need to know whether the most recent getter read SQL NULL; call it immediately after the getter.
8. **How many `char` values does the emoji U+1F600 occupy in Java?** Two UTF-16 code units, one code point.
9. **Does `setNString` automatically normalize to NFC?** No; normalization is a separate policy.
10. **What does `SQLFeatureNotSupportedException` indicate?** The driver does not support the method/feature being used; review the driver and schema rather than falling back blindly.
11. **Why aren't proxy unit tests sufficient?** There is no real transcoding, DB column, collation, or socket.
12. **Does using `getString` lose Unicode on PostgreSQL UTF8?** Not by default; a proper driver/schema returns Unicode intact.
13. **Why can fixed-length NCHAR cause round-trip equality to fail?** Padding spaces or column semantics.
14. **Is `setNCharacterStream` length measured in UTF8 bytes or Reader characters?** By the number of Reader characters, not UTF8 bytes.
15. **Does `setNString` prevent SQL injection?** It binds a parameter, as does `setString`; the key is not concatenating user text into SQL.
16. **If an NVARCHAR column is long enough yet emoji still fail, what should be checked?** DBMS/version/collation supplementary support, driver, input String, and encoding pipeline.

## 16. Authoritative current references

- [Java SE 25 — PreparedStatement](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html): `setString`, `setNString`, `setNull`, `setNCharacterStream`, `setNClob`, and exceptions.
- [Java SE 25 — ResultSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/ResultSet.html): `getNString` by index/label, SQL NULL, `wasNull`, `getNCharacterStream`, `getNClob`.
- [Java SE 25 — java.sql.Types](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/Types.html): type constants `NCHAR`, `NVARCHAR`, `LONGNVARCHAR`, `NCLOB`.
- [Java SE 25 — java.sql.JDBCType](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/JDBCType.html): SQLType enum mapping for JDBC standard types.
- [Java SE 25 — java.sql.DatabaseMetaData](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/DatabaseMetaData.html): `getColumns` and metadata for actual SQL types.
- [Java SE 25 — java.lang.String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `length`, `codePoints`, `codePointCount`, and UTF-16.
- [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/): Unicode Normalization Forms; not an automatic feature of setNString.
- [Microsoft JDBC Driver for SQL Server — National character set support](https://learn.microsoft.com/en-us/sql/connect/jdbc/national-character-set-support): national character JDBC methods on the Microsoft driver.
- [Microsoft SQL Server — Collation and Unicode support](https://learn.microsoft.com/en-us/sql/relational-databases/collations/collation-and-unicode-support): supplementary characters, `NVARCHAR`, collation, and SQL Server UTF-8 options.
- [PostgreSQL — Character Types](https://www.postgresql.org/docs/current/datatype-character.html): `character varying`/`text` according to database encoding, such as UTF8.
- [MySQL — utf8mb4 Character Set](https://dev.mysql.com/doc/refman/8.4/en/charset-unicode-utf8mb4.html): Unicode data with utf8mb4, including supplementary characters.

**Summary:** `setNString` and `getNString` are JDBC APIs **meant for national character SQL types**, not a "UTF-8 switch" or "Unicode loss insurance". Unicode quality depends on **Java String → driver → schema/charset/collation → driver → String**. Choose the method matching the type, handle null/empty and supplementary characters accurately, use PreparedStatement safely, test both unit and real database scenarios, and avoid deprecated APIs.
