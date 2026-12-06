# Distinguishing Character Length from Column Byte Size

## 1. Why Can a Short String Still Exceed a Column Limit?

When using **JDBC** to write text from Java to a relational database, a string can be valid under a **character count** limit yet still exceed a **byte count** limit; conversely, some database management systems interpret declared column lengths in bytes from the start.

For example, both strings below contain four Unicode characters, yet occupy different numbers of bytes when UTF-8 encoded:

| Value | Unicode Characters | UTF-8 Bytes |
| --- | ---: | ---: |
| `"ABCD"` | 4 | 4 |
| `"😀😀😀😀"` | 4 | 16 |

If an application only checks `text.length() <= 4`, the conclusion can be even further off: in Java, an emoji like `😀` typically occupies **two UTF-16 code units**, even though it is only **one Unicode code point** and takes **four UTF-8 bytes**.

To choose the right column type, validate data before writing, and explain errors raised through `PreparedStatement`, you need to distinguish at least three quantities:

1. **Java `String` length:** number of UTF-16 code units.
2. **Unicode character / code point count:** number of Unicode code points in the string, which differs from the number of "characters the user sees".
3. **Byte count:** number of storage units after the string is encoded with a specific character encoding, such as UTF-8.

These three numbers often match for ASCII, but must never be assumed equal in general.

## 2. Understanding Text Counting Units Properly

### 2.1. UTF-16, Code Points, and Grapheme Clusters

Java stores `String` content as UTF-16 code units. `String.length()` returns **the number of UTF-16 code units**, not necessarily the number of characters the reader sees.

For valid Unicode strings:

- ASCII letter `A`: 1 UTF-16 unit, 1 code point, 1 UTF-8 byte.
- Letter `Đ`: 1 UTF-16 unit, 1 code point, 2 UTF-8 bytes.
- Chinese character `你`: 1 UTF-16 unit, 1 code point, 3 UTF-8 bytes.
- Emoji `😀` (U+1F600): 2 UTF-16 units, 1 code point, 4 UTF-8 bytes.
- `e` + combining acute accent U+0301 (`é`): 2 UTF-16 units, **2 code points**, 3 UTF-8 bytes; users normally see **one** letter.

| String | `String.length()` | Code Points | UTF-8 Bytes | Visible Grapheme Clusters (Typical) |
| --- | ---: | ---: | ---: | ---: |
| `"A"` | 1 | 1 | 1 | 1 |
| `"Đ"` | 1 | 1 | 2 | 1 |
| `"你"` | 1 | 1 | 3 | 1 |
| `"😀"` | 2 | 1 | 4 | 1 |
| `"e\u0301"` | 2 | 2 | 3 | 1 |

A *code point* is a Unicode code value. A *grapheme cluster* is the unit a reader typically perceives as a single character; one cluster can contain multiple code points, such as emoji with joiners, skin-tone modifiers, or letters with combining marks. If a requirement states "at most 20 user-visible characters", do not substitute `String.length()` or `codePointCount()` for grapheme cluster counting. You need a Unicode-standard grapheme segmenter, such as the ICU4J library, with an appropriate Unicode version.

### 2.2. Bytes Only Have Meaning When the Encoding Is Specified

For the same string `"Đ"`, the byte count depends on the encoding. UTF-8 uses 2 bytes, and UTF-16 normally uses 2 bytes for this code point. Thus, saying "this string is 2 bytes long" must be accompanied by **which encoding** is meant.

In JDBC, `PreparedStatement.setString(...)` takes a **Java string**. The driver and DBMS may transcode characters according to the connection protocol, column charset, and database charset. You cannot deduce exact server storage size from `String.length()` alone.

Furthermore, **the byte count of an encoded value** is not the same as **the actual disk size of the entire data row**: there are also row headers, length prefixes, indexes, compression, and other storage overhead. This lesson focuses on column limits and the byte length of **text values**.

## 3. Meaning of `VARCHAR(n)` Differs Across DBMSs

Do not read `VARCHAR(20)` as "holds at most 20 Unicode characters" without knowing the DBMS and encoding.

| DBMS / Column Type | Core Meaning of Declared Length | Related Measurements |
| --- | --- | --- |
| **PostgreSQL** `VARCHAR(n)` | `n` characters per PostgreSQL character semantics; byte count depends on database encoding | `char_length(text)` / `octet_length(text)` |
| **MySQL** `VARCHAR(n)` | `n` characters; actual byte size also depends on charset such as `utf8mb4` and row limits | `CHAR_LENGTH(text)` / `LENGTH(text)` |
| **Oracle Database** `VARCHAR2(n BYTE)` | `n` bytes | `LENGTH(text)` / `LENGTHB(text)` |
| **Oracle Database** `VARCHAR2(n CHAR)` | `n` characters per Oracle character semantics; still subject to overall byte limits | `LENGTH(text)` / `LENGTHB(text)` |
| **SQL Server** `VARCHAR(n)` | `n` bytes; character representation depends on collation and encoding | `LEN(text)` / `DATALENGTH(text)` |
| **SQL Server** `NVARCHAR(n)` | `n` UTF-16 **byte-pairs** (2-byte units); supplementary characters like emoji typically take two byte-pairs | `LEN(text)` / `DATALENGTH(text)` |

Notes for interpreting the table:

- **PostgreSQL:** with UTF-8 server encoding, `VARCHAR(8)` can hold eight standalone emoji (8 code points, 32 UTF-8 bytes) if there are no additional constraints. `VARCHAR(n)` does not promise an actual storage limit of `n` bytes.
- **MySQL:** `utf8mb4` allows UTF-8 characters to use up to four bytes; row size limits and internal limits can still cause creation or writes to large `VARCHAR` columns to be rejected.
- **Oracle:** check explicitly whether `BYTE` or `CHAR` is specified on the column definition; default length semantics settings can affect definitions that omit the unit.
- **SQL Server:** `NVARCHAR(8)` **does not guarantee** storing eight emoji: each supplementary emoji usually takes two UTF-16 units, so four emoji already consume eight byte-pairs. `LEN` also has specific handling for trailing spaces and supplementary characters depending on collation; it is not a byte measurement.

Therefore, SQL examples for one DBMS cannot be applied verbatim to another DBMS while preserving the exact same length semantics.

## 4. Measuring Actual Length Directly in the Database

### 4.1. PostgreSQL Example Using UTF-8

Confirm the server encoding before drawing conclusions about bytes:

```sql
SHOW server_encoding;
-- Example output: UTF8
```

When `server_encoding` is `UTF8`:

```sql
SELECT
    char_length('ABCD')    AS ascii_characters,
    octet_length('ABCD')   AS ascii_bytes,
    char_length('😀😀😀😀') AS emoji_characters,
    octet_length('😀😀😀😀') AS emoji_bytes;

-- Output:
-- ascii_characters | ascii_bytes | emoji_characters | emoji_bytes
--                 4 |           4 |                4 |          16
```

`char_length` returns the character count; `octet_length` returns the number of **octets (bytes)** representing the value in the server's encoding. These functions measure **the value present**, unlike reading a column's configured threshold.

Suppose business rules require labels to have **at most 8 code points** and **at most 16 UTF-8 bytes**. Both conditions can be expressed in a PostgreSQL schema:

```sql
CREATE TABLE ui_labels (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    label VARCHAR(8) NOT NULL,
    CONSTRAINT ck_ui_labels_max_bytes
        CHECK (octet_length(label) <= 16)
);
```

In this example:

- `'abcdefgh'` has 8 characters, 8 bytes → **valid**.
- `'😀😀😀😀'` has 4 characters, 16 bytes → **valid**.
- `'😀😀😀😀😀'` has 5 characters, 20 bytes → **invalid** due to the byte constraint.
- `'abcdefghi'` has 9 characters, 9 bytes → **invalid** because it exceeds `VARCHAR(8)`.

The constraint above uses PostgreSQL's UTF-8 encoding to enforce the byte limit; when deploying to another DBMS or encoding, it must be rewritten with the appropriate semantics. A database may also handle trailing spaces automatically in certain cast contexts; do not rely on a column truncating or altering strings as a business validation mechanism.

To inspect **column limits from SQL metadata**, PostgreSQL exposes standard columns:

```sql
SELECT
    column_name,
    data_type,
    character_maximum_length,
    character_octet_length
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'ui_labels'
  AND column_name = 'label';
```

`character_maximum_length` and `character_octet_length` reflect **declared limits / maximum capacity**, not the length of individual records; nor do they replace the custom `CHECK` constraint shown above.

### 4.2. MySQL Example

For a text column using the `utf8mb4` charset:

```sql
SELECT
    CHAR_LENGTH('😀') AS character_count,
    LENGTH('😀') AS byte_count;
-- With utf8mb4: 1 and 4
```

In MySQL, `LENGTH()` returns **bytes**, and should not be used in place of `CHAR_LENGTH()` when product rules limit **characters**. To enforce a byte or character limit, verify the MySQL version and `CHECK` constraint enforcement behavior, and confirm the column and session connection charsets.

## 5. Measuring in Java Before Calling JDBC

Java lets you measure two quantities relevant to the rules above:

```java
import java.nio.charset.StandardCharsets;

public class TextSizes {
    public static void main(String[] args) {
        String value = "A😀e\u0301"; // A + emoji + e + combining acute accent

        int utf16Units = value.length();
        int codePoints = value.codePointCount(0, value.length());
        int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;

        System.out.println(utf16Units); // 5
        System.out.println(codePoints); // 4
        System.out.println(utf8Bytes);  // 8
    }
}
```

Breakdown of the byte calculation: `A` takes 1 byte, `😀` takes 4 bytes, `e` takes 1 byte, and the combining acute accent U+0301 takes 2 bytes, totaling **8 UTF-8 bytes**.

Points to note:

- `String.length()` is for UTF-16 length, such as working with indices in `String`; it is not equivalent to PostgreSQL's `char_length`.
- `codePointCount(0, value.length())` counts code points in a valid UTF-16 string. If the string contains invalid **unpaired surrogates**, this count may still count that unit while Java's UTF-8 encoder may substitute invalid characters. Validate well-formed Unicode if data comes from untrusted sources and byte rules require accuracy.
- `getBytes(StandardCharsets.UTF_8).length` gives the byte count in **UTF-8**. It is suitable for checking the byte condition in the PostgreSQL UTF-8 example, but may differ from the byte count of a column using another encoding or data type.
- Do not call `value.getBytes()` without a charset to check limits: the default charset can vary across environments/JDKs and produce inconsistent results across systems.

### Unicode Normalization Changes Both Character and Byte Lengths

Two strings can look identical yet be represented by different code points:

```java
import java.text.Normalizer;
import java.nio.charset.StandardCharsets;

String decomposed = "e\u0301";             // e + U+0301
String composed = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC); // é

System.out.println(decomposed.codePointCount(0, decomposed.length())); // 2
System.out.println(composed.codePointCount(0, composed.length()));     // 1
System.out.println(decomposed.getBytes(StandardCharsets.UTF_8).length); // 3
System.out.println(composed.getBytes(StandardCharsets.UTF_8).length);   // 2
```

If the product mandates NFC normalization, perform it **before** measuring and writing via JDBC, and apply it consistently across input paths. Do not automatically normalize or alter the representation of identifiers, passwords, or strings requiring exact code-point fidelity unless a business rule specifies it.

## 6. Writing and Reading via `PreparedStatement` and `ResultSet`

The following example uses the PostgreSQL `ui_labels` table created in Section 4.1. `DataSource` is preconfigured for a PostgreSQL database using UTF-8. The application checks limits before writing to provide clear error messages, while the database continues to act as the final enforcement layer.

```java
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class LabelRepository {
    private final DataSource dataSource;

    public LabelRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insertLabel(String label) throws SQLException {
        validateLabel(label);

        String sql = "INSERT INTO ui_labels (label) VALUES (?)";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, label);
            statement.executeUpdate();
        }
    }

    public void inspectLabel(String label) throws SQLException {
        String sql = "SELECT label, char_length(label), octet_length(label) "
                   + "FROM ui_labels WHERE label = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, label);

            try (ResultSet rs = statement.executeQuery()) {
                if (rs.next()) {
                    String loaded = rs.getString(1);
                    int charsInDatabase = rs.getInt(2);
                    int bytesInDatabase = rs.getInt(3);

                    System.out.printf(
                            "Value=%s; chars=%d; bytes=%d; equal=%b%n",
                            loaded, charsInDatabase, bytesInDatabase,
                            label.equals(loaded));
                }
            }
        }
    }

    private static void validateLabel(String label) {
        if (label == null) {
            throw new IllegalArgumentException("Label cannot be null");
        }

        for (int i = 0; i < label.length(); i++) {
            char unit = label.charAt(i);
            if (Character.isHighSurrogate(unit)) {
                if (i + 1 >= label.length()
                        || !Character.isLowSurrogate(label.charAt(i + 1))) {
                    throw new IllegalArgumentException("Invalid UTF-16");
                }
                i++; // Valid surrogate pair confirmed.
            } else if (Character.isLowSurrogate(unit)) {
                throw new IllegalArgumentException("Invalid UTF-16");
            }
        }

        int codePoints = label.codePointCount(0, label.length());
        int utf8Bytes = label.getBytes(StandardCharsets.UTF_8).length;
        if (codePoints > 8 || utf8Bytes > 16) {
            throw new IllegalArgumentException(
                    "Label allows at most 8 code points and 16 UTF-8 bytes");
        }
    }
}
```

Usage with a valid `dataSource`:

```java
LabelRepository repository = new LabelRepository(dataSource);
repository.insertLabel("A😀e\u0301");
repository.inspectLabel("A😀e\u0301");
// Value=A😀é; chars=4; bytes=8; equal=true
```

In production applications, return an object containing the measurements rather than printing to stdout; the example uses `System.out.printf` so learners can clearly see the difference. `char_length` and `octet_length` in the query are PostgreSQL functions; when switching DBMSs, the query must be adapted to that DBMS.

**Role of each JDBC API:**

1. `Connection` from `DataSource` opens a session with the DBMS. Connection charset and driver affect string conversion.
2. `PreparedStatement.setString(1, label)` passes the value as a parameter, avoiding SQL concatenation and preserving text content per the driver/column contract.
3. `executeUpdate()` executes the write command; if column limits or `CHECK` constraints are exceeded, the DBMS throws `SQLException`.
4. `ResultSet.getString(1)` reads the text value itself; `getInt(2)` and `getInt(3)` read the two **count results**, which are integers. Do not convert the `label` column to a numeric type.
5. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` properly, even when errors occur.

When catching `SQLException`, log the `SQLState` code and violated constraint type, then translate into an appropriate business error. Some DBMSs return SQLState `22001` when a string exceeds column size, whereas a `CHECK` violation is a different error; exact messages and exceptions vary by driver/DBMS. Do not arbitrarily truncate strings just to make writes succeed, as that alters user-submitted content.

## 7. Reading Column Metadata via JDBC: Do Not Confuse Maximum Size with Actual Data

`DatabaseMetaData.getColumns(...)` can report a column's declared limits. For text columns, two fields are commonly inspected:

- `COLUMN_SIZE`: column size reported by the driver; for text types this is usually **character length**.
- `CHAR_OCTET_LENGTH`: maximum number of bytes for character column types if supported by metadata; the result may be `NULL` or depend on the driver/column type.

Example:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import javax.sql.DataSource;

public final class LabelMetadataInspector {
    public static void printLabelColumnMetadata(DataSource ds)
            throws Exception {
        try (Connection connection = ds.getConnection()) {
            DatabaseMetaData metadata = connection.getMetaData();

            try (ResultSet columns = metadata.getColumns(
                    null, "public", "ui_labels", "label")) {
                while (columns.next()) {
                    System.out.println(
                            "COLUMN_SIZE=" + columns.getInt("COLUMN_SIZE"));
                    Object octets =
                            columns.getObject("CHAR_OCTET_LENGTH");
                    System.out.println("CHAR_OCTET_LENGTH=" + octets);
                }
            }
        }
    }
}
```

**Do not use** `ResultSetMetaData.getColumnDisplaySize(...)` as a byte limit for input: it describes a reported display width, not guaranteed storage bytes. `getPrecision(...)` and `COLUMN_SIZE` also cannot replace actual byte measurements of a value.

In particular, for `ui_labels`, `VARCHAR(8)` is the text length limit while `CHECK (octet_length(label) <= 16)` imposes an additional byte limit: ordinary column metadata may **not reveal** this `CHECK` condition. To check fully, inspect schema/constraints or test writes against the database.

## 8. Common Design and Handling Mistakes

| Situation | Mistake | How to Handle |
| --- | --- | --- |
| Using `name.length() <= 10` to ensure 10 Unicode characters fit | `length()` measures UTF-16; emoji take two units | Clarify "character" semantics; use code points or graphemes as required |
| Using `String.getBytes(UTF_8).length` to check SQL Server `NVARCHAR` columns | UTF-8 byte length does not reflect UTF-16 byte-pairs of the column | Check according to SQL Server column semantics and metadata |
| Assuming `VARCHAR(20)` is always 20 bytes | False in PostgreSQL and MySQL with multi-byte encodings | Confirm DBMS, charset, semantics, and size thresholds |
| Using `LENGTH()` identically across all DBMSs | PostgreSQL and MySQL give different semantics in many cases; Oracle and SQL Server have their own functions | Choose character and byte measurement functions per DBMS |
| Returning an error immediately when `byteLength > n` on PostgreSQL `VARCHAR(n)` | `n` is a character limit, not bytes | Check character count; apply an additional byte limit only if business logic requires it |
| Validating data only in Java | Other write paths may exist or the schema may change | Maintain DB constraints and integration tests |
| Truncating strings with `substring(0, n)` | Can split surrogate pairs or cut grapheme clusters improperly | Reject data or truncate by defined units with a clear policy |
| Seeing `CHAR_OCTET_LENGTH` and thinking it is the stored bytes of a record | Metadata reflects column type capacity, not per-row values | Use byte measurements on actual values, such as `octet_length(label)` in PostgreSQL |

## 9. Boundary Testing with Multi-Byte Text

For the `ui_labels` rule of **at most 8 code points** and **16 UTF-8 bytes**, you can design the following test cases:

| Value | Code Points | UTF-8 Bytes | Expected Result |
| --- | ---: | ---: | --- |
| `"12345678"` | 8 | 8 | Valid |
| `"123456789"` | 9 | 9 | Rejected for exceeding 8 code points |
| `"😀😀😀😀"` | 4 | 16 | Valid at byte threshold |
| `"😀😀😀😀😀"` | 5 | 20 | Rejected for exceeding 16 bytes |
| `"你你你你你"` | 5 | 15 | Valid |
| `"你你你你你你"` | 6 | 18 | Rejected for exceeding 16 bytes |
| `"A😀e\u0301"` | 4 | 8 | Valid, even though Java `length()` is 5 |
| `null` | — | — | Rejected by `NOT NULL` and Java validation |

An integration test should write via `setString`, read back via `getString`, compare with `String.equals`, and measure `char_length` / `octet_length` on the actual stored value. Also test strings with combining marks, multi-code-point emoji, trailing spaces, non-ASCII scripts, and boundary-length data.

**Key takeaway:** "8 characters", "8 UTF-16 units", and "8 bytes" are **three different constraints**. In JDBC, explicitly identify the DBMS, column encoding, and limit units; use `setString` / `getString` for text data; measure length according to business requirements; and finally verify using database rules and measurements.
