# Least privilege database user: Least privilege for database accounts using stored procedures

## 1. Why do stored procedures still require a least-privilege database account?

**Least privilege** requires that every identity, service, and process hold only **the permissions necessary to perform its authorized functions**, within the proper resource scope and duration. For an application using a database, that means the account used to connect to the database should not by default hold administrative rights, create/drop tables, read all data, or execute every procedure.

A **stored procedure** is a program stored inside a database management system that can contain query logic, conditional checks, data updates, and sometimes dynamic SQL. Moving operations from application code into stored procedures **does not automatically make them safe**: a procedure can still concatenate input into SQL, run with excessive privileges, return data outside the user's authorization, or consume excessive resources.

Example where a system only needs to list published products:

```text
Application function:
  View list of products currently on sale.

DB connection account:
  Needs to call procedure GetPublishedProducts.

Privileges unnecessary for this function:
  DROP TABLE, ALTER DATABASE, account administration,
  reading HR data, changing prices, or deleting orders.
```

If an injection vulnerability occurs, an overly privileged database account can allow the impact to spread to unrelated tables, operations, and resources. **Restricting privileges reduces the blast radius**, though it does not fix the root cause of injection.

This lesson is in the **Stored procedure** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module focuses on untrusted data being interpreted as commands, queries, or executable syntax in SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; defenses include parameterization, output encoding, testing, and context-specific controls. This lesson dives into **privilege boundaries of database accounts and procedures**, working alongside injection prevention at statement construction and execution sites.

### Learning objectives

After this lesson, readers can:

1. Distinguish database connection accounts, roles, procedure owners, and business user identities.
2. Identify the minimal privileges an application needs when calling stored procedures and which privileges should not be granted.
3. Understand how `INVOKER`, `DEFINER`, `EXECUTE AS`, and ownership chaining affect execution privileges across DBMSs.
4. Explain why `GRANT EXECUTE`, bound SQL statements, and record-level authorization are **separate controls**.
5. Design tests using genuinely restricted accounts, observing access to tables, procedures, resources, and out-of-scope actions.

## 2. Identities that must be distinguished

When a user opens a product page, multiple identities may be involved:

```mermaid
flowchart TD
    A["Application user: Alice"] --> B["API authenticates and checks authorization"]
    B --> C["Connects to DB as app_runtime"]
    C --> D{"Whose privileges does the procedure run under?"}
    D --> E["Caller/invoker privileges"]
    D --> F["Owner/definer or delegated module privileges"]
    E --> G["Tables / views / functions / DB operations"]
    F --> G
    G --> H["Results returned only within Alice's scope"]
```

**Four distinct concepts** are often conflated:

| Identity or object | Responsibility | Can it be trusted directly from the request? |
| --- | --- | --- |
| **Application end user** | Alice/Bob performing business actions | No; must authenticate session/token |
| **Application DB login/user** | Account connecting to DB, e.g. `app_runtime` | Supplied by server configuration/secret management |
| **Database role** | Group of privileges `EXECUTE`, `SELECT`, `INSERT`... | Controlled by administration/deployment |
| **Procedure owner/definer** | Identity affecting privileges when a procedure runs under certain models | Configured and managed through deployment |

For example, 1,000 customers might share a single application DB login. The DB sees only one `app_runtime` identity for those connections. **`app_runtime`'s permission to call a procedure does not prove Alice may read Bob's profile.** The application must still authenticate and enforce authorization at object, tenant, action, and field levels.

In architectures using separate database identities per user, a different model may apply, yet the principle remains: determine **who the principal is at each tier** and where their permissions are checked.

## 3. Which privileges are usually needed and which should not be granted?

An application account dedicated to calling stored procedures typically needs:

- Permission to **connect** to the specific database/schema per DBMS configuration.
- **`EXECUTE`** permission on the procedures/functions actually used by the application.
- **`USAGE`** on schemas or auxiliary permissions required by the DBMS, if any.
- Direct table read/write permissions **only when the design genuinely requires them** and no suitable procedure-based privilege mechanism exists.

Conversely, you should generally not grant:

- `superuser`, `sysadmin`, `db_owner`, or `ALL PRIVILEGES` just to make the application work.
- Privileges to manage users/roles, alter schemas, install extensions, perform OS operations, or execute OS code without an approved need.
- `SELECT`/`UPDATE`/`DELETE` across **all tables** when the application only needs a few narrow-purpose procedures.
- Privileges to create procedures/functions or alter definitions of objects running with elevated privileges.
- Privileges to call administrative procedures or export sensitive data unrelated to product functionality.

### Privileges are not identical across DBMSs

| DBMS | Relevant mechanisms | Notes |
| --- | --- | --- |
| **Microsoft SQL Server** | `GRANT EXECUTE`, `EXECUTE AS`, ownership chaining, module signing | Table permissions inside a procedure can resolve via ownership chaining; dynamic SQL has separate rules |
| **PostgreSQL** | `GRANT EXECUTE ON FUNCTION`, `SECURITY INVOKER`, `SECURITY DEFINER`, role/schema permissions | Functions may receive default `EXECUTE` for `PUBLIC`; review default privileges and `search_path` |
| **MySQL** | `GRANT EXECUTE ON PROCEDURE`, `SQL SECURITY DEFINER/INVOKER`, `DEFINER` | Routine body privileges depend on security context; definer accounts should not be overly broad |

Because of differences in syntax and privilege handling, **never copy `GRANT` templates or security-context configurations verbatim between databases**. The examples below are separated by platform with explicit assumptions.

## 4. SQL Server example: grant EXECUTE only on allowed procedures

Suppose SQL Server has table `dbo.Products` and the application only needs to read published products by category. Create a procedure with a fixed operation:

```sql
CREATE OR ALTER PROCEDURE dbo.GetPublishedProducts
    @CategoryId int
AS
BEGIN
    SET NOCOUNT ON;

    SELECT ProductId, ProductName, Price
    FROM dbo.Products
    WHERE CategoryId = @CategoryId
      AND IsPublished = 1;
END;
GO
```

`@CategoryId` is a **parameter used as a value** in static SQL, not a SQL fragment supplied by the client. The application can invoke the procedure using a typed command in ADO.NET:

```csharp
using System.Data;
using Microsoft.Data.SqlClient;

using var command = new SqlCommand(
    "dbo.GetPublishedProducts",
    connection
);
command.CommandType = CommandType.StoredProcedure;
command.Parameters.Add("@CategoryId", SqlDbType.Int).Value = categoryId;

using var reader = command.ExecuteReader();
// Read and serialize only required fields after authorization checks.
```

`categoryId` must be parsed/validated as an integer in the valid domain. However, there is **no need** to concatenate it into a SQL string or manually escape quotes. The procedure selection is fixed by the application.

### 4.1. Granting privileges to a role dedicated to this read function

Suppose user `app_runtime` has been created and mapped to the application login via deployment processes:

```sql
CREATE ROLE app_product_reader;
GO

GRANT EXECUTE ON OBJECT::dbo.GetPublishedProducts
TO app_product_reader;
GO

ALTER ROLE app_product_reader ADD MEMBER app_runtime;
GO
```

**Do not add `app_runtime` to `db_owner` or grant `SELECT ON SCHEMA::dbo` just so the procedure runs.** In SQL Server, if the procedure and referenced table meet **ownership chaining** conditions (e.g., same owner), the caller may only need `EXECUTE` on the procedure without direct `SELECT` on the table.

This depends on object ownership structure and how statements are executed. If the procedure uses **dynamic SQL**, normal ownership chaining does not automatically extend to the dynamic SQL statement. Do not grant broad table rights to "fix permission denied" without understanding the issue; evaluate scoped privilege mechanisms such as `EXECUTE AS` or module signing with appropriate privileges.

### 4.2. Verifying with an authentically restricted identity

In an authorized test environment, use a non-admin account to verify:

```sql
-- Expected: permitted.
EXEC dbo.GetPublishedProducts @CategoryId = 3;

-- Expected: denied if the role truly lacks direct SELECT
-- and inherits no extra rights from another role.
SELECT TOP (1) ProductId FROM dbo.Products;

-- Expected: denied if no DDL privileges are granted.
-- Do not run destructive commands; check privileges via metadata
-- or a safe statement in the test environment.
```

Here, the first two lines should be run using **the exact `app_runtime` identity used by the application**, not an admin account. If a direct query succeeds, investigate extra roles, inherited privileges, stale grants, ownership, or other security mechanisms before concluding the configuration is right.

When using `EXECUTE AS USER` in testing to impersonate a principal, the tester performing impersonation needs appropriate impersonation rights. Never give impersonation rights to the runtime account merely for testing.

## 5. Risks when procedures run with owner privileges

Some DBMSs allow procedures to execute in a **stronger security context than the caller**. This mechanism is helpful: the application can be allowed to invoke a narrow task without receiving read/write permissions on entire tables. Yet it can also **amplify impact** if the procedure is exploited.

For example, SQL Server can use:

```sql
CREATE OR ALTER PROCEDURE dbo.RunApprovedOperation
    @ObjectId int
WITH EXECUTE AS OWNER
AS
BEGIN
    SET NOCOUNT ON;
    -- Fixed logic, checking business permissions/conditions
    -- and using safe parameters in every statement.
    SELECT ObjectId
    FROM dbo.ApprovedObjects
    WHERE ObjectId = @ObjectId;
END;
GO
```

`EXECUTE AS OWNER` can help manage internal module privileges, **but is appropriate only when the owner and all procedure behavior have been reviewed**. If the owner holds overly broad rights, or the procedure builds dynamic SQL from input, the risk can far exceed the caller's privileges.

A defensive design requires:

1. Identifying the genuine reason for **elevating privileges inside the module**.
2. Restricting the owner/definer identity or delegated privilege mechanism to **minimal objects and operations**.
3. Keeping queries static or using binding/allowlists when dynamic SQL is unavoidable.
4. Preventing runtime from modifying procedure definitions, configuration control tables, or objects the procedure can execute.
5. Checking end-user **business authorization** before running the operation, even when the database grants the caller `EXECUTE`.
6. Testing both valid commands and unauthorized-access cases under the real security context.

For SQL Server, **certificate-based module signing** is an option to grant scoped privileges to a module without granting those same privileges directly to callers. This technique involves signing workflows, key management, and re-signing whenever the module changes; it must be designed by an administrator who understands the exact added privileges.

## 6. PostgreSQL: `SECURITY INVOKER`, `SECURITY DEFINER`, and `EXECUTE`

In PostgreSQL, functions default to the **caller's** privileges (`SECURITY INVOKER`). When declared `SECURITY DEFINER`, a function can run with the privileges of the **function owner**. This is a useful mechanism to expose a narrow database API, but requires especially careful design.

### 6.1. Three-role architecture concept

```text
app_runtime       LOGIN, calls only permitted API functions
report_fn_owner   NOLOGIN, owns functions requiring bounded privileges
migration_role    manages DDL at deployment, never used for requests

app_runtime --EXECUTE--> api.list_published_products(...)
report_fn_owner --SELECT--> app_data.products
```

Key point: `report_fn_owner` is not `postgres`/superuser. It holds only the permissions needed on the relevant tables. If the function has a flaw, its execution privilege scope is better bounded.

### 6.2. Illustrative PostgreSQL example

Suppose schemas `api`, `app_data`, and table `app_data.products` were already created by migrations. The snippet below is a **design pattern to adapt**, not a standalone setup script for every environment:

```sql
-- Execute during deployment using a DDL-management account.
CREATE ROLE app_runtime LOGIN;
CREATE ROLE report_fn_owner NOLOGIN;

-- Function owner account needs access only to the specific table.
GRANT USAGE ON SCHEMA app_data TO report_fn_owner;
GRANT SELECT ON app_data.products TO report_fn_owner;

BEGIN;

CREATE FUNCTION api.list_published_products(p_category_id integer)
RETURNS TABLE (product_id bigint, product_name text)
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $function$
    SELECT p.id, p.name
    FROM app_data.products AS p
    WHERE p.category_id = p_category_id
      AND p.is_published = true
$function$;

-- Changing ownership requires corresponding DDL privileges.
ALTER FUNCTION api.list_published_products(integer)
OWNER TO report_fn_owner;

-- PostgreSQL functions often grant EXECUTE to PUBLIC by default:
-- revoke within the same creation transaction to avoid a grant window.
REVOKE ALL ON FUNCTION api.list_published_products(integer) FROM PUBLIC;
GRANT USAGE ON SCHEMA api TO app_runtime;
GRANT EXECUTE ON FUNCTION api.list_published_products(integer)
TO app_runtime;

COMMIT;
```

**Example assumptions:** `p.id` is `bigint`, `p.name` is `text`, the migration runner can change owners, the schemas/tables exist, and `app_runtime` inherits no extra privileges from other roles. In production, configure passwords/secrets, `CONNECT` grants, schema ownership, default privileges, and role lifecycle according to your account-management system; do not use this sample directly without verification.

Security points:

- **`SECURITY DEFINER`** lets the caller run a restricted query via `report_fn_owner`'s privileges.
- **`search_path` is fixed** and table names are schema-qualified; placing `pg_temp` last helps reduce spoofed-object risk during name resolution. Complex functions still need name-resolution review for every object, operator, and function used.
- **Revoking `PUBLIC`** prevents sensitive functions from being executed by every role with database access under default privileges.
- **Do not grant direct `SELECT`** on `app_data.products` to `app_runtime` just because the function reads that table.
- **`report_fn_owner` must have least privilege**. If it receives broad rights, `SECURITY DEFINER` becomes a dangerous escalation bridge.

PostgreSQL `SECURITY DEFINER` is very sensitive to `search_path`, schemas where others can create objects, and dynamically resolved functions/operators. **Do not treat `SET search_path` alone as an absolute guarantee**: keep user-writable schemas out of the search path, schema-qualify objects, and review every expression in the function.

### 6.3. Default function and schema privileges

A frequently missed issue: PostgreSQL normally grants `EXECUTE` on newly created functions to `PUBLIC` via default privileges unless defaults were altered. Therefore:

- Revoke `PUBLIC` inside the **same transaction that creates the function** if access must be restricted.
- Review `ALTER DEFAULT PRIVILEGES` for the relevant roles/schemas; do not assume another role's policy applies automatically.
- Verify schema `api` has properly scoped `USAGE`; schema `app_data` must not let runtime read tables directly.
- If using function overloading, review all signatures and grants on each corresponding function.

### 6.4. Row-level security does not automatically protect every `SECURITY DEFINER`

PostgreSQL provides **row-level security (RLS)** to restrict rows by policy. However, certain roles or table owners can **bypass RLS** under PostgreSQL rules, and `SECURITY DEFINER` can run under an identity different from the caller.

Therefore, inspect the **actual owner of tables/functions**, the `BYPASSRLS` attribute, whether `FORCE ROW LEVEL SECURITY` is configured where appropriate, and the identity source used by policies. **Never assume RLS applies identically when switching from `INVOKER` to `DEFINER`.**

If the application uses a single shared DB login for all users, passing `tenant_id` via a function parameter without authorization checks still fails to enforce access control: clients can request another tenant. A trusted principal/tenant verification mechanism must exist at the application tier or in the database with properly designed identity sources and policies.

## 7. MySQL: `SQL SECURITY DEFINER` and `INVOKER`

MySQL supports stored routine security contexts via `SQL SECURITY DEFINER` and `SQL SECURITY INVOKER`. In `DEFINER` mode, the routine runs internal operations under the definer account's privilege context; in `INVOKER` mode, the caller's privileges apply.

Example of a routine reading only published products (illustrative syntax; command-line tools may require adjusting `DELIMITER` when creating procedures):

```sql
DELIMITER $$

CREATE DEFINER = 'report_definer'@'localhost'
PROCEDURE shopdb.list_published_products(IN p_category_id INT)
SQL SECURITY DEFINER
BEGIN
    SELECT product_id, product_name
    FROM shopdb.products
    WHERE category_id = p_category_id
      AND is_published = 1;
END$$

DELIMITER ;
```

After creating the routine, the administrator grants access to the application identity:

```sql
GRANT EXECUTE ON PROCEDURE shopdb.list_published_products
TO 'app_runtime'@'app-host';
```

**Important conditions:** `report_definer` must exist with minimal privileges on `shopdb.products`; `app_runtime` must be able to connect and must not inherit extra privileges. Identities consisting of user and host parts are specific to MySQL and must match the real configuration. Privileges to create routines, specify arbitrary definers, and alter routines must be restricted to trusted migration workflows.

Items to verify in MySQL:

- The definer **should not** be a DBA/superuser account just because creating procedures is easier.
- Avoid relying on a definer that could be deleted or modified outside control; check account and routine lifecycle.
- Check active role privileges of definer/invoker according to the actual MySQL version and configuration.
- Do not let users alter routine names or SQL statements inside the body via an arbitrary request field.
- Test routine invocation using the real caller account, not only a full-privilege development account.

## 8. Stored procedures with dynamic SQL: least privilege still does not fix injection

A common mistake is assuming all statements inside a stored procedure are already protected by the database. If the procedure **builds SQL strings itself** from untrusted data, the data–syntax boundary is still broken.

### 8.1. Vulnerable SQL Server example

```sql
CREATE OR ALTER PROCEDURE dbo.SearchInvoicesUnsafe
    @SortExpression nvarchar(200)
AS
BEGIN
    DECLARE @sql nvarchar(max) =
        N'SELECT InvoiceId, Amount FROM dbo.Invoices ORDER BY '
        + @SortExpression;

    EXEC (@sql);
END;
GO
```

Here the caller sends a string placed directly after `ORDER BY`. The procedure **does not restrict** that string to predefined column names and keywords. If the procedure runs in a broadly privileged security context, the risk can far exceed the direct privileges of the calling login.

Do not "fix" this merely by restricting `EXECUTE` grants. **The procedure body itself must be fixed** to build queries safely, and the security context must still hold least privilege.

### 8.2. Controlled dynamic SQL construction

When dynamic SQL is necessary, **allowlist columns and directions**, then bind values with `sp_executesql`:

```sql
CREATE OR ALTER PROCEDURE dbo.SearchInvoices
    @CustomerId int,
    @SortKey nvarchar(20),
    @Descending bit
AS
BEGIN
    SET NOCOUNT ON;

    IF @SortKey NOT IN (N'date', N'amount')
       OR @SortKey IS NULL
    BEGIN
        THROW 50001, 'Unsupported sort field', 1;
    END;

    DECLARE @ColumnName sysname =
        CASE @SortKey
            WHEN N'date' THEN N'CreatedAt'
            WHEN N'amount' THEN N'Amount'
        END;

    DECLARE @Direction nvarchar(4) =
        CASE WHEN @Descending = 1 THEN N'DESC'
             ELSE N'ASC'
        END;

    DECLARE @sql nvarchar(max) =
        N'SELECT InvoiceId, Amount FROM dbo.Invoices '
      + N'WHERE CustomerId = @BoundCustomerId '
      + N'ORDER BY ' + QUOTENAME(@ColumnName)
      + N' ' + @Direction + N', InvoiceId ASC';

    EXEC sys.sp_executesql
        @sql,
        N'@BoundCustomerId int',
        @BoundCustomerId = @CustomerId;
END;
GO
```

In this example:

1. `@SortKey` can only choose between two **business keys**; column names come from fixed literals.
2. `@Direction` is only `ASC` or `DESC` generated by the procedure, never directly from a client string.
3. `QUOTENAME` formats the identifier per SQL Server grammar, but **does not replace the allowlist**. It does not decide which columns may be viewed/sorted.
4. `@CustomerId` is bound as `@BoundCustomerId` inside the dynamic SQL, not concatenated into text.
5. `InvoiceId ASC` provides a secondary sort criterion for deterministic ordering within a given data state.

**Important limitation:** this example illustrates SQL safe against injection, **not a complete procedure for authorization**. `@CustomerId` sent by the caller **does not prove** the caller is authorized for that customer. The procedure/app must check tenant/ACL scope using a trusted identity source. In addition, **dynamic SQL may not benefit from ownership chaining in the same way as static SQL**, so an appropriate grant mechanism (such as module signing or a scoped `EXECUTE AS`) and testing under the actual runtime account are required.

Before deployment, explicitly handle `@Descending IS NULL` per the API contract; the example above implicitly treats NULL as `ASC` via the `ELSE` branch. For APIs requiring a mandatory value, reject NULL with dedicated validation to avoid ambiguity.

## 9. Preventing privilege escalation through procedures

A high-privilege procedure is a **privileged intermediary** between callers and database objects. Even when a caller lacks direct `SELECT` or `UPDATE` rights, the procedure can perform actions on the caller's behalf if the security model allows it. Therefore, granting `EXECUTE` must be based on **the procedure's actual capabilities**, not just its name or line count.

### 9.1. Risk of overly "multi-purpose" procedures

For instance, a procedure named `ExecuteAdminAction` accepts `@Action` and `@Object` and updates arbitrary tables based on those strings. Even if the application only needs one small feature, granting `EXECUTE` may inadvertently expose many different branches.

Better design:

- Split into narrow procedures like `GetPublishedProducts`, `CreateOrder`, and `ApproveRefund`.
- Grant `EXECUTE` to **roles matching each function**, instead of lumping all procedures into a single catch-all role.
- Verify on the server which end users are allowed to perform each action.
- If a procedure takes an action-selection parameter, use a **business allowlist** and restrict permissions per branch; never allow passing SQL fragments, table names, or arbitrary privileges.

### 9.2. Privileges to alter procedures are more dangerous than they appear

Suppose a role can `ALTER`/`CREATE OR REPLACE` a procedure running under a high-privilege `DEFINER`. That role could attempt to **modify what the high-privilege security context executes**. That is a critical privilege-escalation boundary.

Therefore:

1. Runtime accounts must never arbitrarily alter procedures, functions, or schemas.
2. Migrations must run under a separate administrative role with proper review, signing, or deployment controls.
3. Prevent low-privilege users from creating spoofed objects in schemas/paths trusted by procedures.
4. Monitor DDL changes, owners/definers, and grants; audit privileges after every migration.
5. Never store DB administrative secrets inside runtime configurations merely for deployment convenience.

### 9.3. Least privilege for tasks outside the database

Some databases provide features interacting with the filesystem, program execution, networking, extensions, or links to external data sources. These are high-risk privileges and are usually **unnecessary** for ordinary procedure-based data reads/writes.

In SQL Server, do not enable/grant OS execution capabilities like `xp_cmdshell` just to make a simple procedure work. In PostgreSQL/MySQL, likewise avoid granting superuser, file/extension manipulation, or administrative privileges unless proven necessary. **Overly broad privileges can turn a minor logic bug or injection into a larger system compromise.**

## 10. Least privilege does not replace business authorization

**Database authorization** and **application authorization** typically live at two different layers.

For example, `app_runtime` has `EXECUTE dbo.GetInvoice`. This means **the application's login can invoke the procedure** under database privileges, not that Alice is authorized to view every invoice the procedure returns.

| Question | Primary responsible layer | Control |
| --- | --- | --- |
| Can `app_runtime` call `GetInvoice`? | Database role/permissions | Scoped `GRANT EXECUTE` |
| Can Alice view invoice 42? | Business authorization, possibly integrated with DB policies | Check owner/tenant/ACL against verified identity |
| Is `GetInvoice` safe against SQL injection? | Procedure code and driver/DB API | Static SQL or parameterization + structural allowlist |
| Are there fields on an authorized invoice that must be hidden? | Field-level authorization/serialization | Return only permitted fields |
| Is the HTML displaying the invoice safe? | Output layer | Context-appropriate output encoding |
| Can a single call overwhelm the entire system? | Database design and operations | Limits, timeouts, indexes, quotas, monitoring |

### 10.1. Never trust client-declared `tenantId` or `userId`

A procedure taking `@TenantId` is normal when **that value is derived by the application from a verified identity and passed via binding**. If the application forwards `?tenantId=123` straight from a URL into the procedure and treats that as an "authorization check," clients can swap the ID.

At the API boundary, verify **subject, action, resource, and context**. For multi-tenant models:

- Scope to the authenticated tenant.
- Check ACL/owner when finer-grained permissions exist within a tenant.
- Never let a broad owner/definer bypass query authorization filters.
- Re-check authorization for asynchronous operations, data exports, or state transitions.

A stored procedure can help enforce authorization checks close to the data, yet you must still know **where the subject context originates and whether it can be forged**.

### 10.2. Ensuring atomicity of authorization checks on writes

For state-updating operations, checking permissions in one query and modifying data in another can introduce a *time-of-check/time-of-use (TOCTOU)* flaw. When appropriate, perform conditional updates or transactions:

```sql
-- SQL pseudocode with placeholders: exact structure depends on DBMS.
UPDATE orders
SET status = ?
WHERE id = ?
  AND tenant_id = ?
  AND status = ?;
```

Values must be bound; affected row counts must be checked. If there are additional ACL or approval rules, combine them into appropriate transaction/locking logic rather than checking tenant alone. **A procedure having `UPDATE` permission does not mean every update is valid under business rules.**

## 11. Role of least privilege in injection defense

An injection vulnerability seeks to turn data into different commands. When a DB account holds too many privileges, exploitation can affect far more resources.

```mermaid
flowchart LR
    A["Untrusted input"] --> B["SQL concatenation bug in procedure"]
    B --> C["Parser executes unintended structure"]
    C --> D{"Effective privilege of security context?"}
    D -->|"Broad privileges"| E["Blast radius can be large"]
    D -->|"Least privilege"| F["Limits objects/operations that can be reached"]
    G["Binding + allowlist + authorization checks"] --> H["Prevents bug and limits impact up front"]
```

**Defense in depth** requires simultaneously:

1. **Prevention at the source:** type/semantic validation, structural and input-count limits.
2. **Prevention at the sink:** static SQL, bound parameters; if dynamic SQL is required, map structure from an allowlist.
3. **Authorization:** verify the end user is permitted to perform the action on the exact resource.
4. **Least database privilege:** runtime and definer hold only required permissions.
5. **Operational limits:** result caps, timeouts, quotas, transaction/lock hygiene, indexing, and query observability.
6. **Output safety:** never feed data directly into HTML, template sources, or shells simply because it came from a stored procedure.

Least privilege **does not fix query-logic flaws** inside an authorized procedure. For example, a procedure that only has read access to the products table can still read **more rows than intended from the products table** if a dynamic SQL condition is altered. Therefore, learners should not treat least privilege as the primary injection prevention mechanism.

## 12. Operations: separating migrations, runtime, and background jobs

An enterprise application typically runs several kinds of processes:

| Process type | Privileges to grant | What to avoid |
| --- | --- | --- |
| **Web/API runtime** | Invoke API-serving procedures, minimal data privileges | `db_owner`, DDL rights, unnecessary `EXECUTE` grants |
| **Reporting worker** | Invoke reporting procedures, read authorized data sources | Using admin credentials to speed up development |
| **Controlled data-modification job** | Task-scoped write privileges, logging/audit | All jobs sharing a single globally privileged account |
| **Migration/DDL** | Create/alter tables, procedures, grants during deployment | Using DDL credentials for daily requests |
| **Monitoring/health** | Read required metadata/metrics, never query secret data | Granting read on all tables just for convenient dashboards |

### 12.1. Secret management and connection pools

- Never hard-code DB passwords or tokens in code, public config files, or logs.
- Use a proper secret manager or identity integration; rotate credentials and retire old accounts systematically.
- Each service or workload may need its own role. Never share a single super-privileged account across all components.
- Verify connection pools **fully reset session state** when returning connections, especially if the app uses `SET ROLE`, session variables, temporary objects, or context affecting privileges.
- Ensure background tasks, queue consumers, and batch exports do not silently use broader credentials than the APIs they serve.

For multi-tenancy, storing the tenant in a DB session variable requires a trusted boundary design; **never assume a variable editable by a client or query has automatically become an unforgeable identity**.

### 12.2. Controlling privilege drift

Privileges can expand unintentionally over multiple production hotfixes:

```text
Week 1: GRANT EXECUTE on one procedure.
Week 2: permission denied error after adding dynamic SQL.
Week 3: grant SELECT on entire schema to unblock quickly.
Week 4: add db_owner for migration convenience.

Result: app_runtime is no longer least privilege.
```

When hitting a permission-denied error, determine **which exact privilege is missing and why**. You may need to fix ownership chaining, module signing, definer design, or split procedures; never default to opening database-wide permissions. Manage privilege configuration as code, review `GRANT`/`REVOKE` changes, and measure privilege drift across environments.

## 13. Testing least privilege for stored procedures

Testing must use **the actual database principal with production-equivalent privileges**. Tests run under DBA/superuser miss the most critical issues in this topic.

### 13.1. Test matrix

| Case | Expected behavior |
| --- | --- |
| `app_runtime` calls granted procedure | Succeeds if input/business context is valid |
| `app_runtime` calls ungranted procedure | Denied |
| `app_runtime` directly reads ungranted internal table | Denied |
| `app_runtime` executes DDL such as `ALTER TABLE` | Denied |
| Runtime modifies definition of procedure with `DEFINER`/`OWNER` | Denied |
| Static SQL in procedure with quote-containing value | Handled as value, never becomes syntax |
| Procedure builds dynamic SQL with out-of-allowlist sort | Rejected before running dynamic SQL |
| Valid caller unauthorized for another tenant's record | Does not read/write unauthorized record |
| `PUBLIC` or extraneous role can invoke sensitive function | Detected and revoked per policy |
| PostgreSQL definer owns function but is not superuser | Executes only granted bounded privileges |
| Schema in `search_path` is writable by other users | Cannot hijack definer object resolution |
| Reporting procedure receives input causing expensive query | Bounded by appropriate timeout/quota/range |
| Export job fetches data after user permissions were revoked | Enforces authorization policy at result-access time |
| Deploying new migration | Does not unintentionally expand runtime privileges |

### 13.2. Verifying effective privileges, not just GRANTs on paper

An account can receive privileges directly, via roles, via schemas, inherited from other roles, via ownership chains, or via security context. Therefore, reading a single `GRANT EXECUTE` line **is not enough** to prove an account lacks other permissions.

In a test environment, verify:

1. Log in as or accurately impersonate `app_runtime`.
2. Call permitted procedures and compare results with business requirements.
3. Attempt ungranted operations **using safe commands/appropriate metadata checks**, without running destructive DDL on production.
4. Check the actual owner/definer when the procedure executes.
5. Audit direct and inherited privileges on tables, schemas, databases, roles, and sensitive objects.
6. For dynamic SQL, determine under which security context the dynamic statement's privileges are checked.
7. Test tenant/ACL conditions and action permissions across multiple principals.
8. Observe execution time, connection pools, locks, and query timeouts for valid but heavy inputs.

The most important result is that **a restricted principal genuinely cannot act outside its scope**, not merely that application code happens not to call those actions in normal tests.

### 13.3. Injection testing and authorization testing must be separate

A procedure can be called by a least-privilege account and still suffer SQL injection that alters queries **within its existing privileges**. Conversely, a procedure with completely parameterized queries can still read another user's records if object-level authorization is missing.

Therefore, at least three independent test groups are needed:

- **Sink safety:** input is not concatenated into SQL syntax; values are bound; dynamic structure comes from allowlists.
- **Database least privilege:** DB principal lacks rights to run unlisted procedures, tables, or operations.
- **Business authorization:** end user is authorized for the specific resource and action, even when `EXECUTE` is granted on the procedure.

A test returning `403` does not prove a SQL statement is injection-free; a passing binding test does not prove data authorization. **Each security property requires its own evidence.**

## 14. Misconceptions to avoid

**"Just granting EXECUTE to the app is secure enough."** No. You must examine what the procedure does, the body's effective privileges, authorization logic, and the account's other privileges.

**"Procedures run inside the database, so they automatically prevent SQL injection."** No. Dynamic SQL using string concatenation can still turn data into syntax.

**"Just using `EXECUTE AS OWNER` or `SECURITY DEFINER` fixes permission denied errors."** That may cause excessive privilege elevation. Inspect the right owner/definer, search path, ACLs, and required permissions.

**"A low-privilege DB account means we don't need authorization between Alice and Bob."** No. One app login can serve many users; DB privileges alone cannot distinguish per-record rights.

**"Just REVOKE SELECT and callers cannot obtain table data."** Not necessarily. If callers can execute a procedure returning table data under an appropriate security context, they still receive whatever data the procedure is allowed to return. You must bound **the procedure's capabilities**.

**"Limiting row count eliminates availability risk."** No. A query may still sort, scan, or lock large amounts of data before returning a small number of rows.

**"Sanitizers make values sent to procedures trustworthy."** No. Sanitizers are context-dependent; access control and SQL binding belong to different layers.

**"Dev works under admin, so prod will be safe."** No. Tests must run under a restricted principal, verifying both allowed and denied operations.

## 15. Design scenario: order placement and revenue reporting

A retail application has three tasks:

1. Customers look up published products.
2. Customers create their own orders.
3. Finance staff export aggregated revenue reports.

The initial design used a single `app_db_admin` account with `db_owner`, calling every stored procedure and reading every table. This **far exceeds what each task needs**. If a reporting endpoint or procedure has an injection bug, impact can spread to order modification and schema administration.

A reduced-privilege design could include:

| Component | Intended role/privileges | Additional business checks |
| --- | --- | --- |
| Catalog API | `EXECUTE GetPublishedProducts` | Published products only |
| Order API | `EXECUTE CreateOrder` via appropriate role | Authenticated user, quantities/inventory, order owner |
| Reporting worker | `EXECUTE GetSalesSummary` | Finance-authorized users and allowed data scope only |
| Deployment account | DDL privileges required for migrations | Never used in request/runtime |
| Delegated definer/owner | Read/write only tables needed by specific procedures | No unrelated DB administrative rights |

**Design questions:**

1. Does runtime need direct `SELECT` on the orders table, or only `EXECUTE` on a narrow procedure?
2. Should the reporting procedure run as `INVOKER` or `DEFINER`? If `DEFINER`, does that role truly need only `SELECT` on revenue sources?
3. If a customer alters `orderId`, what check prevents reading someone else's order?
4. If `sort=...` enters the reporting procedure, is it mapped to constants or concatenated into dynamic SQL?
5. When adding new fields, could a migration accidentally grant schema-wide `SELECT` to the runtime account?
6. Who is permitted to alter procedures or privileged functions, and are those changes reviewed/audited?
7. If a valid query is resource-intensive, where are limits/timeouts/quotas and who can cancel the command?

A sound design demonstrates **business functionality working with the minimal privilege set**, while rejecting out-of-list operations, keeping input separate from SQL syntax, enforcing user authorization on data, and bounding operational risk.

## 16. Pre-deployment database privilege review checklist

For every service using stored procedures, verify:

1. **Which runtime principal actually logs into the database?** Is it shared with migrations, reporting, or workers?
2. **What is the exact list of procedures that must be called?** Can `EXECUTE` be granted per object rather than schema- or database-wide?
3. **Which direct table permissions are required?** Are excessive permissions being granted due to ownership chaining, dynamic SQL, or misdesigned definers?
4. **Under which security context does the procedure run?** Caller, owner, definer, or privileges from module signing?
5. **What privileges does the owner/definer hold?** Does it have unnecessary superuser/admin/DDL/file/OS privileges?
6. **Can runtime alter procedures, schemas, or auxiliary objects?** Is object spoofing possible via `search_path`/schemas?
7. **Do procedure inputs enter dynamic SQL?** Are values bound and identifiers/keywords chosen from allowlists?
8. **Where is business authorization enforced?** Are tenant, owner, ACL, and action checked using a trusted identity source?
9. **Are there unintended default or inherited privileges?** Have `PUBLIC`, role memberships, and legacy grants been reviewed?
10. **Have tests run under the real runtime role?** Have denied privileges and injection/over-authorized access cases been tested?
11. **Are privileges managed via migrations and audited?** Is there a plan to revoke unused grants/credentials?
12. **Where are availability limits and output safety?** Are there quotas, timeouts, monitoring, encoding, and bounds on returned data?

This checklist is a **review framework**, not a substitute for inspecting active privileges and running real tests on the DBMS in use.

## 17. Key takeaways

**Least privilege database user restricts what the application account and a stored procedure's security context can actually perform.** An application needing to call only a few narrow procedures should not by default connect with an account holding admin rights, `ALL PRIVILEGES`, or read/write access across every table.

**Stored procedures do not automatically block injection or authorization bypass.** You must use static SQL or parameterization, control dynamic SQL structure via allowlists, define `INVOKER/DEFINER/OWNER` privileges per DBMS, and verify end-user authorization on every action and resource. When elevating privileges via a procedure, restrict **both the definer/owner's privileges and the capabilities of the procedure itself**.

Core review rule: **"If a request or procedure is exploited, what can the current DB account and execution context actually do — and are those privileges genuinely necessary for this business function?"**
