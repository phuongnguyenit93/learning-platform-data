# Query Parameterization and Distinguishing Data Values from SQL Syntax

> **Chapter:** SQL Foundations  
> **Module:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys/integrity constraints, normalization, SQL, transactions, concurrent access, indexes, connectivity, and data operations.  
> **Examples:** PostgreSQL, Python with `psycopg 3`, Node.js with `pg`, Java with JDBC. Placeholders and protocol details may vary across drivers and DBMSs.

Suppose an application looks up customers by code: a user enters `C001` or customer name `O'Brien`. The code and name are **data**. They must never become **SQL syntax fragments** simply because they happen to contain quotes, percent signs, keywords, or other characters. This principle is the foundation of **parameterized queries**: the program defines the SQL statement, while varying values are passed separately through the driver's parameter-binding API.

Parameterization prevents many forms of **SQL injection** and reduces bugs involving quotes and data types. However, it **does not automatically verify access permissions, select the right tenant, enforce resource limits, guarantee valid business values**, or replace transactions or lock constraints. This lesson clarifies both usage and limitations.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish **keyword**, **operator**, **identifier**, **SQL expression**, and **data value**.
2. Explain why concatenating user input into SQL text can alter query structure.
3. Write parameterized `SELECT`, `INSERT`, `UPDATE`, and `DELETE` queries in PostgreSQL and common drivers.
4. Understand why parameters **cannot stand in for table names, column names, keywords, or ORDER BY directions**.
5. Choose safe approaches when dynamic sorting, filtering, and identifiers are needed.
6. Handle `LIKE`, `IN/ANY` lists, `NULL`, temporal types, currency amounts, and JSON properly.
7. Distinguish **bind parameters** from **server-side prepared statements**, and evaluate performance using measurements.
8. Combine validation, authorization, tenant isolation, constraints, and transactions.
9. Test using edge-case inputs, concurrent writes, and out-of-domain data.
10. Review queries during code review with a reusable checklist.

## 2. SQL Statements and Data Values Are Two Separate Layers

Consider an example:

```sql
SELECT customer_id, full_name
FROM customers
WHERE tenant_id = 10
  AND customer_code = 'C001'
ORDER BY created_at DESC
LIMIT 20;
```

| Component | Example | Nature |
|---|---|---|
| Keyword | `SELECT`, `FROM`, `WHERE`, `ORDER BY` | Syntax decided by the program |
| Operator | `=`, `AND`, `>`, `IN` | SQL operation |
| Identifier | `customers`, `customer_code` | Table/column/schema name |
| Structural fragment | `ORDER BY created_at DESC` | Sort column and direction |
| Literal | `10`, `'C001'`, `20` | Data value |
| Placeholder | `$1`, `$2`, `$3` | Slot for a bound **value** |

Parameterized SQL statement:

```sql
SELECT customer_id, full_name
FROM customers
WHERE tenant_id = $1
  AND customer_code = $2
ORDER BY created_at DESC
LIMIT $3;
```

The application passes the values `[10, 'C001', 20]` separately. Only **values** change; the program does not have to reconstruct the SQL statement by interpolating `'C001'` into the command string.

A very useful classification question is: **"Does user input only change a value for comparison, or does it seek to change column/table names or operators?"** The former can be bound. The latter requires a controlled syntax-construction mechanism.

## 3. SQL Injection: When Data Is Parsed as Syntax

Here is how a query should never be built:

```python
# BAD ILLUSTRATION - do not apply.
code = get_code_from_request()
query = (
    "SELECT customer_id FROM customers "
    "WHERE customer_code = '" + code + "'"
)
cursor.execute(query)
```

If `code` contains a single quote, string concatenation can terminate the literal prematurely. If the input also contains segments resembling SQL operators, the parser may interpret them as **part of the predicate** instead of a customer code. A string structured like `' OR '1'='1` illustrates why placing data inside SQL text violates the boundary.

The issue is not only malicious intent: `O'Brien` is a valid human name yet can cause string-concatenated SQL to fail with a syntax error. Unicode strings, backslashes, control characters, decimal numbers, and `NULL` values also expose bugs when an application hand-formats SQL literals.

**Parameterization is not "better manual escaping"; it is preventing data from participating in syntax construction at all.** Never replace it with quote-banning regexes, character-replacement helpers, or keyword blocklists.

### 3.1. Distinct Control Layers

- **Bind parameters:** protect the SQL–data boundary.
- **Input validation:** verify whether codes, types, lengths, and status domains are valid.
- **Authorization:** check whether the caller has permission for that row/column/tenant.
- **Database constraints:** protect keys and data domains even if the application has bugs.
- **Transactions:** keep related changes atomic.
- **Resource controls:** keep queries from exceeding time, row-count, or complexity limits.

No single layer completely replaces the others.

## 4. How Bind Parameters Work

Conceptual flow:

1. The application builds an **SQL template** with placeholders in valid value positions.
2. Values are converted into driver data types and transmitted **separately** from manual SQL assembly.
3. The driver and DBMS coordinate to execute the template with the bound values.
4. The DBMS still enforces permission checks, FKs, UNIQUE, CHECK, transactions, and query planning.

```mermaid
flowchart LR
    A["Request<br/>customer_code, limit"] --> B["Validate + authorize"]
    B --> C["Parameter list<br/>[tenantId, code, limit]"]
    D["Fixed SQL template<br/>WHERE code = $2"] --> E["DB driver"]
    C --> E
    E --> F[("PostgreSQL")]
    F --> G["Rows / SQLSTATE / transaction"]
```

Drivers may differ in preparation mechanisms, encoding, parameter transmission, and plan-generation timing, but the application **must never splice untrusted input directly into SQL text**.

### 4.1. Placeholders Must Not Be Placed Inside Literals

Incorrect:

```sql
-- '$1' is a text string literal, not parameter $1.
SELECT customer_id FROM customers
WHERE customer_code = '$1';
```

Correct in appropriate PostgreSQL syntax:

```sql
SELECT customer_id FROM customers
WHERE customer_code = $1;
```

**A placeholder represents a value, not an arbitrary SQL snippet.** The value of `$1` may be text, a number, a timestamp, `NULL`, or a typed array; it cannot turn itself into a table name or `ORDER BY`.

## 5. Practice PostgreSQL Schema

Use a dedicated practice database. Two tenants can share the same `customer_code`; this lesson needs tenant scoping to illustrate the boundary between parameterization and authorization.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL CHECK (tenant_id > 0),
    customer_code TEXT NOT NULL,
    full_name TEXT NOT NULL
        CHECK (char_length(btrim(full_name)) > 0),
    email TEXT,
    city TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('active', 'inactive')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_customers_tenant_code
        UNIQUE (tenant_id, customer_code),
    CONSTRAINT uq_customers_tenant_id
        UNIQUE (tenant_id, customer_id)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL CHECK (tenant_id > 0),
    customer_id BIGINT NOT NULL,
    order_code TEXT NOT NULL,
    order_status TEXT NOT NULL CHECK (
        order_status IN ('draft', 'confirmed', 'cancelled')
    ),
    amount_vnd NUMERIC(14,0) NOT NULL
        CHECK (amount_vnd >= 0),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, order_code),
    CONSTRAINT fk_orders_customer_same_tenant
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers(tenant_id, customer_id)
);
```

The composite foreign key verifies that an order belongs to a customer within the same tenant. It does **not** check whether the current user is authorized to access that tenant. The application must supply the tenant from the **authenticated context** rather than blindly trusting a client-submitted ID.

### 5.1. Sample Data

```sql
INSERT INTO customers
    (tenant_id, customer_code, full_name,
     email, city, status, created_at)
VALUES
    (10, 'C001', 'Lan', 'lan@example.test',
     'Hà Nội', 'active',
     TIMESTAMPTZ '2026-10-01 09:00:00+07'),
    (10, 'C002', 'Minh', NULL,
     'Đà Nẵng', 'active',
     TIMESTAMPTZ '2026-10-02 09:00:00+07'),
    (10, 'C003', 'O''Brien', 'ob@example.test',
     'Hà Nội', 'inactive',
     TIMESTAMPTZ '2026-10-03 09:00:00+07'),
    (20, 'C001', 'Hoa', 'hoa@example.test',
     'Huế', 'active',
     TIMESTAMPTZ '2026-10-04 09:00:00+07');

INSERT INTO orders (
    tenant_id, customer_id, order_code,
    order_status, amount_vnd, placed_at
)
SELECT v.tenant_id, c.customer_id,
       v.order_code, v.order_status,
       v.amount_vnd, v.placed_at::TIMESTAMPTZ
FROM (VALUES
    (10::BIGINT, 'C001', 'O100', 'confirmed',
     950000::NUMERIC, '2026-10-05 12:00:00+07'),
    (10::BIGINT, 'C001', 'O101', 'draft',
     150000::NUMERIC, '2026-10-06 12:00:00+07'),
    (10::BIGINT, 'C002', 'O102', 'confirmed',
     250000::NUMERIC, '2026-10-07 12:00:00+07'),
    (20::BIGINT, 'C001', 'O200', 'confirmed',
     700000::NUMERIC, '2026-10-08 12:00:00+07')
) AS v(
    tenant_id, customer_code, order_code,
    order_status, amount_vnd, placed_at
)
JOIN customers AS c
    ON c.tenant_id = v.tenant_id
   AND c.customer_code = v.customer_code;
```

Summary:

| tenant_id | customer_code | full_name | email | Order Count |
|---:|---|---|---|---:|
| 10 | C001 | Lan | lan@example.test | 2 |
| 10 | C002 | Minh | `NULL` | 1 |
| 10 | C003 | O'Brien | ob@example.test | 0 |
| 20 | C001 | Hoa | hoa@example.test | 1 |

In a static seed script for sample data, `'O''Brien'` is a SQL literal with an SQL-escaped quote. **This is not advice to manually escape API data and concatenate it into SQL**; API data must be bound.

## 6. Direct Experimentation with `PREPARE` in PostgreSQL

To clearly see parameters `$1` and `$2`:

```sql
PREPARE find_customer(BIGINT, TEXT) AS
SELECT customer_id, customer_code, full_name
FROM customers
WHERE tenant_id = $1
  AND customer_code = $2;

EXECUTE find_customer(10, 'C001');
EXECUTE find_customer(20, 'C001');

DEALLOCATE find_customer;
```

The first execution returns **Lan**, and the second returns **Hoa**. The SQL template stays unchanged; the values change.

`PREPARE` here is PostgreSQL syntax for preparing a statement on the **database session**. When using libraries like `psycopg` or `pg`, each driver has its own API and placeholder representation. Do not copy placeholders directly from PostgreSQL documentation and assume they apply identically to every driver.

### 6.1. Putting Placeholders in Valid Positions

Correct:

```sql
WHERE tenant_id = $1
  AND customer_code = $2
LIMIT $3
```

Wrong meaning:

```sql
WHERE customer_code = '$2'
```

Because `'$2'` is a text literal containing the two characters `$` and `2`.

## 7. Python `psycopg 3`: Using `%s`

In `psycopg 3`, the standard placeholder is `%s`; bound values go into the second argument tuple of `execute`:

```python
import psycopg

def find_customer(dsn: str, tenant_id: int, code: str):
    query = """
        SELECT customer_id, customer_code, full_name
        FROM customers
        WHERE tenant_id = %s
          AND customer_code = %s
    """
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(query, (tenant_id, code))
            return cur.fetchone()
```

**Never wrap `%s` in quotes**, and never perform Python string interpolation before calling the driver:

```python
# WRONG: the value has been spliced into SQL.
query = "SELECT * FROM customers WHERE customer_code = '%s'" % code
cur.execute(query)

# RIGHT: SQL statement and values stay separate.
cur.execute(
    "SELECT * FROM customers WHERE customer_code = %s",
    (code,)
)
```

The comma in `(code,)` is crucial: in Python, that denotes a **single-element tuple**. For two parameters, pass `(tenant_id, code)`.

### 7.1. Names Containing Quotes

```python
with psycopg.connect(dsn) as conn:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT customer_code, full_name
            FROM customers
            WHERE tenant_id = %s
              AND full_name = %s
            """,
            (10, "O'Brien")
        )
        print(cur.fetchall())
```

This is **proper data**, returning customer C003. Developers do not need to forbid `'` in names just to prevent SQL injection.

### 7.2. Do Not Use `%s` for Identifiers

The pattern `SELECT * FROM %s` with the value `"customers"` **does not select the customers table**. `%s` represents a **value**, not a table name. Dynamic identifiers are addressed separately in Section 11.

## 8. Node.js `pg`: `$1` and `values`

```javascript
import pg from "pg";

const pool = new pg.Pool({
  connectionString: process.env.DATABASE_URL
});

async function findCustomer(tenantId, code) {
  const query = {
    text:
      "SELECT customer_id, customer_code, full_name " +
      "FROM customers " +
      "WHERE tenant_id = $1 AND customer_code = $2",
    values: [tenantId, code]
  };
  const result = await pool.query(query);
  return result.rows[0] ?? null;
}

const row = await findCustomer(10, "C001");
```

Parameter numbering in `pg` starts at 1: `$1` corresponds to `values[0]`, and `$2` corresponds to `values[1]`.

Do not do this:

```javascript
// WRONG: input becomes an SQL text fragment.
const unsafe =
  "SELECT customer_id FROM customers WHERE customer_code = '" +
  req.query.customer_code +
  "'";
await pool.query(unsafe);
```

Replace with:

```javascript
const result = await pool.query(
  "SELECT customer_id FROM customers " +
  "WHERE tenant_id = $1 AND customer_code = $2",
  [authenticatedTenantId, req.query.customer_code]
);
```

Using multiline strings or template literals to **write static SQL** is normal; risk arises when **interpolating untrusted data into the text** instead of the `values` array.

### 8.1. Typed Values Still Need Validation

An HTTP query parameter is typically a string. Before binding:

- Verify `tenantId` is a valid integer sourced from an authenticated session.
- Validate the length and format of `customer_code` against the contract.
- Distinguish the string `"false"` from boolean `false`.
- Enforce bounds on `limit` and filter array lengths.
- For money, use an exact representation and validate before the DB casts types.

The driver delivers values with proper SQL typing; it does not infer every business policy.

## 9. Java JDBC and `PreparedStatement`

JDBC uses `?` and numbers parameters **starting from 1**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class CustomerRepository {
    private final DataSource ds;

    public CustomerRepository(DataSource ds) {
        this.ds = ds;
    }

    public String findName(long tenantId, String code)
            throws SQLException {
        String sql = """
            SELECT full_name
            FROM customers
            WHERE tenant_id = ?
              AND customer_code = ?
            """;

        try (Connection conn = ds.getConnection();
             PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setLong(1, tenantId);
            stmt.setString(2, code);
            try (ResultSet rs = stmt.executeQuery()) {
                return rs.next() ? rs.getString("full_name") : null;
            }
        }
    }
}
```

The example uses **Java text blocks**. `setLong` and `setString` bind data by position without manually constructing SQL literal strings.

Do not confuse `PreparedStatement` with unconditional performance guarantees: plan preparation and reuse depend on the DBMS, driver, and connection. Its primary value first and foremost is **controlled query structure**.

## 10. Binding in `INSERT`, `UPDATE`, and `DELETE`

Any write statement receiving data from an API must keep SQL text separate from data.

### 10.1. Inserting a Customer

```sql
INSERT INTO customers (
    tenant_id, customer_code, full_name,
    email, city, status
)
VALUES ($1, $2, $3, $4, $5, $6)
RETURNING customer_id, customer_code;
```

Example values:

```text
[10, "C004", "Lê O'Brien", null, "Hà Nội", "active"]
```

The application sends `null` for the email parameter; the DB interprets `NULL`, not the string `'null'`. `CHECK` and `UNIQUE(tenant_id, customer_code)` constraints still apply.

### 10.2. Updating Within the Right Tenant

```sql
UPDATE customers
SET full_name = $3
WHERE tenant_id = $1
  AND customer_code = $2
RETURNING customer_id, full_name;
```

Omitting `tenant_id = $1` could modify customer `C001` in both tenant 10 and tenant 20. **Even if all values are bound, the SQL statement is still wrong on authorization and scoping.**

### 10.3. Conditional Delete

```sql
DELETE FROM customers
WHERE tenant_id = $1
  AND customer_code = $2
  AND status = 'inactive'
RETURNING customer_id;
```

This is solely a syntax example: FKs may prevent deleting customers with existing orders, and real systems often require retaining history or anonymizing. `RETURNING` helps check which rows were affected.

### 10.4. Write Conflicts and Constraint Errors

If two concurrent requests create the same code within one tenant, `UNIQUE(tenant_id, customer_code)` protects the outcome. Parameterization does not prevent duplicates on its own.

PostgreSQL uses SQLSTATE `23505` for `unique_violation`, `23503` for `foreign_key_violation`, `23514` for `check_violation`, and `23502` for `not_null_violation`. The application must classify errors and respond appropriately, avoiding leaking raw SQL statements or sensitive data in user-facing error messages.

## 11. Dynamic Identifiers: Table and Column Names Are Not Values

For "choose to search customers by code or email," some developers try:

```sql
-- SEMANTICALLY WRONG: $1 cannot become a column name.
SELECT customer_id
FROM customers
WHERE $1 = $2;
```

If `$1='customer_code'`, it is a **text string**, not the `customers.customer_code` column. `FROM $1` is likewise not how you choose a table.

### 11.1. Easily Auditable Approach: Selecting Among Fixed SQL Statements

```python
QUERIES = {
    "code": """
        SELECT customer_id, full_name
        FROM customers
        WHERE tenant_id = %s AND customer_code = %s
    """,
    "email": """
        SELECT customer_id, full_name
        FROM customers
        WHERE tenant_id = %s AND email = %s
    """,
}

def search_customer(cur, field, tenant_id, value):
    sql_text = QUERIES.get(field)
    if sql_text is None:
        raise ValueError("Unsupported search field")
    cur.execute(sql_text, (tenant_id, value))
    return cur.fetchall()
```

`field` merely selects **a branch defined by the program**. `value` is still bound.

### 11.2. When Controlled Dynamic Identifiers Are Truly Needed

`psycopg.sql.Identifier` quotes identifiers properly according to PostgreSQL context:

```python
from psycopg import sql

ALLOWED_COLUMNS = {
    "code": "customer_code",
    "email": "email",
    "city": "city",
}

def search_dynamic_column(cur, field, tenant_id, value):
    column = ALLOWED_COLUMNS.get(field)
    if column is None:
        raise ValueError("Unsupported column")

    query = sql.SQL("""
        SELECT customer_id, full_name
        FROM customers
        WHERE tenant_id = %s
          AND {} = %s
    """).format(sql.Identifier(column))

    cur.execute(query, (tenant_id, value))
    return cur.fetchall()
```

Distinguish clearly:

- `sql.Identifier(column)` formats the **column name** cleanly in syntax.
- `%s` and the tuple supply **values**.
- `ALLOWED_COLUMNS` defines **which columns business logic permits querying**.

Quoting an identifier alone does not mean users should be allowed to read any sensitive column. You still need an **allowlist and authorization checks**. Never call `sql.SQL(user_input)` because it creates a **raw SQL fragment** without sanitizing input.

### 11.3. Multi-Part Schema Names

In PostgreSQL, `"public"."customers"` is not equivalent to a single identifier `"public.customers"`. When using an identifier-builder API, each schema/table component must be represented properly, such as `sql.Identifier("public", "customers")` if supported by the library. Never accept arbitrary schema names from a request and splice them into SQL.

## 12. Dynamic `ORDER BY`: Whitelisting Columns and Sort Directions

Suppose the UI lets users sort by **name** or **creation date**, **ascending/descending**.

`ORDER BY $1` with value `'created_at'` does not mean sorting by column `created_at`. A parameter is **a value**, not an identifier; the syntax may be rejected or fail to sort by the column as expected.

```python
from psycopg import sql

SORT_COLUMNS = {
    "name": "full_name",
    "created": "created_at",
}

SORT_DIRECTIONS = {
    "asc": sql.SQL("ASC"),
    "desc": sql.SQL("DESC"),
}

def list_customers(cur, tenant_id, sort_by, direction, limit):
    column = SORT_COLUMNS.get(sort_by)
    order = SORT_DIRECTIONS.get(direction.lower())

    if column is None or order is None:
        raise ValueError("Unsupported sort option")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be in 1..100")

    query = sql.SQL("""
        SELECT customer_id, customer_code, full_name, created_at
        FROM customers
        WHERE tenant_id = %s
        ORDER BY {} {}, customer_id ASC
        LIMIT %s
    """).format(
        sql.Identifier(column),
        order
    )

    cur.execute(query, (tenant_id, limit))
    return cur.fetchall()
```

In this example:

- The column comes from `SORT_COLUMNS`, never from an unconstrained input string.
- The direction is picked from exactly two fixed SQL fragments `ASC`/`DESC`.
- `tenant_id` and `limit` are **bound values**.
- `customer_id ASC` provides a deterministic tie-breaker when names or creation timestamps match.

**Never turn raw `sort_by` input from a request directly into an `ORDER BY` SQL fragment.**

## 13. `LIKE` and `ILIKE` Searches: Watch Out for Wildcards

`LIKE` uses `%` for "zero or more characters" and `_` for "a single character." In PostgreSQL, `ILIKE` supports case-insensitive matching according to locale/collation rules.

```sql
SELECT customer_code, full_name
FROM customers
WHERE tenant_id = $1
  AND full_name ILIKE $2;
```

The value `$2='%Lan%'` is a **bound pattern**. It is safe across the SQL boundary, yet `%` still retains **LIKE wildcard semantics**.

### 13.1. Literal Matching vs. Pattern Matching

If a user enters `a_b` to search literally for a substring containing an underscore, `_` must not act as a wildcard. You must **escape the pattern language** and then bind the entire result. This is not SQL literal escaping.

PostgreSQL with escape character `!`:

```sql
SELECT customer_code, full_name
FROM customers
WHERE tenant_id = $1
  AND full_name ILIKE $2 ESCAPE '!';
```

Node.js:

```javascript
function literalContainsPattern(term) {
  const escaped = term
    .replaceAll("!", "!!")
    .replaceAll("%", "!%")
    .replaceAll("_", "!_");
  return "%" + escaped + "%";
}

const result = await pool.query(
  "SELECT customer_code, full_name FROM customers " +
  "WHERE tenant_id = $1 AND full_name ILIKE $2 ESCAPE '!'",
  [tenantId, literalContainsPattern(searchText)]
);
```

If `50%` is entered, `%` inside the input becomes `!%`, meaning a **literal** percent sign. The percent signs added at both ends by the application remain wildcards for a contains search.

For large datasets, `'%term%'` patterns may require specialized indexes or search engines; binding does not automatically make arbitrary substring queries fast.

## 14. Variable-Length Lists: `IN` and `ANY`

When there are exactly two statuses:

```sql
SELECT order_code
FROM orders
WHERE tenant_id = $1
  AND order_status IN ($2, $3);
```

When the number of statuses varies and PostgreSQL accepts array types:

```sql
SELECT order_code
FROM orders
WHERE tenant_id = $1
  AND order_status = ANY($2::TEXT[]);
```

Node.js `pg`:

```javascript
const statuses = ["confirmed", "draft"];

const result = await pool.query(
  "SELECT order_code FROM orders " +
  "WHERE tenant_id = $1 " +
  "AND order_status = ANY($2::TEXT[])",
  [10, statuses]
);
```

**`IN ($1)` with `$1='confirmed,draft'` does not mean two elements.** One parameter represents a **single value**, not a placeholder list that expands automatically.

### 14.1. Empty Lists

In PostgreSQL, `= ANY(ARRAY[]::TEXT[])` matches nothing. Conversely, `IN ()` is invalid syntax. The API must define that an empty list means **selecting no rows**, rather than accidentally dropping the filter and returning the entire tenant.

### 14.2. Very Large Lists

Parameterizing an array of hundreds of thousands of IDs does not guarantee a cheap query. Validate input length, query plans, memory, and timeouts, and consider temporary tables, batching, or joins where appropriate. **Syntactic safety is different from resource control.**

## 15. `NULL`: Binding a Missing Value Does Not Make Equality True

Suppose Minh has `email IS NULL`. If `$1=NULL`, then:

```sql
SELECT customer_code
FROM customers
WHERE email = $1;
```

does not return Minh, because `NULL = NULL` yields `UNKNOWN` in SQL logic. To find missing emails:

```sql
SELECT customer_code, full_name
FROM customers
WHERE tenant_id = $1
  AND email IS NULL;
```

PostgreSQL supports null-safe comparison:

```sql
SELECT customer_code
FROM customers
WHERE tenant_id = $1
  AND email IS NOT DISTINCT FROM $2;
```

If `$2` is `NULL`, it matches rows where email is `NULL`. However, the API contract must be explicit:

- **No email filter provided:** omit the predicate.
- **Find customers without an email:** `email IS NULL`.
- **Match a specific email:** `email = $n`.
- **Compare including both sides NULL:** `IS NOT DISTINCT FROM` when business logic calls for it.

Do not use `NULL` ambiguously across all cases. When a placeholder lacks sufficient context for the DBMS to infer its type, a cast like `$1::TEXT` or equivalent may be required.

## 16. Data Types, Casts, and Bound Values

The driver sends values to the DB, yet the DB still enforces column/type constraints. The application should validate before writing.

### 16.1. Monetary Amounts

In the sample table, `amount_vnd NUMERIC(14,0)` has scale 0. If a client sends `250000.49`, PostgreSQL may round on assignment to the column. **Parameterization does not prevent precision-losing conversions**; confirm whether business rules permit it.

Use decimal types or integer minor units to represent currency. JavaScript `Number` cannot represent all large integers accurately; when needed, use safe types/converters supported by the driver.

```sql
UPDATE orders
SET amount_vnd = $3::NUMERIC
WHERE tenant_id = $1
  AND order_code = $2;
```

`::NUMERIC` is **code-defined syntax**; `$3` is data.

### 16.2. Dates, Times, and Time Zones

```sql
SELECT order_code, placed_at
FROM orders
WHERE tenant_id = $1
  AND placed_at >= $2::TIMESTAMPTZ
  AND placed_at <  $3::TIMESTAMPTZ;
```

Start and end boundaries are bound as instants with explicit time zones. For monthly reports, a **half-open interval [start, end)** avoids dropping end-of-day records, though boundary instants must be computed in the business time zone first.

### 16.3. Booleans and HTTP Strings

The string `"false"` from a query string is not JavaScript boolean `false`. Calling `Boolean("false")` returns `true` because the string is non-empty. Parse against an allowlist of accepted values before binding a boolean type. **Type errors are not auto-fixed by parameterization.**

### 16.4. JSONB

If the schema is extended with a `preferences JSONB` column, you can write:

```sql
-- The preferences column is assumed to have been added earlier.
UPDATE customers
SET preferences = $3::JSONB
WHERE tenant_id = $1
  AND customer_code = $2;
```

On the application side, validate the object and bind JSON according to the driver API—for example `JSON.stringify(validatedObject)` in Node.js when a JSON string is expected. `::JSONB` specifies the data type; it does not replace JSON schema validation, size limits, or restricting sensitive fields permitted for storage.

## 17. `LIMIT`, `OFFSET`, Pagination, and Quotas

`LIMIT` and `OFFSET` values are bound in their appropriate slots:

```sql
SELECT customer_id, customer_code, full_name, created_at
FROM customers
WHERE tenant_id = $1
ORDER BY created_at DESC, customer_id DESC
LIMIT $2 OFFSET $3;
```

The application must still bound `limit` (e.g., 1..100) and keep `offset` non-negative. `ORDER BY` needs a secondary key for stable ordering. Very large `OFFSET` values can incur high cost scanning past many rows even when returning only 20 results.

### 17.1. Keyset Pagination

When reading the next page ordered by creation timestamp, an alternative is:

```sql
SELECT customer_id, customer_code, full_name, created_at
FROM customers
WHERE tenant_id = $1
  AND (
       created_at < $2::TIMESTAMPTZ
       OR (
           created_at = $2::TIMESTAMPTZ
           AND customer_id < $3
       )
  )
ORDER BY created_at DESC, customer_id DESC
LIMIT $4;
```

`$2` is the timestamp of the last row on the previous page, and `$3` is its ID. The first page uses a query branch without the cursor condition. All cursor and limit values are bound; predicates and sort columns remain under program control.

## 18. Optional Filters: Building Static SQL Fragments, Binding All Values

For an API that optionally filters by city or status, a single template can be used:

```sql
SELECT customer_id, customer_code, full_name
FROM customers
WHERE tenant_id = $1
  AND ($2::TEXT IS NULL OR city = $2)
  AND ($3::TEXT IS NULL OR status = $3);
```

In this API, `NULL` means **skip filter**. If you need to search for real `NULL` values, redesign the convention. Furthermore, optional `OR` predicates can lead the query planner to pick a suboptimal plan; test with large datasets.

### 18.1. Assembling Queries from Fixed Syntax Fragments

Node.js:

```javascript
function buildCustomerQuery({ tenantId, city, status }) {
  const clauses = ["tenant_id = $1"];
  const values = [tenantId];

  if (city !== undefined) {
    values.push(city);
    clauses.push("city = $" + values.length);
  }

  if (status !== undefined) {
    values.push(status);
    clauses.push("status = $" + values.length);
  }

  return {
    text: [
      "SELECT customer_id, customer_code, full_name",
      "FROM customers",
      "WHERE " + clauses.join(" AND "),
      "ORDER BY customer_id"
    ].join("\n"),
    values
  };
}

const query = buildCustomerQuery({
  tenantId: authenticatedTenantId,
  city: "Hà Nội",
  status: "active"
});

const result = await pool.query(query);
```

Here, `"city = $" + values.length` generates only the **placeholder index** from the parameter count; the value of `city` never appears in `text`. Every column and operator is defined by the program.

**Never take a raw `WHERE` string from HTTP and concatenate it into SQL.** If complex filtering is needed, define a restricted filter grammar, parser, and AST, whitelist columns/operators, and bind literals; never grant general API clients arbitrary SQL authoring power.

## 19. `UPSERT`, Uniqueness, and Idempotency

PostgreSQL:

```sql
INSERT INTO customers (
    tenant_id, customer_code, full_name,
    email, city, status
)
VALUES ($1, $2, $3, $4, $5, $6)
ON CONFLICT (tenant_id, customer_code)
DO UPDATE SET
    full_name = EXCLUDED.full_name,
    email = EXCLUDED.email,
    city = EXCLUDED.city,
    status = EXCLUDED.status
RETURNING customer_id, customer_code;
```

This parameterized query is appropriate only if **receiving the same customer code is permitted to overwrite the existing record**. `ON CONFLICT` can overwrite prior differing data if two requests send the same code with different contents; that is a business decision.

**Do not conflate bind parameters, upsert, and idempotency.** For payments or financial operations, you need a unique request key, payload equivalence checking for repeated requests, transaction states, and constraint/transaction enforcement.

## 20. Parameterization Inside Transactions and Using the Right Connection

Atomicity does not arise automatically just because each statement uses placeholders. Statements belonging to one transaction must run on **the exact same client/connection**.

```javascript
const client = await pool.connect();

try {
  await client.query("BEGIN");

  const result = await client.query(
    "INSERT INTO orders " +
    "(tenant_id, customer_id, order_code, order_status, amount_vnd) " +
    "VALUES ($1, $2, $3, $4, $5) RETURNING order_id",
    [tenantId, customerId, orderCode, "draft", amountVnd]
  );

  const orderId = result.rows[0].order_id;

  // If writing audit/outbox rows as well, keep using this same client.
  await client.query("COMMIT");
  return orderId;
} catch (error) {
  await client.query("ROLLBACK");
  throw error;
} finally {
  client.release();
}
```

`pool.query` may acquire a different connection. Never use `pool.query` for a second step expecting it to participate in a transaction opened via `client.query`.

Multi-worker applications must handle timeouts, deadlocks, full transaction retries when needed, and never report success before commit. To publish broker events after commit, a **transactional outbox** may be required to prevent dual-write inconsistencies.

## 21. Parameterization vs. Prepared Statements vs. Performance Optimization

A **parameterized query** is a way to pass values separately from structure. A **prepared statement** is an SQL statement parsed/prepared for parameterized reuse, with caching and lifecycle behavior depending on the DBMS and driver.

Not every application that binds parameters needs to run explicit `PREPARE` commands itself. Conversely, calling `PREPARE` is unsafe if code has already **concatenated untrusted data into SQL text**.

### 21.1. Generic Plans vs. Custom Plans

PostgreSQL can use a **generic plan** or a **custom plan** in certain prepared-statement contexts. If tenant 10 has 100 rows while tenant 20 has tens of millions, a single generic plan may not be optimal for both. Measure against **realistic data distributions**, not just one tiny query.

### 21.2. Inspecting the Plan

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, customer_code, full_name
FROM customers
WHERE tenant_id = 10
  AND customer_code = 'C001';
```

`EXPLAIN ANALYZE` executes the query to collect measurements. On large data, inspect estimated vs. actual row counts, scan types, buffer hits/reads, and execution time. A single run does not replace endpoint p95/p99 under production workloads.

`UNIQUE(tenant_id, customer_code)` already creates a backing index in PostgreSQL; do not blindly create a duplicate index just because a query switched to bind parameters.

### 21.3. A Syntactically Valid Query Can Still Be Slow

`ILIKE '%abc%'`, deep `OFFSET`, sorting on unindexed columns, or filtering with many `OR`s can all consume heavy resources. Binding does not make them automatically fast. The proper sequence is: **correct semantics and permissions → safe binding → real measurement → SQL/index tuning**.

## 22. ORMs, Query Builders, and Raw SQL

ORMs and query builders generally provide parameter-binding methods, yet they do not automatically make every API safe:

- `raw` methods may accept directly concatenated SQL strings.
- Dynamic column names/identifiers or sort directions usually still need an allowlist.
- Interpolation inside tagged templates can represent **values** or **SQL fragments** depending on the library.
- `LIKE`, JSON paths, and specialized expressions follow distinct rules.
- Safely bound values do not replace tenant scoping and authorization.

When reviewing code, distinguish **variables passed into parameter lists** from **variables placed into SQL text**. If it enters SQL text, ask next: does it come from a **fixed code branch / allowlist**, or from untrusted input? **A library's name alone is not proof that code is safe.**

## 23. Tenants and Authorization: Parameterization Does Not Replace Access Control

The following query uses safe binding yet can read customers across tenant boundaries:

```sql
SELECT customer_id, full_name, email
FROM customers
WHERE customer_id = $1;
```

In a multi-tenant system, a user session may access only authorized tenants. Enforce that scope:

```sql
SELECT customer_id, full_name, email
FROM customers
WHERE tenant_id = $1
  AND customer_id = $2;
```

**`$1` must come from the authenticated authorization context**, not merely from a self-declared `tenantId` in the request. PostgreSQL **Row-Level Security** can add an extra defense layer when configured correctly, though you must still verify how the application connects, its DB roles, and session context.

### 23.1. Least Privilege and Quotas

- API database accounts must not run with `SUPERUSER` just for routine business reads/writes.
- Separate schema/migration privileges from runtime application privileges where appropriate.
- Never let general APIs execute user-supplied SQL.
- Enforce limits on `limit`, array sizes, timeouts, and query rates.
- Avoid logging passwords, tokens, emails, or payment details unnecessarily.
- Verify affected row counts and SQLSTATE rather than assuming "no error thrown" means success.

A query immune to SQL injection can still suffer from **IDOR/BOLA** if object-level authorization checks are missing.

## 24. Testing: Protecting Both Syntax and Semantics

| Input / Scenario | What Must Be Proven |
|---|---|
| `C001` in tenant 10 | Returns only Lan, not Hoa in tenant 20 |
| `O'Brien` | Quote stays inside **data**, does not alter SQL |
| SQL-predicate-like string | Not reinterpreted as operators or comments |
| Empty / Unicode strings | Clear validation and encoding contract |
| `50%` or `a_b` | Distinguishes literal match from wildcard pattern |
| Empty filter array | Does not drop the filter and dump all data |
| `NULL` / missing field | Distinguishes `IS NULL`, no filter, and concrete values |
| Monetary fractional digits | Not silently rounded contrary to policy |
| Cross-timezone timestamps | Accurate boundary behavior |
| Extremely large `limit` | Rejected per quota policy |
| Two requests writing duplicate code | `UNIQUE` prevents duplicate records |
| Transaction failing mid-way | Rolls back cleanly without partial commit |

### 24.1. Unit Testing the Query Builder

Using `buildCustomerQuery` from Section 18:

```javascript
const q = buildCustomerQuery({
  tenantId: 10,
  city: "O'Brien",
  status: "active"
});

if (!q.text.includes("city = $2")) {
  throw new Error("Missing city placeholder");
}
if (q.text.includes("O'Brien")) {
  throw new Error("Data leaked into SQL text");
}
if (q.values[1] !== "O'Brien") {
  throw new Error("Wrong parameter order");
}
```

This test verifies **text/values structure**, not replacing integration tests against PostgreSQL. Integration tests must confirm that the query actually returns the expected rows, constraints are enforced, and transaction handling behaves safely.

### 24.2. Safe Logging and Observability

Log query name, duration, row count, status, error code, and trace ID. Log parameter values only when necessary and permitted by policy; mask or redact sensitive fields. **Never expose raw SQL containing user data** on public error pages.

Never run destructive test inputs on production. Use test databases with explicit seed data.

## 25. Decision Flowchart When Parameters Appear in a Query

```mermaid
flowchart TD
    A["Input varies the SQL?"] --> B{"Data value only?"}
    B -->|Yes| C["Validate value and bind via driver"]
    B -->|No| D{"Identifier / keyword / SQL fragment?"}
    D -->|Yes| E{"Allowlisted and authorized?"}
    E -->|No| X["Reject / revise API contract"]
    E -->|Yes| F["Pick static fragment / quote identifier properly"]
    C --> G["Test output, tenant scope, constraints"]
    F --> G
    G --> H["Measure plan / resource limits and log safely"]
```

Key point: **there is no single "escape-everything function"** valid for literals, identifiers, patterns, and raw fragments alike. Each category of input carries distinct responsibilities.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating request `code` into `WHERE` | Data turns into SQL text | Bind via placeholder |
| Putting `'$1'` or `'%s'` inside quotes | Treated as literal, bind breaks | Place placeholder in value slot unquoted |
| Using `$1` for a table or column name | Does not become an identifier | Allowlist + identifier quoting API |
| Using `ORDER BY $1` with `'created_at'` | Fails to sort by intended column | Pick column and direction from allowlist |
| Assuming bound `LIKE` matches `%` literally | Wildcard broadens match | Escape pattern wildcards, then bind |
| `IN ($1)` with `'a,b'` | Not two elements | Use `ANY($1::TEXT[])` or safe placeholders |
| `email = $1` with `NULL` | Does not match missing emails | `IS NULL` or null-safe logic |
| Not validating money before NUMERIC cast | May round unexpectedly | Decimal/integer minor units + validation |
| Filtering ID while forgetting tenant | Cross-tenant read/write risk | Enforce tenant scope and authorization |
| Calling `pool.query` inside a `client.query` transaction | Not on same connection/transaction | Use the same client throughout |
| Treating `PREPARE` as a substitute for `UNIQUE`/FK | Data corruption still possible | DB constraints + transactions |
| Assuming all ORM `raw SQL` is automatically safe | May interpolate raw strings | Review SQL text and parameters |
| Not bounding input sizes / `LIMIT` | Resource exhaustion, timeouts | Validation, timeouts, quotas |
| Logging all bound values | Sensitive data leakage | Minimize/redact logged values |

## 27. Practice Exercises with Answers

### Exercise 1 — Distinguishing Syntax and Values

In `SELECT full_name FROM customers WHERE tenant_id=10 AND customer_code='C001'`, which parts are identifiers and which are values?

**Answer:** `customers`, `full_name`, `tenant_id`, and `customer_code` are identifiers; `10` and `'C001'` are values; `SELECT/FROM/WHERE/AND/=` are syntax/operators.

### Exercise 2 — Python String Concatenation

Rewrite `"WHERE customer_code='" + code + "'"` safely for `psycopg 3`.

**Answer:**

```python
cur.execute(
    "SELECT customer_id FROM customers WHERE customer_code = %s",
    (code,)
)
```

### Exercise 3 — Placeholder Inside Quotes

Does `WHERE customer_code = '$1'` bind the customer code from `$1`?

**Answer:** No. `'$1'` is a string literal. You must use an unquoted placeholder.

### Exercise 4 — Names with Quotes

Should `O'Brien` be banned due to SQL injection risk?

**Answer:** No. It can be a valid name. Bind the value via the driver and validate against business naming rules.

### Exercise 5 — Dynamic Column Names

The user chooses to search by `email` or `customer_code`. Why can't you bind the column name to `$1`?

**Answer:** A placeholder represents a value, not an identifier. Pick one of several fixed SQL queries or use an allowlist + identifier quoting, and bind the comparison value.

### Exercise 6 — Sorting

The UI selects `created desc`. Can you use `ORDER BY $1` with `$1='created_at DESC'`?

**Answer:** No. Column and direction are SQL structure; pick them from an allowlist. `tenant_id` and `limit` remain bound values.

### Exercise 7 — Literal LIKE

A user enters `50%` wanting to find strings literally containing a percent sign. What must you do?

**Answer:** Escape the `%` wildcard in the pattern language per your chosen `ESCAPE` clause, then bind the resulting pattern.

### Exercise 8 — List of Statuses

Write a PostgreSQL query filtering `confirmed` and `draft` via a single array parameter.

**Answer:**

```sql
SELECT order_code
FROM orders
WHERE tenant_id = $1
  AND order_status = ANY($2::TEXT[]);
```

`$2` is an array value containing the two statuses.

### Exercise 9 — NULL

If Minh's email is `NULL`, does `WHERE email = $1` with `$1=NULL` return Minh?

**Answer:** No. Use `IS NULL` or `IS NOT DISTINCT FROM` if null-safe comparison is required.

### Exercise 10 — Parameters and Tenants

Does a safely bound `WHERE customer_id = $1` guarantee no cross-tenant reads?

**Answer:** No. You must enforce tenant/permissions from the authenticated context, e.g. `WHERE tenant_id=$1 AND customer_id=$2`.

### Exercise 11 — Currency Types

Does binding `250000.49` into `NUMERIC(14,0)` guarantee no unintended rounding?

**Answer:** No. PostgreSQL can adjust scale and round; validate or use an appropriate currency type beforehand.

### Exercise 12 — Transactions

Why shouldn't you use `pool.query` for the next write after `BEGIN` on `client.query`?

**Answer:** The pool may pick a different connection. All steps in a transaction must execute on the same client.

### Exercise 13 — Prepared Statements

Is a prepared statement always faster than an unprepared query?

**Answer:** No. It depends on plans, data distribution, indexes, drivers, and execution frequency. Measure in practice.

### Exercise 14 — Concurrent Writes

Two requests simultaneously bind and `INSERT` the same customer code. Which mechanism prevents duplicate rows in the same tenant?

**Answer:** `UNIQUE(tenant_id, customer_code)` in the database. One request can fail with `23505`.

### Exercise 15 — Optional Filters

In `WHERE ($2 IS NULL OR city=$2)`, what does `NULL` mean per the example's convention?

**Answer:** Omit the city filter. If you need to match rows whose `city` is actually `NULL`, use a separate convention and query; never conflate "no filter" with "filter missing values."

### Exercise 16 — Input Testing

Why is testing only code `C001` insufficient?

**Answer:** You also need special characters, quotes, Unicode, `NULL`, `LIKE` wildcards, empty lists, other tenants, mistyped values, constraints, and transaction tests.

### Exercise 17 — ORM Raw SQL

Why does using an ORM not guarantee every query is safely bound?

**Answer:** Libraries often expose raw fragments, dynamic identifiers, and multi-context interpolation. Inspect each API call: does the input go into parameters or SQL text?

### Exercise 18 — Resource Limits

`LIMIT $1` with `1000000` is properly bound: should it be allowed unconditionally?

**Answer:** No. Binding only protects syntax; you still need page-size caps, query cost controls, timeouts, and proper pagination.

## 28. Pre-Production Query Checklist

1. Is the SQL text built purely from **code-controlled syntax fragments**?
2. Is any user input being **concatenated or interpolated directly** into SQL text?
3. Do placeholders match driver syntax and remain **outside quotes**?
4. Do the order and types of SQL placeholders match the bound values list?
5. Do dynamic table/column/schema names use allowlists, identifier quoting, and permission checks?
6. Does `ORDER BY` use columns and directions solely from static SQL fragments?
7. Does `LIKE` clearly distinguish literal matching from wildcard matching?
8. Does `IN/ANY` handle empty lists, single-item lists, and very large lists safely?
9. Does `NULL` cleanly separate "no filter," "find NULL," and "null-safe comparison"?
10. Do money, timestamp, boolean, JSON, and Unicode inputs undergo type and domain validation?
11. Does every query enforce caller tenant scope and authorization?
12. Are PK/FK/UNIQUE/CHECK constraints sufficient to protect data under race conditions?
13. Do all statements within a transaction share the same connection/client?
14. Are idempotency/retry policies and SQLSTATE classification in place?
15. Are `LIMIT`, array sizes, timeouts, and join counts bounded?
16. Are there both SQL-text/values unit tests and DBMS integration tests?
17. Are logs sufficient for debugging without leaking sensitive data?
18. Have query plans, indexes, and actual costs been measured on a representative workload?

## 29. Core Takeaways

**Parameterization establishes a clear boundary between SQL syntax and data values.** Customer codes, names, timestamps, amounts, statuses, cursors, and filter lists are bound through the driver API: `$1` in `pg`, `%s` in `psycopg`, `?` in JDBC. Values must never turn themselves into table names, keywords, operators, or new SQL expressions.

When structure itself must vary—such as column names, `ORDER BY`, or filter shapes—choose **syntax from an allowlist** and quote identifiers properly for the context. When handling `LIKE`, `ANY`, `NULL`, currency, or timestamps, you still must reason carefully about **data semantics**, rather than assuming "it's bound so it's safe."

Finally, parameterization **does not replace** tenant-scoped authorization, validation, constraints, transactions, idempotency, testing, and monitoring. Within **DATABASE_FUNDAMENTALS**, it is a core habit for writing database-backed applications that are **correct, secure, testable, and operationally reliable**.
