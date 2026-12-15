# Review procedure source

## Learning objectives

After this lesson, you can:

- Explain why **stored procedures do not inherently prevent SQL injection**, and why you must **review the source code itself** rather than merely checking whether the application calls the procedure with parameters.
- Identify **untrusted data sources**, parameter propagation paths, and places where procedures build or execute **dynamic SQL**.
- Distinguish **static SQL**, **dynamic SQL with bound parameters**, **quoted identifiers**, and **fixed syntax fragments from an allowlist**.
- Perform methodical reviews for PostgreSQL PL/pgSQL, SQL Server T-SQL, MySQL stored programs, and key points in Oracle PL/SQL.
- Assess risks beyond injection: `SECURITY DEFINER`/`EXECUTE AS` privileges, schema/search path, table permissions, nested procedure calls, transactions, and resource limits.
- Write a test plan proving data stays values, tenant/authorization policies are not bypassed, and the procedure performs no out-of-scope actions.

This lesson belongs to the **Stored procedure** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The content focuses on reading and inspecting stored procedure source code to prevent untrusted data from being interpreted as commands, queries, or executable syntax. The same trust-boundary mindset applies when reviewing NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, though each sink type requires its own defense.

## 1. Why must stored procedure source code be reviewed?

A **stored procedure** or **database function** is a program stored and executed inside a database management system. Applications invoke them with parameters, and the database performs operations such as queries, updates, calculations, or coordinating multiple statements.

Placing SQL in procedures can help:

- Centralize data logic and transactions.
- Provide a stable execution interface for the application.
- Manage privileges per procedure instead of granting broad table permissions.
- Reduce the need to construct long SQL statements at the application layer.

However, **procedures are not an automatic security black box**. If code inside concatenates input into a SQL string and executes it, a SQL injection vulnerability still exists.

Two layers must be distinguished:

~~~text
Application calls a procedure with parameters
  └── CALL/EXEC via bound parameters
        └── Stored procedure receives values
              ├── Static SQL or dynamic SQL with binding  → structure is preserved
              └── SQL text concatenated with data           → injection risk
~~~

Even if the application uses JDBC `CallableStatement`, binds properly through the driver, or calls typed ORM procedure APIs, **the code inside the procedure** must still be reviewed. Safe parameter passing from the application protects only one boundary; it does not fix string concatenation performed afterward inside the database.

> **Key message:** Reviewing procedure source means examining everything about how the procedure handles data and privileges, especially anywhere data can enter SQL text or alter query structure.

## 2. Threat model: which boundaries does data cross?

Procedure inputs can arrive from:

- **Direct call parameters:** email, customer code, status, sort key, date range, or tenant ID.
- **Data tables:** values previously entered by users or imported from files.
- **Configuration tables:** table names, filter expressions, report metadata, or stored SQL reused later.
- **Queues/jobs:** payloads forwarded by other services from clients or partners.
- **Session context:** values attached to the database connection by the application or gateway.
- **Other functions or procedures:** parameters forwarded across multiple call layers.
- **External data:** files, APIs, webhooks, or outputs suggested by AI tools.

~~~mermaid
flowchart TD
    U["Client / admin / file / webhook"] --> A["Application and API"]
    A -->|CALL / EXEC with parameters| P["Stored procedure / function"]
    C["Config table or stored data"] --> P
    J["Job / nested procedure call"] --> P
    P --> X{"How statements are built in procedure"}
    X -->|"Static SQL / bound values"| S["SQL with controlled structure"]
    X -->|"Concatenate input into SQL text"| D["Dynamic SQL controlled by input"]
    S --> B[("Database")]
    D --> B
    R["Execution privileges / definer context"] --> P
~~~

During review, record four elements for each flow:

1. **Source:** who can modify the data before the procedure uses it?
2. **Transform:** is there `trim`, type casting, normalization, string concatenation, lookup from another table, or condition building?
3. **Sink:** which statement executes: static SQL, `EXECUTE`, `EXEC(...)`, `sp_executesql`, `PREPARE`, `EXECUTE IMMEDIATE`, or a helper?
4. **Privilege:** under which principal's privileges does the statement run, and which tables, schemas, files, or resources can it affect?

The critical danger point is when an **untrusted source crosses the data → SQL syntax boundary**. An additional risk is code executing with **higher privileges than the caller**, making the impact of injection more severe.

## 3. Identifying static SQL, dynamic SQL, and binding mechanisms

Three very different cases:

| Code pattern | Illustration | Initial assessment |
| --- | --- | --- |
| **Static SQL** | `SELECT ... WHERE id = p_id` in PL/pgSQL | Predefined structure; still must check privileges and business logic |
| **Dynamic SQL with bind** | `EXECUTE 'SELECT ... WHERE id = $1' USING p_id` | Good for values; still review the dynamic SQL text |
| **Dynamic SQL concatenating values** | `EXECUTE '... id = ' || p_id` | Prone to injection if data affects syntax |
| **Quoted dynamic identifier** | `format('%I', table_name)` | Quotes identifier grammar; **does not verify** the table is authorized |
| **SQL fragment from server allowlist** | `CASE sort_key WHEN 'newest' THEN 'created_at DESC' ...` | Acceptable if strictly server-generated constants |
| **Full SQL statement from client** | `EXECUTE input_sql` | Structure control far too broad; redesign needed |

In many cases, **dynamic SQL can be eliminated completely** in favor of static SQL with parameters. That is usually the easiest option to review and the least error-prone.

Yet not every syntax element can be bound as a value. **Table names, column names, SQL operators, `ORDER BY` directions, and DDL statements** generally require a separate strategy: define a permitted set of choices, then emit syntax from server-side constants or dedicated identifier APIs.

## 4. Step-by-step source review process

A structured workflow keeps reviewers from getting lost across code snippets:

1. **Define scope:** which procedures/functions are invoked by the application or jobs, and which entry points can receive external data?
2. **Read full definitions:** the entire procedure body, signature, parameters, return types, owner/definer, schema, `EXECUTE` privileges, and nested called functions.
3. **Find all dynamic SQL sinks:** keywords and APIs like `EXECUTE`, `EXEC IMMEDIATE`, `EXEC(@sql)`, `sp_executesql`, `PREPARE`, `DBMS_SQL`; inspect string-building helpers.
4. **Trace the source of every SQL piece:** tables, columns, operators, `WHERE` predicates, values, `ORDER BY`, `LIMIT`, schemas, and called procedure names.
5. **Verify defenses:** static SQL, binding, identifier/operator allowlists, format validation, and access control.
6. **Check privileges:** invoker/definer context, schema resolution, object permissions, table privileges, and operations with side effects.
7. **Check dependencies:** nested procedures, triggers, views, functions, and downstream jobs consuming the values.
8. **Design tests:** normal cases, boundaries, special strings, different users/tenants, repeated calls, errors, and rollbacks.
9. **Document review results:** record exact location, input source, sink, impact, recommended fix, verifying test, and remediation owner.

Do not assume every procedure containing dynamic SQL is flawed. Verify **whether untrusted data can become syntax**, and which mechanisms the code actually uses.

## 5. How to locate and read procedure definitions per DBMS

Retrieving source code should be done with **authorized privileges** in an appropriate review environment, based on the specific DBMS and version configuration. Never alter source or test dangerous SQL statements on production for a "quick check."

| DBMS | Review approach | Points to note |
| --- | --- | --- |
| PostgreSQL | View function/procedure definitions, e.g. `pg_get_functiondef` by OID | Check schema, function overloading, `SECURITY DEFINER`, and `search_path` |
| SQL Server | View module definitions from catalog, e.g. `sys.sql_modules` | Viewing definitions may be restricted; check `EXECUTE AS` and module signing |
| MySQL | View `SHOW CREATE PROCEDURE` or equivalent metadata | Check `DEFINER`, `SQL SECURITY`, prepared statements, and session variables |
| Oracle | View source via authorized tools/catalogs, e.g. `ALL_SOURCE` | Check `AUTHID DEFINER/CURRENT_USER`, `EXECUTE IMMEDIATE`, and `DBMS_SQL` |

Sample review queries, **not required to be run in every environment**:

~~~sql
-- PostgreSQL: must specify exact schema/signature or OID.
SELECT pg_get_functiondef(
    'app.search_orders(text)'::regprocedure
);

-- SQL Server: requires appropriate permissions to view definition.
SELECT OBJECT_DEFINITION(OBJECT_ID(N'dbo.SearchOrders'));
~~~

In SQL Server, definitions may be hidden due to missing permissions or encrypted modules. In that case, **never conclude "no dynamic SQL found"**; obtain reviewable source from the schema/migration repository or an authorized administrator.

In PostgreSQL, function names can be **overloaded** by parameter types; identify the exact signature/OID before reviewing. Procedures also have distinct metadata depending on the PostgreSQL version.

### Review scope does not stop at one definition

A procedure might simply call:

~~~text
app.run_report(...)
   → app.build_filter(...)
   → app.resolve_table_name(...)
   → dynamic EXECUTE
~~~

If you only read `app.run_report`, you may miss the sink inside another function. Trace the **call graph** and locate the component executing the final SQL statement.

## 6. PostgreSQL PL/pgSQL: identifying string-concatenated EXECUTE flaws

### 6.1. Example with injection risk

Suppose an order search by email contains this code:

~~~sql
-- INTENTIONALLY UNSAFE example, strictly for reviewing the mechanism.
CREATE OR REPLACE FUNCTION app.find_orders_bad(p_email text)
RETURNS SETOF app.orders
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT * FROM app.orders WHERE customer_email = '''
        || p_email || '''';
END;
$$;
~~~

The source shows three signs:

1. `p_email` comes from a parameter and can be influenced by clients.
2. The entire query is built using `||` and manual quotes.
3. `EXECUTE` sends the resulting string to the SQL parser as a complete statement.

An unusual value can corrupt the query structure. **Never try to "fix" this by stripping single quotes from emails**; legitimate data can still contain special characters.

### 6.2. Prefer static SQL when dynamic SQL is unnecessary

~~~sql
CREATE OR REPLACE FUNCTION app.find_orders(
    p_email text,
    p_tenant_id bigint
)
RETURNS SETOF app.orders
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT o.*
      FROM app.orders AS o
     WHERE o.customer_email = p_email
       AND o.tenant_id = p_tenant_id;
END;
$$;
~~~

Here the SQL structure is fixed. PL/pgSQL parameter values are used in data positions inside static SQL, not concatenated into SQL text.

**Authorization warning:** `p_tenant_id` must come from verified privileges or be verified by the procedure itself via a trusted mechanism. If clients can submit arbitrary tenant IDs, a SQL-injection-free query can still leak another tenant's data. A `SECURITY DEFINER` function demands even stricter privilege checks.

### 6.3. When dynamic EXECUTE is needed: use USING

~~~sql
CREATE OR REPLACE FUNCTION app.find_orders_dynamic(
    p_email text,
    p_tenant_id bigint
)
RETURNS SETOF app.orders
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT * FROM app.orders
          WHERE customer_email = $1 AND tenant_id = $2'
        USING p_email, p_tenant_id;
END;
$$;
~~~

In PL/pgSQL, `EXECUTE ... USING` passes parameters **in value positions** for eligible SQL statements rather than concatenating `p_email` into the query string. Table/column names and certain utility commands cannot use the same value-binding mechanism; keep them server-controlled.

**Review point:** a dynamic query might already use `USING` yet still have `format('%s', untrusted_operator)` or `|| p_sort` elsewhere. Never conclude safety merely because the `USING` keyword appears.

## 7. PostgreSQL: dynamic identifiers, format, and allowlists

When a procedure must choose a sort column, a string cannot be bound as an **identifier** or `ORDER BY` expression the way values are bound.

Unsafe example:

~~~sql
-- UNSAFE: ORDER BY syntax depends on input.
v_sql := 'SELECT * FROM app.orders ORDER BY ' || p_sort;
EXECUTE v_sql;
~~~

A better approach is letting clients pick only a **business key**, mapped to constants:

~~~sql
DECLARE
    v_order_by text;
BEGIN
    v_order_by := CASE p_sort
        WHEN 'newest' THEN 'created_at DESC, id DESC'
        WHEN 'oldest' THEN 'created_at ASC, id ASC'
        ELSE NULL
    END;

    IF v_order_by IS NULL THEN
        RAISE EXCEPTION 'Invalid sort key'
            USING ERRCODE = '22023';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT * FROM app.orders
          WHERE tenant_id = $1 ORDER BY %s LIMIT 100',
        v_order_by
    ) USING p_tenant_id;
END;
~~~

This is an **illustrative block to place inside a PL/pgSQL function**; it is not a complete standalone procedure. `format('%s', ...)` is safe in this example only because `v_order_by` is selected exclusively from **two source-code constants**, containing no client-supplied syntax.

### How do `%I` and `%L` differ?

In PostgreSQL, `format` offers useful specifiers:

| Specifier | Purpose | Security limitation |
| --- | --- | --- |
| `%I` | Quote a **SQL identifier** | Preserves valid name syntax; **does not check authorization to select that identifier** |
| `%L` | Quote a **SQL literal** | Useful when literal construction is unavoidable; values should still prefer `USING` when possible |
| `%s` | Insert text verbatim as supplied | **No SQL escaping**; use only for fixed/vetted syntax fragments |

Example of server-selected column name via allowlist:

~~~sql
v_column := CASE p_filter_field
    WHEN 'status' THEN 'status'
    WHEN 'owner' THEN 'owner_id'
    ELSE NULL
END;

IF v_column IS NULL THEN
    RAISE EXCEPTION 'Unsupported field';
END IF;

v_sql := format(
    'SELECT id FROM app.orders WHERE %I = $1',
    v_column
);

RETURN QUERY EXECUTE v_sql USING p_value;
~~~

`%I` prevents characters in the identifier from being interpreted as other syntax elements; the **allowlist determines permission to pick the column**. For separate schema/table names, handle **each identifier segment** individually rather than merging `schema.table` into a single identifier.

## 8. SQL Server T-SQL: EXEC and sp_executesql

### 8.1. Signs of dangerous string concatenation

~~~sql
-- UNSAFE example for review recognition, do not deploy.
CREATE OR ALTER PROCEDURE dbo.FindUsersBad
    @Email nvarchar(254)
AS
BEGIN
    DECLARE @sql nvarchar(max);

    SET @sql =
        N'SELECT UserId, Email FROM dbo.Users WHERE Email = N'''
        + @Email + N'''';

    EXEC(@sql);
END;
~~~

`@Email` is concatenated between quotes into SQL text. `EXEC(@sql)` runs the final text, so the entire construction of `@sql` must be reviewed.

### 8.2. Using sp_executesql and typed parameters

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindUsers
    @Email nvarchar(254)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @sql nvarchar(max) =
        N'SELECT UserId, Email FROM dbo.Users
          WHERE Email = @EmailParam';

    EXEC sys.sp_executesql
        @sql,
        N'@EmailParam nvarchar(254)',
        @EmailParam = @Email;
END;
~~~

The SQL statement structure is constant; `@EmailParam` is a value passed via `sp_executesql` parameter binding.

**Do not misunderstand:** Calling `sp_executesql` does not guarantee safety if `@sql` already had client data concatenated into it beforehand:

~~~sql
-- STILL AT RISK:
SET @sql = N'SELECT UserId FROM dbo.Users ORDER BY ' + @Sort;
EXEC sys.sp_executesql @sql;
~~~

Sort columns and directions must come from a permitted constant set, not an unrestricted `@Sort` string.

### 8.3. QUOTENAME is not an allowlist

SQL Server provides `QUOTENAME` to build a validly delimited identifier per SQL Server rules. It helps avoid certain risks when **dynamic identifiers are unavoidable**, yet does not replace checking whether the identifier is authorized for use.

Example of server-side sort key mapping:

~~~sql
DECLARE @OrderBy nvarchar(100);

SET @OrderBy = CASE @Sort
    WHEN N'newest' THEN N'CreatedAt DESC, UserId DESC'
    WHEN N'oldest' THEN N'CreatedAt ASC, UserId ASC'
    ELSE NULL
END;

IF @OrderBy IS NULL
    THROW 50001, N'Invalid sort key', 1;
~~~

Concatenate only `@OrderBy` chosen from these **fixed SQL fragments**. If dynamic table/column names are needed in another design, use an allowlist and proper identifier-quoting APIs; remember `QUOTENAME`'s input limits and check for non-NULL results.

## 9. MySQL and Oracle: do not overlook other dynamic SQL APIs

### 9.1. MySQL stored programs with PREPARE

In MySQL, a stored procedure can build a statement and use `PREPARE` and `EXECUTE`. If the SQL string contains concatenated values, injection risk remains present.

Illustrating the binding principle with a MySQL prepared statement in a procedure:

~~~sql
-- Illustrative snippet inside a MySQL stored procedure body.
SET @email_value = p_email;

SET @statement_text =
    'SELECT id, email FROM users WHERE email = ?';

PREPARE stmt FROM @statement_text;
EXECUTE stmt USING @email_value;
DEALLOCATE PREPARE stmt;
~~~

In many MySQL versions, prepared statements inside stored procedures use **session user variables** such as `@email_value` to pass parameters; do not assume arbitrary local variables work with the exact same syntax. Check documentation for the actual version/driver.

Review notes:

- Session variables are connection-scoped: with connection pools, prevent state leakage across uses, and clean up statement resources even on errors.
- Prepared statements can persist at session scope; understand `DEALLOCATE PREPARE` timing.
- Placeholders bind **values**, not table/column names or SQL keywords.
- Inspect `SQL SECURITY DEFINER/INVOKER` and the executor's privileges.

### 9.2. Oracle PL/SQL

In Oracle, typical points to review are:

- `EXECUTE IMMEDIATE` with dynamic SQL strings.
- `DBMS_SQL` and code assembling query strings from text fragments.
- Bind variables via `USING` or matching bind APIs.
- Object name checks via mechanisms such as `DBMS_ASSERT` **when context-appropriate**, combined with business allowlists.
- Execution privileges under `AUTHID DEFINER` vs. `AUTHID CURRENT_USER`.

Conceptual principle example:

~~~sql
-- Oracle PL/SQL: binding for values.
EXECUTE IMMEDIATE
    'UPDATE orders SET status = :new_status WHERE id = :order_id'
USING p_status, p_id;
~~~

Exact syntax must match the statement type, parameter modes, and Oracle version. `DBMS_ASSERT` helps validate/quote certain identifier forms or strings; it **does not decide which tables/columns a caller is permitted to pick** and is not a universal fix for arbitrary SQL strings.

## 10. Distinguishing data binding from authorization

A procedure can be **free of SQL injection** yet still return unauthorized data:

~~~sql
-- Static SQL, yet tenantId comes from a caller-selectable parameter.
SELECT id, amount_cents
FROM app.invoices
WHERE tenant_id = p_tenant_id;
~~~

If a caller can pass another organization's tenant, this is an **authorization failure**, not injection. Source reviews must ask:

- Who determines `tenantId`, `userId`, or role?
- Does the procedure verify permissions per object/action, or blindly trust parameters?
- Is the tenant predicate always enforced, even alongside `OR` branches or empty filters?
- Does the procedure run with higher privileges than the user and thus bypass normal restrictions?
- Is Row-Level Security (RLS) or another authorization mechanism active? How does it behave under owner/definer context?

Example of faulty SQL logic:

~~~sql
-- AND has higher precedence than OR; tenant predicate does not cover the second branch.
WHERE tenant_id = p_tenant_id AND status = 'PAID'
   OR status = 'PENDING'
~~~

Parentheses must preserve logic:

~~~sql
WHERE tenant_id = p_tenant_id
  AND (status = 'PAID' OR status = 'PENDING')
~~~

Or use a properly bound membership predicate. **Do not conflate two separate findings:** "query is injectable" and "missing authorization check" should be reported separately while assessing their combined impact.

## 11. Execution privileges: SECURITY DEFINER, EXECUTE AS, SQL SECURITY

A procedure safe with respect to binding can still cause severe harm if it runs with excessive privileges or flawed permission checks.

| System | Mechanism to inspect | Review questions |
| --- | --- | --- |
| PostgreSQL | `SECURITY INVOKER` (default for functions), `SECURITY DEFINER` | Under which role does the function run? Is `search_path` trusted? Who holds `EXECUTE`? |
| SQL Server | `EXECUTE AS`, ownership chaining, module signing | What privileges does dynamic SQL have? Can sensitive objects be accessed? |
| MySQL | `SQL SECURITY DEFINER/INVOKER` and `DEFINER` | Who defines the routine? Does the routine exceed user privileges? |
| Oracle | `AUTHID DEFINER/CURRENT_USER` | Under which context do privilege and object name resolution occur? |

**Least privilege principle:** A procedure should hold only the permissions genuinely needed for its business task. A service user should not receive broad rights to create/drop tables, manage users, or read every schema if it only needs to look up invoices.

### 11.1. PostgreSQL SECURITY DEFINER and search_path

For a `SECURITY DEFINER` function, code executes with the owner's privileges. If the function relies on unqualified object names, name resolution can be affected by `search_path`. Any schema where untrusted users can create objects is a notable risk.

Review guidelines:

- Prefer **schema-qualifying** important tables, functions, and objects.
- Configure `search_path` on privileged functions so only controlled schemas appear first, placing `pg_temp` appropriately after trusted schemas.
- Ensure trusted schemas **do not let unintended roles `CREATE` objects**.
- Narrow `EXECUTE` grants on the function, reviewing `PUBLIC` and related roles.
- Consider splitting privileged routines into narrow operations instead of letting them run arbitrary SQL.

Configuration direction example (must be verified against actual deployment schemas and privileges):

~~~sql
-- Illustrative signature snippet, does not replace authorization checks.
CREATE OR REPLACE FUNCTION app.get_owned_order_count(p_owner bigint)
RETURNS bigint
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, app, pg_temp
AS $$
  SELECT count(*) FROM app.orders WHERE owner_id = p_owner
$$;
~~~

**Important:** `p_owner` still does not prove the caller may read order counts for an arbitrary user. Privileged functions must verify or bind the subject on the server/database per design. Fixing `search_path` mitigates one risk class; it does not replace authorization.

### 11.2. Managing EXECUTE privileges

A deployment plan should verify permissions after creating or modifying functions/procedures, especially privileged routines. Depending on the DBMS, use `REVOKE` and `GRANT` for the exact application roles.

In PostgreSQL, managing `EXECUTE` grants on functions must account for default privileges and active grants. When creating a new privileged function, creation and revocation of broad grants can run inside the **same deployment transaction** to avoid a window of unintended invocation. Grants must be reviewed by exact signature, including overloaded functions.

## 12. Nested procedures, helpers, and stored SQL

A common finding is an outer procedure that builds no SQL itself, yet calls a helper that does:

~~~text
API calls app.run_saved_report(report_id)
  → reads row in saved_reports
  → extracts filter_text previously saved by client
  → calls app.execute_report(filter_text)
  → helper concatenates filter_text into SQL and runs EXECUTE
~~~

This is potential **second-order SQL injection**: previously stored data—perhaps saved through a safe `INSERT`—later becomes SQL syntax in another procedure.

During review:

1. Trace **output/input parameters** across nested calls.
2. Search for helpers building `v_where`, `sql_fragment`, `order_clause`, `table_name`, or `schema_name` strings.
3. Verify whether returned fragments are **allowlist-selected constants** or raw data.
4. Check whether triggers or jobs run another dynamic SQL statement with the same data.
5. Ensure defenses apply at every sink transition; never trust data merely because it lived in a table.

A helper named `sanitize_sql` or `safe_query` is not proof of safety. Read how the helper handles characters, types, statements, and actual privileges.

## 13. Dynamic SQL with table/column names: quoting does not replace policy

Some multi-tenant or reporting systems need to choose tables, schemas, or columns dynamically. These are elements of **SQL structure**, not data values.

Wrong example:

~~~sql
-- PostgreSQL, UNSAFE.
v_sql := 'SELECT count(*) FROM ' || p_table_name;
EXECUTE v_sql INTO v_count;
~~~

Using `format('%I', p_table_name)` quotes an identifier, yet can still let callers pick an **unauthorized table** without an allowlist.

Right direction:

~~~sql
v_table := CASE p_dataset
    WHEN 'orders' THEN 'orders'
    WHEN 'payments' THEN 'payments'
    ELSE NULL
END;

IF v_table IS NULL THEN
    RAISE EXCEPTION 'Unsupported dataset';
END IF;

v_sql := format(
    'SELECT count(*) FROM %I.%I WHERE tenant_id = $1',
    'app',
    v_table
);

EXECUTE v_sql INTO v_count USING p_tenant_id;
~~~

In this snippet:

- The client picks only a business key `orders/payments`.
- Actual table names are mapped by the server.
- Identifiers are quoted where needed.
- Tenant ID is bound as a value.
- Dataset and tenant access permissions must be checked separately.

**Schema-qualified identifiers** in PostgreSQL should be handled as `%I.%I` for two segments, not treating `app.orders` as a single identifier.

## 14. Dynamic SQL and operations requiring special scrutiny

`SELECT` is not the only dangerous verb. In source code, also look for:

- `INSERT`, `UPDATE`, `DELETE`, `MERGE`, and multi-row batch jobs.
- `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, index creation, or schema management.
- Role modifications, grants, impersonation, or privileged operations.
- File reads/writes, extension calls, or routines with side effects (depending on DBMS).
- Functions accepting **a snippet of SQL text** as report configuration.
- Dynamic `ORDER BY`, `GROUP BY`, aggregate expressions, function names, or JSON paths.
- `EXECUTE` logic inside exception handlers, logging helpers, or audit routines.

Also assess **severity of impact**. Injection in a read-only procedure under a low-privilege account differs vastly from injection in a procedure capable of altering schemas or deleting data.

If an admin tool genuinely must accept free-form SQL, it must be a **dedicated privileged feature** with proper authentication, authorization, isolated environments, and operational controls—not a general user API path. Never try to "clean arbitrary SQL" with a couple of regexes and declare it safe.

## 15. In-source defenses: one mechanism per part

| Part to handle | Risk | Preferred control |
| --- | --- | --- |
| **Values** in `WHERE/SET/VALUES` | Data breaks literals, alters conditions | Static SQL or dynamic parameter binding |
| **Table, schema, column names** | Input controls identifiers | Business allowlist + DBMS-appropriate identifier quoting |
| **Operators** | Input becomes predicate syntax | Per-field enum/allowlist, fixed syntax fragments |
| **ORDER BY** | Input controls expressions/sort direction | Map sort keys to constants |
| **IN lists** | Elements concatenated into SQL | Bind collection/array or driver placeholders |
| **LIKE pattern** | Wildcards broaden search meaning | Bind pattern and escape wildcards for literal search |
| **NULL and ranges** | Ambiguous semantics, wrong filters | Explicit operators, typed validation, bind values |
| **Tenant/owner scope** | Unauthorized data exposure | Authorization at execution time, mandatory scope |
| **Privileged procedures** | Flaws cause broad impact | Least privilege, search path/schema, `EXECUTE` grants |
| **Very large bodies/arrays** | Resource-heavy queries | Length limits, element caps, timeouts, quotas |

**Rule:** Never use HTML escaping to protect SQL, never use length checks instead of binding, and never treat parameterization as proof that the caller is authorized. Each mechanism addresses a distinct boundary.

## 16. Walkthrough example: reviewing a real reporting procedure

Examine a PL/pgSQL function for previewing invoices with three parameters:

~~~sql
-- Initial version INTENTIONALLY UNSAFE.
CREATE OR REPLACE FUNCTION app.invoice_preview_bad(
    p_tenant_id bigint,
    p_status text,
    p_sort text
)
RETURNS TABLE(id bigint, amount_cents bigint)
LANGUAGE plpgsql
AS $$
DECLARE
    v_sql text;
BEGIN
    v_sql :=
        'SELECT id, amount_cents FROM app.invoices WHERE tenant_id = '
        || p_tenant_id
        || ' AND status = ''' || p_status || ''''
        || ' ORDER BY ' || p_sort;

    RETURN QUERY EXECUTE v_sql;
END;
$$;
~~~

### 16.1. Recording findings

| Location | Source | Sink | Issue |
| --- | --- | --- | --- |
| `p_status` | Parameter potentially from client | Concatenated into `v_sql` then `EXECUTE` | Data can become SQL syntax |
| `p_sort` | Client-sent sort choice | Dynamic `ORDER BY` | Allows arbitrary expression selection |
| `p_tenant_id` | Parameter | Tenant predicate | Requires authorization check and binding |
| Entire SQL statement | `||` string concatenation | Dynamic `EXECUTE` | Lacks clear value/syntax boundary |

Even though casting `p_tenant_id` to `bigint` reduces syntax injection via that numeric field alone, we should still bind values to keep code easy to review and avoid bugs if types ever change. Moreover, type checks do not prove authorization for that tenant.

### 16.2. Controlled rewrite

~~~sql
CREATE OR REPLACE FUNCTION app.invoice_preview(
    p_tenant_id bigint,
    p_status text,
    p_sort_key text
)
RETURNS TABLE(id bigint, amount_cents bigint)
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_by text;
BEGIN
    IF p_status IS NULL OR
       p_status NOT IN ('PAID', 'PENDING', 'REFUNDED') THEN
        RAISE EXCEPTION 'Invalid status'
            USING ERRCODE = '22023';
    END IF;

    v_order_by := CASE p_sort_key
        WHEN 'newest' THEN 'created_at DESC, id DESC'
        WHEN 'oldest' THEN 'created_at ASC, id ASC'
        ELSE NULL
    END;

    IF v_order_by IS NULL THEN
        RAISE EXCEPTION 'Invalid sort'
            USING ERRCODE = '22023';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT i.id, i.amount_cents
           FROM app.invoices AS i
          WHERE i.tenant_id = $1
            AND i.status = $2
          ORDER BY %s
          LIMIT 100',
        v_order_by
    ) USING p_tenant_id, p_status;
END;
$$;
~~~

In the fixed version:

1. No raw client data enters the SQL text directly.
2. Status is checked against an allowlist and bound as `$2`.
3. Tenant ID is bound as `$1`, **yet the caller must still prove authorization** for that tenant.
4. `ORDER BY` uses only constants selected from the `newest/oldest` key.
5. `LIMIT 100` prevents unbounded results, though timeouts, quotas, and business authorization are still needed.
6. `format('%s', v_order_by)` is acceptable in this example solely because `v_order_by` comes strictly from two known constants.

**What this does not claim:** The fix does not by itself prove all data permissions are right. If every caller can invoke the function with any `p_tenant_id`, data disclosure can still occur; procedure/schema privileges and authentication policies must be inspected separately.

## 17. Reviewing errors/exceptions and logging

Procedure source often includes error handlers. Unsafe practices commonly appear here too:

- Returning raw SQL statements or sensitive schema details in client error messages.
- Writing full parameters containing PII, credentials, or tokens into audit logs without policy.
- Concatenating unchecked data into a secondary audit/log SQL statement.
- Swallowing exceptions and continuing partial work, leaving unpredictable state.
- Using unbounded retries or oversized transactions that exhaust resources.

Anti-pattern example:

~~~sql
-- Idea to avoid: logging via dynamic SQL with raw input.
v_audit_sql := 'INSERT INTO app.audit(message) VALUES ('''
               || p_message || ''')';
EXECUTE v_audit_sql;
~~~

Replace with static SQL or binding:

~~~sql
INSERT INTO app.audit(message)
VALUES (p_message);
~~~

Restrict and classify what gets logged. When investigating injection, you can log **operation code, routine name, request/correlation ID, and error category**; there is no need to log every raw payload or SQL containing secrets.

## 18. Testing source code and runtime behavior

Manual review should be backed by testing in an **authorized environment** with synthetic data and separated principals/tenants.

### 18.1. Test matrix

| Case | Input/condition | Expectation |
| --- | --- | --- |
| Normal query | Valid email or status | Accurate business result |
| Special characters | Value containing quotes, Unicode, SQL-like string | Remains a value; does not alter SQL structure |
| Out-of-allowlist sort | Unknown column name or unusual expression | Rejected before dynamic SQL executes |
| Out-of-allowlist identifier | Unpublished table/column | Never used in query |
| NULL/empty values | `NULL`, empty string, empty array | Contract-compliant behavior; never drops authorization predicates |
| Over-limit inputs | Long strings, large arrays, overly wide date ranges | Blocked or cost-capped |
| Another tenant's user | Caller A requests tenant B's object | No unauthorized read/write |
| Privileged function | Called by a low-privilege role | Performs only permitted operations |
| Stored configuration | Previously saved value read to build SQL | No second-order injection |
| Nested procedure calls | Input passes through helpers/triggers | Never becomes SQL syntax at the final sink |
| Write operations | Attempt a rejected request | No side effects; intact transaction |
| Database errors | Failed/timed-out statement | No sensitive data leaked in response |

### 18.2. Testing query-builder properties

If a procedure uses a helper generating SQL text and a value list, verify:

- The SQL text never directly contains client-controlled values.
- Every placeholder has a matching parameter in position and type.
- Variable parts of SQL text come solely from known constants or permitted identifiers.
- Authorization filters always remain; `AND`/`OR` have proper parentheses.
- When values are invalid, no SQL executes.

Note: a test checking `text does not contain input` is **a useful indicator, yet insufficient alone**. Also inspect how the driver/provider executes, query structure, and behavior on a test database.

### 18.3. Testing EXECUTE privileges and side effects

For high-privilege routines, test using a **least-privilege test role**:

1. Authorized callers can perform the defined task.
2. Callers cannot pick out-of-policy tables/schemas/columns.
3. Callers cannot access unauthorized tenants or objects.
4. Callers cannot make a read-only procedure modify data.
5. Failed operations leave no unintended updates.
6. The routine runs under the designed search path and security context.

If you lack permissions to test something, explicitly document the evidence limitation. **Never open extra permissions on production just to run tests.**

## 19. Creating a review sheet per procedure

A concise review sheet helps teams re-verify when code changes:

| Field | Example to record |
| --- | --- |
| Routine | `app.invoice_preview(bigint, text, text)` |
| Purpose | Preview invoices by tenant, status, and sort |
| Entry points | API endpoints, schedulers, other procedures |
| Inputs | Origin of each parameter; fields modifiable by clients |
| Dynamic SQL sinks | `EXECUTE format(...)`, related helpers |
| Value protection | `USING p_tenant_id, p_status` |
| Identifier/operator protection | Sort from allowlisted constants |
| Privileges | Owner/definer, `EXECUTE` grants, tenant policy |
| Resources | `LIMIT`, timeout, condition count, quota |
| Findings | Flaws, impact, and exact data path |
| Testing | Special-input, cross-tenant, and side-effect cases |
| Conclusion | Pass / needs fix / inconclusive and why |

"Pass" labels should rest on **evidence**: reviewed source definition, remediation snippet, matching test suite, and verification environment. Never write "safe because it is a stored procedure" as evidence.

## 20. Common review mistakes

1. **Reviewing only application code calling the procedure:** misses dynamic SQL inside the routine body.
2. **Seeing `sp_executesql` and assuming safety:** `@sql` may already have had data concatenated beforehand.
3. **Searching only for quote characters:** misses injection via column names, operators, or `ORDER BY`.
4. **Assuming identifier quoting replaces allowlists:** quoting preserves structure, not authorization to pick tables/columns.
5. **Not following the call graph:** injection sits in a helper, trigger, or downstream job.
6. **Ignoring stored data:** config tables or database contents can still be second-order injection sources.
7. **Ignoring security context:** privileged routines can make consequences far worse.
8. **Confusing safe SQL with sufficient authorization:** a type-valid tenant ID is not proof of permission to view that tenant.
9. **Trusting character-filtering regexes instead of binding:** breaks valid data while missing many syntactic contexts.
10. **Not checking `search_path`/schemas:** unqualified object names can resolve to unintended objects.
11. **Ignoring query cost:** parameterized SQL can still run too long or return excessive data.
12. **Not reviewing write operations:** `UPDATE`/`DELETE`/`DDL` require review of side effects and rollbacks.
13. **No multi-principal tests:** tenant-scoping bugs can stay hidden in single-user test suites.
14. **Reading incomplete source:** restricted catalog access or function overloading can cause reviewers to inspect the wrong routine.

## 21. Practical review scenarios

**Scenario A — Application calls procedure via CallableStatement.** Java binds email as a parameter, yet the procedure constructs SQL as `'... email = ''' || email || ''''`. Is injection risk still present?

**Analysis:** Yes. Binding between Java and the procedure does not stop the procedure from **concatenating email into new SQL text**. Fix it directly in the procedure source using static SQL or dynamic binding.

**Scenario B — SQL Server using sp_executesql.** A procedure runs `sp_executesql @sql`, where `@sql` was built as `'ORDER BY ' + @sort`. Is it safe?

**Analysis:** No. `sp_executesql` does not protect syntax portions already concatenated. Map `@sort` to fixed expressions before building the SQL.

**Scenario C — PostgreSQL using format('%I', tableName).** Clients can choose any table, the procedure quotes the name, and runs with `SECURITY DEFINER`. Is this acceptable?

**Analysis:** Not by default. `%I` prevents table names from breaking identifier syntax, yet **does not restrict which tables can be accessed**. Privileged procedures require allowlists, `EXECUTE` limits, and object permissions.

**Scenario D — Data from a configuration table.** A report scheduler reads `saved_filter` entered by an admin and concatenates it into `WHERE`. The admin was authenticated and the filter was saved via a bound `INSERT`. Does it need fixing?

**Analysis:** Yes. Stored data does not automatically become trusted code for a new query. This is potential second-order SQL injection; model the filter as an allowlisted structure and bind values.

**Scenario E — Static SQL but broken authorization.** A procedure accepts `tenant_id` and uses static SQL to return all invoices for that tenant, callable by any logged-in user.

**Analysis:** There may be no injection, yet there is an **authorization failure**. Check permitted tenants against the acting principal and data policies, especially if the procedure holds elevated privileges.

**Scenario F — Dynamic SQL used only for sorting.** Source builds `CASE p_sort WHEN 'newest' THEN 'created_at DESC' ...` and then uses `format('%s', v_order_by)`. Is every `%s` dangerous?

**Analysis:** No. `%s` inserts raw text and is **dangerous if raw input enters**, yet an example can be safe when `v_order_by` comes strictly from **server allowlist constants**. Reviewers must verify every assignment path and the `ELSE` branch.

**Scenario G — SECURITY DEFINER with unfixed search_path.** A function references unqualified object names and a schema on the search path lets another role create objects.

**Analysis:** Object-resolution risk in a privileged context. Define trusted schemas, qualify objects, and set an appropriate `search_path`; check actual `CREATE`/`EXECUTE` permissions.

## 22. Code review checklist

- [ ] Exact **procedure/function signature, schema, and version** being called are identified.
- [ ] Full source of the routine, helpers, triggers, and nested procedures is available.
- [ ] **Input sources** from clients, tables, files, queues, admins, and configs are listed.
- [ ] Sinks such as `EXECUTE`, `EXEC(...)`, `sp_executesql`, `PREPARE`, `EXECUTE IMMEDIATE`, and `DBMS_SQL` have been searched.
- [ ] No untrusted values are concatenated directly into SQL text where the SQL parser interprets them as syntax.
- [ ] Values in `WHERE/SET/VALUES` use static SQL or DBMS **parameter binding**.
- [ ] Table/column/schema names, operators, and sorts are **allowlisted**, with identifiers quoted per engine when needed.
- [ ] `IN`, `LIKE`, `NULL`, ranges, and `AND/OR` have clear semantics and limits.
- [ ] Tenant/owner scope and object-level authorization remain enforced, including `OR` branches and empty filters.
- [ ] `SECURITY DEFINER`, `EXECUTE AS`, `DEFINER`, `AUTHID`, and actual `EXECUTE` grants are reviewed.
- [ ] For privileged routines, schemas/search paths and object-creation rights cannot alter name resolution unexpectedly.
- [ ] Database accounts/roles follow **least privilege**, especially for write/DDL operations.
- [ ] Query cost, input sizes, timeouts, result limits, and transactions are bounded as needed.
- [ ] Data from configuration tables or other procedures is never treated as trusted syntax.
- [ ] Error handling leaks no secrets and introduces no SQL injection in audit/log statements.
- [ ] Integration tests cover different users/tenants, special values, dynamic code paths, and side effects.
- [ ] Findings clearly document **location, conditions, impact, remediation, and verification evidence**.

## 23. Key takeaways

- **Reviewing procedure source** means reading executable code inside the database and its dependencies to determine whether untrusted data is turned into **SQL text**.
- **Stored procedures do not automatically eliminate SQL injection**: `EXECUTE`/`EXEC`/`PREPARE` code can still perform dangerous string concatenation.
- **Static SQL or parameterized dynamic SQL** is preferred for values. **Identifiers, operators, and sorting** need allowlists and dedicated syntax handling.
- `SECURITY DEFINER`/`EXECUTE AS` privileges, search paths, object permissions, and tenant logic directly shape the **blast radius** of flaws.
- Data that passed through databases, queues, or admins can still cause **second-order injection** at subsequent query construction.
- Testing must verify **exact query structure, exact data scope, exact privileges, and absence of unintended side effects**; never rely on whether the procedure "runs" or "throws no errors."
