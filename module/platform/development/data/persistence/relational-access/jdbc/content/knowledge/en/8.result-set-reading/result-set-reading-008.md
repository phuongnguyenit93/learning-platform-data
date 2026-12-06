# Handling Missing Columns, Wrong Labels, and Invalid Type Conversions When Reading a ResultSet

In JDBC (*Java Database Connectivity*), `ResultSet` represents the result of an SQL query. After calling `executeQuery()`, applications typically use `result.next()` and getters such as `getLong()`, `getString()`, `getBigDecimal()`, or `getObject()` to convert each relational data row into Java objects.

This task is prone to three categories of issues: **the column to be read is missing from the result**, **the name/label used in the getter does not match the actual column label**, and **the SQL data type cannot be safely converted to the Java type requested by the getter**. These errors must be distinguished because they occur at different stages and have different fixes.

This lesson belongs to the **ResultSet Reading** chapter and focuses on validating result structure, mapping column labels accurately, handling `NULL`, and performing controlled type conversions. The examples use Java 17+ and plain JDBC to directly illustrate the API for working with relational databases.

## 1. Three Problem Types, Three Failure Points

Suppose the application needs to fetch an invoice:

```sql
SELECT
    i.id AS invoice_id,
    c.display_name AS customer_name,
    i.total_amount AS total_amount
FROM invoices AS i
JOIN customers AS c ON c.id = i.customer_id
WHERE i.id = ?
```

Each result row has three **labels**: `invoice_id`, `customer_name`, and `total_amount`. The following errors look superficially like "cannot read data" yet are fundamentally different:

| Situation | Example | Where error may arise | Root cause |
|---|---|---|---|
| Column name **does not exist in the table** | SQL writes `i.total` but table only has `total_amount` | `executeQuery()` or when the server parses SQL | SQL/schema mismatch |
| Column exists in table but **is not in the projection** | SQL does not `SELECT` `i.status`, mapper calls `getString("status")` | Getter or `findColumn()` | Mapper requests a column absent from `ResultSet` |
| **Wrong label/alias** | SQL uses `AS invoice_id`, mapper calls `getLong("id")` | Getter or `findColumn()` | Java name used does not match `columnLabel` |
| **Duplicate label** | `SELECT i.id, c.id ...`, then `getLong("id")` | May not throw an error | Ambiguous mapping result, risking reading the wrong column |
| **Type incompatibility** | `getInt("status")` when data is `"PAID"` | Getter converting the value | Requested Java type is incompatible |
| **SQL NULL value** | `getInt("discount_pct")` on a `NULL` value | May **not** throw an error | Primitive getter can return `0`; needs `wasNull()` |

An SQL column whose value is `NULL` **still exists in the result**. "Missing column" and "column with a NULL value" are two different problems. Likewise, a query returning **0 rows** does not mean columns are missing: metadata about the columns can still be read.

## 2. Table Columns, Column Names, and Column Labels Are Three Distinct Concepts

### 2.1. Getters by Index or by Label

`ResultSet` provides two access forms:

```java
long idByIndex = result.getLong(1);             // First column position
long idByLabel = result.getLong("invoice_id");  // SQL label of the column
```

**Column indices in JDBC start at 1**, following the order expressions appear in `SELECT`. Index 0 is invalid. For string-based getters, the parameter denotes the **column label**. When SQL uses `AS`, the label is normally the specified alias:

```sql
SELECT id AS invoice_id, total_amount AS amount
FROM invoices
```

Then you should use:

```java
result.getLong("invoice_id");
result.getBigDecimal("amount");
```

Without `AS`, the label usually follows the column name; however, for aggregate expressions, functions, or special aliasing, default labels can be hard to predict. **Assigning explicit aliases** to values read by the mapper makes the design much easier to maintain.

### 2.2. getColumnLabel() Differs from getColumnName()

`ResultSetMetaData` describes the structure of the result:

- `getColumnCount()`: number of columns in the projection.
- `getColumnLabel(i)`: label intended for display and label-based access, typically the `AS` alias.
- `getColumnName(i)`: underlying column name when the driver can provide it; exact meaning depends on the expression and driver.
- `getColumnType(i)`: SQL type code from `java.sql.Types`.
- `getColumnTypeName(i)`: type name reported by the database/driver.
- `isNullable(i)`: nullability information; drivers may return `columnNullableUnknown`.
- `getPrecision(i)` / `getScale(i)`: useful information for numeric types when provided by the driver.

A short example:

```java
ResultSetMetaData meta = result.getMetaData();

for (int i = 1; i <= meta.getColumnCount(); i++) {
    System.out.printf(
            "%d: label=%s, name=%s, type=%s (%d)%n",
            i,
            meta.getColumnLabel(i),
            meta.getColumnName(i),
            meta.getColumnTypeName(i),
            meta.getColumnType(i));
}
```

This snippet assumes `result` is an open `ResultSet` and `java.sql.ResultSetMetaData` is imported. You do not need to read rows to know column labels. Even so, metadata is **information reported by the driver**, not a completely uniform contract across every SQL expression and every DBMS.

In particular, when querying:

```sql
SELECT total_amount * 1.1 AS adjusted_total
FROM invoices
```

the label should be inspected via `getColumnLabel()` and read via `getBigDecimal("adjusted_total")` when the actual type matches. Do not try to predict what `getColumnName()` will return for a computed expression.

### 2.3. Duplicate Labels Make Results Ambiguous

The following query produces two columns both labeled `id`:

```sql
SELECT i.id, c.id
FROM invoices AS i
JOIN customers AS c ON c.id = i.customer_id
```

If you call `result.getLong("id")`, JDBC may pick the first matching column according to label lookup rules. The program **will not necessarily receive an SQLException**, and may silently read the wrong ID.

Assign separate aliases:

```sql
SELECT
    i.id AS invoice_id,
    c.id AS customer_id
FROM invoices AS i
JOIN customers AS c ON c.id = i.customer_id
```

When protecting the mapper contract, verify that required labels **appear exactly once**. For critical data, a bug that "silently reads another BIGINT column" can be more dangerous than an immediate exception.

## 3. Using findColumn() to Locate Returned Columns

`ResultSet.findColumn(String columnLabel)` returns the **1-based** index of the column matching the label, or throws `SQLException` if not found.

```java
int idIndex = result.findColumn("invoice_id");
int amountIndex = result.findColumn("total_amount");

long id = result.getLong(idIndex);
BigDecimal amount = result.getBigDecimal(amountIndex);
```

This snippet assumes `result` is already on a data row and `java.math.BigDecimal` is imported. `findColumn()` is useful for quickly verifying label existence. However:

- For **duplicate labels**, `findColumn()` is not a uniqueness check.
- If the same label is looked up repeatedly in a large row loop, the application can resolve the index once and reuse it instead of looking it up repeatedly.
- On the SQL side, aliases may be case-normalized by the database depending on quoting. Use consistent, simple aliases such as `snake_case`, avoiding reliance on driver differences or casing rules.
- When a result has no rows, you can still inspect the projection with `getMetaData()`; you do not need to wait for `next()` to return `true` before checking whether labels exist.

## 4. Designing a Data-Reading Mapper with Contract Validation

Let us design a mapper for the invoice query. In the following example, `invoice_id`, `customer_name`, `total_amount`, and `issued_on` are **required** columns; `discount_pct` is a column that may contain SQL `NULL`. Every required column must appear exactly once.

Illustrative SQL syntax:

```sql
SELECT
    i.id AS invoice_id,
    c.display_name AS customer_name,
    i.total_amount AS total_amount,
    i.discount_pct AS discount_pct,
    i.issued_on AS issued_on
FROM invoices AS i
JOIN customers AS c ON c.id = i.customer_id
WHERE i.id = ?
```

Java DAO:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class InvoiceReader {
    public record Invoice(
            long id,
            String customerName,
            BigDecimal totalAmount,
            Integer discountPercent,
            LocalDate issuedOn) {}

    private final DataSource dataSource;

    public InvoiceReader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<Invoice> findById(long id) throws SQLException {
        String sql = """
                SELECT
                    i.id AS invoice_id,
                    c.display_name AS customer_name,
                    i.total_amount AS total_amount,
                    i.discount_pct AS discount_pct,
                    i.issued_on AS issued_on
                FROM invoices AS i
                JOIN customers AS c ON c.id = i.customer_id
                WHERE i.id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, id);

            try (ResultSet rows = statement.executeQuery()) {
                // Validate projection even when zero rows are returned.
                Map<String, Integer> columns = columnIndexes(rows.getMetaData());
                int idColumn = required(columns, "invoice_id");
                int nameColumn = required(columns, "customer_name");
                int totalColumn = required(columns, "total_amount");
                int discountColumn = required(columns, "discount_pct");
                int issuedColumn = required(columns, "issued_on");

                if (!rows.next()) {
                    return Optional.empty();
                }

                long invoiceId = rows.getLong(idColumn);
                if (rows.wasNull()) {
                    throw new SQLException("invoice_id must not be NULL");
                }

                String customerName = rows.getString(nameColumn);
                if (customerName == null) {
                    throw new SQLException("customer_name must not be NULL");
                }

                BigDecimal total = rows.getBigDecimal(totalColumn);
                if (total == null) {
                    throw new SQLException("total_amount must not be NULL");
                }

                int rawDiscount = rows.getInt(discountColumn);
                Integer discount = rows.wasNull() ? null : rawDiscount;

                // Requires JDBC 4.2 driver support for DATE -> LocalDate mapping.
                LocalDate issuedOn = rows.getObject(
                        issuedColumn, LocalDate.class);
                if (issuedOn == null) {
                    throw new SQLException("issued_on must not be NULL");
                }

                return Optional.of(new Invoice(
                        invoiceId, customerName, total, discount, issuedOn));
            }
        }
    }

    private static Map<String, Integer> columnIndexes(
            ResultSetMetaData meta) throws SQLException {

        Map<String, Integer> indexes = new HashMap<>();

        for (int column = 1; column <= meta.getColumnCount(); column++) {
            String label = meta.getColumnLabel(column);
            if (label == null || label.isBlank()) {
                throw new SQLException("Column " + column + " has no valid label");
            }

            // This example's contract uses case-insensitive snake_case aliases.
            String key = label.toLowerCase(Locale.ROOT);
            Integer first = indexes.putIfAbsent(key, column);
            if (first != null) {
                throw new SQLException(
                        "Duplicate label '" + label
                        + "' at columns " + first + " and " + column);
            }
        }
        return indexes;
    }

    private static int required(
            Map<String, Integer> indexes, String label) throws SQLException {

        Integer index = indexes.get(label.toLowerCase(Locale.ROOT));
        if (index == null) {
            throw new SQLException("Projection is missing required column: " + label);
        }
        return index;
    }
}
```

Notable points in this example:

1. **SQL selects columns explicitly, without `SELECT *`.** Aliases are part of the contract between the query and the mapper.
2. **Metadata is inspected before reading rows.** If an alias is renamed or a column is dropped from the projection, an error is reported even if the query returns 0 rows.
3. **Duplicate labels are checked.** The lookup map rejects two columns having the same label when normalized per application rules.
4. **Resolved indices are used.** Once the projection is verified, the mapper reads from fixed positions of the same `ResultSet`.
5. **`NULL` is distinguished from valid values.** `getLong()` and `getInt()` require `wasNull()` to detect SQL NULL; `getString()`, `getBigDecimal()`, and `getObject()` can return `null`.
6. **Arbitrary types are not converted to strings to parse manually.** The query and getters jointly express numeric, date, and text semantics.

This is a **strict** style suited for cases where data must conform to a contract. In systems with many queries, the metadata-checking mechanism can be extracted into a reusable helper instead of duplicating all logic in every DAO. Checking duplicate aliases is also an **explicit application policy**, not something JDBC enforces automatically.

**Note:** This example assumes the driver supports `ResultSet.getObject(columnIndex, LocalDate.class)`. If not, for a `DATE` column you can use `java.sql.Date date = rows.getDate(issuedColumn)` and `date.toLocalDate()` after checking `date != null`. Choose the conversion according to column type and driver version, rather than trying every type in a `catch` loop.

## 5. Missing Columns and Optional Columns Must Be Handled Differently

### 5.1. Missing Required Column: Report an Error, Do Not Silently Default

If the contract requires `invoice_id` and the SQL was changed to:

```sql
SELECT i.id AS id, i.total_amount AS total_amount
FROM invoices AS i
```

the mapper should report **missing `invoice_id`**, rather than guessing that `id` means the same thing. An exception naming the missing label helps catch SQL/schema changes immediately in test environments.

Never fix errors like this:

```java
try {
    return rows.getLong("invoice_id");
} catch (SQLException error) {
    return 0L; // Dangerous: turns a contract error into a fake ID.
}
```

`SQLException` does not only mean "missing column"; it can be a connection error, driver error, or type conversion error. Catching **every** `SQLException` and returning a default hides the real cause.

### 5.2. Truly Optional Column: Inspect Metadata First

During certain rollout phases, a new column may appear only in specific projection versions. If the application **intentionally supports** both shapes, define an explicit policy:

```java
// indexes was built from ResultSetMetaData as in the example above.
Integer noteColumn = indexes.get("note");

String note = null;
if (noteColumn != null) {
    note = rows.getString(noteColumn);
}
```

If `noteColumn == null`, the column **is absent from the projection**. If `noteColumn != null` yet `getString()` returns `null`, the column is present and its SQL value is `NULL`. Both cases can collapse to `null` in the model **only if business logic accepts it**. If you must distinguish all three states ("column absent / column present but NULL / value present"), the model must represent them separately.

Some teams choose to always output optional columns under the same alias, even before values exist:

```sql
SELECT
    i.id AS invoice_id,
    CAST(NULL AS VARCHAR(500)) AS note
FROM invoices AS i
```

`CAST` syntax and length types vary by DBMS, but the idea is to **keep the projection stable** so the mapper does not have to handle multiple label versions. Only use this pattern when business logic truly calls for it and the appropriate SQL type is known.

### 5.3. Column Present, Yet LEFT JOIN Returns NULL

`LEFT JOIN` can return `NULL` for columns from the right-hand table when no related row is found. That is not a missing column and usually not an SQL error. For instance, `getString("customer_name") == null` may mean the customer has no related data. Distinguish that state in the domain model rather than treating `NULL` as an error for every query.

## 6. Recognizing Invalid Type Conversions

A JDBC getter can ask the driver to convert an SQL value into the chosen Java type. Some conversions are supported by the standard; others depend on the driver or are rejected. Invalid data may throw `SQLException` or a subclass such as `SQLDataException`, though you should not assume the exact exception class is always identical.

| SQL type/value | Inappropriate getter | Risk | Clearer read approach |
|---|---|---|---|
| `VARCHAR = 'PAID'` | `getInt("status")` | Cannot convert alphabetic string to integer | `getString("status")`, map enum in Java layer |
| `DECIMAL(12,2) = 99.95` | `getInt("amount")` | Loses fractional part, rounds, or errors depending on driver | `getBigDecimal("amount")` |
| `BIGINT` exceeding `int` range | `getInt("id")` | Range overflow or error, depending on conversion | `getLong("id")` if schema uses BIGINT |
| `TIMESTAMP` | `getDate("created_at")` | Loses hour/minute/second components | Temporal getter matching column semantics |
| `VARCHAR` holding non-standard date text | `getDate("date_text")` | Invalid parse/conversion | Store real `DATE` or parse text with explicit rules |
| Large `BLOB` | `getBytes("payload")` | May allocate a large array on the heap | `getBinaryStream("payload")` if supported by driver |
| DB-specific JSON/UUID type | `getObject(..., SomeClass.class)` unsupported by driver | Conversion error or unsupported feature | Use mapping/API per driver documentation |

**There is no JDBC rule that a wrong-typed getter always throws an error.** A driver or database might accept an implicit cast, return a rounded result, or throw an error. The dangerous case is **a conversion that succeeds yet distorts data semantics**.

### 6.1. Use BigDecimal Instead of Reading Money as double or int

`BigDecimal` preserves decimal digits properly for `DECIMAL`/`NUMERIC` columns:

```java
BigDecimal amount = rows.getBigDecimal("total_amount");
if (amount == null) {
    throw new SQLException("total_amount is SQL NULL");
}
System.out.println(amount.toPlainString());
```

Do not use `getDouble()` merely for arithmetic convenience if the application requires decimal-exact monetary values. At the same time, `BigDecimal` does not replace checking `precision/scale` in the DB and business rounding rules.

### 6.2. Use Appropriate Temporal Types

With JDBC 4.2 and a supporting driver, read:

```java
LocalDate issuedOn =
        rows.getObject("issued_on", LocalDate.class);

LocalDateTime reviewedAt =
        rows.getObject("reviewed_at", LocalDateTime.class);

OffsetDateTime eventTime =
        rows.getObject("event_time", OffsetDateTime.class);
```

This abbreviated snippet assumes `java.time.LocalDate`, `LocalDateTime`, and `OffsetDateTime` are imported, and the columns have matching SQL types (such as `DATE`, `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`). **Not every driver supports all conversions on all column types.** `LocalDateTime` carries no time zone; `OffsetDateTime` carries an offset. Choose based on data semantics and test in the target environment.

If an application reads a temporal column as `String` and parses it manually, it must specify the exact format and time zone. Do not depend on driver-formatted date/time strings, as representations can vary by DB and configuration.

### 6.3. Controlled Enum and Integer Conversions

If the database stores a `VARCHAR` such as `PAID`, `DRAFT`, or `CANCELED`, read the string first and map it explicitly:

```java
enum InvoiceStatus {
    DRAFT, PAID, CANCELED
}

String raw = rows.getString("status");
if (raw == null) {
    throw new SQLException("status is SQL NULL");
}
final InvoiceStatus status;
try {
    status = InvoiceStatus.valueOf(raw);
} catch (IllegalArgumentException unknown) {
    throw new SQLException("status value outside allowed set", unknown);
}
```

The code avoids including raw input data in the error message, preventing accidental logging of sensitive values. If the database uses status codes following a different convention than Java enum names, use an explicit lookup map instead of `valueOf()`.

For numeric columns with specific valid ranges (such as percentages 0–100), a successful `getInt()` does not yet guarantee business validity. Validate value ranges after reading, separating **technical type-conversion errors** from **domain-constraint errors**.

## 7. SQL NULL and wasNull(): A Common Silent Bug

Primitive-returning getters like `getInt()`, `getLong()`, and `getBoolean()` cannot return Java `null`. When the SQL value is `NULL`, the getter may return `0` or `false`; call `wasNull()` to tell whether the value just read was `NULL`.

```java
int discount = rows.getInt("discount_pct");
Integer discountOrNull = rows.wasNull() ? null : discount;

boolean approved = rows.getBoolean("approved");
Boolean approvedOrNull = rows.wasNull() ? null : approved;
```

**`wasNull()` refers only to the value read by the most recent getter.** Therefore, check it **immediately after the getter in question**, before calling any other getter:

```java
// Correct: each primitive getter is checked immediately.
long accountId = rows.getLong("account_id");
boolean accountIdNull = rows.wasNull();

int points = rows.getInt("points");
boolean pointsNull = rows.wasNull();
```

Do not do this:

```java
long accountId = rows.getLong("account_id");
String name = rows.getString("name");
boolean accountIdNull = rows.wasNull(); // Wrong target: inspects name.
```

Object-returning getters such as `getString()`, `getBigDecimal()`, or `getDate()` normally return `null` on SQL NULL, so you can check the result directly. `getObject(column, Integer.class)` is a convenient option for wrapper types **if the driver supports that conversion**, though not every query has to use general-purpose getters.

Avoid turning SQL NULL into default values like `0` or `""` if the business contract requires distinguishing them; doing so erases the trace of genuinely missing data in the model.

## 8. When Is the Bug in SQL, and When Is It in the Mapper?

The data-reading process can be broken down into checkpoints:

```text
SQL query / SELECT projection
          |
          v
PreparedStatement.executeQuery()
          |
          +-- Does SQL reference a column missing from the database?
          |       -> SQLException when executing the query
          |
          v
ResultSetMetaData / column labels
          |
          +-- Missing alias / duplicate label?
          |       -> Mapper contract error; report early via metadata checks
          |
          v
ResultSet.next()
          |
          +-- false -> No rows; projection can still be valid
          |
          v
getXxx() / getObject()
          |
          +-- Invalid type conversion?
          |       -> SQLException or result may lose semantics
          |
          +-- SQL NULL?
                  -> Check using wasNull() or null comparison
```

When an error occurs, fix it at the exact source:

- **Schema or SQL error:** check physical column names, migrations, which database the application is connected to, and `SELECT` syntax.
- **Wrong alias:** align the projection and the mapper; changing an alias changes the data-reading contract.
- **Duplicate alias:** assign distinct, meaningful labels rather than only changing getter calls.
- **Wrong data type:** adjust the getter to match the schema, or update the schema/migration if the column type does not satisfy business requirements.
- **Unexpected NULL:** investigate data causes; apply DB constraints and Java checks according to the contract.
- **Query returns no rows:** handle `Optional.empty()`/"not found" per the API, instead of lumping it together with missing-column errors.

A database change can sometimes let Java code keep running while returning wrong data: for instance, changing a column from `DECIMAL` to text while the driver still parses numeric strings, or two columns sharing a label causing the mapper to pick the first value. Therefore, **contract-level validation of types and labels** matters more than simply testing a single sample row.

## 9. Capturing Error Details Without Leaking Data

When catching `SQLException`, record at least the **operation site**, **SQLState**, **vendor error code**, and stack trace:

```java
try {
    return invoiceReader.findById(invoiceId);
} catch (SQLException error) {
    logger.error(
            "Failed to read invoice; SQLState={}, vendorCode={}",
            error.getSQLState(),
            error.getErrorCode(),
            error);
    throw error;
}
```

This snippet assumes `invoiceReader`, `invoiceId`, and `logger` are provided by the application, and the logger accepts a `Throwable` to preserve the stack trace. Never log passwords, tokens, sensitive column values, or full SQL parameter values.

In some cases you may also inspect `SQLException.getNextException()`, `getCause()`, or `getSuppressed()` (e.g., an error when closing `ResultSet`). That information adds context to the primary error; **do not** log only `error.getMessage()` and discard the exception structure.

When investigating wrong aliases in a test environment, you can log **projection metadata** rather than row data:

```java
ResultSetMetaData meta = rows.getMetaData();
for (int i = 1; i <= meta.getColumnCount(); i++) {
    logger.debug(
            "Column #{}: label={}, sqlType={}",
            i,
            meta.getColumnLabel(i),
            meta.getColumnTypeName(i));
}
```

Control the log level carefully; column labels can also reveal schema details. In production, prefer reporting missing labels or internal query identifiers rather than dumping unnecessary details.

## 10. Integration Testing for Wrong Projections and Wrong Types

Create test data covering multiple states: complete rows, rows with nullable columns, non-existent rows, and boundary values for numeric ranges. Key tests should run on the **actual driver and database type**, since implicit type conversions and error message details vary across DBMSs.

| Scenario | Behavior to verify |
|---|---|
| SQL returns all required aliases and a valid row | Maps to model with exact ID, name, amount, date |
| SQL returns 0 rows with valid projection | Returns `Optional.empty()`, does not report missing column |
| Mapper requires `invoice_id` but SQL only has `id` | Reports missing required label |
| Projection has two columns both labeled `id` | Metadata check detects duplicate, avoids misreading |
| SQL references non-existent table column | Query fails at the SQL execution layer |
| `discount_pct` is SQL `NULL` | Model holds Java `null`, not collapsed to `0` |
| `discount_pct` is actual `0` | Model holds `0`, distinct from `NULL` |
| `DECIMAL` value has fractional digits | `getBigDecimal()` reads the exact value back |
| Text `"PAID"` read with numeric getter | Type error detected or validated beforehand, no bad conversion accepted |
| `BIGINT` near/beyond `int` limit | Read with `getLong()` and range-checked |
| `DATE` mapped to `LocalDate` | Accurate result for the driver, no date shift |
| Alias renamed in SQL | Mapper contract test fails clearly |

**Do not rely on conversion errors as a security control.** How a driver handles wrong-typed getters is a data-compatibility issue; SQL injection protection belongs to `PreparedStatement` and SQL structure control, while value control belongs to schemas/validation.

## 11. Applied Exercises

**Scenario 1 — Missing column.** A query selects only `id` and `name`, yet the mapper calls `getString("email")`. Why does having an `email` column on the underlying table not make the getter work? Point out where to fix it.

*Hint:* `ResultSet` contains only the `SELECT` projection, not automatically every column of the table.

**Scenario 2 — Wrong label.** SQL uses `SELECT total_amount AS amount`, and the mapper calls `getBigDecimal("total_amount")`. Propose two ways to fix this, one of which keeps the alias for the API.

*Hint:* Align the getter with `amount`, or keep a `total_amount` alias per contract.

**Scenario 3 — Two columns with the same name.** `SELECT a.id, b.id FROM ...` returns two valid numbers. Why can `getLong("id")` return the wrong ID without throwing an error? Rewrite the `SELECT` clause clearly.

**Scenario 4 — SQL NULL.** The `approved` column is `BOOLEAN NULLABLE`. `getBoolean("approved")` returns `false`. How do you distinguish actual `false` from `NULL`, and when must the check run?

**Scenario 5 — Monetary amount.** `getInt("price")` succeeds on a price of `18.75` on one driver. Why is it still wrong as a data contract? Propose a replacement getter and Java type.

**Scenario 6 — Zero rows.** A query has a wrong alias but always returns 0 rows in the test environment. If the mapper verifies aliases only after `rows.next()`, what bug slips through?

*Hint:* Use `getMetaData()` before iterating rows to verify the projection.

**Scenario 7 — DATE/TIMESTAMP.** A driver does not support `getObject(column, LocalDate.class)` for the column type in use. Explain why identifying the actual SQL type is necessary and give an alternative when the column is `DATE`.

**Key takeaway:** Reading a `ResultSet` properly involves **three distinct checks**: the projection contains all required columns/labels; each label maps to the **right column**; and getters convert data to the **right Java type while accounting for SQL NULL**. When something is off, detect it early via metadata and explicit mapping rather than catching every `SQLException` and substituting default values.
