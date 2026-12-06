# Handling Whitespace, Truncated Values, and Conversion Warnings in JDBC

## 1. Challenges When Passing Numbers and Text Through JDBC

With **JDBC**, a Java application sends values via `PreparedStatement`, the database stores them according to SQL column types, and then returns data via `ResultSet`. Along the way, text may contain unintended whitespace, strings may exceed column lengths, or values may change when converting numeric types, character types, or encodings. Even if you only check that an `INSERT`/`UPDATE` statement runs without throwing an error, the application might still store or read back a value different from what the user intended.

For example, a system receives an item code `"  SP-001  "`, a description `"  Phiên bản đặc biệt  "`, and a monetary string `"12,50"`. For the item code, leading/trailing whitespace is usually a data-entry mistake; for the description, it may be intentional content to preserve; for the monetary value, the comma can mean a decimal separator or a thousands separator depending on convention. All three values require distinct handling rules before being passed to JDBC.

| Symptom | Example | Where Should the Decision Be Made? |
| --- | --- | --- |
| Extra or meaningful whitespace | `"  SP-001 "`, `" Ghi chú  "` | Business rules in Java; understand how `CHAR`/`VARCHAR` stores whitespace in SQL. |
| String longer than column | 15-character data for `VARCHAR(12)` | Validate before writing; the database remains the final enforcement layer. |
| Truncated data when reading | Configured limit on returned field length | Check the query, driver, and `Statement` configuration. |
| Incorrect type conversion or data loss | String `"12,50"` sent to `DECIMAL`, characters unsupported by charset | Parse into the proper type in Java; handle `SQLException` and `SQLWarning`. |

The goal of this lesson is to identify and handle these situations using standard JDBC APIs while understanding which parts depend on the driver or database management system (DBMS).

## 2. Whitespace: `String`, `CHAR`, `VARCHAR`, and SQL `TRIM`

### 2.1. Whitespace in Java Does Not Disappear Automatically on JDBC Calls

`PreparedStatement#setString()` passes the string as a parameter; JDBC **does not call `trim()` or `strip()` by default** to clean data according to business intent. When reading text columns with `ResultSet#getString()`, likewise do not assume all whitespace is stripped automatically.

```java
String rawCode = "  SP-001  ";
String rawNote = "  Giữ khoảng trắng này  ";

String code = rawCode.strip();   // "SP-001" (Java 11+)
String note = rawNote;           // Preserve as-is if business rules require

try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO products (sku, note) VALUES (?, ?)")) {
    ps.setString(1, code);
    ps.setString(2, note);
    ps.executeUpdate();
}
```

In Java, `trim()` (available since early Java versions) removes characters at both ends with UTF-16 code units less than or equal to `U+0020`; `strip()` (Java 11+) uses `Character.isWhitespace`, covering more Unicode whitespace characters. Even so, `strip()` **does not remove every character that looks like a space**, such as certain non-breaking spaces. If data originates from copied HTML, external files, or input devices, specify exactly which characters should be normalized and write explicit rules.

Do not strip whitespace indiscriminately: passwords, signatures, formatted paragraphs, external identifiers, or audit data may treat whitespace as part of the content. Calling `strip()` on the item code in the example above is a **business decision**, not a general JDBC rule.

### 2.2. SQL Columns May Handle Whitespace Differently from Java

| Type/Operation | What to Watch Out For |
| --- | --- |
| `CHAR(n)` | Fixed-length type; DBMS may pad trailing spaces on storage and have specific rules when comparing or returning data. |
| `VARCHAR(n)` | Variable-length type; user-supplied whitespace is usually significant, though comparison/normalization behavior depends on DBMS and collation. |
| `TRIM(column)` | SQL strips whitespace per DBMS syntax and rules, often used for lookups or intentional transformations. |
| `LTRIM` / `RTRIM` | Some DBMSs support leading/trailing strip functions; syntax and handled character sets may differ. |

Illustrative SQL example:

```sql
SELECT TRIM(sku) AS normalized_sku
FROM products;
```

This function processes data **in the query result**; `SELECT` itself does not modify stored content. If data needs normalization on write, handle it in Java or use explicitly designed SQL rules. Avoid assuming `TRIM` strips all tabs, newlines, or space-like Unicode characters across every DBMS.

## 3. String Length: Characters, Unicode Code Points, and Bytes

The meaning of a `VARCHAR(n)` limit is not necessarily identical across DBMSs, while Java has different measurement units:

- `String.length()` counts **UTF-16 code units**; a non-BMP character such as an emoji typically takes two units.
- `String.codePointCount(0, text.length())` counts **Unicode code points**; a single visible character may consist of multiple code points when combining marks are used.
- `text.getBytes(StandardCharsets.UTF_8).length` counts **bytes in UTF-8**, not SQL column length unless the schema/driver actually enforces such a byte limit.
- Rules for `VARCHAR(n)`, charsets, maximum byte limits, and comparisons depend on the DBMS, version, and column definition. For instance, PostgreSQL `VARCHAR(n)` limits character count; do not generalize this counting method to every DBMS.

```java
import java.nio.charset.StandardCharsets;

String value = "A😀";
System.out.println(value.length());                     // 3 UTF-16 units
System.out.println(value.codePointCount(0, value.length())); // 2 code points
System.out.println(value.getBytes(StandardCharsets.UTF_8).length); // 5 bytes
```

Therefore, before writing a string, check its length **according to the storage column's exact rules**. Do not blindly call `substring(0, n)` to shorten it: that can split a UTF-16 surrogate pair in half or lose business information. If the product genuinely needs a description truncation feature, define upfront whether the limit is measured in code points, visible characters, or bytes and inform the user clearly.

## 4. Truncation: When Can Data Be Cut Off?

**Data truncation** occurs when a value is shortened while moving between Java, the driver, and SQL. Distinguish at least three sources:

1. **On write:** a value is longer than the column size, or a numeric value exceeds the range/precision accepted by the column. The DBMS may throw an error; some configurations and drivers may warn or alter data instead of rejecting it. Do not assume all DBMSs behave identically.
2. **On read:** the application sets a limit on returned field size, such as `Statement#setMaxFieldSize(int)`. This is a JDBC-requested limit that can cause returned text/binary content to be incomplete.
3. **Due to type conversion or query:** `CAST`, rounding, encoding conversions, or SQL functions can produce results differing from the original data. Intentional truncation in SQL is not necessarily reported as a JDBC error.

PostgreSQL schema example:

```sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(12) NOT NULL UNIQUE,
    note VARCHAR(40) NOT NULL
);
```

A `sku` longer than 12 characters will be enforced by the database according to the column limit. In PostgreSQL, exceeding the limit typically raises `string data right truncation` with SQLState `22001`; in other DBMSs, behavior also depends on SQL mode and driver. Applications should validate beforehand and **never automatically truncate identifiers** just to make a statement succeed.

An easily overlooked source of truncation on read is `setMaxFieldSize()`:

```java
try (Statement statement = connection.createStatement()) {
    statement.setMaxFieldSize(4); // Max 4 bytes/field applied; 0: unlimited

    try (ResultSet rs = statement.executeQuery("SELECT note FROM products")) {
        while (rs.next()) {
            String note = rs.getString("note");
            // May only receive part of the text; do not treat as complete original data.
        }
    }
}
```

Per the JDBC contract, this setting applies to certain character/binary columns on read and excess data may be discarded; exact enforcement details must be verified with the driver. Normally, leave the default `0` if you need to read columns intact. This is a **byte** limit, not a Unicode character count; do not use it for accurate business length limiting.

## 5. `SQLWarning`, `DataTruncation`, and `SQLException`

JDBC has two main levels for reporting problems:

| API/Type | Meaning and Usage |
| --- | --- |
| `SQLException` | SQL, conversion, or DB communication error that can cause a command to fail. Inspect `getSQLState()`, `getErrorCode()`, and the exception chain if needed. |
| `SQLWarning` | Warning information that may appear even when a command does not throw an error. Read with `getWarnings()` from `Connection`, `Statement`/`PreparedStatement`, or `ResultSet`, as appropriate. |
| `DataTruncation` | Subclass of `SQLWarning` describing truncated data; includes extra details on read/write operation, position, and data/transfer size when provided by the driver. |

`DataTruncation` extends `SQLWarning`, which extends `SQLException`; therefore one driver might **throw** an object of this hierarchy on write, while another case might report it in the warning chain. In practice there are also other `SQLException` instances or subclasses for string truncation and conversion errors. Do not catch only `DataTruncation` and assume every issue is handled.

The warning chain is traversed via `getNextWarning()`, unlike `SQLException#getNextException()`. Example method to inspect warning details without logging sensitive user values:

```java
import java.sql.DataTruncation;
import java.sql.SQLWarning;

static void printWarnings(SQLWarning first) {
    for (SQLWarning warning = first;
         warning != null;
         warning = warning.getNextWarning()) {

        System.err.printf(
            "JDBC warning: SQLState=%s, vendorCode=%d%n",
            warning.getSQLState(), warning.getErrorCode()
        );

        if (warning instanceof DataTruncation) {
            DataTruncation dt = (DataTruncation) warning;
            System.err.printf(
                "Truncation: read=%s, parameter=%s, index=%d, dataSize=%d, transferSize=%d%n",
                dt.getRead(), dt.getParameter(), dt.getIndex(),
                dt.getDataSize(), dt.getTransferSize()
            );
        }
    }
}
```

With `DataTruncation`, sizes are reported in bytes if available, and drivers may not populate all fields. Do not mechanically infer the number of lost characters from byte-size differences.

Useful SQLState codes for investigation (verify against DBMS/driver documentation):

| SQLState | Common Meaning |
| --- | --- |
| `01004` | Character/binary data truncation warning (`string data, right truncation`). |
| `22001` | String data too long error (`string data, right truncation`). |
| `22018` | Invalid character value for cast, such as non-numeric text. |

**Warnings are not an absolute detection mechanism.** The driver, DBMS, and configuration mode determine when an error is thrown, when a warning is added, or when nothing is reported. Read warnings **immediately after the relevant operation**, because subsequent operations may clear or alter the warning chain. If needed, the API provides `clearWarnings()` to clear processed warnings.

## 6. Example: Validating Data and Detecting Truncation on Insert

This example assumes the PostgreSQL schema from Section 4. The SKU only allows uppercase ASCII letters, digits, hyphens, and underscores; this policy **intentionally** strips leading/trailing whitespace and rejects oversized strings. The `note` field preserves whitespace per business requirements. The method accepts a `Connection` so the caller controls the transaction; warning checks are performed **before `commit`**.

```java
import java.sql.Connection;
import java.sql.DataTruncation;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLWarning;
import java.util.Objects;

public final class ProductWriter {
    private ProductWriter() {}

    public static void insert(Connection connection,
                              String rawSku,
                              String note) throws SQLException {
        Objects.requireNonNull(connection, "connection");
        String sku = Objects.requireNonNull(rawSku, "rawSku").strip();
        String originalNote = Objects.requireNonNull(note, "note");

        // Example business policy, not a mandatory JDBC requirement.
        if (!sku.matches("[A-Z0-9_-]{1,12}")) {
            throw new IllegalArgumentException("SKU has invalid format or is too long");
        }
        // For PostgreSQL VARCHAR(40): limit Unicode character count.
        if (originalNote.codePointCount(0, originalNote.length()) > 40) {
            throw new IllegalArgumentException("Note exceeds 40 characters");
        }

        String sql = "INSERT INTO products (sku, note) VALUES (?, ?)";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, sku);
            ps.setString(2, originalNote);

            if (ps.executeUpdate() != 1) {
                throw new SQLException("Failed to insert exactly one record");
            }

            SQLWarning warnings = ps.getWarnings();
            printWarnings(warnings);
            for (SQLWarning warning = warnings;
                 warning != null;
                 warning = warning.getNextWarning()) {
                if (warning instanceof DataTruncation
                    || "01004".equals(warning.getSQLState())) {
                    throw new SQLException("JDBC warned of data truncation", warning);
                }
            }
        }
    }

    private static void printWarnings(SQLWarning first) {
        for (SQLWarning w = first; w != null; w = w.getNextWarning()) {
            System.err.printf("SQLWarning state=%s code=%d%n",
                w.getSQLState(), w.getErrorCode());
        }
    }
}
```

Calling the method with `DataSource`, using a transaction so we can roll back if execution raises an error or warning deemed unacceptable by the application:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

static void saveProduct(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            ProductWriter.insert(connection, "  SP-001  ", "  Hàng mới  ");
            connection.commit();
        } catch (SQLException | RuntimeException error) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
            throw error;
        }
    }
}
```

In production systems, route logging to a centralized logger and establish separate policies for warnings unrelated to data truncation. The example checks `01004` and `DataTruncation`, rather than **treating every `SQLWarning` as an error**. If a driver returns truncated data without issuing a warning, this check cannot detect it; keep input validation, proper DBMS configuration, and integration tests in place.

## 7. Number and Text Conversion: Do Not Leave It to the DBMS

Typed JDBC methods preserve value semantics: `setString`/`getString` for text, `setInt`/`getInt` for integers, `setBigDecimal`/`getBigDecimal` for exact decimals. Using `setString` to send numeric text into a `DECIMAL` column can lead to DBMS-dependent implicit casting, `SQLException`, or separator/semantic errors.

```java
import java.math.BigDecimal;

// Example: input is standardized to use a dot as the decimal separator.
String rawAmount = "  12.50  ";
BigDecimal amount = new BigDecimal(rawAmount.strip());

try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO invoices (amount) VALUES (?)")) {
    ps.setBigDecimal(1, amount);
    ps.executeUpdate();
}
```

If a user enters `"12,50"`, **do not blindly replace commas with dots** without knowing the locale and digit-grouping rules. Parse using a parser suited to the input format, validate it, and then pass a `BigDecimal`. When storing into `DECIMAL(p, s)`, still verify **precision** (total digits) and **scale** (digits after the decimal point); the write can fail, round, or warn depending on the schema and DBMS.

For Vietnamese text or non-ASCII Unicode, align the character encoding and SQL column type to avoid character substitution or lossy conversion. `setNString`/`getNString` are APIs for national character types (`NCHAR`/`NVARCHAR`) when supported by the DBMS and driver; they are not a universal fix for every Unicode issue. Round-trip read/write testing on the actual driver will show whether data is preserved intact.

## 8. Reading Warnings During Queries

Warnings can be attached to `Statement` **or** `ResultSet`. If diagnosing a problem occurring while reading columns, inspect warnings immediately after the read operation, before advancing to the next row:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT sku, note FROM products WHERE sku = ?")) {
    ps.setString(1, "SP-001");

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            String sku = rs.getString("sku");
            String note = rs.getString("note");

            printWarnings(rs.getWarnings());
            // Process sku/note; do not automatically strip() every value fetched from the DB.
        }
        printWarnings(ps.getWarnings());
    }
}
```

The example uses `printWarnings` shown in Section 5 (or the same-named helper in `ProductWriter`). For connection-level issues, inspect `connection.getWarnings()` at an appropriate point. Which object holds warnings and whether the driver populates them must be verified through actual testing.

## 9. Handling Workflow and Common Mistakes

```mermaid
flowchart TD
    A[Receive text or number from application] --> B[Determine business rules]
    B --> C[Selectively normalize and validate length/type]
    C --> D[Pass via typed PreparedStatement setter]
    D --> E{SQLException?}
    E -- Yes --> F[Record SQLState and handle rollback]
    E -- No --> G[Check relevant SQLWarning]
    G --> H{Truncation/data-loss warning?}
    H -- Yes --> F
    H -- No --> I[Read back / commit per policy]
```

| Common Mistake | How to Prevent |
| --- | --- |
| Always calling `trim()`/`strip()` on every string | Normalize according to each field's meaning; keep required whitespace intact. |
| Using `String.length()` as the sole standard for every `VARCHAR(n)` | Understand the DBMS's character/byte rules and column data types. |
| Calling `substring(0, n)` to avoid INSERT errors | Truncate only when required by business rules; watch for data loss and Unicode boundaries. |
| Assuming `executeUpdate()` succeeding means the value was preserved intact | Validate input, inspect warnings, verify DBMS mode, and run read-write tests. |
| Ignoring `getWarnings()` or catching only `DataTruncation` | Check `SQLWarning`, `SQLException`, and relevant SQLState codes. |
| Using `setString()` on numeric columns for the DB to interpret | Parse in Java using the agreed locale/format; use typed setters. |
| Seeing warnings only after a command auto-commits | If a warning must cancel the operation, use a transaction and check before `commit`. |

When running JDBC integration tests, test codes with leading/trailing whitespace, Vietnamese diacritics and emoji, strings right at the column length boundary, oversized strings, numbers with locale-specific separators, and reads with/without `setMaxFieldSize()`. Record read-back values, `SQLException`, and the `SQLWarning` chain on the **exact driver/DBMS version**, as behavior can differ across systems.

## 10. Key Takeaways

With numeric and text data in JDBC, **whitespace must be handled according to business semantics**, **length must be measured by the SQL column's rules**, and **truncation and conversion issues must be caught through input validation, exceptions, warnings, and read-write tests**. `PreparedStatement` binds parameters with explicit types, `ResultSet` verifies returned data, `SQLWarning`/`DataTruncation` provide diagnostic signals when supported by the driver, and transactions let you abort operations if data loss is detected before `commit`.
