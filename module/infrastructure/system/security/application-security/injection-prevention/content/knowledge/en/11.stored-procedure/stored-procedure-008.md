# Never trust stored procedures to be automatically safe against injection

## 1. Learning objectives

After this lesson, learners can:

1. Explain why calling a **stored procedure** with parameters does not mean every SQL statement inside the procedure is parameterized.
2. Distinguish three boundaries: the application calling the procedure, the procedure building SQL statements, and the database executing under a specific identity/privilege set.
3. Recognize dangerous patterns where a procedure uses `EXEC`, `EXECUTE`, `PREPARE`, or an equivalent dynamic SQL mechanism to concatenate untrusted values into syntax.
4. Use safe value-passing mechanisms in SQL Server (`sp_executesql`) and PostgreSQL PL/pgSQL (`EXECUTE ... USING`), and choose column names, tables, and sort directions via allowlists.
5. Evaluate the impact of `EXECUTE AS`, `SECURITY DEFINER`, table privileges, object resolution, and related ORM, trigger, or job behavior.
6. Design test cases proving a procedure does not alter SQL structure based on user data and does not exceed granted access privileges.

This lesson belongs to the **Stored procedure** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax, covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; defenses include parameterization, output encoding, testing, and context-aware protection. The direct topic of this lesson is **Never trust procedures to be automatically safe**.

## 1. What is a stored procedure and the common misconception

A stored procedure is a program containing data-processing logic, defined in a database management system and invoked from applications or other components. A procedure can accept parameters, run one or more queries, perform updates, call other procedures, use transactions, and sometimes construct dynamic SQL.

For example, an order-management application might call:

~~~sql
-- Conceptual example of a procedure API:
CALL find_orders_by_status(42, 'paid');
~~~

Exact invocation syntax differs across PostgreSQL, MySQL, SQL Server, Oracle, and driver APIs. What matters is not the keyword `CALL`, `EXEC`, or `execute`, but **how values are handled at every tier**.

A common misconception:

> "Just put queries inside stored procedures and call them with parameters from the app, and SQL injection is gone."

That claim is **false**. A procedure using static SQL with properly referenced variables/parameters can be safe at that query's injection boundary. However, if the procedure **concatenates parameters into a SQL string and executes it dynamically**, data enters SQL syntax again. Moreover, a procedure running with elevated privileges can amplify the impact of a flaw.

### Two code patterns with different security outcomes

~~~text
Pattern A: relatively safe with respect to SQL structure
  App --bind--> procedure(name)
  Procedure --value--> SELECT ... WHERE username = name

Pattern B: vulnerable to injection
  App --bind--> procedure(name)
  Procedure --concat--> "SELECT ... WHERE username = '" + name + "'"
  Database --parse--> newly constructed SQL text
~~~

In Pattern B, binding at the call **does not automatically become binding in the SQL constructed afterward**. That is the single most important boundary in this lesson.

## 2. Three boundaries to inspect

~~~mermaid
flowchart TD
    A["HTTP / form / API / job"] --> B{"Call stored procedure"}
    B -->|Bind values| C["Procedure parameters"]
    B -->|Concatenate CALL string| X["Injection right at application layer"]
    C --> D{"Logic inside procedure"}
    D -->|Static SQL, variables as values| E["Query with fixed structure"]
    D -->|Concatenate data into SQL text| F["Dynamic SQL with injection risk"]
    D -->|Dynamic SQL with bind + allowlist| G["Controlled dynamic SQL"]
    E --> H{"Execution context and privileges"}
    F --> H
    G --> H
    H --> I["Tables, data, and actual impact"]
~~~

Three corresponding review questions:

1. **At the call site:** Does `CallableStatement`, `SqlCommand`, the ORM, or the DB client bind values, or is the application concatenating data into a `CALL`/`EXEC` command string?
2. **Inside the procedure:** Are parameters used directly in static SQL, or inserted into dynamic SQL? If dynamic SQL exists, which parts are bound and which parts are structural?
3. **At execution:** Does the SQL run under caller privileges, definer privileges, or another execution context? Does the SQL preserve tenant, owner, and soft-delete predicates?

A procedure can be safe against injection yet still have broken **authorization**. Conversely, a SQL statement with complete tenant predicates yet unsafe string concatenation still carries injection risk.

## 3. Distinguishing static SQL and dynamic SQL

### Static SQL

Static SQL consists of statements whose structure is fixed in the procedure definition. Parameters or variables are used in **value positions** of expressions, never building new SQL from strings.

SQL Server example:

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindOrdersByStatus
    @TenantId bigint,
    @Status nvarchar(20)
AS
BEGIN
    SET NOCOUNT ON;

    SELECT o.id, o.status, o.created_at
    FROM dbo.Orders AS o
    WHERE o.tenant_id = @TenantId
      AND o.status = @Status
    ORDER BY o.created_at DESC, o.id ASC;
END;
~~~

In this example, `@Status` is treated by T-SQL as an expression value. `@Status` is never concatenated into SQL syntax. Even so, the procedure still needs access constraints: who has `EXECUTE`, who may view which tenant's orders, whether inputs match the schema, and whether the table contains sensitive fields.

### Dynamic SQL

Dynamic SQL is a query built at runtime, typically as a string passed to the SQL engine for parsing. It can be necessary when table names, columns, or structural clauses genuinely vary by feature. **Dynamic SQL does not automatically mean injection**, yet how data is placed into it is a common source of vulnerabilities.

~~~sql
-- SQL Server: dangerous example, for review recognition only.
CREATE OR ALTER PROCEDURE dbo.FindUserUnsafe
    @Username nvarchar(100)
AS
BEGIN
    DECLARE @sql nvarchar(max);

    SET @sql =
        N'SELECT id, username FROM dbo.Users WHERE username = N''' +
        @Username + N'''';

    EXEC (@sql);
END;
~~~

Although `@Username` is already a procedure parameter, after string concatenation its value becomes part of new SQL text. When `EXEC (@sql)` runs, the SQL parser parses the **newly built statement**, no longer knowing which portion originated as caller-supplied data.

Do not assume inputs must be malicious to break things: a name containing a single quote already breaks query syntax. Strings resembling SQL expressions can also distort predicates or results depending on privileges and environment.

## 4. Calling procedures from the application: binding is still required

Even when the procedure body is static SQL, the application can still introduce injection by concatenating values directly into the call statement.

~~~java
// WRONG: concatenating userName into a CALL/EXEC string.
String sql =
    "EXEC dbo.FindUserByName @Username = N'" + userName + "'";
statement.execute(sql);
~~~

A better approach with JDBC is the `CallableStatement` API:

~~~java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;

public void listOrders(
        Connection connection,
        long authenticatedTenantId,
        String status) throws Exception {

    try (CallableStatement stmt =
             connection.prepareCall("{call dbo.FindOrdersByStatus(?, ?)}")) {

        stmt.setLong(1, authenticatedTenantId);
        stmt.setString(2, status);

        try (ResultSet rs = stmt.executeQuery()) {
            while (rs.next()) {
                long id = rs.getLong("id");
                // Process row per business logic.
            }
        }
    }
}
~~~

This illustrates JDBC with a procedure returning a single result set; handling result sets, output parameters, transactions, and call syntax can vary by driver. Even when the outer API binds properly, **you must still review the statements inside** `FindOrdersByStatus`. Do not take `authenticatedTenantId` from a hidden request field; verify it from the authentication context.

Similarly, `EntityManager.createStoredProcedureQuery` or an ORM's procedure API only guarantees what its provider documentation states about passing parameters. It does not "sanitize" dynamic SQL built internally by the procedure in the database.

## 5. SQL Server: sp_executesql is not automatically safe if misused

`sp_executesql` executes a dynamic T-SQL statement and declares its parameters. Calling `sp_executesql` alone is insufficient if input variables have already been interpolated directly into `@stmt`.

### Still dangerous: concatenating values before calling sp_executesql

~~~sql
-- WRONG: @Username has already been interpolated into @stmt.
DECLARE @sql nvarchar(max) =
    N'SELECT id FROM dbo.Users WHERE username = N''' +
    @Username + N'''';

EXEC sys.sp_executesql @sql;
~~~

The interpreter still receives SQL text whose structure user data can alter.

### Right: put placeholders in dynamic SQL and bind values

~~~sql
-- Inside the procedure, @TenantId and @Username are input parameters.
DECLARE @sql nvarchar(max) =
    N'SELECT id, username ' +
    N'FROM dbo.Users ' +
    N'WHERE tenant_id = @pTenantId AND username = @pUsername';

EXEC sys.sp_executesql
    @stmt = @sql,
    @params = N'@pTenantId bigint, @pUsername nvarchar(100)',
    @pTenantId = @TenantId,
    @pUsername = @Username;
~~~

There are **two sets of variables to distinguish** here:

| Variable | Role |
|---|---|
| `@TenantId`, `@Username` | Parameters or variables existing in the outer procedure |
| `@pTenantId`, `@pUsername` | Placeholders/parameters declared for the **dynamic SQL statement** |
| `@sql` | SQL string containing the query template; never concatenated with user values |

Binding works only when values are passed through the parameter declaration/arguments of `sp_executesql` and the SQL text references those matching placeholders.

**Not every SQL element can be bound.** Column names in `ORDER BY`, table names, `JOIN` parts, and keywords `ASC`/`DESC` are structural; they must be chosen from allowlists or fixed query templates, never taken verbatim from requests.

## 6. Dynamic ORDER BY in procedures: allowlist structure, bind values

Suppose a report allows sorting orders by creation time or total amount. Never do:

~~~sql
-- WRONG: @SortBy is an untrusted string placed into syntax.
SET @sql = N'SELECT id, total FROM dbo.Orders ORDER BY ' + @SortBy;
EXEC (@sql);
~~~

Instead, map **business keys** to code-defined SQL fragments:

~~~sql
CREATE OR ALTER PROCEDURE dbo.SearchOrders
    @TenantId bigint,
    @Status nvarchar(20),
    @SortKey nvarchar(20),
    @Direction nvarchar(4)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @SortColumn nvarchar(50) =
        CASE @SortKey
            WHEN N'newest' THEN N'o.created_at'
            WHEN N'amount' THEN N'o.total'
            ELSE NULL
        END;

    DECLARE @SortDirection nvarchar(4) =
        CASE @Direction
            WHEN N'asc' THEN N'ASC'
            WHEN N'desc' THEN N'DESC'
            ELSE NULL
        END;

    IF @SortColumn IS NULL OR @SortDirection IS NULL
        THROW 50001, N'Unsupported sort option', 1;

    -- Concatenate only two code-selected constants, never direct input.
    DECLARE @sql nvarchar(max) =
        N'SELECT o.id, o.total, o.created_at ' +
        N'FROM dbo.Orders AS o ' +
        N'WHERE o.tenant_id = @pTenantId ' +
        N'AND o.status = @pStatus ' +
        N'ORDER BY ' + @SortColumn + N' ' + @SortDirection +
        N', o.id ASC';

    EXEC sys.sp_executesql
        @stmt = @sql,
        @params = N'@pTenantId bigint, @pStatus nvarchar(20)',
        @pTenantId = @TenantId,
        @pStatus = @Status;
END;
~~~

In this design:

1. Callers can choose only `newest` or `amount`, `asc` or `desc`.
2. Columns and sort directions are strings **hard-coded inside the procedure**.
3. `@TenantId` and `@Status` remain **bound values inside the dynamic SQL**.
4. `o.id ASC` is a tie-breaker key for deterministic ordering when rows share equal sort values in the same data snapshot.
5. Even a schema-valid sort key may still require authorization checks: do not allow sorting by sensitive internal fields just because they exist.

If the system supports multiple sort fields, each element in the list must pass schema validation, field-count limits, deduplication, and code-side mapping. Never accept an `@OrderByClause` parameter containing arbitrary SQL.

## 7. PostgreSQL PL/pgSQL: EXECUTE ... USING

In PostgreSQL, a PL/pgSQL function can use `EXECUTE` to run dynamically constructed SQL. Building SQL by concatenating values into strings creates injection risks just like in SQL Server.

### Wrong pattern

~~~sql
-- Inside a PL/pgSQL function, p_username is input.
-- WRONG: value is placed into SQL syntax via concatenation.
EXECUTE
    'SELECT id FROM app.users WHERE username = ''' ||
    p_username || '''';
~~~

### Right pattern when only values vary

~~~sql
-- Dynamic SQL keeps $1, $2 placeholders.
RETURN QUERY EXECUTE
    'SELECT u.id FROM app.users AS u ' ||
    'WHERE u.tenant_id = $1 AND u.username = $2'
USING p_tenant_id, p_username;
~~~

`USING` passes **values** into placeholders `$1` and `$2` of dynamic SQL in PL/pgSQL. No manual quote escaping is needed, and names containing single quotes never become SQL fragments.

### When choosing column names is unavoidable

PostgreSQL provides `format('%I', identifier)` to quote an **identifier** in a dynamic SQL string. However, proper quoting does not mean any user-proposed column is permitted: it must still come from an allowlist.

~~~sql
CREATE OR REPLACE FUNCTION app.search_orders(
    p_tenant_id bigint,
    p_status text,
    p_sort_key text
)
RETURNS TABLE (order_id bigint, total numeric)
LANGUAGE plpgsql
SECURITY INVOKER
AS $fn$
DECLARE
    sort_column text;
BEGIN
    sort_column := CASE p_sort_key
        WHEN 'newest' THEN 'created_at'
        WHEN 'amount' THEN 'total'
        ELSE NULL
    END;

    IF sort_column IS NULL THEN
        RAISE EXCEPTION 'Unsupported sort option';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT o.id, o.total
         FROM app.orders AS o
         WHERE o.tenant_id = $1
           AND o.status = $2
         ORDER BY o.%I DESC, o.id ASC',
        sort_column
    )
    USING p_tenant_id, p_status;
END;
$fn$;
~~~

Points to observe:

- `format(..., sort_column)` inserts only an identifier **chosen by the server from an allowlist**. `%I` quotes the identifier.
- `$1`, `$2` appear in the dynamic SQL text; `USING` supplies the values.
- `SECURITY INVOKER` preserves execution under caller privileges, though real schema and table permissions still must be designed.
- The code assumes column types `id bigint` and `total numeric` match the return types. In real projects, verify types, collations, and execution plans.

Do not mechanically apply PL/pgSQL's `EXECUTE ... USING` syntax to SQL Server or MySQL; each DBMS has its own APIs and limits.

## 8. Other DBMSs: same principles, different syntax

### MySQL

In MySQL, stored procedures can use static SQL with `IN` parameters:

~~~sql
DELIMITER //

CREATE PROCEDURE get_orders_by_status(
    IN p_tenant_id BIGINT,
    IN p_status VARCHAR(20)
)
BEGIN
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = p_tenant_id
      AND status = p_status
    ORDER BY created_at DESC, id ASC;
END //

DELIMITER ;
~~~

`DELIMITER` is a directive commonly used in the `mysql` client when entering a procedure definition; it is not SQL syntax stored by the server as routine content. The `SELECT` here does not construct SQL text from strings, so `p_status` is never placed in a syntax position.

MySQL also supports `PREPARE`/`EXECUTE` for dynamic SQL, with its own variable/placeholder syntax and rules. If a procedure must use that approach, ensure every **value** is passed via a supported binding mechanism; table/column names must go through allowlists and context-appropriate identifier escaping. Never infer MySQL syntax from PostgreSQL or SQL Server binding rules.

### Oracle

In Oracle PL/SQL, `EXECUTE IMMEDIATE ... USING` or the `DBMS_SQL` API can execute dynamic SQL with bind variables. When constructing dynamic identifiers, Oracle provides `DBMS_ASSERT` to help check certain forms of names/identifiers. Still, **checking syntactic validity of a name does not replace allowlists and authorization**.

A rule to hold across every DBMS:

> Bind **values**; choose **structure** using trusted code; check **authorization** independently.

## 9. Parameter binding does not solve all value semantics

Even when all values pass through placeholders, SQL operators retain their own semantics:

| Scenario | What does binding protect? | What extra control is needed? |
|---|---|---|
| Name containing `'` | Does not break SQL string literal | Type, length, data authorization |
| `LIKE` with `%` or `_` | Does not alter SQL structure | Allow wildcards or escape for literal search? |
| Multiple values in `IN` | Values are not concatenated into SQL | Cap element count; bind individual values/collection per dialect |
| `NULL` | Transfers null properly | `= NULL` differs from `IS NULL`; define semantics |
| Table or column name | Cannot use bind value as identifier | Allowlist/quote identifier per dialect |
| `ORDER BY` | Filter values are bound | Sort direction and expression are controlled syntax |
| Datetime or decimal | Parameter does not become SQL text | Type parsing, timezone, precision, and bounds |

### LIKE: wildcards are not SQL injection

If a procedure uses:

~~~sql
SELECT id FROM dbo.Users WHERE username LIKE @Pattern;
~~~

`@Pattern` could be `%an%` constructed by the app or procedure. `%` and `_` act as wildcards in `LIKE`, even though `@Pattern` is a bound value. If the feature intends literal matching only, escape wildcards per the database's `LIKE` grammar and still bind the pattern.

**Do not use blacklists of quotes, percent signs, or SQL keywords as the primary defense.** Valid inputs can still contain those characters; binding mechanisms and business policies solve two different problems.

### NULL

An input parameter holding SQL `NULL` does not make `col = @Param` a valid null check. The procedure must use `IS NULL` if business logic intends matching null records, or use an appropriate dialect null-safe operator.

## 10. Multi-value lists and intermediate tables

A procedure may accept a list of statuses, product codes, or IDs. Avoid building:

~~~sql
-- WRONG if @StatusList contains values concatenated to form SQL text.
SET @sql =
    N'SELECT id FROM dbo.Orders WHERE status IN (' +
    @StatusList + N')';
EXEC (@sql);
~~~

Safe options depend on the DBMS:

- **SQL Server:** table-valued parameter with a server-defined table type; or parse a validated list representation into a temp table/table variable and `JOIN`.
- **PostgreSQL:** bind an array and use `= ANY($1::text[])` in suitable contexts; check size and element types.
- **MySQL/Oracle:** use dialect-appropriate collection/table mechanisms, or generate one placeholder per element and bind separately via supported APIs.

In SQL Server, a table-valued parameter can be used without concatenating lists into SQL statements:

~~~sql
-- Server-defined table type.
CREATE TYPE dbo.StatusList AS TABLE (
    status nvarchar(20) NOT NULL PRIMARY KEY
);
GO

CREATE OR ALTER PROCEDURE dbo.FindOrdersByStatuses
    @TenantId bigint,
    @Statuses dbo.StatusList READONLY
AS
BEGIN
    SET NOCOUNT ON;

    SELECT o.id, o.status
    FROM dbo.Orders AS o
    INNER JOIN @Statuses AS s ON s.status = o.status
    WHERE o.tenant_id = @TenantId;
END;
GO
~~~

`GO` is a batch separator in certain SQL Server tools, not a T-SQL statement. In the application, still cap the number of values and validate status enums before calling the procedure. `EXECUTE` and table-type permissions must be configured per SQL Server's permission model.

## 11. Execution context: procedures can run with higher privileges

Injection is only part of the security picture. A procedure can also run in a **privilege context** different from the direct caller.

### SQL Server

SQL Server provides ownership chaining, `EXECUTE`, `EXECUTE AS`, and certificate-based module signing. These mechanisms can let an application invoke a procedure without needing direct table grants. However:

- Effective permissions of static SQL and **dynamic SQL** can differ due to ownership chaining, execution context, and module signing.
- Using `EXECUTE AS OWNER` or a broadly privileged context can worsen the impact of an injection flaw.
- A procedure accepting a tenant ID from the caller without authorization checks can allow cross-tenant access even without SQL injection.
- Granting `EXECUTE` to broad user groups on a high-privilege procedure must be evaluated against the actual impact of every code branch.

Never design an overly broad "convenience" procedure just to avoid configuring explicit database permissions.

### PostgreSQL

PostgreSQL distinguishes `SECURITY INVOKER` and `SECURITY DEFINER` for functions. Under `SECURITY DEFINER`, the function executes with the owner's privileges, so loosely qualified references can affect queries.

Controls commonly needed:

1. Use `SECURITY INVOKER` when privilege elevation is unnecessary.
2. When `SECURITY DEFINER` is unavoidable, restrict owner privileges, set a **trusted `search_path`**, and schema-qualify critical tables/functions.
3. Never place schemas where untrusted users can create objects ahead of trusted schemas in a privileged execution context.
4. Guard against temporary objects, function/operator name resolution, and shadowing issues specific to the version and configuration.
5. Explicitly design `EXECUTE` privileges on functions and permissions on accessed resources.

The advice "use `SECURITY DEFINER` so the query works" may fix a permission error short-term while expanding the security impact of a dynamic SQL or object-resolution flaw.

### Distinguishing database privileges from business authorization

A database role may be permitted to read a table, yet the logged-in application user may only view certain orders. The procedure needs `tenant_id` constraints, owner IDs, or corresponding row-level security policies. If the procedure runs via a shared database account across all tenants, **you cannot assume the database automatically knows the request's tenant** unless the application sets a trusted context and the handling policy is properly designed.

## 12. Dynamic table/column names: quoting identifiers does not replace allowlists

Sometimes a procedure must query one of several reporting tables or sort by one of several columns. APIs like `QUOTENAME` (SQL Server), `format('%I', ...)` (PostgreSQL), driver identifier-quoting helpers, or `DBMS_ASSERT` (Oracle) handle **identifier syntax**.

Yet there are two distinct questions:

- **Syntax:** Is the name represented validly so the parser does not split it into unexpected tokens?
- **Authorization:** Is the caller allowed to pick that table or column?

For example, an endpoint meant to sort only by `created_at` or `total` should not accept `internal_risk_score` simply because it is a real column name and quotes cleanly. Map `newest → created_at`, `amount → total` in source code.

Another hazard is taking a table name from input after URL decoding or JSON parsing, loosely checking it, and then altering it via normalization/decoding at a later tier. The rule is to **validate the value in its final used form** and never decode outside contract.

## 13. Stored procedures can have secondary sinks

A procedure does not merely read or write a table. It can:

- Write user content into a reporting table later rendered in HTML.
- Forward data to a queue for another job to process.
- Invoke dynamic SQL in another procedure.
- Save configuration strings later used to pick column names, templates, or command arguments.
- Return content embedded into an AI system's prompt.

Binding values in a procedure prevents **SQL injection in that SQL statement**; it **does not replace**:

| Downstream sink | Remaining risk | Corresponding defense |
|---|---|---|
| HTML/template | Stored XSS or template injection when rendered improperly | Output encoding, fixed templates, policy-based sanitizer |
| NoSQL query | Objects containing unauthorized operator structures | Strict schemas and safe query builders |
| OS command | Strings becoming shell arguments or options | Argument arrays, fixed executables, privilege limits |
| LDAP/XPath | Strings becoming filter/query syntax | Builders/variable binding or grammar-specific escaping |
| LLM/RAG/agent | Stored content containing instructions to alter agent behavior | Data never elevated to instructions; backend tool authorization |

Never treat data stored by a parameterized procedure as "trusted code." Provenance and downstream usage still determine trust.

## 14. Second-order injection from stored data

Suppose the application saves a report filter:

~~~json
{
  "status": "paid",
  "sortBy": "newest"
}
~~~

Initial storage can be completely safe:

~~~sql
-- SQL Server example: values passed as parameters.
INSERT INTO dbo.SavedReports(tenant_id, status, sort_key)
VALUES (@TenantId, @Status, @SortKey);
~~~

A month later, a job reads `sort_key` and concatenates it into `ORDER BY` to build dynamic SQL. If previously stored data or another admin tool could alter that field, **second-order injection** can still occur.

Rules:

1. Parameterize the write operation **and** every SQL statement using the data after reading it back.
2. For dynamic structures, revalidate stored configs against the **current allowlist**.
3. Never assume data coming from the database was checked under the same schema version or origin.
4. Enforce authorization at job execution time; resource permissions and state may have changed.
5. Never let a job execute arbitrary SQL strings merely because they were saved in a config table.

A procedure safe on write does not guarantee another procedure is safe on read; audit the full **dataflow**.

## 15. Input validation and canonicalization controls

Input validation helps, yet cannot replace parameter binding:

- Validate **types and domains**: `status` is an enum, `tenantId` is a valid ID, `sortKey` is in the allowlist.
- Cap **string lengths, list element counts, and batch sizes**.
- Parse data according to the **exact protocol** before validating: JSON escapes, URL percent-encoding, or form data can produce values different from the initial raw text.
- Avoid decoding multiple times after validation before feeding results into dynamic SQL.
- If input is a nested JSON object, never turn raw objects into SQL fragments, column names, or `WHERE` strings.

For example, a person's name `O'Neil` is a valid string. When using static SQL or bound dynamic SQL, there is no need to ban single quotes. Conversely, blocking keywords like `SELECT`, `OR`, or `--` cannot systematically prevent injection because interpreters have many syntactic contexts and representations.

## 16. Least privilege execution and blast-radius reduction

Beyond preventing data-to-code transitions, a system should bound consequences if a flaw still exists:

| Control | Security value | Limitation to remember |
|---|---|---|
| Account with only needed privileges | Restricts operations on data and schemas | Cannot fix faulty logic within existing privileges |
| Selective `EXECUTE` grants | Prevents arbitrary callers from invoking sensitive procedures | Authorized procedures still need authorization checks |
| Appropriate row-level security | Can restrict data by role/context | Context must be trustworthy and misconfiguration avoided; not automatic |
| Non-overprivileged owner/definer | Reduces impact of dynamic SQL flaws | Still requires checking search path and object resolution |
| Timeouts, quotas, limits | Reduces impact of CPU/I/O-heavy queries | Does not stop returning wrong authorized data |
| Clear transactions | Reduces partial-write states on errors | Does not turn unauthorized actions into authorized ones |
| Controlled auditing | Supports detecting anomalous queries | Avoid logging parameters containing secrets/personal data |

Never grant `ALTER`, `DROP`, filesystem extensions, or admin accounts to a procedure serving routine lookups. Also restrict calling other procedures or accessing high-privilege database features without a business need.

## 17. Testing: proving syntax stability and privilege boundaries

Do not stop at seeing a `CALL` statement using placeholders and mark it safe. Testing must reach **internal dynamic SQL** and observe results on a test database.

| Test case | Value/scenario | What to verify |
|---|---|---|
| Name with single quote | `O'Neil` | Query runs, matches literally, no syntax error |
| SQL-like string | `x' OR '1'='1` as a search value | Does not broaden `WHERE` predicate |
| Out-of-allowlist sort key | `private_score` | Procedure rejects; never concatenated into `ORDER BY` |
| Invalid sort direction | `descending` | Rejected; raw input never interpolated |
| Wrong type or oversized | Unusually long `status` | Handled per schema; no excessive resource usage |
| NULL | `@Status = NULL` | Explicit policy: reject, skip filter, or `IS NULL`, never guessed |
| IN list | Empty list, oversized, invalid enum | Handled before building SQL; elements not concatenated |
| Different tenant | Valid yet unauthorized ID | Never returns/updates cross-tenant data |
| Low caller privilege | Role with only required `EXECUTE` | Cannot read/write beyond designed scope |
| High-privilege definer/owner | Procedure with special execution context | Does not expand impact on unusual input |
| PostgreSQL `search_path` | Schema potentially holding untrusted objects | Does not resolve wrong object in privileged context |
| Stored config | `sort_key` saved then read by job | Job still applies allowlist |
| `CALL` from application | API passes parameters via driver | No data interpolated into `CALL` before binding |
| Multi-statement behavior | Driver/database has its own policies | Safety does not rely on blocking multi-statements |
| Nested stored procedures | Proc A calls proc B with dynamic SQL | B still binds values and controls structure |

### Test dataset

Prepare a dedicated test database containing:

- Two tenants with orders sharing identical statuses and similar names.
- Several valid names containing single quotes or Unicode characters.
- A value containing text **resembling SQL syntax**, stored as an ordinary data string.
- An account granted only execution rights on designated procedures, and a separate DBA account solely for fixture setup.
- A pre-saved report configuration record to test re-execution jobs.

Verify **row counts, IDs, tenant scope, and actual data**. HTTP 200 only shows the request was processed; it does not prove query logic was unaltered.

## 18. Automated test example at the application boundary

The sample below uses JUnit to test a service invoking a procedure via `CallableStatement`. Connection objects and fixture data must be supplied by test setup; the code highlights invariants to assert:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class StoredProcedureIntegrationTest {
    private OrderProcedureRepository repository; // Injected by test setup.

    @Test
    void validStatusReturnsOnlyCurrentTenant() throws Exception {
        // Fixture: tenant 42 has 2 "paid" orders; tenant 99 has 1 "paid" order.
        List<Long> ids = repository.findIdsByStatus(42L, "paid");
        assertEquals(2, ids.size());
        assertFalse(ids.contains(9001L)); // Tenant 99's ID in fixture.
    }

    @Test
    void sqlLookingTextIsNotExecutedAsSql() throws Exception {
        // Fixture has no order with status equal to this literal string.
        List<Long> ids =
            repository.findIdsByStatus(42L, "x' OR '1'='1");
        assertTrue(ids.isEmpty());
    }

    @Test
    void unsupportedSortKeyIsRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> repository.findSorted(42L, "paid", "private_score"));
    }
}
~~~

In this example, `OrderProcedureRepository` is a hypothetical system component; these tests do not run standalone without a datasource, schemas, migrations, and fixtures. More importantly, testing only the call site is insufficient: integration tests must execute against the **actual running stored procedure definition** to observe internal dynamic SQL behavior.

### Testing query structure when procedures use dynamic SQL

An effective review method is confirming:

1. The SQL text template contains placeholders and never raw test values concatenated verbatim.
2. `sp_executesql` has a matching parameter list; `EXECUTE ... USING` has the right parameter count and order.
3. Dynamic fragments (`ORDER BY`, identifiers, joins) come exclusively from fixed mappings/enums.
4. The final SQL preserves tenant, soft-delete, and authorization predicates.
5. Results on the test database are accurate even when inputs contain special characters.

Some logging tools render queries with values filled in for readability; looking only at such debug strings is **not enough to infer** the application performed dangerous concatenation. Verify the actual API and binding path.

## 19. Error handling and operational observability

Procedures can raise validation errors, SQL errors, timeouts, constraint violations, or permission errors. API responses should classify them into appropriate error codes without exposing raw SQL text, connection strings, sensitive table names, or input values.

Operational recommendations:

- Log correlation ID, allowed procedure name, error category, duration, and affected row count.
- For sensitive parameters, log only type/length or intentional test markers; never log tokens, passwords, or full personal data.
- Monitor repeated failed calls with invalid sort keys or abnormal result counts.
- Cap execution time and processed rows/values per API contract.
- Verify transaction rollback on write procedures to avoid partial updates.
- When optimizing dynamic SQL, consider plan caching, parameter sensitivity, and indexes, yet **never drop binding** for a short-term optimization.

Error messages fed into monitoring systems remain untrusted data strings; never embed them into HTML or another interpreter as syntax.

## 20. Common flaws and fixes table

| Design flaw | Why dangerous | Fix direction |
|---|---|---|
| "Parameterized procedure means safe" | Procedure may concatenate parameters into SQL text | Review dynamic SQL inside |
| `EXEC(@sql)` with concatenated data | SQL parser interprets data as syntax | `sp_executesql` and bind placeholders properly |
| `sp_executesql` while still concatenating `@Username` | Execution function does not convert concatenated text into binds | Move data into `sp_executesql` parameter declarations |
| PostgreSQL `EXECUTE` concatenating string literals from input | Data is re-parsed as SQL | Use `USING` |
| Concatenating raw `ORDER BY` from client | Lets client choose SQL expressions | Allowlist column names and directions |
| Using only `QUOTENAME`/`%I` for any column | Quoting does not prove authorization to pick columns | Business mapping and authorization |
| Passing an entire `IN` list as a string | Elements become SQL syntax | Table-valued parameters, array binds, or placeholders |
| Procedure running under overly strong owner | Increases impact if injection occurs | Least privilege, invoker where appropriate |
| Using `SECURITY DEFINER` without locking `search_path` | Object resolution can be subverted in privileged context | Trusted search path, schema-qualify |
| App concatenates `CALL` from input | Injection happens before entering procedure | `CallableStatement`/driver parameter binding |
| Protecting only the first procedure | Other procedures, triggers, or jobs may build dynamic SQL | Review every data consumer |
| Trusting configs from database | Can trigger second-order injection | Revalidate/re-bind at use time |
| Using binding instead of authorization | Safe SQL still accesses wrong data | Check tenant, owner, and permissions |

## 21. Stored procedure review process in a project

When reviewing a procedure, follow this sequence:

1. **Define the contract:** procedure name, parameters, types, output data, tables read/written, and permitted callers.
2. **Locate dynamic SQL points:** `EXEC`, `sp_executesql`, `EXECUTE`, `PREPARE`, `DBMS_SQL`, or wrapper helpers.
3. **Trace value sources:** HTTP, queues, files, databases, configs, results from other function calls.
4. **Classify each concatenated piece:** value, identifier, keyword, whole fragment, or code-selected static SQL?
5. **Verify binding:** every value entering dynamic SQL must have a placeholder and matching bind API.
6. **Verify identifiers:** allowlists/enums, dialect-proper quoting, table/column authorization, and invalid cases.
7. **Verify execution privileges:** `EXECUTE`, definer/invoker, module signing, search path, row-level security, and tenant predicates.
8. **Verify data rules:** schema validation, NULL, `LIKE`, collections, date/numeric types, size limits.
9. **Verify downstream flow:** nested procedures, triggers, jobs, config tables, HTML UIs, and AI integrations.
10. **Run integration tests:** test DB in the exact dialect, special-character data, multiple tenants, low-privilege callers, and stored configs.
11. **Evaluate operations:** timeouts, transactions, query plans, logging, and error monitoring.

This process prevents concluding safety from the label "stored procedure," instead verifying specifically **how data reaches the interpreter and what impact it can cause**.

## 22. Case-study exercise

An e-commerce system has a procedure generating order reports with these parameters:

~~~text
tenantId   : tenant ID from authenticated session
status     : paid | pending | cancelled
sortBy     : newest | amount
direction  : asc | desc
pageSize   : integer 1–100
~~~

Design the procedure for SQL Server and an equivalent version for PostgreSQL. Requirements:

1. Never allow clients to send a complete SQL `ORDER BY` clause.
2. Use `sp_executesql` or `EXECUTE ... USING` to bind **tenant, status, and pageSize** where supported by the dialect.
3. Map `sortBy` and `direction` through allowlists. Include secondary key `id` for deterministic sorting.
4. Restrict privileges so the procedure cannot read tables beyond needed scope; verify tenant ID cannot be altered by clients.
5. For PostgreSQL, assume `SECURITY DEFINER` is needed for a special business requirement: specify owner, search path, object qualification, and safe `EXECUTE` grants.
6. Write tests for invalid status names, out-of-allowlist sort keys, oversized `pageSize`, cross-tenant IDs, and saved report configurations.
7. Explain why a procedure can still be dangerous if called from the application via a manually concatenated `EXEC ...` string.

A solid solution must explicitly specify **which values are bound, which fragments are code-fixed, who holds execution privileges, and what tests observe**, rather than merely listing forbidden characters.

## 23. Self-check questions

1. Why does calling a procedure with parameters not automatically prevent SQL injection inside it?
2. Distinguish `EXEC(@sql)` from `sp_executesql` with declared and bound parameters. When is `sp_executesql` still dangerous?
3. In PostgreSQL PL/pgSQL, what problem does `EXECUTE ... USING` solve, and can it bind column names?
4. Why aren't `QUOTENAME` or `format('%I', ...)` enough to permit arbitrary table/column names?
5. When can static SQL be used instead of dynamic SQL? What benefits does it bring to review?
6. What risk arises if a procedure has named or positional parameters in the app yet concatenates values into SQL statements inside?
7. How does `LIKE` with `%` or `_` differ from SQL injection?
8. How should a multi-status list be handled in a procedure without concatenating elements into SQL?
9. How do `SECURITY INVOKER` and `SECURITY DEFINER` differ in execution privileges?
10. Why can `search_path` matter for functions running under elevated privileges?
11. If a procedure runs via a shared database account, how must `tenant ID` be protected?
12. Why can SQL injection appear in a background job even though the procedure that initially wrote the data was safe?
13. Does binding in a stored procedure prevent stored XSS in a web page displaying the read data?
14. Does a test confirming only HTTP 200 prove a procedure is safe? What else must be observed?
15. What three pieces of evidence do you need to conclude a procedure truly separates data from SQL syntax and does not exceed privileges?

## Conclusion

**Stored procedures are not automatically safe.** They are simply another place to put execution logic: the application can invoke them unsafely, the procedure can concatenate data into dynamic SQL, and procedure privileges can exceed user privileges. Injection prevention requires **parameter binding at every execution boundary**, **allowlists for dynamic SQL structure**, **context-appropriate validation and canonicalization**, **least privilege**, and **testing actual outputs and data scope**. A safe procedure call is only the first step; what matters is that the entire chain from input to SQL engine and downstream consumers keeps data in the role of data.
