# Calling Parameterized Queries from Applications and Testing Inputs

Applications constantly receive data from forms, APIs, file imports, message queues, or other services and issue queries to a database. If a program concatenates inputs directly into SQL strings, untrusted data can alter statement structure, introduce SQL injection, cause type conversion errors, or persist values violating business rules.

The foundational practice is a **parameterized query**: write the SQL statement with placeholders for values, then pass values through the driver's binding API. The database receives SQL structure and data separately. Applications must still validate inputs against the business contract; the database continues protecting data with types, constraints, and transactions.

This lesson walks end-to-end from application to database:

- Preparing and executing parameterized SQL statements.
- Placeholder differences across JDBC, Python DB-API, PostgreSQL drivers, MySQL drivers, and SQL Server.
- Binding NULLs, strings, decimals, date/time values, and lists.
- Handling optional filters, dynamic `ORDER BY`, and dynamic identifiers.
- Testing valid, invalid, boundary, SQL injection, and concurrency cases.
- Verifying outputs, errors, row counts, transactions, and persisted state.
- Designing repeatable, reproducible integration tests.

This lesson belongs to **Database SQL → Hands-on Project → Calling Parameterized Queries from Applications and Testing Inputs**. Examples focus on relational SQL and common drivers; adapt placeholder syntax to your actual driver.

---

## 1. Flow from Input to Database

A request typically passes through these stages:

```text
HTTP / Form / File / Queue
          |
          v
  Parse request and data types
          |
          v
  Validate syntax and business domain
          |
          v
  Build fixed SQL template
          |
          v
  Bind values via driver
          |
          v
  Database parse / execute
          |
          v
  Constraints + transactions
          |
          v
  Read results and map errors
          |
          v
  Response to caller
```

| Layer | Responsibility | Example |
| --- | --- | --- |
| Parse | Convert input representation to application type | String `"42"` to integer `42` |
| Validation | Check contract and business domain | Quantity between `0` and `100` |
| SQL template | Define statement structure | `WHERE customer_id = ?` |
| Binding | Pass typed values | `setInt(1, customerId)` |
| Database constraints | Enforce final integrity | `NOT NULL`, `CHECK`, `UNIQUE`, `FK` |
| Transaction | Group atomic mutations | Order + order items |
| Error mapping | Translate technical errors into clean API errors | Duplicate key to conflict |

Parameterized queries do not replace validation. Input `-100` binds safely yet still violates non-negative quantity rules. Conversely, validation does not replace parameter binding: business-valid strings can still contain quotes or characters that cause SQL injection if concatenated directly.

## 2. String-Concatenated SQL vs. Parameterized SQL

### 2.1. Dangerous String Concatenation

```java
String sql =
    "SELECT user_id, username " +
    "FROM users " +
    "WHERE username = '" + username + "'";

Statement statement = connection.createStatement();
ResultSet rs = statement.executeQuery(sql);
```

If `username` is untrusted input, it may contain quotes and SQL syntax. The final statement no longer keeps the structure the developer intended.

Exploitation can bypass authentication, read other users' rows, modify or delete records, cross tenant boundaries, invoke unauthorized routines, or leak schema and sensitive data.

Input need not come directly from an end user. Imports, webhooks, CSV files, message queues, and columns from other databases can all be untrusted.

### 2.2. Using PreparedStatement

```java
String sql = """
    SELECT user_id, username
    FROM users
    WHERE username = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, username);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long userId = rs.getLong("user_id");
            String name = rs.getString("username");
        }
    }
}
```

The placeholder `?` marks the position of a value. The `username` value travels via `setString`, never concatenated into SQL text. Both driver and database distinguish SQL syntax from data. Inputs containing quotes, comment markers, or SQL keywords are treated strictly as string data.

### 2.3. Parameterized Queries Are Not Mere Escaping

Manually escaping quotes in strings is not an equivalent defense. Escaping depends on quoting modes, character encodings, data types, and dialects. A tiny escaping mistake reopens injection. Always use the driver's official parameter binding API.

Parameterized query template:

```sql
SELECT order_id, total_amount
FROM orders
WHERE customer_id = ?
  AND status = ?;
```

Repeated calls change only `customer_id` and `status`. The SQL template stays constant. This separates data from syntax and can also allow the database/driver to reuse prepared statements or execution plans depending on configuration.

---

## 3. Placeholder Differences Across Drivers

The same concept uses different placeholder syntax across drivers. Never copy a placeholder from one driver to another without checking documentation.

| Driver / API | Common Placeholder | Example |
| --- | --- | --- |
| JDBC `PreparedStatement` | Positional `?` | `WHERE id = ?` |
| Python `sqlite3` | `?` or named placeholders | `WHERE id = ?` |
| Python `psycopg` | Positional `%s` or driver-supported named style | `WHERE id = %s` |
| Python `pyodbc` | Positional `?` | `WHERE id = ?` |
| Node.js `node-postgres` | `$1`, `$2` | `WHERE id = $1` |
| Node.js `mysql2` | `?` | `WHERE id = ?` |
| SQL Server T-SQL `sp_executesql` | `@parameter_name` | `WHERE id = @id` |
| Oracle PL/SQL dynamic SQL | `:1` or bind names | `WHERE id = :1` |

Notes:

- JDBC uses `?` with 1-based setter indices.
- Python DB-API exposes a `paramstyle` attribute; `qmark`, `format`, `pyformat`, `named`, and `numeric` are possible styles.
- `psycopg` uses `%s` for positional values; this is not Python string interpolation.
- `node-postgres` uses `$1`, `$2`.
- MySQL drivers commonly expose `execute` APIs using `?`.
- SQL Server T-SQL commonly declares named parameters for `sp_executesql`.
- Oracle placeholder binding depends on dynamic statement type and NDS positional/named rules.

**Always pass parameters into the driver's execute/prepare API.** Never use your programming language's string formatting operators to substitute placeholders before sending SQL.

---

## 4. Java JDBC: Executing Parameterized Queries

JDBC is the standard Java API for relational databases.

### 4.1. SELECT with Two Parameters

```java
String sql = """
    SELECT order_id, placed_at, total_amount
    FROM orders
    WHERE customer_id = ?
      AND status = ?
    ORDER BY placed_at DESC
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, customerId);
    ps.setString(2, status);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong("order_id");
            Timestamp placedAt = rs.getTimestamp("placed_at");
            BigDecimal total = rs.getBigDecimal("total_amount");
        }
    }
}
```

Setter indices match placeholder positions: index 1 binds `customerId`, index 2 binds `status`. Swapping them causes type errors or silently wrong results.

### 4.2. INSERT Returning Generated Keys

```java
String sql = """
    INSERT INTO customers (email, display_name)
    VALUES (?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS)) {

    ps.setString(1, email);
    ps.setString(2, displayName);

    int affected = ps.executeUpdate();
    if (affected != 1) {
        throw new SQLException("Unexpected insert row count: " + affected);
    }

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (keys.next()) {
            long customerId = keys.getLong(1);
        }
    }
}
```

`getGeneratedKeys` behavior depends on the driver and database. When an application needs generated keys, verify driver support and configuration rather than assuming every database returns them identically.

### 4.3. UPDATE and Checking Row Counts

```java
String sql = """
    UPDATE inventory
    SET quantity = ?
    WHERE sku = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, newQuantity);
    ps.setString(2, sku);

    int affected = ps.executeUpdate();

    if (affected == 0) {
        // Zero rows updated.
    } else if (affected == 1) {
        // Exactly one row updated.
    } else {
        throw new IllegalStateException(
            "Expected at most one inventory row"
        );
    }
}
```

If `sku` is not unique, row count can exceed 1. When business rules require updating a single row, pair a unique constraint with row-count assertions.

### 4.4. Binding SQL NULL

Never bind the literal string `"NULL"`. Use typed NULL APIs:

```java
ps.setNull(1, Types.VARCHAR);
ps.setNull(2, Types.INTEGER);
ps.setNull(3, Types.DECIMAL);
```

The SQL type must be compatible with the column/parameter. Some drivers require explicit SQL types to infer parameter types properly when NULL is passed. When using `setObject`, confirm both driver and target column type support it. Test NULLs explicitly, as they often follow different code paths than non-NULL values.

### 4.5. Binding Exact DECIMAL Values

```java
BigDecimal amount = new BigDecimal("123.45");
ps.setBigDecimal(1, amount);
```

Avoid constructing `BigDecimal` from `double` for money:

```java
new BigDecimal(0.1)
```

Because `double` is an approximate binary float, that constructor preserves the exact binary approximation across many unwanted digits. Construct from decimal strings or minor-unit integer factories per your design.

### 4.6. Binding Date and Time

JDBC supports modern `java.time` types via driver-appropriate setters:

```java
ps.setObject(1, LocalDate.of(2026, 5, 1));
ps.setObject(2, LocalDateTime.of(2026, 5, 1, 9, 30));
ps.setObject(3, OffsetDateTime.parse("2026-05-01T09:30:00+07:00"));
```

Never pass locale-dependent date strings such as `"01/05/2026"`. Use typed date/time values and align timezone/instant conventions between application and database.

---

## 5. Python DB-API: sqlite3, psycopg, and pyodbc

Python DB-API 2.0 defines a common connection/cursor/execute interface, though placeholder styles vary by driver. Check `paramstyle` or driver docs.

### 5.1. sqlite3 with qmark

```python
import sqlite3

connection = sqlite3.connect("app.db")

sql = """
    SELECT order_id, total_amount
    FROM orders
    WHERE customer_id = ?
      AND status = ?
"""

rows = connection.execute(
    sql,
    (customer_id, status)
).fetchall()
```

The tuple supplies values matching placeholder order.

### 5.2. sqlite3 with Named Parameters

```python
sql = """
    SELECT order_id, total_amount
    FROM orders
    WHERE customer_id = :customer_id
      AND status = :status
"""

rows = connection.execute(
    sql,
    {
        "customer_id": customer_id,
        "status": status,
    }
).fetchall()
```

Named parameters improve readability when many predicates exist. Placeholder names must match dictionary keys.

### 5.3. psycopg for PostgreSQL

```python
import psycopg

with psycopg.connect(connection_string) as conn:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT order_id, total_amount
            FROM orders
            WHERE customer_id = %s
              AND status = %s
            """,
            (customer_id, status),
        )
        rows = cur.fetchall()
```

In `psycopg`, `%s` is the driver's placeholder—it does not require Python string values. The driver transmits typed parameters via its protocol.

Never write:

```python
cur.execute(
    "SELECT * FROM users WHERE name = '%s'" % username
)
```

That is Python string formatting before the database ever sees the query, not parameter binding.

### 5.4. pyodbc for SQL Server

```python
import pyodbc

sql = """
    SELECT order_id, total_amount
    FROM dbo.Orders
    WHERE customer_id = ?
      AND status = ?
"""

cursor.execute(sql, customer_id, status)
rows = cursor.fetchall()
```

`pyodbc` uses positional `qmark` placeholders in standard usage. Types are inferred from Python objects; check driver type mappings and conversions when precision matters.

### 5.5. Binding NULL and Decimal in Python

```python
from decimal import Decimal

cur.execute(
    """
    INSERT INTO products (sku, description, price)
    VALUES (%s, %s, %s)
    """,
    ("BK-01", None, Decimal("12.50")),
)
```

Python `None` maps to SQL `NULL` across DB-API drivers. Use `Decimal` instead of `float` for exact monetary decimals.

### 5.6. Connections and Transactions

Some drivers manage transactions via context managers; others require explicit `commit`/`rollback` calls. Verify `autocommit`, context manager semantics, rollback-on-exception behavior, and connection pool state on release. Never rely on implicit behavior without checking driver documentation.

---

## 6. Node.js: PostgreSQL and MySQL

### 6.1. node-postgres

`node-postgres` uses numbered placeholders:

```javascript
const result = await client.query(
  "SELECT order_id, total_amount " +
  "FROM orders " +
  "WHERE customer_id = $1 AND status = $2",
  [customerId, status]
);

const rows = result.rows;
```

The first value binds to `$1`, the second to `$2`. Never interpolate inputs into SQL text:

```javascript
// Unsafe if customerId comes from input:
const sql = "SELECT * FROM orders WHERE customer_id = " + customerId;
```

### 6.2. mysql2

```javascript
const [rows] = await pool.execute(
  "SELECT order_id, total_amount " +
  "FROM orders " +
  "WHERE customer_id = ? AND status = ?",
  [customerId, status]
);
```

Use `execute` with placeholders and parameter arrays per `mysql2`'s API. Never build SQL strings with template literals containing user values.

### 6.3. Numeric Types in JavaScript

JavaScript `Number` represents integers accurately only up to `Number.MAX_SAFE_INTEGER`. Database `BIGINT` IDs can exceed `Number`'s safe range.

Use `BigInt` or string representations per driver support, and never coerce large `BIGINT` values into `Number` when precision loss is possible. JSON lacks native `BigInt` support; APIs must specify how large IDs serialize, commonly as decimal strings.

### 6.4. Decimals and Money

JavaScript `Number` is an IEEE 754 double. For money, consider passing formatted decimal strings bound to `DECIMAL`/`NUMERIC`, using a decimal library, or using integer minor units where the domain and currency fit. Never perform floating-point arithmetic and assume exact decimal totals.

---

## 7. What Does Parameter Binding Protect?

Parameter binding separates values from SQL syntax. It protects value positions such as:

```sql
WHERE email = ?
  AND created_at >= ?
  AND amount < ?
```

Inputs can contain single/double quotes, semicolons, comment markers, SQL keywords, or Unicode. When properly bound, all of them are treated purely as data.

### 7.1. Binding Does Not Substitute Table Names

The following does not turn a placeholder into a table identifier:

```sql
SELECT * FROM ? WHERE id = ?;
```

Placeholders represent values only. If table or column names vary dynamically, select from a strict allowlist and quote identifiers according to the DBMS.

Java example:

```java
String tableName = switch (reportType) {
    case "daily" -> "daily_orders";
    case "monthly" -> "monthly_orders";
    default -> throw new IllegalArgumentException("Invalid report type");
};

String sql =
    "SELECT report_date, total_amount FROM " +
    quoteIdentifierForKnownDatabase(tableName) +
    " WHERE customer_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, customerId);
    // Execute...
}
```

Here, table selection comes from a fixed server-side mapping. Quoting must match the target database; there is no universal identifier-quoting function across all dialects.

### 7.2. Dynamic ORDER BY

You cannot bind column names or `ASC`/`DESC` using value placeholders:

```sql
SELECT * FROM orders ORDER BY ? ?;
```

Map input choices to fixed fragments instead:

```java
String sortColumn = switch (sortKey) {
    case "date" -> "placed_at";
    case "total" -> "total_amount";
    default -> throw new IllegalArgumentException("Invalid sort key");
};

String direction = switch (sortDirection.toLowerCase(Locale.ROOT)) {
    case "asc" -> "ASC";
    case "desc" -> "DESC";
    default -> throw new IllegalArgumentException("Invalid direction");
};

String sql = "SELECT order_id, placed_at, total_amount " +
             "FROM orders ORDER BY " + sortColumn + " " + direction;
```

Fragments come strictly from an allowlist. If any identifier is not an application-controlled constant, quote it per dialect.

### 7.3. Never Accept Raw SQL Fragments

Avoid APIs like:

```text
GET /orders?where=<raw SQL>
GET /report?orderBy=<raw SQL>
```

Replace them with a typed contract:

```json
{
  "status": "PAID",
  "sort": "date",
  "direction": "desc",
  "from": "2026-05-01",
  "to": "2026-06-01"
}
```

The application validates selections and constructs the SQL template itself.

---

## 8. Optional Filters and NULL Semantics

A search API may accept optional filters: `customerId`, `status`, `fromDate`/`toDate`, `keyword`, and `includeArchived`. Distinguish **omitted field**, **explicit `null`**, **empty string**, and **concrete value**.

### 8.1. Optional Predicate Pattern

An SQL pattern:

```sql
SELECT order_id, customer_id, status, placed_at
FROM orders
WHERE (? IS NULL OR customer_id = ?)
  AND (? IS NULL OR status = ?);
```

The application binds `customerId` twice and `status` twice.

While concise, this pattern can make it harder for the optimizer to pick optimal plans on some workloads depending on DBMS and statistics. With many filters, you can build controlled SQL templates per active filter combination while still binding all values.

### 8.2. Building Dynamic WHERE Safely

Java example:

```java
List<String> predicates = new ArrayList<>();
List<Object> parameters = new ArrayList<>();

StringBuilder sql = new StringBuilder(
    "SELECT order_id, customer_id, status FROM orders WHERE 1 = 1"
);

if (customerId != null) {
    predicates.add("customer_id = ?");
    parameters.add(customerId);
}

if (status != null) {
    predicates.add("status = ?");
    parameters.add(status);
}

if (fromDate != null) {
    predicates.add("placed_at >= ?");
    parameters.add(fromDate);
}

if (toDateExclusive != null) {
    predicates.add("placed_at < ?");
    parameters.add(toDateExclusive);
}

for (String predicate : predicates) {
    sql.append(" AND ").append(predicate);
}

try (PreparedStatement ps = connection.prepareStatement(sql.toString())) {
    for (int i = 0; i < parameters.size(); i++) {
        ps.setObject(i + 1, parameters.get(i));
    }
    // Execute...
}
```

Every fragment inside `predicates` is a code-controlled constant string, never from input. All values reside in `parameters` and are bound.

### 8.3. Empty Strings in Filters

When `keyword` is an empty string, an API might define:

- Omitted `keyword`: no filter applied.
- Empty string: match empty names.
- Whitespace-only: trim and treat as no filter.
- Or reject empty/whitespace inputs.

Do not silently trim or convert empty strings to NULL unless the contract specifies it. Remember Oracle treats empty character strings as NULL.

### 8.4. NULL Can Mean “Filter for NULL Rows”

If a client wants rows where `status IS NULL`, do not overload that with “skip filter”. Consider an explicit filter mode:

```json
{"statusFilter": {"mode": "IS_NULL"}}
```

or:

```json
{"statusFilter": {"mode": "EQUALS", "value": "PAID"}}
```

This removes ambiguity between omitting a filter and matching NULL values.

---

## 9. Dynamic IN Lists

A request may pass multiple IDs. Never concatenate an input list directly into `IN (101, 102, 103)`. Bind each element individually or use a DBMS-supported list parameter type.

### 9.1. Generating Placeholders per Element Count in JDBC

```java
List<Long> customerIds = List.of(101L, 102L, 103L);

if (customerIds.isEmpty()) {
    return List.of();
}

String placeholders = String.join(
    ",",
    Collections.nCopies(customerIds.size(), "?")
);

String sql =
    "SELECT order_id, customer_id FROM orders " +
    "WHERE customer_id IN (" + placeholders + ")";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (int i = 0; i < customerIds.size(); i++) {
        ps.setLong(i + 1, customerIds.get(i));
    }

    try (ResultSet rs = ps.executeQuery()) {
        // Map rows...
    }
}
```

Only the count of `?` placeholders derives from list size. Every ID is bound individually.

### 9.2. Empty Lists

Never emit `IN ()` hoping every DBMS handles it identically. Define the contract:

- Empty list means no customer selected: return 0 rows.
- Or empty list means no filter: only if business rules explicitly define it.
- Or reject the request.

Cap maximum list size to avoid huge queries, hitting parameter limits, or thrashing plan caches.

### 9.3. Array and Table-Valued Parameters

DBMS-specific alternatives:

- PostgreSQL supports array parameters with `ANY` or `unnest`.
- SQL Server supports table-valued parameters via user-defined table types.
- Temporary/staging tables work well for large batches.
- MySQL can use temporary tables or JSON table expansion depending on version.
- SQLite can insert IDs into a temporary table and join against it.

Choose based on batch size, driver support, and query plans.

---

## 10. Multi-Layer Input Validation

Validation should run in a predictable sequence with specific error messages.

### 10.1. Parsing and Type Checking

Suppose a `quantity` API field receives a JSON value:

- JSON integer is valid.
- Decimal `1.5` is not an integer if the contract requires whole numbers.
- String `"10"` is accepted only if coercion is explicitly allowed.
- Booleans must not silently coerce to `0`/`1` unless allowed.
- `NULL` is valid only if the field is optional.

In Python specifically, `bool` subclasses `int`; overly loose type checks accept `True` as `1`. In JavaScript, `Number` covers both integers and floats; check `Number.isInteger` when integers are required.

### 10.2. Business Domain Checks

```java
if (quantity < 0 || quantity > 100) {
    throw new ValidationException("quantity must be between 0 and 100");
}
```

The database should also enforce:

```sql
quantity INTEGER NOT NULL
    CHECK (quantity BETWEEN 0 AND 100)
```

Application validation gives early feedback, while database constraints protect data even when other writers bypass the application.

### 10.3. String Validation

Define whether empty strings are valid, whether whitespace-only strings are valid, whether max length counts characters or bytes, whether Unicode normalization is needed, whether newlines/control characters are allowed, and whether comparisons are case-sensitive.

Never apply one generic length check across every system. Application length units must align with the contract and DBMS.

### 10.4. Decimal Validation

For `DECIMAL(p,s)`, validation should define value bounds, maximum integer digits, allowed decimal places, rounding vs. rejection on excess scale, negative signs, and overflow in intermediate math.

Never parse money through `float` to validate when you can parse directly to `Decimal`/`BigDecimal`.

### 10.5. Date/Time Validation

- Parse standard formats, preferring ISO 8601.
- Distinguish date-only values from instants.
- For instants, require offsets/timezones or document a default timezone.
- Verify `from < to`.
- Use half-open intervals for timestamp ranges.
- Check min/max ranges supported by the DBMS type.

### 10.6. Validation Cannot Replace Constraints

Two concurrent requests can both pass an API check saying “SKU does not exist yet”. Only a `UNIQUE` constraint enforces uniqueness in the database. Likewise, checking `quantity` in the API will not stop a batch job from writing negative numbers without a database `CHECK`.

---

## 11. Testing SQL Injection

Injection tests must prove inputs are treated strictly as data and never alter statement structure.

Test strings may include:

```text
'
''
' OR '1'='1
' OR 1=1 --
"; DROP TABLE ...
comment markers
Unicode quote lookalikes
very long input
```

Never run destructive payloads against a real database. Use a dedicated test database/schema and a low-privilege test account.

### 11.1. Testing Expected Behavior

Suppose an endpoint searches by `username`:

1. Create a normal user.
2. Submit a `username` containing quotes.
3. Verify the query does not throw a syntax error.
4. Verify it returns only rows whose `username` literally equals that input.
5. Verify row counts and other tables remain unaltered.
6. Verify logs do not leak raw secrets.

### 11.2. Testing Comment Markers

Inputs containing `--` or `/* ... */` must be stored/queried as literal strings when allowed by the type, never turning the remainder of the SQL statement into a comment.

### 11.3. Testing with Low Privileges

The test account should hold only the `SELECT`/`INSERT`/`UPDATE` permissions needed. If an application harbors an injection bug, least privilege limits blast radius. Security tests should never run under an admin database account.

### 11.4. Parameterized Queries Do Not Protect Every SQL Part

Binding protects value placeholders. It does not protect input-concatenated table/column names, raw `ORDER BY` fragments, client-supplied SQL expressions/operators, stored procedures concatenating raw SQL internally, or out-of-scope object access.

Those constructs must use allowlists and authorization checks.

---

## 12. Testing NULL, Empty Strings, and Omitted Fields

A JSON API payload can take three shapes:

```json
{}
```

```json
{"nickname": null}
```

```json
{"nickname": ""}
```

Potential meanings:

| Payload | Potential Meaning |
| --- | --- |
| Key omitted | Leave field unchanged on `PATCH` or use default on `CREATE` |
| Key with `null` | Clear value / store SQL `NULL` |
| Key with empty string | Store empty string if permitted |
| Key with text | Store that text |

Do not collapse these cases accidentally.

### 12.1. PATCH vs. PUT

A `PATCH` endpoint often needs to distinguish an omitted field from a field present with `null`. A naive DTO with plain nullable properties cannot distinguish “missing” from “explicit null”; use a presence-tracking wrapper or inspect the raw JSON object.

### 12.2. Test Matrix

| Test | Input | Expected Behavior |
| --- | --- | --- |
| M01 | Field omitted | Unchanged on `PATCH` |
| M02 | Field = `null` | Cleared / written as `NULL` if allowed by contract |
| M03 | Field = empty string | Stored empty or rejected per contract |
| M04 | Field = whitespace | Trimmed, rejected, or preserved per policy |
| M05 | Field = valid text | Updated value stored |
| M06 | Field exceeds length | Validation error or DB constraint error mapped cleanly |

On Oracle, empty character strings are treated as `NULL`; if the contract must distinguish them, an additional representation is needed.

---

## 13. Testing Negative Numbers, Zero, and Boundary Values

Suppose `quantity` is an integer contracted to `0..100`.

| Input | Expected |
| ---: | --- |
| `-1` | Reject |
| `0` | Accept |
| `1` | Accept |
| `99` | Accept |
| `100` | Accept |
| `101` | Reject |
| `NULL` | Reject if required |
| `1.5` | Reject if integer-only |
| `abc` | Reject at parse/type validation |

Test both layers:

1. API validation returns the proper error.
2. Database constraints still reject invalid values when called via raw SQL or another write path.

### 13.1. Numeric Type Boundaries

For signed `SMALLINT`, test `MIN`, `MAX`, `MIN-1`, and `MAX+1`. For `BIGINT`, verify the application preserves large integers accurately. JavaScript `Number` cannot represent every `BIGINT` accurately; Java `BigInteger`/`Long` and Python `int` differ in overflow/precision behavior.

### 13.2. Decimals

For `DECIMAL(8,2)`, test `0`, `-0.01`, `0.01`, `1.239`, `999999.99`, `1000000.00`, `NULL`, and non-numeric strings. Read back stored values to verify rounding/scale rather than merely checking that execute succeeded.

---

## 14. Testing Strings and Unicode from Applications

String inputs must be tested for length, encoding, and content:

- Empty string.
- Single space.
- Tabs and newlines.
- String at exact max length.
- String one character over max length.
- Accented Vietnamese characters.
- Emoji.
- Combining characters.
- Quotes and special SQL characters.
- Control characters per policy.

### 14.1. Characters Are Not Bytes

A UTF-8 string can occupy multiple bytes per character. SQL Server `NVARCHAR` uses UTF-16 code units (byte pairs); PostgreSQL `VARCHAR(n)` counts characters; MySQL depends on character set; Oracle has `BYTE`/`CHAR` length semantics; SQLite does not enforce `VARCHAR(n)` length by default.

Application validation must understand actual database limits, especially if one API writes to multiple DBMSs.

### 14.2. Avoid Blind Trimming

If an application trims every string automatically, it can corrupt passwords, identifiers, formatted text, or whitespace-significant values. Apply trimming strictly per field policy.

For example, display names may trim leading/trailing spaces; note bodies may preserve newlines; passwords must not be trimmed unless specified by contract.

### 14.3. Collations and Uniqueness

Two strings differing in case or Unicode form can be considered equal by a collation. Test unique keys with pairs like `abc`/`ABC`, accented vs. unaccented text, different Unicode normalizations, trailing spaces, empty strings, and NULLs per DBMS.

Base expectations on actual database collations/indexes rather than application-level equality checks.

---

## 15. Testing Dates, Times, and Search Ranges

An API filtering orders in a month should pass `from`/`to` with clear timezone or date-only semantics.

```sql
SELECT order_id, placed_at
FROM orders
WHERE placed_at >= ?
  AND placed_at < ?;
```

Bind the start of the month and the start of the next month. Never construct `23:59:59.999` cutoffs, as timestamps may carry sub-millisecond precision.

### 15.1. Date/Time Test Matrix

- Exactly at `from`: must be included.
- Just before `from`: excluded.
- Just before `to`: included.
- Exactly at `to`: excluded.
- Leap days.
- Month-ends.
- Timestamps with different offsets representing the same instant.
- Values missing timezone when the API requires an offset.
- Microsecond timestamps when a column stores only milliseconds.

### 15.2. Typed Parameters

Bind driver date/time types instead of sending locale-dependent strings. For instants, standardize on UTC or a clearly defined timezone rule. Read values back to confirm precision and timezone semantics.

---

## 16. Transactions When Applications Execute Multiple Statements

A business operation may execute multiple statements:

```text
BEGIN
  INSERT order header
  INSERT order items
  UPDATE inventory
  INSERT outbox event
COMMIT
```

If one step fails, roll back every change in the transaction.

### 16.1. JDBC Transactions

```java
try {
    connection.setAutoCommit(false);

    // Insert order header.
    // Insert order items.
    // Update inventory.
    // Insert outbox event.

    connection.commit();
} catch (SQLException | RuntimeException ex) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        ex.addSuppressed(rollbackError);
    }
    throw ex;
} finally {
    // Restore connection state if this connection is reused.
}
```

With connection pools, ensure connections return in the proper `autocommit`/isolation/read-only state. Drivers/pools may reset certain flags, yet applications should not rely on unverified assumptions.

### 16.2. Python Transactions

Some drivers offer context managers that commit on success and roll back on exceptions. Check exact driver docs: connection context managers and cursor context managers differ across drivers.

### 16.3. Testing Rollbacks

An integration test should deliberately trigger a failure at the final step, then query the database afterward to confirm earlier steps left zero persisted changes when atomicity is required.

Do not merely assert that an exception was thrown. Assert the database state after rollback.

### 16.4. External Side Effects

Never send emails or invoke external APIs before a database transaction commits. A database rollback cannot unsend an HTTP request. Use a transactional outbox to emit events reliably after commit.

---

## 17. Testing Database Results and Errors

An integration test must assert more than HTTP status codes:

- Affected row counts.
- Generated keys.
- Re-read persisted values.
- Constraint enforcement.
- Proper transaction commit/rollback.
- Absence of duplicate rows.
- Accurate error mapping.
- No leakage of SQL text or sensitive data in responses.

### 17.1. Distinguishing Validation Errors from Database Errors

| Scenario | Appropriate Detection Layer | Illustrative API Response |
| --- | --- | --- |
| Missing required field | Request validation | `400` |
| Out-of-range quantity | Validation and `CHECK` | `400` or `422` |
| Duplicate email | `UNIQUE` constraint | `409` |
| Missing foreign key | `FK` constraint | `409`/`422` per contract |
| Database unavailable | Connection/infra layer | `503` |
| SQL syntax bug | Application defect | `500` |
| Deadlock / serialization failure | Transaction layer | Bounded retry or transient error |

HTTP codes are illustrative; define exact mappings in the API contract. Never return stack traces, connection strings, SQL text, or sensitive parameters to clients.

### 17.2. Never Swallow Errors

Never write:

```java
try {
    ps.executeUpdate();
} catch (SQLException ex) {
    return 0;
}
```

This misleads callers into thinking zero rows matched when the statement actually failed. Classify errors intentionally, log a correlation ID, and propagate appropriate errors upward.

### 17.3. SQLSTATE and Vendor Codes

Tests verifying constraint enforcement should assert specific error codes. For example, PostgreSQL uses SQLSTATE `23505` for unique violations, `23502` for `NOT NULL`, `23503` for foreign keys, and `23514` for `CHECK`. Other DBMS drivers expose their own codes.

Never treat any generic exception as a “pass” for a constraint-violation test.

---

## 18. Multi-Layer Testing Strategy

A solid strategy spans multiple layers:

| Test Layer | Goal | Real Database Needed? |
| --- | --- | --- |
| Validation unit tests | Parsing, types, ranges, required/optional | No |
| Query builder unit tests | Fragments strictly from allowlist, exact placeholders | Usually no |
| Driver tests | Actual parameter binding and type conversions | Yes |
| Repository integration tests | SQL, constraints, mappings, transactions | Yes |
| API integration tests | End-to-end request-to-DB behavior and error mapping | Yes |
| Security tests | Injection, authorization, tenant isolation | Isolated environment |
| Concurrency tests | Races, locks, uniqueness, retries | Yes, multiple connections |
| Migration tests | Schema and semantics on target DBMS | Yes |

Unit tests alone do not prove drivers bind types accurately or that the target DBMS behaves as assumed. Integration tests verify those behaviors.

### 18.1. Validation Unit Tests

Test boundary cases directly: missing required fields, explicit null, empty string, whitespace, `min-1`/`min`/`max`/`max+1`, excess decimal scale, invalid dates, and over-length Unicode.

### 18.2. Repository Integration Tests

Run against a test database matching production engine and version whenever possible. Set up fixtures, invoke repository methods, read back persisted rows, and roll back or clean up.

When using database containers, pin image versions so local dev and CI never test different database releases.

### 18.3. API Integration Tests

Send real HTTP requests through validation, controller, service, and repository to the test database. Verify status codes, response payloads, and persisted state.

### 18.4. Cross-Database Contract Tests

If an application supports multiple DBMSs, run the same business test suite through per-engine adapters. Engine-specific semantics (empty strings, `UNIQUE` NULLs, timestamps, lengths) must have explicit expected outcomes or be normalized by the application contract.

---

## 19. JUnit Example for a JDBC Repository

An illustrative test using JUnit 5 and a configured test `DataSource`:

```java
@Test
void insertsAndReadsBackBoundaryQuantity() throws Exception {
    String insertSql = """
        INSERT INTO inventory (sku, quantity)
        VALUES (?, ?)
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement insert = connection.prepareStatement(insertSql)) {

        insert.setString(1, "TEST-BK-01");
        insert.setInt(2, 0);

        int affected = insert.executeUpdate();
        assertEquals(1, affected);

        try (PreparedStatement select = connection.prepareStatement(
                "SELECT quantity FROM inventory WHERE sku = ?")) {

            select.setString(1, "TEST-BK-01");

            try (ResultSet rs = select.executeQuery()) {
                assertTrue(rs.next());
                assertEquals(0, rs.getInt("quantity"));
                assertFalse(rs.next());
            }
        }
    }
}
```

Tests need fixture cleanup or transaction rollback so rows do not leak between runs. If tests run in parallel, use unique per-run keys or isolated schemas/databases.

### 19.1. Testing CHECK Violations

```java
@Test
void rejectsNegativeQuantity() throws Exception {
    String sql = """
        INSERT INTO inventory (sku, quantity)
        VALUES (?, ?)
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {

        ps.setString(1, "TEST-NEGATIVE");
        ps.setInt(2, -1);

        SQLException error = assertThrows(
            SQLException.class,
            ps::executeUpdate
        );

        // Assert SQLState/vendor code for the DBMS under test.
        assertNotNull(error.getSQLState());
    }
}
```

In real test suites, assert the exact `CHECK` violation code of your DBMS/driver rather than merely checking non-null `SQLState`. Also verify no row was persisted.

### 19.2. Testing NULL and Empty Strings Separately

Write two independent tests: one binding SQL `NULL` via `setNull`, and one binding an empty string via `setString(1, "")`. Query back using `IS NULL` and empty-string comparison per DBMS semantics.

---

## 20. pytest Example for a Python Repository

SQLite example:

```python
def test_optional_value_distinguishes_null_and_empty(db):
    db.execute(
        "INSERT INTO sample (id, note) VALUES (?, ?)",
        (1, None),
    )
    db.execute(
        "INSERT INTO sample (id, note) VALUES (?, ?)",
        (2, ""),
    )

    null_rows = db.execute(
        "SELECT id FROM sample WHERE note IS NULL"
    ).fetchall()

    empty_rows = db.execute(
        "SELECT id FROM sample WHERE note = ?",
        ("",),
    ).fetchall()

    assert null_rows == [(1,)]
    assert empty_rows == [(2,)]
```

This tests SQLite semantics; on Oracle, expected behavior for empty strings differs.

### 20.1. Parametrizing Boundary Values

```python
import pytest

@pytest.mark.parametrize(
    "quantity, accepted",
    [
        (-1, False),
        (0, True),
        (1, True),
        (100, True),
        (101, False),
    ],
)
def test_quantity_boundary(db, quantity, accepted):
    if accepted:
        db.execute(
            "INSERT INTO inventory (sku, quantity) VALUES (?, ?)",
            (f"SKU-{quantity}", quantity),
        )
    else:
        with pytest.raises(Exception):
            db.execute(
                "INSERT INTO inventory (sku, quantity) VALUES (?, ?)",
                (f"SKU-{quantity}", quantity),
            )
```

This shows test parametrization, though real suites should assert the exact exception class / `SQLSTATE` instead of catching broad `Exception`. Each case also requires cleanup or a transaction fixture.

---

## 21. Testing SQL Injection with Concrete Test Cases

Suppose a repository has a method finding a user by email. Test:

1. Insert a user with a valid email.
2. Call the method with a normal email; confirm exactly one user returns.
3. Call the method with strings containing quotes and SQL comment markers; confirm it searches only for that literal string or returns zero rows.
4. Confirm no other users are returned.
5. Confirm row counts and schemas remain untouched.

Sample test payloads:

```text
x' OR '1'='1
admin'--
' OR 1=1 /*
```

With parameterized queries, none of these strings are interpreted as SQL conditions.

### 21.1. Do Not Test Only Famous Payloads

Faulty implementations can fail on single/double quotes, backslashes under certain SQL modes, Unicode quotes, comment markers, oversized strings, null bytes, or control characters depending on driver and encoding.

Even so, the primary defense is architectural: bind every value, allowlist all identifiers, and enforce least-privilege database accounts.

### 21.2. Test Authorization Separately

Parameterization prevents syntax injection, yet it will not stop an authorized user from querying another tenant's data if a query omits the tenant predicate. Tests must verify every tenant-scoped query binds `tenant_id` from the authenticated principal rather than trusting arbitrary request parameters.

---

## 22. Testing Optional Filters and Query Plans

A query with many optional filters can yield very different plans:

```sql
WHERE (? IS NULL OR customer_id = ?)
  AND (? IS NULL OR status = ?)
  AND (? IS NULL OR placed_at >= ?)
```

Tests should cover no filters, `customerId` only, `status` only, date range only, all filters, NULL values, rare values, and frequent values.

For large tables, inspect `EXPLAIN`/actual execution plans across realistic parameter combinations. A parameterized query does not automatically guarantee an optimal plan for every combination.

You can generate SQL templates per filter combination to avoid wide `OR` predicates, provided fragments remain code-controlled and values stay bound.

### 22.1. Paging

Pagination parameters also require validation:

- `pageSize` must be greater than `0`.
- `pageSize` has a maximum cap.
- `offset` is non-negative.
- `offset = page * size` does not overflow.
- Sort keys and directions are allowlisted.
- Tie-break with a unique key for deterministic order.

Bind `pageSize`/`offset` where supported by the DBMS/driver. Never accept raw `ORDER BY` strings from clients.

---

## 23. Matrix-Based Input Testing

A practical test matrix for a product-creation API:

| Field | Input | Expected |
| --- | --- | --- |
| `sku` | missing | Reject |
| `sku` | `NULL` | Reject |
| `sku` | empty | Reject |
| `sku` | whitespace-only | Reject after trim policy |
| `sku` | exact max length | Accept |
| `sku` | `max + 1` | Reject |
| `displayName` | `NULL` | Per contract |
| `displayName` | Vietnamese Unicode | Accept |
| `displayName` | emoji | Per contract/schema |
| `quantity` | `-1` | Reject |
| `quantity` | `0` | Per business rule |
| `quantity` | `max` | Accept |
| `quantity` | `max + 1` | Reject |
| `price` | `0` | Per business rule |
| `price` | negative | Reject unless permitted |
| `price` | excess decimal places | Reject or round per contract |
| `active` | missing | `DEFAULT` or validation |
| `active` | `NULL` | Per contract |
| `createdAt` | invalid date | Reject |
| `createdAt` | timestamp without offset | Per timezone contract |

Never apply one blanket rule to all fields. Each field has its own requiredness, type, length, range, normalization, and null semantics.

---

## 24. Error Mapping and Safe Logging

When the database rejects input, the API should return helpful errors without exposing internal details.

| Database Error | Suggested Mapping |
| --- | --- |
| Unique violation | Conflict, naming the conflicting field if safe |
| FK violation | Conflict or validation error per contract |
| CHECK violation | Validation/domain error |
| NOT NULL violation | Bad request / domain validation |
| Deadlock | Bounded retry or transient error |
| Connection timeout | Service unavailable |
| Syntax / permission bug | Internal server error, logged for operators |

Never include raw SQL, sensitive parameters, stack traces, hostnames, or connection strings in client responses.

Logs can record request/correlation ID, repository operation name, query fingerprint/template ID, `SQLSTATE`/vendor code, duration and row count, parameter types/validation states, and masked values if truly needed.

Never log passwords, tokens, session secrets, payment credentials, or unnecessary PII.

---

## 25. Testing Retries, Idempotency, and Concurrency

A request may be retried after a timeout even though the database committed. If an order `INSERT` lacks an idempotency key, retries can create two orders.

### 25.1. Idempotency Key

```sql
CREATE TABLE payment_requests (
    idempotency_key VARCHAR(80) PRIMARY KEY,
    payment_id BIGINT,
    status VARCHAR(20) NOT NULL
);
```

The application binds the idempotency key and handles duplicates per contract. Test submitting the exact same request repeatedly and verify only one business outcome occurs.

### 25.2. Concurrency Test

Using two connections:

1. Both read the same version.
2. Both send updates conditioned on that expected version.
3. One update succeeds.
4. The other update fails to overwrite silently.
5. Read back the final version.
6. Verify zero duplicates or lost updates occurred.

### 25.3. Bounded Retries

Do not retry every error. Unique violations may be valid business rejections; syntax errors never self-heal; deadlocks and serialization failures can retry the full transaction when idempotent and permitted by policy.

Use backoff, cap retry counts, and log correlation IDs to prevent retry storms.

---

## 26. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Concatenating inputs into SQL strings | SQL injection | Prepared/parameterized queries |
| Using string formatting to substitute placeholders | No real parameter binding | Pass parameters separately via driver |
| Wrong placeholder syntax for driver | Syntax errors or wrong binding | Check `paramstyle`/driver docs |
| Swapping JDBC setter indices | Wrong data or type errors | Number placeholders carefully and test |
| Binding literal string `"NULL"` | Stores text `"NULL"` instead of SQL NULL | Use `setNull`/`None`/`null` per driver |
| Binding floats for money | Decimal rounding inaccuracies | Use `Decimal`/`BigDecimal`/minor units |
| Skipping integer range checks | Overflow or precision loss | Validate min/max and app types |
| Using JS `Number` for `BIGINT` | Precision loss | Use `BigInt`/strings per driver contract |
| Using placeholders for table names | Does not act as an identifier | Allowlist + quote identifier |
| Concatenating raw `ORDER BY` | SQL injection | Allowlist columns and directions |
| Using `IN ()` on empty lists | Non-portable SQL errors | Define empty-list semantics explicitly |
| Concatenating values into `IN` lists | SQL injection | Bind each value / array / table param |
| Conflating missing, NULL, and empty | Wrong `PATCH`/`CREATE` behavior | Presence-aware request models |
| Trimming every string blindly | Corrupts passwords/contents | Apply field-specific trim policies |
| Validating only in the API | Other write paths break invariants | Enforce database constraints |
| Relying solely on constraints for validation | Late errors, poor UX | Validate early and enforce constraints last |
| Swallowing `SQLException` | Caller assumes success | Classify and propagate errors |
| Catching generic `Exception` in tests | False-positive test passes | Assert exact `SQLSTATE`/vendor codes |
| Skipping read-back assertions | Misses rounding/truncation bugs | Assert persisted values |
| Not rolling back fixtures | Tests pollute each other | Transactions / cleanup |
| Emitting side effects before commit | Side effects cannot roll back | Transactional outbox |
| Testing with only one connection | Misses race conditions | Multi-connection concurrency tests |
| Trusting client-supplied tenant IDs | Cross-tenant data access | Derive tenant from principal and bind |
| Uncapped page size / list size | Huge queries exhaust resources | Enforce request caps |
| Logging raw parameters | Leaks PII/secrets | Mask/fingerprint |

---

## 27. Practice Exercises

### Exercise 1. PreparedStatement

Write a JDBC `SELECT` finding orders by `customer_id` and `status`. Bind exact types and read `order_id`/`total_amount`.

### Exercise 2. SQL Injection

A repository concatenates `username` into `WHERE`. Rewrite it with `PreparedStatement` and describe a test proving input is treated strictly as data.

### Exercise 3. Placeholder Styles

Compare placeholders in JDBC, Python `sqlite3`, `psycopg`, `pyodbc`, `node-postgres`, and SQL Server `sp_executesql`. Why can't queries be copied verbatim across drivers?

### Exercise 4. SQL NULL via JDBC

Show how to bind `NULL` for `VARCHAR` and `INTEGER`. Why is the string `"NULL"` not equivalent to SQL `NULL`?

### Exercise 5. Decimals

Write JDBC code binding `BigDecimal` for `amount`. Why can `new BigDecimal(0.1)` yield unexpected digits?

### Exercise 6. Optional Filters

An API accepts an optional `customerId`. Describe two query approaches: `OR` with `NULL` and controlled dynamic `WHERE` fragments. State the trade-offs.

### Exercise 7. PATCH Semantics

Distinguish JSON with omitted `nickname`, `nickname: null`, and `nickname: ""`. Design a model that preserves missing vs. null.

### Exercise 8. Dynamic ORDER BY

An API receives `sort=date/total` and `direction=asc/desc`. Write an allowlist. Why can't these two values be bound with `?`?

### Exercise 9. Dynamic IN

A JDBC app receives a list of 3 IDs. Generate placeholders and bind each ID. How should an empty list be handled?

### Exercise 10. Python sqlite3

Write a query with `qmark` placeholders and tuple parameters. Rewrite it with named parameters.

### Exercise 11. Psycopg

Write a `psycopg` query using `%s`. Why must you never use Python `%`-formatting to substitute input?

### Exercise 12. Node PostgreSQL

Write a `node-postgres` query using `$1` and `$2`. State the risks of interpolating input into SQL text.

### Exercise 13. BIGINT in JavaScript

Why can `Number` lose precision on `BIGINT`? Propose how to pass large IDs over JSON/APIs.

### Exercise 14. Validation and Constraints

An API validates `quantity >= 0`, yet the database lacks a `CHECK`. A batch job writes `quantity = -5`. Why is API validation alone insufficient? Write the proper constraint.

### Exercise 15. SQL Injection Tests

Propose a set of inputs containing quotes, comment markers, Unicode, and long strings. State expected behavior of a parameterized query.

### Exercise 16. Error Mapping

Distinguish unique violations, check violations, connection timeouts, and SQL syntax bugs. Why never return raw SQL exceptions to clients?

### Exercise 17. Transaction Rollback

A service inserts an order header and then fails inserting an order item. Design the transaction and a test verifying no order header remains after rollback.

### Exercise 18. External Side Effects

Why never send an email right after `INSERT` before `COMMIT`? Describe a transactional outbox.

### Exercise 19. Boundary Inputs

Design tests for `quantity` in `0..100` using `NULL`, `-1`, `0`, `1`, `99`, `100`, `101`, `1.5`, and `abc`.

### Exercise 20. Unicode Strings

For `VARCHAR(20)`, propose tests with Vietnamese text, emoji, combining marks, and a 21-character string. Why must you know your DBMS's length semantics?

### Exercise 21. Date Ranges

Write a query fetching May 2026 using from-inclusive / to-exclusive bounds. State the test right at the `to` boundary.

### Exercise 22. Testing SQLSTATE

A test expects a `CHECK` violation, yet the driver raises a connection error. What must the test result be? Which fields should be asserted?

### Exercise 23. Concurrency

Two connections concurrently update `quantity` (currently `1`) conditioned on `quantity > 0`. State expected outcomes and invariants.

### Exercise 24. Multi-Database Contracts

An application supports PostgreSQL and Oracle. An API receives an empty string. How can the contract avoid depending on differing empty-string semantics?

### Exercise 25. Complete Repository Test

Design an integration test for creating a customer with unique `email`, nullable `display_name`, decimal `amount`, and generated ID. Describe setup, execution, assertions, error cases, and cleanup.

---

## 28. Solution Hints

### Exercise 1

```java
String sql = """
    SELECT order_id, total_amount
    FROM orders
    WHERE customer_id = ?
      AND status = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, customerId);
    ps.setString(2, status);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("order_id");
            BigDecimal total = rs.getBigDecimal("total_amount");
        }
    }
}
```

### Exercise 2

Use `WHERE username = ?`, then `setString(1, input)`. Test inputs with quotes and SQL-like payloads; confirm the query matches only literal values, returns no other users, and leaves tables unaltered.

### Exercise 3

JDBC/`pyodbc` commonly use `?`, `sqlite3` supports `?` and named forms, `psycopg` uses `%s`, `node-postgres` uses `$1`/`$2`, and T-SQL `sp_executesql` uses `@name`. Placeholders belong to each driver/engine's contract, so use the matching dialect.

### Exercise 4

```java
ps.setNull(1, Types.VARCHAR);
ps.setNull(2, Types.INTEGER);
```

`"NULL"` is a four-character string; SQL `NULL` is the null marker.

### Exercise 5

```java
ps.setBigDecimal(1, new BigDecimal("0.10"));
```

`0.1` as a `double` is a binary approximation; converting from `double` retains extra unwanted digits. Construct from decimal strings or minor units.

### Exercise 6

`OR` approach:

```sql
WHERE (? IS NULL OR customer_id = ?)
```

Dynamic `WHERE` approach: append the predicate only when `customerId` is present, keeping fragments code-controlled constants and values bound. `OR` is concise yet can affect query plans; dynamic templates increase query variants and require allowlisting.

### Exercise 7

Omitted key = missing; `null` value = explicit null; `""` = empty string. Use presence flags, wrapper types, or raw JSON parsing to retain whether a field was supplied.

### Exercise 8

Map `date` → `placed_at`, `total` → `total_amount`; map `asc`/`desc` to fixed literals. Identifiers and keywords cannot be bound because placeholders represent values only.

### Exercise 9

Generate three `?` placeholders from list size and bind each ID via `setLong`. When empty, return 0 rows or reject per contract; never emit `IN ()`.

### Exercise 10

```python
rows = connection.execute(
    "SELECT * FROM orders WHERE customer_id = ? AND status = ?",
    (customer_id, status),
).fetchall()
```

Named:

```python
rows = connection.execute(
    "SELECT * FROM orders WHERE customer_id = :customer_id AND status = :status",
    {"customer_id": customer_id, "status": status},
).fetchall()
```

### Exercise 11

```python
cur.execute(
    "SELECT * FROM users WHERE username = %s",
    (username,),
)
```

`%s` is `psycopg`'s placeholder. Python string formatting interpolates input before sending to the database, breaking separation between SQL and data.

### Exercise 12

```javascript
const result = await client.query(
  "SELECT * FROM orders WHERE customer_id = $1 AND status = $2",
  [customerId, status]
);
```

Interpolating inputs into SQL text creates injection vulnerabilities.

### Exercise 13

`Number` is exact for integers only up to `Number.MAX_SAFE_INTEGER`. Use `BigInt`/strings per driver and serialize `BIGINT` as strings in JSON when exactness is required.

### Exercise 14

Batch jobs bypass API validation and can insert negative numbers. Add `CHECK (quantity >= 0)` and `NOT NULL` if required. Keep API validation for early feedback.

### Exercise 15

Use quotes, `OR 1=1` strings, comment markers, Unicode quotes, and oversized inputs. Parameterized queries treat them as literal values without altering structure or leaking out-of-scope rows.

### Exercise 16

Unique violations are business conflicts; `CHECK` violations are out-of-domain inputs; timeouts are infrastructure faults; syntax bugs are application defects. Map intentionally, log correlation IDs, and never expose SQL or stack traces.

### Exercise 17

Disable autocommit, `BEGIN` transaction, insert header and items, `COMMIT` if all succeed; catch errors and `ROLLBACK`. Test by failing an item insert and querying to confirm the header does not exist.

### Exercise 18

Emails cannot roll back when a database transaction rolls back. Insert an outbox event in the same transaction; a worker dispatches only after the event commits.

### Exercise 19

- `NULL`: reject if required.
- `-1`: reject.
- `0, 1, 99, 100`: accept.
- `101`: reject.
- `1.5`: reject if integer-only.
- `abc`: reject at parse/type validation.

Verify both API responses and database `CHECK` constraints.

### Exercise 20

Test Vietnamese text, emoji, combining marks, and 19/20/21 characters. PostgreSQL counts characters; SQL Server `VARCHAR` counts bytes while `NVARCHAR` counts UTF-16 code units; MySQL/Oracle depend on charset/length semantics; SQLite does not enforce `VARCHAR(n)` by default.

### Exercise 21

```sql
WHERE placed_at >= ?
  AND placed_at < ?
```

Bind `2026-05-01 00:00` and `2026-06-01 00:00` in the defined timezone. The exact `to` boundary is excluded.

### Exercise 22

The test must fail because a connection timeout does not prove the `CHECK` constraint works. Assert exact `SQLSTATE`/vendor code, operation, row count, and absence of persisted rows.

### Exercise 23

Only one update succeeds from 1 down to 0; the other affects 0 rows. The non-negative `quantity` invariant holds, backed by `CHECK`.

### Exercise 24

Define API field semantics explicitly: missing, `null`, and empty are three distinct states or normalized by policy at the application layer. On Oracle, empty strings cannot be stored distinctly like PostgreSQL; if distinction is required, store an extra flag/status.

### Exercise 25

Set up test schema and datasource; create fixture or transaction; call repository with a new email, `display_name` as `NULL`/empty per case, `BigDecimal`, and capture generated ID; query back to assert exact values/scale; test duplicate email and unique `SQLSTATE`; roll back or clean up fixtures. Run against the same engine/version as production.

---

## 29. Workflow for Designing Tests for a Repository Method

Before signing off on any database access method, verify:

1. **Input contract:** types, requiredness, null semantics, empty semantics, and ranges per field.
2. **SQL template:** fixed structure; driver-specific placeholders.
3. **Binding:** parameter order/names, SQL types, and how NULLs are bound.
4. **Dynamic structure:** table/column/order fragments strictly from allowlists.
5. **Constraints:** `NOT NULL`, `CHECK`, `UNIQUE`, and `FK` in the database.
6. **Transactions:** single statement vs. multi-step; rollback on failure.
7. **Outputs:** result sets, generated keys, row counts, or `RETURNING`/`OUTPUT`.
8. **Error mapping:** validation, constraint, timeout, deadlock, and bug handling.
9. **Test matrix:** valid, invalid, `NULL`, empty, min/max, Unicode, precision, and injection.
10. **Integration:** exact production driver, DBMS, and version.
11. **Concurrency:** unique races, lost updates, versioning, and retries.
12. **Observability:** correlation IDs, query fingerprints, error codes, row counts; mask sensitive data.

A method is thoroughly tested only when tests verify input handling, bound SQL execution, persisted database state, and post-error state.

## 30. Pre-Release Checklist

- [ ] Every value from requests, files, or queues is bound via the driver.
- [ ] Zero string formatting concatenating inputs into SQL.
- [ ] Placeholders match the dialect and exact ordering.
- [ ] `NULL`s are bound using typed NULL APIs.
- [ ] Decimals use exact types; never floats for money requiring exactness.
- [ ] `BIGINT` values suffer zero precision loss at the application layer.
- [ ] Missing, `NULL`, empty, and whitespace have explicit contracts.
- [ ] Dynamic identifiers, `ORDER BY`, and `IN` structures are allowlisted.
- [ ] Inputs undergo type, length, range, and timezone validation.
- [ ] Database constraints protect critical invariants.
- [ ] Tests cover `min`, `max`, `min-1`, `max+1`, zero, and negative numbers.
- [ ] Tests cover Unicode, whitespace, empty strings, and `NULL`.
- [ ] Tests cover SQL injection payloads bound safely as values.
- [ ] Tests verify generated keys, row counts, and read-back values.
- [ ] Tests assert exact `SQLSTATE`/vendor error codes.
- [ ] Tests cover transaction rollbacks and fixture cleanup.
- [ ] Concurrency tests use multiple connections for race conditions.
- [ ] No external side effects are emitted prior to commit.
- [ ] Tests run on the same DBMS/version and driver as production.
- [ ] Logs never leak secrets, PII, or unnecessary raw parameters.

## 31. Summary

Calling parameterized queries from applications forms the critical boundary between untrusted inputs and the database. SQL templates define structure; parameter binding transmits values; validation enforces business contracts; constraints provide final protection; and transactions govern atomicity.

Principles to uphold:

1. **Always bind values using driver APIs.** JDBC, Python DB-API, `psycopg`, `pyodbc`, and Node.js each have their own placeholders.
2. **Never use string formatting to inject values into SQL.** Manual escaping never replaces parameter binding.
3. **Identifiers are not values.** Tables, columns, `ORDER BY`, and keywords must come from allowlists and be quoted per DBMS.
4. **Distinguish missing, `NULL`, empty, and whitespace.** Especially when supporting `PATCH` APIs or multiple DBMSs.
5. **Bind exact types.** Use `BigDecimal`/`Decimal` for exact decimals, typed date/time objects for timestamps, and handle `BIGINT` carefully in JavaScript.
6. **Validate early, protect last.** Applications return clear errors; database constraints preserve invariants even when alternative write paths exist.
7. **Test both data and errors.** Assert read-back values, row counts, `SQLSTATE`, rollbacks, and transaction states.
8. **Test in the real environment.** Drivers, DBMSs, versions, collations, timezones, and SQL modes can all alter behavior.
9. **Test security and concurrency.** Parameterization blocks value-level injection, yet does not fix missing authorization, tenant leaks, or race conditions.
10. **Emit side effects only after commit.** Use a transactional outbox for reliable event publishing.

A secure repository takes more than valid SQL. It requires a crisp input contract, typed parameter binding, least-privilege permissions, and tests proving the database receives exact data across both normal and boundary cases.
