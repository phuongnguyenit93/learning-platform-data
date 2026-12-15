# Procedure privilege: designing secure stored procedure execution privileges

> **Chapter:** Stored procedure  
> **Lesson:** Procedure privilege  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — studies injection when untrusted data is interpreted as commands, queries, or executable syntax. The module covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, while emphasizing parameterization, output encoding, testing, and context-specific defense. This lesson focuses on **stored procedure/routine privileges**, especially when procedures serve as the boundary between application code and sensitive data.

## Learning objectives

After this lesson, learners can:

1. Distinguish **routine invocation privileges** from **table/resource manipulation privileges** used by the procedure.
2. Explain **definer-rights** and **invoker-rights** and their impact on execution scope when injection or authorization flaws occur.
3. Design `EXECUTE` grants, routine ownership, schema/table permissions, and application accounts following **least privilege**.
4. Identify **privilege escalation** risks when high-privilege procedures process dynamic SQL or select the wrong objects.
5. Read and compare examples across PostgreSQL, MySQL, SQL Server, and Oracle without conflating privilege mechanisms across DBMSs.
6. Build tests for allowed/denied roles, data access permissions, dynamic SQL, and procedure behavior in deployment environments.

## 1. What is procedure privilege?

A **stored procedure** is a routine stored inside a database management system (DBMS) and invoked to perform a defined set of operations. A DBMS may also support **functions** with return values, other routine types, or procedures with distinct transaction characteristics. Specific authorization rules depend on the product and version.

**Procedure privilege** is the set of permissions and security context that determines:

- Who is permitted to **call** the procedure?
- When the procedure runs, **whose privileges** are used to check the internal SQL statements?
- Which tables, columns, schemas, and objects is the procedure allowed to read, modify, or delete?
- When the procedure uses **dynamic SQL**, does the system preserve the intended data/syntax boundary and privileges?
- Can the procedure be abused to perform actions the caller does not have direct permission to perform?

For example, an application account has no direct `UPDATE` permission on the `orders` table, yet is granted `EXECUTE` on the `submit_order(...)` routine. The routine can perform a specific modification needed by the application, within the policy scope defined by the administrator.

This can be a very useful **privilege encapsulation** mechanism. However, if the routine lets the caller supply a table name, arbitrary SQL, or another user's ID and then executes it with elevated privileges, it can become a **privilege escalation path**, even when the client cannot access the table directly.

## 2. Two privilege layers that must be separated

Suppose there is a procedure `app.approve_request(request_id)`:

```text
Caller: app_runtime
        |
        | Has EXECUTE privilege?
        v
Stored procedure: app.approve_request
        |
        | Executes as caller or owner?
        v
UPDATE private.requests
        |
        | Table/row privileges and tenant policy?
        v
Data updated
```

Distinguish between:

| Control layer | Question | Example |
|---|---|---|
| **Routine invocation privilege** | Is the caller allowed to invoke this routine? | `GRANT EXECUTE ON ...` |
| **Execution context** | Does internal SQL run under the caller or another principal? | `SECURITY INVOKER` / `SECURITY DEFINER` |
| **Object privileges** | Does the active context have `SELECT/INSERT/UPDATE/DELETE` on the table? | Object-scoped GRANTs |
| **Business authorization** | Is the caller allowed to approve **this specific object**? | Do not approve another tenant's order |
| **SQL syntax boundary** | Is input bound or turned into dynamic SQL? | `EXECUTE ... USING` / `sp_executesql` |
| **External DB privileges** | Can the routine invoke network, filesystem, extensions, or jobs? | Grant only when truly needed |

A role with `EXECUTE` is not automatically granted direct privileges on every table the procedure touches. Conversely, `EXECUTE` may be sufficient to **indirectly trigger** actions on tables the caller cannot access directly, if the routine executes with higher privileges.

**Core principle:** evaluate **effective privileges at runtime**, not merely a login account name or a single `GRANT` statement.

## 3. Definer-rights and invoker-rights

### 3.1. Invoker-rights: running in the caller's context

Under *invoker-rights*, object access checks for statements inside the routine are typically evaluated against the **caller**, factoring in DBMS-specific rules for roles, ownership, and mechanisms.

```text
Role A calls routine
        |
        v
Privilege constraints of A
        |
        v
Can access only resources A is allowed to access
```

The advantage is limiting accidental elevation of a caller's privileges via the procedure. The limitation is that callers may need grants on the tables/objects used by the routine, which does not fit every privilege-encapsulation model.

### 3.2. Definer-rights: running under the owner/defining principal's privileges

Under *definer-rights*, some or all privilege checks inside the routine are performed using the **privileges of the defining or designated principal**, depending on the DBMS.

```text
Role A only has permission to call the procedure
        |
        v
Procedure runs with owner's privileges
        |
        v
Can access resources A cannot access directly
```

This pattern is useful when you want to **grant a narrow operation** without granting broad table privileges. However, a procedure owner with overly broad privileges can make a parameter-validation, dynamic-SQL, or object-authorization flaw have a much larger impact.

### 3.3. Practical comparison

| Criterion | Invoker-rights | Definer-rights |
|---|---|---|
| Primary privilege source | Caller, per DBMS rules | Principal owning/defining the routine |
| Caller needs direct table privileges? | Usually yes, barring other grant mechanisms | May not be required |
| Best suited for | Queries based on the caller's own privileges | Encapsulating a restricted special operation |
| Notable risk | Granting broad table rights to app role so the procedure can run | Unintended privilege expansion through the procedure |
| What to inspect closely | Role permissions, tenant, called queries | Owner, schema resolution, dynamic SQL, all inputs |
| Automatic injection protection? | **No** | **No** |

Default policies **differ across DBMSs**. Never copy an assumption that "procedures always run as owner" or "always run as caller" from one system to another.

## 4. How does procedure privilege relate to injection?

Injection occurs when untrusted data is interpreted as **syntax/instructions**. Procedure privilege determines the **blast radius** when that happens.

```text
API input / import / queue / stored DB data
                     |
                     v
            Procedure parameters
                     |
                     v
          Validation / Authorization
                     |
            +--------+---------+
            |                  |
            v                  v
     Static SQL + bind     Dynamic SQL from string
            |                  |
            v                  v
       Data separated      Can alter SQL structure
            |                  |
            +--------+---------+
                     |
                     v
       Effective privilege of the routine
                     |
                     v
       Affected data / objects / actions
```

If a procedure runs with broad privileges and concatenates `p_filter`, `p_table`, or `p_sort` into SQL, the input can become a query fragment running with the **procedure owner's privileges**, not just the caller's direct privileges.

Conversely, a procedure using exclusively static SQL and bound parameters can still suffer from a **business authorization bug**: a caller allowed to invoke `approve_invoice(id)` may pass an invoice ID belonging to another tenant. That is an access-control flaw (IDOR/BOLA), not necessarily injection.

Two aspects must be addressed in parallel:

1. **Data must not alter query structure** — parameterization, allowlists, structured APIs.
2. **Callers must not abuse procedure privileges beyond permitted actions** — minimal `EXECUTE`, low-privilege owner, object/tenant checks.

## 5. Sample privilege matrix for a system

Suppose an application has three roles:

- `report_reader`: views published report data only.
- `job_runner`: executes approved background job processing operations.
- `routine_owner`: owns privilege-bounded routines and related tables; not a superuser.

An example policy:

| Role | Direct read on internal tables | Call `get_public_price` | Call `set_job_priority` | Alter routine definition |
|---|---|---|---|---|
| `report_reader` | No | Yes | No | No |
| `job_runner` | Minimal as needed | As required by function | Yes | No |
| `routine_owner` | Only required tables | Maybe | Maybe | Yes on owned routines |
| Deployment admin role | Within maintenance window | Per policy | Per policy | Yes via controlled pipeline |

This is an **illustrative model**, not verbatim `GRANT` syntax applicable across all DBMSs.

Key decisions:

- `EXECUTE` should be granted to **functional roles**, not automatically to every account or `PUBLIC`.
- The routine owner should not be a **superuser/DBA** if the routine only needs access to a few tables.
- Application runtime must not have privileges to **alter routine definitions**, change owners, or create objects in schemas trusted by the routine.
- Control the ability of **callers to directly/indirectly affect** tables used by the routine, especially in multi-tenant data.
- Routines with major side effects, such as deleting data or issuing payments, need distinct policies even when called by the same service.

## 6. PostgreSQL: SECURITY INVOKER, SECURITY DEFINER, and EXECUTE

PostgreSQL supports `SECURITY INVOKER` and `SECURITY DEFINER` on functions/procedures in versions supporting the respective syntax.

- `SECURITY INVOKER`: default; checks privileges in the caller's context.
- `SECURITY DEFINER`: routine executes with the owner's privileges per PostgreSQL rules.
- `EXECUTE` privilege on a function/procedure allows the caller to invoke it.
- Function names can be **overloaded by parameter types**; `GRANT`/`REVOKE` statements must specify the exact signature.
- PostgreSQL also has `USAGE` on schemas; seeing a routine in a schema and having permission to invoke it are two separate layers.

**Important note:** in PostgreSQL, `EXECUTE` on a newly created function/procedure may be granted to `PUBLIC` by default via default privileges. For sensitive routines, revoke this privilege **within the same transaction as creation** before the routine becomes visible to other sessions; also audit the environment's default privileges policy.

### 6.1. Static SQL with SECURITY DEFINER: a narrowly scoped example

Suppose `app_private.catalog_price` is an internal table storing prices and publication status. Allow the application to read **only published prices**, without granting the application role direct table read access.

```sql
-- Execute in a trusted migration with appropriate owner/roles.
BEGIN;

CREATE FUNCTION app_private.get_public_price(p_sku text)
RETURNS numeric
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, app_private, pg_temp
AS $$
    SELECT cp.public_price
    FROM app_private.catalog_price AS cp
    WHERE cp.sku = p_sku
      AND cp.is_published = true
$$;

REVOKE ALL ON FUNCTION app_private.get_public_price(text)
FROM PUBLIC;

GRANT USAGE ON SCHEMA app_private TO report_reader;

GRANT EXECUTE ON FUNCTION app_private.get_public_price(text)
TO report_reader;

COMMIT;
```

Required operational conditions:

1. **The actual function owner** must have `SELECT` on the target table; the owner needs only that privilege and should not be a superuser.
2. `report_reader` must not be granted direct `SELECT` on the internal table if the design intends reading only through the function.
3. Schema `app_private` and every schema used for name resolution inside the function must be **trusted schemas** where external roles cannot create objects.
4. `is_published = true` is a specific business constraint; if prices vary by tenant/customer, corresponding authorization checks must be present.
5. Declaring `search_path` restricts the possibility of object names changing meaning via caller-controlled schemas. Placing `pg_temp` last helps avoid certain forms of relation/type shadowing via temporary tables.
6. Test against the actual PostgreSQL version, owner, `GRANT`/`REVOKE`, and schemas. This **function** example illustrates the same privilege principles applicable to routines; it does not prescribe writing every business operation as a function.

Schemas, tables, and roles must exist before running this snippet; do not infer real environment names from the example.

### 6.2. Procedure with bounded side effects

Example where a background worker role is authorized to adjust priority of queued jobs:

```sql
BEGIN;

CREATE PROCEDURE app_private.set_job_priority(
    p_job_id bigint,
    p_priority integer
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, app_private, pg_temp
AS $$
BEGIN
    IF p_priority NOT BETWEEN 1 AND 5 THEN
        RAISE EXCEPTION 'priority out of range';
    END IF;

    UPDATE app_private.jobs
       SET priority = p_priority
     WHERE id = p_job_id
       AND state = 'queued';
END;
$$;

REVOKE ALL ON PROCEDURE
    app_private.set_job_priority(bigint, integer)
FROM PUBLIC;

GRANT USAGE ON SCHEMA app_private TO job_runner;
GRANT EXECUTE ON PROCEDURE
    app_private.set_job_priority(bigint, integer)
TO job_runner;

COMMIT;
```

In this example, `job_runner` is an internal role **authorized by policy to change priorities of queued jobs**. If the feature serves multiple tenants or distinct callers, **job ownership/tenant/role** checks are mandatory; `state = 'queued'` alone is insufficient for multi-tenant authorization.

In PL/pgSQL, `p_job_id` and `p_priority` are referenced in **static SQL** as values, not concatenated into query text. If the `UPDATE` is changed to dynamic SQL, binding and privileges must be re-evaluated.

**PostgreSQL characteristic:** `SECURITY DEFINER` procedures and procedures with an attached `SET` clause are restricted from performing transaction control like `COMMIT`/`ROLLBACK` inside. This is an important detail when implementing workflows that need internal transactions; do not add transaction control to examples without checking documentation/version and actual requirements.

## 7. PostgreSQL: search_path, schemas, and object shadowing

A specific weakness of routines running with owner privileges is **unqualified object names** in SQL. PostgreSQL uses `search_path` to locate functions, relations, operators, and objects according to namespace resolution rules.

If a `SECURITY DEFINER` routine references a name that a caller can cause to resolve to an object the caller created, behavior in the elevated-privilege context can be subverted.

Hypothetical example of a high-privilege function calling an unqualified helper function:

```sql
-- Pattern to review: "calculate_fee" is resolved via search_path.
SELECT calculate_fee(p_amount);
```

To reduce risk:

- Set a fixed `SET search_path` containing only trusted schemas; typically include `pg_catalog`, the schema owning trusted objects, and `pg_temp` last when temporary relations must be accounted for.
- Schema-qualify critical objects, e.g., `app_private.jobs` or `app_private.calculate_fee(...)`.
- Never grant `CREATE` in schemas within the trusted search path to untrusted roles.
- Avoid running routines under an overly privileged owner; `search_path` does not replace least privilege.
- Review overloads, data types, operators, and effects from schemas/user-defined objects; do not compare only table names.
- Test with an actual caller role that has object-creation permissions in whatever schemas are granted to it, to catch differences between dev and production.

**Do not assume a schema is trusted simply because it is named `public`.** `CREATE` and default privileges on schemas depend on configuration, version, and migrations; inspect the actual deployed system.

## 8. MySQL: DEFINER, SQL SECURITY, and EXECUTE

MySQL supports `SQL SECURITY DEFINER` and `SQL SECURITY INVOKER` characteristics for stored routines. `DEFINER` specifies the defining account used by the DBMS to evaluate privileges in definer mode; exact applicability also depends on the object and syntax.

In MySQL, `SQL SECURITY DEFINER` is the common default when a routine omits the clause, so during code review **never assume** a procedure runs with caller privileges just because the caller executes `CALL`.

### 8.1. Example routine returning only published prices

```sql
-- MySQL illustration: DEFINER account must exist and hold required privileges.
CREATE DEFINER = 'routine_owner'@'localhost'
PROCEDURE app.get_public_price(IN p_sku VARCHAR(64))
SQL SECURITY DEFINER
READS SQL DATA
SELECT public_price
FROM app.catalog_price
WHERE sku = p_sku
  AND is_published = 1;

GRANT EXECUTE ON PROCEDURE app.get_public_price
TO 'app_client'@'localhost';
```

Key points to understand:

- `app_client` is permitted to invoke the routine without needing direct `SELECT` on the table if the privilege design satisfies the corresponding MySQL rules.
- `routine_owner` must be a managed account with **least privilege** for the operation; avoid using a DBA account with broad privileges.
- The routine can only read published prices under a fixed filter. If prices vary by tenant or partner, this logic is **insufficient** and requires authorization constraints on the target object.
- Account host patterns, `DEFINER` deployment practices, role activation, and dynamic privileges depend on the MySQL version and configuration.
- Multi-statement routines in MySQL client tools may require setting an appropriate `DELIMITER`; the example above uses a **single SELECT** as the procedure body to illustrate privileges without needing a `BEGIN ... END` block.

### 8.2. Invoker-rights

When a routine is `SQL SECURITY INVOKER`, internal object access is generally checked against the calling account's privileges. If the caller only has `EXECUTE` and lacks `SELECT` on the table, the routine may fail to read.

Choosing the mode is **not syntax optimization**; it is an authorization architecture decision:

- Invoker when the caller already has or should have permissions on the data.
- Definer when you need to grant **a narrow operation** instead of broad table privileges.
- If the definer holds broad privileges, review every input and every dynamic SQL statement in the routine.

MySQL also has routine create/alter/drop privileges, grant options, and account/role mechanisms. Runtime roles should not be granted `ALTER ROUTINE`, `CREATE ROUTINE`, or the ability to change routine owners if doing so would bypass security boundaries.

## 9. SQL Server: EXECUTE AS, ownership chaining, and module signing

SQL Server has its own authorization mechanisms and does not use PostgreSQL's `SECURITY DEFINER` or MySQL's `SQL SECURITY DEFINER` keywords.

Key options to know:

- A procedure can execute as `CALLER` (the caller's context) or as a principal specified via `EXECUTE AS`, such as `OWNER`, `SELF`, or a specific user depending on syntax/version.
- **Ownership chaining** can allow a routine with `EXECUTE` permission to access objects sharing the same owner without requiring direct caller privileges on every object, depending on the ownership chain and configuration.
- **Dynamic SQL** follows different permission-checking rules from static SQL in an ownership chain; do not assume the same privileges suffice in both cases.
- **Certificate-based module signing** is an option to grant controlled additional permissions to a specific module without running the entire procedure under a broadly privileged principal; signing must follow proper lifecycle and key-management processes.

### Static procedure and invocation privilege example

```sql
CREATE OR ALTER PROCEDURE dbo.GetPublishedPrice
    @Sku nvarchar(64)
WITH EXECUTE AS CALLER
AS
BEGIN
    SET NOCOUNT ON;

    SELECT PublicPrice
    FROM dbo.CatalogPrice
    WHERE Sku = @Sku
      AND IsPublished = 1;
END;
```

After creation, a DBA/migration can grant `EXECUTE` to a role:

```sql
GRANT EXECUTE ON OBJECT::dbo.GetPublishedPrice
TO AppReadRole;
```

**Warning when reading the example:** whether `AppReadRole` succeeds depends not only on `EXECUTE`, but also on table privileges, ownership chaining, and ownership configuration. Specifying `CALLER` does not by itself prove direct permissions are always required; SQL Server's ownership chaining may allow operations through the procedure.

For high-privilege routines, compare `EXECUTE AS` against **certificate signing** to avoid broad grants and bind extra privileges to a specific module. Never pick `EXECUTE AS OWNER` just because "it makes things work" when the owner holds unnecessary privileges.

## 10. Oracle: AUTHID DEFINER and AUTHID CURRENT_USER

In Oracle, stored PL/SQL program units support **definer's rights** and **invoker's rights** through `AUTHID`:

- `AUTHID DEFINER`: executes with the owner's privileges per Oracle rules; the common default.
- `AUTHID CURRENT_USER`: invoker's rights; checks privileges against the caller/current context, including specific rules for roles and object resolution.
- `EXECUTE` allows the caller to run the routine under the respective mechanism.
- Requirements for **direct grants** and how roles take effect during PL/SQL compile/runtime follow detailed rules that differ from PostgreSQL, MySQL, and SQL Server.

Conceptual example:

```sql
CREATE OR REPLACE PROCEDURE get_public_price (
    p_sku IN VARCHAR2
)
AUTHID DEFINER
AS
BEGIN
    -- Static query with business predicates,
    -- never concatenating input into dynamic SQL.
    NULL;
END;
/
```

This is a **skeleton** example highlighting `AUTHID`, not a query implementation. In Oracle, dynamic SQL via `EXECUTE IMMEDIATE` or `DBMS_SQL` must be controlled using **bind variables for values**, allowlisted identifiers, and authorization checks. Executing inside a privileged schema can amplify the impact of an untrusted dynamic SQL fragment.

**Do not use a "all DBMSs work the same" matrix** to extrapolate Oracle privileges. Test against the actual owner, direct grants, invoker, and Oracle version in operation.

## 11. Dynamic SQL inside procedures: an easy point of privilege bypass

A stored procedure can use purely **static SQL**:

```sql
UPDATE app_private.jobs
SET priority = p_priority
WHERE id = p_job_id;
```

In PL/pgSQL, this is a SQL statement where procedure variables act as **values**, not strings assembled by the caller into syntax.

In contrast, a risky example:

```sql
-- Risky PL/pgSQL example: p_order_column is controlled by the caller.
EXECUTE 'SELECT id FROM app_private.jobs ORDER BY ' || p_order_column;
```

If the procedure runs with elevated privileges, a column name or SQL fragment sent by the caller can be interpreted with the **routine's effective privileges**. An input validated with an "alphanumeric only" regex may still point to an internal column or trigger unintended operations outside the contract.

### 11.1. Bind values, allowlist structure

PL/pgSQL example using a finite `sort_key`:

```sql
-- Snippet inside a function/procedure with appropriately declared variables.
IF p_sort_key = 'newest' THEN
    v_column := 'created_at';
ELSIF p_sort_key = 'priority' THEN
    v_column := 'priority';
ELSE
    RAISE EXCEPTION 'Unsupported sort';
END IF;

RETURN QUERY EXECUTE format(
    'SELECT j.id, j.created_at, j.priority
       FROM app_private.jobs AS j
      WHERE j.team_id = $1
      ORDER BY j.%I DESC',
    v_column
)
USING p_team_id;
```

This snippet **illustrates the body of a set-returning function**, not a standalone `CALL` procedure. `v_column` can only be one of two constant identifiers. `format('%I', ...)` quotes the identifier per PostgreSQL grammar, while `USING p_team_id` binds data into the `$1` placeholder of PL/pgSQL dynamic SQL.

**Authorization note:** `p_team_id` is just a value; if the caller can pass an arbitrary team ID, the procedure can still return unauthorized data. In high-privilege routines, enforce actor/tenant policies independently. Avoid letting callers directly control tables, schemas, or arbitrary queries.

### 11.2. Differences among %I, %L, and %s

For PostgreSQL's `format`:

| Placeholder | Meaning | What is it for? |
|---|---|---|
| `%I` | Quote a SQL identifier | **Allowed** column/table names when dynamic SQL is unavoidable |
| `%L` | Quote a SQL literal | Literal data when binding APIs do not fit; use carefully |
| `%s` | Insert string as plain text | Only for trusted SQL fragments, **never** for raw input |
| `EXECUTE ... USING` | Bind data values | Preferred for values wherever SQL supports parameters |

Identifier quoting protects **syntax**, not **authorization to choose an identifier**. If a caller selects a sensitive column whose name is validly quoted, the query can still violate policy. Therefore, a business allowlist is required.

### 11.3. Equivalents across DBMSs

- **PostgreSQL:** PL/pgSQL `EXECUTE ... USING`, `format('%I', ...)` for policy-approved identifiers.
- **SQL Server:** `sp_executesql` with parameters for values; `QUOTENAME` for identifiers after allowlisting when needed. Never concatenate raw `@sql` from clients.
- **MySQL:** prepared statements from dynamic SQL text and version-appropriate binding mechanisms; identifiers are not bindable values and require allowlist mapping. Also review definer privileges.
- **Oracle:** `EXECUTE IMMEDIATE ... USING`, `DBMS_SQL`, and appropriate identifier-checking APIs; do not treat quoting/syntax validation as access authorization.

There is **no single universal syntax** across all DBMSs; the same design must be implemented and tested according to each system's drivers, grammar, and privilege model.

## 12. EXECUTE privilege does not equal business authorization

Suppose routine `approve_invoice(p_invoice_id)` uses static SQL and runs with definer rights. Only role `accountant_app` has permission to call the procedure. However, the application account serves **multiple customers**.

If a caller can pass any `p_invoice_id`, the routine may approve another tenant's invoice even without injection.

```text
Multi-tenant application
   |
   | Caller has EXECUTE on approve_invoice
   v
Procedure receives invoice_id
   |
   | Missing owner/tenant check
   v
UPDATE arbitrary invoice -> broken authorization
```

This is an **object-level authorization flaw**, often classified as IDOR/BOLA, and can be just as severe as injection in some contexts.

### Better design

1. Determine the **actual business identity and permissions of the caller**, not only a shared DB role name.
2. Ensure `invoice_id` belongs to the authorized tenant/owner and is in a valid state for transition.
3. Do not trust `p_actor_id` or `p_tenant_id` parameters if callers can tamper with those values. If a single shared DB role serves all users, there must be trusted caller authentication in the application or a protected DB session context mechanism.
4. Keep SQL/PL fixed or bind values even when authorization conditions exist.
5. Limit affected row counts and observe side effects, especially on high-privilege routines.

**Database account privileges do not replace end-user authorization.** The two identities can be completely distinct.

## 13. Row-level security, ownership, and SECURITY DEFINER

Some DBMSs support row-level security (RLS) or equivalents. Whether a definer routine obeys RLS like the caller **depends on the DBMS, object owner, and configuration**.

Specifically in PostgreSQL:

- A table owner can normally **bypass RLS** unless the table uses `FORCE ROW LEVEL SECURITY`.
- Superusers and roles with the `BYPASSRLS` attribute can bypass RLS under PostgreSQL rules.
- `SECURITY DEFINER` runs under the routine owner's privilege context; therefore, you must verify whether RLS is actually enforced for that role.
- A definer function running `SELECT ... WHERE id = p_id` without a tenant filter can become a cross-tenant read path if the owner bypasses RLS.

Therefore, before letting a routine read or modify multi-tenant data:

1. Identify **who owns the routine** and who owns the table.
2. Inspect RLS/row policies on the table and the effects of owner/`BYPASSRLS` privileges.
3. Never rely on the assumption that "since RLS is enabled, every procedure is automatically protected."
4. Verify via tests under the **actual role and call path**, not only using a DBA account.
5. If applying user-based policies, design an unforgeable source of user identity bound at the authorization check point.

RLS is a strong supporting layer when properly configured, but **it does not exempt routines from authorization checks**.

## 14. Privileges to create, alter, and own routines

An account with only `EXECUTE` has a completely different scope from an account capable of `CREATE`, `ALTER`, `DROP`, or changing routine ownership.

A privilege plan should separate:

- **Migration/deployment role:** creates/modifies routines in a controlled way, executes `GRANT`/`REVOKE`.
- **Routine owner:** least-privilege principal owning the routine and holding only the required table/function privileges.
- **Application runtime:** holds only `EXECUTE` on required routines and appropriate schema usage privileges.
- **Read-only consumer:** invokes only authorized data-reading routines.
- **Auditor/operator:** has appropriate observability rights, which does not mean permission to modify procedures.

Common configuration risks:

1. Creating routines under a top-level admin account, inadvertently granting broad definer privileges.
2. Leaving `PUBLIC` or a shared role with `EXECUTE` on procedures that have sensitive side effects.
3. Granting `CREATE` on a trusted schema to an account that can submit untrusted input.
4. Giving application runtime `ALTER ROUTINE` or the ability to replace procedure bodies.
5. Migrations changing owners or default privileges without reviewing existing policies.
6. Letting routines call more powerful routines through unreviewed privilege chains.
7. Letting a definer account get deleted or altered during deployment to another environment, breaking the routine or changing its expected context.

**Ownership must be part of security review**, not merely a technical detail of migrations.

## 15. When should a procedure be used as a security API?

There are three common models.

### 15.1. Queries only at the application layer

The application connects to the DB using a role with the needed table privileges, using prepared statements/ORMs, service-layer authorization, and optionally RLS. No need to create a definer routine just to wrap a simple `SELECT`.

**Pros:** fewer layers; can be easier to observe and test. **Cons:** application role needs direct privileges on some objects; scope must be carefully managed.

### 15.2. Invoker procedure for shared logic

The procedure encapsulates an operation or computation, while still running under caller privileges. Fits when callers already have the corresponding data permissions and no privilege elevation is needed.

**Pros:** limits privilege-escalation risk. **Cons:** must ensure table/role permissions match each caller and context.

### 15.3. Definer procedure as a narrow capability

The application role **has no broad table privileges**, and can only call a single routine performing a very specific task with controlled inputs.

For example: the role can only call `get_public_price` or an audit-writing routine under strict policy, instead of being allowed to `UPDATE` arbitrary tables.

**Pros:** limits the DB surface exposed to the app. **Cons:** requires careful review of owner, privileges, schema resolution, parameter binding, and authorization because the procedure is a **privilege boundary**.

The choice must depend on the threat model, functionality, DBMS mechanisms, and testing capability; never treat definer as universally better or worse than invoker.

## 16. Case study: multi-tenant invoice report export

### Context

A reporting service uses a shared DB role to serve multiple tenants. The application is granted `EXECUTE` on `export_invoices(p_tenant_id, p_sort)`, which runs as definer; the owner role has read access to the invoice table across all tenants.

### Vulnerable version

```text
Client sends arbitrary tenant_id and sort
              |
              v
Application forwards straight to procedure
              |
              v
Procedure runs with owner privileges
    |                    |
    | No tenant          | Concatenates p_sort into ORDER BY
    | authorization      | (unsafe dynamic SQL)
    v                    v
Cross-tenant data leak   SQL injection with owner privileges
```

Here **two distinct flaws** exist: unchecked object authorization and input-controlled SQL syntax. Both are amplified if the owner holds very broad privileges.

### Improved design

1. The application authenticates the user and verifies which tenants they may view.
2. Set the tenant from a **trusted context** and re-verify at the appropriate layer if the DB can accept commands from multiple callers.
3. The procedure supports only a finite `sort_key` choice, e.g., `created`/`amount`, mapped to predefined identifiers.
4. `tenant_id` and filter values are **bound** in the SQL statement, never text-concatenated.
5. The routine owner holds only `SELECT` on the needed tables, with no permissions to modify/drop schemas or read unneeded data if roles can be separated.
6. If RLS is expected to apply, verify actual owner privileges and RLS policies.
7. Grant `EXECUTE` only to the reporting service role; revoke from `PUBLIC` or unauthorized roles.
8. Enforce row limits, timeouts, exported field restrictions, and context-aware output/CSV encoding.
9. Test both that ordinary roles cannot invoke the routine and that one tenant cannot read another tenant's invoices.

**Lesson:** never try to fix vulnerabilities simply by moving queries from the application into stored procedures. If the procedure still accepts client-written structure or runs with excessive privileges, risk can actually increase.

## 17. Procedure privilege testing process

Testing must evaluate **actual effective privileges** and **behavior**, not just read DDL for `GRANT` statements.

### 17.1. Privilege test matrix

| Test case | Expected behavior |
|---|---|
| Role with `EXECUTE` on a read routine | Calls successfully; reads only in-scope data |
| Role not granted `EXECUTE` | Invocation denied |
| Role with `EXECUTE` but no direct table privileges | Matches intended definer design; cannot read table with a direct query |
| Invoker procedure on a table where caller lacks privilege | Operation denied per DBMS policy |
| Definer procedure with least-privilege owner | Performs required action; does not expose other table rights |
| Runtime role attempting `CREATE/ALTER` routine in trusted schema | Denied |
| Caller passes cross-tenant ID | Does not return/modify out-of-scope data |
| Caller passes column name outside allowlist | Rejected before dynamic SQL executes |
| Person's name with quote or SQL-like string | Treated as data when bound |
| Previously stored data reused by a job | Does not become untrusted dynamic SQL |
| RLS enabled and definer is table owner | Test confirms whether RLS applies as intended |
| Another schema contains an identically named object | Does not alter which object the security-definer routine accesses |
| Deployment changes owner or roles | Effective privilege set remains accurate after migration |

### 17.2. Testing with real roles

In an authorized staging environment, a DBA may use an admin session to test commands under the target role (syntax depends on DBMS):

```sql
-- PostgreSQL illustration on administrator-controlled staging.
SET ROLE report_reader;

-- Must be permitted per policy:
SELECT app_private.get_public_price('SKU-123');

-- If the role has no direct SELECT, this statement must be denied:
SELECT * FROM app_private.catalog_price;

RESET ROLE;
```

Expectations must also be verified against **GRANT state, ownership, and fixture data**. Only run `SET ROLE` when the test account is permitted to switch roles; never treat `SET ROLE` as a capability available to arbitrary application users.

To test unauthorized roles, use another staging role without `EXECUTE` and confirm the privilege is not inherited indirectly via role membership or `PUBLIC`.

### 17.3. Testing injection points

- Use values containing single quotes in data parameters to verify static SQL/binding does not change semantics.
- Try `sort_key` or identifiers outside the allowlist and verify rejection.
- Code-review dynamic `EXECUTE`, `sp_executesql`, `EXECUTE IMMEDIATE`, and equivalent APIs.
- For high-privilege procedures, check inputs from queues/jobs/stored configs, not only HTTP.
- Verify the procedure's role cannot operate outside its authorized scope, **even if guard conditions fail**.

### 17.4. Deployment and rollback testing

A routine can be safe in local dev yet have incorrect privileges in staging/production if the owner differs, schemas differ, default grants differ, or a migration fails to revoke `PUBLIC`. Therefore verify **post-deploy**: owner, execute grants, schema grants, table privileges, search path, RLS, and role memberships.

Migrations must have rollback/redeploy procedures that do not inadvertently restore overly broad default privileges.

## 18. Auditing, logging, and operating procedure privileges

Privilege governance does not stop at `GRANT` statements.

- **Inventory:** maintain a list of privileged procedures/functions, owners, definer/invoker modes, caller roles, and accessed objects.
- **Change review:** every change to body, owner, execute grants, schema, or search path requires security review.
- **Logging:** log actor, routine, outcome, action type, and object scope per policy; avoid logging plaintext tokens, secrets, or full sensitive payloads.
- **Monitoring:** detect unusual calls to high-side-effect routines, spikes in permission errors, or privilege-change events.
- **Account separation:** runtime uses dedicated credentials; migration/DBA accounts are never mixed into the application pool.
- **Secret management:** never embed administrative credentials in procedure bodies, source code, logs, or query outputs.
- **Dependency inspection:** routines invoked indirectly from triggers, job schedulers, or other routines also need privilege-chain review.

If logs are displayed in a web UI, input data inside logs must still be **output encoded** to prevent XSS; if a pipeline feeds log contents into an LLM, treat them as untrusted data, not instructions.

## 19. Common misconceptions

### "Stored procedures automatically prevent SQL injection"

False. Static SQL using parameters can mitigate injection, but dynamic SQL concatenating input inside a procedure can still introduce SQLi. Stored procedures only move **where the sink lives**; they do not erase the data/syntax boundary.

### "Granting EXECUTE gives the caller rights to every table"

False. Routine invocation privileges and object manipulation privileges are two separate layers; actual impact depends on definer/invoker, ownership chains, grants, and the DBMS.

### "SECURITY DEFINER is always safer"

Definer can encapsulate a narrow capability, but it also amplifies risk when the routine has unchecked inputs, untrusted search paths, or an overly privileged owner.

### "SQL SECURITY INVOKER is always safer"

Invoker reduces certain escalation risks, but can force the application to grant broader table rights to callers. Choose based on the privilege model, not a simplistic slogan.

### "Having EXECUTE means permission to modify any record the routine touches"

`EXECUTE` is only an invocation permission under DBMS policy. **Business authorization by actor, tenant, and object** must be checked along the appropriate execution path.

### "Quoting identifiers is enough"

Identifier quoting protects grammar but does not verify that the caller may select that table/column. A business allowlist is still required, especially for high-privilege routines.

### "RLS always protects definer procedures"

Never assume so. Table ownership, `FORCE ROW LEVEL SECURITY`, `BYPASSRLS`, and definer privileges can alter how policies apply depending on the DBMS.

### "Dev privileges match production"

Default privileges, owners, role memberships, `public` schema rights, module signing setup, and deployment mechanisms can differ. Test privileges under actual roles in staging/production per process.

### "Just reduce DB privileges, no need to bind"

Least privilege reduces blast radius but does not replace separating data from SQL. A query reading outside its intended scope can still cause severe data leaks even without write permissions.

### "A shared DB account represents individual user privileges"

One connection pool can share a single DB role across thousands of users. Seeing a single principal does not mean the DB knows per-user/tenant rights; business context must be passed and verified securely.

## 20. Checklist for PRs and migrations

- [ ] Clearly identified **caller role**, **routine owner**, **security mode**, and **objects** touched by the routine.
- [ ] Clear business justification when using definer-rights instead of invoker-rights.
- [ ] Owner holds only minimal table/schema/routine privileges; not a superuser unless strictly required.
- [ ] `EXECUTE` granted only to the specific roles that need to call it; `PUBLIC` and role memberships verified.
- [ ] Application runtime cannot modify routine definitions or create objects in trusted schemas.
- [ ] All data passed into dynamic SQL is bound via DBMS API; dynamic identifiers/operators go through an allowlist.
- [ ] Security-definer routines use a controlled search path or object resolution, never resolving objects from untrusted schemas.
- [ ] Tenant/owner/actor and **per-object** permissions verified, not just procedure invocation rights.
- [ ] RLS, ownership chaining, definer/invoker, and owner privileges verified on the actual DBMS.
- [ ] Queries and data-modifying operations have appropriate resource limits, row limits, timeouts, and side-effect bounds.
- [ ] Cross-called routines, triggers, jobs, and stored data reviewed in the dataflow.
- [ ] Tests exist for both allowed and denied roles, including direct table reads and routine invocation.
- [ ] Tests exist for special inputs, unexpected sort keys, colliding object names, cross-tenant data, and post-deploy privileges.
- [ ] Logging/auditing does not leak secrets, and log data is handled safely when exported to other systems.
- [ ] Privilege policies, ownership, and `EXECUTE` revocations included in migrations within appropriate transactions/deployment paths.
- [ ] Examples and syntax reviewed for accuracy against the **exact PostgreSQL/MySQL/SQL Server/Oracle version** in use.

## 21. Relationship to other injection classes

Procedure privilege emphasizes **the scope of actions an interpreter can perform**, connecting directly to the other topics in the injection prevention module.

| Injection class | Boundary to protect | Role of privileges |
|---|---|---|
| **SQL injection** | Values do not become SQL syntax, including dynamic SQL inside procedures | Role/definer determines which tables and operations are affected |
| **NoSQL injection** | Filters/operators are not arbitrarily controlled by clients | DB role can only perform in-scope operations |
| **OS command injection** | Never concatenate input into shell commands | Process identity and filesystem/network permissions bound the impact |
| **LDAP injection** | Filters/DNs cannot have syntax altered by data | LDAP bind principal limits readable/modifiable objects |
| **XPath injection** | Expressions are not concatenated from input | Access rights to XML sources and outputs limit impact |
| **Template injection** | Template source is managed by the application | Restricts objects/capabilities callable by the template engine |
| **XSS** | Untrusted content is encoded for the HTML/DOM context | Same-origin policy and user session privileges determine impact |
| **Prompt injection** | Documents/websites do not become agent policy | Tool scope and server-side authorization restrict model-proposed actions |

For SQL procedures, **parameterization** is defense at the parser; **`EXECUTE`/owner privileges** are defense at permissions; **authorization** is defense at business resources. They reinforce rather than replace one another.

## 22. Summary

**Procedure privilege** is the design of **who may invoke a routine**, **whose privileges the routine executes under**, and **which resources those privileges may read or modify**. Definer-rights can provide a narrow capability to an application role without granting broad table rights, yet can also amplify the impact of SQL injection, search-path flaws, or missing tenant checks.

To apply it safely, **choose invoker/definer deliberately, use low-privilege owners, narrow `EXECUTE`, keep static SQL or bind values in dynamic SQL, allowlist all structural elements, verify object-level authorization, and test with real roles**. A secure stored procedure combines **syntax boundaries, privilege boundaries, and business boundaries**, rather than merely moving SQL statements inside the database.
