# SQL injection in functions: stored procedures do not create an automatic security boundary

## 1. Why does SQL injection still appear inside database functions?

An application may call a **stored procedure** or **database function** rather than sending all SQL from the backend. This organization keeps logic close to data, reuses queries, and controls entry points. However, **moving logic into the database does not automatically prevent SQL injection**. If a function takes parameters or data from a table and **concatenates them into SQL source** for dynamic execution, untrusted data can be interpreted by the database as query syntax.

In the Injection Prevention module, the vulnerability to identify is when a string from HTTP, email, a queue, a file, or a data table enters a dynamic SQL statement inside a function/procedure. This follows the exact same injection principle: **data crosses a trust boundary to become a command**. Executing inside the database can be even more sensitive when a function runs with owner privileges, accesses multiple tables, or can create/modify objects.

**Distinguish two statements:**

- **True:** A stored procedure written with static SQL and proper parameter binding can be a safe way to execute queries.
- **False:** Every stored procedure call is safe, even if the procedure body uses `EXECUTE` / `EXEC` with untrusted string concatenation.

Consider an illustrative PostgreSQL function:

```sql
-- UNSAFE: p_status string becomes part of the SQL source.
CREATE OR REPLACE FUNCTION app.count_orders_unsafe(p_status text)
RETURNS bigint
LANGUAGE plpgsql
AS $$
DECLARE
    v_count bigint;
BEGIN
    EXECUTE
        'SELECT count(*) FROM app.orders WHERE status = ''' ||
        p_status || ''''
    INTO v_count;

    RETURN v_count;
END;
$$;
```

If `p_status` is a normal string like `paid`, the constructed query looks like `WHERE status = 'paid'`. However, if the value contains syntax that closes the string and appends conditions, the **concatenated query** can differ completely from the original intent. This happens **inside the function**, even when the backend invokes the function using a parameterized query.

### Learning objectives

After this lesson, you can:

1. Pinpoint the injection sink in SQL constructed and executed inside a function/procedure.
2. Distinguish **static SQL**, **dynamic SQL**, **bound values**, and **dynamic identifiers**.
3. Use PostgreSQL PL/pgSQL `EXECUTE ... USING` to bind values in dynamic SQL when needed.
4. Apply allowlists and context-appropriate quoting for table/column names, without confusing them with bind values.
5. Evaluate risks of `SECURITY DEFINER`, `search_path`, `EXECUTE` privileges, RLS, and tenant isolation.
6. Write tests proving data cannot alter SQL structure or cause the function to access unauthorized resources.

## 2. Which boundaries does the attack path cross?

The dangerous point does not necessarily lie in the `CALL`, `SELECT function(...)`, or ORM API used to invoke the function. It can lie **inside the body**.

```mermaid
flowchart TD
    A["External input: HTTP / email / queue"] --> B["Backend: type and authorization checks"]
    B --> C["Call function with bound parameters"]
    C --> D["Database function receives values"]
    D --> E{"How does the function handle values?"}
    E -->|"Static SQL or EXECUTE USING"| F["Values remain outside SQL syntax"]
    E -->|"Concatenate string into dynamic SQL"| G["Values become SQL source"]
    G --> H["Injection can alter query"]
    F --> I["DB checks privileges and executes"]
    H --> I
```

Example of a backend calling the function in Node.js:

```ts
// Bound in the backend, yet insufficient if the function internally concatenates SQL.
const result = await db.query(
  "SELECT app.count_orders_unsafe($1) AS count",
  [untrustedStatus]
);
```

Placeholder `$1` protects **the query calling the function**. It does not prove the body of `app.count_orders_unsafe` is safe. When the function receives `p_status` and inserts it into SQL source via string concatenation, a new injection point emerges.

Sources to track include function parameters, values retrieved from the database, table names read from metadata, JSON payloads, tenant identifiers, column names, filter predicates, sort options, schema names, and strings forwarded from external systems.

## 3. Dissecting an SQL injection example in dynamic EXECUTE

Revisit the unsafe function:

```sql
EXECUTE
    'SELECT count(*) FROM app.orders WHERE status = ''' ||
    p_status || ''''
INTO v_count;
```

It concatenates three pieces: the opening SQL portion, **the untrusted `p_status` value**, and the closing quote. If the value alters quotes/expressions, the final statement is parsed with **new syntax**, instead of comparing against the literal value of `p_status`.

For instance, in a test environment, the string `paid' OR TRUE --` can result in SQL resembling:

```sql
SELECT count(*)
FROM app.orders
WHERE status = 'paid' OR TRUE --'
```

In this statement, `OR TRUE` stops the condition from filtering only `paid`; `--` turns the remainder of the same line into a comment. The statement may return more rows than intended. Actual outcomes depend on the dialect, statement structure, additional predicates, and privileges of the executing role.

What matters is not whether a single specific payload works. **Simply allowing a value to alter the semantics of a SQL statement** is enough to constitute a flaw, even if the driver or database blocks multi-statement execution via semicolons. Always inspect the final statement produced by the function, not just the API layer calling it.

| Point in system | May be correct yet still insufficient | Remaining risk |
| --- | --- | --- |
| HTTP handler | Validate `status` is a string | String can still contain SQL characters |
| Backend → DB | Call function via parameterized query | Function can build raw SQL from the value |
| Function | Use `EXECUTE` to create a query | If values are concatenated into SQL source, injection occurs |
| Database permissions | Role only has `SELECT` | Data within `SELECT` scope can still be read improperly |
| Output | API returns only a count | Counts can still disclose information or break business logic |

A strictly checked status enum eliminates many payloads in this specific example, yet **you should not rely solely on input allowlists to prove a general SQL-concatenation sink is safe**. Code should be designed so values cannot become syntax.

## 4. Prefer static SQL in functions when dynamic structure is unnecessary

In PL/pgSQL, for ordinary SQL queries, there is no reason to use `EXECUTE` merely to substitute a `status` value. Write static SQL:

```sql
CREATE OR REPLACE FUNCTION app.count_orders_by_status(
    p_tenant_id uuid,
    p_status text
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_count bigint;
BEGIN
    IF p_status IS NULL
       OR p_status NOT IN ('pending', 'paid', 'cancelled') THEN
        RAISE EXCEPTION 'Invalid order status'
            USING ERRCODE = '22023';
    END IF;

    SELECT count(*)
      INTO v_count
      FROM app.orders AS o
     WHERE o.tenant_id = p_tenant_id
       AND o.status = p_status;

    RETURN v_count;
END;
$$;
```

Here PostgreSQL treats references to PL/pgSQL variables `p_tenant_id` and `p_status` as values inside a **static SQL statement**, rather than building a command string containing their contents. Using the `p_` prefix and table alias `o.` on columns avoids situations where a variable name collides with a column name and causes ambiguity or name-resolution bugs.

**Authorization note:** Taking `p_tenant_id` from the caller only checks that it conforms to UUID format via its parameter type; it **does not know whether the caller is authorized for that tenant**. The backend must obtain the tenant from an authenticated identity or enforce database-level authorization. `SECURITY INVOKER` runs the function with caller privileges, which also does not automatically create per-tenant authorization.

### When should procedures be avoided?

If the same query can be executed using an ORM or static SQL in a service with clear parameter binding and authorization, a stored procedure is not inherently safer or easier to maintain. Choose where logic lives based on performance, consistency, transactions, and architecture; **placing trust boundaries and permissions correctly** is what determines safety.

## 5. When dynamic SQL is necessary: EXECUTE ... USING for values

There are situations where the structural part of a query must vary, such as choosing a table from an approved set. Then PL/pgSQL `EXECUTE` receives a dynamic SQL string. **Values** inside the SQL statement can and should still be bound using `USING`:

```sql
CREATE OR REPLACE FUNCTION app.count_orders_dynamic(
    p_tenant_id uuid,
    p_status text
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_count bigint;
BEGIN
    EXECUTE
        'SELECT count(*) FROM app.orders ' ||
        'WHERE tenant_id = $1 AND status = $2'
    INTO v_count
    USING p_tenant_id, p_status;

    RETURN v_count;
END;
$$;
```

In the snippet above:

- `$1` and `$2` sit **inside the dynamic SQL string**; they are bound to `p_tenant_id` and `p_status` via `USING`.
- Quotes inside `p_status` are still passed as a **SQL value**, not treated as a closing quote of the SQL string literal.
- Concatenated SQL parts consist solely of **fixed literals** written by the developer.
- In practice, this example **does not need dynamic SQL**; its purpose is to illustrate the `EXECUTE ... USING` mechanism.

In PL/pgSQL, `EXECUTE ... USING` applies to value parameters in statements that support this mechanism. For SQL structural elements like table/column names, an identifier cannot be passed simply using placeholder `$1`. In addition, when writing dynamic SQL with DDL/utility statements, understand the syntax and limitations of each statement type; **never assume `USING` parameterizes every SQL position**.

### Easily confused syntax

```sql
-- INCORRECT: $1 here is not a table name in FROM.
EXECUTE 'SELECT count(*) FROM $1' USING 'app.orders';

-- CORRECT FOR VALUE SEPARATION:
EXECUTE 'SELECT count(*) FROM app.orders WHERE status = $1'
    INTO v_count USING p_status;
```

The first snippet does not convert the value `'app.orders'` into an identifier. The second snippet uses `$1` properly in a value-expression position. This is the same principle as calling prepared statements in application code.

## 6. Dynamic identifiers: allowlists and format('%I') instead of raw strings

If a function must select between two tables `app.orders` and `app.archived_orders`, have the caller supply a **business key** rather than passing a raw SQL fragment:

```sql
CREATE OR REPLACE FUNCTION app.count_orders_in_dataset(
    p_dataset text,
    p_tenant_id uuid,
    p_status text
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_table text;
    v_count bigint;
BEGIN
    CASE p_dataset
        WHEN 'current' THEN v_table := 'orders';
        WHEN 'archive' THEN v_table := 'archived_orders';
        ELSE
            RAISE EXCEPTION 'Unsupported dataset'
                USING ERRCODE = '22023';
    END CASE;

    EXECUTE format(
        'SELECT count(*) FROM %I.%I ' ||
        'WHERE tenant_id = $1 AND status = $2',
        'app',
        v_table
    )
    INTO v_count
    USING p_tenant_id, p_status;

    RETURN v_count;
END;
$$;
```

The function selects only from two developer-defined table names. `format('%I')` handles **identifier** syntax; `USING` handles **values**. The tables must exist and contain the corresponding columns; whether selecting the `archive` dataset is permitted also requires caller/tenant authorization checks under business rules and DB roles.

| Component | Accepted source | How to place in SQL |
| --- | --- | --- |
| Dataset key `current` / `archive` | Validated enum/allowlist | Map to application-managed table name |
| Schema and table | Identifiers chosen from trusted config/metadata | Quote **each** identifier with `%I.%I` |
| `tenant_id` | Authoritative principal or authentication mechanism | `$1` via `USING` |
| `status` | Validated input value | `$2` via `USING` |
| Direction `ASC` / `DESC` | Allowed enum | Fixed SQL literal, not `%I` or `$1` |

**Distinction:** `format('%I', 'app.orders')` creates **one identifier** with a dot in its name, unlike `format('%I.%I', 'app', 'orders')`, which produces a schema-qualified table name. PostgreSQL's `%L` quotes a **literal value**, not an identifier; `%s` inserts text without identifier quoting. It is best to use `USING` to bind values in dynamic DML instead of manually quoting literals.

Using `quote_ident` or `%I` alone without an allowlist and authorization can still let a caller access a **validly named yet unauthorized table**. Identifier syntax escaping and authorization are two separate responsibilities.

## 7. SECURITY INVOKER and SECURITY DEFINER: injection can become privilege escalation

PostgreSQL distinguishes two key mechanisms:

- **`SECURITY INVOKER`** (default): the function runs with the privileges of the calling role. If the caller cannot read a table, the function normally cannot use higher privileges to read that table either.
- **`SECURITY DEFINER`**: the function runs with the privileges of the **role owning the function**. This is an intentional mechanism to perform delegated operations through a narrow entry point, yet it becomes dangerous when the body contains unsafe dynamic SQL.

Suppose a `SECURITY DEFINER` function has permission to read a sensitive table, accepts `p_filter`, and concatenates it into `WHERE`. If a caller only holds `EXECUTE` on the function, they can still steer the query executed **with the function owner's privileges**. This is where injection combined with overly broad privileges creates privilege-escalation risk.

```mermaid
flowchart TD
    U["Low-privilege caller"] --> F["SECURITY DEFINER function"]
    F --> Q{"Concatenates input into dynamic SQL?"}
    Q -->|"Yes"| V["Altered query can run with function owner privileges"]
    Q -->|"No"| S["Controlled query; business policy still needed"]
    V --> D[("Tables / functions within owner scope")]
    S --> D
```

**Multi-layer mitigations:**

1. Prefer `SECURITY INVOKER` when privilege elevation is unnecessary.
2. When `SECURITY DEFINER` is required, assign a **dedicated owner** that is not a superuser, does not own all data, and holds no excessive permissions.
3. Grant `EXECUTE` only to roles genuinely allowed to invoke it; revoke default `PUBLIC` grants.
4. Never concatenate input into SQL; use static queries, or `EXECUTE ... USING` and identifier allowlists.
5. Protect `search_path`, object name resolution, and nested function calls to avoid invoking caller-controlled objects.
6. Verify tenant, object, and business state using authoritative data; never treat a valid UUID or a claimed `role=admin` as proof of authorization.

### DEFINER example exclusively for privileged reporting tasks

Suppose an internal admin service is genuinely authorized to view order counts by status **system-wide**. Do not expose such functionality to ordinary clients. The function is created inside a transaction so revoking default `EXECUTE` and granting target privileges happen atomically in one deployment step:

```sql
BEGIN;

CREATE OR REPLACE FUNCTION app.ops_count_orders(p_status text)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    v_count bigint;
BEGIN
    IF p_status IS NULL
       OR p_status NOT IN ('pending', 'paid', 'cancelled') THEN
        RAISE EXCEPTION 'Invalid status'
            USING ERRCODE = '22023';
    END IF;

    SELECT count(*) INTO v_count
    FROM app.orders AS o
    WHERE o.status = p_status;

    RETURN v_count;
END;
$$;

-- Deployment process must own/configure a low-privilege owner.
-- Roles app_report_owner and reporting_service must be created beforehand.
ALTER FUNCTION app.ops_count_orders(text) OWNER TO app_report_owner;

REVOKE ALL ON FUNCTION app.ops_count_orders(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.ops_count_orders(text)
    TO reporting_service;

COMMIT;
```

This snippet is an illustrative pattern, not a migration to drop into any environment. `app_report_owner` must own the function per deployment workflow and hold only the needed `SELECT` privilege on `app.orders`; avoid granting `BYPASSRLS`, superuser, or schema-altering rights. `reporting_service` must be an authenticated, controlled admin service identity, **not a shared role for all user connections**.

The function fixes the table to `app.orders`, does not accept caller-chosen table names, does not concatenate input into SQL, and restricts `search_path`. If end users need per-tenant reports, build a **separate** function with its own tenant/row authorization policy; do not reuse a system-wide counting function and expect the frontend to filter results.

### search_path, object shadowing, and function hijacking

In PostgreSQL, unqualified table/function names can be resolved according to `search_path`. A schema where the caller can create objects, or a temporary object, can alter resolution when a high-privilege function uses unqualified names.

Therefore, a tightly designed `SECURITY DEFINER` should use **schema-qualified names** for important objects, set `SET search_path` to trusted schemas only, and place `pg_temp` after trusted schemas when needed. The example above uses `app.orders` and built-ins scoped via `pg_catalog`. Locking down `search_path` does not replace auditing other functions, operators, and objects invoked in the body, especially components that could be influenced by the caller.

### RLS and tenant context

Row-Level Security (RLS) can add tenant isolation, yet PostgreSQL has policy-exempt cases such as superusers, roles with `BYPASSRLS`, and ordinarily the table owner (absent additional settings like `FORCE ROW LEVEL SECURITY`). A `SECURITY DEFINER` running as the table-owning role can behave differently from the calling role.

If the system passes the tenant through an application-assigned session setting, verify whether the SQL-executing role can alter that setting. **A session setting is not automatically proof of authorization if arbitrary SQL can be executed.** SQL injection defense, DB privileges, and tenant identification must be designed coherently.

## 8. Do not inspect procedures only at the call layer

A Java, Node.js, or Python API can call a stored procedure syntactically safely while still having injection points in deeper layers.

```ts
// Backend uses bind parameters; no direct injection at the call site.
await pool.query(
  "SELECT app.count_orders_in_dataset($1, $2, $3)",
  [validatedDataset, principal.tenantId, validatedStatus]
);
```

This is a valid layer of defense, yet you must trace further:

- Does `count_orders_in_dataset` use dynamic SQL?
- Are table names and selected fields on an allowlist?
- Do values inside dynamic SQL go through `USING` or an equivalent binding mechanism?
- Does the function call other functions, triggers, extensions, or query high-privilege views?
- Which role is the **effective execution role**? Is the function `SECURITY DEFINER`?
- Can it access tables, rows, or tenants outside the API's intended scope?

Inspection must not stop at API source code. With stored procedures, **the entire execution chain inside the DB** is part of the attack surface.

### Second-order injection from stored data

Suppose a configuration table holds `report_filter` or `source_table` previously written by a user or partner system. Storing that value with a prepared statement **does not make it trustworthy**. A batch job reading the config field back and concatenating it into `EXECUTE` can cause **second-order SQL injection**: data becomes a command only at the later point of use.

```text
Client/partner → stores filter in DB using parameter
          ↓
Batch job reads filter from DB
          ↓
Function concatenates filter into dynamic SQL
          ↓
SQL injection occurs at the second-order usage step
```

Therefore, when tracing sources of dynamic SQL, never stop at "the data came from an internal table." Determine who can write to that table, how values are updated, and whether the function uses it as **data** or **syntax**.

## 9. Defenses cannot substitute for one another

| Control | Solves | Does not solve on its own |
| --- | --- | --- |
| Static SQL in function | Avoids building SQL syntax from input when only values vary | Object authorization or HTML rendering |
| `EXECUTE ... USING` | Binds values in PL/pgSQL dynamic SQL | Table/column names, keywords, or structural fragments |
| Identifier allowlist | Selects approved tables/columns/query branches | Caller authorization on individual resources if unchecked |
| `format('%I')` / `quote_ident` | Quotes identifiers per PostgreSQL syntax | Does not prove the identifier is authorized |
| Parameterized call from backend | Prevents injection in the function-calling query | Injection inside the function |
| `SECURITY INVOKER` | Uses caller privileges instead of elevating to owner | Caller may still hold overly broad privileges |
| Tightly designed `SECURITY DEFINER` | Creates a narrow privilege gate for special-privilege tasks | Can expand injection impact if code/owner/policy is flawed |
| DB grants/RLS | Restricts tables, rows, actions per configuration | Does not remove injection syntax; has exceptions and config conditions |
| Input validation | Rejects out-of-contract types/enums/ranges | Valid text can still be dangerous if concatenated into SQL |
| Timeouts, quotas, auditing | Limits/monitors resource abuse and aids investigation | Does not guarantee queries cannot be manipulated |

An application can combine **all** applicable defenses at once: clear input contracts, static queries or parameterization, allowlists for identifiers, object authorization, least DB privileges, resource limits, and realistic testing.

## 10. Differences across database management systems

The concept **"bind values, choose structure from code"** applies broadly, yet DBMS syntax and capabilities differ.

### PostgreSQL: PL/pgSQL

- Static SQL with PL/pgSQL variables is preferred when structure does not change.
- Dynamic SQL: `EXECUTE command_string INTO ... USING ...`; `USING` binds **values**.
- Dynamic identifiers: `format('%I', name)` or `quote_ident`, combined with an allowlist.
- Function privileges: `SECURITY INVOKER` / `SECURITY DEFINER`, `GRANT EXECUTE`, `search_path`, and RLS.
- For DDL or utility statements, never assume all placeholders behave like data queries; consider specialized APIs and identifier quoting.

### SQL Server: T-SQL

SQL Server provides dynamic SQL and `sp_executesql` to separate statements from **parameter values**:

```sql
-- T-SQL: value parameters separated from the dynamic SQL string.
DECLARE @sql nvarchar(max) =
    N'SELECT COUNT(*) FROM dbo.Orders ' +
    N'WHERE TenantId = @tenant AND Status = @status';

EXEC sys.sp_executesql
    @sql,
    N'@tenant uniqueidentifier, @status nvarchar(20)',
    @tenant = @TenantId,
    @status = @Status;
```

The example assumes `@TenantId` and `@Status` exist in the procedure or batch and were determined by an appropriate contract/authorization check. If a dynamic table name is needed, `@tenant` cannot substitute for an identifier; use an allowlist and `QUOTENAME` for identifiers rather than concatenating raw table names. SQL Server has privilege mechanisms such as `EXECUTE AS` and ownership chaining; when assessing privilege escalation, evaluate this DBMS's privilege model rather than directly imposing PostgreSQL assumptions.

### Oracle and MySQL

- **Oracle PL/SQL:** provides `EXECUTE IMMEDIATE ... USING` to bind values in dynamic SQL. For identifiers, use an allowlist and appropriate name-checking mechanisms (such as functions in `DBMS_ASSERT` when properly applied); execution authorization must still be checked.
- **MySQL:** stored programs can use prepared statements in supported contexts; parameter markers are for values, not table names. Stored routines have `SQL SECURITY DEFINER` or `INVOKER` contexts and specific dynamic SQL limitations; review against the actual version, routine type, and configuration.

Do not copy `EXECUTE ... USING`, placeholders, or identifier quoting rules verbatim from one DBMS to another. Consult **documentation for the exact dialect/provider in use** and run integration tests to verify functionality and effective privileges.

## 11. Common mistakes when using functions/procedures

| Mistake | Dangerous cause | Fix |
| --- | --- | --- |
| "The backend bound parameters during `CALL`, so the function is safe" | The function may concatenate values into dynamic SQL | Audit the function body and all deeper calls |
| Concatenating `p_status` into an `EXECUTE` string | Values can alter condition syntax | Static SQL or `EXECUTE ... USING` |
| `EXECUTE 'SELECT ... FROM $1' USING table_name` | `$1` is a **value** position, not a table identifier | Map table key, quote identifier with `%I` |
| Using `format('%s', p_table)` with external data | `%s` inserts verbatim without identifier quoting | Allowlist and `%I` for identifiers |
| Using `format('%I', 'app.orders')` for schema.table | Becomes a single identifier containing a dot, not two identifiers | `format('%I.%I', 'app', 'orders')` |
| Using only `quote_ident`, no authorization | Allows selecting a real yet **unauthorized** table | Business key, trusted metadata, authorization checks |
| Running `SECURITY DEFINER` with an admin owner | Injection bugs can execute with overly broad privileges | `INVOKER` when possible, dedicated low-privilege owner |
| Leaving `SECURITY DEFINER` with an arbitrary search path | May resolve to unintended objects or functions in untrusted schemas | Lock search path, schema-qualify, control writable schemas |
| Not revoking `EXECUTE` from `PUBLIC` | Unintended callers may invoke privileged functions | `REVOKE` and role-based `GRANT` in deployment workflow |
| Checking only that tenant UUID format is valid | Valid UUID does not prove tenant authorization | Obtain tenant from auth or authoritative DB policy |
| Using RLS without understanding effective role | Function owner/`BYPASSRLS` may not be subject to the same policy | Test effective permissions and RLS configuration |
| Trusting config values read back from tables | Data may have been written earlier by external actors | Treat all input sources as untrusted at SQL sinks |
| Blocking a few strings like `DROP`, `OR`, `--` | Other syntactic variants can still affect queries | Structural data separation, contract validation |
| Returning raw SQL errors and statement text | Exposes schema, query, internal information | Stable public errors, controlled logging |

### SQL injection can happen without EXECUTE — and logic flaws without injection

Distinguish SQL injection from **query design flaws**. A static SQL function accepting an arbitrary client-supplied `p_tenant_id` can read the wrong tenant: that is usually an authorization flaw, not necessarily SQL injection. Likewise, a function using `SELECT *` and returning more data than needed can leak information even without string concatenation.

On the other hand, a static SQL function can call another function that builds dynamic SQL, or invoke external database code. Injection still exists in that execution chain. Security reviews must locate **every point where data is interpreted as syntax**, not just search for the `EXECUTE` keyword in a single file.

## 12. Testing SQL injection in functions

A good test suite needs **two dimensions**: valid requests work correctly, and malicious data cannot alter SQL structure, access unauthorized tables, or cause unintended side effects. Run injection-payload tests against an **isolated test database**, never on production data.

| Scenario | Input data | Expected outcome |
| --- | --- | --- |
| Valid value | `p_status = 'paid'` | Counts exact records for the permitted status and tenant |
| Quote in string | `O'Reilly` in an appropriate text field | Treated as a value; does not alter SQL structure |
| Nested boolean expression in input | `paid' OR TRUE --` | Does not alter the `WHERE` clause when bound |
| Semicolons, comments | Input containing `;` or `--` | Does not inject extra commands/SQL statements |
| Out-of-enum input | `p_status = 'unknown'` | Controlled rejection if the function has an enum contract |
| NULL | `p_status = NULL` | Per contract: reject or handle with exact semantics; never turn into an open filter |
| Unknown identifier | `p_dataset = 'internal_tokens'` | Rejected by allowlist |
| Fragment replacing table name | `p_dataset = 'orders JOIN ...'` | Never enters SQL source |
| Special chars in valid identifier | Table name with space in trusted metadata | Identifier quoted per dialect; does not split into multiple SQL tokens |
| Another tenant | Tenant B's UUID while principal belongs to A | Returns no B data; rejected by backend/DB policy |
| Role not allowed to call function | Caller lacks `EXECUTE` | Denied by DB |
| Role lacks `SELECT` | `SECURITY INVOKER` function accesses forbidden table | Denied by DB |
| `SECURITY DEFINER` function | Caller has `EXECUTE` but lacks broader data rights | Function returns only policy-permitted results |
| Spoofed search_path | Caller has colliding object in writable schema | Does not cause the function to invoke the wrong object |
| Pre-stored data | Filter from DB contains SQL-syntax-like string | Uses binding/allowlist at runtime |
| Transient DB errors | Timeout, deadlock, connection drop | Handled cleanly without infinite retries or switching to an admin role |

### Behavioral testing example

Suppose `app.orders` in the test DB has three rows:

- Two orders for tenant A: one `paid`, one `pending`.
- One order for tenant B: status `paid`.

Calling `app.count_orders_by_status(tenant_A, 'paid')` must return `1`, not `2`; calling with an out-of-enum `status` must raise a validation error; calling from a role lacking table permissions under `SECURITY INVOKER` must fail. From the service layer, attempting to request tenant B while authenticated as tenant A must be rejected **before or at the authorization boundary**, even though `tenant_B` is a valid UUID.

For dynamic functions, test an out-of-allowlist `p_dataset` and verify no arbitrary statement executes. For `EXECUTE ... USING`, pick a valid free-text field allowed to contain quotes or semicolons to prove the string is treated as **a single value**. Do not compare only HTTP statuses: inspect DB data, out-of-scope tables, and related side effects.

### Checking final SQL and effective privileges

A complementary check in a test environment is logging or observing the statement template used by the function along with the bound parameter types. Never log sensitive literal values, SQL text containing secrets, or user PII into application logs. Snapshotting the SQL template can catch a developer accidentally replacing `USING` with string concatenation.

To prove **least privilege**, integration tests must run using a role equivalent to production, covering `EXECUTE`, `SELECT`, inherited permissions, `search_path`, and actual RLS. Mocking the database can verify function calls, yet cannot prove whether the function owner holds dangerous permissions.

## 13. Checklist for reviewing functions/procedures in a codebase

1. **Scope:** Through which endpoints, queues, ORMs, triggers, or batches is the function invoked? Does it receive external data directly or indirectly?
2. **Data sources:** Do strings entering the body come from untrusted payloads, DB columns, metadata, files, or messages?
3. **Dynamic SQL:** Are there uses of `EXECUTE`, `EXEC`, `sp_executesql`, `EXECUTE IMMEDIATE`, or equivalent APIs?
4. **Values:** Do all variables in value positions use static SQL or proper binding (`USING`/parameter API) instead of concatenation?
5. **Structure:** Do schema, table, and column names, `ORDER BY`, keywords, and dynamic conditions come from trusted allowlists/metadata and dialect-safe quoting?
6. **Authorization:** Is the caller actually authorized for the tenant, dataset, and action? Does the function blindly trust input-declared roles or tenants?
7. **Effective role:** Does the function run as INVOKER or DEFINER? Is the owner a superuser, table owner, `BYPASSRLS` role, or broadly privileged?
8. **Function entry point:** Is `EXECUTE` exposed to `PUBLIC` or unnecessary roles? Were temporary grants revoked?
9. **Object resolution:** Are `search_path` and object/function names in the body safe if callers can create objects in other schemas or temporary schemas?
10. **Downstream:** Does the function call other functions, triggers, extensions, external programs, or higher-privilege services?
11. **Limits:** Could the query run too long, scan too many rows, hold long locks, or consume unbounded resources?
12. **Output data:** Can results expose sensitive tables/columns or flow into HTML/templates/AI tools without context-appropriate defenses?
13. **Errors and logs:** Are invalid input, forbidden, and system errors distinguished without exposing queries/stack traces/secrets to clients?
14. **Testing:** Are valid inputs, injection payloads, real role privileges, cross-tenant access, and second-order injection all tested?

## 14. Self-assessment exercises

**Scenario 1.** A backend uses `SELECT app.search_orders($1)` with a bind parameter. Inside `search_orders`, the body calls `EXECUTE '... WHERE customer = ''' || p_customer || ''''`. Has the backend fully prevented SQL injection?

**Answer:** No. The outer call is parameterized, yet the new SQL statement built inside the function still interpolates data. Static SQL or `EXECUTE ... USING` is required for `p_customer`.

**Scenario 2.** In PL/pgSQL, to let users choose `orders` or `archived_orders`, a developer writes `EXECUTE 'SELECT ... FROM $1' USING p_table`. Why doesn't this work?

**Answer:** Placeholder `$1` is for values inside expressions, not table names in `FROM`. Accept a business key via an allowlist, map it to a fixed identifier, and use `format('%I.%I', schema, table)` if constructing a table name.

**Scenario 3.** A function does not concatenate strings and uses static queries, yet runs `SECURITY DEFINER` and lets callers send any `tenantId`. What issue can arise?

**Answer:** A serious **authorization flaw**: the query remains safe from SQL injection, yet callers can request another tenant's data within the owner's scope. Enforce tenant authorization from an authoritative source, restrict owner/`EXECUTE`, and define clear data policies.

**Scenario 4.** A function uses `format('%I', p_table)` and has no syntax-breaking injection. A client can still choose a table containing secrets that the DB owner has permission to read. Is it safe?

**Answer:** No. Identifier quoting keeps the input as a single identifier, yet does not enforce **authorization to choose the resource**. Allowlists/authorization, restricted DB grants, and avoiding overly broad `SECURITY DEFINER` are required.

**Scenario 5.** A batch job retrieves a `filter` string from a configuration table and concatenates it into dynamic SQL. Why doesn't the fact that the value was stored using a prepared statement guarantee safety?

**Answer:** Prepared statements only protect the **initial write** operation. When the batch job reads and turns that content into query syntax, it creates **second-order SQL injection**. Validation and binding must be applied at the later point of use.

## 15. Summary of practical principles

In a stored procedure that is secure against injection, we should observe the following properties:

1. **Controlled query structure:** prefer static SQL; dynamic SQL branches select only application-defined structures.
2. **Values are never interpolated into code:** use static SQL variables or `EXECUTE ... USING` / dialect-appropriate parameter APIs.
3. **Identifiers are determined and quoted properly:** allowlist + `format('%I')`/corresponding API; never confuse identifiers with bind values.
4. **Restricted execution privileges:** `SECURITY INVOKER` when possible; `SECURITY DEFINER` only when genuinely needed, with a low-privilege owner, controlled `EXECUTE`, and safe `search_path`.
5. **Business authorization checked independently:** tenant, object, action, and state must rely on authoritative identity and data.
6. **Tested on real execution paths:** including nested function calls, stored data, DB privileges, RLS, errors, and side effects.

**Remember:** SQL injection can live **inside a function**, even when the backend invokes it with prepared statements. A stored procedure is a place to put logic, not an automatic security barrier. Only when untrusted data is kept in the role of **values**, SQL structure is controlled, and execution privileges are restricted does a function contribute to proper injection defense.
