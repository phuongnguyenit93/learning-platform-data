# Test procedure injection: testing SQL injection inside stored procedures

## 1. Stored procedures do not automatically prevent injection

A **stored procedure** is a unit of logic stored and executed inside a database management system. Applications can invoke a procedure with parameters instead of sending a long SQL query, supporting business-logic reuse, controlled data-access interfaces, and sometimes restricted table permissions. However, **moving queries into stored procedures does not automatically eliminate SQL injection**.

The issue arises when a procedure builds dynamic SQL itself from untrusted data—for instance, concatenating an email address, search keyword, column name, or table name into a SQL string and asking the database to interpret that string as a command. When that happens, even if the application calls the procedure properly using parameters, **a second injection point can still exist inside the procedure**.

Conceptual example:

~~~text
Application calls: SearchCustomer(email = user-supplied value)
    |
    +-- API calls procedure with safe parameter binding
            |
            +-- Procedure concatenates email into dynamic SQL string
                    |
                    +-- Database parses altered SQL string
~~~

In the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, an injection vulnerability is defined as a situation where untrusted data is interpreted as commands, queries, or executable syntax. The full module covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, and context-aware testing. This lesson **Stored procedure — Test procedure injection** focuses on **verifying through code review and testing** that both procedure calls and internally constructed SQL maintain the boundary between **data** and **SQL syntax**.

After this lesson, you can:

1. Distinguish **safety at the procedure call layer** from **safety inside the procedure body**.
2. Recognize risk sources in dynamic SQL such as `EXEC(@sql)`, misused `sp_executesql`, or `EXECUTE` in PL/pgSQL.
3. Design tests using valid data containing special characters and syntax-simulating strings without performing destructive actions.
4. Test tricky cases: dynamic table/column names, `ORDER BY`, `LIKE`, `IN`, `NULL`, multi-tenancy, transactions, and error handling.
5. Evaluate procedure execution privileges, especially with `EXECUTE AS`, `SECURITY DEFINER`, or owner-based rights.
6. Integrate tests into CI to prevent regressions when procedures or drivers change.

## 2. Threat model and trust boundaries

The same value can pass through multiple places before the database executes it:

~~~mermaid
flowchart TD
    A["External input<br/>HTTP, webhook, CSV, queue"] --> B["Parse and validate<br/>type, domain, length"]
    B --> C["Application calls procedure<br/>parameter binding"]
    C --> D["Parameters inside procedure"]
    D --> E{"How does the procedure handle it?"}
    E --> F["Static query<br/>or dynamic SQL + bind"]
    E --> G["Concatenate value into SQL text"]
    F --> H["DB engine receives value and grammar separately"]
    G --> I["DB engine parses SQL text<br/>containing external input"]
    H --> J["Read/write data per privileges"]
    I --> J
    K["DB role / EXECUTE AS / DEFINER"] -.-> J
~~~

Questions to answer during assessment:

- **Who controls the value?** User sending a request, staff importing a file, third-party client, or a value read back from a table?
- **Where does the value go?** Procedure parameter, dynamic SQL statement, object name, filter, `ORDER BY` clause, or search expression?
- **What syntax is server-controlled?** `SELECT/UPDATE/DELETE` verbs, table/column lists, operators, and `AND/OR` grouping.
- **With whose privileges does the procedure run?** Caller, owner, definer, or switched execution context?
- **What controls apply at each point?** Parameter binding, identifier allowlists, table/row permissions, transactions, and resource limits.

A **stored procedure safe from SQL injection** is not automatically **safe from all flaws**. A parameterized procedure can still modify the wrong tenant, skip state checks, execute with excessive privileges, or return too much data. Test suites must distinguish syntactic injection from privilege and business-logic flaws, yet test both because they can combine to increase impact.

### 2.1. Four frequently overlooked surfaces

| Surface | How vulnerabilities arise | Primary defense |
| --- | --- | --- |
| **Call site** | Application constructs `EXEC ...` strings containing external input | `CallableStatement`/driver parameter API |
| **Procedure body** | Concatenates parameters into `@sql` or a dynamic statement | Static queries or dynamic execution with bound values |
| **Dynamic structure** | Takes raw column names, table names, operators, or sort directions | Allowlist mapping; DB-appropriate identifier quoting |
| **Execution context** | Procedure holds read/write rights beyond actor's scope, or is affected by `search_path` | Least privilege, tenant/resource checks, proper invoker/definer setup |

## 3. How to recognize procedures that can introduce injection

### 3.1. A procedure called with parameters can still be vulnerable

The example below uses **Microsoft SQL Server T-SQL** syntax. The snippet is intentionally unsafe to illustrate an architectural flaw and should not be deployed:

~~~sql
-- ANTI-PATTERN: email is concatenated into SQL syntax inside the procedure.
CREATE OR ALTER PROCEDURE dbo.FindCustomersUnsafe
    @TenantId BIGINT,
    @Email NVARCHAR(320)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @sql NVARCHAR(MAX) =
        N'SELECT id, email FROM dbo.Customers WHERE tenant_id = '
        + CONVERT(NVARCHAR(30), @TenantId)
        + N' AND email = '''
        + @Email
        + N'''';

    EXEC(@sql);
END;
~~~

The application might call it as:

~~~java
// Java call uses parameter binding, yet the procedure still concatenates SQL.
try (CallableStatement call =
         connection.prepareCall("{call dbo.FindCustomersUnsafe(?, ?)}")) {
    call.setLong(1, trustedTenantId);
    call.setString(2, emailFromRequest);
    try (ResultSet rows = call.executeQuery()) {
        // ...
    }
}
~~~

The Java call separates values from syntax at the **application layer**, yet the procedure itself uses `@Email` to build **new SQL text**. Therefore, tests verifying only that `CallableStatement` uses `?` are insufficient to prove the whole system safe.

### 3.2. Keywords and code patterns to inspect

During a procedure code review, inspect these areas:

| Platform | What to look for | Questions |
| --- | --- | --- |
| SQL Server | `EXEC(@sql)`, `EXECUTE(@sql)`, `sp_executesql` | Does the statement concatenate raw input into SQL text? Are parameters bound or manually quoted? |
| PostgreSQL PL/pgSQL | `EXECUTE command_string`, `format(...)` | Are values passed via `USING`? Are identifiers allowlisted and `%I`-quoted? |
| MySQL/MariaDB | `PREPARE ... FROM`, `EXECUTE`, `CONCAT` | Where does statement text come from? How does value binding work per API/version? |
| Oracle PL/SQL | `EXECUTE IMMEDIATE`, `DBMS_SQL` | Are bind variables used for values and checks applied to identifiers? |
| All DBMSs | Dynamic table/column, dynamic `ORDER BY`, dynamic procedure name | Who is allowed to decide structure? |
| All DBMSs | Definer/owner privileges, `EXECUTE` grants | Does the procedure hold privileges exceeding the caller's scope? |

The presence of `EXECUTE` does not automatically mean injection exists: dynamic SQL may be a legitimate requirement implemented safely. Identify the **origin of each fragment**, binding mechanisms, execution privileges, and transformations between input and final SQL.

## 4. Designing two-layer tests: call-site and procedure body

A strong testing strategy separates the layers:

**Layer A — calling the procedure from the application.** Verify the driver passes parameters with proper types and positions, without building `CALL/EXEC` commands via f-strings or request-controlled strings. Test data types, bounds, and API error handling.

**Layer B — executing logic inside the database.** Verify the procedure uses static SQL or proper binding for dynamic SQL, controls identifiers, never inadvertently drops tenant/ACL predicates, and never executes out-of-contract statements. These tests must run with **database privileges close to production**, not solely administrator rights in development.

~~~mermaid
flowchart LR
    A["Unit test<br/>validation & call builder"] --> B["Integration test<br/>real procedure on real DB"]
    B --> C["Privilege test<br/>role, tenant, row visibility"]
    C --> D["Regression test<br/>CI & migration"]
    E["Procedure body code review"] -.-> A
    E -.-> B
    F["Audit/log metadata<br/>no data leaks"] -.-> B
~~~

Tests must verify **what must not happen**—for example, a string containing a single quote does not break the query, an email cannot cause the query to return another tenant's data, an out-of-enum column selection is rejected, and an invalid call leaves no side effects.

## 5. SQL Server example: fixing procedures with sp_executesql

### 5.1. Use static queries whenever possible

When filter predicates are fixed, prefer static SQL. In SQL Server:

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindCustomers
    @TenantId BIGINT,
    @Email NVARCHAR(320)
AS
BEGIN
    SET NOCOUNT ON;

    IF @TenantId IS NULL OR @TenantId <= 0
        THROW 50001, 'Invalid tenant', 1;

    IF @Email IS NULL OR LEN(@Email) > 320
        THROW 50002, 'Invalid email', 1;

    SELECT id, email
    FROM dbo.Customers
    WHERE tenant_id = @TenantId
      AND email = @Email;
END;
~~~

Variables `@TenantId` and `@Email` appear in **value positions** of the static SQL statement. The database never constructs a new query string from email content. **Note:** `@TenantId` here only undergoes type/domain checks; trustworthiness of the tenant must still be ensured by the application layer or a dedicated DB authorization mechanism.

### 5.2. Using sp_executesql with value parameters

Sometimes dynamic SQL is needed, such as choosing a sort column between two options. In that case, **dynamic structure** must be server-allowlisted and **values** must be bound to the statement:

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindOrdersSorted
    @TenantId BIGINT,
    @Email NVARCHAR(320) = NULL,
    @SortKey SYSNAME = N'created',
    @MaxRows INT = 50
AS
BEGIN
    SET NOCOUNT ON;

    IF @TenantId IS NULL OR @TenantId <= 0
        THROW 50003, 'Invalid tenant', 1;

    IF @MaxRows IS NULL OR @MaxRows < 1 OR @MaxRows > 100
        THROW 50004, 'Invalid limit', 1;

    -- Do not interpolate @SortKey straight into ORDER BY.
    DECLARE @SortExpression NVARCHAR(128) =
        CASE @SortKey
            WHEN N'created' THEN N'o.created_at'
            WHEN N'amount' THEN N'o.amount_minor'
            ELSE NULL
        END;

    IF @SortExpression IS NULL
        THROW 50005, 'Unsupported sort key', 1;

    DECLARE @sql NVARCHAR(MAX) = N'
        SELECT TOP (@TopN) o.id, o.email, o.amount_minor
        FROM dbo.Orders AS o
        WHERE o.tenant_id = @Tenant
          AND (@FilterEmail IS NULL OR o.email = @FilterEmail)
        ORDER BY ' + @SortExpression + N' DESC, o.id DESC';

    EXEC sys.sp_executesql
        @stmt = @sql,
        @params = N'@TopN int, @Tenant bigint, @FilterEmail nvarchar(320)',
        @TopN = @MaxRows,
        @Tenant = @TenantId,
        @FilterEmail = @Email;
END;
~~~

Points to verify:

1. `@SortExpression` can only be **two syntax literals** defined by procedure code. `@SortKey` comes from the client but is never concatenated directly into SQL.
2. `@MaxRows`, `@TenantId`, and `@Email` are passed via **`sp_executesql` value parameters**.
3. The query enforces a row cap, tenant condition, and deterministic ordering.
4. The procedure does not verify actor permissions via a client-asserted `@TenantId`; authentication/authorization logic remains a separate responsibility.
5. Requests with `@Email = NULL` **intentionally omit the email filter**. This behavior must be documented in the contract, and if the API disallows omitting the filter, `NULL` must be rejected.

**`sp_executesql` does not automatically protect arbitrary SQL text.** Writing `@sql = N'... WHERE email = ''' + @Email + N''''` and calling `sp_executesql @sql` leaves the SQL concatenation flaw intact. `@params` protects only **parameters declared and referenced inside the statement**.

### 5.3. When dynamic identifiers are needed

A value placeholder like `@ColumnName` cannot substitute for a column name in `ORDER BY`. SQL Server provides `QUOTENAME` to produce a syntactically valid **delimited identifier**, yet:

- `QUOTENAME` handles identifier syntax; it **does not decide whether the column may be queried**.
- Users should not arbitrarily select columns holding sensitive data.
- Never use identifier quoting to "handle" values in `WHERE`.
- Column/table names must be selected from an **allowlist** or server-controlled metadata.

For example, a server mapping can choose `created_at` or `amount_minor`, then use a fixed column expression. That is far clearer than taking raw `request.sort`, passing it through `QUOTENAME`, and exposing every column of the table.

## 6. PostgreSQL example: PL/pgSQL EXECUTE ... USING

PostgreSQL distinguishes **static PL/pgSQL SQL statements**, where variables can sit in value positions, from a **dynamic command string** passed to `EXECUTE`. Inside dynamic `EXECUTE`, `USING` binds data at parameter positions `$1`, `$2`...

### 6.1. Static function

This example uses **SECURITY INVOKER**, meaning it runs with caller privileges; do not assume it can view data outside the role's rights:

~~~sql
CREATE OR REPLACE FUNCTION app.find_customer(
    p_tenant_id BIGINT,
    p_email TEXT
)
RETURNS TABLE(customer_id BIGINT, email TEXT)
LANGUAGE plpgsql
SECURITY INVOKER
AS $body$
BEGIN
    RETURN QUERY
    SELECT c.id, c.email
    FROM app.customers AS c
    WHERE c.tenant_id = p_tenant_id
      AND c.email = p_email;
END;
$body$;
~~~

Schema/table names are hard-coded and the email value is compared as data. Still, `p_tenant_id` must come from an appropriately authorized source; `SECURITY INVOKER` does not replace row-level policies or per-user permissions.

### 6.2. Dynamic SQL with USING and identifier allowlist

When dynamically choosing a sort column is unavoidable, use `format('%I', ...)` to place the **identifier** into SQL text and `USING` for **values**:

~~~sql
CREATE OR REPLACE FUNCTION app.find_orders_dynamic(
    p_tenant_id BIGINT,
    p_email TEXT,
    p_sort TEXT
)
RETURNS TABLE(order_id BIGINT, email TEXT)
LANGUAGE plpgsql
SECURITY INVOKER
AS $body$
DECLARE
    v_sort_column TEXT;
BEGIN
    v_sort_column :=
        CASE p_sort
            WHEN 'created' THEN 'created_at'
            WHEN 'email' THEN 'email'
            ELSE NULL
        END;

    IF v_sort_column IS NULL THEN
        RAISE EXCEPTION 'Unsupported sort key';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT o.id, o.email
         FROM app.orders AS o
         WHERE o.tenant_id = $1
           AND ($2::text IS NULL OR o.email = $2)
         ORDER BY o.%I DESC, o.id DESC
         LIMIT 100',
        v_sort_column
    )
    USING p_tenant_id, p_email;
END;
$body$;
~~~

In this pattern:

- `p_sort` is mapped to an **identifier from a fixed set** before entering `format('%I', ...)`.
- `p_tenant_id` and `p_email` enter **`EXECUTE ... USING`**, never concatenated into the command string.
- Table `app.orders` is schema-qualified; the function uses `SECURITY INVOKER`.
- `NULL` in `p_email` intentionally means "do not filter by email"; if business logic requires email, reject `NULL` before the query.

Do not use `format('%s', user_value)` to manually concatenate external text values into SQL expressions. `%I` is for identifiers; `%L` is a PostgreSQL-defined literal representation, yet **`USING` is preferred** for dynamic values whenever appropriate. Consult documentation for your exact PostgreSQL version and the limitations of each dynamic command type.

### 6.3. Protecting search_path and privileged functions

If a function uses `SECURITY DEFINER` (running with owner privileges), also evaluate **`search_path`**, object-creation rights, unqualified function/table names, temporary tables, and objects spoofable in caller-controlled namespaces. A privileged function can be abused even without string-based SQL injection.

Principles to consider:

1. Use `SECURITY DEFINER` only with clear justification and after reviewing the call surface.
2. Restrict owner privileges; never default to superuser.
3. Lock `search_path` solely to trusted schemas, place `pg_temp` appropriately per PostgreSQL recommendations, and schema-qualify critical objects.
4. Never trust namespaces where callers can create functions, operators, types, or tables.
5. Revoke unnecessary public `EXECUTE` grants; grant to exact roles.
6. Test with **real roles** instead of always running as an admin account.

This belongs to privilege and name-resolution risk, **related to but distinct from** SQL injection via dynamic SQL.

## 7. Testing must use appropriate environments and privileges

**Never run injection tests against production databases or real customer data.** A good test suite uses synthetic data and bounds impact even when tests uncover a flaw.

### 7.1. Recommended environment

- **Dedicated test database** or isolated environment built from the application's migrations/schemas.
- **Synthetic fixtures** containing two or more tenants, distinct accounts, and boundary cases.
- **Low-privilege test role** matching the application role; plus an unauthorized role to test access denial.
- **Timeouts and resource caps** in the database/runner to avoid runaway batches.
- **Dangerous extensions/features disabled** unless genuinely required by the application.
- **Snapshots or DB rebuild mechanisms** so tests always start from a known initial state.
- **Observe query shape, row counts, and audit metadata**, avoiding logging raw secrets or PII.

The goal is observing that inputs are treated as data and do not expand privileges, **without needing destructive exploits that drop tables or execute OS commands**.

### 7.2. Transactions and rollback

For queries or updates affecting **only the database**, many tests can run inside a transaction and roll back. However, never treat rollback as an absolute sandbox:

- Sequence/identity counters and certain specific behaviors may not revert like table data.
- Procedures might call networks, send notifications, write files, or use extensions; external side effects do not necessarily roll back.
- Certain DDL/commit/transaction-control behaviors differ across DBMSs.
- Procedures may manage transactions internally in ways that interfere with the test harness.

Therefore, an isolated environment and least privilege remain core requirements. Tests must never send real emails, process payments, or call external services without mocks/sandboxes.

## 8. Building test data that distinguishes right from wrong

A minimal fixture should contain:

| Row | Tenant | Email | Characteristic |
| --- | --- | --- | --- |
| A | 10 | `normal@example.test` | Ordinary case |
| B | 10 | `O'Brien@example.test` | Valid string containing a single quote |
| C | 10 | `unicode.nguyễn@example.test` | Unicode text if schema supports it |
| D | 20 | `normal@example.test` | Same email, different tenant |
| E | 20 | `other@example.test` | Different tenant, data must not leak |
| F | 10 | `' OR '1'='1` | Syntax-simulating test string, purely a text value |

Row F is **harmless synthetic data inside the test DB**, used to determine whether the procedure searches strictly for **one value** or interprets it as a condition. No destructive payloads are needed for testing.

Preconditions to hold fixed:

- The procedure is called by a role holding `EXECUTE` per contract.
- When the application supplies tenant ID, that ID must be verified via an authenticated context; if testing purely at the DB level, document that assumption clearly.
- At least one record exists in another tenant to catch missing scope predicates.
- Tests check **record IDs and counts**, not merely that the query ran without error.
- For `UPDATE`/`DELETE` tasks, include test variants confirming **unauthorized records remain unchanged**.

## 9. Test case 1: values containing quotes remain data

Input `O'Brien@example.test` is an important **positive test**: a valid email address under application policy may contain a single quote in the local-part in certain contexts. On some email forms, syntax rules may differ; if the system rejects such emails, choose a free-text field like full name. The key is testing a **contract-valid value containing SQL-meaningful characters**.

### 9.1. Expectations

- The procedure returns exact row B when called for tenant 10.
- No parser error occurs due to the quote altering SQL text.
- No quotes are stripped or doubled inside the **stored value** outside valid data rules.
- Calling tenant 20 with the same email never returns tenant 10's row.

### 9.2. T-SQL test example with rollback

Assuming `dbo.FindCustomers` is deployed and test fixtures exist:

~~~sql
BEGIN TRANSACTION;

DECLARE @Email NVARCHAR(320) = N'O''Brien@example.test';

-- Result must belong to tenant 10 and match @Email exactly.
EXEC dbo.FindCustomers
    @TenantId = 10,
    @Email = @Email;

-- Test framework should verify actual row count, IDs, and tenant.
ROLLBACK TRANSACTION;
~~~

Writing `N'O''Brien...'` is how a **T-SQL literal is expressed inside a test script**. It is not a substitute for parameter binding in application code. In real applications, `@Email` must be passed via the driver/parameter API, and the procedure must never concatenate it into dynamic SQL.

## 10. Test case 2: SQL-syntax-like strings do not alter query structure

With a synthetic text string such as:

~~~text
' OR '1'='1
~~~

the test must verify that the procedure treats the entire string as **a single comparison value**, never turning the `WHERE` clause into another expression.

### Expectations

- If the fixture has no matching string, the procedure returns **0 rows**.
- If the fixture has one matching row, it returns **only that row** in the right tenant.
- No records from other tenants appear.
- No actions outside the defined operation type occur (e.g., a search endpoint never modifies data).
- The SQL structure emitted by the procedure stays identical for the same filter combination.

Tests do not need dangerous destructive strings; special values alone suffice to distinguish **binding** from **syntax concatenation** in most cases.

### Why isn't this test alone enough?

A procedure might defend the email parameter yet expose a flaw in `ORDER BY`, table names, other filter conditions, or SQL built in an error-handling branch. Therefore, inspect **every parameter and every dynamic SQL path**, not just one test string.

## 11. Test case 3: dynamic identifiers and ORDER BY

A stored procedure often takes `@SortField` or `p_sort`. If the procedure concatenates the parameter directly as a column name or sort direction, binding **`WHERE` values** does not protect that spot.

### 11.1. Expectation matrix

| Sort input | Expected behavior |
| --- | --- |
| `created` | Sorts by the allowlisted timestamp column |
| `amount` | Sorts by the allowlisted amount column |
| `email`, if contract permits | Sorts by the permitted email column |
| Undeclared column name | Reject; never use raw identifier |
| String with SQL-syntax-like chars | Reject; never alter statement |
| `NULL`, empty string | Pick default or reject per explicit contract |
| Extremely long value | Reject before building SQL; `SYSNAME` limits alone do not enforce authorization |

### 11.2. Avoid concluding "QUOTENAME makes it done"

`QUOTENAME` (SQL Server) and `format('%I', ...)` (PostgreSQL) **represent identifiers syntactically validly**, yet if clients can pick any real column name, the app can still leak sensitive data or generate expensive queries. Tests must confirm **only allowlisted identifiers produce queries**.

Likewise, a value placeholder cannot stand in for a **column name** or `DESC` keyword. If a developer writes `ORDER BY @SortField` where an identifier is required, the DB typically treats it as a value expression or errors out rather than interpolating an identifier.

## 12. Test case 4: NULL, lists, and patterns

When a procedure has optional filters, tests must check value **semantics**, not only injection.

### 12.1. NULL and optional fields

A procedure accepting `@Email = NULL` may be defined to mean "do not filter by email." With logic:

~~~sql
WHERE tenant_id = @TenantId
  AND (@Email IS NULL OR email = @Email)
~~~

this is intentional if the API supports skipping the filter. If the API **requires** email, the procedure must reject `NULL` to avoid unexpectedly returning many rows.

In SQL, `column = NULL` generally fails to match null values; use `IS NULL` or a dialect null-safe operator. Tests should distinguish:

- Omitting the filter.
- Passing `NULL`.
- Passing an empty string `""`.
- Passing a valid non-existent value.
- Passing boolean/number where string is expected (if driver allows coercion).

### 12.2. IN and collections

If a procedure needs a list of IDs:

- Avoid accepting a **CSV string** and concatenating it verbatim into `IN (...)`.
- Prefer table-valued parameters, array parameters, or DB-supported binding mechanisms.
- Define whether an empty list returns 0 results or an error; never silently drop the predicate and broaden results.
- Cap element count and validate each ID's type.
- For SQL Server TVPs or PostgreSQL arrays, read docs on types, nulls, and resource limits.

### 12.3. LIKE and wildcards

Binding a string as a `LIKE` pattern prevents SQL-grammar injection, yet `%` and `_` still act as **wildcards** in the pattern. If the app intends a **literal search**, escape wildcards per DB dialect and declare an appropriate `ESCAPE` character.

For example, tests should confirm a search term containing `%` does not accidentally match every string when the contract expects a literal percent sign. This tests **pattern semantics**; do not confuse it with pure SQL injection.

## 13. Test case 5: tenant and AND/OR conditions

A procedure can parameterize all values yet still access the wrong scope due to predicate grouping:

~~~sql
-- Logically wrong scope if all results must stay within the same tenant.
WHERE tenant_id = @TenantId AND status = @Status
   OR owner_user_id = @OwnerId;
~~~

SQL operator precedence usually makes the above equivalent to:

~~~sql
WHERE (tenant_id = @TenantId AND status = @Status)
   OR owner_user_id = @OwnerId;
~~~

If `owner_user_id` matches in another tenant, the procedure can return unauthorized data. Fix per contract, e.g.:

~~~sql
WHERE tenant_id = @TenantId
  AND (status = @Status OR owner_user_id = @OwnerId);
~~~

**Integration tests** should include at least two tenants and matching `owner_user_id` or email pairs, then verify results never cross boundaries. Also verify the actor is authorized to view records within their own tenant; a tenant filter is not the entire authorization model.

### 13.1. Transactions and state checks may be needed

For order-updating procedures, merely binding `@OrderId` does not stop modifying another tenant's order or an invalid state. Tests must confirm atomic update conditions—for instance, transitioning only from `pending` to `paid` for the right tenant and order, and confirming repeated calls do not create duplicate side effects violating business rules.

This checks **business invariants and authorization**, complementing syntactic injection testing.

## 14. Test case 6: execution privileges and privilege escalation

Procedures can run with higher privileges than the caller. Therefore, tests must examine both **privileges on the procedure** and **privileges on objects accessed by the procedure**.

### 14.1. Models to distinguish

| DBMS / mechanism | General meaning | What to test |
| --- | --- | --- |
| SQL Server `EXECUTE AS` | Module can execute under a specified execution context | Context privileges, caller authentication, and access scope |
| SQL Server ownership chaining/module signing | Object permissions depend on ownership and configuration | Does it create an overly broad access path? |
| PostgreSQL `SECURITY INVOKER` | Function uses caller's privileges | Does the real role hold exact least privilege? |
| PostgreSQL `SECURITY DEFINER` | Function executes under owner's privileges | Does owner hold excessive rights; is `search_path` safe? |
| MySQL `SQL SECURITY DEFINER/INVOKER` | Routine can run under definer/invoker rights | Grants, definer account, and table access scope |
| Oracle definer/invoker rights | Mode determining PL/SQL execution privileges | Dynamic SQL, role behavior, and accessed objects |

Never assume granting `EXECUTE` on a procedure guarantees users receive only authorized rows. The procedure must **enforce policy itself** or rely on database authorization verified under the exact execution context.

### 14.2. Minimal test cases

- Permitted role can call the procedure on a valid resource.
- Unpermitted role is denied.
- Low-privilege role cannot swap parameters to retrieve another tenant's records.
- Dynamic SQL does not expand privileges beyond business scope.
- The procedure cannot be affected by spoofed schemas/functions/tables in caller-controlled namespaces.
- When `SECURITY DEFINER` is used, `search_path`, owner, and object-creation rights in relevant schemas are all tested.

**Note:** syntactic injection and privilege escalation are two separate classes; a procedure can have a privilege escalation bug without needing SQL-syntax input strings.

## 15. Writing automated tests against a real database

String-only unit tests can catch SQL concatenation in code, yet **do not replace integration tests against a real DB/dialect**. Below is how to organize tests using Python and PostgreSQL with isolated test data.

### 15.1. Illustrative pytest/Psycopg skeleton

Assume the application deployed `app.find_customer(p_tenant_id, p_email)` with fixtures containing tenants 10/20 in a **dedicated test database**. `TEST_DSN` must point to a test environment, **never** a production DSN.

~~~python
import os
import psycopg
import pytest

TEST_DSN = os.environ["TEST_DATABASE_DSN"]

def lookup(conn, tenant_id, email):
    rows = conn.execute(
        """
        SELECT customer_id, email
        FROM app.find_customer(%s, %s)
        """,
        (tenant_id, email),
    ).fetchall()
    return rows

@pytest.fixture
def db():
    conn = psycopg.connect(TEST_DSN)
    try:
        yield conn
    finally:
        # Revert table changes in the current transaction;
        # do not use rollback as a substitute for an isolated environment.
        conn.rollback()
        conn.close()

def test_quote_is_literal(db):
    rows = lookup(db, 10, "O'Brien@example.test")
    assert len(rows) == 1
    assert rows[0][1] == "O'Brien@example.test"

def test_sql_like_text_does_not_expand_results(db):
    value = "' OR '1'='1"
    rows = lookup(db, 10, value)
    assert all(row[1] == value for row in rows)

def test_other_tenant_not_visible(db):
    rows = lookup(db, 20, "O'Brien@example.test")
    assert rows == []
~~~

The example uses `%s` per Psycopg and passes values separately in a tuple. Tests assume fixed fixtures; if fixtures lack the expected addresses, add setup steps beforehand. In CI, run **migrations + seed test fixtures** on a freshly provisioned DB for the test suite.

For procedures modifying data or calling external systems, mock external side effects or run inside a true sandbox. Rolling back a database connection does not guarantee external effects are undone.

### 15.2. Do not check only "no exception thrown"

A test like:

~~~python
def test_procedure_returns_success(db):
    lookup(db, 10, "normal@example.test")
~~~

only confirms execution completed without error, not that injection is prevented. Tests need **assertions on ID lists, row counts, tenants, and data state**. A procedure dumping the entire table without throwing an exception is still a severe bug.

### 15.3. Separating tests by evidence type

| Test type | What it verifies best | What it cannot prove alone |
| --- | --- | --- |
| Caller unit test | Proper driver API and validation usage | Procedure internals do not concatenate SQL |
| Static procedure review | Origins of dynamic fragments and execute APIs | Actual DB behavior, real privileges |
| Integration test | Query/update outcomes, dialect, and binding | Untested branches/roles |
| Privilege test | Grants, execution context, multi-tenant access | Every SQL grammar edge case |
| Property-based/fuzz test | Many strings and edge cases | Full business logic without an oracle |
| Logging/DB audit | Executed SQL, errors, role, and timing | Safety guaranteed by a single log line |

## 16. Controlled fuzzing and property-based tests

When input fields are numerous, data generators can verify procedure **invariants** instead of relying on a static payload list.

### 16.1. Value classes to generate

- Short/empty/long strings within contract bounds.
- Single/double quotes, backslashes, whitespace, newlines if permitted by the field.
- Vietnamese text, Unicode combining characters, encoding-boundary characters.
- Strings containing SQL-keyword-like text that must be treated as **literals**.
- `NULL`, empty lists, nonexistent IDs, numeric boundary values.
- Out-of-enum `sort` selections, search expressions with `LIKE` wildcards.
- Type-mismatched data if the API accepts JSON before calling the procedure.

Check each value against an **oracle**: if valid input matches no record, result must be empty; if it matches a known fixture, only the exact ID returns; when rejected, data remains unchanged.

### 16.2. Key invariants

1. **Data stays data:** varying values while keeping filter structure must not alter SQL grammar.
2. **Tenant isolation:** results always belong to tenants the actor is authorized to query.
3. **No unintended writes:** read-only procedures never modify tables.
4. **Allowed dynamic structure only:** out-of-allowlist identifiers/operators are rejected.
5. **Bounded work:** oversized inputs or filters never create unbounded queries.
6. **Error safety:** errors never return stack traces, SQL statements with secrets, or sensitive details to callers.
7. **Stable semantics:** handling of `NULL`, empty lists, patterns, and timezones follows an explicit contract.

If a value fails a test, store a **minimal reproducer** in the test suite using synthetic data. Never record raw malicious customer payloads in tickets or logs.

## 17. Observing dynamic SQL and logs during testing

To investigate a stored procedure bug, inspect query text, masked/synthetic bind values, execution time, affected row counts, and roles. Yet logs do not replace testing:

- Some tools display SQL rendered with literals for debugging; that does not necessarily reflect the wire execution protocol.
- Dynamic SQL may exist only on a rare branch missed by happy-path tests.
- Procedures can call other procedures, functions, or triggers; trace the **full execution chain**, not just the first procedure name.
- Bind logging can expose emails, tokens, PII, or tenant secrets.
- SQL syntax inside logs is untrusted data when displayed on dashboards, needing proper encoding to prevent stored XSS.

Prefer logging **query ID, operation name, trace ID, duration, row count, error code, and role** in production; enable bind `TRACE` only temporarily with synthetic data in test environments. Use DB-appropriate SQL tracing/monitoring tools while knowing whether they reflect **raw SQL text, parameterized plans, or display-formatted queries**.

## 18. When do procedure tests still fail to prove safety?

Even when all injection tests pass, assess these risks:

| Risk | Why injection tests are insufficient | Other defense layer |
| --- | --- | --- |
| Wrong-tenant read | Static SQL may omit `tenant_id` | Authorization/RLS and multi-tenant tests |
| IDOR/BOLA | Valid ID not owned by actor | Object-level authorization checks |
| Privileged routine | Definer/owner holds broad privileges | Least privilege, grants, secure `search_path` |
| External DB side effects | Rollback does not undo email, network, file | Mocks/sandboxes and action approvals |
| Race condition | Check-then-update across transactions | Atomic updates, locking/transactions as needed |
| Dashboard XSS | Safely read DB data still contains HTML | Output encoding/safe DOM APIs |
| OS command via extension | SQL routine invokes external program or privileged extension | Disable unnecessary features, restrict DB privileges |
| Prompt injection | Text from procedure results passed to AI | Provenance, tool ACLs, action checks |
| Resource abuse | Syntactically safe query scans huge table | Indexes, rate limits, timeouts, row caps |

The module's overarching injection-prevention rule still holds: **each sink has its own data/syntax boundary**. SQL parameterization does not protect outputs sent into HTML, shells, templates, or LLMs/agents.

## 19. Common misconceptions

**"Calling a stored procedure prevents SQL injection."** No. Procedures can contain dynamic SQL built from input. Inspect both the call and the body.

**"We used `sp_executesql`, so it is safe."** Only safe for **properly bound values**; if `@stmt` is concatenated from raw user input, the bug remains.

**"Manual quote escaping is enough."** Homegrown escaping depends heavily on dialect, encoding, and context; use parameter binding. For dynamic identifiers, use allowlists and proper quoting APIs.

**"Testing one email with a single quote passed, so we're done."** Test every dynamic SQL branch, identifier, `LIKE`, `IN`, `NULL`, tenant, and privileged procedure context.

**"The procedure ran under admin in tests, so production is fine."** Roles, owners, and execution contexts may differ; tests must mirror production and include negative tests for unauthorized roles.

**"Having a tenant ID parameter means authorization is enforced."** A client-asserted tenant ID does not prove permission. The procedure or application layer must bind the actor to their truly authorized tenants.

**"Rollback makes every test harmless."** External DB side effects, privilege configurations, sequences, and special transaction mechanics can outlive rollbacks.

**"No SQL error means no injection."** A semantically altered query can return wrong results without throwing an exception. Verify exact outputs and side effects.

**"Data already in the database can be concatenated into dynamic SQL."** Stored data may be controlled by external actors, causing **second-order injection** when used as a command string in later processing.

## 20. Checklist when reviewing procedure injection tests

1. **Exact DB/version:** SQL Server, PostgreSQL, MySQL/MariaDB, or Oracle; which dynamic SQL APIs are used?
2. **Data map:** where does every procedure parameter originate, what transformations does it undergo, and where does it enter SQL text?
3. **Call site:** does the application use `CallableStatement`/driver parameter APIs rather than concatenating `CALL/EXEC`?
4. **Procedure body:** are there `EXEC(@sql)`, `EXECUTE`, `PREPARE`, `EXECUTE IMMEDIATE`, or concatenations taking external input?
5. **Parameterization:** does dynamic SQL bind values with proper types and scope?
6. **Identifiers/operators:** are columns, tables, directions, and operators allowlisted and quoted with context-appropriate APIs?
7. **Validation:** are types, limits, enums, `NULL`, empty lists, wildcards, date/time, and ranges specified?
8. **Privileges:** are actor/tenant authenticated, procedure checks adequate, and grants and definer/invoker contexts accurate?
9. **Test oracle:** do tests assert exact row IDs, row counts, side effects, and tenants instead of merely "no errors"?
10. **Negative tests:** are insufficient roles, out-of-enum identifiers, wrong types, cross-tenant access, and special inputs tested?
11. **Isolation:** are dedicated test DBs, synthetic data, timeouts, low-privilege roles, and mocked/sandboxed external calls used?
12. **Observability:** could logs leak PII/secrets; is there enough metadata and correlation to investigate without logging unnecessary raw values?
13. **CI/migrations:** do tests run after changes to procedures, schemas, ORMs/drivers, and deployment permissions?
14. **Second-order:** could values read from DBs/queues/webhooks be concatenated into dynamic procedures at a later stage?
15. **Defense in depth:** have database roles, indexes/timeouts, output encoding, and tool/agent permissions at downstream sinks been evaluated?

## 21. Applied exercises

### Exercise 1 — Two parameter boundaries

An application calls `dbo.FindCustomersUnsafe` via `CallableStatement` passing email as a string parameter. The procedure then concatenates the email into `@sql` and calls `EXEC(@sql)`.

**Task:** identify which boundary is safe and which is not; explain why **fixing only Java code** is insufficient and propose converting to static SQL or `sp_executesql` with value binding.

### Exercise 2 — Comparing special data

You have a fixture `O'Brien@example.test`, a string resembling a SQL condition, and a record with the same email in another tenant.

**Task:** write three assertions on **exact row count, exact email, and no cross-tenant leak**. Explain why testing only that the procedure runs without exceptions is insufficient.

### Exercise 3 — Dynamic sort

A procedure receives `sort_by`, passes it through `QUOTENAME`, and puts it straight into `ORDER BY`. The application has columns containing unpublished internal data.

**Task:** explain why quoting identifiers **does not replace authorization**, design a `created`/`amount` enum, and test out-of-enum inputs.

### Exercise 4 — SECURITY DEFINER

A PostgreSQL function runs with `SECURITY DEFINER` to access restricted tables. It contains no dynamic SQL yet uses multiple unqualified object names.

**Task:** list at least three points to review regarding `search_path`, trusted schemas, owner privileges, and `EXECUTE` grants. Distinguish privilege-context flaws from SQL-text injection.

### Exercise 5 — Regression tests in CI

A schema change adds a `min_total` filter and an `OR` branch for advanced search.

**Task:** propose tests verifying parameter binding, parenthesis logic, tenant authorization, wrong-type data, and resource limits. Describe how to run tests in a reproducible environment without touching production.

## 22. Summary

**Testing procedure injection** is not about finding one "dangerous" string and checking whether the database throws an error. The goal is proving **the entire path from input to SQL engine** preserves the boundary between data and syntax: the application binds parameters when calling procedures; procedures use static queries or dynamic SQL with binding; dynamic structural components are chosen via allowlists and context-appropriate quoting APIs.

The test suite must verify **actual results, side effects, role privileges, and tenants** on an isolated database. Quoted values, Unicode, syntax-like data, `NULL`, `IN`, `LIKE`, and dynamic sorting are useful test cases, yet are effective only alongside explicit assertions and code review. When procedures run with higher privileges than callers, pay special attention to `EXECUTE AS`, `SECURITY DEFINER`, and name resolution. Finally, a safe SQL query can still pass untrusted data into HTML, OS commands, or AI agents, where separate context-specific defenses are required.
