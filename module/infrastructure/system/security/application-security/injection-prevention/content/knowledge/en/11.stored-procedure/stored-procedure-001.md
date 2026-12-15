# Procedure parameter binding: Passing parameters safely to stored procedures

## 1. Stored procedures do not automatically eliminate SQL injection

A **stored procedure** is a routine defined and executed within a database management system (DBMS). An application invokes the procedure by name and arguments; inside the procedure, it can execute one or more SQL statements, check business conditions, manage errors, or perform write operations. **Procedure parameter binding** is the practice of supplying argument values through a parameterized API rather than concatenating them into a SQL command string.

A common misconception is: **"Once a stored procedure is called, SQL injection is no longer possible."** In reality, a procedure can be placed on an injection path in **two places**:

1. **On the application side calling the procedure:** the client constructs an `EXEC`, `CALL`, or PL/SQL block statement by concatenating untrusted values into the SQL text.
2. **Inside the procedure:** the procedure receives values properly through parameters, but then concatenates those parameters into **dynamic SQL** and executes the resulting string.

The necessary defense is **binding at both boundaries whenever dynamic SQL is present**: the application passes arguments through the driver API; the procedure uses parameter variables in **static SQL**, or uses the DBMS's own parameter binding mechanism when executing dynamic SQL.

This lesson belongs to the **Stored procedure** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies forms of injection where untrusted data is interpreted as commands, queries, or executable syntax — SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection — with a focus on parameterization, output encoding, testing, and context-specific defense. This lesson focuses on **stored procedures and SQL injection**, while placing the solution within a defense-in-depth strategy.

### Learning objectives

After this lesson, you can:

- Identify injection at the **call site**, in the **procedure body**, and in data reuse flows.
- Distinguish **static SQL**, **dynamic SQL**, **value parameters**, and **SQL identifiers**.
- Write proper binding examples for SQL Server, PostgreSQL, MySQL, and Java/JDBC applications.
- Use `sp_executesql` or `EXECUTE ... USING` in the right place and understand DBMS-specific limitations.
- Apply allowlists for table/column names or dynamic sort directions, instead of attempting to bind them as values.
- Verify `EXECUTE` privileges, definer/invoker context, tenant authorization, and business invariants.
- Design tests that prove **input values do not alter the SQL structure or operation scope**.

## 2. Distinguishing call binding from binding inside the procedure

Consider a request flow that looks up a customer by email:

~~~mermaid
flowchart TD
    A["HTTP request: email"] --> B["Application: schema / authorization"]
    B --> C["Driver: call procedure + bind arguments"]
    C --> D["Stored procedure receives p_email"]
    D --> E{"How does the procedure build SQL?"}
    E -->|"Static SQL using variables"| F["SQL engine treats variables as values"]
    E -->|"Dynamic SQL with bind"| G["Dynamic statement + parameter values"]
    E -->|"Concatenate p_email into SQL text"| H["Data can become SQL syntax"]
    F --> I["Query shape is not controlled by email"]
    G --> I
    H --> J["SQL injection risk"]
~~~

| Boundary | Do it right | Do it wrong |
| --- | --- | --- |
| **HTTP → application** | Parse type/length, determine actor and tenant from trusted context. | Trust request-supplied `tenantId` or role as proof of authorization. |
| **Application → procedure** | Call the procedure via the driver's parameter API. | Concatenate email into an `EXEC ... 'email'` string and send it. |
| **Procedure → static SQL** | Use parameter variables directly in `WHERE` or `VALUES`. | Unnecessarily convert static SQL into a dynamic string. |
| **Procedure → dynamic SQL** | Re-bind values using the DBMS's dynamic statement parameter mechanism. | Concatenate parameters into `EXEC(...)`/`EXECUTE`. |
| **Dynamic identifier** | Select table/column names from an allowlist and quote identifiers per dialect. | Insert raw table/column names chosen by the client. |
| **SQL engine → data** | Read/write only according to permitted privileges, tenant, and state. | Assume parameterization automatically enforces authorization. |

A value properly passed as an input parameter of a stored procedure is **not permanently protected**: if it is concatenated into a new SQL statement, the data–syntax boundary is broken again.

## 3. Foundational example with SQL Server: static SQL

Suppose the application uses the `dbo.Customers` table with columns `CustomerId`, `TenantId`, and `Email`. The stored procedure looks up only a customer belonging to the current tenant by email.

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindCustomerByEmail
    @TenantId BIGINT,
    @Email NVARCHAR(320)
AS
BEGIN
    SET NOCOUNT ON;

    SELECT CustomerId, Email
    FROM dbo.Customers
    WHERE TenantId = @TenantId
      AND Email = @Email;
END;
GO
~~~

This is **static SQL**: SQL Server knows the query structure and uses `@TenantId` and `@Email` as value variables in the condition. An email address containing a single quote remains data and does not become a SQL operator.

### 3.1. Calling with parameters from the application

Python example with the `pyodbc` driver:

~~~python
def find_customer(cursor, tenant_id: int, email: str):
    if type(tenant_id) is not int or tenant_id <= 0:
        raise ValueError("Invalid tenant")
    if type(email) is not str or len(email) > 320:
        raise ValueError("Invalid email value")

    # ? is the placeholder for pyodbc.
    cursor.execute(
        "EXEC dbo.FindCustomerByEmail @TenantId=?, @Email=?",
        (tenant_id, email),
    )
    return cursor.fetchall()
~~~

The values are supplied **separately** to the driver; do not insert quotes and do not use Python string formatting to replace `?`. Call syntax and placeholders may differ with other drivers; always use the API actually supported by the driver.

**Unsafe example at the call site:**

~~~python
# UNSAFE: email becomes part of the SQL text.
command = (
    "EXEC dbo.FindCustomerByEmail "
    f"@TenantId={tenant_id}, @Email='{email}'"
)
cursor.execute(command)
~~~

Even when the procedure body uses safe static SQL, calling the procedure via string concatenation **still creates risk** before the parameter ever reaches the procedure.

### 3.2. In Java/JDBC: CallableStatement

~~~java
String call = "{call dbo.FindCustomerByEmail(?, ?)}";

try (CallableStatement statement =
         connection.prepareCall(call)) {

    statement.setLong(1, authenticatedTenantId);
    statement.setString(2, requestedEmail);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            long customerId = rs.getLong("CustomerId");
            String email = rs.getString("Email");
            // Only use records within the authorized scope.
        }
    }
}
~~~

`prepareCall` and methods such as `setLong` and `setString` separate the procedure call from its parameters. Call escape syntax, how result sets/OUT parameters are retrieved, and the number of result sets depend on the driver/database; the example illustrates a procedure returning a single result set.

**Distinction:** The `CallableStatement` API is an application-side binding mechanism; **it does not verify dynamic SQL inside the procedure**.

## 4. Counterexample: a procedure receives parameters yet remains vulnerable to injection

A procedure can accept `@Email` properly and then construct dynamic SQL incorrectly:

~~~sql
-- UNSAFE: anti-pattern illustration.
CREATE OR ALTER PROCEDURE dbo.FindCustomerUnsafe
    @Email NVARCHAR(320)
AS
BEGIN
    DECLARE @sql NVARCHAR(MAX);

    SET @sql =
        N'SELECT CustomerId FROM dbo.Customers WHERE Email = N'''
        + @Email + N'''';

    EXEC (@sql);
END;
GO
~~~

What happens?

1. The application may use `CallableStatement` to pass `@Email` to the procedure; this initial step uses binding.
2. The procedure wraps `@Email` in quotes itself and builds a **complete SQL string**.
3. SQL Server interprets `@sql` as a new statement. Characters in the email can affect the query structure.
4. Binding at the application side is **not inherited** by the newly constructed dynamic statement.

The weakness does not lie in how many parameters the procedure has or what privilege the stored procedure was created with. It lies in **concatenating data into SQL syntax at the second interpretation step**.

Do not fix this simply by replacing single quotes with two single quotes in the string. Manual escaping can be complex across types, contexts, dialects, collations, and program changes. **Prefer binding over manual concatenation.**

## 5. SQL Server: using sp_executesql to bind dynamic SQL

If business logic genuinely requires dynamic SQL, SQL Server provides `sys.sp_executesql` with a separate parameter list.

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindCustomerSafeDynamic
    @TenantId BIGINT,
    @Email NVARCHAR(320)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @sql NVARCHAR(MAX) =
        N'SELECT CustomerId, Email FROM dbo.Customers
          WHERE TenantId = @tenant AND Email = @email';

    EXEC sys.sp_executesql
        @stmt = @sql,
        @params = N'@tenant BIGINT, @email NVARCHAR(320)',
        @tenant = @TenantId,
        @email = @Email;
END;
GO
~~~

Explanation:

- `@stmt` is the dynamic SQL statement **with parameter placeholders**, rather than containing interpolated email values.
- `@params` declares the names and types of the parameters used **inside the dynamic SQL statement**.
- `@tenant = @TenantId` and `@email = @Email` pass the existing values into the dynamic SQL statement.
- Even if `@Email` contains special characters, it is still processed in a **data position**.

Here there are **two levels** of parameters:

| Level | Parameters | Role |
| --- | --- | --- |
| Procedure interface | `@TenantId`, `@Email` | Receive values from the application when calling the procedure. |
| Dynamic statement | `@tenant`, `@email` | Bind values into the SQL statement built by the procedure. |

In this example, dynamic SQL is unnecessary because a static query already satisfies the requirement; the goal is to distinguish the **internal binding mechanism**.

### 5.1. sp_executesql does not make concatenated SQL text safe

Counterexample:

~~~sql
-- UNSAFE: SQL text was already concatenated before calling sp_executesql.
SET @sql = N'SELECT CustomerId FROM dbo.Customers WHERE Email = N'''
         + @Email + N'''';

EXEC sys.sp_executesql @stmt = @sql;
~~~

Calling `sp_executesql` here **cannot undo the fact that data has become syntax** inside `@sql`. Values must stay outside the statement text and parameters must be declared in `@params`.

### 5.2. Table names or column names cannot be bound as values

SQL parameter binding does not mean `@table` can automatically substitute for a table name in `FROM`. Items such as table/column names, `ASC`/`DESC` directions, and operators form **SQL structure**, not ordinary values.

To let the client choose a sort column, map the selection to a server-defined set of names:

~~~sql
CREATE OR ALTER PROCEDURE dbo.ListCustomers
    @TenantId BIGINT,
    @SortKey NVARCHAR(20),
    @Direction NVARCHAR(4)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @SortColumn SYSNAME =
        CASE @SortKey
            WHEN N'name' THEN N'DisplayName'
            WHEN N'created' THEN N'CreatedAt'
            WHEN N'id' THEN N'CustomerId'
            ELSE NULL
        END;

    DECLARE @SortDirection NVARCHAR(4) =
        CASE LOWER(@Direction)
            WHEN N'asc' THEN N'ASC'
            WHEN N'desc' THEN N'DESC'
            ELSE NULL
        END;

    IF @SortColumn IS NULL OR @SortDirection IS NULL
        THROW 50001, 'Invalid sort selection', 1;

    DECLARE @sql NVARCHAR(MAX) =
        N'SELECT CustomerId, DisplayName, CreatedAt
            FROM dbo.Customers
           WHERE TenantId = @tenant
           ORDER BY ' + QUOTENAME(@SortColumn) + N' ' + @SortDirection;

    EXEC sys.sp_executesql
        @stmt = @sql,
        @params = N'@tenant BIGINT',
        @tenant = @TenantId;
END;
GO
~~~

In this example:

- `CASE` maps choices to **server-controlled column/direction names**.
- `QUOTENAME` produces properly delimited SQL identifier syntax for SQL Server; **QUOTENAME is not an authorization mechanism**. Allowlists are still required to restrict permitted selections.
- `@TenantId` is still bound as a **value** in `WHERE`.
- The names/keywords interpolated into `@sql` all come from a declared constant set, not raw user input.

In practice, it can be even simpler: many cases only need one of a few static SQL queries, or a `CASE` expression inside `ORDER BY` when appropriate. **Less dynamic SQL usually means fewer places that require risk review.**

## 6. PostgreSQL: function parameters and EXECUTE ... USING

In PostgreSQL, most stored-procedure-like logic can be written as a **function** in PL/pgSQL; `CREATE PROCEDURE` and `CALL` are also available for stored procedures. The examples below use functions to illustrate **static SQL and dynamic SQL binding** in PL/pgSQL. That does not mean the two concepts of function and procedure are completely identical in transaction semantics or invocation.

### 6.1. Static SQL using function variables

~~~sql
CREATE OR REPLACE FUNCTION app.find_customers(
    p_tenant_id BIGINT,
    p_email TEXT
)
RETURNS TABLE(customer_id BIGINT, email TEXT)
LANGUAGE plpgsql
SECURITY INVOKER
AS $function$
BEGIN
    RETURN QUERY
    SELECT c.customer_id, c.email
      FROM app.customers AS c
     WHERE c.tenant_id = p_tenant_id
       AND c.email = p_email;
END;
$function$;
~~~

`p_tenant_id` and `p_email` are function parameter variables and are not concatenated into SQL text. From the application side, calling the function also requires binding:

~~~python
# Example with psycopg for PostgreSQL.
with conn.cursor() as cur:
    cur.execute(
        "SELECT customer_id, email "
        "FROM app.find_customers(%s, %s)",
        (authenticated_tenant_id, requested_email),
    )
    rows = cur.fetchall()
~~~

`%s` is the value placeholder of the `psycopg` driver; never use Python's `%` interpolation operator to substitute values into SQL. Depending on the API, calling a **procedure** via `CALL` may differ from calling a **function** via `SELECT`.

### 6.2. Safe dynamic SQL with EXECUTE ... USING

In PL/pgSQL, `EXECUTE` runs a dynamic SQL statement. To supply values to that statement, use **`USING`** with `$1`, `$2` placeholders inside the **dynamic command**:

~~~sql
CREATE OR REPLACE FUNCTION app.find_customers_dynamic(
    p_tenant_id BIGINT,
    p_email TEXT
)
RETURNS TABLE(customer_id BIGINT, email TEXT)
LANGUAGE plpgsql
SECURITY INVOKER
AS $function$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT c.customer_id, c.email
           FROM app.customers AS c
          WHERE c.tenant_id = $1
            AND c.email = $2'
        USING p_tenant_id, p_email;
END;
$function$;
~~~

**Right:** `USING` supplies values separately to the dynamic statement. **Wrong:** concatenating `p_email` into the SQL string, adding quotes manually, and calling `EXECUTE`.

`EXECUTE ... USING` in PL/pgSQL is a mechanism for dynamic statements inside a function/procedure; do not confuse it with passing parameters via a Python/Java API on the application side.

### 6.3. Dynamic identifiers: allowlist, format %I, and quote_ident

In PostgreSQL, the value placeholder `$1` does **not** represent a table/column name. When an identifier must vary:

~~~sql
CREATE OR REPLACE FUNCTION app.customer_count_by_column(
    p_column TEXT,
    p_value TEXT
)
RETURNS BIGINT
LANGUAGE plpgsql
SECURITY INVOKER
AS $function$
DECLARE
    v_column TEXT;
    v_count BIGINT;
BEGIN
    v_column := CASE p_column
        WHEN 'email' THEN 'email'
        WHEN 'external_ref' THEN 'external_ref'
        ELSE NULL
    END;

    IF v_column IS NULL THEN
        RAISE EXCEPTION 'Unsupported column';
    END IF;

    EXECUTE format(
        'SELECT count(*) FROM app.customers WHERE %I = $1',
        v_column
    )
    INTO v_count
    USING p_value;

    RETURN v_count;
END;
$function$;
~~~

`format('%I', identifier)` quotes an identifier according to PostgreSQL rules; values are still bound via `USING`. A properly quoted column name **does not prove the client is authorized to query that column**, so an allowlist remains mandatory. If fields have different types, the design needs APIs/query branches that handle the proper types rather than forcing everything into text.

## 7. MySQL: procedure parameters and dynamic SQL with specific limitations

In MySQL, a stored procedure can use parameters directly with static SQL:

~~~sql
DELIMITER //

CREATE PROCEDURE find_customer(
    IN p_tenant_id BIGINT,
    IN p_email VARCHAR(320)
)
BEGIN
    SELECT customer_id, email
      FROM customers
     WHERE tenant_id = p_tenant_id
       AND email = p_email;
END//

DELIMITER ;
~~~

The application should call the procedure using the driver's parameterized API. Python example with MySQL Connector/Python:

~~~python
# Example for a driver supporting callproc.
cursor.callproc(
    "find_customer",
    (authenticated_tenant_id, requested_email),
)
# How result sets are read depends on the driver API.
~~~

Do not build a `CALL find_customer(..., 'email')` string by concatenating values from the request.

For dynamic SQL in MySQL, `PREPARE` / `EXECUTE ... USING` has different syntax and limitations than SQL Server or PostgreSQL. In MySQL versions that support prepared statements inside stored procedures, values can be passed via **session user variables** supplied to `EXECUTE ... USING`. These variables are session-scoped; their lifecycle must be managed carefully when connections are reused, and local variables must not be confused with user variables. Do not assume `sp_executesql` or PostgreSQL's `USING` syntax applies directly to MySQL.

**Preferred design:** if the goal is simply filtering by input variables, use **static SQL** inside the procedure as shown above. Only use dynamic SQL when business requirements truly demand it, and verify against the exact DBMS version and driver documentation.

## 8. Oracle PL/SQL: bind variables with EXECUTE IMMEDIATE

Oracle PL/SQL supports dynamic SQL via `EXECUTE IMMEDIATE`. For values, use `USING` instead of interpolating data into the string:

~~~sql
-- Conceptual illustration inside a PL/SQL procedure body.
DECLARE
    v_count NUMBER;
    p_tenant_id NUMBER := 42;
    p_email VARCHAR2(320) := 'person@example.test';
BEGIN
    EXECUTE IMMEDIATE
        'SELECT COUNT(*) FROM app.customers
          WHERE tenant_id = :tenant_id
            AND email = :email'
        INTO v_count
        USING p_tenant_id, p_email;
END;
/
~~~

`:tenant_id` and `:email` in dynamic SQL are bind placeholders; values are passed through `USING`. Detailed syntax for OUT/IN OUT binds and DML statements may vary. When dynamic object/column names are needed, prefer allowlist mapping and Oracle identifier-checking APIs, such as appropriate functions in `DBMS_ASSERT`, rather than concatenating raw names from requests. **Validating that an identifier is syntactically valid does not mean granting authorization to use that identifier.**

DBMSs differ significantly in identifier quoting, transactions, privilege contexts, and statement preparation APIs. The general principle is: **bind whatever is data; restrict structural elements using an allowlist and a dialect-safe builder**.

## 9. Handling IN, LIKE, NULL, and data types

### 9.1. IN lists

One placeholder typically represents **one value**, and does not automatically convert the string `'1,2,3'` into three SQL elements. Some DBMSs support table-valued parameters, array binds, temporary tables, or collection-binding APIs. Choose an appropriate mechanism instead of concatenating IDs into an `IN (...)` clause from raw input.

SQL Server example with a **table-valued parameter**:

~~~sql
-- Define a DB-managed table type.
CREATE TYPE dbo.IdList AS TABLE (Id BIGINT NOT NULL);
GO

CREATE OR ALTER PROCEDURE dbo.FindOrdersByIds
    @TenantId BIGINT,
    @Ids dbo.IdList READONLY
AS
BEGIN
    SET NOCOUNT ON;

    SELECT o.OrderId, o.Status
      FROM dbo.Orders AS o
      JOIN @Ids AS selected ON selected.Id = o.OrderId
     WHERE o.TenantId = @TenantId;
END;
GO
~~~

The application must use a driver/API that supports passing table-valued parameters, enforce element count limits, and check authorization for the order IDs. Do not treat this example as advice to create a new type for every endpoint: small ID sets or simple queries can be handled with array placeholders or individual parameters depending on the DB.

### 9.2. LIKE: binding does not remove wildcard semantics

Even when a pattern is bound as a value, `%` and `_` are usually wildcards in `LIKE`. If business logic requires searching **literal text**, wildcards must be escaped according to the DB's syntax, and the pattern must **still be bound**.

SQL Server example:

~~~sql
-- @SearchTerm is a string parameter of the procedure.
-- Example using ! as the ESCAPE character in SQL LIKE.
DECLARE @Pattern NVARCHAR(600);

SET @Pattern = N'%' +
    REPLACE(
        REPLACE(
            REPLACE(@SearchTerm, N'!', N'!!'),
        N'%', N'!%'),
    N'_', N'!_')
    + N'%';

SELECT CustomerId, DisplayName
FROM dbo.Customers
WHERE DisplayName LIKE @Pattern ESCAPE N'!';
~~~

If the system has different collation rules and wildcards (for example, SQL Server-specific patterns), review the **entire supported LIKE grammar** and test special strings according to the dialect. This is an issue of **filter semantics**, not evidence that parameter binding has broken.

### 9.3. NULL, numbers, and dates

- Declare proper parameter types instead of accepting every value as a string and casting manually inside dynamic SQL.
- Explicitly define whether `NULL` means no filter, filtering for null values, or rejecting the request; this is a **business rule**.
- Do not concatenate the text `NULL` into expressions, and do not assume `column = NULL` is equivalent to `IS NULL`.
- Bound counts, lengths, date values, and numeric ranges before execution; use typed binding to reduce ambiguous conversions and performance issues.
- Avoid locale-dependent date string literals when binding date/datetime types supported by the driver.

## 10. Security-sensitive parameters: do not trust client-supplied tenantId

A properly bound procedure can still read or modify unauthorized data if the **authorization context is not verified**.

~~~sql
-- Safe from SQL injection at the @CustomerId position,
-- but lacks a tenant constraint if callers can pick arbitrary IDs.
CREATE OR ALTER PROCEDURE dbo.GetCustomerById
    @CustomerId BIGINT
AS
BEGIN
    SELECT CustomerId, TenantId, Email
    FROM dbo.Customers
    WHERE CustomerId = @CustomerId;
END;
GO
~~~

Verify actor/tenant/target/action:

~~~sql
CREATE OR ALTER PROCEDURE dbo.GetCustomerByIdScoped
    @CustomerId BIGINT,
    @TenantId BIGINT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT CustomerId, Email
    FROM dbo.Customers
    WHERE CustomerId = @CustomerId
      AND TenantId = @TenantId;
END;
GO
~~~

However, adding a `@TenantId` parameter is **not enough** if the caller can arbitrarily supply someone else's tenant. The application must obtain the tenant from a **server-verified authentication context**, or enforce a trusted access policy in the database. If there are multiple paths calling the procedure, clearly define where authorization checks are enforced.

### 10.1. Avoiding confused deputy with privileged procedures

A procedure can execute with **higher privileges than the caller** to complete a restricted task. This is a useful feature, but it can turn the procedure into a **confused deputy** if it allows the caller to pick arbitrary resources or operations.

Required checks:

1. Grant `EXECUTE` only to roles that need it.
2. Ensure the procedure performs only defined operations and verifies actor/target/tenant.
3. Do not let clients arbitrarily choose table names, other stored procedures, or SQL fragments.
4. Avoid owner/definer privileges broader than necessary for the goal.
5. Audit sensitive changes and check side effects, not only returned results.

In SQL Server, there are multiple context/privilege mechanisms such as **ownership chaining**, `EXECUTE AS`, and module signing. In PostgreSQL there are `SECURITY INVOKER` / `SECURITY DEFINER`. In MySQL there are `SQL SECURITY INVOKER` / `SQL SECURITY DEFINER`. They have different semantics; evaluate them according to the DBMS and organizational policy, and do not treat "definer" as a safe default.

## 11. SECURITY DEFINER/EXECUTE AS: setting exact privilege boundaries

### 11.1. PostgreSQL SECURITY DEFINER and search_path

A PostgreSQL `SECURITY DEFINER` function normally executes with the privileges of the function owner. If the function uses unqualified object names and `search_path` includes a schema where untrusted users are permitted to create objects, logic may reference an unintended object.

Principles when a privileged function is genuinely needed:

- Use `SECURITY DEFINER` only when business logic requires privilege elevation; otherwise keep `SECURITY INVOKER`.
- Use schema-qualified object names with trusted schemas, and restrict `search_path` inside the function to trusted schemas; place `pg_temp` last when appropriate according to PostgreSQL security guidance.
- Control object-creation privileges in schemas searched by the function.
- Grant and revoke `EXECUTE` intentionally, accounting for the fact that EXECUTE may be granted to PUBLIC by default depending on configuration.
- Validate inputs, caller privileges, and internal dynamic SQL; privileged execution **does not make SQL strings safe on its own**.

~~~sql
-- Illustrative function definition skeleton with a search_path boundary.
CREATE OR REPLACE FUNCTION app.read_scoped_count(
    p_tenant_id BIGINT
)
RETURNS BIGINT
LANGUAGE sql
SECURITY DEFINER
SET search_path = app, pg_temp
AS $function$
    SELECT count(*)
    FROM app.customers
    WHERE tenant_id = p_tenant_id;
$function$;
~~~

This skeleton is **not a complete authorization pattern**: in production deployment, a trusted owner must be assigned, EXECUTE privileges configured, caller tenant verified, and transaction behavior considered. If a definer function merely takes `p_tenant_id` and trusts the user-supplied value directly, it can leak cross-tenant metrics even though the SQL is properly bound.

### 11.2. SQL Server and MySQL

- For SQL Server, evaluate `EXECUTE AS CALLER/OWNER`, permission chaining, module signing, and database roles. Grant only the operational privileges needed for the procedure to perform its task.
- For MySQL, distinguish `SQL SECURITY DEFINER` and `SQL SECURITY INVOKER`; ensure the definer account has least privilege and the routine does not let clients control dynamic SQL or sensitive tables.
- Across all DBMSs, **`EXECUTE` privilege on a procedure does not replace business-layer validation and authorization**.

## 12. Transactions and update controls: injection prevention is not enough

Stored procedures often perform write operations, so **integrity** must be protected alongside SQL injection prevention.

Example updating an order's shipping address only while it is in an appropriate state:

~~~sql
CREATE OR ALTER PROCEDURE dbo.UpdateShippingAddress
    @OrderId BIGINT,
    @TenantId BIGINT,
    @Address NVARCHAR(500)
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE dbo.Orders
       SET ShippingAddress = @Address
     WHERE OrderId = @OrderId
       AND TenantId = @TenantId
       AND Status = N'PENDING';

    IF @@ROWCOUNT <> 1
        THROW 50002, 'Order unavailable or not editable', 1;
END;
GO
~~~

**Binding and static SQL** preserve the query structure; the `TenantId` and `Status` predicates protect scope and business invariants. When multiple dependent write steps exist, transactions with DBMS-appropriate error handling/rollback and clear transaction-ownership conventions are needed. If the application already manages transactions externally, the procedure should not unilaterally commit without an explicit contract.

Key points to review:

- Bound the number of updated/deleted rows; use tenant/owner conditions and check `rowcount` or equivalent.
- Check valid state **before side effects**; consider locking, optimistic concurrency, or atomic state conditions.
- Do not allow parameters to arbitrarily determine which columns get updated.
- Record useful audit logs without storing secrets/tokens in logs.
- Keep DB accounts privilege-restricted even when a procedure supports multiple functions.

Syntactically valid input and bound SQL can still cause a **business logic flaw**; therefore, do not equate SQL injection prevention with overall operational safety.

## 13. Second-order injection in stored procedures

Suppose an HTTP header or campaign description is stored using a safe `INSERT`. An analytics procedure later reads that value back and constructs dynamic SQL to aggregate a report.

~~~sql
-- Anti-pattern sketch, do not use in production.
-- @StoredLabel was safely read from another record.
DECLARE @sql NVARCHAR(MAX);

SET @sql = N'SELECT COUNT(*) FROM dbo.Events WHERE Label = N'''
         + @StoredLabel + N'''';

EXEC (@sql);
~~~

Data that has passed through a **database, queue, cache, or log table** may still originate from an untrusted source. When fed into a new SQL sink, it must still be bound:

~~~sql
DECLARE @sql NVARCHAR(MAX) =
    N'SELECT COUNT(*) FROM dbo.Events WHERE Label = @label';

EXEC sys.sp_executesql
    @stmt = @sql,
    @params = N'@label NVARCHAR(500)',
    @label = @StoredLabel;
~~~

This is **second-order SQL injection**: the input affects a statement at a later processing step rather than at initial storage time. Code review should not stop at controllers or repositories; inspect **jobs, ETL pipelines, reports, audit procedures, and migration utilities** that consume data from stored sources.

## 14. Distinguishing similar issues that are not SQL injection

| Situation | Nature of issue | Primary control |
| --- | --- | --- |
| User alters SQL statement content via input | **SQL injection** | Prepared statement/binding; allowlist structural parts. |
| Procedure binds properly but modifies another tenant's record | **Broken access control** | Authorization, tenant scoping, and DB privileges. |
| `LIKE` pattern contains `%` and broadens results | **Search semantics change**, not necessarily SQL injection | Specify literal vs. pattern wildcards, escape per dialect, and bind. |
| DB user has unnecessary DDL privileges | **Excessive privilege** | Least privilege, role separation, and `EXECUTE` scoping. |
| Procedure mismanages transactions or performs partial updates | **Integrity/business logic flaw** | Transactions, constraints, rollback, and idempotency. |
| Value from procedure is placed into HTML as markup | **XSS** at browser sink | Contextual output encoding, DOM text APIs, or sanitizer. |
| AI tool reads procedure output and follows instructions in the data | **Prompt injection** | Instruction hierarchy, tool schemas, and independent execution authorization. |

A system can suffer from multiple flaws simultaneously. Context-aware defense ensures **each interpreter and each trust boundary** is handled with the right class of control.

## 15. Testing strategy for procedure parameter binding

Testing must verify that **input data cannot alter SQL structure, results, or operation permissions beyond policy**. Use a test environment, low-privilege accounts, and synthetic data.

| Test case | Setup | Expected result |
| --- | --- | --- |
| Value with single quote | Email/name like `O'Reilly` in a free-text field | Stored procedure returns/stores exact literal; no SQL syntax error from concatenation. |
| SQL-operator-like string | String field containing parser-meaningful characters | Still treated as a value; does not broaden query conditions. |
| Call site using JDBC/pyodbc | Pass unusual values through parameter API | No value concatenation into `EXEC`/`CALL` text. |
| Dynamic SQL inside procedure | Procedure uses `sp_executesql` or `EXECUTE ... USING` | SQL shape does not depend on value content; only bound params change. |
| Dynamic sort/table name | Selection outside allowlist | Rejected; no raw identifier inserted into SQL text. |
| IN list | 0, 1, many elements, and over-limit | Behaves per policy; no raw list interpolated into SQL. |
| LIKE wildcard | Search string with `%`, `_`, and escape character | Literal/pattern semantics match contract and value remains bound. |
| NULL/type/range | null, negative numbers, oversized data, invalid types | Parser and procedure handle per contract without uncontrolled errors. |
| Tenant scope | User A supplies ID belonging to tenant B | Cannot read/write B even when query syntax is completely valid. |
| Privileged procedure | Caller only has EXECUTE or restricted privileges | Cannot manipulate tables or functions outside granted business scope. |
| Second-order data | Stored header/label reused in a report procedure | Report query continues to bind; stored data is not placed into SQL syntax. |
| Multi-step transaction | One write step fails midway | Transaction/rollback preserves state per rules. |

### 15.1. Integration test template

~~~text
Arrange:
  - Create tenant A and B, each with its own customers and orders.
  - Create a display name containing a single quote that is valid per contract.
  - Set up a database account with privileges sufficient for the use case, without admin rights.
Act:
  - Call the name lookup procedure using the parameter API.
  - Call the dynamic SQL report procedure with the same value.
  - Have User A request an update to tenant B's order.
Assert:
  - Both procedures read the exact literal value without altering SQL structure.
  - No records of B are modified or leaked beyond authorization.
  - The UPDATE is rejected or updates nothing when state is invalid.
  - Audit logs record actor, target, and outcome without exposing tokens or secrets.
~~~

Do not rely solely on HTTP 200/400 or parser errors. Verify **before/after data state** and the actual privileges of the DB account. A request that returns an error may still have caused side effects before transaction rollback.

### 15.2. Review and dynamic instrumentation

- In the application, verify usage of `CallableStatement`, `cursor.execute(sql, values)`, or a procedure call API that genuinely supports binding.
- Inside procedures, search for `EXEC(@sql)`, `EXECUTE immediate`, `PREPARE`, and SQL strings concatenated with `+` or `CONCAT`; determine whether the concatenated part is **input/value** or an **allowlisted identifier**.
- For SQL Server, check whether `sp_executesql` includes **parameter definitions and actual values**, or only receives an already-concatenated statement text.
- For PostgreSQL, check `EXECUTE ... USING` for values and `format('%I', ...)` combined with an allowlist for identifiers.
- For queries with side effects, check rowcount, tenant filter, transactions, and privileges.
- Avoid logging passwords, tokens, or sensitive personal data directly in traces; rendered SQL logs for debugging **do not by themselves prove** whether the driver concatenated strings at execution time.

## 16. Common mistakes and fixes

**Mistake 1: "Stored procedures are safe because they are precompiled."** Static SQL using variables has good properties, but dynamic SQL inside a procedure can still be injectable. Inspect the SQL actually constructed.

**Mistake 2: "We already use CallableStatement, so the procedure can do whatever it wants."** Binding at the call site does not carry over into a new dynamic statement. Bind again at the dynamic SQL execution layer.

**Mistake 3: "Just apply QUOTENAME/quote_ident to every input."** Identifier quoting only enforces object-name grammar and does not check authorization. **Values must be bound**, and dynamic identifiers must be allowlisted before quoting.

**Mistake 4: "If table/column names cannot be bound, concatenate the user's name into the query."** No. Select from a fixed set of names/keywords or build pre-defined SQL branches. Passing a regex does not guarantee authorization to use that name.

**Mistake 5: "Just strip single quotes from names."** Blacklisting breaks legitimate data and rarely covers every case. Preserve original values per contract and use parameterization.

**Mistake 6: "The procedure runs with owner privileges, so tenant checks are unnecessary."** Definer/owner privileges can make the impact **worse** if a caller is led to execute functionality beyond its intended scope. Independent authorization and privilege limits are required.

**Mistake 7: "DB data was safely INSERTed, so it can be interpolated in reports."** No. Second-order injection happens when stored data is read back and turned into SQL syntax.

**Mistake 8: "Binding replaces validation and business rules."** Binding protects the syntax boundary, but does not guarantee values fall within allowed domains or that the caller is authorized to update a record.

**Mistake 9: "The WAF will block any injection bug in procedures."** Internal jobs, queues, and batch processes may bypass the WAF. Root defenses must live at the SQL sink.

**Mistake 10: "Having logs means exploitation will definitely be detected."** You need the right signals, useful monitoring, clear log access control, and a verified recovery process.

## 17. Design and code review checklist

1. **Data sources:** Which request, service, queue, DB, log, or file do procedure parameters originate from?
2. **Call site:** Does the application use the driver's parameter API instead of building an `EXEC`/`CALL` string?
3. **Static SQL:** Can static queries with procedure variables be used instead of dynamic SQL?
4. **Dynamic SQL:** If needed, is every **value** bound via `sp_executesql` / `EXECUTE ... USING` / equivalent API?
5. **Identifiers:** Are table/column names, operators, and sort directions mapped through an allowlist before quoting?
6. **Data types:** Do SQL parameters have appropriate types/lengths, and are unusual/null values handled properly?
7. **Lists and LIKE:** Are collections, wildcard semantics, and result limits handled safely?
8. **Authorization:** Are actor, tenant, target, action, and state verified at a trusted boundary?
9. **Privilege context:** Under which invoker/definer/owner does the procedure run, and which objects can it touch?
10. **Schema resolution:** For privileged functions, are `search_path`, schemas, and object-creation rights properly locked down?
11. **Transactions:** Can any side effects occur before validation, authorization, or rollback?
12. **Second-order:** Do queries in reports/ETL/workers re-bind stored data?
13. **Audit:** Are outcomes, modified row counts, privileges, and correlation sources logged without leaking secrets?
14. **Testing:** Are there tests for quotes, wrong types, unexpected sort keys, cross-tenant access, low DB privileges, and mid-transaction failures?

## 18. Review questions

**Question 1.** An application uses `CallableStatement` to call a procedure. Inside the procedure, `EXEC(@sql)` runs with `@sql` concatenated from a parameter. Is SQL injection still possible?

**Answer:** Yes, it may still be possible. `CallableStatement` protects the parameter-passing boundary at the call site, but the dynamic SQL statement inside can still receive data in a syntax position. Values must be bound again when executing the dynamic statement.

**Question 2.** Does `sp_executesql` always prevent injection if called after string concatenation?

**Answer:** No. It only protects values when the statement text contains **placeholders**, `@params` is declared, and values are bound. If input has already been concatenated into `@stmt` as syntax, calling `sp_executesql` does not fix the bug.

**Question 3.** Why shouldn't column names be passed into value placeholders?

**Answer:** Value parameters represent **data**, not SQL identifiers. Column names are syntactic components; they must be chosen from an allowlist and quoted using the dialect-appropriate API when needed.

**Question 4.** Does a `SECURITY DEFINER` function in PostgreSQL mean a passed `p_tenant_id` can be trusted?

**Answer:** No. Running with owner privileges is separate from caller authorization on a tenant. The function must verify scope/authorization, manage `search_path`, and prevent inputs from controlling privileged resources.

**Question 5.** A stored procedure safely wrote a label using static SQL; a report procedure reads that label back and concatenates it into dynamic SQL. Why is this still dangerous?

**Answer:** Because the label is still data of untrusted origin and is being **interpreted a second time** as SQL text. That is second-order SQL injection; the report procedure must re-bind the data at the new dynamic sink.

## 19. Key takeaways

**Procedure parameter binding must be maintained every time data enters a SQL interpreter.** Call procedures via the driver API with separate parameters; use procedure variables in static SQL; when dynamic SQL is genuinely needed, bind values using the DBMS's mechanism — such as `sp_executesql` in SQL Server or `EXECUTE ... USING` in PostgreSQL/PLpgSQL. Once a parameter has been concatenated into SQL text, invoking a "prepared" API afterward does not turn it back into data.
