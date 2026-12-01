# Properly Typing Parameter Binding and Handling NULL Values

## 1. Why Is Parameter Binding Part of Safe SQL?

A Java application typically receives data from an HTTP request, UI screen, message queue, or another service and sends SQL to the database. When data is concatenated directly into an SQL string, a quote or user-supplied SQL fragment can alter the statement structure.

Unsafe example:

```java
String sql =
    "SELECT customer_id, full_name " +
    "FROM app.customers " +
    "WHERE email = '" + email + "'";

Statement statement = connection.createStatement();
ResultSet rs = statement.executeQuery(sql);
```

The right approach keeps SQL and data in two separate channels:

```java
String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE email = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("customer_id");
            String name = rs.getString("full_name");
        }
    }
}
```

The question mark is a placeholder. The email value is bound separately via `setString`. The driver sends the value according to the protocol and appropriate data type so the database treats it as **a value**, not a piece of SQL syntax.

Parameter binding also helps:

- Avoid bugs from quotes and special characters in data.
- Reduce SQL injection risk.
- Pass the proper data type and reduce implicit conversions.
- Reuse prepared statements when appropriate.
- Handle SQL NULL intentionally.
- Keep code readable, testable, and maintainable.

**Properly typing bindings and handling NULL semantics are two distinct skills that always go together.** An SQL query that already uses placeholders can still be wrong if the application binds the wrong type, uses equality comparison against NULL, or confuses "no filter sent" with "find rows whose value is NULL."

## 2. Sample Dataset

The primary examples use Java JDBC and PostgreSQL as the reference DBMS. The final section compares MySQL, SQL Server, Oracle, and SQLite.

```sql
CREATE SCHEMA app;

CREATE TABLE app.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    birth_date DATE,
    credit_limit NUMERIC(14,2),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO app.customers (
    email, full_name, birth_date, credit_limit, is_active
)
VALUES
    ('an@example.invalid', 'An',
     DATE '1995-04-12', 5000000.00, TRUE),
    ('binh@example.invalid', 'Bình',
     NULL, 2500000.00, TRUE),
    (NULL, 'Chi',
     DATE '2000-09-01', NULL, FALSE);
```

| customer_id | email | full_name | birth_date | credit_limit | is_active |
| ---: | --- | --- | --- | ---: | --- |
| 1 | an@example.invalid | An | 1995-04-12 | 5.000.000 | true |
| 2 | binh@example.invalid | Bình | NULL | 2.500.000 | true |
| 3 | NULL | Chi | 2000-09-01 | NULL | false |

The table contains several different SQL types:

- BIGINT: identifier.
- VARCHAR: string.
- DATE: calendar date.
- NUMERIC: exact decimal number.
- BOOLEAN: true/false.
- TIMESTAMPTZ: point in time with time-zone semantics.

Email, birth date, and credit limit can be NULL according to the schema. The application must bind the right types and preserve the meaning of missing data.

## 3. PreparedStatement and Placeholders

`PreparedStatement` is the JDBC API used to execute parameterized statements.

```java
String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE customer_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 2L);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(
                rs.getLong("customer_id") + " " +
                rs.getString("full_name")
            );
        }
    }
}
```

### 3.1. Parameter Positions Start at 1

In JDBC, the first placeholder is index 1, and the second placeholder is index 2. This is a JDBC index, not a 0-based Java array index.

```java
String sql = """
    SELECT customer_id
    FROM app.customers
    WHERE full_name = ?
      AND is_active = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "An");
    ps.setBoolean(2, true);

    try (ResultSet rs = ps.executeQuery()) {
        // Read results
    }
}
```

If assigned in the wrong order, the SQL might still execute yet search for the wrong data or throw a type-conversion error.

### 3.2. Each Question Mark Is a Separate Parameter

```sql
SELECT *
FROM app.customers
WHERE full_name = ?
  AND email = ?;
```

The application must bind both positions. JDBC does not automatically infer Java variable names like `name` or `email`.

### 3.3. Do Not Wrap Placeholders in Quotes

Correct:

```sql
WHERE email = ?
```

Wrong:

```sql
WHERE email = '?'
```

In the wrong form, the question mark sits inside a string literal and the database treats it as a literal question mark character, not a parameter.

### 3.4. Placeholders Are Not String Concatenation

When binding the string `O'Connor`, the driver sends the exact value including the apostrophe. There is no need to manually replace single quotes with doubled quotes to prevent SQL injection when using `PreparedStatement`.

Escaping may still be needed for `LIKE` search semantics or specific data formats; that is separate from separating data from SQL syntax.

## 4. Choosing the JDBC Setter Matching the SQL Type

Choose the setter corresponding to the column's data type and the value's semantics.

| Common SQL type | Appropriate Java type | Commonly used setter |
| --- | --- | --- |
| SMALLINT | short / Short | setShort |
| INTEGER | int / Integer | setInt |
| BIGINT | long / Long | setLong |
| NUMERIC / DECIMAL | BigDecimal | setBigDecimal |
| REAL | float / Float | setFloat |
| DOUBLE PRECISION | double / Double | setDouble |
| VARCHAR / TEXT | String | setString |
| BOOLEAN | boolean / Boolean | setBoolean |
| DATE | LocalDate or java.sql.Date | setObject or setDate |
| TIME | LocalTime or java.sql.Time | setObject or setTime |
| TIMESTAMP | LocalDateTime or Timestamp | setObject or setTimestamp |
| TIMESTAMP WITH TIME ZONE | OffsetDateTime depending on driver | setObject |
| BINARY / VARBINARY | byte[] | setBytes |
| BLOB | InputStream | setBinaryStream |
| CLOB | Reader | setCharacterStream |

### 4.1. Types Must Also Match Semantics

A `price NUMERIC(14,2)` column should receive a `BigDecimal`, not a formatted display string like `"5.000.000 đ"`.

A `birth_date DATE` column should receive a `LocalDate`, not a locale-dependent string like `"12/04/1995"`.

A `customer_id BIGINT` column should receive a `long`/`Long`, not a value concatenated into SQL as text.

### 4.2. Avoid Relying on Implicit Conversion

For example:

```java
ps.setString(1, "5000000");
```

for a `NUMERIC` column might be converted by a DBMS/driver, but it should not be treated as a good contract. Implicit conversion can fail on invalid strings, vary across DBMSs, affect index usage, or make execution plans unpredictable.

**Bind values using the true type of the data.**

## 5. NUMERIC/DECIMAL: Use BigDecimal for Money

Java `double` represents binary floating-point numbers. Many decimal numbers cannot be represented exactly in binary.

```java
double price = 0.1 + 0.2;
System.out.println(price);
```

This can print a value near `0.30000000000000004`, not the exact decimal `0.30`.

For monetary amounts, use `BigDecimal`:

```java
BigDecimal price = new BigDecimal("1250000.50");

String sql = """
    INSERT INTO app.invoice_lines(amount)
    VALUES (?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, price);
    ps.executeUpdate();
}
```

### 5.1. Construct BigDecimal from String

Prefer:

```java
BigDecimal amount = new BigDecimal("0.10");
```

Avoid:

```java
BigDecimal amount = new BigDecimal(0.10);
```

The `double` constructor passes `double`'s binary representation error directly into `BigDecimal`.

### 5.2. Control Scale and Rounding

If the database uses `NUMERIC(14,2)`, the application can enforce scale:

```java
BigDecimal amount =
    new BigDecimal("1250.5")
        .setScale(2, RoundingMode.HALF_UP);

ps.setBigDecimal(1, amount);
```

The rounding policy must come from business rules. Do not arbitrarily choose `HALF_UP` if accounting rules require another mode.

### 5.3. Comparing BigDecimal

`BigDecimal.equals` compares both value and scale:

```java
new BigDecimal("1.0").equals(new BigDecimal("1.00"))
```

returns `false`, whereas `compareTo` returns `0`.

When testing numeric equality, consider `compareTo`:

```java
if (amount.compareTo(new BigDecimal("1.00")) == 0) {
    // Same numeric value
}
```

### 5.4. Reading Back with getBigDecimal

```java
BigDecimal creditLimit =
    rs.getBigDecimal("credit_limit");
```

If the SQL column is NULL, `getBigDecimal` returns Java `null`. Do not automatically replace NULL with `0` unless the business domain explicitly defines the two states as equivalent.

## 6. Strings, UUIDs, and Enum Types

### 6.1. VARCHAR/TEXT

```java
ps.setString(1, "an@example.invalid");
```

If the parameter is `null`, use `setNull` or `setObject` with an explicit SQL type rather than substituting a fake string `"NULL"`.

### 6.2. UUID

Java provides `java.util.UUID`:

```java
UUID customerId = UUID.fromString(
    "7c8f3a6a-4f6d-4a23-a4cb-4d7e8a9b1001"
);

ps.setObject(1, customerId);
```

PostgreSQL JDBC supports `UUID` in the driver. In other DBMSs, UUIDs may be stored as binary, character, or a dedicated native type. Check your driver's mapping.

### 6.3. Java Enums

You can bind the enum name:

```java
enum OrderStatus {
    NEW, PAID, CANCELLED
}

OrderStatus status = OrderStatus.PAID;
ps.setString(1, status.name());
```

This works well when the SQL column is `VARCHAR` with a matching vocabulary. If the DBMS uses a native enum or custom type, driver-specific mapping/binding may be required.

Do not rely on `toString` as a persistence contract if that method can be overridden and alter its output.

### 6.4. Distinguish Codes from Numbers

Postal codes, display account numbers, and product codes may contain leading zeros or letters. Even when consisting solely of digits, they may still be identifier strings rather than numbers for arithmetic.

## 7. Boolean: false Is Different from NULL

A boolean column can have three logical states if NULL is allowed:

| Value | Example meaning |
| --- | --- |
| TRUE | Active |
| FALSE | Disabled |
| NULL | Unspecified / not entered |

Binding boolean:

```java
ps.setBoolean(1, true);
```

Binding NULL:

```java
ps.setNull(1, Types.BOOLEAN);
```

Do not use `setString(1, "false")` if the SQL column is `BOOLEAN`, unless there is a documented type-conversion requirement.

### 7.1. Nullable Boolean and Checkboxes

A UI checkbox usually only has `true`/`false`. If the database also has a `NULL` state, the UI must decide whether `NULL` displays as unset, provides an "unspecified" option, or omits updating the field when the user does not touch it.

Do not silently turn `NULL` into `false` without confirming the business rule.

## 8. DATE, TIME, and TIMESTAMP: Choosing the Right Java Type

Calendar dates and points in time are not the same.

| SQL | Meaning | Usually suitable Java type |
| --- | --- | --- |
| DATE | Calendar date, no time | LocalDate |
| TIME | Time of day, no date | LocalTime |
| TIMESTAMP WITHOUT TIME ZONE | Local date-time with no time zone attached | LocalDateTime |
| TIMESTAMP WITH TIME ZONE | Point in time per DBMS rules | OffsetDateTime/Instant depending on driver |

### 8.1. Bind DATE with LocalDate

```java
LocalDate birthDate = LocalDate.of(1995, 4, 12);

String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE birth_date = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setObject(1, birthDate);

    try (ResultSet rs = ps.executeQuery()) {
        // Read results
    }
}
```

JDBC 4.2 supports mapping common `java.time` types via `setObject`/`getObject` when implemented by a compliant driver.

### 8.2. Do Not Bind Dates Using Display Formats

Avoid:

```java
ps.setString(1, "12/04/1995");
```

This string can be interpreted as April 12 or December 4 depending on format/locale. Using `LocalDate` avoids that ambiguity.

### 8.3. TIMESTAMP WITHOUT TIME ZONE

If the column is a timestamp without time zone:

```java
LocalDateTime localDateTime =
    LocalDateTime.of(2026, 11, 14, 9, 30);

ps.setObject(1, localDateTime);
```

Do not attach UTC to a local value unless the business domain specifies it.

### 8.4. TIMESTAMPTZ and OffsetDateTime

With PostgreSQL `TIMESTAMPTZ`:

```java
OffsetDateTime eventTime =
    OffsetDateTime.parse("2026-11-14T09:30:00+07:00");

ps.setObject(1, eventTime);
```

PostgreSQL stores the point in time with instant semantics; display depends on the session's `TimeZone`. The original offset is not necessarily preserved as a separate attribute of the stored value.

### 8.5. Instant May Require Explicit Driver Mapping

`Instant` represents a UTC point in time. Some drivers support it directly; in other cases, convert it to a UTC `OffsetDateTime`:

```java
OffsetDateTime utc =
    instant.atOffset(ZoneOffset.UTC);

ps.setObject(1, utc);
```

Check your actual JDBC driver version. Never assume every driver supports every `java.time` type identically.

### 8.6. Avoid Depending on the JVM's Default Time Zone

When using `java.sql.Timestamp`/`Calendar` or legacy mappings, the JVM default time zone and DB session time zone can affect conversions.

Establish clear policies for storage time zone, display time zone, day boundaries, DST where applicable, and time-based comparisons/pagination.

## 9. Binary, BLOB, and Large Data

For a PostgreSQL `BYTEA` column or equivalent binary type:

```java
byte[] content = Files.readAllBytes(path);

try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO app.attachments(file_data) VALUES (?)")) {
    ps.setBytes(1, content);
    ps.executeUpdate();
}
```

For large files, you do not have to load the entire file into RAM:

```java
try (InputStream input = Files.newInputStream(path);
     PreparedStatement ps = connection.prepareStatement(
         "INSERT INTO app.attachments(file_data) VALUES (?)")) {

    ps.setBinaryStream(1, input);
    ps.executeUpdate();
}
```

JDBC has overloads accepting stream length; streaming behavior and how drivers transfer data can vary. For large files, check driver docs, packet limits, timeouts, and transactions.

If the data is binary, use an appropriate binary type. Converting to Base64 and storing in `VARCHAR` increases storage size and encode/decode overhead. Log size, content type, or an appropriate hash—never print raw file contents or tokens to logs.

## 10. SQL NULL and Java null Are Two Different Layers

In Java:

```java
String email = null;
```

In SQL, `NULL` represents an unknown/absent value under SQL semantics.

When binding:

```java
ps.setNull(1, Types.VARCHAR);
```

the application asks the database to receive an SQL `NULL` typed as `VARCHAR`.

This is not the same as:

```java
ps.setString(1, "NULL");
```

which sends the four characters `N U L L` as a string.

### 10.1. NULL Is Not an Empty String

| Java input | Expected SQL value |
| --- | --- |
| null via setNull | SQL NULL |
| "" via setString | Empty string |
| " " via setString | Single space |
| "NULL" via setString | Literal string NULL |

Oracle has a special rule: zero-length character strings in SQL are generally treated as `NULL` for character types. This is an important difference when writing multi-DBMS applications.

### 10.2. NULL Is Not Zero

```text
NULL  -- unknown / no value
0     -- numeric value equal to zero
```

If `credit_limit` is `NULL`, that does not automatically mean the customer was granted a limit of `0`.

### 10.3. NULL Is Not false

```text
FALSE -- determined to be false
NULL  -- unknown
```

The application must preserve that distinction when mapping to nullable `Boolean`.

## 11. Binding NULL with the Right Type Using setNull

This is critical whenever a Java parameter can be `null`.

Example finding a customer by email:

```java
String email = null;

String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE email = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    if (email == null) {
        ps.setNull(1, Types.VARCHAR);
    } else {
        ps.setString(1, email);
    }

    try (ResultSet rs = ps.executeQuery()) {
        // When email is null, email = NULL matches no rows.
    }
}
```

### 11.1. Why Does setNull Need an SQL Type?

JDBC needs to know which SQL type the `NULL` parameter represents. A Java `null` carries no runtime type information.

Syntax:

```java
ps.setNull(parameterIndex, sqlType);
```

Examples:

```java
ps.setNull(1, Types.VARCHAR);
ps.setNull(2, Types.BIGINT);
ps.setNull(3, Types.NUMERIC);
ps.setNull(4, Types.DATE);
ps.setNull(5, Types.BOOLEAN);
```

### 11.2. Using setObject with a Target Type

You can use:

```java
ps.setObject(1, null, Types.VARCHAR);
```

or another specific type when supported by the driver. For code needing broad cross-driver compatibility, `setNull(index, Types.X)` usually expresses intent clearly.

### 11.3. Avoid Using Types.NULL Everywhere

`Types.NULL` is a generic type. Drivers/DBMSs may need a specific type to resolve overloads, casts, or parameter types.

Prefer `setNull(1, Types.BIGINT)` if the column is actually `BIGINT`.

### 11.4. Do Not Bind the String "null"

```java
ps.setString(1, "null");
```

is not equivalent to SQL `NULL`. It is a four-character string.

## 12. setObject: Flexible, but Needs a Target Type

`setObject` supports passing many kinds of values:

```java
ps.setObject(1, localDate);
ps.setObject(2, offsetDateTime);
ps.setObject(3, uuid);
```

There is an overload that specifies the SQL type:

```java
ps.setObject(1, value, Types.NUMERIC);
```

Advantages include support for modern Java types, explicit target typing, and convenience for generic binding layers.

The risk is that calling `setObject(1, null)` may leave the driver unable to infer the target type or behave inconsistently. For `NULL`, supply an explicit type.

Avoid generic binders based purely on `toString`:

```java
ps.setString(index, value == null ? null : value.toString());
```

This turns `BigDecimal`, `LocalDate`, `UUID`, and `Boolean` into strings, and binary data cannot be represented properly this way at all. A generic binder must dispatch intentionally by type or use a mapping framework with a clear contract.

## 13. SQL NULL and Three-Valued Logic

SQL does not have only `TRUE` and `FALSE`. With `NULL`, many expressions evaluate to `UNKNOWN`.

| Expression | Result |
| --- | --- |
| 5 = 5 | TRUE |
| 5 = 8 | FALSE |
| 5 = NULL | UNKNOWN |
| NULL = NULL | UNKNOWN |
| NULL <> 5 | UNKNOWN |
| NULL IS NULL | TRUE |

### 13.1. WHERE Only Keeps Rows Where the Condition Is TRUE

```sql
SELECT customer_id, email
FROM app.customers
WHERE email = NULL;
```

No rows are returned. The condition is not `TRUE`—it is `UNKNOWN` for both NULL and non-NULL emails.

### 13.2. Use IS NULL

```sql
SELECT customer_id, full_name
FROM app.customers
WHERE email IS NULL;
```

Result: customer Chi.

### 13.3. Use IS NOT NULL

```sql
SELECT customer_id, full_name
FROM app.customers
WHERE email IS NOT NULL;
```

Result: An and Bình.

If the `email` parameter is `null` and the query uses `WHERE email = ?`, `setNull` makes the condition `UNKNOWN`. To find NULL rows, the SQL must express `IS NULL`.

## 14. IS NULL, IS NOT DISTINCT FROM, and Null-Safe Equality

### 14.1. Standard Equality Comparison

`WHERE email = ?` performs standard equality comparison. If the parameter is `NULL`, no rows match this way.

### 14.2. PostgreSQL: IS NOT DISTINCT FROM

If two values should be considered equal even when both are `NULL`, PostgreSQL supports:

```sql
SELECT customer_id
FROM app.customers
WHERE email IS NOT DISTINCT FROM ?;
```

Binding An's email returns An; binding `NULL` returns Chi. `IS NOT DISTINCT FROM` is a null-safe equality comparison.

### 14.3. PostgreSQL: IS DISTINCT FROM

```sql
WHERE email IS DISTINCT FROM ?
```

returns `TRUE` when the two values differ, treating `NULL` under null-safe rules.

### 14.4. MySQL: The <=> Operator

MySQL provides the null-safe equality operator:

```sql
WHERE email <=> ?
```

### 14.5. SQL Server and Other DBMSs

SQL Server commonly writes the condition explicitly:

```sql
WHERE
    email = @email
    OR (email IS NULL AND @email IS NULL)
```

SQLite supports null-safe comparisons depending on syntax/version, where `IS` has special semantics compared to `=`. Oracle typically uses `IS NULL` and explicit logical conditions.

Do not copy one DBMS's null-safe operator to another DBMS without checking the dialect.

### 14.6. Portable Form with Two Placeholders

```sql
WHERE email = ?
   OR (email IS NULL AND ? IS NULL)
```

JDBC must bind the same value to both positions:

```java
if (email == null) {
    ps.setNull(1, Types.VARCHAR);
    ps.setNull(2, Types.VARCHAR);
} else {
    ps.setString(1, email);
    ps.setString(2, email);
}
```

For parameters with ambiguous types, some DBMSs require explicit casts. This pattern can also affect index usage; if performance matters, inspect the plan or use native syntax where appropriate.

## 15. NULL in AND, OR, and NOT

| A | B | A AND B | A OR B |
| --- | --- | --- | --- |
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

`NOT UNKNOWN` remains `UNKNOWN`.

A common trap:

```sql
SELECT *
FROM app.customers
WHERE customer_id NOT IN (1, NULL);
```

For any `customer_id` not equal to `1`, comparison against `NULL` remains `UNKNOWN`; the entire condition can fail to evaluate to `TRUE`. To exclude specific IDs, keep `NULL` out of the list unless the exact semantics are intended.

`NOT EXISTS` usually expresses "no matching record" more cleanly and avoids `NOT IN` pitfalls when subqueries return `NULL`:

```sql
SELECT c.customer_id
FROM app.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

## 16. NULL in INSERT: Not the Same as Omitting a Column to Use DEFAULT

```sql
CREATE TABLE app.jobs (
    job_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    job_name TEXT NOT NULL,
    priority INTEGER NOT NULL DEFAULT 5,
    note TEXT
);
```

Omitting the `priority` column:

```sql
INSERT INTO app.jobs(job_name)
VALUES ('daily-report');
```

The database uses `DEFAULT 5`.

Using the `DEFAULT` keyword explicitly:

```sql
INSERT INTO app.jobs(job_name, priority)
VALUES ('weekly-report', DEFAULT);
```

Binding `NULL` into `priority`:

```java
String sql = """
    INSERT INTO app.jobs(job_name, priority)
    VALUES (?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "monthly-report");
    ps.setNull(2, Types.INTEGER);
    ps.executeUpdate();
}
```

In the schema above, this operation violates `NOT NULL`. The database **does not automatically fall back to DEFAULT 5** just because the parameter was bound as `NULL`.

| SQL/Java | Meaning |
| --- | --- |
| Omit column from INSERT | Database applies default if defined |
| Use SQL DEFAULT keyword | Instructs database to use default |
| Bind SQL NULL | Writes NULL; rejected if NOT NULL |

## 17. Optional Filters: Does NULL Mean "No Filter" or "Find NULL"?

A customer search API might accept an optional email parameter. There are two different contracts:

- Contract A: if email is omitted or `null`, skip the email filter.
- Contract B: `null` email means find rows where `email` is SQL `NULL`.

These two meanings cannot be conflated if the application needs to distinguish them.

### 17.1. Contract A: null Means Skip Filter

One SQL form:

```sql
SELECT customer_id, full_name
FROM app.customers
WHERE (? IS NULL OR email = ?);
```

If `NULL` is bound to both positions, the first branch is `TRUE`, so no email filter is applied. If an email string is bound, the first branch is `FALSE` and the second branch performs the comparison.

With PostgreSQL, explicitly casting the first placeholder may be necessary:

```sql
WHERE (CAST(? AS VARCHAR) IS NULL OR email = CAST(? AS VARCHAR))
```

Java:

```java
if (email == null) {
    ps.setNull(1, Types.VARCHAR);
    ps.setNull(2, Types.VARCHAR);
} else {
    ps.setString(1, email);
    ps.setString(2, email);
}
```

### 17.2. Contract B: null Means Find SQL NULL

Use an explicit predicate:

```sql
SELECT customer_id, full_name
FROM app.customers
WHERE email IS NULL;
```

If email is non-null, use `WHERE email = ?` and bind the value.

### 17.3. Usually Better Approach: Build Predicates Conditionally

When multiple filters are optional, append SQL predicates based on input presence:

```java
StringBuilder sql = new StringBuilder("""
    SELECT customer_id, full_name
    FROM app.customers
    WHERE 1 = 1
    """);

List<Object> values = new ArrayList<>();

if (email != null) {
    sql.append(" AND email = ?");
    values.add(email);
}

if (active != null) {
    sql.append(" AND is_active = ?");
    values.add(active);
}

try (PreparedStatement ps =
         connection.prepareStatement(sql.toString())) {

    for (int i = 0; i < values.size(); i++) {
        Object value = values.get(i);

        if (value instanceof String s) {
            ps.setString(i + 1, s);
        } else if (value instanceof Boolean b) {
            ps.setBoolean(i + 1, b);
        }
    }

    try (ResultSet rs = ps.executeQuery()) {
        // Map results
    }
}
```

This illustration uses a simple `Object` list; production code should have typed binders rather than a short mapping branch for all types.

Dynamic SQL here is not SQL injection because the application only appends fixed SQL clauses written by the developer. Query structure is chosen by code logic; values are still bound.

A single catch-all optional-filter query is not always optimal. `NULL`-parameter predicates or `OR` branches can prevent the optimizer from choosing a good plan for every case. Omitting unneeded predicates is usually easier to optimize.

## 18. COALESCE and NULL

`COALESCE` returns the first non-NULL expression:

```sql
SELECT COALESCE(NULL, 'unknown');
```

Using it for display:

```sql
SELECT
    customer_id,
    COALESCE(email, '(no email)') AS email_display
FROM app.customers;
```

Do not use `COALESCE` to automatically build an optional filter:

```sql
WHERE email = COALESCE(?, email)
```

When the parameter is `NULL`, the condition becomes `email = email`. For rows where `email` is `NULL`, the expression evaluates to `UNKNOWN`, so those rows are excluded. If the goal is "NULL means no filter," this query fails that intent.

`COALESCE` can also change data semantics:

```sql
SELECT COALESCE(credit_limit, 0)
FROM app.customers;
```

It turns "credit limit unspecified" into "credit limit equals 0" in the output. Only do this when the business domain accepts both states as equivalent in that context.

Applying `COALESCE` to a column inside a predicate can also affect index usage. Measure the query plan or consider an expression index if truly needed.

## 19. PostgreSQL: NULL Parameters May Require Explicit Casts

A PostgreSQL statement:

```sql
SELECT ?;
```

may lack enough context to infer the placeholder's data type, especially when the parameter has no column context or is bound as `NULL`. This can trigger an indeterminate parameter type error, such as SQLSTATE `42P18` in relevant situations.

Cast the placeholder:

```sql
SELECT CAST(? AS INTEGER);
```

or PostgreSQL syntax:

```sql
SELECT ?::integer;
```

Comparing against a typed column usually provides type inference:

```sql
SELECT customer_id
FROM app.customers
WHERE customer_id = ?;
```

The `BIGINT` column provides type context for the comparison, though the application should still bind `BIGINT` properly via `setLong` or `setNull(..., Types.BIGINT)`.

For an optional predicate:

```sql
WHERE (? IS NULL OR customer_id = ?)
```

the first placeholder appears only inside `IS NULL` and may lack type context. Use:

```sql
WHERE (CAST(? AS BIGINT) IS NULL
       OR customer_id = CAST(? AS BIGINT))
```

and bind `BIGINT` at both positions.

An SQL statement running in `psql` with literals does not prove that the same query with JDBC placeholders will infer types identically. When an error occurs only with `NULL`, check placeholder types, setters, and driver version.

## 20. IN Clauses with Parameter Lists

`PreparedStatement` does not expand a single placeholder into multiple elements.

Wrong:

```java
String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE customer_id IN (?)
    """;

ps.setString(1, "1,2,3");
```

This binds a single string value `"1,2,3"`, not three numeric IDs.

### 20.1. Generate the Right Number of Placeholders

```java
List<Long> ids = List.of(1L, 2L, 3L);

String placeholders = String.join(
    ",",
    Collections.nCopies(ids.size(), "?")
);

String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE customer_id IN (%s)
    """.formatted(placeholders);

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (int i = 0; i < ids.size(); i++) {
        ps.setLong(i + 1, ids.get(i));
    }

    try (ResultSet rs = ps.executeQuery()) {
        // Read results
    }
}
```

The ID list only determines the number of question marks; each value is still bound via `setLong`.

### 20.2. Handling Empty Lists

If `ids` is empty, the code above produces `WHERE customer_id IN ()`, which is non-portable syntax and can fail.

Define the contract:

- Empty list means no results: return an empty list before querying or use an always-false condition.
- Empty list means no filter applied: omit the predicate.
- Do not guess between the two if the API has not defined it.

### 20.3. NULL Elements and Large Lists

If the list contains `NULL`, `IN`/`NOT IN` are subject to three-valued logic. Validate and strip `NULL` from the list if it is not part of the query semantics.

Large numbers of placeholders can hit driver/DBMS limits or produce huge SQL strings. Alternatives depending on DBMS include temporary tables, table-valued parameters (SQL Server), array parameters/`unnest` (PostgreSQL), staging tables, or bulk loads.

## 21. PostgreSQL Array Parameters

PostgreSQL JDBC supports binding arrays through the corresponding driver/JDBC APIs.

```java
Long[] ids = {1L, 2L, 3L};

String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE customer_id = ANY (?::bigint[])
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    Array sqlArray = connection.createArrayOf("int8", ids);

    try {
        ps.setArray(1, sqlArray);

        try (ResultSet rs = ps.executeQuery()) {
            // Read results
        }
    } finally {
        sqlArray.free();
    }
}
```

If the array contains `NULL`, the logical result of `= ANY(array)` can be `UNKNOWN` when no element matches yet `NULL` is present in the array. Validate lists according to contract.

An array parameter is a way to pass a set of values into a query; it does not create foreign keys or durable relational tables. `createArrayOf` and `ANY` syntax depend on driver/DBMS support.

## 22. LIKE: Binding Safely Still Leaves Wildcards Active

Parameter binding prevents injection:

```java
String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE full_name LIKE ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "%An%");
    try (ResultSet rs = ps.executeQuery()) {
        // Read results
    }
}
```

However, `%` and `_` are still `LIKE` wildcards:

- `%`: matches any sequence of characters, including empty.
- `_`: matches a single character.

If the input is a literal search term, a user entering `50%` can unintentionally introduce a wildcard.

### 22.1. Escaping Wildcards for Literal Searches

One SQL pattern:

```sql
SELECT customer_id, full_name
FROM app.customers
WHERE full_name LIKE ? ESCAPE '!';
```

The application escapes `!`, `%`, and `_` in the input before wrapping with leading/trailing wildcards:

```java
static String escapeLike(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

String pattern = "%" + escapeLike(userInput) + "%";
ps.setString(1, pattern);
```

The escape character must match the `ESCAPE` clause and DBMS syntax.

Binding prevents injection but does not disable wildcards. If the API requires literal matching, handle wildcards separately. `LIKE '%term%'` generally cannot leverage standard B-tree prefix indexes; DBMSs provide extensions or specialized search mechanisms.

## 23. Never Bind Table Names, Column Names, or SQL Keywords

Placeholders represent values, not syntax.

Wrong:

```java
String sql = "SELECT * FROM ? WHERE customer_id = ?";
ps.setString(1, "app.customers");
ps.setLong(2, 1L);
```

A question mark cannot become a table name.

Similarly, you cannot directly bind column names in `ORDER BY`, `ASC`/`DESC`, schema names, table names, operators, function names, or arbitrary `WHERE` fragments.

### 23.1. Use a Whitelist for Dynamic Identifiers

```java
enum CustomerSort {
    NAME,
    CREATED_AT
}

String sortColumn = switch (sort) {
    case NAME -> "full_name";
    case CREATED_AT -> "created_at";
};

String direction = ascending ? "ASC" : "DESC";

String sql = """
    SELECT customer_id, full_name, created_at
    FROM app.customers
    ORDER BY %s %s
    """.formatted(sortColumn, direction);
```

`sortColumn` and `direction` come exclusively from fixed code-defined sets, never verbatim from the request. Filter values are still bound via placeholders.

Do not use simple regexes to "sanitize SQL" from users. For dynamic identifiers, use explicit whitelists/metadata and DBMS-compliant identifier quoting when genuinely needed.

## 24. PreparedStatement: Lifecycle and Reuse

A `PreparedStatement` is tied to a `Connection` and a prepared SQL statement.

```java
String sql = """
    UPDATE app.customers
    SET is_active = ?
    WHERE customer_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBoolean(1, false);
    ps.setLong(2, 3L);

    int changed = ps.executeUpdate();
}
```

Typically:

- `executeQuery()` is used for statements returning a result set, such as `SELECT`.
- `executeUpdate()` is used for `INSERT`/`UPDATE`/`DELETE` and some DDL; returns affected row count per API.
- `execute()` is used when results may vary.

### 24.1. Reusing a Statement Requires Rebinding All Positions

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT customer_id FROM app.customers WHERE email = ?")) {

    ps.setString(1, "an@example.invalid");
    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }

    ps.setString(1, "binh@example.invalid");
    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
```

Never assume an unbound parameter on the second execution resets to `NULL` or a default. Bind every required position before each execution.

`clearParameters` can clear previously bound values, but it does not replace binding every parameter before each run. Never share a single statement casually across threads; JDBC `Connection`/`Statement` objects are generally not designed for concurrent sharing.

## 25. Batch Binding: Multiple Rows, One SQL Statement

```java
String sql = """
    INSERT INTO app.customers(
        email, full_name, birth_date, credit_limit, is_active
    )
    VALUES (?, ?, ?, ?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "mai@example.invalid");
    ps.setString(2, "Mai");
    ps.setObject(3, LocalDate.of(1998, 2, 10));
    ps.setBigDecimal(4, new BigDecimal("3000000.00"));
    ps.setBoolean(5, true);
    ps.addBatch();

    ps.setNull(1, Types.VARCHAR);
    ps.setString(2, "Nam");
    ps.setNull(3, Types.DATE);
    ps.setNull(4, Types.NUMERIC);
    ps.setBoolean(5, false);
    ps.addBatch();

    int[] counts = ps.executeBatch();
}
```

Each row can carry different values, though the SQL column types must be compatible. The second row still needs `setNull` with `Types.DATE` and `Types.NUMERIC` for the two nullable columns.

### 25.1. Batches Do Not Define Transactions Automatically

If the entire batch should succeed or roll back together, manage the transaction explicitly:

```java
connection.setAutoCommit(false);

try {
    // Bind and addBatch multiple rows
    ps.executeBatch();
    connection.commit();
} catch (SQLException ex) {
    connection.rollback();
    throw ex;
} finally {
    connection.setAutoCommit(true);
}
```

Production patterns must restore connection state per pool expectations and handle commit/rollback errors carefully. Do not toggle auto-commit manually on a connection whose transaction is managed by a framework.

Drivers can return `SUCCESS_NO_INFO` or `EXECUTE_FAILED` in the result array. Never assume every element is an exact positive row count.

## 26. Transactions and NULL: Unknown Value Is Not a Connection Failure

When updating an optional field, distinguish:

- Field omitted from request: leave unchanged.
- Field present with `null`: clear existing value if the API defines it that way.
- Field present with a number: update to the new number.

If a DTO only has `BigDecimal creditLimit`, Java `null` may represent both "omitted" and "clear." Two distinct meanings are collapsed into one.

### 26.1. PATCH Models Need Separate Presence Representation

```java
record PatchField<T>(boolean present, T value) {}
```

- `present=false`: do not change.
- `present=true, value=null`: set SQL `NULL`.
- `present=true, value=5000000`: update number.

DTO/JSON deserialization must distinguish between an absent key and a key whose value is JSON `null`.

### 26.2. Corresponding SQL

If the field is omitted, omit that column from `UPDATE`. If the field is provided, use:

```sql
UPDATE app.customers
SET credit_limit = ?
WHERE customer_id = ?;
```

and bind `setNull(1, Types.NUMERIC)` when the contract requires clearing the credit limit.

Avoid using:

```sql
SET credit_limit = COALESCE(?, credit_limit)
```

if `NULL` means clear, because a `NULL` parameter keeps the old value. If the API needs both "skip" and "set NULL," add a presence flag or use a different query structure.

## 27. Reading NULL from ResultSet Properly

JDBC has a trap with primitive getters:

```java
int value = rs.getInt("some_nullable_integer");
```

If the SQL column is `NULL`, `getInt` returns `0`. You must call `wasNull` immediately after the getter to know whether the value was SQL `NULL`.

```java
int value = rs.getInt("priority");
Integer priority = rs.wasNull() ? null : value;
```

`wasNull` applies to the most recently read column value; calling it after another getter checks that other column instead.

### 27.1. Use getObject with Wrapper Types

```java
Integer priority =
    rs.getObject("priority", Integer.class);
```

With drivers supporting the corresponding JDBC mapping, `null` is returned directly into the wrapper.

Other getters:

- `getLong` returns `0` on SQL `NULL`; use `wasNull` or `Long`.
- `getBoolean` returns `false` on SQL `NULL`; use `wasNull` or `Boolean`.
- `getBigDecimal` returns `null` on SQL `NULL`.
- `getString` returns `null` on SQL `NULL`.
- `getDate`/`getTimestamp` can return `null`.

Java `int`, `long`, and `boolean` cannot hold `null`. If SQL data is nullable, consider wrappers, `Optional` at the API/domain boundary where appropriate, or a state type with explicit presence if missing vs. `null` must be distinguished.

## 28. getObject and Java Time Types

JDBC 4.2 supports typed retrieval in many drivers:

```java
LocalDate birthDate =
    rs.getObject("birth_date", LocalDate.class);

OffsetDateTime createdAt =
    rs.getObject("created_at", OffsetDateTime.class);
```

If the SQL column is `NULL`, the typed object result can be `null`.

Not every driver/version supports the exact same mappings for all `java.time`, enum, UUID, JSON, or custom types. If an older driver lacks support, you may need to upgrade the driver, use appropriate legacy mappings, or convert explicitly in the repository layer.

Do not use `getString` for everything. Fetching dates/times as strings and parsing them can break due to formatting, time zone, and locale differences.

## 29. CallableStatement: Binding IN, OUT, and NULL

Stored procedures/functions may require IN/OUT parameters.

Example procedure in PostgreSQL syntax:

```sql
CREATE PROCEDURE app.find_customer_name(
    IN p_customer_id BIGINT,
    INOUT p_name TEXT
)
LANGUAGE plpgsql
AS $$
BEGIN
    SELECT full_name
    INTO p_name
    FROM app.customers
    WHERE customer_id = p_customer_id;
END;
$$;
```

How JDBC calls it depends on the driver and how the DBMS models procedures. General JDBC example for a procedure with OUT:

```java
try (CallableStatement cs =
         connection.prepareCall("{ call app.some_procedure(?, ?) }")) {

    cs.setLong(1, 1L);
    cs.registerOutParameter(2, Types.VARCHAR);
    cs.execute();

    String result = cs.getString(2);
}
```

`NULL` IN parameters use `setNull(index, Types.X)`. OUT parameters require `registerOutParameter` with the SQL type expected by the driver. If output is nullable, getters may return Java `null`; for primitive getters, `wasNull` must still be checked.

PostgreSQL functions and procedures have different call syntax; MySQL uses `CALL` and `OUT`/`INOUT` parameters; SQL Server uses `EXEC`/`EXECUTE` and `OUTPUT`; Oracle uses PL/SQL blocks/callable syntax; SQLite has no core stored procedures under this model.

## 30. Binding JSON and DBMS-Specific Types

A PostgreSQL `JSONB` column may require specific binding.

With PostgreSQL JDBC, one driver-specific way:

```java
PGobject json = new PGobject();
json.setType("jsonb");
json.setValue("""
    {"theme":"dark","page_size":20}
    """);

try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO app.user_preferences(user_id, settings) VALUES (?, ?)")) {
    ps.setLong(1, 10L);
    ps.setObject(2, json);
    ps.executeUpdate();
}
```

A `JSONB` column is not `VARCHAR`. A driver/DBMS may not implicitly cast a `VARCHAR` parameter to `JSONB` as desired. Use the proper object type or an explicit dialect cast.

`PGobject` is part of the PostgreSQL JDBC driver API. MySQL, SQL Server, and Oracle have their own mappings. JSON must be valid and conform to business schemas; parameter binding prevents injection but does not validate semantic correctness of the JSON.

## 31. NULL with PostgreSQL-Specific Types

Certain types such as `UUID`, `JSONB`, `ARRAY`, `ENUM`, or extension types require specific type mappings.

For instance, when binding SQL `NULL` for `JSONB` with PostgreSQL JDBC, depending on the driver you can use:

```java
ps.setNull(1, Types.OTHER);
```

or a driver-specific type API / SQL cast:

```sql
INSERT INTO app.events(payload)
VALUES (CAST(? AS jsonb));
```

If you bind `NULL` with `Types.VARCHAR`, the driver may send type `VARCHAR`, preventing PostgreSQL from using it as `JSONB` in the expected context.

Use the column's actual target type and driver documentation—do not guess from Java names.

## 32. Parameterization Does Not Replace Business Validation

A statement:

```sql
UPDATE app.customers
SET credit_limit = ?
WHERE customer_id = ?;
```

is safely bound, yet can still receive a negative limit, exceed business caps, reference a non-existent `customer_id`, pass `NULL` against contract, or have an unexpected scale.

Validation should be layered:

- API: validate format, permissions, and input rules.
- Domain/service: enforce business rules.
- Database: `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`.
- Repository: bind proper types and handle SQL exceptions.

Clients can tamper with requests. Database constraints are the final safeguard for invariants that must apply to every write path.

If a Java DTO permits `null` while the database has `NOT NULL`, decide whether `null` is rejected at the API/service layer or mapped to a default/preserved. Do not let unexpected `SQLException`s serve as your sole validation mechanism.

## 33. SQL Injection Can Still Happen Even with PreparedStatement

Correct:

```java
String sql = """
    SELECT customer_id
    FROM app.customers
    WHERE email = ?
    """;
ps.setString(1, email);
```

Wrong:

```java
String sql =
    "SELECT customer_id FROM app.customers " +
    "WHERE email = '" + email + "'";
```

Another mistake:

```java
String sql =
    "SELECT customer_id FROM app.customers " +
    "ORDER BY " + request.getParameter("sort");
```

`PreparedStatement` cannot bind column names in the `ORDER BY` position. If the input is not whitelisted, injection is still possible.

### 33.1. Whitelist for Sorting

```java
String orderBy = switch (sortField) {
    case "name" -> "full_name";
    case "created" -> "created_at";
    default -> throw new IllegalArgumentException(
        "Unsupported sort field"
    );
};

String direction = descending ? "DESC" : "ASC";

String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    ORDER BY %s %s
    """.formatted(orderBy, direction);
```

Identifiers/keywords are picked from a code-controlled list; filter values are still bound separately.

Use prepared statements for all data values. Use whitelists for dynamic query structure. Combine with least privilege on database accounts.

## 34. Parameter Types and Query Performance

Binding the right type does more than prevent data bugs. It can also affect execution plans.

Suppose `customer_id` is `BIGINT`, yet the application binds a string:

```java
ps.setString(1, "123");
```

The DBMS may have to cast in order to compare. Depending on the engine, the direction of conversion can affect index usage, statistics, or plans.

Typed bind:

```java
ps.setLong(1, 123L);
```

makes it clear the parameter is `BIGINT`.

There is no universal rule that every `CAST` disables indexes. Casting a parameter can be optimized differently from casting a column. Inspect the actual query plan and DBMS.

When investigating a slow query, check the actual SQL template, column types and driver-sent parameter types, representative values, execution plan, estimated/actual rows, timing, and I/O.

An SQL statement that runs fast with literals in a console does not necessarily receive the same plan as an application prepared statement.

Some DBMSs cache/reuse plans and optimize for parameter values. If data distribution is skewed, a plan suited for one value may be poor for another. Do not "fix" that by turning all parameters into strings; understand plan caches and DBMS tooling.

## 35. Logging Parameters: Useful, with Security Boundaries

Parameters can contain emails, phone numbers, addresses, tokens, passwords, session IDs, payment details, health data, or binary payloads.

You can log:

- Query name or operation ID.
- SQL template stripped of values.
- Execution duration and affected row count.
- SQLState/vendor code.
- Parameter types and null status when helpful.
- Correlation ID.
- Masked/hashed values if policy allows.

Never log all raw values by default. When reproducing bugs, use synthetic or masked data and restrict log access.

Even `NULL` can leak information. Log whether email is `null` only when compliant with data policy.

## 36. Handling SQLException and Classifying Bind Errors

```java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, customerId);
    ps.setBigDecimal(2, creditLimit);
    ps.executeUpdate();
} catch (SQLException ex) {
    String sqlState = ex.getSQLState();
    int vendorCode = ex.getErrorCode();

    // Log per policy; do not log secrets.
    throw ex;
}
```

`SQLState` is a standard/DBMS error classification code. Useful categories:

| Example class | General meaning |
| --- | --- |
| 22 | Data / data conversion error |
| 23 | Constraint violation |
| 28 | Authorization / authentication error depending on context |
| 42 | Syntax error or access rule/schema error per DBMS |
| 08 | Connection error |
| 40 | Transaction rollback / serialization depending on context |

Specific codes and messages differ across drivers/DBMSs; do not hardcode handling solely on message strings.

Bind-related errors include failing to parse strings as numbers, exceeding precision/scale, binding `NULL` into `NOT NULL`, indeterminate placeholder types, parameters incompatible with column types, or missing privileges.

`BatchUpdateException` can provide update counts and chained `SQLException`s. Depending on the driver, a batch may halt on error or partially continue. Understand transaction/driver behavior before retrying.

Never retry every SQL error: validation/constraint errors will not resolve on retry; serialization/deadlock errors may require retrying the whole transaction; connection errors can leave commit status uncertain; permission errors should not be "fixed" by granting `ALL`.

## 37. Resource Management: Closing Connection, Statement, and ResultSet

Use try-with-resources:

```java
String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE is_active = ?
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {

    ps.setBoolean(1, true);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("customer_id");
            String name = rs.getString("full_name");
        }
    }
}
```

Try-with-resources closes in reverse order: `ResultSet` first, then `PreparedStatement`, then `Connection`.

With a connection pool, `Connection.close` typically returns the connection to the pool rather than closing the physical socket. Never hold a connection longer than the transaction/work requires.

Never share a `PreparedStatement` across threads. A statement holds parameter and cursor state; concurrent sharing can corrupt values, results, and lifecycles.

## 38. Spring JDBC: Named Parameters and SQL Types

Core JDBC uses positional `?` placeholders. Spring `NamedParameterJdbcTemplate` lets you write named parameters:

```java
String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE customer_id = :customerId
    """;

MapSqlParameterSource params =
    new MapSqlParameterSource()
        .addValue("customerId", 2L, Types.BIGINT);

List<CustomerRow> rows =
    namedParameterJdbcTemplate.query(
        sql,
        params,
        (rs, rowNum) -> new CustomerRow(
            rs.getLong("customer_id"),
            rs.getString("full_name")
        )
    );
```

Named parameters improve readability when queries have many parameters and allow specifying an explicit SQL type when the value is `NULL`.

Binding `NULL` with an explicit type:

```java
MapSqlParameterSource params =
    new MapSqlParameterSource()
        .addValue("email", null, Types.VARCHAR);
```

`:customerId` is a framework placeholder. The framework translates it to the corresponding JDBC form before sending to the database; do not pass this syntax verbatim to a raw JDBC driver.

Spring can expand collections in `IN (:ids)` in some APIs. Empty lists still must be handled according to contract.

## 39. Testing Type Binding and NULL

Good tests cover populated, empty, and `NULL` cases.

### 39.1. Test Matrix for Nullable Columns

| Java input | Expected behavior |
| --- | --- |
| "an@example.invalid" | Matches exact email |
| null | Per contract: find NULL or omit filter |
| "" | Empty string if DBMS distinguishes from NULL |
| " " | Single space |
| String with quotes | Remains data, does not alter syntax |
| Unicode string | Stored/compared per encoding/collation |
| Overly long string | Intentionally rejected by validation or constraint |

### 39.2. Numeric Type Tests

- Integers within range.
- Negative numbers when disallowed by column.
- Large numbers exceeding precision.
- More decimal places than schema scale.
- Java `null`.
- Non-numeric strings if API accepts text.

### 39.3. Date/Time Tests

- Valid dates and leap days.
- `NULL`.
- Boundaries near midnight UTC/local.
- Different offsets representing the same instant.
- Changing JVM/session time zones.
- Timestamps across DST transitions if relevant to the domain.

### 39.4. Optional Filter Tests

Separately test omitted fields, fields present with JSON `null`, fields with values, empty strings, and inputs containing wildcards when using `LIKE`.

### 39.5. Test on a Real DBMS or Suitable Testcontainers

Mocking JDBC verifies that code calls setters, but it fails to reproduce type inference, SQL `NULL` semantics, driver mapping, SQL dialect, constraints/transactions, and query plans.

Integration tests with the real DBMS/driver catch critical differences.

## 40. Common Mistakes and Fixes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Using `= NULL` | Treating NULL as a normal comparison value | Use `IS NULL` or null-safe equality |
| Binding Java null with `setString` | Missing explicit SQL type | Use `setNull(index, Types.X)` |
| Sending string `"NULL"` | Confusing literal text with SQL NULL | Bind real SQL NULL |
| Binding money with `double` | Floating-point precision error | Use `BigDecimal` |
| Binding DATE with locale string | Ambiguous format | Use `LocalDate`/`setObject` |
| Using `setString` for BIGINT | Implicit conversion | `setLong`/`setNull` BIGINT |
| Using one `?` for an IN list | A placeholder is one value | Generate multiple placeholders or array/table mechanism |
| `IN ()` on empty list | Empty list not handled | Return empty result or omit filter per contract |
| Using `COALESCE` to skip filter | Fails on NULL column rows | Explicit optional predicate |
| Wrapping LIKE wildcard without escape | `%`/`_` remain wildcards | Use `ESCAPE` when literal match is needed |
| Binding table name with `?` | Placeholders cannot represent identifiers | Whitelist identifiers |
| `getInt` on nullable column | NULL becomes 0 without `wasNull` | Wrapper/`getObject`/`wasNull` |
| Binding NULL JSONB as VARCHAR | Incompatible driver type | `Types.OTHER`/`PGobject`/dialect cast |
| Ignoring time zones | Local time and instant differ | Deliberately choose `LocalDateTime`/`OffsetDateTime`/`Instant` |
| Logging all parameters | Exposes PII/secrets | Mask, redact, log metadata |
| Retrying every SQLException | Permanent errors repeat | Classify `SQLState` and retry conditionally |
| Sharing one statement across threads | Shared parameter/cursor state | Use per-operation/thread statements appropriately |

## 41. Comparing Binding Behavior Across DBMSs

JDBC is a common API, while native types and driver implementations differ.

| Aspect | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| JDBC Placeholder | ? | ? | ? | ? | JDBC driver uses ? |
| BIGINT | BIGINT | BIGINT | BIGINT | Matching numeric mapping per schema | Mapping by affinity/driver |
| Decimal | NUMERIC | DECIMAL | DECIMAL | NUMBER | Numeric affinity/driver |
| Boolean | BOOLEAN | BOOLEAN/equivalent representation per version | BIT | No SQL BOOLEAN column in many traditional versions; varies by version | Integer 0/1 common |
| JSON | JSON/JSONB | JSON | JSON functions; native capabilities vary by version | JSON/text/binary per version | JSON functions; internal JSONB varies by version |
| Null-safe equality | IS NOT DISTINCT FROM | <=> | Explicit predicate | Explicit predicate/own NULL semantics | IS/syntax per version |
| Array binding | Native arrays via driver | Not same PostgreSQL native type | Table-valued parameters via appropriate API | Collection types per driver | Multiple placeholders/temp table |
| Timestamp with zone | TIMESTAMPTZ | Separate type and session behavior | datetimeoffset | TIMESTAMP WITH TIME ZONE | No full native equivalent |
| Driver specifics | OID, PGobject, array, JSONB | JSON and custom type mappings | TVP, UUID/uniqueidentifier, datetimeoffset | NUMBER, DATE/TIMESTAMP, REF CURSOR | Affinity and driver-specific mapping |

Basic Java JDBC syntax is similar; SQL types and how drivers map them are not.

### 41.1. PostgreSQL

Use `setLong` for `BIGINT`, `setBigDecimal` for `NUMERIC`, and `setNull` with specific SQL types. `JSONB`/arrays/enums may need driver-specific APIs. Watch out for untyped `NULL` parameters.

### 41.2. MySQL

Native `JSON` has specific mappings. SQL `NULL` and empty strings follow type/DBMS-specific rules. The `<=>` operator supports null-safe equality. Timestamp/date-time behavior depends on session time zones; check driver and server settings.

### 41.3. SQL Server

`BIT` is commonly used for booleans. `DATETIME2` and `DATETIMEOFFSET` have distinct semantics. Table-valued parameters are useful for large ID sets.

### 41.4. Oracle

`NUMBER` is commonly used for exact numbers. Oracle's `DATE` stores both date and time to the second, unlike PostgreSQL/MySQL `DATE`. Empty strings in character types behave like `NULL` in traditional Oracle SQL. Certain types/collections/`REF CURSOR`s require dedicated JDBC mappings.

### 41.5. SQLite

Type affinity and driver behavior govern mapping. There is no native timestamp type like PostgreSQL's; applications typically pick `TEXT`/`INTEGER`/`REAL` by convention. Standardize date-time formats and time units. Never assume `NULL`/boolean/decimal are stored like a strict server RDBMS.

## 42. Debugging Process When an Application Binds Wrong Types or NULL

When a query runs in an SQL console but fails in Java, proceed in order.

### Step 1 — Confirm the SQL Template

Capture the SQL string with placeholders, without concatenating parameters into the string.

### Step 2 — List Every Position

```sql
UPDATE app.customers
SET credit_limit = ?,
    is_active = ?
WHERE customer_id = ?;
```

| Position | Column | SQL Type | Java Type |
| ---: | --- | --- | --- |
| 1 | credit_limit | NUMERIC(14,2) | BigDecimal |
| 2 | is_active | BOOLEAN | Boolean |
| 3 | customer_id | BIGINT | Long |

### Step 3 — Check Nullability

- Is the column nullable?
- Does the DTO distinguish absent from `null`?
- When `null`, which setter does the code call?
- Is the SQL type passed to `setNull` accurate?

### Step 4 — Check ResultSet Mapping

- Do primitive getters use `wasNull`?
- Do wrappers preserve `null`?
- Does the driver support typed `getObject`?
- Which time zone is used to map timestamp columns?

### Step 5 — Read SQLState and Vendor Code

Do not read only the English message. Record `SQLState`, vendor code, operation statement, and bound parameter types.

### Step 6 — Reproduce with the Real Driver and DBMS

Use the exact same database version, driver, session settings, and query shape. Do not replace `null` with literals in a console and conclude you reproduced the exact case.

### Step 7 — Inspect the Plan When the Issue Is Performance

If the query succeeds without error yet runs slowly, inspect implicit casts, parameter types, selectivity, plan caches, and indexes.

## 43. Practice Exercises with Solutions

These exercises use the `app.customers` table from Section 2 and Java JDBC.

### Exercise 1. Bind customer_id BIGINT

```java
String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE customer_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 2L);
    try (ResultSet rs = ps.executeQuery()) {
        // Read results
    }
}
```

**Answer:** Use `setLong(1, 2L)`; the result is Bình.

### Exercise 2. Bind NUMERIC

```java
String sql = """
    SELECT customer_id, full_name
    FROM app.customers
    WHERE credit_limit >= ?
    """;

ps.setBigDecimal(1, new BigDecimal("3000000.00"));
```

**Answer:** An. Bình has 2,500,000; Chi has `NULL`, making the predicate `UNKNOWN`.

### Exercise 3. Why Not Use double for Money?

**Answer:** Binary floating-point cannot represent all decimal numbers accurately. Use `BigDecimal` with an explicit rounding policy.

### Exercise 4. Bind NULL Email

**Answer:**

```java
ps.setNull(1, Types.VARCHAR);
```

Do not use `setString(1, "NULL")`.

### Exercise 5. How Many Rows Does email = NULL Return?

```sql
SELECT *
FROM app.customers
WHERE email = NULL;
```

**Answer:** 0 rows because the expression evaluates to `UNKNOWN`, not `TRUE`.

### Exercise 6. Find Customers Without Email

```sql
SELECT customer_id, full_name
FROM app.customers
WHERE email IS NULL;
```

**Answer:** Chi.

### Exercise 7. Find Non-NULL Emails

```sql
SELECT customer_id, full_name
FROM app.customers
WHERE email IS NOT NULL;
```

**Answer:** An and Bình.

### Exercise 8. Null-Safe Equality in PostgreSQL

```sql
SELECT customer_id
FROM app.customers
WHERE email IS NOT DISTINCT FROM ?;
```

**Answer:** If `NULL` is bound, returns Chi; if An's email is bound, returns An.

### Exercise 9. MySQL Null-Safe Equality

```sql
WHERE email <=> ?
```

**Answer:** MySQL's `<=>` operator treats two `NULL`s as equal under null-safe comparison.

### Exercise 10. Does Java null Differ from an Empty String?

**Answer:** Yes. Java `null` binds to SQL `NULL`; an empty string is a non-NULL value in DBMSs that distinguish them, though Oracle traditionally treats empty character strings as `NULL`.

### Exercise 11. Reading a Nullable Column with getInt

```java
int value = rs.getInt("some_nullable_integer");
Integer result = rs.wasNull() ? null : value;
```

**Answer:** Or use `getObject(column, Integer.class)` if the driver supports it.

### Exercise 12. Why Is setObject(index, null) Not the Safest Choice?

**Answer:** A `null` value carries no specific Java type. The driver may fail to infer the SQL type; supply `Types.X` or an explicit target type.

### Exercise 13. Bind DATE with LocalDate

```java
ps.setObject(1, LocalDate.of(2000, 9, 1));
```

**Answer:** Appropriate for a `DATE` column under JDBC 4.2 and a supporting driver.

### Exercise 14. Timestamp with Time Zone

**Answer:** For PostgreSQL `TIMESTAMPTZ`, `OffsetDateTime` can be bound per driver support. Align instant semantics and session time zones; never store locale-dependent display strings.

### Exercise 15. IN (?) with Three IDs

**Question:** Does binding the string `"1,2,3"` to a single placeholder equal `IN` with three IDs?

**Answer:** No. That is one string value. Three placeholders or a DBMS-appropriate array/table parameter is required.

### Exercise 16. Empty IN List

**Answer:** Clarify whether an empty list means no results or no filter; never blindly generate `IN ()`.

### Exercise 17. LIKE and Percent Signs

**Question:** Does input `50%` bound via `PreparedStatement` still act as a wildcard?

**Answer:** Yes. Binding prevents injection but does not disable wildcards. Use `ESCAPE` when literal matching is required.

### Exercise 18. Binding ORDER BY Column Names

**Answer:** Value placeholders cannot be used. Use an enum/whitelist of identifiers and select fixed SQL fragments.

### Exercise 19. INSERT with a DEFAULT Column

**Question:** Does binding SQL `NULL` to a column with `DEFAULT 5` automatically store `5`?

**Answer:** No. Omit the column from `INSERT` or use the SQL `DEFAULT` keyword; binding `NULL` explicitly requests writing `NULL`.

### Exercise 20. PATCH: How Do Omitted Fields Differ from Sending null?

**Answer:** The DTO needs separate presence tracking. `present=false` means keep existing; `present=true, value=null` means set SQL `NULL` if allowed by the contract.

### Exercise 21. COALESCE(?, email) When email Is NULL

**Answer:** If the parameter is `NULL`, the predicate `email = email` remains `UNKNOWN` for rows with `NULL` email, so it does not truly drop the filter for all rows.

### Exercise 22. PostgreSQL Indeterminate Parameter Type Error

**Answer:** Inspect placeholder positions, type inference context, setters, and driver. `CAST(? AS BIGINT)` or an explicit target type may be needed when a placeholder lacks context.

### Exercise 23. BigDecimal Scale

**Question:** Is `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` true?

**Answer:** No; `equals` considers scale. `compareTo` returns `0` for numeric equality.

### Exercise 24. Nullable Boolean in ResultSet

**Answer:** `getBoolean` returns `false` if SQL `NULL`; call `wasNull` immediately after the getter or use `getObject(..., Boolean.class)`.

### Exercise 25. Batch with a Null Parameter

**Answer:** Call the appropriate `setNull` with the SQL type for that position before `addBatch`. Never leave stale values from a prior row's binding.

### Exercise 26. Is PreparedStatement Safe When Concatenating ORDER BY Input?

**Answer:** No. Placeholders bind values only; dynamic identifiers still require whitelisting.

### Exercise 27. PostgreSQL JSONB

**Answer:** Use `PGobject` with type `jsonb`, or a cast/driver-supported binding. Never assume `setString` is always interpreted as `JSONB`.

### Exercise 28. SQL NULL vs. JSON null

**Answer:** SQL `NULL` is the state of an SQL column/parameter; JSON `null` is a `null` value inside a JSON document. Check according to your DBMS's JSON types and operators.

### Exercise 29. Why Does a Query Work in Console Yet Fail in JDBC?

**Answer:** Console literals and the parameter protocol can differ in type inference; check setters, `NULL` SQL types, driver/version, and session settings.

### Exercise 30. How Should Parameters Be Logged?

**Answer:** Log query templates, `SQLState`, operation IDs, and necessary types/states; mask PII/tokens/secrets. Never log full sensitive parameter values.

## 44. Checklist Before Binding a Query in an Application

Before calling `executeQuery` or `executeUpdate`, verify:

1. Does the SQL use `PreparedStatement` for all data values?
2. Are JDBC placeholders numbered from 1 in the exact order?
3. Do Java types match SQL types?
4. Does money use `BigDecimal`?
5. Do `DATE`/`TIMESTAMP` have the right date, local time, or instant semantics?
6. Does the driver support mapping special types?
7. Can any parameter be `NULL`?
8. If `NULL`, is `setNull(index, Types.X)` used properly?
9. Does `NULL` mean omit filter, find `NULL`, or clear value?
10. Does the API distinguish omitted fields from `null`?
11. Does SQL use `IS NULL` instead of `= NULL`?
12. Is a DBMS-appropriate null-safe operator used when needed?
13. Can an `IN` list be empty or contain `NULL`?
14. Does `LIKE` require wildcard escaping?
15. Are dynamic identifiers whitelisted?
16. Is `DEFAULT` confused with binding `NULL`?
17. Do nullable `ResultSet` columns use wrappers/`wasNull`?
18. Does batch binding rebind every parameter on each row?
19. Are transactions and retries defined?
20. Do logs avoid PII and secrets?
21. Do integration tests run against the real DBMS and driver?
22. Have query plans been checked when binding types affect performance?

## 45. Summary

Properly typed parameter binding lets applications pass **data values** separately from SQL structure. In JDBC, `PreparedStatement` and setters such as `setLong`, `setBigDecimal`, `setString`, `setObject`, and `setNull` are foundational tools.

Handling `NULL` requires careful attention to semantics:

- Java `null` must be bound to SQL `NULL` using an appropriate setter/SQL type.
- SQL `NULL` is not `0`, an empty string, or Boolean `false`.
- Equality comparisons against `NULL` do not match `NULL` rows; use `IS NULL`.
- When null-safe equality is needed, use the DBMS-appropriate operator or explicit predicate.
- `NULL` in optional filters requires a clear contract: omit filter, find `NULL`, or reset value.
- Omitting a column from `INSERT`/`UPDATE` differs from binding `NULL`; `DEFAULT` does not fire just because a parameter is `NULL`.
- Nullable results must map into Java types that represent `null` or check `wasNull`.
- `PreparedStatement` does not bind identifiers; table/column names and sort directions must come from whitelists.
- Types and `NULL` handling differ across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite; test with the real driver.

**Conclusion:** A safe repository does more than produce SQL with question marks. It explicitly defines **which data type each parameter represents, what NULL means, what type the driver sends, and how the database evaluates the predicate**. When these contracts are clear, applications reduce SQL injection, type-conversion errors, `NULL` lookup bugs, time-zone drift, and hard-to-tune queries—while preserving business meaning from Java to the database.
