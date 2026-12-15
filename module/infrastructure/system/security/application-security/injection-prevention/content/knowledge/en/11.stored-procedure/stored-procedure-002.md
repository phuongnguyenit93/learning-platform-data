# Dynamic SQL in stored procedures: protecting the boundary between data and statements

## 1. Why are stored procedures still vulnerable to SQL injection?

A **stored procedure** is logic stored and executed inside a database management system. It can accept parameters, check conditions, query and update data. Many systems use procedures to centralize business logic, reduce database round-trips, or restrict direct table access.

However, **placing queries inside a procedure does not automatically prevent SQL injection**. If a procedure receives data from an API, job, stored record, or another procedure and **concatenates it directly into a dynamic SQL string**, the database still has to parse that string as SQL syntax at execution time.

For example, an API calls a procedure to look up orders by `status` and `sort`. Inside the procedure, the code builds the query like this:

```text
"SELECT ... FROM orders WHERE status = '" + p_status + "'"
```

At this point, the data in `p_status` is no longer passed as a **value**; it is inserted into the **SQL text**. If it contains characters with SQL syntactic meaning, the command may be interpreted differently from the original intent.

This lesson belongs to the **Stored procedure** chapter of the **Injection Prevention** module. The main topic is identifying and preventing **SQL injection in dynamic SQL inside procedures**: binding parameters, controlling identifiers, restricting execution privileges, defining trust boundaries, and testing data flow paths. These techniques rely on the same general principle applied to NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection: **never let untrusted data become authoritative syntax in the target system**.

### Learning objectives

After this lesson, learners can:

- Distinguish **static SQL inside a procedure** from **dynamic SQL constructed and run at runtime**.
- Pinpoint injection points when using `EXECUTE`, `EXEC`, or equivalent APIs with SQL strings concatenated from parameters.
- Use PostgreSQL `EXECUTE ... USING` and SQL Server `sp_executesql` to bind **values**.
- Apply allowlists, identifier quoting, and access controls when column/table/schema names genuinely need to vary.
- Understand privilege-escalation risks from `SECURITY DEFINER`, `EXECUTE AS`, `search_path`, and overly broad database permissions.
- Design tests from API input through procedure execution outcomes, rather than relying only on HTTP status.

## 2. How do static SQL and dynamic SQL differ?

Static SQL has its structure fixed in the procedure definition; parameters are treated by the SQL engine as data values. Dynamic SQL is command text assembled at runtime and then parsed/executed by the database.

| Aspect | Static SQL in procedure | Dynamic SQL in procedure |
| --- | --- | --- |
| Query text | Fixed inside the procedure body | Can vary based on runtime logic |
| Data parameters | Usually referenced via procedure variables/parameters | Requires separate binding in the dynamic SQL execution API |
| Table/column names | Usually fixed | May be chosen dynamically; source must be controlled |
| SQLi risk | Low if there is no untrusted syntax concatenation path | High if queries are built with raw strings from untrusted sources |
| Database privileges | Still depends on role/execution context | Especially sensitive when dynamic SQL runs with elevated privileges |
| When to use | Most business operations with clear queries | Flexible reporting, selectable sort columns, controlled schemas/partitions |

Boundary diagram:

```mermaid
flowchart LR
    A["HTTP client / job / stored data"] --> B["API / service"]
    B --> C["Stored procedure: parameters"]
    C --> D["Type and authorization checks"]
    D --> E{"Dynamic SQL needed?"}
    E -->|"No"| F["Static SQL with variables"]
    E -->|"Yes"| G["Structural allowlist + value binding"]
    G --> H["EXECUTE USING / sp_executesql"]
    F --> I["DB engine"]
    H --> I
    C -.->|"Never concatenate raw input into commands"| I
```

**Untrusted sources are not limited to direct HTTP requests.** A column name or filter previously saved in the database can become a source of *second-order SQL injection* if a background job or procedure retrieves it and concatenates it into SQL. Passing through another procedure, a queue, or a configuration table **does not automatically make data a trusted SQL fragment**.

## 3. Anti-pattern: concatenating parameters directly inside a procedure

### 3.1. Unsafe PostgreSQL example

Suppose there is an illustrative table `app.orders` with columns `id`, `tenant_id`, `status`, `total`, and `created_at`. The following procedure/function shows the wrong way to handle a filter parameter:

```sql
-- UNSAFE: solely to demonstrate the vulnerability.
CREATE OR REPLACE FUNCTION app.unsafe_orders(p_status text)
RETURNS SETOF app.orders
LANGUAGE plpgsql
AS $$
BEGIN
  RETURN QUERY EXECUTE
    'SELECT * FROM app.orders WHERE status = ''' ||
    p_status ||
    '''';
END;
$$;
```

`p_status` is inserted into a *SQL literal* via string concatenation. A value containing quotes can cause a syntax error or alter how the database parses the condition. Calling the function with **bound parameters at the caller API** is still insufficient if the function body concatenates that parameter into raw SQL.

### 3.2. Unsafe SQL Server example

```sql
-- UNSAFE: do not use in production.
CREATE OR ALTER PROCEDURE dbo.UnsafeOrders
  @Status nvarchar(30)
AS
BEGIN
  DECLARE @sql nvarchar(max);
  SET @sql = N'SELECT id, status FROM dbo.orders WHERE status = '''
             + @Status + N'''';

  EXEC (@sql);
END;
```

`EXEC (@sql)` executes a constructed T-SQL string. If `@sql` is concatenated from client parameters, those values gain an opportunity to affect syntax. The risk also exists when raw content comes from configuration tables, imported data, or parameters of nested procedures.

**Do not try to prevent SQLi by stripping quotes, blacklisting semicolons, or manually escaping a few characters.** SQL has many expressions and contexts; blacklist checks do not replace keeping data separate from query text.

### 3.3. Column/table names can also be injected

```sql
-- UNSAFE: raw identifier and direction.
EXECUTE 'SELECT id, status FROM app.orders ORDER BY ' ||
        p_sort_column || ' ' || p_direction;
```

Column names and sort directions belong to **SQL structure**. Even without breaking a string literal, letting the caller control an `ORDER BY` expression is dangerous. Structure requires an **allowlist/mapping**; a column name cannot be bound with a value placeholder.

## 4. Foundational rule: values are bound, structure is chosen from an allowlist

In a procedure using dynamic SQL, classify each part of the command:

| Component | Examples | Correct control |
| --- | --- | --- |
| Filter values | `tenant_id`, `status`, `order_id` | Parameter binding (`USING`, `sp_executesql` parameters). |
| Search values | Name, email, keyword | Binding; if using `LIKE`, add a wildcard/literal policy. |
| Pagination limits | `limit`, `offset` | Numeric range validation and binding if dialect/API supports it. |
| Sort column name | `created_at`, `total` | Business enum → map to fixed column; identifier quoting when needed. |
| Sort direction | `ASC`, `DESC` | Enum → fixed keyword, never concatenate raw direction. |
| Schema/table name | `app.orders`, partitioned tables | Take only from trusted, authorized registry/metadata; quote each identifier properly. |
| Expressions/`JOIN`/`GROUP BY` | Flexible reporting | Server-defined structures; never accept raw SQL fragments from requests. |
| Record access rights | User/tenant/role | Authentication, authorization, RLS, or appropriate database policies. |

**Prepared statements and binding do not turn a string into an identifier.** For example, in PostgreSQL:

```sql
-- Wrong: $1 represents a value, not a table name.
EXECUTE 'SELECT * FROM $1' USING 'app.orders';

-- Semantically wrong: "total" does not become the total column.
EXECUTE 'SELECT id FROM app.orders ORDER BY $1' USING 'total';
```

Dialect-specific identifier quoting (PostgreSQL `format('%I', name)`, SQL Server `QUOTENAME(name)`) ensures a name is interpreted as **an identifier**, but **does not guarantee** it is a table/column the caller is authorized to access. Always restrict the allowed object set before quoting.

## 5. PostgreSQL: `EXECUTE ... USING` and `format('%I')`

### 5.1. Complete example: filtering orders and controlled dynamic sorting

Assume the database has schema `app` and table `app.orders` with:

- `id uuid`, `tenant_id uuid`;
- `status text`;
- `total numeric`;
- `created_at timestamptz`.

The function only lets the client choose **sort intent** `created`/`total` and `asc`/`desc`, without accepting arbitrary SQL fragments. The tenant value must come from a trusted authentication layer or a database-enforced policy.

The example uses a PostgreSQL **stored function** because it needs to return multiple rows via `RETURN QUERY EXECUTE`. A PostgreSQL **stored procedure** called with `CALL` can also use `EXECUTE ... USING` to run dynamic SQL, though result-returning mechanics differ and do not use `RETURN QUERY` in this pattern. The anti-injection principles apply to both routine types.

```sql
CREATE OR REPLACE FUNCTION app.search_orders(
  p_tenant_id uuid,
  p_status text DEFAULT NULL,
  p_sort text DEFAULT 'created',
  p_direction text DEFAULT 'desc'
)
RETURNS TABLE (
  order_id uuid,
  status text,
  total numeric,
  created_at timestamptz
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
  v_sort_column text;
  v_direction text;
  v_sql text;
BEGIN
  IF p_tenant_id IS NULL THEN
    RAISE EXCEPTION 'Tenant is required' USING ERRCODE = '22023';
  END IF;

  IF p_status IS NOT NULL
     AND p_status NOT IN ('new', 'paid', 'cancelled') THEN
    RAISE EXCEPTION 'Invalid status' USING ERRCODE = '22023';
  END IF;

  CASE p_sort
    WHEN 'created' THEN v_sort_column := 'created_at';
    WHEN 'total' THEN v_sort_column := 'total';
    ELSE RAISE EXCEPTION 'Invalid sort' USING ERRCODE = '22023';
  END CASE;

  CASE p_direction
    WHEN 'asc' THEN v_direction := 'ASC';
    WHEN 'desc' THEN v_direction := 'DESC';
    ELSE RAISE EXCEPTION 'Invalid direction'
      USING ERRCODE = '22023';
  END CASE;

  v_sql := format(
    'SELECT o.id, o.status, o.total, o.created_at
       FROM app.orders AS o
      WHERE o.tenant_id = $1
        AND ($2::text IS NULL OR o.status = $2)
      ORDER BY o.%I %s, o.id ASC',
    v_sort_column, v_direction
  );

  RETURN QUERY EXECUTE v_sql USING p_tenant_id, p_status;
END;
$$;
```

**Layer-by-layer explanation:**

1. `SECURITY INVOKER` (also the PostgreSQL default) runs the function with the caller's privileges instead of elevating to the function owner.
2. `p_status` and `p_tenant_id` appear in the dynamic SQL string **only as `$1`/`$2` placeholders**; `RETURN QUERY EXECUTE ... USING` supplies their values.
3. `p_sort` is mapped through `CASE` to a single code-defined column name. `format('%I', v_sort_column)` quotes the column name per PostgreSQL identifier rules; in the sample SQL, the `o.` prefix is fixed.
4. `p_direction` can only choose between the two fixed keywords `ASC` or `DESC`. `%s` is plain **string interpolation**, not an escaping mechanism, so it is safe here **because `v_direction` contains no raw input**.
5. `app.orders` is schema-qualified and not chosen by the client; the `tenant_id` predicate uses a bound value.
6. `o.id ASC` acts as a tie-breaker sort key for deterministic ordering when multiple rows share the same `total` or `created_at`.

**Note on tenant authorization:** the `p_tenant_id` parameter does not become trustworthy merely by having type `uuid`. If the database allows less-trusted clients to call the function directly and pass any tenant ID, the function above **does not yet protect against cross-tenant access**. Routine call and table privileges must be restricted, row-level security (RLS) used, or tenant mapped from a database-verified context. If the function is called only via a backend, the backend must derive the tenant from a verified session/token and enforce authorization; other layers should still reduce bypass risk.

### 5.2. Calling the function from the backend

The TypeScript snippet illustrates using `pg` to bind the parameters passed to the function. Schema validation must still be performed in the HTTP handler or service.

```ts
import { Pool } from "pg";
import { z } from "zod";

const pool = new Pool();
const searchSchema = z.object({
  status: z.enum(["new", "paid", "cancelled"]).nullable().optional(),
  sort: z.enum(["created", "total"]).default("created"),
  direction: z.enum(["asc", "desc"]).default("desc"),
}).strict();

export async function searchOrders(
  rawQuery: unknown,
  tenantIdFromVerifiedSession: string,
) {
  const input = searchSchema.parse(rawQuery);

  const result = await pool.query(
    `SELECT *
       FROM app.search_orders($1::uuid, $2::text, $3::text, $4::text)`,
    [
      tenantIdFromVerifiedSession,
      input.status ?? null,
      input.sort,
      input.direction,
    ],
  );
  return result.rows;
}
```

**Two layers separating structure and data:** the backend binds parameters when calling the function; inside the function, `EXECUTE ... USING` is used again for dynamic SQL. If either layer interpolates raw data into a statement, the other layer cannot guarantee full SQL injection elimination.

### 5.3. When dynamic identifiers are truly necessary

If an internal admin tool must select a table from a defined set, the proper workflow is:

1. Verify the caller is authorized to perform the operation.
2. Map a resource key from an **application/server-managed registry** to schema and table names.
3. Quote **each identifier** individually with `%I`, rather than concatenating raw strings.
4. Bind `WHERE` values via `USING`.

Example illustrating a procedure body snippet after `v_schema` and `v_table` have been checked against an allowlist and policy:

```sql
v_sql := format(
  'SELECT id FROM %I.%I WHERE tenant_id = $1',
  v_schema,
  v_table
);

RETURN QUERY EXECUTE v_sql USING p_tenant_id;
```

`%I.%I` represents **two separate identifiers**. Do not use `format('%I', 'app.orders')` if you intend `app` as the schema and `orders` as the table: that produces a single identifier containing a dot in its name. PostgreSQL's `%L` can produce a quoted SQL literal, but for **data values in dynamic SELECT/UPDATE/DELETE/INSERT**, prefer `USING` over embedding literals.

**Syntax note:** `EXECUTE ... USING` in PL/pgSQL is the mechanism for executing dynamic SQL *inside* a procedure/function and is not the same as SQL-level `PREPARE`/`EXECUTE`. Utility statements may have different binding rules from ordinary queries; do not arbitrarily fall back to raw string concatenation.

## 6. SQL Server: `sp_executesql` instead of `EXEC(@sql)` with concatenated values

In Microsoft SQL Server, `sp_executesql` allows passing a T-SQL string with **separately declared parameters**. The rule is the same as PostgreSQL: values are bound; column/table names must be chosen by the server or passed through an appropriate identifier quoting mechanism.

```sql
CREATE OR ALTER PROCEDURE dbo.SearchOrders
  @TenantId uniqueidentifier,
  @Status nvarchar(30) = NULL,
  @SortKey nvarchar(20) = N'created',
  @Direction nvarchar(4) = N'desc'
AS
BEGIN
  SET NOCOUNT ON;

  DECLARE @SortExpression nvarchar(50);
  DECLARE @DirectionSql nvarchar(4);

  SET @SortExpression = CASE @SortKey
    WHEN N'created' THEN N'o.created_at'
    WHEN N'total' THEN N'o.total'
    ELSE NULL
  END;

  SET @DirectionSql = CASE @Direction
    WHEN N'asc' THEN N'ASC'
    WHEN N'desc' THEN N'DESC'
    ELSE NULL
  END;

  IF @TenantId IS NULL
    THROW 50001, N'Tenant is required', 1;
  IF @SortExpression IS NULL OR @DirectionSql IS NULL
    THROW 50002, N'Invalid sort option', 1;

  DECLARE @Sql nvarchar(max) =
    N'SELECT o.id, o.status, o.total, o.created_at
        FROM dbo.orders AS o
       WHERE o.tenant_id = @tenant
         AND (@status IS NULL OR o.status = @status)
       ORDER BY ' + @SortExpression + N' ' + @DirectionSql
       + N', o.id ASC';

  EXEC sys.sp_executesql
    @stmt = @Sql,
    @params = N'@tenant uniqueidentifier, @status nvarchar(30)',
    @tenant = @TenantId,
    @status = @Status;
END;
```

Here:

- `@SortExpression` and `@DirectionSql` are **never taken verbatim from the client**; they can only be SQL fragments defined by the application author.
- `@tenant` and `@status` are declared in `@params` and passed via `sp_executesql`, so they are never concatenated into T-SQL literals.
- Invalid options are checked before constructing the statement.
- `@TenantId` must come from an authorization source verified by the backend/DB, not a value trusted merely because its format is valid.

SQL Server provides `QUOTENAME` for identifiers, but syntactically valid quoting **does not mean** the table/column is authorized for use. For multi-part identifiers like `schema.table`, each part must be quoted separately, with `sysname` length/limits and access permissions verified. Never use `QUOTENAME` as a substitute for bind parameters on data values.

**Special note:** `EXECUTE AS`, ownership chaining, module signing, and object permissions can change the effective permissions of a procedure/dynamic SQL. Security policies must be reviewed specifically for the actual SQL Server deployment; never assume a procedure runs with the caller's exact permissions across all configurations.

## 7. Dynamic SQL combined with high privileges: privilege escalation risk

### 7.1. PostgreSQL `SECURITY DEFINER`

A `SECURITY DEFINER` function executes with the privileges of the **function owner**, not by default the caller's privileges. It is useful in certain authorization models, but creates an extremely sensitive boundary: **unsafe dynamic SQL inside a high-privilege function can amplify the impact of injection**.

Controls to consider:

- Use `SECURITY DEFINER` only when genuinely necessary; otherwise keep `SECURITY INVOKER`.
- The function owner should be a dedicated least-privilege role, not a superuser or a role with unnecessary rights.
- For privileged functions, lock `search_path` to trusted schemas; avoid schemas where an attacker could create objects and consider placing `pg_temp` after trusted schemas when appropriate.
- Schema-qualify critical table/function names, especially when object name shadowing is possible.
- Restrict `EXECUTE` on the function; avoid letting `PUBLIC` call sensitive functions by default if inappropriate.
- Do not inadvertently disable RLS through owner privileges or `BYPASSRLS`; test RLS behavior with the actual owner and relevant options.
- Combine structural allowlists and value binding **even when** privileges are already restricted.

A sample `search_path` configuration for a privileged function might be `SET search_path = pg_catalog, app, pg_temp`, provided `app` is a trusted schema where untrusted objects cannot be created. This statement alone does not guarantee safety if other objects/roles remain overly permissive.

### 7.2. Other procedures, SQL Server, and permissions

In SQL Server, `EXECUTE AS` or module signing can also cause SQL statements inside a procedure to execute with privileges different from the caller's. In MySQL, stored routines with `SQL SECURITY DEFINER` versus `INVOKER` carry similar privilege implications. Therefore, review **input sources**, **how dynamic SQL is built**, the **effective role**, and the **database objects** the routine can access.

**Least privilege** does not replace binding and allowlists. It limits the blast radius when a flaw occurs. Conversely, a properly bound query can still read out-of-scope data if authorization policies are incorrect.

## 8. When should dynamic SQL be avoided?

Many scenarios do not require dynamic SQL:

- **Lookup by ID/status:** write static SQL and use procedure parameters.
- **Sorting within a very small set:** consider separate static SQL queries per option or service-side mapping.
- **Multiple optional filters:** static SQL with optional conditions can be used; weigh performance/indexing for large datasets.
- **Multiple business actions:** use distinct, explicit procedures instead of one procedure taking `action` and raw SQL fragments.
- **Partitioned table selection:** if the database supports native partitioning, usually let the planner handle it rather than letting clients pass physical table names.
- **Ad hoc reporting:** if flexible queries are truly required, use a schema/type-safe query builder, restrict allowed fields/operations, and grant permissions through a dedicated reporting layer.

Dynamic SQL can complicate execution plan management, logging, and performance. In PostgreSQL, PL/pgSQL `EXECUTE` generates and plans the dynamic query at runtime, which may differ from static SQL plan caching. SQL Server's `sp_executesql` can support execution plan reuse under suitable conditions, though actual query behavior still needs evaluation.

**Never use dynamic SQL just to "deal with" quotes in data.** Prepared statements or static SQL with parameters already solve that problem.

## 9. Strategy for testing SQL injection in procedures

Testing must cross both boundaries: **API → procedure parameters** and **procedure → dynamic SQL text**. Use a test database with synthetic data and minimal roles; never run dangerous payloads on shared systems.

| Test case | Input/condition | Expected behavior |
| --- | --- | --- |
| Valid status | `status=paid` | Query filters only for `paid` within the authorized tenant. |
| Status with quote | `status=O'Reilly` in a procedure supporting arbitrary strings | Value is bound; does not become SQL syntax or cause parser error from concatenation. |
| SQLi-like string | `status=' OR '1'='1` in a text-value test | Does not turn into an `OR` condition; if business logic accepts only an enum, validation rejects it. |
| Valid sort selection | `sort=total&direction=asc` | Dynamic query contains only `o."total" ASC` in PostgreSQL, or equivalent mapped fragment. |
| Invalid sort | `sort=total DESC` | Rejected before `EXECUTE`, never enters SQL text. |
| Invalid direction | `direction=DESC;...` | Rejected because it is outside the enum. |
| Arbitrary table name | `table=other_table` | Never used directly; only resources in an authorized registry can be selected. |
| Null/wrong type | null `tenantId`, object `sort`, oversized string | Rejected per schema contract or inside procedure; no unexpected queries generated. |
| Table/column with special chars | Valid identifier requiring quoting | Properly quoted via dialect API; does not break schema/table boundaries. |
| Repeated GET parameters | Multiple `sort` or `status` params in request | Parser and validation handle consistently without arbitrarily picking one. |
| Tenant tampering attempt | Caller passes someone else's tenant | Cannot read unauthorized data, even though SQL syntax is completely safe. |
| Caller with restricted role | Run procedure under actual production DB role | Accesses only required tables/actions; no superuser needed. |
| Manipulated search_path | Create colliding object name in untrusted schema in test | Privileged function does not resolve to attacker-controlled object. |
| RLS/`SECURITY DEFINER` | Test owners/roles with and without RLS | Row policies and effective privileges behave as designed. |
| Second-order data | Stored "structural" value reused later | Not concatenated raw into SQL in downstream jobs/procedures. |
| Error output/logging | Query fails or times out | Returns stable error; does not leak raw SQL containing secrets or stack traces. |

### Testing SQL structure, not just HTTP status

Service-layer unit tests can verify that procedure parameters are bound at the driver call. However, that **does not prove** the `EXECUTE` statement inside the procedure is safe; source/routine review and **database integration tests** are also needed.

In PostgreSQL, dynamic queries can be observed using appropriate logging/tracing in a test environment or via cases that disallow changing table/column names. In SQL Server, review `@stmt` and the `@params` list passed to `sp_executesql`. Also test cases under the real caller's privileges rather than a high-privilege development account.

A mental model for review:

```text
Request 1: sort=created  → SQL contains ORDER BY o."created_at" DESC
Request 2: sort=total    → SQL contains ORDER BY o."total" DESC
Request 3: sort=raw_sql  → Rejected, no third statement generated

In both requests 1 and 2:
  tenant_id, status → appear only in bind values,
  never appear as SQL code concatenated from the request.
```

For unusual input values, the right test outcome is not necessarily returning an error: if a field is allowed to contain characters like quotes, it must still be treated as **valid data**; if a field allows only an enum, the schema must reject it. Do not confuse **validation** with **SQL injection prevention**.

## 10. Misconceptions to avoid

- **"Procedures always prevent SQL injection."** Only code that actually keeps input separate from SQL text has that property.
- **"Binding parameters when the API calls the procedure is enough."** The procedure can still concatenate those very parameters into dynamic SQL.
- **"`EXECUTE ... USING` can bind table/column names."** Placeholders represent data values, not identifiers or SQL keywords.
- **"`format('%I', name)` lets you safely use any table."** Identifier quoting prevents syntax errors from names, but does not authorize reading arbitrary tables.
- **"`%s` in PostgreSQL format is a safe escape."** `%s` only substitutes a string; use it only when the input is already a trusted constant/SQL fragment.
- **"`sp_executesql` is automatically safe even if input was concatenated into @stmt."** If raw input altered `@stmt`, parameter binding for other parts cannot rescue the query.
- **"`QUOTENAME` replaces authorization."** Proper quoting does not prove the object belongs to the allowed set or is accessible to the caller.
- **"`SECURITY DEFINER` makes a procedure safer."** It can amplify the impact of injection or authorization bugs if misconfigured.
- **"Data stored in a configuration table is trusted."** It may still be second-order data influenced by external parties.
- **"Just block quotes."** Dynamic SQL injection can occur in `ORDER BY`, identifiers, operators, or expressions without breaking any literal.

## 11. Pre-deployment review checklist

1. Does the routine truly need dynamic SQL, or can it be converted to static SQL with parameters?
2. Have all parameter sources from HTTP/client, files, databases, and jobs been mapped, including second-order inputs?
3. Are there any uses of `EXECUTE`, `EXEC(@sql)`, `PREPARE`, raw queries, or string concatenation from untrusted data?
4. Is every **data value** bound via `USING`, `sp_executesql`, or the dialect's equivalent parameterized API?
5. Are **identifiers, sort columns, directions, operators, JOINs, and GROUP BYs** selected from a server-managed allowlist/mapping?
6. Are genuinely dynamic identifiers quoted using the dialect-appropriate API **after** verifying authorization and the allowed object set?
7. Does the function/procedure run with `INVOKER` or `DEFINER`/`EXECUTE AS`? Have effective roles, `search_path`, RLS, and table permissions been audited?
8. Are tenant/user/role obtained from a trusted authentication source rather than caller-supplied parameters alone?
9. Are size, field count, query complexity, timeouts, result limits, DB resources, and safe logging controlled?
10. Do integration tests cover quotes, invalid options, raw identifiers, cross-tenant access, RLS, and second-order data?

**Core principle:** **stored procedures are not a SQL injection shield by default**. For dynamic SQL inside procedures, **parameterize all values**, **allowlist and properly quote all necessarily dynamic identifiers**, and **restrict execution privileges**. Only when statement structure, input data, and access permissions are all controlled can an application use dynamic SQL safely and verifiably.
