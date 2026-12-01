# Where Parameter Binding Does Not Apply: Table Names, Columns, and Sort Directions

**Parameter binding** is an essential practice for writing secure SQL. Instead of concatenating user input into a SQL string, a program sends a statement containing placeholders and passes the data separately. The driver and database treat those values as **data**, preventing unexpected input strings from becoming SQL syntax.

However, placeholders cannot substitute every part of a SQL statement. For example:

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE tenant_id = ?
ORDER BY created_at DESC;
```

`?` can represent **the value of `tenant_id`**. It cannot represent the table name `sales_orders`, the column name `created_at`, the sort direction `DESC`, or keywords such as `SELECT`, `WHERE`, and `JOIN`.

If a program lets users pick a sort column, it must choose from **controlled SQL structures** or build dynamic SQL solely from permitted components. Directly concatenating input into SQL can cause **SQL injection**, accessing the wrong table, reading out-of-scope data, or unauthorized data modification.

This lesson belongs to the **Permissions and Secure SQL** chapter of **Database SQL**. It focuses on the boundary between **bindable values** and **predefined SQL structure**, how to use allowlists, how to quote identifiers per DBMS, how to write safe dynamic SQL in PostgreSQL, JDBC, Python, SQL Server, and MySQL, and common mistakes with table names, column names, `ASC`/`DESC`, `LIMIT`, `IN` lists, and search queries.

> **Core principle:** bind every data value that can be bound; for identifiers or syntax parts that must vary, select only from an application-controlled allowlist, then quote identifiers per your DBMS. **Quoting does not replace an allowlist**, and an allowlist does not replace database authorization.

## 1. Two Distinct Kinds of Elements in a SQL Statement

Before writing code, separate **statement structure** from the **values the statement operates on**.

### 1.1. SQL Structure

Example:

```sql
SELECT order_id, created_at
FROM sales_orders
WHERE tenant_id = 10
ORDER BY created_at DESC;
```

Structural elements include:

- Keywords `SELECT`, `FROM`, `WHERE`, `ORDER BY`.
- Table name `sales_orders`.
- Column names `order_id`, `created_at`, `tenant_id`.
- Operators, sort direction, `JOIN` structure, `GROUP BY`, expressions, and aliases.

The database needs these elements to **parse** the SQL statement into a query structure.

### 1.2. Data Values

The values `10`, `PAID`, and timestamps can be passed separately:

```sql
SELECT order_id, created_at
FROM sales_orders
WHERE tenant_id = $1
  AND status = $2
  AND created_at >= $3;
```

PostgreSQL receives the three corresponding values. They are never parsed into keywords, table names, or new SQL clauses.

### 1.3. Distinction Table

| Element | Example | Can be bound as a value? |
|---|---|---|
| Tenant ID | `tenant_id = ?` | Yes |
| Email, status, timestamp | `email = ?, status = ?` | Yes |
| LIMIT/OFFSET values | `LIMIT ?` | Usually yes, depending on DB/driver |
| Table name | `FROM ?` | No |
| Schema name | `?.sales_orders` | No |
| Column name | `SELECT ? FROM ...` | No; placeholder acts as a value |
| Sort direction | `ORDER BY created_at ?` | No |
| JOIN keyword | `? JOIN ...` | No |
| SQL expression | `ORDER BY ?` | Cannot bind into grammar |

Whether `LIMIT`/`OFFSET` can be bound varies by DBMS, driver, and statement position; check your target system. Even when bindable, they are still **numeric values**, not identifiers or syntax.

## 2. Why Can't Placeholders Replace Table or Column Names?

### 2.1. The Database Parses Structure Before Receiving Values

A parameterized statement works in two logical steps:

1. The application sends the SQL structure: `SELECT ... WHERE tenant_id = ?`.
2. The application sends the value for the placeholder.

The database/driver knows the placeholder sits at a **value expression position**. It does not re-parse a new table name out of a string value.

Example:

```sql
SELECT *
FROM ?
WHERE tenant_id = ?;
```

The first placeholder does not mean "take the string I send and use it as the table name." After `FROM`, there must be a valid relation or table expression; a bind parameter is a value, not an identifier in the syntax tree.

### 2.2. SELECT ? Does Not Pick a Column

```sql
SELECT ?
FROM sales_orders;
```

If you bind the string `total_amount`, the query returns **the literal string `'total_amount'` for every row**, rather than reading the `total_amount` column.

Similarly, `ORDER BY ?` with value `'created_at'` sorts by a constant expression; it does not turn into `ORDER BY created_at`.

### 2.3. ASC and DESC Are Syntax

```sql
ORDER BY created_at DESC;
```

Sort direction belongs to the statement's grammar. `ORDER BY created_at ?` cannot use a placeholder to swap `ASC` or `DESC`.

### 2.4. Placeholders Are Not Text-Substitution Macros

Parameter binding is not string find-and-replace:

```text
SQL: SELECT * FROM ? WHERE id = ?
Bind: ["sales_orders", 101]

There is no text-replacement step turning the first placeholder into a table name.
```

Binding is not a macro, not string concatenation, and not a way to assemble SQL names from data.

## 3. SQL Injection When Concatenating Table Names, Columns, and Sort Directions

### 3.1. Concatenating Data Values

Unsafe code:

```java
String sql =
    "SELECT order_id FROM sales_orders " +
    "WHERE status = '" + status + "'";
```

If `status` contains:

```text
PAID' OR '1'='1
```

the resulting SQL becomes:

```sql
SELECT order_id
FROM sales_orders
WHERE status = 'PAID' OR '1'='1';
```

The condition has been altered. The right way is binding:

```java
String sql =
    "SELECT order_id FROM sales_orders WHERE status = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, status);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read results.
        }
    }
}
```

When bound, `PAID' OR '1'='1` remains **one `status` value** and cannot close quotes to inject SQL conditions.

### 3.2. Concatenating Column Names for ORDER BY

Unsafe code:

```java
String sql =
    "SELECT order_id, total_amount FROM sales_orders " +
    "WHERE tenant_id = ? ORDER BY " + sortBy;
```

A caller could submit:

```text
total_amount DESC; DROP TABLE sales_orders; --
```

That string lands directly in a grammar position. Even if the driver blocks multiple statements, the app can still be forced to sort by unexpected expressions, query out-of-scope columns, or trigger errors.

### 3.3. Sort Direction Is Also Structural Input

You cannot bind `DESC` into:

```sql
ORDER BY created_at ?
```

You must validate `sortDirection` against one of the two allowed values before inserting it as fixed syntax.

### 3.4. SQL Injection Is Not Only About DROP TABLE

Unsafe structural input can:

- Bypass tenant or status filters.
- Read sensitive columns outside the permitted list.
- Alter sort order, limits, or JOIN logic.
- Trigger expensive queries to cause overload.
- Invoke unintended SQL functions or expressions.
- Provoke errors to probe schemas and system metadata.
- Modify data if the execution path holds DML/DDL privileges.

The goal is not merely stopping `DROP TABLE` payloads. You must retain full control over query structure and data scope.

## 4. Allowlist: Choosing Structure From a Permitted Set

The standard solution for choosing column names and sort directions is an **allowlist**: the application explicitly defines supported options and maps API keys to fixed SQL identifiers.

### 4.1. Map API Keys to Fixed Column Names

```java
Map<String, String> sortColumns = Map.of(
    "created", "created_at",
    "total",   "total_amount",
    "order",   "order_id"
);

String sortColumn = sortColumns.get(sortBy);
if (sortColumn == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}
```

The app treats `sortBy` as a **selection key**. Only if the key exists in the map does it retrieve a code-defined column name.

### 4.2. Validate Sort Direction

```java
String direction;

if ("asc".equalsIgnoreCase(sortDirection)) {
    direction = "ASC";
} else if ("desc".equalsIgnoreCase(sortDirection)) {
    direction = "DESC";
} else {
    throw new IllegalArgumentException("Unsupported sort direction");
}
```

After validation, `direction` can only be one of two fixed strings. Never use the original input string.

### 4.3. Assemble SQL From Controlled Elements

```java
String sql = """
    SELECT order_id, tenant_id, status, created_at, total_amount
    FROM sales_orders
    WHERE tenant_id = ?
      AND status = ?
    ORDER BY %s %s, order_id ASC
    LIMIT ?
    """.formatted(sortColumn, direction);

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setString(2, status);
    ps.setInt(3, limit);
    // Execute query...
}
```

Only the map-resolved `sortColumn` and validated `direction` are interpolated. `tenantId`, `status`, and `limit` remain bound.

### 4.4. Why Add order_id ASC?

If multiple orders share the same `created_at` or `total_amount`, their relative order can shift. Adding a unique key:

```sql
ORDER BY created_at DESC, order_id ASC
```

makes ordering deterministic, especially during pagination. If the primary sort key is `order_id`, a duplicate tie-breaker column is unnecessary.

### 4.5. Never Accept Raw Expressions From Clients

An allowlist should map business keys to code-defined expressions, such as:

```java
Map<String, String> sortExpressions = Map.of(
    "created", "o.created_at",
    "total", "o.total_amount",
    "customer", "o.customer_name"
);
```

Never let clients send `LOWER(customer_name) NULLS LAST` verbatim into `ORDER BY`. If sorting by an expression is needed, define that expression in the map or use a safe query-builder API.

## 5. Identifier Quoting: Protects Syntax, Does Not Grant Access

**Identifier quoting** helps the database parse table/column names accurately, even when names contain special characters or match keywords. However, quoting an identifier **does not mean the name is authorized for use**.

### 5.1. PostgreSQL Uses Double Quotes

```sql
SELECT "order_id", "created_at"
FROM "public"."sales_orders";
```

Schema name and table name are two separate identifiers. `"public"."sales_orders"` differs from `"public.sales_orders"`, which is a single identifier containing a literal dot in its name.

### 5.2. Quoting Is Not an Allowlist

Properly quoting `payroll_private` does not mean the caller is allowed to read the payroll table. Quoting only addresses identifier parsing; it does not block access to sensitive objects.

Correct workflow:

1. Check that the chosen name belongs to the permitted object set.
2. Check that the caller holds business authorization.
3. Quote each identifier per DBMS rules.
4. Bind all data values.
5. Execute under a least-privilege database role.

### 5.3. Never Quote by Manually Wrapping in Quotes

```java
String sql = "SELECT * FROM \"" + tableName + "\"";
```

is unsafe if `tableName` contains double quotes. Proper quoting must escape delimiters per DBMS rules and handle schema and table as separate identifiers. Use your driver/ORM's identifier-quoting API or query builder when available.

### 5.4. Quote Schema and Table Separately

PostgreSQL:

```sql
format('%I.%I', schema_name, table_name)
```

Do not use `format('%I', schema_name || '.' || table_name)`, because that yields a single identifier containing a dot.

## 6. PostgreSQL: format('%I') and EXECUTE ... USING

PostgreSQL PL/pgSQL provides `EXECUTE` to run dynamic SQL.

### 6.1. Create a Sample Table

```sql
CREATE TABLE public.sales_orders (
    order_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
);

INSERT INTO public.sales_orders
    (order_id, tenant_id, status, created_at, total_amount)
VALUES
    (1001, 10, 'PAID', '2025-01-01 08:00:00+00', 120.00),
    (1002, 10, 'NEW',  '2025-01-02 08:00:00+00',  80.00),
    (1003, 10, 'PAID', '2025-01-03 08:00:00+00', 200.00),
    (2001, 20, 'PAID', '2025-01-01 09:00:00+00',  50.00);
```

This is a dedicated practice schema. Never create example tables on a production database without an approved migration plan.

### 6.2. Dynamic SQL With Table Name and Tenant Value

Suppose a system stores yearly archive tables and needs to count rows in a selected table:

```sql
CREATE OR REPLACE FUNCTION count_archive_rows(
    p_table_name TEXT,
    p_tenant_id BIGINT
)
RETURNS BIGINT
LANGUAGE plpgsql
AS $$
DECLARE
    v_count BIGINT;
    v_sql TEXT;
BEGIN
    IF p_table_name NOT IN (
        'sales_orders_2024',
        'sales_orders_2025'
    ) THEN
        RAISE EXCEPTION 'Unsupported archive table';
    END IF;

    v_sql := format(
        'SELECT count(*) FROM archive.%I WHERE tenant_id = $1',
        p_table_name
    );

    EXECUTE v_sql INTO v_count USING p_tenant_id;
    RETURN v_count;
END;
$$;
```

Explanation:

- `p_table_name` is validated against an allowlist.
- `format('%I', p_table_name)` quotes the table name into a valid PostgreSQL identifier.
- `$1` inside the dynamic SQL string is a value placeholder for the executed statement.
- `USING p_tenant_id` passes the tenant ID as data, never concatenating the number into SQL.
- `EXECUTE ... INTO` stores the dynamic query result in a variable.

The allowlist governs **which tables may be chosen**; `%I` ensures valid syntax when placing the name into the grammar. Both archive tables must exist in schema `archive` with a compatible `tenant_id` column.

### 6.3. Identifiers With Dynamic Schemas

```sql
v_sql := format(
    'SELECT count(*) FROM %I.%I WHERE tenant_id = $1',
    p_schema_name,
    p_table_name
);
EXECUTE v_sql INTO v_count USING p_tenant_id;
```

Verify that the schema/table pair belongs to the permitted scope. Never let users choose arbitrary schemas just because `%I` quotes safely.

### 6.4. %I, %L, and %s Differ

| Specifier | Meaning | Usage |
|---|---|---|
| `%I` | Quote identifier | Approved schema, table, and column names |
| `%L` | Quote SQL literal | Literal values when embedding into a string is unavoidable |
| `%s` | Raw string insertion | Only for trusted/strictly validated fragments |

In PL/pgSQL dynamic SQL, prefer `USING` for values:

```sql
v_sql := format(
    'SELECT * FROM %I WHERE status = $1',
    p_table_name
);
EXECUTE v_sql USING p_status;
```

`%L` can help when generating literals in contexts that do not support binding, though it should not replace `USING` when `USING` works.

Never use `%s` for untrusted input:

```sql
v_sql := format(
    'SELECT * FROM %s ORDER BY %s',
    p_table_name,
    p_sort_expression
);
```

`%s` inserts text verbatim without quoting identifiers or validating grammar.

### 6.5. Dynamic ORDER BY in PostgreSQL

```sql
CREATE OR REPLACE FUNCTION list_sales_orders(
    p_tenant_id BIGINT,
    p_sort_key TEXT,
    p_sort_direction TEXT,
    p_limit INTEGER,
    p_offset INTEGER
)
RETURNS TABLE (
    result_order_id BIGINT,
    result_created_at TIMESTAMPTZ,
    result_total NUMERIC
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_sort_column TEXT;
    v_direction TEXT;
    v_sql TEXT;
BEGIN
    CASE p_sort_key
        WHEN 'created' THEN v_sort_column := 'created_at';
        WHEN 'total'   THEN v_sort_column := 'total_amount';
        WHEN 'id'      THEN v_sort_column := 'order_id';
        ELSE RAISE EXCEPTION 'Unsupported sort key';
    END CASE;

    v_direction := upper(p_sort_direction);
    IF v_direction NOT IN ('ASC', 'DESC') THEN
        RAISE EXCEPTION 'Unsupported sort direction';
    END IF;

    IF p_limit < 1 OR p_limit > 100 THEN
        RAISE EXCEPTION 'Limit must be between 1 and 100';
    END IF;
    IF p_offset < 0 THEN
        RAISE EXCEPTION 'Offset cannot be negative';
    END IF;

    v_sql := format(
        'SELECT o.order_id, o.created_at, o.total_amount
         FROM public.sales_orders AS o
         WHERE o.tenant_id = $1
         ORDER BY o.%I %s NULLS LAST, o.order_id ASC
         LIMIT $2 OFFSET $3',
        v_sort_column,
        v_direction
    );

    RETURN QUERY EXECUTE v_sql
    USING p_tenant_id, p_limit, p_offset;
END;
$$;
```

`%I` quotes the column. `%s` receives only `ASC`/`DESC` after validation. Tenant, limit, and offset are bound. Never use `format('%I', v_direction)`, because `"DESC"` would become an identifier rather than a sort-direction keyword.

### 6.6. Dynamic SQL Can Often Be Avoided

If the column list is small, static SQL with `CASE` works:

```sql
SELECT order_id, created_at, total_amount
FROM public.sales_orders
WHERE tenant_id = $1
ORDER BY
    CASE WHEN $2 = 'created' THEN created_at END DESC,
    CASE WHEN $2 = 'total' THEN total_amount END DESC,
    CASE WHEN $2 = 'id' THEN order_id END DESC,
    order_id ASC
LIMIT $3 OFFSET $4;
```

This avoids assembling identifiers. The example shows `DESC`; when mixing timestamp, numeric, and bigint types, ensure each `CASE` expression has compatible types (or separate branches per type / separate queries). The `CASE` pattern can also impact index usage for `ORDER BY`.

### 6.7. Dynamic SQL in High-Privilege Functions

PL/pgSQL functions can still suffer SQL injection. With `SECURITY DEFINER`:

- Grant `EXECUTE` only to the exact role group.
- Pin a safe `search_path` and prefer schema-qualified objects.
- Never let callers target sensitive objects via arbitrary table names.
- Restrict the function owner's privileges per least privilege.
- Never build dynamic SQL from raw strings without allowlist/quoting/binding.

## 7. JDBC: PreparedStatement Binds Only Values

In Java JDBC, the standard placeholder is `?`.

```java
String sql = """
    SELECT order_id, status, total_amount
    FROM sales_orders
    WHERE tenant_id = ?
      AND status = ?
    ORDER BY created_at DESC
    LIMIT ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setString(2, status);
    ps.setInt(3, limit);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong("order_id");
            String orderStatus = rs.getString("status");
            BigDecimal total = rs.getBigDecimal("total_amount");
        }
    }
}
```

This example assumes the DB/driver supports a placeholder in `LIMIT`. SQL Server uses different pagination syntax; check `LIMIT`/`OFFSET` binding support for your exact driver and database.

Do not write:

```java
String sql = "SELECT * FROM ? WHERE tenant_id = ?";
PreparedStatement ps = connection.prepareStatement(sql);
ps.setString(1, "sales_orders");
ps.setLong(2, tenantId);
```

`setString` passes a **string value**, not a table name.

### 7.1. Mapping Sort Keys in Java

```java
private static final Map<String, String> SORT_COLUMNS = Map.of(
    "created", "created_at",
    "total", "total_amount",
    "id", "order_id"
);

String column = SORT_COLUMNS.get(sortBy);
if (column == null) {
    throw new IllegalArgumentException("Unsupported sort key");
}
```

Then validate `direction` to `ASC` or `DESC` and interpolate both controlled strings into `ORDER BY`. Tenant, status, and limit still use `setLong`, `setString`, and `setInt`.

You can also use enums for sort keys and directions instead of raw strings, catching invalid inputs before SQL assembly.

## 8. Python DB-API: Driver Placeholders and Identifier Composition

Placeholders vary by driver:

| Driver | Common placeholder |
|---|---|
| SQLite `sqlite3` | `?` |
| psycopg PostgreSQL | `%s` |
| Other drivers | `:name` or `%(name)s` |

Read your driver's documentation rather than swapping placeholder styles blindly.

SQLite:

```python
cursor.execute(
    """
    SELECT order_id, status
    FROM sales_orders
    WHERE tenant_id = ?
      AND status = ?
    """,
    (tenant_id, status),
)
```

With psycopg, use SQL composition:

```python
from psycopg import sql

query = sql.SQL(
    "SELECT order_id, total_amount "
    "FROM {} "
    "WHERE tenant_id = %s"
).format(
    sql.Identifier("public", "sales_orders")
)

cursor.execute(query, (tenant_id,))
```

`sql.Identifier` quotes identifiers per PostgreSQL rules and supports separate schema/table names. Tenant value remains bound via `%s`.

Allowlist before constructing `Identifier`:

```python
ALLOWED_TABLES = {
    "current": ("public", "sales_orders"),
    "archive": ("archive", "sales_orders_2025"),
}

choice = request.args.get("source", "current")
parts = ALLOWED_TABLES.get(choice)
if parts is None:
    raise ValueError("Unsupported source")

query = sql.SQL(
    "SELECT order_id FROM {} WHERE tenant_id = %s"
).format(sql.Identifier(*parts))
cursor.execute(query, (tenant_id,))
```

`sql.Identifier` ensures proper quoting. `ALLOWED_TABLES` determines which objects callers may pick. Never pass untrusted raw strings to `sql.SQL(user_input)`, and never use f-strings to embed data values.

## 9. SQL Server: QUOTENAME and sp_executesql

SQL Server uses `QUOTENAME` to quote identifiers and `sp_executesql` to pass values:

```sql
DECLARE @schemaName sysname = N'dbo';
DECLARE @tableName sysname = N'sales_orders';
DECLARE @sql nvarchar(max);
DECLARE @tenantId bigint = 10;

IF @schemaName <> N'dbo'
   OR @tableName NOT IN (N'sales_orders', N'sales_orders_archive')
BEGIN
    THROW 50001, 'Unsupported table', 1;
END;

SET @sql =
    N'SELECT order_id, total_amount FROM ' +
    QUOTENAME(@schemaName) + N'.' + QUOTENAME(@tableName) +
    N' WHERE tenant_id = @p_tenant_id';

EXEC sys.sp_executesql
    @sql,
    N'@p_tenant_id bigint',
    @p_tenant_id = @tenantId;
```

Schema and table are quoted separately. Tenant ID is bound inside `sp_executesql`.

For `ORDER BY`:

```sql
DECLARE @sortColumn sysname = N'created_at';
DECLARE @direction nvarchar(4) = N'DESC';
DECLARE @sql nvarchar(max);

IF @sortColumn NOT IN (
    N'created_at', N'total_amount', N'order_id'
)
    THROW 50002, 'Unsupported sort column', 1;

IF @direction NOT IN (N'ASC', N'DESC')
    THROW 50003, 'Unsupported sort direction', 1;

SET @sql =
    N'SELECT order_id, created_at, total_amount ' +
    N'FROM dbo.sales_orders ' +
    N'ORDER BY ' + QUOTENAME(@sortColumn) + N' ' +
    @direction + N', order_id ASC';

EXEC sys.sp_executesql @sql;
```

`QUOTENAME` is for identifiers; `direction` is a validated syntax token, not an identifier. `QUOTENAME` does not replace allowlists and has an input length limit.

## 10. MySQL: PREPARE/EXECUTE and Identifiers

MySQL prepared statements bind values:

```sql
PREPARE stmt FROM
    'SELECT order_id, total_amount
     FROM sales_orders
     WHERE tenant_id = ?
       AND status = ?';

SET @p_tenant_id = 10;
SET @p_status = 'PAID';

EXECUTE stmt USING @p_tenant_id, @p_status;
DEALLOCATE PREPARE stmt;
```

MySQL typically uses backticks to quote identifiers:

```sql
SELECT `order_id`, `total_amount`
FROM `sales_orders`;
```

The backticks around identifiers in this example quote the column and table names. If an identifier contains an internal backtick, escape it per MySQL rules; never wrap blindly without inspecting content.

Dynamic identifiers must be allowlisted and quoted/escaped per MySQL rules. MySQL's `QUOTE(str)` function escapes string literals, **not identifiers**.

In stored procedures, when selecting tables dynamically, accept names only from a server-side allowlist, quote identifiers per MySQL rules, and assemble the `PREPARE` string. Values like tenant IDs still pass through `EXECUTE ... USING` placeholders—never concatenate request values into SQL strings. `PREPARE` statements have session scope; remember `DEALLOCATE` and state management when using connection pools.

## 11. IN, LIKE, and Easily Confused Positions

### 11.1. A Single IN Placeholder Does Not Accept a CSV List

```sql
SELECT *
FROM sales_orders
WHERE order_id IN (?);
```

Binding `'1001,1002,1003'` sends **a single string value**, not three elements.

In JDBC, generate the exact number of `?` markers matching the element count and bind each ID individually. The concatenated text consists solely of code-generated `?` markers, never data. Handle empty lists explicitly instead of producing `IN ()`.

PostgreSQL can bind a typed array:

```sql
SELECT order_id
FROM sales_orders
WHERE order_id = ANY($1::BIGINT[]);
```

Here `$1` is an array value, not an identifier.

### 11.2. LIKE and Wildcards

```sql
SELECT order_id
FROM sales_orders
WHERE customer_name LIKE $1;
```

Binding prevents SQL injection. However, `%` and `_` inside the value still act as LIKE wildcards. If business rules demand literal matching, escape them using dedicated LIKE escape rules.

### 11.3. Other Structural Positions

You cannot bind column names in `SELECT`, `GROUP BY`, `JOIN`, aliases, constraint/index/sequence names, function/operator names, or `NULLS FIRST`/`LAST` tokens. When dynamic choices are needed, map to code-defined structures.

A JSON path can be passed as a value to functions like `jsonb_path_query(document, $1::jsonpath)` where supported. That is a function argument, not a SQL identifier; still control whether the path can access sensitive fields.

## 12. Pagination and Resource Limits

PostgreSQL:

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE tenant_id = $1
ORDER BY created_at DESC, order_id ASC
LIMIT $2 OFFSET $3;
```

Tenant, limit, and offset are bound values. Column names and sort directions remain fixed. SQL Server uses different pagination syntax:

```sql
SELECT order_id, created_at, total_amount
FROM dbo.sales_orders
WHERE tenant_id = @tenant_id
ORDER BY created_at DESC, order_id ASC
OFFSET @offset ROWS
FETCH NEXT @page_size ROWS ONLY;
```

Even when bound, `limit` must have a sensible maximum cap and `offset` must be non-negative. Large offsets are expensive; consider keyset pagination with a cursor containing the sort value and tie-breaker key.

## 13. Access Control and Dynamic SQL

Correctly quoting `payroll_private` does not prove the caller is authorized to read it. Verify business allowlists, caller permissions, trusted tenant context, and database privileges.

Never concatenate a request's tenant ID into a table name suffix. If tenant-specific tables are required, map tenant to object from server-side metadata and check permissions. Many systems are better off using a shared table with `tenant_id` and authorization policies rather than thousands of dynamic tables.

In PostgreSQL, unqualified names depend on `search_path`. In high-privilege functions, pin `search_path`, use schema-qualified objects, restrict `CREATE` in trusted schemas, and audit `SECURITY DEFINER`.

Detailed SQL errors can expose schemas. Return appropriate validation messages to clients, log controlled internal details, and never leak raw SQL or stack traces externally.

## 14. Query Builders and ORMs

Query builders normally provide APIs separating identifiers from values, such as `where(column, value)` and `orderBy(column, direction)`. Use the library's structured APIs while still mapping column names through an allowlist.

Avoid passing request input into raw APIs like `orderByRaw`, `whereRaw`, or `selectRaw`, which bypass standard quoting and binding.

ORMs do not erase differences across DBMSs. Generated SQL varies in placeholders, quoting, `LIMIT`/`OFFSET`, `RETURNING`/`OUTPUT`, and pagination syntax. Inspect the actual generated SQL when debugging or optimizing.

## 15. Common Mistakes

### Mistake 1 — Using a Placeholder for a Table Name

`FROM ?` does not substitute a relation name. Identifiers must be composed separately.

### Mistake 2 — Using a Placeholder for a Column Name

`SELECT ?` generally returns a constant value, not the column matching the bound string.

### Mistake 3 — Using a Placeholder for ASC/DESC

Sort direction is a grammar token, not a data value.

### Mistake 4 — Thinking PreparedStatement Is Safe Even After Concatenating Raw SQL

`PreparedStatement` protects placeholders; it cannot undo raw strings concatenated from requests earlier.

### Mistake 5 — Concatenating sortBy Directly

Map API keys to fixed column names; never concatenate raw input.

### Mistake 6 — Validating Direction Yet Using the Original String

After validation, use canonical constant tokens `ASC` or `DESC`.

### Mistake 7 — Quoting Identifiers and Skipping the Allowlist

Quoting protects grammar; it does not decide which objects may be accessed.

### Mistake 8 — Quoting schema.table as One Identifier

`format('%I', 'archive.sales_orders')` quotes a single name containing a dot. Use `format('%I.%I', schema, table)`.

### Mistake 9 — Using %s for Untrusted Input

`%s` interpolates verbatim. Use `%I` for identifiers and `USING` for values.

### Mistake 10 — Using %L Instead of USING Everywhere

`%L` quotes literals, whereas `USING` is generally preferable for values in PL/pgSQL dynamic SQL.

### Mistake 11 — Using %I for ASC/DESC

`"DESC"` is an identifier, not a sort-direction token. Validate and use fixed tokens.

### Mistake 12 — Hand-Quoting by Prepending/Appending Quotes

Identifiers containing internal delimiters break strings. Use dedicated quoting APIs and allowlists.

### Mistake 13 — Thinking Identifier Quoting Grants Authorization

Valid syntax quoting does not replace business or database permissions.

### Mistake 14 — Binding an IN List as One String

One placeholder holds one value. Generate placeholders matching element count or use array/table-valued parameters.

### Mistake 15 — Producing IN () for Empty Lists

Handle empty lists explicitly; do not assume every DBMS accepts empty `IN ()`.

### Mistake 16 — Confusing LIKE Wildcards With Injection

Binding blocks SQL grammar alteration; LIKE escaping controls wildcards inside patterns.

### Mistake 17 — Allowing Any Column Simply Because It Exists

Allow only columns matching the API contract and caller permissions.

### Mistake 18 — Omitting a Tie-Breaker

Rows sharing sort values need a unique secondary key for stable pagination.

### Mistake 19 — Allowing Unbounded Limits

Binding does not prevent resource exhaustion. Validate `limit` and `offset`.

### Mistake 20 — Building Table Names Dynamically From Tenant IDs

Use server-side mappings and permission checks; never splice input into table names.

### Mistake 21 — Assuming ORMs Protect Raw Fragments Automatically

Never pass request strings directly into `orderByRaw`/`whereRaw`/`selectRaw`.

### Mistake 22 — Ignoring search_path in High-Privilege Functions

Schema qualification and a safe `search_path` are critical for privileged dynamic SQL.

### Mistake 23 — Using MySQL's QUOTE() for Identifiers

`QUOTE()` formats string literals, not table/column identifiers.

### Mistake 24 — Thinking QUOTENAME Replaces an Allowlist

`QUOTENAME` quotes an identifier; it does not prove the caller may select that object.

### Mistake 25 — Concatenating Tenant Values Into Dynamic SQL

Even integers should pass through `USING` or `sp_executesql` parameters.

### Mistake 26 — Skipping Tests With Special Characters

Test keyword names, quotes, dots, backticks, Unicode, and malicious payloads.

## 16. Practice Exercises With Solutions

### Exercise 1 — Classify tenant_id

In `WHERE tenant_id = $1`, is `$1` structure or value?

**Solution:** Data value; the tenant ID can be bound.

### Exercise 2 — Table Name

Can you write `FROM $1` and bind `'sales_orders'` in PostgreSQL?

**Solution:** No. `$1` is a value expression, not an identifier.

### Exercise 3 — Column Name

Does binding `'total_amount'` to `SELECT ? FROM sales_orders` retrieve that column?

**Solution:** No. It returns the literal string `'total_amount'` for each row.

### Exercise 4 — Sort Direction

Can you bind `'DESC'` into `ORDER BY created_at ?`?

**Solution:** No. Validate direction to `ASC`/`DESC` and use a fixed token.

### Exercise 5 — Status Value

Write safe JDBC for `WHERE status = ?`.

```java
PreparedStatement ps = connection.prepareStatement(
    "SELECT order_id FROM sales_orders WHERE status = ?"
);
ps.setString(1, status);
```

**Solution:** `status` is bound separately.

### Exercise 6 — Sort Key Allowlist

An API receives `total`. Which column does it map to?

**Solution:** Per server-side map, e.g., `total` → `total_amount`.

### Exercise 7 — Sensitive Column

An API receives `password_hash`, and that column exists. Should it be allowed?

**Solution:** No, unless explicitly part of the exposed contract.

### Exercise 8 — Valid Directions

**Solution:** `ASC` and `DESC`; reject anything else.

### Exercise 9 — PostgreSQL Schema/Table Quoting

```sql
format('%I.%I', 'archive', 'sales_orders_2025')
```

**Solution:** Quotes two separate identifiers.

### Exercise 10 — Misusing a Single %I

Why does `format('%I', 'archive.sales_orders')` differ from `%I.%I`?

**Solution:** A single `%I` quotes one identifier containing a literal dot.

### Exercise 11 — %I or %L?

**Solution:** `%I` for identifiers; bind values via `USING` whenever possible. `%L` quotes literals when embedding is required.

### Exercise 12 — Is %s Safe?

**Solution:** Not for raw input; `%s` inserts text verbatim.

### Exercise 13 — PostgreSQL Dynamic SQL

```sql
v_sql := format(
    'SELECT count(*) FROM %I.%I WHERE tenant_id = $1',
    p_schema, p_table
);
EXECUTE v_sql INTO v_count USING p_tenant_id;
```

**Solution:** Quotes identifiers separately, binds tenant, and allowlists the schema/table pair.

### Exercise 14 — LIMIT

Can PostgreSQL use `LIMIT $1 OFFSET $2`?

**Solution:** Yes; these are numeric values, though validation is still required.

### Exercise 15 — Single IN Placeholder

Does `IN (?)` bound to `"1001,1002"` represent two IDs?

**Solution:** No, that is one value. Generate two placeholders or use an array.

### Exercise 16 — ANY

```sql
WHERE order_id = ANY($1::BIGINT[])
```

**Solution:** `$1` is an array value, not an identifier.

### Exercise 17 — QUOTENAME

Does `QUOTENAME(@tableName)` replace an allowlist?

**Solution:** No. It quotes the identifier without granting access.

### Exercise 18 — sp_executesql

Should a tenant ID be concatenated into the string or passed as a parameter?

**Solution:** Pass as a `sp_executesql` parameter.

### Exercise 19 — MySQL Identifiers

What does MySQL typically use to quote identifiers?

**Solution:** Backticks. `QUOTE()` is for string literals.

### Exercise 20 — LIKE Wildcards

Is binding `%admin%` into `LIKE ?` an injection flaw?

**Solution:** Not SQL injection due to parameter binding, though `%` still acts as a LIKE wildcard.

### Exercise 21 — Constant ORDER BY

Does `ORDER BY ?` bound to `'created_at'` sort by that column?

**Solution:** No; it sorts by a constant value expression.

### Exercise 22 — Aliases

Can an alias be bound with `AS ?`?

**Solution:** No. Aliases are SQL structure; use fixed/mapped names.

### Exercise 23 — Dynamic Schema

Should `archive.sales_orders` be passed directly into a single `%I`?

**Solution:** No, if schema and table are separate. Use `%I.%I` after allowlist validation.

### Exercise 24 — ASC; DROP

An API receives `ASC; DROP TABLE ...` where only `ASC`/`DESC` are allowed. How should it handle this?

**Solution:** Reject immediately because it does not match the allowlist.

### Exercise 25 — Quoting and Authorization

A `payroll` table is properly quoted. Can an ordinary user read it?

**Solution:** Only when business authorization and database privileges permit it.

## 17. Quick Reference Table

| Element | Safe handling |
|---|---|
| ID, status, email, date values | Bind parameter |
| `LIMIT`/`OFFSET` | Bind when DB/driver supports; validate bounds |
| `IN` lists | Generate placeholders or use array/table-valued parameters |
| Schema/table/column names | Allowlist + identifier quoting |
| `ASC`/`DESC` | Allowlist/enum and fixed tokens |
| `NULLS FIRST`/`LAST` | Allowlist or fixed |
| `ORDER BY` expressions | Map to code-defined expressions |
| PostgreSQL identifiers | `format('%I')` or `Identifier` API |
| PostgreSQL dynamic values | `EXECUTE ... USING` |
| PostgreSQL `schema.table` | `format('%I.%I')` |
| SQL Server identifiers | `QUOTENAME` + allowlist |
| SQL Server values | `sp_executesql` parameters |
| MySQL identifiers | Proper backtick quoting + allowlist |
| Java JDBC | `PreparedStatement` for values; map identifiers |
| Python psycopg | `sql.Identifier` for identifiers; params for values |
| ORMs | Separate identifier/value APIs; avoid raw fragments |
| Valid but unauthorized names | Reject via authorization |
| High-privilege functions | Schema qualification, safe `search_path`, least privilege |

## Conclusion

**Parameter binding protects data values, but cannot substitute table names, column names, or SQL syntax tokens.** The database must know the statement structure first, then receive values attached to expression slots.

When dynamic query structure is required:

- **Always bind values whenever possible**: tenant IDs, statuses, timestamps, IDs, search terms, limits, and offsets.
- **Table, schema, and column names must be chosen from allowlists** defined by the app/server; quote properly per DBMS using `%I`, `QUOTENAME`, `sql.Identifier`, or the equivalent API.
- **`ASC`/`DESC` and other grammar tokens must be validated into fixed choices**; never use placeholders or identifier quoting for sort directions.
- **Identifier quoting is not authorization**: a properly quoted name can still point to an object the caller is forbidden to access.
- **Dynamic SQL must separate structure from values**: PostgreSQL uses `format` + `EXECUTE ... USING`, SQL Server uses `QUOTENAME` + `sp_executesql`, and drivers/ORMs provide dedicated composition APIs.
- **Static SQL or structured query builders are usually better** when only a handful of structures are supported. Use dynamic SQL only when identifiers or target objects must truly vary.

The habit to keep is **never concatenating user data into SQL, never accepting raw identifiers or raw expressions from clients, and never confusing quoting with access permissions**. When the boundary between structure and values stays sharp, dynamic queries remain flexible while keeping injection, data scope, and execution privileges firmly under control.
