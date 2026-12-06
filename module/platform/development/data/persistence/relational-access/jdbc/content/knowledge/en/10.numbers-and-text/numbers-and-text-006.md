# Reading and Writing Unicode Strings and National Text Types in JDBC

Java applications frequently need to store full names with Vietnamese diacritics, multilingual content, emoji, or long documents in a relational database. When working with **JDBC**, simply passing a `String` does not automatically guarantee every character is stored and read back accurately: the SQL column type, database encoding, JDBC driver, and parameter binding/reading methods all play a role.

In the **Numbers and Text** topic, this lesson explains how to use standard JDBC APIs for Unicode, distinguish regular text from **national character types**, work with `NCHAR`, `NVARCHAR`, `LONGNVARCHAR`, and `NCLOB`, and verify data after writing. Examples combine `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and parameterized SQL for direct application in CRUD operations.

## 1. Unicode in Java and the Database Are Two Separate Layers

`String` in Java represents text as UTF-16 code units. A string can contain Latin characters, Vietnamese, Japanese, Arabic, emoji, and other scripts:

```java
String text = "Tiếng Việt: Hà Nội | 日本語 | العربية | 🌏";
```

However, from a `String` to a database row there are still conversion steps:

```text
Java String (UTF-16)
        │
        ▼
PreparedStatement.setString() / setNString()
        │
        ▼
JDBC driver and connection protocol
        │
        ▼
Column type + character set + database collation rules
        │
        ▼
ResultSet.getString() / getNString()
        │
        ▼
Java String
```

Distinguish three concepts:

- **Unicode:** character set and code points for exchanging multilingual text. UTF-8 and UTF-16 are Unicode encodings, not two different alphabets.
- **Text column type:** such as `VARCHAR`, `NVARCHAR`, or `NCLOB`. Supported types and how Unicode is stored depend on the DBMS.
- **Collation / comparison rules:** affect comparisons, sorting, accent sensitivity, or case sensitivity; not synonymous with the ability to store all Unicode characters.

Therefore, characters displayed properly in Java memory can still lose accents or turn into `?` if they pass through an incompatible column, connection, or type conversion.

## 2. Regular Text vs. National Text

JDBC distinguishes regular SQL character types from national character types through constants in `java.sql.Types` and `setN...` / `getN...` methods.

| SQL/JDBC Type Family | JDBC Constant | Common Read/Write Methods | Suitable For |
| --- | --- | --- | --- |
| `CHAR`, `VARCHAR`, `LONGVARCHAR` | `Types.CHAR`, `VARCHAR`, `LONGVARCHAR` | `setString()`, `getString()`, `setCharacterStream()`, `getCharacterStream()` | Regular character columns; **can still store Unicode** if DBMS and configuration support it. |
| `NCHAR` | `Types.NCHAR` | `setNString()`, `getNString()` | Fixed-length national characters; space padding behavior depends on DBMS. |
| `NVARCHAR` | `Types.NVARCHAR` | `setNString()`, `getNString()` | Variable-length national text. |
| `LONGNVARCHAR` | `Types.LONGNVARCHAR` | `setNCharacterStream()`, `getNCharacterStream()` | Long national text per JDBC typing; support varies by driver. |
| `NCLOB` | `Types.NCLOB` | `setNClob()`, `getNClob()` | Very large national character objects. |

The `N` prefix is typically associated with *national character*, but **you cannot conclude that only `N`-prefixed columns can store Unicode**. For example, in a DBMS configured with UTF-8 for regular text columns, `VARCHAR` or `TEXT` can also store full Vietnamese text and emoji. Conversely, some DBMSs sharply distinguish `VARCHAR` and `NVARCHAR` in encoding, parameter binding, or character set.

Examples of DBMS mappings:

| DBMS | What to Watch Out For |
| --- | --- |
| SQL Server | Has `NCHAR`, `NVARCHAR`; `NVARCHAR(MAX)` is commonly used for long text. String passing through the driver and `VARCHAR`/`NVARCHAR` conversions should be verified. |
| Oracle Database | Has `NCHAR`, `NVARCHAR2`, `NCLOB`, and a separate *national character set* concept. |
| PostgreSQL | `text`/`varchar` types use the database encoding, typically UTF-8. Do not assume the driver maps `NCLOB`/`NVARCHAR` the same way as Oracle. |
| MySQL | `utf8mb4` is the standard Unicode charset for text columns; `NATIONAL VARCHAR` and `setN...` API behavior depend on version, driver, and configuration. |

Because of differences in DDL and type mappings, **there is no single `CREATE TABLE` with all national types that runs identically on every DBMS**. Choose column types based on the deployed DBMS, then verify the JDBC APIs supporting those types.

## 3. Writing Short Unicode Strings with `setNString()`

Suppose an application has a `user_profiles` table with two columns `id` and `display_name`. On a database supporting `NVARCHAR`, an illustrative definition is:

```sql
CREATE TABLE user_profiles (
    id BIGINT PRIMARY KEY,
    display_name NVARCHAR(150) NOT NULL
);
```

> The `NVARCHAR` syntax here is illustrative. For databases using other type names, adapt the DDL to the corresponding Unicode text type and check driver support for `setNString()`.

Java example using `DataSource` to obtain a connection and `?` parameters to write the display name:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class UserProfileRepository {
    private final DataSource dataSource;

    public UserProfileRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(long id, String displayName) throws SQLException {
        String sql = "INSERT INTO user_profiles (id, display_name) VALUES (?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, id);
            statement.setNString(2, displayName);

            int affectedRows = statement.executeUpdate();
            if (affectedRows != 1) {
                throw new SQLException("Expected one inserted profile, got "
                        + affectedRows);
            }
        }
    }

    public String findDisplayName(long id) throws SQLException {
        String sql = "SELECT display_name FROM user_profiles WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, id);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return null; // No profile exists; display_name column is NOT NULL.
                }
                return result.getNString("display_name");
            }
        }
    }
}
```

Using the repository:

```java
String original = "Nguyễn Ánh 🌸 — 日本語";
repository.insert(1001L, original);

String loaded = repository.findDisplayName(1001L);
System.out.println(original.equals(loaded)); // Expect true if data is preserved.
```

API semantics:

- `setNString(parameterIndex, value)` binds a `String` value to a parameter treated as a **national character string**. Parameter indices start at `1`.
- `getNString(columnLabel)` retrieves a national string from a result column. Column index can also be used, e.g., `getNString(1)`.
- `executeUpdate()` returns **the number of affected rows**, not the stored string value; a `SELECT` is required to verify a round-trip.
- `getNString(...)` returns `null` when the SQL value is `NULL`; the example declares `NOT NULL` so `null` from `findDisplayName` signifies row not found.
- `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection`, even if an error occurs. When using a connection pool, closing a connection typically returns it to the pool.

User-provided data should always be passed via `?` placeholders and setter methods. Concatenating text directly into SQL strings can cause quoting bugs, transcoding errors, and SQL injection risks.

## 4. When to Use `setString()` Instead of `setNString()`?

The two API pairs do not equate to two different Unicode quality levels:

```java
// VARCHAR/TEXT column with configuration and driver supporting Unicode:
statement.setString(1, "Chào bạn 🌏");

// National character column with corresponding API supported by driver:
statement.setNString(1, "Chào bạn 🌏");
```

Base your choice on **the actual SQL type and driver documentation**, not on whether the string contains Vietnamese accents.

Some DBMSs store full Unicode in `VARCHAR` with UTF-8 and work normally with `setString()`/`getString()`. In DBMSs that distinguish national character types, `setNString()`/`getNString()` expresses intent more accurately when the column is `NCHAR`/`NVARCHAR`. However, a driver may convert types implicitly or lack support for a `setN...` method; do not blindly replace every `setString()` with `setNString()` in an existing codebase.

To make the decision:

1. Confirm the column type, database encoding, and collation rules in use.
2. Check JDBC driver and deployed version documentation for `setN...`/`getN...` APIs.
3. Write and read back a test dataset containing accented Vietnamese, non-BMP characters (such as emoji), and other scripts.
4. Test comparisons, searching, sorting, and length constraints directly on the target database.

## 5. Very Long Text: `NCLOB` and Streams

For short descriptions, a `String` and `setNString()` are usually convenient enough. When storing large documents, JDBC can work with `NCLOB` via dedicated APIs:

- `PreparedStatement.setNClob(index, Reader)` or `setNClob(index, Reader, length)` to supply character content from a `Reader`.
- `ResultSet.getNClob(column)` to obtain a `java.sql.NClob` object.
- `NClob.getCharacterStream()` to read content incrementally using a `Reader`.
- `NClob.free()` to release resources of the LOB object after use.

On a DBMS with an `NCLOB` column, an illustrative write operation looks like this. The `Reader` parameter lets the caller stream data rather than forcing the DAO to take the entire text as a `String`:

```java
import javax.sql.DataSource;
import java.io.Reader;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public void insertDocument(DataSource dataSource,
                           long id,
                           Reader contentReader) throws SQLException {
    String sql = "INSERT INTO documents (id, content) VALUES (?, ?)";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setLong(1, id);
        statement.setNClob(2, contentReader);

        if (statement.executeUpdate() != 1) {
            throw new SQLException("Cannot insert Unicode document");
        }
    }
}
```

Assume the `documents` table has a key `id` and a `content` column of an `NCLOB` type actually supported by the driver. The caller is responsible for opening/closing `contentReader` and keeping the stream open until `executeUpdate()` completes. Example reading a Unicode file with an explicitly specified encoding:

```java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

try (Reader reader = Files.newBufferedReader(
        Path.of("document.txt"), StandardCharsets.UTF_8)) {
    insertDocument(dataSource, 5001L, reader);
}
```

On the read side, retrieve `NClob`, open a `Reader`, and release the LOB object after processing:

```java
import javax.sql.DataSource;
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.sql.Connection;
import java.sql.NClob;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public void copyDocument(DataSource dataSource, long id, Writer output)
        throws SQLException, IOException {

    String sql = "SELECT content FROM documents WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setLong(1, id);
        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return;
            }

            NClob content = result.getNClob("content");
            if (content == null) {
                return; // SQL NULL value.
            }

            try {
                try (Reader reader = content.getCharacterStream()) {
                    char[] buffer = new char[4096];
                    int count;
                    while ((count = reader.read(buffer)) != -1) {
                        output.write(buffer, 0, count);
                    }
                }
            } finally {
                content.free();
            }
        }
    }
}
```

In the example, the caller manages the lifecycle of `output` and should call `flush()` when appropriate; a `Writer` writing a UTF-8 file or a response stream can be passed. Writing character chunks into the same `Writer` also avoids splitting multi-unit UTF-16 characters into separate strings across buffer boundaries. When handling large documents, write incrementally rather than accumulating the entire text into one `String`.

`NCLOB` is not mandatory for every long text scenario. Some DBMSs use `TEXT`, `CLOB`, or `NVARCHAR(MAX)` and their corresponding drivers provide other APIs. `setNClob()` can also throw `SQLFeatureNotSupportedException` when the driver does not support it. Choose the appropriate SQL type/API pair rather than assuming `NCLOB` exists on every database.

### Using `setNCharacterStream()` and `getNCharacterStream()`

JDBC also supports passing and receiving national text as character streams via `setNCharacterStream()` and `getNCharacterStream()`, typically associated with `NCHAR`, `NVARCHAR`, and `LONGNVARCHAR` depending on driver capabilities:

```java
// Write national text from an open Reader:
statement.setNCharacterStream(1, reader);

// After executeQuery() and result.next() succeed:
try (Reader text = result.getNCharacterStream(1)) {
    if (text != null) {
        char[] chunk = new char[2048];
        int count;
        while ((count = text.read(chunk)) != -1) {
            output.write(chunk, 0, count); // output is a Writer managed by the caller.
        }
    }
}
```

In production code, always keep the return value from `read(chunk)` to know **how many valid characters** are in the buffer on each iteration, rather than processing the entire buffer. Streams from `ResultSet` typically depend on the lifecycle of the result set and connection; consume the stream before closing them. Overloads with a `length` parameter require supplying content length per the API and driver contract; do not use the byte size of a UTF-8 file as the character count.

## 6. Frequently Overlooked Unicode Issues

### 6.1. `String.length()` Is Not the Visible Character Count

Java uses UTF-16 code units. For characters outside the *Basic Multilingual Plane*, such as many emoji, a single Unicode character can occupy two UTF-16 units:

```java
String value = "A🌏";

System.out.println(value.length());              // 3 UTF-16 units
System.out.println(value.codePointCount(
        0, value.length()));                     // 2 Unicode code points
```

Combining marks also cause the number of code points to differ from the number of characters perceived by users. An `NVARCHAR(100)` limit does not mean the same thing in bytes, Unicode characters, UTF-16 units, or graphemes across all DBMSs. Therefore, check how your DBMS counts column length and test multi-code-unit characters.

### 6.2. Strings That Look Alike Are Not Necessarily Equal

An accented letter can be represented by a precomposed character or a base character followed by a combining mark:

```java
import java.text.Normalizer;

String composed = "é";
String decomposed = "e\u0301";

System.out.println(composed.equals(decomposed)); // false

String normalized = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC);
System.out.println(composed.equals(normalized)); // true
```

Unicode normalization (`NFC`, `NFD`, etc.) is a **business decision**. Consistent normalization may be needed for search, identifiers, or testing, but you should not silently alter data if user input must be preserved verbatim. Results of `=` and `ORDER BY` in SQL are also influenced by collation.

### 6.3. `?`, `�`, and Garbled Characters After Reading Back

If data loses characters before reaching JDBC, `setNString()` cannot restore what was lost. If characters are replaced during type conversion or storage, `getNString()` cannot restore them either. When seeing corrupted data, trace in order: input source → Java `String` → JDBC parameter → SQL column/encoding → `ResultSet` → display device. Use direct comparison between the original string and the read-back string to isolate the fault, and verify whether the console/logs support Unicode.

### 6.4. Null, Empty Strings, and Length Limits

`setNString(index, null)` may be accepted by the driver per the JDBC contract, though when you want to state the SQL type explicitly you can use:

```java
statement.setNull(2, java.sql.Types.NVARCHAR);
```

`NULL` differs from an empty string `""` in SQL generally, though some DBMSs have specific rules for empty strings. Oversized strings can cause errors, truncation, or mode- and DBMS-dependent behavior. Validate limits in the application **and** keep column constraints in the database.

## 7. Driver Support and Error Handling

`setNString()`, `getNString()`, `setNClob()`, `getNClob()`, and the `NCharacterStream` family exist in modern JDBC versions, but drivers are not required to support every national data type of every DBMS. You may encounter `SQLFeatureNotSupportedException`, a `SQLException` during type conversion, or data converted to another type per driver rules.

| Symptom | Causes to Investigate | How to Check/Fix |
| --- | --- | --- |
| `setNString()` reports unsupported | Driver or column type does not support national character transport | Check driver docs; if regular Unicode columns are supported, test `setString()` and round-trip behavior. |
| `?` appears after saving | Data loss at encoding/conversion step | Check source encoding, SQL column, implicit casts, and connection configuration. |
| Vietnamese works but emoji fail | Transport/column does not fully support supplementary characters or mishandles surrogate pairs | Check full UTF-8 (e.g., `utf8mb4` if applicable), driver, and column type limits. |
| `getNString()` cannot read column | SQL type/driver incompatible with API | Identify actual column type; use `getString()` if valid for the DBMS Unicode setup. |
| Writing or reading `NCLOB` fails | DBMS lacks `NCLOB` type, or driver does not yet support national LOB APIs | Use a supported alternative text/LOB type and corresponding JDBC methods. |
| Comparison/sorting differs from expectations | Collation, normalization, or accent/case sensitivity rules | Check collation, normalize per business rules, and test with real data. |

When handling `SQLException`, inspect `getSQLState()`, `getErrorCode()`, and the driver's error message; do not rely solely on message text to classify errors. Do not use `catch (SQLException ignored)` to hide Unicode failures. If building a fallback to `setString()`/`getString()`, prove that the column type and driver actually store Unicode properly; silent fallback can lose data while the application still reports success.

## 8. Unicode in CRUD, Batching, and Transactions

`UPDATE` operations use `setNString()` just like `INSERT`:

```java
String sql = "UPDATE user_profiles SET display_name = ? WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setNString(1, "Trần Minh 🌟");
    statement.setLong(2, 1001L);
    int updated = statement.executeUpdate();
    // updated == 0: no matching profile; > 0: rows affected.
}
```

For multiple records, `addBatch()`/`executeBatch()` can reduce database round-trips. Unicode values are still bound using parameter setters on each batch entry; support for `setN...` APIs and per-element error handling still depend on the driver. If a business operation updates multiple tables and requires atomicity, use **the same `Connection`**, `setAutoCommit(false)`, and then `commit()` or `rollback()` as appropriate. Reading back a string correctly before committing does not prove the transaction has committed successfully.

Specifically for LOBs/streams, stream lifecycles, reusability after statement execution, and batch compatibility must be tested on the specific driver. Do not reuse a `Reader` that has already been consumed without resetting its position or opening a new stream.

## 9. Hands-On Exercise: Verifying Unicode Round-Trip

1. Create a table with a primary key and a Unicode column on the database you are studying. Note the **column type name** and **driver** chosen.
2. Write an `insert` method using `PreparedStatement`; for supported national columns, use `setNString()`. Write a `SELECT` method using `getNString()` and close resources with `try-with-resources`.
3. Write and read back the strings `"Đặng Thị Hồng"`, `"東京"`, `"العربية"`, `"🌏"`, and `"e\u0301"`. Compare with `String.equals()` against the original values and record any differences.
4. Test `NULL`, empty strings, and strings near and exceeding the column limit. If storing long text, try `setNClob()`/`getNClob()` on a supported DBMS or an equivalent LOB type.
5. Run the same exercise using `setString()`/`getString()` if the column type and driver allow it; compare results rather than assuming one API pair is always better.

**Remember:** JDBC provides `setNString()`, `getNString()`, `setNClob()`, `getNClob()`, and national character streams to work with the corresponding SQL types. Storing Unicode accurately requires choosing an appropriate column type, configuring the driver properly, passing SQL via parameters, and testing data in both directions. Do not equate the `N` prefix with Unicode capability: verify on the DBMS you are using.
