# Dynamic SQL in Routines and Execution Mechanics Across Dialects

**Dynamic SQL** is SQL constructed as a string at runtime and then parsed and executed by the database. Static SQL has a fixed structure written upfront; dynamic SQL allows part of the structure to vary based on metadata or valid business choices.

For example, a reporting routine needs to read one of several yearly history tables. The table name can vary across calls, while the customer ID and date range remain **data values**. A secure design keeps these two groups separate: identifiers are chosen from an allowlist and quoted per the DBMS; values are passed via bind parameters.

This lesson belongs to **Database SQL → Permissions and Secure SQL → Dynamic SQL in Routines and Execution Mechanics Across Dialects**. It covers PostgreSQL, SQL Server, MySQL, Oracle, and SQLite: execution syntax, binding, dynamic identifiers, routine privileges, transactions, plan caches, and SQL injection.

## 1. Static SQL vs. Dynamic SQL

Static SQL has a fixed structure:

```sql
SELECT order_id, placed_at, total_amount
FROM orders
WHERE customer_id = :customer_id
  AND status = :status
ORDER BY placed_at DESC;
```

If only `customer_id` or `status` changes, dynamic SQL is unnecessary. The driver or routine binds values into the already-structured statement.

Dynamic SQL is useful when **the structure genuinely changes**, for example:

- Picking one table from a set of yearly archive tables.
- Selecting a sort column from a permitted column set.
- Building a pivot column list that varies with data.
- Generating DDL from trusted metadata in an admin tool.
- Running a reporting query with configured expression sets.

| Requirement | Generally appropriate approach |
| --- | --- |
| Vary `customer_id`, `status`, dates | Static SQL + bind |
| Vary table/schema name | Dynamic SQL + allowlist + identifier quoting |
| Vary sort column name | Column allowlist + identifier quoting |
| Vary `ASC`/`DESC` | Choose between two fixed constants |
| Value list of variable length | Array/table-valued parameter/temp table or bind each item |
| Merely avoiding bind parameters | Never use dynamic SQL for this reason |

Dynamic SQL is not inherently dangerous. Risk arises when a program splices untrusted data into SQL structure or executes the statement with overly broad privileges.

## 2. Distinguishing Values From Identifiers

In the statement:

```sql
SELECT total_amount
FROM orders_2026
WHERE customer_id = 101
ORDER BY placed_at DESC;
```

- `orders_2026` is a table identifier.
- `total_amount`, `customer_id`, and `placed_at` are column identifiers.
- `101` is a value.
- `SELECT`, `WHERE`, `ORDER BY`, and `DESC` are SQL syntax.

**Bind parameters replace values, not identifiers.** A statement like `SELECT * FROM ? WHERE customer_id = ?` cannot use the first placeholder as a table name. The database treats a placeholder as a value, not a syntax fragment.

Correct workflow when a table name varies:

1. Receive a business selection, e.g., reporting year.
2. Map that choice to a table name from a server-side allowlist.
3. Quote the identifier per DBMS rules.
4. Construct the SQL template with the controlled table name.
5. Bind all values such as `customer_id`, `status`, and date range.
6. Execute with least privilege.

Identifier quoting does not replace an allowlist. A table name can be properly quoted yet still point to a sensitive table the caller is unauthorized to select.

## 3. SQL Injection and Bind Parameters

Dangerous string concatenation:

```text
sql = "SELECT * FROM users WHERE username = '" + input + "'";
```

If `input` contains quotes and SQL syntax, it can alter the statement structure. Consequences include authentication bypass, out-of-scope data reads, data modification/deletion, or unintended routine calls.

Use binding:

```sql
SELECT user_id, username
FROM users
WHERE username = ?;
```

The driver transmits `input` separately from SQL text. Quotes and keywords inside `input` stay data.

Guidelines:

- Bind every value instead of manually escaping strings.
- Never accept raw `WHERE`, `JOIN`, `ORDER BY` fragments, or SQL expressions from users.
- Never concatenate input into table or column names.
- Dynamic identifiers must come from a server-side allowlist.
- Log by fingerprint/correlation ID; never log secrets or unneeded PII.

## 4. Identifier Quoting and Allowlists

Each DBMS has different identifier-quoting rules:

| DBMS | Common mechanism |
| --- | --- |
| PostgreSQL | `format` with `%I` |
| SQL Server | `QUOTENAME` |
| MySQL | Backticks per MySQL identifier rules |
| Oracle | Quote identifiers per Oracle rules; `DBMS_ASSERT` aids checking/quoting |
| SQLite | Double quotes for identifiers |

When schema and table are separate, quote each part individually and join with a dot. Never quote `schema.table` as a single identifier.

Conceptual example:

```text
schema = allowlisted_schema
table  = allowlisted_table
sql = "SELECT ... FROM " + quote(schema) + "." + quote(table)
bind(customer_id)
```

The allowlist answers "which object may the caller select?" Identifier quoting answers "how do we place the chosen name into SQL so the parser interprets it accurately?" Both are required.

---

## 5. PostgreSQL: EXECUTE in PL/pgSQL

PL/pgSQL uses `EXECUTE` to run a command string:

```sql
EXECUTE command_string
[ INTO [STRICT] target ]
[ USING expression [, ...] ];
```

Inside the command string, bind placeholders are written `$1`, `$2`, ...; values pass via `USING`.

### 5.1. Binding Values

```sql
CREATE OR REPLACE FUNCTION lab_customer_total_382(
    p_customer_id INTEGER
)
RETURNS NUMERIC
LANGUAGE plpgsql
AS $$
DECLARE
    v_total NUMERIC;
BEGIN
    EXECUTE
        'SELECT COALESCE(SUM(total_amount), 0)
         FROM orders
         WHERE customer_id = $1'
    INTO v_total
    USING p_customer_id;

    RETURN v_total;
END;
$$;
```

This shows dynamic SQL with binding. If statement structure never changes, a static `SELECT` inside PL/pgSQL is shorter and easier to audit.

### 5.2. Dynamic Table Name, Values Still Bound

```sql
CREATE OR REPLACE FUNCTION lab_year_total_382(
    p_year INTEGER,
    p_customer_id INTEGER
)
RETURNS NUMERIC
LANGUAGE plpgsql
AS $$
DECLARE
    v_table_name TEXT;
    v_total NUMERIC;
BEGIN
    CASE p_year
        WHEN 2024 THEN v_table_name := 'orders_2024';
        WHEN 2025 THEN v_table_name := 'orders_2025';
        WHEN 2026 THEN v_table_name := 'orders_2026';
        ELSE
            RAISE EXCEPTION 'Unsupported year: %', p_year;
    END CASE;

    EXECUTE format(
        'SELECT COALESCE(SUM(total_amount), 0)
         FROM %I
         WHERE customer_id = $1',
        v_table_name
    )
    INTO v_total
    USING p_customer_id;

    RETURN v_total;
END;
$$;
```

`CASE` acts as the allowlist. `format('%I', ...)` quotes the identifier. Customer ID stays bound via `USING`.

If the table resides in schema `reporting`, quote both parts separately:

```sql
format('%I.%I', 'reporting', v_table_name)
```

Do not use `format('%I', 'reporting.orders_2026')`, which quotes the entire string as a single identifier.

### 5.3. format: %I, %L, and %s

| Placeholder | Meaning |
| --- | --- |
| `%I` | Quote identifier |
| `%L` | Quote SQL literal |
| `%s` | Insert raw string without escaping |

Prefer `USING` for values. `%L` is useful in contexts where binding is unavailable, yet you should not serialize all values into literals. Never pass user strings into `%s`.

### 5.4. INTO STRICT and RETURN QUERY EXECUTE

`INTO STRICT` requires `SELECT` to return exactly one row; 0 or more than one row raises an error:

```sql
EXECUTE
    'SELECT email FROM staff WHERE staff_id = $1'
INTO STRICT v_email
USING p_staff_id;
```

Set-returning functions can use:

```sql
RETURN QUERY EXECUTE
    'SELECT order_id, total_amount
     FROM orders
     WHERE customer_id = $1'
USING p_customer_id;
```

### 5.5. Execution Plans

Static SQL inside PL/pgSQL prepares and reuses plans per PL/pgSQL rules. `EXECUTE` with a command string parses and replans on every call. That helps when structure changes or parameter-specific plans are needed, yet incurs repeated parse/plan cost. Measure before choosing dynamic `EXECUTE` solely to alter planning behavior.

### 5.6. SECURITY DEFINER

Regular PostgreSQL functions default to invoker privileges. `SECURITY DEFINER` executes with the owner's privileges inside the routine scope:

```sql
CREATE OR REPLACE FUNCTION reporting.read_customer_total(
    p_customer_id INTEGER
)
RETURNS NUMERIC
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, reporting
AS $$
DECLARE
    v_total NUMERIC;
BEGIN
    SELECT COALESCE(SUM(total_amount), 0)
    INTO v_total
    FROM reporting.orders
    WHERE customer_id = p_customer_id;

    RETURN v_total;
END;
$$;
```

When using `SECURITY DEFINER`:

- Restrict `EXECUTE` and owner privileges.
- Schema-qualify important objects.
- Pin a safe `search_path`.
- Never accept raw SQL fragments or arbitrary object names.
- If dynamic identifiers exist, keep the allowlist server-side and enforced inside the routine.

A high-privilege routine can become a privilege-escalation bridge if callers control which table or SQL executes.

---

## 6. SQL Server: EXEC and sp_executesql

SQL Server supports `EXEC`/`EXECUTE` with strings and `sys.sp_executesql`. When passing parameters, `sp_executesql` is generally preferred because the batch declares parameter types and supports plan reuse.

### 6.1. String EXEC

```sql
DECLARE @sql NVARCHAR(MAX);

SET @sql = N'
    SELECT order_id, total_amount
    FROM dbo.Orders
    WHERE customer_id = 101;
';

EXEC(@sql);
```

This runs, yet literal `101` is spliced into SQL. Never use this pattern with user-supplied values.

### 6.2. sp_executesql With Parameters

```sql
DECLARE @sql NVARCHAR(MAX);

SET @sql = N'
    SELECT order_id, total_amount
    FROM dbo.Orders
    WHERE customer_id = @customer_id
      AND status = @status;
';

EXEC sys.sp_executesql
    @sql,
    N'@customer_id INT, @status NVARCHAR(20)',
    @customer_id = 101,
    @status = N'PAID';
```

Components:

1. `@sql` is the batch.
2. The second string declares parameter names and types.
3. Subsequent arguments pass values by name.

Values travel separately from the SQL text.

### 6.3. OUTPUT Parameters

```sql
DECLARE @sql NVARCHAR(MAX);
DECLARE @total DECIMAL(18, 2);

SET @sql = N'
    SELECT @result = COALESCE(SUM(total_amount), 0)
    FROM dbo.Orders
    WHERE customer_id = @customer_id;
';

EXEC sys.sp_executesql
    @sql,
    N'@customer_id INT, @result DECIMAL(18,2) OUTPUT',
    @customer_id = 101,
    @result = @total OUTPUT;

SELECT @total AS total_amount;
```

`OUTPUT` must be declared in the batch parameter definition and specified when binding the external variable.

### 6.4. QUOTENAME for Identifiers

Table names cannot be bound via value parameters. When picking a table from an allowlist:

```sql
DECLARE @table_name SYSNAME;
DECLARE @sql NVARCHAR(MAX);

SET @table_name =
    CASE @year
        WHEN 2024 THEN N'Orders_2024'
        WHEN 2025 THEN N'Orders_2025'
        WHEN 2026 THEN N'Orders_2026'
        ELSE NULL
    END;

IF @table_name IS NULL
    THROW 50001, 'Unsupported year', 1;

SET @sql =
    N'SELECT order_id, total_amount
      FROM dbo.' + QUOTENAME(@table_name) + N'
      WHERE customer_id = @customer_id;';

EXEC sys.sp_executesql
    @sql,
    N'@customer_id INT',
    @customer_id = 101;
```

If schema also varies, quote each part individually:

```sql
QUOTENAME(@schema_name) + N'.' + QUOTENAME(@table_name)
```

`QUOTENAME` enforces SQL Server identifier length limits (typically 128 characters max); overly long inputs return `NULL`. Check the result and still enforce an allowlist: proper quoting does not mean the caller may select that table.

### 6.5. Scope and Plan Cache

An `sp_executesql` batch has its own scope; outer variables are not automatically visible inside. Declare parameters and pass values explicitly.

When batch text and parameter definitions remain stable, SQL Server can reuse execution plans. However, parameter sniffing and data skew can make one plan unsuitable for all values. Inspect Query Store or actual plans before intervening.

### 6.6. Permissions

Dynamic SQL can change how ownership chaining applies compared to static SQL inside a module. A procedure able to execute static SQL does not automatically pass the same access to a dynamic batch. SQL Server offers `EXECUTE AS` and module/certificate signing for intentional elevation designs. Never use `sysadmin` to silence permission errors.

---

## 7. MySQL: PREPARE, EXECUTE, and DEALLOCATE PREPARE

MySQL uses SQL-level prepared statements:

```sql
PREPARE stmt_name FROM @sql_text;
EXECUTE stmt_name USING @param1, @param2;
DEALLOCATE PREPARE stmt_name;
```

Example:

```sql
SET @sql_text = '
    SELECT order_id, total_amount
    FROM orders
    WHERE customer_id = ?
      AND status = ?
';

SET @p_customer_id = 101;
SET @p_status = 'PAID';

PREPARE stmt_orders FROM @sql_text;
EXECUTE stmt_orders USING @p_customer_id, @p_status;
DEALLOCATE PREPARE stmt_orders;
```

`?` is a positional placeholder. `USING` passes the corresponding user variables.

### 7.1. Inside Stored Procedures

MySQL permits SQL prepared statements inside stored procedures, with key constraints:

- Prepared statements are session-scoped.
- The `PREPARE` string usually comes from a literal or user variable.
- Routine local variables/parameters cannot be referenced directly inside prepared SQL like in static SQL.
- Copy routine parameters to user variables before calling `EXECUTE`.
- `PREPARE` cannot be used inside stored functions or triggers per MySQL rules.

Example:

```sql
DELIMITER $$

CREATE PROCEDURE lab_find_orders_382(
    IN p_customer_id INT,
    IN p_status VARCHAR(20)
)
BEGIN
    SET @sql_text = '
        SELECT order_id, total_amount
        FROM orders
        WHERE customer_id = ?
          AND status = ?
    ';

    SET @p1 = p_customer_id;
    SET @p2 = p_status;

    PREPARE stmt_orders FROM @sql_text;
    EXECUTE stmt_orders USING @p1, @p2;
    DEALLOCATE PREPARE stmt_orders;
END$$

DELIMITER ;
```

The `orders` table must exist with matching columns. `DELIMITER` is a client command for entering multi-statement routine definitions, not a server SQL statement like `SELECT`.

### 7.2. Session Variables and Cleanup

User variables like `@p1` are session-scoped and persist after the procedure finishes. With connection pools, session state can be reused.

If `EXECUTE` fails before `DEALLOCATE`, the prepared statement can linger in the session. Production routines should use cleanup handlers once `PREPARE`d, reset user variables if needed, and `RESIGNAL` so callers see errors. Avoid statement name collisions within the same session.

### 7.3. Dynamic Identifiers

`?` does not replace table or column names. Pick identifiers from an allowlist and quote them using MySQL rules (backticks); never concatenate raw user-supplied names.

MySQL lacks `INSTEAD OF` triggers on views, and not every SQL statement is supported inside `PREPARE`. Check your version and supported statement list before deploying.

### 7.4. SQL SECURITY

MySQL stored routines support `SQL SECURITY DEFINER` or `INVOKER`. With `DEFINER`, audit the definer account, caller `EXECUTE` privileges, object privileges, and any dynamic identifiers. Never let callers choose schemas or tenants outside business scope.

---

## 8. Oracle: EXECUTE IMMEDIATE and Native Dynamic SQL

Oracle PL/SQL supports Native Dynamic SQL (NDS) via `EXECUTE IMMEDIATE`:

```sql
EXECUTE IMMEDIATE dynamic_string
    [INTO ...]
    [USING ...]
    [RETURNING INTO ...];
```

### 8.1. Single-Row SELECT

```sql
DECLARE
    v_total NUMBER;
    v_customer_id NUMBER := 101;
BEGIN
    EXECUTE IMMEDIATE
        'SELECT NVL(SUM(total_amount), 0)
         FROM orders
         WHERE customer_id = :1'
    INTO v_total
    USING v_customer_id;

    DBMS_OUTPUT.PUT_LINE(v_total);
END;
/
```

`INTO` receives the result; `USING` supplies binds. In ordinary dynamic SQL statements, bind placeholders match by position.

### 8.2. Dynamic DML

```sql
DECLARE
    v_customer_id NUMBER := 101;
    v_status VARCHAR2(20) := 'PAID';
BEGIN
    EXECUTE IMMEDIATE
        'UPDATE orders
         SET status = :1
         WHERE customer_id = :2'
    USING v_status, v_customer_id;
END;
/
```

`USING` order must match placeholder order per context. Dynamic PL/SQL blocks and `CALL` follow name-based binding rules in applicable cases; do not generalize SQL-statement rules to every dynamic statement type.

### 8.3. RETURNING INTO and DDL

Dynamic DML can use `RETURNING INTO` to retrieve generated or updated values per Oracle syntax. Dynamic DDL commonly uses `EXECUTE IMMEDIATE`:

```sql
BEGIN
    EXECUTE IMMEDIATE
        'CREATE TABLE lab_archive_382 (
            id NUMBER PRIMARY KEY,
            payload CLOB
        )';
END;
/
```

Many DDL statements in Oracle perform implicit commits before and after execution. Never assume `ROLLBACK` undoes DDL like an `UPDATE`.

### 8.4. Dynamic Identifiers and DBMS_ASSERT

Table names cannot be bound via `USING`. Oracle provides the `DBMS_ASSERT` package to validate/quote SQL names:

- `SIMPLE_SQL_NAME` validates simple SQL names.
- `QUALIFIED_SQL_NAME` validates qualified names per rules.
- `SQL_OBJECT_NAME` validates SQL object names.
- `ENQUOTE_NAME` and `ENQUOTE_LITERAL` quote identifiers/literals per context.

Example:

```sql
v_sql :=
    'SELECT COUNT(*) FROM ' ||
    DBMS_ASSERT.SQL_OBJECT_NAME(v_object_name) ||
    ' WHERE customer_id = :1';

EXECUTE IMMEDIATE v_sql
INTO v_count
USING p_customer_id;
```

`DBMS_ASSERT` does not replace business allowlists. A valid object name can still belong to an object the caller is unauthorized to select.

### 8.5. DBMS_SQL When the Result Set Is Unknown Upfront

`EXECUTE IMMEDIATE` works well when column counts and types are known ahead of time. When a reporting tool handles unknown column counts/types, `DBMS_SQL` provides a low-level API:

```text
OPEN_CURSOR
    ↓
PARSE
    ↓
BIND_VARIABLE
    ↓
DESCRIBE_COLUMNS
    ↓
DEFINE_COLUMN
    ↓
EXECUTE / FETCH_ROWS
    ↓
COLUMN_VALUE
    ↓
CLOSE_CURSOR
```

`DBMS_SQL` requires careful cursor, data-type, and exception cleanup management. Avoid it for simple `SELECT`s where NDS already suffices.

### 8.6. AUTHID DEFINER and CURRENT_USER

Oracle PL/SQL supports definer's rights and invoker's rights. `AUTHID CURRENT_USER` selects invoker privilege context within Oracle rules; definer's rights runs with the routine owner's privileges.

Dynamic SQL inside high-privilege routines requires allowlists, value binding, minimal rights, and thorough review. `AUTHID` changes which principal is checked for privileges; it does not prevent SQL injection on its own.

---

## 9. SQLite: Dynamic SQL in the Host Application

SQLite is an embedded database. SQLite core provides no native SQL stored procedures like PL/SQL, T-SQL, or MySQL stored procedures. Dynamic SQL is typically constructed in the host application using the prepared statement API.

Common C lifecycle:

```text
sqlite3_prepare_v2
        ↓
sqlite3_bind_*
        ↓
sqlite3_step
        ↓
read rows
        ↓
sqlite3_finalize
```

C example:

```c
sqlite3_stmt *stmt = NULL;

const char *sql =
    "SELECT order_id, total_amount "
    "FROM orders "
    "WHERE customer_id = ?1 "
    "AND status = ?2";

int rc = sqlite3_prepare_v2(
    db, sql, -1, &stmt, NULL
);

if (rc == SQLITE_OK) {
    sqlite3_bind_int(stmt, 1, 101);
    sqlite3_bind_text(
        stmt, 2, "PAID", -1, SQLITE_TRANSIENT
    );

    while ((rc = sqlite3_step(stmt)) == SQLITE_ROW) {
        /* Read columns from result row */
    }
}

sqlite3_finalize(stmt);
```

This is an illustrative skeleton; real applications must check errors at prepare, bind, and step, and finalize statements properly.

Python `sqlite3`:

```python
sql = """
SELECT order_id, total_amount
FROM orders
WHERE customer_id = ?
  AND status = ?
"""

rows = connection.execute(
    sql,
    (101, "PAID")
).fetchall()
```

Java JDBC:

```java
String sql = """
    SELECT order_id, total_amount
    FROM orders
    WHERE customer_id = ?
      AND status = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, 101);
    ps.setString(2, "PAID");

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong("order_id");
            BigDecimal total = rs.getBigDecimal("total_amount");
        }
    }
}
```

In SQLite, `?` binds values only, never table names. Dynamic identifiers must come from an application allowlist, be quoted per SQLite rules, and be spliced into the template. SQLite supports DML triggers, yet triggers are not stored procedures and provide no general `EXECUTE IMMEDIATE` to run arbitrary SQL strings inside triggers.

---

## 10. Dialect Execution Mechanics Comparison Table

| DBMS | Dynamic SQL execution | Value binding | Dynamic identifiers | Routine model |
| --- | --- | --- | --- | --- |
| PostgreSQL | PL/pgSQL `EXECUTE` | `USING` with `$1`, `$2` | `format('%I', ...)` + allowlist | Functions/procedures |
| SQL Server | `sp_executesql` or `EXEC(@sql)` | Parameters declared in `sp_executesql` | `QUOTENAME` + allowlist | T-SQL stored procedures/functions, per context limits |
| MySQL | `PREPARE`/`EXECUTE`/`DEALLOCATE` | `?` + user variables | Allowlist + quote identifier | Stored procedures; `PREPARE` disallowed in functions/triggers |
| Oracle | `EXECUTE IMMEDIATE`, `OPEN FOR`, `DBMS_SQL` | `USING` | Allowlist + `DBMS_ASSERT`/quote | PL/SQL procedures/functions/packages |
| SQLite | Prepare/bind/step API | `?`, `?NNN`, `:name` per API | Allowlist + quote identifier | No native SQL stored procedures |

Placeholders and lifecycles differ. Never port syntax from one DBMS to another merely by swapping placeholder characters.

---

## 11. Dynamic ORDER BY and IN Lists

### 11.1. Dynamic ORDER BY

You cannot bind column names or keywords:

```sql
ORDER BY ? ?
```

Instead, map choices to fixed constants:

```text
sort = "date"  → column = placed_at
sort = "total" → column = total_amount
direction = "asc"  → ASC
direction = "desc" → DESC
```

PostgreSQL example:

```sql
v_column := CASE p_sort
    WHEN 'date' THEN 'placed_at'
    WHEN 'total' THEN 'total_amount'
    ELSE NULL
END;

IF v_column IS NULL THEN
    RAISE EXCEPTION 'Invalid sort column';
END IF;

v_direction := CASE lower(p_direction)
    WHEN 'asc' THEN 'ASC'
    WHEN 'desc' THEN 'DESC'
    ELSE NULL
END;

IF v_direction IS NULL THEN
    RAISE EXCEPTION 'Invalid sort direction';
END IF;

v_sql := format(
    'SELECT order_id, placed_at, total_amount
     FROM orders
     WHERE customer_id = $1
     ORDER BY %I %s',
    v_column,
    v_direction
);

RETURN QUERY EXECUTE v_sql USING p_customer_id;
```

The column name comes from an allowlist and is quoted via `%I`. Direction accepts only the two constants `ASC`/`DESC` and can be inserted as a fixed fragment. Never pass raw input into `%s`.

### 11.2. Dynamic IN Lists

Never concatenate input values into `IN (1,2,3)`. You can:

- Use an array parameter if the DBMS/driver supports it.
- Use a table-valued parameter in SQL Server.
- Use a temporary or staging table.
- Pass a JSON parameter and expand it into rows.
- Generate `?` placeholders matching the list size and bind each element.

Java JDBC example:

```java
List<Integer> ids = List.of(101, 102, 103);

String placeholders = String.join(
    ",",
    Collections.nCopies(ids.size(), "?")
);

String sql = """
    SELECT order_id, customer_id
    FROM orders
    WHERE customer_id IN (%s)
    """.formatted(placeholders);

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (int i = 0; i < ids.size(); i++) {
        ps.setInt(i + 1, ids.get(i));
    }
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Process rows
        }
    }
}
```

Only the placeholder count comes from list size; values stay bound. Cap list size and handle empty lists separately.

---

## 12. Routine Privileges and the Principle of Least Privilege

A routine can be invoked by a user lacking direct table privileges while the routine executes with owner/definer privileges. This is useful, yet can become a **confused deputy** if a high-privilege routine lets callers control target objects.

Questions to answer:

- Who can `EXECUTE` the routine?
- Does the routine run under invoker or definer privileges?
- Which objects does the dynamic SQL access?
- Can identifiers be chosen by the caller?
- Can it reach another schema or tenant?
- Does it hold out-of-scope `UPDATE`/`DELETE`/`DDL` privileges?
- Can `search_path` or object resolution be manipulated?
- Can it call another higher-privilege routine?

| DBMS | Model/rules to check |
| --- | --- |
| PostgreSQL | `SECURITY INVOKER`/`DEFINER`; `search_path` and schema qualification |
| SQL Server | Ownership chaining, `EXECUTE AS`, module signing, dynamic batch permissions |
| MySQL | `SQL SECURITY DEFINER`/`INVOKER`; managing the `DEFINER` account |
| Oracle | `AUTHID DEFINER`/`CURRENT_USER`; object privileges and invoker context |
| SQLite | Controlled primarily by host application, file access, and authorizer API |

Least privilege means the routine receives only the permissions required for its job. Never use a cluster-wide admin account just to get a routine working.

---

## 13. Transactions and Dynamic DDL

Dynamic SQL remains governed by the transaction semantics of the executed statement. Constructing a statement as a string does not alter the DBMS's commit/rollback rules.

| DBMS | Notes |
| --- | --- |
| PostgreSQL | Dynamic DML obeys transactions; certain utility commands limit binding; `CREATE INDEX CONCURRENTLY` cannot run inside a transaction block |
| SQL Server | Dynamic batches run inside the active transaction context; DDL, locks, and transaction state still require handling |
| MySQL | Many DDL statements cause an implicit commit; prepared statements have session lifecycles |
| Oracle | Many DDL statements perform implicit commits before/after; never assume DDL rolls back like DML |
| SQLite | Prepared DML participates in the connection's transaction; app manages statements and transactions |

Oracle example:

```sql
EXECUTE IMMEDIATE
    'CREATE TABLE archive_2026 (id NUMBER)';
```

Never assume a subsequent `ROLLBACK` will drop that table like undoing an `UPDATE`. Dynamic DDL requires a dedicated deployment plan, appropriate privileges, and transactional-behavior testing.

---

## 14. Plan Cache and Performance

If every call builds different SQL text by concatenating literals:

```sql
SELECT * FROM orders WHERE customer_id = 101;
SELECT * FROM orders WHERE customer_id = 102;
SELECT * FROM orders WHERE customer_id = 103;
```

the DBMS may treat each as a distinct statement, reducing plan reuse or bloating plan caches.

Parameterized SQL keeps the template stable:

```sql
SELECT * FROM orders WHERE customer_id = @customer_id;
```

and passes values separately.

Still, plan reuse is not always optimal. SQL Server has parameter sniffing; PostgreSQL has generic/custom plans; other DBMSs have their own cursor-sharing rules. Data skew can cause a plan good for one value to perform poorly for another.

When profiling dynamic SQL, observe:

- Parse/compile time.
- Execution time and call counts.
- Plan shape.
- Estimated vs. actual rows.
- Data skew across parameter values.
- Lock waits, I/O, and resource usage.
- Number of distinct statement texts generated.

Never use dynamic SQL blindly just to bypass plan caches.

---

## 15. Error Handling and Cleanup

Dynamic SQL can fail due to:

- Invalid SQL syntax.
- Nonexistent table or column names.
- Wrong bind types or parameter order.
- Insufficient caller privileges.
- Unclosed prepared statements or cursors.
- DDL having unexpected transaction side effects.
- Returned rows or types not matching expectations.

PostgreSQL:

```sql
BEGIN
    EXECUTE v_sql USING p_customer_id;
EXCEPTION
    WHEN undefined_table THEN
        RAISE NOTICE 'Reporting table does not exist';
        RAISE;
    WHEN OTHERS THEN
        RAISE;
END;
```

SQL Server:

```sql
BEGIN TRY
    EXEC sys.sp_executesql
        @sql,
        N'@customer_id INT',
        @customer_id = 101;
END TRY
BEGIN CATCH
    THROW;
END CATCH;
```

MySQL requires handlers to clean up prepared statements once `PREPARE`d, then `RESIGNAL` if callers must see the error. Oracle must close `DBMS_SQL` cursors on both normal and exception paths. SQLite/JDBC must finalize/close statements and result sets.

Never swallow exceptions by ignoring errors. Callers must know whether the statement failed. Logs should provide diagnostic info without exposing SQL secrets or sensitive values.

---

## 16. When Should You Avoid Dynamic SQL?

If statement structure does not change, static SQL is usually better:

```sql
SELECT order_id, total_amount
FROM orders
WHERE customer_id = p_customer_id;
```

Never build a dynamic string just to substitute a bindable value.

Unnecessary dynamic SQL increases:

- Code branches and parse errors.
- Difficulty auditing permissions and object dependencies.
- SQL injection exposure as features evolve.
- Parse/plan overhead when text varies.
- Logging, tracing, and debugging complexity.
- Schema-drift risks when table/column names are assembled from strings.

Use dynamic SQL only when structure truly varies: controlled table selection, dynamic pivots, administrative DDL, or reporting tools driven by trusted metadata.

---

## 17. Practice Exercises

### Exercise 1. Identifiers and Values

In `SELECT total_amount FROM orders_2026 WHERE customer_id = 101 ORDER BY placed_at DESC`, classify the table name, column names, literal `101`, and keyword `DESC`. Which parts are bindable?

### Exercise 2. SQL Injection

An application concatenates input into a `username` condition. Describe how to fix it with a prepared statement and explain why binding stops input from altering SQL structure.

### Exercise 3. PostgreSQL USING

Write a PL/pgSQL dynamic `SELECT` computing `SUM(total_amount)` by `customer_id`, capturing the result with `INTO` and binding the parameter via `USING`.

### Exercise 4. PostgreSQL Identifiers

A routine takes a year. Allow only `2024`, `2025`, `2026`; map to table names with `CASE`, quote via `format('%I', ...)`, and bind `customer_id` with `$1`.

### Exercise 5. PostgreSQL format

Explain the difference between `%I`, `%L`, and `%s`. Why must raw input never enter `%s`? When should `USING` be preferred over `%L`?

### Exercise 6. SECURITY DEFINER

A high-privilege function accepts a table name from the caller and splices it into `EXECUTE`. State three risks and mitigations.

### Exercise 7. SQL Server sp_executesql

Write a dynamic `SELECT` filtering by `customer_id` and `status`, declaring parameter types and passing values by name.

### Exercise 8. QUOTENAME

Why is `QUOTENAME('dbo.Orders')` not equivalent to `QUOTENAME('dbo') + '.' + QUOTENAME('Orders')`? Why is an allowlist still required?

### Exercise 9. OUTPUT

Use `sp_executesql` to return total revenue into an outer variable via an `OUTPUT` parameter.

### Exercise 10. MySQL Lifecycle

Write the `PREPARE`, `EXECUTE USING`, and `DEALLOCATE` sequence for a `SELECT` with two placeholders.

### Exercise 11. MySQL Local Variables

Why can't a prepared statement inside a MySQL stored procedure reference routine local parameters directly like static SQL? What must you do instead?

### Exercise 12. MySQL Cleanup

If `EXECUTE` fails before `DEALLOCATE`, what can remain in the session? Propose how to handle it.

### Exercise 13. Oracle NDS

Write an anonymous PL/SQL block using `EXECUTE IMMEDIATE SELECT` by `customer_id`, with `INTO` for the sum and `USING` for the parameter.

### Exercise 14. DBMS_ASSERT

State the purpose of `SIMPLE_SQL_NAME` and `SQL_OBJECT_NAME`. Why do they not replace a business allowlist?

### Exercise 15. DBMS_SQL

When should `DBMS_SQL` be used instead of `EXECUTE IMMEDIATE`? List three steps in its lifecycle.

### Exercise 16. Oracle AUTHID

Distinguish `AUTHID DEFINER` and `CURRENT_USER`. Why does dynamic SQL inside high-privilege routines require review?

### Exercise 17. SQLite

Does SQLite support native SQL stored procedures and `EXECUTE IMMEDIATE`? Outline the prepare/bind/step/finalize API.

### Exercise 18. JDBC

Write a `PreparedStatement` filtering by `customer_id` and `status`. Why can't `?` bind a table name?

### Exercise 19. ORDER BY

An application receives sort keys `date`/`total` and directions `asc`/`desc`. Describe how to allowlist both column and direction.

### Exercise 20. IN Lists

An application receives three customer IDs. Why shouldn't values be concatenated into `IN (...)`? Give two safe binding approaches.

### Exercise 21. Plan Cache

Compare concatenating different literals each time versus one bound template. What are the benefits and limits of plan reuse?

### Exercise 22. Oracle DDL

A procedure creates a table via `EXECUTE IMMEDIATE`, and then the caller issues `ROLLBACK`. Why isn't DDL rolled back like DML by default?

### Exercise 23. MySQL SQL SECURITY

A `SQL SECURITY DEFINER` procedure is granted to reporting users. List the privileges and risks to audit when the routine constructs dynamic SQL.

### Exercise 24. SQLite Identifiers

A SQLite app picks one of three yearly archive tables and filters by `customer_id`. Describe identifier allowlisting and value binding.

### Exercise 25. Complete Design

Design a reporting routine whose table varies by year, filtering by `customer_id`, sorting by one of two columns. Describe allowlist, quoting, binding, privileges, error handling, and testing.

---

## 18. Sample Solutions

### Exercise 1

`orders_2026` is a table identifier; `customer_id` and `placed_at` are column identifiers; `101` is a value; `DESC` is a keyword. Only the value binds directly. Identifiers and keywords must be chosen and assembled safely.

### Exercise 2

Use `PreparedStatement` with `WHERE username = ?`, then `setString(1, input)`. The driver sends the value separately from SQL text so quotes and syntax inside `input` are never parsed as SQL.

### Exercise 3

```sql
EXECUTE
    'SELECT COALESCE(SUM(total_amount), 0)
     FROM orders
     WHERE customer_id = $1'
INTO v_total
USING p_customer_id;
```

### Exercise 4

```sql
v_table := CASE p_year
    WHEN 2024 THEN 'orders_2024'
    WHEN 2025 THEN 'orders_2025'
    WHEN 2026 THEN 'orders_2026'
    ELSE NULL
END;

IF v_table IS NULL THEN
    RAISE EXCEPTION 'Invalid year';
END IF;

EXECUTE format(
    'SELECT COALESCE(SUM(total_amount),0)
     FROM %I WHERE customer_id=$1',
    v_table
)
INTO v_total
USING p_customer_id;
```

### Exercise 5

`%I` quotes identifiers; `%L` quotes literals; `%s` inserts strings verbatim. Raw input in `%s` can inject SQL syntax. `USING` keeps values separate from SQL text, preserves types, and avoids manual quoting.

### Exercise 6

Callers can pick out-of-scope objects; raw name concatenation causes injection; a high-privilege routine becomes an escalation bridge. Use server-side allowlists, `%I`, schema qualification, a safe `search_path`, bound values, and least privilege.

### Exercise 7

```sql
DECLARE @sql NVARCHAR(MAX) = N'
    SELECT order_id, total_amount
    FROM dbo.Orders
    WHERE customer_id = @customer_id
      AND status = @status;';

EXEC sys.sp_executesql
    @sql,
    N'@customer_id INT, @status NVARCHAR(20)',
    @customer_id = 101,
    @status = N'PAID';
```

### Exercise 8

`QUOTENAME('dbo.Orders')` quotes the entire string as one identifier. Quoting `dbo` and `Orders` separately and joining with a dot produces `schema.table`. An allowlist is still needed because a syntactically valid identifier may still be unauthorized.

### Exercise 9

```sql
DECLARE @sql NVARCHAR(MAX) = N'
    SELECT @result = COALESCE(SUM(total_amount), 0)
    FROM dbo.Orders
    WHERE customer_id = @customer_id;';

DECLARE @total DECIMAL(18,2);

EXEC sys.sp_executesql
    @sql,
    N'@customer_id INT, @result DECIMAL(18,2) OUTPUT',
    @customer_id = 101,
    @result = @total OUTPUT;

SELECT @total;
```

### Exercise 10

```sql
SET @sql_text =
    'SELECT order_id FROM orders WHERE customer_id = ? AND status = ?';

PREPARE stmt FROM @sql_text;
EXECUTE stmt USING @p_customer_id, @p_status;
DEALLOCATE PREPARE stmt;
```

### Exercise 11

MySQL prepared statements are session-scoped and cannot reference routine local variables/parameters directly like static SQL. Copy parameters to user variables and use `EXECUTE ... USING`.

### Exercise 12

The prepared statement can linger in the session if an error occurs before `DEALLOCATE`. Use a handler tracking whether `PREPARE` succeeded, clean up as needed, reset user variables, and `RESIGNAL`.

### Exercise 13

```sql
DECLARE
    v_total NUMBER;
    v_customer_id NUMBER := 101;
BEGIN
    EXECUTE IMMEDIATE
        'SELECT NVL(SUM(total_amount), 0)
         FROM orders WHERE customer_id = :1'
    INTO v_total
    USING v_customer_id;
END;
/
```

### Exercise 14

`SIMPLE_SQL_NAME` checks simple SQL names; `SQL_OBJECT_NAME` checks SQL object names. They do not determine which objects are allowed by business policy, so allowlists and permissions are still required.

### Exercise 15

Use `DBMS_SQL` when result-set column counts/types are unknown upfront or low-level parse/describe/fetch APIs are needed. Steps include `OPEN_CURSOR`, `PARSE`, `BIND_VARIABLE`, `DESCRIBE_COLUMNS`, `DEFINE_COLUMN`, `EXECUTE`/`FETCH`, `COLUMN_VALUE`, and `CLOSE_CURSOR`.

### Exercise 16

`DEFINER` runs with owner privileges; `CURRENT_USER` uses invoker context per Oracle rules. High-privilege routines can access objects the caller cannot if input is unchecked. Require allowlists, binding, and least privilege.

### Exercise 17

SQLite core lacks native SQL stored procedures or general `EXECUTE IMMEDIATE`. Use `sqlite3_prepare_v2`, `sqlite3_bind_*`, `sqlite3_step`, and `sqlite3_finalize` in the host application.

### Exercise 18

```java
String sql = """
    SELECT order_id, total_amount
    FROM orders
    WHERE customer_id = ?
      AND status = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, customerId);
    ps.setString(2, status);
}
```

`?` is a value placeholder, not identifier syntax. Table names must come from an allowlist and be assembled safely.

### Exercise 19

Map `date` → `placed_at`, `total` → `total_amount`; map `asc` → `ASC`, `desc` → `DESC`. Reject values outside the lists. Quote identifiers per DBMS if names are not trusted constants.

### Exercise 20

Concatenating values causes injection and quoting/type errors. Generate placeholders matching list length and bind each ID, or use arrays, table-valued parameters, temp tables, or JSON depending on the DBMS. Handle empty lists separately.

### Exercise 21

Concatenating literals creates distinct SQL texts, preventing reuse. Binding keeps the template stable. Still, plan reuse can suffer under data skew or parameter sniffing; measure representative parameters before intervening.

### Exercise 22

Many Oracle DDL statements trigger implicit commits. `ROLLBACK` after DDL will not erase the newly created object like an uncommitted `UPDATE`. Understand DDL transactional behavior.

### Exercise 23

Review the `DEFINER` account, `EXECUTE` grants, object privileges, identifier allowlists, bound values, accessible schemas/tenants, and unintended DDL/`UPDATE`/`DELETE` capabilities. Apply least privilege.

### Exercise 24

Map the year via switch/allowlist to three fixed table names; quote identifiers per SQLite if needed; splice the controlled table name; bind `customer_id` via placeholder. Never concatenate raw input into SQL.

### Exercise 25

A complete design:

1. Map year to an allowlisted table.
2. Map sort key to a fixed column and direction to `ASC`/`DESC`.
3. Quote schema/table/column per DBMS.
4. Bind `customer_id`, status, date range, and paging values.
5. Run the routine with least privilege and a reviewed definer/invoker model.
6. Validate parameters, cap page sizes, and reject unsupported values.
7. Catch and classify errors, rethrow properly, and never leak SQL or secrets.
8. Measure plans/caches on both common and skewed parameters.
9. Test injection, invalid table names, missing permissions, missing tables, and empty datasets.

---

## 19. Decision Workflow Before Implementation

Before writing dynamic SQL, answer:

1. Does statement structure genuinely change?
2. Which parts are values, and which are identifiers or keywords?
3. Can static SQL, array/table parameters, or temp tables solve it instead?
4. Are identifiers allowlisted server-side?
5. Are identifiers quoted per the target DBMS?
6. Are all values bound?
7. Under whose privileges does the routine run? Are definer rights truly needed?
8. Are schema/tenant boundaries and object privileges enforced?
9. Are prepared statements/cursors cleaned up on both normal and error paths?
10. Does DDL trigger implicit commits or transaction restrictions?
11. Have plan caches, parse costs, and data skew been measured?
12. Do logs give enough diagnostics without leaking sensitive data?
13. Has it been tested on the exact DBMS and version?

## 20. Summary

Dynamic SQL is valuable when **statement structure genuinely changes**, such as variable table names, dynamic pivot columns, or DDL. It is never a reason to splice data values into strings.

Principles to uphold:

1. Prefer static SQL when structure does not change.
2. Bind values via DBMS/driver mechanisms: PostgreSQL `USING`, SQL Server `sp_executesql`, MySQL `EXECUTE ... USING`, Oracle `EXECUTE IMMEDIATE ... USING`, SQLite prepared APIs.
3. Identifiers cannot be bound as values: pick from an allowlist and quote per dialect.
4. Never accept raw SQL fragments from users; control sort keys, directions, tables, and columns separately.
5. Understand lifecycles: MySQL requires `DEALLOCATE` and session-variable cleanup; Oracle has NDS/`DBMS_SQL`; SQLite manages statements in host APIs.
6. Audit routine privileges: `SECURITY DEFINER`/`INVOKER`, ownership chaining, `SQL SECURITY`, and `AUTHID` vary across engines.
7. Handle transactions and DDL per DBMS; never assume all DDL rolls back like DML.
8. Measure actual plans and errors; dynamic SQL can increase parse/plan costs or hit data skew even with binding.
9. Log safely: store fingerprints/correlation IDs/error codes and mask sensitive data.
10. Test against the exact target dialect and version before deploying.

The safest mindset: **SQL templates contain only controlled structure; all data values pass through bindings; all dynamic identifiers are allowlisted and quoted; and routine privileges stay strictly scoped to the business task.**
