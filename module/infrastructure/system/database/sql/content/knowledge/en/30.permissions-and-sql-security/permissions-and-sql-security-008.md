# Allowlists When Building Dynamic SQL

In **Database SQL**, some queries must change their structure based on runtime choices: choosing a report source, sort column, sort direction, filter operator, or returned field list. When an application constructs statements from these runtime choices, it uses **dynamic SQL**.

Dynamic SQL is useful, yet easily causes **SQL injection** if input is concatenated directly into SQL strings. A core defense is an **allowlist**: accept only structural choices approved by the system; reject everything else.

An allowlist must pair with **bind parameters**. Both mechanisms solve two different categories of elements:

- **Bind parameters** separate data values from SQL: order status, customer ID, start date, maximum count.
- **Allowlists** constrain SQL structural elements that cannot be bound directly: schema names, table names, column names, operators, sort directions, metric names, or report types.

A syntactically properly quoted table name can still be **a table the caller is forbidden to access**. Therefore, verify permission policies first, then construct the statement using DBMS-appropriate quoting and binding mechanisms.

## 1. What Is Dynamic SQL?

A static query has a fixed structure:

```sql
SELECT order_id, created_at, total_amount
FROM app.orders
WHERE status = $1;
```

The SELECT structure, column list, table, and condition are already fixed. Only the `status` value changes per call.

Dynamic SQL builds or executes a statement from components determined at runtime:

```sql
-- PostgreSQL PL/pgSQL:
EXECUTE
    'SELECT order_id FROM app.orders WHERE status = $1'
USING p_status;
```

The statement executes dynamically, yet `p_status` is still passed via a bind parameter. There is no need to concatenate that value into the string.

Another example with varying structure:

```sql
EXECUTE format(
    'SELECT order_id, total_amount
       FROM app.orders
      ORDER BY %I DESC',
    v_allowed_column
);
```

A column name cannot be passed as a `$1` value in an identifier position. Thus you must pick the identifier from an allowlist and quote it properly.

Dynamic SQL is useful for multi-source reporting, search screens with optional sorting, admin tools, versioned ETL, or DDL generated from trusted metadata. When structure does not need to vary, **static SQL is usually simpler** and easier to authorize, test, and optimize.

## 2. Distinguishing Values, Identifiers, and SQL Syntax

| Element | Example | Directly bindable? | How to handle |
| --- | --- | --- | --- |
| Data value | `'PAID'`, `42`, dates | Yes | Prepared statement / `USING` |
| Schema name | `app` | No | Allowlist, then quote identifier |
| Table name | `orders` | No | Allowlist, then quote identifier |
| Column name | `created_at` | No | Allowlist, then quote identifier |
| Sort direction | `ASC`, `DESC` | No | Map token to syntax constant |
| Operator | `=`, `>=`, `LIKE` | No | Map token to fixed operator |
| SQL fragment | `GROUP BY`, `NULLS LAST` | No | Select code-defined fragment |
| List of values | IDs 1, 2, 3 | Should not concatenate strings | Array/table-valued parameter or multiple binds |
| Function name | `COUNT`, `SUM` | No | Allowlist function and output type |

Safe example:

```sql
SELECT order_id
FROM app.orders
WHERE status = $1;
```

Dangerous example:

```sql
-- Do not do this:
v_sql := 'SELECT order_id FROM app.orders WHERE status = '''
         || p_status || '''';
EXECUTE v_sql;
```

If `p_status` contains quotes and extra syntax, the final SQL can be altered. A prepared statement keeps it strictly as **a data value**, not part of the statement.

Nor can a column name be bound like this:

```sql
SELECT $1
FROM app.orders;
```

If `$1` equals `'total_amount'`, the query returns that literal string as a value; it does not read the `total_amount` column. Dynamic column selection requires an allowlist + identifier quoting.

## 3. An Allowlist Is a Policy, Not a Character Filter

An allowlist answers the question: **which exact objects and operations may the caller select?**

For instance, a reporting API allows only datasets `orders`, `customers`; sort keys `created_at`, `total_amount`; directions `asc`, `desc`; operators `eq`, `gte`; and published output fields. Every other token must be rejected.

Never use "strip dangerous characters and accept whatever remains." Input `created_at; DROP TABLE users` does not become valid merely by deleting semicolons. The right policy is that the token does not exist in the published list.

| Approach | Rule | Limitation |
| --- | --- | --- |
| Allowlist | Accept only approved choices | Requires explicit list management |
| Denylist | Block certain strings/characters | Cannot enumerate every dangerous syntax |
| Identifier regex | Allow only letters/digits/underscores | Syntactically valid names can still be unauthorized |
| Quote identifier | Escape names per DBMS syntax | Does not decide access permissions |

The name `salary` may be syntactically valid and properly quoted, yet if the reporting role cannot select the salary column, it must still be rejected. **Allowlists decide what is permitted; quoting only protects syntax.**

## 4. Use Public Tokens Mapped to Internal Names

Separating API names from physical identifiers keeps contracts stable.

For example, an API sends tokens `newest`, `oldest`, or `largest`:

| API Token | SQL Column | Direction |
| --- | --- | --- |
| `newest` | `created_at` | `DESC` |
| `oldest` | `created_at` | `ASC` |
| `largest` | `total_amount` | `DESC` |
| `smallest` | `total_amount` | `ASC` |

Public tokens can remain unchanged even when a schema renames `created_at` to `submitted_at`. You simply update the internal mapping and tests.

The map should live in code or configuration managed by authorized owners. If an allowlist lives in a database table that end users can edit themselves, write access to that table becomes part of the security surface.

## 5. Deny by Default (Fail Closed)

When a token does not match the allowlist:

- Return a clear input error.
- Do not execute SQL with the unknown identifier.
- Do not drop the filter to broaden the query.
- Do not fall back to `SELECT *`.
- Do not automatically quote and execute unapproved input.

```text
Receive token
    |
    v
In allowlist?
  /          \
Yes            No
|               |
v               v
Get mapped      Reject request
internal name   Do not execute SQL
|
v
Quote identifier
|
v
Build and execute SQL statement
```

Falling back to a default sort is only suitable when the API contract explicitly specifies that behavior. For sensitive operations, rejecting is usually better so callers see invalid requests, while logging the exact requested choice.

## 6. Normalize Input Before Matching

You can accept case variations for direction tokens by trimming and lowercasing: `ASC`, `asc`, `Asc` can normalize to `asc`. An alias `created-at` can map to `created_at` if explicitly published in the API.

However, define the canonical form first:

1. Pick a canonical representation.
2. Normalize per strict protocol rules.
3. Match strictly against the allowlist.
4. Retrieve the internal identifier from the mapping.
5. Quote the identifier per DBMS rules.

Never let normalization transform strange input into another name the caller is unauthorized to select. Be cautious of Unicode lookalikes, control characters, and case-insensitive collations.

## 7. Risks of Concatenating Input Into ORDER BY

Naive code:

```text
sql = "SELECT order_id, total_amount
       FROM app.orders
       ORDER BY " + sort_column + " " + sort_direction
```

If raw input is concatenated, callers can inject unintended syntax. Bound `WHERE` values elsewhere do not protect these two `ORDER BY` slots.

Correct approach:

- Column token must be in the allowlist.
- Direction accepts only the two mapped constants.
- Identifier is quoted using the DBMS API.
- Filter values remain bound.
- Never splice raw request strings into SQL.

For example, the API sends `amount` and `desc`; code maps them to identifier `total_amount` and fragment `DESC`. Callers must never supply raw expressions like `total_amount DESC NULLS LAST; ...`.

## 8. PostgreSQL: EXECUTE ... USING for Values

In PL/pgSQL:

```sql
DO $$
DECLARE
    v_status TEXT := 'PAID';
    v_count BIGINT;
BEGIN
    EXECUTE
        'SELECT count(*) FROM app.orders WHERE status = $1'
    INTO v_count
    USING v_status;

    RAISE NOTICE 'Order count: %', v_count;
END;
$$;
```

In the dynamic SQL, `$1` is a placeholder and `USING v_status` supplies the value. The value is not concatenated into the SQL string; PostgreSQL passes it via binding.

Multiple placeholders can be used:

```sql
EXECUTE
    'SELECT order_id
       FROM app.orders
      WHERE status = $1
        AND created_at >= $2
      LIMIT $3'
INTO v_order_id
USING p_status, p_from_date, p_limit;
```

Placeholders bind by position in `USING`. If only values vary in a SQL statement, dynamic SQL is unnecessary; a static parameterized query usually suffices.

## 9. PostgreSQL: format('%I') for Identifiers

PostgreSQL `format()` has three key placeholders:

| Placeholder | Meaning |
| --- | --- |
| `%I` | Quote SQL identifier |
| `%L` | Quote SQL literal |
| `%s` | Insert raw text string without quoting |

Example:

```sql
SELECT format(
    'SELECT * FROM %I.%I WHERE status = $1',
    'app',
    'orders'
);
```

`%I` handles identifier quoting, even when names contain uppercase letters or special characters.

However, the following **only protects syntax**, not policy:

```sql
v_sql := format('SELECT * FROM %I', p_table);
EXECUTE v_sql;
```

If a caller passes `payroll`, the SQL is syntactically valid yet crosses business authorization boundaries. Always check `p_table` against an allowlist before calling `format`.

### 9.1. %L and quote_literal

Literals can be built with `%L`, yet for data values, **`USING` is usually better**: it preserves data types, handles NULL cleanly, avoids serializing to SQL text, and isolates data from structure.

PostgreSQL also provides `quote_ident()`, `quote_literal()`, and `quote_nullable()`. They assist SQL text construction, not access decisions. Prefer `format('%I', ...)` for identifiers and `USING` for data.

## 10. PostgreSQL: Function Supporting Allowlisted Sorting

Assuming a table:

```sql
CREATE SCHEMA app;

CREATE TABLE app.orders (
    order_id BIGINT PRIMARY KEY,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL
);
```

A function allowing sorting only by date or amount:

```sql
CREATE OR REPLACE FUNCTION app.search_orders(
    p_sort_key TEXT,
    p_direction TEXT,
    p_status TEXT,
    p_limit INTEGER
)
RETURNS TABLE (
    order_id BIGINT,
    created_at TIMESTAMPTZ,
    total_amount NUMERIC(12,2),
    status TEXT
)
LANGUAGE plpgsql
AS $func$
DECLARE
    v_sort_column TEXT;
    v_direction TEXT;
BEGIN
    CASE p_sort_key
        WHEN 'date' THEN
            v_sort_column := 'created_at';
        WHEN 'amount' THEN
            v_sort_column := 'total_amount';
        ELSE
            RAISE EXCEPTION USING
                ERRCODE = '22023',
                MESSAGE = 'Unsupported sort key';
    END CASE;

    CASE lower(btrim(p_direction))
        WHEN 'asc' THEN
            v_direction := 'ASC';
        WHEN 'desc' THEN
            v_direction := 'DESC';
        ELSE
            RAISE EXCEPTION USING
                ERRCODE = '22023',
                MESSAGE = 'Sort direction must be asc or desc';
    END CASE;

    IF p_limit IS NULL OR p_limit < 1 OR p_limit > 100 THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'Limit must be between 1 and 100';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT o.order_id, o.created_at, o.total_amount, o.status
           FROM app.orders AS o
          WHERE o.status = $1
          ORDER BY o.%I %s, o.order_id DESC
          LIMIT $2',
        v_sort_column,
        v_direction
    )
    USING p_status, p_limit;
END;
$func$;
```

Breakdown:

1. Requests only send tokens `date` or `amount`.
2. `CASE` maps the token to an internal identifier.
3. Direction accepts only predefined `ASC` or `DESC`.
4. `%I` quotes the column name.
5. `%s` receives only `v_direction` mapped from two safe constants; raw request input never reaches `%s`.
6. `p_status` and `p_limit` are bound via `USING`.
7. `order_id DESC` acts as a tie-breaker so order stays deterministic on equal sort values.
8. `LIMIT` is bounded to prevent oversized data fetches.

Call:

```sql
SELECT *
FROM app.search_orders('date', 'desc', 'PAID', 20);
```

Invalid token:

```sql
-- Expected SQLSTATE 22023; never executes SQL with unknown column name.
SELECT *
FROM app.search_orders('salary', 'desc', 'PAID', 20);
```

This is a standalone example. In real deployments, use approved objects, grant `EXECUTE` to the right roles, and verify source-table privileges.

## 11. When Is Static SQL Better?

With only two options, two `IF` branches or static SQL with `CASE` can work. Conceptual example:

```sql
SELECT order_id, created_at, total_amount
FROM app.orders
WHERE status = $1
ORDER BY
    CASE WHEN $2 = 'date' THEN created_at END DESC,
    CASE WHEN $2 = 'amount' THEN total_amount END DESC,
    order_id DESC
LIMIT $3;
```

Depending on the DBMS, `CASE` expressions may need compatible types or separate branches when columns have different types. Static SQL advantages: no identifier assembly, easy review, simple grants, and fewer quoting errors. Use dynamic SQL only when structure truly varies and the benefit is clear.

## 12. Allowlisting Table and Schema Names

If a routine selects a reporting source, map business tokens to schema/table pairs:

| Caller token | Schema | Table |
| --- | --- | --- |
| `orders` | `reporting` | `orders_view` |
| `customers` | `reporting` | `customers_view` |
| `products` | `reporting` | `products_view` |

Never accept an arbitrary `schema.table` string and split on dots. Quoted identifiers can contain dots; string splitting is not equivalent to a SQL parser.

PostgreSQL pattern:

```sql
CASE p_dataset
    WHEN 'orders' THEN
        v_schema := 'reporting';
        v_table := 'orders_view';
    WHEN 'customers' THEN
        v_schema := 'reporting';
        v_table := 'customers_view';
    ELSE
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'Unsupported dataset';
END CASE;

v_sql := format(
    'SELECT * FROM %I.%I WHERE created_at >= $1',
    v_schema,
    v_table
);

RETURN QUERY EXECUTE v_sql USING p_from_date;
```

If views have different column shapes, never force them into one result type with `SELECT *`. Create separate APIs or a shared output structure with a defined schema.

Using explicit `schema.table` reduces reliance on `search_path` or default schemas. Still, qualification and quoting do not replace allowlists: the schema/table pair must belong to the caller's permitted scope.

## 13. Allowlisting SELECT Column Lists

A reporting tool might let callers choose several fields:

```json
{
  "fields": ["order_id", "created", "amount"]
}
```

Mapping:

| API Token | SQL Identifier |
| --- | --- |
| `order_id` | `order_id` |
| `created` | `created_at` |
| `amount` | `total_amount` |

Every token must be verified before entering the `SELECT` list. If column count varies, iterate through tokens, map each to its identifier, and apply `format('%I', ...)` to each column.

Specify clearly: are empty lists allowed; are duplicate columns allowed; does order follow the request; are sensitive columns barred by role; is the output type stable; and which columns are permitted in `WHERE` and `ORDER BY`?

Never use `information_schema.columns` as the sole allowlist. The catalog tells you a column exists, not whether the caller is authorized to select it for this purpose.

## 14. Allowlisting Operators and Filter Expressions

An API may publish:

| Token | Internal SQL syntax |
| --- | --- |
| `eq` | `=` |
| `gte` | `>=` |
| `lte` | `<=` |
| `contains` | `ILIKE` or a defined expression |
| `is_null` | `IS NULL` |

Never concatenate raw operators. Map the token:

```sql
CASE p_operator
    WHEN 'eq' THEN v_operator := '=';
    WHEN 'gte' THEN v_operator := '>=';
    WHEN 'lte' THEN v_operator := '<=';
    ELSE
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'Unsupported filter operator';
END CASE;
```

Then insert the internal operator and bind the value:

```sql
v_sql := format(
    'SELECT order_id FROM app.orders WHERE total_amount %s $1',
    v_operator
);
RETURN QUERY EXECUTE v_sql USING p_amount;
```

Here `%s` receives only one of three constant strings generated by `CASE`. For `IS NULL`, take a dedicated branch because it is syntax, not a comparison against a bound value. Never write `column = NULL` to match NULLs.

## 15. IN Lists: Bind an Array Instead of Concatenating Values

Never concatenate an ID list into a string. PostgreSQL can bind an array:

```sql
SELECT order_id
FROM app.orders
WHERE customer_id = ANY($1::BIGINT[]);
```

In PL/pgSQL dynamic SQL:

```sql
EXECUTE
    'SELECT order_id FROM app.orders WHERE customer_id = ANY($1)'
USING p_customer_ids;
```

`p_customer_ids` is a properly typed array, e.g., `BIGINT[]`. The list stays a single typed value, not a SQL string.

For large lists, consider array parameters, table-valued parameters (SQL Server), temporary/staging tables, or bulk loading. Cap item counts and processing resources.

## 16. LIKE and Wildcards Have Their Own Semantics

Binding parameters:

```sql
SELECT order_id
FROM app.orders
WHERE customer_name ILIKE $1;
```

already protects SQL structure. However, `%` and `_` inside the value still act as LIKE wildcards. That is not SQL injection, yet it can make searches match far more broadly than expected.

To match literal strings, escape wildcards per LIKE rules with an appropriate `ESCAPE` clause, then bind the processed pattern. **Wildcard escaping differs from SQL escaping**. Also cap search-term length and evaluate performance of leading-`%` patterns.

## 17. ORDER BY, NULLS FIRST/LAST, and Tie-Breakers

`ASC`, `DESC`, `NULLS FIRST`, and `NULLS LAST` are all syntax, not bindable values. If an API allows choosing null ordering, map dedicated tokens:

| Token | Fragment |
| --- | --- |
| `nulls_first` | `NULLS FIRST` |
| `nulls_last` | `NULLS LAST` |

Never accept raw fragments like `DESC NULLS LAST; ...`.

Deterministic ordering should include a unique secondary key:

```sql
ORDER BY created_at DESC, order_id DESC
```

Sorting solely by a non-unique timestamp leaves relative order undefined for ties, causing pagination duplicates or skips. Also evaluate role rules: a caller may be allowed to sort by date, yet forbidden to sort by a secret column whose ordering could leak information.

## 18. Allowlisting Aggregate Functions

If an API lets users choose a metric, map tokens to fixed expressions:

| Token | SQL expression |
| --- | --- |
| `count` | `COUNT(*)` |
| `sum_amount` | `SUM(total_amount)` |
| `avg_amount` | `AVG(total_amount)` |
| `max_amount` | `MAX(total_amount)` |

Never concatenate arbitrary function names from input. A syntactically valid SQL function name does not mean the caller is allowed to invoke it. Some functions read sensitive data or cause side effects under their privileges.

Function allowlists must also consider return types, NULL semantics, data sensitivity, and execution privileges.

## 19. Never Use Catalogs as Automatic Allowlists

`information_schema.tables` shows which tables exist; `information_schema.columns` shows which columns exist. They do not define which objects callers are permitted to select.

For example, a service account may have read access to `app.orders`, `app.customers`, and `hr.payroll`, yet the reporting API only exposes the first two views. Allowlists must reflect the **API contract and role**, not all physical privileges of the service account.

## 20. SECURITY DEFINER and Least Privilege

PostgreSQL functions default to invoker privileges; `SECURITY DEFINER` functions run with the owner's privileges. If a definer routine holds broad privileges and lets callers pick arbitrary tables, it becomes a privilege-escalation bypass.

Guidelines:

1. Prefer invoker rights if callers can hold the required permissions directly.
2. When definer is needed, give the owner minimal privileges.
3. Explicitly schema-qualify schemas, tables, and functions.
4. Set a safe `search_path`, never placing caller-writable schemas ahead of trusted ones.
5. Never accept free-form schemas, tables, or functions from input.
6. Keep allowlists narrow per use case and role.
7. Revoke `EXECUTE` from `PUBLIC` if the privileged function is not meant for every role.
8. Test using realistic low-privilege roles, not just superuser.

Example configuration:

```sql
CREATE FUNCTION reporting.safe_count(p_status TEXT)
RETURNS BIGINT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, reporting, pg_temp
AS $$
BEGIN
    RETURN (
        SELECT count(*)
        FROM reporting.orders_view
        WHERE status = p_status
    );
END;
$$;
```

This is illustrative only; it does not make a function safe unless owner privileges, schemas, and dependencies are thoroughly audited. Sensitive object names should still be fully qualified.

## 21. Dynamic SQL and Tenant Isolation

In multi-tenant systems, tenant IDs must come from a **trusted authentication context**, never blindly from client-sent JSON.

```sql
EXECUTE
    'SELECT order_id, total_amount
       FROM app.orders
      WHERE tenant_id = $1
        AND status = $2'
USING v_authenticated_tenant_id, p_status;
```

Bind parameters protect syntax, not tenant authorization. If a caller submits another tenant ID and the service trusts it, cross-tenant data leaks even without SQL injection.

Dataset allowlists can also be role-scoped. Sales readers only select order/customer views; inventory readers only select product/stock views; finance has dedicated views. Never trust free-form role/tenant fields in requests.

## 22. SQL Server: QUOTENAME and sp_executesql

SQL Server uses `sp_executesql` to run parameterized dynamic SQL:

```sql
DECLARE @status NVARCHAR(20) = N'PAID';
DECLARE @sql NVARCHAR(MAX) =
    N'SELECT OrderId, TotalAmount
      FROM dbo.Orders
      WHERE Status = @p_status;';

EXEC sys.sp_executesql
    @sql,
    N'@p_status NVARCHAR(20)',
    @p_status = @status;
```

`@p_status` is bound. Never concatenate `status` into the SQL.

`QUOTENAME()` quotes identifiers per SQL Server rules, using square brackets by default. You must still apply an allowlist first:

```sql
IF @dataset = N'orders'
    SET @tableName = N'Orders';
ELSE IF @dataset = N'customers'
    SET @tableName = N'Customers';
ELSE
    THROW 51001, 'Dataset is not allowed', 1;

SET @sql =
    N'SELECT COUNT(*)
      FROM dbo.' + QUOTENAME(@tableName) + N'
      WHERE Status = @p_status;';

EXEC sys.sp_executesql
    @sql,
    N'@p_status NVARCHAR(20)',
    @p_status = @status;
```

The table name comes from an allowlist; `status` stays bound. `QUOTENAME` has a `sysname` identifier length limit (128 characters); overly long inputs can return `NULL`, so validate bounds.

### 22.1. Dynamic Sorting in SQL Server

Map sort tokens to column names and quote with `QUOTENAME`; map directions strictly to the two constants `ASC`/`DESC`. Direction is a keyword, not an identifier, so never quote it with `QUOTENAME`.

```sql
IF @sortKey = N'date'
    SET @sortColumn = N'CreatedAt';
ELSE IF @sortKey = N'amount'
    SET @sortColumn = N'TotalAmount';
ELSE
    THROW 51002, 'Sort key is not allowed', 1;

IF @direction = N'asc'
    SET @directionSql = N'ASC';
ELSE IF @direction = N'desc'
    SET @directionSql = N'DESC';
ELSE
    THROW 51003, 'Sort direction is not allowed', 1;
```

Only the mapped values are interpolated into SQL. Never use raw request values for these two variables.

## 23. MySQL/MariaDB: PREPARE and Bind Markers

MySQL/MariaDB prepared statements use `?` placeholders for values:

```sql
SET @status_value = 'PAID';

SET @sql_text =
    'SELECT order_id, total_amount
       FROM orders
      WHERE status = ?';

PREPARE stmt FROM @sql_text;
EXECUTE stmt USING @status_value;
DEALLOCATE PREPARE stmt;
```

Table and column names cannot be bound. When choosing tables, use `CASE`/`IF` allowlists to assign internal names and quote identifiers properly using MySQL backticks. If escaping backticks inside identifiers yourself, follow exact MySQL rules and check limits; never write sloppy escaping helpers.

`PREPARE` syntax inside routines and exact support vary across versions and engines. Check your target version rather than assuming all MySQL/MariaDB versions behave identically.

## 24. Oracle: Bind Variables and DBMS_ASSERT

Oracle dynamic SQL commonly uses `EXECUTE IMMEDIATE` or `DBMS_SQL`.

Binding values:

```sql
DECLARE
    v_status VARCHAR2(20) := 'PAID';
    v_count NUMBER;
BEGIN
    EXECUTE IMMEDIATE
        'SELECT COUNT(*) FROM orders WHERE status = :1'
        INTO v_count
        USING v_status;
END;
/
```

Oracle offers the `DBMS_ASSERT` package with functions such as `SIMPLE_SQL_NAME`, `SQL_OBJECT_NAME`, `ENQUOTE_NAME`, and `ENQUOTE_LITERAL`. They validate or quote specific name/literal forms, yet **do not replace policy allowlists**. A valid, existing table name may still lie outside the API's permitted objects.

Pattern: map tokens to approved names; validate/quote with `DBMS_ASSERT` if needed; build SQL with controlled identifiers; bind all values with `USING`; restrict execute and schema owner privileges. For dynamic bind counts or complex queries, `DBMS_SQL` can be a better fit.

## 25. SQLite: Prepared Statements in Application APIs

SQLite lacks built-in SQL stored procedures like PostgreSQL or SQL Server. Dynamic SQL is typically constructed in the application layer.

Python example:

```python
# Data values are bound:
cursor.execute(
    "SELECT order_id, total_amount "
    "FROM orders WHERE status = ?",
    (status,)
)
```

Dynamic column names must be mapped:

```python
sort_columns = {
    "date": "created_at",
    "amount": "total_amount",
}
directions = {
    "asc": "ASC",
    "desc": "DESC",
}

column = sort_columns.get(sort_key)
direction = directions.get(direction_key.lower())

if column is None or direction is None:
    raise ValueError("Sort option is not allowed")

sql = (
    "SELECT order_id, total_amount "
    "FROM orders "
    f"ORDER BY {column} {direction}, order_id DESC"
)
cursor.execute(sql, (status,))
```

Column and direction come strictly from code-controlled dictionaries. `status` stays bound. Never replace the dictionaries with raw input.

Even though SQLite runs in-process, SQL injection can still read, modify, or delete unintended data if SQL strings are built from raw input.

## 26. Proper Quoting Is Still Not Enough

Consider:

```sql
SELECT * FROM "payroll";
```

The statement is syntactically valid, yet if the endpoint only allows viewing order reports, `payroll` remains an unauthorized object.

Three layers must stay distinct:

| Layer | Question | Mechanism |
| --- | --- | --- |
| Authentication | Who is calling? | Session, identity, token, database role |
| Authorization | Which data may the caller choose? | Allowlists by role/tenant/use case |
| Syntax safety | How are names/values placed into SQL? | Bind parameters, identifier quoting |

`quote_ident`, `QUOTENAME`, and `DBMS_ASSERT` address only part of syntax/name checking. They do not replace authentication, authorization, or least privilege.

## 27. Second-Order SQL Injection

Dangerous input does not have to execute immediately on receipt:

1. A user saves `sort_column` into a configuration table.
2. A nightly job reads that configuration.
3. The job concatenates the value into `ORDER BY`.
4. The stored string alters the SQL when the job runs.

This is second-order injection: data is stored first and later misused as SQL syntax.

Therefore, validate at the **point of execution**, including data read from the database; restrict write access to configuration tables; do not trust legacy rows merely because an older app version validated them; and validate structural choices during migrations and imports as well.

**Data already sitting in a database does not automatically become trusted SQL.**

## 28. Never Accept Raw WHERE Clauses From Clients

An API accepting:

```json
{
  "where": "status = 'PAID' OR 1=1"
}
```

lets callers supply SQL syntax directly. Never try to sanitize a `where` string with regexes.

Instead, accept a typed structure:

```json
{
  "filters": [
    {"field": "status", "operator": "eq", "value": "PAID"},
    {"field": "created", "operator": "gte", "value": "2026-01-01"}
  ]
}
```

Processing: map `field` through an identifier allowlist; map `operator` through a syntax allowlist; bind `value` with its defined type; allow `AND`/`OR` only per published API grammar; cap filter count, nesting depth, and list sizes. Reject arbitrary functions, subqueries, or SQL fragments.

This is a constrained domain-specific query builder, not a general-purpose SQL executor.

## 29. Least Privilege and Role-Based Allowlists

A routine may execute under invoker rights or owner/definer rights depending on the DBMS. Distinguish login rights, active role, routine owner rights, schema/table/function privileges, and privileges via other roles or `PUBLIC`.

Example:

| Application role | Datasets | Sort keys |
| --- | --- | --- |
| `sales_reader` | `orders`, `customers` | `date`, `amount` |
| `inventory_reader` | `products`, `stock` | `sku`, `quantity` |
| `finance_reader` | `orders_finance` | `date`, `amount` |
| `support_reader` | `orders_support` | `date` |

A single shared allowlist might let a sales reader select finance datasets just because the service account can read them. Check the principal and use case before mapping tokens. Bind tenant to the authenticated identity, never a free-form JSON field.

Guidelines: grant access only to needed views/procedures; restrict DDL; never run routines as superuser; separate deploy roles from runtime; log tokens and request IDs without exposing sensitive data.

## 30. Resource Limits on Dynamic SQL

Allowlists do more than block injection; they also bound how much work callers can request.

Consider capping maximum `LIMIT`, filter count and nesting depth, `IN` item count, search-term length, returned column list, permitted datasets/metrics, timeouts and concurrency, and result/export sizes.

A syntactically safe query can still be prohibitively expensive. APIs must not let callers request full tables or sort by complex expressions without bounds.

## 31. Testing Allowlists and Dynamic SQL

Test both valid and rejected paths.

**Valid cases:** valid datasets return the right sources; `date`/`amount` sorts work; `asc`/`desc` directions map cleanly; values containing quotes remain data; `LIMIT` within bounds succeeds; filter arrays match expected types and counts.

**Invalid cases:** unknown dataset `payroll`; sort key `password_hash`; direction `DESC; DROP TABLE ...`; unknown operator; strings with quotes/comments/separators; dotted/quoted identifiers; NULL/empty/oversized/Unicode-lookalike inputs; unauthorized role for dataset; mismatched tenant ID; legacy config containing a revoked token.

PostgreSQL example:

```sql
-- Valid:
SELECT *
FROM app.search_orders('date', 'desc', 'PAID', 20);

-- Invalid: expected SQLSTATE 22023:
SELECT *
FROM app.search_orders('salary', 'desc', 'PAID', 20);

-- Invalid: direction outside allowlist:
SELECT *
FROM app.search_orders('date', 'desc; DROP TABLE app.orders', 'PAID', 20);

-- Invalid: limit too large:
SELECT *
FROM app.search_orders('amount', 'asc', 'PAID', 1000000);
```

Run each failing statement separately in a test database. Verify **no query executes when the allowlist rejects input**, not just that the statement produces no syntax error.

## 32. Observability and Auditing

Logs should answer who called the routine, which dataset/token was requested, whether the token was accepted or rejected, what the request/correlation ID was, which query shape ran, whether validation/permission errors occurred, and whether retries happened.

Avoid logging full rendered SQL or every bound value, which can contain emails, financial details, or secrets. Prefer logging template IDs, mapped tokens, SQLSTATEs, and request IDs with proper access controls and retention.

## 33. Managing Allowlist Changes

An allowlist is part of your product contract. When adding a sort token or dataset:

- Identify the mapped internal identifier.
- Check which roles are permitted.
- Check indexes and query cost.
- Update API docs and tests.
- Consider backward compatibility for older clients.
- Audit requests using the new token.

Never automatically expose every new column added to a table. If an allowlist is built dynamically from runtime metadata, a migration adding a sensitive column could inadvertently expose it to the API without review.

## 34. Pre-Production Checklist

1. Is dynamic SQL genuinely needed, or would static SQL/`IF`/a view be simpler?
2. Are all data values bound?
3. Are schemas, tables, columns, operators, directions, and SQL fragments allowlisted?
4. Are public tokens mapped to internal identifiers?
5. Are unknown tokens rejected by default?
6. Are identifiers quoted per dialect?
7. Is schema qualification explicit?
8. Is role/tenant authorization checked?
9. Do routines and service accounts follow least privilege?
10. Are `SECURITY DEFINER`/`EXECUTE AS` contexts configured safely?
11. Are `LIMIT`, filter count, and `IN` size bounded?
12. Are NULL, case, whitespace, and Unicode rules explicit?
13. Is stored configuration data re-validated at execution time?
14. Have adversarial inputs and low-privilege roles been tested?
15. Do logs provide diagnostic detail without leaking data?
16. Do allowlist changes go through migrations, versioning, and review?

## 35. Practice Exercises

Exercises build on `app.orders` and `app.search_orders`, unless noted otherwise. Intentionally failing statements should be run individually in a learning database.

### Exercise 1 — Classify Elements

Classify each element as a bindable value or structure requiring allowlisting/quoting:

a. `status = 'PAID'`

b. `FROM app.orders`

c. `ORDER BY total_amount DESC`

d. `LIMIT 20`

e. `total_amount >= 100`

f. `GROUP BY customer_id`

### Exercise 2 — Why Not Bind Identifiers?

Explain the result of:

```sql
SELECT $1 FROM app.orders;
```

If `$1` equals `'total_amount'`, does the query read the `total_amount` column?

### Exercise 3 — Sort Allowlist

Write a mapping for three tokens: `newest -> created_at DESC`, `oldest -> created_at ASC`, `largest -> total_amount DESC`. Reject all other tokens. Why not take direction directly from the request?

### Exercise 4 — PostgreSQL format

How do `%I`, `%L`, and `%s` differ? Which placeholder suits column names? What should be used for `status` values?

### Exercise 5 — Binding in Dynamic SQL

Write PL/pgSQL `EXECUTE` to select `order_id` from `app.orders` where `status = $1`, binding `p_status` via `USING`.

### Exercise 6 — Table Names by Token

An API allows `orders` and `customers`. Write a `CASE` mapping them to two fixed views in schema `reporting`. Why isn't checking table existence in `information_schema` enough?

### Exercise 7 — Operator Allowlist

Support `eq`, `gte`, and `lte` in an API. Map them to `=`, `>=`, `<=` and bind the value. Why not accept raw operators?

### Exercise 8 — IN Lists

A request sends 200 customer IDs. Show how PostgreSQL binds an array using `= ANY($1::BIGINT[])`. Why not concatenate IDs into `IN`?

### Exercise 9 — SQL Server

Explain the roles of `QUOTENAME` and `sp_executesql`. Why is an allowlist still needed before calling `QUOTENAME`?

### Exercise 10 — Oracle

Explain the roles of `DBMS_ASSERT` and bind variables. Why doesn't `SQL_OBJECT_NAME` decide which tables a caller may access?

### Exercise 11 — MySQL and SQLite

Why can't prepared statements bind column names? Show how to handle dynamic sorting safely.

### Exercise 12 — Regex and Denylists

A developer only permits identifiers matching letters/digits/underscores. Why is that insufficient? Name a syntactically valid column forbidden by policy.

### Exercise 13 — Second-Order Injection

A `sort_column` setting was stored in the database months ago. Why must a nightly job still enforce an allowlist at execution time?

### Exercise 14 — SECURITY DEFINER

A `SECURITY DEFINER` function can read `payroll`. Callers pass an arbitrary table name, and the function quotes it with `%I`. Why is this still dangerous? Name three risk mitigations.

### Exercise 15 — Tenant ID

An API binds `tenant_id` with `$1`, taking the value directly from client JSON. Why can the query leak another tenant's data despite having no SQL injection?

### Exercise 16 — ORDER BY and Pagination

Why should dynamic-sort queries add a unique tie-breaker like `order_id`? What happens when sorting solely on a non-unique timestamp?

### Exercise 17 — Negative Testing

List at least six inputs to test: unknown tokens, quotes, comments, separators, dotted identifiers, NULL, oversized strings, or Unicode lookalikes.

### Exercise 18 — Query Builder Design

An API receives `field`, `operator`, `value`, and `direction`. Describe how to validate/map/bind each field and enforce resource limits.

## 36. Sample Solutions

**Exercise 1.** a: `status` is a fixed identifier, `'PAID'` is a bound value. b: schema/table are identifiers. c: column is an identifier, `DESC` is syntax. d: `20` is a bindable value. e: column/operator are structure, `100` is a bound value. f: `GROUP BY` and `customer_id` are structure.

**Exercise 2.** `$1` is a value expression; the query returns the literal string `'total_amount'` for every row rather than turning it into a column name.

**Exercise 3.**

```sql
CASE p_sort
    WHEN 'newest' THEN
        v_column := 'created_at';
        v_direction := 'DESC';
    WHEN 'oldest' THEN
        v_column := 'created_at';
        v_direction := 'ASC';
    WHEN 'largest' THEN
        v_column := 'total_amount';
        v_direction := 'DESC';
    ELSE
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'Invalid sort option';
END CASE;
```

Direction is syntax; bind parameters cannot replace keywords. Mapping also enforces policy boundaries.

**Exercise 4.** `%I` quotes identifiers, `%L` quotes literals, `%s` inserts unquoted text. Use `%I` for allowlisted column names; use `USING` for `status`.

**Exercise 5.**

```sql
EXECUTE
    'SELECT order_id FROM app.orders WHERE status = $1'
USING p_status;
```

Inside an actual function, add `INTO` or `RETURN QUERY` depending on return shape.

**Exercise 6.** Use `CASE` to map `orders`/`customers` to fixed view names. Catalogs only confirm existence, not API contracts or authorized roles.

**Exercise 7.** Map `eq`/`gte`/`lte` to fixed operators, insert the internal fragment, and bind the value. Raw operators can embed extra SQL syntax.

**Exercise 8.**

```sql
SELECT order_id
FROM app.orders
WHERE customer_id = ANY($1::BIGINT[]);
```

Array binding keeps the list as a single typed parameter, avoiding escaping errors and concatenation injection.

**Exercise 9.** `QUOTENAME` quotes SQL Server identifiers; `sp_executesql` executes parameterized SQL. Allowlists determine which tables callers may pick; `QUOTENAME` handles only name syntax.

**Exercise 10.** `DBMS_ASSERT` validates/quotes certain Oracle name forms; bind variables isolate data from SQL. Existing objects can still fall outside an endpoint's policy.

**Exercise 11.** Placeholders are value expressions, not grammar identifiers. Map tokens to internal column names, quote per dialect, map direction to fixed `ASC`/`DESC`, and bind filter values.

**Exercise 12.** Regexes only check character format. `salary` matches alphanumeric/underscore rules, yet a reporting role must not view salaries; use an allowlist per use case and role.

**Exercise 13.** Stored configuration can be tampered with or saved under older validation rules. Re-validate at the point it turns into SQL structure.

**Exercise 14.** Callers can select `payroll` using the owner's privileges; `%I` only quotes the name. Mitigations: narrow dataset allowlist, minimal owner privileges, schema qualification/safe `search_path`, restricted `EXECUTE`, and low-privilege role testing.

**Exercise 15.** Binding protects syntax, not tenant authorization. Callers can submit another tenant ID if the service trusts client data; derive tenant from authenticated and authorized identity.

**Exercise 16.** Timestamps can collide, leaving relative order undefined and causing pagination duplicates or omissions. Add a unique tie-breaker like `order_id`.

**Exercise 17.** Examples: `payroll`, `' OR 1=1 --`, `DESC; DROP TABLE x`, `app.orders`, empty string, `NULL`, oversized string, Unicode lookalikes, whitespace, comment markers, control characters.

**Exercise 18.** Map `field` via an identifier allowlist; map `operator` to fixed syntax; bind `value` per column type; map `direction` to `ASC`/`DESC`; reject unknown tokens; cap filter count, depth, `IN` size, `LIMIT`, and timeout; verify role/tenant before execution.

## 37. Conclusion

An allowlist is the **policy boundary** whenever SQL structure varies by request. It defines which datasets, tables, columns, operators, and sort options a caller may select. Only after validating the choice should code apply DBMS-specific identifier quoting.

Data values must pass through **prepared statements/bind parameters**: `USING` in PostgreSQL, `sp_executesql` in SQL Server, bind variables in Oracle, and placeholders in MySQL/SQLite. Identifiers and syntax fragments cannot be bound as values; they must be **mapped from approved tokens**, then quoted per dialect. `%I`, `QUOTENAME()`, and `DBMS_ASSERT` protect how names are parsed, yet **never replace allowlists, authentication, authorization, or least privilege**.

Deny unpublished tokens by default, never accept raw `WHERE`/`ORDER BY` from clients, never trust configuration data merely because it was already stored, and test both valid and adversarial inputs. When routines run with elevated privileges—especially `SECURITY DEFINER`—keep allowlists narrow and govern them as part of your security API. **Safe dynamic SQL combines clear selection policies, value binding, proper identifier quoting, least privilege, and point-of-execution testing.**
