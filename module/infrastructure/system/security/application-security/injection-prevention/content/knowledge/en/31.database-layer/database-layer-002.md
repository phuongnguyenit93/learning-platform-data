# Read-only account: Using a read-only database account to limit injection impact

## 1. Why is a read-only database account an important defense layer?

A web application typically accesses a database via a **database account** or **database role**. That account can be granted various permissions: reading tables, writing records, deleting data, altering schemas, running stored procedures, creating objects, or managing users.

Suppose a system has a reporting API that only executes:

```sql
SELECT id, status, created_at
FROM reporting.order_overview
WHERE id = ?;
```

In terms of business needs, the API **does not need** `INSERT`, `UPDATE`, `DELETE`, `DROP TABLE`, or permissions to grant privileges to other accounts. If it connects using an administrative account or an account with full database privileges, a SQL injection vulnerability could be amplified into an impact far greater than what the API actually requires.

A **read-only account** in this context is a **database principal granted a read-only set of permissions sufficient to execute valid queries**, without unnecessary data-modifying or administrative privileges. It is an application of the **least privilege** and **defense in depth** principles.

This lesson belongs to the **Database layer** chapter in the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module studies injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax — including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection — along with parameterization, output encoding, testing, and context-aware defenses. This lesson focuses on **restricting permissions at the database**, specifically **reducing impact when an injection flaw or other programming bug still slips past the application**.

### Learning objectives

After this lesson, the learner can:

1. Explain a read-only account and the differences among **database privileges**, a **read-only transaction**, a **read replica**, and a read-only HTTP API.
2. Understand why a read-only account **reduces blast radius** but **does not fix SQL injection**.
3. Distinguish `SELECT` privileges from `INSERT`, `UPDATE`, `DELETE`, `CREATE`, `ALTER`, `DROP`, `EXECUTE`, file/network privileges, and administrative rights.
4. Design database roles by **use case, schema, view, column, row, and tenant**.
5. Grant permissions in a controlled manner in PostgreSQL, MySQL, and SQL Server; understand the case of SQLite lacking built-in database accounts.
6. Identify **PUBLIC grants, role inheritance, default privileges, view ownership, SECURITY DEFINER, and Row-Level Security (RLS)**.
7. Separate read/write connection pools, credentials, and migration/admin roles.
8. Create positive/negative tests proving the account only has necessary permissions.
9. Operate via secrets managers, rotation, auditing, monitoring, and periodic permission review workflows.
10. Combine this mechanism with prepared statements, typed queries, authorization, quotas, and isolation.

## 2. Distinguishing three database security goals

When discussing injection risk, three goals must be distinguished:

| Goal | Question | How does a read-only account help? |
| --- | --- | --- |
| **Confidentiality** | Can a user read unauthorized data? | Only limits scope if `SELECT`/view/row permissions are already restricted |
| **Integrity** | Can a user modify or delete data without authorization? | Reduces risk if the account genuinely lacks write privileges |
| **Availability** | Can a user make the DB or API slow, hung, or overloaded? | **Does not solve this automatically**; read queries can still consume CPU/I/O/locks |

A read-only account is best suited for **reducing the ability to alter data**. However, if that account can `SELECT` every sensitive table, a SQL injection can still expose data. And if a `SELECT` query inadvertently scans millions of rows or causes heavy locking/load, DB performance can still suffer.

**Never call an endpoint "safe from SQL injection" merely because the connection uses a read-only account.** Both prepared statements and permissions must be examined.

### 2.1. Why is this defense in depth, not the sole defense?

The primary defense for SQL injection remains **keeping data separate from SQL syntax** via parameterized queries/prepared statements, or properly using typed query builders. A read-only account helps **limit the fallout** when a code path fails to follow that principle.

A sound architecture can simultaneously:
- Validate input by type and business rules.
- Use bind parameters for values.
- Allowlist non-bindable SQL components such as column names and sort directions.
- Enforce authorization by principal/tenant/resource.
- Use a database principal with only necessary permissions.
- Apply query/transaction timeouts, quotas, and monitoring.

Each layer answers a different question.

## 3. What actually defines a "read-only account"?

**An account name does not create permissions.** A database user named `readonly_user` can still write if it holds corresponding grants or inherited privileges.

What must be evaluated are **effective privileges**:
- Direct grants to the account.
- Privileges inherited via role membership.
- Privileges of default groups/roles such as `PUBLIC`.
- Privileges from database/schema/table/view/column levels.
- Privileges to invoke stored procedures/functions and their side effects.
- Privileges to create temporary objects, extensions, external connections, or access files.
- Privileges from ownership, superuser/admin, `BYPASSRLS`, `SECURITY DEFINER`, impersonation, or role switching.
- Changes introduced by migrations, plugins, or runtime environment policies.

Do not define "read-only" solely by the account **not having a direct `GRANT UPDATE`**. It may inherit rights from another role, or through a higher-privilege routine.

### 3.1. What does a well-designed read-only account look like?

Example model:

```text
svc_reporting        (login role)
    |
    +-- reporting_reader (non-login capability role)
            |
            +-- CONNECT to the reporting database
            +-- USAGE on the reporting schema
            +-- SELECT on approved reporting views
            |
            +-- NO unnecessary DML/DDL/admin privileges
```

Permissions on approved views are governed by reporting requirements, rather than blindly applying `SELECT` to all tables in the database.

### 3.2. Read-only accounts must be verified in the real environment

Grants can differ between:
- Local development.
- Integration/staging.
- Production.
- Primary database and read replica.
- A database freshly restored from backup.
- Tenant-specific schemas.
- Database state after migrations.

Do not infer production permissions solely from a config file or a role name in code. Verify **effective permissions** in the exact target environment.

## 4. Concepts easily confused

| Mechanism | What does it actually restrict? | Limitations |
| --- | --- | --- |
| **Read-only DB account/role** | DB principal privileges enforced by the server | Does not prevent all unauthorized reads or resource-heavy queries |
| **Read-only transaction** | Operations allowed in a specific transaction per DB rules | Does not replace user grants; may not apply to other transactions |
| **Read replica** | Replica environment serving read queries per DB mechanics | Does not automatically resolve table/row permissions; may have lag and specific limits |
| **HTTP GET endpoint** | Web API semantics if code complies | Does not enforce that the DB account cannot write |
| **SELECT-only SQL text** | Statement the application intends to run | If SQL injection alters meaning, grants still matter |
| **Application role "viewer"** | Business permissions in the app | Does not automatically change database role privileges |
| **View** | How columns/rows are presented/restricted by design | Owner rights, invoker/definer, RLS, and functions need review |
| **RLS** | DB-enforced rules for rows | Does not replace object-level grants and app authn/authz |

A service can simultaneously use a read-only account + read-only transaction + read replica. Those are multiple layers, not synonyms.

## 5. Threat model: an injection bug passes through a data-reading service

Suppose an application has three tasks:
1. Users view revenue reports.
2. Users create orders.
3. Admins manage schemas/migrations.

These three tasks **should not use the same database credentials**.

```mermaid
flowchart TD
    A["Untrusted HTTP query / body"] --> B["API parser + type validation"]
    B --> C{"Operation type"}
    C -->|"Read reporting"| D["Reporting service"]
    C -->|"Create/modify"| E["Write service"]
    D --> F["Read-only connection pool"]
    E --> G["Separate write connection pool"]
    F --> H["SELECT approved views/tables"]
    G --> I["Bounded INSERT/UPDATE per privileges"]
    J["Migration runner/DBA"] --> K["Separate admin credentials"]
    K --> L["DDL during maintenance window"]
    M["Prepared SQL + authz + quotas"] --> D
    M --> E
```

If a reporting query path has a SQL injection flaw, **the database must still reject operations outside the reporting account's privileges**. That can prevent writing/deleting data in the DB, but does not automatically protect tables the account is still permitted to read.

### 5.1. Least-privilege set depends on business capability

There is no single universally safe "generic read-only role for all services".

For example:
- A public catalog page only needs `SELECT` on published products.
- An internal dashboard only needs aggregated statistics columns.
- A billing service needs to view invoices belonging to the current tenant.
- Support staff may view ticket metadata but must not read secrets/tokens.
- An audit/report service may need broader data, but must be granted specifically for its purpose.

**A read-only account must be bound to the right dataset**, not just the `SELECT` verb.

## 6. SQL injection still occurs on a read-only account

A query using user input via string concatenation:

```python
# DO NOT DO THIS: building SQL via string concatenation.
sql = (
    "SELECT id, status FROM orders "
    "WHERE customer_ref = '" + customer_ref + "'"
)
cursor.execute(sql)
```

If untrusted input is interpreted as SQL syntax, the application has SQL injection even if the DB login lacks `UPDATE` rights.

The difference is that **the impact is constrained by database privileges**:
- `UPDATE`/`DELETE` on prohibited tables may fail.
- `SELECT` on granted tables can still run.
- If the account is allowed to view PII/secrets, data can still be leaked.
- CPU/I/O-intensive or delayed queries can still affect availability.
- Certain routines/functions with side effects may still be callable if privileges permit.

**Do not stop at "write commands got permission denied" and consider the vulnerability resolved.** Query injection and read scope must both be fixed at the root.

## 7. Primary defense remains parameterized queries

Python example with the PostgreSQL `psycopg` driver:

```python
import os
import psycopg
from uuid import UUID

def get_order_status(order_id_text: str):
    # Validate business type before calling DB.
    order_id = UUID(order_id_text)

    # REPORTING_READ_DSN uses credentials belonging to the DB read role.
    # Secret is supplied via secret manager/runtime config.
    with psycopg.connect(os.environ["REPORTING_READ_DSN"]) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, status
                FROM reporting.order_overview
                WHERE id = %s
                """,
                (order_id,),
            )
            return cur.fetchone()
```

Here:
- `UUID` validates the ID against the expected data type.
- `%s` and tuple arguments are **driver parameter binding**.
- The SQL statement is determined by the developer.
- The database connection uses **read-only credentials**.
- The service must still enforce **authorization by principal/tenant/resource** before returning results.

With other drivers, placeholder syntax varies: `?`, `$1`, `@p1`, or named forms. Do not concatenate placeholder strings based on input.

### 7.1. Table/column names cannot be bound the way values are bound

If letting the user choose a sort field, do not concatenate a raw string:

```python
# DO NOT DO THIS:
sql = "SELECT ... ORDER BY " + user_sort
```

Replace with an **allowlist**:

```python
SORT_COLUMNS = {
    "created": "created_at",
    "status": "status",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

def build_order_clause(sort_key: str, direction: str) -> str:
    column = SORT_COLUMNS.get(sort_key)
    sql_direction = SORT_DIRECTIONS.get(direction)

    if column is None or sql_direction is None:
        raise ValueError("Unsupported sorting")

    return "ORDER BY " + column + " " + sql_direction
```

This only constructs **a syntax fragment from server-defined literals**. User data never enters SQL source. If the SQL composer/ORM provides a safe expression/identifier API, prefer that API.

### 7.2. A read-only account is a complementary layer

Functions using prepared statements should still use properly scoped accounts. Conversely, a read-only account does not replace prepared statements. When one layer fails, the other helps reduce fallout.

## 8. Grant permissions along database → schema → object

A relational DBMS can divide permissions across multiple levels:

```text
Database
  ├─ Schemas / namespaces
  │    ├─ Tables
  │    ├─ Views
  │    ├─ Sequences
  │    └─ Functions / procedures
  └─ Administrative and server-level capabilities
```

**Read-only permissions are most effective when the object set is explicit.** An account permitted to `SELECT` every table in the DB could view password hashes, token tables, audit logs, or other tenants' data.

Prioritize:
1. Identify query/report endpoints.
2. Identify the tables/views/columns genuinely needed.
3. Do not use `SELECT *` for reports if only a few columns are needed.
4. Create views or reporting tables containing selected data where appropriate.
5. Grant `SELECT` on the **approved object set**.
6. Restrict privileges on other sensitive schemas.
7. Test behavior when schemas change.
8. Enforce row/tenant controls.

### 8.1. Column-level and view-level grants

A report might only need `order_id`, `status`, and `created_at`, without needing shipping addresses, emails, or billing details.

A clearly designed view:

```sql
CREATE VIEW reporting.order_overview AS
SELECT
    id,
    status,
    created_at
FROM app.orders;
```

This is DDL run by migration/admin, **not the reporting account**. When the report role only has permission to read the view and has no direct privileges on the base table, the data exposure surface can be significantly reduced.

**Note:** views carry permission semantics of the **view owner/invoker**, which differ across DBs and versions. In PostgreSQL, views by default involve the view owner's privileges on underlying tables; `security_invoker` views are an option starting in PostgreSQL 15, changing how permissions/RLS apply. In MySQL, `SQL SECURITY DEFINER/INVOKER` also requires review. Do not assume "a view always enforces the caller's permissions" across all DBMSs.

### 8.2. Column projection is not row-level authorization by itself

A view selecting only a few columns can still return **every row** if there is no row-scoping policy. If tenant A and tenant B share a role, tenant ID/owner checks must be enforced in the service and/or a properly designed DB RLS policy.

## 9. PostgreSQL: login role and capability role pattern

PostgreSQL manages permissions via **roles**; a role can have `LOGIN` or `NOLOGIN`. A convenient design separates:

- **Capability role:** holds the approved set of read GRANTs, cannot log in directly.
- **Service login role:** application connects with separate credentials and belongs only to the appropriate capability role.
- **Migration/admin role:** owns schemas and holds DDL rights, used outside the request path.

### 9.1. Example of narrow grants on an approved view

The following statements are **illustrative for a new environment or reviewed migration**. Do not run verbatim in production; role names, schemas, and ownership must match the real system.

```sql
-- Run with an administrative principal having required privileges.
CREATE ROLE reporting_reader NOLOGIN;

-- Login role provisioned and supplied credentials via secret manager.
-- Do not write real passwords in migrations/source code.
CREATE ROLE svc_reporting LOGIN;

GRANT reporting_reader TO svc_reporting;

GRANT CONNECT ON DATABASE appdb
    TO reporting_reader;

GRANT USAGE ON SCHEMA reporting
    TO reporting_reader;

GRANT SELECT ON TABLE reporting.order_overview
    TO reporting_reader;
```

Keep in mind:
- `GRANT CONNECT` allows connecting to the DB; **it does not automatically allow reading tables**.
- `USAGE` on a schema enables accessing object names according to object privileges.
- `GRANT SELECT` on the exact view is the specific read permission.
- `svc_reporting` must **actually receive effective privileges** from membership per inheritance/role settings policy.
- Another role that `svc_reporting` belongs to could grant extra privileges; all memberships must be audited.
- Roles used for reporting **should not have SUPERUSER, CREATEDB, CREATEROLE, REPLICATION, or BYPASSRLS attributes**.
- Do not grant write, DDL, extension installation, or server control privileges.

**Version note:** PostgreSQL role membership/inheritance options have changed in detail across versions; verify effective privileges on the deployed server rather than relying solely on reading a `GRANT role` statement.

### 9.2. Why not immediately use `GRANT SELECT ON ALL TABLES IN SCHEMA app`?

The statement:

```sql
-- Not recommended by default if the schema holds many private tables.
GRANT SELECT ON ALL TABLES IN SCHEMA app
    TO reporting_reader;
```

can grant permissions on **all existing tables/views in the schema** (according to DB permission semantics), including tables unneeded for reporting. It does not automatically apply to future tables; default privileges are a separate mechanism.

If a schema **exclusively for classified reporting data** genuinely requires all its tables to be read, schema-level granting can be reasonable. However, schema boundaries must be defined and checked whenever new objects are added.

### 9.3. Privileges on new objects

PostgreSQL has the `ALTER DEFAULT PRIVILEGES` mechanism to specify grants for objects created later by **a specific owner role**.

Example:

```sql
-- ONLY use if policy permits auto-granting read access on all new tables
-- created by migration_owner in the reporting schema.
ALTER DEFAULT PRIVILEGES
    FOR ROLE migration_owner
    IN SCHEMA reporting
GRANT SELECT ON TABLES TO reporting_reader;
```

Risk: if someone accidentally creates a new table with sensitive data in `reporting`, the reporting account may immediately receive read privileges. Therefore:
- For mixed-sensitivity schemas, prefer **explicit GRANT per object**.
- If using default grants, bind them to the right owner/schema and maintain regression tests.
- Remember that `ALTER DEFAULT PRIVILEGES` scopes **future objects** by creating role; it does not retroactively grant privileges on existing tables.

## 10. PostgreSQL: effective privileges are more than direct GRANTs

An account can gain additional privileges via:
- Role membership.
- `PUBLIC` privileges.
- Object ownership.
- `SECURITY DEFINER` functions.
- Privileged predefined roles.
- RLS bypass attributes.
- Future default grants.
- Manual DDL/grants from DBAs or migrations.

### 10.1. Evaluating with privilege functions

Audit SQL example with known object names:

```sql
SELECT
  has_database_privilege(
    'svc_reporting',
    'appdb',
    'CONNECT'
  ) AS can_connect,
  has_schema_privilege(
    'svc_reporting',
    'reporting',
    'USAGE'
  ) AS can_use_reporting_schema,
  has_table_privilege(
    'svc_reporting',
    'reporting.order_overview',
    'SELECT'
  ) AS can_read_overview,
  has_table_privilege(
    'svc_reporting',
    'reporting.order_overview',
    'UPDATE'
  ) AS can_update_overview;
```

These are **a few specific questions**, not a complete audit of a role's permissions. They do not automatically list every readable table or every callable function.

Also inspect:
- Membership chains, role attributes.
- Direct grants / inherited grants / public grants.
- Schema usage, function execution.
- Base table access or sensitive schemas.
- Ability to assume a more powerful role.
- Actual RLS behavior on tables.
- Privileges granted at the database/server level.

### 10.2. `PUBLIC` can grant privileges you do not see on the user

In PostgreSQL, `PUBLIC` is a special group encompassing all roles under permission semantics. Certain default privileges or legacy grants may be assigned via `PUBLIC`, such as function execution rights depending on configuration.

It is insufficient to run:

```sql
REVOKE UPDATE ON reporting.order_overview
FROM svc_reporting;
```

and conclude the account cannot write: it could still inherit privileges from another role or hold rights through ownership.

Moreover, `REVOKE` of a direct privilege **does not remove** the same privilege granted via another role or `PUBLIC`. Policy evaluation must examine the **effective privilege graph**.

### 10.3. Do not blindly run global REVOKEs

Commands like `REVOKE ... FROM PUBLIC` on databases/schemas/functions can break multiple applications. Instead:
1. Measure current privileges.
2. Identify dependent services.
3. Plan migration and rollback.
4. Scope changes to exact objects/schemas.
5. Test in staging before production.
6. Avoid breaking existing applications.

**Least privilege does not mean running a mass REVOKE script without understanding dependencies.**

## 11. PostgreSQL: SELECT is not guaranteed purely read-only along every path

A dangerous misconception:

> "Every statement starting with `SELECT` has no side effects."

In many database systems, a query can call **functions**. A function can read data, consume time, execute with higher privileges, or, if defined/granted accordingly, produce side effects.

In PostgreSQL, examine:
- `EXECUTE` privileges on functions.
- Functions marked `SECURITY DEFINER`.
- Privileged functions/extensions.
- Predefined roles granting file reads, program execution, or special capabilities.
- Ownership and search path inside functions.
- Application-created routines that write data or connect to external systems.

A **read-only transaction** can restrict certain types of in-DB writes, but does not automatically guarantee all routines outside the DB are side-effect-free and does not replace function permission controls.

### 11.1. `SECURITY DEFINER` requires special review

A `SECURITY DEFINER` function can execute with the privileges of the **function owner**, rather than the caller's normal privileges for operations inside the function.

This serves a legitimate purpose: creating a narrow database API. However, if the function is overly generic or contains a SQL injection flaw, a read-only caller could reach privileges beyond its direct `SELECT` set.

Check:
- What privileges does the function owner have?
- Does the caller have `EXECUTE`?
- Does the function concatenate dynamic SQL?
- Can the search path be influenced by the caller?
- Are input types and authorization validated?
- Are there side effects or calls to other functions?
- Is the function invoked via views/triggers or other SQL statements?

**Do not assume every `SECURITY DEFINER` is dangerous**, but it must have a threat model and tests.

### 11.2. Default function EXECUTE and `PUBLIC`

In PostgreSQL, some function privileges have defaults involving `PUBLIC`. For sensitive application-created functions, review `EXECUTE` rights immediately at provisioning/migration time.

Example DBA-managed policy:

```sql
-- Illustrated on the exact reviewed function.
REVOKE EXECUTE ON FUNCTION
    admin.rotate_sensitive_setting()
FROM PUBLIC;
```

Actual function identity syntax may require **parameter types** to specify the exact overload. This statement only illustrates **narrowing a specific function's privilege**, not a recommendation to indiscriminately revoke all functions.

### 11.3. Functions, routines, and network/file access

An account barred from DML can still cause impact if granted rights to:
- Execute higher-privilege stored procedures.
- Read server-side files/resources through privileged capabilities.
- Invoke external language extensions or network-enabled UDFs.
- Perform CPU/I/O-intensive computations/queries.
- Call functions with side effects outside transactions.

**The keyword `SELECT` is not enough to infer "zero system impact".** The **capability surface** must also be bounded.

## 12. PostgreSQL: RLS for multi-tenant data

A read-only account does not automatically restrict **which rows** can be read. If a table holds records for multiple tenants, a SQL injection in a service query can access other tenants' rows when the account has `SELECT` on the whole table.

PostgreSQL provides **Row-Level Security (RLS)**, allowing policies to be attached to tables.

Illustrative example:

```sql
-- Run by owner/admin in an appropriately designed environment.
ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_visible_to_tenant
ON app.orders
FOR SELECT
TO tenant_reader
USING (tenant_id = current_setting('app.tenant_id', true));
```

**Important warning:** this is an example policy shape, **not a complete tenant isolation design**. `current_setting('app.tenant_id')` reads a custom session setting; if a caller with SQL injection can change that value via SQL or role settings, it **is not an absolute trusted identity**. Tenant context setting, role permissions, query paths, and transaction boundaries must all be strictly controlled.

A stronger model may use:
- Separate database roles/identities per tenant or workload.
- Tables and policies based on principals that the caller cannot forge.
- RLS tied to properly managed trusted server-side auth context.
- Resource-level authorization in the application service.
- View/repository scoping and negative tests with two tenants.

### 12.1. Ownership and RLS bypass

In PostgreSQL:
- Superusers and roles with `BYPASSRLS` can bypass RLS.
- Table owners generally have special behavior regarding RLS and may require `FORCE ROW LEVEL SECURITY` if the owner must also be subject to the policy.
- `SECURITY DEFINER` functions and views with owner privileges need separate review.
- A well-written policy can fail to enforce the expected boundary if the account owns the table or holds bypass rights.

Do not grant `BYPASSRLS`, superuser, or unnecessary table ownership to a reporting login. **Test with the application's actual effective role**, not just as admin.

### 12.2. Do not use RLS to omit object-level permissions

RLS filters rows per policy; the account still requires `SELECT` on the object under the DB privilege model. Combining object-level grants and row-level policies reduces both **table surface** and **in-table data surface**.

## 13. PostgreSQL: view ownership and `security_invoker`

Views are a good tool to return only columns needed for reports, but security depends on how the database evaluates permissions.

In PostgreSQL, ordinary views check underlying-table privileges under the view owner in corresponding contexts. PostgreSQL 15+ supports the `security_invoker` option to use the caller's privileges for underlying references.

Example:

```sql
-- PostgreSQL 15+ syntax illustration, not applicable to all versions.
CREATE VIEW reporting.order_overview_invoker
WITH (security_invoker = true) AS
SELECT id, status, created_at
FROM app.orders;
```

With a `security_invoker` view, the caller may need permissions on the underlying tables; thus it is no longer suitable if the goal is **grant view-only access and forbid direct table access**. No single view configuration automatically satisfies every requirement simultaneously.

**How to choose properly:**
- Decide whether to use an owner-rights view or an invoker-rights view.
- Evaluate view owner privileges, RLS context, and underlying tables.
- Do not let a view inadvertently bypass tenant policies.
- Use a dedicated low-privilege view owner when appropriate.
- Test direct table vs. view access, row filtering, and called functions.
- For highly sensitive data, consider materialized/reporting tables built under separate policies instead of exposing base tables directly.

A view does not replace service-layer authorization.

## 14. PostgreSQL: read-only transactions are useful, yet a different layer

PostgreSQL allows setting a transaction to read-only:

```sql
BEGIN TRANSACTION READ ONLY;

SELECT id, status
FROM reporting.order_overview
WHERE id = $1;

COMMIT;
```

This is a **transaction mode**, not a GRANT. An account with write privileges in another transaction can still write when the transaction mode changes per privileges/configuration. A read-only session default can help prevent unintended writes, but **does not replace permission granting**.

### 14.1. Why not rely solely on `default_transaction_read_only`?

A session setting can be changed in contexts where permitted. If the connection still uses broad write privileges, a SQL injection or another code path can escape the "read-only by default" expectation depending on DB/runtime capabilities.

**Database authorization via role grants** is the primary boundary when the goal is preventing a read endpoint from writing business tables.

### 14.2. Read-only transactions do not replace query budgets

`SELECT` can still:
- Scan large tables.
- Perform memory-heavy joins or sorts.
- Cause lock/wait contention depending on isolation level and statement.
- Invoke functions or process large amounts of data.
- Hold transactions open too long and impede vacuum/maintenance in some DBs.

Separate statement timeouts, idle transaction timeouts, pool limits, and resource management are needed.

## 15. Separate read pools and write pools

A real service often needs both reads and writes. A common mistake is using **a single connection pool with write permissions** for all routes for configuration convenience.

Instead:

```text
GET /reports      -> REPORTING_READ_DSN -> reporting_reader
GET /orders/:id    -> READ_DSN          -> scoped_reader
POST /orders       -> WRITE_DSN         -> order_writer
PATCH /orders/:id  -> WRITE_DSN         -> order_writer
DB migrations      -> MIGRATION_DSN     -> schema_owner
```

Note that GET/POST here only indicate routing intent; **the HTTP method does not determine database permissions**. A search POST can be read-only, while a poorly designed GET can cause side effects. Privileges must be divided by **business operation**, not just HTTP method.

### 15.1. Pool operational rules

- Each pool uses **separate credentials**.
- Connection factories for read endpoints do not automatically fall back to the write pool when connections are exhausted.
- Do not log DSNs containing passwords.
- Do not use admin credentials in the application process.
- Do not put write credentials in frontend/client config.
- Pools have max connections and query timeouts tailored to the workload.
- Set non-PII application names/connection tags.
- When a read replica is lost, handle failover in a controlled way — do not automatically fall back to admin/write credentials.
- Test route-to-pool mapping via connection identity.

### 15.2. A service with write access still needs internal boundaries

If both read and write credentials reside in **the same process**, a severe vulnerability like arbitrary code execution can access both. Separating pools reduces **accidental usage and injection blast radius per connection**, though it is not equivalent to inter-process isolation.

For sensitive workloads, separate services or a credential broker can be used so the reporting component **never receives the write secret**.

## 16. Secrets and session configuration

A read-only account is still a valuable credential: it can read important data.

Best practices:
- Provision credentials via a secret manager or corresponding identity system.
- Rotate periodically and upon suspected exposure.
- Use TLS for DB connections where appropriate.
- Do not store passwords in git/migrations.
- Do not log connection strings.
- Separate credentials by service/environment.
- Do not use a DBA's personal credentials in automation.
- Restrict connection sources/network access.
- Set appropriate session defaults without treating them as replacements for GRANTs.
- Revoke credentials when a service is decommissioned or loses access.

**"Read-only" does not mean "this secret doesn't matter".**

### 16.1. Role elevation and `SET ROLE`

A login role may be granted membership in other roles. Some DBs support role switching or impersonation under specific rules. If a read login can switch to a writer/admin role, the least-privilege objective can fail.

Inspect **effective role membership and the ability to assume roles**, not just a `GRANT SELECT` statement on a single view.

## 17. MySQL: narrow read roles by object

MySQL has different account/role privileges from PostgreSQL, yet the principle remains **granting no more than the objects the report needs**.

Illustrative example for MySQL 8.0 with a pre-provisioned login account:

```sql
-- Run by DBA; reporting view already exists.
CREATE ROLE 'reporting_reader';

GRANT SELECT
ON appdb.order_overview
TO 'reporting_reader';

GRANT 'reporting_reader'
TO 'svc_reporting'@'apphost';

SET DEFAULT ROLE 'reporting_reader'
TO 'svc_reporting'@'apphost';
```

**Do not treat the hostname/account pattern above as a production template.** MySQL account identities include user/host parts per configuration and network constraints; use properly provisioned accounts, TLS, and appropriate network controls.

### 17.1. Why inspect enabled/default roles?

Role membership alone does not indicate whether that role is **currently active in a session** across all configurations. MySQL supports default roles and role activation.

Test using an actual connected session:
- `CURRENT_USER()` and active roles per API/version.
- `SHOW GRANTS` for the account/role.
- An allowed SELECT query.
- Out-of-scope query denied.
- DML/DDL denied.
- Stored routines do not allow unintended privilege escalation.

### 17.2. Do not grant privileges beyond SELECT unnecessarily

Be careful with:
- `INSERT`/`UPDATE`/`DELETE`.
- `CREATE`/`ALTER`/`DROP`.
- `EXECUTE` on routines.
- `FILE` and server-side file access.
- Administrative, replication, or user management privileges.
- `CREATE TEMPORARY TABLES` if the model strictly forbids creating temporary objects.
- Broad privileges on `*.*` or entire unclassified schemas.

Do not assume all MySQL/MariaDB versions share identical role, view definer, and administrative privilege models. Verify documentation/capabilities of the engine in use.

### 17.3. `SQL SECURITY DEFINER` and `INVOKER` views

MySQL views or routines can involve **DEFINER** and **INVOKER**. If a report login only has SELECT on a view, but the view/routine runs with an overly broad owner's privileges, data leaks or side effects can occur.

Review:
- Does the definer account still exist and hold exact required privileges?
- Does the view return unnecessary PII?
- Is row/tenant filtering sufficient?
- Does a routine write data?
- Is dynamic SQL or server-level privilege used?

## 18. SQL Server: `db_datareader` is not always least privilege

In Microsoft SQL Server, a built-in database role like `db_datareader` can grant broad read access across user tables/views per SQL Server semantics. This is convenient, yet **can be too broad** for an API needing only a few reporting fields.

Example of narrow grants:

```sql
-- In the exact database, after DBA has created login/user.
CREATE ROLE reporting_reader;

GRANT SELECT ON OBJECT::reporting.order_overview
TO reporting_reader;

ALTER ROLE reporting_reader
ADD MEMBER svc_reporting;
```

SQL Server distinguishes server logins and database users; `CREATE USER ... FOR LOGIN ...` syntax and credential mapping must be provisioned per environment. Do not make an application account `db_owner` or `sysadmin`.

### 18.1. Check both database- and server-level privileges

An account can receive additional permissions from:
- Fixed database roles.
- Fixed server roles.
- Ownership chaining.
- `EXECUTE AS`/impersonation.
- Stored procedures granted `EXECUTE`.
- Cross-database access/linked servers.
- Privileged features enabled by the SQL Server instance.

**Merely seeing `GRANT SELECT` on one view is not enough** to conclude the entire account is read-only.

### 18.2. `db_denydatawriter` is not a comprehensive solution

A fixed role capable of restricting write operations can help in some contexts, but does not mean the account reads only **the right dataset**. If it is also in `db_datareader`, it still has broad viewing rights. Additionally, DDL, execute/impersonation, and other privileges still require review.

The preferred design is **granting precisely by need**, not combining two fixed roles and calling it least privilege.

## 19. SQLite: no database accounts like server RDBMSs

SQLite typically runs as an **embedded database library** reading/writing a database file. It **does not have a user/login/GRANT system like PostgreSQL or SQL Server**.

Therefore, you cannot do:

```sql
-- NOT SQLite syntax:
CREATE USER reporting_ro;
GRANT SELECT ON orders TO reporting_ro;
```

To create a read-only flow, the application can:
- Open the database in an appropriate **read-only connection mode**.
- Set file permissions at the OS level.
- Isolate the process/service hosting the database file.
- Use application authorization.
- Limit SQL statements/extensions and resource consumption.

Python example:

```python
import sqlite3

conn = sqlite3.connect(
    "file:/srv/app/data/reporting.db?mode=ro",
    uri=True,
)

try:
    rows = conn.execute(
        "SELECT id, status FROM orders WHERE id = ?",
        ("O-42",),
    ).fetchall()
finally:
    conn.close()
```

`mode=ro` requests opening the database in SQLite's read-only mode. It **does not create a database principal**, does not segregate permissions by table or tenant, and does not replace OS-level file permission controls.

### 19.1. SQLite caveats

- `PRAGMA query_only` can restrict DB changes over a connection, but is not a user/server privilege mechanism like GRANT.
- SQLite URI options have specific semantics; do not use `immutable=1` as "turning on security" for a file that can change — that option is an **assumption of immutability** and can cause incorrect results if the file actually changes.
- Extension loading, application-defined SQL functions, and file permissions must be controlled.
- If multiple tenants share a file, the app must enforce row-level authorization itself.
- Do not let an HTTP client supply raw database filenames, URI query options, or extension paths.

## 20. When does a read replica complement a read-only account?

A read replica can offload the primary and help protect integrity if the replica does not accept normal writes in its operating mode. However:

- A replica does not automatically restrict **SELECT permissions**.
- Replication lag can cause stale results.
- Failover can change node roles.
- Session functions/temp objects have DB-specific behavior.
- Heavy queries can still overload the replica.
- Too many replica connections also create resource pressure.
- If the application automatically falls back to the primary with write credentials, the read-only layer is weakened.

**A read-only account protects principal privileges. A read replica protects topology and workload isolation.** Use both when appropriate, rather than substituting one for the other.

### 20.1. "Reading from a replica" differs from "having no write permissions"

Do not prove an account is read-only by saying "we connect to the read replica". Someday, failover/replication reconfiguration could route this connection to the primary. **Grant permissions still need to be right** on the corresponding principal.

## 21. Permission matrix by workload

Before creating accounts, build a **permission matrix** based on business needs rather than granting for convenience.

| Workload | Actual read/write scope | Appropriate privileges | Unneeded privileges |
| --- | --- | --- | --- |
| Public catalog | Published products | `SELECT` scoped view | Private products, DML, admin |
| Reporting API | Order status/aggregates | `SELECT` reporting views | Raw secrets, write orders, DDL |
| Customer dashboard | Principal/tenant's data | `SELECT` + row/tenant controls | SELECT all tenants |
| Search indexing | Columns used for indexing | Read grants by object | Manage users/roles |
| Order creation | Write orders per business rules | Bounded DML account | Superuser, schema migrations |
| Audit export | Permitted audit records | Limited SELECT/export scope | Reading unrelated info |
| Schema migration | Change table/schema structure | Separate DDL owner, run per job | Application request credential |
| Backup/restore | Authorized backups | Dedicated backup privileges | Public web runtime access |

Determine **which database principal performs each task**. An HTTP `GET` endpoint does not guarantee read-only behavior; a `POST` request sometimes only runs a search query. Assign credentials by **business capability and actual operation**, not method name.

### 21.1. Aggregated data can also be sensitive

Reports containing only counts/sums can expose information through small cohorts, overly flexible filters, or repeated query comparisons. Therefore:
- Restrict the set of offered filters/sorts/groups.
- Provide only necessary data.
- Apply tenant scoping.
- Cap result sizes and query counts.
- Where needed, apply suppression/aggregation thresholds to protect overly small groups.

An aggregated view shrinks the data surface, yet is not a **privacy guarantee** by itself.

## 22. Confidentiality: broad read access can still expose secrets

An account without `UPDATE`/`DELETE` that can `SELECT` tables holding API keys, password hashes, PII, and invoices of all tenants still has excessively broad read access for a reporting API.

With a SQL injection flaw:
- Data within SELECT privileges can still be queried.
- Information can leak through response content, errors, or side channels.
- Restricting write privileges does not eliminate all confidentiality impacts.

**Multi-layered defense:**
1. Prepared statements keep data from becoming SQL syntax.
2. Scope `SELECT` to necessary views/tables.
3. Do not grant reporting roles read access to secret tables.
4. Row-level/tenant-level authorization.
5. Configure views with appropriate owner/invoker semantics.
6. Output field filtering and export size caps.
7. Audit access and returned data.

Do not classify SQL injection as "low severity" just because the account is read-only.

## 23. Availability: `SELECT` can still bottleneck the database

Read-only statements can:
- Full-table scan large tables.
- Join multiple tables without supporting indexes.
- Perform heavy sorts, aggregates, regexes, or JSON processing.
- Produce huge result sets.
- Hold transactions/snapshots open for a long time.
- Open too many DB connections.
- Cause lock/wait contention depending on engine/isolation.
- Call privileged functions that consume time.

### 23.1. Execution resource limits

Combine:
- **Statement timeout** at the DB.
- **Transaction/idle transaction timeout**.
- **Pagination** and maximum page size.
- **Result byte/row limits**.
- **Connection pool size** and queue admission.
- **Rate limits** per principal/tenant.
- **Query cost/plan review** for search/report endpoints.
- **Cancellation** from application/driver to DB.
- **Retry budget** to avoid amplifying load during DB errors.
- **Read replica/warehouse** when appropriate.

A long-running read-only transaction can affect maintenance or MVCC cleanup in some DBs. Therefore, **close transactions as soon as they are no longer needed**.

### 23.2. HTTP timeouts do not automatically stop DB queries

If the gateway times out yet the driver does not cancel the statement, the query may continue consuming DB CPU. Test actual cancellation rather than simply placing a timer on the client. Timeouts must take effect at the **database execution boundary**.

## 24. Functions and procedures: audit privileges with side effects

An account with restricted `SELECT` privileges that can still `EXECUTE` a privileged stored procedure can cause unintended impacts. Check especially:
- PostgreSQL `SECURITY DEFINER` functions.
- MySQL `SQL SECURITY DEFINER` routines.
- SQL Server `EXECUTE AS` or ownership chaining.
- Extensions/custom functions with file/network/process privileges.
- Routines with dynamic SQL.
- Special server-level operations.

**Not all functions have side effects**, and not every database lets a read role call such capabilities by default. However, looking only at table permissions **misses an important execution path**.

### 24.1. Auditing function-level grants

For every routine callable by the reporting account:
1. Identify the owner/definer.
2. Determine whether the function reads, writes, or calls external APIs.
3. Check whether dynamic SQL uses parameter binding.
4. Check search path/identifier resolution.
5. Review EXECUTE grants and PUBLIC access.
6. Restrict the function owner's privileges.
7. Test that no side effects occur outside the business contract.

A carefully reviewed read-only routine can be a useful **narrow database API**. A general-purpose routine using owner privileges to do many things can defeat the least-privilege goal.

## 25. Temporary objects, server files, and overlooked privileges

Some DBs allow creating temporary tables or temporary objects under specific rules. Other capabilities open server-side file reads, extension management, external database links, or network access.

Therefore, distinguish:
- **Not allowed to modify business data**.
- **Not allowed to create any objects**.
- **Not allowed to alter state outside the DB**.

These are three policies with different strictness levels. An account called "read-only" in a product might satisfy only the first.

If the system requires forbidding all modifications:
- Check `TEMP`/CREATE privileges per engine.
- Do not grant file/server-level capabilities.
- Check extensions and EXECUTE.
- Use OS/process/container isolation when needed.
- Set query resource quotas.
- Write policies with exact scope, without broadly claiming `SELECT` cannot have side effects.

## 26. Row-level isolation and tenant identity

A multi-tenant table might contain:

```text
order_id   tenant_id   status
O-1        tenant-A    PAID
O-2        tenant-B    NEW
```

A reporting role permitted to `SELECT` this table does not inherently know whether a request comes from tenant A or B. If user A can alter the WHERE clause via SQL injection, filtering tenant purely in query text can be bypassed.

**Combine:**
- Authentication: real principal from a valid session/token.
- Authorization: action/resource/tenant evaluated from trusted metadata.
- Parameterized query: prevents input from altering SQL syntax.
- RLS where appropriate: DB-level row policy.
- Role/pool isolation: account does not bypass RLS and context cannot be forged.
- Regression tests: tenant A cannot access B's records.

### 26.1. Is a custom session variable a trusted tenant identity?

Some applications set `app.tenant_id` on a PostgreSQL session and have RLS read it via `current_setting`. This can help when the application controls transaction context, yet a **custom GUC** can be modified through SQL paths the caller is allowed to execute.

If SQL injection allows executing statements that alter session settings, a policy relying solely on a self-written value can be bypassed.

**Lesson:** do not treat a session variable changeable by a SQL caller as an unforgeable principal. Combine role-level restrictions, RLS, trusted server identity, and parameterization.

### 26.2. Session state and connection pools

When a connection pool is shared by multiple tenants:
- Set tenant context in the right transaction.
- Reset/rollback when returning the connection to the pool.
- Do not let a subsequent request inherit role/search path/tenant settings.
- Do not reuse a connection concurrently across tenants.
- Test both error paths and concurrent requests.
- For PostgreSQL `SET LOCAL`, understand that it scopes lifetime to the transaction, but **does not automatically make the value an unforgeable credential**.

## 27. Migrations and privilege drift

An account granted exact rights today can become overly broad after a few migrations.

Common sources of privilege creep:
- A DBA grants an extra role as a temporary fix.
- A migration grants `SELECT ON ALL TABLES` too broadly.
- `ALTER DEFAULT PRIVILEGES` automatically grants privileges on new sensitive tables.
- A view owner is changed to a higher-privilege role.
- A new function receives PUBLIC EXECUTE.
- A login is added to a writer role.
- A schema originally meant for reports becomes a place storing PII.

### 27.1. Grant change workflow

1. State the business reason for each new object.
2. Review data sensitivity and tenant scope.
3. Migration creates/alters the view or table.
4. Explicit GRANT to the approved capability role.
5. Compare default/PUBLIC grants, role inheritance, and ownership.
6. Test with the real read-only login in staging.
7. Test that DML/DDL/sensitive SELECT are denied.
8. Benchmark query plans/resource budgets.
9. Deploy and monitor permission errors.
10. Record the change in the permission manifest/IaC.

Do not modify production permissions manually and forget to capture them in source-controlled migrations.

## 28. Testing by effective login, not by role name

A good test must prove **the service account is actually allowed the exact queries needed and denied unneeded privileges**.

### 28.1. Positive tests first

Example on PostgreSQL staging:

```sql
SELECT id, status, created_at
FROM reporting.order_overview
LIMIT 1;
```

Expected: login succeeds, schema/view are accessible, and the query executes even if the table is empty.

If the account cannot connect or the schema/view does not exist, negative tests "all failing" do not prove least privilege.

### 28.2. Negative tests in a sandbox/test DB

Verify:
- SELECT on out-of-scope secret/private tables is denied.
- INSERT/UPDATE/DELETE on business tables is denied.
- CREATE/ALTER/DROP is denied.
- Cannot switch to a writer/admin role.
- No EXECUTE on routines with out-of-policy side effects.
- No unneeded file/extension/server privileges.
- Tenant isolation and RLS are not bypassed.
- Privileges do not change after reconnect/failover.

**Do not test destructive statements on production.** If misconfigured and a query unexpectedly succeeds, it can modify real data.

### 28.3. A "view is not updatable" error does not prove permissions

An `UPDATE` on a non-updatable view can be rejected due to **view semantics**, even if the account still has `UPDATE` privileges on other tables. Check the **privilege graph** and test DML on representative business objects in the test environment.

## 29. Python pytest: verifying read permissions and denied permissions

The following example uses `psycopg` on a test PostgreSQL instance. The test schema includes the `reporting.order_overview` view and an `app.private_keys` table that the reporting account must not read.

```python
import os
import pytest
import psycopg
from psycopg import errors

@pytest.fixture
def read_conn():
    with psycopg.connect(
        os.environ["TEST_REPORTING_READ_DSN"]
    ) as conn:
        yield conn

def test_can_read_approved_view(read_conn):
    with read_conn.cursor() as cur:
        cur.execute(
            "SELECT id, status FROM reporting.order_overview LIMIT 1"
        )
        cur.fetchall()

def test_cannot_read_private_table(read_conn):
    with read_conn.cursor() as cur:
        with pytest.raises(errors.InsufficientPrivilege):
            cur.execute(
                "SELECT id FROM app.private_keys LIMIT 1"
            )
    read_conn.rollback()

def test_cannot_update_business_table(read_conn):
    with read_conn.cursor() as cur:
        with pytest.raises(errors.InsufficientPrivilege):
            cur.execute(
                "UPDATE app.orders SET status = %s WHERE id = %s",
                ("PAID", "00000000-0000-0000-0000-000000000000"),
            )
    read_conn.rollback()
```

**Important conditions:**
- Run only on a **test database** with fake data and production-equivalent actual permissions.
- If an object does not exist, `UndefinedTable` differs from `InsufficientPrivilege`; the test must fail rather than "pass because an error occurred".
- After a statement error, a PostgreSQL transaction may require rollback.
- If an update test unexpectedly succeeds because the account was granted overly broad rights, it could modify data in the sandbox — never try it on production.
- If RLS hides rows rather than raising an error, assert **no unauthorized data is returned** per policy, rather than expecting every unauthorized read to raise SQLSTATE 42501.
- DDL/role changes should be checked via grants/catalog inspection and sandbox tests without breaking real schemas.

### 29.1. Checking SQLSTATE and identity

PostgreSQL error `42501` is `insufficient_privilege` in many cases. Use the appropriate exception class/SQLSTATE rather than matching locale-dependent error messages.

To inspect login/session context:

```sql
SELECT current_user, session_user, current_database();
```

These values do not list all effective grants. With role switching, `current_user` and `session_user` may differ. Verify the exact session/runtime query without exposing internal identity details to public APIs.

## 30. Read/write pools: controlling fallback and process sharing

Example secret/config keys:

```text
REPORTING_READ_DSN -> svc_reporting  -> SELECT approved views
ORDER_WRITE_DSN    -> svc_orders     -> bounded DML
MIGRATION_DSN      -> migration_job  -> schema DDL only when deployed
```

A read endpoint must not automatically fall back to a write connection when the read pool runs out of capacity, as doing so **alters the permission boundary** during failures.

### 30.1. If a process holds both read and write credentials

A service with two pools still holds the write credential in the same process. SQL injection in **a read connection** is bounded by the read role, but **arbitrary code execution** in the process can access the writer secret. Those are two different threats.

To achieve a smaller blast radius, separate services or processes so the reporting component never receives the write credential in the first place.

### 30.2. Fail-closed on identity mismatch

Checks at read pool initialization can verify:
- Connection uses the intended service login.
- Positive SELECT test succeeds.
- Writer/admin memberships are absent.
- No RLS bypass exists.
- Endpoints draw connections only from the read pool.
- Session state is reset when returning connections.

On mismatch, stop the pool or service rather than continuing with an overly privileged credential. Still audit periodically, as privileges can change after startup.

## 31. Monitoring, auditing, and alerting

| Metric | Observed value | Note |
| --- | --- | --- |
| Permission denied count | Detects out-of-scope operations | May indicate broken migration or abuse |
| Query p95/p99 latency | Detects heavy SELECTs | Not sufficient alone to prove injection |
| Statement timeout count | Queries exceeding resource budget | Distinguish legitimate queries |
| Rows/bytes returned | Detects anomalous exports | Do not log raw data |
| Connections by role/pool | Detects pool pressure | Verify runtime principal |
| Role membership/grant changes | Identifies privilege drift | Requires change approval |
| Sensitive view/table access | Observes out-of-scope reach | Depends on audit capabilities |
| Tenant authz failures | Detects cross-tenant attempts | Do not leak PII |
| Replica lag/failover | Ensures routing/consistency | Do not switch roles automatically |
| Function EXECUTE usage | Reviews special capabilities | Do not log raw secrets |

Safe logging should record:
- Correlation/request ID.
- Operation name.
- Non-secret DB login/role identifier.
- SQL template fingerprint.
- Query duration and row count.
- Error class/SQLSTATE.
- Tenant/principal ID per policy.
- Grant/revoke privilege events.

**Do not log passwords, DSNs containing credentials, sensitive raw SQL parameters, or full report data.**

## 32. Incident response when SQL injection hits a read role

If an injectable query is found in reporting:

1. Isolate the endpoint/query and timeframe.
2. Fix SQL construction with parameterization/identifier allowlists.
3. Check the login role/role inheritance/PUBLIC grants/ownership.
4. Determine which tables/views/columns were readable.
5. Assess confidential data exposure and cross-tenant leakage.
6. Check functions/routines/side effects and extra capabilities.
7. Check statement latency, CPU, locks, and query volume.
8. Rotate secrets if credential exposure is possible.
9. Run tests for read-only permissions, authorization, and injection regression.
10. Document timeline, affected data, root cause, and remedial controls.

Do not conclude **"no impact because there is no UPDATE privilege"**. A SQL injection on `SELECT` can still impact confidentiality and availability.

## 33. Case study: multi-tenant order reporting

A system has:
- Tenants A and B.
- A Reporting API reading orders.
- An Order API creating/updating orders.
- A Migration job managing schemas.

### 33.1. Weak design

```text
web-service
  └─ DATABASE_URL pointing to a near-admin account
       ├─ GET /reports
       ├─ POST /orders
       └─ PATCH /orders/:id
```

In `GET /reports`, a developer concatenates a raw request filter into SQL. This is **SQL injection**, and using an admin account makes the impact far worse.

### 33.2. Target design

```mermaid
flowchart TD
    A["User request"] --> B["Authn + tenant resolution"]
    B --> C{"Operation?"}
    C -->|"Report"| D["Reporting API"]
    C -->|"Order update"| E["Write API"]
    D --> F["Read pool: svc_reporting"]
    E --> G["Write pool: svc_orders"]
    F --> H["Scoped SELECT view + authz/RLS"]
    G --> I["Bounded DML privileges"]
    J["Migration runner"] --> K["Schema owner (DDL)"]
    L["Prepared SQL + query budgets"] --> D
    L --> E
```

Principles:
- Read credentials only have `SELECT` on approved views.
- Write credentials have no DDL/admin rights.
- Migration credentials are not provisioned to the web runtime.
- SQL values use bind parameters.
- Dynamic sort fields/directions are allowlisted.
- Tenant ID is derived from the trusted principal.
- If RLS is used, verify owner/bypass and session context.
- Statement timeouts, pagination, result limits.
- Do not expose unnecessary PII columns.
- Pool role identity, permission drift, and failover are monitored.

### 33.3. Illustrative repository

```python
from uuid import UUID

class OrderReportingRepository:
    def __init__(self, read_pool):
        self.read_pool = read_pool

    def find_visible_order(self, principal, order_id_text):
        order_id = UUID(order_id_text)
        tenant_id = principal.verified_tenant_id

        # Principal/tenant must be authenticated before calling.
        if not principal.may_read_orders:
            raise PermissionError("Order read denied")

        with self.read_pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, status
                    FROM reporting.order_overview
                    WHERE id = %s AND tenant_id = %s
                    """,
                    (order_id, tenant_id),
                )
                return cur.fetchone()
```

**Caveats:**
- `verified_tenant_id` and `may_read_orders` are properties of a **trusted server principal**, never accepted directly from a JSON request.
- Real policies may require checking **per-order** and state permissions, not just a general role.
- The view must include `tenant_id` for filtering; the API response does not necessarily expose this column.
- The query uses bind parameters, yet **does not automatically protect against arbitrary SELECTs** if another code path remains injectable.
- The read pool must be bound to the right DB login; verify via integration tests.
- RLS helps reinforce protection if the threat model requires defending against altered query filters.

### 33.4. Testing the case study

1. Reporting SELECTs the valid view.
2. Reporting cannot SELECT secret tables.
3. Reporting cannot INSERT/UPDATE/DELETE business tables.
4. No DDL/role switching privileges.
5. Tenant A cannot read B's orders.
6. Dynamic sorting comes only from allowlist.
7. No PII columns leak when views change.
8. Query limits function.
9. Credential rotation and failover preserve the read role.
10. Nested functions/views create no privilege escalation.

## 34. Common misconceptions

**"The username is readonly so it must be read-only."** — False. The effective privilege graph and role memberships determine actual rights.

**"Removing UPDATE eliminates SQL injection."** — False. Injection can still read unauthorized data or cause DoS.

**"Read-only transactions replace DB user grants."** — False. Transaction mode is not authorization.

**"A read replica replaces a read-only account."** — False. Replica/topology is distinct from principal privileges.

**"SELECT on an entire schema is least privilege."** — Appropriate only if the entire schema is designed around matching data classification; do not default to this.

**"Views always execute with caller privileges."** — Depends on owner/definer/invoker semantics and DB/version.

**"RLS always enforces for admins and table owners too."** — False in many configurations; review bypass/owner semantics.

**"A custom session tenant ID cannot be spoofed."** — False if a SQL caller can set that variable.

**"SELECT never causes side effects."** — Function/extension capabilities and resource consumption require review.

**"REVOKE on the login is enough."** — Not if other roles/PUBLIC/ownership still grant the privilege.

**"Without DML, an account cannot create temporary objects."** — Not automatically true; check TEMP/CREATE rights per DB.

**"A failed UPDATE test on a non-updatable view means the role is read-only."** — Does not prove privileges on other objects.

**"SQLite has READONLY users and GRANTs like PostgreSQL."** — False; use OS/connection-level controls.

**"DB permission denied is a SQL injection fix."** — False; query construction must still be fixed.

## 35. Review checklist: read-only account

1. Exactly which queries/objects does the workload need?
2. What is the runtime DB engine/version?
3. Which login/role is actually used in production?
4. What direct/inherited/PUBLIC grants does the login hold?
5. Are there unnecessary SUPERUSER/admin/BYPASSRLS/ownership traits?
6. Are CONNECT/USAGE/SELECT scoped to exact databases/schemas/views/tables?
7. Is there SELECT access on secret tables/PII columns beyond purpose?
8. Have view owner/definer/invoker and RLS semantics been reviewed?
9. Which functions/routines are granted EXECUTE?
10. Are there object creation, file/network/extension/admin capabilities?
11. Can the account switch to a writer/admin role?
12. Do default privileges widen access when new tables are created?
13. Are SQL values parameterized?
14. Are dynamic identifiers/sorts allowlisted?
15. Does the tenant ID come from a trusted principal?
16. Is there an RLS bypass or writable tenant-context risk?
17. Does authorization check subject/action/resource/tenant?
18. Are read/write/migration credentials and pools separated?
19. Does the reporting process need to hold write secrets?
20. Are secrets stored/rotated/TLS-protected/network-restricted properly?
21. Does it fail closed on role/failover/pool mismatch?
22. Are statement timeouts, result/page limits, and connection/rate limits in place?
23. Is transaction/session state reset?
24. Do positive SELECT tests run under the real login?
25. Are negative tests for sensitive SELECT, DML/DDL/EXECUTE run in a sandbox?
26. Do cross-tenant tests check for data leakage?
27. Are permission manifests/grant drift audited periodically?
28. Do logs avoid raw credentials/PII?
29. Is there an incident plan for injection even when read-only?
30. Are regression tests run when upgrading DB version/schema?

Do not conclude "safe" just because the application connects as a user named `readonly`. **You must prove what the account can do and what it is denied.**

## 36. Self-assessment questions

1. How do a read-only account and a read-only transaction differ?
2. Why does a read replica not replace DB privilege scoping?
3. If an account has SELECT on a secret table, what injection risks remain?
4. Why is SQL parameterization still mandatory when an account is read-only?
5. How do role inheritance and PUBLIC affect actual permissions?
6. Does `GRANT CONNECT` grant permission to read all tables?
7. Why can `SELECT ON ALL TABLES` be too broad?
8. Do PostgreSQL default privileges apply to existing or future objects?
9. Why does stored function EXECUTE require review?
10. How can `SECURITY DEFINER` alter execution privileges?
11. Why do view owner semantics affect RLS?
12. Does RLS replace object-level `SELECT`?
13. Why is a writable tenant session variable not automatically a trusted principal?
14. Why should read and write pools/credentials be separated?
15. When both secrets exist in the same process, is isolation complete?
16. When can SQL Server `db_datareader` be overly broad?
17. How should MySQL active/default roles be tested?
18. Does SQLite have per-DB-user GRANTs?
19. In what ways can `SELECT` impact availability?
20. How does a statement timeout differ from an HTTP timeout?
21. Should DELETE/DROP be tested on production?
22. Why do negative tests need a positive SELECT test?
23. Is a "view is not updatable" error enough to prove DML denial?
24. Through what metrics can privilege drift be detected?
25. When a role is added to a writer group, which test catches it?
26. Can an aggregated report still leak personal data?
27. When read-only SQL injection occurs, how must confidentiality be assessed?
28. What guarantees are still missing once a DB role is least-privileged?

## 37. Summary

A **read-only account** is a **least-privilege control at the database layer**, aiming to confine a data-reading workload to necessary permissions and prevent it from holding unrelated write/administrative rights. Its key value is **reducing blast radius**, especially for data integrity when a SQL injection or coding bug persists.

However, it **does not prevent SQL injection, does not protect data the account is allowed to SELECT, does not replace resource/tenant authorization, and does not eliminate query DoS**. Inherited/PUBLIC roles, owner/definer functions, view semantics, RLS bypasses, pool session state, and special capabilities must all be controlled.

To implement:
- Use **prepared statements** for values and allowlists for dynamic SQL identifiers.
- Grant **SELECT by classified object/view/column** rather than the whole database.
- Separate **read, write, and migration credentials**.
- Enforce **tenant/resource authorization** and RLS matching the threat model.
- Cap **query duration, result size, concurrency, pagination**.
- Test with the **real service login**, including positive SELECTs and negative permission checks in a sandbox.
- Continuously audit grants, secrets, migrations, failover, and permission drift according to process.

The most important question during code review: **"If a request still finds a way to execute unintended SQL, what data can that database principal read, which routines can it call, which objects can it alter — and have we verified that everything outside business need is denied by the DB?"**
