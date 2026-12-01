# Parameterized Queries and Prepared Statements

When an application calls SQL to look up users, query orders, update profiles, or record transactions, many values arrive from HTTP requests, forms, imported files, messages, or other services. The core question is: **which parts are SQL syntax decided by the developer, and which parts are untrusted external data?**

A **parameterized query** preserves that boundary by keeping **bind parameters** in the SQL structure while sending concrete values separately via the driver/API. The DBMS parses the SQL string as a command and consumes the bound values as typed data; it **never re-parses the data into keywords, quotes, operators, or SQL conditions**.

JDBC example:

```java
String sql = """
    SELECT user_id, email
    FROM demo_safe_users
    WHERE tenant_id = ? AND email = ?
    """;

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setInt(1, tenantId);
    ps.setString(2, emailFromRequest);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getInt("user_id"));
        }
    }
}
```

Even if `emailFromRequest` contains single quotes or characters resembling a SQL expression, it remains **a single email value** in the `email = ?` comparison.

However, **a prepared statement does not automatically solve every security problem**. It does not decide whether the caller is allowed to see another tenant's data, does not turn a column-name string into a valid identifier, does not block overly heavy queries, does not fix a `WHERE` clause missing key predicates, and does not replace transactions, validation, constraints, or least privilege.

> **Rule:** construct the **SQL statement structure** from trusted code and approved choices; pass **all variable values** through parameter-binding APIs with appropriate types. Then still verify authorization, result correctness, and performance.

This lesson belongs to **Database SQL → Permissions and Secure SQL**. Content uses PostgreSQL as the practice system, alongside examples in Java/JDBC, Python/psycopg, Node.js/pg, and MySQL, SQL Server, SQLite, and Oracle dialects—covering `LIKE`, `IN`, `NULL`, JSON, dynamic identifiers, batches, transactions, execution plans, checklists, and exercises.

## 1. SQL Injection Begins When Data Is Treated as Code

Look at an unsafe example:

```java
String sql =
    "SELECT user_id FROM users WHERE email = '" +
    emailFromRequest +
    "' AND tenant_id = " + tenantId;
```

The application opens quotes manually, inserts the entire email content, and closes quotes. If the email contains special characters that alter SQL syntax, data can be **interpreted as a condition or part of the statement**.

Example input solely for use in a test database:

```text
x' OR '1'='1
```

When concatenated into SQL as source code, that string can alter `WHERE` logic. This is the fundamental form of **SQL injection**: untrusted data mixed into SQL syntax territory.

### 1.1. Prepared Statements Keep Values in Their Place

Replace with:

```java
String sql =
    "SELECT user_id FROM users " +
    "WHERE email = ? AND tenant_id = ?";

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, emailFromRequest);
    ps.setInt(2, tenantId);
    // ps.executeQuery() ...
}
```

The driver knows `?` is **a value slot**, not a spot to splice in new SQL. If input is `x' OR '1'='1`, the database compares `email` against **that entire literal string**, never opening a new `OR` condition.

### 1.2. "Escaping Every Quote" Does Not Replace Binding

A surname like `O'Connor` or email like `o'connor@example.com` can be completely valid data. Forbidding quotes breaks legitimate user inputs without proving every SQL concatenation site is safe. Hand-rolled SQL escaping functions easily fail across different dialects, data types, and syntax contexts.

**Parameterization** enforces the syntax/data boundary; **validation** checks whether a value is valid per business rules. Both are necessary, and they do different jobs.

### 1.3. Practice Scope

Only test illustrative strings on a lab database or application you are authorized to operate. Never send injection-probing strings against unauthorized systems or data. The goal is designing code so **every input value remains data**, even strange inputs.

## 2. Terms to Distinguish

| Term | Meaning |
| --- | --- |
| **Parameterized query** | SQL with markers whose data is supplied separately via a binding API |
| **Bind parameter / bind variable** | A value bound to a marker such as `?`, `$1`, `:email` |
| **Client-side PreparedStatement** | Driver object/API managing parameters and execution |
| **SQL-level PREPARE** | Prepared statement stored by the DBMS for the session and re-executed by name |
| **Server-side prepared statement** | Server-retained prepared state via SQL or protocol, potentially reusable |
| **Plan cache** | Mechanism for reusing parse/execution plans per DBMS rules |

**Not every `Connection.prepareStatement()` call in JDBC creates a named PostgreSQL SQL `PREPARE name AS ...` object.** A driver may use the extended query protocol, unnamed statements, or promote to named server-side prepared statements based on thresholds/configuration. Binding safety **does not depend** on whether the server caches plans by name.

### 2.1. Prepared Statements Do Not Guarantee Faster Execution Every Time

Bind parameters reduce SQL injection risk caused by mixing values with code. Lower parse/plan overhead can be an extra benefit, though occasionally a **generic plan** fits skewed data distributions or rare parameter values poorly. Always measure on real workloads.

### 2.2. Bind Replaces Values, Not SQL Syntax

You can bind `user_id`, `email`, `status`, amounts, timestamps, and page limits in supporting DBMSs:

```sql
WHERE user_id = ?
WHERE created_at >= ?
WHERE status = ?
LIMIT ?
```

It cannot automatically interpret:

```sql
FROM ?
ORDER BY ?
SELECT ? FROM users
```

`FROM ?` does not pick a table name. `ORDER BY ?` generally sorts by **a constant/value expression**, not turning `"created_at DESC"` into a column name plus sort direction. `SELECT ?` returns a bound value, not a column named by that value.

## 3. Creating PostgreSQL Data for Practice

Run in a **dedicated PostgreSQL practice session**. `TEMP` tables exist only inside the session that creates them; if running JDBC/psycopg from another connection, create sample data on **that exact connection** or use a schema in an authorized lab database.

```sql
CREATE TEMP TABLE demo_safe_users (
    user_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    email TEXT NOT NULL,
    display_name TEXT NOT NULL,
    user_role TEXT NOT NULL CHECK (
        user_role IN ('ADMIN', 'EDITOR', 'VIEWER')
    ),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    nickname TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL,
    UNIQUE (tenant_id, user_id),
    UNIQUE (tenant_id, email)
);

CREATE TEMP TABLE demo_safe_orders (
    order_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('PAID', 'PENDING', 'CANCELED')
    ),
    amount NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    created_at TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (tenant_id, user_id)
        REFERENCES demo_safe_users (tenant_id, user_id)
);

INSERT INTO demo_safe_users
    (user_id, tenant_id, email, display_name, user_role,
     is_active, nickname, metadata, created_at)
VALUES
    (1,10,'an@example.com','An','ADMIN',TRUE,NULL,
     '{"language":"vi","tags":["staff","vip"]}'::jsonb,
     '2026-10-01 08:00:00+07'),
    (2,10,'binh@example.com','Binh','EDITOR',TRUE,'Binh',
     '{"language":"vi"}'::jsonb,
     '2026-10-02 09:00:00+07'),
    (3,10,'chi@example.com','Chi','VIEWER',TRUE,'',
     '{"language":null}'::jsonb,
     '2026-10-03 09:00:00+07'),
    (4,10,'o''connor@example.com','O''Connor','VIEWER',TRUE,NULL,
     '{}'::jsonb,
     '2026-10-04 09:00:00+07'),
    (5,10,'dung@example.com','Dung','VIEWER',FALSE,'Dung',
     '{"language":"en"}'::jsonb,
     '2026-10-05 09:00:00+07'),
    (6,10,'ha@example.com','Ha','EDITOR',TRUE,'Ha',
     '{"language":"vi","tags":["ops"]}'::jsonb,
     '2026-10-05 09:00:00+07'),
    (7,20,'an@example.com','An tenant 20','ADMIN',TRUE,NULL,
     '{"language":"en"}'::jsonb,
     '2026-10-06 09:00:00+07'),
    (8,20,'linh@example.com','Linh tenant 20','VIEWER',TRUE,NULL,
     '{}'::jsonb,
     '2026-10-07 09:00:00+07');

INSERT INTO demo_safe_orders
    (order_id, tenant_id, user_id, status, amount, created_at)
VALUES
    (101,10,1,'PAID',    100.00,'2026-10-10 08:00:00+07'),
    (102,10,1,'PENDING',  50.00,'2026-10-11 08:00:00+07'),
    (103,10,2,'PAID',    200.00,'2026-10-11 08:00:00+07'),
    (104,10,3,'PAID',     75.00,'2026-10-12 08:00:00+07'),
    (105,10,4,'CANCELED',  0.00,'2026-10-12 08:00:00+07'),
    (106,10,5,'PAID',    120.00,'2026-10-13 08:00:00+07'),
    (107,10,6,'PAID',    300.00,'2026-10-14 08:00:00+07'),
    (108,20,7,'PAID',    900.00,'2026-10-14 08:00:00+07'),
    (109,20,8,'PENDING',  20.00,'2026-10-15 08:00:00+07');
```

Inspect the data:

```sql
SELECT tenant_id, user_id, email, display_name, nickname, is_active
FROM demo_safe_users
ORDER BY tenant_id, user_id;

SELECT tenant_id, order_id, user_id, status, amount
FROM demo_safe_orders
ORDER BY order_id;
```

### 3.1. Edge Cases Built Into the Dataset

- Tenant **10** has users 1–6, where user 5 is **inactive**.
- Tenant **20** has users 7–8; both tenants share an `an@example.com` email.
- User 4's email contains a single quote: `o'connor@example.com`.
- Nicknames for users 1 and 4 are **SQL NULL**, while user 3's is an **empty string**.
- JSONB metadata has a JSON `null` in one field.
- Orders include PAID, PENDING, CANCELED, and varied amounts.

If the contract is "fetch active users of tenant 10," the exact result has **5 users**: 1, 2, 3, 4, 6. `PreparedStatement` neither adds the `is_active` filter automatically nor checks whether the client is authorized for tenant 10.

## 4. PostgreSQL SQL PREPARE and EXECUTE

SQL-level `PREPARE` names a statement in the **current session**:

```sql
PREPARE demo_find_user_by_email(INTEGER, TEXT) AS
SELECT user_id, email, display_name
FROM demo_safe_users
WHERE tenant_id = $1
  AND email = $2;
```

Here `$1` has type `INTEGER` and `$2` has type `TEXT`. They are consumed **as values**, not text spliced into SQL source.

Execute:

```sql
EXECUTE demo_find_user_by_email(10, 'an@example.com');
-- User 1.

EXECUTE demo_find_user_by_email(10, 'o''connor@example.com');
-- User 4.
```

**Note:** since this is hand-typed SQL in a console, the literal `o'connor@example.com` must use SQL literal syntax (`'o''connor@example.com'`). In real applications, use your driver's binding API—**never manually construct literals** like this.

### 4.1. A Value Looking Like a SQL Expression Remains a Value

PostgreSQL lets you write literals as dollar-quoted strings to make the boundary clear:

```sql
EXECUTE demo_find_user_by_email(
    10,
    $literal$x' OR '1'='1$literal$
);
-- Returns no user: the entire input is treated as an email string.
```

The structure of the PREPAREd SQL is never rewritten into an `OR` condition.

### 4.2. Viewing Prepared Statements

```sql
SELECT name, statement, parameter_types
FROM pg_prepared_statements
WHERE name = 'demo_find_user_by_email';
```

This view shows prepared statements in the **current session** per PostgreSQL's scope. It does not display parameterized queries from other connections.

Deallocate:

```sql
DEALLOCATE demo_find_user_by_email;
```

If you open an independent Session B, it **does not automatically have** the `demo_find_user_by_email` statement prepared in Session A.

### 4.3. Using Numeric Values

```sql
PREPARE demo_get_order(INTEGER, INTEGER) AS
SELECT order_id, user_id, amount
FROM demo_safe_orders
WHERE tenant_id = $1
  AND order_id = $2;

EXECUTE demo_get_order(10, 101);
DEALLOCATE demo_get_order;
```

With the demo table, the query returns one order with amount **100.00**. With tenant 20 and order 101, zero rows return. **Valid syntax and types** are necessary, yet permission to request tenant 20 must still be enforced by the app/DB.

## 5. Placeholders Differ Across Drivers and Dialects

| Environment | Common marker | Example |
| --- | --- | --- |
| PostgreSQL SQL-level PREPARE | `$1`, `$2` | `email = $2` |
| Java JDBC PreparedStatement | `?` | `email = ?` |
| Python psycopg | `%s`, `%(email)s` | `email = %s` |
| Node.js `pg` package | `$1`, `$2` | `email = $2` |
| MySQL driver | `?` | `email = ?` |
| SQLite | `?`, `?1`, `:email` | `email = :email` |
| SQL Server `sp_executesql` | `@email` | `email = @email` |
| Oracle driver | `:email`, `:1` per API | `email = :email` |

Never swap parameter markers carelessly across drivers. In particular, psycopg's `%s` is a **driver API** marker, **not** an invitation to use Python string formatting to interpolate emails before sending the query.

### 5.1. Do Not Put Parameter Markers Inside Quotes

Wrong:

```java
String sql = "SELECT user_id FROM users WHERE email = '?'";
```

`'?'` is merely a SQL string literal containing `?`, not a JDBC marker.

Right:

```java
String sql = "SELECT user_id FROM users WHERE email = ?";
ps.setString(1, email);
```

Likewise in PostgreSQL: `'$1'` is literal text, whereas unquoted `$1` in an expression slot is a parameter.

### 5.2. Markers Do Not Automatically Become Column Names

`SELECT ? AS input` returns a bound value aliased as `input`; it does not fetch a column named after that value. SQL identifiers must belong to query structure built from trusted choices.

## 6. Java/JDBC: Writing a Complete SELECT With PreparedStatement

Example of a reusable repository method:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class UserRepository {
    public record UserRow(int id, String email, String name) {}

    public static List<UserRow> findByEmail(
            Connection conn,
            int tenantId,
            String email
    ) throws SQLException {
        final String sql = """
            SELECT user_id, email, display_name
            FROM demo_safe_users
            WHERE tenant_id = ?
              AND is_active = TRUE
              AND email = ?
            ORDER BY user_id
            """;

        List<UserRow> rows = new ArrayList<>();
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setInt(1, tenantId);
            ps.setString(2, email);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    rows.add(new UserRow(
                        rs.getInt("user_id"),
                        rs.getString("email"),
                        rs.getString("display_name")
                    ));
                }
            }
        }
        return rows;
    }
}
```

Here:

1. SQL has two markers and a fixed structure.
2. `setInt(1, tenantId)` binds an integer.
3. `setString(2, email)` binds text.
4. `ResultSet` and `PreparedStatement` are closed via try-with-resources.
5. The caller owns the connection, so the repository **does not close** it if an external transaction manager needs to continue using it.

Java `record` requires a Java version supporting records. On older Java versions, use a regular data class. To run against `TEMP` tables, the connection must be the same session that created the sample tables.

### 6.1. JDBC Numbers Parameters Starting From 1

```java
ps.setInt(1, tenantId);
ps.setString(2, email);
```

It is not 0-indexed. Swapping parameter positions can cause type errors or silently return wrong rows if parameters share the same type.

### 6.2. Do Not Add Quotes Around Values

Wrong:

```java
ps.setString(2, "'" + email + "'");
```

The driver already transmits this as text; the code above searches for an email literally wrapped in **surrounding quotes**, not the original email.

### 6.3. Searching for an Email Containing a Quote

Call the method with:

```java
findByEmail(conn, 10, "o'connor@example.com");
```

In the lab, using the same session, the result is user 4. You do not need any special rule to alter quotes in input before binding.

## 7. PreparedStatement for INSERT, UPDATE, and DELETE

Parameterization applies to write operations as well.

### 7.1. Typed INSERT

```java
String sql = """
    INSERT INTO demo_safe_orders
        (order_id, tenant_id, user_id, status, amount, created_at)
    VALUES (?, ?, ?, ?, ?, ?)
    """;

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setInt(1, 200);
    ps.setInt(2, 10);
    ps.setInt(3, 1);
    ps.setString(4, "PENDING");
    ps.setBigDecimal(5, new java.math.BigDecimal("25.50"));
    ps.setObject(6, java.time.OffsetDateTime.now());
    int inserted = ps.executeUpdate();
    if (inserted != 1) {
        throw new SQLException("Expected exactly one inserted order");
    }
}
```

This snippet illustrates lab DB usage. `BigDecimal` represents exact decimal amounts; `OffsetDateTime` requires JDBC driver support for mapping `TIMESTAMPTZ` appropriately.

### 7.2. UPDATE With Tenant Condition

```java
String sql = """
    UPDATE demo_safe_users
    SET nickname = ?
    WHERE tenant_id = ?
      AND user_id = ?
    """;

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, nickname);
    ps.setInt(2, tenantId);
    ps.setInt(3, userId);
    int changed = ps.executeUpdate();
    if (changed != 1) {
        throw new SQLException("Expected one updated user");
    }
}
```

An UPDATE affecting **0 rows** is valid SQL—for instance, no matching user or wrong tenant. An UPDATE affecting more than one row signals broken logic/keys if business rules require exactly one. **Prepared statements do not automatically verify row counts or permissions.**

### 7.3. DELETE With Status Guard

```java
String sql = """
    DELETE FROM demo_safe_orders
    WHERE tenant_id = ?
      AND order_id = ?
      AND status = ?
    """;

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setInt(1, tenantId);
    ps.setInt(2, orderId);
    ps.setString(3, "CANCELED");
    int deleted = ps.executeUpdate();
}
```

If deleting paid orders is forbidden, a DELETE that binds `order_id` safely yet **omits the `status` condition** is still a serious bug. Binding prevents user input from altering structure; it does not choose the **right business structure** on its own.

## 8. Python/psycopg: Passing Values as a Separate Argument to execute

In psycopg (e.g., psycopg 3 API):

```python
import psycopg

with psycopg.connect(
    "dbname=training user=training_user"
) as conn:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT user_id, email, display_name
            FROM demo_safe_users
            WHERE tenant_id = %s
              AND email = %s
            """,
            (10, "an@example.com"),
        )
        for row in cur.fetchall():
            print(row)
```

This connection string is illustrative, never a reason to hardcode passwords or production credentials. When using `TEMP` tables, table-creation SQL must run on **the same connection**.

### 8.1. Do Not Use f-strings or Python Formatting to Insert Values

Unsafe:

```python
sql = f"SELECT * FROM users WHERE email = '{email_from_request}'"
cur.execute(sql)
```

Use instead:

```python
cur.execute(
    "SELECT * FROM users WHERE email = %s",
    (email_from_request,),
)
```

The trailing comma in `(email_from_request,)` creates a one-element tuple. Writing `(email_from_request)` is just a parenthesized expression, not a tuple.

### 8.2. Do Not Wrap %s in Quotes

Wrong:

```python
cur.execute(
    "SELECT * FROM users WHERE email = '%s'",
    (email,),
)
```

Right:

```python
cur.execute(
    "SELECT * FROM users WHERE email = %s",
    (email,),
)
```

### 8.3. Psycopg and Dynamic Identifiers

Psycopg provides `psycopg.sql.Identifier` for quoting identifiers:

```python
from psycopg import sql

allowed_columns = {"email", "display_name", "created_at"}
if requested_column not in allowed_columns:
    raise ValueError("Unsupported column")

stmt = sql.SQL(
    "SELECT user_id, email FROM demo_safe_users "
    "WHERE tenant_id = %s ORDER BY {}"
).format(sql.Identifier(requested_column))

cur.execute(stmt, (10,))
```

**Identifier quoting** keeps SQL syntax valid; the **allowlist** decides which columns the caller is permitted to use. Never use `Identifier(user_input)` alone while skipping permission checks and column allowlists.

## 9. Node.js With pg: Parameters $1, $2

With the `pg` package:

```javascript
const sql = [
  "SELECT user_id, email, display_name",
  "FROM demo_safe_users",
  "WHERE tenant_id = $1",
  "AND is_active = TRUE",
  "AND email = $2"
].join(" ");

const result = await pool.query(sql, [tenantId, emailFromRequest]);
console.log(result.rows);
```

`[tenantId, emailFromRequest]` is the array of values bound to `$1` and `$2`.

Do not concatenate input:

```javascript
const sql = "SELECT * FROM users WHERE email = '" +
            emailFromRequest + "'";
await pool.query(sql);
```

### 9.1. Named Queries

```javascript
const result = await client.query({
  name: "safe-find-user-v1",
  text: [
    "SELECT user_id, email",
    "FROM demo_safe_users",
    "WHERE tenant_id = $1 AND email = $2"
  ].join(" "),
  values: [tenantId, emailFromRequest],
});
```

In `pg`, a named query can be reused by the driver/server on **that specific connection**. Never generate a new query name per email, as that bloats prepared statements with zero added security benefit.

### 9.2. Transactions Must Use the Same Client

Never call `pool.query("BEGIN")` and hope subsequent `pool.query(...)` calls land on the same connection. Each pool call may pick a different client. Better:

```javascript
const client = await pool.connect();
try {
  await client.query("BEGIN");
  await client.query(
    "UPDATE demo_safe_users SET nickname = $1 WHERE tenant_id = $2 AND user_id = $3",
    [nickname, tenantId, userId]
  );
  await client.query("COMMIT");
} catch (err) {
  try {
    await client.query("ROLLBACK");
  } catch (rollbackError) {
    // Log safely without masking the original error.
  }
  throw err;
} finally {
  client.release();
}
```

This is a minimal pattern. If the connection drops right at `COMMIT`, commit outcome may be ambiguous; critical systems need idempotency and reconciliation. Prepared statements and transactions solve **two independent problems**.

## 10. Binding the Right Data Types

| Data | Recommended JDBC | Notes |
| --- | --- | --- |
| Integer ID | `setInt`, `setLong` | Check bounds and permissions |
| Text | `setString` | Unicode, length, collation |
| Monetary amount | `setBigDecimal` | Precision/scale/rounding |
| Boolean | `setBoolean` | Distinct from string `"true"` |
| DATE | `setObject(LocalDate)` per driver | Calendar date differs from instant |
| TIMESTAMPTZ | `setObject(OffsetDateTime)` per driver | Timezone and range |
| SQL NULL | `setNull(index, Types.XXX)` | Type must be unambiguous in context |
| Array | `createArrayOf`, `setArray` | Not a CSV string |
| JSON/JSONB | Serialize JSON, cast or typed binder | Validate JSON schema separately |
| Binary | `setBytes`/stream | Enforce size limits |

### 10.1. Avoid Passing Decimals Arbitrarily Through double

```java
ps.setBigDecimal(1, new java.math.BigDecimal("25.50"));
```

represents exact decimal amounts, avoiding rounding inaccuracies introduced when constructing `BigDecimal` from `double`. Binding still must pair with `CHECK` constraints and monetary bounds.

### 10.2. Timestamps Must Carry Timezone Meaning

```sql
PREPARE demo_created_after(TIMESTAMPTZ) AS
SELECT order_id, created_at
FROM demo_safe_orders
WHERE created_at >= $1;

EXECUTE demo_created_after('2026-10-11 00:00:00+07');
DEALLOCATE demo_created_after;
```

Do not treat `"2026-10-11"` as having a self-evident timezone instant. For business date ranges, specify the timezone and compute exact start/end instants.

### 10.3. Value Parameters Are Not Unlimited Type Coercion

A `TEXT` value exceeding application limits or a number overflowing column bounds will still error out, even when safely bound against injection. Type and range validation remain mandatory.

## 11. SQL NULL and Bound Values

In SQL, `nickname = NULL` does not evaluate TRUE for NULL nicknames. It evaluates to `UNKNOWN`, and `WHERE` filters out non-TRUE rows. Binding SQL NULL **does not alter three-valued logic**.

```sql
PREPARE demo_nickname_equals(TEXT) AS
SELECT user_id, nickname
FROM demo_safe_users
WHERE tenant_id = 10
  AND nickname = $1
ORDER BY user_id;

EXECUTE demo_nickname_equals(NULL);
-- Does not return users whose nickname is SQL NULL.

DEALLOCATE demo_nickname_equals;
```

To filter for NULL:

```sql
SELECT user_id, nickname
FROM demo_safe_users
WHERE tenant_id = 10
  AND nickname IS NULL;
-- Users 1 and 4.
```

### 11.1. PostgreSQL IS NOT DISTINCT FROM

Null-safe comparison:

```sql
PREPARE demo_nickname_nullable(TEXT) AS
SELECT user_id, nickname
FROM demo_safe_users
WHERE tenant_id = 10
  AND nickname IS NOT DISTINCT FROM $1
ORDER BY user_id;

EXECUTE demo_nickname_nullable(NULL);
-- Users 1 and 4.

EXECUTE demo_nickname_nullable('');
-- User 3: nickname is an empty string.

DEALLOCATE demo_nickname_nullable;
```

The expressions `= $1` and `IS NOT DISTINCT FROM $1` **are not equivalent when the parameter is NULL**.

### 11.2. JDBC setNull

```java
if (nickname == null) {
    ps.setNull(1, java.sql.Types.VARCHAR);
} else {
    ps.setString(1, nickname);
}
```

`setNull` binds a **typed SQL NULL value**; it does not rewrite `= ?` into `IS NULL`. Choose the SQL predicate matching your contract.

### 11.3. Three Filter States in an API

A PATCH or search API may distinguish:

- **Omitted `nickname`**: do not filter or do not update the field.
- **Explicit `nickname: null`**: match or set SQL NULL per contract.
- **Explicit `nickname: ""`**: match or set empty string.

If deserialization collapses the first two states into one Java `null`, a prepared statement cannot recover the distinction. Preserve a **field-presence flag** or use a request type representing all three states explicitly.

## 12. LIKE, ILIKE, and Wildcards

Parameterization stops SQL injection, yet **does not strip wildcard meaning from `%` and `_` inside LIKE**.

```sql
PREPARE demo_search_name(TEXT) AS
SELECT user_id, display_name
FROM demo_safe_users
WHERE tenant_id = 10
  AND display_name ILIKE $1
ORDER BY user_id;

EXECUTE demo_search_name('%an%');
DEALLOCATE demo_search_name;
```

`ILIKE` is PostgreSQL's case-insensitive matching syntax subject to collation rules. Inside a pattern, `%` matches any sequence and `_` matches a single character.

### 12.1. Matching Literal Text Requires Separate LIKE Escaping

If a user types `50%` wanting to find the literal percent sign, binding `%` into LIKE is not enough: `%` remains a wildcard.

One approach using `!` as the escape character:

```java
static String escapeLike(String text) {
    return text
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

String sql = """
    SELECT user_id, display_name
    FROM demo_safe_users
    WHERE tenant_id = ?
      AND display_name ILIKE ? ESCAPE '!'
    ORDER BY user_id
    """;

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setInt(1, tenantId);
    ps.setString(2, "%" + escapeLike(searchText) + "%");
    // ps.executeQuery()...
}
```

Here the application intentionally adds `%` at both ends for substring matching while escaping `!`, `%`, and `_` inside user input as literals. **LIKE wildcard escaping** is completely different from **SQL string-literal escaping**; parameter binding already protects the code/data boundary.

### 12.2. Prefix Search vs. Contains Search

`LIKE 'abc%'` can use certain indexes far better than `LIKE '%abc%'`, depending on DBMS, collation, operator class, and plan. Never switch contains search to prefix search solely for speed if business requirements demand substring matching.

### 12.3. Regex Also Has Metacharacters

If an API supports regex search, bound data still carries **regex semantics**, even though it cannot alter SQL structure. To search literal regex text, escape regex metacharacters; to allow user patterns, enforce length, complexity, and timeout limits to prevent heavy queries.

## 13. IN With Lists of Multiple IDs

A single placeholder does not turn CSV text into three values.

Logically broken:

```java
String sql = "SELECT user_id FROM users WHERE user_id IN (?)";
ps.setString(1, "1,2,4");
```

The driver treats `"1,2,4"` as **one string**; the database does not split it into three integers inside `IN`.

### 13.1. PostgreSQL = ANY With an Array

```sql
PREPARE demo_find_ids(INTEGER, INTEGER[]) AS
SELECT user_id, email
FROM demo_safe_users
WHERE tenant_id = $1
  AND user_id = ANY($2)
ORDER BY user_id;

EXECUTE demo_find_ids(10, ARRAY[1,2,4]::INTEGER[]);
-- Users 1, 2, 4.

EXECUTE demo_find_ids(10, ARRAY[]::INTEGER[]);
-- Zero rows.

DEALLOCATE demo_find_ids;
```

`= ANY(empty_array)` matches zero rows under normal semantics. If the array contains NULL or the array itself is SQL NULL, comparison results can be `UNKNOWN`; understand three-valued logic.

### 13.2. JDBC PostgreSQL Arrays

```java
String sql = """
    SELECT user_id, email
    FROM demo_safe_users
    WHERE tenant_id = ?
      AND user_id = ANY(?::integer[])
    ORDER BY user_id
    """;

java.sql.Array idsArray =
    conn.createArrayOf("integer", new Object[] {1, 2, 4});
try {
    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setInt(1, 10);
        ps.setArray(2, idsArray);
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getInt("user_id"));
            }
        }
    }
} finally {
    idsArray.free();
}
```

Support for `java.sql.Array` and cast syntax depends on the driver. Never concatenate IDs into SQL.

### 13.3. Generating Marker Count in Code, Then Binding Each Value

```java
List<Integer> ids = List.of(1, 2, 4);
if (ids.isEmpty()) {
    // An API returning a List can return an empty list right here.
}

String placeholders = String.join(
    ", ", java.util.Collections.nCopies(ids.size(), "?")
);
String sql =
    "SELECT user_id FROM demo_safe_users " +
    "WHERE tenant_id = ? AND user_id IN (" + placeholders + ")";

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setInt(1, tenantId);
    for (int i = 0; i < ids.size(); i++) {
        ps.setInt(i + 2, ids.get(i));
    }
    // executeQuery()...
}
```

**This is a fragment**: when the list is empty, return empty immediately or take another query branch, because `IN ()` is invalid in many DBMSs. Here the SQL string concatenates **only code-generated `?` markers**, never user values. Cap list size and parameter count to avoid huge queries; for large lists, consider staging or table-valued parameters per DBMS.

### 13.4. NOT IN and NULL

`NOT IN` when the list or subquery contains NULL can yield `UNKNOWN` for non-matching values. `NOT EXISTS` with an explicit correlated condition is an option for "no matching row exists," though the two are **not always equivalent** without checking NULL semantics on both sides.

## 14. Dynamic ORDER BY: Do Not Bind Column Names

An API lets clients choose:

```text
sortBy = created
sortDirection = desc
```

Unsafe:

```java
String sql = "SELECT ... FROM users ORDER BY " +
             sortBy + " " + sortDirection;
```

Nor can you write `ORDER BY ?`, bind `"created_at DESC"`, and expect the database to parse that value as sorting syntax.

### 14.1. Use an Allowlist Mapping Choices

```java
static String sortColumn(String requested) {
    return switch (requested) {
        case "email" -> "email";
        case "name" -> "display_name";
        case "created" -> "created_at";
        default -> throw new IllegalArgumentException("Unsupported sort");
    };
}

static String sortDirection(String requested) {
    return switch (requested) {
        case "asc" -> "ASC";
        case "desc" -> "DESC";
        default -> throw new IllegalArgumentException("Unsupported direction");
    };
}

String order = sortColumn(requestedSort) + " " +
               sortDirection(requestedDirection);
String sql =
    "SELECT user_id, email, display_name FROM demo_safe_users " +
    "WHERE tenant_id = ? AND is_active = ? " +
    "ORDER BY " + order + ", user_id ASC LIMIT ?";

if (requestedLimit < 1 || requestedLimit > 100) {
    throw new IllegalArgumentException("Limit out of range");
}

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setInt(1, tenantId);
    ps.setBoolean(2, true);
    ps.setInt(3, requestedLimit);
    // executeQuery()...
}
```

Only **fixed, code-defined SQL fragments** are concatenated here. Tenant, active, and limit values remain bound.

### 14.2. Valid Identifiers Are Not Necessarily Authorized

Even if a column name is properly quoted, an API must not let callers sort or filter by `password_hash`, `secret_note`, or internal columns outside the contract. **An allowlist is a business and authorization decision**, not just syntax escaping.

### 14.3. Pagination Needs a Tie-Breaker

If multiple users share `created_at`, `ORDER BY created_at DESC LIMIT 10` can pick different rows when plans change. Adding a unique `user_id ASC` tie-breaker makes ordering deterministic on a given snapshot. Parameter binding does not stabilize pagination on its own.

## 15. Dynamic Table/Schema Names Are Not Values

`FROM ?` in JDBC or `FROM $1` in PostgreSQL SQL PREPARE does not substitute a table name. A table name is a **SQL identifier that the parser resolves in command structure**.

When multiple reporting tables are genuinely needed:

1. Prefer a single stable schema, partitioning, or views when appropriate.
2. Map business keys like `"monthly"` to fixed, code-controlled table/view names.
3. Use your dialect's identifier-quoting API.
4. Check authorization to select that table, not just valid identifier syntax.
5. Continue binding all WHERE/LIMIT values.

### 15.1. Identifier Quoting Does Not Replace Allowlists

In PostgreSQL, `format('%I', identifier)` and `quote_ident` quote identifiers syntactically. Yet **quoting a sensitive column name** still yields valid SQL. For business safety, you need an **allowlist** deciding which columns callers may request.

### 15.2. Never Build Multi-Tenant SQL With Table Names From Requests

Designs creating `users_tenant_10` and `users_tenant_20` and pulling suffixes from HTTP requests raise scope-error and SQL injection risks if name assembly is unchecked. Often a `tenant_id` column, RLS/permissions, partitioning, or explicit server-side mapping is preferable.

## 16. PL/pgSQL: EXECUTE Dynamic SQL With USING

Dynamic SQL is occasionally required, but identifiers and values must be handled separately:

```sql
DO $$
DECLARE
    v_column TEXT := 'email';
    v_value TEXT := 'an@example.com';
    v_tenant INTEGER := 10;
    v_count BIGINT;
BEGIN
    IF v_column NOT IN ('email', 'display_name') THEN
        RAISE EXCEPTION 'Unsupported column: %', v_column;
    END IF;

    EXECUTE format(
        'SELECT COUNT(*) FROM demo_safe_users
         WHERE tenant_id = $1 AND %I = $2',
        v_column
    )
    INTO v_count
    USING v_tenant, v_value;

    RAISE NOTICE 'Count: %', v_count;
END;
$$;
```

In this example:

- `format('%I', v_column)` produces a properly quoted identifier.
- `IF v_column NOT IN (...)` restricts permitted identifiers.
- `$1`, `$2` sit **inside the dynamic SQL string** handled by PL/pgSQL `EXECUTE ... USING`.
- `USING` supplies **values** without concatenating them into command text.

### 16.1. Two Kinds of EXECUTE in PostgreSQL

**SQL-level:**

```sql
PREPARE demo_q(INTEGER) AS
SELECT user_id FROM demo_safe_users WHERE tenant_id = $1;
EXECUTE demo_q(10);
DEALLOCATE demo_q;
```

**PL/pgSQL:**

```text
EXECUTE command_string INTO result USING value1, value2;
```

Do not mix the two syntaxes. `EXECUTE prepared_name USING ...` is not PostgreSQL's SQL-level PREPARE/EXECUTE form.

### 16.2. Avoid format('%s', input) for Values

`format('%I', ...)` is for identifiers, and `format('%L', ...)` quotes literals, yet when values can be bound via `USING`, **prefer USING**. `format('%s', user_input)` inserts raw text and reopens injection risk.

### 16.3. SECURITY DEFINER and search_path

A PostgreSQL `SECURITY DEFINER` function can execute with the owner's privileges. If it builds dynamic SQL from input, lets callers pick arbitrary tables, or relies on an uncontrolled `search_path`, the impact can exceed the caller's privileges.

When high-privilege functions are truly necessary, restrict owner privileges, pin `search_path`, schema-qualify relevant objects, allowlist identifiers, bind values, verify business authorization, and test untrusted inputs.

## 17. Parameterizing JSON/JSONB

An HTTP request may send:

```json
{
  "language": "vi",
  "tags": ["staff", "vip"],
  "note": "Has a quote ' in text"
}
```

Unsafe:

```java
String sql = "UPDATE users SET metadata = '" +
             jsonRaw + "' WHERE user_id = " + userId;
```

With PostgreSQL JDBC, you can bind a JSON string and cast explicitly:

```java
String sql = """
    UPDATE demo_safe_users
    SET metadata = CAST(? AS jsonb)
    WHERE tenant_id = ?
      AND user_id = ?
    """;

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, jsonRaw);
    ps.setInt(2, tenantId);
    ps.setInt(3, userId);
    int changed = ps.executeUpdate();
}
```

The driver keeps `jsonRaw` as data; PostgreSQL validates JSON syntax when casting to JSONB.

### 17.1. Valid JSON Is Not a Valid Business Schema

JSON:

```json
{"language": 42, "tags": "not-an-array"}
```

is syntactically valid JSON yet breaks business types. Parameterization does not ensure `language` is a string or `tags` is an array. Schema validation, constraints, and field authorization are still required.

### 17.2. SQL NULL Differs From JSON null

`NULL::jsonb` is **SQL NULL**, while `'null'::jsonb` is a **JSON null value**. Binding SQL NULL into a `NOT NULL` JSONB column triggers a constraint error; binding the JSON string `"null"` and casting stores a JSON null rather than SQL NULL. Distinguish both per contract.

### 17.3. Client-Supplied JSON Paths

If an API permits updating `metadata.some_path`, users still must not be allowed to target `roles`, `is_admin`, `permissions`, or sensitive keys merely because the new value is bound. Validate permitted paths, structural types, authorization, and depth/size limits.

## 18. LIMIT/OFFSET and Timestamps Are Also Values

In PostgreSQL:

```sql
PREPARE demo_order_page(
    INTEGER, TEXT, TIMESTAMPTZ, TIMESTAMPTZ,
    INTEGER, INTEGER
) AS
SELECT order_id, amount, created_at
FROM demo_safe_orders
WHERE tenant_id = $1
  AND status = $2
  AND created_at >= $3
  AND created_at < $4
ORDER BY created_at DESC, order_id DESC
LIMIT $5 OFFSET $6;

EXECUTE demo_order_page(
    10,
    'PAID',
    '2026-10-10 00:00:00+07',
    '2026-10-15 00:00:00+07',
    3,
    0
);

DEALLOCATE demo_order_page;
```

Status, tenant, timestamp bounds, and limit/offset slots are all **values** and can be bound in PostgreSQL.

### 18.1. Parameterization Does Not Replace Resource Limits

An input `LIMIT 100000000` binds safely yet forces the server to process huge amounts of data. Enforce caps on **page size**, search pattern length, IN-list item count, maximum offset/rate limits, and query timeouts.

### 18.2. Half-Open Date Ranges

`created_at >= start AND created_at < end` usually suits date intervals `[start, end)` to avoid misclassifying events at exact midnight on the next day. Compute `start`/`end` in the exact business timezone, especially across DST transitions or when storing `TIMESTAMPTZ`.

### 18.3. Keyset Pagination

```sql
PREPARE demo_keyset(INTEGER, TIMESTAMPTZ, INTEGER, INTEGER) AS
SELECT order_id, created_at, amount
FROM demo_safe_orders
WHERE tenant_id = $1
  AND (created_at, order_id) < ($2, $3)
ORDER BY created_at DESC, order_id DESC
LIMIT $4;

EXECUTE demo_keyset(
    10, '2026-10-14 08:00:00+07', 107, 5
);

DEALLOCATE demo_keyset;
```

Cursors are **typed values**, while sort key lists remain fixed SQL structure. Keyset pagination often outperforms large OFFSETs, though concurrent edits between pages still need defined semantics.

## 19. Batch Execution With PreparedStatement

One `PreparedStatement` can accept multiple **parameter sets**:

```java
String sql = """
    INSERT INTO demo_safe_orders
        (order_id, tenant_id, user_id, status, amount, created_at)
    VALUES (?, ?, ?, ?, ?, ?)
    """;

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    for (OrderInput o : inputs) {
        ps.setInt(1, o.orderId());
        ps.setInt(2, o.tenantId());
        ps.setInt(3, o.userId());
        ps.setString(4, o.status());
        ps.setBigDecimal(5, o.amount());
        ps.setObject(6, o.createdAt());
        ps.addBatch();
    }
    int[] affected = ps.executeBatch();
}
```

This snippet assumes `OrderInput` and `inputs` exist, and is not a standalone Java program. Batching cuts network round trips, but **does not automatically make the whole batch an all-or-nothing transaction**.

### 19.1. Transactions for Batches

```java
boolean oldAutoCommit = conn.getAutoCommit();
try {
    conn.setAutoCommit(false);
    // Execute prepared batch and related statements.
    conn.commit();
} catch (SQLException ex) {
    try {
        conn.rollback();
    } catch (SQLException rollbackError) {
        ex.addSuppressed(rollbackError);
    }
    throw ex;
} finally {
    conn.setAutoCommit(oldAutoCommit);
}
```

**Note:** toggling autocommit while a transaction is still open can trigger an implicit commit per the JDBC contract; ensure transactions terminate cleanly. If the connection fails right at `COMMIT`, commit status may be uncertain; never blindly reuse a broken connection. Inside managed transaction frameworks, repositories usually **do not touch autocommit directly**.

### 19.2. Mid-Batch Failures

How a driver reports update counts, halts or continues on batch errors, and handles partial rollbacks varies by driver, DBMS, and transaction state. Never assume "everything committed" just because `executeBatch()` was called. Enforce constraints, verify row counts, wrap in transactions, and apply retries/idempotency as required.

### 19.3. Very Large Volumes

`INSERT ... SELECT`, bulk loaders, staging tables, or PostgreSQL `COPY` can outperform repeated statement executions at large scale. Even those ingestion paths still require schema validation, proper permissions, resource bounds, and injection defenses for any **dynamic SQL** involved.

## 20. Prepared Statements and Execution Plans

Bind parameters can reduce parse/plan overhead across repeated runs, depending on engine and driver. Still, query speed depends on indexes, statistics, joins, sorts, I/O, row counts, locks, network, and parameter values.

### 20.1. PostgreSQL EXPLAIN EXECUTE

```sql
PREPARE demo_orders_for_tenant(INTEGER, TEXT) AS
SELECT order_id, amount
FROM demo_safe_orders
WHERE tenant_id = $1
  AND status = $2
ORDER BY order_id;

EXPLAIN EXECUTE demo_orders_for_tenant(10, 'PAID');

EXPLAIN (ANALYZE, BUFFERS)
EXECUTE demo_orders_for_tenant(10, 'PAID');

DEALLOCATE demo_orders_for_tenant;
```

`EXPLAIN EXECUTE` shows the estimated plan; `EXPLAIN (ANALYZE, BUFFERS) EXECUTE` **actually executes the SELECT query** to record real timings, rows, and buffers.

### 20.2. Generic vs. Custom Plans

PostgreSQL can choose:

- **Custom plan:** planned with the specific parameter values.
- **Generic plan:** a single plan reused across many parameter values.

When tenant 10 has 10 million rows while tenant 20 has a few dozen, data skew can make one plan great for one value and terrible for another. `plan_cache_mode` (`auto`, `force_custom_plan`, `force_generic_plan`) is an advanced PostgreSQL tuning/diagnostic knob; never alter production config without representative benchmarks.

### 20.3. Server-Side Lifecycle

Prepared statements generally live at the **connection/session** scope. Connection pooling/reconnects, driver prepare thresholds, schema changes, and invalidation all affect caching. Creating a uniquely named statement per email or per request wastes resources instead of optimizing anything.

### 20.4. SQL Server Parameter Sniffing

SQL Server has plan-caching and parameter-sensitivity behaviors commonly known as **parameter sniffing**. When a query is fast for one input and slow for another, inspect actual plans, data skew, statistics, Query Store, and version-specific features. Never revert to concatenating user-input literals to "fix" plans, as that reintroduces SQL injection.

### 20.5. EXPLAIN ANALYZE on DML

`EXPLAIN ANALYZE UPDATE ...` in PostgreSQL **actually executes the UPDATE**. When measuring DML in a lab database, wrap it in a transaction with `ROLLBACK` when appropriate, noting that rollback does not undo external side effects. Never run destructive DML measurements on production systems just to view a plan.

## 21. Indexes, Predicates, and Parameterization

In the PostgreSQL lab:

```sql
CREATE INDEX idx_demo_safe_user_tenant_email
ON demo_safe_users (tenant_id, email);

CREATE INDEX idx_demo_safe_orders_tenant_status_time
ON demo_safe_orders (tenant_id, status, created_at DESC);
```

Check the plan:

```sql
PREPARE demo_search_users(INTEGER, TEXT) AS
SELECT user_id, display_name
FROM demo_safe_users
WHERE tenant_id = $1
  AND email = $2;

EXPLAIN EXECUTE demo_search_users(10, 'an@example.com');
DEALLOCATE demo_search_users;
```

With only eight users in the table, PostgreSQL may pick a Seq Scan because it is cheaper than an index lookup. That does not mean indexes or binding are useless on large datasets.

### 21.1. Functions on Columns Can Change Index Usage

```sql
WHERE lower(email) = lower($1)
```

is not identical to:

```sql
WHERE email = $1
```

regarding case sensitivity, and may require an expression index or matching collation. Never drop `lower` just to hit a plain index if requirements call for case-insensitive matching.

### 21.2. Never Drop Tenant Filters for Faster Plans

`WHERE email = $1` may run fast yet return tenant 20's row when input matches tenant 10 if the caller lacks access. A query safe from injection can still be an **authorization flaw**.

## 22. SQL Injection Differs From Broken Object Level Authorization

Query:

```sql
SELECT user_id, email
FROM demo_safe_users
WHERE user_id = $1;
```

can be fully parameterized, yet a user can still supply another account's `user_id`. If business logic skips permission checks, that is **Broken Object Level Authorization (BOLA/IDOR)**, not SQL injection.

### 22.1. Tenant Comes From the Authenticated Principal

```sql
SELECT user_id, email
FROM demo_safe_users
WHERE tenant_id = $1
  AND user_id = $2;
```

`tenant_id` must come from an **authenticated, authorized principal**, never blindly trusted from a client request body or query string. Binding `tenant_id = 20` only guarantees 20 is treated as data, not that the caller is allowed to view tenant 20.

### 22.2. Least Database Privileges

- Read-only roles do not need `DROP TABLE`, `ALTER ROLE`, or access to every sensitive table.
- Application roles must not be superuser.
- Grant SELECT/INSERT/UPDATE/DELETE tightly per feature.
- Load credentials from a secure secrets mechanism; never hardcode passwords in source code.
- Audit raw SQL and stored procedure paths alongside parameterized queries.

### 22.3. PostgreSQL Row-Level Security

RLS lets you attach policies restricting which rows a user/role can read or modify. It supplements authorization—it does not turn on automatically just because queries use prepared statements. Understand owner/bypass rules, session settings, connection pools, policies, and tenant context before deploying to production.

### 22.4. Constraints and Transactions

`CHECK`, `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, and transactions enforce data invariants, while parameterization protects syntax boundaries. A funds-transfer operation can use safe bindings yet still corrupt data if it skips balance checks, debit/credit row counts, or committing on the right connection.

## 23. Second-Order SQL Injection

Untrusted input can be **stored safely in the database** and later read out by a job and concatenated into SQL:

```text
Request sends report_column
       |
       v
INSERT config(report_column) using bind -> safe on write
       |
       v
Nightly job reads back report_column
       |
       v
Concatenates into "ORDER BY " + report_column
       |
       v
Risk: DB data is parsed as SQL syntax
```

This is a form of **second-order injection**. Simply sitting inside a table does not turn user data into safe SQL code.

Countermeasures:

1. Store a **business key** like `"sort_created"` instead of a raw SQL fragment.
2. Map the key to a fixed fragment via an allowlist when used.
3. Verify authorization at job execution time.
4. Bind all remaining values.
5. Never rely on earlier input validation as the sole defense.

## 24. ORMs and Query Builders: Audit Raw Query APIs

An ORM binds values automatically in standard repository methods, yet:

```text
rawQuery("SELECT ... WHERE email = '" + email + "'")
```

still introduces injection risk. Use the ORM or query builder's true parameter-binding APIs. Watch carefully for APIs named `raw`, `literal`, `unsafe`, template strings, or helper utilities concatenating SQL.

### 24.1. Named Parameters

Many frameworks use forms like:

```sql
SELECT user_id, email
FROM demo_safe_users
WHERE tenant_id = :tenantId
  AND email = :email;
```

This is **framework/driver** syntax, not PostgreSQL's SQL-level `PREPARE` syntax typed directly in psql. The framework translates named parameters into underlying bindings; values still must be supplied through the framework's bind API.

### 24.2. Upstream Literal Splicing Breaks Downstream Boundaries

A query may pass through a template engine, an ORM, and JDBC. If an upstream layer concatenates user input into SQL text before a downstream layer calls `prepareStatement`, using `PreparedStatement` at the end **does not convert already-spliced text back into a bound value**. Trace data flow all the way from request to final execution.

### 24.3. Stored Procedures Are Not Immune

A high-privilege stored procedure can contain unsafe dynamic SQL. Even when the frontend calls the procedure with a prepared statement, internal dynamic SQL inside the procedure can still splice input into syntax. Audit **every dynamic SQL boundary**, not just HTTP endpoints.

## 25. MySQL Prepared Statements

MySQL drivers typically bind `?`:

```javascript
const [rows] = await mysqlConnection.execute(
  "SELECT user_id, email FROM users WHERE tenant_id = ? AND email = ?",
  [tenantId, emailFromRequest]
);
```

This uses a `mysql2`-style API, not the `pg` package.

### 25.1. MySQL SQL-Level PREPARE

```sql
SET @tenant_id = 10;
SET @email_value = 'an@example.com';

PREPARE stmt_find_user FROM
    'SELECT user_id, email
     FROM users
     WHERE tenant_id = ? AND email = ?';

EXECUTE stmt_find_user USING @tenant_id, @email_value;
DEALLOCATE PREPARE stmt_find_user;
```

This is MySQL syntax on a hypothetical `users` table and will not run on PostgreSQL `TEMP` tables. Session variables and `EXECUTE ... USING` differ from PostgreSQL SQL-level prepared statements.

### 25.2. Table/Column Names Are Not Bind Values

MySQL also will not turn `FROM ?` into an identifier. For dynamic SQL, use allowlists and MySQL identifier quoting rules; bind values separately. Check `LIMIT`, JSON, plan caching, and statement preparation support for your exact MySQL version and driver.

## 26. SQL Server sp_executesql

In SQL Server, `sp_executesql` supports parameterized dynamic SQL:

```sql
DECLARE @sql NVARCHAR(MAX) =
    N'SELECT UserId, Email
      FROM dbo.Users
      WHERE TenantId = @TenantId
        AND Email = @Email';

EXEC sys.sp_executesql
    @sql,
    N'@TenantId INT, @Email NVARCHAR(320)',
    @TenantId = 10,
    @Email = N'an@example.com';
```

`@TenantId` and `@Email` are bound as data. **Calling `sp_executesql` alone is not enough** if the application concatenated email text into `@sql` beforehand.

### 26.1. Identifiers and QUOTENAME

SQL Server provides `QUOTENAME` for quoting identifiers. It does not replace allowlists or authorization; a syntactically valid column name may still be forbidden to expose.

### 26.2. Types and Parameter Sniffing

`NVARCHAR(320)` differs from `VARCHAR`, and `DECIMAL(p,s)` differs from floating point. Parameter types affect implicit conversions and execution plans. Under data skew, investigate parameter-sensitive plans, statistics, and Query Store per version rather than abandoning binding.

## 27. SQLite Binding

Standalone Python `sqlite3` example:

```python
import sqlite3

with sqlite3.connect(":memory:") as conn:
    conn.execute(
        "CREATE TABLE users (user_id INTEGER PRIMARY KEY, email TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO users (user_id, email) VALUES (?, ?)",
        (1, "o'connor@example.com"),
    )
    rows = conn.execute(
        "SELECT user_id, email FROM users WHERE email = ?",
        ("o'connor@example.com",),
    ).fetchall()
    print(rows)
```

SQLite also supports named placeholders:

```python
rows = conn.execute(
    "SELECT user_id, email FROM users WHERE email = :email",
    {"email": "an@example.com"},
).fetchall()
```

This named-placeholder snippet is a **fragment assuming `conn` is still open** and `users` exists. Do not run it after closing the `:memory:` connection without recreating the table.

SQLite has flexible type affinity depending on schema and version; binding `"100"` does not guarantee business type correctness. Use schemas, `CHECK`/`STRICT` tables where supported, and validation to prevent unintended conversions.

## 28. Oracle Bind Variables

Oracle clients can use:

```sql
SELECT user_id, email
FROM app_users
WHERE tenant_id = :tenant_id
  AND email = :email;
```

`:tenant_id` and `:email` are bind variables in Oracle drivers/clients.

### 28.1. PL/SQL EXECUTE IMMEDIATE ... USING

```sql
DECLARE
    v_email VARCHAR2(320) := 'an@example.com';
    v_tenant NUMBER := 10;
    v_count NUMBER;
BEGIN
    EXECUTE IMMEDIATE
        'SELECT COUNT(*) FROM app_users
         WHERE tenant_id = :t AND email = :e'
    INTO v_count
    USING v_tenant, v_email;
END;
/
```

This is Oracle code assuming an `app_users` table. Dynamic SQL binds values via placeholders; dynamic identifiers still require allowlists and dedicated quoting.

### 28.2. Oracle and Empty Strings

In many contexts Oracle treats empty strings like NULL, unlike PostgreSQL. An endpoint using `nickname = ''` can change meaning across dialects even when syntactically safe with binding.

### 28.3. Cursor Sharing and Bind Peeking

Oracle has parse/cursor caching and plan optimization mechanisms influenced by parameters, version, and statistics. When queries run slowly for specific values, inspect plans and data skew rather than concatenating literals back into SQL to "optimize."

## 29. Common Misconceptions

| Misconception | Why it is wrong | Proper practice |
| --- | --- | --- |
| Escaping quotes is enough | Varies across dialects, types, encodings, and contexts | Bind values |
| Forbidding quotes stops injection | Corrupts valid data, insufficient | Parameterize |
| Prepared queries are always faster than literals | Plans, caching, and data skew vary | Benchmark |
| JDBC `prepareStatement` always creates named SQL PREPARE | Drivers, protocols, and lifecycles vary | Understand your driver |
| `'?'` is a marker | It is a string literal containing `?` | Use unquoted `?` |
| Driver wants quotes around string values | Quotes are SQL syntax, not data | Pass raw value to `setString` |
| `IN (?)` with `"1,2,3"` passes three IDs | It is a single value | Array `ANY` or multiple markers |
| `ORDER BY ?` picks column by name | Parameter is an expression value | Allowlist fragments |
| `FROM ?` picks a table | Identifier belongs to SQL syntax | Allowlist + quote |
| `LIKE ?` disables `%` wildcard | Wildcard still has LIKE semantics | Escape LIKE separately |
| `= ?` with SQL NULL finds NULL rows | Comparison yields UNKNOWN | `IS NULL` / null-safe equality |
| Empty string and NULL are always identical | Depends on DBMS and type | Test your dialect |
| Binding everything as strings suffices | Causes bad casts / lost precision | Typed binds |
| Parameterization validates JSON | Valid JSON can violate business schema | Validate separately |
| Prepared statements cap huge queries | LIMIT/patterns/batches can still overload DB | Validate bounds |
| Prepared statements enforce authorization | Another tenant's ID is still a valid integer | Authorization / RLS |
| Same DataSource means same transaction | Pool may hand out different connections | Transaction manager |
| Batch means everything committed | Depends on transactions and error handling | Rollback / row counts |
| Identifier quoting allows any column | Valid syntax differs from authorized access | Allowlist |
| Data from DB is always trusted | Second-order injection | Check at point of use |
| ORMs are always safe automatically | Raw SQL can concatenate input | ORM bind APIs |
| Stored procedures are automatically safe | Internal dynamic SQL can still concatenate | `EXECUTE USING` / allowlists |
| `sp_executesql` blocks injection even after concat | Values must actually be bound | Declare params separately |
| Prepared plans always suit every tenant | Data skew / generic plans | Measure distributions |
| `EXPLAIN ANALYZE` only simulates | DML still executes | Test DB and rollback |
| SQL injection is the only risk | BOLA, privileges, DoS, correctness remain | Defense in depth |

## 30. Workflow for Designing a Safe SQL Endpoint

### Step 1 — Write the Contract

Example `GET /users/search` endpoint:

```text
Principal: authenticated; holds authorized tenant.
Output: user_id, email, display_name (never password_hash).
Filter: exact email or display name containing literal text.
Sort: email, name, created; ASC/DESC.
Pagination: limit 1..100; typed cursor.
Scope: active users only, authorized tenant only.
```

### Step 2 — Classify Every Input

| Input | Category | Handling |
| --- | --- | --- |
| `tenant_id` | Value tied to authorization | Verify principal, then bind |
| `email` | Text value | Bind |
| `searchText` | LIKE pattern value | Escape literal wildcards per contract, then bind |
| `sortBy` | Identifier choice | Allowlist |
| `sortDirection` | SQL keyword choice | Enum `ASC`/`DESC` |
| `limit`/`offset` | Integer values | Range check, then bind |
| `cursor` | Typed values | Parse/validate, then bind |
| `metadata` | JSON value | Serialize/validate, then bind |

### Step 3 — Build a Trusted SQL Shape

```sql
SELECT user_id, email, display_name
FROM demo_safe_users
WHERE tenant_id = $1
  AND is_active = TRUE
  AND email = $2
ORDER BY user_id
LIMIT $3;
```

This shows PostgreSQL marker style used in a driver API or SQL-level `PREPARE` depending on context, not a standalone statement runnable verbatim in psql. When the email filter is omitted, construct **another fixed query shape in code** rather than splicing raw email text.

### Step 4 — Enforce Authorization and Limits

Authenticate the caller, derive tenant from the principal, validate sort/limit options, check DB roles, apply RLS/policies if used, and enforce timeouts and rate limits. Use `CHECK`/`FK`/`UNIQUE` for data invariants.

### Step 5 — Execute With Binding

Bind typed parameters, reuse one connection per transaction for multi-step operations, verify affected row counts on DML, and classify business vs. DBMS errors.

### Step 6 — Test Edge Cases

Emails with single quotes, Unicode, SQL-like strings, empty strings, SQL NULL, JSON null, `%`/`_` characters, empty ID lists, out-of-range limits, unauthorized tenants, and oversized payloads.

### Step 7 — Measure and Monitor

Inspect actual plans, rows, buffers, latency, cache/connection pools, timeouts, lock waits, type-mapping errors, and prepared-statement counts. Log query fingerprints and request IDs, but **never log sensitive values** such as tokens, account numbers, or confidential fields.

## 31. Practice Exercise Set

PostgreSQL exercises use the two `TEMP` tables from section 3, **inside the same session that created them**. Java/Python/Node exercises are illustrative application snippets; create lab data on that same connection if executing them. Wrap `UPDATE`/`DELETE` exercises in `BEGIN ... ROLLBACK` so data stays intact for later exercises.

### Exercise 1 — Code/Data Boundary

In `SELECT ... WHERE email = ? AND tenant_id = ?`, which parts are SQL code and which are values? Why does an email containing a single quote not break syntax when bound?

### Exercise 2 — Analyzing String Concatenation

Compare the risks of `"... WHERE email='" + email + "'"` and `"... WHERE email=?"` with input `x' OR '1'='1` in a lab database. Never test against unauthorized systems.

### Exercise 3 — PostgreSQL PREPARE

Prepare a query finding users by tenant/email, `EXECUTE` with `(10, 'an@example.com')`, `o'connor@example.com`, and a nonexistent email. Explain each result, then `DEALLOCATE`.

### Exercise 4 — Session-Scoped Prepared Statements

Run `PREPARE` in Session A, open Session B, and try invoking A's statement name. Why does Session B not see that prepared statement?

### Exercise 5 — Placeholders Inside Quotes

Explain why `WHERE email='?'` is not a JDBC parameter. Is JDBC's first parameter index 0 or 1?

### Exercise 6 — JDBC SELECT

Write a JDBC method looking up users by `tenantId` and `email`, using `setInt`, `setString`, `executeQuery`, and try-with-resources. Test user 4 with the single quote.

### Exercise 7 — JDBC UPDATE

Update `nickname` by `tenant_id`/`user_id` and check `executeUpdate() == 1`. If 0 rows are updated, does that prove SQL injection occurred?

### Exercise 8 — Safe DELETE

Write a DELETE restricted to `CANCELED` orders by `tenant_id` and `order_id`. Why does safely binding `order_id` not replace the status check or authorization?

### Exercise 9 — Binding NULL

With `PREPARE` using `nickname = $1`, does `EXECUTE(NULL)` return users 1 and 4? Replace with `IS NOT DISTINCT FROM` and compare against user 3's `''` nickname.

### Exercise 10 — Optional Filters

An API accepts three states: `nickname` omitted, `null`, and empty string. Design the request structure and query shapes so the three meanings are not conflated.

### Exercise 11 — LIKE Wildcards

A client wants to match literal `50%` or `a_b`. Why is binding the pattern insufficient? Write an escape helper for `!`, `%`, `_` paired with `LIKE ... ESCAPE '!'`.

### Exercise 12 — Unicode and Quotes

Using `O'Connor`, `Binh`, and emoji, explain why banning special characters is not a valid substitute for parameterization.

### Exercise 13 — IN Lists

Write a PostgreSQL query `user_id = ANY($2::integer[])` with array `[1,2,4]` and an empty array. Why is binding `"1,2,4"` into `IN (?)` not equivalent?

### Exercise 14 — Dynamic Placeholders

In JDBC, generate `?` markers matching the ID list length and bind each element, handling empty lists and enforcing a 500-ID cap.

### Exercise 15 — Dynamic ORDER BY

Allow `sortBy` from `email`, `name`, `created`, and direction `ASC`/`DESC`. Design an allowlist mapping. Why won't `ORDER BY ?` with value `"created_at DESC"` work?

### Exercise 16 — Table Names

Why doesn't `SELECT * FROM ?` select a table name? When exactly two valid reporting tables exist, map the report key via an allowlist and quote identifiers per dialect.

### Exercise 17 — PL/pgSQL EXECUTE USING

Write a `DO` block using `format('%I', column)` for an allowlisted column, passing values via `USING`. Explain why `format('%s', value)` should not replace binding.

### Exercise 18 — SECURITY DEFINER

A privileged function lets callers choose table/column names. What are the risks regarding `search_path`, permissions, identifiers, and dynamic SQL? Provide fixes.

### Exercise 19 — JSONB

Write a JDBC UPDATE on `metadata` using `CAST(? AS jsonb)`. Why doesn't JSON containing quotes break SQL when bound, yet JSON with wrong field types still needs validation?

### Exercise 20 — Timezones

Write a query `created_at >= ? AND created_at < ?` for two typed timestamps. Why must start/end boundaries be computed in the business timezone?

### Exercise 21 — LIMIT and Resources

Bind `limit` from API input, enforcing range 1..100. Why can a safely bound `LIMIT 100000000` still cause overload?

### Exercise 22 — Keyset Pagination

Write a cursor query on `(created_at, order_id)` with matching `ORDER BY`. Distinguish cursor values from sort structure.

### Exercise 23 — Python psycopg

Write `cur.execute(sql, (tenant_id, email))` with two `%s` markers. Explain why f-strings and `'%s'` in SQL are wrong.

### Exercise 24 — Node pg

Write `pool.query(text, values)` using `$1`/`$2`; then write a `BEGIN`/`UPDATE`/`COMMIT` transaction using a single `client`. Why doesn't repeated `pool.query` preserve a transaction?

### Exercise 25 — Query Plans

Use `PREPARE`, then `EXPLAIN EXECUTE` and `EXPLAIN (ANALYZE, BUFFERS) EXECUTE`. How can small vs. large tenant parameters pick different plans? What trade-offs exist between generic and custom plans?

### Exercise 26 — JDBC Batching

Use `addBatch()` and `executeBatch()` with multiple parameter sets. Explain why batching differs from an all-or-nothing transaction and how to handle mid-batch errors.

### Exercise 27 — SQL Server

Write `sp_executesql` declaring `@TenantId INT, @Email NVARCHAR(320)`. Why is calling `sp_executesql` still vulnerable if email was concatenated into `@sql`?

### Exercise 28 — MySQL, SQLite, Oracle

Compare `?`, `:email`, and `EXECUTE ... USING` across the three dialects. Write an email-lookup example with binding and explain why table names are not bound as values.

### Exercise 29 — Second-Order Injection

A job reads a user-saved `sort_column` from the DB and concatenates it into `ORDER BY`. Why is that still untrusted data? Design a business key and point-of-use allowlist.

### Exercise 30 — Comprehensive Endpoint

Design `GET /orders` with tenant from principal, status enum, typed date range, user ID list, sort allowlist, cursor, and limit 1..100; always bind query values. Add a minimal DB role, RLS if appropriate, row-count checks on writes, query timeout, `EXPLAIN` across parameter skew, tests with quotes/NULL/wildcards/other tenants, and PII-safe logging. Distinguish the **SQL injection** defense layer from the **authorization** layer.

## 32. Pre-Deployment Checklist

### Code/Data Boundary

- [ ] Are raw user values kept out of SQL text?
- [ ] Do all values use the driver's proper bind API?
- [ ] Are all markers outside SQL quotes?
- [ ] Do all dynamic identifiers/keywords come from allowlists?
- [ ] Are stored procedures, ORMs, and raw queries audited too?
- [ ] Is identifier quoting kept distinct from authorization?

### Data Types and Semantics

- [ ] Are integer, decimal, boolean, date, timestamp, and JSON types accurate?
- [ ] Are SQL NULL, empty strings, and optional filters distinguished properly?
- [ ] Are empty IN-lists/arrays and `NOT IN` with NULL handled?
- [ ] Are LIKE/regex wildcards handled per contract?
- [ ] Are limits, list sizes, pattern lengths, and timeouts bounded?
- [ ] Does `ORDER BY` include a tie-breaker during pagination?

### Privileges and Correctness

- [ ] Is tenant authenticated and enforced in queries or RLS?
- [ ] Does the DB role hold only required privileges?
- [ ] Are `CHECK`/`FK`/`UNIQUE` constraints and business validations present?
- [ ] Do DML queries verify affected row counts?
- [ ] Do multi-step transactions use a single connection/manager properly?
- [ ] Were inactive users, cross-tenant IDs, and invalid inputs tested?

### Performance and Operations

- [ ] Tested against representative parameter distributions?
- [ ] Inspected actual plans, rows, buffers, and locks?
- [ ] Understood generic/custom/parameter-sensitive plans for your engine?
- [ ] Monitored prepared-statement lifecycles and connection pools?
- [ ] Avoided logging tokens, PII, or unneeded raw sensitive parameters?
- [ ] Configured tracing, rate limits, timeouts, and proper error/retry handling?

## 33. Mental Model Diagram

```text
            HTTP REQUEST / FILE / MESSAGE
                         |
                         v
               Classify each input
                         |
              +----------+-----------+
              |                      |
              v                      v
        DATA VALUES            SQL STRUCTURE
        ID, email, date,       table, column,
        amount, JSON,          ORDER BY direction,
        limit, search          SQL fragment
              |                      |
              v                      v
       Validate type/range       Allowlist/enum
       + tenant permissions      + quote identifier
              |                      |
              v                      |
       BIND PARAMETERS               |
              |                      |
              +----------+-----------+
                         |
                         v
                Trusted SQL shape
                         |
                         v
               Driver / DBMS execute
                         |
              +----------+-----------+
              |                      |
              v                      v
        SQL/code boundary       Authorization
        and typed values        + correctness
              |                      |
              +----------+-----------+
                         |
                         v
                 EXPLAIN / monitoring
```

## 34. Summary

**Parameterized queries** separate data values from SQL syntax. Java/JDBC uses `PreparedStatement` with `?`; PostgreSQL SQL `PREPARE` uses `$1`, `$2`; psycopg uses `%s` via its binding API; Node.js `pg` uses `$1`/`$2`; MySQL, SQL Server, SQLite, and Oracle provide their corresponding markers and APIs. Regardless of syntax, the rule stays constant: **never concatenate user data directly into SQL statements**.

Prepared statements can reuse parse/plan work, yet they **do not guarantee faster performance every time**, do not replace indexes, do not block overly heavy queries on their own, and do not turn `FROM ?` or `ORDER BY ?` into dynamic tables or columns. Structural elements must come from **trusted allowlists**, while all values are **bound with the right types**.

Finally, secure SQL also demands **validation, tenant authorization and least-privilege roles, RLS when appropriate, constraints, transactions, row-count checks, resource limits, and monitoring**. A SQL query can be completely immune to injection yet still access the wrong tenant or corrupt data if business logic is unprotected.

Keep one question top of mind: **"Is this piece allowed SQL syntax or merely an input value?"** When that boundary is clear, values are bound, dynamic fragments are allowlisted, and results honor permissions and business contracts, you have a solid foundation for writing SQL that is secure, testable, and optimizable without sacrificing correctness.
