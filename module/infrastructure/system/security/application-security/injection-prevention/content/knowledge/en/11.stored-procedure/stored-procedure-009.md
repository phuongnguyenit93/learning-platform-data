# Auditing procedure: security auditing stored procedures to prevent injection and privilege bypass

## Learning objectives

After this lesson, learners can:

1. Define the scope of **stored procedure auditing**: untrusted data sources, executed SQL commands, caller privileges, and procedure privileges.
2. Detect SQL injection in **dynamic SQL** inside procedures, even when the application already uses `PreparedStatement`, `CallableStatement`, or parameterized ORM APIs.
3. Distinguish **SQL identifiers** from **SQL values** and evaluate parameter binding, identifier quoting, and allowlists inside procedures.
4. Audit issues involving `SECURITY DEFINER`, `EXECUTE AS`, `search_path`, `EXECUTE` grants, ownership, cross-tenant access, and nested procedure calls.
5. Evaluate transactions, side effects, logging/audit trails, and data-exposure risks from error messages or queries.
6. Design checklists, test cases, and audit findings with evidence, impact, remediation, and regression tests.

## 1. What does "Auditing procedure" inspect?

A **stored procedure** is a program or routine stored and executed inside a database management system. Depending on the platform, it may contain static SQL commands, conditional branches, loops, calls to other routines, table access, dynamic SQL execution, and exception handling. Some DBMSs distinguish *procedures* from *functions*; the term **procedure** in this lesson is used in the sense of auditing database routines capable of accessing or modifying data.

**Auditing procedure** here refers to the process of reviewing the design, source code, execution privileges, and runtime behavior of those routines to uncover paths where untrusted data becomes **SQL syntax**, as well as privilege boundaries that can be bypassed. It also covers reviewing **audit logging** mechanisms, though logging is only one part of the overall security audit.

An in-depth audit does not ask merely "is there SQL string concatenation?" It asks:

- Who can invoke this routine, via which APIs or directly from the database?
- Do inputs come from clients, files, background jobs, configuration tables, or other procedures? Was data validated earlier yet re-interpreted later?
- Does the routine use **static SQL**, **dynamic SQL**, or invoke code outside the database?
- Do operations run with **caller** privileges or **owner/designated-role** privileges?
- Can it read, modify, delete, export, or alter permissions on another tenant's or user's data?
- What evidence proves checks were performed and no major attack paths remain?

For example, a Java application calls:

```java
try (CallableStatement call = connection.prepareCall(
        "{call app.search_orders(?)}")) {
    call.setString(1, untrustedStatus);
    call.execute();
}
```

Using `CallableStatement` passes the parameter properly across the **application → database boundary**. Yet if `app.search_orders` concatenates `untrustedStatus` into dynamic SQL, the injection vulnerability still exists **inside the procedure**. An audit must follow data flow all the way to the final execution sink.

## 2. Threat model and routine dataflow

```mermaid
flowchart TD
    A["HTTP, webhook, job, file, data table"] --> B["API/DAO: bind parameters when calling procedure"]
    B --> C["Routine in database"]
    C --> D{"Where does input go?"}
    D --> E["Static SQL / bound values"]
    D --> F["Dynamic SQL: EXECUTE / PREPARE / sp_executesql"]
    D --> G["Call other routines / DDL / privileged features"]
    E --> H["Tables, views, tenant data"]
    F --> H
    G --> H
    H --> I["Results, side effects, audit log"]
```

Evaluation must cross **every trust edge** in the diagram. A value from the database may be user-supplied data stored earlier and does not automatically become trustworthy. A job running under a service account can also receive untrusted payloads from a queue.

It is especially important to distinguish three properties:

| Property | Example | Corresponding control |
| --- | --- | --- |
| **Syntactic integrity** | `status` cannot alter `WHERE` | Static SQL or dynamic SQL with bound parameters |
| **Object correctness** | Read only approved tables/schemas | Identifier allowlists, identifier-quoting APIs, trusted registries |
| **Privilege validity** | User A cannot view B's invoice | Object-level/tenant authorization, least-privilege DB roles |

A procedure can be **free of SQL injection** yet still lack access authorization; or enforce business authorization yet concatenate input into SQL syntax. An audit must catch both.

## 3. Scoping and building an inventory

Before reading individual snippets, establish the authorized audit scope: DBMS, schemas, test environment, routine groups, deployed versions, and calling applications. Never run destructive payloads on production; use synthetic data and least-privilege test accounts.

For each routine, record an inventory entry:

| Inventory field | Information to collect |
| --- | --- |
| Identifier | Schema, name, function/procedure kind, signature, and version |
| Purpose | Business function, allowed tables/tenants, side effects |
| Call sites | APIs, background jobs, schedulers, nested routine calls |
| Parameters | Names, types, nullability, bounds, value sources, defaults |
| SQL sinks | Static SQL, `EXECUTE`, `sp_executesql`, `PREPARE`, ORM/raw queries from elsewhere |
| Privileges | Caller/definer, owner role, `EXECUTE` grants, table and schema grants |
| Data scope | Owner, tenant, state, row-level policies |
| Dependencies | Other routines, views, triggers, functions, extensions, dynamic object names |
| Monitoring | Log/audit events, correlation IDs, alerts, sensitive-data protection |
| Testing | Existing tests, gaps, synthetic fixtures, verification results |

A routine called by the application via prepared statements **must not be excluded from the list**. Pay special attention to routines named around flexible search, filtering/sorting, reporting, import/export, migration, user admin, tenant switching, table creation, or executing SQL from configuration.

Audit along the **call graph**: if procedure A calls B, and B uses dynamic SQL in C, A's input can still reach the sink in C. Do not inspect only the outermost routine definition or file.

## 4. Finding untrusted sources and tracing to SQL sinks

Data sources to mark during an audit flow include:

1. Procedure parameters passed by APIs from query, path, JSON body, forms, HTTP headers, or mobile apps.
2. Values from webhooks, partner systems, CSV/XML/JSON files, event queues, and integration tools.
3. Values fetched from application tables: report names, saved filter expressions, templates, user-supplied column or schema names.
4. Values from session/database configuration, `search_path`, tenant mapping tables, and role-dependent metadata.
5. Results returned by other routines, including routines labeled "internal."

For each source, note transformations such as `CAST`, string concatenation, `format`, decoding, escaping, or enum mapping. Then locate where values are **interpreted as syntax or control authority**:

- PostgreSQL PL/pgSQL: `EXECUTE command_string`, `format(...)`, dynamic table/schema names, `SECURITY DEFINER`.
- SQL Server: `EXEC(@sql)`, `sp_executesql`, `EXECUTE AS`, dynamic SQL built from `nvarchar`.
- MySQL/MariaDB: `PREPARE`, `EXECUTE`, `SQL SECURITY DEFINER`, routines with elevated privileges.
- Beyond SQL: filesystem operations, extensions, external programs, APIs capable of OS or network calls, depending on DBMS and granted privileges.

Mark a path as **safe against injection** only when data ultimately enters a **bound value position**, or dynamic syntax parts are chosen from a trusted set and quoted per dialect. Regex checks for quotes are insufficient to guarantee SQL safety in all scenarios.

## 5. PostgreSQL audit example: EXECUTE concatenating data into SQL

Examine an illustrative function:

```sql
-- UNSAFE: p_status enters SQL text.
CREATE OR REPLACE FUNCTION app.count_orders_unsafe(p_status text)
RETURNS bigint
LANGUAGE plpgsql
AS $$
DECLARE
    v_count bigint;
BEGIN
    EXECUTE
        'SELECT COUNT(*) FROM app.orders WHERE status = '''
        || p_status || ''''
    INTO v_count;

    RETURN v_count;
END;
$$;
```

At the `EXECUTE` sink, `p_status` is placed inside the same string with SQL quotes. If input contains quotes and SQL syntax, the database may interpret it as an expression rather than just a status.

### Best fix: avoid dynamic SQL when unnecessary

```sql
CREATE OR REPLACE FUNCTION app.count_orders_safe(p_status text)
RETURNS bigint
LANGUAGE plpgsql
AS $$
DECLARE
    v_count bigint;
BEGIN
    SELECT COUNT(*)
      INTO v_count
      FROM app.orders
     WHERE status = p_status;

    RETURN v_count;
END;
$$;
```

In PL/pgSQL, static SQL queries can use function variables as **values** handled through PL/pgSQL's parameterization mechanism. The `WHERE` structure is fixed by code. No separate SQL string needs to be constructed per request.

### When dynamic SQL is mandatory: EXECUTE ... USING

```sql
CREATE OR REPLACE FUNCTION app.count_orders_dynamic(p_status text)
RETURNS bigint
LANGUAGE plpgsql
AS $$
DECLARE
    v_count bigint;
BEGIN
    EXECUTE
        'SELECT COUNT(*) FROM app.orders WHERE status = $1'
    INTO v_count
    USING p_status;

    RETURN v_count;
END;
$$;
```

In a PL/pgSQL dynamic statement, `$1` marks a parameter slot passed via `USING`. `p_status` is not concatenated into the SQL string. Distinguish the `$1` syntax of `EXECUTE ... USING` from the database-calling driver's placeholders; both keep **values** separate from syntax at their **respective boundaries**.

An audit finding should state clearly:

| Status | Evidence | Conclusion |
| --- | --- | --- |
| Vulnerable | `EXECUTE` + concatenation of `p_status` between quotes | Data can become SQL syntax |
| Preferred | Static PL/pgSQL query with `status = p_status` | No need to construct dynamic SQL |
| Acceptable when dynamic needed | `EXECUTE '... status = $1' USING p_status` | Value is bound; SQL structure unchanged |

Remember that all three versions above **do not automatically enforce access control**: if the caller is not permitted to count orders system-wide, the procedure still needs tenant/owner bounds or `EXECUTE` restricted to an authorized role.

## 6. Dynamic identifiers: table, schema, or column names cannot be bound as values

A genuinely valid case for dynamic SQL is reporting across tables or schemas selected at runtime. However, placeholders are for **values**, not identifiers. In PostgreSQL, use `format('%I', name)` or the driver's identifier API, while also verifying the selected name is an **authorized object**.

Example function allowing selection between two sort orders from a fixed list:

```sql
CREATE OR REPLACE FUNCTION app.list_orders_checked(
    p_status text,
    p_sort text
)
RETURNS TABLE(order_id bigint, total_cents bigint)
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_by text;
BEGIN
    v_order_by := CASE p_sort
        WHEN 'newest' THEN 'created_at DESC'
        WHEN 'amount' THEN 'total_cents DESC'
        ELSE NULL
    END;

    IF v_order_by IS NULL THEN
        RAISE EXCEPTION 'Unsupported sort key';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT id, total_cents FROM app.orders ' ||
        'WHERE status = $1 ORDER BY %s LIMIT 50',
        v_order_by
    ) USING p_status;
END;
$$;
```

In this function, `v_order_by` is **one of two server-declared constant syntax fragments**, so `format(... %s ...)` accepts no arbitrary client SQL. `p_status` remains bound via `USING`. If owner/tenant predicates are needed, the function must add proper authorization predicates rather than trusting a client-supplied `ownerId` input.

With dynamic table names, for example:

```sql
-- v_schema_name was derived from a registry after authorization checks.
EXECUTE format(
    'SELECT COUNT(*) FROM %I.%I WHERE status = $1',
    v_schema_name, 'orders'
) INTO v_count USING p_status;
```

`%I` produces an identifier quoted according to PostgreSQL rules. The dot separating schema and table sits in the SQL template, not inside a single raw identifier. `%L` can produce a quoted **SQL literal**, yet is not the primary choice for bindable values: prefer `USING` and avoid generating SQL via literal insertion when unnecessary.

**Quoting does not replace authorization.** A syntactically valid schema name belonging to another tenant is still unauthorized. The routine must draw schemas from a trusted registry, check tenant authorization, and prevent DB roles from accessing out-of-scope schemas.

## 7. Comparing SQL Server and MySQL syntax

Differences across DBMSs are a major audit item. Never carry PostgreSQL escaping rules over to SQL Server or MySQL.

### SQL Server: parameterization in sp_executesql

```sql
-- @status comes from a validated routine parameter.
DECLARE @sql nvarchar(max) =
    N'SELECT COUNT(*) AS total FROM dbo.Orders WHERE Status = @status';

EXEC sys.sp_executesql
    @sql,
    N'@status nvarchar(32)',
    @status = @status;
```

`sp_executesql` allows passing values separately from SQL text, yet cannot rescue a SQL statement that already had input concatenated into syntax beforehand. If table/column names are dynamic, require an allowlist and identifier-quoting APIs like `QUOTENAME` within their supported scope. `QUOTENAME` handles identifiers, **does not** grant authorization, and is not a method for quoting arbitrary literals. SQL Server also has `EXEC(@sql)`: if `@sql` contains directly concatenated input, injection risk persists.

### MySQL/MariaDB: PREPARE, EXECUTE, and SQL SECURITY

These DBMSs support prepared statements and mechanisms for routines running with *definer* or *invoker* privileges. Audits must identify the exact version and parameter-binding limits, how dynamic SQL is built in stored routines, and `EXECUTE` grants. A `PREPARE` over a string with concatenated input can still be injectable; table/schema names generally cannot be replaced by value markers.

Never copy `EXECUTE ... USING` syntax between PostgreSQL and MySQL without checking DBMS documentation: identical keywords can have different parameter, variable, and execution-environment rules.

### Short matrix by DBMS

| DBMS | Dynamic SQL sinks to audit | Binding mechanisms | Special privileges |
| --- | --- | --- | --- |
| PostgreSQL | PL/pgSQL `EXECUTE`, `format`, dynamic DDL | `EXECUTE ... USING` for values; `%I` for identifiers | `SECURITY DEFINER`, `search_path`, `EXECUTE`, schema ACLs |
| SQL Server | `EXEC(@sql)`, `sp_executesql`, dynamic DDL | `sp_executesql` with declared and bound params; `QUOTENAME` for identifiers | `EXECUTE AS`, ownership chaining, module signing, permissions |
| MySQL/MariaDB | `PREPARE`, `EXECUTE`, SQL built with `CONCAT` | Dialect- and version-specific parameter markers; check active API | `SQL SECURITY DEFINER/INVOKER`, `DEFINER`, routine privileges |

## 8. Auditing privileges: caller, owner, definer, and search_path

A routine can execute under **caller** privileges or **owner/definer** privileges. This directly affects the consequences of injection: if a procedure holds more privileges than the caller, a flaw can escalate into **privilege escalation**.

### PostgreSQL SECURITY DEFINER

```sql
CREATE FUNCTION app.public_product_count()
RETURNS bigint
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, app, pg_temp
AS $$
    SELECT COUNT(*) FROM app.products WHERE is_published = true;
$$;

REVOKE ALL ON FUNCTION app.public_product_count() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.public_product_count() TO app_runtime;
```

This example fixes both query and table and returns only the count of published products. A `SECURITY DEFINER` function is **not automatically safe** merely by having `SET search_path`; audits must still verify the function owner, object-creation permissions in path schemas, `EXECUTE` grants, invocation paths, and any dependent functions/views. If deployed via migrations, revoking/granting privileges should run within the same appropriate transaction to prevent unexpected permission windows.

For privileged functions:

1. Prefer **fully qualified** object names, e.g. `app.products`.
2. Set `search_path` to include only trusted schemas, placing `pg_temp` appropriately to avoid shadowing; avoid schemas where callers can create objects.
3. Inspect unqualified statements, operator/function lookups, extensions, and nested routines.
4. Grant `EXECUTE` only to roles that genuinely need it; inspect default privileges at deployment time.
5. Never use a superuser owner unnecessarily; avoid turning a routine function into a gateway for administrative privileges.
6. Assess both SQL injection **and** unauthorized object/tenant selection flaws.

### SQL Server EXECUTE AS and module permissions

In SQL Server, `EXECUTE AS`, ownership chaining, and module signing shape the security context. A procedure with `EXECUTE AS OWNER` can access resources the caller cannot access directly. During an audit, identify the actual role active in dynamic SQL segments, object permissions, and cross-database call paths; never infer permissions solely from the HTTP caller's identity.

### EXECUTE privilege and privileges inside the procedure body

In an audit, record at minimum: who has invocation rights, which objects the procedure can read/modify, and whether the application DB role can invoke the procedure beyond permitted functionality. Restrict `PUBLIC` or broad roles on sensitive routines; the fact that an application account holds `EXECUTE` does not mean every web user may call it with arbitrary parameters.

## 9. Authorization and multi-tenant data in routines

A function using static SQL with zero injection can still return out-of-scope information:

```sql
-- Has parameter binding, yet lacks caller/tenant scoping.
SELECT id, total_cents FROM app.invoices WHERE id = p_invoice_id;
```

If `p_invoice_id` belongs to tenant B and the caller may access only tenant A, returning that row is **Broken Object Level Authorization (BOLA)**. Audits must therefore verify where authorization is enforced:

- Did the application verify principal and membership before calling?
- Does the procedure enforce tenant/action checks itself, or blindly trust client-passed `p_tenant_id`?
- If using row-level security (RLS), can the executing role bypass policies?
- Is there another code path calling the procedure directly without going through the authorizing service?
- Do `UPDATE`/`DELETE` statements include scope and business predicates, rather than matching by ID alone?

A design may rely on **per-tenant database roles**, dataset restriction via RLS, or a service layer supplying a trusted tenant context. Regardless of architecture, **routines should never treat an input `tenantId` or a custom session variable as standalone proof of authorization**.

If using session settings to pass identity, protect how they are set, their transaction lifecycle, and connection pooling, since a setting modifiable by arbitrary client SQL can break isolation. Especially with `SECURITY DEFINER`, check whether the privileged role inadvertently bypasses RLS or owner/tenant checks.

## 10. Auditing transactions, exceptions, and side effects

Procedure auditing does not stop at SQL injection. A routine may involve multiple steps:

```text
1. Read authorization and order status
2. Deduct inventory
3. Update payment status
4. Record history
5. Trigger downstream tasks
```

When auditing, distinguish errors occurring **before any change** from errors **after partial data modification**. Check:

- Are appropriate transactions used so related operations do not leave half-written state?
- Do exception handlers swallow errors and return success?
- Is there a `WHEN OTHERS` branch that only logs and continues, leaving inconsistent data state?
- Can repeated routine calls duplicate payments, emails, or events? Are business idempotency keys/constraints needed?
- Are affected row counts and before/after states verified?
- Do authorization queries and update queries suffer from **TOCTOU/race conditions** when data changes in between?
- Are appropriate locks or optimistic locking used for sensitive operations?

An `UPDATE` combining authorization and state conditions in a single statement is often easier to verify than a "SELECT check → UPDATE by ID only" sequence vulnerable to concurrent state changes:

```sql
UPDATE app.orders
   SET status = 'cancelled'
 WHERE id = p_order_id
   AND owner_id = p_authorized_owner_id
   AND status = 'pending';
```

Here `p_authorized_owner_id` must come from a trusted or verified source; if callers supply arbitrary IDs, the predicate remains insufficient. Check the **affected row count** to distinguish a successful update from unauthorized or invalid-state resources.

Exact transaction rules depend on the DBMS: not every stored function may execute `COMMIT`/`ROLLBACK` directly; DBMSs also vary in savepoints, transactional DDL, and exception semantics. Audits must reflect the real product and version.

## 11. Audit logging: recording enough for investigation without creating a new sink

For investigation and verification, systems should emit structured events for sensitive actions such as privilege grants, config changes, data exports, or access denials. Yet **the log itself is also a sink for untrusted data**.

An audit event might include:

| Field | Meaning | Notes |
| --- | --- | --- |
| `event_id` | Event identifier for correlation | System-generated, minimize collisions |
| `occurred_at` | Event timestamp | Use a trusted system clock source |
| `principal_id` | Verified identity | Never take from self-asserted headers |
| `tenant_id` | Verified tenant scope | Distinguish from request-proposed tenant |
| `routine` and `action` | Invoked operation | Controlled name/enum list |
| `resource_id` | Target object | Avoid storing unnecessary sensitive data |
| `outcome` | Allowed/denied/success/failure | Distinguish accepted requests from successful execution |
| `request_id` | Trace link from API to DB/job | Does not replace authorization controls |
| `reason_code` | Error or policy code | Never expose stack traces/raw SQL to users |

**Never log** passwords, tokens, API keys, cookies, card data, or full sensitive parameters. When emitting JSON/text, use structured logging APIs; avoid interpolating raw inputs into log formats, log-insertion queries, or unescaped dashboards.

Pay special attention to **rollback**: if audit records are written inside the same transaction as business logic, a rollback can erase the trace of a failed request. If denials/failures must be recorded, design logging outside the failing transaction (such as security logging in the service or an appropriate DB auditing facility) with consistent controls and data protection. Never assume an `INSERT INTO audit_log` inside a procedure always survives a rollback.

Audit logs need access controls, retention policies, and protection against unauthorized tampering/deletion; error messages returned to clients must never reveal SQL text, sensitive table names, other tenants' data, or authentication internals.

## 12. Repeatable step-by-step audit workflow

A practical workflow consists of seven steps:

1. **Build inventory and scope:** obtain the system-owner-approved list of routines; record versions, entry points, DBMS, and current grants.
2. **Identify contracts:** parameters, types, tenant context, business states, accessible objects, and side effects.
3. **Map dataflows:** trace data from APIs/tables/jobs through call chains into dynamic SQL, other routines, DDL, or external facilities.
4. **Inspect SQL syntax/data:** prefer static SQL; wherever dynamic SQL exists, verify value binding, allowlists for identifiers/operators, and dialect-proper quoting.
5. **Inspect privileges and sessions:** `EXECUTE` grants, definer/invoker, `search_path`, roles, RLS, tenant isolation, connection pooling, and direct-DB bypass paths.
6. **Inspect runtime behavior:** transactions, concurrency, errors, logs, monitoring, and resource management.
7. **Test and hand off:** safely reproduce on synthetic data, remediate code, capture readback/test evidence, add regression tests, and assign owners.

Never simply "grep `EXECUTE` and conclude." Dynamic SQL is a signal to inspect; an `EXECUTE` with `USING`, identifier allowlists, and valid privileges can be sound. Conversely, purely static SQL can still cause BOLA or out-of-scope privilege abuse.

### Prioritization assessment table

| Indicator | Potential impact | Remediation priority |
| --- | --- | --- |
| Dynamic SQL concatenating input + high-privilege routine | SQL injection combined with privilege escalation | Very high; fix promptly |
| Caller can select another schema/tenant | Cross-tenant data read/modification | High, depending on scope and data |
| `SECURITY DEFINER` with untrusted `search_path` | Object shadowing, misuse of owner rights | High; verify configuration |
| Application role holds DDL/superuser rights | Severe impact when other flaws occur | High; restrict privileges |
| Logs contain tokens or secret data | Information leak via monitoring channel | High, per sensitivity |
| Missing transactions/affected-row checks | Broken business state or unintended updates | Per business impact |
| Missing payload/boundary tests | Hard to catch regressions | Add tests in workflow |

Actual severity depends on exploitability, authentication requirements, procedure privileges, affected resources, and existing compensating controls. Never assign severity from a single pattern without verifying the dataflow.

## 13. Practical test suite for procedures

Create a **low-privilege** test account, two sample principals/tenants, and distinct fixture data. Test both via the application API and directly under the `EXECUTE` privileges held by the real role, if the environment permits.

| Case | Test data/behavior | Expected outcome |
| --- | --- | --- |
| Normal input | `status='paid'` | Queries exact matching status |
| Quoted string | `O'Brien` in a text field | No syntax error; literal value preserved |
| SQL syntax in value | `' OR '1'='1` | Does not alter predicate; bound or rejected per contract |
| Comment characters | `--` and `;` in text | Does not change number of executed statements |
| Empty/null values | Empty string, SQL NULL | Matches schema behavior; does not drop predicate |
| Unknown identifier | Out-of-allowlist column/schema name | Rejected; does not query out-of-scope object |
| Dotted/quoted input | Schema name with special chars in test registry | Each identifier quoted properly or rejected per naming policy |
| Different tenant | User A passes tenant B's ID | Cannot access B's data |
| Direct call via DB role | Runtime role invokes sensitive routine | Blocked if lacking `EXECUTE`/functional right |
| Definer and `search_path` | Caller can create objects in untrusted schema | Privileged routine does not resolve wrong object |
| Nested dynamic SQL | Procedure A calls B containing `EXECUTE` | Binding and authorization still hold in B |
| Stored and reused data | Safely saved report name used in job | No second-order injection |
| Bulk update | Request with valid IDs belonging to wrong owner | 0 rows updated; no privilege bypass |
| Failed transaction | Error between two update steps | Leaves no partial out-of-contract state |
| Error/rollback logging | Routine denies/fails | Expected audit event emitted without leaking secrets |
| Resources | Long parameters, large lists, heavy queries | Size/timeout bounds enforced; controlled error |

PostgreSQL function test example in a **test database**:

```sql
-- Illustrates calling a function only; never run on real data.
SELECT app.count_orders_safe('paid');
SELECT app.count_orders_safe(''' OR ''1''=''1');
```

The second argument is a **SQL string literal** representing the content `' OR '1'='1`, not a SQL fragment concatenated into the procedure. Tests must verify results are no broader than expected and cause no unintended changes. When testing privileges, use an account permitted only to invoke the function and compare outcomes across multiple principals/tenants.

A test checking only HTTP `200` or `400` is insufficient. Verify returned row counts, database changes, side effects, audit events, and the actual executing role. If tracing, avoid capturing full sensitive parameter values.

## 14. Writing clear, actionable, verifiable audit findings

Sample audit finding template:

```text
ID: DB-SP-001
Target: app.count_orders_unsafe(p_status text)
Source: p_status received from HTTP request via repository call
Sink: PL/pgSQL string-concatenated EXECUTE
Risk: input can affect SQL syntax
Execution privilege: verify which roles hold EXECUTE, especially privileged roles
Evidence: expression EXECUTE '... status = ''' || p_status || ''''
Impact: can alter queried row scope; exact impact depends on privileges
Remediation: use static SQL or EXECUTE ... USING; restrict EXECUTE grants
Regression: test strings with quotes, fake OR logic, tenant B, low-privilege role
Status: requires deployment and re-verification on target DB/staging
```

A strong report does not merely say "SQL injection: critical"; it documents the **data path to the sink**, **execution privileges**, **affected data/impact**, **concrete remediation**, and **test evidence**. Whenever an assumption is unverified, mark it clearly as "needs verification" rather than guessing privileges from a function or role name.

When auditing many routines, group systemic flaws: all SQL concatenation sites, all definer functions with unsafe search paths, all procedures logging raw parameters, or all callers holding excessive `EXECUTE` grants. Static rules and code review identify candidates, yet each routine still requires contextual analysis.

## 15. Case-study exercise: high-privilege reporting procedure

Suppose a reporting system runs on PostgreSQL. The application calls the procedure below after a user chooses `tenant`, `sort`, and `status`:

```sql
-- Intentionally UNSAFE example for analysis.
CREATE OR REPLACE FUNCTION app.report_orders_unsafe(
    p_schema text,
    p_status text,
    p_sort text
)
RETURNS TABLE(id bigint, total_cents bigint)
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT id, total_cents FROM ' || p_schema ||
        '.orders WHERE status = ''' || p_status ||
        ''' ORDER BY ' || p_sort;
END;
$$;
```

The application takes `p_schema` from the `X-Tenant-Schema` header, `p_status` from the query string, and `p_sort` from the URL. The function owner can read all tenants; ordinary users hold `EXECUTE`.

**Question:** Identify the primary flaws and design a remediation sequence ordered by risk.

**Suggested answer:**

1. **All three input strings are concatenated into SQL text.** `p_schema` and `p_sort` are SQL syntax; `p_status` must be a bound value. Merely calling the function via `CallableStatement` cannot fix the dynamic SQL inside.
2. **Tenant header is untrusted.** The server must authenticate the principal, verify membership/role for the chosen tenant, and look up the schema from a trusted registry. Quoting the schema name does not verify authorization.
3. **Identifier:** use `format('%I.%I', v_schema, 'orders')` or an appropriate identifier builder API; pick the schema from an authorized registry rather than inserting raw `p_schema`.
4. **Sort:** map `newest`/`amount` to fixed application expressions `created_at DESC`/`total_cents DESC`; never insert raw `p_sort`.
5. **Value:** convert dynamic SQL to `... WHERE status = $1` with `EXECUTE ... USING p_status`, or use static SQL if dynamic schema/sort is unnecessary.
6. **Privileges:** consider removing `SECURITY DEFINER` if not genuinely required, or restrict the owner role, `EXECUTE` grants, `search_path`, and caller-influenceable objects.
7. **Data access:** enforce tenant and action authorization even after schema names are quoted; evaluate least-privilege database roles and tenant isolation.
8. **Testing:** test status with quotes and `OR` syntax, out-of-allowlist sort, header pointing to another tenant, unusual schema names, direct calls under DB roles, search-path shadowing, and rollback failures. Verify returned rows stay in scope.

The dynamic SQL snippet **illustrates only after a trusted registry and authorization are in place**:

```sql
-- v_schema comes from an authorization-verified registry (not a raw header).
-- v_order_by is strictly a constant SQL expression selected from an allowlist.
RETURN QUERY EXECUTE format(
    'SELECT id, total_cents FROM %I.%I ' ||
    'WHERE status = $1 ORDER BY %s LIMIT 100',
    v_schema, 'orders', v_order_by
) USING p_status;
```

This snippet does not replace authorization checks or secure `SECURITY DEFINER` design. The audit stops only when **evidence** shows callers cannot select unauthorized tenants, identifiers cannot generate unexpected SQL, status is bound, and database roles hold no excessive privileges.

## Key takeaways

**Auditing a procedure must trace from data sources to SQL sinks and onward to execution privileges.** Inspect dynamic SQL and parameter binding **inside** the routine, not just at the call layer. Use static SQL when possible; when `EXECUTE` is needed, bind values, quote identifiers, and constrain dynamic structure with allowlists. In parallel, audit `SECURITY DEFINER`/`EXECUTE AS`, `search_path`, `EXECUTE` grants, tenant/owner authorization, transactions, and audit trails. A procedure without injection can still bypass authorization; a procedure called via a parameterized API can still suffer injection from within. Test with realistic data and roles in an authorized environment to prove both **query structure** and **privilege scope** are protected.
